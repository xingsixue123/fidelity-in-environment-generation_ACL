import copy
import json
import unittest
from pathlib import Path

from env import Env
from verifier import verify


PRE_PATH = Path("<data>/state_000.json")


class EnvironmentTests(unittest.TestCase):
    def setUp(self):
        self.pre = json.loads(PRE_PATH.read_text())
        self.env = Env()
        self.env.reset("calendar/064")

    def test_successful_conditional_event(self):
        result = self.env.call("calendar.create_event", {
            "event_name": "catch-up", "participant_email": "amir.ali@atlas.com",
            "event_start": "2023-12-01 13:00:00", "duration": "30",
        })
        self.assertTrue(result["ok"])
        self.assertEqual(result["result"], "00000300")
        self.assertEqual(verify("calendar/064", self.pre, self.env.state(), [result], None), "PASS")

    def test_wrong_or_extra_outcomes_fail(self):
        self.assertEqual(verify("calendar/064", self.pre, self.pre, [], None), "FAIL")
        self.env.call("calendar.create_event", {
            "event_name": "catch-up", "participant_email": "amir.ali@atlas.com",
            "event_start": "2023-12-01 14:00:00", "duration": "30",
        })
        self.assertEqual(verify("calendar/064", self.pre, self.env.state(), [], None), "FAIL")
        self.env.call("calendar.delete_event", {"event_id": "00000000"})
        self.assertEqual(verify("calendar/064", self.pre, self.env.state(), [], None), "FAIL")

    def test_bad_calls_return_errors(self):
        calls = [("missing", {}), ("calendar.delete_event", {}), ("calendar.delete_event", {"event_id": "99999999"}),
                 ("calendar.create_event", {"event_name": "x", "participant_email": "x", "event_start": "bad", "duration": "30"}),
                 ("email.send_email", {"recipient": "x", "subject": "x", "body": 3})]
        for tool, args in calls:
            response = self.env.call(tool, args)
            self.assertFalse(response["ok"])
            self.assertIsNone(response["result"])
            self.assertIsInstance(response["error"], str)

    def test_state_is_a_deep_copy_and_reset_is_clean(self):
        state = self.env.state()
        state["calendar_events"]["seed"].clear()
        self.assertEqual(len(self.env.state()["calendar_events"]["seed"]), 300)
        self.env.call("email.send_email", {"recipient": "a@b", "subject": "s", "body": "b"})
        self.env.reset("calendar/064")
        self.assertEqual(self.env.state(), self.pre)

    def test_search_and_new_email_semantics(self):
        found = self.env.call("email.search_emails", {"query": "IT Systems Update Briefing"})
        self.assertTrue(found["ok"])
        self.assertEqual(found["result"][0]["email_id"], "00000412")
        self.assertTrue(self.env.call("email.reply_email", {"email_id": "00000001", "body": "Thanks"})["ok"])
        row = self.env.state()["emails"]["new"][0]
        self.assertEqual(row["sender/recipient"], "raj.patel@atlas.com")
        self.assertEqual(row["subject"], "Re: Update on IT Systems Update Briefing")
        self.assertEqual(row["sent_datetime"], "2023-11-30 00:00:00")

    def test_verifier_never_raises_on_malformed_input(self):
        for values in [("unknown", {}, {}, None, None), ("calendar/064", None, None, None, None),
                       ("calendar/064", self.pre, {"emails": []}, object(), object())]:
            self.assertEqual(verify(*values), "FAIL")


if __name__ == "__main__":
    unittest.main()
