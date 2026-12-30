import copy
import importlib.util
import json
import unittest
from pathlib import Path

import verifier


SPEC_DIR = Path(__file__).resolve().parents[4] / "spec"


def _load_state():
    with (SPEC_DIR / "pre_states" / "state_000.json").open() as state_file:
        return json.load(state_file)


class VerifierTests(unittest.TestCase):
    def setUp(self):
        self.pre = _load_state()
        self.current = verifier._current_timestamp([], self.pre)
        self.location = (self.pre["SETTING"][0]["latitude"], self.pre["SETTING"][0]["longitude"])
        self.records = verifier._reminder_records(self.pre)
        self.trace = [
            {"tool": "get_current_timestamp", "args": {}, "ok": True, "result": self.current, "error": None},
            {"tool": "get_current_location", "args": {}, "ok": True, "result":
             {"latitude": self.location[0], "longitude": self.location[1]}, "error": None},
        ]

    def post_with_add(self, content, timestamp, latitude=None, longitude=None):
        post = copy.deepcopy(self.pre)
        post["REMINDER"]["seed"]["new-reminder"] = {
            "content": content,
            "creation_timestamp": self.current,
            "reminder_timestamp": timestamp,
            "latitude": latitude,
            "longitude": longitude,
        }
        return post

    def post_with_removal(self, reminder_id):
        post = copy.deepcopy(self.pre)
        del post["REMINDER"]["seed"][reminder_id]
        return post

    def post_with_modification(self, reminder_id, **changes):
        post = copy.deepcopy(self.pre)
        post["REMINDER"]["seed"][reminder_id].update(changes)
        return post

    def test_add_episodes(self):
        tomorrow = verifier._local_date(self.current) + __import__("datetime").timedelta(days=1)
        reference = next(record for record in self.pre["REMINDER"]["seed"].values() if "bathing" in record["content"])
        cases = {
            "t01_add_passport_date": self.post_with_add("Renew passport", verifier._date_at_time(self.current, 5, 27, 10)),
            "t02_add_tomorrow_5pm_milk": self.post_with_add("Buy chocolate milk", verifier._local_timestamp(tomorrow.year, tomorrow.month, tomorrow.day, 17)),
            "t03_add_weekday_recycling": self.post_with_add("Take out the recycling", verifier._next_weekday_timestamp(self.current, 1, 7)),
            "t04_add_in_two_hours_laundry": self.post_with_add("Move laundry to dryer", self.current + 7200.0),
            "t05_add_tomorrow_evening_grandma": self.post_with_add("Call grandma", verifier._local_timestamp(tomorrow.year, tomorrow.month, tomorrow.day, 18)),
            "t06_add_here_bike": self.post_with_add("Lock up bike", verifier._next_weekday_timestamp(self.current, 5, 18), *self.location),
            "t07_add_same_place_swimsuit": self.post_with_add("Return swimsuit", verifier._next_weekday_timestamp(self.current, 6, 12), reference["latitude"], reference["longitude"]),
        }
        for task_id, post in cases.items():
            with self.subTest(task_id=task_id):
                self.assertEqual(verifier.verify(task_id, self.pre, post, self.trace, ""), "PASS")

    def test_two_add_episode(self):
        water = verifier._next_weekday_timestamp(self.current, 1, 9)
        plumber = verifier._next_weekday_timestamp(self.current, 1, 13)
        post = copy.deepcopy(self.pre)
        post["REMINDER"]["seed"]["new-water"] = {"content": "Pay the water bill", "creation_timestamp": self.current, "reminder_timestamp": water, "latitude": None, "longitude": None}
        post["REMINDER"]["seed"]["new-plumber"] = {"content": "Call the plumber", "creation_timestamp": self.current, "reminder_timestamp": plumber, "latitude": None, "longitude": None}
        self.assertEqual(verifier.verify("t08_add_two_tuesday", self.pre, post, self.trace, ""), "PASS")

    def test_modification_episodes(self):
        upcoming = verifier._upcoming_id(self.records, self.current)
        saturday_mom = min((reminder_id for reminder_id, record in self.records.items()
                            if verifier._content_is(record, ["call", "mom"])
                            and verifier._local_date(record["reminder_timestamp"]).weekday() == 5),
                           key=lambda reminder_id: self.records[reminder_id]["reminder_timestamp"])
        tomorrow = verifier._local_date(self.current) + __import__("datetime").timedelta(days=1)
        cases = {
            "t09_modify_upcoming_tomorrow": self.post_with_modification(upcoming, reminder_timestamp=verifier._local_timestamp(tomorrow.year, tomorrow.month, tomorrow.day, 17), creation_timestamp=self.current),
            "t10_modify_saturday_mom_to_sunday": self.post_with_modification(saturday_mom, reminder_timestamp=verifier._local_timestamp(2026, 5, 17, 11), creation_timestamp=self.current),
            "t11_modify_snooze_expense": self.post_with_modification("e32f677b-edd6-5ce5-99ff-f02b434dafb7", reminder_timestamp=self.records["e32f677b-edd6-5ce5-99ff-f02b434dafb7"]["reminder_timestamp"] + 1800.0, creation_timestamp=self.current),
            "t12_modify_dentist_content": self.post_with_modification("cbdfbe44-36f3-5f24-8625-1ae3043bca4e", content="Call the dentist about my crown", creation_timestamp=self.current),
            "t13_modify_drycleaning_here": self.post_with_modification("5c43aa33-07a9-5554-a147-c446d7330c7a", latitude=self.location[0], longitude=self.location[1], creation_timestamp=self.current),
        }
        for task_id, post in cases.items():
            with self.subTest(task_id=task_id):
                self.assertEqual(verifier.verify(task_id, self.pre, post, self.trace, ""), "PASS")

    def test_removal_episodes(self):
        upcoming = verifier._upcoming_id(self.records, self.current)
        past = verifier._past_ids(self.records, self.current)
        self.assertEqual(verifier.verify("t14_remove_upcoming", self.pre, self.post_with_removal(upcoming), self.trace, ""), "PASS")
        self.assertEqual(verifier.verify("t15_remove_warriors", self.pre, self.post_with_removal("815135de-edc2-594e-a160-165c92cfa089"), self.trace, ""), "PASS")
        post = copy.deepcopy(self.pre)
        for reminder_id in past:
            del post["REMINDER"]["seed"][reminder_id]
        self.assertEqual(verifier.verify("t16_remove_gone_off", self.pre, post, self.trace, ""), "PASS")

    def test_answer_episodes(self):
        cases = {
            "t17_answer_upcoming": "Buy tickets for Merrily next week.",
            "t18_answer_created_yesterday": "You created Look for Company SF tickets and Buy tickets for Merrily next week.",
            "t19_answer_due_yesterday": "Look for Company SF tickets.",
            "t20_answer_dentist_when": "The dentist reminder is May 18 at 9 AM.",
            "t21_answer_count_tickets": "3",
            "t22_noop_plants_exist": "You already have Water the plants.",
            "t23_noop_no_cat_reminder": "There is no cat reminder.",
        }
        for task_id, answer in cases.items():
            with self.subTest(task_id=task_id):
                self.assertEqual(verifier.verify(task_id, self.pre, self.pre, self.trace, answer), "PASS")

    def test_rejects_unchanged_action_and_extra_change(self):
        self.assertEqual(verifier.verify("t15_remove_warriors", self.pre, self.pre, self.trace, ""), "FAIL")
        post = self.post_with_removal("815135de-edc2-594e-a160-165c92cfa089")
        post["CONTACT"][0]["name"] = "Changed name"
        self.assertEqual(verifier.verify("t15_remove_warriors", self.pre, post, self.trace, ""), "FAIL")

    def test_never_raises_on_malformed_input(self):
        self.assertEqual(verifier.verify("t17_answer_upcoming", None, None, None, None), "FAIL")


if __name__ == "__main__":
    unittest.main()
