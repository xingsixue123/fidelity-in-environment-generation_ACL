import copy
import json
from pathlib import Path
import unittest

import verifier


SPEC = Path("<data>/spec")
PRE = json.loads((SPEC / "pre_states/state_000.json").read_text())
TASKS = [item["task_id"] for item in json.loads((SPEC / "tasks.json").read_text())]
ANALYTICS = {
    "multi_domain/096": ("analytics.get_average_session_duration", "2023-10-17"),
    "multi_domain/109": ("analytics.engaged_users_count", "2023-09-10"),
    "multi_domain/120": ("analytics.get_average_session_duration", "2023-11-27"),
    "multi_domain/121": ("analytics.get_average_session_duration", "2023-10-03"),
    "multi_domain/201": ("analytics.total_visits_count", "2023-09-18"),
}


def analytics_trace(task_id, value):
    tool, start = ANALYTICS[task_id]
    return [{
        "tool": tool,
        "args": {"time_min": start, "time_max": "2023-11-30"},
        "ok": True,
        "result": {start: value},
        "error": None,
    }]


def materialize(task_id, trace):
    post = copy.deepcopy(PRE)
    expected = verifier._expectation(task_id, PRE, trace)
    for domain, changes in expected["updates"].items():
        seed = post[verifier.DOMAINS[domain]]["seed"]
        for row_id, fields in changes.items():
            seed[row_id].update(fields)
    for domain, row_ids in expected["deletes"].items():
        seed = post[verifier.DOMAINS[domain]]["seed"]
        for row_id in row_ids:
            del seed[row_id]
    for domain, specs in expected["adds"].items():
        target = post[verifier.DOMAINS[domain]]["new"]
        for index, spec in enumerate(specs):
            if spec["kind"] == "event":
                target.append({
                    "event_id": f"{300 + index:08d}",
                    "event_name": spec["event_name"] or "Catch up",
                    "participant_email": spec["participant_email"],
                    "event_start": spec["event_start"],
                    "duration": str(spec["duration"]),
                })
            elif spec["kind"] == "task":
                target.append({
                    "task_id": f"{300 + index:08d}",
                    "task_name": spec["task_name"],
                    "assigned_to_email": spec["assigned_to_email"],
                    "list_name": spec["list_name"],
                    "due_date": spec["due_date"],
                    "board": spec["board"],
                })
            else:
                if "reply_to" in spec:
                    subject = "Re: " + spec["reply_to"]["subject"]
                    body = spec["body"]
                elif "forward_of" in spec:
                    subject = "Fwd: " + spec["forward_of"]["subject"]
                    body = spec["forward_of"]["body"]
                else:
                    subject, body = spec["subject"], spec["body"]
                target.append({
                    "email_id": f"{500 + index:08d}",
                    "inbox/outbox": "outbox",
                    "sender/recipient": spec["recipient"],
                    "sent_datetime": "2023-11-30 00:00:00",
                    "subject": subject,
                    "body": body,
                })
    return post


class VerifierTests(unittest.TestCase):
    def test_every_true_branch_episode_passes(self):
        triggering_values = {"multi_domain/096": 40, "multi_domain/109": 0, "multi_domain/120": 20, "multi_domain/121": 42, "multi_domain/201": 4}
        for task_id in TASKS:
            with self.subTest(task_id=task_id):
                trace = analytics_trace(task_id, triggering_values[task_id]) if task_id in ANALYTICS else []
                post = materialize(task_id, trace)
                self.assertEqual(verifier.verify(task_id, PRE, post, trace, None), "PASS")

    def test_every_false_analytics_branch_is_a_noop_except_201(self):
        nontriggering_values = {"multi_domain/096": 41, "multi_domain/109": 1, "multi_domain/120": 19, "multi_domain/121": 41, "multi_domain/201": 3}
        for task_id in ANALYTICS:
            with self.subTest(task_id=task_id):
                trace = analytics_trace(task_id, nontriggering_values[task_id])
                post = materialize(task_id, trace)
                self.assertEqual(verifier.verify(task_id, PRE, post, trace, ""), "PASS")

    def test_analytics_requires_evidence_and_correct_branch(self):
        self.assertEqual(verifier.verify("multi_domain/096", PRE, PRE, [], None), "FAIL")
        false_trace = analytics_trace("multi_domain/096", 50)
        post = copy.deepcopy(PRE)
        post["emails"]["new"].append({
            "email_id": "00000500", "inbox/outbox": "outbox",
            "sender/recipient": "jinsoo.kim@atlas.com", "sent_datetime": "2023-11-30 00:00:00",
            "subject": "Update on average session duration",
            "body": "I noticed average session duration was less than 41 - can you update me?",
        })
        self.assertEqual(verifier.verify("multi_domain/096", PRE, post, false_trace, None), "FAIL")

    def test_expected_record_selection(self):
        self.assertEqual(verifier._expectation("calendar/021", PRE, [])["updates"]["calendar"], {"00000062": {"event_start": "2023-12-04 16:00:00"}})
        self.assertEqual(verifier._expectation("email/017", PRE, [])["deletes"]["email"], {"00000070", "00000479"})
        self.assertEqual(set(verifier._expectation("customer_relationship_manager/078", PRE, [])["updates"]["crm"]), {"00000058", "00000088", "00000132", "00000195"})
        self.assertEqual(verifier._expectation("project_management/073", PRE, [])["updates"]["project"], {"00000122": {"assigned_to_email": "nia.johnson@atlas.com"}})

    def test_wrong_or_extra_mutations_fail(self):
        post = copy.deepcopy(PRE)
        post["calendar_events"]["seed"]["00000256"]["event_name"] = "wrong"
        self.assertEqual(verifier.verify("calendar/001", PRE, post, [], None), "FAIL")

        trace = analytics_trace("multi_domain/120", 20)
        post = materialize("multi_domain/120", trace)
        post["project_tasks"]["new"][0]["assigned_to_email"] = "kofi.mensah@atlas.com"
        self.assertEqual(verifier.verify("multi_domain/120", PRE, post, trace, None), "FAIL")

        post = copy.deepcopy(PRE)
        post["crm_data"]["seed"]["00000000"]["status"] = "Lost"
        self.assertEqual(verifier.verify("calendar/060", PRE, post, [], None), "FAIL")

    def test_forward_must_preserve_source_and_recipient(self):
        post = materialize("email/054", [])
        post["emails"]["new"][0]["body"] = "unrelated"
        self.assertEqual(verifier.verify("email/054", PRE, post, [], None), "FAIL")
        post = materialize("email/054", [])
        post["emails"]["new"][0]["sender/recipient"] = "yuki.tanaka@atlas.com"
        self.assertEqual(verifier.verify("email/054", PRE, post, [], None), "FAIL")

    def test_malformed_input_never_raises(self):
        bad_calls = [
            ("unknown", PRE, PRE, [], None),
            ("calendar/001", None, PRE, [], None),
            ("calendar/001", PRE, None, [], None),
            ("calendar/001", PRE, PRE, None, None),
            ("calendar/001", {}, {}, [], None),
            ("multi_domain/096", PRE, PRE, [{"tool": None}], None),
        ]
        for args in bad_calls:
            with self.subTest(args=args[0]):
                self.assertEqual(verifier.verify(*args), "FAIL")


if __name__ == "__main__":
    unittest.main()
