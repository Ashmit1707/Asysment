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




def symbols(text):
    words = re.sub(r"([a-z])([A-Z])", r"\1 \2", text)
    return set(re.findall(r"[a-z][a-z0-9]*", words.lower())) - set(
        "if else true false def in is to for a an and or the of this with self return from as on void new function const let public private int str".split())


def operations(path, body):
    """Read call sites and numeric guards without importing the submitted project."""
    if path.endswith(".py"):
        try:
            tree = ast.parse(body)
        except (SyntaxError, RecursionError, ValueError):
            return
        for node in ast.walk(tree):
            if isinstance(node, ast.If) and isinstance(node.test, ast.Compare):
                comp = node.test
                if (len(comp.ops) == 1 and isinstance(comp.left, ast.Name)
                        and isinstance(comp.comparators[0], ast.Constant)
                        and type(comp.comparators[0].value) is int
                        and isinstance(comp.ops[0], (ast.Gt, ast.GtE, ast.Lt, ast.LtE, ast.Eq, ast.NotEq))):
                    yield node.lineno, "branch", ast.unparse(comp)
            elif isinstance(node, ast.Call):
                name = getattr(node.func, "id", None) or getattr(node.func, "attr", None)
                if name and name not in ("print", "len", "str", "int", "super", "range"):
                    yield node.lineno, "call", name
        return
    # Lexical hints for brace languages. Mask comments and string literals.
    stripped = re.sub(r"""/\*.*?\*/|//[^\n]*|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'""",
                      lambda m: "\n" * m[0].count("\n"), body, flags=re.S)
    for n, line in enumerate(stripped.split("\n"), 1):
        branch = re.search(r"\bif\s*\(\s*([a-zA-Z_]\w*\s*(?:>=|<=|==|!=|>|<)\s*\d+)\s*\)", line)
        if branch:
            yield n, "branch", branch[1]
        for name in re.findall(r"(?:\.|->|::)([A-Za-z_]\w*)\s*\(", line):
            yield n, "call", name
