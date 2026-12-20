from copy import deepcopy
from dataclasses import replace
from pathlib import Path
import re
import subprocess

from src.ingestion.repository import commit_index
from src.interview.questions import Probe, make_probes, override, boundary
from src.interview.evaluation import evaluate, disclaims_project
from src.interview.semantic import interpret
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
        semantic = None
        if status == "unclear":
            semantic = interpret(probe, candidate_answer, self.model)
            if semantic:
                status, assessment = semantic
        linked_change = False
        refs = [r for r in probe.evidence if r["type"] != "answer"]
        if probe.area == "ownership" and "independent technical" not in assessment:
            changes = self.history.get(probe.project, {})
            for prefix in re.findall(r"\b[0-9a-fA-F]{7,40}\b", candidate_answer):
                matches = [sha for sha in changes if sha.startswith(prefix.lower())]
                if len(matches) != 1:
                    assessment = "The supplied revision cannot be resolved uniquely in this checkout. Ask for the branch or patch."
                    continue
                sha = matches[0]
                refs.append(dict(type="commit", repo=probe.project, commit=sha))
                paths = [r["path"] for r in refs if r["type"] == "code" and
                         r["path"] in changes[sha] and r["path"] in candidate_answer]
                if paths:
                    status = "verified"
                    assessment = f"The cited revision touches {paths[0]}. Personal authorship remains open."
                    # Touching the same file is weak evidence. Check whether the
                    # precise cited line survives from that commit before scoring.
                    root = self.roots[probe.project]
                    line = next(r["start_line"] for r in refs if r.get("path") == paths[0])
                    blame = subprocess.run(["git", "-c", f"safe.directory={root}", "blame", "--porcelain",
                                            "-L", f"{line},{line}", "HEAD", "--", paths[0]],
                                           cwd=root, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                           timeout=30)
                    linked_change = blame.returncode == 0 and blame.stdout.startswith((sha + " ").encode())
                else:
                    assessment = "The revision exists. Ask which file and behavior changed."
                break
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
                               interpreted=bool(semantic)))
        if not probe.retry and turn < LIMIT:
            reserved = {(p.project, p.area) for p in self.remaining if not p.retry}
            if status == "verified" and boundary(probe.topic) and LIMIT - turn > len(reserved):
                self.remaining.insert(0, replace(probe, retry=True, example=True,
                    question=f"{probe.project}: {boundary(probe.topic)[0]}",
                    reason="Check whether the explanation transfers to a concrete input.", evidence=tuple(refs)))
            elif status != "verified" and LIMIT - turn > len(reserved):
                clarify = {"ownership": "Which commit and file show the change you are describing?",
                           "design_reasoning": "Which measurement would make you choose a different design?",
                           "job_fit": "What exact input and expected result would you put in the regression test?",
                           "understanding": "Which function and input demonstrate that behavior?"}
                prompt = {
                    "branch": "What comparison operator and threshold appear in the guard?",
                    "flag": "Which flag is checked, and must it be true or false?",
                    "filter": "Which items are kept, and which are excluded from the new list?",
                    "rate": "What percentage is applied to which input, and is there a cap or floor?",
                }.get(probe.topic.partition(" ")[0], clarify[probe.area])
                if probe.area == "ownership" and disclaims_project(candidate_answer):
                    prompt = "Do you mean you made no contribution to this project, or only that someone else owned this part?"
                self.remaining.insert(0, replace(probe, retry=True,
                    question=f"{probe.project}: {prompt}",
                    reason="Resolve an open detail from the last answer.", evidence=tuple(refs)))
        return {"assessment": assessment, "evidence": deepcopy(refs),
                "follow_up": self.suggest()["question"]}

    def notes(self):
        result = {"verified": [], "contradicted": [], "unclear": []}
        for t in self.turns:
            result[t["status"]].append({"text": f"Turn {t['turn']} · {t['probe'].project}. {t['assessment']}",
                                        "evidence": deepcopy(t["evidence"])})
        return result
