"""Replay the original v12 history rubric against frozen answer controls."""
import csv
from contextlib import contextmanager
from copy import deepcopy
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
from time import monotonic
from unittest.mock import patch

from main import Interviewer
from src.intelligence.rework import latest_rework
from tests.design_cases import CASES
from tests.test_claim_absence import repo


@contextmanager
def prepare(case, *, legacy=True, expect_rework=True):
    path = case["path"]
    root = repo({path: case["before"]}, {path: case["after"]})
    try:
        with TemporaryDirectory() as folder:
            resume = Path(folder) / "resume.txt"
            resume.write_text("Projects\nExample\nhttps://example.org/example\n- Worked on Example.\n")
            job = Path(folder) / "job.md"
            job.write_text("Required\n- Design reasoning\n")
            system = Interviewer()
            start_params = dict(resume=dict(text_path=str(resume)), job_description=dict(path=str(job)),
                                repos=[dict(name="Example", path=str(root), url="https://example.org/example")],
                                build_results=[dict(repo="Example", status="unknown")], mode="ai_only")
            if legacy:
                # The original controls exercise the v12 free-form grader for opaque edits.
                with patch("src.intelligence.claim_verification.latest_rework",
                           side_effect=lambda root, **_: latest_rework(root)):
                    system.start(**start_params)
            else:
                system.start(**start_params)
            # Isolate the generated history question from earlier technical or ownership credit.
            system.remaining = [p for p in system.probes if p.area == "design_reasoning"]
            probe, = system.remaining
            assert bool(probe.rework) == expect_rework
            if expect_rework:
                assert probe.evidence[0]["start_line"] == case["line"]
            yield system
    finally:
        shutil.rmtree(root)


def run():
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["case", "style", "mode", "expected", "level", "grade", "verdict", "seconds"])
    for case in CASES:
        with prepare(case) as prepared:
            classifier = prepared.model
            prepared.model = None
            modes = [("rules", None)]
            if classifier:
                modes.append(("gpu", classifier))
            for style, answer, expected in case["answers"]:
                for mode, model in modes:
                    system = deepcopy(prepared)
                    system.model = model
                    system.asked(system.suggest()["question"])
                    start = monotonic()
                    review = system.record(answer)["review"]
                    elapsed = monotonic() - start
                    report = system.report()
                    level = report["skills"]["design_reasoning"]["level"]
                    writer.writerow([case["id"], style, mode, expected, level, review["grade"],
                                     report["verdict"], round(elapsed, 4)])


if __name__ == "__main__":
    run()
