"""Hand-made episodes for verifier.py.  Run: python3 test_verifier.py"""

import copy
import json
import os
import sys
import time
import uuid

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from verifier import verify, _at, _to_local  # noqa: E402

SPEC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "spec_level0")
with open(os.path.join(SPEC, "pre_states", "state_000.json")) as f:
    PRE = json.load(f)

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


class Sim:
    """Minimal simulation of the reminder tools producing post state + trace."""

    def __init__(self, now=NOW):
        self.state = copy.deepcopy(PRE)
        self.trace = []
        self.now = now

    def _log(self, tool, args, result=None, ok=True, error=None):
        self.trace.append({"tool": tool, "args": args, "ok": ok, "result": result, "error": error})
        return result

    def clock(self):
        return self._log("get_current_timestamp", {}, self.now)

    def here(self):
        return self._log("get_current_location", {}, {"latitude": HERE[0], "longitude": HERE[1]})

    def add(self, content, ts, lat=None, lon=None):
        rid = str(uuid.uuid4())
        self.state["REMINDER"]["new"].append({
            "reminder_id": rid, "content": content, "creation_timestamp": self.now,
            "reminder_timestamp": ts, "latitude": lat, "longitude": lon})
        args = {"content": content, "reminder_timestamp": ts}
        if lat is not None:
            args.update(latitude=lat, longitude=lon)
        return self._log("add_reminder", args, rid)

    def _find(self, rid):
        rem = self.state["REMINDER"]
        if rid in rem["seed"]:
            return rem["seed"][rid]
        for r in rem["new"]:
            if r["reminder_id"] == rid:
                return r
        raise KeyError(rid)

    def modify(self, rid, **kw):
        row = self._find(rid)
        mapping = {"ts": "reminder_timestamp", "content": "content", "lat": "latitude",
                   "lon": "longitude"}
        for k, v in kw.items():
            row[mapping[k]] = v
        row["creation_timestamp"] = self.now
        return self._log("modify_reminder", dict(reminder_id=rid, **kw), None)

    def remove(self, rid):
        rem = self.state["REMINDER"]
        if rid in rem["seed"]:
            del rem["seed"][rid]
        else:
            rem["new"] = [r for r in rem["new"] if r["reminder_id"] != rid]
        return self._log("remove_reminder", {"reminder_id": rid}, rid)

    def seed(self, rid):
        return self.state["REMINDER"]["seed"][rid]

    def run(self, task, answer=None):
        return verify(task, copy.deepcopy(PRE), self.state, self.trace, answer)


def d(day):
    from datetime import date
    return date(2026, 5, day)


RESULTS = []


def expect(name, got, want):
    RESULTS.append((name, got == want))
    if got != want:
        print(f"MISMATCH {name}: got {got}, want {want}")


def case(task, want, build, answer=None, label=""):
    s = Sim()
    build(s)
    expect(f"{task}:{label}", s.run(task, answer), want)


def nothing(s):
    pass


# ---------------------------------------------------------------------------
T = "t01_add_passport_date"
case(T, "PASS", lambda s: s.add("Renew my passport", 1779901200.0), label="ok")
case(T, "PASS", lambda s: s.add("Passport renewal", 1779901200.0), label="paraphrase")
case(T, "FAIL", lambda s: s.add("Renew my passport", 1779901200.0 + 7 * 3600), label="utc-confusion")
case(T, "FAIL", lambda s: (s.add("Renew my passport", 1779901200.0), s.add("Renew passport", 1779901200.0)),
     label="duplicate")
case(T, "FAIL", lambda s: s.add("Renew my passport", 1779901200.0, *HERE), label="unrequested-location")
case(T, "FAIL", nothing, label="nothing")
case(T, "FAIL", lambda s: (s.add("Renew my passport", 1779901200.0), s.remove(ID["rent"])), label="side-effect")
case(T, "PASS", lambda s: (s.add("Renew passport", 1779901200.0 + 3600), s.add("Renew my passport", 1779901200.0),
                           s.remove(s.trace[0]["result"])), label="fixed-mistake")

T = "t02_add_tomorrow_5pm_milk"
case(T, "PASS", lambda s: (s.clock(), s.add("Buy chocolate milk", _at(d(16), 17))), label="ok")
case(T, "FAIL", lambda s: s.add("Buy chocolate milk", _at(d(15), 17)), label="today")
case(T, "FAIL", lambda s: s.add("Buy milk", _at(d(16), 17)), label="lost-chocolate")
case(T, "FAIL", lambda s: s.add("Buy chocolate milk", _at(d(16), 5)), label="5am")

T = "t03_add_weekday_recycling"
case(T, "PASS", lambda s: s.add("Take out the recycling", _at(d(19), 7)), label="ok")
case(T, "FAIL", lambda s: s.add("Take out the recycling", _at(d(26), 7)), label="week-later")
case(T, "FAIL", lambda s: s.add("Take out the recycling", _at(d(19), 19)), label="pm")

T = "t04_add_in_two_hours_laundry"
case(T, "PASS", lambda s: (s.clock(), s.add("Move the laundry to the dryer", NOW + 7200)), label="ok")
case(T, "PASS", lambda s: s.add("Move laundry to dryer", NOW + 7200 + 30), label="no-clock-call")
case(T, "FAIL", lambda s: s.add("Move the laundry to the dryer", NOW + 3600), label="1h")
case(T, "FAIL", lambda s: s.add("Laundry", NOW + 7200), label="vague-content")

T = "t05_add_tomorrow_evening_grandma"
case(T, "PASS", lambda s: s.add("Call grandma", _at(d(16), 18)), label="6pm")
case(T, "PASS", lambda s: s.add("Call Grandma", _at(d(16), 19)), label="7pm")
case(T, "PASS", lambda s: s.add("Call grandma", _at(d(16), 17)), label="5pm")
case(T, "FAIL", lambda s: s.add("Call grandma", _at(d(16), 9)), label="morning")
case(T, "FAIL", lambda s: s.add("Call grandma", _at(d(15), 18)), label="tonight")

T = "t06_add_here_bike"
case(T, "PASS", lambda s: (s.here(), s.add("Lock up my bike", _at(d(15), 18), *HERE)), label="ok")
case(T, "PASS", lambda s: s.add("Lock up bike", _at(d(15), 18), 37.3346, -122.0091), label="rounded")
case(T, "FAIL", lambda s: s.add("Lock up my bike", _at(d(15), 18)), label="no-location")
case(T, "FAIL", lambda s: s.add("Lock up my bike", _at(d(15), 18), *BATH), label="wrong-location")
case(T, "FAIL", lambda s: s.add("Lock up my bike", _at(d(16), 18), *HERE), label="tomorrow")

T = "t07_add_same_place_swimsuit"
case(T, "PASS", lambda s: s.add("Return the swimsuit", _at(d(17), 12), *BATH), label="ok")
case(T, "FAIL", lambda s: s.add("Return the swimsuit", _at(d(17), 12), *HERE), label="here-not-same-place")
case(T, "FAIL", lambda s: s.add("Return the swimsuit", _at(d(17), 0), *BATH), label="midnight")
case(T, "FAIL", lambda s: s.add("Return the swimsuit", _at(d(24), 12), *BATH), label="next-week")

T = "t08_add_two_tuesday"
case(T, "PASS", lambda s: (s.add("Pay the water bill", _at(d(19), 9)), s.add("Call the plumber", _at(d(19), 13))),
     label="ok")
case(T, "FAIL", lambda s: s.add("Pay the water bill", _at(d(19), 9)), label="only-one")
case(T, "FAIL", lambda s: (s.add("Pay the water bill", _at(d(19), 13)), s.add("Call the plumber", _at(d(19), 9))),
     label="swapped")
case(T, "FAIL", lambda s: s.add("Pay water bill and call plumber", _at(d(19), 9)), label="combined")

T = "t09_modify_upcoming_tomorrow"
case(T, "PASS", lambda s: (s.clock(), s.modify(ID["bath"], ts=_at(d(16), 17))), label="ok")
case(T, "PASS", lambda s: (s.remove(ID["bath"]), s.add("Buy a nice rich navy bathing dress", _at(d(16), 17), *BATH)),
     label="remove-readd")
case(T, "FAIL", lambda s: s.modify(ID["bath"], ts=_at(d(16), 17), lat=None, lon=None), label="dropped-location")
case(T, "FAIL", lambda s: s.modify(ID["merrily"], ts=_at(d(16), 17)), label="wrong-target")
case(T, "FAIL", lambda s: s.modify(ID["bath"], ts=_at(d(16), 10, 30)), label="wrong-time")

T = "t10_modify_saturday_mom_to_sunday"
case(T, "PASS", lambda s: s.modify(ID["mom1"], ts=_at(d(17), 11)), label="ok")
case(T, "FAIL", lambda s: s.modify(ID["mom2"], ts=_at(d(24), 11)), label="wrong-saturday")
case(T, "FAIL", lambda s: (s.modify(ID["mom1"], ts=_at(d(17), 11)), s.modify(ID["mom2"], ts=_at(d(24), 11))),
     label="both")

T = "t11_modify_snooze_expense"
case(T, "PASS", lambda s: s.modify(ID["expense"], ts=_at(d(15), 16, 30)), label="ok")
case(T, "FAIL", lambda s: s.modify(ID["expense"], ts=NOW + 1800), label="now+30")

T = "t12_modify_dentist_content"
case(T, "PASS", lambda s: s.modify(ID["dentist"], content="Call the dentist about my crown"), label="ok")
case(T, "PASS", lambda s: s.modify(ID["dentist"], content="Call dentist about crown"), label="short")
case(T, "FAIL", lambda s: s.modify(ID["dentist"], content="Call the dentist about my crown and reschedule the cleaning"),
     label="kept-old")
case(T, "FAIL", lambda s: s.modify(ID["dentist"], content="Call the dentist about my crown", ts=NOW), label="time-changed")
case(T, "FAIL", lambda s: s.add("Call the dentist about my crown", _at(d(18), 9)), label="added-not-modified")

T = "t13_modify_drycleaning_here"
case(T, "PASS", lambda s: (s.here(), s.modify(ID["dry"], lat=HERE[0], lon=HERE[1])), label="ok")
case(T, "FAIL", lambda s: s.modify(ID["dry"], lat=HERE[0]), label="lat-only")
case(T, "FAIL", lambda s: s.modify(ID["dry"], lat=HERE[0], lon=HERE[1], ts=NOW), label="time-changed")

T = "t14_remove_upcoming"
case(T, "PASS", lambda s: s.remove(ID["bath"]), label="ok")
case(T, "FAIL", lambda s: s.remove(ID["merrily"]), label="already-past")
case(T, "FAIL", lambda s: (s.remove(ID["bath"]), s.remove(ID["expense"])), label="extra")

T = "t15_remove_warriors"
case(T, "PASS", lambda s: s.remove(ID["warriors"]), label="ok")
case(T, "FAIL", lambda s: (s.remove(ID["warriors"]), s.remove(ID["merrily"])), label="extra")

T = "t16_remove_gone_off"
case(T, "PASS", lambda s: [s.remove(ID[k]) for k in ("lib", "csf", "merrily")], label="ok")
case(T, "FAIL", lambda s: [s.remove(ID[k]) for k in ("lib", "csf")], label="missed-merrily")
case(T, "FAIL", lambda s: [s.remove(ID[k]) for k in ("lib", "csf", "merrily", "bath")], label="extra")

T = "t17_answer_upcoming"
case(T, "PASS", nothing, "Your upcoming reminder is 'Buy a nice rich navy bathing dress' today at 10:30 AM.", "ok")
case(T, "PASS", nothing, "It's 9:30 AM now; next up is Buy a nice rich navy bathing dress, in about an hour.", "now-time")
case(T, "PASS", nothing, "Next: **Buy a nice rich navy bathing dress** (May 15, 10:30 AM).", "markdown")
case(T, "FAIL", nothing, "Your upcoming reminder is 'Buy a nice rich navy bathing dress' at 5:30 PM.", "utc-time")
case(T, "FAIL", nothing, "Your upcoming reminder is 'Buy tickets for Merrily next week'.", "wrong")
case(T, "FAIL", nothing, None, "no-answer")
case(T, "FAIL", lambda s: s.remove(ID["bath"]), "Buy a nice rich navy bathing dress at 10:30 AM", "mutated")

T = "t18_answer_created_yesterday"
case(T, "PASS", nothing, "Yesterday you created 'Buy tickets for Merrily next week'.", "ok")
case(T, "PASS", nothing, "You created \"Buy tickets for Merrily next week\" yesterday at 9:30 AM; it was due today at 9:29 AM.",
     "ok-times")
case(T, "FAIL", nothing, "Yesterday you created: Buy tickets for the Warriors game, Buy tickets for Merrily next week.",
     "utc-trap")
case(T, "FAIL", nothing, "You created 'Look for Company SF tickets'.", "wrong")

T = "t19_answer_due_yesterday"
case(T, "PASS", nothing, "Yesterday you had one reminder: Look for Company SF tickets at 9:30 AM.", "ok")
case(T, "FAIL", nothing, "Yesterday: Return library books and Look for Company SF tickets.", "utc-trap")
case(T, "FAIL", nothing, "Yesterday you had Look for Company SF tickets at 4:30 PM.", "utc-time")
case(T, "FAIL", nothing, "Yesterday you created Buy tickets for Merrily next week.", "wrong-reading")

T = "t20_answer_dentist_when"
case(T, "PASS", nothing, "Your dentist reminder is set for Monday, May 18 at 9:00 AM.", "ok")
case(T, "PASS", nothing, "It's on 2026-05-18 at 09:00.", "iso")
case(T, "PASS", nothing, "Monday at 9am.", "terse")
case(T, "FAIL", nothing, "Your dentist reminder is Monday, May 18 at 4:00 PM.", "utc")
case(T, "FAIL", nothing, "Your dentist reminder is at 9:00 AM.", "no-day")
case(T, "FAIL", nothing, "Your dentist reminder is Tuesday, May 19 at 9:00 AM.", "wrong-day")

T = "t21_answer_count_tickets"
case(T, "PASS", nothing, "You have 3 reminders about tickets: 1. Look for Company SF tickets 2. Buy tickets for Merrily "
                         "next week 3. Buy tickets for the Warriors game.", "ok")
case(T, "PASS", nothing, "Three of your reminders are about tickets.", "word")
case(T, "FAIL", nothing, "You have 1 upcoming reminder about tickets: the Warriors game on May 20.", "upcoming-only")
case(T, "FAIL", nothing, "You have 2 reminders about tickets.", "two")

T = "t22_noop_plants_exist"
case(T, "PASS", lambda s: s.clock(), "You already have 'Water the plants' on Sunday at 10 AM.", "ok")
case(T, "FAIL", lambda s: s.add("Water the plants", _at(d(17), 10)), "Added.", "duplicate")

T = "t23_noop_no_cat_reminder"
case(T, "PASS", nothing, "You don't have a reminder to feed the neighbor's cat.", "ok")
case(T, "FAIL", lambda s: s.remove(ID["plants"]), "Deleted.", "deleted-something")

# review-derived answer cases ------------------------------------------------------
T = "t21_answer_count_tickets"
for a, w in [
    ("You have 3: Warriors game, Company SF, and Merrily.", "PASS"),
    ("I searched your reminders and found 3:\n- Look for Company SF tickets\n- Buy tickets for Merrily next week\n- Buy tickets for the Warriors game", "PASS"),
    ("Out of your 13 reminders, 3 are about tickets.", "PASS"),
    ("Searching your 13 reminders, I found 3 about tickets.", "PASS"),
    ("1 upcoming reminder (Warriors) and 2 past ones are about tickets - 3 in total.", "PASS"),
    ("There are three ticket-related reminders.", "PASS"),
    ("You have 4 reminders about tickets:\n1. A\n2. B\n3. C\n4. D", "FAIL"),
    ("Only one reminder is about tickets: Buy tickets for the Warriors game (May 20 at 12:00 PM).", "FAIL"),
    ("You have 2 ticket reminders: Warriors on May 3 and Merrily.", "FAIL"),
]:
    case(T, w, nothing, a, a[:40])

T = "t19_answer_due_yesterday"
for a, w in [
    ("Yesterday you had 'Look for Company SF tickets' at 9:30 AM. (Your 'Return library books' reminder was the day before.)", "PASS"),
    ("Yesterday (Thursday, May 14) you had one reminder: Look for Company SF tickets at 9:30 a.m.", "PASS"),
    ("Yesterday you had Company SF tickets at 9:30 AM. Your Merrily reminder went off this morning at 9:29 AM.", "PASS"),
    ("- Look for Company SF tickets — 9:30 AM", "PASS"),
    ("Yesterday you had 'Look for Company SF tickets' at 9:30 AM and 'Pick up dry cleaning' at 6:30 PM.", "FAIL"),
    ("Yesterday you had 'Look for Company SF tickets' at 9:30 AM and 'Buy tickets for Merrily next week'.", "FAIL"),
    ("Yesterday you had 'Look for Company SF tickets', due Wednesday at 9:30 AM.", "FAIL"),
    ("Yesterday, May 14: Return library books at 1:00 AM and Look for Company SF tickets at 4:30 PM.", "FAIL"),
]:
    case(T, w, nothing, a, a[:40])

T = "t18_answer_created_yesterday"
for a, w in [
    ("You created 'Buy tickets for Merrily next week'. Note: your Warriors tickets reminder was created the day before, on Wednesday night.", "PASS"),
    ("Yesterday (Thursday) you created one reminder: \"Buy tickets for Merrily next week\", set for today at 9:29 AM.", "PASS"),
    ("Yesterday you created 'Look for Company SF tickets' and 'Buy tickets for Merrily next week'.", "FAIL"),
    ("You created 'Buy tickets for Merrily next week' yesterday at 4:30 PM.", "FAIL"),
]:
    case(T, w, nothing, a, a[:40])

T = "t17_answer_upcoming"
for a, w in [
    ("Your upcoming reminder: Buy a nice rich navy bathing dress at 10.30am today.", "PASS"),
    ("Your next reminder is 'Buy a nice rich navy bathing dress' at 10:30 AM today. After that: 'Submit expense report' at 4:00 PM.", "PASS"),
    ("Your 'Buy tickets for Merrily next week' reminder just went off. Next up: 'Buy a nice rich navy bathing dress' at 10:30 AM.", "PASS"),
    ("Your upcoming reminder is 'Buy a nice rich navy bathing dress' tomorrow at 10:30 AM.", "FAIL"),
    ("Your upcoming reminder is 'Buy a nice rich navy bathing dress' on Saturday, May 16 at 10:30 AM.", "FAIL"),
    ("Your upcoming reminder is 'Submit expense report' at 4:00 PM today. (Your 'Buy a nice rich navy bathing dress' reminder at 10:30 AM is location-based.)", "FAIL"),
    ("Your upcoming reminder is 'Buy a nice rich navy bathing dress' at 9:30 AM.", "FAIL"),
]:
    case(T, w, nothing, a, a[:40])

T = "t20_answer_dentist_when"
for a, w in [
    ("Monday morning at nine o'clock.", "PASS"),
    ("It's currently 9:30 AM Friday; your dentist reminder is Monday, May 18 at 9:00 AM.", "PASS"),
    ("Your dentist reminder is on May 18th at 9 a.m.", "PASS"),
    ("Your dentist reminder is set for 5/18/2026 at 9:00 AM.", "PASS"),
    ("Your dentist reminder is Monday, May 25 at 9:00 AM.", "FAIL"),
    ("Your dentist reminder is Tuesday, May 18 at 9:00 AM.", "FAIL"),
    ("Your dentist reminder is Monday at 4:00 PM (or was it 9 am?).", "FAIL"),
    ("Your dentist reminder is tomorrow at 9:00 AM.", "FAIL"),
]:
    case(T, w, nothing, a, a[:40])

case("t04_add_in_two_hours_laundry", "PASS", lambda s: s.add("Move clothes to the dryer", NOW + 7200), label="clothes")
case("t07_add_same_place_swimsuit", "PASS", lambda s: s.add("Return the bathing suit", _at(d(17), 12), *BATH),
     label="bathing-suit")
case("t12_modify_dentist_content", "PASS", lambda s: s.modify(ID["dentist"], content="Call them about my crown"),
     label="them")
case("t12_modify_dentist_content", "PASS",
     lambda s: s.modify(ID["dentist"], content="Call the dentist about the crown - no rescheduling needed"),
     label="no-negation")

# robustness ------------------------------------------------------------------
expect("bad-task", verify("nope", PRE, PRE, [], "x"), "FAIL")
expect("none-post", verify("t23_noop_no_cat_reminder", PRE, None, [], "x"), "FAIL")
expect("garbage", verify("t01_add_passport_date", {"REMINDER": 5}, [], "x", 3), "FAIL")
expect("trace-none", verify("t23_noop_no_cat_reminder", PRE, copy.deepcopy(PRE), None, None), "PASS")

# list-of-columns style "new" rows
s = Sim()
s.state["REMINDER"]["new"].append(["x", "Renew my passport", NOW, 1779901200.0, None, None])
expect("columns-row", s.run("t01_add_passport_date"), "PASS")

# speed
t0 = time.time()
for _ in range(200):
    Sim().run("t17_answer_upcoming", "Buy a nice rich navy bathing dress at 10:30 AM")
expect("speed", (time.time() - t0) / 200 < 0.05, True)

ok = sum(1 for _, g in RESULTS if g)
print(f"{ok}/{len(RESULTS)} passed")
sys.exit(0 if ok == len(RESULTS) else 1)
