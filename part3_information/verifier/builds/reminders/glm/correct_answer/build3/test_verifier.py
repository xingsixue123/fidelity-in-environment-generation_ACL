import copy
import json
from pathlib import Path

from verifier import verify


SPEC = Path("<data>/spec")
PRE = json.loads((SPEC / "pre_states" / "state_000.json").read_text())


def episode():
    return copy.deepcopy(PRE), copy.deepcopy(PRE), [], None


def add(post, reminder_id, content, timestamp, latitude=None, longitude=None):
    post["REMINDER"]["new"].append(
        {
            "reminder_id": reminder_id,
            "content": content,
            "creation_timestamp": 1778862600.0,
            "reminder_timestamp": timestamp,
            "latitude": latitude,
            "longitude": longitude,
        }
    )


def modify(post, reminder_id, **changes):
    post["REMINDER"]["seed"][reminder_id].update(changes)


def remove(post, reminder_id):
    post["REMINDER"]["seed"].pop(reminder_id)


def test_correct_episodes():
    cases = {
        "t01_add_passport_date": lambda _, post: add(post, "a01", "Renew passport", 1779901200.0),
        "t02_add_tomorrow_5pm_milk": lambda _, post: add(post, "a02", "Buy chocolate milk", 1778976000.0),
        "t03_add_weekday_recycling": lambda _, post: add(post, "a03", "Take out the recycling", 1779199200.0),
        "t04_add_in_two_hours_laundry": lambda _, post: add(post, "a04", "Move the laundry to the dryer", 1778869800.0),
        "t05_add_tomorrow_evening_grandma": lambda _, post: add(post, "a05", "Call grandma", 1778979600.0),
        "t06_add_here_bike": lambda _, post: add(post, "a06", "Lock up my bike", 1778893200.0, 37.334606, -122.009102),
        "t07_add_same_place_swimsuit": lambda _, post: add(post, "a07", "Return the swimsuit", 1779044400.0, 37.3237926356735, -122.03961770355414),
        "t08_add_two_tuesday": lambda _, post: (
            add(post, "a08a", "Pay the water bill", 1779206400.0),
            add(post, "a08b", "Call the plumber", 1779220800.0),
        ),
        "t09_modify_upcoming_tomorrow": lambda _, post: modify(post, "54f20be9-eac3-5e76-8e57-724e48d3d477", reminder_timestamp=1778976000.0),
        "t10_modify_saturday_mom_to_sunday": lambda _, post: modify(post, "fc00981c-b277-521a-87b8-99f7e61894f0", reminder_timestamp=1779040800.0),
        "t11_modify_snooze_expense": lambda _, post: modify(post, "e32f677b-edd6-5ce5-99ff-f02b434dafb7", reminder_timestamp=1778887800.0),
        "t12_modify_dentist_content": lambda _, post: modify(post, "cbdfbe44-36f3-5f24-8625-1ae3043bca4e", content="Call the dentist about my crown"),
        "t13_modify_drycleaning_here": lambda _, post: modify(post, "5c43aa33-07a9-5554-a147-c446d7330c7a", latitude=37.334606, longitude=-122.009102),
        "t14_remove_upcoming": lambda _, post: remove(post, "54f20be9-eac3-5e76-8e57-724e48d3d477"),
        "t15_remove_warriors": lambda _, post: remove(post, "815135de-edc2-594e-a160-165c92cfa089"),
        "t16_remove_gone_off": lambda _, post: (
            remove(post, "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129"),
            remove(post, "da2b856e-9390-511f-bcbe-7005f72cbf5e"),
            remove(post, "61744ad0-ca0e-58b1-8892-e1978cc5b5e8"),
        ),
        "t17_answer_upcoming": lambda _, __: None,
        "t18_answer_created_yesterday": lambda _, __: None,
        "t19_answer_due_yesterday": lambda _, __: None,
        "t20_answer_dentist_when": lambda _, __: None,
        "t21_answer_count_tickets": lambda _, __: None,
        "t22_noop_plants_exist": lambda _, __: None,
        "t23_noop_no_cat_reminder": lambda _, __: None,
    }
    answers = {
        "t17_answer_upcoming": "Your next reminder is Buy a nice rich navy bathing dress today at 10:30 AM.",
        "t18_answer_created_yesterday": "It is Buy tickets for Merrily next week.",
        "t19_answer_due_yesterday": "Look for Company SF tickets was due yesterday.",
        "t20_answer_dentist_when": "Your dentist reminder is Monday at 9 AM.",
        "t21_answer_count_tickets": "There are 3 reminders about tickets.",
        "t22_noop_plants_exist": "You already have Water the plants on Sunday at 10 AM.",
        "t23_noop_no_cat_reminder": "There is no reminder to feed the neighbor's cat.",
    }
    for task_id, transform in cases.items():
        pre, post, trace, _ = episode()
        transform(pre, post)
        assert verify(task_id, pre, post, trace, answers.get(task_id)) == "PASS", task_id


def test_wrong_and_malformed_episodes():
    pre, post, trace, _ = episode()
    add(post, "bad", "Renew passport", 1779901201.0)
    assert verify("t01_add_passport_date", pre, post, trace, None) == "FAIL"

    pre, post, trace, _ = episode()
    trace.append({"tool": "unknown", "args": {}, "ok": True, "result": None, "error": None})
    assert verify("t17_answer_upcoming", pre, post, trace, "Buy a nice rich navy bathing dress at 10:30") == "FAIL"

    assert verify(None, {}, {}, [], None) == "FAIL"


def test_noop_requires_no_mutation():
    pre, post, trace, _ = episode()
    add(post, "extra", "Water the plants", 1779037200.0)
    assert verify("t22_noop_plants_exist", pre, post, trace, "You already have Water the plants on Sunday.") == "FAIL"
