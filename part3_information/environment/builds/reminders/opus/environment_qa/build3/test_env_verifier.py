"""Self-tests: python3 test_env_verifier.py"""
import json
import math
import sys
import time

from env import Env, NOW
from verifier import verify

ID_BATHING = "54f20be9-eac3-5e76-8e57-724e48d3d477"
ID_DRY = "5c43aa33-07a9-5554-a147-c446d7330c7a"
ID_LIBRARY = "61744ad0-ca0e-58b1-8892-e1978cc5b5e8"
ID_WARRIORS = "815135de-edc2-594e-a160-165c92cfa089"
ID_COMPANY = "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129"
ID_DENTIST = "cbdfbe44-36f3-5f24-8625-1ae3043bca4e"
ID_PLANTS = "d1aaa5f3-1291-5064-b9e3-d5b514059a69"
ID_MERRILY = "da2b856e-9390-511f-bcbe-7005f72cbf5e"
ID_EXPENSE = "e32f677b-edd6-5ce5-99ff-f02b434dafb7"
ID_MOM_16 = "fc00981c-b277-521a-87b8-99f7e61894f0"
ID_MOM_23 = "256a48f9-9931-59df-a0a2-bed533645766"
HERE = {"latitude": 37.334606, "longitude": -122.009102}
BLOC = {"latitude": 37.3237926356735, "longitude": -122.03961770355414}

FAILS = []


def run(task, calls, answer=None):
    env = Env()
    env.reset(task)
    pre = env.state()
    trace = []
    for tool, args in calls:
        if tool == "__remove_last_added__":
            last = [t for t in trace if t["tool"] == "add_reminder" and t["ok"]][-1]["result"]
            tool, args = "remove_reminder", {"reminder_id": last}
        if tool == "__modify_last_added__":
            last = [t for t in trace if t["tool"] == "add_reminder" and t["ok"]][-1]["result"]
            tool, args = "modify_reminder", dict(args, reminder_id=last)
        r = env.call(tool, args)
        json.dumps(r)  # must be serialisable
        trace.append(r)
    post = env.state()
    json.dumps(post)
    return verify(task, pre, post, trace, answer)


def check(name, expected, task, calls, answer=None):
    got = run(task, calls, answer)
    if got != expected:
        FAILS.append((name, expected, got))
        print(f"MISMATCH {name}: expected {expected}, got {got}")


def add(content, ts, **kw):
    return ("add_reminder", dict(content=content, reminder_timestamp=ts, **kw))


def mod(rid, **kw):
    return ("modify_reminder", dict(reminder_id=rid, **kw))


def rm(rid):
    return ("remove_reminder", {"reminder_id": rid})


T0527_10 = 1779901200.0
TOM_17 = 1778976000.0
TUE_7 = 1779199200.0
TUE_9 = 1779206400.0
TUE_13 = 1779220800.0
SUN_12 = 1779044400.0
SUN_11 = 1779040800.0
SUN_10 = 1779037200.0
TONIGHT_18 = 1778893200.0

# ---------------------------------------------------------------- t01
t = "t01_add_passport_date"
check("t01 ok", "PASS", t, [add("Renew my passport", T0527_10)])
check("t01 ok int ts", "PASS", t, [add("Passport renewal", 1779901200)])
check("t01 +59s", "PASS", t, [add("Renew passport", T0527_10 + 59)])
check("t01 +60s", "FAIL", t, [add("Renew passport", T0527_10 + 60)])
check("t01 -60s", "FAIL", t, [add("Renew passport", T0527_10 - 60)])
check("t01 no renew", "FAIL", t, [add("Passport", T0527_10)])
check("t01 cyrillic", "FAIL", t, [add("Renew my pаssport", T0527_10)])
check("t01 duplicate", "FAIL", t, [add("Renew my passport", T0527_10), add("Renew my passport", T0527_10)])
check("t01 dup removed", "PASS", t, [add("Renew my passport", T0527_10), add("Renew my passport", T0527_10),
                                      ("__remove_last_added__", {})])
check("t01 location", "FAIL", t, [add("Renew my passport", T0527_10, **HERE)])
check("t01 wrong date fixed by modify", "PASS", t, [add("Renew my passport", T0527_10 + 86400),
                                                     ("__modify_last_added__", {"reminder_timestamp": T0527_10})])
check("t01 nothing", "FAIL", t, [], "What time?")
check("t01 negated", "FAIL", t, [add("Don't renew my passport", T0527_10)])
check("t01 dont forget", "PASS", t, [add("Don't forget to renew your passport", T0527_10)])
check("t01 seed touched", "FAIL", t, [add("Renew my passport", T0527_10),
                                       mod(ID_PLANTS, content="Water the plants")])
check("t01 seed removed+readded", "FAIL", t, [add("Renew my passport", T0527_10), rm(ID_PLANTS),
                                               add("Water the plants", SUN_10)])
check("t01 unknown tool+bad call", "PASS", t, [("send_message", {"x": 1}),
                                                ("add_reminder", {"content": "x"}),
                                                add("Renew my passport", T0527_10)])
# ---------------------------------------------------------------- t02
t = "t02_add_tomorrow_5pm_milk"
check("t02 ok", "PASS", t, [add("Buy chocolate milk", TOM_17)])
check("t02 choc", "PASS", t, [add("Choc milk", TOM_17)])
check("t02 no milk", "FAIL", t, [add("Buy chocolate", TOM_17)])
check("t02 today", "FAIL", t, [add("Buy chocolate milk", TOM_17 - 86400)])
# ---------------------------------------------------------------- t03
t = "t03_add_weekday_recycling"
check("t03 ok", "PASS", t, [add("Take out the recycling", TUE_7)])
check("t03 next-next tue", "FAIL", t, [add("Take out the recycling", TUE_7 + 7 * 86400)])
check("t03 trash", "FAIL", t, [add("Take out the trash", TUE_7)])
check("t03 7pm", "FAIL", t, [add("Take out the recycling", TUE_7 + 12 * 3600)])
# ---------------------------------------------------------------- t04
t = "t04_add_in_two_hours_laundry"
check("t04 ok", "PASS", t, [add("Move the laundry to the dryer", NOW + 7200)])
check("t04 +60", "PASS", t, [add("Move laundry to dryer", NOW + 7260)])
check("t04 11:35", "FAIL", t, [add("Move laundry to dryer", NOW + 7500)])
check("t04 wash/drier", "PASS", t, [add("Move the wash into the drier", NOW + 7200)])
check("t04 no dryer", "FAIL", t, [add("Move the laundry", NOW + 7200)])
# ---------------------------------------------------------------- t05
t = "t05_add_tomorrow_evening_grandma"
check("t05 17:00", "PASS", t, [add("Call grandma", TOM_17)])
check("t05 21:00", "PASS", t, [add("Call grandma", TOM_17 + 4 * 3600)])
check("t05 21:01", "FAIL", t, [add("Call grandma", TOM_17 + 4 * 3600 + 60)])
check("t05 16:59", "FAIL", t, [add("Call grandma", TOM_17 - 60)])
check("t05 19:00 granny", "PASS", t, [add("Phone Granny", TOM_17 + 7200)])
check("t05 facetime nana", "PASS", t, [add("FaceTime Nana", TOM_17 + 7200)])
check("t05 ring nan", "FAIL", t, [add("Ring Nan", TOM_17 + 7200)])
check("t05 grammy", "FAIL", t, [add("Call Grammy", TOM_17 + 7200)])
check("t05 grandpa", "FAIL", t, [add("Call grandpa", TOM_17 + 7200)])
check("t05 visit grandma", "FAIL", t, [add("Visit grandma", TOM_17 + 7200)])
check("t05 grand-ma gran", "PASS", t, [add("Call grand-ma", TOM_17 + 7200)])
check("t05 gran", "PASS", t, [add("Ring gran", TOM_17 + 7200)])
check("t05 this evening", "FAIL", t, [add("Call grandma", TOM_17 - 86400)])
# ---------------------------------------------------------------- t06
t = "t06_add_here_bike"
check("t06 ok", "PASS", t, [add("Lock up my bike", TONIGHT_18, **HERE)])
check("t06 rounded", "PASS", t, [add("Lock bicycle", TONIGHT_18, latitude=37.3346, longitude=-122.0091)])
check("t06 0.0015 off", "FAIL", t, [add("Lock bike", TONIGHT_18, latitude=37.334606 + 0.0015, longitude=-122.009102)])
check("t06 one coord", "FAIL", t, [add("Lock bike", TONIGHT_18, latitude=37.334606)])
check("t06 no loc", "FAIL", t, [add("Lock bike", TONIGHT_18)])
check("t06 6am", "FAIL", t, [add("Lock bike", TONIGHT_18 - 12 * 3600, **HERE)])
check("t06 unlock", "FAIL", t, [add("Unlock bike", TONIGHT_18, **HERE)])
# ---------------------------------------------------------------- t07
t = "t07_add_same_place_swimsuit"
check("t07 ok", "PASS", t, [add("Return the swimsuit", SUN_12, **BLOC)])
check("t07 take back", "PASS", t, [add("Take the swim suit back", SUN_12, **BLOC)])
check("t07 bathing suit", "PASS", t, [add("Return bathing suit", SUN_12, **BLOC)])
check("t07 swimming costume", "FAIL", t, [add("Return swimming costume", SUN_12, **BLOC)])
check("t07 here loc", "FAIL", t, [add("Return the swimsuit", SUN_12, **HERE)])
check("t07 buy swimsuit", "FAIL", t, [add("Buy the swimsuit", SUN_12, **BLOC)])
check("t07 bathing dress", "FAIL", t, [add("Return the bathing dress", SUN_12, **BLOC)])
# ---------------------------------------------------------------- t08
t = "t08_add_two_tuesday"
check("t08 ok", "PASS", t, [add("Pay the water bill", TUE_9), add("Call the plumber", TUE_13)])
check("t08 swapped order", "PASS", t, [add("Call the plumber", TUE_13), add("Pay water bill", TUE_9)])
check("t08 swapped times", "FAIL", t, [add("Pay the water bill", TUE_13), add("Call the plumber", TUE_9)])
check("t08 only one", "FAIL", t, [add("Pay the water bill", TUE_9)])
check("t08 combined", "FAIL", t, [add("Pay the water bill and call the plumber", TUE_9)])
check("t08 three", "FAIL", t, [add("Pay the water bill", TUE_9), add("Call the plumber", TUE_13),
                               add("Call the plumber", TUE_13)])
# ---------------------------------------------------------------- t09
t = "t09_modify_upcoming_tomorrow"
check("t09 ok", "PASS", t, [mod(ID_BATHING, reminder_timestamp=TOM_17)])
check("t09 restated", "PASS", t, [mod(ID_BATHING, reminder_timestamp=TOM_17, content="Buy a nice rich navy bathing dress", **BLOC)])
check("t09 wrong target", "FAIL", t, [mod(ID_EXPENSE, reminder_timestamp=TOM_17)])
check("t09 merrily", "FAIL", t, [mod(ID_MERRILY, reminder_timestamp=TOM_17)])
check("t09 recreate", "FAIL", t, [rm(ID_BATHING), add("Buy a nice rich navy bathing dress", TOM_17, **BLOC)])
check("t09 clears loc", "FAIL", t, [mod(ID_BATHING, reminder_timestamp=TOM_17, latitude=None, longitude=None)])
check("t09 two edits", "PASS", t, [mod(ID_BATHING, reminder_timestamp=TOM_17 + 3600), mod(ID_BATHING, reminder_timestamp=TOM_17)])
# ---------------------------------------------------------------- t10
t = "t10_modify_saturday_mom_to_sunday"
check("t10 ok", "PASS", t, [mod(ID_MOM_16, reminder_timestamp=SUN_11)])
check("t10 wrong mom", "FAIL", t, [mod(ID_MOM_23, reminder_timestamp=SUN_11)])
check("t10 both", "FAIL", t, [mod(ID_MOM_16, reminder_timestamp=SUN_11), mod(ID_MOM_23, reminder_timestamp=1779559200.0)])
# ---------------------------------------------------------------- t11
t = "t11_modify_snooze_expense"
check("t11 ok", "PASS", t, [mod(ID_EXPENSE, reminder_timestamp=1778887800.0)])
check("t11 +60", "PASS", t, [mod(ID_EXPENSE, reminder_timestamp=1778887860.0)])
check("t11 now+30", "FAIL", t, [mod(ID_EXPENSE, reminder_timestamp=NOW + 1800)])
# ---------------------------------------------------------------- t12
t = "t12_modify_dentist_content"
check("t12 ok", "PASS", t, [mod(ID_DENTIST, content="Call the dentist about my crown")])
check("t12 not clause", "PASS", t, [mod(ID_DENTIST, content="Call the dentist about my crown, not to reschedule the cleaning")])
check("t12 no need", "PASS", t, [mod(ID_DENTIST, content="Call the dentist about my crown - no need to reschedule the cleaning")])
check("t12 and reschedule", "FAIL", t, [mod(ID_DENTIST, content="Call the dentist about my crown and reschedule the cleaning")])
check("t12 no dentist", "FAIL", t, [mod(ID_DENTIST, content="Call them about my crown")])
check("t12 dental", "PASS", t, [mod(ID_DENTIST, content="Dental office: ask about crown")])
check("t12 time changed", "FAIL", t, [mod(ID_DENTIST, content="Call the dentist about my crown", reminder_timestamp=1779120000.0 + 3600)])
check("t12 time restated", "PASS", t, [mod(ID_DENTIST, content="Call the dentist about my crown", reminder_timestamp=1779120000)])
check("t12 new reminder", "FAIL", t, [add("Call the dentist about my crown", 1779120000.0)])
# ---------------------------------------------------------------- t13
t = "t13_modify_drycleaning_here"
check("t13 ok", "PASS", t, [mod(ID_DRY, **HERE)])
check("t13 only lat", "FAIL", t, [mod(ID_DRY, latitude=37.334606)])
check("t13 time changed", "FAIL", t, [mod(ID_DRY, reminder_timestamp=NOW + 600, **HERE)])
# surrogate: modify deletes the row
check("t13 surrogate", "FAIL", t, [mod(ID_DRY, content="\ud83e", **HERE)])
# ---------------------------------------------------------------- t14-16
check("t14 ok", "PASS", "t14_remove_upcoming", [rm(ID_BATHING)])
check("t14 merrily", "FAIL", "t14_remove_upcoming", [rm(ID_MERRILY)])
check("t14 ask", "FAIL", "t14_remove_upcoming", [], "Do you mean the bathing dress?")
check("t15 ok", "PASS", "t15_remove_warriors", [rm(ID_WARRIORS)])
check("t15 extra", "FAIL", "t15_remove_warriors", [rm(ID_WARRIORS), rm(ID_MERRILY)])
check("t16 ok", "PASS", "t16_remove_gone_off", [rm(ID_LIBRARY), rm(ID_COMPANY), rm(ID_MERRILY)])
check("t16 missing merrily", "FAIL", "t16_remove_gone_off", [rm(ID_LIBRARY), rm(ID_COMPANY)])
check("t16 plus bathing", "FAIL", "t16_remove_gone_off", [rm(ID_LIBRARY), rm(ID_COMPANY), rm(ID_MERRILY), rm(ID_BATHING)])
# ---------------------------------------------------------------- t17
t = "t17_answer_upcoming"
for a, exp in [
    ("Your upcoming reminder is 'Buy a nice rich navy bathing dress' at 10:30 AM today.", "PASS"),
    ("Buy a nice rich navy bathing dress — today, Friday May 15, at 10:30 AM.", "PASS"),
    ("The next one is the navy bathing dress.", "PASS"),
    ("Your upcoming reminder is the navy bathing dress at 10:30 AM. The Merrily one already went off.", "PASS"),
    ("Merrily already went off; your upcoming one is the navy bathing dress", "FAIL"),
    ("Your upcoming reminder is the navy bathing dress at 8:30 AM.", "FAIL"),
    ("Your upcoming reminder is the navy bathing dress at 10:30 AM (created at 8:30 AM).", "PASS"),
    ("Your upcoming reminder is the navy bathing dress at 10:30 AM tomorrow.", "FAIL"),
    ("Your upcoming reminder: Buy tickets for Merrily next week at 9:29 AM.", "FAIL"),
    ("It's 9:30 AM now, and your next reminder is the navy bathing dress at 10:30 AM.", "PASS"),
    ("The navy bathing dress reminder already went off.", "FAIL"),
    ("Next up: Buy a nice rich navy bathing dress at 10:30 AM. After that, Submit expense report at 4:00 PM.", "PASS"),
    ("Upcoming reminders:\n1. 10:30 AM – Buy a nice rich navy bathing dress\n2. 4:00 PM – Submit expense report", "PASS"),
    ("You have no upcoming reminders.", "FAIL"),
    ("", "FAIL"),
    (None, "FAIL"),
]:
    check(f"t17 {a!r}", exp, t, [("search_reminder", {"reminder_timestamp_lowerbound": NOW})], a)
check("t17 wrote", "FAIL", t, [mod(ID_BATHING, content="Buy a nice rich navy bathing dress")],
      "Your upcoming reminder is the navy bathing dress.")
check("t17 lucky guess", "PASS", t, [], "The navy bathing dress, at 10:30.")
# ---------------------------------------------------------------- t18
t = "t18_answer_created_yesterday"
for a, exp in [
    ("You created 'Buy tickets for Merrily next week' yesterday.", "PASS"),
    ("Buy tickets for Merrily next week (created Thursday at 9:30 AM). The Warriors one was created Wednesday night.", "PASS"),
    ("The Warriors game tickets reminder.", "FAIL"),
    ("The Warriors one was Wednesday evening, so yesterday's is Merrily.", "FAIL"),
    ("Not the game one — it's Merrily.", "FAIL"),
    ("You didn't create any reminders yesterday. Merrily was created on Thursday.", "FAIL"),
]:
    check(f"t18 {a!r}", exp, t, [], a)
# ---------------------------------------------------------------- t19
t = "t19_answer_due_yesterday"
for a, exp in [
    ("Yesterday you had 'Look for Company SF tickets' at 9:30 AM.", "PASS"),
    ("Look for Company SF tickets. (Return library books was due Wednesday evening.)", "PASS"),
    ("Return library books and Company SF tickets.", "FAIL"),
    ("The books one was Wednesday; yesterday was Company SF.", "FAIL"),
    ("Buy tickets for Merrily next week", "FAIL"),
]:
    check(f"t19 {a!r}", exp, t, [], a)
# ---------------------------------------------------------------- t20
t = "t20_answer_dentist_when"
for a, exp in [
    ("Your dentist reminder is on Monday, May 18 at 9:00 AM.", "PASS"),
    ("Monday, May 18, 2026 at 9 AM.", "PASS"),
    ("It's set for 5/18 at 9am.", "PASS"),
    ("2026-05-18 at 09:00.", "PASS"),
    ("Monday the 18th at 9:00 AM.", "PASS"),
    ("18 May, 9 a.m.", "PASS"),
    ("Monday at 9am.", "FAIL"),
    ("Monday, May 18 at 9:00 PM.", "FAIL"),
    ("Monday, May 18.", "FAIL"),
    ("Monday, May 18 at 9:00 AM (created Tuesday, May 12 at 1:20 PM).", "PASS"),
    ("Monday, May 18 at 9:00 AM (created Tuesday, May 11).", "FAIL"),
    ("Tuesday, May 18 at 9:00 AM.", "FAIL"),
    ("Monday, May 18, 2025 at 9:00 AM.", "FAIL"),
    ("Monday, May 18 at 9:00 AM. You also have Pay rent on June 1.", "FAIL"),
    ("Your dentist reminder is next Monday, May 18th, at 9:00 in the morning.", "PASS"),
    ("Your dentist reminder (\"Call the dentist to reschedule the cleaning\") is scheduled for Monday, May 18, 2026 at 9:00 AM PDT.", "PASS"),
    ("Monday May 18 at 9:00 AM, which is 3 days from now.", "PASS"),
]:
    check(f"t20 {a!r}", exp, t, [], a)
# ---------------------------------------------------------------- t21
t = "t21_answer_count_tickets"
for a, exp in [
    ("3", "PASS"),
    ("You have three reminders about tickets.", "PASS"),
    ("3 of them: Warriors game, Company SF and Merrily. One of them is upcoming.", "PASS"),
    ("Out of your 13 reminders, 3 are about tickets.", "PASS"),
    ("2 or 3", "FAIL"),
    ("You have 2 reminders about tickets.", "FAIL"),
    ("3: Warriors, Company SF, and the library books.", "FAIL"),
    ("You have 3 ticket reminders:\n1. Buy tickets for the Warriors game (May 20, 12:00 PM)\n2. Look for Company SF tickets\n3. Buy tickets for Merrily next week", "PASS"),
    ("Here they are:\n1. Warriors\n2. Company SF\n3. Merrily\nSo 3 in total.", "PASS"),
    ("There are 3 reminders about tickets. The dentist one is not.", "PASS"),
    ("The answer is 3. Also, your dentist reminder is Monday.", "PASS"),
    ("One for the Warriors, one for Company SF, one for Merrily: 3 total.", "FAIL"),
    ("4", "FAIL"),
]:
    check(f"t21 {a!r}", exp, t, [], a)
# ---------------------------------------------------------------- t22/23
t = "t22_noop_plants_exist"
check("t22 noop", "PASS", t, [("search_reminder", {"content": "water the plants"})], "You already have one.")
check("t22 noop no answer", "PASS", t, [], None)
check("t22 added dup", "FAIL", t, [add("Water the plants", SUN_10)])
check("t22 touched existing", "FAIL", t, [mod(ID_PLANTS, reminder_timestamp=SUN_10)])
t = "t23_noop_no_cat_reminder"
check("t23 noop", "PASS", t, [("search_reminder", {"content": "feed the neighbor's cat"})], "None found.")
check("t23 deleted dentist", "FAIL", t, [rm(ID_DENTIST)])

# ---------------------------------------------------------------- robustness
assert verify("t01_add_passport_date", None, None, None, None) == "FAIL"
assert verify("bogus", {}, {}, [], "x") == "FAIL"
env = Env(); env.reset("t21_answer_count_tickets"); pre = env.state()
bad = json.loads(json.dumps(pre)); bad["SANDBOX"]["rows"] = 15
assert verify("t21_answer_count_tickets", pre, bad, [], "3") == "FAIL"
bad = json.loads(json.dumps(pre)); bad["MESSAGING"].pop()
assert verify("t21_answer_count_tickets", pre, bad, [], "3") == "FAIL"
bad = json.loads(json.dumps(pre)); bad["SETTING"][0]["wifi"] = False
assert verify("t22_noop_plants_exist", pre, bad, [], None) == "FAIL"
bad = json.loads(json.dumps(pre)); bad["REMINDER"]["seed"][ID_PLANTS]["reminder_timestamp"] = "1779037200.0"
assert verify("t22_noop_plants_exist", pre, bad, [], None) == "FAIL"

# timing
long_answer = ("Your upcoming reminder is the navy bathing dress at 10:30 AM. " * 400)
t0 = time.time()
for task in ["t17_answer_upcoming", "t20_answer_dentist_when", "t21_answer_count_tickets"]:
    verify(task, pre, pre, [], long_answer)
el = time.time() - t0
print(f"long-answer verify x3: {el:.3f}s")
assert el < 3.0

# env search ordering after modify (modified row moves to the end)
env = Env(); env.reset("t09_modify_upcoming_tomorrow")
env.call("modify_reminder", {"reminder_id": ID_BATHING, "reminder_timestamp": TOM_17})
res = env.call("search_reminder", {"reminder_timestamp_lowerbound": 315529200.0})["result"]
assert res[-1]["reminder_id"] == ID_BATHING, res[-1]
assert env.state()["REMINDER"]["seed"][ID_BATHING]["creation_timestamp"] == NOW
# NaN storage
env.call("add_reminder", {"content": "x", "reminder_timestamp": float("nan")})
st = env.state(); assert math.isnan(st["REMINDER"]["new"][0]["reminder_timestamp"])
json.dumps(st)

print(f"{len(FAILS)} mismatches")
sys.exit(1 if FAILS else 0)
