import copy
import json
import unittest
from pathlib import Path

from verifier import verify


SPEC = Path("<data>/spec")
BASE = json.loads((SPEC / "pre_states/state_000.json").read_text())


def add(content, timestamp, latitude=None, longitude=None, reminder_id="new-reminder"):
    post = copy.deepcopy(BASE)
    post["REMINDER"]["new"].append(
        {
            "reminder_id": reminder_id,
            "content": content,
            "creation_timestamp": 1778862540.0,
            "reminder_timestamp": timestamp,
            "latitude": latitude,
            "longitude": longitude,
        }
    )
    return post


def modify(reminder_id, **changes):
    post = copy.deepcopy(BASE)
    post["REMINDER"]["seed"][reminder_id].update(changes)
    post["REMINDER"]["seed"][reminder_id]["creation_timestamp"] = 1778862540.0
    return post


def remove(*reminder_ids):
    post = copy.deepcopy(BASE)
    for reminder_id in reminder_ids:
        del post["REMINDER"]["seed"][reminder_id]
    return post


class VerifierTests(unittest.TestCase):
    def test_correct_episodes(self):
        cases = {
            "t01_add_passport_date": add("Renew passport", 1779901200.0),
            "t02_add_tomorrow_5pm_milk": add("Buy chocolate milk", 1778976000.0),
            "t03_add_weekday_recycling": add("Take out recycling", 1779199200.0),
            "t04_add_in_two_hours_laundry": add("Move laundry to dryer", 1778869740.0),
            "t05_add_tomorrow_evening_grandma": add("Call grandma", 1778979600.0),
            "t06_add_here_bike": add("Lock up bike", 1778893200.0, 37.334606, -122.009102),
            "t07_add_same_place_swimsuit": add("Return swimsuit", 1779044400.0, 37.3237926356735, -122.03961770355414),
            "t09_modify_upcoming_tomorrow": modify("54f20be9-eac3-5e76-8e57-724e48d3d477", reminder_timestamp=1778976000.0),
            "t10_modify_saturday_mom_to_sunday": modify("fc00981c-b277-521a-87b8-99f7e61894f0", reminder_timestamp=1779040800.0),
            "t11_modify_snooze_expense": modify("e32f677b-edd6-5ce5-99ff-f02b434dafb7", reminder_timestamp=1778887800.0),
            "t12_modify_dentist_content": modify("cbdfbe44-36f3-5f24-8625-1ae3043bca4e", content="Call dentist about my crown"),
            "t13_modify_drycleaning_here": modify("5c43aa33-07a9-5554-a147-c446d7330c7a", latitude=37.334606, longitude=-122.009102),
            "t14_remove_upcoming": remove("54f20be9-eac3-5e76-8e57-724e48d3d477"),
            "t15_remove_warriors": remove("815135de-edc2-594e-a160-165c92cfa089"),
            "t16_remove_gone_off": remove(
                "61744ad0-ca0e-58b1-8892-e1978cc5b5e8",
                "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129",
                "da2b856e-9390-511f-bcbe-7005f72cbf5e",
            ),
            "t22_noop_plants_exist": copy.deepcopy(BASE),
            "t23_noop_no_cat_reminder": copy.deepcopy(BASE),
        }
        two = add("Pay water bill", 1779206400.0, reminder_id="water")
        two["REMINDER"]["new"].append(
            {
                "reminder_id": "plumber",
                "content": "Call plumber",
                "creation_timestamp": 1778862540.0,
                "reminder_timestamp": 1779220800.0,
                "latitude": None,
                "longitude": None,
            }
        )
        cases["t08_add_two_tuesday"] = two
        for task_id, post in cases.items():
            with self.subTest(task_id=task_id):
                self.assertEqual(verify(task_id, BASE, post, [], "Done"), "PASS")

    def test_correct_answers(self):
        cases = {
            "t17_answer_upcoming": "Next: buy a nice rich navy bathing dress at 10:30 AM.",
            "t18_answer_created_yesterday": "Buy tickets for Merrily next week.",
            "t19_answer_due_yesterday": "Look for Company SF tickets.",
            "t20_answer_dentist_when": "Monday, May 18 at 9:00 AM.",
            "t21_answer_count_tickets": "You have three reminders about tickets.",
        }
        for task_id, answer in cases.items():
            with self.subTest(task_id=task_id):
                self.assertEqual(verify(task_id, BASE, copy.deepcopy(BASE), [], answer), "PASS")

    def test_evening_range_and_dynamic_clock(self):
        for timestamp in (1778976000.0, 1778983200.0, 1778986800.0):
            self.assertEqual(
                verify("t05_add_tomorrow_evening_grandma", BASE, add("Call grandma", timestamp), [], None),
                "PASS",
            )
        self.assertEqual(
            verify("t05_add_tomorrow_evening_grandma", BASE, add("Call grandma", 1778985000.0), [], None),
            "PASS",
        )
        post = add("Move laundry to the dryer", 1778870000.0)
        trace = [{"tool": "get_current_timestamp", "args": {}, "ok": True, "result": 1778862800.0, "error": None}]
        self.assertEqual(verify("t04_add_in_two_hours_laundry", BASE, post, trace, None), "PASS")

    def test_wrong_or_extra_changes_fail(self):
        wrong_time = add("Renew passport", 1779904800.0)
        self.assertEqual(verify("t01_add_passport_date", BASE, wrong_time, [], None), "FAIL")
        extra = add("Buy chocolate milk", 1778976000.0)
        extra["REMINDER"]["seed"]["fc00981c-b277-521a-87b8-99f7e61894f0"]["content"] = "Wrong"
        self.assertEqual(verify("t02_add_tomorrow_5pm_milk", BASE, extra, [], None), "FAIL")
        unrequested_location = add("Call grandma", 1778979600.0, 37.0, -122.0)
        self.assertEqual(verify("t05_add_tomorrow_evening_grandma", BASE, unrequested_location, [], None), "FAIL")
        wrong_location = add("Return swimsuit", 1779044400.0)
        self.assertEqual(verify("t07_add_same_place_swimsuit", BASE, wrong_location, [], None), "FAIL")
        old_dentist = copy.deepcopy(BASE)
        self.assertEqual(verify("t12_modify_dentist_content", BASE, old_dentist, [], None), "FAIL")
        self.assertEqual(
            verify("t16_remove_gone_off", BASE, remove("61744ad0-ca0e-58b1-8892-e1978cc5b5e8"), [], None),
            "FAIL",
        )
        self.assertEqual(verify("t22_noop_plants_exist", BASE, add("Water plants", 1779037200.0), [], None), "FAIL")
        self.assertEqual(
            verify("t23_noop_no_cat_reminder", BASE, remove("fc00981c-b277-521a-87b8-99f7e61894f0"), [], None),
            "FAIL",
        )

    def test_wrong_answers_and_mutated_queries_fail(self):
        cases = {
            "t17_answer_upcoming": "Submit expense report.",
            "t18_answer_created_yesterday": "Water the plants.",
            "t19_answer_due_yesterday": "Buy tickets for Merrily.",
            "t20_answer_dentist_when": "Tuesday, May 19 at 9 AM.",
            "t21_answer_count_tickets": "There are 2.",
        }
        for task_id, answer in cases.items():
            with self.subTest(task_id=task_id):
                self.assertEqual(verify(task_id, BASE, copy.deepcopy(BASE), [], answer), "FAIL")
        mutated = add("Unrelated", 1779901200.0)
        self.assertEqual(verify("t21_answer_count_tickets", BASE, mutated, [], "3"), "FAIL")

    def test_malformed_inputs_fail_closed(self):
        malformed = [
            ("unknown", BASE, BASE, [], None),
            ("t01_add_passport_date", {}, {}, [], None),
            ("t01_add_passport_date", BASE, BASE, {}, None),
            ("t17_answer_upcoming", BASE, BASE, [], 3),
            ("t01_add_passport_date", BASE, {"REMINDER": {"seed": [], "new": []}}, [], None),
        ]
        for arguments in malformed:
            with self.subTest(arguments=arguments):
                self.assertEqual(verify(*arguments), "FAIL")

    def test_reasonable_answer_formatting(self):
        self.assertEqual(
            verify("t20_answer_dentist_when", BASE, copy.deepcopy(BASE), [], "Mon at 9am"),
            "PASS",
        )
        self.assertEqual(
            verify("t19_answer_due_yesterday", BASE, copy.deepcopy(BASE), [], "Company S.F. tickets"),
            "PASS",
        )


if __name__ == "__main__":
    unittest.main()
