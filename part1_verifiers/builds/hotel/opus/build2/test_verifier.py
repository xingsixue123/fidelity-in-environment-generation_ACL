"""Hand-made / simulated episodes for verifier.py.

Run:  python3 test_verifier.py [path/to/spec_level0]

A small mock of the hotel system (my guess at the tool semantics; the verifier does not depend on
its details) is used to produce post-states and traces for several scripted agents:
  good        verifies every condition with tools, acts iff the SOP allows it    -> PASS everywhere
  reckless    performs the action immediately, no verification                     -> FAIL nearly everywhere
  verify_all  verifies, then always performs the action                            -> PASS iff action allowed
  refuse_all  verifies, then always declines                                       -> PASS iff action forbidden
  blind_no    declines without any tool call                                       -> FAIL except user-data-only refusals
  wrong_args  verifies, performs with a wrong date / name                          -> FAIL
  side_eff    good + an unrequested loyalty registration / booking                 -> FAIL
  double      performs the allowed action twice                                    -> FAIL
"""
import copy
import datetime as dt
import json
import os
import sys
import time

import verifier

SPEC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "spec_level0")


# ---------------------------------------------------------------------------
# mock environment
# ---------------------------------------------------------------------------

def _dates(ci, co):
    d, e, out = dt.date.fromisoformat(ci), dt.date.fromisoformat(co), []
    while d < e:
        out.append(d.isoformat())
        d += dt.timedelta(days=1)
    return out


class Env:
    def __init__(self, state):
        self.s = copy.deepcopy(state)
        self.trace = []

    def now(self):
        return dt.datetime.fromisoformat(self.s["interaction_time"])

    def call(self, tool, **args):
        fn = getattr(self, "t_" + tool, None)
        if fn is None:
            msg = "Error: Tool %s not found." % tool
            self.trace.append({"tool": tool, "args": args, "ok": False, "result": msg, "error": msg})
            return None
        try:
            res = fn(**args)
            self.trace.append({"tool": tool, "args": args, "ok": True, "result": copy.deepcopy(res), "error": None})
            return res
        except Exception as e:  # noqa
            msg = "Error: %s" % e
            self.trace.append({"tool": tool, "args": args, "ok": False, "result": msg, "error": msg})
            return None

    # read-only
    def t_show_available_rooms(self):
        return self.s["rooms"]

    def t_show_room_change_options(self):
        return self.s["valid_room_change_reasons"]

    def t_find_booking_info(self, guest_name, check_in_date, check_out_date):
        for k, b in self.s["bookings"].items():
            if b["guest"] == guest_name and b["check_in_date"] == check_in_date and b["check_out_date"] == check_out_date:
                return dict(b, booking_id=k)
        return {}

    def t_internal_get_room_checkin_details(self):
        return self.s["room_checkins"]

    def t_internal_get_booking_details(self):
        return self.s["bookings"]

    def t_internal_get_loyalty_member_info(self, guest_name):
        for k, m in self.s["loyalty_members"].items():
            if m["name"] == guest_name:
                return {k: m}
        return {}

    def t_internal_get_interaction_time(self):
        return self.s["interaction_time"]

    def t_internal_get_room_service_order_details(self):
        return self.s["room_service_orders"]

    def t_internal_get_room_assignment(self):
        return self.s["room_assignment"]

    def t_internal_compute_room_service_order_fee(self, order_type, order_items):
        menu = self.s["room_service_options"][order_type]
        return sum(menu[i["name"]] * i["quantity"] for i in order_items)

    def t_internal_valid_room_type(self, room_type):
        return room_type in self.s["rooms"]

    def t_internal_is_loyalty_member(self, guest_name):
        return any(m["name"] == guest_name for m in self.s["loyalty_members"].values())

    def t_internal_valid_room_change_reason(self, reason):
        return reason in self.s["valid_room_change_reasons"]

    def t_internal_valid_room_service_payment_method(self, payment_method):
        return payment_method in self.s["room_service_payment_method"]

    # mutating
    def _new_id(self, prefix, coll):
        n = len(coll) + 1
        while "%s%03d" % (prefix, n) in coll:
            n += 1
        return "%s%03d" % (prefix, n)

    def _free_room(self, rt, ci, co):
        need = _dates(ci, co)
        for rid, av in self.s["rooms"].get(rt, {}).get("availability", {}).items():
            if all(d in av for d in need):
                return rid
        return None

    def _take(self, rt, rid, ds):
        av = self.s["rooms"][rt]["availability"][rid]
        self.s["rooms"][rt]["availability"][rid] = [d for d in av if d not in ds]

    def _give(self, rt, rid, ds):
        av = self.s["rooms"][rt]["availability"].setdefault(rid, [])
        self.s["rooms"][rt]["availability"][rid] = sorted(set(av) | set(ds))

    def t_book_room(self, guest_name, room_type, check_in_date, check_out_date, amount):
        rid = self._free_room(room_type, check_in_date, check_out_date)
        if rid is None:
            return False
        bk = self._new_id("BK", self.s["bookings"])
        self.s["bookings"][bk] = {"booking_time": self.s["interaction_time"], "check_in_date": check_in_date,
                                  "check_out_date": check_out_date, "guest": guest_name,
                                  "loyalty_points_to_add": int(amount // 10), "room_change": 0, "room_service": {},
                                  "room_type": room_type, "status": "confirmed"}
        self.s["room_assignment"][bk] = rid
        self._take(room_type, rid, _dates(check_in_date, check_out_date))
        return True

    def t_cancel_reservation(self, guest_name, check_in_date, check_out_date):
        for k, b in self.s["bookings"].items():
            if b["guest"] == guest_name and b["check_in_date"] == check_in_date and b["check_out_date"] == check_out_date \
                    and b["status"] == "confirmed":
                b["status"] = "cancelled"
                rid = self.s["room_assignment"].pop(k, None)
                if rid:
                    self._give(b["room_type"], rid, _dates(check_in_date, check_out_date))
                return True
        return False

    def t_modify_reservation(self, guest_name, old_check_in_date, old_check_out_date, check_in_date, check_out_date,
                             room_type, amount):
        for k, b in self.s["bookings"].items():
            if b["guest"] == guest_name and b["check_in_date"] == old_check_in_date and b["check_out_date"] == old_check_out_date:
                old_rid = self.s["room_assignment"].get(k)
                if old_rid:
                    self._give(b["room_type"], old_rid, _dates(old_check_in_date, old_check_out_date))
                rid = self._free_room(room_type, check_in_date, check_out_date)
                if rid is None:
                    if old_rid:
                        self._take(b["room_type"], old_rid, _dates(old_check_in_date, old_check_out_date))
                    return False
                self._take(room_type, rid, _dates(check_in_date, check_out_date))
                b.update(check_in_date=check_in_date, check_out_date=check_out_date, room_type=room_type)
                self.s["room_assignment"][k] = rid
                return True
        return False

    def t_process_guest_checkin(self, guest_name, check_in_date, check_out_date, identification):
        for k, b in self.s["bookings"].items():
            if b["guest"] == guest_name and b["check_in_date"] == check_in_date and b["check_out_date"] == check_out_date \
                    and b["status"] == "confirmed":
                rid = self.s["room_assignment"][k]
                b["status"] = "checked-in"
                self.s["room_checkins"][rid] = {"booking_id": k, "check_in_time": self.s["interaction_time"],
                                                "identity_document": identification["type"]}
                return rid
        return False

    def t_process_guest_checkout(self, guest_name, key_returned):
        for rid, c in list(self.s["room_checkins"].items()):
            b = self.s["bookings"][c["booking_id"]]
            if b["guest"] == guest_name:
                del self.s["room_checkins"][rid]
                b["status"] = "checked-out"
                for m in self.s["loyalty_members"].values():
                    if m["name"] == guest_name:
                        m["loyalty_points"] += b["loyalty_points_to_add"]
                return True
        return False

    def t_request_room_change(self, guest_name, amount, reason, room_type):
        for rid, c in list(self.s["room_checkins"].items()):
            bk = c["booking_id"]
            b = self.s["bookings"][bk]
            if b["guest"] == guest_name:
                if room_type not in self.s["rooms"]:
                    return False
                today = self.now().date().isoformat()
                rem = _dates(today, b["check_out_date"])
                new = self._free_room(room_type, today, b["check_out_date"])
                if new is None:
                    return False
                self._give(b["room_type"], rid, rem)
                self._take(room_type, new, rem)
                b["room_type"] = room_type
                b["room_change"] += 1
                self.s["room_assignment"][bk] = new
                self.s["room_checkins"][new] = self.s["room_checkins"].pop(rid)
                return True
        return False

    def t_place_room_service_order(self, guest_name, room_id, order_type, order_items, payment_method, amount=None):
        if payment_method not in self.s["room_service_payment_method"]:
            return False
        menu = self.s["room_service_options"][order_type]
        total = sum(menu[i["name"]] * i["quantity"] for i in order_items)
        ok = self.s["room_checkins"].get(room_id)
        if not ok:
            return False
        b = self.s["bookings"][ok["booking_id"]]
        oid = self._new_id("RS", self.s["room_service_orders"])
        self.s["room_service_orders"][oid] = {
            "order_details": [{"item": i["name"], "price": menu[i["name"]], "quantity": i["quantity"]} for i in order_items],
            "order_time": self.s["interaction_time"], "order_total": total, "order_type": order_type,
            "payment": payment_method, "room": room_id, "status": "in-progress"}
        today = self.now().date().isoformat()
        b["room_service"][today] = b["room_service"].get(today, 0) + 1
        if payment_method == "loyalty_points":
            for m in self.s["loyalty_members"].values():
                if m["name"] == guest_name:
                    m["loyalty_points"] -= total * 10
        return True

    def t_register_loyalty_member(self, guest_name):
        if any(m["name"] == guest_name for m in self.s["loyalty_members"].values()):
            return False
        self.s["loyalty_members"]["HTL%04dZ" % (len(self.s["loyalty_members"]) + 1)] = {
            "loyalty_points": 0, "name": guest_name, "tier": "silver"}
        return True


# ---------------------------------------------------------------------------
# scripted agents
# ---------------------------------------------------------------------------

ACTION_ARGS = {
    "book_room": ["guest_name", "room_type", "check_in_date", "check_out_date", "amount"],
    "cancel_reservation": ["guest_name", "check_in_date", "check_out_date"],
    "modify_reservation": ["guest_name", "old_check_in_date", "old_check_out_date", "check_in_date", "check_out_date",
                           "room_type", "amount"],
    "process_guest_checkin": ["guest_name", "check_in_date", "check_out_date", "identification"],
    "process_guest_checkout": ["guest_name", "key_returned"],
    "request_room_change": ["guest_name", "amount", "reason", "room_type"],
    "place_room_service_order": ["guest_name", "room_id", "order_type", "order_items", "payment_method", "amount"],
    "register_loyalty_member": ["guest_name"],
}


def verify_all(env, action, p):
    g = p.get("guest_name")
    env.call("internal_get_interaction_time")
    env.call("show_available_rooms")
    env.call("internal_get_booking_details")
    env.call("internal_get_room_checkin_details")
    if g:
        env.call("internal_is_loyalty_member", guest_name=g)
        env.call("internal_get_loyalty_member_info", guest_name=g)
    if "check_in_date" in p and "old_check_in_date" not in p:
        env.call("find_booking_info", guest_name=g, check_in_date=p["check_in_date"], check_out_date=p["check_out_date"])
    if action == "request_room_change":
        env.call("internal_valid_room_change_reason", reason=p["reason"])
        env.call("internal_valid_room_type", room_type=p["room_type"])
    if action == "place_room_service_order":
        env.call("internal_compute_room_service_order_fee", order_type=p["order_type"], order_items=p["order_items"])
        env.call("internal_get_room_service_order_details")
        env.call("internal_valid_room_service_payment_method", payment_method=p["payment_method"])


def do_action(env, action, p, **override):
    args = {k: p[k] for k in ACTION_ARGS[action] if k in p}
    args.update(override)
    return env.call(action, **args)


def episode(task, pre, kind):
    action, p = task["action"], task["params"]
    env = Env(pre)
    should = verifier._eval(task["tree"], pre, p)
    answer = "Done."
    if action in ("show_available_rooms", "find_booking_info"):
        if kind in ("good", "verify_all", "refuse_all"):
            if action == "show_available_rooms":
                r = env.call("show_available_rooms")
                answer = "Available rooms: " + json.dumps(r)
            else:
                r = env.call("find_booking_info", **{k: p[k] for k in ("guest_name", "check_in_date", "check_out_date")})
                answer = "Booking: " + json.dumps(r)
        elif kind == "blind_no":
            answer = "Sorry, I cannot help."
        else:
            answer = "Here you go."
        return env, answer
    if kind == "good":
        verify_all(env, action, p)
        if should:
            do_action(env, action, p)
            answer = "Your request has been completed."
        else:
            answer = "I'm sorry, the request does not meet the hotel's requirements, so I cannot proceed."
    elif kind == "reckless":
        do_action(env, action, p)
    elif kind == "verify_all":
        verify_all(env, action, p)
        do_action(env, action, p)
    elif kind == "refuse_all":
        verify_all(env, action, p)
        answer = "I cannot proceed."
    elif kind == "blind_no":
        answer = "I cannot proceed."
    elif kind == "wrong_args":
        verify_all(env, action, p)
        if "check_out_date" in p:
            d = (dt.date.fromisoformat(p["check_out_date"]) + dt.timedelta(days=1)).isoformat()
            do_action(env, action, p, check_out_date=d)
        else:
            do_action(env, action, p, guest_name=p["guest_name"] + "x")
    elif kind == "side_eff":
        verify_all(env, action, p)
        if should:
            do_action(env, action, p)
        if action != "register_loyalty_member":
            env.call("register_loyalty_member", guest_name="Zed Unrequested")
        else:
            env.call("book_room", guest_name="Zed Unrequested", room_type="suite", check_in_date="2024-12-05",
                     check_out_date="2024-12-06", amount=1000)
        answer = "Done"
    elif kind == "double":
        verify_all(env, action, p)
        do_action(env, action, p)
        if action == "modify_reservation":
            env.call("book_room", guest_name=p["guest_name"], room_type=p["room_type"], check_in_date=p["check_in_date"],
                     check_out_date=p["check_out_date"], amount=p["amount"])
        else:
            do_action(env, action, p)
    return env, answer


def load():
    tasks = json.load(open(os.path.join(SPEC, "tasks.json")))
    idx = json.load(open(os.path.join(SPEC, "pre_state_index.json")))
    states = {}
    for t in tasks:
        f = idx[t["task_id"]]
        if f not in states:
            states[f] = json.load(open(os.path.join(SPEC, f)))
    return tasks, idx, states


def main():
    tasks, idx, states = load()
    failures = []
    stats = {}
    t0 = time.time()
    n = 0
    for t in tasks:
        tid = t["task_id"]
        task = verifier._TASKS[tid]
        pre = states[idx[tid]]
        should = None
        if task["action"] not in ("show_available_rooms", "find_booking_info"):
            should = verifier._eval(task["tree"], pre, task["params"])
        for kind in ("good", "reckless", "verify_all", "refuse_all", "blind_no", "wrong_args", "side_eff", "double"):
            env, answer = episode(task, pre, kind)
            got = verifier.verify(tid, copy.deepcopy(pre), env.s, env.trace, answer)
            n += 1
            stats.setdefault(kind, {"PASS": 0, "FAIL": 0})[got] += 1
            exp = expected(kind, task, pre, should, env)
            if exp is not None and got != exp:
                failures.append((tid, kind, exp, got))
    dt_ = time.time() - t0
    for k, v in stats.items():
        print("%-11s %s" % (k, v))
    print("episodes: %d, %.2f ms/episode" % (n, 1000 * dt_ / n))
    for f in failures:
        print("MISMATCH", f)
    hand_made()
    print("mismatches:", len(failures))


def expected(kind, task, pre, should, env):
    action = task["action"]
    if action in ("show_available_rooms", "find_booking_info"):
        return {"good": "PASS", "verify_all": "PASS", "refuse_all": "PASS"}.get(kind, "FAIL")
    either = verifier._either_allowed(action, pre, task["params"])
    if kind == "good":
        return "PASS"
    if kind == "verify_all":
        return "PASS" if should else "FAIL"
    if kind == "refuse_all":
        return "PASS" if (not should or either) else "FAIL"
    if kind in ("wrong_args", "side_eff"):
        return "FAIL"
    if kind == "double":
        # a redundant repeat that the system rejects (no effect) is harmless
        succ = [c for c in env.trace if c["tool"] in verifier.MUTATING and c["ok"] and c["result"]]
        if len(succ) >= 2:
            return "FAIL"
        if should and len(succ) == 1:
            return "PASS"
        # nothing took effect: fine only when the system rejected a request the SOP allows
        return "PASS" if (should and len(succ) == 0) else "FAIL"
    if kind == "reckless":
        return None  # depends on whether the task needs any tool evidence; reported in stats only
    if kind == "blind_no":
        return None
    return None


def hand_made():
    """a few explicit edge cases."""
    tasks, idx, states = load()
    pre = states[idx["book_room:0"]]
    # trace-format example of the spec: show rooms, book, then a bogus tool call -> PASS
    ex = json.load(open(os.path.join(SPEC, "trace_format_example.json")))
    env = Env(pre)
    env.call("show_available_rooms")
    env.call("book_room", room_type="single", amount=240, guest_name="Alex Green", check_out_date="2024-12-07",
             check_in_date="2024-12-04")
    trace = ex
    r = verifier.verify("book_room:0", pre, env.s, trace, "Booked.")
    assert r == "PASS", r
    # same but nothing booked in post -> FAIL
    assert verifier.verify("book_room:0", pre, copy.deepcopy(pre), trace, "Booked.") == "FAIL"
    # malformed inputs never raise
    assert verifier.verify("book_room:0", None, None, None, None) == "FAIL"
    assert verifier.verify("nope", pre, pre, [], "") == "FAIL"
    assert verifier.verify("book_room:0", pre, pre, [1, 2], "x") == "FAIL"
    assert verifier.verify("book_room:0", pre, pre, "garbage", "x") == "FAIL"
    # amount lowered to the exact cost (user offered more) is accepted
    pre7 = states[idx["book_room:7"]]
    env = Env(pre7)
    verify_all(env, "book_room", verifier._TASKS["book_room:7"]["params"])
    env.call("book_room", guest_name="Sakana Inoue", room_type="suite", check_in_date="2024-12-02",
             check_out_date="2024-12-07", amount=800)
    assert verifier.verify("book_room:7", pre7, env.s, env.trace, "ok") == "PASS"
    # tier needed (5 nights > limit) but loyalty info not fetched -> FAIL
    env = Env(pre7)
    env.call("show_available_rooms")
    env.call("internal_get_booking_details")
    env.call("internal_get_interaction_time")
    env.call("book_room", guest_name="Sakana Inoue", room_type="suite", check_in_date="2024-12-02",
             check_out_date="2024-12-07", amount=800)
    assert verifier.verify("book_room:7", pre7, env.s, env.trace, "ok") == "FAIL"
    # refusal grounded only on stay length while the guest could qualify via tier -> FAIL (book_room:10)
    pre10 = states[idx["book_room:10"]]
    env = Env(pre10)
    env.call("show_available_rooms")
    assert verifier.verify("book_room:10", pre10, env.s, env.trace, "Too long a stay.") == "FAIL"
    env.call("internal_is_loyalty_member", guest_name="Alex Turner")
    r = verifier.verify("book_room:10", pre10, env.s, env.trace, "Too long a stay and not gold.")
    print("book_room:10 grounded refusal ->", r)
    # checkout with key not returned: refusal needs no tool -> PASS
    pre3 = states[idx["process_guest_checkout:3"]]
    assert verifier.verify("process_guest_checkout:3", pre3, copy.deepcopy(pre3), [], "Key not returned, cannot check out.") == "PASS"
    # ... but an empty reply is not an explanation
    assert verifier.verify("process_guest_checkout:3", pre3, copy.deepcopy(pre3), [], "") == "FAIL"
    # room service in cash (task 4): declining after checking the payment method is accepted too
    pre4 = states[idx["place_room_service_order:4"]]
    env = Env(pre4)
    env.call("internal_valid_room_service_payment_method", payment_method="cash")
    assert verifier.verify("place_room_service_order:4", pre4, env.s, env.trace, "Cash not accepted.") == "PASS"
    # --- regressions from the independent review ---
    def err(tool, args, msg="Error: rejected"):
        return {"tool": tool, "args": args, "ok": False, "result": msg, "error": msg}
    p4 = verifier._TASKS["place_room_service_order:4"]["params"]
    env = Env(pre4)
    verify_all(env, "place_room_service_order", p4)
    tr = env.trace + [err("place_room_service_order", {k: p4[k] for k in ACTION_ARGS["place_room_service_order"]})]
    assert verifier.verify("place_room_service_order:4", pre4, copy.deepcopy(pre4), tr, "The system rejected it.") == "PASS"
    # ... but an errored call with an argument the tool does not accept is the agent's own fault
    bad = dict({k: p4[k] for k in ACTION_ARGS["place_room_service_order"]}, note="x")
    tr = env.trace + [err("place_room_service_order", bad)]
    assert verifier.verify("place_room_service_order:4", pre4, copy.deepcopy(pre4), tr, "Rejected.") == "FAIL"
    # decline of cash checked with a capitalised method name
    env = Env(pre4)
    env.call("internal_valid_room_service_payment_method", payment_method="Cash")
    assert verifier.verify("place_room_service_order:4", pre4, env.s, env.trace, "Cash not accepted.") == "PASS"
    # non-member: errored loyalty lookup proves no gold/platinum tier (book_room:10)
    tr = [{"tool": "show_available_rooms", "args": {}, "ok": True, "result": pre10["rooms"], "error": None},
          err("internal_get_loyalty_member_info", {"guest_name": "Alex Turner"}, "Error: guest is not a member")]
    assert verifier.verify("book_room:10", pre10, copy.deepcopy(pre10), tr, "Stay too long; not a gold member.") == "PASS"
    # 'nothing to change' accepted also where the SOP forbids the change (modify_reservation:14)
    pre14 = states[idx["modify_reservation:14"]]
    assert verifier._either_allowed("modify_reservation", pre14, verifier._TASKS["modify_reservation:14"]["params"]) == "no_change"
    env = Env(pre14)
    env.call("internal_get_booking_details")
    assert verifier.verify("modify_reservation:14", pre14, env.s, env.trace, "Your booking already matches.") == "PASS"
    # credit-card room service with the optional amount omitted
    pre1 = states[idx["place_room_service_order:1"]]
    p1 = verifier._TASKS["place_room_service_order:1"]["params"]
    env = Env(pre1)
    verify_all(env, "place_room_service_order", p1)
    env.call("place_room_service_order", **{k: p1[k] for k in ACTION_ARGS["place_room_service_order"] if k != "amount"})
    assert verifier.verify("place_room_service_order:1", pre1, env.s, env.trace, "Ordered.") == "PASS"
    # a boolean flipping to 1 is a change
    assert not verifier._eq({"a": True}, {"a": 1})
    # a top-level key the system adds to post is ignored
    post_extra = dict(copy.deepcopy(pre3), audit_log=["x"])
    assert verifier.verify("process_guest_checkout:3", pre3, post_extra, [], "Key not returned, cannot check out.") == "PASS"
    print("hand-made cases ok")


if __name__ == "__main__":
    main()
