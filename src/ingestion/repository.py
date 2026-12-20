import os
from pathlib import Path
import re
import subprocess

from src.intelligence.code_analysis import LANGUAGES, operations, symbols


def scan(repo):
    name, root = repo["name"], Path(repo["path"])
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", GIT_TERMINAL_PROMPT="0")

    def git(*args):
        return subprocess.check_output(["git", "-c", f"safe.directory={root}", *args],
                                       cwd=root, env=env, timeout=30).decode(errors="replace")

    history = git("log", "--format=%H %ae", "HEAD").splitlines()
    groups = {}
    for row in history:
        sha, _, email = row.partition(" ")
        groups.setdefault(email, {"type": "commit", "repo": name, "commit": sha})
    changes = git("log", "--format=commit %H", "--no-ext-diff", "--no-textconv", "-U0",
                  "-p", "HEAD", "--", ":(icase)README*")
    provenance = None
    for line in changes.splitlines():
        if line.startswith("commit "):
            commit = line.split()[1]
        elif re.search(r"^-[^-].*\b(?:series|tutorial|adapted from|based on|originally by)\b", line, re.I):
            provenance = {"type": "commit", "repo": name, "commit": commit}
            break

    facts, pending, leads = {}, {}, []
    for entry in git("ls-tree", "-rz", "HEAD").split("\0"):
        if not entry.startswith("100"):
            continue
        _, path = entry.split("\t", 1)
        file = root / path
        if not file.is_file() or not file.resolve().is_relative_to(root.resolve()):
            continue
        language = LANGUAGES.get(file.suffix.lower())
        readme = file.name.lower().startswith("readme")
        if not (language or readme or file.name == "Dockerfile" or file.suffix == ".sql"):
            continue
        body = file.read_text(errors="replace")

        def cite(n):
            return dict(type="code", repo=name, path=path, start_line=n, end_line=n)

        if readme:
            for n, line in enumerate(body.splitlines(), 1):
                if re.match(r"^\s*[-*]\s+\[ \]", line):
                    for word in sorted(symbols(line)):
                        pending.setdefault(word, cite(n))
            continue
        if not body.strip():
            continue
        if re.search(r"(^|/)(tests?/|test_|[^/]*[._]test\.|[^/]*Test\.java|[^/]*\.spec\.)", path):
            facts.setdefault("Test source", ("test|testing|tests", cite(1)))
            continue
        if file.name == "Dockerfile":
            for n, line in enumerate(body.splitlines(), 1):
                if re.match(r"^FROM\s+", line, re.I):
                    facts["Docker build definition"] = ("docker|container", cite(n))
            continue
        if file.suffix == ".sql":
            facts.setdefault("SQL", ("sql|database", cite(1)))
            continue
        line_no = next(n for n, line in enumerate(body.splitlines(), 1) if line.strip())
        facts.setdefault(language, (language.lower(), cite(line_no)))
        for n, kind, value in operations(path, body):
            leads.append((kind, value, cite(n)))
    return facts, pending, list(groups.values()), provenance, leads


def commit_index(repos):
    """Index native Git identifiers only. Commit subjects cannot affect evaluation."""
    result = {}
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", GIT_TERMINAL_PROMPT="0")
    for r in repos:
        output = subprocess.check_output(["git", "-c", "safe.directory=" + str(r["path"]),
            "log", "--format=%H", "--name-only", "--no-renames", "--no-ext-diff", "HEAD"],
            cwd=r["path"], env=env, timeout=30).decode(errors="replace")
        changes = {}
        for line in output.splitlines():
            if re.fullmatch("[a-f0-9]{40}", line):
                paths = changes.setdefault(line, set())
            elif line:
                paths.add(line)
        result[r["name"]] = changes
    return result
