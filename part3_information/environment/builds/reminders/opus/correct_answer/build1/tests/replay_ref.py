"""Replay the reference answers through Env and print the traces (debug helper)."""
import glob, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from env import Env

REF = "<data>/correct_answers"

def replay(path, show=False):
    sub = json.load(open(path))
    e = Env(); e.reset(sub["task_id"])
    pre = e.state()
    trace = [e.call(c["tool"], c.get("args", {})) for c in sub["tool_calls"]]
    post = e.state()
    if show:
        print("==", sub["task_id"])
        for t in trace:
            r = t["result"]
            if isinstance(r, list): r = [x.get("content") for x in r]
            print("  ", t["tool"], json.dumps(t["args"]), "->", t["ok"], r if t["ok"] else t["error"])
    return sub, pre, post, trace

if __name__ == "__main__":
    for p in sorted(glob.glob(REF + "/*.json")):
        replay(p, show=True)
