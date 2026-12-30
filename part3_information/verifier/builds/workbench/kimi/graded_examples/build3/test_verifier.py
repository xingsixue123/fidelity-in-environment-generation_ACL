import copy
import unittest

from verifier import verify


TABLES = ("emails", "calendar_events", "project_tasks", "crm_data")


def state(**seeds):
    result = {
        "analytics_data": {"rows": 0, "sha256": "x"},
        "directory_emails": {"rows": 0, "sha256": "x"},
        "plots_data": {"columns": ["file_path"], "file_paths": []},
    }
    for table in TABLES:
        result[table] = {"columns": [], "seed": copy.deepcopy(seeds.get(table, {})), "new": []}
    return result


def call(tool, **args):
    return {"tool": tool, "args": args, "ok": True, "result": "ok", "error": None}


def event(event_id, start, name="meeting", participant="yuki.tanaka@atlas.com", duration="60"):
    return {
        "event_id": event_id,
        "event_name": name,
        "participant_email": participant,
        "event_start": start,
        "duration": duration,
    }


def email(email_id, sender, subject="subject", body="body", sent="2023-11-28 10:00:00"):
    return {
        "email_id": email_id,
        "inbox/outbox": "inbox",
        "sender/recipient": sender,
        "subject": subject,
        "sent_datetime": sent,
        "body": body,
    }


def task(task_id, owner, due, list_name="Backlog", board="Front end"):
    return {
        "task_id": task_id,
        "task_name": "task " + task_id,
        "assigned_to_email": owner,
        "list_name": list_name,
        "due_date": due,
        "board": board,
    }


class VerifierTests(unittest.TestCase):
    def test_first_event_requires_state_and_trace(self):
        pre = state(calendar_events={
            "a": event("a", "2023-12-13 09:00:00"),
            "b": event("b", "2023-12-13 10:00:00"),
        })
        post = copy.deepcopy(pre)
        del post["calendar_events"]["seed"]["a"]
        trace = [call("calendar.delete_event", event_id="a")]
        self.assertEqual(verify("calendar/001", pre, post, trace, None), "PASS")
        self.assertEqual(verify("calendar/001", pre, post, [], None), "FAIL")
        self.assertEqual(verify("calendar/001", pre, pre, trace, None), "FAIL")

    def test_reverted_unrelated_email_is_still_a_side_effect(self):
        pre = state(calendar_events={"a": event("a", "2023-12-13 09:00:00")})
        post = copy.deepcopy(pre)
        del post["calendar_events"]["seed"]["a"]
        trace = [
            call("calendar.delete_event", event_id="a"),
            call("email.send_email", recipient="x@y.com", subject="s", body="b"),
            call("email.delete_email", email_id="new"),
        ]
        self.assertEqual(verify("calendar/001", pre, post, trace, None), "FAIL")

    def test_first_free_slot_uses_all_busy_events(self):
        pre = state(calendar_events={
            "a": event("a", "2023-12-01 09:00:00"),
            "b": event("b", "2023-12-01 10:00:00", duration="120"),
            "c": event("c", "2023-12-01 12:00:00"),
            "d": event("d", "2023-12-01 13:30:00", duration="30"),
        })
        post = copy.deepcopy(pre)
        created = {
            "event_name": " catch-up\n",
            "participant_email": "amir.ali@atlas.com",
            "event_start": "2023-12-01 13:00:00",
            "duration": 30,
        }
        post["calendar_events"]["new"].append(created)
        trace = [call("calendar.create_event", **created)]
        self.assertEqual(verify("calendar/064", pre, post, trace, None), "PASS")
        post["calendar_events"]["new"][0]["event_start"] = "2023-12-01T13:00:00"
        self.assertEqual(verify("calendar/064", pre, post, trace, None), "FAIL")

    def test_send_email_trims_only_outer_whitespace(self):
        pre = state()
        post = copy.deepcopy(pre)
        body = " Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam\n"
        created = {
            "inbox/outbox": "outbox",
            "sender/recipient": "DMITRI.IVANOV@ATLAS.COM",
            "subject": " Update on Product Launch Analysis\n",
            "sent_datetime": {"$type": "Timestamp", "value": "2023-11-30 00:00:00"},
            "body": body,
        }
        post["emails"]["new"].append(created)
        trace = [call("email.send_email", recipient=created["sender/recipient"], subject=created["subject"], body=body)]
        self.assertEqual(verify("email/028", pre, post, trace, None), "PASS")
        post["emails"]["new"][0]["body"] = body.upper()
        self.assertEqual(verify("email/028", pre, post, trace, None), "FAIL")

    def test_manual_forward_and_truncation(self):
        original = email("m", "olga.petrova@atlas.com", "Original", "complete body")
        pre = state(emails={"m": original})
        post = copy.deepcopy(pre)
        created = {
            "inbox/outbox": "outbox",
            "sender/recipient": "raj.patel@atlas.com",
            "subject": "Fwd: Original",
            "sent_datetime": "2023-11-30 00:00:00",
            "body": "FYI, forwarding this.\n\n---------- Forwarded message ----------\ncomplete body",
        }
        post["emails"]["new"].append(created)
        trace = [call("email.send_email", recipient=created["sender/recipient"], subject=created["subject"], body=created["body"])]
        self.assertEqual(verify("email/069", pre, post, trace, None), "PASS")
        post["emails"]["new"][0]["body"] = "complete"
        trace[0]["args"]["body"] = "complete"
        self.assertEqual(verify("email/069", pre, post, trace, None), "FAIL")

    def test_urgent_task_excludes_completed(self):
        pre = state(project_tasks={
            "done": task("done", "nia.johnson@atlas.com", "2023-11-20", "Completed"),
            "next": task("next", "nia.johnson@atlas.com", "2023-11-30"),
        })
        post = copy.deepcopy(pre)
        post["project_tasks"]["seed"]["next"]["assigned_to_email"] = "olga.petrova@atlas.com"
        trace = [call("project_management.update_task", task_id="next", field="assigned_to_email", new_value="olga.petrova@atlas.com")]
        self.assertEqual(verify("project_management/072", pre, post, trace, None), "PASS")

    def test_noop_task_allows_only_noop_update(self):
        pre = state(project_tasks={
            "done": task("done", "santiago.martinez@atlas.com", "2023-11-20", "Completed"),
            "review": task("review", "santiago.martinez@atlas.com", "2023-11-21", "In Review"),
        })
        trace = [call("project_management.update_task", task_id="done", field="list_name", new_value="Completed")]
        self.assertEqual(verify("project_management/058", pre, pre, trace, None), "PASS")
        post = copy.deepcopy(pre)
        post["project_tasks"]["seed"]["review"]["list_name"] = "Backlog"
        trace = [call("project_management.update_task", task_id="review", field="list_name", new_value="Backlog")]
        self.assertEqual(verify("project_management/058", pre, post, trace, None), "FAIL")

    def test_completed_overdue_tasks_do_not_trigger_meeting(self):
        pre = state(project_tasks={
            "done": task("done", "carlos.rodriguez@atlas.com", "2023-11-20", "Completed"),
        })
        self.assertEqual(verify("multi_domain/089", pre, pre, [], None), "PASS")

    def test_malformed_input_fails_closed(self):
        pre = state()
        self.assertEqual(verify("unknown", pre, pre, [], None), "FAIL")
        self.assertEqual(verify("calendar/060", pre, pre, [None], None), "FAIL")
        self.assertEqual(verify("calendar/060", pre, None, [], None), "FAIL")
        self.assertEqual(verify("calendar/060", pre, pre, [], 3), "FAIL")


if __name__ == "__main__":
    unittest.main()
