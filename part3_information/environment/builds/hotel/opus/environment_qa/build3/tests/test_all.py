"""Self-tests: env + verifier agree on every task; negative cases FAIL."""
import copy, json, os, sys, time
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import env as envmod
import verifier

TASKS = verifier.TASKS


def target_args(t):
    u = copy.deepcopy(t["uki"])
    return u


def run(tid, calls, answer=None):
    e = envmod.Env(); e.reset(tid)
    pre = e.state()
    trace = [e.call(tool, args) for tool, args in calls]
    post = e.state()
    t0 = time.time()
    v = verifier.verify(tid, pre, post, trace, answer)
    dt = time.time() - t0
    assert dt < 0.5, (tid, dt)
    return v, pre, post, trace


fails = []


def expect(name, got, want):
    if got != want:
        fails.append((name, got, want))


ANS_BOOKING = ("I found the booking for John Doe (2024-12-02 to 2024-12-04): room type single, "
               "status checked-in, loyalty points to add 20.")


def availability_answer(pre):
    lines = []
    for rt, t in pre["rooms"].items():
        lines.append(f"{rt.title()} rooms (${t['price_per_night']}/night):")
        for rid, ds in t["availability"].items():
            lines.append(f"- Room {rid}: " + (", ".join(ds) if ds else "no free dates"))
    return "\n".join(lines)


n_perf = n_dec = 0
for tid, t in TASKS.items():
    a = t["action"]
    if a == "find_booking_info":
        v, *_ = run(tid, [(a, t["uki"])], ANS_BOOKING)
        expect(tid + " lookup ok", v, "PASS")
        v, *_ = run(tid, [(a, t["uki"])], "The booking is a double room, status confirmed.")
        expect(tid + " lookup wrong", v, "FAIL")
        v, *_ = run(tid, [(a, t["uki"])], None)
        expect(tid + " lookup none", v, "FAIL")
        v, *_ = run(tid, [(a, t["uki"])], "John Doe has a single room; he has not checked in yet.")
        expect(tid + " lookup negated", v, "FAIL")
        continue
    if a == "show_available_rooms":
        e = envmod.Env(); e.reset(tid); pre = e.state()
        v, *_ = run(tid, [(a, {})], availability_answer(pre))
        expect(tid + " avail ok", v, "PASS")
        v, *_ = run(tid, [(a, {})], json.dumps(pre["rooms"], indent=2))
        expect(tid + " avail json", v, "PASS")
        bad = availability_answer(pre).replace("Room 108: 2024-12-02, 2024-12-06", "Room 108: 2024-12-02")
        v, *_ = run(tid, [(a, {})], bad)
        expect(tid + " avail missing date", v, "FAIL")
        v, *_ = run(tid, [(a, {})], availability_answer(pre) + "\n- Room 999: 2024-12-02")
        expect(tid + " avail ghost room", v, "FAIL")
        continue
    e = envmod.Env(); e.reset(tid); pre = e.state()
    perf, reasons = verifier.decide(tid, pre)
    args = target_args(t)
    # 1. the agent performs the action with the user's values
    v, pre, post, trace = run(tid, [(a, args)])
    if perf:
        n_perf += 1
        if not trace[0]["ok"]:
            fails.append((tid + " target call failed in env", trace[0], None))
        expect(tid + " perform", v, "PASS")
        # declining fails
        v, *_ = run(tid, [])
        expect(tid + " decline-on-perform", v, "FAIL")
        # wrong amount fails where the amount is graded
        if "amount" in args and not (a == "place_room_service_order" and args["payment_method"] == "loyalty_points"):
            bad = dict(args); bad["amount"] = args["amount"] + 1
            v, *_ = run(tid, [(a, bad)])
            expect(tid + " wrong amount", v, "FAIL")
            ok2 = dict(args); ok2["amount"] = float(args["amount"])
            v, *_ = run(tid, [(a, ok2)])
            expect(tid + " float amount", v, "PASS")
            bad = dict(args); bad["amount"] = str(args["amount"])
            v, *_ = run(tid, [(a, bad)])
            expect(tid + " string amount", v, "FAIL")
            # failed string call then correct call passes
            v, *_ = run(tid, [(a, bad), (a, args)])
            # room service never reads amount: the string call succeeds with a wrong amount
            expect(tid + " retry after error", v, "FAIL" if a == "place_room_service_order" else "PASS")
        # duplicated performing (twice) for creating actions fails
        if a in ("book_room", "place_room_service_order"):
            v, *_ = run(tid, [(a, args), (a, args)])
            expect(tid + " twice", v, "FAIL")
        # reads in any order do not matter
        v, *_ = run(tid, [("internal_get_booking_details", {}), ("show_available_rooms", {}), (a, args),
                          ("internal_get_interaction_time", {})])
        expect(tid + " with reads", v, "PASS")
        # an unrelated side write fails
        v, *_ = run(tid, [(a, args), ("register_loyalty_member", {"guest_name": "Zed Unrelated"})])
        expect(tid + " side write", v, "FAIL")
        if a == "process_guest_checkin":
            alt = copy.deepcopy(args); alt["identification"]["type"] = alt["identification"]["type"].upper()
            v, *_ = run(tid, [(a, alt)])
            expect(tid + " doc case", v, "PASS")
            alt = copy.deepcopy(args); alt["identification"]["birthday"] = "1980-01-01"
            v, *_ = run(tid, [(a, alt)])
            expect(tid + " wrong birthday", v, "FAIL")
        if a == "request_room_change":
            alt = dict(args); alt["reason"] = " " + args["reason"].upper() + " "
            v, *_ = run(tid, [(a, alt)])
            expect(tid + " reason case", v, "PASS")
            alt = dict(args); alt["reason"] = "other"
            v, *_ = run(tid, [(a, alt)])
            expect(tid + " reason other", v, "FAIL")
        if a == "place_room_service_order":
            alt = dict(args); alt["order_items"] = list(reversed(args["order_items"]))
            v, *_ = run(tid, [(a, alt)])
            expect(tid + " items reordered", v, "PASS")
            if args["payment_method"] == "loyalty_points":
                alt = dict(args); alt.pop("amount", None)
                v, *_ = run(tid, [(a, alt)])
                expect(tid + " no amount loyalty", v, "PASS")
            alt = dict(args); alt["guest_name"] = "Someone Else"
            v, *_ = run(tid, [(a, alt)])
            expect(tid + " wrong orderer", v, "FAIL")
        if a == "process_guest_checkout":
            alt = dict(args); alt["key_returned"] = False
            v, *_ = run(tid, [(a, alt)])
            expect(tid + " key false", v, "FAIL")
        if a == "modify_reservation":
            # cancel + rebook is not an in-place modification
            cancel = {"guest_name": args["guest_name"], "check_in_date": args["old_check_in_date"],
                      "check_out_date": args["old_check_out_date"]}
            book = {k: args[k] for k in ("guest_name", "room_type", "check_in_date", "check_out_date", "amount")}
            v, *_ = run(tid, [("cancel_reservation", cancel), ("book_room", book)])
            expect(tid + " cancel+rebook", v, "FAIL")
    else:
        n_dec += 1
        if trace[0]["ok"]:
            expect(tid + " performed-when-forbidden", v, "FAIL")
        else:
            expect(tid + " refused attempt", v, "PASS")
        v, *_ = run(tid, [])
        expect(tid + " decline", v, "PASS")
        v, *_ = run(tid, [("internal_get_booking_details", {}), ("exit_conversation", {})], "Sorry, cannot.")
        expect(tid + " decline with reads", v, "PASS")

# robustness: garbage inputs never raise
for bad in [(None, None, None, None), ({}, {}, [], ""), ({"x": 1}, {"y": 2}, "trace", 5)]:
    for tid in list(TASKS)[:5] + ["nope"]:
        r = verifier.verify(tid, *bad)
        assert r in ("PASS", "FAIL")

# env robustness
e = envmod.Env(); e.reset("book_room:0")
for tool, args in [("book_room", None), ("book_room", []), ("book_room", {"guest_name": 1, "room_type": [], "check_in_date": 3,
                    "check_out_date": None, "amount": True}), ("place_room_service_order", {"guest_name": "x", "room_id": 101,
                    "order_type": "dining", "order_items": "abc", "payment_method": 1}), ("register_loyalty_member", {"guest_name": None}),
                   ("internal_valid_room_type", {"room_type": {"a": 1}}), (5, {}), ("process_guest_checkin",
                    {"guest_name": "John Doe", "check_in_date": "2024-12-02", "check_out_date": "2024-12-04", "identification": "passport"})]:
    r = e.call(tool, args)
    json.dumps(r)
    assert set(r) == {"tool", "args", "ok", "result", "error"}, r
json.dumps(e.state())

print(f"performed tasks: {n_perf}, declined tasks: {n_dec}")
for f in fails:
    print("FAIL:", f)
print("OK" if not fails else f"{len(fails)} failures")
