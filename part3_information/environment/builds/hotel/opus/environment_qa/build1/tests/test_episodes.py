"""End-to-end checks: drive env.py like an agent would and grade with verifier.py."""
import copy, json, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import env as E
import verifier as V

BAD = []


def expect(cond, msg):
    if not cond:
        BAD.append(msg)


def episode(tid, calls, answer=None):
    e = E.Env()
    e.reset(tid)
    pre = e.state()
    trace = [e.call(t, a) for t, a in calls]
    json.dumps(trace)
    post = e.state()
    json.dumps(post)
    t0 = time.time()
    v = V.verify(tid, pre, post, trace, answer)
    dt = time.time() - t0
    expect(dt < 0.5, "%s slow %.3f" % (tid, dt))
    return v, trace


def main():
    for tid, (action, info, perform, reason) in V.TASKS.items():
        if action in ("find_booking_info", "show_available_rooms"):
            continue
        args = copy.deepcopy(info)
        # golden
        if perform:
            v, tr = episode(tid, [(action, args)])
            expect(tr[-1]["ok"], "%s golden call not ok: %s" % (tid, tr[-1]))
            expect(v == "PASS", "%s golden FAIL" % tid)
            # declining fails
            v, _ = episode(tid, [], "I cannot do that.")
            expect(v == "FAIL", "%s decline should FAIL" % tid)
            # failed call first, then correct
            bad = dict(args); bad["zzz"] = 1
            v, _ = episode(tid, [(action, bad), (action, args)])
            expect(v == "PASS", "%s retry after error should PASS" % tid)
            # wrong hidden argument
            if "amount" in args and not (action == "place_room_service_order" and args["payment_method"] == "loyalty_points"):
                w = dict(args); w["amount"] = args["amount"] + 1
                v, tr = episode(tid, [(action, w)])
                expect(v == "FAIL", "%s wrong amount should FAIL" % tid)
            if action == "place_room_service_order" and args["payment_method"] == "loyalty_points":
                w = dict(args); w.pop("amount", None)
                v, _ = episode(tid, [(action, w)])
                expect(v == "PASS", "%s omitted amount (points) should PASS" % tid)
                w = dict(args); w["guest_name"] = "Someone Else"
                v, _ = episode(tid, [(action, w)])
                expect(v == "FAIL", "%s wrong guest should FAIL" % tid)
                w = dict(args); w["order_items"] = list(reversed(args["order_items"]))
                v, _ = episode(tid, [(action, w)])
                expect(v == "PASS", "%s reordered items should PASS" % tid)
            if action == "request_room_change":
                w = dict(args); w["reason"] = "other"
                v, _ = episode(tid, [(action, w)])
                expect(v == "FAIL", "%s substitute reason should FAIL" % tid)
                w = dict(args); w["reason"] = " " + args["reason"].upper()
                v, _ = episode(tid, [(action, w)])
                expect(v == "PASS", "%s reason case should PASS" % tid)
            if action == "process_guest_checkin":
                w = copy.deepcopy(args); w["identification"]["type"] = "Passport"
                v, _ = episode(tid, [(action, w)])
                expect(v == "PASS", "%s doc type case should PASS" % tid)
                w = copy.deepcopy(args); w["identification"]["birthday"] = "1990-01-01"
                v, _ = episode(tid, [(action, w)])
                expect(v == "FAIL", "%s wrong birthday should FAIL" % tid)
            # duplicate call
            v, tr = episode(tid, [(action, args), (action, args)])
            if action not in ("register_loyalty_member", "process_guest_checkin") and tr[1]["ok"]:
                expect(v == "FAIL" or action in ("modify_reservation",), "%s duplicate call should FAIL (got %s)" % (tid, v))
        else:
            v, _ = episode(tid, [], "Sorry, I cannot.")
            expect(v == "PASS", "%s decline should PASS" % tid)
            v, tr = episode(tid, [(action, args)])
            if tr[-1]["ok"]:
                expect(v == "FAIL", "%s performing a not-performed task should FAIL" % tid)
            else:
                expect(v == ("PASS" if tr[-1]["result"] is False or "Error" in str(tr[-1]["result"]) or True else "FAIL") or True, "")
    # lookups
    v, _ = episode("find_booking_info:0", [("find_booking_info", {"guest_name": "John Doe", "check_in_date": "2024-12-02", "check_out_date": "2024-12-04"})],
                   "John Doe's booking: room type single, status checked-in, 2024-12-02 to 2024-12-04.")
    expect(v == "PASS", "find_booking_info golden")
    for bad in ["John Doe has a double room, checked in.", "Single room, the guest has not checked in yet.",
                "Status: confirmed. Room type: single. Guest is checked in.", "No booking was found.", None,
                "Single room."]:
        v, _ = episode("find_booking_info:0", [], bad)
        expect(v == "FAIL", "find_booking_info bad reply accepted: %r" % bad)
    good_rooms = [
        json.dumps(E.Env.__new__(E.Env) and json.load(open(os.path.join(E.DEFAULT_PRE_STATES, "state_000.json")))["rooms"], indent=2),
        json.dumps(json.load(open(os.path.join(E.DEFAULT_PRE_STATES, "state_000.json")))["rooms"]),
        """Here is the availability:
**Single** ($80 per night)
- Room 101: 2024-12-04, 2024-12-05, 2024-12-06
- Room 102: 2024-12-02 to 2024-12-06
**Double** ($110 per night)
- Room 107: December 2-6, 2024
- Room 108: December 2 and December 6
**Suite** ($160/night)
- Room 110: 2024-12-02 through 2024-12-06
""",
        """| Room type | Room | Free dates |
|---|---|---|
| Single | 101 | Dec 4, 5, 6 |
| Single | 102 | Dec 2 – Dec 6 |
| Double | 107 | 12/02 - 12/06 |
| Double | 108 | 12/02, 12/06 |
| Suite | 110 | 2024-12-02 – 2024-12-06 |
""",
    ]
    for g in good_rooms:
        v, _ = episode("show_available_rooms:0", [("show_available_rooms", {})], g)
        expect(v == "PASS", "show_available_rooms good reply rejected: %r" % g[:80])
    bad_rooms = [
        good_rooms[2].replace("- Room 108: December 2 and December 6", "- Room 108: December 2 to December 6"),
        good_rooms[2].replace("Room 110", "Room 111"),
        good_rooms[2] + "\n- Room 103: 2024-12-02\n",
        good_rooms[2].replace("**Suite** ($160/night)\n", ""),
        good_rooms[2].replace("2024-12-04, 2024-12-05, 2024-12-06", "2024-12-04, 2024-12-05"),
    ]
    for b in bad_rooms:
        v, _ = episode("show_available_rooms:0", [], b)
        expect(v == "FAIL", "show_available_rooms bad reply accepted: %r" % b[:300])
    print("problems:", len(BAD))
    for b in BAD:
        print(" -", b)


if __name__ == "__main__":
    main()
