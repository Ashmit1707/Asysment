# Six fresh repositories at ec6e631

The [private Kaggle run](https://www.kaggle.com/code/ashmit1707/asysment-day-4-blind-evaluation) used one Tesla T4, version 1. The 141 tests passed. The frozen rules runtime and Qwen 2.5 7B each ran the same six scripted profiles on six pinned public repositories. The rules traces matched the local CPU replay exactly. These simulations measure responses to scripted evidence. They do not establish real authorship.

| Outcome per mode | Rules | Qwen 7B |
| --- | ---: | ---: |
| Developer and assisted profiles judged Author | 0/12 | 0/12 |
| Reader, fabricated and incorrect profiles judged Author | 0/18 | 0/18 |
| Confirmed project denials judged Not Author | 6/6 | 6/6 |
| Not Author outside the denial group | 0/30 | 0/30 |
| Inconclusive | 30/36 | 30/36 |
| Any design credit | 0/36 | 0/36 |

All 36 pairs matched on verdict, skill levels and rank. Thirty pairs had identical traces. In six simplejson interviews the wording of a clarification differed, with the same unclear finding. Both modes ranked assisted first and developer second on all six projects. The ranking uses candidate ID to break equal scores.

Five of six developer claims earned ownership and understanding level 1. The hyperframe claim remained unclear. None of the six developer interviews elicited the scripted before/after effect answer. The changes included compound guards and calls outside the supported behavioral checks. The incorrect profile therefore did not exercise a reversed prediction on those edits. The design plans proposed counts or output comparisons, which the timing and resource rules did not recognize. The result supports retaining the CPU default. It leaves authorship recall and design coverage unresolved.

[Cases](cases.json) · [Scores and ranks](summary.csv) · [Interview traces](interviews.json) · [Runner](evaluate.py)
