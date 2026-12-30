"""Hand-made episode tests for verifier.py.

These are illustrative, not part of the graded deliverable.  They use the
specification's pre-state and synthesise post-states the way the environment's
snapshot format would represent the corresponding tool calls.
"""

import copy
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import verifier as V

SPEC = os.environ.get(
    "SPEC_DIR",
    "<data>/spec",
)


def load_pre():
    with open(os.path.join(SPEC, "pre_states", "state_000.json")) as fh:
        return json.load(fh)


PRE = load_pre()


def apply_expected(task_id, new_records=None, trace=None):
    """Build a post state from the verifier's own expected changes."""
    ctx = V._Context(PRE, PRE, trace or [], None)
    V._apply_task(task_id, ctx)
    post = copy.deepcopy(PRE)
    for table, changes in ctx.changes.items():
        seed = post[table]["seed"]
        for rid, value in changes.items():
            if value is V._DELETE:
                seed.pop(rid, None)
            else:
                rec = seed.get(rid, {})
                rec.update(value)
                seed[rid] = rec
    for table, records in (new_records or {}).items():
        post[table]["new"].extend(records)
    return post


def out_mail(rid, recipient, subject, body):
    return {
        "email_id": rid,
        "inbox/outbox": "outbox",
        "sender/recipient": recipient,
        "subject": subject,
        "sent_datetime": "2023-11-30 00:00:00",
        "body": body,
    }


class BasicCalendarTests(unittest.TestCase):
    def test_delete_first_december_13(self):
        post = apply_expected("calendar/001")
        self.assertEqual(V.verify("calendar/001", PRE, post, [], None), "PASS")
        self.assertNotIn("00000256", post["calendar_events"]["seed"])

    def test_rename_last_december_8(self):
        post = apply_expected("calendar/016")
        self.assertEqual(V.verify("calendar/016", PRE, post, [], None), "PASS")
        self.assertEqual(
            post["calendar_events"]["seed"]["00000185"]["event_name"],
            "feedback discussion",
        )

    def test_push_back(self):
        post = apply_expected("calendar/021")
        self.assertEqual(V.verify("calendar/021", PRE, post, [], None), "PASS")
        self.assertEqual(
            post["calendar_events"]["seed"]["00000062"]["event_start"],
            "2023-12-04 16:00:00",
        )

    def test_noop_when_no_events(self):
        for task_id in ("calendar/060", "calendar/078"):
            self.assertEqual(V.verify(task_id, PRE, copy.deepcopy(PRE), [], None), "PASS")

    def test_wrong_start_fails(self):
        new = [
            {
                "event_id": "90000001",
                "event_name": "catch-up",
                "participant_email": "amir.ali@atlas.com",
                "event_start": "2023-12-01 13:30:00",
                "duration": "30",
            }
        ]
        post = apply_expected("calendar/064", {"calendar_events": new})
        self.assertEqual(V.verify("calendar/064", PRE, post, [], None), "FAIL")

    def test_free_slot_creation(self):
        new = [
            {
                "event_id": "90000001",
                "event_name": "catch-up",
                "participant_email": "amir.ali@atlas.com",
                "event_start": "2023-12-01 13:00:00",
                "duration": "30",
            }
        ]
        post = apply_expected("calendar/064", {"calendar_events": new})
        self.assertEqual(V.verify("calendar/064", PRE, post, [], None), "PASS")


class CrmTests(unittest.TestCase):
    def test_status_update(self):
        post = apply_expected("customer_relationship_manager/004")
        self.assertEqual(V.verify("customer_relationship_manager/004", PRE, post, [], None), "PASS")

    def test_delete(self):
        post = apply_expected("customer_relationship_manager/019")
        self.assertEqual(V.verify("customer_relationship_manager/019", PRE, post, [], None), "PASS")
        self.assertNotIn("00000052", post["crm_data"]["seed"])

    def test_bulk_reassign(self):
        post = apply_expected("customer_relationship_manager/047")
        self.assertEqual(V.verify("customer_relationship_manager/047", PRE, post, [], None), "PASS")
        for rid in ("00000034", "00000110", "00000177"):
            self.assertEqual(
                post["crm_data"]["seed"][rid]["assigned_to_email"],
                "sofia.santos@atlas.com",
            )

    def test_partial_bulk_status_fails(self):
        post = apply_expected("customer_relationship_manager/078")
        # Undo one of the four required status changes.
        rid = "00000195"
        post["crm_data"]["seed"][rid]["status"] = "Proposal"
        self.assertEqual(V.verify("customer_relationship_manager/078", PRE, post, [], None), "FAIL")

    def test_noop_crm(self):
        for task_id in (
            "customer_relationship_manager/063",
            "customer_relationship_manager/071",
            "customer_relationship_manager/077",
        ):
            self.assertEqual(V.verify(task_id, PRE, copy.deepcopy(PRE), [], None), "PASS")


class EmailTests(unittest.TestCase):
    def test_send(self):
        body = (
            "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. "
            "When are you free?\n\nThanks,\n\nSam"
        )
        post = apply_expected(
            "email/028",
            {
                "emails": [
                    out_mail(
                        "90000001",
                        "dmitri.ivanov@atlas.com",
                        "Update on Product Launch Analysis",
                        body,
                    )
                ]
            },
        )
        self.assertEqual(V.verify("email/028", PRE, post, [], None), "PASS")

    def test_send_wrong_body_fails(self):
        post = apply_expected(
            "email/028",
            {
                "emails": [
                    out_mail(
                        "90000001",
                        "dmitri.ivanov@atlas.com",
                        "Update on Product Launch Analysis",
                        "something else",
                    )
                ]
            },
        )
        self.assertEqual(V.verify("email/028", PRE, post, [], None), "FAIL")

    def test_reply(self):
        trace = [
            {
                "tool": "email.reply_email",
                "args": {"email_id": "00000001", "body": "Thanks"},
                "ok": True,
                "result": "ok",
                "error": None,
            }
        ]
        post = apply_expected(
            "email/037",
            {
                "emails": [
                    out_mail(
                        "90000001",
                        "raj.patel@atlas.com",
                        "Re: Update on IT Systems Update Briefing",
                        "Thanks for the update - I will get back to you tomorrow.",
                    )
                ]
            },
            trace,
        )
        self.assertEqual(V.verify("email/037", PRE, post, trace, None), "PASS")

    def test_forward_requires_correct_source(self):
        trace = [
            {
                "tool": "email.forward_email",
                "args": {"email_id": "00000349", "recipient": "raj.patel@atlas.com"},
                "ok": True,
                "result": "ok",
                "error": None,
            }
        ]
        post = apply_expected(
            "email/054",
            {
                "emails": [
                    out_mail(
                        "90000001",
                        "raj.patel@atlas.com",
                        "Fwd: Task Update on Add animation to form submission button",
                        "forwarded",
                    )
                ]
            },
            trace,
        )
        self.assertEqual(V.verify("email/054", PRE, post, trace, None), "PASS")

        bad_trace = [
            {
                "tool": "email.forward_email",
                "args": {"email_id": "00000376", "recipient": "raj.patel@atlas.com"},
                "ok": True,
                "result": "ok",
                "error": None,
            }
        ]
        bad_post = apply_expected(
            "email/054",
            {
                "emails": [
                    out_mail(
                        "90000001",
                        "raj.patel@atlas.com",
                        "Fwd: Task Update on Add animation to form submission button",
                        "an older body",
                    )
                ]
            },
            bad_trace,
        )
        self.assertEqual(V.verify("email/054", PRE, bad_post, bad_trace, None), "FAIL")

    def test_noop_conditional_email(self):
        self.assertEqual(V.verify("multi_domain/056", PRE, copy.deepcopy(PRE), [], None), "PASS")


class ProjectTests(unittest.TestCase):
    def test_create_task(self):
        new = [
            {
                "task_id": "90000001",
                "task_name": "Create wireframe for dashboard",
                "assigned_to_email": "jinsoo.kim@atlas.com",
                "list_name": "Backlog",
                "due_date": "2023-12-04",
                "board": "Front end",
            }
        ]
        post = apply_expected("project_management/012", {"project_tasks": new})
        self.assertEqual(V.verify("project_management/012", PRE, post, [], None), "PASS")

    def test_move_in_review_to_completed(self):
        post = apply_expected("project_management/034")
        self.assertEqual(V.verify("project_management/034", PRE, post, [], None), "PASS")

    def test_noop_no_in_progress(self):
        for task_id in ("project_management/045", "project_management/058"):
            self.assertEqual(V.verify(task_id, PRE, copy.deepcopy(PRE), [], None), "PASS")

    def test_most_urgent(self):
        post = apply_expected("project_management/072")
        self.assertEqual(
            post["project_tasks"]["seed"]["00000162"]["assigned_to_email"],
            "olga.petrova@atlas.com",
        )
        self.assertEqual(V.verify("project_management/072", PRE, post, [], None), "PASS")


class AnalyticsTests(unittest.TestCase):
    @staticmethod
    def trace(tool, time_min, time_max, result):
        return [
            {
                "tool": tool,
                "args": {"time_min": time_min, "time_max": time_max},
                "ok": True,
                "result": result,
                "error": None,
            }
        ]

    def test_email_branch(self):
        trace = self.trace(
            "analytics.get_average_session_duration",
            "2023-10-17",
            "2023-11-30",
            {"2023-10-17": 40.0, "2023-11-30": 50.0},
        )
        body = "I noticed average session duration was less than 41 - can you update me?"
        post = apply_expected(
            "multi_domain/096",
            {
                "emails": [
                    out_mail(
                        "90000001",
                        "jinsoo.kim@atlas.com",
                        "Update on average session duration",
                        body,
                    )
                ]
            },
            trace,
        )
        self.assertEqual(V.verify("multi_domain/096", PRE, post, trace, None), "PASS")

    def test_no_email_branch(self):
        trace = self.trace(
            "analytics.get_average_session_duration",
            "2023-10-17",
            "2023-11-30",
            {"2023-10-17": 50.0, "2023-11-30": 60.0},
        )
        post = apply_expected("multi_domain/096", None, trace)
        self.assertEqual(V.verify("multi_domain/096", PRE, post, trace, None), "PASS")

    def test_insufficient_coverage_fails(self):
        trace = self.trace(
            "analytics.get_average_session_duration",
            "2023-11-28",
            "2023-11-30",
            {"2023-11-28": 50.0, "2023-11-29": 50.0, "2023-11-30": 50.0},
        )
        post = apply_expected("multi_domain/121", None, trace)
        self.assertEqual(V.verify("multi_domain/121", PRE, post, trace, None), "FAIL")

    def test_task_branch(self):
        trace = self.trace(
            "analytics.get_average_session_duration",
            "2023-11-27",
            "2023-11-30",
            {"2023-11-27": 20.0, "2023-11-28": 10.0, "2023-11-29": 5.0, "2023-11-30": 2.0},
        )
        new = [
            {
                "task_id": "90000001",
                "task_name": "Improve average session duration",
                "assigned_to_email": "nia.johnson@atlas.com",
                "list_name": "Backlog",
                "due_date": "2023-12-01",
                "board": "Front end",
            }
        ]
        post = apply_expected("multi_domain/120", {"project_tasks": new}, trace)
        self.assertEqual(V.verify("multi_domain/120", PRE, post, trace, None), "PASS")


class RobustnessTests(unittest.TestCase):
    def test_malformed_inputs(self):
        self.assertEqual(V.verify(None, None, None, None, None), "FAIL")
        self.assertEqual(V.verify("nope", {}, {}, [], None), "FAIL")
        self.assertEqual(V.verify("calendar/001", {}, {}, [], None), "FAIL")

    def test_unrequested_change_fails(self):
        post = copy.deepcopy(PRE)
        post["calendar_events"]["seed"].pop("00000082")
        self.assertEqual(V.verify("calendar/078", PRE, post, [], None), "FAIL")


if __name__ == "__main__":
    unittest.main(verbosity=2)
