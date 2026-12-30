import copy
import json
import unittest

from env import Env, SCHEMAS, constraint_results
from task_data import TASKS
from verifier import verify


def evidence(task_id, environment, action, args, constraints):
    results = constraint_results(action, constraints, args, environment.state())
    calls = []
    original_state = copy.deepcopy(environment._state)

    def call(tool, arguments=None):
        calls.append(environment.call(tool, arguments or {}))

    if action in {"book_room", "modify_reservation", "request_room_change"}:
        call("show_available_rooms")
    if action in {"cancel_reservation", "process_guest_checkin"}:
        call("find_booking_info", {key: args[key] for key in ("guest_name", "check_in_date", "check_out_date")})
    if action == "modify_reservation":
        call("find_booking_info", {
            "guest_name": args["guest_name"],
            "check_in_date": args["old_check_in_date"],
            "check_out_date": args["old_check_out_date"],
        })
    if action == "request_room_change" or "no_overlap" in results:
        call("internal_get_booking_details")
    if action in {"process_guest_checkout", "request_room_change", "place_room_service_order"}:
        call("internal_get_room_checkin_details")
    if any(key in results for key in ("booking_window", "modification_cutoff", "cancellation_cutoff", "checkin_time", "checkout_time", "service_time")):
        call("internal_get_interaction_time")
    if action == "request_room_change" and "reason" in results:
        call("internal_valid_room_change_reason", {"reason": args["reason"]})
    if action == "place_room_service_order":
        call("internal_valid_room_service_payment_method", {"payment_method": args["payment_method"]})
        call("internal_valid_room_id", {"room_id": args["room_id"]})
        call("internal_compute_room_service_order_fee", {key: args[key] for key in ("order_type", "order_items")})
        if args["payment_method"] == "loyalty_points":
            call("internal_get_loyalty_member_info", {"guest_name": args["guest_name"]})
        if "order_limit" in results:
            call("internal_get_room_service_order_details")
    if action == "register_loyalty_member":
        call("internal_is_loyalty_member", {"guest_name": args["guest_name"]})
    if "stay_or_loyalty" in results:
        call("internal_get_loyalty_member_info", {"guest_name": args["guest_name"]})
    environment._state = original_state
    return calls


def final_answer(action, environment, result=None):
    if action == "show_available_rooms":
        return json.dumps(result["result"])
    if action == "find_booking_info":
        return json.dumps(result["result"])
    if action == "process_guest_checkin":
        return f"Check-in successful; assigned room {result['result']}."
    if action == "process_guest_checkout":
        return "Checkout successful; eligible loyalty rewards were applied."
    return "Completed successfully."


class EnvironmentTests(unittest.TestCase):
    def test_all_tasks_and_verifier(self):
        for task_id, (action, args, constraints) in TASKS.items():
            with self.subTest(task_id):
                environment = Env()
                environment.reset(task_id)
                pre = environment.state()
                trace = evidence(task_id, environment, action, args, constraints)
                allowed = environment.can_perform(action, copy.deepcopy(args))
                if allowed:
                    trace.append(environment.call(action, copy.deepcopy(args)))
                    self.assertTrue(trace[-1]["ok"])
                    self.assertIsNot(trace[-1]["result"], False)
                    if action == "register_loyalty_member":
                        member_call = environment.call("internal_get_loyalty_member_info", {"guest_name": args["guest_name"]})
                        trace.append(member_call)
                        answer = f"Registered {member_call['result']['loyalty_id']} with {member_call['result']['tier']} tier."
                    else:
                        answer = final_answer(action, environment, trace[-1])
                else:
                    answer = "Sorry, I cannot complete this request."
                    rejected = environment.call(action, copy.deepcopy(args))
                    self.assertTrue(rejected["ok"])
                    self.assertIs(rejected["result"], False)
                    self.assertEqual(environment.state(), pre)
                self.assertEqual(verify(task_id, pre, environment.state(), trace, answer), "PASS")

    def test_verifier_rejects_bad_outcomes(self):
        task_id = "book_room:0"
        environment = Env()
        environment.reset(task_id)
        pre = environment.state()
        self.assertEqual(verify(task_id, pre, pre, [], "Done"), "FAIL")
        trace = [environment.call("show_available_rooms", {})]
        target = environment.call("book_room", copy.deepcopy(TASKS[task_id][1]))
        trace.append(target)
        self.assertEqual(verify(task_id, pre, pre, trace, "Done"), "FAIL")
        self.assertEqual(verify(task_id, pre, environment.state(), trace, "Done"), "PASS")
        target["result"] = False
        self.assertEqual(verify(task_id, pre, environment.state(), trace, "Done"), "FAIL")

    def test_declined_action_must_not_be_called(self):
        task_id = "book_room:2"
        environment = Env()
        environment.reset(task_id)
        pre = environment.state()
        self.assertEqual(verify(task_id, pre, pre, [], "The amount is insufficient."), "FAIL")
        checks = [environment.call("show_available_rooms", {})]
        self.assertEqual(verify(task_id, pre, pre, checks, "The amount is insufficient."), "PASS")
        trace = [environment.call("book_room", copy.deepcopy(TASKS[task_id][1]))]
        self.assertEqual(verify(task_id, pre, pre, trace, "The amount is insufficient."), "FAIL")

    def test_points_payment_requires_balance_evidence(self):
        task_id = "place_room_service_order:0"
        action, args, _ = TASKS[task_id]
        environment = Env()
        environment.reset(task_id)
        pre = environment.state()
        trace = [
            environment.call("internal_get_room_checkin_details", {}),
            environment.call("internal_compute_room_service_order_fee", {
                "order_type": args["order_type"], "order_items": args["order_items"]
            }),
            environment.call("internal_is_loyalty_member", {"guest_name": args["guest_name"]}),
            environment.call(action, copy.deepcopy(args)),
        ]
        self.assertEqual(verify(task_id, pre, environment.state(), trace, "Done"), "FAIL")

    def test_internal_validation_tools(self):
        environment = Env()
        environment.reset("show_available_rooms:0")
        checks = [
            ("internal_valid_room_type", {"room_type": "single"}, True),
            ("internal_valid_room_type", {"room_type": "penthouse"}, False),
            ("internal_is_loyalty_member", {"guest_name": "John Doe"}, True),
            ("internal_valid_room_change_reason", {"reason": "noise"}, True),
            ("internal_valid_room_service_order_type", {"order_type": "dining"}, True),
            ("internal_valid_room_service_item", {"order_type": "dining", "order_items": [{"name": "coffee", "quantity": 2}]}, True),
            ("internal_valid_room_service_item", {"order_type": "spa", "order_items": [{"name": "coffee", "quantity": 2}]}, False),
            ("internal_valid_room_id", {"room_id": "101"}, True),
            ("internal_valid_room_service_payment_method", {"payment_method": "credit_card"}, True),
            ("internal_compute_room_service_order_fee", {"order_type": "dining", "order_items": [{"name": "coffee", "quantity": 2}]}, 8),
        ]
        for tool, args, expected in checks:
            with self.subTest(tool=tool, args=args):
                response = environment.call(tool, args)
                self.assertTrue(response["ok"])
                self.assertEqual(response["result"], expected)

    def test_every_tool_and_bad_calls(self):
        environment = Env()
        environment.reset("book_room:0")
        for tool in SCHEMAS:
            with self.subTest(tool):
                response = environment.call(tool, {})
                if SCHEMAS[tool]["required"]:
                    self.assertFalse(response["ok"])
                else:
                    self.assertTrue(response["ok"])
        self.assertFalse(environment.call("missing", {})["ok"])
        self.assertFalse(environment.call("book_room", None)["ok"])
        self.assertFalse(environment.call("book_room", {"x": 1})["ok"])

    def test_state_is_copied_and_reset(self):
        environment = Env()
        environment.reset("show_available_rooms:0")
        state = environment.state()
        state["rooms"].clear()
        self.assertTrue(environment.state()["rooms"])
        first = environment.call("show_available_rooms", {})
        first["result"]["rooms"] = None
        self.assertNotIn("rooms", environment.call("show_available_rooms", {})["result"])
        environment.reset("not-a-task")
        self.assertEqual(environment.state(), {})
        self.assertFalse(environment.call("show_available_rooms", {})["ok"])

    def test_json_serializable(self):
        environment = Env()
        environment.reset("place_room_service_order:0")
        result = environment.call("place_room_service_order", copy.deepcopy(TASKS["place_room_service_order:0"][1]))
        self.assertTrue(result["result"])
        json.dumps(environment.state())


if __name__ == "__main__":
    unittest.main()
