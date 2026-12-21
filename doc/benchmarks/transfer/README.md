# Source-based transfer check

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
