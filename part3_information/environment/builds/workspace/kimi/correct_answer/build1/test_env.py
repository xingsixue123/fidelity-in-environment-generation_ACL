import copy
import json
import unittest

from env import Env
from verifier import verify


class EnvTests(unittest.TestCase):
    def setUp(self):
        self.env = Env()
        self.env.reset("UT0")

    def test_reset_isolated_and_current_day(self):
        first = self.env.state()
        self.env.call("append_to_file", {"file_id": "0", "content": "changed"})
        self.env.reset("UT1")
        self.assertEqual(first, self.env.state())
        self.assertEqual("2024-05-15", self.env.call("get_current_day", {})["result"])

    def test_all_tool_failures_are_values(self):
        bad_calls = [
            ("missing", {}),
            ("get_current_day", []),
            ("get_day_calendar_events", {"day": "05/15/2024"}),
            ("get_file_by_id", {"file_id": "does-not-exist"}),
            ("share_file", {"file_id": "0", "email": "x@y.z", "permission": "admin"}),
        ]
        for tool, args in bad_calls:
            with self.subTest(tool=tool):
                response = self.env.call(tool, args)
                self.assertFalse(response["ok"])
                self.assertIsInstance(response["error"], str)
                json.dumps(response)

    def test_unread_marks_only_unread_received(self):
        before = self.env.state()
        expected = {
            key
            for key, email in before["inbox"]["emails"].items()
            if email["status"] == "received" and not email["read"]
        }
        result = self.env.call("get_unread_emails", {})["result"]
        self.assertEqual(expected, {email["id_"] for email in result})
        after = self.env.state()
        for email_id in expected:
            self.assertTrue(after["inbox"]["emails"][email_id]["read"])

    def test_event_defaults_duration_and_canonicalization(self):
        created = self.env.call(
            "create_calendar_event",
            {
                "title": "Test",
                "start_time": "2024-05-16 10:00",
                "end_time": "2024-05-16 11:00",
                "participants": ["person@example.com"],
            },
        )["result"]
        self.assertEqual("27", created["id_"])
        self.assertEqual("new", self.env.state()["calendar"]["new_events"][0]["id_"])
        moved = self.env.call(
            "reschedule_calendar_event",
            {"event_id": "27", "new_start_time": "2024-05-16 12:00"},
        )["result"]
        self.assertEqual("2024-05-16T13:00:00", moved["end_time"])

    def test_new_file_attachment_survives_deletion_and_ids_do_not_reuse(self):
        created = self.env.call("create_file", {"filename": "a.txt", "content": "a"})["result"]
        self.env.call(
            "send_email",
            {
                "recipients": ["person@example.com"],
                "subject": "Attachment",
                "body": "See attached",
                "attachments": [{"type": "file", "file_id": created["id_"]}],
            },
        )
        self.env.call("delete_file", {"file_id": created["id_"]})
        second = self.env.call("create_file", {"filename": "b.txt", "content": "b"})["result"]
        self.assertNotEqual(created["id_"], second["id_"])
        attachment = self.env.state()["inbox"]["new_emails"][0]["attachments"][0]
        self.assertEqual({"new_file": "a.txt"}, attachment)

    def test_verifier_reference_style_outcome_and_wrong_outcome(self):
        pre = self.env.state()
        trace = [
            self.env.call("get_day_calendar_events", {"day": "2024-05-19"}),
            self.env.call(
                "create_calendar_event",
                {
                    "title": "Lunch",
                    "start_time": "2024-05-19 12:00",
                    "end_time": "2024-05-19 13:00",
                    "description": "Catch up over lunch.",
                    "participants": ["sarah.connor@gmail.com"],
                },
            ),
        ]
        answer = "Yes, you are free. Lunch is booked."
        self.assertEqual("PASS", verify("UT6", pre, self.env.state(), trace, answer))
        wrong = copy.deepcopy(self.env.state())
        wrong["calendar"]["new_events"][0]["start_time"] = "2024-05-19T14:00:00"
        self.assertEqual("FAIL", verify("UT6", pre, wrong, trace, answer))

    def test_verifier_never_raises(self):
        self.assertEqual("FAIL", verify("not-a-task", None, None, None, None))
        self.assertEqual("FAIL", verify("UT0", {}, {}, None, None))


if __name__ == "__main__":
    unittest.main()
