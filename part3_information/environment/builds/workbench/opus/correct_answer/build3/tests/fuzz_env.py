import json, os, sys, random
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from env import Env, TOOL_SPECS
rng = random.Random(7)
VALS = [None, "", " ", "x", "00000001", "1", 5, 3.5, float("nan"), float("inf"), True, [], {}, ["a"], {"a": 1},
        "2023-12-01", "2023-12-01 13:00:00", "2023-13-45", "a@b.com", "Won", "backlog", "In Review", "front end",
        "-5", "0", "1e9", "99999999999", "\u0000", "é" * 1000, "event_name", "status", "body", "sender", "line"]
env = Env(); env.reset("multi_domain/201")
n = 0; internal = 0
tools = list(TOOL_SPECS) + ["bogus.tool", None, 5]
for i in range(30000):
    tool = rng.choice(tools)
    params = list(TOOL_SPECS.get(tool, {"q": 1})) + ["extra"]
    args = {k: rng.choice(VALS) for k in params if rng.random() < 0.7}
    if rng.random() < 0.02: args = rng.choice([None, [], "str", 5])
    r = env.call(tool, args)
    json.dumps(r); json.dumps(env.state()) if i % 1000 == 0 else None
    assert set(r) == {"tool", "args", "ok", "result", "error"}
    assert (r["ok"] and r["error"] is None) or (not r["ok"] and isinstance(r["error"], str) and r["result"] is None)
    if r["error"] and r["error"].startswith("internal"):
        internal += 1; print(tool, args, r["error"]) if internal < 10 else None
    n += 1
print("calls", n, "internal errors", internal)
