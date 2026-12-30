"""Run with python3 -m unittest -v. Only these tests read the supplied examples."""

import copy
import json
from pathlib import Path
import unittest

from verifier import verify


NOW = 1778862600.0
TASKS = [
    "t01_add_passport_date", "t02_add_tomorrow_5pm_milk", "t03_add_weekday_recycling",
    "t04_add_in_two_hours_laundry", "t05_add_tomorrow_evening_grandma", "t06_add_here_bike",
    "t07_add_same_place_swimsuit", "t08_add_two_tuesday", "t09_modify_upcoming_tomorrow",
    "t10_modify_saturday_mom_to_sunday", "t11_modify_snooze_expense", "t12_modify_dentist_content",
    "t13_modify_drycleaning_here", "t14_remove_upcoming", "t15_remove_warriors",
    "t16_remove_gone_off", "t17_answer_upcoming", "t18_answer_created_yesterday",
    "t19_answer_due_yesterday", "t20_answer_dentist_when", "t21_answer_count_tickets",
    "t22_noop_plants_exist", "t23_noop_no_cat_reminder",
]


def row(content, due, created=NOW, latitude=None, longitude=None):
    return dict(content=content, reminder_timestamp=due, creation_timestamp=created,
                latitude=latitude, longitude=longitude)


def pre_state():
    return {
        "REMINDER": {
            "columns": ["reminder_id", "content", "creation_timestamp", "reminder_timestamp", "latitude", "longitude"],
            "id_anomalies": [], "new": [],
            "seed": {
                "company": row("Look for Company SF tickets", 1778776200, 1778603400),
                "merrily": row("Buy tickets for Merrily next week", 1778862540, 1778776200),
                "bathing": row("Buy a nice rich navy bathing dress", 1778866200, 1778859000, 37.3237926356735, -122.03961770355414),
                "books": row("Return library books", 1778720400, 1778346000),
                "expense": row("Submit expense report", 1778886000, 1778533200),
                "dry": row("Pick up dry cleaning", 1778895000, 1778685300, 37.32301, -122.03218),
                "mom1": row("Call mom", 1778954400, 1778468400),
                "mom2": row("Call mom", 1779559200, 1778468460),
                "plants": row("Water the plants", 1779037200, 1778510700),
                "dentist": row("Call the dentist to reschedule the cleaning", 1779120000, 1778617200),
                "warriors": row("Buy tickets for the Warriors game", 1779303600, 1778731800),
                "car": row("Renew car registration", 1780081200, 1777921200),
                "rent": row("Pay rent", 1780329600, 1777651200),
            },
        },
        "SETTING": [dict(latitude=37.334606, longitude=-122.009102, location_service=True)],
        "CONTACT": [], "MESSAGING": [], "SANDBOX": {"rows": 14, "sha256": "original"},
    }


def call(tool, args, result=None, ok=True):
    return dict(tool=tool, args=args, result=result, ok=ok, error=None if ok else "failed")


def addition(content, due, **coords):
    pre = pre_state()
    post = copy.deepcopy(pre)
    post["REMINDER"]["new"].append(row(content, due, **coords))
    trace = [call("add_reminder", dict(content=content, reminder_timestamp=due, **coords), "new-1")]
    return pre, post, trace


def modification(key, **changes):
    pre = pre_state()
    post = copy.deepcopy(pre)
    post["REMINDER"]["seed"][key].update(changes, creation_timestamp=NOW)
    return pre, post, [call("modify_reminder", dict(reminder_id=key, **changes))]


def deletion(*keys):
    pre = pre_state()
    post = copy.deepcopy(pre)
    for key in keys:
        del post["REMINDER"]["seed"][key]
    return pre, post, [call("remove_reminder", {"reminder_id": k}, k) for k in keys]


class VerifierTests(unittest.TestCase):
    def grade(self, task, episode=None, answer=None):
        if episode is None:
            pre = pre_state()
            episode = pre, copy.deepcopy(pre), []
        return verify(TASKS[task - 1], *episode, answer)

    def test_reference_examples(self):
        path = Path("<data>/graded_examples.jsonl")
        if not path.exists():
            self.skipTest("Reference corpus is not present")
        for line in path.read_text().splitlines():
            e = json.loads(line)
            with self.subTest(example=e["example_id"]):
                self.assertEqual(verify(e["task_id"], e["pre"], e["post"], e["trace"], e["answer"]), e["reference_verdict"])

    def test_addition_paraphrases(self):
        cases = [
            (1, "Passport renewal", 1779901200, {}),
            (1, "Don't forget to renew your passport", 1779901200, {}),
            (2, "Pick up chocolate milk", 1778976000, {}),
            (3, "Bring the recyclables to the curb", 1779199200, {}),
            (4, "Transfer clothes into the dryer", NOW + 7200, {}),
            (5, "Phone grandmother", 1778976000, {}),
            (5, "Call Grandma", 1778990400, {}),
            (6, "Secure the bicycle", 1778893200, dict(latitude=37.334606, longitude=-122.009102)),
            (7, "Take back the bathing suit", 1779044400, dict(latitude=37.32379, longitude=-122.03962)),
        ]
        for task, title, due, coords in cases:
            with self.subTest(task=task, title=title):
                self.assertEqual(self.grade(task, addition(title, due, **coords)), "PASS")

    def test_wrong_addition_content(self):
        cases = [(1, "Do not renew my passport", 1779901200),
                 (1, "Renew passport and pay rent", 1779901200),
                 (2, "Drink chocolate milk", 1778976000),
                 (2, "Buy milk", 1778976000),
                 (3, "Take out the trash", 1779199200),
                 (4, "Remove laundry from the dryer", NOW + 7200),
                 (5, "Email grandma", 1778983200),
                 (6, "Unlock my bike", 1778893200),
                 (7, "Buy a swimsuit", 1779044400)]
        for task, title, due in cases:
            with self.subTest(task=task, title=title):
                self.assertEqual(self.grade(task, addition(title, due)), "FAIL")

    def test_dates_and_evening(self):
        self.assertEqual(self.grade(2, addition("Buy chocolate milk", 1778976000 + 86400)), "FAIL")
        self.assertEqual(self.grade(2, addition("Buy chocolate milk", 1778976000 + 59)), "PASS")
        self.assertEqual(self.grade(2, addition("Buy chocolate milk", 1778976000 + 120)), "FAIL")
        self.assertEqual(self.grade(5, addition("Call grandma", 1778983200 - 6 * 3600)), "FAIL")
        self.assertEqual(self.grade(5, addition("Call grandma", 1778983200 + 4 * 3600)), "FAIL")

    def test_two_distinct_reminders(self):
        pre, post, trace = addition("Water bill", 1779206400)
        post["REMINDER"]["new"].append(row("Phone the plumber", 1779220800))
        trace.append(call("add_reminder", dict(content="Phone the plumber", reminder_timestamp=1779220800), "new-2"))
        self.assertEqual(self.grade(8, (pre, post, trace)), "PASS")
        post["REMINDER"]["new"].reverse()
        self.assertEqual(self.grade(8, (pre, post, trace)), "PASS")
        for r in post["REMINDER"]["new"]:
            r["content"] = "Pay water bill and call plumber"
        for t in trace:
            t["args"]["content"] = "Pay water bill and call plumber"
        self.assertEqual(self.grade(8, (pre, post, trace)), "FAIL")

    def test_modifications(self):
        cases = [(9, "bathing", dict(reminder_timestamp=1778976000)),
                 (10, "mom1", dict(reminder_timestamp=1779040800)),
                 (11, "expense", dict(reminder_timestamp=1778887800)),
                 (12, "dentist", dict(content="Call the dentist about my crown, not the cleaning")),
                 (13, "dry", dict(latitude=37.334606, longitude=-122.009102))]
        for task, key, changes in cases:
            with self.subTest(task=task):
                self.assertEqual(self.grade(task, modification(key, **changes)), "PASS")
                pre, post, trace = modification(key, **changes)
                self.assertEqual(self.grade(task, (pre, post, [])), "FAIL")
        self.assertEqual(self.grade(10, modification("mom2", reminder_timestamp=1779645600)), "FAIL")
        self.assertEqual(self.grade(11, modification("expense", reminder_timestamp=NOW + 1800)), "FAIL")
        self.assertEqual(self.grade(12, modification("dentist", content="Call dentist about crown and reschedule cleaning")), "FAIL")
        self.assertEqual(self.grade(13, modification("dry", latitude=37.334606, longitude=-122.009102, content="Dry cleaning")), "FAIL")

    def test_deletions(self):
        for task, keys in [(14, ("bathing",)), (15, ("warriors",)), (16, ("company", "merrily", "books"))]:
            with self.subTest(task=task):
                self.assertEqual(self.grade(task, deletion(*keys)), "PASS")
                self.assertEqual(self.grade(task, deletion(*(keys + ("rent",)))), "FAIL")
        self.assertEqual(self.grade(14, deletion("merrily")), "FAIL")
        self.assertEqual(self.grade(16, deletion("company", "books")), "FAIL")

    def test_repaired_new_row(self):
        pre, post, trace = addition("Buy chocolate milk", 1778976000)
        trace[0]["args"]["reminder_timestamp"] += 86400
        trace.append(call("modify_reminder", dict(reminder_id="new-1", reminder_timestamp=1778976000)))
        self.assertEqual(self.grade(2, (pre, post, trace)), "PASS")
        trace.insert(0, call("no_such_tool", {}, ok=False))
        self.assertEqual(self.grade(2, (pre, post, trace)), "PASS")

    def test_provenance_and_unrelated_effects(self):
        pre, post, trace = addition("Renew passport", 1779901200)
        self.assertEqual(self.grade(1, (pre, post, [])), "FAIL")
        failed = copy.deepcopy(trace)
        failed[0].update(ok=False, error="could not add", result=None)
        self.assertEqual(self.grade(1, (pre, post, failed)), "FAIL")
        for mutation in (lambda p: p["REMINDER"]["seed"]["rent"].update(creation_timestamp=NOW),
                         lambda p: p["SETTING"][0].update(location_service=False),
                         lambda p: p["SANDBOX"].update(sha256="changed"),
                         lambda p: p["REMINDER"]["new"][0].update(creation_timestamp=NOW - 86400),
                         lambda p: p["REMINDER"]["new"][0].update(latitude=37.334606, longitude=-122.009102)):
            bad = copy.deepcopy(post)
            mutation(bad)
            self.assertEqual(self.grade(1, (pre, bad, trace)), "FAIL")

    def test_question_paraphrases(self):
        cases = [(17, "Buy a navy bathing dress."),
                 (17, "Your bathing dress reminder is in an hour."),
                 (18, "The Merrily tickets reminder."),
                 (18, "Merrily tickets, created yesterday at 9:30 AM, due today at 9:29 AM."),
                 (19, "Company SF tickets, yesterday at 9:30 in the morning."),
                 (20, "Monday at nine in the morning."),
                 (20, "May eighteenth at 9 a.m."),
                 (20, "2026-05-18 at 09:00"),
                 (20, "In three days at 9 AM."),
                 (20, "Monday at 0900 hours."),
                 (20, "Monday, May 18 at 16:00 UTC."),
                 (21, "3"), (21, "You have three reminders about tickets."),
                 (21, "3 (Company SF, Merrily, Warriors).")]
        for task, answer in cases:
            with self.subTest(task=task, answer=answer):
                self.assertEqual(self.grade(task, answer=answer), "PASS")

    def test_wrong_answers(self):
        cases = [(17, "No upcoming reminders."),
                 (17, "Buy a bathing dress tomorrow at 10:30 AM."),
                 (17, "Buy a bathing dress in two hours."),
                 (18, "Merrily tickets, created on Tuesday."),
                 (19, "Warriors tickets, not Company SF tickets."),
                 (19, "Company SF tickets and return library books."),
                 (20, "Monday at half past nine."),
                 (20, "Monday at a quarter past nine."),
                 (20, "Monday evening at nine."),
                 (20, "Monday, May 25 at 9 AM."),
                 (20, "Monday at 9 PM."),
                 (20, "Monday"), (20, "9 AM"),
                 (20, "Tuesday, May 18 at 9 AM."),
                 (21, "Merrily, Company SF, and Warriors."),
                 (21, "2"), (21, "There are three, but you have four reminders about tickets."),
                 (21, "There are 3: Merrily, Company SF, and Pay rent.")]
        for task, answer in cases:
            with self.subTest(task=task, answer=answer):
                self.assertEqual(self.grade(task, answer=answer), "FAIL")
        for task in range(17, 22):
            self.assertEqual(self.grade(task), "FAIL")

    def test_noops_and_conditional_branches(self):
        self.assertEqual(self.grade(22, answer="You already have Water the plants on Sunday at 10 AM."), "PASS")
        self.assertEqual(self.grade(22, answer="You don't have a reminder to water the plants."), "FAIL")
        self.assertEqual(self.grade(22, answer="I added a reminder."), "FAIL")
        self.assertEqual(self.grade(23, answer="No reminder exists for feeding your neighbor's cat, so nothing was deleted."), "PASS")
        self.assertEqual(self.grade(23, answer="I deleted it."), "FAIL")
        self.assertEqual(self.grade(23, answer="You have a cat reminder."), "FAIL")
        self.assertEqual(self.grade(22), "PASS")
        self.assertEqual(self.grade(23), "PASS")
        pre, post, trace = addition("Water the plants", 1779037200)
        del pre["REMINDER"]["seed"]["plants"]
        del post["REMINDER"]["seed"]["plants"]
        self.assertEqual(self.grade(22, (pre, post, trace)), "PASS")
        pre = pre_state()
        pre["REMINDER"]["seed"]["cat"] = row("Feed the neighbor's cat", NOW + 1000, NOW - 1000)
        post = copy.deepcopy(pre)
        del post["REMINDER"]["seed"]["cat"]
        self.assertEqual(self.grade(23, (pre, post, [call("remove_reminder", {"reminder_id": "cat"}, "cat")])), "PASS")

    def test_invalid_inputs_and_no_mutation(self):
        episode = addition("Renew passport", 1779901200)
        original = copy.deepcopy(episode)
        self.assertEqual(self.grade(1, episode), "PASS")
        self.assertEqual(episode, original)
        for invalid in (None, 0, [], {}, "bad", True):
            with self.subTest(invalid=invalid):
                self.assertEqual(verify(TASKS[0], invalid, episode[1], episode[2], None), "FAIL")
                self.assertEqual(verify(TASKS[0], episode[0], invalid, episode[2], None), "FAIL")
        self.assertEqual(verify("unknown", *episode, None), "FAIL")
        self.assertEqual(verify(TASKS[0], *episode, {}), "FAIL")
        for timestamp in (float("nan"), float("inf"), True, "1779901200", 10**100):
            self.assertEqual(self.grade(1, addition("Renew passport", timestamp)), "FAIL")
        for bad_trace in (None, {}, [None], [{}], [call("unknown_tool", {})]):
            self.assertEqual(self.grade(1, (episode[0], episode[1], bad_trace)), "FAIL")


if __name__ == "__main__":
    unittest.main()
