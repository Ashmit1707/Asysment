# Public repository transfer test

## Protocol fixed before opening the blind split

The frozen baseline is `96fee7f`. The [manifest](repositories.txt) lists 20 GitHub projects outside the organizer kit, their sampling groups, split and full commit IDs. The final entry in each group was reserved before any scoring. Selection was purposive. Groups describe ecosystems rather than a guarantee of the language of each selected file. Each checkout used HTTPS, a single branch, no tags and depth 40. A shallow boundary can attribute old lines to the oldest visible commit. The simulation does not claim that any real contributor said these things.

Each repository gets a one-project mock resume, the organizer's shared job description, no build evidence and six profiles in AI-only mode. Both configurations interview the same simulated profiles. Count each pair once, giving 84 development and 36 blind scenarios. Use development data for changes and run the six blind projects once on the selected revision. No tuning after opening the blind results.

* The developer and assisted profiles identify a real line revision. Count Author outcomes as a recognition diagnostic. Revision access is deliberately easier than in a real interview.
* The memorized profile has technical knowledge but makes no personal claim. The fabricated profile mixes a real revision with a missing file. Check erroneous Author outcomes and missing-file warnings.
* The weak contributor supplies a real revision without technical answers. Check ownership credit separately from technical credit.
* The incorrect profile attempts to give plausible wrong answers. Count detected conflicts, never assume every generated response is actually wrong. Inspect first technical answers against the cited source after scoring.

The candidate module has no evaluator imports. It uses fixed ownership statements and a fresh model context for technical, design and job-fit responses, with public question text, path and up to seven source lines. It receives no hidden key, feedback or verdict. Matching prompts share cached responses, so technical answers can repeat across profiles. The two interview paths may diverge. Qwen 2.5 1.5B generates answers in both modes and also advises the GPU evaluator. This shared model can introduce correlated errors. The simulations cannot measure real candidate accuracy.

## Reproduction

Configure the pinned model as described in [architecture](../../architecture.md). Use Linux, the organizer kit under `starter-kit/`, Git, and an empty cache directory. No project is built or executed.

```bash
set -eu
export LAB="$HOME/.cache/asysment-unseen"
mkdir -p "$LAB"
while read -r language repo split revision; do
  mkdir -p "$LAB/$repo"
  git -C "$LAB/$repo" init -q
  git -C "$LAB/$repo" fetch --no-tags --depth=40 "https://github.com/$repo.git" "$revision"
  GIT_LFS_SKIP_SMUDGE=1 git -C "$LAB/$repo" checkout -q --detach FETCH_HEAD
done < doc/benchmarks/unseen/repositories.txt
python -m tools.unseen dev /tmp/development.csv
python -m tools.unseen blind /tmp/blind.csv
```

CSV files use one row per mode per scenario. The trace column is the SHA-256 of the local transcript in `$LAB/responses/<digest>.json`. Output creation refuses to overwrite an existing file. Only the blind split of a new experiment should be treated as unseen. To reproduce the baseline use the current simulation tools with the runtime from `96fee7f`. Inference output can vary with hardware or library versions.

## Results and handoff

The revised scorer was frozen at `dea1229` before the single blind evaluation. Both modes returned Inconclusive on all 36 blind scenarios. The blind split is now spent. Do not tune on it or reuse it as fresh evidence.

| Diagnostic per mode | Frozen development | Revised development | Blind |
|---|---:|---:|---:|
| Developer or assisted Author | 2/28 | 6/28 | 0/12 |
| Other profiles receiving Author | 0/56 | 0/56 | 0/24 |
| Weak contributor with ownership credit alone | 12/14 | 14/14 | 6/6 |
| Missing file flagged | 14/14 | 14/14 | 6/6 |
| Incorrect profile with a contradiction | 1/14 | 2/14 | 1/6 |
| Developer level 2 understanding, rules / GPU | 2 / 4 of 14 | 4 / 6 of 14 | 0 / 0 of 6 |

The files are frozen.csv for the initial run, revised.csv for the intermediate development pass, development.csv for the selected version and blind.csv for the one-shot comparison. All 576 transcript hashes were checked. There are 345 distinct traces. The cases share templates and answers. They are not independent samples of human performance.

Source review of the first developer answers found correct comparisons missed in picocli and bat. Cobra's boundary response correctly said yes but added prose the parser did not accept. The ms response named match instead of exec. Flask confused a falsy value with an undefined variable. The fmt response omitted the exact comparison. Some deliberately incorrect simulations also gave correct comparisons. Zero false Author outcomes here reflect universal abstention.

Next session, independently label answers from the development repositories, separate answer correctness from ownership and test broader reasoning on a new split. Keep rules as the resource-efficient default pending better evidence. The previous offline Docker archive predates these changes. No weights were trained.
