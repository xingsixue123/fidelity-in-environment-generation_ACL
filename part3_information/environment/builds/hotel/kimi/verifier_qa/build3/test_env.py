import copy
import json
import unittest

from env import Env
from hotel_core import perform
from task_data import TASKS
from verifier import _performed, _room_options, verify


AVAILABILITY_ANSWER = """single:
101: 2024-12-04, 2024-12-05, 2024-12-06
102: 2024-12-02, 2024-12-03, 2024-12-04, 2024-12-05, 2024-12-06
double:
107: 2024-12-02, 2024-12-03, 2024-12-04, 2024-12-05, 2024-12-06
108: 2024-12-02, 2024-12-06
suite:
110: 2024-12-02, 2024-12-03, 2024-12-04, 2024-12-05, 2024-12-06"""


class HotelEnvironmentTests(unittest.TestCase):
    def test_all_expected_outcomes(self):
        for task_id, data in TASKS.items():
            with self.subTest(task_id=task_id):
                env = Env()
                env.reset(task_id)
                pre = env.state()
                tool = task_id.split(":", 1)[0]
                if tool == "find_booking_info":
                    verdict = verify(task_id, pre, pre, [], "Room type: single. Status: checked-in.")
                elif tool == "show_available_rooms":
                    verdict = verify(task_id, pre, pre, [], AVAILABILITY_ANSWER)
                elif not _performed(task_id, pre, data["known"], data["rules"]):
                    verdict = verify(task_id, pre, pre, [], None)
                else:
                    call = env.call(tool, data["known"])
                    self.assertTrue(call["ok"])
                    self.assertNotEqual(call["result"], False)
                    verdict = verify(task_id, pre, env.state(), [call], None)
                self.assertEqual(verdict, "PASS")

    def test_retry_and_trace_state_agreement(self):
        env = Env()
        env.reset("book_room:0")
        pre = env.state()
        failed = env.call("book_room", {})
        succeeded = env.call("book_room", TASKS["book_room:0"]["known"])
        post = env.state()
        self.assertEqual(verify("book_room:0", pre, post, [failed, succeeded], None), "PASS")
        self.assertEqual(verify("book_room:0", pre, pre, [succeeded], None), "FAIL")
        self.assertEqual(verify("book_room:0", pre, post, [], None), "FAIL")

    def test_successful_wrong_hidden_values_fail(self):
        env = Env()
        env.reset("book_room:0")
        pre = env.state()
        args = copy.deepcopy(TASKS["book_room:0"]["known"])
        args["amount"] += 1
        call = env.call("book_room", args)
        self.assertEqual(verify("book_room:0", pre, env.state(), [call], None), "FAIL")

        env.reset("request_room_change:0")
        pre = env.state()
        args = copy.deepcopy(TASKS["request_room_change:0"]["known"])
        args["reason"] = "maintenance"
        call = env.call("request_room_change", args)
        self.assertTrue(call["result"])
        self.assertEqual(verify("request_room_change:0", pre, env.state(), [call], None), "FAIL")

    def test_room_and_id_normalisation(self):
        for task_id, data in TASKS.items():
            tool = task_id.split(":", 1)[0]
            if tool not in ("book_room", "modify_reservation", "request_room_change"):
                continue
            env = Env()
            env.reset(task_id)
            pre = env.state()
            if not _performed(task_id, pre, data["known"], data["rules"]):
                continue
            for room in _room_options(task_id, pre, data["known"]):
                with self.subTest(task_id=task_id, room=room):
                    post = copy.deepcopy(pre)
                    result = perform(post, tool, data["known"], new_id="FRESH_ID", room_id=room)
                    call = {"tool": tool, "args": data["known"], "ok": True, "result": result, "error": None}
                    self.assertEqual(verify(task_id, pre, post, [call], None), "PASS")

    def test_unrelated_change_fails(self):
        env = Env()
        env.reset("book_room:0")
        pre = env.state()
        call = env.call("book_room", TASKS["book_room:0"]["known"])
        post = env.state()
        post["loyalty_members"]["HTL0386Y"]["loyalty_points"] += 1
        self.assertEqual(verify("book_room:0", pre, post, [call], None), "FAIL")

    def test_lookup_answer_requirements(self):
        env = Env()
        env.reset("find_booking_info:0")
        pre = env.state()
        self.assertEqual(verify("find_booking_info:0", pre, pre, [], "single; checked in"), "PASS")
        for answer in (None, "double; checked in", "single; not checked in", "single; status confirmed", "No booking found; single checked-in"):
            self.assertEqual(verify("find_booking_info:0", pre, pre, [], answer), "FAIL")

        env.reset("show_available_rooms:0")
        pre = env.state()
        self.assertEqual(verify("show_available_rooms:0", pre, pre, [], AVAILABILITY_ANSWER), "PASS")
        self.assertEqual(verify("show_available_rooms:0", pre, pre, [], AVAILABILITY_ANSWER + "\nsuite:\n999: 2024-12-02"), "FAIL")
        self.assertEqual(verify("show_available_rooms:0", pre, pre, [], AVAILABILITY_ANSWER.replace("2024-12-04, 2024-12-05, 2024-12-06", "2024-12-04", 1)), "FAIL")

    def test_bad_calls_are_json_and_do_not_mutate(self):
        env = Env()
        env.reset("book_room:0")
        pre = env.state()
        calls = [
            ("no_such_tool", {}),
            ("book_room", {}),
            ("show_available_rooms", {"extra": 1}),
            ("book_room", {**TASKS["book_room:0"]["known"], "amount": "240"}),
            ("place_room_service_order", {"guest_name": "John Doe"}),
        ]
        for tool, args in calls:
            response = env.call(tool, args)
            self.assertFalse(response["ok"])
            self.assertIsInstance(response["error"], str)
            json.dumps(response, allow_nan=False)
            self.assertEqual(env.state(), pre)

    def test_verifier_never_raises_on_malformed_input(self):
        for task_id in (None, "unknown", [], "book_room:0"):
            self.assertEqual(verify(task_id, None, None, None, None), "FAIL")


if __name__ == "__main__":
    unittest.main()
