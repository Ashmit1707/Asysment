# Day 5 fresh repository evaluation

[Kaggle version 1](https://www.kaggle.com/code/ashmit1707/asysment-day-5-fresh-effects) ran on a Tesla T4 with Qwen2.5 7B Instruct Q4_K_M. All 149 tests passed. The returned cases, expected verdicts and controls matched the frozen inputs byte for byte.

The two modes ran six scripted profiles on each of six previously unused Python repositories. All 36 pairs matched on verdict, skill levels and rank. In six jsonschema interviews, the wording of one clarification differed. Both versions marked the answer unclear.

| Outcome | Rules | Qwen 7B |
| --- | ---: | ---: |
| Developer and assisted profiles judged Author | 0/12 | 0/12 |
| Reader, fabricated and incorrect profiles judged Author | 0/18 | 0/18 |
| Confirmed denials judged Not Author | 6/6 | 6/6 |
| Not Author outside the denial group | 0/30 | 0/30 |
| Inconclusive | 30/36 | 30/36 |
| Effect questions for developer and assisted profiles | 0/12 | 0/12 |
| Any design credit | 0/36 | 0/36 |
| Correct control answers accepted | 3/6 | 3/6 |
| Incorrect control answers accepted | 0/6 | 0/6 |

The interviewer verified four of six developer edit descriptions. In tomlkit and jsonschema, the literal code contained `not`. The recall checker treated that word as a denial before comparing the quoted expressions. None of the six changes prompted a question about the effect of the edit. The incorrect profile therefore never had to defend its reversed prediction.

Both modes missed the correct answers for ticket_total, rush_fee and idle_timeout. These answers expressed the calculation or branch outcome in ordinary prose. The control set tested the grader directly, outside the interview. The results describe scripted evidence and do not establish real authorship accuracy.

[Cases](cases.json) · [Expected verdicts](expected.json) · [Interview traces](interviews.json) · [Scores and ranks](summary.csv) · [Metrics](metrics.json) · [Controls](controls.json) · [Control results](controls-results.json) · [Runner](evaluate.py)

## Local rules replay after the fixes

The [local replay](local-rules-replay.json) used the same 36 profiles and frozen answers. All six developer edit descriptions verified. The interviewer asked three profiles about the humanize change at exponent 27. The grader checked the old scientific return, the new threshold of 33, the scaling operation and the available uppercase R prefix. The developer and assisted profiles earned Author. The incorrect profile reversed the paths and stayed Inconclusive.

This raised the Author count for the 12 contributor profiles from zero to two. All 18 reader, fabricated and incorrect profiles stayed Inconclusive. The six confirmed denials still earned Not Author. Rankings and control results stayed the same. The changes used these cases during development, so this replay measures the fixes on known examples. The Kaggle results above remain the original measurements.
