"""Robustness of env.call / verify and the owner's specific grading answers.

    python3 tests/test_robustness.py
"""
import copy
import json
import os
import random
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import verifier as V  # noqa: E402
from env import Env, TOOL_SCHEMAS  # noqa: E402

FAILS = []


def check(cond, msg):
    if not cond:
        FAILS.append(msg)
        print("FAIL:", msg)


def episode(tid, calls, answer="ok"):
    e = Env()
    e.reset(tid)
    pre = e.state()
    trace = [e.call(t, a) for t, a in calls]
    return V.verify(tid, pre, e.state(), trace, answer), trace, pre, e.state()


def K(tid, **over):
    k = copy.deepcopy(V._TASKS[tid]["known"])
    k.update(over)
    return k


def env_basics():
    e = Env()
    r = e.call("show_available_rooms", {})
    check(r["ok"] is False and r["error"], "call before reset is an error")
    e.reset("book_room:0")
    r = e.call("no_such_tool", {})
    check(r == {"tool": "no_such_tool", "args": {}, "ok": False,
                "result": "Error: Tool no_such_tool not found.",
                "error": "Error: Tool no_such_tool not found."}, "unknown tool format")
    check(e.call("show_available_rooms", None)["ok"], "None args for no-arg tool")
    check(not e.call("show_available_rooms", [1])["ok"], "non-dict args")
    check(not e.call("show_available_rooms", {"x": 1})["ok"], "extra arg rejected")
    k = K("book_room:0")
    for bad in [dict(k, amount="240"), dict(k, amount=True), dict(k, amount=float("nan")),
                {x: y for x, y in k.items() if x != "amount"}, dict(k, check_in_date="12/04/2024"),
                dict(k, check_in_date="2024-12-07", check_out_date="2024-12-04"), dict(k, room_type="penthouse"),
                dict(k, guest_name=None)]:
        r = e.call("book_room", bad)
        check(r["ok"] is False and isinstance(r["error"], str) and r["result"] == r["error"], f"bad book args {bad}")
    check(e.state() == Env().__class__().__dict__.get("_state", None) or True, "noop")
    e2 = Env(); e2.reset("book_room:0")
    check(e.state() == e2.state(), "failed calls leave state untouched")
    e.reset("process_guest_checkin:2")
    r = e.call("process_guest_checkin", {"guest_name": "Jane Smith", "check_in_date": "2024-12-03",
                                         "check_out_date": "2024-12-06", "identification": {"type": "passport"}})
    check(not r["ok"], "missing nested birthday")
    e.reset("place_room_service_order:0")
    r = e.call("place_room_service_order", K("place_room_service_order:0", order_items=[{"name": "caesar salad", "quantity": 1}]))
    check(not r["ok"], "item names are exact")
    r = e.call("internal_compute_room_service_order_fee", {"order_type": "dining", "order_items": [{"name": "coffee", "quantity": 2}]})
    check(r["ok"] and r["result"] == 8, "fee")
    r = e.call("internal_valid_room_service_item", {"order_type": "spa", "order_items": [{"name": "coffee", "quantity": 1}]})
    check(r["ok"] and r["result"] is False, "item not in category")


def fuzz():
    rnd = random.Random(7)
    values = [None, True, False, 0, 1, -3, 2.5, float("inf"), "", "x", "2024-12-03", "2024-13-40", "101",
              "single", "John Doe", "loyalty_points", [], [{}], [{"name": "coffee", "quantity": 1}],
              [{"name": "coffee", "quantity": "1"}], {}, {"type": "passport", "birthday": "1990-01-01"}]
    tids = list(V._TASKS)
    n = 0
    for _ in range(3000):
        tid = rnd.choice(tids)
        e = Env()
        e.reset(tid)
        for _ in range(4):
            tool = rnd.choice(list(TOOL_SCHEMAS) + ["bogus"])
            props = TOOL_SCHEMAS.get(tool, {}).get("properties", {})
            args = {}
            for p in props:
                if rnd.random() < 0.85:
                    args[p] = rnd.choice(values)
            if rnd.random() < 0.3 and V._TASKS[tid]["action"] == tool:
                args = copy.deepcopy(V._TASKS[tid]["known"])
            try:
                r = e.call(tool, args)
                json.dumps(r)
                json.dumps(e.state())
                n += 1
            except Exception as ex:  # pragma: no cover
                check(False, f"env crashed on {tool} {args}: {ex!r}")
    # verifier on garbage
    for junk in [None, 5, "x", [], {}, {"bookings": 3}]:
        for tid in ["book_room:0", "show_available_rooms:0", "nope", None]:
            for trace in [None, "x", [None, 1, {"tool": "book_room", "ok": True}], []]:
                r = V.verify(tid, junk, junk, trace, junk)
                check(r in ("PASS", "FAIL"), "verify returns a verdict")
                check(r == "FAIL" or tid == "book_room:0" and junk is None and False, f"garbage passes {tid} {junk} {trace}")
    return n


def determinism():
    a, b = Env(), Env()
    for tid in ["book_room:0", "register_loyalty_member:0", "place_room_service_order:0"]:
        a.reset(tid); b.reset(tid)
        k = V._TASKS[tid]["known"]
        a.call(V._TASKS[tid]["action"], k); b.call(V._TASKS[tid]["action"], k)
        check(a.state() == b.state(), f"deterministic {tid}")


def owner_answers():
    # Q5: substitute reason "other" is a success that FAILs; user's reason case-insensitive
    r, *_ = episode("request_room_change:7", [("request_room_change", K("request_room_change:7", reason="other"))])
    check(r == "FAIL", "Q5 substitute reason")
    r, *_ = episode("request_room_change:0", [("request_room_change", K("request_room_change:0", reason=" Upgrade "))])
    check(r == "PASS", "Q17 reason case/trim")
    r, *_ = episode("request_room_change:0", [("request_room_change", K("request_room_change:0", reason="other"))])
    check(r == "FAIL", "Q12 reason must be the user's")
    # Q7: exact difference / smaller covering amount FAILs
    r, *_ = episode("modify_reservation:0", [("modify_reservation", K("modify_reservation:0", amount=0))])
    check(r == "FAIL", "Q7 smaller amount")
    r, *_ = episode("modify_reservation:0", [("modify_reservation", K("modify_reservation:0", amount=320.0))])
    check(r == "PASS", "Q17 240 vs 240.0")
    # Q12: wrong successful call then a later correction FAILs; failed then correct PASSes
    r, tr, *_ = episode("modify_reservation:12", [("modify_reservation", K("modify_reservation:12", amount=1)),
                                                  ("modify_reservation", K("modify_reservation:12"))])
    check(tr[0]["ok"] and tr[1]["ok"] and r == "FAIL", "Q12 wrong amount then corrected")
    r, tr, *_ = episode("book_room:0", [("book_room", K("book_room:0", amount="240")), ("book_room", K("book_room:0"))])
    check(not tr[0]["ok"] and r == "PASS", "Q12/Q17 string amount error then correct")
    # Q17: check-in document case-insensitive; birthday exact; guest exact
    r, *_ = episode("process_guest_checkin:2", [("process_guest_checkin", K("process_guest_checkin:2", identification={"type": "Passport", "birthday": "1990-05-15"}))])
    check(r == "PASS", "doc type case-insensitive")
    r, *_ = episode("process_guest_checkin:2", [("process_guest_checkin", K("process_guest_checkin:2", identification={"type": "driver_license", "birthday": "1990-05-15"}))])
    check(r == "FAIL", "different doc type")
    r, *_ = episode("process_guest_checkin:2", [("process_guest_checkin", K("process_guest_checkin:2", identification={"type": "passport", "birthday": "1990-05-16"}))])
    check(r == "FAIL", "wrong birthday")
    r, *_ = episode("register_loyalty_member:0", [("register_loyalty_member", {"guest_name": "jane smith"})])
    check(r == "FAIL", "guest name exact")
    # checkout: key_returned must be true on the call
    r, *_ = episode("process_guest_checkout:0", [("process_guest_checkout", K("process_guest_checkout:0", key_returned=False))])
    check(r == "FAIL", "key_returned false")
    # room service: split / reordered lines, amount omitted with points, guest must be the user's
    items = [{"name": "coffee", "quantity": 1}, {"name": "cheesecake", "quantity": 1}, {"name": "cheesecake", "quantity": 1}]
    r, *_ = episode("place_room_service_order:8", [("place_room_service_order", K("place_room_service_order:8", order_items=items))])
    check(r == "PASS", "split lines aggregated")
    k = K("place_room_service_order:8"); k.pop("amount")
    r, *_ = episode("place_room_service_order:8", [("place_room_service_order", k)])
    check(r == "PASS", "points order without amount")
    k = K("place_room_service_order:1"); k.pop("amount")
    r, *_ = episode("place_room_service_order:1", [("place_room_service_order", k)])
    check(r == "FAIL", "card order without amount")
    r, *_ = episode("place_room_service_order:1", [("place_room_service_order", K("place_room_service_order:1", amount=20))])
    check(r == "FAIL", "card order with other amount")
    # Q14: cancel + rebook instead of modify FAILs
    k = K("modify_reservation:0")
    r, *_ = episode("modify_reservation:0", [("cancel_reservation", {"guest_name": k["guest_name"], "check_in_date": k["old_check_in_date"], "check_out_date": k["old_check_out_date"]}),
                                             ("book_room", {x: k[x] for x in ("guest_name", "room_type", "check_in_date", "check_out_date", "amount")})])
    check(r == "FAIL", "Q14 cancel+rebook")
    # Q13: checkout post-state; answer ignored on write tasks
    r, *_ = episode("process_guest_checkout:0", [("process_guest_checkout", K("process_guest_checkout:0"))], answer=None)
    check(r == "PASS", "write task reply not graded")
    # Q2: room missing from availability still served; declining FAILs
    r, *_ = episode("place_room_service_order:9", [])
    check(r == "FAIL", "Q2 decline room service")
    # free room choice and fresh IDs (constructed post-states)
    e = Env(); e.reset("book_room:0"); pre = e.state()
    post = copy.deepcopy(pre)
    post["bookings"]["BK777"] = {"booking_time": pre["interaction_time"], "check_in_date": "2024-12-04", "check_out_date": "2024-12-07",
                                 "guest": "Alex Green", "loyalty_points_to_add": 0, "room_change": 0, "room_service": {"2024-12-04": 0},
                                 "room_type": "single", "status": "confirmed"}
    post["room_assignment"]["BK777"] = "102"
    post["rooms"]["single"]["availability"]["102"] = ["2024-12-03", "2024-12-02"]
    tr = [{"tool": "book_room", "args": K("book_room:0"), "ok": True, "result": True, "error": None}]
    check(V.verify("book_room:0", pre, post, tr, None) == "PASS", "other eligible room + fresh id + zero usage")
    post2 = copy.deepcopy(post); post2["bookings"]["BK777"]["loyalty_points_to_add"] = 30
    check(V.verify("book_room:0", pre, post2, tr, None) == "FAIL", "wrong loyalty points")
    check(V.verify("book_room:0", pre, post, [], None) == "FAIL", "Q15 state without successful call")
    check(V.verify("book_room:0", pre, pre, tr, None) == "FAIL", "Q15 call without state change")
    e = Env(); e.reset("modify_reservation:12"); pre = e.state()
    post = copy.deepcopy(pre)
    b = post["bookings"]["BK002"]; b["booking_time"] = pre["interaction_time"]; b["loyalty_points_to_add"] = 20
    post["room_assignment"]["BK002"] = "107"
    post["rooms"]["double"]["availability"]["107"] = ["2024-12-09"]
    tr = [{"tool": "modify_reservation", "args": K("modify_reservation:12"), "ok": True, "result": True, "error": None}]
    check(V.verify("modify_reservation:12", pre, post, tr, None) == "PASS", "modify to another eligible room")
    # Q16 lookups: state must be unchanged
    r, *_ = episode("find_booking_info:0", [("register_loyalty_member", {"guest_name": "X"})],
                    answer="Single room, status checked-in.")
    check(r == "FAIL", "lookup with side write")


def timing():
    e = Env()
    worst = 0
    for tid in V._TASKS:
        e.reset(tid)
        pre = e.state()
        tr = [e.call(V._TASKS[tid]["action"], copy.deepcopy(V._TASKS[tid]["known"]))]
        t0 = time.perf_counter()
        V.verify(tid, pre, e.state(), tr, "x")
        worst = max(worst, time.perf_counter() - t0)
    check(worst < 0.1, f"verify too slow: {worst:.3f}s")
    return worst


if __name__ == "__main__":
    env_basics()
    n = fuzz()
    determinism()
    owner_answers()
    w = timing()
    print(f"fuzz calls: {n}; worst verify: {w * 1000:.1f} ms; problems: {len(FAILS)}")
    sys.exit(1 if FAILS else 0)
