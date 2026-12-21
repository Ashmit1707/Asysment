"""Freeze source evidence before any interviews. Does not import the interviewer."""
import csv
import hashlib
from pathlib import Path
import re
import subprocess
import sys

DATA = Path(__file__).resolve().parents[1] / "doc/benchmarks/baseline-634c501"


def evidence(root):
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=root, text=True, errors="replace")

    history = git("log", "--no-merges", "--format=%H %s", "-n", "100", "--",
                  "*.py", "*.go", "*.rs", "*.js", "*.ts", "*.java", "*.h", "*.hpp", "*.cpp")
    for entry in history.splitlines():
        revision, title = entry.split(" ", 1)
        if re.match(r"(docs?|lint|release|bump|update version|chore)\b", title, re.I):
            continue
        if len(git("rev-list", "--parents", "-1", revision).split()) < 2:
            continue
        patch = git("diff", "--no-renames", "-U0", revision + "^", revision)
        for section in patch.split("\n+++ b/")[1:]:
            path, _, body = section.partition("\n")
            if not path.endswith((".py", ".go", ".rs", ".js", ".ts", ".java", ".h", ".hpp", ".cpp")):
                continue
            if re.search(r"test|spec\.|vendor/|example|bench|generated|node_modules|i18n|translat", path, re.I):
                continue
            if not (root / path).is_file() or (root / path).is_symlink():
                continue
            lines = (root / path).read_text(errors="replace").splitlines()
            for hunk in body.split("\ndiff --git")[0].split("@@ -")[1:]:
                changes = hunk.splitlines()[1:]
                old = [s[1:].strip() for s in changes if s.startswith("-")]
                new = [s[1:].strip() for s in changes if s.startswith("+")]
                if len(old) != 1 or len(new) != 1 or old == new:
                    continue
                before, after = old[0], new[0]
                if any(len(s) < 6 or len(s) > 160 or s.startswith(("/", "*", "#", "import ", "package ", "use ")) for s in (before, after)):
                    continue
                if not re.search(r"[=(<>]", after) or re.search(r"version|:func:|\x60\x60", after, re.I):
                    continue
                matches = [i for i, line in enumerate(lines, 1) if line.strip() == after]
                if len(matches) == 1:
                    return [revision, path, matches[0], before, after, title]
    raise ValueError("No surviving replacement found")


def freeze(lab, split, output):
    entries = [line.split() for line in (DATA / "repositories.txt").read_text().splitlines()]
    assert len(set(repo.lower() for _, repo, _, _ in entries)) == len(entries) == 20
    rows = []
    for _, repo, group, sha in entries:
        if group != split:
            continue
        root = lab / repo
        assert subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip() == sha
        try:
            rows.append([repo, *evidence(root)])
        except ValueError:
            print("Missing change for", repo)
    assert len(rows) == {"dev": 14, "blind": 6}[split]
    with output.open("x", newline="", encoding="utf8") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["repo", "revision", "path", "line", "before", "after", "subject"])
        writer.writerows(rows)
    print(split, len(rows), hashlib.sha256(output.read_bytes()).hexdigest())


if __name__ == "__main__":
    freeze(Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3]))
