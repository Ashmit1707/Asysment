# Rules runtime at 8507545

For the later comparison of design questions at fd2bbe7, see [fallback evaluation](fallback.md).

The development comparison used four edits from Pendulum and h2. The final comparison used three different repositories and one edit per repository. The test driver supplied the same source-based answers to the baseline (9f2896c) and the candidate (8507545). These are simulated interviews with known profile labels. They do not measure identification of real people.

| Final evaluation | Baseline | Candidate |
| --- | ---: | ---: |
| Developer and assisted profiles judged Author | 0/6 | 0/6 |
| Wrong, adversarial, reader and fabricated profiles judged Author | 0/12 | 0/12 |
| Explicit project denials judged Not Author | 3/3 | 3/3 |
| Inconclusive | 18/21 | 18/21 |
| Any design credit | 0/21 | 0/21 |

All 21 question sequences, findings, verdicts and skill levels agreed. The three developer profiles identified their changes and earned ownership and understanding level 1. None reached an independently verified effect. The changes involved a compound range check, a method call with a changed bound and a regular expression. The fallback design questions asked about different code. The supplied plans addressed the claimed changes, so these results do not isolate the grading of a plan that answers the actual question.

[Final cases](cases.json) include the frozen revisions, claimed lines and answers. The fixture generator produced control characters in place of apostrophes and quotation marks. Both runs were repeated with those characters normalized. [Final results](results.csv) use the normalized runs.

The [separate organizer profile run](adversarial.csv) missed 12/12 intended authors, produced 0/18 false Author verdicts for the memorized, fabricated and incorrect profiles, and ranked the stronger profile higher in 48/48 comparisons. These are scripted results on the supplied examples.

In development, the original four edits earned no design credit in either run. A separate, prompted check used h2 revision `b08b9d7ceb2d5f779d62d0a3877964d537fd373e` at `src/h2/connection.py:894`. Under the stated assumptions the old condition passes and the new guard skips the call. An explicit prediction and a latency comparison earned design level 2. The verdict remained Inconclusive. The original conversational answer described the exception and did not pass the condition check. This targeted example is outside the final comparison.

The [heuristics inventory](heuristics.csv) lists the decision rules and their limits. [Docker measurements](latency.csv) cover the default runtime only.
