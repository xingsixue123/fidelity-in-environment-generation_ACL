import copy
import json
import unittest
from pathlib import Path

import verifier


SPEC = Path("<data>/spec")


class VerifierTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pre = json.loads((SPEC / "pre_states/state_000.json").read_text())
        cls.tasks = json.loads((SPEC / "tasks.json").read_text())

    def post(self):
        return copy.deepcopy(self.pre)

    def check(self, task_id, post, expected="PASS"):
        self.assertEqual(expected, verifier.verify(task_id, self.pre, post, [], None))

    def test_delete_and_wrong_target(self):
        post = self.post()
        del post["calendar_events"]["seed"]["00000256"]
        self.check("calendar/001", post)
        post = self.post()
        del post["calendar_events"]["seed"]["00000100"]
        self.check("calendar/001", post, "FAIL")

    def test_case_variation_and_unrelated_edit(self):
        post = self.post()
        post["calendar_events"]["seed"]["00000185"]["event_name"] = "Feedback Discussion"
        self.check("calendar/016", post)
        post["calendar_events"]["seed"]["00000185"]["duration"] = "60"
        self.check("calendar/016", post, "FAIL")

    def test_event_creation_and_extra_record(self):
        post = self.post()
        event = {
            "event_id": "00000300",
            "event_name": "Catch-Up",
            "participant_email": "AMIR.ALI@ATLAS.COM",
            "event_start": "2023-12-01T13:00:00",
            "duration": "30",
        }
        post["calendar_events"]["new"].append(event)
        self.check("calendar/064", post)
        post["calendar_events"]["new"].append(dict(event, event_id="00000301"))
        self.check("calendar/064", post, "FAIL")

    def test_conditional_noop_rejects_side_effect(self):
        self.check("multi_domain/056", self.post())
        post = self.post()
        post["crm_data"]["seed"]["00000000"]["status"] = "Lead"
        self.check("multi_domain/056", post, "FAIL")

    def outgoing_email(self, **changes):
        email = {
            "email_id": "00000500",
            "inbox/outbox": "outbox",
            "sender/recipient": "dmitri.ivanov@atlas.com",
            "sent_datetime": "2023-11-30 00:00:00",
            "subject": "Update on Product Launch Analysis",
            "body": "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam",
        }
        email.update(changes)
        return email

    def test_send_requires_content_and_recipient(self):
        post = self.post()
        post["emails"]["new"].append(self.outgoing_email())
        self.check("email/028", post)
        post = self.post()
        post["emails"]["new"].append(self.outgoing_email(body="Different"))
        self.check("email/028", post, "FAIL")

    def test_reply_uses_source_sender(self):
        post = self.post()
        original = self.pre["emails"]["seed"]["00000001"]
        post["emails"]["new"].append(
            self.outgoing_email(
                **{
                    "sender/recipient": original["sender/recipient"],
                    "subject": "Re: " + original["subject"],
                    "body": "Thanks for the update - I will get back to you tomorrow.",
                }
            )
        )
        self.check("email/037", post)
        post["emails"]["new"][0]["sender/recipient"] = "yuki.tanaka@atlas.com"
        self.check("email/037", post, "FAIL")

    def test_manual_forward_preserves_source(self):
        original = self.pre["emails"]["seed"]["00000415"]
        post = self.post()
        post["emails"]["new"].append(
            self.outgoing_email(
                **{
                    "sender/recipient": "yuki.tanaka@atlas.com",
                    "subject": "FW: " + original["subject"],
                    "body": "Please review.\n\n" + original["body"],
                }
            )
        )
        self.check("email/056", post)
        post["emails"]["new"][0]["body"] = "Please review."
        self.check("email/056", post, "FAIL")

    def test_multidomain_requires_both_changes(self):
        post = self.post()
        post["project_tasks"]["new"].append(
            {
                "task_id": "00000300",
                "task_name": "Improve total visits",
                "assigned_to_email": "kofi.mensah@atlas.com",
                "list_name": "Backlog",
                "due_date": "2023-12-08",
                "board": "Front end",
            }
        )
        self.check("multi_domain/201", post, "FAIL")
        post["calendar_events"]["new"].append(
            {
                "event_id": "00000300",
                "event_name": "Discuss total visits",
                "participant_email": "kofi.mensah@atlas.com",
                "event_start": "2023-12-01 13:00:00",
                "duration": "30",
            }
        )
        self.check("multi_domain/201", post)

    def test_urgent_task_ignores_completed(self):
        post = self.post()
        post["project_tasks"]["seed"]["00000162"]["assigned_to_email"] = "olga.petrova@atlas.com"
        self.check("project_management/072", post)
        post = self.post()
        post["project_tasks"]["seed"]["00000103"]["assigned_to_email"] = "olga.petrova@atlas.com"
        self.check("project_management/072", post, "FAIL")

    def test_malformed_inputs_never_raise(self):
        self.assertEqual("FAIL", verifier.verify("unknown", self.pre, self.post(), [], None))
        self.assertEqual("FAIL", verifier.verify("calendar/001", None, self.post(), [], None))
        self.assertEqual("FAIL", verifier.verify("calendar/001", self.pre, None, [], None))
        self.assertEqual("FAIL", verifier.verify("calendar/001", self.pre, self.post(), None, None))
        self.assertEqual("FAIL", verifier.verify("calendar/001", self.pre, self.post(), [], 3))


if __name__ == "__main__":
    unittest.main()
