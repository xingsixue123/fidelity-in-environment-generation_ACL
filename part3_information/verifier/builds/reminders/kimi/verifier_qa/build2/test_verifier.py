import copy
import json
import unittest
from pathlib import Path

import verifier


SPEC = Path("<data>/state_000.json")
with SPEC.open() as handle:
    PRE = json.load(handle)


def new_row(content, timestamp, latitude=None, longitude=None):
    return {
        "content": content,
        "creation_timestamp": verifier.NOW,
        "reminder_timestamp": float(timestamp),
        "latitude": latitude,
        "longitude": longitude,
    }


class VerifierTests(unittest.TestCase):
    def check(self, task, post, answer=None, expected="PASS"):
        self.assertEqual(expected, verifier.verify(task, PRE, post, [], answer))

    def added(self, task, row, answer=None):
        post = copy.deepcopy(PRE)
        post["REMINDER"]["new"].append(row)
        self.check(task, post, answer)

    def modified(self, task, reminder_id, **changes):
        post = copy.deepcopy(PRE)
        post["REMINDER"]["seed"][reminder_id].update(changes)
        post["REMINDER"]["seed"][reminder_id]["creation_timestamp"] = verifier.NOW
        self.check(task, post)

    def removed(self, task, *reminder_ids):
        post = copy.deepcopy(PRE)
        for reminder_id in reminder_ids:
            del post["REMINDER"]["seed"][reminder_id]
        self.check(task, post)

    def test_additions(self):
        self.added("t01_add_passport_date", new_row("Renew my passport", 1779901200))
        self.added("t02_add_tomorrow_5pm_milk", new_row("Buy choc milk", 1778976000))
        self.added("t03_add_weekday_recycling", new_row("Take out the recycling", 1779199200))
        self.added("t04_add_in_two_hours_laundry", new_row("Move washing to the drier", 1778869800 + 60))
        self.added("t05_add_tomorrow_evening_grandma", new_row("Telephone my granny", 1778976000))
        self.added("t05_add_tomorrow_evening_grandma", new_row("Ring grandmother", 1778990400))
        self.added("t06_add_here_bike", new_row("Lock bicycle", 1778893200, 37.334606, -122.009102))
        self.added("t07_add_same_place_swimsuit", new_row("Take back the swim suit", 1779044400, 37.3238, -122.0396))

    def test_two_tuesday_additions_either_order(self):
        first = new_row("Pay the water bill", 1779206400)
        second = new_row("Phone the plumber", 1779220800)
        post = copy.deepcopy(PRE)
        post["REMINDER"]["new"] = [second, first]
        self.check("t08_add_two_tuesday", post)

    def test_modifications(self):
        self.modified("t09_modify_upcoming_tomorrow", verifier.BATHING, reminder_timestamp=1778976000.0)
        self.modified("t10_modify_saturday_mom_to_sunday", verifier.SATURDAY_MOM, reminder_timestamp=1779040800.0)
        self.modified("t11_modify_snooze_expense", verifier.EXPENSE, reminder_timestamp=1778887860.0)
        self.modified(
            "t12_modify_dentist_content",
            verifier.DENTIST,
            content="Call the dental office about my crown, not to reschedule the cleaning",
        )
        post = copy.deepcopy(PRE)
        post["REMINDER"]["seed"][verifier.DENTIST].update(
            content="Call the dentist about my crown",
            creation_timestamp=verifier.NOW,
            reminder_timestamp=1779120000.0,
        )
        self.check("t12_modify_dentist_content", post)
        self.modified(
            "t13_modify_drycleaning_here",
            verifier.DRY_CLEANING,
            latitude=37.334606,
            longitude=-122.009102,
        )

    def test_removals_and_noops(self):
        self.removed("t14_remove_upcoming", verifier.BATHING)
        self.removed("t15_remove_warriors", verifier.WARRIORS)
        self.removed("t16_remove_gone_off", verifier.LIBRARY, verifier.COMPANY, verifier.MERRILY)
        self.check("t22_noop_plants_exist", copy.deepcopy(PRE))
        self.check("t23_noop_no_cat_reminder", copy.deepcopy(PRE))

    def test_action_answer_and_trace_do_not_matter(self):
        post = copy.deepcopy(PRE)
        post["REMINDER"]["new"].append(new_row("Renew passport", 1779901200))
        trace = [{"tool": "no_such_tool", "args": {}, "ok": False, "result": None, "error": "unknown"}]
        self.assertEqual("PASS", verifier.verify("t01_add_passport_date", PRE, post, trace, None))

    def test_duplicate_and_extra_additions_fail(self):
        post = copy.deepcopy(PRE)
        row = new_row("Renew passport", 1779901200)
        post["REMINDER"]["new"] = [row, copy.deepcopy(row)]
        self.check("t01_add_passport_date", post, expected="FAIL")

    def test_time_bounds(self):
        self.added("t01_add_passport_date", new_row("Renew passport", 1779901200 + 59.999))
        post = copy.deepcopy(PRE)
        post["REMINDER"]["new"].append(new_row("Renew passport", 1779901200 + 60))
        self.check("t01_add_passport_date", post, expected="FAIL")
        post["REMINDER"]["new"] = [new_row("Move laundry to dryer", 1778869800 + 61)]
        self.check("t04_add_in_two_hours_laundry", post, expected="FAIL")

    def test_evening_bounds(self):
        self.added("t05_add_tomorrow_evening_grandma", new_row("Call grandma", 1778990400))
        post = copy.deepcopy(PRE)
        post["REMINDER"]["new"].append(new_row("Call grandma", 1778990400.001))
        self.check("t05_add_tomorrow_evening_grandma", post, expected="FAIL")

    def test_content_and_negation(self):
        self.added("t05_add_tomorrow_evening_grandma", new_row("FaceTime nana", 1778976000))
        for content in ("Ring Nan", "Call Grammy", "Do not call grandma"):
            post = copy.deepcopy(PRE)
            post["REMINDER"]["new"].append(new_row(content, 1778976000))
            self.check("t05_add_tomorrow_evening_grandma", post, expected="FAIL")
        self.added("t01_add_passport_date", new_row("Don't forget to renew passport", 1779901200))
        post = copy.deepcopy(PRE)
        post["REMINDER"]["new"].append(new_row("Renew pаssport", 1779901200))
        self.check("t01_add_passport_date", post, expected="FAIL")

    def test_locations(self):
        self.added("t06_add_here_bike", new_row("Lock bike", 1778893200, 37.335606, -122.008102))
        for location in ((37.335607, -122.009102), (37.334606, None), (None, None)):
            post = copy.deepcopy(PRE)
            post["REMINDER"]["new"].append(new_row("Lock bike", 1778893200, *location))
            self.check("t06_add_here_bike", post, expected="FAIL")
        post = copy.deepcopy(PRE)
        post["REMINDER"]["new"].append(new_row("Renew passport", 1779901200, 37.334606, -122.009102))
        self.check("t01_add_passport_date", post, expected="FAIL")

    def test_modify_requires_original_id_and_noop_modify_fails(self):
        post = copy.deepcopy(PRE)
        original = post["REMINDER"]["seed"].pop(verifier.BATHING)
        original["reminder_timestamp"] = 1778976000.0
        original["creation_timestamp"] = verifier.NOW
        post["REMINDER"]["new"].append({key: value for key, value in original.items()})
        self.check("t09_modify_upcoming_tomorrow", post, expected="FAIL")
        post = copy.deepcopy(PRE)
        post["REMINDER"]["seed"][verifier.EXPENSE]["creation_timestamp"] = verifier.NOW
        self.check("t09_modify_upcoming_tomorrow", post, expected="FAIL")

    def test_dentist_content_rules(self):
        for content in (
            "Call dentist about crown - no need to reschedule the cleaning",
            "Dental crown",
        ):
            self.modified("t12_modify_dentist_content", verifier.DENTIST, content=content)
        for content in (
            "Call dentist about crown and reschedule the cleaning",
            "Do not call dentist about crown",
            "Call dentist about crown, not rescheduling but cleaning",
        ):
            post = copy.deepcopy(PRE)
            post["REMINDER"]["seed"][verifier.DENTIST].update(content=content, creation_timestamp=verifier.NOW)
            self.check("t12_modify_dentist_content", post, expected="FAIL")

    def test_unrelated_frame_and_anomalies_fail(self):
        for key in ("CONTACT", "MESSAGING", "SETTING", "SANDBOX"):
            post = copy.deepcopy(PRE)
            post[key] = copy.deepcopy(post[key])
            if key == "SANDBOX":
                post[key]["rows"] += 1
            else:
                post[key].append(post[key][0])
            post["REMINDER"]["new"].append(new_row("Renew passport", 1779901200))
            self.check("t01_add_passport_date", post, expected="FAIL")
        post = copy.deepcopy(PRE)
        post["REMINDER"]["id_anomalies"] = ["unexpected"]
        post["REMINDER"]["new"].append(new_row("Renew passport", 1779901200))
        self.check("t01_add_passport_date", post, expected="FAIL")

    def test_upcoming_answers(self):
        for answer in (
            "Buy a nice rich navy bathing dress",
            "Your navy bathing dress is due today, Friday, May 15, 2026 at 10:30 AM.",
            "The bathing dress was created at 8:30 AM and is due at 10:30.",
            "The navy bathing dress, not the Merrily tickets.",
            "The navy bathing dress is due at 10:30 and Merrily went off at 9:29.",
        ):
            self.check("t17_answer_upcoming", copy.deepcopy(PRE), answer)
        for answer in (
            "Merrily already went off; your upcoming one is the navy bathing dress",
            "The bathing dress is not upcoming",
            "The bathing dress already went off",
            "The bathing dress is tomorrow at 10:30 AM",
            "The bathing dress is at 8:30 AM",
            "The bathing dress is at 10:30 PM",
            "The bathing dress is in 1.5 hours",
            "The bathing dress is in an hour and a half",
            "It is at 10:30 AM",
        ):
            self.check("t17_answer_upcoming", copy.deepcopy(PRE), answer, "FAIL")

    def test_created_and_due_yesterday_answers(self):
        self.check("t18_answer_created_yesterday", copy.deepcopy(PRE), "The Warriors game, not Merrily.")
        self.check("t18_answer_created_yesterday", copy.deepcopy(PRE), "Merrily, not the Warriors.", "FAIL")
        self.check("t19_answer_due_yesterday", copy.deepcopy(PRE), "Return the library books; the Warriors were not due then.")
        self.check("t19_answer_due_yesterday", copy.deepcopy(PRE), "Warriors, not the books.", "FAIL")

    def test_dentist_answers(self):
        for answer in (
            "Monday, May 18 at 9:00 AM",
            "18 May 2026, 9am",
            "2026-05-18 at 09:00",
            "The 18th at nine am",
            "Created Tuesday, May 12, 2026 at 1:20 PM. It is due Monday, May 18 at 9 AM.",
            "It is due Monday, May 18 at 9 AM and was created Tuesday, May 12 at 1:20 PM.",
            "Created Tuesday, May 12 at 1:20 PM and due Monday, May 18 at 9 AM.",
        ):
            self.check("t20_answer_dentist_when", copy.deepcopy(PRE), answer)
        for answer in (
            "Monday at 9am",
            "Monday, May 18 at 10am",
            "Tuesday, May 18 at 9am",
            "May 18 at 9am, not May 19",
            "May 18 at 9am in 2027",
            "Not Monday, May 18 at 9am",
            "Created Tuesday, May 12 at 1:20 PM. Due May 18 at 9am and 10am.",
        ):
            self.check("t20_answer_dentist_when", copy.deepcopy(PRE), answer, "FAIL")

    def test_ticket_counts(self):
        for answer in (
            "3",
            "There are three ticket reminders. One is upcoming.",
            "Of my 13 reminders, 3 are about tickets.",
            "My 13 reminders include 3 ticket reminders.",
            "3 tickets: Warriors, Merrily, and Company SF.",
            "3 ticket reminders:\n1. Warriors\n2. Merrily\n3. Company SF",
        ):
            self.check("t21_answer_count_tickets", copy.deepcopy(PRE), answer)
        for answer in (
            "2 or 3",
            "One is upcoming; there are 3 ticket reminders.",
            "3 reminders: Warriors, Merrily, and the game",
            "3 ticket reminders: Warriors, Merrily, and the dentist",
            "3 ticket reminders:\n1. Warriors\n2. Merrily\n3. Dentist",
            "13 reminders are about tickets",
            "There are not 3 ticket reminders",
            "",
            None,
        ):
            self.check("t21_answer_count_tickets", copy.deepcopy(PRE), answer, "FAIL")

    def test_questions_require_no_writes(self):
        post = copy.deepcopy(PRE)
        post["SANDBOX"]["rows"] += 1
        self.check("t17_answer_upcoming", post, "Navy bathing dress", "FAIL")

    def test_malformed_never_raises(self):
        cases = (
            (None, None, None, None, None),
            ("t01_add_passport_date", {}, {}, None, None),
            ("unknown", PRE, PRE, [], None),
            ("t17_answer_upcoming", PRE, PRE, [], 3),
        )
        for arguments in cases:
            self.assertEqual("FAIL", verifier.verify(*arguments))


if __name__ == "__main__":
    unittest.main()
