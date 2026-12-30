import copy
import importlib.util
import json
import unittest
from pathlib import Path


SPEC = Path("<data>/spec")
PRE = json.loads((SPEC / "pre_states/state_000.json").read_text())
CURRENT = 1778862538.0


def load_verifier():
    path = Path(__file__).with_name("verifier.py")
    spec = importlib.util.spec_from_file_location("verifier_under_test", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


VERIFIER = load_verifier()


def call(tool, args, ok=True, result=None, error=None):
    return {"tool": tool, "args": args, "ok": ok, "result": result, "error": error}


def add(content, timestamp, latitude=None, longitude=None, reminder_id="new"):
    args = {"content": content, "reminder_timestamp": timestamp}
    if latitude is not None:
        args["latitude"] = latitude
    if longitude is not None:
        args["longitude"] = longitude
    row = {
        "reminder_id": reminder_id,
        "content": content,
        "creation_timestamp": CURRENT,
        "reminder_timestamp": timestamp,
        "latitude": latitude,
        "longitude": longitude,
    }
    post = copy.deepcopy(PRE)
    post["REMINDER"]["seed"][reminder_id] = row
    trace = [call("get_current_timestamp", {}, result=CURRENT), call("add_reminder", args, result=reminder_id)]
    return post, trace


def modify(reminder_id, **changes):
    post = copy.deepcopy(PRE)
    post["REMINDER"]["seed"][reminder_id].update(changes)
    args = {"reminder_id": reminder_id, **changes}
    trace = [
        call("get_current_timestamp", {}, result=CURRENT),
        call("search_reminder", {"content": "reminder"}, result=[]),
        call("modify_reminder", args, result=reminder_id),
    ]
    return post, trace


def remove(reminder_id):
    post = copy.deepcopy(PRE)
    del post["REMINDER"]["seed"][reminder_id]
    args = {"reminder_id": reminder_id}
    trace = [call("get_current_timestamp", {}, result=CURRENT), call("search_reminder", {}, result=[]), call("remove_reminder", args, result=reminder_id)]
    return post, trace


def no_change_trace():
    return [
        call("get_current_timestamp", {}, result=CURRENT),
        call("search_reminder", {}, result=[]),
    ]


class VerifierTests(unittest.TestCase):
    def assert_pass(self, task_id, post, trace, answer=None):
        self.assertEqual(VERIFIER.verify(task_id, PRE, post, trace, answer), "PASS")

    def assert_fail(self, task_id, post=None, trace=None, answer=None):
        post = PRE if post is None else post
        trace = [] if trace is None else trace
        self.assertEqual(VERIFIER.verify(task_id, PRE, post, trace, answer), "FAIL")

    def test_add_tasks(self):
        for task_id, post, trace in [
            ("t01_add_passport_date", *add("Renew my passport", 1779901200.0)),
            ("t02_add_tomorrow_5pm_milk", *add("Buy chocolate milk", 1778976000.0)),
            ("t03_add_weekday_recycling", *add("Take out the recycling", 1779199200.0)),
            ("t04_add_in_two_hours_laundry", *add("Move the laundry to the dryer", CURRENT + 7200)),
            ("t05_add_tomorrow_evening_grandma", *add("Call grandma", 1778979600.0)),
            (
                "t06_add_here_bike",
                *add("Lock up my bike", 1778893200.0, 37.334606, -122.009102),
            ),
            (
                "t07_add_same_place_swimsuit",
                *add("Return the swimsuit", 1779044400.0, 37.3237926356735, -122.03961770355414),
            ),
        ]:
            if task_id == "t06_add_here_bike":
                trace.insert(1, call("get_current_location", {}, result={"latitude": 37.334606, "longitude": -122.009102}))
            if task_id == "t07_add_same_place_swimsuit":
                trace.insert(0, call("search_reminder", {"content": "bathing dress"}, result=[]))
            self.assert_pass(task_id, post, trace)

    def test_add_two_tasks(self):
        post, trace = add("Pay the water bill", 1779206400.0, reminder_id="water")
        second_post, second_trace = add("Call the plumber", 1779220800.0, reminder_id="plumber")
        post["REMINDER"]["seed"].update(second_post["REMINDER"]["seed"])
        trace.extend(second_trace)
        self.assert_pass("t08_add_two_tuesday", post, trace)

    def test_modify_tasks(self):
        self.assert_pass(
            "t09_modify_upcoming_tomorrow",
            *modify("da2b856e-9390-511f-bcbe-7005f72cbf5e", reminder_timestamp=1778976000.0),
        )
        self.assert_pass(
            "t10_modify_saturday_mom_to_sunday",
            *modify("256a48f9-9931-59df-a0a2-bed533645766", reminder_timestamp=1779645600.0),
        )
        self.assert_pass(
            "t11_modify_snooze_expense",
            *modify("e32f677b-edd6-5ce5-99ff-f02b434dafb7", reminder_timestamp=1778887800.0),
        )
        self.assert_pass(
            "t12_modify_dentist_content",
            *modify("cbdfbe44-36f3-5f24-8625-1ae3043bca4e", content="Call the dentist about my crown"),
        )
        post, trace = modify("5c43aa33-07a9-5554-a147-c446d7330c7a", latitude=37.334606, longitude=-122.009102)
        trace.insert(1, call("get_current_location", {}, result={"latitude": 37.334606, "longitude": -122.009102}))
        self.assert_pass("t13_modify_drycleaning_here", post, trace)

    def test_remove_tasks(self):
        self.assert_pass(
            "t14_remove_upcoming",
            *remove("da2b856e-9390-511f-bcbe-7005f72cbf5e"),
        )
        self.assert_pass(
            "t15_remove_warriors",
            *remove("815135de-edc2-594e-a160-165c92cfa089"),
        )
        post = copy.deepcopy(PRE)
        past_ids = [
            "61744ad0-ca0e-58b1-8892-e1978cc5b5e8",
            "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129",
        ]
        trace = [call("get_current_timestamp", {}, result=CURRENT), call("search_reminder", {}, result=[])]
        for reminder_id in past_ids:
            del post["REMINDER"]["seed"][reminder_id]
            trace.append(call("remove_reminder", {"reminder_id": reminder_id}, result=reminder_id))
        self.assert_pass("t16_remove_gone_off", post, trace)

    def test_answer_tasks(self):
        cases = [
            ("t17_answer_upcoming", "Your upcoming reminder is to buy tickets for Merrily next week."),
            ("t18_answer_created_yesterday", "You created the Merrily tickets reminder yesterday."),
            ("t19_answer_due_yesterday", "Your reminder yesterday was to look for Company SF tickets."),
            ("t20_answer_dentist_when", "Your dentist reminder is on May 18 at 9 AM."),
            ("t21_answer_count_tickets", "You have 3 reminders about tickets."),
        ]
        for task_id, answer in cases:
            self.assert_pass(task_id, PRE, no_change_trace(), answer)

    def test_noop_tasks(self):
        self.assert_pass("t22_noop_plants_exist", PRE, no_change_trace(), "The Sunday plants reminder already exists.")
        self.assert_pass("t23_noop_no_cat_reminder", PRE, [call("search_reminder", {"content": "cat"}, result=[])], "There is no cat reminder.")

    def test_rejects_unintended_side_effect(self):
        post, trace = add("Renew my passport", 1779901200.0)
        del post["REMINDER"]["seed"]["da2b856e-9390-511f-bcbe-7005f72cbf5e"]
        trace.append(call("remove_reminder", {"reminder_id": "da2b856e-9390-511f-bcbe-7005f72cbf5e"}, result="da2b856e-9390-511f-bcbe-7005f72cbf5e"))
        self.assert_fail("t01_add_passport_date", post, trace)

    def test_rejects_malformed_and_unknown_tasks(self):
        self.assert_fail("not_a_task")
        self.assert_fail("t21_answer_count_tickets", answer="3")
        self.assert_fail("t17_answer_upcoming", answer="Your upcoming reminder is the Warriors game")
        with self.assertRaises(Exception):
            VERIFIER._verify("t01_add_passport_date", PRE, PRE, [{"tool": "get_current_timestamp"}], "Done")


if __name__ == "__main__":
    unittest.main()
