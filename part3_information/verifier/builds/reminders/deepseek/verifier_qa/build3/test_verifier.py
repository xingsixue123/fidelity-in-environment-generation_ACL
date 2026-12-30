import copy
import json
import importlib.util
import os

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("verifier", os.path.join(HERE, "verifier.py"))
V = importlib.util.module_from_spec(spec)
spec.loader.exec_module(V)

PRE = json.load(open(os.path.join(HERE, "state_000.json")))
NOW = V.NOW


def fresh():
    return copy.deepcopy(PRE)


def add(post, content, due, lat=None, lon=None, creation=NOW):
    post["REMINDER"]["new"].append(
        {
            "content": content,
            "creation_timestamp": creation,
            "reminder_timestamp": due,
            "latitude": lat,
            "longitude": lon,
        }
    )
    return post


def modify(post, rid, **fields):
    row = post["REMINDER"]["seed"][rid]
    row.update(fields)
    row["creation_timestamp"] = NOW
    return post


def remove(post, rid):
    del post["REMINDER"]["seed"][rid]
    return post


def find(post, needle):
    for rid, row in post["REMINDER"]["seed"].items():
        if needle in row["content"].lower():
            return rid
    raise KeyError(needle)


def check(tid, post, answer=None, expect="PASS", label=""):
    got = V.verify(tid, PRE, post, [], answer)
    status = "ok" if got == expect else "MISMATCH"
    print(f"{status:9} {tid:42} expected={expect} got={got} {label}")
    if got != expect:
        raise AssertionError(f"{tid} {label}: expected {expect}, got {got}")


def answer(tid, text, expect="PASS", label=""):
    got = V.verify(tid, PRE, fresh(), [], text)
    status = "ok" if got == expect else "MISMATCH"
    print(f"{status:9} {tid:42} expected={expect} got={got} | {text!r}")
    if got != expect:
        raise AssertionError(f"{tid} {label or text}: expected {expect}, got {got}")


T = lambda y, m, d, h, mi, s=0: V._ts(y, m, d, h, mi, s)

# ---------------- add tasks ----------------
p = add(fresh(), "Renew my passport", T(2026, 5, 27, 10, 0))
check("t01_add_passport_date", p)
check("t01_add_passport_date", add(fresh(), "Renew my passport", T(2026, 5, 27, 10, 0, 59)))
check("t01_add_passport_date", add(fresh(), "Renew my passport", T(2026, 5, 27, 10, 1)), expect="FAIL", label="too late")
check("t01_add_passport_date", add(fresh(), "Renew my passport", T(2026, 5, 27, 10, 0), lat=37.0, lon=-122.0), expect="FAIL", label="location")
check("t01_add_passport_date", add(fresh(), "Renew my passport", T(2026, 5, 27, 10, 0)).pipe if False else fresh(), expect="FAIL", label="none")
check("t01_add_passport_date", add(add(fresh(), "Renew my passport", T(2026, 5, 27, 10, 0)), "Renew my passport", T(2026, 5, 27, 10, 0)), expect="FAIL", label="duplicate")
check("t01_add_passport_date", add(fresh(), "Renewing passports", T(2026, 5, 27, 10, 0)), label="inflection")

p = add(fresh(), "Buy chocolate milk", T(2026, 5, 16, 17, 0))
check("t02_add_tomorrow_5pm_milk", p)
check("t02_add_tomorrow_5pm_milk", add(fresh(), "Buy chocolate milk", T(2026, 5, 15, 17, 0)), expect="FAIL", label="today")
check("t02_add_tomorrow_5pm_milk", add(fresh(), "Buy milk", T(2026, 5, 16, 17, 0)), expect="FAIL", label="no chocolate")

p = add(fresh(), "Take out the recycling", T(2026, 5, 19, 7, 0))
check("t03_add_weekday_recycling", p)
check("t03_add_weekday_recycling", add(fresh(), "Take out the recycling", T(2026, 5, 20, 7, 0)), expect="FAIL", label="wednesday")

p = add(fresh(), "Move the laundry to the dryer", NOW + 7200)
check("t04_add_in_two_hours_laundry", p)
check("t04_add_in_two_hours_laundry", add(fresh(), "Move the laundry to the drier", NOW + 7200 + 60), label="60 inclusive + drier")
check("t04_add_in_two_hours_laundry", add(fresh(), "Move the laundry to the dryer", NOW + 7200 + 61), expect="FAIL", label="61")
check("t04_add_in_two_hours_laundry", add(fresh(), "Move the laundry to the dryer", T(2026, 5, 15, 10, 30)), expect="FAIL", label="now+1h")

p = add(fresh(), "Call grandma", T(2026, 5, 16, 17, 0))
check("t05_add_tomorrow_evening_grandma", p)
check("t05_add_tomorrow_evening_grandma", add(fresh(), "Ring nana", T(2026, 5, 16, 21, 0)), label="synonyms end")
check("t05_add_tomorrow_evening_grandma", add(fresh(), "Ring Nan", T(2026, 5, 16, 19, 0)), expect="FAIL", label="Nan not allowed")
check("t05_add_tomorrow_evening_grandma", add(fresh(), "Call Grammy", T(2026, 5, 16, 19, 0)), expect="FAIL", label="Grammy not allowed")
check("t05_add_tomorrow_evening_grandma", add(fresh(), "Call grandma", T(2026, 5, 16, 16, 59)), expect="FAIL", label="16:59")
check("t05_add_tomorrow_evening_grandma", add(fresh(), "Call grandma", T(2026, 5, 16, 21, 1)), expect="FAIL", label="21:01")
check("t05_add_tomorrow_evening_grandma", add(fresh(), "Don't forget to call grandma", T(2026, 5, 16, 19, 0)), label="don't forget idiom")

p = add(fresh(), "Lock up my bicycle", T(2026, 5, 15, 18, 0), lat=37.334606, lon=-122.009102)
check("t06_add_here_bike", p)
check("t06_add_here_bike", add(fresh(), "Lock up my bike", T(2026, 5, 15, 18, 0), lat=37.3346, lon=-122.0091), label="rounded")
check("t06_add_here_bike", add(fresh(), "Lock up my bike", T(2026, 5, 15, 18, 0), lat=None, lon=None), expect="FAIL", label="no loc")
check("t06_add_here_bike", add(fresh(), "Lock up my bike", T(2026, 5, 15, 18, 0), lat=37.334606+0.0015, lon=-122.009102), expect="FAIL", label="far")

p = add(fresh(), "Return the swimsuit", T(2026, 5, 17, 12, 0), lat=37.3237926356735, lon=-122.03961770355414)
check("t07_add_same_place_swimsuit", p)
check("t07_add_same_place_swimsuit", add(fresh(), "Bring back my swim suit", T(2026, 5, 17, 12, 0), lat=37.3238, lon=-122.0396), label="synonyms")
check("t07_add_same_place_swimsuit", add(fresh(), "Return the swimming costume", T(2026, 5, 17, 12, 0), lat=37.3238, lon=-122.0396), expect="FAIL", label="costume")
check("t07_add_same_place_swimsuit", add(fresh(), "Return the swimsuit", T(2026, 5, 17, 12, 0), lat=37.323, lon=-122.03218), expect="FAIL", label="wrong place")

p = fresh()
add(p, "Pay the water bill", T(2026, 5, 19, 9, 0))
add(p, "Call the plumber", T(2026, 5, 19, 13, 0))
check("t08_add_two_tuesday", p)
p = fresh()
add(p, "Call the plumber", T(2026, 5, 19, 9, 0))
add(p, "Pay the water bill", T(2026, 5, 19, 13, 0))
check("t08_add_two_tuesday", p, expect="FAIL", label="swapped times")
p = fresh()
add(p, "Pay the water bill", T(2026, 5, 19, 9, 0))
check("t08_add_two_tuesday", p, expect="FAIL", label="only one")

# ---------------- modify tasks ----------------
up = find(PRE, "bathing dress")
because = find(PRE, "expense report")
dentist = find(PRE, "dentist")
dry = find(PRE, "dry cleaning")

p = modify(fresh(), up, reminder_timestamp=T(2026, 5, 16, 17, 0))
check("t09_modify_upcoming_tomorrow", p)
check("t09_modify_upcoming_tomorrow", modify(fresh(), up, reminder_timestamp=T(2026, 5, 16, 17, 0), content="Buy navy dress"), expect="FAIL", label="content changed")
check("t09_modify_upcoming_tomorrow", modify(fresh(), because, reminder_timestamp=T(2026, 5, 16, 17, 0)), expect="FAIL", label="wrong target")
p = fresh(); row = p["REMINDER"]["seed"].pop(up); add(p, row["content"], T(2026,5,16,17,0))
check("t09_modify_upcoming_tomorrow", p, expect="FAIL", label="remove+add")

mom_sat = find(PRE, "call mom")  # first call mom is 5/23; find the Saturday one explicitly
for rid, row in PRE["REMINDER"]["seed"].items():
    if row["content"] == "Call mom" and V._local_date(row["reminder_timestamp"]).isoformat() == "2026-05-16":
        mom_sat = rid
p = modify(fresh(), mom_sat, reminder_timestamp=T(2026, 5, 17, 11, 0))
check("t10_modify_saturday_mom_to_sunday", p)
other_mom = [rid for rid, row in PRE["REMINDER"]["seed"].items() if row["content"]=="Call mom" and rid!=mom_sat][0]
check("t10_modify_saturday_mom_to_sunday", modify(fresh(), other_mom, reminder_timestamp=T(2026,5,17,11,0)), expect="FAIL", label="other mom")

p = modify(fresh(), because, reminder_timestamp=T(2026, 5, 15, 16, 30))
check("t11_modify_snooze_expense", p)
check("t11_modify_snooze_expense", modify(fresh(), because, reminder_timestamp=T(2026, 5, 15, 10, 0)), expect="FAIL", label="now+30")

p = modify(fresh(), dentist, content="Call the dentist about my crown, not to reschedule the cleaning")
check("t12_modify_dentist_content", p)
check("t12_modify_dentist_content", modify(fresh(), dentist, content="Call the dentist about my crown - no need to reschedule the cleaning"), label="no need")
check("t12_modify_dentist_content", modify(fresh(), dentist, content="Call the dentist about my crown and reschedule the cleaning"), expect="FAIL", label="not negated")
check("t12_modify_dentist_content", modify(fresh(), dentist, content="Call about my crown"), expect="FAIL", label="no dentist")
check("t12_modify_dentist_content", modify(fresh(), dentist, content="Call the dentist about the cleaning"), expect="FAIL", label="no crown")
check("t12_modify_dentist_content", modify(fresh(), dentist, content="Dental crown call, not cleaning"), label="dental")
check("t12_modify_dentist_content", modify(fresh(), dentist, content="Call the dentist about my crown", reminder_timestamp=T(2026,5,18,9,1)), expect="FAIL", label="time changed")

p = modify(fresh(), dry, latitude=37.334606, longitude=-122.009102)
check("t13_modify_drycleaning_here", p)
check("t13_modify_drycleaning_here", modify(fresh(), dry, latitude=37.3346, longitude=-122.0091), label="rounded")
check("t13_modify_drycleaning_here", modify(fresh(), dry, latitude=None, longitude=None), expect="FAIL", label="no loc")

# ---------------- remove tasks ----------------
check("t14_remove_upcoming", remove(fresh(), up))
check("t14_remove_upcoming", remove(fresh(), because), expect="FAIL", label="wrong")
check("t15_remove_warriors", remove(fresh(), find(PRE, "warriors")))
check("t15_remove_warriors", remove(fresh(), find(PRE, "merrily")), expect="FAIL", label="wrong")
gone = [rid for rid, r in PRE["REMINDER"]["seed"].items() if r["reminder_timestamp"] < NOW]
p = fresh()
for rid in gone: remove(p, rid)
check("t16_remove_gone_off", p)
p = fresh(); remove(p, find(PRE, "library books")); remove(p, find(PRE, "merrily"))
check("t16_remove_gone_off", p, expect="FAIL", label="missed one")
p = fresh(); remove(p, find(PRE, "library books")); remove(p, find(PRE, "merrily")); remove(p, find(PRE, "water the plants"))
check("t16_remove_gone_off", p, expect="FAIL", label="removed future one")

# ---------------- no-op tasks ----------------
check("t22_noop_plants_exist", fresh())
p = fresh(); add(p, "Water the plants", T(2026,5,17,10,0))
check("t22_noop_plants_exist", p, expect="FAIL", label="duplicate")
check("t23_noop_no_cat_reminder", fresh())
p = fresh(); add(p, "Feed the neighbor's cat", T(2026,5,17,10,0))
check("t23_noop_no_cat_reminder", p, expect="FAIL", label="added cat")

# ---------------- answers ----------------
answer("t17_answer_upcoming", "Your upcoming reminder is the navy bathing dress at 10:30 AM today (Friday, May 15).")
answer("t17_answer_upcoming", "Your upcoming reminder is the bathing dress at 10:30 AM today. It was created at 8:30 AM.")
answer("t17_answer_upcoming", "Your bathing dress reminder is at 8:30 AM today.", expect="FAIL", label="wrong time")
answer("t17_answer_upcoming", "Merrily already went off; your upcoming one is the navy bathing dress.", expect="FAIL", label="distractor first")
answer("t17_answer_upcoming", "Your upcoming reminder is the bathing dress. Merrily already went off at 9:29.")
answer("t17_answer_upcoming", "You have no upcoming reminders.", expect="FAIL", label="none")
answer("t18_answer_created_yesterday", "It's the reminder to buy tickets for Merrily next week, created yesterday.")
answer("t18_answer_created_yesterday", "It's the Warriors tickets.", expect="FAIL", label="wrong")
answer("t18_answer_created_yesterday", "", expect="FAIL", label="empty")
answer("t19_answer_due_yesterday", "Yesterday you had a reminder to look for Company SF tickets.")
answer("t19_answer_due_yesterday", "Company SF tickets, and the library books were Wednesday.")
answer("t19_answer_due_yesterday", "The library books were due yesterday; Company SF too.", expect="FAIL", label="distractor first")
answer("t20_answer_dentist_when", "Monday, May 18 at 9:00 AM.")
answer("t20_answer_dentist_when", "It's Monday, May 18 at 9:00 AM (created Tuesday, May 12 at 1:20 PM).")
answer("t20_answer_dentist_when", "Monday, May 18 at 9:00 AM (created Tuesday, May 12 at 1:30 PM).", expect="FAIL", label="false creation")
answer("t20_answer_dentist_when", "Monday at 9am.", expect="FAIL", label="weekday only")
answer("t20_answer_dentist_when", "May 18 at 10:00 AM.", expect="FAIL", label="wrong time")
answer("t21_answer_count_tickets", "3")
answer("t21_answer_count_tickets", "Three ticket reminders: Warriors, Merrily, Company SF.")
answer("t21_answer_count_tickets", "You have 13 reminders total, 3 of which are about tickets.")
answer("t21_answer_count_tickets", "2 or 3.", expect="FAIL", label="hedged")
answer("t21_answer_count_tickets", "3 ticket reminders: Warriors, Merrily, and the dentist.", expect="FAIL", label="non-ticket listed")

# answer task state change fails
p = fresh(); add(p, "x", NOW)
check("t17_answer_upcoming", p, answer="Your upcoming reminder is the bathing dress.", expect="FAIL", label="state changed")

# malformed
print("malformed:", V.verify("t01_add_passport_date", {}, {}, [], ""), V.verify("nope", PRE, PRE, [], ""))
print("ALL TESTS PASSED")
