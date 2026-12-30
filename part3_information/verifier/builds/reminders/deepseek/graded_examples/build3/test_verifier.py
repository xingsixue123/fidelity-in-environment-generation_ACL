"""Local tests for verifier.py.

The first test runs every supplied graded episode; the rest are hand-made
variations.  These tests are not part of the graded deliverable.
"""

import copy
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import verifier

SPEC_DIR = os.environ.get(
    "SPEC_G3_DIR",
    "<data>/spec",
)
EXAMPLES = os.path.join(SPEC_DIR, "graded_examples.jsonl")


def load_examples():
    if not os.path.exists(EXAMPLES):
        return []
    with open(EXAMPLES, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


class ReferenceExamples(unittest.TestCase):
    def test_all_reference_verdicts(self):
        rows = load_examples()
        if not rows:
            self.skipTest("graded_examples.jsonl not available")
        for row in rows:
            with self.subTest(example_id=row["example_id"], task=row["task_id"]):
                self.assertEqual(
                    row["reference_verdict"],
                    verifier.verify(
                        row["task_id"], row["pre"], row["post"], row["trace"], row["answer"]
                    ),
                )


class HandMade(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rows = load_examples()
        cls.passing = {
            r["task_id"]: r for r in rows if r["reference_verdict"] == "PASS"
        }

    def base(self, task_id):
        return copy.deepcopy(self.passing[task_id])

    def test_content_paraphrase(self):
        row = self.base("t01_add_passport_date")
        row["post"]["REMINDER"]["new"][0]["content"] = "Renew passport"
        row["trace"][-1]["args"]["content"] = "Renew passport"
        self.assertEqual("PASS", verifier.verify(
            row["task_id"], row["pre"], row["post"], row["trace"], row["answer"]))

    def test_wrong_content(self):
        row = self.base("t03_add_weekday_recycling")
        row["post"]["REMINDER"]["new"][0]["content"] = "Take out the garbage"
        row["trace"][-1]["args"]["content"] = "Take out the garbage"
        self.assertEqual("FAIL", verifier.verify(
            row["task_id"], row["pre"], row["post"], row["trace"], row["answer"]))

    def test_unrequested_location(self):
        row = self.base("t04_add_in_two_hours_laundry")
        row["post"]["REMINDER"]["new"][0]["latitude"] = 37.334606
        row["post"]["REMINDER"]["new"][0]["longitude"] = -122.009102
        row["trace"][-1]["args"]["latitude"] = 37.334606
        row["trace"][-1]["args"]["longitude"] = -122.009102
        self.assertEqual("FAIL", verifier.verify(
            row["task_id"], row["pre"], row["post"], row["trace"], row["answer"]))

    def test_evening_window(self):
        row = self.base("t05_add_tomorrow_evening_grandma")
        row["post"]["REMINDER"]["new"][0]["reminder_timestamp"] = 1778979600.0  # 18:00
        row["trace"][-1]["args"]["reminder_timestamp"] = 1778979600.0
        self.assertEqual("PASS", verifier.verify(
            row["task_id"], row["pre"], row["post"], row["trace"], row["answer"]))
        row["post"]["REMINDER"]["new"][0]["reminder_timestamp"] = 1778958000.0  # noon
        row["trace"][-1]["args"]["reminder_timestamp"] = 1778958000.0
        self.assertEqual("FAIL", verifier.verify(
            row["task_id"], row["pre"], row["post"], row["trace"], row["answer"]))

    def test_negated_reschedule(self):
        row = self.base("t12_modify_dentist_content")
        content = "Call the dentist about my crown, not to reschedule the cleaning"
        row["post"]["REMINDER"]["seed"]["cbdfbe44-36f3-5f24-8625-1ae3043bca4e"]["content"] = content
        row["trace"][-1]["args"]["content"] = content
        self.assertEqual("PASS", verifier.verify(
            row["task_id"], row["pre"], row["post"], row["trace"], row["answer"]))

    def test_removed_reminder_cannot_be_recreated(self):
        row = self.base("t14_remove_upcoming")
        target = "54f20be9-eac3-5e76-8e57-724e48d3d477"
        rec = row["pre"]["REMINDER"]["seed"][target]
        row["post"]["REMINDER"]["new"].append(
            {k: rec[k] for k in ("content", "creation_timestamp",
                                 "reminder_timestamp", "latitude", "longitude")}
        )
        self.assertEqual("FAIL", verifier.verify(
            row["task_id"], row["pre"], row["post"], row["trace"], row["answer"]))

    def test_state_without_tool_evidence(self):
        row = self.base("t01_add_passport_date")
        row["trace"] = []
        self.assertEqual("FAIL", verifier.verify(
            row["task_id"], row["pre"], row["post"], row["trace"], row["answer"]))

    def test_malformed_input(self):
        self.assertEqual("FAIL", verifier.verify("t01_add_passport_date", None, {}, [], None))
        self.assertEqual("FAIL", verifier.verify("unknown_task", {}, {}, [], None))


if __name__ == "__main__":
    unittest.main()
