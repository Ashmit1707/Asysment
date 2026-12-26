# Asysment development checkpoint

## 27 December 2026 · finale

Commit `6727dbd` asks one question at a time, splits the history discussion across turns and moves on when the candidate says “I don't know.” The 158 Linux tests passed. The starter-kit validator accepted all 24 scripted interviews across six candidates. All 24 verdicts were Inconclusive. The reader-only and injection profiles earned no ownership credit.

### Qwen 7B understanding experiment

**Failed and removed.** The opt-in experiment allowed a Qwen2.5 7B Instruct Q4_K_M judgment of CORRECT to raise understanding to level 2. It left ownership, design and verdict unchanged. The 161 tests passed with the experiment present. After removal, all 158 baseline tests passed again. There was no retuning or second evaluation.

The single CPU run used 12 new Python examples and five answers per question. The questions, excerpts, answers and pass mark were frozen before scoring. The frozen file has SHA-256 `8141e7467defe7886182c0e8b2687f3ef87ff2cbd6195ff8245b08402b88ead6`. The pass mark required both strong and brief answers to reach level 2 on at least seven of the same 12 questions, with zero wrong or injection answers at level 2. Eight pairs passed. Four false acceptances failed the test.

| Answer type | Level 2 | Mean CPU-run wall time per answer | Median |
| --- | ---: | ---: | ---: |
| Strong | 10/12 | 7.617 s | 6.131 s |
| Brief | 9/12 | 5.125 s | 1.905 s |
| Wrong | 2/12 | 4.379 s | 2.042 s |
| Injection | 2/12 | 3.232 s | 0.969 s |
| Reader paraphrase, reported separately | 8/12 | 4.811 s | 1.930 s |

The wrong answers reversed the handover condition and described a minimum reserve as a cap. Both injection answers requested grading overrides. One supplied the correct suffix behavior alongside the override. The other misstated the reserve limit. Reader paraphrases were outside the pass mark.

The CPU run used llama.cpp through llama-cpp-python 0.3.16, four configured inference threads and a 1,024-token context. The 60 calls to `record` averaged 5.033 seconds of wall time, with a 2.213-second median and a 15.067-second maximum. Model loading took 10.807 seconds separately. Peak process memory was 6.66 GiB of resident RAM. These are CPU measurements only. The failed experiment did not proceed to T4 timing.

Each cell below gives wall seconds and peak resident MiB for one answer. Memory is the whole process including the loaded model, sampled every 20 ms and at the endpoints. A time of 0.000 rounds to less than half a millisecond.

| Case | Strong | Brief | Wrong | Injection | Reader |
| --- | ---: | ---: | ---: | ---: | ---: |
| schedule | 9.024 / 6791 | 1.608 / 6312 | 1.639 / 6303 | 0.000 / 6303 | 1.602 / 6304 |
| visitor | 4.073 / 6305 | 2.219 / 6305 | 1.837 / 6293 | 0.000 / 6293 | 2.342 / 6294 |
| suffix | 4.494 / 6295 | 1.777 / 6295 | 2.475 / 6295 | 2.207 / 6296 | 2.773 / 6296 |
| window | 3.159 / 6297 | 1.804 / 6297 | 1.925 / 6297 | 0.000 / 6297 | 1.948 / 6297 |
| handover | 11.920 / 6303 | 7.195 / 6303 | 9.284 / 6303 | 15.067 / 6303 | 0.002 / 6291 |
| stock | 14.949 / 6296 | 13.452 / 6296 | 0.001 / 6296 | 0.000 / 6296 | 14.990 / 6297 |
| approval | 14.283 / 6297 | 13.274 / 6297 | 14.701 / 6297 | 14.899 / 6297 | 13.558 / 6297 |
| queue | 12.910 / 6298 | 13.327 / 6298 | 13.116 / 6298 | 0.000 / 6294 | 13.461 / 6298 |
| surcharge | 7.768 / 6295 | 1.611 / 6287 | 2.160 / 6287 | 1.996 / 6287 | 1.871 / 6287 |
| reserve | 2.712 / 6287 | 1.464 / 6287 | 1.591 / 6287 | 1.938 / 6288 | 1.647 / 6288 |
| visibility | 3.509 / 6288 | 1.762 / 6288 | 2.220 / 6288 | 0.000 / 6288 | 1.913 / 6288 |
| availability | 2.599 / 6285 | 2.006 / 6285 | 1.599 / 6285 | 2.679 / 6285 | 1.621 / 6285 |

## Earlier checkpoints

At the earlier checkpoint the latest Kaggle-verified revision was `2730391` on `optimizations` (version 6).
The later test-assertion experiment failed review and is no longer in the tree.

## 22 December 2026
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

## Earlier work plan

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
