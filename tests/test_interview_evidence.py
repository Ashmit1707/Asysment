"""Small, self-contained interview scenarios with known source and change history."""
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock

from main import Interviewer
from src.interview.ownership import missing_artifacts
from tests.fixture import fixture


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        params, _ = fixture(folder.name)
        resume = Path(params["resume"]["text_path"])
        resume.write_text(resume.read_text().replace("quantity checks", "unit cost checks"))
        self.root = Path(params["repos"][0]["path"])
        (self.root / "inventory.py").unlink()
        (self.root / "Reader.java").write_text(
            "class Reader {\n"
            "  void parse(String[] lines, Product product) {\n"
            "    for (String line : lines) {\n"
            "      int mark = line.indexOf(':');\n"
            "      if (mark < 0) {\n"
            "        continue;\n"
            "      }\n"
            "      product.getUnitCost();\n"
            "    }\n  }\n}\n")
        (self.root / "Product.java").write_text(
            "class Product {\n  int unitCost;\n  public int getUnitCost() { return unitCost; }\n}\n")
        (self.root / "storage").mkdir()
        (self.root / "storage/schema.sql").write_text("-- SQLite database\n")
        subprocess.run(["git", "add", "."], cwd=self.root, check=True)
        subprocess.run(["git", "-c", "user.name=Demo", "-c", "user.email=demo@example.org",
                        "commit", "-qm", "Import product costs"], cwd=self.root, check=True)
        self.system = Interviewer()
        self.system.start(**params)
        self.system.model = Mock()
        self.system.model.review.return_value = "CORRECT"

    def answer(self, answer, question=None):
        self.system.asked(question or self.system.suggest()["question"])
        return self.system.record(answer)

    def test_related_followup_combines_behavior_and_operator(self):
        self.answer("It skips entries without a colon", "What condition controls mark?")
        reply = self.answer("< with a threshold of 0")
        self.assertEqual(reply["review"]["grade"], "correct")
        skill = self.system.report()["skills"]["understanding"]
        self.assertEqual(skill["level"], 2)
        self.assertEqual({r["turn"] for r in skill["evidence"] if r["type"] == "answer"}, {1, 2})

    def test_wrong_delimiter_does_not_gain_explanation_credit(self):
        self.answer("It skips pairs without an equals sign", "What condition controls mark?")
        self.answer("< 0")
        self.assertEqual(self.system.report()["skills"]["understanding"]["level"], 1)

    def test_wrong_operator_and_ambiguous_threshold(self):
        self.answer("It skips entries without a colon", "What condition controls mark?")
        reply = self.answer("<= with a threshold of 0")
        self.assertEqual(reply["review"]["grade"], "incorrect")
        self.answer("Maybe < 0 or > 1", "What condition controls mark?")
        self.assertIsNone(self.system.report()["skills"]["understanding"]["level"])

    def test_missing_artifacts_trigger_clarification_only(self):
        self.assertEqual(missing_artifacts(self.root, "SQLite in storage directory on branch main"), [])
        self.assertEqual(missing_artifacts(self.root, "We never used Redis"), [])
        reply = self.answer("I added Redis in worker.py on branch jobs")
        for term in ("redis", "worker.py", "branch jobs"):
            self.assertIn(term, reply["follow_up"])
        self.assertEqual(self.system.report()["verdict"], "Inconclusive")
        self.assertFalse(self.system.notes()["contradicted"])
        self.assertIn("worker.py", self.system.report()["projects"][0]["reason"])

    def test_getter_and_extra_claims(self):
        q = "Which method getUnitCost is called here?"
        self.answer("getUnitCost returns the customer name", q)
        self.assertEqual(self.system.report()["skills"]["understanding"]["level"], 1)
        reply = self.answer("getUnitCost returns the unit cost, then shows a receipt", q)
        self.assertEqual(reply["review"]["grade"], "partial")
        self.assertIn("Product.java", [e.get("path") for e in reply["evidence"]])
        self.assertEqual(self.system.report()["skills"]["understanding"]["level"], 2)

    def test_design_plan_is_not_a_tradeoff(self):
        self.answer("More memory pressure", "Why is mark relevant to performance?")
        self.answer("Measure bytes allocated at 1x and 5x input sizes")
        self.assertEqual(self.system.report()["skills"]["design_reasoning"]["level"], 2)
        self.assertEqual(self.system.report()["verdict"], "Inconclusive")

    def test_vague_measurement_or_job_fit_claims(self):
        self.answer("I would benchmark it", "Why is mark relevant to performance?")
        self.answer("I would measure memory")
        self.assertIsNone(self.system.report()["skills"]["design_reasoning"]["level"])
        r = self.answer("I understand how REST APIs work", "What test would demonstrate Java skills?")
        self.assertEqual(r["review"]["grade"], "insufficient")
