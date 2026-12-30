import copy
import unittest

from verifier import verify


def blank_state():
    return {
        "analytics_data": {"rows": 0, "sha256": "x"},
        "calendar_events": {"columns": [], "seed": {}, "new": []},
        "crm_data": {"columns": [], "seed": {}, "new": []},
        "directory_emails": {"rows": 0, "sha256": "x"},
        "emails": {"columns": [], "seed": {}, "new": []},
        "plots_data": {"columns": ["file_path"], "file_paths": []},
        "project_tasks": {"columns": [], "seed": {}, "new": []},
    }


def call(tool, args):
    return {"tool": tool, "args": args, "ok": True, "result": None, "error": None}


class VerifierTests(unittest.TestCase):
    def test_calendar_delete_requires_matching_trace(self):
        pre = blank_state()
        pre["calendar_events"]["seed"]["00000001"] = {
            "event_id": "00000001", "event_name": "First", "participant_email": "nia.johnson@atlas.com",
            "event_start": "2023-12-13 09:00:00", "duration": "30",
        }
        post = copy.deepcopy(pre)
        del post["calendar_events"]["seed"]["00000001"]
        deletion = call("calendar.delete_event", {"event_id": "00000001"})
        self.assertEqual(verify("calendar/001", pre, post, [deletion], None), "PASS")
        self.assertEqual(verify("calendar/001", pre, post, [], None), "FAIL")
        self.assertEqual(verify("calendar/001", pre, pre, [deletion], None), "FAIL")

    def test_earliest_free_slot_and_duplicate_creation(self):
        pre = blank_state()
        event = _new = {
            "event_name": "catch-up", "participant_email": "AMIR.ALI@ATLAS.COM",
            "event_start": "2023-12-01 09:00:00", "duration": "30",
        }
        post = copy.deepcopy(pre)
        post["calendar_events"]["new"].append(copy.deepcopy(_new))
        creation = call("calendar.create_event", event)
        self.assertEqual(verify("calendar/064", pre, post, [creation], None), "PASS")
        post["calendar_events"]["new"].append(copy.deepcopy(_new))
        self.assertEqual(verify("calendar/064", pre, post, [creation, creation], None), "FAIL")

    def test_noop_allows_idempotent_update_but_not_create_delete_cycle(self):
        pre = blank_state()
        pre["project_tasks"]["seed"]["1"] = {
            "task_id": "1", "task_name": "Done", "assigned_to_email": "nia.johnson@atlas.com",
            "list_name": "Completed", "due_date": "2023-11-30", "board": "Front end",
        }
        noop = call("project_management.update_task", {"task_id": "1", "field": "list_name", "new_value": "Completed"})
        self.assertEqual(verify("calendar/078", pre, copy.deepcopy(pre), [noop], None), "PASS")
        cycle = [
            call("calendar.create_event", {"event_name": "Extra"}),
            call("calendar.delete_event", {"event_id": "300"}),
        ]
        self.assertEqual(verify("calendar/078", pre, copy.deepcopy(pre), cycle, None), "FAIL")

    def test_send_email_exact_content_and_single_message(self):
        pre = blank_state()
        args = {
            "recipient": "DMITRI.IVANOV@ATLAS.COM", "subject": " Update on Product Launch Analysis\n",
            "body": "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam",
        }
        message = {
            "inbox/outbox": "outbox", "sender/recipient": args["recipient"], "subject": args["subject"],
            "sent_datetime": {"$type": "Timestamp", "value": "2023-11-30 00:00:00"}, "body": args["body"],
        }
        post = copy.deepcopy(pre)
        post["emails"]["new"].append(message)
        send = call("email.send_email", args)
        self.assertEqual(verify("email/028", pre, post, [send], None), "PASS")
        post["emails"]["new"][0]["body"] = args["body"].upper()
        self.assertEqual(verify("email/028", pre, post, [send], None), "FAIL")

    def test_forward_allows_note_but_not_unrelated_quoted_email(self):
        pre = blank_state()
        source = {
            "email_id": "429", "inbox/outbox": "inbox", "sender/recipient": "akira.sato@atlas.com",
            "subject": "Update on Creative Thinking Workshop", "sent_datetime": "2023-11-27 11:09:24",
            "body": "Original body",
        }
        pre["emails"]["seed"]["429"] = source
        post = copy.deepcopy(pre)
        message = {
            "inbox/outbox": "outbox", "sender/recipient": "anaya.patel@atlas.com",
            "subject": "Fwd: Update on Creative Thinking Workshop",
            "sent_datetime": "2023-11-30 00:00:00", "body": "FYI\n---------- Forwarded message ----------\nOriginal body",
        }
        post["emails"]["new"].append(message)
        send = call("email.send_email", {})
        self.assertEqual(verify("email/068", pre, post, [send], None), "PASS")
        message["body"] = "> Unrelated quoted email\n\nOriginal body"
        self.assertEqual(verify("email/068", pre, post, [send], None), "FAIL")

    def test_timestamp_format_and_plot_side_effect(self):
        pre = blank_state()
        event = {
            "event_name": "Discuss engaged users", "participant_email": "nadia.moreau@atlas.com",
            "event_start": "2023-12-01T09:00:00", "duration": "30",
        }
        post = copy.deepcopy(pre)
        post["calendar_events"]["new"].append(event)
        creation = call("calendar.create_event", event)
        self.assertEqual(verify("multi_domain/109", pre, post, [creation], None), "FAIL")
        event["event_start"] = "2023-12-01 09:00:00"
        post["plots_data"]["file_paths"].append("plots/unrequested.png")
        plot = call("analytics.create_plot", {})
        self.assertEqual(verify("multi_domain/109", pre, post, [creation, plot], None), "FAIL")

    def test_malformed_inputs_fail_without_raising(self):
        malformed = [
            (None, None, None, None, None),
            ("unknown", {}, {}, [], None),
            ("calendar/001", {}, {}, [], None),
            ("calendar/001", blank_state(), None, [], None),
            ("calendar/001", blank_state(), blank_state(), [None], None),
            ("calendar/001", blank_state(), blank_state(), [], 123),
        ]
        for arguments in malformed:
            with self.subTest(arguments=arguments):
                self.assertEqual(verify(*arguments), "FAIL")


if __name__ == "__main__":
    unittest.main()
