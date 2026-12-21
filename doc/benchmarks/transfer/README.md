# Source-based transfer check

## One-shot results

The scorer was frozen at `9ea5946` before the six fresh repositories were interviewed. The split is now spent. Each scenario was evaluated in rules and GPU modes. The earlier six blind repositories were excluded. The two blind sets have different projects and cannot measure a before-and-after improvement.

| Full interview outcome | Development rules | Development GPU | Fresh rules | Fresh GPU |
|---|---:|---:|---:|---:|
| Developer and assisted Author verdicts | 10/28 | 12/28 | 4/12 | 4/12 |
| Author verdicts among other profiles | 0/56 | 0/56 | 0/24 | 0/24 |
| Fabricated file flagged | 14/14 | 14/14 | 6/6 | 6/6 |
| Weak contributor with ownership credit only | 14/14 | 14/14 | 6/6 | 6/6 |
| Developer understanding at level 2 | 7/14 | 9/14 | 2/6 | 3/6 |

The previous runtime recognized 6/28 developer and assisted scenarios on the same development split in each mode. On fresh projects, both modes recognized Commons CLI and regex for each owner profile. Four repositories remained unresolved. The variable boundary answer on mux incorrectly said zero satisfies a strict negative comparison. Chalk also had a contradictory follow-up. The scorer missed valid comparisons in pugixml. The boltons answer mixed the input state with the default behavior. The results reflect the simulator's answers as well as scoring limitations.

The [first-answer review](fresh-review.csv) covers 12 answers from the developer and deliberately incorrect profiles. I reviewed the cited operations before comparing findings. Both modes verified seven of ten correct responses and abstained on the two mixed boltons responses. One boltons answer conflated an absent callback with a required callable. The other described integer conversion where the default returns the input unchanged. The mux answer named the wrong file but correctly stated the requested predicate. Five of six supposedly incorrect responses correctly identified the operation or comparison. This sample does not estimate contradiction detection reliably.

The [development](development.csv) and [fresh](fresh.csv) files record the paired results. The simulator and optional grader share Qwen weights. The developer and assisted profiles share technical answers when prompts match. Six repositories offer limited evidence for choosing a deployment. The rules default remains unchanged. The earlier Docker images and latency report predate this scorer.

## Evaluation plan

Use the 14 development repositories from the [original experiment](../unseen/README.md) to diagnose response scoring. Keep the original blind projects retired. The six entries in [repositories.txt](repositories.txt) form a new one-shot evaluation. Each is a depth-40 checkout pinned before development. No downloaded project is executed. The new sample is small and purposive.

For each development repository, compare the first technical answer from two profiles (developer and intentionally incorrect) with the actual cited operation. The [labels](labels.csv) record the source location, text, expected finding and reason. I assigned these labels by inspecting the source, without taking the profile as the correct answer. This is a single reviewer assessment. It measures the requested predicate or operation, not every incidental statement. Mixed or ambiguous answers warrant abstention. Two answers concerned a C++ declaration incorrectly presented as a call. They are excluded from the matched comparison. The revised scanner skips explicit template instantiations.

| First-answer check | Baseline rules | Baseline GPU | Revised rules | Revised GPU |
|---|---:|---:|---:|---:|
| Correctly verified | 8/13 | 9/13 | 13/13 | 13/13 |
| Detected contradiction | 1/10 | 1/10 | 6/10 | 6/10 |
| Correct abstention | 3/3 | 3/3 | 3/3 | 3/3 |
| Total matches | 12/26 | 13/26 | 22/26 | 22/26 |

Baseline runtime is `20523c5`. Files starting with `base` and `after` contain the paired findings. Identical responses from different profiles count as separate observations. This is a development regression check. It cannot establish generalization.

For full interviews, run the same simulator against both modes and use the same shared job description. Report outcomes by profile. Inspect the new split's first technical answers against source without using the simulated profile to decide correctness. Freeze the runtime before the one-shot run. Do not use this split for changes.

## Commands

Use the model configuration and checkout instructions from the original experiment, substituting this directory's manifest for the six fresh projects. In the environment containing the model dependencies, run the following from the project root. Only the first two commands replay development labels. The last command consumes the new split.

```sh
ASYSMENT_MODEL= python -m tools.check_transfer
python -m tools.check_transfer
python -m tools.unseen dev /tmp/development.csv
python -m tools.unseen blind /tmp/fresh.csv --manifest doc/benchmarks/transfer/repositories.txt
```
