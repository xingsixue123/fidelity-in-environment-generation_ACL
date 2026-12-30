import copy
import json
import unittest
from pathlib import Path

from verifier import TIMESTAMP, verify


SPEC = Path("<data>/spec")


def load_pre():
    return json.loads((SPEC / "pre_states/state_000.json").read_text())


def add_row(post, table, row):
    post[table]["new"].append(row)


def event(name, email, start="2023-12-01 13:00:00", duration="30"):
    return {"event_name": name, "participant_email": email, "event_start": start, "duration": duration}


def outgoing(recipient, subject, body):
    return {
        "inbox/outbox": "outbox", "sender/recipient": recipient,
        "subject": subject, "sent_datetime": dict(TIMESTAMP), "body": body,
    }


class VerifierTests(unittest.TestCase):
    def setUp(self):
        self.pre = load_pre()
        self.post = copy.deepcopy(self.pre)

    def test_calendar_delete_and_exact_frame(self):
        del self.post["calendar_events"]["seed"]["00000256"]
        trace = [{"tool": "calendar.delete_event", "args": {"event_id": "00000256"}, "ok": True}]
        self.assertEqual(verify("calendar/001", self.pre, self.post, trace, None), "PASS")
        add_row(self.post, "calendar_events", event("extra", "amir.ali@atlas.com"))
        self.assertEqual(verify("calendar/001", self.pre, self.post, trace, None), "FAIL")

    def test_update_in_place_not_recreated(self):
        row = self.post["calendar_events"]["seed"]["00000185"]
        row["event_name"] = "Feedback Discussion"
        self.assertEqual(verify("calendar/016", self.pre, self.post, [], ""), "PASS")
        trace = [{"tool": "calendar.delete_event", "args": {"event_id": "00000185"}, "ok": True}]
        self.assertEqual(verify("calendar/016", self.pre, self.post, trace, ""), "FAIL")

    def test_first_free_event_and_duplicate(self):
        add_row(self.post, "calendar_events", event("catch-up", "amir.ali@atlas.com"))
        self.assertEqual(verify("calendar/064", self.pre, self.post, [], None), "PASS")
        add_row(self.post, "calendar_events", event("catch-up", "amir.ali@atlas.com"))
        self.assertEqual(verify("calendar/064", self.pre, self.post, [], None), "FAIL")

    def test_duplicate_created_event_may_be_deleted(self):
        self.assertEqual(verify("calendar/060", self.pre, self.post, [], None), "PASS")
        trace = [
            {"tool": "calendar.create_event", "args": {}, "ok": True},
            {"tool": "calendar.delete_event", "args": {"event_id": "00000300"}, "ok": True},
        ]
        self.assertEqual(verify("calendar/060", self.pre, self.post, trace, None), "PASS")

    def test_dictated_email_and_line_breaks(self):
        body = "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam"
        row = outgoing("dmitri.ivanov@atlas.com", "Update on Product Launch Analysis", body)
        add_row(self.post, "emails", row)
        trace = [{"tool": "email.send_email", "args": {}, "ok": True}]
        self.assertEqual(verify("email/028", self.pre, self.post, trace, None), "PASS")
        row["body"] = body.replace("\n\n", "\n")
        self.assertEqual(verify("email/028", self.pre, self.post, trace, None), "FAIL")

    def test_latest_same_day_reply(self):
        source = self.pre["emails"]["seed"]["00000188"]
        add_row(self.post, "emails", outgoing("amir.ali@atlas.com", "Re: " + source["subject"], "Got it, thank you!"))
        trace = [{"tool": "email.reply_email", "args": {}, "ok": True}]
        self.assertEqual(verify("email/086", self.pre, self.post, trace, None), "PASS")

    def test_forward_requires_one_per_recipient(self):
        source = self.pre["emails"]["seed"]["00000412"]
        for recipient in ("dmitri.ivanov@atlas.com", "yuki.tanaka@atlas.com"):
            add_row(self.post, "emails", outgoing(recipient, "FW: " + source["subject"], source["body"]))
        trace = [{"tool": "email.forward_email", "args": {}, "ok": True} for _ in range(2)]
        self.assertEqual(verify("email/072", self.pre, self.post, trace, None), "PASS")
        self.post["emails"]["new"].pop()
        trace.pop()
        self.assertEqual(verify("email/072", self.pre, self.post, trace, None), "FAIL")

    def test_extra_sent_then_deleted_email_fails(self):
        trace = [{"tool": "email.send_email", "args": {}, "ok": True},
                 {"tool": "email.delete_email", "args": {"email_id": "00000500"}, "ok": True}]
        self.assertEqual(verify("calendar/060", self.pre, self.post, trace, None), "FAIL")

    def test_crm_only_leads_and_noop(self):
        self.assertEqual(verify("customer_relationship_manager/042", self.pre, self.post, [], None), "PASS")
        row = self.post["crm_data"]["seed"]["00000000"]
        row["assigned_to_email"] = "lena.schmidt@atlas.com"
        self.assertEqual(verify("customer_relationship_manager/042", self.pre, self.post, [], None), "FAIL")

    def test_due_same_day_is_not_overdue(self):
        self.assertEqual(verify("multi_domain/089", self.pre, self.post, [], None), "PASS")
        add_row(self.post, "calendar_events", event("Catch up on overdue tasks", "carlos.rodriguez@atlas.com"))
        self.assertEqual(verify("multi_domain/089", self.pre, self.post, [], None), "FAIL")

    def test_next_friday_either_date(self):
        for due in ("2023-12-01", "2023-12-08"):
            post = copy.deepcopy(self.pre)
            add_row(post, "project_tasks", {
                "task_name": "Improve total visits", "assigned_to_email": "kofi.mensah@atlas.com",
                "list_name": "Backlog", "due_date": due, "board": "Front end",
            })
            add_row(post, "calendar_events", event("Discuss total visits", "kofi.mensah@atlas.com"))
            self.assertEqual(verify("multi_domain/201", self.pre, post, [], None), "PASS")

    def test_unrequested_plot_and_malformed_input(self):
        self.post["plots_data"]["file_paths"].append("plots/unrequested.png")
        self.assertEqual(verify("calendar/060", self.pre, self.post, [], None), "FAIL")
        self.assertEqual(verify("calendar/060", self.pre, None, [], None), "FAIL")
        self.assertEqual(verify("unknown", self.pre, self.pre, [], None), "FAIL")


if __name__ == "__main__":
    unittest.main()
