from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock

from main import Interviewer
from src.intelligence.code_analysis import operations
from src.interview.questions import Probe, prompt
from src.interview.semantic import interpret
from tests.fixture import fixture


class ExpressionTests(unittest.TestCase):
    def check(self, code, supported, unsupported):
        _, kind, value = next(operations("sample.py", code))
        topic = f"{kind} {value}"
        probe = Probe("demo", "understanding", prompt(topic), "", ({"type": "code"},), topic)
        model = Mock()
        for text in supported:
            with self.subTest(code=code, answer=text):
                self.assertEqual(interpret(probe, text, model)[0], "verified")
        for text in unsupported:
            with self.subTest(code=code, answer=text):
                self.assertIsNone(interpret(probe, text, model))
        self.assertFalse(model.mock_calls)

    def test_flags(self):
        self.check("if not is_admin: deny_access()",
                   ["non-admins are denied access", "If the user is not an admin", "is_admin is false"],
                   ["admins", "everyone", "non-admins get granted access", "maybe non-admins"])
        self.check("if is_member: allow_access()", ["members", "is_member == True"],
                   ["non-members", "not is_member", "members are denied access"])
        self.check("if not ready: return_early()", ["not ready", "ready is off"],
                   ["ready", "it is always on"])

    def test_percentages(self):
        self.check("fee = min(90, 0.025 * subtotal)",
                   ["2.5% of subtotal, capped at 90", "the lesser of 90 and 2.50 percent of subtotal"],
                   ["2.5% of subtotal", "2.5% of tax capped at 90", "25% of subtotal capped at 90",
                    "2.5% of subtotal capped at 91", "maximum of 2.5% of subtotal and 90"])
        self.check("fee = max(cost * .2, 3)", ["20% of cost with a floor of 3"],
                   ["20% of cost up to 3", "minimum of 3 and 20% of cost"])
        self.check("tax = price * 0.07", ["7% of price"], ["7% of price capped at 10"])

    def test_filtered_lists(self):
        self.check("result = [x for x in orders if x.active]",
                   ["It filters out inactive orders", "only active orders are kept"],
                   ["all orders", "inactive orders are kept", "active users are kept",
                    "inactive orders are deleted from the database"])
        self.check("result = [x for x in orders if not x.active]",
                   ["only inactive orders", "active orders are excluded"],
                   ["keep active orders", "exclude inactive orders"])

    def test_no_partial_expression_credit(self):
        for code in ("if not ready and open_now: run()", "out = [u.id for u in users if u.active]",
                     "out = [u for u in users if other.active]", "out = [u for u in users if u.a if u.b]",
                     "fee = min(cost * .4, 7, 9)", "fee = min(cost * .4, 7, key=abs)",
                     "def min(x, y): return x\nfee = min(cost * .4, 7)"):
            self.assertFalse(any(k in {"rate", "filter", "flag"} for _, k, _ in operations("x.py", code)), code)

    def test_grounding_and_followups(self):
        with TemporaryDirectory() as root:
            params, _ = fixture(root)
            lines = ["if not is_admin: deny_access()", "discount = min(cart_total * 0.10, 500)",
                     "users = [u for u in users if u.active]"]
            Path(root, "warehouse", "inventory.py").write_text("\n".join(lines))
            system = Interviewer()
            system.start(**params)
            cases = [
                ("Who gets denied access?", "Anyone who asks", "non-admins", "empty string"),
                ("How is the discount calculated?", "10% of cart total",
                 "Minimum of the cart total's 10 percent and 500", "limit"),
                ("What happens to inactive users?", "Nothing", "We keep only active users", "items"),
            ]
            for n, (question, incomplete, correct, hint) in enumerate(cases, 1):
                system.asked(lines[n-1] + " — " + question)
                self.assertEqual(system.pending.area, "understanding")
                reply = system.record(incomplete)
                self.assertEqual(system.turns[-1]["status"], "unclear")
                self.assertEqual(reply["evidence"][0]["start_line"], n)
                self.assertIn(hint, reply["follow_up"])
                system.asked(reply["follow_up"])
                system.record(correct)
                self.assertEqual(system.turns[-1]["status"], "verified")
            system.asked("Who wrote the is_admin check?")
            self.assertEqual(system.pending.area, "ownership")
            self.assertEqual(len(system.notes()["verified"]), 3)
            self.assertEqual(system.report()["verdict"], "Inconclusive")
