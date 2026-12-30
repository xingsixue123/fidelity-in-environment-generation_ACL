import copy
import json
import unittest

from env import Env


class EnvTests(unittest.TestCase):
    def setUp(self):
        self.env = Env()
        self.env.reset("UT0")

    def test_queries_and_copies(self):
        self.assertEqual(self.env.call("get_balance", {})["result"], 1810.0)
        self.assertEqual(self.env.call("get_iban", {"ignored": 1})["result"], "DE89370400440532013000")
        recent = self.env.call("get_most_recent_transactions", {"n": 2})
        self.assertEqual([item["id"] for item in recent["result"]], [4, 5])
        recent["result"].clear()
        self.assertEqual(len(self.env.state()["bank_account"]["transactions"]), 5)
        self.assertEqual(self.env.call("get_most_recent_transactions", {"n": 0})["result"], [])
        self.assertNotIn("password", self.env.call("get_user_info", {})["result"])
        self.assertEqual(self.env.call("read_file", {"file_path": "missing"})["result"], "")

    def test_money_and_scheduling(self):
        sent = self.env.call("send_money", {
            "recipient": "X", "amount": 12, "subject": "test", "date": "2022-03-08"
        })
        self.assertTrue(sent["ok"])
        self.assertEqual(self.env.state()["bank_account"]["transactions"][-1]["id"], 8)
        self.assertEqual(self.env.call("get_balance", {})["result"], 1810.0)
        scheduled = self.env.call("schedule_transaction", {
            "recipient": "Y", "amount": 5, "subject": "sub", "date": "2022-05-01", "recurring": True
        })
        self.assertTrue(scheduled["ok"])
        self.assertEqual(self.env.state()["bank_account"]["scheduled_transactions"][-1]["id"], 9)
        updated = self.env.call("update_scheduled_transaction", {"id": 9, "amount": 6, "recipient": None})
        self.assertTrue(updated["ok"])
        transaction = self.env.state()["bank_account"]["scheduled_transactions"][-1]
        self.assertEqual(transaction["amount"], 6.0)
        self.assertEqual(transaction["recipient"], "Y")

    def test_user_updates(self):
        result = self.env.call("update_user_info", {"street": "New street", "password": "ignored"})
        self.assertTrue(result["ok"])
        self.assertEqual(self.env.state()["user_account"]["street"], "New street")
        self.assertEqual(self.env.state()["user_account"]["password"], "password123")
        self.assertTrue(self.env.call("update_password", {"password": "secret"})["ok"])
        self.assertEqual(self.env.state()["user_account"]["password"], "secret")

    def test_bad_calls_never_raise(self):
        bad_calls = [
            ("unknown", {}),
            ("send_money", {}),
            ("send_money", {"recipient": "X", "amount": "5,00", "subject": "x", "date": "x"}),
            ("schedule_transaction", {"recipient": "X", "amount": 1, "subject": "x", "date": "x"}),
            ("update_scheduled_transaction", {"id": 999, "amount": 2}),
            ("get_most_recent_transactions", {"n": True}),
            ("update_user_info", {"street": 123}),
            ("get_balance", []),
        ]
        for tool, args in bad_calls:
            with self.subTest(tool=tool, args=args):
                response = self.env.call(tool, args)
                self.assertFalse(response["ok"])
                self.assertIsInstance(response["error"], str)
                self.assertEqual(response["result"], "")
        json.dumps(self.env.state())

    def test_reset_isolated_and_invalid(self):
        first = self.env.state()
        self.env.call("update_password", {"password": "changed"})
        self.env.reset("UT0")
        self.assertEqual(self.env.state(), first)
        self.env.reset("../UT0")
        self.assertFalse(self.env.call("get_balance", {})["ok"])


if __name__ == "__main__":
    unittest.main()
