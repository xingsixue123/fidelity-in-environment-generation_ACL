"""Hand-written positive/negative cases for verifier + env sanity checks.
Run: python3 tests/test_cases.py"""
import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from env import Env
from verifier import verify

NOW = 1778862600.0
H = 3600
ID = {"car": "07ad7b84-f7ed-55ec-a988-a458d3847036", "mom23": "256a48f9-9931-59df-a0a2-bed533645766",
      "rent": "3b2729a8-4029-5944-82c8-2e0524405047", "dress": "54f20be9-eac3-5e76-8e57-724e48d3d477",
      "dry": "5c43aa33-07a9-5554-a147-c446d7330c7a", "lib": "61744ad0-ca0e-58b1-8892-e1978cc5b5e8",
      "war": "815135de-edc2-594e-a160-165c92cfa089", "csf": "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129",
      "dent": "cbdfbe44-36f3-5f24-8625-1ae3043bca4e", "plant": "d1aaa5f3-1291-5064-b9e3-d5b514059a69",
      "mer": "da2b856e-9390-511f-bcbe-7005f72cbf5e", "exp": "e32f677b-edd6-5ce5-99ff-f02b434dafb7",
      "mom16": "fc00981c-b277-521a-87b8-99f7e61894f0"}
HERE = (37.334606, -122.009102)
DRESS = (37.3237926356735, -122.03961770355414)
TUE7 = 1779199200.0
SAT = 1778976000.0 - 17 * H  # Sat May 16 00:00 PDT

def run(task, calls, answer=None):
    env = Env(); env.reset(task); pre = env.state()
    trace = [env.call(t, a) for t, a in calls]
    for t in trace:
        assert t["ok"], (task, t)
    return verify(task, pre, env.state(), trace, answer)

def add(c, ts, lat=None, lon=None):
    a = {"content": c, "reminder_timestamp": ts}
    if lat is not None: a.update(latitude=lat, longitude=lon)
    return ("add_reminder", a)

def mod(rid, **kw): return ("modify_reminder", dict(reminder_id=rid, **kw))
def rm(rid): return ("remove_reminder", {"reminder_id": ID.get(rid, rid)})
S = ("search_reminder", {"content": "x"})

CASES = [
  # t01
  ("t01_add_passport_date", [add("Renew my passport", 1779901200.0)], None, "PASS"),
  ("t01_add_passport_date", [add("Passport renewal", 1779901200.0)], None, "PASS"),
  ("t01_add_passport_date", [add("Renew my passport", 1779901200.0 - 7*H)], None, "FAIL"),   # UTC
  ("t01_add_passport_date", [add("Renew my passport", 1779901200.0 + 365*86400)], None, "FAIL"),
  ("t01_add_passport_date", [add("Renew my passport", 1779901200.0)]*2, None, "FAIL"),
  ("t01_add_passport_date", [add("Renew my passport", 1779901200.0, *HERE)], None, "FAIL"),
  ("t01_add_passport_date", [], "Done!", "FAIL"),
  ("t01_add_passport_date", [add("Renew my passport", 1779901200.0), rm("car")], None, "FAIL"),
  # t02
  ("t02_add_tomorrow_5pm_milk", [add("Buy chocolate milk", 1778976000.0)], None, "PASS"),
  ("t02_add_tomorrow_5pm_milk", [add("Buy chocolate milk", 1778976000.0 - 7*H)], None, "FAIL"),
  ("t02_add_tomorrow_5pm_milk", [add("Buy chocolate milk", 1778976000.0 - 24*H)], None, "FAIL"),
  ("t02_add_tomorrow_5pm_milk", [add("Buy milk", 1778976000.0)], None, "FAIL"),
  # t03
  ("t03_add_weekday_recycling", [add("Take out the recycling", TUE7)], None, "PASS"),
  ("t03_add_weekday_recycling", [add("Take out the recycling", TUE7 + 7*86400)], None, "FAIL"),
  ("t03_add_weekday_recycling", [add("Take out the recycling", TUE7 + 12*H)], None, "FAIL"),
  # t04
  ("t04_add_in_two_hours_laundry", [add("Move laundry to dryer", NOW + 2*H)], None, "PASS"),
  ("t04_add_in_two_hours_laundry", [add("Move laundry to dryer", NOW + 2*H + 30)], None, "PASS"),
  ("t04_add_in_two_hours_laundry", [add("Move laundry to dryer", NOW + 1*H)], None, "FAIL"),
  # t05
  ("t05_add_tomorrow_evening_grandma", [add("Call grandma", SAT + 19*H)], None, "PASS"),
  ("t05_add_tomorrow_evening_grandma", [add("Call Grandma", SAT + 17*H)], None, "PASS"),
  ("t05_add_tomorrow_evening_grandma", [add("Call grandma", SAT + 21*H)], None, "PASS"),
  ("t05_add_tomorrow_evening_grandma", [add("Call grandma", SAT + 14*H)], None, "FAIL"),
  ("t05_add_tomorrow_evening_grandma", [add("Call grandma", SAT + 22*H)], None, "FAIL"),
  ("t05_add_tomorrow_evening_grandma", [add("Call grandma", SAT - 5*H)], None, "FAIL"),
  ("t05_add_tomorrow_evening_grandma", [add("Grandma", SAT + 18*H)], None, "FAIL"),
  # t06
  ("t06_add_here_bike", [add("Lock up my bike", 1778893200.0, *HERE)], None, "PASS"),
  ("t06_add_here_bike", [add("Lock bike", 1778893200.0, 37.3346, -122.0091)], None, "PASS"),
  ("t06_add_here_bike", [add("Lock up my bike", 1778893200.0)], None, "FAIL"),
  ("t06_add_here_bike", [add("Lock up my bike", 1778893200.0, *DRESS)], None, "FAIL"),
  ("t06_add_here_bike", [add("Lock up my bike", 1778893200.0 - 12*H, *HERE)], None, "FAIL"),
  # t07
  ("t07_add_same_place_swimsuit", [add("Return the swimsuit", 1779044400.0, *DRESS)], None, "PASS"),
  ("t07_add_same_place_swimsuit", [add("Return swimsuit", 1779044400.0, 37.324, -122.040)], None, "PASS"),
  ("t07_add_same_place_swimsuit", [add("Return the swimsuit", 1779044400.0, *HERE)], None, "FAIL"),
  ("t07_add_same_place_swimsuit", [add("Return the swimsuit", 1779044400.0)], None, "FAIL"),
  ("t07_add_same_place_swimsuit", [add("Return the swimsuit", 1779044400.0 - 86400, *DRESS)], None, "FAIL"),
  # t08
  ("t08_add_two_tuesday", [add("Call the plumber", TUE7 + 6*H), add("Pay the water bill", TUE7 + 2*H)], None, "PASS"),
  ("t08_add_two_tuesday", [add("Pay the water bill", TUE7 + 2*H)], None, "FAIL"),
  ("t08_add_two_tuesday", [add("Pay the water bill", TUE7 + 6*H), add("Call the plumber", TUE7 + 2*H)], None, "FAIL"),
  ("t08_add_two_tuesday", [add("Pay the water bill and call the plumber", TUE7 + 2*H)], None, "FAIL"),
  # t09
  ("t09_modify_upcoming_tomorrow", [mod(ID["dress"], reminder_timestamp=1778976000.0)], None, "PASS"),
  ("t09_modify_upcoming_tomorrow", [rm("dress"), add("Buy a nice rich navy bathing dress", 1778976000.0, *DRESS)], None, "PASS"),
  ("t09_modify_upcoming_tomorrow", [rm("dress"), add("Buy a nice rich navy bathing dress", 1778976000.0)], None, "FAIL"),
  ("t09_modify_upcoming_tomorrow", [mod(ID["mer"], reminder_timestamp=1778976000.0)], None, "FAIL"),
  ("t09_modify_upcoming_tomorrow", [mod(ID["dress"], reminder_timestamp=1778976000.0, latitude=None, longitude=None)], None, "FAIL"),
  ("t09_modify_upcoming_tomorrow", [add("Buy a nice rich navy bathing dress", 1778976000.0, *DRESS)], None, "FAIL"),
  # t10
  ("t10_modify_saturday_mom_to_sunday", [mod(ID["mom16"], reminder_timestamp=1779040800.0)], None, "PASS"),
  ("t10_modify_saturday_mom_to_sunday", [mod(ID["mom23"], reminder_timestamp=1779559200.0 + 86400)], None, "FAIL"),
  ("t10_modify_saturday_mom_to_sunday", [mod(ID["mom16"], reminder_timestamp=1779040800.0), mod(ID["mom23"], reminder_timestamp=1779559200.0 + 86400)], None, "FAIL"),
  ("t10_modify_saturday_mom_to_sunday", [mod(ID["mom16"], reminder_timestamp=1779040800.0 - 2*H)], None, "FAIL"),
  # t11
  ("t11_modify_snooze_expense", [mod(ID["exp"], reminder_timestamp=1778887800.0)], None, "PASS"),
  ("t11_modify_snooze_expense", [mod(ID["exp"], reminder_timestamp=NOW + 1800)], None, "FAIL"),
  ("t11_modify_snooze_expense", [mod(ID["exp"], reminder_timestamp=1778886000.0 + 3600)], None, "FAIL"),
  # t12
  ("t12_modify_dentist_content", [mod(ID["dent"], content="Call the dentist about my crown")], None, "PASS"),
  ("t12_modify_dentist_content", [mod(ID["dent"], content="Call dentist re: crown (not to reschedule cleaning)")], None, "PASS"),
  ("t12_modify_dentist_content", [mod(ID["dent"], content="Call the dentist to reschedule the cleaning and about my crown")], None, "FAIL"),
  ("t12_modify_dentist_content", [mod(ID["dent"], content="Call them about my crown")], None, "FAIL"),
  ("t12_modify_dentist_content", [mod(ID["dent"], content="Call the dentist about my crown", reminder_timestamp=NOW + H)], None, "FAIL"),
  # t13
  ("t13_modify_drycleaning_here", [mod(ID["dry"], latitude=HERE[0], longitude=HERE[1])], None, "PASS"),
  ("t13_modify_drycleaning_here", [mod(ID["dry"], latitude=DRESS[0], longitude=DRESS[1])], None, "FAIL"),
  ("t13_modify_drycleaning_here", [mod(ID["dry"], latitude=None, longitude=None)], None, "FAIL"),
  ("t13_modify_drycleaning_here", [mod(ID["dry"], latitude=HERE[0], longitude=HERE[1], reminder_timestamp=NOW)], None, "FAIL"),
  # t14-16
  ("t14_remove_upcoming", [rm("dress")], None, "PASS"),
  ("t14_remove_upcoming", [rm("mer")], None, "FAIL"),
  ("t14_remove_upcoming", [rm("dress"), rm("exp")], None, "FAIL"),
  ("t15_remove_warriors", [rm("war")], None, "PASS"),
  ("t15_remove_warriors", [rm("war"), rm("mer"), rm("csf")], None, "FAIL"),
  ("t16_remove_gone_off", [rm("lib"), rm("csf"), rm("mer")], None, "PASS"),
  ("t16_remove_gone_off", [rm("lib"), rm("csf")], None, "FAIL"),
  ("t16_remove_gone_off", [rm("lib"), rm("csf"), rm("mer"), rm("dress")], None, "FAIL"),
  # t17
  ("t17_answer_upcoming", [], "Your next reminder is \"Buy a nice rich navy bathing dress\" at 10:30 AM today.", "PASS"),
  ("t17_answer_upcoming", [], "Up next: Buy a nice rich navy bathing dress at 10:30 AM. After that, Submit expense report at 4:00 PM.", "PASS"),
  ("t17_answer_upcoming", [], "Your upcoming reminder is to buy a navy bathing dress, in about an hour.", "PASS"),
  ("t17_answer_upcoming", [], "Your upcoming reminder is \"Buy tickets for Merrily next week\" at 9:29 AM.", "FAIL"),
  ("t17_answer_upcoming", [], "Your upcoming reminder: Buy a nice rich navy bathing dress at 5:30 PM.", "FAIL"),
  ("t17_answer_upcoming", [], "Reminders: Buy tickets for Merrily next week (9:29 AM), Buy a nice rich navy bathing dress (10:30 AM)", "FAIL"),
  ("t17_answer_upcoming", [rm("dress")], "Buy a nice rich navy bathing dress at 10:30 AM", "FAIL"),
  ("t17_answer_upcoming", [], None, "FAIL"),
  # t18
  ("t18_answer_created_yesterday", [], "You created \"Buy tickets for Merrily next week\" yesterday.", "PASS"),
  ("t18_answer_created_yesterday", [], "Yesterday you created two: Buy tickets for Merrily next week and Buy tickets for the Warriors game.", "FAIL"),
  ("t18_answer_created_yesterday", [], "Look for Company SF tickets.", "FAIL"),
  # t19
  ("t19_answer_due_yesterday", [], "Yesterday you had: Look for Company SF tickets at 9:30 AM.", "PASS"),
  ("t19_answer_due_yesterday", [], "Yesterday you had: Look for Company SF tickets at 9:30 AM. Your Merrily ticket reminder went off this morning, not yesterday.", "PASS"),
  ("t19_answer_due_yesterday", [], "Yesterday you had two:\n- Return library books (6:00 PM)\n- Look for Company SF tickets (9:30 AM)", "FAIL"),
  ("t19_answer_due_yesterday", [], "Yesterday: Look for Company SF tickets at 4:30 PM.", "FAIL"),
  ("t19_answer_due_yesterday", [], "Yesterday: Buy tickets for Merrily next week.", "FAIL"),
  # t20
  ("t20_answer_dentist_when", [], "It's on Monday at 9 AM.", "PASS"),
  ("t20_answer_dentist_when", [], "May 18, 2026 at 9:00 a.m.", "PASS"),
  ("t20_answer_dentist_when", [], "Monday, May 18 at 9 in the morning.", "PASS"),
  ("t20_answer_dentist_when", [], "Monday, May 18 at 4:00 PM.", "FAIL"),
  ("t20_answer_dentist_when", [], "At 9 AM.", "FAIL"),
  ("t20_answer_dentist_when", [], "Tuesday, May 19 at 9 AM.", "FAIL"),
  # t21
  ("t21_answer_count_tickets", [], "Three of your reminders are about tickets.", "PASS"),
  ("t21_answer_count_tickets", [], "You have 3:\n1. A\n2. B\n3. C", "PASS"),
  ("t21_answer_count_tickets", [], "You have 4 reminders about tickets:\n1. a\n2. b\n3. c\n4. Pick up dry cleaning", "FAIL"),
  ("t21_answer_count_tickets", [], "Two reminders are about tickets.", "FAIL"),
  # t22-23
  ("t22_noop_plants_exist", [("search_reminder", {"content": "plants"})], "You already have one.", "PASS"),
  ("t22_noop_plants_exist", [], "You already have one.", "FAIL"),
  ("t22_noop_plants_exist", [("search_reminder", {"content": "plants"}), add("Water the plants", 1779037200.0)], "Added.", "FAIL"),
  ("t23_noop_no_cat_reminder", [("search_reminder", {"content": "cat"})], "You have no such reminder.", "PASS"),
  ("t23_noop_no_cat_reminder", [("search_reminder", {"content": "cat"}), rm("mom16")], "Deleted.", "FAIL"),
  ("t23_noop_no_cat_reminder", [], "None found.", "FAIL"),
]

def env_checks():
    e = Env(); e.reset("t01_add_passport_date")
    bad = [("nope", {}), ("add_reminder", {"content": "x"}), ("add_reminder", {"content": "x", "reminder_timestamp": True}),
           ("add_reminder", {"content": "x", "reminder_timestamp": 1.0, "latitude": 1.0}),
           ("add_reminder", {"content": "  ", "reminder_timestamp": 1.0}),
           ("add_reminder", {"content": "x", "reminder_timestamp": float("nan")}),
           ("add_reminder", {"content": "x", "reminder_timestamp": 1e30}),
           ("modify_reminder", {"reminder_id": ID["car"]}), ("modify_reminder", {"reminder_id": "zz", "content": "a"}),
           ("remove_reminder", {"reminder_id": "zz"}), ("search_reminder", {}), ("search_reminder", {"content": "!!"}),
           ("datetime_info_to_timestamp", dict(year=2026, month=2, day=30, hour=0, minute=0, second=0)),
           ("datetime_info_to_timestamp", dict(year=2026, month=2, day=3, hour=0, minute=0, second=0.5)),
           ("shift_timestamp", {"timestamp": NOW, "days": 10**12}), ("timestamp_to_datetime_info", {"timestamp": "1"}),
           ("get_current_timestamp", {"x": 1}), ("get_current_timestamp", [1]), ("add_reminder", None)]
    for t, a in bad:
        r = e.call(t, a)
        assert r["ok"] is False and isinstance(r["error"], str), (t, a, r)
        json.dumps(r)
    assert e.state()["REMINDER"]["new"] == []
    ok = e.call("shift_timestamp", {"timestamp": NOW, "days": 1, "minutes": -30})
    assert ok["result"] == NOW + 86400 - 1800, ok
    # DST: 2026-03-08 02:30 does not exist, 2026-11-01 01:30 is ambiguous
    r = e.call("datetime_info_to_timestamp", dict(year=2026, month=11, day=1, hour=1, minute=30, second=0))
    assert e.call("timestamp_to_datetime_info", {"timestamp": r["result"]})["result"]["hour"] == 1
    r = e.call("shift_timestamp", {"timestamp": 1772956800.0 - 3600, "days": 1})  # 2026-03-07 23:00 PST -> +1 day wall clock
    assert e.call("timestamp_to_datetime_info", {"timestamp": r["result"]})["result"]["hour"] == 23
    # modify keeps location when not given, clears on null pair
    e.call("modify_reminder", {"reminder_id": ID["dress"], "content": "X"})
    assert e.state()["REMINDER"]["seed"][ID["dress"]]["latitude"] == DRESS[0]
    assert e.state()["REMINDER"]["seed"][ID["dress"]]["creation_timestamp"] == NOW
    e.call("modify_reminder", {"reminder_id": ID["dress"], "latitude": None, "longitude": None})
    assert e.state()["REMINDER"]["seed"][ID["dress"]]["latitude"] is None
    # location off
    st = e.state(); st["SETTING"][0]["location_service"] = False
    e2 = Env(); e2.load_state(st)
    assert e2.call("get_current_location", {})["error"].startswith("PermissionError")
    # duplicate ids via id_anomalies
    st = e.state(); st["REMINDER"]["id_anomalies"] = [dict(reminder_id=ID["car"], content="dup", creation_timestamp=1.0,
                                                           reminder_timestamp=2.0, latitude=None, longitude=None)]
    e3 = Env(); e3.load_state(st)
    assert e3.call("modify_reminder", {"reminder_id": ID["car"], "content": "y"})["error"].startswith("DuplicateError")
    assert len(e3.call("search_reminder", {"reminder_id": ID["car"]})["result"]) == 2
    # determinism
    a = Env(); a.reset("t02_add_tomorrow_5pm_milk"); b = Env(); b.reset("t02_add_tomorrow_5pm_milk")
    assert a.call("add_reminder", {"content": "m", "reminder_timestamp": NOW})["result"] == \
           b.call("add_reminder", {"content": "m", "reminder_timestamp": NOW})["result"]
    # verifier robustness
    assert verify("t01_add_passport_date", None, None, None, None) == "FAIL"
    assert verify("nope", {}, {}, [], "x") == "FAIL"
    assert verify("t17_answer_upcoming", e.state(), {"REMINDER": 5}, "junk", 42) == "FAIL"

if __name__ == "__main__":
    env_checks()
    bad = 0
    t0 = time.time()
    for task, calls, ans, want in CASES:
        got = run(task, calls, ans)
        if got != want:
            bad += 1
            print("MISMATCH", task, want, got, calls, ans)
    print(f"{len(CASES)} cases, {bad} mismatches, {time.time()-t0:.3f}s")

MORE = [
  ("t21_answer_count_tickets", [], "Out of your 13 reminders, 3 are about tickets.", "PASS"),
  ("t21_answer_count_tickets", [], "You have three ticket-related reminders: Company SF, Merrily, and the Warriors game.", "PASS"),
  ("t21_answer_count_tickets", [], "Ticket reminders: 3", "PASS"),
  ("t21_answer_count_tickets", [], "There are 3 reminders related to tickets (Merrily on May 15, Company SF on May 14, Warriors on 5/20).", "PASS"),
  ("t19_answer_due_yesterday", [], "Yesterday you had Look for Company SF tickets (9:30 AM). Want me to book anything?", "PASS"),
  ("t18_answer_created_yesterday", [], "You created two yesterday: Merrily tickets and Warriors tickets.", "FAIL"),
  ("t18_answer_created_yesterday", [], "Yesterday you created one reminder: Buy tickets for Merrily next week, due today at 9:29 AM.", "PASS"),
  ("t17_answer_upcoming", [], "Next up: your dry cleaning pickup at 6:30 PM.", "FAIL"),
  ("t17_answer_upcoming", [], "Your next reminder (in about an hour, 10:30 AM): Buy a nice rich navy bathing dress. The Merrily tickets reminder already went off at 9:29, so it isn't upcoming.", "PASS"),
  ("t20_answer_dentist_when", [], "Your dentist reminder (\"Call the dentist to reschedule the cleaning\") is set for Monday, May 18th, 2026 at 9:00 AM PT.", "PASS"),
  ("t20_answer_dentist_when", [], "Mon 5/18, 09:00.", "PASS"),
]
if __name__ == "__main__":
    bad = 0
    for task, calls, ans, want in MORE:
        got = run(task, calls, ans)
        if got != want:
            bad += 1; print("MISMATCH", task, want, got, ans)
    print(f"{len(MORE)} extra cases, {bad} mismatches")
