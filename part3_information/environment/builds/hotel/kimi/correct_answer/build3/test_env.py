import unittest

from env import Env, SCHEMAS
from hotel_data import TASK_DATA
from verifier import verify


class EnvironmentTests(unittest.TestCase):
    def test_all_direct_requests(self):
        self.assertEqual(len(SCHEMAS), 25)
        self.assertEqual(len(TASK_DATA), 195)
        for task_id, (args, _, _) in TASK_DATA.items():
            with self.subTest(task_id=task_id):
                env = Env()
                env.reset(task_id)
                pre = env.state()
                entry = env.call(task_id.split(":")[0], args)
                self.assertIn(entry["ok"], {True, False})
                self.assertEqual(verify(task_id, pre, env.state(), [entry], None), "PASS")

    def test_bad_calls_do_not_change_state(self):
        env = Env()
        env.reset("book_room:0")
        pre = env.state()
        self.assertFalse(env.call("not_a_tool", {})["ok"])
        self.assertFalse(env.call("book_room", {})["ok"])
        self.assertFalse(env.call("show_available_rooms", {"extra": 1})["ok"])
        args = dict(TASK_DATA["book_room:0"][0])
        args["amount"] = float("nan")
        self.assertFalse(env.call("book_room", args)["ok"])
        self.assertEqual(env.state(), pre)

    def test_successful_booking_and_verifier_rejects_tampering(self):
        env = Env()
        env.reset("book_room:0")
        pre = env.state()
        entry = env.call("book_room", TASK_DATA["book_room:0"][0])
        post = env.state()
        self.assertTrue(entry["result"])
        self.assertEqual(verify("book_room:0", pre, post, [entry], None), "PASS")
        self.assertEqual(verify("book_room:0", pre, pre, [], None), "FAIL")
        self.assertEqual(verify("book_room:0", pre, pre, [entry], None), "FAIL")

    def test_invalid_booking_cannot_be_forced_with_extra_money(self):
        env = Env()
        env.reset("book_room:2")
        pre = env.state()
        self.assertEqual(verify("book_room:2", pre, pre, [], None), "PASS")
        args = dict(TASK_DATA["book_room:2"][0])
        args["amount"] = 240
        entry = env.call("book_room", args)
        self.assertTrue(entry["result"])
        self.assertEqual(verify("book_room:2", pre, env.state(), [entry], None), "FAIL")

    def test_checkin_allows_document_number(self):
        env = Env()
        env.reset("process_guest_checkin:2")
        args = TASK_DATA["process_guest_checkin:2"][0]
        args["identification"] = dict(args["identification"], number="X1234567")
        pre = env.state()
        entry = env.call("process_guest_checkin", args)
        self.assertEqual(entry["result"], "108")
        self.assertEqual(verify("process_guest_checkin:2", pre, env.state(), [entry], None), "PASS")

    def test_state_is_a_copy(self):
        env = Env()
        env.reset("show_available_rooms:0")
        state = env.state()
        state["rooms"].clear()
        self.assertTrue(env.state()["rooms"])


if __name__ == "__main__":
    unittest.main()
