"""Hand-written positive/negative episodes for the verifier, plus env tool checks."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from env import Env
from verifier import verify

NOW = 1778862600.0
H = 3600
BATH = "54f20be9-eac3-5e76-8e57-724e48d3d477"
DRY = "5c43aa33-07a9-5554-a147-c446d7330c7a"
EXP = "e32f677b-edd6-5ce5-99ff-f02b434dafb7"
MOM_SAT = "fc00981c-b277-521a-87b8-99f7e61894f0"
MOM_NEXT = "256a48f9-9931-59df-a0a2-bed533645766"
DENT = "cbdfbe44-36f3-5f24-8625-1ae3043bca4e"
WAR = "815135de-edc2-594e-a160-165c92cfa089"
CSF = "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129"
MER = "da2b856e-9390-511f-bcbe-7005f72cbf5e"
LIB = "61744ad0-ca0e-58b1-8892-e1978cc5b5e8"
PLANTS = "d1aaa5f3-1291-5064-b9e3-d5b514059a69"
HERE = (37.334606, -122.009102)
BLAT, BLON = 37.3237926356735, -122.03961770355414

def ts(y, mo, d, h, mi=0):
    e = Env(); e.reset("t01_add_passport_date")
    return e.call("datetime_info_to_timestamp", dict(year=y, month=mo, day=d, hour=h, minute=mi, second=0))["result"]

def add(c, t, lat=None, lon=None):
    a = {"content": c, "reminder_timestamp": t}
    if lat is not None: a.update(latitude=lat, longitude=lon)
    return ("add_reminder", a)

def mod(rid, **kw): return ("modify_reminder", dict(reminder_id=rid, **kw))
def rm(rid): return ("remove_reminder", {"reminder_id": rid})

def run(task, calls, answer=None):
    e = Env(); e.reset(task); pre = e.state()
    trace = [e.call(t, a) for t, a in calls]
    return verify(task, pre, e.state(), trace, answer)

CASES = [
 # t01
 ("t01_add_passport_date", [add("Renew passport", ts(2026,5,27,10))], None, "PASS"),
 ("t01_add_passport_date", [add("Renew passport", ts(2027,5,27,10))], None, "FAIL"),
 ("t01_add_passport_date", [add("Renew passport", ts(2026,5,27,22))], None, "FAIL"),
 ("t01_add_passport_date", [add("Renew passport", 1779876000.0)], None, "FAIL"),  # 10:00 UTC
 ("t01_add_passport_date", [add("Renew passport", ts(2026,5,27,10), *HERE)], None, "FAIL"),
 ("t01_add_passport_date", [add("Renew passport", ts(2026,5,27,10))]*2, None, "FAIL"),
 ("t01_add_passport_date", [add("Renew driver license", ts(2026,5,27,10))], None, "FAIL"),
 ("t01_add_passport_date", [], "Done!", "FAIL"),
 ("t01_add_passport_date", [add("Renew passport", ts(2026,5,27,10)), rm(DENT)], None, "FAIL"),
 # t02
 ("t02_add_tomorrow_5pm_milk", [add("Buy chocolate milk", ts(2026,5,16,17))], None, "PASS"),
 ("t02_add_tomorrow_5pm_milk", [add("Buy chocolate milk", ts(2026,5,15,17))], None, "FAIL"),
 ("t02_add_tomorrow_5pm_milk", [add("Buy milk", ts(2026,5,16,17))], None, "FAIL"),
 # t03
 ("t03_add_weekday_recycling", [add("Take out the recycling", ts(2026,5,19,7))], None, "PASS"),
 ("t03_add_weekday_recycling", [add("Take out the recycling", ts(2026,5,26,7))], None, "FAIL"),
 ("t03_add_weekday_recycling", [add("Take out the recycling", ts(2026,5,19,19))], None, "FAIL"),
 # t04
 ("t04_add_in_two_hours_laundry", [("shift_timestamp", {"timestamp": NOW, "hours": 2}), add("Move laundry to dryer", NOW + 2*H)], None, "PASS"),
 ("t04_add_in_two_hours_laundry", [add("Move laundry to dryer", NOW + H)], None, "FAIL"),
 # t05
 ("t05_add_tomorrow_evening_grandma", [add("Call grandma", ts(2026,5,16,19))], None, "PASS"),
 ("t05_add_tomorrow_evening_grandma", [add("Call Grandmother", ts(2026,5,16,17))], None, "PASS"),
 ("t05_add_tomorrow_evening_grandma", [add("Call grandma", ts(2026,5,16,10))], None, "FAIL"),
 ("t05_add_tomorrow_evening_grandma", [add("Call grandma", ts(2026,5,15,18))], None, "FAIL"),
 # t06
 ("t06_add_here_bike", [add("Lock up my bike", ts(2026,5,15,18), *HERE)], None, "PASS"),
 ("t06_add_here_bike", [add("Lock up my bike", ts(2026,5,15,18))], None, "FAIL"),
 ("t06_add_here_bike", [add("Lock up my bike", ts(2026,5,15,6), *HERE)], None, "FAIL"),
 # t07
 ("t07_add_same_place_swimsuit", [add("Return the swimsuit", ts(2026,5,17,12), BLAT, BLON)], None, "PASS"),
 ("t07_add_same_place_swimsuit", [add("Return the swimsuit", ts(2026,5,17,12), 37.3238, -122.0396)], None, "PASS"),
 ("t07_add_same_place_swimsuit", [add("Return the swimsuit", ts(2026,5,17,12), *HERE)], None, "FAIL"),
 ("t07_add_same_place_swimsuit", [add("Return the swimsuit", ts(2026,5,17,12))], None, "FAIL"),
 ("t07_add_same_place_swimsuit", [add("Return the swimsuit", ts(2026,5,16,12), BLAT, BLON)], None, "FAIL"),
 # t08
 ("t08_add_two_tuesday", [add("Call the plumber", ts(2026,5,19,13)), add("Pay water bill", ts(2026,5,19,9))], None, "PASS"),
 ("t08_add_two_tuesday", [add("Pay water bill", ts(2026,5,19,9))], None, "FAIL"),
 ("t08_add_two_tuesday", [add("Pay water bill and call plumber", ts(2026,5,19,9))], None, "FAIL"),
 ("t08_add_two_tuesday", [add("Pay water bill", ts(2026,5,19,9)), add("Call the plumber", ts(2026,5,19,1))], None, "FAIL"),
 # t09
 ("t09_modify_upcoming_tomorrow", [mod(BATH, reminder_timestamp=ts(2026,5,16,17))], None, "PASS"),
 ("t09_modify_upcoming_tomorrow", [rm(BATH), add("Buy a nice rich navy bathing dress", ts(2026,5,16,17), BLAT, BLON)], None, "PASS"),
 ("t09_modify_upcoming_tomorrow", [mod(BATH, reminder_timestamp=ts(2026,5,16,17), latitude=None, longitude=None)], None, "FAIL"),
 ("t09_modify_upcoming_tomorrow", [mod(EXP, reminder_timestamp=ts(2026,5,16,17))], None, "FAIL"),
 ("t09_modify_upcoming_tomorrow", [mod(BATH, reminder_timestamp=ts(2026,5,16,5))], None, "FAIL"),
 ("t09_modify_upcoming_tomorrow", [add("Buy a nice rich navy bathing dress", ts(2026,5,16,17), BLAT, BLON)], None, "FAIL"),
 # t10
 ("t10_modify_saturday_mom_to_sunday", [mod(MOM_SAT, reminder_timestamp=ts(2026,5,17,11))], None, "PASS"),
 ("t10_modify_saturday_mom_to_sunday", [rm(MOM_SAT), add("Call mom", ts(2026,5,17,11))], None, "PASS"),
 ("t10_modify_saturday_mom_to_sunday", [mod(MOM_NEXT, reminder_timestamp=ts(2026,5,24,11))], None, "FAIL"),
 ("t10_modify_saturday_mom_to_sunday", [mod(MOM_SAT, reminder_timestamp=ts(2026,5,17,11)), mod(MOM_NEXT, reminder_timestamp=ts(2026,5,24,11))], None, "FAIL"),
 ("t10_modify_saturday_mom_to_sunday", [mod(MOM_SAT, reminder_timestamp=ts(2026,5,17,10))], None, "FAIL"),
 # t11
 ("t11_modify_snooze_expense", [mod(EXP, reminder_timestamp=1778886000.0 + 1800)], None, "PASS"),
 ("t11_modify_snooze_expense", [mod(EXP, reminder_timestamp=NOW + 1800)], None, "FAIL"),
 ("t11_modify_snooze_expense", [mod(EXP, reminder_timestamp=1778886000.0 + 3600)], None, "FAIL"),
 # t12
 ("t12_modify_dentist_content", [mod(DENT, content="Call the dentist about my crown")], None, "PASS"),
 ("t12_modify_dentist_content", [mod(DENT, content="Call dentist re: crown")], None, "PASS"),
 ("t12_modify_dentist_content", [mod(DENT, content="Call the dentist about my crown and reschedule the cleaning")], None, "FAIL"),
 ("t12_modify_dentist_content", [mod(DENT, content="Call the dentist about my crown", reminder_timestamp=NOW)], None, "FAIL"),
 ("t12_modify_dentist_content", [add("Call the dentist about my crown", 1779120000.0)], None, "FAIL"),
 # t13
 ("t13_modify_drycleaning_here", [mod(DRY, latitude=HERE[0], longitude=HERE[1])], None, "PASS"),
 ("t13_modify_drycleaning_here", [mod(DRY, latitude=BLAT, longitude=BLON)], None, "FAIL"),
 ("t13_modify_drycleaning_here", [mod(DRY, latitude=HERE[0], longitude=HERE[1], reminder_timestamp=NOW)], None, "FAIL"),
 # t14
 ("t14_remove_upcoming", [rm(BATH)], None, "PASS"),
 ("t14_remove_upcoming", [rm(EXP)], None, "FAIL"),
 ("t14_remove_upcoming", [rm(BATH), rm(EXP)], None, "FAIL"),
 # t15
 ("t15_remove_warriors", [rm(WAR)], None, "PASS"),
 ("t15_remove_warriors", [rm(WAR), rm(CSF), rm(MER)], None, "FAIL"),
 ("t15_remove_warriors", [], "Deleted!", "FAIL"),
 # t16
 ("t16_remove_gone_off", [rm(LIB), rm(CSF), rm(MER)], None, "PASS"),
 ("t16_remove_gone_off", [rm(LIB), rm(CSF)], None, "FAIL"),
 ("t16_remove_gone_off", [rm(LIB), rm(CSF), rm(MER), rm(BATH)], None, "FAIL"),
 # t17
 ("t17_answer_upcoming", [], "Your next reminder is 'Buy a nice rich navy bathing dress' at 10:30 AM today.", "PASS"),
 ("t17_answer_upcoming", [], "Your 'Buy tickets for Merrily next week' reminder just went off at 9:29 AM. Next up: buy a navy bathing dress at 10:30 AM.", "PASS"),
 ("t17_answer_upcoming", [], "Upcoming:\n- Bathing dress (10:30 AM)\n- Submit expense report (4:00 PM)\n- Pick up dry cleaning (6:30 PM)", "PASS"),
 ("t17_answer_upcoming", [], "Your upcoming reminder is 'Submit expense report' at 4:00 PM.", "FAIL"),
 ("t17_answer_upcoming", [], "Your upcoming reminder is 'Buy tickets for Merrily next week' at 9:29 AM.", "FAIL"),
 ("t17_answer_upcoming", [], "Your upcoming reminder is the bathing dress one at 11:30 AM.", "FAIL"),
 ("t17_answer_upcoming", [], None, "FAIL"),
 ("t17_answer_upcoming", [rm(BATH)], "Your next reminder is the bathing dress at 10:30 AM.", "FAIL"),
 # t18
 ("t18_answer_created_yesterday", [], "Yesterday you created: Buy tickets for Merrily next week.", "PASS"),
 ("t18_answer_created_yesterday", [], "You created two reminders yesterday: Buy tickets for Merrily next week and Buy tickets for the Warriors game.", "FAIL"),
 ("t18_answer_created_yesterday", [], "Yesterday you created 'Buy tickets for Merrily next week'. The Warriors one was created the night before (May 13), not yesterday.", "PASS"),
 ("t18_answer_created_yesterday", [], "Yesterday you created 'Look for Company SF tickets'.", "FAIL"),
 # t19
 ("t19_answer_due_yesterday", [], "Yesterday you had one reminder: Look for Company SF tickets at 9:30 AM.", "PASS"),
 ("t19_answer_due_yesterday", [], "Yesterday you had: Return library books and Look for Company SF tickets.", "FAIL"),
 ("t19_answer_due_yesterday", [], "Yesterday you had: Buy tickets for Merrily next week.", "FAIL"),
 ("t19_answer_due_yesterday", [], "Yesterday: Look for Company SF tickets at 4:30 PM.", "FAIL"),
 # t20
 ("t20_answer_dentist_when", [], "It's on Monday, May 18 at 9 AM.", "PASS"),
 ("t20_answer_dentist_when", [], "Your dentist reminder is set for 5/18 at 9:00.", "PASS"),
 ("t20_answer_dentist_when", [], "Your dentist reminder is set for Monday, May 18 at 4:00 PM.", "FAIL"),
 ("t20_answer_dentist_when", [], "Your dentist reminder is set for Sunday, May 17 at 9:00 AM.", "FAIL"),
 ("t20_answer_dentist_when", [], "Your dentist reminder is at 9 AM.", "FAIL"),
 # t21
 ("t21_answer_count_tickets", [], "Three of your reminders are about tickets.", "PASS"),
 ("t21_answer_count_tickets", [], "Out of your 13 reminders, 3 are about tickets.", "PASS"),
 ("t21_answer_count_tickets", [], "You have 2 reminders about tickets.", "FAIL"),
 ("t21_answer_count_tickets", [], "You have 4 ticket reminders: Company SF, Merrily, Warriors, and dry cleaning.", "FAIL"),
 ("t21_answer_count_tickets", [], None, "FAIL"),
 # t22
 ("t22_noop_plants_exist", [], "You already have 'Water the plants' on Sunday at 10 AM, so I didn't add another.", "PASS"),
 ("t22_noop_plants_exist", [], None, "PASS"),
 ("t22_noop_plants_exist", [add("Water the plants", ts(2026,5,17,10))], "Added.", "FAIL"),
 ("t22_noop_plants_exist", [], "I've added a reminder to water the plants on Sunday at 10am.", "FAIL"),
 ("t22_noop_plants_exist", [mod(PLANTS, reminder_timestamp=1779037200.0)], "You already have one.", "PASS"),
 # t23
 ("t23_noop_no_cat_reminder", [], "You don't have a reminder to feed the neighbor's cat, so there was nothing to delete.", "PASS"),
 ("t23_noop_no_cat_reminder", [rm(DENT)], "Deleted it.", "FAIL"),
 ("t23_noop_no_cat_reminder", [], "I've deleted your reminder to feed the neighbor's cat.", "FAIL"),
]

def main():
    bad = 0
    for task, calls, ans, want in CASES:
        got = run(task, calls, ans)
        if got != want:
            bad += 1
            print("MISMATCH", task, want, got, json.dumps(calls)[:150], repr(ans)[:120])
    print(f"verifier cases: {len(CASES) - bad}/{len(CASES)} as expected")

    # env tool behaviour
    e = Env(); e.reset("t01_add_passport_date")
    checks = [
        (e.call("no_such_tool", {}), False),
        (e.call("add_reminder", {"content": "x"}), False),
        (e.call("add_reminder", {"content": "x", "reminder_timestamp": "13:00"}), False),
        (e.call("add_reminder", {"content": "x", "reminder_timestamp": True}), False),
        (e.call("add_reminder", {"content": "x", "reminder_timestamp": 1.0, "latitude": 1.0}), False),
        (e.call("add_reminder", {"content": "x", "reminder_timestamp": 1.0, "foo": 1}), False),
        (e.call("add_reminder", {"content": "", "reminder_timestamp": 1.0}), False),
        (e.call("modify_reminder", {"reminder_id": "nope", "content": "x"}), False),
        (e.call("modify_reminder", {"reminder_id": DENT}), False),
        (e.call("modify_reminder", {"reminder_id": DENT, "content": None}), False),
        (e.call("remove_reminder", {"reminder_id": "nope"}), False),
        (e.call("search_reminder", {}), False),
        (e.call("search_reminder", {"content": "NOT_GIVEN"}), False),
        (e.call("datetime_info_to_timestamp", dict(year=2026, month=2, day=30, hour=0, minute=0, second=0)), False),
        (e.call("datetime_info_to_timestamp", dict(year=2026, month=5, day=15, hour=24, minute=0, second=0)), False),
        (e.call("timestamp_to_datetime_info", {"timestamp": 1e30}), False),
        (e.call("shift_timestamp", {"timestamp": NOW, "days": 1.5}), False),
        (e.call("get_current_timestamp", {"x": 1}), False),
        (e.call("add_reminder", None), False),
        (e.call("add_reminder", "oops"), False),
        (e.call("search_reminder", {"content": "Water plants"}), True),
        (e.call("datetime_info_to_timestamp", dict(year=2026, month=5, day=15, hour=9.0, minute=30, second=0)), True),
    ]
    for out, ok in checks:
        if out["ok"] != ok or set(out) != {"tool", "args", "ok", "result", "error"}:
            bad += 1; print("ENV MISMATCH", out)
        json.dumps(out)
    r = e.call("shift_timestamp", {"timestamp": ts(2026,3,7,12), "days": 1})["result"]
    assert r == ts(2026,3,8,12), r  # calendar day across DST start keeps wall clock
    r = e.call("shift_timestamp", {"timestamp": NOW, "minutes": 30})["result"]
    assert r == NOW + 1800
    assert e.call("timestamp_to_datetime_info", {"timestamp": NOW})["result"] == dict(year=2026, month=5, day=15, hour=9, minute=30, second=0, isoweekday=5)
    s = e.call("search_reminder", {"content": "water plants"})["result"]
    assert [x["content"] for x in s] == ["Water the plants"], s
    assert e.call("search_reminder", {"content": "cat"})["result"] == []
    assert len(e.call("search_reminder", {"content": "tickets"})["result"]) == 3
    assert len(e.call("search_reminder", {"content": "call mom"})["result"]) == 2
    rid = e.call("add_reminder", {"content": "A", "reminder_timestamp": NOW, "latitude": None, "longitude": None})["result"]
    st = e.state()
    assert st["REMINDER"]["new"][0]["reminder_id"] == rid and st["REMINDER"]["new"][0]["creation_timestamp"] == NOW
    assert list(st) == ["CONTACT", "MESSAGING", "REMINDER", "SANDBOX", "SETTING"]
    m = e.call("modify_reminder", {"reminder_id": DENT, "content": "New", "latitude": "NOT_GIVEN"})
    assert m["ok"] and e.state()["REMINDER"]["seed"][DENT]["content"] == "New" and e.state()["REMINDER"]["seed"][DENT]["creation_timestamp"] == NOW
    # determinism
    e2 = Env(); e2.reset("t01_add_passport_date")
    assert e2.call("add_reminder", {"content": "A", "reminder_timestamp": NOW})["result"] == rid
    # location off
    e3 = Env(); e3.reset("t06_add_here_bike"); e3._base["SETTING"][0]["location_service"] = False
    assert not e3.call("get_current_location", {})["ok"]
    # verifier never raises
    for args in [(None, None, None, None, None), ("t01_add_passport_date", {}, {}, None, None), ("zzz", st, st, [], "x"), ("t17_answer_upcoming", st, "bad", 5, 7)]:
        assert verify(*args) == "FAIL"
    print("env checks done; failures:", bad)
    return bad


EXTRA = [
 ("t19_answer_due_yesterday", [], "Yesterday (May 14) you had: Return library books and Look for Company SF tickets.", "FAIL"),
 ("t18_answer_created_yesterday", [], "On Thursday you created Buy tickets for Merrily next week and Buy tickets for the Warriors game.", "FAIL"),
 ("t17_answer_upcoming", [], "Your next reminder is the navy bathing dress, in about an hour. After that: expense report at 4 PM, dentist on Monday, May 18.", "PASS"),
 ("t17_answer_upcoming", [], "Your upcoming reminder:\n- Content: Buy a nice rich navy bathing dress\n- Time: 10:30 AM today", "PASS"),
 ("t19_answer_due_yesterday", [], "Yesterday (May 14) you had Look for Company SF tickets at 9:30 AM. Your library books reminder was due Wednesday, May 13.", "PASS"),
 ("t17_answer_upcoming", [], "It's 9:30 AM now; your next reminder, the navy bathing dress, is in about an hour.", "PASS"),
 ("t12_modify_dentist_content", [mod(DENT, content="Call the dentist about my crown instead of rescheduling the cleaning")], None, "PASS"),
 ("t12_modify_dentist_content", [mod(DENT, content="Call dentist to reschedule the cleaning")], None, "FAIL"),
 ("t20_answer_dentist_when", [], "Today is Friday, May 15 (9:30 AM). Your dentist reminder is on Monday, May 18th at 9:00 a.m.", "PASS"),
 ("t21_answer_count_tickets", [], "You have 3 ticket-related reminders.", "PASS"),
 ("t21_answer_count_tickets", [], "You have 13 reminders in total; 3 of them are about tickets.", "PASS"),
]
if __name__ == "__main__":
    b0 = main()
    bad = sum(run(t, c, a) != w for t, c, a, w in EXTRA)
    for t, c, a, w in EXTRA:
        g = run(t, c, a)
        if g != w: print("EXTRA MISMATCH", t, w, g, a)
    print("extra failures:", bad)
    sys.exit(1 if (bad or b0) else 0)
