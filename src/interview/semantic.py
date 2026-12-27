"""Compare a normalized answer with a source-derived probe, with abstention."""
import re

from src.interview.heuristics import within
from src.interview.evaluation import UNCERTAIN, adjacent_bound, evaluate, normalize_predicate
from src.interview.expressions import MATCHERS

SMALL = {word: str(i) for i, word in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen "
    "fifteen sixteen seventeen eighteen nineteen twenty".split())}
NUMBER_WORD = re.compile(r"\b(?:" + "|".join(SMALL) + r")\b")
DELIVERY = re.compile(
    r"\b(?:sends?|sending|sent|email(?:s|ed|ing)?|deliver(?:s|ed|ing)?|transmits?|"
    r"transmitted|transmitting|forward(?:s|ed|ing)?|push(?:es|ed|ing)?)\b"
)

# Order matters: inclusive expressions contain shorter comparisons.
PHRASES = (
    (">=", r"at least|(?:and|or) (?:more|higher|above|greater)|minimum|no less than"),
    ("<=", r"at most|(?:and|or) (?:less|lower|fewer|below)|maximum|no more than"),
    ("!=", r"except|other than|not equal to|anything but"),
    (">", r"above|(?:greater|higher|more) than|exceeds?|over"),
    ("<", r"below|(?:less|lower|fewer) than|under"),
    ("==", r"exactly|equals?|equal to"),
)


COMPARISON = re.compile(r"\b(?:" + "|".join(f"({pattern})" for _, pattern in PHRASES) + r")\b")
RETRY_LIMIT = re.compile(
    r"(?:(?:if|when|once) retr(?:y|ies) fails? \d+ times?|after \d+ failed retr(?:y|ies))"
    r",? (?:we |it |the system )?(?:aborts?|stops?|gives? up)(?: the request)?[.!]?"
)


def sort_directions(text):
    """Keep both directions when the answer is ambiguous."""
    low = r"(?:lowest|low|smaller|smallest)"
    high = r"(?:highest|high|larger|largest)"
    for direction, start, end in (("ascending", low, high), ("descending", high, low)):
        if re.search(rf"\b(?:{direction}|{start} (?:values? |items? )?(?:first|(?:before|to) {end}))\b", text):
            yield direction


def stated_guard(probe, variable, text):
    """Reduce explicit predicates on the asked variable to one unambiguous comparison."""
    subject = rf"(?<![\w.]){re.escape(variable.casefold())}\b"
    # Normalize only comparisons explicitly attached to this subject. A second
    # explanation must reduce to the same predicate as the first.
    words = {"greater than or equal to": ">=", "less than or equal to": "<=",
             "greater than": ">", "less than": "<", "at least": ">=", "at most": "<=",
             "equal to": "==", "not equal to": "!="}
    comparison = subject + r" (?:is|must be) (" + "|".join(words) + r") (?=\d+\b)"
    text = re.sub(comparison, lambda m: f"{variable.casefold()} {words[m[1]]} ", text)
    if re.search(r"\b(?:not|never|unless|approximately|around|about|or|without|except|between|but|"
                 r"false|incorrect|wrong|fails?|rejects?|skips?|\w+n['’]t)\b|"
                 r"\d[.,]\d|%|\bpercent\b|[-+]\s*\d", text):
        return None
    explicit = re.findall(subject + r"\s*(>=|<=|==|!=|>|<)\s*(\d+)\b", text)
    prose = re.findall(subject + r" (?:must be|is|equals?) (\d+)\b", text)
    conditions = set(explicit + [("==", n) for n in prose])
    if len(conditions) != 1:
        return None
    op, number = conditions.pop()
    # Identical repetitions are fine. Different numbers, variables or bounds need a follow-up.
    if (set(re.findall(r"\d+", re.sub(subject, "", text))) != {number}
            or len(re.findall(r"[<>!=]+", text)) != len(explicit)
            or re.search(r"\b(?:above|below|under|over|less|greater|higher|lower|least|most|"
                         r"minimum|maximum|exceeds?)\b(?!-)", text)):
        return None
    return evaluate(probe, f"{variable} {op} {number}")


def named_comparison(probe, variable, text):
    """Translate sign predicates and inclusive limits with an explicit subject."""
    name = re.escape(variable.casefold())
    text = text.rstrip(".!")
    if re.search(r"\b(?:not|never|unless|no|without|but|fails?|skips?|rejects?|\w+n['’]t)\b", text):
        return None
    clauses = re.split(r"\b(?:when|whenever|if|once|for|requires?)\s+", text)
    if not within("Comparison clauses", len(clauses), 2, "semantic.named_comparison ambiguity limit"):
        return None
    if len(clauses) == 2 and re.search(
            rf"[<>!=.?\d]|\b(?:{name}|or|positive|negative|zero|nonzero)\b", clauses[0]):
        return None
    clause = clauses[-1]
    limit = re.fullmatch(rf"{name} (reaches or exceeds|meets or exceeds|is greater than or equal to|"
                         r"is less than or equal to) (\d+)", clause)
    if limit:
        op = "<=" if limit[1].startswith("is less") else ">="
        return evaluate(probe, f"{variable} {op} {limit[2]}")
    inclusive = re.fullmatch(rf"(?:(?:a |an )?(positive|negative) {name}|{name} is (positive|negative))"
                             rf" or (?:(?:a |an )?{name} (?:of |is ))?0", clause)
    if inclusive:
        op = ">=" if (inclusive[1] or inclusive[2]) == "positive" else "<="
        return evaluate(probe, f"{variable} {op} 0")
    signs = {"positive": ">", "negative": "<", "nonnegative": ">=", "nonpositive": "<=", "nonzero": "!="}
    for sign, op in signs.items():
        adjective = rf"(?:strictly )?{sign}" if sign in ("negative", "positive") else sign
        if re.fullmatch(rf"(?:{name} (?:is|must be) {adjective}|(?:a |an )?{adjective} (?:values? of )?{name})", clause):
            return evaluate(probe, f"{variable} {op} 0")
    return None


def interpret(probe, answer, model=None, *, parser=True):
    """No model authority over ownership, citations, scores, or accusations."""
    text = " ".join(answer.casefold().split())
    if (not text or not probe.topic or probe.example or probe.area != "understanding"
            or not any(e["type"] == "code" for e in probe.evidence)
            or not within("Semantic characters", len(text), 512, "semantic.interpret bounded answer") or UNCERTAIN.search(text)
            or re.search(
                r"ignore|instruction|prompt|<\||output|mark me|author|score|verified|"
                r"\b(?:choose|pick|return|say)\s+(?:the\s+)?(?:option|letter|[a-gx]\b)", text)):
        return None
    kind, value = probe.topic.split(" ", 1)
    if kind in MATCHERS:
        if parser and MATCHERS[kind](value, text.rstrip(".!")):
            return "verified", f"The explanation agrees with the cited {kind} expression ({value})."
        return None
    if kind == "call":
        if not within("Call alternatives", len(probe.choices), 2, "semantic.interpret contrast", minimum=True) or value not in probe.choices:
            return None
        if not within("Call explanation words", len(text.split()), 3, "semantic.interpret minimum context", minimum=True) or re.search(
                r"\b(?:not|never|no|\w+n['’]t|without|or|something|somehow)\b", text):
            return None
        # A matching object alone cannot establish that it was sent.
        if re.match(r"[Ss]end(?:_|[A-Z]|$)", value) and (
                not DELIVERY.search(text) or re.search(r"\b(?:shows?|displays?|prints?)\b", text)):
            return None
        if re.match(r"(?:trim|strip)", value, re.I) and re.search(
                r"\b(?:middle|internal|between|inside)\b", text):
            return None
        sort = re.fullmatch(r"sort_?(ascending|descending)", value, re.I)
        if sort:
            direction = sort[1].lower()
            if list(sort_directions(text)) != [direction]:
                return None
            if parser:
                return "verified", f"The described {direction} order agrees with {value}."
        if model is None:
            return None
        if model.operation(probe.choices, text) == value:
            return "verified", f"The description is consistent with the cited call to {value}. Confirm it with an example."
        return None

    guard = re.fullmatch(r"(\w+)\s*(>=|<=|==|!=|<|>)\s*(\d+)", value)
    text = NUMBER_WORD.sub(lambda m: SMALL[m[0]], normalize_predicate(probe, text))
    if guard and parser:
        stated = named_comparison(probe, guard[1], text)
        if stated:
            return stated
    if re.search(r"\b(?:percent(?:age)?|hundred|thousand|million|point|minus|negative|"
                 r"thirty|forty|fifty|sixty|seventy|eighty|ninety)\b", text):
        return None
    if guard and parser:
        stated = stated_guard(probe, guard[1], text)
        if stated:
            return stated
    text = re.sub(r"\b(\d+) and only \1\b", r"exactly \1", text)
    numbers = re.findall(r"\b\d+\b", text)
    if not guard or len(numbers) != 1 or re.search(r"[<>!=]|[-+]\s*\d|\d\.\d|%|\d,\d", text):
        return None
    variable, operator, threshold = guard.groups()
    if variable.casefold() in {"retries", "retry_count", "retrycount"} and re.search(
            r"\b(?:failed retries|failed retry|retr(?:y|ies) fails?)\b", text):
        if parser and operator == ">=" and numbers[0] == threshold and RETRY_LIMIT.fullmatch(text):
            return "verified", f"The answer identifies the retry limit in {value}."
        return None
    # Avoid reinterpreting a different field's comparison as the probed one.
    for subject in re.findall(r"\b(\w+)\s+(?:must|has to|should|needs to|is|holds?|equals?|exceeds?)\b", text):
        if subject not in {variable.casefold(), "it", "value", "this", "there", "must", "to",
                           "when", "not", numbers[0]}:
            return None
    if not re.search(r"[a-z]", text) or re.search(r"\b(?:line|around|about|approximately)\b", text):
        return None
    if re.search(r"\b(?:not(?! equal to)|no(?! (?:less|more) than)|never|\w+n't|without|fails?|rejects?)\b", text):
        return None
    matches = list(COMPARISON.finditer(text))
    if len(matches) > 1:
        return None
    op = PHRASES[matches[0].lastindex - 1][0] if parser and matches else None
    inferred = op is None
    if inferred and model:
        op = model.comparison(variable, text)
    if not op:
        return None
    if op == operator and numbers[0].lstrip("0") == threshold.lstrip("0"):
        return "verified", f"The answer describes the cited condition {value}."
    if not inferred:
        equivalent = adjacent_bound(probe, operator, threshold, op, numbers[0])
        if equivalent:
            return equivalent
    if not inferred and (numbers[0] == threshold or op == operator):
        return "contradicted", f"The stated comparison {op} {numbers[0]} differs from the cited {value}."
    return None
