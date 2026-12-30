"""Replay every reference answer through Env and grade it: all must PASS."""
import glob, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from replay_ref import replay, REF
from verifier import verify

bad = 0
for p in sorted(glob.glob(REF + "/*.json")):
    sub, pre, post, trace = replay(p)
    t0 = time.time()
    v = verify(sub["task_id"], pre, post, trace, sub.get("final_answer"))
    dt = time.time() - t0
    print(f"{sub['task_id']:40} {v}  ({dt*1000:.1f} ms)")
    bad += v != "PASS"
print("non-PASS:", bad)
sys.exit(1 if bad else 0)
