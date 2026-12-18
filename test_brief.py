import json
import unittest
from check_briefs import check
from interviewer import requirements, resume_projects, linked


class PreparationTests(unittest.TestCase):
    def test_project_boundaries(self):
        repos = [{"url": "https://example.org/a", "name": "a"}]
        resume = """Projects
Alpha
https://example.org/a.git
- first
  continued
Beta
- no link
EDUCATION
- unrelated"""
        self.assertEqual(resume_projects(resume, repos), {"a": ["first continued"], "Beta": ["no link"]})

    def test_requirement_boundaries(self):
        text = "# Role\n## Requirements\n- Java: write\n  services\nNice to have:\n- SQL\n## Benefits\n- Lunch"
        self.assertEqual(requirements(text), [{"quote": "Java: write services", "optional": False},
                                             {"quote": "SQL", "optional": True}])
        self.assertEqual(linked("JavaScript", {"Java": ("java", {})}), {})
        self.assertEqual(requirements("Build Python services")[0]["quote"], "Build Python services")

    def test_all_briefs(self):
        results = check()
        self.assertEqual(len(results), 12)
        for brief in results.values():
            self.assertEqual(len(brief["projects"]), 2)
            self.assertLessEqual(len(brief["plan"]), 10)
            self.assertEqual({step["area"] for step in brief["plan"]},
                             {"understanding", "ownership", "design_reasoning", "job_fit"})
            for project in brief["projects"]:
                raw = [c for c in project["claims"] if c["status"] == "unverifiable"]
                self.assertIn(len(raw), [3, 4])
        projects = {p["repo"]: p for k, b in results.items() if k.endswith("individual")
                    for p in b["projects"]}
        self.assertEqual(results["candidate_01-individual"]["projects"][0]["repo"], "selfchat")
        self.assertEqual(projects["emberkv"]["build_status"], "failure")
        self.assertIn("core.hpp", json.dumps(projects["emberkv"]))
        self.assertIn("possible source credit", json.dumps(projects["sprint-board"]))
        self.assertIn("renumbering", json.dumps(projects["sprint-board"]))
        self.assertIn("REST APIs", projects["parcel-tracker"]["relevance"])
        self.assertIn("different author addresses", json.dumps(projects["campus-eats"]))
        self.assertIn("multi-column index", json.dumps(projects["parcel-tracker"]))
        jotter = projects["jotter-api"]
        self.assertNotIn("rate this code", json.dumps(jotter))
        self.assertIn("unfinished", json.dumps(jotter))
        self.assertNotIn("Redis", jotter["relevance"])
        self.assertFalse(any("40%" in c["claim"] and c["status"] == "verified" for c in jotter["claims"]))
        self.assertNotIn("95% test coverage", jotter["overview"])
