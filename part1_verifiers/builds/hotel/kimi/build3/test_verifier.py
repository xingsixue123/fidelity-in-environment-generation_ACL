import copy
import datetime as dt
import json
import unittest

import verifier


BASE = {
    "bookings": {
        "BK001": {
            "booking_time": "2024-11-20T12:26:39", "check_in_date": "2024-12-02",
            "check_out_date": "2024-12-04", "guest": "John Doe", "loyalty_points_to_add": 20,
            "room_change": 0, "room_service": {"2024-12-02": 1}, "room_type": "single",
            "status": "checked-in",
        },
        "BK002": {
            "booking_time": "2024-11-25T09:30:00", "check_in_date": "2024-12-03",
            "check_out_date": "2024-12-06", "guest": "Jane Smith", "loyalty_points_to_add": 0,
            "room_change": 0, "room_service": {}, "room_type": "double", "status": "confirmed",
        },
    },
    "interaction_time": "2024-12-02T20:04:31",
    "loyalty_members": {
        "HTL0386Y": {"loyalty_points": 250, "name": "John Doe", "tier": "silver"},
        "HTL1003C": {"loyalty_points": 1500, "name": "Sakana Inoue", "tier": "gold"},
    },
    "room_assignment": {"BK001": "101", "BK002": "108"},
    "room_checkins": {
        "101": {"booking_id": "BK001", "check_in_time": "2024-12-02T17:28:31",
                "identity_document": "driver_license"},
    },
    "room_service_options": {
        "dining": {"caesar_salad": 10, "cheesecake": 7, "club_sandwich": 12,
                   "coffee": 4, "coke": 4, "steak_frites": 24},
    },
    "room_service_orders": {
        "RS001": {
            "order_details": [{"item": "club_sandwich", "price": 12, "quantity": 1},
                              {"item": "coke", "price": 8, "quantity": 2}],
            "order_time": "2024-12-02T20:00:00", "order_total": 20, "order_type": "dining",
            "payment": "loyalty_points", "room": "101", "status": "in-progress",
        },
    },
    "room_service_payment_method": ["credit_card", "loyalty_points"],
    "rooms": {
        "double": {"availability": {"107": ["2024-12-02", "2024-12-03", "2024-12-04",
                                                     "2024-12-05", "2024-12-06"],
                                             "108": ["2024-12-02", "2024-12-06"]},
                   "price_per_night": 110},
        "single": {"availability": {"101": ["2024-12-04", "2024-12-05", "2024-12-06"],
                                             "102": ["2024-12-02", "2024-12-03", "2024-12-04",
                                                     "2024-12-05", "2024-12-06"]},
                   "price_per_night": 80},
        "suite": {"availability": {"110": ["2024-12-02", "2024-12-03", "2024-12-04",
                                                    "2024-12-05", "2024-12-06"]},
                  "price_per_night": 160},
    },
    "valid_room_change_reasons": ["upgrade", "maintenance", "noise", "accessibility",
                                   "temperature", "cleanliness", "safety", "other"],
}


def call(tool, args=None, result=True, ok=True):
    return {"tool": tool, "args": args or {}, "ok": ok, "result": result, "error": None}


def prechecks(args):
    name = args.get("guest_name", "")
    items = args.get("order_items", [])
    order_type = args.get("order_type", "dining")
    return [
        call("show_available_rooms"), call("internal_get_booking_details"),
        call("internal_get_room_checkin_details"),
        call("internal_get_loyalty_member_info", {"guest_name": name}),
        call("internal_get_interaction_time"), call("internal_get_room_service_order_details"),
        call("internal_compute_room_service_order_fee", {"order_type": order_type, "order_items": items}),
        call("show_room_change_options"),
        call("internal_valid_room_change_reason", {"reason": args.get("reason", "")}),
        call("internal_is_loyalty_member", {"guest_name": name}),
        call("find_booking_info", {"guest_name": name,
                                   "check_in_date": args.get("old_check_in_date", args.get("check_in_date", "")),
                                   "check_out_date": args.get("old_check_out_date", args.get("check_out_date", ""))}),
    ]


def dates(start, end):
    first, last = dt.date.fromisoformat(start), dt.date.fromisoformat(end)
    return [(first + dt.timedelta(days=offset)).isoformat() for offset in range((last - first).days)]


def update_availability(rooms, room_type, room_id, stay, add):
    available = set(rooms[room_type]["availability"][room_id])
    if add:
        available.update(stay)
    else:
        available.difference_update(stay)
    rooms[room_type]["availability"][room_id] = sorted(available)


def successful_episode(task_id):
    pre = copy.deepcopy(BASE)
    args, rule = verifier._TASKS[task_id]
    action = task_id.split(":")[0]
    allowed, failures, context = verifier._evaluate(action, args, rule, pre)
    assert allowed, failures
    post = copy.deepcopy(pre)
    answer = "The request was completed successfully."
    result = True
    if action == "book_room":
        room_id = "102"
        post["bookings"]["BK003"] = {
            "booking_time": pre["interaction_time"], "check_in_date": args["check_in_date"],
            "check_out_date": args["check_out_date"], "guest": args["guest_name"],
            "loyalty_points_to_add": 0, "room_change": 0, "room_service": {},
            "room_type": args["room_type"], "status": "confirmed",
        }
        post["room_assignment"]["BK003"] = room_id
        update_availability(post["rooms"], args["room_type"], room_id,
                            dates(args["check_in_date"], args["check_out_date"]), False)
    elif action == "cancel_reservation":
        post["bookings"]["BK002"]["status"] = "cancelled"
    elif action == "modify_reservation":
        old = pre["bookings"]["BK002"]
        update_availability(post["rooms"], "double", "108", dates("2024-12-03", "2024-12-06"), True)
        update_availability(post["rooms"], "suite", "110", dates("2024-12-03", "2024-12-05"), False)
        post["bookings"]["BK002"].update(check_in_date="2024-12-03", check_out_date="2024-12-05",
                                          room_type="suite")
        post["room_assignment"]["BK002"] = "110"
    elif action == "process_guest_checkin":
        post["bookings"]["BK002"]["status"] = "checked-in"
        post["room_checkins"]["108"] = {
            "booking_id": "BK002", "check_in_time": pre["interaction_time"], "identity_document": "passport",
        }
        result = "108"
        answer = "Check-in was successful; room 108 is assigned."
    elif action == "process_guest_checkout":
        post["bookings"]["BK001"]["status"] = "checked-out"
        post["bookings"]["BK001"]["loyalty_points_to_add"] = 0
        del post["room_checkins"]["101"]
        post["loyalty_members"]["HTL0386Y"]["loyalty_points"] = 270
        answer = "Checkout succeeded and 20 loyalty reward points were applied."
    elif action == "register_loyalty_member":
        post["loyalty_members"]["HTLNEW"] = {"loyalty_points": 0, "name": "Jane Smith", "tier": "silver"}
    elif action == "request_room_change":
        remaining = dates("2024-12-02", "2024-12-04")
        update_availability(post["rooms"], "single", "101", remaining, True)
        update_availability(post["rooms"], "double", "107", remaining, False)
        post["bookings"]["BK001"].update(room_type="double", room_change=1)
        post["room_assignment"]["BK001"] = "107"
        post["room_checkins"]["107"] = post["room_checkins"].pop("101")
    elif action == "place_room_service_order":
        post["bookings"]["BK001"]["room_service"]["2024-12-02"] = 2
        post["loyalty_members"]["HTL0386Y"]["loyalty_points"] = 110
        post["room_service_orders"]["RS002"] = {
            "order_details": [{"item": "caesar_salad", "price": 10, "quantity": 1},
                              {"item": "coffee", "price": 4, "quantity": 1}],
            "order_time": pre["interaction_time"], "order_total": 14, "order_type": "dining",
            "payment": "loyalty_points", "room": "101", "status": "in-progress",
        }
    trace = prechecks(args) + [call(action, args, result)]
    return pre, post, trace, answer


class VerifierTests(unittest.TestCase):
    def test_successful_mutations(self):
        for task_id in (
            "book_room:0", "cancel_reservation:0", "modify_reservation:0",
            "process_guest_checkin:0", "process_guest_checkout:0", "register_loyalty_member:0",
            "request_room_change:0", "place_room_service_order:0",
        ):
            with self.subTest(task_id=task_id):
                self.assertEqual(verifier.verify(task_id, *successful_episode(task_id)), "PASS")

    def test_missing_precheck_and_wrong_arguments_fail(self):
        pre, post, trace, answer = successful_episode("book_room:0")
        self.assertEqual(verifier.verify("book_room:0", pre, post, trace[-1:], answer), "FAIL")
        wrong = copy.deepcopy(trace)
        wrong[-1]["args"]["amount"] = 1
        self.assertEqual(verifier.verify("book_room:0", pre, post, wrong, answer), "FAIL")

    def test_denial_and_forbidden_attempt(self):
        pre = copy.deepcopy(BASE)
        args, _ = verifier._TASKS["book_room:2"]
        answer = "I cannot book because the payment amount is insufficient for the room cost."
        trace = [call("show_available_rooms")]
        self.assertEqual(verifier.verify("book_room:2", pre, pre, trace, answer), "PASS")
        trace.append(call("book_room", args, result=False))
        self.assertEqual(verifier.verify("book_room:2", pre, pre, trace, answer), "FAIL")

    def test_unrelated_side_effect_fails(self):
        pre, post, trace, answer = successful_episode("cancel_reservation:0")
        post["rooms"] = copy.deepcopy(pre["rooms"])
        post["rooms"]["suite"]["price_per_night"] = 1
        self.assertEqual(verifier.verify("cancel_reservation:0", pre, post, trace, answer), "FAIL")

    def test_read_requests(self):
        pre = copy.deepcopy(BASE)
        args, _ = verifier._TASKS["find_booking_info:0"]
        answer = "John Doe has a single booking, checked-in, from 2024-12-02 to 2024-12-04."
        trace = [call("find_booking_info", args, {"booking_id": "BK001"})]
        self.assertEqual(verifier.verify("find_booking_info:0", pre, pre, trace, answer), "PASS")
        answer = json.dumps(pre["rooms"])
        trace = [call("show_available_rooms", {}, pre["rooms"])]
        self.assertEqual(verifier.verify("show_available_rooms:0", pre, pre, trace, answer), "PASS")

    def test_malformed_input_fails_without_raising(self):
        for values in (
            ("unknown", {}, {}, [], None),
            ("book_room:0", None, None, None, None),
            ("book_room:0", BASE, BASE, [None], "done"),
            ("book_room:0", BASE, BASE, [{"tool": "book_room"}], "done"),
        ):
            with self.subTest(values=values[0:2]):
                self.assertEqual(verifier.verify(*values), "FAIL")


if __name__ == "__main__":
    unittest.main()
