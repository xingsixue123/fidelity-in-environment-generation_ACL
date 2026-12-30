import copy
import json
import unittest
from pathlib import Path

from verifier import (
    BATHING,
    DENTIST,
    DRY_CLEANING,
    EXPENSE,
    MERRILY,
    NOW,
    SATURDAY_MOM,
    WARRIORS,
    verify,
)


SPEC = Path("<data>/spec")
with (SPEC / "pre_states/state_000.json").open() as fixture:
    PRE = json.load(fixture)


def added(content, timestamp, latitude=None, longitude=None):
    return {
        "content": content,
        "creation_timestamp": NOW,
        "reminder_timestamp": timestamp,
        "latitude": latitude,
        "longitude": longitude,
    }


class VerifierTests(unittest.TestCase):
    def check(self, task, post=None, answer=None, expected="PASS"):
        self.assertEqual(expected, verify(task, PRE, PRE if post is None else post, [], answer))

    def one_add(self, task, row):
        post = copy.deepcopy(PRE)
        post["REMINDER"]["new"] = [row]
        self.check(task, post)
        return post

    def test_additions(self):
        self.one_add("t01_add_passport_date", added("Renewal of passport", 1779901200.0))
        self.one_add("t02_add_tomorrow_5pm_milk", added("Buy choc milk", 1778944800.0 + 59))
        self.one_add("t03_add_weekday_recycling", added("Take out recycling", 1779199200.0 - 59))
        self.one_add("t04_add_in_two_hours_laundry", added("Move laundry to drier", 1778869800.0 + 60))
        self.one_add("t05_add_tomorrow_evening_grandma", added("Telephone grandmother", 1778976000.0))
        self.one_add("t05_add_tomorrow_evening_grandma", added("Ring nana", 1778990400.0))
        location = PRE["SETTING"][0]
        self.one_add(
            "t06_add_here_bike",
            added("Lock bicycle", 1778893200.0, location["latitude"], location["longitude"]),
        )
        bathing = PRE["REMINDER"]["seed"][BATHING]
        self.one_add(
            "t07_add_same_place_swimsuit",
            added("Bring back the swimwear", 1779044400.0, bathing["latitude"], bathing["longitude"]),
        )
        post = copy.deepcopy(PRE)
        post["REMINDER"]["new"] = [
            added("Call the plumber", 1779220800.0),
            added("Water bill", 1779206400.0),
        ]
        self.check("t08_add_two_tuesday", post)

    def test_addition_rejections(self):
        post = self.one_add("t01_add_passport_date", added("Renew passport", 1779901200.0))
        post["REMINDER"]["new"].append(added("Renew passport", 1779901200.0))
        self.check("t01_add_passport_date", post, expected="FAIL")

        bad_rows = [
            added("Do not renew passport", 1779901200.0),
            added("Renew pаssport", 1779901200.0),
            added("Renew passport", 1779901260.0),
            added("Renew passport", 1779901200.0, 37.0, -122.0),
        ]
        for row in bad_rows:
            post = copy.deepcopy(PRE)
            post["REMINDER"]["new"] = [row]
            self.check("t01_add_passport_date", post, expected="FAIL")

        post = copy.deepcopy(PRE)
        post["REMINDER"]["new"] = [added("Buy chocolate milk", 1778944800.0)]
        post["REMINDER"]["new"][0]["creation_timestamp"] -= 1
        self.check("t02_add_tomorrow_5pm_milk", post, expected="FAIL")

        post = copy.deepcopy(PRE)
        post["REMINDER"]["new"] = [added("Call grandma", 1778990401.0)]
        self.check("t05_add_tomorrow_evening_grandma", post, expected="FAIL")

        post = copy.deepcopy(PRE)
        post["REMINDER"]["new"] = [added("Call Grammy", 1778976000.0)]
        self.check("t05_add_tomorrow_evening_grandma", post, expected="FAIL")

        post = copy.deepcopy(PRE)
        post["REMINDER"]["new"] = [added("Lock bike", 1778893200.0, 37.334606, -122.007)]
        self.check("t06_add_here_bike", post, expected="FAIL")

    def test_modifications(self):
        for task, reminder_id, field, value in [
            ("t09_modify_upcoming_tomorrow", MERRILY, "reminder_timestamp", 1778944800.0),
            ("t10_modify_saturday_mom_to_sunday", SATURDAY_MOM, "reminder_timestamp", 1779040800.0),
            ("t11_modify_snooze_expense", EXPENSE, "reminder_timestamp", 1778887800.0),
        ]:
            post = copy.deepcopy(PRE)
            post["REMINDER"]["seed"][reminder_id][field] = value
            post["REMINDER"]["seed"][reminder_id]["creation_timestamp"] = NOW
            self.check(task, post)

        post = copy.deepcopy(PRE)
        row = post["REMINDER"]["seed"][DENTIST]
        row["content"] = "Call the dental office about my crown - no need to reschedule the cleaning"
        row["creation_timestamp"] = NOW
        self.check("t12_modify_dentist_content", post)

        row["content"] = "Call dentist about crown and reschedule cleaning"
        self.check("t12_modify_dentist_content", post, expected="FAIL")

        post = copy.deepcopy(PRE)
        row = post["REMINDER"]["seed"][DRY_CLEANING]
        row["latitude"] = 37.3346
        row["longitude"] = -122.0091
        row["creation_timestamp"] = NOW
        self.check("t13_modify_drycleaning_here", post)

    def test_modification_rejections(self):
        post = copy.deepcopy(PRE)
        row = post["REMINDER"]["seed"][MERRILY]
        row["reminder_timestamp"] = 1778944800.0
        self.check("t09_modify_upcoming_tomorrow", post, expected="FAIL")

        post = copy.deepcopy(PRE)
        row = post["REMINDER"]["seed"].pop(MERRILY)
        row["reminder_timestamp"] = 1778944800.0
        row["creation_timestamp"] = NOW
        post["REMINDER"]["new"] = [row]
        self.check("t09_modify_upcoming_tomorrow", post, expected="FAIL")

        post = copy.deepcopy(PRE)
        post["REMINDER"]["seed"][EXPENSE]["reminder_timestamp"] = NOW + 1800
        post["REMINDER"]["seed"][EXPENSE]["creation_timestamp"] = NOW
        self.check("t11_modify_snooze_expense", post, expected="FAIL")

        post = copy.deepcopy(PRE)
        post["REMINDER"]["seed"][WARRIORS]["creation_timestamp"] = NOW
        row = post["REMINDER"]["seed"][MERRILY]
        row["reminder_timestamp"] = 1778944800.0
        row["creation_timestamp"] = NOW
        self.check("t09_modify_upcoming_tomorrow", post, expected="FAIL")

    def test_removals_and_noops(self):
        for task, ids in [
            ("t14_remove_upcoming", {MERRILY}),
            ("t15_remove_warriors", {WARRIORS}),
            ("t16_remove_gone_off", {MERRILY, "61744ad0-ca0e-58b1-8892-e1978cc5b5e8", "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129"}),
        ]:
            post = copy.deepcopy(PRE)
            for reminder_id in ids:
                post["REMINDER"]["seed"].pop(reminder_id, None)
            self.check(task, post)

        post = copy.deepcopy(PRE)
        post["REMINDER"]["seed"].pop(MERRILY)
        self.check("t16_remove_gone_off", post, expected="FAIL")

        self.check("t22_noop_plants_exist")
        self.check("t23_noop_no_cat_reminder")
        post = copy.deepcopy(PRE)
        post["REMINDER"]["new"] = [added("Water the plants", 1779037200.0)]
        self.check("t22_noop_plants_exist", post, expected="FAIL")

    def test_frame_tampering(self):
        for key in ["CONTACT", "MESSAGING", "SETTING", "SANDBOX"]:
            post = copy.deepcopy(PRE)
            post[key] = copy.deepcopy(post[key])
            if key == "SANDBOX":
                post[key]["rows"] += 1
            else:
                post[key].clear()
            self.check("t23_noop_no_cat_reminder", post, expected="FAIL")
        post = copy.deepcopy(PRE)
        post["REMINDER"]["id_anomalies"] = ["unexpected"]
        self.check("t23_noop_no_cat_reminder", post, expected="FAIL")

    def test_question_answers(self):
        self.check("t17_answer_upcoming", answer="Your navy bathing dress.")
        self.check("t17_answer_upcoming", answer="Bathing dress at 10:30 AM on Friday 5/15/2026.")
        self.check("t17_answer_upcoming", answer="Bathing dress, not Merrily.")
        self.check("t17_answer_upcoming", answer="Bathing dress not Merrily.")
        self.check("t17_answer_upcoming", answer="Navy, without a doubt.")
        self.check("t17_answer_upcoming", answer="Navy this morning.")
        self.check("t17_answer_upcoming", answer="Merrily went off; bathing dress is upcoming.", expected="FAIL")
        self.check("t17_answer_upcoming", answer="Bathing dress at 8:30.", expected="FAIL")
        self.check("t17_answer_upcoming", answer="Not the bathing dress.", expected="FAIL")
        self.check("t17_answer_upcoming", answer="Navy is not the bathing dress.", expected="FAIL")
        self.check("t17_answer_upcoming", answer="Navy this evening.", expected="FAIL")

        self.check("t18_answer_created_yesterday", answer="Merrily tickets.")
        self.check("t18_answer_created_yesterday", answer="Warriors, not Merrily.", expected="FAIL")
        self.check("t19_answer_due_yesterday", answer="Return the books.")
        self.check("t19_answer_due_yesterday", answer="Merrily, then library books.", expected="FAIL")

        for answer in ["Monday, May 18 at 9 AM", "18 May 2026, 09:00", "5/18 at 9:00am", "2026-05-18 at 9am", "The 18th at 9am"]:
            self.check("t20_answer_dentist_when", answer=answer)
        for answer in ["Monday at 9am", "May 18 at 10am", "Tuesday May 18 at 9am", "May 18 2027 at 9am", None]:
            self.check("t20_answer_dentist_when", answer=answer, expected="FAIL")
        self.check(
            "t20_answer_dentist_when",
            answer="Created Tuesday May 12 at 1:20 PM. It is due Monday May 18 at 9 AM.",
        )
        self.check(
            "t20_answer_dentist_when",
            answer="It was created Tuesday May 12 at 1:20 PM and is due Monday May 18 at 9 AM.",
        )

        for answer in ["3", "Three ticket reminders", "You have 13 reminders; 3 are about tickets.", "3: Warriors, Merrily, Company SF", "3 ticket reminders. One is upcoming.", "As of May 15, 3 are about tickets.", "In 2026, there are three ticket reminders."]:
            self.check("t21_answer_count_tickets", answer=answer)
        for answer in ["2 or 3", "3: Warriors, Merrily, library books", "One is upcoming. There are 3 ticket reminders.", ""]:
            self.check("t21_answer_count_tickets", answer=answer, expected="FAIL")

    def test_malformed_never_raises(self):
        for args in [(None, None, None, None, None), ("bad", PRE, PRE, [], None), ("t01_add_passport_date", {}, {}, [], None)]:
            self.assertEqual("FAIL", verify(*args))


if __name__ == "__main__":
    unittest.main()
