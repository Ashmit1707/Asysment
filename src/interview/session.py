from copy import deepcopy
from dataclasses import replace
from pathlib import Path
import re

from src.ingestion.repository import commit_index
from src.interview.questions import Probe, make_probes, override, boundary
from src.interview.evaluation import evaluate, disclaims_project
from src.interview.semantic import interpret
from src.interview.context import review_answer, source_window
from src.interview.ownership import check_change
from src.inference.local import configured

LIMIT = 10


class Conversation:
    def begin(self, projects, repos):
        self.model = configured()
        self.history = commit_index(repos)
        self.roots = {r["name"]: Path(r["path"]) for r in repos}
        self.probes = make_probes(projects)
        for project in projects:
            project.pop("operation_choices", None)
        self.remaining = self.probes.copy()
        self.turns = []
        self.pending = None

    def suggest(self):
        if len(self.turns) >= LIMIT or not self.remaining:
            return {"question": None, "reason": "Question limit reached." if len(self.turns) >= LIMIT
                    else "The planned questions and available follow-ups are complete."}
        return self.remaining[0].public()

    def asked(self, question):
        if self.pending or len(self.turns) >= LIMIT:
            raise ValueError("No turn available")
        proposed = self.remaining[0] if self.remaining else None
        if proposed and proposed.question == question:
            self.pending = self.remaining.pop(0)
        elif self.probes:
            self.pending = override(question, self.probes, proposed)
            self.remaining = [p for p in self.remaining if not (
                p.project == self.pending.project and p.topic == self.pending.topic and
                (p.topic or p.area == self.pending.area))]
        else:
            self.pending = Probe("Project", "understanding", question, "Interviewer question.", ())
        return {}

    def record(self, candidate_answer):
        probe = self.pending
        if not probe:
            raise ValueError("Call asked before record")
        self.pending = None
        turn = len(self.turns) + 1
        status, assessment = evaluate(probe, candidate_answer)
        if status == "unclear":
            semantic = interpret(probe, candidate_answer, self.model)
            if semantic:
                status, assessment = semantic
        linked_change = None
        refs = [r for r in probe.evidence if r["type"] != "answer"]
        review = None
        demonstrated = False
        if probe.area != "ownership":
            window, code = source_window(self.roots, probe)
            support = [window] if window else []
            if candidate_answer.strip():
                support.append(dict(type="answer", turn=turn, quote=candidate_answer))
            review, demonstrated = review_answer(probe, candidate_answer, support, code, self.model, status)
            if demonstrated:
                status, assessment = "verified", "The explanation matches the behavior in the cited code."
                if window not in refs:
                    refs.append(window)
            elif review["grade"] == "incorrect" and status != "contradicted":
                status, assessment = "unclear", "The described effect does not match the cited operation."
            elif status == "unclear" and review["grade"] == "partial":
                assessment = "The answer appears relevant. " + review["missing"]
        elif probe.project in self.roots and "independent technical" not in assessment:
            match = check_change(self.roots[probe.project], probe.project,
                                 self.history.get(probe.project, {}), refs, candidate_answer)
            if match:
                status, assessment, linked_change = match
        if candidate_answer.strip():
            refs.append({"type": "answer", "turn": turn, "quote": candidate_answer})
        previous = next((t for t in reversed(self.turns) if probe.topic and not probe.example and
                         t["probe"].project == probe.project and t["probe"].topic == probe.topic and
                         t["status"] in ("verified", "contradicted")), None)
        if previous and status in ("verified", "contradicted") and status != previous["status"]:
            refs.extend(r for r in previous["evidence"] if r["type"] == "answer" and r["turn"] == previous["turn"])
            assessment += f" This changes the explanation given on turn {previous['turn']}."
        self.turns.append(dict(turn=turn, probe=probe, answer=candidate_answer,
                               status=status, assessment=assessment, evidence=refs, linked_change=linked_change,
                               review=review, demonstrated=demonstrated))
        if not probe.retry and turn < LIMIT:
            reserved = {(p.project, p.area) for p in self.remaining if not p.retry}
            if status == "verified" and boundary(probe.topic) and LIMIT - turn > len(reserved):
                self.remaining.insert(0, replace(probe, retry=True, example=True,
                    question=f"{probe.project}: {boundary(probe.topic)[0]}",
                    reason="Check whether the explanation transfers to a concrete input.", evidence=tuple(refs)))
            elif (status != "verified" or (review and review["grade"] == "partial")) and LIMIT - turn > len(reserved):
                clarify = {"ownership": "Which file and function did you change? Give a commit or a test input and expected result.",
                           "design_reasoning": "Which measurement would make you choose a different design?",
                           "job_fit": "What exact input and expected result would you put in the regression test?",
                           "understanding": "Which function and input demonstrate that behavior?"}
                prompt = {
                    "call": "What input would you give this call, and what observable result would you expect?",
                    "branch": "What comparison operator and threshold appear in the guard?",
                    "flag": "Which flag is checked, and must it be true or false?",
                    "filter": "Which items are kept, and which are excluded from the new list?",
                    "rate": "What percentage is applied to which input, and is there a cap or floor?",
                }.get(probe.topic.partition(" ")[0], clarify[probe.area])
                if probe.area == "design_reasoning":
                    term = re.search(r"\b(sort(?:ing)?|scanning|memory|disk|database|network|cpu)\b",
                                     candidate_answer.casefold())
                    if term:
                        prompt = (f"How would you measure the cost of {term[0]} separately from the rest "
                                  "of the work, and what result would make you change the design?")
                if probe.topic.startswith("call ") and review["grade"] == "partial":
                    name = probe.topic.split()[1]
                    prompt = f"Give one input to {name} and walk me through its effect on that input."
                if probe.topic.startswith("flag not ") and "empty" in candidate_answer.casefold():
                    flag = probe.topic.split()[2]
                    prompt = f"Which value must be empty for the branch to run, and what happens when {flag} is empty?"
                if probe.area == "ownership" and disclaims_project(candidate_answer):
                    prompt = "Do you mean you made no contribution to this project, or only that someone else owned this part?"
                self.remaining.insert(0, replace(probe, retry=True,
                    question=f"{probe.project}: {prompt}",
                    reason="Resolve an open detail from the last answer.", evidence=tuple(refs)))
        reply = {"assessment": assessment, "evidence": deepcopy(refs),
                 "follow_up": self.suggest()["question"]}
        if review:
            reply["review"] = deepcopy(review)
        return reply

    def notes(self):
        result = {"verified": [], "contradicted": [], "unclear": []}
        for t in self.turns:
            result[t["status"]].append({"text": f"Turn {t['turn']} · {t['probe'].project}. {t['assessment']}",
                                        "evidence": deepcopy(t["evidence"])})
        return result
