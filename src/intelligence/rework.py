"""Find the newest commit that replaced existing code and still survives.

Chosen from the shape of the diff only: commit messages are candidate text and
never influence which question is asked.
"""
import os
import re
import subprocess

from src.intelligence.code_analysis import LANGUAGES
from src.interview.ownership import renames

TEST_PATH = re.compile(r"(^|/)(tests?|spec|__tests__)/|(^|/)test_|[._-](test|spec)\.|Tests?\.\w+$")
TRIVIAL = re.compile(r"^\s*($|#|//|/\*|\*|import\b|from\b|using\b|package\b)")
# A branch, comparison, result or error path: something with a reason behind it.
LOGIC = re.compile(r"^\s*(\}\s*)?(else\s+)?(if|elif|while|for|switch|case|return|throw|raise|catch|except)\b"
                   r"|[\w)\]]\s*%\s*[\w(]|[<>=!]=|&&|\|\|")
STRING = re.compile(r"""("(\\.|[^"\\])*"|'(\\.|[^'\\])*')""")


def latest_rework(root, limit=100):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", GIT_TERMINAL_PROMPT="0")

    def git(*args):
        return subprocess.check_output(["git", "-c", f"safe.directory={root}", "-c", "core.quotePath=false",
                                        *args], cwd=root,
                                       env=env, timeout=30).decode(errors="replace")

    current = set(git("ls-tree", "-rz", "--name-only", "HEAD").split("\0"))
    blame_cache = {}
    for sha in git("rev-list", "--no-merges", "--min-parents=1", f"--max-count={limit}", "HEAD").split():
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
            for hunk in hunks:
                header, *lines = hunk.split("\n")
                location = re.match(r"@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@", header)
                if not location:
                    continue
                old, new = ([x[1:] for x in lines if x.startswith(c) and not TRIVIAL.match(x[1:])]
                            for c in "-+")
                squash = lambda rows: "".join("".join(rows).split())
                if not old or not new or max(len(old), len(new)) > 20 or squash(old) == squash(new):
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
                for owner, original, number, filename, source in origins:
                    offset = int(original) - int(location[1])
                    if owner != sha or filename != original_path or not 0 <= offset < len(added):
                        continue
                    row = added[offset]
                    if row == source and row in new and LOGIC.search(STRING.sub('""', row)) and row.strip(" \t{}();"):
                        return dict(sha=sha[:8], path=path, line=int(number), commit=sha,
                                    before="\n".join(old), after="\n".join(new), anchor=row)
    return None
