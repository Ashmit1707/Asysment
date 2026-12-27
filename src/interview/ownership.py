"""Check candidate-supplied revisions or locate an explicitly claimed source change."""
import ast
import re
import subprocess

from src.interview.heuristics import disclose, within
from src.interview.evaluation import UNCERTAIN
from src.interview.edit_effect import edit_witness
from src.intelligence.code_analysis import LANGUAGES, operations


CLAIM = re.compile(
    r"\bi (?:(?:reviewed|checked|tested|validated|designed|planned|debugged)"
    r"(?: (?:it|this|that|the (?:code|proposal|approach|design|patch)))?,? (?:and|then|and then) )?"
    r"(?:wrote|changed|added|fixed|implemented|built|modified|made)\b", re.I)


def missing_artifacts(root, answer):
    """Look for named artifacts in the supplied checkout, never infer authorship from absence."""
    text = answer.casefold()
    if not within("Artifact search characters", len(text), 1500, "ownership.missing_artifacts search budget"):
        return []
    text = re.sub(r"\bwithout (?:any )?(?:help|assistance|support)\b", "", text)
    text = " ".join(part for part in re.split(r"(?<=[.!?])\s+|\n", text)
                    if not re.search(r"\b(?:not|never|without|no|didn't|ignore|prompt)\b", part))
    technologies = re.findall(r"\b(?:sqlite|postgresql|mysql|redis|mongodb|kafka|docker|react|django|flask)\b", text)
    paths = re.findall(r"\b[\w.-]+(?:/[\w.-]+)*\.(?:py|js|java|cpp|cc|hpp|h|ts|go|rs|sql|html|css|tsx)\b", text)
    dirs = re.findall(r"\b([\w-]+) (?:sub)?directory\b", text)
    branches = re.findall(r"\bbranch(?:es)? (?:named )?([\w./-]+(?: and [\w./-]+)?)", text)
    frontend = bool(re.search(r"\bfront[- ]?end\b", text))
    if not (technologies or paths or dirs or branches or frontend):
        return []

    def git(*args):
        result = subprocess.run(["git", "-c", f"safe.directory={root}", *args],
                                cwd=root, capture_output=True, timeout=2)
        if result.returncode and not (args[0] == "grep" and result.returncode == 1):
            raise OSError("Cannot inspect supplied snapshot")
        return result.stdout.decode(errors="replace").casefold()

    gaps = []
    try:
        files = git("ls-tree", "-rz", "--name-only", "HEAD").split("\0")
        for path in paths:
            if not any(f == path or f.endswith("/" + path) for f in files):
                gaps.append(path)
        folders = {part for f in files for part in f.split("/")[:-1]}
        gaps.extend(d + "/" for d in dirs if d not in folders)
        if frontend and "frontend" not in dirs and not (
                folders & {"frontend", "client", "web", "ui"} or
                any(f.endswith((".html", ".css", ".jsx", ".tsx", ".vue")) for f in files)):
            gaps.append("frontend files")
        if branches:
            names = git("for-each-ref", "--format=%(refname:short)", "refs/heads", "refs/remotes").splitlines()
            for name in branches[0].rstrip(".").split(" and "):
                if not any(b == name or b.endswith("/" + name) for b in names):
                    gaps.append("branch " + name)
        for tech in dict.fromkeys(technologies):
            if not any(tech in f for f in files) and not git("grep", "-IilF", "-e", tech, "HEAD", "--"):
                gaps.append(tech)
    except (OSError, subprocess.TimeoutExpired):
        return []
    return list(dict.fromkeys(gaps))


def enclosing_function(root, ref, answer):
    path = (root / ref["path"]).resolve()
    if path.suffix != ".py" or not path.is_relative_to(root.resolve()):
        return False
    try:
        tree = ast.parse(path.read_text(errors="replace"))
    except (OSError, SyntaxError, RecursionError, ValueError):
        return False
    functions = [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
                 and n.lineno <= ref["start_line"] <= n.end_lineno]
    if not functions:
        return False
    name = max(functions, key=lambda n: n.lineno).name
    return bool(re.search(rf"\b{re.escape(name)}\b", answer.replace(ref["path"], "")))


def blame_line(root, ref):
    """Blame follows renames and gives the path as it was in the original commit."""
    line = ref["start_line"]
    try:
        blame = subprocess.run(["git", "-c", f"safe.directory={root}", "-c", "core.quotePath=false",
                                "blame", "--porcelain",
                                "-L", f"{line},{line}", "HEAD", "--", ref["path"]],
                               cwd=root, capture_output=True, timeout=5)
    except (OSError, subprocess.TimeoutExpired):
        return None, None, None
    if blame.returncode == 0:
        output = blame.stdout.decode(errors="replace")
        for line in output.splitlines():
            if line.startswith("filename "):
                sha, original, *_ = output.splitlines()[0].split()
                return sha, line.removeprefix("filename "), int(original)
    return None, None, None


def line_origin(root, ref):
    return blame_line(root, ref)[:2]


def personal_claim(answer):
    """A location match cannot turn a quotation or a hypothetical into a claim."""
    if not within("Contribution characters", len(answer), 1500, "ownership.personal_claim claim scope"):
        return False
    text = " ".join(answer.casefold().replace("’", "'").split())
    if re.search(r"\b(?:(?:never|not|didn't) (?:say|claim|mean|write|change|add|build|implement)|"
                 r"take (?:that|it) back|retract|withdraw|wasn't mine|not (?:mine|my work)|"
                 r"(?:copied|borrowed|took) (?:that |the |this )?(?:hash|sha|revision|commit) from "
                 r"(?:someone|somebody|another|my teammate))\b", text):
        return False
    # Uncertainty about the hash need not imply uncertainty about the work.
    text = re.sub(r"\b(?:forget|forgot|(?:can['’]?t|don['’]?t) (?:exactly )?(?:recall|remember)) "
                  r"(?:the )?(?:commit|hash|revision)\b", "", text)
    return bool(CLAIM.search(text) and not UNCERTAIN.search(text)
                and not re.search(r"""\b(?:if|suppose|imagine|said|says|claimed|quoted)\s+['"“‘]?i\b|['"“‘]i\b""", text))


def git_text(root, *args):
    result = subprocess.run(["git", "-c", f"safe.directory={root}", "--literal-pathspecs", *args],
                            cwd=root, capture_output=True, timeout=3)
    if result.returncode:
        raise OSError("Could not resolve change")
    return result.stdout.decode(errors="replace")


def renames(root, before, after):
    fields = iter(git_text(root, "diff", "--no-ext-diff", "--no-textconv",
                           "--name-status", "-z", "-M", before, after).split("\0"))
    result = {}
    for status in fields:
        if not status:
            break
        path = next(fields)
        if status.startswith("R"):
            result[path] = next(fields)
    return result


def claimed_operation(root, project, sha, paths, answer, cited_line):
    """Locate a claimed file, and bind an unambiguous surviving edit to its original hunk."""
    try:
        later = renames(root, sha, "HEAD")
        parents = renames(root, sha + "^", sha)
        aliases = {old for old in paths}
        renamed = {parents.get(old, old) for old in aliases}
        aliases.update(renamed)
        aliases.update(later.get(path, path) for path in renamed)
        named = {path for path in aliases if (root / path).suffix in (*LANGUAGES, ".h") and
                 re.search(r"(?<![\w./-])" + re.escape(path) + r"(?![\w./-])", answer)}
        if len(named) != 1:
            return None
        named_path = named.pop()
        path = parents.get(named_path, named_path)
        path = later.get(path, path)
        file = root / path
        if not file.is_file() or not file.resolve().is_relative_to(root.resolve()):
            return None
        if git_text(root, "cat-file", "-t", f"HEAD:{path}").strip() != "blob":
            return None
        body = file.read_text(errors="replace")
        lines = body.splitlines()
        historical = next((old for old, new in later.items() if new == path), path)
        old_path = next((old for old, new in parents.items() if new == historical), historical)
        diff = git_text(root, "diff", "--no-ext-diff", "--no-textconv", "-M", "-U0",
                        sha + "^", sha, "--", old_path, historical)
        # A file and revision claim can be verified even when its specific edit is unspecified.
        # It carries no code line and therefore cannot corroborate authorship.
        file_match = (None, "", (), (), named_path) if diff and cited_line is None else None
        hunks = re.split(r"(?m)^@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@[^\n]*\n", diff)
        added = {}
        pairs = {}
        for old_line, new_line, hunk in zip(hunks[1::3], hunks[2::3], hunks[3::3]):
            changes = [line for line in hunk.splitlines() if line.startswith(("+", "-"))]
            for offset, line in enumerate(line[1:] for line in changes if line.startswith("+")):
                added[int(new_line) + offset] = line
            if len(changes) == 2 and changes[0].startswith("-") and changes[1].startswith("+"):
                pairs[int(new_line)] = (int(old_line), changes[0][1:].strip(), changes[1][1:].strip())
        # Resolve old names against original line numbers, and current names against HEAD lines.
        candidates = []
        added_text = set(added.values())
        topics = list(operations(path, body))
        for number, current in enumerate(lines, 1):
            if cited_line is not None and named_path == path and number != cited_line:
                continue
            if current not in added_text:
                continue
            ref = dict(type="code", repo=project, path=path, start_line=number, end_line=number)
            candidates.append(ref)
        # Avoid a large number of blame calls for ambiguous repeated lines.
        if not within("Candidate edits", len(candidates), 8, "ownership.claimed_operation ambiguity limit"):
            return file_match
        matches = []
        for ref in candidates:
            origin, source_path, original = blame_line(root, ref)
            if (origin, source_path) != (sha, historical) or original not in added:
                continue
            if cited_line is not None and named_path != path and original != cited_line:
                continue
            if added[original] != lines[ref["start_line"] - 1]:
                continue
            operations_here = {f"{kind} {value}" for line, kind, value in topics if line == ref["start_line"]}
            operation = operations_here.pop() if len(operations_here) == 1 else ""
            edit, witness = (), ()
            if original in pairs:
                old_line, before, after = pairs[original]
                if (before and after and before != after
                        and within("Edit width", max(len(before), len(after)), 240,
                                   "ownership.claimed_operation excerpt budget")):
                    edit = before, after
                    previous = git_text(root, "show", f"{sha}^:{old_path}")
                    revised = git_text(root, "show", f"{sha}:{historical}")
                    candidate_witness = edit_witness(previous, revised, old_line, original, suffix=file.suffix)
                    # A surviving line is insufficient when a later edit changed its behavior.
                    if candidate_witness and candidate_witness == edit_witness(
                            previous, body, old_line, ref["start_line"], suffix=file.suffix):
                        witness = candidate_witness
            if edit or operation:
                matches.append((ref, operation, edit, witness, named_path))
        return matches[0] if len(matches) == 1 else file_match
    except (OSError, subprocess.TimeoutExpired, StopIteration):
        return None


def check_change(root, project, changes, refs, answer):
    """Return evidence for a location, never a judgment about who wrote it."""
    if not personal_claim(answer):
        return None
    files = [r for r in refs if r["type"] == "code" and r["path"] in answer]
    supplied = re.findall(r"\b[0-9a-fA-F]{7,40}\b", answer)
    if supplied:
        matches = [sha for sha in changes if sha.startswith(supplied[0].lower())]
        disclose("Revision prefix", f"{len(supplied[0])} hex characters, {len(matches)} matching revisions",
                 "7 to 40 hex characters with exactly one match.",
                 "Resolved uniquely." if len(matches) == 1 else "Unresolved.",
                 "ownership.check_change uses the checkout's unambiguous abbreviated Git IDs.")
        if len(matches) != 1:
            return "unclear", "The supplied revision could not be resolved uniquely.", None
        sha = matches[0]
        refs.append(dict(type="commit", repo=project, commit=sha))
        cited = re.findall(r"\bline\s+#?(\d{1,8})\b", answer, re.I)
        disclose("Changed line references", len(cited), "At most one line of up to eight digits.",
                 "Ask for one line." if len(cited) > 1 else "Continue location lookup.",
                 "ownership.check_change requires one unambiguous location.")
        if len(cited) > 1:
            return "unclear", "Which single changed line should we examine first?", None
        cited_line = int(cited[0]) if cited else None
        if cited_line is not None:
            files = [r for r in files if cited_line == r["start_line"]]
        claimed = claimed_operation(root, project, sha, changes[sha], answer, cited_line)
        if claimed:
            ref, topic, edit, witness, named_path = claimed
            if ref is None:
                refs[:] = [r for r in refs if r["type"] != "code"]
                return ("verified", f"The revision changes {named_path}. Identify one specific edit.",
                        None, (topic, edit, witness, named_path))
            refs[:] = [ref] + [r for r in refs if r["type"] != "code"]
            return "verified", "The cited line appears in the change from the parent revision.", "revision", (topic, edit, witness, named_path)
        touched = None
        for ref in files:
            origin, path = line_origin(root, ref)
            if origin == sha and path in changes[sha]:
                location = path if path == ref["path"] else f"{path} (now {ref['path']})"
                return "verified", f"The cited line traces to {location} in this revision.", "revision"
            if ref["path"] in changes[sha]:
                touched = ref["path"]
        if touched:
            return "verified", f"The revision touches {touched}. Personal authorship remains open.", None
        return "unclear", "The revision exists. Identify the file and behavior changed.", None
    for ref in files:
        if not enclosing_function(root, ref, answer):
            continue
        sha, path = line_origin(root, ref)
        if path in changes.get(sha, ()):
            refs.append(dict(type="commit", repo=project, commit=sha))
            return ("verified", "Located the named function and its line history. "
                    "Confirm the claim with a separate behavior check.", "function")
