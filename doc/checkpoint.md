# Asysment development checkpoint

The latest Kaggle-verified revision is `2730391` on `optimizations` (version 6).
The later test-assertion experiment failed review and is no longer in the tree.

## Latest (22 December 2026)
`optimizations` is pushed at `19036aa`. All 113 tests pass on Linux/WSL. On Windows, `tests.test_semantic` cannot import (Unix-only `resource`).

Added a claim check (`src/intelligence/absence.py`, `tests/test_claim_absence.py`). A resume term is marked contradicted only if it is absent from every non-doc file and commit, listed as unchecked in a README, and mentioned nowhere else in the README. The interviewer then asks where it is implemented.

Limits:
- On the six samples only candidate_04 is flagged (Kubernetes, JWT, Redis), and it prompted the idea. Recall is largely untested.
- Absence-only questions were removed after all three on other samples were wrong. Those samples are therefore no longer unseen.
- An implementation that never uses the name, plus a stale to-do, would be flagged.
- The T4 benchmarks predate this change.

Next:
1. Replace trivia questions (call lookup, integer threshold, "input grew tenfold") with questions from commit history. Write synthetic tests first and freeze before running the samples.
2. Test answer scoring with strong, brief, reader-only and injection answers. Check design_reasoning coverage.
3. Compare a local model with rules mode for judging answers.

Guard against overfitting throughout. `RESEARCH.md` and `SOLUTION.md` are written by the participant only.

History-based question (`src/intelligence/rework.py`): replaces the "tenfold" design question when a surviving commit reworked a logic line. Commit messages are not used. 119 tests pass. The filter was tightened twice after seeing sample output, so those samples are not independent evidence, and some picks are still routine loops.

Open: in rules mode, open design answers are almost always graded "unclear", so `design_reasoning` stays blank. Item 1 is partly done; answer grading (items 2 and 3) is next.

The sections below are older.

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
