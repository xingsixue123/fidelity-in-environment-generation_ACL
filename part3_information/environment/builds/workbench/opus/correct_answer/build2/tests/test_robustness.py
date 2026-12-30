"""Fuzz env.call and verifier.verify with malformed input: neither may raise; env output must be JSON."""
import json, os, random, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import env, verifier as V

rng = random.Random(7)
E = env.Env()
# call before reset
r = E.call("calendar.search_events", {}); assert r["ok"] is False and "reset" in r["error"], r
E.reset("calendar/001")
tools = list(env.SCHEMAS) + ["no_such_tool", "", None, 5, "calendar.", "email.send"]
pools = ["", " ", "x", "00000000", "00000256", "99999999", "2023-12-01", "2023-12-01 13:00:00", "2023-13-45",
         "2023-12-01 25:00:00", "-5", "0", "30", "1e9", "nan", "In Progress", "won", "Front end", "a@b.c",
         "not-an-email", "a@b.c, d@e.f", "event_name", "status", "notes", "board", "list_name", "due_date",
         "sender", "sent_date", "<b>&amp;</b>", "éè", "x" * 5000, None, 3, 3.5, True, [], {}, ["a"], {"a": 1}]
params = sorted({p for s in env.SCHEMAS.values() for p in s} | {"bogus", ""})
n = 0
t0 = time.time()
for _ in range(20000):
    tool = rng.choice(tools)
    if rng.random() < 0.05:
        args = rng.choice([None, [], "str", 5, {1: 2}])
    else:
        names = list(env.SCHEMAS.get(tool, {})) if isinstance(tool, str) else []
        args = {}
        for p in (names if rng.random() < 0.7 else rng.sample(params, rng.randint(0, 4))):
            if rng.random() < 0.8:
                args[p] = rng.choice(pools)
    out = E.call(tool, args)
    json.dumps(out)
    assert set(out) == {"tool", "args", "ok", "result", "error"}, out
    assert (out["ok"] and out["error"] is None) or (not out["ok"] and isinstance(out["error"], str) and out["result"] is None), out
    n += 1
    if rng.random() < 0.01:
        E.reset(rng.choice(list(env.TASK_FILES)))
json.dumps(E.state())
print(f"env fuzz: {n} calls OK in {time.time()-t0:.1f}s")

# verifier garbage
E.reset("calendar/001"); pre = E.state()
garbage = [None, {}, [], "x", 5, {"calendar_events": None}, {"calendar_events": {"seed": [1, 2, None]}},
           {"emails": {"seed": {"a": {"body": None}}, "new": {"x": "y"}}}, json.loads(json.dumps(pre))]
cnt = 0
for tid in list(V.CHECKS) + ["nope", None, 3]:
    for p in garbage:
        for q in garbage:
            for tr in (None, [], "trace", [None, {"tool": "analytics.total_visits_count", "ok": True, "result": "{bad"}]):
                v = V.verify(tid, p, q, tr, None)
                assert v in ("PASS", "FAIL"), v
                cnt += 1
print(f"verifier garbage: {cnt} calls OK")
