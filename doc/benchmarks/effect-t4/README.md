# T4 edit verification development run

Private Kaggle kernel version 3, one Tesla T4, pinned offline Qwen 2.5 1.5B.
Source based on 07a3f5a plus the uncommitted edit verifier and rename tracking.
The kernel completed all 168 interviews and 96 unit tests. The test suite took
14.276 seconds. The Kaggle log ends at approximately 161 seconds after startup.

| Measure | Rules | Qwen |
|---|---:|---:|
| Correct behavioral controls accepted | 3/6 | 5/6 |
| Incorrect behavioral controls accepted | 0/6 | 0/6 |
| Conversational behavioral controls accepted | 0/3 | 2/3 |
| Slowest behavioral control (seconds) | 0.0007 | 0.6961 |
| Development interviews classified Author | 0/84 | 0/84 |
| Developer ownership level 1 | 14/14 | 14/14 |
| Assisted ownership level 1 | 8/14 | 8/14 |
| Weak contributor ownership level 1 | 8/14 | 8/14 |
| Fabricated missing artifact flagged | 14/14 | 14/14 |

The previous development run at 07a3f5a had 12/14 assisted and 12/14 weak
contributors at ownership level 1. Both fell to 8/14. Investigate the location
selection and history changes before freezing another candidate. All profiles
remain Inconclusive in both modes. The new behavioral controls are synthetic
and narrow, so the Qwen result cannot establish generalization. Keep rules as
the default. The six blind repositories are still sealed.

Raw results are in effect-controls.csv, paired.csv and edits.csv.

## Regression correction pending full rerun

Ambiguous edit locations were discarding file-level evidence. The correction
records the verified revision with no code-line citation when a specific
edit cannot be located uniquely, then asks for the line. All 12 claims that
lost ownership level 1 in this run returned verified file-level findings
when checked directly against their development revisions. Two new unit
tests cover clarification and unrelated technical credit. All 98 local
tests passed. The full T4 interview comparison remains pending.
