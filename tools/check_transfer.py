"""Replay labeled first answers without using simulated identity as ground truth."""
import csv
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from main import Interviewer
from tools.unseen import MANIFEST, parameters
from tools.unseen_candidate import git


def replay():
    revisions = {repo: sha for _, repo, split, sha in
                 (line.split() for line in MANIFEST.read_text().splitlines()) if split == "dev"}
    with TemporaryDirectory() as tmp, open("doc/benchmarks/transfer/labels.csv") as labels:
        for row in csv.DictReader(labels):
            if row["expected"] == "invalid":
                continue
            repo = row["repo"]
            root = Path(os.environ["LAB"]) / repo
            assert git(root, "rev-parse", "HEAD") == revisions[repo]
            system = Interviewer()
            system.start(**parameters(root, repo, tmp))
            while (s := system.suggest())["area"] == "ownership":
                system.asked(s["question"])
                system.record("I reviewed the code.")
            ref = s["evidence"][0]
            assert s["area"] == "understanding" and ref["path"] == row["path"]
            assert ref["start_line"] == int(row["line"])
            system.asked(s["question"])
            system.record(row["answer"])
            yield repo, row["expected"], system.turns[-1]["status"]


if __name__ == "__main__":
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["repo", "expected", "actual"])
    writer.writerows(replay())
