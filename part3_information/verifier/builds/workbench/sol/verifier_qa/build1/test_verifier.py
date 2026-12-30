import copy
import json
import unittest

import verifier


SPEC = "<data>/spec"
with open(SPEC + "/pre_states/state_000.json", encoding="utf-8") as handle:
    PRE = json.load(handle)


class VerifierTests(unittest.TestCase):
    def test_all_tasks_build(self):
        with open(SPEC + "/tasks.json", encoding="utf-8") as handle:
            tasks = json.load(handle)
        for task in tasks:
            with self.subTest(task=task["task_id"]):
                verifier._build(task["task_id"], PRE)

    def test_no_change_and_extra_change(self):
        self.assertEqual(verifier.verify("calendar/060", PRE, PRE, [], None), "PASS")
        post = copy.deepcopy(PRE)
        post["plots_data"]["file_paths"].append("an-extra-plot.png")
        self.assertEqual(verifier.verify("calendar/060", PRE, post, [], None), "FAIL")

    def test_update_preserves_id(self):
        post = copy.deepcopy(PRE)
        post["calendar_events"]["seed"]["00000185"]["event_name"] = "feedback discussion"
        self.assertEqual(verifier.verify("calendar/016", PRE, post, [], None), "PASS")
        post["calendar_events"]["seed"]["00000185"]["event_name"] = " Feedback Discussion "
        self.assertEqual(verifier.verify("calendar/016", PRE, post, [], None), "PASS")
        trace = [{"tool": "calendar.delete_event", "args": {"event_id": "00000185"}, "ok": True}]
        self.assertEqual(verifier.verify("calendar/016", PRE, post, trace, None), "FAIL")

    def test_sent_then_deleted_fails(self):
        trace = [{"tool": "email.send_email", "args": {"recipient": "raj.patel@atlas.com"}, "ok": True}]
        self.assertEqual(verifier.verify("multi_domain/089", PRE, PRE, trace, None), "FAIL")
        trace = [{"tool": "analytics.create_plot", "args": {}, "ok": True}]
        self.assertEqual(verifier.verify("multi_domain/089", PRE, PRE, trace, None), "FAIL")

    def test_new_event_and_duplicate(self):
        post = copy.deepcopy(PRE)
        row = {"event_name": "catch-up", "participant_email": "amir.ali@atlas.com",
               "event_start": "2023-12-01 13:00:00", "duration": "30"}
        post["calendar_events"]["new"].append(row)
        self.assertEqual(verifier.verify("calendar/064", PRE, post, [], None), "PASS")
        post["calendar_events"]["new"].append(row)
        self.assertEqual(verifier.verify("calendar/064", PRE, post, [], None), "FAIL")

    def test_email_forward_and_send_count(self):
        post = copy.deepcopy(PRE)
        source = PRE["emails"]["seed"]["00000349"]
        post["emails"]["new"].append({"inbox/outbox": "outbox",
            "sender/recipient": "raj.patel@atlas.com", "subject": "FW: " + source["subject"],
            "sent_datetime": verifier.STAMP, "body": source["body"]})
        trace = [{"tool": "email.forward_email", "args": {"email_id": "00000349", "recipient": "raj.patel@atlas.com"}, "ok": True}]
        self.assertEqual(verifier.verify("email/054", PRE, post, trace, None), "PASS")
        self.assertEqual(verifier.verify("email/054", PRE, post, [], None), "FAIL")


if __name__ == "__main__":
    unittest.main()
