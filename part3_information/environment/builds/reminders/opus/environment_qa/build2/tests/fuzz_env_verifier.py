"""Random robustness check: Env.call never raises and returns JSON; verify never raises."""
import json, os, random, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from env import Env, SIGNATURES
from verifier import verify

rng = random.Random(1)
VALUES = [None, True, False, 0, 1, -1, 10 ** 30, 1.5, float("nan"), float("inf"), -float("inf"),
          1778862600, 1778862600.0, 315529200.0, 2524604400.0, 2524604400.5, "", "x", "\ud83e",
          "1778862600", [], [1], {}, {"a": 1}, 90, -90, 180.5, "54f20be9-eac3-5e76-8e57-724e48d3d477",
          "Water the plants", 2026, 13, 31, 24, 60]
TOOLS = list(SIGNATURES) + ["send_message", "", None, 5]
tasks = json.load(open(os.path.join(os.environ.get("EDRIFT_PRE_STATES", "<data>/pre_states"), "..", "pre_state_index.json")))
n = 0
for task in tasks:
    e = Env(); e.reset(task); pre = e.state(); trace = []
    for _ in range(300):
        tool = rng.choice(TOOLS)
        params = [p[0] for p in SIGNATURES.get(tool, [])] + ["bogus"]
        args = {k: rng.choice(VALUES) for k in rng.sample(params, rng.randint(0, len(params)))}
        if rng.random() < 0.02:
            args = rng.choice([None, [1], "x", 3])
        before = json.dumps(e.state(), sort_keys=True)
        r = e.call(tool, args)
        n += 1
        assert set(r) == {"tool", "args", "ok", "result", "error"}, r
        json.dumps(r)
        assert (r["ok"] and r["error"] is None) or (not r["ok"] and isinstance(r["error"], str) and r["result"] is None), r
        if not r["ok"] and not (tool == "modify_reminder" and r["error"].startswith("PanicException")):
            assert json.dumps(e.state(), sort_keys=True) == before, (tool, args, r)
        trace.append(r)
    post = e.state(); json.dumps(post)
    for ans in [None, "", "3", 5, ["x"], {"text": "navy"}, "x" * 1000]:
        assert verify(task, pre, post, trace, ans) in ("PASS", "FAIL")
    for junk in [None, {}, [], {"REMINDER": None}, {"REMINDER": {"seed": []}}, 7]:
        assert verify(task, junk, post, trace, "x") == "FAIL"
        assert verify(task, pre, junk, trace, "x") == "FAIL"
print("ok,", n, "random calls")
