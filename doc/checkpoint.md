# Asysment development checkpoint

The latest verified remote revision is `2730391` on `optimizations`. Kaggle
version 6 validated this revision. The working tree also contains a subsequent
experimental test-assertion verifier, which has not passed review.

## Evidence

- [Version 6 benchmark](benchmarks/effect-t4-v6/README.md) contains the 105
  passing tests and 168 paired development interviews. All measured scores,
  verdicts and rankings match the prior version 4 run.
- All 14 genuine, assisted and weak contributors receive ownership level 1
  in each mode. All 14 fabricated artifact claims are flagged. Every
  development verdict remains Inconclusive.
- On six positive and six negative behavioral controls, rules accepted 3/6
  positives and Qwen accepted 5/6. Both accepted 0/6 negatives. These narrow
  controls establish supported behavior only.
- Rules remain the default. The six blind repositories remain sealed.
- The last measured offline Docker build was a3e6bf7. Final Docker and
  organizer harness validation remain pending.

## Remaining work

| Session | Task | Completion check |
|---|---|---|
| 1 | Repair the test-backed verification experiment and improve independently grounded change responses | Ignore commented assertions, resolve the actual symbol, preserve case and literal type, cite tests, compare parent and current effects, abstain on opaque changes |
| 2 | Complete interview and ranking review | Check human overrides, early stopping, phrasing and name invariance, prompt injection, claim-scoped contradictions, mixed-verdict ranking, and the Claude/Gemini review checklist. Compare rules with Qwen on development cases, freeze the candidate |
| 3 | Run the sealed blind evaluation once | 36 interviews, independent reference labels, false authorship, false accusations, missed ownership, abstentions, technical and ranking agreement with denominators and ties |
| 4 | Validate and package | Clean checkout and offline Docker image, 12 organizer interviews in two modes, two rankings, read-only data and network disabled, one T4 latency/RAM/VRAM measurements |

The experiment currently accepts comments as assertions and case-folds
case-sensitive output strings. A current test expectation alone can support
technical understanding, but must not establish personal ownership. Ensure the
test evidence relates to the claimed change and both revisions before assigning
corroboration. The frozen simulator currently sees HEAD during follow-ups, a
limitation to address independently of evaluator scoring.

The original five-day calendar should be rescheduled around the submission
extension and available quota. Avoid tuning against the blind split. After its
evaluation, retire the split and use fresh data for subsequent scoring changes.

For participant writing, use the raw benchmark files and
`.local/heuristics-352ac9a.csv`. Write RESEARCH.md and SOLUTION.md personally
in accordance with organizer rules. Final target is 2,500 words per file.
