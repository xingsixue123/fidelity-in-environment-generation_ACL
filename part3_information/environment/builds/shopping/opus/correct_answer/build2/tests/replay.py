"""Replay reference solutions (one JSON file per task: {task_id, tool_calls:[{tool,args}], final_answer})."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from env import Env

REF = "<data>/correct_answers"


def replay(path, verbose=False):
    d = json.load(open(path))
    env = Env()
    env.reset(d["task_id"])
    pre = env.state()
    trace = []
    for c in d["tool_calls"]:
        r = env.call(c["tool"], c.get("args", {}))
        trace.append(r)
        if verbose:
            res = r["result"] if r["ok"] else "ERROR: " + str(r["error"])
            print(f"  {c['tool']} {json.dumps(c.get('args'))[:120]}\n     -> {json.dumps(res)[:400]}")
    return d["task_id"], pre, env.state(), trace, d.get("final_answer")


if __name__ == "__main__":
    tasks = sys.argv[1:] or sorted(f[:-5] for f in os.listdir(REF))
    for t in tasks:
        print("=====", t)
        replay(os.path.join(REF, t + ".json"), verbose=True)
