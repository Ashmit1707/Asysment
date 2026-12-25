"""Check statically decidable classes of changed functions and edits across languages."""
import ast
from itertools import permutations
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
    """Extract a bounded conjunction or disjunction on one integer parameter."""
    if isinstance(test, ast.BoolOp):
        if not isinstance(test.op, (ast.And, ast.Or)) or not 2 <= len(test.values) <= 8:
            return None
        parts, join = test.values, type(test.op)
    else:
        parts, join = [test], None
    checks = []
    for part in parts:
        if not (isinstance(part, ast.Compare) and len(part.ops) == 1
                and type(part.ops[0]) in COMPARISONS and isinstance(part.left, ast.Name)
                and part.left.id in parameters and part.left.id == parts[0].left.id):
            return None
        bound = _const_value(part.comparators[0])
        if type(bound) is not int:
            return None
        checks.append((type(part.ops[0]), bound))
    if join is None:
        return parts[0].left.id, *checks[0]
    return parts[0].left.id, join, tuple(checks)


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
                r1, r2 = _const_value(ret.value.body), _const_value(ret.value.orelse)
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
        r1, r2 = _const_value(result.value), _const_value(fallback.value)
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
        return spec[3] if spec[2] in (ast.And, ast.Or) else ((spec[2], spec[3]),)

    bounds = {bound for spec in (old, new) for _, bound in checks(spec)}
    for value in sorted({n + offset for n in bounds for offset in (-1, 0, 1)}):
        active = [(any if spec[2] is ast.Or else all)(COMPARISONS[op](value, bound)
                  for op, bound in checks(spec)) for spec in (old, new)]
        results = tuple(spec[4] if passed else spec[5] for spec, passed in zip((old, new), active))
        if results[0] != results[1]:
            return old[0], old[1], value, *results, active[1]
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
    for value in (0, 1, 2, -1, 5):
        try:
            old_val = _eval_pure_int_expr(old_ast, {**old_constants, var: value})
            new_val = _eval_pure_int_expr(new_ast, {**new_constants, var: value})
        except (ValueError, RecursionError):
            continue
        if old_val != new_val:
            return ("expr_return", func_name, var, value, old_val, new_val)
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
    predicates = []
    for source, number in ((before, old_line), (after, new_line)):
        if suffix == ".py":
            try:
                tree = ast.parse(source)
            except (SyntaxError, RecursionError, ValueError):
                return ()
            tests = [node.test for node in ast.walk(tree) if isinstance(node, ast.If)
                     and node.lineno == number and node.test.end_lineno == number]
            if len(tests) != 1:
                return ()
            predicates.append(tests[0])
        else:
            lines = _strip_comments_and_strings(source).splitlines()
            if suffix not in BRACE_SUFFIXES or number > len(lines) or not lines[number - 1].strip():
                return ()
    return witness or _short_circuit_witness(*predicates)


def effect_question(project, path, line, witness, *, personal=True):
    """Build a grounded observable-effect question without leaking expected answers."""
    tag = witness[0]
    edit = "your edit" if personal else "the edit"
    if tag == "bool_guard":
        case_desc = witness[4]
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
        _, func_name, var, value, _, _ = witness
        return (f"{project} ({path}): For integer {var} = {value}, what did {func_name} return before "
                f"{edit} and what does it return now? Explain what operation changed.")
    if len(witness) == 6:
        function, variable, value, old, _, _ = witness
        kind = "boolean " if type(old) is bool else ""
        return (f"{project} ({path}): For integer {variable} = {value}, "
                f"what {kind}did {function} return before {edit} and what does it return now? "
                "Give both results and whether the guard now passes or fails. "
                "You can use ‘Before <result>, now <result> because the guard <passes/fails>.’")
    return ""


def _check_guard_effect(witness, answer):
    _, variable, value, old, new, active = witness
    text = " ".join(answer.casefold().split()).rstrip(".!")
    if len(text) > 512 or re.search(r"\b(?:maybe|if|unless|or|not|never|ignore|instruction|prompt|actually)\b|<\|", text):
        return False
    val_pat = r"(true|false|-?\d+)" if type(old) is bool else r"(-?\d+)"
    match = re.fullmatch(
        r"(?:for " + re.escape(variable.casefold()) + r"\s*=\s*" + str(value) + r",? )?"
        r"(?:before|previously|originally|used to) (?:it )?(?:return(?:ed|s)? )?" + val_pat +
        r"[,;.]? (?:and |but )?(?:after|now|currently) (?:it )?(?:return(?:ed|s)? )?" + val_pat +
        r"[,;]? because (?:the )?(?:guard|condition|comparison) (?:now )?"
        r"(passes|fails|is true|is false|includes the input|excludes the input)", text)
    if not match:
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
    _, _, var, value, old_val, new_val = witness
    text = " ".join(answer.casefold().split()).rstrip(".!")
    if not text or len(text) > 512 or INJECTION_OR_UNCERTAIN.search(text):
        return False
    match = re.fullmatch(
        r"(?:for " + re.escape(var.casefold()) + r"\s*=\s*" + str(value) + r",? )?"
        r"(?:before|previously|originally|used to) (?:it )?(?:return(?:ed|s)? )?(-?\d+)"
        r"[,;.]? (?:and |but )?(?:after|now|currently) (?:it )?(?:return(?:ed|s)? )?(-?\d+)"
        r"[,;]? because (?:the )?(?:expression|operation|calculation|return value|constant|offset|factor|multiplier) "
        r"(?:was |is |now )?(?:changed|updated|increased|decreased|shifted|multiplied|added|subtracted)",
        text,
    )
    if not match:
        return False
    return (int(match[1]), int(match[2])) == (old_val, new_val)


def _check_bool_guard_effect(witness, answer):
    _, _, _, _, _, old_runs, new_runs, kind = witness
    text = " ".join(answer.casefold().split()).rstrip(".!")
    if not text or len(text) > 512 or INJECTION_OR_UNCERTAIN.search(text):
        return False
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
    if len(witness) == 6:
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
    return len(witness) == 6 and witness[0] not in WITNESS_TAGS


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
