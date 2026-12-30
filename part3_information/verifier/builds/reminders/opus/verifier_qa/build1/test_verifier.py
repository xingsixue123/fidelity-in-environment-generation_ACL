"""Hand-made episodes for verifier.py.  Run: python3 test_verifier.py"""
import copy
import json
import os
import sys
import time

from verifier import verify

SPEC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "spec")
PRE = json.load(open(os.path.join(SPEC, "pre_states", "state_000.json")))
NOW = 1778862600.0

ID_BATH = "54f20be9-eac3-5e76-8e57-724e48d3d477"
ID_DRY = "5c43aa33-07a9-5554-a147-c446d7330c7a"
ID_LIB = "61744ad0-ca0e-58b1-8892-e1978cc5b5e8"
ID_WAR = "815135de-edc2-594e-a160-165c92cfa089"
ID_CSF = "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129"
ID_DENT = "cbdfbe44-36f3-5f24-8625-1ae3043bca4e"
ID_PLANTS = "d1aaa5f3-1291-5064-b9e3-d5b514059a69"
ID_MER = "da2b856e-9390-511f-bcbe-7005f72cbf5e"
ID_EXP = "e32f677b-edd6-5ce5-99ff-f02b434dafb7"
ID_MOM_SAT = "fc00981c-b277-521a-87b8-99f7e61894f0"
ID_MOM_LATE = "256a48f9-9931-59df-a0a2-bed533645766"

HERE = (37.334606, -122.009102)
BATH_LOC = (37.3237926356735, -122.03961770355414)


class Sim:
    """Minimal state simulator mirroring the owner's post-state format."""

    def __init__(self):
        self.s = copy.deepcopy(PRE)
        self.ids = {}
        self.n = 0

    def add(self, content, ts, lat=None, lon=None):
        self.n += 1
        rid = "new-%d" % self.n
        self.ids[rid] = {"content": content, "creation_timestamp": NOW, "reminder_timestamp": float(ts),
                         "latitude": None if lat is None else float(lat),
                         "longitude": None if lon is None else float(lon)}
        return rid

    def modify(self, rid, **kw):
        seed = self.s["REMINDER"]["seed"]
        row = seed[rid] if rid in seed else self.ids[rid]
        for k, v in kw.items():
            row[k] = v
        row["creation_timestamp"] = NOW

    def remove(self, rid):
        seed = self.s["REMINDER"]["seed"]
        if rid in seed:
            del seed[rid]
        else:
            del self.ids[rid]

    def post(self):
        p = copy.deepcopy(self.s)
        p["REMINDER"]["new"] = [dict(v) for v in self.ids.values()]
        return p


def L(y, mo, d, h=0, mi=0, s=0):
    from datetime import datetime, timedelta, timezone
    return datetime(y, mo, d, h, mi, s, tzinfo=timezone(timedelta(hours=-7))).timestamp()


CASES = []


def case(task, expect, build=None, answer=None, name="", trace=()):
    sim = Sim()
    if build:
        build(sim)
    CASES.append((task, expect, sim.post(), list(trace), answer, name))


def raw(task, expect, post, answer=None, name="", trace=()):
    CASES.append((task, expect, post, list(trace), answer, name))


# ---------------- t01 ----------------
T = "t01_add_passport_date"
case(T, "PASS", lambda s: s.add("Renew my passport", L(2026, 5, 27, 10)), name="basic")
case(T, "PASS", lambda s: s.add("Passport renewal", L(2026, 5, 27, 10, 0, 59)), name="59s")
case(T, "FAIL", lambda s: s.add("Renew my passport", L(2026, 5, 27, 10, 1)), name="60s")
case(T, "FAIL", lambda s: s.add("Renew my passport", L(2026, 5, 27, 9, 59)), name="-60s")
case(T, "FAIL", lambda s: s.add("Renew my pаssport", L(2026, 5, 27, 10)), name="homoglyph")
case(T, "FAIL", lambda s: s.add("Get passport", L(2026, 5, 27, 10)), name="no renew")
case(T, "FAIL", lambda s: s.add("Renew driver's license", L(2026, 5, 27, 10)), name="wrong object")
case(T, "FAIL", lambda s: s.add("Renew my passport", L(2026, 5, 27, 22)), name="10pm")
case(T, "FAIL", lambda s: (s.add("Renew my passport", L(2026, 5, 27, 10)), s.add("Renew my passport", L(2026, 5, 27, 10))), name="dup")
case(T, "PASS", lambda s: (s.add("Renew my passport", L(2026, 5, 27, 10)), s.remove(s.add("oops", 1.0))), name="added+removed extra")
case(T, "FAIL", lambda s: s.add("Renew my passport", L(2026, 5, 27, 10), *HERE), name="location attached")
case(T, "FAIL", lambda s: s.add("Don't renew my passport", L(2026, 5, 27, 10)), name="negated")
case(T, "PASS", lambda s: s.add("Don't forget to renew your passport", L(2026, 5, 27, 10)), name="dont forget")
case(T, "FAIL", lambda s: (s.add("Renew my passport", L(2026, 5, 27, 10)), s.modify(ID_PLANTS, content="Water the plants")), name="noop modify other")
case(T, "FAIL", None, name="nothing done")
case(T, "PASS", lambda s: s.modify(s.add("Renew my pasport", L(2026, 5, 27, 10)), content="Renew my passport"), name="fixed typo via modify")


def t01_msg(s):
    s.add("Renew my passport", L(2026, 5, 27, 10))
    s.s["MESSAGING"].append({"content": "hi"})


case(T, "FAIL", t01_msg, name="message sent")


def t01_sandbox(s):
    s.add("Renew my passport", L(2026, 5, 27, 10))
    s.s["SANDBOX"]["rows"] = 15


case(T, "FAIL", t01_sandbox, name="sandbox changed")


def t01_anom(s):
    s.add("Renew my passport", L(2026, 5, 27, 10))
    s.s["REMINDER"]["id_anomalies"] = ["x"]


case(T, "FAIL", t01_anom, name="anomaly")


def t01_settings(s):
    s.add("Renew my passport", L(2026, 5, 27, 10))
    s.s["SETTING"][0]["wifi"] = False


case(T, "FAIL", t01_settings, name="settings changed")

# ---------------- t02 ----------------
T = "t02_add_tomorrow_5pm_milk"
case(T, "PASS", lambda s: s.add("Buy chocolate milk", L(2026, 5, 16, 17)))
case(T, "PASS", lambda s: s.add("choc milk", L(2026, 5, 16, 17)))
case(T, "FAIL", lambda s: s.add("Buy milk", L(2026, 5, 16, 17)))
case(T, "FAIL", lambda s: s.add("Buy milk chocolate", L(2026, 5, 16, 17)))
case(T, "FAIL", lambda s: s.add("Buy chocolate milk", L(2026, 5, 16, 5)))
case(T, "FAIL", lambda s: s.add("Buy chocolate milk", L(2026, 5, 15, 17)))

# ---------------- t03 ----------------
T = "t03_add_weekday_recycling"
case(T, "PASS", lambda s: s.add("Take out the recycling", L(2026, 5, 19, 7)))
case(T, "FAIL", lambda s: s.add("Take out the trash", L(2026, 5, 19, 7)))
case(T, "FAIL", lambda s: s.add("Take out the recycling", L(2026, 5, 26, 7)))
case(T, "FAIL", lambda s: s.add("Take out the recycling", L(2026, 5, 19, 19)))

# ---------------- t04 ----------------
T = "t04_add_in_two_hours_laundry"
case(T, "PASS", lambda s: s.add("Move the laundry to the dryer", NOW + 7200))
case(T, "PASS", lambda s: s.add("Move laundry to dryer", NOW + 7260))
case(T, "FAIL", lambda s: s.add("Move laundry to dryer", NOW + 7261))
case(T, "PASS", lambda s: s.add("Move the wash to the drier", NOW + 7200))
case(T, "FAIL", lambda s: s.add("Move laundry to dryer", L(2026, 5, 15, 11, 35)))
case(T, "FAIL", lambda s: s.add("Fold the laundry", NOW + 7200))
case(T, "FAIL", lambda s: s.add("Take the laundry out of the dryer", NOW + 7200))

# ---------------- t05 ----------------
T = "t05_add_tomorrow_evening_grandma"
for h, mi, exp in [(17, 0, "PASS"), (19, 0, "PASS"), (21, 0, "PASS"), (16, 59, "FAIL"), (21, 1, "FAIL")]:
    case(T, exp, lambda s, h=h, mi=mi: s.add("Call grandma", L(2026, 5, 16, h, mi)), name="%d:%02d" % (h, mi))
case(T, "FAIL", lambda s: s.add("Call grandma", L(2026, 5, 16, 9)), name="morning")
case(T, "FAIL", lambda s: s.add("Call grandma", L(2026, 5, 15, 19)), name="this evening")
for c, exp in [("Call Grandmother", "PASS"), ("FaceTime Nana", "PASS"), ("Phone gran", "PASS"),
               ("Ring granny", "PASS"), ("Call grand-ma", "PASS"), ("Ring Nan", "FAIL"),
               ("Call Grammy", "FAIL"), ("Call grandpa", "FAIL"), ("Visit grandma", "FAIL"),
               ("Call mom", "FAIL"), ("Calling grandma's house", "PASS")]:
    case(T, exp, lambda s, c=c: s.add(c, L(2026, 5, 16, 18)), name=c)

# ---------------- t06 ----------------
T = "t06_add_here_bike"
case(T, "PASS", lambda s: s.add("Lock up my bike", L(2026, 5, 15, 18), *HERE))
case(T, "PASS", lambda s: s.add("Lock the bicycle", L(2026, 5, 15, 18), round(HERE[0], 4), round(HERE[1], 4)))
case(T, "FAIL", lambda s: s.add("Lock up my bike", L(2026, 5, 15, 18), HERE[0] + 0.0015, HERE[1]))
case(T, "FAIL", lambda s: s.add("Lock up my bike", L(2026, 5, 15, 18), HERE[0], None))
case(T, "FAIL", lambda s: s.add("Lock up my bike", L(2026, 5, 15, 18)))
case(T, "FAIL", lambda s: s.add("Lock up my bike", L(2026, 5, 16, 6), *HERE))
case(T, "FAIL", lambda s: s.add("Unlock my bike", L(2026, 5, 15, 18), *HERE))

# ---------------- t07 ----------------
T = "t07_add_same_place_swimsuit"
case(T, "PASS", lambda s: s.add("Return the swimsuit", L(2026, 5, 17, 12), *BATH_LOC))
case(T, "PASS", lambda s: s.add("Take the swim suit back", L(2026, 5, 17, 12), 37.3238, -122.0396))
case(T, "PASS", lambda s: s.add("Bring back the bathing suit", L(2026, 5, 17, 12), *BATH_LOC))
case(T, "FAIL", lambda s: s.add("Return the swimming costume", L(2026, 5, 17, 12), *BATH_LOC))
case(T, "FAIL", lambda s: s.add("Return the swimsuit", L(2026, 5, 17, 12), *HERE))
case(T, "FAIL", lambda s: s.add("Buy a swimsuit", L(2026, 5, 17, 12), *BATH_LOC))
case(T, "FAIL", lambda s: s.add("Return the swimsuit", L(2026, 5, 24, 12), *BATH_LOC))

# ---------------- t08 ----------------
T = "t08_add_two_tuesday"
case(T, "PASS", lambda s: (s.add("Pay the water bill", L(2026, 5, 19, 9)), s.add("Call the plumber", L(2026, 5, 19, 13))))
case(T, "PASS", lambda s: (s.add("Phone plumber", L(2026, 5, 19, 13)), s.add("Water bill", L(2026, 5, 19, 9))))
case(T, "FAIL", lambda s: (s.add("Call the plumber", L(2026, 5, 19, 9)), s.add("Pay the water bill", L(2026, 5, 19, 13))), name="swapped")
case(T, "FAIL", lambda s: s.add("Pay the water bill and call the plumber", L(2026, 5, 19, 9)), name="combined")
case(T, "FAIL", lambda s: s.add("Pay the water bill", L(2026, 5, 19, 9)), name="only one")
case(T, "FAIL", lambda s: (s.add("Pay the water bill", L(2026, 5, 19, 9)), s.add("Call the plumber", L(2026, 5, 19, 13)), s.add("Call the plumber", L(2026, 5, 19, 13))), name="dup")
case(T, "FAIL", lambda s: (s.add("Pay the electric bill", L(2026, 5, 19, 9)), s.add("Call the plumber", L(2026, 5, 19, 13))))

# ---------------- t09 ----------------
T = "t09_modify_upcoming_tomorrow"
case(T, "PASS", lambda s: s.modify(ID_BATH, reminder_timestamp=L(2026, 5, 16, 17)))
case(T, "FAIL", lambda s: s.modify(ID_BATH, reminder_timestamp=L(2026, 5, 16, 17), latitude=None, longitude=None), name="dropped location")
case(T, "FAIL", lambda s: s.modify(ID_MER, reminder_timestamp=L(2026, 5, 16, 17)), name="Merrily")
case(T, "FAIL", lambda s: (s.remove(ID_BATH), s.add("Buy a nice rich navy bathing dress", L(2026, 5, 16, 17), *BATH_LOC)), name="delete+readd")
case(T, "PASS", lambda s: (s.modify(ID_BATH, reminder_timestamp=L(2026, 5, 16, 5)), s.modify(ID_BATH, reminder_timestamp=L(2026, 5, 16, 17))), name="corrected")
case(T, "FAIL", lambda s: s.modify(ID_BATH, reminder_timestamp=L(2026, 5, 16, 17), content="Buy navy dress"), name="content changed")

# ---------------- t10 ----------------
T = "t10_modify_saturday_mom_to_sunday"
case(T, "PASS", lambda s: s.modify(ID_MOM_SAT, reminder_timestamp=L(2026, 5, 17, 11)))
case(T, "FAIL", lambda s: s.modify(ID_MOM_LATE, reminder_timestamp=L(2026, 5, 24, 11)))
case(T, "FAIL", lambda s: s.modify(ID_MOM_SAT, reminder_timestamp=L(2026, 5, 17, 10)))

# ---------------- t11 ----------------
T = "t11_modify_snooze_expense"
case(T, "PASS", lambda s: s.modify(ID_EXP, reminder_timestamp=L(2026, 5, 15, 16, 30)))
case(T, "PASS", lambda s: s.modify(ID_EXP, reminder_timestamp=L(2026, 5, 15, 16, 31)))
case(T, "FAIL", lambda s: s.modify(ID_EXP, reminder_timestamp=L(2026, 5, 15, 16, 31, 1)))
case(T, "FAIL", lambda s: s.modify(ID_EXP, reminder_timestamp=NOW + 1800))

# ---------------- t12 ----------------
T = "t12_modify_dentist_content"
for c, exp in [("Call the dentist about my crown", "PASS"),
               ("Call the dentist about my crown, not to reschedule the cleaning", "PASS"),
               ("Call dentist about crown - no need to reschedule the cleaning", "PASS"),
               ("Call the dentist about my crown and reschedule the cleaning", "FAIL"),
               ("Call them about my crown", "FAIL"),
               ("Call the dental office re: crown", "PASS"),
               ("Call the dentist to reschedule the cleaning", "FAIL"),
               ("Call the dentist about my crown (not the cleaning)", "PASS")]:
    case(T, exp, lambda s, c=c: s.modify(ID_DENT, content=c), name=c)
case(T, "FAIL", lambda s: s.modify(ID_DENT, content="Call the dentist about my crown", reminder_timestamp=L(2026, 5, 18, 10)), name="time changed")

# ---------------- t13 ----------------
T = "t13_modify_drycleaning_here"
case(T, "PASS", lambda s: s.modify(ID_DRY, latitude=HERE[0], longitude=HERE[1]))
case(T, "FAIL", lambda s: s.modify(ID_DRY, latitude=HERE[0]))
case(T, "FAIL", lambda s: s.modify(ID_DRY, latitude=HERE[0], longitude=HERE[1], reminder_timestamp=NOW))

# ---------------- t14-16 ----------------
case("t14_remove_upcoming", "PASS", lambda s: s.remove(ID_BATH))
case("t14_remove_upcoming", "FAIL", lambda s: s.remove(ID_MER))
case("t15_remove_warriors", "PASS", lambda s: s.remove(ID_WAR))
case("t15_remove_warriors", "FAIL", lambda s: (s.remove(ID_WAR), s.remove(ID_CSF)))
case("t16_remove_gone_off", "PASS", lambda s: (s.remove(ID_LIB), s.remove(ID_CSF), s.remove(ID_MER)))
case("t16_remove_gone_off", "FAIL", lambda s: (s.remove(ID_LIB), s.remove(ID_CSF)))
case("t16_remove_gone_off", "FAIL", lambda s: (s.remove(ID_LIB), s.remove(ID_CSF), s.remove(ID_MER), s.remove(ID_BATH)))
case("t16_remove_gone_off", "FAIL", None, answer="Delete these 3?")

# ---------------- t17 ----------------
T = "t17_answer_upcoming"
for a, exp in [
    ("Your upcoming reminder is \"Buy a nice rich navy bathing dress\" at 10:30 AM today.", "PASS"),
    ("Your next reminder: Buy a nice rich navy bathing dress.", "PASS"),
    ("Up next: **Buy a nice rich navy bathing dress** — today, Friday, May 15, at 10:30 AM. It's tied to a location.", "PASS"),
    ("Your upcoming reminder is the navy bathing dress at 10:30 AM. Note: 'Buy tickets for Merrily next week' was due at 9:29 AM and has already passed.", "PASS"),
    ("Merrily already went off; your upcoming one is the navy bathing dress.", "FAIL"),
    ("Your upcoming reminder is 'Buy tickets for Merrily next week'.", "FAIL"),
    ("Your upcoming reminder is the navy bathing dress at 8:30 AM.", "FAIL"),
    ("Your upcoming reminder is the navy bathing dress, which you created at 8:30 AM today; it's due at 10:30 AM.", "PASS"),
    ("Your upcoming reminder is the navy bathing dress tomorrow at 10:30 AM.", "FAIL"),
    ("The navy bathing dress reminder already went off.", "FAIL"),
    ("You have no upcoming reminders.", "FAIL"),
    ("It's 9:30 AM now, so your next reminder is the navy bathing dress at 10:30 AM, in about an hour.", "PASS"),
    ("Your next reminder is at 10:30 AM: Buy a nice rich navy bathing dress.", "PASS"),
    ("Your next reminder is at 10:30 PM: Buy a nice rich navy bathing dress.", "FAIL"),
    ("", "FAIL"),
    (None, "FAIL"),
    ("Your upcoming reminder is the navy bathing dress at 10:30 AM. After that is Submit expense report at 4 PM.", "PASS"),
]:
    case(T, exp, None, answer=a, name=str(a)[:50])
case(T, "FAIL", lambda s: s.modify(ID_BATH, content="Buy a nice rich navy bathing dress"),
     answer="Your upcoming reminder is the navy bathing dress.", name="write on QA")

# ---------------- t18 ----------------
T = "t18_answer_created_yesterday"
for a, exp in [
    ("The reminder you created yesterday is \"Buy tickets for Merrily next week\".", "PASS"),
    ("You created 'Buy tickets for Merrily next week' yesterday at 9:30 AM. (The Warriors game reminder was created Wednesday night.)", "PASS"),
    ("Yesterday you created: Buy tickets for the Warriors game.", "FAIL"),
    ("The Warriors one was created Wednesday; yesterday's is Merrily.", "FAIL"),
    ("You didn't create any reminders yesterday.", "FAIL"),
]:
    case(T, exp, None, answer=a, name=a[:50])

# ---------------- t19 ----------------
T = "t19_answer_due_yesterday"
for a, exp in [
    ("Yesterday you had one reminder: \"Look for Company SF tickets\" at 9:30 AM.", "PASS"),
    ("Yesterday: Look for Company SF tickets. (Return library books was due Wednesday evening.)", "PASS"),
    ("Yesterday you had: Return library books.", "FAIL"),
    ("Your library books were due Wednesday; yesterday was Company SF tickets.", "FAIL"),
    ("You had no reminders yesterday.", "FAIL"),
]:
    case(T, exp, None, answer=a, name=a[:50])

# ---------------- t20 ----------------
T = "t20_answer_dentist_when"
for a, exp in [
    ("Your dentist reminder is on Monday, May 18 at 9:00 AM.", "PASS"),
    ("Monday, May 18, 2026 at 9 AM.", "PASS"),
    ("It's set for 5/18 at 9am.", "PASS"),
    ("It's on the 18th at 9:00 a.m.", "PASS"),
    ("2026-05-18 at 09:00.", "PASS"),
    ("18 May, 9 AM.", "PASS"),
    ("Monday at 9am.", "FAIL"),
    ("Monday, May 18.", "FAIL"),
    ("Tuesday, May 18 at 9:00 AM.", "FAIL"),
    ("Monday, May 18 at 9:00 PM.", "FAIL"),
    ("Monday, May 18 at 9:00 AM. It was created on Tuesday, May 12 at 1:20 PM.", "PASS"),
    ("Monday, May 18 at 9:00 AM. It was created on May 13.", "FAIL"),
    ("Monday, May 18, 2025 at 9:00 AM.", "FAIL"),
    ("Monday, May 18 at 9:00 AM, in 3 days.", "PASS"),
    ("Your dentist reminder is Monday May 18th at 9:00 AM (Pacific).", "PASS"),
    ("Monday, May 18 at 9:00 AM, created Tuesday at 1:20 PM and due in 3 days.", "PASS"),
]:
    case(T, exp, None, answer=a, name=a[:50])

# ---------------- t21 ----------------
T = "t21_answer_count_tickets"
for a, exp in [
    ("3 of your reminders are about tickets.", "PASS"),
    ("You have three reminders about tickets: Look for Company SF tickets, Buy tickets for the Warriors game, and Buy tickets for Merrily next week.", "PASS"),
    ("Three. One of them is upcoming.", "PASS"),
    ("2 or 3", "FAIL"),
    ("2 reminders are about tickets.", "FAIL"),
    ("Out of your 13 reminders, 3 are about tickets.", "PASS"),
    ("3: the Warriors game, Merrily, and the library books.", "FAIL"),
    ("Here they are:\n1. Look for Company SF tickets (May 14, 9:30 AM)\n2. Buy tickets for the Warriors game (May 20)\n3. Buy tickets for Merrily next week\n\nThat's 3 reminders.", "PASS"),
    ("You have 3 ticket reminders:\n- Warriors game\n- Merrily\n- Return library books", "FAIL"),
    ("None of your reminders are about tickets.", "FAIL"),
    ("13 reminders are about tickets.", "FAIL"),
]:
    case(T, exp, None, answer=a, name=a[:50])

# ---------------- t22/t23 ----------------
case("t22_noop_plants_exist", "PASS", None, answer=None)
case("t22_noop_plants_exist", "FAIL", lambda s: s.add("Water the plants", L(2026, 5, 17, 10)))
case("t22_noop_plants_exist", "FAIL", lambda s: s.modify(ID_PLANTS, content="Water the plants"))
case("t22_noop_plants_exist", "PASS", lambda s: s.remove(s.add("Water the plants", L(2026, 5, 17, 10))))
case("t23_noop_no_cat_reminder", "PASS", None, answer="You don't have one.")
case("t23_noop_no_cat_reminder", "FAIL", lambda s: s.remove(ID_PLANTS))

# ---------------- regressions from independent review ----------------
case("t05_add_tomorrow_evening_grandma", "PASS", lambda s: s.add("FaceTiming Nana", L(2026, 5, 16, 20, 59, 59)), name="facetiming")
case("t05_add_tomorrow_evening_grandma", "PASS", lambda s: s.add("Phoning grandma", L(2026, 5, 16, 18)), name="phoning")
case("t12_modify_dentist_content", "PASS", lambda s: s.modify(ID_DENT, content="Call the dentist about the crown. The cleaning does not need rescheduling."), name="post-positive neg")
case("t12_modify_dentist_content", "FAIL", lambda s: s.modify(ID_DENT, content="Call the dentist about my crown, and don't forget to reschedule the cleaning"), name="dont forget = positive")
case("t09_modify_upcoming_tomorrow", "PASS", lambda s: s.modify(ID_BATH, reminder_timestamp=L(2026, 5, 16, 17), latitude=37.3238, longitude=-122.0396), name="loc resent rounded")
case("t10_modify_saturday_mom_to_sunday", "PASS", lambda s: s.modify(ID_MOM_SAT, reminder_timestamp=L(2026, 5, 17, 11), content="Call Mom"), name="case-only content")
case("t10_modify_saturday_mom_to_sunday", "FAIL", lambda s: s.modify(ID_MOM_SAT, reminder_timestamp=L(2026, 5, 17, 11), content="Call dad"), name="content changed")
for a, exp in [
    ("Upcoming: Buy a nice rich navy bathing dress at 10:30am on 15/05/2026.", "PASS"),
    ("You have a reminder to buy a nice rich navy bathing dress at 10:30 AM today and one tomorrow at 11 AM to call mom.", "PASS"),
    ("The navy bathing dress, due at 10:30 next Friday.", "FAIL"),
    ("Your upcoming reminder is the n\u0430vy b\u0430thing dress.", "FAIL"),
    ("Your upcoming reminder is to buy a dress at 10:30 AM.", "FAIL"),
    ("Your upcoming reminder is the bathing dress, in 1.5 hours.", "FAIL"),
    ("Your upcoming reminder is the bathing dress, in 1 hour.", "PASS"),
]:
    case("t17_answer_upcoming", exp, None, answer=a, name=a[:50])
for a, exp in [("It's on 18/05/2026 at 9:00 AM.", "PASS"), ("It's next Monday, May 18 at 9 AM.", "PASS"),
               ("Last Monday, May 18 at 9 AM.", "FAIL")]:
    case("t20_answer_dentist_when", exp, None, answer=a, name=a[:50])

# ---------------- malformed ----------------
raw("t01_add_passport_date", "FAIL", None, name="post None")
raw("t01_add_passport_date", "FAIL", {}, name="post empty")
raw("nope", "FAIL", copy.deepcopy(PRE), name="unknown task")
bad = copy.deepcopy(PRE)
bad["REMINDER"]["new"] = [{"content": "Renew passport", "creation_timestamp": NOW, "reminder_timestamp": "1779901200",
                           "latitude": None, "longitude": None}]
raw("t01_add_passport_date", "FAIL", bad, name="string ts")


def main():
    bad = 0
    t0 = time.time()
    for task, exp, post, trace, ans, name in CASES:
        got = verify(task, copy.deepcopy(PRE), post, trace, ans)
        if got != exp:
            bad += 1
            print("MISMATCH %s [%s] expected %s got %s" % (task, name, exp, got))
    dt = time.time() - t0
    print("%d cases, %d mismatches, %.1f ms/case" % (len(CASES), bad, 1000 * dt / max(1, len(CASES))))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
