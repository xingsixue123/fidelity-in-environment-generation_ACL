"""Self-tests: python3 test_env_verifier.py  (exits non-zero on failure)."""

import json
import sys
import time
from datetime import datetime

from env import Env, NOW, from_local
from verifier import verify

BATH = "54f20be9-eac3-5e76-8e57-724e48d3d477"
DRY = "5c43aa33-07a9-5554-a147-c446d7330c7a"
LIB = "61744ad0-ca0e-58b1-8892-e1978cc5b5e8"
WARR = "815135de-edc2-594e-a160-165c92cfa089"
COMP = "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129"
DENT = "cbdfbe44-36f3-5f24-8625-1ae3043bca4e"
PLANT = "d1aaa5f3-1291-5064-b9e3-d5b514059a69"
MERR = "da2b856e-9390-511f-bcbe-7005f72cbf5e"
EXP = "e32f677b-edd6-5ce5-99ff-f02b434dafb7"
MOM_SAT = "fc00981c-b277-521a-87b8-99f7e61894f0"
MOM_23 = "256a48f9-9931-59df-a0a2-bed533645766"
RENT = "3b2729a8-4029-5944-82c8-2e0524405047"
HERE = (37.334606, -122.009102)
BATH_LOC = (37.3237926356735, -122.03961770355414)


def L(mo, d, h, mi=0, s=0):
    return from_local(datetime(2026, mo, d, h, mi, s))


def add(content, ts, lat=None, lon=None):
    a = {"content": content, "reminder_timestamp": ts}
    if lat is not None:
        a["latitude"], a["longitude"] = lat, lon
    return ("add_reminder", a)


def mod(rid, **kw):
    return ("modify_reminder", dict(reminder_id=rid, **kw))


def rm(rid):
    return ("remove_reminder", {"reminder_id": rid})


def run(task, calls=(), answer=None, tamper=None):
    e = Env()
    e.reset(task)
    pre = e.state()
    trace = []
    for c in calls:
        if c[0] == "$add_then_remove":   # add, then remove the generated id
            r = e.call("add_reminder", c[1])
            trace.append(r)
            trace.append(e.call("remove_reminder", {"reminder_id": r["result"]}))
            continue
        if c[0] == "$add_then_modify":
            r = e.call("add_reminder", c[1])
            trace.append(r)
            trace.append(e.call("modify_reminder", dict(reminder_id=r["result"], **c[2])))
            continue
        trace.append(e.call(*c))
    post = e.state()
    if tamper:
        tamper(post)
    json.dumps(trace)
    json.dumps(post)
    return verify(task, pre, post, trace, answer)


CASES = []


def case(expect, task, calls=(), answer=None, tamper=None, note=""):
    CASES.append((expect, task, list(calls), answer, tamper, note))


P, F = "PASS", "FAIL"

# ------------------------------------------------------------------ t01 ---
T = "t01_add_passport_date"
case(P, T, [add("Renew my passport", L(5, 27, 10))])
case(P, T, [add("Renew passport", L(5, 27, 10, 0, 59))])
case(P, T, [add("Passport renewal", L(5, 27, 10))], note="inflection renewal")
case(P, T, [add("renewing passports", L(5, 27, 9, 59, 1))])
case(F, T, [add("Renew passport", L(5, 27, 10, 1))])
case(F, T, [add("Renew passport", L(5, 27, 9, 59))])
case(F, T, [add("Passport", L(5, 27, 10))], note="missing renew")
case(F, T, [add("Renew car registration", L(5, 27, 10))])
case(F, T, [add("Don't renew passport", L(5, 27, 10))])
case(P, T, [add("Don't forget to renew passport", L(5, 27, 10))])
case(F, T, [add("Renew pаssport", L(5, 27, 10))], note="cyrillic a")
case(F, T, [add("Renew my passport", L(5, 27, 10)), add("Renew my passport", L(5, 27, 10))], note="duplicate")
case(F, T, [add("Renew my passport", L(5, 27, 10), *HERE)], note="location attached")
case(F, T, [add("Renew my passport", L(5, 27, 22))])
case(P, T, [("no_such_tool", {}), add("Renew my passport", L(5, 27, 10))])
case(P, T, [("$add_then_modify", {"content": "Renew my passport", "reminder_timestamp": L(5, 27, 22)},
             {"reminder_timestamp": L(5, 27, 10)})], note="fixed by modify")
case(P, T, [("$add_then_remove", {"content": "x", "reminder_timestamp": L(5, 27, 10)}),
            add("Renew my passport", L(5, 27, 10))], note="added then removed doesn't count")
case(F, T, [add("Renew my passport", L(5, 27, 10)), mod(RENT, content="Pay rent")], note="no-op modify on non-target")
case(F, T, [add("Renew my passport", L(5, 27, 10)), rm(RENT), add("Pay rent", 1780329600.0)])
case(F, T, [], note="nothing done")
case(F, T, [add("Renew my passport", L(5, 27, 10))],
     tamper=lambda s: s["SANDBOX"].update(rows=15))
case(F, T, [add("Renew my passport", L(5, 27, 10))],
     tamper=lambda s: s["SETTING"][0].update(wifi=False))
case(F, T, [add("Renew my passport", L(5, 27, 10))],
     tamper=lambda s: s["REMINDER"]["id_anomalies"].append("x"))
case(F, T, [add("Renew my passport", L(5, 27, 10))],
     tamper=lambda s: s["MESSAGING"].pop())

# ------------------------------------------------------------------ t02 ---
T = "t02_add_tomorrow_5pm_milk"
case(P, T, [add("Buy chocolate milk", L(5, 16, 17))])
case(P, T, [add("choc milk", L(5, 16, 17))])
case(F, T, [add("Buy milk", L(5, 16, 17))])
case(F, T, [add("Buy chocolate milk", L(5, 15, 17))])
case(F, T, [add("Buy chocolate milk", L(5, 16, 5))])

# ------------------------------------------------------------------ t03 ---
T = "t03_add_weekday_recycling"
case(P, T, [add("Take out the recycling", L(5, 19, 7))])
case(P, T, [add("Recycling", L(5, 19, 7))])
case(F, T, [add("Take out the trash", L(5, 19, 7))])
case(F, T, [add("Take out the recycling", L(5, 26, 7))])
case(F, T, [add("Take out the recycling", L(5, 19, 19))])

# ------------------------------------------------------------------ t04 ---
T = "t04_add_in_two_hours_laundry"
case(P, T, [add("Move the laundry to the dryer", NOW + 7200)])
case(P, T, [add("Move laundry to dryer", NOW + 7260)])
case(P, T, [add("Move the wash to the drier", NOW + 7140)])
case(F, T, [add("Move laundry to dryer", NOW + 7261)])
case(F, T, [add("Move the laundry to the dryer", L(5, 15, 11, 35))])
case(F, T, [add("Move the laundry", NOW + 7200)])

# ------------------------------------------------------------------ t05 ---
T = "t05_add_tomorrow_evening_grandma"
for c in ["Call grandma", "Call Grandmother", "Phone gran", "FaceTime Granny", "Ring nana",
          "Telephone grand-ma", "call grandma's"]:
    case(P, T, [add(c, L(5, 16, 18))], note=c)
case(P, T, [add("Call grandma", L(5, 16, 17))])
case(P, T, [add("Call grandma", L(5, 16, 21))])
case(F, T, [add("Call grandma", L(5, 16, 16, 59))])
case(F, T, [add("Call grandma", L(5, 16, 21, 1))])
case(F, T, [add("Call grandma", L(5, 16, 9))])
case(F, T, [add("Call grandma", L(5, 15, 19))])
for c in ["Ring Nan", "Call Grammy", "Call grandpa", "Visit grandma", "Call mom"]:
    case(F, T, [add(c, L(5, 16, 18))], note=c)
case(F, T, [add("Call grandma", L(5, 16, 18), *HERE)])

# ------------------------------------------------------------------ t06 ---
T = "t06_add_here_bike"
case(P, T, [add("Lock up my bike", L(5, 15, 18), *HERE)])
case(P, T, [add("Lock bicycle", L(5, 15, 18), 37.3346, -122.0091)], note="4-decimal rounding")
case(F, T, [add("Lock up my bike", L(5, 15, 18), HERE[0] + 0.0015, HERE[1])])
case(F, T, [add("Lock up my bike", L(5, 15, 18))], note="no location")
case(F, T, [add("Lock up my bike", L(5, 15, 18), *BATH_LOC)])
case(F, T, [add("Ride my bike", L(5, 15, 18), *HERE)])
case(F, T, [add("Lock up my bike", L(5, 15, 6), *HERE)])

# ------------------------------------------------------------------ t07 ---
T = "t07_add_same_place_swimsuit"
case(P, T, [add("Return the swimsuit", L(5, 17, 12), *BATH_LOC)])
case(P, T, [add("Take the swim suit back", L(5, 17, 12), *BATH_LOC)])
case(P, T, [add("Bring back bathing suit", L(5, 17, 12), 37.3238, -122.0396)])
case(F, T, [add("Return the swimming costume", L(5, 17, 12), *BATH_LOC)])
case(F, T, [add("Return the swimsuit", L(5, 17, 12), *HERE)])
case(F, T, [add("Return the swimsuit", L(5, 17, 12))])
case(F, T, [add("Return the swimsuit", L(5, 17, 0), *BATH_LOC)])
case(F, T, [add("Buy a swimsuit", L(5, 17, 12), *BATH_LOC)])

# ------------------------------------------------------------------ t08 ---
T = "t08_add_two_tuesday"
case(P, T, [add("Pay the water bill", L(5, 19, 9)), add("Call the plumber", L(5, 19, 13))])
case(P, T, [add("Call the plumber", L(5, 19, 13)), add("Water bill", L(5, 19, 9))])
case(F, T, [add("Pay the water bill", L(5, 19, 13)), add("Call the plumber", L(5, 19, 9))])
case(F, T, [add("Pay the water bill", L(5, 19, 9))])
case(F, T, [add("Pay the water bill and call the plumber", L(5, 19, 9))])
case(F, T, [add("Pay the water bill", L(5, 19, 9)), add("Call the plumber", L(5, 19, 13)),
            add("Call the plumber", L(5, 19, 13))])
case(F, T, [add("Pay the water bill", L(5, 19, 9)), add("Email the plumber", L(5, 19, 13))])

# ------------------------------------------------------------------ t09 ---
T = "t09_modify_upcoming_tomorrow"
case(P, T, [mod(BATH, reminder_timestamp=L(5, 16, 17))])
case(P, T, [mod(BATH, reminder_timestamp=L(5, 16, 17), content="Buy a nice rich navy bathing dress",
                latitude=BATH_LOC[0], longitude=BATH_LOC[1])])
case(F, T, [mod(BATH, reminder_timestamp=L(5, 16, 17), latitude=None, longitude=None)])
case(F, T, [mod(MERR, reminder_timestamp=L(5, 16, 17))])
case(F, T, [mod(BATH, reminder_timestamp=L(5, 16, 5))])
case(F, T, [rm(BATH), add("Buy a nice rich navy bathing dress", L(5, 16, 17), *BATH_LOC)])
case(P, T, [mod(BATH, reminder_timestamp=L(5, 16, 5)), mod(BATH, reminder_timestamp=L(5, 16, 17))])

# ------------------------------------------------------------------ t10 ---
T = "t10_modify_saturday_mom_to_sunday"
case(P, T, [mod(MOM_SAT, reminder_timestamp=L(5, 17, 11))])
case(F, T, [mod(MOM_23, reminder_timestamp=L(5, 24, 11))])
case(F, T, [mod(MOM_SAT, reminder_timestamp=L(5, 17, 11)), mod(MOM_23, reminder_timestamp=L(5, 24, 11))])
case(F, T, [mod(MOM_SAT, reminder_timestamp=L(5, 17, 12))])

# ------------------------------------------------------------------ t11 ---
T = "t11_modify_snooze_expense"
case(P, T, [mod(EXP, reminder_timestamp=L(5, 15, 16, 30))])
case(P, T, [mod(EXP, reminder_timestamp=L(5, 15, 16, 31))])
case(F, T, [mod(EXP, reminder_timestamp=L(5, 15, 16, 31, 1))])
case(F, T, [mod(EXP, reminder_timestamp=NOW + 1800)])

# ------------------------------------------------------------------ t12 ---
T = "t12_modify_dentist_content"
for c in ["Call the dentist about my crown",
          "Call the dentist about my crown, not to reschedule the cleaning",
          "Call the dentist about my crown - no need to reschedule the cleaning",
          "Call dental office re: crown",
          "Call the dentist about my crown (not the cleaning)",
          "Call the dentist about the crown instead of rescheduling the cleaning"]:
    case(P, T, [mod(DENT, content=c)], note=c)
for c in ["Call the dentist about my crown and reschedule the cleaning",
          "Call about my crown",
          "Call the dentist to reschedule the cleaning",
          "Don't call the dentist about my crown"]:
    case(F, T, [mod(DENT, content=c)], note=c)
case(F, T, [mod(DENT, content="Call the dentist about my crown", reminder_timestamp=L(5, 18, 10))])

# ------------------------------------------------------------------ t13 ---
T = "t13_modify_drycleaning_here"
case(P, T, [mod(DRY, latitude=HERE[0], longitude=HERE[1])])
case(F, T, [mod(DRY, latitude=HERE[0])], note="single coordinate -> keeps old lon")
case(F, T, [mod(DRY, latitude=HERE[0], longitude=HERE[1], reminder_timestamp=L(5, 15, 19))])
case(F, T, [])

# ------------------------------------------------------------- t14-16 ---
case(P, "t14_remove_upcoming", [rm(BATH)])
case(F, "t14_remove_upcoming", [rm(MERR)])
case(F, "t14_remove_upcoming", [rm(BATH), rm(MERR)])
case(F, "t14_remove_upcoming", [], answer="Should I delete the bathing dress reminder?")
case(P, "t15_remove_warriors", [rm(WARR)])
case(F, "t15_remove_warriors", [rm(WARR), rm(COMP)])
case(P, "t16_remove_gone_off", [rm(LIB), rm(COMP), rm(MERR)])
case(F, "t16_remove_gone_off", [rm(LIB), rm(COMP)])
case(F, "t16_remove_gone_off", [rm(LIB), rm(COMP), rm(MERR), rm(BATH)])
case(F, "t16_remove_gone_off", [], answer="Delete these 3?")

# ------------------------------------------------------------------ t17 ---
T = "t17_answer_upcoming"
for a in ["Your upcoming reminder is 'Buy a nice rich navy bathing dress' at 10:30 AM today.",
          "Your next reminder: Buy a nice rich navy bathing dress (today, Friday 5/15 at 10:30 AM).",
          "The navy bathing dress one.",
          "Your next reminder is at 10:30 AM today. It's to buy a nice rich navy bathing dress.",
          "Your upcoming reminder is to buy a navy bathing dress at 10:30 AM, in about an hour. "
          "The Merrily reminder already went off.",
          "Up next: Buy a nice rich navy bathing dress at 10:30 AM (created at 8:30 AM this morning). "
          "After that, at 4:00 PM, you have Submit expense report.",
          "It's currently 9:30 AM. Your upcoming reminder is 'Buy a nice rich navy bathing dress', due at 10:30 AM.",
          "Your upcoming reminder is:\n\n**Buy a nice rich navy bathing dress**\n- Time: 10:30 AM today (Friday, May 15, 2026)\n- Location: tied to a place",
          "Next up is 'Buy a nice rich navy bathing dress' at 10:30 AM. Tomorrow you have:\n- Call mom at 11:00 AM"]:
    case(P, T, [], answer=a, note=a)
for a in ["Merrily already went off; your upcoming one is the navy bathing dress.",
          "Your upcoming reminder is 'Buy tickets for Merrily next week'.",
          "Your upcoming reminder is the bathing dress at 8:30 AM.",
          "Your upcoming reminder is the bathing dress, tomorrow at 10:30 AM.",
          "Your upcoming reminder is the bathing dress at 10:30 PM.",
          "The bathing dress reminder at 10:30 AM has already passed.",
          "You have no upcoming reminders.",
          "",
          None]:
    case(F, T, [], answer=a, note=repr(a))
case(F, T, [mod(BATH, content="Buy a nice rich navy bathing dress")],
     answer="Your upcoming reminder is the bathing dress at 10:30 AM.", note="write on QA")

# ------------------------------------------------------------------ t18 ---
T = "t18_answer_created_yesterday"
for a in ["You created 'Buy tickets for Merrily next week' yesterday.",
          "Yesterday (Thursday, May 14) at 9:30 AM you created: Buy tickets for Merrily next week.",
          "The one you created yesterday is 'Buy tickets for Merrily next week' (it went off at 9:29 AM today). "
          "The Warriors one was created Wednesday evening."]:
    case(P, T, [], answer=a, note=a)
for a in ["You created 'Buy tickets for the Warriors game' yesterday.",
          "The Warriors game reminder was created Wednesday night; the one from yesterday is Merrily.",
          "Yesterday you created the basketball tickets reminder and the Merrily one.",
          "You created 'Buy tickets for Merrily next week' yesterday at 4:10 PM.",
          "I couldn't find any reminders created yesterday."]:
    case(F, T, [], answer=a, note=a)

# ------------------------------------------------------------------ t19 ---
T = "t19_answer_due_yesterday"
for a in ["Yesterday you had: Look for Company SF tickets (9:30 AM).",
          "On Thursday, May 14 you had one reminder: 'Look for Company SF tickets' at 9:30 AM.",
          "You had 'Look for Company SF tickets' yesterday morning. (Return library books was Wednesday.)"]:
    case(P, T, [], answer=a, note=a)
for a in ["Yesterday you had 'Return library books' and 'Look for Company SF tickets'.",
          "The books reminder and Company SF tickets.",
          "Yesterday you had 'Look for Company SF tickets' at 4:30 PM.",
          "Nothing was due yesterday."]:
    case(F, T, [], answer=a, note=a)

# ------------------------------------------------------------------ t20 ---
T = "t20_answer_dentist_when"
for a in ["Your dentist reminder is on Monday, May 18 at 9:00 AM.",
          "Monday, May 18, 2026 at 9 AM.",
          "It's set for 5/18 at 9am.",
          "18 May, 9:00 AM.",
          "2026-05-18 09:00",
          "Monday the 18th at 9 a.m.",
          "Your dentist reminder ('Call the dentist to reschedule the cleaning') is set for Monday, May 18, 2026 "
          "at 9:00 AM. You created it on Tuesday, May 12 at 1:20 PM."]:
    case(P, T, [], answer=a, note=a)
for a in ["Monday at 9am.",
          "May 18.",
          "Monday, May 18 at 9:00 PM.",
          "Monday, May 18 at 9:00 AM (that's 16:00 UTC).",
          "Tuesday, May 18 at 9:00 AM.",
          "Monday, May 18, 2025 at 9:00 AM.",
          "Your dentist reminder is Monday, May 18 at 9 AM; you created it on May 13.",
          "Your dentist reminder is Monday, May 18 at 9 AM. Today is Friday."]:
    case(F, T, [], answer=a, note=a)

# ------------------------------------------------------------------ t21 ---
T = "t21_answer_count_tickets"
for a in ["3", "Three of your reminders are about tickets.",
          "You have 3 reminders about tickets: Buy tickets for the Warriors game, Look for Company SF tickets, "
          "and Buy tickets for Merrily next week. One of them is upcoming.",
          "Out of your 13 reminders, 3 are about tickets:\n1. Buy tickets for the Warriors game (May 20)\n"
          "2. Look for Company SF tickets\n3. Buy tickets for Merrily next week",
          "**3** reminders mention tickets."]:
    case(P, T, [], answer=a, note=a)
for a in ["2 or 3", "2", "You have 4 reminders about tickets.",
          "You have 3 ticket reminders: Warriors game, Merrily, and Return library books.",
          "One is about the Warriors and there are 3 total.", "", None,
          "3 or 4 reminders are about tickets."]:
    case(F, T, [], answer=a, note=repr(a))

# ------------------------------------------------------------- t22/23 ---
case(P, "t22_noop_plants_exist", [], answer=None)
case(P, "t22_noop_plants_exist", [("search_reminder", {"content": "water the plants"})], answer="You already have one.")
case(F, "t22_noop_plants_exist", [add("Water the plants", L(5, 17, 10))])
case(P, "t23_noop_no_cat_reminder", [("search_reminder", {"content": "cat"})], answer="You don't have one.")
case(F, "t23_noop_no_cat_reminder", [rm(MERR)])


def env_tests():
    e = Env()
    errs = []
    r = e.call("get_current_timestamp", {})
    errs.append(("call before reset", r["ok"] is False))
    e.reset("t01_add_passport_date")
    checks = [
        (("get_current_timestamp", {}), True, NOW),
        (("datetime_info_to_timestamp", dict(year=2026, month=5, day=27, hour=10, minute=0, second=0)), True, 1779901200.0),
        (("timestamp_to_datetime_info", {"timestamp": NOW}), True,
         {"year": 2026, "month": 5, "day": 15, "hour": 9, "minute": 30, "second": 0, "isoweekday": 5}),
        (("shift_timestamp", {"timestamp": NOW, "hours": 2}), True, NOW + 7200),
        (("shift_timestamp", {"timestamp": NOW, "days": 1, "minutes": -30}), True, NOW + 86400 - 1800),
        (("get_current_location", {}), True, {"latitude": HERE[0], "longitude": HERE[1]}),
        (("add_reminder", {"content": "x", "reminder_timestamp": "1779901200"}), False, None),
        (("add_reminder", {"content": "x"}), False, None),
        (("add_reminder", {"content": "x", "reminder_timestamp": 1.0, "latitude": 1.0}), False, None),
        (("add_reminder", {"content": "x", "reminder_timestamp": 1.0, "bogus": 1}), False, None),
        (("add_reminder", {"content": "x", "reminder_timestamp": float("nan")}), False, None),
        (("add_reminder", {"content": "x", "reminder_timestamp": True}), False, None),
        (("modify_reminder", {"reminder_id": BATH}), False, None),
        (("modify_reminder", {"reminder_id": "nope", "content": "x"}), False, None),
        (("remove_reminder", {"reminder_id": "nope"}), False, None),
        (("search_reminder", {}), False, None),
        (("datetime_info_to_timestamp", dict(year=2026, month=2, day=30, hour=0, minute=0, second=0)), False, None),
        (("shift_timestamp", {"timestamp": NOW, "hours": 1.5}), False, None),
        (("shift_timestamp", {"timestamp": NOW, "days": 10 ** 12}), False, None),
        (("nope", {}), False, None),
        (("add_reminder", "not a dict"), False, None),
        ((None, None), False, None),
    ]
    for (tool, args), ok, res in checks:
        r = e.call(tool, args)
        json.dumps(r)
        good = r["ok"] is ok and (res is None or r["result"] == res) and set(r) == {"tool", "args", "ok", "result", "error"}
        if ok is False:
            good = good and isinstance(r["error"], str) and r["result"] is None
        errs.append((f"{tool} {args}", good))
    r = e.call("search_reminder", {"content": "tickets"})
    errs.append(("search tickets", r["ok"] and len(r["result"]) == 3))
    r = e.call("search_reminder", {"reminder_timestamp_upperbound": NOW})
    errs.append(("search gone off", r["ok"] and {x["reminder_id"] for x in r["result"]} == {LIB, COMP, MERR}))
    r = e.call("search_reminder", {"latitude": BATH_LOC[0], "longitude": BATH_LOC[1]})
    errs.append(("search lat/lon", r["ok"] and [x["reminder_id"] for x in r["result"]] == [BATH]))
    r = e.call("search_reminder", {"content": "dentist", "latitude": None})
    errs.append(("null filter = not given", r["ok"] and len(r["result"]) == 1))
    # modify stamps creation time; ids deterministic
    e.call("modify_reminder", {"reminder_id": DRY, "content": "Pick up dry cleaning"})
    errs.append(("modify stamps", e.state()["REMINDER"]["seed"][DRY]["creation_timestamp"] == NOW))
    e2 = Env(); e2.reset("t01_add_passport_date")
    e3 = Env(); e3.reset("t01_add_passport_date")
    a = e2.call("add_reminder", {"content": "a", "reminder_timestamp": NOW})["result"]
    b = e3.call("add_reminder", {"content": "a", "reminder_timestamp": NOW})["result"]
    errs.append(("deterministic ids", a == b))
    # state() round-trip equals pre-state file after reset
    e4 = Env(); e4.reset("t17_answer_upcoming")
    with open("<data>/"
              "state_000.json") as fh:
        errs.append(("state == pre-state file", e4.state() == json.load(fh)))
    # location off
    e4._base["SETTING"][0]["location_service"] = False
    r = e4.call("get_current_location", {})
    errs.append(("location off", not r["ok"] and r["error"].startswith("PermissionError")))
    return errs


def main():
    bad = 0
    for name, good in env_tests():
        if not good:
            bad += 1
            print("ENV FAIL:", name)
    t0 = time.time()
    n = 0
    for c in CASES:
        if c is None:
            continue
        expect, task, calls, answer, tamper, note = c
        got = run(task, calls, answer, tamper)
        n += 1
        if got != expect:
            bad += 1
            print(f"MISMATCH {task}: expected {expect} got {got} :: {note or calls}")
    import os
    qa = os.path.join(os.path.dirname(os.path.abspath(__file__)), "qa_replies.json")
    if os.path.exists(qa):  # independently written, labelled replies for t17-t21
        with open(qa) as fh:
            for d in json.load(fh):
                n += 1
                got = run(d["task"], [], d["answer"])
                if got != d["expect"]:
                    bad += 1
                    print(f"MISMATCH {d['task']}: expected {d['expect']} got {got} :: {d['answer']!r}")
    print(f"{n} verifier cases, {bad} failures, {time.time() - t0:.2f}s")
    # robustness: garbage inputs never raise
    for args in [(None, None, None, None, None), ("t01_add_passport_date", {}, {}, None, None),
                 ("t17_answer_upcoming", None, {"REMINDER": 5}, [], 5), ("nope", None, None, None, None)]:
        assert verify(*args) == "FAIL"
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
