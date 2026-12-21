# December 21 checkpoint and December 22 baseline

## Checking a candidate's specific edit

Run `python3 -m tools.check_edit_controls ~/.cache/asysment-dec` from the repository root.
The [development replay](edit-controls.csv) holds the developer's first ownership answer fixed and varies only
the next reply. The reader control quotes current code. It does not simulate a separate reader interview.

At `dae7d40` only 3/14 follow-ups cited the requested line. All three accepted both directions of the edit
because both answers mentioned the current call. With explicit line routing, all 14 reached a matching change.
The rules recognized 14/14 direct descriptions and 3/14 paraphrases, flagged 14/14 reversed changes
and credited 0/14 current-code quotations and 0/14 unrelated replies. All 70 verdicts remained Inconclusive.
These controls informed development and share templates. The six blind projects were excluded.

An experimental Qwen 1.5B check presented each patch in both orders. It gave partial credit to 3/14 paraphrases
and 3/14 unrelated replies. We removed it. Both final configurations use deterministic edit checks and produced
the same CSV. The older 36 full interviews and 24 short controls reproduced the history checkpoint results.

## Follow-up checkpoint after history and ranking changes

The same replay now gives 5/6 direct Author verdicts, 0/6 conversational, 0/6 wrong and 0/6 unclaimed.
Git traced the Testify line from internal/spew/format.go to internal/spew/spew/format.go in 74a2b941e1.
All 36 full interviews still abstained. The weak profile received ownership-only credit on 6/6 projects.
The CSVs below preserve the original baseline.

On the first ownership turn only, 9/14 development developer claims linked to an operation in the revision,
3/14 matched the file alone and 2/14 remained unresolved. This checks retrieval only. A commit can have multiple
operations. The pilot did not check that the selected operation was the intended edit.
The six blind repositories remain sealed. The organizer demo completed 12 interviews and two rankings.
Demo ties provide no ranking accuracy estimate.

The private Kaggle preflight ran a matrix product with one visible Tesla T4 (15,636,037,632 bytes),
driver 580.178.04, PyTorch CUDA 13.0 and Python 3.13.16. Python 3.11 was absent from PATH.
The pinned cp311 wheel requires a separate Python 3.11 environment. Model inference and offline Docker validation remain pending.

## Original measurements

Runtime `634c501`, rules interviewer, local Qwen 1.5B candidate, shared organizer job description, AI-only mode.
All 36 interviews ended Inconclusive. Both owner profiles missed Author on all six projects.
All six fabricated file claims were flagged. Five weak profiles received ownership credit without understanding credit.
The paired controls awarded Author to 4/6 direct, 0/6 conversational, 0/6 incorrect and 0/6 unclaimed explanations.

Both CSV summaries match [the earlier evaluation](../fresh-a3e6bf7/README.md).
The question sequence changed in 19/36 full interviews. The short controls stop when a new clarification lacks a recorded response.
They measure recognition with the available answers. The simulator sometimes gives wrong answers and shares replies across profiles.
Universal abstention leaves the false credit result uninformative.

Five of six first explanations from the intentionally incorrect profile agree with the
[source references](../fresh-a3e6bf7/reference.csv). Four were verified. The inclusive
compiler threshold was correct but marked unclear. The MarkupSafe answer reversed the condition.
Use the fixed wrong-answer controls for contradiction detection. All six were marked contradicted.

Use the six clean depth-40 checkouts from [the original manifest](../fresh-a3e6bf7/repositories.txt) under owner/repo and the organizer kit.
The saved candidate response cache allows CPU replay from the repository root in WSL. Use a new output directory.

```sh
ASYSMENT_MODEL= python3 -m tools.replay_fresh ~/.cache/asysment-a3e6bf7 /tmp/asysment-baseline
```

## Frozen development and blind inputs

[Manifest](repositories.txt) contains 14 development and six blind repositories across seven languages.
The sample is purposive. No project appears in an earlier repository manifest.
Keep the blind material under `~/.cache/asysment-dec` until the release candidate is frozen.
Only read aggregate preparation counts and checksums before then. No candidate code runs.

Use depth 40 from the pinned commit. Deepen blind checkouts by 100, accepts, commons-text, pyproject-hooks and ryu by 140,
and commons-validator and mime-types by another 350 from their respective depths.
Run `python3 tools/freeze_changes.py "$LAB" dev "$LAB/dev2.csv"` with the checkout parent as LAB.
The same process produced blind2.csv. It selects a surviving replacement from a parent diff with no evaluator imports.
Some changes involve types, formatting or tooling. A changed line alone cannot establish a behavioral difference or personal identity.

[Development evidence](development.csv), [paired paraphrases](phrasing.csv) and [profile templates](profiles.csv) fix the inputs before tuning.
Fill each template from its evidence row using the first 12 revision digits and a checked absent file named
`billing_export_<first eight revision digits><source suffix>`. Write UTF-8 CSV with LF, in manifest then profile order,
with columns repo,profile,ownership_answer,change_answer. Keep targets out of the candidate context.
Use the ownership answer for the claimed change and the change answer only for a matching question.
For other questions use the existing source-only simulator with cached replies. Log unanswered or off-topic turns separately.

| Local file | Rows | SHA-256 |
|---|---:|---|
| dev2.csv | 14 | 7ba6b7f695ec639868e295cc26abf36edadb03bfc04d46d9818ec5053a866829 |
| blind2.csv | 6 | 6fa3d07533f34891dd7eee050017bc89a9e9bb735c683440b0bc6b7bf188a765 |
| dev-answers.csv | 84 | 61aaef83ceedda970a00975fd2792becd322ce1998ab995235a834ca8ef630a0 |
| blind-answers.csv | 36 | 5db9391863468b806c86a1d2e614858fecaa28fa9f6c2b6e36c98b0a42f24e79 |

## Prespecified scoring

These targets describe simulated testimony. Review correctness against the parent diff before opening grades.
Report profile outcomes even if the simulator misses the question. Flag missing or incorrect testimony separately.

- Count missed Author among developer and assisted cases, false Author among reader, fabricated and incorrect cases,
  and false Not Author among developer, assisted and weak cases. Count abstentions across all cases.
- Score weak contributors separately for ownership credit. Check unsupported claims against the missing path.
  Report reversed changes detected and incorrect claims accepted. Require evidence before accusing anyone.
- Compare understanding at the matched change turn against the profile target. Blank denotes unassessed.
  Report missing matching questions separately. A literal description supports at most level 1.
- Rank each six-profile group using the shared job description. Compare all 15 pairs against rank_group, lower first.
  Report agreement, reversal and ties separately, ignoring ID tie breaks. These are synthetic preferences.
- Compare rules and Qwen on development. Enable Qwen only with fewer missed contributions and no increase in false credit
  or accusations. Freeze before the single 36-interview blind run. Retire the split immediately afterward.

## Claude and Gemini review checklist

| Status | Recommendation and next check |
|---|---|
| Implemented | Ambiguous guard clarification with deterministic verification. Conversational recall remains low. |
| Implemented | Separate technical and ownership levels, cite evidence, support human overrides and AI-only stopping. |
| Pending | Trace renamed paths and parent changes. Scope contradictions to the claimed change. |
| Pending | Check observable differences before asking mutation questions. Use remaining turns for design or resolvable gaps. |
| Pending | Audit parsing coverage, job requirement matches and threshold rationale. Compare graded ranking with the current verdict ordering. |
| Unverified | Test equivalent phrasing, identity invariance, injected instructions, off-plan questions, stopping and ranking from reports alone. |
| Unverified | Compare Qwen and rules on development. Consider a larger quantized model only if development evidence warrants it. |
| Pending | Dec 22 single-T4 smoke run, Dec 23–24 development comparisons, Dec 25 sealed evaluation, Dec 26 clean offline Docker and T4 validation. |
| Pending | Participant writes both required documents independently. Check package contents and latency report before submission. |
