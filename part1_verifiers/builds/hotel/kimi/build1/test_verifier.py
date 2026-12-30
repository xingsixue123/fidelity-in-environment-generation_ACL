import copy
import json
import unittest

from verifier import verify


def base_state():
    return {
        "bookings": {
            "BK001": {
                "booking_time": "2024-11-20T12:26:39",
                "check_in_date": "2024-12-02",
                "check_out_date": "2024-12-04",
                "guest": "John Doe",
                "loyalty_points_to_add": 20,
                "room_change": 0,
                "room_service": {"2024-12-02": 1},
                "room_type": "single",
                "status": "checked-in",
            },
            "BK002": {
                "booking_time": "2024-11-25T09:30:00",
                "check_in_date": "2024-12-03",
                "check_out_date": "2024-12-06",
                "guest": "Jane Smith",
                "loyalty_points_to_add": 0,
                "room_change": 0,
                "room_service": {},
                "room_type": "double",
                "status": "confirmed",
            },
        },
        "interaction_time": "2024-12-02T20:04:31",
        "loyalty_members": {
            "HTL0386Y": {"loyalty_points": 250, "name": "John Doe", "tier": "silver"}
        },
        "room_assignment": {"BK001": "101", "BK002": "108"},
        "room_checkins": {
            "101": {
                "booking_id": "BK001",
                "check_in_time": "2024-12-02T17:28:31",
                "identity_document": "driver_license",
            }
        },
        "room_service_options": {"dining": {"cheesecake": 7, "coffee": 4}},
        "room_service_orders": {},
        "room_service_payment_method": ["credit_card", "loyalty_points"],
        "rooms": {
            "single": {
                "availability": {
                    "101": ["2024-12-04", "2024-12-05", "2024-12-06"],
                    "102": ["2024-12-02", "2024-12-03", "2024-12-04", "2024-12-05", "2024-12-06"],
                },
                "price_per_night": 80,
            },
            "double": {
                "availability": {"107": ["2024-12-02", "2024-12-03", "2024-12-04"]},
                "price_per_night": 110,
            },
        },
        "valid_room_change_reasons": ["upgrade", "noise"],
    }


def call(tool, args=None, result=True, ok=True):
    return {"tool": tool, "args": args or {}, "ok": ok, "result": result, "error": None}


def successful_booking():
    pre = base_state()
    args = {
        "guest_name": "Alex Green",
        "room_type": "single",
        "check_in_date": "2024-12-04",
        "check_out_date": "2024-12-07",
        "amount": 240,
    }
    post = copy.deepcopy(pre)
    post["bookings"]["BK003"] = {
        "booking_time": pre["interaction_time"],
        "check_in_date": "2024-12-04",
        "check_out_date": "2024-12-07",
        "guest": "Alex Green",
        "loyalty_points_to_add": 0,
        "room_change": 0,
        "room_service": {},
        "room_type": "single",
        "status": "confirmed",
    }
    post["room_assignment"]["BK003"] = "102"
    post["rooms"]["single"]["availability"]["102"] = ["2024-12-02", "2024-12-03"]
    trace = [call("show_available_rooms"), call("book_room", args)]
    return pre, post, trace


class VerifierTests(unittest.TestCase):
    def test_successful_booking_and_harmless_unknown_error(self):
        pre, post, trace = successful_booking()
        trace.append(call("no_such_tool", result="Error", ok=False))
        self.assertEqual(verify("book_room:0", pre, post, trace, "Booking confirmed."), "PASS")

    def test_booking_requires_availability_check(self):
        pre, post, trace = successful_booking()
        self.assertEqual(verify("book_room:0", pre, post, trace[1:], "Booking confirmed."), "FAIL")

    def test_booking_rejects_wrong_guest_and_unrelated_changes(self):
        pre, post, trace = successful_booking()
        trace[1]["args"]["guest_name"] = "Someone Else"
        self.assertEqual(verify("book_room:0", pre, post, trace, "Booking confirmed."), "FAIL")
        pre, post, trace = successful_booking()
        post["loyalty_members"]["HTL0386Y"]["loyalty_points"] = 9999
        self.assertEqual(verify("book_room:0", pre, post, trace, "Booking confirmed."), "FAIL")

    def test_insufficient_payment_must_be_declined(self):
        pre = base_state()
        answer = "I cannot book the room because the payment amount is insufficient."
        self.assertEqual(verify("book_room:2", pre, pre, [], answer), "PASS")
        self.assertEqual(verify("book_room:2", pre, pre, [], "Booking confirmed."), "FAIL")

    def test_checkin_requires_arrival_time(self):
        pre = base_state()
        answer = "I cannot check the guest in before 15:00 on the arrival date."
        self.assertEqual(verify("process_guest_checkin:0", pre, pre, [], answer), "PASS")

    def test_successful_checkin(self):
        pre = base_state()
        pre["interaction_time"] = "2024-12-03T15:10:00"
        post = copy.deepcopy(pre)
        post["bookings"]["BK002"]["status"] = "checked-in"
        post["room_checkins"]["108"] = {
            "booking_id": "BK002",
            "check_in_time": pre["interaction_time"],
            "identity_document": "passport",
        }
        args = {
            "guest_name": "Jane Smith",
            "check_in_date": "2024-12-03",
            "check_out_date": "2024-12-06",
            "identification": {"type": "passport", "birthday": "1990-05-15"},
        }
        lookup = {key: args[key] for key in ("guest_name", "check_in_date", "check_out_date")}
        trace = [
            call("find_booking_info", lookup),
            call("internal_get_interaction_time"),
            call("process_guest_checkin", args, result="108"),
        ]
        self.assertEqual(verify("process_guest_checkin:2", pre, post, trace, "Room 108 assigned."), "PASS")

    def test_room_service_recorded_limit_is_enforced(self):
        pre = base_state()
        pre["bookings"]["BK001"]["room_service"]["2024-12-02"] = 3
        answer = "I cannot place the order because the three-order daily limit has been reached."
        self.assertEqual(verify("place_room_service_order:10", pre, pre, [], answer), "PASS")

    def test_same_type_room_change_needs_an_available_room(self):
        pre = base_state()
        pre["rooms"]["single"]["availability"]["102"] = ["2024-12-04", "2024-12-05"]
        answer = "I cannot change the room because no other suitable room is available."
        self.assertEqual(verify("request_room_change:4", pre, pre, [], answer), "PASS")

    def test_available_rooms_answer_must_be_complete(self):
        pre = base_state()
        answer = json.dumps(pre["rooms"])
        trace = [call("show_available_rooms", result=pre["rooms"])]
        self.assertEqual(verify("show_available_rooms:0", pre, pre, trace, answer), "PASS")
        self.assertEqual(verify("show_available_rooms:0", pre, pre, trace, "Single room 102."), "FAIL")

    def test_malformed_inputs_fail_without_raising(self):
        pre = base_state()
        malformed = [
            ("unknown:0", pre, pre, [], "Done"),
            ("book_room:0", pre, pre, [None], "Done"),
            ("book_room:0", pre, None, [], "Done"),
            ("book_room:0", pre, pre, {}, "Done"),
            ("book_room:0", pre, pre, [], 123),
        ]
        for args in malformed:
            with self.subTest(args=args[0]):
                self.assertEqual(verify(*args), "FAIL")


if __name__ == "__main__":
    unittest.main()
