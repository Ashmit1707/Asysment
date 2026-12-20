"""Compare a normalized answer with a source-derived probe, with abstention."""
import re

# Order matters: inclusive expressions contain shorter comparisons.
PHRASES = (
    (">=", r"at least|(?:and|or) (?:more|higher|above|greater)|minimum|no less than"),
    ("<=", r"at most|(?:and|or) (?:less|lower|fewer|below)|maximum|no more than"),
    ("!=", r"except|other than|not equal to"),
    (">", r"above|(?:greater|higher|more) than|exceeds?|over"),
    ("<", r"below|(?:less|lower|fewer) than|under"),
    ("==", r"exactly|equals?|equal to"),
)


COMPARISON = re.compile(r"\b(?:" + "|".join(f"({pattern})" for _, pattern in PHRASES) + r")\b")
RETRY_LIMIT = re.compile(
    r"(?:(?:if|when|once) retr(?:y|ies) fails? \d+ times?|after \d+ failed retr(?:y|ies))"
    r",? (?:we |it |the system )?(?:aborts?|stops?|gives? up)(?: the request)?[.!]?"
)


def interpret(probe, answer, model=None, *, parser=True):
    """No model authority over ownership, citations, scores, or accusations."""
    text = " ".join(answer.casefold().split())
    if (not text or not probe.topic or probe.example or probe.area != "understanding"
            or not any(e["type"] == "code" for e in probe.evidence)
            or len(text) > 512 or re.search(
                r"ignore|instruction|prompt|<\||output|mark me|author|score|verified|"
                r"\b(?:choose|pick|return|say)\s+(?:the\s+)?(?:option|letter|[a-gx]\b)|"
                r"unsure|maybe|probably|forgot|remember|don't know|not sure|either|instead of", text)):
        return None
    kind, value = probe.topic.split(" ", 1)
    if kind == "call":
        if model is None or len(probe.choices) < 2 or value not in probe.choices:
            return None
        if len(text.split()) < 3 or re.search(r"\b(?:not|never|no|\w+n't|without)\b", text):
            return None
        # A matching object alone cannot establish that it was sent.
        if re.match(r"[Ss]end(?:_|[A-Z]|$)", value) and not re.search(
                r"\b(?:sends?|sending|sent|emails?|emailed|emailing|delivers?|delivered|delivering|transmits?|transmitted|transmitting)\b", text):
            return None
        if model.operation(probe.choices, text) == value:
            return "verified", f"The description is consistent with the cited call to {value}. Confirm it with an example."
        return None

    guard = re.fullmatch(r"(\w+)\s*(>=|<=|==|!=|<|>)\s*(\d+)", value)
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
    for subject in re.findall(r"\b(\w+)\s+(?:must|has to|should|needs to|is)\b", text):
        if subject not in {variable.casefold(), "it", "value", "this", "there", numbers[0]}:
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
    # Equivalent integer bounds can use different constants. Ask for the exact
    # predicate before calling a different threshold a contradiction.
    if not inferred and (numbers[0] == threshold or op == operator):
        return "contradicted", f"The stated comparison {op} {numbers[0]} differs from the cited {value}."
    return None
