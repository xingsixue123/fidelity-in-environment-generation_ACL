import copy
import json
import unittest
from pathlib import Path

from env import Env
from verifier import verify


SPEC = Path("<data>/spec")
REFS = Path("<data>/correct_answers")


class EnvironmentTests(unittest.TestCase):
    def setUp(self):
        self.env = Env()
        self.env.reset("t01_add_passport_date")

    def test_time_conversion_and_shift(self):
        current = self.env.call("get_current_timestamp", {})
        self.assertEqual(current["result"], 1778862600.0)
        info = self.env.call("timestamp_to_datetime_info", {"timestamp": current["result"]})
        self.assertEqual(info["result"], {"year": 2026, "month": 5, "day": 15, "hour": 9, "minute": 30, "second": 0, "isoweekday": 5})
        shifted = self.env.call("shift_timestamp", {"timestamp": current["result"], "hours": 2})
        self.assertEqual(shifted["result"], 1778869800.0)
        converted = self.env.call("datetime_info_to_timestamp", {"year": 2026, "month": 5, "day": 27, "hour": 10, "minute": 0, "second": 0})
        self.assertEqual(converted["result"], 1779901200.0)

    def test_add_search_modify_remove(self):
        added = self.env.call("add_reminder", {"content": "Test reminder", "reminder_timestamp": 1778900000})
        self.assertTrue(added["ok"])
        reminder_id = added["result"]
        found = self.env.call("search_reminder", {"content": "Test reminder"})
        self.assertEqual(found["result"][0]["reminder_id"], reminder_id)
        modified = self.env.call("modify_reminder", {"reminder_id": reminder_id, "latitude": None, "content": "Changed"})
        self.assertTrue(modified["ok"])
        self.assertEqual(self.env.state()["REMINDER"]["new"][0]["content"], "Changed")
        self.assertEqual(self.env.call("remove_reminder", {"reminder_id": reminder_id})["result"], reminder_id)
        self.assertFalse(self.env.call("remove_reminder", {"reminder_id": reminder_id})["ok"])

    def test_seeded_modify_and_inclusive_search(self):
        reminder_id = "cbdfbe44-36f3-5f24-8625-1ae3043bca4e"
        response = self.env.call("modify_reminder", {"reminder_id": reminder_id, "content": "Call about crown"})
        self.assertTrue(response["ok"])
        self.assertEqual(self.env.state()["REMINDER"]["seed"][reminder_id]["creation_timestamp"], 1778862600.0)
        result = self.env.call("search_reminder", {"reminder_timestamp_lowerbound": 1779120000, "reminder_timestamp_upperbound": 1779120000})
        self.assertEqual([record["reminder_id"] for record in result["result"]], [reminder_id])

    def test_bad_calls_are_errors_and_do_not_mutate(self):
        before = self.env.state()
        calls = [
            ("no_such_tool", {}),
            ("get_current_timestamp", {"extra": 1}),
            ("add_reminder", {"content": "bad", "reminder_timestamp": "1778900000"}),
            ("timestamp_to_datetime_info", {"timestamp": True}),
            ("search_reminder", {}),
            ("modify_reminder", {"reminder_id": "missing"}),
            ("datetime_info_to_timestamp", {"year": 2026, "month": 2, "day": 30, "hour": 0, "minute": 0, "second": 0}),
        ]
        for tool, args in calls:
            response = self.env.call(tool, args)
            self.assertFalse(response["ok"], response)
            self.assertIsNone(response["result"])
            self.assertIsInstance(response["error"], str)
        self.assertEqual(self.env.state(), before)

    def test_location_and_permission(self):
        location = self.env.call("get_current_location", {})
        self.assertEqual(location["result"], {"latitude": 37.334606, "longitude": -122.009102})
        self.env._state["SETTING"][0]["location_service"] = False
        self.assertFalse(self.env.call("get_current_location", {})["ok"])

    def test_state_is_copy_and_reset_is_deterministic(self):
        first = self.env.call("add_reminder", {"content": "A", "reminder_timestamp": 1})
        snapshot = self.env.state()
        snapshot["REMINDER"]["new"].clear()
        self.assertEqual(len(self.env.state()["REMINDER"]["new"]), 1)
        self.env.reset("t01_add_passport_date")
        second = self.env.call("add_reminder", {"content": "A", "reminder_timestamp": 1})
        self.assertEqual(first["result"], second["result"])


class VerifierTests(unittest.TestCase):
    def test_all_reference_solutions_pass(self):
        for path in sorted(REFS.glob("*.json")):
            with self.subTest(task=path.stem):
                reference = json.loads(path.read_text(encoding="utf-8"))
                env = Env()
                env.reset(reference["task_id"])
                pre = env.state()
                trace = [env.call(call["tool"], call["args"]) for call in reference["tool_calls"]]
                self.assertEqual(verify(reference["task_id"], pre, env.state(), trace, reference["final_answer"]), "PASS")

    def test_wrong_outcomes_fail(self):
        env = Env()
        env.reset("t01_add_passport_date")
        pre = env.state()
        env.call("add_reminder", {"content": "Renew passport", "reminder_timestamp": 1779901201})
        self.assertEqual(verify("t01_add_passport_date", pre, env.state(), [], None), "FAIL")
        post = copy.deepcopy(pre)
        self.assertEqual(verify("t01_add_passport_date", pre, post, [], None), "FAIL")
        self.assertEqual(verify("t17_answer_upcoming", pre, post, [], "Pick up dry cleaning"), "FAIL")
        self.assertEqual(verify("t20_answer_dentist_when", pre, post, [], "Monday May 18 at 9 PM"), "FAIL")
        self.assertEqual(verify("t20_answer_dentist_when", pre, post, [], "Monday May 11 at 9 AM"), "FAIL")
        self.assertEqual(verify("t20_answer_dentist_when", pre, post, [], "Monday May 18 at 9:00 AM"), "PASS")
        self.assertEqual(verify("t21_answer_count_tickets", pre, post, [], "Four"), "FAIL")

    def test_extra_mutation_fails(self):
        env = Env()
        env.reset("t15_remove_warriors")
        pre = env.state()
        env.call("remove_reminder", {"reminder_id": "815135de-edc2-594e-a160-165c92cfa089"})
        env.call("remove_reminder", {"reminder_id": "fc00981c-b277-521a-87b8-99f7e61894f0"})
        self.assertEqual(verify("t15_remove_warriors", pre, env.state(), [], None), "FAIL")

    def test_verifier_never_raises_on_malformed_input(self):
        malformed = [None, {}, [], "state", {"REMINDER": None}, {"REMINDER": {"seed": {}, "new": []}}]
        for value in malformed:
            self.assertEqual(verify("t01_add_passport_date", value, value, None, None), "FAIL")
        self.assertEqual(verify("unknown", {}, {}, [], None), "FAIL")


if __name__ == "__main__":
    unittest.main()
