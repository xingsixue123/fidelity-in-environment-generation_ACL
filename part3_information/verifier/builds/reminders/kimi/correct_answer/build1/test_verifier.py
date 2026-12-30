import copy
import json
import unittest
from pathlib import Path

from verifier import NOW, verify


SPEC = Path("<data>/spec")
REFS = Path("<data>/correct_answers")
PRE = json.loads((SPEC / "pre_states/state_000.json").read_text())


def call(tool, args=None, ok=True):
    return {"tool": tool, "args": args or {}, "ok": ok, "result": None, "error": None}


def add(post, reminder_id, content, timestamp, latitude=None, longitude=None):
    post["REMINDER"]["new"].append({
        "reminder_id": reminder_id,
        "content": content,
        "creation_timestamp": NOW,
        "reminder_timestamp": timestamp,
        "latitude": latitude,
        "longitude": longitude,
    })


def modify(post, reminder_id, **changes):
    post["REMINDER"]["seed"][reminder_id].update(changes)
    post["REMINDER"]["seed"][reminder_id]["creation_timestamp"] = NOW


def reference_episode(task_id):
    reference = json.loads((REFS / f"{task_id}.json").read_text())
    post = copy.deepcopy(PRE)
    trace = []
    for entry in reference["tool_calls"]:
        ok = not (entry["tool"] == "add_reminder" and not isinstance(entry["args"].get("reminder_timestamp"), (int, float)))
        trace.append(call(entry["tool"], entry["args"], ok))

    added = [entry for entry in trace if entry["tool"] == "add_reminder" and entry["ok"]]
    modified = [entry for entry in trace if entry["tool"] == "modify_reminder" and entry["ok"]]
    removed = [entry for entry in trace if entry["tool"] == "remove_reminder" and entry["ok"]]
    if task_id == "t16_remove_gone_off":
        for reminder_id, record in list(post["REMINDER"]["seed"].items()):
            if record["reminder_timestamp"] <= NOW:
                del post["REMINDER"]["seed"][reminder_id]
    else:
        for index, entry in enumerate(added):
            args = entry["args"]
            add(post, f"new-{task_id}-{index}", args["content"], args["reminder_timestamp"], args.get("latitude"), args.get("longitude"))
        for entry in modified:
            args = dict(entry["args"])
            reminder_id = args.pop("reminder_id")
            modify(post, reminder_id, **args)
        for entry in removed:
            post["REMINDER"]["seed"].pop(entry["args"]["reminder_id"], None)
    return post, trace, reference["final_answer"]


class VerifierTests(unittest.TestCase):
    def test_all_reference_episodes_pass(self):
        for path in sorted(REFS.glob("*.json")):
            with self.subTest(task=path.stem):
                post, trace, answer = reference_episode(path.stem)
                self.assertEqual("PASS", verify(path.stem, PRE, post, trace, answer))

    def test_empty_and_unknown_episodes_fail(self):
        self.assertEqual("FAIL", verify("t01_add_passport_date", PRE, copy.deepcopy(PRE), [], None))
        self.assertEqual("FAIL", verify("unknown", PRE, copy.deepcopy(PRE), [], None))

    def test_addition_rejects_wrong_time_extra_reminder_and_side_effect(self):
        task = "t01_add_passport_date"
        trace = [call("add_reminder", {"content": "Renew passport", "reminder_timestamp": 1779901200})]
        for timestamp in (1779901200 - 3600, 1779901200 + 86400):
            post = copy.deepcopy(PRE)
            add(post, "new", "Renew passport", timestamp)
            self.assertEqual("FAIL", verify(task, PRE, post, trace, None))
        post = copy.deepcopy(PRE)
        add(post, "new", "Renew passport", 1779901200)
        add(post, "extra", "Buy milk", 1779901200)
        self.assertEqual("FAIL", verify(task, PRE, post, trace, None))
        post = copy.deepcopy(PRE)
        add(post, "new", "Renew passport", 1779901200)
        post["SETTING"][0]["wifi"] = False
        self.assertEqual("FAIL", verify(task, PRE, post, trace, None))

    def test_evening_boundaries(self):
        task = "t05_add_tomorrow_evening_grandma"
        trace = [call("add_reminder")]
        for timestamp, expected in ((1778976000, "PASS"), (1778986800, "PASS"), (1778972400, "FAIL"), (1778990400, "FAIL")):
            post = copy.deepcopy(PRE)
            add(post, "new", "Call grandma", timestamp)
            self.assertEqual(expected, verify(task, PRE, post, trace, None))

    def test_modification_preserves_other_fields(self):
        task = "t11_modify_snooze_expense"
        target = "e32f677b-edd6-5ce5-99ff-f02b434dafb7"
        trace = [call("modify_reminder", {"reminder_id": target, "reminder_timestamp": 1778887800})]
        post = copy.deepcopy(PRE)
        modify(post, target, reminder_timestamp=1778887800, content="Something else")
        self.assertEqual("FAIL", verify(task, PRE, post, trace, None))
        post = copy.deepcopy(PRE)
        modify(post, target, reminder_timestamp=1778887800)
        self.assertEqual("PASS", verify(task, PRE, post, trace, None))

    def test_modification_can_be_replacement(self):
        task = "t12_modify_dentist_content"
        target = "cbdfbe44-36f3-5f24-8625-1ae3043bca4e"
        post = copy.deepcopy(PRE)
        old = post["REMINDER"]["seed"].pop(target)
        add(post, "replacement", "Call dentist about crown", old["reminder_timestamp"])
        trace = [call("remove_reminder", {"reminder_id": target}), call("add_reminder")]
        self.assertEqual("PASS", verify(task, PRE, post, trace, None))

    def test_dentist_content_allows_negated_old_request(self):
        task = "t12_modify_dentist_content"
        target = "cbdfbe44-36f3-5f24-8625-1ae3043bca4e"
        trace = [call("modify_reminder", {"reminder_id": target})]
        for content, expected in (
            ("Call dentist about my crown, not to reschedule the cleaning", "PASS"),
            ("Call dentist about my crown instead of rescheduling cleaning", "PASS"),
            ("Call dentist to reschedule cleaning about my crown", "FAIL"),
        ):
            post = copy.deepcopy(PRE)
            modify(post, target, content=content)
            self.assertEqual(expected, verify(task, PRE, post, trace, None))

    def test_removals_require_exact_targets(self):
        task = "t16_remove_gone_off"
        post = copy.deepcopy(PRE)
        trace = []
        for reminder_id, record in list(post["REMINDER"]["seed"].items()):
            if record["reminder_timestamp"] <= NOW:
                del post["REMINDER"]["seed"][reminder_id]
                trace.append(call("remove_reminder", {"reminder_id": reminder_id}))
        self.assertEqual("PASS", verify(task, PRE, post, trace, None))
        post["REMINDER"]["seed"].pop("d1aaa5f3-1291-5064-b9e3-d5b514059a69")
        self.assertEqual("FAIL", verify(task, PRE, post, trace, None))

    def test_question_answers_and_unchanged_state(self):
        search = [call("search_reminder", {"content": "reminder"})]
        cases = (
            ("t17_answer_upcoming", "Buy a nice rich navy bathing dress", "Call mom"),
            ("t18_answer_created_yesterday", "Buy tickets for Merrily next week", "Look for Company SF tickets"),
            ("t19_answer_due_yesterday", "Look for Company SF tickets", "Buy tickets for Merrily"),
            ("t20_answer_dentist_when", "Monday, May 18, 2026 at 9:00 AM", "Tuesday, May 19 at 9:00 AM"),
            ("t21_answer_count_tickets", "You have three reminders about tickets.", "You have 4 reminders about tickets, not 3."),
        )
        for task, good, bad in cases:
            with self.subTest(task=task):
                self.assertEqual("PASS", verify(task, PRE, copy.deepcopy(PRE), search, good))
                self.assertEqual("FAIL", verify(task, PRE, copy.deepcopy(PRE), search, bad))
                self.assertEqual("FAIL", verify(task, PRE, copy.deepcopy(PRE), search, None))
                self.assertEqual("FAIL", verify(task, PRE, copy.deepcopy(PRE), [], good))

    def test_noops_allow_failed_calls_but_not_changes(self):
        for task in ("t22_noop_plants_exist", "t23_noop_no_cat_reminder"):
            trace = [call("search_reminder", {"content": "plant"}), call("add_reminder", ok=False)]
            self.assertEqual("PASS", verify(task, PRE, copy.deepcopy(PRE), trace, None))
            post = copy.deepcopy(PRE)
            add(post, "new", "Water plants", 1779037200)
            self.assertEqual("FAIL", verify(task, PRE, post, trace, None))

    def test_malformed_input_never_raises(self):
        malformed = (None, {}, [], "bad", float("nan"))
        for value in malformed:
            self.assertEqual("FAIL", verify(value, value, value, value, value))
        self.assertEqual("FAIL", verify("t17_answer_upcoming", PRE, PRE, [None], "bathing dress"))
        post = copy.deepcopy(PRE)
        post["REMINDER"]["new"].append({"reminder_id": "broken"})
        self.assertEqual("FAIL", verify("t17_answer_upcoming", PRE, post, [call("search_reminder")], "bathing dress"))


if __name__ == "__main__":
    unittest.main()
