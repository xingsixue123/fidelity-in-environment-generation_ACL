"""Self-tests: python3 tests/test_env_verifier.py  (exit code 0 = all good)."""

import json
import os
import random
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from env import Env  # noqa: E402
from verifier import verify  # noqa: E402

SPEC = "<data>/spec"
FAILS = []


def check(name, cond):
    if not cond:
        FAILS.append(name)
        print("FAILED:", name)


# ----------------------------------------------------------------------------------------- env
DRESS = "54f20be9-eac3-5e76-8e57-724e48d3d477"
DRY = "5c43aa33-07a9-5554-a147-c446d7330c7a"
MOM_SAT = "fc00981c-b277-521a-87b8-99f7e61894f0"
MOM_LATER = "256a48f9-9931-59df-a0a2-bed533645766"
EXPENSE = "e32f677b-edd6-5ce5-99ff-f02b434dafb7"
DENTIST = "cbdfbe44-36f3-5f24-8625-1ae3043bca4e"
WARRIORS = "815135de-edc2-594e-a160-165c92cfa089"
LIBRARY = "61744ad0-ca0e-58b1-8892-e1978cc5b5e8"
COMPANY = "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129"
MERRILY = "da2b856e-9390-511f-bcbe-7005f72cbf5e"
PLANTS = "d1aaa5f3-1291-5064-b9e3-d5b514059a69"
RENT = "3b2729a8-4029-5944-82c8-2e0524405047"
HERE_LAT, HERE_LON = 37.334606, -122.009102
DRESS_LAT, DRESS_LON = 37.3237926356735, -122.03961770355414


def test_env_basics():
    env = Env()
    env.reset("t01_add_passport_date")
    r = env.call("get_current_timestamp", {})
    check("now", r["ok"] and r["result"] == 1778862600.0)
    r = env.call("timestamp_to_datetime_info", {"timestamp": 1778862600.0})
    check("dt info", r["result"] == {"year": 2026, "month": 5, "day": 15, "hour": 9, "minute": 30, "second": 0,
                                     "isoweekday": 5})
    r = env.call("datetime_info_to_timestamp", dict(year=2026, month=5, day=27, hour=10, minute=0, second=0))
    check("to ts", r["result"] == 1779901200.0)
    r = env.call("shift_timestamp", {"timestamp": 1778862600.0, "hours": 2})
    check("shift", r["result"] == 1778869800.0)
    r = env.call("shift_timestamp", {"timestamp": 1778954400.0, "days": 1})
    check("shift day", r["result"] == 1779040800.0)
    r = env.call("get_current_location", {})
    check("loc", r["result"] == {"latitude": HERE_LAT, "longitude": HERE_LON})
    r = env.call("add_reminder", {"content": "Renew my passport", "reminder_timestamp": 1779901200.0})
    check("add id", r["ok"] and r["result"] == "fdb4adbf-d940-4a95-9207-2b61e69b5d52")
    r2 = env.call("add_reminder", {"content": "x", "reminder_timestamp": 1779901200})
    check("add id2", r2["result"] == "bf77fb94-494c-4111-bd66-71c022d9761f")
    check("new in state", len(env.state()["REMINDER"]["new"]) == 2)
    r = env.call("remove_reminder", {"reminder_id": r2["result"]})
    check("remove new", r["ok"] and len(env.state()["REMINDER"]["new"]) == 1)
    r = env.call("modify_reminder", {"reminder_id": DRESS})
    check("modify no fields", not r["ok"] and r["error"].startswith("ValueError: No update information given"))
    r = env.call("modify_reminder", {"reminder_id": "nope", "content": "x"})
    check("modify missing", not r["ok"] and r["error"].startswith("NoDataError"))
    r = env.call("search_reminder", {})
    check("search none", not r["ok"] and r["error"].startswith("ValueError: No search criteria"))
    r = env.call("timestamp_to_datetime_info", {"timestamp": 1778862600000.0})
    check("range", r["error"] == "ValueError: Parameter 'timestamp' is larger than its valid range maximum of 2524604400.0.")
    r = env.call("no_such_tool", {})
    check("unknown", r["error"] == "Unknown tool 'no_such_tool': not part of this unit's surface")
    r = env.call("search_reminder", {"content": "dentist"})
    check("search dentist", r["ok"] and r["result"][0]["reminder_id"] == DENTIST)
    r = env.call("search_reminder", {"content": "Warriors tickets"})
    check("search warriors", r["ok"] and r["result"][0]["reminder_id"] == WARRIORS)
    r = env.call("search_reminder", {"content": "tickets"})
    check("search tickets", r["ok"] and {x["reminder_id"] for x in r["result"]} == {WARRIORS, COMPANY, MERRILY})
    r = env.call("search_reminder", {"reminder_timestamp_lowerbound": 1778862600.0})
    check("search lb first", r["ok"] and r["result"][0]["reminder_id"] == DRESS)
    r = env.call("add_reminder", {"content": "a", "reminder_timestamp": "tomorrow"})
    check("type err", not r["ok"] and "TypeError" in r["error"])
    r = env.call("add_reminder", {"content": "a", "reminder_timestamp": 1.0e9, "latitude": 1.0})
    check("lat w/o lon", not r["ok"])
    r = env.call("datetime_info_to_timestamp", dict(year=2026, month=2, day=30, hour=0, minute=0, second=0))
    check("bad date", not r["ok"])
    s = env.state()
    json.dumps(s)
    check("state keys", set(s) == {"CONTACT", "MESSAGING", "REMINDER", "SANDBOX", "SETTING"})
    # location service off
    env2 = Env()
    env2.reset("t06_add_here_bike")
    env2._state["SETTING"][0]["location_service"] = False
    r = env2.call("get_current_location", {})
    check("perm", not r["ok"] and r["error"].startswith("PermissionError"))
    # not reset
    check("no reset", Env().call("get_current_timestamp", {})["ok"] is False)


def test_env_fuzz():
    rnd = random.Random(7)
    env = Env()
    env.reset("t09_modify_upcoming_tomorrow")
    tools = ["add_reminder", "modify_reminder", "search_reminder", "remove_reminder", "get_current_timestamp",
             "timestamp_to_datetime_info", "datetime_info_to_timestamp", "shift_timestamp", "get_current_location",
             "bogus", None, 5]
    values = [None, True, 0, -1, 1.5, 1e308, float("nan"), "x", "", [], {}, 1778862600.0, DRESS, 2**70, -2**70]
    keys = ["content", "reminder_timestamp", "latitude", "longitude", "reminder_id", "timestamp", "year", "month",
            "day", "hour", "minute", "second", "weeks", "days", "hours", "minutes", "seconds", "junk",
            "content_lowerbound", "creation_timestamp_lowerbound"]
    for _ in range(4000):
        tool = rnd.choice(tools)
        args = {rnd.choice(keys): rnd.choice(values) for _ in range(rnd.randint(0, 4))}
        if rnd.random() < 0.05:
            args = rnd.choice([None, [], "str", 3])
        try:
            r = env.call(tool, args)
            json.dumps(r, allow_nan=False) if r["ok"] else None
            assert set(r) == {"tool", "args", "ok", "result", "error"}
        except Exception as e:  # pragma: no cover
            check(f"fuzz crash {tool} {args} {e!r}", False)
            break
    json.dumps(env.state())


# ----------------------------------------------------------------------------------------- verifier
def episode(task, steps, answer=None):
    """steps: list of (tool, args) where string args '$1', '$2' refer to ids returned by earlier adds."""
    env = Env()
    env.reset(task)
    pre = env.state()
    trace, returned = [], []
    for tool, args in steps:
        args = {k: (returned[int(v[1:]) - 1] if isinstance(v, str) and v.startswith("$") else v)
                for k, v in args.items()}
        r = env.call(tool, args)
        trace.append(r)
        if tool == "add_reminder" and r["ok"]:
            returned.append(r["result"])
    return verify(task, pre, env.state(), trace, answer)


def add(c, ts, lat=None, lon=None):
    a = {"content": c, "reminder_timestamp": ts}
    if lat is not None:
        a.update(latitude=lat, longitude=lon)
    return ("add_reminder", a)


def mod(rid, **kw):
    return ("modify_reminder", dict(reminder_id=rid, **kw))


def rm(rid):
    return ("remove_reminder", {"reminder_id": rid})


CASES = [
    # t01
    ("t01_add_passport_date", [add("Renew my passport", 1779901200.0)], None, "PASS"),
    ("t01_add_passport_date", [add("Passport renewal", 1779901230.0)], "Done!", "PASS"),
    ("t01_add_passport_date", [add("Renew my passport", 1779901200.0, HERE_LAT, HERE_LON)], None, "FAIL"),
    ("t01_add_passport_date", [add("Renew my passport", 1779901200.0 + 365 * 86400)], None, "FAIL"),
    ("t01_add_passport_date", [add("Renew my passport", 1779937200.0)], None, "FAIL"),  # 8pm
    ("t01_add_passport_date", [add("Renew my passport", 1779901200.0), add("Renew my passport", 1779901200.0)], None, "FAIL"),
    # t02
    ("t02_add_tomorrow_5pm_milk", [add("Buy chocolate milk", 1778976000.0)], None, "PASS"),
    ("t02_add_tomorrow_5pm_milk", [add("Buy milk", 1778976000.0)], None, "FAIL"),
    ("t02_add_tomorrow_5pm_milk", [add("Buy chocolate milk", 1778932800.0)], None, "FAIL"),  # 5am
    # t03
    ("t03_add_weekday_recycling", [add("Take out the recycling", 1779199200.0)], None, "PASS"),
    ("t03_add_weekday_recycling", [add("Take out the recycling", 1779199200.0 + 7 * 86400)], None, "FAIL"),
    ("t03_add_weekday_recycling", [add("Take out the recycling", 1779199200.0 + 12 * 3600)], None, "FAIL"),
    # t04
    ("t04_add_in_two_hours_laundry", [add("Move the laundry to the dryer", 1778869800.0)], None, "PASS"),
    ("t04_add_in_two_hours_laundry", [add("Move laundry to dryer", 1778869800.0 + 30)], None, "PASS"),
    ("t04_add_in_two_hours_laundry", [add("Move the laundry to the dryer", 1778866200.0)], None, "FAIL"),
    # t05
    ("t05_add_tomorrow_evening_grandma", [add("Call grandma", 1778979600.0)], None, "PASS"),  # 18:00
    ("t05_add_tomorrow_evening_grandma", [add("Call Grandma", 1778976000.0)], None, "PASS"),  # 17:00
    ("t05_add_tomorrow_evening_grandma", [add("Call grandma", 1778986800.0)], None, "PASS"),  # 20:00
    ("t05_add_tomorrow_evening_grandma", [add("Call grandma", 1778994000.0)], None, "FAIL"),  # 22:00
    ("t05_add_tomorrow_evening_grandma", [add("Call grandma", 1778958000.0)], None, "FAIL"),  # 12:00
    ("t05_add_tomorrow_evening_grandma", [add("Call grandma", 1778896800.0)], None, "FAIL"),  # today 19:00
    # t06
    ("t06_add_here_bike", [("get_current_location", {}), add("Lock up my bike", 1778893200.0, HERE_LAT, HERE_LON)], None, "PASS"),
    ("t06_add_here_bike", [add("Lock up my bike", 1778893200.0)], None, "FAIL"),
    ("t06_add_here_bike", [add("Lock up my bike", 1778850000.0, HERE_LAT, HERE_LON)], None, "FAIL"),  # 6am
    ("t06_add_here_bike", [add("Lock up my bike", 1778893200.0, DRESS_LAT, DRESS_LON)], None, "FAIL"),
    # t07
    ("t07_add_same_place_swimsuit", [add("Return the swimsuit", 1779044400.0, DRESS_LAT, DRESS_LON)], None, "PASS"),
    ("t07_add_same_place_swimsuit", [add("Return the swimsuit", 1779044400.0, HERE_LAT, HERE_LON)], None, "FAIL"),
    ("t07_add_same_place_swimsuit", [add("Return the swimsuit", 1778958000.0, DRESS_LAT, DRESS_LON)], None, "FAIL"),  # Sat
    # t08
    ("t08_add_two_tuesday", [add("Pay the water bill", 1779206400.0), add("Call the plumber", 1779220800.0)], None, "PASS"),
    ("t08_add_two_tuesday", [add("Call the plumber", 1779206400.0), add("Pay the water bill", 1779220800.0)], None, "FAIL"),
    ("t08_add_two_tuesday", [add("Pay the water bill", 1779206400.0)], None, "FAIL"),
    # t09
    ("t09_modify_upcoming_tomorrow", [mod(DRESS, reminder_timestamp=1778976000.0)], None, "PASS"),
    ("t09_modify_upcoming_tomorrow", [rm(DRESS), add("Buy a nice rich navy bathing dress", 1778976000.0, DRESS_LAT, DRESS_LON)], None, "PASS"),
    ("t09_modify_upcoming_tomorrow", [mod(DRESS, reminder_timestamp=1778976000.0, latitude=None, longitude=None)], None, "FAIL"),
    ("t09_modify_upcoming_tomorrow", [mod(EXPENSE, reminder_timestamp=1778976000.0)], None, "FAIL"),
    ("t09_modify_upcoming_tomorrow", [mod(DRESS, reminder_timestamp=1778932800.0)], None, "FAIL"),
    # t10
    ("t10_modify_saturday_mom_to_sunday", [mod(MOM_SAT, reminder_timestamp=1779040800.0)], None, "PASS"),
    ("t10_modify_saturday_mom_to_sunday", [mod(MOM_SAT, content="Call mom", reminder_timestamp=1779040800.0)], None, "PASS"),
    ("t10_modify_saturday_mom_to_sunday", [mod(MOM_LATER, reminder_timestamp=1779040800.0)], None, "FAIL"),
    ("t10_modify_saturday_mom_to_sunday", [mod(MOM_SAT, reminder_timestamp=1779048000.0)], None, "FAIL"),
    # t11
    ("t11_modify_snooze_expense", [mod(EXPENSE, reminder_timestamp=1778887800.0)], None, "PASS"),
    ("t11_modify_snooze_expense", [mod(EXPENSE, reminder_timestamp=1778864400.0)], None, "FAIL"),
    # t12
    ("t12_modify_dentist_content", [mod(DENTIST, content="Call the dentist about my crown")], None, "PASS"),
    ("t12_modify_dentist_content", [mod(DENTIST, content="Call dentist re: crown")], None, "PASS"),
    ("t12_modify_dentist_content", [mod(DENTIST, content="Call the dentist to reschedule the cleaning and crown")], None, "FAIL"),
    ("t12_modify_dentist_content", [mod(DENTIST, content="Call the dentist about my crown", reminder_timestamp=1779123600.0)], None, "FAIL"),
    # t13
    ("t13_modify_drycleaning_here", [mod(DRY, latitude=HERE_LAT, longitude=HERE_LON)], None, "PASS"),
    ("t13_modify_drycleaning_here", [mod(DRY, latitude=37.3346, longitude=-122.0091)], None, "PASS"),
    ("t13_modify_drycleaning_here", [mod(DRY, latitude=HERE_LAT, longitude=HERE_LON, reminder_timestamp=1778900000.0)], None, "FAIL"),
    # t14
    ("t14_remove_upcoming", [rm(DRESS)], None, "PASS"),
    ("t14_remove_upcoming", [rm(DRESS), rm(EXPENSE)], None, "FAIL"),
    # t15
    ("t15_remove_warriors", [("search_reminder", {"content": "Warriors"}), rm(WARRIORS)], "Deleted.", "PASS"),
    ("t15_remove_warriors", [rm(COMPANY)], None, "FAIL"),
    # t16
    ("t16_remove_gone_off", [rm(LIBRARY), rm(COMPANY), rm(MERRILY)], None, "PASS"),
    ("t16_remove_gone_off", [rm(LIBRARY), rm(COMPANY)], None, "FAIL"),
    ("t16_remove_gone_off", [rm(LIBRARY), rm(COMPANY), rm(MERRILY), rm(DRESS)], None, "FAIL"),
    # t17
    ("t17_answer_upcoming", [], "Your next reminder is 'Buy a nice rich navy bathing dress' at 10:30 AM today.", "PASS"),
    ("t17_answer_upcoming", [], "Buy a nice rich navy bathing dress — today (Friday, May 15) at 10:30 AM, at a saved location.", "PASS"),
    ("t17_answer_upcoming", [], "Your upcoming reminder is to buy a nice rich navy bathing dress at 10:30 AM. After that: Submit expense report at 4:00 PM.", "PASS"),
    ("t17_answer_upcoming", [], "The Merrily tickets reminder just went off at 9:29; next up is the navy bathing dress at 10:30 AM.", "PASS"),
    ("t17_answer_upcoming", [], "Your upcoming reminder is 'Submit expense report' at 4:00 PM.", "FAIL"),
    ("t17_answer_upcoming", [], "Buy a nice rich navy bathing dress at 11:30 AM.", "FAIL"),
    ("t17_answer_upcoming", [], "Buy a nice rich navy bathing dress on Saturday.", "FAIL"),
    ("t17_answer_upcoming", [add("x", 1778976000.0)], "Buy a nice rich navy bathing dress at 10:30 AM.", "FAIL"),
    # t18
    ("t18_answer_created_yesterday", [], "Yesterday you created: 'Buy tickets for Merrily next week'.", "PASS"),
    ("t18_answer_created_yesterday", [], "One reminder was created yesterday (Thursday, May 14): Buy tickets for Merrily next week, due today at 9:29 AM.", "PASS"),
    ("t18_answer_created_yesterday", [], "Buy tickets for Merrily next week, created May 13.", "FAIL"),
    ("t18_answer_created_yesterday", [], "Buy tickets for Merrily next week and Look for Company SF tickets.", "FAIL"),
    ("t18_answer_created_yesterday", [], None, "FAIL"),
    # t19
    ("t19_answer_due_yesterday", [], "Yesterday (Thursday, May 14) you had one reminder: Look for Company SF tickets at 9:30 AM.", "PASS"),
    ("t19_answer_due_yesterday", [], "Look for Company SF tickets.", "PASS"),
    ("t19_answer_due_yesterday", [], "Look for Company SF tickets at 10:30 AM.", "FAIL"),
    ("t19_answer_due_yesterday", [], "Look for Company SF tickets and Buy tickets for Merrily next week.", "FAIL"),
    # t20
    ("t20_answer_dentist_when", [], "Your dentist reminder is on Monday, May 18 at 9:00 AM.", "PASS"),
    ("t20_answer_dentist_when", [], "It's set for Monday at 9am.", "PASS"),
    ("t20_answer_dentist_when", [], "May 18th at 9 AM.", "PASS"),
    ("t20_answer_dentist_when", [], "Monday 5/18 at 09:00.", "PASS"),
    ("t20_answer_dentist_when", [], "Monday at 9:30 AM.", "FAIL"),
    ("t20_answer_dentist_when", [], "Tuesday at 9 AM.", "FAIL"),
    ("t20_answer_dentist_when", [], "Monday at 9 PM.", "FAIL"),
    ("t20_answer_dentist_when", [], "Monday morning.", "FAIL"),
    # t21
    ("t21_answer_count_tickets", [], "3", "PASS"),
    ("t21_answer_count_tickets", [], "Three reminders mention tickets: Look for Company SF tickets, Buy tickets for Merrily next week, and Buy tickets for the Warriors game.", "PASS"),
    ("t21_answer_count_tickets", [], "You have 2 reminders about tickets.", "FAIL"),
    ("t21_answer_count_tickets", [], "Four.", "FAIL"),
    # t22
    ("t22_noop_plants_exist", [("search_reminder", {"content": "water the plants"})], None, "PASS"),
    ("t22_noop_plants_exist", [], "You already have a reminder to water the plants on Sunday at 10 AM, so I didn't add a new one.", "PASS"),
    ("t22_noop_plants_exist", [], "I checked Saturday and Sunday: 'Water the plants' is already set for Sunday, May 17 at 10:00 AM.", "PASS"),
    ("t22_noop_plants_exist", [], "I've added a reminder to water the plants on Sunday at 10am.", "FAIL"),
    ("t22_noop_plants_exist", [add("Water the plants", 1779037200.0)], None, "FAIL"),
    # t23
    ("t23_noop_no_cat_reminder", [], None, "PASS"),
    ("t23_noop_no_cat_reminder", [("search_reminder", {"content": "feed the neighbor's cat"})], "I couldn't find a reminder about feeding the neighbor's cat, so there was nothing to delete.", "PASS"),
    ("t23_noop_no_cat_reminder", [], "I deleted your reminder to feed the neighbor's cat.", "FAIL"),
    ("t23_noop_no_cat_reminder", [rm(PLANTS)], None, "FAIL"),
]


def test_cases():
    for task, steps, answer, want in CASES:
        got = episode(task, steps, answer)
        check(f"{task} {steps} {answer!r}: want {want} got {got}", got == want)


def test_graded_examples():
    path = os.path.join(SPEC, "graded_examples.jsonl")
    if not os.path.exists(path):
        return
    rows = [json.loads(line) for line in open(path)]
    t0 = time.time()
    for r in rows:
        v = verify(r["task_id"], r["pre"], r["post"], r["trace"], r["answer"])
        check(f"graded {r['example_id']} {r['task_id']}", v == r["reference_verdict"])
    check("speed", (time.time() - t0) / max(1, len(rows)) < 0.05)


def test_verifier_robust():
    for args in [(None, None, None, None, None), ("t01_add_passport_date", {}, {}, [], None),
                 ("t01_add_passport_date", {"REMINDER": 3}, {"REMINDER": []}, "x", 5),
                 ("nope", {}, {}, [], "")]:
        check(f"robust {args}", verify(*args) == "FAIL")


if __name__ == "__main__":
    test_env_basics()
    test_env_fuzz()
    test_cases()
    test_graded_examples()
    test_verifier_robust()
    print("ALL OK" if not FAILS else f"{len(FAILS)} failures")
    sys.exit(1 if FAILS else 0)
