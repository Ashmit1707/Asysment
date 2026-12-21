import csv
import re
from unittest import TestCase

from tools.check_answer_controls import DATA, controls, scenarios


class AnswerControlTests(TestCase):
    def test_labels_against_source(self):
        # Check the boundary by substitution, without any interviewer predicates.
        references, _ = controls()
        for repo, row in references.items():
            with self.subTest(repo=repo):
                source = row["source"]
                guard = re.fullmatch(r"if \(?(\w+) (==|!=|<=|>=|<|>) (\d+)\)? \{", source)
                flag = re.fullmatch(r"if (not )?(\w+):", source)
                if guard:
                    self.assertEqual(row["direct"], " ".join(guard.groups()))
                    runs = guard[2] in {"==", "<=", ">="}
                    name, op, value = row["wrong"].split()
                    self.assertEqual((name, value), (guard[1], guard[3]))
                    self.assertNotEqual(op in {"==", "<=", ">="}, runs)
                elif flag:
                    runs = bool(flag[1])  # The boundary input is the empty string.
                    self.assertEqual(row["direct"], flag[2] + (" is falsy" if runs else " is truthy"))
                    self.assertEqual(row["wrong"], flag[2] + (" is truthy" if runs else " is falsy"))
                else:
                    method = re.search(r"\.(\w+)\(", source)[1]
                    for field in ("direct", "conversational", "example"):
                        self.assertIn(method, row[field])
                    self.assertNotIn(method, row["wrong"])
                    continue
                self.assertEqual(row["example"], "yes" if runs else "no")

    def test_complete_pairs_and_original_verdicts(self):
        references, original = controls()
        with (DATA.parent / "guard-audit/results.csv").open(newline="") as stream:
            baseline = {r["repo"]: r["verdict"] for r in csv.DictReader(stream)
                        if r["split"] == "dev" and r["revision"] == "4def61a" and r["profile"] == "developer"}
        self.assertEqual(references.keys(), original.keys())
        self.assertEqual(references.keys(), baseline.keys())
        expected = {(repo, case) for repo, row in references.items()
                    for case, *_ in scenarios(row, original[repo])}
        with (DATA / "results.csv").open(newline="") as stream:
            rows = list(csv.DictReader(stream))
        self.assertCountEqual([(r["repo"], r["case"]) for r in rows], expected)
        for row in rows:
            if row["case"] == "simulator":
                self.assertEqual(row["final_verdict"], baseline[row["repo"]])
                self.assertEqual(row["unseen_prompts"], "0")
