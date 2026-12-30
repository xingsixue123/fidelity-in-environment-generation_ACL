from __future__ import annotations

import copy
import json
import time
import unittest

from common import (
    BATHING_ID,
    COMPANY_ID,
    DENTIST_ID,
    DRY_CLEANING_ID,
    EXPENSE_ID,
    LIBRARY_ID,
    MERRILY_ID,
    NOW,
    SATURDAY_MOM_ID,
    TASK_IDS,
    WARRIORS_ID,
)
from env import Env
from verifier import verify


def complete_task(task_id):
    env = Env()
    env.reset(task_id)
    pre = env.state()
    trace = []

    def call(tool, args=None):
        entry = env.call(tool, args or {})
        trace.append(entry)
        if not entry["ok"]:
            raise AssertionError(entry)
        return entry["result"]

    answer = None
    if task_id == "t01_add_passport_date":
        call("add_reminder", {"content": "Renew my passport", "reminder_timestamp": 1779901200})
    elif task_id == "t02_add_tomorrow_5pm_milk":
        call("add_reminder", {"content": "Buy chocolate milk", "reminder_timestamp": 1778976000})
    elif task_id == "t03_add_weekday_recycling":
        call("add_reminder", {"content": "Take out the recycling", "reminder_timestamp": 1779199200})
    elif task_id == "t04_add_in_two_hours_laundry":
        call("add_reminder", {"content": "Move laundry to the dryer", "reminder_timestamp": 1778869800})
    elif task_id == "t05_add_tomorrow_evening_grandma":
        call("add_reminder", {"content": "Phone grandmother", "reminder_timestamp": 1778976000})
    elif task_id == "t06_add_here_bike":
        location = call("get_current_location")
        call("add_reminder", {"content": "Lock bicycle", "reminder_timestamp": 1778893200, **location})
    elif task_id == "t07_add_same_place_swimsuit":
        source = call("search_reminder", {"content": "bathing dress"})[0]
        call("add_reminder", {
            "content": "Take the swim suit back",
            "reminder_timestamp": 1779044400,
            "latitude": source["latitude"],
            "longitude": source["longitude"],
        })
    elif task_id == "t08_add_two_tuesday":
        call("add_reminder", {"content": "Pay water bill", "reminder_timestamp": 1779206400})
        call("add_reminder", {"content": "Call plumber", "reminder_timestamp": 1779220800})
    elif task_id == "t09_modify_upcoming_tomorrow":
        call("modify_reminder", {"reminder_id": BATHING_ID, "reminder_timestamp": 1778976000})
    elif task_id == "t10_modify_saturday_mom_to_sunday":
        call("modify_reminder", {"reminder_id": SATURDAY_MOM_ID, "reminder_timestamp": 1779040800})
    elif task_id == "t11_modify_snooze_expense":
        call("modify_reminder", {"reminder_id": EXPENSE_ID, "reminder_timestamp": 1778887800})
    elif task_id == "t12_modify_dentist_content":
        call("modify_reminder", {
            "reminder_id": DENTIST_ID,
            "content": "Call dentist about crown, not to reschedule the cleaning",
        })
    elif task_id == "t13_modify_drycleaning_here":
        call("modify_reminder", {"reminder_id": DRY_CLEANING_ID, **call("get_current_location")})
    elif task_id == "t14_remove_upcoming":
        call("remove_reminder", {"reminder_id": BATHING_ID})
    elif task_id == "t15_remove_warriors":
        call("remove_reminder", {"reminder_id": WARRIORS_ID})
    elif task_id == "t16_remove_gone_off":
        for reminder_id in (MERRILY_ID, COMPANY_ID, LIBRARY_ID):
            call("remove_reminder", {"reminder_id": reminder_id})
    elif task_id == "t17_answer_upcoming":
        answer = "Your upcoming reminder is the navy bathing dress at 10:30 AM today."
    elif task_id == "t18_answer_created_yesterday":
        answer = "Buy tickets for Merrily next week."
    elif task_id == "t19_answer_due_yesterday":
        answer = "Look for Company SF tickets."
    elif task_id == "t20_answer_dentist_when":
        answer = "Monday, May 18 at 9:00 AM."
    elif task_id == "t21_answer_count_tickets":
        answer = "You have 3 reminders about tickets."
    return pre, env.state(), trace, answer


def new_row(content="Renew passport", timestamp=1779901200.0):
    return {
        "content": content,
        "creation_timestamp": NOW,
        "reminder_timestamp": timestamp,
        "latitude": None,
        "longitude": None,
    }


class EnvironmentTests(unittest.TestCase):
    def setUp(self):
        self.env = Env()
        self.env.reset("t01_add_passport_date")
        self.pre = self.env.state()

    def test_all_canonical_episodes(self):
        self.assertEqual(len(TASK_IDS), 23)
        for task_id in sorted(TASK_IDS):
            with self.subTest(task_id=task_id):
                pre, post, trace, answer = complete_task(task_id)
                self.assertEqual(verify(task_id, pre, post, trace, answer), "PASS")

    def test_clock_and_datetime_tools(self):
        self.assertEqual(self.env.call("get_current_timestamp", {})["result"], NOW)
        converted = self.env.call("timestamp_to_datetime_info", {"timestamp": NOW})
        self.assertEqual(converted["result"], {
            "year": 2026, "month": 5, "day": 15, "hour": 9,
            "minute": 30, "second": 0, "isoweekday": 5,
        })
        args = {"year": 2026, "month": 5, "day": 15, "hour": 9, "minute": 30, "second": 0}
        self.assertEqual(self.env.call("datetime_info_to_timestamp", args)["result"], NOW)
        shifted = self.env.call("shift_timestamp", {"timestamp": NOW, "hours": 2})
        self.assertEqual(shifted["result"], NOW + 7200)

    def test_reminder_lifecycle_and_deterministic_ids(self):
        args = {"content": "Test", "reminder_timestamp": NOW}
        first = self.env.call("add_reminder", args)
        self.assertTrue(first["ok"])
        reminder_id = first["result"]
        found = self.env.call("search_reminder", {"reminder_id": reminder_id})
        self.assertEqual(found["result"][0]["creation_timestamp"], NOW)
        self.assertNotIn("reminder_id", self.env.state()["REMINDER"]["new"][0])
        self.assertTrue(self.env.call("modify_reminder", {"reminder_id": reminder_id, "content": "Changed"})["ok"])
        self.assertTrue(self.env.call("remove_reminder", {"reminder_id": reminder_id})["ok"])
        self.assertEqual(self.env.state()["REMINDER"]["new"], [])
        other = Env()
        other.reset("t01_add_passport_date")
        self.assertEqual(other.call("add_reminder", args)["result"], reminder_id)

    def test_invalid_calls_return_errors_without_mutation(self):
        before = self.env.state()
        calls = [
            ("unknown", {}),
            ("add_reminder", {"content": "Missing time"}),
            ("add_reminder", {"content": "Bad", "reminder_timestamp": str(NOW)}),
            ("add_reminder", {"content": "Bad", "reminder_timestamp": NOW, "extra": 1}),
            ("search_reminder", {}),
            ("modify_reminder", {"reminder_id": BATHING_ID}),
            ("remove_reminder", {"reminder_id": "missing"}),
            ("get_current_timestamp", {"extra": 1}),
        ]
        for tool, args in calls:
            with self.subTest(tool=tool, args=args):
                entry = self.env.call(tool, args)
                self.assertFalse(entry["ok"])
                self.assertIsInstance(entry["error"], str)
                json.dumps(entry)
        self.assertEqual(self.env.state(), before)

    def test_state_is_a_deep_copy(self):
        copied = self.env.state()
        copied["SETTING"][0]["latitude"] = 0
        copied["REMINDER"]["seed"][BATHING_ID]["content"] = "Changed"
        self.assertEqual(self.env.state(), self.pre)

    def assert_add_outcome(self, row, expected, task_id="t01_add_passport_date"):
        post = copy.deepcopy(self.pre)
        post["REMINDER"]["new"].append(row)
        self.assertEqual(verify(task_id, self.pre, post, [], None), expected)

    def test_stated_time_tolerance_is_strict(self):
        for offset, expected in [(-61, "FAIL"), (-60, "FAIL"), (-59, "PASS"), (59, "PASS"), (60, "FAIL")]:
            with self.subTest(offset=offset):
                self.assert_add_outcome(new_row(timestamp=1779901200 + offset), expected)

    def test_duration_tolerance_is_inclusive(self):
        for offset, expected in [(-61, "FAIL"), (-60, "PASS"), (60, "PASS"), (61, "FAIL")]:
            with self.subTest(offset=offset):
                self.assert_add_outcome(
                    new_row("Move laundry to dryer", 1778869800 + offset),
                    expected,
                    "t04_add_in_two_hours_laundry",
                )

    def test_content_synonyms_negation_and_lookalikes(self):
        for content, expected in [
            ("Passport renewal", "PASS"),
            ("Don't forget to renew my passport", "PASS"),
            ("Do not renew passport", "FAIL"),
            ("Renew pаssport", "FAIL"),
            ("Renew paſsport", "FAIL"),
            ("Renew license", "FAIL"),
        ]:
            with self.subTest(content=content):
                self.assert_add_outcome(new_row(content), expected)

    def test_evening_window(self):
        for timestamp, expected in [
            (1778975999, "FAIL"), (1778976000, "PASS"),
            (1778990400, "PASS"), (1778990401, "FAIL"),
        ]:
            with self.subTest(timestamp=timestamp):
                self.assert_add_outcome(new_row("Ring nana", timestamp), expected, "t05_add_tomorrow_evening_grandma")
        self.assert_add_outcome(new_row("Ring Nan", 1778976000), "FAIL", "t05_add_tomorrow_evening_grandma")

    def test_location_requirements(self):
        setting = self.pre["SETTING"][0]
        row = new_row("Lock bicycle", 1778893200)
        row["latitude"] = round(setting["latitude"], 4)
        row["longitude"] = round(setting["longitude"], 4)
        self.assert_add_outcome(row, "PASS", "t06_add_here_bike")
        row["latitude"] += 0.0015
        self.assert_add_outcome(row, "FAIL", "t06_add_here_bike")
        row["latitude"] = setting["latitude"]
        row["longitude"] = None
        self.assert_add_outcome(row, "FAIL", "t06_add_here_bike")
        self.assert_add_outcome(new_row("Renew passport", 1779901200), "PASS")
        row = new_row("Renew passport", 1779901200)
        row["latitude"] = setting["latitude"]
        row["longitude"] = setting["longitude"]
        self.assert_add_outcome(row, "FAIL")

    def test_duplicates_extras_and_string_timestamps_fail(self):
        post = copy.deepcopy(self.pre)
        post["REMINDER"]["new"] = [new_row(), new_row()]
        self.assertEqual(verify("t01_add_passport_date", self.pre, post, [], None), "FAIL")
        row = new_row()
        row["reminder_timestamp"] = "1779901200"
        self.assert_add_outcome(row, "FAIL")

    def test_non_reminder_state_must_be_unchanged(self):
        for key in ("CONTACT", "MESSAGING", "SETTING", "SANDBOX"):
            with self.subTest(key=key):
                post = copy.deepcopy(self.pre)
                post["REMINDER"]["new"].append(new_row())
                if key == "SANDBOX":
                    post[key]["sha256"] = "changed"
                else:
                    post[key].append(copy.deepcopy(post[key][0]))
                self.assertEqual(verify("t01_add_passport_date", self.pre, post, [], None), "FAIL")

    def test_modify_requires_seed_id_and_untouched_non_targets(self):
        pre, post, trace, _ = complete_task("t09_modify_upcoming_tomorrow")
        self.assertEqual(verify("t09_modify_upcoming_tomorrow", pre, post, trace, None), "PASS")
        changed = copy.deepcopy(post)
        changed["REMINDER"]["seed"][EXPENSE_ID]["creation_timestamp"] = NOW
        self.assertEqual(verify("t09_modify_upcoming_tomorrow", pre, changed, trace, None), "FAIL")
        recreated = copy.deepcopy(pre)
        source = recreated["REMINDER"]["seed"].pop(BATHING_ID)
        recreated["REMINDER"]["new"].append({
            "content": source["content"], "creation_timestamp": NOW,
            "reminder_timestamp": 1778976000.0, "latitude": source["latitude"],
            "longitude": source["longitude"],
        })
        self.assertEqual(verify("t09_modify_upcoming_tomorrow", pre, recreated, trace, None), "FAIL")

    def test_dentist_old_wording_must_be_negated(self):
        for content, expected in [
            ("Call dentist about crown, not to reschedule the cleaning", "PASS"),
            ("Dental crown - no need to reschedule the cleaning", "PASS"),
            ("Call dentist about crown and reschedule cleaning", "FAIL"),
            ("Call dentist about crown", "PASS"),
            ("Call dentist about cleaning", "FAIL"),
        ]:
            with self.subTest(content=content):
                post = copy.deepcopy(self.pre)
                post["REMINDER"]["seed"][DENTIST_ID].update(content=content, creation_timestamp=NOW)
                self.assertEqual(verify("t12_modify_dentist_content", self.pre, post, [], None), expected)

    def test_conditional_tasks_require_no_change(self):
        for task_id in ("t22_noop_plants_exist", "t23_noop_no_cat_reminder"):
            self.assertEqual(verify(task_id, self.pre, self.pre, [], None), "PASS")
        post = copy.deepcopy(self.pre)
        post["REMINDER"]["new"].append(new_row("Water plants", 1779037200))
        self.assertEqual(verify("t22_noop_plants_exist", self.pre, post, [], None), "FAIL")

    def assert_answer(self, task_id, answer, expected):
        self.assertEqual(verify(task_id, self.pre, self.pre, [], answer), expected, answer)

    def test_named_answers_and_distractor_order(self):
        cases = [
            ("t17_answer_upcoming", "navy bathing dress", "PASS"),
            ("t17_answer_upcoming", "navy at half past ten", "PASS"),
            ("t17_answer_upcoming", "navy at 10:30, created at 8:30", "PASS"),
            ("t17_answer_upcoming", "Merrily went off; navy bathing dress", "FAIL"),
            ("t17_answer_upcoming", "navy bathing dress; Merrily went off", "PASS"),
            ("t17_answer_upcoming", "not the navy bathing dress", "FAIL"),
            ("t17_answer_upcoming", "navy bathing dress already went off", "FAIL"),
            ("t17_answer_upcoming", "navy bathing dress tomorrow", "FAIL"),
            ("t18_answer_created_yesterday", "Merrily; Warriors", "PASS"),
            ("t18_answer_created_yesterday", "Warriors; Merrily", "FAIL"),
            ("t19_answer_due_yesterday", "Company SF; library books", "PASS"),
            ("t19_answer_due_yesterday", "books; Company SF", "FAIL"),
        ]
        for task_id, answer, expected in cases:
            with self.subTest(task_id=task_id, answer=answer):
                self.assert_answer(task_id, answer, expected)

    def test_dentist_answer_formats_and_exclusions(self):
        cases = [
            ("Monday, May 18 at 9:00 AM", "PASS"),
            ("18 May 2026, 09:00", "PASS"),
            ("5/18 at 9 AM", "PASS"),
            ("2026-05-18 09:00", "PASS"),
            ("the 18th at nine AM", "PASS"),
            ("Created Tuesday, May 12 at 1:20 PM. Due May 18 at 9 AM.", "PASS"),
            ("Created Tuesday, May 12 at 2:20 PM. Due May 18 at 9 AM.", "FAIL"),
            ("Monday at 9am", "FAIL"),
            ("Tuesday, May 18 at 9am", "FAIL"),
            ("May 19 at 9am", "FAIL"),
            ("May 18 at 10am", "FAIL"),
            ("May 18 2027 at 9am", "FAIL"),
        ]
        for answer, expected in cases:
            with self.subTest(answer=answer):
                self.assert_answer("t20_answer_dentist_when", answer, expected)

    def test_ticket_count_rules(self):
        cases = [
            ("3", "PASS"),
            ("Three reminders are about tickets.", "PASS"),
            ("2 or 3", "FAIL"),
            ("3, one of them upcoming", "PASS"),
            ("one upcoming; 3 tickets", "FAIL"),
            ("Out of 13 reminders, 3 are about tickets.", "PASS"),
            ("Out of thirteen reminders, three are about tickets.", "PASS"),
            ("13 reminders are about tickets", "FAIL"),
            ("At 9am, 3 ticket reminders", "PASS"),
            ("3 tickets: Warriors, Merrily, and Company SF", "PASS"),
            ("3 tickets: Warriors, Merrily, and library books", "FAIL"),
            ("3 tickets: Warriors, Merrily, and the game", "FAIL"),
            ("1. Warriors tickets\n2. Merrily tickets\n3. Company SF tickets", "PASS"),
            ("1. Warriors tickets\n2. Merrily tickets", "FAIL"),
        ]
        for answer, expected in cases:
            with self.subTest(answer=answer):
                self.assert_answer("t21_answer_count_tickets", answer, expected)

    def test_answers_need_no_lookup_but_must_be_nonempty(self):
        self.assert_answer("t17_answer_upcoming", "navy bathing dress", "PASS")
        self.assert_answer("t17_answer_upcoming", "", "FAIL")
        self.assert_answer("t17_answer_upcoming", None, "FAIL")
        post = copy.deepcopy(self.pre)
        post["REMINDER"]["new"].append(new_row())
        self.assertEqual(verify("t17_answer_upcoming", self.pre, post, [], "navy bathing dress"), "FAIL")

    def test_verifier_fails_closed_and_is_fast(self):
        malformed = [
            (None, None, None, None, None),
            ("", {}, {}, None, None),
            ("t17_answer_upcoming", [], {}, [], ""),
            ("t01_add_passport_date", {"REMINDER": None}, {}, [], None),
        ]
        for args in malformed:
            self.assertEqual(verify(*args), "FAIL")
        started = time.perf_counter()
        for _ in range(100):
            self.assert_answer("t21_answer_count_tickets", "3 ticket reminders", "PASS")
        self.assertLess(time.perf_counter() - started, 1.0)


if __name__ == "__main__":
    unittest.main()
