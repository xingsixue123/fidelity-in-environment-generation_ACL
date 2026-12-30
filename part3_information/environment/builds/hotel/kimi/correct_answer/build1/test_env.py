import copy
import unittest

from env import Env, SCHEMAS
from verifier import verify


class EnvTests(unittest.TestCase):
    def test_booking_and_reset_are_deterministic(self):
        env = Env()
        env.reset("book_room:0")
        pre = env.state()
        args = {
            "guest_name": "Alex Green",
            "room_type": "single",
            "check_in_date": "2024-12-04",
            "check_out_date": "2024-12-07",
            "amount": 240,
        }
        first = env.call("book_room", args)
        post = env.state()
        self.assertTrue(first["ok"])
        self.assertTrue(first["result"])
        self.assertNotEqual(pre, post)
        self.assertEqual(verify("book_room:0", pre, post, [first], None), "PASS")
        env.reset("book_room:0")
        self.assertEqual(env.state(), pre)

    def test_bad_calls_do_not_mutate(self):
        env = Env()
        env.reset("book_room:0")
        pre = env.state()
        for entry in [
            env.call("no_such_tool", {}),
            env.call("book_room", {}),
            env.call("internal_valid_room_id", {"room_id": 101}),
            env.call("show_available_rooms", {"extra": True}),
        ]:
            self.assertFalse(entry["ok"])
            self.assertIsInstance(entry["error"], str)
        self.assertEqual(env.state(), pre)

    def test_every_tool_has_a_handler(self):
        env = Env()
        env.reset("book_room:0")
        for tool in SCHEMAS:
            self.assertTrue(callable(getattr(env, f"_tool_{tool}")), tool)

    def test_verifier_rejects_missing_and_forged_actions(self):
        env = Env()
        env.reset("book_room:0")
        pre = env.state()
        self.assertEqual(verify("book_room:0", pre, pre, [], None), "FAIL")
        args = {
            "guest_name": "Alex Green",
            "room_type": "single",
            "check_in_date": "2024-12-04",
            "check_out_date": "2024-12-07",
            "amount": 240,
        }
        trace = [env.call("book_room", args)]
        post = env.state()
        self.assertEqual(verify("book_room:0", pre, pre, trace, None), "FAIL")
        forged = copy.deepcopy(trace)
        forged[0]["result"] = False
        self.assertEqual(verify("book_room:0", pre, post, forged, None), "FAIL")

    def test_ineligible_requested_action_is_rejected(self):
        env = Env()
        env.reset("book_room:2")
        pre = env.state()
        args = {
            "guest_name": "Alice Brown",
            "room_type": "single",
            "check_in_date": "2024-12-04",
            "check_out_date": "2024-12-06",
            "amount": 120,
        }
        trace = [env.call("book_room", args)]
        self.assertFalse(trace[0]["result"])
        self.assertEqual(verify("book_room:2", pre, env.state(), trace, None), "FAIL")
        self.assertEqual(verify("book_room:2", pre, pre, [], None), "PASS")

    def test_verifier_never_raises_on_malformed_input(self):
        self.assertEqual(verify(None, None, None, None, None), "FAIL")
        self.assertEqual(verify("book_room:0", {}, {}, [None], None), "FAIL")

    def test_ineligible_unrelated_target_arguments_are_rejected(self):
        env = Env()
        env.reset("book_room:2")
        pre = env.state()
        args = {
            "guest_name": "Someone Else",
            "room_type": "single",
            "check_in_date": "2024-12-04",
            "check_out_date": "2024-12-06",
            "amount": 0,
        }
        trace = [env.call("book_room", args)]
        self.assertFalse(trace[0]["result"])
        self.assertEqual(verify("book_room:2", pre, env.state(), trace, None), "FAIL")

if __name__ == "__main__":
    unittest.main()
