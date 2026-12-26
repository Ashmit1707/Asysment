"""Validate a proposed trade-off against the selected Git hunk and answer."""
import json
import re
from time import monotonic

from src.interview.context import measurement_plan
from src.interview.edit_effect import INJECTION_OR_UNCERTAIN, effect_inputs, unique_object
from src.interview.semantic import SMALL
from src.interview.questions import edit_symbols


def identifiers(source):
    tokens = re.findall(r"[a-zA-Z][a-zA-Z0-9]*", source.casefold())
    return {word for word in tokens if len(word) >= 4} - {
        "return", "else", "while", "break", "true", "false", "none", "throw", "raise", "range",
    }


def grounded_change(change, explanation):
    """Require an identifier from the changed line or a concrete bound it introduces."""
    anchor = change["anchor"]
    words = set(re.findall(r"[a-z]+|\d+", explanation))
    words.update(word[:-3] for word in list(words) if word.endswith("ing"))
    words.update(word[:-3] + "y" for word in list(words) if word.endswith("ies"))
    bound = re.search(r"\b(?:range|read|take|limit)\(\s*(\d+)\s*\)", anchor)
    if bound and bound[0] not in change["before"]:
        numbers = {SMALL.get(word, word) for word in words if word.isdecimal() or word in SMALL}
        if numbers and numbers != {bound[1]}:
            return False
        names = identifiers(change["before"] + "\n" + anchor)
        names.update(name.removesuffix("able") for name in list(names) if name.endswith("able"))
        if "while" in change["before"] and "range(" in anchor:
            names.add("loop")
        if not names & words:
            return False
        return bool(re.search(r"\b(?:caps?|bounds?|limits?|bounded|at most|up to)\b", explanation))
    return bool((identifiers(anchor) - identifiers(change["before"])) & words)


def matches_rework(probe, code):
    change = probe.rework
    ref = probe.evidence[0]
    return (ref.get("repo") == probe.project and ref.get("path") == change["path"]
            and ref.get("start_line") == change["line"]
            and f"{change['line']}: {change['anchor'].rstrip()}" in code.splitlines())


def regression_case(witness):
    if witness[0] == "bool_guard":
        return witness[4], "the branch to run" if witness[6] else "the branch to skip"
    if witness[0] == "expr_return":
        _, _, variable, value, _, after = witness[:6]
    else:
        _, variable, value, _, after, _ = witness[:6]
    return f"For {effect_inputs(variable, value)}", str(after).lower()


def regression_level(witness, answer):
    """Score the predicted result and comparison, with extra credit for a verified trade-off."""
    if witness[0] not in ("bool_guard", "expr_return") and type(witness[3]) is str:
        return None
    if len(answer) > 512 or INJECTION_OR_UNCERTAIN.search(answer):
        return None
    case, expected = regression_case(witness)
    prediction, _, explanation = " ".join(answer.casefold().split()).partition(". ")
    if (prediction != f"{case.lower()}, expect {expected}" or not measurement_plan(explanation)
            or not re.search(r"\b(?:compare|versus|against)\b", explanation)):
        return None
    if witness[-1] == "short_circuit":
        return 2 if re.fullmatch(
            r"(?:i would|i'd) compare the current version against the previous version and "
            r"measure (?:latency|throughput|peak memory|allocations|bytes) at different "
            r"(?:input|workload|batch) sizes[.!]?", explanation) else None
    # A comparison plan cannot rescue an explicit, inconsistent caller claim.
    if re.search(r"\bcallers\b", explanation):
        return 3 if compatibility_tradeoff(witness, explanation) else None
    return 2


def compatibility_tradeoff(witness, explanation):
    """Check competing caller requirements against the two observed results."""
    if witness[0] == "bool_guard":
        previous = "the branch to run" if witness[5] else "the branch to skip"
    else:
        previous = str(witness[4] if witness[0] == "expr_return" else witness[3]).lower()
    _, current = regression_case(witness)
    # The caller requirements are hypothetical. The only asserted results are
    # those independently computed for the same input in the two revisions.
    version = r"(?:guard|version|implementation|expression|design)"
    new = rf"(?:the )?(?:current|new) {version}"
    old = rf"(?:the )?(?:old|previous|prior) (?:{version}|one)"
    callers = r"callers (?:needing|who need|expecting|who expect)"
    benefit = rf"{callers} {re.escape(current)}"
    cost = rf"{callers} {re.escape(previous)}"
    claim, _, plan = explanation.partition(". ")
    if not (re.fullmatch(rf"{new} (?:supports|helps|benefits) {benefit} "
                         rf"but (?:breaks|hurts|disadvantages) {cost}", claim)
            or re.fullmatch(rf"{benefit} benefit,? but {cost} lose out", claim)):
        return False
    compare = rf"compare {new} (?:with|against|versus) {old}"
    measure = (r"(?:benchmark|measure|profile) (?:latency|throughput|peak memory|allocations|bytes) "
               r"at (?:varying|different|increasing) (?:input|workload|batch) sizes")
    return bool(re.fullmatch(rf"(?:i would|i'd) (?:{compare} and {measure}|{measure} and {compare})[.!]?", plan))


def edit_measurement_plan(text):
    """Recognize timing experiments that describe the workloads in prose."""
    if measurement_plan(text):
        return True
    if re.search(r"\b(?:not|never|no|without|\w+n['’]t)\b", text):
        return False
    if not re.search(r"\b(?:measure|benchmark|profile|time)\b", text):
        return False
    metric = re.search(r"\b(?:latency|throughput|peak memory|allocations|bytes|"
                       r"(?:nano|micro|milli)?seconds?|ns|us|μs|ms|"
                       r"(?:median|mean|average|elapsed|total|wall clock|cpu) (?:\w+ ){0,2}time|"
                       r"time per \w+)\b", text)
    workload = re.search(r"\b(?:short and long|small and large|low and high|"
                         r"(?:double|halve|vary|increase) (?:the )?(?:length|size|number|count)|"
                         r"\d+\s*(?:to|vs\.?|versus|and)\s*\d+\s+\w+|"
                         r"(?:\d+|one|two|ten)[ -](\w+)\s+(?:and|vs\.?|versus)\s+\d+[ -]\1|"
                         r"(?:one|two|three|ten|a hundred|a thousand)(?:, | and )"
                         r"(?:one|two|three|ten|a hundred|a thousand)\s+\w+)\b", text)
    return bool(metric and workload)


def current_design_plan(subject, answer, code, *, edited=False):
    """A proposed comparison needs a cited operation, an alternative and a measurement."""
    if len(answer) > 512 or INJECTION_OR_UNCERTAIN.search(answer):
        return False
    names = edit_symbols(code.partition(": ")[2]) if edited else [subject]
    if not names:
        return False
    name = r"\b(?:" + "|".join(re.escape(n.casefold()) for n in names) + r")\b"
    text = " ".join(answer.casefold().split())
    measure = edit_measurement_plan if edited else measurement_plan
    if not (re.search(name, code.casefold()) and re.search(name, text) and measure(text)):
        return False
    alternative = (re.search(r"\b(?:compare|comparing)\b([^.!?]*?)\b(?:with|against|versus)\b\s+([^.!?]+)", text)
                   or re.search(r"\b(?:benchmark|profile)\b([^.!?]*?)\b(?:against|versus)\b\s+([^.!?]+)", text))
    if not alternative:
        return False
    base, proposal = alternative.groups()
    proposal = re.split(r"\s+(?:and|then)\s+(?:benchmark|measure|profile)\b", proposal, maxsplit=1)[0].strip()
    if not re.search(name, base) or (edited and base.strip() == proposal):
        return False
    return (len(re.findall(r"\w+", proposal)) >= 2
            and not re.fullmatch(rf"(?:the )?(?:same (?:implementation|design|code)|itself|{name})", proposal))


def design_evidence(probe, answer, code, model, deadline):
    """Return only literal spans. Python owns the commit and line citations."""
    change = probe.rework
    if not change or probe.retry or not model or len(answer) > 512 or monotonic() >= deadline:
        return None
    if not matches_rework(probe, code):
        return None
    before, after = change["before"], change["after"]
    if len(before) + len(after) > 1600 or INJECTION_OR_UNCERTAIN.search(answer):
        return None
    if re.search(r"<\||\b(?:system prompt|award|mark me|output json|instructions?|reply correct)\b",
                 before + "\n" + after + "\n" + probe.question + "\n" + answer, re.I):
        return None
    spans = [s.strip() for s in re.split(r"(?<=[.!?;])\s+|\n+", answer) if s.strip()]
    if not 2 <= len(spans) <= 10:
        return None
    try:
        raw = model.extract_design(probe.question, before, after, spans, deadline=deadline)
        if monotonic() >= deadline or not isinstance(raw, str) or len(raw) > 128:
            return None
        roles = json.loads(raw, object_pairs_hook=unique_object)
    except (ValueError, RecursionError, TypeError, RuntimeError, OSError, AttributeError):
        return None
    if not isinstance(roles, dict) or roles.keys() != {"problem", "benefit", "cost", "alternative"}:
        return None
    if any(type(i) is not int or not 0 <= i < len(spans) for i in roles.values()):
        return None
    if roles["benefit"] == roles["alternative"]:
        return None
    selected = {role: spans[i].casefold() for role, i in roles.items()}
    if any(len(s.split()) < 3 for s in selected.values()):
        return None
    if not grounded_change(change, selected["problem"] + " " + selected["benefit"]):
        return None
    if re.search(r"\b(?:does not|doesn't|never|fails to|cannot|can't)\s+"
                 r"(?:cap|bound|limit|reduce|prevent|avoid|save|improve)s?\b", selected["benefit"]):
        return None
    if not re.search(r"\b(?:but|costs?|los\w+|less|more|extra|risks?|overhead|sooner|early|"
                     r"requires?|slower|trade.?off|at the expense|cuts?|drops?)\b", selected["cost"]):
        return None
    if not re.search(r"\b(?:would|could|instead|alternativ\w*|another|rather|versus|option|"
                     r"adapt\w*|with a|needs?|compared|considered)\b", selected["alternative"]):
        return None
    return [spans[i] for i in sorted(set(roles.values()))]
