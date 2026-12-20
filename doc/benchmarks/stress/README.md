# Cross-candidate interview audit

The baseline is commit `2436065`. The same simulator runs against the current runtime. Each run covers 18 scripts across six organizer candidates using the shared job description in AI-only mode. The simulator reuses known source locations and revisions from the earlier benchmark and varies the testimony, technical explanations and design answers. It uses public suggestions. The organizer validator checks each transcript. These are development cases, with a separate synthetic holdout.

| Check | Baseline | Revised |
|---|---:|---:|
| Expected overall verdict | 62/108 | 102/108 |
| Unexpected Author among cases requiring Inconclusive | 42/78 | 6/78 |
| Expected Author correctly recognized | 24/24 | 24/24 |
| Confirmed project-wide denials recognized | 2/6 | 6/6 |
| Partial owners credited for exactly one project | 6/6 | 6/6 |
| Incorrect profiles with a contradiction | 6/6 | 6/6 |
| Explained trade-off scored 3 | 5/6 | 6/6 |
| Measured adaptation scored 4 | 3/6 | 6/6 |
| Keyword lists receiving design credit | 6/6 | 0/6 |
| Full ownership preferred across candidates | 106/108 | 106/108 |
| Higher intended design level ranked first among authors | 26/36 | 32/36 |

The scripts distinguish authorship from design ability. The keyword-stuffing profile claims real work and correctly explains both mechanisms, then supplies a meaningless list of terms. The weak contributor receives level 1 ownership credit without an overall Author verdict. A false or withdrawn claim should leave ownership unresolved. Only a confirmed denial of the whole project warrants Not Author.

**Replay remains unresolved.** The assisted and replay scripts intentionally give identical answers to identical questions. All six replays obtain Author. The six cases that explicitly admit copying a revision are different and all remain Inconclusive. An interview cannot authenticate identity against a complete replay. Additional independent evidence would be needed. The design scores also rely on self-reported measurements and narrow language patterns.

## Ranking protocol

Each of three blocks rotates six profiles across six distinct candidate IDs, yielding 18 rankings. Every comparison pairs a full owner against a profile without fully established ownership in the same round. Both misses paired an assisted developer with a replay. A second test rotates two authors at each intended design level through three rounds. Across the 36 comparisons between different levels, the four revised exceptions all involve candidate_02. Testing credit ties the required totals and preferred HTTP experience breaks the tie. This measures how closely ranking follows design depth when other evidence varies. The organizer supplies no gold ranking. Both tests reverse the input order and check for identical output.

## Holdout

The holdout uses six new synthetic Git repositories generated from one fixture, each with a different numeric guard. Each repository receives four interviews covering a maintainer, a quotation attributed to another person, a reviewer and a candidate who contradicts the boundary condition. The scripts were set aside before scoring changes and first executed after those changes. Both configurations matched 24/24 expected verdicts and detected all six boundary conflicts. This is a narrow transfer check, not a human evaluation.

## Reproduction

From the repository root with the organizer kit in `starter-kit/`, run these commands for the rules runtime. Repeat with the local model configured as described in [architecture](../../architecture.md) for the GPU files. For baseline files, use the same tools with the runtime from `2436065`.

```sh
python3 -m tools.stress_interviews /tmp/stress.csv
python3 -m tools.ownership_holdout /tmp/holdout.csv
python3 -m unittest discover -s tests -q
```

Each CSV row records an interview. Blank skill scores mean unassessed. The depth columns apply only to the three profiles compared in the second ranking test. The GPU benchmark uses the local 1.5B model under WSL. [Docker latency](../../../LATENCY.md) comes from separate runs with the organizer demo script.
