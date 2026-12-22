# Paired development interviews

## Offline Kaggle validation, December 22

[Kaggle development run](https://www.kaggle.com/code/ashmit1707/asysment-development-t4) version 2 used Python 3.11.18, one visible Tesla T4 and disabled networking. All 88 tests passed in 13.869 seconds. The [T4 results](t4.csv) matched the [local run](after.csv) in every field except the trace digest for 10 of 84 Qwen interviews. All 84 rules digests and all 14 paired edit rows matched. The digest covers the transcript and report. The cloud run exported only digests, so the exact text differences are unknown.

Version 1 stopped after eight repositories because archive extraction normalized the Valibot README symlink. The runner now restores the tracked files from each pinned revision in the temporary checkout before checking Git status.

Fourteen development repositories, six scripted profiles each, two configurations. Each interview starts from a fresh copy of the same prepared repository state. The shared job description is from the organizer kit. [Frozen inputs and targets](../baseline-634c501/README.md) predate these changes. None of the six blind repositories entered this run.

| Result | Rules before | Rules after | Qwen before | Qwen after |
|---|---:|---:|---:|---:|
| Developer with ownership evidence | 14/14 | 14/14 | 14/14 | 14/14 |
| Assisted with ownership evidence | 0/14 | 12/14 | 0/14 | 12/14 |
| Weak with ownership evidence only | 12/14 | 12/14 | 12/14 | 12/14 |
| Missing file flagged | 14/14 | 14/14 | 14/14 | 14/14 |
| Inconclusive | 84/84 | 84/84 | 84/84 | 84/84 |
| Correct order among unequal target pairs | 83/168 | 128/168 | 87/168 | 131/168 |
| Reversed order | 21/168 | 7/168 | 21/168 | 8/168 |
| Tied despite unequal targets | 64/168 | 33/168 | 60/168 | 29/168 |
| Correct ties among equal target pairs | 11/42 | 21/42 | 9/42 | 20/42 |

The [initial run](before.csv) used runtime 9dbc780. The [revised run](after.csv) recognizes compound first-person claims and spoken identifiers, and asks about a single identifiable operation after a verified edit. Compare group_rank within each repository and mode against rank_group in profiles.csv. Rank includes the deterministic ID tie-break. The targets are synthetic. Qwen missed all 28 intended Author cases like rules did, so rules remain the default. Neither configuration produced a false accusation or an Author verdict. None awarded design credit.

The [paired edit controls](edits.csv) improved from 3 to 5 recognized paraphrases out of 14. All 14 direct edits were verified, all reversals were contradicted, and current-only and unrelated replies received no edit credit. These controls use the developer claim each time. They informed development.

The full runs use the frozen ownership statement, then the prepared change answer only at the first matching technical location. Other replies come from the source-only Qwen 1.5B simulator, cached by prompt. The optional interviewer uses the same model weights. Only the developer statement supplies a line number. The revised interviewer reached the prepared location in 14 developer cases and three assisted cases. Lack of a matched question limits interpretation of the other profiles. The change column records a finding on that turn, not the final technical level. An unsupported claim can coexist with a technically correct reply elsewhere.

Run `python -m tools.development_interviews "$LAB" results.csv` with the pinned checkouts, dev-answers.csv and the configured model. Each trace hash identifies a local JSON transcript and report under development-responses. For the private Kaggle run, `python -m tools.kaggle_dev` prepares a script in .local/kaggle-dev using the two private input datasets. Run it on a single visible T4 with networking disabled.
