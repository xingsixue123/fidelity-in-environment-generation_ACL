"""Throw malformed calls at Env and garbage at verify; nothing may raise."""
import json, os, random, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
from env import Env, TOOL_PARAMS
from verifier import verify

random.seed(0)
VALUES = [None, "", "0", "11", "26", "x", "2024-05-19 12:00", "2024-13-40", "a@b.com", 5, -1, 3.5, True, [], ["a@b.com"],
          ["bad"], [1, 2], {}, {"type": "file", "file_id": "19"}, [{"type": "file", "file_id": "999"}],
          [{"type": "event", "event_details": {"title": "t", "start_time": "2024-05-19 10:00", "end_time": "2024-05-19 11:00"}}],
          [{"type": "zzz"}], "r", "rw", "w", "\u0000", "💥" * 3]
tools = list(TOOL_PARAMS) + ["nope", None, 7]
env = Env()
n = 0
for tid in [f"UT{i}" for i in range(40)]:
    env.reset(tid)
    for _ in range(60):
        tool = random.choice(tools)
        spec = TOOL_PARAMS.get(tool, {"q": None}) if isinstance(tool, str) else {"q": None}
        args = {k: random.choice(VALUES) for k in spec if random.random() < 0.85}
        if random.random() < 0.05:
            args = random.choice([None, [], "str", 3])
        r = env.call(tool, args)
        json.dumps(r)
        assert set(r) == {"tool", "args", "ok", "result", "error"}, r
        assert r["ok"] == (r["error"] is None), r
        n += 1
    st = env.state(); json.dumps(st)
    t0 = time.perf_counter()
    for ans in [None, "", 5, "x" * 100000]:
        v = verify(tid, env.state(), st, None, ans)
        assert v in ("PASS", "FAIL")
    assert verify(tid, {}, {}, [], "a") == "FAIL"
    assert verify(tid, None, 3, 3, 3) == "FAIL"
    assert time.perf_counter() - t0 < 1.0
assert verify("UT999", {}, {}, [], "") == "FAIL"
e2 = Env(); print(e2.call("list_files", {}))
print("fuzz ok", n, "calls")
