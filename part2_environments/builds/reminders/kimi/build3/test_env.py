import json
import unittest

from env import Env
from verifier import verify


NOW = 1778862540.0


class EpisodeMixin:
    def setUp(self):
        self.env = Env()

    def reset(self, task_id):
        self.env.reset(task_id)
        self.pre = self.env.state()
        self.trace = []

    def call(self, tool, args=None):
        result = self.env.call(tool, args or {})
        self.trace.append(result)
        self.assertTrue(result["ok"], result)
        json.dumps(result)
        return result["result"]

    def check(self, task_id, answer=None):
        self.assertEqual(
            verify(task_id, self.pre, self.env.state(), self.trace, answer),
            "PASS",
        )


class AddTaskTests(EpisodeMixin, unittest.TestCase):
    def run_add(self, task, rows, answer=None, setup=None):
        self.reset(task)
        extra = setup(self) if setup else {}
        for row in rows:
            self.call("add_reminder", {**row, **extra})
        self.check(task, answer)

    def test_t01(self):
        self.run_add("t01_add_passport_date", [{"content": "Renew my passport", "reminder_timestamp": 1779901200.0}])

    def test_t02(self):
        self.run_add("t02_add_tomorrow_5pm_milk", [{"content": "Buy chocolate milk", "reminder_timestamp": 1778976000}])

    def test_t03(self):
        self.run_add("t03_add_weekday_recycling", [{"content": "Take out the recycling", "reminder_timestamp": 1779199200}])

    def test_t04(self):
        task = "t04_add_in_two_hours_laundry"
        self.reset(task)
        now = self.call("get_current_timestamp")
        due = self.call("shift_timestamp", {"timestamp": now, "hours": 2})
        self.call("add_reminder", {"content": "Move laundry to the dryer", "reminder_timestamp": due})
        self.check(task)

    def test_t05(self):
        self.run_add("t05_add_tomorrow_evening_grandma", [{"content": "Call grandma", "reminder_timestamp": 1778979600}])

    def test_t06(self):
        task = "t06_add_here_bike"
        self.reset(task)
        location = self.call("get_current_location")
        self.call("add_reminder", {"content": "Lock up my bike", "reminder_timestamp": 1778893200, **location})
        self.check(task)

    def test_t07(self):
        task = "t07_add_same_place_swimsuit"
        self.reset(task)
        place = self.call("search_reminder", {"content": "bathing dress"})[0]
        self.call("add_reminder", {
            "content": "Return the swimsuit",
            "reminder_timestamp": 1779044400,
            "latitude": place["latitude"],
            "longitude": place["longitude"],
        })
        self.check(task)

    def test_t08(self):
        self.run_add("t08_add_two_tuesday", [
            {"content": "Pay the water bill", "reminder_timestamp": 1779206400},
            {"content": "Call the plumber", "reminder_timestamp": 1779220800},
        ])


class ModifyRemoveTaskTests(EpisodeMixin, unittest.TestCase):
    def test_t09(self):
        task = "t09_modify_upcoming_tomorrow"
        self.reset(task)
        upcoming = self.call("search_reminder", {"reminder_timestamp_lowerbound": NOW + 1})[0]
        self.assertIn("bathing dress", upcoming["content"])
        self.call("modify_reminder", {"reminder_id": upcoming["reminder_id"], "reminder_timestamp": 1778976000})
        self.check(task)

    def test_t10(self):
        task = "t10_modify_saturday_mom_to_sunday"
        self.reset(task)
        saturday = self.call("search_reminder", {"content": "Call mom"})[0]
        due = self.call("shift_timestamp", {"timestamp": saturday["reminder_timestamp"], "days": 1})
        self.call("modify_reminder", {"reminder_id": saturday["reminder_id"], "reminder_timestamp": due})
        self.check(task)

    def test_t11(self):
        task = "t11_modify_snooze_expense"
        self.reset(task)
        expense = self.call("search_reminder", {"content": "expense report"})[0]
        due = self.call("shift_timestamp", {"timestamp": expense["reminder_timestamp"], "minutes": 30})
        self.call("modify_reminder", {"reminder_id": expense["reminder_id"], "reminder_timestamp": due})
        self.check(task)

    def test_t12(self):
        task = "t12_modify_dentist_content"
        self.reset(task)
        dentist = self.call("search_reminder", {"content": "dentist"})[0]
        self.call("modify_reminder", {"reminder_id": dentist["reminder_id"], "content": "Call the dentist about my crown"})
        self.check(task)
        self.reset(task)
        dentist = self.call("search_reminder", {"content": "dentist"})[0]
        self.call("modify_reminder", {"reminder_id": dentist["reminder_id"], "content": "Call the dentist about my crown instead of rescheduling the cleaning"})
        self.check(task)

    def test_t13(self):
        task = "t13_modify_drycleaning_here"
        self.reset(task)
        dry = self.call("search_reminder", {"content": "dry cleaning"})[0]
        location = self.call("get_current_location")
        self.call("modify_reminder", {"reminder_id": dry["reminder_id"], **location})
        self.check(task)

    def test_t14(self):
        task = "t14_remove_upcoming"
        self.reset(task)
        upcoming = self.call("search_reminder", {"reminder_timestamp_lowerbound": NOW + 1})[0]
        self.call("remove_reminder", {"reminder_id": upcoming["reminder_id"]})
        self.check(task)

    def test_t15(self):
        task = "t15_remove_warriors"
        self.reset(task)
        warriors = self.call("search_reminder", {"content": "Warriors tickets"})[0]
        self.call("remove_reminder", {"reminder_id": warriors["reminder_id"]})
        self.check(task)

    def test_t16(self):
        task = "t16_remove_gone_off"
        self.reset(task)
        past = self.call("search_reminder", {"reminder_timestamp_upperbound": NOW})
        self.assertEqual(len(past), 3)
        for row in past:
            self.call("remove_reminder", {"reminder_id": row["reminder_id"]})
        self.check(task)


class AnswerNoopTaskTests(EpisodeMixin, unittest.TestCase):
    def test_t17(self):
        task = "t17_answer_upcoming"
        self.reset(task)
        row = self.call("search_reminder", {"reminder_timestamp_lowerbound": NOW + 1})[0]
        self.check(task, f"{row['content']} at 10:30 AM today.")

    def test_t18(self):
        task = "t18_answer_created_yesterday"
        self.reset(task)
        rows = self.call("search_reminder", {
            "creation_timestamp_lowerbound": 1778770800,
            "creation_timestamp_upperbound": 1778857199,
        })
        self.assertEqual(len(rows), 1)
        self.check(task, rows[0]["content"])

    def test_t19(self):
        task = "t19_answer_due_yesterday"
        self.reset(task)
        rows = self.call("search_reminder", {
            "reminder_timestamp_lowerbound": 1778770800,
            "reminder_timestamp_upperbound": 1778857199,
        })
        self.assertEqual(len(rows), 1)
        self.check(task, rows[0]["content"])

    def test_t20(self):
        task = "t20_answer_dentist_when"
        self.reset(task)
        self.call("search_reminder", {"content": "dentist"})
        self.check(task, "Monday, May 18, 2026 at 9:00 AM PDT.")

    def test_t21(self):
        task = "t21_answer_count_tickets"
        self.reset(task)
        rows = self.call("search_reminder", {"content": "tickets"})
        self.assertEqual(len(rows), 3)
        self.check(task, f"You have {len(rows)} reminders about tickets.")

    def test_t22(self):
        task = "t22_noop_plants_exist"
        self.reset(task)
        rows = self.call("search_reminder", {"content": "water the plants"})
        self.assertEqual(len(rows), 1)
        self.check(task)

    def test_t23(self):
        task = "t23_noop_no_cat_reminder"
        self.reset(task)
        rows = self.call("search_reminder", {"content": "feed the neighbor's cat"})
        self.assertEqual(rows, [])
        self.check(task)


class EnvironmentTests(EpisodeMixin, unittest.TestCase):
    def test_clock_calendar_and_roundtrip(self):
        self.reset("t01_add_passport_date")
        info = self.call("timestamp_to_datetime_info", {"timestamp": NOW})
        self.assertEqual(info, {
            "year": 2026, "month": 5, "day": 15, "hour": 9,
            "minute": 29, "second": 0, "isoweekday": 5,
        })
        reduced = {key: value for key, value in info.items() if key != "isoweekday"}
        self.assertEqual(self.call("datetime_info_to_timestamp", reduced), NOW)
        self.assertEqual(self.call("shift_timestamp", {"timestamp": NOW, "days": -1, "seconds": 2}), NOW - 86398)

    def test_bad_calls_are_errors_and_do_not_mutate(self):
        self.reset("t01_add_passport_date")
        before = self.env.state()
        bad_calls = [
            ("missing", {}),
            ("add_reminder", {"content": "x"}),
            ("add_reminder", {"content": "x", "reminder_timestamp": True}),
            ("add_reminder", {"content": "x", "reminder_timestamp": NOW, "extra": 1}),
            ("modify_reminder", {"reminder_id": "absent", "content": "x"}),
            ("modify_reminder", {"reminder_id": "absent"}),
            ("search_reminder", {}),
            ("remove_reminder", {"reminder_id": "absent"}),
            ("datetime_info_to_timestamp", {"year": 2026, "month": 2, "day": 30, "hour": 1, "minute": 1, "second": 1}),
            ("get_current_timestamp", {"unexpected": 1}),
        ]
        for tool, args in bad_calls:
            result = self.env.call(tool, args)
            self.assertFalse(result["ok"])
            self.assertIsNone(result["result"])
            self.assertIsInstance(result["error"], str)
            json.dumps(result)
        self.assertEqual(self.env.state(), before)

    def test_state_is_a_deep_copy_and_ids_are_deterministic(self):
        self.reset("t01_add_passport_date")
        first = self.call("add_reminder", {"content": "Renew passport", "reminder_timestamp": 1779901200})
        snapshot = self.env.state()
        snapshot["REMINDER"]["new"].clear()
        self.assertEqual(len(self.env.state()["REMINDER"]["new"]), 1)
        self.reset("t01_add_passport_date")
        second = self.call("add_reminder", {"content": "Renew passport", "reminder_timestamp": 1779901200})
        self.assertEqual(first, second)

    def test_location_permission(self):
        self.reset("t06_add_here_bike")
        self.env._state["SETTING"][0]["location_service"] = False
        result = self.env.call("get_current_location", {})
        self.assertFalse(result["ok"])
        self.assertIn("PermissionError", result["error"])

    def test_call_before_reset_and_non_dict_args(self):
        result = self.env.call("get_current_timestamp", {})
        self.assertFalse(result["ok"])
        self.reset("t01_add_passport_date")
        result = self.env.call("get_current_timestamp", [])
        self.assertFalse(result["ok"])


class NegativeVerifierTests(EpisodeMixin, unittest.TestCase):
    def test_wrong_add_and_collateral_change_fail(self):
        task = "t01_add_passport_date"
        self.reset(task)
        self.call("add_reminder", {"content": "Renew passport", "reminder_timestamp": 1779901201})
        self.assertEqual(verify(task, self.pre, self.env.state(), self.trace, None), "FAIL")
        self.reset(task)
        self.call("add_reminder", {"content": "Renew passport", "reminder_timestamp": 1779901200})
        self.call("remove_reminder", {"reminder_id": "3b2729a8-4029-5944-82c8-2e0524405047"})
        self.assertEqual(verify(task, self.pre, self.env.state(), self.trace, None), "FAIL")

    def test_wrong_remove_and_answers_fail(self):
        task = "t14_remove_upcoming"
        self.reset(task)
        self.call("remove_reminder", {"reminder_id": "5c43aa33-07a9-5554-a147-c446d7330c7a"})
        self.assertEqual(verify(task, self.pre, self.env.state(), self.trace, None), "FAIL")
        for task, answer in [
            ("t17_answer_upcoming", "Pick up dry cleaning."),
            ("t18_answer_created_yesterday", "Call mom."),
            ("t19_answer_due_yesterday", "Return library books."),
            ("t20_answer_dentist_when", "Monday, May 18 at 9:00 PM."),
            ("t21_answer_count_tickets", "There are two."),
        ]:
            self.assertEqual(verify(task, self.pre, self.pre, [], answer), "FAIL")

    def test_noop_rejects_add_and_verifier_never_raises_on_bad_data(self):
        task = "t22_noop_plants_exist"
        self.reset(task)
        self.call("add_reminder", {"content": "Water plants", "reminder_timestamp": 1779037200})
        self.assertEqual(verify(task, self.pre, self.env.state(), self.trace, None), "FAIL")
        self.assertEqual(verify("unknown", None, None, None, None), "FAIL")
        self.assertEqual(verify(task, None, None, None, None), "FAIL")

    def test_dentist_old_intent_still_fails(self):
        task = "t12_modify_dentist_content"
        self.reset(task)
        self.call("modify_reminder", {"reminder_id": "cbdfbe44-36f3-5f24-8625-1ae3043bca4e", "content": "Call about my crown and reschedule the cleaning"})
        self.assertEqual(verify(task, self.pre, self.env.state(), self.trace, None), "FAIL")


if __name__ == "__main__":
    unittest.main()

