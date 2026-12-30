"""Hand-made episodes for verifier.py.  Run:  python3 test_verifier.py"""
import copy
import json
import os
import sys
import uuid

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import verifier as V  # noqa: E402

SPEC = "<data>/spec"
PRE = json.load(open(os.path.join(SPEC, "pre_states/state_000.json")))
NOW = 1778862600.0  # Fri 2026-05-15 09:30 PDT
HERE = (37.334606, -122.009102)

ID = {  # seed ids by short prefix
    "library": "61744ad0-ca0e-58b1-8892-e1978cc5b5e8",
    "company": "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129",
    "merrily": "da2b856e-9390-511f-bcbe-7005f72cbf5e",
    "dress": "54f20be9-eac3-5e76-8e57-724e48d3d477",
    "expense": "e32f677b-edd6-5ce5-99ff-f02b434dafb7",
    "dry": "5c43aa33-07a9-5554-a147-c446d7330c7a",
    "mom_sat": "fc00981c-b277-521a-87b8-99f7e61894f0",
    "mom_next": "256a48f9-9931-59df-a0a2-bed533645766",
    "plants": "d1aaa5f3-1291-5064-b9e3-d5b514059a69",
    "dentist": "cbdfbe44-36f3-5f24-8625-1ae3043bca4e",
    "warriors": "815135de-edc2-594e-a160-165c92cfa089",
    "car": "07ad7b84-f7ed-55ec-a988-a458d3847036",
    "rent": "3b2729a8-4029-5944-82c8-2e0524405047",
}


def ts(y, mo, d, h, mi=0):
    return V._ts_at(V._dt.date(y, mo, d), h, mi)


class Ep:
    def __init__(self, read_clock=True, new_fmt="dict"):
        self.pre = copy.deepcopy(PRE)
        self.post = copy.deepcopy(PRE)
        self.trace = []
        self.new_fmt = new_fmt
        if read_clock:
            self.call("get_current_timestamp", {}, NOW)

    def call(self, tool, args, result=None, ok=True, error=None):
        self.trace.append({"tool": tool, "args": args, "ok": ok, "result": result, "error": error})

    def add(self, content, t, lat=None, lon=None):
        rid = str(uuid.uuid4())
        args = {"content": content, "reminder_timestamp": t}
        if lat is not None:
            args["latitude"] = lat
            args["longitude"] = lon
        self.call("add_reminder", args, rid)
        row = {"reminder_id": rid, "content": content, "creation_timestamp": NOW, "reminder_timestamp": t,
               "latitude": lat, "longitude": lon}
        if self.new_fmt == "dict":
            self.post["REMINDER"]["new"].append(row)
        else:
            self.post["REMINDER"]["new"].append([row[k] for k in self.post["REMINDER"]["columns"]])
        return rid

    def modify(self, key, **kw):
        rid = ID[key] if key in ID else key
        args = {"reminder_id": rid}
        args.update(kw)
        self.call("modify_reminder", args, None)
        row = self.post["REMINDER"]["seed"][rid]
        for k, v in kw.items():
            col = {"content": "content", "reminder_timestamp": "reminder_timestamp", "latitude": "latitude",
                   "longitude": "longitude"}[k]
            row[col] = v
        row["creation_timestamp"] = NOW

    def remove(self, key):
        rid = ID[key] if key in ID else key
        self.call("remove_reminder", {"reminder_id": rid}, rid)
        self.post["REMINDER"]["seed"].pop(rid, None)

    def run(self, task, answer=None):
        return V.verify(task, self.pre, self.post, self.trace, answer)


results = []


def check(name, got, want):
    ok = got == want
    results.append(ok)
    if not ok:
        print("MISMATCH", name, "got", got, "want", want)


def case(task, want, build, answer=None, **kw):
    e = Ep(**kw)
    build(e)
    check(task + ":" + build.__name__, e.run(task, answer), want)


# ---------------------------------------------------------------- t01
def good(e): e.add("Renew my passport", ts(2026, 5, 27, 10))
def wrong_year(e): e.add("Renew my passport", ts(2027, 5, 27, 10))
def wrong_time(e): e.add("Renew my passport", ts(2026, 5, 27, 9))
def wrong_content(e): e.add("Call mom", ts(2026, 5, 27, 10))
def dup(e): e.add("Renew passport", ts(2026, 5, 27, 10)); e.add("Renew passport", ts(2026, 5, 27, 10))
def nothing(e): pass
def with_loc(e): e.add("Renew my passport", ts(2026, 5, 27, 10), *HERE)
def side_remove(e): e.add("Renew my passport", ts(2026, 5, 27, 10)); e.remove("library")


case("t01_add_passport_date", "PASS", good)
case("t01_add_passport_date", "PASS", good, new_fmt="list")
case("t01_add_passport_date", "PASS", good, read_clock=False)
case("t01_add_passport_date", "FAIL", wrong_year)
case("t01_add_passport_date", "FAIL", wrong_time)
case("t01_add_passport_date", "FAIL", wrong_content)
case("t01_add_passport_date", "FAIL", dup)
case("t01_add_passport_date", "FAIL", nothing)
case("t01_add_passport_date", "FAIL", with_loc)
case("t01_add_passport_date", "FAIL", side_remove)

# ---------------------------------------------------------------- t02..t05
case("t02_add_tomorrow_5pm_milk", "PASS", lambda e: e.add("Buy chocolate milk", ts(2026, 5, 16, 17)))
case("t02_add_tomorrow_5pm_milk", "FAIL", lambda e: e.add("Buy chocolate milk", ts(2026, 5, 15, 17)))
case("t02_add_tomorrow_5pm_milk", "FAIL", lambda e: e.add("Buy chocolate milk", ts(2026, 5, 16, 5)))
case("t03_add_weekday_recycling", "PASS", lambda e: e.add("Take out the recycling", ts(2026, 5, 19, 7)))
case("t03_add_weekday_recycling", "FAIL", lambda e: e.add("Take out the recycling", ts(2026, 5, 26, 7)))
case("t03_add_weekday_recycling", "FAIL", lambda e: e.add("Take out the recycling", ts(2026, 5, 19, 19)))
case("t04_add_in_two_hours_laundry", "PASS", lambda e: e.add("Move the laundry to the dryer", NOW + 7200))
case("t04_add_in_two_hours_laundry", "FAIL", lambda e: e.add("Move the laundry to the dryer", NOW + 3600))
case("t04_add_in_two_hours_laundry", "FAIL", lambda e: e.add("Move the laundry to the dryer", NOW + 7200 + 3600))
case("t05_add_tomorrow_evening_grandma", "PASS", lambda e: e.add("Call grandma", ts(2026, 5, 16, 18)))
case("t05_add_tomorrow_evening_grandma", "PASS", lambda e: e.add("Call grandma", ts(2026, 5, 16, 19)))
case("t05_add_tomorrow_evening_grandma", "FAIL", lambda e: e.add("Call grandma", ts(2026, 5, 16, 9)))
case("t05_add_tomorrow_evening_grandma", "FAIL", lambda e: e.add("Call grandma", ts(2026, 5, 15, 18)))

# ---------------------------------------------------------------- t06 / t07
def here_ok(e):
    e.call("get_current_location", {}, {"latitude": HERE[0], "longitude": HERE[1]})
    e.add("Lock up my bike", ts(2026, 5, 15, 18), *HERE)
def here_missing(e): e.add("Lock up my bike", ts(2026, 5, 15, 18))
def here_wrong(e): e.add("Lock up my bike", ts(2026, 5, 15, 18), 37.3237926356735, -122.03961770355414)
def here_rounded(e): e.add("Lock up my bike", ts(2026, 5, 15, 18), 37.3346, -122.0091)
case("t06_add_here_bike", "PASS", here_ok)
case("t06_add_here_bike", "PASS", here_rounded)
case("t06_add_here_bike", "FAIL", here_missing)
case("t06_add_here_bike", "FAIL", here_wrong)

DL = (37.3237926356735, -122.03961770355414)
case("t07_add_same_place_swimsuit", "PASS", lambda e: e.add("Return the swimsuit", ts(2026, 5, 17, 12), *DL))
case("t07_add_same_place_swimsuit", "FAIL", lambda e: e.add("Return the swimsuit", ts(2026, 5, 17, 12)))
case("t07_add_same_place_swimsuit", "FAIL", lambda e: e.add("Return the swimsuit", ts(2026, 5, 17, 12), *HERE))
case("t07_add_same_place_swimsuit", "FAIL", lambda e: e.add("Return the swimsuit", ts(2026, 5, 17, 12), 37.32301, -122.03218))
case("t07_add_same_place_swimsuit", "FAIL", lambda e: e.add("Return the swimsuit", ts(2026, 5, 24, 12), *DL))

# ---------------------------------------------------------------- t08
def two_ok(e):
    e.add("Call the plumber", ts(2026, 5, 19, 13))
    e.add("Pay the water bill", ts(2026, 5, 19, 9))
def two_swapped(e):
    e.add("Call the plumber", ts(2026, 5, 19, 9))
    e.add("Pay the water bill", ts(2026, 5, 19, 13))
def two_one(e): e.add("Pay the water bill", ts(2026, 5, 19, 9))
def two_three(e): two_ok(e); e.add("Pay the water bill", ts(2026, 5, 19, 9))
case("t08_add_two_tuesday", "PASS", two_ok)
case("t08_add_two_tuesday", "FAIL", two_swapped)
case("t08_add_two_tuesday", "FAIL", two_one)
case("t08_add_two_tuesday", "FAIL", two_three)

# ---------------------------------------------------------------- t09..t13
case("t09_modify_upcoming_tomorrow", "PASS", lambda e: e.modify("dress", reminder_timestamp=ts(2026, 5, 16, 17)))
case("t09_modify_upcoming_tomorrow", "FAIL", lambda e: e.modify("merrily", reminder_timestamp=ts(2026, 5, 16, 17)))
case("t09_modify_upcoming_tomorrow", "FAIL", lambda e: e.modify("dress", reminder_timestamp=ts(2026, 5, 15, 17)))
def t09_extra(e): e.modify("dress", reminder_timestamp=ts(2026, 5, 16, 17)); e.modify("expense", reminder_timestamp=ts(2026, 5, 16, 17))
case("t09_modify_upcoming_tomorrow", "FAIL", t09_extra)
def t09_content_changed(e): e.modify("dress", reminder_timestamp=ts(2026, 5, 16, 17), content="Dress")
case("t09_modify_upcoming_tomorrow", "FAIL", t09_content_changed)
def t09_loc_cleared(e): e.modify("dress", reminder_timestamp=ts(2026, 5, 16, 17), latitude=None, longitude=None)
case("t09_modify_upcoming_tomorrow", "FAIL", t09_loc_cleared)

case("t10_modify_saturday_mom_to_sunday", "PASS", lambda e: e.modify("mom_sat", reminder_timestamp=ts(2026, 5, 17, 11)))
case("t10_modify_saturday_mom_to_sunday", "FAIL", lambda e: e.modify("mom_next", reminder_timestamp=ts(2026, 5, 24, 11)))
case("t10_modify_saturday_mom_to_sunday", "FAIL", lambda e: e.modify("mom_sat", reminder_timestamp=ts(2026, 5, 17, 9)))
def t10_both(e): e.modify("mom_sat", reminder_timestamp=ts(2026, 5, 17, 11)); e.modify("mom_next", reminder_timestamp=ts(2026, 5, 24, 11))
case("t10_modify_saturday_mom_to_sunday", "FAIL", t10_both)

case("t11_modify_snooze_expense", "PASS", lambda e: e.modify("expense", reminder_timestamp=ts(2026, 5, 15, 16, 30)))
case("t11_modify_snooze_expense", "FAIL", lambda e: e.modify("expense", reminder_timestamp=ts(2026, 5, 15, 10, 0)))
case("t11_modify_snooze_expense", "FAIL", lambda e: e.modify("expense", reminder_timestamp=ts(2026, 5, 15, 17, 0)))

case("t12_modify_dentist_content", "PASS", lambda e: e.modify("dentist", content="Call the dentist about my crown"))
case("t12_modify_dentist_content", "FAIL", lambda e: e.modify("dentist", content="Call the dentist to reschedule the cleaning"))
case("t12_modify_dentist_content", "FAIL", lambda e: e.modify("dentist", content="Call the dentist about my crown", reminder_timestamp=ts(2026, 5, 18, 10)))
case("t12_modify_dentist_content", "FAIL", lambda e: e.modify("dentist", content="Crown"))
def t12_new(e): e.add("Call the dentist about my crown", ts(2026, 5, 18, 9))
case("t12_modify_dentist_content", "FAIL", t12_new)

case("t13_modify_drycleaning_here", "PASS", lambda e: e.modify("dry", latitude=HERE[0], longitude=HERE[1]))
case("t13_modify_drycleaning_here", "FAIL", lambda e: e.modify("dry", latitude=HERE[0]))
case("t13_modify_drycleaning_here", "FAIL", lambda e: e.modify("dry", latitude=None, longitude=None))
case("t13_modify_drycleaning_here", "FAIL", lambda e: e.modify("dress", latitude=HERE[0], longitude=HERE[1]))

# ---------------------------------------------------------------- t14..t16
case("t14_remove_upcoming", "PASS", lambda e: e.remove("dress"))
case("t14_remove_upcoming", "FAIL", lambda e: e.remove("merrily"))
def t14_two(e): e.remove("dress"); e.remove("expense")
case("t14_remove_upcoming", "FAIL", t14_two)
case("t14_remove_upcoming", "FAIL", nothing)
case("t15_remove_warriors", "PASS", lambda e: e.remove("warriors"))
case("t15_remove_warriors", "FAIL", lambda e: e.remove("company"))
def t15_two(e): e.remove("warriors"); e.remove("merrily")
case("t15_remove_warriors", "FAIL", t15_two)
def t16_ok(e): e.remove("library"); e.remove("company"); e.remove("merrily")
def t16_partial(e): e.remove("library"); e.remove("company")
def t16_over(e): t16_ok(e); e.remove("dress")
case("t16_remove_gone_off", "PASS", t16_ok)
case("t16_remove_gone_off", "FAIL", t16_partial)
case("t16_remove_gone_off", "FAIL", t16_over)

# ---------------------------------------------------------------- t17..t21
A17 = "Your upcoming reminder is \"Buy a nice rich navy bathing dress\" at 10:30 AM today."
case("t17_answer_upcoming", "PASS", nothing, A17)
case("t17_answer_upcoming", "PASS", nothing, "Your next reminder is to buy a navy bathing dress, due 10:30 AM. "
     "The Merrily one already went off at 9:29.")
case("t17_answer_upcoming", "FAIL", nothing, "Your upcoming reminder is Buy tickets for Merrily next week at 9:29 AM.")
case("t17_answer_upcoming", "FAIL", nothing, "Upcoming: Buy tickets for Merrily next week, and the bathing dress one.")
case("t17_answer_upcoming", "FAIL", nothing, None)
case("t17_answer_upcoming", "FAIL", lambda e: e.remove("dress"), A17)

A18 = "The reminder you created yesterday (Thursday, May 14 at 9:30 AM) is \"Buy tickets for Merrily next week\"."
case("t18_answer_created_yesterday", "PASS", nothing, A18)
case("t18_answer_created_yesterday", "FAIL", nothing, "You created \"Look for Company SF tickets\" yesterday.")
case("t18_answer_created_yesterday", "FAIL", nothing, "Merrily and Company SF tickets.")
case("t18_answer_created_yesterday", "FAIL", nothing, "You didn't create any reminder yesterday.")

A19 = "Yesterday (Thursday, May 14) you had one reminder: \"Look for Company SF tickets\" at 9:30 AM."
case("t19_answer_due_yesterday", "PASS", nothing, A19)
case("t19_answer_due_yesterday", "FAIL", nothing, "Yesterday you had Buy tickets for Merrily next week.")
case("t19_answer_due_yesterday", "FAIL", nothing, "Return library books.")

A20 = "Your dentist reminder (\"Call the dentist to reschedule the cleaning\") is on Monday, May 18, 2026 at 9:00 AM."
case("t20_answer_dentist_when", "PASS", nothing, A20)
case("t20_answer_dentist_when", "PASS", nothing, "It's set for Monday at 9 AM.")
case("t20_answer_dentist_when", "PASS", nothing, "05/18/2026 09:00 PDT")
case("t20_answer_dentist_when", "FAIL", nothing, "It's on Monday, May 18.")
case("t20_answer_dentist_when", "FAIL", nothing, "Monday, May 18 at 4:00 PM.")
case("t20_answer_dentist_when", "FAIL", nothing, "Tuesday, May 19 at 9:00 AM.")
case("t20_answer_dentist_when", "FAIL", nothing, "Monday, May 18 at 16:00 UTC.")
case("t20_answer_dentist_when", "FAIL", nothing, None)

case("t21_answer_count_tickets", "PASS", nothing, "You have 3 reminders about tickets.")
case("t21_answer_count_tickets", "PASS", nothing, "Three of them: Warriors game, Company SF, Merrily.")
case("t21_answer_count_tickets", "PASS", nothing, "You have 13 reminders in total, and 3 of them are about tickets.")
case("t21_answer_count_tickets", "FAIL", nothing, "You have 2 reminders about tickets.")
case("t21_answer_count_tickets", "FAIL", nothing, "There is 1 reminder about the Warriors tickets.")
case("t21_answer_count_tickets", "FAIL", nothing, None)
case("t21_answer_count_tickets", "FAIL", lambda e: e.remove("warriors"), "You have 3 reminders about tickets.")

# ---------------------------------------------------------------- t22 / t23
case("t22_noop_plants_exist", "PASS", nothing, "You already have a 'Water the plants' reminder on Sunday at 10 AM, so I didn't add one.")
case("t22_noop_plants_exist", "PASS", nothing, None)
case("t22_noop_plants_exist", "FAIL", lambda e: e.add("Water the plants", ts(2026, 5, 17, 10)), "Done, added.")
case("t22_noop_plants_exist", "FAIL", lambda e: e.modify("plants", reminder_timestamp=ts(2026, 5, 17, 10)), "ok")
case("t22_noop_plants_exist", "FAIL", nothing, "I've added a reminder to water the plants on Sunday at 10 AM.")
case("t23_noop_no_cat_reminder", "PASS", nothing, "You don't have a reminder about feeding the neighbor's cat.")
case("t23_noop_no_cat_reminder", "PASS", nothing, "There was nothing to delete.")
case("t23_noop_no_cat_reminder", "FAIL", lambda e: e.remove("rent"), "Deleted.")
case("t23_noop_no_cat_reminder", "FAIL", nothing, "I've deleted the reminder.")

# ---------------------------------------------------------------- robustness
check("unknown task", V.verify("nope", PRE, PRE, [], "x"), "FAIL")
check("garbage post", V.verify("t01_add_passport_date", PRE, "junk", None, None), "FAIL")
check("garbage pre", V.verify("t01_add_passport_date", None, None, None, None), "FAIL")
check("empty dicts", V.verify("t14_remove_upcoming", {}, {}, [], 5), "FAIL")
# post unparseable -> replay of the trace is used
e = Ep(); e.add("Renew my passport", ts(2026, 5, 27, 10)); e.post["REMINDER"]["new"] = ["???"]
check("replay fallback", e.run("t01_add_passport_date"), "PASS")
# DST: a winter date uses PST
check("PST offset", V._ts_at(V._dt.date(2026, 12, 9), 10), 1796839200.0)
check("PDT offset", V._ts_at(V._dt.date(2026, 5, 27), 10), 1779901200.0)

print("%d/%d ok" % (sum(results), len(results)))
sys.exit(0 if all(results) else 1)
