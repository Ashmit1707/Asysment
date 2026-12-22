"""Synthetic repositories only; none are derived from the sample candidates."""
import subprocess
import tempfile
import unittest
from pathlib import Path

from src.intelligence.absence import check_absence


def repo(*commits):
    root = Path(tempfile.mkdtemp())
    run = lambda *a: subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a],
                                    cwd=root, check=True, capture_output=True)
    run("init", "-q")
    for files in commits:
        for name, body in files.items():
            path = root / name
            if body is None:
                path.unlink()
            else:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(body)
        run("add", "-A")
        run("commit", "-qm", "change")
    return root


def result(claim, *commits):
    return {f["term"]: f["contradicted"] for f in check_absence(repo(*commits), claim)}


class ClaimAbsence(unittest.TestCase):
    def test_unfinished_and_absent_is_contradicted(self):
        self.assertEqual(result("Streamed orders through Kafka.",
                                {"main.go": "package main\n", "README.md": "- [ ] Kafka consumer\n"}),
                         {"Kafka": True})

    def test_absence_alone_is_only_a_lead(self):
        self.assertEqual(result("Served data over GraphQL.", {"a.js": "const x = 1\n"}),
                         {"GraphQL": False})

    def test_stale_todo_does_not_override_code(self):
        self.assertEqual(result("Added OAuth login.",
                                {"auth.py": "def oauth_login():\n    pass\n",
                                 "README.md": "- [ ] OAuth\n"}), {})

    def test_dependency_file_counts(self):
        self.assertEqual(result("Cached pages in Memcached.",
                                {"requirements.txt": "pymemcache\nmemcached-client\n"}), {})

    def test_removed_work_stays_in_history(self):
        self.assertEqual(result("Built a Lucene index.",
                                {"I.java": "import org.apache.lucene.index.IndexWriter;\n"},
                                {"I.java": "class I {}\n"}), {})

    def test_prose_claiming_it_prevents_contradiction(self):
        self.assertEqual(result("Exposed a gRPC service.",
                                {"a.cpp": "int main(){}\n",
                                 "README.md": "Uses gRPC.\n- [ ] gRPC reflection\n"}),
                         {"gRPC": False})

    def test_languages_and_ordinary_words_are_ignored(self):
        self.assertEqual(result("Wrote a Python tool that parses logs.", {"a.py": "x = 1\n"}), {})

    def test_shallow_history_abstains(self):
        source = repo({"a.py": "import redis\n"}, {"a.py": "x = 1\n"})
        target = Path(tempfile.mkdtemp()) / "c"
        subprocess.run(["git", "clone", "-q", "--depth=1", source.as_uri(), str(target)], check=True)
        self.assertEqual(check_absence(target, "Used Redis."), [])


if __name__ == "__main__":
    unittest.main()
