"""Validate a proposed trade-off against the selected Git hunk and answer."""
import json
import re
from time import monotonic

from src.interview.edit_effect import INJECTION_OR_UNCERTAIN, unique_object
from src.interview.semantic import SMALL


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


def design_evidence(probe, answer, code, model, deadline):
    """Return only literal spans. Python owns the commit and line citations."""
    change = probe.rework
    if not change or probe.retry or not model or len(answer) > 512 or monotonic() >= deadline:
        return None
    ref = probe.evidence[0]
    if (ref.get("repo") != probe.project or ref.get("path") != change["path"]
            or ref.get("start_line") != change["line"]
            or f"{change['line']}: {change['anchor'].rstrip()}" not in code.splitlines()):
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
