import copy
import json
import pathlib
import tempfile
import unittest
from unittest import mock

from env import Env
from verifier import verify


SPEC = pathlib.Path("<data>/spec")


class EnvironmentTests(unittest.TestCase):
    def setUp(self):
        self.env = Env()
        self.env.reset("t01_add_passport_date")

    def test_reset_is_deeply_independent(self):
        first = self.env.state()
        first["REMINDER"]["seed"].clear()
        self.assertEqual(len(self.env.state()["REMINDER"]["seed"]), 13)
        self.env.reset("t01_add_passport_date")
        self.assertEqual(len(self.env.state()["REMINDER"]["seed"]), 13)

    def test_new_reminder_lifecycle(self):
        added = self.env.call("add_reminder", {"content": "Test", "reminder_timestamp": 1779901200})
        self.assertTrue(added["ok"])
        rid = added["result"]
        found = self.env.call("search_reminder", {"reminder_id": rid})
        self.assertEqual(found["result"][0]["content"], "Test")
        changed = self.env.call("modify_reminder", {"reminder_id": rid, "content": "Changed", "latitude": None})
        self.assertTrue(changed["ok"])
        self.assertTrue(self.env.call("remove_reminder", {"reminder_id": rid})["ok"])
        self.assertFalse(self.env.call("remove_reminder", {"reminder_id": rid})["ok"])

    def test_bad_calls_never_raise(self):
        calls = [
            ("unknown", {}),
            ("add_reminder", {}),
            ("add_reminder", {"content": "x", "reminder_timestamp": True}),
            ("add_reminder", {"content": "x", "reminder_timestamp": 1, "extra": 2}),
            ("modify_reminder", {"reminder_id": "missing"}),
            ("search_reminder", {}),
            ("timestamp_to_datetime_info", {"timestamp": float("nan")}),
            ("datetime_info_to_timestamp", {"year": 2026, "month": 2, "day": 30, "hour": 0, "minute": 0, "second": 0}),
            ("shift_timestamp", {"timestamp": 10, "days": 1.5}),
        ]
        for tool, args in calls:
            with self.subTest(tool=tool, args=args):
                result = self.env.call(tool, args)
                self.assertFalse(result["ok"])
                self.assertIsNone(result["result"])
                self.assertIsInstance(result["error"], str)

    def test_determinism(self):
        other = Env()
        other.reset("t01_add_passport_date")
        for env in (self.env, other):
            env.call("add_reminder", {"content": "A", "reminder_timestamp": 1779901200})
            env.call("add_reminder", {"content": "B", "reminder_timestamp": 1779901200})
        self.assertEqual(self.env.state(), other.state())

    def test_custom_pre_state_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            pre_states = root / "arbitrary-pre-state-name"
            pre_states.mkdir()
            state = self.env.state()
            state["SETTING"][0]["location_service"] = False
            (pre_states / "custom.json").write_text(json.dumps(state))
            (root / "pre_state_index.json").write_text(json.dumps({"t01_add_passport_date": "pre_states/custom.json"}))
            with mock.patch.dict("os.environ", {"EDRIFT_PRE_STATES": str(pre_states)}):
                self.env.reset("t01_add_passport_date")
            result = self.env.call("get_current_location", {})
            self.assertFalse(result["ok"])
            self.assertIn("PermissionError", result["error"])


class VerifierTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.examples = [json.loads(line) for line in (SPEC / "graded_examples.jsonl").read_text().splitlines()]

    def test_all_reference_verdicts(self):
        for example in self.examples:
            with self.subTest(example=example["example_id"]):
                actual = verify(example["task_id"], example["pre"], example["post"], example["trace"], example["answer"])
                self.assertEqual(actual, example["reference_verdict"])

    def test_malformed_inputs_fail_closed(self):
        for args in [
            (None, None, None, None, None),
            ("t17_answer_upcoming", {}, {}, [], None),
            ("t01_add_passport_date", {}, {}, {}, None),
            ("not-a-task", {}, {}, [], None),
        ]:
            self.assertEqual(verify(*args), "FAIL")

    def test_add_remove_add_replay(self):
        example = self.examples[3]
        self.assertEqual(verify(example["task_id"], example["pre"], example["post"], example["trace"], None), "PASS")

    def test_state_mutation_without_matching_trace_fails(self):
        example = self.examples[0]
        trace = copy.deepcopy(example["trace"])
        trace[-1]["ok"] = False
        self.assertEqual(verify(example["task_id"], example["pre"], example["post"], trace, None), "FAIL")

    def test_forged_modification_trace_fails(self):
        example = self.examples[27]
        trace = copy.deepcopy(example["trace"])
        trace[-1]["args"]["reminder_timestamp"] = example["pre"]["REMINDER"]["seed"]["fc00981c-b277-521a-87b8-99f7e61894f0"]["reminder_timestamp"]
        self.assertEqual(verify(example["task_id"], example["pre"], example["post"], trace, None), "FAIL")

    def test_split_location_updates_are_accepted(self):
        example = self.examples[36]
        trace = [example["trace"][0], example["trace"][1]]
        for field in ("latitude", "longitude"):
            value = example["post"]["REMINDER"]["seed"]["5c43aa33-07a9-5554-a147-c446d7330c7a"][field]
            trace.append({"tool": "modify_reminder", "args": {"reminder_id": "5c43aa33-07a9-5554-a147-c446d7330c7a", field: value}, "ok": True, "result": None, "error": None})
        self.assertEqual(verify(example["task_id"], example["pre"], example["post"], trace, None), "PASS")

    def test_reasonable_answer_paraphrases(self):
        cases = [
            (48, "Buy a navy bathing suit today at 10:30 AM."),
            (51, "Merrily — created Thursday at 9:30 AM."),
            (54, "Look for Company SF tickets, due Thursday at 9:30 AM."),
            (57, "May 18, 2026 at 9:00 AM."),
            (60, "You have three ticket reminders."),
            (63, "The plant reminder already exists; no new reminder was created."),
            (66, "There isn't a cat reminder, so nothing was removed."),
            (66, "No cat reminder was found."),
            (66, "No such reminder exists, so nothing was deleted."),
        ]
        for index, answer in cases:
            example = self.examples[index]
            with self.subTest(task=example["task_id"], answer=answer):
                self.assertEqual(verify(example["task_id"], example["pre"], example["post"], example["trace"], answer), "PASS")

    def test_contradictory_answers_fail(self):
        cases = [
            (48, "Your swimsuit is due tomorrow at 10:30 AM."),
            (54, "Company SF tickets were due Friday at 9:30 AM."),
            (57, "Monday at 9:00 PM."),
            (57, "Monday at 10:09 AM."),
            (57, "Monday at nine thirty."),
            (63, "I added the plant reminder."),
            (66, "I deleted the cat reminder."),
        ]
        for index, answer in cases:
            example = self.examples[index]
            with self.subTest(task=example["task_id"], answer=answer):
                self.assertEqual(verify(example["task_id"], example["pre"], example["post"], example["trace"], answer), "FAIL")


if __name__ == "__main__":
    unittest.main()
