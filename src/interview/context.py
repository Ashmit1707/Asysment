"""Source-backed review. The local model advises, never assigns skill levels."""
import re
import subprocess
from itertools import islice

from src.interview.heuristics import disclose, within
from src.inference.local import GUARD_CLAIMS
from src.interview.evaluation import UNCERTAIN
from src.interview.semantic import interpret


def source_path(roots, ref):
    if not ref or ref["repo"] not in roots:
        return None
    root = roots[ref["repo"]].resolve()
    path = (root / ref["path"]).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        return None
    return path


def source_window(roots, probe):
    """Read only the neighborhood of an existing repository citation."""
    ref = next((r for r in probe.evidence if r["type"] == "code"), None)
    path = source_path(roots, ref)
    if not path:
        return None, ""
    line = ref["start_line"]
    start = max(1, line - 2)
    with path.open(errors="replace") as file:
        lines = list(islice(file, start - 1, line + 2))
    if len(lines) <= line - start:
        return None, ""
    # A verified replacement may be longer than the ordinary review excerpt.
    source = "\n".join(f"{n}: {s.strip()[:240] if n == line and probe.design_anchor else s.rstrip()[:140]}"
                       for n, s in enumerate(lines, start))
    disclose(f"Review excerpt for {ref['path']}:{line}",
             f"{len(lines)} lines, longest {max(len(s.rstrip()) for s in lines)} characters",
             "Two lines each side. Up to 140 characters per line, 240 on the design anchor.",
             f"Review lines {start} through {start + len(lines) - 1}.",
             "context.source_window limits local reviewer context to the cited neighborhood.")
    return dict(ref, start_line=start, end_line=start + len(lines) - 1), source


def source_line(roots, ref):
    number = ref["start_line"]
    path = source_path(roots, ref)
    if not path:
        return ""
    try:
        with path.open(errors="replace") as file:
            if path.suffix.lower() == ".py":
                source = next(islice(file, number - 1, None), "")
                comments = r"#[^\n]*"
            else:
                # A block comment can start on an earlier line.
                lines = list(islice(file, number))
                if len(lines) != number:
                    return ""
                source = "".join(lines)
                comments = r"//[^\n]*|/\*[\s\S]*?(?:\*/|\Z)"
    except OSError:
        return ""
    # Preserve quoted comment markers and Python floor division.
    literals = r"""("(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'|\x60(?:\\.|[^\x60\\\n])*\x60)"""
    clean = re.sub(literals + "|" + comments, lambda m: m[1] or " " + "\n" * m[0].count("\n"), source)
    return clean.removesuffix("\n").rpartition("\n")[2].strip()


def excerpt(line):
    return line[:119].rstrip() + "…" if len(line) > 120 else line


def question_with_excerpt(roots, probe):
    """Show the cited line without changing the question used for evaluation."""
    question = probe.question
    ref = next((r for r in probe.evidence if r["type"] == "code"), None)
    if not ref:
        return question
    marker = re.search(rf"\bline {ref['start_line']}\b", question)
    if not marker:
        return question
    line = excerpt(source_line(roots, ref))
    if not line:
        return question
    return question[:marker.end()] + " (" + line + ")" + question[marker.end():]


def shows_line(roots, probe, question):
    ref = next((r for r in probe.evidence if r["type"] == "code"), None)
    if not ref:
        return False
    line = source_line(roots, ref)
    if not line:
        return False
    if re.search(rf"(?<!\w){re.escape(excerpt(line))}(?!\w)", question):
        return True
    # An interviewer can paste a condition without the language's surrounding syntax.
    code = line.removesuffix(";").removesuffix(":")
    if not code:
        return False
    if code.startswith("if "):
        condition = code[3:].strip()
        if not condition.isidentifier():
            code = condition
    parts = re.split(r"\s*(>=|<=|!=|==|<|>)\s*", code)
    pattern = r"\s*".join(r"\s+".join(map(re.escape, part.split())) for part in parts)
    return bool(re.search(rf"(?<!\w){pattern}(?!\w)", question))


def getter_definition(roots, probe):
    """Resolve only unique, simple Java getters returning a field unchanged."""
    match = re.fullmatch(r"call (get[A-Z]\w*)", probe.topic)
    ref = next((e for e in probe.evidence if e.get("path", "").endswith(".java")), None)
    if not match or not ref or ref["repo"] not in roots:
        return None
    root = roots[ref["repo"]].resolve()
    name = match[1]
    try:
        files = subprocess.check_output(
            ["git", "-c", f"safe.directory={root}", "grep", "-IlzF", "-e", name, "--", "*.java"],
            cwd=root, timeout=3).decode(errors="replace").split("\0")
        definitions = []
        signature = re.compile(rf"(?m)^[ \t]*public\s+([\w<>?, ]+?)\s+{name}\s*\(\s*\)\s*\{{")
        for relative in filter(None, files):
            path = (root / relative).resolve()
            if not path.is_relative_to(root) or not path.is_file():
                continue
            body = path.read_text(errors="replace")
            for method in signature.finditer(body):
                result = re.match(r"\s*return\s+(?:this\.)?(\w+)\s*;\s*}", body[method.end():])
                if not result or definitions or result[1].casefold() != name[3:].casefold():
                    return None
                start = body.count("\n", 0, method.start()) + 1
                snippet = method[0] + result[0]
                citation = dict(ref, path=relative, start_line=start, end_line=start + snippet.count("\n"))
                definitions.append((citation, snippet, result[1], method[1]))
        return definitions[0] if definitions else None
    except (OSError, subprocess.SubprocessError):
        return None


def getter_effect(definition, text):
    _, _, field, result_type = definition
    text = text.replace("get" + field.casefold(), " ")
    if re.search(r"\b(?:not|never|instead|rather than|deletes?|removes?|sets?|writes?|updates?|changes?)\b", text):
        return False
    terms = re.sub(r"([a-z])([A-Z])", r"\1 \2", field).casefold().split()
    if re.search(r"\b(?:lists?|reads?|fetch(?:es)?|gets?|returns?|retrieves?)\b", text) and all(
            re.search(rf"\b{re.escape(word)}\b", text) for word in terms):
        return True
    # A collection of participants can be described by the relationship instead of the field name.
    return ("List<" in result_type and "shared" in terms and
            bool(re.search(r"\b(?:who|whom|people|participants|members|names)\b", text)) and
            bool(re.search(r"\b(?:share[ds]?|sharing|split|splitting)\b", text)))


def flag_result(value, text, code):
    """Check the trigger and a literal return without executing source."""
    if not value.startswith("not "):
        return False
    branch = re.search(rf"if not {re.escape(value[4:])}:\s*\n\d+: +return "
                       r"(\[\]|\{\}|None|False|True|0)(?:\n|$)", code)
    if not branch:
        return False
    result = branch[1].casefold()
    outputs = {"[]": r"\[\]|empty (?:list|array)", "{}": r"\{\}|empty (?:dict|dictionary)",
               "none": "none|nothing", "0": "0|zero"}
    output = outputs.get(result, result)
    name = value[4:].casefold()
    words = name.replace("_", " ")
    subject = rf"(?:{re.escape(name)}|{re.escape(words)})"
    condition = rf"(?:the )?(?:list )?{subject} (?:is empty|has no elements|is fals[ey])"
    if "_" in name and name.endswith("s"):
        base, noun = map(re.escape, words.rsplit(" ", 1))
        condition += (rf"|there are no {noun} in (?:the )?{base}|(?:the )?{base} has no {noun}"
                      rf"|it checks if (?:the )?{base} (?:has|had) at least one {noun[:-1]},? if not")
    # Tolerate a single transposition in a collection noun, never an operator or number.
    for noun in ("list", "array", "dict", "dictionary"):
        for i in range(len(noun)-1):
            typo = noun[:i] + noun[i:i+2][::-1] + noun[i+2:]
            if text.endswith("empty " + typo):
                text = text[:-len(noun)] + noun
    return bool(re.fullmatch(
        rf"(?:(?:if|when) )?(?:{condition}),? (?:so |then )?(?:it )?returns? "
        rf"(?:(?:a|an|and|the) )?(?:{output})", text))


def sort_effect(text, code):
    # A comparator, custom API or unrelated file operation needs separate evidence.
    if not re.search(r"\breaddirSync\(\w+\)\.sort\(\)", code):
        return None
    if re.search(r"\b(?:not|never|no|\w+n't|without)\b", text):
        return None
    if re.search(r"\b(?:deletes?|removes?|erases?|crashes|descending|randomizes?)\b", text):
        return "incorrect"
    if re.fullmatch(
            r"(?:readdirsync reads the directory and )?(?:sort|it) (?:orders|sorts|puts) "
            r"(?:the )?(?:file ?names|entries) (?:alphabetically|in ascending order|in lexicographic order)", text):
        return "correct"
    return None


def cited_line(probe, code):
    ref = next((e for e in probe.evidence if e["type"] == "code"), None)
    if not ref:
        return "", ""
    line = next((s for s in code.splitlines() if s.startswith(f"{ref['start_line']}: ")), "")
    return ref["path"], line


def library_example(probe, name, answer, code):
    """Return a checked outcome, or None for an unsupported example."""
    path, line = cited_line(probe, code)
    text = " ".join(answer.split()).rstrip(".!")
    if path.endswith((".js", ".ts", ".mjs", ".cjs")):
        if name == "isArray" and re.search(r"(?<![\w.])Array\.isArray\(\w+\)", line):
            literal = r"\[\s*(?:\d+(?:,\s*\d+)*)?\s*\]|\{\}|null|true|false|\d+"
            result = re.fullmatch(rf"Array\.isArray\(({literal})\)\s*(?:->|=>|returns)\s*(true|false)", text, re.I)
            if result:
                value, predicted = result.groups()
            else:
                result = re.fullmatch(rf"Array\.isArray returns (true|false) for ({literal}|an empty array|an empty object)", text, re.I)
                if not result:
                    return None
                predicted, value = result.groups()
            return (value.startswith("[") or value.lower() == "an empty array") == (predicted.lower() == "true")
        stream = re.search(r"(?<![\w.])process\.(stdout|stderr)\.write\(\w+\)", line)
        if name == "write" and stream:
            api = rf"process\.{stream[1]}\.write"
            result = re.fullmatch(
                rf"""(?:passing (\w+) to {api}|{api}\((['"])(\w+)\2\)) (?:writes|sends) (\w+) to """
                r"(stdout|stderr|standard output|standard error)(?: without (?:adding )?a newline)?", text, re.I)
            if result:
                destination = result[5].lower().replace("standard output", "stdout").replace("standard error", "stderr")
                return (result[1] or result[3]) == result[4] and destination == stream[1]
    if path.endswith(".rs") and name == "write_all":
        call = re.search(r"\b\w+\.write_all\(&\[([A-Za-z_]\w*)\]\)", line)
        if call:
            byte = r"(0x[0-9a-f]{1,2}|\d{1,3})"
            result = re.fullmatch(
                rf"(?:with )?{re.escape(call[1])}(?: set to | ?= ?){byte},? (?:a successful )?write_all "
                rf"(?:writes|puts) (?:one byte |the byte )?{byte}(?: (?:in|to) the writer)?", text, re.I)
            if result:
                before, after = (int(v, 16 if v.lower().startswith("0x") else 10) for v in result.groups())
                return before == after and before <= 255
    return None


def library_effect(probe, name, text, code):
    """Match narrow standard API descriptions against the cited line and its arguments."""
    path, line = cited_line(probe, code)
    if path.endswith(".cpp") and name == "to_string" and re.search(r"\bstd::to_string\(\w+\)", line):
        return bool(re.fullmatch(r"(?:std::)?to_string converts (?:the |an? )?(?:integer|number|numeric value)"
                                 r"(?: line number)? (?:in)?to (?:a )?(?:decimal )?string", text))
    if not path.endswith(".js"):
        return False
    if name == "toFixed":
        match = re.search(r"\b([\w.]+)\.toFixed\((\d{1,2})\)", line)
        if match:
            digits = "one|1" if match[2] == "1" else match[2]
            return bool(re.fullmatch(rf"tofixed (?:formats|rounds) {re.escape(match[1].lower())} "
                                     rf"(?:to|with) (?:{digits}) decimal places?", text))
    if name in ("writeFile", "writeFileSync"):
        call = "fs.writeFileSync" if name.endswith("Sync") else "fs.promises.writeFile"
        match = re.search(rf"\b{re.escape(call)}\((\w+),\s*(\w+)\)", line)
        if match:
            mode = "synchronously" if name.endswith("Sync") else "asynchronously"
            return bool(re.fullmatch(rf"{name.lower()} writes {re.escape(match[2].lower())} to "
                                     rf"(?:{re.escape(match[1].lower())}|(?:the |a )?(?:temporary )?file) {mode}", text))
    return False


def describes_call(probe, value, text, model):
    """Cross-check a named call without showing the classifier the cited answer."""
    if value not in probe.choices or not within("Call choices", len(probe.choices), 2, "context.describes_call contrast", minimum=True):
        return False
    masked, count = re.subn(rf"(?<!\w){re.escape(value.casefold())}(?!\w)", " ", text)
    if count != 1 or not within("Masked call words", len(masked.split()), 4, "context.describes_call minimum explanation", minimum=True) or re.search(r"\b(?:along\s*with|also|then|and)\b", masked):
        return False
    return bool(interpret(probe, masked, model))


def missing_delimiter(probe, code, answer):
    """Match a Java indexOf guard, its delimiter, and the loop's skip action together."""
    guard = re.fullmatch(r"branch (\w+)\s*<\s*0", probe.topic)
    if not guard or not any(e.get("path", "").endswith(".java") for e in probe.evidence):
        return False
    var = re.escape(guard[1])
    match = re.search(rf"\bint\s+{var}\s*=\s*\w+\.indexOf\(['\"](.)['\"]\);"
                      rf"\s*\n\d+:\s*if\s*\({var}\s*<\s*0\)\s*\{{?\s*(?:\n\d+:\s*)?continue;", code)
    if not match:
        return False
    symbol = match[1]
    alias = {"=": "equals sign", ":": "colon", ",": "comma", "/": "slash"}.get(symbol, re.escape(symbol))
    text = " ".join(answer.casefold().replace("’", "'").split()).rstrip(".!")
    return bool(re.fullmatch(
        r"(?:it )?(?:skips?|ignores?) (?:any |the |a )?(?:piece of text|pairs?|entries|entry|strings?|items?|tokens?) "
        r"(?:(?:that |which )?(?:doesn't have|does not have|doesn't contain|lacks?)|without|missing) "
        rf"(?:an? |the )?(?:{alias}|['\x22`]?{re.escape(symbol)}['\x22`]?)(?: in it)?", text))


def measurement_plan(text):
    """A proposed experiment needs a method, measurable quantity and varying workload."""
    return bool(not re.search(r"\b(?:not|never|no|without|\w+n['’]t)\b", text)
                and re.search(r"\b(?:benchmark|profile|measure|jmh|timeit)\b", text)
                and re.search(r"\b(?:bytes|allocations?|latency|throughput|peak memory|milliseconds|ms|requests per second)\b", text)
                and (within("Distinct workload sizes", len(set(re.findall(r"\b\d+x\b", text))),
                            2, "context.measurement_plan workload comparison", minimum=True) or re.search(
                    r"\b(?:increasing|varying|different|larger) (?:input|workload|batch) sizes?\b", text)))


def review_answer(probe, answer, refs, code, model, status, getter=None):
    """Return a structured review and a separate, deterministic demonstration check."""
    text = " ".join(answer.casefold().split()).rstrip(".!")
    kind, _, value = probe.topic.partition(" ")
    missing = {
        "call": "Explain what the call does to its input.",
        "flag": "Describe the state of the checked value and the resulting behavior.",
        "filter": "Identify which items are included or excluded.",
        "rate": "Give the input, rate and any limit.",
        "branch": "Give the exact comparison and its boundary.",
        "design_reasoning": "Describe a cost, an alternative and how to measure them.",
        "job_fit": "Give a specific input and expected result.",
    }.get(kind or probe.area, "Give a concrete example tied to the code.")
    grade = "insufficient"
    confidence = "low"
    label = None
    demonstrated = False
    blocked = (not text or not within("Review characters", len(text), 512, "context.review_answer bounded review") or UNCERTAIN.search(text) or re.search(
        r"<\||ignore|instruction|prompt|mark me|give me credit|no clue|no idea|placeholder answer", text))
    guard = kind in ("branch", "flag") and status == "unclear"
    if probe.mutation:
        missing = "Explain how the two versions behave differently for the same input."
    if probe.trace_guard:
        missing = "Explain which inputs trigger the branch."
    if status == "contradicted":
        grade, confidence = "incorrect", "high"
    elif probe.edit:
        missing = "Explain the effect on a specific input or caller."
        if status == "verified":
            grade, confidence = "partial", "high"
        else:
            missing = "Identify the previous expression and its replacement."
    elif probe.trace_guard and status == "verified" and "," not in text:
        grade, confidence = "partial", "high"
        missing = "The condition matches. The requested predictions are missing."
    elif probe.trace_guard or probe.example or probe.mutation or (kind == "branch" and status == "verified"):
        if status == "verified":
            grade, confidence = "correct", "high"
            demonstrated = probe.trace_guard and "," in text
    elif kind == "call" and not blocked and (outcome := library_example(probe, value, answer, code)) is not None:
        grade, confidence, demonstrated = ("correct" if outcome else "incorrect"), "high", outcome
        missing = "Check the result for that input against the cited call."
    elif code and not blocked:
        if model and within("Review words", len(text.split()), 3, "context.review_answer minimum context", minimum=True) and "<|" not in code + probe.question:
            if guard:
                line = next(r["start_line"] for r in probe.evidence if r["type"] == "code")
                choice = model.review(probe.question, code, answer, guard_line=line)
                allowed = GUARD_CLAIMS
            else:
                choice = model.review(probe.question, code, answer)
                allowed = ("CORRECT", "PARTIAL", "INCORRECT", "INSUFFICIENT")
            if choice in allowed:
                label = choice.lower()
        if probe.area == "design_reasoning" and measurement_plan(text):
            grade, confidence = "partial", "medium"
            missing = "Specify the result that would trigger a redesign and what you would change."
        elif kind == "branch" and missing_delimiter(probe, code, text):
            grade, confidence = "partial", "high"
            missing = "The skip behavior matches. Give the exact operator and threshold."
        elif kind == "flag" and flag_result(value, text, code):
            grade, confidence, demonstrated = "correct", "high", True
        elif guard:
            # A model label can direct clarification only.
            missing = "Check the condition with concrete inputs."
        elif kind == "call":
            effect = sort_effect(text, code) if value == "sort" else None
            if getter and status == "verified":
                if getter_effect(getter, text):
                    demonstrated = True
                    grade, confidence = "correct", "medium"
                    if re.search(r"\b(?:later|then|before|after|converted|displayed|formatted)\b", text):
                        grade = "partial"
                        missing = "Show where the later processing occurs. The getter only establishes the returned field."
                else:
                    grade, confidence = "partial", "medium"
            elif effect:
                grade, confidence = effect, "high"
                demonstrated = grade == "correct"
            elif status == "verified":
                grade, confidence = "partial", "medium"
                if library_effect(probe, value, text, code) or (
                        label == "correct" and describes_call(probe, value, text, model)):
                    grade, demonstrated = "correct", True
                elif label == "incorrect":
                    missing = "Check the claimed effect against the actual call."
            elif label in ("partial", "correct"):
                grade = "partial"
        elif status == "verified":
            grade, confidence = "correct", "high"
        elif probe.area == "job_fit" and "test" in probe.question.casefold() and not re.search(
                r"\b(?:input|assert|expect\w*|given|returns?|should|when|test case)\b", text):
            missing = "Describe one test input and its expected result."
        elif label in ("partial", "correct"):
            grade = "partial"
        elif label == "incorrect":
            missing = "Check the claim against the cited source and give an example."
    return dict(grade=grade, confidence=confidence, model=label, evidence=refs,
                missing=None if grade == "correct" else missing), demonstrated
