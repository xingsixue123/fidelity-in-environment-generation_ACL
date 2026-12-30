import unittest

from env import Env, NOW
from verifier import (
    BATHING, DENTIST, DRY_CLEANING, EXPENSE, MOM_SATURDAY, WARRIORS, verify,
)


class EnvironmentTests(unittest.TestCase):
    def setUp(self):
        self.env = Env()
        self.env.reset("t01_add_passport_date")

    def test_clock_and_calendar(self):
        self.assertEqual(self.env.call("get_current_timestamp", {})["result"], NOW)
        converted = self.env.call("timestamp_to_datetime_info", {"timestamp": NOW})["result"]
        self.assertEqual(converted, {"year": 2026, "month": 5, "day": 15, "hour": 9, "minute": 30, "second": 0, "isoweekday": 5})
        args = {"year": 2026, "month": 5, "day": 27, "hour": 10, "minute": 0, "second": 0}
        self.assertEqual(self.env.call("datetime_info_to_timestamp", args)["result"], 1779901200.0)
        self.assertEqual(self.env.call("shift_timestamp", {"timestamp": NOW, "hours": 2})["result"], 1778869800.0)

    def test_add_search_modify_remove(self):
        added = self.env.call("add_reminder", {"content": "Renew passport", "reminder_timestamp": 1779901200})
        self.assertTrue(added["ok"])
        reminder_id = added["result"]
        found = self.env.call("search_reminder", {"content": "passport"})
        self.assertEqual([row["reminder_id"] for row in found["result"]], [reminder_id])
        modified = self.env.call("modify_reminder", {"reminder_id": reminder_id, "content": "Renew my passport"})
        self.assertTrue(modified["ok"])
        self.assertEqual(modified["result"], {})
        self.assertEqual(self.env.state()["REMINDER"]["new"][0]["creation_timestamp"], NOW)
        self.assertEqual(self.env.call("remove_reminder", {"reminder_id": reminder_id})["result"], reminder_id)
        self.assertEqual(self.env.state()["REMINDER"]["new"], [])

    def test_bad_calls_never_raise(self):
        bad_calls = [
            ("unknown", {}), ("add_reminder", {}),
            ("add_reminder", {"content": "x", "reminder_timestamp": "tomorrow"}),
            ("modify_reminder", {"reminder_id": "missing"}),
            ("search_reminder", {}), ("remove_reminder", {"reminder_id": "missing"}),
            ("timestamp_to_datetime_info", {"timestamp": float("nan")}),
            ("datetime_info_to_timestamp", {"year": 2026, "month": 2, "day": 30, "hour": 0, "minute": 0, "second": 0}),
            ("get_current_timestamp", {"extra": 1}),
        ]
        for tool, args in bad_calls:
            with self.subTest(tool=tool, args=args):
                result = self.env.call(tool, args)
                self.assertFalse(result["ok"])
                self.assertIsNone(result["result"])
                self.assertIsInstance(result["error"], str)

    def test_state_is_a_copy_and_reset_is_deterministic(self):
        state = self.env.state()
        state["CONTACT"].clear()
        self.assertTrue(self.env.state()["CONTACT"])
        first = self.env.call("add_reminder", {"content": "x", "reminder_timestamp": NOW})["result"]
        self.env.reset("t01_add_passport_date")
        second = self.env.call("add_reminder", {"content": "x", "reminder_timestamp": NOW})["result"]
        self.assertEqual(first, second)


class VerifierTests(unittest.TestCase):
    def setUp(self):
        self.env = Env()

    def reset(self, task):
        self.env.reset(task)
        self.pre = self.env.state()

    def check(self, task, answer=None):
        self.assertEqual(verify(task, self.pre, self.env.state(), [], answer), "PASS")

    def test_add_tasks(self):
        cases = [
            ("t01_add_passport_date", "Renew passport", 1779901200),
            ("t02_add_tomorrow_5pm_milk", "Buy choc milk", 1778976000),
            ("t03_add_weekday_recycling", "Take out recycling", 1779199200),
            ("t04_add_in_two_hours_laundry", "Move wash to drier", 1778869800),
            ("t05_add_tomorrow_evening_grandma", "Telephone grandmother", 1778990400),
        ]
        for task, content, timestamp in cases:
            with self.subTest(task=task):
                self.reset(task)
                self.env.call("add_reminder", {"content": content, "reminder_timestamp": timestamp})
                self.check(task)
        self.reset("t06_add_here_bike")
        location = self.env.call("get_current_location", {})["result"]
        self.env.call("add_reminder", {"content": "Lock bicycle", "reminder_timestamp": 1778893200, **location})
        self.check("t06_add_here_bike")
        self.reset("t07_add_same_place_swimsuit")
        source = self.pre["REMINDER"]["seed"][BATHING]
        self.env.call("add_reminder", {"content": "Bring the swim suit back", "reminder_timestamp": 1779044400, "latitude": source["latitude"], "longitude": source["longitude"]})
        self.check("t07_add_same_place_swimsuit")

    def test_two_tuesday_and_duplicate_rejection(self):
        task = "t08_add_two_tuesday"
        self.reset(task)
        self.env.call("add_reminder", {"content": "Call plumber", "reminder_timestamp": 1779220800})
        self.env.call("add_reminder", {"content": "Water bill", "reminder_timestamp": 1779206400})
        self.check(task)
        self.env.call("add_reminder", {"content": "Water bill", "reminder_timestamp": 1779206400})
        self.assertEqual(verify(task, self.pre, self.env.state(), [], None), "FAIL")

    def test_modify_tasks(self):
        cases = [
            ("t09_modify_upcoming_tomorrow", BATHING, 1778976000),
            ("t10_modify_saturday_mom_to_sunday", MOM_SATURDAY, 1779040800),
            ("t11_modify_snooze_expense", EXPENSE, 1778887800),
        ]
        for task, reminder_id, timestamp in cases:
            with self.subTest(task=task):
                self.reset(task)
                self.env.call("modify_reminder", {"reminder_id": reminder_id, "reminder_timestamp": timestamp})
                self.check(task)
        self.reset("t12_modify_dentist_content")
        self.env.call("modify_reminder", {"reminder_id": DENTIST, "content": "Call dental office about crown - no need to reschedule the cleaning"})
        self.check("t12_modify_dentist_content")
        self.reset("t12_modify_dentist_content")
        self.env.call("modify_reminder", {"reminder_id": DENTIST, "content": "Call dentist about crown; rescheduling and cleaning unnecessary"})
        self.check("t12_modify_dentist_content")
        self.reset("t13_modify_drycleaning_here")
        location = self.env.call("get_current_location", {})["result"]
        self.env.call("modify_reminder", {"reminder_id": DRY_CLEANING, **location})
        self.check("t13_modify_drycleaning_here")

    def test_remove_and_noop_tasks(self):
        for task, reminder_id in (("t14_remove_upcoming", BATHING), ("t15_remove_warriors", WARRIORS)):
            self.reset(task)
            self.env.call("remove_reminder", {"reminder_id": reminder_id})
            self.check(task)
        self.reset("t16_remove_gone_off")
        for reminder_id, row in list(self.pre["REMINDER"]["seed"].items()):
            if row["reminder_timestamp"] <= NOW:
                self.env.call("remove_reminder", {"reminder_id": reminder_id})
        self.check("t16_remove_gone_off")
        for task in ("t22_noop_plants_exist", "t23_noop_no_cat_reminder"):
            self.reset(task)
            self.check(task)

    def test_answers(self):
        good = {
            "t17_answer_upcoming": "Your upcoming reminder is the navy bathing dress at 10:30 AM today, Friday 5/15.",
            "t18_answer_created_yesterday": "It was Merrily. The Warriors reminder was created earlier.",
            "t19_answer_due_yesterday": "Look for Company SF tickets; the library books were not due yesterday.",
            "t20_answer_dentist_when": "Monday, May 18 at 9:00 AM.",
            "t21_answer_count_tickets": "3 ticket reminders: Warriors, Merrily, and Company SF. One is upcoming.",
        }
        for task, answer in good.items():
            self.reset(task)
            self.check(task, answer)
        bad = {
            "t17_answer_upcoming": "Merrily already went off; your upcoming one is the navy bathing dress.",
            "t18_answer_created_yesterday": "Not Warriors, but Merrily.",
            "t19_answer_due_yesterday": "Not the library books; Company SF tickets.",
            "t20_answer_dentist_when": "Monday at 9am.",
            "t21_answer_count_tickets": "2 or 3.",
        }
        for task, answer in bad.items():
            self.reset(task)
            self.assertEqual(verify(task, self.pre, self.pre, [], answer), "FAIL")
        self.assertEqual(verify("t17_answer_upcoming", self.pre, self.pre, [], "The navy bathing dress isn't upcoming."), "FAIL")
        self.assertEqual(verify("t17_answer_upcoming", self.pre, self.pre, [], "The navy bathing dress is due at 10:30 UTC."), "FAIL")
        self.assertEqual(verify("t20_answer_dentist_when", self.pre, self.pre, [], "Monday, May 18 at 9:60."), "FAIL")

    def test_creation_clause_and_count_exceptions(self):
        task = "t20_answer_dentist_when"
        self.reset(task)
        answer = "Created Tuesday, May 12 at 1:20 PM. It is due Monday, 18 May 2026 at 9am."
        self.check(task, answer)
        self.check(task, "Created Tuesday, May 12 at 1:20 PM, and is due Monday, May 18 at 9am.")
        self.check(task, "Monday, May 18 at 9am (created Tuesday, May 12 at 1:20pm).")
        self.check(task, "It is due Monday, May 18 at 9am, and was created Tuesday, May 12 at 1:20pm.")
        self.check(task, "Monday, May 18 at nine in the morning.")
        task = "t21_answer_count_tickets"
        self.reset(task)
        self.check(task, "Of 13 total reminders, three are about tickets.")
        self.check(task, "1. Warriors\n2. Merrily\n3. Company SF\nThere are three ticket reminders.")
        self.check(task, "13 reminders, 3 tickets.")

    def test_boundaries_and_unrelated_writes(self):
        task = "t01_add_passport_date"
        self.reset(task)
        self.env.call("add_reminder", {"content": "Renew passport", "reminder_timestamp": 1779901260})
        self.assertEqual(verify(task, self.pre, self.env.state(), [], None), "FAIL")
        self.reset(task)
        self.env.call("add_reminder", {"content": "Do not renew passport", "reminder_timestamp": 1779901200})
        self.assertEqual(verify(task, self.pre, self.env.state(), [], None), "FAIL")
        self.reset("t05_add_tomorrow_evening_grandma")
        self.env.call("add_reminder", {"content": "Call grandfather", "reminder_timestamp": 1778976000})
        self.assertEqual(verify("t05_add_tomorrow_evening_grandma", self.pre, self.env.state(), [], None), "FAIL")
        self.reset("t02_add_tomorrow_5pm_milk")
        self.env.call("add_reminder", {"content": "Buy chocolate milkshake", "reminder_timestamp": 1778976000})
        self.assertEqual(verify("t02_add_tomorrow_5pm_milk", self.pre, self.env.state(), [], None), "FAIL")
        self.reset("t17_answer_upcoming")
        post = self.env.state()
        post["SANDBOX"]["rows"] += 1
        self.assertEqual(verify("t17_answer_upcoming", self.pre, post, [], "navy bathing dress"), "FAIL")

    def test_malformed_verifier_inputs(self):
        self.assertEqual(verify("bad", None, None, None, None), "FAIL")
        self.assertEqual(verify("t01_add_passport_date", {}, {}, [], None), "FAIL")


if __name__ == "__main__":
    unittest.main()
