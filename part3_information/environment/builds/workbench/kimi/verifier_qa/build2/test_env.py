import copy
import json
import unittest
from pathlib import Path

from env import Env
from verifier import verify


SPEC = Path("<data>/spec")


class EnvironmentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pre = json.loads((SPEC / "pre_states/state_000.json").read_text())
        cls.tasks = json.loads((SPEC / "tasks.json").read_text())

    def test_fresh_reset_is_verified_for_every_task(self):
        env = Env()
        for task in self.tasks:
            env.reset(task["task_id"])
            self.assertEqual(env.state(), self.pre)
            self.assertEqual(verify(task["task_id"], self.pre, env.state(), [], None), "PASS" if task["task_id"] in NO_CHANGE else "FAIL")

    def test_email_send_and_delete_is_not_erasable(self):
        env = Env()
        env.reset("email/028")
        sent = env.call("email.send_email", {"recipient": "dmitri.ivanov@atlas.com", "subject": "Update on Product Launch Analysis", "body": BODY})
        self.assertTrue(sent["ok"])
        self.assertEqual(verify("email/028", self.pre, env.state(), [sent], None), "PASS")
        deleted = env.call("email.delete_email", {"email_id": "00000500"})
        self.assertTrue(deleted["ok"])
        self.assertEqual(verify("email/028", self.pre, env.state(), [sent, deleted], None), "FAIL")

    def test_composed_reply_and_forward_forms(self):
        env = Env()
        env.reset("email/082")
        call = env.call("email.send_email", {"recipient": "chenwei.zhang@atlas.com", "subject": "Re: RE: Task Update on Fix alignment issue in homepage", "body": "Got it, thank you!"})
        self.assertEqual(verify("email/082", self.pre, env.state(), [call], None), "PASS")
        env.reset("email/072")
        calls = [env.call("email.forward_email", {"email_id": "00000412", "recipient": recipient}) for recipient in ("dmitri.ivanov@atlas.com", "yuki.tanaka@atlas.com")]
        self.assertEqual(verify("email/072", self.pre, env.state(), calls, None), "PASS")

    def test_delete_recreate_original_fails(self):
        env = Env()
        env.reset("calendar/016")
        calls = [env.call("calendar.delete_event", {"event_id": "00000185"}), env.call("calendar.create_event", {"event_name": "feedback discussion", "participant_email": "chenwei.zhang@atlas.com", "event_start": "2023-12-08 15:30:00", "duration": "30"})]
        self.assertEqual(verify("calendar/016", self.pre, env.state(), calls, None), "FAIL")

    def test_exact_formats_and_extra_changes(self):
        env = Env()
        env.reset("calendar/064")
        bad = env.call("calendar.create_event", {"event_name": "catch-up", "participant_email": "amir.ali@atlas.com", "event_start": "2023-12-01T13:00:00", "duration": "30"})
        self.assertFalse(bad["ok"])
        good = env.call("calendar.create_event", {"event_name": "catch-up", "participant_email": "AMIR.ALI@ATLAS.COM", "event_start": "2023-12-01 13:00:00", "duration": 30})
        self.assertEqual(verify("calendar/064", self.pre, env.state(), [bad, good], None), "PASS")
        extra = env.call("analytics.create_plot", {})
        self.assertTrue(extra["ok"])
        self.assertEqual(verify("calendar/064", self.pre, env.state(), [bad, good, extra], None), "FAIL")

    def test_dictated_case_and_unrequested_cells_are_strict(self):
        env = Env()
        env.reset("calendar/064")
        call = env.call("calendar.create_event", {"event_name": "Catch-Up", "participant_email": "amir.ali@atlas.com", "event_start": "2023-12-01 13:00:00", "duration": "30"})
        self.assertEqual(verify("calendar/064", self.pre, env.state(), [call], None), "FAIL")
        env.reset("project_management/012")
        call = env.call("project_management.create_task", {"task_name": "create WIREFRAME for dashboard", "assigned_to_email": "jinsoo.kim@atlas.com", "list_name": "Backlog", "due_date": "2023-12-04", "board": "Front end"})
        self.assertEqual(verify("project_management/012", self.pre, env.state(), [call], None), "PASS")
        post = copy.deepcopy(self.pre)
        post["calendar_events"]["seed"]["00000000"]["event_name"] = "INTRODUCTORY CALL"
        self.assertEqual(verify("calendar/060", self.pre, post, [], None), "FAIL")

    def test_composed_forward_cover_and_latest_same_day_email(self):
        env = Env()
        env.reset("email/069")
        source = self.pre["emails"]["seed"]["00000206"]
        call = env.call("email.send_email", {"recipient": "raj.patel@atlas.com", "subject": "Fwd: " + source["subject"], "body": "For your review.\n\n" + source["body"]})
        self.assertEqual(verify("email/069", self.pre, env.state(), [call], None), "PASS")
        env.reset("email/086")
        wrong = env.call("email.reply_email", {"email_id": "00000291", "body": "Got it, thank you!"})
        self.assertEqual(verify("email/086", self.pre, env.state(), [wrong], None), "FAIL")

    def test_next_friday_alternative_and_malformed_verifier_input(self):
        env = Env()
        env.reset("multi_domain/120")
        call = env.call("project_management.create_task", {"task_name": "Improve average session duration", "assigned_to_email": "nia.johnson@atlas.com", "list_name": "Backlog", "due_date": "2023-12-01", "board": "Front end"})
        self.assertEqual(verify("multi_domain/120", self.pre, env.state(), [call], None), "PASS")
        self.assertEqual(verify("calendar/001", None, None, None, None), "FAIL")

    def test_all_tools_return_json_and_bad_calls_do_not_raise(self):
        env = Env()
        env.reset("calendar/001")
        examples = {
            "analytics.create_plot": {}, "analytics.engaged_users_count": {},
            "analytics.get_average_session_duration": {}, "analytics.get_visitor_information_by_id": {"visitor_id": "000"},
            "analytics.total_visits_count": {}, "analytics.traffic_source_count": {"traffic_source": "direct"},
            "calendar.create_event": {"event_name": "x", "participant_email": "a@b", "event_start": "2023-12-01 09:00:00", "duration": "30"},
            "calendar.delete_event": {"event_id": "00000000"}, "calendar.get_event_information_by_id": {"event_id": "00000001"},
            "calendar.search_events": {}, "calendar.update_event": {"event_id": "00000001", "field": "event_name", "new_value": "y"},
            "company_directory.find_email_address": {"name": "yuki"},
            "customer_relationship_manager.add_customer": {"customer_name": "x", "assigned_to_email": "a@b", "status": "Lead"},
            "customer_relationship_manager.delete_customer": {"customer_id": "00000000"}, "customer_relationship_manager.search_customers": {},
            "customer_relationship_manager.update_customer": {"customer_id": "00000001", "field": "status", "new_value": "Won"},
            "email.delete_email": {"email_id": "00000000"}, "email.forward_email": {"email_id": "00000001", "recipient": "a@b"},
            "email.get_email_information_by_id": {"email_id": "00000002"}, "email.reply_email": {"email_id": "00000002", "body": "x"},
            "email.search_emails": {}, "email.send_email": {"recipient": "a@b", "subject": "x", "body": "y"},
            "project_management.create_task": {"task_name": "x", "assigned_to_email": "a@b", "list_name": "Backlog", "due_date": "2023-12-01", "board": "Design"},
            "project_management.delete_task": {"task_id": "00000000"}, "project_management.get_task_information_by_id": {"task_id": "00000001"},
            "project_management.search_tasks": {}, "project_management.update_task": {"task_id": "00000001", "field": "list_name", "new_value": "Completed"},
        }
        self.assertEqual(len(examples), 27)
        for tool, args in examples.items():
            result = env.call(tool, args)
            self.assertTrue(result["ok"], (tool, result))
            json.dumps(result)
        customer = env.call("customer_relationship_manager.search_customers", {"customer_name": "x", "assigned_to_email": "a@b"})
        self.assertEqual(customer["result"][0]["status"], "Lead")
        self.assertFalse(env.call("no_such_tool", {})["ok"])
        self.assertFalse(env.call("calendar.create_event", {})["ok"])
        json.dumps(env.state())


BODY = "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam"
NO_CHANGE = {
    "calendar/060", "calendar/078", "customer_relationship_manager/042",
    "customer_relationship_manager/063", "customer_relationship_manager/071",
    "customer_relationship_manager/077", "multi_domain/056", "multi_domain/089",
    "project_management/045", "project_management/058",
}


if __name__ == "__main__":
    unittest.main()
