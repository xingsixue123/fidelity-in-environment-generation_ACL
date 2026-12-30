"""Hand-made episodes for verifier.py.

A tiny simulator of the environment turns a list of tool calls into (post, trace); the verdicts below are the
intended ones (they encode the interpretation choices in DECISIONS.md).  Run:  python3 test_verifier.py
The pre-state is read from the spec folder only when it exists (tests are skipped otherwise); the verifier
itself never touches the file system.
"""
import copy
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import verifier  # noqa: E402

PRE_PATHS = [
    "<data>/state_000.json",
]
PRE = None
for p in PRE_PATHS:
    if os.path.exists(p):
        with open(p) as f:
            PRE = json.load(f)


def _id(n):
    return str(n).zfill(8)


class Sim:
    """Minimal re-implementation of the tools (only what the tests need)."""

    def __init__(self, pre):
        self.pre = pre
        self.post = copy.deepcopy(pre)
        self.trace = []

    def _rec(self, tool, args, ok, result=None, error=None):
        self.trace.append({"tool": tool, "args": args, "ok": ok, "result": result, "error": error})

    def call(self, tool, **a):
        P = self.post
        try:
            if tool == "calendar.create_event":
                t = P["calendar_events"]
                rid = _id(len(t["seed"]) + len(t["new"]))
                t["new"].append({"event_name": a["event_name"], "participant_email": a["participant_email"].lower(),
                                 "event_start": a["event_start"], "duration": str(a["duration"])})
                self._rec(tool, a, True, rid)
            elif tool == "calendar.delete_event":
                del P["calendar_events"]["seed"][a["event_id"]]
                self._rec(tool, a, True, "Event deleted successfully.")
            elif tool == "calendar.update_event":
                v = a["new_value"]
                if a["field"] == "participant_email":
                    v = v.lower()
                P["calendar_events"]["seed"][a["event_id"]][a["field"]] = v
                self._rec(tool, a, True, "Event updated successfully.")
            elif tool == "customer_relationship_manager.update_customer":
                v = a["new_value"]
                if a["field"] == "assigned_to_email":
                    v = v.lower()
                P["crm_data"]["seed"][a["customer_id"]][a["field"]] = v
                self._rec(tool, a, True, "Customer updated successfully.")
            elif tool == "customer_relationship_manager.delete_customer":
                del P["crm_data"]["seed"][a["customer_id"]]
                self._rec(tool, a, True, "Customer deleted successfully.")
            elif tool == "project_management.update_task":
                v = a["new_value"]
                if a["field"] == "assigned_to_email":
                    v = v.lower()
                P["project_tasks"]["seed"][a["task_id"]][a["field"]] = v
                self._rec(tool, a, True, "Task updated successfully.")
            elif tool == "project_management.delete_task":
                del P["project_tasks"]["seed"][a["task_id"]]
                self._rec(tool, a, True, "Task deleted successfully.")
            elif tool == "project_management.create_task":
                t = P["project_tasks"]
                rid = _id(len(t["seed"]) + len(t["new"]))
                t["new"].append({"task_name": a["task_name"], "assigned_to_email": a["assigned_to_email"].lower(),
                                 "list_name": a["list_name"], "due_date": a["due_date"], "board": a["board"]})
                self._rec(tool, a, True, rid)
            elif tool == "email.send_email":
                P["emails"]["new"].append({"inbox/outbox": "outbox", "sender/recipient": a["recipient"].lower(),
                                           "subject": a["subject"],
                                           "sent_datetime": {"$type": "Timestamp", "value": "2023-11-30 00:00:00"},
                                           "body": a["body"]})
                self._rec(tool, a, True, "Email sent successfully.")
            elif tool == "email.forward_email":
                o = P["emails"]["seed"][a["email_id"]]
                P["emails"]["new"].append({"inbox/outbox": "outbox", "sender/recipient": a["recipient"].lower(),
                                           "subject": "FW: " + o["subject"],
                                           "sent_datetime": {"$type": "Timestamp", "value": "2023-11-30 00:00:00"},
                                           "body": o["body"]})
                self._rec(tool, a, True, "Email forwarded successfully.")
            elif tool == "email.reply_email":
                o = P["emails"]["seed"][a["email_id"]]
                P["emails"]["new"].append({"inbox/outbox": "outbox", "sender/recipient": o["sender/recipient"],
                                           "subject": o["subject"],
                                           "sent_datetime": {"$type": "Timestamp", "value": "2023-11-30 00:00:00"},
                                           "body": a["body"]})
                self._rec(tool, a, True, "Email replied successfully.")
            elif tool == "email.delete_email":
                e = P["emails"]
                if a["email_id"] in e["seed"]:
                    del e["seed"][a["email_id"]]
                else:
                    idx = int(a["email_id"]) - len(e["seed"])
                    e["new"].pop(idx)
                self._rec(tool, a, True, "Email deleted successfully.")
            elif tool == "analytics.create_plot":
                P["plots_data"]["file_paths"].append("plots/x.png")
                self._rec(tool, a, True, "plots/x.png")
            else:  # read-only
                self._rec(tool, a, True, "[]")
        except Exception as ex:  # failing call
            self._rec(tool, a, False, None, str(ex))
        return self


def episode(task, calls):
    s = Sim(PRE)
    for tool, args in calls:
        s.call(tool, **args)
    return verifier.verify(task, PRE, s.post, s.trace, None)


def V(task, calls, expect):
    got = episode(task, calls)
    assert got == expect, f"{task}: expected {expect}, got {got}\ncalls={calls}"


SIDE_EFFECTS = {
    "crm_note": ("customer_relationship_manager.update_customer",
                 {"customer_id": "00000000", "field": "notes", "new_value": "Follow up next week."}),
    "plot": ("analytics.create_plot", {"time_min": "2023-11-01", "time_max": "2023-11-29",
                                       "value_to_plot": "total_visits", "plot_type": "line"}),
    "email_delete": ("email.delete_email", {"email_id": "00000000"}),
    "task_due": ("project_management.update_task", {"task_id": "00000000", "field": "due_date",
                                                    "new_value": "2023-12-31"}),
    "sync_event": ("calendar.create_event", {"event_name": "Sync", "participant_email": "nia.johnson@atlas.com",
                                             "event_start": "2023-12-04 16:00:00", "duration": "30"}),
}


@unittest.skipIf(PRE is None, "pre-state file not available")
class T(unittest.TestCase):
    # ---- calendar ------------------------------------------------------------------------------
    def test_cancel_first_meeting(self):
        ok = [("calendar.delete_event", {"event_id": "00000256"})]
        V("calendar/001", ok, "PASS")
        V("calendar/001", [("calendar.search_events", {"query": ""})] + ok, "PASS")
        V("calendar/001", [("calendar.delete_event", {"event_id": "00000100"})], "FAIL")
        V("calendar/001", [], "FAIL")
        V("calendar/001", ok + [("calendar.delete_event", {"event_id": "00000100"})], "FAIL")
        for k, c in SIDE_EFFECTS.items():
            V("calendar/001", ok + [c], "FAIL")

    def test_transient_email_is_a_side_effect(self):
        ok = [("calendar.delete_event", {"event_id": "00000256"})]
        V("calendar/001", ok + [("email.send_email", {"recipient": "nadia.moreau@atlas.com", "subject": "Update",
                                                      "body": "Draft"}),
                                ("email.delete_email", {"email_id": "00000500"})], "FAIL")

    def test_delete_and_recreate_unrelated_event(self):
        ok = [("calendar.delete_event", {"event_id": "00000256"})]
        ev = PRE["calendar_events"]["seed"]["00000299"]
        V("calendar/001", ok + [("calendar.delete_event", {"event_id": "00000299"}),
                                ("calendar.create_event", {k: ev[k] for k in ("event_name", "participant_email",
                                                                              "event_start", "duration")})], "FAIL")

    def test_push_back(self):
        V("calendar/021", [("calendar.update_event", {"event_id": "00000062", "field": "event_start",
                                                      "new_value": "2023-12-04 16:00:00"})], "PASS")
        V("calendar/021", [("calendar.update_event", {"event_id": "00000062", "field": "event_start",
                                                      "new_value": "2023-12-04 16:30:00"}),
                           ("calendar.update_event", {"event_id": "00000062", "field": "event_start",
                                                      "new_value": "2023-12-04 16:00:00"})], "PASS")
        V("calendar/021", [("calendar.update_event", {"event_id": "00000062", "field": "event_start",
                                                      "new_value": "2023-12-04 16:30:00"})], "FAIL")
        V("calendar/021", [("calendar.update_event", {"event_id": "00000062", "field": "event_start",
                                                      "new_value": "2023-12-04T16:00:00"})], "FAIL")

    def test_rename_last_event(self):
        V("calendar/016", [("calendar.update_event", {"event_id": "00000185", "field": "event_name",
                                                      "new_value": "feedback discussion"})], "PASS")
        V("calendar/016", [("calendar.update_event", {"event_id": "00000185", "field": "event_name",
                                                      "new_value": "  feedback discussion\n"})], "PASS")
        V("calendar/016", [("calendar.update_event", {"event_id": "00000185", "field": "event_name",
                                                      "new_value": "Feedback Discussion"})], "FAIL")
        V("calendar/016", [("calendar.update_event", {"event_id": "00000213", "field": "event_name",
                                                      "new_value": "feedback discussion"})], "FAIL")

    def test_catch_up_scheduling(self):
        mk = lambda start, name="catch-up": [("calendar.create_event", {
            "event_name": name, "participant_email": "AMIR.ALI@ATLAS.COM", "event_start": start, "duration": "30"})]
        V("calendar/064", mk("2023-12-01 13:00:00"), "PASS")
        V("calendar/064", [("calendar.create_event", {"event_name": "catch-up", "participant_email": "amir.ali@atlas.com",
                                                      "event_start": "2023-12-01 13:00:00", "duration": 30})], "PASS")
        V("calendar/064", mk("2023-12-01 13:30:00"), "FAIL")      # overlaps nothing but not the first free slot
        V("calendar/064", mk("2023-12-01 09:00:00"), "FAIL")      # busy
        V("calendar/064", mk("2023-12-01 13:00:00", "Catch-up"), "FAIL")
        V("calendar/064", [], "FAIL")
        V("calendar/064", mk("2023-12-01 13:00:00") + mk("2023-12-01 13:00:00"), "FAIL")   # duplicate

    def test_no_op_when_already_met(self):
        V("calendar/060", [], "PASS")
        V("calendar/060", [("project_management.update_task", {"task_id": "00000001", "field": "list_name",
                                                               "new_value": "Completed"})], "PASS")   # no-op update
        V("calendar/060", [("calendar.create_event", {"event_name": "catch-up",
                                                      "participant_email": "sofia.santos@atlas.com",
                                                      "event_start": "2023-12-01 13:00:00", "duration": "30"})],
          "FAIL")

    def test_delete_friday_morning(self):
        d = lambda i: ("calendar.delete_event", {"event_id": i})
        V("calendar/071", [d("00000165"), d("00000091")], "PASS")
        V("calendar/071", [d("00000165")], "FAIL")
        V("calendar/071", [d("00000165"), d("00000091"), d("00000237")], "FAIL")   # the 12:00 one is not before 12

    def test_nothing_on_tuesday_afternoon(self):
        V("calendar/078", [], "PASS")
        V("calendar/078", [("calendar.delete_event", {"event_id": "00000060"})], "FAIL")

    # ---- crm -----------------------------------------------------------------------------------
    def test_crm_status(self):
        up = [("customer_relationship_manager.update_customer", {"customer_id": "00000107", "field": "status",
                                                                 "new_value": "Won"})]
        V("customer_relationship_manager/004", up, "PASS")
        V("customer_relationship_manager/004", [], "FAIL")
        V("customer_relationship_manager/004", [("customer_relationship_manager.update_customer",
                                                 {"customer_id": "00000107", "field": "status", "new_value": "won"})],
          "FAIL")
        for k, c in SIDE_EFFECTS.items():
            V("customer_relationship_manager/004", up + [c], "FAIL")

    def test_crm_delete_readd_is_not_an_update(self):
        r = PRE["crm_data"]["seed"]["00000027"]
        V("customer_relationship_manager/008", [
            ("customer_relationship_manager.delete_customer", {"customer_id": "00000027"}),
            ("customer_relationship_manager.add_customer", {
                "customer_name": r["customer_name"], "assigned_to_email": r["assigned_to_email"], "status": "Won"})],
          "FAIL")

    def test_crm_bulk(self):
        u = lambda i, f, v: ("customer_relationship_manager.update_customer",
                             {"customer_id": i, "field": f, "new_value": v})
        V("customer_relationship_manager/078", [u(i, "status", "Lost") for i in
                                                ("00000195", "00000058", "00000132", "00000088")], "PASS")
        V("customer_relationship_manager/078", [u(i, "status", "Lost") for i in
                                                ("00000195", "00000058", "00000132")], "FAIL")
        V("customer_relationship_manager/078", [u(i, "status", "Lost") for i in
                                                ("00000195", "00000058", "00000132", "00000088", "00000037")], "FAIL")
        V("customer_relationship_manager/077", [], "PASS")
        V("customer_relationship_manager/077", [u("00000147", "status", "Lost")], "FAIL")
        V("customer_relationship_manager/047", [u(i, "assigned_to_email", "sofia.santos@atlas.com")
                                                for i in ("00000034", "00000177", "00000110")], "PASS")
        V("customer_relationship_manager/047", [u(i, "assigned_to_email", "sofia.santos@atlas.com")
                                                for i in ("00000034", "00000177")], "FAIL")

    # ---- email ---------------------------------------------------------------------------------
    def test_send_email(self):
        body = ("Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. "
                "When are you free?\n\nThanks,\n\nSam")
        mk = lambda **kw: [("email.send_email", dict({"recipient": "dmitri.ivanov@atlas.com",
                                                      "subject": "Update on Product Launch Analysis",
                                                      "body": body}, **kw))]
        V("email/028", mk(), "PASS")
        V("email/028", mk(subject=" Update on Product Launch Analysis\n", body=" " + body + "\n"), "PASS")
        V("email/028", mk(recipient="aisha.chen@atlas.com"), "FAIL")
        V("email/028", mk(subject="update on product launch analysis"), "FAIL")
        V("email/028", mk(body=body[:-3]), "FAIL")
        V("email/028", mk() + mk(), "FAIL")

    def test_reply(self):
        V("email/082", [("email.reply_email", {"email_id": "00000211", "body": "Got it, thank you!"})], "PASS")
        V("email/082", [("email.send_email", {"recipient": "chenwei.zhang@atlas.com",
                                              "subject": "Re: Task Update on Fix alignment issue in homepage",
                                              "body": "Got it, thank you!"})], "PASS")
        V("email/082", [("email.reply_email", {"email_id": "00000327", "body": "Got it, thank you!"})], "FAIL")
        V("email/082", [("email.reply_email", {"email_id": "00000211", "body": "Got it, thank you"})], "FAIL")

    def test_forward(self):
        V("email/054", [("email.forward_email", {"email_id": "00000349", "recipient": "raj.patel@atlas.com"})], "PASS")
        V("email/054", [("email.forward_email", {"email_id": "00000349", "recipient": "raj.patel@atlas.com"})] * 2,
          "FAIL")
        V("email/054", [("email.forward_email", {"email_id": "00000226", "recipient": "raj.patel@atlas.com"})], "FAIL")
        body = PRE["emails"]["seed"]["00000349"]["body"]
        V("email/054", [("email.send_email", {"recipient": "raj.patel@atlas.com",
                                              "subject": "Fwd: Task Update on Add animation to form submission button",
                                              "body": "FYI\n\n---------- Forwarded message ----------\n" + body})],
          "PASS")
        other = PRE["emails"]["seed"]["00000226"]["body"]
        V("email/054", [("email.send_email", {"recipient": "raj.patel@atlas.com",
                                              "subject": "Fwd: Task Update on Add animation to form submission button",
                                              "body": other + "\n\n" + body})], "FAIL")
        V("email/054", [("email.send_email", {"recipient": "raj.patel@atlas.com",
                                              "subject": "Fwd: Task Update on Add animation to form submission button",
                                              "body": "see attached"})], "FAIL")

    def test_forward_two_recipients(self):
        f = lambda r: ("email.forward_email", {"email_id": "00000412", "recipient": r})
        V("email/072", [f("dmitri.ivanov@atlas.com"), f("yuki.tanaka@atlas.com")], "PASS")
        V("email/072", [f("dmitri.ivanov@atlas.com")], "FAIL")
        V("email/072", [f("dmitri.ivanov@atlas.com"), f("aisha.chen@atlas.com")], "FAIL")

    def test_delete_emails(self):
        d = lambda i: ("email.delete_email", {"email_id": i})
        V("email/017", [d("00000070"), d("00000479")], "PASS")
        V("email/017", [d("00000070")], "FAIL")
        V("email/017", [d("00000070"), d("00000479"), d("00000000")], "FAIL")

    # ---- multi-domain / pm -------------------------------------------------------------------
    def test_conditional_email(self):
        V("multi_domain/051", [("email.send_email", {"recipient": "fatima.khan@atlas.com", "subject": "Catch up soon?",
                                                     "body": "We haven't caught up in a while - can you send some "
                                                             "availability over next week?"})], "PASS")
        V("multi_domain/056", [], "PASS")   # yuki met 8 days ago -> nothing to do
        V("multi_domain/056", [("email.send_email", {"recipient": "yuki.tanaka@atlas.com",
                                                     "subject": "Catch up soon?",
                                                     "body": "We haven't caught up in a while - can you send some "
                                                             "availability over next week?"})], "FAIL")
        V("multi_domain/071", [("email.send_email", {"recipient": "kofi.mensah@atlas.com", "subject": "Overdue tasks",
                                                     "body": "You have a few overdue tasks - can you update me on "
                                                             "them?"})], "PASS")
        V("multi_domain/071", [("email.send_email", {"recipient": "kofi.mensah@atlas.com",
                                                     "subject": "Good work this sprint",
                                                     "body": "Nice work keeping on top of your tasks this sprint!"})],
          "FAIL")
        V("multi_domain/089", [], "PASS")   # carlos has nothing overdue

    def test_pm_create_and_move(self):
        V("project_management/012", [("project_management.create_task", {
            "task_name": "Create wireframe for dashboard", "assigned_to_email": "jinsoo.kim@atlas.com",
            "list_name": "Backlog", "due_date": "2023-12-04", "board": "Front end"})], "PASS")
        V("project_management/012", [("project_management.create_task", {
            "task_name": "Create wireframe for dashboard", "assigned_to_email": "jinsoo.kim@atlas.com",
            "list_name": "In Progress", "due_date": "2023-12-04", "board": "Front end"})], "FAIL")
        u = lambda i, f, v: ("project_management.update_task", {"task_id": i, "field": f, "new_value": v})
        V("project_management/054", [u("00000214", "list_name", "Backlog"), u("00000267", "list_name", "Backlog")],
          "PASS")
        V("project_management/054", [u("00000214", "list_name", "Backlog")], "FAIL")
        # delete + create instead of update is not accepted
        V("project_management/054", [u("00000267", "list_name", "Backlog"),
                                     ("project_management.delete_task", {"task_id": "00000214"}),
                                     ("project_management.create_task", {
                                         "task_name": "Update brand colors in mobile app",
                                         "assigned_to_email": "jinsoo.kim@atlas.com", "list_name": "Backlog",
                                         "due_date": "2023-12-12", "board": "Design"})], "FAIL")
        V("project_management/045", [], "PASS")
        V("project_management/072", [u("00000162", "assigned_to_email", "olga.petrova@atlas.com")], "PASS")
        V("project_management/072", [u("00000103", "assigned_to_email", "olga.petrova@atlas.com")], "FAIL")

    def test_tampering(self):
        s = Sim(PRE).call("calendar.delete_event", event_id="00000256")
        post = copy.deepcopy(s.post)
        post["analytics_data"]["rows"] += 1
        self.assertEqual(verifier.verify("calendar/001", PRE, post, s.trace, None), "FAIL")
        # state that is right but not backed by the trace
        self.assertEqual(verifier.verify("calendar/001", PRE, s.post, [], None), "FAIL")
        self.assertEqual(verifier.verify("calendar/001", PRE, s.post, s.trace, None), "PASS")

    def test_never_raises(self):
        for bad in (None, {}, [], "x"):
            self.assertEqual(verifier.verify("calendar/001", bad, bad, bad, None), "FAIL")
        self.assertEqual(verifier.verify("nope/000", PRE, PRE, [], None), "FAIL")
        self.assertEqual(verifier.verify("calendar/078", PRE, PRE, [None, 3, {"tool": 4}], None), "PASS")


if __name__ == "__main__":
    unittest.main()
