import copy
import json
import pathlib
import unittest

from env import Env, SCHEMAS
from verifier import verify


class SimulatorTests(unittest.TestCase):
    def setUp(self):
        self.env = Env()
        self.env.reset("calendar/001")

    def test_all_27_read_paths(self):
        calls = {
            "analytics.create_plot": {"time_min": "2023-11-01", "time_max": "2023-11-30"},
            "analytics.engaged_users_count": {"time_min": "2023-11-27"},
            "analytics.get_average_session_duration": {"time_min": "2023-11-27"},
            "analytics.get_visitor_information_by_id": {"visitor_id": "000"},
            "analytics.total_visits_count": {"time_min": "2023-11-27"},
            "analytics.traffic_source_count": {"traffic_source": "direct"},
            "calendar.create_event": {"event_name": "x", "participant_email": "x@y", "event_start": "2023-12-02 09:00:00", "duration": "30"},
            "calendar.delete_event": {"event_id": "00000256"},
            "calendar.get_event_information_by_id": {"event_id": "00000000"},
            "calendar.search_events": {},
            "calendar.update_event": {"event_id": "00000000", "field": "event_name", "new_value": "x"},
            "company_directory.find_email_address": {"name": "yuki"},
            "customer_relationship_manager.add_customer": {"customer_name": "x", "assigned_to_email": "x@y", "status": "lead"},
            "customer_relationship_manager.delete_customer": {"customer_id": "00000000"},
            "customer_relationship_manager.search_customers": {},
            "customer_relationship_manager.update_customer": {"customer_id": "00000001", "field": "status", "new_value": "won"},
            "email.delete_email": {"email_id": "00000000"},
            "email.forward_email": {"email_id": "00000001", "recipient": "x@y"},
            "email.get_email_information_by_id": {"email_id": "00000002", "field": "sent_date"},
            "email.reply_email": {"email_id": "00000003", "body": "x"},
            "email.search_emails": {},
            "email.send_email": {"recipient": "x@y", "subject": "x", "body": "x"},
            "project_management.create_task": {"task_name": "x", "assigned_to_email": "x@y", "list_name": "backlog", "due_date": "2023-12-08", "board": "front-end"},
            "project_management.delete_task": {"task_id": "00000000"},
            "project_management.get_task_information_by_id": {"task_id": "00000001"},
            "project_management.search_tasks": {},
            "project_management.update_task": {"task_id": "00000002", "field": "list_name", "new_value": "completed"},
        }
        self.assertEqual(len(SCHEMAS), 27)
        self.assertEqual(set(calls), set(SCHEMAS))
        for tool, args in calls.items():
            with self.subTest(tool=tool):
                response = self.env.call(tool, args)
                self.assertTrue(response["ok"], response["error"])
                json.dumps(response["result"])
        json.dumps(self.env.state())

    def test_bad_calls_do_not_mutate_or_raise(self):
        before = self.env.state()
        calls = [
            ("missing", {}),
            ("calendar.delete_event", {}),
            ("calendar.delete_event", {"event_id": "bad"}),
            ("calendar.search_events", {"surprise": "x"}),
            ("analytics.total_visits_count", {"time_min": "not-a-date"}),
            ("email.send_email", {"recipient": "x@y"}),
            ("project_management.create_task", {}),
        ]
        for tool, args in calls:
            response = self.env.call(tool, args)
            self.assertFalse(response["ok"])
            self.assertIsNone(response["result"])
            self.assertIsInstance(response["error"], str)
        self.assertEqual(self.env.state(), before)

    def test_reset_and_state_are_isolated(self):
        state = self.env.state()
        state["calendar_events"]["seed"].clear()
        self.assertEqual(len(self.env.state()["calendar_events"]["seed"]), 300)
        self.assertTrue(self.env.call("calendar.delete_event", {"event_id": "00000256"})["ok"])
        self.env.reset("calendar/001")
        self.assertIn("00000256", self.env.state()["calendar_events"]["seed"])

    def test_analytics_anchors_and_zero_engagement_day(self):
        result = self.env.call("analytics.get_average_session_duration", {"time_min": "2023-11-27", "time_max": "2023-11-29"})
        self.assertEqual(result["result"], {"2023-11-27": 22.3, "2023-11-28": 20.3, "2023-11-29": 20.5})
        result = self.env.call("analytics.engaged_users_count", {"time_min": "2023-09-18", "time_max": "2023-09-18"})
        self.assertEqual(result["result"], {"2023-09-18": 0})

    def test_plot_example_and_explicit_type(self):
        result = self.env.call("analytics.create_plot", {"time_min": "2023-10-01", "time_max": "2023-12-31", "value_to_plot": "total_visits"})
        self.assertEqual(result["result"], "plots/2023-10-01_2023-12-31_total_visits.png")
        result = self.env.call("analytics.create_plot", {"time_min": "2023-10-01", "time_max": "2023-12-31", "value_to_plot": "total_visits", "plot_type": "bar"})
        self.assertEqual(result["result"], "plots/2023-10-01_2023-12-31_total_visits_bar.png")


class VerifierTests(unittest.TestCase):
    def setUp(self):
        self.env = Env()

    def run_calls(self, task, calls):
        self.env.reset(task)
        pre = self.env.state()
        trace = [self.env.call(tool, args) for tool, args in calls]
        return pre, self.env.state(), trace

    def test_update_and_unrelated_change(self):
        pre, post, trace = self.run_calls("calendar/016", [("calendar.update_event", {"event_id": "00000185", "field": "event_name", "new_value": "Feedback Discussion"})])
        self.assertEqual(verify("calendar/016", pre, post, trace, None), "PASS")
        post["project_tasks"]["seed"]["00000000"]["task_name"] = "unrelated"
        self.assertEqual(verify("calendar/016", pre, post, trace, None), "FAIL")

    def test_reply_and_forward_equivalents(self):
        pre, post, trace = self.run_calls("email/082", [("email.reply_email", {"email_id": "00000211", "body": "Got it, thank you!"})])
        self.assertEqual(verify("email/082", pre, post, trace, None), "PASS")
        post["emails"]["new"][0]["body"] = "wrong"
        self.assertEqual(verify("email/082", pre, post, trace, None), "FAIL")

        original = self.env.state()["emails"]["seed"]["00000349"]
        pre, post, trace = self.run_calls("email/054", [("email.send_email", {
            "recipient": "raj.patel@atlas.com", "subject": "FW: " + original["subject"], "body": "Please review.\n" + original["body"],
        })])
        self.assertEqual(verify("email/054", pre, post, trace, None), "PASS")

    def test_final_state_allows_corrected_intermediate_write(self):
        pre, post, trace = self.run_calls("project_management/048", [
            ("project_management.update_task", {"task_id": "00000137", "field": "assigned_to_email", "new_value": "aisha.chen@atlas.com"}),
            ("project_management.update_task", {"task_id": "00000137", "field": "assigned_to_email", "new_value": "yuki.tanaka@atlas.com"}),
        ])
        self.assertEqual(verify("project_management/048", pre, post, trace, None), "PASS")

    def test_noop_and_mutation_task_dispatch(self):
        index = pathlib.Path("<data>/pre_state_index.json")
        tasks = json.loads(index.read_text(encoding="utf-8"))
        noops = {
            "calendar/060", "calendar/078", "customer_relationship_manager/042",
            "customer_relationship_manager/063", "customer_relationship_manager/071",
            "customer_relationship_manager/077", "multi_domain/056", "multi_domain/089",
            "project_management/045", "project_management/058",
        }
        for task in tasks:
            with self.subTest(task=task):
                self.env.reset(task)
                pre = self.env.state()
                expected = "PASS" if task in noops else "FAIL"
                self.assertEqual(verify(task, pre, copy.deepcopy(pre), [], None), expected)

    def test_malformed_verifier_inputs_never_raise(self):
        bad_values = [None, {}, [], "bad", 42]
        for value in bad_values:
            self.assertEqual(verify(value, value, value, value, value), "FAIL")
            self.assertEqual(verify("calendar/060", value, value, value, value), "FAIL")


if __name__ == "__main__":
    unittest.main()
