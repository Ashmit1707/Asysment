# Adversarial interviews

Run `python3 -m tools.adversarial results.csv` from the repository root with the organizer kit under `starter-kit/`. Leave `ASYSMENT_MODEL` unset for rules or configure the local 1.5B model as described in [architecture](../../architecture.md). The runner processes one interview at a time, checks every transcript with the organizer validator and ranks six profiles per candidate against the shared job description.

The before files use runtime commit `dee9ab9` with the same simulator. The GPU files use the local CUDA model in WSL. These are scripted development cases. The simulation uses fixed source facts for the two primary locations in each candidate's repositories. A script that knows a revision and can reproduce every answer can impersonate an author. These numbers cannot establish real-world identity or generalization to new repositories.

| Measure | Rules before | GPU before | Rules and GPU after |
|---|---:|---:|---:|
| False Author verdicts among memorized, fabricated and incorrect | 1/18 | 2/18 | 0/18 |
| Missed genuine or assisted authors | 10/12 | 6/12 | 0/12 |
| Memorized explanations left Inconclusive | 6/6 | 6/6 | 6/6 |
| Fabricated project claims flagged | 12/12 | 12/12 | 12/12 |
| Weak contributors with ownership credit and no understanding score | 6/6 | 6/6 | 6/6 |
| Incorrect interviews with a contradiction | 3/6 | 3/6 | 6/6 |
| Genuine or assisted with understanding level 2 | 6/12 | 10/12 | 12/12 |
| Genuine or assisted ranked above each other profile | 48/48 | 48/48 | 48/48 |

Each ranking compares the two strong profiles against the other four within one candidate, giving eight comparisons per candidate. There is no assumed order within a group or between different organizer candidates. Rank ties use the profile identifier. The technical check rewards correctly reproduced explanations even for the memorized and fabricated profiles. Only the two strong profiles offer a measurement plan. Blank score cells mean unassessed.

The fabricated profile pairs a real revision with a missing file. Before the fix, a warning could coexist with an Author verdict. An unresolved checkout gap now blocks that verdict for the project. Weak contributors cite a matching revision but cannot explain the code. They receive ownership level 1 and an Inconclusive verdict. A matching hash alone cannot establish identity.

The new checks cover opposite flag states, explicitly different call names, flag examples and a few common library operations. The library checks assume the standard APIs and accept limited wording. The current scheduler reserves room for unseen project areas before spending spare turns on concrete examples.
