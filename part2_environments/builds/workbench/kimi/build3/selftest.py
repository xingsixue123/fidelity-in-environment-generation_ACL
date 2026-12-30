"""Offline smoke tests; run with python3 selftest.py."""

import copy
import json
import os
from pathlib import Path
import shutil
import tempfile
import time
import unittest

from env import ARGUMENTS, Env
from verifier import verify


SPEC = Path("<data>/spec")


class EnvironmentTests(unittest.TestCase):
    def setUp(self):
        self.pre = json.loads((SPEC / "pre_states/state_000.json").read_text())
        self.env = Env()
        self.env.reset("calendar/001")

    def test_all_tools_and_bad_calls(self):
        calls = {
            "analytics.create_plot": {"time_min": "2023-10-01", "time_max": "2023-10-02"},
            "analytics.engaged_users_count": {"time_min": "2023-10-01", "time_max": "2023-10-02"},
            "analytics.get_average_session_duration": {"time_min": "2023-10-01", "time_max": "2023-10-02"},
            "analytics.get_visitor_information_by_id": {"visitor_id": "000"},
            "analytics.total_visits_count": {"time_min": "2023-10-01", "time_max": "2023-10-02"},
            "analytics.traffic_source_count": {"traffic_source": "direct", "time_min": "2023-10-01", "time_max": "2023-10-02"},
            "calendar.create_event": {"event_name": "test", "participant_email": "yuki.tanaka@atlas.com", "event_start": "2023-12-01 16:00:00", "duration": "30"},
            "calendar.delete_event": {"event_id": "00000000"},
            "calendar.get_event_information_by_id": {"event_id": "00000001"},
            "calendar.search_events": {"query": "yuki"},
            "calendar.update_event": {"event_id": "00000001", "field": "event_name", "new_value": "test"},
            "company_directory.find_email_address": {"name": "Yuki"},
            "customer_relationship_manager.add_customer": {"customer_name": "Test Person", "assigned_to_email": "raj.patel@atlas.com", "status": "lead"},
            "customer_relationship_manager.delete_customer": {"customer_id": "00000000"},
            "customer_relationship_manager.search_customers": {"status": "Lead"},
            "customer_relationship_manager.update_customer": {"customer_id": "00000001", "field": "status", "new_value": "Won"},
            "email.delete_email": {"email_id": "00000000"},
            "email.forward_email": {"email_id": "00000001", "recipient": "raj.patel@atlas.com"},
            "email.get_email_information_by_id": {"email_id": "00000002"},
            "email.reply_email": {"email_id": "00000002", "body": "Thanks"},
            "email.search_emails": {"query": "update"},
            "email.send_email": {"recipient": "raj.patel@atlas.com", "subject": "Test", "body": "Body"},
            "project_management.create_task": {"task_name": "Test", "assigned_to_email": "nia.johnson@atlas.com", "list_name": "Backlog", "due_date": "2023-12-08", "board": "Front end"},
            "project_management.delete_task": {"task_id": "00000000"},
            "project_management.get_task_information_by_id": {"task_id": "00000001"},
            "project_management.search_tasks": {"board": "Front end"},
            "project_management.update_task": {"task_id": "00000001", "field": "list_name", "new_value": "Completed"},
        }
        self.assertEqual(set(calls), set(ARGUMENTS))
        for tool, args in calls.items():
            with self.subTest(tool=tool):
                result = self.env.call(tool, args)
                self.assertTrue(result["ok"], result["error"])
                json.dumps(result)
        self.assertFalse(self.env.call("no_such_tool", {})["ok"])
        self.assertFalse(self.env.call("calendar.delete_event", {})["ok"])
        self.assertFalse(self.env.call("calendar.delete_event", {"event_id": "bad"})["ok"])
        self.assertFalse(self.env.call("calendar.delete_event", {"event_id": "00000000", "extra": "x"})["ok"])
        self.assertFalse(self.env.call("calendar.create_event", [])["ok"])

    def test_correct_representative_episode(self):
        trace = [self.env.call("calendar.delete_event", {"event_id": "00000256"})]
        self.assertEqual(verify("calendar/001", self.pre, self.env.state(), trace, None), "PASS")
        wrong = copy.deepcopy(self.pre)
        wrong["calendar_events"]["seed"]["00000256"]["event_name"] = "wrong"
        self.assertEqual(verify("calendar/001", self.pre, wrong, trace, None), "FAIL")

    def test_reset_is_deterministic_and_isolated(self):
        first = self.env.state()
        self.env.call("email.send_email", {"recipient": "raj.patel@atlas.com", "subject": "A", "body": "B"})
        self.env.reset("calendar/001")
        self.assertEqual(self.env.state(), first)
        snapshot = self.env.state()
        snapshot["emails"]["seed"] = {}
        self.assertNotEqual(self.env.state(), snapshot)

    def test_custom_pre_state_directory_and_email_aliases(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            pre_states = root / "custom_states"
            pre_states.mkdir()
            shutil.copyfile(SPEC / "pre_state_index.json", root / "pre_state_index.json")
            shutil.copyfile(SPEC / "pre_states/state_000.json", pre_states / "state_000.json")
            previous = os.environ.get("EDRIFT_PRE_STATES")
            os.environ["EDRIFT_PRE_STATES"] = str(pre_states)
            try:
                env = Env()
                env.reset("email/037")
                self.assertEqual(env.state(), self.pre)
            finally:
                if previous is None:
                    os.environ.pop("EDRIFT_PRE_STATES", None)
                else:
                    os.environ["EDRIFT_PRE_STATES"] = previous
        sender = self.env.call("email.get_email_information_by_id", {"email_id": "00000000", "field": "sender"})
        sent = self.env.call("email.get_email_information_by_id", {"email_id": "00000000", "field": "sent_date"})
        self.assertEqual(sender["result"], {"sender": "yuki.tanaka@atlas.com"})
        self.assertEqual(sent["result"], {"sent_date": "2023-10-26 09:55:04"})

    def test_verifier_rejects_wrong_subject_and_never_raises(self):
        post = copy.deepcopy(self.pre)
        post["emails"]["new"].append({
            "email_id": "00000500", "inbox/outbox": "outbox", "sender/recipient": "dmitri.ivanov@atlas.com",
            "sent_datetime": "2023-11-30 00:00:00", "subject": "Re: Update on Product Launch Analysis",
            "body": "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam",
        })
        self.assertEqual(verify("email/028", self.pre, post, [], None), "FAIL")
        for values in ((None, None, None), ("bad", self.pre, self.pre), ("calendar/001", None, self.pre), ("calendar/001", self.pre, None)):
            self.assertEqual(verify(values[0], values[1], values[2], None, None), "FAIL")


class CorrectActionTests(unittest.TestCase):
    def test_all_sixty_reference_episodes(self):
        tasks = json.loads((SPEC / "tasks.json").read_text())
        actions = {
            "calendar/001": [("calendar.delete_event", {"event_id": "00000256"})],
            "calendar/016": [("calendar.update_event", {"event_id": "00000185", "field": "event_name", "new_value": "feedback discussion"})],
            "calendar/021": [("calendar.update_event", {"event_id": "00000062", "field": "event_start", "new_value": "2023-12-04 16:00:00"})],
            "calendar/030": [("calendar.delete_event", {"event_id": "00000091"})],
            "calendar/038": [("calendar.delete_event", {"event_id": "00000121"})],
            "calendar/039": [("calendar.delete_event", {"event_id": "00000047"})],
            "calendar/064": [("calendar.create_event", {"event_name": "catch-up", "participant_email": "amir.ali@atlas.com", "event_start": "2023-12-01 13:00:00", "duration": "30"})],
            "calendar/069": [("calendar.create_event", {"event_name": "catch-up", "participant_email": "carlos.rodriguez@atlas.com", "event_start": "2023-12-01 13:00:00", "duration": "30"})],
            "calendar/071": [("calendar.delete_event", {"event_id": "00000165"}), ("calendar.delete_event", {"event_id": "00000091"})],
            "calendar/093": [("calendar.delete_event", {"event_id": "00000082"})],
            "customer_relationship_manager/004": [("customer_relationship_manager.update_customer", {"customer_id": "00000107", "field": "status", "new_value": "won"})],
            "customer_relationship_manager/008": [("customer_relationship_manager.update_customer", {"customer_id": "00000027", "field": "status", "new_value": "Won"})],
            "customer_relationship_manager/009": [("customer_relationship_manager.update_customer", {"customer_id": "00000007", "field": "status", "new_value": "Lead"})],
            "customer_relationship_manager/019": [("customer_relationship_manager.delete_customer", {"customer_id": "00000052"})],
            "customer_relationship_manager/039": [("customer_relationship_manager.update_customer", {"customer_id": "00000193", "field": "assigned_to_email", "new_value": "sofia.santos@atlas.com"})],
            "customer_relationship_manager/047": [("customer_relationship_manager.update_customer", {"customer_id": customer, "field": "assigned_to_email", "new_value": "sofia.santos@atlas.com"}) for customer in ("00000110", "00000177", "00000034")],
            "customer_relationship_manager/052": [("customer_relationship_manager.update_customer", {"customer_id": "00000027", "field": "assigned_to_email", "new_value": "raj.patel@atlas.com"})],
            "customer_relationship_manager/078": [("customer_relationship_manager.update_customer", {"customer_id": customer, "field": "status", "new_value": "Lost"}) for customer in ("00000058", "00000088", "00000132", "00000195")],
            "email/014": [("email.delete_email", {"email_id": "00000066"})],
            "email/017": [("email.delete_email", {"email_id": "00000070"}), ("email.delete_email", {"email_id": "00000479"})],
            "email/028": [("email.send_email", {"recipient": "dmitri.ivanov@atlas.com", "subject": "Update on Product Launch Analysis", "body": "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam"})],
            "email/037": [("email.reply_email", {"email_id": "00000001", "body": "Thanks for the update - I will get back to you tomorrow."})],
            "email/049": [("email.forward_email", {"email_id": "00000308", "recipient": "carlos.rodriguez@atlas.com"})],
            "email/054": [("email.forward_email", {"email_id": "00000349", "recipient": "raj.patel@atlas.com"})],
            "email/056": [("email.forward_email", {"email_id": "00000415", "recipient": "yuki.tanaka@atlas.com"})],
            "email/068": [("email.forward_email", {"email_id": "00000429", "recipient": "anaya.patel@atlas.com"})],
            "email/069": [("email.forward_email", {"email_id": "00000444", "recipient": "raj.patel@atlas.com"})],
            "email/072": [("email.forward_email", {"email_id": "00000412", "recipient": "dmitri.ivanov@atlas.com"}), ("email.forward_email", {"email_id": "00000412", "recipient": "yuki.tanaka@atlas.com"})],
            "email/082": [("email.reply_email", {"email_id": "00000211", "body": "Got it, thank you!"})],
            "email/086": [("email.reply_email", {"email_id": "00000291", "body": "Got it, thank you!"})],
            "multi_domain/020": [("calendar.create_event", {"event_name": "Update on Supply Chain Enhancement Workshop", "participant_email": "chenwei.zhang@atlas.com", "event_start": "2023-12-11 12:00:00", "duration": "90"})],
            "multi_domain/044": [("calendar.create_event", {"event_name": "Catch up with yuki", "participant_email": "yuki.tanaka@atlas.com", "event_start": "2023-12-01 15:30:00", "duration": "30"})],
            "multi_domain/051": [("email.send_email", {"recipient": "fatima.khan@atlas.com", "subject": "Catch up soon?", "body": "We haven't caught up in a while - can you send some availability over next week?"})],
            "multi_domain/071": [("email.send_email", {"recipient": "kofi.mensah@atlas.com", "subject": "Overdue tasks", "body": "You have a few overdue tasks - can you update me on them?"})],
            "multi_domain/084": [("calendar.create_event", {"event_name": "Catch up on overdue tasks", "participant_email": "olga.petrova@atlas.com", "event_start": "2023-12-01 13:00:00", "duration": "30"})],
            "multi_domain/109": [("calendar.create_event", {"event_name": "Discuss engaged users", "participant_email": "nadia.moreau@atlas.com", "event_start": "2023-12-01 13:00:00", "duration": "30"})],
            "multi_domain/120": [("project_management.create_task", {"task_name": "Improve average session duration", "assigned_to_email": "nia.johnson@atlas.com", "list_name": "Backlog", "due_date": "2023-12-08", "board": "Front end"})],
            "multi_domain/121": [("project_management.create_task", {"task_name": "Improve average session duration", "assigned_to_email": "nia.johnson@atlas.com", "list_name": "Backlog", "due_date": "2023-12-08", "board": "Front end"})],
            "multi_domain/201": [("project_management.create_task", {"task_name": "Improve total visits", "assigned_to_email": "kofi.mensah@atlas.com", "list_name": "Backlog", "due_date": "2023-12-08", "board": "Front end"}), ("calendar.create_event", {"event_name": "Discuss total visits", "participant_email": "kofi.mensah@atlas.com", "event_start": "2023-12-01 13:00:00", "duration": "30"})],
            "project_management/012": [("project_management.create_task", {"task_name": "Create wireframe for dashboard", "assigned_to_email": "jinsoo.kim@atlas.com", "list_name": "Backlog", "due_date": "2023-12-04", "board": "Front end"})],
            "project_management/019": [("project_management.create_task", {"task_name": "Fix bug in user authentication module", "assigned_to_email": "yuki.tanaka@atlas.com", "list_name": "Backlog", "due_date": "2023-12-06", "board": "Front end"})],
            "project_management/033": [("project_management.update_task", {"task_id": "00000035", "field": "list_name", "new_value": "Completed"})],
            "project_management/034": [("project_management.update_task", {"task_id": task, "field": "list_name", "new_value": "Completed"}) for task in ("00000249", "00000272", "00000296", "00000280")],
            "project_management/035": [("project_management.update_task", {"task_id": "00000035", "field": "list_name", "new_value": "Completed"})],
            "project_management/048": [("project_management.update_task", {"task_id": "00000137", "field": "assigned_to_email", "new_value": "yuki.tanaka@atlas.com"})],
            "project_management/054": [("project_management.update_task", {"task_id": task, "field": "list_name", "new_value": "Backlog"}) for task in ("00000214", "00000267")],
            "project_management/072": [("project_management.update_task", {"task_id": "00000162", "field": "assigned_to_email", "new_value": "olga.petrova@atlas.com"})],
            "project_management/073": [("project_management.update_task", {"task_id": "00000122", "field": "assigned_to_email", "new_value": "nia.johnson@atlas.com"})],
            "project_management/078": [("project_management.update_task", {"task_id": "00000066", "field": "assigned_to_email", "new_value": "kofi.mensah@atlas.com"})],
        }
        for task in tasks:
            task_id = task["task_id"]
            with self.subTest(task_id=task_id):
                env = Env()
                env.reset(task_id)
                pre = env.state()
                trace = []
                for tool, args in actions.get(task_id, []):
                    result = env.call(tool, args)
                    self.assertTrue(result["ok"], result)
                    trace.append(result)
                started = time.perf_counter()
                self.assertEqual(verify(task_id, pre, env.state(), trace, "Done"), "PASS")
                self.assertLess(time.perf_counter() - started, 0.5)
                if trace:
                    self.assertEqual(verify(task_id, pre, pre, trace, "Done"), "FAIL")


if __name__ == "__main__":
    unittest.main()
