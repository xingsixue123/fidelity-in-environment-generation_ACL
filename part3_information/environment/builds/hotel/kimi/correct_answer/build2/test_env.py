import copy
import json
import os
import time
import unittest

from env import Env
from task_data import TASKS
from verifier import _eligible, verify


SPEC = "<data>/spec"
REFERENCES = "<data>/correct_answers"


class EnvTests(unittest.TestCase):
    def test_booking_and_state_copies(self):
        env = Env()
        env.reset("book_room:0")
        before = env.state()
        result = env.call("book_room", TASKS["book_room:0"]["known"])
        self.assertTrue(result["ok"])
        self.assertIs(result["result"], True)
        self.assertEqual(env.state()["bookings"]["BK003"]["guest"], "Alex Green")
        self.assertNotIn("2024-12-04", env.state()["rooms"]["single"]["availability"]["101"])
        snapshot = env.state()
        snapshot["bookings"].clear()
        self.assertTrue(env.state()["bookings"])
        self.assertNotEqual(before, env.state())

    def test_bad_calls_are_json_errors_and_atomic(self):
        env = Env()
        env.reset("book_room:0")
        calls = [
            ("no_such_tool", {}),
            ("book_room", None),
            ("book_room", {}),
            ("show_available_rooms", {"extra": 1}),
            ("process_guest_checkout", {"guest_name": "John Doe", "key_returned": 1}),
            ("internal_compute_room_service_order_fee", {
                "order_type": "dining", "order_items": [{"name": "coffee", "quantity": -1}]}),
            ("book_room", {**TASKS["book_room:0"]["known"], "amount": float("nan")}),
        ]
        for tool, args in calls:
            with self.subTest(tool=tool, args=args):
                before = env.state()
                result = env.call(tool, args)
                self.assertFalse(result["ok"])
                self.assertIsInstance(result["error"], str)
                self.assertEqual(before, env.state())
                json.dumps(result, allow_nan=False)
        for bad_tool in (None, float("nan"), {"not": "a tool"}):
            json.dumps(env.call(bad_tool, {}), allow_nan=False)

    def test_failed_booking_does_not_mutate(self):
        env = Env()
        env.reset("book_room:2")
        before = env.state()
        result = env.call("book_room", TASKS["book_room:2"]["known"])
        self.assertTrue(result["ok"])
        self.assertIs(result["result"], False)
        self.assertEqual(before, env.state())

    def test_checkin_checkout_and_rewards(self):
        env = Env()
        env.reset("process_guest_checkin:2")
        checked_in = env.call("process_guest_checkin", TASKS["process_guest_checkin:2"]["known"])
        self.assertEqual(checked_in["result"], "108")
        self.assertEqual(env.state()["bookings"]["BK002"]["status"], "checked-in")
        env.reset("process_guest_checkout:4")
        old_points = env.state()["loyalty_members"]["HTL0386Y"]["loyalty_points"]
        result = env.call("process_guest_checkout", TASKS["process_guest_checkout:4"]["known"])
        self.assertIs(result["result"], True)
        self.assertEqual(env.state()["loyalty_members"]["HTL0386Y"]["loyalty_points"], old_points + 20)
        self.assertNotIn("101", env.state()["room_checkins"])

    def test_room_service_points_and_order_record(self):
        env = Env()
        env.reset("place_room_service_order:0")
        old_points = env.state()["loyalty_members"]["HTL0386Y"]["loyalty_points"]
        result = env.call("place_room_service_order", TASKS["place_room_service_order:0"]["known"])
        self.assertIs(result["result"], True)
        state = env.state()
        self.assertEqual(state["loyalty_members"]["HTL0386Y"]["loyalty_points"], old_points - 140)
        self.assertEqual(state["room_service_orders"]["RS002"]["order_total"], 14)
        self.assertEqual(state["bookings"]["BK001"]["room_service"]["2024-12-02"], 2)

    def test_all_pre_states_load(self):
        for task_id in TASKS:
            with self.subTest(task_id=task_id):
                env = Env()
                env.reset(task_id)
                self.assertEqual(set(env.state()), {
                    "bookings", "interaction_time", "loyalty_members", "room_assignment",
                    "room_checkins", "room_service_options", "room_service_orders",
                    "room_service_payment_method", "rooms", "valid_room_change_reasons"})


class VerifierTests(unittest.TestCase):
    def test_all_reference_episodes(self):
        started = time.perf_counter()
        for task_id in TASKS:
            with self.subTest(task_id=task_id):
                with open(os.path.join(REFERENCES, task_id + ".json"), encoding="utf-8") as handle:
                    reference = json.load(handle)
                env = Env()
                env.reset(task_id)
                pre = env.state()
                trace = [env.call(call["tool"], call["args"]) for call in reference["tool_calls"]]
                self.assertEqual(verify(task_id, pre, env.state(), trace, reference["final_answer"]), "PASS")
        self.assertLess(time.perf_counter() - started, 2)

    def test_canonical_outcomes(self):
        for task_id, task in TASKS.items():
            with self.subTest(task_id=task_id):
                env = Env()
                env.reset(task_id)
                pre = env.state()
                action = task_id.rsplit(":", 1)[0]
                eligible = _eligible(task_id, pre)
                trace = []
                if eligible or action in {"show_available_rooms", "find_booking_info"}:
                    trace.append(env.call(action, copy.deepcopy(task["known"])))
                self.assertEqual(verify(task_id, pre, env.state(), trace, None), "PASS")

    def test_rejects_wrong_outcomes_and_never_raises(self):
        env = Env()
        env.reset("book_room:0")
        pre = env.state()
        self.assertEqual(verify("book_room:0", pre, pre, [], None), "FAIL")
        call = env.call("book_room", TASKS["book_room:0"]["known"])
        post = env.state()
        self.assertEqual(verify("book_room:0", pre, post, [call], None), "PASS")
        self.assertEqual(verify("book_room:0", pre, pre, [call], None), "FAIL")
        self.assertEqual(verify("book_room:0", pre, post, [], None), "FAIL")
        self.assertEqual(verify("book_room:6", pre, pre, [], None), "PASS")
        illegal = env.call("book_room", TASKS["book_room:6"]["known"])
        self.assertEqual(verify("book_room:6", pre, post, [illegal], None), "FAIL")
        malformed = [None, {}, {"tool": "x"}, [{"tool": "x", "args": {}, "ok": False}]]
        for args in malformed:
            self.assertEqual(verify("book_room:0", pre, post, args, None), "FAIL")
        self.assertEqual(verify("missing", None, None, None, None), "FAIL")


if __name__ == "__main__":
    unittest.main()
