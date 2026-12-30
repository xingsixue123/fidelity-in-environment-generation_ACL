import copy
import json
import unittest
from pathlib import Path

from verifier import verify


SPEC = Path(
    "<data>/"
    "spec"
)


def added_state(pre, additions):
    post = copy.deepcopy(pre)
    for reminder_id, content, timestamp, location in additions:
        post["REMINDER"]["new"].append(
            {
                "reminder_id": reminder_id,
                "content": content,
                "creation_timestamp": 1778862540.0,
                "reminder_timestamp": timestamp,
                "latitude": None if location is None else location[0],
                "longitude": None if location is None else location[1],
            }
        )
    return post


class VerifierTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pre = json.loads((SPEC / "pre_states/state_000.json").read_text())

    def check_add(self, task_id, additions):
        post = added_state(self.pre, additions)
        self.assertEqual(verify(task_id, self.pre, post, [], "Done"), "PASS")
        bad = copy.deepcopy(post)
        bad["REMINDER"]["new"][0]["reminder_timestamp"] += 43200
        self.assertEqual(verify(task_id, self.pre, bad, [], "Done"), "FAIL")

    def test_additions(self):
        here = (37.334606, -122.009102)
        bathing = (37.3237926356735, -122.03961770355414)
        cases = [
            ("t01_add_passport_date", [("new1", "Renew passport", 1779901200, None)]),
            ("t02_add_tomorrow_5pm_milk", [("new1", "Buy chocolate milk", 1778976000, None)]),
            ("t03_add_weekday_recycling", [("new1", "Take out the recycling", 1779199200, None)]),
            ("t04_add_in_two_hours_laundry", [("new1", "Move laundry to the dryer", 1778869740, None)]),
            ("t05_add_tomorrow_evening_grandma", [("new1", "Call grandma", 1778979600, None)]),
            ("t06_add_here_bike", [("new1", "Lock up my bike", 1778893200, here)]),
            ("t07_add_same_place_swimsuit", [("new1", "Return the swimsuit", 1779044400, bathing)]),
            (
                "t08_add_two_tuesday",
                [
                    ("new1", "Pay the water bill", 1779206400, None),
                    ("new2", "Call the plumber", 1779220800, None),
                ],
            ),
        ]
        for task_id, additions in cases:
            with self.subTest(task_id=task_id):
                self.check_add(task_id, additions)

    def test_modifications(self):
        cases = [
            ("t09_modify_upcoming_tomorrow", "da2b856e-9390-511f-bcbe-7005f72cbf5e", "reminder_timestamp", 1778976000),
            ("t10_modify_saturday_mom_to_sunday", "fc00981c-b277-521a-87b8-99f7e61894f0", "reminder_timestamp", 1779040800),
            ("t11_modify_snooze_expense", "e32f677b-edd6-5ce5-99ff-f02b434dafb7", "reminder_timestamp", 1778887800),
            ("t12_modify_dentist_content", "cbdfbe44-36f3-5f24-8625-1ae3043bca4e", "content", "Call the dentist about my crown"),
        ]
        for task_id, reminder_id, field, value in cases:
            with self.subTest(task_id=task_id):
                post = copy.deepcopy(self.pre)
                post["REMINDER"]["seed"][reminder_id][field] = value
                post["REMINDER"]["seed"][reminder_id]["creation_timestamp"] = 1778862540
                self.assertEqual(verify(task_id, self.pre, post, [], "Done"), "PASS")
                post["REMINDER"]["seed"][reminder_id]["latitude"] = 1
                post["REMINDER"]["seed"][reminder_id]["longitude"] = 2
                self.assertEqual(verify(task_id, self.pre, post, [], "Done"), "FAIL")

        post = copy.deepcopy(self.pre)
        record = post["REMINDER"]["seed"]["5c43aa33-07a9-5554-a147-c446d7330c7a"]
        record["latitude"], record["longitude"] = 37.334606, -122.009102
        self.assertEqual(verify("t13_modify_drycleaning_here", self.pre, post, [], None), "PASS")

    def test_removals(self):
        cases = [
            ("t14_remove_upcoming", {"da2b856e-9390-511f-bcbe-7005f72cbf5e"}),
            ("t15_remove_warriors", {"815135de-edc2-594e-a160-165c92cfa089"}),
            (
                "t16_remove_gone_off",
                {
                    "61744ad0-ca0e-58b1-8892-e1978cc5b5e8",
                    "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129",
                    "da2b856e-9390-511f-bcbe-7005f72cbf5e",
                },
            ),
        ]
        for task_id, reminder_ids in cases:
            with self.subTest(task_id=task_id):
                post = copy.deepcopy(self.pre)
                for reminder_id in reminder_ids:
                    del post["REMINDER"]["seed"][reminder_id]
                self.assertEqual(verify(task_id, self.pre, post, [], None), "PASS")
                self.assertEqual(verify(task_id, self.pre, self.pre, [], None), "FAIL")

    def test_answers_and_noops(self):
        answers = {
            "t17_answer_upcoming": "Buy tickets for Merrily next week at 9:29 AM.",
            "t18_answer_created_yesterday": "The reminder was to buy Merrily tickets.",
            "t19_answer_due_yesterday": "Look for Company SF tickets.",
            "t20_answer_dentist_when": "It is on Monday, May 18, 2026 at 9:00 AM.",
            "t21_answer_count_tickets": "Three of your reminders are about tickets.",
        }
        for task_id, answer in answers.items():
            with self.subTest(task_id=task_id):
                self.assertEqual(verify(task_id, self.pre, self.pre, [], answer), "PASS")
                self.assertEqual(verify(task_id, self.pre, self.pre, [], "I do not know"), "FAIL")
        for task_id in ("t22_noop_plants_exist", "t23_noop_no_cat_reminder"):
            self.assertEqual(verify(task_id, self.pre, self.pre, [], None), "PASS")

    def test_side_effects_and_malformed_input(self):
        post = added_state(self.pre, [("new1", "Renew passport", 1779901200, None)])
        post["SETTING"][0]["wifi"] = False
        self.assertEqual(verify("t01_add_passport_date", self.pre, post, [], None), "FAIL")
        self.assertEqual(verify("unknown", self.pre, self.pre, [], None), "FAIL")
        self.assertEqual(verify("t17_answer_upcoming", None, self.pre, [], "Merrily tickets"), "FAIL")


if __name__ == "__main__":
    unittest.main()
