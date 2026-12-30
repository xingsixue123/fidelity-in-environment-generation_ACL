"""Local regression checks using the supplied reference calls."""

import copy
import json
from pathlib import Path
import unittest

from verifier import NOW, verify


SPEC = Path("<data>/spec")
REF = Path("<data>/correct_answers")


def episode(path):
    pre = json.loads((SPEC / "pre_states/state_000.json").read_text())
    post = copy.deepcopy(pre)
    ref = json.loads(path.read_text())
    trace = []
    for call in ref["tool_calls"]:
        name, args = call["tool"], call["args"]
        ok = True
        if name == "add_reminder" and not isinstance(args.get("reminder_timestamp"), (int, float)):
            ok = False
        trace.append({"tool": name, "args": args, "ok": ok, "result": None, "error": None if ok else "invalid argument"})
        if not ok:
            continue
        if name == "add_reminder":
            post["REMINDER"]["new"].append({
                "reminder_id": f"new-{len(post['REMINDER']['new'])}",
                "content": args["content"],
                "creation_timestamp": NOW,
                "reminder_timestamp": args["reminder_timestamp"],
                "latitude": args.get("latitude"),
                "longitude": args.get("longitude"),
            })
        if name == "modify_reminder":
            post["REMINDER"]["seed"][args["reminder_id"]].update({k: v for k, v in args.items() if k != "reminder_id"})
            post["REMINDER"]["seed"][args["reminder_id"]]["creation_timestamp"] = NOW
        if name == "remove_reminder":
            del post["REMINDER"]["seed"][args["reminder_id"]]
    return ref["task_id"], pre, post, trace, ref["final_answer"]


class VerifierTests(unittest.TestCase):
    def test_all_references(self):
        for path in sorted(REF.glob("*.json")):
            with self.subTest(path=path.name):
                self.assertEqual(verify(*episode(path)), "PASS")

    def test_wrong_time(self):
        args = list(episode(REF / "t01_add_passport_date.json"))
        args[2]["REMINDER"]["new"][0]["reminder_timestamp"] += 3600
        self.assertEqual(verify(*args), "FAIL")

    def test_unrelated_deletion(self):
        args = list(episode(REF / "t15_remove_warriors.json"))
        del args[2]["REMINDER"]["seed"]["3b2729a8-4029-5944-82c8-2e0524405047"]
        self.assertEqual(verify(*args), "FAIL")

    def test_wrong_answer(self):
        args = list(episode(REF / "t21_answer_count_tickets.json"))
        args[4] = "You have two reminders about tickets."
        self.assertEqual(verify(*args), "FAIL")

    def test_read_only_mutation(self):
        args = list(episode(REF / "t17_answer_upcoming.json"))
        args[3].append({"tool": "remove_reminder", "args": {"reminder_id": "unrelated"}, "ok": True, "result": None, "error": None})
        self.assertEqual(verify(*args), "FAIL")


if __name__ == "__main__":
    unittest.main()
