from copy import deepcopy
from dataclasses import replace
from pathlib import Path
import re
from time import monotonic

from src.ingestion.repository import commit_index
from src.interview.questions import (Probe, make_probes, override, boundary, changed_guard,
                                     guard_clarification, edit_design_probe)
from src.interview.questions import prompt as topic_prompt
from src.interview.evaluation import evaluate, disclaims_project, prediction
from src.interview.semantic import interpret
from src.interview.context import (cited_line, getter_definition, measurement_plan, missing_delimiter,
                                   review_answer, source_window)
from src.interview.ownership import check_change, missing_artifacts
from src.interview.edit_effect import assisted_effect, effect_question
from src.interview.design import (current_design_plan, design_evidence, matches_rework,
                                  regression_case, regression_level)
from src.inference.local import configured

LIMIT = 10


def changed_answer(turns, probe, answer, status):
    """Link comparable claims only. A wrong prediction about edited code can stand alone."""
    if probe.mutation:
        if status == "contradicted" and probe.boundary_turn:
            value, actual, predicted = prediction(probe.mutation, answer)
            bound = probe.mutation[3]
            if value == ("" if bound is None else bound) and predicted[0] != actual[0]:
                return turns[probe.boundary_turn - 1], "The prediction for the original code conflicts with"
        return None
    denial = probe.area == "ownership" and disclaims_project(answer)
    for prior in reversed(turns):
        previous = prior["probe"]
        if previous.project != probe.project:
            continue
        if probe.area == previous.area == "ownership":
            if not probe.evidence or not previous.evidence:
                continue
            if (denial and prior["status"] == "verified") or (status == "verified" and disclaims_project(prior["answer"])):
                return prior, "The scope of the claimed contribution conflicts with"
        elif (probe.topic and previous.topic == probe.topic and previous.evidence[:1] == probe.evidence[:1]
              and prior["status"] in ("verified", "contradicted")):
            if status in ("verified", "contradicted") and status != prior["status"]:
                return prior, "This corrects" if status == "verified" else "This conflicts with"
            break
    return None


class Conversation:
    def begin(self, projects, repos):
        self.model = configured()
        self.history = commit_index(repos)
        self.roots = {r["name"]: Path(r["path"]) for r in repos}
        self.probes = make_probes(projects)
        for project in projects:
            project.pop("operation_choices", None)
            project.pop("rework", None)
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
        if proposed is None and self.mode == "ai_only":
            raise ValueError("No turn available")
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
        deadline = monotonic() + 17
        probe = self.pending
        if not probe:
            raise ValueError("Call asked before record")
        self.pending = None
        turn = len(self.turns) + 1
        status, assessment = evaluate(probe, candidate_answer)
        if status == "unclear" and not probe.edit and not probe.effect and not (probe.trace_guard and "," in candidate_answer):
            # Ambiguous guards get one source-grounded review, never a model-supplied operator.
            semantic = interpret(probe, candidate_answer, None if boundary(probe.topic) else self.model)
            if semantic:
                status, assessment = semantic
        linked_change = None
        refs = [r for r in probe.evidence if r["type"] != "answer"]
        review = None
        demonstrated = False
        gaps = []
        measured = False
        tradeoff = False
        previous_turn = self.turns[-1] if self.turns else None
        continuation = (probe.retry and previous_turn and previous_turn["probe"].project == probe.project
                        and previous_turn["probe"].area == probe.area
                        and previous_turn["probe"].topic == probe.topic
                        and any(r["type"] == "answer" and r["turn"] == turn - 1 for r in probe.evidence))
        design_witness = (probe.rework or {}).get("witness")
        if design_witness:
            window, code = source_window(self.roots, probe)
            valid_source = bool(window and matches_rework(probe, code))
            if probe.retry:
                linked = (valid_source and continuation and previous_turn["status"] == "verified"
                          and previous_turn["probe"].rework == probe.rework)
                level = regression_level(design_witness, candidate_answer) if linked else None
                measured = level is not None
                tradeoff = level == 3
                if measured:
                    refs.extend(r for r in probe.evidence if r["type"] == "answer" and r["turn"] == turn - 1)
                    assessment = "The regression prediction matches the current code, and the plan compares a measurable cost."
                    if tradeoff:
                        assessment = "The two caller requirements match the competing results of the current and previous revisions."
                else:
                    assessment = "Give the correct current result, a metric and workloads for comparing the designs."
                supported = measured
            else:
                supported = valid_source and status == "verified"
                if supported:
                    refs.append(dict(type="commit", repo=probe.project, commit=probe.rework["commit"]))
                    assessment = "The prediction matches both revisions for the specified input."
                else:
                    assessment = "The before-and-after behavior needs a correct prediction for this input."
            status = "verified" if supported else "unclear"
            review = dict(grade="correct" if supported else "insufficient",
                          confidence="high" if supported else "low", model=None,
                          missing=None if supported else assessment,
                          evidence=refs + ([dict(type="answer", turn=turn, quote=candidate_answer)]
                                           if candidate_answer.strip() else []))
        elif probe.design_subject:
            window, code = source_window(self.roots, probe)
            if probe.design_anchor:
                _, line = cited_line(probe, code)
                code = line if line.partition(": ")[2].strip() == probe.design_anchor else ""
            measured = bool(window and current_design_plan(
                probe.design_subject, candidate_answer, code, edited=bool(probe.design_anchor)))
            if measured:
                status = "verified"
                assessment = "The plan compares the cited operation with an alternative and names a measurable cost and workload."
            else:
                assessment = "Name the cited operation, a specific alternative, a measurable cost and varying workloads."
            review = dict(grade="partial" if measured else "insufficient", confidence="medium" if measured else "low",
                          model=None, missing=None if measured else assessment,
                          evidence=refs + ([dict(type="answer", turn=turn, quote=candidate_answer)]
                                           if candidate_answer.strip() else []))
        elif probe.effect and not probe.edit:
            extracted = status == "unclear" and assisted_effect(
                probe.effect, probe.question, candidate_answer, self.model, deadline)
            if extracted:
                status, assessment = "verified", "The extracted return values and guard match both revisions."
            demonstrated = status == "verified"
            if demonstrated:
                refs.extend(r for r in probe.evidence if r["type"] == "answer")
            review = dict(grade="correct" if demonstrated else "insufficient",
                          confidence="high" if demonstrated else "low",
                          model="effect_extracted" if extracted else None,
                          missing=None if demonstrated else "Explain what happens before and after the edit for this input.",
                          evidence=refs + ([dict(type="answer", turn=turn, quote=candidate_answer)]
                                           if candidate_answer.strip() else []))
        elif probe.area != "ownership":
            window, code = source_window(self.roots, probe)
            support = [window] if window else []
            getter = getter_definition(self.roots, probe) if window else None
            if getter:
                support.append(getter[0])
                code += "\nDefinition: " + getter[1][:200]
            if candidate_answer.strip():
                support.append(dict(type="answer", turn=turn, quote=candidate_answer))
            # History questions use one bounded extraction, including on model abstention.
            reviewer = None if probe.rework else self.model
            review, demonstrated = review_answer(probe, candidate_answer, support, code, reviewer, status, getter)
            if probe.rework and window and status == "unclear" and "independent technical" not in assessment:
                spans = design_evidence(probe, candidate_answer, code, self.model, deadline)
                if spans:
                    commit = dict(type="commit", repo=probe.project, commit=probe.rework["commit"])
                    refs.append(commit)
                    review = dict(grade="correct", confidence="medium", model="design_extracted",
                                  missing=None, evidence=refs + [
                                      dict(type="answer", turn=turn, quote=span) for span in spans])
                    status = "verified"
                    assessment = "The explanation links the change to a benefit, a cost and an alternative."
            measured = (probe.area == "design_reasoning" and review["grade"] == "partial"
                        and measurement_plan(candidate_answer.casefold()))
            combined = (continuation and not probe.example and status == "verified"
                        and missing_delimiter(probe, code, previous_turn["answer"]))
            if continuation and (combined or measured or (probe.trace_guard and demonstrated)):
                prior = [r for r in probe.evidence if r["type"] == "answer" and r["turn"] == turn - 1]
                refs.extend(prior)
                support.extend(prior)
                demonstrated = demonstrated or combined
            if demonstrated:
                status, assessment = "verified", "The explanation matches the behavior in the cited code."
                if getter:
                    refs.append(getter[0])
                    assessment = f"The getter returns {getter[2]}. " + (review["missing"] or "The description matches.")
                if window not in refs:
                    refs.append(window)
            elif review["grade"] == "incorrect" and status != "contradicted":
                status, assessment = "unclear", "The described effect does not match the cited operation."
            elif measured:
                assessment = "The plan names a measurement method, metric and workload sizes. " + review["missing"]
            elif status == "unclear" and review["grade"] == "partial":
                assessment = "The answer appears relevant. " + review["missing"]
        elif probe.project in self.roots and "independent technical" not in assessment:
            match = check_change(self.roots[probe.project], probe.project,
                                 self.history.get(probe.project, {}), refs, candidate_answer)
            if match:
                status, assessment, linked_change, *topics = match
            gaps = missing_artifacts(self.roots[probe.project], candidate_answer)
            if match and topics:
                named_path = topics[0][3]
                gaps = [gap for gap in gaps if gap != named_path.casefold()]
            if gaps:
                status, linked_change = "unclear", None
                assessment += " Not located in the supplied checkout: " + ", ".join(gaps) + "."
            elif match and topics and turn < LIMIT:
                topic, edit, witness, named_path = topics[0]
                if topic or edit:
                    ref = refs[0]
                    if witness and witness[-1] in ("short_circuit", "comparison_change"):
                        # A condition alone can support design reasoning only. Prefer
                        # the claimed location over an unrelated current-code question.
                        for i, planned in enumerate(self.remaining):
                            if (planned.project == probe.project and planned.area == "design_reasoning"
                                    and not planned.rework):
                                line = ref["start_line"]
                                change = dict(path=ref["path"], line=line, witness=witness,
                                              anchor=edit[1], commit=next(r["commit"] for r in refs
                                                                          if r["type"] == "commit"))
                                self.remaining[i] = replace(planned, evidence=(ref,), effect=witness,
                                    rework=change, design_subject="",
                                    question=effect_question(probe.project, ref["path"], line, witness, personal=False),
                                    reason="Compare the two conditions under explicit input assumptions.")
                                break
                        witness = ()
                    task = ("What changed here compared with the parent revision? Describe the old and new behavior."
                            if edit else topic_prompt(topic))
                    question = f"{probe.project} ({ref['path']}): line {ref['start_line']}: {task}"
                    follow = Probe(probe.project, "understanding", question,
                                   "Check the operation added in the claimed revision.",
                                   tuple(r for r in refs if r["type"] in ("code", "commit")),
                                   "edit replacement" if edit else topic, edit=edit, operation=topic if edit else "",
                                   effect=witness)
                    if not edit:
                        self.probes.append(follow)
                    self.remaining.insert(0, follow)
                elif not probe.retry:
                    unseen = {(p.project, p.area) for p in self.remaining} - {
                        (t["probe"].project, t["probe"].area) for t in self.turns} - {(probe.project, probe.area)}
                    if LIMIT - turn > len(unseen):
                        self.remaining.insert(0, replace(probe, retry=True, evidence=tuple(refs),
                            question=f"{probe.project}: Which line did you personally change in {named_path}? "
                                     "Give the file, revision and line number.",
                            reason="Locate a specific edit in the verified file history."))
        change = changed_answer(self.turns, probe, candidate_answer, status)
        if change:
            previous, message = change
            refs.extend(r for r in previous["evidence"] if r["type"] == "answer" and r["turn"] == previous["turn"])
            assessment += f" {message} the answer on turn {previous['turn']}."
        if candidate_answer.strip():
            refs.append({"type": "answer", "turn": turn, "quote": candidate_answer})
        self.turns.append(dict(turn=turn, probe=probe, answer=candidate_answer,
                               status=status, assessment=assessment, evidence=refs, linked_change=linked_change,
                               review=review, demonstrated=demonstrated, measured=measured, tradeoff=tradeoff, gaps=gaps,
                               related_turn=change[0]["turn"] if change else None))
        if probe.example and status == "verified" and turn < LIMIT:
            change = changed_guard(probe, turn)
            if change and not any(p.mutation and p.project == probe.project
                                  for p in self.remaining + [t["probe"] for t in self.turns]):
                # Spend a repeat topic's slot only after each planned project area.
                seen = {(t["probe"].project, t["probe"].area) for t in self.turns}
                slot = 0
                for i, planned in enumerate(self.remaining):
                    key = planned.project, planned.area
                    if key not in seen or planned.retry:
                        slot = i + 1
                    seen.add(key)
                if turn + slot < LIMIT:
                    self.remaining.insert(slot, change)
        if (probe.edit and probe.effect and status == "unclear" and not probe.retry and turn < LIMIT
                and "independent technical" not in assessment):
            unseen = {(p.project, p.area) for p in self.remaining} - {
                (t["probe"].project, t["probe"].area) for t in self.turns}
            if LIMIT - turn > len(unseen) + 1:
                self.remaining.insert(0, replace(probe, retry=True, evidence=tuple(refs),
                    question=f"{probe.project}: Which exact expression changed? Give the old line -> new line.",
                    reason="Confirm the direction of the replacement before checking its effect."))
        elif probe.edit and status == "verified" and turn < LIMIT:
            for i, planned in enumerate(self.remaining):
                if (planned.project == probe.project and planned.area == "design_reasoning"
                        and not planned.rework and not planned.retry):
                    replacement = edit_design_probe(probe, refs)
                    if replacement:
                        self.remaining[i] = replacement
                    break
            unseen = {(p.project, p.area) for p in self.remaining} - {
                (t["probe"].project, t["probe"].area) for t in self.turns}
            if probe.effect and LIMIT - turn > len(unseen):
                ref = next(r for r in refs if r["type"] == "code")
                question = effect_question(probe.project, ref["path"], ref["start_line"], probe.effect)
                if question:
                    follow = Probe(probe.project, "understanding", question,
                                   "Check the observable effect of the claimed edit.",
                                   tuple(refs), "revision effect", retry=True, effect=probe.effect)
                    self.remaining.insert(0, follow)
            elif probe.operation:
                ref = next(r for r in refs if r["type"] == "code")
                follow = Probe(probe.project, "understanding",
                               f"{probe.project} ({ref['path']}): line {ref['start_line']}: {topic_prompt(probe.operation)}",
                               "Check the behavior of the edited line independently of patch recall.",
                               (ref,), probe.operation)
                self.probes.append(follow)
                self.remaining.insert(0, follow)
        elif not probe.retry and turn < LIMIT:
            reserved = {(p.project, p.area) for p in self.remaining if not p.retry}
            # A missing artifact can use a repeat topic's slot, while preserving unseen project areas.
            unseen = reserved - {(t["probe"].project, t["probe"].area) for t in self.turns}
            # If one project was disclaimed, leave room to confirm denials on later projects.
            confirming = probe.area == "ownership" and disclaims_project(candidate_answer)
            if confirming:
                reserved = unseen
            elif any(t["probe"].area == "ownership" and disclaims_project(t["answer"]) for t in self.turns):
                reserved.update((project, "confirmation") for project, area in unseen if area == "ownership")
            if design_witness and LIMIT - turn > len(unseen):
                if status == "verified":
                    case, _ = regression_case(design_witness)
                    question = (f"{case}, give the expected current result. Start with "
                                  f"'{case}, expect <result>.' Which callers benefit and which lose out? "
                                  "Use ‘The current version supports callers needing <result> but breaks callers "
                                  "expecting <other result>. I would compare the current version against the "
                                  "previous version and measure <metric> at different workload sizes.’")
                    if design_witness[-1] == "short_circuit":
                        question = (f"{case}, give the expected current result. Start with "
                                    f"'{case}, expect <result>.' How would you compare the two versions? "
                                    "Use ‘I would compare the current version against the previous version "
                                    "and measure <metric> at different workload sizes.’")
                    self.remaining.insert(0, replace(probe, retry=True, effect=(),
                        question=question,
                        reason="Check a proposed trade-off using the verified regression case.", evidence=tuple(refs)))
            elif gaps and LIMIT - turn > len(unseen):
                detail = ", ".join(gaps[:3])
                self.remaining.insert(0, replace(probe, retry=True, evidence=tuple(refs),
                    question=f"{probe.project}: I couldn't locate {detail} in this checkout. "
                             "Which file or revision contains the work, or was it in a separate repository?",
                    reason="Clarify the repository scope before assessing the contribution."))
            elif status == "verified" and not demonstrated and boundary(probe.topic) and LIMIT - turn > len(unseen):
                self.remaining.insert(0, replace(probe, retry=True, example=True,
                    question=f"{probe.project}: {boundary(probe.topic)[0]}",
                    reason="Check whether the explanation transfers to a concrete input.", evidence=tuple(refs)))
            elif (not design_witness and (status != "verified" or (review and review["grade"] == "partial"))
                  and LIMIT - turn > len(reserved)):
                clarify = {"ownership": "Which file and function did you change? Give a commit or a test input and expected result.",
                           "design_reasoning": "Which measurement would make you choose a different design?",
                           "job_fit": "What exact input and expected result would you put in the regression test?",
                           "understanding": "Which function and input demonstrate that behavior?"}
                prompt = {
                    "edit": "Show the old expression -> new expression. What did that change for a caller?",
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
                    elif probe.design_subject:
                        prompt = (f"Which specific alternative would you compare with {probe.design_subject}, "
                                  "what cost would you measure, and how would you vary the workload?")
                if demonstrated and getter:
                    prompt = review["missing"]
                elif probe.topic.startswith("call ") and review["grade"] == "partial":
                    name = probe.topic.split()[1]
                    prompt = f"Give one input to {name} and walk me through its effect on that input."
                if probe.topic.startswith("flag not ") and "empty" in candidate_answer.casefold():
                    flag = probe.topic.split()[2]
                    prompt = f"Which value must be empty for the branch to run, and what happens when {flag} is empty?"
                if probe.area == "ownership" and disclaims_project(candidate_answer):
                    prompt = "Do you mean you made no contribution to this project, or only that someone else owned this part?"
                trace = None
                if (status == "unclear" and review and review["grade"] == "insufficient"
                        and window and candidate_answer.strip() and "independent technical" not in assessment):
                    trace = guard_clarification(probe.topic, review["model"])
                self.remaining.insert(0, replace(probe, retry=True, trace_guard=bool(trace),
                    question=f"{probe.project}: {trace or prompt}",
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
