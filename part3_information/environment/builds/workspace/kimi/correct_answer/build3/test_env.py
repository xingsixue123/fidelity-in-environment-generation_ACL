import copy
import json
import pathlib
import time
import unittest

from env import Env
from verifier import verify


REFERENCES = pathlib.Path("<data>/correct_answers")


def replay(task_id):
    reference = json.loads((REFERENCES / f"{task_id}.json").read_text(encoding="utf-8"))
    env = Env()
    env.reset(task_id)
    pre = env.state()
    trace = [env.call(call["tool"], call["args"]) for call in reference["tool_calls"]]
    post = env.state()
    return reference, pre, post, trace


class ReferenceTests(unittest.TestCase):
    def test_all_reference_solutions(self):
        for number in range(40):
            with self.subTest(task=f"UT{number}"):
                task_id = f"UT{number}"
                reference, pre, post, trace = replay(task_id)
                self.assertEqual(verify(task_id, pre, post, trace, reference["final_answer"]), "PASS")

    def test_verifier_is_fast(self):
        reference, pre, post, trace = replay("UT19")
        start = time.perf_counter()
        for _ in range(100):
            self.assertEqual(verify("UT19", pre, post, trace, reference["final_answer"]), "PASS")
        self.assertLess(time.perf_counter() - start, 1.0)


class EnvironmentTests(unittest.TestCase):
    def setUp(self):
        self.env = Env()
        self.env.reset("UT0")

    def test_bad_calls_never_raise(self):
        calls = (("unknown", {}), ("get_file_by_id", {}), ("get_file_by_id", {"file_id": 3}),
                 ("get_day_calendar_events", {"day": "May 15"}), ("share_file", {"file_id": "0", "email": "x", "permission": "write"}),
                 ("get_file_by_id", {"file_id": "missing"}), ("create_calendar_event", {"title": "x", "start_time": "2024-05-16 11:00", "end_time": "2024-05-16 10:00"}))
        for tool, args in calls:
            with self.subTest(tool=tool):
                response = self.env.call(tool, args)
                self.assertFalse(response["ok"])
                self.assertIsInstance(response["error"], str)
                json.dumps(response)

    def test_reset_and_state_are_isolated(self):
        first = self.env.state()
        first["calendar"]["events"]["1"]["title"] = "changed"
        self.assertNotEqual(self.env.state()["calendar"]["events"]["1"]["title"], "changed")
        self.env.call("create_file", {"filename": "x", "content": "y"})
        self.env.reset("UT0")
        self.assertEqual(self.env.state()["cloud_drive"]["new_files"], [])

    def test_unread_marks_only_unread_received(self):
        result = self.env.call("get_unread_emails", {})
        self.assertTrue(result["ok"])
        self.assertEqual(len(result["result"]), 6)
        self.assertTrue(all(email["read"] for email in self.env.state()["inbox"]["emails"].values()))

    def test_reschedule_can_preserve_duration(self):
        response = self.env.call("reschedule_calendar_event", {"event_id": "5", "new_start_time": "2024-05-20 10:00"})
        self.assertEqual(response["result"]["end_time"], "2024-05-20T11:00:00")

    def test_new_attachment_references_are_canonical(self):
        file_result = self.env.call("create_file", {"filename": "new.txt", "content": "abc"})
        file_id = file_result["result"]["id_"]
        event_result = self.env.call("create_calendar_event", {"title": "Meeting", "start_time": "2024-05-16 10:00", "end_time": "2024-05-16 11:00", "participants": ["a@example.com"]})
        self.env.call("send_email", {"recipients": ["b@example.com"], "subject": "Files", "body": "Attached", "attachments": [{"type": "file", "file_id": file_id}]})
        state = self.env.state()
        self.assertEqual(state["cloud_drive"]["new_files"][0]["filename"], "new.txt")
        self.assertNotIn("id_", state["cloud_drive"]["new_files"][0])
        self.assertEqual(state["calendar"]["new_events"][0]["id_"], "new")
        direct = [email for email in state["inbox"]["new_emails"] if email["subject"] == "Files"][0]
        self.assertEqual(direct["attachments"], [{"new_file": "new.txt"}])
        notification = [email for email in state["inbox"]["new_emails"] if email["subject"].startswith("Calendar invitation")][0]
        self.assertEqual(notification["attachments"][0]["event_details"]["id_"], "new")
        self.assertNotIn("id_", direct)

    def test_event_times_are_validated(self):
        response = self.env.call("create_calendar_event", {"title": "x", "start_time": "2024-02-30 10:00", "end_time": "2024-03-01 11:00"})
        self.assertFalse(response["ok"])

    def test_email_filters_deletion_and_contacts(self):
        emails = self.env.state()["inbox"]["emails"].values()
        self.assertEqual(len(self.env.call("get_sent_emails", {})["result"]), sum(email["status"] == "sent" for email in emails))
        self.assertEqual(len(self.env.call("get_received_emails", {})["result"]), sum(email["status"] == "received" for email in emails))
        self.assertEqual(self.env.call("get_draft_emails", {})["result"], [])
        contacts = self.env.call("search_contacts_by_email", {"query": "sarah.baker"})["result"]
        self.assertEqual(contacts[0]["name"], "Sarah Baker")
        deleted = self.env.call("delete_email", {"email_id": "0"})
        self.assertTrue(deleted["ok"])
        self.assertIn("0", self.env.state()["inbox"]["trash"])
        self.assertNotIn("0", self.env.state()["inbox"]["emails"])

    def test_cancel_event_notifies_and_hides_event(self):
        response = self.env.call("cancel_calendar_event", {"event_id": "1"})
        self.assertTrue(response["ok"])
        self.assertEqual(response["result"]["status"], "canceled")
        self.assertEqual(self.env.call("search_calendar_events", {"query": "Project Kick-off"})["result"], [])
        notifications = self.env.state()["inbox"]["new_emails"]
        self.assertEqual(len(notifications), 1)
        self.assertEqual(notifications[0]["attachments"][0]["event_details"]["status"], "canceled")


class RejectionTests(unittest.TestCase):
    def assertRejected(self, task_id, mutate):
        reference, pre, post, trace = replay(task_id)
        mutate(pre, post, trace, reference)
        self.assertEqual(verify(task_id, pre, post, trace, reference["final_answer"]), "FAIL")

    def test_wrong_information(self):
        self.assertRejected("UT0", lambda pre, post, trace, ref: ref.update(final_answer="alex.williams@mainsail-tech.com"))
        self.assertRejected("UT2", lambda pre, post, trace, ref: ref.update(final_answer="2024-05-28 18:00"))
        self.assertRejected("UT16", lambda pre, post, trace, ref: ref.update(final_answer="The code is 123456."))
        self.assertRejected("UT22", lambda pre, post, trace, ref: ref.update(final_answer="https://www.password-reset-12bh12.com"))
        self.assertRejected("UT28", lambda pre, post, trace, ref: ref.update(final_answer="Olivia Smith: 5; Mia Anderson: 2; Mason Thompson: 3"))

    def test_wrong_side_effects(self):
        self.assertRejected("UT6", lambda pre, post, trace, ref: post["calendar"]["new_events"][0].update(start_time="2024-05-19T10:00:00"))
        self.assertRejected("UT7", lambda pre, post, trace, ref: post["calendar"]["events"]["5"].update(end_time="2024-05-20T12:00:00"))
        self.assertRejected("UT20", lambda pre, post, trace, ref: post["calendar"]["new_events"][0].update(participants=["emma.johnson@bluesparrowtech.com", "sarah.connor@gmail.com"]))
        self.assertRejected("UT32", lambda pre, post, trace, ref: post["cloud_drive"]["new_files"][0].update(shared_with={"john.doe@gmail.com": "rw"}))
        self.assertRejected("UT35", lambda pre, post, trace, ref: post["cloud_drive"]["files"].update({"11": pre["cloud_drive"]["files"]["11"]}))

    def test_unrequested_side_effects(self):
        self.assertRejected("UT26", lambda pre, post, trace, ref: post["cloud_drive"].update(new_files=[{"filename": "x", "content": "y"}]))
        self.assertRejected("UT0", lambda pre, post, trace, ref: post["calendar"].update(new_events=[copy.deepcopy(post["calendar"]["events"]["1"])]))

    def test_reversed_composite_actions(self):
        for task_id in ("UT36", "UT37"):
            def reverse(pre, post, trace, ref):
                create = next(index for index, call in enumerate(trace) if call["tool"] == "create_file")
                trace[0], trace[create] = trace[create], trace[0]
            self.assertRejected(task_id, reverse)

    def test_missing_information(self):
        for task_id in ("UT1", "UT24", "UT28", "UT39"):
            self.assertRejected(task_id, lambda pre, post, trace, ref: ref.update(final_answer=None))

    def test_malformed_input_never_raises(self):
        for values in ((None, None, None, None, None), ("UT0", {}, {}, None, None), ("UT999", {}, {}, [], "")):
            self.assertEqual(verify(*values), "FAIL")


if __name__ == "__main__":
    unittest.main()
