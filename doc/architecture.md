# Asysment runtime

Run `python3 main.py` to use the seven-method JSON lines protocol. The harness can also load `main.py:Interviewer`. The default runtime needs Python 3.11 or later and Git. The optional CUDA build adds a local classifier. Both run offline.

## Data flow

1. `src/ingestion` reads the supplied resume, job description and Git checkout. Candidate applications are never executed.
2. `src/intelligence` finds calls and conditions in source, links them to project claims and job requirements, and checks test totals against supplied logs. Python analysis uses the AST. Other supported languages use lexical matches.
3. `src/interview` plans questions, records the actual question and answer, and cites files, commits and answer turns. Boundary examples come from the operator and constant in a source condition. The interview budget is ten questions.
4. `src/assessment` assembles the final report. Ranking uses only the supplied reports and shared job description. Required levels count twice, preferred levels and each skill count once. This heuristic prioritizes the job's stated requirements. Confirmed authorship breaks equal totals, followed by required fit, understanding, design and candidate ID. Confirmed non-authorship ranks last.

The interviewer checks literal answers first, then common phrases such as “at least 17”. For calls the optional classifier can identify a function. The same function must win after the choices rotate. Python checks the selection against the cited code.

### Clarifying an ambiguous branch

For a simple guard the interviewer first tries deterministic interpretation. If the condition remains unclear, the optional local model sees the question, answer and surrounding lines with the tested line removed. It can suggest the kind of claim the candidate made, such as a direction, an exclusion or an effect. This label appears in `review.model` and can change the focus of the follow-up. It cannot verify the condition or establish a conflict. Without a model the same check uses neutral wording.

The interviewer uses the existing clarification slot when the question budget permits. The candidate supplies the literal integer threshold and predicts whether the branch runs one below, at and one above it. For `stock >= 12`, a complete answer is `12, no, yes, yes`. For a Python flag, the candidate supplies the required truth value and predicts outcomes for an empty and a nonempty string. For `if not stock:`, the answer is `falsy, yes, no`. These are checks of the local expression in isolation. They do not establish reachability through enclosing branches or actual runtime types.

The checker compares each answer against the parsed source condition. A complete match can demonstrate understanding. A condition alone gets partial credit. Incomplete prediction lists remain unresolved. A trace computed from a displayed condition earns understanding credit only. See the [paired diagnostic](benchmarks/guard-clarification/README.md).

### Context and scoring

For eligible non-ownership answers, the optional local reviewer receives the actual question, candidate answer and up to five source lines around the selected citation. The source excerpt is limited to 140 characters per line. The model can only return a fixed label or abstain. Python constructs the evidence, feedback and score. The optional `review` field on `record` separates the model suggestion from the final grade, evidence, missing detail and qualitative confidence. Confidence describes the check used and is not a calibrated probability.

Recognition of a call alone earns at most level 1. Level 2 requires a worked boundary example or a checked explanation. Checks include matching a negated condition and its literal return, checking directory sorting, or corroborating a contextual judgment by masking the named operation and classifying the remaining description against rotated alternatives. The two model checks share weights and can share errors.

When a question cites a line number, the interviewer includes the trimmed source line, removes comments and caps the excerpt at 120 characters. The scorer checks the question actually asked for the cited code, including code pasted into a reworded question. It tracks exposure by project, file and line.

A personal claim linked to a Python function through line history can earn ownership level 1. Author requires a verified revision claim and level 2 understanding tied to the same code. The candidate can demonstrate this by explaining an undisplayed mechanism or correctly predicting the effect of a change across two revisions. A project denial or unresolved ownership gap blocks Author. Every project must reach Author for the overall verdict.

The interviewer checks the change in Git history. A reader with access to that history can still claim another person's work and explain it correctly.

Line history uses Git blame's original filename when a file moved. If a supplied revision and path point outside the planned operation, the interviewer checks its first-parent diff for a surviving operation and asks about it after verifying line history. It checks one matching operation to bound Git work. A revision may contain several edits, so this operation may differ from the one the candidate intended. Contradictions invalidate the matching topic at that source location.

An explicit line number narrows this search to the named line. For a unique one-line replacement outside the planned operation, the interviewer asks what changed. The question shows the current line and withholds the parent version. A correctly ordered pair or an explicitly named addition earns at most level 1 understanding. This evidence alone cannot confirm authorship. Ambiguous explanations get a request for the old and new expressions when a turn is available.

For explicit ownership claims, the interviewer looks for named files, directories, local or remote-tracking branches and selected technologies in the supplied checkout. It asks for a revision or separate repository when an artifact is missing. An omitted branch, a renamed directory or a dependency without an obvious name can all cause a miss. The report records the gap without counting it as a contradiction.

The interviewer checks for a first-person assertion before looking up a revision. It abstains on recognized quotations, hypothetical claims, uncertainty about ownership, retractions and admissions of copied revisions. These language checks can miss indirect phrasing. When a candidate denies a project, the scheduler leaves room to confirm later denials within the ten-turn limit. See the [cross-candidate benchmark](benchmarks/stress/README.md) for exact replay failures, ranking results and holdout coverage.

### Evidence across turns

For a Java loop that skips a missing delimiter, the interviewer can combine an explanation of the skip with the operator and threshold given on the immediate follow-up. It checks the delimiter, variable and control flow in the source, then cites both answers. For a simple Java getter it looks for a unique definition returning the named field. The method establishes the return value. Additional claims about later formatting or display need separate evidence.

A measurement plan with a method, metric and varying workload can earn level 2 in design reasoning. With the optional reviewer enabled, an explanation of a problem, benefit, cost and alternative can earn level 3 when linked to a checked change in Git history. A trade-off sentence or self-reported measurements alone earn neither level 3 nor level 4. Design answers never contribute to ownership or the Author verdict.

### Repeatable interview tests

Run `python3 -m unittest tests.test_interview_evidence -v` for a self-contained example. The fixture creates a small Git repository with a Java parser, a getter and a SQLite schema. The tests exercise correct and incorrect explanations, omitted artifacts, follow-ups and scoring without requiring a person to claim unfamiliar work.

For human testing, use a project the participant knows. For an unfamiliar example, show the source excerpt and relevant project facts first. Treat it as a comprehension exercise and leave personal authorship unassessed.

Generated numeric questions specify integer inputs. This lets the evaluator accept adjacent bounds such as `x > 7` and `x >= 8`. For a custom question without that scope it asks for clarification. The evaluator recognizes English numbers from zero through twenty. Uncertain wording can block even a literal match. See the [semantic evaluation](benchmarks/semantic-followup/README.md) for results and limits.

The code can miss equivalent expressions. A call site alone does not prove execution. Someone who studied a project could reproduce a Git citation and a correct explanation. Treat verdicts as estimates.

### Python expression questions

The interviewer can ask about these additional source patterns. Each question cites one line. Each check uses the source operands and a small set of supported phrases. Both runtime configurations use the same checks.

| Source pattern | What a supported explanation must identify |
|---|---|
| `if ready:` or `if not ready:` | Which flag triggers the branch and its required state |
| `fee = min(subtotal * 0.025, 90)` | The input, percentage, and cap. The analyzer also handles an uncapped product and a floor expressed with `max`. |
| `kept = [x for x in orders if x.active]` | Which items remain or which are omitted. A negated attribute reverses the selection. |

Percentage checks support a literal fractional multiplier and an optional nonnegative integer bound. They assume conventional numeric operations and builtin `min` and `max`. Name binding is checked conservatively within the file. List checks require a single source name, a single attribute condition and an unchanged item. Compound predicates, transformed items and multiline assignments fall outside these checks. Unrecognized answers prompt clarification when the interview budget allows.

## Optional offline classifier

The standard submission build uses rules. The two configurations gave identical results on the cross-candidate benchmark. The [latency report](LATENCY.md) records the resource cost of each. To try the GPU image, build with BuildKit on Linux x86-64 and use an NVIDIA runtime.

```bash
docker build --target gpu --build-arg MODEL_SIZE=1.5 -t asysment-gpu .
docker run --rm -i --network none --gpus all asysment-gpu
```

For a local benchmark in a Python 3.11 Linux environment with CUDA driver access and libgomp, run the following from the project root. Only setup needs internet. The build and runtime check the GGUF hash. An invalid model stops startup.

```bash
python -m pip install -r requirements-gpu.txt
mkdir -p .local
python -m tools.fetch_model 1.5 .local/qwen.gguf
export ASYSMENT_MODEL="$PWD/.local/qwen.gguf"
python -m tools.benchmark_semantic
python -m tools.benchmark_semantic --review
unset ASYSMENT_MODEL
```

Use `0.5` for the smaller Qwen2.5 Instruct Q4_K_M weights. Revisions and checksums live in `src/inference/local.py`. The benchmark runs each case twice. Its latency measures answer evaluation, excluding model loading. The GPU reading covers the whole device after evaluation and can miss peak usage.

### Local measurements

See the [December baseline](benchmarks/127133a/README.md) for raw results, error counts and final comparison commands.

On an RTX 3050 6 GB laptop in WSL, the original literal evaluator matched 26 of 56 synthetic development labels. Language rules matched 46. Adding Qwen2.5 0.5B to the rules matched 50 and adding 1.5B matched 53. The 1.5B hybrid matched 14 of 16 separate function descriptions, leaving two valid answers unclear. It made no incorrect verifications or contradictions on these sets. The development cases informed the rules and prompts. Neither set measures real interview accuracy or authorship.

The 1.5B development run loaded in 1.35 seconds. Its hybrid pass took 132 ms at the 95th percentile after warmup. Peak process RSS was 1,355 MiB and the device reported 1,377 MiB in use after evaluation. These measurements do not predict T4 performance.

## Reproduce the checks

Run from the repository root on Linux or WSL.

```bash
python3 -m unittest discover -s tests -v
docker build -t submission .
python3 -m tests.protocol --docker
```

The Docker check mounts a synthetic Git repository read-only, disables networking and uses a new process for ranking. The image includes only the runtime. GitHub Actions runs these checks for pull requests and pushes to structured, interview-engine, finale and main.

For local integration checks, extract the organizer kit to `starter-kit/`. It stays outside Git and the Docker context.

```bash
python3 -m tools.check_briefs
python3 -m unittest -v tools.test_samples
bash tools/check-kit.sh
```

The last command prints its temporary output directory. Placeholder answers produce inconclusive reports. These checks validate the interface and evidence locations. They do not measure interview accuracy.
