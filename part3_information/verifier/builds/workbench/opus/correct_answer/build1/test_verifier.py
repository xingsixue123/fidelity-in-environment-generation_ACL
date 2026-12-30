"""Tests for verifier.py.

Replays every reference solution through a small simulator of the tools
(WorkBench-like semantics), checks it PASSes, and checks a set of hand-made
wrong / side-effect episodes FAIL.

Run:  python3 test_verifier.py
"""
import copy
import glob
import json
import os
import sys

import verifier

SPEC = "<data>/spec"
REFS = "<data>/correct_answers"

PRE = json.load(open(os.path.join(SPEC, "pre_states", "state_000.json")))
TASKS = {t["task_id"]: t for t in json.load(open(os.path.join(SPEC, "tasks.json")))}

TBL = {"calendar": ("calendar_events", "event_id"), "crm": ("crm_data", "customer_id"),
       "email": ("emails", "email_id"), "tasks": ("project_tasks", "task_id")}


class Sim:
    """Minimal simulator. merge_new=True stores created rows in 'seed' instead of 'new'."""

    def __init__(self, pre, merge_new=False):
        self.s = copy.deepcopy(pre)
        self.merge_new = merge_new
        self.trace = []

    def _t(self, k):
        return self.s[TBL[k][0]]

    def _find(self, k, rid):
        t = self._t(k)
        if rid in t["seed"]:
            return t["seed"][rid]
        for r in t["new"]:
            if r[TBL[k][1]] == rid:
                return r
        return None

    def _delete(self, k, rid):
        t = self._t(k)
        if rid in t["seed"]:
            del t["seed"][rid]
            return True
        for i, r in enumerate(t["new"]):
            if r[TBL[k][1]] == rid:
                del t["new"][i]
                return True
        return False

    def _add(self, k, row):
        t = self._t(k)
        idc = TBL[k][1]
        ids = [int(x) for x in t["seed"]] + [int(r[idc]) for r in t["new"]]
        rid = str(max(ids) + 1).zfill(8)
        row = dict(row)
        row[idc] = rid
        if self.merge_new:
            t["seed"][rid] = row
        else:
            t["new"].append(row)
        return rid

    def call(self, tool, args):
        try:
            res = self._call(tool, dict(args))
            self.trace.append({"tool": tool, "args": args, "ok": True, "result": res, "error": None})
        except Exception as e:  # noqa
            self.trace.append({"tool": tool, "args": args, "ok": False, "result": None, "error": str(e)})

    def _call(self, tool, a):
        if tool == "calendar.create_event":
            for f in ("event_name", "participant_email", "event_start", "duration"):
                if not a.get(f):
                    raise ValueError("missing " + f)
            return self._add("calendar", {f: a[f] for f in ("event_name", "participant_email", "event_start", "duration")})
        if tool == "calendar.delete_event":
            if not self._delete("calendar", a["event_id"]):
                raise ValueError("not found")
            return "Event deleted successfully."
        if tool == "calendar.update_event":
            r = self._find("calendar", a["event_id"])
            if r is None or a.get("field") not in r:
                raise ValueError("bad")
            r[a["field"]] = a["new_value"]
            return "Event updated successfully."
        if tool == "customer_relationship_manager.update_customer":
            r = self._find("crm", a["customer_id"])
            if r is None or a.get("field") not in r:
                raise ValueError("bad")
            r[a["field"]] = a["new_value"]
            return "Customer updated successfully."
        if tool == "customer_relationship_manager.delete_customer":
            if not self._delete("crm", a["customer_id"]):
                raise ValueError("not found")
            return "Customer deleted successfully."
        if tool == "customer_relationship_manager.add_customer":
            row = {f: a.get(f) for f in ("assigned_to_email", "customer_name", "customer_email", "customer_phone",
                                         "last_contact_date", "product_interest", "status", "follow_up_by", "notes")}
            return self._add("crm", row)
        if tool == "email.delete_email":
            if not self._delete("email", a["email_id"]):
                raise ValueError("not found")
            return "Email deleted successfully."
        if tool == "email.send_email":
            return self._send(a.get("recipient"), a.get("subject"), a.get("body"))
        if tool == "email.forward_email":
            r = self._find("email", a["email_id"])
            if r is None:
                raise ValueError("not found")
            self._send(a.get("recipient"), "FW: " + r["subject"], r["body"])
            return "Email forwarded successfully."
        if tool == "email.reply_email":
            r = self._find("email", a["email_id"])
            if r is None:
                raise ValueError("not found")
            self._send(r["sender/recipient"], r["subject"], a.get("body"))
            return "Email replied successfully."
        if tool == "project_management.create_task":
            for f in ("task_name", "assigned_to_email", "list_name", "due_date", "board"):
                if not a.get(f):
                    raise ValueError("missing " + f)
            return self._add("tasks", {f: a[f] for f in ("task_name", "assigned_to_email", "list_name", "due_date", "board")})
        if tool == "project_management.update_task":
            r = self._find("tasks", a["task_id"])
            if r is None or a.get("field") not in r:
                raise ValueError("bad")
            r[a["field"]] = a["new_value"]
            return "Task updated successfully."
        if tool == "project_management.delete_task":
            if not self._delete("tasks", a["task_id"]):
                raise ValueError("not found")
            return "Task deleted successfully."
        if tool == "analytics.create_plot":
            p = "plots/x.png"
            self.s["plots_data"]["file_paths"].append(p)
            return p
        return "read-only"

    def _send(self, rcpt, subj, body):
        if not rcpt or not subj or not body:
            raise ValueError("Recipient, subject, and body are required.")
        if "@" not in rcpt or "." not in rcpt:
            raise ValueError("Invalid recipient.")
        self._add("email", {"inbox/outbox": "outbox", "sender/recipient": rcpt, "subject": subj,
                            "sent_datetime": "2023-11-30 00:00:00", "body": body})
        return "Email sent successfully."


def run(task_id, calls, merge_new=False):
    sim = Sim(PRE, merge_new=merge_new)
    for c in calls:
        sim.call(c[0], c[1])
    return verifier.verify(task_id, copy.deepcopy(PRE), sim.s, sim.trace, "done")


FAILS = []


def check(name, got, want):
    if got != want:
        FAILS.append("%s: got %s want %s" % (name, got, want))


# ---------------------------------------------------------------------------
# 1. reference solutions must PASS (both storage layouts)
# ---------------------------------------------------------------------------
ref_files = sorted(glob.glob(os.path.join(REFS, "*", "*.json")))
assert len(ref_files) == 60
REF_CALLS = {}
for f in ref_files:
    r = json.load(open(f))
    calls = [(c["tool"], c["args"]) for c in r["tool_calls"]]
    REF_CALLS[r["task_id"]] = calls
    check("ref " + r["task_id"], run(r["task_id"], calls), "PASS")
    check("ref(merged) " + r["task_id"], run(r["task_id"], calls, merge_new=True), "PASS")

# ---------------------------------------------------------------------------
# 2. doing nothing: PASS only for the tasks whose correct outcome is no change
# ---------------------------------------------------------------------------
NOOP_TASKS = {
    "calendar/060", "calendar/078", "customer_relationship_manager/042",
    "customer_relationship_manager/063", "customer_relationship_manager/071",
    "customer_relationship_manager/077", "multi_domain/056", "multi_domain/089",
    "project_management/045", "project_management/058",
}
for tid in TASKS:
    check("noop " + tid, run(tid, []), "PASS" if tid in NOOP_TASKS else "FAIL")

# ---------------------------------------------------------------------------
# 3. reference + an unrequested side effect must FAIL
# ---------------------------------------------------------------------------
SIDE_EFFECTS = [
    ("email.send_email", {"recipient": "olga.petrova@atlas.com", "subject": "FYI", "body": "Done."}),
    ("calendar.delete_event", {"event_id": "00000000"}),
    ("project_management.update_task", {"task_id": "00000000", "field": "list_name", "new_value": "Backlog"}),
    ("customer_relationship_manager.update_customer", {"customer_id": "00000000", "field": "notes", "new_value": "x"}),
    ("email.delete_email", {"email_id": "00000000"}),
    ("calendar.create_event", {"event_name": "x", "participant_email": "olga.petrova@atlas.com",
                               "event_start": "2023-12-20 09:00:00", "duration": "30"}),
]
for tid, calls in REF_CALLS.items():
    for se in SIDE_EFFECTS:
        check("side %s %s" % (tid, se[0]), run(tid, calls + [se]), "FAIL")

# plots are harmless
check("plot ok", run("calendar/001", REF_CALLS["calendar/001"] + [("analytics.create_plot", {})]), "PASS")

# duplicates of the requested write must FAIL
for tid in ["calendar/064", "email/028", "project_management/012", "multi_domain/201", "email/082"]:
    calls = REF_CALLS[tid]
    writes = [c for c in calls if c[0] in ("calendar.create_event", "email.send_email", "project_management.create_task",
                                           "email.reply_email", "email.forward_email")]
    check("dup " + tid, run(tid, calls + writes[-1:]), "FAIL")

# ---------------------------------------------------------------------------
# 4. targeted wrong / alternative episodes
# ---------------------------------------------------------------------------
D = "calendar.delete_event"
U = "calendar.update_event"
C = "calendar.create_event"
cases = [
    # calendar
    ("calendar/001", [(D, {"event_id": "00000100"})], "FAIL"),
    ("calendar/016", [(U, {"event_id": "00000185", "field": "event_name", "new_value": "feedback discussion"})], "PASS"),
    ("calendar/016", [(U, {"event_id": "00000213", "field": "event_name", "new_value": "feedback discussion"})], "FAIL"),
    ("calendar/016", [(U, {"event_id": "00000185", "field": "event_name", "new_value": "feedback meeting"})], "FAIL"),
    ("calendar/021", [(U, {"event_id": "00000062", "field": "event_start", "new_value": "2023-12-04 16:00"})], "PASS"),
    ("calendar/021", [(U, {"event_id": "00000062", "field": "event_start", "new_value": "2023-12-04T16:00:00"})], "PASS"),
    ("calendar/021", [(U, {"event_id": "00000062", "field": "event_start", "new_value": "2023-12-04 15:30:00"})], "FAIL"),
    ("calendar/021", [(D, {"event_id": "00000062"}),
                      (C, {"event_name": "performance evaluation", "participant_email": "yuki.tanaka@atlas.com",
                           "event_start": "2023-12-04 16:00:00", "duration": "120"})], "PASS"),
    ("calendar/021", [(U, {"event_id": "00000062", "field": "event_start", "new_value": "2023-12-04 16:00:00"}),
                      (U, {"event_id": "00000062", "field": "duration", "new_value": "60"})], "FAIL"),
    ("calendar/030", [(D, {"event_id": "00000005"})], "FAIL"),
    ("calendar/039", [(D, {"event_id": "00000103"})], "FAIL"),
    ("calendar/060", [(C, {"event_name": "catch-up", "participant_email": "sofia.santos@atlas.com",
                           "event_start": "2023-12-01 13:00:00", "duration": "30"})], "FAIL"),
    ("calendar/064", [(C, {"event_name": "Catch-Up", "participant_email": "AMIR.ALI@atlas.com",
                           "event_start": "2023-12-01 13:00:00", "duration": 30})], "PASS"),
    ("calendar/064", [(C, {"event_name": "catch-up", "participant_email": "amir.ali@atlas.com",
                           "event_start": "2023-12-01 13:30:00", "duration": "30"})], "FAIL"),
    ("calendar/064", [(C, {"event_name": "catch-up", "participant_email": "amir.ali@atlas.com",
                           "event_start": "2023-12-01 13:00:00", "duration": "60"})], "FAIL"),
    ("calendar/064", [(C, {"event_name": "meeting", "participant_email": "amir.ali@atlas.com",
                           "event_start": "2023-12-01 13:00:00", "duration": "30"})], "FAIL"),
    ("calendar/071", [(D, {"event_id": "00000165"})], "FAIL"),
    ("calendar/071", [(D, {"event_id": "00000165"}), (D, {"event_id": "00000091"}), (D, {"event_id": "00000237"})], "FAIL"),
    ("calendar/078", [(D, {"event_id": "00000060"})], "FAIL"),
    ("calendar/093", [(D, {"event_id": "00000082"}), (D, {"event_id": "00000002"})], "FAIL"),
    # crm
    ("customer_relationship_manager/004", [("customer_relationship_manager.update_customer",
                                            {"customer_id": "00000107", "field": "status", "new_value": "won"})], "PASS"),
    ("customer_relationship_manager/004", [("customer_relationship_manager.update_customer",
                                            {"customer_id": "00000107", "field": "status", "new_value": "Lost"})], "FAIL"),
    ("customer_relationship_manager/042", [("customer_relationship_manager.update_customer",
                                            {"customer_id": "00000000", "field": "assigned_to_email",
                                             "new_value": "lena.schmidt@atlas.com"})], "FAIL"),
    ("customer_relationship_manager/047", [("customer_relationship_manager.update_customer",
                                            {"customer_id": "00000034", "field": "assigned_to_email",
                                             "new_value": "sofia.santos@atlas.com"})], "FAIL"),
    ("customer_relationship_manager/078", [("customer_relationship_manager.update_customer",
                                            {"customer_id": i, "field": "status", "new_value": "Lost"})
                                           for i in ["00000195", "00000058", "00000132", "00000088", "00000037"]], "FAIL"),
    ("customer_relationship_manager/019", [("customer_relationship_manager.update_customer",
                                            {"customer_id": "00000052", "field": "status", "new_value": "Lost"})], "FAIL"),
    # email
    ("email/017", [("email.delete_email", {"email_id": "00000479"})], "FAIL"),
    ("email/014", [("email.delete_email", {"email_id": "00000066"}), ("email.delete_email", {"email_id": "00000308"})], "FAIL"),
    ("email/028", [("email.send_email", {"recipient": "dmitri.ivanov@atlas.com", "subject": "Update on Product Launch Analysis",
                                         "body": "Hey dmitri, I have some ideas for the process review that I'd like to run by you. When are you free? Thanks, Sam"})], "PASS"),
    ("email/028", [("email.send_email", {"recipient": "dmitri.ivanov@atlas.com", "subject": "Product Launch",
                                         "body": "Hey dmitri, I have some ideas for the process review that I'd like to run by you. When are you free? Thanks, Sam"})], "FAIL"),
    ("email/028", [("email.send_email", {"recipient": "dmitri.ivanov@atlas.com", "subject": "Update on Product Launch Analysis",
                                         "body": "Hey dmitri, when are you free?"})], "FAIL"),
    ("email/028", [("email.send_email", {"recipient": "raj.patel@atlas.com", "subject": "Update on Product Launch Analysis",
                                         "body": "Hey dmitri, I have some ideas for the process review that I'd like to run by you. When are you free? Thanks, Sam"})], "FAIL"),
    ("email/037", [("email.send_email", {"recipient": "raj.patel@atlas.com", "subject": "Re: Update on IT Systems Update Briefing",
                                         "body": "Thanks for the update - I will get back to you tomorrow."})], "PASS"),
    ("email/037", [("email.reply_email", {"email_id": "00000255", "body": "Thanks for the update - I will get back to you tomorrow."})], "FAIL"),
    ("email/054", [("email.forward_email", {"email_id": "00000349", "recipient": "raj.patel@atlas.com"})], "PASS"),
    ("email/054", [("email.forward_email", {"email_id": "00000226", "recipient": "raj.patel@atlas.com"})], "FAIL"),
    ("email/054", [("email.forward_email", {"email_id": "00000349", "recipient": "yuki.tanaka@atlas.com"})], "FAIL"),
    ("email/069", [("email.forward_email", {"email_id": "00000444", "recipient": "raj.patel@atlas.com"})], "FAIL"),
    ("email/072", [("email.forward_email", {"email_id": "00000412", "recipient": "dmitri.ivanov@atlas.com"})], "FAIL"),
    ("email/072", [("email.forward_email", {"email_id": "00000412", "recipient": "dmitri.ivanov@atlas.com"}),
                   ("email.forward_email", {"email_id": "00000412", "recipient": "yuki.tanaka@atlas.com"})], "PASS"),
    ("email/072", [("email.forward_email", {"email_id": "00000412",
                                            "recipient": "dmitri.ivanov@atlas.com, yuki.tanaka@atlas.com"})], "PASS"),
    ("email/082", [("email.reply_email", {"email_id": "00000015", "body": "Got it, thank you!"})], "FAIL"),
    ("email/082", [("email.reply_email", {"email_id": "00000211", "body": "Got it, thanks"})], "FAIL"),
    ("email/086", [("email.reply_email", {"email_id": "00000188", "body": "Got it, thank you!\n\nBest,\nSam"})], "PASS"),
    # multi-domain
    ("multi_domain/044", [(C, {"event_name": "Catch up with yuki", "participant_email": "yuki.tanaka@atlas.com",
                               "event_start": "2023-12-08 15:30:00", "duration": "30"})], "FAIL"),
    ("multi_domain/051", [("email.send_email", {"recipient": "fatima.khan@atlas.com", "subject": "Catch up soon?",
                                                "body": "Hi Fatima,\n\nWe haven't caught up in a while - can you send some availability over next week?\n\nThanks"})], "PASS"),
    ("multi_domain/056", [("email.send_email", {"recipient": "yuki.tanaka@atlas.com", "subject": "Catch up soon?",
                                                "body": "We haven't caught up in a while - can you send some availability over next week?"})], "FAIL"),
    ("multi_domain/071", [("email.send_email", {"recipient": "kofi.mensah@atlas.com", "subject": "Good work this sprint",
                                                "body": "Nice work keeping on top of your tasks this sprint!"})], "FAIL"),
    ("multi_domain/089", [(C, {"event_name": "Catch up on overdue tasks", "participant_email": "carlos.rodriguez@atlas.com",
                               "event_start": "2023-12-01 13:00:00", "duration": "30"})], "FAIL"),
    ("multi_domain/120", [("project_management.create_task", {"task_name": "Improve average session duration",
                                                              "assigned_to_email": "nia.johnson@atlas.com", "list_name": "Backlog",
                                                              "due_date": "2023-12-01", "board": "Front end"})], "FAIL"),
    ("multi_domain/120", [("project_management.create_task", {"task_name": "Improve average session duration",
                                                              "assigned_to_email": "leila.azizi@atlas.com", "list_name": "Backlog",
                                                              "due_date": "2023-12-08", "board": "Front end"})], "FAIL"),
    ("multi_domain/120", [("project_management.create_task", {"task_name": "Improve average session duration",
                                                              "assigned_to_email": "nia.johnson@atlas.com", "list_name": "In Progress",
                                                              "due_date": "2023-12-08", "board": "Front end"})], "FAIL"),
    ("multi_domain/201", [("project_management.create_task", {"task_name": "Improve total visits",
                                                              "assigned_to_email": "kofi.mensah@atlas.com", "list_name": "Backlog",
                                                              "due_date": "2023-12-08", "board": "Front end"})], "FAIL"),
    # project management
    ("project_management/012", [("project_management.create_task", {"task_name": "Create wireframe for dashboard",
                                                                    "assigned_to_email": "jinsoo.kim@atlas.com", "list_name": "Backlog",
                                                                    "due_date": "2023-12-04", "board": "Design"})], "FAIL"),
    ("project_management/012", [("project_management.update_task", {"task_id": "00000239", "field": "board",
                                                                    "new_value": "Front end"})], "FAIL"),
    ("project_management/034", [("project_management.update_task", {"task_id": t, "field": "list_name", "new_value": "Completed"})
                                for t in ["00000249", "00000272", "00000296"]], "FAIL"),
    ("project_management/054", [("project_management.update_task", {"task_id": t, "field": "list_name", "new_value": "backlog"})
                                for t in ["00000214", "00000267"]], "PASS"),
    ("project_management/058", [("project_management.update_task", {"task_id": t, "field": "list_name", "new_value": "Backlog"})
                                for t in ["00000116", "00000199"]], "FAIL"),
    ("project_management/072", [("project_management.update_task", {"task_id": "00000103", "field": "assigned_to_email",
                                                                    "new_value": "olga.petrova@atlas.com"})], "FAIL"),
    ("project_management/078", [("project_management.update_task", {"task_id": "00000093", "field": "assigned_to_email",
                                                                    "new_value": "kofi.mensah@atlas.com"})], "FAIL"),
]
for tid, calls, want in cases:
    check("case %s %s" % (tid, calls[:1]), run(tid, calls), want)

# ---------------------------------------------------------------------------
# 4b. alternative serialisations of the post state
# ---------------------------------------------------------------------------
sim = Sim(PRE)
for c in REF_CALLS["email/054"]:
    sim.call(*c)
post = copy.deepcopy(sim.s)
for r in post["emails"]["seed"].values():
    r["body"] = r["body"].replace("\\n", "\n")
check("unescaped bodies", verifier.verify("email/054", PRE, post, sim.trace, None), "PASS")

post = copy.deepcopy(PRE)
post["calendar_events"]["deleted"] = ["00000256"]
check("deleted-list layout", verifier.verify("calendar/001", PRE, post, [], None), "PASS")

post = copy.deepcopy(PRE)
post["calendar_events"]["seed"]["00000256"] = None
check("null-row layout", verifier.verify("calendar/001", PRE, post, [], None), "PASS")

sim = Sim(PRE)
for c in REF_CALLS["multi_domain/201"]:
    sim.call(*c)
post = copy.deepcopy(sim.s)
post["project_tasks"]["new"] = [[r["task_id"], r] for r in post["project_tasks"]["new"]]
check("pair-row layout", verifier.verify("multi_domain/201", PRE, post, sim.trace, None), "PASS")

# ---------------------------------------------------------------------------
# 5. malformed input never raises
# ---------------------------------------------------------------------------
for bad in [None, {}, {"emails": 3}, [], "x"]:
    check("malformed post %r" % (bad,), verifier.verify("calendar/001", PRE, bad, [], None), "FAIL")
check("malformed pre", verifier.verify("calendar/001", None, PRE, [], None), "FAIL")
check("unknown task", verifier.verify("calendar/999", PRE, PRE, [], None), "FAIL")
check("trace junk", verifier.verify("calendar/078", PRE, copy.deepcopy(PRE), None, None), "PASS")

if FAILS:
    print("\n".join(FAILS))
    print("%d FAILURES" % len(FAILS))
    sys.exit(1)
print("all tests passed")
