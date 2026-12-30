import copy
import json
import unittest
from pathlib import Path

from verifier import verify


SPEC = Path("<data>/spec")
PRE = json.loads((SPEC / "pre_states/state_000.json").read_text())
NOW = 1778862600.0
UPCOMING = "54f20be9-eac3-5e76-8e57-724e48d3d477"


def state():
    return copy.deepcopy(PRE)


def added(content, timestamp, latitude=None, longitude=None):
    post = state()
    post["REMINDER"]["new"].append(
        {
            "content": content,
            "creation_timestamp": NOW,
            "reminder_timestamp": timestamp,
            "latitude": latitude,
            "longitude": longitude,
        }
    )
    return post


def modified(reminder_id, content=None, timestamp=None, latitude=None, longitude=None):
    post = state()
    row = post["REMINDER"]["seed"][reminder_id]
    if content is not None:
        row["content"] = content
    if timestamp is not None:
        row["reminder_timestamp"] = timestamp
    if latitude is not None:
        row["latitude"] = latitude
    if longitude is not None:
        row["longitude"] = longitude
    row["creation_timestamp"] = NOW
    return post


def removed(reminder_id):
    post = state()
    del post["REMINDER"]["seed"][reminder_id]
    return post


class VerifierTests(unittest.TestCase):
    def test_add_tasks_pass(self):
        cases = [
            ("t01_add_passport_date", added("Renew passport", 1779901200.0)),
            ("t02_add_tomorrow_5pm_milk", added("Buy chocolate milk", 1778976000.0)),
            ("t03_add_weekday_recycling", added("Take out recycling", 1779199200.0)),
            ("t04_add_in_two_hours_laundry", added("Move laundry to dryer", 1778876400.0)),
            ("t05_add_tomorrow_evening_grandma", added("Call grandma", 1778983200.0)),
            ("t06_add_here_bike", added("Lock bike", 1778893200.0, 37.334606, -122.009102)),
            ("t07_add_same_place_swimsuit", added("Return swimsuit", 1779044400.0, 37.3238, -122.0396)),
            ("t08_add_two_tuesday", None),
        ]
        for task_id, post in cases[:-1]:
            self.assertEqual(verify(task_id, PRE, post, [], None), "PASS")
        post = added("Pay water bill", 1779206400.0)
        post["REMINDER"]["new"].append(
            {
                "content": "Call plumber",
                "creation_timestamp": NOW,
                "reminder_timestamp": 1779220800.0,
                "latitude": None,
                "longitude": None,
            }
        )
        self.assertEqual(verify("t08_add_two_tuesday", PRE, post, [], None), "PASS")

    def test_negative_adds_fail(self):
        self.assertEqual(
            verify("t01_add_passport_date", PRE, added("Renew car registration", 1779901200.0), [], None),
            "FAIL",
        )
        self.assertEqual(
            verify("t05_add_tomorrow_evening_grandma", PRE, added("Do not call grandma", 1778983200.0), [], None),
            "FAIL",
        )
        self.assertEqual(
            verify("t06_add_here_bike", PRE, added("Lock bike", 1778893200.0, None, None), [], None),
            "FAIL",
        )
        post = added("Pay water bill", 1779206400.0)
        post["REMINDER"]["new"].append(
            {
                "content": "Pay water bill",
                "creation_timestamp": NOW,
                "reminder_timestamp": 1779206400.0,
                "latitude": None,
                "longitude": None,
            }
        )
        self.assertEqual(verify("t08_add_two_tuesday", PRE, post, [], None), "FAIL")

    def test_modifications_and_removals_pass(self):
        self.assertEqual(
            verify("t09_modify_upcoming_tomorrow", PRE, modified(UPCOMING, timestamp=1778976000.0), [], None),
            "PASS",
        )
        self.assertEqual(
            verify("t10_modify_saturday_mom_to_sunday", PRE, modified("fc00981c-b277-521a-87b8-99f7e61894f0", timestamp=1779040800.0), [], None),
            "PASS",
        )
        self.assertEqual(
            verify("t11_modify_snooze_expense", PRE, modified("e32f677b-edd6-5ce5-99ff-f02b434dafb7", timestamp=1778887800.0), [], None),
            "PASS",
        )
        self.assertEqual(
            verify("t12_modify_dentist_content", PRE, modified("cbdfbe44-36f3-5f24-8625-1ae3043bca4e", "Call the dentist about my crown, not to reschedule the cleaning"), [], None),
            "PASS",
        )
        self.assertEqual(
            verify("t13_modify_drycleaning_here", PRE, modified("5c43aa33-07a9-5554-a147-c446d7330c7a", latitude=37.334606, longitude=-122.009102), [], None),
            "PASS",
        )
        self.assertEqual(verify("t14_remove_upcoming", PRE, removed(UPCOMING), [], None), "PASS")
        self.assertEqual(verify("t15_remove_warriors", PRE, removed("815135de-edc2-594e-a160-165c92cfa089"), [], None), "PASS")
        gone_off = removed("61744ad0-ca0e-58b1-8892-e1978cc5b5e8")
        gone_off = removed("8f5b6fc6-1c25-5467-91ba-d4d1e17c7129") if False else gone_off
        del gone_off["REMINDER"]["seed"]["8f5b6fc6-1c25-5467-91ba-d4d1e17c7129"]
        del gone_off["REMINDER"]["seed"]["da2b856e-9390-511f-bcbe-7005f72cbf5e"]
        self.assertEqual(verify("t16_remove_gone_off", PRE, gone_off, [], None), "PASS")

    def test_qa_answers(self):
        cases = [
            ("t17_answer_upcoming", "Your upcoming reminder is the navy bathing dress."),
            ("t18_answer_created_yesterday", "You created the Merrily reminder yesterday."),
            ("t19_answer_due_yesterday", "Yesterday, the Company SF tickets reminder was due."),
            ("t20_answer_dentist_when", "It is Monday, May 18 at 9 AM."),
            ("t21_answer_count_tickets", "There are 3 ticket reminders."),
        ]
        for task_id, answer in cases:
            self.assertEqual(verify(task_id, PRE, state(), [], answer), "PASS")
        self.assertEqual(verify("t20_answer_dentist_when", PRE, state(), [], "It is Monday, May 18 at 9 PM."), "FAIL")
        self.assertEqual(verify("t21_answer_count_tickets", PRE, state(), [], "There are 2 or 3 ticket reminders."), "FAIL")
        self.assertEqual(verify("t17_answer_upcoming", PRE, state(), [], "Merrily already went off; your upcoming one is the navy bathing dress."), "FAIL")

    def test_no_change_and_tampering(self):
        self.assertEqual(verify("t22_noop_plants_exist", PRE, state(), [], None), "PASS")
        self.assertEqual(verify("t23_noop_no_cat_reminder", PRE, state(), [], None), "PASS")
        post = state()
        post["SETTING"][0]["wifi"] = False
        self.assertEqual(verify("t22_noop_plants_exist", PRE, post, [], None), "FAIL")
        post = state()
        post["extra"] = {}
        self.assertEqual(verify("t23_noop_no_cat_reminder", PRE, post, [], None), "FAIL")


if __name__ == "__main__":
    unittest.main()
