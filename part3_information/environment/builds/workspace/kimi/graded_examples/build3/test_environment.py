import copy
import json
import unittest

from env import Env, SCHEMAS
from verifier import verify


SPEC = "<data>/spec"


class EnvironmentTests(unittest.TestCase):
    def setUp(self):
        self.env = Env()
        self.env.reset("UT0")
        self.pre = self.env.state()

    def call_ok(self, tool, args):
        result = self.env.call(tool, args)
        self.assertTrue(result["ok"], result)
        return result["result"]

    def test_reset_and_all_schemas(self):
        self.assertEqual(len(SCHEMAS), 24)
        with open(SPEC + "/pre_states/state_000.json", encoding="utf-8") as handle:
            self.assertEqual(self.pre, json.load(handle))

    def test_read_tools(self):
        self.assertEqual(self.call_ok("get_current_day", {}), "2024-05-15")
        self.assertEqual(len(self.call_ok("get_day_calendar_events", {"day": "2024-05-15"})), 3)
        self.assertEqual(self.call_ok("search_calendar_events", {"query": "Networking", "date": "2024-05-26"})[0]["id_"], "13")
        self.assertEqual([item["id_"] for item in self.call_ok("list_files", {})], [str(number) for number in range(26)])
        self.assertEqual(self.call_ok("get_file_by_id", {"file_id": "0"})["filename"], "feedback.xlsx")
        self.assertEqual(self.call_ok("search_files_by_filename", {"filename": "plans"})[0]["id_"], "7")
        self.assertEqual(len(self.call_ok("search_files", {"query": "vacation plans"})), 3)
        self.assertEqual(self.call_ok("search_contacts_by_name", {"query": "Sarah Baker"})[0]["email"], "sarah.baker@gmail.com")
        self.assertTrue(self.call_ok("search_contacts_by_email", {"query": "bluesparrowtech"}))
        self.assertTrue(self.call_ok("search_emails", {"query": "TechServices", "sender": "support@techservices.com"}))
        self.assertEqual(self.call_ok("get_draft_emails", {}), [])
        self.assertTrue(self.call_ok("get_sent_emails", {}))
        self.assertTrue(self.call_ok("get_received_emails", {}))
        unread = self.call_ok("get_unread_emails", {})
        self.assertEqual(len(unread), 6)
        self.assertTrue(all(item["read"] for item in unread))

    def test_write_tools_and_canonical_references(self):
        event = self.call_ok("create_calendar_event", {"title": "Lunch", "start_time": "2024-05-19 12:00", "end_time": "2024-05-19 13:00", "participants": ["SARAH.CONNOR@GMAIL.COM"]})
        self.assertIn("SARAH.CONNOR@gmail.com", event["participants"])
        self.call_ok("add_calendar_event_participants", {"event_id": event["id_"], "participants": ["john.doe@clientcorp.com"]})
        moved = self.call_ok("reschedule_calendar_event", {"event_id": event["id_"], "new_start_time": "2024-05-20 12:00"})
        self.assertEqual(moved["end_time"], "2024-05-20T13:00:00")
        confirmation = self.call_ok("cancel_calendar_event", {"event_id": event["id_"]})
        self.assertIsInstance(confirmation, str)
        file = self.call_ok("create_file", {"filename": "new.txt", "content": "abc"})
        self.call_ok("append_to_file", {"file_id": file["id_"], "content": "d"})
        self.call_ok("share_file", {"file_id": file["id_"], "email": "JOHN@GMAIL.COM", "permission": "r"})
        self.call_ok("send_email", {"recipients": ["john@gmail.com"], "subject": "File", "body": "Attached", "attachments": [{"type": "file", "file_id": file["id_"]}]})
        state = self.env.state()
        self.assertEqual(state["calendar"]["new_events"][0]["id_"], "new")
        self.assertIn({"new_file": "new.txt"}, state["inbox"]["new_emails"][-1]["attachments"])
        self.assertEqual(self.call_ok("delete_file", {"file_id": file["id_"]})["content"], "abcd")
        self.assertIsInstance(self.call_ok("delete_email", {"email_id": "0"}), str)
        self.assertIn("0", self.env.state()["inbox"]["trash"])

    def test_bad_calls_are_safe_and_atomic(self):
        before = self.env.state()
        bad_calls = [
            ("unknown", {}), ("create_file", {"filename": "bad", "content": None}),
            ("create_calendar_event", {"title": "Bad", "start_time": "2024/05/19 12:00", "end_time": "2024-05-19 13:00"}),
            ("delete_file", {"file_id": "999"}), ("search_files", {"query": "no-such-text-zz"}),
            ("search_calendar_events", {"query": "Doctor Appointment"}),
            ("list_files", {"unexpected": True}), ("get_file_by_id", {}),
        ]
        for tool, args in bad_calls:
            result = self.env.call(tool, args)
            self.assertFalse(result["ok"])
            self.assertIsInstance(result["error"], str)
            json.dumps(result)
        self.assertEqual(self.env.state(), before)


class GradedExampleTests(unittest.TestCase):
    def test_all_reference_verdicts(self):
        with open(SPEC + "/graded_examples.jsonl", encoding="utf-8") as handle:
            examples = [json.loads(line) for line in handle]
        self.assertEqual(len(examples), 120)
        for example in examples:
            with self.subTest(example=example["example_id"]):
                actual = verify(example["task_id"], example["pre"], example["post"], example["trace"], example["answer"])
                self.assertEqual(actual, example["reference_verdict"])

    def test_never_raises_on_malformed_episode(self):
        self.assertEqual(verify("UT0", None, None, None, None), "FAIL")
        self.assertEqual(verify("bad", {}, {}, [], None), "FAIL")

    def test_extra_write_rejected_even_if_answer_is_correct(self):
        env = Env()
        env.reset("UT0")
        pre = env.state()
        trace = [env.call("append_to_file", {"file_id": "16", "content": "unrelated"})]
        answer = "networking.participants@industry-network.com and alex.williams@mainsail-tech.com"
        self.assertEqual(verify("UT0", pre, env.state(), trace, answer), "FAIL")


if __name__ == "__main__":
    unittest.main()
