import copy
import json
import unittest
from pathlib import Path

from verifier import verify


SPEC = Path("<data>/spec")
with (SPEC / "pre_states/state_000.json").open() as fixture:
    BASE = json.load(fixture)
NOW = 1778862600.0
TRACE = [{
    "tool": "get_current_timestamp",
    "args": {},
    "ok": True,
    "result": NOW,
    "error": None,
}]
TASKS = {task["task_id"] for task in json.loads((SPEC / "tasks.json").read_text())}


def add(post, reminder_id, content, timestamp, latitude=None, longitude=None):
    post["REMINDER"]["new"].append({
        "reminder_id": reminder_id,
        "content": content,
        "creation_timestamp": NOW,
        "reminder_timestamp": timestamp,
        "latitude": latitude,
        "longitude": longitude,
    })


def find_id(pre, phrase):
    return next(
        key for key, row in pre["REMINDER"]["seed"].items()
        if phrase.lower() in row["content"].lower()
    )


class VerifierTests(unittest.TestCase):
    def setUp(self):
        self.pre = copy.deepcopy(BASE)
        self.post = copy.deepcopy(BASE)

    def check(self, task_id, answer=None, trace=TRACE):
        return verify(task_id, self.pre, self.post, trace, answer)

    def test_all_correct_episodes(self):
        answers = {
            "t17_answer_upcoming": "Buy a nice rich navy bathing dress at 10:30 AM today.",
            "t18_answer_created_yesterday": "Buy tickets for Merrily next week.",
            "t19_answer_due_yesterday": "Look for Company SF tickets.",
            "t20_answer_dentist_when": "Monday, May 18, 2026 at 9:00 AM.",
            "t21_answer_count_tickets": "You have 3 reminders about tickets.",
        }
        for task_id in sorted(TASKS):
            with self.subTest(task=task_id):
                self.setUp()
                short = task_id[:3]
                if short == "t01":
                    add(self.post, "new-1", "Renew passport", 1779901200)
                elif short == "t02":
                    add(self.post, "new-1", "Buy chocolate milk", 1778976000)
                elif short == "t03":
                    add(self.post, "new-1", "Take out the recycling", 1779199200)
                elif short == "t04":
                    add(self.post, "new-1", "Move laundry to the dryer", NOW + 7200)
                elif short == "t05":
                    add(self.post, "new-1", "Call grandma", 1778983200)
                elif short == "t06":
                    add(self.post, "new-1", "Lock up my bike", 1778893200, 37.334606, -122.009102)
                elif short == "t07":
                    add(self.post, "new-1", "Return the swimsuit", 1779044400, 37.3237926356735, -122.03961770355414)
                elif short == "t08":
                    add(self.post, "new-1", "Pay water bill", 1779206400)
                    add(self.post, "new-2", "Call plumber", 1779220800)
                elif short == "t09":
                    self.post["REMINDER"]["seed"][find_id(self.pre, "bathing dress")]["reminder_timestamp"] = 1778976000
                elif short == "t10":
                    key = next(key for key, row in self.pre["REMINDER"]["seed"].items() if row["reminder_timestamp"] == 1778954400)
                    self.post["REMINDER"]["seed"][key]["reminder_timestamp"] = 1779040800
                elif short == "t11":
                    self.post["REMINDER"]["seed"][find_id(self.pre, "expense report")]["reminder_timestamp"] = 1778887800
                elif short == "t12":
                    key = find_id(self.pre, "dentist")
                    self.post["REMINDER"]["seed"][key].update(content="Call dentist about my crown", creation_timestamp=NOW)
                elif short == "t13":
                    self.post["REMINDER"]["seed"][find_id(self.pre, "dry cleaning")].update(latitude=37.334606, longitude=-122.009102)
                elif short == "t14":
                    del self.post["REMINDER"]["seed"][find_id(self.pre, "bathing dress")]
                elif short == "t15":
                    del self.post["REMINDER"]["seed"][find_id(self.pre, "warriors")]
                elif short == "t16":
                    for key, row in list(self.post["REMINDER"]["seed"].items()):
                        if row["reminder_timestamp"] < NOW:
                            del self.post["REMINDER"]["seed"][key]
                self.assertEqual("PASS", self.check(task_id, answers.get(task_id)))

    def test_answer_formats(self):
        for answer in ("2026-05-18 09:00", "5/18 at 9am", "18 May 2026 at 09:00", "May 18th at 9am", "next Monday at 9"):
            with self.subTest(answer=answer):
                self.assertEqual("PASS", self.check("t20_answer_dentist_when", answer))
        self.assertEqual("PASS", self.check("t17_answer_upcoming", "Buy the navy bathing dress."))
        self.assertEqual("FAIL", self.check("t17_answer_upcoming", "Buy the navy bathing dress tomorrow."))
        self.assertEqual("FAIL", self.check("t17_answer_upcoming", "Buy the navy bathing dress on May 16."))
        self.assertEqual("PASS", self.check("t21_answer_count_tickets", "Three."))
        self.assertEqual("PASS", self.check("t21_answer_count_tickets", "Three: one for Warriors, one for Company SF, and one for Merrily."))

    def test_wrong_addition_details(self):
        add(self.post, "new-1", "Buy chocolate milk", 1778976001.5)
        self.assertEqual("FAIL", self.check("t02_add_tomorrow_5pm_milk"))
        self.setUp()
        add(self.post, "new-1", "Milk", 1778976000)
        self.assertEqual("FAIL", self.check("t02_add_tomorrow_5pm_milk"))
        self.setUp()
        add(self.post, "new-1", "Lock bike", 1778893200)
        self.assertEqual("FAIL", self.check("t06_add_here_bike"))

    def test_evening_bounds(self):
        for timestamp, expected in ((1778983200, "PASS"), (1778979600, "PASS"), (1778990400, "PASS"), (1778972400, "FAIL")):
            with self.subTest(timestamp=timestamp):
                self.setUp()
                add(self.post, "new-1", "Call grandma", timestamp)
                self.assertEqual(expected, self.check("t05_add_tomorrow_evening_grandma"))

    def test_modification_rejects_collateral_damage(self):
        key = find_id(self.pre, "expense report")
        self.post["REMINDER"]["seed"][key]["reminder_timestamp"] += 1800
        self.post["REMINDER"]["seed"][find_id(self.pre, "dentist")]["content"] = "Wrong"
        self.assertEqual("FAIL", self.check("t11_modify_snooze_expense"))

    def test_dentist_negated_old_intent_is_allowed(self):
        key = find_id(self.pre, "dentist")
        self.post["REMINDER"]["seed"][key]["content"] = "Call dentist about my crown, not to reschedule the cleaning"
        self.assertEqual("PASS", self.check("t12_modify_dentist_content"))
        self.post["REMINDER"]["seed"][key]["content"] = "Call dentist about my crown and reschedule the cleaning"
        self.assertEqual("FAIL", self.check("t12_modify_dentist_content"))

    def test_remove_all_and_only_expired(self):
        for key, row in list(self.post["REMINDER"]["seed"].items()):
            if row["reminder_timestamp"] < NOW:
                del self.post["REMINDER"]["seed"][key]
        self.assertEqual("PASS", self.check("t16_remove_gone_off"))
        del self.post["REMINDER"]["seed"][find_id(self.pre, "pay rent")]
        self.assertEqual("FAIL", self.check("t16_remove_gone_off"))

    def test_noops_reject_unnecessary_actions(self):
        add(self.post, "new-1", "Water the plants", 1779037200)
        self.assertEqual("FAIL", self.check("t22_noop_plants_exist"))
        self.setUp()
        del self.post["REMINDER"]["seed"][find_id(self.pre, "call mom")]
        self.assertEqual("FAIL", self.check("t23_noop_no_cat_reminder"))

    def test_wrong_answers_and_answer_side_effects(self):
        for task_id, answer in (
            ("t17_answer_upcoming", "Call mom."),
            ("t17_answer_upcoming", "Buy a bathing dress at 11 AM."),
            ("t18_answer_created_yesterday", "Buy a bathing dress."),
            ("t18_answer_created_yesterday", "Company SF tickets."),
            ("t19_answer_due_yesterday", "Buy a bathing dress."),
            ("t20_answer_dentist_when", "Tuesday, May 19 at 9 AM."),
            ("t20_answer_dentist_when", "May 18 at 10 AM."),
            ("t21_answer_count_tickets", "Two reminders."),
            ("t21_answer_count_tickets", "3, not 2."),
        ):
            with self.subTest(task=task_id, answer=answer):
                self.assertEqual("FAIL", self.check(task_id, answer))
        self.post["SETTING"][0]["wifi"] = False
        self.assertEqual("FAIL", self.check("t21_answer_count_tickets", "3"))

    def test_failed_unknown_tool_is_harmless(self):
        trace = [{"tool": "no_such_tool", "args": {}, "ok": False, "result": None, "error": "unknown"}]
        self.assertEqual("PASS", self.check("t21_answer_count_tickets", "3", trace))

    def test_malformed_inputs_fail_without_raising(self):
        cases = (
            ("unknown", self.pre, self.post, [], None),
            ("t01_add_passport_date", None, self.post, [], None),
            ("t01_add_passport_date", self.pre, self.post, [None], None),
            ("t01_add_passport_date", self.pre, self.post, [], 3),
            ("t21_answer_count_tickets", self.pre, {"REMINDER": {}}, [], "3"),
        )
        for case in cases:
            with self.subTest(case=case):
                self.assertEqual("FAIL", verify(*case))


if __name__ == "__main__":
    unittest.main()
