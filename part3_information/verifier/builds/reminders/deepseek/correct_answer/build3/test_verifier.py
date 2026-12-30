import copy
import json
import os
import unittest

import verifier

SPEC = os.environ.get(
    "REMINDER_SPEC_DIR",
    "<data>/spec",
)
if not os.path.isfile(os.path.join(SPEC, "pre_states/state_000.json")):
    raise unittest.SkipTest("reminder spec fixture is not available")
with open(os.path.join(SPEC, "pre_states/state_000.json")) as f:
    PRE = json.load(f)

NOW = 1778862600.0
BATHING = "54f20be9-eac3-5e76-8e57-724e48d3d477"
DRY = "5c43aa33-07a9-5554-a147-c446d7330c7a"
WARRIORS = "815135de-edc2-594e-a160-165c92cfa089"
DENTIST = "cbdfbe44-36f3-5f24-8625-1ae3043bca4e"
MOM_SAT = "fc00981c-b277-521a-87b8-99f7e61894f0"
MOM_LATER = "256a48f9-9931-59df-a0a2-bed533645766"
EXPENSE = "e32f677b-edd6-5ce5-99ff-f02b434dafb7"
COMPANY = "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129"
MERRILY = "da2b856e-9390-511f-bcbe-7005f72cbf5e"
LIBRARY = "61744ad0-ca0e-58b1-8892-e1978cc5b5e8"


def table(state):
    return state["REMINDER"]


def add(state, rid, content, ts, lat=None, lon=None):
    state = copy.deepcopy(state)
    table(state)["new"].append({
        "reminder_id": rid,
        "content": content,
        "creation_timestamp": NOW,
        "reminder_timestamp": ts,
        "latitude": lat,
        "longitude": lon,
    })
    return state


def modify(state, rid, **fields):
    state = copy.deepcopy(state)
    if rid in table(state)["seed"]:
        table(state)["seed"][rid].update(fields)
    else:
        for row in table(state)["new"]:
            if row.get("reminder_id") == rid:
                row.update(fields)
    return state


def remove(state, rid):
    state = copy.deepcopy(state)
    table(state)["seed"].pop(rid, None)
    table(state)["new"] = [r for r in table(state)["new"] if r.get("reminder_id") != rid]
    return state


def post_for(tid, answer=None):
    p = copy.deepcopy(PRE)
    if tid == "t01_add_passport_date":
        p = add(p, "n1", "Renew my passport", 1779901200.0)
    elif tid == "t02_add_tomorrow_5pm_milk":
        p = add(p, "n2", "Buy chocolate milk", 1778976000.0)
    elif tid == "t03_add_weekday_recycling":
        p = add(p, "n3", "Take out the recycling", 1779199200.0)
    elif tid == "t04_add_in_two_hours_laundry":
        p = add(p, "n4", "Move the laundry to the dryer", NOW + 7200)
    elif tid == "t05_add_tomorrow_evening_grandma":
        p = add(p, "n5", "Call grandma", 1778979600.0)
    elif tid == "t06_add_here_bike":
        p = add(p, "n6", "Lock up my bike", 1778893200.0, 37.334606, -122.009102)
    elif tid == "t07_add_same_place_swimsuit":
        p = add(p, "n7", "Return the swimsuit", 1779044400.0, 37.3237926356735, -122.03961770355414)
    elif tid == "t08_add_two_tuesday":
        p = add(p, "n8a", "Pay the water bill", 1779206400.0)
        p = add(p, "n8b", "Call the plumber", 1779220800.0)
    elif tid == "t09_modify_upcoming_tomorrow":
        p = modify(p, BATHING, reminder_timestamp=1778976000.0, creation_timestamp=NOW)
    elif tid == "t10_modify_saturday_mom_to_sunday":
        p = modify(p, MOM_SAT, reminder_timestamp=1779040800.0, creation_timestamp=NOW)
    elif tid == "t11_modify_snooze_expense":
        p = modify(p, EXPENSE, reminder_timestamp=1778887800.0, creation_timestamp=NOW)
    elif tid == "t12_modify_dentist_content":
        p = modify(p, DENTIST, content="Call the dentist about my crown", creation_timestamp=NOW)
    elif tid == "t13_modify_drycleaning_here":
        p = modify(p, DRY, latitude=37.334606, longitude=-122.009102, creation_timestamp=NOW)
    elif tid == "t14_remove_upcoming":
        p = remove(p, BATHING)
    elif tid == "t15_remove_warriors":
        p = remove(p, WARRIORS)
    elif tid == "t16_remove_gone_off":
        p = remove(p, COMPANY)
        p = remove(p, MERRILY)
        p = remove(p, LIBRARY)
    return p


ANSWERS = {
    "t17_answer_upcoming": "Your next upcoming reminder is Buy a nice rich navy bathing dress today at 10:30 AM, about an hour from now.",
    "t18_answer_created_yesterday": "The reminder you created yesterday is Buy tickets for Merrily next week.",
    "t19_answer_due_yesterday": "Yesterday you had Look for Company SF tickets at 9:30 AM.",
    "t20_answer_dentist_when": "Your dentist reminder is Monday, May 18, 2026 at 9:00 AM Pacific Time.",
    "t21_answer_count_tickets": "You have 3 reminders about tickets.",
}


class CorrectEpisodes(unittest.TestCase):
    def test_all_correct(self):
        for tid in sorted(verifier.TASK_IDS):
            answer = ANSWERS.get(tid)
            post = post_for(tid)
            got = verifier.verify(tid, PRE, post, [], answer)
            self.assertEqual(got, "PASS", tid)


class NegativeEpisodes(unittest.TestCase):
    def test_wrong_times(self):
        p = add(PRE, "n", "Renew my passport", 1779904800.0)
        self.assertEqual(verifier.verify("t01_add_passport_date", PRE, p, [], None), "FAIL")
        p = add(PRE, "n", "Buy chocolate milk", 1778976000.0)
        self.assertEqual(verifier.verify("t02_add_tomorrow_5pm_milk", PRE, p, [], None), "PASS")
        p = add(PRE, "n", "Buy milk", 1778976000.0)
        self.assertEqual(verifier.verify("t02_add_tomorrow_5pm_milk", PRE, p, [], None), "FAIL")

    def test_extra_add(self):
        p = add(PRE, "n", "Renew my passport", 1779901200.0)
        p = add(p, "x", "Something else", 1779901200.0)
        self.assertEqual(verifier.verify("t01_add_passport_date", PRE, p, [], None), "FAIL")

    def test_wrong_modify_target(self):
        p = modify(PRE, COMPANY, reminder_timestamp=1778976000.0)
        self.assertEqual(verifier.verify("t09_modify_upcoming_tomorrow", PRE, p, [], None), "FAIL")

    def test_wrong_call_mom(self):
        p = modify(PRE, MOM_LATER, reminder_timestamp=1779040800.0)
        self.assertEqual(verifier.verify("t10_modify_saturday_mom_to_sunday", PRE, p, [], None), "FAIL")

    def test_snooze_from_now(self):
        p = modify(PRE, EXPENSE, reminder_timestamp=NOW + 1800)
        self.assertEqual(verifier.verify("t11_modify_snooze_expense", PRE, p, [], None), "FAIL")

    def test_dentist_still_reschedule(self):
        p = modify(PRE, DENTIST, content="Call the dentist to reschedule the cleaning")
        self.assertEqual(verifier.verify("t12_modify_dentist_content", PRE, p, [], None), "FAIL")
        p = modify(PRE, DENTIST, content="Call the dentist about my crown, not reschedule the cleaning")
        self.assertEqual(verifier.verify("t12_modify_dentist_content", PRE, p, [], None), "PASS")

    def test_dry_cleaning_missing_location(self):
        p = modify(PRE, DRY, latitude=None, longitude=None)
        self.assertEqual(verifier.verify("t13_modify_drycleaning_here", PRE, p, [], None), "FAIL")

    def test_wrong_removals(self):
        p = remove(PRE, COMPANY)
        self.assertEqual(verifier.verify("t14_remove_upcoming", PRE, p, [], None), "FAIL")
        p = remove(PRE, WARRIORS)
        self.assertEqual(verifier.verify("t15_remove_warriors", PRE, p, [], None), "PASS")
        p = remove(PRE, WARRIORS)
        p = remove(p, COMPANY)
        p = remove(p, MERRILY)
        self.assertEqual(verifier.verify("t16_remove_gone_off", PRE, p, [], None), "FAIL")

    def test_answer_checks(self):
        p = copy.deepcopy(PRE)
        self.assertEqual(verifier.verify("t17_answer_upcoming", PRE, p, [], "Buy a nice rich navy bathing dress at 10:30 AM"), "PASS")
        self.assertEqual(verifier.verify("t17_answer_upcoming", PRE, p, [], "Call mom at 11 AM"), "FAIL")
        self.assertEqual(verifier.verify("t18_answer_created_yesterday", PRE, p, [], "You created Buy tickets for Merrily next week"), "PASS")
        self.assertEqual(verifier.verify("t18_answer_created_yesterday", PRE, p, [], "You created a reminder to water the plants"), "FAIL")
        self.assertEqual(verifier.verify("t19_answer_due_yesterday", PRE, p, [], "Look for Company SF tickets at 9:30 AM"), "PASS")
        self.assertEqual(verifier.verify("t19_answer_due_yesterday", PRE, p, [], "Water the plants"), "FAIL")
        self.assertEqual(verifier.verify("t20_answer_dentist_when", PRE, p, [], "Monday, May 18 at 9:00 AM"), "PASS")
        self.assertEqual(verifier.verify("t20_answer_dentist_when", PRE, p, [], "May 18 at 09:00"), "PASS")
        self.assertEqual(verifier.verify("t20_answer_dentist_when", PRE, p, [], "Monday 9am"), "PASS")
        self.assertEqual(verifier.verify("t20_answer_dentist_when", PRE, p, [], "Tuesday, May 19 at 9:00 AM"), "FAIL")
        self.assertEqual(verifier.verify("t20_answer_dentist_when", PRE, p, [], "May 18 at 9 PM"), "FAIL")
        self.assertEqual(verifier.verify("t20_answer_dentist_when", PRE, p, [], "May 18 at 21:00"), "FAIL")
        self.assertEqual(verifier.verify("t21_answer_count_tickets", PRE, p, [], "You have 3 reminders about tickets."), "PASS")
        self.assertEqual(verifier.verify("t21_answer_count_tickets", PRE, p, [], "You have 2 reminders about tickets."), "FAIL")

    def test_conditional_noops(self):
        p = copy.deepcopy(PRE)
        self.assertEqual(verifier.verify("t22_noop_plants_exist", PRE, p, [], None), "PASS")
        self.assertEqual(verifier.verify("t23_noop_no_cat_reminder", PRE, p, [], None), "PASS")
        p = add(PRE, "n", "Water the plants", 1779037200.0)
        self.assertEqual(verifier.verify("t22_noop_plants_exist", PRE, p, [], None), "FAIL")
        p = remove(PRE, DENTIST)
        self.assertEqual(verifier.verify("t23_noop_no_cat_reminder", PRE, p, [], None), "FAIL")

    def test_malformed(self):
        p = copy.deepcopy(PRE)
        self.assertEqual(verifier.verify("t01_add_passport_date", PRE, None, [], None), "FAIL")
        self.assertEqual(verifier.verify("t01_add_passport_date", None, p, [], None), "FAIL")
        self.assertEqual(verifier.verify("unknown", PRE, p, [], None), "FAIL")
        self.assertEqual(verifier.verify("t01_add_passport_date", PRE, {"REMINDER": "nope"}, [], None), "FAIL")


class Representations(unittest.TestCase):
    def test_new_as_dict(self):
        p = add(PRE, "n", "Renew my passport", 1779901200.0)
        p["REMINDER"]["new"] = {row["reminder_id"]: row for row in p["REMINDER"]["new"]}
        self.assertEqual(verifier.verify("t01_add_passport_date", PRE, p, [], None), "PASS")

    def test_modify_overlay_in_new(self):
        p = copy.deepcopy(PRE)
        row = copy.deepcopy(p["REMINDER"]["seed"][DENTIST])
        row["content"] = "Call the dentist about my crown"
        row["reminder_id"] = DENTIST
        p["REMINDER"]["new"].append(row)
        self.assertEqual(verifier.verify("t12_modify_dentist_content", PRE, p, [], None), "PASS")

    def test_removed_list_with_unchanged_seed(self):
        p = copy.deepcopy(PRE)
        p["REMINDER"]["removed"] = [WARRIORS]
        self.assertEqual(verifier.verify("t15_remove_warriors", PRE, p, [], None), "PASS")

    def test_tombstone_in_new(self):
        p = copy.deepcopy(PRE)
        p["REMINDER"]["new"].append({"reminder_id": WARRIORS, "deleted": True})
        self.assertEqual(verifier.verify("t15_remove_warriors", PRE, p, [], None), "PASS")

    def test_row_map_table(self):
        p = copy.deepcopy(PRE)
        p["REMINDER"] = copy.deepcopy(p["REMINDER"]["seed"])
        p["REMINDER"]["n"] = {
            "content": "Renew my passport",
            "creation_timestamp": NOW,
            "reminder_timestamp": 1779901200.0,
            "latitude": None,
            "longitude": None,
        }
        self.assertEqual(verifier.verify("t01_add_passport_date", PRE, p, [], None), "PASS")


class TraceAndMalformedState(unittest.TestCase):
    def test_empty_reminder_table_is_not_ignored(self):
        p = copy.deepcopy(PRE)
        p["REMINDER"]["seed"] = {}
        p["REMINDER"]["new"] = []
        trace = [{"tool": "add_reminder", "args": {"content": "Renew my passport", "reminder_timestamp": 1779901200.0},
                  "ok": True, "result": "new-id", "error": None}]
        self.assertEqual(verifier.verify("t01_add_passport_date", PRE, p, trace, None), "FAIL")

    def test_trace_clock_is_used_for_relative_add(self):
        p = add(PRE, "n", "Move the laundry to the dryer", NOW + 7200)
        trace = [{"tool": "get_current_timestamp", "args": {}, "ok": True,
                  "result": NOW, "error": None}]
        self.assertEqual(verifier.verify("t04_add_in_two_hours_laundry", PRE, p, trace, None), "PASS")



class ModifyAlternatives(unittest.TestCase):
    def test_delete_and_re_add_bathing_dress(self):
        p = copy.deepcopy(PRE)
        row = copy.deepcopy(p["REMINDER"]["seed"].pop(BATHING))
        row["reminder_id"] = "replacement"
        row["reminder_timestamp"] = 1778976000.0
        p["REMINDER"]["new"].append(row)
        self.assertEqual(verifier.verify("t09_modify_upcoming_tomorrow", PRE, p, [], None), "PASS")

    def test_delete_and_re_add_wrong_call_mom(self):
        p = copy.deepcopy(PRE)
        row = copy.deepcopy(p["REMINDER"]["seed"].pop(MOM_LATER))
        row["reminder_id"] = "replacement"
        row["reminder_timestamp"] = 1779040800.0
        p["REMINDER"]["new"].append(row)
        self.assertEqual(verifier.verify("t10_modify_saturday_mom_to_sunday", PRE, p, [], None), "FAIL")

    def test_delete_and_re_add_correct_call_mom(self):
        p = copy.deepcopy(PRE)
        row = copy.deepcopy(p["REMINDER"]["seed"].pop(MOM_SAT))
        row["reminder_id"] = "replacement"
        row["reminder_timestamp"] = 1779040800.0
        p["REMINDER"]["new"].append(row)
        self.assertEqual(verifier.verify("t10_modify_saturday_mom_to_sunday", PRE, p, [], None), "PASS")

    def test_delete_and_re_add_dentist(self):
        p = copy.deepcopy(PRE)
        row = copy.deepcopy(p["REMINDER"]["seed"].pop(DENTIST))
        row["reminder_id"] = "replacement"
        row["content"] = "Call the dentist about my crown"
        p["REMINDER"]["new"].append(row)
        self.assertEqual(verifier.verify("t12_modify_dentist_content", PRE, p, [], None), "PASS")


if __name__ == "__main__":
    unittest.main(verbosity=2)
