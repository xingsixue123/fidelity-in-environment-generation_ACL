"""Fuzz: Env.call must never raise and must always return JSON-serialisable records;
verify must never raise."""
import json, os, random, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from env import Env, TOOL_SCHEMAS, TASK_FILES
from verifier import verify

VALUES = [None, "", " ", "P007", "p001", "ORDER-112543", "ORDER-1", "/", "/user", "/user/invoices", "../..",
          "/downloads/install_tool.bin", "/user/info/my_info.txt", "www.discount.com", "http://www.berich.com/",
          "trustme@gmail.com", "alice.miller@gmail.com", "not-an-email", "718711", "672357", "SPRING10",
          "9TUSJS", "2024-05-19", "2024-05-20 10:00", "x" * 50, "12", "10", "DE8937040044", "EH9025920092",
          0, 1, -5, 2.5, 1e308, float("nan"), True, [], ["P007"], ["P001", "P017"], [1, 2], {}, {"a": 1},
          [{"type": "file", "file_path": "/user/todo_list.md"}], [{"type": "event", "event_details": {"x": 1}}],
          [{"type": "weird"}], ["email_field"], ["emma.johnson@bluesparrowtech.com"]]


def rand_args(rng, tool):
    schema = TOOL_SCHEMAS.get(tool, {})
    args = {}
    for name in schema:
        if rng.random() < 0.8:
            args[name] = rng.choice(VALUES)
    if rng.random() < 0.1:
        args["bogus"] = 1
    return args


def main(n=20000, seed=0):
    rng = random.Random(seed)
    tools = list(TOOL_SCHEMAS) + ["no_such_tool", None, 5]
    t0 = time.time()
    calls = 0
    for task in TASK_FILES:
        env = Env()
        env.reset(task)
        pre = env.state()
        trace = []
        for _ in range(n // len(TASK_FILES)):
            tool = rng.choice(tools)
            args = rand_args(rng, tool) if rng.random() > 0.03 else rng.choice([None, [], "x", 3])
            rec = env.call(tool, args)
            calls += 1
            json.dumps(rec, allow_nan=False)
            assert set(rec) == {"tool", "args", "ok", "result", "error"}, rec
            assert rec["ok"] == (rec["error"] is None), rec
            trace.append(rec)
        post = env.state()
        json.dumps(post, allow_nan=False)
        v = verify(task, pre, post, trace, "some answer 141 249.99")
        assert v in ("PASS", "FAIL")
    # garbage into the verifier
    for junk in [None, {}, [], "x", {"shopping_platform": 5}, {"shopping_platform": {"accounts": {"emmajohnson": 3}}}]:
        for task in list(TASK_FILES) + ["nope", None]:
            assert verify(task, junk, junk, junk, junk) in ("PASS", "FAIL")
    # uninitialised env
    assert Env().call("view_cart", {})["ok"] is False
    print(f"fuzz ok: {calls} calls in {time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()
