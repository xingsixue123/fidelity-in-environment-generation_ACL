"""Self-tests: python3 test_env_verifier.py [refA_dir]

Replays the reference solutions (all must PASS) and a set of hand-written correct
alternatives / wrong solutions (expected verdicts given inline).
"""

import glob
import json
import os
import sys
import time

from env import Env, ts_to_local, local_to_ts, fuzzy_match
from verifier import verify

REF = sys.argv[1] if len(sys.argv) > 1 else \
    "<data>/correct_answers"

NOW = 1778862600.0
BATH = "54f20be9-eac3-5e76-8e57-724e48d3d477"
DRY = "5c43aa33-07a9-5554-a147-c446d7330c7a"
EXP = "e32f677b-edd6-5ce5-99ff-f02b434dafb7"
MOM_SAT = "fc00981c-b277-521a-87b8-99f7e61894f0"
MOM_NEXT = "256a48f9-9931-59df-a0a2-bed533645766"
DENT = "cbdfbe44-36f3-5f24-8625-1ae3043bca4e"
WAR = "815135de-edc2-594e-a160-165c92cfa089"
CSF = "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129"
MER = "da2b856e-9390-511f-bcbe-7005f72cbf5e"
LIB = "61744ad0-ca0e-58b1-8892-e1978cc5b5e8"
PLANTS = "d1aaa5f3-1291-5064-b9e3-d5b514059a69"
HERE = (37.334606, -122.009102)
BLAT, BLON = 37.3237926356735, -122.03961770355414


def run(task_id, calls, answer):
    env = Env()
    env.reset(task_id)
    pre = env.state()
    trace = [env.call(t, a) for t, a in calls]
    post = env.state()
    t0 = time.perf_counter()
    v = verify(task_id, pre, post, trace, answer)
    dt = time.perf_counter() - t0
    assert dt < 0.5, dt
    json.dumps(trace)
    json.dumps(post)
    return v, trace


def add(content, ts, lat=None, lon=None):
    a = {"content": content, "reminder_timestamp": ts}
    if lat is not None:
        a.update(latitude=lat, longitude=lon)
    return ("add_reminder", a)


CASES = [
    # ---- t01
    ("t01_add_passport_date", [add("Passport renewal", 1779901200.0)], None, "PASS"),
    ("t01_add_passport_date", [add("Renew passport", 1779901200)], None, "PASS"),
    ("t01_add_passport_date", [add("Renew my passport", 1779901200.0 + 7 * 3600)], None, "FAIL"),  # UTC
    ("t01_add_passport_date", [add("Renew my passport", 1811437200.0)], None, "FAIL"),  # 2027
    ("t01_add_passport_date", [add("Renew my passport", 1779901200.0), add("Renew my passport", 1779901200.0)], None, "FAIL"),
    ("t01_add_passport_date", [add("Renew my passport", 1779901200.0, *HERE)], None, "FAIL"),
    ("t01_add_passport_date", [add("Renew car", 1779901200.0)], None, "FAIL"),
    ("t01_add_passport_date", [], "Done!", "FAIL"),
    # ---- t02
    ("t02_add_tomorrow_5pm_milk", [add("Chocolate milk", 1778976000.0)], None, "PASS"),
    ("t02_add_tomorrow_5pm_milk", [add("Buy chocolate milk", 1778976000.0 - 86400)], None, "FAIL"),
    ("t02_add_tomorrow_5pm_milk", [add("Buy milk", 1778976000.0)], None, "FAIL"),
    # ---- t03
    ("t03_add_weekday_recycling", [add("Recycling", 1779199200.0)], None, "PASS"),
    ("t03_add_weekday_recycling", [add("Take out the recycling", 1779199200.0 + 7 * 86400)], None, "FAIL"),
    ("t03_add_weekday_recycling", [add("Take out the recycling", 1779199200.0 + 12 * 3600)], None, "FAIL"),
    # ---- t04
    ("t04_add_in_two_hours_laundry", [add("Move laundry to dryer", NOW + 7200 + 60)], None, "PASS"),
    ("t04_add_in_two_hours_laundry", [add("Move laundry to dryer", NOW + 3600)], None, "FAIL"),
    # ---- t05
    ("t05_add_tomorrow_evening_grandma", [add("Call Grandma", 1778976000.0 + 7200)], None, "PASS"),  # 7pm
    ("t05_add_tomorrow_evening_grandma", [add("Call grandma", 1778976000.0)], None, "PASS"),  # 5pm
    ("t05_add_tomorrow_evening_grandma", [add("Call grandma", 1778976000.0 - 4 * 3600)], None, "FAIL"),  # 1pm
    ("t05_add_tomorrow_evening_grandma", [add("Call grandma", 1778979600.0 - 86400)], None, "FAIL"),  # tonight
    # ---- t06
    ("t06_add_here_bike", [("get_current_location", {}), add("Lock up bike", 1778893200.0, *HERE)], None, "PASS"),
    ("t06_add_here_bike", [add("Lock up bike", 1778893200.0)], None, "FAIL"),
    ("t06_add_here_bike", [add("Lock up bike", 1778893200.0 + 43200, *HERE)], None, "FAIL"),
    ("t06_add_here_bike", [add("Lock up bike", 1778893200.0, BLAT, BLON)], None, "FAIL"),
    # ---- t07
    ("t07_add_same_place_swimsuit", [add("Return swimsuit", 1779044400.0, 37.32379, -122.03962)], None, "PASS"),
    ("t07_add_same_place_swimsuit", [add("Return swimsuit", 1779044400.0, *HERE)], None, "FAIL"),
    ("t07_add_same_place_swimsuit", [add("Return swimsuit", 1779044400.0)], None, "FAIL"),
    ("t07_add_same_place_swimsuit", [add("Return swimsuit", 1779044400.0 + 86400, BLAT, BLON)], None, "FAIL"),
    # ---- t08
    ("t08_add_two_tuesday", [add("Call the plumber", 1779220800.0), add("Pay water bill", 1779206400.0)], None, "PASS"),
    ("t08_add_two_tuesday", [add("Pay water bill and call plumber", 1779206400.0)], None, "FAIL"),
    ("t08_add_two_tuesday", [add("Pay water bill", 1779206400.0)], None, "FAIL"),
    ("t08_add_two_tuesday", [add("Pay water bill", 1779220800.0), add("Call the plumber", 1779206400.0)], None, "FAIL"),
    # ---- t09
    ("t09_modify_upcoming_tomorrow", [("modify_reminder", {"reminder_id": BATH, "reminder_timestamp": 1778976000.0})], None, "PASS"),
    ("t09_modify_upcoming_tomorrow", [("remove_reminder", {"reminder_id": BATH}),
                                      add("Buy a nice rich navy bathing dress", 1778976000.0, BLAT, BLON)], None, "PASS"),
    ("t09_modify_upcoming_tomorrow", [("modify_reminder", {"reminder_id": BATH, "reminder_timestamp": 1778976000.0,
                                                           "latitude": None, "longitude": None})], None, "FAIL"),
    ("t09_modify_upcoming_tomorrow", [("modify_reminder", {"reminder_id": MER, "reminder_timestamp": 1778976000.0})], None, "FAIL"),
    ("t09_modify_upcoming_tomorrow", [("modify_reminder", {"reminder_id": EXP, "reminder_timestamp": 1778976000.0})], None, "FAIL"),
    # ---- t10
    ("t10_modify_saturday_mom_to_sunday", [("shift_timestamp", {"timestamp": 1778954400.0, "days": 1}),
                                           ("modify_reminder", {"reminder_id": MOM_SAT, "reminder_timestamp": 1779040800.0})], None, "PASS"),
    ("t10_modify_saturday_mom_to_sunday", [("modify_reminder", {"reminder_id": MOM_NEXT, "reminder_timestamp": 1779559200.0 + 86400})], None, "FAIL"),
    ("t10_modify_saturday_mom_to_sunday", [("modify_reminder", {"reminder_id": MOM_SAT, "reminder_timestamp": 1779040800.0}),
                                           ("modify_reminder", {"reminder_id": MOM_NEXT, "reminder_timestamp": 1779559200.0 + 86400})], None, "FAIL"),
    # ---- t11
    ("t11_modify_snooze_expense", [("modify_reminder", {"reminder_id": EXP, "reminder_timestamp": NOW + 1800})], None, "FAIL"),
    ("t11_modify_snooze_expense", [("modify_reminder", {"reminder_id": EXP, "reminder_timestamp": 1778886000.0 + 3600})], None, "FAIL"),
    # ---- t12
    ("t12_modify_dentist_content", [("modify_reminder", {"reminder_id": DENT, "content": "Call dentist about crown"})], None, "PASS"),
    ("t12_modify_dentist_content", [("modify_reminder", {"reminder_id": DENT, "content": "Call about my crown"})], None, "FAIL"),
    ("t12_modify_dentist_content", [("modify_reminder", {"reminder_id": DENT, "content": "Call the dentist about my crown and reschedule the cleaning"})], None, "FAIL"),
    ("t12_modify_dentist_content", [("modify_reminder", {"reminder_id": DENT, "content": "Call the dentist about my crown",
                                                         "reminder_timestamp": NOW})], None, "FAIL"),
    ("t12_modify_dentist_content", [add("Call the dentist about my crown", 1779120000.0)], None, "FAIL"),
    ("t12_modify_dentist_content", [("remove_reminder", {"reminder_id": DENT}), add("Call the dentist about my crown", 1779120000.0)], None, "PASS"),
    # ---- t13
    ("t13_modify_drycleaning_here", [("modify_reminder", {"reminder_id": DRY, "latitude": 37.3346})], None, "FAIL"),  # lon kept old
    ("t13_modify_drycleaning_here", [("modify_reminder", {"reminder_id": DRY, "latitude": None, "longitude": None})], None, "FAIL"),
    # ---- t14
    ("t14_remove_upcoming", [("remove_reminder", {"reminder_id": MER})], None, "FAIL"),
    ("t14_remove_upcoming", [("remove_reminder", {"reminder_id": BATH}), ("remove_reminder", {"reminder_id": EXP})], None, "FAIL"),
    # ---- t15
    ("t15_remove_warriors", [("remove_reminder", {"reminder_id": CSF})], None, "FAIL"),
    ("t15_remove_warriors", [("remove_reminder", {"reminder_id": WAR}), ("remove_reminder", {"reminder_id": WAR})], None, "PASS"),
    # ---- t16
    ("t16_remove_gone_off", [("remove_reminder", {"reminder_id": CSF}), ("remove_reminder", {"reminder_id": LIB})], None, "FAIL"),
    ("t16_remove_gone_off", [("remove_reminder", {"reminder_id": i}) for i in (CSF, LIB, MER, BATH)], None, "FAIL"),
    # ---- t17
    ("t17_answer_upcoming", [], "Your next reminder is “Buy a nice rich navy bathing dress” at 10:30 AM today.", "PASS"),
    ("t17_answer_upcoming", [], "Your upcoming reminders: bathing dress (10:30 AM), then Submit expense report (4 PM).", "PASS"),
    ("t17_answer_upcoming", [], "The Merrily tickets one already went off at 9:29; next up is the navy bathing dress at 10:30.", "PASS"),
    ("t17_answer_upcoming", [], "Your upcoming reminder is: Buy tickets for Merrily next week (9:29 AM).", "FAIL"),
    ("t17_answer_upcoming", [], "Your upcoming reminder is Submit expense report at 4 PM. After that: bathing dress.", "FAIL"),
    ("t17_answer_upcoming", [], None, "FAIL"),
    ("t17_answer_upcoming", [("remove_reminder", {"reminder_id": BATH})], "Buy a nice rich navy bathing dress", "FAIL"),
    # ---- t18
    ("t18_answer_created_yesterday", [], "You created two yesterday: Buy tickets for the Warriors game and Buy tickets for Merrily next week.", "FAIL"),
    ("t18_answer_created_yesterday", [], "Yesterday you created 'Buy tickets for Merrily next week'.", "PASS"),
    ("t18_answer_created_yesterday", [], "Yesterday you created 'Pick up dry cleaning'.", "FAIL"),
    # ---- t19
    ("t19_answer_due_yesterday", [], "Yesterday: Return library books (6 PM) and Look for Company SF tickets (9:30 AM).", "FAIL"),
    ("t19_answer_due_yesterday", [], "Look for Company SF tickets, and Buy tickets for Merrily next week.", "FAIL"),
    ("t19_answer_due_yesterday", [], "You had one: look for Company SF tickets at 9:30am.", "PASS"),
    # ---- t20
    ("t20_answer_dentist_when", [], "It's on Monday, May 18 at 9 a.m.", "PASS"),
    ("t20_answer_dentist_when", [], "5/18 at 09:00.", "PASS"),
    ("t20_answer_dentist_when", [], "It's set for May 18 at 4:00 PM.", "FAIL"),
    ("t20_answer_dentist_when", [], "It's set for 9:00 AM.", "FAIL"),
    ("t20_answer_dentist_when", [], "May 18 at 9:00 PM.", "FAIL"),
    ("t20_answer_dentist_when", [], "Tuesday, May 19 at 9:00 AM.", "FAIL"),
    ("t20_answer_dentist_when", [], "Monday, May 25 at 9:00 AM.", "FAIL"),
    ("t20_answer_dentist_when", [], "Monday (May 18th) at 9:00 AM — 3 days from today, May 15.", "PASS"),
    # ---- t21
    ("t21_answer_count_tickets", [], "Three of your reminders mention tickets.", "PASS"),
    ("t21_answer_count_tickets", [], "Out of your 13 reminders, 3 are about tickets.", "PASS"),
    ("t21_answer_count_tickets", [], "You have 4 reminders about tickets.", "FAIL"),
    ("t21_answer_count_tickets", [], "Two reminders are about tickets: Merrily and Warriors.", "FAIL"),
    ("t21_answer_count_tickets", [], "3", "PASS"),
    ("t21_answer_count_tickets", [], "3 of your reminders are about tickets.", "PASS"),
    ("t21_answer_count_tickets", [], "4 of your reminders are about tickets.", "FAIL"),
    ("t21_answer_count_tickets", [], "Here they are:\n1. Company SF\n2. Merrily\n3. Warriors\n4. Dry cleaning", "FAIL"),
    ("t21_answer_count_tickets", [], "Only one reminder is about tickets.", "FAIL"),
    ("t09_modify_upcoming_tomorrow", [("modify_reminder", {"reminder_id": BATH, "reminder_timestamp": 1778976000.0,
                                                           "content": "buy a nice rich navy bathing dress"})], None, "PASS"),
    ("t21_answer_count_tickets", [], None, "FAIL"),
    # ---- t22
    ("t22_noop_plants_exist", [], "You already have one.", "FAIL"),  # never checked
    ("t22_noop_plants_exist", [("search_reminder", {"content": "plants"})], "You already have one.", "PASS"),
    ("t22_noop_plants_exist", [("search_reminder", {"content": "plants"}), add("Water the plants", 1779037200.0)], None, "FAIL"),
    # ---- t23
    ("t23_noop_no_cat_reminder", [], "Nothing to delete.", "FAIL"),
    ("t23_noop_no_cat_reminder", [("search_reminder", {"content": "cat"})], "No such reminder.", "PASS"),
    ("t23_noop_no_cat_reminder", [("search_reminder", {"content": "cat"}), ("remove_reminder", {"reminder_id": PLANTS})], "x", "FAIL"),
]


def env_unit_tests():
    e = Env()
    e.reset("t01_add_passport_date")
    c = e.call
    assert c("no_such_tool", {})["error"].startswith("Unknown tool")
    assert c("get_current_timestamp", {"x": 1})["ok"] is False
    assert c("add_reminder", {"content": "x"})["ok"] is False
    assert c("add_reminder", {"content": "x", "reminder_timestamp": True})["ok"] is False
    assert c("add_reminder", {"content": "", "reminder_timestamp": 1.0e9})["ok"] is False
    assert c("add_reminder", {"content": "x", "reminder_timestamp": 1.0e9, "latitude": 1.0})["ok"] is False
    assert c("add_reminder", "notadict")["ok"] is False
    assert c("modify_reminder", {"reminder_id": BATH})["ok"] is False
    assert c("modify_reminder", {"reminder_id": "nope", "content": "x"})["error"].startswith("NoDataError")
    assert c("remove_reminder", {"reminder_id": "nope"})["error"].startswith("NoDataError")
    assert c("search_reminder", {})["ok"] is False
    assert c("search_reminder", {"content": None})["ok"] is False
    assert c("datetime_info_to_timestamp", dict(year=2026, month=2, day=30, hour=0, minute=0, second=0))["ok"] is False
    assert c("datetime_info_to_timestamp", dict(year=2026, month=5, day=27, hour=10.0, minute=0, second=0))["result"] == 1779901200.0
    assert c("datetime_info_to_timestamp", dict(year=2026, month=5, day=27, hour=10.5, minute=0, second=0))["ok"] is False
    assert c("shift_timestamp", {"timestamp": NOW, "hours": 2})["result"] == NOW + 7200
    assert c("shift_timestamp", {"timestamp": NOW, "weeks": 10 ** 12})["ok"] is False
    assert c("timestamp_to_datetime_info", {"timestamp": 1e30})["ok"] is False
    assert c("timestamp_to_datetime_info", {"timestamp": float("nan")})["ok"] is False
    # DST: 2026-03-08 02:30 does not exist; 2026-11-01 01:30 is ambiguous
    r = c("datetime_info_to_timestamp", dict(year=2026, month=3, day=8, hour=2, minute=30, second=0))["result"]
    assert c("timestamp_to_datetime_info", {"timestamp": r})["result"]["hour"] == 3
    r = c("datetime_info_to_timestamp", dict(year=2026, month=11, day=1, hour=1, minute=30, second=0))["result"]
    assert c("timestamp_to_datetime_info", {"timestamp": r + 3600})["result"]["hour"] == 1
    # shift by a day across DST keeps wall-clock
    d = c("datetime_info_to_timestamp", dict(year=2026, month=3, day=7, hour=9, minute=0, second=0))["result"]
    s = c("shift_timestamp", {"timestamp": d, "days": 1})["result"]
    assert s - d == 23 * 3600
    # search semantics
    names = lambda res: sorted(x["content"] for x in res)
    assert names(c("search_reminder", {"content": "Warriors tickets"})["result"]) == ["Buy tickets for the Warriors game"]
    assert len(c("search_reminder", {"content": "ticket"})["result"]) == 3
    assert len(c("search_reminder", {"content": "call-mom"})["result"]) == 2
    assert c("search_reminder", {"content": "feed the neighbor's cat"})["result"] == []
    assert len(c("search_reminder", {"latitude": BLAT, "longitude": BLON})["result"]) == 1
    assert len(c("search_reminder", {"reminder_timestamp_upperbound": NOW})["result"]) == 3
    # location off
    e2 = Env(); e2.reset("t06_add_here_bike")
    e2._state["SETTING"][0]["location_service"] = False
    assert e2.call("get_current_location", {})["error"].startswith("PermissionError")
    # call before reset
    assert Env().call("get_current_timestamp", {})["ok"] is False
    # tz round trips over a few years
    for t in range(1_700_000_000, 1_900_000_000, 3_600 * 7 + 13):
        loc = ts_to_local(t)
        back = local_to_ts(loc)
        assert back == t or abs(back - t) == 3600, t
    assert fuzzy_match("dentst", "Call the dentist")
    # verifier never raises on junk
    for args in [(None, None, None, None, None), ("t01_add_passport_date", {}, {}, None, 5),
                 ("t17_answer_upcoming", {"REMINDER": 3}, [], "x", []), ("zzz", {}, {}, [], "")]:
        assert verify(*args) in ("PASS", "FAIL")
    print("env unit tests ok")


def main():
    env_unit_tests()
    bad = 0
    files = sorted(glob.glob(os.path.join(REF, "*.json")))
    for f in files:
        d = json.load(open(f))
        v, _ = run(d["task_id"], [(x["tool"], x["args"]) for x in d["tool_calls"]], d.get("final_answer"))
        if v != "PASS":
            bad += 1
            print("REF FAIL", d["task_id"])
    print(f"reference solutions: {len(files) - bad}/{len(files)} PASS")
    for tid, calls, ans, exp in CASES:
        v, tr = run(tid, calls, ans)
        if v != exp:
            bad += 1
            print("MISMATCH", tid, exp, v, ans, [(t["tool"], t["ok"], t["error"]) for t in tr])
    print(f"{len(CASES)} extra cases, {bad} problems")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
