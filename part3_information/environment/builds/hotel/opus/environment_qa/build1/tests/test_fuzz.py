"""Random tool calls: env.call never raises, outputs stay JSON-serialisable; verify never raises."""
import json, os, random, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import env as E
import verifier as V

rng = random.Random(7)
VALUES = [None, True, False, 0, -1, 1, 2.5, "x", "", "single", "double", "suite", "101", "102", "107", "108", "110",
          "2024-12-02", "2024-12-03", "2024-12-04", "2024-12-06", "2024-12-4", "12/04/2024", "John Doe", "Jane Smith",
          "dining", "coke", "coffee", "loyalty_points", "credit_card", "upgrade", [], {}, [1], {"a": 1},
          {"type": "passport", "birthday": "1990-01-01"}, [{"name": "coke", "quantity": 2}], [{"name": "coke"}],
          [{"name": "nope", "quantity": 1}], [{"quantity": 1}], ["coke"], 10 ** 6]
ARGNAMES = ["guest_name", "room_type", "check_in_date", "check_out_date", "amount", "old_check_in_date",
            "old_check_out_date", "identification", "key_returned", "reason", "room_id", "order_type",
            "order_items", "payment_method", "bogus"]
tools = list(E.TOOLS) + ["nope", None, 5]
tids = list(V.TASKS)
worst = 0.0
n = 0
for ep in range(400):
    tid = rng.choice(tids)
    e = E.Env(); e.reset(tid); pre = e.state()
    trace = []
    for _ in range(rng.randint(1, 12)):
        tool = rng.choice(tools)
        if tool in E.TOOLS and rng.random() < 0.7:
            import inspect
            params = [p for p in inspect.signature(E.TOOLS[tool]).parameters][1:]
            args = {p: rng.choice(VALUES) for p in params}
            if tid in V.TASKS and rng.random() < 0.5:
                for k, v in V.TASKS[tid][1].items():
                    if k in args:
                        args[k] = v
        else:
            args = {rng.choice(ARGNAMES): rng.choice(VALUES) for _ in range(rng.randint(0, 3))}
            if rng.random() < 0.05:
                args = rng.choice([None, "str", [1]])
        r = e.call(tool, args)
        json.dumps(r)
        assert set(r) == {"tool", "args", "ok", "result", "error"}
        assert isinstance(r["ok"], bool)
        trace.append(r)
        n += 1
    post = e.state()
    json.dumps(post)
    t0 = time.time()
    v = V.verify(tid, pre, post, trace, rng.choice([None, "ok", "single checked-in"]))
    worst = max(worst, time.time() - t0)
    assert v in ("PASS", "FAIL")
print("calls", n, "worst verify %.4fs" % worst)
