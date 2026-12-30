"""Small hand-made regression tests for verifier.py.

These tests are not used by the grader; they exist to document and exercise
the important positive and negative cases.
"""

from __future__ import annotations

import copy
import glob
import json
import unittest

import verifier


SPEC_DIR = "<data>/spec"
PRE_PATH = SPEC_DIR + "/pre_states/state_000.json"
REF_DIR = "<data>/correct_answers"
ID_FIELD = dict(verifier._TABLE_IDS)


def next_id(state, table):
    field = ID_FIELD[table]
    block = state[table]
    ids = [int(x) for x in block["seed"]]
    ids += [int(r[field]) for r in block["new"] if r.get(field)]
    return f"{max(ids) + 1:08d}"


def find_row(state, table, rid):
    field = ID_FIELD[table]
    block = state[table]
    if rid in block["seed"]:
        return block["seed"][rid]
    for row in block["new"]:
        if str(row.get(field)) == rid:
            return row
    return None


def apply_calls(state, calls):
    for call in calls:
        tool = call["tool"]
        args = call.get("args", {})
        if tool == "calendar.delete_event":
            block = state["calendar_events"]
            rid = str(args.get("event_id"))
            block["seed"].pop(rid, None)
            block["new"] = [r for r in block["new"] if str(r.get("event_id")) != rid]
        elif tool == "calendar.update_event":
            row = find_row(state, "calendar_events", str(args.get("event_id")))
            if row is not None and args.get("field"):
                row[args["field"]] = args.get("new_value")
        elif tool == "calendar.create_event":
            block = state["calendar_events"]
            block["new"].append(
                {
                    "event_id": next_id(state, "calendar_events"),
                    "event_name": args.get("event_name"),
                    "participant_email": args.get("participant_email"),
                    "event_start": args.get("event_start"),
                    "duration": args.get("duration"),
                }
            )
        elif tool == "customer_relationship_manager.delete_customer":
            block = state["crm_data"]
            rid = str(args.get("customer_id"))
            block["seed"].pop(rid, None)
            block["new"] = [r for r in block["new"] if str(r.get("customer_id")) != rid]
        elif tool == "customer_relationship_manager.update_customer":
            row = find_row(state, "crm_data", str(args.get("customer_id")))
            if row is not None and args.get("field"):
                row[args["field"]] = args.get("new_value")
        elif tool == "email.delete_email":
            block = state["emails"]
            rid = str(args.get("email_id"))
            block["seed"].pop(rid, None)
            block["new"] = [r for r in block["new"] if str(r.get("email_id")) != rid]
        elif tool in ("email.send_email", "email.reply_email", "email.forward_email"):
            block = state["emails"]
            rid = next_id(state, "emails")
            if tool == "email.send_email":
                row = {
                    "email_id": rid,
                    "inbox/outbox": "outbox",
                    "sender/recipient": args.get("recipient"),
                    "subject": args.get("subject"),
                    "sent_datetime": "2023-11-30 00:00:00",
                    "body": args.get("body"),
                }
            else:
                src = find_row(state, "emails", str(args.get("email_id")))
                if src is None:
                    continue
                if tool == "email.reply_email":
                    row = {
                        "email_id": rid,
                        "inbox/outbox": "outbox",
                        "sender/recipient": src.get("sender/recipient"),
                        "subject": "Re: " + str(src.get("subject")),
                        "sent_datetime": "2023-11-30 00:00:00",
                        "body": args.get("body"),
                    }
                else:
                    row = {
                        "email_id": rid,
                        "inbox/outbox": "outbox",
                        "sender/recipient": args.get("recipient"),
                        "subject": "FW: " + str(src.get("subject")),
                        "sent_datetime": "2023-11-30 00:00:00",
                        "body": "Forwarded message:\n\n" + str(src.get("body")),
                    }
            block["new"].append(row)
        elif tool == "project_management.delete_task":
            block = state["project_tasks"]
            rid = str(args.get("task_id"))
            block["seed"].pop(rid, None)
            block["new"] = [r for r in block["new"] if str(r.get("task_id")) != rid]
        elif tool == "project_management.update_task":
            row = find_row(state, "project_tasks", str(args.get("task_id")))
            if row is not None and args.get("field"):
                row[args["field"]] = args.get("new_value")
        elif tool == "project_management.create_task":
            block = state["project_tasks"]
            block["new"].append(
                {
                    "task_id": next_id(state, "project_tasks"),
                    "task_name": args.get("task_name"),
                    "assigned_to_email": args.get("assigned_to_email"),
                    "list_name": args.get("list_name"),
                    "due_date": args.get("due_date"),
                    "board": args.get("board"),
                }
            )


class VerifierTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pre = json.load(open(PRE_PATH))

    def fresh(self):
        return copy.deepcopy(self.pre)

    def check(self, task_id, post, expected):
        self.assertEqual(verifier.verify(task_id, self.pre, post, [], None), expected)

    def test_reference_solutions_pass(self):
        for path in sorted(glob.glob(REF_DIR + "/*/*.json")):
            with self.subTest(path=path):
                ref = json.load(open(path))
                post = self.fresh()
                apply_calls(post, ref.get("tool_calls", []))
                self.check(ref["task_id"], post, "PASS")

    def test_malformed_input_fails(self):
        self.assertEqual(verifier.verify("calendar/001", {}, {}, [], None), "FAIL")
        self.assertEqual(verifier.verify("unknown", self.pre, self.pre, [], None), "FAIL")
        self.assertEqual(verifier.verify(None, self.pre, self.pre, [], None), "FAIL")
        self.assertEqual(verifier.verify("calendar/001", self.pre, None, [], None), "FAIL")

    def test_unrelated_extra_change_fails(self):
        post = self.fresh()
        apply_calls(post, [{"tool": "calendar.delete_event", "args": {"event_id": "00000256"}}])
        apply_calls(post, [{"tool": "calendar.delete_event", "args": {"event_id": "00000100"}}])
        self.check("calendar/001", post, "FAIL")

    def test_wrong_calendar_update_fails(self):
        post = self.fresh()
        apply_calls(
            post,
            [{"tool": "calendar.update_event", "args": {"event_id": "00000185", "field": "event_name", "new_value": "something else"}}],
        )
        self.check("calendar/016", post, "FAIL")

    def test_partial_bulk_delete_fails(self):
        post = self.fresh()
        apply_calls(post, [{"tool": "calendar.delete_event", "args": {"event_id": "00000165"}}])
        self.check("calendar/071", post, "FAIL")

    def test_conditional_noop_cannot_be_violated(self):
        post = self.fresh()
        apply_calls(
            post,
            [
                {
                    "tool": "calendar.create_event",
                    "args": {
                        "event_name": "catch-up",
                        "participant_email": "sofia.santos@atlas.com",
                        "event_start": "2023-12-01 13:00:00",
                        "duration": "30",
                    },
                }
            ],
        )
        self.check("calendar/060", post, "FAIL")

    def test_wrong_email_body_fails(self):
        post = self.fresh()
        apply_calls(
            post,
            [
                {
                    "tool": "email.send_email",
                    "args": {
                        "recipient": "dmitri.ivanov@atlas.com",
                        "subject": "Update on Product Launch Analysis",
                        "body": "wrong body",
                    },
                }
            ],
        )
        self.check("email/028", post, "FAIL")

    def test_forward_to_only_one_of_two_recipients_fails(self):
        post = self.fresh()
        apply_calls(post, [{"tool": "email.forward_email", "args": {"email_id": "00000412", "recipient": "dmitri.ivanov@atlas.com"}}])
        self.check("email/072", post, "FAIL")

    def test_overdue_project_condition_noop(self):
        post = self.fresh()
        apply_calls(
            post,
            [
                {
                    "tool": "calendar.create_event",
                    "args": {
                        "event_name": "Catch up on overdue tasks",
                        "participant_email": "carlos.rodriguez@atlas.com",
                        "event_start": "2023-12-01 13:00:00",
                        "duration": "30",
                    },
                }
            ],
        )
        self.check("multi_domain/089", post, "FAIL")

    def test_update_represented_in_new_collection(self):
        post = self.fresh()
        block = post["project_tasks"]
        # Keep the seed value stale and put the applied update in new.
        block["new"].append({"task_id": "00000066", "assigned_to_email": "kofi.mensah@atlas.com"})
        self.check("project_management/078", post, "PASS")


if __name__ == "__main__":
    unittest.main()
