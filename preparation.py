"""Extract narrow, checkable facts. No model or candidate code runs here."""
import ast
from pathlib import PurePosixPath
import re

LANGUAGES = {".py": "Python", ".java": "Java", ".cpp": "C++", ".js": "JavaScript"}


def source_facts(repo, path, body):
    """Return cited dependency edges and definitions, without executing imports."""
    language = LANGUAGES.get(PurePosixPath(path).suffix)
    if not language:
        return []
    facts = []

    def add(kind, value, n):
        facts.append({"language": language, "kind": kind, "value": value,
                      "evidence": {"type": "code", "repo": repo, "path": path,
                                   "start_line": n, "end_line": n}})

    if language == "Python":
        try:
            tree = ast.parse(body)
        except (SyntaxError, ValueError, RecursionError):
            return []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    add("import", alias.name, node.lineno)
            elif isinstance(node, ast.ImportFrom):
                add("import", "." * node.level + (node.module or ""), node.lineno)
            elif isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                add("definition", node.name, node.lineno)
        return facts

    # Lexical hints only. A matched import may be inactive or inside a block comment.
    pattern = {
        "Java": r"^\s*import\s+(?:static\s+)?([\w.*]+);",
        "JavaScript": r"""^\s*(?:import\s+(?:.+?\s+from\s+)?|(?:const|let|var)\s+.+?=\s*require\(\s*)['"]([^'"]+)""",
        "C++": r"""^\s*#\s*include\s*[<"]([^>"]+)""",
    }[language]
    for n, line in enumerate(body.split("\n"), 1):
        match = re.match(pattern, line)
        if match:
            add("import_hint", match[1], n)
    return facts


def test_count_checks(claims, signals):
    """Check only counts reported by a runner, never authorship or test coverage."""
    checks = []
    for claim in claims:
        match = re.search(r"\b(\d+)\s+(?:(?:unit|unittest|api|and)\s+)*tests\b",
                          claim["quote"], re.I)
        if not match:
            continue
        expected = int(match[1])
        counts = []
        for signal in signals:
            found = re.match(r"(?:Ran (\d+) tests?\b|# tests (\d+)$|(\d+) passed, (\d+) failed)",
                             signal["quote"])
            if found:
                counts.append((sum(int(v) for v in found.groups() if v), signal))
        observed = counts[0][0] if len(counts) == 1 else None
        checks.append({"claimed_count": expected, "runner_count": observed,
                       "matches": None if observed is None else expected == observed,
                       "evidence": [claim] + [s for _, s in counts]})
    return checks
