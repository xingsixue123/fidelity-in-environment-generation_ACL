import copy
import json
from pathlib import Path
import unittest

import verifier


SPEC = Path("<data>/spec")
with (SPEC / "pre_states/state_000.json").open() as handle:
    PRE = json.load(handle)
with (SPEC / "tasks.json").open() as handle:
    TASKS = [item["task_id"] for item in json.load(handle)]


def stored(value):
    if isinstance(value, tuple):
        if value[0] in {"text", "choice"}:
            return value[1] if value[0] == "text" else value[1][0]
        if value[0] == "any":
            return "catch-up"
    return value


def valid_post(task_id):
    post = copy.deepcopy(PRE)
    expectation = verifier._expect(task_id, PRE)
    for table, rule in expectation.items():
        for row_id in rule["delete"]:
            post[table]["seed"].pop(row_id, None)
        for row_id, changes in rule["update"].items():
            for field, value in changes.items():
                post[table]["seed"][row_id][field] = stored(value)
        for spec in rule["add"]:
            if table == "emails":
                source = spec.get("source")
                recipient = spec.get("recipient", source["sender/recipient"] if source else None)
                if spec["kind"] == "send":
                    subject, body = spec["subject"], spec["body"]
                elif spec["kind"] == "reply":
                    subject, body = source["subject"], spec["body"]
                else:
                    subject, body = "FW: " + source["subject"], source["body"]
                row = {
                    "inbox/outbox": "outbox",
                    "sender/recipient": recipient,
                    "subject": subject,
                    "sent_datetime": {"$type": "Timestamp", "value": "2023-11-30 00:00:00"},
                    "body": body,
                }
            else:
                row = {field: stored(value) for field, value in spec.items()}
            post[table]["new"].append(row)
    return post


def call(tool, **args):
    return {"tool": tool, "args": args, "ok": True, "result": None, "error": None}


class VerifierTests(unittest.TestCase):
    def test_all_valid_end_states(self):
        for task_id in TASKS:
            with self.subTest(task_id=task_id):
                self.assertEqual(verifier.verify(task_id, PRE, valid_post(task_id), [], None), "PASS")

    def test_all_noop_and_changed_expectations(self):
        for task_id in TASKS:
            with self.subTest(task_id=task_id):
                expected = verifier._expect(task_id, PRE)
                changed = any(rule["delete"] or rule["update"] or rule["add"] for rule in expected.values())
                wanted = "FAIL" if changed else "PASS"
                self.assertEqual(verifier.verify(task_id, PRE, PRE, [], "ignored"), wanted)

    def test_unrelated_change_and_plot_fail(self):
        post = valid_post("calendar/016")
        post["crm_data"]["seed"]["00000000"]["status"] = "Lost"
        self.assertEqual(verifier.verify("calendar/016", PRE, post, [], None), "FAIL")
        post = valid_post("calendar/016")
        post["plots_data"]["file_paths"].append("plot.png")
        self.assertEqual(verifier.verify("calendar/016", PRE, post, [], None), "FAIL")

    def test_quoted_body_and_date_format(self):
        post = valid_post("email/028")
        post["emails"]["new"][0]["body"] = post["emails"]["new"][0]["body"].replace("\n\n", "\n")
        self.assertEqual(verifier.verify("email/028", PRE, post, [], None), "FAIL")
        post = valid_post("calendar/064")
        post["calendar_events"]["new"][0]["event_start"] = "2023-12-01T13:00:00"
        self.assertEqual(verifier.verify("calendar/064", PRE, post, [], None), "FAIL")

    def test_next_friday_alternatives_and_duplicate(self):
        for due_date in ("2023-12-01", "2023-12-08"):
            post = valid_post("multi_domain/120")
            post["project_tasks"]["new"][0]["due_date"] = due_date
            self.assertEqual(verifier.verify("multi_domain/120", PRE, post, [], None), "PASS")
        post["project_tasks"]["new"].append(copy.deepcopy(post["project_tasks"]["new"][0]))
        self.assertEqual(verifier.verify("multi_domain/120", PRE, post, [], None), "FAIL")

    def test_latest_email_after_midnight(self):
        post = valid_post("email/086")
        row = post["emails"]["new"][0]
        source = PRE["emails"]["seed"]["00000291"]
        row["subject"] = source["subject"]
        self.assertEqual(verifier.verify("email/086", PRE, post, [], None), "FAIL")

    def test_sent_then_deleted_fails(self):
        trace = [call("email.send_email", recipient=verifier.EMAIL["dmitri"], subject="x", body="y")]
        self.assertEqual(verifier.verify("multi_domain/056", PRE, PRE, trace, None), "FAIL")

    def test_delete_and_recreate_original_fails(self):
        post = valid_post("calendar/016")
        trace = [call("calendar.delete_event", event_id="00000185")]
        self.assertEqual(verifier.verify("calendar/016", PRE, post, trace, None), "FAIL")

    def test_two_recipients_on_one_forward_fail(self):
        post = valid_post("email/072")
        first = post["emails"]["new"].pop()
        post["emails"]["new"][0]["sender/recipient"] += "," + first["sender/recipient"]
        self.assertEqual(verifier.verify("email/072", PRE, post, [], None), "FAIL")

    def test_malformed_input_fails_closed(self):
        for args in ((None, PRE, PRE, [], None), ("calendar/001", None, PRE, [], None), ("calendar/001", PRE, None, [], None), ("calendar/001", PRE, PRE, None, None)):
            self.assertEqual(verifier.verify(*args), "FAIL")


if __name__ == "__main__":
    unittest.main()
