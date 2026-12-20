# Semantic challenge, 20 December 2026

The [96 synthetic answers](../../../tests/semantic_challenge.py) were labeled before execution. They stress known edge cases and include 40 supported descriptions, 16 explicit conflicts and 40 answers requiring clarification. Wrong or uncertain call descriptions should prompt a follow-up. Integer comparisons allow equivalent bounds. These judgments measure answer classification only. The set is now visible and should be used for regression testing.

| Commit and mode | Numeric /48 | Calls /48 | Total /96 | False verifications | Missed valid answers |
|---|---:|---:|---:|---:|---:|
| c94f8ad rules | 33 | 20 | 53 | 10 | 33 |
| eb66582 rules | 35 | 20 | 55 | 10 | 31 |
| c94f8ad hybrid | 33 | 39 | 72 | 15 | 9 |
| eb66582 hybrid | 35 | 39 | 74 | 12 | 10 |

All configurations recognized all 16 conflicts, issued zero false contradictions and repeated every label on a second pass in the same process. See [individual predictions](predictions.csv).

The hybrid gained two correct retry judgments. The delivery rule rejected two display descriptions correctly but also missed forwarding an invoice and pushing a notification. Only 30 of 42 current hybrid verifications were supported. Of the 12 false verifications, 10 also occurred under rules alone.

Prioritize uncertainty before literal matching. Four guesses that included the function name were verified by both modes. Numeric matching also accepted three hedged answers and three answers about other fields or units. The hybrid alone accepted two weak descriptions involving trimming and sorting. Four equivalent integer bounds and three spelled-out numbers went unrecognized.

## Reproduction

Use the [offline classifier setup](../../architecture.md#optional-offline-classifier) with Qwen 1.5B Q4_K_M. Runs used WSL Ubuntu, Python 3.11.18 and an RTX 3050 Laptop 6 GB. Run the same two new files against each checkout with ASYSMENT_MODEL set.

```bash
python -m tools.check_semantic_challenge > results.json
```

With the variable unset, only rules run. The runner uses the existing benchmark's synthetic probes and scoring path. It excludes question selection, interview history and ranking. No new human answers were collected.
