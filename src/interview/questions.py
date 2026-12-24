import re
from copy import deepcopy
from dataclasses import dataclass, replace

from src.intelligence.code_analysis import TOPIC_PREFIXES
from src.interview.edit_effect import effect_question

INTEGER_GUARD = re.compile(r"branch (\w+)\s*(>=|<=|==|!=|<|>)\s*(\d+)")
FLAG_GUARD = re.compile(r"flag (not )?(\w+)(?: -> \w+)?")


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
    mutation: tuple = ()
    boundary_turn: int = 0
    trace_guard: bool = False
    edit: tuple = ()
    operation: str = ""
    effect: tuple = ()
    rework: dict | None = None
    design_subject: str = ""
    design_anchor: str = ""

    def public(self):
        return dict(project=self.project, area=self.area, question=self.question,
                    reason=self.reason, evidence=list(deepcopy(self.evidence)))



def prompt(topic):
    kind, value = topic.split(" ", 1)
    if kind == "call":
        return "Which function or method is called here, and what does it do?"
    if kind == "flag":
        flag = value.partition(" -> ")[0].split()[-1]
        return f"When does this branch run? Explain the required state of {flag}."
    if kind == "rate":
        return f"How is {value.split()[0]} calculated? Include any limit on the result."
    if kind == "filter":
        return f"Which elements of {value.split()[2]} are kept in the resulting list?"
    variable = value.split()[0] if " " in value else re.match(r"\w+", value)[0]
    return f"For integer inputs, what exact condition on {variable} controls this branch?"


def boundary(topic):
    """Check one concrete input for a simple guard."""
    flag = FLAG_GUARD.fullmatch(topic)
    if flag:
        return f"If {flag[2]} is an empty string, does this branch run?", bool(flag[1])
    match = INTEGER_GUARD.fullmatch(topic)
    if not match:
        return None
    variable, op, number = match.groups()
    return f"If {variable} equals {number}, does this branch run?", op in ("==", ">=", "<=")


def guard_clarification(topic, label):
    """The reviewer can steer the question but cannot provide the answer key."""
    integer = INTEGER_GUARD.fullmatch(topic)
    flag = FLAG_GUARD.fullmatch(topic)
    if integer and len(integer[3]) <= 100:
        task = (f"Give the integer threshold written in the guard for {integer[1]}, then say whether the branch runs "
                "one below it, at it, and one above it. Reply with the threshold and three "
                "yes/no answers, separated by commas.")
    elif flag:
        task = (f"Must the flag {flag[2]} be truthy or falsy for the branch to run? "
                "Then predict whether it runs for an empty string and for a nonempty string. "
                "Reply with truthy/falsy and two yes/no answers, separated by commas.")
    else:
        return None
    if integer and label in ("below", "above"):
        focus = "Check whether the cutoff itself is included."
    elif integer and label in ("equal", "unequal"):
        focus = "Compare an exact match with values on either side."
    elif flag and label in ("truthy", "falsy"):
        focus = "Check which state activates the branch."
    elif label == "effect":
        focus = "What triggers that behavior?"
    else:
        focus = "Walk through the cited condition."
    return focus + " " + task


def changed_guard(probe, turn=0):
    match = INTEGER_GUARD.fullmatch(probe.topic)
    flag = FLAG_GUARD.fullmatch(probe.topic)
    if flag:
        name = flag[2]
        old = f"not {name}" if flag[1] else name
        new = f"{name} is None" if flag[1] else f"{name} is not None"
        bound = None
        inputs = 'one Python value from None, False, True, 0, 1, "", [] or {}'
        change = f"if {old}: changes to if {new}:"
    elif match and len(match[3]) <= 100:
        name, old, number = match.groups()
        new = {">=": ">", ">": ">=", "<=": "<", "<": "<=", "==": ">=", "!=": "<"}[old]
        bound = int(number)
        inputs = "an integer"
        change = f"{name} {old} {number} changes to {name} {new} {number}"
    else:
        return None
    # An empty source topic keeps hypothetical predictions out of ownership conflicts.
    return Probe(probe.project, "understanding",
                 f"{probe.project}: Suppose {change}. Choose {inputs} that changes whether the branch runs. "
                 "Reply with the value, then yes/no before and yes/no after, separated by commas.",
                 "Check whether the candidate can design a regression case for a changed condition.",
                 tuple(r for r in probe.evidence if r["type"] == "code"),
                 retry=True, mutation=(name, old, new, bound), boundary_turn=turn)


def edit_symbols(line):
    """Names outside literals, with called functions first."""
    code = re.sub(r"""(?:\b[rfbu]{1,2})?(?:'[^']*'|"[^"]*")|//.*|#.*""", "", line)
    words = [m for m in re.finditer(r"[A-Za-z_]\w*", code)
             if m[0] not in {"if", "elif", "else", "return", "while", "for", "and", "or", "not",
                             "true", "false", "True", "False", "None", "null", "self", "this",
                             "const", "let", "var", "new", "throw", "raise", "in", "is"}]
    words.sort(key=lambda m: not code[m.end():].lstrip().startswith("("))
    return [m[0] for m in words]


def edit_design_probe(probe, refs):
    """Use the verified replacement as the subject of a pending fallback question."""
    line = probe.edit[1]
    words = edit_symbols(line)
    if not words:
        return None
    old = set(edit_symbols(probe.edit[0]))
    subject = next((name for name in words if name not in old), words[0])
    ref = next(r for r in refs if r["type"] == "code")
    return Probe(probe.project, "design_reasoning",
                 f"In {probe.project}, at {ref['path']} line {ref['start_line']}, how would you compare "
                 f"this change involving {subject} with a specific alternative? Name a cost to measure "
                 "and how you would vary the workload.",
                 "Compare alternatives for the verified edit.", tuple(refs),
                 design_subject=subject, design_anchor=line)


def make_probes(projects):
    ownership, technical, extra, design, jobs = [], [], [], [], []
    for project in projects:
        name = " ".join(project["name"].split())
        statements = project["statements"]
        facts = {s["text"].partition(" in ")[0]: s["evidence"][0] for s in statements
                 if s["evidence"] and s["evidence"][0]["type"] == "code"}
        topics = [key for key in facts if key.startswith(TOPIC_PREFIXES)]
        # Ask about the whole calculation instead of also quizzing its nested call.
        topics = [key for key in topics if key not in ("call min", "call max") or not any(
            t.startswith("rate ") and facts[t] == facts[key] for t in topics)]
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
        missing = next((s for s in statements if s["text"].startswith("Not found in code or history: ")), None)
        if missing:
            term = missing["text"].rsplit(": ", 1)[1]
            own = (f"Your resume mentions {term}. I could not find it in the code or its history. "
                   "Where is it implemented, and what part did you write?")
            refs, reason = tuple(missing["evidence"]), "Check a claim the repository does not show."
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
        rework = next((s for s in statements if s["text"].endswith("replaced earlier code.")), None)
        if rework:
            ref, sha = rework["evidence"][0], rework["text"].split()[1]
            change = project.get("rework") or {}
            witness = change.get("witness", ())
            history_question = (effect_question(name, ref["path"], ref["start_line"], witness, personal=False)
                                if witness else
                                f"In {name}, commit {sha} replaced code at {' '.join(ref['path'].split())} "
                                f"line {ref['start_line']}. What problem did the change solve, what did it cost, "
                                "and what alternative could work?")
            design.append(Probe(name, "design_reasoning",
                history_question, "Ask about a decision recorded in the project history.", (ref,),
                rework=change, effect=witness))
        elif topics:
            subject = re.search(r"[A-Za-z_]\w*", topics[0].split(" ", 1)[1])[0]
            if topics[0].startswith("flag not "):
                subject = topics[0].split()[2]
            design.append(Probe(name, "design_reasoning",
                f"In {name}, how would you compare {subject} at {location} line {anchor['start_line']} "
                "with a specific alternative? Name a cost to measure and how you would vary the workload.",
                "Check a measurable design comparison tied to the current implementation.", (anchor,),
                design_subject=subject))
        else:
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
    def identifiers(topic):
        kind, value = topic.split(" ", 1)
        parts = value.split()
        if kind == "flag":
            test, _, action = value.partition(" -> ")
            words = [test.split()[-1]]
            if action:
                words.append(action)
                if action.endswith("_access") and re.search(r"\bwho (?:gets|is|can)\b", q):
                    words.append("access")
            return words
        if kind == "rate":
            return [parts[0], parts[4]]
        if kind == "filter":
            return [parts[0], parts[2], parts[-1]]
        return re.findall(r"[a-zA-Z_]\w*", value)

    candidates = [p for p in pool if p.topic and any(re.search(r"\b" + re.escape(word.lower()) + r"\b", q)
                  for word in identifiers(p.topic))]
    # A one-line guard and its action may both appear in a pasted question.
    flags = [p for p in candidates if p.topic.startswith("flag ")]
    if len(flags) == 1 and all(p == flags[0] or (p.topic.startswith("call ") and
                              p.evidence == flags[0].evidence) for p in candidates):
        candidates = flags
    ownership = re.search(r"\b(?:who(?! gets\b| is allowed\b| is denied\b| can\b)|your contribution|personally|authored)\b", q)
    if len(candidates) == 1 and not ownership and not re.search(r"\b(?:why|trade.?off|instead|tests?|debug|build|would|could|should|suppose|what if)\b", q):
        return replace(candidates[0], question=question)
    base = next((p for p in pool if p.project == proposed.project), pool[0]) if proposed else pool[0]
    if ownership:
        area = "ownership"
        if not candidates:
            # A named file can ground a contribution question without a symbol.
            matches = [p for p in pool if p.area == "ownership" and (named or any(
                ref["type"] == "code" and re.search(
                    r"(?<![\w./])" + re.escape(ref["path"].casefold()) + r"(?![\w/])", q)
                for ref in p.evidence))]
            if len(matches) == 1:
                return replace(matches[0], question=question)
    elif re.search(r"\b(?:why|alternative|trade.?off|instead)\b", q):
        area = "design_reasoning"
    elif re.search(r"\b(?:test|debug|build|job)\w*\b", q):
        area = "job_fit"
    else:
        area = "understanding"
    return Probe(candidates[0].project if len(candidates) == 1 else base.project, area, question, "Interviewer question.",
                 candidates[0].evidence if len(candidates) == 1 else ())
