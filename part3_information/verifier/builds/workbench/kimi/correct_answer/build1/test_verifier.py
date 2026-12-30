import copy
import json
from pathlib import Path
import unittest

import verifier


SPEC = Path("<data>/spec")


def valid_post(task_id, pre):
    post = copy.deepcopy(pre)
    operations = verifier._expected_operations(task_id, pre)
    for domain, key in verifier.DATABASES.items():
        operation = operations[domain]
        for record_id in operation["delete"]:
            del post[key]["seed"][record_id]
        for record_id, changes in operation["update"].items():
            post[key]["seed"][record_id].update(changes)
        for index, spec in enumerate(operation["create"]):
            id_field = verifier.ID_FIELDS[domain]
            if domain == "calendar":
                record = {k: v for k, v in spec.items() if k != "kind"}
                record["duration"] = str(record["duration"])
                record[id_field] = "00000300"
            elif domain == "project":
                record = {k: v for k, v in spec.items() if k != "kind"}
                record[id_field] = "00000300"
            else:
                record = {
                    id_field: str(500 + index).zfill(8),
                    "inbox/outbox": "outbox",
                    "sender/recipient": spec["recipient"],
                    "sent_datetime": "2023-11-30 00:00:00",
                    "subject": spec["subject"] if spec["mode"] == "send" else "Fwd: " + spec["subject"],
                    "body": spec["body"],
                }
            post[key]["new"].append(record)
    return post


class VerifierTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pre = json.loads((SPEC / "pre_states/state_000.json").read_text())
        cls.tasks = json.loads((SPEC / "tasks.json").read_text())

    def test_every_task_accepts_a_correct_final_state(self):
        for task in self.tasks:
            with self.subTest(task=task["task_id"]):
                post = valid_post(task["task_id"], self.pre)
                self.assertEqual(verifier.verify(task["task_id"], self.pre, post, [], None), "PASS")

    def test_missing_required_action_fails(self):
        for task in self.tasks:
            operations = verifier._expected_operations(task["task_id"], self.pre)
            if any(any(op.values()) for op in operations.values()):
                with self.subTest(task=task["task_id"]):
                    self.assertEqual(verifier.verify(task["task_id"], self.pre, self.pre, [], None), "FAIL")

    def test_wrong_target_and_unrelated_changes_fail(self):
        post = copy.deepcopy(self.pre)
        post["calendar_events"]["seed"]["00000100"]["event_name"] = "Feedback Discussion"
        self.assertEqual(verifier.verify("calendar/016", self.pre, post, [], None), "FAIL")
        post = valid_post("calendar/001", self.pre)
        post["crm_data"]["seed"]["00000000"]["status"] = "Lost"
        self.assertEqual(verifier.verify("calendar/001", self.pre, post, [], None), "FAIL")

    def test_false_condition_action_fails(self):
        post = valid_post("calendar/064", self.pre)
        self.assertEqual(verifier.verify("calendar/060", self.pre, post, [], None), "FAIL")

    def test_semantic_case_and_manual_forward_are_accepted(self):
        post = valid_post("project_management/072", self.pre)
        post["project_tasks"]["seed"]["00000162"]["assigned_to_email"] = "OLGA.PETROVA@ATLAS.COM"
        self.assertEqual(verifier.verify("project_management/072", self.pre, post, [], None), "PASS")
        post = valid_post("email/054", self.pre)
        record = post["emails"]["new"][0]
        record["subject"] = "FW: Task Update on Add animation to form submission button"
        record["body"] = "Please review.\n\n" + record["body"]
        self.assertEqual(verifier.verify("email/054", self.pre, post, [], None), "PASS")

    def test_malformed_input_never_propagates_an_exception(self):
        bad_calls = [
            (None, None, None, None, None),
            ("unknown", self.pre, self.pre, [], None),
            ("calendar/001", self.pre, {}, [], None),
            ("calendar/001", {"calendar_events": None}, self.pre, [], None),
        ]
        for args in bad_calls:
            self.assertEqual(verifier.verify(*args), "FAIL")


if __name__ == "__main__":
    unittest.main()
