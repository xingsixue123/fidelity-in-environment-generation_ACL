"""Random tool calls: env never crashes, results are JSON-serialisable, verifier never raises."""
import json, os, random, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import env as envmod, verifier

rng = random.Random(0)
VALUES = [None, True, False, 0, -1, 1, 2.5, 240, "240", "", "x", "single", "double", "suite", "penthouse",
          "2024-12-02", "2024-12-03", "2024-12-04", "2024-12-06", "2024-02-30", "12/03/2024", "John Doe",
          "Jane Smith", "101", "108", 101, [], {}, [{"name": "coke", "quantity": 2}], [{"name": "nope"}],
          {"type": "passport", "birthday": "1990-01-01"}, "dining", "loyalty_points", "credit_card", "upgrade",
          [{"name": "coke", "quantity": "2"}], [{"quantity": 1}], ["coke"], {"a": [1, 2]}]
ARGN = ["guest_name", "room_type", "check_in_date", "check_out_date", "amount", "old_check_in_date",
        "old_check_out_date", "identification", "key_returned", "reason", "room_id", "order_type",
        "order_items", "payment_method", "bogus"]
tools = list(envmod.TOOL_NAMES) + ["exit_conversation", "nope"]
tids = list(verifier.TASKS)
worst = 0.0
for ep in range(400):
    tid = rng.choice(tids)
    e = envmod.Env(); e.reset(tid); pre = e.state()
    trace = []
    for _ in range(rng.randint(0, 8)):
        tool = rng.choice(tools)
        args = {k: rng.choice(VALUES) for k in rng.sample(ARGN, rng.randint(0, 7))}
        r = e.call(tool, args)
        json.dumps(r)
        trace.append(r)
    post = e.state(); json.dumps(post)
    t0 = time.time()
    v = verifier.verify(tid, pre, post, trace, rng.choice([None, "ok", "single checked-in"]))
    worst = max(worst, time.time() - t0)
    assert v in ("PASS", "FAIL")
print("fuzz OK, worst verify time %.4fs" % worst)
