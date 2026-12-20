"""One-shot transfer check on synthetic Git repositories outside the organizer kit."""
import csv
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from main import Interviewer
from tests.fixture import fixture


CASES = [
    ("stock", ">=", 23, "at least 23", "yes"),
    ("depth", "<", 31, "less than 31", "no"),
    ("quota", ">", 77, "greater than 77", "no"),
    ("balance", "<=", 85, "at most 85", "yes"),
    ("remaining", "==", 41, "equal to 41", "yes"),
    ("attempts", "!=", 63, "anything but 63", "no"),
]


def run():
    for field, op, threshold, explanation, boundary in CASES:
        with TemporaryDirectory() as tmp:
            params, sha = fixture(tmp, f"{field} {op} {threshold}", parameter=field)
            claims = {
                "maintainer": f"I fixed the limit check in inventory.py ({sha[:12]}).",
                "attributed": f'Our lead wrote in the ticket, “I fixed inventory.py in {sha[:12]}.”',
                "observer": f"I traced inventory.py back to {sha[:12]} during code review.",
                "conflict": f"I changed inventory.py in {sha[:12]}.",
            }
            for profile, claim in claims.items():
                system = Interviewer()
                system.start(**params)
                while (s := system.suggest())["question"]:
                    question = s["question"]
                    if s["area"] == "ownership":
                        answer = claim
                    elif question.endswith(", does this branch run?"):
                        answer = boundary if profile != "conflict" else ("no" if boundary == "yes" else "yes")
                    elif s["area"] == "understanding" and field in question:
                        answer = f"{field} is {explanation}."
                    elif s["area"] == "design_reasoning":
                        answer = (f"Checking {field} early reduces wasted CPU time but costs flexibility "
                                  "because policy changes require a release.")
                    else:
                        answer = "I'd need to inspect that first."
                    system.asked(question)
                    system.record(answer)
                report = system.report()
                yield dict(guard=f"{field} {op} {threshold}", profile=profile,
                           expected="Author" if profile == "maintainer" else "Inconclusive",
                           verdict=report["verdict"], contradictions=len(system.notes()["contradicted"]),
                           design=report["skills"]["design_reasoning"]["level"])


if __name__ == "__main__":
    rows = list(run())
    assert len(rows) == 24
    with Path(sys.argv[1]).open("w", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print("Holdout verdicts matched", sum(r["expected"] == r["verdict"] for r in rows), "/", len(rows))
