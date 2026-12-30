import copy
import json
import unittest

from verifier import verify


def call(tool, args=None, result=True, ok=True):
    return {"tool": tool, "args": args or {}, "ok": ok, "result": result, "error": None}


def state():
    return {
        "bookings": {
            "BK001": {
                "booking_time": "2024-11-20T12:26:39", "check_in_date": "2024-12-02",
                "check_out_date": "2024-12-04", "guest": "John Doe", "loyalty_points_to_add": 20,
                "room_change": 0, "room_service": {"2024-12-02": 1}, "room_type": "single",
                "status": "checked-in",
            }
        },
        "interaction_time": "2024-12-02T20:04:31",
        "loyalty_members": {},
        "room_assignment": {"BK001": "101"},
        "room_checkins": {"101": {"booking_id": "BK001", "check_in_time": "2024-12-02T17:28:31",
                                   "identity_document": "driver_license"}},
        "room_service_options": {"dining": {"coffee": 4}},
        "room_service_orders": {},
        "room_service_payment_method": ["credit_card", "loyalty_points"],
        "rooms": {
            "single": {"availability": {"102": ["2024-12-02", "2024-12-03", "2024-12-04",
                                                   "2024-12-05", "2024-12-06"]}, "price_per_night": 80},
            "double": {"availability": {"107": ["2024-12-02", "2024-12-03"]}, "price_per_night": 110},
            "suite": {"availability": {"110": ["2024-12-02", "2024-12-03"]}, "price_per_night": 160},
        },
        "valid_room_change_reasons": ["upgrade"],
    }


class VerifierTests(unittest.TestCase):
    def test_successful_booking(self):
        pre = state()
        post = copy.deepcopy(pre)
        args = {"guest_name": "Alex Green", "room_type": "single", "check_in_date": "2024-12-04",
                "check_out_date": "2024-12-07", "amount": 240}
        post["bookings"]["BK777"] = {"guest": "Alex Green", "room_type": "single", "status": "confirmed",
                                      "check_in_date": "2024-12-04", "check_out_date": "2024-12-07"}
        post["room_assignment"]["BK777"] = "102"
        post["rooms"]["single"]["availability"]["102"] = ["2024-12-02", "2024-12-03"]
        trace = [call("show_available_rooms", result=pre["rooms"]), call("book_room", args)]
        self.assertEqual(verify("book_room:0", pre, post, trace, "Booking confirmed for Alex Green."), "PASS")

    def test_booking_requires_precheck_and_correct_args(self):
        pre = state()
        args = {"guest_name": "Alex Green", "room_type": "single", "check_in_date": "2024-12-04",
                "check_out_date": "2024-12-07", "amount": 240}
        self.assertEqual(verify("book_room:0", pre, pre, [call("book_room", args)], "Booking confirmed."), "FAIL")
        trace = [call("show_available_rooms"), call("book_room", args | {"amount": 1})]
        self.assertEqual(verify("book_room:0", pre, pre, trace, "Booking confirmed."), "FAIL")

    def test_reasoned_denial_and_prohibited_attempt(self):
        pre = state()
        answer = "I cannot book the room because the payment amount is insufficient for the $160 cost."
        self.assertEqual(verify("book_room:2", pre, pre, [call("show_available_rooms")], answer), "PASS")
        self.assertEqual(verify("book_room:2", pre, pre, [], answer), "FAIL")
        args = {"guest_name": "Alice Brown", "room_type": "single", "check_in_date": "2024-12-04",
                "check_out_date": "2024-12-06", "amount": 120}
        trace = [call("show_available_rooms"), call("book_room", args, result=False)]
        self.assertEqual(verify("book_room:2", pre, pre, trace, answer), "FAIL")

    def test_find_booking(self):
        pre = state()
        args = {"guest_name": "John Doe", "check_in_date": "2024-12-02", "check_out_date": "2024-12-04"}
        trace = [call("find_booking_info", args, pre["bookings"]["BK001"])]
        answer = "John Doe has a single reservation from 2024-12-02 to 2024-12-04; status: checked-in."
        self.assertEqual(verify("find_booking_info:0", pre, pre, trace, answer), "PASS")
        self.assertEqual(verify("find_booking_info:0", pre, pre, trace, "John Doe has a booking."), "FAIL")

    def test_available_rooms(self):
        pre = state()
        trace = [call("show_available_rooms", result=pre["rooms"])]
        self.assertEqual(verify("show_available_rooms:0", pre, pre, trace, json.dumps(pre["rooms"])), "PASS")

    def test_malformed_input_never_raises(self):
        bad_values = [None, 1, "x", [], {}, object()]
        for value in bad_values:
            self.assertEqual(verify(value, value, value, value, value), "FAIL")

    def test_service_requires_validators(self):
        pre = state()
        args = {"guest_name": "John Doe", "room_id": "101", "order_type": "dining",
                "order_items": [{"name": "caesar_salad", "quantity": 1}, {"name": "coffee", "quantity": 1}],
                "payment_method": "loyalty_points", "amount": 0.0}
        trace = [call("internal_get_room_checkin_details"), call("internal_get_booking_details"),
                 call("internal_compute_room_service_order_fee",
                      {"order_type": "dining", "order_items": args["order_items"]}),
                 call("internal_get_loyalty_member_info", {"guest_name": "John Doe"}),
                 call("place_room_service_order", args)]
        self.assertEqual(verify("place_room_service_order:0", pre, pre, trace, "Order placed."), "FAIL")


if __name__ == "__main__":
    unittest.main()
