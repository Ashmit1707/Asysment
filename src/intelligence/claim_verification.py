from pathlib import Path
import re

from src.interview.heuristics import disclose
from src.ingestion.repository import scan
from src.intelligence.absence import check_absence
from src.intelligence.rework import latest_rework
from src.intelligence.retrieval import linked, select_operations
from src.intelligence.code_analysis import LANGUAGES, symbols


def test_count_checks(claims, signals):
    """Check only counts reported by a runner, never authorship or test coverage."""
    checks = []
    for claim in claims:
        match = re.search(r"\b(\d+)\s+(?:(?:unit|unittest|api|and)\s+)*tests\b",
                          claim["quote"], re.I)
        if not match:
            continue
        expected = int(match[1])
        counts = []
        for signal in signals:
            found = re.match(r"(?:Ran (\d+) tests?\b|# tests (\d+)$|(\d+) passed, (\d+) failed)",
                             signal["quote"])
            if found:
                counts.append((sum(int(v) for v in found.groups() if v), signal))
        observed = counts[0][0] if len(counts) == 1 else None
        disclose("Reported test count", f"Claimed {expected}, runner totals {[v for v, _ in counts]}",
                 "Exactly one runner total equal to the claim.",
                 "Unresolved." if observed is None else ("Matches." if expected == observed else "Conflicts."),
                 "claim_verification.test_count_checks compares a single runner summary to the resume.")
        checks.append({"claimed_count": expected, "runner_count": observed,
                       "matches": None if observed is None else expected == observed,
                       "evidence": [claim] + [s for _, s in counts]})
    return checks



def prepare_project(repo, build, bullets, needs):
    name = repo["name"]
    facts, pending, contributors, provenance, leads = scan(repo)
    statements, claims, conflicts = [], [], []
    missing = []
    build_ref = {"type": "build", "repo": name}
    signals = []
    for key in ("build_log_path", "run_output_path"):
        if build.get(key):
            for line in Path(build[key]).read_text(errors="replace").splitlines():
                if re.search(r"^Ran \d+ tests?|^# tests \d+|^\d+ passed,|fatal error:", line):
                    signals.append(dict(build_ref, quote=line))
    if build["status"] == "failure":
        error = next((s for s in signals if "fatal error:" in s["quote"]), None)
        message = "Build failed. " + (error["quote"] if error else "Ask how to reproduce the failure.")
        statements.append({"text": message, "evidence": [error or build_ref]})
    if build.get("run_exit_code") not in (None, 0):
        statements.append({"text": "The supplied run exited unsuccessfully.", "evidence": [build_ref]})
    if provenance:
        statements.append({"text": "A README edit removed a possible source credit. Ask what was adapted.",
                           "evidence": [provenance]})
    disclose(f"Commit author addresses for {name}", len(contributors), "> 1 distinct address",
             "Ask about division of work." if len(contributors) > 1 else "No shared-work prompt.",
             "claim_verification.prepare_project uses distinct Git addresses to flag possible collaboration.")
    if len(contributors) > 1:
        statements.append({"text": "Commits use different author addresses. Clarify the division of work.",
                           "evidence": contributors})

    chosen = select_operations(leads, bullets, needs)
    for kind, (value, ref) in chosen.items():
        words = symbols(value + " " + ref["path"])
        facts[f"{kind} {value}"] = ("|".join(sorted(words)), ref)
    checked = set()
    for bullet in bullets:
        quote = {"type": "resume", "quote": bullet}
        matches = linked(bullet, facts)
        refs = list(matches.values())
        for key, ref in pending.items():
            if key in symbols(bullet) and key not in checked:
                checked.add(key)
                refs.append(ref)
                statements.append({"text": f"The README lists {key.upper()} as unfinished. Check the revision.",
                                   "evidence": [quote, ref]})
        # Keep personal credit, deployment, and benchmark claims open even when
        # the implementation contains a related construct.
        unresolved = {"claim": bullet, "status": "unverifiable", "evidence": [quote, *refs]}
        claims.append(unresolved)
        for found in check_absence(Path(repo["path"]), bullet):
            # Absence alone misreads renamed formats and negations, so it is never asked.
            if not found["contradicted"]:
                continue
            path, line = found["line"]
            if found["term"] not in missing:
                missing.append(found["term"])
            refs = [quote, dict(type="code", repo=name, path=path, start_line=line, end_line=line)]
            claims.append({"claim": f"{found['term']}: none in code or history; the README lists it as unfinished.",
                           "status": "contradicted", "evidence": refs})
            statements.insert(0, {"text": f"Not found in code or history: {found['term']}", "evidence": refs})
        for check in test_count_checks([quote], signals):
            if check["matches"] is not None:
                status = "verified" if check["matches"] else "contradicted"
                if not check["matches"]:
                    conflicts.append(f"For {name}, the resume says {check['claimed_count']} tests, "
                                     f"but the test log shows {check['runner_count']}.")
                if re.fullmatch(r"\d+ tests\.?", bullet, re.I):
                    unresolved.update(status=status, evidence=check["evidence"])
                else:
                    claims.append({"claim": f"The supplied test run reports {check['claimed_count']} tests.",
                                   "status": status, "evidence": check["evidence"]})

        for label, ref in matches.items():
            if label not in checked and (label.startswith("branch ") or label == "Docker build definition"):
                detail = ("The code checks " + label[7:] if label.startswith("branch ")
                          else "The repository contains a Docker build definition.")
                claims.append({"claim": detail, "status": "verified", "evidence": [quote, ref]})
                checked.add(label)

    languages = [key for key in facts if key in LANGUAGES.values()]
    features = [key for key in facts if key not in languages and key != "Test source"]
    for label, (_, ref) in facts.items():
        statements.append({"text": f"{label} in {ref['path']} at line {ref['start_line']}.",
                           "evidence": [ref]})
    hits = []
    for need in needs:
        label = need["quote"].split(":")[0].rstrip(".")
        related = linked(label, facts)
        if related:
            hits.append((label, need["optional"]))
            statements.append({"text": f"Probe {label} using {', '.join(related)}.",
                               "evidence": [{"type": "job_description", "quote": need["quote"]},
                                            *related.values()]})
    rework = latest_rework(Path(repo["path"]), require_effect=True)
    if not rework:
        # A surviving replacement can support a design discussion without a predicted outcome.
        rework = latest_rework(Path(repo["path"]))
    if rework:
        statements.append({"text": f"Commit {rework['sha']} replaced earlier code.",
                           "evidence": [dict(type="code", repo=name, path=rework["path"],
                                             start_line=rework["line"], end_line=rework["line"]),
                                        dict(type="commit", repo=name, commit=rework["sha"])]})
    overview = ", ".join(languages) or "Source language unresolved"
    if features:
        overview += " — " + ", ".join(features)
    relevance = ("Interview topics include " + ", ".join(label for label, _ in hits)
                 if hits else "No direct requirement match found. Ask about transferable skills.")
    if missing:
        conflicts.insert(0, f"The resume mentions {', '.join(missing)} for {name}. "
                         "The README lists this work as unfinished, and it is missing from the code and its history.")
    for statement in statements:
        if not any(ref["type"] in ("code", "commit") for ref in statement["evidence"]):
            statement["text"] += " No code or history reference available."
    project = dict(name=name, repo=name, build_status=build["status"], claims=claims, conflicts=conflicts,
                   overview=overview, relevance=relevance, statements=statements)
    if rework:
        project["rework"] = rework
    if "call" in chosen:
        target, anchor = chosen["call"]
        # Offer only names observed in the same file. Keep the target unmarked.
        names = {value for kind, value, ref in leads
                 if kind == "call" and ref["path"] == anchor["path"] and value != target}
        alternatives = sorted(value for value in names if len(value) <= 64)
        disclose(f"Call choices for {name}",
                 f"{len(target)} target characters, {len(names)} alternatives, {len(alternatives)} eligible",
                 "Names up to 64 characters, first six distinct alternatives in lexical order.",
                 f"{1 + min(6, len(alternatives)) if len(target) <= 64 else 0} choices retained.",
                 "claim_verification.prepare_project bounded call identification prompt.")
        if len(target) <= 64:
            project["operation_choices"] = sorted([target, *alternatives[:6]])
    project["requirement_matches"] = {"required": sum(not optional for _, optional in hits),
                                      "preferred": sum(optional for _, optional in hits)}
    return project
