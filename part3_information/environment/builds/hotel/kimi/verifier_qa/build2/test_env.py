import copy
import json
import unittest

from env import DEFAULT_PRE_STATES, Env, SCHEMAS
from hotel_data import TASKS
from verifier import _expected_states, _success, verify


def load(task_id):
    with open(f"{DEFAULT_PRE_STATES}/{TASKS[task_id]['pre']}", encoding="utf-8") as source:
        return json.load(source)


def availability_answer(pre):
    return "\n".join(
        room_type + ":\n" + "\n".join(
            f"Room {room}: " + ", ".join(dates)
            for room, dates in data["availability"].items()
        )
        for room_type, data in pre["rooms"].items()
    )


class EnvironmentTests(unittest.TestCase):
    def test_all_ideal_episodes(self):
        for task_id in sorted(TASKS):
            with self.subTest(task_id=task_id):
                tool = task_id.rsplit(":", 1)[0]
                pre = load(task_id)
                env = Env()
                env.reset(task_id)
                self.assertEqual(env.state(), pre)
                if tool == "find_booking_info":
                    trace = [env.call(tool, TASKS[task_id]["known"])]
                    answer = "Room type: single. Status: checked-in."
                elif tool == "show_available_rooms":
                    trace = [env.call(tool, {})]
                    answer = availability_answer(pre)
                else:
                    performed, _ = _expected_states(task_id, pre)
                    trace = [env.call(tool, TASKS[task_id]["known"])] if performed else []
                    answer = None
                self.assertEqual(verify(task_id, pre, env.state(), trace, answer), "PASS")

    def test_every_tool_and_bad_arguments_never_crash(self):
        env = Env()
        env.reset("book_room:0")
        examples = {
            "show_available_rooms": {}, "show_room_change_options": {},
            "book_room": TASKS["book_room:0"]["known"],
            "find_booking_info": TASKS["find_booking_info:0"]["known"],
            "cancel_reservation": TASKS["cancel_reservation:0"]["known"],
            "modify_reservation": TASKS["modify_reservation:0"]["known"],
            "process_guest_checkin": TASKS["process_guest_checkin:0"]["known"],
            "process_guest_checkout": TASKS["process_guest_checkout:0"]["known"],
            "request_room_change": TASKS["request_room_change:0"]["known"],
            "place_room_service_order": TASKS["place_room_service_order:0"]["known"],
            "register_loyalty_member": {"guest_name": "New Guest"},
            "internal_get_room_checkin_details": {}, "internal_get_booking_details": {},
            "internal_get_loyalty_member_info": {"guest_name": "John Doe"},
            "internal_get_interaction_time": {}, "internal_get_room_service_order_details": {},
            "internal_get_room_assignment": {},
            "internal_compute_room_service_order_fee": {"order_type": "dining", "order_items": [{"name": "coffee", "quantity": 1}]},
            "internal_valid_room_type": {"room_type": "single"},
            "internal_is_loyalty_member": {"guest_name": "John Doe"},
            "internal_valid_room_change_reason": {"reason": "noise"},
            "internal_valid_room_service_order_type": {"order_type": "dining"},
            "internal_valid_room_service_item": {"order_type": "dining", "order_items": [{"name": "coffee", "quantity": 1}]},
            "internal_valid_room_id": {"room_id": "101"},
            "internal_valid_room_service_payment_method": {"payment_method": "credit_card"},
        }
        self.assertEqual(set(examples), set(SCHEMAS))
        for tool, args in examples.items():
            with self.subTest(tool=tool):
                result = env.call(tool, args)
                self.assertIn(result["ok"], (True, False))
                json.dumps(result)
                bad = env.call(tool, {"unexpected": True})
                self.assertFalse(bad["ok"])
        self.assertFalse(env.call("no_such_tool", {})["ok"])
        self.assertFalse(env.call("book_room", None)["ok"])

    def test_failed_attempt_then_correction(self):
        task_id = "book_room:0"
        pre = load(task_id)
        env = Env()
        env.reset(task_id)
        bad = env.call("book_room", {**TASKS[task_id]["known"], "amount": "240"})
        good = env.call("book_room", TASKS[task_id]["known"])
        self.assertFalse(bad["ok"])
        self.assertEqual(verify(task_id, pre, env.state(), [bad, good], None), "PASS")

    def test_wrong_successful_amount_fails(self):
        task_id = "book_room:0"
        pre = load(task_id)
        env = Env._from_state(task_id, pre)
        good = env.call("book_room", TASKS[task_id]["known"])
        wrong = copy.deepcopy(good)
        wrong["args"] = {**TASKS[task_id]["known"], "amount": 160}
        self.assertEqual(verify(task_id, pre, env.state(), [wrong], None), "FAIL")

    def test_declines_reject_success_or_mutation(self):
        for task_id in sorted(TASKS):
            tool = task_id.rsplit(":", 1)[0]
            if tool not in {"book_room", "modify_reservation", "request_room_change", "place_room_service_order"}:
                continue
            pre = load(task_id)
            performed, _ = _expected_states(task_id, pre)
            if performed:
                continue
            with self.subTest(task_id=task_id):
                fake = {"tool": tool, "args": TASKS[task_id]["known"], "ok": True, "result": True, "error": None}
                self.assertEqual(verify(task_id, pre, pre, [fake], None), "FAIL")
                post = copy.deepcopy(pre)
                post["interaction_time"] = "2000-01-01T00:00:00"
                self.assertEqual(verify(task_id, pre, post, [], None), "FAIL")

    def test_fresh_ids_and_alternate_rooms(self):
        for task_id in ("book_room:0", "place_room_service_order:1", "register_loyalty_member:0"):
            pre = load(task_id)
            tool = task_id.rsplit(":", 1)[0]
            env = Env._from_state(task_id, pre)
            trace = [env.call(tool, TASKS[task_id]["known"])]
            post = env.state()
            section = {"book_room": "bookings", "place_room_service_order": "room_service_orders", "register_loyalty_member": "loyalty_members"}[tool]
            old_id = next(key for key in post[section] if key not in pre[section])
            post[section]["FRESH-ID"] = post[section].pop(old_id)
            if tool == "book_room":
                post["room_assignment"]["FRESH-ID"] = post["room_assignment"].pop(old_id)
            self.assertEqual(verify(task_id, pre, post, trace, None), "PASS")
        task_id = "book_room:0"
        pre = load(task_id)
        for room in ("101", "102"):
            env = Env._from_state(task_id, pre, room)
            trace = [env.call("book_room", TASKS[task_id]["known"])]
            self.assertEqual(verify(task_id, pre, env.state(), trace, None), "PASS")

    def test_lookup_replies(self):
        task_id = "find_booking_info:0"
        pre = load(task_id)
        self.assertEqual(verify(task_id, pre, pre, [], "single; checked in"), "PASS")
        for answer in (None, "double; checked-in", "single; confirmed", "single; not checked-in", "No booking found"):
            self.assertEqual(verify(task_id, pre, pre, [], answer), "FAIL")
        task_id = "show_available_rooms:0"
        answer = availability_answer(pre)
        self.assertEqual(verify(task_id, pre, pre, [], answer), "PASS")
        self.assertEqual(verify(task_id, pre, pre, [], answer.replace("2024-12-04, ", "", 1)), "FAIL")
        self.assertEqual(verify(task_id, pre, pre, [], answer + "\nRoom 999: 2024-12-02"), "FAIL")
        self.assertEqual(verify(task_id, pre, pre, [], json.dumps(pre["rooms"])), "PASS")
        self.assertEqual(verify(task_id, pre, pre, [], answer + "\nSuite price: 160"), "PASS")

    def test_verifier_never_raises(self):
        for args in ((None, None, None, None, None), ("bad", {}, {}, [], None)):
            self.assertEqual(verify(*args), "FAIL")


if __name__ == "__main__":
    unittest.main()
