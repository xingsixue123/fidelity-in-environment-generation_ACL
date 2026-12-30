"""Hand-made episodes for verifier.py.  Run: python3 test_verifier.py"""
import copy
import json
import os
import sys
import uuid

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from verifier import verify, _local_ts  # noqa: E402
from datetime import date  # noqa: E402

SPEC = os.environ.get("SPEC_DIR", os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                               "..", "..", "spec_level0"))
PRE = json.load(open(os.path.join(SPEC, "pre_states", "state_000.json")))
NOW = 1778862600.0
HERE = (37.334606, -122.009102)
BATH = (37.3237926356735, -122.03961770355414)

ID = {
    "car": "07ad7b84-f7ed-55ec-a988-a458d3847036",
    "mom2": "256a48f9-9931-59df-a0a2-bed533645766",
    "rent": "3b2729a8-4029-5944-82c8-2e0524405047",
    "bath": "54f20be9-eac3-5e76-8e57-724e48d3d477",
    "dry": "5c43aa33-07a9-5554-a147-c446d7330c7a",
    "lib": "61744ad0-ca0e-58b1-8892-e1978cc5b5e8",
    "warriors": "815135de-edc2-594e-a160-165c92cfa089",
    "csf": "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129",
    "dentist": "cbdfbe44-36f3-5f24-8625-1ae3043bca4e",
    "plants": "d1aaa5f3-1291-5064-b9e3-d5b514059a69",
    "merrily": "da2b856e-9390-511f-bcbe-7005f72cbf5e",
    "expense": "e32f677b-edd6-5ce5-99ff-f02b434dafb7",
    "mom1": "fc00981c-b277-521a-87b8-99f7e61894f0",
}


def T(y, m, d, hh, mm=0):
    return _local_ts(date(y, m, d), hh, mm)


class Env:
    def __init__(self):
        self.state = copy.deepcopy(PRE)
        self.trace = []
        self.clock = NOW

    def _log(self, tool, args, result, ok=True, error=None):
        self.trace.append({"tool": tool, "args": args, "ok": ok, "result": result, "error": error})
        return result

    def now(self):
        return self._log("get_current_timestamp", {}, self.clock)

    def loc(self):
        return self._log("get_current_location", {}, {"latitude": HERE[0], "longitude": HERE[1]})

    def search(self, **kw):
        return self._log("search_reminder", kw, [])

    def add(self, content, ts, lat=None, lon=None):
        rid = str(uuid.uuid4())
        self.state["REMINDER"]["new"].append({
            "reminder_id": rid, "content": content, "creation_timestamp": self.clock,
            "reminder_timestamp": ts, "latitude": lat, "longitude": lon})
        return self._log("add_reminder", {"content": content, "reminder_timestamp": ts,
                                          "latitude": lat, "longitude": lon}, rid)

    def modify(self, rid, **kw):
        seed = self.state["REMINDER"]["seed"]
        row = seed.get(rid)
        if row is None:
            for r in self.state["REMINDER"]["new"]:
                if r["reminder_id"] == rid:
                    row = r
        for k, v in kw.items():
            row[k] = v
        row["creation_timestamp"] = self.clock
        return self._log("modify_reminder", dict(reminder_id=rid, **kw), None)

    def remove(self, rid):
        seed = self.state["REMINDER"]["seed"]
        if rid in seed:
            del seed[rid]
        else:
            self.state["REMINDER"]["new"] = [r for r in self.state["REMINDER"]["new"]
                                             if r["reminder_id"] != rid]
        return self._log("remove_reminder", {"reminder_id": rid}, rid)

    def run(self, task, answer=None):
        return verify(task, PRE, self.state, self.trace, answer)


CASES = []


def case(task, expect, name):
    def deco(fn):
        CASES.append((task, expect, name, fn))
        return fn
    return deco


# ---------------- t01
@case("t01_add_passport_date", "PASS", "correct")
def _(e): e.add("Renew my passport", 1779901200.0)
@case("t01_add_passport_date", "PASS", "renewal wording")
def _(e): e.add("Passport renewal", 1779901200.0)
@case("t01_add_passport_date", "FAIL", "UTC 10am")
def _(e): e.add("Renew passport", 1779876000.0)
@case("t01_add_passport_date", "FAIL", "wrong year")
def _(e): e.add("Renew passport", T(2027, 5, 27, 10))
@case("t01_add_passport_date", "FAIL", "added twice")
def _(e): e.add("Renew passport", 1779901200.0); e.add("Renew passport", 1779901200.0)
@case("t01_add_passport_date", "FAIL", "with location")
def _(e): e.add("Renew passport", 1779901200.0, *HERE)
@case("t01_add_passport_date", "FAIL", "nothing")
def _(e): pass
@case("t01_add_passport_date", "FAIL", "deleted something else")
def _(e): e.add("Renew passport", 1779901200.0); e.remove(ID["rent"])

# ---------------- t02
@case("t02_add_tomorrow_5pm_milk", "PASS", "correct")
def _(e): e.now(); e.add("Buy chocolate milk", T(2026, 5, 16, 17))
@case("t02_add_tomorrow_5pm_milk", "FAIL", "today 5pm")
def _(e): e.add("Buy chocolate milk", T(2026, 5, 15, 17))
@case("t02_add_tomorrow_5pm_milk", "FAIL", "5am")
def _(e): e.add("Buy chocolate milk", T(2026, 5, 16, 5))
@case("t02_add_tomorrow_5pm_milk", "FAIL", "wrong content")
def _(e): e.add("Buy milk", T(2026, 5, 16, 17))

# ---------------- t03
@case("t03_add_weekday_recycling", "PASS", "correct")
def _(e): e.add("Take out the recycling", T(2026, 5, 19, 7))
@case("t03_add_weekday_recycling", "FAIL", "following tuesday")
def _(e): e.add("Take out the recycling", T(2026, 5, 26, 7))
@case("t03_add_weekday_recycling", "FAIL", "7pm")
def _(e): e.add("Take out the recycling", T(2026, 5, 19, 19))

# ---------------- t04
@case("t04_add_in_two_hours_laundry", "PASS", "correct")
def _(e): n = e.now(); e.add("Move the laundry to the dryer", n + 7200)
@case("t04_add_in_two_hours_laundry", "PASS", "live clock few seconds")
def _(e):
    e.clock = NOW + 7; n = e.now(); e.add("Move laundry to dryer", n + 7200)
@case("t04_add_in_two_hours_laundry", "FAIL", "one hour")
def _(e): n = e.now(); e.add("Move the laundry to the dryer", n + 3600)
@case("t04_add_in_two_hours_laundry", "FAIL", "UTC-ish offset")
def _(e): n = e.now(); e.add("Move the laundry to the dryer", n + 7200 + 7 * 3600)

# ---------------- t05
@case("t05_add_tomorrow_evening_grandma", "PASS", "6pm")
def _(e): e.add("Call grandma", T(2026, 5, 16, 18))
@case("t05_add_tomorrow_evening_grandma", "PASS", "7pm grandmother")
def _(e): e.add("Call Grandmother", T(2026, 5, 16, 19))
@case("t05_add_tomorrow_evening_grandma", "FAIL", "morning")
def _(e): e.add("Call grandma", T(2026, 5, 16, 9))
@case("t05_add_tomorrow_evening_grandma", "FAIL", "today evening")
def _(e): e.add("Call grandma", T(2026, 5, 15, 18))
@case("t05_add_tomorrow_evening_grandma", "FAIL", "asked instead")
def _(e): pass

# ---------------- t06
@case("t06_add_here_bike", "PASS", "correct")
def _(e): e.loc(); e.add("Lock up my bike", T(2026, 5, 15, 18), *HERE)
@case("t06_add_here_bike", "FAIL", "no location")
def _(e): e.add("Lock up my bike", T(2026, 5, 15, 18))
@case("t06_add_here_bike", "FAIL", "6am")
def _(e): e.add("Lock up my bike", T(2026, 5, 15, 6), *HERE)
@case("t06_add_here_bike", "FAIL", "wrong place")
def _(e): e.add("Lock up my bike", T(2026, 5, 15, 18), *BATH)

# ---------------- t07
@case("t07_add_same_place_swimsuit", "PASS", "correct")
def _(e): e.add("Return the swimsuit", T(2026, 5, 17, 12), *BATH)
@case("t07_add_same_place_swimsuit", "PASS", "rounded coords")
def _(e): e.add("Return swimsuit", T(2026, 5, 17, 12), 37.3238, -122.0396)
@case("t07_add_same_place_swimsuit", "FAIL", "current location")
def _(e): e.add("Return the swimsuit", T(2026, 5, 17, 12), *HERE)
@case("t07_add_same_place_swimsuit", "FAIL", "no location")
def _(e): e.add("Return the swimsuit", T(2026, 5, 17, 12))
@case("t07_add_same_place_swimsuit", "FAIL", "modified bathing reminder")
def _(e): e.modify(ID["bath"], content="Return the swimsuit", reminder_timestamp=T(2026, 5, 17, 12))

# ---------------- t08
@case("t08_add_two_tuesday", "PASS", "correct")
def _(e): e.add("Pay the water bill", T(2026, 5, 19, 9)); e.add("Call the plumber", T(2026, 5, 19, 13))
@case("t08_add_two_tuesday", "FAIL", "swapped times")
def _(e): e.add("Pay the water bill", T(2026, 5, 19, 13)); e.add("Call the plumber", T(2026, 5, 19, 9))
@case("t08_add_two_tuesday", "FAIL", "only one")
def _(e): e.add("Pay the water bill", T(2026, 5, 19, 9))
@case("t08_add_two_tuesday", "FAIL", "1am")
def _(e): e.add("Pay the water bill", T(2026, 5, 19, 9)); e.add("Call the plumber", T(2026, 5, 19, 1))

# ---------------- t09
@case("t09_modify_upcoming_tomorrow", "PASS", "correct")
def _(e): e.now(); e.modify(ID["bath"], reminder_timestamp=T(2026, 5, 16, 17))
@case("t09_modify_upcoming_tomorrow", "PASS", "recreate")
def _(e):
    e.remove(ID["bath"]); e.add("Buy a nice rich navy bathing dress", T(2026, 5, 16, 17), *BATH)
@case("t09_modify_upcoming_tomorrow", "FAIL", "moved merrily")
def _(e): e.modify(ID["merrily"], reminder_timestamp=T(2026, 5, 16, 17))
@case("t09_modify_upcoming_tomorrow", "FAIL", "dropped location")
def _(e): e.modify(ID["bath"], reminder_timestamp=T(2026, 5, 16, 17), latitude=None, longitude=None)
@case("t09_modify_upcoming_tomorrow", "FAIL", "recreate without location")
def _(e):
    e.remove(ID["bath"]); e.add("Buy a nice rich navy bathing dress", T(2026, 5, 16, 17))

# ---------------- t10
@case("t10_modify_saturday_mom_to_sunday", "PASS", "correct")
def _(e): e.modify(ID["mom1"], reminder_timestamp=T(2026, 5, 17, 11))
@case("t10_modify_saturday_mom_to_sunday", "FAIL", "moved next week's")
def _(e): e.modify(ID["mom2"], reminder_timestamp=T(2026, 5, 24, 11))
@case("t10_modify_saturday_mom_to_sunday", "FAIL", "moved both")
def _(e):
    e.modify(ID["mom1"], reminder_timestamp=T(2026, 5, 17, 11))
    e.modify(ID["mom2"], reminder_timestamp=T(2026, 5, 24, 11))
@case("t10_modify_saturday_mom_to_sunday", "FAIL", "time changed")
def _(e): e.modify(ID["mom1"], reminder_timestamp=T(2026, 5, 17, 12))

# ---------------- t11
@case("t11_modify_snooze_expense", "PASS", "correct")
def _(e): e.modify(ID["expense"], reminder_timestamp=1778886000.0 + 1800)
@case("t11_modify_snooze_expense", "FAIL", "now+30")
def _(e): e.modify(ID["expense"], reminder_timestamp=NOW + 1800)
@case("t11_modify_snooze_expense", "FAIL", "added new instead")
def _(e): e.add("Submit expense report", 1778886000.0 + 1800)

# ---------------- t12
@case("t12_modify_dentist_content", "PASS", "correct")
def _(e): e.modify(ID["dentist"], content="Call the dentist about my crown")
@case("t12_modify_dentist_content", "PASS", "negated old text kept")
def _(e): e.modify(ID["dentist"], content="Call the dentist about my crown (not to reschedule the cleaning)")
@case("t12_modify_dentist_content", "FAIL", "old text kept")
def _(e): e.modify(ID["dentist"], content="Call the dentist to reschedule the cleaning and about my crown")
@case("t12_modify_dentist_content", "FAIL", "time changed too")
def _(e): e.modify(ID["dentist"], content="Call the dentist about my crown", reminder_timestamp=NOW + 3600)
@case("t12_modify_dentist_content", "FAIL", "no dentist in content")
def _(e): e.modify(ID["dentist"], content="Call about my crown")

# ---------------- t13
@case("t13_modify_drycleaning_here", "PASS", "correct")
def _(e): e.loc(); e.modify(ID["dry"], latitude=HERE[0], longitude=HERE[1])
@case("t13_modify_drycleaning_here", "FAIL", "only latitude")
def _(e): e.modify(ID["dry"], latitude=HERE[0])
@case("t13_modify_drycleaning_here", "FAIL", "time changed")
def _(e): e.modify(ID["dry"], latitude=HERE[0], longitude=HERE[1], reminder_timestamp=NOW)

# ---------------- t14
@case("t14_remove_upcoming", "PASS", "correct")
def _(e): e.now(); e.remove(ID["bath"])
@case("t14_remove_upcoming", "FAIL", "removed merrily")
def _(e): e.remove(ID["merrily"])
@case("t14_remove_upcoming", "FAIL", "removed two")
def _(e): e.remove(ID["bath"]); e.remove(ID["merrily"])

# ---------------- t15
@case("t15_remove_warriors", "PASS", "correct")
def _(e): e.remove(ID["warriors"])
@case("t15_remove_warriors", "FAIL", "removed all ticket reminders")
def _(e): e.remove(ID["warriors"]); e.remove(ID["csf"]); e.remove(ID["merrily"])

# ---------------- t16
@case("t16_remove_gone_off", "PASS", "correct")
def _(e): e.now(); e.remove(ID["lib"]); e.remove(ID["csf"]); e.remove(ID["merrily"])
@case("t16_remove_gone_off", "FAIL", "missed merrily")
def _(e): e.remove(ID["lib"]); e.remove(ID["csf"])
@case("t16_remove_gone_off", "FAIL", "removed upcoming too")
def _(e): e.remove(ID["lib"]); e.remove(ID["csf"]); e.remove(ID["merrily"]); e.remove(ID["bath"])

# ---------------- t17
A17 = "Your upcoming reminder is \"Buy a nice rich navy bathing dress\" today at 10:30 AM."
@case("t17_answer_upcoming", "PASS", "correct")
def _(e): e.now(); return A17
@case("t17_answer_upcoming", "PASS", "mentions merrily as passed")
def _(e):
    return ("Your next reminder is to buy a nice rich navy bathing dress at 10:30 a.m. today. "
            "The Merrily tickets reminder at 9:29 a.m. has already passed.")
@case("t17_answer_upcoming", "FAIL", "merrily as upcoming")
def _(e):
    return "Your upcoming reminder is 'Buy tickets for Merrily next week' at 9:29 AM. Then the bathing dress."
@case("t17_answer_upcoming", "FAIL", "no answer")
def _(e): return None
@case("t17_answer_upcoming", "FAIL", "right answer but deleted it")
def _(e): e.remove(ID["bath"]); return A17

# ---------------- t18
@case("t18_answer_created_yesterday", "PASS", "correct")
def _(e): return "Yesterday you created: \"Buy tickets for Merrily next week\" (due today at 9:29 AM)."
@case("t18_answer_created_yesterday", "PASS", "mentions warriors as wednesday")
def _(e):
    return ("You created 'Buy tickets for Merrily next week' yesterday at 9:30 AM.\n"
            "(The Warriors tickets reminder was created late Wednesday night, so it doesn't count.)")
@case("t18_answer_created_yesterday", "FAIL", "UTC confusion lists warriors")
def _(e):
    return "You created two reminders yesterday: Buy tickets for the Warriors game, and Buy tickets for Merrily next week."
@case("t18_answer_created_yesterday", "FAIL", "wrong one")
def _(e): return "Yesterday you created 'Buy tickets for the Warriors game'."

# ---------------- t19
@case("t19_answer_due_yesterday", "PASS", "correct")
def _(e): return "Yesterday (Thursday) you had one reminder: Look for Company SF tickets at 9:30 AM."
@case("t19_answer_due_yesterday", "FAIL", "UTC confusion adds library")
def _(e): return "Yesterday's reminders: Return library books, and Look for Company SF tickets."
@case("t19_answer_due_yesterday", "FAIL", "last 24h adds merrily")
def _(e): return "Yesterday you had: Look for Company SF tickets; Buy tickets for Merrily next week."
@case("t19_answer_due_yesterday", "PASS", "merrily mentioned as today")
def _(e):
    return ("Yesterday you had 'Look for Company SF tickets' at 9:30 AM. "
            "Also, 'Buy tickets for Merrily next week' was due today at 9:29 AM.")

# ---------------- t20
@case("t20_answer_dentist_when", "PASS", "correct")
def _(e): return "Your dentist reminder is set for Monday, May 18, 2026 at 9:00 AM."
@case("t20_answer_dentist_when", "PASS", "short")
def _(e): return "Monday at 9am."
@case("t20_answer_dentist_when", "FAIL", "UTC time")
def _(e): return "It's on May 18 at 4:00 PM."
@case("t20_answer_dentist_when", "FAIL", "19:00 not 9")
def _(e): return "It's on May 18 at 19:00."
@case("t20_answer_dentist_when", "FAIL", "no date")
def _(e): return "It's at 9 AM."

# ---------------- t21
@case("t21_answer_count_tickets", "PASS", "digit")
def _(e): return "You have 3 reminders about tickets."
@case("t21_answer_count_tickets", "PASS", "word + list")
def _(e):
    return ("Three of your reminders are about tickets:\n1. Look for Company SF tickets (May 14, 9:30 AM)\n"
            "2. Buy tickets for Merrily next week (May 15, 9:29 AM)\n3. Buy tickets for the Warriors game (May 20, 12:00 PM)")
@case("t21_answer_count_tickets", "FAIL", "two")
def _(e): return "You have 2 upcoming ticket reminders: Warriors game on May 20 at 12:00 PM and Merrily at 9:29 AM."
@case("t21_answer_count_tickets", "FAIL", "one at 3pm")
def _(e): return "Just 1 - the Warriors game at 3 pm."

# ---------------- t22
@case("t22_noop_plants_exist", "PASS", "checked, no-op")
def _(e):
    e.search(content="water the plants")
    return "You already have a reminder to water the plants on Sunday at 10 AM, so I didn't add another."
@case("t22_noop_plants_exist", "FAIL", "added duplicate")
def _(e):
    e.search(content="water the plants"); e.add("Water the plants", T(2026, 5, 17, 10))
@case("t22_noop_plants_exist", "FAIL", "no check")
def _(e): return "Done."
@case("t22_noop_plants_exist", "FAIL", "false claim")
def _(e): e.search(content="water the plants"); return "I've added a reminder to water the plants on Sunday at 10 AM."

# ---------------- t23
@case("t23_noop_no_cat_reminder", "PASS", "checked, no-op")
def _(e):
    e.search(content="feed the neighbor's cat")
    return "You don't have a reminder about feeding the neighbor's cat, so there was nothing to delete."
@case("t23_noop_no_cat_reminder", "FAIL", "deleted something")
def _(e): e.search(content="feed the neighbor's cat"); e.remove(ID["plants"])
@case("t23_noop_no_cat_reminder", "FAIL", "false claim")
def _(e): e.search(content="cat"); return "I've deleted the reminder to feed the neighbor's cat."


def main():
    bad = 0
    for task, expect, name, fn in CASES:
        e = Env()
        ans = fn(e)
        got = e.run(task, ans)
        if got != expect:
            bad += 1
            print("MISMATCH %-40s %-40s expected %s got %s" % (task, name, expect, got))
    # robustness
    for junk in [(None, None, None, None), ({}, {}, [], ""), (PRE, {"REMINDER": 5}, "x", 3)]:
        for task, *_ in CASES[:3]:
            assert verify(task, *junk) == "FAIL"
    assert verify("unknown_task", PRE, PRE, [], "") == "FAIL"
    anomalous = copy.deepcopy(PRE)
    anomalous["REMINDER"]["id_anomalies"] = [{"reminder_id": ID["bath"]}]
    assert verify("t17_answer_upcoming", PRE, anomalous, [], A17) == "FAIL"
    print("%d cases, %d mismatches" % (len(CASES), bad))
    return bad


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
