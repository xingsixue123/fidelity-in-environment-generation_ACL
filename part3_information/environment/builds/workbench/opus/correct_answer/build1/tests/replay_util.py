import json, glob, os, sys
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import env as envmod

REFA = "<data>/correct_answers"

def load_refs(root=REFA):
    out = {}
    for f in sorted(glob.glob(os.path.join(root, "*", "*.json"))):
        d = json.load(open(f))
        out[d["task_id"]] = d
    return out

def replay(task_id, calls, answer=None):
    e = envmod.Env()
    e.reset(task_id)
    pre = e.state()
    trace = [e.call(c["tool"], c.get("args", {})) for c in calls]
    post = e.state()
    return pre, post, trace

def diff(pre, post):
    out = []
    for t, idc in envmod.TABLE_ID.items():
        a = {r[idc]: r for r in list(pre[t]["seed"].values()) + pre[t]["new"]}
        b = {r[idc]: r for r in list(post[t]["seed"].values()) + post[t]["new"]}
        for k in sorted(set(a) - set(b)): out.append(("DEL", t, k, a[k]))
        for k in sorted(set(b) - set(a)): out.append(("ADD", t, k, b[k]))
        for k in sorted(set(a) & set(b)):
            if a[k] != b[k]:
                out.append(("MOD", t, k, {f: (a[k].get(f), b[k].get(f)) for f in b[k] if a[k].get(f) != b[k].get(f)}))
    if pre["plots_data"] != post["plots_data"]: out.append(("PLOT", post["plots_data"]))
    return out
