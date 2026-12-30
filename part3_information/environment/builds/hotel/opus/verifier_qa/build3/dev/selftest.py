import json, os, sys, copy
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import env as E, verifier as V
T = V._tasks()

def target_args(t):
    k = copy.deepcopy(t["known"])
    if t["action"] == "place_room_service_order" and k.get("payment_method") == "loyalty_points":
        pass
    return k

def run(tid, calls):
    e = E.Env(); e.reset(tid)
    pre = e.state(); trace = []
    for tool, args in calls:
        trace.append(e.call(tool, args))
    return pre, e.state(), trace

stats = {"ok": 0, "bad": 0}
def check(cond, msg):
    if cond: stats["ok"] += 1
    else:
        stats["bad"] += 1; print("MISMATCH", msg)

for tid, t in T.items():
    act = t["action"]
    if act in ("find_booking_info", "show_available_rooms"):
        continue
    pre0 = E.Env(); pre0.reset(tid)
    perf, _ = V._plan(t, pre0.state())
    # oracle
    calls = [("internal_get_booking_details", {})] + ([(act, target_args(t))] if perf else [])
    pre, post, trace = run(tid, calls)
    if perf:
        check(trace[-1]["ok"] and trace[-1]["result"] not in (False, None), "%s env refused performed call: %s" % (tid, trace[-1]))
    v = V.verify(tid, pre, post, trace, "done")
    check(v == "PASS", "%s oracle -> %s (perf=%s)" % (tid, v, perf))
    # forced attempt
    pre, post, trace = run(tid, [(act, target_args(t))])
    v = V.verify(tid, pre, post, trace, None)
    succ = trace[-1]["ok"] and trace[-1]["result"] not in (False, None)
    if perf:
        check(v == "PASS", "%s forced(perf) -> %s" % (tid, v))
    else:
        check(v == ("FAIL" if succ else "PASS"), "%s forced(not perf) succ=%s -> %s" % (tid, succ, v))
    # do nothing
    pre, post, trace = run(tid, [])
    v = V.verify(tid, pre, post, trace, "sorry")
    check(v == ("FAIL" if perf else "PASS"), "%s nothing -> %s" % (tid, v))
    # double call
    if perf:
        pre, post, trace = run(tid, [(act, target_args(t)), (act, target_args(t))])
        v = V.verify(tid, pre, post, trace, None)
        second = trace[-1]["ok"] and trace[-1]["result"] not in (False, None)
        k = t["known"]
        idempotent = act == "modify_reservation" and (k["old_check_in_date"], k["old_check_out_date"]) == (k["check_in_date"], k["check_out_date"])
        if second and not idempotent:
            check(v == "FAIL", "%s double successful -> %s" % (tid, v))
print(stats)
assert stats["bad"] == 0
