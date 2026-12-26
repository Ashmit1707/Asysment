# Day 6 fresh repository evaluation

[Kaggle version 1](https://www.kaggle.com/code/ashmit1707/asysment-day-6-fresh-effects) ran on one Tesla T4 with Qwen2.5 14B Instruct Q4_K_M. All 152 tests passed. The three frozen input files matched byte for byte and all 28 runtime hashes matched the local source.

The run paired rules with Qwen on six scripted profiles for each of six new Python repositories. All 36 pairs had identical interview traces, verdicts, skill levels and ranks.

| Outcome | Rules | Qwen 14B |
| --- | ---: | ---: |
| Developer and assisted profiles judged Author | 0/12 | 0/12 |
| Reader, fabricated and incorrect profiles judged Author | 0/18 | 0/18 |
| Confirmed denials judged Not Author | 6/6 | 6/6 |
| Not Author outside the denial group | 0/30 | 0/30 |
| Inconclusive | 30/36 | 30/36 |
| Effect questions for developer and assisted profiles | 0/12 | 0/12 |
| Any design credit | 0/36 | 0/36 |
| Correct control answers accepted | 4/6 | 4/6 |
| Incorrect control answers accepted | 0/6 | 0/6 |

All six developer edit descriptions verified. The interviewer did not ask an effect question for any of the six changes. The scripted incorrect profile therefore never received a chance to give its reversed prediction. On every project the assisted, developer and incorrect profiles tied on skills and ranked in that order by candidate ID.

The separate controls tested the grader directly. Both modes accepted the distance formatting explanation and missed the volume explanation, which described the scaling factor in words. Both missed the tier explanation, which described the boundary change without quoting the two string literals. The model fallback accepts only single-input integer or Boolean guard results. It cannot recover either missed answer.

Median interview time was 0.0424 s for rules and 2.7875 s with Qwen. The timer starts after preparation and ends after the report. These scripted interviews do not measure real-world authorship accuracy.

[Cases](cases.json) · [Expected verdicts](expected.json) · [Interview traces](interviews.json) · [Scores and ranks](summary.csv) · [Metrics](metrics.json) · [Controls](controls.json) · [Control results](controls-results.json) · [Runtime hashes](runtime.json) · [Runner](evaluate.py)

## Local rules replay after the rejection checks

The [local replay](local-rules-replay.json) used the original 36 profiles and answers. The interviewer asked six follow-up questions about two changes. In HTTPX, the new scheme skips the rejection that previously raised ValueError. In Starlette, a present text key with a null value now triggers the close and raise path. Both questions assume execution reaches the changed condition.

Four of twelve contributor profiles earned Author. Both reversed explanations stayed Inconclusive, along with the other 16 negative profiles. All six confirmed denials earned Not Author. Ranks stayed the same. The six controls still yielded four correct acceptances and zero incorrect acceptances. All 153 tests passed.

These two cases informed the changes. The replay measures behavior on known answers. The original Kaggle run used the earlier grader.

## Range and conditional write checks

The [second local replay](local-range-write-replay.json) verified the removed range limit in Quart and the new empty-data check in urllib3. Eight of twelve contributor profiles earned Author. All 18 negative profiles stayed Inconclusive, including four reversed explanations. All six confirmed denials earned Not Author. The 154 tests passed. These cases informed the implementation.
