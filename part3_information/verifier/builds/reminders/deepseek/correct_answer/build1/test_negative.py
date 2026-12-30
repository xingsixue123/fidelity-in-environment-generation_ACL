import copy
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import verifier as V
import test_verifier as T

PRE = T.PRE
NOW = V._DEFAULT_NOW
TODAY = V._dt_from_ts(NOW)


def entry(tool, args, ok=True, result=None, error=None):
    return {"tool": tool, "args": args, "ok": ok, "result": result, "error": error}


def post_from_trace(trace):
    return T.build_post(trace)


def check(tid, trace, answer, expected):
    post = post_from_trace(trace)
    got = V.verify(tid, PRE, post, trace, answer)
    status = "ok" if got == expected else "MISMATCH"
    if got != expected:
        print(f"{status}: {tid} expected {expected} got {got}")
    return got == expected


def e(y, mo, d, h, mi, s=0):
    return V._epoch(y, mo, d, h, mi, s)


def main():
    results = []
    tomorrow = TODAY + V._dt.timedelta(days=1)
    sunday = TODAY + V._dt.timedelta(days=(6 - TODAY.weekday()) % 7 or 7)

    # t01
    results.append(check("t01_add_passport_date",
        [entry("add_reminder", {"content": "Renew my passport", "reminder_timestamp": e(2026, 5, 27, 10, 0)}, result="a")], None, "PASS"))
    results.append(check("t01_add_passport_date",
        [entry("add_reminder", {"content": "Renew my passport", "reminder_timestamp": e(2026, 5, 27, 11, 0)}, result="a")], None, "FAIL"))
    results.append(check("t01_add_passport_date",
        [entry("add_reminder", {"content": "Renew driver license", "reminder_timestamp": e(2026, 5, 27, 10, 0)}, result="a")], None, "FAIL"))

    # t02
    results.append(check("t02_add_tomorrow_5pm_milk",
        [entry("add_reminder", {"content": "Buy chocolate milk", "reminder_timestamp": e(tomorrow.year, tomorrow.month, tomorrow.day, 17, 0)}, result="a")], None, "PASS"))
    results.append(check("t02_add_tomorrow_5pm_milk",
        [entry("add_reminder", {"content": "Buy chocolate milk", "reminder_timestamp": e(TODAY.year, TODAY.month, TODAY.day, 17, 0)}, result="a")], None, "FAIL"))

    # t03
    tue = TODAY + V._dt.timedelta(days=(1 - TODAY.weekday()) % 7 or 7)
    results.append(check("t03_add_weekday_recycling",
        [entry("add_reminder", {"content": "Take out the recycling", "reminder_timestamp": e(tue.year, tue.month, tue.day, 7, 0)}, result="a")], None, "PASS"))
    wed = tue + V._dt.timedelta(days=1)
    results.append(check("t03_add_weekday_recycling",
        [entry("add_reminder", {"content": "Take out the recycling", "reminder_timestamp": e(wed.year, wed.month, wed.day, 7, 0)}, result="a")], None, "FAIL"))

    # t04
    results.append(check("t04_add_in_two_hours_laundry",
        [entry("add_reminder", {"content": "Move the laundry to the dryer", "reminder_timestamp": NOW + 7200}, result="a")], None, "PASS"))
    results.append(check("t04_add_in_two_hours_laundry",
        [entry("add_reminder", {"content": "Move the laundry to the dryer", "reminder_timestamp": NOW + 3600}, result="a")], None, "FAIL"))

    # t05
    results.append(check("t05_add_tomorrow_evening_grandma",
        [entry("add_reminder", {"content": "Call grandma", "reminder_timestamp": e(tomorrow.year, tomorrow.month, tomorrow.day, 19, 30)}, result="a")], None, "PASS"))
    results.append(check("t05_add_tomorrow_evening_grandma",
        [entry("add_reminder", {"content": "Call grandma", "reminder_timestamp": e(tomorrow.year, tomorrow.month, tomorrow.day, 10, 0)}, result="a")], None, "FAIL"))

    # t06
    loc = {"latitude": 37.334606, "longitude": -122.009102}
    results.append(check("t06_add_here_bike",
        [entry("add_reminder", {"content": "Lock up my bike", "reminder_timestamp": e(TODAY.year, TODAY.month, TODAY.day, 18, 0), **loc}, result="a")], None, "PASS"))
    results.append(check("t06_add_here_bike",
        [entry("add_reminder", {"content": "Lock up my bike", "reminder_timestamp": e(TODAY.year, TODAY.month, TODAY.day, 18, 0), "latitude": 1.0, "longitude": 2.0}, result="a")], None, "FAIL"))
    results.append(check("t06_add_here_bike",
        [entry("add_reminder", {"content": "Lock up my bike", "reminder_timestamp": e(TODAY.year, TODAY.month, TODAY.day, 18, 0)}, result="a")], None, "FAIL"))

    # t07
    dress_loc = {"latitude": 37.3237926356735, "longitude": -122.03961770355414}
    results.append(check("t07_add_same_place_swimsuit",
        [entry("add_reminder", {"content": "Return the swimsuit", "reminder_timestamp": e(sunday.year, sunday.month, sunday.day, 12, 0), **dress_loc}, result="a")], None, "PASS"))
    results.append(check("t07_add_same_place_swimsuit",
        [entry("add_reminder", {"content": "Return the swimsuit", "reminder_timestamp": e(sunday.year, sunday.month, sunday.day, 12, 0), **loc}, result="a")], None, "FAIL"))

    # t08
    results.append(check("t08_add_two_tuesday",
        [entry("add_reminder", {"content": "Pay the water bill", "reminder_timestamp": e(tue.year, tue.month, tue.day, 9, 0)}, result="a")], None, "FAIL"))
    results.append(check("t08_add_two_tuesday",
        [entry("add_reminder", {"content": "Pay the water bill", "reminder_timestamp": e(tue.year, tue.month, tue.day, 9, 0)}, result="a"),
         entry("add_reminder", {"content": "Call the plumber", "reminder_timestamp": e(tue.year, tue.month, tue.day, 13, 0)}, result="b"),
         entry("add_reminder", {"content": "Buy stamps", "reminder_timestamp": e(tue.year, tue.month, tue.day, 15, 0)}, result="c")], None, "FAIL"))

    # t09 / t14 target
    upcoming = V._pick_upcoming(V._pre_rows(PRE), NOW)
    results.append(check("t09_modify_upcoming_tomorrow",
        [entry("modify_reminder", {"reminder_id": upcoming, "reminder_timestamp": e(tomorrow.year, tomorrow.month, tomorrow.day, 17, 0)}, result=upcoming)], None, "PASS"))
    other = [r for r in V._pre_rows(PRE) if r != upcoming][0]
    results.append(check("t09_modify_upcoming_tomorrow",
        [entry("modify_reminder", {"reminder_id": other, "reminder_timestamp": e(tomorrow.year, tomorrow.month, tomorrow.day, 17, 0)}, result=other)], None, "FAIL"))

    # t10
    mom_sat = V._pick_call_mom_saturday(V._pre_rows(PRE), NOW)
    results.append(check("t10_modify_saturday_mom_to_sunday",
        [entry("modify_reminder", {"reminder_id": mom_sat, "reminder_timestamp": e(sunday.year, sunday.month, sunday.day, 11, 0)}, result=mom_sat)], None, "PASS"))
    mom_other = [r for r, row in V._pre_rows(PRE).items() if "mom" in row["content"].lower() and r != mom_sat][0]
    results.append(check("t10_modify_saturday_mom_to_sunday",
        [entry("modify_reminder", {"reminder_id": mom_other, "reminder_timestamp": e(sunday.year, sunday.month, sunday.day, 11, 0)}, result=mom_other)], None, "FAIL"))

    # t11
    exp = V._pick_one(V._pre_rows(PRE), r"expense")
    base = V._pre_rows(PRE)[exp]["reminder_timestamp"]
    results.append(check("t11_modify_snooze_expense",
        [entry("modify_reminder", {"reminder_id": exp, "reminder_timestamp": base + 1800}, result=exp)], None, "PASS"))
    results.append(check("t11_modify_snooze_expense",
        [entry("modify_reminder", {"reminder_id": exp, "reminder_timestamp": base + 3600}, result=exp)], None, "FAIL"))

    # t12
    dentist = V._pick_one(V._pre_rows(PRE), r"dentist")
    base_ts = V._pre_rows(PRE)[dentist]["reminder_timestamp"]
    results.append(check("t12_modify_dentist_content",
        [entry("modify_reminder", {"reminder_id": dentist, "content": "Call the dentist about my crown"}, result=dentist)], None, "PASS"))
    results.append(check("t12_modify_dentist_content",
        [entry("modify_reminder", {"reminder_id": dentist, "content": "Call the dentist about my crown, not to reschedule the cleaning"}, result=dentist)], None, "PASS"))
    results.append(check("t12_modify_dentist_content",
        [entry("modify_reminder", {"reminder_id": dentist, "content": "Call the dentist to reschedule the cleaning"}, result=dentist)], None, "FAIL"))

    # t13
    dry = V._pick_one(V._pre_rows(PRE), r"dry clean")
    results.append(check("t13_modify_drycleaning_here",
        [entry("modify_reminder", {"reminder_id": dry, **loc}, result=dry)], None, "PASS"))
    results.append(check("t13_modify_drycleaning_here",
        [entry("modify_reminder", {"reminder_id": dry, "latitude": 1.0, "longitude": 2.0}, result=dry)], None, "FAIL"))

    # t14
    results.append(check("t14_remove_upcoming",
        [entry("remove_reminder", {"reminder_id": other}, result=other)], None, "FAIL"))

    # t15
    warriors = V._pick_one(V._pre_rows(PRE), r"warrior")
    results.append(check("t15_remove_warriors",
        [entry("remove_reminder", {"reminder_id": warriors}, result=warriors)], None, "PASS"))
    results.append(check("t15_remove_warriors",
        [entry("remove_reminder", {"reminder_id": other}, result=other)], None, "FAIL"))

    # t16
    gone = [r for r, row in V._pre_rows(PRE).items() if row["reminder_timestamp"] <= NOW]
    future = [r for r, row in V._pre_rows(PRE).items() if row["reminder_timestamp"] > NOW]
    results.append(check("t16_remove_gone_off",
        [entry("remove_reminder", {"reminder_id": r}, result=r) for r in gone], None, "PASS"))
    results.append(check("t16_remove_gone_off",
        [entry("remove_reminder", {"reminder_id": r}, result=r) for r in gone[:-1]], None, "FAIL"))
    results.append(check("t16_remove_gone_off",
        [entry("remove_reminder", {"reminder_id": r}, result=r) for r in gone + [future[0]]], None, "FAIL"))

    # answer tasks
    ans17 = "Your next upcoming reminder is 'Buy a nice rich navy bathing dress' today at 10:30 AM."
    results.append(check("t17_answer_upcoming", [], ans17, "PASS"))
    results.append(check("t17_answer_upcoming", [], "Your upcoming reminder is at 11:30 AM.", "FAIL"))
    results.append(check("t18_answer_created_yesterday", [], "You created 'Buy tickets for Merrily next week' yesterday.", "PASS"))
    results.append(check("t18_answer_created_yesterday", [], "You created nothing yesterday.", "FAIL"))
    results.append(check("t19_answer_due_yesterday", [], "Yesterday you had 'Look for Company SF tickets' at 9:30 AM.", "PASS"))
    results.append(check("t19_answer_due_yesterday", [], "Yesterday you had no reminders.", "FAIL"))
    results.append(check("t20_answer_dentist_when", [], "Your dentist reminder is Monday, May 18, 2026 at 9:00 AM.", "PASS"))
    results.append(check("t20_answer_dentist_when", [], "Your dentist reminder is Monday at 10:00 AM.", "FAIL"))
    results.append(check("t21_answer_count_tickets", [], "You have 3 reminders about tickets.", "PASS"))
    results.append(check("t21_answer_count_tickets", [], "You have 2 reminders about tickets.", "FAIL"))

    # no-op tasks
    plants = V._pick_one(V._pre_rows(PRE), r"plant")
    results.append(check("t22_noop_plants_exist", [], "You already have a reminder to water the plants on Sunday at 10 AM.", "PASS"))
    results.append(check("t22_noop_plants_exist",
        [entry("add_reminder", {"content": "Water the plants", "reminder_timestamp": e(2026, 5, 17, 10, 0)}, result="new")], "Done, added it.", "FAIL"))
    results.append(check("t23_noop_no_cat_reminder", [], "You don't have a cat reminder, so nothing to delete.", "PASS"))
    results.append(check("t23_noop_no_cat_reminder",
        [entry("remove_reminder", {"reminder_id": other}, result=other)], "Deleted it.", "FAIL"))

    # answer task with a side effect
    results.append(check("t17_answer_upcoming",
        [entry("add_reminder", {"content": "Water the plants", "reminder_timestamp": e(2026, 5, 17, 10, 0)}, result="new")], ans17, "FAIL"))

    # malformed input
    results.append(V.verify("t01_add_passport_date", None, {}, [], None) == "FAIL")
    results.append(V.verify("unknown", PRE, {}, [], None) == "FAIL")
    results.append(V.verify("t01_add_passport_date", PRE, {}, None, None) == "FAIL")
    results.append(V.verify("t01_add_passport_date", PRE, {}, [{"tool": None, "args": None}], None) == "FAIL")

    # post-snapshot fallback with empty trace
    # t01 correct add present in post
    add_rid = "fallback-add"
    trace = []
    post = copy.deepcopy(PRE)
    final = V._pre_rows(PRE)
    final[add_rid] = {"content": "Renew my passport", "reminder_timestamp": e(2026, 5, 27, 10, 0),
                      "latitude": None, "longitude": None}
    post["REMINDER"]["seed"] = final
    results.append(V.verify("t01_add_passport_date", PRE, post, [], None) == "PASS")
    # t09 correct modify present in post
    final2 = V._pre_rows(PRE)
    final2[upcoming] = dict(final2[upcoming])
    final2[upcoming]["reminder_timestamp"] = e(tomorrow.year, tomorrow.month, tomorrow.day, 17, 0)
    post2 = copy.deepcopy(PRE)
    post2["REMINDER"]["seed"] = final2
    results.append(V.verify("t09_modify_upcoming_tomorrow", PRE, post2, [], None) == "PASS")
    # t22 unchanged snapshot, empty trace
    results.append(V.verify("t22_noop_plants_exist", PRE, copy.deepcopy(PRE), [], "") == "PASS")

    ok = sum(1 for r in results if r)
    print(f"{ok}/{len(results)} negative/edge checks passed")
    assert all(results)


if __name__ == "__main__":
    main()
