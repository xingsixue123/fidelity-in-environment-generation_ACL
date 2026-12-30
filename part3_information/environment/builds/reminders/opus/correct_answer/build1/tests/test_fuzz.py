"""Random calls with junk arguments: Env must never raise and must return JSON-serialisable dicts."""
import json, os, random, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from env import Env, TOOL_SCHEMAS, PRE_STATE_INDEX
from verifier import verify

VALS = [None, True, 0, -1, 1.5, 1e308, -1e308, float("inf"), float("nan"), "", "NOT_GIVEN", "abc", "13:00",
        [], {}, [1], {"a": 1}, 1778862600, 1778862600.0, 37.3, -122.0, 2026, 12, 31, 59, 10**20, "54f20be9-eac3-5e76-8e57-724e48d3d477"]
random.seed(0)
tools = list(TOOL_SCHEMAS) + ["nope", "", None, 5]
t0 = time.time(); n = 0
for task in PRE_STATE_INDEX:
    e = Env(); e.reset(task); pre = e.state()
    trace = []
    for _ in range(400):
        tool = random.choice(tools)
        params = list(TOOL_SCHEMAS.get(tool, {})) + ["junk"]
        args = {p: random.choice(VALS) for p in random.sample(params, random.randint(0, len(params)))}
        if random.random() < 0.05: args = random.choice([None, "x", 3, []])
        out = e.call(tool, args)
        json.dumps(out, allow_nan=False) if out["ok"] else json.dumps(out)
        assert set(out) == {"tool", "args", "ok", "result", "error"}
        assert (out["error"] is None) == out["ok"]
        trace.append(out); n += 1
    json.dumps(e.state())
    for ans in [None, "", "3", "x" * 100000, "9:30 am may 15 bathing dress"]:
        t1 = time.time(); v = verify(task, pre, e.state(), trace, ans); assert time.time() - t1 < 0.5
        assert v in ("PASS", "FAIL")
print(f"{n} random calls ok in {time.time()-t0:.1f}s")
