"""Replay fixed, source-reviewed answers without consulting a generative candidate."""
import argparse
import csv
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from main import Interviewer
from tools.unseen import ROOT, parameters
from tools.unseen_candidate import git

DATA = ROOT / "doc/benchmarks/answer-controls"


def controls():
    with (DATA / "reference.csv").open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    references = {row["repo"]: row for row in rows}
    if len(references) != len(rows) or any(None in row or None in row.values() for row in rows):
        raise ValueError("Invalid reference rows")
    transcripts = {}
    with (DATA / "simulator.csv").open(newline="", encoding="utf-8") as stream:
        reader = csv.reader(stream)
        if next(reader) != ["repo", "question", "answer"]:
            raise ValueError("Unexpected simulator columns")
        for repo, question, answer in reader:
            responses = transcripts.setdefault(repo, {})
            if question in responses:
                raise ValueError(f"Duplicate question for {repo}")
            responses[question] = answer
    return references, transcripts


def boundary_question(row):
    if row["example"] not in ("yes", "no"):
        return None
    subject, *condition = row["direct"].split()
    value = "is an empty string" if condition[0] == "is" else f"equals {condition[-1]}"
    return f"If {subject} {value}, does this branch run?"


def scenarios(row, original):
    boundary = boundary_question(row)
    _, first, follow, *_ = original
    yield "simulator", original[first], original[follow]
    if boundary and follow.endswith(boundary):
        yield "repair_boundary", original[first], row["example"]
    yield "direct", row["direct"], row["example"]
    yield "conversational", row["conversational"], row["example"]
    yield "wrong", row["wrong"], None
    if boundary:
        yield "reverse_boundary", row["direct"], "no" if row["example"] == "yes" else "yes"
    yield "no_claim", row["direct"], row["example"]


def replay(params, row, original, case, answer, reply, *, adaptive=False):
    interview = Interviewer()
    interview.start(**params)

    def say(text):
        interview.asked(interview.suggest()["question"])
        interview.record(text)
        return interview.turns[-1]["status"]

    own, technical, follow_up, *_ = original
    claim = "I studied this code." if case == "no_claim" else original[own]
    if interview.suggest()["question"] != own:
        raise ValueError("Ownership question drift")
    while interview.suggest().get("area") == "ownership":
        say(claim)
    prompt = interview.suggest()
    location = (row["path"], int(row["line"]))
    if prompt.get("area") != "understanding" or prompt["question"] != technical or not any(
            r["type"] == "code" and (r["path"], r["start_line"]) == location for r in prompt["evidence"]):
        raise ValueError(f"Question drift at {location}")
    first = say(answer)
    follow = interview.suggest()["question"] or ""
    boundary = boundary_question(row)
    second = ""
    if case == "simulator" and adaptive and follow != follow_up:
        # Leave the new question for the exact-prompt replay loop below.
        pass
    elif case in ("simulator", "repair_boundary"):
        if follow != follow_up:
            raise ValueError(f"Simulator prompt changed for {row['repo']}")
        second = say(reply)
    elif reply and ((boundary and follow.endswith(boundary)) or (
            not boundary and interview.suggest().get("area") == "understanding"
            and "input" in follow.lower())):
        second = say(reply)
    early = interview.report()
    abstentions = 0
    while (question := interview.suggest()["question"]):
        if question not in original:
            abstentions += 1
        say(original.get(question, "I don't know."))
    if case == "simulator" and not adaptive and [t["probe"].question for t in interview.turns] != list(original):
        raise ValueError(f"Original interview drift for {row['repo']}")
    return (row["repo"], case, first, second, early["skills"]["understanding"]["level"],
            early["verdict"], interview.report()["verdict"], abstentions)


def run(lab, *, adaptive=False):
    dev = {repo: sha for _, repo, split, sha in
           (line.split() for line in (DATA.parent / "guard-audit/repositories.txt").read_text().splitlines())
           if split == "dev"}
    references, original = controls()
    if references.keys() != dev.keys() or original.keys() != dev.keys():
        raise ValueError("Both tables must match the development split exactly")
    with TemporaryDirectory() as tmp:
        for repo, sha in dev.items():
            root = lab / repo
            row = references[repo]
            if git(root, "rev-parse", "HEAD") != sha or git(root, "status", "--porcelain"):
                raise ValueError(f"Expected a clean checkout of {repo} at {sha}")
            source = (root / row["path"]).read_text(encoding="utf-8").splitlines()
            if source[int(row["line"]) - 1].strip() != row["source"]:
                raise ValueError(f"Source mismatch for {repo}")
            for scenario in scenarios(row, original[repo]):
                yield replay(parameters(root, repo, tmp), row, original[repo], *scenario, adaptive=adaptive)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lab", type=Path, help="Directory containing pinned owner/repository checkouts")
    parser.add_argument("--adaptive", action="store_true", help="Abstain on new follow-ups after the first technical question")
    args = parser.parse_args()
    os.environ.pop("ASYSMENT_MODEL", None)
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["repo", "case", "first", "follow_up", "early_understanding",
                     "early_verdict", "final_verdict", "unseen_prompts"])
    writer.writerows(run(args.lab, adaptive=args.adaptive))
