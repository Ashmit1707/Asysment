import re
from copy import deepcopy
from dataclasses import dataclass, replace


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
    choices: tuple = ()

    def public(self):
        return dict(project=self.project, area=self.area, question=self.question,
                    reason=self.reason, evidence=list(deepcopy(self.evidence)))



def prompt(topic):
    kind, value = topic.split(" ", 1)
    if kind == "call":
        return "Which function or method is called here, and what does it do?"
    variable = value.split()[0] if " " in value else re.match(r"\w+", value)[0]
    return f"For integer inputs, what exact condition on {variable} controls this branch?"


def boundary(topic):
    """For a simple numeric guard, compute its truth value at equality."""
    match = re.fullmatch(r"branch (\w+)\s*(>=|<=|==|!=|<|>)\s*(\d+)", topic)
    if not match:
        return None
    variable, op, number = match.groups()
    return f"If {variable} equals {number}, does this branch run?", op in ("==", ">=", "<=")


def make_probes(projects):
    ownership, technical, extra, design, jobs = [], [], [], [], []
    for project in projects:
        name = " ".join(project["name"].split())
        statements = project["statements"]
        facts = {s["text"].partition(" in ")[0]: s["evidence"][0] for s in statements
                 if s["evidence"] and s["evidence"][0]["type"] == "code"}
        topics = [key for key in facts if key.startswith(("branch ", "call "))]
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
            question = prompt(topic)
            (extra if i else technical).append(Probe(name, "understanding",
                f"{name} ({' '.join(ref['path'].split())}): line {ref['start_line']}: {question}", "Check the explanation against the implementation.",
                (ref,), topic, choices=tuple(project.get("operation_choices", ())) if topic.startswith("call ") else ()))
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
    candidates = [p for p in pool if p.topic and any(re.search(r"\b" + re.escape(word.lower()) + r"\b", q)
                  for word in re.findall(r"[a-zA-Z_]\w*", p.topic.split(" ", 1)[1]))]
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
