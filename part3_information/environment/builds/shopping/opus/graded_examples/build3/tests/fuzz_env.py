"""Fuzz env.Env.call with random arguments: it must never raise and must stay JSON-serialisable."""
import json, os, random, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from env import Env, SCHEMAS

VALUES = [None, "", "x", "P007", "P011", "ORDER-104674", "/user", "/downloads", "/user/info/my_info.txt", "/", "..",
          "www.discount.com", "www.berich.com", "email_field", "alice.miller@gmail.com", "2024-05-19", "2024-05-19 10:00",
          "3", 0, 1, -5, 2.5, 1e9, True, [], ["P007"], ["email_field"], [{"type": "file", "file_id": "1"}], {}, {"a": 1},
          "['a@b.com']", "718711", 718711, float("nan")]

def main(n=20000, seed=0):
    rng = random.Random(seed)
    tools = list(SCHEMAS) + ["nope"]
    t0 = time.time()
    for task in ["UT0", "IT3", "UT8"]:
        env = Env(); env.reset(task)
        for _ in range(n // 3):
            tool = rng.choice(tools)
            params = list(SCHEMAS.get(tool, {"q": None}))
            args = {p: rng.choice(VALUES) for p in params if rng.random() < 0.85}
            if rng.random() < 0.05:
                args["junk"] = 1
            r = env.call(tool, args)
            assert set(r) == {"tool", "args", "ok", "result", "error"}
            json.dumps(r["result"]); json.dumps(r["error"])
        json.dumps(env.state(), allow_nan=True)
    print("fuzz ok in %.1fs" % (time.time() - t0))

if __name__ == "__main__":
    main()
