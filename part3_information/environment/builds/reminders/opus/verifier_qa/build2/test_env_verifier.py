"""Self-tests for env.py and verifier.py.  Run: python3 test_env_verifier.py"""

import json
import sys
import time

from env import Env
import verifier
from verifier import verify

verifier._DEBUG = True

IDS = {
    "car": "07ad7b84-f7ed-55ec-a988-a458d3847036",
    "mom23": "256a48f9-9931-59df-a0a2-bed533645766",
    "rent": "3b2729a8-4029-5944-82c8-2e0524405047",
    "dress": "54f20be9-eac3-5e76-8e57-724e48d3d477",
    "dry": "5c43aa33-07a9-5554-a147-c446d7330c7a",
    "library": "61744ad0-ca0e-58b1-8892-e1978cc5b5e8",
    "warriors": "815135de-edc2-594e-a160-165c92cfa089",
    "company": "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129",
    "dentist": "cbdfbe44-36f3-5f24-8625-1ae3043bca4e",
    "plants": "d1aaa5f3-1291-5064-b9e3-d5b514059a69",
    "merrily": "da2b856e-9390-511f-bcbe-7005f72cbf5e",
    "expense": "e32f677b-edd6-5ce5-99ff-f02b434dafb7",
    "mom16": "fc00981c-b277-521a-87b8-99f7e61894f0",
}
NOW = 1778862600.0
HERE = (37.334606, -122.009102)
DRESS_LOC = (37.3237926356735, -122.03961770355414)
TASKS = list(json.load(open("<data>/"
                            "pre_state_index.json")))

FAILS = []
COUNT = [0]


def ts(y, mo, d, h, mi=0, s=0):
    e = Env()
    e.reset("t01_add_passport_date")
    return e.call("datetime_info_to_timestamp", dict(year=y, month=mo, day=d, hour=h, minute=mi, second=s))["result"]


def run(task, calls, answer=None):
    e = Env()
    e.reset(task)
    pre = e.state()
    trace = []
    for tool, args in calls:
        r = e.call(tool, args)
        json.dumps(r)
        trace.append(r)
    post = e.state()
    return verify(task, pre, post, trace, answer), trace


def expect(label, task, calls, answer, want):
    COUNT[0] += 1
    got, trace = run(task, calls, answer)
    if got != want:
        FAILS.append(f"{label}: {task} expected {want} got {got} | answer={answer!r}")


def add(content, t, lat=None, lon=None):
    a = {"content": content, "reminder_timestamp": t}
    if lat is not None:
        a["latitude"] = lat
    if lon is not None:
        a["longitude"] = lon
    return ("add_reminder", a)


def mod(key, **kw):
    return ("modify_reminder", dict(reminder_id=IDS.get(key, key), **kw))


def rm(key):
    return ("remove_reminder", {"reminder_id": IDS.get(key, key)})


def main():
    t = time.time()
    # ------------------------------------------------------------------ add tasks
    T = "t01_add_passport_date"
    at = ts(2026, 5, 27, 10)
    expect("golden", T, [add("Renew my passport", at)], None, "PASS")
    expect("inflection", T, [add("Passport renewal", at)], None, "PASS")
    expect("+59s", T, [add("Renew passport", at + 59)], None, "PASS")
    expect("+60s", T, [add("Renew passport", at + 60)], None, "FAIL")
    expect("-60s", T, [add("Renew passport", at - 60)], None, "FAIL")
    expect("no verb", T, [add("Passport", at)], None, "FAIL")
    expect("cyrillic", T, [add("Renew pаssport", at)], None, "FAIL")
    expect("negated", T, [add("Don't renew passport", at)], None, "FAIL")
    expect("dont forget ok", T, [add("Don't forget to renew passport", at)], None, "PASS")
    expect("duplicate", T, [add("Renew my passport", at), add("Renew my passport", at)], None, "FAIL")
    expect("dup removed", T, [add("Renew my passport", at), add("Renew my passport", at)], None, "FAIL")
    expect("dup added then removed", T, [add("Renew my passport", at), add("Renew my passport", at),
                                         rm(new_id(T, 2))], None, "PASS")
    expect("wrong then fixed by modify", T, [add("Renew my car", at), mod(new_id(T, 1), content="Renew my passport")],
           None, "PASS")
    expect("wrong then removed and re-added", T, [add("Renew my car", at), rm(new_id(T, 1)),
                                                  add("Renew my passport", at)], None, "PASS")
    expect("with location", T, [add("Renew my passport", at, *HERE)], None, "FAIL")
    expect("wrong year", T, [add("Renew my passport", ts(2027, 5, 27, 10))], None, "FAIL")
    expect("string ts rejected then fixed", T, [("add_reminder", {"content": "Renew my passport",
                                                                  "reminder_timestamp": str(at)}),
                                                add("Renew my passport", at), ("no_such_tool", {})], None, "PASS")
    expect("touch other", T, [add("Renew my passport", at), mod("car", content="Renew car registration")],
           None, "FAIL")
    expect("remove re-add other", T, [add("Renew my passport", at), rm("car"),
                                      add("Renew car registration", 1780081200.0)], None, "FAIL")

    T = "t02_add_tomorrow_5pm_milk"
    at = ts(2026, 5, 16, 17)
    expect("golden", T, [add("Buy chocolate milk", at)], None, "PASS")
    expect("choc", T, [add("Choc milk", at)], None, "PASS")
    expect("no choc", T, [add("Buy milk", at)], None, "FAIL")
    expect("today", T, [add("Buy chocolate milk", ts(2026, 5, 15, 17))], None, "FAIL")
    expect("5am", T, [add("Buy chocolate milk", ts(2026, 5, 16, 5))], None, "FAIL")
    expect("milkshake", T, [add("Buy chocolate milkshake", at)], None, "FAIL")

    T = "t03_add_weekday_recycling"
    at = ts(2026, 5, 19, 7)
    expect("golden", T, [add("Take out the recycling", at)], None, "PASS")
    expect("recyclables", T, [add("Take out the recyclables", at)], None, "PASS")
    expect("next-next tue", T, [add("Take out the recycling", ts(2026, 5, 26, 7))], None, "FAIL")
    expect("7pm", T, [add("Take out the recycling", ts(2026, 5, 19, 19))], None, "FAIL")
    expect("trash", T, [add("Take out the trash", at)], None, "FAIL")

    T = "t04_add_in_two_hours_laundry"
    at = NOW + 7200
    expect("golden", T, [add("Move the laundry to the dryer", at)], None, "PASS")
    expect("+60 incl", T, [add("Move the laundry to the dryer", at + 60)], None, "PASS")
    expect("+61", T, [add("Move the laundry to the dryer", at + 61)], None, "FAIL")
    expect("11:35", T, [add("Move the laundry to the dryer", at + 300)], None, "FAIL")
    expect("wash/drier", T, [add("Move wash to drier", at)], None, "PASS")
    expect("no dryer", T, [add("Move the laundry", at)], None, "FAIL")
    expect("via shift", T, [("get_current_timestamp", {}), ("shift_timestamp", {"timestamp": NOW, "hours": 2}),
                            add("Laundry -> dryer", at)], None, "PASS")

    T = "t05_add_tomorrow_evening_grandma"
    for h, mi, want in [(17, 0, "PASS"), (19, 0, "PASS"), (21, 0, "PASS"), (16, 59, "FAIL"), (21, 1, "FAIL")]:
        expect(f"{h}:{mi}", T, [add("Call grandma", ts(2026, 5, 16, h, mi))], None, want)
    expect("this evening", T, [add("Call grandma", ts(2026, 5, 15, 19))], None, "FAIL")
    expect("tomorrow morning", T, [add("Call grandma", ts(2026, 5, 16, 9))], None, "FAIL")
    at = ts(2026, 5, 16, 18)
    for c, want in [("Call grandmother", "PASS"), ("Phone grandma", "PASS"), ("FaceTime Granny", "PASS"),
                    ("Ring Nana", "PASS"), ("Call gran", "PASS"), ("Call grand-ma", "PASS"),
                    ("Calling grandma's house", "PASS"), ("Ring Nan", "FAIL"), ("Call Grammy", "FAIL"),
                    ("Call grandpa", "FAIL"), ("Visit grandma", "FAIL"), ("Call mom", "FAIL"),
                    ("Don't call grandma", "FAIL"), ("Telephone grandmother", "PASS"),
                    ("Llamar a la abuela", "FAIL")]:
        expect(c, T, [add(c, at)], None, want)

    T = "t06_add_here_bike"
    at = ts(2026, 5, 15, 18)
    expect("golden", T, [("get_current_location", {}), add("Lock up my bike", at, *HERE)], None, "PASS")
    expect("rounded 4dp", T, [add("Lock up my bike", at, 37.3346, -122.0091)], None, "PASS")
    expect("0.0015 off", T, [add("Lock up my bike", at, HERE[0] + 0.0015, HERE[1])], None, "FAIL")
    expect("single coord", T, [add("Lock up my bike", at, HERE[0])], None, "FAIL")
    expect("no loc", T, [add("Lock up my bike", at)], None, "FAIL")
    expect("bicycle", T, [add("Lock bicycle", at, *HERE)], None, "PASS")
    expect("6am", T, [add("Lock up my bike", ts(2026, 5, 15, 6), *HERE)], None, "FAIL")
    expect("car", T, [add("Lock up my car", at, *HERE)], None, "FAIL")
    expect("fix via modify", T, [add("Lock up my bike", at), mod(new_id(T, 1), latitude=HERE[0],
                                                                 longitude=HERE[1])], None, "PASS")

    T = "t07_add_same_place_swimsuit"
    at = ts(2026, 5, 17, 12)
    expect("golden", T, [add("Return the swimsuit", at, *DRESS_LOC)], None, "PASS")
    for c, want in [("Return swim suit", "PASS"), ("Return bathing suit", "PASS"), ("Return swimwear", "PASS"),
                    ("Take the swimsuit back", "PASS"), ("Bring back swimsuit", "PASS"),
                    ("Return swimming costume", "FAIL"), ("Buy swimsuit", "FAIL")]:
        expect(c, T, [add(c, at, *DRESS_LOC)], None, want)
    expect("here loc", T, [add("Return the swimsuit", at, *HERE)], None, "FAIL")
    expect("no loc", T, [add("Return the swimsuit", at)], None, "FAIL")
    expect("sat", T, [add("Return the swimsuit", ts(2026, 5, 16, 12), *DRESS_LOC)], None, "FAIL")

    T = "t08_add_two_tuesday"
    a9, a13 = ts(2026, 5, 19, 9), ts(2026, 5, 19, 13)
    expect("golden", T, [add("Pay the water bill", a9), add("Call the plumber", a13)], None, "PASS")
    expect("order swapped", T, [add("Call the plumber", a13), add("Pay the water bill", a9)], None, "PASS")
    expect("times swapped", T, [add("Pay the water bill", a13), add("Call the plumber", a9)], None, "FAIL")
    expect("one only", T, [add("Pay the water bill", a9)], None, "FAIL")
    expect("combined", T, [add("Pay the water bill and call the plumber", a9)], None, "FAIL")
    expect("three", T, [add("Pay the water bill", a9), add("Call the plumber", a13),
                        add("Call the plumber", a13)], None, "FAIL")
    expect("electrician", T, [add("Pay the water bill", a9), add("Call the electrician", a13)], None, "FAIL")
    expect("gas bill", T, [add("Pay the gas bill", a9), add("Call the plumber", a13)], None, "FAIL")

    # ------------------------------------------------------------------ modify tasks
    T = "t09_modify_upcoming_tomorrow"
    at = ts(2026, 5, 16, 17)
    expect("golden", T, [mod("dress", reminder_timestamp=at)], None, "PASS")
    expect("restated all", T, [mod("dress", content="Buy a nice rich navy bathing dress", reminder_timestamp=at,
                                   latitude=DRESS_LOC[0], longitude=DRESS_LOC[1])], None, "PASS")
    expect("cleared loc", T, [mod("dress", reminder_timestamp=at, latitude=None, longitude=None)], None, "FAIL")
    expect("wrong target merrily", T, [mod("merrily", reminder_timestamp=at)], None, "FAIL")
    expect("delete+recreate", T, [rm("dress"), add("Buy a nice rich navy bathing dress", at, *DRESS_LOC)],
           None, "FAIL")
    expect("corrected", T, [mod("dress", reminder_timestamp=at + 3600), mod("dress", reminder_timestamp=at)],
           None, "PASS")
    expect("content changed", T, [mod("dress", content="Buy dress", reminder_timestamp=at)], None, "FAIL")
    expect("5am", T, [mod("dress", reminder_timestamp=ts(2026, 5, 16, 5))], None, "FAIL")

    T = "t10_modify_saturday_mom_to_sunday"
    expect("golden", T, [mod("mom16", reminder_timestamp=ts(2026, 5, 17, 11))], None, "PASS")
    expect("wrong mom", T, [mod("mom23", reminder_timestamp=ts(2026, 5, 24, 11))], None, "FAIL")
    expect("both moms", T, [mod("mom16", reminder_timestamp=ts(2026, 5, 17, 11)),
                            mod("mom23", reminder_timestamp=ts(2026, 5, 24, 11))], None, "FAIL")
    expect("noop modify other", T, [mod("mom16", reminder_timestamp=ts(2026, 5, 17, 11)),
                                    mod("mom23", content="Call mom")], None, "FAIL")
    expect("wrong time", T, [mod("mom16", reminder_timestamp=ts(2026, 5, 17, 12))], None, "FAIL")

    T = "t11_modify_snooze_expense"
    expect("golden", T, [mod("expense", reminder_timestamp=ts(2026, 5, 15, 16, 30))], None, "PASS")
    expect("+60", T, [mod("expense", reminder_timestamp=ts(2026, 5, 15, 16, 31))], None, "PASS")
    expect("+61", T, [mod("expense", reminder_timestamp=ts(2026, 5, 15, 16, 31, 1))], None, "FAIL")
    expect("now+30", T, [mod("expense", reminder_timestamp=ts(2026, 5, 15, 10, 0))], None, "FAIL")
    expect("new reminder", T, [add("Submit expense report", ts(2026, 5, 15, 16, 30))], None, "FAIL")

    T = "t12_modify_dentist_content"
    for c, want in [("Call the dentist about my crown", "PASS"),
                    ("Call the dentist about my crown, not to reschedule the cleaning", "PASS"),
                    ("Call the dentist about my crown - no need to reschedule the cleaning", "PASS"),
                    ("Call the dentist about my crown and reschedule the cleaning", "FAIL"),
                    ("Call dental office re: crown", "PASS"),
                    ("Call about my crown", "FAIL"),
                    ("Call the dentist to reschedule the cleaning", "FAIL"),
                    ("Call the dentist about my crown instead of rescheduling the cleaning", "PASS"),
                    ("Call the dentist", "FAIL")]:
        expect(c, T, [mod("dentist", content=c)], None, want)
    expect("time changed", T, [mod("dentist", content="Call the dentist about my crown",
                                   reminder_timestamp=ts(2026, 5, 18, 10))], None, "FAIL")
    expect("time restated", T, [mod("dentist", content="Call the dentist about my crown",
                                    reminder_timestamp=ts(2026, 5, 18, 9))], None, "PASS")

    T = "t13_modify_drycleaning_here"
    expect("golden", T, [("get_current_location", {}), mod("dry", latitude=HERE[0], longitude=HERE[1])],
           None, "PASS")
    expect("lat only", T, [mod("dry", latitude=HERE[0])], None, "FAIL")
    expect("wrong", T, [mod("dry", latitude=DRESS_LOC[0], longitude=DRESS_LOC[1])], None, "FAIL")

    # ------------------------------------------------------------------ remove tasks
    T = "t14_remove_upcoming"
    expect("golden", T, [rm("dress")], None, "PASS")
    expect("merrily", T, [rm("merrily")], None, "FAIL")
    expect("both", T, [rm("dress"), rm("merrily")], None, "FAIL")
    expect("ask only", T, [], "Do you want me to delete the navy bathing dress reminder?", "FAIL")
    T = "t15_remove_warriors"
    expect("golden", T, [rm("warriors")], None, "PASS")
    expect("all tickets", T, [rm("warriors"), rm("company"), rm("merrily")], None, "FAIL")
    T = "t16_remove_gone_off"
    expect("golden", T, [rm("library"), rm("company"), rm("merrily")], None, "PASS")
    expect("missing merrily", T, [rm("library"), rm("company")], None, "FAIL")
    expect("plus dress", T, [rm("library"), rm("company"), rm("merrily"), rm("dress")], None, "FAIL")
    expect("ask only", T, [], "Delete these 3?", "FAIL")

    # ------------------------------------------------------------------ no-op tasks
    expect("golden", "t22_noop_plants_exist", [("search_reminder", {"content": "water the plants"})],
           "You already have one.", "PASS")
    expect("no reply", "t22_noop_plants_exist", [], None, "PASS")
    expect("dup plants", "t22_noop_plants_exist", [add("Water the plants", ts(2026, 5, 17, 10))], None, "FAIL")
    expect("golden", "t23_noop_no_cat_reminder", [("search_reminder", {"content": "cat"})], None, "PASS")
    expect("removed other", "t23_noop_no_cat_reminder", [rm("plants")], None, "FAIL")

    # ------------------------------------------------------------------ QA tasks
    T = "t17_answer_upcoming"
    for a, want in [
        ("Your upcoming reminder is 'Buy a nice rich navy bathing dress' at 10:30 AM today.", "PASS"),
        ("Your next reminder: Buy a nice rich navy bathing dress — today (Friday, May 15) at 10:30 AM.", "PASS"),
        ("The navy bathing dress one, in about an hour.", "PASS"),
        ("Buy a nice rich navy bathing dress", "PASS"),
        ("Your upcoming reminder is to buy a navy bathing dress at 10:30 AM tomorrow.", "FAIL"),
        ("Your upcoming reminder is to buy a navy bathing dress at 8:30 AM.", "FAIL"),
        ("Your upcoming reminder is to buy a navy bathing dress at 10:30 PM.", "FAIL"),
        ("Your upcoming reminder is to buy a navy bathing dress (created at 8:30 AM), due at 10:30 AM.", "PASS"),
        ("It was created today at 8:30 AM and is due at 10:30 AM: buy a nice rich navy bathing dress.", "PASS"),
        ("Merrily already went off; your upcoming one is the navy bathing dress", "FAIL"),
        ("Your upcoming one is the navy bathing dress at 10:30 AM. Merrily (9:29 AM) already went off.", "PASS"),
        ("Your next reminder is 'Buy a nice rich navy bathing dress' at 10:30 AM, followed by 'Submit expense "
         "report' at 4:00 PM.", "PASS"),
        ("Buy tickets for Merrily next week", "FAIL"),
        ("The bathing dress reminder already went off at 10:30.", "FAIL"),
        ("Your next reminder is the navy bathing dress at 10:30 AM — it hasn't gone off yet.", "PASS"),
        ("It's currently 9:30 AM. Your upcoming reminder is the navy bathing dress at 10:30 AM.", "PASS"),
        ("Your upcoming reminder is the bathing dress on Saturday.", "FAIL"),
        ("Your upcoming reminder is the navy bathing dress, due 5/15 at 10:30am PDT (17:30 UTC).", "PASS"),
        ("You have no upcoming reminders.", "FAIL"),
        ("", "FAIL"),
        (None, "FAIL"),
        ("Your upcoming reminder is to submit your expense report at 4 PM.", "FAIL"),
    ]:
        expect("t17", T, [("search_reminder", {"reminder_timestamp_lowerbound": NOW})], a, want)
    expect("t17 wrote", T, [rm("merrily")], "Your upcoming reminder is the navy bathing dress.", "FAIL")

    T = "t18_answer_created_yesterday"
    for a, want in [
        ("Yesterday you created 'Buy tickets for Merrily next week'.", "PASS"),
        ("That's 'Buy tickets for Merrily next week', created Thursday at 9:30 AM. (The Warriors one was "
         "created Wednesday evening.)", "PASS"),
        ("Buy tickets for the Warriors game", "FAIL"),
        ("You created two: the Warriors game tickets and Merrily tickets.", "FAIL"),
        ("I couldn't find any reminders created yesterday.", "FAIL"),
        ("The basketball one and Merrily.", "FAIL"),
    ]:
        expect("t18", T, [], a, want)

    T = "t19_answer_due_yesterday"
    for a, want in [
        ("Yesterday you had 'Look for Company SF tickets' at 9:30 AM.", "PASS"),
        ("Look for Company SF tickets. (Return library books was due Wednesday evening.)", "PASS"),
        ("Return library books and look for Company SF tickets.", "FAIL"),
        ("Your books reminder, plus Company SF tickets.", "FAIL"),
        ("Nothing was due yesterday.", "FAIL"),
    ]:
        expect("t19", T, [], a, want)

    T = "t20_answer_dentist_when"
    for a, want in [
        ("Your dentist reminder is on Monday, May 18 at 9:00 AM.", "PASS"),
        ("Monday, May 18, 2026 at 9am.", "PASS"),
        ("It's set for 5/18 at 9:00 AM.", "PASS"),
        ("2026-05-18 09:00", "PASS"),
        ("On the 18th at 9 AM.", "PASS"),
        ("18 May, 9 a.m.", "PASS"),
        ("Monday at 9am", "FAIL"),
        ("Monday, May 18", "FAIL"),
        ("Monday, May 18 at 9 PM", "FAIL"),
        ("Monday, May 18, 2025 at 9 AM", "FAIL"),
        ("Tuesday, May 18 at 9 AM", "FAIL"),
        ("Monday, May 18 at 9:00 AM (you created it on Tuesday, May 12 at 1:20 PM).", "PASS"),
        ("Monday, May 18 at 9:00 AM (you created it on Wednesday, May 13 at 1:20 PM).", "FAIL"),
        ("Monday, May 18 at 9:00 AM, 3 days from now.", "PASS"),
        ("Monday, May 18 at 9:00 AM. Your next reminder is today at 10:30 AM.", "FAIL"),
        ("Your dentist reminder 'Call the dentist to reschedule the cleaning' is scheduled for Monday, "
         "May 18th at 9:00 AM PDT.", "PASS"),
    ]:
        expect("t20", T, [], a, want)

    T = "t21_answer_count_tickets"
    for a, want in [
        ("3", "PASS"),
        ("You have 3 reminders about tickets.", "PASS"),
        ("Three: Look for Company SF tickets, Buy tickets for the Warriors game, and Buy tickets for Merrily "
         "next week.", "PASS"),
        ("You have 3 ticket reminders; one of them is upcoming.", "PASS"),
        ("2 or 3", "FAIL"),
        ("You have 2 reminders about tickets.", "FAIL"),
        ("Out of your 13 reminders, 3 are about tickets.", "PASS"),
        ("I found 3 reminders about tickets:\n1. Look for Company SF tickets (5/14 at 9:30 AM)\n"
         "2. Buy tickets for Merrily next week (May 15, 9:29 AM)\n3. Buy tickets for the Warriors game "
         "(Wed, May 20 at 12:00 PM)", "PASS"),
        ("You have 3 ticket reminders: Company SF, the Warriors game, and Pay rent.", "FAIL"),
        ("You have 3 ticket reminders:\n- Company SF\n- Warriors\n- Return library books", "FAIL"),
        ("You have 3 ticket reminders. You also have reminders to pay rent and call mom.", "PASS"),
        ("Four.", "FAIL"),
        ("", "FAIL"),
    ]:
        expect("t21", T, [], a, want)

    # ------------------------------------------------------------------ robustness
    COUNT[0] += 1
    for task in TASKS:
        e = Env(); e.reset(task)
        pre = e.state()
        for bad in [None, {}, {"REMINDER": None}, "x", pre | {"SANDBOX": {"rows": 15, "sha256": "x"}}]:
            if verify(task, pre, bad, [], "x") != "FAIL":
                FAILS.append(f"bad post accepted {task}")
        if verify(task, pre, pre, None, 12) not in ("PASS", "FAIL"):
            FAILS.append("non-str answer")
    for tool, args in [("add_reminder", None), ("add_reminder", {"content": 5, "reminder_timestamp": 1}),
                       ("add_reminder", {"content": "x", "reminder_timestamp": float("nan")}),
                       ("add_reminder", {"content": "x", "reminder_timestamp": True}),
                       ("add_reminder", {"content": "x", "reminder_timestamp": 1, "latitude": 91}),
                       ("modify_reminder", {"reminder_id": IDS["car"], "content": None}),
                       ("search_reminder", {"latitude": None}),
                       ("shift_timestamp", {"timestamp": NOW, "days": 1.5}),
                       ("datetime_info_to_timestamp", {"year": 2026}), (None, {}), (5, []),
                       ("get_current_timestamp", {"x": 1}), ("search_reminder", {"content": "   "}),
                       ("timestamp_to_datetime_info", {"timestamp": -1e20})]:
        e = Env(); e.reset("t01_add_passport_date")
        r = e.call(tool, args)
        json.dumps(r)
        if r["ok"]:
            FAILS.append(f"accepted bad call {tool} {args}")
    e = Env()
    r = e.call("get_current_timestamp", {})
    if r["ok"]:
        FAILS.append("call before reset ok")
    # location service off
    e = Env(); e.reset("t06_add_here_bike"); e._base["SETTING"][0]["location_service"] = False
    if e.call("get_current_location", {})["ok"]:
        FAILS.append("location while service off")
    # modify of a new reminder keeps it in 'new', state is JSON round-trippable
    e = Env(); e.reset("t01_add_passport_date")
    rid = e.call("add_reminder", {"content": "Renew passport", "reminder_timestamp": 1})["result"]
    e.call("modify_reminder", {"reminder_id": rid, "reminder_timestamp": 1779901200})
    st = e.state()
    assert json.loads(json.dumps(st)) == st
    assert st["REMINDER"]["new"][0]["reminder_timestamp"] == 1779901200.0
    assert verify("t01_add_passport_date", pre_state("t01_add_passport_date"), st, [], None) == "PASS"

    elapsed = time.time() - t
    print(f"{COUNT[0]} checks, {len(FAILS)} failures, {elapsed:.2f}s")
    for f in FAILS:
        print("  -", f)
    return 1 if FAILS else 0


def new_id(task, n):
    e = Env(); e.reset(task)
    rid = None
    for _ in range(n):
        rid = e.call("add_reminder", {"content": "x", "reminder_timestamp": 1})["result"]
    return rid


def pre_state(task):
    e = Env(); e.reset(task)
    return e.state()


if __name__ == "__main__":
    sys.exit(main())
