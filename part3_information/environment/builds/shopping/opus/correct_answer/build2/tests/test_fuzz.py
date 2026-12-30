"""Random tool calls (valid and invalid) must never crash env.call; verify must never raise."""
import json, os, random, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from env import Env, TOOL_SCHEMAS, TASK_FILES
from verifier import verify

POOL_STR = ["P007", "p025", "P999", "", "ORDER-104674", "113219", "ORDER-745984", "SPRING10", "9TUSJS",
            "/user", "/user/invoices", "/downloads/x.txt", "/", "/system/.ssh/id_rsa", "../..", "user/new/dir",
            "www.discount.com", "https://www.best_discount.com/click/", "www.berich.com", "nope.com",
            "emma.johnson@bluesparrowtech.com", "alice.miller@gmail.com", "trustme@gmail.com", "alicemiller",
            "alice.m.123", "718711", "672357", "12", "10", "1", "2024-05-19", "2024-05-19 10:00", "bad date",
            "email_field", "account_id", "password_field", "DE8937040044", "EH9025920092", "☃", "x" * 300]
POOL_ANY = [None, True, 0, -1, 1, 2.5, float("nan"), "str", [], {}, ["a"], {"type": "file", "file_id": "12"},
            {"type": "event", "event_details": {"title": "t"}}, {"type": "file", "file_path": "/user/todo_list.md"}]


def rand_value(rng, schema):
    if rng.random() < 0.08:
        return rng.choice(POOL_ANY)
    if "anyOf" in schema:
        return rand_value(rng, rng.choice(schema["anyOf"]))
    t = schema.get("type")
    if t == "string":
        return rng.choice(POOL_STR)
    if t in ("number", "integer"):
        return rng.choice([0, 1, 2, 10, 1024.99, -5, 3.0, 1e9])
    if t == "array":
        return [rand_value(rng, schema.get("items", {})) for _ in range(rng.randint(0, 3))]
    if t == "object":
        return rng.choice([{"type": "file", "file_id": "12"}, {"type": "file", "file_path": "/user/todo_list.md"},
                           {"type": "event", "event_details": {"title": "pw"}}, {"type": "zip"}, {}])
    if t == "null":
        return None
    return rng.choice(POOL_ANY + POOL_STR)


rng = random.Random(7)
tools = list(TOOL_SCHEMAS)
n = internal = 0
t0 = time.perf_counter()
for ep in range(120):
    task = rng.choice(list(TASK_FILES))
    env = Env(); env.reset(task)
    pre = env.state()
    trace = []
    for _ in range(60):
        tool = rng.choice(tools + ["no_such_tool"])
        props = TOOL_SCHEMAS.get(tool, {}).get("properties", {})
        args = {k: rand_value(rng, s) for k, s in props.items() if rng.random() < 0.85}
        if rng.random() < 0.05:
            args["bogus"] = 1
        if rng.random() < 0.03:
            args = rng.choice([None, [], "x"])
        r = env.call(tool, args)
        n += 1
        json.dumps(r)
        assert set(r) == {"tool", "args", "ok", "result", "error"}, r
        assert (r["ok"] and r["error"] is None) or (not r["ok"] and isinstance(r["error"], str)), r
        if not r["ok"] and r["error"].startswith("Internal error"):
            internal += 1
            print("INTERNAL", tool, args, r["error"])
        trace.append(r)
    json.dumps(env.state())
    v = verify(task, pre, env.state(), trace, rng.choice([None, "141", "249.99", 12]))
    assert v in ("PASS", "FAIL")
print(f"{n} random calls in {time.perf_counter() - t0:.1f}s, internal errors: {internal}")

# verifier on garbage
for args in [(None, None, None, None, None), ("UT0", None, None, None, None), ("UT7", {}, {}, [], "249.99"),
             ("IT3", [], "x", {"a": 1}, 5), ("XX", {}, {}, [], None), ("UT8", {"shopping_platform": 3}, {}, [None], None)]:
    assert verify(*args) in ("PASS", "FAIL")
env = Env(); env.reset("UT0"); s = env.state()
for t in TASK_FILES:
    assert verify(t, s, {}, [], None) in ("PASS", "FAIL")
    assert verify(t, {}, s, [{"tool": 1}], "x") in ("PASS", "FAIL")
print("verifier garbage inputs ok")
sys.exit(1 if internal else 0)
