"""Replay the reference solutions through the env; print failures; dump traces."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from env import Env, SCHEMAS

SPEC = "<data>/spec"
REF = "<data>/correct_answers"

def check_schemas():
    tools = json.load(open(os.path.join(SPEC, "tools.json")))
    assert len(tools) == len(SCHEMAS) == 39
    for t in tools:
        props = t["parameters"].get("properties", {})
        req = set(t["parameters"].get("required", []))
        mine = SCHEMAS[t["name"]]
        assert set(props) == set(mine), t["name"]
        for n, p in props.items():
            assert bool(mine[n][1]) == (n in req), (t["name"], n)
            nullable = any(a.get("type") == "null" for a in p.get("anyOf", []))
            assert bool(mine[n][2]) == nullable, (t["name"], n)
            if "default" in p:
                assert mine[n][3] == p["default"], (t["name"], n)

def replay(task_id, verbose=False):
    ref = json.load(open(os.path.join(REF, task_id + ".json")))
    env = Env()
    env.reset(task_id)
    pre = env.state()
    trace = [env.call(c["tool"], c.get("args") or {}) for c in ref.get("tool_calls") or []]
    return pre, env.state(), trace, ref.get("final_answer")

if __name__ == "__main__":
    check_schemas()
    print("schemas match tools.json")
    ids = sys.argv[1:] or ["UT%d" % i for i in range(20)] + ["IT%d" % i for i in range(9)]
    for tid in ids:
        pre, post, trace, ans = replay(tid)
        for e in trace:
            if not e["ok"] or len(ids) == 1:
                print(tid, "OK " if e["ok"] else "ERR", e["tool"], json.dumps(e["args"])[:120], "->",
                      (json.dumps(e["result"]) if e["ok"] else e["error"])[:300])
