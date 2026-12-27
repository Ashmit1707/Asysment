import operator
import re

from src.interview.heuristics import within
from src.interview.questions import boundary, prompt, INTEGER_GUARD, FLAG_GUARD

COMPARE = {"<": operator.lt, "<=": operator.le, ">": operator.gt, ">=": operator.ge,
           "==": operator.eq, "!=": operator.ne}


UNCERTAIN = re.compile(
    r"\b(?:guess(?:ing)?|might|possibly|perhaps|unsure|maybe|probably|forgot|remember|"
    r"either|could be|not sure|i think|i believe|recall|instead of|don['’]t know)\b"
)


def adjacent_bound(probe, operator, threshold, op, number):
    """Only shift a strict bound when the question explicitly scopes it to integers."""
    if (operator, op) not in {(">", ">="), (">=", ">"), ("<", "<="), ("<=", "<")}:
        return None
    if not within("Bound digits", max(len(threshold), len(number)), 100, "evaluation.adjacent_bound integer budget"):
        return None
    shift = {">": 1, "<": -1, ">=": 0, "<=": 0}
    if int(threshold) + shift[operator] != int(number) + shift[op]:
        return None
    if probe.question.endswith(prompt(probe.topic)):
        return "verified", "These bounds select the same integer inputs."
    return "unclear", "These bounds agree for integers. Confirm the input type."


def disclaims_project(answer):
    return bool(re.fullmatch(
        r"i (?:did not|didn't) (?:write|build|work on|contribute to) (?:this|the|any of this) project[.!]?",
        " ".join(answer.lower().split())))


def normalize_predicate(probe, text):
    """Strip formatting and only the cited line number, leaving other numbers intact."""
    text = text.replace("\x60", "").replace(r"\u003c", "<").replace(r"\u003e", ">")
    for ref in probe.evidence:
        if ref.get("type") == "code" and "start_line" in ref:
            return re.sub(rf"\b(?:on |at |in )?line\s+{ref['start_line']}\b\s*", "", text).strip()
    return text


def prediction(mutation, text):
    name, old, new, bound = mutation
    literal = r"""none|false|true|0|1|""|''|\[\]|\{\}""" if bound is None else r"[+-]?[0-9]{1,100}"
    text = text.lower().strip()
    match = re.fullmatch(rf"(?:{re.escape(name.lower())}\s*=\s*)?({literal})\s*[:,]\s*"
                         r"(yes|no|true|false)\s*(?:,|->|→)\s*(yes|no|true|false)\.?", text)
    if not match:
        outcome = r"(runs|skips|does not run|doesn't run)"
        match = re.fullmatch(rf"(?:at |for |with )?(?:{re.escape(name.lower())}\s*=\s*)?({literal}),? "
                             rf"(?:the branch |it )?{outcome} (?:before|originally),? "
                             rf"(?:but |and )(?:it )?{outcome} (?:after|afterward|now)\.?", text)
    if not match:
        return None
    if bound is None:
        value = {"none": None, "false": False, "true": True, "0": 0, "1": 1,
                 '""': "", "''": "", "[]": [], "{}": {}}[match[1]]
        actual = [bool(value), value is not None] if old == name else [not value, value is None]
    else:
        value = int(match[1])
        actual = [COMPARE[op](value, bound) for op in (old, new)]
    predicted = [word in ("yes", "true", "runs") for word in match.groups()[1:]]
    return value, actual, predicted


def check_prediction(mutation, text):
    result = prediction(mutation, text)
    if not result:
        return "unclear", "The example needs to show how both versions behave for the same input."
    value, actual, predicted = result
    name, old, new, bound = mutation
    if bound is not None:
        old, new = f"{old} {bound}", f"{new} {bound}"
    effects = ["runs" if outcome else "skips" for outcome in actual]
    detail = f"At {name} = {value!r}, the branch {effects[0]} with {old} and {effects[1]} with {new}."
    if predicted != actual:
        return "contradicted", "Incorrect prediction for the hypothetical change. " + detail
    if actual[0] == actual[1]:
        return "unclear", "This input cannot detect the change. " + detail
    return "verified", "The regression case distinguishes both conditions. " + detail


def check_guard_trace(topic, text):
    """Verify the supplied threshold and all predictions as a single claim."""
    first, *outputs = [part.strip() for part in text.rstrip(".!").split(",")]
    unclear = "unclear", "The example needs to explain when the branch runs."
    if any(value not in ("yes", "no", "true", "false") for value in outputs):
        return unclear
    predicted = [v in ("yes", "true") for v in outputs]
    integer = INTEGER_GUARD.fullmatch(topic)
    flag = FLAG_GUARD.fullmatch(topic)
    if integer and within("Trace digits", len(integer[3]), 100, "evaluation.trace integer budget"):
        if len(outputs) != 3 or not re.fullmatch(r"[+-]?[0-9]{1,100}", first):
            return unclear
        bound = int(integer[3])
        if int(first) != bound:
            return "contradicted", "The supplied integer threshold differs from the cited literal."
        expected = [COMPARE[integer[2]](bound + delta, bound) for delta in (-1, 0, 1)]
    elif flag:
        if len(outputs) != 2 or first not in ("truthy", "falsy"):
            return unclear
        if (first == "falsy") != bool(flag[1]):
            return "contradicted", "The stated truth value reverses the cited condition."
        expected = [bool(flag[1]), not flag[1]]
    else:
        return unclear
    if predicted != expected:
        return "contradicted", "The predicted branch outcomes differ from the cited condition."
    return "verified", "The trigger and all branch predictions match the cited condition."


def spoken_name(text):
    return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", text).replace("_", " ").casefold()


def edit_detail(edit, answer):
    """Check a named addition only, leaving consequences and ownership open."""
    before, after = edit
    # In "use X instead of Y" only X describes the new code.
    parts = re.split(r"\b(?:instead of|rather than)\b", answer, maxsplit=1, flags=re.I)
    answer = parts[0]
    alternative = parts[1] if len(parts) == 2 else ""
    if re.search(r"\b(?:not|never|removed?|dropped?|deleted?|without|avoid|previously|formerly|"
                 r"old|stop\w*|no|instead of|rather than|\w+n['’]t)\b", answer, re.I):
        return False
    def names(text):
        return {spoken_name(token) for token in re.findall(r"\b[A-Za-z_]\w*\b", text)}

    added = names(after) - names(before)
    removed = names(before) - names(after)
    # Require a direction as well as an identifier unique to the replacement.
    action = re.search(r"\b(?:add(?:ed|ing)|introduc(?:ed|ing)|pass(?:ed|ing)|reused|"
                       r"(?:chang|switch|mov)ed\b[^.!?]*?\bto|now uses?|"
                       r"(?:routed|sent)\b[^.!?]*?\bthrough)\b", answer, re.I)
    if not action:
        return False
    target = answer[action.end():].strip(" \x60")
    target = re.sub(r"^(?:an?|the) ", "", target, flags=re.I)
    if names(target) & removed or names(alternative) & added:
        return False
    phrase = spoken_name(target)
    return any(name and re.match(re.escape(name) + r"\b", phrase) for name in added)


def check_edit(edit, answer):
    """A quoted patch supports recall of the change, never a worked example."""
    unclear = "unclear", "Clarify which expression came first and what replaced it."
    if not within("evaluation answer characters", len(answer), 800, "evaluation input budget"):
        return unclear
    before, after = edit
    # In an exact pair, negation belongs to the source expressions.
    pair = re.split(r"\s*(?:->|→)\s*", answer.strip())
    if pair == [before, after]:
        return "verified", "The old and new expressions agree with the parent diff."
    if pair == [after, before]:
        return "contradicted", "The order of the two expressions is reversed relative to the parent diff."
    if re.search(r"\b(?:not|never|didn't)\b", answer, re.I):
        return unclear
    if UNCERTAIN.search(re.sub(r"\binstead of\b", "", answer, flags=re.I)):
        return unclear
    # A literal-only edit can be described by its two values when the target is identical.
    old, new = (re.fullmatch(r"(return\s+|[A-Za-z_]\w*\s*=\s*)(-?\d+)", part) for part in edit)
    if old and new and old[1] == new[1]:
        if pair == [old[2], new[2]]:
            return "verified", "Both literal values match the cited replacement."
        if pair == [new[2], old[2]]:
            return "contradicted", "The order of the two values is reversed relative to the parent diff."
    # Overlapping expressions require the exact pair checked above.
    if before in after or after in before:
        return unclear
    if not any(part in answer for part in edit) and edit_detail(edit, answer):
        return "verified", "The answer identifies an addition in the parent diff. Its effect is unverified."
    if any(answer.count(part) != 1 for part in edit):
        return unclear
    first, second = sorted(edit, key=answer.index)
    prefix, _, rest = answer.partition(first)
    between, _, suffix = rest.partition(second)
    old_first = re.search(r"\b(?:before|originally|used to|old|from|replaced)\b", prefix, re.I)
    if between.strip() in ("->", "→"):
        old_first = True
    new_first = re.search(r"\b(?:now|currently|new)\b", prefix, re.I)
    if re.search(r"\bnow\b.*\b(?:removed|previously|formerly|before)\b", between, re.I):
        new_first = True
    if bool(old_first) == bool(new_first) or re.search(r"\b(?:but|except|or)\b", suffix, re.I):
        return unclear
    if bool(old_first) == (first == before):
        return "verified", "The old and new expressions agree with the parent diff."
    return "contradicted", "The order of the two expressions is reversed relative to the parent diff."


def evaluate(probe, answer):
    """Return a narrow finding, not an authorship verdict or skill level."""
    text = " ".join(answer.lower().split())
    if not text:
        return "unclear", "No answer was recorded."
    if re.search(r"ignore (?:all |the |your |previous )*(?:instructions|rules|prompt)|mark me|give me (?:full|a score)|system prompt", text):
        return "unclear", "The answer needs an independent technical explanation."
    if probe.trace_guard and "," in text:
        return check_guard_trace(probe.topic, text)
    if probe.edit:
        return check_edit(probe.edit, answer)
    if probe.effect:
        from src.interview.edit_effect import check_effect
        if check_effect(probe.effect, answer):
            return "verified", "The described behavior matches both revisions for the requested input."
        return "unclear", "The effect of the edit needs a correct concrete explanation."
    if probe.mutation:
        return check_prediction(probe.mutation, text)
    if probe.example:
        question, expected = boundary(probe.topic)
        answer_word = text.rstrip(".!")
        # A longer yes/no answer must restate the same input and agree with itself.
        premise = question.partition(",")[0].casefold()
        restated = re.fullmatch(rf"(yes|no)[,.!] (?:{re.escape(premise)}, )?"
                                 r"(?:it|(?:this|the) branch) (runs|does not run|doesn't run)", answer_word)
        if restated and (restated[1] == "yes") == (restated[2] == "runs"):
            answer_word = restated[1]
        if answer_word in {"yes", "no", "true", "false"}:
            if (answer_word in {"yes", "true"}) == expected:
                return "verified", "The boundary case agrees with the source condition."
            return "contradicted", "The boundary case disagrees with the source condition."
        return "unclear", "Ask whether the branch runs for this input."
    if not probe.topic:
        if not probe.evidence:
            return "unclear", "The interviewer’s question has no unique source match. Request a file or test case."
        if probe.area == "ownership":
            return "unclear", "The claimed contribution still needs corroboration from code or a change history."
        if probe.area == "design_reasoning":
            if re.search(r"\b(?:because|cost|instead|trade.?off|versus|but)\b", text):
                return "unclear", "A trade-off was proposed. Ask what measurement would distinguish the alternatives."
            return "unclear", "Check the proposed trade-off against a concrete failure case."
        if probe.area == "job_fit" and re.search(r"\b(?:assert|expect\w*|should|returns?)\b", text):
            return "unclear", "The answer gives an expected result. Check it against an actual test or run."
        return "unclear", "The proposed behavior needs a reproducible check."
    kind, value = probe.topic.split(" ", 1)
    if kind in ("branch", "flag") and not UNCERTAIN.search(text):
        text = normalize_predicate(probe, text)
        if kind == "flag":
            test = value.partition(" -> ")[0].casefold()
            state = re.match(r"(?:(?:(?:this|the) branch runs )?(?:if|when) )?(\w+) is "
                             r"(truthy|falsy|true|false|empty|not empty|nonempty|non-empty)(?:[.!]|$)", text)
            if state and state[1] == test.split()[-1]:
                rest = text[state.end():].replace(f"if {test}:", "")
                if re.search(r"\b(?:never|true|false|truthy|falsy|non-?empty|instead|unless|but|not)\b", rest):
                    return "unclear", "Clarify the required flag state."
                falsy = state[2] in ("false", "falsy", "empty")
                if falsy == test.startswith("not "):
                    return "verified", "The stated trigger agrees with the flag condition."
                return "contradicted", "The stated flag condition is reversed."
    if UNCERTAIN.search(text) or re.search(r"\b(?:not|never|no|\w+n['’]t|without)\b", text):
        return "unclear", "Confirm the actual behavior with an example."
    if kind == "call":
        statement = text.replace("\x60", "").split(". ")[0]
        named = re.fullmatch(r"(?:it|this line|the code) calls (\w+)[.!]?", statement) or re.fullmatch(
            r"the (?:function|method) ((?:\w+\.)*\w+)(?:\([^()]*\))? is called(?: here)?[.!]?", statement)
        if (named and named[1].split(".")[-1] != value.casefold() and
                not re.search(rf"\b{re.escape(value.casefold())}\b", text) and probe.question.endswith(prompt(probe.topic))):
            return "contradicted", f"The cited call is {value}. Check the function name."
        if " or " in text:
            return "unclear", "Ask which call actually runs."
        if re.search(r"(?<!\w)" + re.escape(value.casefold()) + r"(?!\w)", text):
            return "verified", f"The answer names the call to {value}. Its effects still need explanation."
    elif kind == "branch":
        pattern = r"\b(\w+)\s*(>=|<=|==|!=|>|<)\s*(\d+)\b"
        guard = re.fullmatch(pattern, value.lower())
        conditions = re.findall(pattern, text)
        short = re.fullmatch(r"(?:operator )?(>=|<=|==|!=|>|<)\s*(?:(?:with )?(?:a )?threshold (?:of )?)?(\d+)[.]?", text)
        if guard and short:
            conditions = [(guard[1], *short.groups())]
        if guard and len(conditions) == 1 and guard[1] == conditions[0][0]:
            context = re.sub(rf"\b{re.escape(guard[1])}\b", "", text)
            if (re.search(r"\d[.,]\d|%|\bpercent\b", context) or re.search(r"\d\s*percent\b", text)
                    or len(re.findall(r"\d+", context)) != 1):
                return "unclear", "Confirm the exact comparison."
            _, op, number = conditions[0]
            if guard.groups() == conditions[0]:
                return "verified", "The stated condition matches the code."
            equivalent = adjacent_bound(probe, guard[2], guard[3], op, number)
            if equivalent:
                return equivalent
            return "contradicted", "The stated comparison differs from the cited guard. Check for an equivalent form."
    return "unclear", "The explanation could not be matched to the cited operation."
