import re


def requirements(text):
    """Retain original JD quotes for evidence, including wrapped bullets."""
    lines = text.splitlines()
    section = r"^#+\s+(?:requirements|qualifications|skills)\b"
    has_section = any(re.match(section, l, re.I) for l in lines)
    active = not has_section
    optional = False
    items = []
    continuing = False
    for raw in lines:
        line = raw.strip()
        if line.startswith("#"):
            active = not has_section or bool(re.match(section, line, re.I))
            continuing = False
        elif re.match(r"(nice to have|preferred|must have|required)\b", line, re.I):
            active, optional, continuing = True, line.lower().startswith(("nice", "preferred")), False
        elif active and line.startswith(("- ", "* ", "• ")):
            items.append({"quote": line[2:], "optional": optional})
            continuing = True
        elif continuing and line:
            items[-1]["quote"] += " " + line
        else:
            continuing = False
    if not items:
        return [{"quote": l.strip(), "optional": False} for l in lines
                if l.strip() and not l.strip().startswith("#")]
    return items
