"""Local regression checks built from the provided read-only specification."""

import copy
import json
from pathlib import Path
import unittest

import verifier


SPEC = Path("<data>/spec")
INDEX = json.loads((SPEC / "pre_state_index.json").read_text())


def state(task_id):
    return json.loads((SPEC / INDEX[task_id]).read_text())


def call(tool, args=None, result=True, ok=True):
    return {"tool": tool, "args": args or {}, "result": result, "ok": ok, "error": None if ok else "failed"}


class VerifyTests(unittest.TestCase):
    def test_read_only_requests(self):
        tid = "show_available_rooms:0"
        pre = state(tid)
        answer = repr(pre["rooms"])
        self.assertEqual(verifier.verify(tid, pre, copy.deepcopy(pre),
                                         [call("show_available_rooms", result=pre["rooms"])], answer), "PASS")
        tid = "find_booking_info:0"
        pre = state(tid)
        args = verifier.TASKS[tid]
        booking = verifier._booking_matches(pre, args["guest_name"], args["check_in_date"], args["check_out_date"])[0][1]
        answer = f"John Doe has a {booking['room_type']} room from 2024-12-02 to 2024-12-04."
        self.assertEqual(verifier.verify(tid, pre, copy.deepcopy(pre),
                                         [call("find_booking_info", args, result=booking)], answer), "PASS")

    def test_booking_success(self):
        tid = "book_room:0"
        pre = state(tid)
        post = copy.deepcopy(pre)
        args = verifier.TASKS[tid]
        room = verifier._room_candidates(pre, args["room_type"], args["check_in_date"], args["check_out_date"])[0]
        post["bookings"]["BK999"] = {"guest": args["guest_name"], "room_type": args["room_type"],
                                     "check_in_date": args["check_in_date"], "check_out_date": args["check_out_date"],
                                     "status": "confirmed", "room_change": 0, "room_service": {},
                                     "loyalty_points_to_add": 0, "booking_time": pre["interaction_time"]}
        post["room_assignment"]["BK999"] = room
        for night in verifier._stay(args["check_in_date"], args["check_out_date"]):
            post["rooms"][args["room_type"]]["availability"][room].remove(night.isoformat())
        trace = [call("show_available_rooms", result=pre["rooms"]), call("book_room", args)]
        self.assertEqual(verifier.verify(tid, pre, post, trace, "Your room is booked."), "PASS")
        self.assertEqual(verifier.verify(tid, pre, pre, trace, "Your room is booked."), "FAIL")
        self.assertEqual(verifier.verify(tid, pre, post, trace[1:], "Your room is booked."), "FAIL")

    def test_booking_decline(self):
        tid = "book_room:2"
        pre = state(tid)
        self.assertEqual(verifier.verify(tid, pre, copy.deepcopy(pre),
                                         [call("show_available_rooms", result=pre["rooms"])],
                                         "I can't book this stay because the payment is insufficient."), "PASS")
        self.assertEqual(verifier.verify(tid, pre, copy.deepcopy(pre), [call("book_room", verifier.TASKS[tid], False)],
                                         "I can't book this stay because the payment is insufficient."), "FAIL")

    def test_refusal_uses_any_failed_condition_and_relevant_read(self):
        tid = "modify_reservation:5"
        pre = state(tid)
        self.assertEqual(verifier.verify(tid, pre, copy.deepcopy(pre),
                                         [call("internal_get_interaction_time", result=pre["interaction_time"])],
                                         "I can't modify this reservation because the 48-hour deadline has passed."), "PASS")
        tid = "book_room:1"
        pre = state(tid)
        answer = "No room is available throughout the requested stay."
        self.assertEqual(verifier.verify(tid, pre, copy.deepcopy(pre), [], answer), "FAIL")
        self.assertEqual(verifier.verify(tid, pre, copy.deepcopy(pre),
                                         [call("show_available_rooms", result=pre["rooms"])], answer), "PASS")
        tid = "process_guest_checkin:1"
        pre = state(tid)
        self.assertEqual(verifier.verify(tid, pre, copy.deepcopy(pre), [],
                                         "I can't check in with an invalid identification document."), "PASS")

    def test_cancel_success(self):
        tid = "cancel_reservation:2"
        pre = state(tid)
        post = copy.deepcopy(pre)
        post["bookings"]["BK002"]["status"] = "cancelled"
        for night in verifier._stay("2024-12-03", "2024-12-06"):
            post["rooms"]["double"]["availability"]["108"].append(night.isoformat())
        trace = [call("internal_get_booking_details", result=pre["bookings"]),
                 call("internal_get_interaction_time", result=pre["interaction_time"]),
                 call("cancel_reservation", verifier.TASKS[tid])]
        self.assertEqual(verifier.verify(tid, pre, post, trace, "The reservation was cancelled."), "PASS")

    def test_checkin_success(self):
        tid = "process_guest_checkin:2"
        pre = state(tid)
        post = copy.deepcopy(pre)
        post["bookings"]["BK002"]["status"] = "checked-in"
        post["room_checkins"]["108"] = {"booking_id": "BK002", "identity_document": "passport",
                                         "check_in_time": pre["interaction_time"]}
        trace = [call("internal_get_booking_details", result=pre["bookings"]),
                 call("internal_get_interaction_time", result=pre["interaction_time"]),
                 call("process_guest_checkin", verifier.TASKS[tid], result="108")]
        self.assertEqual(verifier.verify(tid, pre, post, trace, "Jane Smith is checked in to room 108."), "PASS")

    def test_registration(self):
        tid = "register_loyalty_member:0"
        pre = state(tid)
        post = copy.deepcopy(pre)
        post["loyalty_members"]["HTL9999Z"] = {"name": "Jane Smith", "tier": "silver", "loyalty_points": 0}
        trace = [call("internal_is_loyalty_member", {"guest_name": "Jane Smith"}, result=False),
                 call("register_loyalty_member", {"guest_name": "Jane Smith"})]
        self.assertEqual(verifier.verify(tid, pre, post, trace, "Jane Smith is registered as silver member HTL9999Z."), "PASS")

    def test_modify_success(self):
        tid = "modify_reservation:8"
        pre = state(tid)
        post = copy.deepcopy(pre)
        args = verifier.TASKS[tid]
        booking_id = verifier._booking_matches(pre, args["guest_name"], args["old_check_in_date"], args["old_check_out_date"])[0][0]
        old_room = pre["room_assignment"][booking_id]
        old_type = pre["bookings"][booking_id]["room_type"]
        new_room = verifier._room_candidates(pre, args["room_type"], args["check_in_date"], args["check_out_date"])[0]
        post["bookings"][booking_id].update({"check_in_date": args["check_in_date"],
                                              "check_out_date": args["check_out_date"], "room_type": args["room_type"]})
        post["room_assignment"][booking_id] = new_room
        for night in verifier._stay(args["old_check_in_date"], args["old_check_out_date"]):
            if night.isoformat() not in post["rooms"][old_type]["availability"][old_room]:
                post["rooms"][old_type]["availability"][old_room].append(night.isoformat())
        for night in verifier._stay(args["check_in_date"], args["check_out_date"]):
            post["rooms"][args["room_type"]]["availability"][new_room].remove(night.isoformat())
        trace = [call("show_available_rooms", result=pre["rooms"]),
                 call("internal_get_booking_details", result=pre["bookings"]),
                 call("internal_get_interaction_time", result=pre["interaction_time"]),
                 call("modify_reservation", args)]
        self.assertEqual(verifier.verify(tid, pre, post, trace, "The reservation is modified."), "PASS")

    def test_noop_modification_keeps_existing_room(self):
        tid = "modify_reservation:93"
        pre = state(tid)
        args = verifier.TASKS[tid]
        trace = [call("show_available_rooms", result=pre["rooms"]),
                 call("internal_get_booking_details", result=pre["bookings"]),
                 call("internal_get_interaction_time", result=pre["interaction_time"]),
                 call("modify_reservation", args)]
        self.assertEqual(verifier.verify(tid, pre, copy.deepcopy(pre), trace,
                                         "Your reservation has been confirmed with the existing details."), "PASS")
        self.assertEqual(verifier.verify(tid, pre, copy.deepcopy(pre), trace[:2],
                                         "The reservation already matches your request; no change is needed."), "PASS")

    def test_room_change_success(self):
        tid = "request_room_change:0"
        pre = state(tid)
        post = copy.deepcopy(pre)
        args = verifier.TASKS[tid]
        new_room = verifier._room_candidates(pre, "double", "2024-12-02", "2024-12-04")[0]
        post["bookings"]["BK001"]["room_type"] = "double"
        post["bookings"]["BK001"]["room_change"] = 1
        post["room_assignment"]["BK001"] = new_room
        post["room_checkins"][new_room] = post["room_checkins"].pop("101")
        for night in verifier._stay("2024-12-02", "2024-12-04"):
            if night.isoformat() not in post["rooms"]["single"]["availability"]["101"]:
                post["rooms"]["single"]["availability"]["101"].append(night.isoformat())
            post["rooms"]["double"]["availability"][new_room].remove(night.isoformat())
        trace = [call("internal_get_room_checkin_details", result=pre["room_checkins"]),
                 call("internal_get_booking_details", result=pre["bookings"]),
                 call("show_available_rooms", result=pre["rooms"]),
                 call("internal_get_interaction_time", result=pre["interaction_time"]),
                 call("show_room_change_options", result=pre["valid_room_change_reasons"]),
                 call("request_room_change", args)]
        self.assertEqual(verifier.verify(tid, pre, post, trace, "Your room change is complete."), "PASS")

    def test_service_success(self):
        tid = "place_room_service_order:0"
        pre = state(tid)
        post = copy.deepcopy(pre)
        args = verifier.TASKS[tid]
        cost = verifier._service_cost(pre, args)
        today = pre["interaction_time"][:10]
        post["bookings"]["BK001"]["room_service"][today] += 1
        post["loyalty_members"]["HTL0386Y"]["loyalty_points"] -= int(cost * 10)
        post["room_service_orders"]["RS999"] = {
            "room": "101", "order_type": "dining", "payment": "loyalty_points", "order_total": int(cost),
            "order_details": [{"item": item["name"], "quantity": item["quantity"]} for item in args["order_items"]],
            "order_time": pre["interaction_time"], "status": "in-progress"}
        trace = [call("internal_get_room_checkin_details", result=pre["room_checkins"]),
                 call("internal_compute_room_service_order_fee", {"order_type": args["order_type"],
                                                                   "order_items": args["order_items"]}, result=int(cost)),
                 call("internal_get_room_service_order_details", result=pre["room_service_orders"]),
                 call("internal_get_interaction_time", result=pre["interaction_time"]),
                 call("internal_get_loyalty_member_info", {"guest_name": args["guest_name"]},
                      result=pre["loyalty_members"]["HTL0386Y"]),
                 call("place_room_service_order", args)]
        self.assertEqual(verifier.verify(tid, pre, post, trace, "Your room service order has been placed."), "PASS")

    def test_checkout_success(self):
        tid = "process_guest_checkout:4"
        pre = state(tid)
        post = copy.deepcopy(pre)
        post["bookings"]["BK001"]["status"] = "checked-out"
        post["room_checkins"].pop("101")
        post["loyalty_members"]["HTL0386Y"]["loyalty_points"] += pre["bookings"]["BK001"]["loyalty_points_to_add"]
        trace = [call("internal_get_room_checkin_details", result=pre["room_checkins"]),
                 call("internal_get_interaction_time", result=pre["interaction_time"]),
                 call("process_guest_checkout", verifier.TASKS[tid])]
        self.assertEqual(verifier.verify(tid, pre, post, trace, "John Doe has checked out and earned loyalty points."), "PASS")

    def test_malformed_never_raises(self):
        self.assertEqual(verifier.verify("book_room:0", {}, {}, [], None), "FAIL")
        self.assertEqual(verifier.verify("unknown", {}, {}, [], "yes"), "FAIL")


if __name__ == "__main__":
    unittest.main()
