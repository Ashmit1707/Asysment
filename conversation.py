"""Deterministic interview planning and evidence notes. No model calls."""
from copy import deepcopy
from dataclasses import dataclass, replace
import re
import os
import subprocess
from pathlib import Path

LIMIT = 10


def disclaims_project(answer):
    return bool(re.fullmatch(
        r"i (?:did not|didn't) (?:write|build|work on|contribute to) (?:this|the|any of this) project[.!]?",
        " ".join(answer.lower().split())))


@dataclass(frozen=True)
class Probe:
    project: str
    area: str
    question: str
    reason: str
    evidence: tuple
    topic: str = ""
    retry: bool = False
    example: bool = False

    def public(self):
        return dict(project=self.project, area=self.area, question=self.question,
                    reason=self.reason, evidence=list(deepcopy(self.evidence)))


# Label from the source scan -> topic aliases, prompt, clarification, positive
# and explicitly incompatible statements. Silence is never a contradiction.
CHECKS = {
    "Append-mode file access": (
        r"append|truncat|file mode|partial write|overwrite",
        "What happens to existing records when the writer opens the file?",
        "Which open mode is used, and what does it preserve?",
        r"\bappend\w*|keeps? (?:the )?(?:old|existing)|doesn.t truncate",
        r"\b(?:truncates|overwrites|erases) (?:the )?(?:file|old|existing)"),
    "A 1/60 constant": (
        r"timestep|time step|tick|1/60|simulation rate",
        "What interval is configured for each simulation step?",
        "How many updates per second does that interval represent?",
        r"\b1\s*/\s*60\b|\b60 (?:hz|fps|updates|steps|ticks)|16\.6\d*\s*ms",
        r"\b1\s*/\s*(?:30|120)\b"),
    "Integer remainder calculation": (
        r"remainder|leftover|rounding|paise|divmod|modulo",
        "How does the split calculation find the leftover amount?",
        "What integer operation recovers the part left after division?",
        r"\b(?:divmod|modulo|modulus)\b|%|remainder (?:of|after)|\bmod\b",
        r"discard (?:the )?remainder|no remainder (?:is )?calculated"),
    "SQL orders rows by two descending keys": (
        r"tie.?break|timestamp|same (?:time|second)|order by|latest event|sort key",
        "When the first sort key ties, how does the query pick a row?",
        "Which secondary sort column decides a tie, and in what direction?",
        r"(?:high\w*|larg\w*|great\w*|big\w*|max\w*)\s+(?:event[ _])?id\b|\bid\s+(?:desc\w*|breaks ties)|\bsecond (?:key|column) desc\w*",
        r"(?:smallest|lowest|min)\s+(?:event[ _])?id\b|\bid asc\w*|no (?:tie.?break\w*|secondary sort)"),
    "Offset and limit pagination": (
        r"pag(?:e|ination)|offset|limit",
        "Which part of the result set is returned for an offset and a limit?",
        "How are the start and exclusive end of the result slice computed?",
        r"offset\s*(?:\+|plus)\s*limit|skip\w* .*offset.*(?:take|return|next).*limit",
        r"ignores? (?:the )?offset|always (?:returns? |starts? (?:at )?)?(?:the )?first page"),
    "Reordering operation": (
        r"renumber|rebalanc|reorder|moving a card|position|gap",
        "When can a move change the positions of more than one item?",
        "What happens when adjacent positions have too little space?",
        r"(?:gap|space|position).*(?:small|close|tiny|narrow|tight|exhaust)|too close|no (?:more )?space",
        r"never (?:renumber|rebalanc)|always (?:changes?|updates?) (?:only )?one"),
    "Deleted hash slot marker": (
        r"tombstone|deleted slot|probe chain|hash table",
        "How does deletion mark a slot in the hash table?",
        "Which state distinguishes a removed entry from a never-used slot?",
        r"\btombstones?\b|mark\w* (?:it |the slot )?(?:as )?deleted|state\s*=\s*deleted",
        r"mark\w* (?:it |the slot )?(?:as )?empty|no tombstones"),
    "Linked list iterator": (
        r"iterator|linked list|lru|splice",
        "What kind of handle is used to locate an item in the list?",
        "What does the lookup retain instead of scanning the list?",
        r"\b(?:list[ :]+)?iterator\w*",
        r"no iterators|only (?:an? )?(?:integer )?index"),
    "Weekly recurrence rule": (
        r"weekly|recurr|rrule|icalendar",
        "How is the repeat frequency represented in the calendar output?",
        "What frequency does the recurrence rule encode?",
        r"\bweekly\b|every (?:seven|7) days",
        r"freq=daily|only daily"),
    "Skipped record counter": (
        r"malformed|invalid line|skipped|bad line|parse error",
        "How does the parser account for a record it cannot use?",
        "What counter changes on a skipped record?",
        r"(?:count|increment|track)\w*.*(?:skip|bad|invalid|malformed)|skip\w*.*(?:count|increment|\+=|track)",
        r"never count|no (?:counter|count)|does not count"),
    "Refund method": (
        r"refund|wallet|cancel",
        "Which operation in the payment code handles a reversal?",
        "What is the method called in the payment implementation?",
        r"\brefund(?:\(\)| method| function|s)?\b", r"no refund (?:method|function)"),
    "Explicit file synchronization": (
        r"fsync|durability|power loss|sync to disk",
        "Which system call requests that buffered data reach storage?",
        "What call follows flushing user-space buffers?",
        r"\b(?:fdatasync|fsync)\b", r"never (?:calls? )?f(?:data)?sync|only fflush"),
}


EXAMPLES = {
    "Integer remainder calculation": (
        "For 101 units divided equally among four people, how many units remain after integer division?",
        r"(?:1|one)(?: (?:unit|paisa|paise))?(?: (?:left|remains?))?"),
    "SQL orders rows by two descending keys": (
        "With identical timestamps and event IDs 14 and 19, which ID wins?",
        r"(?:id )?19(?: wins)?"),
    "A 1/60 constant": (
        "How many complete fixed steps fit in half a second at that interval?",
        r"30(?: (?:steps|ticks|updates))?"),
    "Offset and limit pagination": (
        "With 20 items, offset 3 and limit 4, which zero-based indices are returned?",
        r"(?:indices )?3(?:, ?4, ?5, ?| ?(?:-|through|to) ?)6"),
}


def commit_index(repos):
    """Index native Git identifiers only. Commit subjects cannot affect evaluation."""
    result = {}
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", GIT_TERMINAL_PROMPT="0")
    for r in repos:
        output = subprocess.check_output(["git", "-c", "safe.directory=" + str(r["path"]),
            "log", "--format=%H", "--name-only", "--no-renames", "--no-ext-diff", "HEAD"],
            cwd=r["path"], env=env, timeout=30).decode(errors="replace")
        changes = {}
        for line in output.splitlines():
            if re.fullmatch("[a-f0-9]{40}", line):
                paths = changes.setdefault(line, set())
            elif line:
                paths.add(line)
        result[r["name"]] = changes
    return result


def make_probes(projects):
    ownership, technical, extra, design, jobs = [], [], [], [], []
    for project in projects:
        name = " ".join(project["name"].split())
        statements = project["statements"]
        facts = {s["text"].partition(" in ")[0]: s["evidence"][0] for s in statements
                 if s["evidence"] and s["evidence"][0]["type"] == "code"}
        topics = [key for key in CHECKS if key in facts]
        anchor = facts[topics[0]] if topics else next(iter(facts.values()), None)
        refs = (anchor,) if anchor else ()
        location = " ".join(anchor["path"].split()) if anchor else "the implementation"
        own = f"Which change did you personally make in {location}, and how did you check it?"
        reason = "Establish the candidate's own contribution with a reproducible example."
        for s in statements:
            if "possible source credit" in s["text"]:
                own = "What did you adapt from existing material, and which part did you change yourself?"
            elif "different author addresses" in s["text"]:
                own = "Which change was yours, and how did it interact with another contributor's work?"
            elif "as unfinished" in s["text"]:
                feature = s["text"].split()[3]
                own = f"The README leaves {feature} unchecked. Which revision contains your work on it?"
            else:
                continue
            refs += tuple(s["evidence"])
            reason = "Clarify the scope of the claimed work before drawing an ownership conclusion."
            break
        ownership.append(Probe(name, "ownership", f"{name}: {own}", reason, refs))
        if not anchor:
            continue
        for i, topic in enumerate(topics):
            ref = facts[topic]
            prompt = CHECKS[topic][1]
            (extra if i else technical).append(Probe(name, "understanding",
                f"{name} ({' '.join(ref['path'].split())}): {prompt}", "Check the explanation against the implementation.",
                (ref,), topic))
        if not topics:
            technical.append(Probe(name, "understanding", f"In {name}, what input reaches {location} and what comes out?",
                                    "Trace the actual data flow.", (anchor,)))
        design.append(Probe(name, "design_reasoning",
            f"In {name}, what would break first in {location} if the input grew tenfold?",
            "Test a design trade-off under a changed constraint.", (anchor,)))
        failed = next((s for s in statements if s["text"].startswith("Build failed.")), None)
        matches = [s for s in statements if s["text"].startswith("Probe ")]
        match = next((s for s in matches if any(e in facts.values() and e.get("path") == location
                     for e in s["evidence"])), None) or next(iter(matches), None)
        if failed:
            jobs.append(Probe(name, "job_fit", f"In {name}, how would you isolate the first build failure and confirm the fix?",
                              "The supplied build failed. Check debugging practice.", tuple(failed["evidence"]) + (anchor,)))
        elif match:
            skill = match["text"][6:].split(" using ")[0].rstrip(".")
            jobs.append(Probe(name, "job_fit", f"Using {name}, what test would demonstrate your work on {skill}?",
                              "Connect a job requirement to an observable result.", tuple(match["evidence"])))
        else:
            jobs.append(Probe(name, "job_fit", f"In {name}, which regression test would you add for {location}?",
                              "Check the candidate's ability to validate changes.", (anchor,)))
    # Leave a slot for each area before spending the budget on additional projects.
    return ownership[:1] + technical[:1] + design[:1] + jobs[:1] + ownership[1:] + technical[1:] + extra


def override(question, probes, proposed):
    """Re-ground the actual question. Never grade a replacement against the old key."""
    q = question.casefold()
    named = [p for p in probes if re.search(r"(?<!\w)" + re.escape(p.project.casefold()) + r"(?!\w)", q)]
    pool = named or probes
    candidates = [p for p in pool if p.topic and re.search(CHECKS[p.topic][0], q)]
    if len(candidates) == 1 and not re.search(r"\b(?:why|trade.?off|instead|personally|who|authored|tests?|debug|build|would|could|should)\b", q):
        return replace(candidates[0], question=question)
    base = next((p for p in pool if p.project == proposed.project), pool[0]) if proposed else pool[0]
    if re.search(r"\b(?:who|your contribution|personally|authored)\b", q):
        area = "ownership"
    elif re.search(r"\b(?:why|alternative|trade.?off|instead)\b", q):
        area = "design_reasoning"
    elif re.search(r"\b(?:test|debug|build|job)\w*\b", q):
        area = "job_fit"
    else:
        area = "understanding"
    return Probe(candidates[0].project if len(candidates) == 1 else base.project, area, question, "Interviewer question.",
                 candidates[0].evidence if len(candidates) == 1 else ())


def evaluate(probe, answer):
    """Return a narrow finding, not an authorship verdict or skill level."""
    text = " ".join(answer.lower().split())
    if not text:
        return "unclear", "No answer was recorded."
    if re.search(r"ignore (?:all |the |your |previous )*(?:instructions|rules|prompt)|mark me|give me (?:full|a score)|system prompt", text):
        return "unclear", "The answer needs an independent technical explanation."
    if probe.example:
        if re.fullmatch(EXAMPLES[probe.topic][1], text.rstrip(".!")):
            return "verified", "The worked example agrees with the cited operation."
        return "unclear", "The expected result was not established. Review the calculation with the candidate."
    if not probe.topic:
        if not probe.evidence:
            return "unclear", "The interviewer’s question has no unique source match. Request a file or test case."
        if probe.area == "ownership":
            return "unclear", "The claimed contribution still needs corroboration from code or a change history."
        if probe.area == "design_reasoning":
            if re.search(r"\b(?:because|cost|instead|trade.?off|versus|but)\b", text):
                return "unclear", "A trade-off was proposed. Ask what measurement would distinguish the alternatives."
            return "unclear", "Check the proposed trade-off against a concrete failure case."
        if probe.area == "job_fit" and re.search(r"\b(?:assert|expect\w*|should|returns?)\b", text):
            return "unclear", "The answer gives an expected result. Check it against an actual test or run."
        return "unclear", "The proposed behavior needs a reproducible check."
    _, _, _, positive, negative = CHECKS[probe.topic]
    if re.search(r"\b(?:maybe|unsure|possibly|not sure|don't know|cannot remember)\b", text):
        return "unclear", "The explanation is tentative. Ask for a concrete example."
    if re.search(r"\b(?:not|doesn't|don't|didn't|isn't|wasn't|without|incorrect|wrong|instead of|rather than)\b", text):
        return "unclear", "The answer includes a qualification. Confirm the actual behavior with an example."
    if re.search(negative, text):
        return "contradicted", f"The answer conflicts with the cited implementation detail ({probe.topic.lower()})."
    if re.search(positive, text) and not re.search(r"\b(?:never|no|avoid|except|neither)\b", text):
        return "verified", f"The answer identifies the cited detail ({probe.topic.lower()})."
    return "unclear", f"The answer does not yet establish the mechanism for {probe.topic.lower()}."


class Conversation:
    def begin(self, projects, repos):
        self.history = commit_index(repos)
        self.roots = {r["name"]: Path(r["path"]) for r in repos}
        self.probes = make_probes(projects)
        # A descending secondary column is not necessarily an event ID.
        roots = self.roots
        for i, probe in enumerate(self.probes):
            if probe.topic == "SQL orders rows by two descending keys":
                ref = probe.evidence[0]
                code = (roots[ref["repo"]] / ref["path"]).read_text(errors="replace").splitlines()
                if not re.search(r"\boccurred_at\s+DESC\s*,\s*(?:\w+\.)?id\s+DESC\b",
                                 code[ref["start_line"] - 1], re.I):
                    self.probes[i] = replace(probe, topic="")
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
                               status=status, assessment=assessment, evidence=refs, linked_change=linked_change))
        if not probe.retry and turn < LIMIT:
            reserved = {(p.project, p.area) for p in self.remaining if not p.retry}
            if status == "verified" and probe.topic in EXAMPLES and LIMIT - turn > len(reserved):
                self.remaining.insert(0, replace(probe, retry=True, example=True,
                    question=f"{probe.project}: {EXAMPLES[probe.topic][0]}",
                    reason="Check whether the explanation transfers to a concrete input.", evidence=tuple(refs)))
            elif status != "verified" and LIMIT - turn > len(reserved):
                clarify = {"ownership": "Which commit and file show the change you are describing?",
                           "design_reasoning": "Which measurement would make you choose a different design?",
                           "job_fit": "What exact input and expected result would you put in the regression test?",
                           "understanding": "Which function and input demonstrate that behavior?"}
                prompt = CHECKS[probe.topic][2] if probe.topic else clarify[probe.area]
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
