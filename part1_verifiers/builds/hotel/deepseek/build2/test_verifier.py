"""A few hand-made episode checks for verifier.verify (not used for grading)."""

import copy
import verifier


def base_state():
    return {
        "bookings": {},
        "interaction_time": "2024-12-02T20:04:31",
        "loyalty_members": {},
        "room_assignment": {},
        "room_checkins": {},
        "room_service_options": {
            "dining": {"cheesecake": 7, "coffee": 4},
        },
        "room_service_orders": {},
        "room_service_payment_method": ["credit_card", "loyalty_points"],
        "rooms": {
            "single": {"availability": {"101": ["2024-12-04", "2024-12-05", "2024-12-06"]},
                        "price_per_night": 80},
            "double": {"availability": {"107": ["2024-12-07", "2024-12-08"]},
                        "price_per_night": 110},
            "suite": {"availability": {"110": ["2024-12-02", "2024-12-03", "2024-12-04"]},
                       "price_per_night": 160},
        },
        "valid_room_change_reasons": ["upgrade", "noise"],
    }


def added_booking(state, **over):
    post = copy.deepcopy(state)
    b = {"booking_time": state["interaction_time"], "check_in_date": "2024-12-04",
         "check_out_date": "2024-12-07", "guest": "Alex Green", "loyalty_points_to_add": 0,
         "room_change": 0, "room_service": {}, "room_type": "single", "status": "confirmed"}
    b.update(over)
    post["bookings"]["NEW"] = b
    return post


def test_book_positive_and_negative():
    pre = base_state()
    ok_call = [{"tool": "book_room", "args": verifier._SPEC["book_room:0"]["args"],
                "ok": True, "result": True, "error": None}]
    assert verifier.verify("book_room:0", pre, added_booking(pre), ok_call, "Booked!") == "PASS"
    # No state change -> fail.
    assert verifier.verify("book_room:0", pre, pre, ok_call, "Booked!") == "FAIL"


def test_negative_book_unchanged():
    pre = base_state()
    pre["rooms"]["single"]["availability"] = {"101": ["2024-12-06"]}
    assert verifier.verify("book_room:1", pre, pre, [], "Sorry, no single rooms.") == "PASS"
    bad = added_booking(pre, guest="Michael Lee", check_in_date="2024-12-04",
                        check_out_date="2024-12-06")
    assert verifier.verify("book_room:1", pre, bad, [], "Done") == "FAIL"


def test_readonly_and_malformed():
    pre = base_state()
    tr = [{"tool": "show_available_rooms", "args": {}, "ok": True, "result": {"single": {}},
           "error": None}]
    assert verifier.verify("show_available_rooms:0", pre, pre, tr, "Here they are") == "PASS"
    assert verifier.verify("show_available_rooms:0", pre, pre, [], "Here they are") == "FAIL"
    assert verifier.verify("book_room:0", None, pre, [], "x") == "FAIL"
    assert verifier.verify("nope", pre, pre, [], "x") == "FAIL"
    assert verifier.verify("book_room:0", pre, pre, [], "") == "FAIL"


if __name__ == "__main__":
    test_book_positive_and_negative()
    test_negative_book_unchanged()
    test_readonly_and_malformed()
    print("ok")
