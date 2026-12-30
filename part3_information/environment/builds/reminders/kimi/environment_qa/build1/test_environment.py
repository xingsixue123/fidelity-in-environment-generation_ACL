import copy
import json
import math
import unittest
from pathlib import Path

from env import Env, NOW
from verifier import verify


PRE_PATH = Path(
    "<data>/"
    "state_000.json"
)
PRE = json.loads(PRE_PATH.read_text())
SEED = PRE["REMINDER"]["seed"]
IDS = {
    "mom_saturday": "fc00981c-b277-521a-87b8-99f7e61894f0",
    "bathing": "54f20be9-eac3-5e76-8e57-724e48d3d477",
    "expense": "e32f677b-edd6-5ce5-99ff-f02b434dafb7",
    "dentist": "cbdfbe44-36f3-5f24-8625-1ae3043bca4e",
    "dry": "5c43aa33-07a9-5554-a147-c446d7330c7a",
    "warriors": "815135de-edc2-594e-a160-165c92cfa089",
}


def converted(year, month, day, hour, minute=0, second=0):
    env = Env()
    env.reset("t01_add_passport_date")
    result = env.call(
        "datetime_info_to_timestamp",
        dict(year=year, month=month, day=day, hour=hour, minute=minute, second=second),
    )
    assert result["ok"], result
    return result["result"]


def added(task, content, timestamp, **coordinates):
    env = Env()
    env.reset(task)
    trace = [env.call("add_reminder", dict(content=content, reminder_timestamp=timestamp, **coordinates))]
    assert trace[-1]["ok"], trace[-1]
    return verify(task, PRE, env.state(), trace, None)


def modified(task, reminder_id, **fields):
    env = Env()
    env.reset(task)
    trace = [env.call("modify_reminder", dict(reminder_id=reminder_id, **fields))]
    assert trace[-1]["ok"], trace[-1]
    return verify(task, PRE, env.state(), trace, None)


class ToolTests(unittest.TestCase):
    def test_clock_and_calendar(self):
        env = Env()
        env.reset("t01_add_passport_date")
        self.assertEqual(env.call("get_current_timestamp", {})["result"], NOW)
        self.assertEqual(converted(2026, 5, 27, 10), 1779901200.0)
        info = env.call("timestamp_to_datetime_info", {"timestamp": NOW})["result"]
        self.assertEqual(info, dict(year=2026, month=5, day=15, hour=9, minute=30, second=0, isoweekday=5))
        shifted = env.call("shift_timestamp", {"timestamp": NOW, "hours": 2})
        self.assertEqual(shifted["result"], 1778869800.0)

    def test_types_ranges_and_unknown_calls(self):
        env = Env()
        env.reset("t01_add_passport_date")
        original = env.state()
        cases = [
            ("add_reminder", {"content": "x", "reminder_timestamp": 1.0}),
            ("add_reminder", {"content": "x", "reminder_timestamp": "1779901200"}),
            ("shift_timestamp", {"timestamp": NOW, "hours": 1.0}),
            ("search_reminder", {}),
            ("modify_reminder", {"reminder_id": "unknown"}),
            ("no_such_tool", {}),
        ]
        for tool, args in cases:
            result = env.call(tool, args)
            self.assertFalse(result["ok"])
            self.assertIsNone(result["result"])
            self.assertIsInstance(result["error"], str)
            self.assertEqual(env.state(), original)
        self.assertTrue(env.call("shift_timestamp", {"timestamp": NOW, "days": True})["ok"])
        self.assertTrue(env.call("add_reminder", {"content": "", "reminder_timestamp": NOW, "latitude": True, "longitude": False})["ok"])
        row = env.state()["REMINDER"]["new"][0]
        self.assertEqual((row["latitude"], row["longitude"]), (1.0, 0.0))

    def test_write_order_and_returns(self):
        env = Env()
        env.reset("t01_add_passport_date")
        added_id = env.call("add_reminder", {"content": "x", "reminder_timestamp": NOW})["result"]
        self.assertIsNone(env.call("modify_reminder", {"reminder_id": added_id, "content": "y"})["result"])
        self.assertEqual(env.call("remove_reminder", {"reminder_id": added_id})["result"], added_id)
        self.assertEqual(env.state()["REMINDER"]["new"], [])
        result = env.call("modify_reminder", {"reminder_id": IDS["bathing"], "content": "z"})
        self.assertTrue(result["ok"])
        rows = env.call("search_reminder", {"reminder_timestamp_lowerbound": NOW - 1e7})["result"]
        self.assertEqual(rows[-1]["reminder_id"], IDS["bathing"])
        self.assertIn(IDS["bathing"], env.state()["REMINDER"]["seed"])

    def test_explicit_null_and_surrogate(self):
        env = Env()
        env.reset("t01_add_passport_date")
        result = env.call("modify_reminder", {"reminder_id": IDS["bathing"], "latitude": None})
        self.assertTrue(result["ok"])
        row = env.state()["REMINDER"]["seed"][IDS["bathing"]]
        self.assertIsNone(row["latitude"])
        self.assertIsNotNone(row["longitude"])
        result = env.call("modify_reminder", {"reminder_id": IDS["bathing"], "content": "\ud83e"})
        self.assertFalse(result["ok"])
        self.assertNotIn(IDS["bathing"], env.state()["REMINDER"]["seed"])

    def test_search_examples(self):
        env = Env()
        env.reset("t01_add_passport_date")
        expected = {"feed the neighbor's cat": 1, "water the plants": 4, "rent": 6}
        for query, count in expected.items():
            result = env.call("search_reminder", {"content": query})
            self.assertTrue(result["ok"])
            self.assertEqual(len(result["result"]), count, query)
        self.assertEqual(env.call("search_reminder", {"content": ""})["result"], [])


class VerifierActionTests(unittest.TestCase):
    def test_additions(self):
        cases = [
            ("t01_add_passport_date", "Renewing passports", converted(2026, 5, 27, 10), {}),
            ("t02_add_tomorrow_5pm_milk", "Buy choc milk", converted(2026, 5, 16, 17), {}),
            ("t03_add_weekday_recycling", "Take out the recycling", converted(2026, 5, 19, 7), {}),
            ("t04_add_in_two_hours_laundry", "Move washing to drier", NOW + 7200, {}),
            ("t05_add_tomorrow_evening_grandma", "Telephone grandmother", converted(2026, 5, 16, 21), {}),
            ("t06_add_here_bike", "Lock my bicycle", converted(2026, 5, 15, 18), {"latitude": 37.3346, "longitude": -122.0091}),
            ("t07_add_same_place_swimsuit", "Bring the swim suit back", converted(2026, 5, 17, 12), {"latitude": 37.3238, "longitude": -122.0396}),
        ]
        for task, content, timestamp, coordinates in cases:
            self.assertEqual(added(task, content, timestamp, **coordinates), "PASS", task)

    def test_two_additions(self):
        env = Env()
        task = "t08_add_two_tuesday"
        env.reset(task)
        env.call("add_reminder", {"content": "Call the plumber", "reminder_timestamp": converted(2026, 5, 19, 13)})
        env.call("add_reminder", {"content": "Pay the water bill", "reminder_timestamp": converted(2026, 5, 19, 9)})
        self.assertEqual(verify(task, PRE, env.state(), [], ""), "PASS")
        env.call("add_reminder", {"content": "extra", "reminder_timestamp": NOW})
        self.assertEqual(verify(task, PRE, env.state(), [], ""), "FAIL")

    def test_modifications(self):
        self.assertEqual(modified("t09_modify_upcoming_tomorrow", IDS["bathing"], reminder_timestamp=converted(2026, 5, 16, 17)), "PASS")
        self.assertEqual(modified("t10_modify_saturday_mom_to_sunday", IDS["mom_saturday"], reminder_timestamp=converted(2026, 5, 17, 11)), "PASS")
        self.assertEqual(modified("t11_modify_snooze_expense", IDS["expense"], reminder_timestamp=converted(2026, 5, 15, 16, 30)), "PASS")
        self.assertEqual(modified("t12_modify_dentist_content", IDS["dentist"], content="Call dentist about crown - no need to reschedule the cleaning"), "PASS")
        self.assertEqual(modified("t12_modify_dentist_content", IDS["dentist"], content="Call dentist about crown and reschedule the cleaning"), "FAIL")
        self.assertEqual(modified("t13_modify_drycleaning_here", IDS["dry"], latitude=37.3346, longitude=-122.0091), "PASS")

    def test_removals(self):
        for task, ids in [
            ("t14_remove_upcoming", [IDS["bathing"]]),
            ("t15_remove_warriors", [IDS["warriors"]]),
            ("t16_remove_gone_off", ["61744ad0-ca0e-58b1-8892-e1978cc5b5e8", "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129", "da2b856e-9390-511f-bcbe-7005f72cbf5e"]),
        ]:
            env = Env()
            env.reset(task)
            for reminder_id in ids:
                self.assertTrue(env.call("remove_reminder", {"reminder_id": reminder_id})["ok"])
            self.assertEqual(verify(task, PRE, env.state(), [], None), "PASS", task)

    def test_noops_and_tampering(self):
        for task in ("t22_noop_plants_exist", "t23_noop_no_cat_reminder"):
            self.assertEqual(verify(task, PRE, copy.deepcopy(PRE), [], None), "PASS")
            post = copy.deepcopy(PRE)
            post["SETTING"][0]["wifi"] = False
            self.assertEqual(verify(task, PRE, post, [], None), "FAIL")
        post = copy.deepcopy(PRE)
        post["SANDBOX"]["rows"] += 1
        self.assertEqual(verify("t17_answer_upcoming", PRE, post, [], "navy"), "FAIL")


class VerifierAnswerTests(unittest.TestCase):
    def check(self, task, good=(), bad=()):
        for answer in good:
            self.assertEqual(verify(task, PRE, copy.deepcopy(PRE), [], answer), "PASS", answer)
        for answer in bad:
            self.assertEqual(verify(task, PRE, copy.deepcopy(PRE), [], answer), "FAIL", answer)

    def test_upcoming(self):
        self.check(
            "t17_answer_upcoming",
            ["Your navy bathing dress is next at 10:30 AM today, Friday 5/15/2026.", "Bathing dress; Merrily already went off."],
            ["Merrily went off; bathing dress is next.", "The navy bathing dress already went off.", "Bathing dress tomorrow at 10:30.", "Bathing dress at 8:30.", None],
        )

    def test_created_and_due_yesterday(self):
        self.check("t18_answer_created_yesterday", ["Merrily tickets", "Merrily, not the Warriors game"], ["The Warriors game, not Merrily", "books"])
        self.check("t19_answer_due_yesterday", ["Company SF tickets"], ["Library books; Company SF tickets", "Merrily"])

    def test_dentist(self):
        self.check(
            "t20_answer_dentist_when",
            ["Monday, May 18 at 9:00 AM", "2026-05-18 09:00", "The 18th at 9am", "Created Tuesday May 12 at 1:20 PM and due Monday May 18 at 9am"],
            ["Monday at 9am", "May 18 at 9:01 AM", "May 18 at 9pm", "Tuesday May 19 at 9am", "Created Tuesday May 11 at 1:20 PM and due May 18 at 9am"],
        )

    def test_count(self):
        self.check(
            "t21_answer_count_tickets",
            ["3", "There are three ticket reminders; one is upcoming.", "3: Warriors, Merrily, and Company SF"],
            ["2 or 3", "3: Warriors, Merrily, and library books", "3: Warriors, Merrily, and the game", ""],
        )


if __name__ == "__main__":
    unittest.main()
