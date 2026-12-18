"""Offline preparation. Treat project files as data, never load their modules."""
import ast
import os
from pathlib import Path
import re
import subprocess

from preparation import LANGUAGES, test_count_checks


def resume_projects(text, repos):
    def normalized(url):
        return url.rstrip("/").removesuffix(".git")

    by_url = {normalized(r["url"]): r["name"] for r in repos}
    projects = {r["name"]: [] for r in repos}
    current = None
    in_projects = False
    title = None
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if re.fullmatch(r"(?:technical |selected |personal )?projects:?", line, re.I):
            in_projects, current, title = True, None, None
            continue
        if line.isupper() and not line.startswith(("-", "*", "•")) and "://" not in line:
            in_projects, current, title = False, None, None
            continue
        links = re.findall(r'https?://[^\s)>]+', line)
        if links and not line.startswith(("-", "*", "•")):
            link = normalized(links[0].rstrip(".,"))
            current = by_url.get(link)
            if not current and in_projects:
                current = title or link
                projects.setdefault(current, [])
            title = None
        elif line.startswith(("- ", "* ", "• ")):
            if current is None and in_projects and title:
                current = title
                projects.setdefault(current, [])
            if current:
                projects[current].append(line[2:].strip())
        elif raw[:1].isspace() and current and projects[current]:
            projects[current][-1] += " " + line
        else:
            current, title = None, line
    return projects


def requirements(text):
    """Retain original JD quotes for evidence, including wrapped bullets."""
    lines = text.splitlines()
    section = r"^#+\s+(?:requirements|qualifications|skills)\b"
    has_section = any(re.match(section, l, re.I) for l in lines)
    active = not has_section
    optional = False
    items = []
    continuing = False
    for raw in lines:
        line = raw.strip()
        if line.startswith("#"):
            active = not has_section or bool(re.match(section, line, re.I))
            continuing = False
        elif re.match(r"(nice to have|preferred|must have|required)\b", line, re.I):
            active, optional, continuing = True, line.lower().startswith(("nice", "preferred")), False
        elif active and line.startswith(("- ", "* ", "• ")):
            items.append({"quote": line[2:], "optional": optional})
            continuing = True
        elif continuing and line:
            items[-1]["quote"] += " " + line
        else:
            continuing = False
    if not items:
        return [{"quote": l.strip(), "optional": False} for l in lines
                if l.strip() and not l.strip().startswith("#")]
    return items


# Each rule identifies a narrow construct, never proficiency or authorship.
# Terms link that construct to differently phrased questions or requirements.
RULES = [
    (r"^\s*(?:export\s+)?const\s+\w+\s*=\s*1\s*/\s*60\s*;", "A 1/60 constant", "1/60|timestep"),
    (r"\b(?:localStorage|sessionStorage)\b", "Browser storage access", "browser|storage|score|storing data"),
    (r"\b(?:BaseHTTPRequestHandler|ThreadingHTTPServer)\b", "HTTP server components", "http|api|rest|endpoint|backend"),
    (r"^CREATE (?:UNIQUE )?INDEX\b.*\([^)]*,", "Multi-column SQL index", "index|sql|database|schema"),
    (r"\b(?:REFERENCES\s+\w+\s*\(|FOREIGN KEY\b)", "Foreign key declaration", "foreign key|sql|schema"),
    (r"\b(?:public|private)\s+\w+\s+refund\(", "Refund method", "refund|payments|wallet"),
    (r"\b(?:getPrice\w*|price)\b.*>\s*\w+", "Price comparison", "price|filter"),
    (r"\b(?:\w+\.)?\w+\(\)\s*%\s*\w+\.size\(", "Integer remainder calculation", "split|rounding|divide|paise|remainder"),
    (r"\bskipped\s*\+=\s*1", "Skipped record counter", "malformed|skipped|data quality"),
    (r"\bRRULE:FREQ=WEEKLY", "Weekly recurrence rule", "weekly|repeating|icalendar"),
    (r"\b\w+\[offset\s*:\s*offset\s*\+\s*limit\]", "Offset and limit pagination", "pagination|search"),
    (r"\b\w+\[.+?\]\.state\s*=\s*(?:DELETED|TOMBSTONE)\s*;", "Deleted hash slot marker", "hash table|tombstone|data structures"),
    (r"\b(?:std::)?list<[^>]+>::iterator", "Linked list iterator", "linked list|lru|data structures"),
    (r"""^\s*with open\(.+?,\s*['"]a['"]""", "Append-mode file access", "append-only|storing data|file"),
    (r"\bORDER BY\b.*\bDESC\b.*\bDESC\b", "SQL orders rows by two descending keys",
     "sql|subquery|latest|status|ordering|database"),
    (r"\b(?:sqlite3\.connect|CREATE TABLE)\b", "SQLite connection or SQL table definition",
     "sqlite|sql|database|schema|storing data"),
    (r"\b(?:do_GET\(|createContext\(|http\.createServer\(|@.*\.get\()", "HTTP request handling",
     "http|api|rest|endpoint|backend"),
    (r"\b(?:json\.loads?\(|JSON\.parse\()", "JSON parsing", "json|data quality|parsing|file"),
    (r"\b(?:json\.dumps?\(|JSON\.stringify\()", "JSON serialization", "json|storing data|export"),
    (r"\b(?:divmod\(|\w+\s*%\s*\w+\.size\()", "Integer remainder calculation",
     "rounding|division|divide|split|paise|remainder"),
    (r"\b(?:fsync|fdatasync)\(", "Explicit file synchronization", "storage|disk|crash|fsync|storing data"),
    (r"\bcrc32\(", "CRC-32 calculation", "crc-32|checksum|recovery|storage"),
    (r"\b(?:unordered_map|HashMap)\s*<", "Hash map use", "data structures|hash map|hash table|lru"),
    (r"\b(?:splice|push_front)\(", "Sequence mutation", "list|lru|data structures"),
    (r"\b(?:getContext\(['\"]2d|requestAnimationFrame\()", "Browser rendering", "canvas|game|render"),
    (r"\b(?:require\(['\"](?:node:)?(?:fs|path|http)|process\.argv)", "Node.js APIs", "node.js|node"),
    (r"\b(?:document\.|querySelector\()", "DOM access", "html|dom|front end|frontend"),
    (r"\b(?:redis\.Redis|redis\.from_url)\(", "Redis client construction", "redis|cache"),
    (r"\b(?:jwt\.decode|jwt\.verify)\(", "JWT processing", "jwt|authentication"),
    (r"\b(?:percentile|quantiles)\(", "Percentile calculation or call", "percentile|median|p95"),
    (r"\b(?:padStart|zfill)\(", "String padding", "time|hour|digit"),
    (r"\b(?:startsWith|startswith)\(", "Prefix comparison", "search|filter|rank"),
    (r"\.\s*(?:renumber|rebalance)\(", "Reordering operation", "ordering|renumber|move"),
]


def scan(repo):
    name, root = repo["name"], Path(repo["path"])
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", GIT_TERMINAL_PROMPT="0")

    def git(*args):
        return subprocess.check_output(["git", "-c", f"safe.directory={root}", *args],
                                       cwd=root, env=env, timeout=30).decode(errors="replace")

    history = git("log", "--format=%H %ae", "HEAD").splitlines()
    groups = {}
    for row in history:
        sha, _, email = row.partition(" ")
        groups.setdefault(email, {"type": "commit", "repo": name, "commit": sha})
    changes = git("log", "--format=commit %H", "--no-ext-diff", "--no-textconv", "-U0",
                  "-p", "HEAD", "--", ":(icase)README*")
    provenance = None
    for line in changes.splitlines():
        if line.startswith("commit "):
            commit = line.split()[1]
        elif re.search(r"^-[^-].*\b(?:series|tutorial|adapted from|based on|originally by)\b", line, re.I):
            provenance = {"type": "commit", "repo": name, "commit": commit}
            break

    facts, pending = {}, {}
    for entry in git("ls-tree", "-rz", "HEAD").split("\0"):
        if not entry.startswith("100"):
            continue
        _, path = entry.split("\t", 1)
        file = root / path
        if not file.is_file() or not file.resolve().is_relative_to(root.resolve()):
            continue
        lang = LANGUAGES.get(file.suffix)
        readme = file.name.lower().startswith("readme")
        if not (lang or readme or file.name == "Dockerfile" or file.suffix == ".sql"):
            continue
        body = file.read_text(errors="replace")
        lines = body.splitlines()

        def cite(n):
            return {"type": "code", "repo": name, "path": path, "start_line": n, "end_line": n}

        if readme:
            for n, line in enumerate(lines, 1):
                if re.match(r"^\s*[-*]\s+\[ \]", line):
                    for key in ("redis", "jwt", "kubernetes"):
                        if re.search(rf"\b{key}\b", line, re.I):
                            pending[key] = cite(n)
            continue
        if re.search(r"(^|/)(tests?/|test_|[^/]*[._]test\.|[^/]*Test\.java)", path):
            if lines:
                facts.setdefault("Test source", ("testing|unit tests|api tests", cite(1)))
            continue
        if file.name == "Dockerfile":
            for n, line in enumerate(lines, 1):
                if re.match(r"^FROM\s+", line, re.I):
                    facts["Docker build definition"] = ("docker|container", cite(n))
            continue
        if lang == "Python":
            try:
                tree = ast.parse(body)
            except (SyntaxError, ValueError, RecursionError):
                continue
            for node in ast.walk(tree):
                if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant):
                    for i in range(node.lineno - 1, node.end_lineno):
                        lines[i] = ""
        in_comment = False
        for n, line in enumerate(lines, 1):
            line = line.strip()
            if lang != "Python" and (in_comment or line.startswith("/*")):
                in_comment = "*/" not in line
                continue
            if not line or line.startswith(("#", "//", "--")):
                continue
            if lang in ("JavaScript", "Java", "C++"):
                # Ignore single-line string literals and trailing comments for
                # structural checks. Literal protocol markers need the original.
                structural = re.sub(r"""(["'\x60])(?:\\.|(?!\1).)*\1""", "''", line).split("//")[0]
            else:
                structural = line
            if lang:
                facts.setdefault(lang, ({"C++": "c++|c++17"}.get(lang, lang.lower()), cite(n)))
            for pattern, label, terms in RULES:
                subject = line if label in ("Weekly recurrence rule", "Browser rendering", "Node.js APIs") else structural
                if label not in facts and re.search(pattern, subject, re.I):
                    facts[label] = (terms, cite(n))
    return facts, pending, list(groups.values()), provenance


def linked(text, facts):
    text = text.casefold()
    return {label: ref for label, (terms, ref) in facts.items()
            if any(re.search(r"(?<!\w)" + re.escape(t) + r"(?:s|es)?(?!\w)", text)
                   for t in terms.split("|"))}
