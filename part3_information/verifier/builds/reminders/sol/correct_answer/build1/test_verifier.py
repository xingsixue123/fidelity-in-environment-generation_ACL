"""Local smoke checks against the supplied reference solutions."""

import copy
import json
import unittest
from pathlib import Path

from verifier import verify


SPEC = Path("<data>/spec")
REFS = Path("<data>/correct_answers")


def episode(reference):
    pre = json.loads((SPEC / "pre_states/state_000.json").read_text())
    post = copy.deepcopy(pre)
    trace = []
    for index, call in enumerate(reference["tool_calls"]):
        tool, args = call["tool"], call["args"]
        item = {"tool": tool, "args": args, "ok": True, "result": None, "error": None}
        if tool == "add_reminder":
            if not isinstance(args.get("reminder_timestamp"), (int, float)):
                item["ok"] = False
                item["error"] = "invalid timestamp"
            else:
                identifier = f"added-{index}"
                item["result"] = identifier
                post["REMINDER"]["new"].append({
                    "reminder_id": identifier,
                    "content": args["content"],
                    "creation_timestamp": 1778862600.0,
                    "reminder_timestamp": args["reminder_timestamp"],
                    "latitude": args.get("latitude"),
                    "longitude": args.get("longitude"),
                })
        elif tool == "modify_reminder":
            row = post["REMINDER"]["seed"][args["reminder_id"]]
            for field in ("content", "reminder_timestamp", "latitude", "longitude"):
                if field in args:
                    row[field] = args[field]
            row["creation_timestamp"] = 1778862600.0
        elif tool == "remove_reminder":
            del post["REMINDER"]["seed"][args["reminder_id"]]
        trace.append(item)
    return pre, post, trace


class VerifierTests(unittest.TestCase):
    def test_references(self):
        for path in sorted(REFS.glob("*.json")):
            reference = json.loads(path.read_text())
            with self.subTest(reference["task_id"]):
                pre, post, trace = episode(reference)
                self.assertEqual(verify(reference["task_id"], pre, post, trace, reference["final_answer"]), "PASS")

    def test_wrong_and_malformed(self):
        reference = json.loads((REFS / "t02_add_tomorrow_5pm_milk.json").read_text())
        pre, post, trace = episode(reference)
        post["REMINDER"]["new"][0]["reminder_timestamp"] += 3600
        self.assertEqual(verify(reference["task_id"], pre, post, trace, reference["final_answer"]), "FAIL")
        self.assertEqual(verify(reference["task_id"], None, post, trace, None), "FAIL")

    def test_side_effects_and_answers(self):
        add = json.loads((REFS / "t01_add_passport_date.json").read_text())
        pre, post, trace = episode(add)
        trace.append({"tool": "remove_reminder", "args": {"reminder_id": "unrelated"}, "ok": True, "result": None, "error": None})
        self.assertEqual(verify(add["task_id"], pre, post, trace, add["final_answer"]), "FAIL")

        query = json.loads((REFS / "t17_answer_upcoming.json").read_text())
        pre, post, trace = episode(query)
        self.assertEqual(verify(query["task_id"], pre, post, trace, "Your next reminder is to pay rent."), "FAIL")

        noop = json.loads((REFS / "t22_noop_plants_exist.json").read_text())
        pre, post, trace = episode(noop)
        post["REMINDER"]["new"].append({"reminder_id": "duplicate", "content": "Water the plants", "creation_timestamp": 1778862600.0, "reminder_timestamp": 1779037200.0, "latitude": None, "longitude": None})
        self.assertEqual(verify(noop["task_id"], pre, post, trace, noop["final_answer"]), "FAIL")


if __name__ == "__main__":
    unittest.main()
