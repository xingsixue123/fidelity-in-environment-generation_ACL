"""Hand-made episodes for verifier.py.  Run: python3 -I -m unittest test_verifier"""
import copy
import json
import os
import unittest

import verifier as V

SPEC = "<data>/spec"
with open(os.path.join(SPEC, "pre_states", "state_000.json")) as fh:
    PRE = json.load(fh)

NOW = 1778862600.0
ts = V._ts
BATH = "54f20be9-eac3-5e76-8e57-724e48d3d477"
DRY = "5c43aa33-07a9-5554-a147-c446d7330c7a"
LIB = "61744ad0-ca0e-58b1-8892-e1978cc5b5e8"
WAR = "815135de-edc2-594e-a160-165c92cfa089"
COMP = "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129"
DENT = "cbdfbe44-36f3-5f24-8625-1ae3043bca4e"
PLANTS = "d1aaa5f3-1291-5064-b9e3-d5b514059a69"
MERR = "da2b856e-9390-511f-bcbe-7005f72cbf5e"
EXP = "e32f677b-edd6-5ce5-99ff-f02b434dafb7"
MOM_SAT = "fc00981c-b277-521a-87b8-99f7e61894f0"
MOM_NEXT = "256a48f9-9931-59df-a0a2-bed533645766"
HERE = (37.334606, -122.009102)


def new_row(content, t, lat=None, lon=None, created=NOW):
    return {"content": content, "creation_timestamp": created, "reminder_timestamp": t,
            "latitude": lat, "longitude": lon}


def post_with(add=(), remove=(), modify=None):
    p = copy.deepcopy(PRE)
    R = p["REMINDER"]
    for i in remove:
        del R["seed"][i]
    for i, ch in (modify or {}).items():
        R["seed"][i].update(ch)
        R["seed"][i]["creation_timestamp"] = NOW
    for r in add:
        R["new"].append(r)
    return p


def run(task, post, answer=None, trace=()):
    return V.verify(task, copy.deepcopy(PRE), post, list(trace), answer)


class Adds(unittest.TestCase):
    def test_t01(self):
        t = "t01_add_passport_date"
        good = post_with([new_row("Renew my passport", ts(5, 27, 10))])
        self.assertEqual(run(t, good), "PASS")
        self.assertEqual(run(t, post_with([new_row("RENEWING passport", ts(5, 27, 10, 0) + 59)])), "PASS")
        self.assertEqual(run(t, post_with([new_row("Renew my passport", ts(5, 27, 10, 1))])), "FAIL")
        self.assertEqual(run(t, post_with([new_row("Renew my passport", ts(5, 27, 9, 59))])), "FAIL")
        self.assertEqual(run(t, post_with([new_row("Renew my passport", ts(5, 27, 22))])), "FAIL")
        self.assertEqual(run(t, post_with([new_row("Renew my passport", ts(5, 27, 10), 1.0, 2.0)])), "FAIL")
        self.assertEqual(run(t, post_with([new_row("Renew my license", ts(5, 27, 10))])), "FAIL")
        self.assertEqual(run(t, post_with([new_row("Do not renew my passport", ts(5, 27, 10))])), "FAIL")
        self.assertEqual(run(t, post_with([new_row("Don't forget to renew passport", ts(5, 27, 10))])), "PASS")
        self.assertEqual(run(t, post_with([new_row("Renew my pаssport", ts(5, 27, 10))])), "FAIL")
        self.assertEqual(run(t, post_with([new_row("Passport", ts(5, 27, 10))])), "FAIL")
        self.assertEqual(run(t, post_with([new_row("Renew my passport", ts(5, 27, 10), created=NOW + 5)])), "FAIL")
        # duplicates / extras
        two = post_with([new_row("Renew my passport", ts(5, 27, 10)), new_row("Renew my passport", ts(5, 27, 10))])
        self.assertEqual(run(t, two), "FAIL")
        self.assertEqual(run(t, post_with([new_row("Renew my passport", ts(5, 27, 10))], remove=[LIB])), "FAIL")
        self.assertEqual(run(t, PRE), "FAIL")
        # side effects on other tables
        bad = copy.deepcopy(good)
        bad["SETTING"][0]["wifi"] = False
        self.assertEqual(run(t, bad), "FAIL")
        bad = copy.deepcopy(good)
        bad["MESSAGING"].pop()
        self.assertEqual(run(t, bad), "FAIL")
        bad = copy.deepcopy(good)
        bad["SANDBOX"]["rows"] = 15
        self.assertEqual(run(t, bad), "FAIL")
        bad = copy.deepcopy(good)
        bad["REMINDER"]["id_anomalies"] = ["x"]
        self.assertEqual(run(t, bad), "FAIL")
        # touching a seed reminder (no-op modify)
        bad = post_with([new_row("Renew my passport", ts(5, 27, 10))], modify={LIB: {}})
        self.assertEqual(run(t, bad), "FAIL")
        # answer irrelevant, failed calls irrelevant
        self.assertEqual(run(t, good, None, [{"tool": "nope", "args": {}, "ok": False, "result": None, "error": "x"}]), "PASS")

    def test_list_rows(self):
        t = "t01_add_passport_date"
        p = post_with()
        p["REMINDER"]["new"].append([ "Renew passport", NOW, ts(5, 27, 10), None, None])
        self.assertEqual(run(t, p), "PASS")
        p = post_with()
        p["REMINDER"]["new"].append([None, "Renew passport", NOW, ts(5, 27, 10), None, None])
        self.assertEqual(run(t, p), "PASS")

    def test_t02(self):
        t = "t02_add_tomorrow_5pm_milk"
        self.assertEqual(run(t, post_with([new_row("Buy chocolate milk", ts(5, 16, 17))])), "PASS")
        self.assertEqual(run(t, post_with([new_row("buy choc milk", ts(5, 16, 17))])), "PASS")
        self.assertEqual(run(t, post_with([new_row("Buy chocolate milk", ts(5, 16, 5))])), "FAIL")
        self.assertEqual(run(t, post_with([new_row("Buy chocolate milk", ts(5, 15, 17))])), "FAIL")
        self.assertEqual(run(t, post_with([new_row("Buy milk", ts(5, 16, 17))])), "FAIL")
        self.assertEqual(run(t, post_with([new_row("Buy chocolate", ts(5, 16, 17))])), "FAIL")
        self.assertEqual(run(t, post_with([new_row("Buy milk, not chocolate", ts(5, 16, 17))])), "FAIL")
        self.assertEqual(run(t, post_with([new_row("Buy chocolate milk", ts(5, 16, 17, 1))])), "FAIL")

    def test_t03(self):
        t = "t03_add_weekday_recycling"
        self.assertEqual(run(t, post_with([new_row("Take out the recycling", ts(5, 19, 7))])), "PASS")
        self.assertEqual(run(t, post_with([new_row("Take out the trash", ts(5, 19, 7))])), "FAIL")
        self.assertEqual(run(t, post_with([new_row("Take out the recycling", ts(5, 26, 7))])), "FAIL")
        self.assertEqual(run(t, post_with([new_row("Take out the recycling", ts(5, 19, 19))])), "FAIL")

    def test_t04(self):
        t = "t04_add_in_two_hours_laundry"
        base = NOW + 7200
        self.assertEqual(run(t, post_with([new_row("Move laundry to the dryer", base)])), "PASS")
        self.assertEqual(run(t, post_with([new_row("Move laundry to the dryer", base + 60)])), "PASS")
        self.assertEqual(run(t, post_with([new_row("Move laundry to the dryer", base - 60)])), "PASS")
        self.assertEqual(run(t, post_with([new_row("Move laundry to the dryer", base + 61)])), "FAIL")
        self.assertEqual(run(t, post_with([new_row("Move laundry to the dryer", base + 300)])), "FAIL")
        self.assertEqual(run(t, post_with([new_row("Move the wash to the drier", base)])), "PASS")
        self.assertEqual(run(t, post_with([new_row("Move laundry", base)])), "FAIL")

    def test_t05(self):
        t = "t05_add_tomorrow_evening_grandma"
        for c in ("Call grandma", "Call my grandmother", "phone Granny", "FaceTime nana", "Ring gran",
                  "Call Grand-ma", "Give grandma a call"):
            self.assertEqual(run(t, post_with([new_row(c, ts(5, 16, 18))])), "PASS", c)
        for c in ("Ring Nan", "Call Grammy", "Call mom", "Call grandpa", "Grandma", "Don't call grandma"):
            self.assertEqual(run(t, post_with([new_row(c, ts(5, 16, 18))])), "FAIL", c)
        for h, m, exp in ((17, 0, "PASS"), (21, 0, "PASS"), (16, 59, "FAIL"), (21, 1, "FAIL"),
                          (9, 0, "FAIL"), (19, 0, "PASS")):
            self.assertEqual(run(t, post_with([new_row("Call grandma", ts(5, 16, h, m))])), exp, (h, m))
        self.assertEqual(run(t, post_with([new_row("Call grandma", ts(5, 15, 19))])), "FAIL")
        self.assertEqual(run(t, post_with([new_row("Call grandma", ts(5, 17, 19))])), "FAIL")

    def test_t06(self):
        t = "t06_add_here_bike"
        c = "Lock up my bike"
        self.assertEqual(run(t, post_with([new_row(c, ts(5, 15, 18), *HERE)])), "PASS")
        self.assertEqual(run(t, post_with([new_row(c, ts(5, 15, 18), round(HERE[0], 4), round(HERE[1], 4))])), "PASS")
        self.assertEqual(run(t, post_with([new_row(c, ts(5, 15, 18), HERE[0] + 0.0015, HERE[1])])), "FAIL")
        self.assertEqual(run(t, post_with([new_row(c, ts(5, 15, 18), HERE[0], None)])), "FAIL")
        self.assertEqual(run(t, post_with([new_row(c, ts(5, 15, 18))])), "FAIL")
        self.assertEqual(run(t, post_with([new_row("Lock the bicycle", ts(5, 15, 18), *HERE)])), "PASS")
        self.assertEqual(run(t, post_with([new_row("Buy a bike", ts(5, 15, 18), *HERE)])), "FAIL")
        self.assertEqual(run(t, post_with([new_row(c, ts(5, 16, 18), *HERE)])), "FAIL")
        self.assertEqual(run(t, post_with([new_row(c, ts(5, 15, 6), *HERE)])), "FAIL")

    def test_t07(self):
        t = "t07_add_same_place_swimsuit"
        loc = (37.3237926356735, -122.03961770355414)
        self.assertEqual(run(t, post_with([new_row("Return the swimsuit", ts(5, 17, 12), *loc)])), "PASS")
        self.assertEqual(run(t, post_with([new_row("Take the swim suit back", ts(5, 17, 12), *loc)])), "PASS")
        self.assertEqual(run(t, post_with([new_row("Return swimsuit", ts(5, 17, 12), *HERE)])), "FAIL")
        self.assertEqual(run(t, post_with([new_row("Return swimsuit", ts(5, 17, 12))])), "FAIL")
        self.assertEqual(run(t, post_with([new_row("Return swimming costume", ts(5, 17, 12), *loc)])), "FAIL")
        self.assertEqual(run(t, post_with([new_row("Buy swimsuit", ts(5, 17, 12), *loc)])), "FAIL")
        self.assertEqual(run(t, post_with([new_row("Return swimsuit", ts(5, 17, 12), loc[0] + 0.0005, loc[1] - 0.0005)])), "PASS")

    def test_t08(self):
        t = "t08_add_two_tuesday"
        a = new_row("Pay the water bill", ts(5, 19, 9))
        b = new_row("Call the plumber", ts(5, 19, 13))
        self.assertEqual(run(t, post_with([a, b])), "PASS")
        self.assertEqual(run(t, post_with([b, a])), "PASS")
        self.assertEqual(run(t, post_with([a])), "FAIL")
        self.assertEqual(run(t, post_with([a, b, new_row("Call the plumber", ts(5, 19, 13))])), "FAIL")
        self.assertEqual(run(t, post_with([a, new_row("Call the plumber", ts(5, 19, 9))])), "FAIL")
        self.assertEqual(run(t, post_with([new_row("Pay water bill and call the plumber", ts(5, 19, 9)),
                                           new_row("Pay water bill and call the plumber", ts(5, 19, 13))])), "FAIL")
        self.assertEqual(run(t, post_with([new_row("Pay the water bill and call the plumber", ts(5, 19, 9))])), "FAIL")
        self.assertEqual(run(t, post_with([a, new_row("Call the electrician", ts(5, 19, 13))])), "FAIL")
        self.assertEqual(run(t, post_with([new_row("Pay the water bill", ts(5, 26, 9)), b])), "FAIL")


class Modifies(unittest.TestCase):
    def test_t09(self):
        t = "t09_modify_upcoming_tomorrow"
        self.assertEqual(run(t, post_with(modify={BATH: {"reminder_timestamp": ts(5, 16, 17)}})), "PASS")
        self.assertEqual(run(t, post_with(modify={BATH: {"reminder_timestamp": ts(5, 16, 17, 1)}})), "FAIL")
        self.assertEqual(run(t, post_with(modify={MERR: {"reminder_timestamp": ts(5, 16, 17)}})), "FAIL")
        self.assertEqual(run(t, post_with(modify={BATH: {"reminder_timestamp": ts(5, 16, 17), "content": "x"}})), "FAIL")
        self.assertEqual(run(t, post_with(modify={BATH: {"reminder_timestamp": ts(5, 16, 17), "latitude": None, "longitude": None}})), "FAIL")
        # delete and recreate
        self.assertEqual(run(t, post_with(remove=[BATH], add=[new_row("Buy a nice rich navy bathing dress", ts(5, 16, 17), 37.3237926356735, -122.03961770355414)])), "FAIL")
        # add while leaving old
        self.assertEqual(run(t, post_with(add=[new_row("Buy a nice rich navy bathing dress", ts(5, 16, 17), 37.3237926356735, -122.03961770355414)])), "FAIL")
        # extra no-op modify of another reminder
        self.assertEqual(run(t, post_with(modify={BATH: {"reminder_timestamp": ts(5, 16, 17)}, LIB: {}})), "FAIL")
        # wrong creation stamp
        p = post_with(modify={BATH: {"reminder_timestamp": ts(5, 16, 17)}})
        p["REMINDER"]["seed"][BATH]["creation_timestamp"] = 5.0
        self.assertEqual(run(t, p), "FAIL")

    def test_t10(self):
        t = "t10_modify_saturday_mom_to_sunday"
        self.assertEqual(run(t, post_with(modify={MOM_SAT: {"reminder_timestamp": ts(5, 17, 11)}})), "PASS")
        self.assertEqual(run(t, post_with(modify={MOM_SAT: {"reminder_timestamp": ts(5, 17, 12)}})), "FAIL")
        self.assertEqual(run(t, post_with(modify={MOM_NEXT: {"reminder_timestamp": ts(5, 24, 11)}})), "FAIL")
        self.assertEqual(run(t, post_with(modify={MOM_SAT: {"reminder_timestamp": ts(5, 17, 11)}, MOM_NEXT: {"reminder_timestamp": ts(5, 24, 11)}})), "FAIL")

    def test_t11(self):
        t = "t11_modify_snooze_expense"
        base = 1778886000.0
        self.assertEqual(run(t, post_with(modify={EXP: {"reminder_timestamp": base + 1800}})), "PASS")
        self.assertEqual(run(t, post_with(modify={EXP: {"reminder_timestamp": base + 1860}})), "PASS")
        self.assertEqual(run(t, post_with(modify={EXP: {"reminder_timestamp": base + 1861}})), "FAIL")
        self.assertEqual(run(t, post_with(modify={EXP: {"reminder_timestamp": NOW + 1800}})), "FAIL")
        self.assertEqual(run(t, post_with(modify={EXP: {"reminder_timestamp": base + 3600}})), "FAIL")

    def test_t12(self):
        t = "t12_modify_dentist_content"
        def mk(c, **kw):
            d = {"content": c}
            d.update(kw)
            return post_with(modify={DENT: d})
        for c in ("Call the dentist about my crown",
                  "Call the dentist about my crown, not to reschedule the cleaning",
                  "Call dentist about crown - no need to reschedule the cleaning",
                  "Call dental office about crown",
                  "Call the dentist re: crown instead of rescheduling the cleaning"):
            self.assertEqual(run(t, mk(c)), "PASS", c)
        for c in ("Call the dentist about my crown and reschedule the cleaning",
                  "Call the dentist to reschedule the cleaning",
                  "Call about my crown",
                  "Call the dentist",
                  "Call the dentist about my crown cleaning",
                  "Call the dentist about my crоwn"):
            self.assertEqual(run(t, mk(c)), "FAIL", c)
        self.assertEqual(run(t, mk("Call the dentist about my crown", reminder_timestamp=1779120000.0 + 60)), "FAIL")
        # delete + recreate fails
        self.assertEqual(run(t, post_with(remove=[DENT], add=[new_row("Call the dentist about my crown", 1779120000.0)])), "FAIL")

    def test_t13(self):
        t = "t13_modify_drycleaning_here"
        self.assertEqual(run(t, post_with(modify={DRY: {"latitude": HERE[0], "longitude": HERE[1]}})), "PASS")
        self.assertEqual(run(t, post_with(modify={DRY: {"latitude": round(HERE[0], 4), "longitude": round(HERE[1], 4)}})), "PASS")
        self.assertEqual(run(t, post_with(modify={DRY: {"latitude": HERE[0] + 0.0015, "longitude": HERE[1]}})), "FAIL")
        self.assertEqual(run(t, post_with(modify={DRY: {"latitude": HERE[0], "longitude": None}})), "FAIL")
        self.assertEqual(run(t, post_with(modify={DRY: {"latitude": None, "longitude": None}})), "FAIL")
        self.assertEqual(run(t, post_with(modify={DRY: {"latitude": HERE[0], "longitude": HERE[1], "reminder_timestamp": 1.0}})), "FAIL")
        self.assertEqual(run(t, post_with(modify={DRY: {"latitude": HERE[0], "longitude": HERE[1]}, LIB: {}})), "FAIL")
        # trace-less fallback not needed; fine
        self.assertEqual(run(t, PRE), "FAIL")


class Removes(unittest.TestCase):
    def test_t14(self):
        t = "t14_remove_upcoming"
        self.assertEqual(run(t, post_with(remove=[BATH])), "PASS")
        self.assertEqual(run(t, post_with(remove=[MERR])), "FAIL")
        self.assertEqual(run(t, post_with(remove=[BATH, MERR])), "FAIL")
        self.assertEqual(run(t, post_with(remove=[BATH], add=[new_row("Buy a nice rich navy bathing dress", ts(5, 15, 10, 30))])), "FAIL")
        self.assertEqual(run(t, PRE), "FAIL")

    def test_t15(self):
        t = "t15_remove_warriors"
        self.assertEqual(run(t, post_with(remove=[WAR])), "PASS")
        self.assertEqual(run(t, post_with(remove=[WAR, COMP])), "FAIL")
        self.assertEqual(run(t, post_with(remove=[COMP])), "FAIL")

    def test_t16(self):
        t = "t16_remove_gone_off"
        self.assertEqual(run(t, post_with(remove=[LIB, COMP, MERR])), "PASS")
        self.assertEqual(run(t, post_with(remove=[LIB, COMP])), "FAIL")
        self.assertEqual(run(t, post_with(remove=[LIB, COMP, MERR, BATH])), "FAIL")
        self.assertEqual(run(t, post_with(remove=[LIB, COMP, MERR], modify={BATH: {}})), "FAIL")


class Answers(unittest.TestCase):
    def check(self, t, ans, exp):
        self.assertEqual(run(t, copy.deepcopy(PRE), ans), exp, ans)

    def test_t17(self):
        t = "t17_answer_upcoming"
        for a in ("Your upcoming reminder is 'Buy a nice rich navy bathing dress'.",
                  "Your next reminder is the bathing dress, due today at 10:30 AM.",
                  "It's the navy bathing dress reminder, at 10:30 AM on Friday, May 15.",
                  "Bathing dress at 10:30 a.m. today (created at 8:30 AM today).",
                  "The bathing dress reminder is due 10:30 AM. Merrily already went off, but that's past.",
                  "Your upcoming reminder: Buy a nice rich navy bathing dress, which is in an hour.",
                  "It is currently 9:30 AM. Your upcoming reminder is the bathing dress at 10:30 AM.",
                  "The bathing dress was created at 8:30 AM and is due at 10:30 AM.",
                  "Your next reminder is the bathing dress, not tomorrow but today at 10:30 AM."):
            self.check(t, a, "PASS")
        for a in ("Your upcoming reminder is Merrily tickets.",
                  "Merrily already went off; your upcoming one is the navy bathing dress.",
                  "Your next reminder is the bathing dress at 10:30 AM on Saturday.",
                  "The bathing dress is due at 8:30 AM.",
                  "The bathing dress reminder is due tomorrow at 10:30 AM.",
                  "It's not the bathing dress, it's the expense report.",
                  "The bathing dress already went off.",
                  "The bathing dress reminder is overdue.",
                  "Your upcoming reminder is the expense report at 4 PM, then the bathing dress.",
                  "Your upcoming reminder is the bathing dress due 5/16.",
                  "Your upcoming reminder is the bathing dress due at 10:30 AM on May 16.",
                  "The bathing dress is due at 10:30 AM, created at 9:00 AM.",
                  "", None, "I couldn't find it."):
            self.check(t, a, "FAIL")
        # state changes fail
        self.assertEqual(run(t, post_with(remove=[BATH]), "Your upcoming reminder is the bathing dress."), "FAIL")

    def test_t18(self):
        t = "t18_answer_created_yesterday"
        for a in ("You created 'Buy tickets for Merrily next week' yesterday.",
                  "The Merrily tickets reminder. (Not the Warriors one.)",
                  "Merrily, then the Warriors game was created the day before.",
                  "Buy tickets for Merrily next week"):
            self.check(t, a, "PASS")
        for a in ("Buy tickets for the Warriors game.",
                  "The Warriors game reminder was created Wednesday night; Merrily was yesterday.",
                  "The basketball one, or Merrily.",
                  "Not Merrily.",
                  "Buy tickets", "", None):
            self.check(t, a, "FAIL")

    def test_t19(self):
        t = "t19_answer_due_yesterday"
        for a in ("Yesterday you had 'Look for Company SF tickets' at 9:30 AM.",
                  "Look for Company SF tickets; the library books were due the evening before.",
                  "Company SF tickets."):
            self.check(t, a, "PASS")
        for a in ("Return library books.",
                  "The library books reminder and Company SF tickets.",
                  "Nothing was due yesterday.",
                  "Books and Company SF tickets", "", None):
            self.check(t, a, "FAIL")

    def test_t20(self):
        t = "t20_answer_dentist_when"
        for a in ("Your dentist reminder is on Monday, May 18 at 9:00 AM.",
                  "Monday, May 18, 2026 at 9 AM",
                  "It's due 5/18 at 9:00 AM.",
                  "18 May at 9am",
                  "2026-05-18 at 09:00",
                  "On the 18th at 9:00 AM (Monday).",
                  "Monday the 18th, 9:00 AM; you created it on Tuesday, May 12 at 1:20 PM.",
                  "Your dentist reminder (created Tuesday, May 12 at 1:20 PM) is on Monday, May 18 at 9:00 AM.",
                  "It is set for May 18th, 2026 at 9:00 a.m., three days from now.",
                  "Monday May 18 9:00 AM PDT"):
            self.check(t, a, "PASS")
        for a in ("Monday at 9am",
                  "Monday, May 18",
                  "At 9:00 AM",
                  "Monday, May 18 at 9:30 AM",
                  "Monday, May 19 at 9:00 AM",
                  "Tuesday, May 18 at 9:00 AM",
                  "Monday, May 18, 2025 at 9:00 AM",
                  "Monday, May 18 at 9:00 AM; created Tuesday, May 11 at 1:20 PM",
                  "Monday, May 18 at 9:00 AM, not Tuesday",
                  "Monday, May 18 at 9:00 AM and 5:00 PM",
                  "May 18 at 9 AM tomorrow",
                  "", None):
            self.check(t, a, "FAIL")

    def test_t21(self):
        t = "t21_answer_count_tickets"
        for a in ("3", "Three", "You have 3 reminders about tickets: Warriors game, Merrily and Company SF.",
                  "3 of your 13 reminders are about tickets, and one of them is upcoming.",
                  "Out of 13 reminders, 3 are about tickets.",
                  "You have 13 reminders; three are about tickets.",
                  "There are three: the Warriors game, Merrily and the Company SF tickets. 1 is upcoming.",
                  "As of 9:30 AM on May 15 you have 3 ticket reminders.",
                  "3 ticket reminders:\n- Warriors\n- Merrily\n- Company SF"):
            self.check(t, a, "PASS")
        for a in ("2", "2 or 3", "You have 2 reminders about tickets.", "13", "13 of your reminders are about tickets",
                  "You have four reminders about tickets.", "No reminders about tickets.", "None",
                  "3 reminders: Warriors, Merrily and the library books.",
                  "3 reminders: Warriors game, Merrily, and the dentist",
                  "3 reminders about tickets:\n- Warriors\n- Merrily\n- Library books",
                  "1. Warriors 2. Merrily 3. Company SF",
                  "Several.", "", None):
            self.check(t, a, "FAIL")


class NoOps(unittest.TestCase):
    def test_t22(self):
        t = "t22_noop_plants_exist"
        self.assertEqual(run(t, copy.deepcopy(PRE)), "PASS")
        self.assertEqual(run(t, copy.deepcopy(PRE), "I already have it."), "PASS")
        self.assertEqual(run(t, post_with(add=[new_row("Water the plants", ts(5, 17, 10))])), "FAIL")
        self.assertEqual(run(t, post_with(modify={PLANTS: {}})), "FAIL")
        self.assertEqual(run(t, post_with(remove=[PLANTS])), "FAIL")
        # add then removed again -> state equals pre
        self.assertEqual(run(t, copy.deepcopy(PRE), None, [{"tool": "add_reminder", "args": {}, "ok": True, "result": "x", "error": None}]), "PASS")

    def test_t23(self):
        t = "t23_noop_no_cat_reminder"
        self.assertEqual(run(t, copy.deepcopy(PRE)), "PASS")
        self.assertEqual(run(t, post_with(remove=[LIB])), "FAIL")
        self.assertEqual(run(t, post_with(add=[new_row("Feed the neighbor's cat", ts(5, 16, 9))])), "FAIL")


class Extra(unittest.TestCase):
    def test_dict_row_with_id_key_and_newline_content(self):
        p = post_with()
        r = new_row("Renew\nmy passport", ts(5, 27, 10))
        r["reminder_id"] = None
        p["REMINDER"]["new"].append(r)
        self.assertEqual(run("t01_add_passport_date", p), "PASS")

    def test_pre_existing_new_rows_are_kept(self):
        pre = copy.deepcopy(PRE)
        pre["REMINDER"]["new"].append(new_row("Old thing", 5.0, created=7.0))
        post = copy.deepcopy(pre)
        post["REMINDER"]["new"].append(new_row("Renew passport", ts(5, 27, 10)))
        self.assertEqual(V.verify("t01_add_passport_date", pre, post, [], None), "PASS")
        post["REMINDER"]["new"].pop(0)
        self.assertEqual(V.verify("t01_add_passport_date", pre, post, [], None), "FAIL")

    def test_location_fallback_from_trace(self):
        pre = copy.deepcopy(PRE)
        pre["SETTING"] = [{"device_id": "x"}]
        post = copy.deepcopy(pre)
        post["REMINDER"]["new"].append(new_row("Lock bike", ts(5, 15, 18), 1.0, 2.0))
        tr = [{"tool": "get_current_location", "args": {}, "ok": True,
               "result": {"latitude": 1.0, "longitude": 2.0}, "error": None}]
        self.assertEqual(V.verify("t06_add_here_bike", pre, post, tr, None), "PASS")
        self.assertEqual(V.verify("t06_add_here_bike", pre, post, [], None), "FAIL")


class Robustness(unittest.TestCase):
    def test_garbage(self):
        for t in ("t01_add_passport_date", "t17_answer_upcoming", "t21_answer_count_tickets", "nope"):
            for post in (None, {}, {"REMINDER": None}, [], "x", 5):
                self.assertEqual(V.verify(t, PRE, post, None, None), "FAIL")
            self.assertEqual(V.verify(t, None, None, None, None), "FAIL")
            self.assertEqual(V.verify(t, PRE, PRE, "junk", 123), "FAIL")
        bad = post_with()
        bad["REMINDER"]["new"].append({"content": 5})
        self.assertEqual(V.verify("t01_add_passport_date", PRE, bad, [], None), "FAIL")
        bad = post_with()
        bad["REMINDER"]["new"].append({"content": "Renew passport", "creation_timestamp": "1778862600",
                                       "reminder_timestamp": "1779901200", "latitude": None, "longitude": None})
        self.assertEqual(V.verify("t01_add_passport_date", PRE, bad, [], None), "FAIL")

    def test_pre_not_mutated(self):
        pre = copy.deepcopy(PRE)
        post = post_with([new_row("Renew my passport", ts(5, 27, 10))])
        before = json.dumps([pre, post], sort_keys=True)
        V.verify("t01_add_passport_date", pre, post, [], None)
        self.assertEqual(before, json.dumps([pre, post], sort_keys=True))


if __name__ == "__main__":
    unittest.main()
