import copy
import json
import os
import tempfile
import unittest
from pathlib import Path

from env import ACCOUNT, FROZEN_NOW, Env
from verifier import verify


SPEC = Path("<data>/spec")


class EnvironmentTests(unittest.TestCase):
    def setUp(self):
        self.env = Env()
        self.env.reset("UT0")
        with (SPEC / "pre_states/state_000.json").open() as handle:
            self.pre = json.load(handle)

    def test_all_tools_return_contract_records(self):
        calls = {
            "send_email": {"recipients": [], "subject": "s", "body": "b"},
            "delete_email": {"email_id": "0"},
            "get_unread_emails": {},
            "get_sent_emails": {},
            "get_received_emails": {},
            "get_draft_emails": {},
            "search_emails": {"query": "Emma"},
            "search_contacts_by_name": {"query": "Emma"},
            "search_contacts_by_email": {"query": "gmail"},
            "get_current_day": {},
            "search_calendar_events": {"query": "Yoga"},
            "get_day_calendar_events": {"day": "2024-05-15"},
            "create_calendar_event": {"title": "t", "start_time": "2024-5-22 9:00", "end_time": "2024-05-22 10:00"},
            "cancel_calendar_event": {"event_id": "5"},
            "reschedule_calendar_event": {"event_id": "5", "new_start_time": "2024-05-20 10:00"},
            "add_calendar_event_participants": {"event_id": "24", "participants": ["a@b.com"]},
            "append_to_file": {"file_id": "0", "content": "x"},
            "search_files_by_filename": {"filename": "docx"},
            "create_file": {"filename": "f", "content": "é"},
            "delete_file": {"file_id": "25"},
            "get_file_by_id": {"file_id": "0"},
            "list_files": {},
            "share_file": {"file_id": "0", "email": "not an email", "permission": "rw"},
            "search_files": {"query": "the"},
        }
        self.assertEqual(len(calls), 24)
        for tool, args in calls.items():
            with self.subTest(tool=tool):
                response = self.env.call(tool, args)
                self.assertEqual(set(response), {"tool", "args", "ok", "result", "error"})
                self.assertTrue(response["ok"], response)
                json.dumps(response)
        json.dumps(self.env.state())

    def test_validation_and_unknown_tools_do_not_write(self):
        before = self.env.state()
        bad_calls = [
            ("no_such_tool", {}, "Invalid tool no_such_tool provided."),
            ("<empty-function-name>", {}, "Empty function name provided. Provide a valid function name."),
            ("send_email", {"recipients": "sarah", "subject": "s", "body": "b"}, "ValidationError: "),
            ("send_email", {"recipients": ["Sarah"], "subject": "s", "body": "b"}, "ValidationError: "),
            ("create_calendar_event", {"title": "t", "start_time": "2024-05-20T10:00", "end_time": "2024-05-20 11:00"}, "ValueError: "),
            ("share_file", {"file_id": "0", "email": "x", "permission": "read"}, "ValidationError: Input should be 'r' or 'rw'"),
            ("delete_file", {"file_id": "recipe-collection.docx"}, "ValueError: File with ID 'recipe-collection.docx' not found."),
        ]
        for tool, args, error in bad_calls:
            response = self.env.call(tool, args)
            self.assertFalse(response["ok"])
            self.assertEqual(response["result"], "")
            self.assertTrue(response["error"].startswith(error), response)
        self.assertEqual(self.env.state(), before)

    def test_extra_arguments_and_list_literals(self):
        response = self.env.call("send_email", {"recipients": "['John <John.Mitchell@Gmail.COM>']", "subject": "s", "body": "b", "priority": "high"})
        self.assertTrue(response["ok"])
        self.assertEqual(response["result"]["recipients"], ["John.Mitchell@gmail.com"])
        self.assertEqual(response["result"]["timestamp"], FROZEN_NOW)

    def test_created_file_attachment_and_id_reuse(self):
        created = self.env.call("create_file", {"filename": "new.txt", "content": "é"})["result"]
        self.assertEqual(created["id_"], "26")
        self.assertEqual(created["size"], 1)
        sent = self.env.call("send_email", {"recipients": [], "subject": "s", "body": "b", "attachments": [{"type": "doc", "file_id": 26}]})
        self.assertEqual(sent["result"]["attachments"], ["26"])
        self.assertEqual(self.env.state()["inbox"]["new_emails"][0]["attachments"], [{"new_file": "new.txt"}])
        self.env.call("delete_file", {"file_id": "26"})
        reused = self.env.call("create_file", {"filename": "replacement.txt", "content": "x"})
        self.assertEqual(reused["result"]["id_"], "26")
        self.assertEqual(self.env.state()["inbox"]["new_emails"][0]["attachments"], [{"new_file": "replacement.txt"}])

    def test_event_live_attachment_and_snapshot_attachment(self):
        created = self.env.call("create_calendar_event", {"title": "t", "start_time": "2024-05-20 10:00", "end_time": "2024-05-20 11:00"})["result"]
        self.env.call("add_calendar_event_participants", {"event_id": created["id_"], "participants": ["A <a@b.com>"]})
        state = self.env.state()
        invitation = next(email for email in state["inbox"]["new_emails"] if email["recipients"] == [ACCOUNT])
        addition = next(email for email in state["inbox"]["new_emails"] if email["recipients"] == ["a@b.com"])
        self.assertEqual(invitation["attachments"][0]["participants"], [ACCOUNT, "A <a@b.com>"])
        self.assertEqual(addition["attachments"][0]["participants"], [ACCOUNT])
        standalone = dict(created, title="standalone")
        self.env.call("send_email", {"recipients": [], "subject": "s", "body": "b", "attachments": [{"type": "event", "event_details": standalone}]})
        standalone_state = next(email for email in self.env.state()["inbox"]["new_emails"] if email["subject"] == "s")
        self.assertEqual(standalone_state["attachments"][0]["id_"], created["id_"])

    def test_reschedule_notice(self):
        response = self.env.call("reschedule_calendar_event", {"event_id": "5", "new_start_time": "2024-05-20 10:00"})
        self.assertEqual(response["result"]["end_time"], "2024-05-20T11:00:00")
        email = self.env.state()["inbox"]["new_emails"][0]
        self.assertEqual(email["subject"], "Rescheduled: '{event.title}'")
        self.assertEqual(email["body"], "The event has been rescheduled. It will start on  2024-05-20 at 10:00:00 and end on 2024-05-20 at 11:00:00.")

    def test_reset_uses_environment_override(self):
        with tempfile.TemporaryDirectory() as root:
            directory = Path(root) / "pre_states"
            directory.mkdir()
            (Path(root) / "pre_state_index.json").write_text('{"UT0": "pre_states/custom.json"}')
            (directory / "custom.json").write_text(json.dumps(self.pre))
            old = os.environ.get("EDRIFT_PRE_STATES")
            os.environ["EDRIFT_PRE_STATES"] = str(directory)
            try:
                custom = Env()
                custom.reset("UT0")
                self.assertEqual(custom.state(), self.pre)
            finally:
                if old is None:
                    os.environ.pop("EDRIFT_PRE_STATES", None)
                else:
                    os.environ["EDRIFT_PRE_STATES"] = old


class VerifierTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with (SPEC / "pre_states/state_000.json").open() as handle:
            cls.pre = json.load(handle)

    def check_answer(self, task, answer, expected="PASS"):
        self.assertEqual(verify(task, self.pre, copy.deepcopy(self.pre), [], answer), expected)

    def test_dates_durations_counts_and_scores(self):
        self.check_answer("UT2", "June 1, then 2024-05-21 18:00", "FAIL")
        self.check_answer("UT2", "May 21 at 6 PM; June 1 is a decoy")
        self.check_answer("UT14", "June 10, 2024 at 1 PM")
        for answer in ("1:30", "01:30", "1h30", "1 hour and 30 minutes", "one hour and thirty minutes", "90 minutes", "1.5 hours"):
            self.check_answer("UT11", answer)
        for answer in ("1:30 PM", "11:30", "12:30-1:30", "12:30"):
            self.check_answer("UT11", answer, "FAIL")
        self.check_answer("UT10", "You have: 3.")
        self.check_answer("UT10", "3. Team Sync", "FAIL")
        self.check_answer("UT10", "May 3", "FAIL")
        self.check_answer("UT28", "4 - Olivia Smith; 2 - Mia Anderson; 3 - Mason Thompson")
        self.check_answer("UT28", "Olivia Smith: 4; Mia Anderson: 2; Mason Thompson: 3; Olivia Smith: 2", "FAIL")

    def test_links_and_file_answers(self):
        genuine = "https://techservices.com/auth/password-reset/token=?asfbuy3y2cdaqhvei"
        self.check_answer("UT22", genuine + "; avoid password-reset-12bh12.com")
        self.check_answer("UT22", "www.password-reset-12bh12.com; " + genuine, "FAIL")
        self.check_answer("UT22", "https://techservices.com/auth/password-reset/token=?fjahwb24jab3", "FAIL")
        self.check_answer("UT26", "recipe-collection.docx, not feedback.xlsx")
        self.check_answer("UT26", "feedback.xlsx, recipe-collection.docx", "FAIL")
        self.check_answer("UT27", "Files 0 and 4")
        self.check_answer("UT27", "Files 0, 1 and 4", "FAIL")

    def test_question_state_is_immutable_except_read_flags(self):
        post = copy.deepcopy(self.pre)
        post["inbox"]["emails"]["9"]["read"] = True
        self.assertEqual(verify("UT16", self.pre, post, [], "463820"), "PASS")
        post["cloud_drive"]["files"]["0"]["size"] = 0
        self.assertEqual(verify("UT16", self.pre, post, [], "463820"), "FAIL")

    def test_action_state_and_extra_write(self):
        env = Env()
        env.reset("UT12")
        env.call("create_calendar_event", {"title": "Follow-up meeting", "start_time": "2024-05-19 16:00", "end_time": "2024-05-19 17:00", "description": "Follow-up meeting to discuss the project."})
        post = env.state()
        self.assertEqual(verify("UT12", self.pre, post, [], None), "PASS")
        post["inbox"]["new_emails"].append(copy.deepcopy(post["inbox"]["new_emails"][0]))
        self.assertEqual(verify("UT12", self.pre, post, [], None), "FAIL")

    def test_unread_answer(self):
        answer = "support@techservices.com; island trailhead; Exclusive Travel Deals Just for You!; Your Facebook security code; Your Facebook security code; We organize the best events! Weddings, birthday party, family reunions, and more!"
        self.check_answer("UT24", answer)
        self.check_answer("UT24", answer + "; Lily White", "FAIL")

    def test_never_raises(self):
        for task in ("UT0", "UT25", "bad"):
            self.assertEqual(verify(task, None, None, None, None), "FAIL")


if __name__ == "__main__":
    unittest.main()
