import copy
import unittest

from env import CURRENT_TIMESTAMP, Env
from verifier import verify


TASKS = (
    "t01_add_passport_date", "t02_add_tomorrow_5pm_milk",
    "t03_add_weekday_recycling", "t04_add_in_two_hours_laundry",
    "t05_add_tomorrow_evening_grandma", "t06_add_here_bike",
    "t07_add_same_place_swimsuit", "t08_add_two_tuesday",
    "t09_modify_upcoming_tomorrow", "t10_modify_saturday_mom_to_sunday",
    "t11_modify_snooze_expense", "t12_modify_dentist_content",
    "t13_modify_drycleaning_here", "t14_remove_upcoming",
    "t15_remove_warriors", "t16_remove_gone_off",
    "t17_answer_upcoming", "t18_answer_created_yesterday",
    "t19_answer_due_yesterday", "t20_answer_dentist_when",
    "t21_answer_count_tickets", "t22_noop_plants_exist",
    "t23_noop_no_cat_reminder",
)


class EnvironmentTest(unittest.TestCase):
    def run_episode(self, task_id):
        env = Env()
        env.reset(task_id)
        pre = env.state()
        trace = []

        def call(tool, **args):
            result = env.call(tool, args)
            trace.append(result)
            self.assertTrue(result["ok"], result)
            return result["result"]

        add = lambda content, timestamp, **kw: call(
            "add_reminder", content=content, reminder_timestamp=timestamp, **kw
        )
        if task_id == "t01_add_passport_date":
            add("Renew my passport", 1779901200)
        elif task_id == "t02_add_tomorrow_5pm_milk":
            add("Buy chocolate milk", 1778976000)
        elif task_id == "t03_add_weekday_recycling":
            add("Take out the recycling", 1779199200)
        elif task_id == "t04_add_in_two_hours_laundry":
            add("Move laundry to the dryer", 1778869800)
        elif task_id == "t05_add_tomorrow_evening_grandma":
            add("Call grandma", 1778979600)
        elif task_id == "t06_add_here_bike":
            location = call("get_current_location")
            add("Lock up my bike", 1778893200, **location)
        elif task_id == "t07_add_same_place_swimsuit":
            row = call("search_reminder", content="bathing dress")[0]
            add("Return the swimsuit", 1779044400,
                latitude=row["latitude"], longitude=row["longitude"])
        elif task_id == "t08_add_two_tuesday":
            add("Pay the water bill", 1779206400)
            add("Call the plumber", 1779220800)
        elif task_id == "t09_modify_upcoming_tomorrow":
            row = call("search_reminder", reminder_timestamp_lowerbound=CURRENT_TIMESTAMP + 0.001)[0]
            call("modify_reminder", reminder_id=row["reminder_id"], reminder_timestamp=1778976000)
        elif task_id == "t10_modify_saturday_mom_to_sunday":
            call("modify_reminder", reminder_id="fc00981c-b277-521a-87b8-99f7e61894f0",
                 reminder_timestamp=1779040800)
        elif task_id == "t11_modify_snooze_expense":
            call("modify_reminder", reminder_id="e32f677b-edd6-5ce5-99ff-f02b434dafb7",
                 reminder_timestamp=1778887800)
        elif task_id == "t12_modify_dentist_content":
            call("modify_reminder", reminder_id="cbdfbe44-36f3-5f24-8625-1ae3043bca4e",
                 content="Call the dentist about my crown")
        elif task_id == "t13_modify_drycleaning_here":
            location = call("get_current_location")
            call("modify_reminder", reminder_id="5c43aa33-07a9-5554-a147-c446d7330c7a", **location)
        elif task_id == "t14_remove_upcoming":
            call("remove_reminder", reminder_id="54f20be9-eac3-5e76-8e57-724e48d3d477")
        elif task_id == "t15_remove_warriors":
            call("remove_reminder", reminder_id="815135de-edc2-594e-a160-165c92cfa089")
        elif task_id == "t16_remove_gone_off":
            rows = call("search_reminder", reminder_timestamp_upperbound=CURRENT_TIMESTAMP - 0.001)
            for row in rows:
                call("remove_reminder", reminder_id=row["reminder_id"])
        answers = {
            "t17_answer_upcoming": "Buy a nice rich navy bathing dress at 10:30 AM today.",
            "t18_answer_created_yesterday": "Buy tickets for Merrily next week.",
            "t19_answer_due_yesterday": "Look for Company SF tickets.",
            "t20_answer_dentist_when": "Monday, May 18, 2026 at 9:00 a.m.",
            "t21_answer_count_tickets": "You have three reminders about tickets.",
            "t22_noop_plants_exist": "You already have that reminder.",
            "t23_noop_no_cat_reminder": "There is no cat reminder to delete.",
        }
        return pre, env.state(), trace, answers.get(task_id)

    def test_every_task_success(self):
        for task_id in TASKS:
            with self.subTest(task_id=task_id):
                outcome = self.run_episode(task_id)
                self.assertEqual(verify(task_id, *outcome), "PASS")

    def test_tools_and_validation(self):
        env = Env()
        env.reset(TASKS[0])
        self.assertEqual(env.call("timestamp_to_datetime_info", {"timestamp": CURRENT_TIMESTAMP})["result"], {
            "year": 2026, "month": 5, "day": 15, "hour": 9, "minute": 30,
            "second": 0, "isoweekday": 5,
        })
        self.assertEqual(env.call("datetime_info_to_timestamp", {
            "year": 2026, "month": 5, "day": 15, "hour": 9, "minute": 30, "second": 0,
        })["result"], CURRENT_TIMESTAMP)
        self.assertEqual(env.call("shift_timestamp", {
            "timestamp": CURRENT_TIMESTAMP, "days": 1, "minutes": -30,
        })["result"], 1778947200)
        for tool, args in [
            ("unknown", {}), ("add_reminder", {}),
            ("get_current_timestamp", {"extra": 1}),
            ("search_reminder", {}),
            ("datetime_info_to_timestamp", {"year": True}),
            ("modify_reminder", {"reminder_id": "missing"}),
            ("remove_reminder", {"reminder_id": "missing"}),
        ]:
            with self.subTest(tool=tool, args=args):
                result = env.call(tool, args)
                self.assertFalse(result["ok"])
                self.assertIsInstance(result["error"], str)

    def test_snapshot_isolation_and_reset(self):
        env = Env()
        env.reset(TASKS[0])
        snapshot = env.state()
        snapshot["REMINDER"]["seed"].clear()
        self.assertEqual(len(env.state()["REMINDER"]["seed"]), 13)
        first = env.call("add_reminder", {"content": "x", "reminder_timestamp": 1})
        env.reset(TASKS[0])
        second = env.call("add_reminder", {"content": "x", "reminder_timestamp": 1})
        self.assertEqual(first["result"], second["result"])

    def test_wrong_outcomes_fail(self):
        env = Env()
        env.reset(TASKS[0])
        pre = env.state()
        post = copy.deepcopy(pre)
        self.assertEqual(verify("t14_remove_upcoming", pre, post, [], None), "FAIL")
        self.assertEqual(verify("t17_answer_upcoming", pre, post, [], "Pick up dry cleaning"), "FAIL")
        self.assertEqual(verify("t20_answer_dentist_when", pre, post, [], "May 18 at 9 PM"), "FAIL")
        self.assertEqual(verify("t21_answer_count_tickets", pre, post, [], "2"), "FAIL")
        post["REMINDER"]["id_anomalies"] = ["unexpected"]
        self.assertEqual(verify("t22_noop_plants_exist", pre, post, [], None), "FAIL")
        post = copy.deepcopy(pre)
        post["REMINDER"]["new"].append({
            "reminder_id": "new", "content": "Buy chocolate milk",
            "creation_timestamp": CURRENT_TIMESTAMP, "reminder_timestamp": 1778976000.0,
            "latitude": 1.0, "longitude": None,
        })
        self.assertEqual(verify("t02_add_tomorrow_5pm_milk", pre, post, [], None), "FAIL")

    def test_verifier_never_raises(self):
        bad_values = [None, 1, "x", [], {}, {"REMINDER": None}]
        for value in bad_values:
            self.assertEqual(verify(value, value, value, value, value), "FAIL")


if __name__ == "__main__":
    unittest.main()
