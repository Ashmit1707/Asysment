"""Check statically decidable classes of changed functions and edits across languages."""
import ast
import json
import operator
import re
from time import monotonic


COMPARISONS = {ast.Lt: operator.lt, ast.LtE: operator.le, ast.Gt: operator.gt,
               ast.GtE: operator.ge, ast.Eq: operator.eq, ast.NotEq: operator.ne}
STR_COMPARISONS = {"<": operator.lt, "<=": operator.le, ">": operator.gt,
                   ">=": operator.ge, "==": operator.eq, "!=": operator.ne}
OP_AST = {"<": ast.Lt, "<=": ast.LtE, ">": ast.Gt, ">=": ast.GtE, "==": ast.Eq, "!=": ast.NotEq}
BRACE_SUFFIXES = {".go", ".java", ".cpp", ".cc", ".hpp", ".h", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".rs"}
INJECTION_OR_UNCERTAIN = re.compile(
    r"\b(?:maybe|unless|ignore|instructions?|prompt|pretend|guess|probably|unsure|might|perhaps|"
    r"mark me|give me|not sure|i think|i believe|could be)\b|<\|",
    re.I,
)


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
                test = ret.value.test
                if (isinstance(test, ast.Compare) and len(test.ops) == 1 and
                        type(test.ops[0]) in COMPARISONS and isinstance(test.left, ast.Name) and
                        test.left.id in param_names):
                    bound = _const_value(test.comparators[0])
                    r1, r2 = _const_value(ret.value.body), _const_value(ret.value.orelse)
                    if type(bound) is int and r1 is not None and r2 is not None:
                        return function.name, test.left.id, type(test.ops[0]), bound, r1, r2
            continue
        # Pattern 2: if guard + fallback (with or without else)
        if len(function.body) == 2:
            guard, fallback = function.body
            if not isinstance(guard, ast.If) or guard.lineno != line or guard.orelse or len(guard.body) != 1:
                continue
        elif len(function.body) == 1 and isinstance(function.body[0], ast.If):
            guard = function.body[0]
            if guard.lineno != line or len(guard.body) != 1 or len(guard.orelse) != 1:
                continue
            fallback = guard.orelse[0]
        else:
            continue
        test = guard.test
        if (not isinstance(test, ast.Compare) or len(test.ops) != 1 or
                type(test.ops[0]) not in COMPARISONS or not isinstance(test.left, ast.Name) or
                test.left.id not in param_names):
            continue
        bound = _const_value(test.comparators[0])
        result = guard.body[0]
        if type(bound) is not int:
            continue
        if not (isinstance(result, ast.Return) and isinstance(fallback, ast.Return)):
            continue
        r1, r2 = _const_value(result.value), _const_value(fallback.value)
        if r1 is not None and r2 is not None:
            return function.name, test.left.id, type(test.ops[0]), bound, r1, r2
    return None


def _brace_guard_return(source, line):
    """Recognize a pure single-guard two-return function in brace-delimited languages."""
    stripped = _strip_comments_and_strings(source)
    lines = stripped.splitlines()
    if not 1 <= line <= len(lines):
        return None
    offset = sum(len(l) + 1 for l in lines[:line - 1])
    # Find innermost enclosing '{ ... }' block around `offset`.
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
    # Check header before `{` for function name and parameter list.
    header_window = stripped[max(0, start - 200):start]
    sig = re.search(r"([A-Za-z_]\w*)\s*\(([^()]*)\)\s*(?:->\s*[\w:&<>\s]+|[\w:<>\[\]\s]+)?\s*$", header_window)
    if not sig:
        return None
    func_name = sig[1]
    if func_name in ("if", "for", "while", "switch", "catch", "else"):
        return None
    params_text = sig[2]
    param_tokens = set(re.findall(r"\b([A-Za-z_]\w*)\b", params_text))
    # Reject mutations or side effects in the function body.
    if re.search(r"(?<![=!<>])=(?!=)|\+\+|--", body):
        return None
    # Count return statements; must be 1 (ternary) or 2 (if/fallback).
    returns = re.findall(r"\breturn\b", body)
    line_in_body = line - stripped[:start + 1].count("\n")
    body_lines = body.splitlines()
    if not 1 <= line_in_body <= len(body_lines):
        return None
    target_line_text = body_lines[line_in_body - 1].strip()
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
    if not old or not new or old[:2] != new[:2] or old[4:] != new[4:]:
        return ()
    for value in sorted({n + offset for n in (old[3], new[3]) for offset in (-1, 0, 1)}):
        results = tuple(spec[4] if COMPARISONS[spec[2]](value, spec[3]) else spec[5]
                        for spec in (old, new))
        if results[0] != results[1]:
            return old[0], old[1], value, *results, COMPARISONS[new[2]](value, new[3])
    return ()


def _split_top_level_args(text):
    """Split comma-separated arguments respecting nested brackets and strings."""
    args, buf, depth = [], [], 0
    quote, escaped = None, False
    for ch in text:
        if escaped:
            buf.append(ch)
            escaped = False
            continue
        if quote:
            buf.append(ch)
            if ch == "\\":
                escaped = True
            elif ch == quote:
                quote = None
            continue
        if ch in ("'", '"', "`"):
            quote = ch
            buf.append(ch)
        elif ch in "([{":
            depth += 1
            buf.append(ch)
        elif ch in ")]}":
            depth = max(0, depth - 1)
            buf.append(ch)
        elif ch == "," and depth == 0:
            args.append("".join(buf).strip())
            buf = []
        else:
            buf.append(ch)
    tail = "".join(buf).strip()
    if tail:
        args.append(tail)
    return args


def _extract_primary_call(line_text):
    """Find the first call expression `callee(args)` in a single line."""
    # Check `new Callee(args)` or `callee(args)`
    match = re.search(r"\b(new\s+)?([A-Za-z_][\w.:]*(?:\s*::\s*[A-Za-z_]\w*)*)\s*\(", line_text)
    if not match:
        return None
    is_new = bool(match[1])
    callee = re.sub(r"\s+", "", match[2])
    if callee in ("if", "for", "while", "switch", "return", "catch", "sizeof", "typeof"):
        # Look for a call inside `if (...)` or `return ...`
        sub = _extract_primary_call(line_text[match.end():])
        if sub:
            return sub
        return None
    start = match.end()
    depth, quote, escaped = 1, None, False
    for idx in range(start, len(line_text)):
        ch = line_text[idx]
        if escaped:
            escaped = False
            continue
        if quote:
            if ch == "\\":
                escaped = True
            elif ch == quote:
                quote = None
            continue
        if ch in ("'", '"', "`"):
            quote = ch
        elif ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                args_str = line_text[start:idx]
                return is_new, callee, _split_top_level_args(args_str), line_text[:match.start()], line_text[idx + 1:]
    return None


def _identifiers(text):
    return set(re.findall(r"\b[A-Za-z_]\w*\b|\b\d+\b", text))


def _bool_guard_witness(old_text, new_text):
    old_if = re.match(r"if\s*\(?\s*(.+?)\s*\)?\s*(?:\{|:)?\s*$", old_text)
    new_if = re.match(r"if\s*\(?\s*(.+?)\s*\)?\s*(?:\{|:)?\s*$", new_text)
    if not old_if or not new_if:
        return ()
    c1, c2 = old_if[1].strip(), new_if[1].strip()
    # Negation flip: `!expr` / `not expr` <-> `expr`
    for neg_prefix in ("!", "not "):
        if c1.startswith(neg_prefix) and c1[len(neg_prefix):].strip("() ") == c2.strip("() "):
            expr = c2.strip("() ")
            return ("bool_guard", expr, c1, c2, f"When {expr} is true", False, True)
        if c2.startswith(neg_prefix) and c2[len(neg_prefix):].strip("() ") == c1.strip("() "):
            expr = c1.strip("() ")
            return ("bool_guard", expr, c1, c2, f"When {expr} is true", True, False)
    # Conjunction / disjunction flip: `A && B` <-> `A || B` or `A and B` <-> `A or B`
    for op_and, op_or in (("&&", "||"), ("and", "or")):
        p1 = re.fullmatch(rf"(.+?)\s+{re.escape(op_and)}\s+(.+)", c1)
        p2 = re.fullmatch(rf"(.+?)\s+{re.escape(op_or)}\s+(.+)", c2)
        if p1 and p2 and p1[1].strip() == p2[1].strip() and p1[2].strip() == p2[2].strip():
            return ("bool_guard", c2, c1, c2,
                    f"When {p1[1].strip()} is true and {p1[2].strip()} is false", False, True)
        p1 = re.fullmatch(rf"(.+?)\s+{re.escape(op_or)}\s+(.+)", c1)
        p2 = re.fullmatch(rf"(.+?)\s+{re.escape(op_and)}\s+(.+)", c2)
        if p1 and p2 and p1[1].strip() == p2[1].strip() and p1[2].strip() == p2[2].strip():
            return ("bool_guard", c2, c1, c2,
                    f"When {p1[1].strip()} is true and {p1[2].strip()} is false", True, False)
    return ()


def _conditional_return_witness(old_text, new_text):
    old_ret = re.fullmatch(r"return\s+(.+?)\s*;?", old_text)
    if not old_ret:
        return ()
    base = old_ret[1].strip()
    tern = re.fullmatch(r"return\s+(.+?)\s*\?\s*(.+?)\s*:\s*(.+?)\s*;?", new_text)
    if tern and tern[3].strip() == base:
        return ("conditional_return", tern[1].strip(), tern[2].strip(), base)
    py_tern = re.fullmatch(r"return\s+(.+?)\s+if\s+(.+?)\s+else\s+(.+)", new_text)
    if py_tern and py_tern[3].strip() == base:
        return ("conditional_return", py_tern[2].strip(), py_tern[1].strip(), base)
    return ()


def _call_witness(old_text, new_text):
    c1 = _extract_primary_call(old_text)
    c2 = _extract_primary_call(new_text)
    if c1 and c2:
        new1, callee1, args1, pre1, suf1 = c1
        new2, callee2, args2, pre2, suf2 = c2
        if callee1 == callee2 and new1 == new2:
            if len(args2) > len(args1) and args2[:len(args1)] == args1:
                added = tuple(dict.fromkeys(tok for a in args2[len(args1):] for tok in _identifiers(a)))
                if added:
                    return ("call_arg", callee1, ", ".join(args1), ", ".join(args2), added, ())
            if len(args1) > len(args2) and args1[:len(args2)] == args2:
                removed = tuple(dict.fromkeys(tok for a in args1[len(args2):] for tok in _identifiers(a)))
                if removed:
                    return ("call_arg", callee1, ", ".join(args1), ", ".join(args2), (), removed)
            if len(args1) == len(args2):
                diffs = [(a, b) for a, b in zip(args1, args2) if a != b]
                if len(diffs) == 1:
                    old_a, new_a = diffs[0]
                    t1, t2 = _identifiers(old_a), _identifiers(new_a)
                    added = tuple(sorted(t2 - t1))
                    removed = tuple(sorted(t1 - t2))
                    if added or removed:
                        return ("call_arg", callee1, old_a, new_a, added, removed)
        elif args1 == args2 and (callee1 != callee2 or new1 != new2):
            is_cond = bool(re.match(r"if\b", old_text) and re.match(r"if\b", new_text))
            return ("call_swap", ("new " if new1 else "") + callee1,
                    ("new " if new2 else "") + callee2, is_cond, new2 and not new1)
    # Generic container constructor swap: `new Map<...>` -> `new Set<...>`
    g1 = re.search(r"\bnew\s+([A-Za-z_]\w*)\s*<", old_text)
    g2 = re.search(r"\bnew\s+([A-Za-z_]\w*)\s*<", new_text)
    if g1 and g2 and g1[1] != g2[1]:
        return ("call_swap", g1[1], g2[1], False, False)
    return ()


def edit_witness(before, after, old_line, new_line, suffix=".py"):
    """Extract a static behavioral witness for an edit across supported languages."""
    guard = effect_witness(before, after, old_line, new_line, suffix=suffix)
    if guard:
        return guard
    old_lines, new_lines = before.splitlines(), after.splitlines()
    if not (1 <= old_line <= len(old_lines) and 1 <= new_line <= len(new_lines)):
        return ()
    old_text = old_lines[old_line - 1].strip()
    new_text = new_lines[new_line - 1].strip()
    if not old_text or not new_text or old_text == new_text:
        return ()
    return (_bool_guard_witness(old_text, new_text)
            or _conditional_return_witness(old_text, new_text)
            or _call_witness(old_text, new_text)
            or ())


def effect_question(project, path, line, witness):
    """Build a grounded observable-effect question without leaking expected answers."""
    tag = witness[0]
    if tag == "bool_guard":
        case_desc = witness[4]
        return (f"{project} ({path}): line {line}: {case_desc}, did the branch run before your edit "
                "and does it run now? Explain what changed in the condition.")
    if tag == "call_arg":
        callee = witness[1]
        return (f"{project} ({path}): line {line}: How did the input passed to {callee} change from the "
                "parent revision, and what observable effect does that have?")
    if tag == "call_swap":
        old_callee, _, _, is_ctor = witness[1:]
        if is_ctor:
            return (f"{project} ({path}): line {line}: How does calling {old_callee} here differ from the "
                    "parent revision in what it returns or constructs?")
        return (f"{project} ({path}): line {line}: What observable behavior changed when replacing the "
                "operation here from the parent revision?")
    if tag == "conditional_return":
        return (f"{project} ({path}): line {line}: Which input triggers the new branch in this return "
                "statement, and what does it return compared with the parent revision?")
    if len(witness) == 6:
        function, variable, value, old, _, _ = witness
        kind = "boolean " if type(old) is bool else ""
        return (f"{project} ({path}): For integer {variable} = {value}, "
                f"what {kind}did {function} return before your edit and what does it return now? "
                "Explain whether the guard now passes or fails.")
    return ""


def _check_guard_effect(witness, answer):
    _, variable, value, old, new, active = witness
    text = " ".join(answer.casefold().split()).rstrip(".!")
    if len(text) > 512 or re.search(r"\b(?:maybe|if|unless|or|not|never|ignore|instruction|prompt)\b|<\|", text):
        return False
    val_pat = r"(true|false|-?\d+)" if type(old) is bool else r"(-?\d+)"
    match = re.fullmatch(
        r"(?:for " + re.escape(variable.casefold()) + r"\s*=\s*" + str(value) + r",? )?"
        r"(?:before|previously|originally|used to) (?:it )?(?:return(?:ed|s)? )?" + val_pat +
        r"[,;.]? (?:and |but )?(?:after|now|currently) (?:it )?(?:return(?:ed|s)? )?" + val_pat +
        r"[,;]? because (?:the )?(?:guard|condition|comparison) (?:now )?"
        r"(passes|fails|is true|is false|includes the input|excludes the input)", text)
    if not match:
        return False
    def parse_out(s):
        if s in ("true", "false"):
            return s == "true"
        return int(s)
    if (parse_out(match[1]), parse_out(match[2])) != (old, new):
        return False
    return (match[3] in ("passes", "is true", "includes the input")) == active


def _check_bool_guard_effect(witness, answer):
    _, _, _, _, _, old_runs, new_runs = witness
    text = " ".join(answer.casefold().split()).rstrip(".!")
    if not text or len(text) > 512 or INJECTION_OR_UNCERTAIN.search(text):
        return False
    run_pat = r"(ran|did run|runs|executed|was true|is true|true|yes|skipped|did not run|didn't run|does not run|doesn't run|was false|is false|false|no)"
    match = re.search(
        rf"(?:before|previously|originally)\s+(?:it\s+|the branch\s+)?{run_pat}"
        rf"[,;.]?\s*(?:and |but )?(?:now|after|currently)\s+(?:it\s+|the branch\s+)?{run_pat}",
        text,
    )
    if not match:
        return False
    positive = {"ran", "did run", "runs", "executed", "was true", "is true", "true", "yes"}
    if (match[1] in positive, match[2] in positive) != (old_runs, new_runs):
        return False
    return bool(re.search(r"\b(?:because|since|negat\w*|invert\w*|flipped|removed|added|or|and|either|both)\b", text))


def _check_call_arg_effect(witness, answer):
    _, callee, _, _, added, removed = witness
    text = " ".join(answer.casefold().split()).rstrip(".!")
    if not text or len(text) > 512 or INJECTION_OR_UNCERTAIN.search(text):
        return False
    if len(text.split()) < 5:
        return False
    # Reject reversed direction claims.
    for tok in added:
        t = re.escape(tok.casefold())
        if re.search(rf"\b(?:removed|dropped|without|used to pass)\s+(?:the\s+)?{t}\b", text):
            return False
    for tok in removed:
        t = re.escape(tok.casefold())
        if re.search(rf"\b(?:added|now passes?|newly passes?)\s+(?:the\s+)?{t}\b", text):
            return False
    target_tokens = [tok.casefold() for tok in (added or removed)]
    if not any(re.search(rf"\b{re.escape(tok)}\b", text) for tok in target_tokens):
        return False
    has_direction = bool(re.search(
        r"\b(?:pass(?:es|ed|ing)?|add(?:s|ed|ing)?|includ(?:e|es|ed|ing)|prepend(?:s|ed|ing)?|"
        r"append(?:s|ed|ing)?|offset(?:s|ting)?|remov(?:e|es|ed|ing)|dropp?(?:s|ed|ing)|"
        r"now|instead|before|previously)\b", text))
    has_effect = bool(re.search(
        r"\b(?:because|so|which|to|for|prevent\w*|preserv\w*|includ\w*|exclud\w*|shift\w*|adjust\w*|"
        r"disabl\w*|enabl\w*|avoid\w*|return\w*|result\w*|behav\w*)\b", text))
    return has_direction and has_effect


def _check_call_swap_effect(witness, answer):
    _, old_callee, new_callee, _, is_ctor = witness
    text = " ".join(answer.casefold().split()).rstrip(".!")
    if not text or len(text) > 512 or INJECTION_OR_UNCERTAIN.search(text):
        return False
    if len(text.split()) < 5:
        return False
    old_leaf = old_callee.split(".")[-1].split("::")[-1].lstrip("new ").casefold()
    new_leaf = new_callee.split(".")[-1].split("::")[-1].lstrip("new ").casefold()
    # Reject reversed replacement claims.
    if old_leaf != new_leaf and re.search(
            rf"\bnow\s+(?:calls?|uses?)\s+(?:[\w.:]*\.)?{re.escape(old_leaf)}\b", text):
        return False
    if is_ctor:
        if re.search(r"\b(?:removed|dropped|without)\s+(?:the\s+)?new\b", text) and not re.search(
                r"\b(?:instead of|rather than|before|previously)\b[^.!?]*\bwithout\s+(?:the\s+)?new\b", text):
            return False
        return bool(re.search(r"\b(?:new|construct\w*|instanc\w*|allocat\w*)\b", text)
                    and re.search(r"\b(?:now|instead|before|previously|rather than|so|because|avoid\w*)\b", text))
    mentions_new = bool(re.search(rf"\b{re.escape(new_leaf)}\b", text))
    has_contrast = bool(re.search(
        r"\b(?:now|instead|before|previously|rather than|unlike|because|so|which)\b", text))
    has_behavior = bool(re.search(
        r"\b(?:checks?|returns?|rejects?|accepts?|avoids?|prevents?|ensures?|tracks?|stores?|validat\w*|handl\w*|resolves?)\b",
        text))
    return (mentions_new and (has_contrast or has_behavior)) or (has_contrast and has_behavior and len(text.split()) >= 7)


def _check_conditional_return_effect(witness, answer):
    _, cond_expr, alt_val, _ = witness
    text = " ".join(answer.casefold().split()).rstrip(".!")
    if not text or len(text) > 512 or INJECTION_OR_UNCERTAIN.search(text):
        return False
    if len(text.split()) < 5:
        return False
    cond_tokens = [t.casefold() for t in re.findall(r"-0|[A-Za-z_]\w*|\d+", cond_expr) if len(t) >= 2 or t == "-0"]
    alt_clean = alt_val.strip("'\"").casefold()
    has_trigger = any(tok in text for tok in cond_tokens) or ("negative zero" in text and "-0" in cond_expr)
    has_alt = alt_clean in text
    has_contrast = bool(re.search(r"\b(?:when|if|for|now|before|previously|instead|returns?)\b", text))
    return has_trigger and has_alt and has_contrast


def check_effect(witness, answer):
    """Accept explicit, ordered outcomes tied to the requested input and edit."""
    if not witness:
        return False
    tag = witness[0]
    if tag == "bool_guard":
        return _check_bool_guard_effect(witness, answer)
    if tag == "call_arg":
        return _check_call_arg_effect(witness, answer)
    if tag == "call_swap":
        return _check_call_swap_effect(witness, answer)
    if tag == "conditional_return":
        return _check_conditional_return_effect(witness, answer)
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
    return len(witness) == 6 and witness[0] not in ("bool_guard", "call_arg", "call_swap", "conditional_return")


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
    _, variable, value, old, new, active = witness
    before, after, cause = (" ".join(spans[selected[role]].casefold().split()).rstrip(".!")
                            for role in ("before", "after", "cause"))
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
