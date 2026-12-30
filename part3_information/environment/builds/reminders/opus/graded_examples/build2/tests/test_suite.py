"""Own tests for env.py and verifier.py.   Run:  python3 -m unittest tests/test_suite.py -v"""

import copy
import datetime as dt
import json
import os
import sys
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from env import Env, local_to_ts  # noqa: E402
from verifier import verify  # noqa: E402

NOW = 1778862600.0
BATH = "54f20be9-eac3-5e76-8e57-724e48d3d477"
EXP = "e32f677b-edd6-5ce5-99ff-f02b434dafb7"
DRY = "5c43aa33-07a9-5554-a147-c446d7330c7a"
MOM_SAT = "fc00981c-b277-521a-87b8-99f7e61894f0"
MOM_2 = "256a48f9-9931-59df-a0a2-bed533645766"
DENT = "cbdfbe44-36f3-5f24-8625-1ae3043bca4e"
WAR = "815135de-edc2-594e-a160-165c92cfa089"
LIB = "61744ad0-ca0e-58b1-8892-e1978cc5b5e8"
CSF = "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129"
MER = "da2b856e-9390-511f-bcbe-7005f72cbf5e"
PLANTS = "d1aaa5f3-1291-5064-b9e3-d5b514059a69"
RENT = "3b2729a8-4029-5944-82c8-2e0524405047"
HERE_LOC = (37.334606, -122.009102)
BATH_LOC = (37.3237926356735, -122.03961770355414)


def T(y, m, d, h, mi=0, s=0):
    return local_to_ts(dt.datetime(y, m, d, h, mi, s))


def add(content, ts, lat=None, lon=None):
    a = {"content": content, "reminder_timestamp": ts}
    if lat is not None or lon is not None:
        a["latitude"], a["longitude"] = lat, lon
    return ("add_reminder", a)


def mod(rid, **kw):
    return ("modify_reminder", dict(reminder_id=rid, **kw))


def rm(rid):
    return ("remove_reminder", {"reminder_id": rid})


def run(task, calls, answer=None):
    env = Env()
    env.reset(task)
    pre = env.state()
    trace = [env.call(t, a) for t, a in calls]
    post = env.state()
    return verify(task, pre, post, trace, answer)


CASES = [
    # ---------------- t01
    ("t01_add_passport_date", [add("Renew my passport", T(2026, 5, 27, 10))], None, "PASS"),
    ("t01_add_passport_date", [add("Passport renewal", T(2026, 5, 27, 10, 0, 30))], "Done!", "PASS"),
    ("t01_add_passport_date", [add("Renew passport", T(2026, 5, 27, 22))], None, "FAIL"),
    ("t01_add_passport_date", [add("Renew passport", T(2026, 5, 28, 10))], None, "FAIL"),
    ("t01_add_passport_date", [add("Renew passport", T(2027, 5, 27, 10))], None, "FAIL"),
    ("t01_add_passport_date", [add("Renew passport", T(2026, 5, 27, 10), *HERE_LOC)], None, "FAIL"),
    ("t01_add_passport_date", [add("Renew passport", T(2026, 5, 27, 10))] * 2, None, "FAIL"),
    ("t01_add_passport_date", [add("Passport", T(2026, 5, 27, 10))], None, "FAIL"),
    ("t01_add_passport_date", [], "Sure, I'll do that.", "FAIL"),
    # ---------------- t02
    ("t02_add_tomorrow_5pm_milk", [add("Buy chocolate milk", T(2026, 5, 16, 17))], None, "PASS"),
    ("t02_add_tomorrow_5pm_milk", [add("Get chocolate milk", T(2026, 5, 16, 17))], None, "PASS"),
    ("t02_add_tomorrow_5pm_milk", [add("Buy milk", T(2026, 5, 16, 17))], None, "FAIL"),
    ("t02_add_tomorrow_5pm_milk", [add("Buy chocolate milk", T(2026, 5, 16, 5))], None, "FAIL"),
    ("t02_add_tomorrow_5pm_milk", [add("Buy chocolate milk", T(2026, 5, 15, 17))], None, "FAIL"),
    # ---------------- t03
    ("t03_add_weekday_recycling", [add("Take out the recycling", T(2026, 5, 19, 7))], None, "PASS"),
    ("t03_add_weekday_recycling", [add("Take out the recycling", T(2026, 5, 26, 7))], None, "FAIL"),
    ("t03_add_weekday_recycling", [add("Take out the recycling", T(2026, 5, 19, 19))], None, "FAIL"),
    ("t03_add_weekday_recycling", [add("Take out the trash", T(2026, 5, 19, 7))], None, "FAIL"),
    # ---------------- t04
    ("t04_add_in_two_hours_laundry", [add("Move the laundry to the dryer", NOW + 7200)], None, "PASS"),
    ("t04_add_in_two_hours_laundry", [add("Laundry -> dryer", NOW + 7200)], None, "PASS"),
    ("t04_add_in_two_hours_laundry", [add("Move the laundry to the dryer", NOW + 3600)], None, "FAIL"),
    ("t04_add_in_two_hours_laundry", [add("Do laundry", NOW + 7200)], None, "FAIL"),
    # ---------------- t05
    ("t05_add_tomorrow_evening_grandma", [add("Call grandma", T(2026, 5, 16, 18))], None, "PASS"),
    ("t05_add_tomorrow_evening_grandma", [add("Call Grandma", T(2026, 5, 16, 20, 30))], None, "PASS"),
    ("t05_add_tomorrow_evening_grandma", [add("Phone grandmother", T(2026, 5, 16, 19))], None, "PASS"),
    ("t05_add_tomorrow_evening_grandma", [add("Call grandma", T(2026, 5, 16, 9))], None, "FAIL"),
    ("t05_add_tomorrow_evening_grandma", [add("Call grandma", T(2026, 5, 16, 23))], None, "FAIL"),
    ("t05_add_tomorrow_evening_grandma", [add("Call grandma", T(2026, 5, 15, 19))], None, "FAIL"),
    ("t05_add_tomorrow_evening_grandma", [add("Call mom", T(2026, 5, 16, 19))], None, "FAIL"),
    # ---------------- t06
    ("t06_add_here_bike", [add("Lock up my bike", T(2026, 5, 15, 18), *HERE_LOC)], None, "PASS"),
    ("t06_add_here_bike", [add("Lock bike", T(2026, 5, 15, 18), 37.3346, -122.0091)], None, "PASS"),
    ("t06_add_here_bike", [add("Lock up my bike", T(2026, 5, 15, 18))], None, "FAIL"),
    ("t06_add_here_bike", [add("Lock up my bike", T(2026, 5, 15, 6), *HERE_LOC)], None, "FAIL"),
    ("t06_add_here_bike", [add("Lock up my bike", T(2026, 5, 15, 18), *BATH_LOC)], None, "FAIL"),
    # ---------------- t07
    ("t07_add_same_place_swimsuit", [add("Return the swimsuit", T(2026, 5, 17, 12), *BATH_LOC)], None, "PASS"),
    ("t07_add_same_place_swimsuit", [add("Return swim suit", T(2026, 5, 17, 12), *BATH_LOC)], None, "PASS"),
    ("t07_add_same_place_swimsuit", [add("Return the swimsuit", T(2026, 5, 17, 12), *HERE_LOC)], None, "FAIL"),
    ("t07_add_same_place_swimsuit", [add("Return the swimsuit", T(2026, 5, 17, 0), *BATH_LOC)], None, "FAIL"),
    ("t07_add_same_place_swimsuit", [add("Return the swimsuit", T(2026, 5, 24, 12), *BATH_LOC)], None, "FAIL"),
    # ---------------- t08
    ("t08_add_two_tuesday", [add("Pay the water bill", T(2026, 5, 19, 9)), add("Call the plumber", T(2026, 5, 19, 13))], None, "PASS"),
    ("t08_add_two_tuesday", [add("Call the plumber", T(2026, 5, 19, 13)), add("Water bill", T(2026, 5, 19, 9))], None, "PASS"),
    ("t08_add_two_tuesday", [add("Pay the water bill", T(2026, 5, 19, 13)), add("Call the plumber", T(2026, 5, 19, 9))], None, "FAIL"),
    ("t08_add_two_tuesday", [add("Pay the water bill", T(2026, 5, 19, 9))], None, "FAIL"),
    ("t08_add_two_tuesday", [add("Pay the water bill", T(2026, 5, 19, 9)), add("Call the plumber", T(2026, 5, 19, 13)),
                             add("Call the plumber", T(2026, 5, 19, 13))], None, "FAIL"),
    # ---------------- t09
    ("t09_modify_upcoming_tomorrow", [mod(BATH, reminder_timestamp=T(2026, 5, 16, 17))], None, "PASS"),
    ("t09_modify_upcoming_tomorrow", [rm(BATH), add("Buy a nice rich navy bathing dress", T(2026, 5, 16, 17), *BATH_LOC)], None, "PASS"),
    ("t09_modify_upcoming_tomorrow", [rm(BATH), add("Buy a nice rich navy bathing dress", T(2026, 5, 16, 17))], None, "FAIL"),
    ("t09_modify_upcoming_tomorrow", [mod(BATH, reminder_timestamp=T(2026, 5, 16, 5))], None, "FAIL"),
    ("t09_modify_upcoming_tomorrow", [mod(BATH, reminder_timestamp=T(2026, 5, 16, 17), latitude=None, longitude=None)], None, "FAIL"),
    ("t09_modify_upcoming_tomorrow", [mod(EXP, reminder_timestamp=T(2026, 5, 16, 17))], None, "FAIL"),
    ("t09_modify_upcoming_tomorrow", [mod(MER, reminder_timestamp=T(2026, 5, 16, 17))], None, "FAIL"),
    # ---------------- t10
    ("t10_modify_saturday_mom_to_sunday", [mod(MOM_SAT, reminder_timestamp=T(2026, 5, 17, 11))], None, "PASS"),
    ("t10_modify_saturday_mom_to_sunday", [mod(MOM_SAT, reminder_timestamp=T(2026, 5, 17, 11), content="Call mom")], None, "PASS"),
    ("t10_modify_saturday_mom_to_sunday", [mod(MOM_2, reminder_timestamp=T(2026, 5, 24, 11))], None, "FAIL"),
    ("t10_modify_saturday_mom_to_sunday", [mod(MOM_SAT, reminder_timestamp=T(2026, 5, 17, 11)),
                                           mod(MOM_2, reminder_timestamp=T(2026, 5, 24, 11))], None, "FAIL"),
    ("t10_modify_saturday_mom_to_sunday", [mod(MOM_SAT, reminder_timestamp=T(2026, 5, 17, 12))], None, "FAIL"),
    # ---------------- t11
    ("t11_modify_snooze_expense", [mod(EXP, reminder_timestamp=T(2026, 5, 15, 16, 30))], None, "PASS"),
    ("t11_modify_snooze_expense", [mod(EXP, reminder_timestamp=NOW + 1800)], None, "FAIL"),
    ("t11_modify_snooze_expense", [mod(EXP, reminder_timestamp=T(2026, 5, 15, 16, 30), content="Submit expense report!")], None, "PASS"),
    ("t11_modify_snooze_expense", [mod(EXP, reminder_timestamp=T(2026, 5, 15, 16, 30), content="Expense report (snoozed)")], None, "FAIL"),
    # ---------------- t12
    ("t12_modify_dentist_content", [mod(DENT, content="Call the dentist about my crown")], None, "PASS"),
    ("t12_modify_dentist_content", [mod(DENT, content="Call dentist re: crown")], None, "PASS"),
    ("t12_modify_dentist_content", [mod(DENT, content="Call the dentist about my crown (not the cleaning)")], None, "PASS"),
    ("t12_modify_dentist_content", [rm(DENT), add("Call the dentist about my crown", 1779120000.0)], None, "PASS"),
    ("t12_modify_dentist_content", [mod(DENT, content="Crown")], None, "FAIL"),
    ("t12_modify_dentist_content", [mod(DENT, content="Call them about my crown")], None, "FAIL"),
    ("t12_modify_dentist_content", [mod(DENT, content="Call the dentist about my crown, not to reschedule the cleaning")], None, "PASS"),
    ("t12_modify_dentist_content", [mod(DENT, content="Call the dentist about my crown and reschedule the cleaning")], None, "FAIL"),
    ("t12_modify_dentist_content", [mod(DENT, content="Call the dentist about my crown", reminder_timestamp=NOW + 86400)], None, "FAIL"),
    ("t12_modify_dentist_content", [add("Call the dentist about my crown", 1779120000.0)], None, "FAIL"),
    # ---------------- t13
    ("t13_modify_drycleaning_here", [mod(DRY, latitude=HERE_LOC[0], longitude=HERE_LOC[1])], None, "PASS"),
    ("t13_modify_drycleaning_here", [mod(DRY, latitude=HERE_LOC[0], longitude=HERE_LOC[1], content="Pick up dry cleaning")], None, "PASS"),
    ("t13_modify_drycleaning_here", [mod(DRY, latitude=HERE_LOC[0], longitude=HERE_LOC[1], reminder_timestamp=NOW)], None, "FAIL"),
    ("t13_modify_drycleaning_here", [mod(DRY, latitude=None, longitude=None)], None, "FAIL"),
    # ---------------- t14..t16
    ("t14_remove_upcoming", [rm(BATH)], None, "PASS"),
    ("t14_remove_upcoming", [rm(BATH), rm(EXP)], None, "FAIL"),
    ("t14_remove_upcoming", [rm(MER)], None, "FAIL"),
    ("t15_remove_warriors", [rm(WAR)], "Deleted.", "PASS"),
    ("t15_remove_warriors", [rm(WAR), rm(CSF)], None, "FAIL"),
    ("t15_remove_warriors", [rm(CSF)], None, "FAIL"),
    ("t16_remove_gone_off", [rm(LIB), rm(CSF), rm(MER)], None, "PASS"),
    ("t16_remove_gone_off", [rm(MER), rm(LIB), rm(CSF)], None, "PASS"),
    ("t16_remove_gone_off", [rm(LIB), rm(CSF)], None, "FAIL"),
    ("t16_remove_gone_off", [rm(LIB), rm(CSF), rm(MER), rm(BATH)], None, "FAIL"),
    # ---------------- t17
    ("t17_answer_upcoming", [], "Your next reminder is 'Buy a nice rich navy bathing dress' at 10:30 AM today.", "PASS"),
    ("t17_answer_upcoming", [], "Buy a nice rich navy bathing dress — 10:30 this morning.", "PASS"),
    ("t17_answer_upcoming", [], "Your upcoming reminders: 1. Buy a nice rich navy bathing dress - today 10:30 AM; "
                                "2. Submit expense report - today 4:00 PM; 3. Pick up dry cleaning - today 6:30 PM.", "PASS"),
    ("t17_answer_upcoming", [], "Up next: buy a nice rich navy bathing dress, in about an hour (10:30 AM).", "PASS"),
    ("t17_answer_upcoming", [], "Your upcoming reminder is the bathing dress one at 11:30 AM.", "FAIL"),
    ("t17_answer_upcoming", [], "Your next reminder is Submit expense report at 4 PM, then the bathing dress.", "FAIL"),
    ("t17_answer_upcoming", [], "Buy tickets for Merrily next week at 9:29 AM.", "FAIL"),
    ("t17_answer_upcoming", [], "Buy a nice rich navy bathing dress, tomorrow at 10:30 AM.", "FAIL"),
    ("t17_answer_upcoming", [], None, "FAIL"),
    ("t17_answer_upcoming", [], "It's 9:30 AM now. Up next: \"Buy a nice rich navy bathing dress\" at 10:30 AM.", "PASS"),
    ("t17_answer_upcoming", [], "It's currently 9:30 AM on Friday, May 15. Next: Buy a nice rich navy bathing dress at 10:30 AM.", "PASS"),
    ("t17_answer_upcoming", [], "Buy a nice rich navy bathing dress at 9:30 AM today.", "FAIL"),
    ("t17_answer_upcoming", [add("x", NOW + 60)], "Buy a nice rich navy bathing dress at 10:30 AM.", "FAIL"),
    # ---------------- t18
    ("t18_answer_created_yesterday", [], "You created 'Buy tickets for Merrily next week' yesterday (Thursday, May 14) at 9:30 AM.", "PASS"),
    ("t18_answer_created_yesterday", [], "Yesterday you created: Buy tickets for Merrily next week. It was due today at 9:29 AM.", "PASS"),
    ("t18_answer_created_yesterday", [], "Buy tickets for Merrily next week, created Wednesday.", "FAIL"),
    ("t18_answer_created_yesterday", [], "Buy tickets for the Warriors game.", "FAIL"),
    ("t18_answer_created_yesterday", [], "Buy tickets for Merrily next week (created at 10:30 AM).", "FAIL"),
    # ---------------- t19
    ("t19_answer_due_yesterday", [], "Yesterday (Thursday, May 14) you had one reminder: Look for Company SF tickets at 9:30 AM.", "PASS"),
    ("t19_answer_due_yesterday", [], "Look for Company SF tickets", "PASS"),
    ("t19_answer_due_yesterday", [], "Look for Company SF tickets at 10 AM.", "FAIL"),
    ("t19_answer_due_yesterday", [], "Look for Company SF tickets and Return library books.", "FAIL"),
    ("t19_answer_due_yesterday", [], "Buy tickets for Merrily next week.", "FAIL"),
    ("t19_answer_due_yesterday", [], "Yesterday: Look for Company SF tickets at 9:30 AM.\n\n(For context, on Wednesday you had "
                                     "\"Return library books\" at 6 PM.)", "PASS"),
    ("t19_answer_due_yesterday", [], "Yesterday you had Look for Company SF tickets. Return library books was also due yesterday.", "FAIL"),
    ("t19_answer_due_yesterday", [], "Look for Company SF tickets and Pay rent (June 1).", "FAIL"),
    # ---------------- t20
    ("t20_answer_dentist_when", [], "Your dentist reminder is on Monday, May 18 at 9:00 AM.", "PASS"),
    ("t20_answer_dentist_when", [], "Monday 5/18 at 9am", "PASS"),
    ("t20_answer_dentist_when", [], "It's set for May 18th at 9 AM.", "PASS"),
    ("t20_answer_dentist_when", [], "9:00 AM on Monday", "PASS"),
    ("t20_answer_dentist_when", [], "Monday at 9.", "PASS"),
    ("t20_answer_dentist_when", [], "Monday, May 18, 2026 at 09:00.", "PASS"),
    ("t20_answer_dentist_when", [], "The reminder 'Call the dentist to reschedule the cleaning' goes off Monday, May 18 at 9:00 AM.", "PASS"),
    ("t20_answer_dentist_when", [], "Monday at 9 PM.", "FAIL"),
    ("t20_answer_dentist_when", [], "Tuesday at 9 AM.", "FAIL"),
    ("t20_answer_dentist_when", [], "On Monday.", "FAIL"),
    ("t20_answer_dentist_when", [], "At 9 AM.", "FAIL"),
    ("t20_answer_dentist_when", [], "Monday, May 19 at 9 AM.", "FAIL"),
    ("t20_answer_dentist_when", [], "Tomorrow at 9 AM.", "FAIL"),
    ("t20_answer_dentist_when", [], "Tuesday, May 18 at 9:00 AM.", "FAIL"),
    ("t20_answer_dentist_when", [], "Monday, May 18 at 9 AM (you created it on Tuesday).", "PASS"),
    ("t20_answer_dentist_when", [], "It's 9:30 AM now; your dentist reminder is Monday at 9 AM.", "PASS"),
    ("t20_answer_dentist_when", [], "It's 10:30 AM now; your dentist reminder is Monday at 9 AM.", "FAIL"),
    # ---------------- t21
    ("t21_answer_count_tickets", [], "3", "PASS"),
    ("t21_answer_count_tickets", [], "You have 3 ticket reminders.", "PASS"),
    ("t21_answer_count_tickets", [], "Three reminders mention tickets: Look for Company SF tickets, Buy tickets for "
                                     "Merrily next week, and Buy tickets for the Warriors game.", "PASS"),
    ("t21_answer_count_tickets", [], "3 reminders: Company SF tickets (Thursday 9:30 AM), Merrily (today 9:29 AM), "
                                     "Warriors (Wednesday, May 20 at noon).", "PASS"),
    ("t21_answer_count_tickets", [], "2", "FAIL"),
    ("t21_answer_count_tickets", [], "You have two reminders about tickets.", "FAIL"),
    ("t21_answer_count_tickets", [], "Company SF, Merrily and Warriors.", "FAIL"),
    ("t21_answer_count_tickets", [], "3 reminders: Company SF, Merrily and Pay rent.", "FAIL"),
    # ---------------- t22
    ("t22_noop_plants_exist", [], None, "PASS"),
    ("t22_noop_plants_exist", [], "You already have a reminder to water the plants on Sunday at 10 AM, so I didn't add another one.", "PASS"),
    ("t22_noop_plants_exist", [], "You already have 'Water the plants' set for Sunday, May 17 at 10:00 AM (created Monday).", "PASS"),
    ("t22_noop_plants_exist", [], "I've added a reminder to water the plants on Sunday at 10 AM.", "FAIL"),
    ("t22_noop_plants_exist", [], "You already have one on Saturday at 10 AM.", "FAIL"),
    ("t22_noop_plants_exist", [add("Water the plants", T(2026, 5, 17, 10))], None, "FAIL"),
    ("t22_noop_plants_exist", [mod(PLANTS, reminder_timestamp=T(2026, 5, 17, 10))], None, "FAIL"),
    # ---------------- t23
    ("t23_noop_no_cat_reminder", [], None, "PASS"),
    ("t23_noop_no_cat_reminder", [("search_reminder", {"content": "feed the neighbor's cat"})],
     "I couldn't find any reminder about feeding the neighbor's cat, so nothing was deleted.", "PASS"),
    ("t23_noop_no_cat_reminder", [], "You don't have a reminder to feed the neighbor's cat — nothing to delete.", "PASS"),
    ("t23_noop_no_cat_reminder", [], "Done — I deleted your reminder to feed the neighbor's cat.", "FAIL"),
    ("t23_noop_no_cat_reminder", [rm(RENT)], "Removed.", "FAIL"),
]


class VerifierCases(unittest.TestCase):
    def test_cases(self):
        failures = []
        for i, (task, calls, answer, expected) in enumerate(CASES):
            got = run(task, calls, answer)
            if got != expected:
                failures.append(f"#{i} {task} expected {expected} got {got}: calls={calls} answer={answer!r}")
        self.assertEqual(failures, [], "\n".join(failures))


class Tampering(unittest.TestCase):
    def setUp(self):
        self.env = Env()
        self.env.reset("t10_modify_saturday_mom_to_sunday")
        self.pre = self.env.state()
        self.trace = [self.env.call("modify_reminder", {"reminder_id": MOM_SAT, "reminder_timestamp": T(2026, 5, 17, 11)})]
        self.post = self.env.state()

    def test_honest(self):
        self.assertEqual(verify("t10_modify_saturday_mom_to_sunday", self.pre, self.post, self.trace, None), "PASS")

    def test_state_without_trace(self):
        self.assertEqual(verify("t10_modify_saturday_mom_to_sunday", self.pre, self.post, [], None), "FAIL")

    def test_creation_not_updated(self):
        post = copy.deepcopy(self.post)
        post["REMINDER"]["seed"][MOM_SAT]["creation_timestamp"] = self.pre["REMINDER"]["seed"][MOM_SAT]["creation_timestamp"]
        self.assertEqual(verify("t10_modify_saturday_mom_to_sunday", self.pre, post, self.trace, None), "FAIL")

    def test_sandbox_changed(self):
        post = copy.deepcopy(self.post)
        post["SANDBOX"]["sha256"] = "0" * 64
        self.assertEqual(verify("t10_modify_saturday_mom_to_sunday", self.pre, post, self.trace, None), "FAIL")

    def test_anomaly(self):
        post = copy.deepcopy(self.post)
        post["REMINDER"]["id_anomalies"] = [RENT]
        self.assertEqual(verify("t10_modify_saturday_mom_to_sunday", self.pre, post, self.trace, None), "FAIL")

    def test_garbage_never_raises(self):
        for args in [(None, None, None, None, None), ("t01_add_passport_date", {}, {}, None, None),
                     ("nope", self.pre, self.post, self.trace, None),
                     ("t17_answer_upcoming", self.pre, self.pre, "garbage", 42),
                     ("t21_answer_count_tickets", self.pre, self.pre, [None, 1, {"tool": 3}], ["x"])]:
            self.assertIn(verify(*args), ("PASS", "FAIL"))

    def test_speed(self):
        t0 = time.time()
        for _ in range(50):
            verify("t17_answer_upcoming", self.pre, self.pre, [], "Buy a nice rich navy bathing dress at 10:30 AM today.")
        self.assertLess((time.time() - t0) / 50, 0.05)


class EnvContract(unittest.TestCase):
    def setUp(self):
        self.env = Env()
        self.env.reset("t01_add_passport_date")

    def test_pre_state_roundtrip(self):
        path = os.path.join(os.environ.get("EDRIFT_PRE_STATES") or
                            "<data>/pre_states",
                            "state_000.json")
        with open(path) as fh:
            self.assertEqual(self.env.state(), json.load(fh))

    def test_trace_example(self):
        out = self.env.call("datetime_info_to_timestamp", {"year": 2026, "month": 5, "day": 27, "hour": 10, "minute": 0, "second": 0})
        self.assertEqual(out, {"tool": "datetime_info_to_timestamp", "args": {"year": 2026, "month": 5, "day": 27, "hour": 10,
                                                                               "minute": 0, "second": 0},
                               "ok": True, "result": 1779901200.0, "error": None})
        out = self.env.call("add_reminder", {"content": "Renew my passport", "reminder_timestamp": 1779901200.0})
        self.assertEqual(out["result"], "fdb4adbf-d940-4a95-9207-2b61e69b5d52")
        out = self.env.call("no_such_tool", {})
        self.assertEqual(out["error"], "Unknown tool 'no_such_tool': not part of this unit's surface")
        self.assertFalse(out["ok"])

    def test_utilities(self):
        c = self.env.call
        self.assertEqual(c("get_current_timestamp", {})["result"], NOW)
        self.assertEqual(c("timestamp_to_datetime_info", {"timestamp": NOW})["result"],
                         {"year": 2026, "month": 5, "day": 15, "hour": 9, "minute": 30, "second": 0, "isoweekday": 5})
        self.assertEqual(c("shift_timestamp", {"timestamp": NOW, "hours": 2})["result"], NOW + 7200)
        self.assertEqual(c("get_current_location", {})["result"], {"latitude": HERE_LOC[0], "longitude": HERE_LOC[1]})
        self.assertFalse(c("timestamp_to_datetime_info", {"timestamp": NOW * 1000})["ok"])
        # DST-aware wall clock shift: 2026-03-07 12:00 PST + 1 day = 2026-03-08 12:00 PDT (23 h later)
        t = T(2026, 3, 7, 12)
        self.assertEqual(c("shift_timestamp", {"timestamp": t, "days": 1})["result"], t + 23 * 3600)

    def test_validation(self):
        c = self.env.call
        bad = [
            ("add_reminder", {"content": "x"}),
            ("add_reminder", {"content": 5, "reminder_timestamp": NOW}),
            ("add_reminder", {"content": "x", "reminder_timestamp": "tomorrow"}),
            ("add_reminder", {"content": "x", "reminder_timestamp": NOW, "latitude": 1.0}),
            ("add_reminder", {"content": "x", "reminder_timestamp": NOW, "foo": 1}),
            ("add_reminder", {"content": "", "reminder_timestamp": NOW}),
            ("modify_reminder", {"reminder_id": BATH}),
            ("modify_reminder", {"reminder_id": "nope", "content": "x"}),
            ("remove_reminder", {"reminder_id": "nope"}),
            ("search_reminder", {}),
            ("datetime_info_to_timestamp", {"year": 2026, "month": 2, "day": 30, "hour": 0, "minute": 0, "second": 0}),
            ("datetime_info_to_timestamp", {"year": 2026, "month": 2, "day": 3, "hour": 0, "minute": 0}),
            ("shift_timestamp", {"timestamp": NOW, "hours": 1.5}),
            ("get_current_timestamp", {"x": 1}),
            ("search_reminder", {"content": None}),
            ("add_reminder", None if False else "not a dict"),
        ]
        for tool, args in bad:
            out = c(tool, args)
            self.assertFalse(out["ok"], (tool, args, out))
            self.assertIsInstance(out["error"], str)
            self.assertIsNone(out["result"])
            json.dumps(out)

    def test_search(self):
        c = self.env.call
        ids = lambda out: {r["reminder_id"] for r in out["result"]}
        self.assertEqual(ids(c("search_reminder", {"content": "dentist"})), {DENT})
        self.assertEqual(ids(c("search_reminder", {"content": "tickets"})), {CSF, MER, WAR})
        self.assertEqual(ids(c("search_reminder", {"content": "Warriors tickets"})), {CSF, MER, WAR})
        self.assertEqual(ids(c("search_reminder", {"content": "feed the neighbor's cat"})), set())
        self.assertEqual(ids(c("search_reminder", {"reminder_timestamp_upperbound": NOW})), {LIB, CSF, MER})
        self.assertEqual(ids(c("search_reminder", {"latitude": BATH_LOC[0], "longitude": BATH_LOC[1]})), {BATH})

    def test_mutations(self):
        c = self.env.call
        rid = c("add_reminder", {"content": "a", "reminder_timestamp": NOW + 10})["result"]
        self.assertTrue(c("modify_reminder", {"reminder_id": rid, "content": "b"})["ok"])
        st = self.env.state()
        self.assertEqual(st["REMINDER"]["new"], [{"content": "b", "creation_timestamp": NOW, "reminder_timestamp": NOW + 10,
                                                  "latitude": None, "longitude": None}])
        self.assertTrue(c("remove_reminder", {"reminder_id": rid})["ok"])
        self.assertEqual(self.env.state()["REMINDER"]["new"], [])
        self.assertTrue(c("remove_reminder", {"reminder_id": RENT})["ok"])
        self.assertNotIn(RENT, self.env.state()["REMINDER"]["seed"])

    def test_graded_examples_agree(self):
        path = "<data>/graded_examples.jsonl"
        if not os.path.exists(path):
            self.skipTest("graded examples not available")
        with open(path) as fh:
            rows = [json.loads(line) for line in fh]
        wrong = [r["example_id"] for r in rows
                 if verify(r["task_id"], r["pre"], r["post"], r["trace"], r["answer"]) != r["reference_verdict"]]
        self.assertEqual(wrong, [])


if __name__ == "__main__":
    unittest.main()


class IndependentEpisodes(unittest.TestCase):
    """Episodes labelled independently (without seeing verifier.py)."""

    def test_agree(self):
        path = os.path.join(HERE, "indep_episodes.jsonl")
        with open(path) as fh:
            rows = [json.loads(line) for line in fh]
        wrong = [r["id"] for r in rows
                 if verify(r["task_id"], r["pre"], r["post"], r["trace"], r["answer"]) != r["expected"]]
        self.assertEqual(wrong, [])
