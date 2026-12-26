# Conversational effect questions

The [December 26 replay](conversational.json) asked four effect questions and matched every requested input. All four spoken explanations earned Author after a verified revision claim and correct edit recall. All eight reversed and adversarial replies stayed Inconclusive. The two opaque changes prompted no effect question and stayed Inconclusive.

The grader checks both inputs for a conjunction and verifies which condition passed for a disjunction. For a changed local multiplier with a fixed offset, it tries four units first and checks the multiplier and offset separately. The [six cases](cases.json) informed these changes. The results measure development coverage on scripted answers.

Run `python3 -m doc.benchmarks.effects.replay review` from the repository root to write `.local/effects/review.json`. The Linux suite passed 149 tests with the pinned Tree-sitter parsers. The [offline Docker measurements](conversational-latency.csv) cover the organizer demo script.

## Earlier results at e715828

The [six development cases](cases.json) are synthetic, with independently written answers. The [baseline](before.json) was adaf3ee. The [candidate](after.json) verified four literal replacements and asked two effect questions, up from zero in both categories. Both examples with two independent inputs were unsupported. The two opaque changes lacked a verified effect.

The conversational answers earned no Author verdicts. One used a different input from the question, and the other did not state the guard outcome in the recognized form. A separate structured answer on the matching input earned Author. Both reversed and adversarial responses to the two effect questions stayed Inconclusive. When no effect question was asked the replay recorded the verdict after recall only.

The full suite passed 143 tests. The single-input compound guard test verifies an upper boundary change through the interview and rejects reversed results, an incorrect explanation and an injection attempt. The Day 4 Kaggle set was kept separate.
