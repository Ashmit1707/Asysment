"""Replay the six spent projects with a rules interviewer and cached candidate answers."""
import csv
import json
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.unseen import ROOT, evaluate, parameters
from tools.unseen_candidate import PROFILES, git
from main import Interviewer

DATA = ROOT / "doc/benchmarks/fresh-a3e6bf7"


def control(params, ref, claim, case):
    system = Interviewer()
    system.start(**params)

    def say(answer):
        system.asked(system.suggest()["question"])
        system.record(answer)
        return system.turns[-1]["status"]

    while system.suggest()["area"] == "ownership":
        status = say("I studied this code." if case == "no_claim" else claim)
    question = system.suggest()
    source = question["evidence"][0]
    assert question["area"] == "understanding"
    assert (source["path"], source["start_line"]) == (ref["path"], int(ref["line"]))
    first = say(ref["direct" if case == "no_claim" else case])
    follow = system.suggest()["question"]
    example = ""
    if case != "wrong" and (follow.endswith("does this branch run?") or
                            ("input" in follow and ref["example"] not in ("yes", "no"))):
        example = say(ref["example"])
    report = system.report()
    return [ref["repo"], case, status, first, example, report["verdict"],
            report["skills"]["understanding"]["level"]]


def run(lab, output):
    output.mkdir(exist_ok=False)
    with TemporaryDirectory() as tmp, (DATA / "reference.csv").open() as refs, \
            (output / "simulated.csv").open("x", newline="") as full, \
            (output / "controls.csv").open("x", newline="") as short:
        answers = json.loads((DATA.parent / "baseline-634c501/answers.json").read_text())
        for key, text in answers.items():
            assert len(key) == 64 and all(c in "0123456789abcdef" for c in key)
            (Path(tmp) / key).write_text(text)
        interviews = csv.writer(full, lineterminator="\n")
        controls = csv.writer(short, lineterminator="\n")
        interviews.writerow(["repo", "profile", "verdict", "ownership", "understanding", "design",
                             "missing_file", "turns", "first_technical_answer", "finding"])
        controls.writerow(["repo", "case", "claim", "first", "example", "verdict", "understanding"])
        manifest = (DATA / "repositories.txt").read_text().splitlines()
        for row, ref in zip(manifest, csv.DictReader(refs), strict=True):
            _, repo, _, sha = row.split()
            root = lab / repo
            assert repo == ref["repo"] and git(root, "rev-parse", "HEAD") == sha
            params = parameters(root, repo, tmp)
            for profile in PROFILES:
                result, trace = evaluate(root, None, Path(tmp), params, profile, "rules")
                first = next(t for t in trace if t["area"] == "understanding")
                interviews.writerow([repo, profile, result["verdict"], result["ownership"],
                                     result["understanding"], result["design_reasoning"], int(result["gap"]),
                                     len(trace), first["answer"], first["finding"]])
                if profile == "developer":
                    for case in ("direct", "conversational", "wrong", "no_claim"):
                        controls.writerow(control(params, ref, trace[0]["answer"], case))


if __name__ == "__main__":
    if os.environ.get("ASYSMENT_MODEL"):
        raise SystemExit("Unset ASYSMENT_MODEL for the rules baseline")
    run(Path(sys.argv[1]), Path(sys.argv[2]))
