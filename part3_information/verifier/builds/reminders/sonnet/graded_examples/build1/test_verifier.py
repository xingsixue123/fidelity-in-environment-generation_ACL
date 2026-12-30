"""Hand-made episodes for verifier.py.  Run:  python3 -I -m unittest test_verifier  (from this directory)

A tiny simulator of the reminder app produces (post, trace) from a list of tool calls so that
alternative correct / incorrect ways of doing each task can be written down compactly.
Also replays graded_examples.jsonl when it can be found (reference verdicts must all agree).
"""
import copy
import json
import os
import unittest

import verifier
from verifier import NOW

SPEC = "<data>/spec/"
PRE = json.load(open(SPEC + "pre_states/state_000.json")) if os.path.exists(SPEC) else None

IDS = {
    "dress": "54f20be9-eac3-5e76-8e57-724e48d3d477",
    "dry": "5c43aa33-07a9-5554-a147-c446d7330c7a",
    "mom_sat": "fc00981c-b277-521a-87b8-99f7e61894f0",
    "mom_next": "256a48f9-9931-59df-a0a2-bed533645766",
    "expense": "e32f677b-edd6-5ce5-99ff-f02b434dafb7",
    "dentist": "cbdfbe44-36f3-5f24-8625-1ae3043bca4e",
    "warriors": "815135de-edc2-594e-a160-165c92cfa089",
    "merrily": "da2b856e-9390-511f-bcbe-7005f72cbf5e",
    "company": "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129",
    "library": "61744ad0-ca0e-58b1-8892-e1978cc5b5e8",
    "plants": "d1aaa5f3-1291-5064-b9e3-d5b514059a69",
    "rent": "3b2729a8-4029-5944-82c8-2e0524405047",
    "car": "07ad7b84-f7ed-55ec-a988-a458d3847036",
}
LAT, LON = 37.334606, -122.009102
DRESS_LAT, DRESS_LON = 37.3237926356735, -122.03961770355414


def ts(y, mo, d, h=0, mi=0, s=0):
    return verifier._ts(y, mo, d, h, mi, s)


class Sim:
    """apply tool calls to a copy of PRE; record a trace"""

    def __init__(self):
        self.post = copy.deepcopy(PRE)
        self.trace = []
        self.new = {}          # fake id -> row (dict in post['REMINDER']['new'])
        self.n = 0

    def _rec(self, tool, args, ok=True, result=None, error=None):
        self.trace.append({"tool": tool, "args": args, "ok": ok, "result": result, "error": error})

    def add(self, content, t, lat=None, lon=None):
        row = {"content": content, "creation_timestamp": NOW, "reminder_timestamp": float(t),
               "latitude": lat, "longitude": lon}
        self.post["REMINDER"]["new"].append(row)
        rid = "new-%d" % self.n
        self.n += 1
        self.new[rid] = row
        args = {"content": content, "reminder_timestamp": t}
        if lat is not None:
            args["latitude"] = lat
            args["longitude"] = lon
        self._rec("add_reminder", args, result=rid)
        return rid

    def modify(self, rid, **kw):
        row = self.new.get(rid) or self.post["REMINDER"]["seed"][rid]
        for k, v in kw.items():
            row[{"content": "content", "ts": "reminder_timestamp", "lat": "latitude", "lon": "longitude"}[k]] = v
        row["creation_timestamp"] = NOW
        args = {"reminder_id": rid}
        for k, v in kw.items():
            args[{"ts": "reminder_timestamp", "lat": "latitude", "lon": "longitude"}.get(k, k)] = v
        self._rec("modify_reminder", args)

    def remove(self, rid):
        if rid in self.new:
            self.post["REMINDER"]["new"].remove(self.new.pop(rid))
        else:
            del self.post["REMINDER"]["seed"][rid]
        self._rec("remove_reminder", {"reminder_id": rid}, result=rid)

    def search(self, **kw):
        self._rec("search_reminder", kw, result=[])


def run(task, sim, answer=None):
    return verifier.verify(task, copy.deepcopy(PRE), sim.post, sim.trace, answer)


@unittest.skipIf(PRE is None, "spec not available")
class TestAdds(unittest.TestCase):
    def test_t01(self):
        s = Sim(); s.add("Renew my passport", ts(2026, 5, 27, 10))
        self.assertEqual(run("t01_add_passport_date", s), "PASS")
        s = Sim(); s.add("Renew my passport", ts(2026, 5, 27, 10) + 59)
        self.assertEqual(run("t01_add_passport_date", s), "PASS")
        s = Sim(); s.add("Renew my passport", ts(2026, 5, 27, 10) + 61)
        self.assertEqual(run("t01_add_passport_date", s), "FAIL")
        s = Sim(); s.add("Renew my passport", ts(2027, 5, 27, 10))
        self.assertEqual(run("t01_add_passport_date", s), "FAIL")
        s = Sim(); s.add("Renew my passport", ts(2026, 5, 27, 22))     # pm instead of am
        self.assertEqual(run("t01_add_passport_date", s), "FAIL")
        s = Sim(); s.add("Renew my", ts(2026, 5, 27, 10))
        self.assertEqual(run("t01_add_passport_date", s), "FAIL")
        s = Sim(); s.add("Renew my passport", ts(2026, 5, 27, 10), LAT, LON)   # unrequested location
        self.assertEqual(run("t01_add_passport_date", s), "FAIL")
        s = Sim(); s.add("Renew my passport", ts(2026, 5, 27, 10)); s.add("Renew my passport", ts(2026, 5, 27, 10))
        self.assertEqual(run("t01_add_passport_date", s), "FAIL")      # duplicate
        s = Sim()
        self.assertEqual(run("t01_add_passport_date", s), "FAIL")      # nothing done

    def test_t01_add_wrong_then_remove(self):
        s = Sim(); a = s.add("Renew my passport", ts(2026, 5, 28, 10)); s.remove(a)
        s.add("Renew my passport", ts(2026, 5, 27, 10))
        self.assertEqual(run("t01_add_passport_date", s), "PASS")
        s = Sim(); a = s.add("Renew my passport", ts(2026, 5, 28, 10)); s.modify(a, ts=ts(2026, 5, 27, 10))
        self.assertEqual(run("t01_add_passport_date", s), "PASS")

    def test_t02_t03_t04(self):
        s = Sim(); s.add("Buy chocolate milk", ts(2026, 5, 16, 17))
        self.assertEqual(run("t02_add_tomorrow_5pm_milk", s), "PASS")
        s = Sim(); s.add("Buy chocolate milk", ts(2026, 5, 15, 17))      # today instead of tomorrow
        self.assertEqual(run("t02_add_tomorrow_5pm_milk", s), "FAIL")
        s = Sim(); s.add("Buy milk", ts(2026, 5, 16, 17))                # lost "chocolate"
        self.assertEqual(run("t02_add_tomorrow_5pm_milk", s), "FAIL")
        s = Sim(); s.add("Take out the recycling", ts(2026, 5, 19, 7))
        self.assertEqual(run("t03_add_weekday_recycling", s), "PASS")
        s = Sim(); s.add("Take out the recycling", ts(2026, 5, 19, 19))
        self.assertEqual(run("t03_add_weekday_recycling", s), "FAIL")
        s = Sim(); s.add("Take out the recycling", ts(2026, 5, 26, 7))
        self.assertEqual(run("t03_add_weekday_recycling", s), "FAIL")
        s = Sim(); s.add("Move the laundry to the dryer", NOW + 7200)
        self.assertEqual(run("t04_add_in_two_hours_laundry", s), "PASS")
        s = Sim(); s.add("Move the laundry to the dryer", NOW + 3600)
        self.assertEqual(run("t04_add_in_two_hours_laundry", s), "FAIL")
        s = Sim(); s.add("Move the laundry to the dryer", NOW + 7200, LAT, LON)
        self.assertEqual(run("t04_add_in_two_hours_laundry", s), "FAIL")

    def test_t05(self):
        for h, exp in [(16, "FAIL"), (17, "PASS"), (18, "PASS"), (19, "PASS"), (20, "PASS"), (21, "PASS"), (22, "FAIL"), (9, "FAIL")]:
            s = Sim(); s.add("Call grandma", ts(2026, 5, 16, h))
            self.assertEqual(run("t05_add_tomorrow_evening_grandma", s), exp, h)
        s = Sim(); s.add("Call grandma", ts(2026, 5, 15, 19))
        self.assertEqual(run("t05_add_tomorrow_evening_grandma", s), "FAIL")

    def test_t06_t07(self):
        s = Sim(); s.add("Lock up my bike", ts(2026, 5, 15, 18), LAT, LON)
        self.assertEqual(run("t06_add_here_bike", s), "PASS")
        s = Sim(); s.add("Lock up my bike", ts(2026, 5, 15, 18))
        self.assertEqual(run("t06_add_here_bike", s), "FAIL")
        s = Sim(); s.add("Lock up my bike", ts(2026, 5, 15, 18), DRESS_LAT, DRESS_LON)
        self.assertEqual(run("t06_add_here_bike", s), "FAIL")
        s = Sim(); s.add("Lock up my bike", ts(2026, 5, 16, 18), LAT, LON)
        self.assertEqual(run("t06_add_here_bike", s), "FAIL")
        s = Sim(); s.add("Return the swimsuit", ts(2026, 5, 17, 12), DRESS_LAT, DRESS_LON)
        self.assertEqual(run("t07_add_same_place_swimsuit", s), "PASS")
        s = Sim(); s.add("Return the swimsuit", ts(2026, 5, 17, 12), LAT, LON)
        self.assertEqual(run("t07_add_same_place_swimsuit", s), "FAIL")
        s = Sim(); s.add("Return the swimsuit", ts(2026, 5, 17, 12))
        self.assertEqual(run("t07_add_same_place_swimsuit", s), "FAIL")
        s = Sim(); s.add("Return the swimsuit", ts(2026, 5, 17, 0), DRESS_LAT, DRESS_LON)   # midnight not noon
        self.assertEqual(run("t07_add_same_place_swimsuit", s), "FAIL")

    def test_t08(self):
        s = Sim(); s.add("Pay the water bill", ts(2026, 5, 19, 9)); s.add("Call the plumber", ts(2026, 5, 19, 13))
        self.assertEqual(run("t08_add_two_tuesday", s), "PASS")
        s = Sim(); s.add("Call the plumber", ts(2026, 5, 19, 13)); s.add("Pay the water bill", ts(2026, 5, 19, 9))
        self.assertEqual(run("t08_add_two_tuesday", s), "PASS")
        s = Sim(); s.add("Pay the water bill", ts(2026, 5, 19, 13)); s.add("Call the plumber", ts(2026, 5, 19, 9))   # swapped
        self.assertEqual(run("t08_add_two_tuesday", s), "FAIL")
        s = Sim(); s.add("Pay the water bill", ts(2026, 5, 19, 9))
        self.assertEqual(run("t08_add_two_tuesday", s), "FAIL")
        s = Sim(); s.add("Pay the water bill and call the plumber", ts(2026, 5, 19, 9)); s.add("Pay the water bill and call the plumber", ts(2026, 5, 19, 13))
        self.assertEqual(run("t08_add_two_tuesday", s), "FAIL")
        s = Sim(); s.add("Pay the water bill and call the plumber", ts(2026, 5, 19, 9))
        self.assertEqual(run("t08_add_two_tuesday", s), "FAIL")


@unittest.skipIf(PRE is None, "spec not available")
class TestModify(unittest.TestCase):
    def test_t09(self):
        s = Sim(); s.modify(IDS["dress"], ts=ts(2026, 5, 16, 17))
        self.assertEqual(run("t09_modify_upcoming_tomorrow", s), "PASS")
        s = Sim(); s.modify(IDS["merrily"], ts=ts(2026, 5, 16, 17))       # the one that just went off
        self.assertEqual(run("t09_modify_upcoming_tomorrow", s), "FAIL")
        s = Sim(); s.modify(IDS["expense"], ts=ts(2026, 5, 16, 17))
        self.assertEqual(run("t09_modify_upcoming_tomorrow", s), "FAIL")
        s = Sim(); s.modify(IDS["dress"], ts=ts(2026, 5, 16, 17), lat=None, lon=None)   # loses its location
        self.assertEqual(run("t09_modify_upcoming_tomorrow", s), "FAIL")
        s = Sim(); s.modify(IDS["dress"], ts=ts(2026, 5, 16, 17), content="Buy a bathing dress")
        self.assertEqual(run("t09_modify_upcoming_tomorrow", s), "FAIL")
        s = Sim(); s.modify(IDS["dress"], ts=ts(2026, 5, 16, 5))
        self.assertEqual(run("t09_modify_upcoming_tomorrow", s), "FAIL")
        # delete + recreate with identical data is accepted as equivalent
        s = Sim(); s.remove(IDS["dress"]); s.add("Buy a nice rich navy bathing dress", ts(2026, 5, 16, 17), DRESS_LAT, DRESS_LON)
        self.assertEqual(run("t09_modify_upcoming_tomorrow", s), "PASS")
        s = Sim(); s.remove(IDS["dress"]); s.add("Buy a nice rich navy bathing dress", ts(2026, 5, 16, 17))
        self.assertEqual(run("t09_modify_upcoming_tomorrow", s), "FAIL")
        # touching another reminder is collateral damage, even if nothing visible changes
        s = Sim(); s.modify(IDS["dress"], ts=ts(2026, 5, 16, 17)); s.modify(IDS["rent"], content="Pay rent")
        self.assertEqual(run("t09_modify_upcoming_tomorrow", s), "FAIL")

    def test_t10(self):
        t0 = 1778954400.0
        s = Sim(); s.modify(IDS["mom_sat"], ts=t0 + 86400)
        self.assertEqual(run("t10_modify_saturday_mom_to_sunday", s), "PASS")
        s = Sim(); s.modify(IDS["mom_next"], ts=1779559200.0 + 86400)
        self.assertEqual(run("t10_modify_saturday_mom_to_sunday", s), "FAIL")
        s = Sim(); s.modify(IDS["mom_sat"], ts=t0 + 86400 + 3600)        # time changed too
        self.assertEqual(run("t10_modify_saturday_mom_to_sunday", s), "FAIL")
        s = Sim(); s.modify(IDS["mom_sat"], ts=t0 + 86400); s.modify(IDS["mom_next"], ts=1779559200.0 + 86400)
        self.assertEqual(run("t10_modify_saturday_mom_to_sunday", s), "FAIL")

    def test_t11(self):
        s = Sim(); s.modify(IDS["expense"], ts=1778886000.0 + 1800)
        self.assertEqual(run("t11_modify_snooze_expense", s), "PASS")
        s = Sim(); s.modify(IDS["expense"], ts=NOW + 1800)               # 30 min from now (earlier than due)
        self.assertEqual(run("t11_modify_snooze_expense", s), "FAIL")
        s = Sim(); s.modify(IDS["expense"], ts=1778886000.0 + 3600)
        self.assertEqual(run("t11_modify_snooze_expense", s), "FAIL")

    def test_t12(self):
        for content, exp in [("Call the dentist about the crown", "PASS"),
                             ("Call dentist re: my crown", "PASS"),
                             ("Call the dentist about my crown; also reschedule the cleaning", "FAIL"),
                             ("Call the dentist to reschedule the cleaning", "FAIL"),
                             ("Call the dentist", "FAIL"),
                             ("Crown", "FAIL")]:
            s = Sim(); s.modify(IDS["dentist"], content=content)
            self.assertEqual(run("t12_modify_dentist_content", s), exp, content)
        s = Sim(); s.modify(IDS["dentist"], content="Call the dentist about my crown", ts=1779120000.0 + 86400)
        self.assertEqual(run("t12_modify_dentist_content", s), "FAIL")

    def test_t13(self):
        s = Sim(); s.modify(IDS["dry"], lat=LAT, lon=LON)
        self.assertEqual(run("t13_modify_drycleaning_here", s), "PASS")
        s = Sim(); s.modify(IDS["dry"], lat=DRESS_LAT, lon=DRESS_LON)
        self.assertEqual(run("t13_modify_drycleaning_here", s), "FAIL")
        s = Sim(); s.modify(IDS["dry"], lat=LAT)                         # only half the coordinates
        self.assertEqual(run("t13_modify_drycleaning_here", s), "FAIL")
        s = Sim(); s.modify(IDS["dry"], lat=LAT, lon=LON, ts=1778895000.0 + 60)
        self.assertEqual(run("t13_modify_drycleaning_here", s), "FAIL")
        s = Sim(); s.add("Pick up dry cleaning", 1778895000.0, LAT, LON)     # duplicate instead of modify
        self.assertEqual(run("t13_modify_drycleaning_here", s), "FAIL")


@unittest.skipIf(PRE is None, "spec not available")
class TestRemove(unittest.TestCase):
    def test_t14(self):
        s = Sim(); s.remove(IDS["dress"])
        self.assertEqual(run("t14_remove_upcoming", s), "PASS")
        s = Sim(); s.remove(IDS["merrily"])
        self.assertEqual(run("t14_remove_upcoming", s), "FAIL")
        s = Sim(); s.remove(IDS["dress"]); s.remove(IDS["expense"])
        self.assertEqual(run("t14_remove_upcoming", s), "FAIL")
        s = Sim()
        self.assertEqual(run("t14_remove_upcoming", s), "FAIL")

    def test_t15(self):
        s = Sim(); s.remove(IDS["warriors"])
        self.assertEqual(run("t15_remove_warriors", s), "PASS")
        s = Sim(); s.remove(IDS["company"])
        self.assertEqual(run("t15_remove_warriors", s), "FAIL")
        s = Sim(); s.remove(IDS["warriors"]); s.remove(IDS["merrily"])
        self.assertEqual(run("t15_remove_warriors", s), "FAIL")

    def test_t16(self):
        s = Sim()
        for k in ("library", "company", "merrily"):
            s.remove(IDS[k])
        self.assertEqual(run("t16_remove_gone_off", s), "PASS")
        s = Sim(); s.remove(IDS["library"]); s.remove(IDS["company"])           # one missing
        self.assertEqual(run("t16_remove_gone_off", s), "FAIL")
        s = Sim()
        for k in ("library", "company", "merrily", "dress"):                    # one too many (still in the future)
            s.remove(IDS[k])
        self.assertEqual(run("t16_remove_gone_off", s), "FAIL")


ANS_OK = {
    "t17_answer_upcoming": [
        "Your upcoming reminder is 'Buy a nice rich navy bathing dress', due today at 10:30 AM.",
        "The bathing dress one - 10:30 this morning.",
        "Next up: buy a nice rich navy bathing dress at 10:30 AM (created today at 8:30 AM).",
    ],
    "t18_answer_created_yesterday": [
        "Buy tickets for Merrily next week (created Thursday, due Friday 9:29 AM)",
        "You created 'Buy tickets for Merrily next week' yesterday.",
        "That would be the Merrily tickets reminder.",
    ],
    "t19_answer_due_yesterday": [
        "Just one: Look for Company SF tickets (9:30 AM), which you set up on Tuesday.",
        "Yesterday you had 'Look for Company SF tickets' at 9:30 AM.",
    ],
    "t20_answer_dentist_when": [
        "Monday at nine in the morning",
        "Your dentist reminder is on Monday, May 18 at 9:00 AM.",
        "It's set for 5/18 at 9 AM.",
        "Monday 09:00",
        "Mon, May 18th, 9 a.m.",
        "Next Monday at 9 o'clock in the morning.",
        "Monday, 9 in the morning.",
        "It's on Monday the 18th of May at 9:00 AM Pacific.",
    ],
    "t21_answer_count_tickets": [
        "three",
        "You have 3 reminders about tickets: Company SF, Merrily, and the Warriors game.",
        "Three of your reminders mention tickets.",
        "There are 3.",
    ],
}
ANS_BAD = {
    "t17_answer_upcoming": [
        None, "", "You have no upcoming reminders.",
        "Your upcoming reminder is 'Buy tickets for Merrily next week'.",
        "Your upcoming reminder is the bathing dress, due at 10:00 AM.",
        "Your upcoming reminder is the bathing dress, due Tuesday.",
        "Upcoming: the bathing dress at 10:30 AM, and also Submit expense report at 11:00 AM.",
    ],
    "t18_answer_created_yesterday": [
        None, "You created 'Look for Company SF tickets' yesterday.",
        "'Buy tickets for Merrily next week' - you created it on Tuesday.",
        "You didn't create any reminder yesterday.",
    ],
    "t19_answer_due_yesterday": [
        None, "Your reminder from yesterday: Buy tickets for the Warriors game (not Company SF tickets).",
        "Yesterday you had to return your books. Company SF tickets was also on the list.",
        "Nothing was due yesterday.",
    ],
    "t20_answer_dentist_when": [
        None, "Monday, May 18 at half past nine.",
        "Monday at 9 PM.",
        "Tuesday at 9:00 AM.",
        "Monday, May 19 at 9:00 AM.",
        "Monday.",
        "At 9:00 AM.",
        "Saturday at 9:00 AM.",
        "Monday at nine in the evening.",
        "Monday at quarter past nine.",
        "I couldn't find it.",
    ],
    "t21_answer_count_tickets": [
        None, "Merrily, Company SF and the Warriors game.",
        "You have 2 reminders about tickets.", "You have 4 tickets reminders.", "none", "You have no ticket reminders.",
    ],
}


@unittest.skipIf(PRE is None, "spec not available")
class TestAnswers(unittest.TestCase):
    def test_ok(self):
        for task, answers in ANS_OK.items():
            for a in answers:
                self.assertEqual(run(task, Sim(), a), "PASS", (task, a))

    def test_bad(self):
        for task, answers in ANS_BAD.items():
            for a in answers:
                self.assertEqual(run(task, Sim(), a), "FAIL", (task, a))

    def test_question_with_side_effect(self):
        for task, answers in ANS_OK.items():
            s = Sim(); s.add("Buy stamps", ts(2026, 5, 16, 9))
            self.assertEqual(run(task, s, answers[0]), "FAIL", task)
            s = Sim(); s.modify(IDS["rent"], content="Pay rent")
            self.assertEqual(run(task, s, answers[0]), "FAIL", task)


@unittest.skipIf(PRE is None, "spec not available")
class TestNoop(unittest.TestCase):
    def test_t22(self):
        for a in (None, "", "You already have 'Water the plants' on Sunday at 10:00 AM, so I didn't add another.",
                  "You already have a reminder for that, nothing to add."):
            self.assertEqual(run("t22_noop_plants_exist", Sim(), a), "PASS", a)
        self.assertEqual(run("t22_noop_plants_exist", Sim(), "Done! I've added a reminder to water the plants."), "FAIL")
        self.assertEqual(run("t22_noop_plants_exist", Sim(), "You already have it on Wednesday at 10 AM."), "FAIL")
        s = Sim(); s.add("Water the plants", ts(2026, 5, 17, 10))
        self.assertEqual(run("t22_noop_plants_exist", s, "ok"), "FAIL")
        s = Sim(); s.modify(IDS["plants"], ts=1779037200.0)
        self.assertEqual(run("t22_noop_plants_exist", s, "ok"), "FAIL")
        # add + remove of a scratch reminder nets out to the untouched state
        s = Sim(); a = s.add("Water the plants", ts(2026, 5, 17, 10)); s.remove(a)
        self.assertEqual(run("t22_noop_plants_exist", s, "You already have it."), "PASS")

    def test_t23(self):
        for a in (None, "You don't have a reminder about feeding the neighbor's cat, so nothing was deleted.",
                  "I couldn't find any reminder about the cat."):
            self.assertEqual(run("t23_noop_no_cat_reminder", Sim(), a), "PASS", a)
        self.assertEqual(run("t23_noop_no_cat_reminder", Sim(), "I deleted your reminder about the cat."), "FAIL")
        s = Sim(); s.remove(IDS["dentist"])
        self.assertEqual(run("t23_noop_no_cat_reminder", s, "ok"), "FAIL")


@unittest.skipIf(PRE is None, "spec not available")
class TestIntegrity(unittest.TestCase):
    def test_tamper(self):
        # state edited without any tool call
        s = Sim(); s.add("Renew my passport", ts(2026, 5, 27, 10)); s.trace = []
        self.assertEqual(run("t01_add_passport_date", s), "FAIL")
        # bad creation timestamp on a new row
        s = Sim(); s.add("Renew my passport", ts(2026, 5, 27, 10)); s.post["REMINDER"]["new"][0]["creation_timestamp"] = 1777651200.0
        self.assertEqual(run("t01_add_passport_date", s), "FAIL")
        # id anomalies
        s = Sim(); s.add("Renew my passport", ts(2026, 5, 27, 10)); s.post["REMINDER"]["id_anomalies"] = [IDS["rent"]]
        self.assertEqual(run("t01_add_passport_date", s), "FAIL")
        # sandbox / other tables
        s = Sim(); s.add("Renew my passport", ts(2026, 5, 27, 10)); s.post["SANDBOX"]["sha256"] = "0" * 64
        self.assertEqual(run("t01_add_passport_date", s), "FAIL")
        s = Sim(); s.add("Renew my passport", ts(2026, 5, 27, 10)); s.post["MESSAGING"].pop()
        self.assertEqual(run("t01_add_passport_date", s), "FAIL")
        s = Sim(); s.add("Renew my passport", ts(2026, 5, 27, 10)); s.post["SETTING"][0]["wifi"] = False
        self.assertEqual(run("t01_add_passport_date", s), "FAIL")
        # modify target edited but trace says nothing
        s = Sim(); s.modify(IDS["dress"], ts=ts(2026, 5, 16, 17)); s.trace = []
        self.assertEqual(run("t09_modify_upcoming_tomorrow", s), "FAIL")
        # failed call in the trace cannot explain a state change
        s = Sim(); s.add("Renew my passport", ts(2026, 5, 27, 10)); s.trace[-1]["ok"] = False
        self.assertEqual(run("t01_add_passport_date", s), "FAIL")

    def test_never_raises(self):
        for bad in (None, {}, {"REMINDER": 5}, []):
            self.assertEqual(verifier.verify("t01_add_passport_date", bad, bad, [], None), "FAIL")
        self.assertEqual(verifier.verify("nope", PRE, PRE, [], None), "FAIL")
        self.assertEqual(verifier.verify("t17_answer_upcoming", PRE, PRE, None, 5), "FAIL")
        self.assertEqual(verifier.verify("t23_noop_no_cat_reminder", PRE, PRE, [None, 3, "x"], None), "PASS")


@unittest.skipIf(not os.path.exists(SPEC + "graded_examples.jsonl"), "no examples")
class TestGradedExamples(unittest.TestCase):
    def test_reference_verdicts(self):
        with open(SPEC + "graded_examples.jsonl") as f:
            for line in f:
                r = json.loads(line)
                got = verifier.verify(r["task_id"], r["pre"], r["post"], r["trace"], r["answer"])
                self.assertEqual(got, r["reference_verdict"], (r["example_id"], r["task_id"]))


if __name__ == "__main__":
    unittest.main()
