"""Replay the reference solutions through Env and (optionally) the verifier."""
import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from env import Env

REF_DIR = "<data>/correct_answers"


def replay(task_id, calls, show=False):
    env = Env()
    env.reset(task_id)
    pre = env.state()
    trace = []
    for c in calls:
        r = env.call(c["tool"], c.get("args", {}))
        trace.append(r)
        if show or not r["ok"]:
            print(f"  {'OK ' if r['ok'] else 'ERR'} {c['tool']} {json.dumps(c.get('args'))[:120]} -> "
                  f"{(json.dumps(r['result']) if r['ok'] else r['error'])[:300]}")
    return pre, env.state(), trace


if __name__ == "__main__":
    show = "-v" in sys.argv
    only = [a for a in sys.argv[1:] if not a.startswith("-")]
    try:
        from verifier import verify
    except Exception:
        verify = None
    for fn in sorted(os.listdir(REF_DIR)):
        tid = fn[:-5]
        if only and tid not in only:
            continue
        d = json.load(open(os.path.join(REF_DIR, fn)))
        print("==", tid)
        pre, post, trace = replay(tid, d["tool_calls"], show)
        if verify:
            t = time.time()
            v = verify(tid, pre, post, trace, d.get("final_answer"))
            print(f"  verdict: {v}  ({(time.time()-t)*1000:.1f} ms)")
