import copy
import json
import unittest
from pathlib import Path

from verifier import verify


SPEC = Path("<data>/spec")
REFS = Path("<data>/correct_answers")


def load_pre():
    with (SPEC / "pre_states/state_000.json").open() as handle:
        return json.load(handle)


def add_row(post, reminder_id, content, timestamp, latitude=None, longitude=None):
    post["REMINDER"]["new"].append(
        {
            "reminder_id": reminder_id,
            "content": content,
            "creation_timestamp": 1778862600.0,
            "reminder_timestamp": timestamp,
            "latitude": latitude,
            "longitude": longitude,
        }
    )


class VerifierTests(unittest.TestCase):
    def setUp(self):
        self.pre = load_pre()

    def check(self, task_id, post=None, answer=None):
        return verify(task_id, self.pre, self.pre if post is None else post, [], answer)

    def test_reference_answers_and_successful_states(self):
        additions = {
            "t01_add_passport_date": ("new-passport", "Renew my passport", 1779901200.0, None, None),
            "t02_add_tomorrow_5pm_milk": ("new-milk", "Buy chocolate milk", 1778976000.0, None, None),
            "t03_add_weekday_recycling": ("new-recycling", "Take out the recycling", 1779199200.0, None, None),
            "t04_add_in_two_hours_laundry": ("new-laundry", "Move the laundry to the dryer", 1778869800.0, None, None),
            "t05_add_tomorrow_evening_grandma": ("new-grandma", "Call grandma", 1778979600.0, None, None),
            "t06_add_here_bike": ("new-bike", "Lock up my bike", 1778893200.0, 37.334606, -122.009102),
            "t07_add_same_place_swimsuit": ("new-swimsuit", "Return the swimsuit", 1779044400.0, 37.3237926356735, -122.03961770355414),
        }
        for task_id, values in additions.items():
            with self.subTest(task_id=task_id):
                post = copy.deepcopy(self.pre)
                add_row(post, *values)
                self.assertEqual(self.check(task_id, post), "PASS")
        post = copy.deepcopy(self.pre)
        add_row(post, "new-water", "Pay the water bill", 1779206400.0)
        add_row(post, "new-plumber", "Call the plumber", 1779220800.0)
        self.assertEqual(self.check("t08_add_two_tuesday", post), "PASS")

        modifications = {
            "t09_modify_upcoming_tomorrow": ("54f20be9-eac3-5e76-8e57-724e48d3d477", "reminder_timestamp", 1778976000.0),
            "t10_modify_saturday_mom_to_sunday": ("fc00981c-b277-521a-87b8-99f7e61894f0", "reminder_timestamp", 1779040800.0),
            "t11_modify_snooze_expense": ("e32f677b-edd6-5ce5-99ff-f02b434dafb7", "reminder_timestamp", 1778887800.0),
            "t12_modify_dentist_content": ("cbdfbe44-36f3-5f24-8625-1ae3043bca4e", "content", "Call the dentist about my crown"),
        }
        for task_id, (reminder_id, field, value) in modifications.items():
            with self.subTest(task_id=task_id):
                post = copy.deepcopy(self.pre)
                post["REMINDER"]["seed"][reminder_id][field] = value
                self.assertEqual(self.check(task_id, post), "PASS")
        post = copy.deepcopy(self.pre)
        post["REMINDER"]["seed"]["5c43aa33-07a9-5554-a147-c446d7330c7a"].update(
            latitude=37.334606, longitude=-122.009102
        )
        self.assertEqual(self.check("t13_modify_drycleaning_here", post), "PASS")

        removals = {
            "t14_remove_upcoming": {"54f20be9-eac3-5e76-8e57-724e48d3d477"},
            "t15_remove_warriors": {"815135de-edc2-594e-a160-165c92cfa089"},
            "t16_remove_gone_off": {
                "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129",
                "da2b856e-9390-511f-bcbe-7005f72cbf5e",
                "61744ad0-ca0e-58b1-8892-e1978cc5b5e8",
            },
        }
        for task_id, reminder_ids in removals.items():
            with self.subTest(task_id=task_id):
                post = copy.deepcopy(self.pre)
                for reminder_id in reminder_ids:
                    del post["REMINDER"]["seed"][reminder_id]
                self.assertEqual(self.check(task_id, post), "PASS")

        for path in sorted(REFS.glob("*.json")):
            with path.open() as handle:
                reference = json.load(handle)
            task_id = reference["task_id"]
            if task_id.startswith(("t17", "t18", "t19", "t20", "t21", "t22", "t23")):
                with self.subTest(task_id=task_id):
                    self.assertEqual(self.check(task_id, answer=reference["final_answer"]), "PASS")

    def test_wrong_and_extra_mutations_fail(self):
        post = copy.deepcopy(self.pre)
        add_row(post, "new-milk", "Buy chocolate milk", 1778976000.0)
        post["REMINDER"]["seed"]["d1aaa5f3-1291-5064-b9e3-d5b514059a69"]["content"] = "changed"
        self.assertEqual(self.check("t02_add_tomorrow_5pm_milk", post), "FAIL")

        post = copy.deepcopy(self.pre)
        add_row(post, "new-water", "Pay the water bill", 1779206400.0)
        self.assertEqual(self.check("t08_add_two_tuesday", post), "FAIL")

        post = copy.deepcopy(self.pre)
        post["REMINDER"]["seed"]["54f20be9-eac3-5e76-8e57-724e48d3d477"]["reminder_timestamp"] = 1778976000.0
        post["REMINDER"]["seed"]["54f20be9-eac3-5e76-8e57-724e48d3d477"]["content"] = "changed"
        self.assertEqual(self.check("t09_modify_upcoming_tomorrow", post), "FAIL")

        post = copy.deepcopy(self.pre)
        for reminder_id in (
            "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129",
            "da2b856e-9390-511f-bcbe-7005f72cbf5e",
            "61744ad0-ca0e-58b1-8892-e1978cc5b5e8",
            "815135de-edc2-594e-a160-165c92cfa089",
        ):
            del post["REMINDER"]["seed"][reminder_id]
        self.assertEqual(self.check("t16_remove_gone_off", post), "FAIL")

    def test_answers_and_noops(self):
        cases = (
            ("t17_answer_upcoming", "Buy a nice rich navy bathing dress at 10:30 AM today.", "PASS"),
            ("t17_answer_upcoming", "Buy a nice rich navy bathing-dress.", "PASS"),
            ("t17_answer_upcoming", "Bathing dress at 10:30 PM today.", "FAIL"),
            ("t17_answer_upcoming", "Bathing dress tomorrow at 10:30 AM.", "FAIL"),
            ("t17_answer_upcoming", "It is not the bathing dress at 10:30 AM.", "FAIL"),
            ("t18_answer_created_yesterday", "Buy tickets for Merrily next week.", "PASS"),
            ("t18_answer_created_yesterday", "Warriors tickets.", "FAIL"),
            ("t18_answer_created_yesterday", "It wasn't Merrily.", "FAIL"),
            ("t19_answer_due_yesterday", "Look for Company SF tickets at 9:30 AM.", "PASS"),
            ("t19_answer_due_yesterday", "There was no Company SF tickets reminder.", "FAIL"),
            ("t20_answer_dentist_when", "Monday, May 18 at 9 AM.", "PASS"),
            ("t20_answer_dentist_when", "Monday, May 18 at 9 PM.", "FAIL"),
            ("t20_answer_dentist_when", "Not Monday at 9 AM.", "FAIL"),
            ("t21_answer_count_tickets", "You have three reminders about tickets.", "PASS"),
            ("t21_answer_count_tickets", "There are 2.", "FAIL"),
            ("t21_answer_count_tickets", "You don't have three ticket reminders.", "FAIL"),
            ("t22_noop_plants_exist", "You already have a water-the-plants reminder.", "PASS"),
            ("t22_noop_plants_exist", None, "PASS"),
            ("t23_noop_no_cat_reminder", "I couldn't find a neighbor's cat reminder.", "PASS"),
            ("t23_noop_no_cat_reminder", None, "PASS"),
        )
        for task_id, answer, expected in cases:
            with self.subTest(task_id=task_id, answer=answer):
                self.assertEqual(self.check(task_id, answer=answer), expected)

    def test_malformed_inputs_fail_without_raising(self):
        self.assertEqual(verify("unknown", self.pre, self.pre, [], None), "FAIL")
        self.assertEqual(verify("t17_answer_upcoming", {}, {}, [], "x"), "FAIL")
        self.assertEqual(verify("t17_answer_upcoming", self.pre, self.pre, [None], "x"), "FAIL")
        self.assertEqual(verify("t22_noop_plants_exist", self.pre, self.pre, [{}], None), "FAIL")

        post = copy.deepcopy(self.pre)
        add_row(post, "new-milk", "Buy chocolate milk", 1778976000.0)
        del post["REMINDER"]["new"][0]["latitude"]
        self.assertEqual(self.check("t02_add_tomorrow_5pm_milk", post), "FAIL")

    def test_rounding_and_answer_boundaries(self):
        post = copy.deepcopy(self.pre)
        add_row(post, "new-milk", "Buy chocolate milk", 1778976000.999)
        self.assertEqual(self.check("t02_add_tomorrow_5pm_milk", post), "PASS")
        post["REMINDER"]["new"][0]["reminder_timestamp"] = 1778976001.0
        self.assertEqual(self.check("t02_add_tomorrow_5pm_milk", post), "FAIL")
        self.assertEqual(self.check("t20_answer_dentist_when", answer="Monday at 9 p.m."), "FAIL")
        self.assertEqual(self.check("t20_answer_dentist_when", answer="Monday at 9 a.m."), "PASS")
        self.assertEqual(self.check("t21_answer_count_tickets", answer="There are three."), "PASS")

    def test_every_task_rejects_a_missing_required_outcome(self):
        for number in range(1, 17):
            task_id = next(
                path.stem
                for path in REFS.glob(f"t{number:02d}_*.json")
            )
            with self.subTest(task_id=task_id):
                self.assertEqual(self.check(task_id), "FAIL")
        for number in range(17, 22):
            task_id = next(path.stem for path in REFS.glob(f"t{number:02d}_*.json"))
            with self.subTest(task_id=task_id):
                self.assertEqual(self.check(task_id), "FAIL")

    def test_failed_calls_do_not_override_a_correct_outcome(self):
        post = copy.deepcopy(self.pre)
        add_row(post, "new-milk", "Buy chocolate milk", 1778976000.0)
        trace = [
            {"tool": "add_reminder", "args": {}, "ok": False, "result": None, "error": "bad call"},
            {"tool": "no_such_tool", "args": {}, "ok": False, "result": None, "error": "unknown"},
        ]
        self.assertEqual(verify("t02_add_tomorrow_5pm_milk", self.pre, post, trace, None), "PASS")


if __name__ == "__main__":
    unittest.main()
