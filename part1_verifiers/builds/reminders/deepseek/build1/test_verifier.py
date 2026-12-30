"""Hand-made episode tests for verifier.py (not used by the grader)."""

import copy
import json
import os
import unittest
from datetime import datetime

import verifier

SPEC = os.environ.get(
    "SPEC_DIR",
    os.path.join(os.path.dirname(os.path.abspath(__file__)),
                 "..", "..", "..", "..", "spec"),
)
PRE = json.load(open(os.path.join(SPEC, "pre_states", "state_000.json")))


def ts(*args):
    return datetime(*args, tzinfo=verifier.TZ).timestamp()


def add(content, timestamp, **kwargs):
    return {"tool": "add_reminder",
            "args": {"content": content, "reminder_timestamp": timestamp, **kwargs},
            "ok": True, "result": "id-" + content, "error": None}


def modify(reminder_id, **kwargs):
    return {"tool": "modify_reminder",
            "args": {"reminder_id": reminder_id, **kwargs},
            "ok": True, "result": reminder_id, "error": None}


def remove(reminder_id):
    return {"tool": "remove_reminder",
            "args": {"reminder_id": reminder_id},
            "ok": True, "result": reminder_id, "error": None}


DRESS = "54f20be9-eac3-5e76-8e57-724e48d3d477"


CASES = {
    "t01_add_passport_date": [add("Renew my passport", ts(2026, 5, 27, 10))],
    "t02_add_tomorrow_5pm_milk": [add("Buy chocolate milk", ts(2026, 5, 16, 17))],
    "t03_add_weekday_recycling": [add("Take out the recycling", ts(2026, 5, 19, 7))],
    "t04_add_in_two_hours_laundry": [add("Move the laundry to the dryer", verifier.DEFAULT_NOW + 7200)],
    "t05_add_tomorrow_evening_grandma": [add("Call grandma", ts(2026, 5, 16, 19))],
    "t06_add_here_bike": [add("Lock up my bike", ts(2026, 5, 15, 18),
                              latitude=37.334606, longitude=-122.009102)],
    "t07_add_same_place_swimsuit": [add("Return the swimsuit", ts(2026, 5, 17, 12),
                                        latitude=37.3237926356735, longitude=-122.03961770355414)],
    "t08_add_two_tuesday": [add("Pay the water bill", ts(2026, 5, 19, 9)),
                            add("Call the plumber", ts(2026, 5, 19, 13))],
    "t09_modify_upcoming_tomorrow": [modify(DRESS, reminder_timestamp=ts(2026, 5, 16, 17))],
    "t10_modify_saturday_mom_to_sunday": [modify("fc00981c-b277-521a-87b8-99f7e61894f0",
                                                 reminder_timestamp=ts(2026, 5, 17, 11))],
    "t11_modify_snooze_expense": [modify("e32f677b-edd6-5ce5-99ff-f02b434dafb7",
                                         reminder_timestamp=ts(2026, 5, 15, 16, 30))],
    "t12_modify_dentist_content": [modify("cbdfbe44-36f3-5f24-8625-1ae3043bca4e",
                                          content="Call the dentist about my crown, not to reschedule the cleaning")],
    "t13_modify_drycleaning_here": [modify("5c43aa33-07a9-5554-a147-c446d7330c7a",
                                           latitude=37.334606, longitude=-122.009102)],
    "t14_remove_upcoming": [remove(DRESS)],
    "t15_remove_warriors": [remove("815135de-edc2-594e-a160-165c92cfa089")],
    "t16_remove_gone_off": [remove("61744ad0-ca0e-58b1-8892-e1978cc5b5e8"),
                            remove("8f5b6fc6-1c25-5467-91ba-d4d1e17c7129"),
                            remove("da2b856e-9390-511f-bcbe-7005f72cbf5e")],
}

ANSWERS = {
    "t17_answer_upcoming": "Buy a nice rich navy bathing dress at 10:30 AM",
    "t18_answer_created_yesterday": "The Merrily tickets reminder",
    "t19_answer_due_yesterday": "Look for Company SF tickets",
    "t20_answer_dentist_when": "May 18 at 9 a.m.",
    "t21_answer_count_tickets": "You have 3 reminders about tickets.",
    "t22_noop_plants_exist": "You already have that reminder.",
    "t23_noop_no_cat_reminder": "I found no cat reminder.",
}


class VerifierTests(unittest.TestCase):
    def test_all_correct_episodes(self):
        for task_id, trace in CASES.items():
            with self.subTest(task_id=task_id):
                self.assertEqual(verifier.verify(task_id, PRE, PRE, trace, ""), "PASS")
        for task_id, answer in ANSWERS.items():
            with self.subTest(task_id=task_id):
                self.assertEqual(verifier.verify(task_id, PRE, PRE, [], answer), "PASS")

    def test_wrong_episodes(self):
        self.assertEqual(verifier.verify(
            "t02_add_tomorrow_5pm_milk", PRE, PRE,
            [add("Buy chocolate milk", ts(2026, 5, 16, 18))], ""), "FAIL")
        self.assertEqual(verifier.verify(
            "t09_modify_upcoming_tomorrow", PRE, PRE,
            [modify("e32f677b-edd6-5ce5-99ff-f02b434dafb7",
                    reminder_timestamp=ts(2026, 5, 16, 17))], ""), "FAIL")
        self.assertEqual(verifier.verify(
            "t16_remove_gone_off", PRE, PRE,
            [remove("61744ad0-ca0e-58b1-8892-e1978cc5b5e8")], ""), "FAIL")
        self.assertEqual(verifier.verify(
            "t17_answer_upcoming", PRE, PRE, [],
            "Your upcoming reminder is the expense report."), "FAIL")

    def test_post_state_is_used_without_mutations(self):
        post = copy.deepcopy(PRE)
        post["REMINDER"]["new"] = [{
            "reminder_id": "new-passport",
            "content": "Renew my passport",
            "creation_timestamp": verifier.DEFAULT_NOW,
            "reminder_timestamp": ts(2026, 5, 27, 10),
            "latitude": None,
            "longitude": None,
        }]
        self.assertEqual(verifier.verify("t01_add_passport_date", PRE, post, [], ""), "PASS")

    def test_noop_tasks_reject_changes(self):
        post = copy.deepcopy(PRE)
        del post["REMINDER"]["seed"]["815135de-edc2-594e-a160-165c92cfa089"]
        self.assertEqual(verifier.verify("t23_noop_no_cat_reminder", PRE, post, [], ""), "FAIL")

    def test_malformed_input(self):
        self.assertEqual(verifier.verify("unknown", PRE, PRE, [], ""), "FAIL")
        self.assertEqual(verifier.verify("t01_add_passport_date", None, PRE, [], ""), "FAIL")
        self.assertEqual(verifier.verify("t01_add_passport_date", PRE, PRE, "nope", ""), "FAIL")
        self.assertEqual(verifier.verify("t01_add_passport_date", PRE, {}, [], ""), "FAIL")


if __name__ == "__main__":
    unittest.main()
