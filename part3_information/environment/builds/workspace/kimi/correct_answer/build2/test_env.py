import copy
import json
import time
import unittest
from pathlib import Path

from env import DEFAULT_PRE_STATES, Env
from verifier import verify


REFERENCE = Path("<data>/correct_answers")


class EnvironmentTests(unittest.TestCase):
    def setUp(self):
        self.env = Env()
        self.env.reset("UT0")

    def test_all_reference_episodes(self):
        for index in range(40):
            with self.subTest(task=f"UT{index}"):
                reference = json.loads((REFERENCE / f"UT{index}.json").read_text(encoding="utf-8"))
                env = Env()
                env.reset(reference["task_id"])
                pre = env.state()
                trace = [env.call(call["tool"], call["args"]) for call in reference["tool_calls"]]
                self.assertEqual(verify(reference["task_id"], pre, env.state(), trace, reference["final_answer"]), "PASS")

    def test_all_tools_return_serializable_envelopes(self):
        calls = [
            ("send_email", {"recipients": ["a@example.com"], "subject": "s", "body": "b"}),
            ("delete_email", {"email_id": "0"}), ("get_unread_emails", {}),
            ("get_sent_emails", {}), ("get_received_emails", {}), ("get_draft_emails", {}),
            ("search_emails", {"query": ""}), ("search_contacts_by_name", {"query": "Emma"}),
            ("search_contacts_by_email", {"query": "emma"}), ("get_current_day", {}),
            ("search_calendar_events", {"query": ""}), ("get_day_calendar_events", {"day": "2024-05-15"}),
            ("create_calendar_event", {"title": "t", "start_time": "2024-05-16 10:00", "end_time": "2024-05-16 11:00"}),
            ("cancel_calendar_event", {"event_id": "1"}),
            ("reschedule_calendar_event", {"event_id": "2", "new_start_time": "2024-05-22 10:00"}),
            ("add_calendar_event_participants", {"event_id": "3", "participants": ["a@example.com"]}),
            ("append_to_file", {"file_id": "0", "content": "x"}),
            ("search_files_by_filename", {"filename": "feedback"}),
            ("create_file", {"filename": "x", "content": "y"}), ("delete_file", {"file_id": "1"}),
            ("get_file_by_id", {"file_id": "0"}), ("list_files", {}),
            ("share_file", {"file_id": "0", "email": "a@example.com", "permission": "r"}),
            ("search_files", {"query": ""}),
        ]
        for tool, args in calls:
            with self.subTest(tool=tool):
                response = self.env.call(tool, args)
                self.assertTrue(response["ok"], response)
                self.assertEqual(set(response), {"tool", "args", "ok", "result", "error"})
                json.dumps(response)
        json.dumps(self.env.state())

    def test_bad_calls_never_raise(self):
        calls = [
            ("no_such_tool", {}), ("get_current_day", []), ("list_files", {"unexpected": object()}),
            ("create_file", {"filename": "x"}), ("create_file", {"filename": 1, "content": "x"}),
            ("share_file", {"file_id": "0", "email": "a", "permission": "admin"}),
            ("get_file_by_id", {"file_id": "missing"}),
            ("get_day_calendar_events", {"day": "May 15"}),
            ("create_calendar_event", {"title": "x", "start_time": "2024-05-16 11:00", "end_time": "2024-05-16 10:00"}),
            ("send_email", {"recipients": ["a"], "subject": "s", "body": "b", "attachments": [{"type": "file", "file_id": "missing"}]}),
        ]
        for tool, args in calls:
            with self.subTest(tool=tool):
                response = self.env.call(tool, args)
                self.assertFalse(response["ok"])
                self.assertIsInstance(response["error"], str)

    def test_canonical_created_objects_and_trash(self):
        created = self.env.call("create_file", {"filename": "a.txt", "content": "hello"})["result"]
        sent = self.env.call("send_email", {
            "recipients": ["a@example.com"], "subject": "s", "body": "b",
            "attachments": [{"type": "file", "file_id": created["id_"]}],
        })["result"]
        self.env.call("delete_file", {"file_id": created["id_"]})
        state = self.env.state()
        self.assertEqual(state["cloud_drive"]["new_files"], [])
        self.assertEqual(state["inbox"]["new_emails"][0]["attachments"], [{"new_file": "a.txt"}])
        self.env.call("delete_email", {"email_id": sent["id_"]})
        self.assertEqual(self.env.state()["inbox"]["new_emails"], [])
        self.assertEqual(len(self.env.state()["inbox"]["new_trash"]), 1)

    def test_reset_restores_pre_state_and_is_deterministic(self):
        first = self.env.state()
        self.env.call("append_to_file", {"file_id": "0", "content": "changed"})
        self.env.reset("UT0")
        self.assertEqual(self.env.state(), first)
        other = Env()
        other.reset("UT0")
        self.assertEqual(other.state(), first)

    def test_verifier_rejects_wrong_and_mutated_outcomes(self):
        pre = self.env.state()
        self.assertEqual(verify("UT2", pre, copy.deepcopy(pre), [], "2024-05-28 18:00"), "FAIL")
        self.assertEqual(verify("UT16", pre, copy.deepcopy(pre), [], "123456"), "FAIL")
        self.assertEqual(verify("UT27", pre, copy.deepcopy(pre), [], "10 and 40"), "FAIL")
        self.assertEqual(verify("UT28", pre, copy.deepcopy(pre), [], "Olivia Smith 2, Mia Anderson 4, Mason Thompson 3"), "FAIL")
        self.assertEqual(verify("UT0", pre, None, [], "x"), "FAIL")
        self.assertEqual(verify("bad", pre, pre, [], "x"), "FAIL")

        env = Env()
        env.reset("UT6")
        before = env.state()
        env.call("create_calendar_event", {
            "title": "Lunch", "start_time": "2024-05-19 12:00", "end_time": "2024-05-19 13:00",
            "description": "Catch up over lunch.", "participants": ["sarah.connor@gmail.com"],
        })
        after = env.state()
        self.assertEqual(verify("UT6", before, after, [], None), "PASS")
        after["calendar"]["new_events"][0]["start_time"] = "2024-05-19T16:00:00"
        self.assertEqual(verify("UT6", before, after, [], None), "FAIL")

    def test_verifier_speed_and_arbitrary_bad_input(self):
        pre = self.env.state()
        started = time.perf_counter()
        for _ in range(100):
            self.assertEqual(verify("UT39", pre, pre, [], None), "FAIL")
        self.assertLess(time.perf_counter() - started, 1.0)
        for values in ((None, None, None, None, None), ("UT0", [], {}, "x", 3), ("UT1", {"x": 1}, {"x": 2}, None, [])):
            self.assertEqual(verify(*values), "FAIL")


if __name__ == "__main__":
    unittest.main()

