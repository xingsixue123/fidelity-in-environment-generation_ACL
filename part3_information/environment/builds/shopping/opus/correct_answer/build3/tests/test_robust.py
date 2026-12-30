import json, os, random, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from env import Env, SCHEMAS
from verifier import verify

VALUES = [None, "", "x", "P007", "ORDER-112543", "/user", "/user/info/my_info.txt", "www.discount.com",
          "../..", "/", 0, -1, 3, 2.5, 1e308, True, [], ["P007"], ["a@b.com"], [{"type": "file"}],
          [{"type": "event", "event_details": {"title": "t"}}], {}, {"a": 1}, "2024-05-19 10:00", "718711",
          float("nan")]

def run(seed, tid):
    rng = random.Random(seed)
    env = Env(); env.reset(tid)
    pre = env.state(); trace = []
    tools = list(SCHEMAS) + ["no_such_tool"]
    for _ in range(300):
        t = rng.choice(tools)
        spec = SCHEMAS.get(t, {"q": None})
        args = {k: rng.choice(VALUES) for k in spec if rng.random() < 0.8}
        if rng.random() < 0.1:
            args["bogus"] = 1
        e = env.call(t, args if rng.random() > 0.03 else rng.choice([None, "str", 5]))
        assert set(e) == {"tool", "args", "ok", "result", "error"}, e
        assert (e["ok"] and e["error"] is None) or (not e["ok"] and isinstance(e["error"], str) and e["result"] == "")
        assert "Internal error" not in (e["error"] or ""), e
        json.dumps(e, allow_nan=False)
        trace.append(e)
    post = env.state()
    json.dumps(post)
    for tid2 in ["UT%d" % i for i in range(20)] + ["IT%d" % i for i in range(9)]:
        assert verify(tid2, pre, post, trace, "x") in ("PASS", "FAIL")
    return post, trace

if __name__ == "__main__":
    e = Env()
    print(e.call("get_balance", {}))
    for s in range(30):
        tid = ["UT0", "IT3", "IT4", "UT7"][s % 4]
        a = run(s, tid); b = run(s, tid)
        assert a == b, "non-deterministic"
    # garbage verifier inputs
    for args in [(None, None, None, None, None), ("UT0", {}, {}, None, None), ("IT3", [], 5, "x", 3),
                 ("UT7", {"shopping_platform": 1}, {"filesystem": []}, [1, None], {"a": 1})]:
        assert verify(*args) == "FAIL"
    os.environ["EDRIFT_PRE_STATES"] = "/nonexistent"
    try:
        Env().reset("UT0"); print("env var ignored!")
    except OSError:
        print("EDRIFT_PRE_STATES honoured")
    print("robustness ok")
