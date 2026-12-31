# SOLUTION.md — Asysment

## 1. Executive Summary

**Asysment** is an offline, deterministic technical interviewer and candidate assessment engine implemented in Python 3.11+ (`main.py:Interviewer`). It conducts structured, evidence-grounded interviews over a candidate's resume, a shared job description, and a read-only Git checkout—**without ever executing candidate code**.

By default, Asysment runs purely on **CPU with deterministic rules** inside a network-disabled Docker container (`--network none`), supporting the full seven-method JSON-lines protocol (`start`, `suggest`, `asked`, `record`, `notes`, `report`, `rank`). Every score, contradiction, and authorship decision is backed by exact file paths, line numbers, Git commit references, and cited candidate answer turns.

---

## 2. System Architecture

The runtime is organized into four packages under `src/`:

1. **Ingestion (`src/ingestion/`)**
   - `resume.py`, `job_description.py`, and `repository.py` load the supplied resume, job description, and read-only Git repository.
   - Candidate code is never executed, imported, or run in subprocesses.

2. **Intelligence (`src/intelligence/`)**
   - `code_analysis.py` & `brace_syntax.py`: Extracts function calls, conditions, and boundary expressions. Python analysis uses the AST; other supported languages use lexical/brace-aware matching.
   - `absence.py`: Flags contradicted resume terms only when a term is absent from every non-doc file and commit, listed as unchecked in a README, and mentioned nowhere else in the README.
   - `rework.py`: Identifies surviving commits that reworked logic lines to prioritize meaningful history-based questions over generic trivia (without relying on commit messages).
   - `claim_verification.py` & `retrieval.py`: Links source artifacts to resume claims and job requirements, and checks reported test totals against supplied logs.

3. **Interview Engine (`src/interview/`)**
   - `session.py`: Schedules one question at a time within a **10-turn budget**, asks a follow-up when a clarification slot is available, and advances cleanly when a candidate says *"I don't know."*
   - `questions.py`: Generates targeted probes (guards, numeric thresholds, Python expressions, commit-history diffs) and embeds trimmed, comment-free source lines capped at 120 characters.
   - `ownership.py`: Verifies first-person claims against Git blame (handling renames via original filenames) and first-parent diffs.
   - `edit_effect.py`: Deterministically compares a single literal edit across parent and current revisions on a safe boundary input without executing repository code.
   - `evaluation.py`, `context.py`, `expressions.py`, `heuristics.py`, `design.py`: Scores candidate answers, prevents displayed code echoes from counting as ownership evidence, tracks exposure by project/file/line, and separates technical comprehension from authorship.
   - `semantic.py`: Optional interface to the local Qwen2.5 GGUF reviewer (`src/inference/local.py`).

4. **Assessment & Ranking (`src/assessment/`)**
   - `report.py`: Emits the structured candidate report with explicit evidence, missing details, qualitative confidence, and authorship verdicts.
   - `ranking.py`: Ranks candidates using only the supplied reports and shared job description:
     - Required skill levels count **2×**; preferred levels and individual skills count **1×**.
     - Tie-breakers in order: **confirmed authorship → required fit → understanding → design → candidate ID**.
     - Confirmed non-authorship ranks **last**.

---

## 3. Core Design Decisions & Guardrails

### Never Execute Candidate Code
All analysis is static (Python AST, lexical matching for brace languages, and `git` read-only inspection via blame/diff). The container runs with `--network none` and read-only mounts for candidate data.

### Strict Separation of Understanding vs. Authorship
- **Call recognition alone** earns at most **understanding level 1**.
- **Level 2 understanding** requires a worked boundary example (e.g., for `stock >= 12`, supplying `12, no, yes, yes`) or a verified mechanism explanation.
- **Ownership level 1** requires a first-person claim linked to a file/function via Git blame.
- **Author verdict** requires a verified revision claim **plus** level 2 understanding tied to the *same* code (e.g., explaining an undisplayed mechanism or predicting an edit effect across two revisions).
- **Anti-echo protection:** Tracing a guard that was already displayed in the prompt can earn understanding credit only—never authorship credit.
- **Design reasoning** (measurement plans with method, metric, and varying workload) earns up to level 2 in rules mode (level 3 only with the optional reviewer tied to a checked Git change) and never contributes to ownership.

### Abstention Over Hallucination
- Recognizes quotations, hypothetical claims, uncertainty, retractions, and admissions of copied revisions before asserting ownership.
- Missing artifacts (e.g., omitted branches, renamed directories, unnamed dependencies) are recorded as gaps rather than contradictions.
- Incomprehensible or incomplete answers remain **unresolved/Inconclusive** rather than triggering false accusations.

### Optional Offline Local Model (`asysment-gpu`)
The Dockerfile includes an optional `--target gpu` stage bundling checksum-verified **Qwen2.5 Instruct Q4_K_M** (`0.5B` or `1.5B`) via `llama-cpp-python`. When enabled, the model is strictly constrained to return a fixed label or abstain (`{"abstain": true}` or indexed span pointers). Python independently generates citations, verifies temporal/polarity rules, and sets all scores. **Rules remain the default submission runtime.**

---

## 4. Performance & Resource Footprint

Final offline Docker CPU measurements at commit `b987d05` across all 6 starter-kit candidates in copilot and AI-only modes (12 interviews, 2 rankings, `--network none`, read-only mounts, WSL2 Ryzen 7 7840HS):

| Method | Calls | Mean | Maximum |
| --- | ---: | ---: | ---: |
| `start()` (incl. container startup) | 12 | 1.286 s | 1.440 s |
| `suggest()` | 36 | 1.771 ms | 3.142 ms |
| `asked()` | — | — | 3.858 ms |
| `record()` | — | — | 7.038 ms |
| `notes()` | — | — | 1.930 ms |
| `report()` | — | — | 2.706 ms |
| `rank()` | 2 | 0.825 s | 0.834 s |

- **Peak Python RSS:** 29,852 KiB (**29.15 MiB**) via `getrusage`.
- **Largest sampled container memory peak:** 20,940 KiB (**20.45 MiB**).
- **GPU / VRAM usage (default CPU image):** **0 MiB**.
- **Determinism:** Two independent AI-only runs of `candidate_01` produced identical briefs, suggestions, feedback, notes, and reports.

For comparison, the historical `a3e6bf7` GPU image (`asysment-gpu` with Qwen2.5 1.5B) required up to **8.659 s** preparation, **1,391,772 KiB (~1.33 GiB)** peak Python RSS, and **1,375 MiB** sampled VRAM.

---

## 5. Verification & Reproduction

From the repository root on Linux/WSL:

```bash
# 1. Unit tests (158 baseline tests passing on Linux at 6727dbd)
python3 -m unittest discover -s tests -v

# 2. Build and run offline Docker protocol check
docker build -t submission .
python3 -m tests.protocol --docker

# 3. Starter-kit integration checks (when starter-kit/ is present locally)
python3 -m tools.check_briefs
python3 -m unittest -v tools.test_samples
bash tools/check-kit.sh
```
