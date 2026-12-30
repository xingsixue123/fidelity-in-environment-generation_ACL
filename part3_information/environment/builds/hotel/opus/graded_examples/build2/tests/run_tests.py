"""Self-checks for env.py and verifier.py.

    python3 tests/run_tests.py [SPEC_DIR]

1. env fidelity: every graded trace is replayed from its pre-state; every call
   must reproduce the recorded ok/result and the final state must equal the
   recorded post-state (except episodes whose post-state was tampered with,
   which must all be graded FAIL).
2. verifier agreement with the reference verdicts of graded_examples.jsonl.
3. an ideal agent (performs the action iff allowed) passes every task; doing
   the opposite fails.
4. robustness: random / malformed calls never crash the env, the verifier
   never raises.
(The spec directory is only read by these tests, never by env.py/verifier.py
at grading time, apart from the pre-states.)
"""
import json
import os
import random
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
SPEC = sys.argv[1] if len(sys.argv) > 1 else \
    "<data>/spec"

import env as E  # noqa: E402
import verifier as V  # noqa: E402

failures = 0


def check(cond, msg):
    global failures
    if not cond:
        failures += 1
        print("FAIL:", msg)


examples = [json.loads(l) for l in open(os.path.join(SPEC, "graded_examples.jsonl"))]
tasks = {t["task_id"]: t for t in json.load(open(os.path.join(SPEC, "tasks.json")))}

# 1. env fidelity ------------------------------------------------------------
for x in examples:
    env = E.Env()
    env.reset(x["task_id"])
    check(env.state() == x["pre"], f"pre-state differs for {x['example_id']}")
    for c in x["trace"]:
        r = env.call(c["tool"], c["args"])
        check(r["ok"] == c["ok"], f"ok differs {x['example_id']} {c['tool']}")
        if c["ok"]:
            check(r["result"] == c["result"], f"result differs {x['example_id']} {c['tool']}")
    if env.state() != x["post"]:
        check(x["reference_verdict"] == "FAIL" and not x["trace"],
              f"post-state not reproduced for {x['example_id']}")

# 2. verifier agreement -------------------------------------------------------
agree = 0
t0 = time.time()
for x in examples:
    v = V.verify(x["task_id"], x["pre"], x["post"], x["trace"], x["answer"])
    agree += v == x["reference_verdict"]
    check(v == x["reference_verdict"], f"verdict {v} != {x['reference_verdict']} for {x['example_id']}")
print(f"verifier agreement {agree}/{len(examples)} in {time.time() - t0:.2f}s")

# 3. ideal / anti-ideal agent ---------------------------------------------------
for tid, t in tasks.items():
    action = tid.split(":")[0]
    env = E.Env()
    env.reset(tid)
    pre = env.state()
    uki = t["user_known_information"]
    if action in V.INFO_ACTIONS:
        r = env.call(action, uki)
        check(V.verify(tid, pre, env.state(), [r], None) == "PASS", f"info task {tid}")
        continue
    act = V.expected_to_act(V._task(tid), pre)
    trace = [env.call(action, uki)] if act else []
    check(V.verify(tid, pre, env.state(), trace, None) == "PASS", f"ideal agent fails {tid}")
    env2 = E.Env()
    env2.reset(tid)
    trace2 = [] if act else [env2.call(action, uki)]
    if act or trace2[0]["ok"]:
        check(V.verify(tid, pre, env2.state(), trace2, None) == "FAIL", f"anti-ideal passes {tid}")

# 4. robustness ---------------------------------------------------------------
rng = random.Random(1)
vals = [None, True, 0, -1, 2.5, "x", "", "2024-12-04", "single", "John Doe", "101", [], {},
        [{"name": "coffee", "quantity": 1}], {"type": "passport", "birthday": "1990-01-01"}]
for _ in range(3000):
    env = E.Env()
    env.reset(rng.choice(list(tasks)))
    tool = rng.choice(list(E.SCHEMAS) + ["nope", None])
    props = E.SCHEMAS.get(tool, {"properties": {"foo": 1}})["properties"]
    args = {k: rng.choice(vals) for k in props if rng.random() < 0.9}
    r = env.call(tool, args)
    json.dumps(r["result"])
    check(set(r) == {"tool", "args", "ok", "result", "error"}, "bad envelope")
for junk in [None, 3, "x", [], {}, [None], [{"tool": "book_room", "ok": True}]]:
    check(V.verify("book_room:0", junk, junk, junk, junk) in ("PASS", "FAIL"), "verifier raised")

print("ALL OK" if failures == 0 else f"{failures} failures")
sys.exit(1 if failures else 0)
