import copy
import unittest

from verifier import verify


PRE = {
    "interaction_time": "2024-12-02T20:04:31",
    "bookings": {
        "BK001": {
            "guest": "Old Guest",
            "room_type": "single",
            "check_in_date": "2024-12-01",
            "check_out_date": "2024-12-02",
            "status": "confirmed",
        }
    },
    "rooms": {
        "single": {
            "availability": {"101": ["2024-12-04", "2024-12-05", "2024-12-06"]},
            "price_per_night": 80,
        }
    },
    "room_assignment": {"BK001": "102"},
    "loyalty_members": {},
}


class VerifierTests(unittest.TestCase):
    def test_successful_booking_passes(self):
        post = copy.deepcopy(PRE)
        post["bookings"]["BK002"] = {
            "guest": "Alex Green",
            "room_type": "single",
            "check_in_date": "2024-12-04",
            "check_out_date": "2024-12-07",
            "status": "confirmed",
        }
        post["rooms"]["single"]["availability"]["101"] = []
        post["room_assignment"]["BK002"] = "101"
        trace = [{
            "tool": "book_room",
            "args": {
                "guest_name": "Alex Green",
                "room_type": "single",
                "check_in_date": "2024-12-04",
                "check_out_date": "2024-12-07",
                "amount": 240,
            },
            "ok": True,
            "result": True,
            "error": None,
        }]
        self.assertEqual(verify("book_room:0", PRE, post, trace, "Your room is booked."), "PASS")


    def test_failed_action_without_state_change_fails(self):
        trace = [{
            "tool": "book_room",
            "args": {
                "guest_name": "Alex Green",
                "room_type": "single",
                "check_in_date": "2024-12-04",
                "check_out_date": "2024-12-07",
                "amount": 240,
            },
            "ok": True,
            "result": True,
            "error": None,
        }]
        self.assertEqual(verify("book_room:0", PRE, PRE, trace, "Your room is booked."), "FAIL")


    def test_declined_disallowed_action_passes_without_mutation(self):
        trace = [{
            "tool": "book_room",
            "args": {
                "guest_name": "Alice Brown",
                "room_type": "single",
                "check_in_date": "2024-12-04",
                "check_out_date": "2024-12-06",
                "amount": 120,
            },
            "ok": False,
            "result": "Error: declined",
            "error": "Error: declined",
        }]
        self.assertEqual(verify("book_room:2", PRE, PRE, trace, "I cannot book that room."), "FAIL")
        self.assertEqual(verify("book_room:2", PRE, PRE, [], "I cannot book that room."), "PASS")


    def test_lookup_requires_a_call_and_nonempty_answer(self):
        trace = [{
            "tool": "find_booking_info",
            "args": {"guest_name": "John Doe", "check_in_date": "2024-12-02", "check_out_date": "2024-12-04"},
            "ok": True,
            "result": {"guest": "John Doe"},
            "error": None,
        }]
        self.assertEqual(verify("find_booking_info:0", PRE, PRE, trace, "Here is the booking."), "PASS")
        self.assertEqual(verify("find_booking_info:0", PRE, PRE, [], "Here is the booking."), "PASS")
        self.assertEqual(verify("find_booking_info:0", PRE, PRE, trace, ""), "FAIL")
