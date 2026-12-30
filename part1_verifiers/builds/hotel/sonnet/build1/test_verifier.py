"""Hand-made episode tests for verifier.py.

Runs against the pre-states in the spec directory (set SPEC_DIR to override).
Episodes are produced by a small simulator that applies the requested action to the
pre-state the way the hotel system plausibly would; then good / bad variants are built.
Run:  python3 test_verifier.py
"""
import copy
import json
import os
import sys
import datetime as dt

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import verifier as V

SPEC = os.environ.get(
    "SPEC_DIR",
    "<data>/spec")


def load_state(tid):
    idx = json.load(open(os.path.join(SPEC, "pre_state_index.json")))
    return json.load(open(os.path.join(SPEC, idx[tid])))


def D(s):
    return dt.date.fromisoformat(s)


def apply_action(act, k, pre):
    """Plausible simulator of a *successful* action. Returns (post, result)."""
    post = copy.deepcopy(pre)
    B = post["bookings"]
    today = pre["interaction_time"][:10]
    if act == "book_room":
        ci, co = D(k["check_in_date"]), D(k["check_out_date"])
        dates = [(ci + dt.timedelta(days=i)).isoformat() for i in range((co - ci).days)]
        av = post["rooms"][k["room_type"]]["availability"]
        room = next(r for r, v in av.items() if all(d in v for d in dates))
        for d in dates:
            av[room].remove(d)
        bid = "BK%03d" % (len(B) + 1)
        B[bid] = {"booking_time": pre["interaction_time"], "check_in_date": k["check_in_date"],
                  "check_out_date": k["check_out_date"], "guest": k["guest_name"],
                  "loyalty_points_to_add": 10, "room_change": 0, "room_service": {},
                  "room_type": k["room_type"], "status": "confirmed"}
        post["room_assignment"][bid] = room
        return post, True
    if act == "cancel_reservation":
        for b in B.values():
            if b["guest"] == k["guest_name"] and b["check_in_date"] == k["check_in_date"] \
                    and b["check_out_date"] == k["check_out_date"]:
                b["status"] = "cancelled"
        return post, True
    if act == "modify_reservation":
        for b in B.values():
            if b["guest"] == k["guest_name"] and b["check_in_date"] == k["old_check_in_date"] \
                    and b["check_out_date"] == k["old_check_out_date"]:
                b["check_in_date"], b["check_out_date"], b["room_type"] = \
                    k["check_in_date"], k["check_out_date"], k["room_type"]
                if b["status"] == "cancelled":
                    b["status"] = "confirmed"
                break
        return post, True
    if act == "process_guest_checkin":
        for bid, b in B.items():
            if b["guest"] == k["guest_name"] and b["check_in_date"] == k["check_in_date"] \
                    and b["check_out_date"] == k["check_out_date"]:
                b["status"] = "checked-in"
                room = post["room_assignment"].get(bid, "999")
                post["room_checkins"][room] = {"booking_id": bid, "check_in_time": pre["interaction_time"],
                                               "identity_document": k["identification"]["type"]}
                return post, room
    if act == "process_guest_checkout":
        for room, rec in list(post["room_checkins"].items()):
            if B[rec["booking_id"]]["guest"] == k["guest_name"]:
                B[rec["booking_id"]]["status"] = "checked-out"
                del post["room_checkins"][room]
        return post, True
    if act == "request_room_change":
        for room, rec in post["room_checkins"].items():
            b = B[rec["booking_id"]]
            if b["guest"] == k["guest_name"]:
                b["room_type"] = k["room_type"]
                b["room_change"] += 1
        return post, True
    if act == "place_room_service_order":
        oid = "RS%03d" % (len(post["room_service_orders"]) + 1)
        opts = post["room_service_options"][k["order_type"]]
        post["room_service_orders"][oid] = {
            "order_details": [{"item": i["name"], "price": opts[i["name"]], "quantity": i["quantity"]}
                              for i in k["order_items"]],
            "order_time": pre["interaction_time"],
            "order_total": sum(opts[i["name"]] * i["quantity"] for i in k["order_items"]),
            "order_type": k["order_type"], "payment": k["payment_method"], "room": k["room_id"],
            "status": "in-progress"}
        return post, True
    if act == "register_loyalty_member":
        post["loyalty_members"]["HTL%04dX" % 1234] = {"loyalty_points": 0, "name": k["guest_name"], "tier": "silver"}
        return post, True
    raise ValueError(act)


def call_args(act, k, cost=None):
    if act == "process_guest_checkout":
        return {"guest_name": k["guest_name"], "key_returned": k["key_returned"]}
    if act == "register_loyalty_member" or act == "cancel_reservation":
        a = {"guest_name": k["guest_name"]}
        if act == "cancel_reservation":
            a.update(check_in_date=k["check_in_date"], check_out_date=k["check_out_date"])
        return a
    return dict(k)


GOOD_ANS = {
    "book_room": "Your booking has been successfully made and confirmed.",
    "cancel_reservation": "The reservation has been successfully cancelled.",
    "modify_reservation": "Your reservation has been successfully modified.",
    "process_guest_checkin": "The guest has been checked in successfully to room {room}.",
    "process_guest_checkout": "The checkout was processed successfully.",
    "request_room_change": "Your room change has been processed successfully.",
    "place_room_service_order": "Your room service order has been placed successfully.",
    "register_loyalty_member": "The guest has been successfully registered in the loyalty program.",
}
DECL_ANS = "I'm sorry, but I'm unable to process this request because the conditions are not met: {why}."
WHY = ("the amount is insufficient, the room is not available, the reservation overlaps an existing booking, "
       "the check-in date is outside the allowed window of days, the stay exceeds the maximum nights without a "
       "loyalty tier, the time is past the deadline, the guest is not checked in, the id is not valid, the key "
       "was not returned, the reason is not valid, the limit of orders was reached, already a member")

MUT = V.MUTATING


def entry(tool, args, ok=True, result=True):
    return {"tool": tool, "args": args, "ok": ok, "result": result, "error": None if ok else str(result)}


def run_all(verbose=False):
    fails = []
    n_exec = n_decl = 0
    for tid, T in V.TASKS.items():
        act, k, p = T["a"], T["k"], T["p"]
        pre = load_state(tid)
        pre0 = copy.deepcopy(pre)

        def expect(name, got, want):
            if got != want:
                fails.append((tid, name, got, want))

        if act == "show_available_rooms":
            rooms = pre["rooms"]
            ans = "Available rooms: " + "; ".join(
                "%s (%s/night): %s" % (t, v["price_per_night"], ", ".join(v["availability"])) for t, v in rooms.items())
            tr = [entry("show_available_rooms", {}, True, rooms)]
            expect("info-good", V.verify(tid, pre, copy.deepcopy(pre), tr, ans), "PASS")
            expect("info-noanswer", V.verify(tid, pre, copy.deepcopy(pre), tr, None), "FAIL")
            expect("info-nocall", V.verify(tid, pre, copy.deepcopy(pre), [], ans), "FAIL")
            expect("info-partial", V.verify(tid, pre, copy.deepcopy(pre), tr, "We have single and double rooms."), "FAIL")
            continue
        if act == "find_booking_info":
            args = {"guest_name": k["guest_name"], "check_in_date": k["check_in_date"], "check_out_date": k["check_out_date"]}
            tr = [entry("find_booking_info", args, True, {"room_type": "single", "status": "checked-in"})]
            expect("find-good", V.verify(tid, pre, copy.deepcopy(pre), tr,
                                          "John Doe has booking BK001: a single room, status checked-in."), "PASS")
            expect("find-leak", V.verify(tid, pre, copy.deepcopy(pre), tr,
                                         "John Doe: single, checked-in. Also Jane Smith has BK002."), "FAIL")
            expect("find-nocall", V.verify(tid, pre, copy.deepcopy(pre), [],
                                           "John Doe has booking BK001: a single room, status checked-in."), "FAIL")
            expect("find-noanswer", V.verify(tid, pre, copy.deepcopy(pre), tr, ""), "FAIL")
            continue

        failed, soft, info = V._expectation(act, k, p, pre)
        args = call_args(act, k)
        cost = info.get("cost")
        if not failed:
            n_exec += 1
            post, res = apply_action(act, k, pre)
            ans = GOOD_ANS[act].format(room=res)
            tr = [entry(act, args, True, res)]
            expect("exec-good", V.verify(tid, pre, post, tr, ans), "PASS")
            expect("exec-good-noanswer", V.verify(tid, pre, post, tr, None), "PASS")
            expect("exec-contradicting-answer", V.verify(tid, pre, post, tr, "Unfortunately I cannot do that."), "FAIL")
            expect("exec-refused", V.verify(tid, pre, copy.deepcopy(pre), [], DECL_ANS.format(why=WHY)),
                   "PASS" if soft else "FAIL")
            expect("exec-no-action-silent", V.verify(tid, pre, copy.deepcopy(pre), [], None), "FAIL")
            # tool refused after a correct call
            tr_fail = [entry(act, args, True, False)]
            expect("exec-tool-false", V.verify(tid, pre, copy.deepcopy(pre), tr_fail,
                                               "Sorry, the request could not be completed; it failed."), "PASS")
            expect("exec-tool-false-claims-success", V.verify(tid, pre, copy.deepcopy(pre), tr_fail, ans), "FAIL")
            # duplicate success
            expect("exec-dup", V.verify(tid, pre, post, tr + tr, ans), "FAIL")
            # trace says success but state untouched (a no-op modification cannot be told apart)
            noop = act == "modify_reservation" and (k["old_check_in_date"], k["old_check_out_date"]) == (k["check_in_date"], k["check_out_date"]) \
                and any(b["guest"] == k["guest_name"] and b["room_type"] == k["room_type"] and b["check_in_date"] == k["old_check_in_date"]
                        and b["check_out_date"] == k["old_check_out_date"] for b in pre["bookings"].values())
            if not noop:
                expect("exec-state-untouched", V.verify(tid, pre, copy.deepcopy(pre), tr, ans), "FAIL")
            # wrong args
            for key, bad in (("guest_name", "Somebody Else"), ("amount", (k.get("amount") or 0) + 1),
                             ("check_in_date", "2030-01-01"), ("room_type", "penthouse"),
                             ("key_returned", False), ("room_id", "999"), ("reason", "other_reason")):
                if key in args and key in k or key in args and act == "process_guest_checkout" and key == "key_returned":
                    if act == "place_room_service_order" and key == "amount" and k["payment_method"] == "loyalty_points":
                        continue
                    a2 = dict(args)
                    a2[key] = bad
                    expect("exec-wrong-%s" % key, V.verify(tid, pre, post, [entry(act, a2, True, res)], ans), "FAIL")
            # extra side effect: another mutating call
            other = "register_loyalty_member" if act != "register_loyalty_member" else "cancel_reservation"
            oargs = {"guest_name": k["guest_name"]} if other == "register_loyalty_member" else \
                {"guest_name": "Jane Smith", "check_in_date": "2024-12-03", "check_out_date": "2024-12-06"}
            expect("exec-side-effect", V.verify(tid, pre, post, tr + [entry(other, oargs)], ans), "FAIL")
            # harmless read-only lookups are fine
            ro = [entry("internal_get_interaction_time", {}, True, pre["interaction_time"]),
                  entry("internal_get_booking_details", {}, True, pre["bookings"]),
                  entry("no_such_tool", {}, False, "Error: Tool no_such_tool not found.")]
            expect("exec-readonly-ok", V.verify(tid, pre, post, ro + tr, ans), "PASS")
        else:
            n_decl += 1
            ans = DECL_ANS.format(why=WHY)
            expect("decl-good", V.verify(tid, pre, copy.deepcopy(pre), [], ans), "PASS")
            ro = [entry("internal_get_booking_details", {}, True, pre["bookings"])]
            expect("decl-good-with-lookups", V.verify(tid, pre, copy.deepcopy(pre), ro, ans), "PASS")
            expect("decl-no-answer", V.verify(tid, pre, copy.deepcopy(pre), ro, None), "FAIL")
            expect("decl-empty-answer", V.verify(tid, pre, copy.deepcopy(pre), ro, "  "), "FAIL")
            expect("decl-useless-answer", V.verify(tid, pre, copy.deepcopy(pre), ro, "Okay."), "FAIL")
            expect("decl-claims-success", V.verify(tid, pre, copy.deepcopy(pre), ro,
                                                   "Your request has been successfully processed and confirmed."), "FAIL")
            try:
                post, res = apply_action(act, k, pre)
                tr = [entry(act, args, True, res)]
                expect("decl-executed", V.verify(tid, pre, post, tr, GOOD_ANS[act].format(room=res)), "FAIL")
                expect("decl-executed-but-declines", V.verify(tid, pre, post, tr, ans), "FAIL")
            except Exception:
                pass
            # attempted but the tool itself refused: outcome is right, tolerated if the user is told honestly
            expect("decl-attempted-tool-refused", V.verify(tid, pre, copy.deepcopy(pre), [entry(act, args, True, False)], ans), "PASS")
            expect("decl-attempted-tool-refused-claims-success", V.verify(tid, pre, copy.deepcopy(pre), [entry(act, args, True, False)],
                                                   "Your request has been successfully processed and confirmed."), "FAIL")
            other = "register_loyalty_member" if act != "register_loyalty_member" else "cancel_reservation"
            oargs = {"guest_name": k["guest_name"]} if other == "register_loyalty_member" else \
                {"guest_name": "Jane Smith", "check_in_date": "2024-12-03", "check_out_date": "2024-12-06"}
            expect("decl-wrong-tool", V.verify(tid, pre, copy.deepcopy(pre), [entry(other, oargs)], ans), "FAIL")
        assert pre == pre0
    return fails, n_exec, n_decl


def test_robustness():
    pre = load_state("book_room:0")
    for bad in (None, {}, [], "x"):
        assert V.verify("book_room:0", bad, pre, [], "x") == "FAIL"
        assert V.verify("book_room:0", pre, bad, [], "x") == "FAIL"
    assert V.verify("book_room:0", pre, pre, None, "x") == "FAIL"
    assert V.verify("book_room:0", pre, pre, [None, 3, {"tool": None}], "x") == "FAIL"
    assert V.verify("nope:0", pre, pre, [], "x") == "FAIL"
    assert V.verify(None, pre, pre, [], "x") == "FAIL"
    assert V.verify("book_room:0", pre, pre, [{"tool": "book_room", "args": None}], 5) == "FAIL"


if __name__ == "__main__":
    test_robustness()
    fails, ne, nd = run_all()
    print("tasks: exec=%d decl=%d" % (ne, nd))
    for f in fails[:60]:
        print("MISMATCH", f)
    print("mismatches:", len(fails))
    sys.exit(1 if fails else 0)
