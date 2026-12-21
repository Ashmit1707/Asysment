# Fresh repository evaluation

The scorer was frozen at `a3e6bf7`. Six [repositories](repositories.txt) outside the previous manifests were checked out over HTTPS at depth 40. Each came from a different language group. This small purposive sample is now spent. No project code was executed. No scoring changes were made during the evaluation.

## Full interviews

The [36 scripted interviews](simulated.csv) used the organizer ranking job description in AI-only mode. The local Qwen 1.5B candidate simulator in `tools/unseen_candidate.py` received the public question and a short source excerpt. It received no grades or hidden answer keys. The interviewer used the default rules configuration. Identical prompts reused cached answers. Owner profiles share technical answers, so the 12 owner interviews represent six projects.

All 36 verdicts were Inconclusive. Neither developer nor assisted profiles earned Author on any project. The scorer flagged the missing file in all six fabricated claims and gave ownership credit without technical credit to five of six weak profiles. The absence of false Author verdicts has limited value given universal abstention.

## Source review

After the full interviews, a separate [answer table](reference.csv) was written against the cited locations. These are single-reviewer diagnostics. They are independent of the candidate model but the reviewer knew the results. The [24 short replays](controls.csv) stop after the first explanation and a matching boundary question or call example when asked. They do not evaluate a whole interview.

| Replay | First answer verified | Level 2 understanding | Author |
|---|---:|---:|---:|
| Direct | 6/6 | 5/6 | 4/6 |
| Conversational | 1/6 | 0/6 | 0/6 |
| Incorrect | 0/6 | 0/6 | 0/6 |
| Direct without a contribution claim | 6/6 | 5/6 | 0/6 |

The direct and conversational responses describe the same source behavior at different levels of detail. Several conversational versions omit exact variable names or describe the effect in domain terms. These results give little support for transferring the earlier [answer-control gains](../answer-controls/README.md) to unfamiliar wording.

The simulator reversed the MarkupSafe condition and answered yes at equality for a strict negative guard in got. It stated the correct semver and Commons CSV predicates alongside additional numerical context, which the rules did not resolve. On compression, the scorer recognized writeHead but could not verify the example. In testify, blame returned the original import revision under an earlier path. The scorer required the current path to appear in the revision. Even a correct boundary demonstration left ownership unresolved.
