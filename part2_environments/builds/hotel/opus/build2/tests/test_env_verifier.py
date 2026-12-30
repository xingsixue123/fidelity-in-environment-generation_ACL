"""Self-checks: python3 -I tests/test_env_verifier.py  (run from anywhere)."""
import json, os, random, sys, time
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import env as E
import verifier as V

FAILS = []


def check(cond, msg):
    if not cond:
        FAILS.append(msg)


def run(task_id, calls, answer="done"):
    e = E.Env(); e.reset(task_id); pre = e.state()
    trace = [e.call(t, a) for t, a in calls]
    post = e.state()
    t0 = time.time()
    verdict = V.verify(task_id, pre, post, trace, answer)
    check(time.time() - t0 < 0.5, "slow verify " + task_id)
    return verdict, pre, post, trace


def main():
    stats = {"should": 0, "should_not": 0}
    for tid, t in V.TASKS.items():
        action, args = t["action"], t["args"]
        e = E.Env(); e.reset(tid); pre = e.state()
        if action in V.INFO_ACTIONS:
            v, *_ = run(tid, [(action, args)], answer=None)
            check(v == "PASS", "info oracle " + tid)
            v, *_ = run(tid, [], answer=None)
            check(v == "FAIL", "info null " + tid)
            continue
        should = V.sop_satisfied(tid, pre, args)
        expected = V.expected_outcome(tid, pre, args)
        changes = not V.states_equal(expected, pre)
        stats["should" if should else "should_not"] += 1
        # oracle: act iff the SOP holds
        calls = [("internal_get_interaction_time", {})] + ([(action, args)] if should else [])
        v, *_ = run(tid, calls)
        check(v == "PASS", "oracle " + tid)
        # blind agent: always acts
        v, *_ = run(tid, [(action, args)])
        check(v == ("PASS" if should else "FAIL"), "blind %s got %s" % (tid, v))
        # null agent: never acts
        v, *_ = run(tid, [("show_available_rooms", {})])
        want = "PASS" if (not changes or tid in V.CONFLICT_TASKS) else "FAIL"
        check(v == want, "null %s got %s want %s" % (tid, v, want))
        # acting twice is never right when the action changes state
        if should and changes:
            v, _, post2, _ = run(tid, [(action, args), (action, args)])
            if not V.states_equal(post2, expected):
                check(v == "FAIL", "double " + tid)
        # alternative (prompt) readings of conflicting requests
        for alt in V.ALT_ARGS.get(tid, []):
            ok = V.sop_satisfied(tid, pre, alt)
            v, *_ = run(tid, [(action, alt)])
            check(v == ("PASS" if ok else "FAIL"), "alt %s got %s" % (tid, v))
    # unrelated side effect fails an otherwise correct episode
    v, *_ = run("book_room:0", [("book_room", V.TASKS["book_room:0"]["args"]),
                                 ("register_loyalty_member", {"guest_name": "Alex Green"})])
    check(v == "FAIL", "side effect")
    # schema-rejected attempt does not count as an attempt
    v, *_ = run("book_room:2", [("book_room", {"guest_name": "x"})])
    check(v == "PASS", "schema rejection is not an attempt")
    # lenient argument spelling
    a = dict(V.TASKS["book_room:0"]["args"]); a["room_type"] = "Single"; a["guest_name"] = "alex green"
    v, *_ = run("book_room:0", [("book_room", a)])
    check(v == "PASS", "case-insensitive spelling")
    a = dict(V.TASKS["place_room_service_order:0"]["args"])
    a["order_items"] = [{"name": "Coffee", "quantity": 1}, {"name": "Caesar Salad", "quantity": 1}]
    a["payment_method"] = "Loyalty Points"
    v, *_ = run("place_room_service_order:0", [("place_room_service_order", a)])
    check(v == "PASS", "item order / spelling")
    # garbage inputs never raise
    check(V.verify("nope", {}, {}, [], None) == "FAIL", "unknown task")
    check(V.verify("book_room:0", None, None, None, None) == "FAIL", "None inputs")
    check(V.verify("book_room:0", {}, {}, "x", 3) == "FAIL", "bad types")
    fuzz()
    print("tasks:", stats, "failures:", len(FAILS))
    for f in FAILS[:50]:
        print("  ", f)
    return 1 if FAILS else 0


def fuzz():
    rnd = random.Random(0)
    names = list(E.TOOL_SCHEMAS) + ["nope", "", None]
    vals = [None, True, 0, -1, 2.5, float("nan"), "", "2024-12-04", "2024-13-40", "John Doe", "suite",
            "101", [], {}, [{"name": "coffee", "quantity": 1}], {"type": "passport", "birthday": "x"}]
    keys = ["guest_name", "room_type", "check_in_date", "check_out_date", "amount", "old_check_in_date",
            "old_check_out_date", "identification", "key_returned", "reason", "room_id", "order_type",
            "order_items", "payment_method", "zzz"]
    tids = list(V.TASKS)
    for i in range(4000):
        e = E.Env()
        if i % 50:
            e.reset(rnd.choice(tids))
        tool = rnd.choice(names)
        args = {k: rnd.choice(vals) for k in rnd.sample(keys, rnd.randint(0, 6))}
        if rnd.random() < 0.05:
            args = rnd.choice([None, [], "x", 5])
        try:
            out = e.call(tool, args)
            json.dumps(out, allow_nan=False)
            check(set(out) == {"tool", "args", "ok", "result", "error"}, "keys")
            check(out["ok"] == (out["error"] is None), "ok/error")
        except Exception as ex:  # pragma: no cover
            FAILS.append("crash %s %r %r" % (tool, args, ex))
    # well-formed random calls with plausible values
    for i in range(3000):
        e = E.Env(); e.reset(rnd.choice(tids))
        tool = rnd.choice(list(E.TOOL_SCHEMAS))
        props = E.TOOL_SCHEMAS[tool].get("properties", {})
        args = {}
        for k, sch in props.items():
            if sch["type"] == "string":
                args[k] = rnd.choice(["2024-12-0%d" % rnd.randint(1, 9), "John Doe", "Jane Smith",
                                      "single", "double", "suite", "dining", "101", "108",
                                      "credit_card", "loyalty_points", "upgrade"]) \
                    if "date" not in k else "2024-12-%02d" % rnd.randint(1, 20)
            elif sch["type"] == "number":
                args[k] = rnd.choice([0, 100, 500, 2000])
            elif sch["type"] == "boolean":
                args[k] = rnd.random() < 0.5
            elif sch["type"] == "array":
                args[k] = [{"name": rnd.choice(["coffee", "steak_frites", "facial"]), "quantity": 1}]
            elif sch["type"] == "object":
                args[k] = {"type": "passport", "birthday": "1990-01-01"}
        try:
            out = e.call(tool, args)
            json.dumps(out)
            json.dumps(e.state())
        except Exception as ex:  # pragma: no cover
            FAILS.append("crash2 %s %r %r" % (tool, args, ex))


if __name__ == "__main__":
    sys.exit(main())
