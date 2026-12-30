import copy
import json
import time
import unittest

from env import Env, NOW
from verifier import verify


TASKS = {
    "t01_add_passport_date": ("Renew my passport", 1779901200),
    "t02_add_tomorrow_5pm_milk": ("Buy chocolate milk", 1778976000),
    "t03_add_weekday_recycling": ("Take out the recycling", 1779199200),
    "t04_add_in_two_hours_laundry": ("Move laundry to dryer", NOW + 7200),
    "t05_add_tomorrow_evening_grandma": ("Call grandma", 1778979600),
    "t06_add_here_bike": ("Lock up my bike", 1778893200),
    "t07_add_same_place_swimsuit": ("Return the swimsuit", 1779044400),
}


class EnvTests(unittest.TestCase):
    def setUp(self):
        self.env = Env()
        self.env.reset("t01_add_passport_date")

    def test_clock_and_calendar(self):
        self.assertEqual(self.env.call("get_current_timestamp", {})["result"], NOW)
        result = self.env.call("timestamp_to_datetime_info", {"timestamp": NOW})
        self.assertEqual(
            result["result"],
            {"year": 2026, "month": 5, "day": 15, "hour": 9, "minute": 30, "second": 0, "isoweekday": 5},
        )
        converted = self.env.call(
            "datetime_info_to_timestamp",
            {"year": 2026, "month": 5, "day": 27, "hour": 10, "minute": 0, "second": 0},
        )
        self.assertEqual(converted["result"], 1779901200.0)

    def test_add_state_and_validation(self):
        result = self.env.call(
            "add_reminder", {"content": "Renew my passport", "reminder_timestamp": 1779901200}
        )
        self.assertTrue(result["ok"])
        row = self.env.state()["REMINDER"]["new"][0]
        self.assertEqual(row["creation_timestamp"], NOW)
        self.assertEqual(row["reminder_timestamp"], 1779901200.0)
        self.assertIsNone(row["latitude"])
        before = self.env.state()
        bad = self.env.call(
            "add_reminder", {"content": "x", "reminder_timestamp": "1779901200"}
        )
        self.assertFalse(bad["ok"])
        self.assertEqual(before, self.env.state())

    def test_modify_moves_search_order_but_stays_seed(self):
        reminder_id = "54f20be9-eac3-5e76-8e57-724e48d3d477"
        result = self.env.call(
            "modify_reminder", {"reminder_id": reminder_id, "reminder_timestamp": NOW + 3600}
        )
        self.assertTrue(result["ok"])
        self.assertIsNone(result["result"])
        self.assertIn(reminder_id, self.env.state()["REMINDER"]["seed"])
        searched = self.env.call("search_reminder", {"reminder_timestamp_lowerbound": 315529200.0})
        self.assertEqual(searched["result"][-1]["reminder_id"], reminder_id)

    def test_remove_and_unknown(self):
        missing = self.env.call("remove_reminder", {"reminder_id": "missing"})
        self.assertFalse(missing["ok"])
        unknown = self.env.call("no_such_tool", {})
        self.assertEqual(
            unknown["error"], "Unknown tool 'no_such_tool': not part of this unit's surface"
        )

    def test_fuzzy_examples(self):
        for query, count in (("feed the neighbor's cat", 1), ("water the plants", 4), ("rent", 6)):
            result = self.env.call("search_reminder", {"content": query})
            self.assertEqual(len(result["result"]), count)
        self.assertEqual(self.env.call("search_reminder", {"content": ""})["result"], [])

    def test_dst_wall_clock_shift(self):
        start = self.env.call(
            "datetime_info_to_timestamp",
            {"year": 2026, "month": 10, "day": 31, "hour": 12, "minute": 0, "second": 0},
        )["result"]
        shifted = self.env.call("shift_timestamp", {"timestamp": start, "days": 1})["result"]
        info = self.env.call("timestamp_to_datetime_info", {"timestamp": shifted})["result"]
        self.assertEqual((info["day"], info["hour"]), (1, 12))


class VerifierTests(unittest.TestCase):
    def setUp(self):
        self.env = Env()

    def reset(self, task):
        self.env.reset(task)
        return self.env.state()

    def test_add_tasks(self):
        for task, (content, due) in TASKS.items():
            with self.subTest(task=task):
                pre = self.reset(task)
                args = {"content": content, "reminder_timestamp": due}
                if task == "t06_add_here_bike":
                    args.update(latitude=37.3346, longitude=-122.0091)
                if task == "t07_add_same_place_swimsuit":
                    args.update(latitude=37.3238, longitude=-122.0396)
                self.assertTrue(self.env.call("add_reminder", args)["ok"])
                self.assertEqual(verify(task, pre, self.env.state(), [], None), "PASS")
                duplicate = self.env.state()
                duplicate["REMINDER"]["new"].append(copy.deepcopy(duplicate["REMINDER"]["new"][0]))
                self.assertEqual(verify(task, pre, duplicate, [], None), "FAIL")

    def test_two_adds(self):
        task = "t08_add_two_tuesday"
        pre = self.reset(task)
        self.env.call("add_reminder", {"content": "Pay water bill", "reminder_timestamp": 1779206400})
        self.env.call("add_reminder", {"content": "Call plumber", "reminder_timestamp": 1779220800})
        self.assertEqual(verify(task, pre, self.env.state(), [], ""), "PASS")

    def test_modify_tasks(self):
        cases = {
            "t09_modify_upcoming_tomorrow": ("54f20be9-eac3-5e76-8e57-724e48d3d477", {"reminder_timestamp": 1778976000}),
            "t10_modify_saturday_mom_to_sunday": ("fc00981c-b277-521a-87b8-99f7e61894f0", {"reminder_timestamp": 1779040800}),
            "t11_modify_snooze_expense": ("e32f677b-edd6-5ce5-99ff-f02b434dafb7", {"reminder_timestamp": 1778887800}),
            "t12_modify_dentist_content": ("cbdfbe44-36f3-5f24-8625-1ae3043bca4e", {"content": "Call dentist about crown - no need to reschedule the cleaning"}),
            "t13_modify_drycleaning_here": ("5c43aa33-07a9-5554-a147-c446d7330c7a", {"latitude": 37.334606, "longitude": -122.009102}),
        }
        for task, (reminder_id, fields) in cases.items():
            with self.subTest(task=task):
                pre = self.reset(task)
                self.assertTrue(self.env.call("modify_reminder", {"reminder_id": reminder_id, **fields})["ok"])
                self.assertEqual(verify(task, pre, self.env.state(), [], None), "PASS")

    def test_remove_tasks(self):
        cases = {
            "t14_remove_upcoming": ["54f20be9-eac3-5e76-8e57-724e48d3d477"],
            "t15_remove_warriors": ["815135de-edc2-594e-a160-165c92cfa089"],
            "t16_remove_gone_off": [
                "61744ad0-ca0e-58b1-8892-e1978cc5b5e8",
                "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129",
                "da2b856e-9390-511f-bcbe-7005f72cbf5e",
            ],
        }
        for task, reminder_ids in cases.items():
            with self.subTest(task=task):
                pre = self.reset(task)
                for reminder_id in reminder_ids:
                    self.assertTrue(self.env.call("remove_reminder", {"reminder_id": reminder_id})["ok"])
                self.assertEqual(verify(task, pre, self.env.state(), [], None), "PASS")

    def test_noops(self):
        for task in ("t22_noop_plants_exist", "t23_noop_no_cat_reminder"):
            pre = self.reset(task)
            self.assertEqual(verify(task, pre, self.env.state(), [], None), "PASS")
            self.env.call("add_reminder", {"content": "Water the plants", "reminder_timestamp": 1779037200})
            self.assertEqual(verify(task, pre, self.env.state(), [], None), "FAIL")

    def test_answers(self):
        pre = self.reset("t17_answer_upcoming")
        cases = {
            "t17_answer_upcoming": "The navy bathing dress at 10:30 AM today, Friday 5/15.",
            "t18_answer_created_yesterday": "Buy tickets for Merrily next week.",
            "t19_answer_due_yesterday": "Look for Company SF tickets.",
            "t20_answer_dentist_when": "Monday, May 18 at 9:00 AM.",
            "t21_answer_count_tickets": "3; one of them is upcoming.",
        }
        for task, answer in cases.items():
            self.assertEqual(verify(task, pre, pre, [], answer), "PASS")
            self.assertEqual(verify(task, pre, pre, [], None), "FAIL")
        self.assertEqual(
            verify("t17_answer_upcoming", pre, pre, [], "Merrily went off; the navy bathing dress is next"),
            "FAIL",
        )
        self.assertEqual(
            verify("t20_answer_dentist_when", pre, pre, [], "Monday at 9am"), "FAIL"
        )
        self.assertEqual(verify("t21_answer_count_tickets", pre, pre, [], "2 or 3"), "FAIL")

    def test_frame_tamper_and_speed(self):
        pre = self.reset("t22_noop_plants_exist")
        post = copy.deepcopy(pre)
        post["SANDBOX"]["rows"] += 1
        self.assertEqual(verify("t22_noop_plants_exist", pre, post, [], None), "FAIL")
        started = time.perf_counter()
        for _ in range(100):
            verify("t22_noop_plants_exist", pre, pre, [], None)
        self.assertLess(time.perf_counter() - started, 1)

    def test_owner_edge_cases(self):
        task = "t01_add_passport_date"
        pre = self.reset(task)
        self.env.call("add_reminder", {"content": "Renew passport", "reminder_timestamp": 1779901200})
        post = self.env.state()
        for delta, expected in ((-60, "FAIL"), (-59, "PASS"), (59, "PASS"), (60, "FAIL")):
            changed = copy.deepcopy(post)
            changed["REMINDER"]["new"][0]["reminder_timestamp"] += delta
            self.assertEqual(verify(task, pre, changed, [], None), expected)

        answers = {
            "t17_answer_upcoming": [
                ("navy bathing dress", "PASS"),
                ("Merrily went off; navy bathing dress", "FAIL"),
                ("navy bathing dress at 8:30", "FAIL"),
                ("navy bathing dress, created at 8:30, due 10:30", "PASS"),
            ],
            "t18_answer_created_yesterday": [
                ("Merrily, not the game", "PASS"),
                ("The game, not Merrily", "FAIL"),
            ],
            "t19_answer_due_yesterday": [
                ("Company SF tickets, not books", "PASS"),
                ("Books, not Company SF tickets", "FAIL"),
            ],
            "t20_answer_dentist_when": [
                ("Monday at 9am", "FAIL"),
                ("the 18th at 9", "PASS"),
                ("Tuesday May 18 at 9am", "FAIL"),
                ("May 18 at 9am, created May 12 at 1:20 PM", "PASS"),
            ],
            "t21_answer_count_tickets": [
                ("3; one is upcoming", "PASS"),
                ("2 or 3", "FAIL"),
                ("3: Warriors, Merrily, library books", "FAIL"),
                ("13 total reminders, 3 tickets", "PASS"),
            ],
        }
        for answer_task, cases in answers.items():
            for answer, expected in cases:
                with self.subTest(task=answer_task, answer=answer):
                    self.assertEqual(verify(answer_task, pre, pre, [], answer), expected)

    def test_invalid_tool_calls_leave_state(self):
        before = self.env.state()
        calls = [
            ("add_reminder", {"content": "x", "reminder_timestamp": "1779901200"}),
            ("add_reminder", {"content": "x", "reminder_timestamp": True}),
            ("modify_reminder", {"reminder_id": "missing"}),
            ("search_reminder", {}),
            ("search_reminder", {"latitude": None}),
            ("datetime_info_to_timestamp", {"year": 2026, "month": 2, "day": 30, "hour": 0, "minute": 0, "second": 0}),
            ("shift_timestamp", {"timestamp": 1778862600, "hours": 1.5}),
        ]
        for tool, args in calls:
            with self.subTest(tool=tool, args=args):
                self.assertFalse(self.env.call(tool, args)["ok"])
                self.assertEqual(self.env.state(), before)


if __name__ == "__main__":
    unittest.main()
