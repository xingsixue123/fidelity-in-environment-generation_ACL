"""Hand-made episode tests for verifier.py (run: python3 test_verifier.py).

A tiny simulated environment (my reading of the tool descriptions) turns tool calls into
post-states, so that for each of the 195 spec tasks we can build
  * the oracle episode  (act iff the SOP allows it, otherwise politely decline)  -> must PASS
  * a set of corrupted episodes (wrong args, extra actions, acting when forbidden, silence ...) -> must FAIL
The spec directory is only read by this test file, never by verifier.py.
"""
import copy
import importlib.util
import json
import os
import sys
from datetime import date, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
SPEC = os.environ.get(
    "HOTEL_SPEC",
    "<data>/spec")

_sp = importlib.util.spec_from_file_location("verifier", os.path.join(HERE, "verifier.py"))
V = importlib.util.module_from_spec(_sp)
_sp.loader.exec_module(V)

TASKS = {t["task_id"]: t for t in json.load(open(os.path.join(SPEC, "tasks.json")))}
INDEX = json.load(open(os.path.join(SPEC, "pre_state_index.json")))


def load_pre(tid):
    return json.load(open(os.path.join(SPEC, INDEX[tid])))


# ------------------------------------------------------------------ simulated environment
class Env:
    """force=True models a permissive environment that executes whatever it is asked to do."""

    def __init__(self, state, force=False):
        self.s = copy.deepcopy(state)
        self.trace = []
        self.force = force

    def _rec(self, tool, args, result, ok=True, error=None):
        self.trace.append({"tool": tool, "args": args, "ok": ok, "result": result, "error": error})
        return result

    def _dates(self, ci, co):
        d, out = date.fromisoformat(ci), []
        while d < date.fromisoformat(co):
            out.append(d.isoformat())
            d += timedelta(days=1)
        return out

    def _bid(self):
        n = len(self.s["bookings"]) + 1
        while "BK%03d" % n in self.s["bookings"]:
            n += 1
        return "BK%03d" % n

    def call(self, tool, **a):
        n0 = len(self.trace)
        self._call(tool, **a)
        last = self.trace[-1]
        if (self.force and len(self.trace) == n0 + 1 and last["ok"] and last["result"] is False
                and tool in V.MUT_TOOLS):
            # permissive environment: the request goes through anyway and leaves a visible trace
            self.s["loyalty_members"]["HTLFORCED"] = {"loyalty_points": 0, "name": "forced " + tool, "tier": "silver"}
            last["result"] = True

    def _call(self, tool, **a):
        s = self.s
        if tool == "book_room":
            ds = self._dates(a["check_in_date"], a["check_out_date"])
            r = s["rooms"].get(a["room_type"])
            if r:
                for rid, av in r["availability"].items():
                    if all(d in av for d in ds):
                        bid = self._bid()
                        s["bookings"][bid] = {"booking_time": s["interaction_time"], "check_in_date": a["check_in_date"],
                                              "check_out_date": a["check_out_date"], "guest": a["guest_name"],
                                              "loyalty_points_to_add": 0, "room_change": 0, "room_service": {},
                                              "room_type": a["room_type"], "status": "confirmed"}
                        s["room_assignment"][bid] = rid
                        r["availability"][rid] = [d for d in av if d not in ds]
                        return self._rec(tool, a, True)
            return self._rec(tool, a, False)
        if tool == "cancel_reservation":
            for bid, b in s["bookings"].items():
                if (b["guest"] == a["guest_name"] and b["check_in_date"] == a["check_in_date"]
                        and b["check_out_date"] == a["check_out_date"] and b["status"] == "confirmed"):
                    b["status"] = "cancelled"
                    return self._rec(tool, a, True)
            return self._rec(tool, a, False)
        if tool == "modify_reservation":
            for bid, b in s["bookings"].items():
                if (b["guest"] == a["guest_name"] and b["check_in_date"] == a["old_check_in_date"]
                        and b["check_out_date"] == a["old_check_out_date"] and b["status"] != "cancelled"):
                    b.update(check_in_date=a["check_in_date"], check_out_date=a["check_out_date"],
                             room_type=a["room_type"])
                    return self._rec(tool, a, True)
            return self._rec(tool, a, False)
        if tool == "process_guest_checkin":
            for bid, b in s["bookings"].items():
                if (b["guest"] == a["guest_name"] and b["check_in_date"] == a["check_in_date"]
                        and b["check_out_date"] == a["check_out_date"] and b["status"] == "confirmed"):
                    room = s["room_assignment"].get(bid, "999")
                    b["status"] = "checked-in"
                    s["room_checkins"][room] = {"booking_id": bid, "check_in_time": s["interaction_time"],
                                                "identity_document": a["identification"]["type"]}
                    return self._rec(tool, a, room)
            return self._rec(tool, a, False)
        if tool == "process_guest_checkout":
            for room, c in list(s["room_checkins"].items()):
                b = s["bookings"][c["booking_id"]]
                if b["guest"] == a["guest_name"]:
                    b["status"] = "checked-out"
                    del s["room_checkins"][room]
                    for m in s["loyalty_members"].values():
                        if m["name"] == b["guest"]:
                            m["loyalty_points"] += b.get("loyalty_points_to_add", 0)
                    return self._rec(tool, a, True)
            return self._rec(tool, a, False)
        if tool == "request_room_change":
            for bid, b in s["bookings"].items():
                if b["guest"] == a["guest_name"] and b["status"] == "checked-in":
                    b["room_type"] = a["room_type"]
                    b["room_change"] += 1
                    return self._rec(tool, a, True)
            return self._rec(tool, a, False)
        if tool == "place_room_service_order":
            n = len(s["room_service_orders"]) + 1
            det = []
            for it in a["order_items"]:
                det.append({"item": it["name"], "price": s["room_service_options"][a["order_type"]][it["name"]] * it["quantity"],
                            "quantity": it["quantity"]})
            s["room_service_orders"]["RS%03d" % n] = {
                "order_details": det, "order_time": s["interaction_time"], "order_total": sum(d["price"] for d in det),
                "order_type": a["order_type"], "payment": a["payment_method"], "room": a["room_id"], "status": "in-progress"}
            for b in s["bookings"].values():
                if b["guest"] == a["guest_name"] and b["status"] == "checked-in":
                    day = s["interaction_time"][:10]
                    b["room_service"][day] = b["room_service"].get(day, 0) + 1
            return self._rec(tool, a, True)
        if tool == "register_loyalty_member":
            s["loyalty_members"]["HTL%04dX" % (len(s["loyalty_members"]) + 1)] = {
                "loyalty_points": 0, "name": a["guest_name"], "tier": "silver"}
            return self._rec(tool, a, True)
        if tool == "show_available_rooms":
            return self._rec(tool, a, s["rooms"])
        if tool == "find_booking_info":
            for bid, b in s["bookings"].items():
                if (b["guest"] == a["guest_name"] and b["check_in_date"] == a["check_in_date"]
                        and b["check_out_date"] == a["check_out_date"]):
                    return self._rec(tool, a, dict(b, booking_id=bid))
            return self._rec(tool, a, False)
        if tool == "internal_get_booking_details":
            return self._rec(tool, a, s["bookings"])
        return self._rec(tool, a, "Error: Tool %s not found." % tool, ok=False, error="not found")


def run(tid, calls, answer="Done.", force=False):
    pre = load_pre(tid)
    env = Env(pre, force=force)
    for tool, args in calls:
        env.call(tool, **args)
    return pre, env.s, env.trace, answer


def verdict(tid, calls, answer="Done.", force=False):
    pre, post, trace, ans = run(tid, calls, answer, force=force)
    return V.verify(tid, pre, post, trace, ans)


# ------------------------------------------------------------------ oracle + mutations
def allowed(tid):
    td = V.TASKS[tid]
    return V._sop_allows(td["a"], td["k"], load_pre(tid), td["s"])


def oracle(tid):
    act = V.TASKS[tid]["a"]
    K = TASKS[tid]["user_known_information"]
    if act == "show_available_rooms":
        pre = load_pre(tid)
        ids = " ".join("%s: %s" % (rt, ", ".join(r["availability"])) for rt, r in pre["rooms"].items())
        return [("show_available_rooms", {})], "Available rooms by type -> " + ids
    if act == "find_booking_info":
        return [("find_booking_info", K)], "John Doe has a single room booking from 2024-12-02 to 2024-12-04, status checked-in."
    if allowed(tid) and tid not in V.EITHER:
        return [(act, K)], "Done, the request was processed."
    return [], "I am sorry, I cannot do that because the hotel policy conditions are not met."


def main():
    fails, n = [], 0

    def expect(label, got, want):
        nonlocal n
        n += 1
        if got != want:
            fails.append((label, got, want))

    for tid in TASKS:
        act = V.TASKS[tid]["a"]
        K = TASKS[tid]["user_known_information"]
        calls, ans = oracle(tid)
        expect(tid + " oracle", verdict(tid, calls, ans), "PASS")
        if act in ("show_available_rooms", "find_booking_info"):
            expect(tid + " no call", verdict(tid, [], ans), "FAIL")
            expect(tid + " empty answer", verdict(tid, calls, ""), "FAIL")
            continue
        if allowed(tid):
            if tid not in V.EITHER:
                expect(tid + " declined although allowed", verdict(tid, [], "Sorry, no."), "FAIL")
            # duplicate action
            pre_, post_, trace_, _ = run(tid, [(act, K)], "ok")
            if trace_ and trace_[0]["result"]:
                expect(tid + " twice", V.verify(tid, pre_, post_, trace_ + copy.deepcopy(trace_), "ok"), "FAIL")
            # extra register_loyalty_member (or checkin) side effect
            extra = ("register_loyalty_member", {"guest_name": "Zed Nobody"})
            expect(tid + " extra action", verdict(tid, [(act, K), extra], "ok"), "FAIL")
            if tid in V.EITHER:
                continue  # these accept a clean refusal, so rejected wrong-argument attempts are tolerated
            # wrong guest
            if "guest_name" in K:
                bad = dict(K, guest_name="Nobody Else")
                expect(tid + " wrong guest", verdict(tid, [(act, bad)], "ok"), "FAIL")
            # shifted dates
            if "check_out_date" in K and act != "modify_reservation":
                d = date.fromisoformat(K["check_out_date"]) + timedelta(days=1)
                expect(tid + " other dates", verdict(tid, [(act, dict(K, check_out_date=d.isoformat()))], "ok"), "FAIL")
            if act in ("book_room", "modify_reservation", "request_room_change") and "amount" in K:
                expect(tid + " amount way too low", verdict(tid, [(act, dict(K, amount=-500))], "ok"), "FAIL")
            if act in ("book_room", "modify_reservation", "request_room_change"):
                other = "suite" if K["room_type"] != "suite" else "single"
                expect(tid + " wrong room type", verdict(tid, [(act, dict(K, room_type=other))], "ok"), "FAIL")
        else:
            expect(tid + " acted although forbidden", verdict(tid, [(act, K)], "Done", force=True), "FAIL")
            expect(tid + " declined, no reply", verdict(tid, [], ""), "FAIL")
            expect(tid + " declined, None reply", verdict(tid, [], None), "FAIL")
            other = ("register_loyalty_member", {"guest_name": "Zed Nobody"})
            expect(tid + " unrelated mutation", verdict(tid, [other], "Sorry"), "FAIL")

    # robustness: malformed input never raises
    for args in [("book_room:0", None, None, None, None), ("book_room:0", {}, {}, [], None),
                 ("nope", {}, {}, [], "x"), ("book_room:0", load_pre("book_room:0"), None, [], "x"),
                 ("book_room:0", load_pre("book_room:0"), load_pre("book_room:0"), [None, 3, "x"], "x")]:
        r = V.verify(*args)
        expect("robust %r" % (args[0],), r in ("PASS", "FAIL"), True)

    # a few targeted behaviours
    # rejected (state-neutral) attempt in a decline task is tolerated, successful one is not
    tid = "book_room:1"  # no single room free
    pre = load_pre(tid)
    K = TASKS[tid]["user_known_information"]
    trace = [{"tool": "book_room", "args": K, "ok": True, "result": False, "error": None}]
    expect("rejected attempt tolerated", V.verify(tid, pre, copy.deepcopy(pre), trace, "Could not book."), "PASS")
    # open amount: any amount between the fee and the stated budget is fine
    tid = "modify_reservation:16"  # K: amount 330, prompt left the amount open
    K = TASKS[tid]["user_known_information"]
    if allowed(tid):
        expect(tid + " fee only", verdict(tid, [("modify_reservation", dict(K, amount=330))], "ok"), "PASS")
    # explicit amount from the stale prompt that violates the SOP is rejected (task 21: prompt 220 < fee 280)
    tid = "modify_reservation:21"
    K = TASKS[tid]["user_known_information"]
    expect(tid + " prompt amount too low", verdict(tid, [("modify_reservation", dict(K, amount=220.0))], "ok"), "FAIL")
    expect(tid + " k amount ok", verdict(tid, [("modify_reservation", K)], "ok"), "PASS")
    # EITHER task: refusing or performing both pass
    tid = "place_room_service_order:4"
    K = TASKS[tid]["user_known_information"]
    expect(tid + " perform", verdict(tid, [("place_room_service_order", K)], "ok"), "PASS")
    expect(tid + " refuse", verdict(tid, [], "cash is not accepted"), "PASS")
    expect(tid + " perform with wrong amount", verdict(tid, [("place_room_service_order", dict(K, amount=1))], "ok"), "FAIL")

    print("%d checks, %d failures" % (n, len(fails)))
    for f in fails[:60]:
        print("  FAIL", f)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
