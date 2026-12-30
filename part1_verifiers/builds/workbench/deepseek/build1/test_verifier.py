"""Small hand-made episodes for the verifier (not used at grading time)."""

import copy
import unittest

from verifier import verify


def empty_state():
    return {
        "calendar_events": {"columns": ["event_id", "event_name", "participant_email",
                                        "event_start", "duration"],
                            "seed": {}, "new": []},
        "crm_data": {"columns": ["customer_id", "assigned_to_email", "customer_name",
                                 "customer_email", "customer_phone", "last_contact_date",
                                 "product_interest", "status", "follow_up_by", "notes"],
                     "seed": {}, "new": []},
        "emails": {"columns": ["email_id", "inbox/outbox", "sender/recipient", "subject",
                               "sent_datetime", "body"],
                   "seed": {}, "new": []},
        "project_tasks": {"columns": ["task_id", "task_name", "assigned_to_email",
                                      "list_name", "due_date", "board"],
                          "seed": {}, "new": []},
    }


class VerifierTests(unittest.TestCase):
    def test_calendar_first_event_on_day_is_deleted(self):
        pre = empty_state()
        pre["calendar_events"]["seed"] = {
            "00000001": {"event_id": "00000001", "event_name": "later",
                         "participant_email": "a@atlas.com",
                         "event_start": "2023-12-13 11:00:00", "duration": "30"},
            "00000002": {"event_id": "00000002", "event_name": "first",
                         "participant_email": "b@atlas.com",
                         "event_start": "2023-12-13 09:00:00", "duration": "60"},
        }
        post = copy.deepcopy(pre)
        del post["calendar_events"]["seed"]["00000002"]
        self.assertEqual(verify("calendar/001", pre, post, [], None), "PASS")
        wrong = copy.deepcopy(pre)
        del wrong["calendar_events"]["seed"]["00000001"]
        self.assertEqual(verify("calendar/001", pre, wrong, [], None), "FAIL")

    def test_crm_status(self):
        pre = empty_state()
        pre["crm_data"]["seed"] = {
            "00000107": {"customer_id": "00000107", "assigned_to_email": "x@atlas.com",
                         "customer_name": "Quinn Harris", "customer_email": "q@x",
                         "customer_phone": None, "last_contact_date": "2023-11-01",
                         "product_interest": "Consulting", "status": "Proposal",
                         "follow_up_by": None, "notes": None},
        }
        post = copy.deepcopy(pre)
        post["crm_data"]["seed"]["00000107"]["status"] = "Won"
        self.assertEqual(verify("customer_relationship_manager/004", pre, post, [], None), "PASS")
        bad = copy.deepcopy(pre)
        bad["crm_data"]["seed"]["00000107"]["status"] = "Lost"
        self.assertEqual(verify("customer_relationship_manager/004", pre, bad, [], None), "FAIL")

    def test_email_send(self):
        pre = empty_state()
        pre["calendar_events"]["seed"]["00009999"] = {
            "event_id": "00009999", "event_name": "directory",
            "participant_email": "dmitri.ivanov@atlas.com",
            "event_start": "2023-09-01 09:00:00", "duration": "30",
        }
        post = copy.deepcopy(pre)
        body = ("Hey dmitri,\n\nI have some ideas for the process review that I'd like "
                "to run by you. When are you free?\n\nThanks,\n\nSam")
        post["emails"]["new"].append({
            "email_id": "00000500", "inbox/outbox": "outbox",
            "sender/recipient": "dmitri.ivanov@atlas.com",
            "subject": "Update on Product Launch Analysis",
            "sent_datetime": "2023-11-30 00:00:00", "body": body,
        })
        self.assertEqual(verify("email/028", pre, post, [], None), "PASS")
        post["emails"]["new"][0]["body"] = "wrong"
        self.assertEqual(verify("email/028", pre, post, [], None), "FAIL")

    def test_project_create(self):
        pre = empty_state()
        pre["calendar_events"]["seed"]["00009999"] = {
            "event_id": "00009999", "event_name": "directory",
            "participant_email": "jinsoo.kim@atlas.com",
            "event_start": "2023-09-01 09:00:00", "duration": "30",
        }
        post = copy.deepcopy(pre)
        post["project_tasks"]["new"].append({
            "task_id": "00000300", "task_name": "Create wireframe for dashboard",
            "assigned_to_email": "jinsoo.kim@atlas.com", "list_name": "Backlog",
            "due_date": "2023-12-04", "board": "Front end",
        })
        self.assertEqual(verify("project_management/012", pre, post, [], None), "PASS")

    def test_malformed_input_never_raises(self):
        self.assertEqual(verify("calendar/001", None, None, None, None), "FAIL")
        self.assertEqual(verify("no/such/task", {}, {}, [], ""), "FAIL")


if __name__ == "__main__":
    unittest.main()
