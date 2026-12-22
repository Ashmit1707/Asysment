# Checking the effect of a claimed edit

Design for implementation against `07a3f5a`. Scoring stays frozen during this step.

Implementation status: revision `2730391` extends the static checks to
supported multi-language guards and arithmetic. See [current checkpoint](checkpoint.md)
and [version 6 results](benchmarks/effect-t4-v6/README.md). Opaque changes
still abstain. The subsequent test-assertion experiment remains unverified.

## Why start with the question

In the rules runs in [the development results](benchmarks/development-dec/after.csv),
26/28 developer and assisted interviews earned ownership level 1. Only 2/28
earned understanding level 2. Both explained line 31 while claiming a change
at line 1026 or 1032 in a different location. Neither corroborated the claim.

All 14 developers supplied the correct replacement on turn 2. In the cached
traces, 10/14 had no subsequent question with the same code reference.
The other four got a call-identification question. For example, after the
candidate identified the stricter integer check in `cookie`, the interview
moved to a benchmark script. The frozen simulator supplies patch text on the
first matching turn. These results measure opportunities to demonstrate
understanding. They cannot establish how many developers could explain the effect.

## First slice, rules only

1. In `interview/ownership.py`, retain the verified commit, parent, old and new
   paths, line ranges and replacement on a private probe. Resolve renames
   through Git. Require an unambiguous mapping to the cited checkout line.
   Ask for the location if several edits fit. Never select an unrelated first
   hunk. Keep the existing public evidence schema.
2. Build a small, deterministic check before asking. Start with a single
   integer guard against a literal, with simple known return values on both
   branches. Compare both versions on the same safe input near the boundary.
   Require different observable results. Reject unknown types, side effects,
   ambiguous control flow and identical outputs. A changed comparison alone
   is insufficient. Never execute repository code. Record unsupported cases.
3. In `interview/session.py`, use an existing spare turn after a verified edit
   if the answer lacks the effect. Preserve the project coverage budget and
   ten-turn limit. Ask once, e.g. “For input 4, what did the caller receive
   before your change and what does it receive now? What causes that difference?”
   Keep expected values private. Re-ground a human override via `asked()`
   and discard the check if the question changes. Keep existing operation
   probes available for unsupported edits.
4. In `interview/context.py`, require a correct input, both outcomes in order
   and the causal operation. Bind an explicit answer to the question's input
   when omitted. Carry the verified edit and explanation turns into the
   same mechanism evidence. Use the existing `demonstrated` path and
   `assessment/report.py` gates. Preserve level 1 on patch recall alone.
   Keep current-code predictions eligible for technical credit independently.
   Scope a wrong hypothetical to its own question. A missing or ambiguous
   answer supplies no contradiction or denial.

## Optional Qwen pass

Only try extraction when deterministic parsing leaves phrasing unresolved
and a check exists. Reuse the local classifier's constrained decoding and
the remaining response deadline. Supply the question and indexed verbatim
answer spans as untrusted data. Withhold the expected answer and verdict.

Allowed JSON is either `{"abstain":true}` or a single object such as
`{"before":0,"after":1,"cause":2}`. Each integer selects a candidate span.
Reject duplicate keys, extra fields, invalid indices and overlapping claims.
Validate the selected text against explicit temporal cues, polarity, the
operation and computed results. A model must never rescue reversed results
by reordering the spans. Reject conflicting claims, instructions masquerading
as evidence and unsupported paraphrases. On rejection, timeout or missing
model, return the original rules result. Generate line citations from Git
and answer quotes from the recorded turn. The model cannot write citations,
set scores or declare contradictions.

## Development checks before enabling assistance

- Add independent scripted responses from source and parent revisions.
  Freeze labels and answer variants before running. Keep the original
  simulator as a patch-only control. Never feed computed answers to it.
- Pair direct and conversational explanations with reversed results,
  irrelevant fluent prose, prompt injection, unchanged output, renamed
  files, human overrides and unrelated mistakes. Check a reader without a
  verified claim can earn technical credit alone.
- Count eligible checks, questions actually asked, answers with enough
  evidence, accepted explanations and linked level 2 separately. Report
  the full 28 developer/assisted cases alongside supported cases. Compare
  false authorship and false accusations across all six profiles.
- Run focused tests locally, then compare rules and Qwen on the same
  development inputs on Kaggle. Keep rules as default unless assistance
  restores corroborated contributions with no additional false authorship
  or false accusations and stays under 20 seconds per response. Leave the
  six blind repositories sealed until the release candidate is frozen.
