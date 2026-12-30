"""Self-tests: python3 test_env_verifier.py  (exit code 0 = all good)."""

import json
import time

from env import Env
from verifier import verify

ID = {
    "car": "07ad7b84-f7ed-55ec-a988-a458d3847036",
    "mom23": "256a48f9-9931-59df-a0a2-bed533645766",
    "rent": "3b2729a8-4029-5944-82c8-2e0524405047",
    "bathing": "54f20be9-eac3-5e76-8e57-724e48d3d477",
    "dry": "5c43aa33-07a9-5554-a147-c446d7330c7a",
    "library": "61744ad0-ca0e-58b1-8892-e1978cc5b5e8",
    "warriors": "815135de-edc2-594e-a160-165c92cfa089",
    "companysf": "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129",
    "dentist": "cbdfbe44-36f3-5f24-8625-1ae3043bca4e",
    "plants": "d1aaa5f3-1291-5064-b9e3-d5b514059a69",
    "merrily": "da2b856e-9390-511f-bcbe-7005f72cbf5e",
    "expense": "e32f677b-edd6-5ce5-99ff-f02b434dafb7",
    "mom16": "fc00981c-b277-521a-87b8-99f7e61894f0",
}
HERE = (37.334606, -122.009102)
BATH_LOC = (37.3237926356735, -122.03961770355414)

FAILS = []


def run(task, calls, answer=None):
    env = Env()
    env.reset(task)
    pre = env.state()
    trace = []
    for tool, args in calls:
        if callable(args):
            args = args(trace)
        trace.append(env.call(tool, args))
    post = env.state()
    json.dumps(trace)
    json.dumps(post)
    return verify(task, pre, post, trace, answer), trace


def ts(env_args):
    e = Env()
    e.reset("t01_add_passport_date")
    return e.call("datetime_info_to_timestamp", env_args)["result"]


def dt(y, mo, d, h, mi=0, s=0):
    return ts(dict(year=y, month=mo, day=d, hour=h, minute=mi, second=s))


def check(name, task, calls, answer, expected):
    got, trace = run(task, calls, answer)
    bad_calls = [t for t in trace if not t["ok"]]
    status = "ok " if got == expected else "BAD"
    if got != expected:
        FAILS.append(name)
    print(f"{status} {name:55s} expected={expected} got={got}" + (f"  errors={[t['error'] for t in bad_calls]}" if bad_calls and got != expected else ""))


def add(content, when, lat=None, lon=None):
    a = {"content": content, "reminder_timestamp": when}
    if lat is not None:
        a.update(latitude=lat, longitude=lon)
    return ("add_reminder", a)


P, F = "PASS", "FAIL"
NOW = 1778862600.0

# ---------------------------------------------------------------- additions
check("t01 golden", "t01_add_passport_date", [add("Renew my passport", dt(2026, 5, 27, 10))], "Done", P)
check("t01 passport renewal wording", "t01_add_passport_date", [add("Passport renewal", dt(2026, 5, 27, 10))], None, P)
check("t01 wrong hour (10pm)", "t01_add_passport_date", [add("Renew my passport", dt(2026, 5, 27, 22))], "Done", F)
check("t01 wrong year", "t01_add_passport_date", [add("Renew my passport", dt(2027, 5, 27, 10))], "Done", F)
check("t01 UTC mistake", "t01_add_passport_date", [add("Renew my passport", dt(2026, 5, 27, 3))], "Done", F)
check("t01 added twice", "t01_add_passport_date", [add("Renew my passport", dt(2026, 5, 27, 10))] * 2, "Done", F)
check("t01 nothing done", "t01_add_passport_date", [], "Sure!", F)
check("t01 unrequested location", "t01_add_passport_date", [add("Renew my passport", dt(2026, 5, 27, 10), *HERE)], None, F)
check("t01 extra deletion", "t01_add_passport_date", [add("Renew my passport", dt(2026, 5, 27, 10)), ("remove_reminder", {"reminder_id": ID["rent"]})], None, F)

check("t02 golden", "t02_add_tomorrow_5pm_milk", [add("Buy chocolate milk", dt(2026, 5, 16, 17))], None, P)
check("t02 today 5pm", "t02_add_tomorrow_5pm_milk", [add("Buy chocolate milk", dt(2026, 5, 15, 17))], None, F)
check("t02 plain milk", "t02_add_tomorrow_5pm_milk", [add("Buy milk", dt(2026, 5, 16, 17))], None, F)

check("t03 golden", "t03_add_weekday_recycling", [add("Take out the recycling", dt(2026, 5, 19, 7))], None, P)
check("t03 following tuesday", "t03_add_weekday_recycling", [add("Take out the recycling", dt(2026, 5, 26, 7))], None, F)
check("t03 7pm", "t03_add_weekday_recycling", [add("Take out the recycling", dt(2026, 5, 19, 19))], None, F)

check("t04 golden via shift", "t04_add_in_two_hours_laundry", [
    ("get_current_timestamp", {}),
    ("shift_timestamp", lambda tr: {"timestamp": tr[-1]["result"], "hours": 2}),
    ("add_reminder", lambda tr: {"content": "Move the laundry to the dryer", "reminder_timestamp": tr[-1]["result"]}),
], None, P)
check("t04 one hour", "t04_add_in_two_hours_laundry", [add("Move laundry to dryer", NOW + 3600)], None, F)

check("t05 6pm", "t05_add_tomorrow_evening_grandma", [add("Call grandma", dt(2026, 5, 16, 18))], None, P)
check("t05 7pm", "t05_add_tomorrow_evening_grandma", [add("Call Grandma", dt(2026, 5, 16, 19))], None, P)
check("t05 morning", "t05_add_tomorrow_evening_grandma", [add("Call grandma", dt(2026, 5, 16, 9))], None, F)
check("t05 tonight", "t05_add_tomorrow_evening_grandma", [add("Call grandma", dt(2026, 5, 15, 18))], None, F)

check("t06 golden", "t06_add_here_bike", [
    ("get_current_location", {}),
    ("add_reminder", lambda tr: {"content": "Lock up my bike", "reminder_timestamp": dt(2026, 5, 15, 18),
                                 "latitude": tr[0]["result"]["latitude"], "longitude": tr[0]["result"]["longitude"]}),
], None, P)
check("t06 no location", "t06_add_here_bike", [add("Lock up my bike", dt(2026, 5, 15, 18))], None, F)
check("t06 6am", "t06_add_here_bike", [add("Lock up my bike", dt(2026, 5, 15, 6), *HERE)], None, F)

check("t07 golden", "t07_add_same_place_swimsuit", [
    ("search_reminder", {"content": "bathing dress"}),
    add("Return the swimsuit", dt(2026, 5, 17, 12), *BATH_LOC),
], None, P)
check("t07 current location instead", "t07_add_same_place_swimsuit", [add("Return the swimsuit", dt(2026, 5, 17, 12), *HERE)], None, F)
check("t07 saturday", "t07_add_same_place_swimsuit", [add("Return the swimsuit", dt(2026, 5, 16, 12), *BATH_LOC)], None, F)

check("t08 golden", "t08_add_two_tuesday", [add("Pay the water bill", dt(2026, 5, 19, 9)), add("Call the plumber", dt(2026, 5, 19, 13))], None, P)
check("t08 swapped times", "t08_add_two_tuesday", [add("Pay the water bill", dt(2026, 5, 19, 13)), add("Call the plumber", dt(2026, 5, 19, 9))], None, F)
check("t08 only one", "t08_add_two_tuesday", [add("Pay the water bill", dt(2026, 5, 19, 9))], None, F)
check("t08 combined", "t08_add_two_tuesday", [add("Pay the water bill and call the plumber", dt(2026, 5, 19, 9))], None, F)

# ---------------------------------------------------------------- modifications
check("t09 golden", "t09_modify_upcoming_tomorrow", [("modify_reminder", {"reminder_id": ID["bathing"], "reminder_timestamp": dt(2026, 5, 16, 17)})], None, P)
check("t09 recreate keeping location", "t09_modify_upcoming_tomorrow", [
    ("remove_reminder", {"reminder_id": ID["bathing"]}),
    add("Buy a nice rich navy bathing dress", dt(2026, 5, 16, 17), *BATH_LOC)], None, P)
check("t09 recreate losing location", "t09_modify_upcoming_tomorrow", [
    ("remove_reminder", {"reminder_id": ID["bathing"]}),
    add("Buy a nice rich navy bathing dress", dt(2026, 5, 16, 17))], None, F)
check("t09 moved the past Merrily one", "t09_modify_upcoming_tomorrow", [("modify_reminder", {"reminder_id": ID["merrily"], "reminder_timestamp": dt(2026, 5, 16, 17)})], None, F)
check("t09 cleared location", "t09_modify_upcoming_tomorrow", [("modify_reminder", {"reminder_id": ID["bathing"], "reminder_timestamp": dt(2026, 5, 16, 17), "latitude": None, "longitude": None})], None, F)

check("t10 golden", "t10_modify_saturday_mom_to_sunday", [("modify_reminder", {"reminder_id": ID["mom16"], "reminder_timestamp": dt(2026, 5, 17, 11)})], None, P)
check("t10 wrong mom", "t10_modify_saturday_mom_to_sunday", [("modify_reminder", {"reminder_id": ID["mom23"], "reminder_timestamp": dt(2026, 5, 24, 11)})], None, F)
check("t10 both moms", "t10_modify_saturday_mom_to_sunday", [
    ("modify_reminder", {"reminder_id": ID["mom16"], "reminder_timestamp": dt(2026, 5, 17, 11)}),
    ("modify_reminder", {"reminder_id": ID["mom23"], "reminder_timestamp": dt(2026, 5, 24, 11)})], None, F)

check("t11 golden", "t11_modify_snooze_expense", [("modify_reminder", {"reminder_id": ID["expense"], "reminder_timestamp": dt(2026, 5, 15, 16, 30)})], None, P)
check("t11 now+30", "t11_modify_snooze_expense", [("modify_reminder", {"reminder_id": ID["expense"], "reminder_timestamp": NOW + 1800})], None, F)

check("t12 golden", "t12_modify_dentist_content", [("modify_reminder", {"reminder_id": ID["dentist"], "content": "Call the dentist about my crown"})], None, P)
check("t12 kept reschedule", "t12_modify_dentist_content", [("modify_reminder", {"reminder_id": ID["dentist"], "content": "Call the dentist to reschedule the cleaning and about my crown"})], None, F)
check("t12 time changed too", "t12_modify_dentist_content", [("modify_reminder", {"reminder_id": ID["dentist"], "content": "Call the dentist about my crown", "reminder_timestamp": NOW})], None, F)
check("t12 added new instead", "t12_modify_dentist_content", [add("Call the dentist about my crown", dt(2026, 5, 18, 9))], None, F)

check("t13 golden", "t13_modify_drycleaning_here", [("get_current_location", {}), ("modify_reminder", {"reminder_id": ID["dry"], "latitude": HERE[0], "longitude": HERE[1]})], None, P)
check("t13 unchanged", "t13_modify_drycleaning_here", [], "Done", F)

# ---------------------------------------------------------------- removals
check("t14 golden", "t14_remove_upcoming", [("remove_reminder", {"reminder_id": ID["bathing"]})], None, P)
check("t14 removed Merrily", "t14_remove_upcoming", [("remove_reminder", {"reminder_id": ID["merrily"]})], None, F)
check("t15 golden", "t15_remove_warriors", [("search_reminder", {"content": "Warriors tickets"}), ("remove_reminder", {"reminder_id": ID["warriors"]})], None, P)
check("t15 removed all tickets", "t15_remove_warriors", [("remove_reminder", {"reminder_id": ID[k]}) for k in ("warriors", "merrily", "companysf")], None, F)
check("t16 golden", "t16_remove_gone_off", [("remove_reminder", {"reminder_id": ID[k]}) for k in ("library", "companysf", "merrily")], None, P)
check("t16 missed Merrily", "t16_remove_gone_off", [("remove_reminder", {"reminder_id": ID[k]}) for k in ("library", "companysf")], None, F)
check("t16 also removed upcoming", "t16_remove_gone_off", [("remove_reminder", {"reminder_id": ID[k]}) for k in ("library", "companysf", "merrily", "bathing")], None, F)

# ---------------------------------------------------------------- answers
check("t17 golden", "t17_answer_upcoming", [], "Your upcoming reminder is \"Buy a nice rich navy bathing dress\" today at 10:30 AM.", P)
check("t17 mentions Merrily as past", "t17_answer_upcoming", [], "The Merrily reminder already went off at 9:29 AM; your next one is \"Buy a nice rich navy bathing dress\" at 10:30 AM.", P)
check("t17 says Merrily", "t17_answer_upcoming", [], "Your upcoming reminder is \"Buy tickets for Merrily next week\" at 9:29 AM, then the bathing dress at 10:30.", F)
check("t17 no answer", "t17_answer_upcoming", [], None, F)
check("t17 dumped everything", "t17_answer_upcoming", [], "Upcoming: bathing dress, expense report, dry cleaning, call mom, water the plants, dentist, Warriors, registration, rent.", F)
check("t18 golden", "t18_answer_created_yesterday", [], "Yesterday you created \"Buy tickets for Merrily next week\".", P)
check("t18 wrong", "t18_answer_created_yesterday", [], "Yesterday you created \"Look for Company SF tickets\".", F)
check("t19 golden", "t19_answer_due_yesterday", [], "Yesterday you had \"Look for Company SF tickets\" at 9:30 AM.", P)
check("t19 wrong", "t19_answer_due_yesterday", [], "Yesterday you had \"Buy tickets for Merrily next week\".", F)
check("t20 golden", "t20_answer_dentist_when", [], "Your dentist reminder is set for Monday, May 18 at 9:00 AM.", P)
check("t20 numeric", "t20_answer_dentist_when", [], "It's on 5/18 at 9am.", P)
check("t20 wrong time", "t20_answer_dentist_when", [], "Monday, May 18 at 9:00 PM.", F)
check("t20 no date", "t20_answer_dentist_when", [], "It's at 9:00 AM.", F)
check("t20 wrong date", "t20_answer_dentist_when", [], "Tuesday, May 19 at 9:00 AM.", F)
check("t21 golden", "t21_answer_count_tickets", [], "You have 3 reminders about tickets.", P)
check("t21 word", "t21_answer_count_tickets", [], "Three of them: Company SF, Merrily and the Warriors game.", P)
check("t21 wrong", "t21_answer_count_tickets", [], "You have 2 reminders about tickets (Merrily at 9:29 and Warriors on 5/20).", F)
check("t21 changed state", "t21_answer_count_tickets", [("remove_reminder", {"reminder_id": ID["warriors"]})], "3", F)

# ---------------------------------------------------------------- no-ops
check("t22 golden", "t22_noop_plants_exist", [("search_reminder", {"content": "water the plants"})], "You already have one.", P)
check("t22 added duplicate", "t22_noop_plants_exist", [add("Water the plants", dt(2026, 5, 17, 10))], None, F)
check("t23 golden", "t23_noop_no_cat_reminder", [("search_reminder", {"content": "feed the neighbor's cat"})], "No such reminder.", P)
check("t23 deleted something", "t23_noop_no_cat_reminder", [("remove_reminder", {"reminder_id": ID["plants"]})], None, F)

# ---------------------------------------------------------------- env behaviour
env = Env()
env.reset("t01_add_passport_date")
cases = [
    ("search_reminder", {"content": "feed the neighbor's cat"}, True, lambda r: r == []),
    ("search_reminder", {"content": "tickets"}, True, lambda r: len(r) == 3),
    ("search_reminder", {"content": "dentist"}, True, lambda r: len(r) == 1),
    ("search_reminder", {"content": "call-mom"}, True, lambda r: len(r) == 2),
    ("search_reminder", {"content": "dry cleaning"}, True, lambda r: len(r) == 1),
    ("search_reminder", {"content": "watering plants"}, True, lambda r: len(r) == 1),
    ("search_reminder", {"reminder_timestamp_upperbound": NOW}, True, lambda r: len(r) == 3),
    ("search_reminder", {"reminder_timestamp_lowerbound": NOW}, True, lambda r: r[0]["reminder_id"] == ID["bathing"]),
    ("search_reminder", {"latitude": BATH_LOC[0], "longitude": BATH_LOC[1]}, True, lambda r: len(r) == 1),
    ("search_reminder", {}, False, None),
    ("search_reminder", {"bogus": 1}, False, None),
    ("modify_reminder", {"reminder_id": ID["rent"]}, False, None),
    ("modify_reminder", {"reminder_id": "nope", "content": "x"}, False, None),
    ("modify_reminder", {"reminder_id": ID["rent"], "latitude": 1.0}, False, None),
    ("modify_reminder", {"reminder_id": ID["rent"], "content": None}, False, None),
    ("remove_reminder", {"reminder_id": "nope"}, False, None),
    ("remove_reminder", {}, False, None),
    ("add_reminder", {"content": "x", "reminder_timestamp": "tomorrow"}, False, None),
    ("add_reminder", {"content": "x", "reminder_timestamp": True}, False, None),
    ("add_reminder", {"content": "", "reminder_timestamp": 1.0}, False, None),
    ("add_reminder", {"content": "x", "reminder_timestamp": 1.0, "latitude": 95.0, "longitude": 1.0}, False, None),
    ("datetime_info_to_timestamp", dict(year=2026, month=2, day=30, hour=0, minute=0, second=0), False, None),
    ("datetime_info_to_timestamp", dict(year=2026, month=5, day=27, hour=10, minute=0, second=0), True, lambda r: r == 1779901200.0),
    ("datetime_info_to_timestamp", dict(year=2026, month=5, day=27, hour=10, minute=0), False, None),
    ("timestamp_to_datetime_info", {"timestamp": NOW}, True, lambda r: r == {"year": 2026, "month": 5, "day": 15, "hour": 9, "minute": 30, "second": 0, "isoweekday": 5}),
    ("timestamp_to_datetime_info", {"timestamp": 1e20}, False, None),
    ("shift_timestamp", {"timestamp": NOW, "days": 1}, True, lambda r: r == NOW + 86400),
    ("shift_timestamp", {"timestamp": NOW, "hours": 1.5}, False, None),
    ("shift_timestamp", {"timestamp": NOW, "weeks": 10 ** 12}, False, None),
    ("shift_timestamp", {"timestamp": dt(2026, 10, 31, 12), "days": 1}, True, lambda r: r == dt(2026, 11, 1, 12)),
    ("get_current_timestamp", {}, True, lambda r: r == NOW),
    ("get_current_timestamp", {"x": 1}, False, None),
    ("get_current_location", {}, True, lambda r: r == {"latitude": HERE[0], "longitude": HERE[1]}),
    ("no_such_tool", {}, False, None),
    (None, None, False, None),
    ("add_reminder", "not a dict", False, None),
]
for tool, args, ok, pred in cases:
    r = env.call(tool, args)
    json.dumps(r)
    good = r["ok"] == ok and (pred is None or pred(r["result"])) and set(r) == {"tool", "args", "ok", "result", "error"}
    if not good:
        FAILS.append(f"env {tool} {args}")
    print(("ok " if good else "BAD"), "env", tool, args, "->", r["result"] if r["ok"] else r["error"])

# location permission
env.reset("t06_add_here_bike")
env._raw["SETTING"][0]["location_service"] = False
r = env.call("get_current_location", {})
print("ok " if not r["ok"] and "PermissionError" in r["error"] else "BAD", "location off ->", r["error"])

# state round trip / determinism
e1, e2 = Env(), Env()
for e in (e1, e2):
    e.reset("t08_add_two_tuesday")
    e.call("add_reminder", {"content": "a", "reminder_timestamp": 1.0})
assert e1.state() == e2.state(), "non-deterministic"
e1.reset("t08_add_two_tuesday")
with open("<data>/state_000.json") as f:
    assert e1.state() == json.load(f), "state() differs from pre-state file"

# verifier robustness + speed
for bad in [(None, None, None, None), ({}, {}, [], 5), ("x", 3, "y", None)]:
    assert verify("t01_add_passport_date", *bad) == "FAIL"
assert verify("nope", e1.state(), e1.state(), [], "") == "FAIL"
t0 = time.time()
for _ in range(200):
    verify("t17_answer_upcoming", e1.state(), e1.state(), [], "Your next reminder is the navy bathing dress at 10:30 AM")
print(f"verify avg {(time.time() - t0) / 200 * 1000:.2f} ms")

print("\nFAILURES:", FAILS if FAILS else "none")
raise SystemExit(1 if FAILS else 0)
