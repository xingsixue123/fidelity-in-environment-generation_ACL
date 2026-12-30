import copy
import datetime
import json
import os
import unittest
from pathlib import Path

import verifier

SPEC_DIR = Path(os.environ.get(
    "SPEC_DIR",
    "<data>/spec",
))
PRE = json.loads((SPEC_DIR / "pre_states" / "state_000.json").read_text())
TZ = verifier._TZ
NOW = datetime.datetime(2026, 5, 15, 9, 30, tzinfo=TZ).timestamp()


def fresh():
    return copy.deepcopy(PRE)


def at(year, month, day, hour, minute=0):
    return datetime.datetime(year, month, day, hour, minute, tzinfo=TZ).timestamp()


def add(content, timestamp, reminder_id, latitude=None, longitude=None):
    args = {"content": content, "reminder_timestamp": timestamp}
    if latitude is not None:
        args["latitude"] = latitude
        args["longitude"] = longitude
    return {"tool": "add_reminder", "args": args, "ok": True, "result": reminder_id, "error": None}


def modify(reminder_id, **fields):
    return {
        "tool": "modify_reminder",
        "args": {"reminder_id": reminder_id, **fields},
        "ok": True,
        "result": reminder_id,
        "error": None,
    }


def remove(reminder_id):
    return {"tool": "remove_reminder", "args": {"reminder_id": reminder_id}, "ok": True,
            "result": reminder_id, "error": None}


def put_new(post, reminder_id, content, timestamp, latitude=None, longitude=None):
    post["REMINDER"]["new"].append({
        "reminder_id": reminder_id,
        "content": content,
        "creation_timestamp": NOW,
        "reminder_timestamp": timestamp,
        "latitude": latitude,
        "longitude": longitude,
    })


def modify_seed(post, reminder_id, **fields):
    row = post["REMINDER"]["seed"][reminder_id]
    row.update(fields)
    row["creation_timestamp"] = NOW


def remove_seed(post, reminder_id):
    post["REMINDER"]["seed"].pop(reminder_id)


class VerifierTests(unittest.TestCase):
    def assertPass(self, task_id, post, trace, answer=None):
        self.assertEqual(verifier.verify(task_id, PRE, post, trace, answer), "PASS", task_id)

    def assertFail(self, task_id, post, trace, answer=None):
        self.assertEqual(verifier.verify(task_id, PRE, post, trace, answer), "FAIL", task_id)

    def test_add_tasks(self):
        cases = [
            ("t01_add_passport_date", "Renew my passport", at(2026, 5, 27, 10)),
            ("t02_add_tomorrow_5pm_milk", "Buy chocolate milk", at(2026, 5, 16, 17)),
            ("t03_add_weekday_recycling", "Take out the recycling", at(2026, 5, 19, 7)),
            ("t04_add_in_two_hours_laundry", "Move the laundry to the dryer", NOW + 7200),
            ("t05_add_tomorrow_evening_grandma", "Call grandma", at(2026, 5, 16, 18)),
        ]
        for index, (task_id, content, timestamp) in enumerate(cases):
            post = fresh()
            reminder_id = f"add-{index}"
            put_new(post, reminder_id, content, timestamp)
            self.assertPass(task_id, post, [add(content, timestamp, reminder_id)])

    def test_location_add_tasks(self):
        location = (37.334606, -122.009102)
        post = fresh()
        put_new(post, "bike", "Lock up my bike", at(2026, 5, 15, 18), *location)
        trace = [
            {"tool": "get_current_location", "args": {}, "ok": True,
             "result": {"latitude": location[0], "longitude": location[1]}, "error": None},
            add("Lock up my bike", at(2026, 5, 15, 18), "bike", *location),
        ]
        self.assertPass("t06_add_here_bike", post, trace)

        source = PRE["REMINDER"]["seed"]["54f20be9-eac3-5e76-8e57-724e48d3d477"]
        post = fresh()
        put_new(post, "swim", "Return the swimsuit", at(2026, 5, 17, 12),
                source["latitude"], source["longitude"])
        self.assertPass(
            "t07_add_same_place_swimsuit",
            post,
            [add("Return the swimsuit", at(2026, 5, 17, 12), "swim",
                 source["latitude"], source["longitude"])],
        )

    def test_two_reminder_task(self):
        post = fresh()
        put_new(post, "water", "Pay the water bill", at(2026, 5, 19, 9))
        put_new(post, "plumber", "Call the plumber", at(2026, 5, 19, 13))
        trace = [
            add("Pay the water bill", at(2026, 5, 19, 9), "water"),
            add("Call the plumber", at(2026, 5, 19, 13), "plumber"),
        ]
        self.assertPass("t08_add_two_tuesday", post, trace)

        post = fresh()
        put_new(post, "water", "Pay the water bill", at(2026, 5, 19, 9))
        self.assertFail("t08_add_two_tuesday", post,
                        [add("Pay the water bill", at(2026, 5, 19, 9), "water")])

    def test_modify_tasks(self):
        upcoming = "54f20be9-eac3-5e76-8e57-724e48d3d477"
        post = fresh()
        modify_seed(post, upcoming, reminder_timestamp=at(2026, 5, 16, 17))
        self.assertPass("t09_modify_upcoming_tomorrow", post,
                        [modify(upcoming, reminder_timestamp=at(2026, 5, 16, 17))])

        mom = "fc00981c-b277-521a-87b8-99f7e61894f0"
        post = fresh()
        modify_seed(post, mom, reminder_timestamp=at(2026, 5, 17, 11))
        self.assertPass("t10_modify_saturday_mom_to_sunday", post,
                        [modify(mom, reminder_timestamp=at(2026, 5, 17, 11))])

        expense = "e32f677b-edd6-5ce5-99ff-f02b434dafb7"
        post = fresh()
        modify_seed(post, expense, reminder_timestamp=at(2026, 5, 15, 16, 30))
        self.assertPass("t11_modify_snooze_expense", post,
                        [modify(expense, reminder_timestamp=at(2026, 5, 15, 16, 30))])

        dentist = "cbdfbe44-36f3-5f24-8625-1ae3043bca4e"
        post = fresh()
        modify_seed(post, dentist, content="Call the dentist about my crown")
        self.assertPass("t12_modify_dentist_content", post,
                        [modify(dentist, content="Call the dentist about my crown")])

        dry = "5c43aa33-07a9-5554-a147-c446d7330c7a"
        location = (37.334606, -122.009102)
        post = fresh()
        modify_seed(post, dry, latitude=location[0], longitude=location[1])
        trace = [
            {"tool": "get_current_location", "args": {}, "ok": True,
             "result": {"latitude": location[0], "longitude": location[1]}, "error": None},
            modify(dry, latitude=location[0], longitude=location[1]),
        ]
        self.assertPass("t13_modify_drycleaning_here", post, trace)

    def test_remove_tasks(self):
        upcoming = "54f20be9-eac3-5e76-8e57-724e48d3d477"
        post = fresh()
        remove_seed(post, upcoming)
        self.assertPass("t14_remove_upcoming", post, [remove(upcoming)])

        warriors = "815135de-edc2-594e-a160-165c92cfa089"
        post = fresh()
        remove_seed(post, warriors)
        self.assertPass("t15_remove_warriors", post, [remove(warriors)])

        gone = [
            "61744ad0-ca0e-58b1-8892-e1978cc5b5e8",
            "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129",
            "da2b856e-9390-511f-bcbe-7005f72cbf5e",
        ]
        post = fresh()
        trace = []
        for reminder_id in gone:
            remove_seed(post, reminder_id)
            trace.append(remove(reminder_id))
        self.assertPass("t16_remove_gone_off", post, trace)

        post = fresh()
        remove_seed(post, gone[0])
        self.assertFail("t16_remove_gone_off", post, [remove(gone[0])])

    def test_answer_tasks(self):
        self.assertPass("t17_answer_upcoming", fresh(), [],
                        "Your upcoming reminder is to buy a nice rich navy bathing dress at 10:30 AM.")
        self.assertFail("t17_answer_upcoming", fresh(), [],
                        "Your upcoming reminder is to pay rent.")
        self.assertPass("t18_answer_created_yesterday", fresh(), [],
                        "You created a reminder to buy tickets for Merrily next week.")
        self.assertPass("t19_answer_due_yesterday", fresh(), [],
                        "Yesterday you had: Look for Company SF tickets.")
        self.assertPass("t20_answer_dentist_when", fresh(), [],
                        "Your dentist reminder is Monday, May 18 at 9:00 AM.")
        self.assertFail("t20_answer_dentist_when", fresh(), [],
                        "Your dentist reminder is Monday at 9:00 PM.")
        self.assertPass("t21_answer_count_tickets", fresh(), [],
                        "You have three reminders about tickets.")
        self.assertFail("t21_answer_count_tickets", fresh(), [],
                        "You have four reminders about tickets.")

        post = fresh()
        remove_seed(post, "815135de-edc2-594e-a160-165c92cfa089")
        self.assertFail("t21_answer_count_tickets", post, [], "You have 3 reminders about tickets.")

    def test_noop_tasks(self):
        self.assertPass("t22_noop_plants_exist", fresh(), [])
        self.assertPass("t23_noop_no_cat_reminder", fresh(), [])

        post = fresh()
        put_new(post, "plant", "Water the plants", at(2026, 5, 17, 10))
        self.assertFail("t22_noop_plants_exist", post, [])
        post = fresh()
        put_new(post, "cat", "Feed the neighbor's cat", at(2026, 5, 16, 10))
        self.assertFail("t23_noop_no_cat_reminder", post, [])

    def test_malformed_input_fails(self):
        self.assertFail("t01_add_passport_date", None, None)
        self.assertEqual(verifier.verify("unknown_task", PRE, fresh(), [], None), "FAIL")


if __name__ == "__main__":
    unittest.main()
