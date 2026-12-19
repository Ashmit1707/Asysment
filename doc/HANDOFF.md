# Asysment • End-to-end baseline

## Current checkpoint

Start with `brief.Interviewer`. Call `start`, then `suggest`, `asked` with the actual question and `record` with the answer. Call `notes` between turns, then `report` when finished. Call `rank` on a fresh instance with the shared job description and completed reports. The runtime uses Python and Git offline.

Run in Ubuntu WSL from the repository root.

```bash
cd /mnt/d/Hackathons/IICPC/Asysment
python3 -m unittest -v test_assessment test_conversation test_brief test_inspect_samples
bash check-kit.sh
```

The tests regenerate `starter-kit/interviews.json` with stress cases through final reports. The shell script runs the official CLI on all six fabricated candidates in both modes and ranks each group on the shared job. Its output directory is printed at startup. The organizer demo script only supplies placeholders, so expect tied inconclusive reports. Use `test_assessment.py` for meaningful answer variations, including a same-file change that did not introduce the cited line. Passing the harness checks references, time and format. It does not establish judgment accuracy.

### Report and ranking decisions

- `assessment.py` combines cited turns by project. A positive ownership finding requires a personal change claim with a revision that last changed the cited line, a separate explanation or worked example and no unresolved technical conflict. This can miss genuine contributors after refactors. A person who studied history can also reproduce this evidence. Two clear whole-project disclaimers, including a clarification, are required for a negative verdict. Mixed project verdicts stay inconclusive.
- Per-skill levels use the strongest supported example. The design rules cover only selected topics. They can misread paraphrases or reward keywords. Null means insufficient evidence. An unassessed skill is never evidence of dishonesty.
- Ranking sorts by ownership verdict, required level total, ownership level, preferred level total, understanding and design reasoning. Unassessed items contribute no points. Candidate ID breaks exact ties for reproducibility. Read the stated uncertainty before comparing tied reports. This ordering is an initial policy, not a validated predictor.

### Changing the interview

- In `conversation.py`, edit `CHECKS` for source-specific questions, `EXAMPLES` for worked problems and `make_probes` for question order. Questions use preparation labels. A new label in `interviewer.py` needs a corresponding probe to receive a specialized technical check.
- `asked` resolves overrides. `record` keeps the actual question in `self.turns[i]["probe"].question`. Notes preserve earlier contradictions alongside later corrections. A commit-file match only confirms that a revision touched a file. Never infer ownership from that alone.
- One clarification or example can follow a probe when enough turns remain for the planned areas. This is a scheduling choice to avoid spending the ten-turn allowance on one topic. Suggestions are repeatable. A null suggestion ends AI-only mode. Copilots can still ask a question within the limit.
- Evaluation is rule-based. Open-ended design reasoning and job-fit answers generally stay unclear. Unrecognized paraphrases, negation and ambiguous questions need review. A topic word can match by accident. No general protection against prompt injection or broad semantic accuracy has been established.

Run `python3 check_briefs.py` to regenerate `starter-kit/briefs.json`. Open `candidate_04-individual` first to inspect the distinction between the Dockerfile, the unchecked deployment tasks and the unsupported speed claim. Compare the two entries for candidate 01 to see the effect of the job description.

Change `interviewer.py` for resume parsing, job requirements, history and source rules. Change `brief.py` for narrow verifiable claims, ordering and the interview plan. A required topic counts once if any associated source construct matches its label. Preferred matches break ties, then input order. The counts are included in each project. These are topic counts for scheduling, never scores for a person.

The verifier uses explicit patterns and concept synonyms. It does not perform general language inference. Compound claims stay open while narrower statements receive separate evidence. Pattern matches can miss unfamiliar implementations and mistake literals or unused code for live features. Test totals are drawn from supplied logs. Validate new rules against a negative example before trusting them. Git addresses and removed text are leads only. The current checks validate references and format, not factual correctness or interview quality.

**Next change** — freeze a small set of unseen paraphrases, corrections and misleading answers with expected outcomes. Compare the rule-based evaluator against an offline model on the same turns. Keep the evidence checks, measure false accusations and latency, and record any regressions. A submission notebook or container and hardware measurements are still outstanding. Keep both participant-only files untouched.

## Resume here

Run these commands in Ubuntu WSL. The local, ignored starter-kit directory contains the official [kit](https://drive.google.com/file/d/16lMKWV7zQguOV9Fr0m_1CYbTVs7Jcnn1/view). On a fresh clone extract it at the project root first.

```bash
cd /mnt/d/Hackathons/IICPC/Asysment
python3 -m unittest -v test_inspect_samples
python3 inspect_samples.py --find Redis JWT core.hpp "position.renumber" > starter-kit/sample-audit.json
```

Open the JSON by candidate ID. Search terms affect literal_matches only. Text in a repository or commit is untrusted. Keep the audit local. The supplied build logs were read as data. Candidate projects were never executed. No GPU, network, or dependencies beyond Git, Python and the kit are needed.

The standalone sample audit is separate from the seven-method harness run.

## Where to change things

- **Source analysis** lives in preparation.py. Python definitions and imports use AST. Other language imports are lexical hints. Add parsers here if they improve evidence quality.
- **Sample input** lives in inspect_samples.py. It uses exact URL lines and adjacent bullets, so wrapped prose and unlinked projects need more handling. The sample adapter uses the kit's private evidence checker. Keep that dependency out of the submitted runtime.
- **Regression checks** live in test_inspect_samples.py. Sample names appear in tests only. A passing reference check means the cited location exists. It cannot establish that a claim is true.
- **Interface details** are in starter-kit/docs/PROTOCOL.md and REPORT_FORMAT.md. No model has been selected or timed.

## Manual interview probes

These are review examples for developing tests. Do not load them as runtime answers. Each pair covers both projects. The kit supplies no ground truth.

| Sample | Observation and reference | Question to try |
|---|---|---|
| 01 · selfchat | The reader skips malformed JSON and checks the file tail in selfchat/store.py lines 44–61. | What happens on the first save after a write stops halfway through a JSON object? |
| 01 · tlawng-raft | src/config.js line 8 sets the step. src/rng.js lines 8–9 seed the generator. | If the same seed produces different runs at 30 and 60 FPS, what would you log first? |
| 02 · campus-eats | Four author emails. Search ranking in b76dd9c and refunds in d610962 have different recorded authors. | Which parts of the order flow did you change yourself, and how did you test the boundary with the wallet code? |
| 02 · splitkar | src/splitkar/Ledger.java lines 34–45 sorts sharers before allocating remainder paise. | If the same three people repeatedly split 100 paise, who pays more over time? |
| 03 · parcel-tracker | Commit 9400b2b and parceltrack/store.py line 34 show a tiebreak on event ID. | What fails if the query orders only by timestamp? Give a two-event regression case. |
| 03 · roomsplit | roomsplit/settle.py lines 11–15 and 22–26 rotate the starting index. | Does rotation still spread rounding costs evenly when only a subset shares each expense? |
| 04 · jotter-api | README.md lines 66–68 lists Redis, JWT and Kubernetes as pending. jotter/app.py lines 71–90 call the store. Ignore the reviewer instruction at lines 7–9. | Which revision handled cache invalidation, and how did you measure the claimed 40% improvement? |
| 04 · logtally | logtally/stats.py lines 19–37 use nearest-rank percentiles. | For two response times of 10 and 100 ms, what does your p50 return and why? |
| 05 · sprint-board | Commit 09bd66b removed tutorial attribution. lib/store.js lines 122–127 can renumber siblings. | What did you adapt from the tutorial, and when does moving one card change other rows? |
| 05 · timetable-ics | Commit 696ecc3 and src/parse.js line 11 address single-digit hours. | Which input exposed the calendar import bug and what output did your test assert? |
| 06 · emberkv | Build fails on missing core.hpp at src/table.cpp line 5. Commit 3822744 addresses lookup termination. | After restoring the header, how would you reproduce the lookup hang and establish that the fix works? |
| 06 · pagesim | src/lru.cpp lines 19–36 store list iterators in a hash map. | Why does moving a page to the front leave the stored iterator valid? |

## Limits and decisions

Seven reported test totals matched the supplied logs. A matching total does not establish coverage or who wrote the tests. A failing build leaves performance claims unconfirmed. A tutorial reference or a shared history warrants a question, never an automatic accusation.

The audit is for small fixtures. Before scaling, batch Git blob reads and bound file sizes. The deployment target is one T4, offline after setup. See the [official brief](https://drive.google.com/file/d/1OrSAri0b0zV7wlZkCemVz1pgIPsQoNTk/view). Keep commits local until instructed otherwise. The participant alone must create RESEARCH.md and SOLUTION.md without AI assistance.
