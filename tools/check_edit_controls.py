"""Run the paired development answers only, keeping the first ownership turn fixed."""
import csv
from copy import deepcopy
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from tools.unseen import ROOT, Interviewer, git, parameters

DATA = ROOT / "doc/benchmarks/baseline-634c501"


def read(name):
    with (DATA / name).open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def run(lab):
    templates = {row["profile"]: row for row in read("profiles.csv")}
    pins = {repo: sha for _, repo, group, sha in
            (line.split() for line in (DATA / "repositories.txt").read_text().splitlines()) if group == "dev"}
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["repo", "match", "topic", "direct", "conversational", "reversed", "reader", "unrelated"])
    with TemporaryDirectory() as tmp:
        for row, phrasing in zip(read("development.csv"), read("phrasing.csv"), strict=True):
            repo = row["repo"]
            root = lab / repo
            assert repo == phrasing["repo"] and git(root, "rev-parse", "HEAD") == pins[repo]
            row["revision"] = row["revision"][:12]
            system = Interviewer()
            system.start(**parameters(root, repo, tmp))
            model = system.model
            system.model = None
            system.asked(system.suggest()["question"])
            system.record(templates["developer"]["ownership_answer"].format(**row))
            question = system.suggest()
            matched = question.get("area") == "understanding" and any(
                ref.get("path") == row["path"] and ref["start_line"] == int(row["line"])
                for ref in question["evidence"])
            answers = [templates["developer"]["change_answer"].format(**row), phrasing["conversational"],
                       templates["incorrect"]["change_answer"].format(**row),
                       templates["memorized"]["change_answer"].format(**row),
                       "I changed the order so that the whole thing ran faster."]
            results = []
            if matched:
                for answer in answers:
                    trial = deepcopy(system)
                    trial.model = model
                    trial.asked(question["question"])
                    trial.record(answer)
                    turn = trial.turns[-1]
                    results.append(turn["status"] if turn["status"] != "unclear" else turn["review"]["grade"])
                    assert trial.report()["verdict"] == "Inconclusive"
            writer.writerow([repo, matched, system.remaining[0].topic if matched else "", *(results or [""] * 5)])


if __name__ == "__main__":
    run(Path(sys.argv[1]))
