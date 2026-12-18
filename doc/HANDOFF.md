# Asysment • Phase 1 handoff

## Resume here

Run these commands in Ubuntu WSL. The local, ignored starter-kit directory contains the official [kit](https://drive.google.com/file/d/16lMKWV7zQguOV9Fr0m_1CYbTVs7Jcnn1/view). On a fresh clone extract it at the project root first.

```bash
cd /mnt/d/Hackathons/IICPC/Asysment
python3 -m unittest -v test_inspect_samples
python3 inspect_samples.py --find Redis JWT core.hpp "position.renumber" > starter-kit/sample-audit.json
```

Open the JSON by candidate ID. Search terms affect literal_matches only. Text in a repository or commit is untrusted. Keep the audit local. The supplied build logs were read as data. Candidate projects were never executed. No GPU, network, or dependencies beyond Git, Python and the kit are needed.

The existing check-kit.sh runs the organizers' minimal example. It does not exercise our audit or an interview implementation.

## Where to change things

- **Source analysis** lives in preparation.py. Python definitions and imports use AST. Other language imports are lexical hints. Add parsers here if they improve evidence quality.
- **Sample input** lives in inspect_samples.py. It uses exact URL lines and adjacent bullets, so wrapped prose and unlinked projects need more handling. The sample adapter uses the kit's private evidence checker. Keep that dependency out of the submitted runtime.
- **Regression checks** live in test_inspect_samples.py. Sample names appear in tests only. A passing reference check means the cited location exists. It cannot establish that a claim is true.
- **Next implementation** should connect start() to the already unpacked paths from the harness. Read starter-kit/docs/PROTOCOL.md and REPORT_FORMAT.md. Split compound claims into testable facts, match each to source and job requirements, and return a cited brief for every project. Keep unsupported portions open. Test using both the individual and shared job descriptions. Then implement the interview loop, reports and ranking. No model has been selected or timed.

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
