# Asysment runtime

Run `python3 main.py` to use the seven-method JSON lines protocol. The harness can also load `main.py:Interviewer`. The runtime uses Python 3.11 or later, its standard library and Git. It needs no Python packages, model files or network calls.

## Data flow

1. `src/ingestion` reads the supplied resume, job description and Git checkout. Candidate applications are never executed.
2. `src/intelligence` finds calls and numeric conditions in source, links them to project claims and job requirements, and checks test totals against supplied logs. Python analysis uses the AST. Other supported languages use lexical matches.
3. `src/interview` plans questions, records the actual question and answer, and cites files, commits and answer turns. Boundary examples come from the operator and constant in a source condition. The interview budget is ten questions.
4. `src/assessment` assembles the final report. Ranking uses only the supplied reports and shared job description. Equal scores use candidate ID order.

These checks are conservative and rule-based. The code can miss paraphrases or unsupported constructs, and the presence of a call does not show that a path runs. A Git citation and a correct description can be reproduced by someone who studied a project. Treat the verdicts as estimates.

## Reproduce the checks

Run from the repository root on Linux or WSL.

```bash
python3 -m unittest discover -s tests -v
docker build -t submission .
python3 -m tests.protocol --docker
```

The Docker check mounts a synthetic Git repository read-only, disables networking and uses a new process for ranking. The image includes only the runtime. GitHub Actions runs these checks for pull requests and pushes to structured, interview-engine and main.

For local integration checks, extract the organizer kit to `starter-kit/`. It stays outside Git and the Docker context.

```bash
python3 -m tools.check_briefs
python3 -m unittest -v tools.test_samples
bash tools/check-kit.sh
```

The last command prints its temporary output directory. Placeholder answers produce inconclusive reports. These checks validate the interface and evidence locations. They do not measure interview accuracy.
