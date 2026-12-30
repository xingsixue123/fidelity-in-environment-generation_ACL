"""Env.call never crashes; verify never raises and is fast; do-nothing baseline."""
import json, os, random, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from env import Env, TOOL_PARAMS, PRE_STATE_INDEX
from verifier import verify

rng = random.Random(7)
VALUES = [None, "", " ", "x", "P007", "/user", "/", "//a/../b", "[1,2]", "['P007']", 0, -1, 1.5, 2.0, 10**9,
          True, False, float("nan"), [], ["a"], [1], {}, {"type": "file"}, [{"type": "event"}],
          [{"type": "file", "file_id": "1"}], "www.discount.com", "emma.johnson@bluesparrowtech.com",
          "ORDER-104674", "nan", "inf", "SE5902959058"]
tools = list(TOOL_PARAMS) + ["bogus"]
bad = 0
for task in PRE_STATE_INDEX:
    e = Env(); e.reset(task)
    pre = e.state()
    trace = []
    for _ in range(150):
        t = rng.choice(tools)
        params = [p[0] for p in TOOL_PARAMS.get(t, [])] + ["junk"]
        args = {p: rng.choice(VALUES) for p in params if rng.random() < 0.8}
        try:
            r = e.call(t, args)
            json.dumps(r)
            assert set(r) == {"tool", "args", "ok", "result", "error"}
            trace.append(r)
        except Exception as ex:  # noqa
            bad += 1
            print("CRASH", task, t, args, ex)
    post = e.state()
    json.dumps(post)
    for a, b, tr, ans in [(pre, post, trace, None), (None, post, None, 5), (pre, None, [], "x"),
                          ({"x": 1}, {"y": 2}, "junk", None), (pre, pre, [1, None, "z"], "141")]:
        t0 = time.perf_counter()
        v = verify(task, a, b, tr, ans)
        if v not in ("PASS", "FAIL") or time.perf_counter() - t0 > 1.0:
            bad += 1
            print("VERIFY PROBLEM", task, v)
print("garbage task id:", verify("XX", pre, pre, [], None), verify(None, None, None, None, None))

# do-nothing baseline: only UT13 can pass (with the right answer)
for task in PRE_STATE_INDEX:
    e = Env(); e.reset(task)
    s = e.state()
    v = verify(task, s, s, [], "141")
    exp = "PASS" if task == "UT13" else "FAIL"
    if v != exp:
        bad += 1
        print("BASELINE", task, v)
print("fuzz:", "all ok" if not bad else f"{bad} problems")
raise SystemExit(1 if bad else 0)
