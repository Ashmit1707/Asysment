from pathlib import Path

from src.ingestion.job_description import requirements
from src.assessment.report import clean, grounded


def rank_reports(job_description, reports):
    needs = requirements(Path(job_description["path"]).read_text())
    ordered = []
    for entry in reports:
        report = entry["report"]
        verdict = report["verdict"]
        if verdict != "Inconclusive" and not grounded(report["evidence"]):
            verdict = "Inconclusive"

        def level(item):
            return (item["level"] or 0) if grounded(item["evidence"]) else 0

        fit = {clean(f["requirement"]): f for f in report["job_fit"]}
        levels = {name: level(item) for name, item in fit.items()}
        required = sum(levels.get(clean(n["quote"]), 0) for n in needs if not n["optional"])
        preferred = sum(levels.get(clean(n["quote"]), 0) for n in needs if n["optional"])
        skills = report["skills"]
        ownership = level(skills["ownership"])
        understanding = level(skills["understanding"])
        design = level(skills["design_reasoning"])
        # A required skill counts twice. Confirmed authorship breaks equal totals.
        total = 2 * required + preferred + ownership + understanding + design
        key = (verdict == "Not Author", -total, verdict != "Author", -required, -understanding, -design)
        reason = {"Author": "Ownership corroborated", "Not Author": "Reported non-authorship",
                  "Inconclusive": "Ownership unresolved, no authorship tie-break credit"}[verdict]
        reason += (f". Evidence total {total} from required levels {required} (double weight), "
                   f"preferred {preferred}, ownership {ownership}, understanding {understanding}, "
                   f"design {design}. Missing evidence contributes zero.")
        strongest_need = max(needs, key=lambda n: levels.get(clean(n["quote"]), 0), default=None)
        if strongest_need and levels.get(clean(strongest_need["quote"]), 0):
            topic = " ".join(strongest_need["quote"].partition(":")[0].split()).rstrip(".")
            reason += f" {topic} reached level {levels[clean(strongest_need['quote'])]}."
        # Cite only the report entries that contributed to this position.
        credited = [skills[name] for name in ("ownership", "understanding", "design_reasoning")]
        credited.extend(fit[clean(n["quote"])] for n in needs if levels.get(clean(n["quote"])))
        evidence = [ref for item in credited if level(item) for ref in item["evidence"]]
        if verdict != "Inconclusive":
            evidence.extend(report["evidence"])
        turns = sorted({ref["turn"] for ref in evidence if ref["type"] == "answer"})
        if turns:
            reason += " Report evidence from " + ", ".join(f"turn {turn}" for turn in turns) + "."
        else:
            reason += " The report has no grounded scores."
        ordered.append((key, entry["candidate"], reason))
    ordered.sort()
    ranking = []
    for i, (key, candidate, reason) in enumerate(ordered):
        if (i and ordered[i-1][0] == key) or (i+1 < len(ordered) and ordered[i+1][0] == key):
            reason += " Equal evidence, ordered by candidate ID."
        ranking.append(dict(candidate=candidate, reason=reason))
    return {"ranking": ranking}
