# Multi-language verifier T4 development run

Kaggle private kernel `ashmit1707/asysment-development-t4` version 6.
Validated revision `2730391`, one exposed Tesla T4 and pinned local Qwen.

| Measure | Version 4 | Version 6 |
|---|---:|---:|
| Unit tests | 98/98 | 105/105 |
| Unit test time (seconds) | 14.740 | 15.739 |
| Rules correct controls accepted | 3/6 | 3/6 |
| Qwen correct controls accepted | 5/6 | 5/6 |
| Incorrect controls accepted, each mode | 0/6 | 0/6 |
| Slowest Qwen behavioral control (seconds) | 0.7136 | 0.6738 |
| Genuine ownership level 1, each mode | 14/14 | 14/14 |
| Assisted ownership level 1, each mode | 14/14 | 14/14 |
| Weak ownership level 1, each mode | 14/14 | 14/14 |
| Fabricated claims flagged, each mode | 14/14 | 14/14 |
| Author verdicts, each mode | 0/84 | 0/84 |

The 168 matching rows were compared against
`../effect-t4-corrected/paired.csv`. Verdict, ownership, understanding,
design reasoning, rank, group rank, missing artifact flag and change finding
all had zero changes. The broader supported patterns passed focused tests,
but the full development suite shows no improvement in authorship recall.
This is a development regression result, not a blind generalization result.

Raw files: `paired.csv`, `edits.csv`, `effect-controls.csv`. Original
downloaded log and raw outputs are retained in `.local/kaggle-t4-v6/`.
The uncommitted test-assertion experiment was started after this run and is
not covered by these results.
