import unittest

from inspect_samples import KIT, audit, claims_by_url


class SampleAuditTest(unittest.TestCase):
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
        matches = results["jotter-api"]["literal_matches"]
        self.assertEqual({m["evidence"]["path"] for m in matches}, {"README.md"})
        deleted = results["sprint-board"]["removed_readme_lines"]
        self.assertTrue(any("PlainStack series" in line["text"] for line in deleted))
        failed = results["emberkv"]
        self.assertEqual(failed["build"], "failure")
        self.assertIsNone(failed["run_exit_code"])
        self.assertIn("core.hpp", failed["build_signals"][0]["quote"])
        print("Checked", sum(len(r["history"]) for r in results.values()), "commits")
