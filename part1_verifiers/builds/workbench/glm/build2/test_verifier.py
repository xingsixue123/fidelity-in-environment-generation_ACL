import copy
import json
import unittest
from pathlib import Path

from verifier import verify


SPEC = Path("<data>/spec")


def call(tool: str, args: dict) -> dict:
    return {"tool": tool, "args": args, "ok": True, "result": "ok", "error": None}


class VerifierTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pre = json.loads((SPEC / "pre_states/state_000.json").read_text())

    def test_noop_condition_passes(self):
        trace = [{"tool": "calendar.search_events", "args": {}, "ok": True, "result": [], "error": None}]
        self.assertEqual(verify("calendar/060", self.pre, self.pre, trace, None), "PASS")

    def test_calendar_delete(self):
        post = copy.deepcopy(self.pre)
        post["calendar_events"]["seed"].pop("00000256")
        good = [call("calendar.delete_event", {"event_id": "00000256"})]
        self.assertEqual(verify("calendar/001", self.pre, post, good, None), "PASS")
        self.assertEqual(verify("calendar/001", self.pre, self.pre, good, None), "FAIL")
        self.assertEqual(verify("calendar/001", self.pre, post, [], None), "FAIL")

    def test_crm_status_update(self):
        post = copy.deepcopy(self.pre)
        post["crm_data"]["seed"]["00000107"]["status"] = "Won"
        good = [call("customer_relationship_manager.update_customer", {
            "customer_id": "00000107",
            "field": "status",
            "new_value": "Won",
        })]
        self.assertEqual(verify("customer_relationship_manager/004", self.pre, post, good, None), "PASS")
        wrong = [call("customer_relationship_manager.update_customer", {
            "customer_id": "00000107",
            "field": "status",
            "new_value": "Lost",
        })]
        self.assertEqual(verify("customer_relationship_manager/004", self.pre, post, wrong, None), "FAIL")

    def test_email_send(self):
        body = "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam"
        good = [call("email.send_email", {
            "recipient": "dmitri.ivanov@atlas.com",
            "subject": "Update on Product Launch Analysis",
            "body": body,
        })]
        self.assertEqual(verify("email/028", self.pre, self.pre, good, None), "PASS")
        wrong = [call("email.send_email", {
            "recipient": "dmitri.ivanov@atlas.com",
            "subject": "Update on Product Launch Analysis",
            "body": "Wrong body",
        })]
        self.assertEqual(verify("email/028", self.pre, self.pre, wrong, None), "FAIL")

    def test_project_task_create(self):
        values = {
            "task_id": "00000300",
            "task_name": "Create wireframe for dashboard",
            "assigned_to_email": "jinsoo.kim@atlas.com",
            "list_name": "Backlog",
            "due_date": "2023-12-04",
            "board": "Front end",
        }
        post = copy.deepcopy(self.pre)
        post["project_tasks"]["seed"]["00000300"] = values
        good = [call("project_management.create_task", values)]
        self.assertEqual(verify("project_management/012", self.pre, post, good, None), "PASS")
        self.assertEqual(verify("project_management/012", self.pre, self.pre, good, None), "FAIL")

    def test_malformed_inputs_fail(self):
        self.assertEqual(verify("unknown", self.pre, self.pre, [], None), "FAIL")
        self.assertEqual(verify("calendar/001", self.pre, self.pre, [{"tool": "calendar.delete_event"}], None), "FAIL")


if __name__ == "__main__":
    unittest.main()
