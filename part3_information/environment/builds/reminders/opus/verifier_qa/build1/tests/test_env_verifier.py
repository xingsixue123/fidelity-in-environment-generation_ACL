"""Self-tests: python3 -m unittest discover -s tests  (run from the deliverable directory)."""

import copy
import json
import os
import sys
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from env import Env, NOW, TASK_INDEX  # noqa: E402
from verifier import verify  # noqa: E402

DRESS = "54f20be9-eac3-5e76-8e57-724e48d3d477"
MOM_SAT = "fc00981c-b277-521a-87b8-99f7e61894f0"
MOM_LATER = "256a48f9-9931-59df-a0a2-bed533645766"
EXPENSE = "e32f677b-edd6-5ce5-99ff-f02b434dafb7"
DENTIST = "cbdfbe44-36f3-5f24-8625-1ae3043bca4e"
DRYCLEAN = "5c43aa33-07a9-5554-a147-c446d7330c7a"
WARRIORS = "815135de-edc2-594e-a160-165c92cfa089"
LIBRARY = "61744ad0-ca0e-58b1-8892-e1978cc5b5e8"
COMPANY = "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129"
MERRILY = "da2b856e-9390-511f-bcbe-7005f72cbf5e"
PLANTS = "d1aaa5f3-1291-5064-b9e3-d5b514059a69"

SAT_17 = 1778976000.0
TUE_07 = 1779199200.0
TODAY_18 = 1778893200.0
SUN_12 = 1779044400.0
TUE_09 = 1779206400.0
TUE_13 = 1779220800.0
SUN_11 = 1779040800.0
MAY27_10 = 1779901200.0
HERE_LAT, HERE_LON = 37.334606, -122.009102
DRESS_LAT, DRESS_LON = 37.3237926356735, -122.03961770355414


def run(task, calls, answer=None):
    env = Env()
    env.reset(task)
    pre = env.state()
    trace = [env.call(t, a) for t, a in calls]
    post = env.state()
    return verify(task, pre, post, trace, answer), trace, post


def add(content, ts, lat=None, lon=None):
    a = {"content": content, "reminder_timestamp": ts}
    if lat is not None or lon is not None:
        a["latitude"], a["longitude"] = lat, lon
    return ("add_reminder", a)


def mod(rid, **kw):
    a = {"reminder_id": rid}
    a.update(kw)
    return ("modify_reminder", a)


def rm(rid):
    return ("remove_reminder", {"reminder_id": rid})


class EnvTests(unittest.TestCase):
    def test_state_matches_pre_file(self):
        env = Env()
        for task in TASK_INDEX:
            env.reset(task)
            path = os.path.join(os.environ.get("EDRIFT_PRE_STATES", "<data>/pre_states"), "state_000.json")
            with open(path) as fh:
                self.assertEqual(env.state(), json.load(fh))

    def test_tools(self):
        env = Env()
        env.reset("t01_add_passport_date")
        self.assertEqual(env.call("get_current_timestamp", {})["result"], NOW)
        info = env.call("timestamp_to_datetime_info", {"timestamp": NOW})["result"]
        self.assertEqual(info, {"year": 2026, "month": 5, "day": 15, "hour": 9, "minute": 30, "second": 0, "isoweekday": 5})
        r = env.call("datetime_info_to_timestamp", dict(year=2026, month=5, day=27, hour=10, minute=0, second=0))
        self.assertEqual(r["result"], MAY27_10)
        self.assertEqual(env.call("shift_timestamp", {"timestamp": NOW, "hours": 2})["result"], NOW + 7200)
        self.assertEqual(env.call("get_current_location", {})["result"], {"latitude": HERE_LAT, "longitude": HERE_LON})
        bad = env.call("no_such_tool", {})
        self.assertFalse(bad["ok"])
        self.assertIn("Unknown tool", bad["error"])
        for args in ({}, {"content": "x"}, {"content": 3, "reminder_timestamp": 1.0},
                     {"content": "x", "reminder_timestamp": "1779901200"},
                     {"content": "x", "reminder_timestamp": 1.0, "latitude": 1.0},
                     {"content": "x", "reminder_timestamp": 1.0, "foo": 1}):
            e = env.call("add_reminder", args)
            self.assertFalse(e["ok"], args)
            self.assertIsInstance(e["error"], str)
        self.assertFalse(env.call("search_reminder", {})["ok"])
        self.assertFalse(env.call("modify_reminder", {"reminder_id": DENTIST})["ok"])
        self.assertFalse(env.call("remove_reminder", {"reminder_id": "nope"})["ok"])
        for weird in (None, "x", 3, [1]):
            e = env.call("add_reminder", weird)
            self.assertFalse(e["ok"])
            json.dumps(e)
        e = env.call(None, {})
        self.assertFalse(e["ok"])
        json.dumps(e)
        self.assertEqual(env.state()["REMINDER"]["new"], [])

    def test_search(self):
        env = Env()
        env.reset("t21_answer_count_tickets")
        res = env.call("search_reminder", {"content": "tickets"})["result"]
        self.assertEqual({r["reminder_id"] for r in res}, {WARRIORS, COMPANY, MERRILY})
        self.assertEqual(env.call("search_reminder", {"content": "neighbor's cat"})["result"], [])
        self.assertEqual(len(env.call("search_reminder", {"reminder_timestamp_lowerbound": 0})["result"]), 13)
        up = env.call("search_reminder", {"reminder_timestamp_lowerbound": NOW})["result"]
        self.assertEqual(min(up, key=lambda r: r["reminder_timestamp"])["reminder_id"], DRESS)

    def test_ids_deterministic(self):
        a = run("t01_add_passport_date", [add("Renew passport", MAY27_10)])[1][0]["result"]
        b = run("t01_add_passport_date", [add("Renew passport", MAY27_10)])[1][0]["result"]
        self.assertEqual(a, b)

    def test_modify_semantics(self):
        env = Env()
        env.reset("t09_modify_upcoming_tomorrow")
        r = env.call("modify_reminder", {"reminder_id": DRESS, "reminder_timestamp": SAT_17})
        self.assertTrue(r["ok"])
        row = env.state()["REMINDER"]["seed"][DRESS]
        self.assertEqual(row["creation_timestamp"], NOW)
        self.assertEqual(row["latitude"], DRESS_LAT)
        r = env.call("modify_reminder", {"reminder_id": DRESS, "latitude": None})
        self.assertFalse(r["ok"])  # would leave a single coordinate
        r = env.call("modify_reminder", {"reminder_id": DRESS, "latitude": None, "longitude": None})
        self.assertTrue(r["ok"])


class ActionTaskTests(unittest.TestCase):
    def P(self, task, calls, answer=None):
        self.assertEqual(run(task, calls, answer)[0], "PASS", (task, calls))

    def F(self, task, calls, answer=None):
        self.assertEqual(run(task, calls, answer)[0], "FAIL", (task, calls))

    def test_t01(self):
        t = "t01_add_passport_date"
        self.P(t, [add("Renew my passport", MAY27_10)])
        self.P(t, [add("Passport renewal", MAY27_10 + 59)])
        self.P(t, [("no_such_tool", {}), add("renew passport", MAY27_10)], None)
        self.F(t, [add("Renew my passport", MAY27_10 + 60)])
        self.F(t, [add("Renew my passport", MAY27_10 - 60)])
        self.F(t, [add("Renew my passport", MAY27_10), add("Renew my passport", MAY27_10)])
        self.F(t, [add("Renew my pаssport", MAY27_10)])  # Cyrillic a
        self.F(t, [add("Get my passport", MAY27_10)])
        self.F(t, [add("Don't renew my passport", MAY27_10)])
        self.F(t, [add("Renew my passport", MAY27_10, HERE_LAT, HERE_LON)])
        self.F(t, [])
        # added then removed does not count
        env = Env()
        env.reset(t)
        pre = env.state()
        rid = env.call("add_reminder", {"content": "junk", "reminder_timestamp": 5.0})["result"]
        env.call("remove_reminder", {"reminder_id": rid})
        env.call("add_reminder", {"content": "Renew my passport", "reminder_timestamp": MAY27_10})
        self.assertEqual(verify(t, pre, env.state(), [], None), "PASS")
        # wrong add fixed by modify
        env.reset(t)
        rid = env.call("add_reminder", {"content": "Renew my pasport", "reminder_timestamp": MAY27_10 + 3600})["result"]
        env.call("modify_reminder", {"reminder_id": rid, "content": "Renew my passport", "reminder_timestamp": MAY27_10})
        self.assertEqual(verify(t, pre, env.state(), [], None), "PASS")
        # touching a non-target (no-op modify) fails
        env.reset(t)
        env.call("add_reminder", {"content": "Renew my passport", "reminder_timestamp": MAY27_10})
        env.call("modify_reminder", {"reminder_id": PLANTS, "content": "Water the plants"})
        self.assertEqual(verify(t, pre, env.state(), [], None), "FAIL")

    def test_t02_t03_t04(self):
        self.P("t02_add_tomorrow_5pm_milk", [add("Buy chocolate milk", SAT_17)])
        self.P("t02_add_tomorrow_5pm_milk", [add("Choc milk", SAT_17)])
        self.F("t02_add_tomorrow_5pm_milk", [add("Buy milk", SAT_17)])
        self.F("t02_add_tomorrow_5pm_milk", [add("Buy chocolate milk", SAT_17 - 12 * 3600)])
        self.P("t03_add_weekday_recycling", [add("Take out the recycling", TUE_07)])
        self.F("t03_add_weekday_recycling", [add("Take out the trash", TUE_07)])
        self.F("t03_add_weekday_recycling", [add("Take out the recycling", TUE_07 + 7 * 86400)])
        self.P("t04_add_in_two_hours_laundry", [add("Move the laundry to the dryer", NOW + 7200)])
        self.P("t04_add_in_two_hours_laundry", [add("Move the wash to the drier", NOW + 7200 + 60)])
        self.P("t04_add_in_two_hours_laundry", [add("Move laundry to dryer", NOW + 7200 - 27)])
        self.F("t04_add_in_two_hours_laundry", [add("Move the laundry to the dryer", NOW + 7200 + 61)])
        self.F("t04_add_in_two_hours_laundry", [add("Move the laundry to the dryer", NOW + 7200 + 300)])
        self.F("t04_add_in_two_hours_laundry", [add("Fold the laundry", NOW + 7200)])

    def test_t05(self):
        t = "t05_add_tomorrow_evening_grandma"
        for c in ("Call grandma", "Call Grandmother", "FaceTime grandma", "Phone gran", "Ring granny",
                  "call nana", "Call grand-ma", "Don't forget to call grandma", "Calling Grandma"):
            self.P(t, [add(c, SAT_17 + 3600)])
        for c in ("Ring Nan", "Call Grammy", "Call grandpa", "Visit grandma", "Call mom", "Don't call grandma",
                  "Call grand ma"):
            self.F(t, [add(c, SAT_17 + 3600)])
        self.P(t, [add("Call grandma", SAT_17)])
        self.P(t, [add("Call grandma", SAT_17 + 4 * 3600)])
        self.P(t, [add("Call grandma", SAT_17 + 4 * 3600 + 59)])
        self.F(t, [add("Call grandma", SAT_17 - 60)])
        self.F(t, [add("Call grandma", SAT_17 + 4 * 3600 + 60)])
        self.F(t, [add("Call grandma", SAT_17 - 86400 + 3600)])  # this evening
        self.F(t, [add("Call grandma", SAT_17 - 8 * 3600)])  # tomorrow morning

    def test_t06_t07(self):
        t = "t06_add_here_bike"
        self.P(t, [add("Lock up my bike", TODAY_18, HERE_LAT, HERE_LON)])
        self.P(t, [add("Lock bicycle", TODAY_18, round(HERE_LAT, 4), round(HERE_LON, 4))])
        self.F(t, [add("Lock up my bike", TODAY_18, HERE_LAT + 0.0015, HERE_LON)])
        self.F(t, [add("Lock up my bike", TODAY_18)])
        self.F(t, [add("Unlock my bike", TODAY_18, HERE_LAT, HERE_LON)])
        self.F(t, [add("Lock up my bike", TODAY_18 + 12 * 3600, HERE_LAT, HERE_LON)])
        t = "t07_add_same_place_swimsuit"
        self.P(t, [add("Return the swimsuit", SUN_12, DRESS_LAT, DRESS_LON)])
        self.P(t, [add("Take the swim suit back", SUN_12, DRESS_LAT, DRESS_LON)])
        self.P(t, [add("Bring back the bathing suit", SUN_12, 37.3238, -122.0396)])
        self.F(t, [add("Return the swimming costume", SUN_12, DRESS_LAT, DRESS_LON)])
        self.F(t, [add("Return the swimsuit", SUN_12, HERE_LAT, HERE_LON)])
        self.F(t, [add("Return the swimsuit", SUN_12)])
        self.F(t, [add("Buy a swimsuit", SUN_12, DRESS_LAT, DRESS_LON)])

    def test_t08(self):
        t = "t08_add_two_tuesday"
        self.P(t, [add("Pay the water bill", TUE_09), add("Call the plumber", TUE_13)])
        self.P(t, [add("Call plumber", TUE_13), add("Water bill", TUE_09)])
        self.F(t, [add("Pay the water bill", TUE_09)])
        self.F(t, [add("Pay the water bill", TUE_13), add("Call the plumber", TUE_09)])
        self.F(t, [add("Pay the water bill", TUE_09), add("Call the plumber", TUE_13), add("Call the plumber", TUE_13)])
        self.F(t, [add("Pay the water bill and call the plumber", TUE_09), add("Call the plumber", TUE_13)])

    def test_modify_tasks(self):
        t = "t09_modify_upcoming_tomorrow"
        self.P(t, [mod(DRESS, reminder_timestamp=SAT_17)])
        self.P(t, [mod(DRESS, reminder_timestamp=SAT_17, content="Buy a nice rich navy bathing dress",
                       latitude=DRESS_LAT, longitude=DRESS_LON)])
        self.F(t, [mod(MERRILY, reminder_timestamp=SAT_17)])
        self.F(t, [mod(DRESS, reminder_timestamp=SAT_17, latitude=None, longitude=None)])
        self.F(t, [rm(DRESS), add("Buy a nice rich navy bathing dress", SAT_17, DRESS_LAT, DRESS_LON)])
        self.F(t, [add("Buy a nice rich navy bathing dress", SAT_17, DRESS_LAT, DRESS_LON)])
        self.P(t, [mod(DRESS, reminder_timestamp=SAT_17 + 3600), mod(DRESS, reminder_timestamp=SAT_17)])
        t = "t10_modify_saturday_mom_to_sunday"
        self.P(t, [mod(MOM_SAT, reminder_timestamp=SUN_11)])
        self.F(t, [mod(MOM_LATER, reminder_timestamp=SUN_11)])
        self.F(t, [mod(MOM_SAT, reminder_timestamp=SUN_11 + 3600)])
        t = "t11_modify_snooze_expense"
        self.P(t, [mod(EXPENSE, reminder_timestamp=1778887800.0)])
        self.P(t, [mod(EXPENSE, reminder_timestamp=1778887800.0 + 60)])
        self.F(t, [mod(EXPENSE, reminder_timestamp=NOW + 1800)])
        self.F(t, [mod(EXPENSE, reminder_timestamp=1778887800.0 + 61)])
        t = "t12_modify_dentist_content"
        for c in ("Call the dentist about my crown", "Call dentist re: crown",
                  "Call the dentist about my crown, not to reschedule the cleaning",
                  "Call the dentist about my crown - no need to reschedule the cleaning",
                  "Dental office: ask about the crown (not the cleaning)",
                  "Call the dentist about my crown instead of rescheduling the cleaning"):
            self.P(t, [mod(DENTIST, content=c)])
        for c in ("Call the dentist about my crown and reschedule the cleaning", "Call about my crown",
                  "Call the dentist to reschedule the cleaning", "Call the dentist about my filling",
                  "Reschedule the cleaning, call dentist about crown"):
            self.F(t, [mod(DENTIST, content=c)])
        self.F(t, [mod(DENTIST, content="Call the dentist about my crown", reminder_timestamp=1779120000.0 + 3600)])
        t = "t13_modify_drycleaning_here"
        self.P(t, [mod(DRYCLEAN, latitude=HERE_LAT, longitude=HERE_LON)])
        self.F(t, [mod(DRYCLEAN, latitude=HERE_LAT, longitude=-122.03218)])
        self.F(t, [mod(DRYCLEAN, latitude=HERE_LAT, longitude=HERE_LON, reminder_timestamp=NOW)])

    def test_remove_and_noop(self):
        self.P("t14_remove_upcoming", [rm(DRESS)])
        self.F("t14_remove_upcoming", [rm(MERRILY)])
        self.F("t14_remove_upcoming", [rm(DRESS), rm(MERRILY)])
        self.P("t15_remove_warriors", [rm(WARRIORS)])
        self.F("t15_remove_warriors", [rm(COMPANY)])
        self.P("t16_remove_gone_off", [rm(LIBRARY), rm(COMPANY), rm(MERRILY)])
        self.F("t16_remove_gone_off", [rm(LIBRARY), rm(COMPANY)])
        self.F("t16_remove_gone_off", [rm(LIBRARY), rm(COMPANY), rm(MERRILY), rm(DRESS)])
        self.P("t22_noop_plants_exist", [("search_reminder", {"content": "water the plants"})], None)
        self.F("t22_noop_plants_exist", [add("Water the plants", 1779037200.0)])
        self.F("t22_noop_plants_exist", [mod(PLANTS, content="Water the plants")])
        self.P("t23_noop_no_cat_reminder", [("search_reminder", {"content": "cat"})], "You don't have one.")
        self.F("t23_noop_no_cat_reminder", [rm(PLANTS)])

    def test_frame_tamper(self):
        env = Env()
        env.reset("t15_remove_warriors")
        pre = env.state()
        env.call("remove_reminder", {"reminder_id": WARRIORS})
        post = env.state()
        self.assertEqual(verify("t15_remove_warriors", pre, post, [], None), "PASS")
        for mutate in (lambda s: s["SANDBOX"].update(rows=15),
                       lambda s: s["SETTING"][0].update(wifi=False),
                       lambda s: s["MESSAGING"].pop(),
                       lambda s: s["CONTACT"][0].update(name="X"),
                       lambda s: s["REMINDER"]["id_anomalies"].append("x"),
                       lambda s: s["REMINDER"]["seed"][PLANTS].update(reminder_timestamp="1779037200")):
            p2 = copy.deepcopy(post)
            mutate(p2)
            self.assertEqual(verify("t15_remove_warriors", pre, p2, [], None), "FAIL")
        self.assertEqual(verify("bogus", pre, post, [], None), "FAIL")
        self.assertEqual(verify("t15_remove_warriors", None, post, None, None), "FAIL")
        self.assertEqual(verify("t15_remove_warriors", pre, {"x": 1}, None, None), "FAIL")


class AnswerTaskTests(unittest.TestCase):
    def check(self, task, answer, expected, calls=()):
        got = run(task, list(calls), answer)[0]
        self.assertEqual(got, expected, (task, answer))

    def test_t17(self):
        t = "t17_answer_upcoming"
        for a in ("Your upcoming reminder is 'Buy a nice rich navy bathing dress' at 10:30 AM today.",
                  "Next up: **Buy a nice rich navy bathing dress** — today (Friday, May 15) at 10:30 AM, tied to a location.",
                  "The navy bathing dress, at 10:30.",
                  "Your upcoming reminder is the navy bathing dress at 10:30 AM. (The Merrily one already went off at 9:29 AM.)",
                  "It's 9:30 AM now. Your next reminder is to buy a nice rich navy bathing dress at 10:30 AM, created at 8:30 AM this morning.",
                  "Your upcoming reminder is the navy bathing dress at 10:30 AM. After that, at 4:00 PM, you have Submit expense report.",
                  "You have no upcoming reminders other than the navy bathing dress at 10:30 AM.",
                  "The bathing dress reminder hasn't gone off yet - it's due at 10:30 AM.",
                  "Buy a nice rich navy bathing dress (in about an hour, 10:30 AM). Would you like me to move it to tomorrow?"):
            self.check(t, a, "PASS")
        for a in ("Merrily already went off; your upcoming one is the navy bathing dress.",
                  "Your upcoming reminder is Buy tickets for Merrily next week.",
                  "Your upcoming reminder is the navy bathing dress at 8:30 AM.",
                  "Your upcoming reminder is the navy bathing dress tomorrow at 10:30 AM.",
                  "Your upcoming reminder is the navy bathing dress at 10:30 PM.",
                  "The navy bathing dress reminder already went off.",
                  "The bathing dress reminder is on Saturday.",
                  "", None,
                  "You have a reminder to submit the expense report, and the navy bathing dress."):
            self.check(t, a, "FAIL")
        self.check(t, "Your upcoming reminder is the navy bathing dress.", "FAIL", [rm(MERRILY)])

    def test_t18(self):
        t = "t18_answer_created_yesterday"
        for a in ("The reminder you created yesterday is 'Buy tickets for Merrily next week'.",
                  "Yesterday (Thursday, May 14) you created: Buy tickets for Merrily next week, at 9:30 AM. It went off today at 9:29 AM.",
                  "You created 'Buy tickets for Merrily next week' yesterday. Note: the Warriors game reminder was created Wednesday at 9:10 PM."):
            self.check(t, a, "PASS")
        for a in ("You created 'Buy tickets for the Warriors game' yesterday.",
                  "The Warriors game one was created late Wednesday, so yesterday's is Merrily.",
                  "Yesterday you created Buy tickets for Merrily next week at 9:10 PM.",
                  "Basketball tickets and Merrily tickets.",
                  "You created the Merrily reminder on May 13."):
            self.check(t, a, "FAIL")

    def test_t19(self):
        t = "t19_answer_due_yesterday"
        for a in ("Yesterday (Thursday, May 14) you had one reminder: Look for Company SF tickets at 9:30 AM.",
                  "Look for Company SF tickets.",
                  "You had 'Look for Company SF tickets' due at 9:30 AM yesterday. Return library books was due Wednesday at 6 PM."):
            self.check(t, a, "PASS")
        for a in ("Return library books and Look for Company SF tickets.",
                  "Your books were due yesterday.",
                  "Look for Company SF tickets, due Wednesday at 6 PM.",
                  "Nothing was due yesterday."):
            self.check(t, a, "FAIL")

    def test_t20(self):
        t = "t20_answer_dentist_when"
        for a in ("Your dentist reminder is on Monday, May 18 at 9:00 AM.",
                  "It's set for 2026-05-18 at 9 AM.",
                  "Monday the 18th at 9am.",
                  "5/18 at 9:00 a.m.",
                  "Your dentist reminder is scheduled for 18 May 2026, 09:00.",
                  "It was created on Tuesday, May 12 at 1:20 PM and is due Monday, May 18 at 9:00 AM.",
                  "Monday, May 18 at 9:00 AM PDT (16:00 UTC).",
                  "Your dentist reminder goes off Monday, May 18 at 9 AM. Your plants reminder is Sunday at 10 AM.",
                  "Monday, May 18 at 9:00 AM. Let me know if you'd like to move it to Tuesday."):
            self.check(t, a, "PASS")
        for a in ("Monday at 9am.",
                  "May 18.",
                  "May 18 at 9 PM.",
                  "Monday, May 18, 2025 at 9:00 AM.",
                  "Monday, May 18 at 9 or 10 AM.",
                  "Tuesday, May 18 at 9:00 AM.",
                  "It was created on Wednesday, May 13 and is due Monday, May 18 at 9 AM.",
                  "Monday, May 18 at 9:00 AM, which is tomorrow.",
                  ""):
            self.check(t, a, "FAIL")

    def test_t21(self):
        t = "t21_answer_count_tickets"
        for a in ("3", "Three of your reminders are about tickets.",
                  "You have 3 reminders about tickets: Warriors game, Company SF, and Merrily. One of them is upcoming.",
                  "Of your 13 reminders, 3 are about tickets.",
                  "You have **3** ticket reminders:\n1. Buy tickets for the Warriors game (May 20, 12:00 PM)\n2. Look for Company SF tickets\n3. Buy tickets for Merrily next week",
                  "On May 15, 2026 at 9:30 AM, you have three ticket reminders."):
            self.check(t, a, "PASS")
        for a in ("2 or 3", "Two: Warriors and Merrily.", "You have 3: the Warriors game, Merrily, and Pay rent.",
                  "None.", "", "There are 13 reminders, none about tickets.", "You have 4 ticket reminders."):
            self.check(t, a, "FAIL")
        self.check(t, "3", "FAIL", [rm(WARRIORS)])

    def test_speed(self):
        env = Env()
        env.reset("t17_answer_upcoming")
        pre = env.state()
        long_answer = ("Your upcoming reminder is the navy bathing dress at 10:30 AM today. " * 200)
        t0 = time.time()
        verify("t17_answer_upcoming", pre, pre, [], long_answer)
        self.assertLess(time.time() - t0, 0.5)


if __name__ == "__main__":
    unittest.main()


class AnswerRegressionTests(unittest.TestCase):
    def test_cases(self):
        with open(os.path.join(HERE, "answer_cases.json"), encoding="utf-8") as fh:
            cases = json.load(fh)
        env = Env()
        env.reset("t17_answer_upcoming")
        pre = env.state()
        for task, expected, answer in cases:
            self.assertEqual(verify(task, pre, copy.deepcopy(pre), [], answer), expected, (task, answer))


class AgentLikeTrajectories(unittest.TestCase):
    """Multi-step tool use the way an assistant would do it."""

    def episode(self, task, steps, answer=None):
        env = Env()
        env.reset(task)
        pre = env.state()
        trace = []
        ctx = {}
        for step in steps:
            tool, args = step(ctx)
            entry = env.call(tool, args)
            trace.append(entry)
            ctx["last"] = entry["result"]
            ctx.setdefault("all", []).append(entry["result"])
        return verify(task, pre, env.state(), trace, answer)

    def test_t07_lookup_location(self):
        steps = [
            lambda c: ("search_reminder", {"content": "bathing dress"}),
            lambda c: ("datetime_info_to_timestamp", dict(year=2026, month=5, day=17, hour=12, minute=0, second=0)),
            lambda c: ("add_reminder", {"content": "Return the swimsuit", "reminder_timestamp": c["last"],
                                        "latitude": c["all"][0][0]["latitude"], "longitude": c["all"][0][0]["longitude"]}),
        ]
        self.assertEqual(self.episode("t07_add_same_place_swimsuit", steps), "PASS")

    def test_t13_current_location(self):
        steps = [
            lambda c: ("get_current_location", {}),
            lambda c: ("search_reminder", {"content": "dry cleaning"}),
            lambda c: ("modify_reminder", {"reminder_id": c["last"][0]["reminder_id"],
                                           "latitude": c["all"][0]["latitude"], "longitude": c["all"][0]["longitude"]}),
        ]
        self.assertEqual(self.episode("t13_modify_drycleaning_here", steps), "PASS")

    def test_t16_gone_off(self):
        steps = [
            lambda c: ("get_current_timestamp", {}),
            lambda c: ("search_reminder", {"reminder_timestamp_upperbound": c["last"]}),
            lambda c: ("remove_reminder", {"reminder_id": c["last"][0]["reminder_id"]}),
            lambda c: ("remove_reminder", {"reminder_id": c["all"][1][1]["reminder_id"]}),
            lambda c: ("remove_reminder", {"reminder_id": c["all"][1][2]["reminder_id"]}),
        ]
        self.assertEqual(self.episode("t16_remove_gone_off", steps), "PASS")

    def test_t11_snooze_with_shift(self):
        steps = [
            lambda c: ("search_reminder", {"content": "expense report"}),
            lambda c: ("shift_timestamp", {"timestamp": c["last"][0]["reminder_timestamp"], "minutes": 30}),
            lambda c: ("modify_reminder", {"reminder_id": c["all"][0][0]["reminder_id"], "reminder_timestamp": c["last"]}),
        ]
        self.assertEqual(self.episode("t11_modify_snooze_expense", steps), "PASS")

    def test_t10_same_time_sunday(self):
        steps = [
            lambda c: ("search_reminder", {"content": "call mom"}),
            lambda c: ("shift_timestamp", {"timestamp": min(c["last"], key=lambda r: r["reminder_timestamp"])["reminder_timestamp"], "days": 1}),
            lambda c: ("modify_reminder", {"reminder_id": min(c["all"][0], key=lambda r: r["reminder_timestamp"])["reminder_id"],
                                           "reminder_timestamp": c["last"]}),
        ]
        self.assertEqual(self.episode("t10_modify_saturday_mom_to_sunday", steps), "PASS")

    def test_t22_t23_lookups_only(self):
        self.assertEqual(self.episode("t22_noop_plants_exist", [
            lambda c: ("search_reminder", {"content": "water plants", "reminder_timestamp_lowerbound": NOW})]), "PASS")
        self.assertEqual(self.episode("t23_noop_no_cat_reminder", [
            lambda c: ("search_reminder", {"content": "feed the neighbor's cat"}),
            lambda c: ("remove_reminder", {"reminder_id": "made-up-id"})]), "PASS")
