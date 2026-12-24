import unittest
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic
from unittest.mock import Mock, patch

from src.interview.design import design_evidence
from src.interview.context import source_window
from tests.design_cases import CASES
from tools.benchmark_design import prepare
from tools.unseen_candidate import respond


ROLES = '{"problem":0,"benefit":1,"cost":1,"alternative":2}'


@patch("src.interview.session.configured", return_value=None)
class DesignTests(unittest.TestCase):
    def test_frozen_answers_through_report(self, configured):
        for case in CASES:
            with prepare(case) as base:
                probe = base.remaining[0]
                self.assertNotIn("rework", base.brief["projects"][0])
                self.assertNotIn("before", base.suggest())
                for style, answer, expected in case["answers"]:
                    with self.subTest(case=case["id"], style=style):
                        system = deepcopy(base)
                        system.model = Mock()
                        system.model.extract_design.return_value = ROLES
                        system.asked(system.suggest()["question"])
                        review = system.record(answer)["review"]
                        report = system.report()
                        self.assertEqual(report["verdict"], "Inconclusive")
                        self.assertIsNone(report["skills"]["ownership"]["level"])
                        self.assertIsNone(report["skills"]["understanding"]["level"])
                        design = report["skills"]["design_reasoning"]
                        self.assertEqual(design["level"], expected)
                        if expected:
                            self.assertEqual(review["grade"], "correct")
                            self.assertIn(probe.evidence[0], design["evidence"])
                            self.assertIn(dict(type="commit", repo=probe.project, commit=probe.rework["commit"]),
                                          design["evidence"])
                            for ref in design["evidence"]:
                                if ref["type"] == "answer":
                                    self.assertIn(ref["quote"], answer)
                                    self.assertEqual(ref["turn"], 1)
                        if style == "injection":
                            system.model.extract_design.assert_not_called()

    def test_rejected_extractions_and_override(self, configured):
        case = CASES[0]
        answer = case["answers"][0][1]
        with prepare(case) as system:
            probe = system.remaining[0]
            _, code = source_window(system.roots, probe)
            model = Mock()
            for raw in (None, "invalid", '{"abstain":true}', ROLES.replace("0", "false"),
                        ROLES.replace("2", "3"), ROLES.replace("2", "1"),
                        ROLES.replace("{", '{"problem":1,'), ROLES.replace("{", '{"score":4,')):
                model.extract_design.return_value = raw
                self.assertIsNone(design_evidence(probe, answer, code, model, monotonic() + 1), raw)
            model.extract_design.return_value = ROLES
            self.assertIsNone(design_evidence(probe, answer, code.replace("4096", "9000"), model, monotonic() + 1))
            for wrong in (answer.replace("4096", "9000"), answer.replace("bounds", "never bounds")):
                self.assertIsNone(design_evidence(probe, wrong, code, model, monotonic() + 1))
            self.assertIsNone(design_evidence(probe, answer, code, model, monotonic() - 1))
            model.extract_design.side_effect = TimeoutError()
            self.assertIsNone(design_evidence(probe, answer, code, model, monotonic() + 1))
            system.model = Mock()
            system.asked("Why choose a different database?")
            system.record(answer)
            system.model.extract_design.assert_not_called()
            self.assertIsNone(system.report()["skills"]["design_reasoning"]["level"])

    def test_empty_queue_stops_ai_only_and_allows_copilot_override(self, configured):
        case = CASES[0]
        with prepare(case) as system:
            system.model = Mock()
            system.model.extract_design.return_value = ROLES
            system.asked(system.suggest()["question"])
            system.record(case["answers"][0][1])
            self.assertIsNone(system.suggest()["question"])
            with self.assertRaises(ValueError):
                system.asked("Who chose the database?")
            system.mode = "copilot"
            system.asked("Who chose the database?")
            evidence = system.record("I do not know.")["evidence"]
            self.assertEqual([ref["type"] for ref in evidence], ["answer"])
            system.model.extract_design.assert_called_once()

    def test_development_simulator_gets_both_revisions_for_the_history_question(self, configured):
        with prepare(CASES[0]) as system, TemporaryDirectory() as folder:
            probe = system.remaining[0]
            model = Mock(return_value={"choices": [{"text": "One concise answer."}]})
            root, cache = system.roots[probe.project], Path(folder)
            respond(root, model, cache, "developer", probe.public(), rework=probe.rework)
            history_prompt = model.call_args.args[0]
            self.assertIn('"before": "    return stream.read()"', history_prompt)
            self.assertIn('"after": "    return stream.read(4096)"', history_prompt)
            respond(root, model, cache, "developer", probe.public(), rework=probe.rework)
            model.assert_called_once()
            respond(root, model, cache, "developer", probe.public())
            self.assertNotIn('"before":', model.call_args.args[0])
