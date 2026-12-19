"""Run preparation against both sets of job descriptions without an interview."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from main import Interviewer
from tools.inspect_samples import KIT, load_candidate, prepare_run_folder, start_params, Reference
from harness.validate import validate_transcript


def check():
    briefs = {}
    for folder in sorted((KIT / "candidates").glob("candidate_*")):
        candidate = load_candidate(str(folder))
        for job in ("individual", "shared"):
            with TemporaryDirectory() as tmp:
                jd = str(KIT / "ranking/job_description.md") if job == "shared" else None
                data, _ = prepare_run_folder(candidate, tmp, jd)
                params = start_params(candidate, data)
                before = perf_counter()
                result = Interviewer().start(**params)
                elapsed = perf_counter() - before
                params["mode"] = "ai_only"
                if Interviewer().start(**params) != result:
                    raise AssertionError("Preparation changed on repeat")
                call = dict(method="start", params=params, result=result)
                errors, warnings = validate_transcript({"calls": [call]}, Reference(tmp))
                if errors or warnings:
                    raise AssertionError((folder, errors, warnings))
                key = folder.name + "-" + job
                print(key, round(elapsed, 3), result["summary"])
                briefs[key] = result
    return briefs


if __name__ == "__main__":
    results = check()
    if len(results) != 12:
        raise AssertionError("Expected six sample candidates and two job descriptions")
    (KIT / "briefs.json").write_text(json.dumps(results, indent=2))
