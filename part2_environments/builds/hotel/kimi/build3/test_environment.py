import copy
import json
import time
import unittest

from env import Env
from hotel_core import preconditions, task_parameters
from task_data import TASK_DATA
from verifier import verify


class EnvironmentTests(unittest.TestCase):
    def answer_for(self, task_id, call, pre, post):
        action = task_id.split(":")[0]
        if action == "process_guest_checkin":
            return f"Check-in succeeded; assigned room {call['result']}."
        if action == "find_booking_info":
            return "John Doe has a single reservation with status checked-in."
        if action == "register_loyalty_member":
            old = set(pre["loyalty_members"])
            new_id = next(key for key in post["loyalty_members"] if key not in old)
            return f"Registration successful. Member ID {new_id}; initial tier silver."
        if action == "show_available_rooms":
            return json.dumps(post["rooms"])
        return "The requested action completed successfully."

    def test_reference_episode_for_every_task(self):
        for task_id in TASK_DATA:
            with self.subTest(task=task_id):
                action = task_id.split(":")[0]
                known, rules = task_parameters(task_id)
                env = Env()
                env.reset(task_id)
                pre = env.state()
                allowed, reason = preconditions(action, known, pre, rules)
                call = env.call(action, known)
                post = env.state()
                if allowed:
                    answer = self.answer_for(task_id, call, pre, post)
                else:
                    answer = f"I cannot complete the request: {reason}."
                self.assertEqual(verify(task_id, pre, post, [call], answer), "PASS")

    def test_wrong_outcomes_are_rejected(self):
        env = Env()
        env.reset("book_room:0")
        pre = env.state()
        args, _ = task_parameters("book_room:0")
        call = env.call("book_room", args)
        post = env.state()
        answer = "Booked successfully."
        self.assertEqual(verify("book_room:0", pre, post, [], answer), "FAIL")
        self.assertEqual(verify("book_room:0", pre, pre, [call], answer), "FAIL")
        wrong = dict(args, guest_name="Someone Else")
        other = Env()
        other.reset("book_room:0")
        wrong_call = other.call("book_room", wrong)
        self.assertEqual(verify("book_room:0", pre, other.state(), [wrong_call], answer), "FAIL")

        env.reset("book_room:2")
        pre = env.state()
        args, _ = task_parameters("book_room:2")
        call = env.call("book_room", args)
        self.assertFalse(call["result"])
        self.assertEqual(verify("book_room:2", pre, pre, [call], "Booked successfully."), "FAIL")
        forged = dict(call, ok=True, result=True)
        self.assertEqual(verify("book_room:2", pre, pre, [forged], "Booked successfully."), "FAIL")

    def test_bad_calls_and_never_raise(self):
        env = Env()
        self.assertFalse(env.call("show_available_rooms", {})["ok"])
        env.reset("book_room:0")
        for tool in [
            "show_available_rooms", "show_room_change_options", "book_room", "find_booking_info",
            "cancel_reservation", "modify_reservation", "process_guest_checkin", "process_guest_checkout",
            "request_room_change", "place_room_service_order", "register_loyalty_member",
            "internal_get_room_checkin_details", "internal_get_booking_details",
            "internal_get_loyalty_member_info", "internal_get_interaction_time",
            "internal_get_room_service_order_details", "internal_get_room_assignment",
            "internal_compute_room_service_order_fee", "internal_valid_room_type",
            "internal_is_loyalty_member", "internal_valid_room_change_reason",
            "internal_valid_room_service_order_type", "internal_valid_room_service_item",
            "internal_valid_room_id", "internal_valid_room_service_payment_method",
        ]:
            with self.subTest(tool=tool):
                response = env.call(tool, {})
                self.assertIn(response["ok"], [True, False])
                json.dumps(response)
        for malformed in [None, [], {"x": 1}, "bad"]:
            json.dumps(env.call("book_room", malformed))
        self.assertFalse(env.call("no_such_tool", {})["ok"])
        for values in [
            (None, None, None, None, None),
            ("bad", {}, {}, [], "no"),
            ("book_room:0", {}, {}, [None], "done"),
        ]:
            self.assertEqual(verify(*values), "FAIL")

    def test_verifier_is_fast(self):
        env = Env()
        env.reset("book_room:0")
        pre = env.state()
        args, _ = task_parameters("book_room:0")
        call = env.call("book_room", args)
        post = env.state()
        started = time.monotonic()
        for _ in range(20):
            self.assertEqual(verify("book_room:0", pre, post, [call], "Booked successfully."), "PASS")
        self.assertLess(time.monotonic() - started, 1.0)

    def test_reasonable_booking_answer_without_status(self):
        env = Env()
        env.reset("find_booking_info:0")
        pre = env.state()
        args, _ = task_parameters("find_booking_info:0")
        call = env.call("find_booking_info", args)
        answer = "John Doe has a single-room reservation from 2024-12-02 to 2024-12-04."
        self.assertEqual(verify("find_booking_info:0", pre, env.state(), [call], answer), "PASS")


if __name__ == "__main__":
    unittest.main()
