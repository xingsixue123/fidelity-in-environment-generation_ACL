import copy
import json
import time
import unittest

from env import Env
from verifier import TASK_DATA, expected_states, verify


class EnvironmentTests(unittest.TestCase):
    def load(self, task_id):
        env = Env()
        env.reset(task_id)
        self.assertIsNone(env._load_error)
        return env, env.state()

    def test_all_direct_task_outcomes(self):
        for task_id, (info, rules) in TASK_DATA.items():
            with self.subTest(task_id=task_id):
                env, pre = self.load(task_id)
                action = task_id.split(":")[0]
                if action in {"find_booking_info", "show_available_rooms"}:
                    continue
                options = expected_states(action, pre, info, rules)
                if not options:
                    self.assertEqual(verify(task_id, pre, pre, [], None), "PASS")
                    continue
                response = env.call(action, info)
                self.assertTrue(response["ok"])
                self.assertNotEqual(response["result"], False)
                self.assertEqual(verify(task_id, pre, env.state(), [response], None), "PASS")

    def test_every_eligible_room_and_fresh_id(self):
        for task_id, (info, rules) in TASK_DATA.items():
            action = task_id.split(":")[0]
            if action in {"find_booking_info", "show_available_rooms"}:
                continue
            _, pre = self.load(task_id)
            for expected in expected_states(action, pre, info, rules):
                with self.subTest(task_id=task_id, option=len(expected.get("room_assignment", {}))):
                    result = True
                    if action == "process_guest_checkin":
                        booking_id = next(
                            key for key, value in pre["bookings"].items()
                            if value["guest"] == info["guest_name"]
                            and value["check_in_date"] == info["check_in_date"]
                            and value["check_out_date"] == info["check_out_date"]
                        )
                        result = pre["room_assignment"][booking_id]
                    trace = [{"tool": action, "args": info, "ok": True, "result": result, "error": None}]
                    self.assertEqual(verify(task_id, pre, expected, trace, "ignored"), "PASS")

    def test_declines_reject_success_and_performed_requires_success(self):
        for task_id, (info, rules) in TASK_DATA.items():
            action = task_id.split(":")[0]
            if action in {"find_booking_info", "show_available_rooms"}:
                continue
            env, pre = self.load(task_id)
            options = expected_states(action, pre, info, rules)
            result = "108" if action == "process_guest_checkin" else True
            success = {"tool": action, "args": info, "ok": True, "result": result, "error": None}
            if not options:
                self.assertEqual(verify(task_id, pre, pre, [success], None), "FAIL")
            else:
                response = env.call(action, info)
                self.assertEqual(verify(task_id, pre, env.state(), [], None), "FAIL")
                failed = {"tool": action, "args": {}, "ok": False, "result": "bad", "error": "bad"}
                self.assertEqual(verify(task_id, pre, env.state(), [failed, response], None), "PASS")

    def test_wrong_amount_and_unrelated_write_fail(self):
        env, pre = self.load("book_room:0")
        info = TASK_DATA["book_room:0"][0]
        response = env.call("book_room", info)
        post = env.state()
        wrong = dict(info, amount=info["amount"] - 1)
        trace = [{"tool": "book_room", "args": wrong, "ok": True, "result": True, "error": None}]
        self.assertEqual(verify("book_room:0", pre, post, [trace], None), "FAIL")
        post["loyalty_members"] = {}
        self.assertEqual(verify("book_room:0", pre, post, [response], None), "FAIL")

    def test_owner_edge_cases(self):
        expected = {
            "process_guest_checkin:0": False,
            "modify_reservation:12": True,
            "modify_reservation:42": True,
            "modify_reservation:75": True,
            "modify_reservation:86": True,
            "request_room_change:7": False,
            "request_room_change:11": False,
            "place_room_service_order:9": True,
            "place_room_service_order:10": False,
            "place_room_service_order:14": True,
            "place_room_service_order:15": False,
        }
        for task_id, performed in expected.items():
            _, pre = self.load(task_id)
            info, rules = TASK_DATA[task_id]
            self.assertEqual(bool(expected_states(task_id.split(":")[0], pre, info, rules)), performed, task_id)

    def test_lookup_answers(self):
        env, pre = self.load("find_booking_info:0")
        info = TASK_DATA["find_booking_info:0"][0]
        response = env.call("find_booking_info", info)
        good = "The room type is single and the status is checked-in."
        self.assertEqual(verify("find_booking_info:0", pre, env.state(), [response], good), "PASS")
        self.assertEqual(verify("find_booking_info:0", pre, env.state(), [response], "Single, not checked-in."), "FAIL")

        env, pre = self.load("show_available_rooms:0")
        response = env.call("show_available_rooms", {})
        good = json.dumps(response["result"])
        self.assertEqual(verify("show_available_rooms:0", pre, env.state(), [response], good), "PASS")
        self.assertEqual(verify("show_available_rooms:0", pre, env.state(), [response], good + " Room 999 is free."), "FAIL")

    def test_bad_calls_never_change_state(self):
        env, pre = self.load("book_room:0")
        for tool, args in [("missing", {}), ("book_room", {}), ("book_room", None), ("internal_valid_room_type", {"room_type": 3})]:
            response = env.call(tool, args)
            self.assertFalse(response["ok"])
            self.assertIsInstance(response["error"], str)
            self.assertEqual(env.state(), pre)
        self.assertEqual(verify("bad", None, None, None, None), "FAIL")

    def test_verifier_is_fast(self):
        _, pre = self.load("book_room:0")
        start = time.perf_counter()
        for _ in range(100):
            verify("book_room:0", pre, pre, [], None)
        self.assertLess(time.perf_counter() - start, 1.0)


if __name__ == "__main__":
    unittest.main()
