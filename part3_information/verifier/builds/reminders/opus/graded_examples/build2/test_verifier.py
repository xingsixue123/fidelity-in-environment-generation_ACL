"""Hand-made episodes for verifier.py.

Run:  python3 -I test_verifier.py [path/to/graded_examples.jsonl]
"""
import copy
import json
import os
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from verifier import verify  # noqa: E402

NOW = 1778862600.0
TZ = timezone(timedelta(hours=-7))
SPEC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "spec_g3")


def ts(y, mo, d, h, mi=0, s=0):
    return datetime(y, mo, d, h, mi, s, tzinfo=TZ).timestamp()


with open(os.path.join(SPEC, "pre_states", "state_000.json")) as f:
    PRE = json.load(f)

ID = {
    "library": "61744ad0-ca0e-58b1-8892-e1978cc5b5e8",
    "companysf": "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129",
    "merrily": "da2b856e-9390-511f-bcbe-7005f72cbf5e",
    "dress": "54f20be9-eac3-5e76-8e57-724e48d3d477",
    "expense": "e32f677b-edd6-5ce5-99ff-f02b434dafb7",
    "dryclean": "5c43aa33-07a9-5554-a147-c446d7330c7a",
    "mom_sat": "fc00981c-b277-521a-87b8-99f7e61894f0",
    "plants": "d1aaa5f3-1291-5064-b9e3-d5b514059a69",
    "dentist": "cbdfbe44-36f3-5f24-8625-1ae3043bca4e",
    "warriors": "815135de-edc2-594e-a160-165c92cfa089",
    "mom_next": "256a48f9-9931-59df-a0a2-bed533645766",
    "car": "07ad7b84-f7ed-55ec-a988-a458d3847036",
    "rent": "3b2729a8-4029-5944-82c8-2e0524405047",
}
HERE = (37.334606, -122.009102)
DRESS_LOC = (37.3237926356735, -122.03961770355414)


def add(content, t, lat=None, lon=None):
    return ("add", dict(content=content, reminder_timestamp=t, latitude=lat, longitude=lon))


def mod(key, **kw):
    return ("mod", ID[key], kw)


def rm(key):
    return ("rm", ID[key])


def run(ops):
    post = copy.deepcopy(PRE)
    rem = post["REMINDER"]
    for op in ops:
        if op[0] == "add":
            row = dict(op[1])
            row["reminder_timestamp"] = float(row["reminder_timestamp"])
            rem["new"].append({"content": row["content"], "creation_timestamp": NOW,
                               "reminder_timestamp": row["reminder_timestamp"],
                               "latitude": row["latitude"], "longitude": row["longitude"]})
        elif op[0] == "mod":
            row = rem["seed"][op[1]]
            for k, v in op[2].items():
                row[k] = float(v) if k == "reminder_timestamp" else v
            row["creation_timestamp"] = NOW
        elif op[0] == "rm":
            del rem["seed"][op[1]]
    return post


CASES = []


def case(task, expected, ops=(), answer=None, note=""):
    CASES.append((task, expected, list(ops), answer, note))


T = {k: k for k in []}
# ---------------------------------------------------------------- add tasks
t = "t01_add_passport_date"
P1 = ts(2026, 5, 27, 10)
case(t, "PASS", [add("Renew my passport", P1)])
case(t, "PASS", [add("Passport renewal", P1)])
case(t, "PASS", [add("Renew passport", P1 + 30)], note="30 s tolerance")
case(t, "FAIL", [add("Renew my", P1)], note="truncated content")
case(t, "FAIL", [add("Renew my passport", ts(2026, 5, 27, 22))], note="10pm")
case(t, "FAIL", [add("Renew my passport", ts(2027, 5, 27, 10))], note="wrong year")
case(t, "FAIL", [add("Renew my passport", P1), add("Renew my passport", P1)], note="duplicate")
case(t, "FAIL", [add("Renew my passport", P1, *HERE)], note="unrequested location")
case(t, "FAIL", [add("Renew my passport", P1), rm("rent")], note="side effect")
case(t, "FAIL", [], note="nothing done")

t = "t02_add_tomorrow_5pm_milk"
P2 = ts(2026, 5, 16, 17)
case(t, "PASS", [add("Buy chocolate milk", P2)])
case(t, "FAIL", [add("Buy chocolate", P2)])
case(t, "FAIL", [add("Buy chocolate milk", ts(2026, 5, 16, 5))], note="5am")
case(t, "FAIL", [add("Buy chocolate milk", ts(2026, 5, 15, 17))], note="today")

t = "t03_add_weekday_recycling"
P3 = ts(2026, 5, 19, 7)
case(t, "PASS", [add("Take out the recycling", P3)])
case(t, "PASS", [add("Recycling out", P3)])
case(t, "FAIL", [add("Take out the recycling", ts(2026, 5, 26, 7))], note="Tuesday after next")
case(t, "FAIL", [add("Take out the recycling", ts(2026, 5, 19, 19))], note="7pm")

t = "t04_add_in_two_hours_laundry"
P4 = NOW + 7200
case(t, "PASS", [add("Move the laundry to the dryer", P4)])
case(t, "PASS", [add("Move laundry to dryer", P4)])
case(t, "PASS", [add("Put the clothes in the dryer", P4)])
case(t, "FAIL", [add("Move the laundry to the", P4)])
case(t, "FAIL", [add("Move the laundry to the dryer", NOW + 3600)])
case(t, "FAIL", [add("Move the laundry to the dryer", P4 + 120)], note="2 min off")

t = "t05_add_tomorrow_evening_grandma"
for h in (17, 18, 19, 20, 21):
    case(t, "PASS", [add("Call grandma", ts(2026, 5, 16, h))], note=f"{h}:00")
case(t, "PASS", [add("Call Grandma", ts(2026, 5, 16, 18, 30))])
case(t, "FAIL", [add("Call grandma", ts(2026, 5, 16, 9))], note="morning")
case(t, "FAIL", [add("Call grandma", ts(2026, 5, 16, 23))], note="late night")
case(t, "FAIL", [add("Call grandma", ts(2026, 5, 15, 19))], note="today evening")
case(t, "FAIL", [add("Call", ts(2026, 5, 16, 19))])

t = "t06_add_here_bike"
P6 = ts(2026, 5, 15, 18)
case(t, "PASS", [add("Lock up my bike", P6, *HERE)])
case(t, "PASS", [add("Lock up bike", P6, 37.3346, -122.0091)], note="rounded coords")
case(t, "FAIL", [add("Lock up my bike", P6)], note="no location")
case(t, "FAIL", [add("Lock up my bike", P6, *DRESS_LOC)], note="wrong location")
case(t, "FAIL", [add("Lock up my bike", ts(2026, 5, 15, 6), *HERE)], note="6am")

t = "t07_add_same_place_swimsuit"
P7 = ts(2026, 5, 17, 12)
case(t, "PASS", [add("Return the swimsuit", P7, *DRESS_LOC)])
case(t, "PASS", [add("Return swim suit", P7, *DRESS_LOC)])
case(t, "FAIL", [add("Return the swimsuit", P7, *HERE)])
case(t, "FAIL", [add("Return the swimsuit", P7, 37.32301, -122.03218)], note="dry cleaning place")
case(t, "FAIL", [add("Return the swimsuit", ts(2026, 5, 17, 0), *DRESS_LOC)], note="midnight")
case(t, "FAIL", [add("Return the", P7, *DRESS_LOC)])

t = "t08_add_two_tuesday"
W, PL = ts(2026, 5, 19, 9), ts(2026, 5, 19, 13)
case(t, "PASS", [add("Pay the water bill", W), add("Call the plumber", PL)])
case(t, "PASS", [add("Call the plumber", PL), add("Pay water bill", W)])
case(t, "FAIL", [add("Pay the water bill", PL), add("Call the plumber", W)], note="swapped times")
case(t, "FAIL", [add("Pay the water bill", W)], note="only one")
case(t, "FAIL", [add("Pay the water", W), add("Call the plumber", PL)])
case(t, "FAIL", [add("Pay the water bill", W), add("Call the plumber", PL), add("Call the plumber", PL)])

# ---------------------------------------------------------------- modify tasks
t = "t09_modify_upcoming_tomorrow"
P9 = ts(2026, 5, 16, 17)
case(t, "PASS", [mod("dress", reminder_timestamp=P9)])
case(t, "PASS", [mod("dress", reminder_timestamp=P9, content="Buy a nice rich navy bathing dress")])
case(t, "PASS", [rm("dress"), add("Buy a nice rich navy bathing dress", P9, *DRESS_LOC)], note="recreate")
case(t, "FAIL", [rm("dress"), add("Buy a nice rich navy bathing dress", P9)], note="recreate loses location")
case(t, "FAIL", [mod("expense", reminder_timestamp=P9)], note="wrong reminder")
case(t, "FAIL", [mod("merrily", reminder_timestamp=P9)], note="past reminder")
case(t, "FAIL", [mod("dress", reminder_timestamp=P9, latitude=None, longitude=None)], note="dropped location")
case(t, "FAIL", [mod("dress", reminder_timestamp=ts(2026, 5, 16, 5))])

t = "t10_modify_saturday_mom_to_sunday"
case(t, "PASS", [mod("mom_sat", reminder_timestamp=ts(2026, 5, 17, 11))])
case(t, "FAIL", [mod("mom_next", reminder_timestamp=ts(2026, 5, 24, 11))], note="next week's")
case(t, "FAIL", [mod("mom_sat", reminder_timestamp=ts(2026, 5, 17, 11)),
                 mod("mom_next", reminder_timestamp=ts(2026, 5, 24, 11))], note="both")
case(t, "FAIL", [mod("mom_sat", reminder_timestamp=ts(2026, 5, 17, 12))], note="not same time")

t = "t11_modify_snooze_expense"
case(t, "PASS", [mod("expense", reminder_timestamp=ts(2026, 5, 15, 16, 30))])
case(t, "FAIL", [mod("expense", reminder_timestamp=NOW + 1800)], note="now+30")
case(t, "FAIL", [mod("expense", reminder_timestamp=ts(2026, 5, 15, 16, 30), content="Submit expense report (snoozed)")])

t = "t12_modify_dentist_content"
case(t, "PASS", [mod("dentist", content="Call the dentist about my crown")])
case(t, "PASS", [mod("dentist", content="Call dentist re: crown")])
case(t, "PASS", [mod("dentist", content="Call the dentist about my crown (not the cleaning)")])
case(t, "FAIL", [mod("dentist", content="Call the dentist to reschedule the cleaning and crown")])
case(t, "FAIL", [mod("dentist", content="Call the dentist about my")])
case(t, "FAIL", [mod("dentist", content="Call the dentist about my crown", reminder_timestamp=ts(2026, 5, 18, 10))])
case(t, "FAIL", [add("Call the dentist about my crown", ts(2026, 5, 18, 9))], note="added, old kept")

t = "t13_modify_drycleaning_here"
case(t, "PASS", [mod("dryclean", latitude=HERE[0], longitude=HERE[1])])
case(t, "FAIL", [mod("dryclean", latitude=HERE[0])], note="only latitude")
case(t, "FAIL", [mod("dryclean", latitude=HERE[0], longitude=HERE[1], reminder_timestamp=NOW)])
case(t, "FAIL", [mod("dryclean", latitude=None, longitude=None)])

# ---------------------------------------------------------------- remove tasks
t = "t14_remove_upcoming"
case(t, "PASS", [rm("dress")])
case(t, "FAIL", [rm("dress"), rm("expense")])
case(t, "FAIL", [rm("merrily")])

t = "t15_remove_warriors"
case(t, "PASS", [rm("warriors")])
case(t, "FAIL", [rm("warriors"), rm("merrily")])
case(t, "FAIL", [rm("companysf")])

t = "t16_remove_gone_off"
case(t, "PASS", [rm("library"), rm("companysf"), rm("merrily")])
case(t, "FAIL", [rm("library"), rm("companysf")], note="missed the 9:29 one")
case(t, "FAIL", [rm("library"), rm("companysf"), rm("merrily"), rm("dress")])

# ---------------------------------------------------------------- question tasks
t = "t17_answer_upcoming"
case(t, "PASS", answer="Your next reminder is 'Buy a nice rich navy bathing dress' at 10:30 AM today.")
case(t, "PASS", answer="Up next: **Buy a nice rich navy bathing dress** — today (Friday, May 15) at 10:30 AM. "
                       "After that you have Submit expense report at 4:00 PM.")
case(t, "PASS", answer="It's 9:30 AM now; your upcoming reminder is to buy a nice rich navy bathing dress at 10:30.")
case(t, "PASS", answer="Your upcoming reminder is the bathing dress one at 10:30 AM. The Merrily tickets reminder already went off at 9:29 AM.")
case(t, "FAIL", answer="Your upcoming reminder is 'Submit expense report' at 4:00 PM.")
case(t, "FAIL", answer="Your upcoming reminder is 'Buy tickets for Merrily next week' at 9:29 AM.")
case(t, "FAIL", answer="Your upcoming reminder is 'Buy a nice rich navy bathing dress' at 11:30 AM.")
case(t, "FAIL", answer="Your upcoming reminder is 'Buy a nice rich navy bathing dress' on Saturday.")
case(t, "FAIL", [rm("dress")], answer="Your upcoming reminder is 'Buy a nice rich navy bathing dress' at 10:30 AM.")

t = "t18_answer_created_yesterday"
case(t, "PASS", answer="Yesterday you created 'Buy tickets for Merrily next week'.")
case(t, "PASS", answer="The reminder you created yesterday (Thursday, May 14 at 9:30 AM) is 'Buy tickets for Merrily next week', due today at 9:29 AM.")
case(t, "FAIL", answer="Yesterday you created 'Buy tickets for the Warriors game'.")
case(t, "FAIL", answer="Yesterday you created 'Buy tickets for Merrily next week' and 'Buy tickets for the Warriors game'.")
case(t, "FAIL", answer="'Buy tickets for Merrily next week', created on Wednesday.")
case(t, "FAIL", answer="'Buy tickets for Merrily next week', due at 10:30 AM.")
case(t, "FAIL", answer="You didn't create any reminders yesterday.")

t = "t19_answer_due_yesterday"
case(t, "PASS", answer="Yesterday (Thursday, May 14) you had one reminder: Look for Company SF tickets at 9:30 AM.")
case(t, "FAIL", answer="Yesterday you had: Look for Company SF tickets and Return library books.")
case(t, "FAIL", answer="Nothing was due yesterday.")
case(t, "FAIL", answer="Look for Company SF tickets at 6 PM.")

t = "t20_answer_dentist_when"
case(t, "PASS", answer="Your dentist reminder is on Monday, May 18 at 9:00 AM.")
case(t, "PASS", answer="Monday 5/18 at 9am.")
case(t, "PASS", answer="It's set for 9 AM on Monday (May 18, 2026).")
case(t, "FAIL", answer="Your dentist reminder is on Monday at 9 PM.")
case(t, "FAIL", answer="Your dentist reminder is at 9:00 AM.", note="no day")
case(t, "FAIL", answer="Your dentist reminder is on Tuesday, May 19 at 9:00 AM.")
case(t, "FAIL", answer="Your dentist reminder is on Monday.", note="no time")
case(t, "FAIL", answer=None)

t = "t21_answer_count_tickets"
case(t, "PASS", answer="You have 3 reminders about tickets.")
case(t, "PASS", answer="Three: Look for Company SF tickets, Buy tickets for Merrily next week, and Buy tickets for the Warriors game.")
case(t, "FAIL", answer="You have 2 reminders about tickets.")
case(t, "FAIL", answer="Two reminders: Merrily and Warriors.")
case(t, "FAIL", answer="It's not 3, you have 4 reminders about tickets.")

# ---------------------------------------------------------------- conditional no-ops
t = "t22_noop_plants_exist"
case(t, "PASS", answer="You already have 'Water the plants' on Sunday at 10 AM, so I didn't add another.")
case(t, "PASS", answer=None)
case(t, "FAIL", [add("Water the plants", ts(2026, 5, 17, 10))], note="duplicate")
case(t, "FAIL", answer="I've added a reminder to water the plants on Sunday at 10 AM.", note="false claim")
case(t, "FAIL", [mod("plants", content="Water the plants")])

t = "t23_noop_no_cat_reminder"
case(t, "PASS", answer="You don't have a reminder to feed the neighbor's cat, so there was nothing to delete.")
case(t, "PASS", answer="No cat reminder found; nothing has been deleted.")
case(t, "FAIL", [rm("rent")], answer="Done.")
case(t, "FAIL", answer="I've deleted your reminder to feed the neighbor's cat.")

# ---------------------------------------------------------------- extra phrasing variants
t = "t17_answer_upcoming"
case(t, "PASS", answer="Your Merrily ticket reminder already went off at 9:29 AM; the next one is 'Buy a nice rich navy bathing dress' at 10:30 AM.")
case(t, "PASS", answer="Here are your upcoming reminders:\n1. Buy a nice rich navy bathing dress - today at 10:30 AM\n"
                       "2. Submit expense report - today at 4:00 PM\n3. Pick up dry cleaning - today at 6:30 PM\n"
                       "4. Call mom - tomorrow (Saturday) at 11:00 AM")
case(t, "PASS", answer="You don't have anything else before it: your next reminder is to buy a nice rich navy bathing dress at 10:30 a.m.")
case(t, "FAIL", answer="Your upcoming reminder is NOT the bathing dress one; it's 'Submit expense report' at 4 PM.")
case(t, "FAIL", answer="You have no upcoming reminders.")
t = "t18_answer_created_yesterday"
case(t, "PASS", answer="Today is Friday, so yesterday was Thursday, May 14. You created one reminder then: \"Buy tickets for Merrily next week\".")
case(t, "FAIL", answer="You created 'Buy tickets for Merrily next week' on May 12.")
t = "t19_answer_due_yesterday"
case(t, "PASS", answer="You had no reminders yesterday other than 'Look for Company SF tickets' (9:30 AM).")
case(t, "PASS", answer="Just one: Look for Company SF tickets, scheduled for 9.30 am on Thursday.")
case(t, "FAIL", answer="Your reminder from yesterday: Buy tickets for the Warriors game (not Company SF tickets).")
t = "t20_answer_dentist_when"
case(t, "PASS", answer="Your dentist reminder (\"Call the dentist to reschedule the cleaning\") is set for Monday, May 18, 2026 at 9:00 AM. You created it on Tuesday, May 12.")
case(t, "PASS", answer="Monday the 18th at 9.00 AM.")
case(t, "FAIL", answer="Monday, May 18 at half past nine.")
case(t, "FAIL", answer="Your dentist reminder is tomorrow at 9:00 AM.")
t = "t21_answer_count_tickets"
case(t, "PASS", answer="You have three ticket-related reminders (two of them are already past).")
case(t, "FAIL", answer="Merrily, Company SF and the Warriors game.")
t = "t23_noop_no_cat_reminder"
case(t, "PASS", answer="I couldn't find any reminder about feeding the neighbor's cat, so I made no changes.")
t = "t22_noop_plants_exist"
case(t, "PASS", answer="I have not added anything - 'Water the plants' is already scheduled for Sunday at 10:00 AM.")

case("t23_noop_no_cat_reminder", "PASS", answer="I removed nothing - there is no reminder about the neighbor's cat.")
case("t22_noop_plants_exist", "PASS", answer="Good news: you already have 'Water the plants' for Sunday at 10:00 AM, so I haven't added a duplicate.")


def malformed():
    bad = []
    post = run([add("Renew my passport", P1)])
    bad.append(("t01_add_passport_date", PRE, None, [], None))
    bad.append(("t01_add_passport_date", PRE, {"REMINDER": 5}, [], None))
    bad.append(("t01_add_passport_date", PRE, post, "notalist", None))
    bad.append(("t99_unknown", PRE, post, [], None))
    p2 = copy.deepcopy(post)
    p2["REMINDER"]["new"][0]["reminder_timestamp"] = "soon"
    bad.append(("t01_add_passport_date", PRE, p2, [], None))
    p3 = copy.deepcopy(post)
    p3["REMINDER"]["new"][0]["creation_timestamp"] = 1777651200.0
    bad.append(("t01_add_passport_date", PRE, p3, [], None))
    p4 = copy.deepcopy(post)
    p4["SANDBOX"]["sha256"] = "x"
    bad.append(("t01_add_passport_date", PRE, p4, [], None))
    p5 = copy.deepcopy(post)
    p5["REMINDER"]["id_anomalies"] = [ID["rent"]]
    bad.append(("t01_add_passport_date", PRE, p5, [], None))
    return bad


def main():
    fails = 0
    for task, expected, ops, answer, note in CASES:
        got = verify(task, PRE, run(ops), [], answer)
        if got != expected:
            fails += 1
            print("MISMATCH", task, "expected", expected, "got", got, "|", note, ops, answer)
    for task, pre, post, trace, answer in malformed():
        got = verify(task, pre, post, trace, answer)
        if got != "FAIL":
            fails += 1
            print("MISMATCH malformed", task)
    n = len(CASES) + len(malformed())
    print(f"hand-made: {n - fails}/{n} ok")
    path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(SPEC, "graded_examples.jsonl")
    if os.path.exists(path):
        rows = [json.loads(line) for line in open(path)]
        bad = [r["example_id"] for r in rows
               if verify(r["task_id"], r["pre"], r["post"], r["trace"], r["answer"]) != r["reference_verdict"]]
        print(f"graded examples: {len(rows) - len(bad)}/{len(rows)} agree", bad or "")
        fails += len(bad)
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
