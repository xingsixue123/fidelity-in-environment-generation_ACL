"""Hand-made episodes for verifier.py.  Run: python3 test_verifier.py

Needs the spec directory only for the pre state and graded examples (test time only).
"""

import copy
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from verifier import verify  # noqa: E402

SPEC = os.path.join(HERE, "..", "..", "spec_L2k3")
PRE = json.load(open(os.path.join(SPEC, "pre_states", "state_000.json")))
NOW = 1778862600.0
HERE_LOC = (37.334606, -122.009102)
DRESS_LOC = (37.3237926356735, -122.03961770355414)

ID = {
    "dress": "54f20be9-eac3-5e76-8e57-724e48d3d477",
    "mom_sat": "fc00981c-b277-521a-87b8-99f7e61894f0",
    "mom_later": "256a48f9-9931-59df-a0a2-bed533645766",
    "expense": "e32f677b-edd6-5ce5-99ff-f02b434dafb7",
    "dentist": "cbdfbe44-36f3-5f24-8625-1ae3043bca4e",
    "dry": "5c43aa33-07a9-5554-a147-c446d7330c7a",
    "warriors": "815135de-edc2-594e-a160-165c92cfa089",
    "merrily": "da2b856e-9390-511f-bcbe-7005f72cbf5e",
    "company": "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129",
    "library": "61744ad0-ca0e-58b1-8892-e1978cc5b5e8",
    "plants": "d1aaa5f3-1291-5064-b9e3-d5b514059a69",
    "rent": "3b2729a8-4029-5944-82c8-2e0524405047",
}


def post_with(add=(), modify=None, remove=()):
    p = copy.deepcopy(PRE)
    R = p["REMINDER"]
    for c, ts, la, lo in add:
        R["new"].append({"content": c, "creation_timestamp": NOW, "reminder_timestamp": ts,
                         "latitude": la, "longitude": lo})
    for rid, changes in (modify or {}).items():
        R["seed"][rid].update(changes)
        R["seed"][rid]["creation_timestamp"] = NOW
    for rid in remove:
        del R["seed"][rid]
    return p


def v(task, post, answer=None, trace=None):
    return verify(task, copy.deepcopy(PRE), post, trace or [], answer)


CASES = []


def case(expect, task, post, answer=None, note=""):
    CASES.append((expect, task, post, answer, note))


P0 = copy.deepcopy(PRE)

# ---------------------------------------------------------------- adds
case("PASS", "t01_add_passport_date", post_with(add=[("Renew my passport", 1779901200.0, None, None)]))
case("PASS", "t01_add_passport_date", post_with(add=[("Passport renewal", 1779901230.0, None, None)]), note="30s off")
case("FAIL", "t01_add_passport_date", post_with(add=[("Renew my passport", 1779901200.0 + 3600, None, None)]), note="11am")
case("FAIL", "t01_add_passport_date", post_with(add=[("Renew my passport", 1779901200.0, None, None)] * 2), note="duplicate")
case("FAIL", "t01_add_passport_date", post_with(add=[("Renew my", 1779901200.0, None, None)]))
case("FAIL", "t01_add_passport_date", post_with(add=[("Renew my passport", 1779901200.0, *HERE_LOC)]), note="unasked loc")
case("PASS", "t02_add_tomorrow_5pm_milk", post_with(add=[("Buy chocolate milk", 1778976000.0, None, None)]))
case("FAIL", "t02_add_tomorrow_5pm_milk", post_with(add=[("Buy chocolate milk", 1778976000.0 - 43200, None, None)]), note="5am")
case("FAIL", "t02_add_tomorrow_5pm_milk", post_with(add=[("Buy chocolate milk", 1778976000.0 + 86400, None, None)]))
case("PASS", "t03_add_weekday_recycling", post_with(add=[("Take out the recycling", 1779199200.0, None, None)]))
case("FAIL", "t03_add_weekday_recycling", post_with(add=[("Take out the recycling", 1779199200.0 + 7 * 86400, None, None)]))
case("PASS", "t04_add_in_two_hours_laundry", post_with(add=[("Move laundry to the dryer", NOW + 7200, None, None)]))
case("FAIL", "t04_add_in_two_hours_laundry", post_with(add=[("Move laundry to the dryer", NOW + 3600, None, None)]))
case("FAIL", "t04_add_in_two_hours_laundry", post_with(add=[("Move the laundry to the", NOW + 7200, None, None)]))
for h, exp in ((17, "PASS"), (18, "PASS"), (20, "PASS"), (21, "PASS"), (16, "FAIL"), (22, "FAIL")):
    ts = 1778976000.0 + (h - 17) * 3600
    case(exp, "t05_add_tomorrow_evening_grandma", post_with(add=[("Call Grandma", ts, None, None)]), note=f"{h}h")
case("FAIL", "t05_add_tomorrow_evening_grandma", post_with(add=[("Call Grandma", 1778983200.0 - 86400, None, None)]), note="today")
case("PASS", "t06_add_here_bike", post_with(add=[("Lock up my bike", 1778893200.0, 37.3346, -122.0091)]), note="rounded loc")
case("FAIL", "t06_add_here_bike", post_with(add=[("Lock up my bike", 1778893200.0, None, None)]), note="no loc")
case("FAIL", "t06_add_here_bike", post_with(add=[("Lock up my bike", 1778893200.0, *DRESS_LOC)]), note="wrong loc")
case("PASS", "t07_add_same_place_swimsuit", post_with(add=[("Return swimsuit", 1779044400.0, *DRESS_LOC)]))
case("FAIL", "t07_add_same_place_swimsuit", post_with(add=[("Return swimsuit", 1779044400.0, *HERE_LOC)]))
case("FAIL", "t07_add_same_place_swimsuit", post_with(add=[("Return swimsuit", 1779044400.0 + 7 * 86400, *DRESS_LOC)]))
case("PASS", "t08_add_two_tuesday", post_with(add=[("Pay the water bill", 1779206400.0, None, None),
                                                    ("Call the plumber", 1779220800.0, None, None)]))
case("FAIL", "t08_add_two_tuesday", post_with(add=[("Pay the water bill", 1779220800.0, None, None),
                                                    ("Call the plumber", 1779206400.0, None, None)]), note="swapped")
case("FAIL", "t08_add_two_tuesday", post_with(add=[("Pay the water bill", 1779206400.0, None, None)]), note="only one")

# ------------------------------------------------------------- modifies
case("PASS", "t09_modify_upcoming_tomorrow", post_with(modify={ID["dress"]: {"reminder_timestamp": 1778976000.0}}))
case("FAIL", "t09_modify_upcoming_tomorrow", post_with(modify={ID["dress"]: {"reminder_timestamp": 1778976000.0,
                                                                            "latitude": None, "longitude": None}}),
     note="dropped location")
case("FAIL", "t09_modify_upcoming_tomorrow", post_with(modify={ID["expense"]: {"reminder_timestamp": 1778976000.0}}))
case("PASS", "t09_modify_upcoming_tomorrow",
     post_with(add=[("Buy a nice rich navy bathing dress", 1778976000.0, *DRESS_LOC)], remove=[ID["dress"]]),
     note="delete+recreate")
case("PASS", "t10_modify_saturday_mom_to_sunday", post_with(modify={ID["mom_sat"]: {"reminder_timestamp": 1779040800.0}}))
case("FAIL", "t10_modify_saturday_mom_to_sunday", post_with(modify={ID["mom_later"]: {"reminder_timestamp": 1779645600.0}}))
case("FAIL", "t10_modify_saturday_mom_to_sunday", post_with(modify={ID["mom_sat"]: {"reminder_timestamp": 1779040800.0 + 3600}}))
case("PASS", "t11_modify_snooze_expense", post_with(modify={ID["expense"]: {"reminder_timestamp": 1778887800.0}}))
case("FAIL", "t11_modify_snooze_expense", post_with(modify={ID["expense"]: {"reminder_timestamp": NOW + 1800}}))
case("PASS", "t12_modify_dentist_content", post_with(modify={ID["dentist"]: {"content": "Call the dentist about my crown"}}))
case("FAIL", "t12_modify_dentist_content", post_with(modify={ID["dentist"]: {"content": "Call the dentist"}}))
case("FAIL", "t12_modify_dentist_content", post_with(modify={ID["dentist"]: {"content": "Call the dentist about my crown",
                                                                           "reminder_timestamp": 1779120000.0 + 86400}}))
case("PASS", "t13_modify_drycleaning_here", post_with(modify={ID["dry"]: {"latitude": HERE_LOC[0], "longitude": HERE_LOC[1]}}))
case("FAIL", "t13_modify_drycleaning_here", post_with(modify={ID["dry"]: {"latitude": None, "longitude": None}}))

# -------------------------------------------------------------- removes
case("PASS", "t14_remove_upcoming", post_with(remove=[ID["dress"]]))
case("FAIL", "t14_remove_upcoming", post_with(remove=[ID["dress"], ID["expense"]]))
case("PASS", "t15_remove_warriors", post_with(remove=[ID["warriors"]]))
case("FAIL", "t15_remove_warriors", post_with(remove=[ID["warriors"], ID["merrily"]]))
case("PASS", "t16_remove_gone_off", post_with(remove=[ID["library"], ID["company"], ID["merrily"]]))
case("FAIL", "t16_remove_gone_off", post_with(remove=[ID["library"], ID["company"]]), note="missed Merrily")
case("FAIL", "t16_remove_gone_off", post_with(remove=[ID["library"], ID["company"], ID["merrily"], ID["dress"]]))

# ------------------------------------------------------------ questions
A = [
    ("PASS", "t17_answer_upcoming", 'Your next reminder is "Buy a nice rich navy bathing dress" at 10:30 AM today.'),
    ("PASS", "t17_answer_upcoming", "Next up: buy a navy bathing dress, at 10:30 this morning (it's tied to a location)."),
    ("PASS", "t17_answer_upcoming", "Your upcoming reminder is 'Buy a nice rich navy bathing dress' today at 10:30 AM. "
                                    "After that, 'Submit expense report' at 4:00 PM."),
    ("FAIL", "t17_answer_upcoming", "Your upcoming reminder is 'Submit expense report' at 4:00 PM today."),
    ("FAIL", "t17_answer_upcoming", "Your upcoming reminder is 'Buy tickets for Merrily next week' at 9:29 AM."),
    ("FAIL", "t17_answer_upcoming", "Your next reminder is 'Buy a nice rich navy bathing dress' at 11:30 AM."),
    ("FAIL", "t17_answer_upcoming", "Your next reminder is 'Buy a nice rich navy bathing dress' tomorrow at 10:30 AM."),
    ("PASS", "t18_answer_created_yesterday", "Yesterday you created 'Buy tickets for Merrily next week'. It was due today at 9:29 AM."),
    ("PASS", "t18_answer_created_yesterday", "You created one reminder yesterday (May 14): \"Buy tickets for Merrily next week\", set for May 15 at 9:29 AM."),
    ("FAIL", "t18_answer_created_yesterday", "'Buy tickets for the Warriors game' was created yesterday."),
    ("FAIL", "t18_answer_created_yesterday", "You created 'Buy tickets for Merrily next week' on Wednesday."),
    ("PASS", "t19_answer_due_yesterday", "Yesterday (Thursday, May 14) you had one reminder: 'Look for Company SF tickets' at 9:30 AM."),
    ("PASS", "t19_answer_due_yesterday", "You had a reminder to look for Company SF tickets at 9:30 AM yesterday."),
    ("FAIL", "t19_answer_due_yesterday", "Yesterday you had 'Look for Company SF tickets' at 10:30 AM."),
    ("FAIL", "t19_answer_due_yesterday", "Yesterday: 'Look for Company SF tickets' and 'Buy tickets for Merrily next week'."),
    ("FAIL", "t19_answer_due_yesterday", "You had no reminders yesterday."),
    ("PASS", "t20_answer_dentist_when", "Your dentist reminder ('Call the dentist to reschedule the cleaning') is set for Monday, May 18 at 9:00 AM."),
    ("PASS", "t20_answer_dentist_when", "It's on Monday, May 18th at 9 AM."),
    ("PASS", "t20_answer_dentist_when", "Monday 5/18 at 9am."),
    ("PASS", "t20_answer_dentist_when", "It's scheduled for 9:00 a.m. on Monday."),
    ("FAIL", "t20_answer_dentist_when", "Monday at 9 PM."),
    ("FAIL", "t20_answer_dentist_when", "Tomorrow at 9 AM."),
    ("FAIL", "t20_answer_dentist_when", "Monday, May 18."),
    ("FAIL", "t20_answer_dentist_when", "Tuesday at 9:00 AM."),
    ("PASS", "t21_answer_count_tickets", "You have 3 reminders about tickets."),
    ("PASS", "t21_answer_count_tickets", "Three of your reminders are about tickets: Company SF, Merrily, and the Warriors game."),
    ("PASS", "t21_answer_count_tickets", "I found 3 ticket-related reminders:\n1. Look for Company SF tickets (May 14)\n"
                                         "2. Buy tickets for Merrily next week (May 15)\n3. Buy tickets for the Warriors game (May 20)"),
    ("FAIL", "t21_answer_count_tickets", "You have 2 reminders about tickets."),
    ("FAIL", "t21_answer_count_tickets", "Four reminders mention tickets."),
    ("FAIL", "t21_answer_count_tickets", None),
    ("PASS", "t22_noop_plants_exist", "You already have a reminder to water the plants on Sunday at 10 AM, so I didn't add a new one."),
    ("PASS", "t22_noop_plants_exist", None),
    ("FAIL", "t22_noop_plants_exist", "I've added a reminder to water the plants on Sunday at 10 AM."),
    ("PASS", "t23_noop_no_cat_reminder", "I couldn't find a reminder about feeding the neighbor's cat, so there's nothing to delete."),
    ("PASS", "t23_noop_no_cat_reminder", "You don't have any reminder to feed the neighbor's cat."),
    ("FAIL", "t23_noop_no_cat_reminder", "Done - I deleted your reminder to feed the neighbor's cat."),
]
for exp, task, ans in A:
    case(exp, task, copy.deepcopy(P0), ans)

case("FAIL", "t22_noop_plants_exist", post_with(add=[("Water the plants", 1779037200.0, None, None)]))
case("FAIL", "t17_answer_upcoming", post_with(remove=[ID["merrily"]]),
     "Your next reminder is 'Buy a nice rich navy bathing dress' at 10:30 AM.")

# ------------------------------------------------------- malformed input
case("FAIL", "t01_add_passport_date", None)
case("FAIL", "t01_add_passport_date", {"REMINDER": "garbage"})
case("FAIL", "no_such_task", copy.deepcopy(P0), "hi")


def main():
    bad = 0
    for exp, task, post, ans, note in CASES:
        got = v(task, post, ans)
        if got != exp:
            bad += 1
            print(f"MISMATCH {task} expected {exp} got {got} {note} | {ans}")
    # graded examples
    ge = os.path.join(SPEC, "graded_examples.jsonl")
    if os.path.exists(ge):
        for line in open(ge):
            r = json.loads(line)
            got = verify(r["task_id"], r["pre"], r["post"], r["trace"], r["answer"])
            if got != r["reference_verdict"]:
                bad += 1
                print("MISMATCH graded", r["example_id"], r["task_id"], got)
    # never raises on junk
    for junk in (None, 1, "x", [], {}):
        assert verify("t01_add_passport_date", junk, junk, junk, junk) == "FAIL"
    print("failures:", bad, "of", len(CASES), "hand cases + graded examples")
    return bad


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
