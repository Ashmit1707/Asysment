# Audit of missed contribution claims

The 26 missed owner scenarios at `651f0c3` reduce to 13 distinct technical interviews. Each developer and assisted pair gave identical technical answers. All 26 received revision credit. A matching revision alone cannot establish personal authorship.

## Review of the 13 pairs

This review compares the requested operation to the cited source at the pinned revision. It does not validate every incidental claim in the answer.

| Repository | Evidence behind the original miss |
|---|---|
| packaging | The answer treated a falsy version as missing, then said it must be true. A valid repeated comparison on a different line in ranges.py was missed. |
| itsdangerous | The answer identified the flag but incorrectly predicted that an empty string enters the positive branch. |
| fsnotify | The answer described a neighboring short-read check instead of the zero check. |
| pflag | The scorer missed the correct inclusive comparison. On replay the candidate passed the boundary and changed condition but misidentified a separate call in bool.go. That unresolved conflict still blocks Author. |
| httprouter | The correct strict comparison was repeated in words. On replay the answer incorrectly included equality. |
| byteorder | The answer named the enclosing write_u8 method instead of write_all. |
| itoa | The candidate correctly identified the negative check and then said zero passes it. |
| p-limit | The repeated strict comparison was correct. On replay the answer incorrectly included equality. |
| commander.js | The description of the stdout destination was broadly correct. The scorer credited the call name but lacked independent confirmation of the effect. |
| cors | The candidate named the enclosing function instead of the array check. |
| ky | The answer gave the correct inclusive guard alongside a different calculation and a percentage. The scorer abstained. The retry confused the assignment with the threshold. |
| zod | The prose correctly described a positive input. On replay the candidate incorrectly included zero. |
| commons-codec | The answer stated inequality with zero and then said zero passes. |

## Measurement

The scorer at `4def61a` recognizes equivalent comparisons about the same variable and excludes digits in its name from threshold counting. It retains the revision, demonstration and conflict checks. The development rerun recovered five correct comparison answers per owner profile, including one outside the claimed location. This is a development result. The same 14 projects informed the change.

| Measure | Development before | Development after | Reserved after |
|---|---:|---:|---:|
| Developer and assisted Author verdicts | 2/28 | 2/28 | 2/12 |
| Developer and assisted understanding at level 2 | 2/28 | 4/28 | 2/12 |
| Author among memorized, fabricated and incorrect profiles | 0/42 | 0/42 | 0/18 |
| Missing fabricated file flagged | 14/14 | 14/14 | 6/6 |
| Weak contributor with only ownership credit | 14/14 | 14/14 | 6/6 |
| Median start plus turn processing, ms | 81.0 | 83.9 | 174.7 |
| 95th percentile, ms | 428.4 | 502.0 | 254.1 |

The [results](results.csv) cover six simulated profiles per [pinned repository](repositories.txt). The candidate simulator in `tools/unseen_candidate.py` used local Qwen 1.5B and saw public prompts and source excerpts. Identical prompts reused cached answers. The interviewer used rules only. Timing covers start and the asked/record calls, excluding answer generation, model loading and final reporting. These single serial runs include filesystem and scheduling variation. The development trial's runtime files were compared against the frozen commit before the reserved run. No candidate code ran.

## One-shot evaluation

The six reserved projects were evaluated once after freezing the scorer. Retire this split. Five projects were Python and one was Rust. Only inflect received Author for both owner profiles. Its changed-condition prediction was incorrect. The other five pairs remained inconclusive. Observed issues included a correct empty-window explanation that went unrecognized, a correct threshold in a retry that the parser missed, and inconsistent or off-topic answers. The reserved sample has no paired baseline and cannot establish an improvement in ownership detection. Profile labels describe simulation intent, not authenticated contributors or guaranteed answer correctness.
