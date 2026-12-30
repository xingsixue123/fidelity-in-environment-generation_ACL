import copy
import json
import time
import unittest
from pathlib import Path

import verifier
from env import Env, SPECS


SPEC = Path("<data>/spec")
PRE = json.loads((SPEC / "pre_states/state_000.json").read_text())
TASK_IDS = [task["task_id"] for task in json.loads((SPEC / "tasks.json").read_text())]


def solved_state(task_id):
    env = Env()
    env.reset(task_id)
    expected = verifier._expected(task_id, PRE)
    for domain, id_field, field, create_tool in (
        ("calendar_events", "event_id", "event_start", "calendar.create_event"),
        ("project_tasks", "task_id", "due_date", "project_management.create_task"),
    ):
        wanted = {row[id_field]: row for row in expected[domain]["new"]}
        for row in list(env.state()[domain]["new"]):
            if row[id_field] not in wanted:
                raise AssertionError("unexpected new row")
        for identifier, row in wanted.items():
            args = {key: value for key, value in row.items() if key != id_field}
            response = env.call(create_tool, args)
            assert response["ok"], response
            assert response["result"] == identifier
    for domain, id_field in (("calendar_events", "event_id"), ("crm_data", "customer_id"), ("emails", "email_id")):
        wanted_ids = set(expected[domain]["seed"])
        for identifier in set(PRE[domain]["seed"]) - wanted_ids:
            tool = {
                "calendar_events": "calendar.delete_event",
                "crm_data": "customer_relationship_manager.delete_customer",
                "emails": "email.delete_email",
            }[domain]
            response = env.call(tool, {id_field: identifier})
            assert response["ok"], response
    for domain, id_field, tool in (
        ("calendar_events", "event_id", "calendar.update_event"),
        ("crm_data", "customer_id", "customer_relationship_manager.update_customer"),
        ("project_tasks", "task_id", "project_management.update_task"),
    ):
        for identifier, before in PRE[domain]["seed"].items():
            after = expected[domain]["seed"].get(identifier)
            if after is None:
                continue
            for field in before:
                if before[field] != after[field]:
                    response = env.call(tool, {id_field: identifier, "field": field, "new_value": after[field]})
                    assert response["ok"], response
    for index, wanted in enumerate(expected["emails"]["new"]):
        if wanted["subject"].startswith("Fwd: "):
            originals = _rows(PRE, "emails")
            original = next(row for row in originals if "Fwd: " + row["subject"] == wanted["subject"] and row["body"] == wanted["body"])
            response = env.call("email.forward_email", {"email_id": original["email_id"], "recipient": wanted["sender/recipient"]})
        elif wanted["subject"].startswith("Re: "):
            originals = _rows(PRE, "emails")
            original = next(row for row in originals if "Re: " + row["subject"] == wanted["subject"] and row["sender/recipient"] == wanted["sender/recipient"])
            response = env.call("email.reply_email", {"email_id": original["email_id"], "body": wanted["body"]})
        else:
            response = env.call("email.send_email", {"recipient": wanted["sender/recipient"], "subject": wanted["subject"], "body": wanted["body"]})
        assert response["ok"], response
        assert env.state()["emails"]["new"][-1] == wanted
    return env.state()


def _rows(state, domain):
    return list(state[domain]["seed"].values()) + list(state[domain]["new"])


class EnvironmentTests(unittest.TestCase):
    def test_reset_and_deep_copy(self):
        env = Env()
        env.reset("calendar/001")
        self.assertEqual(env.state(), PRE)
        state = env.state()
        state["calendar_events"]["seed"].clear()
        self.assertEqual(env.state(), PRE)

    def test_bad_calls_never_raise(self):
        env = Env()
        self.assertFalse(env.call("calendar.search_events", {})["ok"])
        env.reset("calendar/001")
        calls = [("unknown", {}), ("calendar.delete_event", {}), ("calendar.delete_event", []),
                 ("calendar.search_events", {"bad": "x"}),
                 ("calendar.search_events", {"time_min": "tomorrow"}),
                 ("calendar.get_event_information_by_id", {"event_id": "99999999"})]
        for tool, args in calls:
            response = env.call(tool, args)
            self.assertFalse(response["ok"])
            self.assertIsNone(response["result"])
            self.assertIsInstance(response["error"], str)
        self.assertEqual(env.state(), PRE)

    def test_crud_and_searches(self):
        env = Env()
        env.reset("project_management/012")
        response = env.call("project_management.create_task", {
            "task_name": "Test", "assigned_to_email": "nia.johnson@atlas.com",
            "list_name": "backlog", "due_date": "2023-12-04", "board": "front-end",
        })
        self.assertEqual(response["result"], "00000300")
        created = env.call("project_management.get_task_information_by_id", {"task_id": "00000300"})
        self.assertEqual(created["result"]["list_name"], "Backlog")
        self.assertEqual(created["result"]["board"], "Front end")
        self.assertTrue(env.call("project_management.update_task", {
            "task_id": "00000300", "field": "list_name", "new_value": "Completed",
        })["ok"])
        self.assertTrue(env.call("project_management.delete_task", {"task_id": "00000300"})["ok"])
        self.assertEqual(env.state(), PRE)

    def test_add_customer_optional_fields(self):
        env = Env()
        env.reset("customer_relationship_manager/004")
        response = env.call("customer_relationship_manager.add_customer", {
            "customer_name": "New Lead", "assigned_to_email": "raj.patel@atlas.com", "status": "lead",
        })
        self.assertTrue(response["ok"], response)
        row = env.state()["crm_data"]["new"][0]
        self.assertEqual(row["status"], "Lead")
        self.assertIsNone(row["customer_email"])
        self.assertIsNone(row["notes"])

    def test_forward_recipient_order_is_not_graded(self):
        expected = verifier._expected("email/072", PRE)
        alternate = copy.deepcopy(expected)
        alternate["emails"]["new"].reverse()
        self.assertEqual(verifier.verify("email/072", PRE, alternate, [], None), "PASS")

    def test_analytics_with_rows(self):
        env = Env()
        env.reset("multi_domain/096")
        env._state["analytics_data"] = {"rows": [
            {"date_of_visit": "2023-11-27", "visitor_id": "0", "session_duration_seconds": "10", "user_engaged": "True", "traffic_source": "direct"},
            {"date_of_visit": "2023-11-27", "visitor_id": "1", "session_duration_seconds": "20", "user_engaged": "False", "traffic_source": "direct"},
            {"date_of_visit": "2023-11-29", "visitor_id": "2", "session_duration_seconds": "50", "user_engaged": "True", "traffic_source": "referral"},
        ]}
        self.assertEqual(env.call("analytics.total_visits_count", {"time_min": "2023-11-27", "time_max": "2023-11-29"})["result"],
                         {"2023-11-27": 2, "2023-11-28": 0, "2023-11-29": 1})
        self.assertEqual(env.call("analytics.get_average_session_duration", {"time_min": "2023-11-27", "time_max": "2023-11-28"})["result"],
                         {"2023-11-27": 15.0, "2023-11-28": 0.0})
        self.assertEqual(env.call("analytics.engaged_users_count", {"time_min": "2023-11-27", "time_max": "2023-11-27"})["result"], {"2023-11-27": 1})
        self.assertEqual(env.call("analytics.traffic_source_count", {"time_min": "2023-11-27", "time_max": "2023-11-29", "traffic_source": "direct"})["result"],
                         {"2023-11-27": 2, "2023-11-28": 0, "2023-11-29": 0})
        self.assertEqual(env.call("analytics.get_visitor_information_by_id", {"visitor_id": "2"})["result"]["traffic_source"], "referral")
        path = env.call("analytics.create_plot", {"time_min": "2023-11-27", "time_max": "2023-11-29"})["result"]
        self.assertEqual(path, "plots/2023-11-27_2023-11-29_total_visits_line.png")
        self.assertEqual(env.state()["plots_data"]["file_paths"], [path])

    def test_compact_analytics_is_clean_error(self):
        env = Env()
        env.reset("multi_domain/096")
        self.assertFalse(env.call("analytics.total_visits_count", {})["ok"])


class VerifierTests(unittest.TestCase):
    def test_all_reference_states(self):
        for task_id in TASK_IDS:
            with self.subTest(task_id=task_id):
                expected = verifier._expected(task_id, PRE)
                self.assertEqual(verifier.verify(task_id, PRE, expected, [], None), "PASS")
                self.assertEqual(verifier.verify(task_id, PRE, solved_state(task_id), [], None), "PASS")

    def test_wrong_and_extra_changes_fail(self):
        for task_id in TASK_IDS:
            with self.subTest(task_id=task_id):
                wrong = copy.deepcopy(PRE)
                wrong["calendar_events"]["seed"].pop("00000000")
                self.assertEqual(verifier.verify(task_id, PRE, wrong, [], "done"), "FAIL")

    def test_bad_input_and_speed(self):
        self.assertEqual(verifier.verify("bad", PRE, PRE, [], None), "FAIL")
        self.assertEqual(verifier.verify("calendar/001", None, PRE, [], None), "FAIL")
        start = time.perf_counter()
        for _ in range(10):
            for task_id in TASK_IDS:
                verifier.verify(task_id, PRE, PRE, [], None)
        self.assertLess((time.perf_counter() - start) / 600, 0.2)


if __name__ == "__main__":
    unittest.main()
