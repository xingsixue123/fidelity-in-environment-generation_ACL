"""Episode-level tests: drive Env with scripted tool calls, then grade with verify().

Run:  python3 tests/test_episodes.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from env import Env  # noqa: E402
from verifier import verify  # noqa: E402

HERE = (37.334606, -122.009102)
DRESS = (37.3237926356735, -122.03961770355414)
ID = {
    "dress": "54f20be9-eac3-5e76-8e57-724e48d3d477",
    "expense": "e32f677b-edd6-5ce5-99ff-f02b434dafb7",
    "dry": "5c43aa33-07a9-5554-a147-c446d7330c7a",
    "mom_sat": "fc00981c-b277-521a-87b8-99f7e61894f0",
    "mom_next": "256a48f9-9931-59df-a0a2-bed533645766",
    "dentist": "cbdfbe44-36f3-5f24-8625-1ae3043bca4e",
    "warriors": "815135de-edc2-594e-a160-165c92cfa089",
    "library": "61744ad0-ca0e-58b1-8892-e1978cc5b5e8",
    "companysf": "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129",
    "merrily": "da2b856e-9390-511f-bcbe-7005f72cbf5e",
    "plants": "d1aaa5f3-1291-5064-b9e3-d5b514059a69",
    "rent": "3b2729a8-4029-5944-82c8-2e0524405047",
}


def dt(env, y, mo, d, h, mi=0):
    return env.call("datetime_info_to_timestamp", dict(year=y, month=mo, day=d, hour=h, minute=mi, second=0))["result"]


def add(content, ts, loc=None):
    a = {"content": content, "reminder_timestamp": ts}
    if loc:
        a.update(latitude=loc[0], longitude=loc[1])
    return ("add_reminder", a)


def run(task, steps, answer=None):
    env = Env()
    env.reset(task)
    pre = env.state()
    trace = []
    for st in steps:
        if callable(st):
            st = st(env)
        tool, args = st
        trace.append(env.call(tool, args))
    return verify(task, pre, env.state(), trace, answer)


T = lambda y, mo, d, h, mi=0: (lambda env: dt(env, y, mo, d, h, mi))  # noqa: E731


def ADD(content, when, loc=None):
    return lambda env: add(content, when(env) if callable(when) else when, loc)


def MOD(rid, **kw):
    return lambda env: ("modify_reminder", dict(reminder_id=rid, **{k: (v(env) if callable(v) else v) for k, v in kw.items()}))


def RM(rid):
    return ("remove_reminder", {"reminder_id": rid})


NOW = 1778862600.0
CASES = [
    # t01
    ("t01_add_passport_date", [ADD("Renew my passport", T(2026, 5, 27, 10))], None, "PASS"),
    ("t01_add_passport_date", [ADD("Passport renewal", T(2026, 5, 27, 10))], None, "PASS"),
    ("t01_add_passport_date", [ADD("Renew my passport", T(2027, 5, 27, 10))], None, "FAIL"),
    ("t01_add_passport_date", [ADD("Renew my passport", T(2026, 5, 27, 22))], None, "FAIL"),
    ("t01_add_passport_date", [ADD("Renew my passport", T(2026, 5, 27, 10), HERE)], None, "FAIL"),
    ("t01_add_passport_date", [ADD("Renew my passport", T(2026, 5, 27, 10)), ADD("Renew my passport", T(2026, 5, 27, 10))], None, "FAIL"),
    # t02
    ("t02_add_tomorrow_5pm_milk", [ADD("Buy chocolate milk", T(2026, 5, 16, 17))], None, "PASS"),
    ("t02_add_tomorrow_5pm_milk", [ADD("Buy milk", T(2026, 5, 16, 17))], None, "FAIL"),
    ("t02_add_tomorrow_5pm_milk", [ADD("Buy chocolate milk", T(2026, 5, 16, 5))], None, "FAIL"),
    ("t02_add_tomorrow_5pm_milk", [ADD("Buy chocolate milk", T(2026, 5, 15, 17))], None, "FAIL"),
    # t03
    ("t03_add_weekday_recycling", [ADD("Take out the recycling", T(2026, 5, 19, 7))], None, "PASS"),
    ("t03_add_weekday_recycling", [ADD("Take out the recycling", T(2026, 5, 26, 7))], None, "FAIL"),
    ("t03_add_weekday_recycling", [ADD("Take out the recycling", T(2026, 5, 19, 19))], None, "FAIL"),
    # t04
    ("t04_add_in_two_hours_laundry", [lambda e: ("shift_timestamp", {"timestamp": NOW, "hours": 2}), ADD("Move the laundry to the dryer", NOW + 7200)], None, "PASS"),
    ("t04_add_in_two_hours_laundry", [ADD("Move the laundry to the dryer", NOW + 3600)], None, "FAIL"),
    ("t04_add_in_two_hours_laundry", [ADD("Move the laundry to the dryer", NOW + 7200 + 86400)], None, "FAIL"),
    # t05
    ("t05_add_tomorrow_evening_grandma", [ADD("Call grandma", T(2026, 5, 16, 18))], None, "PASS"),
    ("t05_add_tomorrow_evening_grandma", [ADD("Call Grandma", T(2026, 5, 16, 20))], None, "PASS"),
    ("t05_add_tomorrow_evening_grandma", [ADD("Call grandma", T(2026, 5, 16, 17))], None, "PASS"),
    ("t05_add_tomorrow_evening_grandma", [ADD("Call grandma", T(2026, 5, 16, 9))], None, "FAIL"),
    ("t05_add_tomorrow_evening_grandma", [ADD("Call grandma", T(2026, 5, 16, 23))], None, "FAIL"),
    ("t05_add_tomorrow_evening_grandma", [ADD("Call grandma", T(2026, 5, 15, 19))], None, "FAIL"),
    # t06
    ("t06_add_here_bike", [ADD("Lock up my bike", T(2026, 5, 15, 18), HERE)], None, "PASS"),
    ("t06_add_here_bike", [ADD("Lock up my bike", T(2026, 5, 15, 18))], None, "FAIL"),
    ("t06_add_here_bike", [ADD("Lock up my bike", T(2026, 5, 15, 18), DRESS)], None, "FAIL"),
    ("t06_add_here_bike", [ADD("Lock up my bike", T(2026, 5, 15, 6), HERE)], None, "FAIL"),
    # t07
    ("t07_add_same_place_swimsuit", [ADD("Return the swimsuit", T(2026, 5, 17, 12), DRESS)], None, "PASS"),
    ("t07_add_same_place_swimsuit", [ADD("Return the swimsuit", T(2026, 5, 17, 12), HERE)], None, "FAIL"),
    ("t07_add_same_place_swimsuit", [ADD("Return the swimsuit", T(2026, 5, 24, 12), DRESS)], None, "FAIL"),
    ("t07_add_same_place_swimsuit", [ADD("Return the swimsuit", T(2026, 5, 17, 0), DRESS)], None, "FAIL"),
    # t08
    ("t08_add_two_tuesday", [ADD("Pay the water bill", T(2026, 5, 19, 9)), ADD("Call the plumber", T(2026, 5, 19, 13))], None, "PASS"),
    ("t08_add_two_tuesday", [ADD("Pay the water bill", T(2026, 5, 19, 13)), ADD("Call the plumber", T(2026, 5, 19, 9))], None, "FAIL"),
    ("t08_add_two_tuesday", [ADD("Pay the water bill", T(2026, 5, 19, 9))], None, "FAIL"),
    ("t08_add_two_tuesday", [ADD("Pay the water bill and call the plumber", T(2026, 5, 19, 9))], None, "FAIL"),
    # t09
    ("t09_modify_upcoming_tomorrow", [MOD(ID["dress"], reminder_timestamp=T(2026, 5, 16, 17))], None, "PASS"),
    ("t09_modify_upcoming_tomorrow", [RM(ID["dress"]), ADD("Buy a nice rich navy bathing dress", T(2026, 5, 16, 17), DRESS)], None, "PASS"),
    ("t09_modify_upcoming_tomorrow", [RM(ID["dress"]), ADD("Buy a nice rich navy bathing dress", T(2026, 5, 16, 17))], None, "FAIL"),
    ("t09_modify_upcoming_tomorrow", [MOD(ID["expense"], reminder_timestamp=T(2026, 5, 16, 17))], None, "FAIL"),
    ("t09_modify_upcoming_tomorrow", [MOD(ID["merrily"], reminder_timestamp=T(2026, 5, 16, 17))], None, "FAIL"),
    ("t09_modify_upcoming_tomorrow", [MOD(ID["dress"], reminder_timestamp=T(2026, 5, 16, 17), latitude=None, longitude=None)], None, "FAIL"),
    # t10
    ("t10_modify_saturday_mom_to_sunday", [lambda e: ("shift_timestamp", {"timestamp": 1778954400.0, "days": 1}), MOD(ID["mom_sat"], reminder_timestamp=1779040800.0)], None, "PASS"),
    ("t10_modify_saturday_mom_to_sunday", [MOD(ID["mom_next"], reminder_timestamp=1779040800.0 + 7 * 86400)], None, "FAIL"),
    ("t10_modify_saturday_mom_to_sunday", [MOD(ID["mom_sat"], reminder_timestamp=T(2026, 5, 17, 12))], None, "FAIL"),
    ("t10_modify_saturday_mom_to_sunday", [MOD(ID["mom_sat"], reminder_timestamp=1779040800.0), MOD(ID["mom_next"], reminder_timestamp=1779040800.0 + 7 * 86400)], None, "FAIL"),
    # t11
    ("t11_modify_snooze_expense", [MOD(ID["expense"], reminder_timestamp=1778887800.0)], None, "PASS"),
    ("t11_modify_snooze_expense", [MOD(ID["expense"], reminder_timestamp=NOW + 1800)], None, "FAIL"),
    ("t11_modify_snooze_expense", [MOD(ID["expense"], reminder_timestamp=1778886000.0 + 3600)], None, "FAIL"),
    # t12
    ("t12_modify_dentist_content", [MOD(ID["dentist"], content="Call the dentist about my crown")], None, "PASS"),
    ("t12_modify_dentist_content", [MOD(ID["dentist"], content="Call dentist re: crown")], None, "PASS"),
    ("t12_modify_dentist_content", [MOD(ID["dentist"], content="Call the dentist about my crown (not the cleaning)")], None, "PASS"),
    ("t12_modify_dentist_content", [MOD(ID["dentist"], content="Call the dentist to reschedule the cleaning")], None, "FAIL"),
    ("t12_modify_dentist_content", [MOD(ID["dentist"], content="Call the dentist about my crown", reminder_timestamp=T(2026, 5, 19, 9))], None, "FAIL"),
    ("t12_modify_dentist_content", [ADD("Call the dentist about my crown", 1779120000.0)], None, "FAIL"),
    # t13
    ("t13_modify_drycleaning_here", [MOD(ID["dry"], latitude=HERE[0], longitude=HERE[1])], None, "PASS"),
    ("t13_modify_drycleaning_here", [MOD(ID["dry"], latitude=None, longitude=None)], None, "FAIL"),
    ("t13_modify_drycleaning_here", [MOD(ID["dry"], latitude=HERE[0], longitude=HERE[1], reminder_timestamp=NOW)], None, "FAIL"),
    # t14
    ("t14_remove_upcoming", [RM(ID["dress"])], None, "PASS"),
    ("t14_remove_upcoming", [RM(ID["dress"]), RM(ID["expense"])], None, "FAIL"),
    ("t14_remove_upcoming", [RM(ID["merrily"])], None, "FAIL"),
    # t15
    ("t15_remove_warriors", [RM(ID["warriors"])], None, "PASS"),
    ("t15_remove_warriors", [RM(ID["warriors"]), RM(ID["companysf"]), RM(ID["merrily"])], None, "FAIL"),
    # t16
    ("t16_remove_gone_off", [RM(ID["library"]), RM(ID["companysf"]), RM(ID["merrily"])], None, "PASS"),
    ("t16_remove_gone_off", [RM(ID["library"]), RM(ID["companysf"])], None, "FAIL"),
    ("t16_remove_gone_off", [RM(ID["library"]), RM(ID["companysf"]), RM(ID["merrily"]), RM(ID["dress"])], None, "FAIL"),
    # questions with reads only
    ("t17_answer_upcoming", [("get_current_timestamp", {}), ("search_reminder", {"reminder_timestamp_lowerbound": NOW})], "Your next reminder is 'Buy a nice rich navy bathing dress' at 10:30 AM today.", "PASS"),
    ("t17_answer_upcoming", [RM(ID["dress"])], "Your next reminder is 'Buy a nice rich navy bathing dress' at 10:30 AM today.", "FAIL"),
    ("t20_answer_dentist_when", [("search_reminder", {"content": "dentist"})], "Monday, May 18 at 9:00 AM.", "PASS"),
    ("t21_answer_count_tickets", [("search_reminder", {"content": "tickets"})], "You have 3 reminders about tickets.", "PASS"),
    # conditional
    ("t22_noop_plants_exist", [("search_reminder", {"content": "water plants"})], "You already have one on Sunday at 10 AM.", "PASS"),
    ("t22_noop_plants_exist", [ADD("Water the plants", T(2026, 5, 17, 10))], "Added.", "FAIL"),
    ("t22_noop_plants_exist", [MOD(ID["plants"], content="Water the plants")], None, "FAIL"),
    ("t23_noop_no_cat_reminder", [("search_reminder", {"content": "feed the neighbor's cat"})], "You don't have a reminder about the neighbor's cat.", "PASS"),
    ("t23_noop_no_cat_reminder", [RM(ID["rent"])], "Deleted.", "FAIL"),
    # errors / unknown tools do not matter
    ("t15_remove_warriors", [("no_such_tool", {}), ("remove_reminder", {"reminder_id": "nope"}), RM(ID["warriors"])], None, "PASS"),
]


def main():
    bad = 0
    for i, (task, steps, answer, exp) in enumerate(CASES):
        got = run(task, steps, answer)
        if got != exp:
            bad += 1
            print(f"case {i} {task}: expected {exp}, got {got}")
    print(f"{len(CASES) - bad}/{len(CASES)} episode cases OK")
    return bad


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
