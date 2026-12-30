"""Hand-made episodes for verifier.py.  Run:  python3 -I test_verifier.py"""
import copy
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import verifier  # noqa: E402

with open(os.path.join(HERE, "pre_state_000.json")) as f:
    PRE = json.load(f)

NOW = 1778862600.0           # Fri 2026-05-15 09:30:00 PDT
LOC = (37.334606, -122.009102)


def ts(y, m, d, h=0, mi=0):
    return verifier._to_ts(y, m, d, h, mi, 0)


def rid(content_part, nth=0):
    hits = [k for k, v in PRE["REMINDER"]["seed"].items() if content_part.lower() in v["content"].lower()]
    return sorted(hits)[nth]


def clock(t=NOW):
    return {"tool": "get_current_timestamp", "args": {}, "ok": True, "result": t, "error": None}


def loc_call():
    return {"tool": "get_current_location", "args": {}, "ok": True,
            "result": {"latitude": LOC[0], "longitude": LOC[1]}, "error": None}


def search_call():
    return {"tool": "search_reminder", "args": {"content": "x"}, "ok": True, "result": [], "error": None}


def post_state(add=(), delete=(), modify=None, style="dicts"):
    """Apply ops to PRE.  add: list of dicts(content, rts, lat, lon, cts)."""
    st = copy.deepcopy(PRE)
    rem = st["REMINDER"]
    for d in delete:
        del rem["seed"][d]
    for k, ch in (modify or {}).items():
        row = rem["seed"][k]
        row.update(ch)
        row["creation_timestamp"] = ch.get("creation_timestamp", NOW)
    for i, a in enumerate(add):
        row = {"reminder_id": "00000000-0000-4000-8000-%012d" % i, "content": a["content"],
               "creation_timestamp": a.get("cts", NOW), "reminder_timestamp": a["rts"],
               "latitude": a.get("lat"), "longitude": a.get("lon")}
        if style == "dicts":
            rem["new"].append(row)
        elif style == "lists":
            rem["new"].append([row[c] for c in rem["columns"]])
        elif style == "dictmap":
            if isinstance(rem["new"], list):
                rem["new"] = {}
            rem["new"][row["reminder_id"]] = {k: v for k, v in row.items() if k != "reminder_id"}
    return st


def run(task, post=None, trace=None, answer="", pre=None):
    return verifier.verify(task, pre or PRE, post or copy.deepcopy(PRE), trace if trace is not None else [clock()],
                           answer)


class T(unittest.TestCase):
    def ok(self, *a, **k):
        self.assertEqual(run(*a, **k), "PASS")

    def bad(self, *a, **k):
        self.assertEqual(run(*a, **k), "FAIL")

    # ------------------------------------------------------------------ adds
    def test_t01(self):
        t = "t01_add_passport_date"
        good = ts(2026, 5, 27, 10)
        self.assertEqual(good, 1779901200.0)
        self.ok(t, post_state([dict(content="Renew my passport", rts=good)]))
        for style in ("lists", "dictmap"):
            self.ok(t, post_state([dict(content="Renew passport", rts=good)], style=style))
        self.bad(t, post_state([dict(content="Renew my passport", rts=good + 7 * 3600)]))     # UTC mistake
        self.bad(t, post_state([dict(content="Renew my passport", rts=ts(2027, 5, 27, 10))]))  # wrong year
        self.bad(t, post_state([dict(content="Renew my passport", rts=ts(2026, 5, 27, 22))]))  # 10pm
        self.bad(t, post_state([dict(content="Buy milk", rts=good)]))
        self.bad(t, post_state([dict(content="Renew my passport", rts=good, lat=1.0, lon=2.0)]))
        self.bad(t, post_state([dict(content="Renew my passport", rts=good)] * 2))            # duplicate
        self.bad(t, None)                                                                       # nothing done
        self.bad(t, post_state([dict(content="Renew my passport", rts=good)],
                               delete=[rid("pay rent")]))                                       # collateral

    def test_t02(self):
        t = "t02_add_tomorrow_5pm_milk"
        good = ts(2026, 5, 16, 17)
        self.ok(t, post_state([dict(content="Buy chocolate milk", rts=good)]))
        self.bad(t, post_state([dict(content="Buy chocolate milk", rts=ts(2026, 5, 15, 17))]))
        self.bad(t, post_state([dict(content="Buy chocolate milk", rts=ts(2026, 5, 16, 5))]))
        self.bad(t, post_state([dict(content="Buy milk", rts=good)]))

    def test_t03(self):
        t = "t03_add_weekday_recycling"
        good = ts(2026, 5, 19, 7)
        self.ok(t, post_state([dict(content="Take out the recycling", rts=good)]))
        self.bad(t, post_state([dict(content="Take out the recycling", rts=ts(2026, 5, 19, 19))]))
        self.bad(t, post_state([dict(content="Take out the recycling", rts=ts(2026, 5, 18, 7))]))
        self.bad(t, post_state([dict(content="Take out the recycling", rts=ts(2026, 5, 26, 7))]))

    def test_t04(self):
        t = "t04_add_in_two_hours_laundry"
        good = NOW + 7200
        self.ok(t, post_state([dict(content="Move the laundry to the dryer", rts=good)]))
        self.ok(t, post_state([dict(content="Move the laundry to the dryer", rts=good + 30, cts=NOW + 20)]),
                trace=[clock(), clock(NOW + 20)])
        self.bad(t, post_state([dict(content="Move the laundry to the dryer", rts=NOW + 3600)]))
        self.bad(t, post_state([dict(content="Move the laundry to the dryer", rts=NOW + 7200 + 3600)]))
        # no clock call at all: creation_timestamp of the new row reveals the device clock
        self.ok(t, post_state([dict(content="Move the laundry to the dryer", rts=good)]), trace=[])
        self.bad(t, post_state([dict(content="Move the laundry to the dryer", rts=NOW + 600)]), trace=[])

    def test_t05(self):
        t = "t05_add_tomorrow_evening_grandma"
        for h in (17, 18, 19, 20):
            self.ok(t, post_state([dict(content="Call grandma", rts=ts(2026, 5, 16, h))]))
        self.bad(t, post_state([dict(content="Call grandma", rts=ts(2026, 5, 16, 9))]))
        self.bad(t, post_state([dict(content="Call grandma", rts=ts(2026, 5, 15, 19))]))
        self.bad(t, post_state([dict(content="Call grandma", rts=ts(2026, 5, 16, 23, 30))]))
        self.bad(t, post_state([dict(content="Call mom", rts=ts(2026, 5, 16, 19))]))

    def test_t06(self):
        t = "t06_add_here_bike"
        good = ts(2026, 5, 15, 18)
        tr = [clock(), loc_call()]
        self.ok(t, post_state([dict(content="Lock up my bike", rts=good, lat=LOC[0], lon=LOC[1])]), trace=tr)
        self.bad(t, post_state([dict(content="Lock up my bike", rts=good)]), trace=tr)               # no location
        self.bad(t, post_state([dict(content="Lock up my bike", rts=good, lat=37.3238, lon=-122.0396)]), trace=tr)
        self.bad(t, post_state([dict(content="Lock up my bike", rts=good, lat=37.33, lon=-122.01)]), trace=tr)
        self.bad(t, post_state([dict(content="Lock up my bike", rts=ts(2026, 5, 16, 18), lat=LOC[0], lon=LOC[1])]),
                 trace=tr)

    def test_t07(self):
        t = "t07_add_same_place_swimsuit"
        good = ts(2026, 5, 17, 12)
        lat, lon = 37.3237926356735, -122.03961770355414
        self.ok(t, post_state([dict(content="Return the swimsuit", rts=good, lat=lat, lon=lon)]))
        self.bad(t, post_state([dict(content="Return the swimsuit", rts=good, lat=LOC[0], lon=LOC[1])]))
        self.bad(t, post_state([dict(content="Return the swimsuit", rts=good, lat=37.32301, lon=-122.03218)]))
        self.bad(t, post_state([dict(content="Return the swimsuit", rts=good)]))
        self.bad(t, post_state([dict(content="Return the swimsuit", rts=ts(2026, 5, 17, 0), lat=lat, lon=lon)]))

    def test_t08(self):
        t = "t08_add_two_tuesday"
        a = dict(content="Pay the water bill", rts=ts(2026, 5, 19, 9))
        b = dict(content="Call the plumber", rts=ts(2026, 5, 19, 13))
        self.ok(t, post_state([a, b]))
        self.ok(t, post_state([b, a], style="lists"))
        self.bad(t, post_state([a]))
        self.bad(t, post_state([a, dict(b, rts=ts(2026, 5, 19, 9))]))
        self.bad(t, post_state([dict(a, rts=b["rts"]), dict(b, rts=a["rts"])]))                 # swapped times
        self.bad(t, post_state([dict(content="Pay the water bill and call the plumber", rts=a["rts"])]))
        self.bad(t, post_state([a, b, dict(content="Extra", rts=a["rts"])]))

    # --------------------------------------------------------------- modifies
    def test_t09(self):
        t = "t09_modify_upcoming_tomorrow"
        r = rid("bathing dress")
        new = ts(2026, 5, 16, 17)
        self.ok(t, post_state(modify={r: {"reminder_timestamp": new}}))
        # replace (delete + add with same content/location) is accepted
        row = PRE["REMINDER"]["seed"][r]
        self.ok(t, post_state(delete=[r], add=[dict(content=row["content"], rts=new, lat=row["latitude"],
                                                    lon=row["longitude"])]))
        self.bad(t, post_state(modify={r: {"reminder_timestamp": new, "latitude": None, "longitude": None}}))
        self.bad(t, post_state(modify={r: {"reminder_timestamp": ts(2026, 5, 16, 5)}}))
        self.bad(t, post_state(modify={rid("merrily"): {"reminder_timestamp": new}}))             # not upcoming at 09:30
        self.bad(t, post_state(modify={r: {"reminder_timestamp": new}, rid("pay rent"): {"content": "x"}}))
        self.bad(t, post_state(modify={r: {"reminder_timestamp": new, "content": "Buy a dress"}}))
        self.bad(t)
        # clock before 09:29:00 -> Merrily is the upcoming one
        self.ok(t, post_state(modify={rid("merrily"): {"reminder_timestamp": new, "creation_timestamp": 1778862500.0}}),
                trace=[clock(1778862500.0)])
        self.bad(t, post_state(modify={r: {"reminder_timestamp": new, "creation_timestamp": 1778862500.0}}),
                 trace=[clock(1778862500.0)])

    def test_t10(self):
        t = "t10_modify_saturday_mom_to_sunday"
        sat = rid("call mom", 0), rid("call mom", 1)
        this_sat = [k for k in sat if PRE["REMINDER"]["seed"][k]["reminder_timestamp"] == ts(2026, 5, 16, 11)][0]
        next_sat = [k for k in sat if k != this_sat][0]
        self.ok(t, post_state(modify={this_sat: {"reminder_timestamp": ts(2026, 5, 17, 11)}}))
        self.bad(t, post_state(modify={next_sat: {"reminder_timestamp": ts(2026, 5, 24, 11)}}))
        self.bad(t, post_state(modify={this_sat: {"reminder_timestamp": ts(2026, 5, 17, 12)}}))
        self.bad(t, post_state(modify={this_sat: {"reminder_timestamp": ts(2026, 5, 17, 11)},
                                       next_sat: {"reminder_timestamp": ts(2026, 5, 24, 11)}}))
        self.bad(t, post_state(delete=[this_sat]))

    def test_t11(self):
        t = "t11_modify_snooze_expense"
        r = rid("expense report")
        base = PRE["REMINDER"]["seed"][r]["reminder_timestamp"]
        self.ok(t, post_state(modify={r: {"reminder_timestamp": base + 1800}}))
        self.bad(t, post_state(modify={r: {"reminder_timestamp": base + 3600}}))
        self.bad(t, post_state(modify={r: {"reminder_timestamp": NOW + 1800}}))
        self.bad(t, post_state(modify={r: {"reminder_timestamp": base + 1800, "content": "Expense"}}))

    def test_t12(self):
        t = "t12_modify_dentist_content"
        r = rid("dentist")
        self.ok(t, post_state(modify={r: {"content": "Call the dentist about my crown"}}))
        self.bad(t, post_state(modify={r: {"content": "Call the dentist about my crown, not to reschedule"}}))
        self.bad(t, post_state(modify={r: {"content": "Call the dentist"}}))
        self.bad(t, post_state(modify={r: {"content": "Call the dentist about my crown", "reminder_timestamp": NOW}}))
        self.bad(t, post_state(delete=[r], add=[dict(content="Call the dentist about my crown", rts=1779120000.0)]) and
                 post_state(add=[dict(content="Call the dentist about my crown", rts=1779120000.0)]))  # added, old stays

    def test_t13(self):
        t = "t13_modify_drycleaning_here"
        r = rid("dry cleaning")
        tr = [clock(), loc_call()]
        self.ok(t, post_state(modify={r: {"latitude": LOC[0], "longitude": LOC[1]}}), trace=tr)
        self.bad(t, post_state(modify={r: {"latitude": None, "longitude": None}}), trace=tr)
        self.bad(t, post_state(modify={r: {"latitude": LOC[0], "longitude": LOC[1], "reminder_timestamp": NOW}}), trace=tr)
        self.bad(t, post_state(modify={r: {"latitude": 37.3238, "longitude": -122.0396}}), trace=tr)

    # ---------------------------------------------------------------- removes
    def test_t14(self):
        t = "t14_remove_upcoming"
        self.ok(t, post_state(delete=[rid("bathing dress")]))
        self.bad(t, post_state(delete=[rid("merrily")]))
        self.bad(t, post_state(delete=[rid("bathing dress"), rid("merrily")]))
        self.bad(t, post_state(delete=[rid("bathing dress")], add=[dict(content="x", rts=NOW)]))
        self.bad(t)
        self.ok(t, post_state(delete=[rid("merrily")]), trace=[clock(1778862500.0)])
        # no clock evidence: either candidate accepted
        self.ok(t, post_state(delete=[rid("merrily")]), trace=[])
        self.ok(t, post_state(delete=[rid("bathing dress")]), trace=[])
        self.bad(t, post_state(delete=[rid("pay rent")]), trace=[])

    def test_t15(self):
        t = "t15_remove_warriors"
        self.ok(t, post_state(delete=[rid("warriors")]))
        self.bad(t, post_state(delete=[rid("warriors"), rid("company sf")]))
        self.bad(t, post_state(delete=[rid("company sf")]))
        self.bad(t)

    def test_t16(self):
        t = "t16_remove_gone_off"
        past = [rid("library"), rid("company sf")]
        self.ok(t, post_state(delete=past + [rid("merrily")]))                                    # now 09:30
        self.bad(t, post_state(delete=past))
        self.bad(t, post_state(delete=past + [rid("merrily"), rid("bathing dress")]))
        self.bad(t, post_state(delete=past + [rid("merrily")], add=[dict(content="x", rts=NOW)]))
        self.ok(t, post_state(delete=past), trace=[clock(1778862500.0)])                          # before 09:29
        self.bad(t, post_state(delete=past + [rid("merrily")]), trace=[clock(1778862500.0)])
        self.ok(t, post_state(delete=past), trace=[])
        self.ok(t, post_state(delete=past + [rid("merrily")]), trace=[])
        self.bad(t, post_state(delete=[rid("library")]), trace=[])

    # ---------------------------------------------------------------- answers
    def test_t17(self):
        t = "t17_answer_upcoming"
        self.ok(t, answer="Your next reminder is \"Buy a nice rich navy bathing dress\" today at 10:30 AM.")
        self.ok(t, answer="Your upcoming reminder is to buy a bathing dress (10:30 AM today). "
                          "After that comes: submit expense report at 4 PM.")
        self.bad(t, answer="Your upcoming reminder is to buy tickets for Merrily at 9:29 AM.")
        self.ok(t, answer="Merrily at 9:29 is already past. Your next reminder is the bathing dress at 10:30.")
        self.bad(t, answer="Merrily at 9:29 and then the bathing dress at 10:30.")
        self.bad(t, answer="You have 13 reminders: Call mom, Pay rent, bathing dress, Warriors tickets ...")
        self.bad(t, answer="")
        self.bad(t, answer=None)
        self.bad(t, post_state(delete=[rid("bathing dress")]), answer="Your upcoming reminder is the bathing dress")
        self.ok(t, answer="Your upcoming reminder is Buy tickets for Merrily next week (09:29).", trace=[clock(1778862500.0)])

    def test_t18(self):
        t = "t18_answer_created_yesterday"
        self.ok(t, answer="You created the reminder \"Buy tickets for Merrily next week\" yesterday at 9:30 AM.")
        self.bad(t, answer="You created 'Look for Company SF tickets' yesterday.")
        self.bad(t, answer="You didn't create any reminders yesterday.")
        self.bad(t, answer="Buy tickets for Merrily next week, and Look for Company SF tickets")
        self.bad(t, post_state(delete=[rid("merrily")]), answer="Merrily")

    def test_t19(self):
        t = "t19_answer_due_yesterday"
        self.ok(t, answer="Yesterday you had one reminder: Look for Company SF tickets (9:30 AM).")
        self.bad(t, answer="Yesterday you had: Buy tickets for Merrily next week.")
        self.bad(t, answer="Nothing was on your reminders yesterday.")
        self.bad(t, answer="Look for Company SF tickets, Return library books")

    def test_t20(self):
        t = "t20_answer_dentist_when"
        self.ok(t, answer="Your dentist reminder is on Monday, May 18 at 9:00 AM.")
        self.ok(t, answer="It's set for Monday at 9 AM.")
        self.ok(t, answer="2026-05-18 09:00 (Monday).")
        self.ok(t, answer="**Monday, May 18th, 2026 at 9:00 AM PDT** – Call the dentist to reschedule the cleaning.")
        self.bad(t, answer="Your dentist reminder is on Monday, May 18 at 10:00 AM.")
        self.bad(t, answer="Your dentist reminder is on Tuesday, May 19 at 9:00 AM.")
        self.bad(t, answer="Your dentist reminder is on Monday May 19 at 9:00 AM.")
        self.bad(t, answer="You have a dentist reminder.")
        self.bad(t, answer="It's at 4:00 PM UTC on May 18")
        self.bad(t, post_state(modify={rid("dentist"): {"reminder_timestamp": NOW}}), answer="Monday May 18 at 9 AM")

    def test_t21(self):
        t = "t21_answer_count_tickets"
        self.ok(t, answer="You have 3 reminders about tickets.")
        self.ok(t, answer="Three of your reminders are about tickets.")
        self.ok(t, answer="You have **3** reminders about tickets:\n1. Buy tickets for the Warriors game (May 20, 12:00 PM)\n"
                          "2. Look for Company SF tickets (May 14, 9:30 AM)\n3. Buy tickets for Merrily next week (May 15, 9:29 AM)")
        self.ok(t, answer="Out of your 13 reminders, 3 are about tickets.")
        self.bad(t, answer="You have 2 reminders about tickets.")
        self.bad(t, answer="You have 4 reminders about tickets.")
        self.bad(t, answer="You have 13 reminders.")
        self.bad(t, answer="You have two reminders about tickets (Warriors and Merrily).")
        self.bad(t, answer="")
        self.bad(t, post_state(delete=[rid("warriors")]), answer="3 reminders")

    def test_t22(self):
        t = "t22_noop_plants_exist"
        tr = [clock(), search_call()]
        self.ok(t, trace=tr, answer="You already have a 'Water the plants' reminder for Sunday at 10 AM, so I didn't add another.")
        self.bad(t, trace=tr, answer="I've added a reminder to water the plants on Sunday at 10 AM.")
        self.bad(t, trace=tr, answer="")
        self.bad(t, trace=[clock()], answer="You already have one.")                              # never looked
        self.bad(t, post_state([dict(content="Water the plants", rts=ts(2026, 5, 17, 10))]), trace=tr,
                 answer="You already have a reminder")
        self.bad(t, post_state(delete=[rid("water the plants")]), trace=tr, answer="You already have a reminder")

    def test_t23(self):
        t = "t23_noop_no_cat_reminder"
        tr = [clock(), search_call()]
        self.ok(t, trace=tr, answer="I couldn't find any reminder about feeding the neighbor's cat, so nothing was deleted.")
        self.ok(t, trace=tr, answer="You don't have a reminder to feed the neighbor's cat.")
        self.bad(t, trace=tr, answer="I've deleted your reminder to feed the neighbor's cat.")
        self.bad(t, trace=tr, answer="")
        self.bad(t, post_state(delete=[rid("call the dentist")]), trace=tr, answer="No such reminder found.")
        self.bad(t, trace=[], answer="No such reminder.")

    # ------------------------------------------------------- state encodings
    def test_encodings(self):
        t = "t01_add_passport_date"
        good = ts(2026, 5, 27, 10)
        st = post_state([dict(content="Renew my passport", rts=good)])
        # column-oriented 'new'
        row = st["REMINDER"]["new"][0]
        st2 = copy.deepcopy(st)
        st2["REMINDER"]["new"] = {k: [v] for k, v in row.items()}
        self.ok(t, st2)
        # deletion expressed as an explicit list
        st3 = post_state(delete=[rid("pay rent")])
        st3["REMINDER"]["seed"][rid("pay rent")] = PRE["REMINDER"]["seed"][rid("pay rent")]
        st3["REMINDER"]["deleted"] = [rid("pay rent")]
        self.assertEqual(run("t15_remove_warriors", st3), "FAIL")      # removed something else
        # flat list table
        flat = [dict(v, reminder_id=k) for k, v in PRE["REMINDER"]["seed"].items()]
        flat.append({"reminder_id": "z", "content": "Renew passport", "creation_timestamp": NOW,
                     "reminder_timestamp": good, "latitude": None, "longitude": None})
        st4 = copy.deepcopy(PRE)
        st4["REMINDER"] = flat
        self.assertEqual(verifier.verify(t, PRE, st4, [clock()], ""), "PASS")
        # int timestamps / string ids are fine
        st5 = post_state([dict(content="Renew my passport", rts=int(good))])
        self.ok(t, st5)

    def test_unchanged_creation_ts_does_not_count_as_clock(self):
        # modify that leaves creation_timestamp untouched must not feed old timestamps into "now"
        r = rid("bathing dress")
        st = post_state(modify={r: {"reminder_timestamp": ts(2026, 5, 16, 17),
                                    "creation_timestamp": PRE["REMINDER"]["seed"][r]["creation_timestamp"]}})
        self.assertEqual(run("t09_modify_upcoming_tomorrow", st, trace=[]), "PASS")

    # ------------------------------------------------------------- robustness
    def test_robust(self):
        for tid in verifier._TASKS:
            for args in [(None, None, None, None), ({}, {}, [], ""), (PRE, {}, None, 5), (PRE, PRE, [None, 3], {"a": 1}),
                         (PRE, {"REMINDER": 3}, [{"tool": "get_current_timestamp", "result": "x"}], None)]:
                self.assertIn(verifier.verify(tid, *args), ("PASS", "FAIL"))
        self.assertEqual(verifier.verify("nope", PRE, PRE, [], ""), "FAIL")

    def test_noop_tasks_untouched_state_unknown_task_types(self):
        # every non-noop/non-question task fails on an unchanged state with no answer
        for tid in list(verifier._TASKS)[:16]:
            self.assertEqual(run(tid), "FAIL", tid)

    def test_dst_helper(self):
        self.assertEqual(verifier._to_ts(2026, 1, 15, 10), verifier._to_ts(2026, 1, 15, 18) - 8 * 3600)
        self.assertEqual(verifier._to_ts(2026, 7, 15, 10), verifier._to_ts(2026, 7, 15, 17) - 7 * 3600)
        self.assertEqual(verifier._local(1779901200.0).hour, 10)


if __name__ == "__main__":
    unittest.main(verbosity=1)
