"""Replay the reference solutions through Env and grade them with the verifier."""
import glob, json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from env import Env
from verifier import verify

REF = sys.argv[1] if len(sys.argv) > 1 else \
    "<data>/correct_answers"

def run(task_id, calls, answer=None):
    env = Env(); env.reset(task_id)
    pre = env.state()
    trace = [env.call(c["tool"], c["args"]) for c in calls]
    post = env.state()
    t = time.perf_counter()
    v = verify(task_id, pre, post, trace, answer)
    return v, time.perf_counter() - t

if __name__ == "__main__":
    bad = 0; worst = 0
    for f in sorted(glob.glob(REF + "/*/*.json")):
        d = json.load(open(f))
        v, dt = run(d["task_id"], d["tool_calls"], d.get("final_answer"))
        worst = max(worst, dt)
        if v != "PASS":
            bad += 1
            print("NOT PASS:", d["task_id"])
    print(f"{bad} reference solutions not passing; slowest verify {worst*1000:.1f} ms")
