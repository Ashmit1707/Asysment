"""Check a small, statically decidable class of changed functions."""
import ast
import json
import operator
import re
from time import monotonic


COMPARISONS = {ast.Lt: operator.lt, ast.LtE: operator.le, ast.Gt: operator.gt,
               ast.GtE: operator.ge, ast.Eq: operator.eq, ast.NotEq: operator.ne}


def guard_return(source, line):
    """Recognize a pure integer function containing one guard and two literal returns."""
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError, RecursionError):
        return None
    for function in ast.walk(tree):
        if not isinstance(function, ast.FunctionDef) or function.decorator_list:
            continue
        args = function.args
        if (len(args.args) != 1 or args.posonlyargs or args.kwonlyargs or args.vararg or
                args.kwarg or len(function.body) != 2):
            continue
        guard, fallback = function.body
        if not isinstance(guard, ast.If) or guard.lineno != line or guard.orelse or len(guard.body) != 1:
            continue
        test = guard.test
        if (not isinstance(test, ast.Compare) or len(test.ops) != 1 or
                type(test.ops[0]) not in COMPARISONS or not isinstance(test.left, ast.Name) or
                test.left.id != args.args[0].arg):
            continue
        bound = test.comparators[0]
        result = guard.body[0]
        if not isinstance(bound, ast.Constant) or type(bound.value) is not int or abs(bound.value) > 10**9:
            continue
        if not all(isinstance(node, ast.Return) and isinstance(node.value, ast.Constant)
                   and type(node.value.value) is int and abs(node.value.value) <= 10**9
                   for node in (result, fallback)):
            continue
        return function.name, test.left.id, type(test.ops[0]), bound.value, result.value.value, fallback.value.value
    return None


def effect_witness(before, after, old_line, new_line):
    old, new = guard_return(before, old_line), guard_return(after, new_line)
    if not old or not new or old[:2] != new[:2] or old[4:] != new[4:]:
        return ()
    for value in sorted({n + offset for n in (old[3], new[3]) for offset in (-1, 0, 1)}):
        results = tuple(spec[4] if COMPARISONS[spec[2]](value, spec[3]) else spec[5]
                        for spec in (old, new))
        if results[0] != results[1]:
            return old[0], old[1], value, *results, COMPARISONS[new[2]](value, new[3])
    return ()


def check_effect(witness, answer):
    """Accept explicit, ordered outcomes tied to the requested input and guard."""
    _, variable, value, old, new, active = witness
    text = " ".join(answer.casefold().split()).rstrip(".!")
    if len(text) > 512 or re.search(r"\b(?:maybe|if|unless|or|not|never|ignore|instruction|prompt)\b|<\|", text):
        return False
    # Require the candidate to explain the changed guard alongside both outcomes.
    # The expected outcome is private and never appears in the question.
    match = re.fullmatch(
        r"(?:for " + re.escape(variable.casefold()) + r"\s*=\s*" + str(value) + r",? )?"
        r"(?:before|previously|originally|used to) (?:it )?(?:return(?:ed|s)? )?(-?\d+)"
        r"[,;.]? (?:and |but )?(?:after|now|currently) (?:it )?(?:return(?:ed|s)? )?(-?\d+)"
        r"[,;]? because (?:the )?(?:guard|condition|comparison) (?:now )?"
        r"(passes|fails|is true|is false|includes the input|excludes the input)", text)
    if not match or (int(match[1]), int(match[2])) != (old, new):
        return False
    return (match[3] in ("passes", "is true", "includes the input")) == active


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


def validate_extraction(witness, spans, raw):
    """Check every clause, including temporal direction and causal polarity."""
    if not isinstance(raw, str) or len(raw) > 128 or len(spans) != 3:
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
    spans = effect_spans(answer)
    if not spans or not model or monotonic() >= deadline:
        return False
    try:
        raw = model.extract_effect(question, spans, deadline=deadline)
    except (RuntimeError, ValueError, OSError, TypeError, AttributeError):
        return False
    return monotonic() < deadline and validate_extraction(witness, spans, raw)
