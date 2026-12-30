import copy
import json
import unittest
from pathlib import Path

import verifier


SPEC = Path("<data>/spec")


def analytics_trace(task_id):
    settings = {
        "multi_domain/096": ("analytics.get_average_session_duration", "2023-10-17", 40),
        "multi_domain/109": ("analytics.engaged_users_count", "2023-09-10", 0),
        "multi_domain/120": ("analytics.get_average_session_duration", "2023-11-27", 20),
        "multi_domain/121": ("analytics.get_average_session_duration", "2023-10-03", 42),
        "multi_domain/201": ("analytics.total_visits_count", "2023-09-18", 4),
    }
    if task_id not in settings:
        return []
    tool, start, value = settings[task_id]
    return [{
        "tool": tool,
        "args": {"time_min": start, "time_max": "2023-11-30"},
        "ok": True,
        "result": {"2023-11-29": value},
        "error": None,
    }]


def apply_plan(pre, plan):
    post = copy.deepcopy(pre)
    for domain in verifier.DOMAINS:
        expected = plan[domain]
        for row_id in expected["deletes"]:
            del post[domain]["seed"][row_id]
        for row_id, changes in expected["updates"].items():
            post[domain]["seed"][row_id].update(changes)
        for offset, addition in enumerate(expected["adds"]):
            if addition["kind"] == "record":
                row = dict(addition["values"])
            else:
                source = addition.get("source")
                subject = addition["subject"] if source is None else "Fwd: " + source["subject"]
                body = addition["body"] if source is None else "Forwarded message:\\n" + source["body"]
                row = {
                    "inbox/outbox": "outbox",
                    "sender/recipient": addition["recipient"],
                    "subject": subject,
                    "sent_datetime": verifier.NOW,
                    "body": body,
                }
            id_field = verifier.ID_FIELDS[domain]
            row[id_field] = f"9{offset:07d}"
            post[domain]["new"].append(row)
    return post


class VerifierTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pre = json.loads((SPEC / "pre_states/state_000.json").read_text())
        cls.tasks = json.loads((SPEC / "tasks.json").read_text())

    def test_all_reference_states_have_a_passing_expected_episode(self):
        self.assertEqual(len(self.tasks), 60)
        for task in self.tasks:
            task_id = task["task_id"]
            with self.subTest(task_id=task_id):
                trace = analytics_trace(task_id)
                plan = verifier.build_plan(task_id, self.pre, trace)
                post = apply_plan(self.pre, plan)
                self.assertEqual(verifier.verify(task_id, self.pre, post, trace, None), "PASS")

    def test_unrequested_extra_event_fails_every_task(self):
        for task in self.tasks:
            task_id = task["task_id"]
            with self.subTest(task_id=task_id):
                trace = analytics_trace(task_id)
                post = apply_plan(self.pre, verifier.build_plan(task_id, self.pre, trace))
                post["calendar_events"]["new"].append({
                    "event_id": "99999999",
                    "event_name": "Unrequested",
                    "participant_email": verifier.EMAILS["raj"],
                    "event_start": "2023-12-20 09:00:00",
                    "duration": "30",
                })
                self.assertEqual(verifier.verify(task_id, self.pre, post, trace, "done"), "FAIL")

    def test_noop_tasks(self):
        expected = {
            "calendar/060", "calendar/078", "customer_relationship_manager/042",
            "customer_relationship_manager/063", "customer_relationship_manager/071",
            "customer_relationship_manager/077", "multi_domain/056", "multi_domain/089",
            "project_management/045", "project_management/058",
        }
        for task_id in expected:
            with self.subTest(task_id=task_id):
                self.assertEqual(verifier.verify(task_id, self.pre, self.pre, [], None), "PASS")

    def test_analytics_negative_and_else_branch(self):
        trace = [{
            "tool": "analytics.get_average_session_duration",
            "args": {"time_min": "2023-10-17", "time_max": "2023-11-30"},
            "ok": True,
            "result": {"2023-11-29": 41},
            "error": None,
        }]
        self.assertEqual(verifier.verify("multi_domain/096", self.pre, self.pre, trace, None), "PASS")
        trace = [{
            "tool": "analytics.total_visits_count",
            "args": {"time_min": "2023-09-18", "time_max": "2023-11-30"},
            "ok": True,
            "result": {"2023-11-29": 3},
            "error": None,
        }]
        plan = verifier.build_plan("multi_domain/201", self.pre, trace)
        self.assertEqual(len(plan["emails"]["adds"]), 1)
        self.assertEqual(len(plan["crm_data"]["updates"]), 6)
        self.assertEqual(verifier.verify("multi_domain/201", self.pre, apply_plan(self.pre, plan), trace, None), "PASS")

    def test_selected_records_and_slots(self):
        cases = {
            "calendar/001": ("calendar_events", "deletes", {"00000256"}),
            "calendar/030": ("calendar_events", "deletes", {"00000091"}),
            "calendar/038": ("calendar_events", "deletes", {"00000121"}),
            "calendar/039": ("calendar_events", "deletes", {"00000047"}),
            "email/014": ("emails", "deletes", {"00000066"}),
            "email/017": ("emails", "deletes", {"00000070", "00000479"}),
        }
        for task_id, (domain, operation, expected) in cases.items():
            with self.subTest(task_id=task_id):
                self.assertEqual(verifier.build_plan(task_id, self.pre, [])[domain][operation], expected)
        for task_id in ("calendar/064", "calendar/069", "multi_domain/084"):
            addition = verifier.build_plan(task_id, self.pre, [])["calendar_events"]["adds"][0]
            self.assertEqual(addition["values"]["event_start"], "2023-12-01 13:00:00")

    def test_malformed_and_wrong_forward(self):
        self.assertEqual(verifier.verify("bad", self.pre, self.pre, [], None), "FAIL")
        self.assertEqual(verifier.verify("calendar/001", None, self.pre, [], None), "FAIL")
        self.assertEqual(verifier.verify("calendar/001", self.pre, self.pre, [None], None), "FAIL")
        plan = verifier.build_plan("email/068", self.pre, [])
        post = apply_plan(self.pre, plan)
        post["emails"]["new"][0]["body"] = "wrong source"
        self.assertEqual(verifier.verify("email/068", self.pre, post, [], None), "FAIL")


if __name__ == "__main__":
    unittest.main()
