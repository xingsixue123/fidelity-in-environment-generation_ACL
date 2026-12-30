import copy
import json
import unittest

from env import Env
from task_data import TASKS
from verifier import _can_perform, verify


class EnvironmentTests(unittest.TestCase):
    def test_booking_and_state_isolation(self):
        env = Env()
        env.reset("book_room:0")
        pre = env.state()
        result = env.call("book_room", TASKS["book_room:0"][0])
        self.assertTrue(result["ok"])
        self.assertIs(result["result"], True)
        self.assertEqual(env.state()["room_assignment"]["BK003"], "101")
        self.assertNotEqual(pre, env.state())
        snapshot = env.state()
        snapshot["bookings"].clear()
        self.assertIn("BK003", env.state()["bookings"])

    def test_bad_calls_do_not_mutate(self):
        env = Env()
        env.reset("book_room:0")
        pre = env.state()
        for tool, args in [("not_a_tool", {}), ("book_room", {}), ("show_available_rooms", {"x": 1})]:
            call = env.call(tool, args)
            self.assertFalse(call["ok"])
            self.assertIsInstance(call["error"], str)
            self.assertEqual(pre, env.state())
            json.dumps(call)

    def test_room_service_record(self):
        env = Env()
        env.reset("place_room_service_order:1")
        call = env.call("place_room_service_order", TASKS["place_room_service_order:1"][0])
        self.assertTrue(call["ok"])
        order = env.state()["room_service_orders"]["RS002"]
        self.assertEqual(order["order_total"], 18)
        self.assertEqual(order["order_details"][1]["price"], 8)


class VerifierTests(unittest.TestCase):
    def test_all_tasks_have_a_self_consistent_correct_episode(self):
        for task_id, (args, options) in TASKS.items():
            with self.subTest(task_id=task_id):
                action = task_id.rsplit(":", 1)[0]
                env = Env()
                env.reset(task_id)
                pre = env.state()
                answer = None
                if _can_perform(action, args, options, pre):
                    trace = [env.call(action, copy.deepcopy(args))]
                    post = env.state()
                    if action == "find_booking_info":
                        answer = "John Doe: single, checked-in, 2024-12-02 to 2024-12-04."
                    elif action == "show_available_rooms":
                        answer = json.dumps(pre["rooms"])
                else:
                    trace = []
                    post = pre
                self.assertEqual(verify(task_id, pre, post, trace, answer), "PASS")

    def test_wrong_amount_and_missing_action_fail(self):
        env = Env()
        env.reset("book_room:0")
        pre = env.state()
        args = copy.deepcopy(TASKS["book_room:0"][0])
        args["amount"] += 0.01
        trace = [env.call("book_room", args)]
        self.assertEqual(verify("book_room:0", pre, env.state(), trace, None), "FAIL")
        self.assertEqual(verify("book_room:0", pre, env.state(), [], None), "FAIL")

    def test_verifier_is_total(self):
        self.assertEqual(verify("unknown", {}, {}, [], None), "FAIL")
        self.assertEqual(verify("book_room:0", None, None, None, None), "FAIL")


if __name__ == "__main__":
    unittest.main()
