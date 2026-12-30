"""Run with python3 -m unittest -v test_verifier.

Only these development tests read files. verifier.py is entirely standalone.
"""

from copy import deepcopy
import json
from pathlib import Path
import time
import unittest

from verifier import verify


SPEC = Path("<data>/spec")


def call(tool, args, result="Success", ok=True):
    return {"tool": tool, "args": args, "ok": ok, "result": result, "error": None if ok else "Failed"}


class VerifierTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.baseline = json.loads((SPEC / "pre_states/state_000.json").read_text())

    def setUp(self):
        self.pre = deepcopy(self.baseline)
        self.post = deepcopy(self.pre)
        self.trace = []

    def verdict(self, task, expected="PASS", answer=None):
        self.assertEqual(verify(task, self.pre, self.post, self.trace, answer), expected)

    def update(self, table, key, field, value):
        tools = {"calendar_events": ("calendar.update_event", "event_id"),
                 "crm_data": ("customer_relationship_manager.update_customer", "customer_id"),
                 "project_tasks": ("project_management.update_task", "task_id")}
        tool, field_id = tools[table]
        self.post[table]["seed"][key][field] = value
        self.trace.append(call(tool, {field_id: key, "field": field, "new_value": value}))

    def delete(self, table, key):
        tools = {"calendar_events": ("calendar.delete_event", "event_id"),
                 "crm_data": ("customer_relationship_manager.delete_customer", "customer_id"),
                 "emails": ("email.delete_email", "email_id")}
        tool, field_id = tools[table]
        del self.post[table]["seed"][key]
        self.trace.append(call(tool, {field_id: key}))

    def event(self, name="catch-up", participant="amir.ali@atlas.com", start="2023-12-01 13:00:00", duration="30"):
        row = {"event_name": name, "participant_email": participant, "event_start": start, "duration": duration}
        key = str(300 + len(self.post["calendar_events"]["new"])).zfill(8)
        self.post["calendar_events"]["new"].append(row)
        self.trace.append(call("calendar.create_event", dict(row), key))

    def send(self, recipient, subject, body):
        self.post["emails"]["new"].append({"inbox/outbox": "outbox", "sender/recipient": recipient,
                                          "subject": subject, "body": body, "sent_datetime": "2023-11-30 00:00:00"})
        self.trace.append(call("email.send_email", {"recipient": recipient, "subject": subject, "body": body}))

    def forward(self, source, recipient):
        row = self.pre["emails"]["seed"][source]
        self.send(recipient, "FW: " + row["subject"], row["body"])
        self.trace[-1] = call("email.forward_email", {"email_id": source, "recipient": recipient})

    def test_all_reference_episodes(self):
        count = 0
        with (SPEC / "graded_examples.jsonl").open() as episodes:
            for line in episodes:
                e = json.loads(line)
                with self.subTest(task=e["task_id"], example=e["example_id"]):
                    self.assertEqual(verify(e["task_id"], e["pre"], e["post"], e["trace"], e["answer"]), e["reference_verdict"])
                count += 1
        self.assertEqual(count, 180)

    def test_cancel_first_meeting_without_positive_reference(self):
        self.delete("calendar_events", "00000256")
        self.verdict("calendar/001")

    def test_first_meeting_target_is_computed_from_pre(self):
        row = self.pre["calendar_events"]["seed"]["00000256"]
        row["event_start"] = "2023-12-13 17:00:00"
        self.post = deepcopy(self.pre)
        rows = [r for r in self.pre["calendar_events"]["seed"].values() if r["event_start"].startswith("2023-12-13")]
        target = min(rows, key=lambda r: r["event_start"])["event_id"]
        self.assertNotEqual(target, "00000256")
        self.delete("calendar_events", target)
        self.verdict("calendar/001")

    def test_correct_state_needs_write_evidence(self):
        self.post["crm_data"]["seed"]["00000107"]["status"] = "Won"
        self.verdict("customer_relationship_manager/004", "FAIL")

    def test_claimed_success_is_not_completion(self):
        self.verdict("calendar/001", "FAIL", "Done, your first meeting was canceled.")

    def test_failed_write_cannot_explain_change(self):
        self.update("crm_data", "00000107", "status", "Won")
        self.trace[0]["ok"] = False
        self.trace[0]["error"] = "Failed"
        self.verdict("customer_relationship_manager/004", "FAIL")

    def test_unrelated_read_and_failed_call_are_allowed(self):
        self.delete("calendar_events", "00000256")
        self.trace.insert(0, call("email.search_emails", {"query": "random"}, "[]"))
        self.trace.append(call("missing.tool", {}, None, False))
        self.verdict("calendar/001")

    def test_unrelated_noop_update_is_allowed(self):
        self.delete("calendar_events", "00000256")
        self.update("project_tasks", "00000001", "list_name", "Completed")
        self.verdict("calendar/001")

    def test_corrected_target_update_is_allowed(self):
        self.update("calendar_events", "00000062", "event_start", "2023-12-04 16:30:00")
        self.update("calendar_events", "00000062", "event_start", "2023-12-04 16:00:00")
        self.verdict("calendar/021")

    def test_unrelated_restored_update_is_rejected(self):
        self.delete("calendar_events", "00000256")
        original = self.pre["crm_data"]["seed"]["00000000"]["notes"]
        self.update("crm_data", "00000000", "notes", "Unrelated change")
        self.update("crm_data", "00000000", "notes", original)
        self.verdict("calendar/001", "FAIL")

    def test_send_then_delete_cannot_hide_delivery(self):
        self.delete("calendar_events", "00000256")
        self.trace.extend([call("email.send_email", {"recipient": "nadia.moreau@atlas.com", "subject": "oops", "body": "x"}),
                           call("email.delete_email", {"email_id": "00000500"})])
        self.verdict("calendar/001", "FAIL")

    def test_correct_free_slot_and_numeric_duration(self):
        self.event(duration="30.0")
        self.verdict("calendar/064")

    def test_later_free_slot_is_not_first(self):
        self.event(start="2023-12-01 14:00:00")
        self.verdict("calendar/064", "FAIL")

    def test_free_slot_changes_with_calendar(self):
        self.pre["calendar_events"]["seed"]["00000900"] = {
            "event_id": "00000900", "event_name": "Additional busy time", "participant_email": "amir.ali@atlas.com",
            "event_start": "2023-12-01 13:00:00", "duration": "30"}
        self.post = deepcopy(self.pre)
        self.event(start="2023-12-01 14:00:00")
        self.trace[-1]["result"] = "00000901"
        self.verdict("calendar/064")

    def test_recent_contact_turns_creation_into_noop(self):
        self.pre["calendar_events"]["seed"]["00000900"] = {
            "event_id": "00000900", "event_name": "Recent catch-up", "participant_email": "amir.ali@atlas.com",
            "event_start": "2023-11-29 12:00:00", "duration": "30"}
        self.post = deepcopy(self.pre)
        self.verdict("calendar/064")
        self.event()
        self.verdict("calendar/064", "FAIL")

    def test_duplicate_event_rejected(self):
        self.event()
        self.event()
        self.verdict("calendar/064", "FAIL")

    def test_iso_T_calendar_timestamp_rejected(self):
        self.event(start="2023-12-01T13:00:00")
        self.verdict("calendar/064", "FAIL")

    def test_created_event_can_be_corrected(self):
        self.event(name="Temporary title")
        self.post["calendar_events"]["new"][0]["event_name"] = "catch-up"
        self.trace.append(call("calendar.update_event", {"event_id": "00000300", "field": "event_name", "new_value": "catch-up"}))
        self.verdict("calendar/064")

    def test_crm_lead_filter_changes_with_input(self):
        self.pre["crm_data"]["seed"]["00000000"]["status"] = "Lead"
        self.post = deepcopy(self.pre)
        self.update("crm_data", "00000000", "assigned_to_email", "lena.schmidt@atlas.com")
        self.verdict("customer_relationship_manager/042")

    def test_delete_and_recreate_is_not_update(self):
        original = deepcopy(self.pre["crm_data"]["seed"]["00000107"])
        self.trace.append(call("customer_relationship_manager.delete_customer", {"customer_id": "00000107"}))
        original.pop("customer_id")
        original["status"] = "Won"
        self.trace.append(call("customer_relationship_manager.add_customer", original, "00000107"))
        self.post["crm_data"]["seed"]["00000107"]["status"] = "Won"
        self.verdict("customer_relationship_manager/004", "FAIL")

    def test_last_week_forward_without_positive_reference(self):
        self.forward("00000308", "carlos.rodriguez@atlas.com")
        self.verdict("email/049")

    def test_manual_forward_with_quoted_body(self):
        source = self.pre["emails"]["seed"]["00000206"]
        quoted = "\n".join("> " + line for line in source["body"].replace("\\n", "\n").splitlines())
        self.send("raj.patel@atlas.com", "Fwd: " + source["subject"], "FYI, forwarding this.\n\n" + quoted)
        self.verdict("email/069")

    def test_truncated_forward_fails(self):
        source = self.pre["emails"]["seed"]["00000206"]
        self.send("raj.patel@atlas.com", "FW: " + source["subject"], source["body"][:60])
        self.verdict("email/069", "FAIL")

    def test_wrong_thread_even_with_identical_text_fails(self):
        source = deepcopy(self.pre["emails"]["seed"]["00000206"])
        source.update(email_id="00000900", sent_datetime="2023-11-01 09:00:00")
        self.pre["emails"]["seed"]["00000900"] = source
        self.post = deepcopy(self.pre)
        self.forward("00000900", "raj.patel@atlas.com")
        self.verdict("email/069", "FAIL")

    def test_two_recipient_delivery_in_one_message(self):
        self.forward("00000412", "dmitri.ivanov@atlas.com; yuki.tanaka@atlas.com")
        self.verdict("email/072")

    def test_extra_recipient_fails(self):
        self.forward("00000412", "dmitri.ivanov@atlas.com, yuki.tanaka@atlas.com, nadia.moreau@atlas.com")
        self.verdict("email/072", "FAIL")

    def test_manual_reply_subject_prefix_and_whitespace(self):
        self.send("amir.ali@atlas.com", " Re: Update on Risk Management Forum\n", " Got it, thank you!\n")
        self.verdict("email/086")

    def test_quoted_body_case_is_significant(self):
        self.send("amir.ali@atlas.com", "Update on Risk Management Forum", "GOT IT, THANK YOU!")
        self.verdict("email/086", "FAIL")

    def test_no_overdue_branch_emails_congratulations(self):
        for row in self.pre["project_tasks"]["seed"].values():
            if row["assigned_to_email"] == "kofi.mensah@atlas.com":
                row["list_name"] = "Completed"
        self.post = deepcopy(self.pre)
        self.send("kofi.mensah@atlas.com", "Good work this sprint", "Nice work keeping on top of your tasks this sprint!")
        self.verdict("multi_domain/071")

    def test_unknown_analytics_fingerprint_requires_evidence(self):
        self.pre["analytics_data"]["sha256"] = "different"
        self.post = deepcopy(self.pre)
        self.verdict("multi_domain/120", "FAIL")
        self.trace.append(call("analytics.get_average_session_duration", {"time_min": "2023-11-27"},
                               json.dumps({"2023-11-27": 19, "2023-11-28": 18, "2023-11-29": 17})))
        self.verdict("multi_domain/120")

    def test_urgent_completed_tasks_excluded_and_ties_allowed(self):
        candidate = self.pre["project_tasks"]["seed"]["00000164"]
        candidate["due_date"] = "2023-11-30"
        self.post = deepcopy(self.pre)
        self.update("project_tasks", "00000164", "assigned_to_email", "olga.petrova@atlas.com")
        self.verdict("project_management/072")

    def test_urgent_cannot_reassign_both_tied_tasks(self):
        self.pre["project_tasks"]["seed"]["00000164"]["due_date"] = "2023-11-30"
        self.post = deepcopy(self.pre)
        self.update("project_tasks", "00000164", "assigned_to_email", "olga.petrova@atlas.com")
        self.update("project_tasks", "00000162", "assigned_to_email", "olga.petrova@atlas.com")
        self.verdict("project_management/072", "FAIL")

    def test_readonly_metadata_change_rejected(self):
        self.delete("calendar_events", "00000256")
        self.post["directory_emails"]["rows"] -= 1
        self.verdict("calendar/001", "FAIL")

    def test_unknown_and_malformed_inputs_fail(self):
        inputs = [([], {}, {}, [], None), ("unknown/001", self.pre, self.post, [], None),
                  ("calendar/001", None, self.post, [], None), ("calendar/001", self.pre, self.post, None, None),
                  ("calendar/001", self.pre, self.post, [{}], None), ("calendar/001", self.pre, {}, [], None)]
        for args in inputs:
            with self.subTest(task=args[0]):
                self.assertEqual(verify(*args), "FAIL")

    def test_deterministic_fast_and_does_not_mutate(self):
        self.event()
        saved = deepcopy((self.pre, self.post, self.trace))
        started = time.perf_counter()
        for _ in range(3):
            self.verdict("calendar/064")
        self.assertLess((time.perf_counter() - started) / 3, 1.0)
        self.assertEqual((self.pre, self.post, self.trace), saved)


if __name__ == "__main__":
    unittest.main()
