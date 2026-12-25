"""Synthetic repositories only."""
import unittest

from src.intelligence.rework import latest_rework
from tests.test_claim_absence import repo

BASE = "def total(items):\n    out = 0\n    for i in items:\n        if i is not None:\n            out += i\n    return out\n"
FIXED = BASE.replace("if i is not None:", "if isinstance(i, int):")


class Rework(unittest.TestCase):
    def test_replaced_line_that_survives(self):
        found = latest_rework(repo({"a.py": BASE}, {"a.py": FIXED}))
        self.assertEqual((found["path"], found["line"]), ("a.py", 4))

    def test_line_number_is_the_current_one(self):
        found = latest_rework(repo({"a.py": BASE}, {"a.py": FIXED}, {"a.py": "import os\n" + FIXED}))
        self.assertEqual(found["line"], 5)

    def test_replaced_line_survives_a_later_rename(self):
        root = repo({"a.py": BASE}, {"a.py": FIXED},
                    {"a.py": None, "renamed file.py": FIXED},
                    {"renamed file.py": "import os\n" + FIXED})
        found = latest_rework(root)
        self.assertEqual((found["path"], found["line"]), ("renamed file.py", 5))
        self.assertEqual((found["before"].strip(), found["after"].strip()),
                         ("if i is not None:", "if isinstance(i, int):"))

    def test_rename_and_replacement_in_one_commit(self):
        root = repo({"a.py": BASE}, {"a.py": None, "b.py": FIXED})
        found = latest_rework(root)
        self.assertEqual((found["path"], found["line"]), ("b.py", 4))
        self.assertEqual(found["anchor"].strip(), "if isinstance(i, int):")

    def test_ignores_initial_commit_and_pure_additions(self):
        self.assertIsNone(latest_rework(repo({"a.py": BASE})))
        self.assertIsNone(latest_rework(repo({"a.py": BASE}, {"a.py": BASE + "\nX = 1\n"})))

    def test_ignores_comments_whitespace_tests_and_docs(self):
        for name, old, new in (("a.py", "# one\nx = 1\n", "# two\nx = 1\n"),
                               ("a.js", "let x=1;\n", "let x = 1;\n"),
                               ("tests/test_a.py", "x = 1\n", "x = 2\n"),
                               ("README.md", "one\n", "two\n")):
            self.assertIsNone(latest_rework(repo({name: old}, {name: new})), name)

    def test_ignores_replaced_constants_and_labels(self):
        for old, new in (('VERSION = "1"\n', 'VERSION = "2"\n'), ("size = 3\n", "size = 4\n")):
            self.assertIsNone(latest_rework(repo({"a.py": old}, {"a.py": new})), new)

    def test_ignores_work_later_removed(self):
        self.assertIsNone(latest_rework(repo({"a.py": BASE}, {"a.py": FIXED}, {"a.py": None})))

    def test_witness_requires_the_effect_to_survive_an_unchanged_anchor(self):
        before = "def decide(n):\n    if n > 4:\n        return 9\n    return 2\n"
        after = before.replace("n > 4", "n >= 4")
        root = repo({"decision.py": before}, {"decision.py": after},
                    {"decision.py": after.replace("return 9", "return 11")})
        # The original boundary change no longer holds. Only the later return edit survives.
        found = latest_rework(root, require_effect=True)
        self.assertEqual((found["line"], found["witness"]), (3, ("decide", "n", 4, 9, 11, True)))

    def test_condition_only_rejects_equal_bounds_and_compound_or_unrelated_guards(self):
        before = "def handle(n):\n    if n > 6:\n        notify(n)\n"
        for guard in ("n >= 7", "n >= 6 and ready", "count >= 6"):
            with self.subTest(guard=guard):
                root = repo({"handler.py": before}, {"handler.py": before.replace("n > 6", guard)})
                self.assertIsNone(latest_rework(root, require_effect=True))


if __name__ == "__main__":
    unittest.main()
