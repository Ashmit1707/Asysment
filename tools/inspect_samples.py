"""Read-only sample audit. Run from the project root with the official kit present."""
import argparse
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
from src.intelligence.code_analysis import source_facts
from src.intelligence.claim_verification import test_count_checks as check_counts

KIT = Path(__file__).resolve().parents[1] / "starter-kit"
sys.path.insert(0, str(KIT))
from harness.candidate import load_candidate, prepare_run_folder, start_params
from harness.gitutil import git_text
from harness.reference import Reference
from harness.validate import _Checker


def claims_by_url(text, urls):
    """Match consecutive project bullets after an exact repository link."""
    claims = {url: [] for url in urls}
    current = None
    for line in text.splitlines():
        line = line.strip()
        if line in claims:
            current = line
        elif current and line.startswith(("- ", "* ", "• ")):
            claims[current].append({"type": "resume", "quote": line[2:]})
        elif line:
            current = None
    return claims


def inspect_repo(repo, build, claims, terms):
    name = repo["name"]

    def git(*args):
        status, out, err = git_text(list(args), cwd=repo["path"])
        if status:
            raise RuntimeError(f"{name}: {err}")
        return out

    # Keep identity labels local to a repo. Commit metadata cannot prove ownership.
    authors = {}
    history = []
    for row in git("log", "--format=%H%x09%ae%x09%as%x09%s", "HEAD").splitlines():
        sha, email, date, subject = row.split("\t", 3)
        history.append({"author_group": authors.setdefault(email, len(authors) + 1),
                        "date": date, "subject": subject,
                        "evidence": {"type": "commit", "repo": name, "commit": sha}})

    log = Path(build["build_log_path"]).read_text(errors="replace")
    if build["run_output_path"]:
        log += "\n" + Path(build["run_output_path"]).read_text(errors="replace")
    signals = [{"type": "build", "repo": name, "quote": line}
               for line in log.splitlines()
               if re.search(r"fatal error:|^Ran \d+ tests?|^# tests \d+|^\d+ passed,", line)]

    matches, facts = [], []
    # Read tracked blobs from HEAD. Never follow symlinks or run candidate code.
    for entry in git("ls-tree", "-rz", "HEAD").split("\0"):
        if not entry.startswith("100"):
            continue
        meta, path = entry.split("\t", 1)
        body = git("cat-file", "blob", meta.split()[2])
        if "\0" in body:
            continue
        facts.extend(source_facts(name, path, body))
        if terms:
            for n, line in enumerate(body.split("\n"), 1):
                if any(term.casefold() in line.casefold() for term in terms):
                    matches.append({"text": line, "evidence": {
                        "type": "code", "repo": name, "path": path,
                        "start_line": n, "end_line": n}})
    # Deleted README text is a lead for a question, never an authorship verdict.
    removed = []
    for line in git("log", "--format=commit %H", "--no-ext-diff", "--no-textconv",
                    "--no-renames", "-U0", "-p", "HEAD", "--", ":(icase)README*").split("\n"):
        if line.startswith("commit "):
            sha = line.split()[1]
        elif line.startswith("-") and not line.startswith("--- ") and line[1:].strip():
            removed.append({"text": line[1:], "evidence": {
                "type": "commit", "repo": name, "commit": sha}})
    return {"repo": name, "claims": claims, "build": build["status"],
            "source_facts": facts, "test_counts": check_counts(claims, signals),
            "removed_readme_lines": removed,
            "run_exit_code": build["run_exit_code"], "build_signals": signals,
            "author_groups": len(authors), "history": history, "literal_matches": matches}


def audit(folder, terms=()):
    candidate = load_candidate(str(folder))
    with TemporaryDirectory() as tmp:
        data, _ = prepare_run_folder(candidate, tmp)
        params = start_params(candidate, data)
        resume = Path(params["resume"]["text_path"]).read_text()
        claims = claims_by_url(resume, [r["url"] for r in params["repos"]])
        builds = {b["repo"]: b for b in params["build_results"]}
        results = [inspect_repo(r, builds[r["name"]], claims[r["url"]], terms)
                   for r in params["repos"]]
        problems = []
        checker = _Checker("audit", Reference(tmp), [], problems, [])
        for result in results:
            refs = result["claims"] + result["build_signals"]
            for key in ("history", "literal_matches", "removed_readme_lines", "source_facts"):
                refs.extend(item["evidence"] for item in result[key])
            checker.evidence({"evidence": refs}, result["repo"])
        if problems:
            raise ValueError(problems)
        return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--find", nargs="+", default=[], help="literal search, including docs and comments")
    args = parser.parse_args()
    results = {p.name: audit(p, args.find) for p in sorted((KIT / "candidates").glob("candidate_*"))}
    if not results:
        parser.error("no sample candidates found")
    print(json.dumps(results, indent=2))
