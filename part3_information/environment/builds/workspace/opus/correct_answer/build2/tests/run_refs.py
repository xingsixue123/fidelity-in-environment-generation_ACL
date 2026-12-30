"""Replay reference solutions through Env and grade them with verify()."""
import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from env import Env
from verifier import verify

REF = sys.argv[1] if len(sys.argv) > 1 else "<data>/correct_answers"

def run(task_id, calls, answer):
    env = Env(); env.reset(task_id)
    pre = env.state()
    trace = [env.call(c["tool"], c.get("args", {})) for c in calls]
    post = env.state()
    t = time.perf_counter(); v = verify(task_id, pre, post, trace, answer); dt = time.perf_counter() - t
    return v, trace, dt

if __name__ == "__main__":
    bad = 0; worst = 0
    for i in range(40):
        tid = f"UT{i}"
        ref = json.load(open(os.path.join(REF, f"{tid}.json")))
        v, trace, dt = run(tid, ref["tool_calls"], ref["final_answer"])
        worst = max(worst, dt)
        errs = [(t["tool"], t["error"]) for t in trace if not t["ok"]]
        print(f"{tid:5s} {v}  calls={len(trace)} errors={errs}")
        bad += v != "PASS"
    print("non-PASS:", bad, " slowest verify: %.4fs" % worst)
