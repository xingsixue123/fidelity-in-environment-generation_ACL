"""Hand-made episode tests for verifier.py (not used by the grader)."""

import copy
import json
import os
import unittest

import verifier as V

SPEC = ("<data>/"
        "state_000.json")


def load_pre():
    with open(SPEC, "r", encoding="utf-8") as handle:
        return json.load(handle)


def add_row(content, due, lat=None, lon=None, creation=None):
    return {
        "content": content,
        "creation_timestamp": V.NOW if creation is None else creation,
        "reminder_timestamp": due,
        "latitude": lat,
        "longitude": lon,
    }


class EpisodeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not os.path.exists(SPEC):
            raise unittest.SkipTest("spec pre-state not available")
        cls.pre = load_pre()

    def with_new(self, *rows):
        post = copy.deepcopy(self.pre)
        post["REMINDER"]["new"] = [dict(row) for row in rows]
        return post

    def modified(self, rid, content=None, due=None, lat="keep", lon="keep"):
        post = copy.deepcopy(self.pre)
        row = post["REMINDER"]["seed"][rid]
        if content is not None:
            row["content"] = content
        if due is not None:
            row["reminder_timestamp"] = due
        if lat != "keep":
            row["latitude"] = lat
        if lon != "keep":
            row["longitude"] = lon
        row["creation_timestamp"] = V.NOW
        return post

    def removed(self, *rids):
        post = copy.deepcopy(self.pre)
        for rid in rids:
            del post["REMINDER"]["seed"][rid]
        return post

    def check(self, task, post, expected, answer=None):
        self.assertEqual(V.verify(task, self.pre, post, [], answer), expected)

    def test_add_tasks(self):
        self.check("t01_add_passport_date",
                   self.with_new(add_row("Renew my passport", V.T01_TIME)), "PASS")
        self.check("t02_add_tomorrow_5pm_milk",
                   self.with_new(add_row("Buy choc milk", V.T02_TIME)), "PASS")
        self.check("t03_add_weekday_recycling",
                   self.with_new(add_row("Take out the recycling", V.T03_TIME)), "PASS")
        self.check("t04_add_in_two_hours_laundry",
                   self.with_new(add_row("Move wash to drier", V.T04_TIME)), "PASS")
        self.check("t05_add_tomorrow_evening_grandma",
                   self.with_new(add_row("Phone grandmother", V.T05_HI)), "PASS")
        self.check("t05_add_tomorrow_evening_grandma",
                   self.with_new(add_row("Ring Nan", V.T05_LO)), "FAIL")
        self.check("t06_add_here_bike",
                   self.with_new(add_row("Lock up my bicycle", V.T06_TIME,
                                         37.334606, -122.009102)), "PASS")
        bathing = self.pre["REMINDER"]["seed"][V.BATHING]
        self.check("t07_add_same_place_swimsuit",
                   self.with_new(add_row("Take the swimsuit back", V.T07_TIME,
                                         bathing["latitude"],
                                         bathing["longitude"])), "PASS")
        self.check("t08_add_two_tuesday",
                   self.with_new(add_row("Pay the water bill", V.T08A_TIME),
                                 add_row("Call the plumber", V.T08B_TIME)), "PASS")

    def test_duplicate_or_extra_fails(self):
        row = add_row("Renew my passport", V.T01_TIME)
        self.check("t01_add_passport_date", self.with_new(row, row), "FAIL")
        self.check("t01_add_passport_date",
                   self.with_new(add_row("Renew my passport", V.T01_TIME,
                                         37.0, -122.0)), "FAIL")
        self.check("t22_noop_plants_exist",
                   self.with_new(add_row("Water the plants", V.T06_TIME)), "FAIL")

    def test_modify_tasks(self):
        self.check("t09_modify_upcoming_tomorrow",
                   self.modified(V.BATHING, due=V.T09_TIME), "PASS")
        self.check("t10_modify_saturday_mom_to_sunday",
                   self.modified(V.MOM_SAT, due=V.T10_TIME), "PASS")
        self.check("t11_modify_snooze_expense",
                   self.modified(V.EXPENSE, due=V.T11_TIME), "PASS")
        self.check("t11_modify_snooze_expense",
                   self.modified(V.EXPENSE, due=V.T11_TIME + 61), "FAIL")
        self.check("t12_modify_dentist_content",
                   self.modified(V.DENTIST,
                                 content="Call the dentist about my crown - no need to "
                                         "reschedule the cleaning"), "PASS")
        self.check("t12_modify_dentist_content",
                   self.modified(V.DENTIST,
                                 content="Call the dentist about my crown and reschedule "
                                         "the cleaning"), "FAIL")
        self.check("t13_modify_drycleaning_here",
                   self.modified(V.DRY, lat=37.334606, lon=-122.009102), "PASS")

    def test_non_target_write_fails(self):
        post = self.modified(V.EXPENSE, content="Submit expense report")
        self.check("t14_remove_upcoming", post, "FAIL")

    def test_remove_tasks(self):
        self.check("t14_remove_upcoming", self.removed(V.BATHING), "PASS")
        self.check("t15_remove_warriors", self.removed(V.WARRIORS), "PASS")
        self.check("t16_remove_gone_off",
                   self.removed(V.LIBRARY, V.COMPANY, V.MERRILY), "PASS")
        self.check("t16_remove_gone_off", self.removed(V.LIBRARY, V.COMPANY), "FAIL")

    def test_noop_tasks(self):
        self.check("t22_noop_plants_exist", self.pre, "PASS")
        self.check("t23_noop_no_cat_reminder", self.pre, "PASS")

    def test_question_tasks(self):
        self.check("t17_answer_upcoming", self.pre, "PASS",
                   "Your upcoming reminder is the navy bathing dress at 10:30 AM today.")
        self.check("t17_answer_upcoming", self.pre, "FAIL",
                   "Merrily already went off; your upcoming one is the navy bathing dress.")
        self.check("t17_answer_upcoming", self.pre, "PASS",
                   "The bathing dress is at 10:30 AM. Merrily already went off at 9:29 AM.")
        self.check("t18_answer_created_yesterday", self.pre, "PASS",
                   "The reminder you created yesterday is the Merrily tickets.")
        self.check("t18_answer_created_yesterday", self.pre, "FAIL",
                   "You created the Warriors tickets yesterday.")
        self.check("t19_answer_due_yesterday", self.pre, "PASS",
                   "You had the Company SF tickets yesterday.")
        self.check("t19_answer_due_yesterday", self.pre, "FAIL",
                   "You had the library books, not the Company SF tickets.")
        self.check("t20_answer_dentist_when", self.pre, "PASS",
                   "The dentist reminder is Monday, May 18 at 9:00 AM.")
        self.check("t20_answer_dentist_when", self.pre, "FAIL",
                   "The dentist reminder is Monday at 9am.")
        self.check("t20_answer_dentist_when", self.pre, "PASS",
                   "The dentist reminder is on 5/18 at 9:00 AM, created on Tuesday, "
                   "May 12 at 1:20 PM.")
        self.check("t21_answer_count_tickets", self.pre, "PASS",
                   "You have 3 ticket reminders: Warriors, Company SF, and Merrily.")
        self.check("t21_answer_count_tickets", self.pre, "FAIL",
                   "You have 2 or 3 reminders about tickets.")

    def test_question_state_must_not_change(self):
        post = self.modified(V.EXPENSE, content="Submit expense report")
        self.check("t17_answer_upcoming", post, "FAIL",
                   "Your upcoming reminder is the bathing dress at 10:30 AM.")

    def test_tampering_fails(self):
        for path in (("MESSAGING", 0, "content"),
                     ("SANDBOX", "rows"),
                     ("SETTING", 0, "latitude")):
            post = copy.deepcopy(self.pre)
            node = post
            for key in path[:-1]:
                node = node[key]
            node[path[-1]] = "tampered" if path[-1] == "content" else 999
            self.check("t01_add_passport_date", post, "FAIL")

    def test_malformed_inputs(self):
        self.assertEqual(V.verify("t01_add_passport_date", None, None, [], None), "FAIL")
        self.assertEqual(V.verify("no_such_task", self.pre, self.pre, [], None), "FAIL")
        self.assertEqual(V.verify("t01_add_passport_date", {}, {}, [], None), "FAIL")


if __name__ == "__main__":
    unittest.main(verbosity=2)
