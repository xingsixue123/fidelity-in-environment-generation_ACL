import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from replay_refs import replay
from env import Env
from verifier import verify

IDS = ["UT%d" % i for i in range(20)] + ["IT%d" % i for i in range(9)]
bad = 0
worst = 0.0
for tid in IDS:
    pre, post, trace, ans = replay(tid)
    t0 = time.perf_counter(); r = verify(tid, pre, post, trace, ans); worst = max(worst, time.perf_counter() - t0)
    env = Env(); env.reset(tid); s = env.state()
    r0 = verify(tid, s, s, [], None)
    ok = r == "PASS" and r0 == "FAIL"
    bad += not ok
    print(tid, "ref:", r, " empty:", r0, "" if ok else "  <-- UNEXPECTED")
print("unexpected:", bad, " slowest verify: %.4fs" % worst)
