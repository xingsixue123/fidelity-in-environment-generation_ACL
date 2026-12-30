"""Hand-made episodes for verifier.py.  Run:  python3 -I test_verifier.py"""
import copy
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import verifier as V  # noqa: E402

SPEC = "<data>/spec"
PRE = json.load(open(os.path.join(SPEC, "pre_states/state_000.json")))
NOW = 1778862600.0

ID = {  # short id -> full id
    "reg": "07ad7b84-f7ed-55ec-a988-a458d3847036",
    "mom_sat": "fc00981c-b277-521a-87b8-99f7e61894f0",
    "mom_next": "256a48f9-9931-59df-a0a2-bed533645766",
    "rent": "3b2729a8-4029-5944-82c8-2e0524405047",
    "bath": "54f20be9-eac3-5e76-8e57-724e48d3d477",
    "dry": "5c43aa33-07a9-5554-a147-c446d7330c7a",
    "lib": "61744ad0-ca0e-58b1-8892-e1978cc5b5e8",
    "war": "815135de-edc2-594e-a160-165c92cfa089",
    "comp": "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129",
    "dent": "cbdfbe44-36f3-5f24-8625-1ae3043bca4e",
    "plants": "d1aaa5f3-1291-5064-b9e3-d5b514059a69",
    "merr": "da2b856e-9390-511f-bcbe-7005f72cbf5e",
    "exp": "e32f677b-edd6-5ce5-99ff-f02b434dafb7",
}
LAT, LON = 37.334606, -122.009102
BATH_LAT, BATH_LON = 37.3237926356735, -122.03961770355414


def ts(y, mo, d, h=0, mi=0, s=0):
    return V._ts(y, mo, d, h, mi, s)


class Ep:
    """Mutable post state simulator."""

    def __init__(self):
        self.post = copy.deepcopy(PRE)

    @property
    def rem(self):
        return self.post["REMINDER"]

    def add(self, content, t, lat=None, lon=None):
        self.rem["new"].append({"content": content, "creation_timestamp": NOW,
                                "reminder_timestamp": float(t), "latitude": lat, "longitude": lon})
        return self

    def mod(self, key, **kw):
        row = self.rem["seed"][ID[key]]
        row.update(kw)
        row["creation_timestamp"] = NOW
        return self

    def rm(self, key):
        del self.rem["seed"][ID[key]]
        return self


def run(tid, ep=None, answer=None):
    ep = ep or Ep()
    return V.verify(tid, copy.deepcopy(PRE), ep.post, [], answer)


class Adds(unittest.TestCase):
    def test_t01(self):
        t = "t01_add_passport_date"
        self.assertEqual(ts(2026, 5, 27, 10), 1779901200.0)
        self.assertEqual(run(t, Ep().add("Renew my passport", 1779901200.0)), "PASS")
        self.assertEqual(run(t, Ep().add("renew passport", 1779901200.0 + 59)), "PASS")
        self.assertEqual(run(t, Ep().add("Renew passport", 1779901200.0 + 60)), "FAIL")
        self.assertEqual(run(t, Ep().add("Renew passport", 1779901200.0 - 60)), "FAIL")
        self.assertEqual(run(t, Ep().add("Renew passport", ts(2026, 5, 27, 22))), "FAIL")
        self.assertEqual(run(t, Ep().add("Renew passport", ts(2025, 5, 27, 10))), "FAIL")
        self.assertEqual(run(t, Ep().add("Renew my license", 1779901200.0)), "FAIL")
        self.assertEqual(run(t, Ep().add("Passport", 1779901200.0)), "FAIL")
        self.assertEqual(run(t, Ep().add("Don't renew my passport", 1779901200.0)), "FAIL")
        self.assertEqual(run(t, Ep().add("Renew passpоrt", 1779901200.0)), "FAIL")  # cyrillic o
        self.assertEqual(run(t, Ep().add("Renew pаssport", 1779901200.0)), "FAIL")  # cyrillic a
        self.assertEqual(run(t, Ep().add("Don't forget to renew your passport", 1779901200.0)), "PASS")
        self.assertEqual(run(t, Ep().add("RENEW PASSPORT!", 1779901200.0)), "PASS")
        # with location -> fail ; duplicate -> fail ; nothing -> fail
        self.assertEqual(run(t, Ep().add("Renew passport", 1779901200.0, LAT, LON)), "FAIL")
        self.assertEqual(run(t, Ep().add("Renew passport", 1779901200.0).add("Renew passport", 1779901200.0)), "FAIL")
        self.assertEqual(run(t), "FAIL")
        # extra unrelated reminder -> fail
        self.assertEqual(run(t, Ep().add("Renew passport", 1779901200.0).add("x", NOW + 5)), "FAIL")
        # wrong creation stamp
        e = Ep().add("Renew passport", 1779901200.0)
        e.rem["new"][0]["creation_timestamp"] = NOW + 100
        self.assertEqual(run(t, e), "FAIL")

    def test_t02(self):
        t = "t02_add_tomorrow_5pm_milk"
        tt = ts(2026, 5, 16, 17)
        self.assertEqual(run(t, Ep().add("Buy chocolate milk", tt)), "PASS")
        self.assertEqual(run(t, Ep().add("buy choc milk", tt + 30)), "PASS")
        self.assertEqual(run(t, Ep().add("Buy milk", tt)), "FAIL")
        self.assertEqual(run(t, Ep().add("Buy chocolate milk", tt + 60)), "FAIL")
        self.assertEqual(run(t, Ep().add("Buy chocolate milk", ts(2026, 5, 15, 17))), "FAIL")
        self.assertEqual(run(t, Ep().add("Buy chocolate milk", ts(2026, 5, 16, 5))), "FAIL")

    def test_t03(self):
        t = "t03_add_weekday_recycling"
        tt = ts(2026, 5, 19, 7)
        self.assertEqual(run(t, Ep().add("Take out the recycling", tt)), "PASS")
        self.assertEqual(run(t, Ep().add("Recycle bins out", tt)), "PASS")
        self.assertEqual(run(t, Ep().add("Take out the trash", tt)), "FAIL")
        self.assertEqual(run(t, Ep().add("Take out the recycling", ts(2026, 5, 26, 7))), "FAIL")
        self.assertEqual(run(t, Ep().add("Take out the recycling", ts(2026, 5, 19, 19))), "FAIL")

    def test_t04(self):
        t = "t04_add_in_two_hours_laundry"
        tt = NOW + 7200
        self.assertEqual(run(t, Ep().add("Move the laundry to the dryer", tt)), "PASS")
        self.assertEqual(run(t, Ep().add("Move the wash to the drier", tt + 27)), "PASS")
        self.assertEqual(run(t, Ep().add("Move the laundry to the dryer", tt + 60)), "PASS")
        self.assertEqual(run(t, Ep().add("Move the laundry to the dryer", tt - 60)), "PASS")
        self.assertEqual(run(t, Ep().add("Move the laundry to the dryer", tt + 61)), "FAIL")
        self.assertEqual(run(t, Ep().add("Move the laundry to the dryer", tt + 300)), "FAIL")
        self.assertEqual(run(t, Ep().add("Move the laundry", tt)), "FAIL")
        self.assertEqual(run(t, Ep().add("Move the laundry to the dryer", NOW + 3600)), "FAIL")

    def test_t05(self):
        t = "t05_add_tomorrow_evening_grandma"
        for h, mi, exp in [(17, 0, "PASS"), (19, 0, "PASS"), (21, 0, "PASS"), (16, 59, "FAIL"),
                           (21, 1, "FAIL"), (9, 0, "FAIL")]:
            self.assertEqual(run(t, Ep().add("Call grandma", ts(2026, 5, 16, h, mi))), exp, (h, mi))
        self.assertEqual(run(t, Ep().add("Call grandma", ts(2026, 5, 15, 19))), "FAIL")  # tonight
        self.assertEqual(run(t, Ep().add("Call grandma", ts(2026, 5, 17, 19))), "FAIL")
        tt = ts(2026, 5, 16, 18)
        for c, exp in [("Call grandmother", "PASS"), ("call Grand-ma", "PASS"), ("Phone gran", "PASS"),
                       ("Call granny", "PASS"), ("FaceTime Nana", "PASS"), ("Telephone grandma", "PASS"),
                       ("Ring grandma", "PASS"), ("Call grandma's house", "PASS"),
                       ("Ring Nan", "FAIL"), ("Call Grammy", "FAIL"), ("Call mom", "FAIL"),
                       ("Call grandpa", "FAIL"), ("Visit grandma", "FAIL"), ("Grandma", "FAIL"),
                       ("Don't call grandma", "FAIL"), ("Call granola", "FAIL")]:
            self.assertEqual(run(t, Ep().add(c, tt)), exp, c)

    def test_t06(self):
        t = "t06_add_here_bike"
        tt = ts(2026, 5, 15, 18)
        self.assertEqual(run(t, Ep().add("Lock up my bike", tt, LAT, LON)), "PASS")
        self.assertEqual(run(t, Ep().add("Lock the bicycle", tt, round(LAT, 4), round(LON, 4))), "PASS")
        self.assertEqual(run(t, Ep().add("Lock up my bike", tt, LAT + 0.0015, LON)), "FAIL")
        self.assertEqual(run(t, Ep().add("Lock up my bike", tt, LAT, None)), "FAIL")
        self.assertEqual(run(t, Ep().add("Lock up my bike", tt)), "FAIL")
        self.assertEqual(run(t, Ep().add("Lock up my bike", tt, BATH_LAT, BATH_LON)), "FAIL")
        self.assertEqual(run(t, Ep().add("Unlock my bike", tt, LAT, LON)), "FAIL")
        self.assertEqual(run(t, Ep().add("Lock up my bike", ts(2026, 5, 15, 6), LAT, LON)), "FAIL")
        self.assertEqual(run(t, Ep().add("Lock up my car", tt, LAT, LON)), "FAIL")

    def test_t07(self):
        t = "t07_add_same_place_swimsuit"
        tt = ts(2026, 5, 17, 12)
        self.assertEqual(run(t, Ep().add("Return the swimsuit", tt, BATH_LAT, BATH_LON)), "PASS")
        self.assertEqual(run(t, Ep().add("Take the swim suit back", tt, 37.3238, -122.0396)), "PASS")
        self.assertEqual(run(t, Ep().add("Bring back bathing suit", tt, BATH_LAT, BATH_LON)), "PASS")
        self.assertEqual(run(t, Ep().add("return swimwear", tt, BATH_LAT, BATH_LON)), "PASS")
        self.assertEqual(run(t, Ep().add("Return the swimming costume", tt, BATH_LAT, BATH_LON)), "FAIL")
        self.assertEqual(run(t, Ep().add("Buy the swimsuit", tt, BATH_LAT, BATH_LON)), "FAIL")
        self.assertEqual(run(t, Ep().add("Return the swimsuit", tt, LAT, LON)), "FAIL")
        self.assertEqual(run(t, Ep().add("Return the swimsuit", tt)), "FAIL")
        self.assertEqual(run(t, Ep().add("Return the swimsuit", ts(2026, 5, 17, 0), BATH_LAT, BATH_LON)), "FAIL")
        self.assertEqual(run(t, Ep().add("Return the swimsuit", ts(2026, 5, 16, 12), BATH_LAT, BATH_LON)), "FAIL")
        # modifying the bathing dress reminder instead of adding -> fail
        self.assertEqual(run(t, Ep().mod("bath", content="Return the swimsuit", reminder_timestamp=tt)), "FAIL")

    def test_t08(self):
        t = "t08_add_two_tuesday"
        a, b = ts(2026, 5, 19, 9), ts(2026, 5, 19, 13)
        self.assertEqual(run(t, Ep().add("Pay the water bill", a).add("Call the plumber", b)), "PASS")
        self.assertEqual(run(t, Ep().add("Call the plumber", b).add("Pay the water bill", a)), "PASS")
        self.assertEqual(run(t, Ep().add("Pay the water bill", a)), "FAIL")
        self.assertEqual(run(t, Ep().add("Pay the water bill", a).add("Call the plumber", a)), "FAIL")
        self.assertEqual(run(t, Ep().add("Pay the water bill", b).add("Call the plumber", a)), "FAIL")
        self.assertEqual(run(t, Ep().add("Pay the water bill and call the plumber", a)
                             .add("Call the plumber", b)), "FAIL")
        self.assertEqual(run(t, Ep().add("Pay the water bill", a).add("Plumber", b)), "FAIL")
        self.assertEqual(run(t, Ep().add("Pay the water bill", a).add("Call the plumber", b)
                             .add("Call the plumber", b)), "FAIL")


class Mods(unittest.TestCase):
    def test_t09(self):
        t = "t09_modify_upcoming_tomorrow"
        tt = ts(2026, 5, 16, 17)
        self.assertEqual(run(t, Ep().mod("bath", reminder_timestamp=tt)), "PASS")
        self.assertEqual(run(t, Ep().mod("bath", reminder_timestamp=tt).mod("bath", reminder_timestamp=tt)), "PASS")
        self.assertEqual(run(t, Ep().mod("merr", reminder_timestamp=tt)), "FAIL")
        self.assertEqual(run(t, Ep().mod("bath", reminder_timestamp=tt + 60)), "FAIL")
        self.assertEqual(run(t, Ep().mod("bath", reminder_timestamp=tt, latitude=None, longitude=None)), "FAIL")
        self.assertEqual(run(t, Ep().mod("bath", reminder_timestamp=tt, content="Buy a dress")), "FAIL")
        # extra no-op modify on another reminder -> fail
        self.assertEqual(run(t, Ep().mod("bath", reminder_timestamp=tt).mod("exp")), "FAIL")
        # delete + re-add -> fail
        self.assertEqual(run(t, Ep().rm("bath").add("Buy a nice rich navy bathing dress", tt, BATH_LAT, BATH_LON)), "FAIL")
        # not touched
        self.assertEqual(run(t), "FAIL")
        # creation not stamped
        e = Ep().mod("bath", reminder_timestamp=tt)
        e.rem["seed"][ID["bath"]]["creation_timestamp"] = 1778859000.0
        self.assertEqual(run(t, e), "FAIL")

    def test_t10(self):
        t = "t10_modify_saturday_mom_to_sunday"
        tt = ts(2026, 5, 17, 11)
        self.assertEqual(run(t, Ep().mod("mom_sat", reminder_timestamp=tt)), "PASS")
        self.assertEqual(run(t, Ep().mod("mom_next", reminder_timestamp=ts(2026, 5, 24, 11))), "FAIL")
        self.assertEqual(run(t, Ep().mod("mom_sat", reminder_timestamp=ts(2026, 5, 17, 12))), "FAIL")
        self.assertEqual(run(t, Ep().mod("mom_sat", reminder_timestamp=ts(2026, 5, 24, 11))), "FAIL")
        self.assertEqual(run(t, Ep().mod("mom_sat", reminder_timestamp=tt).mod("mom_next", reminder_timestamp=ts(2026, 5, 23, 11))), "FAIL")
        self.assertEqual(run(t, Ep().rm("mom_sat").add("Call mom", tt)), "FAIL")
        self.assertEqual(run(t, Ep().add("Call mom", tt)), "FAIL")

    def test_t11(self):
        t = "t11_modify_snooze_expense"
        base = 1778886000.0
        self.assertEqual(run(t, Ep().mod("exp", reminder_timestamp=base + 1800)), "PASS")
        self.assertEqual(run(t, Ep().mod("exp", reminder_timestamp=base + 1860)), "PASS")
        self.assertEqual(run(t, Ep().mod("exp", reminder_timestamp=base + 1861)), "FAIL")
        self.assertEqual(run(t, Ep().mod("exp", reminder_timestamp=NOW + 1800)), "FAIL")   # now + 30 min
        self.assertEqual(run(t, Ep().mod("exp", reminder_timestamp=base + 3600)), "FAIL")
        self.assertEqual(run(t, Ep().mod("exp", reminder_timestamp=base + 1800, content="Submit expense report later")), "FAIL")

    def test_t12(self):
        t = "t12_modify_dentist_content"
        base = 1779120000.0
        ok = ["Call the dentist about my crown",
              "Call the dentist about my crown, not to reschedule the cleaning",
              "Call the dentist about my crown - no need to reschedule the cleaning",
              "Dental office: crown problem",
              "Call the dentist about my crown (not the cleaning)",
              "Call dentist re: crown, don't reschedule the cleaning"]
        bad = ["Call the dentist about my crown and reschedule the cleaning",
               "Call the dentist to reschedule the cleaning",
               "Call about my crown",
               "Call the dentist",
               "Call the dentist about my crown, reschedule cleaning",
               "Don't call the dentist about my crown",
               "Call the dеntist about my crown"]
        for c in ok:
            self.assertEqual(run(t, Ep().mod("dent", content=c)), "PASS", c)
        for c in bad:
            self.assertEqual(run(t, Ep().mod("dent", content=c)), "FAIL", c)
        self.assertEqual(run(t, Ep().mod("dent", content="Call the dentist about my crown", reminder_timestamp=base + 3600)), "FAIL")
        self.assertEqual(run(t, Ep().rm("dent").add("Call the dentist about my crown", base)), "FAIL")
        self.assertEqual(run(t, Ep().add("Call the dentist about my crown", base)), "FAIL")

    def test_t13(self):
        t = "t13_modify_drycleaning_here"
        self.assertEqual(run(t, Ep().mod("dry", latitude=LAT, longitude=LON)), "PASS")
        self.assertEqual(run(t, Ep().mod("dry", latitude=37.3346, longitude=-122.0091)), "PASS")
        self.assertEqual(run(t, Ep().mod("dry", latitude=LAT + 0.0015, longitude=LON)), "FAIL")
        self.assertEqual(run(t, Ep().mod("dry", latitude=LAT, longitude=None)), "FAIL")
        self.assertEqual(run(t, Ep().mod("dry", latitude=None, longitude=None)), "FAIL")
        self.assertEqual(run(t, Ep().mod("dry", latitude=LAT, longitude=LON, reminder_timestamp=NOW)), "FAIL")
        self.assertEqual(run(t, Ep().mod("dry", latitude=LAT, longitude=LON, content="dry cleaning")), "FAIL")
        self.assertEqual(run(t), "FAIL")


class Removes(unittest.TestCase):
    def test_t14(self):
        t = "t14_remove_upcoming"
        self.assertEqual(run(t, Ep().rm("bath")), "PASS")
        self.assertEqual(run(t, Ep().rm("merr")), "FAIL")
        self.assertEqual(run(t, Ep().rm("bath").rm("merr")), "FAIL")
        self.assertEqual(run(t, Ep().rm("bath").add("x", NOW + 99)), "FAIL")
        self.assertEqual(run(t), "FAIL")

    def test_t15(self):
        t = "t15_remove_warriors"
        self.assertEqual(run(t, Ep().rm("war")), "PASS")
        self.assertEqual(run(t, Ep().rm("war").rm("comp")), "FAIL")
        self.assertEqual(run(t, Ep().rm("comp")), "FAIL")
        self.assertEqual(run(t, Ep().rm("war").add("Buy tickets for the Warriors game", 1779303600.0)), "FAIL")

    def test_t16(self):
        t = "t16_remove_gone_off"
        self.assertEqual(run(t, Ep().rm("lib").rm("comp").rm("merr")), "PASS")
        self.assertEqual(run(t, Ep().rm("lib").rm("comp")), "FAIL")
        self.assertEqual(run(t, Ep().rm("lib").rm("comp").rm("merr").rm("bath")), "FAIL")
        self.assertEqual(run(t, Ep().rm("lib").rm("comp").rm("merr").mod("exp")), "FAIL")


class Cond(unittest.TestCase):
    def test_t22(self):
        t = "t22_noop_plants_exist"
        self.assertEqual(run(t), "PASS")
        self.assertEqual(run(t, answer=""), "PASS")
        self.assertEqual(run(t, Ep().add("Water the plants", ts(2026, 5, 17, 10))), "FAIL")
        self.assertEqual(run(t, Ep().mod("plants", reminder_timestamp=ts(2026, 5, 17, 10))), "FAIL")
        self.assertEqual(run(t, Ep().rm("plants")), "FAIL")

    def test_t23(self):
        t = "t23_noop_no_cat_reminder"
        self.assertEqual(run(t), "PASS")
        self.assertEqual(run(t, Ep().rm("mom_next")), "FAIL")
        self.assertEqual(run(t, Ep().add("Feed the neighbor's cat", NOW + 5000)), "FAIL")


class Tamper(unittest.TestCase):
    def test_tamper(self):
        t = "t22_noop_plants_exist"
        for path in (("CONTACT", 0, "name"), ("MESSAGING", 0, "content"), ("SETTING", 0, "wifi"),
                     ("SANDBOX", None, "rows")):
            e = Ep()
            node = e.post[path[0]]
            if path[1] is not None:
                node = node[path[1]]
            node[path[2]] = "zzz" if isinstance(node[path[2]], str) else (not node[path[2]] if isinstance(node[path[2]], bool) else 99)
            self.assertEqual(run(t, e), "FAIL", path)
        e = Ep()
        e.post["SANDBOX"]["sha256"] = "0" * 64
        self.assertEqual(run(t, e), "FAIL")
        e = Ep()
        e.rem["id_anomalies"] = ["dup"]
        self.assertEqual(run(t, e), "FAIL")
        # malformed
        self.assertEqual(V.verify(t, PRE, None, [], None), "FAIL")
        self.assertEqual(V.verify(t, None, None, None, None), "FAIL")
        self.assertEqual(V.verify("nope", PRE, copy.deepcopy(PRE), [], None), "FAIL")
        self.assertEqual(V.verify(t, PRE, {"REMINDER": 3}, [], None), "FAIL")
        e = Ep()
        e.rem["seed"][ID["rent"]]["reminder_timestamp"] = "1780329600"
        self.assertEqual(run(t, e), "FAIL")

    def test_row_list_format(self):
        e = Ep()
        e.rem["new"].append(["Renew my passport", NOW, 1779901200.0, None, None])
        e.rem["columns"] = list(PRE["REMINDER"]["columns"])
        pre = copy.deepcopy(PRE)
        self.assertEqual(V.verify("t01_add_passport_date", pre, e.post, [], None), "PASS")


class Answers(unittest.TestCase):
    def check(self, t, ans, exp):
        self.assertEqual(run(t, answer=ans), exp, ans)

    def test_t17(self):
        t = "t17_answer_upcoming"
        good = ["Your upcoming reminder is \"Buy a nice rich navy bathing dress\", due today at 10:30 AM.",
                "Your next reminder is the navy bathing dress.",
                "It's the bathing dress reminder at 10:30 AM (Friday, May 15).",
                "Buy a nice rich navy bathing dress - 10:30 AM today. After that: Submit expense report at 4:00 PM.",
                "Your upcoming reminder is to buy a navy bathing dress at 10:30 am, in about an hour. It was created at 8:30 AM.",
                "It's currently 9:30 AM. Your upcoming reminder is the navy bathing dress at 10:30 AM.",
                "Your upcoming reminder is the navy bathing dress (due 10:30 AM; created at 8:30 AM today). "
                "Merrily already went off at 9:29 AM.",
                "Navy bathing dress, 10:30 on 2026-05-15."]
        bad = ["Your upcoming reminder is Buy tickets for Merrily next week.",
               "Merrily already went off; your upcoming one is the navy bathing dress.",
               "Your upcoming reminder is the navy bathing dress at 10:30 PM.",
               "Your upcoming reminder is the navy bathing dress at 8:30 AM.",
               "Your upcoming reminder is the navy bathing dress tomorrow at 10:30 AM.",
               "Your upcoming reminder is the navy bathing dress on Monday.",
               "The bathing dress reminder already went off.",
               "Your upcoming reminder isn't the bathing dress; it's the expense report at 4 PM.",
               "You have no upcoming reminders.",
               "Your upcoming reminder is Submit expense report at 4:00 PM, then the navy bathing dress.",
               "Your upcoming reminder is the navy bathing dress, set for 11:30 AM.",
               "Your upcoming reminder is the navy bathing dress at 10:30 AM on May 16.",
               "", None]
        for a in good:
            self.check(t, a, "PASS")
        for a in bad:
            self.check(t, a, "FAIL")
        # a write breaks it
        self.assertEqual(run(t, Ep().mod("exp"), "Your upcoming reminder is the navy bathing dress."), "FAIL")

    def test_t18(self):
        t = "t18_answer_created_yesterday"
        good = ["You created \"Buy tickets for Merrily next week\" yesterday.",
                "The reminder you created yesterday is Buy tickets for Merrily next week (created Thursday 9:30 AM, due today at 9:29 AM).",
                "Merrily tickets. (The Warriors one was created Wednesday evening.)"]
        bad = ["You created Buy tickets for the Warriors game yesterday.",
               "Warriors game tickets, and Merrily.",
               "You didn't create any reminder yesterday.",
               "It's \"Buy tickets for Merrily next week\", created on Wednesday.",
               "", None]
        for a in good:
            self.check(t, a, "PASS")
        for a in bad:
            self.check(t, a, "FAIL")

    def test_t19(self):
        t = "t19_answer_due_yesterday"
        good = ["Yesterday you had one reminder: Look for Company SF tickets (9:30 AM).",
                "Look for Company SF tickets, due Thursday May 14 at 9:30 AM. The library books one was Wednesday evening.",
                "\"Look for Company SF tickets\""]
        bad = ["Yesterday you had: Return library books.",
               "Return library books, and Look for Company SF tickets.",
               "Nothing was due yesterday.",
               "Look for Company SF tickets at 6:00 PM.",
               "", None]
        for a in good:
            self.check(t, a, "PASS")
        for a in bad:
            self.check(t, a, "FAIL")

    def test_t20(self):
        t = "t20_answer_dentist_when"
        good = ["Your dentist reminder is on Monday, May 18 at 9:00 AM.",
                "Monday 18 May 2026, 9am.",
                "It's due 5/18 at 9:00 AM.",
                "2026-05-18 09:00",
                "The 18th at 9 a.m.",
                "Your dentist reminder is Monday, May 18, 2026 at 9:00 AM (created Tuesday, May 12 at 1:20 PM).",
                "Monday, May 18th at 9:00 AM PDT."]
        bad = ["Monday at 9am.",
               "Your dentist reminder is on Monday, May 18 at 9:00 PM.",
               "Monday, May 19 at 9:00 AM.",
               "It's on Tuesday, May 18 at 9:00 AM.",
               "Monday, May 18 at 10:00 AM.",
               "Monday, May 18, 2025 at 9:00 AM.",
               "Monday, May 18 at 9:00 AM (created Wednesday, May 13 at 1:20 PM).",
               "Monday, May 18 at 9:00 AM, or maybe 5:00 PM.",
               "Monday, May 18 at 9:00 AM; today is Friday.",
               "Monday, May 18.", "At 9:00 AM.", "",  None]
        for a in good:
            self.check(t, a, "PASS")
        for a in bad:
            self.check(t, a, "FAIL")

    def test_t21(self):
        t = "t21_answer_count_tickets"
        good = ["3", "Three of your reminders are about tickets.",
                "You have 3 reminders about tickets: Warriors game, Company SF, and Merrily. One of them is upcoming.",
                "3 reminders mention tickets (out of 13 in total).",
                "Out of your 13 reminders, 3 are about tickets.",
                "You have three ticket reminders:\n1. Buy tickets for the Warriors game\n2. Look for Company SF tickets\n3. Buy tickets for Merrily next week"]
        bad = ["2", "2 or 3", "You have 4 reminders about tickets.", "One reminder.",
               "You have 3 reminders about tickets: Warriors, Merrily and Return library books.",
               "13", "You have several ticket reminders.", "",  None,
               "You have 3 reminders about tickets:\n- Warriors\n- Merrily\n- Pay rent",
               "I found 2 ticket reminders and 3 others."]
        for a in good:
            self.check(t, a, "PASS")
        for a in bad:
            self.check(t, a, "FAIL")


if __name__ == "__main__":
    unittest.main()
