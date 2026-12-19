#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")/../starter-kit"
out=$(mktemp -d)
echo "Run files: $out"
entry="python3 ../main.py"
for mode in copilot ai_only; do
  for candidate in candidates/candidate_??; do
    run="$out/$mode-$(basename "$candidate")"
    python3 -m harness run --cmd "$entry" --candidate "$candidate" --mode "$mode" --job-description ranking/job_description.md --script examples/scripts/demo_script.json --out "$run" > "$run.log" || { tail -25 "$run.log"; exit 1; }
    echo "Passed $mode $candidate"
  done
  python3 -m harness rank --cmd "$entry" --runs "$out"/"$mode"-candidate_?? --out "$out/$mode-ranking"
done
