import re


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
