# Corrected T4 development run

Kaggle private kernel version 4 on one Tesla T4 with the pinned offline model.
All 98 tests passed in 14.740 seconds. Both modes completed 84 interviews each.

| Measure | Prior baseline | Version 3 | Version 4 |
|---|---:|---:|---:|
| Developer ownership level 1 | 14/14 | 14/14 | 14/14 |
| Assisted ownership level 1 | 12/14 | 8/14 | 14/14 |
| Weak ownership level 1 | 12/14 | 8/14 | 14/14 |
| Fabricated artifact flagged | 14/14 | 14/14 | 14/14 |
| Author verdicts | 0/84 | 0/84 | 0/84 |

Ownership counts agree between rules and GPU in all three runs.
Version 4 records a file-level claim separately from a bound line claim.
In the behavioral controls, rules accepted 3/6 correct answers and Qwen
accepted 5/6. Neither accepted any of the six incorrect answers.
The maximum verification time was 0.7136 seconds with Qwen.

All development verdicts remain Inconclusive, including the genuine and
assisted developer simulations. These narrow controls establish the verifier
works on supported guards. They do not establish authorship recall on diverse
repositories. Keep rules as the default and preserve the sealed blind split.

See the three raw CSVs for the per-case results.
