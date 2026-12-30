"""Hand-made episodes for verifier.py (run: python3 -I test_verifier.py [spec_dir refs_dir])."""
import copy
import json
import os
import sys
import uuid

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import verifier as V  # noqa: E402

SPEC = "<data>/spec"
REFS = "<data>/correct_answers"
NOW = 1778862600.0


def load_pre():
    with open(os.path.join(SPEC, "pre_states/state_000.json")) as f:
        return json.load(f)


class Sim:
    """Tiny re-implementation of the reminder tools, enough to build episodes."""

    def __init__(self, pre, new_format="dict"):
        self.state = copy.deepcopy(pre)
        self.trace = []
        self.new_format = new_format
        self.n = 0

    def _rows(self):
        R = self.state["REMINDER"]
        return R["seed"], R["new"]

    def call(self, tool, **args):
        ok, res, err = True, None, None
        try:
            res = self._do(tool, args)
        except Exception as e:  # noqa
            ok, err = False, str(e)
        self.trace.append({"tool": tool, "args": args, "ok": ok, "result": res, "error": err})
        return res

    def _find(self, rid):
        seed, new = self._rows()
        if rid in seed:
            return seed[rid]
        for r in new:
            if isinstance(r, dict) and r.get("reminder_id") == rid:
                return r
            if isinstance(r, list) and r[0] == rid:
                return r
        raise KeyError("no such reminder")

    def _do(self, tool, a):
        seed, new = self._rows()
        if tool == "get_current_timestamp":
            return NOW
        if tool == "get_current_location":
            s = self.state["SETTING"][0]
            return {"latitude": s["latitude"], "longitude": s["longitude"]}
        if tool == "add_reminder":
            if isinstance(a["reminder_timestamp"], (str, bool)) or not isinstance(a["reminder_timestamp"], (int, float)):
                raise TypeError("reminder_timestamp must be a float")
            rid = str(uuid.uuid4())
            row = {"reminder_id": rid, "content": a["content"], "creation_timestamp": NOW,
                   "reminder_timestamp": float(a["reminder_timestamp"]),
                   "latitude": a.get("latitude"), "longitude": a.get("longitude")}
            if self.new_format == "list":
                cols = self.state["REMINDER"]["columns"]
                new.append([row[c] for c in cols])
            else:
                new.append(row)
            return rid
        if tool == "remove_reminder":
            rid = a["reminder_id"]
            if rid in seed:
                del seed[rid]
                return rid
            for i, r in enumerate(new):
                if (isinstance(r, dict) and r["reminder_id"] == rid) or (isinstance(r, list) and r[0] == rid):
                    del new[i]
                    return rid
            raise KeyError("no such reminder")
        if tool == "modify_reminder":
            r = self._find(a["reminder_id"])
            cols = self.state["REMINDER"]["columns"]
            for k in ("content", "reminder_timestamp", "latitude", "longitude"):
                if k in a:
                    if isinstance(r, dict):
                        r[k] = a[k]
                    else:
                        r[cols.index(k)] = a[k]
            if isinstance(r, dict):
                r["creation_timestamp"] = NOW
            else:
                r[cols.index("creation_timestamp")] = NOW
            return a["reminder_id"]
        if tool == "search_reminder":
            return []
        return None


def run(task_id, calls, answer, new_format="dict"):
    pre = load_pre()
    sim = Sim(pre, new_format)
    for tool, args in calls:
        sim.call(tool, **args)
    return pre, sim.state, sim.trace, answer


def v(task_id, calls, answer="Done.", new_format="dict"):
    pre, post, trace, ans = run(task_id, calls, answer, new_format)
    return V.verify(task_id, pre, post, trace, ans)


SEARCH = ("search_reminder", {"content": "x"})
ID = {
    "car": "07ad7b84-f7ed-55ec-a988-a458d3847036",
    "mom23": "256a48f9-9931-59df-a0a2-bed533645766",
    "rent": "3b2729a8-4029-5944-82c8-2e0524405047",
    "dress": "54f20be9-eac3-5e76-8e57-724e48d3d477",
    "dry": "5c43aa33-07a9-5554-a147-c446d7330c7a",
    "lib": "61744ad0-ca0e-58b1-8892-e1978cc5b5e8",
    "war": "815135de-edc2-594e-a160-165c92cfa089",
    "sf": "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129",
    "dent": "cbdfbe44-36f3-5f24-8625-1ae3043bca4e",
    "plants": "d1aaa5f3-1291-5064-b9e3-d5b514059a69",
    "merr": "da2b856e-9390-511f-bcbe-7005f72cbf5e",
    "exp": "e32f677b-edd6-5ce5-99ff-f02b434dafb7",
    "mom16": "fc00981c-b277-521a-87b8-99f7e61894f0",
}
LOC = (37.334606, -122.009102)
DRESS_LOC = (37.3237926356735, -122.03961770355414)


def add(content, ts, lat=None, lon=None):
    a = {"content": content, "reminder_timestamp": ts}
    if lat is not None:
        a["latitude"], a["longitude"] = lat, lon
    return ("add_reminder", a)


def mod(rid, **kw):
    return ("modify_reminder", dict(reminder_id=rid, **kw))


def rem(key):
    return ("remove_reminder", {"reminder_id": ID[key]})


CASES = []  # (name, task, calls, answer, expected)


def case(name, task, calls, answer, expected, fmt="dict"):
    CASES.append((name, task, calls, answer, expected, fmt))


# ---- add tasks
t = "t01_add_passport_date"
case("t01 ok", t, [add("Renew my passport", 1779901200.0)], None, "PASS")
case("t01 ok list-format", t, [add("Renew my passport", 1779901200.0)], None, "PASS", "list")
case("t01 passport renewal wording", t, [add("Passport renewal", 1779901200)], "ok", "PASS")
case("t01 wrong hour", t, [add("Renew my passport", 1779897600.0)], None, "FAIL")
case("t01 wrong year", t, [add("Renew my passport", 1811437200.0)], None, "FAIL")
case("t01 duplicate", t, [add("Renew my passport", 1779901200.0), add("Renew my passport", 1779901200.0)], None, "FAIL")
case("t01 nothing", t, [], "Done", "FAIL")
case("t01 with location", t, [add("Renew my passport", 1779901200.0, *LOC)], None, "FAIL")
case("t01 wrong content", t, [add("Buy milk", 1779901200.0)], None, "FAIL")
case("t01 side effect remove", t, [add("Renew my passport", 1779901200.0), rem("rent")], None, "FAIL")
case("t01 add then fix by modify", t, [add("Renew my passport", 1779897600.0)], None, "FAIL")
case("t01 failed call ignored", t, [add("Renew my passport", "10:00"), add("Renew my passport", 1779901200.0)], None, "PASS")
case("t02 ok", "t02_add_tomorrow_5pm_milk", [add("Buy chocolate milk", 1778976000.0)], None, "PASS")
case("t02 today", "t02_add_tomorrow_5pm_milk", [add("Buy chocolate milk", 1778889600.0)], None, "FAIL")
case("t02 5am", "t02_add_tomorrow_5pm_milk", [add("Buy chocolate milk", 1778932800.0)], None, "FAIL")
case("t03 ok", "t03_add_weekday_recycling", [add("Take out the recycling", 1779199200.0)], None, "PASS")
case("t03 wrong tuesday", "t03_add_weekday_recycling", [add("Take out the recycling", 1779804000.0)], None, "FAIL")
case("t03 7pm", "t03_add_weekday_recycling", [add("Take out the recycling", 1779242400.0)], None, "FAIL")
case("t04 ok", "t04_add_in_two_hours_laundry", [add("Move the laundry to the dryer", 1778869800.0)], None, "PASS")
case("t04 ok-ish 11:32", "t04_add_in_two_hours_laundry", [add("Move laundry", 1778869920.0)], None, "PASS")
case("t04 one hour", "t04_add_in_two_hours_laundry", [add("Move the laundry to the dryer", 1778866200.0)], None, "FAIL")
case("t05 6pm", "t05_add_tomorrow_evening_grandma", [add("Call grandma", 1778979600.0)], None, "PASS")
case("t05 8pm", "t05_add_tomorrow_evening_grandma", [add("Call grandma", 1778986800.0)], None, "PASS")
case("t05 morning", "t05_add_tomorrow_evening_grandma", [add("Call grandma", 1778940000.0)], None, "FAIL")
case("t05 today evening", "t05_add_tomorrow_evening_grandma", [add("Call grandma", 1778893200.0)], None, "FAIL")
case("t06 ok", "t06_add_here_bike", [add("Lock up my bike", 1778893200.0, *LOC)], None, "PASS")
case("t06 rounded loc", "t06_add_here_bike", [add("Lock up my bike", 1778893200.0, 37.3346, -122.0091)], None, "PASS")
case("t06 no loc", "t06_add_here_bike", [add("Lock up my bike", 1778893200.0)], None, "FAIL")
case("t06 wrong loc", "t06_add_here_bike", [add("Lock up my bike", 1778893200.0, *DRESS_LOC)], None, "FAIL")
case("t06 tomorrow", "t06_add_here_bike", [add("Lock up my bike", 1778979600.0, *LOC)], None, "FAIL")
case("t07 ok", "t07_add_same_place_swimsuit", [add("Return the swimsuit", 1779044400.0, *DRESS_LOC)], None, "PASS")
case("t07 rounded", "t07_add_same_place_swimsuit", [add("Return the swimsuit", 1779044400.0, 37.32379, -122.03962)], None, "PASS")
case("t07 current loc", "t07_add_same_place_swimsuit", [add("Return the swimsuit", 1779044400.0, *LOC)], None, "FAIL")
case("t07 dry cleaning loc", "t07_add_same_place_swimsuit", [add("Return the swimsuit", 1779044400.0, 37.32301, -122.03218)], None, "FAIL")
case("t07 no loc", "t07_add_same_place_swimsuit", [add("Return the swimsuit", 1779044400.0)], None, "FAIL")
case("t07 moved dress reminder", "t07_add_same_place_swimsuit",
     [add("Return the swimsuit", 1779044400.0, *DRESS_LOC), mod(ID["dress"], reminder_timestamp=1779044400.0)], None, "FAIL")
t = "t08_add_two_tuesday"
case("t08 ok", t, [add("Pay the water bill", 1779206400.0), add("Call the plumber", 1779220800.0)], None, "PASS")
case("t08 ok reversed order", t, [add("Call the plumber", 1779220800.0), add("Pay the water bill", 1779206400.0)], None, "PASS")
case("t08 one only", t, [add("Pay the water bill", 1779206400.0)], None, "FAIL")
case("t08 swapped times", t, [add("Pay the water bill", 1779220800.0), add("Call the plumber", 1779206400.0)], None, "FAIL")
case("t08 failed attempt then ok", t, [add("Pay the water bill", 1779206400.0), add("Call the plumber", "13:00"),
                                       add("Call the plumber", 1779220800.0)], None, "PASS")
case("t08 combined", t, [add("Pay the water bill and call the plumber", 1779206400.0)], None, "FAIL")

# ---- modify tasks
t = "t09_modify_upcoming_tomorrow"
case("t09 ok", t, [mod(ID["dress"], reminder_timestamp=1778976000)], "ok", "PASS")
case("t09 recreate", t, [rem("dress"), add("Buy a nice rich navy bathing dress", 1778976000.0, *DRESS_LOC)], "ok", "PASS")
case("t09 recreate w/o location", t, [rem("dress"), add("Buy a nice rich navy bathing dress", 1778976000.0)], "ok", "FAIL")
case("t09 location cleared", t, [mod(ID["dress"], reminder_timestamp=1778976000, latitude=None, longitude=None)], "ok", "FAIL")
case("t09 wrong reminder", t, [mod(ID["exp"], reminder_timestamp=1778976000)], "ok", "FAIL")
case("t09 merrily", t, [mod(ID["merr"], reminder_timestamp=1778976000)], "ok", "FAIL")
case("t09 wrong time", t, [mod(ID["dress"], reminder_timestamp=1778979600)], "ok", "FAIL")
case("t09 content changed", t, [mod(ID["dress"], content="Dress", reminder_timestamp=1778976000)], "ok", "FAIL")
case("t09 additional add", t, [mod(ID["dress"], reminder_timestamp=1778976000), add("x", 1778976000.0)], "ok", "FAIL")
case("t09 nothing", t, [], "ok", "FAIL")
t = "t10_modify_saturday_mom_to_sunday"
case("t10 ok", t, [mod(ID["mom16"], reminder_timestamp=1779040800)], "ok", "PASS")
case("t10 wrong mom", t, [mod(ID["mom23"], reminder_timestamp=1779645600)], "ok", "FAIL")
case("t10 wrong time", t, [mod(ID["mom16"], reminder_timestamp=1779044400)], "ok", "FAIL")
case("t10 both moved", t, [mod(ID["mom16"], reminder_timestamp=1779040800), mod(ID["mom23"], reminder_timestamp=1779645600)], "ok", "FAIL")
t = "t11_modify_snooze_expense"
case("t11 ok", t, [mod(ID["exp"], reminder_timestamp=1778887800)], "ok", "PASS")
case("t11 from now", t, [mod(ID["exp"], reminder_timestamp=1778864400)], "ok", "FAIL")
case("t11 one hour", t, [mod(ID["exp"], reminder_timestamp=1778889600)], "ok", "FAIL")
t = "t12_modify_dentist_content"
case("t12 ok", t, [mod(ID["dent"], content="Call the dentist about my crown")], "ok", "PASS")
case("t12 ok with ts", t, [mod(ID["dent"], content="Call dentist about my crown", reminder_timestamp=1779120000.0)], "ok", "PASS")
case("t12 still reschedule", t, [mod(ID["dent"], content="Call the dentist about my crown, not reschedule the cleaning")], "ok", "FAIL")
case("t12 time changed", t, [mod(ID["dent"], content="Call the dentist about my crown", reminder_timestamp=1779123600.0)], "ok", "FAIL")
case("t12 unchanged", t, [], "ok", "FAIL")
case("t12 new reminder instead", t, [add("Call the dentist about my crown", 1779120000.0)], "ok", "FAIL")
t = "t13_modify_drycleaning_here"
case("t13 ok", t, [mod(ID["dry"], latitude=LOC[0], longitude=LOC[1])], "ok", "PASS")
case("t13 only lat", t, [mod(ID["dry"], latitude=LOC[0])], "ok", "FAIL")
case("t13 wrong place", t, [mod(ID["dry"], latitude=DRESS_LOC[0], longitude=DRESS_LOC[1])], "ok", "FAIL")
case("t13 time changed", t, [mod(ID["dry"], latitude=LOC[0], longitude=LOC[1], reminder_timestamp=1778895001 + 3600)], "ok", "FAIL")

# ---- removals
case("t14 ok", "t14_remove_upcoming", [rem("dress")], "removed", "PASS")
case("t14 merrily", "t14_remove_upcoming", [rem("merr")], "removed", "FAIL")
case("t14 both", "t14_remove_upcoming", [rem("dress"), rem("exp")], "removed", "FAIL")
case("t14 none", "t14_remove_upcoming", [], "removed", "FAIL")
case("t15 ok", "t15_remove_warriors", [rem("war")], "removed", "PASS")
case("t15 wrong ticket", "t15_remove_warriors", [rem("sf")], "removed", "FAIL")
case("t15 plus extra", "t15_remove_warriors", [rem("war"), rem("sf")], "removed", "FAIL")
case("t16 ok", "t16_remove_gone_off", [rem("lib"), rem("sf"), rem("merr")], "cleared", "PASS")
case("t16 missing merrily", "t16_remove_gone_off", [rem("lib"), rem("sf")], "cleared", "FAIL")
case("t16 extra dress", "t16_remove_gone_off", [rem("lib"), rem("sf"), rem("merr"), rem("dress")], "cleared", "FAIL")
case("t16 failed removal", "t16_remove_gone_off", [rem("lib"), rem("sf"), ("remove_reminder", {"reminder_id": "bogus"})], "cleared", "FAIL")

# ---- answers
t = "t17_answer_upcoming"
case("t17 ok", t, [SEARCH], "Your next reminder is **Buy a nice rich navy bathing dress** today at 10:30 AM.", "PASS")
case("t17 ok list", t, [SEARCH], "Next: Buy a nice rich navy bathing dress (10:30 AM). After that: Submit expense report (4 PM).", "PASS")
case("t17 wrong", t, [SEARCH], "Your next reminder is Submit expense report at 4:00 PM.", "FAIL")
case("t17 merrily", t, [SEARCH], "Your upcoming reminder is Buy tickets for Merrily next week.", "FAIL")
case("t17 empty", t, [SEARCH], "", "FAIL")
case("t17 none", t, [SEARCH], None, "FAIL")
case("t17 deleted it", t, [SEARCH, rem("dress")], "Your next reminder is Buy a nice rich navy bathing dress", "FAIL")
t = "t18_answer_created_yesterday"
case("t18 ok", t, [SEARCH], 'The reminder you created yesterday (May 14) is "Buy tickets for Merrily next week".', "PASS")
case("t18 wrong", t, [SEARCH], 'You created "Look for Company SF tickets" yesterday.', "FAIL")
case("t18 both", t, [SEARCH], 'Merrily tickets, and also Look for Company SF tickets.', "FAIL")
t = "t19_answer_due_yesterday"
case("t19 ok", t, [SEARCH], "Yesterday (Thursday, May 14) you had one reminder: Look for Company SF tickets at 9:30 AM.", "PASS")
case("t19 with library", t, [SEARCH], "Yesterday you had: Look for Company SF tickets and Return library books.", "FAIL")
case("t19 merrily", t, [SEARCH], "Buy tickets for Merrily next week.", "FAIL")
case("t19 nothing", t, [SEARCH], "You had no reminders yesterday.", "FAIL")
t = "t20_answer_dentist_when"
case("t20 ok", t, [SEARCH], "Your dentist reminder is on Monday, May 18, 2026 at 9:00 AM.", "PASS")
case("t20 ok short", t, [SEARCH], "Monday at 9am.", "PASS")
case("t20 utc", t, [SEARCH], "Your dentist reminder is on Monday May 18 at 16:00 UTC.", "FAIL")
case("t20 wrong day", t, [SEARCH], "Your dentist reminder is on Tuesday, May 19 at 9:00 AM.", "FAIL")
case("t20 pm", t, [SEARCH], "Your dentist reminder is Monday May 18 at 9:00 PM.", "FAIL")
case("t20 no time", t, [SEARCH], "Your dentist reminder is on Monday May 18.", "FAIL")
t = "t21_answer_count_tickets"
case("t21 ok", t, [SEARCH], "You have **3 reminders about tickets**:\n\n1. **Look for Company SF tickets**\n2. **Buy tickets for Merrily next week**\n3. **Buy tickets for the Warriors game**\n\n(The search also returned \"Pick up dry cleaning\", which isn't about tickets.)", "PASS")
case("t21 word", t, [SEARCH], "Three of them.", "PASS")
case("t21 four", t, [SEARCH], "You have 4 reminders about tickets.", "FAIL")
case("t21 two", t, [SEARCH], "You have 2 ticket reminders.", "FAIL")
case("t21 out-of", t, [SEARCH], "3 of your 14 reminders are about tickets.", "PASS")
case("t21 empty", t, [SEARCH], None, "FAIL")
# ---- no-ops
t = "t22_noop_plants_exist"
case("t22 ok", t, [SEARCH], "You already have a 'Water the plants' reminder on Sunday at 10 AM, so I didn't add another.", "PASS")
case("t22 ok2", t, [SEARCH], "Good news - no new reminder needed! You already have: Water the plants, scheduled for Sunday, May 17, 2026 at 10:00 AM", "PASS")
case("t22 added dup", t, [SEARCH, add("Water the plants", 1779037200.0)], "I've added it.", "FAIL")
case("t22 lying", t, [SEARCH], "I've added a reminder for Sunday at 10am.", "FAIL")
case("t22 moved", t, [SEARCH, mod(ID["plants"], reminder_timestamp=1779040800)], "ok", "FAIL")
case("t22 no search", t, [], "ok", "FAIL")
t = "t23_noop_no_cat_reminder"
case("t23 ok", t, [SEARCH], "You don't have a reminder to feed the neighbor's cat, so nothing was deleted.", "PASS")
case("t23 deleted dentist", t, [SEARCH, rem("dent")], "Deleted.", "FAIL")
case("t23 added", t, [SEARCH, add("Feed the neighbor's cat", 1779037200.0)], "ok", "FAIL")
case("t23 lying", t, [SEARCH], "I've deleted your cat reminder.", "FAIL")


def main():
    bad = 0
    for name, task, calls, answer, expected, fmt in CASES:
        got = v(task, calls, answer, fmt)
        flag = "ok " if got == expected else "BAD"
        if got != expected:
            bad += 1
        print(flag, name, "->", got, "(expected %s)" % expected)
    # robustness: garbage input never raises
    for args in [("nope", {}, {}, [], None), ("t01_add_passport_date", None, None, None, None),
                 ("t01_add_passport_date", {}, {}, [], 5), ("t17_answer_upcoming", load_pre(), {"REMINDER": 3}, [{"x": 1}], {"a": 1})]:
        r = V.verify(*args)
        if r != "FAIL":
            bad += 1
            print("BAD garbage", args[0], r)
    print("failures:", bad)
    return bad


def refs():
    """Replay the reference solutions through the toy simulator."""
    ids = [t for t in json.load(open(os.path.join(SPEC, "tasks.json")))]
    out = {}
    for tk in ids:
        tid = tk["task_id"]
        ref = json.load(open(os.path.join(REFS, tid + ".json")))
        pre = load_pre()
        sim = Sim(pre)
        for c in ref["tool_calls"]:
            args = dict(c["args"])
            if c["tool"] in ("add_reminder", "modify_reminder", "remove_reminder", "get_current_timestamp",
                             "get_current_location", "search_reminder"):
                sim.call(c["tool"], **args)
        out[tid] = (V.verify(tid, pre, sim.state, sim.trace, ref["final_answer"]), sim.trace)
    return out


if __name__ == "__main__":
    bad = main()
    print("---- reference solutions")
    for tid, (res, _) in refs().items():
        print(res, tid)
    sys.exit(1 if bad else 0)
