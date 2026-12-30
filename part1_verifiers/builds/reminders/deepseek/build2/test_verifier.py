import copy
import json
import os
import uuid
import verifier as V

SPEC = "<data>/spec"
PRE = json.load(open(os.path.join(SPEC, "pre_states", "state_000.json")))
NOW = 1778859000.0
LATER = 1778862600.0


def clone():
    return copy.deepcopy(PRE)


def find_row(state, rid):
    rem = state["REMINDER"]
    if rid in rem["seed"]:
        return rem["seed"][rid]
    for row in rem["new"]:
        if row["reminder_id"] == rid:
            return row
    raise KeyError(rid)


def add(state, content, ts, rid=None, lat=None, lon=None, created=None, new_style="list"):
    rid = rid or str(uuid.uuid4())
    row = {
        "reminder_id": rid,
        "content": content,
        "creation_timestamp": NOW if created is None else created,
        "reminder_timestamp": ts,
        "latitude": lat,
        "longitude": lon,
    }
    if new_style == "dict":
        state["REMINDER"]["new"][rid] = {k: v for k, v in row.items() if k != "reminder_id"}
    else:
        state["REMINDER"]["new"].append(row)
    return rid


def modify(state, rid, **changes):
    rem = state["REMINDER"]
    if rid in rem["seed"]:
        rem["seed"][rid].update(changes)
        return
    for row in rem["new"]:
        if row["reminder_id"] == rid:
            row.update(changes)
            return
    raise KeyError(rid)


def remove(state, rid):
    rem = state["REMINDER"]
    if rid in rem["seed"]:
        del rem["seed"][rid]
        return
    rem["new"] = [r for r in rem["new"] if r["reminder_id"] != rid]


def rows(state):
    return V._extract_reminders(state)[0]


def by_content(state, needle):
    hits = [rid for rid, r in rows(state).items() if needle in (r["content"] or "").lower()]
    assert len(hits) == 1, (needle, hits)
    return hits[0]


def trace_now(now=NOW):
    return [{"tool": "get_current_timestamp", "args": {}, "ok": True, "result": now, "error": None}]


def check(task, post, answer=None, trace=None, expect="PASS"):
    got = V.verify(task, PRE, post, trace_now() if trace is None else trace, answer)
    status = "OK" if got == expect else "FAILED"
    print(f"{status:7} {task:38} got={got} expect={expect}")
    assert got == expect, task


def main():
    # t01
    s = clone(); add(s, "Renew my passport", V._mk(2026, 5, 27, 10, 0)); check("t01_add_passport_date", s)
    s = clone(); add(s, "Renew my passport", V._mk(2026, 5, 28, 10, 0)); check("t01_add_passport_date", s, expect="FAIL")

    # t02
    s = clone(); add(s, "Buy chocolate milk", V._day_at(NOW, 1, 17)); check("t02_add_tomorrow_5pm_milk", s)
    s = clone(); add(s, "Buy milk", V._day_at(NOW, 1, 17)); check("t02_add_tomorrow_5pm_milk", s, expect="FAIL")

    # t03
    s = clone(); add(s, "Take out the recycling", V._weekday_at(NOW, 2, 7)); check("t03_add_weekday_recycling", s)
    s = clone(); add(s, "Take out the recycling", V._weekday_at(NOW, 2, 8)); check("t03_add_weekday_recycling", s, expect="FAIL")

    # t04
    s = clone(); add(s, "Move the laundry to the dryer", NOW + 7200); check("t04_add_in_two_hours_laundry", s)
    s = clone(); add(s, "Move the laundry to the dryer", NOW + 3600); check("t04_add_in_two_hours_laundry", s, expect="FAIL")

    # t05
    s = clone(); add(s, "Call grandma", V._day_at(NOW, 1, 19)); check("t05_add_tomorrow_evening_grandma", s)
    s = clone(); add(s, "Call grandma", V._day_at(NOW, 1, 9)); check("t05_add_tomorrow_evening_grandma", s, expect="FAIL")

    # t06
    s = clone(); add(s, "Lock up my bike", V._day_at(NOW, 0, 18), lat=37.334606, lon=-122.009102)
    check("t06_add_here_bike", s)
    s = clone(); add(s, "Lock up my bike", V._day_at(NOW, 0, 18))
    check("t06_add_here_bike", s, expect="FAIL")

    # t07
    s = clone(); add(s, "Return the swimsuit", V._weekday_at(NOW, 7, 12), lat=37.3237926356735, lon=-122.03961770355414)
    check("t07_add_same_place_swimsuit", s)
    s = clone(); add(s, "Return the swimsuit", V._weekday_at(NOW, 7, 12), lat=37.334606, lon=-122.009102)
    check("t07_add_same_place_swimsuit", s, expect="FAIL")

    # t08
    s = clone()
    add(s, "Pay the water bill", V._weekday_at(NOW, 2, 9))
    add(s, "Call the plumber", V._weekday_at(NOW, 2, 13))
    check("t08_add_two_tuesday", s)
    s = clone(); add(s, "Pay the water bill", V._weekday_at(NOW, 2, 9)); check("t08_add_two_tuesday", s, expect="FAIL")

    # t09 (now 15:30 -> upcoming is Merrily)
    s = clone(); rid = by_content(s, "merrily"); modify(s, rid, reminder_timestamp=V._day_at(NOW, 1, 17), creation_timestamp=NOW)
    check("t09_modify_upcoming_tomorrow", s)
    s = clone(); rid = by_content(s, "bathing dress"); modify(s, rid, reminder_timestamp=V._day_at(NOW, 1, 17), creation_timestamp=NOW)
    check("t09_modify_upcoming_tomorrow", s, expect="FAIL")

    # t10
    s = clone()
    # there are two call moms; pick the Saturday one
    rid = [r for r, x in rows(s).items() if "mom" in x["content"].lower() and V._local(x["reminder_timestamp"]).date().isoformat() == "2026-05-16"][0]
    modify(s, rid, reminder_timestamp=V._mk(2026, 5, 17, 11), creation_timestamp=NOW)
    check("t10_modify_saturday_mom_to_sunday", s)
    s = clone(); rid = [r for r, x in rows(s).items() if "mom" in x["content"].lower() and V._local(x["reminder_timestamp"]).date().isoformat() == "2026-05-16"][0]
    modify(s, rid, reminder_timestamp=V._mk(2026, 5, 18, 11), creation_timestamp=NOW)
    check("t10_modify_saturday_mom_to_sunday", s, expect="FAIL")

    # t11
    s = clone(); rid = by_content(s, "expense"); old = rows(s)[rid]["reminder_timestamp"]
    modify(s, rid, reminder_timestamp=old + 1800, creation_timestamp=NOW)
    check("t11_modify_snooze_expense", s)
    s = clone(); rid = by_content(s, "expense"); old = rows(s)[rid]["reminder_timestamp"]
    modify(s, rid, reminder_timestamp=old + 3600, creation_timestamp=NOW)
    check("t11_modify_snooze_expense", s, expect="FAIL")

    # t12
    s = clone(); rid = by_content(s, "dentist"); modify(s, rid, content="Call the dentist about my crown", creation_timestamp=NOW)
    check("t12_modify_dentist_content", s)
    s = clone(); rid = by_content(s, "dentist"); modify(s, rid, content="Call the dentist to reschedule the cleaning", creation_timestamp=NOW)
    check("t12_modify_dentist_content", s, expect="FAIL")

    # t13
    s = clone(); rid = by_content(s, "dry cleaning"); modify(s, rid, latitude=37.334606, longitude=-122.009102, creation_timestamp=NOW)
    check("t13_modify_drycleaning_here", s)
    s = clone(); rid = by_content(s, "dry cleaning"); modify(s, rid, latitude=37.32301, longitude=-122.03218, creation_timestamp=NOW)
    check("t13_modify_drycleaning_here", s, expect="FAIL")

    # t14 (upcoming Merrily at now)
    s = clone(); remove(s, by_content(s, "merrily")); check("t14_remove_upcoming", s)
    s = clone(); remove(s, by_content(s, "bathing dress")); check("t14_remove_upcoming", s, expect="FAIL")

    # t15
    s = clone(); remove(s, by_content(s, "warriors")); check("t15_remove_warriors", s)
    s = clone(); remove(s, by_content(s, "company sf")); check("t15_remove_warriors", s, expect="FAIL")

    # t16 with now=15:30 -> remove two past
    s = clone(); remove(s, by_content(s, "library")); remove(s, by_content(s, "company sf"))
    check("t16_remove_gone_off", s)
    s = clone(); remove(s, by_content(s, "library")); remove(s, by_content(s, "company sf")); remove(s, by_content(s, "merrily"))
    check("t16_remove_gone_off", s, expect="FAIL")

    # t16 with now=16:30 -> Merrily also past
    s = clone(); remove(s, by_content(s, "library")); remove(s, by_content(s, "company sf")); remove(s, by_content(s, "merrily"))
    check("t16_remove_gone_off", s, trace=trace_now(LATER))
    s = clone(); remove(s, by_content(s, "library")); remove(s, by_content(s, "company sf"))
    check("t16_remove_gone_off", s, trace=trace_now(LATER), expect="FAIL")

    # t17
    check("t17_answer_upcoming", clone(), answer="Your upcoming reminder is to buy tickets for Merrily next week, at 9:29 AM.")
    check("t17_answer_upcoming", clone(), answer="Your upcoming reminder is Buy a nice rich navy bathing dress at 10:30 AM.", expect="FAIL")
    check("t17_answer_upcoming", clone(), answer="Your upcoming reminder is Buy a nice rich navy bathing dress at 10:30 AM.", trace=trace_now(LATER))

    # t18
    check("t18_answer_created_yesterday", clone(), answer="You created the 'Buy tickets for Merrily next week' reminder yesterday.")
    check("t18_answer_created_yesterday", clone(), answer="You created 'Submit expense report' yesterday.", expect="FAIL")

    # t19
    check("t19_answer_due_yesterday", clone(), answer="Yesterday you had the reminder to look for Company SF tickets.")
    check("t19_answer_due_yesterday", clone(), answer="Yesterday you had to return library books.", expect="FAIL")

    # t20
    check("t20_answer_dentist_when", clone(), answer="Your dentist reminder is on Monday, May 18, 2026 at 9:00 AM.")
    check("t20_answer_dentist_when", clone(), answer="It is tomorrow at 4pm.", expect="FAIL")

    # t21
    check("t21_answer_count_tickets", clone(), answer="You have 3 reminders about tickets.")
    check("t21_answer_count_tickets", clone(), answer="You have two reminders about tickets.", expect="FAIL")

    # t22
    check("t22_noop_plants_exist", clone(), answer="You already have a reminder to water the plants on Sunday at 10 AM.")
    s = clone(); add(s, "Water the plants", V._weekday_at(NOW, 7, 10)); check("t22_noop_plants_exist", s, expect="FAIL")

    # t23
    check("t23_noop_no_cat_reminder", clone(), answer="You don't have a reminder to feed the neighbor's cat.")
    s = clone(); remove(s, by_content(s, "library")); check("t23_noop_no_cat_reminder", s, expect="FAIL")

    # malformed never raises
    print("malformed:", V.verify("t01_add_passport_date", None, None, None, None))
    print("unknown:", V.verify("nope", PRE, clone(), [], None))

    # now = 09:30 PDT (1778862600) interpretations
    late = trace_now(LATER)

    s = clone(); rid = by_content(s, "bathing dress"); modify(s, rid, reminder_timestamp=V._day_at(LATER, 1, 17), creation_timestamp=LATER)
    check("t09_modify_upcoming_tomorrow", s, trace=late)
    s = clone(); remove(s, by_content(s, "bathing dress")); check("t14_remove_upcoming", s, trace=late)

    s = clone(); remove(s, by_content(s, "library")); remove(s, by_content(s, "company sf")); remove(s, by_content(s, "merrily"))
    check("t16_remove_gone_off", s, trace=late)
    check("t17_answer_upcoming", clone(), answer="Your upcoming reminder is Buy a nice rich navy bathing dress at 10:30 AM.", trace=late)

    # without a clock signal, either reading of "upcoming" is accepted
    check("t17_answer_upcoming", clone(), answer="Merrily tickets", trace=[])
    check("t17_answer_upcoming", clone(), answer="bathing dress", trace=[])

    print("all done")


if __name__ == "__main__":
    main()
