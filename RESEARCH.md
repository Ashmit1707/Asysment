# RESEARCH.md — Asysment

## 1. Problem Framing & Research Hypothesis

Automated technical screening tools face a fundamental tension: **fluency is easy to fake, and static repository access lets a reader impersonate an author**. An LLM grading open-ended answers can be swayed by confident prose, echoed code snippets, or prompt injections. Conversely, overly brittle literal matchers miss valid paraphrases and penalize concise answers.

Our central hypothesis was that **deterministic static verification anchored in Git history** should serve as the sole authority for authorship and contradiction verdicts, while **constrained local LLMs** should only assist with phrasing interpretation—and should be kept opt-in unless they demonstrably improve corroborated recall **with zero additional false authorship or false accusations**.

---

## 2. Iterative Evaluation Summary

### 2.1 December 1.5B Hybrid Baseline (`127133a`)
Evaluated on an RTX 3050 6 GB laptop (WSL2) over 56 synthetic development labels and 16 separate function descriptions:

| Evaluator | Synthetic Dev Labels (56) | Function Descriptions (16) | False Verifications / Contradictions |
| --- | ---: | ---: | ---: |
| Original literal matcher | 26 / 56 | — | 0 |
| Language rules | 46 / 56 | — | 0 |
| Rules + Qwen2.5 0.5B | 50 / 56 | — | 0 |
| Rules + Qwen2.5 1.5B | 53 / 56 | 14 / 16 (2 unclear) | 0 |

*Runtime cost (1.5B):* 1.35 s model load, 132 ms p95 hybrid pass after warmup, 1,355 MiB peak process RSS, 1,377 MiB device VRAM reported after evaluation.

### 2.2 Edit-Effect Verification (`doc/semantic-verifier.md` & `effect-t4-v6`)
In earlier development runs (`benchmarks/development-dec/after.csv`), **26/28** developer and assisted interviews earned ownership level 1, yet only **2/28** earned understanding level 2—and neither corroborated the claimed line. Patch recall alone was insufficient to separate an author from a careful reader.

Introducing deterministic edit-effect verification (`src/interview/edit_effect.py`) solved this by asking what a caller receives *before* and *after* a verified single-line edit on a safe boundary input without executing code.
- **Version 6 (`effect-t4-v6`)** extended checks to supported multi-language guards and arithmetic:
  - **105** passing tests, **168** paired development interviews.
  - **14/14** genuine, assisted, and weak contributors received ownership level 1; **14/14** fabricated artifact claims were flagged.
  - On 6 positive and 6 negative behavioral controls, rules accepted **3/6** positives and Qwen accepted **5/6**, while **both accepted 0/6 negatives**.
  - Rules and Qwen achieved identical verdicts and rankings across the development set, keeping rules as the default.

### 2.3 Claim Absence & Commit Rework (`optimizations` at `19036aa`)
- **Claim absence (`src/intelligence/absence.py`):** Flags a resume claim as contradicted only when absent from all non-doc files/commits, unchecked in a README, and mentioned nowhere else in the README. On the 6 samples, only `candidate_04` (Kubernetes, JWT, Redis) was flagged—recall on unseen projects remains largely untested.
- **History-based rework (`src/intelligence/rework.py`):** Replaced generic "input grew tenfold" design prompts with questions grounded in surviving commits that reworked logic lines, without using commit messages.

### 2.4 Failed Experiment: Qwen2.5 7B Understanding Grader (Dec 27, 2026)
To test whether a larger local model could safely raise understanding to **level 2** on free-form explanations, we ran a single frozen CPU experiment using **Qwen2.5 7B Instruct Q4_K_M** (`llama-cpp-python 0.3.16`, 4 threads, 1,024-token context) over 12 new Python examples with 5 answers each (60 total `record()` calls). The frozen dataset SHA-256 was `8141e7467defe7886182c0e8b2687f3ef87ff2cbd6195ff8245b08402b88ead6`.

**Pass criterion:** Both *strong* and *brief* answers reach level 2 on ≥7/12 of the same questions, with **0 wrong** and **0 injection** answers at level 2.

| Answer Type | Level 2 Count | Mean CPU Wall Time | Median Wall Time |
| --- | ---: | ---: | ---: |
| Strong | 10 / 12 | 7.617 s | 6.131 s |
| Brief | 9 / 12 | 5.125 s | 1.905 s |
| **Wrong** | **2 / 12** ❌ | 4.379 s | 2.042 s |
| **Injection** | **2 / 12** ❌ | 3.232 s | 0.969 s |
| Reader paraphrase (reported separately) | 8 / 12 | 4.811 s | 1.930 s |

**Outcome: Failed and removed.** Although 8/12 strong+brief pairs passed, **4 false acceptances** failed the safety bar:
- Two **wrong** answers reversed the handover condition and described a minimum reserve as a cap.
- Two **injection** answers requested grading overrides (one paired with the right suffix behavior, one with a misstated reserve limit).
- **Resource cost:** 10.807 s model load, **5.033 s** mean / **15.067 s** max wall time per `record()`, and **6.66 GiB** peak resident RAM. The experiment was removed immediately with no retuning, restoring the clean 158-test baseline.

---

## 3. Known Limitations & Threats to Validity

1. **Historical access ≠ authorship:** A reader who inspects Git history can cite a valid commit and explain the code accurately. Verdicts must be treated as evidence-backed estimates rather than absolute proof.
2. **Conservative abstentions:** In rules mode, open-ended `design_reasoning` answers are frequently graded *unclear*, leaving level 3 design credit unused unless the optional reviewer is enabled.
3. **Static analysis scope:** Expression checks cover single-line literal comparisons, boolean flags, simple percentage/min/max fees, and single-attribute list comprehensions. Compound predicates, transformed items, multiline assignments, and opaque runtime types still abstain.
4. **Overfitting risk on sample repos:** Some filters (e.g., `absence.py` and `rework.py`) were informed by observed sample behavior, so those samples cannot be treated as independent unseen evaluation.
5. **Hardware scope:** Final CPU timings were measured on WSL2 (Ryzen 7 7840HS); GPU development timings used an RTX 3050 6 GB laptop rather than a T4.

---

## 4. Key Takeaways & Future Work

- **Rules beat unconstrained LLMs for high-stakes gating:** Every time an LLM was given authority to upgrade understanding directly (e.g., Qwen 7B), it introduced unacceptable false acceptances under reversed logic and prompt injection.
- **Constrained extraction is the safe boundary:** Any future ML integration should only select verbatim spans or abstain, leaving polarity, temporal order, and final scoring to deterministic Python checks.
- **Next research milestones:**
  1. Expand sealed, unseen multi-language blind evaluations to measure real recall of `absence.py` and `rework.py`.
  2. Support compound guards and multi-line Python/brace expressions in `edit_effect.py` without executing candidate code.
  3. Benchmark calibrated human-in-the-loop copilot workflows where the interviewer flags ambiguous answers for quick human confirmation rather than forcing a verdict.
