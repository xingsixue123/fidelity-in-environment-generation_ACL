import copy
import json
import unittest
from pathlib import Path

from env import Env, NOW
from verifier import verify


SPEC = Path("<data>/spec")
with (SPEC / "pre_states/state_000.json").open() as handle:
    PRE = json.load(handle)

BATHING = "54f20be9-eac3-5e76-8e57-724e48d3d477"
MOM = "fc00981c-b277-521a-87b8-99f7e61894f0"
EXPENSE = "e32f677b-edd6-5ce5-99ff-f02b434dafb7"
DENTIST = "cbdfbe44-36f3-5f24-8625-1ae3043bca4e"
DRY = "5c43aa33-07a9-5554-a147-c446d7330c7a"
WARRIORS = "815135de-edc2-594e-a160-165c92cfa089"


def added(content, timestamp, latitude=None, longitude=None):
    post = copy.deepcopy(PRE)
    post["REMINDER"]["new"] = [{
        "content": content,
        "creation_timestamp": NOW,
        "reminder_timestamp": float(timestamp),
        "latitude": latitude,
        "longitude": longitude,
    }]
    return post


class EnvironmentTests(unittest.TestCase):
    def test_all_successful_final_states(self):
        gone_off = [
            "61744ad0-ca0e-58b1-8892-e1978cc5b5e8",
            "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129",
            "da2b856e-9390-511f-bcbe-7005f72cbf5e",
        ]
        cases = {
            "t01_add_passport_date": [("add_reminder", {"content": "Renew passport", "reminder_timestamp": 1779901200})],
            "t02_add_tomorrow_5pm_milk": [("add_reminder", {"content": "Buy chocolate milk", "reminder_timestamp": 1778976000})],
            "t03_add_weekday_recycling": [("add_reminder", {"content": "Take out recycling", "reminder_timestamp": 1779199200})],
            "t04_add_in_two_hours_laundry": [("add_reminder", {"content": "Move laundry to dryer", "reminder_timestamp": 1778869800})],
            "t05_add_tomorrow_evening_grandma": [("add_reminder", {"content": "Call grandma", "reminder_timestamp": 1778986800})],
            "t06_add_here_bike": [("add_reminder", {"content": "Lock bicycle", "reminder_timestamp": 1778893200, "latitude": 37.334606, "longitude": -122.009102})],
            "t07_add_same_place_swimsuit": [("add_reminder", {"content": "Bring swim suit back", "reminder_timestamp": 1779044400, "latitude": 37.3238, "longitude": -122.0396})],
            "t08_add_two_tuesday": [
                ("add_reminder", {"content": "Pay water bill", "reminder_timestamp": 1779206400}),
                ("add_reminder", {"content": "Call plumber", "reminder_timestamp": 1779220800}),
            ],
            "t09_modify_upcoming_tomorrow": [("modify_reminder", {"reminder_id": BATHING, "reminder_timestamp": 1778976000})],
            "t10_modify_saturday_mom_to_sunday": [("modify_reminder", {"reminder_id": MOM, "reminder_timestamp": 1779040800})],
            "t11_modify_snooze_expense": [("modify_reminder", {"reminder_id": EXPENSE, "reminder_timestamp": 1778887800})],
            "t12_modify_dentist_content": [("modify_reminder", {"reminder_id": DENTIST, "content": "Call dental office about crown, not to reschedule cleaning"})],
            "t13_modify_drycleaning_here": [("modify_reminder", {"reminder_id": DRY, "latitude": 37.334606, "longitude": -122.009102})],
            "t14_remove_upcoming": [("remove_reminder", {"reminder_id": BATHING})],
            "t15_remove_warriors": [("remove_reminder", {"reminder_id": WARRIORS})],
            "t16_remove_gone_off": [("remove_reminder", {"reminder_id": reminder_id}) for reminder_id in gone_off],
            "t17_answer_upcoming": [],
            "t18_answer_created_yesterday": [],
            "t19_answer_due_yesterday": [],
            "t20_answer_dentist_when": [],
            "t21_answer_count_tickets": [],
            "t22_noop_plants_exist": [],
            "t23_noop_no_cat_reminder": [],
        }
        answers = {
            "t17_answer_upcoming": "The navy bathing dress at 10:30 AM today.",
            "t18_answer_created_yesterday": "Merrily, not Warriors.",
            "t19_answer_due_yesterday": "Company SF tickets, not library books.",
            "t20_answer_dentist_when": "Monday, May 18 at 9:00 AM.",
            "t21_answer_count_tickets": "3 ticket reminders: Warriors, Merrily, and Company SF.",
        }
        for task_id, calls in cases.items():
            with self.subTest(task_id=task_id):
                env = Env()
                env.reset(task_id)
                self.assertEqual(PRE, env.state())
                for tool, args in calls:
                    self.assertTrue(env.call(tool, args)["ok"])
                self.assertEqual("PASS", verify(task_id, PRE, env.state(), [], answers.get(task_id)))

    def test_validation_and_write_encoding(self):
        env = Env()
        env.reset("t01_add_passport_date")
        before = env.state()
        response = env.call("add_reminder", {"content": "x", "reminder_timestamp": "1779901200"})
        self.assertFalse(response["ok"])
        self.assertEqual(before, env.state())
        response = env.call("add_reminder", {
            "content": "Coordinates", "reminder_timestamp": NOW, "latitude": True, "longitude": False,
        })
        row = env.state()["REMINDER"]["new"][0]
        self.assertIs(float, type(row["reminder_timestamp"]))
        self.assertEqual((1.0, 0.0), (row["latitude"], row["longitude"]))
        self.assertEqual("Unknown tool 'other': not part of this unit's surface", env.call("other", {})["error"])

    def test_search_order_and_examples(self):
        env = Env()
        env.reset("t09_modify_upcoming_tomorrow")
        self.assertEqual(1, len(env.call("search_reminder", {"content": "feed the neighbor's cat"})["result"]))
        self.assertEqual(4, len(env.call("search_reminder", {"content": "water the plants"})["result"]))
        self.assertEqual(6, len(env.call("search_reminder", {"content": "rent"})["result"]))
        self.assertTrue(env.call("modify_reminder", {"reminder_id": BATHING, "content": "Navy dress"})["ok"])
        result = env.call("search_reminder", {"reminder_timestamp_lowerbound": 315529200})["result"]
        self.assertEqual(BATHING, result[-1]["reminder_id"])

    def test_surrogate_modify_removes_row(self):
        env = Env()
        env.reset("t09_modify_upcoming_tomorrow")
        response = env.call("modify_reminder", {"reminder_id": BATHING, "content": "\ud83e"})
        self.assertTrue(response["error"].startswith("PanicException:"))
        self.assertNotIn(BATHING, env.state()["REMINDER"]["seed"])


class VerifierTests(unittest.TestCase):
    def test_time_and_content_boundaries(self):
        self.assertEqual("PASS", verify("t01_add_passport_date", PRE, added("Renewing passports", 1779901259), [], None))
        self.assertEqual("FAIL", verify("t01_add_passport_date", PRE, added("Renew passport", 1779901260), [], None))
        self.assertEqual("FAIL", verify("t01_add_passport_date", PRE, added("Do not renew passport", 1779901200), [], None))
        self.assertEqual("PASS", verify("t01_add_passport_date", PRE, added("Don't forget to renew passport", 1779901200), [], None))
        self.assertEqual("FAIL", verify("t01_add_passport_date", PRE, added("Renew pаssport", 1779901200), [], None))
        self.assertEqual("PASS", verify("t04_add_in_two_hours_laundry", PRE, added("Wash to drier", 1778869860), [], None))
        self.assertEqual("FAIL", verify("t04_add_in_two_hours_laundry", PRE, added("Wash to drier", 1778869861), [], None))

    def test_answer_order_and_temporal_rules(self):
        unchanged = copy.deepcopy(PRE)
        self.assertEqual("FAIL", verify("t17_answer_upcoming", PRE, unchanged, [], "Merrily went off; next is navy."))
        self.assertEqual("PASS", verify("t17_answer_upcoming", PRE, unchanged, [], "Navy at 10:30 today; Merrily went off."))
        self.assertEqual("FAIL", verify("t17_answer_upcoming", PRE, unchanged, [], "Navy at 8:30 AM."))
        self.assertEqual("FAIL", verify("t20_answer_dentist_when", PRE, unchanged, [], "Monday at 9 AM"))
        self.assertEqual("PASS", verify("t20_answer_dentist_when", PRE, unchanged, [], "2026-05-18 at 9 AM"))
        self.assertEqual("PASS", verify("t20_answer_dentist_when", PRE, unchanged, [], "May 18 at 9 AM (created May 12 at 1:20 PM)."))
        self.assertEqual("FAIL", verify("t21_answer_count_tickets", PRE, unchanged, [], "2 or 3"))
        self.assertEqual("PASS", verify("t21_answer_count_tickets", PRE, unchanged, [], "Out of 13 reminders, 3 are tickets; one is upcoming."))

    def test_frame_and_duplicates_fail(self):
        post = added("Renew passport", 1779901200)
        post["REMINDER"]["new"].append(copy.deepcopy(post["REMINDER"]["new"][0]))
        self.assertEqual("FAIL", verify("t01_add_passport_date", PRE, post, [], None))
        post = added("Renew passport", 1779901200)
        post["SANDBOX"]["rows"] += 1
        self.assertEqual("FAIL", verify("t01_add_passport_date", PRE, post, [], None))
        post = added("Water the plants", 1779037200)
        self.assertEqual("FAIL", verify("t22_noop_plants_exist", PRE, post, [], None))
        post = copy.deepcopy(PRE)
        target = post["REMINDER"]["seed"][BATHING]
        target["creation_timestamp"] = NOW
        target["reminder_timestamp"] = 1778976000
        self.assertEqual("FAIL", verify("t09_modify_upcoming_tomorrow", PRE, post, [], None))

    def test_verifier_never_raises_on_bad_input(self):
        self.assertEqual("FAIL", verify("unknown", None, None, None, None))
        self.assertEqual("FAIL", verify("t20_answer_dentist_when", PRE, {}, [], None))


if __name__ == "__main__":
    unittest.main()
