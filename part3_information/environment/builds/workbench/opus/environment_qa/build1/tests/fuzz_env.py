import sys, json, random, time
import os; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import env as E
from verifier import verify, expected
rnd = random.Random(1)
vals = [None, "", "x", 5, 30.0, True, ["a@x.com","b@x.com"], {"k":1}, "00000299", "00000499", "00000199", "2023-12-01", "2023-02-30",
        "tomorrow", "2023-12-01T13:00", "raj.patel@atlas.com", "Backlog", "Front end", "Lead", "status", "list_name", "event_start",
        "duration", "assigned_to_email", "1 hour", "-30", "subject", "body", "sender", "sent_date", "None", "a", "total_visits", "bar"]
e = E.Env(); e.reset("email/054")
params = {n: E._TOOLS[n][1] for n in E.TOOL_NAMES}
n_ok = 0
for i in range(30000):
    tool = rnd.choice(E.TOOL_NAMES + ["bogus", None, 7])
    ps = params.get(tool, ["zzz"]) + ["zzz"]
    args = {p: rnd.choice(vals) for p in rnd.sample(ps, rnd.randint(0, len(ps)))}
    r = e.call(tool, args)
    json.dumps(r)
    assert set(r) == {"tool","args","ok","result","error"}
    assert (r["ok"] and r["error"] is None) or (not r["ok"] and isinstance(r["error"], str) and r["result"] is None), r
    n_ok += r["ok"]
    if i % 3000 == 0:
        json.dumps(e.state())
print("fuzz ok", n_ok)
# timing
import test_env_verifier as T
worst = 0
for task, calls in T.GOLD.items():
    env = E.Env(); env.reset(task); pre = env.state(); tr = [env.call(t, a) for t, a in calls]; post = env.state()
    t0 = time.perf_counter(); v = verify(task, pre, post, tr, None); dt = time.perf_counter() - t0
    worst = max(worst, dt)
print("worst verify %.4fs" % worst)
