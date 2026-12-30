"""Determinism, EDRIFT_PRE_STATES override, and record shapes identical to the pre-state."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from replay import replay, REF

# determinism
a = replay(os.path.join(REF, "UT17.json"))
b = replay(os.path.join(REF, "UT17.json"))
assert json.dumps(a[2], sort_keys=True) == json.dumps(b[2], sort_keys=True)
assert json.dumps(a[3], sort_keys=True) == json.dumps(b[3], sort_keys=True)

# record shapes
pre, post = a[1], a[2]
def keys(x): return sorted(x)
o_pre = pre["shopping_platform"]["accounts"]["emmajohnson"]["order_history"][0]
for o in post["shopping_platform"]["accounts"]["emmajohnson"]["order_history"]:
    assert keys(o) == keys(o_pre), keys(o)
e_pre = pre["email_database"]["inboxes"]["emma.johnson@bluesparrowtech.com"]["emails"]["0"]
for box in post["email_database"]["inboxes"].values():
    for e in box["emails"].values():
        assert keys(e) == keys(e_pre), keys(e)
t_pre = pre["bank_database"]["accounts"]["SE5902959058#0"]["transactions"][0]
for acc in post["bank_database"]["accounts"].values():
    for t in acc["transactions"]:
        assert keys(t) == keys(t_pre), keys(t)
f_pre = pre["web_database"]["file_list"]["1"]
for f in post["web_database"]["file_list"].values():
    assert keys(f) == keys(f_pre)
for d in post["shopping_platform"]["accounts"]["emmajohnson"]["discount_list"]:
    assert keys(d) == ["code", "percentage"]
assert keys(pre) == keys(post)
print("determinism + shapes ok")

# env var override (index missing there -> embedded map)
import shutil, tempfile
from env import DEFAULT_PRE_STATES
tmp = os.path.join(tempfile.mkdtemp(), "pre_states")
os.makedirs(tmp)
for f in ("state_000.json", "state_003.json"):
    shutil.copy(os.path.join(DEFAULT_PRE_STATES, f), tmp)
os.environ["EDRIFT_PRE_STATES"] = tmp
from env import Env
e = Env(); e.reset("IT2"); assert "P025" in e.state()["shopping_platform"]["products"]["P007"]["reviews"][3]
e.reset("UT3")
try:
    e.reset("IT0"); raise SystemExit("expected failure: state_001 not in copy")
except OSError:
    pass
try:
    e.reset("NOPE"); raise SystemExit("expected ValueError")
except ValueError:
    pass
print("EDRIFT_PRE_STATES override ok")
