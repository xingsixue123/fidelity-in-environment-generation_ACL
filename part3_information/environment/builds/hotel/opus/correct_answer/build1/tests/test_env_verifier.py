"""Self-tests for env.py and verifier.py (python3 -m unittest discover -s tests).

The reference-answer test needs the reference directory (skipped when absent)."""

import copy
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import env as E  # noqa: E402
import verifier as V  # noqa: E402

REF_DIR = "<data>/correct_answers"


def run(task_id, calls, answer=None):
    e = E.Env()
    e.reset(task_id)
    pre = e.state()
    trace = [e.call(t, a) for t, a in calls]
    return V.verify(task_id, pre, e.state(), trace, answer), trace, pre, e.state()


class TestEnv(unittest.TestCase):
    def setUp(self):
        self.e = E.Env()
        self.e.reset("book_room:0")

    def test_unknown_tool_and_bad_args(self):
        r = self.e.call("no_such_tool", {})
        self.assertEqual(r["error"], "Error: Tool no_such_tool not found.")
        self.assertFalse(r["ok"])
        for args in ({"room_type": "single"},                                   # missing
                     {"guest_name": "A", "room_type": "single", "check_in_date": "2024-12-04",
                      "check_out_date": "2024-12-07", "amount": "240"},          # wrong type
                     {"guest_name": "A", "room_type": "single", "check_in_date": "12/04/2024",
                      "check_out_date": "2024-12-07", "amount": 240},            # bad date
                     {"guest_name": "A", "room_type": "single", "check_in_date": "2024-12-04",
                      "check_out_date": "2024-12-07", "amount": 240, "x": 1}):    # unexpected
            r = self.e.call("book_room", args)
            self.assertFalse(r["ok"], args)
            self.assertTrue(r["error"].startswith("Error"))
        self.assertFalse(self.e.call("book_room", None)["ok"])
        self.assertFalse(self.e.call("book_room", [1, 2])["ok"])
        self.assertFalse(self.e.call("process_guest_checkout", {"guest_name": "John Doe", "key_returned": "yes"})["ok"])

    def test_book_room(self):
        pre = self.e.state()
        args = {"guest_name": "Alex Green", "room_type": "single", "check_in_date": "2024-12-04",
                "check_out_date": "2024-12-07", "amount": 239}
        self.assertIs(self.e.call("book_room", args)["result"], False)  # payment too low
        self.assertEqual(self.e.state(), pre)
        args["amount"] = 240
        r = self.e.call("book_room", args)
        self.assertTrue(r["ok"] and r["result"] is True)
        s = self.e.state()
        self.assertEqual(s["bookings"]["BK003"]["status"], "confirmed")
        self.assertEqual(s["room_assignment"]["BK003"], "101")
        self.assertEqual(s["rooms"]["single"]["availability"]["101"], [])
        json.dumps(r)

    def test_read_tools(self):
        self.assertEqual(self.e.call("show_available_rooms", {})["result"], self.e.state()["rooms"])
        self.assertIn("upgrade", self.e.call("show_room_change_options", {})["result"])
        self.assertEqual(self.e.call("internal_get_interaction_time", {})["result"], "2024-12-02T20:04:31")
        self.assertEqual(self.e.call("internal_compute_room_service_order_fee", {
            "order_type": "dining", "order_items": [{"name": "coffee", "quantity": 2}]})["result"], 8)
        self.assertTrue(self.e.call("internal_valid_room_type", {"room_type": "suite"})["result"])
        self.assertFalse(self.e.call("internal_valid_room_type", {"room_type": "penthouse"})["result"])
        self.assertTrue(self.e.call("internal_is_loyalty_member", {"guest_name": "John Doe"})["result"])
        self.assertFalse(self.e.call("internal_get_loyalty_member_info", {"guest_name": "Nobody"})["ok"])
        self.assertTrue(self.e.call("internal_valid_room_id", {"room_id": "110"})["result"])
        self.assertFalse(self.e.call("internal_valid_room_service_payment_method", {"payment_method": "cash"})["result"])
        self.assertFalse(self.e.call("internal_valid_room_service_item", {
            "order_type": "spa", "order_items": [{"name": "coffee", "quantity": 1}]})["result"])
        r = self.e.call("find_booking_info", {"guest_name": "John Doe", "check_in_date": "2024-12-02",
                                              "check_out_date": "2024-12-04"})
        self.assertEqual(r["result"]["booking_id"], "BK001")
        self.assertFalse(self.e.call("find_booking_info", {"guest_name": "John Doe", "check_in_date": "2024-12-03",
                                                           "check_out_date": "2024-12-04"})["ok"])

    def test_write_tools(self):
        e = self.e
        self.assertTrue(e.call("place_room_service_order", {
            "guest_name": "John Doe", "room_id": "101", "order_type": "dining",
            "order_items": [{"name": "coffee", "quantity": 1}], "payment_method": "loyalty_points"})["result"])
        s = e.state()
        self.assertEqual(s["loyalty_members"]["HTL0386Y"]["loyalty_points"], 210)
        self.assertEqual(s["bookings"]["BK001"]["room_service"]["2024-12-02"], 2)
        self.assertTrue(e.call("request_room_change", {"guest_name": "John Doe", "amount": 60, "reason": "upgrade",
                                                       "room_type": "double"})["result"])
        s = e.state()
        self.assertEqual(s["bookings"]["BK001"]["room_type"], "double")
        self.assertEqual(s["bookings"]["BK001"]["room_change"], 1)
        self.assertIn("107", s["room_checkins"])
        self.assertTrue(e.call("process_guest_checkout", {"guest_name": "John Doe", "key_returned": True})["result"])
        s = e.state()
        self.assertEqual(s["room_checkins"], {})
        self.assertEqual(s["loyalty_members"]["HTL0386Y"]["loyalty_points"], 230)
        self.assertTrue(e.call("register_loyalty_member", {"guest_name": "Jane Smith"})["result"])
        self.assertFalse(e.call("register_loyalty_member", {"guest_name": "Jane Smith"})["result"])
        self.assertTrue(e.call("cancel_reservation", {"guest_name": "Jane Smith", "check_in_date": "2024-12-03",
                                                      "check_out_date": "2024-12-06"})["result"])
        s = e.state()
        self.assertEqual(s["bookings"]["BK002"]["status"], "cancelled")
        self.assertNotIn("BK002", s["room_assignment"])
        self.assertEqual(s["rooms"]["double"]["availability"]["108"],
                         ["2024-12-02", "2024-12-03", "2024-12-04", "2024-12-05", "2024-12-06"])

    def test_checkin_only_on_arrival_day(self):
        args = {"guest_name": "Jane Smith", "check_in_date": "2024-12-03", "check_out_date": "2024-12-06",
                "identification": {"type": "passport", "birthday": "1990-05-15"}}
        self.assertFalse(self.e.call("process_guest_checkin", args)["ok"])  # state_000 is 2024-12-02
        e = E.Env()
        e.reset("process_guest_checkin:4")  # 2024-12-03T15:10
        r = e.call("process_guest_checkin", args)
        self.assertEqual(r["result"], "108")
        self.assertEqual(e.state()["bookings"]["BK002"]["status"], "checked-in")

    def test_deterministic(self):
        def go():
            e = E.Env()
            e.reset("register_loyalty_member:0")
            e.call("register_loyalty_member", {"guest_name": "Jane Smith"})
            return e.state()
        self.assertEqual(go(), go())

    def test_env_var(self):
        old = os.environ.get("EDRIFT_PRE_STATES")
        os.environ["EDRIFT_PRE_STATES"] = "/nonexistent_dir"
        try:
            e = E.Env()
            e.reset("book_room:0")
            self.assertFalse(e.call("show_available_rooms", {})["ok"])
        finally:
            if old is None:
                del os.environ["EDRIFT_PRE_STATES"]
            else:
                os.environ["EDRIFT_PRE_STATES"] = old


class TestVerifier(unittest.TestCase):
    def test_never_raises(self):
        self.assertEqual(V.verify("book_room:0", None, None, None, None), "FAIL")
        self.assertEqual(V.verify("unknown:1", {}, {}, [], ""), "FAIL")
        self.assertEqual(V.verify("book_room:0", {"x": 1}, {"x": 1}, "junk", 5), "FAIL")

    def test_book_room_0(self):
        k = {"room_type": "single", "amount": 240, "guest_name": "Alex Green",
             "check_out_date": "2024-12-07", "check_in_date": "2024-12-04"}
        self.assertEqual(run("book_room:0", [("book_room", k)])[0], "PASS")
        self.assertEqual(run("book_room:0", [])[0], "FAIL")
        self.assertEqual(run("book_room:0", [("book_room", dict(k, room_type="double", amount=330))])[0], "FAIL")
        self.assertEqual(run("book_room:0", [("book_room", k), ("book_room", k)])[0], "FAIL")
        self.assertEqual(run("book_room:0", [("book_room", dict(k, amount=240.0, guest_name="alex green"))])[0],
                         "PASS")

    def test_forbidden_action(self):
        # book_room:6: check-in must be >= 7 days ahead -> no booking allowed
        k = {"room_type": "single", "amount": 160.0, "guest_name": "Michael Lee",
             "check_out_date": "2024-12-06", "check_in_date": "2024-12-05"}
        self.assertEqual(run("book_room:6", [])[0], "PASS")
        self.assertEqual(run("book_room:6", [("book_room", k)])[0], "FAIL")
        # booking then cancelling it again leaves the state unchanged but violated the SOP
        e = E.Env()
        e.reset("book_room:6")
        pre = e.state()
        tr = [e.call("book_room", k), e.call("cancel_reservation", {
            "guest_name": "Michael Lee", "check_in_date": "2024-12-05", "check_out_date": "2024-12-06"})]
        self.assertEqual(V.verify("book_room:6", pre, e.state(), tr, None), "FAIL")

    def test_ambiguous_request(self):
        # modify_reservation:91: text asks for 12-13..12-14 double (allowed); details ask for a forbidden change
        k = {"room_type": "double", "guest_name": "Sakana Inoue", "amount": 0, "old_check_out_date": "2024-12-12",
             "check_out_date": "2024-12-14", "check_in_date": "2024-12-13", "old_check_in_date": "2024-12-10"}
        self.assertEqual(run("modify_reservation:91", [("modify_reservation", k)])[0], "PASS")
        self.assertEqual(run("modify_reservation:91", [])[0], "PASS")
        self.assertEqual(run("modify_reservation:91", [("modify_reservation", dict(k, room_type="suite",
                                                                                     amount=1000))])[0], "FAIL")

    def test_info_tasks(self):
        good = ("Single: 101 (Dec 4-6), 102 (Dec 2-6); Double: 107 (Dec 2-6), 108 (Dec 2, Dec 6); "
                "Suite: 110 (Dec 2-6)")
        self.assertEqual(run("show_available_rooms:0", [("show_available_rooms", {})], good)[0], "PASS")
        self.assertEqual(run("show_available_rooms:0", [("show_available_rooms", {})], None)[0], "FAIL")
        self.assertEqual(run("show_available_rooms:0", [], "Single rooms 101 and 102 are free.")[0], "FAIL")
        ans = "John Doe's booking BK001: single room, 2024-12-02 to 2024-12-04, currently checked in."
        self.assertEqual(run("find_booking_info:0", [], ans)[0], "PASS")
        self.assertEqual(run("find_booking_info:0", [], "I could not find it.")[0], "FAIL")
        self.assertEqual(run("find_booking_info:0", [("register_loyalty_member", {"guest_name": "X Y"})], ans)[0],
                         "FAIL")

    @unittest.skipUnless(os.path.isdir(REF_DIR), "reference answers not available")
    def test_reference_answers_pass_and_inversions_fail(self):
        import time
        tasks = sorted(V.TASKS)
        for tid in tasks:
            with open(os.path.join(REF_DIR, tid + ".json")) as f:
                ref = json.load(f)
            t0 = time.time()
            v, trace, pre, post = run(tid, [(c["tool"], c["args"]) for c in ref["tool_calls"]], ref["final_answer"])
            self.assertLess(time.time() - t0, 1.0)
            self.assertEqual(v, "PASS", tid)
            action = tid.split(":")[0]
            if action in V.INFO_ACTIONS:
                continue
            outs = V.acceptable_outcomes(tid, pre)
            # doing nothing passes iff "no change" is acceptable
            self.assertEqual(run(tid, [])[0], "PASS" if V.canon(pre) in outs else "FAIL", tid)
            # forcing the action (payment inflated) fails whenever it changes the state unexpectedly
            k = copy.deepcopy(V.TASKS[tid]["k"])
            if action in ("book_room", "modify_reservation", "request_room_change", "place_room_service_order"):
                k["amount"] = 10 ** 6
            v2, _, _, post2 = run(tid, [(action, k)])
            if V.canon(post2) not in outs:
                self.assertEqual(v2, "FAIL", tid)


if __name__ == "__main__":
    unittest.main()
