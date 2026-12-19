import re

from src.interview.questions import boundary


def disclaims_project(answer):
    return bool(re.fullmatch(
        r"i (?:did not|didn't) (?:write|build|work on|contribute to) (?:this|the|any of this) project[.!]?",
        " ".join(answer.lower().split())))


def evaluate(probe, answer):
    """Return a narrow finding, not an authorship verdict or skill level."""
    text = " ".join(answer.lower().split())
    if not text:
        return "unclear", "No answer was recorded."
    if re.search(r"ignore (?:all |the |your |previous )*(?:instructions|rules|prompt)|mark me|give me (?:full|a score)|system prompt", text):
        return "unclear", "The answer needs an independent technical explanation."
    if probe.example:
        _, expected = boundary(probe.topic)
        answer_word = text.rstrip(".!")
        if answer_word in {"yes", "no", "true", "false"}:
            if (answer_word in {"yes", "true"}) == expected:
                return "verified", "The boundary case agrees with the source condition."
            return "contradicted", "The boundary case disagrees with the source condition."
        return "unclear", "Ask whether the branch runs at equality."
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
    if re.search(r"\b(?:not|never|no|isn't|don't|unsure|maybe|without)\b", text):
        return "unclear", "Confirm the actual behavior with an example."
    kind, value = probe.topic.split(" ", 1)
    if kind == "call":
        if re.search(r"(?<!\w)" + re.escape(value.casefold()) + r"(?!\w)", text):
            return "verified", f"The answer names the call to {value}. Its effects still need explanation."
    else:
        expression = re.sub(r"\s+", "", value.lower())
        conditions = re.findall(r"\b\w+\s*(?:>=|<=|==|!=|>|<)\s*\d+\b", text)
        for condition in conditions:
            normalized = re.sub(r"\s+", "", condition)
            if normalized == expression:
                return "verified", "The stated condition matches the code."
        if any(re.match(r"\w+", c)[0] == re.match(r"\w+", expression)[0] for c in conditions):
            return "contradicted", "The stated comparison differs from the cited guard. Check for an equivalent form."
    return "unclear", "The explanation could not be matched to the cited operation."
