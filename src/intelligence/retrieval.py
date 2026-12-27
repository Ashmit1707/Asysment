import re
from pathlib import PurePosixPath

from src.interview.heuristics import disclose
from src.intelligence.code_analysis import LANGUAGES, symbols


def linked(text, facts):
    text = text.casefold()
    return {label: ref for label, (terms, ref) in facts.items()
            if any(re.search(r"(?<!\w)" + re.escape(t) + r"(?:s|es)?(?!\w)", text)
                   for t in terms.split("|"))}



def select_operations(leads, bullets, needs):
    """Prefer implementation code over generated output, examples and tooling."""
    context = symbols(" ".join(bullets + [n["quote"] for n in needs]))
    implementation = {LANGUAGES.get(PurePosixPath(ref["path"]).suffix) for _, _, ref in leads
                      if re.search(r"(^|/)(?:src|lib|internal)/", ref["path"])}

    def priority(item):
        kind, value, ref = item
        overlap = symbols(value + " " + ref["path"]) & context
        path = ref["path"].casefold()
        auxiliary = re.search(r"(^|/)(?:_?examples?|dist|docs?|bench(?:marks?)?|tools|"
                              r"devtools|vendor|third_party|extras|contrib)/|\.min\.", path)
        # CLI entry points and scripts in the main language can be production code.
        primary = not implementation or LANGUAGES.get(PurePosixPath(path).suffix) in implementation
        return (not auxiliary, primary, kind != "call", len(overlap))
    chosen = {}
    for kind, value, ref in sorted(leads, key=priority, reverse=True):
        if kind in chosen:
            continue
        chosen[kind] = value, ref
        disclose(f"{kind} topic overlap in {ref['path']}", priority((kind, value, ref))[-1],
                 "Maximize shared terms after source, language and operation priorities.",
                 f"Selected {value}.", "retrieval.select_operations resume and job description tie-break.")
    return chosen
