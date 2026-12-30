"""Random junk calls: env.call must never raise and must return JSON-serialisable dicts."""
import json, os, random, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from env import Env, SCHEMAS
from verifier import verify
rnd = random.Random(0)
vals = [None, True, 0, -1, 1.5, 1e308, -1e308, float("inf"), float("nan"), "", "x", "NOT_GIVEN", "1778862600",
        [], {}, [1], {"a": 1}, 1778862600, 1778862600.0, 37.3, -122.0, 10**30, 2026, 13, 59, 60]
names = sorted({p[0] for s in SCHEMAS.values() for p in s}) + ["bogus"]
tools = list(SCHEMAS) + ["nope", None, 5]
e = Env(); e.reset("t16_remove_gone_off"); pre = e.state()
n = 0
for i in range(20000):
    t = rnd.choice(tools)
    args = {k: rnd.choice(vals) for k in rnd.sample(names, rnd.randint(0, 4))}
    if t in SCHEMAS and rnd.random() < 0.5:  # mostly-valid calls
        args = {p[0]: rnd.choice(vals) for p in SCHEMAS[t]}
    if rnd.random() < 0.02:
        args = rnd.choice([None, [], "str", 3])
    r = e.call(t, args)
    json.dumps(r, allow_nan=False) if r["ok"] else json.dumps(r)
    assert set(r) == {"tool", "args", "ok", "result", "error"}
    assert (r["ok"] and r["error"] is None) or (not r["ok"] and isinstance(r["error"], str) and r["result"] is None)
    n += r["ok"]
json.dumps(e.state(), allow_nan=False)
for tid in SCHEMAS and __import__("verifier").TASKS:
    assert verify(tid, pre, e.state(), e.trace, "whatever") in ("PASS", "FAIL")
print("fuzz ok:", n, "successful calls of 20000")
