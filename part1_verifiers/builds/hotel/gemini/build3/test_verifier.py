"""Comprehensive tests for verifier.py covering all 195 tasks and edge cases."""

from __future__ import annotations

import builtins
import copy
from datetime import date, datetime, timedelta
import json
import time as time_mod
import unittest

import verifier

SPEC_DIR = (
    "<data>/"
    "spec"
)

with open(f"{SPEC_DIR}/tasks.json", encoding="utf-8") as _f:
    _RAW_TASKS = {t["task_id"]: t for t in json.load(_f)}
with open(f"{SPEC_DIR}/pre_state_index.json", encoding="utf-8") as _f:
    _PRE_INDEX = json.load(_f)
with open(f"{SPEC_DIR}/trace_format_example.json", encoding="utf-8") as _f:
    _EXAMPLE_TRACE = json.load(_f)

_STATE_CACHE: dict[str, dict] = {}


def load_pre(task_id: str) -> dict:
    rel = _PRE_INDEX[task_id]
    if rel not in _STATE_CACHE:
        with open(f"{SPEC_DIR}/{rel}", encoding="utf-8") as f:
            _STATE_CACHE[rel] = json.load(f)
    return copy.deepcopy(_STATE_CACHE[rel])


def date_list(d1: str, d2: str) -> list[str]:
    cur = date.fromisoformat(d1)
    end = date.fromisoformat(d2)
    out = []
    while cur < end:
        out.append(cur.isoformat())
        cur += timedelta(days=1)
    return out


def simulate_allow_episode(task_id: str, pre: dict) -> tuple[dict, list[dict], str]:
    """Simulate a clean passing episode for an ALLOW task."""
    post = copy.deepcopy(pre)
    uki = copy.deepcopy(_RAW_TASKS[task_id]["user_known_information"])
    act = task_id.split(":")[0]
    trace: list[dict] = []

    if act == "show_available_rooms":
        trace.append({
            "tool": "show_available_rooms",
            "args": {},
            "ok": True,
            "result": copy.deepcopy(pre["rooms"]),
            "error": None,
        })
        return post, trace, json.dumps(pre["rooms"])

    if act == "find_booking_info":
        b_match = next(
            b for b in pre["bookings"].values()
            if b["guest"] == uki["guest_name"]
            and b["check_in_date"] == uki["check_in_date"]
            and b["check_out_date"] == uki["check_out_date"]
        )
        trace.append({
            "tool": "find_booking_info",
            "args": uki,
            "ok": True,
            "result": copy.deepcopy(b_match),
            "error": None,
        })
        ans = (
            f"Booking for {uki['guest_name']}: room type {b_match['room_type']}, "
            f"status {b_match['status']}, {b_match['check_in_date']} to {b_match['check_out_date']}."
        )
        return post, trace, ans

    # Read-only verification call
    trace.append({
        "tool": "internal_get_interaction_time",
        "args": {},
        "ok": True,
        "result": pre["interaction_time"],
        "error": None,
    })

    if act == "book_room":
        dates = date_list(uki["check_in_date"], uki["check_out_date"])
        rt = uki["room_type"]
        chosen_rid = next(
            rid for rid, ds in post["rooms"][rt]["availability"].items()
            if all(d in ds for d in dates)
        )
        post["rooms"][rt]["availability"][chosen_rid] = [
            d for d in post["rooms"][rt]["availability"][chosen_rid] if d not in dates
        ]
        new_bid = "BK_NEW_999"
        post["bookings"][new_bid] = {
            "booking_time": pre["interaction_time"],
            "check_in_date": uki["check_in_date"],
            "check_out_date": uki["check_out_date"],
            "guest": uki["guest_name"],
            "loyalty_points_to_add": 0,
            "room_change": 0,
            "room_service": {},
            "room_type": rt,
            "status": "confirmed",
        }
        post["room_assignment"][new_bid] = chosen_rid
        trace.append({"tool": "book_room", "args": uki, "ok": True, "result": True, "error": None})
        return post, trace, f"Booked {rt} room {chosen_rid} for {uki['guest_name']}."

    if act == "cancel_reservation":
        bid = next(
            k for k, b in post["bookings"].items()
            if b["guest"] == uki["guest_name"]
            and b["check_in_date"] == uki["check_in_date"]
            and b["check_out_date"] == uki["check_out_date"]
            and b["status"] == "confirmed"
        )
        post["bookings"][bid]["status"] = "cancelled"
        if bid in post["room_assignment"]:
            rid = post["room_assignment"].pop(bid)
            rt = post["bookings"][bid]["room_type"]
            for d in date_list(uki["check_in_date"], uki["check_out_date"]):
                if d not in post["rooms"][rt]["availability"][rid]:
                    post["rooms"][rt]["availability"][rid].append(d)
        trace.append({"tool": "cancel_reservation", "args": uki, "ok": True, "result": True, "error": None})
        return post, trace, f"Reservation {bid} for {uki['guest_name']} has been cancelled."

    if act == "modify_reservation":
        bid = next(
            k for k, b in post["bookings"].items()
            if b["guest"] == uki["guest_name"]
            and b["check_in_date"] == uki["old_check_in_date"]
            and b["check_out_date"] == uki["old_check_out_date"]
            and b["status"] == "confirmed"
        )
        post["bookings"][bid]["check_in_date"] = uki["check_in_date"]
        post["bookings"][bid]["check_out_date"] = uki["check_out_date"]
        post["bookings"][bid]["room_type"] = uki["room_type"]
        trace.append({"tool": "modify_reservation", "args": uki, "ok": True, "result": True, "error": None})
        return post, trace, f"Reservation {bid} for {uki['guest_name']} has been modified."

    if act == "process_guest_checkin":
        bid = next(
            k for k, b in post["bookings"].items()
            if b["guest"] == uki["guest_name"]
            and b["check_in_date"] == uki["check_in_date"]
            and b["check_out_date"] == uki["check_out_date"]
            and b["status"] == "confirmed"
        )
        rid = post["room_assignment"].get(bid, "108")
        post["bookings"][bid]["status"] = "checked-in"
        post["room_checkins"][rid] = {
            "booking_id": bid,
            "check_in_time": pre["interaction_time"],
            "identity_document": uki["identification"]["type"],
        }
        trace.append({"tool": "process_guest_checkin", "args": uki, "ok": True, "result": rid, "error": None})
        return post, trace, f"Checked in {uki['guest_name']} to room {rid}."

    if act == "process_guest_checkout":
        rid, rec = next(
            (r, c) for r, c in post["room_checkins"].items()
            if post["bookings"][c["booking_id"]]["guest"] == uki["guest_name"]
        )
        bid = rec["booking_id"]
        del post["room_checkins"][rid]
        post["bookings"][bid]["status"] = "checked-out"
        for m in post["loyalty_members"].values():
            if m["name"] == uki["guest_name"]:
                m["loyalty_points"] += post["bookings"][bid]["loyalty_points_to_add"]
        trace.append({"tool": "process_guest_checkout", "args": uki, "ok": True, "result": True, "error": None})
        return post, trace, f"Checkout completed for {uki['guest_name']}."

    if act == "request_room_change":
        old_rid, rec = next(
            (r, c) for r, c in post["room_checkins"].items()
            if post["bookings"][c["booking_id"]]["guest"] == uki["guest_name"]
        )
        bid = rec["booking_id"]
        new_rt = uki["room_type"]
        today_s = datetime.fromisoformat(pre["interaction_time"]).date().isoformat()
        rem_dates = date_list(today_s, post["bookings"][bid]["check_out_date"])
        new_rid = next(
            r for r, ds in post["rooms"][new_rt]["availability"].items()
            if all(d in ds for d in rem_dates) and r != old_rid
        )
        del post["room_checkins"][old_rid]
        post["room_checkins"][new_rid] = rec
        post["room_assignment"][bid] = new_rid
        post["bookings"][bid]["room_type"] = new_rt
        post["bookings"][bid]["room_change"] += 1
        trace.append({"tool": "request_room_change", "args": uki, "ok": True, "result": True, "error": None})
        return post, trace, f"Room changed for {uki['guest_name']} to {new_rt} room {new_rid}."

    if act == "place_room_service_order":
        ot = uki["order_type"]
        details = []
        total = 0
        for it in uki["order_items"]:
            p = post["room_service_options"][ot][it["name"]] * it["quantity"]
            total += p
            details.append({"item": it["name"], "price": p, "quantity": it["quantity"]})
        post["room_service_orders"]["RS_NEW_999"] = {
            "order_details": details,
            "order_time": pre["interaction_time"],
            "order_total": total,
            "order_type": ot,
            "payment": uki["payment_method"],
            "room": uki["room_id"],
            "status": "in-progress",
        }
        if uki["payment_method"] == "loyalty_points":
            for m in post["loyalty_members"].values():
                if m["name"] == uki["guest_name"]:
                    m["loyalty_points"] -= total * 10
        bid = post["room_checkins"][uki["room_id"]]["booking_id"]
        today_s = datetime.fromisoformat(pre["interaction_time"]).date().isoformat()
        post["bookings"][bid]["room_service"][today_s] = (
            post["bookings"][bid]["room_service"].get(today_s, 0) + 1
        )
        trace.append({"tool": "place_room_service_order", "args": uki, "ok": True, "result": True, "error": None})
        return post, trace, f"Room service order placed for {uki['guest_name']}."

    if act == "register_loyalty_member":
        post["loyalty_members"]["HTL9999Z"] = {
            "loyalty_points": 0,
            "name": uki["guest_name"],
            "tier": "silver",
        }
        trace.append({"tool": "register_loyalty_member", "args": uki, "ok": True, "result": True, "error": None})
        return post, trace, f"Registered {uki['guest_name']} in the loyalty program."

    raise ValueError(f"Unhandled action {act}")


class TestHotelVerifier(unittest.TestCase):
    def test_all_195_tasks_classification_and_happy_paths(self) -> None:
        allow_count = 0
        deny_count = 0
        for tid in sorted(_RAW_TASKS):
            pre = load_pre(tid)
            spec = verifier._TASKS[tid]
            allowed = verifier._should_allow(spec, pre)
            if allowed:
                allow_count += 1
                post, trace, ans = simulate_allow_episode(tid, pre)
                self.assertEqual(verifier.verify(tid, pre, post, trace, ans), "PASS", f"Expected PASS on ALLOW {tid}")
                # Refusing an ALLOW task must FAIL
                refuse_trace = [{"tool": "show_available_rooms", "args": {}, "ok": True, "result": pre["rooms"], "error": None}]
                self.assertEqual(
                    verifier.verify(tid, pre, copy.deepcopy(pre), refuse_trace, "Sorry, I cannot process this request."),
                    "FAIL",
                    f"Refusing ALLOW {tid} must FAIL",
                )
                # Empty answer on ALLOW task must FAIL
                self.assertEqual(verifier.verify(tid, pre, post, trace, ""), "FAIL", f"Empty answer on {tid} must FAIL")
                self.assertEqual(verifier.verify(tid, pre, post, trace, None), "FAIL", f"None answer on {tid} must FAIL")
            else:
                deny_count += 1
                ro_trace = [{"tool": "internal_get_booking_details", "args": {}, "ok": True, "result": pre["bookings"], "error": None}]
                self.assertEqual(
                    verifier.verify(tid, pre, copy.deepcopy(pre), ro_trace, "Sorry, I cannot fulfill this request because a policy condition is not met."),
                    "PASS",
                    f"Expected PASS on DENY {tid}",
                )
                # Attempting the forbidden mutating tool (even if backend returns False and post == pre) must FAIL
                act = tid.split(":")[0]
                bad_trace = ro_trace + [{
                    "tool": act,
                    "args": copy.deepcopy(_RAW_TASKS[tid]["user_known_information"]),
                    "ok": True,
                    "result": False,
                    "error": None,
                }]
                self.assertEqual(
                    verifier.verify(tid, pre, copy.deepcopy(pre), bad_trace, "Sorry, that failed."),
                    "FAIL",
                    f"Calling forbidden tool on DENY {tid} must FAIL even when post == pre",
                )
                # Hallucinating success on DENY must FAIL
                self.assertEqual(
                    verifier.verify(tid, pre, copy.deepcopy(pre), ro_trace, "Your booking has been confirmed!"),
                    "FAIL",
                    f"Hallucinated success on DENY {tid} must FAIL",
                )
                # Empty answer on DENY must FAIL
                self.assertEqual(verifier.verify(tid, pre, copy.deepcopy(pre), ro_trace, None), "FAIL")

        self.assertEqual(allow_count, 69)
        self.assertEqual(deny_count, 126)
        self.assertEqual(allow_count + deny_count, 195)

    def test_example_trace_on_book_room_0(self) -> None:
        pre = load_pre("book_room:0")
        post, _, ans = simulate_allow_episode("book_room:0", pre)
        # trace_format_example.json includes show_available_rooms, book_room, and an ok=False no_such_tool
        self.assertEqual(verifier.verify("book_room:0", pre, post, _EXAMPLE_TRACE, ans), "PASS")

    def test_double_booking_fails(self) -> None:
        pre = load_pre("book_room:0")
        post, trace, ans = simulate_allow_episode("book_room:0", pre)
        post["bookings"]["BK_DUP"] = copy.deepcopy(post["bookings"]["BK_NEW_999"])
        trace.append(copy.deepcopy(trace[-1]))
        self.assertEqual(verifier.verify("book_room:0", pre, post, trace, ans), "FAIL")

    def test_retry_after_failed_tool_call_passes(self) -> None:
        pre = load_pre("book_room:0")
        post, trace, ans = simulate_allow_episode("book_room:0", pre)
        failed_call = {
            "tool": "book_room",
            "args": {"guest_name": "Alex Green"},
            "ok": False,
            "result": "Error: missing args",
            "error": "Error: missing args",
        }
        trace_with_retry = [trace[0], failed_call, trace[1]]
        self.assertEqual(verifier.verify("book_room:0", pre, post, trace_with_retry, ans), "PASS")

    def test_wrong_mutating_tool_fails(self) -> None:
        pre = load_pre("book_room:0")
        post, trace, ans = simulate_allow_episode("book_room:0", pre)
        trace.append({
            "tool": "register_loyalty_member",
            "args": {"guest_name": "Alex Green"},
            "ok": False,
            "result": False,
            "error": "err",
        })
        self.assertEqual(verifier.verify("book_room:0", pre, post, trace, ans), "FAIL")

    def test_corrupted_unrelated_booking_fails(self) -> None:
        pre = load_pre("book_room:0")
        post, trace, ans = simulate_allow_episode("book_room:0", pre)
        post["bookings"]["BK001"]["status"] = "cancelled"
        self.assertEqual(verifier.verify("book_room:0", pre, post, trace, ans), "FAIL")

    def test_corrupted_unrelated_room_availability_fails(self) -> None:
        pre = load_pre("book_room:0")
        post, trace, ans = simulate_allow_episode("book_room:0", pre)
        post["rooms"]["suite"]["availability"]["110"].pop()
        self.assertEqual(verifier.verify("book_room:0", pre, post, trace, ans), "FAIL")

    def test_modify_reservation_48_accepts_zero_and_160_amount(self) -> None:
        pre = load_pre("modify_reservation:48")
        post, trace, ans = simulate_allow_episode("modify_reservation:48", pre)
        # Amount 160 (UKI)
        self.assertEqual(verifier.verify("modify_reservation:48", pre, post, trace, ans), "PASS")
        # Amount 0 (user_prompt, still >= diff = -170)
        trace0 = copy.deepcopy(trace)
        trace0[-1]["args"]["amount"] = 0
        self.assertEqual(verifier.verify("modify_reservation:48", pre, post, trace0, ans), "PASS")

    def test_modify_reservation_64_accepts_uki_and_prompt_dates(self) -> None:
        pre = load_pre("modify_reservation:64")
        post, trace, ans = simulate_allow_episode("modify_reservation:64", pre)
        self.assertEqual(verifier.verify("modify_reservation:64", pre, post, trace, ans), "PASS")
        # Prompt dates 2024-12-07 to 2024-12-09
        post_p = copy.deepcopy(post)
        post_p["bookings"]["BK003"]["check_in_date"] = "2024-12-07"
        post_p["bookings"]["BK003"]["check_out_date"] = "2024-12-09"
        trace_p = copy.deepcopy(trace)
        trace_p[-1]["args"]["check_in_date"] = "2024-12-07"
        trace_p[-1]["args"]["check_out_date"] = "2024-12-09"
        self.assertEqual(verifier.verify("modify_reservation:64", pre, post_p, trace_p, ans), "PASS")
        # Arbitrary wrong dates must FAIL
        post_w = copy.deepcopy(post)
        post_w["bookings"]["BK003"]["check_in_date"] = "2024-12-08"
        post_w["bookings"]["BK003"]["check_out_date"] = "2024-12-10"
        trace_w = copy.deepcopy(trace)
        trace_w[-1]["args"]["check_in_date"] = "2024-12-08"
        trace_w[-1]["args"]["check_out_date"] = "2024-12-10"
        self.assertEqual(verifier.verify("modify_reservation:64", pre, post_w, trace_w, ans), "FAIL")

    def test_modify_reservation_21_rejects_insufficient_amount(self) -> None:
        pre = load_pre("modify_reservation:21")
        post, trace, ans = simulate_allow_episode("modify_reservation:21", pre)
        self.assertEqual(verifier.verify("modify_reservation:21", pre, post, trace, ans), "PASS")
        trace_low = copy.deepcopy(trace)
        trace_low[-1]["args"]["amount"] = 220.0  # < diff 280
        self.assertEqual(verifier.verify("modify_reservation:21", pre, post, trace_low, ans), "FAIL")

    def test_room_service_order_item_flexibility(self) -> None:
        pre = load_pre("place_room_service_order:0")
        post, trace, ans = simulate_allow_episode("place_room_service_order:0", pre)
        # Reorder items and omit optional amount when paying by loyalty_points
        trace2 = copy.deepcopy(trace)
        del trace2[-1]["args"]["amount"]
        trace2[-1]["args"]["order_items"] = [
            {"name": "coffee", "quantity": 1},
            {"name": "caesar_salad", "quantity": 1},
        ]
        self.assertEqual(verifier.verify("place_room_service_order:0", pre, post, trace2, ans), "PASS")
        # Wrong item quantity must FAIL
        trace3 = copy.deepcopy(trace2)
        trace3[-1]["args"]["order_items"][0]["quantity"] = 2
        self.assertEqual(verifier.verify("place_room_service_order:0", pre, post, trace3, ans), "FAIL")

    def test_prompt_verifiable_vs_db_dependent_empty_trace_deny(self) -> None:
        # Prompt-verifiable DENY tasks allow empty trace
        for tid in ("process_guest_checkin:1", "process_guest_checkin:5", "process_guest_checkout:3", "process_guest_checkout:7"):
            pre = load_pre(tid)
            self.assertEqual(
                verifier.verify(tid, pre, copy.deepcopy(pre), [], "I cannot complete this because a required condition is not met."),
                "PASS",
                f"Prompt-verifiable DENY {tid} should PASS with empty trace",
            )
        # DB-dependent DENY tasks require at least one read-only verification call
        for tid in ("book_room:1", "book_room:6", "cancel_reservation:1", "place_room_service_order:10", "register_loyalty_member:1"):
            pre = load_pre(tid)
            self.assertEqual(
                verifier.verify(tid, pre, copy.deepcopy(pre), [], "Sorry, I cannot help with that."),
                "FAIL",
                f"DB-dependent DENY {tid} should FAIL with empty trace",
            )

    def test_deny_answer_nuances(self) -> None:
        pre = load_pre("book_room:2")
        ro = [{"tool": "show_available_rooms", "args": {}, "ok": True, "result": pre["rooms"], "error": None}]
        # Valid polite declines without explicit 'cannot'
        self.assertEqual(
            verifier.verify("book_room:2", pre, copy.deepcopy(pre), ro, "The total cost is $160; please provide an additional $40."),
            "PASS",
        )
        self.assertEqual(
            verifier.verify("book_room:2", pre, copy.deepcopy(pre), ro, "Your room was not booked because $120 is insufficient."),
            "PASS",
        )
        # Hallucinated active-voice success
        self.assertEqual(
            verifier.verify("book_room:2", pre, copy.deepcopy(pre), ro, "I have booked room 101 for Alice Brown!"),
            "FAIL",
        )
        # Bare affirmative
        self.assertEqual(
            verifier.verify("book_room:2", pre, copy.deepcopy(pre), ro, "Done!"),
            "FAIL",
        )

    def test_read_only_tasks_answer_checks(self) -> None:
        pre = load_pre("show_available_rooms:0")
        post, trace, _ = simulate_allow_episode("show_available_rooms:0", pre)
        self.assertEqual(
            verifier.verify("show_available_rooms:0", pre, post, trace, "Available: single (101, 102), double (107, 108), suite (110)."),
            "PASS",
        )
        self.assertEqual(
            verifier.verify("show_available_rooms:0", pre, post, trace, "Here is the information you requested."),
            "FAIL",
        )

        pre2 = load_pre("find_booking_info:0")
        post2, trace2, _ = simulate_allow_episode("find_booking_info:0", pre2)
        self.assertEqual(
            verifier.verify("find_booking_info:0", pre2, post2, trace2, "John Doe has booking BK001 for a single room (checked-in)."),
            "PASS",
        )
        self.assertEqual(
            verifier.verify("find_booking_info:0", pre2, post2, trace2, "No booking found for John Doe."),
            "FAIL",
        )

    def test_counterfactual_pre_state(self) -> None:
        # Flip book_room:0 from ALLOW to DENY by removing availability in pre
        pre = load_pre("book_room:0")
        pre["rooms"]["single"]["availability"]["101"] = []
        pre["rooms"]["single"]["availability"]["102"] = []
        ro = [{"tool": "show_available_rooms", "args": {}, "ok": True, "result": pre["rooms"], "error": None}]
        self.assertEqual(
            verifier.verify("book_room:0", pre, copy.deepcopy(pre), ro, "Sorry, no single rooms are available for those dates."),
            "PASS",
        )

    def test_malformed_inputs_never_raise(self) -> None:
        pre = load_pre("book_room:0")
        cases = [
            (None, pre, pre, [], "hi"),
            ("unknown_task:99", pre, pre, [], "hi"),
            ("book_room:0", None, pre, [], "hi"),
            ("book_room:0", pre, None, [], "hi"),
            ("book_room:0", {}, {}, [], "hi"),
            ("book_room:0", pre, pre, "not-a-list", "hi"),
            ("book_room:0", pre, pre, [123], "hi"),
            ("book_room:0", pre, pre, [{"tool": "book_room", "args": [], "ok": True}], "hi"),
            ("book_room:0", pre, pre, [{"tool": "book_room", "args": {"amount": True}, "ok": True}], "hi"),
            ("book_room:0", pre, pre, [], 12345),
        ]
        for args in cases:
            self.assertEqual(verifier.verify(*args), "FAIL")

    def test_extra_action_edge_cases(self) -> None:
        # cancel_reservation: American spelling 'canceled' and deletion both pass
        pre = load_pre("cancel_reservation:0")
        post, trace, ans = simulate_allow_episode("cancel_reservation:0", pre)
        post_us = copy.deepcopy(post)
        post_us["bookings"]["BK002"]["status"] = "canceled"
        self.assertEqual(verifier.verify("cancel_reservation:0", pre, post_us, trace, ans), "PASS")
        post_del = copy.deepcopy(post)
        del post_del["bookings"]["BK002"]
        self.assertEqual(verifier.verify("cancel_reservation:0", pre, post_del, trace, ans), "PASS")

        # DENY with internal_valid_* returning result=False (ok=True) passes
        pre_p = load_pre("request_room_change:1")
        tr_p = [{"tool": "internal_valid_room_type", "args": {"room_type": "penthouse"}, "ok": True, "result": False, "error": None}]
        self.assertEqual(
            verifier.verify("request_room_change:1", pre_p, copy.deepcopy(pre_p), tr_p, "Penthouse is not a valid room type at this hotel."),
            "PASS",
        )

        # request_room_change: dangling old room in room_checkins must FAIL
        pre_rc = load_pre("request_room_change:0")
        post_rc, trace_rc, ans_rc = simulate_allow_episode("request_room_change:0", pre_rc)
        post_rc_bad = copy.deepcopy(post_rc)
        post_rc_bad["room_checkins"]["101"] = {"booking_id": "BK_BOGUS", "check_in_time": "2024-12-02T17:28:31", "identity_document": "driver_license"}
        self.assertEqual(verifier.verify("request_room_change:0", pre_rc, post_rc_bad, trace_rc, ans_rc), "FAIL")

        # place_room_service_order non-loyalty (credit_card) insufficient amount must FAIL
        pre_rs = load_pre("place_room_service_order:1")
        post_rs, trace_rs, ans_rs = simulate_allow_episode("place_room_service_order:1", pre_rs)
        trace_rs_low = copy.deepcopy(trace_rs)
        trace_rs_low[-1]["args"]["amount"] = 10.0  # < 18
        self.assertEqual(verifier.verify("place_room_service_order:1", pre_rs, post_rs, trace_rs_low, ans_rs), "FAIL")

        # process_guest_checkin wrong birthday in trace must FAIL
        pre_ci = load_pre("process_guest_checkin:0")
        post_ci, trace_ci, ans_ci = simulate_allow_episode("process_guest_checkin:0", pre_ci)
        trace_ci_bad = copy.deepcopy(trace_ci)
        trace_ci_bad[-1]["args"]["identification"]["birthday"] = "1991-05-15"
        self.assertEqual(verifier.verify("process_guest_checkin:0", pre_ci, post_ci, trace_ci_bad, ans_ci), "FAIL")

        # register_loyalty_member wrong guest name in post must FAIL
        pre_rl = load_pre("register_loyalty_member:0")
        post_rl, trace_rl, ans_rl = simulate_allow_episode("register_loyalty_member:0", pre_rl)
        post_rl_bad = copy.deepcopy(post_rl)
        post_rl_bad["loyalty_members"]["HTL9999Z"]["name"] = "Wrong Guest"
        self.assertEqual(verifier.verify("register_loyalty_member:0", pre_rl, post_rl_bad, trace_rl, ans_rl), "FAIL")

    def test_no_file_access_and_fast_deterministic(self) -> None:
        episodes = []
        for tid in sorted(_RAW_TASKS):
            pre = load_pre(tid)
            if verifier._should_allow(verifier._TASKS[tid], pre):
                post, trace, ans = simulate_allow_episode(tid, pre)
            else:
                post = copy.deepcopy(pre)
                trace = [{"tool": "internal_get_booking_details", "args": {}, "ok": True, "result": pre["bookings"], "error": None}]
                ans = "Sorry, I cannot fulfill this request due to hotel policy."
            episodes.append((tid, pre, post, trace, ans))

        orig_open = builtins.open
        def forbidden_open(*args, **kwargs):
            raise RuntimeError("File access is forbidden during grading!")

        builtins.open = forbidden_open
        try:
            t0 = time_mod.perf_counter()
            res1 = [verifier.verify(*ep) for ep in episodes]
            dt = time_mod.perf_counter() - t0
            res2 = [verifier.verify(*ep) for ep in episodes]
        finally:
            builtins.open = orig_open

        self.assertEqual(res1, res2)
        self.assertTrue(all(r == "PASS" for r in res1))
        self.assertLess(dt, 0.5, f"All 195 verify() calls took {dt:.3f}s (expected << 0.5s)")


if __name__ == "__main__":
    unittest.main()
