# Effect questions at e715828

The [six development cases](cases.json) are synthetic, with independently written answers. The [baseline](before.json) was adaf3ee. The [candidate](after.json) verified four literal replacements and asked two effect questions, up from zero in both categories. Both examples with two independent inputs remain unsupported. The two opaque changes still lack a verified effect.

The conversational answers earned no Author verdicts. One used a different input from the question, and the other did not state the guard outcome in the recognized form. A separate structured answer on the matching input earned Author. Both reversed and adversarial responses to the two effect questions stayed Inconclusive. When no effect question was asked the replay recorded the verdict after recall only.

The full suite passed 143 tests. The single-input compound guard test verifies an upper boundary change through the interview and rejects reversed results, an incorrect explanation and an injection attempt. The Day 4 Kaggle set was kept separate.
