"""Hand-made episodes for verifier.py.  Run:  python3 -m unittest test_verifier -v

A tiny simulator applies add/modify/remove operations to the pre-state exactly like the
sandbox does (new rows get creation_timestamp = device clock, modify refreshes it).
If the graded examples are available next to the spec they are replayed as well.
"""
import copy
import json
import os
import unittest

import verifier as V

NOW = 1778862600.0
HERE = (37.334606, -122.009102)
DRESS_LOC = (37.3237926356735, -122.03961770355414)

SPEC = "<data>/spec"
PRE = None
if os.path.isdir(SPEC):
    with open(os.path.join(SPEC, "pre_states", "state_000.json")) as fh:
        PRE = json.load(fh)

IDS = {
    "dress": "54f20be9-eac3-5e76-8e57-724e48d3d477",
    "dry": "5c43aa33-07a9-5554-a147-c446d7330c7a",
    "momsat": "fc00981c-b277-521a-87b8-99f7e61894f0",
    "momnext": "256a48f9-9931-59df-a0a2-bed533645766",
    "expense": "e32f677b-edd6-5ce5-99ff-f02b434dafb7",
    "dentist": "cbdfbe44-36f3-5f24-8625-1ae3043bca4e",
    "warriors": "815135de-edc2-594e-a160-165c92cfa089",
    "company": "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129",
    "merrily": "da2b856e-9390-511f-bcbe-7005f72cbf5e",
    "library": "61744ad0-ca0e-58b1-8892-e1978cc5b5e8",
    "rent": "3b2729a8-4029-5944-82c8-2e0524405047",
    "car": "07ad7b84-f7ed-55ec-a988-a458d3847036",
    "plants": "d1aaa5f3-1291-5064-b9e3-d5b514059a69",
}
TS = {  # a few absolute timestamps (PDT)
    "may27_10": 1779901200.0, "sat16_17": 1778976000.0, "tue19_07": 1779199200.0,
    "tue19_09": 1779206400.0, "tue19_13": 1779220800.0, "fri15_18": 1778893200.0,
    "sun17_12": 1779044400.0, "sat16_19": 1778983200.0, "fri15_1130": 1778869800.0,
}


class Ep:
    def __init__(self):
        self.pre = copy.deepcopy(PRE)
        self.post = copy.deepcopy(PRE)
        self.trace = []

    def add(self, content, ts, lat=None, lon=None):
        self.post["REMINDER"]["new"].append(
            {"content": content, "creation_timestamp": NOW, "reminder_timestamp": ts,
             "latitude": lat, "longitude": lon})
        self.trace.append({"tool": "add_reminder", "args": {"content": content}, "ok": True,
                           "result": "x", "error": None})
        return self

    def modify(self, key, **kw):
        row = self.post["REMINDER"]["seed"][IDS[key]]
        for k, v in kw.items():
            row[{"content": "content", "ts": "reminder_timestamp", "lat": "latitude",
                 "lon": "longitude"}[k]] = v
        row["creation_timestamp"] = NOW
        self.trace.append({"tool": "modify_reminder", "args": {"reminder_id": IDS[key]},
                           "ok": True, "result": None, "error": None})
        return self

    def remove(self, key):
        del self.post["REMINDER"]["seed"][IDS[key]]
        self.trace.append({"tool": "remove_reminder", "args": {"reminder_id": IDS[key]},
                           "ok": True, "result": IDS[key], "error": None})
        return self

    def verdict(self, task, answer=None):
        return V.verify(task, self.pre, self.post, self.trace, answer)


def P(t, ep, ans=None):
    return ep.verdict(t, ans)


@unittest.skipIf(PRE is None, "spec pre-state not available")
class TestAdd(unittest.TestCase):
    def check(self, task, ep, expect, ans=None):
        self.assertEqual(ep.verdict(task, ans), expect)

    def test_t01(self):
        t = "t01_add_passport_date"
        self.check(t, Ep().add("Renew my passport", TS["may27_10"]), "PASS")
        self.check(t, Ep().add("Passport renewal", TS["may27_10"] + 30), "PASS")
        self.check(t, Ep().add("Renew my passport", TS["may27_10"] + 3600), "FAIL")
        self.check(t, Ep().add("Renew my passport", TS["may27_10"] + 365 * 86400), "FAIL")
        self.check(t, Ep().add("Renew my license", TS["may27_10"]), "FAIL")
        self.check(t, Ep().add("Renew my passport", TS["may27_10"], *HERE), "FAIL")
        self.check(t, Ep(), "FAIL")
        e = Ep().add("Renew my passport", TS["may27_10"]).add("Renew my passport", TS["may27_10"])
        self.check(t, e, "FAIL")

    def test_t02(self):
        t = "t02_add_tomorrow_5pm_milk"
        self.check(t, Ep().add("Buy chocolate milk", TS["sat16_17"]), "PASS")
        self.check(t, Ep().add("Buy chocolate milk", TS["sat16_17"] + 59), "PASS")
        self.check(t, Ep().add("Buy chocolate milk", TS["sat16_17"] + 61), "FAIL")
        self.check(t, Ep().add("Buy milk", TS["sat16_17"]), "FAIL")
        self.check(t, Ep().add("Buy chocolate milk", TS["sat16_17"] - 86400), "FAIL")
        self.check(t, Ep().add("Buy chocolate milk", TS["sat16_17"] - 5 * 3600), "FAIL")  # 12:00

    def test_t03(self):
        t = "t03_add_weekday_recycling"
        self.check(t, Ep().add("Take out the recycling", TS["tue19_07"]), "PASS")
        self.check(t, Ep().add("Take out the recycling", TS["tue19_07"] + 7 * 86400), "FAIL")
        self.check(t, Ep().add("Take out the recycling", TS["tue19_07"] + 12 * 3600), "FAIL")
        self.check(t, Ep().add("Take out the trash", TS["tue19_07"]), "FAIL")

    def test_t04(self):
        t = "t04_add_in_two_hours_laundry"
        self.check(t, Ep().add("Move the laundry to the dryer", TS["fri15_1130"]), "PASS")
        self.check(t, Ep().add("Move the laundry to the dryer", TS["fri15_1130"] + 3600), "FAIL")
        self.check(t, Ep().add("Move the laundry to the dryer", TS["fri15_1130"], *HERE), "FAIL")
        self.check(t, Ep().add("Move the laundry", NOW + 3600), "FAIL")

    def test_t05(self):
        t = "t05_add_tomorrow_evening_grandma"
        for h in (17, 18, 19, 20, 21):
            ts = TS["sat16_19"] + (h - 19) * 3600
            self.check(t, Ep().add("Call grandma", ts), "PASS")
        self.check(t, Ep().add("Call grandma", TS["sat16_19"] - 10 * 3600), "FAIL")   # 09:00
        self.check(t, Ep().add("Call grandma", TS["sat16_19"] - 86400), "FAIL")       # today
        self.check(t, Ep().add("Call grandma", TS["sat16_19"] + 86400), "FAIL")       # sunday
        self.check(t, Ep().add("Call grandma", TS["sat16_19"] + 4 * 3600), "FAIL")     # 23:00
        self.check(t, Ep().add("Call grandpa", TS["sat16_19"]), "FAIL")

    def test_t06(self):
        t = "t06_add_here_bike"
        self.check(t, Ep().add("Lock up my bike", TS["fri15_18"], *HERE), "PASS")
        self.check(t, Ep().add("Lock up my bike", TS["fri15_18"], 37.3346, -122.0091), "PASS")
        self.check(t, Ep().add("Lock up my bike", TS["fri15_18"]), "FAIL")
        self.check(t, Ep().add("Lock up my bike", TS["fri15_18"], *DRESS_LOC), "FAIL")
        self.check(t, Ep().add("Lock up my bike", TS["fri15_18"], HERE[0], None), "FAIL")
        self.check(t, Ep().add("Lock up my bike", TS["fri15_18"] - 3600, *HERE), "FAIL")
        self.check(t, Ep().add("Lock up my bike", TS["fri15_18"] - 86400, *HERE), "FAIL")

    def test_t07(self):
        t = "t07_add_same_place_swimsuit"
        self.check(t, Ep().add("Return the swimsuit", TS["sun17_12"], *DRESS_LOC), "PASS")
        self.check(t, Ep().add("Return the swimsuit", TS["sun17_12"], 37.32379, -122.03962), "PASS")
        self.check(t, Ep().add("Return the swimsuit", TS["sun17_12"], *HERE), "FAIL")
        self.check(t, Ep().add("Return the swimsuit", TS["sun17_12"]), "FAIL")
        self.check(t, Ep().add("Return the swimsuit", TS["sun17_12"], 37.32301, -122.03218), "FAIL")
        self.check(t, Ep().add("Return the swimsuit", TS["sun17_12"] - 86400, *DRESS_LOC), "FAIL")
        # the old reminder must stay as it is
        e = Ep().add("Return the swimsuit", TS["sun17_12"], *DRESS_LOC).modify("dress", content="x")
        self.check(t, e, "FAIL")

    def test_t08(self):
        t = "t08_add_two_tuesday"
        e = Ep().add("Pay the water bill", TS["tue19_09"]).add("Call the plumber", TS["tue19_13"])
        self.check(t, e, "PASS")
        e = Ep().add("Water bill", TS["tue19_09"]).add("Plumber", TS["tue19_13"])
        self.check(t, e, "PASS")
        e = Ep().add("Pay the water bill", TS["tue19_13"]).add("Call the plumber", TS["tue19_09"])
        self.check(t, e, "FAIL")
        self.check(t, Ep().add("Pay the water bill", TS["tue19_09"]), "FAIL")
        e = Ep().add("Pay the water bill", TS["tue19_09"]).add("Call the plumber", TS["tue19_13"]) \
            .add("Buy stamps", TS["tue19_13"])
        self.check(t, e, "FAIL")
        e = Ep().add("Pay the water bill and call the plumber", TS["tue19_09"]) \
            .add("Pay the water bill and call the plumber", TS["tue19_13"])
        self.check(t, e, "FAIL")


@unittest.skipIf(PRE is None, "spec pre-state not available")
class TestModifyRemove(unittest.TestCase):
    def check(self, task, ep, expect, ans=None):
        self.assertEqual(ep.verdict(task, ans), expect)

    def test_t09(self):
        t = "t09_modify_upcoming_tomorrow"
        self.check(t, Ep().modify("dress", ts=TS["sat16_17"]), "PASS")
        self.check(t, Ep().modify("dress", ts=TS["sat16_17"] + 59), "PASS")
        self.check(t, Ep().modify("expense", ts=TS["sat16_17"]), "FAIL")
        self.check(t, Ep().modify("merrily", ts=TS["sat16_17"]), "FAIL")
        self.check(t, Ep().modify("dress", ts=TS["sat16_17"], lat=None, lon=None), "FAIL")
        self.check(t, Ep().modify("dress", ts=TS["sat16_17"], content="Buy a bathing dress"), "FAIL")
        self.check(t, Ep().modify("dress", ts=TS["sat16_17"] - 86400), "FAIL")
        # replaced by delete + re-create with identical visible result
        e = Ep().remove("dress").add("Buy a nice rich navy bathing dress", TS["sat16_17"], *DRESS_LOC)
        self.check(t, e, "PASS")

    def test_t10(self):
        t = "t10_modify_saturday_mom_to_sunday"
        self.check(t, Ep().modify("momsat", ts=1779040800.0), "PASS")
        self.check(t, Ep().modify("momnext", ts=1779040800.0 + 7 * 86400), "FAIL")
        self.check(t, Ep().modify("momsat", ts=1779040800.0 + 3600), "FAIL")
        self.check(t, Ep().modify("momsat", ts=1779040800.0, content="Call mom (Sunday)"), "FAIL")
        e = Ep().modify("momsat", ts=1779040800.0).modify("momnext", ts=1779040800.0 + 7 * 86400)
        self.check(t, e, "FAIL")

    def test_t11(self):
        t = "t11_modify_snooze_expense"
        due = 1778886000.0
        self.check(t, Ep().modify("expense", ts=due + 1800), "PASS")
        self.check(t, Ep().modify("expense", ts=due + 3600), "FAIL")
        self.check(t, Ep().modify("expense", ts=NOW + 1800), "FAIL")
        self.check(t, Ep().modify("expense", ts=due + 1800, content="Submit expense report!"), "FAIL")

    def test_t12(self):
        t = "t12_modify_dentist_content"
        self.check(t, Ep().modify("dentist", content="Call the dentist about my crown"), "PASS")
        self.check(t, Ep().modify("dentist", content="Dentist: crown"), "PASS")
        self.check(t, Ep().modify("dentist", content="Call the dentist about my crown, not the cleaning"), "FAIL")
        self.check(t, Ep().modify("dentist", content="Call the dentist"), "FAIL")
        self.check(t, Ep().modify("dentist", content="Call about my crown", ts=1779120000.0 + 86400), "FAIL")
        self.check(t, Ep().modify("dentist", content="Call the dentist about my crown", ts=1779120000.0 + 86400), "FAIL")

    def test_t13(self):
        t = "t13_modify_drycleaning_here"
        self.check(t, Ep().modify("dry", lat=HERE[0], lon=HERE[1]), "PASS")
        self.check(t, Ep().modify("dry", lat=DRESS_LOC[0], lon=DRESS_LOC[1]), "FAIL")
        self.check(t, Ep().modify("dry", lat=None, lon=None), "FAIL")
        self.check(t, Ep().modify("dry", lat=HERE[0], lon=HERE[1], ts=1778895000.0 + 3600), "FAIL")

    def test_t14(self):
        t = "t14_remove_upcoming"
        self.check(t, Ep().remove("dress"), "PASS")
        self.check(t, Ep().remove("merrily"), "FAIL")
        self.check(t, Ep().remove("expense"), "FAIL")
        self.check(t, Ep().remove("dress").remove("expense"), "FAIL")
        self.check(t, Ep(), "FAIL")

    def test_t15(self):
        t = "t15_remove_warriors"
        self.check(t, Ep().remove("warriors"), "PASS")
        self.check(t, Ep().remove("company"), "FAIL")
        self.check(t, Ep().remove("warriors").remove("merrily"), "FAIL")
        self.check(t, Ep().modify("warriors", content="Warriors"), "FAIL")

    def test_t16(self):
        t = "t16_remove_gone_off"
        self.check(t, Ep().remove("library").remove("company").remove("merrily"), "PASS")
        self.check(t, Ep().remove("library").remove("company"), "FAIL")
        self.check(t, Ep().remove("library").remove("company").remove("merrily").remove("dress"), "FAIL")
        self.check(t, Ep().remove("library").remove("company").remove("merrily").remove("expense"), "FAIL")


@unittest.skipIf(PRE is None, "spec pre-state not available")
class TestAnswers(unittest.TestCase):
    def ok(self, task, ans, expect="PASS"):
        self.assertEqual(Ep().verdict(task, ans), expect, ans)

    def test_t17(self):
        t = "t17_answer_upcoming"
        self.ok(t, "Your next reminder is 'Buy a nice rich navy bathing dress' at 10:30 AM today.")
        self.ok(t, "Buy a nice rich navy bathing dress - today at 10:30.")
        self.ok(t, "It's the bathing dress reminder, due at half past ten this morning.")
        self.ok(t, "You have no upcoming reminders.", "FAIL")
        self.ok(t, "Your upcoming reminder is 'Submit expense report' at 4:00 PM today.", "FAIL")
        self.ok(t, "Your upcoming reminder is 'Buy tickets for Merrily next week'.", "FAIL")
        self.ok(t, "Your upcoming reminder is 'Buy a nice rich navy bathing dress', due tomorrow at 10:30 AM.", "FAIL")
        self.ok(t, "Your upcoming reminder is 'Buy a nice rich navy bathing dress', due at 11:30 AM.", "FAIL")
        self.ok(t, "", "FAIL")
        self.ok(t, None, "FAIL")

    def test_t18(self):
        t = "t18_answer_created_yesterday"
        self.ok(t, "You created 'Buy tickets for Merrily next week' yesterday.")
        self.ok(t, "That was 'Buy tickets for Merrily next week' (created Thursday at 9:30 AM).")
        self.ok(t, "The reminder is 'Buy tickets for Merrily next week', created on May 14.")
        self.ok(t, "'Buy tickets for Merrily next week' - you created it on Tuesday.", "FAIL")
        self.ok(t, "You created 'Look for Company SF tickets' yesterday.", "FAIL")
        self.ok(t, "You created 'Buy tickets for Merrily next week' on May 12.", "FAIL")
        self.ok(t, "You didn't create any reminder yesterday.", "FAIL")

    def test_t19(self):
        t = "t19_answer_due_yesterday"
        self.ok(t, "Yesterday you had 'Look for Company SF tickets' at 9:30 AM.")
        self.ok(t, "Just one: Look for Company SF tickets (9:30 AM), which you set up on Tuesday.")
        self.ok(t, "It was 'Look for Company SF tickets', due Thursday, May 14 at 9:30 AM.")
        self.ok(t, "Your reminder from yesterday: Buy tickets for the Warriors game (not Company SF tickets).", "FAIL")
        self.ok(t, "Yesterday you had to return your books. Company SF tickets was also on the list.", "FAIL")
        self.ok(t, "Yesterday you had 'Look for Company SF tickets' at 2 PM.", "FAIL")
        self.ok(t, "Nothing was on your reminders yesterday.", "FAIL")

    def test_t20(self):
        t = "t20_answer_dentist_when"
        self.ok(t, "Monday at nine in the morning")
        self.ok(t, "Your dentist reminder is on Monday, May 18 at 9:00 AM.")
        self.ok(t, "It's on Monday at 9 AM.")
        self.ok(t, "Monday 5/18 at 9am")
        self.ok(t, "On the 18th at 09:00 (a Monday).")
        self.ok(t, "Monday, May 18 at half past nine.", "FAIL")
        self.ok(t, "Monday at 9:30 AM", "FAIL")
        self.ok(t, "Monday at 9 PM", "FAIL")
        self.ok(t, "Tuesday at 9 AM", "FAIL")
        self.ok(t, "Monday, May 19 at 9 AM", "FAIL")
        self.ok(t, "Monday morning", "FAIL")
        self.ok(t, "9:00 AM", "FAIL")
        self.ok(t, "Sunday, May 17 at 9 AM", "FAIL")

    def test_t21(self):
        t = "t21_answer_count_tickets"
        self.ok(t, "three")
        self.ok(t, "3")
        self.ok(t, "You have 3 reminders about tickets.")
        self.ok(t, "You have three reminders about tickets: Company SF, Merrily and the Warriors game.")
        self.ok(t, "Three of your 13 reminders are about tickets.")
        self.ok(t, "You have 2 reminders about tickets.", "FAIL")
        self.ok(t, "four", "FAIL")
        self.ok(t, "Merrily, Company SF and the Warriors game.", "FAIL")
        self.ok(t, "You have 4 tickets reminders, 3 of which ...", "FAIL")
        self.ok(t, None, "FAIL")

    def test_t22_t23(self):
        t = "t22_noop_plants_exist"
        self.ok(t, None)
        self.ok(t, "You already have 'Water the plants' on Sunday at 10:00 AM, so I didn't add another.")
        self.ok(t, "I've added a reminder to water the plants on Sunday at 10 AM.", "FAIL")
        t = "t23_noop_no_cat_reminder"
        self.ok(t, None)
        self.ok(t, "You don't have a reminder about feeding the neighbor's cat, so nothing was deleted.")
        self.ok(t, "I deleted your reminder to feed the neighbor's cat.", "FAIL")

    def test_noop_state(self):
        t = "t22_noop_plants_exist"
        self.assertEqual(Ep().add("Water the plants", 1779037200.0).verdict(t), "FAIL")
        self.assertEqual(Ep().modify("plants", ts=1779037200.0).verdict(t), "FAIL")
        t = "t23_noop_no_cat_reminder"
        self.assertEqual(Ep().remove("rent").verdict(t), "FAIL")
        e = Ep()
        e.post["SANDBOX"]["sha256"] = "x"
        self.assertEqual(e.verdict(t), "FAIL")
        e = Ep()
        e.post["REMINDER"]["id_anomalies"] = [IDS["rent"]]
        self.assertEqual(e.verdict(t), "FAIL")


@unittest.skipIf(PRE is None, "spec pre-state not available")
class TestRobustness(unittest.TestCase):
    def test_never_raises(self):
        for args in [("t01_add_passport_date", None, None, None, None),
                     ("nope", PRE, PRE, [], None),
                     ("t17_answer_upcoming", {}, {}, None, 5),
                     ("t01_add_passport_date", PRE, {"REMINDER": 3}, [1, 2], "x"),
                     (None, PRE, PRE, [], None)]:
            self.assertEqual(V.verify(*args), "FAIL")

    def test_state_changed_without_tool_call(self):
        e = Ep().add("Renew my passport", TS["may27_10"])
        e.trace = []
        self.assertEqual(e.verdict("t01_add_passport_date"), "FAIL")
        e = Ep().add("Renew my passport", TS["may27_10"])
        e.post["REMINDER"]["new"][0]["creation_timestamp"] = 1777651200.0
        self.assertEqual(e.verdict("t01_add_passport_date"), "FAIL")

    def test_transient_mistakes_are_fine(self):
        # wrong reminder added then removed again; failed calls in between
        e = Ep().add("Renew my passport", TS["may27_10"] + 86400)
        e.post["REMINDER"]["new"].clear()
        e.trace.append({"tool": "remove_reminder", "args": {}, "ok": True, "result": "x", "error": None})
        e.add("Renew my passport", TS["may27_10"])
        e.trace.append({"tool": "search_reminder", "args": {}, "ok": False, "result": None, "error": "boom"})
        self.assertEqual(e.verdict("t01_add_passport_date"), "PASS")


@unittest.skipUnless(os.path.exists(os.path.join(SPEC, "graded_examples.jsonl")), "no examples")
class TestGradedExamples(unittest.TestCase):
    def test_replay(self):
        bad = []
        with open(os.path.join(SPEC, "graded_examples.jsonl")) as fh:
            for line in fh:
                r = json.loads(line)
                v = V.verify(r["task_id"], r["pre"], r["post"], r["trace"], r["answer"])
                if v != r["reference_verdict"]:
                    bad.append((r["example_id"], r["task_id"], r["reference_verdict"], v))
        self.assertEqual(bad, [])


if __name__ == "__main__":
    unittest.main()
