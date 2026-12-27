# Asysment

Use RTK for terminal commands. Push to `main` over HTTPS when the user authorizes a push, unless they name another branch. Preserve commits already on `main`. When the saved remote uses SSH, use its equivalent HTTPS URL for the push and preserve the saved remote.

## Model routing

The coordinator uses GPT-6.2 Sol at medium reasoning for implementation, AST and Git work, and test fixes. Route a self-contained task automatically when delegation clearly fits:

- Use `asysment_architect` for one bounded semantic verifier, ranking, or contradiction-scoping change that needs hard design work. Give Astra one or two turns for the design and core diff, then resume implementation and testing on Sol.
- Use `asysment_worker` for substantial mechanical work, including fixtures, result exports, and authorized Kaggle CLI operations.
- Use `asysment_explorer` for a scoped read-only investigation of source, diffs, or existing logs.

Use at most one subagent at a time. Give it a concrete deliverable and the minimum relevant context. Close the subagent after collecting its result. Keep short tasks with the coordinator to save quota. If named roles are unavailable but model overrides are supported, use GPT-6.3 Astra at high, GPT-6.2 Sol at low, or GPT-6 Luna at medium for the corresponding role. If delegation is unavailable, continue with the active model.

Run focused CPU-only checks serially on the laptop. Use Kaggle for heavy GPU runs. Submit each planned run once and report its link and version. The user checks status on the site and tells you when to download the results.

For new Kaggle tests use Qwen2.5 14B Instruct Q4_K_M for grading and candidate simulation. Use the dataset and first shard configured in `tools/kaggle_dev.py` and verify all three shards through `src/inference/local.py`. Preserve the existing Day 5 version 1 run and its frozen inputs.
