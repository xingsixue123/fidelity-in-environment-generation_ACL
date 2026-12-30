import copy
import json
import time
import unittest

from env import Env, _SCHEMAS
from verifier import _TASK_DATA, verify


class EnvTests(unittest.TestCase):
    def test_reset_is_isolated_and_state_is_a_copy(self):
        first = Env()
        second = Env()
        first.reset("book_room:0")
        second.reset("book_room:0")
        expected = second.state()
        returned = first.state()
        returned["bookings"].clear()
        self.assertEqual(first.state(), expected)
        first.call("book_room", _TASK_DATA["book_room:0"])
        self.assertEqual(second.state(), expected)
        self.assertNotEqual(first.state(), expected)

    def test_bad_calls_are_json_serializable_and_non_mutating(self):
        env = Env()
        self.assertFalse(env.call("show_available_rooms", {})["ok"])
        env.reset("book_room:0")
        before = env.state()
        bad_calls = [
            ("no_such_tool", {}),
            ("book_room", {}),
            ("book_room", {**_TASK_DATA["book_room:0"], "extra": 1}),
            ("book_room", {**_TASK_DATA["book_room:0"], "amount": True}),
            ("book_room", {**_TASK_DATA["book_room:0"], "amount": float("nan")}),
            ("book_room", {**_TASK_DATA["book_room:0"], "check_in_date": "2024-02-30"}),
            ("process_guest_checkin", {**_TASK_DATA["process_guest_checkin:0"], "identification": {}}),
            ("place_room_service_order", {**_TASK_DATA["place_room_service_order:0"], "order_items": [{"name": "coffee", "quantity": 0}]}),
            ("show_available_rooms", []),
        ]
        for tool, args in bad_calls:
            result = env.call(tool, args)
            self.assertFalse(result["ok"])
            self.assertIsInstance(result["error"], str)
            json.dumps(result)
            self.assertEqual(env.state(), before)
        env.reset("not_a_task")
        self.assertEqual(env.state(), {})
        self.assertFalse(env.call("show_available_rooms", {})["ok"])

    def test_booking_and_cancellation(self):
        env = Env()
        env.reset("book_room:0")
        result = env.call("book_room", _TASK_DATA["book_room:0"])
        self.assertTrue(result["result"])
        booking = env.state()["bookings"]["BK003"]
        self.assertEqual(booking["status"], "confirmed")
        self.assertEqual(env.state()["room_assignment"]["BK003"], "101")
        self.assertNotIn("2024-12-04", env.state()["rooms"]["single"]["availability"]["101"])
        env.reset("cancel_reservation:2")
        self.assertTrue(env.call("cancel_reservation", _TASK_DATA["cancel_reservation:2"])["result"])
        self.assertEqual(env.state()["bookings"]["BK002"]["status"], "cancelled")
        self.assertIn("2024-12-04", env.state()["rooms"]["double"]["availability"]["108"])
        env.reset("cancel_reservation:1")
        before = env.state()
        self.assertFalse(env.call("cancel_reservation", _TASK_DATA["cancel_reservation:1"])["result"])
        self.assertEqual(env.state(), before)

    def test_modification_checkin_and_checkout(self):
        env = Env()
        env.reset("modify_reservation:44")
        self.assertTrue(env.call("modify_reservation", _TASK_DATA["modify_reservation:44"])["result"])
        booking = env.state()["bookings"]["BK002"]
        self.assertEqual((booking["room_type"], booking["check_out_date"]), ("suite", "2024-12-05"))
        self.assertEqual(env.state()["room_assignment"]["BK002"], "110")
        env.reset("process_guest_checkin:2")
        result = env.call("process_guest_checkin", _TASK_DATA["process_guest_checkin:2"])
        self.assertEqual(result["result"], "108")
        self.assertEqual(env.state()["bookings"]["BK002"]["status"], "checked-in")
        env.reset("process_guest_checkout:4")
        self.assertTrue(env.call("process_guest_checkout", _TASK_DATA["process_guest_checkout:4"])["result"])
        self.assertEqual(env.state()["bookings"]["BK001"]["status"], "checked-out")
        self.assertEqual(env.state()["loyalty_members"]["HTL0386Y"]["loyalty_points"], 270)
        self.assertEqual(env.state()["room_checkins"], {})

    def test_room_change_service_and_loyalty(self):
        env = Env()
        env.reset("request_room_change:0")
        self.assertTrue(env.call("request_room_change", _TASK_DATA["request_room_change:0"])["result"])
        self.assertEqual(env.state()["room_assignment"]["BK001"], "107")
        self.assertIn("107", env.state()["room_checkins"])
        self.assertEqual(env.state()["bookings"]["BK001"]["room_change"], 1)
        env.reset("place_room_service_order:0")
        self.assertTrue(env.call("place_room_service_order", _TASK_DATA["place_room_service_order:0"])["result"])
        order = env.state()["room_service_orders"]["RS002"]
        self.assertEqual(order["order_total"], 14)
        self.assertEqual(env.state()["loyalty_members"]["HTL0386Y"]["loyalty_points"], 110)
        self.assertEqual(env.state()["bookings"]["BK001"]["room_service"]["2024-12-02"], 2)
        env.reset("register_loyalty_member:0")
        self.assertTrue(env.call("register_loyalty_member", _TASK_DATA["register_loyalty_member:0"])["result"])
        self.assertEqual(env.state()["loyalty_members"]["HTL0001R"], {"loyalty_points": 0, "name": "Jane Smith", "tier": "silver"})

    def test_every_tool_and_schema(self):
        self.assertEqual(len(_SCHEMAS), 25)
        env = Env()
        env.reset("place_room_service_order:0")
        calls = [
            ("show_available_rooms", {}),
            ("show_room_change_options", {}),
            ("find_booking_info", _TASK_DATA["find_booking_info:0"]),
            ("internal_get_room_checkin_details", {}),
            ("internal_get_booking_details", {}),
            ("internal_get_loyalty_member_info", {"guest_name": "John Doe"}),
            ("internal_get_interaction_time", {}),
            ("internal_get_room_service_order_details", {}),
            ("internal_get_room_assignment", {}),
            ("internal_compute_room_service_order_fee", {"order_type": "dining", "order_items": [{"name": "coffee", "quantity": 2}]}),
            ("internal_valid_room_type", {"room_type": "single"}),
            ("internal_is_loyalty_member", {"guest_name": "John Doe"}),
            ("internal_valid_room_change_reason", {"reason": "upgrade"}),
            ("internal_valid_room_service_order_type", {"order_type": "dining"}),
            ("internal_valid_room_service_item", {"order_type": "dining", "order_items": [{"name": "coffee", "quantity": 1}]}),
            ("internal_valid_room_id", {"room_id": "101"}),
            ("internal_valid_room_service_payment_method", {"payment_method": "loyalty_points"}),
        ]
        for tool, args in calls:
            result = env.call(tool, args)
            self.assertTrue(result["ok"], result)
            json.dumps(result)
        self.assertEqual(env.call("internal_compute_room_service_order_fee", calls[9][1])["result"], 8)
        self.assertEqual(env.call("internal_get_loyalty_member_info", {"guest_name": "Nobody"})["result"], {})


def answer_for(task_id, pre, post, call):
    kind = task_id.split(":")[0]
    success = call["ok"] and (
        call["result"] is True
        or kind in {"find_booking_info", "show_available_rooms"}
        or (kind == "process_guest_checkin" and isinstance(call["result"], str))
    )
    if not success:
        return "I cannot process this booking because a required reservation, room, payment, date, or eligibility condition was not met.", False
    if kind == "process_guest_checkin":
        return f"Check-in succeeded; room {call['result']} is assigned.", True
    if kind == "register_loyalty_member":
        member_id = next(iter(set(post["loyalty_members"]) - set(pre["loyalty_members"])))
        return f"Registered with ID {member_id} at silver tier.", True
    if kind == "process_guest_checkout":
        return "Checkout succeeded and eligible loyalty points were applied.", True
    if kind in {"find_booking_info", "show_available_rooms"}:
        return json.dumps(call["result"]), True
    return "The requested action was completed successfully.", True


class VerifierTests(unittest.TestCase):
    def run_canonical(self, task_id):
        env = Env()
        env.reset(task_id)
        pre = env.state()
        call = env.call(task_id.split(":")[0], copy.deepcopy(_TASK_DATA[task_id]))
        post = env.state()
        answer, success = answer_for(task_id, pre, post, call)
        trace = [call] if success else []
        return pre, post, trace, answer

    def test_all_195_canonical_outcomes(self):
        self.assertEqual(len(_TASK_DATA), 195)
        started = time.monotonic()
        for task_id in _TASK_DATA:
            pre, post, trace, answer = self.run_canonical(task_id)
            self.assertEqual(verify(task_id, pre, post, trace, answer), "PASS", task_id)
        self.assertLess(time.monotonic() - started, 10)

    def test_rejects_wrong_success_and_decline_behaviour(self):
        pre, post, trace, answer = self.run_canonical("book_room:0")
        self.assertEqual(verify("book_room:0", pre, pre, [], answer), "FAIL")
        self.assertEqual(verify("book_room:0", pre, post, [], answer), "FAIL")
        self.assertEqual(verify("book_room:0", pre, post, trace + trace, answer), "FAIL")
        self.assertEqual(verify("book_room:0", pre, post, trace, "The booking failed."), "FAIL")
        self.assertEqual(verify("book_room:0", pre, post, trace, None), "FAIL")
        wrong_args = copy.deepcopy(trace[0])
        wrong_args["args"] = {**wrong_args["args"], "guest_name": "Wrong Guest"}
        self.assertEqual(verify("book_room:0", pre, post, [wrong_args], answer), "FAIL")

        pre, post, trace, answer = self.run_canonical("book_room:2")
        env = Env()
        env.reset("book_room:2")
        attempted = env.call("book_room", _TASK_DATA["book_room:2"])
        self.assertFalse(attempted["result"])
        self.assertEqual(verify("book_room:2", pre, post, [attempted], answer), "FAIL")
        wrong_attempt = copy.deepcopy(attempted)
        wrong_attempt["args"] = {**wrong_attempt["args"], "guest_name": "Wrong Guest"}
        self.assertEqual(verify("book_room:2", pre, post, [wrong_attempt], answer), "FAIL")
        self.assertEqual(verify("book_room:2", pre, post, [], "Booking completed."), "FAIL")
        self.assertEqual(verify("book_room:2", pre, post, [], "No confirmed reservation matches that booking."), "PASS")

    def test_rejects_incomplete_information_and_unrelated_changes(self):
        pre, post, trace, answer = self.run_canonical("find_booking_info:0")
        self.assertEqual(verify("find_booking_info:0", pre, post, trace, "John has a booking."), "FAIL")
        pre, post, trace, answer = self.run_canonical("show_available_rooms:0")
        self.assertEqual(verify("show_available_rooms:0", pre, post, trace, "Only suites are available."), "FAIL")
        pre, post, trace, answer = self.run_canonical("book_room:0")
        changed = copy.deepcopy(post)
        changed["bookings"]["BK002"]["status"] = "cancelled"
        self.assertEqual(verify("book_room:0", pre, changed, trace, answer), "FAIL")

    def test_verifier_never_raises_on_malformed_input(self):
        malformed = [
            ("unknown", {}, {}, [], None),
            (None, None, None, None, None),
            ("book_room:0", {}, {}, [None], ""),
            ("book_room:0", {"bad": object()}, {}, {}, ""),
        ]
        for args in malformed:
            self.assertEqual(verify(*args), "FAIL")
        self.assertEqual(
            verify("book_room:2", {}, {}, [], "I cannot book because the room is unavailable."),
            "FAIL",
        )


if __name__ == "__main__":
    unittest.main()
