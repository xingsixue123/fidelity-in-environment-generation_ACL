"""Lightweight sanity tests for verifier.py (not used at grading time)."""

import copy
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import verifier

SPEC_DIR = os.environ.get(
    "PALL_SPEC_DIR",
    "<data>/spec",
)
STATE_PATH = os.path.join(SPEC_DIR, "pre_states", "state_000.json")
TASKS_PATH = os.path.join(SPEC_DIR, "tasks.json")


def _value(v):
    if isinstance(v, tuple):
        if v and v[0] == "forward":
            return v[1]
        return v[0]
    return v


def build_post(task_id, pre):
    spec = verifier._build_spec(task_id, pre)
    post = copy.deepcopy(pre)
    for table in verifier.TABLES:
        seed = copy.deepcopy(pre[table]["seed"])
        for rid in spec["deletes"].get(table, set()):
            seed.pop(rid, None)
        for rid, fields in spec["updates"].get(table, {}).items():
            for field, (value, _mode) in fields.items():
                seed[rid][field] = value
        new = []
        for fields in spec["inserts"].get(table, []):
            row = {}
            for field, (value, mode) in fields.items():
                if field == verifier.ID_COL[table]:
                    continue
                if isinstance(mode, tuple) and mode[0] == "any":
                    row[field] = "Some name"
                elif isinstance(mode, tuple) and mode[0] == "one_of":
                    row[field] = sorted(mode[1])[0]
                else:
                    row[field] = _value(value)
            new.append(row)
        new.sort(key=lambda r: json.dumps(r, sort_keys=True))
        post[table]["seed"] = seed
        post[table]["new"] = new
    return post, spec


def build_trace(spec):
    trace = []
    for rid in spec["deletes"].get("emails", set()):
        trace.append({"tool": "email.delete_email", "args": {"email_id": rid}, "ok": True, "result": "", "error": None})
    for rid in spec["deletes"].get("calendar_events", set()):
        trace.append({"tool": "calendar.delete_event", "args": {"event_id": rid}, "ok": True, "result": "", "error": None})
    for rid in spec["deletes"].get("crm_data", set()):
        trace.append({"tool": "customer_relationship_manager.delete_customer", "args": {"customer_id": rid}, "ok": True, "result": "", "error": None})
    for rid in spec["deletes"].get("project_tasks", set()):
        trace.append({"tool": "project_management.delete_task", "args": {"task_id": rid}, "ok": True, "result": "", "error": None})
    for _ in spec["inserts"].get("emails", []):
        trace.append({"tool": "email.send_email", "args": {}, "ok": True, "result": "", "error": None})
    return trace


@unittest.skipUnless(os.path.exists(STATE_PATH) and os.path.exists(TASKS_PATH), "spec files unavailable")
class VerifierTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(STATE_PATH) as fh:
            cls.pre = json.load(fh)
        with open(TASKS_PATH) as fh:
            cls.tasks = json.load(fh)

    def _check(self, task_id):
        post, spec = build_post(task_id, self.pre)
        return verifier.verify(task_id, self.pre, post, build_trace(spec), None), post, spec

    def test_all_expected_end_states_pass(self):
        for task in self.tasks:
            result, _, _ = self._check(task["task_id"])
            self.assertEqual(result, "PASS", task["task_id"])

    def test_extra_event_fails(self):
        result, post, spec = self._check("calendar/064")
        post["calendar_events"]["new"].append({
            "event_name": "extra", "participant_email": "a@b.com",
            "event_start": "2023-12-02 09:00:00", "duration": "30",
        })
        self.assertEqual(verifier.verify("calendar/064", self.pre, post, build_trace(spec), None), "FAIL")

    def test_noop_change_task_fails(self):
        self.assertEqual(verifier.verify("calendar/001", self.pre, copy.deepcopy(self.pre), [], None), "FAIL")

    def test_delete_recreate_update_fails(self):
        result, post, spec = self._check("calendar/016")
        trace = build_trace(spec) + [{"tool": "calendar.delete_event", "args": {"event_id": "00000185"}, "ok": True, "result": "", "error": None}]
        self.assertEqual(verifier.verify("calendar/016", self.pre, post, trace, None), "FAIL")

    def test_sent_then_deleted_email_fails(self):
        result, post, spec = self._check("email/028")
        trace = build_trace(spec) + [{"tool": "email.send_email", "args": {}, "ok": True, "result": "", "error": None}]
        self.assertEqual(verifier.verify("email/028", self.pre, post, trace, None), "FAIL")

    def test_plot_fails(self):
        result, post, spec = self._check("email/028")
        post["plots_data"]["file_paths"].append("plots/x.png")
        self.assertEqual(verifier.verify("email/028", self.pre, post, build_trace(spec), None), "FAIL")


if __name__ == "__main__":
    unittest.main()
