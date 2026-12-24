"""Paired development interviews using frozen claims and cached source-only follow-ups."""
import csv
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from src.inference.local import load
from tools.check_edit_controls import DATA, read
from tools.unseen import Interviewer, parameters
from tools.unseen_candidate import PROFILES, git, respond


def interview(system, root, cache, model, case, claim, profile):
    trace = []
    matched = None
    while (question := system.suggest())["question"]:
        assert len(trace) < 10
        public = {key: question[key] for key in ("question", "area")}
        public["evidence"] = [r for r in question["evidence"] if r["type"] == "code"]
        location = any(r["path"] == case["path"] and r["start_line"] == int(case["line"])
                       for r in public["evidence"])
        if public["area"] == "ownership":
            answer = claim["ownership_answer"]
        elif public["area"] == "understanding" and location and matched is None:
            answer = claim["change_answer"]
            matched = len(trace)
        else:
            probe = system.remaining[0]
            answer = respond(root, model, cache, profile, public, rework=None if probe.retry else probe.rework)
        system.asked(public["question"])
        result = system.record(answer)
        trace.append(dict(**public, answer=answer, assessment=result["assessment"],
                          finding=system.turns[-1]["status"]))
    report = system.report()
    blob = json.dumps(dict(trace=trace, report=report), sort_keys=True).encode()
    digest = hashlib.sha256(blob).hexdigest()
    (cache / (digest + ".json")).write_bytes(blob)
    missing = "billing_export_" + case["revision"][:8]
    return report, dict(verdict=report["verdict"], turns=len(trace),
                        change=trace[matched]["finding"] if matched is not None else "unasked",
                        gap=int(missing in report["projects"][0]["reason"]),
                        **{k: v["level"] for k, v in report["skills"].items()}, trace=digest)


def run(lab, output):
    pins = {repo: sha for _, repo, group, sha in
            (line.split() for line in (DATA / "repositories.txt").read_text().splitlines()) if group == "dev"}
    source = lab / "dev-answers.csv"
    if hashlib.sha256(source.read_bytes()).hexdigest() != "61aaef83ceedda970a00975fd2792becd322ce1998ab995235a834ca8ef630a0":
        raise ValueError("Development answers differ from the frozen set")
    with source.open(encoding="utf-8") as stream:
        claims = {(r["repo"], r["profile"]): r for r in csv.DictReader(stream)}
    cache = lab / "development-responses"
    cache.mkdir(exist_ok=True)
    simulator = load(os.getenv("ASYSMENT_SIMULATOR_MODEL"))
    with TemporaryDirectory() as tmp, output.open("x", newline="") as stream:
        writer = None
        for case in read("development.csv"):
            repo = case["repo"]
            root = lab / repo
            assert git(root, "rev-parse", "HEAD") == pins[repo] and not git(root, "status", "--porcelain")
            params = parameters(root, repo, tmp)
            prepared = Interviewer()
            prepared.start(**params)
            classifier = prepared.model
            if classifier is None:
                raise RuntimeError("Set ASYSMENT_MODEL for candidate simulation")
            prepared.model = None
            for mode in ("rules", "gpu"):
                reports, rows = [], {}
                for profile in PROFILES:
                    system = deepcopy(prepared)
                    if mode == "gpu":
                        system.model = classifier
                    report, row = interview(system, root, cache, (simulator or classifier).model, case,
                                            claims[repo, profile], profile)
                    reports.append(dict(candidate=profile, report=report))
                    rows[profile] = row
                job = params["job_description"]
                ranked = Interviewer.rank(job, reports)["ranking"]
                by_name = {entry["candidate"]: entry for entry in reports}
                group_rank = 1
                for position, entry in enumerate(ranked, 1):
                    profile = entry["candidate"]
                    if position > 1:
                        previous = ranked[position - 2]["candidate"]
                        pair = Interviewer.rank(job, [by_name[previous], by_name[profile]])["ranking"]
                        if "Equal evidence" not in pair[0]["reason"]:
                            group_rank = position
                    row = dict(repo=repo, mode=mode, profile=profile, rank=position,
                               group_rank=group_rank, **rows[profile])
                    if writer is None:
                        writer = csv.DictWriter(stream, fieldnames=row, lineterminator="\n")
                        writer.writeheader()
                    writer.writerow(row)
                stream.flush()
            print(repo, flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]))
