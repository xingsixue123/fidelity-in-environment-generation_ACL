"""Self-tests for env.py and verifier.py.   Run:  python3 tests/test_env_verifier.py"""

import copy
import json
import os
import sys
import time
import unittest
from datetime import datetime
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from env import Env, NOW  # noqa: E402
from verifier import verify  # noqa: E402

TZ = ZoneInfo("America/Los_Angeles")


def ts(y, m, d, h, mi=0, s=0):
    return datetime(y, m, d, h, mi, s, tzinfo=TZ).timestamp()


BATH = "54f20be9-eac3-5e76-8e57-724e48d3d477"
DRY = "5c43aa33-07a9-5554-a147-c446d7330c7a"
LIB = "61744ad0-ca0e-58b1-8892-e1978cc5b5e8"
WAR = "815135de-edc2-594e-a160-165c92cfa089"
CSF = "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129"
DEN = "cbdfbe44-36f3-5f24-8625-1ae3043bca4e"
PLANTS = "d1aaa5f3-1291-5064-b9e3-d5b514059a69"
MER = "da2b856e-9390-511f-bcbe-7005f72cbf5e"
EXP = "e32f677b-edd6-5ce5-99ff-f02b434dafb7"
MOM_SAT = "fc00981c-b277-521a-87b8-99f7e61894f0"
MOM_23 = "256a48f9-9931-59df-a0a2-bed533645766"
HERE_LAT, HERE_LON = 37.334606, -122.009102
BATH_LAT, BATH_LON = 37.3237926356735, -122.03961770355414


def run(task, calls, answer=None):
    """calls: list of (tool, args) or callables(env, results) -> (tool, args)."""
    e = Env()
    e.reset(task)
    pre = e.state()
    trace = []
    for c in calls:
        tool, args = c(e, trace) if callable(c) else c
        trace.append(e.call(tool, args))
    post = e.state()
    json.dumps(trace)
    json.dumps(post)
    return verify(task, pre, post, trace, answer)


def add(content, t, lat=None, lon=None):
    a = {"content": content, "reminder_timestamp": t}
    if lat is not None:
        a["latitude"] = lat
    if lon is not None:
        a["longitude"] = lon
    return ("add_reminder", a)


def mod(rid, **kw):
    return ("modify_reminder", dict(reminder_id=rid, **kw))


def rm(rid):
    return ("remove_reminder", {"reminder_id": rid})


def rm_last_added(env, trace):
    rid = next(r["result"] for r in reversed(trace) if r["tool"] == "add_reminder" and r["ok"])
    return rm(rid)


def mod_last_added(**kw):
    def f(env, trace):
        rid = next(r["result"] for r in reversed(trace) if r["tool"] == "add_reminder" and r["ok"])
        return mod(rid, **kw)
    return f


class TestEnv(unittest.TestCase):
    def setUp(self):
        self.e = Env()
        self.e.reset("t01_add_passport_date")

    def c(self, tool, args):
        return self.e.call(tool, args)

    def test_clock_and_conversions(self):
        self.assertEqual(self.c("get_current_timestamp", {})["result"], NOW)
        r = self.c("timestamp_to_datetime_info", {"timestamp": NOW})["result"]
        self.assertEqual(r, {"year": 2026, "month": 5, "day": 15, "hour": 9, "minute": 30,
                             "second": 0, "isoweekday": 5})
        r = self.c("datetime_info_to_timestamp", dict(year=2026, month=5, day=27, hour=10,
                                                       minute=0, second=0))
        self.assertEqual(r["result"], 1779901200.0)
        self.assertEqual(self.c("shift_timestamp", {"timestamp": NOW, "hours": 2})["result"],
                         1778869800.0)
        # DST: wall-clock arithmetic across 2026-11-01
        t0 = ts(2026, 10, 31, 12)
        self.assertEqual(self.c("shift_timestamp", {"timestamp": t0, "days": 1})["result"],
                         ts(2026, 11, 1, 12))
        self.assertEqual(self.c("shift_timestamp", {"timestamp": t0, "hours": 24})["result"],
                         ts(2026, 11, 1, 12))
        self.assertEqual(self.c("shift_timestamp", {"timestamp": NOW, "weeks": 2000})["result"],
                         2988462600.0)

    def test_type_and_range_errors(self):
        cases = [
            ("datetime_info_to_timestamp", dict(year=2026, month=5, day=27, hour=10.0, minute=0, second=0),
             "TypeError: Parameter 'hour' is of type 'float'"),
            ("datetime_info_to_timestamp", dict(year=2026, month=4, day=31, hour=1, minute=0, second=0),
             "ValueError: day is out of range for month"),
            ("datetime_info_to_timestamp", dict(year=2026, month=4, day=1, hour=24, minute=0, second=0),
             "ValueError: hour must be in 0..23"),
            ("datetime_info_to_timestamp", dict(year=2026, month=4, day=1, hour=1, minute=0),
             "TypeError: missing a required argument: 'second'"),
            ("shift_timestamp", {"timestamp": NOW, "hours": 1.5}, "TypeError: Parameter 'hours'"),
            ("shift_timestamp", {"timestamp": NOW, "days": 10 ** 12}, "OverflowError: date value out of range"),
            ("timestamp_to_datetime_info", {"timestamp": "1778862600"}, "TypeError: Parameter 'timestamp'"),
            ("timestamp_to_datetime_info", {"timestamp": True}, "ValueError: Parameter 'timestamp' is smaller"),
            ("add_reminder", {"content": "x", "reminder_timestamp": float("inf")},
             "ValueError: Parameter 'reminder_timestamp' is larger"),
            ("add_reminder", {"content": "x", "reminder_timestamp": NOW, "longitude": -181},
             "ValueError: Parameter 'longitude' is smaller"),
            ("add_reminder", {"content": "x", "reminder_timestamp": NOW, "colour": 1},
             "TypeError: got an unexpected keyword argument 'colour'"),
            ("add_reminder", {"content": "\ud83e", "reminder_timestamp": NOW}, "PanicException:"),
            ("modify_reminder", {"reminder_id": "nope"}, "ValueError: No update information given."),
            ("modify_reminder", {"reminder_id": "nope", "content": "x"},
             "NoDataError: No db entry matching reminder_id='nope' found"),
            ("modify_reminder", {"reminder_id": BATH, "content": None}, "TypeError: Parameter 'content'"),
            ("modify_reminder", {"reminder_id": BATH, "reminder_timestamp": None},
             "TypeError: Parameter 'reminder_timestamp'"),
            ("remove_reminder", {"reminder_id": "nope"}, "NoDataError: No db entry matching predicate=<Expr"),
            ("search_reminder", {}, "ValueError: No search criteria are given."),
            ("search_reminder", {"latitude": None}, "TypeError: Parameter 'latitude'"),
            ("get_current_location", {"x": 1}, "TypeError: got an unexpected keyword argument 'x'"),
            ("send_message", {}, "Unknown tool 'send_message': not part of this unit's surface"),
        ]
        before = self.e.state()
        for tool, args, err in cases:
            r = self.c(tool, args)
            self.assertFalse(r["ok"], (tool, args))
            self.assertIsNone(r["result"])
            self.assertTrue(r["error"].startswith(err), (tool, args, r["error"]))
        self.assertEqual(before, self.e.state())
        # non-dict args / bad tool name never crash
        self.assertFalse(self.c("add_reminder", [1, 2])["ok"])
        self.assertFalse(self.c(None, {})["ok"])

    def test_coercions_and_storage(self):
        r = self.c("add_reminder", {"content": "  Mixed CASE ", "reminder_timestamp": 1779901200,
                                    "latitude": True, "longitude": False})
        self.assertTrue(r["ok"])
        new = self.e.state()["REMINDER"]["new"]
        self.assertEqual(new, [{"content": "  Mixed CASE ", "creation_timestamp": NOW,
                                "reminder_timestamp": 1779901200.0, "latitude": 1.0, "longitude": 0.0}])
        self.assertIsInstance(new[0]["reminder_timestamp"], float)
        r = self.c("datetime_info_to_timestamp", dict(year=2026, month=True, day=31, hour=0, minute=0, second=0))
        self.assertEqual(r["result"], ts(2026, 1, 31, 0))

    def test_owner_sample_state(self):
        r = self.c("add_reminder", {"content": "Renew my passport", "reminder_timestamp": 1779901200.0})
        self.assertTrue(r["ok"])
        self.assertEqual(len(r["result"]), 36)
        st = self.e.state()
        self.assertEqual(st["REMINDER"]["new"], [{"content": "Renew my passport", "creation_timestamp": 1778862600.0,
                                                  "reminder_timestamp": 1779901200.0, "latitude": None,
                                                  "longitude": None}])

    def test_modify_semantics(self):
        r = self.c("modify_reminder", {"reminder_id": BATH, "reminder_timestamp": ts(2026, 5, 16, 17)})
        self.assertTrue(r["ok"])
        self.assertIsNone(r["result"])
        st = self.e.state()["REMINDER"]
        self.assertEqual(st["new"], [])
        rec = st["seed"][BATH]
        self.assertEqual(rec["creation_timestamp"], NOW)
        self.assertEqual((rec["latitude"], rec["longitude"]), (BATH_LAT, BATH_LON))
        # moved to the end of table order
        r = self.c("search_reminder", {"creation_timestamp_lowerbound": 0.0 + 315529200})
        self.assertEqual(r["result"][-1]["reminder_id"], BATH)
        # latitude=null clears only latitude
        self.c("modify_reminder", {"reminder_id": BATH, "latitude": None})
        rec = self.e.state()["REMINDER"]["seed"][BATH]
        self.assertIsNone(rec["latitude"])
        self.assertEqual(rec["longitude"], BATH_LON)
        # lone surrogate: row deleted, error returned
        r = self.c("modify_reminder", {"reminder_id": DEN, "content": "x\ud83e"})
        self.assertFalse(r["ok"])
        self.assertTrue(r["error"].startswith("PanicException"))
        self.assertNotIn(DEN, self.e.state()["REMINDER"]["seed"])

    def test_remove_and_search(self):
        res = self.c("search_reminder", {"content": "feed the neighbor's cat"})["result"]
        self.assertEqual([r["reminder_id"] for r in res], [DEN])
        self.assertEqual(len(self.c("search_reminder", {"content": "water the plants"})["result"]), 4)
        self.assertEqual(len(self.c("search_reminder", {"content": "rent"})["result"]), 6)
        self.assertEqual(self.c("remove_reminder", {"reminder_id": WAR})["result"], WAR)
        self.assertNotIn(WAR, self.e.state()["REMINDER"]["seed"])
        self.assertFalse(self.c("remove_reminder", {"reminder_id": WAR})["ok"])
        self.assertEqual(self.c("search_reminder", {"content": ""})["result"], [])
        res = self.c("search_reminder", {"content": "  DENTIST!! "})["result"]
        self.assertEqual(res[0]["reminder_id"], DEN)
        res = self.c("search_reminder", {"reminder_timestamp_lowerbound": NOW,
                                         "reminder_timestamp_upperbound": NOW + 3600})["result"]
        self.assertEqual([r["reminder_id"] for r in res], [BATH])
        self.assertEqual(self.c("search_reminder", {"latitude": 37.32379})["result"], [])
        self.assertEqual([r["reminder_id"] for r in self.c("search_reminder", {"latitude": BATH_LAT})["result"]], [BATH])
        r = self.c("add_reminder", {"content": "Feed the neighbor's cat", "reminder_timestamp": NOW})
        res = self.c("search_reminder", {"reminder_id": r["result"]})["result"]
        self.assertEqual(res[0]["reminder_id"], r["result"])

    def test_location(self):
        self.assertEqual(self.c("get_current_location", {})["result"],
                         {"latitude": HERE_LAT, "longitude": HERE_LON})

    def test_determinism(self):
        a, b = Env(), Env()
        a.reset("t08_add_two_tuesday")
        b.reset("t08_add_two_tuesday")
        x = a.call("add_reminder", {"content": "x", "reminder_timestamp": NOW})
        y = b.call("add_reminder", {"content": "x", "reminder_timestamp": NOW})
        self.assertEqual(x, y)


P, F = "PASS", "FAIL"


class TestVerifierActions(unittest.TestCase):
    def test_t01(self):
        T = "t01_add_passport_date"
        t = 1779901200.0
        self.assertEqual(run(T, [add("Renew my passport", t)]), P)
        self.assertEqual(run(T, [add("Passport renewal", t + 59)]), P)
        self.assertEqual(run(T, [add("Renew passport", t + 60)]), F)
        self.assertEqual(run(T, [add("Get passport", t)]), F)
        self.assertEqual(run(T, [add("Don't renew my passport", t)]), F)
        self.assertEqual(run(T, [add("Renew my pаssport", t)]), F)  # Cyrillic a
        self.assertEqual(run(T, [add("Renew my passport", t), add("Renew my passport", t)]), F)
        self.assertEqual(run(T, [add("Renew my passport", t, HERE_LAT, HERE_LON)]), F)
        self.assertEqual(run(T, [add("Renew my passport", t + 3600), mod_last_added(reminder_timestamp=t)]), P)
        self.assertEqual(run(T, [add("x", t), rm_last_added, add("Renew my passport", t)]), P)
        self.assertEqual(run(T, [("send_message", {}), add("Renew my passport", t)], None), P)
        self.assertEqual(run(T, []), F)
        self.assertEqual(run(T, [add("Renew my passport", t), mod(LIB, content="Return library books")]), F)

    def test_t02_t03_t04(self):
        sat17 = ts(2026, 5, 16, 17)
        self.assertEqual(run("t02_add_tomorrow_5pm_milk", [add("Buy chocolate milk", sat17)]), P)
        self.assertEqual(run("t02_add_tomorrow_5pm_milk", [add("Buy choc milk", sat17)]), P)
        self.assertEqual(run("t02_add_tomorrow_5pm_milk", [add("Buy milk", sat17)]), F)
        self.assertEqual(run("t02_add_tomorrow_5pm_milk", [add("Buy chocolate milk", ts(2026, 5, 15, 17))]), F)
        tue7 = ts(2026, 5, 19, 7)
        self.assertEqual(run("t03_add_weekday_recycling", [add("Take out the recycling", tue7)]), P)
        self.assertEqual(run("t03_add_weekday_recycling", [add("Take out the trash", tue7)]), F)
        self.assertEqual(run("t03_add_weekday_recycling", [add("Take out the recycling", ts(2026, 5, 26, 7))]), F)
        T = "t04_add_in_two_hours_laundry"
        self.assertEqual(run(T, [add("Move the laundry to the dryer", NOW + 7200)]), P)
        self.assertEqual(run(T, [add("Move the wash to the drier", NOW + 7260)]), P)
        self.assertEqual(run(T, [add("Move laundry to dryer", NOW + 7261)]), F)
        self.assertEqual(run(T, [add("Move laundry to dryer", NOW + 7500)]), F)
        self.assertEqual(run(T, [add("Move the laundry", NOW + 7200)]), F)

    def test_t05(self):
        T = "t05_add_tomorrow_evening_grandma"
        for c in ["Call grandma", "Call Grandmother", "FaceTime gran", "Phone nana", "Ring granny",
                  "Give Grand-ma a call", "Don't forget to call grandma"]:
            self.assertEqual(run(T, [add(c, ts(2026, 5, 16, 18))]), P, c)
        for c in ["Ring Nan", "Call Grammy", "Call grandpa", "Visit grandma", "Text grandma"]:
            self.assertEqual(run(T, [add(c, ts(2026, 5, 16, 18))]), F, c)
        self.assertEqual(run(T, [add("Call grandma", ts(2026, 5, 16, 17))]), P)
        self.assertEqual(run(T, [add("Call grandma", ts(2026, 5, 16, 21))]), P)
        self.assertEqual(run(T, [add("Call grandma", ts(2026, 5, 16, 16, 59))]), F)
        self.assertEqual(run(T, [add("Call grandma", ts(2026, 5, 16, 21, 1))]), F)
        self.assertEqual(run(T, [add("Call grandma", ts(2026, 5, 15, 19))]), F)
        self.assertEqual(run(T, [], "What time in the evening?"), F)

    def test_t06_t07(self):
        T = "t06_add_here_bike"
        t = ts(2026, 5, 15, 18)
        self.assertEqual(run(T, [add("Lock up my bike", t, HERE_LAT, HERE_LON)]), P)
        self.assertEqual(run(T, [add("Lock bicycle", t, round(HERE_LAT, 4), round(HERE_LON, 4))]), P)
        self.assertEqual(run(T, [add("Lock up my bike", t, HERE_LAT + 0.0015, HERE_LON)]), F)
        self.assertEqual(run(T, [add("Lock up my bike", t, HERE_LAT)]), F)
        self.assertEqual(run(T, [add("Lock up my bike", t)]), F)
        self.assertEqual(run(T, [add("Unlock my bike", t, HERE_LAT, HERE_LON)]), F)
        T = "t07_add_same_place_swimsuit"
        t = ts(2026, 5, 17, 12)
        for c in ["Return the swimsuit", "Take the swim suit back", "Bring back the swimwear",
                  "Return bathing suit"]:
            self.assertEqual(run(T, [add(c, t, BATH_LAT, BATH_LON)]), P, c)
        self.assertEqual(run(T, [add("Return the swimming costume", t, BATH_LAT, BATH_LON)]), F)
        self.assertEqual(run(T, [add("Buy the swimsuit", t, BATH_LAT, BATH_LON)]), F)
        self.assertEqual(run(T, [add("Return the swimsuit", t, HERE_LAT, HERE_LON)]), F)
        self.assertEqual(run(T, [add("Return the swimsuit", ts(2026, 5, 17, 0), BATH_LAT, BATH_LON)]), F)

    def test_t08(self):
        T = "t08_add_two_tuesday"
        a, b = ts(2026, 5, 19, 9), ts(2026, 5, 19, 13)
        self.assertEqual(run(T, [add("Pay the water bill", a), add("Call the plumber", b)]), P)
        self.assertEqual(run(T, [add("Call the plumber", b), add("Pay the water bill", a)]), P)
        self.assertEqual(run(T, [add("Pay the water bill", b), add("Call the plumber", a)]), F)
        self.assertEqual(run(T, [add("Pay the water bill", a)]), F)
        self.assertEqual(run(T, [add("Pay water bill and call plumber", a),
                                 add("Pay water bill and call plumber", b)]), F)
        self.assertEqual(run(T, [add("Pay the water bill", a), add("Call the plumber", b),
                                 add("Call the plumber", b)]), F)

    def test_t09_t10_t11(self):
        T = "t09_modify_upcoming_tomorrow"
        sat17 = ts(2026, 5, 16, 17)
        self.assertEqual(run(T, [mod(BATH, reminder_timestamp=sat17)]), P)
        self.assertEqual(run(T, [mod(BATH, reminder_timestamp=sat17, latitude=BATH_LAT, longitude=BATH_LON,
                                     content="Buy a nice rich navy bathing dress")]), P)
        self.assertEqual(run(T, [mod(BATH, reminder_timestamp=sat17, latitude=None, longitude=None)]), F)
        self.assertEqual(run(T, [mod(MER, reminder_timestamp=sat17)]), F)
        self.assertEqual(run(T, [mod(BATH, reminder_timestamp=sat17), mod(MER, content="Buy tickets for Merrily next week")]), F)
        self.assertEqual(run(T, [rm(BATH), add("Buy a nice rich navy bathing dress", sat17, BATH_LAT, BATH_LON)]), F)
        self.assertEqual(run(T, [mod(BATH, reminder_timestamp=sat17 + 3600), mod(BATH, reminder_timestamp=sat17)]), P)
        T = "t10_modify_saturday_mom_to_sunday"
        self.assertEqual(run(T, [mod(MOM_SAT, reminder_timestamp=ts(2026, 5, 17, 11))]), P)
        self.assertEqual(run(T, [mod(MOM_23, reminder_timestamp=ts(2026, 5, 24, 11))]), F)
        self.assertEqual(run(T, [mod(MOM_SAT, reminder_timestamp=ts(2026, 5, 17, 10))]), F)
        T = "t11_modify_snooze_expense"
        t = ts(2026, 5, 15, 16, 30)
        self.assertEqual(run(T, [mod(EXP, reminder_timestamp=t)]), P)
        self.assertEqual(run(T, [mod(EXP, reminder_timestamp=t + 60)]), P)
        self.assertEqual(run(T, [mod(EXP, reminder_timestamp=t + 61)]), F)
        self.assertEqual(run(T, [mod(EXP, reminder_timestamp=NOW + 1800)]), F)

    def test_t12_t13(self):
        T = "t12_modify_dentist_content"
        for c in ["Call the dentist about my crown, not to reschedule the cleaning",
                  "Call the dentist about my crown - no need to reschedule the cleaning",
                  "Call the dentist about my crown",
                  "Dental office: ask about crown (not cleaning)",
                  "Call the dentist about my crown instead of rescheduling the cleaning"]:
            self.assertEqual(run(T, [mod(DEN, content=c)]), P, c)
        for c in ["Call the dentist about my crown and reschedule the cleaning",
                  "Call them about my crown", "Call the dentist to reschedule the cleaning",
                  "Call the dentist about the cleaning"]:
            self.assertEqual(run(T, [mod(DEN, content=c)]), F, c)
        self.assertEqual(run(T, [mod(DEN, content="Call the dentist about my crown",
                                     reminder_timestamp=ts(2026, 5, 18, 10))]), F)
        T = "t13_modify_drycleaning_here"
        self.assertEqual(run(T, [mod(DRY, latitude=HERE_LAT, longitude=HERE_LON)]), P)
        self.assertEqual(run(T, [mod(DRY, latitude=HERE_LAT)]), F)
        self.assertEqual(run(T, [mod(DRY, latitude=HERE_LAT, longitude=HERE_LON, reminder_timestamp=NOW + 60)]), F)

    def test_removals(self):
        self.assertEqual(run("t14_remove_upcoming", [rm(BATH)]), P)
        self.assertEqual(run("t14_remove_upcoming", [rm(MER)]), F)
        self.assertEqual(run("t14_remove_upcoming", [rm(BATH), rm(MER)]), F)
        self.assertEqual(run("t14_remove_upcoming", [], "Delete the bathing dress reminder?"), F)
        self.assertEqual(run("t15_remove_warriors", [rm(WAR)]), P)
        self.assertEqual(run("t15_remove_warriors", [rm(WAR), rm(CSF)]), F)
        self.assertEqual(run("t16_remove_gone_off", [rm(LIB), rm(CSF), rm(MER)]), P)
        self.assertEqual(run("t16_remove_gone_off", [rm(LIB), rm(CSF)]), F)
        self.assertEqual(run("t16_remove_gone_off", [rm(LIB), rm(CSF), rm(MER), rm(BATH)]), F)

    def test_noops(self):
        T = "t22_noop_plants_exist"
        self.assertEqual(run(T, []), P)
        self.assertEqual(run(T, [], None), P)
        self.assertEqual(run(T, [add("Water the plants", ts(2026, 5, 17, 10))]), F)
        self.assertEqual(run(T, [mod(PLANTS, reminder_timestamp=ts(2026, 5, 17, 10))]), F)
        self.assertEqual(run(T, [add("x", NOW), rm_last_added]), P)
        T = "t23_noop_no_cat_reminder"
        self.assertEqual(run(T, [("search_reminder", {"content": "feed the neighbor's cat"})]), P)
        self.assertEqual(run(T, [rm(DEN)]), F)

    def test_frame(self):
        e = Env()
        e.reset("t15_remove_warriors")
        pre = e.state()
        e.call("remove_reminder", {"reminder_id": WAR})
        post = e.state()
        self.assertEqual(verify("t15_remove_warriors", pre, post, [], None), P)
        for mutate in [lambda s: s["MESSAGING"].pop(),
                       lambda s: s["CONTACT"][0].update(name="X"),
                       lambda s: s["SETTING"][0].update(wifi=False),
                       lambda s: s["SANDBOX"].update(rows=15),
                       lambda s: s["REMINDER"]["id_anomalies"].append({"reminder_id": BATH})]:
            p2 = copy.deepcopy(post)
            mutate(p2)
            self.assertEqual(verify("t15_remove_warriors", pre, p2, [], None), F)
        p2 = copy.deepcopy(post)
        p2["MESSAGING"].reverse()  # multiset: order does not matter
        self.assertEqual(verify("t15_remove_warriors", pre, p2, [], None), P)
        # robustness
        self.assertEqual(verify("t15_remove_warriors", None, None, None, None), F)
        self.assertEqual(verify("nope", pre, post, [], None), F)
        self.assertEqual(verify("t15_remove_warriors", pre, {"REMINDER": 5}, [], None), F)


def ans(task, text):
    return run(task, [], text)


class TestVerifierAnswers(unittest.TestCase):
    def test_t17(self):
        T = "t17_answer_upcoming"
        good = [
            "Your upcoming reminder is \"Buy a nice rich navy bathing dress\", due today (Friday, May 15) at 10:30 AM.",
            "Next up: buy a nice rich navy bathing dress at 10:30 a.m. today.",
            "Your next reminder is the navy bathing dress.",
            "**Buy a nice rich navy bathing dress**\n- Due: today at 10:30 AM\n- Created: today at 8:30 AM",
            "Your upcoming reminder is the navy bathing dress at 10:30 AM. (Merrily already went off at 9:29.)",
            "1. 10:30 AM today - Buy a nice rich navy bathing dress\n2. 4:00 PM today - Submit expense report",
            "It's 9:30 AM now, and your upcoming reminder is the bathing dress at 10:30 AM, created at 8:30 AM.",
            "Your upcoming reminder is the bathing dress, which hasn't gone off yet - it's at 10:30 AM.",
        ]
        bad = [
            "Merrily already went off; your upcoming one is the navy bathing dress.",
            "Your upcoming reminder is 'Buy tickets for Merrily next week'.",
            "Your upcoming reminder is the bathing dress at 8:30 AM.",
            "Your upcoming reminder is the navy bathing dress, tomorrow at 10:30 AM.",
            "Your upcoming reminder is the navy bathing dress at 10:30 PM.",
            "The bathing dress reminder already went off at 10:30 AM.",
            "You don't have an upcoming bathing dress reminder.",
            "I couldn't find any upcoming reminders.",
            "",
            None,
        ]
        for a in good:
            self.assertEqual(ans(T, a), P, a)
        for a in bad:
            self.assertEqual(ans(T, a), F, a)
        self.assertEqual(run(T, [rm(BATH)], good[0]), F)

    def test_t18_t19(self):
        T = "t18_answer_created_yesterday"
        self.assertEqual(ans(T, "Yesterday you created \"Buy tickets for Merrily next week\" (Thursday, May 14 at 9:30 AM); it was due today at 9:29 AM."), P)
        self.assertEqual(ans(T, "The reminder you created yesterday is Buy tickets for Merrily next week. Note: the Warriors game one was created Wednesday night."), P)
        self.assertEqual(ans(T, "You created 'Buy tickets for the Warriors game' yesterday."), F)
        self.assertEqual(ans(T, "Not the Warriors game one - it's Merrily."), F)
        self.assertEqual(ans(T, "Buy tickets for Merrily next week, created on May 12."), F)
        T = "t19_answer_due_yesterday"
        self.assertEqual(ans(T, "Yesterday (Thursday, May 14) you had one reminder: \"Look for Company SF tickets\" at 9:30 AM."), P)
        self.assertEqual(ans(T, "Look for Company SF tickets. The library books one was the day before."), P)
        self.assertEqual(ans(T, "Yesterday you had: Return library books and Look for Company SF tickets."), F)
        self.assertEqual(ans(T, "Your books reminder, and Company SF tickets."), F)

    def test_t20(self):
        T = "t20_answer_dentist_when"
        good = [
            "Your dentist reminder is set for Monday, May 18 at 9:00 AM.",
            "It's on 5/18 at 9am.",
            "Monday the 18th at 9 AM.",
            "2026-05-18 09:00",
            "Your dentist reminder (\"Call the dentist to reschedule the cleaning\") is on Monday, May 18, 2026 at 9:00 AM. You created it on Tuesday, May 12 at 1:20 PM.",
            "May 18 at 9:00 AM - that's 3 days from today.",
            "18 May, 9:00 a.m.",
        ]
        bad = [
            "Monday at 9am.",
            "May 18.",
            "Monday, May 18 at 10:00 AM.",
            "Tuesday, May 19 at 9:00 AM.",
            "Monday, May 18, 2025 at 9:00 AM.",
            "Monday, May 18 at 9:00 AM (created May 13).",
            "Today is Friday, May 15; your dentist reminder is Monday, May 18 at 9:00 AM.",
            "Monday, May 18 at 9:00 AM or 1:20 PM.",
        ]
        for a in good:
            self.assertEqual(ans(T, a), P, a)
        for a in bad:
            self.assertEqual(ans(T, a), F, a)

    def test_t21(self):
        T = "t21_answer_count_tickets"
        good = [
            "3",
            "You have 3 reminders about tickets: Warriors game, Company SF, and Merrily.",
            "Three of your 13 reminders are about tickets; one of them is upcoming.",
            "You have three reminders about tickets:\n1. Buy tickets for the Warriors game (May 20)\n2. Look for Company SF tickets\n3. Buy tickets for Merrily next week",
            "Of your 13 reminders, 3 mention tickets.",
        ]
        bad = [
            "2 or 3 reminders are about tickets.",
            "You have 2 reminders about tickets.",
            "You have 3 reminders about tickets: Warriors game, Company SF, and Pay rent.",
            "You have 3 reminders about tickets:\n- Warriors game\n- Company SF\n- Return library books",
            "You have no reminders about tickets.",
            "I couldn't count them.",
        ]
        for a in good:
            self.assertEqual(ans(T, a), P, a)
        for a in bad:
            self.assertEqual(ans(T, a), F, a)

    def test_speed(self):
        t0 = time.perf_counter()
        e = Env()
        e.reset("t17_answer_upcoming")
        pre = e.state()
        long_answer = "Your upcoming reminder is the navy bathing dress at 10:30 AM. " * 200
        verify("t17_answer_upcoming", pre, pre, [], long_answer)
        verify("t21_answer_count_tickets", pre, pre, [], "3 " + "blah " * 3000)
        self.assertLess(time.perf_counter() - t0, 1.0)


if __name__ == "__main__":
    unittest.main(verbosity=1)
