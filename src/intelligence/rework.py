"""Find the newest commit that replaced existing code and still survives.

Chosen from the shape of the diff only: commit messages are candidate text and
never influence which question is asked.
"""
import os
import re
import subprocess

from src.interview.heuristics import disclose
from src.intelligence.code_analysis import LANGUAGES, operations
from src.interview.edit_effect import STR_COMPARISONS, edit_witness
from src.interview.ownership import renames

TEST_PATH = re.compile(r"(^|/)(tests?|spec|__tests__)/|(^|/)test_|[._-](test|spec)\.|Tests?\.\w+$")
TRIVIAL = re.compile(r"^\s*($|#|//|/\*|\*|import\b|from\b|using\b|package\b)")
# A branch, comparison, result or error path: something with a reason behind it.
LOGIC = re.compile(r"^\s*(\}\s*)?(else\s+)?(if|elif|while|for|switch|case|return|throw|raise|catch|except)\b"
                   r"|[\w)\]]\s*%\s*[\w(]|[<>=!]=|&&|\|\|")
STRING = re.compile(r"""("(\\.|[^"\\])*"|'(\\.|[^'\\])*')""")
WITNESS_LIMIT = 60


def condition_witness(before, after, old_line, new_line, suffix):
    """Compare a local integer condition, without inferring the enclosing function's result."""
    predicates = []
    for body, line in ((before, old_line), (after, new_line)):
        if not body:
            return ()
        matches = [value for n, kind, value in operations("source" + suffix, body)
                   if n == line and kind == "branch"]
        if len(matches) != 1:
            return ()
        match = re.fullmatch(r"([A-Za-z_]\w*)\s*(<=|>=|==|!=|<|>)\s*(\d{1,12})", matches[0])
        if not match:
            return ()
        name, op, bound = match.groups()
        predicates.append((name, op, int(bound)))
    old, new = predicates
    if old[0] != new[0] or old == new:
        return ()
    for value in sorted({bound + delta for _, _, bound in predicates for delta in (-1, 0, 1)}):
        was, now = (STR_COMPARISONS[op](value, bound) for _, op, bound in predicates)
        if was != now:
            return ("bool_guard", old[0], old, new, f"When {old[0]} = {value}",
                    was, now, "comparison_change")
    return ()


def design_witness(before, after, old_line, new_line, suffix):
    return (edit_witness(before, after, old_line, new_line, suffix)
            or condition_witness(before, after, old_line, new_line, suffix))


def latest_rework(root, limit=100, *, require_effect=False):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", GIT_TERMINAL_PROMPT="0")

    def git(*args):
        return subprocess.check_output(["git", "-c", f"safe.directory={root}", "-c", "core.quotePath=false",
                                        *args], cwd=root,
                                       env=env, timeout=30).decode(errors="replace")

    current = set(git("ls-tree", "-rz", "--name-only", "HEAD").split("\0"))
    blame_cache = {}
    sources = {}
    checked = 0
    widest = 0

    def describe_search(result):
        disclose(f"Revision selection for {root.name}",
                 f"Largest side inspected: {widest} lines. Behavior checks: {checked}.",
                 f"Up to 20 nontrivial lines per side, {WITNESS_LIMIT} behavior checks.",
                 result, "rework.latest_rework limits the size and number of edits reviewed.")

    def source(revision, path):
        key = f"{revision}:{path}"
        if key not in sources:
            size = int(git("cat-file", "-s", key))
            if size > 256_000:
                disclose("Revision source size", size, "<= 256000 bytes", "Skip oversized snapshot.",
                         "rework.latest_rework bounded source inspection.")
            sources[key] = git("show", key) if size <= 256_000 else ""
        return sources[key]

    revisions = git("rev-list", "--no-merges", "--min-parents=1", f"--max-count={limit}", "HEAD").split()
    disclose(f"Revision search in {root.name}", len(revisions), f"At most {limit} recent non-merge revisions",
             "Search newest first for " + ("a behavior change." if require_effect else "a surviving replacement."),
             "rework.latest_rework bounded history search.")
    for sha in revisions:
        patch = git("show", "--format=", "--no-ext-diff", "--no-textconv", "-M",
                    "--src-prefix=a/", "--dst-prefix=b/", "-U0", sha)
        moved = None
        for part in re.split(r"^diff --git ", patch, flags=re.M)[1:]:
            headers, *hunks = re.split(r"^(?=@@ )", part, flags=re.M)
            destination = re.search(r"^\+\+\+ b/([^\t\n]+)\t?$", headers, re.M)
            if not destination:
                continue
            original_path = destination[1]
            if os.path.splitext(original_path)[1] not in LANGUAGES or TEST_PATH.search(original_path):
                continue
            parent_path = re.search(r"^--- a/([^\t\n]+)\t?$", headers, re.M)
            for hunk in hunks:
                header, *lines = hunk.split("\n")
                location = re.match(r"@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", header)
                if not location:
                    continue
                old, new = ([x[1:] for x in lines if x.startswith(c) and not TRIVIAL.match(x[1:])]
                            for c in "-+")
                squash = lambda rows: "".join("".join(rows).split())
                if not old or not new:
                    continue
                width = max(len(old), len(new))
                widest = max(widest, width)
                if width > 20 or squash(old) == squash(new):
                    continue
                witness = ()
                if require_effect:
                    if not parent_path or location[2] not in (None, "1") or location[4] not in (None, "1"):
                        continue
                    if not any(re.match(r"^\s*(?:if|return)\b", row) for row in new):
                        continue
                    if checked >= WITNESS_LIMIT:
                        describe_search("Stopped at the witness budget.")
                        return None
                    checked += 1
                    old_line, new_line = int(location[1]), int(location[3])
                    suffix = os.path.splitext(original_path)[1]
                    try:
                        before = source(sha + "^", parent_path[1])
                        after = source(sha, original_path)
                        witness = design_witness(before, after, old_line, new_line, suffix)
                    except (OSError, subprocess.SubprocessError, ValueError):
                        continue
                    if not witness:
                        continue
                path = original_path
                if path not in current:
                    if moved is None:
                        try:
                            moved = renames(root, sha, "HEAD")
                        except (OSError, subprocess.TimeoutExpired):
                            moved = {}
                    path = moved.get(path)
                    if (path not in current or os.path.splitext(path)[1] not in LANGUAGES
                            or TEST_PATH.search(path)):
                        continue
                # Blame verifies the original path and locates the surviving line in HEAD.
                if path not in blame_cache:
                    blame_cache[path] = git("blame", "--line-porcelain", "HEAD", "--", path)
                blame = blame_cache[path]
                added = [line[1:] for line in lines if line.startswith("+")]
                origins = re.findall(
                    r"^([0-9a-f]{40}) (\d+) (\d+)(?: \d+)?\n(?:[^\t\n]*\n)*?^filename ([^\n]+)\n\t([^\n]*)",
                    blame, re.M)
                for owner, original, number, filename, blamed_line in origins:
                    offset = int(original) - int(location[3])
                    if owner != sha or filename != original_path or not 0 <= offset < len(added):
                        continue
                    row = added[offset]
                    if row == blamed_line and row in new and LOGIC.search(STRING.sub('""', row)) and row.strip(" \t{}();"):
                        rework = dict(sha=sha[:8], path=path, line=int(number), commit=sha,
                                      before="\n".join(old), after="\n".join(new), anchor=row)
                        if require_effect:
                            try:
                                surviving = design_witness(before, source("HEAD", path), old_line, int(number), suffix)
                            except (OSError, subprocess.SubprocessError, ValueError):
                                continue
                            if witness != surviving:
                                continue
                            rework["witness"] = witness
                        describe_search(f"Selected {sha[:8]}, {width} lines on the larger side.")
                        return rework
    describe_search("No eligible surviving replacement.")
    return None
