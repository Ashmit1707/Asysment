# Answer evaluation baseline · 19 December 2026

Use [127133a](https://github.com/Ashmit1707/Asysment/tree/127133a6db11f00c49905a63fef225c9acd0dbd3) as the reference implementation. The default build runs the rules. The strongest local configuration added Qwen2.5 Instruct 1.5B Q4_K_M.

## Development set

The [56 synthetic cases](../../../tests/semantic_cases.py) include 36 numeric conditions and 20 function descriptions. A match means the predicted label agreed with the expected label (verified, contradicted or unclear). All configurations start with literal matching. The model column in the JSON skips the added language rules.

| Configuration | Matches | Match rate | Wrong verifications | Wrong contradictions | p95 per answer |
|---|---:|---:|---:|---:|---:|
| Literal | 26/56 | 46.4% | 0 | 0 | 0.080 ms |
| Rules | 46/56 | 82.1% | 0 | 0 | 0.019 ms |
| Literal + 0.5B | 34/56 | 60.7% | 1 | 0 | 120.502 ms |
| Rules + 0.5B | 50/56 | 89.3% | 0 | 0 | 105.880 ms |
| Literal + 1.5B | 43/56 | 76.8% | 0 | 0 | 132.474 ms |
| Rules + 1.5B | 53/56 | 94.6% | 0 | 0 | 132.103 ms |

Rules plus 1.5B matched seven more labels than rules alone (+12.5 percentage points). It left three valid descriptions unclear. The rules and prompts were tuned using these cases.

## Separate review set

On 16 additional function descriptions, rules matched 8/16 (50%). Rules plus 1.5B matched 14/16 (87.5%). It recognized six of eight valid descriptions, left two unclear and correctly abstained on all eight unclear cases. No 0.5B review run was recorded. All recorded configurations returned the same labels on a second pass in the same process.

These small synthetic sets measure answer classification. They cannot establish real interview accuracy, ownership accuracy or ranking quality. The review examples are now visible. Use fresh cases for an independent final evaluation.

## Resource measurements and raw results

WSL Ubuntu, Python 3.11.18, RTX 3050 Laptop 6 GB. Models ran separately. Timings exclude setup and model load. The hybrid pass followed the model pass, so the model was warm. GPU readings cover the whole device after evaluation and may miss peak use.

| Raw results | Model load | Peak process RSS | GPU after run |
|---|---:|---:|---:|
| [0.5B development](0.5b.json) | 3.04 s | 846 MiB | 799 MiB |
| [1.5B development](1.5b.json) | 1.35 s | 1,355 MiB | 1,377 MiB |
| [1.5B review](1.5b-review.json) | 1.37 s | 1,356 MiB | 1,377 MiB |

Each load time is a single observation. Cache state may differ. Literal and rules timings above come from the 1.5B development run. JSON miss indices start at zero in EVAL followed by CALLS, or REVIEW alone.

Both rules and the 1.5B hybrid passed 20 tests, 12 organizer interviews (six per mode) and two rankings each. The harness checks protocol, evidence and time limits. Docker and T4 performance remain unverified.

## Compare the final version

Keep this directory unchanged. Use the [setup instructions](../../architecture.md#optional-offline-classifier) and the same hardware when possible. From the repository root, with ASYSMENT_MODEL set to the 1.5B file, run the following on the final commit.

```bash
git diff 127133a HEAD -- tests/semantic_cases.py tools/benchmark_semantic.py
out=".local/comparison-$(git rev-parse --short HEAD)"
mkdir -p "$out"
python -m tools.benchmark_semantic > "$out/1.5b.json"
python -m tools.benchmark_semantic --review > "$out/1.5b-review.json"
```

If the cases or scoring changed, rerun both versions with identical cases and scoring before comparing. The default command runs the 56 cases. The `--dev` flag selects a different 12-case set. Compare each set separately against the same configuration. Report the change in match rate in percentage points, wrong verifications, wrong contradictions, p95 latency and memory. Record any hardware or model changes alongside the final results.
