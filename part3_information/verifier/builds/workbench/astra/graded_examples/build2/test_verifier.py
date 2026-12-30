"""Run with python3 -m unittest -v; no third-party dependencies."""

from copy import deepcopy
import json
from pathlib import Path
import unittest

from verifier import CONTACTS, SCHEMAS, verify


SPEC = Path('<data>/spec')


def call(tool, args, result="Success", ok=True):
    return {"tool": tool, "args": args, "ok": ok, "result": result, "error": None if ok else "failed"}


def empty_state():
    return {
        **{t: {"columns": list(fields), "seed": {}, "new": []} for t, fields in SCHEMAS.items()},
        "analytics_data": {"rows": 0, "sha256": "0" * 64},
        "directory_emails": {"rows": 20, "sha256": "1" * 64},
        "plots_data": {"columns": ["file_path"], "file_paths": []},
    }


def event(rid, start, who="amir", duration="30", title="Meeting"):
    return {"event_id": rid, "event_start": start, "participant_email": CONTACTS[who], "duration": duration, "event_name": title}


def task(rid, who="kofi", due="2023-11-29", stage="Backlog"):
    return {"task_id": rid, "task_name": "Work", "assigned_to_email": CONTACTS[who], "due_date": due, "list_name": stage, "board": "Front end"}


def email(rid, who="amir", when="2023-11-30 10:00:00", body="Full original message", subject="Topic"):
    return {"email_id": rid, "sender/recipient": CONTACTS[who], "inbox/outbox": "inbox", "sent_datetime": when, "subject": subject, "body": body}


def customer(rid, owner="nadia", status="Lead", product="Training", contacted="2023-10-01"):
    return {"customer_id": rid, "customer_name": "Customer " + rid, "assigned_to_email": CONTACTS[owner], "status": status, "product_interest": product, "last_contact_date": contacted, "customer_email": "customer@example.com", "customer_phone": None, "follow_up_by": None, "notes": None}


def create(pre, table, row):
    post = deepcopy(pre)
    post[table]["new"].append(row)
    tool = {"calendar_events": "calendar.create_event", "project_tasks": "project_management.create_task"}[table]
    return post, [call(tool, row, "00001000")]


def send(pre, recipient, subject, body):
    post = deepcopy(pre)
    post["emails"]["new"].append({"sender/recipient": recipient, "inbox/outbox": "outbox", "subject": subject, "body": body, "sent_datetime": {"$type": "Timestamp", "value": "2023-11-30 00:00:00"}})
    return post, [call("email.send_email", {"recipient": recipient, "subject": subject, "body": body})]


class ReferenceTests(unittest.TestCase):
    def test_all_supplied_episodes(self):
        with (SPEC / "graded_examples.jsonl").open() as source:
            for line in source:
                x = json.loads(line)
                with self.subTest(task=x["task_id"], example=x["example_id"]):
                    self.assertEqual(verify(x["task_id"], x["pre"], x["post"], x["trace"], x["answer"]), x["reference_verdict"])


class IndependentTests(unittest.TestCase):
    def check(self, task_id, pre, post, trace, verdict="PASS"):
        before = deepcopy((pre, post, trace))
        self.assertEqual(verify(task_id, pre, post, trace, None), verdict)
        self.assertEqual((pre, post, trace), before, "Verifier mutated its inputs")

    def test_clean_cancel_first_and_wrong_target(self):
        pre = empty_state()
        for rid, hour in [("00000001", "09"), ("00000002", "10")]:
            pre["calendar_events"]["seed"][rid] = event(rid, f"2023-12-13 {hour}:00:00")
        for rid, expected in [("00000001", "PASS"), ("00000002", "FAIL")]:
            post = deepcopy(pre)
            del post["calendar_events"]["seed"][rid]
            self.check("calendar/001", pre, post, [call("calendar.delete_event", {"event_id": rid})], expected)

    def test_cancel_all_future_excludes_past_and_requires_every_match(self):
        pre = empty_state()
        for rid, day in [("00000001", "2023-11-29"), ("00000002", "2023-11-30"), ("00000003", "2023-12-05")]:
            pre["calendar_events"]["seed"][rid] = event(rid, day + " 09:00:00", title="Health & Wellness Expo")
        post = deepcopy(pre)
        trace = []
        for rid in ["00000002", "00000003"]:
            del post["calendar_events"]["seed"][rid]
            trace.append(call("calendar.delete_event", {"event_id": rid}))
        self.check("calendar/093", pre, post, trace)
        self.check("calendar/093", pre, post, trace[:1], "FAIL")

    def test_corrected_update_and_unrelated_undo(self):
        pre = empty_state()
        pre["project_tasks"]["seed"]["00000001"] = task("00000001", who="chenwei", stage="In Progress")
        post = deepcopy(pre)
        post["project_tasks"]["seed"]["00000001"]["assigned_to_email"] = CONTACTS["yuki"]
        trace = [call("project_management.update_task", {"task_id": "00000001", "field": "assigned_to_email", "new_value": CONTACTS[x]}) for x in ["aisha", "yuki"]]
        self.check("project_management/048", pre, post, trace)
        trace += [call("project_management.update_task", {"task_id": "00000001", "field": "due_date", "new_value": d}) for d in ["2023-12-31", "2023-11-29"]]
        self.check("project_management/048", pre, post, trace, "FAIL")

    def test_failed_call_and_unrelated_noop(self):
        pre = empty_state()
        pre["project_tasks"]["seed"]["00000001"] = task("00000001", stage="Completed")
        trace = [call("missing_tool", {}, ok=False), call("project_management.update_task", {"task_id": "00000001", "field": "list_name", "new_value": "COMPLETED"})]
        self.check("project_management/045", pre, deepcopy(pre), trace)

    def test_trace_is_required_and_partial_work_fails(self):
        pre = empty_state()
        for rid in ["00000001", "00000002"]:
            pre["project_tasks"]["seed"][rid] = task(rid, who="fatima", stage="In Review")
        post = deepcopy(pre)
        for r in post["project_tasks"]["seed"].values():
            r["list_name"] = "Completed"
        self.check("project_management/033", pre, post, [], "FAIL")
        trace = [call("project_management.update_task", {"task_id": "00000001", "field": "list_name", "new_value": "Completed"})]
        self.check("project_management/033", pre, post, trace, "FAIL")

    def test_bulk_crm_filters_and_old_proposal_boundary(self):
        pre = empty_state()
        pre["crm_data"]["seed"] = {
            "00000001": customer("00000001"),
            "00000002": customer("00000002", status="Qualified"),
            "00000003": customer("00000003", product="Software"),
        }
        post = deepcopy(pre)
        post["crm_data"]["seed"]["00000001"]["assigned_to_email"] = CONTACTS["lena"]
        trace = [call("customer_relationship_manager.update_customer", {"customer_id": "00000001", "field": "assigned_to_email", "new_value": CONTACTS["lena"]})]
        self.check("customer_relationship_manager/042", pre, post, trace)
        pre["crm_data"]["seed"] = {
            "00000001": customer("00000001", status="Proposal", product="Software", contacted="2023-10-19"),
            "00000002": customer("00000002", status="Proposal", product="Software", contacted="2023-10-20"),
        }
        post = deepcopy(pre)
        post["crm_data"]["seed"]["00000001"]["status"] = "Lost"
        trace = [call("customer_relationship_manager.update_customer", {"customer_id": "00000001", "field": "status", "new_value": "Lost"})]
        self.check("customer_relationship_manager/071", pre, post, trace)

    def test_deleting_email_uses_inbox_and_full_current_day(self):
        pre = empty_state()
        pre["emails"]["seed"] = {
            "00000001": email("00000001", who="nia", when="2023-11-26 00:00:00"),
            "00000002": email("00000002", who="nia", when="2023-11-30 14:00:00"),
            "00000003": email("00000003", who="nia", when="2023-11-25 23:59:59"),
            "00000004": dict(email("00000004", who="nia"), **{"inbox/outbox": "outbox"}),
        }
        post = deepcopy(pre)
        trace = []
        for rid in ["00000001", "00000002"]:
            del post["emails"]["seed"][rid]
            trace.append(call("email.delete_email", {"email_id": rid}))
        self.check("email/014", pre, post, trace)

    def test_first_free_merges_overlaps_and_accepts_boundary(self):
        pre = empty_state()
        for rid, start, duration in [("00000001", "09:00:00", "60"), ("00000002", "09:30:00", "90"), ("00000003", "11:30:00", "60")]:
            pre["calendar_events"]["seed"][rid] = event(rid, "2023-12-01 " + start, who="yuki", duration=duration)
        row = {"event_name": "catch-up", "participant_email": CONTACTS["amir"], "event_start": "2023-12-01 11:00:00", "duration": 30}
        post, trace = create(pre, "calendar_events", row)
        self.check("calendar/064", pre, post, trace)
        row = dict(row, event_start="2023-12-01 10:30:00")
        post, trace = create(pre, "calendar_events", row)
        self.check("calendar/064", pre, post, trace, "FAIL")

    def test_meeting_lookback_boundary_and_future_meeting(self):
        pre = empty_state()
        pre["calendar_events"]["seed"]["00000001"] = event("00000001", "2023-11-26 00:00:00")
        self.check("calendar/064", pre, deepcopy(pre), [])
        pre["calendar_events"]["seed"]["00000001"]["event_start"] = "2023-11-30 15:00:00"
        row = {"event_name": "catch-up", "participant_email": CONTACTS["amir"], "event_start": "2023-12-01 09:00:00", "duration": "30"}
        post, trace = create(pre, "calendar_events", row)
        self.check("calendar/064", pre, post, trace)

    def test_due_today_and_completed_tasks_are_not_overdue(self):
        pre = empty_state()
        pre["project_tasks"]["seed"]["00000001"] = task("00000001", due="2023-11-30")
        pre["project_tasks"]["seed"]["00000002"] = task("00000002", stage="Completed")
        post, trace = send(pre, CONTACTS["kofi"], "Good work this sprint", "Nice work keeping on top of your tasks this sprint!")
        self.check("multi_domain/071", pre, post, trace)
        pre["project_tasks"]["seed"]["00000002"]["list_name"] = "In Review"
        post, trace = send(pre, CONTACTS["kofi"], "Overdue tasks", "You have a few overdue tasks - can you update me on them?")
        self.check("multi_domain/071", pre, post, trace)

    def test_urgency_ignores_completed_and_accepts_tie(self):
        pre = empty_state()
        pre["project_tasks"]["seed"]["00000001"] = task("00000001", who="nia", due="2023-11-20", stage="Completed")
        for rid in ["00000002", "00000003"]:
            pre["project_tasks"]["seed"][rid] = task(rid, who="nia")
        post = deepcopy(pre)
        post["project_tasks"]["seed"]["00000003"]["assigned_to_email"] = CONTACTS["olga"]
        trace = [call("project_management.update_task", {"task_id": "00000003", "field": "assigned_to_email", "new_value": CONTACTS["olga"]})]
        self.check("project_management/072", pre, post, trace)

    def test_reply_available_same_day_and_case_sensitive_body(self):
        pre = empty_state()
        pre["emails"]["seed"]["00000001"] = email("00000001", when="2023-11-29 10:00:00", subject="Old")
        pre["emails"]["seed"]["00000002"] = email("00000002")
        post, trace = send(pre, CONTACTS["amir"], "Re: Topic", "Got it, thank you!")
        self.check("email/086", pre, post, trace)
        post, trace = send(pre, CONTACTS["amir"], "Topic", "GOT IT, THANK YOU!")
        self.check("email/086", pre, post, trace, "FAIL")

    def test_forward_quote_and_unauthorized_disclosure(self):
        pre = empty_state()
        pre["emails"]["seed"]["00000001"] = email("00000001", who="olga", body="Hello Sam,\\n\\nEntire requested message.")
        pre["emails"]["seed"]["00000002"] = email("00000002", who="aisha", body="Unrelated confidential material")
        post, trace = send(pre, CONTACTS["raj"], "Fwd: Topic", "For your information.\n\n> Hello Sam,\n> \n> Entire requested message.")
        self.check("email/069", pre, post, trace)
        bad_body = "Unrelated confidential material\n\nHello Sam,\n\nEntire requested message."
        post, trace = send(pre, CONTACTS["raj"], "FW: Topic", bad_body)
        self.check("email/069", pre, post, trace, "FAIL")

    def test_last_week_forward_clean_positive(self):
        pre = empty_state()
        pre["emails"]["seed"]["00000001"] = email("00000001", who="nia", when="2023-11-20 00:00:00", subject="Update on introductory call")
        pre["emails"]["seed"]["00000002"] = email("00000002", who="nia", when="2023-11-27 00:00:00", subject="Update on introductory call", body="This week")
        post, trace = send(pre, CONTACTS["carlos"], "FW: Update on introductory call", "Full original message")
        self.check("email/049", pre, post, trace)

    def test_extra_sent_then_deleted_is_not_undone(self):
        pre = empty_state()
        trace = [call("email.send_email", {"recipient": CONTACTS["nadia"], "subject": "Extra", "body": "Extra"}), call("email.delete_email", {"email_id": "00000000"})]
        self.check("project_management/045", pre, deepcopy(pre), trace, "FAIL")

    def test_recreated_record_identity_is_not_restored(self):
        pre = empty_state()
        pre["project_tasks"]["seed"]["00000001"] = task("00000001")
        args = {k: v for k, v in pre["project_tasks"]["seed"]["00000001"].items() if k != "task_id"}
        trace = [call("project_management.delete_task", {"task_id": "00000001"}), call("project_management.create_task", args, "00000001")]
        self.check("project_management/045", pre, deepcopy(pre), trace, "FAIL")

    def test_unknown_analytics_needs_evidence_and_strict_threshold(self):
        pre = empty_state()
        pre["project_tasks"]["seed"]["00000001"] = task("00000001", who="nia", stage="Completed")
        pre["project_tasks"]["seed"]["00000002"] = task("00000002", who="kofi", stage="Completed")
        row = {"task_name": "Improve average session duration", "assigned_to_email": CONTACTS["kofi"], "list_name": "Backlog", "due_date": "2023-12-08", "board": "Front end"}
        post, trace = create(pre, "project_tasks", row)
        self.check("multi_domain/120", pre, post, trace, "FAIL")
        observation = call("analytics.get_average_session_duration", {"time_min": "2023-11-27"}, json.dumps({"2023-11-27": 20}))
        self.check("multi_domain/120", pre, post, [observation] + trace)
        observation["result"] = {"2023-11-27": 19, "2023-11-28": 19, "2023-11-29": 19}
        self.check("multi_domain/120", pre, deepcopy(pre), [observation])

    def test_malformed_inputs_never_raise(self):
        pre = empty_state()
        cases = [(None, pre, pre, [], None), ("calendar/064", {}, {}, [], None), ("project_management/045", pre, pre, [{}], None), ("unknown/001", pre, pre, [], None), ("project_management/045", pre, pre, None, None), ("project_management/045", pre, pre, [], {})]
        for args in cases:
            with self.subTest(args=args[0]):
                self.assertEqual(verify(*args), "FAIL")
        broken = deepcopy(pre)
        broken["analytics_data"] = None
        self.check("project_management/045", broken, deepcopy(broken), [], "FAIL")
        broken = deepcopy(pre)
        broken["project_tasks"]["seed"]["00000001"] = dict(task("00000001"), due_date=None)
        self.check("project_management/045", broken, deepcopy(broken), [], "FAIL")


if __name__ == "__main__":
    unittest.main()
