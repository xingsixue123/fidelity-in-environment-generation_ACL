"""Optional sanity tests for verifier.py (the graded artifact is verifier.py)."""

import json
import os
import unittest

from verifier import verify

_SPEC = "<data>/spec"
_EXAMPLES = os.path.join(_SPEC, "graded_examples.jsonl")


class VerifierTests(unittest.TestCase):
    def test_malformed_never_raises(self):
        cases = [
            ("x", None, {}, [], None),
            ("t01_add_passport_date", {}, {}, [], None),
            ("t01_add_passport_date", {"REMINDER": None}, {}, [], None),
            (None, None, None, None, None),
        ]
        for case in cases:
            self.assertEqual(verify(*case), "FAIL")

    @unittest.skipUnless(os.path.exists(_EXAMPLES), "graded examples not available")
    def test_graded_examples(self):
        with open(_EXAMPLES, encoding="utf-8") as handle:
            rows = [json.loads(line) for line in handle if line.strip()]
        for row in rows:
            with self.subTest(task=row["task_id"], example=row["example_id"]):
                got = verify(row["task_id"], row["pre"], row["post"],
                             row["trace"], row["answer"])
                self.assertEqual(got, row["reference_verdict"])


if __name__ == "__main__":
    unittest.main()
