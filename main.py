"""Class and JSON-lines adapters for the offline interviewer."""
import json
from pathlib import Path
import sys

from src.ingestion.resume import resume_projects
from src.ingestion.job_description import requirements
from src.intelligence.claim_verification import prepare_project
from src.intelligence.code_analysis import TOPIC_PREFIXES
from src.interview.heuristics import collect_checks, within
from src.interview.session import Conversation
from src.assessment.report import make_report
from src.assessment.ranking import rank_reports


class Interviewer(Conversation):
    def report(self):
        return make_report(self.brief, self.turns, self.requirements, self.preparation_checks)

    @staticmethod
    def rank(job_description, reports):
        return rank_reports(job_description, reports)

    def start(self, resume, repos, job_description, build_results, mode):
        with collect_checks() as self.preparation_checks:
            return self._prepare(resume, repos, job_description, build_results, mode)

    def _prepare(self, resume, repos, job_description, build_results, mode):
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
        if not within("Individual contribution prompts", len(plan), 7,
                      "Interviewer.start reserves three slots for understanding, design and job fit"):
            plan = [dict(area="ownership", focus="Clarify contributions across " +
                         ", ".join(p["name"] for p in projects))]
        if projects:
            first = projects[0]
            focus = next((s["text"] for s in first["statements"] if s["text"].startswith("Probe ")),
                         "Discuss an implementation decision relevant to this role.")
            for p in projects:
                if not within("Plan entries before design and job fit", len(plan) + 1, 8,
                              "Interviewer.start reserves the last two plan slots"):
                    break
                target = next((s["text"] for s in p["statements"] if s["text"].startswith(
                    ("Build failed", "The README lists"))), None)
                if not target:
                    target = next((s["text"] for s in p["statements"]
                                   if s["text"].startswith(TOPIC_PREFIXES)), p["overview"])
                plan.append(dict(area="understanding", focus=f"{p['name']} — explain and test this finding. {target}"))
            plan.extend([dict(area="design_reasoning", focus=f"What constraint would change the design of {first['name']}?"),
                         dict(area="job_fit", focus=focus)])
        summary = "Review each project and clarify personal contributions."
        if projects:
            conflicts = [text for p in projects for text in p.pop("conflicts", [])]
            summary = " ".join([*conflicts, f"Start with {first['name']}. {first['relevance'].rstrip('.')}."])
            if any("possible source credit" in s["text"] for p in projects for s in p["statements"]):
                summary += " Clarify which parts were adapted from earlier work."
            if any("as unfinished" in s["text"] for p in projects for s in p["statements"]):
                summary += " Ask which commit contains the work listed as unfinished."
            alerts = [p["name"] for p in projects if p["build_status"] == "failure"]
            if alerts:
                summary += " Failed builds: " + ", ".join(alerts) + "."
        self.brief = {"summary": summary, "projects": projects, "plan": plan[:10]}
        self.begin(projects, repos)
        return self.brief


def serve():
    system = Interviewer()
    methods = {key: getattr(system, key) for key in
               ("start", "suggest", "asked", "record", "notes", "report", "rank")}
    for line in sys.stdin.buffer:
        if not line.strip():
            continue
        try:
            request = json.loads(line)
            result = methods[request["method"]](**request["params"])
            reply = {"result": result}
        except Exception as exc:
            reply = {"error": {"message": f"{type(exc).__name__}: {exc}"}}
        print(json.dumps(reply, allow_nan=False), flush=True)


if __name__ == "__main__":
    serve()
    if sys.platform == "linux":
        import resource
        print("Peak RSS KiB", resource.getrusage(resource.RUSAGE_SELF).ru_maxrss, file=sys.stderr)
