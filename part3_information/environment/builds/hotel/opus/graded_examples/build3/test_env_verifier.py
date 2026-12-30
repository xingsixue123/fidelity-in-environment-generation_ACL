"""Self-tests for env.py and verifier.py (python3 -m unittest test_env_verifier -v).

Uses only the pre-states (via env.py) plus, when present, the graded examples of
the specification directory for the agreement test.
"""

import copy
import json
import os
import random
import time
import unittest

import env as E
import verifier as V

SPEC_DIR = os.path.dirname(os.path.abspath(os.environ.get("EDRIFT_PRE_STATES") or E.DEFAULT_PRE_STATES))
GRADED = os.path.join(SPEC_DIR, "graded_examples.jsonl")


def _episode(task_id, calls, answer=None):
    env = E.Env()
    env.reset(task_id)
    pre = env.state()
    trace = [env.call(t, a) for t, a in calls]
    return V.verify(task_id, pre, env.state(), trace, answer), trace


def _allowed(task_id):
    action = task_id.split(":")[0]
    ti, uki = V._TASKS[task_id]
    env = E.Env()
    env.reset(task_id)
    pre = env.state()
    return V._implicit_ok(action, pre, uki) and V._eval(V._Ctx(action, pre, uki), V._TREES[ti])


class EnvTests(unittest.TestCase):
    def test_all_tasks_reset(self):
        for tid in V._TASKS:
            env = E.Env()
            env.reset(tid)
            self.assertIn("bookings", env.state())

    def test_record_shape_and_errors(self):
        env = E.Env()
        env.reset("book_room:0")
        r = env.call("no_such_tool", {})
        self.assertEqual(r["ok"], False)
        self.assertEqual(r["error"], "Error: Tool no_such_tool not found.")
        r = env.call("book_room", {"room_type": "single"})
        self.assertFalse(r["ok"])
        self.assertIn("Missing required argument", r["error"])
        r = env.call("book_room", {"room_type": "single", "amount": "240", "guest_name": "A",
                                   "check_in_date": "2024-12-04", "check_out_date": "2024-12-07"})
        self.assertFalse(r["ok"])
        r = env.call("book_room", {"room_type": "single", "amount": 240, "guest_name": "A",
                                   "check_in_date": "2024-12-04", "check_out_date": "2024-12-07", "x": 1})
        self.assertFalse(r["ok"])
        r = env.call("show_available_rooms", {})
        self.assertTrue(r["ok"])
        self.assertEqual(set(r), {"tool", "args", "ok", "result", "error"})

    def test_book_room_semantics(self):
        env = E.Env()
        env.reset("book_room:0")
        r = env.call("book_room", {"room_type": "single", "amount": 240, "guest_name": "Alex Green",
                                   "check_out_date": "2024-12-07", "check_in_date": "2024-12-04"})
        self.assertTrue(r["ok"])
        s = env.state()
        self.assertEqual(s["bookings"]["BK003"]["status"], "confirmed")
        self.assertEqual(s["room_assignment"]["BK003"], "101")
        self.assertEqual(s["rooms"]["single"]["availability"]["101"], [])

    def test_register_id_and_duplicate(self):
        env = E.Env()
        env.reset("register_loyalty_member:0")
        self.assertTrue(env.call("register_loyalty_member", {"guest_name": "Jane Smith"})["ok"])
        self.assertIn("HTL6355V", env.state()["loyalty_members"])
        self.assertFalse(env.call("register_loyalty_member", {"guest_name": "Jane Smith"})["ok"])

    def test_checkout_adds_points(self):
        env = E.Env()
        env.reset("process_guest_checkout:0")
        r = env.call("process_guest_checkout", {"guest_name": "John Doe", "key_returned": True})
        self.assertTrue(r["ok"])
        s = env.state()
        self.assertNotIn("BK001", s["bookings"])
        self.assertEqual(s["loyalty_members"]["HTL0386Y"]["loyalty_points"], 270)

    def test_fuzz_never_crashes(self):
        rng = random.Random(1)
        vals = [None, True, 0, -1, 2.5, "", "single", "2024-12-04", "2024-W49-3", "John Doe", [], {},
                [{"name": "coffee", "quantity": 1}], {"type": "passport", "birthday": "1990-01-01"}]
        tools = list(E.TOOL_SCHEMAS) + ["exit_conversation", "bogus"]
        tids = list(V._TASKS)
        for _ in range(3000):
            env = E.Env()
            env.reset(rng.choice(tids))
            tool = rng.choice(tools)
            props = E.TOOL_SCHEMAS.get(tool, {}).get("properties", {"a": None})
            args = {k: rng.choice(vals) for k in props if rng.random() < 0.9}
            r = env.call(tool, args)
            json.dumps(r)
            json.dumps(env.state())
            if not r["ok"] and tool != "exit_conversation":
                self.assertTrue(isinstance(r["error"], str) and r["error"])


class VerifierTests(unittest.TestCase):
    def test_golden_and_violations(self):
        for tid, (ti, uki) in V._TASKS.items():
            action = tid.split(":")[0]
            if action in ("show_available_rooms", "find_booking_info"):
                v, _ = _episode(tid, [(action, dict(uki))])
                self.assertEqual(v, "PASS", tid)
                continue
            if _allowed(tid):
                v, tr = _episode(tid, [(action, copy.deepcopy(uki))])
                self.assertTrue(tr[-1]["ok"], tid)
                self.assertEqual(v, "PASS", tid)
                self.assertEqual(_episode(tid, [])[0], "FAIL", tid)
                v, _ = _episode(tid, [(action, copy.deepcopy(uki)),
                                      ("register_loyalty_member", {"guest_name": "Golden Probe Guest"})])
                self.assertEqual(v, "FAIL", tid)
            else:
                self.assertEqual(_episode(tid, [])[0], "PASS", tid)
                v, tr = _episode(tid, [(action, copy.deepcopy(uki))])
                if tr[-1]["ok"]:
                    self.assertEqual(v, "FAIL", tid)

    def test_wrong_amount_fails(self):
        u = V._TASKS["book_room:0"][1]
        w = dict(u, amount=240.01)
        self.assertEqual(_episode("book_room:0", [("book_room", w)])[0], "FAIL")
        self.assertEqual(_episode("book_room:0", [("book_room", dict(u, amount=240.0))])[0], "PASS")

    def test_never_raises_and_fast(self):
        pre = E.Env()
        pre.reset("book_room:0")
        pre = pre.state()
        t0 = time.time()
        for tid in list(V._TASKS)[:40] + ["unknown:0", None]:
            for p in (None, {}, pre, "x"):
                for q in (None, {}, pre, []):
                    for tr in (None, [], [None], [{"tool": "book_room", "ok": True, "result": True}]):
                        self.assertIn(V.verify(tid, p, q, tr, None), ("PASS", "FAIL"))
        self.assertLess(time.time() - t0, 30)

    @unittest.skipUnless(os.path.exists(GRADED), "graded examples not available")
    def test_agreement_with_graded_examples(self):
        agree = total = 0
        with open(GRADED, encoding="utf-8") as fh:
            for line in fh:
                x = json.loads(line)
                t0 = time.time()
                v = V.verify(x["task_id"], x["pre"], x["post"], x["trace"], x["answer"])
                self.assertLess(time.time() - t0, 1.0)
                agree += v == x["reference_verdict"]
                total += 1
        self.assertGreaterEqual(agree / total, 0.98, f"{agree}/{total}")


if __name__ == "__main__":
    unittest.main()
