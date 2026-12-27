"""Find named things in a resume claim that the code and its history never mention.

No technology list: a term is any proper noun or acronym in the claim. Absence
alone is only a question to ask. A contradiction also needs the README to list
the term as unfinished and nowhere else.
"""
import os
import re
import subprocess

from src.interview.heuristics import disclose
from src.intelligence.code_analysis import LANGUAGES

DOCS = (":(exclude,icase)*.md", ":(exclude,icase)*.rst", ":(exclude,icase)README*",
        ":(exclude,icase)docs/**")
UNCHECKED = re.compile(r"^\s*[-*]\s+\[ \]")


def named_terms(claim):
    """Proper nouns and acronyms, skipping the sentence's first ordinary word."""
    found = []
    for match in re.finditer(r"(?<![\w-])[A-Za-z][A-Za-z0-9]*[+#]*(?![\w])", claim):
        word = match[0]
        capitals = sum(c.isupper() for c in word)
        starts = not claim[:match.start()].strip() or claim[:match.start()].rstrip().endswith((".", "!", "?"))
        skip = len(word) < 3 or not capitals or (starts and capitals < 2)
        if capitals:
            disclose("Resume term selection", f"{word}: {len(word)} characters, {capitals} capitals",
                     "At least 3 characters and 2 capitals at sentence start, 1 elsewhere.",
                     "Skip term." if skip else "Consider for repository lookup.",
                     "absence.named_terms excludes short abbreviations and ordinary sentence capitalization.")
        if skip:
            continue
        if word.lower() in {v.lower() for v in LANGUAGES.values()} or word in found:
            continue
        found.append(word)
    return found


def check_absence(root, claim):
    """Return [{term, contradicted, line}] for terms missing from all code and history."""
    terms = named_terms(claim)
    if not terms:
        return []
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", GIT_TERMINAL_PROMPT="0")

    def git(*args):
        return subprocess.check_output(["git", "-c", f"safe.directory={root}", *args], cwd=root,
                                       env=env, timeout=30).decode(errors="replace")

    if git("rev-parse", "--is-shallow-repository").strip() != "false":
        return []
    # Every file name and added line outside documentation, in any revision.
    history = git("log", "--format=", "--no-ext-diff", "--no-textconv", "-p", "HEAD",
                  "--", ".", *DOCS)
    seen = "\n".join(line for line in history.splitlines()
                     if line.startswith(("+", "diff --git"))).lower()
    readmes = []
    for path in git("ls-tree", "-rz", "--name-only", "HEAD").split("\0"):
        if path.rsplit("/", 1)[-1].lower().startswith("readme"):
            body = git("show", f"HEAD:{path}")
            readmes += [(path, n, line) for n, line in enumerate(body.splitlines(), 1)]
    findings = []
    for term in terms:
        if term.lower() in seen:
            continue
        word = re.compile(rf"(?<![a-z0-9]){re.escape(term)}(?![a-z0-9])", re.I)
        listed = [(p, n) for p, n, line in readmes if UNCHECKED.match(line) and word.search(line)]
        elsewhere = any(word.search(line) for _, _, line in readmes if not UNCHECKED.match(line))
        findings.append({"term": term, "contradicted": bool(listed) and not elsewhere,
                         "line": listed[0] if listed else None})
    return findings
