"""Find the newest commit that replaced existing code and still survives.

Chosen from the shape of the diff only: commit messages are candidate text and
never influence which question is asked.
"""
import os
import re
import subprocess

from src.intelligence.code_analysis import LANGUAGES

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
        return subprocess.check_output(["git", "-c", f"safe.directory={root}", *args], cwd=root,
                                       env=env, timeout=30).decode(errors="replace")

    current = set(git("ls-tree", "-rz", "--name-only", "HEAD").split("\0"))
    for sha in git("rev-list", "--no-merges", "--min-parents=1", f"--max-count={limit}", "HEAD").split():
        patch = git("show", "--format=", "--no-ext-diff", "--no-textconv", "--no-renames", "-U0", sha)
        for part in re.split(r"^diff --git ", patch, flags=re.M)[1:]:
            path = part.split("\n", 1)[0].rsplit(" b/", 1)[-1]
            suffix = os.path.splitext(path)[1]
            if path not in current or suffix not in LANGUAGES or TEST_PATH.search(path):
                continue
            for hunk in re.split(r"^(?=@@ )", part, flags=re.M)[1:]:
                lines = hunk.split("\n")[1:]
                old, new = ([x[1:] for x in lines if x.startswith(c) and not TRIVIAL.match(x[1:])]
                            for c in "-+")
                squash = lambda rows: "".join("".join(rows).split())
                if not old or not new or max(len(old), len(new)) > 20 or squash(old) == squash(new):
                    continue
                # Blame gives the line's position today, or nothing if it was rewritten.
                blame = git("blame", "--line-porcelain", "HEAD", "--", path)
                for owner, number in re.findall(r"^([0-9a-f]{40}) \d+ (\d+)(?: \d+)?\n(?:(?!\t).*\n)*", blame, re.M):
                    if owner == sha:
                        row = git("show", f"HEAD:{path}").split("\n")[int(number) - 1]
                        if row in new and LOGIC.search(STRING.sub('""', row)) and row.strip(" \t{}();"):
                            return {"sha": sha[:8], "path": path, "line": int(number)}
    return None
