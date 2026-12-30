import json, sys, os, copy
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from env import Env
import verifier as V

def diff(a, b, path=""):
    out = []
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a: out.append(f"+ {path}/{k} = {json.dumps(b[k])}")
            elif k not in b: out.append(f"- {path}/{k} (was {json.dumps(a[k])})")
            else: out += diff(a[k], b[k], f"{path}/{k}")
    elif a != b:
        out.append(f"~ {path}: {json.dumps(a)} -> {json.dumps(b)}")
    return out

if __name__ == "__main__":
    for tid in sys.argv[1:]:
        e = Env(); e.reset(tid); pre = e.state()
        k = V._TASKS[tid]["known"]; a = V._TASKS[tid]["action"]
        r = e.call(a, copy.deepcopy(k))
        print("=====", tid, "->", r["ok"], r["result"])
        for l in diff(pre, e.state()): print("   ", l)
