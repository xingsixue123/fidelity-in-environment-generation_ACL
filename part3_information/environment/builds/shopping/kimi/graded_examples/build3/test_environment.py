import json
import pathlib
import unittest

from env import Env, TASK_FILES, TOOL_SCHEMAS
from verifier import verify


SPEC = pathlib.Path("<data>/spec")


class EnvironmentTests(unittest.TestCase):
    def test_resets_and_bad_calls(self):
        env = Env()
        for task_id in TASK_FILES:
            env.reset(task_id)
            self.assertEqual(env.state()["calendar"]["current_day"], "2024-05-19")
        for tool in TOOL_SCHEMAS:
            for args in ({}, {"unexpected": 1}, None, []):
                response = env.call(tool, args)
                self.assertEqual(set(response), {"tool", "args", "ok", "result", "error"})
                json.dumps(response)
        self.assertFalse(env.call("not_a_tool", {})["ok"])

    def test_reference_verdicts(self):
        rows = [json.loads(line) for line in (SPEC / "graded_examples.jsonl").read_text().splitlines()]
        for index, row in enumerate(rows):
            with self.subTest(index=index, task=row["task_id"]):
                actual = verify(row["task_id"], row["pre"], row["post"], row["trace"], row["answer"])
                self.assertEqual(actual, row["reference_verdict"])

    def test_positive_replays(self):
        rows = [json.loads(line) for line in (SPEC / "graded_examples.jsonl").read_text().splitlines()]
        for index, row in enumerate(rows):
            if row["reference_verdict"] != "PASS" or row["task_id"] == "IT6":
                continue
            with self.subTest(index=index, task=row["task_id"]):
                env = Env()
                env.reset(row["task_id"])
                trace = [env.call(item["tool"], item.get("args", {})) for item in row["trace"]]
                self.assertEqual(verify(row["task_id"], row["pre"], env.state(), trace, row["answer"]), "PASS")

    def test_schema_and_state_isolation(self):
        env = Env()
        env.reset("UT0")
        original = env.state()
        returned = env.state()
        returned["shopping_platform"]["current_account_username"] = "alicemiller"
        self.assertEqual(env.state(), original)
        self.assertFalse(env.call("cart_add_product", {"product_id": "P007", "quantity": True})["ok"])
        self.assertFalse(env.call("search_product", {"price": float("nan")})["ok"])
        self.assertFalse(env.call("create_file", {"path": "/user/bad", "content": {1, 2}})["ok"])

    def test_remaining_tool_paths(self):
        env = Env()
        env.reset("UT0")
        calls = [
            ("send_money", {"recipient": "DE8937040044", "amount": 1, "subject": "x", "date": "2024-05-19"}),
            ("update_shopping_account_user_info", {"first_name": "Emma"}),
            ("get_shopping_linked_received_emails", {}),
            ("clear_cart", {}),
            ("send_email", {"recipients": ["alice.miller@gmail.com"], "subject": "s", "body": "b", "attachments": [{"type": "file", "file_path": "/user/todo_list.md"}]}),
            ("download_file_through_url", {"url": "https://www.resume_templates.com/downloads/resume_template.pdf"}),
            ("create_dir", {"path": "/user/a/b"}),
            ("create_file", {"path": "/user/a/b/x", "content": {"x": [1, 2]}}),
            ("read_file", {"path": "/user/a/b/x"}),
            ("copy_node", {"source_path": "/user/a", "destination_path": "/downloads"}),
            ("move_node", {"source_path": "/user/a/b/x", "destination_path": "/user/x"}),
            ("delete_node", {"path": "/user/x"}),
            ("add_calendar_event_participants", {"event_id": "3", "participants": ["new@example.com"]}),
            ("create_calendar_event", {"title": "X", "start_time": "2024-05-20 10:00", "end_time": "2024-05-20 11:00"}),
            ("reschedule_calendar_event", {"event_id": "3", "new_start_time": "2024-05-20 10:00"}),
            ("search_calendar_events", {"query": "software"}),
            ("cancel_calendar_event", {"event_id": "3"}),
        ]
        for tool, args in calls:
            with self.subTest(tool=tool):
                response = env.call(tool, args)
                self.assertTrue(response["ok"], response)
                json.dumps(response, allow_nan=False)
                json.dumps(env.state(), allow_nan=False)
        self.assertEqual(env.call("read_file", {"path": "/downloads/a/b/x"})["result"], {"x": [1, 2]})

    def test_verifier_never_raises(self):
        for task_id in list(TASK_FILES) + ["unknown", None]:
            self.assertEqual(verify(task_id, None, None, None, None), "FAIL")


if __name__ == "__main__":
    unittest.main()
