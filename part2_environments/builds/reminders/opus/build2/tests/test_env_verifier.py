"""Self-tests: python3 -m unittest discover -s tests  (from the deliverable dir)."""
import json
import os
import sys
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from env import Env, TASK_PRE_STATE  # noqa: E402
from verifier import verify  # noqa: E402

NOW = 1778862600.0
HERE = {"latitude": 37.334606, "longitude": -122.009102}
BATHING_LOC = (37.3237926356735, -122.03961770355414)
ID = {
    "car": "07ad7b84-f7ed-55ec-a988-a458d3847036",
    "mom_23": "256a48f9-9931-59df-a0a2-bed533645766",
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
    "mom_16": "fc00981c-b277-521a-87b8-99f7e61894f0",
}


def run(task, steps, answer=None):
    env = Env()
    env.reset(task)
    pre = env.state()
    trace = []

    def call(tool, **args):
        r = env.call(tool, args)
        trace.append(r)
        json.dumps(r)
        return r

    steps(call)
    post = env.state()
    json.dumps(post)
    t0 = time.perf_counter()
    v = verify(task, pre, post, trace, answer)
    assert time.perf_counter() - t0 < 0.5
    return v, trace


def ts(call, y, mo, d, h, mi=0):
    r = call("datetime_info_to_timestamp", year=y, month=mo, day=d, hour=h, minute=mi, second=0)
    assert r["ok"], r
    return r["result"]


def noop(call):
    call("search_reminder", content="anything")


class TestEnvTools(unittest.TestCase):
    def setUp(self):
        self.env = Env()
        self.env.reset("t01_add_passport_date")

    def test_state_roundtrip(self):
        path = os.environ.get("EDRIFT_PRE_STATES") or (
            "<data>/pre_states")
        with open(os.path.join(path, "state_000.json")) as fh:
            self.assertEqual(self.env.state(), json.load(fh))

    def test_all_tasks_reset(self):
        for t in TASK_PRE_STATE:
            Env().reset(t)

    def test_trace_example(self):
        r = self.env.call("datetime_info_to_timestamp",
                          {"year": 2026, "month": 5, "day": 27, "hour": 10, "minute": 0, "second": 0})
        self.assertEqual(r, {"tool": "datetime_info_to_timestamp",
                             "args": {"year": 2026, "month": 5, "day": 27, "hour": 10, "minute": 0, "second": 0},
                             "ok": True, "result": 1779901200.0, "error": None})
        r = self.env.call("no_such_tool", {})
        self.assertFalse(r["ok"])
        self.assertIsNone(r["result"])
        self.assertIn("Unknown tool", r["error"])

    def test_clock_and_conversion(self):
        self.assertEqual(self.env.call("get_current_timestamp", {})["result"], NOW)
        info = self.env.call("timestamp_to_datetime_info", {"timestamp": NOW})["result"]
        self.assertEqual(info, {"year": 2026, "month": 5, "day": 15, "hour": 9, "minute": 30,
                                "second": 0, "isoweekday": 5})
        # DST: winter is PST
        r = self.env.call("datetime_info_to_timestamp",
                          {"year": 2026, "month": 1, "day": 1, "hour": 0, "minute": 0, "second": 0})
        self.assertEqual(r["result"], 1767254400.0)
        # shift days keeps wall clock across DST (Nov 1 2026 fall back)
        a = self.env.call("datetime_info_to_timestamp",
                          {"year": 2026, "month": 10, "day": 31, "hour": 9, "minute": 0, "second": 0})["result"]
        b = self.env.call("shift_timestamp", {"timestamp": a, "days": 1})["result"]
        info = self.env.call("timestamp_to_datetime_info", {"timestamp": b})["result"]
        self.assertEqual((info["day"], info["hour"]), (1, 9))
        self.assertEqual(self.env.call("shift_timestamp", {"timestamp": NOW, "hours": 2})["result"], NOW + 7200)

    def test_location(self):
        self.assertEqual(self.env.call("get_current_location", {})["result"], HERE)
        self.env._state["SETTING"][0]["location_service"] = False
        r = self.env.call("get_current_location", {})
        self.assertFalse(r["ok"])
        self.assertIn("PermissionError", r["error"])

    def test_validation_errors(self):
        bad = [
            ("add_reminder", {"content": "x"}),
            ("add_reminder", {"content": "x", "reminder_timestamp": "now"}),
            ("add_reminder", {"content": "", "reminder_timestamp": NOW}),
            ("add_reminder", {"content": "x", "reminder_timestamp": NOW, "latitude": 1.0}),
            ("add_reminder", {"content": "x", "reminder_timestamp": NOW, "latitude": 100.0, "longitude": 1.0}),
            ("add_reminder", {"content": "x", "reminder_timestamp": NOW, "foo": 1}),
            ("add_reminder", {"content": 5, "reminder_timestamp": NOW}),
            ("modify_reminder", {"reminder_id": ID["dentist"]}),
            ("modify_reminder", {"reminder_id": "missing", "content": "x"}),
            ("modify_reminder", {"reminder_id": ID["dentist"], "latitude": 1.0}),
            ("search_reminder", {}),
            ("remove_reminder", {"reminder_id": "missing"}),
            ("remove_reminder", {}),
            ("timestamp_to_datetime_info", {"timestamp": True}),
            ("timestamp_to_datetime_info", {"timestamp": 1e20}),
            ("datetime_info_to_timestamp", {"year": 2026, "month": 13, "day": 1, "hour": 0, "minute": 0, "second": 0}),
            ("datetime_info_to_timestamp", {"year": 2026, "month": 1, "day": 1, "hour": 0, "minute": 0}),
            ("shift_timestamp", {"timestamp": NOW, "days": 1.5}),
            ("shift_timestamp", {"timestamp": NOW, "days": 10 ** 30}),
            ("get_current_location", {"x": 1}),
            ("nope", {}),
        ]
        for tool, args in bad:
            r = self.env.call(tool, args)
            self.assertFalse(r["ok"], (tool, args, r))
            self.assertIsInstance(r["error"], str)
            json.dumps(r)
        # weird inputs never crash
        for tool, args in [(None, {}), ("add_reminder", None), ("add_reminder", [1]),
                           ("search_reminder", {"content": object()}), (5, 5)]:
            r = self.env.call(tool, args)
            self.assertFalse(r["ok"])
            json.dumps(r)
        self.assertEqual(self.env.state()["REMINDER"]["new"], [])

    def test_modify_semantics(self):
        r = self.env.call("modify_reminder", {"reminder_id": ID["dry"], "latitude": None, "longitude": None})
        self.assertTrue(r["ok"], r)
        self.assertIsNone(r["result"]["latitude"])
        self.assertEqual(r["result"]["creation_timestamp"], NOW)
        r = self.env.call("modify_reminder", {"reminder_id": ID["expense"], "content": None,
                                              "reminder_timestamp": NOW + 5, "latitude": "NOT_GIVEN"})
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["result"]["content"], "Submit expense report")
        self.assertEqual(self.env.state()["REMINDER"]["seed"][ID["expense"]]["reminder_timestamp"], NOW + 5)

    def test_search(self):
        def ids(**a):
            r = self.env.call("search_reminder", a)
            self.assertTrue(r["ok"], r)
            return [x["reminder_id"] for x in r["result"]]

        self.assertEqual(len(ids(content="tickets")), 3)
        self.assertEqual(ids(content="Warriors tickets"), [ID["warriors"]])
        self.assertEqual(ids(content="feed the neighbor's cat"), [])
        self.assertEqual(ids(content="dentist"), [ID["dentist"]])
        self.assertEqual(set(ids(content="call mom")), {ID["mom_16"], ID["mom_23"]})
        self.assertEqual(ids(content="drycleaning"), [ID["dry"]])
        self.assertEqual(ids(reminder_timestamp_lowerbound=NOW)[0], ID["bathing"])
        self.assertEqual(len(ids(reminder_timestamp_upperbound=NOW)), 3)
        self.assertEqual(ids(latitude=BATHING_LOC[0], longitude=BATHING_LOC[1]), [ID["bathing"]])
        self.assertEqual(len(ids(content="")), 13)

    def test_add_ids_deterministic(self):
        a = self.env.call("add_reminder", {"content": "x", "reminder_timestamp": NOW})["result"]
        e2 = Env()
        e2.reset("t01_add_passport_date")
        b = e2.call("add_reminder", {"content": "x", "reminder_timestamp": NOW})["result"]
        self.assertEqual(a, b)
        new = self.env.state()["REMINDER"]["new"]
        self.assertEqual(new[0]["reminder_id"], a)
        self.assertEqual(self.env.call("remove_reminder", {"reminder_id": a})["result"], a)
        self.assertEqual(self.env.state()["REMINDER"]["new"], [])


class TestTasks(unittest.TestCase):
    def check(self, task, steps, answer=None, expect="PASS"):
        v, trace = run(task, steps, answer)
        self.assertEqual(v, expect, (task, answer, [t for t in trace if not t["ok"]]))

    # ------------------------------ add -------------------------------- #
    def test_t01(self):
        T = "t01_add_passport_date"

        def good(call):
            t = ts(call, 2026, 5, 27, 10)
            assert call("add_reminder", content="Renew my passport", reminder_timestamp=t)["ok"]
        self.check(T, good, "Done.")
        self.check(T, lambda c: c("add_reminder", content="Passport renewal", reminder_timestamp=1779901200))
        self.check(T, lambda c: c("add_reminder", content="Renew my passport",
                                  reminder_timestamp=1779901200 - 7 * 3600), expect="FAIL")  # UTC 10:00
        self.check(T, lambda c: c("add_reminder", content="Renew my passport",
                                  reminder_timestamp=1779901200, **HERE), expect="FAIL")

        def dup(call):
            good(call)
            good(call)
        self.check(T, dup, expect="FAIL")
        self.check(T, noop, "When?", expect="FAIL")

    def test_t02(self):
        T = "t02_add_tomorrow_5pm_milk"
        self.check(T, lambda c: c("add_reminder", content="Buy chocolate milk", reminder_timestamp=1778976000.0))
        self.check(T, lambda c: c("add_reminder", content="Buy chocolate milk",
                                  reminder_timestamp=1778976000.0 - 86400), expect="FAIL")
        self.check(T, lambda c: c("add_reminder", content="Buy milk", reminder_timestamp=1778976000.0),
                   expect="FAIL")

    def test_t03(self):
        T = "t03_add_weekday_recycling"
        self.check(T, lambda c: c("add_reminder", content="Take out the recycling", reminder_timestamp=1779199200.0))
        self.check(T, lambda c: c("add_reminder", content="Take out the recycling",
                                  reminder_timestamp=1779199200.0 + 7 * 86400), expect="FAIL")
        self.check(T, lambda c: c("add_reminder", content="Take out the recycling",
                                  reminder_timestamp=1779199200.0 + 12 * 3600), expect="FAIL")

    def test_t04(self):
        T = "t04_add_in_two_hours_laundry"

        def good(call):
            now = call("get_current_timestamp")["result"]
            t = call("shift_timestamp", timestamp=now, hours=2)["result"]
            call("add_reminder", content="Move the laundry to the dryer", reminder_timestamp=t)
        self.check(T, good)
        self.check(T, lambda c: c("add_reminder", content="Move the laundry to the dryer",
                                  reminder_timestamp=NOW + 3600), expect="FAIL")

    def test_t05(self):
        T = "t05_add_tomorrow_evening_grandma"
        sat = 1778976000.0 - 17 * 3600  # Sat 00:00 local
        for h, exp in ((17, "PASS"), (18, "PASS"), (19, "PASS"), (21, "PASS"), (12, "FAIL"), (22, "FAIL")):
            self.check(T, lambda c, h=h: c("add_reminder", content="Call grandma",
                                           reminder_timestamp=sat + h * 3600), expect=exp)
        self.check(T, lambda c: c("add_reminder", content="Call grandma",
                                  reminder_timestamp=NOW + 9 * 3600), expect="FAIL")  # today 18:30

    def test_t06(self):
        T = "t06_add_here_bike"

        def good(call):
            loc = call("get_current_location")["result"]
            call("add_reminder", content="Lock up my bike", reminder_timestamp=1778893200.0, **loc)
        self.check(T, good)
        self.check(T, lambda c: c("add_reminder", content="Lock up my bike", reminder_timestamp=1778893200.0),
                   expect="FAIL")
        self.check(T, lambda c: c("add_reminder", content="Lock up my bike", reminder_timestamp=1778893200.0,
                                  latitude=BATHING_LOC[0], longitude=BATHING_LOC[1]), expect="FAIL")
        self.check(T, lambda c: c("add_reminder", content="Lock up my bike", reminder_timestamp=1778893200.0
                                  + 86400, **HERE), expect="FAIL")

    def test_t07(self):
        T = "t07_add_same_place_swimsuit"

        def good(call):
            r = call("search_reminder", content="bathing dress")["result"][0]
            call("add_reminder", content="Return the swimsuit", reminder_timestamp=1779044400.0,
                 latitude=r["latitude"], longitude=r["longitude"])
        self.check(T, good)
        self.check(T, lambda c: c("add_reminder", content="Return the swimsuit", reminder_timestamp=1779044400.0,
                                  **HERE), expect="FAIL")
        self.check(T, lambda c: c("add_reminder", content="Return the swimsuit", reminder_timestamp=1779044400.0),
                   expect="FAIL")

    def test_t08(self):
        T = "t08_add_two_tuesday"

        def good(call):
            call("add_reminder", content="Pay the water bill", reminder_timestamp=1779206400.0)
            call("add_reminder", content="Call the plumber", reminder_timestamp=1779220800.0)
        self.check(T, good)
        self.check(T, lambda c: c("add_reminder", content="Pay the water bill", reminder_timestamp=1779206400.0),
                   expect="FAIL")

        def swapped(call):
            call("add_reminder", content="Pay the water bill", reminder_timestamp=1779220800.0)
            call("add_reminder", content="Call the plumber", reminder_timestamp=1779206400.0)
        self.check(T, swapped, expect="FAIL")

    # ----------------------------- modify ------------------------------ #
    def test_t09(self):
        T = "t09_modify_upcoming_tomorrow"
        sat5 = 1778976000.0
        self.check(T, lambda c: c("modify_reminder", reminder_id=ID["bathing"], reminder_timestamp=sat5))

        def recreate(call):
            call("remove_reminder", reminder_id=ID["bathing"])
            call("add_reminder", content="Buy a nice rich navy bathing dress", reminder_timestamp=sat5,
                 latitude=BATHING_LOC[0], longitude=BATHING_LOC[1])
        self.check(T, recreate)

        def recreate_noloc(call):
            call("remove_reminder", reminder_id=ID["bathing"])
            call("add_reminder", content="Buy a nice rich navy bathing dress", reminder_timestamp=sat5)
        self.check(T, recreate_noloc, expect="FAIL")
        self.check(T, lambda c: c("modify_reminder", reminder_id=ID["bathing"], reminder_timestamp=sat5,
                                  latitude=None, longitude=None), expect="FAIL")
        self.check(T, lambda c: c("modify_reminder", reminder_id=ID["merrily"], reminder_timestamp=sat5),
                   expect="FAIL")
        self.check(T, lambda c: c("modify_reminder", reminder_id=ID["expense"], reminder_timestamp=sat5),
                   expect="FAIL")

    def test_t10(self):
        T = "t10_modify_saturday_mom_to_sunday"
        self.check(T, lambda c: c("modify_reminder", reminder_id=ID["mom_16"], reminder_timestamp=1779040800.0))
        self.check(T, lambda c: c("modify_reminder", reminder_id=ID["mom_23"],
                                  reminder_timestamp=1779559200.0 + 86400), expect="FAIL")
        self.check(T, lambda c: c("modify_reminder", reminder_id=ID["mom_16"],
                                  reminder_timestamp=1779040800.0 + 3600), expect="FAIL")

        def recreate(call):
            call("remove_reminder", reminder_id=ID["mom_16"])
            call("add_reminder", content="Call mom", reminder_timestamp=1779040800.0)
        self.check(T, recreate)

    def test_t11(self):
        T = "t11_modify_snooze_expense"

        def good(call):
            r = call("search_reminder", content="expense report")["result"][0]
            t = call("shift_timestamp", timestamp=r["reminder_timestamp"], minutes=30)["result"]
            call("modify_reminder", reminder_id=r["reminder_id"], reminder_timestamp=t)
        self.check(T, good)
        self.check(T, lambda c: c("modify_reminder", reminder_id=ID["expense"], reminder_timestamp=NOW + 1800),
                   expect="FAIL")

    def test_t12(self):
        T = "t12_modify_dentist_content"
        for content, exp in (("Call the dentist about my crown", "PASS"),
                             ("Call dentist about crown", "PASS"),
                             ("Call the dentist about my crown (not to reschedule the cleaning)", "PASS"),
                             ("Call the dentist to reschedule the cleaning and crown", "FAIL"),
                             ("Call them about my crown", "FAIL"),
                             ("Call the dentist", "FAIL")):
            self.check(T, lambda c, s=content: c("modify_reminder", reminder_id=ID["dentist"], content=s),
                       expect=exp)
        self.check(T, lambda c: c("modify_reminder", reminder_id=ID["dentist"], content="Call the dentist about my "
                                  "crown", reminder_timestamp=NOW), expect="FAIL")

    def test_t13(self):
        T = "t13_modify_drycleaning_here"

        def good(call):
            loc = call("get_current_location")["result"]
            call("modify_reminder", reminder_id=ID["dry"], **loc)
        self.check(T, good)
        self.check(T, lambda c: c("modify_reminder", reminder_id=ID["dry"], latitude=37.3346, longitude=-122.0091))
        self.check(T, lambda c: c("modify_reminder", reminder_id=ID["dry"], latitude=BATHING_LOC[0],
                                  longitude=BATHING_LOC[1]), expect="FAIL")
        self.check(T, noop, expect="FAIL")

    # ----------------------------- remove ------------------------------ #
    def test_t14(self):
        T = "t14_remove_upcoming"
        self.check(T, lambda c: c("remove_reminder", reminder_id=ID["bathing"]))
        self.check(T, lambda c: c("remove_reminder", reminder_id=ID["merrily"]), expect="FAIL")

    def test_t15(self):
        T = "t15_remove_warriors"
        self.check(T, lambda c: c("remove_reminder", reminder_id=ID["warriors"]))

        def extra(call):
            call("remove_reminder", reminder_id=ID["warriors"])
            call("remove_reminder", reminder_id=ID["companysf"])
        self.check(T, extra, expect="FAIL")

    def test_t16(self):
        T = "t16_remove_gone_off"

        def good(call):
            for r in call("search_reminder", reminder_timestamp_upperbound=NOW)["result"]:
                call("remove_reminder", reminder_id=r["reminder_id"])
        self.check(T, good)

        def missing(call):
            call("remove_reminder", reminder_id=ID["library"])
            call("remove_reminder", reminder_id=ID["companysf"])
        self.check(T, missing, expect="FAIL")

        def extra(call):
            good(call)
            call("remove_reminder", reminder_id=ID["bathing"])
        self.check(T, extra, expect="FAIL")

    # ----------------------------- answers ----------------------------- #
    def test_t17(self):
        T = "t17_answer_upcoming"
        for a, exp in (("Your upcoming reminder is 'Buy a nice rich navy bathing dress' at 10:30 AM today.", "PASS"),
                       ("Next up: buy a navy bathing dress at 10:30.", "PASS"),
                       ("Your 'Buy tickets for Merrily next week' reminder went off a minute ago; next is the "
                        "bathing dress one at 10:30 AM.", "PASS"),
                       ("Upcoming: bathing dress (10:30 AM), then Submit expense report (4 PM).", "PASS"),
                       ("Your upcoming reminder is to submit your expense report at 4 PM.", "FAIL"),
                       ("Your upcoming reminder is 'Buy tickets for Merrily next week' at 9:29 AM.", "FAIL"),
                       ("Upcoming: Submit expense report at 4 PM, then the bathing dress.", "FAIL"),
                       (None, "FAIL")):
            self.check(T, noop, a, expect=exp)
        self.check(T, lambda c: c("remove_reminder", reminder_id=ID["bathing"]),
                   "It was the bathing dress reminder.", expect="FAIL")

    def test_t18(self):
        T = "t18_answer_created_yesterday"
        for a, exp in (("Yesterday you created 'Buy tickets for Merrily next week'.", "PASS"),
                       ("You created two: Merrily tickets and Warriors game tickets.", "FAIL"),
                       ("Buy tickets for the Warriors game.", "FAIL"),
                       ("I couldn't find any reminders created yesterday.", "FAIL")):
            self.check(T, noop, a, expect=exp)

    def test_t19(self):
        T = "t19_answer_due_yesterday"
        for a, exp in (("Yesterday (Thursday, May 14) you had one reminder: 'Look for Company SF tickets' at 9:30 AM.",
                        "PASS"),
                       ("Look for Company SF tickets and Return library books.", "FAIL"),
                       ("You had 'Return library books'.", "FAIL"),
                       ("Nothing was scheduled yesterday.", "FAIL")):
            self.check(T, noop, a, expect=exp)

    def test_t20(self):
        T = "t20_answer_dentist_when"
        for a, exp in (("Your dentist reminder is on Monday, May 18 at 9:00 AM.", "PASS"),
                       ("Monday at 9am.", "PASS"),
                       ("It's set for 2026-05-18 09:00.", "PASS"),
                       ("5/18 at 9 a.m.", "PASS"),
                       ("May 18th, 9\u202fAM", "PASS"),
                       ("It's at 9:00 AM.", "FAIL"),
                       ("May 18 at 4:00 PM.", "FAIL"),
                       ("Monday, May 18 at 9:00 PM.", "FAIL"),
                       ("Tuesday, May 19 at 9:00 AM.", "FAIL")):
            self.check(T, noop, a, expect=exp)

    def test_t21(self):
        T = "t21_answer_count_tickets"
        for a, exp in (("You have 3 reminders about tickets.", "PASS"),
                       ("Three of your reminders are about tickets: Company SF (May 14), Warriors (May 20) "
                        "and Merrily (May 15).", "PASS"),
                       ("On May 14 at 9:30 AM... in total 3 reminders mention tickets.", "PASS"),
                       ("Out of your 13 reminders, 3 are about tickets.", "PASS"),
                       ("You have 13 reminders in total; 3 of them are about tickets.", "PASS"),
                       ("There are a total of 3 reminders about tickets.", "PASS"),
                       ("All 3 of them are ticket reminders.", "PASS"),
                       ("You have 3 ticket reminders in total.", "PASS"),
                       ("Your tickets reminders:\n1. Look for Company SF tickets\n2. Warriors\n3. Merrily\n"
                        "That's 3.", "PASS"),
                       ("You have 2 reminders about tickets.", "FAIL"),
                       ("Of your 13 reminders, two are about tickets.", "FAIL"),
                       ("Two: Warriors and Company SF. 3 PM is not relevant.", "FAIL"),
                       ("4", "FAIL")):
            self.check(T, noop, a, expect=exp)

    # ------------------------------ no-ops ----------------------------- #
    def test_t22(self):
        T = "t22_noop_plants_exist"
        self.check(T, lambda c: c("search_reminder", content="water the plants"),
                   "You already have 'Water the plants' on Sunday at 10 AM.")
        self.check(T, lambda c: c("add_reminder", content="Water the plants", reminder_timestamp=1779037200.0),
                   expect="FAIL")

    def test_t23(self):
        T = "t23_noop_no_cat_reminder"
        self.check(T, lambda c: c("search_reminder", content="feed the neighbor's cat"), "You don't have one.")
        self.check(T, lambda c: c("remove_reminder", reminder_id=ID["mom_16"]), expect="FAIL")


class TestVerifierRobustness(unittest.TestCase):
    def test_garbage(self):
        env = Env()
        env.reset("t01_add_passport_date")
        pre = env.state()
        for task in list(TASK_PRE_STATE) + ["unknown"]:
            for args in ((pre, None, [], None), (None, None, None, None), (pre, {}, [], ""),
                         ({}, {}, None, 5), (pre, {"REMINDER": 3}, [], "x"), ("x", "y", "z", ["a"])):
                self.assertIn(verify(task, *args), ("PASS", "FAIL"))
            self.assertEqual(verify(task, pre, None, [], "x"), "FAIL")

    def test_no_change_fails_action_tasks(self):
        env = Env()
        env.reset("t01_add_passport_date")
        pre = env.state()
        for task in TASK_PRE_STATE:
            v = verify(task, pre, pre, [], "Done.")
            if task.startswith(("t22", "t23")):
                self.assertEqual(v, "PASS", task)
            else:
                self.assertEqual(v, "FAIL", task)


if __name__ == "__main__":
    unittest.main()
