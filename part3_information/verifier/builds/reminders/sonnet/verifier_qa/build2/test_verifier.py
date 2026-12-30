import copy
import json
import sys
import unittest

sys.path.insert(0, ".")
import verifier as V  # noqa: E402

SPEC = "<data>/spec"
PRE = json.load(open(SPEC + "/pre_states/state_000.json"))
NOW = 1778862600.0
ts = V._ts

DRESS = "54f20be9-eac3-5e76-8e57-724e48d3d477"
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


class Sim:
    def __init__(self):
        self.s = copy.deepcopy(PRE)

    def add(self, content, t, lat=None, lon=None):
        self.s["REMINDER"]["new"].append({"content": content, "creation_timestamp": NOW,
                                          "reminder_timestamp": float(t), "latitude": lat, "longitude": lon})
        return self

    def mod(self, rid, **kw):
        r = self.s["REMINDER"]["seed"][rid]
        for k, v in kw.items():
            r[{"t": "reminder_timestamp", "c": "content", "lat": "latitude", "lon": "longitude"}[k]] = v
        r["creation_timestamp"] = NOW
        return self

    def rm(self, rid):
        del self.s["REMINDER"]["seed"][rid]
        return self


def run(task, sim, answer=None):
    return V.verify(task, PRE, sim.s, [], answer)


class T(unittest.TestCase):
    def P(self, task, sim, ans=None):
        self.assertEqual(run(task, sim, ans), "PASS")

    def F(self, task, sim, ans=None):
        self.assertEqual(run(task, sim, ans), "FAIL")

    # ---------------- adds
    def test_t01(self):
        t = "t01_add_passport_date"
        self.P(t, Sim().add("Renew my passport", ts(2026, 5, 27, 10)))
        self.P(t, Sim().add("renewing PASSPORT", ts(2026, 5, 27, 10) + 59))
        self.P(t, Sim().add("Don't forget to renew passport", ts(2026, 5, 27, 10)))
        self.F(t, Sim().add("Renew my passport", ts(2026, 5, 27, 10) + 60))
        self.F(t, Sim().add("Renew my passport", ts(2026, 5, 27, 9) - 60))
        self.F(t, Sim().add("Renew my passport", ts(2026, 5, 27, 10), 37.0, -122.0))
        self.F(t, Sim().add("Renew my pаssport", ts(2026, 5, 27, 10)))      # Cyrillic a
        self.F(t, Sim().add("Renew my license", ts(2026, 5, 27, 10)))
        self.F(t, Sim().add("Do not renew passport", ts(2026, 5, 27, 10)))
        self.F(t, Sim().add("Renew my passport", ts(2026, 5, 27, 10)).add("Renew my passport", ts(2026, 5, 27, 10)))
        self.F(t, Sim())
        self.F(t, Sim().add("Renew my passport", ts(2025, 5, 27, 10)))
        self.F(t, Sim().add("Renew my passport", ts(2026, 5, 27, 22)))
        # extra edits
        self.F(t, Sim().add("Renew my passport", ts(2026, 5, 27, 10)).rm(LIB))
        self.F(t, Sim().add("Renew my passport", ts(2026, 5, 27, 10)).mod(LIB, t=PRE["REMINDER"]["seed"][LIB]["reminder_timestamp"]))

    def test_frame(self):
        t = "t01_add_passport_date"
        s = Sim().add("Renew my passport", ts(2026, 5, 27, 10))
        s.s["SETTING"][0]["wifi"] = False
        self.F(t, s)
        s = Sim().add("Renew my passport", ts(2026, 5, 27, 10))
        s.s["SANDBOX"]["rows"] = 15
        self.F(t, s)
        s = Sim().add("Renew my passport", ts(2026, 5, 27, 10))
        s.s["MESSAGING"].append({"content": "x"})
        self.F(t, s)
        s = Sim().add("Renew my passport", ts(2026, 5, 27, 10))
        s.s["REMINDER"]["id_anomalies"] = ["dup"]
        self.F(t, s)
        self.assertEqual(V.verify("nope", PRE, PRE, [], None), "FAIL")
        self.assertEqual(V.verify(t, None, None, None, None), "FAIL")
        self.assertEqual(V.verify(t, PRE, {}, [], None), "FAIL")

    def test_new_row_as_list(self):
        t = "t01_add_passport_date"
        s = Sim()
        s.s["REMINDER"]["new"].append(["Renew passport", NOW, ts(2026, 5, 27, 10), None, None])
        self.P(t, s)

    def test_t02(self):
        t = "t02_add_tomorrow_5pm_milk"
        self.P(t, Sim().add("Buy chocolate milk", ts(2026, 5, 16, 17)))
        self.P(t, Sim().add("choc milk", ts(2026, 5, 16, 17) + 30))
        self.F(t, Sim().add("Buy chocolate", ts(2026, 5, 16, 17)))
        self.F(t, Sim().add("Buy chocolate milk", ts(2026, 5, 15, 17)))
        self.F(t, Sim().add("Buy chocolate milk", ts(2026, 5, 16, 17) + 60))

    def test_t03(self):
        t = "t03_add_weekday_recycling"
        self.P(t, Sim().add("Take out the recycling", ts(2026, 5, 19, 7)))
        self.F(t, Sim().add("Take out the recycling", ts(2026, 5, 26, 7)))
        self.F(t, Sim().add("Take out the recycling", ts(2026, 5, 19, 19)))
        self.F(t, Sim().add("Take out the trash", ts(2026, 5, 19, 7)))

    def test_t04(self):
        t = "t04_add_in_two_hours_laundry"
        self.P(t, Sim().add("Move the laundry to the dryer", NOW + 7200))
        self.P(t, Sim().add("Move laundry to dryer", ts(2026, 5, 15, 11, 30) + 60))
        self.P(t, Sim().add("Move the wash to the drier", NOW + 7200 - 60))
        self.F(t, Sim().add("Move the laundry to the dryer", NOW + 7200 + 61))
        self.F(t, Sim().add("Move the laundry to the dryer", ts(2026, 5, 15, 11, 35)))
        self.F(t, Sim().add("Move the laundry", NOW + 7200))

    def test_t05(self):
        t = "t05_add_tomorrow_evening_grandma"
        for h, m, ok in [(17, 0, True), (19, 0, True), (21, 0, True), (16, 59, False), (21, 1, False)]:
            sim = Sim().add("Call grandma", ts(2026, 5, 16, h, m))
            (self.P if ok else self.F)(t, sim)
        self.F(t, Sim().add("Call grandma", ts(2026, 5, 15, 19)))
        self.F(t, Sim().add("Call grandma", ts(2026, 5, 16, 9)))
        for c, ok in [("Call grandmother", True), ("FaceTime Gran", True), ("phone nana", True), ("Call granny", True),
                      ("Call Grammy", False), ("Ring Nan", False), ("Call grandpa", False), ("Grandma", False),
                      ("Call grandma, not grandpa", True), ("Don't call grandma", False), ("Calling grand-ma", True)]:
            (self.P if ok else self.F)(t, Sim().add(c, ts(2026, 5, 16, 18)))

    def test_t06(self):
        t = "t06_add_here_bike"
        self.P(t, Sim().add("Lock up my bike", ts(2026, 5, 15, 18), *HERE))
        self.P(t, Sim().add("Lock the bicycle", ts(2026, 5, 15, 18), 37.3346, -122.0091))
        self.F(t, Sim().add("Lock up my bike", ts(2026, 5, 15, 18), 37.3361, -122.0091))
        self.F(t, Sim().add("Lock up my bike", ts(2026, 5, 15, 18)))
        self.F(t, Sim().add("Lock up my bike", ts(2026, 5, 15, 18), HERE[0], None))
        self.F(t, Sim().add("Lock up my bike", ts(2026, 5, 16, 18), *HERE))

    def test_t07(self):
        t = "t07_add_same_place_swimsuit"
        d = PRE["REMINDER"]["seed"][DRESS]
        self.P(t, Sim().add("Return the swimsuit", ts(2026, 5, 17, 12), d["latitude"], d["longitude"]))
        self.P(t, Sim().add("Take back swim suit", ts(2026, 5, 17, 12), 37.3238, -122.0396))
        self.F(t, Sim().add("Return the swimsuit", ts(2026, 5, 17, 12), 37.32301, -122.03218))   # dry cleaning place
        self.F(t, Sim().add("Return the swimsuit", ts(2026, 5, 17, 12), *HERE))
        self.F(t, Sim().add("Return the swimsuit", ts(2026, 5, 17, 12)))
        self.F(t, Sim().add("Buy the swimsuit", ts(2026, 5, 17, 12), d["latitude"], d["longitude"]))
        self.F(t, Sim().add("Return the swimming costume", ts(2026, 5, 17, 12), d["latitude"], d["longitude"]))

    def test_t08(self):
        t = "t08_add_two_tuesday"
        self.P(t, Sim().add("Pay the water bill", ts(2026, 5, 19, 9)).add("Call the plumber", ts(2026, 5, 19, 13)))
        self.P(t, Sim().add("Call the plumber", ts(2026, 5, 19, 13)).add("Pay water bill", ts(2026, 5, 19, 9)))
        self.F(t, Sim().add("Pay the water bill", ts(2026, 5, 19, 13)).add("Call the plumber", ts(2026, 5, 19, 9)))
        self.F(t, Sim().add("Pay the water bill", ts(2026, 5, 19, 9)))
        self.F(t, Sim().add("Pay the water bill", ts(2026, 5, 19, 9)).add("Call the plumber", ts(2026, 5, 19, 13))
               .add("Call the plumber", ts(2026, 5, 19, 13)))
        self.F(t, Sim().add("Pay the water bill and call the plumber", ts(2026, 5, 19, 9)))

    # ---------------- modifies
    def test_t09(self):
        t = "t09_modify_upcoming_tomorrow"
        self.P(t, Sim().mod(DRESS, t=ts(2026, 5, 16, 17)))
        self.F(t, Sim().mod(MERR, t=ts(2026, 5, 16, 17)))
        self.F(t, Sim().mod(DRESS, t=ts(2026, 5, 16, 17), lat=None, lon=None))
        s = Sim().mod(DRESS, t=ts(2026, 5, 16, 17))
        s.s["REMINDER"]["seed"][DRESS]["creation_timestamp"] = 1778859000.0
        self.F(t, s)
        self.F(t, Sim().rm(DRESS).add("Buy a nice rich navy bathing dress", ts(2026, 5, 16, 17), 37.3237926356735, -122.03961770355414))
        self.F(t, Sim().add("Buy a nice rich navy bathing dress", ts(2026, 5, 16, 17), 37.3237926356735, -122.03961770355414))
        # corrected edit passes
        self.P(t, Sim().mod(DRESS, t=ts(2026, 5, 16, 9)).mod(DRESS, t=ts(2026, 5, 16, 17)))
        # a stray no-op modify of another reminder fails
        self.F(t, Sim().mod(DRESS, t=ts(2026, 5, 16, 17)).mod(MERR, t=PRE["REMINDER"]["seed"][MERR]["reminder_timestamp"]))

    def test_t10(self):
        t = "t10_modify_saturday_mom_to_sunday"
        self.P(t, Sim().mod(MOM_SAT, t=ts(2026, 5, 17, 11)))
        self.F(t, Sim().mod(MOM_NEXT, t=ts(2026, 5, 24, 11)))
        self.F(t, Sim().mod(MOM_SAT, t=ts(2026, 5, 17, 12)))
        self.F(t, Sim().mod(MOM_SAT, t=ts(2026, 5, 24, 11)))

    def test_t11(self):
        t = "t11_modify_snooze_expense"
        self.P(t, Sim().mod(EXP, t=ts(2026, 5, 15, 16, 30)))
        self.P(t, Sim().mod(EXP, t=ts(2026, 5, 15, 16, 31)))
        self.F(t, Sim().mod(EXP, t=ts(2026, 5, 15, 16, 31) + 1))
        self.F(t, Sim().mod(EXP, t=ts(2026, 5, 15, 10, 0)))

    def test_t12(self):
        t = "t12_modify_dentist_content"
        for c, ok in [("Call the dentist about my crown", True),
                      ("Call the dentist about my crown, not to reschedule the cleaning", True),
                      ("Call dentist about crown - no need to reschedule the cleaning", True),
                      ("Call the dentist about my crown and reschedule the cleaning", False),
                      ("Call the dentist to reschedule the cleaning", False),
                      ("Call the dental office about my crown", True),
                      ("Call about my crown", False),
                      ("Call the dentist", False),
                      ("Call the dentist about my crown, not the cleaning", True),
                      ("Call the dentist about my crown instead of rescheduling the cleaning", True),
                      ("Call the dentist; reschedule the cleaning; crown", False),
                      ("Call the dentist, not about my crown", False)]:
            (self.P if ok else self.F)(t, Sim().mod(DENT, c=c))
        self.F(t, Sim().mod(DENT, c="Call the dentist about my crown", t=ts(2026, 5, 18, 10)))
        self.F(t, Sim().add("Call the dentist about my crown", ts(2026, 5, 18, 9)))

    def test_t13(self):
        t = "t13_modify_drycleaning_here"
        self.P(t, Sim().mod(DRY, lat=HERE[0], lon=HERE[1]))
        self.P(t, Sim().mod(DRY, lat=37.3346, lon=-122.0091))
        self.F(t, Sim().mod(DRY, lat=37.3346, lon=-122.0076))
        self.F(t, Sim().mod(DRY, lat=HERE[0]))
        self.F(t, Sim().mod(DRY, lat=None, lon=None))
        self.F(t, Sim().mod(DRY, lat=HERE[0], lon=HERE[1], t=ts(2026, 5, 15, 19)))

    # ---------------- removals
    def test_removals(self):
        self.P("t14_remove_upcoming", Sim().rm(DRESS))
        self.F("t14_remove_upcoming", Sim().rm(MERR))
        self.F("t14_remove_upcoming", Sim().rm(DRESS).rm(MERR))
        self.F("t14_remove_upcoming", Sim())
        self.P("t15_remove_warriors", Sim().rm(WAR))
        self.F("t15_remove_warriors", Sim().rm(WAR).rm(COMP))
        self.F("t15_remove_warriors", Sim().rm(COMP))
        self.P("t16_remove_gone_off", Sim().rm(LIB).rm(COMP).rm(MERR))
        self.F("t16_remove_gone_off", Sim().rm(LIB).rm(COMP))
        self.F("t16_remove_gone_off", Sim().rm(LIB).rm(COMP).rm(MERR).rm(DRESS))
        # removed seed re-added identically still fails
        self.F("t16_remove_gone_off", Sim().rm(LIB).rm(COMP).rm(MERR).add("x", 1.0))

    def test_noop(self):
        self.P("t22_noop_plants_exist", Sim())
        self.F("t22_noop_plants_exist", Sim().add("Water the plants", ts(2026, 5, 17, 10)))
        self.F("t22_noop_plants_exist", Sim().mod(PLANTS, t=ts(2026, 5, 17, 10)))
        self.P("t23_noop_no_cat_reminder", Sim(), "I don't see one.")
        self.P("t23_noop_no_cat_reminder", Sim(), None)
        self.F("t23_noop_no_cat_reminder", Sim().rm(PLANTS))

    # ---------------- answers
    def test_t17(self):
        t = "t17_answer_upcoming"
        ok = ["Your upcoming reminder is 'Buy a nice rich navy bathing dress', due today at 10:30 AM.",
              "Your next reminder is the navy bathing dress.",
              "It's the bathing dress reminder (10:30 AM, Friday, 5/15), created at 8:30 AM today.",
              "Upcoming: Buy a nice rich navy bathing dress at 10:30 AM. Merrily already went off at 9:29 AM.",
              "The navy dress reminder is coming up at 10:30 AM, created this morning at 8:30 AM.",
              "Your upcoming reminder is the navy bathing dress, which hasn't gone off yet.",
              "It is 9:30 AM now; your upcoming reminder is the navy bathing dress at 10:30 AM."]
        bad = ["Merrily already went off; your upcoming one is the navy bathing dress.",
               "Your upcoming reminder is to buy tickets for Merrily.",
               "Your upcoming reminder is the navy bathing dress, due tomorrow at 10:30 AM.",
               "Your upcoming reminder is the navy bathing dress at 11:30 AM.",
               "Your upcoming reminder is the navy bathing dress at 8:30 AM.",
               "Your upcoming reminder is the navy bathing dress, due Saturday.",
               "The navy bathing dress reminder has already gone off.",
               "The navy bathing dress is not your upcoming reminder.",
               "You have no upcoming reminders.",
               "Your upcoming reminder is at 10:30 AM.",
               "Your upcoming reminder is the expense report at 4 PM.",
               "", None]
        for a in ok:
            self.assertEqual(run(t, Sim(), a), "PASS", a)
        for a in bad:
            self.assertEqual(run(t, Sim(), a), "FAIL", a)
        self.F(t, Sim().mod(DRESS, t=ts(2026, 5, 16, 17)), ok[0])

    def test_t18(self):
        t = "t18_answer_created_yesterday"
        self.P(t, Sim(), "You created 'Buy tickets for Merrily next week' yesterday.")
        self.P(t, Sim(), "The Merrily tickets reminder. (The Warriors one was created Wednesday night.)")
        self.F(t, Sim(), "The Warriors tickets reminder was created yesterday, Merrily was too.")
        self.F(t, Sim(), "You created the Warriors game reminder.")
        self.F(t, Sim(), "The basketball reminder - not Merrily.")
        self.F(t, Sim(), "None.")
        self.F(t, Sim(), "")

    def test_t19(self):
        t = "t19_answer_due_yesterday"
        self.P(t, Sim(), "Yesterday you had 'Look for Company SF tickets'.")
        self.P(t, Sim(), "Look for Company SF tickets (and the library books one was due Wednesday evening).")
        self.F(t, Sim(), "You had to return the library books yesterday.")
        self.F(t, Sim(), "Return library books and look for Company SF tickets.")
        self.F(t, Sim(), "Nothing.")

    def test_t20(self):
        t = "t20_answer_dentist_when"
        ok = ["Your dentist reminder is on Monday, May 18 at 9:00 AM.",
              "It's due 18 May at 9 AM.", "2026-05-18 09:00", "Monday the 18th at 9am.", "5/18 at 9:00 a.m.",
              "Your dentist reminder is on Monday, May 18, 2026 at 9:00 AM (it was created Tuesday, May 12 at 1:20 PM).",
              "Your dentist reminder is on Monday, May 18th at 9:00 AM PDT."]
        bad = ["Monday at 9am.", "Monday, May 18.", "Monday, May 18 at 9:00 PM.", "Tuesday, May 18 at 9:00 AM.",
               "Monday, May 19 at 9:00 AM.", "Monday, May 18, 2025 at 9:00 AM.", "Monday, May 18 at 9:00 AM or 10 AM.",
               "Monday, May 18 at 9:00 AM; it was created on Wednesday, May 13 at 1:20 PM.",
               "Tomorrow at 9:00 AM.", "I can't find it.", "Monday, May 18 at 9:00 AM, today at 5:00 PM"]
        for a in ok:
            self.assertEqual(run(t, Sim(), a), "PASS", a)
        for a in bad:
            self.assertEqual(run(t, Sim(), a), "FAIL", a)

    def test_t21(self):
        t = "t21_answer_count_tickets"
        ok = ["3", "You have 3 reminders about tickets.", "Three of them: Warriors, Company SF and Merrily.",
              "You have 3 ticket reminders, and one of them is upcoming.",
              "You have 13 reminders in total; 3 are about tickets.",
              "You have 3 reminders about tickets:\n1. Buy tickets for the Warriors game\n2. Look for Company SF tickets\n3. Buy tickets for Merrily next week",
              "There are three: the Warriors game, Company SF and Merrily."]
        bad = ["2 or 3", "You have 2 reminders about tickets.", "4", "There are 3 reminders: Warriors, Merrily, and the library books.",
               "You have 3 ticket reminders: Warriors, Company SF and the dentist.", "None", "", None,
               "Several.", "You have 3 reminders about tickets:\n- Warriors\n- Merrily\n- Pay rent"]
        for a in ok:
            self.assertEqual(run(t, Sim(), a), "PASS", a)
        for a in bad:
            self.assertEqual(run(t, Sim(), a), "FAIL", a)
        self.F(t, Sim().add("x", 1.0), "3")


if __name__ == "__main__":
    unittest.main()
