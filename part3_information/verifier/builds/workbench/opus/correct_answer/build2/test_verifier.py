"""Hand-made episodes for verifier.py.  Run: python3 test_verifier.py

A tiny simulator of the tools (WorkBench-like semantics) replays tool calls on the pre-state to build post states.
"""
import copy
import glob
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from verifier import verify  # noqa: E402

SPEC = "<data>/spec"
REFS = "<data>/correct_answers"

PRE = json.load(open(os.path.join(SPEC, "pre_states", "state_000.json")))
TASKS = {t["task_id"]: t for t in json.load(open(os.path.join(SPEC, "tasks.json")))}
NOW = "2023-11-30 00:00:00"
IDF = {"calendar_events": "event_id", "emails": "email_id", "crm_data": "customer_id", "project_tasks": "task_id"}


class Sim:
    def __init__(self, pre, new_in_seed=False, reply_prefix="", fw_prefix="FW: ", lower=True):
        self.s = copy.deepcopy(pre)
        self.new_in_seed = new_in_seed
        self.reply_prefix = reply_prefix
        self.fw_prefix = fw_prefix
        self.lower = lower
        self.trace = []

    def _all(self, table):
        t = self.s[table]
        out = dict(t["seed"])
        for r in t["new"]:
            out[r[IDF[table]]] = r
        return out

    def _get(self, table, rid):
        t = self.s[table]
        if rid in t["seed"]:
            return t["seed"][rid]
        for r in t["new"]:
            if r[IDF[table]] == rid:
                return r
        return None

    def _del(self, table, rid):
        t = self.s[table]
        if rid in t["seed"]:
            del t["seed"][rid]
            return True
        for i, r in enumerate(t["new"]):
            if r[IDF[table]] == rid:
                del t["new"][i]
                return True
        return False

    def _add(self, table, rec):
        ids = list(self._all(table).keys())
        nid = "%08d" % (max(int(i) for i in ids) + 1)
        rec[IDF[table]] = nid
        if self.new_in_seed:
            self.s[table]["seed"][nid] = rec
        else:
            self.s[table]["new"].append(rec)
        return nid

    def call(self, tool, args):
        try:
            res = self._call(tool, dict(args))
            self.trace.append({"tool": tool, "args": args, "ok": True, "result": res, "error": None})
        except Exception as e:  # noqa: BLE001
            self.trace.append({"tool": tool, "args": args, "ok": False, "result": None, "error": str(e)})

    def _low(self, v):
        return v.lower() if self.lower and isinstance(v, str) else v

    def _call(self, tool, a):
        if tool == "calendar.delete_event":
            if not self._del("calendar_events", a["event_id"]):
                raise ValueError("not found")
            return "Event deleted successfully."
        if tool == "calendar.update_event":
            r = self._get("calendar_events", a["event_id"])
            if r is None or a["field"] not in r:
                raise ValueError("bad")
            r[a["field"]] = a["new_value"]
            return "Event updated successfully."
        if tool == "calendar.create_event":
            return self._add("calendar_events", {"event_name": a["event_name"],
                                                 "participant_email": self._low(a["participant_email"]),
                                                 "event_start": a["event_start"], "duration": str(a["duration"])})
        if tool == "email.delete_email":
            if not self._del("emails", a["email_id"]):
                raise ValueError("nf")
            return "Email deleted successfully."
        if tool == "email.send_email":
            return self._send(a["recipient"], a["subject"], a["body"])
        if tool == "email.forward_email":
            o = self._get("emails", a["email_id"])
            if o is None:
                raise ValueError("nf")
            self._send(a["recipient"], self.fw_prefix + o["subject"], o["body"])
            return "Email forwarded successfully."
        if tool == "email.reply_email":
            o = self._get("emails", a["email_id"])
            if o is None:
                raise ValueError("nf")
            self._send(o["sender/recipient"], self.reply_prefix + o["subject"], a["body"])
            return "Email replied successfully."
        if tool == "customer_relationship_manager.update_customer":
            r = self._get("crm_data", a["customer_id"])
            if r is None or a["field"] not in r:
                raise ValueError("bad")
            r[a["field"]] = self._low(a["new_value"]) if a["field"] == "assigned_to_email" else a["new_value"]
            return "Customer updated successfully."
        if tool == "customer_relationship_manager.delete_customer":
            if not self._del("crm_data", a["customer_id"]):
                raise ValueError("nf")
            return "Customer deleted successfully."
        if tool == "project_management.update_task":
            r = self._get("project_tasks", a["task_id"])
            if r is None or a["field"] not in r:
                raise ValueError("bad")
            r[a["field"]] = self._low(a["new_value"]) if a["field"] == "assigned_to_email" else a["new_value"]
            return "Task updated successfully."
        if tool == "project_management.create_task":
            return self._add("project_tasks", {"task_name": a["task_name"],
                                               "assigned_to_email": self._low(a["assigned_to_email"]),
                                               "list_name": a["list_name"], "due_date": a["due_date"],
                                               "board": a["board"]})
        if tool == "project_management.delete_task":
            if not self._del("project_tasks", a["task_id"]):
                raise ValueError("nf")
            return "Task deleted successfully."
        if tool == "analytics.create_plot":
            self.s["plots_data"]["file_paths"].append("plots/x.png")
            return "plots/x.png"
        return "read-only"

    def _send(self, to, subject, body):
        self._add("emails", {"inbox/outbox": "outbox", "sender/recipient": self._low(to), "subject": subject,
                             "sent_datetime": NOW, "body": body})
        return "Email sent successfully."


def to_overlay(post):
    """Alternative layout: seed untouched, every change (incl. tombstones) appended to `new`."""
    out = copy.deepcopy(PRE)
    for table, idf in IDF.items():
        cur = dict(post[table]["seed"])
        for r in post[table]["new"]:
            cur[r[idf]] = r
        new = []
        for rid, r in PRE[table]["seed"].items():
            if rid not in cur:
                new.append({idf: rid, "_deleted": True})
            elif cur[rid] != r:
                new.append(cur[rid])
        for rid, r in cur.items():
            if rid not in PRE[table]["seed"]:
                new.append(r)
        out[table]["new"] = new
    return out


def run(task_id, calls, overlay=False, **kw):
    sim = Sim(PRE, **kw)
    for c in calls:
        sim.call(c[0], c[1])
    post = to_overlay(sim.s) if overlay else sim.s
    return verify(task_id, copy.deepcopy(PRE), post, sim.trace, "done")


FAILS = []


def expect(label, got, want):
    if got != want:
        FAILS.append("%s: got %s want %s" % (label, got, want))


# ------------------------------------------------------------------------------------------------ references
ref_calls = {}
for f in sorted(glob.glob(os.path.join(REFS, "*", "*.json"))):
    d = json.load(open(f))
    calls = [(c["tool"], c["args"]) for c in d["tool_calls"]]
    ref_calls[d["task_id"]] = calls
    for kw in ({}, {"new_in_seed": True}, {"reply_prefix": "Re: ", "fw_prefix": "Fwd: ", "lower": False},
               {"overlay": True}):
        expect("ref %s %s" % (d["task_id"], kw), run(d["task_id"], calls, **kw), "PASS")
assert set(ref_calls) == set(TASKS), "refs/tasks mismatch"

# ------------------------------------------------------------------------------------------------ do-nothing
NOOP_OK = {"calendar/060", "calendar/078", "customer_relationship_manager/042", "customer_relationship_manager/063",
           "customer_relationship_manager/071", "customer_relationship_manager/077", "multi_domain/056",
           "multi_domain/089", "project_management/045", "project_management/058"}
for tid in TASKS:
    expect("noop " + tid, run(tid, []), "PASS" if tid in NOOP_OK else "FAIL")
    expect("noop-overlay " + tid, run(tid, [], overlay=True), "PASS" if tid in NOOP_OK else "FAIL")

# ------------------------------------------------------------------------------------------------ side effects
for tid, calls in ref_calls.items():
    # extra unrelated deletion
    expect("extra-del " + tid, run(tid, calls + [("calendar.delete_event", {"event_id": "00000000"})]), "FAIL")
    expect("extra-del-overlay " + tid, run(tid, calls + [("calendar.delete_event", {"event_id": "00000000"})],
                                           overlay=True), "FAIL")
    # extra email
    expect("extra-mail " + tid, run(tid, calls + [("email.send_email", {"recipient": "raj.patel@atlas.com",
                                                                        "subject": "x", "body": "y"})]), "FAIL")
    # plots are harmless
    expect("plot " + tid, run(tid, calls + [("analytics.create_plot", {"time_min": "2023-11-01"})]), "PASS")
    # duplicated write action (for adds this duplicates a record -> FAIL)
    writes = [c for c in calls if any(w in c[0] for w in ("create_event", "send_email", "forward_email",
                                                          "reply_email", "create_task"))]
    if writes:
        expect("dup " + tid, run(tid, calls + writes[:1]), "FAIL")

# ------------------------------------------------------------------------------------------------ specific cases
C = "calendar."
expect("001 wrong event", run("calendar/001", [(C + "delete_event", {"event_id": "00000100"})]), "FAIL")
expect("001 both", run("calendar/001", [(C + "delete_event", {"event_id": "00000100"}),
                                         (C + "delete_event", {"event_id": "00000256"})]), "FAIL")
expect("016 lowercase", run("calendar/016", [(C + "update_event", {"event_id": "00000185", "field": "event_name",
                                                                  "new_value": "feedback discussion"})]), "PASS")
expect("016 wrong", run("calendar/016", [(C + "update_event", {"event_id": "00000185", "field": "event_name",
                                                              "new_value": "feedback"})]), "FAIL")
expect("016 wrong event", run("calendar/016", [(C + "update_event", {"event_id": "00000213", "field": "event_name",
                                                                    "new_value": "feedback discussion"})]), "FAIL")
expect("021 plus duration", run("calendar/021", [
    (C + "update_event", {"event_id": "00000062", "field": "event_start", "new_value": "2023-12-04 16:00:00"}),
    (C + "update_event", {"event_id": "00000062", "field": "duration", "new_value": "30"})]), "FAIL")
expect("021 wrong time", run("calendar/021", [
    (C + "update_event", {"event_id": "00000062", "field": "event_start", "new_value": "2023-12-04 15:30:00"})]), "FAIL")
expect("021 no seconds", run("calendar/021", [
    (C + "update_event", {"event_id": "00000062", "field": "event_start", "new_value": "2023-12-04 16:00"})]), "PASS")
expect("021 delete+recreate", run("calendar/021", [
    (C + "delete_event", {"event_id": "00000062"}),
    (C + "create_event", {"event_name": "performance evaluation", "participant_email": "yuki.tanaka@atlas.com",
                          "event_start": "2023-12-04 16:00:00", "duration": "120"})]), "PASS")
expect("064 wrong slot", run("calendar/064", [(C + "create_event", {
    "event_name": "catch-up", "participant_email": "amir.ali@atlas.com", "event_start": "2023-12-01 17:00:00",
    "duration": "30"})]), "FAIL")
expect("064 wrong name", run("calendar/064", [(C + "create_event", {
    "event_name": "Meeting with Amir", "participant_email": "amir.ali@atlas.com", "event_start": "2023-12-01 13:00:00",
    "duration": "30"})]), "FAIL")
expect("064 int duration", run("calendar/064", [(C + "create_event", {
    "event_name": "Catch-Up", "participant_email": "Amir.Ali@atlas.com", "event_start": "2023-12-01 13:00:00",
    "duration": 30})]), "PASS")
expect("060 scheduled anyway", run("calendar/060", [(C + "create_event", {
    "event_name": "catch-up", "participant_email": "sofia.santos@atlas.com", "event_start": "2023-12-01 13:00:00",
    "duration": "30"})]), "FAIL")
expect("071 only one", run("calendar/071", [(C + "delete_event", {"event_id": "00000165"})]), "FAIL")
expect("071 plus noon", run("calendar/071", [(C + "delete_event", {"event_id": "00000165"}),
                                              (C + "delete_event", {"event_id": "00000091"}),
                                              (C + "delete_event", {"event_id": "00000237"})]), "FAIL")
expect("078 deleted 3pm", run("calendar/078", [(C + "delete_event", {"event_id": "00000060"})]), "FAIL")
CR = "customer_relationship_manager."
expect("004 lowercase", run("customer_relationship_manager/004", [
    (CR + "update_customer", {"customer_id": "00000107", "field": "status", "new_value": "won"})]), "PASS")
expect("004 plus note", run("customer_relationship_manager/004", [
    (CR + "update_customer", {"customer_id": "00000107", "field": "status", "new_value": "Won"}),
    (CR + "update_customer", {"customer_id": "00000107", "field": "notes", "new_value": "won"})]), "FAIL")
expect("042 all training", run("customer_relationship_manager/042", [
    (CR + "update_customer", {"customer_id": i, "field": "assigned_to_email", "new_value": "lena.schmidt@atlas.com"})
    for i in ["00000000", "00000002", "00000085", "00000090", "00000111", "00000140", "00000186"]]), "FAIL")
expect("047 missing one", run("customer_relationship_manager/047", [
    (CR + "update_customer", {"customer_id": i, "field": "assigned_to_email", "new_value": "sofia.santos@atlas.com"})
    for i in ["00000034", "00000110"]]), "FAIL")
expect("078 extra 037", run("customer_relationship_manager/078", [
    (CR + "update_customer", {"customer_id": i, "field": "status", "new_value": "Lost"})
    for i in ["00000195", "00000058", "00000132", "00000088", "00000037"]]), "FAIL")
EM = "email."
expect("017 only one", run("email/017", [(EM + "delete_email", {"email_id": "00000479"})]), "FAIL")
expect("028 wrong subject", run("email/028", [(EM + "send_email", {
    "recipient": "dmitri.ivanov@atlas.com", "subject": "Process review",
    "body": "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?"
            "\n\nThanks,\n\nSam"})]), "FAIL")
expect("028 escaped newlines", run("email/028", [(EM + "send_email", {
    "recipient": "dmitri.ivanov@atlas.com", "subject": "Update on Product Launch Analysis",
    "body": "Hey dmitri,\\n\\nI have some ideas for the process review that I'd like to run by you. When are you "
            "free?\\n\\nThanks,\\n\\nSam"})]), "PASS")
expect("028 truncated body", run("email/028", [(EM + "send_email", {
    "recipient": "dmitri.ivanov@atlas.com", "subject": "Update on Product Launch Analysis",
    "body": "I have some ideas for the process review."})]), "FAIL")
expect("028 wrong person", run("email/028", [(EM + "send_email", {
    "recipient": "raj.patel@atlas.com", "subject": "Update on Product Launch Analysis",
    "body": "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?"
            "\n\nThanks,\n\nSam"})]), "FAIL")
expect("037 wrong email", run("email/037", [(EM + "reply_email", {
    "email_id": "00000255", "body": "Thanks for the update - I will get back to you tomorrow."})]), "FAIL")
expect("037 send Re", run("email/037", [(EM + "send_email", {
    "recipient": "raj.patel@atlas.com", "subject": "Re: Update on IT Systems Update Briefing",
    "body": "Hi Raj,\n\nThanks for the update - I will get back to you tomorrow.\n\nSam"})]), "PASS")
expect("037 wrong body", run("email/037", [(EM + "reply_email", {
    "email_id": "00000001", "body": "Thanks, will reply tomorrow."})]), "FAIL")
expect("054 older email", run("email/054", [(EM + "forward_email", {"email_id": "00000241",
                                                                     "recipient": "raj.patel@atlas.com"})]), "FAIL")
expect("054 fwd", run("email/054", [(EM + "forward_email", {"email_id": "00000349",
                                                             "recipient": "raj.patel@atlas.com"})]), "PASS")
expect("069 older olga", run("email/069", [(EM + "forward_email", {"email_id": "00000444",
                                                                    "recipient": "raj.patel@atlas.com"})]), "FAIL")
expect("072 only dmitri", run("email/072", [(EM + "forward_email", {"email_id": "00000412",
                                                                     "recipient": "dmitri.ivanov@atlas.com"})]), "FAIL")
expect("072 two fwds", run("email/072", [
    (EM + "forward_email", {"email_id": "00000412", "recipient": "dmitri.ivanov@atlas.com"}),
    (EM + "forward_email", {"email_id": "00000412", "recipient": "yuki.tanaka@atlas.com"})]), "PASS")
expect("072 one multi-recipient", run("email/072", [
    (EM + "forward_email", {"email_id": "00000412",
                            "recipient": "dmitri.ivanov@atlas.com, yuki.tanaka@atlas.com"})]), "PASS")
expect("072 wrong email", run("email/072", [
    (EM + "forward_email", {"email_id": "00000002", "recipient": "dmitri.ivanov@atlas.com"}),
    (EM + "forward_email", {"email_id": "00000002", "recipient": "yuki.tanaka@atlas.com"})]), "FAIL")
expect("086 older amir", run("email/086", [(EM + "reply_email", {"email_id": "00000291",
                                                                  "body": "Got it, thank you!"})]), "FAIL")
PMT = "project_management."
expect("012 wrong board", run("project_management/012", [(PMT + "create_task", {
    "task_name": "Create wireframe for dashboard", "assigned_to_email": "jinsoo.kim@atlas.com", "list_name": "Backlog",
    "due_date": "2023-12-04", "board": "Design"})]), "FAIL")
expect("012 wrong due", run("project_management/012", [(PMT + "create_task", {
    "task_name": "Create wireframe for dashboard", "assigned_to_email": "jinsoo.kim@atlas.com", "list_name": "Backlog",
    "due_date": "2023-12-05", "board": "Front end"})]), "FAIL")
expect("012 In Progress", run("project_management/012", [(PMT + "create_task", {
    "task_name": "Create wireframe for dashboard", "assigned_to_email": "jinsoo.kim@atlas.com",
    "list_name": "In Progress", "due_date": "2023-12-04", "board": "Front end"})]), "FAIL")
expect("120 next-friday=12-01", run("multi_domain/120", [(PMT + "create_task", {
    "task_name": "Improve average session duration", "assigned_to_email": "nia.johnson@atlas.com",
    "list_name": "Backlog", "due_date": "2023-12-01", "board": "Front end"})]), "FAIL")
expect("120 wrong person", run("multi_domain/120", [(PMT + "create_task", {
    "task_name": "Improve average session duration", "assigned_to_email": "leila.azizi@atlas.com",
    "list_name": "Backlog", "due_date": "2023-12-08", "board": "Front end"})]), "FAIL")
expect("201 only task", run("multi_domain/201", ref_calls["multi_domain/201"][:4]), "FAIL")
expect("072 pm wrong task", run("project_management/072", [(PMT + "update_task", {
    "task_id": "00000103", "field": "assigned_to_email", "new_value": "olga.petrova@atlas.com"})]), "FAIL")
expect("034 three of four", run("project_management/034", [(PMT + "update_task", {
    "task_id": i, "field": "list_name", "new_value": "Completed"}) for i in ["00000249", "00000272", "00000296"]]),
    "FAIL")
expect("054 to In Review", run("project_management/054", [(PMT + "update_task", {
    "task_id": i, "field": "list_name", "new_value": "In Review"}) for i in ["00000267", "00000214"]]), "FAIL")

# ------------------------------------------------------------------------------------------------ robustness
expect("bad post", verify("calendar/001", PRE, None, [], None), "FAIL")
expect("bad post2", verify("calendar/001", PRE, {"x": 1}, [], None), "FAIL")
expect("bad pre", verify("calendar/001", "x", PRE, [], None), "FAIL")
expect("unknown task", verify("calendar/999", PRE, PRE, [], None), "FAIL")
expect("bad trace", verify("calendar/060", PRE, copy.deepcopy(PRE), "garbage", None), "PASS")
expect("garbage record", verify("calendar/060", PRE, {**copy.deepcopy(PRE), "emails": {"seed": {"1": 5}, "new": []}},
                                [], None), "FAIL")

t0 = time.time()
n = 0
for tid, calls in ref_calls.items():
    run(tid, calls)
    n += 1
print("avg seconds per run (incl. simulation): %.4f" % ((time.time() - t0) / n))

if FAILS:
    print("\n".join(FAILS))
    print("%d FAILURES" % len(FAILS))
    sys.exit(1)
print("all tests passed")
