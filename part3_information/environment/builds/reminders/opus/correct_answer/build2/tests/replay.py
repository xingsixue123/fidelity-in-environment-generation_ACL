"""Replay solver answer files through Env (+ verifier if present)."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from env import Env

def replay(path, show=False):
    sol = json.load(open(path))
    env = Env(); env.reset(sol["task_id"])
    pre = env.state()
    trace = [env.call(c["tool"], c.get("args", {})) for c in sol["tool_calls"]]
    post = env.state()
    if show:
        for t in trace: print("   ", json.dumps(t)[:300])
    return sol, pre, post, trace

if __name__ == "__main__":
    d = sys.argv[1]
    try:
        from verifier import verify
    except Exception:
        verify = None
    for f in sorted(os.listdir(d)):
        sol, pre, post, trace = replay(os.path.join(d, f), show="-v" in sys.argv)
        v = verify(sol["task_id"], pre, post, trace, sol.get("final_answer")) if verify else "-"
        print(f, v)
