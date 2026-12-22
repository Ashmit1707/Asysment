"""Check candidate-supplied revisions or locate an explicitly claimed source change."""
import ast
import re
import subprocess

from src.interview.evaluation import UNCERTAIN
from src.intelligence.code_analysis import LANGUAGES, operations


CLAIM = re.compile(
    r"\bi (?:(?:reviewed|checked|tested|validated|designed|planned|debugged)"
    r"(?: (?:it|this|that|the (?:code|proposal|approach|design|patch)))?,? (?:and|then|and then) )?"
    r"(?:wrote|changed|added|fixed|implemented|built|modified|made)\b", re.I)


def missing_artifacts(root, answer):
    """Look for named artifacts in the supplied checkout, never infer authorship from absence."""
    text = answer.casefold()
    if len(text) > 1500:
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


def line_origin(root, ref):
    """Blame follows renames and gives the path as it was in the original commit."""
    line = ref["start_line"]
    try:
        blame = subprocess.run(["git", "-c", f"safe.directory={root}", "-c", "core.quotePath=false",
                                "blame", "--porcelain",
                                "-L", f"{line},{line}", "HEAD", "--", ref["path"]],
                               cwd=root, capture_output=True, timeout=5)
    except (OSError, subprocess.TimeoutExpired):
        return None, None
    if blame.returncode == 0:
        output = blame.stdout.decode(errors="replace")
        for line in output.splitlines():
            if line.startswith("filename "):
                return output.partition(" ")[0], line.removeprefix("filename ")
    return None, None


def personal_claim(answer):
    """A location match cannot turn a quotation or a hypothetical into a claim."""
    if len(answer) > 1500:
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


def claimed_operation(root, project, sha, paths, answer, cited_line):
    """Find a surviving operation added by the claimed revision outside the planned topic."""
    named = [path for path in paths if path in answer and (root / path).suffix in (*LANGUAGES, ".h")]
    if len(named) != 1:
        return None
    path = named[0]
    file = root / path
    try:
        if not file.is_file() or not file.resolve().is_relative_to(root.resolve()):
            return None
        patch = subprocess.run(["git", "-c", f"safe.directory={root}", "--literal-pathspecs",
                                "diff", "--no-ext-diff", "--no-textconv", "-U0", sha + "^", sha,
                                "--", path], cwd=root, capture_output=True, timeout=3)
        if patch.returncode:
            return None
        diff = patch.stdout.decode(errors="replace")
        added = {line[1:] for line in diff.splitlines()
                 if line.startswith("+") and not line.startswith("+++")}
        body = file.read_text(errors="replace")
    except (OSError, subprocess.TimeoutExpired):
        return None
    lines = body.split("\n")
    if cited_line is not None:
        number = cited_line
        if not 1 <= number <= len(lines):
            return None
        current = lines[number - 1]
        ref = dict(type="code", repo=project, path=path, start_line=number, end_line=number)
        if current not in added or line_origin(root, ref) != (sha, path):
            return None
        # Only pair a unique one-line replacement. A larger hunk can mix independent edits.
        hunks = re.split(r"(?m)^@@ .*?@@[^\n]*\n", diff)[1:]
        pairs = [h.splitlines() for h in hunks if "+" + current in h.splitlines()]
        if len(pairs) == 1 and len(pairs[0]) == 2 and pairs[0][0].startswith("-"):
            before, after = pairs[0][0][1:].strip(), current.strip()
            if before and after and before != after and max(len(before), len(after)) <= 240:
                topics = {f"{kind} {value}" for line, kind, value in operations(path, body)
                          if line == number}
                # Multiple calls on a line make "which call?" ambiguous.
                operation = topics.pop() if len(topics) == 1 else ""
                return ref, operation, (before, after)
    for number, kind, value in operations(path, body):
        if cited_line is not None and number != cited_line:
            continue
        if lines[number - 1] not in added:
            continue
        ref = dict(type="code", repo=project, path=path, start_line=number, end_line=number)
        if line_origin(root, ref) == (sha, path):
            return ref, f"{kind} {value}", ()
        # Repeated source lines can have different origins. Bound the Git work per turn.
        break
    return None


def check_change(root, project, changes, refs, answer):
    """Return evidence for a location, never a judgment about who wrote it."""
    if not personal_claim(answer):
        return None
    files = [r for r in refs if r["type"] == "code" and r["path"] in answer]
    supplied = re.findall(r"\b[0-9a-fA-F]{7,40}\b", answer)
    if supplied:
        matches = [sha for sha in changes if sha.startswith(supplied[0].lower())]
        if len(matches) != 1:
            return "unclear", "The supplied revision could not be resolved uniquely.", None
        sha = matches[0]
        refs.append(dict(type="commit", repo=project, commit=sha))
        cited = re.findall(r"\bline\s+#?(\d{1,8})\b", answer, re.I)
        if len(cited) > 1:
            return "unclear", "Which single changed line should we examine first?", None
        cited_line = int(cited[0]) if cited else None
        if cited_line is not None:
            files = [r for r in files if cited_line == r["start_line"]]
        touched = None
        for ref in files:
            origin, path = line_origin(root, ref)
            if origin == sha and path in changes[sha]:
                location = path if path == ref["path"] else f"{path} (now {ref['path']})"
                return "verified", f"The cited line traces to {location} in this revision.", "revision"
            if ref["path"] in changes[sha]:
                touched = ref["path"]
        claimed = claimed_operation(root, project, sha, changes[sha], answer, cited_line)
        if claimed:
            ref, topic, edit = claimed
            refs[:] = [ref] + [r for r in refs if r["type"] != "code"]
            return "verified", "The cited line appears in the change from the parent revision.", "revision", (topic, edit)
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
