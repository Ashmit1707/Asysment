"""Check candidate-supplied revisions or locate an explicitly claimed source change."""
import ast
import re
import subprocess

from src.interview.evaluation import UNCERTAIN


CLAIM = re.compile(r"\bi (?:wrote|changed|added|fixed|implemented|built|modified|made)\b", re.I)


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


def check_change(root, project, changes, refs, answer):
    """Return evidence for a location, never a judgment about who wrote it."""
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
    # Uncertainty about the hash need not imply uncertainty about the work.
    claim = re.sub(r"\b(?:forget|forgot|(?:can['’]?t|don['’]?t) (?:exactly )?(?:recall|remember)) "
                   r"(?:the )?(?:commit|hash|revision)\b", "", answer.casefold())
    if not CLAIM.search(answer) or UNCERTAIN.search(claim):
        return None
    for ref in files:
        if not enclosing_function(root, ref, answer):
            continue
        sha = line_revision(root, ref)
        if ref["path"] in changes.get(sha, ()):
            refs.append(dict(type="commit", repo=project, commit=sha))
            return ("verified", "Located the named function and its line history. "
                    "Confirm the claim with a separate behavior check.", "function")
