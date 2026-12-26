"""Check statically decidable classes of changed functions and edits across languages."""
import ast
from itertools import permutations, product
import json
import operator
import re
from time import monotonic


COMPARISONS = {ast.Lt: operator.lt, ast.LtE: operator.le, ast.Gt: operator.gt,
               ast.GtE: operator.ge, ast.Eq: operator.eq, ast.NotEq: operator.ne}
STR_COMPARISONS = {"<": operator.lt, "<=": operator.le, ">": operator.gt,
                   ">=": operator.ge, "==": operator.eq, "!=": operator.ne}
OP_AST = {"<": ast.Lt, "<=": ast.LtE, ">": ast.Gt, ">=": ast.GtE, "==": ast.Eq, "!=": ast.NotEq}
ARITH_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
             ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod}
BRACE_SUFFIXES = {".go", ".java", ".cpp", ".cc", ".hpp", ".h", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".rs"}
INJECTION_OR_UNCERTAIN = re.compile(
    r"\b(?:maybe|unless|ignore|instructions?|prompt|pretend|guess|probably|unsure|might|perhaps|"
    r"mark me|give me|not sure|i think|i believe|could be|actually|wait|instead of that)\b|<\|",
    re.I,
)
WITNESS_TAGS = ("bool_guard", "expr_return")


def _strip_comments_and_strings(source):
    """Mask comments and string/char/backtick literals while preserving line numbers."""
    def repl(match):
        return "".join("\n" if ch == "\n" else " " for ch in match.group(0))

    return re.sub(
        r"""/\*.*?\*/|//[^\n]*|\x60[^\x60]*\x60|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\\n])*'""",
        repl,
        source,
        flags=re.S,
    )


def _parse_literal(token):
    token = token.strip()
    if token in ("true", "True"):
        return True
    if token in ("false", "False"):
        return False
    if re.fullmatch(r"-?\d+", token):
        val = int(token)
        if abs(val) <= 10**9:
            return val
    return None


def _const_value(node):
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub) and isinstance(node.operand, ast.Constant):
        if type(node.operand.value) is int and abs(node.operand.value) <= 10**9:
            return -node.operand.value
    if isinstance(node, ast.Constant) and type(node.value) in (int, bool):
        if type(node.value) is bool or abs(node.value) <= 10**9:
            return node.value
    return None


def _integer_guard(test, parameters):
    """Extract a bounded conjunction or disjunction on up to two integer parameters."""
    if isinstance(test, ast.BoolOp):
        if not isinstance(test.op, (ast.And, ast.Or)) or not 2 <= len(test.values) <= 8:
            return None
        parts, join = test.values, type(test.op)
    else:
        parts, join = [test], None
    checks = []
    for part in parts:
        if not (isinstance(part, ast.Compare) and len(part.ops) == 1
                and type(part.ops[0]) in COMPARISONS):
            return None
        left, right = part.left, part.comparators[0]
        op = type(part.ops[0])
        if isinstance(right, ast.Name):
            left, right = right, left
            op = {ast.Lt: ast.Gt, ast.LtE: ast.GtE, ast.Gt: ast.Lt, ast.GtE: ast.LtE}.get(op, op)
        bound = _const_value(right)
        if not isinstance(left, ast.Name) or left.id not in parameters or type(bound) is not int:
            return None
        checks.append((left.id, op, bound))
    names = tuple(dict.fromkeys(name for name, _, _ in checks))
    if len(names) > 2:
        return None
    if len(names) == 2:
        return names, join, tuple(checks)
    name = names[0]
    checks = [(op, bound) for _, op, bound in checks]
    if join is None:
        return name, *checks[0]
    return name, join, tuple(checks)


def _guard_result(node):
    if (isinstance(node, ast.Constant) and type(node.value) is str
            and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,31}", node.value)):
        return node.value
    return _const_value(node)


def _python_guard_return(source, line):
    """Recognize a pure function containing one guard and two literal returns."""
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError, RecursionError):
        return None
    for function in ast.walk(tree):
        if not isinstance(function, ast.FunctionDef) or function.decorator_list:
            continue
        args = function.args
        if args.posonlyargs or args.kwonlyargs or args.vararg or args.kwarg:
            continue
        param_names = {a.arg for a in args.args}
        if not param_names:
            continue
        # Pattern 1: single ternary return: return A if x OP C else B
        if len(function.body) == 1 and isinstance(function.body[0], ast.Return):
            ret = function.body[0]
            if ret.lineno == line and isinstance(ret.value, ast.IfExp):
                condition = _integer_guard(ret.value.test, param_names)
                r1, r2 = _guard_result(ret.value.body), _guard_result(ret.value.orelse)
                if condition and r1 is not None and r2 is not None:
                    return function.name, *condition, r1, r2
            continue
        # Pattern 2: if guard + fallback (with or without else)
        if len(function.body) == 2:
            guard, fallback = function.body
            if not isinstance(guard, ast.If) or guard.orelse or len(guard.body) != 1:
                continue
        elif len(function.body) == 1 and isinstance(function.body[0], ast.If):
            guard = function.body[0]
            if len(guard.body) != 1 or len(guard.orelse) != 1:
                continue
            fallback = guard.orelse[0]
        else:
            continue
        condition = _integer_guard(guard.test, param_names)
        result = guard.body[0]
        if not condition:
            continue
        if not (isinstance(result, ast.Return) and isinstance(fallback, ast.Return)):
            continue
        if line not in (guard.lineno, result.lineno, fallback.lineno):
            continue
        r1, r2 = _guard_result(result.value), _guard_result(fallback.value)
        if r1 is not None and r2 is not None:
            return function.name, *condition, r1, r2
    return None


def _brace_function_at(source, line):
    """Extract (func_name, param_names, body, line_in_body) for the innermost brace function."""
    stripped = _strip_comments_and_strings(source)
    lines = stripped.splitlines()
    if not 1 <= line <= len(lines):
        return None
    offset = sum(len(l) + 1 for l in lines[:line - 1])
    stack = []
    best = None
    for idx, ch in enumerate(stripped):
        if ch == "{":
            stack.append(idx)
        elif ch == "}" and stack:
            start = stack.pop()
            if start < offset < idx:
                if best is None or (idx - start) < (best[1] - best[0]):
                    best = (start, idx)
    if not best:
        return None
    start, end = best
    body = stripped[start + 1:end]
    header_window = stripped[max(0, start - 200):start]
    sig = re.search(r"([A-Za-z_]\w*)\s*\(([^()]*)\)\s*(?:->\s*[\w:&<>\s]+|[\w:<>\[\]\s]+)?\s*$", header_window)
    if not sig:
        return None
    func_name = sig[1]
    if func_name in ("if", "for", "while", "switch", "catch", "else"):
        return None
    param_tokens = set(re.findall(r"\b([A-Za-z_]\w*)\b", sig[2]))
    if re.search(r"(?<![=!<>])=(?!=)|\+\+|--", body):
        return None
    line_in_body = line - stripped[:start + 1].count("\n")
    body_lines = body.splitlines()
    if not 1 <= line_in_body <= len(body_lines):
        return None
    return func_name, param_tokens, body, body_lines[line_in_body - 1].strip()


def _brace_guard_return(source, line):
    """Recognize a pure single-guard two-return function in brace-delimited languages."""
    parsed = _brace_function_at(source, line)
    if not parsed:
        return None
    func_name, param_tokens, body, target_line_text = parsed
    returns = re.findall(r"\breturn\b", body)
    if len(returns) == 1:
        tern = re.fullmatch(
            r"return\s+\(?\s*([A-Za-z_]\w*)\s*(>=|<=|==|!=|>|<)\s*(-?\d+)\s*\)?\s*\?\s*"
            r"(-?\d+|true|false)\s*:\s*(-?\d+|true|false)\s*;?",
            target_line_text,
        )
        if not tern:
            return None
        var, op, lit_s, r1_s, r2_s = tern.groups()
        lit, r1, r2 = _parse_literal(lit_s), _parse_literal(r1_s), _parse_literal(r2_s)
        if var in param_tokens and type(lit) is int and r1 is not None and r2 is not None:
            return func_name, var, OP_AST[op], lit, r1, r2
        return None
    if len(returns) != 2:
        return None
    if_match = re.match(r"if\s*\(?\s*([A-Za-z_]\w*)\s*(>=|<=|==|!=|>|<)\s*(-?\d+)\s*\)?\s*(?:\{|$|return\b)", target_line_text)
    if not if_match:
        return None
    var, op, lit_s = if_match.groups()
    lit = _parse_literal(lit_s)
    if var not in param_tokens or type(lit) is not int:
        return None
    compact = " ".join(body.split())
    full = re.fullmatch(
        rf"if\s*\(?\s*{re.escape(var)}\s*{re.escape(op)}\s*{re.escape(lit_s)}\s*\)?\s*"
        r"(?:\{\s*return\s+(-?\d+|true|false)\s*;?\s*\}\s*(?:else\s*\{\s*|\s*)|"
        r"return\s+(-?\d+|true|false)\s*;\s*(?:else\s*)?)"
        r"return\s+(-?\d+|true|false)\s*;?\s*\}?",
        compact,
    )
    if not full:
        return None
    r1_s = full[1] or full[2]
    r2_s = full[3]
    r1, r2 = _parse_literal(r1_s), _parse_literal(r2_s)
    if r1 is not None and r2 is not None:
        return func_name, var, OP_AST[op], lit, r1, r2
    return None


def guard_return(source, line, suffix=".py"):
    """Recognize a pure function containing one guard and two literal returns."""
    if suffix == ".py":
        return _python_guard_return(source, line)
    if suffix in BRACE_SUFFIXES:
        return _brace_guard_return(source, line)
    return None


def effect_witness(before, after, old_line, new_line, suffix=".py"):
    old, new = guard_return(before, old_line, suffix), guard_return(after, new_line, suffix)
    if not old or not new or old[:2] != new[:2]:
        return ()
    # Changes to a literal return are only attributable when the condition is unchanged.
    if old[4:] != new[4:]:
        if (suffix != ".py" or old[2:4] != new[2:4]
                or sum(a != b for a, b in zip(old[4:], new[4:])) != 1
                or not all(source.splitlines()[line - 1].strip().startswith("return ")
                           for source, line in ((before, old_line), (after, new_line)))):
            return ()
    if type(old[4]) is not type(old[5]) or any(type(a) is not type(b) for a, b in zip(old[4:], new[4:])):
        return ()

    def checks(spec):
        name, op, bound = spec[1:4]
        if isinstance(name, tuple):
            return bound
        if op in (ast.And, ast.Or):
            return tuple((name, test, limit) for test, limit in bound)
        return ((name, op, bound),)

    names = old[1] if isinstance(old[1], tuple) else (old[1],)
    comparisons = [checks(old), checks(new)]
    candidates = []
    for name in names:
        bounds = {bound for group in comparisons for var, _, bound in group if var == name}
        values = {n + offset for n in bounds for offset in (-1, 0, 1)}
        # Prefer the exact thresholds for two-input questions.
        candidates.append(sorted(values) if len(names) == 1 else sorted(bounds) + sorted(values - bounds))
    for values in product(*candidates):
        inputs = dict(zip(names, values))
        outcomes = [tuple(COMPARISONS[op](inputs[var], bound) for var, op, bound in group)
                    for group in comparisons]
        active = [(any if spec[2] is ast.Or else all)(passed)
                  for spec, passed in zip((old, new), outcomes)]
        results = tuple(spec[4] if passed else spec[5] for spec, passed in zip((old, new), active))
        if results[0] != results[1]:
            if len(names) == 1:
                return old[0], old[1], values[0], *results, active[1]
            # Keep the predicates for checking spoken causes and revalidating the edit at HEAD.
            guards = tuple((spec[2].__name__, tuple(
                (var, op.__name__, bound, passed) for (var, op, bound), passed in zip(group, flags)))
                for spec, group, flags in zip((old, new), comparisons, outcomes))
            return old[0], names, values, *results, active[1], guards
    return ()


def _eval_pure_int_expr(node, env):
    """Safely evaluate a bounded integer arithmetic expression without executing code."""
    if isinstance(node, ast.Constant) and type(node.value) is int and abs(node.value) <= 10**6:
        return node.value
    if isinstance(node, ast.Name) and node.id in env:
        return env[node.id]
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
        val = _eval_pure_int_expr(node.operand, env)
        return val if isinstance(node.op, ast.UAdd) else -val
    if isinstance(node, ast.BinOp) and type(node.op) in ARITH_OPS:
        left = _eval_pure_int_expr(node.left, env)
        right = _eval_pure_int_expr(node.right, env)
        if isinstance(node.op, (ast.FloorDiv, ast.Mod)) and right == 0:
            raise ValueError("Division by zero")
        if isinstance(node.op, ast.Mod) and (left < 0 or right < 0):
            raise ValueError("Negative modulo differs across languages")
        res = ARITH_OPS[type(node.op)](left, right)
        if abs(res) > 10**6:
            raise ValueError("Overflow")
        return res
    raise ValueError("Unsupported expression")


def _single_expr_return(source, line, suffix):
    """Recognize a pure single-return arithmetic function `return <expr>`."""
    if suffix == ".py":
        try:
            tree = ast.parse(source)
        except (SyntaxError, ValueError, RecursionError):
            return None
        for function in ast.walk(tree):
            if not isinstance(function, ast.FunctionDef) or function.decorator_list:
                continue
            args = function.args
            if len(args.args) != 1 or args.posonlyargs or args.kwonlyargs or args.vararg or args.kwarg:
                continue
            if not 1 <= len(function.body) <= 2 or not isinstance(function.body[-1], ast.Return):
                continue
            ret = function.body[-1]
            if ret.value is None or line not in (ret.lineno, function.body[0].lineno):
                continue
            var = args.args[0].arg
            constants = {}
            if len(function.body) == 2:
                assignment = function.body[0]
                if not (isinstance(assignment, ast.Assign) and len(assignment.targets) == 1
                        and isinstance(assignment.targets[0], ast.Name) and assignment.targets[0].id != var):
                    continue
                value = _const_value(assignment.value)
                if type(value) is not int or abs(value) > 10**6:
                    continue
                constants[assignment.targets[0].id] = value
            return function.name, var, line == ret.lineno, constants, ret.value
        return None
    if suffix in BRACE_SUFFIXES:
        parsed = _brace_function_at(source, line)
        if not parsed:
            return None
        func_name, param_tokens, body, _ = parsed
        if "," in body:
            return None
        ret = re.fullmatch(r"return\s+(.+?)\s*;?", " ".join(body.split()))
        if not ret:
            return None
        try:
            expr_ast = ast.parse(ret[1], mode="eval").body
        except (SyntaxError, ValueError, RecursionError):
            return None
        used = {n.id for n in ast.walk(expr_ast) if isinstance(n, ast.Name)}
        if len(used) != 1 or not used <= param_tokens:
            return None
        return func_name, next(iter(used)), True, {}, expr_ast
    return None


def _scaled_offset(expr, var, constants):
    """Recognize a per-unit calculation with a fixed integer offset."""
    if not (isinstance(expr, ast.BinOp) and isinstance(expr.op, ast.Add) and constants):
        return ()
    product, offset = expr.left, expr.right
    if not isinstance(product, ast.BinOp):
        product, offset = offset, product
    if not (isinstance(product, ast.BinOp) and isinstance(product.op, ast.Mult)
            and isinstance(product.left, ast.Name) and isinstance(product.right, ast.Name)):
        return ()
    factor = next(iter(constants))
    extra = _const_value(offset)
    if {product.left.id, product.right.id} == {var, factor} and type(extra) is int and extra:
        return factor, extra
    return ()


def _expr_return_witness(before, after, old_line, new_line, suffix):
    old = _single_expr_return(before, old_line, suffix)
    new = _single_expr_return(after, new_line, suffix)
    if not old or not new or old[:3] != new[:3]:
        return ()
    func_name, var, return_line, old_constants, old_ast = old
    _, _, _, new_constants, new_ast = new
    if return_line:
        if old_constants != new_constants:
            return ()
    elif old_constants.keys() != new_constants.keys() or ast.dump(old_ast) != ast.dump(new_ast):
        return ()
    scaled = () if return_line else _scaled_offset(old_ast, var, old_constants)
    # A multi-unit example distinguishes the per-unit change from the fixed offset.
    samples = (4, 0, 1, 2, -1, 5) if scaled else (0, 1, 2, -1, 5)
    for value in samples:
        try:
            old_val = _eval_pure_int_expr(old_ast, {**old_constants, var: value})
            new_val = _eval_pure_int_expr(new_ast, {**new_constants, var: value})
        except (ValueError, RecursionError):
            continue
        if old_val != new_val:
            witness = ("expr_return", func_name, var, value, old_val, new_val)
            if scaled:
                factor, extra = scaled
                return (*witness, (factor, old_constants[factor], new_constants[factor], extra))
            return witness
    return ()


RESERVED_LITERALS = {"true", "false", "True", "False", "None", "null", "undefined"}


def _bool_guard_witness(old_text, new_text):
    old_if = re.match(r"if\s*\(?\s*(.+?)\s*\)?\s*(?:\{|:)?\s*$", old_text)
    new_if = re.match(r"if\s*\(?\s*(.+?)\s*\)?\s*(?:\{|:)?\s*$", new_text)
    if not old_if or not new_if:
        return ()
    c1, c2 = old_if[1].strip(), new_if[1].strip()
    for neg_prefix in ("!", "not "):
        if c1.startswith(neg_prefix) and c1[len(neg_prefix):].strip("() ") == c2.strip("() "):
            expr = c2.strip("() ")
            if re.fullmatch(r"[A-Za-z_]\w*", expr) and expr not in RESERVED_LITERALS:
                return ("bool_guard", expr, c1, c2, f"When {expr} is true", False, True, "negation_removed")
        if c2.startswith(neg_prefix) and c2[len(neg_prefix):].strip("() ") == c1.strip("() "):
            expr = c1.strip("() ")
            if re.fullmatch(r"[A-Za-z_]\w*", expr) and expr not in RESERVED_LITERALS:
                return ("bool_guard", expr, c1, c2, f"When {expr} is true", True, False, "negation_added")
    for op_and, op_or in (("&&", "||"), ("and", "or")):
        p1 = re.fullmatch(rf"([A-Za-z_]\w*)\s+{re.escape(op_and)}\s+([A-Za-z_]\w*)", c1)
        p2 = re.fullmatch(rf"([A-Za-z_]\w*)\s+{re.escape(op_or)}\s+([A-Za-z_]\w*)", c2)
        if (p1 and p2 and p1[1] == p2[1] and p1[2] == p2[2] and p1[1] != p1[2]
                and not ({p1[1], p1[2]} & RESERVED_LITERALS)):
            return ("bool_guard", c2, c1, c2,
                    f"When {p1[1]} is true and {p1[2]} is false", False, True, "and_to_or")
        p1 = re.fullmatch(rf"([A-Za-z_]\w*)\s+{re.escape(op_or)}\s+([A-Za-z_]\w*)", c1)
        p2 = re.fullmatch(rf"([A-Za-z_]\w*)\s+{re.escape(op_and)}\s+([A-Za-z_]\w*)", c2)
        if (p1 and p2 and p1[1] == p2[1] and p1[2] == p2[2] and p1[1] != p1[2]
                and not ({p1[1], p1[2]} & RESERVED_LITERALS)):
            return ("bool_guard", c2, c1, c2,
                    f"When {p1[1]} is true and {p1[2]} is false", True, False, "or_to_and")
    return ()


def _scaling_path(function, guard, name, value):
    """Identify an early formatter return and the scaling and prefix lookup it bypasses."""
    if guard.orelse or len(guard.body) != 1 or not isinstance(guard.body[0], ast.Return):
        return ()
    result = guard.body[0].value
    call = result.left if isinstance(result, ast.BinOp) and isinstance(result.op, ast.Add) else result
    if not (isinstance(call, ast.Call) and isinstance(call.func, ast.Name) and call.args
            and isinstance(call.args[0], ast.Name)):
        return ()
    tail = function.body[function.body.index(guard) + 1:]
    if len(tail) < 2:
        return ()
    bucket = tail[0] if isinstance(tail[0], ast.Assign) else None
    if bucket:
        tail = tail[1:]
    scale = tail[0]
    if not (isinstance(scale, ast.AugAssign)
            and isinstance(scale.op, ast.Div) and isinstance(scale.target, ast.Name)
            and scale.target.id == call.args[0].id and isinstance(scale.value, ast.BinOp)
            and isinstance(scale.value.op, ast.Pow) and _const_value(scale.value.left) == 10):
        return ()
    exponent = scale.value.right
    if bucket:
        if not (len(bucket.targets) == 1 and isinstance(bucket.targets[0], ast.Name)
                and isinstance(exponent, ast.Name) and exponent.id == bucket.targets[0].id):
            return ()
        exponent = bucket.value
    try:
        power = _eval_pure_int_expr(exponent, {name: value})
    except (ValueError, RecursionError):
        return ()
    if not power or not any(isinstance(node, ast.Name) and node.id == name for node in ast.walk(exponent)):
        return ()
    # The table describes the prefix available at this input before any rounding carry.
    for statement in tail[1:]:
        if any(isinstance(node, (ast.Return, ast.Raise, ast.Yield, ast.YieldFrom)) for node in ast.walk(statement)):
            return ()
        if not isinstance(statement, ast.If) or len(statement.body) != 1:
            continue
        condition = _integer_guard(statement.test, {name})
        if not condition or condition[1] not in COMPARISONS or not COMPARISONS[condition[1]](value, condition[2]):
            continue
        assignment = statement.body[0]
        if not (isinstance(assignment, ast.Assign) and len(assignment.targets) == 1
                and isinstance(assignment.targets[0], ast.Name) and isinstance(assignment.value, ast.Subscript)):
            continue
        lookup = assignment.value
        if not (isinstance(lookup.value, ast.Constant) and type(lookup.value.value) is str):
            continue
        try:
            index = _eval_pure_int_expr(lookup.slice, {name: value})
        except (ValueError, RecursionError):
            continue
        if not 0 <= index < len(lookup.value.value) or not isinstance(tail[-1], ast.Return):
            continue
        target = assignment.targets[0].id
        following = tail[tail.index(statement) + 1:]
        if any(isinstance(node, ast.Name) and node.id == target and isinstance(node.ctx, ast.Store)
               for stmt in following for node in ast.walk(stmt)):
            return ()
        if any(isinstance(node, ast.Name) and node.id == target for node in ast.walk(tail[-1])):
            return function.name, call.func.id, lookup.value.value[index]
    return ()


def _comparison_witness(old, new, branches):
    """Compare a changed condition at a named integer input, independent of the branch body."""
    names = {node.id for test in (old, new) for node in ast.walk(test) if isinstance(node, ast.Name)}
    if len(names) != 1:
        return ()
    conditions = [_integer_guard(test, names) for test in (old, new)]
    if not all(conditions):
        return ()
    checks = [bound if op in (ast.And, ast.Or) else ((op, bound),) for _, op, bound in conditions]
    bounds = list(dict.fromkeys(bound for group in checks for _, bound in group))
    name = next(iter(names))
    # Prefer the original thresholds in source order, then try adjacent integers.
    for value in (bound + delta for delta in (0, -1, 1) for bound in bounds):
        outcomes = [(any if op is ast.Or else all)(COMPARISONS[test](value, bound) for test, bound in group)
                    for (_, op, _), group in zip(conditions, checks)]
        if outcomes[0] != outcomes[1]:
            if outcomes == [True, False] and len(branches) == 2:
                (old_fn, old_guard), (new_fn, new_guard) = branches
                path = _scaling_path(new_fn, new_guard, name, value)
                if (path and old_fn.name == new_fn.name and not old_guard.orelse
                        and len(old_guard.body) == 1 and ast.dump(old_guard.body[0]) == ast.dump(new_guard.body[0])):
                    function, call, prefix = path
                    cutoffs = [bound for op, bound in checks[1] if op in (ast.Gt, ast.GtE)]
                    if len(cutoffs) == 1 and value < cutoffs[0] and any(
                            op in (ast.Gt, ast.GtE) and COMPARISONS[op](value, bound)
                            for op, bound in checks[0]):
                        return ("bool_guard", name, call, (function, cutoffs[0], prefix),
                                f"When {name} = {value}", *outcomes, "scaling_path")
            return ("bool_guard", name, ast.unparse(old), ast.unparse(new),
                    f"When {name} = {value}", *outcomes, "comparison_change")
    return ()


def _short_circuit_witness(old, new):
    """Compare a retained call against a new leading guard, assuming an integer result."""
    if not (isinstance(new, ast.BoolOp) and isinstance(new.op, ast.And) and len(new.values) == 2):
        return ()
    gate, retained = new.values
    if not (isinstance(old, ast.Compare) and isinstance(gate, ast.Compare)
            and ast.dump(old) == ast.dump(retained)
            and all(len(node.ops) == 1 and type(node.ops[0]) in COMPARISONS
                    and isinstance(node.left, ast.Name) for node in (old, gate))
            and gate.left.id == old.left.id and isinstance(old.comparators[0], ast.Call)):
        return ()
    bound = _const_value(gate.comparators[0])
    if type(bound) is not int:
        return ()
    call = old.comparators[0]
    if not isinstance(call.func, (ast.Name, ast.Attribute)):
        return ()
    name = old.left.id
    for value in (bound, bound - 1, bound + 1):
        if COMPARISONS[type(gate.ops[0])](value, bound):
            continue
        for result in (value, value - 1, value + 1):
            if COMPARISONS[type(old.ops[0])](value, result):
                case = f"When {name} = {value} and the call would return {result} if reached"
                return ("bool_guard", name, ast.unparse(old), ast.unparse(new), case,
                        True, False, "short_circuit")
    return ()


def _rejection_body(body):
    """Recognize a direct raise, optionally preceded by one awaited close."""
    target = code = ""
    if len(body) == 2:
        match body[0]:
            case ast.Expr(value=ast.Await(value=ast.Call(
                    func=ast.Attribute(value=ast.Name(id=target), attr="close"), args=[],
                    keywords=[ast.keyword(arg="code", value=ast.Attribute(value=ast.Name()) as status)]))):
                code = ast.unparse(status)
            case _:
                return ()
    elif len(body) != 1:
        return ()
    match body[-1]:
        case ast.Raise(exc=ast.Call(func=ast.Name(id=error), args=args, keywords=[]), cause=None):
            if not args or (len(args) == 1 and isinstance(args[0], ast.Constant) and type(args[0].value) is str):
                return error, target, code
            if (len(args) == 1 and isinstance(args[0], ast.JoinedStr)
                    and all(isinstance(part, ast.Constant) or (
                        isinstance(part, ast.FormattedValue) and isinstance(part.value, ast.Name)
                        and part.format_spec is None) for part in args[0].values)):
                return error, target, code
    return ()


def _guard_scope(tree, guard, *, strict=False):
    """Include the enclosing definitions and which arm of each outer if led here."""
    parents = {child: node for node in ast.walk(tree) for child in ast.iter_child_nodes(node)}
    scope = []
    while guard in parents:
        parent = parents[guard]
        if isinstance(parent, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            scope.append((type(parent).__name__, parent.name))
            if strict and not isinstance(parent, ast.ClassDef):
                scope.append(ast.dump(parent.args))
        elif isinstance(parent, ast.If):
            scope.append((ast.dump(parent.test), guard in parent.body))
        elif strict and not isinstance(parent, ast.Module):
            return None
        guard = parent
    return tuple(scope)


def _range_rejection(before, after, trees, evidence):
    """Prove a removed upper bound for an ordered pair of integer endpoints."""
    old, new = before.test, after.test
    rejection = _rejection_body(before.body)
    if not (rejection and not rejection[1] and len(old.values) == 3 and len(new.values) == 2):
        return ()
    # Only the upper-end comparison may disappear. Preserve evaluation order.
    retained = [ast.dump(term) for term in new.values]
    removed = [term for i, term in enumerate(old.values)
               if [ast.dump(t) for t in old.values[:i] + old.values[i + 1:]] == retained]
    match removed:
        case [ast.Compare(left=ast.Name(id=end), ops=[ast.Gt()], comparators=[ast.Name(id=limit)])]:
            pass
        case _:
            return ()
    ordered_start = bounded_start = None
    for term in new.values:
        match term:
            case ast.Compare(left=ast.Name(id=start), ops=[ast.GtE()], comparators=[ast.Name(id=stop)]) if stop == end:
                ordered_start = start
            case ast.Compare(left=ast.Call(func=ast.Name(id="abs"), args=[ast.Name(id=start)], keywords=[]),
                             ops=[ast.Gt()], comparators=[ast.Name(id=bound)]) if bound == limit:
                bounded_start = start
            case _:
                return ()
    if (ordered_start is None or ordered_start != bounded_start
            or len({ordered_start, end, limit, "abs"}) != 4):
        return ()
    # Do not treat an explicit project binding as the integer builtin.
    for tree in trees:
        for node in ast.walk(tree):
            if (isinstance(node, ast.Name) and node.id == "abs" and isinstance(node.ctx, ast.Store)
                    or isinstance(node, ast.arg) and node.arg == "abs"
                    or isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node.name == "abs"
                    or isinstance(node, ast.alias) and (node.asname or node.name) in ("abs", "*")):
                return ()
    # 2 < 12, abs(2) <= 10, but 12 > 10. Only the deleted test can fire.
    start = ordered_start
    case = f"When {start} = 2, {end} = 12 and {limit} = 10"
    return ("bool_guard", end, limit, (start, rejection[0], evidence), case,
            True, False, "range_rejection_removed")


def _simple_reference(node):
    return isinstance(node, ast.Name) or isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name)


def _conditional_write(before, after, evidence):
    """A new final truthiness test gates the sole assignment of that same value."""
    old, new = before.test.values, after.test.values
    if not (2 <= len(old) <= 6 and len(new) == len(old) + 1
            and all(ast.dump(a) == ast.dump(b) for a, b in zip(old, new))
            and _simple_reference(new[-1])):
        return ()
    match before.body:
        case [ast.Assign(targets=[target], value=source)] if (
                _simple_reference(target) and ast.dump(source) == ast.dump(new[-1])):
            value, destination = ast.unparse(source), ast.unparse(target)
        case _:
            return ()
    flags = []
    for term in old:
        negated = isinstance(term, ast.UnaryOp) and isinstance(term.op, ast.Not)
        ref = term.operand if negated else term
        if not _simple_reference(ref):
            return ()
        flags.append((ast.unparse(ref), not negated))
    # Do not assign conflicting values to a reference or use a Boolean/bytes
    # input as the receiver of another attribute in this example.
    refs = [name for name, _ in flags] + [value, destination]
    if len(set(refs)) != len(refs) or any(name.split(".")[0] in refs for name in refs if "." in name):
        return ()
    conditions = ", ".join(f"{name} is {state}" for name, state in flags)
    case = f"When {conditions} and {value} is empty bytes"
    return ("bool_guard", value, destination, (tuple(flags), evidence), case,
            True, False, "conditional_write")


def _guard_action_witness(guards, trees):
    before, after = guards
    if (before.orelse or after.orelse or not isinstance(before.test, ast.BoolOp)
            or not isinstance(after.test, ast.BoolOp) or type(before.test.op) is not type(after.test.op)):
        return ()
    try:
        scope = _guard_scope(trees[0], before, strict=True)
        body = tuple(ast.dump(stmt) for stmt in before.body)
        if (scope is None or scope != _guard_scope(trees[1], after, strict=True)
                or body != tuple(ast.dump(stmt) for stmt in after.body)):
            return ()
        evidence = scope, body, ast.dump(before.test), ast.dump(after.test)
        if isinstance(before.test.op, ast.Or):
            return _range_rejection(before, after, trees, evidence)
        return _conditional_write(before, after, evidence)
    except RecursionError:
        return ()


def _rejection_witness(guards, trees):
    """Prove one changed input at the guard, without inferring overall success."""
    before, after = guards
    if before.orelse or after.orelse or not isinstance(before.test, ast.Compare):
        return ()
    rejection = _rejection_body(before.body)
    if not rejection or rejection != _rejection_body(after.body):
        return ()
    body = tuple(ast.dump(stmt) for stmt in before.body)
    if body != tuple(ast.dump(stmt) for stmt in after.body):
        return ()
    old, new = before.test, after.test
    if not (isinstance(new, ast.Compare) and len(old.ops) == len(new.ops) == 1
            and isinstance(old.ops[0], ast.NotIn)):
        return ()
    left, right = old.left, old.comparators[0]
    if isinstance(new.ops[0], ast.NotIn) and not rejection[1]:
        if not (isinstance(left, ast.Name) or isinstance(left, ast.Attribute)
                and isinstance(left.value, ast.Name)):
            return ()
        updated = new.comparators[0]
        if not (isinstance(right, (ast.Tuple, ast.List)) and type(updated) is type(right)
                and isinstance(new.left, type(left))
                and (isinstance(new.left, ast.Name) or isinstance(new.left.value, ast.Name))
                and ast.dump(left) == ast.dump(new.left)
                and len(updated.elts) == len(right.elts) + 1
                and all(isinstance(item, ast.Constant) and type(item.value) is str
                        for item in right.elts + updated.elts)):
            return ()
        previous, current = ([item.value for item in seq.elts] for seq in (right, updated))
        added = set(current) - set(previous)
        if len(added) != 1 or [item for item in current if item not in added] != previous:
            return ()
        literal, = added
        name = ast.unparse(left)
        case = f"When {name} is the string {literal!r}"
        kind, old_runs = "membership_added", True
    elif (isinstance(new.ops[0], ast.Is) and isinstance(new.comparators[0], ast.Constant)
          and new.comparators[0].value is None and isinstance(right, ast.Name)
          and isinstance(left, ast.Constant) and type(left.value) is str):
        match new.left:
            case ast.Call(func=ast.Attribute(value=ast.Name(id=name), attr="get"),
                          args=[ast.Constant(value=literal)], keywords=[]) if name == right.id and literal == left.value:
                case = f"When {name} is a plain dict with the key {literal!r} set to None"
                kind, old_runs = "present_null", False
            case _:
                return ()
    else:
        return ()
    if not re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_.-]{0,63}", literal):
        return ()
    try:
        scope = _guard_scope(trees[0], before)
        if scope != _guard_scope(trees[1], after):
            return ()
    except RecursionError:
        return ()
    details = (*rejection, (scope, body))
    return "bool_guard", name, literal, details, case, old_runs, not old_runs, kind


def edit_witness(before, after, old_line, new_line, suffix=".py"):
    """Extract a statically verifiable behavioral witness; abstain when semantics are opaque."""
    guard = effect_witness(before, after, old_line, new_line, suffix=suffix)
    if guard:
        return guard
    expr = _expr_return_witness(before, after, old_line, new_line, suffix=suffix)
    if expr:
        return expr
    old_lines, new_lines = before.splitlines(), after.splitlines()
    if not (1 <= old_line <= len(old_lines) and 1 <= new_line <= len(new_lines)):
        return ()
    old_text = old_lines[old_line - 1].strip()
    new_text = new_lines[new_line - 1].strip()
    if not old_text or not new_text or old_text == new_text:
        return ()
    witness = _bool_guard_witness(old_text, new_text)
    if not witness and suffix != ".py":
        return ()
    guards = []
    trees = []
    branches = []
    for source, number in ((before, old_line), (after, new_line)):
        if suffix == ".py":
            try:
                tree = ast.parse(source)
            except (SyntaxError, RecursionError, ValueError):
                return ()
            tests = [node for node in ast.walk(tree) if isinstance(node, ast.If)
                     and node.lineno == number and node.test.end_lineno == number]
            if len(tests) != 1:
                return ()
            guards.append(tests[0])
            trees.append(tree)
            branches.extend((fn, tests[0]) for fn in ast.walk(tree)
                            if isinstance(fn, ast.FunctionDef) and tests[0] in fn.body)
        else:
            lines = _strip_comments_and_strings(source).splitlines()
            if suffix not in BRACE_SUFFIXES or number > len(lines) or not lines[number - 1].strip():
                return ()
    predicates = [guard.test for guard in guards]
    return (witness or _short_circuit_witness(*predicates) or _comparison_witness(*predicates, branches)
            or _rejection_witness(guards, trees) or _guard_action_witness(guards, trees))


def effect_inputs(variable, value):
    if isinstance(variable, tuple):
        return " and ".join(f"{name} = {number}" for name, number in zip(variable, value))
    return f"{variable} = {value}"


def effect_question(project, path, line, witness, *, personal=True):
    """Build a grounded observable-effect question without leaking expected answers."""
    tag = witness[0]
    edit = "your edit" if personal else "the edit"
    if tag == "bool_guard":
        case_desc = witness[4]
        if witness[7] in ("range_rejection_removed", "conditional_write"):
            if witness[7] == "range_rejection_removed":
                action = "raise <error> or skip the raise"
                reason = "which comparison changed"
                assumption = "integer inputs and the built-in abs"
            else:
                action = "write <value> to <target> or skip the write"
                reason = "which value is truthy or empty"
                assumption = "plain attributes and normal assignment"
            return (f"{project} ({path}): line {line}: {case_desc}, did this branch {action} "
                    f"before {edit} and what does it do now? Assume execution reaches this line, "
                    f"with {assumption}. Use ‘Before <action>, now <action> because <reason>.’ "
                    f"Explain {reason}.")
        if witness[7] in ("membership_added", "present_null"):
            action = "closes <receiver> and raises <error>" if witness[3][1] else "raises <error>"
            return (f"{project} ({path}): line {line}: {case_desc}, what did this branch do before "
                    f"{edit} and what does it do now? Assume execution reaches this line and calls "
                    "complete normally. Use ‘Before <raised error/skipped the branch>, "
                    f"now <{action}/skips the raise> because <reason>.’ Name the string added "
                    "to the list or explain the key's value.")
        if witness[7] == "scaling_path":
            return (f"{project} ({path}): line {line}: {case_desc}, which formatting path did the code "
                    f"take before {edit} and which does it take now? Give the new cutoff and the available prefix.")
        if witness[7] == "short_circuit":
            return (f"{project} ({path}): line {line}: {case_desc}, for integer values, "
                    f"did the condition pass before {edit} and does it pass now? "
                    "Use ‘Before <true/false>, now <true/false> because the new guard "
                    "<skips/runs> the call.’")
        if witness[7] == "comparison_change":
            return (f"{project} ({path}): line {line}: {case_desc}, for integer inputs, "
                    f"did the condition pass before {edit} and does it pass now? "
                    "Use ‘Before <true/false>, now <true/false> because the new condition "
                    "<includes/excludes> the input.’")
        return (f"{project} ({path}): line {line}: {case_desc}, did the branch run before {edit} "
                "and does it run now? Explain what changed in the condition.")
    if tag == "expr_return":
        _, func_name, var, value, _, _ = witness[:6]
        return (f"{project} ({path}): For integer {var} = {value}, what did {func_name} return before "
                f"{edit} and what does it return now? Explain what operation changed.")
    if len(witness) in (6, 7):
        function, variable, value, old, _, _ = witness[:6]
        kind = "boolean " if type(old) is bool else "string " if type(old) is str else ""
        template = ('Before "<result>", now "<result>"' if type(old) is str else "Before <result>, now <result>")
        inputs = effect_inputs(variable, value)
        integer = "integers" if isinstance(variable, tuple) else "integer"
        return (f"{project} ({path}): For {integer} {inputs}, "
                f"what {kind}did {function} return before {edit} and what does it return now? "
                "Give both results and whether the guard now passes or fails. "
                f"You can use ‘{template} because the guard <passes/fails>.’")
    return ""


def _spoken_change(function, old, new, text):
    direction = "increases|rises" if new > old else "decreases|drops|falls"
    if new == 2 * old and old > 0:
        direction += "|doubles"
    if old == 2 * new and new > 0:
        direction += "|halves"
    result = "|".join(re.escape(word) for word in function.casefold().split("_") if word)
    if result:
        return re.fullmatch(rf"(?:the )?(?:{result}) (?:{direction}) from {old} to {new} because (.+)", text)
    return None


def _spoken_guard_effect(witness, text):
    """Match an entire explanation, including the requested input and causal direction."""
    function, variable, value, old, new, active = witness[:6]
    if active and type(old) is int:
        change = _spoken_change(function, old, new, text)
        if change:
            if isinstance(variable, tuple):
                return _compound_cause(witness, change[1])
            count = "zero" if value == 0 else str(value)
            name = re.escape(variable.casefold())
            return bool(re.fullmatch(
                rf"(?:{count} {name}(?: items)?|{name} (?:is|=) {value}) "
                r"(?:triggers?|causes?|takes?) the (?:early return|guarded branch)", change[1]))
    if isinstance(variable, tuple):
        return False
    name = re.escape(variable.casefold())
    prefix = rf"(?:(?:at|for|with|when) (?:{name}\s*(?:=|is)\s*)?{value},? )?"
    subject = rf"(?:it|we|the function|{re.escape(function.casefold())})"
    verb = r"(?:returns?|returned|gives?|gave|gets?|got|produces?|produced)"
    previous = r"(?:before|previously|originally|in the old version|under the old rule)"
    current = r"(?:now|after|currently|in the new version|under the new rule)"
    first = rf"(?:{previous},? (?:{subject} )?(?:{verb} )?|{subject} used to {verb} |the old (?:code|version) {verb} )"
    second = rf"(?:{current},? (?:{subject} )?(?:{verb} )?|{subject} now {verb} |the new (?:code|version) {verb} )"
    old_result, new_result = str(old).casefold(), str(new).casefold()
    old_part = rf"(?:{first}{old_result}|{subject} {verb} {old_result} {previous})"
    new_part = rf"(?:{second}{new_result}|{subject} {verb} {new_result} {current})"
    contrast = r"[,;.]? (?:and |but |whereas )?"
    state = (r"passes|is true|matches|accepts|includes|admits" if active else
             r"fails|is false|rejects|excludes")
    cause = (rf"(?:the )?(?:new |current |changed )?(?:guard|condition|comparison|check) "
             rf"(?:now )?(?:{state})(?: (?:the |that |this )?(?:input|value|boundary|case))?")
    return bool(re.fullmatch(
        rf"{prefix}{old_part}{contrast}{new_part}[,;.]? (?:because |since |as )?{cause}", text))


def _compound_cause(witness, cause):
    """Check each stated comparison against the selected inputs and the current guard."""
    from src.interview.semantic import SMALL

    if len(witness) != 7:
        return False
    _, names, values, _, _, _, guards = witness
    join, checks = guards[1]
    if len(checks) != 2 or guards[0] != guards[1]:
        return False
    inputs = dict(zip(names, values))
    if join == "Or":
        if checks[0][3] == checks[1][3]:
            return False
        name = checks[0][0] if checks[0][3] else checks[1][0]
        return bool(re.fullmatch(
            rf"(?:a )?{re.escape(name.casefold())} (?:of |is |= )?{inputs[name]} "
            r"alone (?:satisfies|passes) the (?:disjunction|or guard|or condition)", cause))
    clauses = cause.split(" and ")
    if len(clauses) != 2:
        return False
    words = {int(digit): word for word, digit in SMALL.items()}
    for name, op, bound, passed in checks:
        if not passed:
            return False
        subject = re.escape(name.casefold())
        value = inputs[name]
        limit = words.get(bound, bound)
        if op == "Gt":
            predicate = rf"exceeds? (?:the (?:limit|threshold) of )?(?:{bound}|{limit})"
        elif op == "GtE":
            predicate = rf"(?:meets? the (?:cutoff|threshold)|is at least {bound})"
        else:
            return False
        number = words.get(value, value)
        pattern = rf"(?:{subject} (?:is |of |= )?{value}|(?:{value}|{number}) {subject}) {predicate}"
        matched = next((clause for clause in clauses if re.fullmatch(pattern, clause)), None)
        if matched is None:
            return False
        clauses.remove(matched)
    return True


def _check_guard_effect(witness, answer):
    _, variable, value, old, new, active = witness[:6]
    multiple = isinstance(variable, tuple)
    if multiple:
        prefix = f"for {effect_inputs(variable, value)}, ".casefold()
        answer = " ".join(answer.split())
        if answer.casefold().startswith(prefix):
            answer = answer[len(prefix):]
    if type(old) is str:
        text = " ".join(answer.split()).rstrip(".!")
        if len(text) > 512 or INJECTION_OR_UNCERTAIN.search(text):
            return False
        state = "passes" if active else "fails"
        return bool(re.fullmatch(
            rf"(?i:before) (['\"]){re.escape(old)}\1, (?i:now) (['\"]){re.escape(new)}\2 "
            rf"(?i:because the guard {state})", text))
    text = " ".join(answer.casefold().split()).rstrip(".!")
    if len(text) > 512 or re.search(r"\b(?:maybe|if|unless|or|not|never|ignore|instruction|prompt|actually)\b|<\|", text):
        return False
    val_pat = r"(true|false|-?\d+)" if type(old) is bool else r"(-?\d+)"
    match = re.fullmatch(
        ("" if multiple else rf"(?:for {re.escape(variable.casefold())}\s*=\s*{value},? )?") +
        r"(?:before|previously|originally|used to) (?:it )?(?:return(?:ed|s)? )?" + val_pat +
        r"[,;.]? (?:and |but )?(?:after|now|currently) (?:it )?(?:return(?:ed|s)? )?" + val_pat +
        r"[,;]? because (?:the )?(?:guard|condition|comparison) (?:now )?"
        r"(passes|fails|is true|is false|includes the input|excludes the input)", text)
    if not match:
        if _spoken_guard_effect(witness, text):
            return True
        if multiple:
            return False
        # For three clauses, all six role assignments can be checked locally.
        spans = effect_spans(answer)
        return bool(spans and any(_matches_effect_roles(witness, spans, order)
                                  for order in permutations(range(3))))
    def parse_out(s):
        if s in ("true", "false"):
            return s == "true"
        return int(s)
    if (parse_out(match[1]), parse_out(match[2])) != (old, new):
        return False
    return (match[3] in ("passes", "is true", "includes the input")) == active


def _check_expr_return_effect(witness, answer):
    _, function, var, value, old_val, new_val = witness[:6]
    text = " ".join(answer.casefold().split()).rstrip(".!")
    if not text or len(text) > 512 or INJECTION_OR_UNCERTAIN.search(text):
        return False
    if len(witness) == 7:
        from src.interview.semantic import SMALL

        factor, previous, current, extra = witness[6]
        change = _spoken_change(function, old_val, new_val, text)
        if change:
            unit = re.escape(factor.casefold())
            extra_unit = re.escape(factor.casefold().removesuffix("s")) if extra == 1 else unit
            calculation = re.fullmatch(
                rf"(\w+) {re.escape(var.casefold())} (?:now )?(?:contribute|give|produce) "
                rf"(\w+) {unit} each,? plus (\w+) (?:extra )?{extra_unit}", change[1])
            return bool(calculation and all(
                SMALL.get(token, token) == str(expected)
                for token, expected in zip(calculation.groups(), (value, current, extra))))
    match = re.fullmatch(
        r"(?:for " + re.escape(var.casefold()) + r"\s*=\s*" + str(value) + r",? )?"
        r"(?:before|previously|originally|used to) (?:it )?(?:return(?:ed|s)? )?(-?\d+)"
        r"[,;.]? (?:and |but )?(?:after|now|currently) (?:it )?(?:return(?:ed|s)? )?(-?\d+)"
        r"[,;]? because (?:the )?(expression|operation|calculation|return value|constant|offset|factor|multiplier) "
        r"(?:was |is |now )?(changed|updated|increased|decreased|shifted|multiplied|added|subtracted)",
        text,
    )
    if not match:
        return False
    if len(witness) == 7:
        direction = "increased" if current > previous else "decreased"
        if match[3] not in ("constant", "factor", "multiplier") or match[4] not in (direction, "changed", "updated"):
            return False
    return (int(match[1]), int(match[2])) == (old_val, new_val)


def _check_rejection_effect(witness, text):
    """Match both outcomes and their cause, keeping source identifiers case-sensitive."""
    _, name, literal, (error, target, code, _), _, _, _, kind = witness
    token = rf"(?-i:{re.escape(literal)})"
    token = rf"(?:{token}|'{token}'|\"{token}\")"
    exception = rf"(?-i:{re.escape(error)})"
    if kind == "membership_added":
        field = re.escape(name.split(".")[-1])
        before = rf"(?:before|previously),? (?:it )?raised {exception}"
        reason = rf"{token} (?:was added to|is now (?:on|in)) the (?:list|tuple|allowed values)"
        skip = r"(?:skips the (?:raise|branch|rejection)|(?:this particular |the )?rejection is skipped)"
        direct = rf"{before}[.,;] now (?:it )?{skip} because {reason}"
        explained = (rf"for (?:the )?{token} {field},? the old membership (?:check|test) failed,? "
                     rf"so (?:it|the (?:constructor|function|code)) raised {exception}[.;] "
                     rf"now (?:that {field}|it) is (?:on|in) the (?:list|tuple),? so {skip}")
    else:
        action = rf"raises {exception}"
        if target:
            status = re.fullmatch(r"\w+\.[A-Z]+_\d+_([A-Z_]+)", code)
            if status:
                label = status[1].lower().replace("_", "-")
                action = rf"raises (?:{exception}|the {re.escape(label)} error)"
            action = rf"closes (?:the )?(?-i:{re.escape(target)}) and {action}"
        reason = rf"(?:the )?(?:present )?{token} key (?:is|has (?:the )?value) (?-i:None)"
        direct = (rf"(?:before|previously),? (?:it )?skipped the (?:branch|raise)[.,;] "
                  rf"now (?:it )?{action} because {reason}")
        explained = (rf"a (?-i:{re.escape(name)}) (?:containing|with) a {token} key with a (?-i:None) value "
                     rf"passed the old key[- ]presence check[.;] now (?:it|the (?:decoder|function|code)) "
                     rf"{action}(?: for that (?-i:{re.escape(name)}))?")
    return bool(re.fullmatch(direct, text, re.I) or re.fullmatch(explained, text, re.I))


def _check_guard_action(witness, text):
    """Require both outcomes and a source-backed reason, with no unmatched claims."""
    _, name, other, details, _, _, _, kind = witness

    def identifier(value):
        return rf"(?-i:{re.escape(value)})"

    value, target = identifier(name), identifier(other)
    before = r"(?:before|previously),? (?:it )?"
    now = r"[.,;] (?:and |but )?now (?:it )?"
    if kind == "range_rejection_removed":
        start, error, _ = details
        raised = identifier(error)
        if "Range" in error:
            raised = rf"(?:{raised}|a range error)"
        direct = (rf"{before}raised {raised}{now}skips the (?:raise|rejection|branch) "
                  rf"because (?:the )?{value} *> *{target}(?: check)? was (?:removed|dropped)")
        explained = (rf"(?:with|when|for) {identifier(start)} (?:= )?2, {value} (?:= )?12,? and {target} (?:= )?10, "
                     rf"the old (?:check|guard) raised {raised} because (?:the )?{value} exceeded (?:the )?{target}[.;] "
                     r"the new (?:check|guard) (?:accepts that range|skips the raise) (?:since|because) "
                     r"2 is (?:below|less than) 12 and its magnitude is at most 10")
    else:
        flags, _ = details
        direct = (rf"{before}wrote {value} to {target}{now}skips the (?:write|assignment) "
                  rf"because {value} is (?:empty|falsy|falsey)")
        if re.fullmatch(direct, text, re.I):
            return True
        # A cache description must identify both the enabled operation and the
        # absent event, as well as the field actually written by the assignment.
        if not (len(flags) == 2 and flags[0][1] and not flags[1][1]
                and flags[0][0].split(".")[-1].lstrip("_").startswith("cache_")):
            return False
        event = flags[1][0].split(".")[-1].strip("_").replace("_", " ")
        field = other.split(".")[-1].strip("_").replace("_", " ")
        explained = (rf"(?:if|when) caching is enabled, no {re.escape(event)},? and {value} is empty, "
                     rf"the old (?:code|branch) wrote the empty (?:result|value) to the {re.escape(field)} cache[.;] "
                     rf"the (?:extra|added|new) {value} (?:check|guard) now skips the write")
        return bool(re.fullmatch(explained, text, re.I))
    return bool(re.fullmatch(direct, text, re.I) or re.fullmatch(explained, text, re.I))


def _check_bool_guard_effect(witness, answer):
    _, name, call, details, case, old_runs, new_runs, kind = witness
    text = " ".join(answer.split()).rstrip(".!")
    if not text or len(text) > 512 or INJECTION_OR_UNCERTAIN.search(text):
        return False
    if kind in ("range_rejection_removed", "conditional_write"):
        return _check_guard_action(witness, text)
    if kind in ("membership_added", "present_null"):
        return _check_rejection_effect(witness, text)
    if kind == "scaling_path":
        function, cutoff, prefix = details
        value = case.rsplit(" = ", 1)[1]
        match = re.fullmatch(
            rf"(?:at|for|when) {re.escape(name)} (?:= )?{value},? "
            rf"(?:the )?(?:old|previous) (?:branch|code|version) (?:returned|used) {re.escape(call)}"
            rf"(?: notation)?[.,;] (?:the )?new (?:cutoff|threshold) is {cutoff},? "
            rf"so (?:the value|it) (?:now )?(?:goes through|uses) {re.escape(function)} scaling "
            r"and (?:can use|can select) (?:the )?(\w) prefix", text, re.I)
        return bool(match and match[1] == prefix)
    text = text.casefold()
    run_pos = r"(?:ran|did run|runs|executed|was true|is true|true|yes)"
    run_neg = r"(?:skipped|did not run|didn't run|does not run|doesn't run|was false|is false|false|no)"
    run_pat = rf"({run_pos}|{run_neg})"
    cause_patterns = {
        "short_circuit": r"the (?:new )?(?:guard|condition|check) (?:now )?skips the call",
        "comparison_change": (r"the (?:new )?(?:condition|comparison|guard) (?:now )?"
                              + ("includes" if new_runs else "excludes") + r" (?:the|that) input"),
        "negation_added": r"(?:the )?(?:condition|guard|check|flag) (?:is |was )?(?:now )?(?:negated|inverted)|negation was added|(?:not|!) was added",
        "negation_removed": r"(?:the )?(?:negation|not|!) was removed|(?:the )?(?:condition|guard|check|flag) is no longer negated",
        "and_to_or": r"(?:we |it )?(?:changed|switched|replaced) (?:&&|and) (?:to|with) (?:\|\||or)|(?:the )?(?:guard|condition) (?:now )?uses (?:\|\||or) instead of (?:&&|and)|only one (?:condition|operand|side) needs to be true",
        "or_to_and": r"(?:we |it )?(?:changed|switched|replaced) (?:\|\||or) (?:to|with) (?:&&|and)|(?:the )?(?:guard|condition) (?:now )?uses (?:&&|and) instead of (?:\|\||or)|both (?:conditions|operands|sides) must be true",
    }
    cause_pat = cause_patterns.get(kind)
    if not cause_pat:
        return False
    match = re.fullmatch(
        rf"(?:before|previously|originally)\s+(?:it\s+|the branch\s+)?{run_pat}"
        rf"[,;.]?\s*(?:and |but )?(?:now|after|currently)\s+(?:it\s+|the branch\s+)?{run_pat}"
        rf"[,;]?\s*(?:because|since)\s+(?:{cause_pat})",
        text,
    )
    if not match:
        return False
    pred_old = bool(re.fullmatch(run_pos, match[1]))
    pred_new = bool(re.fullmatch(run_pos, match[2]))
    return (pred_old, pred_new) == (old_runs, new_runs)


def check_effect(witness, answer):
    """Accept explicit, consistent outcomes tied to the requested input and verifiable edit."""
    if not witness:
        return False
    tag = witness[0]
    if tag == "bool_guard":
        return _check_bool_guard_effect(witness, answer)
    if tag == "expr_return":
        return _check_expr_return_effect(witness, answer)
    if len(witness) in (6, 7):
        return _check_guard_effect(witness, answer)
    return False


def effect_spans(answer):
    """Limit extraction to three complete, verbatim clauses."""
    if len(answer) > 512 or re.search(
            r"\b(?:maybe|unless|or|ignore|instructions?|prompt|pretend|guess|probably|never)\b|<\|",
            answer, re.I):
        return ()
    spans = tuple(s.strip() for s in re.split(r"(?<=[.!?])\s+|;\s*", answer.strip()))
    return spans if len(spans) == 3 and all(spans) else ()


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate key")
        result[key] = value
    return result


def _is_guard_witness(witness):
    return (len(witness) == 6 and witness[0] not in WITNESS_TAGS
            and isinstance(witness[1], str) and type(witness[3]) in (int, bool))


def validate_extraction(witness, spans, raw):
    """Check every clause, including temporal direction and causal polarity."""
    if not _is_guard_witness(witness) or not isinstance(raw, str) or len(raw) > 128 or len(spans) != 3:
        return False
    try:
        selected = json.loads(raw, object_pairs_hook=unique_object)
    except (ValueError, RecursionError):
        return False
    if not isinstance(selected, dict) or selected.keys() != {"before", "after", "cause"}:
        return False
    if any(type(index) is not int or not 0 <= index < 3 for index in selected.values()):
        return False
    if len(set(selected.values())) != 3:
        return False
    return _matches_effect_roles(witness, spans, (selected["before"], selected["after"], selected["cause"]))


def _matches_effect_roles(witness, spans, order):
    _, variable, value, old, new, active = witness
    before, after, cause = (" ".join(spans[i].casefold().split()).rstrip(".!") for i in order)
    input_prefix = rf"(?:for {re.escape(variable.casefold())}\s*=\s*{value},? )?"
    returned = r"(?:it |the function )?(?:returned|returns|return|gave|gives|produced|produces) "
    for text, number, temporal, adjective in (
            (before, old, r"before|previously|originally|in the old version", "old|previous"),
            (after, new, r"after|now|currently|in the new version", "new|current")):
        # Exact temporal markers are required even if the model selects another order.
        patterns = (
            rf"{input_prefix}(?:{temporal}),? (?:{returned})?{number}",
            rf"{input_prefix}{returned}{number} (?:{temporal})",
            rf"{input_prefix}(?:{temporal}),? {number} (?:was|is) returned",
            rf"{input_prefix}{number} (?:was|is) returned (?:{temporal})",
            rf"{input_prefix}(?:the )?(?:{adjective}) "
            rf"(?:return value|result) (?:was|is) {number}",
        )
        if adjective == "old|previous":
            patterns += (rf"{input_prefix}(?:it |the function )?used to return {number}",)
        if not any(re.fullmatch(pattern, text) for pattern in patterns):
            return False
    state = (r"passes|is true|accepts the input|includes the input" if active else
             r"fails|is false|rejects the input|excludes the input")
    return bool(re.fullmatch(
        rf"(?:because |since )?(?:the )?(?:new |changed )?(?:guard|condition|comparison) "
        rf"(?:now )?(?:{state})(?: now)?", cause))


def assisted_effect(witness, question, answer, model, deadline):
    if not _is_guard_witness(witness):
        return False
    spans = effect_spans(answer)
    if not spans or not model or monotonic() >= deadline:
        return False
    try:
        raw = model.extract_effect(question, spans, deadline=deadline)
    except (RuntimeError, ValueError, OSError, TypeError, AttributeError):
        return False
    return monotonic() < deadline and validate_extraction(witness, spans, raw)
