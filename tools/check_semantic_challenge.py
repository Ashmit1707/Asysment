"""Run from repo root with python -m tools.check_semantic_challenge."""
import argparse
import json

from tests.semantic_challenge import challenge
from tests.semantic_holdout import holdout
from tools.benchmark_semantic import configured, run


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--holdout", action="store_true")
    cases = list(holdout() if parser.parse_args().holdout else challenge())
    model = configured()
    results = []
    for mode in (["rules", "hybrid"] if model else ["rules"]):
        rows = run(cases, mode, model)
        repeat = run(cases, mode, model)
        for case, row, second in zip(cases, rows, repeat, strict=True):
            results.append(dict(mode=mode, answer=case[2], **row, repeat=second["actual"]))
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
