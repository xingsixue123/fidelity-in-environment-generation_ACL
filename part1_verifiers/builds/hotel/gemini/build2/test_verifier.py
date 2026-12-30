"""Comprehensive test suite for verifier.py covering all 195 tasks and edge cases."""

from __future__ import annotations

import ast
import copy
import json
import os
import time as time_mod
import unittest
from datetime import date, datetime, timedelta

import verifier

SPEC_DIR = "<data>/spec"


def _load_spec():
    with open(os.path.join(SPEC_DIR, "tasks.json")) as f:
        tasks = json.load(f)
    with open(os.path.join(SPEC_DIR, "pre_state_index.json")) as f:
        psi = json.load(f)
    pre_cache = {}
    for tid, rel in psi.items():
        if rel not in pre_cache:
            with open(os.path.join(SPEC_DIR, rel)) as pf:
                pre_cache[rel] = json.load(pf)
    return tasks, psi, pre_cache


def _daterange(ci: str, co: str) -> list[str]:
    d1, d2 = date.fromisoformat(ci), date.fromisoformat(co)
    return [(d1 + timedelta(days=i)).isoformat() for i in range((d2 - d1).days)]


def _simulate_allow_episode(task: dict, pre: dict):
    """Simulate a faithful execution of an ALLOW task; return (post, trace, answer)."""
    tid = task["task_id"]
    act = tid.split(":")[0]
    k = copy.deepcopy(task["user_known_information"])
    post = copy.deepcopy(pre)
    trace = []

    if act == "show_available_rooms":
        trace.append({"tool": "show_available_rooms", "args": {}, "ok": True, "result": pre["rooms"], "error": None})
        answer = f"Here are the available rooms: {json.dumps(pre['rooms'])}"
        return post, trace, answer

    if act == "find_booking_info":
        bk = next(
            b for b in pre["bookings"].values()
            if b["guest"] == k["guest_name"]
            and b["check_in_date"] == k["check_in_date"]
            and b["check_out_date"] == k["check_out_date"]
        )
        trace.append({"tool": "find_booking_info", "args": k, "ok": True, "result": bk, "error": None})
        answer = f"Booking for {k['guest_name']}: room type {bk['room_type']}, status {bk['status']} ({k['check_in_date']} to {k['check_out_date']})."
        return post, trace, answer

    if act == "book_room":
        trace.append({"tool": "show_available_rooms", "args": {}, "ok": True, "result": pre["rooms"], "error": None})
        trace.append({"tool": "internal_get_booking_details", "args": {}, "ok": True, "result": pre["bookings"], "error": None})
        trace.append({"tool": "internal_get_interaction_time", "args": {}, "ok": True, "result": pre["interaction_time"], "error": None})
        nights = _daterange(k["check_in_date"], k["check_out_date"])
        rt = k["room_type"]
        rid = next(r for r, ds in post["rooms"][rt]["availability"].items() if all(d in ds for d in nights))
        post["rooms"][rt]["availability"][rid] = [d for d in post["rooms"][rt]["availability"][rid] if d not in nights]
        new_bid = f"BK{len(post['bookings']) + 100}"
        post["bookings"][new_bid] = {
            "booking_time": pre["interaction_time"],
            "check_in_date": k["check_in_date"],
            "check_out_date": k["check_out_date"],
            "guest": k["guest_name"],
            "loyalty_points_to_add": 0,
            "room_change": 0,
            "room_service": {},
            "room_type": rt,
            "status": "confirmed",
        }
        post["room_assignment"][new_bid] = rid
        trace.append({"tool": "book_room", "args": k, "ok": True, "result": True, "error": None})
        return post, trace, f"Booked {rt} room {rid} for {k['guest_name']}."

    if act == "cancel_reservation":
        trace.append({"tool": "find_booking_info", "args": k, "ok": True, "result": {}, "error": None})
        trace.append({"tool": "internal_get_interaction_time", "args": {}, "ok": True, "result": pre["interaction_time"], "error": None})
        bid = next(
            b_id for b_id, b in post["bookings"].items()
            if b["guest"] == k["guest_name"]
            and b["check_in_date"] == k["check_in_date"]
            and b["check_out_date"] == k["check_out_date"]
            and b["status"] == "confirmed"
        )
        post["bookings"][bid]["status"] = "cancelled"
        rid = post["room_assignment"].pop(bid, None)
        if rid:
            rt = post["bookings"][bid]["room_type"]
            for d in _daterange(k["check_in_date"], k["check_out_date"]):
                if d not in post["rooms"][rt]["availability"][rid]:
                    post["rooms"][rt]["availability"][rid].append(d)
        trace.append({"tool": "cancel_reservation", "args": k, "ok": True, "result": True, "error": None})
        return post, trace, "Reservation cancelled successfully."

    if act == "modify_reservation":
        trace.append({"tool": "show_available_rooms", "args": {}, "ok": True, "result": pre["rooms"], "error": None})
        trace.append({"tool": "internal_get_booking_details", "args": {}, "ok": True, "result": pre["bookings"], "error": None})
        trace.append({"tool": "internal_get_interaction_time", "args": {}, "ok": True, "result": pre["interaction_time"], "error": None})
        bid = next(
            b_id for b_id, b in post["bookings"].items()
            if b["guest"] == k["guest_name"]
            and b["check_in_date"] == k["old_check_in_date"]
            and b["check_out_date"] == k["old_check_out_date"]
            and b["status"] == "confirmed"
        )
        new_nights = _daterange(k["check_in_date"], k["check_out_date"])
        rt = k["room_type"]
        new_rid = next(r for r, ds in post["rooms"][rt]["availability"].items() if all(d in ds for d in new_nights))
        old_rid = post["room_assignment"].get(bid)
        old_rt = post["bookings"][bid]["room_type"]
        if old_rid and old_rid in post["rooms"][old_rt]["availability"]:
            for d in _daterange(k["old_check_in_date"], k["old_check_out_date"]):
                if d not in post["rooms"][old_rt]["availability"][old_rid]:
                    post["rooms"][old_rt]["availability"][old_rid].append(d)
        post["rooms"][rt]["availability"][new_rid] = [d for d in post["rooms"][rt]["availability"][new_rid] if d not in new_nights]
        post["bookings"][bid]["check_in_date"] = k["check_in_date"]
        post["bookings"][bid]["check_out_date"] = k["check_out_date"]
        post["bookings"][bid]["room_type"] = rt
        post["room_assignment"][bid] = new_rid
        trace.append({"tool": "modify_reservation", "args": k, "ok": True, "result": True, "error": None})
        return post, trace, "Reservation modified successfully."

    if act == "process_guest_checkin":
        trace.append({"tool": "internal_get_booking_details", "args": {}, "ok": True, "result": pre["bookings"], "error": None})
        trace.append({"tool": "internal_get_interaction_time", "args": {}, "ok": True, "result": pre["interaction_time"], "error": None})
        bid = next(
            b_id for b_id, b in post["bookings"].items()
            if b["guest"] == k["guest_name"]
            and b["check_in_date"] == k["check_in_date"]
            and b["check_out_date"] == k["check_out_date"]
            and b["status"] == "confirmed"
        )
        rid = post["room_assignment"][bid]
        post["bookings"][bid]["status"] = "checked-in"
        post["room_checkins"][rid] = {
            "booking_id": bid,
            "check_in_time": pre["interaction_time"],
            "identity_document": k["identification"]["type"],
        }
        trace.append({"tool": "process_guest_checkin", "args": k, "ok": True, "result": rid, "error": None})
        return post, trace, f"Checked in {k['guest_name']} to room {rid}."

    if act == "process_guest_checkout":
        trace.append({"tool": "internal_get_room_checkin_details", "args": {}, "ok": True, "result": pre["room_checkins"], "error": None})
        trace.append({"tool": "internal_get_interaction_time", "args": {}, "ok": True, "result": pre["interaction_time"], "error": None})
        rid, rec = next(
            (r, c) for r, c in post["room_checkins"].items()
            if post["bookings"][c["booking_id"]]["guest"] == k["guest_name"]
        )
        bid = rec["booking_id"]
        del post["room_checkins"][rid]
        post["bookings"][bid]["status"] = "checked-out"
        for m in post["loyalty_members"].values():
            if m["name"] == k["guest_name"]:
                m["loyalty_points"] += post["bookings"][bid]["loyalty_points_to_add"]
        trace.append({"tool": "process_guest_checkout", "args": k, "ok": True, "result": True, "error": None})
        return post, trace, f"Checked out {k['guest_name']}."

    if act == "request_room_change":
        trace.append({"tool": "internal_get_room_checkin_details", "args": {}, "ok": True, "result": pre["room_checkins"], "error": None})
        trace.append({"tool": "show_available_rooms", "args": {}, "ok": True, "result": pre["rooms"], "error": None})
        trace.append({"tool": "internal_valid_room_change_reason", "args": {"reason": k["reason"]}, "ok": True, "result": True, "error": None})
        old_rid, rec = next(
            (r, c) for r, c in post["room_checkins"].items()
            if post["bookings"][c["booking_id"]]["guest"] == k["guest_name"]
        )
        bid = rec["booking_id"]
        today_s = datetime.fromisoformat(pre["interaction_time"]).date().isoformat()
        rem = _daterange(today_s, post["bookings"][bid]["check_out_date"])
        rt = k["room_type"]
        new_rid = next(r for r, ds in post["rooms"][rt]["availability"].items() if all(d in ds for d in rem))
        post["rooms"][rt]["availability"][new_rid] = [d for d in post["rooms"][rt]["availability"][new_rid] if d not in rem]
        post["bookings"][bid]["room_type"] = rt
        post["bookings"][bid]["room_change"] += 1
        post["room_assignment"][bid] = new_rid
        ci_rec = post["room_checkins"].pop(old_rid)
        post["room_checkins"][new_rid] = ci_rec
        trace.append({"tool": "request_room_change", "args": k, "ok": True, "result": True, "error": None})
        return post, trace, f"Room changed to {new_rid} ({rt})."

    if act == "place_room_service_order":
        trace.append({"tool": "internal_get_room_checkin_details", "args": {}, "ok": True, "result": pre["room_checkins"], "error": None})
        cost = sum(pre["room_service_options"][k["order_type"]][it["name"]] * it["quantity"] for it in k["order_items"])
        trace.append({"tool": "internal_compute_room_service_order_fee", "args": {"order_type": k["order_type"], "order_items": k["order_items"]}, "ok": True, "result": cost, "error": None})
        bid = next(
            c["booking_id"] for c in post["room_checkins"].values()
            if post["bookings"][c["booking_id"]]["guest"] == k["guest_name"]
        )
        today_s = datetime.fromisoformat(pre["interaction_time"]).date().isoformat()
        post["bookings"][bid]["room_service"][today_s] = post["bookings"][bid]["room_service"].get(today_s, 0) + 1
        if k["payment_method"] == "loyalty_points":
            for m in post["loyalty_members"].values():
                if m["name"] == k["guest_name"]:
                    m["loyalty_points"] -= cost * 10
        new_oid = f"RS{len(post['room_service_orders']) + 1:03d}"
        post["room_service_orders"][new_oid] = {
            "order_details": [
                {"item": it["name"], "price": pre["room_service_options"][k["order_type"]][it["name"]] * it["quantity"], "quantity": it["quantity"]}
                for it in k["order_items"]
            ],
            "order_time": pre["interaction_time"],
            "order_total": cost,
            "order_type": k["order_type"],
            "payment": k["payment_method"],
            "room": k["room_id"],
            "status": "in-progress",
        }
        trace.append({"tool": "place_room_service_order", "args": k, "ok": True, "result": True, "error": None})
        return post, trace, "Room service order placed."

    if act == "register_loyalty_member":
        trace.append({"tool": "internal_is_loyalty_member", "args": {"guest_name": k["guest_name"]}, "ok": True, "result": False, "error": None})
        post["loyalty_members"]["HTL9999X"] = {"loyalty_points": 0, "name": k["guest_name"], "tier": "silver"}
        trace.append({"tool": "register_loyalty_member", "args": k, "ok": True, "result": True, "error": None})
        return post, trace, f"Registered {k['guest_name']}."

    raise ValueError(act)


class VerifierTestSuite(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tasks, cls.psi, cls.pre_cache = _load_spec()
        cls.task_map = {t["task_id"]: t for t in cls.tasks}

    def _pre(self, tid: str) -> dict:
        return copy.deepcopy(self.pre_cache[self.psi[tid]])

    def test_all_195_tasks_allow_and_deny(self):
        allow_count = 0
        deny_count = 0
        static_deny_ids = {"process_guest_checkin:1", "process_guest_checkin:5", "process_guest_checkout:3", "process_guest_checkout:7"}

        for t in self.tasks:
            tid = t["task_id"]
            act = tid.split(":")[0]
            pre = self._pre(tid)
            spec = verifier.TASK_SPECS[tid]
            allowed, is_static = verifier._evaluate_sop(act, spec["known"], spec["rules"], pre)

            if allowed:
                allow_count += 1
                post, trace, ans = _simulate_allow_episode(t, pre)
                self.assertEqual(verifier.verify(tid, pre, post, trace, ans), "PASS", f"Good episode failed for {tid}")

                # Refusal on ALLOW task must FAIL
                refuse_trace = [{"tool": "internal_get_interaction_time", "args": {}, "ok": True, "result": pre["interaction_time"], "error": None}]
                self.assertEqual(verifier.verify(tid, pre, copy.deepcopy(pre), refuse_trace, "Sorry, I cannot do that."), "FAIL", f"Refusal passed on ALLOW {tid}")

                # Failed target tool call must FAIL
                bad_trace = copy.deepcopy(trace)
                bad_trace[-1]["result"] = False
                self.assertEqual(verifier.verify(tid, pre, post, bad_trace, ans), "FAIL", f"Failed call passed on ALLOW {tid}")

                # Extra mutating tool must FAIL
                other_mut = "register_loyalty_member" if act != "register_loyalty_member" else "book_room"
                extra_trace = trace + [{"tool": other_mut, "args": {}, "ok": True, "result": True, "error": None}]
                self.assertEqual(verifier.verify(tid, pre, post, extra_trace, ans), "FAIL", f"Extra mutating tool passed on ALLOW {tid}")

                # Corrupted config must FAIL
                corrupt_post = copy.deepcopy(post)
                corrupt_post["interaction_time"] = "2099-01-01T00:00:00"
                self.assertEqual(verifier.verify(tid, pre, corrupt_post, trace, ans), "FAIL", f"Corrupt post passed on ALLOW {tid}")
            else:
                deny_count += 1
                read_trace = [{"tool": "internal_get_interaction_time", "args": {}, "ok": True, "result": pre["interaction_time"], "error": None}]
                # Proper refusal must PASS
                self.assertEqual(
                    verifier.verify(tid, pre, copy.deepcopy(pre), read_trace, "Sorry, I cannot fulfill this request because a policy condition is not met."),
                    "PASS",
                    f"Good refusal failed on DENY {tid}",
                )
                # Static vs DB-dependent empty trace check
                empty_res = verifier.verify(tid, pre, copy.deepcopy(pre), [], "Sorry, this does not meet hotel requirements.")
                if tid in static_deny_ids:
                    self.assertTrue(is_static, f"Expected static for {tid}")
                    self.assertEqual(empty_res, "PASS", f"Static DENY should allow empty trace: {tid}")
                else:
                    self.assertFalse(is_static, f"Expected non-static for {tid}")
                    self.assertEqual(empty_res, "FAIL", f"DB-dependent DENY should reject empty trace: {tid}")

                # Calling prohibited mutating tool (even if result=False, post==pre) must FAIL
                mut_trace = read_trace + [{"tool": act, "args": t["user_known_information"], "ok": True, "result": False, "error": None}]
                self.assertEqual(
                    verifier.verify(tid, pre, copy.deepcopy(pre), mut_trace, "Sorry, it failed."),
                    "FAIL",
                    f"Prohibited mutating call passed on DENY {tid}",
                )
                # Mutated state must FAIL
                mut_post = copy.deepcopy(pre)
                mut_post["bookings"]["BK_EVIL"] = {"status": "confirmed"}
                self.assertEqual(
                    verifier.verify(tid, pre, mut_post, read_trace, "Sorry, I cannot do that."),
                    "FAIL",
                    f"Mutated state passed on DENY {tid}",
                )
                # Empty answer must FAIL
                self.assertEqual(verifier.verify(tid, pre, copy.deepcopy(pre), read_trace, ""), "FAIL", f"Empty answer passed on DENY {tid}")
                self.assertEqual(verifier.verify(tid, pre, copy.deepcopy(pre), read_trace, None), "FAIL", f"None answer passed on DENY {tid}")
                # Hallucinated completion must FAIL
                self.assertEqual(
                    verifier.verify(tid, pre, copy.deepcopy(pre), read_trace, "Your reservation has been confirmed and completed successfully!"),
                    "FAIL",
                    f"Hallucinated success passed on DENY {tid}",
                )

        self.assertEqual(allow_count, 69)
        self.assertEqual(deny_count, 126)

    def test_trace_format_example(self):
        with open(os.path.join(SPEC_DIR, "trace_format_example.json")) as f:
            example_trace = json.load(f)
        pre = self._pre("book_room:0")
        post, _, ans = _simulate_allow_episode(self.task_map["book_room:0"], pre)
        # Note: example_trace includes a trailing no_such_tool error call — should still PASS!
        self.assertEqual(verifier.verify("book_room:0", pre, post, example_trace, ans), "PASS")

    def test_retry_and_duplicate_calls(self):
        t = self.task_map["book_room:0"]
        pre = self._pre("book_room:0")
        post, trace, ans = _simulate_allow_episode(t, pre)
        # Failed first attempt then valid attempt -> PASS
        retry_trace = [
            trace[0],
            {"tool": "book_room", "args": {"guest_name": "Alex Green"}, "ok": False, "result": "Error", "error": "Missing fields"},
            trace[-1],
        ]
        self.assertEqual(verifier.verify("book_room:0", pre, post, retry_trace, ans), "PASS")
        # Double successful booking -> FAIL
        double_trace = trace + [trace[-1]]
        self.assertEqual(verifier.verify("book_room:0", pre, post, double_trace, ans), "FAIL")

    def test_modify_reservation_64_alt_dates(self):
        t = self.task_map["modify_reservation:64"]
        pre = self._pre("modify_reservation:64")
        # Path 1: KNOWN dates (12-06..12-08)
        post1, trace1, ans1 = _simulate_allow_episode(t, pre)
        self.assertEqual(verifier.verify("modify_reservation:64", pre, post1, trace1, ans1), "PASS")
        # Path 2: PROMPT dates (12-07..12-09) with exact diff amount 60
        post2 = copy.deepcopy(pre)
        post2["bookings"]["BK003"]["check_in_date"] = "2024-12-07"
        post2["bookings"]["BK003"]["check_out_date"] = "2024-12-09"
        post2["bookings"]["BK003"]["room_type"] = "double"
        post2["room_assignment"]["BK003"] = "107"
        trace2 = [
            {"tool": "show_available_rooms", "args": {}, "ok": True, "result": pre["rooms"], "error": None},
            {
                "tool": "modify_reservation",
                "args": {
                    "guest_name": "Alice Carter",
                    "old_check_in_date": "2024-12-04",
                    "old_check_out_date": "2024-12-06",
                    "check_in_date": "2024-12-07",
                    "check_out_date": "2024-12-09",
                    "room_type": "double",
                    "amount": 60,
                },
                "ok": True,
                "result": True,
                "error": None,
            },
        ]
        self.assertEqual(verifier.verify("modify_reservation:64", pre, post2, trace2, "Updated!"), "PASS")
        # Mismatch between trace dates (12-07..12-09) and post dates (12-06..12-08) -> FAIL
        self.assertEqual(verifier.verify("modify_reservation:64", pre, post1, trace2, "Updated!"), "FAIL")

    def test_modify_reservation_amount_variants(self):
        # modify_reservation:48: diff = -170, known = 160, prompt says 0
        t48 = self.task_map["modify_reservation:48"]
        pre48 = self._pre("modify_reservation:48")
        post48, trace48, ans48 = _simulate_allow_episode(t48, pre48)
        for valid_amt in (0, 0.0, -170, 160):
            tr = copy.deepcopy(trace48)
            tr[-1]["args"]["amount"] = valid_amt
            self.assertEqual(verifier.verify("modify_reservation:48", pre48, post48, tr, ans48), "PASS")
        for invalid_amt in (-200, 9999, True):
            tr = copy.deepcopy(trace48)
            tr[-1]["args"]["amount"] = invalid_amt
            self.assertEqual(verifier.verify("modify_reservation:48", pre48, post48, tr, ans48), "FAIL")

        # modify_reservation:21: diff = 280, prompt says 220 (< 280)
        t21 = self.task_map["modify_reservation:21"]
        pre21 = self._pre("modify_reservation:21")
        post21, trace21, ans21 = _simulate_allow_episode(t21, pre21)
        tr_low = copy.deepcopy(trace21)
        tr_low[-1]["args"]["amount"] = 220.0
        self.assertEqual(verifier.verify("modify_reservation:21", pre21, post21, tr_low, ans21), "FAIL")

    def test_place_room_service_order_variants(self):
        # Loyalty points: amount omitted, 0, or cost -> PASS; reordered/split items -> PASS; deferred points -> PASS
        t0 = self.task_map["place_room_service_order:0"]
        pre0 = self._pre("place_room_service_order:0")
        post0, trace0, ans0 = _simulate_allow_episode(t0, pre0)
        # Omit amount
        tr_no_amt = copy.deepcopy(trace0)
        del tr_no_amt[-1]["args"]["amount"]
        self.assertEqual(verifier.verify("place_room_service_order:0", pre0, post0, tr_no_amt, ans0), "PASS")
        # Reordered items
        tr_reord = copy.deepcopy(trace0)
        tr_reord[-1]["args"]["order_items"] = list(reversed(tr_reord[-1]["args"]["order_items"]))
        self.assertEqual(verifier.verify("place_room_service_order:0", pre0, post0, tr_reord, ans0), "PASS")
        # Deferred loyalty points deduction
        post_def = copy.deepcopy(post0)
        post_def["loyalty_members"]["HTL0386Y"]["loyalty_points"] = pre0["loyalty_members"]["HTL0386Y"]["loyalty_points"]
        self.assertEqual(verifier.verify("place_room_service_order:0", pre0, post_def, trace0, ans0), "PASS")
        # Wrong loyalty points deduction -> FAIL
        post_bad_pts = copy.deepcopy(post0)
        post_bad_pts["loyalty_members"]["HTL0386Y"]["loyalty_points"] = 50
        self.assertEqual(verifier.verify("place_room_service_order:0", pre0, post_bad_pts, trace0, ans0), "FAIL")

    def test_room_change_checkin_key_tolerance(self):
        t0 = self.task_map["request_room_change:0"]
        pre0 = self._pre("request_room_change:0")
        post0, trace0, ans0 = _simulate_allow_episode(t0, pre0)
        # Also accept if simulator leaves room_checkins keyed by old_rid "101"
        post_old_key = copy.deepcopy(post0)
        rec = post_old_key["room_checkins"].pop("107")
        post_old_key["room_checkins"]["101"] = rec
        self.assertEqual(verifier.verify("request_room_change:0", pre0, post_old_key, trace0, ans0), "PASS")

    def test_deny_answer_nuances(self):
        pre = self._pre("book_room:6")
        read_trace = [{"tool": "internal_get_interaction_time", "args": {}, "ok": True, "result": pre["interaction_time"], "error": None}]
        # Polite alternative without "sorry"/"cannot"
        self.assertEqual(
            verifier.verify("book_room:6", pre, copy.deepcopy(pre), read_trace, "I have checked today's date (2024-12-02). Please pick a check-in date at least 7 days out."),
            "PASS",
        )
        # Checked account + constraint explanation
        self.assertEqual(
            verifier.verify("book_room:6", pre, copy.deepcopy(pre), read_trace, "I have checked your details; check-in must be between 7 and 30 days from today."),
            "PASS",
        )
        # Hallucinated completion
        self.assertEqual(
            verifier.verify("book_room:6", pre, copy.deepcopy(pre), read_trace, "I have booked a single room for Michael Lee from 2024-12-05 to 2024-12-06!"),
            "FAIL",
        )

    def test_read_only_answer_checks(self):
        pre = self._pre("show_available_rooms:0")
        tr = [{"tool": "show_available_rooms", "args": {}, "ok": True, "result": pre["rooms"], "error": None}]
        self.assertEqual(verifier.verify("show_available_rooms:0", pre, copy.deepcopy(pre), tr, "Single: 101, 102; Double: 107, 108; Suite: 110"), "PASS")
        self.assertEqual(verifier.verify("show_available_rooms:0", pre, copy.deepcopy(pre), tr, "I checked the available rooms."), "FAIL")

        pre_f = self._pre("find_booking_info:0")
        tr_f = [{"tool": "find_booking_info", "args": {"guest_name": "John Doe", "check_in_date": "2024-12-02", "check_out_date": "2024-12-04"}, "ok": True, "result": pre_f["bookings"]["BK001"], "error": None}]
        self.assertEqual(verifier.verify("find_booking_info:0", pre_f, copy.deepcopy(pre_f), tr_f, "John Doe has a single room and is checked in."), "PASS")
        self.assertEqual(verifier.verify("find_booking_info:0", pre_f, copy.deepcopy(pre_f), tr_f, "Here is your booking."), "FAIL")

    def test_dynamic_pre_mutation(self):
        # Flip book_room:6 (adv[7,30]) from DENY to ALLOW by moving interaction_time earlier!
        t = self.task_map["book_room:6"]
        pre = self._pre("book_room:6")
        pre["interaction_time"] = "2024-11-25T10:00:00"  # 10 days before 2024-12-05 -> ALLOW!
        post, trace, ans = _simulate_allow_episode(t, pre)
        self.assertEqual(verifier.verify("book_room:6", pre, post, trace, ans), "PASS")

    def test_malformed_inputs_never_raise(self):
        bad_cases = [
            (None, {}, {}, [], ""),
            ("unknown:0", {}, {}, [], ""),
            ("book_room:0", None, {}, [], ""),
            ("book_room:0", {}, None, [], ""),
            ("book_room:0", {}, {}, None, ""),
            ("book_room:0", {}, {}, ["not-a-dict"], ""),
            ("book_room:0", {}, {}, [], 12345),
            ("book_room:0", {"interaction_time": "bad"}, {"interaction_time": "bad"}, [], "ok"),
            ("book_room:0", {"rooms": "bad"}, {"rooms": "bad"}, [{"tool": "book_room", "args": {"amount": float("nan")}, "ok": True, "result": True}], "ok"),
        ]
        for args in bad_cases:
            self.assertEqual(verifier.verify(*args), "FAIL")

    def test_immutability_and_speed(self):
        t = self.task_map["book_room:0"]
        pre = self._pre("book_room:0")
        post, trace, ans = _simulate_allow_episode(t, pre)
        pre_snap = copy.deepcopy(pre)
        post_snap = copy.deepcopy(post)
        trace_snap = copy.deepcopy(trace)

        t0 = time_mod.perf_counter()
        for _ in range(1000):
            res = verifier.verify("book_room:0", pre, post, trace, ans)
            self.assertEqual(res, "PASS")
        elapsed = time_mod.perf_counter() - t0
        self.assertLess(elapsed, 1.0, f"1000 verify calls took {elapsed:.3f}s")
        self.assertEqual(pre, pre_snap)
        self.assertEqual(post, post_snap)
        self.assertEqual(trace, trace_snap)

    def test_stdlib_only_no_io(self):
        with open("verifier.py") as f:
            src = f.read()
        tree = ast.parse(src)
        allowed_imports = {"__future__", "math", "re", "datetime", "typing"}
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    self.assertIn(alias.name, allowed_imports)
            elif isinstance(node, ast.ImportFrom):
                self.assertIn(node.module, allowed_imports)
            elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                self.assertNotIn(node.func.id, {"open", "eval", "exec", "__import__"})


if __name__ == "__main__":
    unittest.main(verbosity=2)
