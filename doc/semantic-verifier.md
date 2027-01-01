# Evidence-grounded verification of a claimed edit

The edit-effect verifier checks whether a candidate can explain the behavioral
consequence of a specific Git change. Recalling a patch or identifying a
function is not, by itself, evidence of authorship.

## Motivation

In the historical rules runs in the [development results](benchmarks/development-dec/after.csv),
26/28 developer and assisted interviews earned ownership level 1. Only 2/28
earned understanding level 2, and neither corroborated the claimed line.
All 14 developers supplied the correct replacement on turn 2. In the cached
traces, 10/14 had no subsequent question with the same code reference.
The frozen simulator supplies patch text on the first matching turn. These
results measure opportunities to demonstrate understanding, not authorship
accuracy.

## Verification pipeline

1. [Ownership verification](../src/interview/ownership.py) resolves the claimed
   Git revision and maps the changed source location to the supplied checkout.
   Ambiguous revisions or locations require clarification.
2. [Edit-effect extraction](../src/interview/edit_effect.py) constructs a
   behavioral witness for supported changes, comparing the old and new
   expressions on a suitable input. Analysis is static: candidate code is
   never executed. Unsupported or opaque changes remain unresolved.
3. [Interview scheduling](../src/interview/session.py) uses the verified
   location and witness to ask an evidence-grounded follow-up within the
   interview budget.
4. [Assessment](../src/assessment/report.py) separates understanding from
   authorship and associates credit with the supporting source and interview
   turns. An explanation based only on displayed code does not establish
   ownership.

## Optional local interpretation

The default runtime is deterministic. For eligible narrow guard witnesses,
the optional Qwen reviewer can select three verbatim clauses from the answer:
the previous result, the new result and the causal explanation. The output is
restricted to indexed JSON spans or abstention. Python checks the result
against the static witness, including temporal direction and polarity.
Invalid, duplicate or incomplete indices, conflicting answers, unavailable
models and timeouts do not produce additional evidence.

The reviewer does not generate citations, verdicts or scores.

## Evaluation and limitations

The [version 6 benchmark](benchmarks/effect-t4-v6/README.md) records the
paired development results for supported multi-language guards and arithmetic.
The [answer controls](benchmarks/answer-controls/README.md) and
[guard audit](benchmarks/guard-audit/README.md) document further checks.

These evaluations establish supported behavior under their specific inputs.
They do not prove that a person authored a repository. A reader with access
to Git history may also explain a change correctly. Unsupported expressions
and insufficient evidence should remain unresolved.

See [architecture](architecture.md), [solution](../SOLUTION.md) and
[research](../RESEARCH.md) for the broader system and its limitations.
