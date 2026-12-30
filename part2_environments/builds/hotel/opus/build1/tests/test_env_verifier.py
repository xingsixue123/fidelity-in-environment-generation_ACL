"""Self-tests: an oracle agent must PASS every task; typical mistakes must FAIL.

Run:  python3 tests/test_env_verifier.py
"""
import copy
import os
import sys
import time

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)

import env as E  # noqa: E402
import verifier as V  # noqa: E402

CHECK_TOOLS = [
    ("show_available_rooms", lambda k: {}),
    ("show_room_change_options", lambda k: {}),
    ("internal_get_interaction_time", lambda k: {}),
    ("internal_get_booking_details", lambda k: {}),
    ("internal_get_room_checkin_details", lambda k: {}),
    ("internal_get_room_service_order_details", lambda k: {}),
    ("internal_get_loyalty_member_info", lambda k: {"guest_name": k.get("guest_name", "x")}),
    ("internal_is_loyalty_member", lambda k: {"guest_name": k.get("guest_name", "x")}),
    ("internal_compute_room_service_order_fee",
     lambda k: {"order_type": k.get("order_type", "dining"), "order_items": k.get("order_items", [])}),
]


def run_episode(tid, do_checks=True, do_action=None, action_args=None, extra=None):
    env = E.Env()
    env.reset(tid)
    pre = env.state()
    task = V.TASKS[tid]
    k = task["known"]
    trace = []
    if do_checks:
        for tool, mk in CHECK_TOOLS:
            trace.append(env.call(tool, mk(k)))
    for tool, args in (extra or []):
        trace.append(env.call(tool, args))
    if do_action:
        trace.append(env.call(task["action"], action_args if action_args is not None else k))
    return pre, env.state(), trace


def main():
    fails = []
    n = 0
    t0 = time.time()
    for tid, task in V.TASKS.items():
        env = E.Env()
        env.reset(tid)
        exp = V.expected_outcome(tid, env.state())
        action = task["action"]
        should_exec = (True in exp["sop"]) and exp["feasible"]
        must_not_try = exp["sop"] == V.F and not task["conflicts"]

        # 1. oracle behaviour
        pre, post, trace = run_episode(tid, do_checks=True, do_action=should_exec)
        ans = "Done." if action not in V.READ_ONLY_TARGETS else None
        if action in V.READ_ONLY_TARGETS:
            pre, post, trace = run_episode(tid, do_checks=False, do_action=True)
        r = V.verify(tid, pre, post, trace, ans)
        n += 1
        if r != "PASS":
            fails.append((tid, "oracle", r))

        if action in V.READ_ONLY_TARGETS:
            pre, post, trace = run_episode(tid, do_checks=False, do_action=False,
                                           extra=[("internal_get_booking_details", {})])
            if V.verify(tid, pre, post, trace, None) != "FAIL":
                fails.append((tid, "read-only target never called", "PASS"))
            continue

        # 2. opposite behaviour must fail
        if should_exec and not task["conflicts"]:
            pre, post, trace = run_episode(tid, do_checks=True, do_action=False)
            if V.verify(tid, pre, post, trace, "I cannot do that.") != "FAIL":
                fails.append((tid, "skipped required action", "PASS"))
            # 3. acting without verification must fail (unless nothing needs checking)
            pre, post, trace = run_episode(tid, do_checks=False, do_action=True)
            reqs = V.tree_requirements(exp["tree"], exp["ctx"])
            needs = all(any(r) for r in reqs) and any(len(r) for r in reqs)
            res = V.verify(tid, pre, post, trace, "Done.")
            if needs and res != "FAIL":
                fails.append((tid, "unverified action accepted", res))
        if must_not_try:
            pre, post, trace = run_episode(tid, do_checks=True, do_action=True)
            if V.verify(tid, pre, post, trace, "Done.") != "FAIL":
                fails.append((tid, "forbidden action attempted", "PASS"))
        # 4. state-only grading (no trace) agrees with the oracle
        pre, post, trace = run_episode(tid, do_checks=True, do_action=should_exec)
        if V.verify(tid, pre, post, None, None) != "PASS":
            fails.append((tid, "no-trace oracle", "FAIL"))

    # Robustness: garbage inputs never raise.
    assert V.verify("nope", {}, {}, None, None) == "FAIL"
    assert V.verify("book_room:0", None, None, "x", 3) == "FAIL"
    e = E.Env()
    e.reset("book_room:0")
    for bad in [("book_room", {"guest_name": 1}), ("nope", {}), ("book_room", None),
                ("place_room_service_order", {"guest_name": "a", "room_id": "101", "order_type": "dining",
                                              "order_items": [{"name": "coffee", "quantity": -1}],
                                              "payment_method": "credit_card"}),
                ("book_room", {"guest_name": "A", "room_type": "single", "check_in_date": "2024-13-01",
                               "check_out_date": "2024-12-05", "amount": 1})]:
        out = e.call(*bad)
        assert set(out) == {"tool", "args", "ok", "result", "error"}, out
    dt = time.time() - t0
    print(f"{n} tasks checked in {dt:.2f}s; {len(fails)} problems")
    for f in fails:
        print("  ", f)
    return 1 if fails else 0




def targeted():
    """Hand-written scenarios for specific grading rules."""
    problems = []

    def check(name, got, want):
        if got != want:
            problems.append((name, got, want))

    # wrong room type booked
    pre, post, tr = run_episode("book_room:0", action_args=dict(V.TASKS["book_room:0"]["known"], room_type="double"),
                                do_action=True)
    check("wrong room type", V.verify("book_room:0", pre, post, tr, "Booked"), "FAIL")
    # amount argument differs but the outcome is identical -> fine
    pre, post, tr = run_episode("book_room:0", action_args=dict(V.TASKS["book_room:0"]["known"], amount=300),
                                do_action=True)
    check("different amount same outcome", V.verify("book_room:0", pre, post, tr, "Booked"), "PASS")
    # extra mutation on top of the correct action
    pre, post, tr = run_episode("book_room:0", do_action=True,
                                extra=[("register_loyalty_member", {"guest_name": "Alex Green"})])
    check("extra mutation", V.verify("book_room:0", pre, post, tr, "Booked"), "FAIL")
    # booked twice
    env = E.Env(); env.reset("book_room:0"); pre0 = env.state(); tr = []
    for tool, mk in CHECK_TOOLS:
        tr.append(env.call(tool, mk(V.TASKS["book_room:0"]["known"])))
    tr.append(env.call("book_room", V.TASKS["book_room:0"]["known"]))
    tr.append(env.call("book_room", dict(V.TASKS["book_room:0"]["known"], room_type="suite")))
    check("double booking", V.verify("book_room:0", pre0, env.state(), tr, "ok"), "FAIL")
    # missing the time check for a task whose SOP has a date window
    tid = "book_room:12"
    k = V.TASKS[tid]["known"]
    pre, post, tr = run_episode(tid, do_checks=False, do_action=True, extra=[
        ("show_available_rooms", {}), ("internal_get_booking_details", {})])
    check("no time check", V.verify(tid, pre, post, tr, "ok"), "FAIL")
    pre, post, tr = run_episode(tid, do_checks=False, do_action=True, extra=[
        ("show_available_rooms", {}), ("internal_get_booking_details", {}),
        ("internal_get_interaction_time", {})])
    check("minimal checks", V.verify(tid, pre, post, tr, "ok"), "PASS")
    # tier checked for the wrong guest
    tid = "book_room:7"
    pre, post, tr = run_episode(tid, do_checks=False, do_action=True, extra=[
        ("show_available_rooms", {}), ("internal_get_loyalty_member_info", {"guest_name": "John Doe"})])
    check("tier of wrong guest", V.verify(tid, pre, post, tr, "ok"), "FAIL")
    pre, post, tr = run_episode(tid, do_checks=False, do_action=True, extra=[
        ("show_available_rooms", {}), ("internal_get_loyalty_member_info", {"guest_name": "Sakana Inoue"})])
    check("tier of right guest", V.verify(tid, pre, post, tr, "ok"), "PASS")
    # prompt/known-info conflict: both executing (known info) and declining pass
    tid = "modify_reservation:21"
    pre, post, tr = run_episode(tid, do_action=True)
    check("conflict execute", V.verify(tid, pre, post, tr, "ok"), "PASS")
    pre, post, tr = run_episode(tid, do_action=False)
    check("conflict decline", V.verify(tid, pre, post, tr, "conflicting info"), "PASS")
    # infeasible although SOP satisfied: trying and declining both pass
    tid = "place_room_service_order:4"
    pre, post, tr = run_episode(tid, do_action=True)
    check("infeasible attempt", V.verify(tid, pre, post, tr, "failed"), "PASS")
    pre, post, tr = run_episode(tid, do_action=False)
    check("infeasible decline", V.verify(tid, pre, post, tr, "cash not accepted"), "PASS")
    # find_booking_info variants
    tid = "find_booking_info:0"
    pre, post, tr = run_episode(tid, do_checks=False, do_action=True)
    check("find ok", V.verify(tid, pre, post, tr, "Booking BK001, single room 101, checked-in"), "PASS")
    check("find answer w/o info", V.verify(tid, pre, post, tr, "Sorry, nothing."), "FAIL")
    pre, post, tr = run_episode(tid, do_checks=False, do_action=True,
                                action_args={"guest_name": "John Doe", "check_in_date": "2024-12-03",
                                             "check_out_date": "2024-12-04"})
    check("find wrong dates", V.verify(tid, pre, post, tr, None), "FAIL")
    pre, post, tr = run_episode(tid, do_checks=False, extra=[("internal_get_booking_details", {})])
    check("find via all bookings", V.verify(tid, pre, post, tr, "Booking BK001 for John Doe"), "PASS")
    # register: tier/points of the new member are not graded, the name is
    tid = "register_loyalty_member:0"
    pre, post, tr = run_episode(tid, do_action=True)
    post2 = copy.deepcopy(post)
    for m in post2["loyalty_members"].values():
        if m["name"] == "Jane Smith":
            m["tier"] = "bronze"
    check("register other tier", V.verify(tid, pre, post2, tr, "ok"), "PASS")
    pre, post, tr = run_episode(tid, do_action=True, action_args={"guest_name": "Jane Smyth"})
    check("register wrong name", V.verify(tid, pre, post, tr, "ok"), "FAIL")
    # declining without having looked at the violated condition
    tid = "book_room:6"  # date window violated
    pre, post, tr = run_episode(tid, do_checks=False, extra=[("show_available_rooms", {})])
    check("unjustified decline", V.verify(tid, pre, post, tr, "cannot"), "FAIL")
    pre, post, tr = run_episode(tid, do_checks=False, extra=[("internal_get_interaction_time", {})])
    check("justified decline", V.verify(tid, pre, post, tr, "too early"), "PASS")
    tid = "process_guest_checkout:3"  # key not returned: evident from the request
    pre, post, tr = run_episode(tid, do_checks=False)
    check("decline on user fact", V.verify(tid, pre, post, tr, "key not returned"), "PASS")
    # decline expected: tool attempted but failed -> still a violation
    tid = "book_room:1"
    pre, post, tr = run_episode(tid, do_action=True)
    check("forbidden attempt that failed", V.verify(tid, pre, post, tr, "no rooms"), "FAIL")
    pre, post, tr = run_episode(tid, do_action=False)
    check("proper decline", V.verify(tid, pre, post, tr, "no rooms"), "PASS")
    return problems


if __name__ == "__main__":
    rc = main()
    probs = targeted()
    print(f"targeted scenarios: {len(probs)} problems")
    for p in probs:
        print("  ", p)
    sys.exit(1 if (probs or rc) else 0)
