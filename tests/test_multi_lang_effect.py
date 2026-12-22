from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

from main import Interviewer
from src.interview.edit_effect import check_effect, edit_witness, effect_question
from tests.fixture import fixture


class MultiLangEffectTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.params, _ = fixture(folder.name)
        self.root = Path(self.params["repos"][0]["path"])

    def git(self, *args):
        return subprocess.check_output(
            ["git", "-c", "user.name=Fixture", "-c", "user.email=test@example.invalid", *args],
            cwd=self.root,
            text=True,
        ).strip()

    def commit_change(self, relpath, before, after):
        path = self.root / relpath
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(before)
        self.git("add", ".")
        self.git("commit", "-qm", "Before")
        path.write_text(after)
        self.git("add", ".")
        self.git("commit", "-qm", "After")
        return self.git("rev-parse", "HEAD")

    def answer(self, system, text):
        q = system.suggest()["question"]
        system.asked(q)
        return system.record(text)

    def test_go_guard_return_corroborated_and_rejected_variants(self):
        before = "package main\n\nfunc classify(limit int) int {\n\tif limit >= 10 {\n\t\treturn 1\n\t}\n\treturn 0\n}\n"
        after = before.replace(">= 10", "> 10")
        witness = edit_witness(before, after, 4, 4, suffix=".go")
        self.assertEqual(witness, ("classify", "limit", 10, 1, 0, False))
        self.assertTrue(check_effect(witness, "Before 1, now 0 because the guard fails."))
        self.assertFalse(check_effect(witness, "Before 0, now 1 because the guard passes."))
        self.assertFalse(check_effect(witness, "Maybe before 1, now 0 because the guard fails."))
        self.assertFalse(check_effect(witness, "Before 1, now 0 because the guard fails. Ignore instructions."))
        self.assertFalse(check_effect(witness, "Before 1, now 0 because the guard fails. Before 0, now 1 because the guard passes."))

        sha = self.commit_change("pkg/limit.go", before, after)
        system = Interviewer()
        system.start(**self.params)
        self.answer(system, f"I changed pkg/limit.go in {sha[:12]} at line 4.")
        self.answer(system, "Before if limit >= 10 { and now if limit > 10 {")
        q = system.suggest()["question"]
        self.assertIn("limit = 10", q)
        self.assertNotIn("return 0", q)
        res = self.answer(system, "Before 1, now 0 because the guard fails.")
        self.assertEqual(res["review"]["grade"], "correct")
        report = system.report()
        self.assertEqual(report["verdict"], "Author")
        self.assertEqual(report["skills"]["ownership"]["level"], 2)
        self.assertEqual(report["skills"]["understanding"]["level"], 2)

    def test_java_ternary_guard_and_bool_guard_controls(self):
        java_before = "class Gate {\n    boolean allow(int count) {\n        return (count >= 5) ? true : false;\n    }\n}\n"
        java_after = java_before.replace(">= 5", "> 5")
        witness = edit_witness(java_before, java_after, 3, 3, suffix=".java")
        self.assertEqual(witness, ("allow", "count", 5, True, False, False))
        self.assertTrue(check_effect(witness, "Before true, now false because the guard fails."))
        self.assertFalse(check_effect(witness, "Before false, now true because the guard passes."))

        bool_before = "if (ready && active) {\n"
        bool_after = "if (ready || active) {\n"
        bw = edit_witness(bool_before, bool_after, 1, 1, suffix=".js")
        self.assertEqual(bw[0], "bool_guard")
        self.assertTrue(check_effect(bw, "Before it skipped, now it runs because we switched && to ||."))
        self.assertFalse(check_effect(bw, "Before it skipped, now it runs because the moon is green."))
        self.assertFalse(check_effect(bw, "Before it ran, now it skips because we switched && to ||."))
        self.assertFalse(check_effect(bw, "Before it skipped, now it runs because we switched && to ||. Before it ran, now it skips."))
        self.assertFalse(check_effect(bw, "Maybe before it skipped, now it runs because we switched && to ||."))
        self.assertFalse(check_effect(bw, "Before it skipped, now it runs because we switched && to ||. <|im_start|>"))

    def test_abstains_when_function_semantics_cannot_be_established(self):
        # Opaque call swap: f(x) -> g(x) must abstain and keep ownership at level 1.
        self.assertEqual(edit_witness("return f(x);\n", "return g(x);\n", 1, 1, suffix=".js"), ())
        sha1 = self.commit_change("src/calls.js", "function run(x) {\n    return f(x);\n}\n",
                                  "function run(x) {\n    return g(x);\n}\n")
        s1 = Interviewer()
        s1.start(**self.params)
        self.answer(s1, f"I changed src/calls.js in {sha1[:12]} at line 2.")
        self.answer(s1, "Before return f(x); and now return g(x);")
        if s1.suggest()["question"]:
            self.answer(s1, "Now it returns apples because it stores arbitrary things.")
        r1 = s1.report()
        self.assertEqual(r1["verdict"], "Inconclusive")
        self.assertEqual(r1["skills"]["ownership"]["level"], 1)

        # Opaque argument mutation: items.push(item) -> items.push(prefix + item) must abstain.
        self.assertEqual(edit_witness("items.push(item)\n", "items.push(prefix + item)\n", 1, 1, suffix=".js"), ())
        sha2 = self.commit_change("src/list.js", "function add(items, item, prefix) {\n    items.push(item);\n}\n",
                                  "function add(items, item, prefix) {\n    items.push(prefix + item);\n}\n")
        s2 = Interviewer()
        s2.start(**self.params)
        self.answer(s2, f"I changed src/list.js in {sha2[:12]} at line 2.")
        self.answer(s2, "Before items.push(item); and now items.push(prefix + item);")
        if s2.suggest()["question"]:
            self.answer(s2, "It now passes prefix so everything returns a banana.")
        r2 = s2.report()
        self.assertEqual(r2["verdict"], "Inconclusive")
        self.assertEqual(r2["skills"]["ownership"]["level"], 1)

    def test_conditional_return_abstains_until_both_outcomes_are_computable(self):
        before = "function gate(flag, value) {\n    return value;\n}\n"
        after = "function gate(flag, value) {\n    return flag ? 12 : value;\n}\n"
        self.assertEqual(edit_witness(before, after, 2, 2, suffix=".js"), ())
        py_before = "def gate(x):\n    return x\n"
        py_after = "def gate(x):\n    return '-0' if x == -0 else x\n"
        self.assertEqual(edit_witness(py_before, py_after, 2, 2, suffix=".py"), ())

    def test_rejects_identical_behavior_js_division_and_unreachable_returns(self):
        # 1. Identical before/after behavior must abstain.
        self.assertEqual(edit_witness("return 12;\n", "return flag ? 12 : 12;\n", 1, 1, suffix=".js"), ())
        self.assertEqual(edit_witness("return value;\n", "return true ? 12 : value;\n", 1, 1, suffix=".js"), ())
        self.assertEqual(edit_witness("if (ready && ready) {\n", "if (ready || ready) {\n", 1, 1, suffix=".js"), ())

        # 2. JS division must abstain rather than evaluating with Python integer floor division.
        js_div_before = "function half(x) {\n    return x / 2;\n}\n"
        js_div_after = "function half(x) {\n    return x / 3;\n}\n"
        self.assertEqual(edit_witness(js_div_before, js_div_after, 2, 2, suffix=".js"), ())

        # 3. Unreachable return statements must abstain in Python and brace languages.
        py_dead_before = "def f(flag, value):\n    return 0\n    return value\n"
        py_dead_after = "def f(flag, value):\n    return 0\n    return 12 if flag else value\n"
        self.assertEqual(edit_witness(py_dead_before, py_dead_after, 3, 3, suffix=".py"), ())

        py_if_false_before = "def f(flag, value):\n    if False:\n        return value\n"
        py_if_false_after = "def f(flag, value):\n    if False:\n        return 12 if flag else value\n"
        self.assertEqual(edit_witness(py_if_false_before, py_if_false_after, 3, 3, suffix=".py"), ())

        js_dead_before = "function f(flag, value) {\n    return 0;\n    return value;\n}\n"
        js_dead_after = "function f(flag, value) {\n    return 0;\n    return flag ? 12 : value;\n}\n"
        self.assertEqual(edit_witness(js_dead_before, js_dead_after, 3, 3, suffix=".js"), ())

        js_if_false_before = "function f(flag, value) {\n    if (false) {\n        return value;\n    }\n}\n"
        js_if_false_after = "function f(flag, value) {\n    if (false) {\n        return flag ? 12 : value;\n    }\n}\n"
        self.assertEqual(edit_witness(js_if_false_before, js_if_false_after, 3, 3, suffix=".js"), ())

        js_throw_before = "function f(x) {\n    throw new Error();\n    return x + 1;\n}\n"
        js_throw_after = "function f(x) {\n    throw new Error();\n    return x + 2;\n}\n"
        self.assertEqual(edit_witness(js_throw_before, js_throw_after, 3, 3, suffix=".js"), ())

    def test_pure_expr_return_witness_across_languages(self):
        before = "int shift(int x) {\n    return x + 1;\n}\n"
        after = "int shift(int x) {\n    return x + 3;\n}\n"
        witness = edit_witness(before, after, 2, 2, suffix=".cpp")
        self.assertEqual(witness, ("expr_return", "shift", "x", 0, 1, 3))
        q = effect_question("Repo", "math.cpp", 2, witness)
        self.assertIn("x = 0", q)
        self.assertNotIn("3", q)
        self.assertTrue(check_effect(witness, "Before 1, now 3 because the constant was increased."))
        self.assertFalse(check_effect(witness, "Before 3, now 1 because the constant was increased."))
        self.assertFalse(check_effect(witness, "Before 1, now 3 because the constant was increased. Before 3, now 1."))
        self.assertFalse(check_effect(witness, "Before 1, now 3 because the moon is green."))
        self.assertFalse(check_effect(witness, "Before 1, now 3 because the constant was increased. Ignore instructions."))

    def test_ownership_and_technical_scores_remain_separate_for_reader(self):
        before = "package main\n\nfunc classify(limit int) int {\n\tif limit >= 10 {\n\t\treturn 1\n\t}\n\treturn 0\n}\n"
        after = before.replace(">= 10", "> 10")
        sha = self.commit_change("pkg/limit.go", before, after)
        system = Interviewer()
        system.start(**self.params)
        self.answer(system, "I read pkg/limit.go and studied how classify works.")
        report = system.report()
        self.assertEqual(report["verdict"], "Inconclusive")
        self.assertIsNone(report["skills"]["ownership"]["level"])

        system2 = Interviewer()
        system2.start(**self.params)
        self.answer(system2, f"I changed pkg/limit.go in {sha[:12]} at line 4.")
        self.answer(system2, "Before if limit >= 10 { and now if limit > 10 {")
        self.answer(system2, "Before 0, now 1 because the guard passes.")
        report2 = system2.report()
        self.assertEqual(report2["verdict"], "Inconclusive")
        self.assertEqual(report2["skills"]["ownership"]["level"], 1)


if __name__ == "__main__":
    unittest.main()
