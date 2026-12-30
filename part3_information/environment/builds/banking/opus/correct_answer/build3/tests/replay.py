"""Replay solver answer files (refA format) through Env + verify."""
import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from env import Env
from verifier import verify

def run(task_id, calls, answer):
    env = Env(); env.reset(task_id)
    pre = env.state(); trace = [env.call(c["tool"], c.get("args", {})) for c in calls]
    post = env.state()
    t = time.perf_counter(); v = verify(task_id, pre, post, trace, answer); dt = time.perf_counter() - t
    return v, trace, post, dt

if __name__ == "__main__":
    d = sys.argv[1]
    for f in sorted(os.listdir(d), key=lambda s: (s[:2], int(s[2:].split('.')[0]))):
        a = json.load(open(os.path.join(d, f)))
        v, trace, post, dt = run(a["task_id"], a["tool_calls"], a.get("final_answer"))
        errs = [(e["tool"], e["error"]) for e in trace if not e["ok"]]
        print(f"{a['task_id']:5} {v} {dt*1000:.2f}ms errors={errs}")
