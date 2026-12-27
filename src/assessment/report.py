from copy import deepcopy
import re
from pathlib import Path

from src.interview.evaluation import disclaims_project
from src.interview.session import LIMIT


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


def comparison_values(answer):
    return re.findall(r"\b\d+(?:\.\d+)?\s*(?:%|ms\b|seconds?\b|[kmg]b\b|requests?\b)", answer)


def mechanism_key(probe):
    code = next((ref for ref in probe.evidence if ref["type"] == "code"), {})
    return probe.topic, code.get("path"), code.get("start_line")


def project_result(project, turns):
    ownership = [t for t in turns if t["probe"].area == "ownership" and grounded(t["evidence"])]
    # A single ambiguous denial, missing commit or failed question cannot disprove credit.
    denials = [t for t in ownership if disclaims_project(t["answer"])]
    gaps = list(dict.fromkeys(g for t in ownership for g in t.get("gaps", [])))
    changes = [t for t in ownership if t["status"] == "verified" and not t.get("gaps")]
    mechanisms = {}
    shown = set()
    for turn in turns:
        probe = turn["probe"]
        key = mechanism_key(probe)
        if turn.get("shown_line"):
            shown.add(key[1:])
        if probe.area != "understanding" or not probe.topic or not grounded(turn["evidence"]):
            continue
        if turn["status"] == "contradicted":
            mechanisms.pop(key, None)
        elif turn["status"] == "verified" and not probe.example:
            mechanisms[key] = turn

    skills = {}
    demonstrated = []
    independent = []
    for topic, turn in mechanisms.items():
        refs = turn["evidence"]
        example = next((t for t in turns if t["probe"].area == "understanding" and t["probe"].example
                        and mechanism_key(t["probe"]) == topic
                        and t["status"] == "verified" and t["turn"] > max(
                            e["turn"] for e in refs if e["type"] == "answer")), None)
        result = score(2 if example or turn.get("demonstrated") else 1,
                       unique(refs, example["evidence"] if example else []))
        demonstrated.append(result)
        # Reading a displayed line, even with a yes/no boundary check, cannot corroborate authorship.
        # A verified revision effect uses the unseen parent. A trace of a shown guard
        # is computable from the question, even when every prediction is correct.
        probe = turn["probe"]
        if topic[1:] not in shown or (probe.effect and not probe.edit):
            independent.append(result)
    skills["understanding"] = strongest(demonstrated)
    plans = [score(2, t["evidence"]) for t in turns if t["probe"].area == "design_reasoning"
             and t.get("measured") and grounded(t["evidence"])]
    skills["design_reasoning"] = strongest(plans)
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
        linked = [s for s in independent if s["level"] == 2 and any(
            ref in change["evidence"] for ref in s["evidence"] if ref["type"] == "code")]
        if linked and change["linked_change"] == "revision" and not gaps:
            evidence = unique(change["evidence"], linked[0]["evidence"])
            verdict, reason = "Author", "A claimed change matches a revision, file and independently explained mechanism."
            skills["ownership"] = score(2, evidence)
        else:
            reason = "The location matches history. Personal contribution still needs corroboration."
    elif denials:
        reason = "The scope of the disclaimed work remains unresolved."
    # A reader can explain a trade-off. Only the independent checks above can corroborate ownership.
    for turn in turns:
        review = turn.get("review")
        if (turn["probe"].area == "design_reasoning" and turn["probe"].rework
                and turn["status"] == "verified" and review and review["model"] == "design_extracted"
                and grounded(review["evidence"])):
            skills["design_reasoning"] = strongest([skills["design_reasoning"], score(3, review["evidence"])])
    if gaps:
        reason += " Not located in the supplied checkout: " + ", ".join(gaps) + "."
        evidence = unique(evidence, *(t["evidence"] for t in ownership if t.get("gaps")))
    if not evidence:
        evidence = unique(*(t["evidence"] for t in turns if t["probe"].area == "ownership"))
    if not any(r["type"] in ("code", "commit") for r in evidence):
        reason += " No code or history reference for ownership."
    if not any(r["type"] == "answer" for r in evidence):
        reason += " No ownership answer available."
    return (dict(name=project["name"], repo=project["repo"], verdict=verdict,
                 evidence=evidence, reason=reason), skills, demonstrated)


def ranking_inputs(skills, fit, needs):
    """Use the same grounded values in the report and the cross-candidate sort."""
    def level(item):
        return (item["level"] or 0) if grounded(item["evidence"]) else 0

    levels = {key: level(item) for key, item in fit.items()}
    required = sum(levels.get(clean(n["quote"]), 0) for n in needs if not n["optional"])
    preferred = sum(levels.get(clean(n["quote"]), 0) for n in needs if n["optional"])
    ownership = level(skills["ownership"])
    understanding = level(skills["understanding"])
    design = level(skills["design_reasoning"])
    total = 2 * required + preferred + ownership + understanding + design
    return total, required, preferred, ownership, understanding, design


def make_report(brief, turns, needs, preparation_checks=()):
    projects, by_area, signals, heuristics = [], {}, [], []
    heuristics.extend(preparation_checks)
    heuristics.append(dict(name="Interview length", raw_value=len(turns), threshold=f"Up to {LIMIT} turns",
                           verdict="Limit reached." if len(turns) >= LIMIT else "Below limit.",
                           source="Organizer interview limit, including interviewer overrides."))
    for t in turns:
        for check in t.get("heuristics", []):
            heuristics.append(dict(check, name=f"{check['name']} on turn {t['turn']}"))
    for position, p in enumerate(brief["projects"], 1):
        local = [t for t in turns if t["probe"].project == " ".join(p["name"].split())]
        verdict, skills, demonstrated = project_result(p, local)
        projects.append(verdict)
        for t in local:
            if t["probe"].area == "design_reasoning":
                values = comparison_values(clean(t["answer"]))
                if values:
                    heuristics.append(dict(name=f"Design comparison on turn {t['turn']}",
                        raw_value=", ".join(values), threshold="Two values in one unit or a percentage change.",
                        verdict="No level 4 credit from this answer.",
                        source="The candidate's figures are self-reported."))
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
                verdict=f"Scheduled at position {position}. All projects retained.",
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
    indexed = {clean(f["requirement"]): f for f in fit}
    total, required, preferred, ownership, understanding, design = ranking_inputs(skills, indexed, needs)
    heuristics.insert(0, dict(name="Ranking evidence total",
        raw_value=f"Required {required}, preferred {preferred}, ownership {ownership}, "
                  f"understanding {understanding}, design {design}",
        threshold="Required levels count twice, other levels once. Ungrounded or missing levels count zero.",
        verdict=f"Total {total}. Higher totals rank first within the same non-author penalty group. "
                "Ties use authorship, required fit, understanding, design, then candidate ID.",
        source="assessment.ranking.rank_reports prioritizes required job skills over preferred skills."))
    verdicts = {p["verdict"] for p in projects}
    verdict = next(iter(verdicts)) if len(verdicts) == 1 else "Inconclusive"
    evidence = unique(*(p["evidence"] for p in projects))
    missing = [a.replace("_", " ") for a, s in skills.items() if s["level"] is None]
    attempted = {t["probe"].area.replace("_", " ") for t in turns}
    summary = [f"Overall ownership: {verdict}."]
    if not any(ref["type"] in ("code", "commit") for ref in evidence):
        summary.append("No code or history reference for overall ownership.")
    if not any(ref["type"] == "answer" for ref in evidence):
        summary.append("No ownership answer available.")
    for t in turns:
        if (t["probe"].area.replace("_", " ") in missing
                or t["probe"].mutation or t.get("related_turn")):
            evidence = unique(evidence, t["evidence"])
        if t["probe"].mutation:
            summary.append(f"Turn {t['turn']} ({t['probe'].project}) regression case: {t['review']['grade']}.")
        if t.get("related_turn"):
            action = "corrects" if t["status"] == "verified" and t["probe"].topic else "conflicts with"
            summary.append(f"Turn {t['turn']} {action} turn {t['related_turn']}.")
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
