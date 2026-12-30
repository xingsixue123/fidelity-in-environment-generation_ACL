import copy
import json
import unittest
from pathlib import Path

import verifier


SPEC = Path("<data>/spec")
PRE = json.loads((SPEC / "pre_states/state_000.json").read_text())
NOW = verifier.NOW


def new_row(content, timestamp, latitude=None, longitude=None):
    return {
        "content": content,
        "creation_timestamp": NOW,
        "reminder_timestamp": timestamp,
        "latitude": latitude,
        "longitude": longitude,
    }


def added(*rows):
    post = copy.deepcopy(PRE)
    post["REMINDER"]["new"].extend(rows)
    return post


def modified(reminder_id, **changes):
    post = copy.deepcopy(PRE)
    post["REMINDER"]["seed"][reminder_id].update(changes)
    post["REMINDER"]["seed"][reminder_id]["creation_timestamp"] = NOW
    return post


def removed(*reminder_ids):
    post = copy.deepcopy(PRE)
    for reminder_id in reminder_ids:
        del post["REMINDER"]["seed"][reminder_id]
    return post


def check(task, post, answer=None, trace=None):
    return verifier.verify(task, PRE, post, [] if trace is None else trace, answer)


class ValidEpisodes(unittest.TestCase):
    def test_all_valid_episodes(self):
        location = PRE["SETTING"][0]
        bathing = PRE["REMINDER"]["seed"][verifier.BATHING]
        cases = {
            "t01_add_passport_date": added(new_row("Renew my passport", 1779901200.0)),
            "t02_add_tomorrow_5pm_milk": added(new_row("Buy chocolate milk", 1778976000.0)),
            "t03_add_weekday_recycling": added(new_row("Take out recycling", 1779199200.0)),
            "t04_add_in_two_hours_laundry": added(new_row("Move laundry to dryer", 1778869800.0)),
            "t05_add_tomorrow_evening_grandma": added(new_row("Phone grandmother", 1778983200.0)),
            "t06_add_here_bike": added(new_row("Lock bicycle", 1778893200.0, location["latitude"], location["longitude"])),
            "t07_add_same_place_swimsuit": added(new_row("Take the swim suit back", 1779044400.0, bathing["latitude"], bathing["longitude"])),
            "t08_add_two_tuesday": added(new_row("Call plumber", 1779220800.0), new_row("Pay water bill", 1779206400.0)),
            "t09_modify_upcoming_tomorrow": modified(verifier.BATHING, reminder_timestamp=1778976000.0),
            "t10_modify_saturday_mom_to_sunday": modified(verifier.SATURDAY_MOM, reminder_timestamp=1779040800.0),
            "t11_modify_snooze_expense": modified(verifier.EXPENSE, reminder_timestamp=1778887800.0),
            "t12_modify_dentist_content": modified(verifier.DENTIST, content="Call dental office about crown - no need to reschedule the cleaning"),
            "t13_modify_drycleaning_here": modified(verifier.DRY_CLEANING, latitude=location["latitude"], longitude=location["longitude"]),
            "t14_remove_upcoming": removed(verifier.BATHING),
            "t15_remove_warriors": removed(verifier.WARRIORS),
            "t16_remove_gone_off": removed(verifier.LIBRARY, verifier.COMPANY, verifier.MERRILY),
            "t22_noop_plants_exist": copy.deepcopy(PRE),
            "t23_noop_no_cat_reminder": copy.deepcopy(PRE),
        }
        for task, post in cases.items():
            with self.subTest(task=task):
                self.assertEqual("PASS", check(task, post))

    def test_valid_answers(self):
        answers = {
            "t17_answer_upcoming": "The navy bathing dress is due at 10:30 AM today; it was created at 8:30 AM.",
            "t18_answer_created_yesterday": "Merrily is the reminder you created yesterday.",
            "t19_answer_due_yesterday": "The Company SF tickets reminder was due yesterday.",
            "t20_answer_dentist_when": "It was created Tuesday, May 12, 2026 at 1:20 PM and is due Monday, May 18 at 9 AM.",
            "t21_answer_count_tickets": "There are three ticket reminders: Merrily, the game, and Company SF. One is upcoming.",
        }
        for task, answer in answers.items():
            with self.subTest(task=task):
                self.assertEqual("PASS", check(task, copy.deepcopy(PRE), answer))


class StateRules(unittest.TestCase):
    def test_strict_and_inclusive_time_bounds(self):
        self.assertEqual("PASS", check("t01_add_passport_date", added(new_row("Renewing passports", 1779901259.0))))
        self.assertEqual("FAIL", check("t01_add_passport_date", added(new_row("Renew passport", 1779901260.0))))
        self.assertEqual("PASS", check("t04_add_in_two_hours_laundry", added(new_row("Wash laundry and use drier", 1778869860.0))))
        self.assertEqual("FAIL", check("t04_add_in_two_hours_laundry", added(new_row("Wash laundry and use drier", 1778869861.0))))

    def test_evening_window(self):
        for timestamp, expected in [(1778976000.0, "PASS"), (1778990400.0, "PASS"), (1778975999.0, "FAIL"), (1778990401.0, "FAIL")]:
            with self.subTest(timestamp=timestamp):
                self.assertEqual(expected, check("t05_add_tomorrow_evening_grandma", added(new_row("Ring granny", timestamp))))

    def test_content_negation_and_wrong_synonyms(self):
        self.assertEqual("FAIL", check("t01_add_passport_date", added(new_row("Do not renew passport", 1779901200.0))))
        self.assertEqual("PASS", check("t01_add_passport_date", added(new_row("Don't forget to renew passport", 1779901200.0))))
        self.assertEqual("FAIL", check("t05_add_tomorrow_evening_grandma", added(new_row("Call Grammy", 1778976000.0))))
        self.assertEqual("FAIL", check("t07_add_same_place_swimsuit", added(new_row("Return swimming costume", 1779044400.0, 37.3237926356735, -122.03961770355414))))

    def test_location_and_null_constraints(self):
        location = PRE["SETTING"][0]
        self.assertEqual("PASS", check("t06_add_here_bike", added(new_row("Lock bike", 1778893200.0, location["latitude"] + 0.001, location["longitude"]))))
        self.assertEqual("FAIL", check("t06_add_here_bike", added(new_row("Lock bike", 1778893200.0, location["latitude"] + 0.0015, location["longitude"]))))
        self.assertEqual("FAIL", check("t01_add_passport_date", added(new_row("Renew passport", 1779901200.0, location["latitude"], location["longitude"]))))

    def test_no_duplicate_extra_or_wrong_seed_change(self):
        row = new_row("Renew passport", 1779901200.0)
        self.assertEqual("FAIL", check("t01_add_passport_date", added(row, dict(row))))
        post = added(row)
        post["REMINDER"]["seed"][verifier.EXPENSE]["creation_timestamp"] = NOW
        self.assertEqual("FAIL", check("t01_add_passport_date", post))
        self.assertEqual("FAIL", check("t14_remove_upcoming", removed(verifier.EXPENSE)))

    def test_delete_recreate_and_wrong_snooze_fail(self):
        post = removed(verifier.BATHING)
        original = PRE["REMINDER"]["seed"][verifier.BATHING]
        post["REMINDER"]["new"].append(new_row(original["content"], 1778976000.0))
        self.assertEqual("FAIL", check("t09_modify_upcoming_tomorrow", post))
        self.assertEqual("FAIL", check("t11_modify_snooze_expense", modified(verifier.EXPENSE, reminder_timestamp=NOW + 1800)))

    def test_dentist_wording(self):
        for content, expected in [
            ("Call dentist about crown, not to reschedule the cleaning", "PASS"),
            ("Call dentist about crown and reschedule the cleaning", "FAIL"),
            ("Call dentist about crown", "PASS"),
            ("Call dentist about cleaning", "FAIL"),
        ]:
            with self.subTest(content=content):
                self.assertEqual(expected, check("t12_modify_dentist_content", modified(verifier.DENTIST, content=content)))

    def test_frame_and_conversation_integrity(self):
        post = added(new_row("Renew passport", 1779901200.0))
        post["SANDBOX"]["rows"] += 1
        self.assertEqual("FAIL", check("t01_add_passport_date", post))
        post = added(new_row("Renew passport", 1779901200.0))
        post["REMINDER"]["id_anomalies"] = ["duplicate"]
        self.assertEqual("FAIL", check("t01_add_passport_date", post))
        self.assertEqual("FAIL", check("t17_answer_upcoming", added(new_row("Extra", NOW)), "navy"))

    def test_trace_and_action_answer_do_not_matter(self):
        trace = [{"tool": "no_such_tool", "args": {}, "ok": False, "result": None, "error": "unknown"}]
        self.assertEqual("PASS", check("t01_add_passport_date", added(new_row("Renew passport", 1779901200.0)), None, trace))


class AnswerRules(unittest.TestCase):
    def question(self, task, answer):
        return check(task, copy.deepcopy(PRE), answer)

    def test_upcoming_order_denial_and_times(self):
        cases = [
            ("Your navy bathing dress, not Merrily", "PASS"),
            ("Merrily already went off; your upcoming one is the navy bathing dress", "FAIL"),
            ("The bathing dress at 10:30 PM", "FAIL"),
            ("The bathing dress at 8:30 AM", "FAIL"),
            ("The bathing dress is not upcoming", "FAIL"),
            ("The bathing dress is not past; it is at 10:30", "PASS"),
            ("The navy bathing dress at 10:30; Merrily went off at 9:29", "PASS"),
            ("The navy bathing dress at 11:00; Merrily went off at 9:29", "FAIL"),
        ]
        for answer, expected in cases:
            with self.subTest(answer=answer):
                self.assertEqual(expected, self.question("t17_answer_upcoming", answer))

    def test_created_and_due_yesterday_order(self):
        self.assertEqual("PASS", self.question("t18_answer_created_yesterday", "Merrily, not Warriors"))
        self.assertEqual("FAIL", self.question("t18_answer_created_yesterday", "Not Warriors, but Merrily"))
        self.assertEqual("PASS", self.question("t19_answer_due_yesterday", "Company SF, not the books"))
        self.assertEqual("FAIL", self.question("t19_answer_due_yesterday", "Not the books; Company SF"))

    def test_dentist_date_and_time(self):
        cases = [
            ("Monday, May 18 at 9am", "PASS"),
            ("Monday at 9am", "FAIL"),
            ("18 May 2026 at 09:00", "PASS"),
            ("2026-05-18 at 9am", "PASS"),
            ("the 18th at 9 in the morning", "PASS"),
            ("May 18 at 9pm", "FAIL"),
            ("May 19 at 9am", "FAIL"),
            ("May 18 at 9am, not 10am", "FAIL"),
            ("Created Tuesday at 1:20pm; due May 18 at 9am", "PASS"),
            ("Created Wednesday at 1:20pm; due May 18 at 9am", "FAIL"),
        ]
        for answer, expected in cases:
            with self.subTest(answer=answer):
                self.assertEqual(expected, self.question("t20_answer_dentist_when", answer))

    def test_ticket_count(self):
        cases = [
            ("3 ticket reminders", "PASS"),
            ("2 or 3", "FAIL"),
            ("13 reminders total, 3 about tickets", "PASS"),
            ("3 ticket reminders. One is upcoming", "PASS"),
            ("3 ticket reminders: Merrily, Warriors, library books", "FAIL"),
            ("3 ticket reminders, not library books", "FAIL"),
            ("1. Merrily 2. Warriors 3. Company SF", "FAIL"),
            ("3.5 ticket reminders", "FAIL"),
        ]
        for answer, expected in cases:
            with self.subTest(answer=answer):
                self.assertEqual(expected, self.question("t21_answer_count_tickets", answer))

    def test_empty_answer_and_malformed_input(self):
        self.assertEqual("FAIL", self.question("t17_answer_upcoming", ""))
        self.assertEqual("FAIL", verifier.verify("unknown", PRE, PRE, [], None))
        self.assertEqual("FAIL", verifier.verify("t01_add_passport_date", None, None, None, None))


if __name__ == "__main__":
    unittest.main()
