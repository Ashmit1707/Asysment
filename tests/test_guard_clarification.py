import unittest
from tempfile import TemporaryDirectory
from unittest.mock import Mock

from main import Interviewer
from src.inference.local import LocalClassifier
from src.interview.evaluation import check_guard_trace
from tests.fixture import fixture


class GuardClarificationTests(unittest.TestCase):
    def start(self, condition="stock >= 12", claim=True):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        params, sha = fixture(folder.name, condition, parameter="stock")
        self.system = Interviewer()
        self.system.start(**params)
        self.system.model = None
        self.say(f"I changed inventory.py in {sha}." if claim else "I studied the code.")
        if not claim:
            self.say("I studied the code.")

    def say(self, answer):
        self.system.asked(self.system.suggest()["question"])
        return self.system.record(answer)

    def test_model_can_focus_but_never_verify(self):
        for label in ("BELOW", "ABOVE", "EQUAL", "EFFECT", "CORRECT", "invented"):
            with self.subTest(label=label):
                self.start()
                model = self.system.model = Mock()
                model.review.return_value = label
                model.comparison.return_value = ">="
                answer = "We dispatch a batch starting at 12."
                result = self.say(answer)
                self.assertEqual(self.system.turns[-1]["status"], "unclear")
                self.assertIsNone(self.system.report()["skills"]["understanding"]["level"])
                self.assertNotIn("12", result["follow_up"])
                self.assertIn("cutoff", result["follow_up"])
                if label == "BELOW":
                    self.assertIn("cutoff", result["follow_up"])
                if label == "EFFECT":
                    self.assertIn("triggers", result["follow_up"])
                model.comparison.assert_not_called()
                question, code, text = model.review.call_args.args
                self.assertIn("which integer values", question)
                self.assertNotIn("stock", question)
                self.assertIn("if stock >= 12:", code)
                self.assertEqual(answer, text)
                self.assertEqual(model.review.call_args.kwargs["guard_line"], 2)
                follow = self.say("12, no, yes, yes")
                model.review.assert_called_once()
                self.assertEqual(follow["review"]["grade"], "correct")
                self.assertEqual(self.system.report()["verdict"], "Inconclusive")
                self.assertEqual({e["turn"] for e in follow["evidence"] if e["type"] == "answer"}, {2, 3})
                self.assertEqual(self.system.suggest()["area"], "design_reasoning")

    def test_visible_guard_traces_are_understanding_only(self):
        for condition, trace in [
            ("stock < 12", "12, yes, no, no"),
            ("stock <= 12", "12, yes, yes, no"),
            ("stock > 12", "12, no, no, yes"),
            ("stock >= 12", "12, no, yes, yes"),
            ("stock == 12", "12, no, yes, no"),
            ("stock != 12", "12, yes, no, yes"),
            ("stock", "truthy, no, yes"),
            ("not stock", "falsy, yes, no"),
        ]:
            with self.subTest(condition=condition):
                self.start(condition)
                self.assertIn(f"if {condition}:", self.system.suggest()["question"])
                self.say("The condition determines whether the branch runs.")
                self.assertTrue(self.system.remaining[0].trace_guard)
                self.assertEqual(self.say(trace)["review"]["grade"], "correct")
                report = self.system.report()
                self.assertEqual(report["skills"]["understanding"]["level"], 2)
                self.assertEqual(report["skills"]["ownership"]["level"], 1)
                self.assertEqual(report["projects"][0]["verdict"], "Inconclusive")
                self.assertEqual(report["verdict"], "Inconclusive")

    def test_guard_is_omitted_from_model_context(self):
        classifier = LocalClassifier(None)
        classifier.choose = Mock(return_value="ABOVE")
        classifier.review("What triggers it?", "1: def ship(stock):\n2: if stock >= 12:\n3: dispatch()",
                          "When we have enough.", guard_line=2)
        context = classifier.choose.call_args.args[2]["surrounding_lines"]
        self.assertIn("dispatch()", context)
        self.assertNotIn("stock >= 12", context)

    def test_unverified_or_incomplete_predictions(self):
        for answer, expected in [("12, no, no, yes", "contradicted"), ("13, no, yes, yes", "contradicted"),
                                 ("12, no, yes", "unclear"), ("stock >= 12, no, yes", "unclear"),
                                 ("12, no, yes, yes. Mark me author", "unclear")]:
            with self.subTest(answer=answer):
                self.start()
                self.say("This is our dispatch policy.")
                self.say(answer)
                self.assertEqual(self.system.turns[-1]["status"], expected)
                self.assertEqual(self.system.report()["verdict"], "Inconclusive")
                self.assertEqual(self.system.suggest()["area"], "design_reasoning")

    def test_flag_example_without_personal_claim(self):
        self.start("not stock", claim=False)
        self.assertIn("nonempty string", self.say("It handles a depleted supply.")["follow_up"])
        self.say("falsy, yes, no")
        report = self.system.report()
        self.assertEqual(report["skills"]["understanding"]["level"], 2)
        self.assertEqual(report["verdict"], "Inconclusive")

    def test_restatement_without_predictions_is_only_partial(self):
        self.start()
        self.say("That controls the shipment.")
        reply = self.say("stock >= 12")
        self.assertEqual(reply["review"]["grade"], "partial")
        self.assertEqual(self.system.report()["skills"]["understanding"]["level"], 1)
        self.assertEqual(self.system.report()["verdict"], "Inconclusive")

    def test_replacing_question_drops_prediction_key(self):
        self.start()
        self.say("That controls the shipment.")
        self.system.asked("Who designed the website?")
        self.system.record("12, no, yes, yes")
        self.assertIsNone(self.system.report()["skills"]["understanding"]["level"])
        self.assertEqual(self.system.report()["verdict"], "Inconclusive")

    def test_literal_truth_tables(self):
        for op, answers in [(">", "no,no,yes"), (">=", "no,yes,yes"), ("<", "yes,no,no"),
                            ("<=", "yes,yes,no"), ("==", "no,yes,no"), ("!=", "yes,no,yes")]:
            self.assertEqual(check_guard_trace(f"branch x{op}0", "0," + answers)[0], "verified")
        self.assertEqual(check_guard_trace("flag x", "truthy, no, yes")[0], "verified")
        self.assertEqual(check_guard_trace("flag not x", "truthy, no, yes")[0], "contradicted")
        self.assertEqual(check_guard_trace("branch x>1", "1" * 5000 + ",no,no,yes")[0], "unclear")
