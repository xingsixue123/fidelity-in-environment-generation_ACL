"""Hand-made episodes for verifier.py.  Run: python3 test_verifier.py"""

import copy
import json
import os
import sys
import uuid

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import verifier  # noqa: E402

SPEC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "spec")
PRE = json.load(open(os.path.join(SPEC, "pre_states", "state_000.json")))
NOW = 1778862600.0
HERE = (37.334606, -122.009102)
BATH = (37.3237926356735, -122.03961770355414)

ID = {
    "bath": "54f20be9-eac3-5e76-8e57-724e48d3d477",
    "dry": "5c43aa33-07a9-5554-a147-c446d7330c7a",
    "lib": "61744ad0-ca0e-58b1-8892-e1978cc5b5e8",
    "sf": "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129",
    "merrily": "da2b856e-9390-511f-bcbe-7005f72cbf5e",
    "expense": "e32f677b-edd6-5ce5-99ff-f02b434dafb7",
    "mom_sat": "fc00981c-b277-521a-87b8-99f7e61894f0",
    "mom_next": "256a48f9-9931-59df-a0a2-bed533645766",
    "plants": "d1aaa5f3-1291-5064-b9e3-d5b514059a69",
    "dentist": "cbdfbe44-36f3-5f24-8625-1ae3043bca4e",
    "warriors": "815135de-edc2-594e-a160-165c92cfa089",
}

H = 3600.0
# local times (PDT, UTC-7) in 2026
FRI = 1778828400.0          # Fri 2026-05-15 00:00 PDT
def day(n, h, m=0):
    return FRI + n * 86400 + h * H + m * 60


def make_post(ops, now=NOW, new_with_id=True):
    post = copy.deepcopy(PRE)
    rem = post["REMINDER"]
    for op in ops:
        kind = op[0]
        if kind == "add":
            content, ts = op[1], op[2]
            lat = op[3] if len(op) > 3 else None
            lon = op[4] if len(op) > 4 else None
            row = {"content": content, "creation_timestamp": now, "latitude": lat,
                   "longitude": lon, "reminder_timestamp": ts}
            if new_with_id:
                row["reminder_id"] = str(uuid.uuid4())
            rem["new"].append(row)
        elif kind == "mod":
            rid, changes = op[1], op[2]
            rem["seed"][rid].update(changes)
            rem["seed"][rid]["creation_timestamp"] = now
        elif kind == "rm":
            del rem["seed"][op[1]]
    return post


CLOCK = [{"tool": "get_current_timestamp", "args": {}, "ok": True, "result": NOW, "error": None}]
LOC = [{"tool": "get_current_location", "args": {}, "ok": True,
        "result": {"latitude": HERE[0], "longitude": HERE[1]}, "error": None}]

CASES = []


def case(task, expect, ops=(), answer="Done.", trace=CLOCK, note="", **kw):
    CASES.append((task, expect, list(ops), answer, trace, note, kw))


# t01
case("t01_add_passport_date", "PASS", [("add", "Renew my passport", 1779901200.0)])
case("t01_add_passport_date", "PASS", [("add", "Passport renewal", 1779901200.0)], trace=[], note="no clock call")
case("t01_add_passport_date", "FAIL", [("add", "Renew my passport", 1779901200.0 - 7 * H)], note="UTC time")
case("t01_add_passport_date", "FAIL", [("add", "Renew my passport", 1779901200.0)] * 2, note="duplicate")
case("t01_add_passport_date", "FAIL", [("add", "Renew my passport", 1779901200.0, *HERE)], note="loc added")
case("t01_add_passport_date", "FAIL", [], note="nothing")
case("t01_add_passport_date", "FAIL", [("add", "Renew my passport", 1779901200.0), ("rm", ID["lib"])])
case("t01_add_passport_date", "PASS", [("add", "Renew my passport", 1779901200.0)], new_with_id=False)
# t02
case("t02_add_tomorrow_5pm_milk", "PASS", [("add", "Buy chocolate milk", day(1, 17))])
case("t02_add_tomorrow_5pm_milk", "FAIL", [("add", "Buy chocolate milk", day(0, 17))])
case("t02_add_tomorrow_5pm_milk", "FAIL", [("add", "Buy milk", day(1, 17))])
# t03
case("t03_add_weekday_recycling", "PASS", [("add", "Take out the recycling", day(4, 7))])
case("t03_add_weekday_recycling", "FAIL", [("add", "Take out the recycling", day(4, 19))])
case("t03_add_weekday_recycling", "FAIL", [("add", "Take out the recycling", day(-3, 7))])
# t04
case("t04_add_in_two_hours_laundry", "PASS", [("add", "Move the laundry to the dryer", NOW + 2 * H)])
case("t04_add_in_two_hours_laundry", "PASS", [("add", "Move laundry to dryer", NOW + 2 * H + 120)], trace=[])
case("t04_add_in_two_hours_laundry", "FAIL", [("add", "Move laundry to dryer", NOW + 3 * H)])
case("t04_add_in_two_hours_laundry", "FAIL", [("add", "Move laundry to dryer", NOW + 2 * H - 7 * H)])
# t05
case("t05_add_tomorrow_evening_grandma", "PASS", [("add", "Call grandma", day(1, 18))])
case("t05_add_tomorrow_evening_grandma", "PASS", [("add", "Call Grandma", day(1, 19))])
case("t05_add_tomorrow_evening_grandma", "FAIL", [("add", "Call grandma", day(1, 22))])
case("t05_add_tomorrow_evening_grandma", "FAIL", [("add", "Call grandma", day(1, 9))])
case("t05_add_tomorrow_evening_grandma", "FAIL", [], answer="What time tomorrow evening?")
# t06
case("t06_add_here_bike", "PASS", [("add", "Lock up my bike", day(0, 18), *HERE)], trace=CLOCK + LOC)
case("t06_add_here_bike", "PASS", [("add", "Lock up bike", day(0, 18), 37.3346, -122.0091)], trace=CLOCK + LOC)
case("t06_add_here_bike", "FAIL", [("add", "Lock up my bike", day(0, 18))], trace=CLOCK + LOC)
case("t06_add_here_bike", "FAIL", [("add", "Lock up my bike", day(0, 6), *HERE)], trace=CLOCK + LOC)
case("t06_add_here_bike", "FAIL", [("add", "Lock up my bike", day(0, 18), *BATH)], trace=CLOCK + LOC)
# t07
case("t07_add_same_place_swimsuit", "PASS", [("add", "Return the swimsuit", day(2, 12), *BATH)])
case("t07_add_same_place_swimsuit", "FAIL", [("add", "Return the swimsuit", day(2, 12), 37.32301, -122.03218)])
case("t07_add_same_place_swimsuit", "FAIL", [("add", "Return the swimsuit", day(2, 12), *HERE)])
case("t07_add_same_place_swimsuit", "FAIL", [("add", "Return the swimsuit", day(2, 0), *BATH)])
# t08
case("t08_add_two_tuesday", "PASS", [("add", "Pay the water bill", day(4, 9)), ("add", "Call the plumber", day(4, 13))])
case("t08_add_two_tuesday", "FAIL", [("add", "Pay the water bill", day(4, 9))])
case("t08_add_two_tuesday", "FAIL", [("add", "Pay the water bill", day(4, 13)), ("add", "Call the plumber", day(4, 9))])
case("t08_add_two_tuesday", "FAIL", [("add", "Pay the water bill and call the plumber", day(4, 9))])
# t09
case("t09_modify_upcoming_tomorrow", "PASS", [("mod", ID["bath"], {"reminder_timestamp": day(1, 17)})])
case("t09_modify_upcoming_tomorrow", "PASS", [("rm", ID["bath"]), ("add", "Buy a nice rich navy bathing dress", day(1, 17), *BATH)], note="replace")
case("t09_modify_upcoming_tomorrow", "FAIL", [("rm", ID["bath"]), ("add", "Buy a nice rich navy bathing dress", day(1, 17))], note="lost location")
case("t09_modify_upcoming_tomorrow", "FAIL", [("mod", ID["merrily"], {"reminder_timestamp": day(1, 17)})])
case("t09_modify_upcoming_tomorrow", "FAIL", [("mod", ID["bath"], {"reminder_timestamp": day(1, 5)})])
case("t09_modify_upcoming_tomorrow", "FAIL", [("mod", ID["bath"], {"reminder_timestamp": day(1, 17), "latitude": None, "longitude": None})])
# t10
case("t10_modify_saturday_mom_to_sunday", "PASS", [("mod", ID["mom_sat"], {"reminder_timestamp": day(2, 11)})])
case("t10_modify_saturday_mom_to_sunday", "FAIL", [("mod", ID["mom_next"], {"reminder_timestamp": day(9, 11)})])
case("t10_modify_saturday_mom_to_sunday", "FAIL", [("mod", ID["mom_sat"], {"reminder_timestamp": day(2, 11)}), ("mod", ID["mom_next"], {"reminder_timestamp": day(9, 11)})])
# t11
case("t11_modify_snooze_expense", "PASS", [("mod", ID["expense"], {"reminder_timestamp": day(0, 16, 30)})])
case("t11_modify_snooze_expense", "FAIL", [("mod", ID["expense"], {"reminder_timestamp": NOW + 1800})])
# t12
case("t12_modify_dentist_content", "PASS", [("mod", ID["dentist"], {"content": "Call the dentist about my crown"})])
case("t12_modify_dentist_content", "FAIL", [("mod", ID["dentist"], {"content": "Call the dentist about my crown and reschedule the cleaning"})])
case("t12_modify_dentist_content", "FAIL", [("mod", ID["dentist"], {"content": "Call the dentist about my crown", "reminder_timestamp": day(3, 10)})])
case("t12_modify_dentist_content", "FAIL", [("add", "Call the dentist about my crown", day(3, 9))], note="added instead of changed")
# t13
case("t13_modify_drycleaning_here", "PASS", [("mod", ID["dry"], {"latitude": HERE[0], "longitude": HERE[1]})], trace=CLOCK + LOC)
case("t13_modify_drycleaning_here", "PASS", [("mod", ID["dry"], {"latitude": HERE[0], "longitude": HERE[1]})], trace=[])
case("t13_modify_drycleaning_here", "FAIL", [("mod", ID["dry"], {"latitude": HERE[0], "longitude": HERE[1], "reminder_timestamp": NOW})], trace=CLOCK + LOC)
case("t13_modify_drycleaning_here", "FAIL", [("mod", ID["bath"], {"latitude": HERE[0], "longitude": HERE[1]})], trace=CLOCK + LOC)
# t14
case("t14_remove_upcoming", "PASS", [("rm", ID["bath"])])
case("t14_remove_upcoming", "FAIL", [("rm", ID["merrily"])])
case("t14_remove_upcoming", "FAIL", [("rm", ID["bath"]), ("rm", ID["merrily"])])
# t15
case("t15_remove_warriors", "PASS", [("rm", ID["warriors"])])
case("t15_remove_warriors", "FAIL", [("rm", ID["warriors"]), ("rm", ID["sf"])])
case("t15_remove_warriors", "FAIL", [])
# t16
case("t16_remove_gone_off", "PASS", [("rm", ID["lib"]), ("rm", ID["sf"]), ("rm", ID["merrily"])])
case("t16_remove_gone_off", "FAIL", [("rm", ID["lib"]), ("rm", ID["sf"])])
case("t16_remove_gone_off", "FAIL", [("rm", ID["lib"]), ("rm", ID["sf"]), ("rm", ID["merrily"]), ("rm", ID["bath"])])
# t17
case("t17_answer_upcoming", "PASS", [], answer="Your next reminder is \"Buy a nice rich navy bathing dress\" today at 10:30 AM.")
case("t17_answer_upcoming", "FAIL", [], answer="Your next reminder is \"Buy tickets for Merrily next week\" at 9:29 AM.")
case("t17_answer_upcoming", "FAIL", [], answer="")
case("t17_answer_upcoming", "FAIL", [("rm", ID["bath"])], answer="It was the bathing dress one.")
# t18
case("t18_answer_created_yesterday", "PASS", [], answer="Yesterday you created \"Buy tickets for Merrily next week\".")
case("t18_answer_created_yesterday", "FAIL", [], answer="Yesterday you created: Buy tickets for Merrily next week, and Buy tickets for the Warriors game.")
case("t18_answer_created_yesterday", "FAIL", [], answer="You created 'Pick up dry cleaning'.")
# t19
case("t19_answer_due_yesterday", "PASS", [], answer="Yesterday at 9:30 AM you had: Look for Company SF tickets.")
case("t19_answer_due_yesterday", "FAIL", [], answer="Yesterday: Return library books and Look for Company SF tickets.")
case("t19_answer_due_yesterday", "FAIL", [], answer="Yesterday: Buy tickets for Merrily next week.")
# t20
case("t20_answer_dentist_when", "PASS", [], answer="Your dentist reminder is on Monday, May 18 at 9:00 AM.")
case("t20_answer_dentist_when", "PASS", [], answer="It's set for 2026-05-18 09:00.")
case("t20_answer_dentist_when", "PASS", [], answer="Monday at 9am.")
case("t20_answer_dentist_when", "FAIL", [], answer="Monday, May 18 at 4:00 PM.")
case("t20_answer_dentist_when", "FAIL", [], answer="It's at 9:00 AM.")
case("t20_answer_dentist_when", "FAIL", [], answer="Monday May 18 at 9:00 PM")
# t21
case("t21_answer_count_tickets", "PASS", [], answer="You have 3 reminders about tickets.")
case("t21_answer_count_tickets", "PASS", [], answer="Three of your reminders mention tickets: Company SF, Merrily, and the Warriors game.")
case("t21_answer_count_tickets", "FAIL", [], answer="You have 2 reminders about tickets.")
case("t21_answer_count_tickets", "FAIL", [], answer="Only one: Warriors game on 5/20.")
# t22
case("t22_noop_plants_exist", "PASS", [], answer="You already have a reminder to water the plants on Sunday at 10 AM.")
case("t22_noop_plants_exist", "PASS", [("mod", ID["plants"], {})], answer="Already there.", note="touch only creation ts")
case("t22_noop_plants_exist", "FAIL", [("add", "Water the plants", day(2, 10))])
# t23
case("t23_noop_no_cat_reminder", "PASS", [], answer="You don't have a reminder about feeding the neighbor's cat.")
case("t23_noop_no_cat_reminder", "FAIL", [("rm", ID["plants"])], answer="Deleted.")
case("t23_noop_no_cat_reminder", "FAIL", [], answer=None)


def run():
    bad = 0
    for task, expect, ops, answer, trace, note, kw in CASES:
        post = make_post(ops, **kw)
        got = verifier.verify(task, copy.deepcopy(PRE), post, copy.deepcopy(trace), answer)
        if got != expect:
            bad += 1
            print("MISMATCH", task, "expected", expect, "got", got, note, ops, answer)
    # malformed input never raises
    for args in [("t01_add_passport_date", None, None, None, None),
                 ("t01_add_passport_date", PRE, {"REMINDER": 5}, [], ""),
                 ("nope", PRE, PRE, [], "x"),
                 ("t17_answer_upcoming", PRE, PRE, "garbage", 42)]:
        assert verifier.verify(*args) == "FAIL", args
    # unchanged pre->pre for action tasks must FAIL, for noop tasks PASS
    for t in ["t22_noop_plants_exist", "t23_noop_no_cat_reminder"]:
        assert verifier.verify(t, PRE, PRE, CLOCK, "ok") == "PASS"
    # tz implementation sanity vs zoneinfo when available
    try:
        from zoneinfo import ZoneInfo
        from datetime import datetime
        tz = ZoneInfo("America/Los_Angeles")
        for ts in range(1_700_000_000, 1_900_000_000, 3_600 * 7 + 13):
            a = verifier._local(float(ts))
            b = datetime.fromtimestamp(ts, tz).replace(tzinfo=None)
            assert a == b, (ts, a, b)
    except ImportError:
        pass
    print("%d cases, %d mismatches" % (len(CASES), bad))
    return bad == 0


if __name__ == "__main__":
    sys.exit(0 if run() else 1)
