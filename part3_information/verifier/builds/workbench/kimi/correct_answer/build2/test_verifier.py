import copy
import json
import unittest
from pathlib import Path

import verifier


SPEC = Path("<data>/spec")
with (SPEC / "pre_states/state_000.json").open() as handle:
    PRE = json.load(handle)
with (SPEC / "tasks.json").open() as handle:
    TASK_IDS = [task["task_id"] for task in json.load(handle)]


def post_for(task_id):
    return verifier._concrete(verifier._expected(task_id, PRE))


class VerifierTests(unittest.TestCase):
    def test_every_expected_state_passes(self):
        self.assertEqual(len(TASK_IDS), 60)
        for task_id in TASK_IDS:
            with self.subTest(task_id=task_id):
                self.assertEqual(verifier.verify(task_id, PRE, post_for(task_id), [], None), "PASS")

    def test_unchanged_state_fails_when_action_is_required(self):
        for task_id in ["calendar/001", "email/028", "project_management/012", "multi_domain/201"]:
            with self.subTest(task_id=task_id):
                self.assertEqual(verifier.verify(task_id, PRE, copy.deepcopy(PRE), [], ""), "FAIL")

    def test_correct_noop_states_pass(self):
        for task_id in ["calendar/060", "calendar/078", "customer_relationship_manager/071", "multi_domain/056", "multi_domain/089", "project_management/058"]:
            with self.subTest(task_id=task_id):
                self.assertEqual(verifier.verify(task_id, PRE, copy.deepcopy(PRE), [], None), "PASS")

    def test_wrong_target_fails(self):
        post = post_for("calendar/001")
        post["calendar_events"]["seed"]["00000256"] = PRE["calendar_events"]["seed"]["00000256"]
        del post["calendar_events"]["seed"]["00000100"]
        self.assertEqual(verifier.verify("calendar/001", PRE, post, [], None), "FAIL")

    def test_extra_unrelated_edit_fails(self):
        post = post_for("customer_relationship_manager/004")
        post["crm_data"]["seed"]["00000007"]["status"] = "Lost"
        self.assertEqual(verifier.verify("customer_relationship_manager/004", PRE, post, [], None), "FAIL")

    def test_extra_new_record_fails(self):
        post = post_for("project_management/012")
        extra = copy.deepcopy(post["project_tasks"]["new"][0])
        extra["task_id"] = "99999999"
        post["project_tasks"]["new"].append(extra)
        self.assertEqual(verifier.verify("project_management/012", PRE, post, [], None), "FAIL")

    def test_forward_body_must_be_from_selected_source(self):
        post = post_for("email/056")
        post["emails"]["new"][0]["body"] = "unrelated content"
        self.assertEqual(verifier.verify("email/056", PRE, post, [], None), "FAIL")

    def test_reply_cannot_contain_unrelated_extra_content(self):
        post = post_for("email/082")
        post["emails"]["new"][0]["body"] = "Got it, thank you! I have deleted all of your files."
        self.assertEqual(verifier.verify("email/082", PRE, post, [], None), "FAIL")

    def test_reply_with_conventional_original_quote_is_accepted(self):
        post = post_for("email/082")
        source = PRE["emails"]["seed"]["00000211"]
        post["emails"]["new"][0]["body"] = "Got it, thank you!\n\nOn earlier mail, Chenwei wrote:\n" + source["body"]
        self.assertEqual(verifier.verify("email/082", PRE, post, [], None), "PASS")

    def test_manual_forward_format_is_accepted(self):
        post = post_for("email/072")
        original = PRE["emails"]["seed"]["00000412"]["body"]
        for index, row in enumerate(post["emails"]["new"]):
            row["subject"] = "FW: Update on IT Systems Update Briefing"
            row["body"] = f"Please review.\n{original}"
            row["sender/recipient"] = row["sender/recipient"].upper()
        self.assertEqual(verifier.verify("email/072", PRE, post, [], None), "PASS")

    def test_missing_one_forward_recipient_fails(self):
        post = post_for("email/072")
        post["emails"]["new"].pop()
        self.assertEqual(verifier.verify("email/072", PRE, post, [], None), "FAIL")

    def test_case_and_duration_normalization(self):
        post = post_for("calendar/064")
        row = post["calendar_events"]["new"][0]
        row["event_name"] = "CATCH-UP"
        row["participant_email"] = row["participant_email"].upper()
        row["duration"] = 30
        self.assertEqual(verifier.verify("calendar/064", PRE, post, [], None), "PASS")

    def test_wrong_conditional_branch_fails(self):
        post = copy.deepcopy(PRE)
        post["emails"]["new"].append({
            "email_id": "00000500",
            "inbox/outbox": "outbox",
            "sender/recipient": "kofi.mensah@atlas.com",
            "subject": "Good work this sprint",
            "sent_datetime": "2023-11-30 00:00:00",
            "body": "Nice work keeping on top of your tasks this sprint!",
        })
        self.assertEqual(verifier.verify("multi_domain/071", PRE, post, [], None), "FAIL")

    def test_malformed_inputs_fail_without_raising(self):
        cases = [
            (None, None, None, None, None),
            ("unknown", PRE, PRE, [], None),
            ("calendar/001", PRE, PRE, {}, None),
            ("calendar/001", PRE, None, [], None),
            ("calendar/001", PRE, PRE, [], 123),
        ]
        for args in cases:
            with self.subTest(args=args[0]):
                self.assertEqual(verifier.verify(*args), "FAIL")


if __name__ == "__main__":
    unittest.main()
