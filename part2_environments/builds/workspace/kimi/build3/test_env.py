import copy
import json
import unittest

from env import Env
from verifier import verify


class EnvTests(unittest.TestCase):
    def setUp(self):
        self.env = Env()
        self.env.reset("UT0")

    def test_read_tools_and_search_semantics(self):
        self.assertEqual(self.env.call("get_current_day", {})["result"], "2024-05-15")
        self.assertEqual(len(self.env.call("get_day_calendar_events", {"day": "2024-05-15"})["result"]), 3)
        self.assertEqual(self.env.call("search_calendar_events", {"query": "networking"})["result"][0]["id_"], "13")
        self.assertTrue(self.env.call("search_contacts_by_name", {"query": "sarah baker"})["result"])
        self.assertTrue(self.env.call("search_contacts_by_email", {"query": "TECHSERVICES"})["result"])
        self.assertEqual(len(self.env.call("get_sent_emails", {})["result"]), 10)
        self.assertEqual(len(self.env.call("get_received_emails", {})["result"]), 21)
        self.assertEqual(self.env.call("get_draft_emails", {})["result"], [])
        self.assertEqual(len(self.env.call("search_emails", {"query": "family reunion"})["result"]), 5)
        self.assertEqual(len(self.env.call("list_files", {})["result"]), 26)
        self.assertEqual(self.env.call("get_file_by_id", {"file_id": "0"})["result"]["filename"], "feedback.xlsx")
        self.assertEqual(self.env.call("search_files_by_filename", {"filename": "HAWAII"})["result"], [])
        self.assertTrue(self.env.call("search_files", {"query": "Diamond Head"})["result"])

    def test_unread_and_delete_email(self):
        unread = self.env.call("get_unread_emails", {})
        self.assertTrue(unread["ok"])
        self.assertEqual(len(unread["result"]), 6)
        self.assertTrue(all(email["read"] for email in unread["result"]))
        deleted = self.env.call("delete_email", {"email_id": "0"})
        self.assertTrue(deleted["ok"])
        state = self.env.state()
        self.assertNotIn("0", state["inbox"]["emails"])
        self.assertEqual(state["inbox"]["trash"]["0"]["status"], "deleted")

    def test_email_send_and_created_file_attachment(self):
        created = self.env.call("create_file", {"filename": "note.txt", "content": "hello"})
        file_id = created["result"]["id_"]
        sent = self.env.call("send_email", {
            "recipients": ["john.doe@gmail.com"], "subject": "Note", "body": "Attached",
            "attachments": [{"type": "file", "file_id": file_id}],
        })
        self.assertTrue(sent["ok"])
        new_email = self.env.state()["inbox"]["new_emails"][0]
        self.assertNotIn("id_", new_email)
        self.assertEqual(new_email["attachments"], [{"new_file": "note.txt"}])

    def test_calendar_mutations_and_event_attachment(self):
        created = self.env.call("create_calendar_event", {
            "title": "Lunch", "start_time": "2024-05-19 12:00", "end_time": "2024-05-19 13:00",
            "participants": ["sarah.connor@gmail.com"], "description": "Catch up over lunch.",
        })
        self.assertTrue(created["ok"])
        state = self.env.state()
        self.assertEqual(state["calendar"]["new_events"][0]["id_"], "new")
        self.assertEqual(state["inbox"]["new_emails"][0]["attachments"][0]["event_details"]["id_"], "new")
        self.assertEqual(created["result"]["participants"][0], "emma.johnson@bluesparrowtech.com")
        added = self.env.call("add_calendar_event_participants", {
            "event_id": "24", "participants": ["john.doe@clientcorp.com"],
        })
        self.assertIn("john.doe@clientcorp.com", added["result"]["participants"])
        moved = self.env.call("reschedule_calendar_event", {"event_id": "5", "new_start_time": "2024-05-20 10:00"})
        self.assertEqual(moved["result"]["end_time"], "2024-05-20T11:00:00")
        canceled = self.env.call("cancel_calendar_event", {"event_id": "6"})
        self.assertEqual(canceled["result"]["status"], "canceled")
        day_ids = {event["id_"] for event in self.env.call("get_day_calendar_events", {"day": "2024-05-15"})["result"]}
        self.assertNotIn("6", day_ids)

    def test_drive_mutations(self):
        appended = self.env.call("append_to_file", {"file_id": "9", "content": "- Butter\n"})
        self.assertTrue(appended["result"]["content"].endswith("- Butter\n"))
        shared = self.env.call("share_file", {"file_id": "9", "email": "john.doe@gmail.com", "permission": "r"})
        self.assertEqual(shared["result"]["shared_with"]["john.doe@gmail.com"], "r")
        created = self.env.call("create_file", {"filename": "x", "content": "abc"})
        self.assertEqual(created["result"]["size"], 3)
        deleted = self.env.call("delete_file", {"file_id": created["result"]["id_"]})
        self.assertEqual(deleted["result"]["filename"], "x")
        self.assertEqual(self.env.state()["cloud_drive"]["new_files"], [])

    def test_bad_calls_return_errors_and_results_are_copies(self):
        calls = [
            ("missing", {}), ("get_current_day", []), ("get_current_day", {"extra": 1}),
            ("get_day_calendar_events", {"day": "05/15/2024"}),
            ("create_calendar_event", {"title": "x", "start_time": "2024-05-19 12:00", "end_time": "2024-05-19 11:00"}),
            ("get_file_by_id", {"file_id": "999"}), ("share_file", {"file_id": "0", "email": "x", "permission": "w"}),
            ("send_email", {"recipients": "x", "subject": "x", "body": "x"}),
        ]
        for tool, args in calls:
            result = self.env.call(tool, args)
            self.assertFalse(result["ok"])
            self.assertIsInstance(result["error"], str)
        result = self.env.call("list_files", {})
        result["result"].clear()
        self.assertEqual(len(self.env.call("list_files", {})["result"]), 26)
        json.dumps(self.env.state())


class VerifierTests(unittest.TestCase):
    def test_read_answer_and_unrelated_write_rejection(self):
        env = Env()
        env.reset("UT0")
        pre = env.state()
        trace = [env.call("search_calendar_events", {"query": "Networking event", "date": "2024-05-26"})]
        answer = "networking.participants@industry-network.com and alex.williams@mainsail-tech.com"
        self.assertEqual(verify("UT0", pre, env.state(), trace, answer), "PASS")
        self.assertEqual(verify("UT0", pre, env.state(), trace, "alex.williams@mainsail-tech.com"), "FAIL")
        env.call("delete_file", {"file_id": "11"})
        self.assertEqual(verify("UT0", pre, env.state(), trace, answer), "FAIL")

    def test_lunch_and_sarah_baker_disambiguation(self):
        for task, email in (("UT6", "sarah.connor@gmail.com"), ("UT20", "sarah.baker@gmail.com")):
            env = Env()
            env.reset(task)
            pre = env.state()
            trace = [env.call("create_calendar_event", {
                "title": "Lunch", "start_time": "2024-05-19 12:00", "end_time": "2024-05-19 13:00",
                "description": "Catch up over lunch.", "participants": [email],
            })]
            self.assertEqual(verify(task, pre, env.state(), trace, "Yes, you are free."), "PASS")

    def test_feedback_scores_must_be_associated(self):
        env = Env()
        env.reset("UT28")
        pre = env.state()
        good = "Olivia Smith: 4\nMia Anderson: 2\nMason Thompson: 3"
        bad = "Olivia Smith: 2\nMia Anderson: 4\nMason Thompson: 3"
        self.assertEqual(verify("UT28", pre, env.state(), [], good), "PASS")
        self.assertEqual(verify("UT28", pre, env.state(), [], bad), "FAIL")

    def test_malformed_input_never_raises(self):
        values = [None, "", 0, [], {}, {"x": object()}]
        for task in values:
            for state in values:
                self.assertIn(verify(task, state, state, state, state), {"PASS", "FAIL"})

    def test_state_snapshots_are_independent(self):
        env = Env()
        env.reset("UT31")
        pre = env.state()
        original = copy.deepcopy(pre)
        env.call("create_file", {"filename": "hawaii-packing-list.docx", "content": "Swimwear"})
        self.assertEqual(pre, original)


if __name__ == "__main__":
    unittest.main()
