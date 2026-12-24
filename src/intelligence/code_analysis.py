"""Extract narrow, checkable facts. No model or candidate code runs here."""
import ast
from decimal import Decimal
from pathlib import PurePosixPath
import re

from src.intelligence.brace_syntax import syntax_operations

LANGUAGES = {".py": "Python", ".java": "Java", ".cpp": "C++", ".cc": "C++", ".hpp": "C++",
             ".js": "JavaScript", ".ts": "TypeScript", ".go": "Go", ".rs": "Rust"}
TOPIC_PREFIXES = ("branch ", "flag ", "rate ", "filter ", "call ")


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
        "Go": r'^\s*import\s+"([^"]+)"',
        "Rust": r"^\s*use\s+([\w:]+)",
    }["JavaScript" if language == "TypeScript" else language]
    for n, line in enumerate(body.split("\n"), 1):
        match = re.match(pattern, line)
        if match:
            add("import_hint", match[1], n)
    return facts




def symbols(text):
    words = re.sub(r"([a-z])([A-Z])", r"\1 \2", text)
    return set(re.findall(r"[a-z][a-z0-9]*", words.lower())) - set(
        "if else true false def in is to for a an and or the of this with self return from as on void new function const let public private int str".split())


def predicate(test, item=None):
    """A single flag, or one attribute on the comprehension variable."""
    negative = isinstance(test, ast.UnaryOp) and isinstance(test.op, ast.Not)
    node = test.operand if negative else test
    if item is None and isinstance(node, ast.Name):
        name = node.id
    elif (item and isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name)
          and node.value.id == item):
        name = node.attr
    else:
        return None
    return ("not " if negative else "") + name


def assignment_fact(node):
    """Recognize single-line expressions whose entire computation can be cited."""
    if node.end_lineno != node.lineno or len(node.targets) != 1 or not isinstance(node.targets[0], ast.Name):
        return None
    target, expr = node.targets[0].id, node.value
    if isinstance(expr, ast.ListComp) and len(expr.generators) == 1:
        gen = expr.generators[0]
        if (not gen.is_async and isinstance(gen.iter, ast.Name) and isinstance(gen.target, ast.Name)
                and isinstance(expr.elt, ast.Name) and expr.elt.id == gen.target.id and len(gen.ifs) == 1):
            test = predicate(gen.ifs[0], gen.target.id)
            if test:
                return "filter", f"{target} from {gen.iter.id} by {test}"
        return None

    bound = ""
    if (isinstance(expr, ast.Call) and isinstance(expr.func, ast.Name)
            and expr.func.id in ("min", "max") and len(expr.args) == 2 and not expr.keywords):
        limit, product = expr.args
        if isinstance(limit, ast.BinOp):
            limit, product = product, limit
        if not isinstance(limit, ast.Constant) or type(limit.value) is not int or limit.value < 0:
            return None
        bound = f" {'capped' if expr.func.id == 'min' else 'floored'} at {limit.value}"
        expr = product
    if not isinstance(expr, ast.BinOp) or not isinstance(expr.op, ast.Mult):
        return None
    base, factor = expr.left, expr.right
    if isinstance(base, ast.Constant):
        base, factor = factor, base
    if (isinstance(base, ast.Name) and isinstance(factor, ast.Constant)
            and type(factor.value) is float and 0 < factor.value < 1):
        percent = format(Decimal(str(factor.value)) * 100, "f").rstrip("0").rstrip(".")
        return "rate", f"{target} = {percent}% of {base.id}{bound}"


def operations(path, body):
    """Read checkable operations without importing the submitted project."""
    if path.endswith(".py"):
        try:
            tree = ast.parse(body)
        except (SyntaxError, RecursionError, ValueError):
            return
        # Do not assume a locally defined min/max is the Python builtin.
        shadowed = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
                shadowed.add(node.id)
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                shadowed.add(node.name)
            elif isinstance(node, ast.arg):
                shadowed.add(node.arg)
            elif isinstance(node, ast.alias):
                shadowed.add(node.asname or node.name)
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign):
                if (isinstance(node.value, ast.Call) and isinstance(node.value.func, ast.Name)
                        and node.value.func.id in shadowed):
                    continue
                fact = assignment_fact(node)
                if fact:
                    yield node.lineno, *fact
            elif isinstance(node, ast.If) and isinstance(node.test, ast.Compare):
                comp = node.test
                if (len(comp.ops) == 1 and isinstance(comp.left, ast.Name)
                        and isinstance(comp.comparators[0], ast.Constant)
                        and type(comp.comparators[0].value) is int
                        and isinstance(comp.ops[0], (ast.Gt, ast.GtE, ast.Lt, ast.LtE, ast.Eq, ast.NotEq))):
                    yield node.lineno, "branch", ast.unparse(comp)
            elif isinstance(node, ast.If) and node.test.end_lineno == node.lineno:
                test = predicate(node.test)
                if test:
                    action = node.body[0]
                    if (isinstance(action, ast.Expr) and action.lineno == node.lineno
                            and isinstance(action.value, ast.Call) and isinstance(action.value.func, ast.Name)):
                        test += " -> " + action.value.func.id
                    yield node.lineno, "flag", test
            elif isinstance(node, ast.Call):
                name = getattr(node.func, "id", None) or getattr(node.func, "attr", None)
                if name and name not in ("print", "len", "str", "int", "super", "range"):
                    yield node.lineno, "call", name
        return
    parsed = syntax_operations(PurePosixPath(path).suffix, body)
    if parsed is not None:
        yield from parsed
        return
    # Retain lexical hints when running directly without the optional grammars.
    stripped = re.sub(r"""/\*.*?\*/|//[^\n]*|\x60[^\x60]*\x60|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\\n])*'""",
                      lambda m: "\n" * m[0].count("\n"), body, flags=re.S)
    for n, line in enumerate(stripped.split("\n"), 1):
        if path.endswith((".cc", ".cpp", ".hpp")) and re.match(r"\s*(?:extern\s+)?template\s+\w", line):
            # Explicit template instantiations declare code, they do not invoke it.
            continue
        branch = re.search(r"\bif\s*\(\s*([a-zA-Z_]\w*\s*(?:>=|<=|==|!=|>|<)\s*\d+)\s*\)", line)
        if not branch and path.endswith((".go", ".rs")):
            branch = re.search(r"\bif\s+([a-zA-Z_]\w*\s*(?:>=|<=|==|!=|>|<)\s*\d+)\s*\{", line)
        if branch:
            yield n, "branch", branch[1]
        for name in re.findall(r"(?:\.|->|::)([A-Za-z_]\w*)\s*\(", line):
            yield n, "call", name
