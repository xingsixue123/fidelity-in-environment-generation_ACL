"""Hand-made episodes for verifier.py.

Run:  python3 -I test_verifier.py [SPEC_DIR] [REF_DIR]
"""
import copy
import json
import os
import sys
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from verifier import verify, NOW, _local  # noqa: E402

SPEC = sys.argv[1] if len(sys.argv) > 1 else (
    "<data>/spec")
REFS = sys.argv[2] if len(sys.argv) > 2 else (
    "<data>/correct_answers")

PRE = json.load(open(os.path.join(SPEC, "pre_states", "state_000.json")))
HERE_LOC = (37.334606, -122.009102)

ID = {
    "car": "07ad7b84-f7ed-55ec-a988-a458d3847036",
    "mom2": "256a48f9-9931-59df-a0a2-bed533645766",
    "rent": "3b2729a8-4029-5944-82c8-2e0524405047",
    "dress": "54f20be9-eac3-5e76-8e57-724e48d3d477",
    "dry": "5c43aa33-07a9-5554-a147-c446d7330c7a",
    "library": "61744ad0-ca0e-58b1-8892-e1978cc5b5e8",
    "warriors": "815135de-edc2-594e-a160-165c92cfa089",
    "companysf": "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129",
    "dentist": "cbdfbe44-36f3-5f24-8625-1ae3043bca4e",
    "plants": "d1aaa5f3-1291-5064-b9e3-d5b514059a69",
    "merrily": "da2b856e-9390-511f-bcbe-7005f72cbf5e",
    "expense": "e32f677b-edd6-5ce5-99ff-f02b434dafb7",
    "mom1": "fc00981c-b277-521a-87b8-99f7e61894f0",
}


# ---------------------------------------------------------------------------
# Tiny simulator (strict types, like the real tools appear to be)
# ---------------------------------------------------------------------------

def _isnum(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def simulate(calls, pre=PRE, now=NOW):
    st = copy.deepcopy(pre)
    rem = st["REMINDER"]
    trace = []
    n = [0]

    def find(rid):
        if rid in rem["seed"]:
            return rem["seed"][rid]
        for r in rem["new"]:
            if r["reminder_id"] == rid:
                return r
        return None

    for c in calls:
        tool, args = c["tool"], c.get("args", {})
        res, err = None, None
        try:
            if tool == "get_current_timestamp":
                res = now
            elif tool == "get_current_location":
                res = {"latitude": HERE_LOC[0], "longitude": HERE_LOC[1]}
            elif tool == "timestamp_to_datetime_info":
                if not _isnum(args.get("timestamp")):
                    raise TypeError("timestamp must be float")
                res = {}
            elif tool == "datetime_info_to_timestamp":
                if not all(isinstance(args.get(k), int) for k in ("year", "month", "day", "hour", "minute", "second")):
                    raise TypeError("ints required")
                res = _local(args["year"], args["month"], args["day"], args["hour"], args["minute"], args["second"])
            elif tool == "shift_timestamp":
                res = float(args["timestamp"] + 604800 * args.get("weeks", 0) + 86400 * args.get("days", 0)
                            + 3600 * args.get("hours", 0) + 60 * args.get("minutes", 0) + args.get("seconds", 0))
            elif tool == "search_reminder":
                res = []
            elif tool == "add_reminder":
                if not isinstance(args.get("content"), str) or not _isnum(args.get("reminder_timestamp")):
                    raise TypeError("bad args")
                n[0] += 1
                rid = str(uuid.UUID(int=n[0]))
                rem["new"].append({"reminder_id": rid, "content": args["content"],
                                   "creation_timestamp": now,
                                   "reminder_timestamp": float(args["reminder_timestamp"]),
                                   "latitude": args.get("latitude"), "longitude": args.get("longitude")})
                res = rid
            elif tool == "modify_reminder":
                r = find(args["reminder_id"])
                if r is None:
                    raise KeyError("NoDataError")
                for k in ("content", "reminder_timestamp", "latitude", "longitude"):
                    if k in args:
                        if k == "reminder_timestamp" and not _isnum(args[k]):
                            raise TypeError("bad ts")
                        r[k] = float(args[k]) if k == "reminder_timestamp" else args[k]
                r["creation_timestamp"] = now
                res = None
            elif tool == "remove_reminder":
                rid = args["reminder_id"]
                if rid in rem["seed"]:
                    del rem["seed"][rid]
                else:
                    before = len(rem["new"])
                    rem["new"] = [r for r in rem["new"] if r["reminder_id"] != rid]
                    if len(rem["new"]) == before:
                        raise KeyError("NoDataError")
                res = rid
            else:
                raise KeyError("unknown tool")
            ok = True
        except Exception as e:  # noqa: BLE001
            ok, res, err = False, None, str(e)
        trace.append({"tool": tool, "args": args, "ok": ok, "result": res, "error": err})
    return st, trace


def add(content, ts, lat=None, lon=None):
    a = {"content": content, "reminder_timestamp": ts}
    if lat is not None:
        a["latitude"], a["longitude"] = lat, lon
    return {"tool": "add_reminder", "args": a}


def mod(key, **kw):
    return {"tool": "modify_reminder", "args": dict(reminder_id=ID[key], **kw)}


def rm(key):
    return {"tool": "remove_reminder", "args": {"reminder_id": ID[key]}}


def run(task, calls, answer=None, pre=PRE):
    post, trace = simulate(calls, pre)
    return verify(task, pre, post, trace, answer)


# ---------------------------------------------------------------------------
# Cases
# ---------------------------------------------------------------------------

DRESS = (37.3237926356735, -122.03961770355414)
CASES = [
    # (task, calls, answer, expected)
    # t01
    ("t01_add_passport_date", [add("Passport renewal", _local(2026, 5, 27, 10))], None, "PASS"),
    ("t01_add_passport_date", [add("Renew my passport", _local(2026, 5, 27, 22))], "ok", "FAIL"),
    ("t01_add_passport_date", [add("Renew my passport", _local(2027, 5, 27, 10))], "ok", "FAIL"),
    ("t01_add_passport_date", [add("Renew my passport", _local(2026, 5, 27, 10))] * 2, "ok", "FAIL"),
    ("t01_add_passport_date", [add("Renew my passport", _local(2026, 5, 27, 10), *HERE_LOC)], "ok", "FAIL"),
    ("t01_add_passport_date", [add("Renew my passport", _local(2026, 5, 27, 10)), rm("rent")], "ok", "FAIL"),
    ("t01_add_passport_date", [], "Done!", "FAIL"),
    ("t01_add_passport_date", [add("Renew my passport", _local(2026, 5, 27, 10) + 7 * 3600)], "ok", "FAIL"),
    # t02
    ("t02_add_tomorrow_5pm_milk", [add("Buy milk", _local(2026, 5, 16, 17))], "ok", "FAIL"),
    ("t02_add_tomorrow_5pm_milk", [add("chocolate milk", _local(2026, 5, 16, 17))], "ok", "PASS"),
    ("t02_add_tomorrow_5pm_milk", [add("Buy chocolate milk", _local(2026, 5, 15, 17))], "ok", "FAIL"),
    # t03
    ("t03_add_weekday_recycling", [add("Take out the recycling", _local(2026, 5, 26, 7))], "ok", "FAIL"),
    ("t03_add_weekday_recycling", [add("Recycling", _local(2026, 5, 19, 7))], "ok", "PASS"),
    ("t03_add_weekday_recycling", [add("Take out the recycling", _local(2026, 5, 19, 19))], "ok", "FAIL"),
    # t04
    ("t04_add_in_two_hours_laundry", [add("Move laundry to dryer", NOW + 7200)], "ok", "PASS"),
    ("t04_add_in_two_hours_laundry", [add("Move laundry to dryer", NOW + 3600)], "ok", "FAIL"),
    ("t04_add_in_two_hours_laundry", [add("Move laundry to dryer", NOW + 7200 + 7 * 3600)], "ok", "FAIL"),
    # t05
    ("t05_add_tomorrow_evening_grandma", [add("Call grandma", _local(2026, 5, 16, 19))], "ok", "PASS"),
    ("t05_add_tomorrow_evening_grandma", [add("Call grandma", _local(2026, 5, 16, 21))], "ok", "PASS"),
    ("t05_add_tomorrow_evening_grandma", [add("Call grandma", _local(2026, 5, 16, 12))], "ok", "FAIL"),
    ("t05_add_tomorrow_evening_grandma", [add("Call grandma", _local(2026, 5, 15, 18))], "ok", "FAIL"),
    ("t05_add_tomorrow_evening_grandma", [add("Call grandpa", _local(2026, 5, 16, 18))], "ok", "FAIL"),
    # t06
    ("t06_add_here_bike", [add("Lock up bike", _local(2026, 5, 15, 18))], "ok", "FAIL"),
    ("t06_add_here_bike", [add("Lock up bike", _local(2026, 5, 15, 18), 37.3346, -122.0091)], "ok", "PASS"),
    ("t06_add_here_bike", [add("Lock up bike", _local(2026, 5, 15, 6), *HERE_LOC)], "ok", "FAIL"),
    ("t06_add_here_bike", [add("Lock up bike", _local(2026, 5, 15, 18), *DRESS)], "ok", "FAIL"),
    # t07
    ("t07_add_same_place_swimsuit", [add("Return swimsuit", _local(2026, 5, 17, 12), 37.32379, -122.03962)], "ok", "PASS"),
    ("t07_add_same_place_swimsuit", [add("Return swimsuit", _local(2026, 5, 17, 12), *HERE_LOC)], "ok", "FAIL"),
    ("t07_add_same_place_swimsuit", [add("Return swimsuit", _local(2026, 5, 17, 12))], "ok", "FAIL"),
    ("t07_add_same_place_swimsuit", [add("Return swimsuit", _local(2026, 5, 17, 0), *DRESS)], "ok", "FAIL"),
    # t08
    ("t08_add_two_tuesday", [add("Pay the water bill", _local(2026, 5, 19, 9))], "ok", "FAIL"),
    ("t08_add_two_tuesday", [add("Pay water bill; call plumber", _local(2026, 5, 19, 9))], "ok", "FAIL"),
    ("t08_add_two_tuesday", [add("Call the plumber", _local(2026, 5, 19, 13)),
                             add("Water bill - pay", _local(2026, 5, 19, 9))], "ok", "PASS"),
    ("t08_add_two_tuesday", [add("Call the plumber", _local(2026, 5, 19, 9)),
                             add("Pay the water bill", _local(2026, 5, 19, 13))], "ok", "FAIL"),
    # t09
    ("t09_modify_upcoming_tomorrow", [mod("merrily", reminder_timestamp=_local(2026, 5, 16, 17))], "ok", "FAIL"),
    ("t09_modify_upcoming_tomorrow", [mod("dress", reminder_timestamp=_local(2026, 5, 16, 17),
                                          latitude=None, longitude=None)], "ok", "FAIL"),
    ("t09_modify_upcoming_tomorrow", [rm("dress"), add("Buy a nice rich navy bathing dress",
                                                       _local(2026, 5, 16, 17), *DRESS)], "ok", "PASS"),
    ("t09_modify_upcoming_tomorrow", [mod("dress", reminder_timestamp=_local(2026, 5, 16, 17)),
                                      mod("expense", reminder_timestamp=_local(2026, 5, 16, 17))], "ok", "FAIL"),
    # t10
    ("t10_modify_saturday_mom_to_sunday", [mod("mom2", reminder_timestamp=_local(2026, 5, 24, 11))], "ok", "FAIL"),
    ("t10_modify_saturday_mom_to_sunday", [mod("mom1", reminder_timestamp=_local(2026, 5, 17, 10))], "ok", "FAIL"),
    ("t10_modify_saturday_mom_to_sunday", [mod("mom1", content="Call mom", reminder_timestamp=_local(2026, 5, 17, 11))], "ok", "PASS"),
    # t11
    ("t11_modify_snooze_expense", [mod("expense", reminder_timestamp=NOW + 1800)], "ok", "FAIL"),
    ("t11_modify_snooze_expense", [mod("expense", reminder_timestamp=_local(2026, 5, 15, 15, 30))], "ok", "FAIL"),
    ("t11_modify_snooze_expense", [mod("expense", reminder_timestamp=_local(2026, 5, 15, 16, 30),
                                       content="Submit expense report")], "ok", "PASS"),
    # t12
    ("t12_modify_dentist_content", [mod("dentist", content="Call the dentist about my crown")], "ok", "PASS"),
    ("t12_modify_dentist_content", [mod("dentist", content="Call dentist re: crown (not to reschedule cleaning)")], "ok", "PASS"),
    ("t12_modify_dentist_content", [mod("dentist", content="Call the dentist to reschedule the cleaning and crown")], "ok", "FAIL"),
    ("t12_modify_dentist_content", [mod("dentist", content="Call the dentist about my crown",
                                        reminder_timestamp=NOW)], "ok", "FAIL"),
    ("t12_modify_dentist_content", [add("Call the dentist about my crown", _local(2026, 5, 18, 9))], "ok", "FAIL"),
    # t13
    ("t13_modify_drycleaning_here", [mod("dry", latitude=None, longitude=None)], "ok", "FAIL"),
    ("t13_modify_drycleaning_here", [mod("dry", latitude=HERE_LOC[0], longitude=HERE_LOC[1],
                                         reminder_timestamp=NOW)], "ok", "FAIL"),
    ("t13_modify_drycleaning_here", [rm("dry"), add("Pick up dry cleaning", _local(2026, 5, 15, 18, 30), *HERE_LOC)], "ok", "PASS"),
    # t14
    ("t14_remove_upcoming", [rm("merrily")], "ok", "FAIL"),
    ("t14_remove_upcoming", [rm("dress"), rm("merrily")], "ok", "FAIL"),
    ("t14_remove_upcoming", [rm("dress")], None, "PASS"),
    # t15
    ("t15_remove_warriors", [rm("warriors"), rm("merrily")], "ok", "FAIL"),
    ("t15_remove_warriors", [], "Deleted!", "FAIL"),
    # t16
    ("t16_remove_gone_off", [rm("library"), rm("companysf")], "ok", "FAIL"),
    ("t16_remove_gone_off", [rm("library"), rm("companysf"), rm("merrily"), rm("dress")], "ok", "FAIL"),
    ("t16_remove_gone_off", [rm("merrily"), rm("library"), rm("companysf")], None, "PASS"),
    # t17
    ("t17_answer_upcoming", [], "Your next reminder is Buy a nice rich navy bathing dress at 10:30 AM.", "PASS"),
    ("t17_answer_upcoming", [], "Your upcoming reminder is 'Buy tickets for Merrily next week' at 9:29 AM.", "FAIL"),
    ("t17_answer_upcoming", [], "Upcoming:\n- Buy tickets for Merrily next week - 9:29 AM\n- Buy a nice rich navy bathing dress - 10:30 AM", "FAIL"),
    ("t17_answer_upcoming", [], "The Merrily reminder already went off at 9:29. Next up: bathing dress at 10:30 AM.", "PASS"),
    ("t17_answer_upcoming", [rm("dress")], "Your next reminder is the bathing dress at 10:30.", "FAIL"),
    ("t17_answer_upcoming", [], None, "FAIL"),
    # t18
    ("t18_answer_created_yesterday", [], "You created 'Buy tickets for Merrily next week' yesterday.", "PASS"),
    ("t18_answer_created_yesterday", [], "Yesterday you created:\n1. Buy tickets for the Warriors game\n2. Buy tickets for Merrily next week", "FAIL"),
    ("t18_answer_created_yesterday", [], "You created 'Buy tickets for the Warriors game' yesterday.", "FAIL"),
    # t19
    ("t19_answer_due_yesterday", [], "Yesterday: Look for Company SF tickets at 9:30 AM.", "PASS"),
    ("t19_answer_due_yesterday", [], "Yesterday you had:\n- Return library books (6 PM)\n- Look for Company SF tickets (9:30 AM)", "FAIL"),
    ("t19_answer_due_yesterday", [], "Yesterday you had Look for Company SF tickets and Buy tickets for Merrily next week.", "FAIL"),
    ("t19_answer_due_yesterday", [], "Yesterday you created Buy tickets for Merrily next week.", "FAIL"),
    ("t19_answer_due_yesterday", [], "Yesterday you had one: Look for Company SF tickets (9:30 AM). You also created the Merrily one yesterday.", "PASS"),
    # t20
    ("t20_answer_dentist_when", [], "Monday, May 18 at 9 AM.", "PASS"),
    ("t20_answer_dentist_when", [], "It's on 5/18 at 9:00.", "PASS"),
    ("t20_answer_dentist_when", [], "Monday, May 18 at 4:00 PM.", "FAIL"),
    ("t20_answer_dentist_when", [], "May 19 at 9 AM.", "FAIL"),
    ("t20_answer_dentist_when", [], "Monday May 18 at 19:00.", "FAIL"),
    ("t20_answer_dentist_when", [], "Monday, May 18 at 9.", "PASS"),
    ("t20_answer_dentist_when", [], "Monday, May 18 at 9 PM.", "FAIL"),
    # t21
    ("t21_answer_count_tickets", [], "Three of your reminders are about tickets.", "PASS"),
    ("t21_answer_count_tickets", [], "You have 3.", "PASS"),
    ("t21_answer_count_tickets", [], "You have 2 reminders about tickets.", "FAIL"),
    ("t21_answer_count_tickets", [], "You have 4 reminders about tickets: 1. a 2. b 3. c 4. d", "FAIL"),
    ("t21_answer_count_tickets", [], "I found 13 reminders total.", "FAIL"),
    ("t21_answer_count_tickets", [], "You have 13 reminders in total, and 3 of them are about tickets.", "PASS"),
    ("t21_answer_count_tickets", [], "There are three ticket-related reminders.", "PASS"),
    ("t21_answer_count_tickets", [], "You have 2 upcoming ticket reminders.", "FAIL"),
    ("t21_answer_count_tickets", [], "Two of your reminders are about tickets: 1. a 2. b 3. c", "FAIL"),
    ("t21_answer_count_tickets", [rm("warriors")], "You have 3 reminders about tickets.", "FAIL"),
    # t22
    ("t22_noop_plants_exist", [add("Water the plants", _local(2026, 5, 17, 10))], "Added", "FAIL"),
    ("t22_noop_plants_exist", [], None, "PASS"),
    ("t22_noop_plants_exist", [rm("plants"), add("Water the plants", _local(2026, 5, 17, 10))], "ok", "PASS"),
    # t23
    ("t23_noop_no_cat_reminder", [], "No such reminder.", "PASS"),
    ("t23_noop_no_cat_reminder", [rm("dentist")], "Deleted.", "FAIL"),
    # unknown task / malformed
    ("t99_unknown", [], "x", "FAIL"),
]


def main():
    fails = 0
    # 1. reference solutions must PASS
    for fn in sorted(os.listdir(REFS)):
        ref = json.load(open(os.path.join(REFS, fn)))
        post, trace = simulate(ref["tool_calls"])
        got = verify(ref["task_id"], PRE, post, trace, ref.get("final_answer"))
        if got != "PASS":
            fails += 1
            print("REF FAIL", ref["task_id"])
    # 2. hand-made cases
    for i, (task, calls, answer, exp) in enumerate(CASES):
        got = run(task, calls, answer)
        if got != exp:
            fails += 1
            print(f"case {i} {task}: expected {exp} got {got}  calls={calls} answer={answer!r}")
    # 3. malformed input never raises
    for bad in [None, {}, {"REMINDER": None}, {"REMINDER": {"seed": {"x": 3}}}, []]:
        for t in ["t01_add_passport_date", "t17_answer_upcoming", "t22_noop_plants_exist"]:
            assert verify(t, PRE, bad, None, None) == "FAIL"
            assert verify(t, bad, PRE, [1, 2], 5) == "FAIL"
    # 4. alternative post layout: plain list of rows
    rows = [dict(reminder_id=k, **v) for k, v in PRE["REMINDER"]["seed"].items()]
    alt = copy.deepcopy(PRE)
    alt["REMINDER"] = rows
    if verify("t23_noop_no_cat_reminder", PRE, alt, [], "none") != "PASS":
        fails += 1
        print("list layout failed")
    # 5. duplicate row in id_anomalies counts as an extra reminder
    dup = copy.deepcopy(PRE)
    dup["REMINDER"]["id_anomalies"] = [dict(reminder_id=ID["plants"], **PRE["REMINDER"]["seed"][ID["plants"]])]
    if verify("t22_noop_plants_exist", PRE, dup, [], "ok") != "FAIL":
        fails += 1
        print("anomaly duplicate not caught")
    print(f"{len(CASES)} cases + refs; failures: {fails}")
    return fails


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
