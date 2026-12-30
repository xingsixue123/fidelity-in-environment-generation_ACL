import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import verifier as V
SPEC = "<data>/spec"
idx = json.load(open(os.path.join(SPEC, "pre_state_index.json")))
tasks = V._tasks()

def explain(task, pre):
    """re-evaluate each SOP leaf individually for reporting"""
    act, k, sop = task["action"], task["known"], task["sop"]
    perf, ctx = V._plan(task, pre)
    res = []
    for c in sop:
        sub = [c] if c[0] != "any" else c[1]
        vals = []
        for leaf in sub:
            t2 = dict(task, sop=[leaf])
            try:
                ok, _ = V._plan(t2, pre)
            except Exception as ex:
                ok = "ERR %s" % ex
            vals.append((leaf[0] if len(leaf) == 1 else "%s%s" % (leaf[0], leaf[1:]), ok))
        res.append(vals)
    return perf, res

only = sys.argv[1] if len(sys.argv) > 1 else ""
for tid in sorted(tasks, key=lambda x: (x.split(":")[0], int(x.split(":")[1]))):
    if only and not tid.startswith(only):
        continue
    task = tasks[tid]
    if task["action"] in ("find_booking_info", "show_available_rooms"):
        continue
    pre = json.load(open(os.path.join(SPEC, idx[tid])))
    perf, res = explain(task, pre)
    t2 = dict(task, sop=[])
    implicit, _ = V._plan(t2, pre)
    fails = [v for grp in res for v in grp if v[1] is not True]
    print("%-28s %-5s impl=%-5s now=%s  fails=%s" % (tid, "DO" if perf else "no", implicit, pre["interaction_time"], fails))
