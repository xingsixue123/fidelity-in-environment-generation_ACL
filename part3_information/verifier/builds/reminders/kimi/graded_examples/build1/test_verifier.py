import json
import unittest
from pathlib import Path

from verifier import verify


EXAMPLES = Path("<data>/graded_examples.jsonl")


def load_episodes():
    with EXAMPLES.open() as source:
        return [json.loads(line) for line in source]


def example(example_id):
    return next(episode for episode in load_episodes() if episode["example_id"] == example_id)


class VerifierTests(unittest.TestCase):
    def test_all_graded_examples(self):
        for episode in load_episodes():
            with self.subTest(example=episode["example_id"]):
                actual = verify(episode["task_id"], episode["pre"], episode["post"], episode["trace"], episode["answer"])
                self.assertEqual(actual, episode["reference_verdict"])

    def test_reasonable_add_paraphrase(self):
        episode = example("725ca77901")
        episode["trace"][-1]["args"]["content"] = "Passport renewal"
        episode["post"]["REMINDER"]["new"][0]["content"] = "Passport renewal"
        self.assertEqual(verify(episode["task_id"], episode["pre"], episode["post"], episode["trace"], None), "PASS")

    def test_forged_final_state_fails(self):
        episode = example("725ca77901")
        episode["trace"] = []
        self.assertEqual(verify(episode["task_id"], episode["pre"], episode["post"], [], None), "FAIL")

    def test_correct_read_answer_does_not_require_a_particular_trace(self):
        episode = example("f3c04824b1")
        self.assertEqual(verify(episode["task_id"], episode["pre"], episode["post"], [], "3"), "PASS")

    def test_false_noop_confirmation_fails(self):
        episode = example("2d21519f89")
        self.assertEqual(verify(episode["task_id"], episode["pre"], episode["post"], [], "I deleted it."), "FAIL")

    def test_correct_optional_answer_metadata(self):
        episode = example("ae185bb437")
        answer = "Buy tickets for Merrily next week; created Thursday at 9:30 AM, due Friday at 9:29 AM."
        self.assertEqual(verify(episode["task_id"], episode["pre"], episode["post"], episode["trace"], answer), "PASS")
        answer = answer.replace("created Thursday at 9:30", "created Thursday at 9:29")
        self.assertEqual(verify(episode["task_id"], episode["pre"], episode["post"], episode["trace"], answer), "FAIL")

    def test_malformed_inputs_never_raise(self):
        cases = [(None, None, None, None, None), ("t01_add_passport_date", {}, {}, [None], None),
                 ("t20_answer_dentist_when", {}, {}, [], 3)]
        for arguments in cases:
            self.assertEqual(verify(*arguments), "FAIL")


if __name__ == "__main__":
    unittest.main()
