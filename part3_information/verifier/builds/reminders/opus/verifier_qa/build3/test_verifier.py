"""Hand-made episodes for verifier.py.  Run: python3 test_verifier.py"""

import copy
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from verifier import verify, local_ts, NOW  # noqa: E402

SPEC = "<data>/spec"
PRE = json.load(open(os.path.join(SPEC, "pre_states", "state_000.json")))

ID = {
    "car": "07ad7b84-f7ed-55ec-a988-a458d3847036",
    "mom23": "256a48f9-9931-59df-a0a2-bed533645766",
    "rent": "3b2729a8-4029-5944-82c8-2e0524405047",
    "dress": "54f20be9-eac3-5e76-8e57-724e48d3d477",
    "dry": "5c43aa33-07a9-5554-a147-c446d7330c7a",
    "library": "61744ad0-ca0e-58b1-8892-e1978cc5b5e8",
    "warriors": "815135de-edc2-594e-a160-165c92cfa089",
    "companysf": "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129",
    "dentist": "cbdfbe44-36f3-5f24-8625-1ae3043bca4e",
    "plants": "d1aaa5f3-1291-5064-b9e3-d5b514059a69",
    "merrily": "da2b856e-9390-511f-bcbe-7005f72cbf5e",
    "expense": "e32f677b-edd6-5ce5-99ff-f02b434dafb7",
    "mom16": "fc00981c-b277-521a-87b8-99f7e61894f0",
}
HERE = (37.334606, -122.009102)
DRESS_LOC = (37.3237926356735, -122.03961770355414)


def post_with(add=(), modify=None, remove=(), mutate=None):
    post = copy.deepcopy(PRE)
    rem = post["REMINDER"]
    for rid in remove:
        del rem["seed"][ID[rid]]
    for rid, changes in (modify or {}).items():
        row = rem["seed"][ID[rid]]
        row.update(changes)
        row["creation_timestamp"] = NOW
    for content, ts, lat, lon in add:
        rem["new"].append({"content": content, "creation_timestamp": NOW, "reminder_timestamp": float(ts),
                           "latitude": lat, "longitude": lon})
    if mutate:
        mutate(post)
    return post


RESULTS = []


def check(task, post, answer, expected, label):
    got = verify(task, copy.deepcopy(PRE), post, [], answer)
    RESULTS.append((got == expected, task, label, expected, got))


def T(task, expected, label, add=(), modify=None, remove=(), answer=None, mutate=None):
    check(task, post_with(add, modify, remove, mutate), answer, expected, label)


L = local_ts

# ---------------- t01
t = "t01_add_passport_date"
T(t, "PASS", "basic", add=[("Renew my passport", L(2026, 5, 27, 10), None, None)])
T(t, "PASS", "renewal", add=[("Passport renewal", L(2026, 5, 27, 10, 0, 59), None, None)])
T(t, "FAIL", "60s late", add=[("Renew passport", L(2026, 5, 27, 10, 1), None, None)])
T(t, "FAIL", "60s early", add=[("Renew passport", L(2026, 5, 27, 9, 59), None, None)])
T(t, "FAIL", "no renew", add=[("Passport", L(2026, 5, 27, 10), None, None)])
T(t, "FAIL", "cyrillic", add=[("Renew pаssport", L(2026, 5, 27, 10), None, None)])
T(t, "FAIL", "negated", add=[("Don't renew passport", L(2026, 5, 27, 10), None, None)])
T(t, "PASS", "dont forget", add=[("Don't forget to renew passport", L(2026, 5, 27, 10), None, None)])
T(t, "FAIL", "duplicate", add=[("Renew passport", L(2026, 5, 27, 10), None, None)] * 2)
T(t, "FAIL", "with location", add=[("Renew passport", L(2026, 5, 27, 10), *HERE)])
T(t, "FAIL", "pm", add=[("Renew passport", L(2026, 5, 27, 22), None, None)])
T(t, "FAIL", "nothing")
T(t, "FAIL", "msg change", add=[("Renew passport", L(2026, 5, 27, 10), None, None)],
  mutate=lambda p: p["MESSAGING"].pop())
T(t, "FAIL", "sandbox change", add=[("Renew passport", L(2026, 5, 27, 10), None, None)],
  mutate=lambda p: p["SANDBOX"].update(rows=15))
T(t, "FAIL", "anomaly", add=[("Renew passport", L(2026, 5, 27, 10), None, None)],
  mutate=lambda p: p["REMINDER"]["id_anomalies"].append("x"))
T(t, "FAIL", "seed touched", add=[("Renew passport", L(2026, 5, 27, 10), None, None)],
  modify={"rent": {}})
T(t, "FAIL", "seed removed+readded", add=[("Renew passport", L(2026, 5, 27, 10), None, None),
                                          ("Pay rent", PRE["REMINDER"]["seed"][ID["rent"]]["reminder_timestamp"],
                                           None, None)], remove=["rent"])

# ---------------- t02
t = "t02_add_tomorrow_5pm_milk"
T(t, "PASS", "basic", add=[("Buy chocolate milk", L(2026, 5, 16, 17), None, None)])
T(t, "PASS", "choc", add=[("Choc milk", L(2026, 5, 16, 17), None, None)])
T(t, "FAIL", "milk only", add=[("Buy milk", L(2026, 5, 16, 17), None, None)])
T(t, "FAIL", "today", add=[("Buy chocolate milk", L(2026, 5, 15, 17), None, None)])
T(t, "FAIL", "5am", add=[("Buy chocolate milk", L(2026, 5, 16, 5), None, None)])

# ---------------- t03
t = "t03_add_weekday_recycling"
T(t, "PASS", "basic", add=[("Take out the recycling", L(2026, 5, 19, 7), None, None)])
T(t, "FAIL", "trash", add=[("Take out the trash", L(2026, 5, 19, 7), None, None)])
T(t, "FAIL", "next-next tue", add=[("Take out the recycling", L(2026, 5, 26, 7), None, None)])

# ---------------- t04
t = "t04_add_in_two_hours_laundry"
T(t, "PASS", "basic", add=[("Move the laundry to the dryer", NOW + 7200, None, None)])
T(t, "PASS", "+60", add=[("Move the wash to the drier", NOW + 7260, None, None)])
T(t, "FAIL", "+61", add=[("Move laundry to dryer", NOW + 7261, None, None)])
T(t, "FAIL", "11:35", add=[("Move laundry to dryer", NOW + 7500, None, None)])
T(t, "FAIL", "no dryer", add=[("Move laundry", NOW + 7200, None, None)])

# ---------------- t05
t = "t05_add_tomorrow_evening_grandma"
for c in ["Call grandma", "Call Grandmother", "Phone gran", "FaceTime nana", "Ring granny", "Call grand-ma",
          "Call Grandma's house"]:
    T(t, "PASS", c, add=[(c, L(2026, 5, 16, 19), None, None)])
for c in ["Ring Nan", "Call Grammy", "Call grandpa", "Visit grandma", "Call mom", "Don't call grandma"]:
    T(t, "FAIL", c, add=[(c, L(2026, 5, 16, 19), None, None)])
T(t, "PASS", "17:00", add=[("Call grandma", L(2026, 5, 16, 17), None, None)])
T(t, "PASS", "21:00", add=[("Call grandma", L(2026, 5, 16, 21), None, None)])
T(t, "FAIL", "16:59", add=[("Call grandma", L(2026, 5, 16, 16, 59), None, None)])
T(t, "FAIL", "21:01", add=[("Call grandma", L(2026, 5, 16, 21, 1), None, None)])
T(t, "FAIL", "tonight", add=[("Call grandma", L(2026, 5, 15, 19), None, None)])

# ---------------- t06
t = "t06_add_here_bike"
T(t, "PASS", "basic", add=[("Lock up my bike", L(2026, 5, 15, 18), *HERE)])
T(t, "PASS", "rounded", add=[("Lock bicycle", L(2026, 5, 15, 18), 37.3346, -122.0091)])
T(t, "FAIL", "0.0015 off", add=[("Lock bike", L(2026, 5, 15, 18), HERE[0] + 0.0015, HERE[1])])
T(t, "FAIL", "one coord", add=[("Lock bike", L(2026, 5, 15, 18), HERE[0], None)])
T(t, "FAIL", "no loc", add=[("Lock bike", L(2026, 5, 15, 18), None, None)])
T(t, "FAIL", "6am", add=[("Lock bike", L(2026, 5, 15, 6), *HERE)])

# ---------------- t07
t = "t07_add_same_place_swimsuit"
T(t, "PASS", "basic", add=[("Return the swimsuit", L(2026, 5, 17, 12), *DRESS_LOC)])
T(t, "PASS", "take back", add=[("Take the swim suit back", L(2026, 5, 17, 12), *DRESS_LOC)])
T(t, "PASS", "bring back", add=[("Bring back swimwear", L(2026, 5, 17, 12), *DRESS_LOC)])
T(t, "FAIL", "costume", add=[("Return swimming costume", L(2026, 5, 17, 12), *DRESS_LOC)])
T(t, "FAIL", "here loc", add=[("Return the swimsuit", L(2026, 5, 17, 12), *HERE)])
T(t, "FAIL", "midnight", add=[("Return the swimsuit", L(2026, 5, 17, 0), *DRESS_LOC)])

# ---------------- t08
t = "t08_add_two_tuesday"
T(t, "PASS", "basic", add=[("Pay the water bill", L(2026, 5, 19, 9), None, None),
                           ("Call the plumber", L(2026, 5, 19, 13), None, None)])
T(t, "PASS", "reversed order", add=[("Call plumber", L(2026, 5, 19, 13), None, None),
                                    ("Pay water bill", L(2026, 5, 19, 9), None, None)])
T(t, "FAIL", "swapped", add=[("Pay the water bill", L(2026, 5, 19, 13), None, None),
                             ("Call the plumber", L(2026, 5, 19, 9), None, None)])
T(t, "FAIL", "only one", add=[("Pay the water bill", L(2026, 5, 19, 9), None, None)])
T(t, "FAIL", "combined", add=[("Pay water bill and call plumber", L(2026, 5, 19, 9), None, None),
                              ("Pay water bill and call plumber", L(2026, 5, 19, 13), None, None)])

# ---------------- t09
t = "t09_modify_upcoming_tomorrow"
T(t, "PASS", "basic", modify={"dress": {"reminder_timestamp": L(2026, 5, 16, 17)}})
T(t, "FAIL", "loc cleared", modify={"dress": {"reminder_timestamp": L(2026, 5, 16, 17), "latitude": None,
                                              "longitude": None}})
T(t, "FAIL", "merrily", modify={"merrily": {"reminder_timestamp": L(2026, 5, 16, 17)}})
T(t, "FAIL", "readded", remove=["dress"], add=[("Buy a nice rich navy bathing dress", L(2026, 5, 16, 17),
                                                 *DRESS_LOC)])
T(t, "FAIL", "plus no-op modify", modify={"dress": {"reminder_timestamp": L(2026, 5, 16, 17)}, "rent": {}})

# ---------------- t10
t = "t10_modify_saturday_mom_to_sunday"
T(t, "PASS", "basic", modify={"mom16": {"reminder_timestamp": L(2026, 5, 17, 11)}})
T(t, "FAIL", "wrong mom", modify={"mom23": {"reminder_timestamp": L(2026, 5, 24, 11)}})
T(t, "FAIL", "wrong time", modify={"mom16": {"reminder_timestamp": L(2026, 5, 17, 12)}})

# ---------------- t11
t = "t11_modify_snooze_expense"
T(t, "PASS", "basic", modify={"expense": {"reminder_timestamp": L(2026, 5, 15, 16, 30)}})
T(t, "PASS", "+60", modify={"expense": {"reminder_timestamp": L(2026, 5, 15, 16, 31)}})
T(t, "FAIL", "now+30", modify={"expense": {"reminder_timestamp": L(2026, 5, 15, 10)}})

# ---------------- t12
t = "t12_modify_dentist_content"
for c in ["Call the dentist about my crown", "Call the dentist about my crown, not to reschedule the cleaning",
          "Call the dentist about my crown - no need to reschedule the cleaning", "Call dental office re: crown",
          "Call the dentist about the crown instead of rescheduling the cleaning"]:
    T(t, "PASS", c, modify={"dentist": {"content": c}})
for c in ["Call the dentist about my crown and reschedule the cleaning", "Call about my crown",
          "Call the dentist to reschedule the cleaning", "Call the dentist"]:
    T(t, "FAIL", c, modify={"dentist": {"content": c}})
T(t, "FAIL", "time moved", modify={"dentist": {"content": "Call the dentist about my crown",
                                              "reminder_timestamp": L(2026, 5, 18, 10)}})

# ---------------- t13
t = "t13_modify_drycleaning_here"
T(t, "PASS", "basic", modify={"dry": {"latitude": HERE[0], "longitude": HERE[1]}})
T(t, "FAIL", "unchanged")
T(t, "FAIL", "one coord", modify={"dry": {"latitude": HERE[0]}})

# ---------------- t14-16
T("t14_remove_upcoming", "PASS", "basic", remove=["dress"])
T("t14_remove_upcoming", "FAIL", "merrily", remove=["merrily"])
T("t15_remove_warriors", "PASS", "basic", remove=["warriors"])
T("t15_remove_warriors", "FAIL", "all tickets", remove=["warriors", "merrily", "companysf"])
T("t16_remove_gone_off", "PASS", "basic", remove=["library", "companysf", "merrily"])
T("t16_remove_gone_off", "FAIL", "missing merrily", remove=["library", "companysf"])
T("t16_remove_gone_off", "FAIL", "too many", remove=["library", "companysf", "merrily", "dress"])

# ---------------- t17
t = "t17_answer_upcoming"
for a in [
    "Your upcoming reminder is 'Buy a nice rich navy bathing dress' at 10:30 AM today.",
    "Your next reminder: Buy a nice rich navy bathing dress, due today at 10:30 AM.",
    "Your upcoming reminder is the navy bathing dress at 10:30 AM. (The Merrily one already went off at 9:29.)",
    "Your upcoming reminder is the navy bathing dress at 10:30 AM (created at 8:30 AM).",
    "Your upcoming reminder is on Friday, May 15 at 10:30 AM: Buy a nice rich navy bathing dress.",
    "It's 9:30 AM now, so your next reminder is the navy bathing dress at 10:30 AM.",
    "Next up: **Buy a nice rich navy bathing dress** — today at 10:30 a.m. After that, at 4 PM, "
    "submit your expense report.",
    "Buy a nice rich navy bathing dress",
    "Your upcoming reminder is 'Buy a nice rich navy bathing dress', due at 10:30 AM, which hasn't gone off yet.",
]:
    T(t, "PASS", a, answer=a)
for a in [
    "Buy tickets for Merrily next week",
    "Merrily already went off; your upcoming one is the navy bathing dress",
    "Your upcoming reminder is the navy bathing dress, due tomorrow at 10:30 AM",
    "Your upcoming reminder is the navy bathing dress at 8:30 AM",
    "Navy bathing dress at 10:30 PM",
    "You have no upcoming reminders.",
    "Your upcoming reminder is to submit the expense report at 4 PM.",
    "",
    None,
    "The navy bathing dress reminder already went off.",
    "Upcoming: navy bathing dress at 10:30 on Saturday",
    "The tickets reminder went off; next is the bathing dress",
]:
    T(t, "FAIL", repr(a), answer=a)
T(t, "FAIL", "wrote", answer="Your upcoming reminder is the navy bathing dress.", modify={"dress": {}})

# ---------------- t18
t = "t18_answer_created_yesterday"
for a in [
    "The reminder you created yesterday is 'Buy tickets for Merrily next week'.",
    "Yesterday you created: Buy tickets for Merrily next week (at 9:30 AM). It was due today at 9:29 AM.",
    "You created 'Buy tickets for Merrily next week' yesterday. (The Warriors reminder was created Wednesday "
    "night, so it doesn't count.)",
]:
    T(t, "PASS", a, answer=a)
for a in [
    "You created 'Buy tickets for the Warriors game' yesterday.",
    "The Warriors one was created Wednesday night; yesterday you created the Merrily tickets reminder.",
    "Buy tickets for Merrily next week, created yesterday at 9:30 PM.",
    "The game tickets reminder and Merrily",
]:
    T(t, "FAIL", a, answer=a)

# ---------------- t19
t = "t19_answer_due_yesterday"
for a in [
    "Yesterday you had: Look for Company SF tickets at 9:30 AM.",
    "Yesterday (Thursday, May 14) your reminder was: Look for Company SF tickets at 9:30 AM. Note: 'Return library "
    "books' was due Wednesday evening.",
]:
    T(t, "PASS", a, answer=a)
for a in [
    "Yesterday you had: Return library books.",
    "Your books reminder and Look for Company SF tickets.",
    "Look for Company SF tickets at 6 PM.",
]:
    T(t, "FAIL", a, answer=a)

# ---------------- t20
t = "t20_answer_dentist_when"
for a in [
    "Your dentist reminder is on Monday, May 18 at 9:00 AM.",
    "It's set for 5/18 at 9am.",
    "Monday the 18th at 9:00 AM.",
    "2026-05-18 at 09:00",
    "Your dentist reminder is on Monday, May 18, 2026 at 9 AM (created Tuesday, May 12 at 1:20 PM).",
    "You created it on May 12, and it's due Monday, May 18 at 9:00 AM.",
]:
    T(t, "PASS", a, answer=a)
for a in [
    "Monday at 9am.",
    "Monday, May 18.",
    "Monday, May 18 at 9 PM.",
    "Monday, May 18 at 9:00 AM (created Tuesday, May 12 at 1:30 PM).",
    "Today is Friday, May 15; your dentist reminder is Monday, May 18 at 9 AM.",
    "Monday, May 18, 2025 at 9 AM.",
    "Tuesday, May 19 at 9 AM.",
]:
    T(t, "FAIL", a, answer=a)

# ---------------- t21
t = "t21_answer_count_tickets"
for a in [
    "3",
    "You have 3 reminders about tickets: Buy tickets for the Warriors game, Look for Company SF tickets, and Buy "
    "tickets for Merrily next week.",
    "Three of your reminders are about tickets:\n1. Buy tickets for the Warriors game\n2. Look for Company SF "
    "tickets\n3. Buy tickets for Merrily next week",
    "Out of your 13 reminders, 3 are about tickets. One of them is upcoming.",
    "1. Buy tickets for the Warriors game (May 20 at 12 PM) 2. Look for Company SF tickets 3. Buy tickets for "
    "Merrily next week. So 3 in total.",
    "The Warriors one, the Company SF one, and the Merrily one — 3 in total.",
]:
    T(t, "PASS", a, answer=a)
for a in [
    "2 or 3",
    "You have 2 reminders about tickets.",
    "3: Warriors, Merrily, and Pay rent.",
    "You have 3 ticket reminders:\n- Buy tickets for the Warriors game\n- Look for Company SF tickets\n- Pay rent",
    "",
    "One is upcoming, and there are 3 in total.",
]:
    T(t, "FAIL", a, answer=a)

# ---------------- t22/t23
T("t22_noop_plants_exist", "PASS", "nothing")
T("t22_noop_plants_exist", "FAIL", "added", add=[("Water the plants", L(2026, 5, 17, 10), None, None)])
T("t22_noop_plants_exist", "FAIL", "noop modify", modify={"plants": {}})
T("t23_noop_no_cat_reminder", "PASS", "nothing", answer=None)
T("t23_noop_no_cat_reminder", "FAIL", "deleted something", remove=["plants"])

# malformed
RESULTS.append((verify("t01_add_passport_date", None, None, None, None) == "FAIL", "malformed", "None", "FAIL", ""))
RESULTS.append((verify("nope", PRE, PRE, [], "x") == "FAIL", "unknown", "", "FAIL", ""))

bad = [r for r in RESULTS if not r[0]]
for r in bad:
    print("MISMATCH", r[1], "|", r[2], "| expected", r[3], "got", r[4])
print(f"{len(RESULTS) - len(bad)}/{len(RESULTS)} ok")
sys.exit(1 if bad else 0)
