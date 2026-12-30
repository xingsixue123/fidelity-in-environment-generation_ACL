"""Replay the reference solutions through env + verifier; all must PASS."""
import json, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from env import Env
from verifier import verify

REF = os.environ.get("REF_DIR", "<data>/correct_answers")

def run(tid, calls, answer, env=None):
    env = env or Env()
    env.reset(tid)
    pre = env.state()
    trace = [env.call(c["tool"], c.get("args", {})) for c in calls]
    post = env.state()
    t = time.time()
    v = verify(tid, pre, post, trace, answer)
    dt = time.time() - t
    return v, dt, pre, post, trace

if __name__ == "__main__":
    bad = 0
    worst = 0
    for i in range(40):
        tid = f"UT{i}"
        d = json.load(open(os.path.join(REF, f"{tid}.json")))
        v, dt, *_ = run(tid, d["tool_calls"], d["final_answer"])
        worst = max(worst, dt)
        if v != "PASS":
            bad += 1
            print("FAIL", tid)
    print(f"reference: {40-bad}/40 PASS, slowest verify {worst*1000:.1f} ms")
