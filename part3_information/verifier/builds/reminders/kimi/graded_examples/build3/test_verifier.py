import copy
import json
import unittest
from pathlib import Path

from verifier import verify


EXAMPLES = Path("<data>/graded_examples.jsonl")


class VerifierTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with EXAMPLES.open() as source:
            cls.examples = [json.loads(line) for line in source]

    def test_all_graded_examples(self):
        for index, example in enumerate(self.examples, 1):
            with self.subTest(example=index):
                actual = verify(
                    example["task_id"],
                    example["pre"],
                    example["post"],
                    example["trace"],
                    example["answer"],
                )
                self.assertEqual(actual, example["reference_verdict"])

    def test_valid_answer_paraphrases(self):
        variants = {
            49: "Buy the navy bathing dress.",
            52: "Buy tickets for Merrily next week.",
            55: "Look for Company SF tickets.",
            58: "May 18, 2026 at 9:00 AM",
            61: "There are three matching reminders.",
            64: "That reminder already exists, so I did not add another.",
            67: "No such reminder was found, so nothing was deleted.",
        }
        for number, answer in variants.items():
            with self.subTest(example=number):
                example = copy.deepcopy(self.examples[number - 1])
                self.assertEqual(
                    verify(example["task_id"], example["pre"], example["post"], example["trace"], answer),
                    "PASS",
                )

    def test_wrong_answer_facts(self):
        variants = {49: "Bathing dress at 9:30 AM today.", 58: "Monday at half past nine."}
        for number, answer in variants.items():
            with self.subTest(example=number):
                example = copy.deepcopy(self.examples[number - 1])
                self.assertEqual(
                    verify(example["task_id"], example["pre"], example["post"], example["trace"], answer),
                    "FAIL",
                )

    def test_add_requires_tool_evidence(self):
        example = copy.deepcopy(self.examples[0])
        self.assertEqual(
            verify(example["task_id"], example["pre"], example["post"], [], None),
            "FAIL",
        )

    def test_time_tolerance(self):
        example = copy.deepcopy(self.examples[24])
        target = "54f20be9-eac3-5e76-8e57-724e48d3d477"
        for delta, expected in ((60, "PASS"), (61, "FAIL")):
            with self.subTest(delta=delta):
                changed = copy.deepcopy(example)
                changed["post"]["REMINDER"]["seed"][target]["reminder_timestamp"] = 1778976000 + delta
                self.assertEqual(
                    verify(changed["task_id"], changed["pre"], changed["post"], changed["trace"], None),
                    expected,
                )

    def test_malformed_input_fails_closed(self):
        calls = [
            (None, None, None, None, None),
            ("t01_add_passport_date", {}, {}, [], None),
            ("t23_noop_no_cat_reminder", self.examples[66]["pre"], self.examples[66]["post"], [], ""),
            ("unknown", {}, {}, [], None),
        ]
        for arguments in calls:
            with self.subTest(arguments=arguments):
                self.assertEqual(verify(*arguments), "FAIL")


if __name__ == "__main__":
    unittest.main()
