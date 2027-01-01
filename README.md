# Asysment

Offline, evidence-grounded technical interviewer and candidate assessment engine, built for the IICPC / Asysment submission. The system prepares an interview from a candidate's resume, Git repositories, build results and job description, then produces traceable feedback, a final assessment and a candidate ranking.

**Default submission:** Python 3.11, CPU-only, deterministic rules. No API key, GPU, external inference service or network access is required at runtime after setup. Candidate source is inspected statically; it is never executed.

[Solution](SOLUTION.md) · [Research](RESEARCH.md) · [Architecture](doc/architecture.md) · [Latency and resource measurements](doc/LATENCY.md) · [Benchmarks](doc/benchmarks/)

## Quick start

Use Linux or WSL with Git, Python 3.11+ and Docker (for container evaluation). Setup requires internet to obtain the pinned image and parser packages; evaluation runs offline.

```bash
git clone https://github.com/Ashmit1707/Asysment.git
cd Asysment
docker build -t submission .
python3 -m tests.protocol --docker
```

The last command creates a synthetic Git repository and exercises all seven protocol methods, including ranking in a separate process. The container runs with networking disabled, a read-only filesystem and a read-only candidate-data mount. Expected output: `All seven methods completed over JSON lines.`

For direct, non-container execution from the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-parser.txt
unset ASYSMENT_MODEL
python -m unittest discover -s tests -v
python -m tests.protocol
python main.py
```

`main.py` reads one JSON request per line from stdin and writes one JSON response per line to stdout. It waits for input until EOF; use the protocol smoke test above for a self-contained demonstration.

## What it does

- **Preparation:** Extracts resume claims, maps project evidence to job requirements, checks supplied build results and identifies missing or contradictory evidence.
- **Interview:** Supports AI-only and human-in-the-loop copilot modes with up to ten questions, targeted follow-ups and explicit clarification of ambiguous answers.
- **Evidence verification:** Uses Python AST analysis, Tree-sitter and lexical checks for supported languages, plus read-only Git history, blame and diffs. Narrow counterfactual checks evaluate supported code changes without executing candidate code.
- **Assessment:** Separates technical understanding, design reasoning and ownership. Cites source paths, line numbers, commit identifiers and answer turns. Unresolved claims remain inconclusive rather than being treated as evidence of misconduct.
- **Ranking:** Compares supplied candidate reports against the shared job description. Required job-fit levels have double weight; deterministic tie-breaking uses corroborated ownership, required fit, understanding, design and candidate ID.

## Architecture

```mermaid
flowchart TD
    A["Resume · job description · Git checkout · build results"] --> B["Ingestion"]
    B --> C["Static analysis and claim verification"]
    C --> D["Interview planning"]
    E["Candidate answers / human questions"] --> F["Evidence-grounded evaluation"]
    D --> F
    F --> G["Notes and structured report"]
    G --> H["Job-fit ranking"]
    I["Optional local GGUF reviewer"] -. "Constrained interpretation only" .-> F
```

| Component | Location |
| --- | --- |
| Protocol adapter and `Interviewer` class | [main.py](main.py) |
| Input and repository ingestion | [src/ingestion/](src/ingestion/) |
| Code analysis, retrieval and claim verification | [src/intelligence/](src/intelligence/) |
| Questions, conversation, evaluation and ownership checks | [src/interview/](src/interview/) |
| Reports and ranking | [src/assessment/](src/assessment/) |
| Optional local model | [src/inference/](src/inference/) |
| Runtime image and pinned dependencies | [Dockerfile](Dockerfile), [requirements-parser.txt](requirements-parser.txt), [requirements-gpu.txt](requirements-gpu.txt) |
| Regression tests and protocol smoke test | [tests/](tests/) |
| Evaluation and reproduction tools | [tools/](tools/) |
| Technical documents, latency measurements and raw results | [doc/](doc/) |

## Integration interface

The organizer harness can load `main.py:Interviewer` or launch `python main.py` and use the JSON-lines adapter.

| Method | Parameters | Purpose |
| --- | --- | --- |
| `start` | `resume, repos, job_description, build_results, mode` | Prepare and return the candidate brief |
| `suggest` | None | Return the next question, or a null question when complete |
| `asked` | `question` | Record the actual question asked |
| `record` | `candidate_answer` | Evaluate and store the answer |
| `notes` | None | Retrieve interview notes |
| `report` | None | Produce the structured assessment |
| `rank` | `job_description, reports` | Rank previously produced reports |

Each line must be a JSON object with `method` and `params`. Responses contain either `result` or `error`. Create an interview with `start`, repeat `suggest → asked → record` (using `notes` as needed), then request `report`. A separate process may call `rank` with the collected reports.

Example start request (replace the paths with your mounted input paths):

```json
{"method":"start","params":{"resume":{"text_path":"/data/resume.txt"},"repos":[{"name":"warehouse","path":"/data/warehouse","url":"https://example.org/warehouse"}],"job_description":{"path":"/data/job.md"},"build_results":[{"repo":"warehouse","status":"success","run_exit_code":0,"build_log_path":"/data/build.log"}],"mode":"ai_only"}}
```

The example input paths do not need network access; the repository URL is metadata. For the human-assisted flow use `"mode":"copilot"`. See [tests/protocol.py](tests/protocol.py) and [tests/fixture.py](tests/fixture.py) for a complete runnable interaction and synthetic input files.

To launch the built submission with your own input directory:

```bash
docker run --rm -i --network none --read-only \
  -v "$PWD/starter-kit:/data:ro" submission
```

The paths in each request must match locations inside the container.

## Verification and reproduction

| Check | Command |
| --- | --- |
| Python syntax | `python -m compileall -q main.py src tools tests` |
| Unit and regression tests | `python -m unittest discover -s tests -v` |
| Seven-method JSON-lines smoke test | `python -m tests.protocol` |
| Offline container protocol test | `python -m tests.protocol --docker` (after building `submission`) |

[GitHub Actions](.github/workflows/tests.yml) runs the Python suite with the pinned grammar dependencies and the offline container smoke test.

If you have the organizer's starter kit, extract it into `starter-kit/` at the repository root. It is intentionally excluded from version control and the Docker build context. Then run:

```bash
python3 -m tools.check_briefs
python3 -m unittest -v tools.test_samples
bash tools/check-kit.sh
```

The kit script runs the supplied demo interviews in both modes and ranks the reports. Its results are interface and evidence-validation checks, not proof of real-world interview accuracy.

### Recorded CPU performance

The following are previously recorded results from [the final latency report](doc/LATENCY.md), not live measurements from this README. The benchmark used commit `b987d05`, WSL2 on a Ryzen 7 7840HS, six starter-kit candidates in both modes, and a network-disabled Docker runtime.

| Metric | Recorded result |
| --- | ---: |
| Interviews / rankings | 12 / 2 |
| Preparation (maximum, including container startup) | 1.440 s |
| Suggestion (maximum) | 3.142 ms |
| Answer recording (maximum) | 7.038 ms |
| Ranking (maximum) | 0.834 s |
| Peak Python RSS | 29.15 MiB |
| GPU VRAM (default CPU runtime) | 0 MiB |

See [raw final latency data](doc/benchmarks/finale/final-latency.csv) and the [research report](RESEARCH.md) for experimental methodology, historical comparisons and limitations.

## Optional GPU reviewer

The default submission does not use a model. On Linux x86-64 with NVIDIA CUDA support, an experimental local Qwen2.5 Instruct reviewer can be built separately. The model is fetched and checksum-verified at build time; runtime remains offline.

```bash
docker build --target gpu --build-arg MODEL_SIZE=1.5 -t asysment-gpu .
docker run --rm -i --network none --read-only --gpus all \
  -v "$PWD/starter-kit:/data:ro" asysment-gpu
```

Use `MODEL_SIZE=0.5` for the smaller supported model. The reviewer only assists interpretation through restricted outputs; deterministic Python checks retain control of evidence and scores. See [architecture](doc/architecture.md#optional-offline-classifier) for setup and benchmark details.

## Limitations

Authorship verdicts are evidence-backed assessments, not proof of a person's identity or original authorship. A reader with repository history may still answer accurately. Static checks are deliberately limited to supported patterns; unsupported or ambiguous cases abstain. Development and starter-kit observations are not independent estimates of real-world accuracy. The optional model is not required for the submission, and its historical performance should not be generalized to other hardware. A qualified human should review consequential decisions.

## Submission documents

- [SOLUTION.md](SOLUTION.md) — implementation, design decisions and reproducibility.
- [RESEARCH.md](RESEARCH.md) — experiments, trade-offs and threats to validity.
- [doc/architecture.md](doc/architecture.md) — technical details.
- [doc/LATENCY.md](doc/LATENCY.md) — performance methodology, CPU/GPU resource measurements.
- [doc/semantic-verifier.md](doc/semantic-verifier.md) — semantic verification approach.
- [doc/benchmarks/](doc/benchmarks/) — historical raw data and evaluation notes.

- [Qwen 7B experimental results](doc/benchmarks/qwen-7b/README.md) — archived CPU experiment measurements.
