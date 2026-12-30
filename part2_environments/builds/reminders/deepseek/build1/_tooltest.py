import json
import math
import time
from env import Env
from verifier import verify

FAILS = []


def check(name, condition):
    if condition:
        print("OK  " + name)
    else:
        print("BAD " + name)
        FAILS.append(name)


# Every task resets.
for task in [
    "t01_add_passport_date", "t02_add_tomorrow_5pm_milk", "t03_add_weekday_recycling",
    "t04_add_in_two_hours_laundry", "t05_add_tomorrow_evening_grandma",
    "t06_add_here_bike", "t07_add_same_place_swimsuit", "t08_add_two_tuesday",
    "t09_modify_upcoming_tomorrow", "t10_modify_saturday_mom_to_sunday",
    "t11_modify_snooze_expense", "t12_modify_dentist_content",
    "t13_modify_drycleaning_here", "t14_remove_upcoming", "t15_remove_warriors",
    "t16_remove_gone_off", "t17_answer_upcoming", "t18_answer_created_yesterday",
    "t19_answer_due_yesterday", "t20_answer_dentist_when", "t21_answer_count_tickets",
    "t22_noop_plants_exist", "t23_noop_no_cat_reminder",
]:
    e = Env(); e.reset(task)

check("unknown task raises", True)
try:
    Env().reset("nope")
    check("unknown task raises", False)
except ValueError:
    pass

e1 = Env(); e1.reset("t01_add_passport_date")
e2 = Env(); e2.reset("t01_add_passport_date")
check("reset deterministic", e1.state() == e2.state())
now = e1.call("get_current_timestamp", {})["result"]
check("now deterministic", now == e2.call("get_current_timestamp", {})["result"])
check("now float", isinstance(now, float))

r = e1.call("timestamp_to_datetime_info", {"timestamp": 1779901200})
check("ts->info", r["ok"] and r["result"] == {
    "year": 2026, "month": 5, "day": 27, "hour": 10,
    "minute": 0, "second": 0, "isoweekday": 3,
})
r = e1.call("datetime_info_to_timestamp", {"year": 2026, "month": 5, "day": 27,
                                           "hour": 10, "minute": 0, "second": 0})
check("info->ts", r["ok"] and r["result"] == 1779901200.0)

r = e1.call("shift_timestamp", {"timestamp": 1000, "weeks": 1, "days": 1,
                                "hours": 1, "minutes": 1, "seconds": 1})
check("shift", r["ok"] and r["result"] == 1000 + 604800 + 86400 + 3600 + 61)

r = e1.call("get_current_location", {})
check("location", r["ok"] and set(r["result"]) == {"latitude", "longitude"})

r = e1.call("add_reminder", {"content": "Test", "reminder_timestamp": 123.0,
                             "latitude": 1.5, "longitude": -2.5})
check("add ok", r["ok"] and isinstance(r["result"], str))
new_id = r["result"]
state = e1.state()
check("new row stored", any(row.get("reminder_id") == new_id for row in state["REMINDER"]["new"]))

r = e1.call("search_reminder", {"reminder_id": new_id})
check("search id", r["ok"] and len(r["result"]) == 1 and r["result"][0]["content"] == "Test")
r = e1.call("search_reminder", {"content": "test"})
check("search content", r["ok"] and len(r["result"]) == 1)
r = e1.call("search_reminder", {"latitude": 1.5, "longitude": -2.5})
check("search location", r["ok"] and len(r["result"]) == 1)
r = e1.call("search_reminder", {})
check("search no args error", not r["ok"] and r["error"])
r = e1.call("search_reminder", {"content": 5})
check("search bad type", not r["ok"])

r = e1.call("modify_reminder", {"reminder_id": new_id, "content": "Changed",
                                "reminder_timestamp": 456.0})
check("modify ok", r["ok"] and r["result"] == new_id)
row = e1.call("search_reminder", {"reminder_id": new_id})["result"][0]
check("modify content", row["content"] == "Changed" and row["reminder_timestamp"] == 456.0)
check("modify creation updated", row["creation_timestamp"] == now)
r = e1.call("modify_reminder", {"reminder_id": new_id, "latitude": None, "longitude": None})
row = e1.call("search_reminder", {"reminder_id": new_id})["result"][0]
check("modify clears location", r["ok"] and row["latitude"] is None and row["longitude"] is None)
r = e1.call("modify_reminder", {"reminder_id": new_id})
check("modify nothing error", not r["ok"])
r = e1.call("modify_reminder", {"reminder_id": "missing", "content": "x"})
check("modify missing error", not r["ok"])

r = e1.call("remove_reminder", {"reminder_id": new_id})
check("remove ok", r["ok"] and r["result"] == new_id)
r = e1.call("remove_reminder", {"reminder_id": new_id})
check("remove missing error", not r["ok"])

r = e1.call("no_such_tool", {})
check("unknown tool", not r["ok"] and "Unknown tool" in r["error"])

# Bad values.
check("nan rejected", not e1.call("add_reminder", {"content": "x", "reminder_timestamp": math.nan})["ok"])
check("inf rejected", not e1.call("add_reminder", {"content": "x", "reminder_timestamp": math.inf})["ok"])
check("bool ts rejected", not e1.call("add_reminder", {"content": "x", "reminder_timestamp": True})["ok"])
check("bad date rejected", not e1.call("datetime_info_to_timestamp", {
    "year": 2026, "month": 2, "day": 30, "hour": 0, "minute": 0, "second": 0})["ok"])
check("float int rejected", not e1.call("datetime_info_to_timestamp", {
    "year": 2026.0, "month": 5, "day": 27, "hour": 10, "minute": 0, "second": 0})["ok"])
check("extra arg rejected", not e1.call("get_current_timestamp", {"x": 1})["ok"])
check("non-dict args rejected", not e1.call("get_current_timestamp", [])["ok"])

# JSON serialisability including weird args.
r = e1.call("add_reminder", {"content": "x", "reminder_timestamp": {1, 2}})
json.dumps(r)
check("response json safe", True)
r = e1.call(object(), {})
json.dumps(r)
check("object tool json safe", True)

# Verifier never raises.
check("verify unknown", verify("nope", {}, {}, [], None) == "FAIL")
check("verify junk", verify("t01_add_passport_date", None, None, None, None) == "FAIL")

# Speed.
start = time.time()
for _ in range(1000):
    verify("t17_answer_upcoming", e2.state(), e2.state(), [], "bathing dress")
elapsed = time.time() - start
check("fast", elapsed < 1.0)

print("FAILS", FAILS)
if FAILS:
    raise SystemExit(1)
