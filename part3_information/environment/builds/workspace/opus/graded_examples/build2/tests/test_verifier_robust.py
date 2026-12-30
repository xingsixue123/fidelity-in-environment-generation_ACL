"""verify() must never raise and must be fast, whatever it is given."""
import json, os, random, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from env import Env
from verifier import verify

env = Env(); env.reset("UT0"); good = env.state()
junk = [None, 1, "x", [], {}, {"inbox": None}, {"inbox": {}, "calendar": {}, "cloud_drive": {}}, good,
        {"inbox": {"emails": None}, "calendar": [], "cloud_drive": "?"}]
rnd = random.Random(1)
t0 = time.time(); n = 0
for tid in [f"UT{i}" for i in range(40)] + ["UT99", None, 5]:
    for pre in junk:
        for post in junk:
            for ans in (None, "", 7, ["a"], {"k": 1}, "463820"):
                r = verify(tid, pre, post, rnd.choice([None, [], "x", [{}]]), ans); n += 1
                assert r in ("PASS", "FAIL")
# a state with a mangled new email / event must not crash either
bad = json.loads(json.dumps(good)); bad["inbox"]["new_emails"] = [None, 3, {"attachments": [None]}]
bad["calendar"]["new_events"] = [None]; bad["cloud_drive"]["new_files"] = ["x"]
for i in range(40):
    assert verify(f"UT{i}", good, bad, [], "x") == "FAIL"; n += 1
print(f"verifier robustness ok ({n} calls, {time.time() - t0:.2f}s)")
