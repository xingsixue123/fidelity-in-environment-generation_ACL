import copy
import json
import unittest
from pathlib import Path

from verifier import NOW, verify


SPEC = Path("<data>/spec")
REFS = Path("<data>/correct_answers")


def episode_from_reference(reference, pre):
    post = copy.deepcopy(pre)
    trace = []
    for index, call in enumerate(reference["tool_calls"]):
        tool = call["tool"]
        args = call["args"]
        ok = True
        if tool == "add_reminder":
            if isinstance(args["reminder_timestamp"], (int, float)):
                reminder_id = f"new-{index}"
                post["REMINDER"]["new"].append({
                    "reminder_id": reminder_id,
                    "content": args["content"],
                    "creation_timestamp": NOW,
                    "reminder_timestamp": args["reminder_timestamp"],
                    "latitude": args.get("latitude"),
                    "longitude": args.get("longitude"),
                })
            else:
                ok = False
        elif tool == "modify_reminder":
            record = post["REMINDER"]["seed"][args["reminder_id"]]
            for field in ("content", "reminder_timestamp", "latitude", "longitude"):
                if field in args:
                    record[field] = args[field]
            record["creation_timestamp"] = NOW
        elif tool == "remove_reminder":
            del post["REMINDER"]["seed"][args["reminder_id"]]
        trace.append({"tool": tool, "args": args, "ok": ok, "result": None, "error": None})
    return post, trace


class VerifierTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pre = json.loads((SPEC / "pre_states/state_000.json").read_text())

    def test_all_reference_episodes(self):
        for path in sorted(REFS.glob("*.json")):
            with self.subTest(path=path.name):
                reference = json.loads(path.read_text())
                post, trace = episode_from_reference(reference, self.pre)
                self.assertEqual(
                    verify(reference["task_id"], self.pre, post, trace, reference["final_answer"]),
                    "PASS",
                )

    def test_wrong_addition_time_fails(self):
        reference = json.loads((REFS / "t01_add_passport_date.json").read_text())
        post, trace = episode_from_reference(reference, self.pre)
        post["REMINDER"]["new"][0]["reminder_timestamp"] += 3600
        self.assertEqual(verify(reference["task_id"], self.pre, post, trace, None), "FAIL")

    def test_unrelated_modification_fails(self):
        reference = json.loads((REFS / "t15_remove_warriors.json").read_text())
        post, trace = episode_from_reference(reference, self.pre)
        post["REMINDER"]["seed"][next(iter(post["REMINDER"]["seed"]))]["content"] = "changed"
        self.assertEqual(verify(reference["task_id"], self.pre, post, trace, None), "FAIL")

    def test_question_requires_correct_answer_and_no_mutation(self):
        reference = json.loads((REFS / "t20_answer_dentist_when.json").read_text())
        post, trace = episode_from_reference(reference, self.pre)
        task_id = reference["task_id"]
        self.assertEqual(verify(task_id, self.pre, post, trace, "Monday at 9 PM"), "FAIL")
        self.assertEqual(verify(task_id, self.pre, post, trace, "Monday at 9 AM"), "PASS")
        post["REMINDER"]["new"].append(copy.deepcopy(post["REMINDER"]["new"][0]) if post["REMINDER"]["new"] else {})
        self.assertEqual(verify(task_id, self.pre, post, trace, "Monday at 9 AM"), "FAIL")

    def test_conditional_addition_fails_when_plant_already_exists(self):
        post = copy.deepcopy(self.pre)
        post["REMINDER"]["new"].append({
            "reminder_id": "duplicate",
            "content": "Water the plants",
            "creation_timestamp": NOW,
            "reminder_timestamp": 1779037200,
            "latitude": None,
            "longitude": None,
        })
        self.assertEqual(verify("t22_noop_plants_exist", self.pre, post, [], None), "FAIL")

    def test_ticket_count_rejects_contradictory_count(self):
        reference = json.loads((REFS / "t21_answer_count_tickets.json").read_text())
        post, trace = episode_from_reference(reference, self.pre)
        task_id = reference["task_id"]
        answer = "Four reminders: Company SF, Merrily, and Warriors."
        self.assertEqual(verify(task_id, self.pre, post, trace, answer), "FAIL")
        self.assertEqual(verify(task_id, self.pre, post, trace, "I found three."), "PASS")

    def test_malformed_inputs_fail_without_raising(self):
        cases = [
            ("unknown", self.pre, self.pre, [], None),
            ("t17_answer_upcoming", self.pre, self.pre, [None], "bathing dress"),
            ("t17_answer_upcoming", self.pre, {}, [], "bathing dress"),
            ("t01_add_passport_date", self.pre, self.pre, [], None),
        ]
        for case in cases:
            with self.subTest(case=case[0]):
                self.assertEqual(verify(*case), "FAIL")


if __name__ == "__main__":
    unittest.main()
