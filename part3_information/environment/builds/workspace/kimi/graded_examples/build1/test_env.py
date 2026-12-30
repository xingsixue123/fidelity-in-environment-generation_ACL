import copy
import json
import os
import tempfile
import unittest
from pathlib import Path

from env import Env, SCHEMAS
from verifier import verify


PRE = Path(os.environ.get(
    "EDRIFT_PRE_STATES",
    "<data>/pre_states",
)) / "state_000.json"


class EnvTests(unittest.TestCase):
    def setUp(self):
        self.env = Env()
        self.env.reset("UT0")
        self.initial = self.env.state()

    def test_reset_and_snapshot_are_independent(self):
        self.assertEqual(self.initial, json.loads(PRE.read_text()))
        snapshot = self.env.state()
        snapshot["calendar"]["current_day"] = "1900-01-01"
        self.assertEqual(self.env.state(), self.initial)

    def test_all_tools_are_implemented_and_safe_on_bad_input(self):
        self.assertEqual(len(SCHEMAS), 24)
        for tool in SCHEMAS:
            response = self.env.call(tool, {})
            self.assertIn(response["ok"], (True, False))
            json.dumps(response)
        self.assertFalse(self.env.call("no_such_tool", {})["ok"])
        self.assertFalse(self.env.call("list_files", None)["ok"])

    def test_email_read_search_delete(self):
        response = self.env.call("get_unread_emails", {})
        self.assertTrue(response["ok"])
        self.assertEqual(len(response["result"]), 6)
        self.assertTrue(all(item["read"] for item in response["result"]))
        self.assertEqual(self.env.call("get_unread_emails", {})["result"], [])
        self.assertTrue(self.env.call("delete_email", {"email_id": "28"})["ok"])
        self.assertIn("28", self.env.state()["inbox"]["trash"])
        self.assertFalse(self.env.call("delete_email", {"email_id": "28"})["ok"])

    def test_calendar_create_reschedule_cancel_and_participants(self):
        created = self.env.call("create_calendar_event", {
            "title": "Test", "start_time": "2024-05-19 12:00", "end_time": "2024-05-19 13:00",
            "participants": ["PERSON@EXAMPLE.COM"],
        })
        self.assertTrue(created["ok"])
        event_id = created["result"]["id_"]
        self.assertEqual(created["result"]["participants"][-1], self.initial["calendar"]["account_email"])
        self.assertEqual(self.env.state()["calendar"]["new_events"][0]["id_"], "new")
        self.assertNotIn("id_", self.env.state()["inbox"]["new_emails"][0])
        self.assertTrue(self.env.call("add_calendar_event_participants", {
            "event_id": event_id, "participants": ["other@example.com"],
        })["ok"])
        self.assertTrue(self.env.call("reschedule_calendar_event", {
            "event_id": event_id, "new_start_time": "2024-05-20 12:00",
        })["ok"])
        self.assertTrue(self.env.call("cancel_calendar_event", {"event_id": event_id})["ok"])
        self.assertFalse(any(
            event["id_"] == event_id
            for event in self.env.call("get_day_calendar_events", {"day": "2024-05-20"})["result"]
        ))

    def test_drive_create_append_share_attach_and_delete(self):
        created = self.env.call("create_file", {"filename": "x.txt", "content": "a"})
        self.assertTrue(created["ok"])
        file_id = created["result"]["id_"]
        self.assertEqual(self.env.call("append_to_file", {"file_id": file_id, "content": "b"})["result"]["size"], 2)
        self.assertTrue(self.env.call("share_file", {"file_id": file_id, "email": "a@b.com", "permission": "r"})["ok"])
        self.assertTrue(self.env.call("send_email", {
            "recipients": ["a@b.com"], "subject": "s", "body": "b",
            "attachments": [{"type": "file", "file_id": file_id}],
        })["ok"])
        new_emails = self.env.state()["inbox"]["new_emails"]
        attachment = next(email for email in new_emails if email["subject"] == "s")["attachments"][0]
        self.assertEqual(attachment, {"new_file": "x.txt"})
        self.assertTrue(self.env.call("delete_file", {"file_id": file_id})["ok"])
        self.assertFalse(self.env.call("get_file_by_id", {"file_id": file_id})["ok"])

    def test_schema_and_time_validation(self):
        bad_calls = [
            ("create_file", {"filename": "x", "content": None}),
            ("share_file", {"file_id": "0", "email": "a@b.com", "permission": "admin"}),
            ("create_calendar_event", {"title": "x", "start_time": "2024/05/19 12:00", "end_time": "2024-05-19 13:00"}),
            ("create_calendar_event", {"title": "x", "start_time": "2024-05-19 13:00", "end_time": "2024-05-19 12:00"}),
            ("get_day_calendar_events", {"day": "2024-5-19"}),
        ]
        for tool, args in bad_calls:
            self.assertFalse(self.env.call(tool, args)["ok"])


class VerifierTests(unittest.TestCase):
    def test_examples(self):
        examples = PRE.parent.parent / "graded_examples.jsonl"
        if not examples.exists():
            self.skipTest("graded examples are unavailable")
        with examples.open() as handle:
            for line in handle:
                example = json.loads(line)
                with self.subTest(example=example["example_id"]):
                    self.assertEqual(
                        verify(example["task_id"], example["pre"], example["post"], example["trace"], example["answer"]),
                        example["reference_verdict"],
                    )

    def test_never_raises_on_malformed_episode(self):
        for values in (None, {}, [], "bad", 1):
            self.assertEqual(verify(values, values, values, values, values), "FAIL")

    def test_unrelated_write_invalidates_correct_answer(self):
        pre = json.loads(PRE.read_text())
        post = copy.deepcopy(pre)
        post["cloud_drive"]["new_files"].append({"filename": "x", "content": "y"})
        answer = "gourmet restaurant"
        trace = [{"tool": "search_calendar_events", "args": {}, "ok": True, "result": pre["calendar"]["events"]["11"], "error": None}]
        self.assertEqual(verify("UT3", pre, post, trace, answer), "FAIL")


if __name__ == "__main__":
    unittest.main()
