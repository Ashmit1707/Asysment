# Semantic evaluation after eb66582

All examples are synthetic. The [96 challenge cases](../../../tests/semantic_challenge.py) informed the changes. The [48 additional cases](../../../tests/semantic_holdout.py) were written before implementation and scored before and after the changes. They cover the same problem families. The first run exposed a sort direction error, so the final retest counts as regression testing.

| Set | Configuration | Before (eb66582) | First revision | After sort check |
|---|---|---:|---:|---:|
| [Challenge](challenge.csv) | Rules | 55/96 | 71/96 | 73/96 |
| Challenge | Rules + Qwen | 74/96 | 94/96 | 95/96 |
| [Additional](holdout.csv) | Rules | 19/48 | 40/48 | 41/48 |
| Additional | Rules + Qwen | 23/48 | 47/48 | 48/48 |

In the CSV files, `before` refers to eb66582, `after` to the first revision, and `final` to the sort retest. All labels repeated on the second pass. The hybrid made 12 false verifications on the original challenge and none after the changes. On the additional set, it went from 11 false verifications and one false contradiction to one false verification on the first revision. The retest had no errors. The remaining challenge miss was an ordinal description of the retry limit.

The earlier 56 and 16 case suites stayed at 53 and 14 matches with Qwen, and 46 and 8 with rules. These scores measure classification on selected examples. They do not establish interview accuracy, authorship or ranking quality. Broad uncertainty checks may reject valid answers. The integer assumption belongs to the generated question, not the source variable.

## Reproduction

Run in WSL Ubuntu using the [optional classifier setup](../../architecture.md#optional-offline-classifier). The recorded runs used Python 3.11.18, Qwen 1.5B Q4_K_M and an RTX 3050 Laptop GPU. Leave ASYSMENT_MODEL unset for rules alone.

```bash
python -m tools.check_semantic_challenge
python -m tools.check_semantic_challenge --holdout
python -m tools.benchmark_semantic
python -m tools.benchmark_semantic --review
```
