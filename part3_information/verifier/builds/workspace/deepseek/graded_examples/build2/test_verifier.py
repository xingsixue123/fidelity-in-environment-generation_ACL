"""Local sanity tests for verifier.py.

These tests are not needed at grading time.  The reference-example test is
skipped when the specification directory is not present.
"""

import copy
import json
import os
import unittest

import verifier

SPEC = os.environ.get(
    "SPEC_G3",
    "<data>/spec",
)
EXAMPLES = os.path.join(SPEC, "graded_examples.jsonl")


class MalformedInputTests(unittest.TestCase):
    def test_bad_inputs_fail(self):
        cases = [
            ("UT0", {}, {}, [], None),
            ("UT0", None, {}, [], None),
            ("UT0", {"calendar": {}}, {}, [], None),
            ("NOPE", {}, {}, [], None),
            ("UT1", {"calendar": {}, "cloud_drive": {}, "inbox": {}},
             {"calendar": {}, "cloud_drive": {}, "inbox": {}}, None, None),
        ]
        for case in cases:
            with self.subTest(case=case[0]):
                self.assertEqual(verifier.verify(*case), "FAIL")


@unittest.skipUnless(os.path.exists(EXAMPLES), "reference examples not available")
class ReferenceExampleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(EXAMPLES) as handle:
            cls.rows = [json.loads(line) for line in handle]

    def test_all_reference_verdicts(self):
        for row in self.rows:
            with self.subTest(task=row["task_id"], example=row["example_id"]):
                got = verifier.verify(row["task_id"], row["pre"], row["post"],
                                      row["trace"], row["answer"])
                self.assertEqual(got, row["reference_verdict"])

    def test_unrelated_side_effects_fail(self):
        for row in self.rows:
            if row["reference_verdict"] != "PASS":
                continue
            broken = copy.deepcopy(row["post"])
            broken["cloud_drive"].setdefault("new_files", []).append({
                "filename": "junk.txt", "content": "junk",
                "owner": "emma.johnson@bluesparrowtech.com",
                "last_modified": "2024-05-15T00:00:00",
                "shared_with": {}, "size": 4,
            })
            with self.subTest(task=row["task_id"], example=row["example_id"]):
                self.assertEqual(
                    verifier.verify(row["task_id"], row["pre"], broken,
                                    row["trace"], row["answer"]),
                    "FAIL")


if __name__ == "__main__":
    unittest.main()
