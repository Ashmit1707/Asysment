"""Summarize only demonstrated behavior. Ranking consumes final reports alone."""
from copy import deepcopy
from pathlib import Path
import re

from interviewer import requirements
from conversation import disclaims_project


def unique(*lists):
    result = []
    for refs in lists:
        for ref in refs:
            if ref not in result:
                result.append(ref)
    return result


def grounded(refs):
    types = {ref["type"] for ref in refs}
    return "answer" in types and bool(types & {"code", "build", "commit"})


def score(level=None, evidence=()):
    return {"level": level, "evidence": list(evidence)}


def strongest(items):
    return max(items, key=lambda item: item["level"] or 0, default=score())


def clean(text):
    return " ".join(text.lower().split())


def design_level(turn, mechanisms):
    """Require an explained cost and benefit tied to the actual source location."""
    answer = clean(turn["answer"])
    if not mechanisms or not grounded(turn["evidence"]) or "independent technical" in turn["assessment"]:
        return None
    # These pairs apply only when the underlying mechanism was established earlier.
    tradeoffs = {
        "SQL orders rows by two descending keys": (r"tie|same time|timestamp", r"order|stable|determin|ambig|id"),
        "Append-mode file access": (r"rewrite|append|old records", r"disk|growth|grow|space|scan|compact"),
        "Deleted hash slot marker": (r"probe|chain|lookup", r"longer|slow|load|rehash|compact"),
        "Linked list iterator": (r"constant|o\(1\)|scan", r"memory|pointer|overhead|allocation"),
        "Offset and limit pagination": (r"offset|page", r"skip|scan|slow|duplicate|miss"),
        "Reordering operation": (r"gap|renumber", r"write|precision|cost|slow"),
        "Explicit file synchronization": (r"durab|loss|crash|persist", r"latency|slow|throughput|cost"),
    }
    for topic, refs in mechanisms.items():
        if topic not in tradeoffs or not any(ref in turn["probe"].evidence for ref in refs if ref["type"] == "code"):
            continue
        if not all(re.search(pattern, answer) for pattern in tradeoffs[topic]):
            continue
        if not re.search(r"\b(because|but|so|instead|costs?|avoids?|prevents?|reduces?|since|means)\b", answer):
            continue
        adaptation = (re.search(r"\b(?:would|switch|replace|add|use|change|introduce)\b", answer)
                      and re.search(r"\b(?:if|when|under|at scale|tenfold|10x)\b", answer)
                      and re.search(r"\b(?:test|measure|compare|benchmark|assert|check|verify)\b", answer))
        return score(4 if adaptation else 3, unique(refs, turn["evidence"]))
    return None


def project_result(project, turns):
    ownership = [t for t in turns if t["probe"].area == "ownership" and grounded(t["evidence"])]
    # A single ambiguous denial, missing commit or failed question cannot disprove credit.
    denials = [t for t in ownership if disclaims_project(t["answer"])]
    changes = [t for t in ownership if t["status"] == "verified"
               and re.search(r"\bi (?:wrote|changed|added|fixed|implemented|built|modified)\b", clean(t["answer"]))]
    mechanisms = {}
    conflicts = set()
    for turn in turns:
        probe = turn["probe"]
        if not probe.topic or not grounded(turn["evidence"]):
            continue
        if turn["status"] == "contradicted":
            mechanisms.pop(probe.topic, None)
            conflicts.add(probe.topic)
        elif turn["status"] == "verified" and not probe.example:
            mechanisms[probe.topic] = turn["evidence"]
            conflicts.discard(probe.topic)

    skills = {}
    demonstrated = []
    for topic, refs in mechanisms.items():
        example = next((t for t in turns if t["probe"].example and t["probe"].topic == topic
                        and t["status"] == "verified" and t["turn"] > max(
                            e["turn"] for e in refs if e["type"] == "answer")), None)
        # A correct term establishes recognition. A worked result or a concrete
        # explanation is needed before crediting the mechanism.
        explanation = any(re.search(r"\b(?:because|so|then|using|by|therefore|which|when)\b", clean(e["quote"]))
                          for e in refs if e["type"] == "answer" and e["turn"] == max(
                              r["turn"] for r in refs if r["type"] == "answer"))
        demonstrated.append(score(2 if example or explanation else 1,
                                  unique(refs, example["evidence"] if example else [])))
    skills["understanding"] = strongest(demonstrated)
    design = [design_level(t, mechanisms) for t in turns if t["probe"].area == "design_reasoning"]
    skills["design_reasoning"] = strongest([s for s in design if s])
    verdict = "Inconclusive"
    reason = "No corroborated personal contribution."
    evidence = unique(*(t["evidence"] for t in ownership))
    skills["ownership"] = score()
    if denials and not changes and len(denials) == len(ownership) and any(
            t["probe"].retry and "no contribution" in t["probe"].question for t in denials) and any(
            not t["probe"].retry for t in denials):
        verdict, reason = "Not Author", "The candidate explicitly disclaimed the entire project and confirmed it."
    elif changes and not denials:
        change = changes[-1]
        skills["ownership"] = score(1, change["evidence"])
        linked = [s for s in demonstrated if s["level"] == 2 and any(
            ref in change["evidence"] for ref in s["evidence"] if ref["type"] == "code")]
        if linked and change["linked_change"] and not conflicts:
            evidence = unique(change["evidence"], linked[0]["evidence"])
            verdict, reason = "Author", "A claimed change matches a revision, file and independently explained mechanism."
            skills["ownership"] = score(2, evidence)
        else:
            reason = "The change matches history, but its implementation still needs corroboration."
    elif denials:
        reason = "The scope of the disclaimed work remains unresolved."
    return (dict(name=project["name"], repo=project["repo"], verdict=verdict,
                 evidence=evidence, reason=reason), skills, demonstrated)


def make_report(brief, turns, needs):
    projects, by_area, signals, heuristics = [], {}, [], []
    for p in brief["projects"]:
        local = [t for t in turns if t["probe"].project == " ".join(p["name"].split())]
        verdict, skills, demonstrated = project_result(p, local)
        projects.append(verdict)
        for area, item in skills.items():
            by_area.setdefault(area, []).append(item)
        for s in demonstrated + [skills["design_reasoning"]]:
            if s["level"]:
                signals.append((p, s))
        matches = p.get("requirement_matches")
        if matches:
            heuristics.append(dict(name=f"Interview order for {p['name']}",
                raw_value=f"{matches['required']} required, {matches['preferred']} preferred",
                threshold="No cutoff. Sort by required matches, then preferred matches.",
                verdict="Scheduling only. All projects retained.",
                source="Job description priority headings and the preparation requirement to cover every project."))
    skills = {area: strongest(by_area.get(area, []))
              for area in ("ownership", "understanding", "design_reasoning")}
    fit = []
    for need in needs:
        quote = {"type": "job_description", "quote": need["quote"]}
        supported = []
        label = clean(need["quote"].partition(":")[0])
        if label in ("design reasoning", "design trade-offs"):
            supported.append(skills["design_reasoning"])
        if label in ("git", "version control") and skills["ownership"]["level"]:
            supported.append(score(1, skills["ownership"]["evidence"]))
        if label in ("testing", "automated testing", "testing and measurement"):
            for t in turns:
                if t["probe"].area != "job_fit" or not grounded(t["evidence"]):
                    continue
                answer = clean(t["answer"])
                if ("independent technical" not in t["assessment"]
                        and re.search(r"\b(assert|expect\w*|should|returns?)\b", answer)
                        and re.search(r"\b(input|given|when|send|insert|pass|call)\b", answer)
                        and any(e["type"] == "code" and Path(e["path"]).stem.lower() in answer
                                for e in t["evidence"])):
                    supported.append(score(1, t["evidence"]))
        for p, item in signals:
            for st in p["statements"]:
                if quote not in st["evidence"]:
                    continue
                if any(e["type"] == "code" and e in st["evidence"] for e in item["evidence"]):
                    supported.append(score(item["level"], unique(item["evidence"], [quote])))
        best = strongest(supported)
        fit.append(dict(requirement=need["quote"], level=best["level"],
                        evidence=unique(best["evidence"], [quote]) if best["level"] else []))
    verdicts = {p["verdict"] for p in projects}
    verdict = next(iter(verdicts)) if len(verdicts) == 1 else "Inconclusive"
    evidence = unique(*(p["evidence"] for p in projects))
    missing = [a.replace("_", " ") for a, s in skills.items() if s["level"] is None]
    attempted = {t["probe"].area.replace("_", " ") for t in turns}
    summary = [f"Overall ownership: {verdict}."]
    for label, group in [("Unassessed", [a for a in missing if a not in attempted]),
                         ("Asked, insufficient evidence", [a for a in missing if a in attempted])]:
        if group:
            summary.append(label + ": " + ", ".join(group) + ".")
    if any(f["level"] is None for f in fit):
        summary.append("Unscored requirements lack evidence from both the answer and implementation.")
    if verdict == "Inconclusive" and len(verdicts) > 1:
        summary.append("Evidence differs across projects. Review each project verdict separately.")
    if not turns:
        summary.append("The interview ended before the first answer.")
    return deepcopy(dict(verdict=verdict, evidence=evidence, projects=projects, skills=skills,
                         summary=" ".join(summary), job_fit=fit, heuristics=heuristics))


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

        levels = {clean(f["requirement"]): level(f) for f in report["job_fit"]}
        required = sum(levels.get(clean(n["quote"]), 0) for n in needs if not n["optional"])
        preferred = sum(levels.get(clean(n["quote"]), 0) for n in needs if n["optional"])
        skills = report["skills"]
        key = ({"Author": 0, "Inconclusive": 1, "Not Author": 2}[verdict],
               -required, -level(skills["ownership"]), -preferred,
               -level(skills["understanding"]), -level(skills["design_reasoning"]))
        reason = {"Author": "Ownership corroborated", "Not Author": "Reported non-authorship",
                  "Inconclusive": "Ownership unresolved, ranked between confirmed and disclaimed ownership"}[verdict]
        reason += f". Required levels total {required}, preferred {preferred}, ownership {level(skills['ownership']) or 'unassessed'}."
        strongest_need = max(needs, key=lambda n: levels.get(clean(n["quote"]), 0), default=None)
        if strongest_need and levels.get(clean(strongest_need["quote"]), 0):
            topic = " ".join(strongest_need["quote"].partition(":")[0].split()).rstrip(".")
            reason += f" {topic} reached level {levels[clean(strongest_need['quote'])]}."
        ordered.append((key, entry["candidate"], reason))
    ordered.sort()
    ranking = []
    for i, (key, candidate, reason) in enumerate(ordered):
        if (i and ordered[i-1][0] == key) or (i+1 < len(ordered) and ordered[i+1][0] == key):
            reason += " Equal evidence, ordered by candidate ID."
        ranking.append(dict(candidate=candidate, reason=reason))
    return {"ranking": ranking}
