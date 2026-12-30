"""Reference solutions must PASS; doing nothing must FAIL."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from replay import replay, REF
from env import Env, TASK_FILES
from verifier import verify

bad = 0
for t in sorted(TASK_FILES, key=lambda x: (x[:2], int(x[2:]))):
    tid, pre, post, trace, ans = replay(os.path.join(REF, t + ".json"))
    t0 = time.perf_counter()
    v = verify(tid, pre, post, trace, ans)
    dt = time.perf_counter() - t0
    env = Env(); env.reset(t)
    s = env.state()
    v0 = verify(t, s, env.state(), [], None)
    flag = "" if (v == "PASS" and v0 == "FAIL") else "   <-- UNEXPECTED"
    bad += bool(flag)
    print(f"{t:5s} ref={v} noop={v0} verify_time={dt*1000:.1f}ms{flag}")
print("problems:", bad)
