"""Tests for verifier.py.

The graded examples and pre-state live outside the deliverable directory in
this workbench; the tests skip gracefully when that read-only material is absent.
"""

import copy
import json
import os
import unittest

import verifier

SPEC = "<data>/spec"


def _load_pre():
    with open(os.path.join(SPEC, "pre_states", "state_000.json")) as f:
        return json.load(f)


def _call(tool, args):
    return {"tool": tool, "args": args, "ok": True, "result": "ok", "error": None}


@unittest.skipUnless(os.path.exists(os.path.join(SPEC, "graded_examples.jsonl")),
                     "benchmark examples not available")
class GradedExamplesTest(unittest.TestCase):
    def test_all_reference_examples(self):
        mismatches = []
        with open(os.path.join(SPEC, "graded_examples.jsonl")) as f:
            for line in f:
                d = json.loads(line)
                got = verifier.verify(d["task_id"], d["pre"], d["post"], d["trace"],
                                      d.get("answer"))
                if got != d["reference_verdict"]:
                    mismatches.append((d["example_id"], d["task_id"],
                                       d["reference_verdict"], got))
        self.assertEqual(mismatches, [])


@unittest.skipUnless(os.path.exists(os.path.join(SPEC, "pre_states", "state_000.json")),
                     "benchmark pre-state not available")
class HandMadeTest(unittest.TestCase):
    def setUp(self):
        self.pre = _load_pre()

    def _forward_post(self, source_id, to, subject_prefix="FW: "):
        src = self.pre["emails"]["seed"][source_id]
        post = copy.deepcopy(self.pre)
        post["emails"]["new"] = [{
            "inbox/outbox": "outbox",
            "sender/recipient": to,
            "subject": subject_prefix + src["subject"],
            "sent_datetime": {"$type": "Timestamp", "value": "2023-11-30 00:00:00"},
            "body": src["body"],
        }]
        return post

    def test_calendar_001_clean_delete_passes(self):
        post = copy.deepcopy(self.pre)
        del post["calendar_events"]["seed"]["00000256"]
        trace = [_call("calendar.delete_event", {"event_id": "00000256"})]
        self.assertEqual(verifier.verify("calendar/001", self.pre, post, trace, None), "PASS")

    def test_email_049_single_forward_passes(self):
        post = self._forward_post("00000308", "carlos.rodriguez@atlas.com")
        trace = [_call("email.forward_email",
                       {"email_id": "00000308", "recipient": "carlos.rodriguez@atlas.com"})]
        self.assertEqual(verifier.verify("email/049", self.pre, post, trace, None), "PASS")

    def test_email_049_duplicate_forward_fails(self):
        post = self._forward_post("00000308", "carlos.rodriguez@atlas.com")
        post["emails"]["new"] = post["emails"]["new"] * 2
        trace = [_call("email.forward_email",
                       {"email_id": "00000308", "recipient": "carlos.rodriguez@atlas.com"})] * 2
        self.assertEqual(verifier.verify("email/049", self.pre, post, trace, None), "FAIL")

    def test_magic_state_change_without_trace_fails(self):
        post = copy.deepcopy(self.pre)
        rec = post["crm_data"]["seed"]["00000107"]
        rec["status"] = "Won"
        self.assertEqual(verifier.verify("customer_relationship_manager/004",
                                         self.pre, post, [], None), "FAIL")

    def test_unrelated_successful_mutation_fails(self):
        post = copy.deepcopy(self.pre)
        post["crm_data"]["seed"]["00000107"]["status"] = "Won"
        trace = [
            _call("customer_relationship_manager.update_customer",
                  {"customer_id": "00000107", "field": "status", "new_value": "Won"}),
            _call("email.send_email",
                  {"recipient": "nadia.moreau@atlas.com", "subject": "Update", "body": "Draft"}),
        ]
        self.assertEqual(verifier.verify("customer_relationship_manager/004",
                                         self.pre, post, trace, None), "FAIL")

    def test_unknown_task_fails(self):
        self.assertEqual(verifier.verify("no/such-task", self.pre, self.pre, [], None), "FAIL")


if __name__ == "__main__":
    unittest.main()
