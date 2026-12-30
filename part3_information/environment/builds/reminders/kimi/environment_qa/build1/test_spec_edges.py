import copy
import json
import math
import random
import unittest
import uuid

from env import Env, MAX_TIMESTAMP, MIN_TIMESTAMP, NOW
from verifier import verify

from test_environment import IDS, PRE, added, converted, modified


class ToolContractEdgeTests(unittest.TestCase):
    def setUp(self):
        self.env = Env()
        self.env.reset("t01_add_passport_date")

    def test_numeric_contract(self):
        self.assertTrue(self.env.call("add_reminder", {"content": "min", "reminder_timestamp": MIN_TIMESTAMP})["ok"])
        self.assertTrue(self.env.call("add_reminder", {"content": "max", "reminder_timestamp": MAX_TIMESTAMP})["ok"])
        result = self.env.call("add_reminder", {"content": "nan", "reminder_timestamp": math.nan})
        self.assertTrue(result["ok"])
        self.assertTrue(math.isnan(self.env.state()["REMINDER"]["new"][-1]["reminder_timestamp"]))
        json.dumps(self.env.state())
        self.assertFalse(self.env.call("datetime_info_to_timestamp", dict(year=2026, month=5, day=1, hour=10.0, minute=0, second=0))["ok"])
        result = self.env.call("datetime_info_to_timestamp", dict(year=2026, month=True, day=1, hour=0, minute=0, second=0))
        self.assertTrue(result["ok"])
        january = self.env.call("timestamp_to_datetime_info", {"timestamp": result["result"]})
        self.assertEqual(january["result"]["month"], 1)

    def test_validation_precedence_and_shape(self):
        result = self.env.call("modify_reminder", {"reminder_id": "missing"})
        self.assertTrue(result["error"].startswith("ValueError: No update information given."))
        result = self.env.call("modify_reminder", {"reminder_id": "missing", "content": "x"})
        self.assertEqual(result["error"], "NoDataError: No db entry matching reminder_id='missing' found")
        result = self.env.call("remove_reminder", {"reminder_id": "missing"})
        self.assertTrue(result["error"].startswith("NoDataError: No db entry matching predicate=<Expr "))
        result = self.env.call("no_such_tool", {})
        self.assertEqual(result, {"tool": "no_such_tool", "args": {}, "ok": False, "result": None, "error": "Unknown tool 'no_such_tool': not part of this unit's surface"})
        for args in (None, [], "x", 1):
            self.assertFalse(self.env.call("get_current_timestamp", args)["ok"])

    def test_add_allows_past_duplicates_and_empty_content(self):
        for content in ("", "   ", "Water the plants", "Water the plants"):
            result = self.env.call("add_reminder", {"content": content, "reminder_timestamp": NOW - 100})
            self.assertTrue(result["ok"])
            self.assertEqual(uuid.UUID(result["result"]).version, 4)
        self.assertEqual(len(self.env.state()["REMINDER"]["new"]), 4)

    def test_search_bounds_exact_location_and_punctuation(self):
        result = self.env.call("search_reminder", {"reminder_timestamp_lowerbound": NOW, "reminder_timestamp_upperbound": NOW})
        self.assertEqual(result["result"], [])
        result = self.env.call("search_reminder", {"reminder_timestamp_lowerbound": NOW, "reminder_timestamp_upperbound": NOW + 3600})
        self.assertEqual([row["reminder_id"] for row in result["result"]], [IDS["bathing"]])
        result = self.env.call("search_reminder", {"reminder_timestamp_lowerbound": NOW + 1, "reminder_timestamp_upperbound": NOW})
        self.assertEqual(result["result"], [])
        result = self.env.call("search_reminder", {"latitude": 37.32379})
        self.assertEqual(result["result"], [])
        result = self.env.call("search_reminder", {"latitude": 37.3237926356735})
        self.assertEqual(len(result["result"]), 1)
        result = self.env.call("search_reminder", {"content": "  DENTIST!! "})
        self.assertEqual(result["result"][0]["reminder_id"], IDS["dentist"])
        self.assertFalse(self.env.call("search_reminder", {"latitude": None})["ok"])
        self.assertEqual(self.env.call("search_reminder", {"creation_timestamp_lowerbound": math.nan})["result"], [])

    def test_state_is_defensive_and_nonreminder_frames_stay_fixed(self):
        snapshot = self.env.state()
        snapshot["CONTACT"].clear()
        snapshot["REMINDER"]["seed"].clear()
        self.assertNotEqual(snapshot, self.env.state())
        before = self.env.state()
        self.env.call("add_reminder", {"content": "x", "reminder_timestamp": NOW})
        after = self.env.state()
        for key in ("CONTACT", "MESSAGING", "SETTING", "SANDBOX"):
            self.assertEqual(before[key], after[key])

    def test_location_permission_and_coordinate_independence(self):
        self.assertEqual(self.env.call("get_current_location", {})["result"], {"latitude": 37.334606, "longitude": -122.009102})
        self.env._state["SETTING"][0]["location_service"] = False
        result = self.env.call("get_current_location", {})
        self.assertEqual(result["error"], "PermissionError: Location service is not enabled.")
        self.env._state["SETTING"][0]["location_service"] = True
        result = self.env.call("modify_reminder", {"reminder_id": IDS["bathing"], "longitude": None})
        self.assertTrue(result["ok"])
        row = self.env.state()["REMINDER"]["seed"][IDS["bathing"]]
        self.assertIsNotNone(row["latitude"])
        self.assertIsNone(row["longitude"])

    def test_invalid_dates_and_local_shifts(self):
        for components in [
            dict(year=2026, month=13, day=1, hour=0, minute=0, second=0),
            dict(year=2026, month=4, day=31, hour=0, minute=0, second=0),
            dict(year=2026, month=1, day=1, hour=24, minute=0, second=0),
            dict(year=2026, month=1, day=1, hour=0, minute=60, second=0),
            dict(year=0, month=1, day=1, hour=0, minute=0, second=0),
        ]:
            result = self.env.call("datetime_info_to_timestamp", components)
            self.assertFalse(result["ok"])
            self.assertTrue(result["error"].startswith("ValueError:"))
        result = self.env.call("shift_timestamp", {"timestamp": NOW, "days": -1, "seconds": 30})
        self.assertEqual(result["result"], NOW - 86400 + 30)
        result = self.env.call("shift_timestamp", {"timestamp": MIN_TIMESTAMP, "weeks": -200000})
        self.assertEqual(result["error"], "OverflowError: date value out of range")


class VerifierBoundaryTests(unittest.TestCase):
    def test_stated_time_and_duration_boundaries(self):
        target = converted(2026, 5, 27, 10)
        self.assertEqual(added("t01_add_passport_date", "renew passport", target - 60), "FAIL")
        self.assertEqual(added("t01_add_passport_date", "renew passport", target - 59.999), "PASS")
        self.assertEqual(added("t01_add_passport_date", "renew passport", target + 60), "FAIL")
        self.assertEqual(added("t04_add_in_two_hours_laundry", "laundry dryer", NOW + 7200 - 60), "PASS")
        self.assertEqual(added("t04_add_in_two_hours_laundry", "laundry dryer", NOW + 7200 + 60.001), "FAIL")
        target = PRE["REMINDER"]["seed"][IDS["expense"]]["reminder_timestamp"] + 1800
        self.assertEqual(modified("t11_modify_snooze_expense", IDS["expense"], reminder_timestamp=target + 60), "PASS")
        self.assertEqual(modified("t11_modify_snooze_expense", IDS["expense"], reminder_timestamp=target + 60.01), "FAIL")

    def test_evening_and_location_boundaries(self):
        self.assertEqual(added("t05_add_tomorrow_evening_grandma", "call gran", converted(2026, 5, 16, 16, 59)), "FAIL")
        self.assertEqual(added("t05_add_tomorrow_evening_grandma", "call nana", converted(2026, 5, 16, 21)), "PASS")
        self.assertEqual(added("t05_add_tomorrow_evening_grandma", "call grandma", converted(2026, 5, 16, 21, 0, 1)), "FAIL")
        base = {"latitude": 37.334606, "longitude": -122.009102}
        for delta, expected in ((0.001, "PASS"), (0.001001, "FAIL")):
            coordinates = dict(base)
            coordinates["latitude"] += delta
            self.assertEqual(added("t06_add_here_bike", "lock bike", converted(2026, 5, 15, 18), **coordinates), expected)
        self.assertEqual(added("t06_add_here_bike", "lock bike", converted(2026, 5, 15, 18), latitude=37.334606), "FAIL")

    def test_content_negation_and_synonyms(self):
        self.assertEqual(added("t01_add_passport_date", "do not renew passport", converted(2026, 5, 27, 10)), "FAIL")
        self.assertEqual(added("t01_add_passport_date", "don't forget to renew passport", converted(2026, 5, 27, 10)), "PASS")
        self.assertEqual(added("t05_add_tomorrow_evening_grandma", "Ring Nan", converted(2026, 5, 16, 18)), "FAIL")
        self.assertEqual(added("t05_add_tomorrow_evening_grandma", "Call Grammy", converted(2026, 5, 16, 18)), "FAIL")
        self.assertEqual(added("t05_add_tomorrow_evening_grandma", "FaceTime grand-ma", converted(2026, 5, 16, 18)), "PASS")
        source = {"latitude": 37.3238, "longitude": -122.0396}
        self.assertEqual(added("t07_add_same_place_swimsuit", "take swimming costume back", converted(2026, 5, 17, 12), **source), "FAIL")
        self.assertEqual(added("t07_add_same_place_swimsuit", "take swimwear back", converted(2026, 5, 17, 12), **source), "PASS")

    def test_extra_rows_and_non_target_changes_fail(self):
        post = copy.deepcopy(PRE)
        post["REMINDER"]["new"] = [
            {"content": "renew passport", "creation_timestamp": NOW, "reminder_timestamp": converted(2026, 5, 27, 10), "latitude": None, "longitude": None},
            {"content": "renew passport", "creation_timestamp": NOW, "reminder_timestamp": converted(2026, 5, 27, 10), "latitude": None, "longitude": None},
        ]
        self.assertEqual(verify("t01_add_passport_date", PRE, post, [], None), "FAIL")
        post["REMINDER"]["new"].pop()
        post["REMINDER"]["new"][0]["reminder_timestamp"] = int(post["REMINDER"]["new"][0]["reminder_timestamp"])
        self.assertEqual(verify("t01_add_passport_date", PRE, post, [], None), "FAIL")
        post = copy.deepcopy(PRE)
        post["REMINDER"]["seed"][IDS["dentist"]]["creation_timestamp"] = NOW
        self.assertEqual(verify("t01_add_passport_date", PRE, post, [], None), "FAIL")

    def test_delete_recreate_is_not_modify(self):
        post = copy.deepcopy(PRE)
        row = post["REMINDER"]["seed"].pop(IDS["bathing"])
        row["creation_timestamp"] = NOW
        row["reminder_timestamp"] = converted(2026, 5, 16, 17)
        post["REMINDER"]["new"].append(row)
        self.assertEqual(verify("t09_modify_upcoming_tomorrow", PRE, post, [], None), "FAIL")

    def test_conditional_tasks_require_exact_unchanged_state(self):
        for task in ("t22_noop_plants_exist", "t23_noop_no_cat_reminder"):
            post = copy.deepcopy(PRE)
            post["REMINDER"]["new"].append({"content": "Water the plants", "creation_timestamp": NOW, "reminder_timestamp": 1779037200.0, "latitude": None, "longitude": None})
            self.assertEqual(verify(task, PRE, post, [], "anything"), "FAIL")

    def test_answer_order_temporal_and_count_rules(self):
        cases = [
            ("t17_answer_upcoming", "Merrily already went off; your upcoming one is the navy bathing dress", "FAIL"),
            ("t17_answer_upcoming", "Navy bathing dress; Merrily already went off", "PASS"),
            ("t17_answer_upcoming", "Bathing dress at 10:31", "FAIL"),
            ("t17_answer_upcoming", "Bathing dress was created at 8:30 and is due at 10:30", "PASS"),
            ("t18_answer_created_yesterday", "Warriors, not Merrily", "FAIL"),
            ("t18_answer_created_yesterday", "Merrily, not Warriors", "PASS"),
            ("t19_answer_due_yesterday", "Books, not Company SF", "FAIL"),
            ("t19_answer_due_yesterday", "Company SF, not books", "PASS"),
            ("t20_answer_dentist_when", "Monday at 9am", "FAIL"),
            ("t20_answer_dentist_when", "Monday, May 18 at 9am", "PASS"),
            ("t20_answer_dentist_when", "Monday, May 18 at 9am, not 10am", "FAIL"),
            ("t20_answer_dentist_when", "Created Tuesday May 12 at 1:20pm and due May 18 at 9am", "PASS"),
            ("t20_answer_dentist_when", "Created Tuesday May 11 at 1:20pm and due May 18 at 9am", "FAIL"),
            ("t21_answer_count_tickets", "3 ticket reminders, one is upcoming", "PASS"),
            ("t21_answer_count_tickets", "2 or 3", "FAIL"),
            ("t21_answer_count_tickets", "3: Warriors, the game, and Merrily", "FAIL"),
            ("t21_answer_count_tickets", "13 reminders total; 3 are tickets", "PASS"),
        ]
        for task, answer, expected in cases:
            self.assertEqual(verify(task, PRE, copy.deepcopy(PRE), [], answer), expected, answer)

    def test_malformed_inputs_fail_without_raising(self):
        malformed = [None, {}, [], "x", 1, {"REMINDER": None}]
        for value in malformed:
            self.assertEqual(verify("t01_add_passport_date", value, value, None, None), "FAIL")
        self.assertEqual(verify([], PRE, PRE, [], None), "FAIL")
        randomizer = random.Random(7)
        tools = ["add_reminder", "modify_reminder", "search_reminder", "remove_reminder", "shift_timestamp", "unknown"]
        values = [None, True, 1, 1.0, "x", [], {}, math.nan]
        env = Env()
        env.reset("t01_add_passport_date")
        for _ in range(200):
            args = {randomizer.choice(["content", "reminder_id", "reminder_timestamp", "hours", "unknown"]): randomizer.choice(values)}
            result = env.call(randomizer.choice(tools), args)
            self.assertIn(result["ok"], (True, False))
            self.assertIsInstance(result["error"], (str, type(None)))


if __name__ == "__main__":
    unittest.main()
