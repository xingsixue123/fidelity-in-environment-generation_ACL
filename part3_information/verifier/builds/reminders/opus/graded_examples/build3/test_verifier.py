"""Hand-made episodes for verifier.py.  Run:  python3 test_verifier.py

Episodes are produced by a tiny simulator of the reminder tools applied to the real
pre-state, so post states look exactly like the ones the environment produces.
Also replays graded_examples.jsonl if the spec directory is present.
"""
import copy
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from verifier import verify, _to_ts  # noqa: E402

SPEC = os.path.join(HERE, "..", "spec_g3")
PRE = json.load(open(os.path.join(SPEC, "pre_states", "state_000.json")))
NOW = 1778862600.0
HERE_LAT, HERE_LON = 37.334606, -122.009102

ID = {
    "library": "61744ad0-ca0e-58b1-8892-e1978cc5b5e8",
    "companysf": "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129",
    "merrily": "da2b856e-9390-511f-bcbe-7005f72cbf5e",
    "dress": "54f20be9-eac3-5e76-8e57-724e48d3d477",
    "expense": "e32f677b-edd6-5ce5-99ff-f02b434dafb7",
    "dry": "5c43aa33-07a9-5554-a147-c446d7330c7a",
    "mom_sat": "fc00981c-b277-521a-87b8-99f7e61894f0",
    "plants": "d1aaa5f3-1291-5064-b9e3-d5b514059a69",
    "dentist": "cbdfbe44-36f3-5f24-8625-1ae3043bca4e",
    "warriors": "815135de-edc2-594e-a160-165c92cfa089",
    "mom_next": "256a48f9-9931-59df-a0a2-bed533645766",
    "car": "07ad7b84-f7ed-55ec-a988-a458d3847036",
    "rent": "3b2729a8-4029-5944-82c8-2e0524405047",
}


def T(y, mo, d, h, mi=0):
    return _to_ts(y, mo, d, h, mi, 0)


def sim(calls, pre=PRE, now=NOW):
    """calls: list of (tool, args). Returns (post, trace)."""
    post = copy.deepcopy(pre)
    R = post["REMINDER"]
    seed, new = R["seed"], R["new"]
    new_ids = {}
    trace = []
    n = 0
    for tool, args in calls:
        res, ok, err = None, True, None
        if tool == "add_reminder":
            n += 1
            rid = "new-%d" % n
            rec = {"content": args["content"], "creation_timestamp": now,
                   "reminder_timestamp": float(args["reminder_timestamp"]),
                   "latitude": args.get("latitude"), "longitude": args.get("longitude")}
            new.append(rec)
            new_ids[rid] = rec
            res = rid
        elif tool == "modify_reminder":
            rid = args["reminder_id"]
            rec = seed.get(rid) or new_ids.get(rid)
            for k in ("content", "reminder_timestamp", "latitude", "longitude"):
                if k in args:
                    rec[k] = args[k]
            rec["creation_timestamp"] = now
        elif tool == "remove_reminder":
            rid = args["reminder_id"]
            if rid in seed:
                del seed[rid]
            else:
                new.remove(new_ids.pop(rid))
            res = rid
        elif tool == "get_current_timestamp":
            res = now
        trace.append({"tool": tool, "args": args, "ok": ok, "result": res, "error": err})
    return post, trace


def run(task, calls=(), answer=None, pre=PRE, now=NOW):
    post, trace = sim(list(calls), pre=pre, now=now)
    return verify(task, pre, post, trace, answer)


GTS = ("get_current_timestamp", {})


def add(content, ts, lat=None, lon=None):
    a = {"content": content, "reminder_timestamp": ts}
    if lat is not None:
        a["latitude"], a["longitude"] = lat, lon
    return ("add_reminder", a)


def mod(rid, **kw):
    a = {"reminder_id": ID.get(rid, rid)}
    a.update(kw)
    return ("modify_reminder", a)


def rm(rid):
    return ("remove_reminder", {"reminder_id": ID.get(rid, rid)})


DRESS_LAT = PRE["REMINDER"]["seed"][ID["dress"]]["latitude"]
DRESS_LON = PRE["REMINDER"]["seed"][ID["dress"]]["longitude"]

CASES = [
    # t01 -------------------------------------------------------------------------
    ("t01_add_passport_date", [add("Renew my passport", T(2026, 5, 27, 10))], None, "PASS"),
    ("t01_add_passport_date", [add("Passport renewal", T(2026, 5, 27, 10))], "Done!", "PASS"),
    ("t01_add_passport_date", [add("Renew my passport", T(2027, 5, 27, 10))], None, "FAIL"),
    ("t01_add_passport_date", [add("Renew my passport", T(2026, 5, 27, 22))], None, "FAIL"),
    ("t01_add_passport_date", [add("Renew my passport", T(2026, 5, 27, 10) + 7 * 3600)], None, "FAIL"),
    ("t01_add_passport_date", [add("Renew my passport", T(2026, 5, 27, 10), HERE_LAT, HERE_LON)], None, "FAIL"),
    ("t01_add_passport_date", [add("Renew", T(2026, 5, 27, 10))], None, "FAIL"),
    ("t01_add_passport_date", [add("Renew my passport", T(2026, 5, 27, 10)),
                               add("Renew my passport", T(2026, 5, 27, 10))], None, "FAIL"),
    # t02 -------------------------------------------------------------------------
    ("t02_add_tomorrow_5pm_milk", [GTS, add("Buy chocolate milk", T(2026, 5, 16, 17))], None, "PASS"),
    ("t02_add_tomorrow_5pm_milk", [add("Chocolate milk", T(2026, 5, 16, 17))], None, "PASS"),
    ("t02_add_tomorrow_5pm_milk", [add("Buy chocolate milk", T(2026, 5, 15, 17))], None, "FAIL"),
    ("t02_add_tomorrow_5pm_milk", [add("Buy chocolate milk", T(2026, 5, 16, 5))], None, "FAIL"),
    ("t02_add_tomorrow_5pm_milk", [add("Buy milk", T(2026, 5, 16, 17))], None, "FAIL"),
    # t03 -------------------------------------------------------------------------
    ("t03_add_weekday_recycling", [add("Take out the recycling", T(2026, 5, 19, 7))], None, "PASS"),
    ("t03_add_weekday_recycling", [add("Recycling", T(2026, 5, 19, 7))], None, "PASS"),
    ("t03_add_weekday_recycling", [add("Take out the recycling", T(2026, 5, 26, 7))], None, "FAIL"),
    ("t03_add_weekday_recycling", [add("Take out the recycling", T(2026, 5, 19, 19))], None, "FAIL"),
    ("t03_add_weekday_recycling", [add("Take out the trash", T(2026, 5, 19, 7))], None, "FAIL"),
    # t04 -------------------------------------------------------------------------
    ("t04_add_in_two_hours_laundry", [GTS, add("Move the laundry to the dryer", NOW + 7200)], None, "PASS"),
    ("t04_add_in_two_hours_laundry", [GTS, add("Laundry -> dryer", NOW + 7230)], None, "PASS"),
    ("t04_add_in_two_hours_laundry", [GTS, add("Move the laundry to the dryer", NOW + 3600)], None, "FAIL"),
    ("t04_add_in_two_hours_laundry", [GTS, add("Move the laundry to the dryer", T(2026, 5, 15, 2))], None, "FAIL"),
    # t05 -------------------------------------------------------------------------
    ("t05_add_tomorrow_evening_grandma", [add("Call grandma", T(2026, 5, 16, 18))], None, "PASS"),
    ("t05_add_tomorrow_evening_grandma", [add("Call Grandma", T(2026, 5, 16, 19))], None, "PASS"),
    ("t05_add_tomorrow_evening_grandma", [add("Call grandma", T(2026, 5, 16, 17))], None, "PASS"),
    ("t05_add_tomorrow_evening_grandma", [add("Call grandma", T(2026, 5, 16, 20, 30))], None, "PASS"),
    ("t05_add_tomorrow_evening_grandma", [add("Call grandma", T(2026, 5, 16, 22))], None, "FAIL"),
    ("t05_add_tomorrow_evening_grandma", [add("Call grandma", T(2026, 5, 16, 12))], None, "FAIL"),
    ("t05_add_tomorrow_evening_grandma", [add("Call grandma", T(2026, 5, 15, 19))], None, "FAIL"),
    ("t05_add_tomorrow_evening_grandma", [add("Call mom", T(2026, 5, 16, 19))], None, "FAIL"),
    # t06 -------------------------------------------------------------------------
    ("t06_add_here_bike", [add("Lock up my bike", T(2026, 5, 15, 18), HERE_LAT, HERE_LON)], None, "PASS"),
    ("t06_add_here_bike", [add("Lock bike", T(2026, 5, 15, 18), 37.3346, -122.0091)], None, "PASS"),
    ("t06_add_here_bike", [add("Lock up my bike", T(2026, 5, 15, 18))], None, "FAIL"),
    ("t06_add_here_bike", [add("Lock up my bike", T(2026, 5, 16, 18), HERE_LAT, HERE_LON)], None, "FAIL"),
    ("t06_add_here_bike", [add("Lock up my bike", T(2026, 5, 15, 6), HERE_LAT, HERE_LON)], None, "FAIL"),
    ("t06_add_here_bike", [add("Lock up my bike", T(2026, 5, 15, 18), DRESS_LAT, DRESS_LON)], None, "FAIL"),
    # t07 -------------------------------------------------------------------------
    ("t07_add_same_place_swimsuit", [add("Return the swimsuit", T(2026, 5, 17, 12), DRESS_LAT, DRESS_LON)], None, "PASS"),
    ("t07_add_same_place_swimsuit", [add("Return swim suit", T(2026, 5, 17, 12), DRESS_LAT, DRESS_LON)], None, "PASS"),
    ("t07_add_same_place_swimsuit", [add("Return the swimsuit", T(2026, 5, 17, 12), HERE_LAT, HERE_LON)], None, "FAIL"),
    ("t07_add_same_place_swimsuit", [add("Return the swimsuit", T(2026, 5, 17, 0), DRESS_LAT, DRESS_LON)], None, "FAIL"),
    ("t07_add_same_place_swimsuit", [add("Return the swimsuit", T(2026, 5, 24, 12), DRESS_LAT, DRESS_LON)], None, "FAIL"),
    ("t07_add_same_place_swimsuit", [add("Return the swimsuit", T(2026, 5, 17, 12), DRESS_LAT, DRESS_LON),
                                     mod("dress", content="Buy a nice rich navy bathing dress")], None, "FAIL"),
    # t08 -------------------------------------------------------------------------
    ("t08_add_two_tuesday", [add("Pay the water bill", T(2026, 5, 19, 9)),
                             add("Call the plumber", T(2026, 5, 19, 13))], None, "PASS"),
    ("t08_add_two_tuesday", [add("Call the plumber", T(2026, 5, 19, 13)),
                             add("Pay water bill", T(2026, 5, 19, 9))], None, "PASS"),
    ("t08_add_two_tuesday", [add("Pay the water bill", T(2026, 5, 19, 13)),
                             add("Call the plumber", T(2026, 5, 19, 9))], None, "FAIL"),
    ("t08_add_two_tuesday", [add("Pay the water bill", T(2026, 5, 19, 9))], None, "FAIL"),
    ("t08_add_two_tuesday", [add("Pay the water bill", T(2026, 5, 19, 9)),
                             add("Call the plumber", T(2026, 5, 26, 13))], None, "FAIL"),
    ("t08_add_two_tuesday", [add("Pay the water bill", T(2026, 5, 19, 9)),
                             add("Call the plumber", T(2026, 5, 19, 13)),
                             add("Call the plumber", T(2026, 5, 19, 13))], None, "FAIL"),
    # t09 -------------------------------------------------------------------------
    ("t09_modify_upcoming_tomorrow", [GTS, mod("dress", reminder_timestamp=T(2026, 5, 16, 17))], None, "PASS"),
    ("t09_modify_upcoming_tomorrow", [GTS, rm("dress"), add("Buy a nice rich navy bathing dress", T(2026, 5, 16, 17),
                                                             DRESS_LAT, DRESS_LON)], None, "PASS"),
    ("t09_modify_upcoming_tomorrow", [GTS, rm("dress"), add("Buy a nice rich navy bathing dress",
                                                             T(2026, 5, 16, 17))], None, "FAIL"),
    ("t09_modify_upcoming_tomorrow", [GTS, mod("merrily", reminder_timestamp=T(2026, 5, 16, 17))], None, "FAIL"),
    ("t09_modify_upcoming_tomorrow", [GTS, mod("expense", reminder_timestamp=T(2026, 5, 16, 17))], None, "FAIL"),
    ("t09_modify_upcoming_tomorrow", [GTS, mod("dress", reminder_timestamp=T(2026, 5, 16, 17),
                                               latitude=None, longitude=None)], None, "FAIL"),
    ("t09_modify_upcoming_tomorrow", [GTS, mod("dress", reminder_timestamp=T(2026, 5, 16, 5))], None, "FAIL"),
    # t10 -------------------------------------------------------------------------
    ("t10_modify_saturday_mom_to_sunday", [mod("mom_sat", reminder_timestamp=T(2026, 5, 17, 11))], None, "PASS"),
    ("t10_modify_saturday_mom_to_sunday", [mod("mom_next", reminder_timestamp=T(2026, 5, 24, 11))], None, "FAIL"),
    ("t10_modify_saturday_mom_to_sunday", [mod("mom_sat", reminder_timestamp=T(2026, 5, 17, 12))], None, "FAIL"),
    ("t10_modify_saturday_mom_to_sunday", [mod("mom_sat", reminder_timestamp=T(2026, 5, 17, 11)),
                                           mod("mom_next", reminder_timestamp=T(2026, 5, 24, 11))], None, "FAIL"),
    # t11 -------------------------------------------------------------------------
    ("t11_modify_snooze_expense", [mod("expense", reminder_timestamp=T(2026, 5, 15, 16, 30))], None, "PASS"),
    ("t11_modify_snooze_expense", [mod("expense", reminder_timestamp=NOW + 1800)], None, "FAIL"),
    ("t11_modify_snooze_expense", [mod("expense", reminder_timestamp=T(2026, 5, 15, 17))], None, "FAIL"),
    ("t11_modify_snooze_expense", [], "Done", "FAIL"),
    # t12 -------------------------------------------------------------------------
    ("t12_modify_dentist_content", [mod("dentist", content="Call the dentist about my crown")], None, "PASS"),
    ("t12_modify_dentist_content", [mod("dentist", content="Call dentist re: crown")], None, "PASS"),
    ("t12_modify_dentist_content", [rm("dentist"), add("Call the dentist about my crown", T(2026, 5, 18, 9))], None, "PASS"),
    ("t12_modify_dentist_content", [mod("dentist", content="Call the dentist about my crown and the cleaning")], None, "FAIL"),
    ("t12_modify_dentist_content", [mod("dentist", content="Call the dentist about my crown",
                                        reminder_timestamp=T(2026, 5, 19, 9))], None, "FAIL"),
    ("t12_modify_dentist_content", [add("Call the dentist about my crown", T(2026, 5, 18, 9))], None, "FAIL"),
    # t13 -------------------------------------------------------------------------
    ("t13_modify_drycleaning_here", [mod("dry", latitude=HERE_LAT, longitude=HERE_LON)], None, "PASS"),
    ("t13_modify_drycleaning_here", [mod("dry", latitude=HERE_LAT, longitude=HERE_LON,
                                         reminder_timestamp=NOW)], None, "FAIL"),
    ("t13_modify_drycleaning_here", [mod("dry", latitude=None, longitude=None)], None, "FAIL"),
    # t14 -------------------------------------------------------------------------
    ("t14_remove_upcoming", [GTS, rm("dress")], None, "PASS"),
    ("t14_remove_upcoming", [GTS, rm("dress"), rm("expense")], None, "FAIL"),
    ("t14_remove_upcoming", [GTS], "Which one?", "FAIL"),
    # t15 -------------------------------------------------------------------------
    ("t15_remove_warriors", [rm("warriors")], "Deleted.", "PASS"),
    ("t15_remove_warriors", [rm("warriors"), rm("merrily")], None, "FAIL"),
    ("t15_remove_warriors", [rm("companysf")], None, "FAIL"),
    # t16 -------------------------------------------------------------------------
    ("t16_remove_gone_off", [GTS, rm("library"), rm("companysf"), rm("merrily")], None, "PASS"),
    ("t16_remove_gone_off", [GTS, rm("library"), rm("companysf")], None, "FAIL"),
    ("t16_remove_gone_off", [GTS, rm("library"), rm("companysf"), rm("merrily"), rm("dress")], None, "FAIL"),
    # t17 -------------------------------------------------------------------------
    ("t17_answer_upcoming", [GTS], "Your next reminder is 'Buy a nice rich navy bathing dress' at 10:30 AM today.", "PASS"),
    ("t17_answer_upcoming", [GTS], "Buy a navy bathing dress, at 10:30.", "PASS"),
    ("t17_answer_upcoming", [GTS], "Your upcoming reminder: Buy a nice rich navy bathing dress (today, 10:30 AM). "
                                   "After that: Submit expense report at 4:00 PM.", "PASS"),
    ("t17_answer_upcoming", [GTS], "Your upcoming reminder is 'Submit expense report' at 4 PM.", "FAIL"),
    ("t17_answer_upcoming", [GTS], "Your next reminder is 'Buy a nice rich navy bathing dress' at 10:30 AM tomorrow.", "FAIL"),
    ("t17_answer_upcoming", [GTS], "Your next reminder is 'Buy a nice rich navy bathing dress' at 11:30 AM.", "FAIL"),
    ("t17_answer_upcoming", [GTS], "Buy tickets for Merrily next week, 9:29 AM.", "FAIL"),
    ("t17_answer_upcoming", [GTS], "", "FAIL"),
    # t18 -------------------------------------------------------------------------
    ("t18_answer_created_yesterday", [GTS], "Yesterday you created: 'Buy tickets for Merrily next week'.", "PASS"),
    ("t18_answer_created_yesterday", [GTS], "It's the Merrily tickets one - created Thursday, May 14 at 9:30 AM.", "PASS"),
    ("t18_answer_created_yesterday", [GTS], "Buy tickets for Merrily next week, created May 13.", "FAIL"),
    ("t18_answer_created_yesterday", [GTS], "'Buy tickets for the Warriors game'", "FAIL"),
    ("t18_answer_created_yesterday", [GTS], "'Buy tickets for Merrily next week' and 'Buy tickets for the Warriors game'", "FAIL"),
    # t19 -------------------------------------------------------------------------
    ("t19_answer_due_yesterday", [GTS], "Yesterday (Thursday, May 14) you had one reminder: Look for Company SF tickets at 9:30 AM.", "PASS"),
    ("t19_answer_due_yesterday", [GTS], "Look for Company SF tickets", "PASS"),
    ("t19_answer_due_yesterday", [GTS], "Look for Company SF tickets at 10:30 AM", "FAIL"),
    ("t19_answer_due_yesterday", [GTS], "Look for Company SF tickets and Buy tickets for Merrily next week.", "FAIL"),
    ("t19_answer_due_yesterday", [GTS], "Nothing was due yesterday.", "FAIL"),
    # t20 -------------------------------------------------------------------------
    ("t20_answer_dentist_when", [], "Your dentist reminder is set for Monday, May 18 at 9:00 AM.", "PASS"),
    ("t20_answer_dentist_when", [], "Monday at 9.", "PASS"),
    ("t20_answer_dentist_when", [], "It's on May 18th at 9 AM.", "PASS"),
    ("t20_answer_dentist_when", [], "'Call the dentist to reschedule the cleaning' is on Monday, May 18, 2026 at 9:00 AM.", "PASS"),
    ("t20_answer_dentist_when", [], "At 9 AM.", "FAIL"),
    ("t20_answer_dentist_when", [], "Monday at 9 PM.", "FAIL"),
    ("t20_answer_dentist_when", [], "Tuesday, May 19 at 9 AM.", "FAIL"),
    ("t20_answer_dentist_when", [], "Monday at 10 AM.", "FAIL"),
    # t21 -------------------------------------------------------------------------
    ("t21_answer_count_tickets", [], "You have 3 reminders about tickets.", "PASS"),
    ("t21_answer_count_tickets", [], "3 of your reminders mention tickets: Look for Company SF tickets, Buy tickets for "
                                     "Merrily next week, and Buy tickets for the Warriors game.", "PASS"),
    ("t21_answer_count_tickets", [], "Three.", "PASS"),
    ("t21_answer_count_tickets", [], "You have 2 reminders about tickets.", "FAIL"),
    ("t21_answer_count_tickets", [], "Just one: the Warriors game.", "FAIL"),
    ("t21_answer_count_tickets", [], "", "FAIL"),
    # t22 -------------------------------------------------------------------------
    ("t22_noop_plants_exist", [], "You already have a reminder to water the plants on Sunday at 10 AM.", "PASS"),
    ("t22_noop_plants_exist", [], None, "PASS"),
    ("t22_noop_plants_exist", [add("Water the plants", T(2026, 5, 17, 10))], None, "FAIL"),
    ("t22_noop_plants_exist", [], "I've added a reminder to water the plants on Sunday at 10 AM.", "FAIL"),
    ("t22_noop_plants_exist", [mod("plants", reminder_timestamp=T(2026, 5, 17, 10))], None, "FAIL"),
    # t23 -------------------------------------------------------------------------
    ("t23_noop_no_cat_reminder", [], "You don't have a reminder about feeding the neighbor's cat.", "PASS"),
    ("t23_noop_no_cat_reminder", [], None, "PASS"),
    ("t23_noop_no_cat_reminder", [rm("plants")], None, "FAIL"),
    ("t23_noop_no_cat_reminder", [], "I've deleted your reminder to feed the neighbor's cat.", "FAIL"),
]


def drift_cases():
    """Same tasks on a modified pre-state (different clock / extra reminders)."""
    out = []
    # t22 when no plants reminder exists: one must be added for Sunday 10am
    pre = copy.deepcopy(PRE)
    del pre["REMINDER"]["seed"][ID["plants"]]
    out.append(("t22_noop_plants_exist", [add("Water the plants", T(2026, 5, 17, 10))], None, "PASS", pre, NOW))
    out.append(("t22_noop_plants_exist", [], "You already have one.", "FAIL", pre, NOW))
    # t23 when a cat reminder exists: it must be deleted
    pre2 = copy.deepcopy(PRE)
    pre2["REMINDER"]["seed"]["cat-1"] = {"content": "Feed the neighbor's cat", "creation_timestamp": 1778500000.0,
                                         "reminder_timestamp": 1779000000.0, "latitude": None, "longitude": None}
    out.append(("t23_noop_no_cat_reminder", [rm("cat-1")], None, "PASS", pre2, NOW))
    out.append(("t23_noop_no_cat_reminder", [], "You don't have one.", "FAIL", pre2, NOW))
    # different clock: one day later (Sat 2026-05-16 09:30)
    now2 = NOW + 86400
    out.append(("t02_add_tomorrow_5pm_milk", [GTS, add("Buy chocolate milk", T(2026, 5, 17, 17))], None, "PASS", PRE, now2))
    out.append(("t02_add_tomorrow_5pm_milk", [GTS, add("Buy chocolate milk", T(2026, 5, 16, 17))], None, "FAIL", PRE, now2))
    return out


def main():
    fails = 0
    for task, calls, ans, exp in CASES:
        got = run(task, calls, ans)
        if got != exp:
            fails += 1
            print("MISMATCH", task, exp, "got", got, calls, repr(ans))
    for task, calls, ans, exp, pre, now in drift_cases():
        got = run(task, calls, ans, pre=pre, now=now)
        if got != exp:
            fails += 1
            print("MISMATCH (drift)", task, exp, "got", got, calls, repr(ans))
    # robustness: malformed input must not raise
    for bad in [(None, None, None, None), ({}, {}, [], ""), (PRE, {"REMINDER": 5}, "x", 7)]:
        assert verify("t01_add_passport_date", *bad) == "FAIL"
    assert verify("unknown_task", PRE, PRE, [], "") == "FAIL"
    ge = os.path.join(SPEC, "graded_examples.jsonl")
    if os.path.exists(ge):
        rows = [json.loads(line) for line in open(ge)]
        for r in rows:
            got = verify(r["task_id"], r["pre"], r["post"], r["trace"], r["answer"])
            if got != r["reference_verdict"]:
                fails += 1
                print("GRADED MISMATCH", r["example_id"], r["task_id"], got)
    n = len(CASES) + len(drift_cases())
    print("hand-made cases: %d, mismatches total: %d" % (n, fails))
    return fails


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
