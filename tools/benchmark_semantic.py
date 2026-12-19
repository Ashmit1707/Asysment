"""Compare the existing evaluator, language rules and optional local model."""
import argparse
import json
import math
import resource
import subprocess
from time import perf_counter

from src.inference.local import configured
from src.interview.evaluation import evaluate
from src.interview.questions import Probe, prompt
from src.interview.semantic import interpret
from tests.semantic_cases import DEV, EVAL, CALLS, REVIEW


def memory():
    return int(subprocess.check_output(["nvidia-smi", "--query-gpu=memory.used",
        "--format=csv,noheader,nounits"], text=True).splitlines()[0])


def run(cases, mode, model):
    rows = []
    for topic, options, answer, expected in cases:
        ref = dict(type="code", repo="synthetic", path="example.py", start_line=1, end_line=1)
        probe = Probe("synthetic", "understanding", prompt(topic), "", (ref,), topic, choices=options)
        start = perf_counter()
        result = evaluate(probe, answer)
        if mode != "baseline" and result[0] == "unclear":
            result = interpret(probe, answer, model if mode in ("model", "hybrid") else None,
                               parser=mode != "model") or result
        duration = (perf_counter() - start) * 1000
        rows.append(dict(topic=topic, expected=expected, actual=result[0], ms=duration))
    return rows


def main():
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--dev", action="store_true")
    group.add_argument("--review", action="store_true")
    args = parser.parse_args()
    cases = [("branch " + g, (), a, y) for g, a, y in (DEV if args.dev else EVAL)]
    if args.review:
        cases = [("call " + target, tuple(sorted(names)), a, y) for names, target, a, y in REVIEW]
    elif not args.dev:
        cases.extend(("call " + target, tuple(sorted(names)), a, y) for names, target, a, y in CALLS)
    start = perf_counter()
    model = configured()
    out = {"load_seconds": perf_counter() - start, "modes": {}}
    for mode in (["baseline", "rules", "model", "hybrid"] if model else ["baseline", "rules"]):
        rows = run(cases, mode, model)
        repeat = run(cases, mode, model)
        times = sorted(r["ms"] for r in rows)
        out["modes"][mode] = dict(
            total=len(rows), correct=sum(r["expected"] == r["actual"] for r in rows),
            wrong_verifications=sum(r["actual"] == "verified" != r["expected"] for r in rows),
            wrong_contradictions=sum(r["actual"] == "contradicted" != r["expected"] for r in rows),
            disagreements=sum(a["actual"] != b["actual"] for a, b in zip(rows, repeat)),
            p95_ms=round(times[math.ceil(len(times)*.95)-1], 3), max_ms=round(max(times), 3),
            misses=[i for i, r in enumerate(rows) if r["actual"] != r["expected"]])
    out["peak_process_mib"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024)
    if model:
        out["gpu_used_mib_after_run"] = memory()
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
