"""Check candidate-supplied revisions or locate an explicitly claimed source change."""
import ast
import re
import subprocess

from src.interview.evaluation import UNCERTAIN


CLAIM = re.compile(r"\bi (?:wrote|changed|added|fixed|implemented|built|modified|made)\b", re.I)


def missing_artifacts(root, answer):
    """Look for named artifacts in the supplied checkout, never infer authorship from absence."""
    text = answer.casefold()
    if len(text) > 1500:
        return []
    text = re.sub(r"\bwithout (?:any )?(?:help|assistance|support)\b", "", text)
    text = " ".join(part for part in re.split(r"(?<=[.!?])\s+|\n", text)
                    if not re.search(r"\b(?:not|never|without|no|didn't|ignore|prompt)\b", part))
    technologies = re.findall(r"\b(?:sqlite|postgresql|mysql|redis|mongodb|kafka|docker|react|django|flask)\b", text)
    paths = re.findall(r"\b[\w.-]+(?:/[\w.-]+)*\.(?:py|js|java|cpp|cc|ts|go|rs|sql|html|css|tsx)\b", text)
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


def line_revision(root, ref):
    line = ref["start_line"]
    try:
        blame = subprocess.run(["git", "-c", f"safe.directory={root}", "blame", "--porcelain",
                                "-L", f"{line},{line}", "HEAD", "--", ref["path"]],
                               cwd=root, capture_output=True, timeout=5)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if blame.returncode == 0:
        return blame.stdout.partition(b" ")[0].decode("ascii", "replace")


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
        ref = next((r for r in files if r["path"] in changes[sha]), None)
        if not ref:
            return "unclear", "The revision exists. Identify the file and behavior changed.", None
        return ("verified", f"The revision touches {ref['path']}. Personal authorship remains open.",
                "revision" if line_revision(root, ref) == sha else None)
    for ref in files:
        if not enclosing_function(root, ref, answer):
            continue
        sha = line_revision(root, ref)
        if ref["path"] in changes.get(sha, ()):
            refs.append(dict(type="commit", repo=project, commit=sha))
            return ("verified", "Located the named function and its line history. "
                    "Confirm the claim with a separate behavior check.", "function")
