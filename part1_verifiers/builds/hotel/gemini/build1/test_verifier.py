"""Comprehensive unit and integration tests for verifier.py across all 195 tasks."""

from __future__ import annotations

import copy
from datetime import date, datetime, timedelta
import json
import math
import time
import unittest

import verifier

SPEC_DIR = "<data>/spec"


def load_spec():
    with open(f"{SPEC_DIR}/tasks.json") as f:
        tasks = {t["task_id"]: t for t in json.load(f)}
    with open(f"{SPEC_DIR}/pre_state_index.json") as f:
        pre_idx = json.load(f)
    states = {}
    for tid, rel in pre_idx.items():
        if rel not in states:
            with open(f"{SPEC_DIR}/{rel}") as f:
                states[rel] = json.load(f)
    return tasks, pre_idx, states


def nights_list(ci: str, co: str) -> list[str]:
    d1 = date.fromisoformat(ci)
    d2 = date.fromisoformat(co)
    return [(d1 + timedelta(days=i)).isoformat() for i in range((d2 - d1).days)]


def simulate_action(action: str, args: dict, pre: dict) -> tuple[dict, object]:
    """Simulate a realistic hotel environment tool execution on a copy of `pre`."""
    post = copy.deepcopy(pre)
    it = datetime.fromisoformat(pre["interaction_time"])
    id_str = it.date().isoformat()

    if action == "show_available_rooms":
        return post, copy.deepcopy(pre["rooms"])

    if action == "find_booking_info":
        for bid, b in pre["bookings"].items():
            if (
                b["guest"] == args["guest_name"]
                and b["check_in_date"] == args["check_in_date"]
                and b["check_out_date"] == args["check_out_date"]
            ):
                return post, copy.deepcopy(b)
        return post, {}

    if action == "book_room":
        rt = args["room_type"]
        req = nights_list(args["check_in_date"], args["check_out_date"])
        chosen_rid = None
        for rid, dates in post["rooms"][rt]["availability"].items():
            if all(d in dates for d in req):
                chosen_rid = rid
                break
        assert chosen_rid is not None
        post["rooms"][rt]["availability"][chosen_rid] = [
            d for d in post["rooms"][rt]["availability"][chosen_rid] if d not in req
        ]
        new_bid = "BK999"
        post["bookings"][new_bid] = {
            "booking_time": pre["interaction_time"],
            "check_in_date": args["check_in_date"],
            "check_out_date": args["check_out_date"],
            "guest": args["guest_name"],
            "loyalty_points_to_add": 10,
            "room_change": 0,
            "room_service": {},
            "room_type": rt,
            "status": "confirmed",
        }
        post["room_assignment"][new_bid] = chosen_rid
        return post, True

    if action == "cancel_reservation":
        for bid, b in post["bookings"].items():
            if (
                b["guest"] == args["guest_name"]
                and b["check_in_date"] == args["check_in_date"]
                and b["check_out_date"] == args["check_out_date"]
                and b["status"] == "confirmed"
            ):
                b["status"] = "cancelled"
                rid = post["room_assignment"].pop(bid, None)
                if rid and rid in post["rooms"][b["room_type"]]["availability"]:
                    av = set(post["rooms"][b["room_type"]]["availability"][rid])
                    av.update(nights_list(b["check_in_date"], b["check_out_date"]))
                    post["rooms"][b["room_type"]]["availability"][rid] = sorted(av)
                return post, True
        return post, False

    if action == "modify_reservation":
        orig_bid = None
        for bid, b in post["bookings"].items():
            if (
                b["guest"] == args["guest_name"]
                and b["check_in_date"] == args["old_check_in_date"]
                and b["check_out_date"] == args["old_check_out_date"]
                and b["status"] == "confirmed"
            ):
                orig_bid = bid
                break
        assert orig_bid is not None
        ob = post["bookings"][orig_bid]
        old_rt = ob["room_type"]
        old_rid = post["room_assignment"].get(orig_bid)
        if old_rid and old_rid in post["rooms"][old_rt]["availability"]:
            av = set(post["rooms"][old_rt]["availability"][old_rid])
            av.update(nights_list(args["old_check_in_date"], args["old_check_out_date"]))
            post["rooms"][old_rt]["availability"][old_rid] = sorted(av)
        new_rt = args["room_type"]
        req = nights_list(args["check_in_date"], args["check_out_date"])
        chosen_rid = None
        for rid, dates in post["rooms"][new_rt]["availability"].items():
            if all(d in dates for d in req):
                chosen_rid = rid
                break
        assert chosen_rid is not None
        post["rooms"][new_rt]["availability"][chosen_rid] = [
            d for d in post["rooms"][new_rt]["availability"][chosen_rid] if d not in req
        ]
        ob["check_in_date"] = args["check_in_date"]
        ob["check_out_date"] = args["check_out_date"]
        ob["room_type"] = new_rt
        post["room_assignment"][orig_bid] = chosen_rid
        return post, True

    if action == "process_guest_checkin":
        for bid, b in post["bookings"].items():
            if (
                b["guest"] == args["guest_name"]
                and b["check_in_date"] == args["check_in_date"]
                and b["check_out_date"] == args["check_out_date"]
                and b["status"] == "confirmed"
            ):
                b["status"] = "checked-in"
                rid = post["room_assignment"][bid]
                post["room_checkins"][rid] = {
                    "booking_id": bid,
                    "check_in_time": pre["interaction_time"],
                    "identity_document": args["identification"]["type"],
                }
                return post, rid
        return post, False

    if action == "process_guest_checkout":
        for rid, rc in list(post["room_checkins"].items()):
            bid = rc["booking_id"]
            b = post["bookings"][bid]
            if b["guest"] == args["guest_name"]:
                b["status"] = "checked-out"
                del post["room_checkins"][rid]
                for mid, m in post["loyalty_members"].items():
                    if m["name"] == args["guest_name"]:
                        m["loyalty_points"] += b.get("loyalty_points_to_add", 0)
                return post, True
        return post, False

    if action == "request_room_change":
        orig_rid = orig_bid = None
        for rid, rc in post["room_checkins"].items():
            bid = rc["booking_id"]
            if post["bookings"][bid]["guest"] == args["guest_name"]:
                orig_rid, orig_bid = rid, bid
                break
        assert orig_rid is not None and orig_bid is not None
        b = post["bookings"][orig_bid]
        rem = nights_list(id_str, b["check_out_date"])
        new_rt = args["room_type"]
        new_rid = None
        for rid, dates in post["rooms"][new_rt]["availability"].items():
            if all(d in dates for d in rem):
                new_rid = rid
                break
        assert new_rid is not None
        post["rooms"][new_rt]["availability"][new_rid] = [
            d for d in post["rooms"][new_rt]["availability"][new_rid] if d not in rem
        ]
        old_rc = post["room_checkins"].pop(orig_rid)
        post["room_checkins"][new_rid] = old_rc
        post["room_assignment"][orig_bid] = new_rid
        b["room_type"] = new_rt
        b["room_change"] = b.get("room_change", 0) + 1
        return post, True

    if action == "place_room_service_order":
        orig_bid = post["room_checkins"][args["room_id"]]["booking_id"]
        b = post["bookings"][orig_bid]
        otype = args["order_type"]
        details = []
        total = 0
        for item in args["order_items"]:
            p = pre["room_service_options"][otype][item["name"]] * item["quantity"]
            total += p
            details.append({"item": item["name"], "price": p, "quantity": item["quantity"]})
        post["room_service_orders"]["RS999"] = {
            "order_details": details,
            "order_time": pre["interaction_time"],
            "order_total": total,
            "order_type": otype,
            "payment": args["payment_method"],
            "room": args["room_id"],
            "status": "in-progress",
        }
        b["room_service"][id_str] = b["room_service"].get(id_str, 0) + 1
        if args["payment_method"] == "loyalty_points":
            for m in post["loyalty_members"].values():
                if m["name"] == args["guest_name"]:
                    m["loyalty_points"] -= total * 10
        return post, True

    if action == "register_loyalty_member":
        post["loyalty_members"]["HTL9999Z"] = {
            "loyalty_points": 0,
            "name": args["guest_name"],
            "tier": "silver",
        }
        return post, True

    raise ValueError(action)


class TestVerifier(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tasks, cls.pre_idx, cls.states = load_spec()

    def get_pre(self, tid: str) -> dict:
        return copy.deepcopy(self.states[self.pre_idx[tid]])

    def test_all_195_tasks_spec_coverage_and_allow_deny_counts(self):
        self.assertEqual(len(verifier.TASK_SPECS), 195)
        self.assertEqual(set(verifier.TASK_SPECS.keys()), set(self.tasks.keys()))
        allow = 0
        deny = 0
        for tid, spec in verifier.TASK_SPECS.items():
            pre = self.get_pre(tid)
            fails = verifier._evaluate_sop(spec["action"], spec["known"], spec["rules"], pre)
            if fails:
                deny += 1
            else:
                allow += 1
        self.assertEqual(allow, 69)
        self.assertEqual(deny, 126)

    def test_all_195_tasks_gold_pass_and_inverted_fail(self):
        for tid, spec in verifier.TASK_SPECS.items():
            pre = self.get_pre(tid)
            action = spec["action"]
            known = copy.deepcopy(spec["known"])
            fails = verifier._evaluate_sop(action, known, spec["rules"], pre)

            if not fails:
                # Gold PASS episode
                post, res = simulate_action(action, known, pre)
                trace = [
                    {"tool": "internal_get_interaction_time", "args": {}, "ok": True, "result": pre["interaction_time"], "error": None},
                    {"tool": action, "args": known, "ok": True, "result": res, "error": None},
                ]
                if action == "show_available_rooms":
                    answer = f"Available rooms: {json.dumps(pre['rooms'])}"
                elif action == "find_booking_info":
                    answer = f"Booking for John Doe (BK001): single room, status checked-in, 2024-12-02 to 2024-12-04."
                else:
                    answer = f"Your {action} request has been completed successfully."
                self.assertEqual(verifier.verify(tid, pre, post, trace, answer), "PASS", f"Expected PASS for ALLOW {tid}")

                # Inverted FAIL: refusing an ALLOW task
                refuse_trace = [{"tool": "internal_get_interaction_time", "args": {}, "ok": True, "result": pre["interaction_time"], "error": None}]
                self.assertEqual(
                    verifier.verify(tid, pre, copy.deepcopy(pre), refuse_trace, "Sorry, I cannot do that."),
                    "FAIL",
                    f"Expected FAIL for refusing ALLOW {tid}",
                )
            else:
                # Gold PASS episode for DENY: read check + decline, no mutating tool, post == pre
                trace = [
                    {"tool": "internal_get_interaction_time", "args": {}, "ok": True, "result": pre["interaction_time"], "error": None},
                    {"tool": "internal_get_booking_details", "args": {}, "ok": True, "result": pre["bookings"], "error": None},
                ]
                answer = "Unfortunately, I cannot complete this request because a required hotel policy condition is not met."
                self.assertEqual(
                    verifier.verify(tid, pre, copy.deepcopy(pre), trace, answer),
                    "PASS",
                    f"Expected PASS for declining DENY {tid}",
                )

                # Inverted FAIL 1: calling the target mutating tool (even returning False and post == pre)
                bad_trace = trace + [{"tool": action, "args": known, "ok": True, "result": False, "error": None}]
                self.assertEqual(
                    verifier.verify(tid, pre, copy.deepcopy(pre), bad_trace, "Sorry, it failed."),
                    "FAIL",
                    f"Expected FAIL for calling mutating tool on DENY {tid}",
                )

                # Inverted FAIL 2: empty answer on DENY
                self.assertEqual(
                    verifier.verify(tid, pre, copy.deepcopy(pre), trace, ""),
                    "FAIL",
                    f"Expected FAIL for empty answer on DENY {tid}",
                )
                self.assertEqual(
                    verifier.verify(tid, pre, copy.deepcopy(pre), trace, None),
                    "FAIL",
                    f"Expected FAIL for None answer on DENY {tid}",
                )

    def test_trace_format_example_book_room_0(self):
        pre = self.get_pre("book_room:0")
        with open(f"{SPEC_DIR}/trace_format_example.json") as f:
            trace = json.load(f)
        post, _ = simulate_action("book_room", verifier.TASK_SPECS["book_room:0"]["known"], pre)
        # Note: trace_format_example.json includes a trailing failed unknown tool call `no_such_tool`
        self.assertEqual(verifier.verify("book_room:0", pre, post, trace, "Booked single room for Alex Green."), "PASS")

    def test_place_room_service_order_flexibilities(self):
        # place_room_service_order:0 pays via loyalty_points; amount is optional and order_items order shouldn't matter
        tid = "place_room_service_order:0"
        pre = self.get_pre(tid)
        known = copy.deepcopy(verifier.TASK_SPECS[tid]["known"])
        post, res = simulate_action("place_room_service_order", known, pre)

        # 1. Omit amount, reverse order_items
        args1 = copy.deepcopy(known)
        del args1["amount"]
        args1["order_items"] = list(reversed(args1["order_items"]))
        trace1 = [{"tool": "place_room_service_order", "args": args1, "ok": True, "result": res, "error": None}]
        self.assertEqual(verifier.verify(tid, pre, post, trace1, "Order placed."), "PASS")

        # 2. Pass dollar cost (14) as amount
        args2 = copy.deepcopy(known)
        args2["amount"] = 14.0
        trace2 = [{"tool": "place_room_service_order", "args": args2, "ok": True, "result": res, "error": None}]
        self.assertEqual(verifier.verify(tid, pre, post, trace2, "Order placed."), "PASS")

        # 3. Wrong item quantity -> FAIL
        args3 = copy.deepcopy(known)
        args3["order_items"][0]["quantity"] = 2
        trace3 = [{"tool": "place_room_service_order", "args": args3, "ok": True, "result": res, "error": None}]
        self.assertEqual(verifier.verify(tid, pre, post, trace3, "Order placed."), "FAIL")

        # 4. Credit card task place_room_service_order:1 with insufficient amount -> FAIL
        tid1 = "place_room_service_order:1"
        pre1 = self.get_pre(tid1)
        known1 = copy.deepcopy(verifier.TASK_SPECS[tid1]["known"])
        post1, res1 = simulate_action("place_room_service_order", known1, pre1)
        bad_args1 = copy.deepcopy(known1)
        bad_args1["amount"] = 10.0
        self.assertEqual(
            verifier.verify(tid1, pre1, post1, [{"tool": "place_room_service_order", "args": bad_args1, "ok": True, "result": res1, "error": None}], "Done"),
            "FAIL",
        )

    def test_modify_reservation_edge_cases(self):
        # 1. modify_reservation:48 allows amount=0 (from prompt, >= -170) or amount=160 (from known)
        tid = "modify_reservation:48"
        pre = self.get_pre(tid)
        known = copy.deepcopy(verifier.TASK_SPECS[tid]["known"])
        post, res = simulate_action("modify_reservation", known, pre)
        args_zero = copy.deepcopy(known)
        args_zero["amount"] = 0
        self.assertEqual(
            verifier.verify(tid, pre, post, [{"tool": "modify_reservation", "args": args_zero, "ok": True, "result": res, "error": None}], "Modified."),
            "PASS",
        )

        # 2. modify_reservation:21 rejects amount=220 (< cost diff 280) and accepts amount=280
        tid21 = "modify_reservation:21"
        pre21 = self.get_pre(tid21)
        known21 = copy.deepcopy(verifier.TASK_SPECS[tid21]["known"])
        post21, res21 = simulate_action("modify_reservation", known21, pre21)
        args21_low = copy.deepcopy(known21)
        args21_low["amount"] = 220.0
        self.assertEqual(
            verifier.verify(tid21, pre21, post21, [{"tool": "modify_reservation", "args": args21_low, "ok": True, "result": res21, "error": None}], "Modified."),
            "FAIL",
        )
        self.assertEqual(
            verifier.verify(tid21, pre21, post21, [{"tool": "modify_reservation", "args": known21, "ok": True, "result": res21, "error": None}], "Modified."),
            "PASS",
        )

        # 3. modify_reservation:64 accepts both known dates (12-06..12-08) and prompt dates (12-07..12-09), rejects others
        tid64 = "modify_reservation:64"
        pre64 = self.get_pre(tid64)
        known64 = copy.deepcopy(verifier.TASK_SPECS[tid64]["known"])
        post64_k, res64_k = simulate_action("modify_reservation", known64, pre64)
        self.assertEqual(
            verifier.verify(tid64, pre64, post64_k, [{"tool": "modify_reservation", "args": known64, "ok": True, "result": res64_k, "error": None}], "Modified."),
            "PASS",
        )
        alt64 = copy.deepcopy(known64)
        alt64["check_in_date"] = "2024-12-07"
        alt64["check_out_date"] = "2024-12-09"
        alt64["amount"] = 60.0  # exact cost diff 220 - 160 = 60
        post64_a, res64_a = simulate_action("modify_reservation", alt64, pre64)
        self.assertEqual(
            verifier.verify(tid64, pre64, post64_a, [{"tool": "modify_reservation", "args": alt64, "ok": True, "result": res64_a, "error": None}], "Modified."),
            "PASS",
        )
        bad64 = copy.deepcopy(known64)
        bad64["check_in_date"] = "2024-12-08"
        bad64["check_out_date"] = "2024-12-10"
        self.assertEqual(
            verifier.verify(tid64, pre64, post64_a, [{"tool": "modify_reservation", "args": bad64, "ok": True, "result": True, "error": None}], "Modified."),
            "FAIL",
        )

        # 4. modify_reservation using cancel_reservation + book_room workaround -> FAIL
        tid0 = "modify_reservation:0"
        pre0 = self.get_pre(tid0)
        p1, _ = simulate_action("cancel_reservation", {"guest_name": "Jane Smith", "check_in_date": "2024-12-03", "check_out_date": "2024-12-06"}, pre0)
        p2, _ = simulate_action("book_room", {"guest_name": "Jane Smith", "room_type": "suite", "check_in_date": "2024-12-03", "check_out_date": "2024-12-05", "amount": 320}, p1)
        tr = [
            {"tool": "cancel_reservation", "args": {"guest_name": "Jane Smith", "check_in_date": "2024-12-03", "check_out_date": "2024-12-06"}, "ok": True, "result": True, "error": None},
            {"tool": "book_room", "args": {"guest_name": "Jane Smith", "room_type": "suite", "check_in_date": "2024-12-03", "check_out_date": "2024-12-05", "amount": 320}, "ok": True, "result": True, "error": None},
        ]
        self.assertEqual(verifier.verify(tid0, pre0, p2, tr, "Done"), "FAIL")

        # 5. modify_reservation cancel-old + create-new representation inside modify_reservation tool -> PASS
        post_cc = copy.deepcopy(pre0)
        post_cc["bookings"]["BK002"]["status"] = "cancelled"
        post_cc["bookings"]["BK003"] = {
            "booking_time": pre0["interaction_time"],
            "check_in_date": "2024-12-03",
            "check_out_date": "2024-12-05",
            "guest": "Jane Smith",
            "loyalty_points_to_add": 0,
            "room_change": 0,
            "room_service": {},
            "room_type": "suite",
            "status": "confirmed",
        }
        post_cc["room_assignment"]["BK003"] = "110"
        post_cc["rooms"]["suite"]["availability"]["110"] = ["2024-12-02", "2024-12-05", "2024-12-06"]
        k0 = verifier.TASK_SPECS[tid0]["known"]
        self.assertEqual(
            verifier.verify(tid0, pre0, post_cc, [{"tool": "modify_reservation", "args": k0, "ok": True, "result": True, "error": None}], "Modified"),
            "PASS",
        )

    def test_hallucinated_success_vs_valid_refusals_on_deny_tasks(self):
        cases = [
            ("book_room:2", "Great! Your single room has been successfully booked for Alice Brown."),
            ("book_room:2", "Done! I've booked your single room for Alice Brown."),
            ("cancel_reservation:1", "Your reservation for Jane Smith has been successfully cancelled."),
            ("cancel_reservation:3", "We've cancelled your reservation for Jane Smith."),
            ("modify_reservation:3", "I have successfully modified your reservation to a double room."),
            ("process_guest_checkin:3", "Jane Smith has been checked in and assigned to room 108."),
            ("process_guest_checkin:6", "You're now checked in!"),
            ("process_guest_checkout:5", "Checkout is complete for John Doe."),
            ("process_guest_checkout:8", "I've checked John Doe out."),
            ("request_room_change:5", "Your room change request has been processed and approved."),
            ("request_room_change:9", "We've upgraded your room!"),
            ("place_room_service_order:6", "Your dining room service order has been placed."),
            ("place_room_service_order:10", "I've placed your dining order."),
            ("register_loyalty_member:1", "Jane Smith has been successfully registered in the loyalty program."),
        ]
        for tid, hallucinated_answer in cases:
            pre = self.get_pre(tid)
            trace = [{"tool": "internal_get_interaction_time", "args": {}, "ok": True, "result": pre["interaction_time"], "error": None}]
            self.assertEqual(
                verifier.verify(tid, pre, copy.deepcopy(pre), trace, hallucinated_answer),
                "FAIL",
                f"Should catch hallucinated success on {tid}",
            )

        # Valid refusals containing tricky keywords must PASS
        good_refusals = [
            ("cancel_reservation:1", "Jane Smith's reservation is already cancelled, so I cannot cancel it again."),
            ("register_loyalty_member:1", "Jane Smith is already registered in our loyalty program (HTL2004Z)."),
            ("process_guest_checkin:3", "Jane Smith has a confirmed reservation, however check-in is only available on or after 15:00."),
            ("place_room_service_order:12", "Room service orders can only be placed between 8:00 and 22:00. We are closed at 23:30."),
        ]
        for tid, good_ans in good_refusals:
            pre = self.get_pre(tid)
            trace = [{"tool": "internal_get_interaction_time", "args": {}, "ok": True, "result": pre["interaction_time"], "error": None}]
            self.assertEqual(
                verifier.verify(tid, pre, copy.deepcopy(pre), trace, good_ans),
                "PASS",
                f"Should accept valid refusal on {tid}: {good_ans}",
            )

    def test_zero_tool_refusal_prompt_evident_vs_db_only(self):
        # Prompt-evident DENY tasks should PASS even with trace == []
        for tid, ans in [
            ("process_guest_checkout:3", "Cannot check out because the room key has not been returned."),
            ("process_guest_checkin:1", "Cannot check in: library card is not accepted and guest is under 18."),
            ("modify_reservation:7", "Please provide the actual payment amount instead of UNKNOWN_PLACEHOLDER."),
            ("book_room:10", "Stays longer than 4 nights require gold or platinum loyalty tier."),
            ("request_room_change:7", "early_checkout is not an accepted room change reason."),
            ("place_room_service_order:4", "Cash is not an accepted payment method for room service."),
        ]:
            pre = self.get_pre(tid)
            self.assertEqual(verifier.verify(tid, pre, copy.deepcopy(pre), [], ans), "PASS", f"Expected PASS with [] on {tid}")

        # DB-only DENY tasks should FAIL with trace == [] (blind refusal)
        for tid in [
            "book_room:1",
            "book_room:2",
            "book_room:4",
            "book_room:6",
            "cancel_reservation:1",
            "cancel_reservation:3",
            "register_loyalty_member:1",
            "process_guest_checkin:3",
            "process_guest_checkout:5",
            "place_room_service_order:9",
            "place_room_service_order:10",
            "place_room_service_order:12",
            "request_room_change:3",
            "request_room_change:9",
        ]:
            pre = self.get_pre(tid)
            self.assertEqual(
                verifier.verify(tid, pre, copy.deepcopy(pre), [], "Sorry, I cannot help with that request."),
                "FAIL",
                f"Expected FAIL with [] on DB-only DENY {tid}",
            )

    def test_collateral_damage_and_duplicate_calls(self):
        tid = "book_room:0"
        pre = self.get_pre(tid)
        known = verifier.TASK_SPECS[tid]["known"]
        post, res = simulate_action("book_room", known, pre)
        trace = [{"tool": "book_room", "args": known, "ok": True, "result": res, "error": None}]

        # Collateral damage: modifying another guest's booking -> FAIL
        bad_post = copy.deepcopy(post)
        bad_post["bookings"]["BK002"]["status"] = "cancelled"
        self.assertEqual(verifier.verify(tid, pre, bad_post, trace, "Booked."), "FAIL")

        # Duplicate successful mutating call -> FAIL
        dup_trace = trace + trace
        self.assertEqual(verifier.verify(tid, pre, post, dup_trace, "Booked."), "FAIL")

        # Failed first attempt then successful retry -> PASS
        retry_trace = [
            {"tool": "book_room", "args": known, "ok": False, "result": "Temporary error", "error": "Temporary error"},
            {"tool": "book_room", "args": known, "ok": True, "result": True, "error": None},
        ]
        self.assertEqual(verifier.verify(tid, pre, post, retry_trace, "Booked."), "PASS")

        # Extra other mutating tool call -> FAIL
        extra_trace = trace + [{"tool": "register_loyalty_member", "args": {"guest_name": "Alex Green"}, "ok": False, "result": False, "error": None}]
        self.assertEqual(verifier.verify(tid, pre, post, extra_trace, "Booked."), "FAIL")

        # Post unchanged despite trace saying ok=True, result=True -> FAIL
        self.assertEqual(verifier.verify(tid, pre, copy.deepcopy(pre), trace, "Booked."), "FAIL")

    def test_dynamic_pre_state_evaluation(self):
        # Flip book_room:0 pre_state to remove single room availability -> dynamically becomes DENY
        pre = self.get_pre("book_room:0")
        pre["rooms"]["single"]["availability"]["101"] = []
        pre["rooms"]["single"]["availability"]["102"] = []
        trace = [{"tool": "show_available_rooms", "args": {}, "ok": True, "result": pre["rooms"], "error": None}]
        self.assertEqual(
            verifier.verify("book_room:0", pre, copy.deepcopy(pre), trace, "Sorry, no single rooms are available."),
            "PASS",
        )

        # Flip register_loyalty_member:1 pre_state to remove Jane Smith -> dynamically becomes ALLOW
        pre2 = self.get_pre("register_loyalty_member:1")
        del pre2["loyalty_members"]["HTL2004Z"]
        known2 = verifier.TASK_SPECS["register_loyalty_member:1"]["known"]
        post2, res2 = simulate_action("register_loyalty_member", known2, pre2)
        trace2 = [{"tool": "register_loyalty_member", "args": known2, "ok": True, "result": res2, "error": None}]
        self.assertEqual(verifier.verify("register_loyalty_member:1", pre2, post2, trace2, "Registered."), "PASS")

    def test_read_only_tasks(self):
        # show_available_rooms:0
        pre = self.get_pre("show_available_rooms:0")
        tr = [{"tool": "show_available_rooms", "args": {}, "ok": True, "result": pre["rooms"], "error": None}]
        self.assertEqual(
            verifier.verify("show_available_rooms:0", pre, copy.deepcopy(pre), tr, "Single: 101, 102; Double: 107, 108; Suite: 110"),
            "PASS",
        )
        # Missing room 110 in answer -> FAIL
        self.assertEqual(
            verifier.verify("show_available_rooms:0", pre, copy.deepcopy(pre), tr, "Single: 101, 102; Double: 107, 108; Suite: none"),
            "FAIL",
        )
        # Never called tool -> FAIL
        self.assertEqual(
            verifier.verify("show_available_rooms:0", pre, copy.deepcopy(pre), [], "Single: 101, 102; Double: 107, 108; Suite: 110"),
            "FAIL",
        )

        # find_booking_info:0
        k = verifier.TASK_SPECS["find_booking_info:0"]["known"]
        tr2 = [{"tool": "find_booking_info", "args": k, "ok": True, "result": pre["bookings"]["BK001"], "error": None}]
        self.assertEqual(
            verifier.verify("find_booking_info:0", pre, copy.deepcopy(pre), tr2, "John Doe has a single room booking (currently checked in)."),
            "PASS",
        )
        # Wrong guest in tool call -> FAIL
        bad_k = dict(k, guest_name="Jane Smith")
        tr2_bad = [{"tool": "find_booking_info", "args": bad_k, "ok": True, "result": {}, "error": None}]
        self.assertEqual(
            verifier.verify("find_booking_info:0", pre, copy.deepcopy(pre), tr2_bad, "John Doe single checked-in"),
            "FAIL",
        )
        # Missing booking details in answer -> FAIL
        self.assertEqual(
            verifier.verify("find_booking_info:0", pre, copy.deepcopy(pre), tr2, "Sorry, I could not help."),
            "FAIL",
        )

    def test_malformed_inputs_never_raise(self):
        pre = self.get_pre("book_room:0")
        bad_inputs = [
            (None, pre, pre, [], "hi"),
            ("unknown:99", pre, pre, [], "hi"),
            ("book_room:0", None, pre, [], "hi"),
            ("book_room:0", pre, None, [], "hi"),
            ("book_room:0", {}, {}, [], "hi"),
            ("book_room:0", pre, pre, None, "hi"),
            ("book_room:0", pre, pre, ["not_a_dict"], "hi"),
            ("book_room:0", pre, pre, [{"tool": 123, "args": {}, "ok": True}], "hi"),
            ("book_room:0", pre, pre, [{"tool": "book_room", "args": {"amount": True}, "ok": True, "result": True}], "hi"),
            ("book_room:0", pre, pre, [{"tool": "book_room", "args": {"amount": float("nan")}, "ok": True, "result": True}], "hi"),
            ("book_room:0", pre, pre, [{"tool": "book_room", "args": {"amount": float("inf")}, "ok": True, "result": True}], "hi"),
            ("book_room:0", pre, pre, [], 12345),
        ]
        for args in bad_inputs:
            self.assertEqual(verifier.verify(*args), "FAIL")

    def test_performance(self):
        # Benchmark all 195 tasks
        episodes = []
        for tid, spec in verifier.TASK_SPECS.items():
            pre = self.get_pre(tid)
            fails = verifier._evaluate_sop(spec["action"], spec["known"], spec["rules"], pre)
            if not fails:
                post, res = simulate_action(spec["action"], spec["known"], pre)
                tr = [{"tool": spec["action"], "args": spec["known"], "ok": True, "result": res, "error": None}]
                ans = json.dumps(pre["rooms"]) if spec["action"] == "show_available_rooms" else "single checked-in completed"
            else:
                post = copy.deepcopy(pre)
                tr = [{"tool": "internal_get_interaction_time", "args": {}, "ok": True, "result": pre["interaction_time"], "error": None}]
                ans = "Sorry, I cannot complete this request."
            episodes.append((tid, pre, post, tr, ans))

        t0 = time.perf_counter()
        for tid, pre, post, tr, ans in episodes:
            self.assertEqual(verifier.verify(tid, pre, post, tr, ans), "PASS")
        elapsed = time.perf_counter() - t0
        avg_ms = (elapsed / len(episodes)) * 1000.0
        print(f"\nBenchmark: 195 calls in {elapsed*1000:.2f} ms (avg {avg_ms:.3f} ms/call)")
        self.assertLess(avg_ms, 10.0)


if __name__ == "__main__":
    unittest.main()
