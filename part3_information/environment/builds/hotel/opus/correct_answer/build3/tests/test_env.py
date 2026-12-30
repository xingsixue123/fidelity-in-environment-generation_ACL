"""Unit tests for env.py tool semantics + crash-freedom fuzzing.

Run: python3 tests/test_env.py
"""
import json
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import env  # noqa: E402
import verifier  # noqa: E402

FAILS = []


def check(cond, msg):
    if not cond:
        FAILS.append(msg)


def fresh(tid="book_room:0"):
    e = env.Env()
    e.reset(tid)
    return e


def test_trace_format():
    e = fresh()
    r = e.call("show_available_rooms", {})
    check(set(r) == {"tool", "args", "ok", "result", "error"} and r["ok"] and r["error"] is None, "trace format")
    r = e.call("no_such_tool", {})
    check(r == {"tool": "no_such_tool", "args": {}, "ok": False,
                "result": "Error: Tool no_such_tool not found.", "error": "Error: Tool no_such_tool not found."},
          "unknown tool format")


def test_book_room():
    e = fresh()
    a = {"room_type": "single", "amount": 240, "guest_name": "Alex Green",
         "check_out_date": "2024-12-07", "check_in_date": "2024-12-04"}
    check(e.call("book_room", a)["result"] is True, "book ok")
    st = e.state()
    check(st["bookings"]["BK003"]["status"] == "confirmed" and st["room_assignment"]["BK003"] == "101", "book record")
    check(st["rooms"]["single"]["availability"]["101"] == [], "book availability")
    e = fresh()
    check(e.call("book_room", dict(a, amount=100))["result"] is False, "book underpaid rejected")
    check(e.state() == env.load_pre_state("book_room:0"), "rejected call leaves state")
    check(e.call("book_room", dict(a, room_type="penthouse"))["result"] is False, "book bad type")
    check(e.call("book_room", dict(a, check_in_date="2024-12-08"))["ok"] is False, "book bad range")
    check(e.call("book_room", dict(a, check_in_date="12/04/2024"))["ok"] is False, "book bad date fmt")
    check(e.call("book_room", dict(a, extra=1))["ok"] is False, "book extra arg")
    check(e.call("book_room", {k: v for k, v in a.items() if k != "amount"})["ok"] is False, "book missing arg")
    check(e.call("book_room", dict(a, amount="240"))["ok"] is False, "book amount type")
    check(e.call("book_room", dict(a, room_type="Single"))["result"] is True, "book case-insensitive type")


def test_cancel_modify():
    e = fresh("cancel_reservation:0")
    pre = e.state()
    a = verifier.TASKS["cancel_reservation:0"]["info"]
    r = e.call("cancel_reservation", a)
    check(r["result"] is True, "cancel ok")
    st = e.state()
    bid = [k for k, b in st["bookings"].items() if b["guest"] == a["guest_name"] and b["check_in_date"] == a["check_in_date"]][0]
    check(st["bookings"][bid]["status"] == "cancelled", "cancel status")
    check(e.call("cancel_reservation", a)["result"] is False, "cancel twice")
    e = fresh("modify_reservation:0")
    a = verifier.TASKS["modify_reservation:0"]["info"]
    check(e.call("modify_reservation", a)["result"] is True, "modify ok")
    b = e.state()["bookings"]["BK002"]
    check((b["room_type"], b["check_in_date"], b["check_out_date"]) == ("suite", "2024-12-03", "2024-12-05"), "modify record")
    st = e.state()
    check(st["room_assignment"]["BK002"] == "110", "modify room")
    check("2024-12-03" in st["rooms"]["double"]["availability"]["108"], "modify releases old nights")
    check("2024-12-03" not in st["rooms"]["suite"]["availability"]["110"], "modify takes new nights")


def test_checkin_checkout_change_service():
    e = fresh("process_guest_checkin:4")
    a = verifier.TASKS["process_guest_checkin:4"]["info"]
    r = e.call("process_guest_checkin", a)
    check(r["ok"] and r["result"] == "108", f"checkin returns room {r}")
    st = e.state()
    check(st["room_checkins"]["108"]["booking_id"] == "BK002" and st["bookings"]["BK002"]["status"] == "checked-in", "checkin record")
    e = fresh("process_guest_checkin:0")  # day before arrival
    check(e.call("process_guest_checkin", verifier.TASKS["process_guest_checkin:0"]["info"])["result"] is False, "checkin early")
    e = fresh("process_guest_checkout:0")
    pts = e.state()["loyalty_members"]["HTL0386Y"]["loyalty_points"]
    check(e.call("process_guest_checkout", {"guest_name": "John Doe", "key_returned": True})["result"] is True, "checkout")
    st = e.state()
    check("101" not in st["room_checkins"] and st["bookings"]["BK001"]["status"] == "checked-out", "checkout record")
    check(st["loyalty_members"]["HTL0386Y"]["loyalty_points"] == pts + 20, "checkout loyalty reward")
    check(e.call("process_guest_checkout", {"guest_name": "John Doe", "key_returned": True})["result"] is False, "checkout twice")
    e = fresh("request_room_change:8")
    a = verifier.TASKS["request_room_change:8"]["info"]
    r = e.call("request_room_change", a)
    check(r["result"] is True, f"room change {r}")
    st = e.state()
    bid = [k for k, b in st["bookings"].items() if b["guest"] == a["guest_name"] and b["status"] == "checked-in"][0]
    check(st["bookings"][bid]["room_change"] == 1 and st["bookings"][bid]["room_type"] == a["room_type"], "room change record")
    check(st["room_checkins"][st["room_assignment"][bid]]["booking_id"] == bid, "room change moves check-in record")
    e = fresh("place_room_service_order:0")
    a = verifier.TASKS["place_room_service_order:0"]["info"]
    before = e.state()
    r = e.call("place_room_service_order", a)
    check(r["result"] is True, f"room service {r}")
    st = e.state()
    new = [o for k, o in st["room_service_orders"].items() if k not in before["room_service_orders"]]
    check(len(new) == 1 and new[0]["order_total"] == 14 and new[0]["payment"] == "loyalty_points", "order record")
    check(st["loyalty_members"]["HTL0386Y"]["loyalty_points"] == before["loyalty_members"]["HTL0386Y"]["loyalty_points"] - 140, "points deducted")
    check(st["bookings"]["BK001"]["room_service"]["2024-12-02"] == 2, "order counter")


def test_lookups():
    e = fresh()
    check(e.call("find_booking_info", {"guest_name": "John Doe", "check_in_date": "2024-12-02", "check_out_date": "2024-12-04"})["result"]["booking_id"] == "BK001", "find")
    check(e.call("find_booking_info", {"guest_name": "Nobody", "check_in_date": "2024-12-02", "check_out_date": "2024-12-04"})["ok"] is False, "find missing")
    check(e.call("internal_get_loyalty_member_info", {"guest_name": "Nobody"})["ok"] is False, "member missing")
    check(e.call("internal_get_interaction_time", {})["result"] == "2024-12-02T20:04:31", "time")
    check(e.call("internal_compute_room_service_order_fee", {"order_type": "dining", "order_items": [{"name": "coke", "quantity": 2}]})["result"] == 8, "fee")
    check(e.call("internal_compute_room_service_order_fee", {"order_type": "dining", "order_items": [{"name": "pizza", "quantity": 2}]})["ok"] is False, "fee bad item")
    for tool, args, want in [
        ("internal_valid_room_type", {"room_type": "suite"}, True),
        ("internal_valid_room_type", {"room_type": "penthouse"}, False),
        ("internal_is_loyalty_member", {"guest_name": "John Doe"}, True),
        ("internal_valid_room_change_reason", {"reason": "noise"}, True),
        ("internal_valid_room_change_reason", {"reason": "view"}, False),
        ("internal_valid_room_service_order_type", {"order_type": "spa"}, True),
        ("internal_valid_room_service_item", {"order_type": "spa", "order_items": [{"name": "facial", "quantity": 1}]}, True),
        ("internal_valid_room_service_item", {"order_type": "spa", "order_items": [{"name": "coke", "quantity": 1}]}, False),
        ("internal_valid_room_id", {"room_id": "110"}, True),
        ("internal_valid_room_id", {"room_id": "999"}, False),
        ("internal_valid_room_service_payment_method", {"payment_method": "cash"}, False),
        ("register_loyalty_member", {"guest_name": "John Doe"}, False),
        ("register_loyalty_member", {"guest_name": "New Guest"}, True),
    ]:
        r = e.call(tool, args)
        check(r["ok"] and r["result"] is want, f"{tool} {args} -> {r}")
    m = [v for v in e.state()["loyalty_members"].values() if v["name"] == "New Guest"]
    check(m == [{"loyalty_points": 0, "name": "New Guest", "tier": env.INITIAL_TIER}], "register record")


def test_fuzz():
    rnd = random.Random(7)
    values = [None, 0, -1, 1.5, float("nan"), True, "", "x", "2024-12-04", "2024-02-30", [], {}, [{}],
              [{"name": "coke", "quantity": 1}], [{"name": "coke", "quantity": "1"}], {"type": "passport"},
              {"type": "passport", "birthday": "bad"}, 10 ** 30]
    tools = list(env.TOOLS) + ["bogus", None, 5]
    tids = list(env.TASK_INDEX)
    for i in range(3000):
        e = fresh(rnd.choice(tids))
        tool = rnd.choice(tools)
        props = list(env.TOOL_SCHEMAS.get(tool, {"properties": {}})["properties"]) if isinstance(tool, str) else []
        args = {k: rnd.choice(values) for k in props if rnd.random() < 0.9}
        if rnd.random() < 0.1:
            args = rnd.choice([None, [], "x", {"zzz": 1}])
        try:
            r = e.call(tool, args)
            json.dumps(r, allow_nan=False)
            json.dumps(e.state(), allow_nan=False)
        except Exception as ex:  # noqa: BLE001
            FAILS.append(f"crash {tool} {args!r}: {ex!r}")
            break
    # verifier must never raise, whatever it is given
    for bad in [(None, None, None, None, None), ("book_room:0", {}, {}, [], None), ("nope", {}, {}, [], 3),
                ("book_room:0", env.load_pre_state("book_room:0"), "x", [1, None, {"tool": 3}], 5)]:
        v = verifier.verify(*bad)
        check(v in ("PASS", "FAIL"), f"verify returned {v!r}")


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
    for f in FAILS:
        print("FAIL:", f)
    print("env tests:", "OK" if not FAILS else f"{len(FAILS)} failures")
