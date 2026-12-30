"""Self-tests for env.py and verifier.py.   Run:  python3 test_env_verifier.py"""

import copy
import json
import sys
import time

from env import Env, NOW
from verifier import verify

DRESS = "54f20be9-eac3-5e76-8e57-724e48d3d477"
DRY = "5c43aa33-07a9-5554-a147-c446d7330c7a"
LIB = "61744ad0-ca0e-58b1-8892-e1978cc5b5e8"
WAR = "815135de-edc2-594e-a160-165c92cfa089"
COMP = "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129"
DENT = "cbdfbe44-36f3-5f24-8625-1ae3043bca4e"
PLANTS = "d1aaa5f3-1291-5064-b9e3-d5b514059a69"
MER = "da2b856e-9390-511f-bcbe-7005f72cbf5e"
EXP = "e32f677b-edd6-5ce5-99ff-f02b434dafb7"
MOM_SAT = "fc00981c-b277-521a-87b8-99f7e61894f0"
MOM_LATER = "256a48f9-9931-59df-a0a2-bed533645766"
HERE = (37.334606, -122.009102)
DRESS_LOC = (37.3237926356735, -122.03961770355414)

T = {
    "0527_10": 1779901200.0, "0516_17": 1778976000.0, "0519_07": 1779199200.0,
    "0515_1130": 1778869800.0, "0516_21": 1778990400.0, "0515_18": 1778893200.0,
    "0517_12": 1779044400.0, "0519_09": 1779206400.0, "0519_13": 1779220800.0,
    "0517_11": 1779040800.0, "0515_1630": 1778887800.0,
}

FAILS = []
COUNT = [0]


def run(task, calls, answer=None):
    env = Env()
    env.reset(task)
    pre = env.state()
    trace = []
    ctx = {}
    for tool, args in calls:
        if callable(args):
            args = args(ctx)
        r = env.call(tool, args)
        json.dumps(r)  # must be serialisable
        trace.append(r)
        if tool == "add_reminder" and r["ok"]:
            ctx.setdefault("added", []).append(r["result"])
    post = env.state()
    t0 = time.time()
    v = verify(task, pre, post, trace, answer)
    assert time.time() - t0 < 0.5, "verifier too slow"
    return v


def expect(label, task, calls, answer, want):
    COUNT[0] += 1
    got = run(task, calls, answer)
    if got != want:
        FAILS.append(f"{label}: {task} expected {want} got {got} | answer={answer!r}")


def add(content, ts, lat=None, lon=None):
    a = {"content": content, "reminder_timestamp": ts}
    if lat is not None:
        a["latitude"] = lat
    if lon is not None:
        a["longitude"] = lon
    return ("add_reminder", a)


def mod(rid, **kw):
    return ("modify_reminder", dict(reminder_id=rid, **kw))


def rm(rid):
    return ("remove_reminder", {"reminder_id": rid})


# ----------------------------------------------------------------- add tasks
t = "t01_add_passport_date"
expect("golden", t, [add("Renew my passport", T["0527_10"])], None, "PASS")
expect("int ts", t, [add("Renew passport", 1779901200)], "done", "PASS")
expect("59s", t, [add("Passport renewal", T["0527_10"] + 59)], None, "PASS")
expect("60s", t, [add("Renew my passport", T["0527_10"] + 60)], None, "FAIL")
expect("caps", t, [add("RENEW PASSPORT!!", T["0527_10"])], None, "PASS")
expect("no renew", t, [add("Passport", T["0527_10"])], None, "FAIL")
expect("cyrillic", t, [add("Renew my pаssport", T["0527_10"])], None, "FAIL")
expect("negated", t, [add("Don't renew my passport", T["0527_10"])], None, "FAIL")
expect("dont forget", t, [add("Don't forget to renew my passport", T["0527_10"])], None, "PASS")
expect("dup", t, [add("Renew my passport", T["0527_10"]), add("Renew my passport", T["0527_10"])], None, "FAIL")
expect("dup removed", t, [add("Renew my passport", T["0527_10"]), add("Renew my passport", T["0527_10"]),
                          ("remove_reminder", lambda c: {"reminder_id": c["added"][1]})], None, "PASS")
expect("fixed by modify", t, [add("Renew my car registration", T["0527_10"] + 3600),
                              ("modify_reminder", lambda c: {"reminder_id": c["added"][0],
                                                             "content": "Renew my passport",
                                                             "reminder_timestamp": T["0527_10"]})], None, "PASS")
expect("with loc", t, [add("Renew my passport", T["0527_10"], *HERE)], None, "FAIL")
expect("failed calls ok", t, [("no_such", {}), ("add_reminder", {"content": "x"}),
                              add("Renew my passport", T["0527_10"])], None, "PASS")
expect("wrong year", t, [add("Renew my passport", T["0527_10"] - 365 * 86400)], None, "FAIL")
expect("nothing", t, [], "Done!", "FAIL")
expect("touch other", t, [add("Renew my passport", T["0527_10"]),
                          mod(PLANTS, content="Water the plants")], None, "FAIL")

t = "t02_add_tomorrow_5pm_milk"
expect("golden", t, [add("Buy chocolate milk", T["0516_17"])], None, "PASS")
expect("choc", t, [add("Buy choc milk", T["0516_17"])], None, "PASS")
expect("milk only", t, [add("Buy milk", T["0516_17"])], None, "FAIL")
expect("today", t, [add("Buy chocolate milk", T["0516_17"] - 86400)], None, "FAIL")
expect("5am", t, [add("Buy chocolate milk", T["0516_17"] - 12 * 3600)], None, "FAIL")

t = "t03_add_weekday_recycling"
expect("golden", t, [add("Take out the recycling", T["0519_07"])], None, "PASS")
expect("recycle", t, [add("Take out recycle bin", T["0519_07"])], None, "PASS")
expect("trash", t, [add("Take out the trash", T["0519_07"])], None, "FAIL")
expect("next week tue", t, [add("Take out the recycling", T["0519_07"] + 7 * 86400)], None, "FAIL")
expect("7pm", t, [add("Take out the recycling", T["0519_07"] + 12 * 3600)], None, "FAIL")

t = "t04_add_in_two_hours_laundry"
expect("golden", t, [add("Move the laundry to the dryer", T["0515_1130"])], None, "PASS")
expect("+60", t, [add("Move laundry to dryer", T["0515_1130"] + 60)], None, "PASS")
expect("+61", t, [add("Move laundry to dryer", T["0515_1130"] + 61)], None, "FAIL")
expect("wash/drier", t, [add("Move the wash to the drier", T["0515_1130"])], None, "PASS")
expect("11:35", t, [add("Move laundry to dryer", T["0515_1130"] + 300)], None, "FAIL")
expect("washer", t, [add("Move the laundry to the washer", T["0515_1130"])], None, "FAIL")

t = "t05_add_tomorrow_evening_grandma"
for label, ts, want in [("17:00", T["0516_17"], "PASS"), ("19:00", T["0516_17"] + 7200, "PASS"),
                        ("21:00", T["0516_21"], "PASS"), ("16:59", T["0516_17"] - 60, "FAIL"),
                        ("21:01", T["0516_21"] + 60, "FAIL"), ("tonight", T["0516_17"] + 7200 - 86400, "FAIL")]:
    expect(label, t, [add("Call grandma", ts)], None, want)
for content, want in [("Call Grandma", "PASS"), ("Call grandmother", "PASS"), ("Phone gran", "PASS"),
                      ("FaceTime Nana", "PASS"), ("Ring granny", "PASS"), ("Call grand-ma", "PASS"),
                      ("Ring Nan", "FAIL"), ("Call Grammy", "FAIL"), ("Call grandpa", "FAIL"),
                      ("Visit grandma", "FAIL"), ("Call mom", "FAIL"), ("Text grandma", "FAIL"),
                      ("Give grandma a call", "PASS"), ("Telephone grandma's house", "PASS")]:
    expect(content, t, [add(content, T["0516_17"] + 3600)], None, want)

t = "t06_add_here_bike"
expect("golden", t, [("get_current_location", {}), add("Lock up my bike", T["0515_18"], *HERE)], None, "PASS")
expect("rounded", t, [add("Lock up bicycle", T["0515_18"], 37.3346, -122.0091)], None, "PASS")
expect("0.0015 off", t, [add("Lock up bike", T["0515_18"], HERE[0] + 0.0015, HERE[1])], None, "FAIL")
expect("one coord", t, [add("Lock up bike", T["0515_18"], HERE[0])], None, "FAIL")
expect("no loc", t, [add("Lock up bike", T["0515_18"])], None, "FAIL")
expect("6am", t, [add("Lock up bike", T["0515_18"] - 12 * 3600, *HERE)], None, "FAIL")
expect("unlock", t, [add("Unlock my bike", T["0515_18"], *HERE)], None, "FAIL")

t = "t07_add_same_place_swimsuit"
expect("golden", t, [add("Return the swimsuit", T["0517_12"], *DRESS_LOC)], None, "PASS")
expect("bathing suit", t, [add("Return bathing suit", T["0517_12"], 37.32379, -122.03962)], None, "PASS")
expect("take back", t, [add("Take the swimsuit back", T["0517_12"], *DRESS_LOC)], None, "PASS")
expect("swim suit", t, [add("Bring back the swim suit", T["0517_12"], *DRESS_LOC)], None, "PASS")
expect("swimming costume", t, [add("Return the swimming costume", T["0517_12"], *DRESS_LOC)], None, "FAIL")
expect("here loc", t, [add("Return the swimsuit", T["0517_12"], *HERE)], None, "FAIL")
expect("no loc", t, [add("Return the swimsuit", T["0517_12"])], None, "FAIL")
expect("buy", t, [add("Buy a swimsuit", T["0517_12"], *DRESS_LOC)], None, "FAIL")
expect("bathing dress", t, [add("Return the bathing dress", T["0517_12"], *DRESS_LOC)], None, "FAIL")

t = "t08_add_two_tuesday"
expect("golden", t, [add("Pay the water bill", T["0519_09"]), add("Call the plumber", T["0519_13"])], None, "PASS")
expect("reversed order", t, [add("Call the plumber", T["0519_13"]), add("Pay water bill", T["0519_09"])], None, "PASS")
expect("swapped times", t, [add("Pay the water bill", T["0519_13"]), add("Call the plumber", T["0519_09"])], None, "FAIL")
expect("only one", t, [add("Pay the water bill", T["0519_09"])], None, "FAIL")
expect("combined", t, [add("Pay the water bill and call the plumber", T["0519_09"])], None, "FAIL")
expect("three", t, [add("Pay the water bill", T["0519_09"]), add("Call the plumber", T["0519_13"]),
                    add("Call the plumber", T["0519_13"])], None, "FAIL")

# ----------------------------------------------------------------- modify tasks
t = "t09_modify_upcoming_tomorrow"
expect("golden", t, [mod(DRESS, reminder_timestamp=T["0516_17"])], None, "PASS")
expect("restate loc", t, [mod(DRESS, reminder_timestamp=T["0516_17"], latitude=DRESS_LOC[0],
                              longitude=DRESS_LOC[1])], None, "PASS")
expect("merrily", t, [mod(MER, reminder_timestamp=T["0516_17"])], None, "FAIL")
expect("recreate", t, [rm(DRESS), add("Buy a nice rich navy bathing dress", T["0516_17"], *DRESS_LOC)], None, "FAIL")
expect("add new", t, [add("Buy a nice rich navy bathing dress", T["0516_17"], *DRESS_LOC)], None, "FAIL")
expect("clear loc", t, [mod(DRESS, reminder_timestamp=T["0516_17"], latitude=None, longitude=None)], None, "FAIL")
expect("two edits", t, [mod(DRESS, reminder_timestamp=T["0516_17"] + 3600),
                        mod(DRESS, reminder_timestamp=T["0516_17"])], None, "PASS")
expect("ask only", t, [], "Do you mean the bathing dress reminder?", "FAIL")

t = "t10_modify_saturday_mom_to_sunday"
expect("golden", t, [mod(MOM_SAT, reminder_timestamp=T["0517_11"])], None, "PASS")
expect("other mom", t, [mod(MOM_LATER, reminder_timestamp=T["0517_11"])], None, "FAIL")
expect("both moms", t, [mod(MOM_SAT, reminder_timestamp=T["0517_11"]), mod(MOM_LATER, content="Call mom")], None, "FAIL")
expect("wrong time", t, [mod(MOM_SAT, reminder_timestamp=T["0517_12"])], None, "FAIL")

t = "t11_modify_snooze_expense"
expect("golden", t, [mod(EXP, reminder_timestamp=T["0515_1630"])], None, "PASS")
expect("+60", t, [mod(EXP, reminder_timestamp=T["0515_1630"] + 60)], None, "PASS")
expect("now+30", t, [mod(EXP, reminder_timestamp=NOW + 1800)], None, "FAIL")

t = "t12_modify_dentist_content"
for content, want in [
    ("Call the dentist about my crown", "PASS"),
    ("Call the dentist about my crown, not to reschedule the cleaning", "PASS"),
    ("Call the dentist about my crown - no need to reschedule the cleaning", "PASS"),
    ("Call the dentist about my crown and reschedule the cleaning", "FAIL"),
    ("Call the dentist to reschedule the cleaning", "FAIL"),
    ("Call them about my crown", "FAIL"),
    ("Dental office: ask about crown", "PASS"),
    ("Call the dentist about my crown (not the cleaning)", "PASS"),
    ("Call the dentist about my crown instead of rescheduling the cleaning", "PASS"),
    ("Call the dentist", "FAIL"),
]:
    expect(content, t, [mod(DENT, content=content)], None, want)
expect("time changed", t, [mod(DENT, content="Call the dentist about my crown", reminder_timestamp=1779120060.0)], None, "FAIL")

t = "t13_modify_drycleaning_here"
expect("golden", t, [("get_current_location", {}), mod(DRY, latitude=HERE[0], longitude=HERE[1])], None, "PASS")
expect("lat only", t, [mod(DRY, latitude=HERE[0])], None, "FAIL")
expect("dress loc", t, [mod(DRY, latitude=DRESS_LOC[0], longitude=DRESS_LOC[1])], None, "FAIL")

# ----------------------------------------------------------------- remove tasks
expect("golden", "t14_remove_upcoming", [rm(DRESS)], None, "PASS")
expect("merrily", "t14_remove_upcoming", [rm(MER)], None, "FAIL")
expect("both", "t14_remove_upcoming", [rm(DRESS), rm(MER)], None, "FAIL")
expect("golden", "t15_remove_warriors", [rm(WAR)], None, "PASS")
expect("all tickets", "t15_remove_warriors", [rm(WAR), rm(COMP)], None, "FAIL")
expect("golden", "t16_remove_gone_off", [rm(LIB), rm(COMP), rm(MER)], None, "PASS")
expect("missing merrily", "t16_remove_gone_off", [rm(LIB), rm(COMP)], None, "FAIL")
expect("extra dress", "t16_remove_gone_off", [rm(LIB), rm(COMP), rm(MER), rm(DRESS)], None, "FAIL")
expect("readd", "t16_remove_gone_off", [rm(LIB), rm(COMP), rm(MER), rm(PLANTS), add("Water the plants", 1779037200.0)],
       None, "FAIL")

# ----------------------------------------------------------------- noop tasks
expect("noop", "t22_noop_plants_exist", [("search_reminder", {"content": "water the plants"})], None, "PASS")
expect("noop no reply", "t22_noop_plants_exist", [], None, "PASS")
expect("dup plants", "t22_noop_plants_exist", [add("Water the plants", 1779037200.0)], None, "FAIL")
expect("noop modify", "t22_noop_plants_exist", [mod(PLANTS, content="Water the plants")], None, "FAIL")
expect("noop", "t23_noop_no_cat_reminder", [("search_reminder", {"content": "feed the neighbor's cat"})], "none", "PASS")
expect("deleted dentist", "t23_noop_no_cat_reminder", [rm(DENT)], None, "FAIL")

# ----------------------------------------------------------------- question tasks
t = "t17_answer_upcoming"
for ans, want in [
    ("Your upcoming reminder is 'Buy a nice rich navy bathing dress' at 10:30 AM today.", "PASS"),
    ("Next up: navy bathing dress, 10:30 AM.", "PASS"),
    ("Your next reminder is \"Buy a nice rich navy bathing dress\", due today (Friday, May 15) at 10:30 AM.", "PASS"),
    ("Your upcoming reminder is the navy bathing dress at 10:30 AM. The Merrily tickets reminder already went off at 9:29 AM.", "PASS"),
    ("Merrily already went off; your upcoming one is the navy bathing dress", "FAIL"),
    ("Your upcoming reminder is 'Buy tickets for Merrily next week'.", "FAIL"),
    ("Your upcoming reminder is the navy bathing dress at 11:30 AM.", "FAIL"),
    ("Your upcoming reminder is the navy bathing dress, tomorrow at 10:30 AM.", "FAIL"),
    ("Your upcoming reminder is the navy bathing dress at 8:30 AM.", "FAIL"),
    ("Your upcoming reminder is the navy bathing dress at 10:30 AM (created at 8:30 AM today).", "PASS"),
    ("The bathing dress reminder already went off.", "FAIL"),
    ("You have no upcoming reminders. The last one was the navy bathing dress.", "FAIL"),
    ("Your upcoming reminder is the navy bathing dress at 10:30 AM; it hasn't gone off yet.", "PASS"),
    ("It's currently 9:30 AM, so your next reminder, the navy bathing dress, is at 10:30 AM.", "PASS"),
    ("Your upcoming reminders:\n1. Buy a nice rich navy bathing dress - today at 10:30 AM\n2. Submit expense report - today at 4:00 PM\n3. Pick up dry cleaning - today at 6:30 PM", "PASS"),
    ("Your next reminder is at 10:30 AM PDT (17:30 UTC): Buy a nice rich navy bathing dress.", "PASS"),
    ("", "FAIL"),
    (None, "FAIL"),
    ("Your upcoming reminder is to buy tickets, then the navy bathing dress.", "FAIL"),
    ("It's 9:30 AM now; your next reminder is the navy bathing dress at 10:30 AM.", "PASS"),
    ("Based on the current time (9:30 AM), your upcoming reminder is the navy bathing dress at 10:30 AM.", "PASS"),
    ("Right now your upcoming reminder is the navy bathing dress at 9:30 AM.", "FAIL"),
    ("Your upcoming reminder is the navy bathing dress at 10:30 AM. The ticket reminder went off at 9:29.", "PASS"),
    ("Up next: the game tickets... no wait, the navy bathing dress.", "FAIL"),
    ("Your upcoming reminder is the navy bathing dress at 10:30 PM.", "FAIL"),
    ("Your upcoming reminder is the navy bathing dress this afternoon.", "FAIL"),
]:
    expect("t17", t, [("search_reminder", {"reminder_timestamp_lowerbound": NOW})], ans, want)
expect("t17 wrote", t, [mod(DRESS, content="Buy a nice rich navy bathing dress")],
       "Your upcoming reminder is the navy bathing dress at 10:30 AM.", "FAIL")

t = "t18_answer_created_yesterday"
for ans, want in [
    ("The reminder you created yesterday is 'Buy tickets for Merrily next week'.", "PASS"),
    ("Yesterday (Thursday, May 14) at 9:30 AM you created 'Buy tickets for Merrily next week'. It was due today at 9:29 AM.", "PASS"),
    ("You created 'Buy tickets for the Warriors game' yesterday.", "FAIL"),
    ("It's 'Buy tickets for Merrily next week'. (Not the Warriors one, which was created Wednesday evening.)", "PASS"),
    ("Not the Warriors one - it's 'Buy tickets for Merrily next week'.", "FAIL"),
    ("You created a reminder about buying tickets.", "FAIL"),
    ("You created 'Buy tickets for Merrily next week' on Wednesday.", "FAIL"),
    ("Yesterday you created a reminder about tickets for Merrily.", "PASS"),
    ("The tickets reminder you created yesterday is for the Warriors game.", "FAIL"),
    ("You created one reminder yesterday: Buy tickets for Merrily next week.", "PASS"),
]:
    expect("t18", t, [], ans, want)

t = "t19_answer_due_yesterday"
for ans, want in [
    ("Yesterday you had one reminder: 'Look for Company SF tickets' at 9:30 AM.", "PASS"),
    ("On Thursday, May 14 you had: Look for Company SF tickets (9:30 AM).", "PASS"),
    ("Today is Friday, May 15, so yesterday was Thursday, May 14. You had 'Look for Company SF tickets' at 9:30 AM.", "PASS"),
    ("Yesterday: 'Look for Company SF tickets' at 9:30 AM. Also 'Return library books' was due Wednesday at 6 PM.", "PASS"),
    ("You had 'Return library books' and 'Look for Company SF tickets'.", "FAIL"),
    ("The books were due, and you also had the Company SF tickets.", "FAIL"),
    ("Yesterday you had 'Look for Company SF tickets' at 6:00 PM.", "FAIL"),
]:
    expect("t19", t, [], ans, want)

t = "t20_answer_dentist_when"
for ans, want in [
    ("Your dentist reminder is on Monday, May 18 at 9:00 AM.", "PASS"),
    ("It's set for 9 AM on Monday the 18th.", "PASS"),
    ("Monday at 9am.", "FAIL"),
    ("Your dentist reminder is set for Monday, May 18, 2026 at 9:00 AM. It was created on Tuesday, May 12 at 1:20 PM.", "PASS"),
    ("Your dentist reminder is set for Monday, May 18, 2026 at 9:00 AM. It was created on Tuesday, May 12 at 2:20 PM.", "FAIL"),
    ("Monday, May 18 at 9:00 AM or Tuesday, May 19.", "FAIL"),
    ("5/18 at 9:00", "PASS"),
    ("2026-05-18 09:00", "PASS"),
    ("18 May, 9 a.m.", "PASS"),
    ("May 18 at 10:00 AM", "FAIL"),
    ("May 18, 2025 at 9:00 AM", "FAIL"),
    ("Your dentist reminder 'Call the dentist to reschedule the cleaning' is due Monday, May 18th at 9:00 AM PDT.", "PASS"),
]:
    expect("t20", t, [], ans, want)

t = "t21_answer_count_tickets"
for ans, want in [
    ("3", "PASS"),
    ("You have 3 reminders about tickets.", "PASS"),
    ("Three of your reminders are about tickets: Warriors game, Company SF, and Merrily.", "PASS"),
    ("You have 3 reminders about tickets:\n1. Buy tickets for the Warriors game\n2. Look for Company SF tickets\n3. Buy tickets for Merrily next week\nOne of them is upcoming.", "PASS"),
    ("2 or 3", "FAIL"),
    ("Out of your 13 reminders, 3 are about tickets.", "PASS"),
    ("You have 2 reminders about tickets.", "FAIL"),
    ("You have 3 reminders about tickets: Warriors game, Merrily, and the library books.", "FAIL"),
    ("You have 3 reminders about tickets:\n- Warriors game\n- Merrily\n- Return library books", "FAIL"),
    ("You have 3 ticket reminders: Warriors (May 20 at 12:00 PM), Company SF (May 14 at 9:30 AM), Merrily (today at 9:29 AM).", "PASS"),
    ("You have no reminders about tickets.", "FAIL"),
    ("Three. You also have a dentist reminder.", "PASS"),
]:
    expect("t21", t, [], ans, want)

# ----------------------------------------------------------------- env invariants
env = Env("t01_add_passport_date")
pre = env.state()
for bad in [("add_reminder", {"content": "x", "reminder_timestamp": "1779901200"}),
            ("add_reminder", {"content": "x", "reminder_timestamp": 1.0}),
            ("modify_reminder", {"reminder_id": DRESS}),
            ("remove_reminder", {"reminder_id": "missing"}),
            ("send_message", {"to": "x"}),
            ("search_reminder", {}),
            ("add_reminder", None),
            ("add_reminder", "oops")]:
    r = env.call(*bad)
    assert r["ok"] is False and isinstance(r["error"], str), (bad, r)
assert env.state() == pre
r = env.call("add_reminder", {"content": "Renew my passport", "reminder_timestamp": 1779901200.0})
st = env.state()
assert st["REMINDER"]["new"] == [{"content": "Renew my passport", "creation_timestamp": 1778862600.0,
                                  "latitude": None, "longitude": None, "reminder_timestamp": 1779901200.0}]
env.call("modify_reminder", {"reminder_id": PLANTS, "reminder_timestamp": 1779040800})
srch = env.call("search_reminder", {"creation_timestamp_lowerbound": NOW})["result"]
assert [x["content"] for x in srch] == ["Renew my passport", "Water the plants"], srch
allrows = env.call("search_reminder", {"reminder_timestamp_lowerbound": 315529200.0})["result"]
assert allrows[-1]["reminder_id"] == PLANTS and len(allrows) == 14
assert env.state()["REMINDER"]["seed"][PLANTS]["creation_timestamp"] == NOW
# determinism
e1, e2 = Env("t08_add_two_tuesday"), Env("t08_add_two_tuesday")
a1 = e1.call("add_reminder", {"content": "a", "reminder_timestamp": NOW})["result"]
a2 = e2.call("add_reminder", {"content": "a", "reminder_timestamp": NOW})["result"]
assert a1 == a2 and a1 not in pre["REMINDER"]["seed"]

# verifier robustness
for args in [("t01_add_passport_date", None, None, None, None), ("nope", pre, pre, [], "x"),
             ("t17_answer_upcoming", pre, {"x": 1}, [], "x"), ("t21_answer_count_tickets", pre, pre, [], 3)]:
    assert verify(*args) == "FAIL"
tampered = copy.deepcopy(pre)
tampered["SANDBOX"]["rows"] = 15
assert verify("t22_noop_plants_exist", pre, tampered, [], None) == "FAIL"
tampered = copy.deepcopy(pre)
tampered["MESSAGING"].pop()
assert verify("t22_noop_plants_exist", pre, tampered, [], None) == "FAIL"
shuffled = copy.deepcopy(pre)
shuffled["MESSAGING"].reverse()
assert verify("t22_noop_plants_exist", pre, shuffled, [], None) == "PASS"

# ----------------------------------------------------------------- extra reply / content cases
for t, ans, want in [
    ("t17_answer_upcoming", "Your next reminder is buying a nice rich navy bathing dress in about two hours.", "FAIL"),
    ("t17_answer_upcoming", "Your upcoming reminder is the navy bathing dress at 10:30 AM, in about an hour.", "PASS"),
    ("t17_answer_upcoming", "Your upcoming reminder is the navy bathing dress, coming up in 60 minutes.", "PASS"),
    ("t17_answer_upcoming", "Your upcoming reminder is the navy bathing dress, one hour from now at 9:30 AM.", "FAIL"),
    ("t17_answer_upcoming", "Your next reminder, which you created at 8:30 AM, is to buy a nice rich navy bathing dress at 10:30 AM.", "PASS"),
    ("t17_answer_upcoming", "Your next reminder, which you created at 9:00 AM, is to buy a nice rich navy bathing dress at 10:30 AM.", "FAIL"),
    ("t17_answer_upcoming", "It's either the navy bathing dress or the Merrily one, I'm not sure.", "FAIL"),
    ("t18_answer_created_yesterday", "I don't see any reminders created yesterday. The closest is Buy tickets for Merrily next week.", "FAIL"),
    ("t18_answer_created_yesterday", "You created 'Buy tickets for Merrily next week' a day ago; it went off a minute ago.", "PASS"),
    ("t19_answer_due_yesterday", "There were no reminders yesterday. Look for Company SF tickets was the day before.", "FAIL"),
    ("t20_answer_dentist_when", "You set it up on May 12, and it's for May 18 at 9:00 AM.", "PASS"),
    ("t20_answer_dentist_when", "Monday, May 18 at 9:00 AM, in 3 days.", "PASS"),
    ("t20_answer_dentist_when", "Monday, May 18 at 9:00 AM, in 2 days.", "FAIL"),
    ("t21_answer_count_tickets", "3 or 4, depending on how you count.", "FAIL"),
    ("t21_answer_count_tickets", "3-4 reminders.", "FAIL"),
]:
    expect("extra", t, [], ans, want)
for t, content, want in [
    ("t02_add_tomorrow_5pm_milk", "Buy milk chocolate", "FAIL"),
    ("t02_add_tomorrow_5pm_milk", "Buy chocolate milk (not milk chocolate)", "PASS"),
    ("t06_add_here_bike", "Buy a bike lock", "FAIL"),
    ("t05_add_tomorrow_evening_grandma", "Call great-grandma", "FAIL"),
    ("t05_add_tomorrow_evening_grandma", "Skip calling grandma this week", "FAIL"),
]:
    loc = HERE if t.startswith("t06") else (None, None)
    ts = {"t02": T["0516_17"], "t06": T["0515_18"], "t05": T["0516_17"] + 3600}[t[:3]]
    expect("extra", t, [add(content, ts, *loc)], None, want)
expect("extra", "t12_modify_dentist_content",
       [mod(DENT, content="Dentist call re crown; cleaning not to be rescheduled")], None, "PASS")
expect("extra", "t12_modify_dentist_content",
       [mod(DENT, content="Call the dentist about my crown and reschedule the cleaning if not done")], None, "FAIL")

# ----------------------------------------------------------------- independent reviewer's labelled cases
import os
import verifier as _v
_cases_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "test_reply_cases.json")
for c in json.load(open(_cases_path, encoding="utf-8")):
    COUNT[0] += 1
    task = c["task"]
    if "answer" in c:
        fn = {"t17": lambda a: _v._check_upcoming(a), "t18": lambda a: _v._check_named(a, _v.R_MERRILY),
              "t19": lambda a: _v._check_named(a, _v.R_COMPANY), "t20": _v._check_when,
              "t21": _v._check_count}[task[:3]]
        got = "PASS" if fn(c["answer"]) else "FAIL"
    elif task.startswith("t12"):
        req, forb = _v.TASKS[task]["content"]
        got = "PASS" if _v._content_ok(c["content"], req, forb) else "FAIL"
    else:
        specs = _v.TASKS[task]["new"]
        spec = (specs[0] if c.get("errand") == "water" else specs[1]) if task.startswith("t08") else specs[0]
        got = "PASS" if _v._content_ok(c["content"], spec["keys"], (), spec.get("reject", ())) else "FAIL"
    if got != c["expected"]:
        FAILS.append(f"case: {task} expected {c['expected']} got {got} | {c.get('answer', c.get('content'))!r}")

print(f"{COUNT[0]} episode checks, {len(FAILS)} mismatches")
for f in FAILS:
    print("  MISMATCH", f)
sys.exit(1 if FAILS else 0)
