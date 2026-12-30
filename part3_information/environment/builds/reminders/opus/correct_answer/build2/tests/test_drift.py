"""Shifted / edited pre-states: expectations must be derived from the pre-state."""
import copy, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import env as E
from verifier import verify

base = json.load(open(os.path.join(E.DEFAULT_PRE_STATES, "state_000.json")))
D = 10 * 86400
st = copy.deepcopy(base)
for row in st["REMINDER"]["seed"].values():
    row["creation_timestamp"] += D; row["reminder_timestamp"] += D
for m in st["MESSAGING"]:
    m["creation_timestamp"] += D
NOW = E.DEFAULT_NOW + D   # Mon 2026-05-25 09:30 PDT

def run(task, state, calls, answer=None):
    env = E.Env(); env.load_state(state, task); pre = env.state()
    tr = [env.call(t, a) for t, a in calls]
    assert all(x["ok"] for x in tr), tr
    return verify(task, pre, env.state(), tr, answer)

e = E.Env(); e.load_state(st)
assert e.call("get_current_timestamp", {})["result"] == NOW
ids = {v["content"]: k for k, v in st["REMINDER"]["seed"].items()}
checks = [
    ("t04_add_in_two_hours_laundry", [("add_reminder", {"content": "Move laundry to the dryer", "reminder_timestamp": NOW + 7200})], None, "PASS"),
    ("t04_add_in_two_hours_laundry", [("add_reminder", {"content": "Move laundry to the dryer", "reminder_timestamp": E.DEFAULT_NOW + 7200})], None, "FAIL"),
    # today is Monday -> "Tuesday 7am" is tomorrow, May 26
    ("t03_add_weekday_recycling", [("add_reminder", {"content": "Recycling", "reminder_timestamp": 1779199200.0 + 7 * 86400})], None, "PASS"),
    ("t16_remove_gone_off", [("remove_reminder", {"reminder_id": ids[c]}) for c in
        ["Return library books", "Look for Company SF tickets", "Buy tickets for Merrily next week"]], None, "PASS"),
    ("t20_answer_dentist_when", [], "Thursday, May 28 at 9 AM", "PASS"),
    ("t20_answer_dentist_when", [], "Monday, May 18 at 9 AM", "FAIL"),
]
# plants reminder missing -> t22 now expects an add for Sunday 10am
st2 = copy.deepcopy(base); del st2["REMINDER"]["seed"]["d1aaa5f3-1291-5064-b9e3-d5b514059a69"]
checks2 = [
    ("t22_noop_plants_exist", [("search_reminder", {"content": "plants"}), ("add_reminder", {"content": "Water the plants", "reminder_timestamp": 1779037200.0})], None, "PASS"),
    ("t22_noop_plants_exist", [("search_reminder", {"content": "plants"})], "none", "FAIL"),
]
bad = 0
for state, cs in ((st, checks), (st2, checks2)):
    for task, calls, ans, want in cs:
        got = run(task, state, calls, ans)
        if got != want:
            bad += 1; print("MISMATCH", task, want, got)
print(f"drift: {len(checks) + len(checks2)} cases, {bad} mismatches")
