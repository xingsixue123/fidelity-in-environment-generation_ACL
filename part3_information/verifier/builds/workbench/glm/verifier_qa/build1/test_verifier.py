import copy
import json
import unittest

import verifier
from verifier import PERSON_EMAIL, SENT_DATETIME, verify


PRE = {
    "analytics_data": {"rows": 0, "sha256": "0"},
    "calendar_events": {
        "columns": ["event_id", "event_name", "participant_email", "event_start", "duration"],
        "seed": {
            "00000001": {
                "event_id": "00000001",
                "event_name": "old",
                "participant_email": "x@atlas.com",
                "event_start": "2023-12-08 10:00:00",
                "duration": "30",
            }
        },
        "new": [],
    },
    "crm_data": {
        "columns": ["customer_id", "customer_name", "status"],
        "seed": {"00000001": {"customer_id": "00000001", "customer_name": "x", "status": "Lead"}},
        "new": [],
    },
    "directory_emails": {"rows": 0, "sha256": "0"},
    "emails": {
        "columns": ["email_id", "inbox/outbox", "sender/recipient", "subject", "sent_datetime", "body"],
        "seed": {
            "00000001": {
                "email_id": "00000001",
                "inbox/outbox": "inbox",
                "sender/recipient": "raj.patel@atlas.com",
                "subject": "Update on IT Systems Update Briefing",
                "sent_datetime": "2023-11-06 13:10:35",
                "body": "old",
            }
        },
        "new": [],
    },
    "plots_data": {"columns": ["file_path"], "file_paths": []},
    "project_tasks": {
        "columns": ["task_id", "task_name", "assigned_to_email", "list_name", "due_date", "board"],
        "seed": {"00000001": {"task_id": "00000001", "task_name": "old", "assigned_to_email": "x@atlas.com", "list_name": "In Progress", "due_date": "2023-12-01", "board": "Front end"}},
        "new": [],
    },
}


def forwarded_row(source_id, recipient, subject="FW: Update on IT Systems Update Briefing", body="old"):
    source = PRE["emails"]["seed"][source_id]
    return {
        "inbox/outbox": "outbox",
        "sender/recipient": recipient,
        "subject": subject or source["subject"],
        "sent_datetime": SENT_DATETIME,
        "body": body,
    }


class VerifierTests(unittest.TestCase):
    def test_malformed_input_fails(self):
        self.assertEqual(verify("calendar/001", {}, {}, [], None), "FAIL")
        self.assertEqual(verify("calendar/001", PRE, None, [], None), "FAIL")
        self.assertEqual(verify("not-a-task", PRE, PRE, [], None), "FAIL")

    def test_update_and_exact_frame(self):
        post = copy.deepcopy(PRE)
        post["calendar_events"]["seed"]["00000001"]["event_name"] = "feedback discussion"
        self.assertEqual(verify("calendar/016", PRE, post, [], None), "FAIL")
        post["calendar_events"]["seed"]["00000001"]["event_name"] = "unrelated"
        self.assertEqual(verify("calendar/016", PRE, post, [], None), "FAIL")

    def test_calendar_create(self):
        post = copy.deepcopy(PRE)
        post["calendar_events"]["new"].append(
            {"event_name": "catch-up", "participant_email": PERSON_EMAIL["amir"], "event_start": "2023-12-01 12:00:00", "duration": "30"}
        )
        trace = [{"tool": "calendar.create_event", "args": {}, "ok": True, "result": "00000002", "error": None}]
        self.assertEqual(verify("calendar/064", PRE, post, trace, None), "PASS")
        self.assertEqual(verify("calendar/069", PRE, post, trace, None), "FAIL")

    def test_reply(self):
        post = copy.deepcopy(PRE)
        post["emails"]["new"].append(
            {
                "inbox/outbox": "outbox",
                "sender/recipient": PERSON_EMAIL["raj"],
                "subject": "RE: Update on IT Systems Update Briefing",
                "sent_datetime": SENT_DATETIME,
                "body": "Thanks for the update - I will get back to you tomorrow.",
            }
        )
        trace = [{"tool": "email.reply_email", "args": {"email_id": "00000001"}, "ok": True, "result": "00000002", "error": None}]
        self.assertEqual(verify("email/037", PRE, post, trace, None), "PASS")
        self.assertEqual(verify("email/049", PRE, post, trace, None), "FAIL")

    def test_forward(self):
        post = copy.deepcopy(PRE)
        post["emails"]["new"].append(forwarded_row("00000001", PERSON_EMAIL["raj"]))
        trace = [{"tool": "email.forward_email", "args": {"email_id": "00000001"}, "ok": True, "result": "00000002", "error": None}]
        self.assertEqual(verify("email/049", PRE, post, trace, None), "FAIL")

    def test_sent_email_delete_fails(self):
        post = copy.deepcopy(PRE)
        post["emails"]["new"].append(forwarded_row("00000001", PERSON_EMAIL["raj"]))
        trace = [
            {"tool": "email.forward_email", "args": {"email_id": "00000001"}, "ok": True, "result": "00000002", "error": None},
            {"tool": "email.delete_email", "args": {"email_id": "00000002"}, "ok": True, "result": "deleted", "error": None},
        ]
        self.assertEqual(verify("email/049", PRE, post, trace, None), "FAIL")

    def test_due_variant_is_allowed(self):
        for due_date in ("2023-12-01", "2023-12-08"):
            post = copy.deepcopy(PRE)
            post["project_tasks"]["new"].append(
                {
                    "task_name": "Improve average session duration",
                    "assigned_to_email": PERSON_EMAIL["nadia"],
                    "list_name": "Backlog",
                    "due_date": due_date,
                    "board": "Front end",
                }
            )
            self.assertEqual(verify("multi_domain/120", PRE, post, [], None), "PASS")


if __name__ == "__main__":
    unittest.main()
