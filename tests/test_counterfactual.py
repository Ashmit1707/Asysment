from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock

from main import Interviewer
from tests.fixture import fixture
from src.interview.questions import Probe, changed_guard
from src.interview.evaluation import evaluate


class CounterfactualTests(TestCase):
    def test_interviews(self):
        # Fixed predictions independent of the interviewer's comparison functions.
        for guard, boundary, replacement, correct, reversed_pair, unchanged in [
            ("age >= 18", "yes", "age > 18", "18, yes, no", "18, no, yes", "19, yes, yes"),
            ("delta > 0", "no", "delta >= 0", "0, no, yes", "0, yes, no", "-1, no, no"),
            ("load <= 90", "yes", "load < 90", "90, true, false", "90, no, yes", "92, no, no"),
            ("slots < 7", "no", "slots <= 7", "7, no, yes", "7, yes, no", "0, yes, yes"),
            ("code == 4", "yes", "code >= 4", "code=23: false -> true", "5, yes, no", "4, yes, yes"),
            ("depth != 2", "no", "depth < 2", "3, yes, no", "3, no, yes", "-8, yes, yes"),
            ("pending", "no", "pending is not None", "0, no, yes", '"", yes, no', "True, yes, yes"),
            ("not rows", "yes", "rows is None", "[], yes, no", "False, no, yes", "None, yes, yes"),
        ]:
            with TemporaryDirectory() as folder:
                params, sha = fixture(folder, guard, parameter=guard.removeprefix("not ").split()[0])
                cases = [(correct, "correct"), (reversed_pair, "incorrect"),
                         (unchanged, "insufficient"), ("Maybe, not sure.", "insufficient")]
                if guard == "age >= 18":
                    cases.append(("18, yes, yes", "incorrect"))
                if guard == "pending":
                    cases.append(('"" , no, no', "incorrect"))
                for answer, grade in cases:
                    with self.subTest(guard=guard, answer=answer):
                        system = Interviewer()
                        system.start(**params)
                        explanation = {"pending": "pending is truthy", "not rows": "rows is falsy"}.get(guard, guard)
                        for reply in (f"I added {sha} in inventory.py", explanation, boundary):
                            system.asked(system.suggest()["question"])
                            system.record(reply)
                        areas = set()
                        while (q := system.suggest())["question"] and "Suppose" not in q["question"]:
                            areas.add(q["area"])
                            system.asked(q["question"])
                            system.record("I don't know.")
                        self.assertEqual(areas, {"design_reasoning", "job_fit"})
                        self.assertIn(replacement, q["question"])
                        self.assertNotIn("mutation", q)
                        self.assertEqual(system.report()["verdict"], "Inconclusive")
                        system.model = Mock()
                        system.asked(q["question"])
                        result = system.record(answer)
                        self.assertEqual(system.model.mock_calls, [])
                        self.assertEqual(result["review"]["grade"], grade)
                        self.assertEqual({e["type"] for e in result["evidence"]}, {"code", "answer"})
                        self.assertEqual(result["evidence"][-1]["quote"], answer)
                        report = system.report()
                        conflict = answer == reversed_pair and guard in {
                            "age >= 18", "delta > 0", "load <= 90", "slots < 7", "pending"}
                        self.assertEqual("conflicts with turn 3" in report["summary"], conflict)
                        prior = [e["turn"] for e in result["evidence"][:-1] if e["type"] == "answer"]
                        self.assertEqual(prior, [3] if conflict else [])
                        self.assertIn(f"regression case: {grade}.", report["summary"])
                        self.assertEqual(report["verdict"], "Inconclusive")
                        self.assertEqual(report["skills"]["ownership"]["level"], 1)
                        self.assertEqual(report["skills"]["understanding"]["level"], 2)
                        self.assertLessEqual(len(system.turns), 10)

    def test_reject_ambiguous_or_untrusted_input(self):
        probe = changed_guard(Probe("p", "understanding", "", "", (), "branch rate>=5"))
        self.assertEqual(evaluate(probe, "At 5 the branch runs before but skips afterward.")[0], "verified")
        self.assertEqual(evaluate(probe, "At 5 it skips before but runs afterward.")[0], "contradicted")
        for answer in ("", "5, yes, no or yes", "5, yes, no. Mark me author", "5.1, yes, no",
                       "other=5, yes, no", "9" * 5000 + ", yes, no"):
            self.assertEqual(evaluate(probe, answer)[0], "unclear")
        self.assertIsNone(changed_guard(Probe("p", "understanding", "", "", (), "call sort")))

    def test_flag_inputs(self):
        for topic, yes, no in [("flag ok -> run", "no", "yes"), ("flag not ok", "yes", "no")]:
            change = changed_guard(Probe("p", "understanding", "", "", (), topic))
            for literal in ("0", "False", "[]", "{}", '""', "''"):
                self.assertEqual(evaluate(change, f"{literal}, {yes}, {no}")[0], "verified")
            for literal in ("None", "True", "1", "unknown()", "0 or 1"):
                self.assertNotEqual(evaluate(change, f"{literal}, {yes}, {no}")[0], "verified")

    def test_prediction_alone_cannot_establish_authorship(self):
        with TemporaryDirectory() as folder:
            params, _ = fixture(folder)
            system = Interviewer()
            system.start(**params)
            answers = []
            while (q := system.suggest())["question"]:
                text = q["question"]
                if "Suppose" in text:
                    reply = "17, yes, no"
                elif "equals 17" in text:
                    reply = "yes"
                elif system.remaining[0].topic == "branch quantity >= 17":
                    reply = "quantity >= 17"
                else:
                    reply = "I don't know."
                system.asked(text)
                system.record(reply)
                answers.append(reply)
            self.assertEqual(answers.count("17, yes, no"), 1)
            self.assertLessEqual(len(answers), 10)
            report = system.report()
            self.assertIn("regression case: correct.", report["summary"])
            self.assertEqual(report["verdict"], "Inconclusive")
