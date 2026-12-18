#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")/starter-kit"
out=$(mktemp -d)
echo "Run files: $out"
example=examples/docker/copilot.py:MinimalCopilot
for mode in copilot ai_only; do
  for candidate in candidates/candidate_??; do
    run="$out/$mode-$(basename "$candidate")"
    python3 -m harness run --class "$example" --candidate "$candidate" --mode "$mode" --job-description ranking/job_description.md --script examples/scripts/demo_script.json --out "$run" > "$run.log" || { tail -25 "$run.log"; exit 1; }
    echo "Passed $mode $candidate"
  done
done
python3 -m harness rank --class "$example" --runs "$out"/copilot-candidate_?? --out "$out/ranking"
