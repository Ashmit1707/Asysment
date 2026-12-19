import re

from src.intelligence.code_analysis import symbols


def linked(text, facts):
    text = text.casefold()
    return {label: ref for label, (terms, ref) in facts.items()
            if any(re.search(r"(?<!\w)" + re.escape(t) + r"(?:s|es)?(?!\w)", text)
                   for t in terms.split("|"))}



def select_operations(leads, bullets, needs):
    """Prioritize names shared with claims and requirements, then stable source order."""
    context = symbols(" ".join(bullets + [n["quote"] for n in needs]))
    def priority(item):
        kind, value, ref = item
        overlap = symbols(value + " " + ref["path"]) & context
        return (kind == "branch", len(overlap))
    chosen = {}
    for kind, value, ref in sorted(leads, key=priority, reverse=True):
        chosen.setdefault(kind, (value, ref))
    return chosen
