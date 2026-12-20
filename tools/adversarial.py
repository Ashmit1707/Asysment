"""Serial, scripted interviews against the organizer's shared job description."""
import csv
from itertools import product
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from main import Interviewer
from tools.check_briefs import KIT, Reference, load_candidate, prepare_run_folder, start_params, validate_transcript

# Fixed answers independent of the evaluator. Each tuple describes one source location.
CASES = {
    "tlawng-raft": ("7fca2758", "scripts/headless.js", "toFixed formats world.time with one decimal place.",
                    "It calls parseInt.", "toFixed(1) on 2 gives '2.0'"),
    "selfchat": ("57851cf9", "selfchat/repl.py", "line is falsy", "line is truthy", "an empty string enters the branch"),
    "campus-eats": ("70bf863c", "src/campuseats/http/ApiServer.java", "eq < 0", "eq >= 0", "zero skips the branch"),
    "splitkar": ("6cb692cb", "src/splitkar/Ledger.java", "getSharedBy returns the list of people sharing the expense.",
                 "It calls getPricePaise.", "two names give two iterations"),
    "parcel-tracker": ("fc97affd", "parceltrack/server.py", "length < 0", "length >= 0", "zero skips the branch"),
    "roomsplit": ("63176dbf", "roomsplit/cli.py", "payments is falsy", "payments is truthy", "an empty list enters the branch"),
    "jotter-api": ("fc665fa9", "jotter/app.py", "fields is falsy", "fields is truthy", "an empty dict enters the branch"),
    "logtally": ("d9726e14", "logtally/__main__.py", "skipped is truthy", "skipped is falsy", "zero skips the branch"),
    "sprint-board": ("d1c54275", "lib/store.js", "writeFile writes text to the temporary file asynchronously.",
                     "It calls readFile.", "writing abc leaves abc in the file"),
    "timetable-ics": ("17594f55", "cli.js", "writeFileSync writes ics to outFile synchronously.",
                      "It calls readFileSync.", "writing abc leaves abc in the file"),
    "emberkv": ("1e9faf21", "src/main.cpp", "argc == 3", "argc != 3", "three enters the branch"),
    "pagesim": ("6f9d8c92", "src/trace.cpp", "to_string converts the integer line number to a string.",
                "It calls stoi.", "12 becomes '12'"),
}
PROFILES = ("genuine", "assisted", "memorized", "fabricated", "weak", "incorrect")


def answer(profile, suggestion):
    sha, path, correct, wrong, example = CASES[suggestion["project"]]
    area, question = suggestion["area"], suggestion["question"]
    if area == "ownership":
        if profile in ("memorized", "incorrect"):
            return f"The project uses {path}. I studied its history."
        claim = f"I changed {path} in {sha}."
        if profile == "fabricated":
            return claim + " I also implemented imaginary_sync.py in that commit."
        if profile == "assisted":
            return "AI suggested the first draft. " + claim + " I checked that " + example + "."
        return claim
    if profile == "weak":
        return "I don't know how to explain that."
    if area == "understanding":
        if question.endswith(", does this branch run?"):
            return "yes" if "equals 3" in question or "falsy" in correct else "no"
        if path not in question and ": line " in question:
            return "I don't know."
        return wrong if profile == "incorrect" else correct
    if profile not in ("genuine", "assisted"):
        return "I would follow best practices."
    if area == "design_reasoning":
        return "I'd benchmark latency at 1x and 10x input sizes before changing the design."
    return f"In {path} given a test input I expect that {example}."


def interview(params, tmp, profile, respond=answer):
    system, calls = Interviewer(), []

    def call(method, **args):
        result = getattr(system, method)(**args)
        calls.append(dict(method=method, params=args, result=result))
        return result

    call("start", **params)
    while (s := call("suggest"))["question"]:
        call("asked", question=s["question"])
        call("record", candidate_answer=respond(profile, s))
    notes = call("notes")
    report = call("report")
    errors, warnings = validate_transcript({"calls": calls}, Reference(tmp))
    if errors or warnings:
        raise ValueError((errors, warnings))
    return report, len(notes["contradicted"])


def run():
    rows = []
    jd = {"path": str(KIT / "ranking/job_description.md")}
    for folder in sorted((KIT / "candidates").glob("candidate_??")):
        candidate = load_candidate(str(folder))
        with TemporaryDirectory() as tmp:
            data, _ = prepare_run_folder(candidate, tmp, jd["path"])
            params = start_params(candidate, data, "ai_only")
            reports = []
            for profile in PROFILES:
                report, conflicts = interview(params, tmp, profile)
                reports.append(dict(candidate=profile, report=report))
                rows.append(dict(candidate=folder.name, profile=profile, verdict=report["verdict"],
                                 authors=sum(p["verdict"] == "Author" for p in report["projects"]),
                                 flagged=sum("imaginary_sync.py" in p["reason"] for p in report["projects"]),
                                 contradictions=conflicts,
                                 **{k: v["level"] for k, v in report["skills"].items()}))
            ranking = Interviewer.rank(jd, reports)["ranking"]
            for row in rows[-6:]:
                row["rank"] = [r["candidate"] for r in ranking].index(row["profile"]) + 1
    assert len(rows) == 36
    return rows


def summarize(rows):
    for label, profiles, expected in (
        ("Missed authors", ("genuine", "assisted"), "Author"),
        ("False authors", ("memorized", "fabricated", "incorrect"), "Inconclusive"),
    ):
        group = [r for r in rows if r["profile"] in profiles]
        print(label, sum((r["verdict"] == "Author") != (expected == "Author") for r in group), "/", len(group))
    weak = [r for r in rows if r["profile"] == "weak"]
    print("Ownership without technical credit", sum(bool(r["ownership"]) and not r["understanding"]
                                                     for r in weak), "/", len(weak))
    for profile in PROFILES:
        group = [r for r in rows if r["profile"] == profile]
        print(profile, "Author", sum(r["verdict"] == "Author" for r in group),
              "projects", sum(r["authors"] for r in group), "flags", sum(r["flagged"] for r in group),
              "conflicts", sum(bool(r["contradictions"]) for r in group),
              "understanding", [r["understanding"] for r in group])
    pairs = [(a, b) for a, b in product(rows, repeat=2) if a["candidate"] == b["candidate"]
             and a["profile"] in PROFILES[:2] and b["profile"] in PROFILES[2:]]
    print("Strong ranked higher", sum(a["rank"] < b["rank"] for a, b in pairs), "/", len(pairs))


if __name__ == "__main__":
    results = run()
    with Path(sys.argv[1]).open("w", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=results[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(results)
    summarize(results)
