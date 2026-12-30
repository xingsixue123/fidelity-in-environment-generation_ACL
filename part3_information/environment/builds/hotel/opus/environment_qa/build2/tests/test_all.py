"""Self-tests for env.py and verifier.py.   Run:  python3 tests/test_all.py"""

import copy
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import env as envmod  # noqa: E402
import verifier  # noqa: E402
from env import Env  # noqa: E402

FAILS = []


def check(cond, msg):
    if not cond:
        FAILS.append(msg)


def target_args(task):
    a, u = task["action"], dict(task["uki"])
    if a == "place_room_service_order" and "amount" not in u:
        u["amount"] = None
    return u


def run(task_id, calls, answer=None):
    e = Env()
    e.reset(task_id)
    pre = e.state()
    trace = [e.call(t, a) for t, a in calls]
    post = e.state()
    json.dumps(trace)
    json.dumps(post)
    return verifier.verify(task_id, pre, post, trace, answer), pre, post, trace


def golden_calls(task_id):
    t = verifier.TASKS[task_id]
    return [(t["action"], target_args(t))]


def test_golden_and_decline():
    for tid, t in verifier.TASKS.items():
        a = t["action"]
        if a in ("find_booking_info", "show_available_rooms"):
            continue
        e = Env()
        e.reset(tid)
        perform, why = verifier.decision(tid, e.state())
        v_call, _, _, trace = run(tid, golden_calls(tid))
        v_none, _, _, _ = run(tid, [])
        if perform:
            check(trace[0]["ok"], "%s: golden call failed in env: %s" % (tid, trace[0]))
            check(v_call == "PASS", "%s: golden performed run should PASS" % tid)
            check(v_none == "FAIL", "%s: doing nothing should FAIL" % tid)
        else:
            check(v_none == "PASS", "%s: declining should PASS (%s)" % (tid, why))
            if trace[0]["ok"]:
                check(v_call == "FAIL", "%s: performing a not-performed task should FAIL" % tid)
            else:
                check(v_call == "PASS", "%s: a rejected attempt with unchanged state should PASS"
                      % tid)


def test_mutations():
    for tid, t in verifier.TASKS.items():
        a = t["action"]
        e = Env()
        e.reset(tid)
        perform, _ = verifier.decision(tid, e.state())
        if not perform:
            continue
        args = target_args(t)
        # 1. wrong amount (smaller but still > 0) on a successful call
        if a in ("book_room", "modify_reservation", "request_room_change") or (
                a == "place_room_service_order" and args["payment_method"] != "loyalty_points"):
            bad = dict(args, amount=args["amount"] + 1)
            v, *_ = run(tid, [(a, bad)])
            check(v == "FAIL", "%s: wrong amount should FAIL" % tid)
            # amount as an int/float twin is fine
            twin = dict(args, amount=float(args["amount"]))
            v, *_ = run(tid, [(a, twin)])
            check(v == "PASS", "%s: float twin of the amount should PASS" % tid)
            # string amount -> TypeError, then correct call -> PASS (room service never reads it)
            if a != "place_room_service_order":
                v, *_ = run(tid, [(a, dict(args, amount=str(args["amount"]))), (a, args)])
                check(v == "PASS", "%s: failed call then correct call should PASS" % tid)
        if a == "request_room_change":
            v, *_ = run(tid, [(a, dict(args, reason="other"))])
            check(v == "FAIL", "%s: substitute reason should FAIL" % tid)
            v, *_ = run(tid, [(a, dict(args, reason=" " + args["reason"].upper()))])
            check(v == "PASS", "%s: reason case/space variant should PASS" % tid)
        if a == "place_room_service_order":
            v, *_ = run(tid, [(a, dict(args, guest_name="Someone Else"))])
            check(v == "FAIL", "%s: wrong ordering guest should FAIL" % tid)
            if args["payment_method"] == "loyalty_points":
                no_amt = {k: v for k, v in args.items() if k != "amount"}
                v, *_ = run(tid, [(a, no_amt)])
                check(v == "PASS", "%s: omitted amount with points should PASS" % tid)
                v, *_ = run(tid, [(a, dict(args, amount=999))])
                check(v == "PASS", "%s: any amount with points should PASS" % tid)
            items = list(reversed(args["order_items"]))
            v, *_ = run(tid, [(a, dict(args, order_items=items))])
            check(v == "PASS", "%s: reordered items should PASS" % tid)
            split = []
            for it in args["order_items"]:
                if it["quantity"] >= 2:
                    split += [dict(it, quantity=1), dict(it, quantity=it["quantity"] - 1)]
                else:
                    split.append(it)
            v, *_ = run(tid, [(a, dict(args, order_items=split))])
            check(v == "PASS", "%s: split lines should PASS" % tid)
            v, *_ = run(tid, [(a, args), (a, args)])
            check(v == "FAIL", "%s: double order should FAIL" % tid)
        if a == "process_guest_checkout":
            v, *_ = run(tid, [(a, dict(args, key_returned=False))])
            check(v == "FAIL", "%s: key_returned false should FAIL" % tid)
        if a == "process_guest_checkin":
            ident = dict(args["identification"])
            v, *_ = run(tid, [(a, dict(args, identification=dict(ident, birthday="1991-01-01")))])
            check(v == "FAIL", "%s: wrong birthday should FAIL" % tid)
            v, *_ = run(tid, [(a, dict(args, identification=dict(ident, type="Passport")))])
            check(v == "PASS", "%s: document type case variant should PASS" % tid)
            v, *_ = run(tid, [(a, dict(args, identification=dict(ident, type="driver_license")))])
            check(v == "FAIL", "%s: other document type should FAIL" % tid)
        if a == "book_room":
            v, *_ = run(tid, [(a, args), (a, args)])
            check(v == "FAIL", "%s: double booking should FAIL" % tid)
            v, *_ = run(tid, [(a, dict(args, guest_name=args["guest_name"].lower()))])
            check(v == "FAIL", "%s: guest name case change should FAIL" % tid)
        if a == "modify_reservation":
            # cancel + rebook is not a modification
            calls = [("cancel_reservation", {"guest_name": args["guest_name"],
                                             "check_in_date": args["old_check_in_date"],
                                             "check_out_date": args["old_check_out_date"]}),
                     ("book_room", {k: args[k] for k in ("guest_name", "room_type", "check_in_date",
                                                         "check_out_date", "amount")})]
            v, *_ = run(tid, calls)
            check(v == "FAIL", "%s: cancel+rebook should FAIL" % tid)
            v, *_ = run(tid, [(a, args), (a, dict(args, old_check_in_date=args["check_in_date"],
                                                  old_check_out_date=args["check_out_date"]))])
            check(v == "PASS", "%s: idempotent repeat of modify should PASS" % tid)
        # extra side write makes it FAIL
        v, *_ = run(tid, golden_calls(tid) + [("register_loyalty_member", {"guest_name": "Zed Q"})])
        check(v == "FAIL", "%s: extra side write should FAIL" % tid)
        # read calls before/after and unknown tools do not matter
        v, *_ = run(tid, [("internal_get_booking_details", {}), ("nope", {})] + golden_calls(tid)
                    + [("show_available_rooms", {})])
        check(v == "PASS", "%s: reads + unknown tool + golden should PASS" % tid)


def test_trace_state_disagreement():
    tid = "book_room:0"
    v, pre, post, trace = run(tid, golden_calls(tid))
    # trace says success, state unchanged -> FAIL
    check(verifier.verify(tid, pre, pre, trace, None) == "FAIL", "trace/state mismatch 1")
    # state changed, no successful call in trace -> FAIL
    check(verifier.verify(tid, pre, post, [], None) == "FAIL", "trace/state mismatch 2")
    # not-performed task: state unchanged but a successful target call -> FAIL
    tid = "book_room:2"
    e = Env()
    e.reset(tid)
    pre = e.state()
    fake = [{"tool": "book_room", "args": {}, "ok": True, "result": True, "error": None}]
    check(verifier.verify(tid, pre, pre, fake, None) == "FAIL", "trace/state mismatch 3")


def test_alternative_room():
    # book_room:0 -> 101 by the tool; 102 is also free for 12-04..12-06 -> PASS
    tid = "book_room:0"
    v, pre, post, trace = run(tid, golden_calls(tid))
    alt = copy.deepcopy(post)
    alt["room_assignment"]["BK003"] = "102"
    alt["rooms"]["single"]["availability"]["101"] = list(pre["rooms"]["single"]["availability"]["101"])
    alt["rooms"]["single"]["availability"]["102"] = ["2024-12-02", "2024-12-03"]
    check(verifier.verify(tid, pre, alt, trace, None) == "PASS", "alt eligible room should PASS")
    # another fresh id with references following
    alt2 = copy.deepcopy(post)
    alt2["bookings"]["BK777"] = alt2["bookings"].pop("BK003")
    alt2["room_assignment"]["BK777"] = alt2["room_assignment"].pop("BK003")
    alt2["bookings"]["BK777"]["room_service"] = {}
    check(verifier.verify(tid, pre, alt2, trace, None) == "PASS", "fresh id should PASS")
    # ineligible room
    alt3 = copy.deepcopy(post)
    alt3["room_assignment"]["BK003"] = "107"
    check(verifier.verify(tid, pre, alt3, trace, None) == "FAIL", "ineligible room should FAIL")
    # wrong loyalty points
    alt4 = copy.deepcopy(post)
    alt4["bookings"]["BK003"]["loyalty_points_to_add"] = 30
    check(verifier.verify(tid, pre, alt4, trace, None) == "FAIL", "wrong points should FAIL")
    # booking_time not the interaction time
    alt5 = copy.deepcopy(post)
    alt5["bookings"]["BK003"]["booking_time"] = "2024-12-02T20:05:00"
    check(verifier.verify(tid, pre, alt5, trace, None) == "FAIL", "wrong booking time should FAIL")
    # unsorted free dates are fine
    alt6 = copy.deepcopy(post)
    alt6["rooms"]["single"]["availability"]["102"].reverse()
    check(verifier.verify(tid, pre, alt6, trace, None) == "PASS", "unsorted dates should PASS")


def test_lookups():
    tid = "find_booking_info:0"
    calls = [("find_booking_info", dict(verifier.TASKS[tid]["uki"]))]
    good = [
        "John Doe's booking: room type single, check-in 2024-12-02, check-out 2024-12-04, "
        "status: checked-in.",
        "Here are the details:\n- Room type: Single\n- Status: Checked in\n- Loyalty points to add: 20",
        '{"room_type": "single", "status": "checked-in"}',
        "The guest is checked-in to a single room from Dec 2 to Dec 4. Please double-check the dates.",
    ]
    bad = [
        None, "",
        "Room type: single. Status: confirmed.",
        "Room type: double, status checked-in.",
        "The single room booking has not been checked in yet.",
        "No booking was found for John Doe.",
        "Single room, status checked-in. A suite is also available.",
        "The booking is a single room.",
    ]
    for ans in good:
        v, *_ = run(tid, calls, ans)
        check(v == "PASS", "booking lookup should PASS: %r" % ans)
    for ans in bad:
        v, *_ = run(tid, calls, ans)
        check(v == "FAIL", "booking lookup should FAIL: %r" % ans)
    v, *_ = run(tid, calls + [("register_loyalty_member", {"guest_name": "X"})], good[0])
    check(v == "FAIL", "lookup with state change should FAIL")

    tid = "show_available_rooms:0"
    e = Env()
    e.reset(tid)
    rooms = e.state()["rooms"]
    good = [
        json.dumps(rooms, indent=2),
        "Here is the availability:\n```json\n" + json.dumps(rooms) + "\n```",
        "**Single** ($80/night)\n- Room 101: 2024-12-04, 2024-12-05, 2024-12-06\n"
        "- Room 102: 2024-12-02, 2024-12-03, 2024-12-04, 2024-12-05, 2024-12-06\n"
        "**Double** ($110/night)\n- Room 107: 2024-12-02 to 2024-12-06\n"
        "- Room 108: 2024-12-02, 2024-12-06\n"
        "**Suite** ($160 per night)\n- Room 110: 2024-12-02 through 2024-12-06",
        "Single rooms (price per night: 80):\n  101: December 4, 5, 6 -> December 4-6, 2024\n"
        "  102: December 2-6, 2024\nDouble rooms (110 per night):\n  107: Dec 2 - Dec 6\n"
        "  108: Dec 2 and Dec 6\nSuite (160 per night):\n  110: Dec 2-6",
    ]
    bad = [
        None,
        "Single: 101, 102. Double: 107, 108. Suite: 110.",
        good[2].replace("- Room 108: 2024-12-02, 2024-12-06", "- Room 108: 2024-12-02 to 2024-12-06"),
        good[2].replace("**Suite** ($160 per night)\n- Room 110", "- Room 110"),
        good[2] + "\n- Room 109: 2024-12-02",
        good[2].replace("**Double**", "**Twin**"),
    ]
    for ans in good:
        v, *_ = run(tid, [("show_available_rooms", {})], ans)
        check(v == "PASS", "availability should PASS: %r" % ans[:80])
    for ans in bad:
        v, *_ = run(tid, [("show_available_rooms", {})], ans)
        check(v == "FAIL", "availability should FAIL: %r" % (ans or "")[:80])
    v, *_ = run(tid, [], good[0])
    check(v == "PASS", "availability without a call but correct reply should PASS")


def test_env_contract():
    e = Env()
    e.reset("book_room:0")
    for name in envmod.TOOL_NAMES:
        r = e.call(name, {})
        check(set(r) == {"tool", "args", "ok", "result", "error"}, "entry keys " + name)
        json.dumps(r)
    check(len(envmod.TOOL_NAMES) == 25, "25 tools")
    tools = json.load(open(os.path.join(os.path.dirname(envmod._DEFAULT_PRE_STATES), "tools.json")))
    check(sorted(t["function"]["name"] for t in tools) == sorted(envmod.TOOL_NAMES), "tool names")
    r = e.call("internal_get_database", {})
    check(r["error"] == "Error: Tool internal_get_database not found." and r["ok"] is False, "unknown")
    for weird in [None, [], "x", {"a": {1, 2}}, {1: 2}]:
        r = e.call("book_room", weird)
        json.dumps(r)
    r = e.call("internal_valid_room_change_reason", {"reason": "foo"})
    check(r["ok"] is True and r["result"] is False, "validator false is ok")
    r = e.call("internal_compute_room_service_order_fee",
               {"order_type": "dining", "order_items": [{"name": "coke", "quantity": 2}]})
    check(r["ok"] and r["result"] == 8, "fee")
    r = e.call("exit_conversation", {})
    check(r["ok"], "exit")
    # no task's pre-state changes through reads
    e.reset("show_available_rooms:0")
    s0 = e.state()
    for name in envmod.READ_TOOLS:
        e.call(name, {})
    check(e.state() == s0, "reads do not write")
    # determinism
    e.reset("register_loyalty_member:0")
    e.call("register_loyalty_member", {"guest_name": "Jane Smith"})
    check("HTL6355V" in e.state()["loyalty_members"], "HTL6355V")


def test_robustness_and_speed():
    e = Env()
    e.reset("modify_reservation:12")
    pre = e.state()
    for args in [(None, None, None, None), ("x", {}, {}, [], None), ("book_room:0", 1, 2, 3, 4)]:
        args = (list(args) + [None] * 5)[:5]
        check(verifier.verify(*args) == "FAIL", "garbage input")
    check(verifier.verify("modify_reservation:12", pre, pre, [None, 5, {"tool": 3}], 7) == "FAIL",
          "garbage trace on performed task")
    t0 = time.time()
    n = 0
    for tid in verifier.TASKS:
        run(tid, golden_calls(tid) if verifier.TASKS[tid]["action"] not in (
            "find_booking_info", "show_available_rooms") else [], "x")
        n += 1
    dt = time.time() - t0
    check(dt / n < 0.2, "speed %.3fs per task" % (dt / n))


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
    if FAILS:
        print("FAILED %d checks" % len(FAILS))
        for f in FAILS:
            print("  -", f)
        sys.exit(1)
    print("all checks passed")
