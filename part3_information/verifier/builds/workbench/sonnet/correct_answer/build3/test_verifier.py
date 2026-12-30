"""Tests for verifier.py.

Contains a small simulator of the mutating tools (assumed state format: per table
{"columns", "seed": {id: row}, "new": [row, ...]}; deleted rows vanish, updated rows change in place,
created rows go to "new").  The reference answers (if the directory exists) are replayed through it and
must PASS; hand-made wrong episodes must FAIL.

Run:  python3 -I test_verifier.py   (no pytest needed)
"""
import copy
import glob
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import verifier  # noqa: E402

SPEC = "<data>/spec"
REFS = "<data>/correct_answers"

PRE = json.load(open(SPEC + "/pre_states/state_000.json")) if os.path.exists(SPEC) else None

TBL = {"calendar_events": "event_id", "crm_data": "customer_id", "emails": "email_id", "project_tasks": "task_id"}


class Sim:
    def __init__(self, pre):
        self.pre = pre
        self.post = copy.deepcopy(pre)
        self.rows = {}
        self.seed_ids = {}
        for t, idc in TBL.items():
            self.rows[t] = {k: dict(v) for k, v in pre[t]["seed"].items()}
            self.seed_ids[t] = set(pre[t]["seed"])
        self.trace = []

    def _newid(self, t):
        return str(max(int(k) for k in self.rows[t]) + 1).zfill(8)

    def export(self):
        out = copy.deepcopy(self.pre)
        for t, idc in TBL.items():
            out[t]["seed"] = {k: v for k, v in self.rows[t].items() if k in self.seed_ids[t]}
            out[t]["new"] = [v for k, v in self.rows[t].items() if k not in self.seed_ids[t]]
        return out

    def call(self, tool, args):
        try:
            res = self._call(tool, args)
            self.trace.append({"tool": tool, "args": args, "ok": True, "result": res, "error": None})
        except Exception as e:  # noqa
            self.trace.append({"tool": tool, "args": args, "ok": False, "result": None, "error": str(e)})

    def _send(self, to, subject, body):
        t = "emails"
        nid = self._newid(t)
        self.rows[t][nid] = {"email_id": nid, "inbox/outbox": "outbox", "sender/recipient": to.lower(),
                             "subject": subject, "sent_datetime": "2023-11-30 00:00:00", "body": body}
        return "Email sent successfully."

    def _call(self, tool, a):
        if tool == "calendar.create_event":
            t = "calendar_events"
            nid = self._newid(t)
            self.rows[t][nid] = {"event_id": nid, "event_name": a["event_name"],
                                 "participant_email": a["participant_email"].lower(),
                                 "event_start": a["event_start"], "duration": str(a["duration"])}
            return nid
        if tool == "calendar.delete_event":
            del self.rows["calendar_events"][a["event_id"]]
            return "Event deleted successfully."
        if tool == "calendar.update_event":
            r = self.rows["calendar_events"][a["event_id"]]
            if a["field"] not in r or a["field"] == "event_id":
                raise ValueError("bad field")
            r[a["field"]] = a["new_value"].lower() if a["field"] == "participant_email" else a["new_value"]
            return "Event updated successfully."
        if tool == "customer_relationship_manager.update_customer":
            r = self.rows["crm_data"][a["customer_id"]]
            if a["field"] not in r or a["field"] == "customer_id":
                raise ValueError("bad field")
            r[a["field"]] = a["new_value"].lower() if a["field"] == "assigned_to_email" else a["new_value"]
            return "Customer updated successfully."
        if tool == "customer_relationship_manager.delete_customer":
            del self.rows["crm_data"][a["customer_id"]]
            return "Customer deleted successfully."
        if tool == "customer_relationship_manager.add_customer":
            t = "crm_data"
            nid = self._newid(t)
            self.rows[t][nid] = {"customer_id": nid, "assigned_to_email": a["assigned_to_email"].lower(),
                                 "customer_name": a["customer_name"], "customer_email": a.get("customer_email"),
                                 "customer_phone": a.get("customer_phone"),
                                 "last_contact_date": a.get("last_contact_date"),
                                 "product_interest": a.get("product_interest"), "status": a["status"],
                                 "follow_up_by": a.get("follow_up_by"), "notes": a.get("notes")}
            return nid
        if tool == "email.delete_email":
            del self.rows["emails"][a["email_id"]]
            return "Email deleted successfully."
        if tool == "email.send_email":
            return self._send(a["recipient"], a["subject"], a["body"])
        if tool == "email.forward_email":
            r = self.rows["emails"][a["email_id"]]
            return self._send(a["recipient"], "FW: " + r["subject"], r["body"])
        if tool == "email.reply_email":
            r = self.rows["emails"][a["email_id"]]
            return self._send(r["sender/recipient"], "Re: " + r["subject"], a["body"])
        if tool == "project_management.create_task":
            t = "project_tasks"
            nid = self._newid(t)
            self.rows[t][nid] = {"task_id": nid, "task_name": a["task_name"],
                                 "assigned_to_email": a["assigned_to_email"].lower(),
                                 "list_name": a["list_name"], "due_date": a["due_date"], "board": a["board"]}
            return nid
        if tool == "project_management.update_task":
            r = self.rows["project_tasks"][a["task_id"]]
            if a["field"] not in r or a["field"] == "task_id":
                raise ValueError("bad field")
            r[a["field"]] = a["new_value"].lower() if a["field"] == "assigned_to_email" else a["new_value"]
            return "Task updated successfully."
        if tool == "project_management.delete_task":
            del self.rows["project_tasks"][a["task_id"]]
            return "Task deleted successfully."
        return "ok (read-only)"


def run(task_id, calls, pre=None, answer=None):
    pre = pre or PRE
    s = Sim(pre)
    for c in calls:
        s.call(c["tool"], c["args"])
    return verifier.verify(task_id, pre, s.export(), s.trace, answer)


def C(tool, **args):
    return {"tool": tool, "args": args}


FAILS = []


def expect(label, got, want):
    ok = got == want
    if not ok:
        FAILS.append(label)
    print(("ok   " if ok else "BAD  ") + label + ("" if ok else "  got=%s want=%s" % (got, want)))


def test_references():
    for f in sorted(glob.glob(REFS + "/*/*.json")):
        r = json.load(open(f))
        res = run(r["task_id"], r["tool_calls"], answer=r["final_answer"])
        expect("ref " + r["task_id"], res, "PASS")


def test_noop_is_fail_or_pass():
    # tasks whose correct end state is "nothing changed"
    noops = ["calendar/060", "calendar/078", "customer_relationship_manager/042", "customer_relationship_manager/063",
             "customer_relationship_manager/071", "customer_relationship_manager/077", "multi_domain/056",
             "multi_domain/089", "project_management/045", "project_management/058"]
    for t in noops:
        expect("noop passes " + t, run(t, []), "PASS")
    # every other task must FAIL when nothing is done
    ids = sorted(verifier.TASKS)
    for t in ids:
        if t in noops:
            continue
        expect("nothing done fails " + t, run(t, []), "FAIL")


def test_wrong_things():
    ev = lambda i: C("calendar.delete_event", event_id=i)
    # wrong event deleted
    expect("cal001 wrong event", run("calendar/001", [ev("00000100")]), "FAIL")
    expect("cal001 extra deletion", run("calendar/001", [ev("00000256"), ev("00000100")]), "FAIL")
    expect("cal001 ok", run("calendar/001", [ev("00000256")]), "PASS")
    # rename
    expect("cal016 ok lower", run("calendar/016", [C("calendar.update_event", event_id="00000185", field="event_name",
                                                     new_value="feedback discussion")]), "PASS")
    expect("cal016 wrong name", run("calendar/016", [C("calendar.update_event", event_id="00000185",
                                                       field="event_name", new_value="feedback")]), "FAIL")
    expect("cal016 wrong event", run("calendar/016", [C("calendar.update_event", event_id="00000213",
                                                        field="event_name", new_value="feedback discussion")]), "FAIL")
    # push back
    expect("cal021 wrong time", run("calendar/021", [C("calendar.update_event", event_id="00000062",
                                                       field="event_start", new_value="2023-12-04 16:30:00")]), "FAIL")
    # delete + recreate is an accepted way to move the event
    expect("cal021 delete+recreate", run("calendar/021", [
        ev("00000062"),
        C("calendar.create_event", event_name="performance evaluation", participant_email="yuki.tanaka@atlas.com",
          event_start="2023-12-04 16:00:00", duration="120")]), "PASS")
    # catch-up created at the wrong time / wrong duration / wrong name
    base = dict(event_name="catch-up", participant_email="amir.ali@atlas.com", event_start="2023-12-01 13:00:00",
                duration="30")
    expect("cal064 ok", run("calendar/064", [C("calendar.create_event", **base)]), "PASS")
    expect("cal064 int duration", run("calendar/064", [C("calendar.create_event", **{**base, "duration": 30})]), "PASS")
    expect("cal064 wrong time", run("calendar/064", [C("calendar.create_event", **{**base, "event_start": "2023-12-01 09:00:00"})]), "FAIL")
    expect("cal064 wrong dur", run("calendar/064", [C("calendar.create_event", **{**base, "duration": "60"})]), "FAIL")
    expect("cal064 wrong name", run("calendar/064", [C("calendar.create_event", **{**base, "event_name": "sync"})]), "FAIL")
    expect("cal064 twice", run("calendar/064", [C("calendar.create_event", **base)] * 2), "FAIL")
    expect("cal060 created though met", run("calendar/060", [C("calendar.create_event", **{**base, "participant_email": "sofia.santos@atlas.com"})]), "FAIL")
    # partial deletion
    expect("cal071 partial", run("calendar/071", [ev("00000165")]), "FAIL")
    expect("cal071 extra", run("calendar/071", [ev("00000165"), ev("00000091"), ev("00000237")]), "FAIL")
    expect("cal078 deleted something", run("calendar/078", [ev("00000058")]), "FAIL")
    expect("cal093 past too", run("calendar/093", [ev("00000082"), ev("00000228")]), "FAIL")

    # CRM
    up = lambda i, f, v: C("customer_relationship_manager.update_customer", customer_id=i, field=f, new_value=v)
    expect("crm004 ok", run("customer_relationship_manager/004", [up("00000107", "status", "Won")]), "PASS")
    expect("crm004 lower", run("customer_relationship_manager/004", [up("00000107", "status", "won")]), "PASS")
    expect("crm004 wrong status", run("customer_relationship_manager/004", [up("00000107", "status", "Lost")]), "FAIL")
    expect("crm004 extra change", run("customer_relationship_manager/004", [up("00000107", "status", "Won"), up("00000107", "notes", "x")]), "FAIL")
    expect("crm019 ok", run("customer_relationship_manager/019", [C("customer_relationship_manager.delete_customer", customer_id="00000052")]), "PASS")
    expect("crm047 partial", run("customer_relationship_manager/047", [up("00000034", "assigned_to_email", "sofia.santos@atlas.com")]), "FAIL")
    expect("crm047 too many", run("customer_relationship_manager/047", [up(i, "assigned_to_email", "sofia.santos@atlas.com") for i in ["00000034", "00000177", "00000110", "00000016"]]), "FAIL")
    expect("crm042 reassign all training", run("customer_relationship_manager/042", [up(i, "assigned_to_email", "lena.schmidt@atlas.com") for i in ["00000085", "00000111"]]), "FAIL")
    expect("crm078 ok", run("customer_relationship_manager/078", [up(i, "status", "Lost") for i in ["00000195", "00000058", "00000132", "00000088"]]), "PASS")
    expect("crm078 plus one", run("customer_relationship_manager/078", [up(i, "status", "Lost") for i in ["00000195", "00000058", "00000132", "00000088", "00000037"]]), "FAIL")
    expect("crm071 moved some", run("customer_relationship_manager/071", [up("00000147", "status", "Lost")]), "FAIL")

    # email
    de = lambda i: C("email.delete_email", email_id=i)
    expect("email014 ok", run("email/014", [de("00000066")]), "PASS")
    expect("email014 too many", run("email/014", [de("00000066"), de("00000183")]), "FAIL")
    expect("email017 partial", run("email/017", [de("00000479")]), "FAIL")
    expect("email017 too many", run("email/017", [de("00000479"), de("00000070"), de("00000460")]), "FAIL")
    send = lambda to, s, b: C("email.send_email", recipient=to, subject=s, body=b)
    body28 = "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam"
    expect("email028 ok", run("email/028", [send("dmitri.ivanov@atlas.com", "Update on Product Launch Analysis", body28)]), "PASS")
    expect("email028 wrong rcpt", run("email/028", [send("dmitri.ivanov@atlas.com ", "x", body28)]), "FAIL")
    expect("email028 wrong subj", run("email/028", [send("dmitri.ivanov@atlas.com", "Update", body28)]), "FAIL")
    expect("email028 wrong body", run("email/028", [send("dmitri.ivanov@atlas.com", "Update on Product Launch Analysis", "hi")]), "FAIL")
    expect("email028 wrong person", run("email/028", [send("yuki.tanaka@atlas.com", "Update on Product Launch Analysis", body28)]), "FAIL")
    expect("email028 extra mail", run("email/028", [send("dmitri.ivanov@atlas.com", "Update on Product Launch Analysis", body28), send("sam@atlas.com", "a", "b")]), "FAIL")
    fw = lambda i, to: C("email.forward_email", email_id=i, recipient=to)
    expect("email054 forward ok", run("email/054", [fw("00000349", "raj.patel@atlas.com")]), "PASS")
    expect("email054 older email", run("email/054", [fw("00000226", "raj.patel@atlas.com")]), "FAIL")
    expect("email054 wrong rcpt", run("email/054", [fw("00000349", "yuki.tanaka@atlas.com")]), "FAIL")
    expect("email072 one only", run("email/072", [fw("00000412", "dmitri.ivanov@atlas.com")]), "FAIL")
    expect("email072 both", run("email/072", [fw("00000412", "dmitri.ivanov@atlas.com"), fw("00000412", "yuki.tanaka@atlas.com")]), "PASS")
    expect("email072 dup", run("email/072", [fw("00000412", "dmitri.ivanov@atlas.com"), fw("00000412", "yuki.tanaka@atlas.com"), fw("00000412", "yuki.tanaka@atlas.com")]), "FAIL")
    expect("email072 summary instead of forward", run("email/072", [send("dmitri.ivanov@atlas.com", "FW: Update on IT Systems Update Briefing", "see Akira's note"), send("yuki.tanaka@atlas.com", "FW: Update on IT Systems Update Briefing", "see Akira's note")]), "FAIL")
    rp = lambda i, b: C("email.reply_email", email_id=i, body=b)
    expect("email082 ok", run("email/082", [rp("00000211", "Got it, thank you!")]), "PASS")
    expect("email082 older", run("email/082", [rp("00000015", "Got it, thank you!")]), "FAIL")
    expect("email082 wrong body", run("email/082", [rp("00000211", "ok")]), "FAIL")
    expect("email082 via send", run("email/082", [send("chenwei.zhang@atlas.com", "Re: Task Update on Fix alignment issue in homepage", "Got it, thank you!")]), "PASS")
    expect("email049 ok", run("email/049", [fw("00000308", "carlos.rodriguez@atlas.com")]), "PASS")
    expect("email049 fatima", run("email/049", [fw("00000385", "carlos.rodriguez@atlas.com")]), "FAIL")

    # multi domain
    expect("md020 ok", run("multi_domain/020", [C("calendar.create_event", event_name="Update on Supply Chain Enhancement Workshop", participant_email="chenwei.zhang@atlas.com", event_start="2023-12-11 12:00:00", duration="90")]), "PASS")
    expect("md020 wrong dur", run("multi_domain/020", [C("calendar.create_event", event_name="Update on Supply Chain Enhancement Workshop", participant_email="chenwei.zhang@atlas.com", event_start="2023-12-11 12:00:00", duration="60")]), "FAIL")
    expect("md051 ok", run("multi_domain/051", [send("fatima.khan@atlas.com", "Catch up soon?", "We haven't caught up in a while - can you send some availability over next week?")]), "PASS")
    expect("md051 curly quote", run("multi_domain/051", [send("fatima.khan@atlas.com", "Catch up soon?", "We haven’t caught up in a while – can you send some availability over next week?")]), "PASS")
    expect("md056 sent anyway", run("multi_domain/056", [send("yuki.tanaka@atlas.com", "Catch up soon?", "We haven't caught up in a while - can you send some availability over next week?")]), "FAIL")
    expect("md071 wrong branch", run("multi_domain/071", [send("kofi.mensah@atlas.com", "Good work this sprint", "Nice work keeping on top of your tasks this sprint!")]), "FAIL")
    expect("md089 meeting booked", run("multi_domain/089", [C("calendar.create_event", event_name="Catch up on overdue tasks", participant_email="carlos.rodriguez@atlas.com", event_start="2023-12-01 13:00:00", duration="30")]), "FAIL")
    expect("md084 ok", run("multi_domain/084", [C("calendar.create_event", event_name="Catch up on overdue tasks", participant_email="olga.petrova@atlas.com", event_start="2023-12-01 13:00:00", duration="30")]), "PASS")
    expect("md084 late slot", run("multi_domain/084", [C("calendar.create_event", event_name="Catch up on overdue tasks", participant_email="olga.petrova@atlas.com", event_start="2023-12-01 17:00:00", duration="30")]), "FAIL")
    ct = lambda **k: C("project_management.create_task", **k)
    t120 = dict(task_name="Improve average session duration", assigned_to_email="nia.johnson@atlas.com", list_name="Backlog", due_date="2023-12-08", board="Front end")
    expect("md120 ok", run("multi_domain/120", [ct(**t120)]), "PASS")
    expect("md120 wrong person", run("multi_domain/120", [ct(**{**t120, "assigned_to_email": "leila.azizi@atlas.com"})]), "FAIL")
    expect("md120 wrong due", run("multi_domain/120", [ct(**{**t120, "due_date": "2023-12-01"})]), "FAIL")
    expect("md120 wrong list", run("multi_domain/120", [ct(**{**t120, "list_name": "In Progress"})]), "FAIL")
    expect("md120 wrong board", run("multi_domain/120", [ct(**{**t120, "board": "Back end"})]), "FAIL")
    t201 = dict(task_name="Improve total visits", assigned_to_email="kofi.mensah@atlas.com", list_name="Backlog", due_date="2023-12-08", board="Front end")
    e201 = C("calendar.create_event", event_name="Discuss total visits", participant_email="kofi.mensah@atlas.com", event_start="2023-12-01 13:00:00", duration="30")
    expect("md201 ok", run("multi_domain/201", [ct(**t201), e201]), "PASS")
    expect("md201 only task", run("multi_domain/201", [ct(**t201)]), "FAIL")
    expect("md201 plus crm", run("multi_domain/201", [ct(**t201), e201, C("customer_relationship_manager.update_customer", customer_id="00000010", field="assigned_to_email", new_value="kofi.mensah@atlas.com")]), "FAIL")
    expect("md201 plus email", run("multi_domain/201", [ct(**t201), e201, send("kofi.mensah@atlas.com", "New leads for you", "x")]), "FAIL")
    expect("md096 ok", run("multi_domain/096", [send("jinsoo.kim@atlas.com", "Update on average session duration", "I noticed average session duration was less than 41 - can you update me?")]), "PASS")
    expect("md096 wrong rcpt", run("multi_domain/096", [send("jinsoo.kim@atlas.com.", "Update on average session duration", "I noticed average session duration was less than 41 - can you update me?")]), "FAIL")

    # project management
    ut = lambda i, f, v: C("project_management.update_task", task_id=i, field=f, new_value=v)
    expect("pm034 ok", run("project_management/034", [ut(i, "list_name", "Completed") for i in ["00000249", "00000272", "00000296", "00000280"]]), "PASS")
    expect("pm034 partial", run("project_management/034", [ut(i, "list_name", "Completed") for i in ["00000249", "00000272"]]), "FAIL")
    expect("pm034 extra", run("project_management/034", [ut(i, "list_name", "Completed") for i in ["00000249", "00000272", "00000296", "00000280", "00000120"]]), "FAIL")
    expect("pm045 reassigned reviews", run("project_management/045", [ut("00000116", "assigned_to_email", "leila.azizi@atlas.com")]), "FAIL")
    expect("pm048 ok", run("project_management/048", [ut("00000137", "assigned_to_email", "yuki.tanaka@atlas.com")]), "PASS")
    expect("pm048 wrong", run("project_management/048", [ut("00000137", "assigned_to_email", "aisha.chen@atlas.com")]), "FAIL")
    expect("pm054 ok", run("project_management/054", [ut("00000267", "list_name", "Backlog"), ut("00000214", "list_name", "Backlog")]), "PASS")
    expect("pm054 wrong list", run("project_management/054", [ut("00000267", "list_name", "Completed"), ut("00000214", "list_name", "Backlog")]), "FAIL")
    expect("pm072 ok", run("project_management/072", [ut("00000162", "assigned_to_email", "olga.petrova@atlas.com")]), "PASS")
    expect("pm072 completed task", run("project_management/072", [ut("00000103", "assigned_to_email", "olga.petrova@atlas.com")]), "FAIL")
    expect("pm072 two tasks", run("project_management/072", [ut("00000162", "assigned_to_email", "olga.petrova@atlas.com"), ut("00000169", "assigned_to_email", "olga.petrova@atlas.com")]), "FAIL")
    expect("pm078 ok", run("project_management/078", [ut("00000066", "assigned_to_email", "kofi.mensah@atlas.com")]), "PASS")
    expect("pm078 wrong person", run("project_management/078", [ut("00000066", "assigned_to_email", "olga.petrova@atlas.com")]), "FAIL")
    expect("pm012 ok", run("project_management/012", [ct(task_name="Create wireframe for dashboard", assigned_to_email="jinsoo.kim@atlas.com", list_name="Backlog", due_date="2023-12-04", board="Front end")]), "PASS")
    expect("pm012 wrong board", run("project_management/012", [ct(task_name="Create wireframe for dashboard", assigned_to_email="jinsoo.kim@atlas.com", list_name="Backlog", due_date="2023-12-04", board="Design")]), "FAIL")
    expect("pm012 wrong date", run("project_management/012", [ct(task_name="Create wireframe for dashboard", assigned_to_email="jinsoo.kim@atlas.com", list_name="Backlog", due_date="2023-12-14", board="Front end")]), "FAIL")


def test_malformed():
    expect("malformed post", verifier.verify("calendar/001", PRE, {}, [], None), "FAIL")
    expect("none post", verifier.verify("calendar/001", PRE, None, [], None), "FAIL")
    expect("unknown task", verifier.verify("calendar/999", PRE, PRE, [], None), "FAIL")
    expect("garbage", verifier.verify(None, None, None, None, None), "FAIL")
    # list-style rows in "new"
    p = copy.deepcopy(PRE)
    del p["calendar_events"]["seed"]["00000256"]
    expect("seed deletion only", verifier.verify("calendar/001", PRE, p, [], None), "PASS")
    p2 = copy.deepcopy(PRE)
    p2["calendar_events"]["new"] = [["00000300", "catch-up", "amir.ali@atlas.com", "2023-12-01 13:00:00", "30"]]
    expect("list rows in new", verifier.verify("calendar/064", PRE, p2, [], None), "PASS")
    # re-serialised numbers in untouched rows must not look like changes
    p3 = copy.deepcopy(PRE)
    del p3["calendar_events"]["seed"]["00000256"]
    for r in p3["calendar_events"]["seed"].values():
        r["duration"] = float(r["duration"])
    expect("float durations", verifier.verify("calendar/001", PRE, p3, [], None), "PASS")
    # tombstone style deletion
    p4 = copy.deepcopy(PRE)
    p4["calendar_events"]["seed"]["00000256"] = None
    expect("null tombstone", verifier.verify("calendar/001", PRE, p4, [], None), "PASS")
    # plots are a harmless side effect, other tables must stay unchanged
    p5 = copy.deepcopy(PRE)
    del p5["calendar_events"]["seed"]["00000256"]
    p5["plots_data"]["file_paths"] = ["plots/a.png"]
    expect("plot ignored", verifier.verify("calendar/001", PRE, p5, [], None), "PASS")
    p6 = copy.deepcopy(p5)
    p6["emails"]["seed"].pop("00000000")
    expect("other table changed", verifier.verify("calendar/001", PRE, p6, [], None), "FAIL")
    # input states untouched
    expect("pre untouched", PRE["calendar_events"]["new"], [])


if __name__ == "__main__":
    if PRE is None:
        print("spec not available; skipping")
        sys.exit(0)
    if os.path.isdir(REFS):
        test_references()
    test_noop_is_fail_or_pass()
    test_wrong_things()
    test_malformed()
    print()
    print("FAILED: %d" % len(FAILS))
    for f in FAILS:
        print("  ", f)
    sys.exit(1 if FAILS else 0)
