"""One paired evaluation per profile. No candidate code runs."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from main import Interviewer
from src.inference.local import configured
from tools.unseen_candidate import PROFILES, git, respond

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "doc/benchmarks/unseen/repositories.txt"


def parameters(root, repo, tmp):
    url = "https://github.com/" + repo
    resume = Path(tmp) / "resume.txt"
    resume.write_text(f"Projects\n{root.name}\n{url}\n- Contributed to implementation and maintenance.\n")
    return dict(resume={"text_path": str(resume)}, repos=[dict(path=str(root), name=root.name, url=url)],
                job_description={"path": str(ROOT / "starter-kit/ranking/job_description.md")},
                build_results=[dict(repo=root.name, status="unknown")], mode="ai_only")


def evaluate(root, model, cache, params, profile, mode):
    system = Interviewer()
    system.start(**params)
    if mode == "rules":
        system.model = None
    trace = []
    while (s := system.suggest())["question"]:
        assert len(trace) < 10
        public = {key: s[key] for key in ("question", "area")}
        public["evidence"] = [e for e in s["evidence"] if e["type"] == "code"]
        answer = respond(root, model, cache, profile, public)
        system.asked(s["question"])
        result = system.record(answer)
        trace.append(dict(**public, answer=answer, assessment=result["assessment"],
                          finding=system.turns[-1]["status"]))
    report = system.report()
    notes = system.notes()
    return dict(mode=mode, profile=profile, verdict=report["verdict"], turns=len(trace),
                questions=sum(t["area"] == "understanding" for t in trace),
                conflicts=len(notes["contradicted"]), gap="task_dispatcher_v9.py" in report["projects"][0]["reason"],
                **{k: v["level"] for k, v in report["skills"].items()}), trace


def run(split, output, manifest=MANIFEST):
    lab = Path(os.environ["LAB"])
    cache = lab / "responses"
    cache.mkdir(exist_ok=True)
    classifier = configured()
    if not classifier:
        raise RuntimeError("Set ASYSMENT_MODEL for the simulator and GPU comparison")
    entries = [line.split() for line in manifest.read_text().splitlines() if line.split()[2] == split]
    assert len(entries) == (14 if split == "dev" else 6)
    with output.open("x", newline="") as stream, TemporaryDirectory() as tmp:
        writer = None
        for language, repo, _, commit in entries:
            root = lab / repo
            assert git(root, "rev-parse", "HEAD") == commit and not git(root, "status", "--porcelain")
            params = parameters(root, repo, tmp)
            for profile in PROFILES:
                for mode in ("rules", "gpu"):
                    result, trace = evaluate(root, classifier.model, cache, params, profile, mode)
                    blob = json.dumps(trace, ensure_ascii=False, sort_keys=True).encode()
                    digest = hashlib.sha256(blob).hexdigest()
                    (cache / (digest + ".json")).write_bytes(blob)
                    row = dict(repo=repo, language=language, **result, trace=digest)
                    if writer is None:
                        writer = csv.DictWriter(stream, fieldnames=row, lineterminator="\n")
                        writer.writeheader()
                    writer.writerow(row)
                    stream.flush()
            print(repo, "complete", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("split", choices=["dev", "blind"])
    parser.add_argument("output", type=Path)
    parser.add_argument("--manifest", type=Path, default=MANIFEST)
    args = parser.parse_args()
    run(args.split, args.output, args.manifest)
