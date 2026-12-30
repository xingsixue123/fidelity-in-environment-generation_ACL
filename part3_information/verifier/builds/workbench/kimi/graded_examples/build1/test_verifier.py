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
        cls.good = {x["task_id"]: x for x in cls.examples if x["reference_verdict"] == "PASS"}

    def test_reference_examples(self):
        for example in self.examples:
            with self.subTest(example=example["example_id"]):
                actual = verify(example["task_id"], example["pre"], example["post"], example["trace"], example["answer"])
                self.assertEqual(example["reference_verdict"], actual)

    def test_extra_plot_is_rejected(self):
        example = self.good["calendar/016"]
        post = copy.deepcopy(example["post"])
        post["plots_data"]["file_paths"].append("plots/unrequested.png")
        self.assertEqual("FAIL", verify(example["task_id"], example["pre"], post, example["trace"], None))

    def test_duplicate_email_is_rejected(self):
        example = self.good["email/028"]
        post = copy.deepcopy(example["post"])
        post["emails"]["new"].append(copy.deepcopy(post["emails"]["new"][0]))
        self.assertEqual("FAIL", verify(example["task_id"], example["pre"], post, example["trace"], None))

    def test_malformed_inputs_never_raise(self):
        self.assertEqual("FAIL", verify("unknown", {}, {}, [], None))
        self.assertEqual("FAIL", verify("calendar/001", None, None, None, None))

    def test_corrected_tasks_without_positive_reference(self):
        by_id = {x["example_id"]: x for x in self.examples}
        example = by_id["4f6bfa856e"]
        post = copy.deepcopy(example["post"])
        post["plots_data"] = copy.deepcopy(example["pre"]["plots_data"])
        self.assertEqual("PASS", verify(example["task_id"], example["pre"], post, example["trace"][:1], None))

        example = by_id["91a29c64d0"]
        post = copy.deepcopy(example["post"])
        post["emails"]["new"] = post["emails"]["new"][:1]
        self.assertEqual("PASS", verify(example["task_id"], example["pre"], post, example["trace"][:1], None))


if __name__ == "__main__":
    unittest.main()
