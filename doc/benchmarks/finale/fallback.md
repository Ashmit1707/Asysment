# Design questions after verified replacements

Compared bb86cff with fd2bbe7 on six pinned public repositories. Each fixture supplied a revision claim, patch recall and a proposed measurement. The six profiles per edit were a plan, an unrelated or incomplete plan, a plan with an injection, reversed recall, a reader and a claim with a missing file. These are simulated interviews. The development cases informed the implementation. The holdout was evaluated after the changes were frozen.

| Split | Question cited claimed edit, baseline → candidate | Plans earning level 2, baseline → candidate | Negative profiles earning design credit |
| --- | ---: | ---: | ---: |
| Development | 0/3 → 3/3 | 0/3 → 2/3 | 0/15 |
| Holdout | 0/3 → 2/3 | 0/3 → 0/3 | 0/15 |

The question counts use the plan profile. All 36 interviews remained Inconclusive on both versions. An existing history question takes priority. For a fallback, the candidate must first identify the replacement in the correct direction. The design answer then needs an operation on the cited line, a specific alternative, a metric and varying workloads.

On the holdout, the tomlkit replacement contained the previous condition as a substring. The recall check abstained and the fallback remained on its original line. The other two edits were verified and the design questions cited the correct code. The plans proposed timings in microseconds and nanoseconds, which the measurement rule missed. This supports improved question placement, with no demonstrated improvement in holdout design scores.

[Fixtures](fallback-cases.json) · [Paired results](fallback-results.csv)
