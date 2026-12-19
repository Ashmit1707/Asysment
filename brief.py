"""Harness entry point for preparation in both interview modes."""
from pathlib import Path
import re

from interviewer import linked, requirements, resume_projects, scan
from conversation import Conversation
from assessment import make_report, rank_reports
from preparation import LANGUAGES, test_count_checks


# These are deliberately narrower than a resume bullet. Only describe what the
# cited code contains. No claims about who wrote it or what happened in production.
CHECKABLE = {
    "Multi-column SQL index": "The schema defines a multi-column index.",
    "Foreign key declaration": "The schema includes a foreign key reference.",
    "SQL orders rows by two descending keys": "The query uses a second descending sort key.",
    "Offset and limit pagination": "The handler slices results by offset and limit.",
    "Refund method": "The code declares a refund method.",
    "A 1/60 constant": "The implementation defines a 1/60 constant.",
    "Append-mode file access": "The implementation opens a file for appending.",
    "Deleted hash slot marker": "The table marks deleted slots explicitly.",
    "Linked list iterator": "The implementation uses a linked list iterator.",
    "Weekly recurrence rule": "The source includes a weekly calendar recurrence rule.",
    "Skipped record counter": "The parser increments a skipped-record counter.",
    "Docker build definition": "A Docker build definition is present.",
    "Integer remainder calculation": "The code calculates an integer remainder.",
    "Reordering operation": "The source calls a renumbering or rebalancing operation.",
}


def prepare_project(repo, build, bullets, needs):
    name = repo["name"]
    facts, pending, contributors, provenance = scan(repo)
    statements, claims = [], []
    build_ref = {"type": "build", "repo": name}
    signals = []
    for key in ("build_log_path", "run_output_path"):
        if build.get(key):
            for line in Path(build[key]).read_text(errors="replace").splitlines():
                if re.search(r"^Ran \d+ tests?|^# tests \d+|^\d+ passed,|fatal error:", line):
                    signals.append(dict(build_ref, quote=line))
    if build["status"] == "failure":
        error = next((s for s in signals if "fatal error:" in s["quote"]), None)
        message = "Build failed. " + (error["quote"] if error else "Ask how to reproduce the failure.")
        statements.append({"text": message, "evidence": [error or build_ref]})
    if build.get("run_exit_code") not in (None, 0):
        statements.append({"text": "The supplied run exited unsuccessfully.", "evidence": [build_ref]})
    if provenance:
        statements.append({"text": "A README edit removed a possible source credit. Ask what was adapted.",
                           "evidence": [provenance]})
    if len(contributors) > 1:
        statements.append({"text": "Commits use different author addresses. Clarify the division of work.",
                           "evidence": contributors})

    checked = set()
    for bullet in bullets:
        quote = {"type": "resume", "quote": bullet}
        matches = linked(bullet, facts)
        refs = list(matches.values())
        for key, ref in pending.items():
            if re.search(rf"\b{key}\b", bullet, re.I):
                refs.append(ref)
                statements.append({"text": f"The README lists {key.upper()} as unfinished. Check the revision.",
                                   "evidence": [quote, ref]})
        # Keep personal credit, deployment, and benchmark claims open even when
        # the implementation contains a related construct.
        unresolved = {"claim": bullet, "status": "unverifiable", "evidence": [quote, *refs]}
        claims.append(unresolved)
        for check in test_count_checks([quote], signals):
            if check["matches"] is not None:
                status = "verified" if check["matches"] else "contradicted"
                if re.fullmatch(r"\d+ tests\.?", bullet, re.I):
                    unresolved.update(status=status, evidence=check["evidence"])
                else:
                    claims.append({"claim": f"The supplied test run reports {check['claimed_count']} tests.",
                                   "status": status, "evidence": check["evidence"]})
        for label, ref in matches.items():
            if label in CHECKABLE and label not in checked:
                claims.append({"claim": CHECKABLE[label], "status": "verified",
                               "evidence": [quote, ref]})
                checked.add(label)

    languages = [key for key in facts if key in LANGUAGES.values()]
    features = [key for key in facts if key not in languages and key != "Test source"]
    for label, (_, ref) in facts.items():
        statements.append({"text": f"{label} in {ref['path']} at line {ref['start_line']}.",
                           "evidence": [ref]})
    hits = []
    for need in needs:
        label = need["quote"].split(":")[0].rstrip(".")
        related = linked(label, facts)
        if related:
            hits.append((label, need["optional"]))
            statements.append({"text": f"Probe {label} using {', '.join(related)}.",
                               "evidence": [{"type": "job_description", "quote": need["quote"]},
                                            *related.values()]})
    overview = ", ".join(languages) or "Source language unresolved"
    if features:
        overview += " — " + ", ".join(features)
    relevance = ("Interview topics include " + ", ".join(label for label, _ in hits)
                 if hits else "No direct requirement match found. Ask about transferable skills.")
    project = dict(name=name, repo=name, build_status=build["status"], claims=claims,
                   overview=overview, relevance=relevance, statements=statements)
    project["requirement_matches"] = {"required": sum(not optional for _, optional in hits),
                                      "preferred": sum(optional for _, optional in hits)}
    return project


class Interviewer(Conversation):
    def report(self):
        return make_report(self.brief, self.turns, self.requirements)

    @staticmethod
    def rank(job_description, reports):
        return rank_reports(job_description, reports)

    def start(self, resume, repos, job_description, build_results, mode):
        self.mode = mode
        self.requirements = requirements(Path(job_description["path"]).read_text())
        grouped = resume_projects(Path(resume["text_path"]).read_text(), repos)
        builds = {b["repo"]: b for b in build_results}
        projects = [prepare_project(r, builds[r["name"]], grouped.pop(r["name"]), self.requirements)
                    for r in repos]
        # Required topics first, preferred topics second. Preserve input order on ties.
        projects.sort(key=lambda p: (-p["requirement_matches"]["required"],
                                     -p["requirement_matches"]["preferred"]))
        for title, bullets in grouped.items():
            projects.append(dict(name=title, repo=None, build_status="unknown",
                                 overview="No matching repository supplied.",
                                 relevance="Request a project link before assessing relevance.",
                                 statements=[], claims=[dict(claim=b, status="unverifiable",
                                 evidence=[{"type": "resume", "quote": b}]) for b in bullets]))
        plan = []
        for p in projects:
            focus = next((s["text"] for s in p["statements"]
                          if "Clarify" in s["text"] or "adapted" in s["text"]), "Which change was yours?")
            plan.append(dict(area="ownership", focus=f"{p['name']} — {focus}"))
        if len(plan) > 7:
            plan = [dict(area="ownership", focus="Clarify contributions across " +
                         ", ".join(p["name"] for p in projects))]
        if projects:
            first = projects[0]
            focus = next((s["text"] for s in first["statements"] if s["text"].startswith("Probe ")),
                         "Discuss an implementation decision relevant to this role.")
            for p in projects:
                if len(plan) >= 8:
                    break
                target = next((s["text"] for s in p["statements"] if s["text"].startswith(
                    ("Build failed", "The README lists"))), None)
                if not target:
                    target = next((s["text"] for s in p["statements"]
                                   if s["text"].split(" in ")[0] in CHECKABLE), p["overview"])
                plan.append(dict(area="understanding", focus=f"{p['name']} — explain and test this finding. {target}"))
            plan.extend([dict(area="design_reasoning", focus=f"What constraint would change the design of {first['name']}?"),
                         dict(area="job_fit", focus=focus)])
        summary = "Review each project and clarify personal contributions."
        if projects:
            summary = f"Start with {first['name']}. {first['relevance'].rstrip('.')}."
            if any("possible source credit" in s["text"] for p in projects for s in p["statements"]):
                summary += " Clarify which parts were adapted from earlier work."
            if any("as unfinished" in s["text"] for p in projects for s in p["statements"]):
                summary += " Reconcile unfinished features with the claimed revision."
            alerts = [p["name"] for p in projects if p["build_status"] == "failure"]
            if alerts:
                summary += " Failed builds: " + ", ".join(alerts) + "."
        self.brief = {"summary": summary, "projects": projects, "plan": plan[:10]}
        self.begin(projects, repos)
        return self.brief
