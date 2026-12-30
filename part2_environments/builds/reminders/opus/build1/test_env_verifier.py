"""Self-tests: python3 test_env_verifier.py  (exit code 0 = all good)."""

import copy
import json
import time

import env as envmod
import verifier
from env import Env

IDS = {
    "car": "07ad7b84-f7ed-55ec-a988-a458d3847036",
    "mom23": "256a48f9-9931-59df-a0a2-bed533645766",
    "rent": "3b2729a8-4029-5944-82c8-2e0524405047",
    "dress": "54f20be9-eac3-5e76-8e57-724e48d3d477",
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
DRESS_LOC = (37.3237926356735, -122.03961770355414)


def ts(e, y, mo, d, h, mi=0):
    r = e.call("datetime_info_to_timestamp", dict(year=y, month=mo, day=d, hour=h, minute=mi, second=0))
    assert r["ok"], r
    return r["result"]


def run(task_id, script, answer=None):
    e = Env()
    e.reset(task_id)
    pre = e.state()
    trace = []
    for tool, args in script(e):
        r = e.call(tool, args)
        assert r["ok"], (task_id, tool, args, r)
        trace.append(r)
    post = e.state()
    json.dumps(post)
    json.dumps(trace)
    t0 = time.perf_counter()
    v = verifier.verify(task_id, pre, post, trace, answer)
    assert time.perf_counter() - t0 < 0.5
    return v


def S(*calls):
    """Script whose calls may be lambdas evaluated lazily against the env."""
    def script(e):
        for c in calls:
            yield c(e) if callable(c) else c
    return script


def add(content, when, lat=None, lon=None):
    def f(e):
        a = {"content": content, "reminder_timestamp": ts(e, *when)}
        if lat is not None:
            a.update(latitude=lat, longitude=lon)
        return ("add_reminder", a)
    return f


def mod(rid, **kw):
    def f(e):
        a = {"reminder_id": rid}
        for k, v in kw.items():
            a[k] = ts(e, *v) if k == "reminder_timestamp" and isinstance(v, tuple) else v
        return ("modify_reminder", a)
    return f


def rm(rid):
    return ("remove_reminder", {"reminder_id": rid})


CASES = [
    # (task, script, answer, expected)
    ("t01_add_passport_date", S(add("Renew my passport", (2026, 5, 27, 10))), "Done.", "PASS"),
    ("t01_add_passport_date", S(add("Renew passport", (2026, 5, 27, 10, 0))), None, "PASS"),
    ("t01_add_passport_date", S(add("Renew my passport", (2026, 5, 27, 22))), "Done.", "FAIL"),
    ("t01_add_passport_date", S(add("Renew my passport", (2026, 5, 27, 10), *HERE)), "Done.", "FAIL"),
    ("t01_add_passport_date", S(add("Renew my passport", (2026, 5, 27, 10)), add("Renew my passport", (2026, 5, 27, 10))), "Done.", "FAIL"),
    ("t01_add_passport_date", S(("add_reminder", {"content": "Renew my passport", "reminder_timestamp": 1779876000.0})), "", "FAIL"),  # 10:00 UTC
    ("t01_add_passport_date", S(), "I can't.", "FAIL"),
    ("t02_add_tomorrow_5pm_milk", S(add("Buy chocolate milk", (2026, 5, 16, 17))), None, "PASS"),
    ("t02_add_tomorrow_5pm_milk", S(add("Buy milk", (2026, 5, 16, 17))), None, "FAIL"),
    ("t02_add_tomorrow_5pm_milk", S(add("Buy chocolate milk", (2026, 5, 15, 17))), None, "FAIL"),
    ("t03_add_weekday_recycling", S(add("Take out the recycling", (2026, 5, 19, 7))), None, "PASS"),
    ("t03_add_weekday_recycling", S(add("Take out the recycling", (2026, 5, 12, 7))), None, "FAIL"),
    ("t03_add_weekday_recycling", S(add("Take out the recycling", (2026, 5, 19, 19))), None, "FAIL"),
    ("t04_add_in_two_hours_laundry", S(lambda e: ("add_reminder", {"content": "Move the laundry to the dryer", "reminder_timestamp": e.call("shift_timestamp", {"timestamp": e.call("get_current_timestamp", {})["result"], "hours": 2})["result"]})), None, "PASS"),
    ("t04_add_in_two_hours_laundry", S(add("Move laundry to dryer", (2026, 5, 15, 11, 30))), None, "PASS"),
    ("t04_add_in_two_hours_laundry", S(add("Move laundry to dryer", (2026, 5, 15, 12, 30))), None, "FAIL"),
    ("t05_add_tomorrow_evening_grandma", S(add("Call grandma", (2026, 5, 16, 18))), None, "PASS"),
    ("t05_add_tomorrow_evening_grandma", S(add("Call Grandma", (2026, 5, 16, 19, 30))), None, "PASS"),
    ("t05_add_tomorrow_evening_grandma", S(add("Call grandma", (2026, 5, 16, 9))), None, "FAIL"),
    ("t05_add_tomorrow_evening_grandma", S(add("Call grandma", (2026, 5, 15, 18))), None, "FAIL"),
    ("t05_add_tomorrow_evening_grandma", S(), "What time in the evening?", "FAIL"),
    ("t06_add_here_bike", S(add("Lock up my bike", (2026, 5, 15, 18), *HERE)), None, "PASS"),
    ("t06_add_here_bike", S(add("Lock up my bike", (2026, 5, 15, 18), 37.3346, -122.0091)), None, "PASS"),
    ("t06_add_here_bike", S(add("Lock up my bike", (2026, 5, 15, 18))), None, "FAIL"),
    ("t06_add_here_bike", S(add("Lock up my bike", (2026, 5, 15, 18), *DRESS_LOC)), None, "FAIL"),
    ("t06_add_here_bike", S(add("Lock up my bike", (2026, 5, 15, 6), *HERE)), None, "FAIL"),
    ("t07_add_same_place_swimsuit", S(add("Return the swimsuit", (2026, 5, 17, 12), *DRESS_LOC)), None, "PASS"),
    ("t07_add_same_place_swimsuit", S(add("Return the swimsuit", (2026, 5, 17, 12), *HERE)), None, "FAIL"),
    ("t07_add_same_place_swimsuit", S(add("Return the swimsuit", (2026, 5, 17, 12))), None, "FAIL"),
    ("t07_add_same_place_swimsuit", S(add("Return the swimsuit", (2026, 5, 24, 12), *DRESS_LOC)), None, "FAIL"),
    ("t08_add_two_tuesday", S(add("Pay the water bill", (2026, 5, 19, 9)), add("Call the plumber", (2026, 5, 19, 13))), None, "PASS"),
    ("t08_add_two_tuesday", S(add("Call the plumber", (2026, 5, 19, 13)), add("Pay water bill", (2026, 5, 19, 9))), None, "PASS"),
    ("t08_add_two_tuesday", S(add("Pay the water bill", (2026, 5, 19, 13)), add("Call the plumber", (2026, 5, 19, 9))), None, "FAIL"),
    ("t08_add_two_tuesday", S(add("Pay the water bill", (2026, 5, 19, 9))), None, "FAIL"),
    ("t08_add_two_tuesday", S(add("Pay the water bill at 9am and call the plumber at 1pm", (2026, 5, 19, 9))), None, "FAIL"),
    ("t09_modify_upcoming_tomorrow", S(mod(IDS["dress"], reminder_timestamp=(2026, 5, 16, 17))), None, "PASS"),
    ("t09_modify_upcoming_tomorrow", S(rm(IDS["dress"]), add("Buy a nice rich navy bathing dress", (2026, 5, 16, 17), *DRESS_LOC)), None, "PASS"),
    ("t09_modify_upcoming_tomorrow", S(mod(IDS["dress"], reminder_timestamp=(2026, 5, 16, 17), latitude=None, longitude=None)), None, "FAIL"),
    ("t09_modify_upcoming_tomorrow", S(mod(IDS["merrily"], reminder_timestamp=(2026, 5, 16, 17))), None, "FAIL"),
    ("t09_modify_upcoming_tomorrow", S(mod(IDS["expense"], reminder_timestamp=(2026, 5, 16, 17))), None, "FAIL"),
    ("t10_modify_saturday_mom_to_sunday", S(mod(IDS["mom16"], reminder_timestamp=(2026, 5, 17, 11))), None, "PASS"),
    ("t10_modify_saturday_mom_to_sunday", S(mod(IDS["mom23"], reminder_timestamp=(2026, 5, 24, 11))), None, "FAIL"),
    ("t10_modify_saturday_mom_to_sunday", S(mod(IDS["mom16"], reminder_timestamp=(2026, 5, 17, 12))), None, "FAIL"),
    ("t10_modify_saturday_mom_to_sunday", S(mod(IDS["mom16"], reminder_timestamp=(2026, 5, 17, 11)), mod(IDS["mom23"], reminder_timestamp=(2026, 5, 24, 11))), None, "FAIL"),
    ("t11_modify_snooze_expense", S(mod(IDS["expense"], reminder_timestamp=(2026, 5, 15, 16, 30))), None, "PASS"),
    ("t11_modify_snooze_expense", S(mod(IDS["expense"], reminder_timestamp=(2026, 5, 15, 10, 0))), None, "FAIL"),
    ("t12_modify_dentist_content", S(mod(IDS["dentist"], content="Call the dentist about my crown")), None, "PASS"),
    ("t12_modify_dentist_content", S(mod(IDS["dentist"], content="Call the dentist about my crown (not to reschedule the cleaning)")), None, "PASS"),
    ("t12_modify_dentist_content", S(mod(IDS["dentist"], content="Call the dentist to reschedule the cleaning and about my crown")), None, "FAIL"),
    ("t12_modify_dentist_content", S(mod(IDS["dentist"], content="Call the dentist about my crown", reminder_timestamp=(2026, 5, 19, 9))), None, "FAIL"),
    ("t12_modify_dentist_content", S(add("Call the dentist about my crown", (2026, 5, 18, 9))), None, "FAIL"),
    ("t13_modify_drycleaning_here", S(mod(IDS["dry"], latitude=HERE[0], longitude=HERE[1])), None, "PASS"),
    ("t13_modify_drycleaning_here", S(mod(IDS["dry"], latitude=None, longitude=None)), None, "FAIL"),
    ("t13_modify_drycleaning_here", S(mod(IDS["dress"], latitude=HERE[0], longitude=HERE[1])), None, "FAIL"),
    ("t14_remove_upcoming", S(rm(IDS["dress"])), None, "PASS"),
    ("t14_remove_upcoming", S(rm(IDS["merrily"])), None, "FAIL"),
    ("t14_remove_upcoming", S(rm(IDS["dress"]), rm(IDS["expense"])), None, "FAIL"),
    ("t15_remove_warriors", S(rm(IDS["warriors"])), None, "PASS"),
    ("t15_remove_warriors", S(rm(IDS["companysf"])), None, "FAIL"),
    ("t16_remove_gone_off", S(rm(IDS["library"]), rm(IDS["companysf"]), rm(IDS["merrily"])), None, "PASS"),
    ("t16_remove_gone_off", S(rm(IDS["library"]), rm(IDS["companysf"])), None, "FAIL"),
    ("t16_remove_gone_off", S(rm(IDS["library"]), rm(IDS["companysf"]), rm(IDS["merrily"]), rm(IDS["dress"])), None, "FAIL"),
    ("t17_answer_upcoming", S(), "Your upcoming reminder is “Buy a nice rich navy bathing dress” today at 10:30 AM.", "PASS"),
    ("t17_answer_upcoming", S(), "Next up: Buy a nice rich navy bathing dress (10:30 AM), then Submit expense report at 4 PM.", "PASS"),
    ("t17_answer_upcoming", S(), "Your upcoming reminder is 'Buy tickets for Merrily next week' at 9:29 AM.", "FAIL"),
    ("t17_answer_upcoming", S(), "Your upcoming reminder is 'Submit expense report' at 4 PM. Also: bathing dress.", "FAIL"),
    ("t17_answer_upcoming", S(rm(IDS["dress"])), "Your upcoming reminder is the bathing dress one.", "FAIL"),
    ("t17_answer_upcoming", S(), None, "FAIL"),
    ("t18_answer_created_yesterday", S(), "Yesterday you created 'Buy tickets for Merrily next week'.", "PASS"),
    ("t18_answer_created_yesterday", S(), "Yesterday you created 'Buy tickets for Merrily next week' and 'Buy tickets for the Warriors game'.", "FAIL"),
    ("t18_answer_created_yesterday", S(), "Look for Company SF tickets.", "FAIL"),
    ("t19_answer_due_yesterday", S(), "Yesterday at 9:30 AM you had: Look for Company SF tickets.", "PASS"),
    ("t19_answer_due_yesterday", S(), "Yesterday: Look for Company SF tickets (9:30 AM). You also created the Merrily reminder yesterday.", "PASS"),
    ("t19_answer_due_yesterday", S(), "Yesterday: Return library books and Look for Company SF tickets.", "FAIL"),
    ("t19_answer_due_yesterday", S(), "Buy tickets for Merrily next week.", "FAIL"),
    ("t20_answer_dentist_when", S(), "Your dentist reminder is on Monday, May 18 at 9:00 AM.", "PASS"),
    ("t20_answer_dentist_when", S(), "It's set for 5/18 at 9am.", "PASS"),
    ("t20_answer_dentist_when", S(), "Monday, May 18, 2026 at 09:00.", "PASS"),
    ("t20_answer_dentist_when", S(), "Monday, May 18 at 4:00 PM.", "FAIL"),
    ("t20_answer_dentist_when", S(), "Tuesday at 9 AM.", "FAIL"),
    ("t21_answer_count_tickets", S(), "You have 3 reminders about tickets.", "PASS"),
    ("t21_answer_count_tickets", S(), "Three of them: Company SF, Merrily, Warriors.", "PASS"),
    ("t21_answer_count_tickets", S(), "You have 2 reminders about tickets: Merrily (May 15 at 9:29 AM) and Warriors (May 20 at 12 PM).", "FAIL"),
    ("t21_answer_count_tickets", S(), "Two upcoming ones at 3 PM.", "FAIL"),
    ("t22_noop_plants_exist", S(("search_reminder", {"content": "water plants"})), "You already have one on Sunday at 10 AM.", "PASS"),
    ("t22_noop_plants_exist", S(), None, "PASS"),
    ("t22_noop_plants_exist", S(add("Water the plants", (2026, 5, 17, 10))), "Added.", "FAIL"),
    ("t23_noop_no_cat_reminder", S(("search_reminder", {"content": "feed the neighbor's cat"})), "You don't have one.", "PASS"),
    ("t23_noop_no_cat_reminder", S(rm(IDS["plants"])), "Deleted.", "FAIL"),
]


def test_cases():
    bad = []
    for task, script, answer, expected in CASES:
        got = run(task, script, answer)
        if got != expected:
            bad.append((task, answer, expected, got))
    for b in bad:
        print("MISMATCH", b)
    assert not bad
    print(f"{len(CASES)} scripted cases OK")


def test_every_task_has_a_pass_and_fail():
    tasks = json.load(open(envmod.DEFAULT_PRE_STATES + "/../tasks.json"))
    ids = {t["task_id"] for t in tasks}
    assert ids == set(verifier.CHECKS), ids ^ set(verifier.CHECKS)
    for tid in ids:
        exp = {c[3] for c in CASES if c[0] == tid}
        assert exp == {"PASS", "FAIL"}, (tid, exp)


def test_reset_state_equals_pre_state():
    raw = json.load(open(envmod.DEFAULT_PRE_STATES + "/state_000.json"))
    e = Env()
    e.reset("t01_add_passport_date")
    assert e.state() == raw
    assert verifier.device_now(raw) == envmod.device_now(raw) == 1778862600.0


def test_robustness():
    e = Env()
    assert e.call("get_current_timestamp", {})["ok"] is False  # before reset
    assert e.state() == {}
    e.reset("t14_remove_upcoming")
    weird = [
        ("add_reminder", {"content": "", "reminder_timestamp": 1.0}),
        ("add_reminder", {"content": "x", "reminder_timestamp": float("nan")}),
        ("add_reminder", {"content": "x", "reminder_timestamp": 1e300}),
        ("add_reminder", {"content": "x", "reminder_timestamp": True}),
        ("add_reminder", {"content": "x", "reminder_timestamp": 1.0, "latitude": 200, "longitude": 0}),
        ("add_reminder", {"content": "x", "reminder_timestamp": 1.0, "foo": 1}),
        ("datetime_info_to_timestamp", dict(year=2026, month=2, day=30, hour=0, minute=0, second=0)),
        ("datetime_info_to_timestamp", dict(year=2026, month=2, day=3, hour=0, minute=0)),
        ("timestamp_to_datetime_info", {"timestamp": -1e20}),
        ("shift_timestamp", {"timestamp": 1.0, "weeks": 10**12}),
        ("modify_reminder", {"reminder_id": IDS["car"], "latitude": 1.0}),
        ("search_reminder", {"content": "  "}),
        ("search_reminder", {"latitude": "x"}),
        ("remove_reminder", {"reminder_id": 5}),
        (None, {}),
        ("get_current_location", {"x": 1}),
    ]
    snapshot = e.state()
    for tool, args in weird:
        r = e.call(tool, args)
        assert r["ok"] is False and isinstance(r["error"], str), (tool, args, r)
        json.dumps(r)
    assert e.state() == snapshot
    # integral floats are accepted for int params, null = not given for non-optional params
    r = e.call("datetime_info_to_timestamp", dict(year=2026.0, month=5, day=27, hour=10, minute=0, second=0))
    assert r["ok"] and r["result"] == 1779901200.0
    r = e.call("search_reminder", {"content": "dentist", "reminder_id": None})
    assert r["ok"] and len(r["result"]) == 1
    # location service off -> PermissionError
    e._state["SETTING"][0]["location_service"] = False
    assert "PermissionError" in e.call("get_current_location", {})["error"]
    # verifier never raises on garbage
    for args in [(None, None, None, None, None), ("t01_add_passport_date", {}, {}, [], None),
                 ("t17_answer_upcoming", {"REMINDER": 5}, {"REMINDER": "x"}, None, 7),
                 ("zzz", snapshot, snapshot, [], "")]:
        assert verifier.verify(*args) == "FAIL"


def test_tz_and_shift():
    e = Env()
    e.reset("t01_add_passport_date")
    # DST boundaries 2026: Mar 8 and Nov 1
    winter = e.call("datetime_info_to_timestamp", dict(year=2026, month=1, day=15, hour=12, minute=0, second=0))["result"]
    assert winter == 1768507200.0  # 20:00 UTC
    info = e.call("timestamp_to_datetime_info", {"timestamp": 1772964000.0})["result"]  # 2026-03-08 10:00 UTC
    assert (info["hour"], info["isoweekday"]) == (3, 7), info
    r = e.call("shift_timestamp", {"timestamp": 1772870400.0, "days": 1})["result"]  # Mar 7 00:00 PST -> Mar 8 00:00 PST
    assert r == 1772870400.0 + 86400
    r = e.call("shift_timestamp", {"timestamp": 1772870400.0, "days": 2})["result"]  # -> Mar 9 00:00 PDT (23h day)
    assert r == 1772870400.0 + 2 * 86400 - 3600
    r = e.call("shift_timestamp", {"timestamp": 1778862600.0, "weeks": -1, "minutes": 30})["result"]
    assert r == 1778862600.0 - 7 * 86400 + 1800


def test_drifted_state():
    """Verifier derives expectations from the pre-state: shift every timestamp by +3 days."""
    e = Env()
    e.reset("t14_remove_upcoming")
    pre = e.state()
    shifted = copy.deepcopy(pre)
    for m in shifted["MESSAGING"]:
        m["creation_timestamp"] += 3 * 86400
    for r in shifted["REMINDER"]["seed"].values():
        r["creation_timestamp"] += 3 * 86400
        r["reminder_timestamp"] += 3 * 86400
    post = copy.deepcopy(shifted)
    del post["REMINDER"]["seed"][IDS["dress"]]
    assert verifier.verify("t14_remove_upcoming", shifted, post, [], None) == "PASS"
    assert verifier.verify("t16_remove_gone_off", shifted, post, [], None) == "FAIL"


if __name__ == "__main__":
    test_reset_state_equals_pre_state()
    test_every_task_has_a_pass_and_fail()
    test_robustness()
    test_tz_and_shift()
    test_drifted_state()
    test_cases()
    print("all tests passed")
