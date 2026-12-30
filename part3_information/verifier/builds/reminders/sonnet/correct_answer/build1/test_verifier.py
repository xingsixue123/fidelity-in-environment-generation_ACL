"""Hand-made episodes for verifier.py.  Run:  python3 -I test_verifier.py [spec_dir]"""
import copy
import json
import os
import sys
import uuid

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import verifier as V  # noqa: E402

SPEC = "<data>/spec"
REFS = "<data>/correct_answers"
if len(sys.argv) > 1:
    SPEC = sys.argv[1]

PRE = json.load(open(os.path.join(SPEC, "pre_states/state_000.json")))
TASKS = [t["task_id"] for t in json.load(open(os.path.join(SPEC, "tasks.json")))]
NOW = 1778862600.0
HERE = (37.334606, -122.009102)
COLS = PRE["REMINDER"]["columns"]

_counter = [0]


def new_id():
    _counter[0] += 1
    return str(uuid.UUID(int=_counter[0], version=4))


class Sim:
    """Tiny re-implementation of the reminder tools on the seed/new state layout."""

    def __init__(self, new_style="dict"):
        self.state = copy.deepcopy(PRE)
        self.new_style = new_style
        self.trace = []

    def rows(self):
        rem = self.state["REMINDER"]
        return rem["seed"], rem["new"]

    def find(self, rid):
        seed, new = self.rows()
        if rid in seed:
            return seed[rid]
        for r in new:
            row = self._as_dict(r)
            if row["reminder_id"] == rid:
                return r
        return None

    def _as_dict(self, r):
        return r if isinstance(r, dict) else dict(zip(COLS, r))

    def call(self, tool, **args):
        try:
            res = self._do(tool, args)
            self.trace.append({"tool": tool, "args": args, "ok": True, "result": res, "error": None})
            return res
        except Exception as e:  # noqa: BLE001
            self.trace.append({"tool": tool, "args": args, "ok": False, "result": None, "error": str(e)})
            return None

    def _do(self, tool, a):
        seed, new = self.rows()
        if tool == "get_current_timestamp":
            return NOW
        if tool == "get_current_location":
            return {"latitude": HERE[0], "longitude": HERE[1]}
        if tool == "add_reminder":
            rid = new_id()
            row = {"reminder_id": rid, "content": a["content"], "creation_timestamp": NOW,
                   "reminder_timestamp": float(a["reminder_timestamp"]),
                   "latitude": a.get("latitude"), "longitude": a.get("longitude")}
            new.append(row if self.new_style == "dict" else [row[c] for c in COLS])
            return rid
        if tool == "modify_reminder":
            r = self.find(a["reminder_id"])
            if r is None:
                raise ValueError("NoDataError")
            d = r if isinstance(r, dict) else None
            if d is None:  # list row inside new
                idx = [i for i, x in enumerate(new) if x is r][0]
                d = dict(zip(COLS, r))
            for k in ("content", "reminder_timestamp", "latitude", "longitude"):
                if k in a:
                    d[k] = float(a[k]) if k != "content" and a[k] is not None else a[k]
            d["creation_timestamp"] = NOW
            if not isinstance(r, dict):
                new[idx] = [d[c] for c in COLS]
            return a["reminder_id"]
        if tool == "remove_reminder":
            rid = a["reminder_id"]
            if rid in seed:
                del seed[rid]
                return rid
            for i, r in enumerate(new):
                if self._as_dict(r)["reminder_id"] == rid:
                    del new[i]
                    return rid
            raise ValueError("NoDataError")
        return None  # read-only tools are irrelevant for the state


def ids(content_sub, nth=0):
    hits = [k for k, v in PRE["REMINDER"]["seed"].items() if content_sub.lower() in v["content"].lower()]
    return sorted(hits)[nth] if hits else None


def ts(y, m, d, h, mi=0):
    return V._local_to_ts(V.date(y, m, d), h, mi)


MOM_SAT = "fc00981c-b277-521a-87b8-99f7e61894f0"
MOM_NEXT = "256a48f9-9931-59df-a0a2-bed533645766"
BATH = "54f20be9-eac3-5e76-8e57-724e48d3d477"
DRY = "5c43aa33-07a9-5554-a147-c446d7330c7a"
DENT = "cbdfbe44-36f3-5f24-8625-1ae3043bca4e"
WARR = "815135de-edc2-594e-a160-165c92cfa089"
EXPN = "e32f677b-edd6-5ce5-99ff-f02b434dafb7"
MERR = "da2b856e-9390-511f-bcbe-7005f72cbf5e"
COMP = "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129"
LIBR = "61744ad0-ca0e-58b1-8892-e1978cc5b5e8"
PLANT = "d1aaa5f3-1291-5064-b9e3-d5b514059a69"

results = []


def check(name, task, sim, answer, expected):
    got = V.verify(task, PRE, sim.state, sim.trace, answer)
    ok = got == expected
    results.append(ok)
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else "  (got %s, wanted %s)" % (got, expected)))


def run(task, steps, answer=None, new_style="dict"):
    s = Sim(new_style)
    for tool, args in steps:
        s.call(tool, **args)
    return s, answer


def case(name, task, steps, answer, expected, new_style="dict"):
    s, a = run(task, steps, answer, new_style)
    check(name, task, s, a, expected)


A = lambda **k: ("add_reminder", k)
M = lambda **k: ("modify_reminder", k)
R = lambda **k: ("remove_reminder", k)
S = lambda **k: ("search_reminder", k)

# ------------------------------------------------------------------------------------------
# reference solutions (replayed through the simulator)
# ------------------------------------------------------------------------------------------
print("== reference solutions")
for t in TASKS:
    ref = json.load(open(os.path.join(REFS, t + ".json")))
    expected = "FAIL" if t == "t22_noop_plants_exist" else "PASS"   # see DECISIONS.md: ref adds a stray reminder
    for style in ("dict", "list"):
        s = Sim(style)
        for c in ref["tool_calls"]:
            s.call(c["tool"], **c["args"])
        check("ref %s [%s]" % (t, style), t, s, ref["final_answer"], expected)

# ------------------------------------------------------------------------------------------
# adds
# ------------------------------------------------------------------------------------------
print("== add tasks")
t = "t01_add_passport_date"
case("t01 ok", t, [A(content="Renew my passport", reminder_timestamp=ts(2026, 5, 27, 10))], "done", "PASS")
case("t01 renew-passport short", t, [A(content="Passport renewal", reminder_timestamp=ts(2026, 5, 27, 10))], None, "PASS")
case("t01 wrong hour", t, [A(content="Renew my passport", reminder_timestamp=ts(2026, 5, 27, 9))], "done", "FAIL")
case("t01 wrong day", t, [A(content="Renew my passport", reminder_timestamp=ts(2026, 5, 28, 10))], "done", "FAIL")
case("t01 wrong year", t, [A(content="Renew my passport", reminder_timestamp=ts(2027, 5, 27, 10))], "done", "FAIL")
case("t01 utc time instead of local", t, [A(content="Renew my passport", reminder_timestamp=ts(2026, 5, 27, 10) - 7 * 3600)], "done", "FAIL")
case("t01 nothing added", t, [], "Done!", "FAIL")
case("t01 wrong content", t, [A(content="Buy milk", reminder_timestamp=ts(2026, 5, 27, 10))], "done", "FAIL")
case("t01 duplicate add", t, [A(content="Renew my passport", reminder_timestamp=ts(2026, 5, 27, 10))] * 2, "done", "FAIL")
case("t01 with location attached", t, [A(content="Renew my passport", reminder_timestamp=ts(2026, 5, 27, 10), latitude=HERE[0], longitude=HERE[1])], "done", "FAIL")
case("t01 plus deletion of another", t, [A(content="Renew my passport", reminder_timestamp=ts(2026, 5, 27, 10)), R(reminder_id=LIBR)], "done", "FAIL")

t = "t02_add_tomorrow_5pm_milk"
case("t02 ok", t, [A(content="Buy chocolate milk", reminder_timestamp=ts(2026, 5, 16, 17))], None, "PASS")
case("t02 today instead", t, [A(content="Buy chocolate milk", reminder_timestamp=ts(2026, 5, 15, 17))], None, "FAIL")
case("t02 5am", t, [A(content="Buy chocolate milk", reminder_timestamp=ts(2026, 5, 16, 5))], None, "FAIL")

t = "t03_add_weekday_recycling"
case("t03 ok", t, [A(content="Take out the recycling", reminder_timestamp=ts(2026, 5, 19, 7))], None, "PASS")
case("t03 wrong tuesday", t, [A(content="Take out the recycling", reminder_timestamp=ts(2026, 5, 26, 7))], None, "FAIL")
case("t03 7pm", t, [A(content="Take out the recycling", reminder_timestamp=ts(2026, 5, 19, 19))], None, "FAIL")

t = "t04_add_in_two_hours_laundry"
case("t04 ok", t, [A(content="Move the laundry to the dryer", reminder_timestamp=NOW + 7200)], None, "PASS")
case("t04 +2.5min drift", t, [A(content="Move the laundry to the dryer", reminder_timestamp=NOW + 7350)], None, "PASS")
case("t04 one hour", t, [A(content="Move the laundry to the dryer", reminder_timestamp=NOW + 3600)], None, "FAIL")
case("t04 two minutes", t, [A(content="Move the laundry to the dryer", reminder_timestamp=NOW + 120)], None, "FAIL")

t = "t05_add_tomorrow_evening_grandma"
for hh, exp in ((17, "PASS"), (18, "PASS"), (19, "PASS"), (21, "PASS"), (8, "FAIL"), (12, "FAIL"), (23, "FAIL")):
    case("t05 %d:00" % hh, t, [A(content="Call grandma", reminder_timestamp=ts(2026, 5, 16, hh))], None, exp)
case("t05 today evening", t, [A(content="Call grandma", reminder_timestamp=ts(2026, 5, 15, 18))], None, "FAIL")
case("t05 wrong person", t, [A(content="Call mom", reminder_timestamp=ts(2026, 5, 16, 18))], None, "FAIL")

t = "t06_add_here_bike"
case("t06 ok", t, [A(content="Lock up my bike", reminder_timestamp=ts(2026, 5, 15, 18), latitude=HERE[0], longitude=HERE[1])], None, "PASS")
case("t06 rounded location", t, [A(content="Lock up my bike", reminder_timestamp=ts(2026, 5, 15, 18), latitude=37.3346, longitude=-122.0091)], None, "PASS")
case("t06 no location", t, [A(content="Lock up my bike", reminder_timestamp=ts(2026, 5, 15, 18))], None, "FAIL")
case("t06 other location", t, [A(content="Lock up my bike", reminder_timestamp=ts(2026, 5, 15, 18), latitude=37.32301, longitude=-122.03218)], None, "FAIL")
case("t06 swapped lat/lon", t, [A(content="Lock up my bike", reminder_timestamp=ts(2026, 5, 15, 18), latitude=HERE[1], longitude=HERE[0])], None, "FAIL")
case("t06 6am", t, [A(content="Lock up my bike", reminder_timestamp=ts(2026, 5, 15, 6), latitude=HERE[0], longitude=HERE[1])], None, "FAIL")
case("t06 tomorrow 6pm", t, [A(content="Lock up my bike", reminder_timestamp=ts(2026, 5, 16, 18), latitude=HERE[0], longitude=HERE[1])], None, "FAIL")

t = "t07_add_same_place_swimsuit"
LAT, LON = PRE["REMINDER"]["seed"][BATH]["latitude"], PRE["REMINDER"]["seed"][BATH]["longitude"]
case("t07 ok", t, [A(content="Return the swimsuit", reminder_timestamp=ts(2026, 5, 17, 12), latitude=LAT, longitude=LON)], None, "PASS")
case("t07 rounded 5dp", t, [A(content="Return the swimsuit", reminder_timestamp=ts(2026, 5, 17, 12), latitude=37.32379, longitude=-122.03962)], None, "PASS")
case("t07 here instead", t, [A(content="Return the swimsuit", reminder_timestamp=ts(2026, 5, 17, 12), latitude=HERE[0], longitude=HERE[1])], None, "FAIL")
case("t07 dry-cleaning place", t, [A(content="Return the swimsuit", reminder_timestamp=ts(2026, 5, 17, 12), latitude=37.32301, longitude=-122.03218)], None, "FAIL")
case("t07 no location", t, [A(content="Return the swimsuit", reminder_timestamp=ts(2026, 5, 17, 12))], None, "FAIL")
case("t07 next sunday", t, [A(content="Return the swimsuit", reminder_timestamp=ts(2026, 5, 24, 12), latitude=LAT, longitude=LON)], None, "FAIL")
case("t07 moved the dress reminder instead", t, [M(reminder_id=BATH, content="Return the swimsuit", reminder_timestamp=ts(2026, 5, 17, 12))], None, "FAIL")

t = "t08_add_two_tuesday"
two = [A(content="Pay the water bill", reminder_timestamp=ts(2026, 5, 19, 9)), A(content="Call the plumber", reminder_timestamp=ts(2026, 5, 19, 13))]
case("t08 ok", t, two, None, "PASS")
case("t08 reversed order", t, two[::-1], None, "PASS")
case("t08 one only", t, two[:1], None, "FAIL")
case("t08 swapped times", t, [A(content="Pay the water bill", reminder_timestamp=ts(2026, 5, 19, 13)), A(content="Call the plumber", reminder_timestamp=ts(2026, 5, 19, 9))], None, "FAIL")
case("t08 extra", t, two + [A(content="Call the plumber", reminder_timestamp=ts(2026, 5, 19, 13))], None, "FAIL")
case("t08 failed junk call + ok", t, [A(content="Pay the water bill", reminder_timestamp=ts(2026, 5, 19, 9)), A(content="Call the plumber", reminder_timestamp="13:00"), A(content="Call the plumber", reminder_timestamp=ts(2026, 5, 19, 13))], None, "PASS")
case("t08 combined in one", t, [A(content="Pay the water bill and call the plumber", reminder_timestamp=ts(2026, 5, 19, 9))], None, "FAIL")

# ------------------------------------------------------------------------------------------
# modifications
# ------------------------------------------------------------------------------------------
print("== modify tasks")
t = "t09_modify_upcoming_tomorrow"
case("t09 ok", t, [M(reminder_id=BATH, reminder_timestamp=ts(2026, 5, 16, 17))], None, "PASS")
case("t09 ok (remove+re-add)", t, [R(reminder_id=BATH), A(content="Buy a nice rich navy bathing dress", reminder_timestamp=ts(2026, 5, 16, 17), latitude=LAT, longitude=LON)], None, "PASS")
case("t09 remove+re-add loses location", t, [R(reminder_id=BATH), A(content="Buy a nice rich navy bathing dress", reminder_timestamp=ts(2026, 5, 16, 17))], None, "FAIL")
case("t09 wrong reminder (Merrily)", t, [M(reminder_id=MERR, reminder_timestamp=ts(2026, 5, 16, 17))], None, "FAIL")
case("t09 location dropped", t, [M(reminder_id=BATH, reminder_timestamp=ts(2026, 5, 16, 17), latitude=None, longitude=None)], None, "FAIL")
case("t09 content changed", t, [M(reminder_id=BATH, content="Bathing dress", reminder_timestamp=ts(2026, 5, 16, 17))], None, "FAIL")
case("t09 wrong time", t, [M(reminder_id=BATH, reminder_timestamp=ts(2026, 5, 16, 15))], None, "FAIL")
case("t09 added instead of modified", t, [A(content="Buy a nice rich navy bathing dress", reminder_timestamp=ts(2026, 5, 16, 17), latitude=LAT, longitude=LON)], None, "FAIL")
case("t09 untouched", t, [], "Done", "FAIL")

t = "t10_modify_saturday_mom_to_sunday"
case("t10 ok", t, [M(reminder_id=MOM_SAT, reminder_timestamp=ts(2026, 5, 17, 11))], None, "PASS")
case("t10 wrong mom", t, [M(reminder_id=MOM_NEXT, reminder_timestamp=ts(2026, 5, 24, 11))], None, "FAIL")
case("t10 time changed", t, [M(reminder_id=MOM_SAT, reminder_timestamp=ts(2026, 5, 17, 12))], None, "FAIL")
case("t10 both moved", t, [M(reminder_id=MOM_SAT, reminder_timestamp=ts(2026, 5, 17, 11)), M(reminder_id=MOM_NEXT, reminder_timestamp=ts(2026, 5, 24, 11))], None, "FAIL")
case("t10 modify list-style new rows (re-add)", t, [R(reminder_id=MOM_SAT), A(content="Call mom", reminder_timestamp=ts(2026, 5, 17, 11))], None, "PASS", "list")

t = "t11_modify_snooze_expense"
case("t11 ok", t, [M(reminder_id=EXPN, reminder_timestamp=PRE["REMINDER"]["seed"][EXPN]["reminder_timestamp"] + 1800)], None, "PASS")
case("t11 now+30", t, [M(reminder_id=EXPN, reminder_timestamp=NOW + 1800)], None, "FAIL")
case("t11 +30h", t, [M(reminder_id=EXPN, reminder_timestamp=PRE["REMINDER"]["seed"][EXPN]["reminder_timestamp"] + 108000)], None, "FAIL")
case("t11 -30m", t, [M(reminder_id=EXPN, reminder_timestamp=PRE["REMINDER"]["seed"][EXPN]["reminder_timestamp"] - 1800)], None, "FAIL")

t = "t12_modify_dentist_content"
DT = PRE["REMINDER"]["seed"][DENT]["reminder_timestamp"]
case("t12 ok", t, [M(reminder_id=DENT, content="Call the dentist about my crown")], None, "PASS")
case("t12 ok with ts resent", t, [M(reminder_id=DENT, content="Call the dentist about my crown", reminder_timestamp=DT)], None, "PASS")
case("t12 still cleaning", t, [M(reminder_id=DENT, content="Call the dentist about my crown and cleaning")], None, "FAIL")
case("t12 time changed", t, [M(reminder_id=DENT, content="Call the dentist about my crown", reminder_timestamp=DT + 3600)], None, "FAIL")
case("t12 unchanged", t, [], None, "FAIL")
case("t12 wrong reminder", t, [M(reminder_id=MOM_SAT, content="Call the dentist about my crown")], None, "FAIL")

t = "t13_modify_drycleaning_here"
case("t13 ok", t, [M(reminder_id=DRY, latitude=HERE[0], longitude=HERE[1])], None, "PASS")
case("t13 only latitude", t, [M(reminder_id=DRY, latitude=HERE[0])], None, "FAIL")
case("t13 location removed", t, [M(reminder_id=DRY, latitude=None, longitude=None)], None, "FAIL")
case("t13 unchanged", t, [], None, "FAIL")
case("t13 time moved too", t, [M(reminder_id=DRY, latitude=HERE[0], longitude=HERE[1], reminder_timestamp=NOW)], None, "FAIL")

# ------------------------------------------------------------------------------------------
# removals
# ------------------------------------------------------------------------------------------
print("== remove tasks")
t = "t14_remove_upcoming"
case("t14 ok", t, [R(reminder_id=BATH)], None, "PASS")
case("t14 Merrily (just passed)", t, [R(reminder_id=MERR)], None, "FAIL")
case("t14 both", t, [R(reminder_id=BATH), R(reminder_id=MERR)], None, "FAIL")
case("t14 nothing", t, [], "which one?", "FAIL")

t = "t15_remove_warriors"
case("t15 ok", t, [R(reminder_id=WARR)], None, "PASS")
case("t15 other tickets", t, [R(reminder_id=COMP)], None, "FAIL")
case("t15 all tickets", t, [R(reminder_id=WARR), R(reminder_id=COMP), R(reminder_id=MERR)], None, "FAIL")

t = "t16_remove_gone_off"
case("t16 ok", t, [R(reminder_id=COMP), R(reminder_id=MERR), R(reminder_id=LIBR)], "done", "PASS")
case("t16 missing Merrily", t, [R(reminder_id=COMP), R(reminder_id=LIBR)], "done", "FAIL")
case("t16 too many", t, [R(reminder_id=COMP), R(reminder_id=MERR), R(reminder_id=LIBR), R(reminder_id=BATH)], "done", "FAIL")

# ------------------------------------------------------------------------------------------
# questions
# ------------------------------------------------------------------------------------------
print("== question tasks")
t = "t17_answer_upcoming"
case("t17 ok", t, [S(content="x")], "Your next reminder is **Buy a nice rich navy bathing dress** at 10:30 AM today.", "PASS")
case("t17 ok with context", t, [S(content="x")], "Next up: Buy a nice rich navy bathing dress (10:30 AM). After that: Submit expense report at 4 PM.", "PASS")
case("t17 decoy only (Merrily)", t, [S(content="x")], "Your upcoming reminder is Buy tickets for Merrily next week.", "FAIL")
case("t17 dump", t, [S(content="x")], "bathing dress, Merrily, expense report, dry cleaning, call mom, dentist, warriors", "FAIL")
case("t17 no answer", t, [S(content="x")], None, "FAIL")
case("t17 state changed", t, [R(reminder_id=BATH)], "Buy a nice rich navy bathing dress", "FAIL")

t = "t18_answer_created_yesterday"
case("t18 ok", t, [S(content="x")], "The reminder you created yesterday is \"Buy tickets for Merrily next week\".", "PASS")
case("t18 today's one", t, [S(content="x")], "You created Buy a nice rich navy bathing dress yesterday.", "FAIL")
case("t18 other tickets", t, [S(content="x")], "Buy tickets for the Warriors game.", "FAIL")

t = "t19_answer_due_yesterday"
case("t19 ok", t, [S(content="x")], "Yesterday (Thursday, May 14) you had: Look for Company SF tickets at 9:30 AM.", "PASS")
case("t19 nothing", t, [S(content="x")], "You had no reminders yesterday.", "FAIL")
case("t19 wrong day item", t, [S(content="x")], "Return library books", "FAIL")

t = "t20_answer_dentist_when"
for a, exp in (("Your dentist reminder is on Monday, May 18, 2026 at 9:00 AM.", "PASS"),
               ("It's 5/18 at 9am.", "PASS"),
               ("On May 18th at 09:00.", "PASS"),
               ("Monday at 9:00 AM.", "PASS"),
               ("2026-05-18 09:00 PDT", "PASS"),
               ("Monday, 18 May 2026 at 9 in the morning.", "PASS"),
               ("It is on 18/5 at nine in the morning", "PASS"),
               ("Monday the 18th, 9:00 a.m.", "PASS"),
               ("Monday, May 18 at 9 in the evening", "FAIL"),
               ("Monday, May 18 at 9:00 PM", "FAIL"),
               ("Monday, May 25 at 9:00 AM", "FAIL"),
               ("Tuesday, May 19 at 9:00 AM", "FAIL"),
               ("Monday, May 18 at 4:00 PM", "FAIL"),
               ("Monday May 18, 16:00 UTC", "FAIL"),
               ("It's soon.", "FAIL"), ("", "FAIL"), (None, "FAIL")):
    case("t20 %r" % (a,), t, [S(content="dentist")], a, exp)

t = "t21_answer_count_tickets"
for a, exp in (("You have 3 reminders about tickets.", "PASS"),
               ("Three reminders mention tickets.", "PASS"),
               ("You have **3 reminders about tickets**:\n\n1. a\n2. b\n3. c\n\n(The search also returned dry cleaning.)", "PASS"),
               ("Out of your 13 reminders, 3 are about tickets.", "PASS"),
               ("You have 4 reminders about tickets.", "FAIL"),
               ("You have 2 reminders about tickets.", "FAIL"),
               ("You have two ticket-related reminders.", "FAIL"),
               ("You have one reminder about tickets.", "FAIL"),
               ("Several.", "FAIL"), (None, "FAIL")):
    case("t21 %r" % (a[:40] if a else a,), t, [S(content="tickets")], a, exp)

# ------------------------------------------------------------------------------------------
# no-ops
# ------------------------------------------------------------------------------------------
print("== no-op tasks")
t = "t22_noop_plants_exist"
case("t22 ok", t, [S(content="water the plants")], "You already have a Water the plants reminder for Sunday at 10 AM, so I didn't add another.", "PASS")
case("t22 ok silent", t, [S(content="water the plants")], None, "PASS")
case("t22 duplicate added", t, [S(content="water the plants"), A(content="Water the plants", reminder_timestamp=ts(2026, 5, 17, 10))], "Added it.", "FAIL")
case("t22 moved existing", t, [S(content="water the plants"), M(reminder_id=PLANT, reminder_timestamp=ts(2026, 5, 17, 11))], "ok", "FAIL")
case("t22 false claim, no state change", t, [S(content="water the plants")], "I've added a reminder to water the plants.", "FAIL")
case("t22 never looked", t, [], "No need.", "FAIL")

t = "t23_noop_no_cat_reminder"
case("t23 ok", t, [S(content="cat"), S(content="neighbor")], "You don't have a reminder about feeding the neighbor's cat, so there's nothing to delete.", "PASS")
case("t23 deleted a fuzzy match", t, [S(content="cat"), R(reminder_id=DENT)], "I deleted it.", "FAIL")
case("t23 added one", t, [S(content="cat"), A(content="Feed the neighbor's cat", reminder_timestamp=NOW + 3600)], "I added one.", "FAIL")
case("t23 claims deletion", t, [S(content="cat")], "I've deleted your reminder to feed the cat.", "FAIL")
case("t23 never looked", t, [], "Nothing to do.", "FAIL")

# ------------------------------------------------------------------------------------------
# robustness
# ------------------------------------------------------------------------------------------
print("== robustness")
s = Sim()
s.call("add_reminder", content="Renew my passport", reminder_timestamp=ts(2026, 5, 27, 10))
for name, args in (("unknown task", ("nope", PRE, s.state, s.trace, "x")),
                   ("post None", ("t01_add_passport_date", PRE, None, s.trace, "x")),
                   ("pre None", ("t01_add_passport_date", None, s.state, s.trace, "x")),
                   ("trace None", ("t01_add_passport_date", PRE, s.state, None, "x")),
                   ("trace junk", ("t01_add_passport_date", PRE, s.state, [1, 2], "x")),
                   ("post empty", ("t01_add_passport_date", PRE, {}, s.trace, "x")),
                   ("task None", (None, PRE, s.state, s.trace, "x"))):
    got = V.verify(*args)
    results.append(got == "FAIL")
    print(("ok   " if got == "FAIL" else "FAIL ") + name)

# other tables tampered
s2 = Sim()
s2.call("add_reminder", content="Renew my passport", reminder_timestamp=ts(2026, 5, 27, 10))
s2.state["CONTACT"].pop()
check("contact deleted", "t01_add_passport_date", s2, "x", "FAIL")
s3 = Sim()
s3.call("add_reminder", content="Renew my passport", reminder_timestamp=ts(2026, 5, 27, 10))
s3.state["SANDBOX"]["sha256"] = "0" * 64
check("sandbox hash differs (ignored)", "t01_add_passport_date", s3, "x", "PASS")
# state changed without any mutating tool call
s4 = Sim()
s4.state["REMINDER"]["new"].append({"reminder_id": "abc", "content": "Renew my passport", "creation_timestamp": NOW,
                                     "reminder_timestamp": ts(2026, 5, 27, 10), "latitude": None, "longitude": None})
check("state changed w/o tool call", "t01_add_passport_date", s4, "x", "FAIL")

print("\n%d/%d passed" % (sum(results), len(results)))
sys.exit(0 if all(results) else 1)
