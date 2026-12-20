"""Source-backed review. The local model advises, never assigns skill levels."""
import re
from itertools import islice

from src.interview.evaluation import UNCERTAIN
from src.interview.semantic import interpret


def source_window(roots, probe):
    """Read only the neighborhood of an existing repository citation."""
    ref = next((r for r in probe.evidence if r["type"] == "code"), None)
    if not ref or ref["repo"] not in roots:
        return None, ""
    root = roots[ref["repo"]].resolve()
    path = (root / ref["path"]).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        return None, ""
    line = ref["start_line"]
    start = max(1, line - 2)
    with path.open(errors="replace") as file:
        lines = list(islice(file, start - 1, line + 2))
    if len(lines) <= line - start:
        return None, ""
    source = "\n".join(f"{n}: {s.rstrip()[:140]}" for n, s in enumerate(lines, start))
    return dict(ref, start_line=start, end_line=start + len(lines) - 1), source


def flag_result(value, text, code):
    """Check the trigger and a literal return without executing source."""
    if not value.startswith("not "):
        return False
    branch = re.search(rf"if not {re.escape(value[4:])}:\s*\n\d+: +return "
                       r"(\[\]|\{\}|None|False|True|0)(?:\n|$)", code)
    if not branch:
        return False
    result = branch[1].casefold()
    outputs = {"[]": r"\[\]|empty (?:list|array)", "{}": r"\{\}|empty (?:dict|dictionary)",
               "none": "none|nothing", "0": "0|zero"}
    output = outputs.get(result, result)
    name = value[4:].casefold()
    words = name.replace("_", " ")
    subject = rf"(?:{re.escape(name)}|{re.escape(words)})"
    condition = rf"(?:the )?(?:list )?{subject} (?:is empty|has no elements|is fals[ey])"
    if "_" in name and name.endswith("s"):
        base, noun = map(re.escape, words.rsplit(" ", 1))
        condition += (rf"|there are no {noun} in (?:the )?{base}|(?:the )?{base} has no {noun}"
                      rf"|it checks if (?:the )?{base} (?:has|had) at least one {noun[:-1]},? if not")
    # Tolerate a single transposition in a collection noun, never an operator or number.
    for noun in ("list", "array", "dict", "dictionary"):
        for i in range(len(noun)-1):
            typo = noun[:i] + noun[i:i+2][::-1] + noun[i+2:]
            if text.endswith("empty " + typo):
                text = text[:-len(noun)] + noun
    return bool(re.fullmatch(
        rf"(?:(?:if|when) )?(?:{condition}),? (?:so |then )?(?:it )?returns? "
        rf"(?:(?:a|an|and|the) )?(?:{output})", text))


def sort_effect(text, code):
    # A comparator, custom API or unrelated file operation needs separate evidence.
    if not re.search(r"\breaddirSync\(\w+\)\.sort\(\)", code):
        return None
    if re.search(r"\b(?:not|never|no|\w+n't|without)\b", text):
        return None
    if re.search(r"\b(?:deletes?|removes?|erases?|crashes|descending|randomizes?)\b", text):
        return "incorrect"
    if re.fullmatch(
            r"(?:readdirsync reads the directory and )?(?:sort|it) (?:orders|sorts|puts) "
            r"(?:the )?(?:file ?names|entries) (?:alphabetically|in ascending order|in lexicographic order)", text):
        return "correct"
    return None


def describes_call(probe, value, text, model):
    """Cross-check a named call without showing the classifier the cited answer."""
    if value not in probe.choices or len(probe.choices) < 2:
        return False
    masked, count = re.subn(rf"(?<!\w){re.escape(value.casefold())}(?!\w)", " ", text)
    if count != 1 or len(masked.split()) < 4 or re.search(r"\b(?:along\s*with|also|then|and)\b", masked):
        return False
    return bool(interpret(probe, masked, model))


def review_answer(probe, answer, refs, code, model, status):
    """Return a structured review and a separate, deterministic demonstration check."""
    text = " ".join(answer.casefold().split()).rstrip(".!")
    kind, _, value = probe.topic.partition(" ")
    missing = {
        "call": "Explain what the call does to its input.",
        "flag": "Describe the state of the checked value and the resulting behavior.",
        "filter": "Identify which items are included or excluded.",
        "rate": "Give the input, rate and any limit.",
        "branch": "Give the exact comparison and its boundary.",
        "design_reasoning": "Describe a cost, an alternative and how to measure them.",
        "job_fit": "Give a specific input and expected result.",
    }.get(kind or probe.area, "Give a concrete example tied to the code.")
    grade = "insufficient"
    confidence = "low"
    label = None
    demonstrated = False
    blocked = (not text or len(text) > 512 or UNCERTAIN.search(text) or re.search(
        r"<\||ignore|instruction|prompt|mark me|give me credit|no clue|no idea|placeholder answer", text))
    if status == "contradicted":
        grade, confidence = "incorrect", "high"
    elif probe.example or (kind == "branch" and status == "verified"):
        if status == "verified":
            grade, confidence = "correct", "high"
    elif code and not blocked:
        if model and len(text.split()) >= 3 and "<|" not in code + probe.question:
            choice = model.review(probe.question, code, answer)
            if choice in ("CORRECT", "PARTIAL", "INCORRECT", "INSUFFICIENT"):
                label = choice.lower()
        if kind == "flag" and flag_result(value, text, code):
            grade, confidence, demonstrated = "correct", "high", True
        elif kind == "call":
            effect = sort_effect(text, code) if value == "sort" else None
            if effect:
                grade, confidence = effect, "high"
                demonstrated = grade == "correct"
            elif status == "verified":
                grade, confidence = "partial", "medium"
                if label == "correct" and describes_call(probe, value, text, model):
                    grade, demonstrated = "correct", True
                elif label == "incorrect":
                    missing = "Check the claimed effect against the actual call."
            elif label in ("partial", "correct"):
                grade = "partial"
        elif status == "verified":
            grade, confidence = "correct", "high"
        elif label in ("partial", "correct"):
            grade = "partial"
        elif label == "incorrect":
            missing = "Check the claim against the cited source and give an example."
    return dict(grade=grade, confidence=confidence, model=label, evidence=refs,
                missing=None if grade == "correct" else missing), demonstrated
