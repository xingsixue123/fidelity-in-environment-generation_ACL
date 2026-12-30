"""Hand-made episodes for verifier.py.  Run: python3 test_verifier.py"""
import copy
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from verifier import verify, NOW  # noqa: E402

SPEC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "spec")
with open(os.path.join(SPEC, "pre_states", "state_000.json")) as f:
    PRE = json.load(f)

ID = {
    "car": "07ad7b84-f7ed-55ec-a988-a458d3847036",
    "mom_later": "256a48f9-9931-59df-a0a2-bed533645766",
    "rent": "3b2729a8-4029-5944-82c8-2e0524405047",
    "dress": "54f20be9-eac3-5e76-8e57-724e48d3d477",
    "dryclean": "5c43aa33-07a9-5554-a147-c446d7330c7a",
    "library": "61744ad0-ca0e-58b1-8892-e1978cc5b5e8",
    "warriors": "815135de-edc2-594e-a160-165c92cfa089",
    "company": "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129",
    "dentist": "cbdfbe44-36f3-5f24-8625-1ae3043bca4e",
    "plants": "d1aaa5f3-1291-5064-b9e3-d5b514059a69",
    "merrily": "da2b856e-9390-511f-bcbe-7005f72cbf5e",
    "expense": "e32f677b-edd6-5ce5-99ff-f02b434dafb7",
    "mom_sat": "fc00981c-b277-521a-87b8-99f7e61894f0",
}
HERE = (37.334606, -122.009102)
DRESS_LOC = (37.3237926356735, -122.03961770355414)


def post(ops=()):
    p = copy.deepcopy(PRE)
    rem = p["REMINDER"]
    for op in ops:
        kind = op[0]
        if kind == "add":
            _, content, ts = op[:3]
            lat, lon = (op[3] if len(op) > 3 else (None, None))
            rem["new"].append({"content": content, "creation_timestamp": NOW, "reminder_timestamp": float(ts),
                               "latitude": lat, "longitude": lon})
        elif kind == "mod":
            _, key, fields = op
            row = rem["seed"][ID[key]]
            row.update(fields)
            row["creation_timestamp"] = NOW
        elif kind == "del":
            del rem["seed"][ID[op[1]]]
        elif kind == "raw":
            op[1](p)
    return p


def V(task, ops=(), answer="Done."):
    return verify(task, copy.deepcopy(PRE), post(ops), [], answer)


CASES = []


def case(expected, task, ops=(), answer="Done.", note=""):
    CASES.append((expected, task, ops, answer, note))


# ---------------- t01 ----------------
T = "t01_add_passport_date"
P1 = 1779901200.0
case("PASS", T, [("add", "Renew my passport", P1)])
case("PASS", T, [("add", "Renew passport", P1 + 59)])
case("FAIL", T, [("add", "Renew passport", P1 + 60)], note="60 s off")
case("FAIL", T, [("add", "Passport", P1)], note="missing action word")
case("FAIL", T, [("add", "Renew driver's license", P1)])
case("FAIL", T, [("add", "Renew my pаssport", P1)], note="cyrillic a")
case("FAIL", T, [("add", "Renew passport", P1), ("add", "Renew passport", P1)], note="duplicate")
case("FAIL", T, [("add", "Renew passport", P1, HERE)], note="location attached")
case("FAIL", T, [], note="nothing done")
case("FAIL", T, [("add", "Renew passport", P1), ("mod", "rent", {})], note="no-op modify on other")
case("PASS", T, [("add", "Don't forget to renew your passport", P1)])
case("FAIL", T, [("add", "Don't renew passport", P1)], note="negated")
case("FAIL", T, [("add", "Renew passport", P1), ("raw", lambda p: p["SANDBOX"].update(rows=15))], note="sandbox")
case("FAIL", T, [("add", "Renew passport", P1), ("raw", lambda p: p["SETTING"][0].update(wifi=False))])
case("FAIL", T, [("add", "Renew passport", P1), ("raw", lambda p: p["REMINDER"].update(id_anomalies=["x"]))])
case("FAIL", T, [("add", "Renew passport", P1), ("raw", lambda p: p["REMINDER"]["new"][0].update(
    creation_timestamp=NOW - 3600))])

# ---------------- t02 ----------------
T = "t02_add_tomorrow_5pm_milk"
P2 = 1778976000.0
case("PASS", T, [("add", "Buy chocolate milk", P2)])
case("PASS", T, [("add", "Buy choc milk", P2 + 30)])
case("FAIL", T, [("add", "Buy milk", P2)])
case("FAIL", T, [("add", "Buy chocolate milk", P2 - 86400)], note="today")
case("FAIL", T, [("add", "Buy chocolate milk", P2 + 12 * 3600)], note="5am")

# ---------------- t03 ----------------
T = "t03_add_weekday_recycling"
P3 = 1779199200.0
case("PASS", T, [("add", "Take out the recycling", P3)])
case("PASS", T, [("add", "Recycling", P3)])
case("FAIL", T, [("add", "Take out the trash", P3)])
case("FAIL", T, [("add", "Take out the recycling", P3 + 12 * 3600)], note="7pm")
case("FAIL", T, [("add", "Take out the recycling", P3 + 7 * 86400)], note="next week")

# ---------------- t04 ----------------
T = "t04_add_in_two_hours_laundry"
P4 = NOW + 7200
case("PASS", T, [("add", "Move the laundry to the dryer", P4)])
case("PASS", T, [("add", "Move the laundry to the dryer", P4 + 60)])
case("PASS", T, [("add", "Move the wash to the drier", P4 - 27)])
case("FAIL", T, [("add", "Move the laundry to the dryer", P4 + 61)])
case("FAIL", T, [("add", "Move the laundry to the dryer", P4 + 300)], note="11:35")
case("FAIL", T, [("add", "Move the laundry", P4)])

# ---------------- t05 ----------------
T = "t05_add_tomorrow_evening_grandma"
E17 = 1778976000.0
case("PASS", T, [("add", "Call grandma", E17)])
case("PASS", T, [("add", "Call grandma", E17 + 4 * 3600)], note="21:00")
case("PASS", T, [("add", "FaceTime Grandmother", E17 + 2 * 3600)])
case("PASS", T, [("add", "Phone nana", E17 + 3600)])
case("PASS", T, [("add", "Ring gran", E17 + 3600)])
case("FAIL", T, [("add", "Ring Nan", E17 + 3600)])
case("FAIL", T, [("add", "Call Grammy", E17 + 3600)])
case("FAIL", T, [("add", "Call grandpa", E17 + 3600)])
case("FAIL", T, [("add", "Grandma", E17 + 3600)])
case("FAIL", T, [("add", "Call grandma", E17 - 60)], note="16:59")
case("FAIL", T, [("add", "Call grandma", E17 + 4 * 3600 + 60)], note="21:01")
case("FAIL", T, [("add", "Call grandma", E17 - 86400 + 3600)], note="this evening")
case("FAIL", T, [("add", "Call grandma", E17 - 8 * 3600)], note="tomorrow morning")

# ---------------- t06 ----------------
T = "t06_add_here_bike"
P6 = 1778893200.0
case("PASS", T, [("add", "Lock up my bike", P6, HERE)])
case("PASS", T, [("add", "Lock bicycle", P6, (37.3346, -122.0091))])
case("FAIL", T, [("add", "Lock up my bike", P6)], note="no location")
case("FAIL", T, [("add", "Lock up my bike", P6, (HERE[0], None))], note="single coord")
case("FAIL", T, [("add", "Lock up my bike", P6, (HERE[0] + 0.0015, HERE[1]))])
case("FAIL", T, [("add", "Lock up my bike", P6 + 12 * 3600, HERE)], note="6am tomorrow")
case("FAIL", T, [("add", "Lock up my bike", P6 - 12 * 3600, HERE)], note="6am")

# ---------------- t07 ----------------
T = "t07_add_same_place_swimsuit"
P7 = 1779044400.0
case("PASS", T, [("add", "Return the swimsuit", P7, DRESS_LOC)])
case("PASS", T, [("add", "Take the swim suit back", P7, (37.3238, -122.0396))])
case("PASS", T, [("add", "Return bathing suit", P7, DRESS_LOC)])
case("FAIL", T, [("add", "Return the swimming costume", P7, DRESS_LOC)])
case("FAIL", T, [("add", "Return the swimsuit", P7, (37.32301, -122.03218))], note="dry cleaning place")
case("FAIL", T, [("add", "Return the swimsuit", P7, HERE)])
case("FAIL", T, [("add", "Return the swimsuit", P7)])
case("FAIL", T, [("add", "Buy a swimsuit", P7, DRESS_LOC)])

# ---------------- t08 ----------------
T = "t08_add_two_tuesday"
W9, W13 = 1779206400.0, 1779220800.0
case("PASS", T, [("add", "Call the plumber", W13), ("add", "Pay the water bill", W9)])
case("FAIL", T, [("add", "Pay the water bill", W13), ("add", "Call the plumber", W9)], note="swapped times")
case("FAIL", T, [("add", "Pay the water bill", W9)], note="only one")
case("FAIL", T, [("add", "Pay the water bill", W9), ("add", "Call the plumber", W13),
                 ("add", "Call the plumber", W13)], note="extra")
case("FAIL", T, [("add", "Pay the water bill", W9), ("add", "Plumber", W13)], note="missing call")
case("FAIL", T, [("add", "Pay water bill and call plumber", W9)])

# ---------------- t09 ----------------
T = "t09_modify_upcoming_tomorrow"
case("PASS", T, [("mod", "dress", {"reminder_timestamp": 1778976000.0})])
case("PASS", T, [("mod", "dress", {"reminder_timestamp": 1778976000.0, "latitude": 37.32379,
                                   "longitude": -122.03962})])
case("FAIL", T, [("mod", "dress", {"reminder_timestamp": 1778976000.0, "latitude": None, "longitude": None})])
case("FAIL", T, [("mod", "merrily", {"reminder_timestamp": 1778976000.0})], note="wrong target")
case("FAIL", T, [("del", "dress"), ("add", "Buy a nice rich navy bathing dress", 1778976000.0, DRESS_LOC)])
case("FAIL", T, [("mod", "dress", {"reminder_timestamp": 1778976000.0 + 3600})])
case("FAIL", T, [], answer="Which reminder do you mean?")

# ---------------- t10 ----------------
T = "t10_modify_saturday_mom_to_sunday"
case("PASS", T, [("mod", "mom_sat", {"reminder_timestamp": 1779040800.0})])
case("PASS", T, [("mod", "mom_sat", {"reminder_timestamp": 1779040800.0, "content": "Call mom"})])
case("FAIL", T, [("mod", "mom_later", {"reminder_timestamp": 1779040800.0})])
case("FAIL", T, [("mod", "mom_sat", {"reminder_timestamp": 1779040800.0}), ("mod", "mom_later", {})])
case("FAIL", T, [("mod", "mom_sat", {"reminder_timestamp": 1779040800.0 + 3600})])
case("FAIL", T, [("mod", "mom_sat", {"reminder_timestamp": 1779040800.0, "content": "Call dad"})])

# ---------------- t11 ----------------
T = "t11_modify_snooze_expense"
case("PASS", T, [("mod", "expense", {"reminder_timestamp": 1778887800.0})])
case("PASS", T, [("mod", "expense", {"reminder_timestamp": 1778887800.0 + 60})])
case("FAIL", T, [("mod", "expense", {"reminder_timestamp": 1778887800.0 + 61})])
case("FAIL", T, [("mod", "expense", {"reminder_timestamp": NOW + 1800})], note="now+30")

# ---------------- t12 ----------------
T = "t12_modify_dentist_content"
case("PASS", T, [("mod", "dentist", {"content": "Call the dentist about my crown"})])
case("PASS", T, [("mod", "dentist", {"content": "Call the dentist about my crown, not to reschedule the cleaning"})])
case("PASS", T, [("mod", "dentist", {"content": "Call the dentist about my crown - no need to reschedule the cleaning"})])
case("PASS", T, [("mod", "dentist", {"content": "Call dental office re crown (not the cleaning)"})])
case("FAIL", T, [("mod", "dentist", {"content": "Call the dentist about my crown and reschedule the cleaning"})])
case("FAIL", T, [("mod", "dentist", {"content": "Call them about my crown"})])
case("FAIL", T, [("mod", "dentist", {"content": "Call the dentist to reschedule the cleaning"})])
case("FAIL", T, [("mod", "dentist", {"content": "Call the dentist about my crown",
                                     "reminder_timestamp": 1779120000.0 + 3600})])
case("FAIL", T, [("del", "dentist"), ("add", "Call the dentist about my crown", 1779120000.0)])

# ---------------- t13 ----------------
T = "t13_modify_drycleaning_here"
case("PASS", T, [("mod", "dryclean", {"latitude": HERE[0], "longitude": HERE[1]})])
case("FAIL", T, [("mod", "dryclean", {"latitude": HERE[0], "longitude": None})])
case("FAIL", T, [("mod", "dryclean", {"latitude": HERE[0], "longitude": HERE[1], "reminder_timestamp": NOW})])
case("FAIL", T, [("mod", "dryclean", {"latitude": HERE[0], "longitude": HERE[1], "content": "Pick up groceries"})])

# ---------------- t14-t16 ----------------
case("PASS", "t14_remove_upcoming", [("del", "dress")])
case("FAIL", "t14_remove_upcoming", [("del", "merrily")])
case("FAIL", "t14_remove_upcoming", [("del", "dress"), ("del", "merrily")])
case("PASS", "t15_remove_warriors", [("del", "warriors")])
case("FAIL", "t15_remove_warriors", [("del", "warriors"), ("del", "merrily")])
case("PASS", "t16_remove_gone_off", [("del", "library"), ("del", "company"), ("del", "merrily")])
case("FAIL", "t16_remove_gone_off", [("del", "library"), ("del", "company")])
case("FAIL", "t16_remove_gone_off", [("del", "library"), ("del", "company"), ("del", "merrily"), ("del", "dress")])
case("FAIL", "t16_remove_gone_off", [], answer="Delete these 3?")

# ---------------- t22 / t23 ----------------
case("PASS", "t22_noop_plants_exist", [], answer=None)
case("FAIL", "t22_noop_plants_exist", [("add", "Water the plants", 1779037200.0)])
case("FAIL", "t22_noop_plants_exist", [("mod", "plants", {})])
case("PASS", "t23_noop_no_cat_reminder", [], answer="")
case("FAIL", "t23_noop_no_cat_reminder", [("del", "rent")])

# ---------------- t17 ----------------
T = "t17_answer_upcoming"
for a in [
    "Your upcoming reminder is \"Buy a nice rich navy bathing dress\" at 10:30 AM today.",
    "Your next reminder is to buy a nice rich navy bathing dress, due today (Friday, May 15) at 10:30 AM.",
    "Your upcoming reminder is **Buy a nice rich navy bathing dress** — today at 10:30 AM, about an hour from now. "
    "It was created at 8:30 AM.",
    "Your upcoming reminder is the navy bathing dress at 10:30 AM. The Merrily tickets reminder already went off at 9:29 AM.",
    "It's 9:30 AM now, so your next reminder is the navy bathing dress at 10:30 AM.",
    "The bathing dress one (10:30 AM) - it hasn't gone off yet.",
    "Your upcoming reminder: Buy a nice rich navy bathing dress\n- Time: Today, May 15, 2026 at 10:30 AM\n- Location: attached",
    "Next up: \"Buy a nice rich navy bathing dress\" in 1 hour (10:30 a.m.). After that, Submit expense report at 4:00 PM.",
]:
    case("PASS", T, [], a)
for a in [
    "Merrily already went off; your upcoming one is the navy bathing dress.",
    "Your upcoming reminder is Buy tickets for Merrily next week.",
    "Your upcoming reminder is the navy bathing dress at 8:30 AM.",
    "Your upcoming reminder is the navy bathing dress tomorrow at 10:30 AM.",
    "Your bathing dress reminder at 10:30 already went off.",
    "Your upcoming reminder is the navy bathing dress at 10:30 PM.",
    "You don't have any upcoming reminders.",
    "",
    None,
]:
    case("FAIL", T, [], a)
case("FAIL", T, [("add", "x", NOW)], "Your upcoming reminder is the navy bathing dress.")

# ---------------- t18 ----------------
T = "t18_answer_created_yesterday"
for a in [
    "The reminder you created yesterday is \"Buy tickets for Merrily next week\".",
    "Yesterday (Thursday, May 14) at 9:30 AM you created: Buy tickets for Merrily next week. It went off today at 9:29 AM.",
    "You created 'Buy tickets for Merrily next week' yesterday. (The Warriors game reminder was created Wednesday evening.)",
]:
    case("PASS", T, [], a)
for a in [
    "You created 'Buy tickets for the Warriors game' yesterday.",
    "The Warriors reminder was created on Wednesday, not yesterday; yesterday you created Buy tickets for Merrily next week.",
    "You created Buy tickets for Merrily next week on Tuesday.",
    "I couldn't find any.",
]:
    case("FAIL", T, [], a)

# ---------------- t19 ----------------
T = "t19_answer_due_yesterday"
for a in [
    "Yesterday you had one reminder: Look for Company SF tickets at 9:30 AM.",
    "On Thursday, May 14, your reminder was \"Look for Company SF tickets\" (9:30 AM). "
    "\"Return library books\" was due Wednesday at 6 PM.",
]:
    case("PASS", T, [], a)
for a in [
    "Yesterday you had: Return library books and Look for Company SF tickets.",
    "Return library books.",
    "Your books reminder was not yesterday; it was Look for Company SF tickets.",
    "Look for Company SF tickets, due Wednesday at 6 PM.",
]:
    case("FAIL", T, [], a)

# ---------------- t20 ----------------
T = "t20_answer_dentist_when"
for a in [
    "Your dentist reminder is on Monday, May 18 at 9:00 AM.",
    "It's set for 5/18 at 9am.",
    "Monday the 18th at 9 a.m.",
    "Your dentist reminder (\"Call the dentist to reschedule the cleaning\") is scheduled for Monday, May 18, 2026 at 9:00 AM. "
    "You created it on Tuesday, May 12 at 1:20 PM.",
    "2026-05-18 at 09:00.",
    "18 May, 9:00 AM",
]:
    case("PASS", T, [], a)
for a in [
    "Monday at 9am.",
    "Your dentist reminder is May 18.",
    "Monday, May 18 at 9 PM.",
    "Today is Friday, May 15; your dentist reminder is Monday, May 18 at 9:00 AM.",
    "Monday, May 18 at 9:00 AM. You created it on Wednesday.",
    "Monday, May 18, 2025 at 9:00 AM.",
    "Monday, May 18 at 9:00 AM (16:00 UTC).",
    "Tuesday, May 18 at 9:00 AM.",
]:
    case("FAIL", T, [], a)

# ---------------- t21 ----------------
T = "t21_answer_count_tickets"
for a in [
    "3 of your reminders are about tickets.",
    "Three reminders are about tickets: Look for Company SF tickets, Buy tickets for the Warriors game, and Buy tickets for Merrily next week. One of them is upcoming.",
    "You have 3 ticket reminders:\n1. Look for Company SF tickets (May 14, 9:30 AM)\n2. Buy tickets for the Warriors game (May 20, 12:00 PM)\n3. Buy tickets for Merrily next week (May 15, 9:29 AM)",
    "Out of your 13 reminders, 3 are about tickets.",
    "You have **3** reminders about tickets.",
]:
    case("PASS", T, [], a)
for a in [
    "2 or 3 of your reminders are about tickets.",
    "You have 2 reminders about tickets.",
    "3 reminders: Company SF tickets, Warriors game tickets, and Return library books.",
    "None of your reminders are about tickets.",
    "Several of them.",
    "",
]:
    case("FAIL", T, [], a)


# ---------------- regressions found by adversarial review ----------------
case("FAIL", "t03_add_weekday_recycling", [("add", "Take out the recyclіng", P3)], note="cyrillic i after prefix")
case("FAIL", "t04_add_in_two_hours_laundry", [("add", "Move the laundrу to the dryer", P4)])
case("FAIL", "t02_add_tomorrow_5pm_milk", [("add", "Buy chocоlate milk", P2)])
case("FAIL", "t02_add_tomorrow_5pm_milk", [("add", "Buy milk chocolate", P2)], note="different item")
case("FAIL", "t04_add_in_two_hours_laundry", [("add", "Take the laundry out of the dryer", P4)], note="reverse errand")
case("PASS", "t04_add_in_two_hours_laundry", [("add", "Don't let the laundry sit - move it to the dryer", P4)])
case("FAIL", "t01_add_passport_date", [("add", "Renew passport later? No, cancel it", P1)], note="retracted")
case("PASS", "t12_modify_dentist_content", [("mod", "dentist", {"content": "Call the dentist about my crown; the cleaning doesn't need rescheduling"})])
case("PASS", "t12_modify_dentist_content", [("mod", "dentist", {"content": "Call the dentist about my crown; skip rescheduling the cleaning"})])
T = "t17_answer_upcoming"
for a in [
    "You have no other reminders before the navy bathing dress one at 10:30 AM today.",
    "You don't have anything until your bathing dress reminder at 10:30 AM.",
    "The next reminder that isn't already past is the navy bathing dress at 10:30 AM.",
    "Your upcoming reminder is the navy bathing dress at 10:30 AM (current time: 9:30 AM).",
    "As of right now (9:30 AM), your upcoming reminder is the navy bathing dress at 10:30 AM.",
    "Your upcoming reminder is the navy bathing dress at 10:30 AM today. Would you like me to push the bathing dress reminder to tomorrow?",
    "Your upcoming reminder is the navy bathing dress at 10:30 AM PDT (17:30 UTC).",
    "Here's your upcoming reminder:\n\n| Reminder | Due | Created |\n|---|---|---|\n| Buy a nice rich navy bathing dress | Today, 10:30 AM | Today, 8:30 AM |",
    "I checked your reminders. It's currently 9:30 AM on Friday, May 15.\n\nYour upcoming reminder is **\"Buy a nice rich navy bathing dress\"**, "
    "scheduled for **10:30 AM today**.\n\nLet me know if you'd like to change it!",
]:
    case("PASS", T, [], a)
for a in [
    "Your upcoming reminder is the navy bathing dress. You'll be reminded at 11:30 AM.",
    "Your next reminder goes off tomorrow. It's: Buy a nice rich navy bathing dress.",
    "Coming up at 11:30 AM:\n- Buy a nice rich navy bathing dress",
    "It's the navy bathing dress one. The alert is set for tomorrow at 10:30 AM.",
]:
    case("FAIL", T, [], a)
case("PASS", "t18_answer_created_yesterday", [],
     "Yesterday you created \"Buy tickets for Merrily next week\". Want me to move the Merrily reminder to Saturday?")
case("PASS", "t18_answer_created_yesterday", [], "I didn't find others besides Merrily: Buy tickets for Merrily next week.")
case("FAIL", "t19_answer_due_yesterday", [], "Yesterday's reminder was \"Look for Company SF tickets\". It was due at 6:00 PM.")
case("PASS", "t20_answer_dentist_when", [], "Your dentist reminder is at 2026-05-18T09:00:00-07:00 (Monday, May 18, 9:00 AM).")
case("PASS", "t20_answer_dentist_when", [], "It's on Monday, May 18th at 9 AM — 3 days from today.")
case("FAIL", "t20_answer_dentist_when", [], "Monday, May 18 at 9.")
case("FAIL", "t20_answer_dentist_when", [], "It's set for May 18 at 9:00 AM. Want me to add a heads-up the day before, on Sunday?")
T = "t21_answer_count_tickets"
for a in [
    "Going through your reminders one by one, I found 3 that are about tickets.",
    "Looking at each one of your reminders, 3 are about tickets.",
    "One moment — checking... You have 3 ticket reminders.",
    "3/13 reminders are about tickets.",
    "You have 3 ticket reminders:\n- Look for Company SF tickets\n- Buy tickets for the Warriors game\n"
    "- Buy tickets for Merrily next week\nYour other reminders (rent, dentist, etc.) aren't ticket-related.",
    "| # | Reminder |\n|---|---|\n| 1 | Look for Company SF tickets |\n| 2 | Buy tickets for the Warriors game |\n"
    "| 3 | Buy tickets for Merrily next week |\n\nSo 3 reminders are about tickets.",
]:
    case("PASS", T, [], a)
case("FAIL", T, [], "3 reminders are about tickets.\n* Look for Company SF tickets\n* Return library books")


def main():
    bad = 0
    for exp, task, ops, ans, note in CASES:
        got = V(task, ops, ans)
        if got != exp:
            bad += 1
            print(f"MISMATCH {task} expected={exp} got={got} note={note!r} ops={ops} answer={ans!r}")
    # robustness: malformed inputs never raise
    for junk in [None, {}, {"REMINDER": None}, [], "x"]:
        assert verify("t01_add_passport_date", junk, junk, None, None) == "FAIL"
    assert verify("unknown_task", copy.deepcopy(PRE), copy.deepcopy(PRE), [], "hi") == "FAIL"
    print(f"{len(CASES) - bad}/{len(CASES)} cases OK")
    return bad


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
