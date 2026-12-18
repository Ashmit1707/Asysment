import unittest

from inspect_samples import KIT, audit, claims_by_url
import preparation


class SampleAuditTest(unittest.TestCase):
    def test_count_scope(self):
        claim = {"quote": "I wrote 12 unit tests and got 95% test coverage."}
        signal = {"quote": "10 passed, 1 failed"}
        check = preparation.test_count_checks
        self.assertFalse(check([claim], [signal])[0]["matches"])
        self.assertIsNone(check([claim], [signal, signal])[0]["matches"])
        self.assertEqual(check([{"quote": "95% coverage"}], [signal]), [])

    def test_python_comments_are_not_imports(self):
        facts = preparation.source_facts("sample", "server.py", "# import redis\nimport json")
        self.assertEqual([f["value"] for f in facts], ["json"])
        self.assertEqual(facts[0]["evidence"]["start_line"], 2)

    def test_claims_do_not_leak_across_sections_or_similar_urls(self):
        url = "https://example.org/a"
        text = f"{url}\n- first\n\nActivities\n- skip\n{url}b\n- second"
        found = claims_by_url(text, [url, url + "b"])
        self.assertEqual(found[url], [{"type": "resume", "quote": "first"}])
        self.assertEqual(found[url + "b"][0]["quote"], "second")

    def test_fixture_evidence(self):
        results = {r["repo"]: r for folder in sorted((KIT / "candidates").glob("candidate_*"))
                   for r in audit(folder, ["redis", "JWT", "core.hpp", "ORDER BY e.occurred_at"])}
        self.assertEqual(len(results), 12)
        self.assertEqual(sum(len(r["claims"]) for r in results.values()), 42)
        self.assertEqual(results["campus-eats"]["author_groups"], 4)
        self.assertTrue(all(r["source_facts"] for r in results.values()))
        self.assertTrue(results["selfchat"]["test_counts"][0]["matches"])
        matches = results["jotter-api"]["literal_matches"]
        self.assertEqual({m["evidence"]["path"] for m in matches}, {"README.md"})
        deleted = results["sprint-board"]["removed_readme_lines"]
        self.assertTrue(any("PlainStack series" in line["text"] for line in deleted))
        failed = results["emberkv"]
        self.assertEqual(failed["build"], "failure")
        self.assertIsNone(failed["run_exit_code"])
        self.assertIn("core.hpp", failed["build_signals"][0]["quote"])
        print("Checked", sum(len(r["history"]) for r in results.values()), "commits")
