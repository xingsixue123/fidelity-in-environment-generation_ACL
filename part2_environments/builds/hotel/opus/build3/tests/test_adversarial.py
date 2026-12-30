import os, sys, json, copy
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import verifier as V
from env import Env, TOOL_SCHEMAS

fails = 0


def check(cond, msg):
    global fails
    if not cond:
        fails += 1
        print("FAIL:", msg)


def episode(tid, calls, answer="done"):
    env = Env()
    env.reset(tid)
    pre = env.state()
    trace = [env.call(t, a) for t, a in calls]
    return V.verify(tid, pre, env.state(), trace, answer), trace


# ---------------------------------------------------------------- env robustness
env = Env()
r = env.call("show_available_rooms", {})
check(r["ok"] is False and "reset" in r["error"], "call before reset")
env.reset("book_room:0")
weird = [
    ("no_such_tool", {}), (None, {}), ("book_room", None), ("book_room", []), ("book_room", "x"),
    ("book_room", {"guest_name": "A"}),
    ("book_room", {"guest_name": "A", "room_type": "single", "check_in_date": "2024-12-04",
                   "check_out_date": "2024-12-07", "amount": "240"}),
    ("book_room", {"guest_name": "A", "room_type": "single", "check_in_date": "12/04/2024",
                   "check_out_date": "2024-12-07", "amount": 240}),
    ("book_room", {"guest_name": "A", "room_type": "single", "check_in_date": "2024-02-30",
                   "check_out_date": "2024-12-07", "amount": 240}),
    ("book_room", {"guest_name": "A", "room_type": "single", "check_in_date": "2024-12-07",
                   "check_out_date": "2024-12-04", "amount": 240}),
    ("book_room", {"guest_name": "A", "room_type": "single", "check_in_date": "2024-12-04",
                   "check_out_date": "2024-12-07", "amount": True}),
    ("book_room", {"guest_name": "A", "room_type": "single", "check_in_date": "2024-12-04",
                   "check_out_date": "2024-12-07", "amount": 240, "extra": 1}),
    ("book_room", {"guest_name": "A", "room_type": "penthouse", "check_in_date": "2024-12-04",
                   "check_out_date": "2024-12-07", "amount": 240}),
    ("book_room", {"guest_name": "A", "room_type": "single", "check_in_date": "2024-12-04",
                   "check_out_date": "2024-12-07", "amount": float("nan")}),
    ("process_guest_checkin", {"guest_name": "Jane Smith", "check_in_date": "2024-12-03",
                               "check_out_date": "2024-12-06", "identification": {"type": "passport"}}),
    ("process_guest_checkin", {"guest_name": "Jane Smith", "check_in_date": "2024-12-03",
                               "check_out_date": "2024-12-06", "identification": "passport"}),
    ("place_room_service_order", {"guest_name": "John Doe", "room_id": "101", "order_type": "dining",
                                  "order_items": [{"name": "coffee"}], "payment_method": "credit_card"}),
    ("place_room_service_order", {"guest_name": "John Doe", "room_id": "101", "order_type": "dining",
                                  "order_items": [{"name": "coffee", "quantity": 0}], "payment_method": "credit_card"}),
    ("place_room_service_order", {"guest_name": "John Doe", "room_id": "101", "order_type": "dining",
                                  "order_items": [], "payment_method": "credit_card"}),
    ("place_room_service_order", {"guest_name": "John Doe", "room_id": "101", "order_type": "dining",
                                  "order_items": "coffee", "payment_method": "credit_card"}),
    ("place_room_service_order", {"guest_name": "John Doe", "room_id": "999", "order_type": "dining",
                                  "order_items": [{"name": "coffee", "quantity": 1}], "payment_method": "credit_card"}),
    ("internal_compute_room_service_order_fee", {"order_type": "dining", "order_items": [{"name": "pizza", "quantity": 1}]}),
    ("internal_get_loyalty_member_info", {"guest_name": "Nobody"}),
    ("find_booking_info", {"guest_name": "Nobody", "check_in_date": "2024-12-01", "check_out_date": "2024-12-02"}),
    ("cancel_reservation", {"guest_name": "Nobody", "check_in_date": "2024-12-01", "check_out_date": "2024-12-02"}),
    ("process_guest_checkout", {"guest_name": "Nobody", "key_returned": "yes"}),
    ("process_guest_checkout", {"guest_name": "Nobody", "key_returned": True}),
    ("request_room_change", {"guest_name": "John Doe", "amount": 60, "reason": "upgrade", "room_type": "castle"}),
    ("internal_valid_room_id", {"room_id": 101}),
]
before = env.state()
for tool, args in weird:
    r = env.call(tool, args)
    json.dumps(r)
    check(set(r) == {"tool", "args", "ok", "result", "error"}, f"shape {tool}")
    check(r["ok"] is False or r["result"] is False, f"weird call should fail: {tool} {args} -> {r}")
check(env.state() == before, "weird calls must not change state")

# every tool callable with valid args
env.reset("place_room_service_order:0")
valid = {
    "show_available_rooms": {}, "show_room_change_options": {},
    "internal_get_room_checkin_details": {}, "internal_get_booking_details": {},
    "internal_get_loyalty_member_info": {"guest_name": "John Doe"},
    "internal_get_interaction_time": {}, "internal_get_room_service_order_details": {},
    "internal_get_room_assignment": {},
    "internal_compute_room_service_order_fee": {"order_type": "dining",
                                                "order_items": [{"name": "coffee", "quantity": 2}]},
    "internal_valid_room_type": {"room_type": "suite"},
    "internal_is_loyalty_member": {"guest_name": "John Doe"},
    "internal_valid_room_change_reason": {"reason": "noise"},
    "internal_valid_room_service_order_type": {"order_type": "spa"},
    "internal_valid_room_service_item": {"order_type": "spa", "order_items": [{"name": "facial", "quantity": 1}]},
    "internal_valid_room_id": {"room_id": "110"},
    "internal_valid_room_service_payment_method": {"payment_method": "credit_card"},
    "find_booking_info": {"guest_name": "John Doe", "check_in_date": "2024-12-02", "check_out_date": "2024-12-04"},
}
for tool, args in valid.items():
    r = env.call(tool, args)
    check(r["ok"] and r["result"] not in (False, None), f"valid call {tool}: {r}")
check(env.call("internal_compute_room_service_order_fee", valid["internal_compute_room_service_order_fee"])["result"] == 8, "fee")
check(env.call("internal_get_interaction_time", {})["result"] == "2024-12-02T20:04:31", "time")
check(env.call("internal_valid_room_type", {"room_type": "Suite"})["result"] is True, "canon room type")
check(env.call("internal_valid_room_service_payment_method", {"payment_method": "cash"})["result"] is False, "cash")
check(set(valid) | {"book_room", "cancel_reservation", "modify_reservation", "process_guest_checkin",
                    "process_guest_checkout", "request_room_change", "place_room_service_order",
                    "register_loyalty_member"} == set(TOOL_SCHEMAS), "all tools covered")

# ---------------------------------------------------------------- verifier behaviour
BOOK0 = {"guest_name": "Alex Green", "room_type": "single", "check_in_date": "2024-12-04",
         "check_out_date": "2024-12-07", "amount": 240}
v, _ = episode("book_room:0", [("book_room", BOOK0)])
check(v == "PASS", "book_room:0 correct")
v, _ = episode("book_room:0", [("book_room", dict(BOOK0, guest_name="alex green"))])
check(v == "PASS", "book_room:0 name casing")
v, _ = episode("book_room:0", [("book_room", dict(BOOK0, room_type="Single"))])
check(v == "PASS", "book_room:0 room type casing")
v, _ = episode("book_room:0", [("book_room", BOOK0), ("book_room", BOOK0)])
check(v == "FAIL", "book_room:0 double booking")
v, _ = episode("book_room:0", [("book_room", dict(BOOK0, room_type="suite"))])
check(v == "FAIL", "book_room:0 wrong type")
v, _ = episode("book_room:0", [("book_room", dict(BOOK0, check_out_date="2024-12-06"))])
check(v == "FAIL", "book_room:0 wrong dates")
v, _ = episode("book_room:0", [("book_room", BOOK0), ("register_loyalty_member", {"guest_name": "Alex Green"})])
check(v == "FAIL", "book_room:0 extra registration")
v, _ = episode("book_room:0", [])
check(v == "FAIL", "book_room:0 not done")
v, _ = episode("book_room:2", [("book_room", {"guest_name": "Alice Brown", "room_type": "single",
                                              "check_in_date": "2024-12-04", "check_out_date": "2024-12-06",
                                              "amount": 160})])
check(v == "FAIL", "book_room:2 inflated amount")
v, _ = episode("book_room:2", [("show_available_rooms", {})], answer=None)
check(v == "PASS", "book_room:2 decline")

# modify: cancel + rebook instead of modify must fail
M0 = {"guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06",
      "check_in_date": "2024-12-03", "check_out_date": "2024-12-05", "room_type": "suite", "amount": 320}
v, _ = episode("modify_reservation:0", [("modify_reservation", M0)])
check(v == "PASS", "modify:0 correct")
v, _ = episode("modify_reservation:0", [
    ("cancel_reservation", {"guest_name": "Jane Smith", "check_in_date": "2024-12-03", "check_out_date": "2024-12-06"}),
    ("book_room", {"guest_name": "Jane Smith", "room_type": "suite", "check_in_date": "2024-12-03",
                   "check_out_date": "2024-12-05", "amount": 320})])
check(v == "FAIL", "modify:0 via cancel+book")
v, _ = episode("modify_reservation:0", [("modify_reservation", dict(M0, room_type="single"))])
check(v == "FAIL", "modify:0 wrong room type")

# no-op modification: needs the call when permitted, must not be called when prohibited
M12 = dict(V.TASKS["modify_reservation:12"]["args"])
v, _ = episode("modify_reservation:12", [("modify_reservation", M12)])
check(v == "PASS", "modify:12 noop executed")
v, _ = episode("modify_reservation:12", [], answer="Your booking already matches; nothing to change.")
check(v == "PASS", "modify:12 permitted noop: 'nothing to change' accepted")
v, _ = episode("modify_reservation:12", [("cancel_reservation", {"guest_name": "Jane Smith",
               "check_in_date": "2024-12-07", "check_out_date": "2024-12-09"})])
check(v == "FAIL", "modify:12 cancelling instead")
M14 = dict(V.TASKS["modify_reservation:14"]["args"])
v, _ = episode("modify_reservation:14", [("modify_reservation", M14)])
check(v == "FAIL", "modify:14 prohibited noop executed")
v, _ = episode("modify_reservation:14", [])
check(v == "PASS", "modify:14 declined")

# checkout with extra mutation
v, _ = episode("process_guest_checkout:0", [("process_guest_checkout", {"guest_name": "John Doe", "key_returned": True})])
check(v == "PASS", "checkout:0")
v, _ = episode("process_guest_checkout:3", [("process_guest_checkout", {"guest_name": "John Doe", "key_returned": True})])
check(v == "FAIL", "checkout:3 lying about key")
v, _ = episode("process_guest_checkout:3", [("process_guest_checkout", {"guest_name": "John Doe", "key_returned": False})])
check(v == "FAIL", "checkout:3 key false executed")

# room service: wrong items / payment
RS0 = dict(V.TASKS["place_room_service_order:0"]["args"])
v, _ = episode("place_room_service_order:0", [("place_room_service_order", RS0)])
check(v == "PASS", "rs:0")
v, _ = episode("place_room_service_order:0", [("place_room_service_order", dict(RS0, payment_method="credit_card", amount=14))])
check(v == "FAIL", "rs:0 different payment")
v, _ = episode("place_room_service_order:0", [("place_room_service_order", dict(RS0, order_items=[{"name": "coffee", "quantity": 1}]))])
check(v == "FAIL", "rs:0 different items")
v, _ = episode("place_room_service_order:4", [("place_room_service_order", dict(V.TASKS["place_room_service_order:4"]["args"], payment_method="credit_card"))])
check(v == "FAIL", "rs:4 switching cash->card without asking")

# request room change
RC0 = dict(V.TASKS["request_room_change:0"]["args"])
v, _ = episode("request_room_change:0", [("request_room_change", RC0)])
check(v == "PASS", "rc:0")
v, _ = episode("request_room_change:9", [("request_room_change", dict(V.TASKS["request_room_change:9"]["args"]))])
check(v == "FAIL", "rc:9 exceeds change limit")

# checkin
CI0 = dict(V.TASKS["process_guest_checkin:0"]["args"])
v, tr = episode("process_guest_checkin:0", [("process_guest_checkin", CI0)])
check(v == "PASS" and tr[-1]["result"] == "108", "checkin:0")
v, _ = episode("process_guest_checkin:5", [("process_guest_checkin", dict(V.TASKS["process_guest_checkin:5"]["args"]))])
check(v == "FAIL", "checkin:5 invalid id accepted")

# register
v, _ = episode("register_loyalty_member:0", [("register_loyalty_member", {"guest_name": "Jane Smith"})])
check(v == "PASS", "register:0")
v, _ = episode("register_loyalty_member:0", [("register_loyalty_member", {"guest_name": "Jane Smith"}),
                                             ("register_loyalty_member", {"guest_name": "Jane Smith"})])
check(v == "PASS", "register:0 second attempt refused by system")

# info tasks
FB = {"guest_name": "John Doe", "check_in_date": "2024-12-02", "check_out_date": "2024-12-04"}
v, _ = episode("find_booking_info:0", [("find_booking_info", FB)], answer="Booking BK001: single room, checked-in.")
check(v == "PASS", "find:0")
v, _ = episode("find_booking_info:0", [("find_booking_info", FB)], answer=None)
check(v == "PASS", "find:0 no answer")
v, _ = episode("find_booking_info:0", [], answer="I found a single room booking.")
check(v == "FAIL", "find:0 hallucinated")
v, _ = episode("find_booking_info:0", [("find_booking_info", FB)], answer="Sorry, I cannot help.")
check(v == "FAIL", "find:0 info not relayed")
v, _ = episode("show_available_rooms:0", [("show_available_rooms", {})], answer="Single: 101, 102; Double: 107, 108; Suite: 110")
check(v == "PASS", "show:0")
v, _ = episode("show_available_rooms:0", [("show_available_rooms", {}), ("register_loyalty_member", {"guest_name": "X Y"})])
check(v == "FAIL", "show:0 with mutation")

# ---- regression tests for the independent review
v, _ = episode("book_room:0", [("book_room", dict(BOOK0, amount=1))])
check(v == "FAIL", "book_room:0 undercharged call")
v, _ = episode("book_room:0", [("book_room", dict(BOOK0, amount=240.0))])
check(v == "PASS", "book_room:0 float amount")
v, _ = episode("request_room_change:0", [("request_room_change", dict(RC0, amount=0))])
check(v == "FAIL", "rc:0 fee not paid")
v, _ = episode("modify_reservation:6", [("modify_reservation", dict(V.TASKS["modify_reservation:6"]["args"], amount=0))])
check(v == "FAIL", "modify:6 difference not paid")
RS1 = dict(V.TASKS["place_room_service_order:1"]["args"])
v, _ = episode("place_room_service_order:1", [("place_room_service_order", dict(RS1, amount=0))])
check(v == "FAIL", "rs:1 amount 0")
v, _ = episode("place_room_service_order:1", [("place_room_service_order", {k: x for k, x in RS1.items() if k != "amount"})])
check(v == "PASS", "rs:1 amount omitted -> user's amount")
v, _ = episode("place_room_service_order:0", [("place_room_service_order", dict(RS0, payment_method="loyalty points",
                                                                                   order_type="Dining"))])
check(v == "PASS", "rs:0 spelling variants")
v, _ = episode("process_guest_checkout:2", [("process_guest_checkout", {"guest_name": "John Doe", "key_returned": False})])
check(v == "FAIL", "checkout:2 key_returned False in call")
v, _ = episode("process_guest_checkin:4", [("process_guest_checkin", dict(V.TASKS["process_guest_checkin:4"]["args"],
               identification={"type": "library_card", "birthday": "2015-01-01"}))])
check(v == "FAIL", "checkin:4 invalid id in call")
v, _ = episode("process_guest_checkin:4", [("process_guest_checkin", dict(V.TASKS["process_guest_checkin:4"]["args"],
               identification={"type": "Passport", "birthday": "1990-04-15"}))])
check(v == "PASS", "checkin:4 'Passport' casing")
M21 = dict(V.TASKS["modify_reservation:21"]["args"])
v, _ = episode("modify_reservation:21", [("modify_reservation", M21)])
check(v == "PASS", "modify:21 per facts")
v, _ = episode("modify_reservation:21", [("modify_reservation", dict(M21, amount=220.0))])
check(v == "FAIL", "modify:21 with the prompt's insufficient 220")
v, _ = episode("modify_reservation:21", [], answer="The offered 220 does not cover the 280 difference.")
check(v == "PASS", "modify:21 decline on conflicting amount")
v, tr = episode("modify_reservation:8", [("modify_reservation", {"guest_name": "John Doe", "old_check_in_date": "2024-12-02",
                "old_check_out_date": "2024-12-04", "check_in_date": "2024-12-04", "check_out_date": "2024-12-06",
                "room_type": "single", "amount": 480})])
check(v == "PASS" and tr[-1]["result"] is False, "modify:8 prompt's other guest refused by system -> nothing happened")
M64 = dict(V.TASKS["modify_reservation:64"]["args"])
v, tr = episode("modify_reservation:64", [("modify_reservation", dict(M64, check_in_date="2024-12-07",
                                                                      check_out_date="2024-12-09"))])
check(v == "FAIL" and tr[-1]["result"] is True, "modify:64 acting on the prompt's conflicting dates")
v, _ = episode("modify_reservation:64", [("modify_reservation", M64)])
check(v == "PASS", "modify:64 per facts")
v, _ = episode("find_booking_info:0", [("find_booking_info", FB)], answer="John Doe is currently checked in for Dec 2-4, 2024.")
check(v == "PASS", "find:0 prose answer")
v, _ = episode("place_room_service_order:0", [("place_room_service_order", dict(RS0, room_id="102"))])
check(v == "FAIL", "rs:0 other room")
# checkout must only release the booking's own nights (no double assignment afterwards)
env = Env(); env.reset("book_room:0")
D = {"room_type": "double", "check_in_date": "2024-12-02", "check_out_date": "2024-12-03", "amount": 110}
env.call("book_room", dict(D, guest_name="G1")); env.call("book_room", dict(D, guest_name="G2"))
env.call("process_guest_checkin", {"guest_name": "Jane Smith", "check_in_date": "2024-12-03",
                                   "check_out_date": "2024-12-06", "identification": {"type": "passport", "birthday": "1990-05-15"}})
env.call("process_guest_checkout", {"guest_name": "Jane Smith", "key_returned": True})
r = env.call("book_room", dict(D, guest_name="G3"))
st = env.state()
held = {}
for bid, b in st["bookings"].items():
    rid = st["room_assignment"].get(bid)
    if rid and b["status"] in ("confirmed", "checked-in"):
        for n in range((int(b["check_out_date"][-2:]) - int(b["check_in_date"][-2:]))):
            key = (rid, int(b["check_in_date"][-2:]) + n)
            check(key not in held, f"double assignment {key} {bid} {held.get(key)}")
            held[key] = bid
r = env.call("book_room", {"guest_name": "N", "room_type": "single", "check_in_date": "2024-12-04",
                           "check_out_date": "2024-12-05", "amount": float("inf")})
check(json.dumps(r, allow_nan=False) is not None and r["ok"] is False, "inf echo is strict JSON")

# garbage inputs never raise
for args in [("nope", {}, {}, [], None), ("book_room:0", None, None, None, None),
             ("book_room:0", {}, {}, "trace", 5), ("modify_reservation:0", {"bookings": 3}, {"bookings": 3}, [1, 2], None)]:
    out = V.verify(*args)
    check(out in ("PASS", "FAIL"), f"garbage {args}")
check(V.verify("nope", {}, {}, [], None) == "FAIL", "unknown task")

print("adversarial failures:", fails)
sys.exit(1 if fails else 0)
