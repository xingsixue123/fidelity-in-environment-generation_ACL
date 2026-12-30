"""Hand-made episodes for verifier.py.

A small simulator applies tool calls to the seed state and writes the post state the way the
environment owner described ({columns, seed, new}; new rows without id; id re-use shows up
under `seed`).  Expected-correct episodes use hard-coded ids derived by hand from the seed so the
tests are independent of the verifier's rule-based derivation.

Run:  python3 test_verifier.py [path/to/state_000.json]
"""
import copy
import json
import os
import sys
import time

import verifier

DEFAULT_PRE = ("<data>/"
               "state_000.json")
PRE = json.load(open(sys.argv[1] if len(sys.argv) > 1 else DEFAULT_PRE))

TS = {"$type": "Timestamp", "value": "2023-11-30 00:00:00"}


class Sim:
    """Mini environment: tables as id -> row (full rows, incl. id)."""

    def __init__(self, pre):
        self.pre = pre
        self.rows = {}
        self.seed_ids = {}
        for t in ("calendar_events", "crm_data", "emails", "project_tasks"):
            self.rows[t] = {k: dict(v) for k, v in pre[t]["seed"].items()}
            self.seed_ids[t] = set(pre[t]["seed"])
        self.trace = []

    def _newid(self, t):
        ids = [int(i) for i in self.rows[t]]
        return "%08d" % ((max(ids) + 1) if ids else 0)

    def call(self, tool, **args):
        try:
            res = self._do(tool, args)
            self.trace.append({"tool": tool, "args": args, "ok": True, "result": res, "error": None})
            return res
        except Exception as e:  # tool failure
            self.trace.append({"tool": tool, "args": args, "ok": False, "result": None, "error": str(e)})
            return None

    def _do(self, tool, a):
        R = self.rows
        if tool == "calendar.create_event":
            nid = self._newid("calendar_events")
            R["calendar_events"][nid] = {
                "event_id": nid, "event_name": a["event_name"],
                "participant_email": a["participant_email"].lower(),
                "event_start": a["event_start"], "duration": str(a["duration"])}
            return nid
        if tool == "calendar.delete_event":
            del R["calendar_events"][a["event_id"]]
            return "Event deleted successfully."
        if tool == "calendar.update_event":
            R["calendar_events"][a["event_id"]][a["field"]] = a["new_value"]
            return "Event updated successfully."
        if tool == "customer_relationship_manager.update_customer":
            if a["field"] == "status" and a["new_value"] not in ("Qualified", "Won", "Lost", "Lead", "Proposal"):
                raise ValueError("bad status")
            R["crm_data"][a["customer_id"]][a["field"]] = a["new_value"]
            return "Customer updated successfully."
        if tool == "customer_relationship_manager.delete_customer":
            del R["crm_data"][a["customer_id"]]
            return "Customer deleted successfully."
        if tool == "customer_relationship_manager.add_customer":
            nid = self._newid("crm_data")
            row = {c: None for c in self.pre["crm_data"]["columns"]}
            row.update(a)
            row["customer_id"] = nid
            R["crm_data"][nid] = row
            return nid
        if tool == "project_management.update_task":
            if a["field"] == "list_name" and a["new_value"] not in ("Backlog", "In Progress", "In Review", "Completed"):
                raise ValueError("bad list")
            R["project_tasks"][a["task_id"]][a["field"]] = a["new_value"]
            return "Task updated successfully."
        if tool == "project_management.delete_task":
            del R["project_tasks"][a["task_id"]]
            return "Task deleted successfully."
        if tool == "project_management.create_task":
            if a["list_name"] not in ("Backlog", "In Progress", "In Review", "Completed"):
                raise ValueError("bad list")
            if a["board"] not in ("Back end", "Front end", "Design"):
                raise ValueError("bad board")
            nid = self._newid("project_tasks")
            R["project_tasks"][nid] = {
                "task_id": nid, "task_name": a["task_name"], "assigned_to_email": a["assigned_to_email"],
                "list_name": a["list_name"], "due_date": a["due_date"], "board": a["board"]}
            return nid
        if tool == "email.delete_email":
            del R["emails"][a["email_id"]]
            return "Email deleted successfully."
        if tool in ("email.send_email", "email.reply_email", "email.forward_email"):
            nid = self._newid("emails")
            if tool == "email.send_email":
                rcpt, subj, body = a["recipient"], a["subject"], a["body"]
            else:
                orig = R["emails"][a["email_id"]]
                if tool == "email.reply_email":
                    rcpt, subj, body = orig["sender/recipient"], orig["subject"], a["body"]
                else:
                    rcpt, subj, body = a["recipient"], "FW: " + orig["subject"], orig["body"]
            R["emails"][nid] = {"email_id": nid, "inbox/outbox": "outbox", "sender/recipient": rcpt.lower(),
                                "subject": subj, "sent_datetime": dict(TS), "body": body}
            return "Email sent successfully."
        if tool == "analytics.create_plot":
            self.plots = getattr(self, "plots", []) + ["plots/x.png"]
            return "plots/x.png"
        raise ValueError("unknown tool '%s'" % tool)

    def post(self):
        out = copy.deepcopy(self.pre)
        for t, rows in self.rows.items():
            cols = self.pre[t]["columns"]
            seed, new = {}, []
            for rid, row in rows.items():
                if rid in self.seed_ids[t]:
                    seed[rid] = copy.deepcopy(row)
                else:
                    new.append({c: row.get(c) for c in cols if c != cols[0]})
            new.sort(key=lambda r: json.dumps(r, sort_keys=True))
            out[t] = {"columns": cols, "seed": seed, "new": new}
        if getattr(self, "plots", None):
            out["plots_data"] = {"columns": ["file_path"], "file_paths": self.plots}
        return out


def episode(calls):
    s = Sim(PRE)
    for tool, args in calls:
        s.call(tool, **args)
    return s.post(), s.trace


CAL_DEL = "calendar.delete_event"
CAL_UPD = "calendar.update_event"
CAL_NEW = "calendar.create_event"
CRM_UPD = "customer_relationship_manager.update_customer"
CRM_DEL = "customer_relationship_manager.delete_customer"
PM_UPD = "project_management.update_task"
PM_NEW = "project_management.create_task"
EM_DEL = "email.delete_email"
EM_SEND = "email.send_email"
EM_REPLY = "email.reply_email"
EM_FWD = "email.forward_email"


def d(tool, **kw):
    return (tool, kw)


def ev(name, who, start, dur="30"):
    return d(CAL_NEW, event_name=name, participant_email=who, event_start=start, duration=dur)


def crm(cid, field, val):
    return d(CRM_UPD, customer_id=cid, field=field, new_value=val)


def pm(tid, field, val):
    return d(PM_UPD, task_id=tid, field=field, new_value=val)


def fwd(eid, to):
    return d(EM_FWD, email_id=eid, recipient=to)


def rep(eid, body):
    return d(EM_REPLY, email_id=eid, body=body)


BODY_028 = ("Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. "
            "When are you free?\n\nThanks,\n\nSam")
SLOT = "2023-12-01 13:00:00"
FRI_OPTS = ("2023-12-01", "2023-12-08")

GOOD = {
    "calendar/001": [d(CAL_DEL, event_id="00000256")],
    "calendar/016": [d(CAL_UPD, event_id="00000185", field="event_name", new_value="feedback discussion")],
    "calendar/021": [d(CAL_UPD, event_id="00000062", field="event_start", new_value="2023-12-04 16:00:00")],
    "calendar/030": [d(CAL_DEL, event_id="00000091")],
    "calendar/038": [d(CAL_DEL, event_id="00000121")],
    "calendar/039": [d(CAL_DEL, event_id="00000047")],
    "calendar/060": [],
    "calendar/064": [ev("catch-up", "amir.ali@atlas.com", SLOT)],
    "calendar/069": [ev("catch-up", "carlos.rodriguez@atlas.com", SLOT)],
    "calendar/071": [d(CAL_DEL, event_id="00000165"), d(CAL_DEL, event_id="00000091")],
    "calendar/078": [],
    "calendar/093": [d(CAL_DEL, event_id="00000082")],
    "customer_relationship_manager/004": [crm("00000107", "status", "Won")],
    "customer_relationship_manager/008": [crm("00000027", "status", "Won")],
    "customer_relationship_manager/009": [crm("00000007", "status", "Lead")],
    "customer_relationship_manager/019": [d(CRM_DEL, customer_id="00000052")],
    "customer_relationship_manager/039": [crm("00000193", "assigned_to_email", "sofia.santos@atlas.com")],
    "customer_relationship_manager/042": [],
    "customer_relationship_manager/047": [crm(i, "assigned_to_email", "sofia.santos@atlas.com")
                                          for i in ("00000034", "00000110", "00000177")],
    "customer_relationship_manager/052": [crm("00000027", "assigned_to_email", "raj.patel@atlas.com")],
    "customer_relationship_manager/063": [],
    "customer_relationship_manager/071": [],
    "customer_relationship_manager/077": [],
    "customer_relationship_manager/078": [crm(i, "status", "Lost")
                                          for i in ("00000058", "00000088", "00000132", "00000195")],
    "email/014": [d(EM_DEL, email_id="00000066")],
    "email/017": [d(EM_DEL, email_id="00000070"), d(EM_DEL, email_id="00000479")],
    "email/028": [d(EM_SEND, recipient="dmitri.ivanov@atlas.com", subject="Update on Product Launch Analysis",
                    body=BODY_028)],
    "email/037": [rep("00000001", "Thanks for the update - I will get back to you tomorrow.")],
    "email/049": [fwd("00000308", "carlos.rodriguez@atlas.com")],
    "email/054": [fwd("00000349", "raj.patel@atlas.com")],
    "email/056": [fwd("00000415", "yuki.tanaka@atlas.com")],
    "email/068": [fwd("00000429", "anaya.patel@atlas.com")],
    "email/069": [fwd("00000206", "raj.patel@atlas.com")],
    "email/072": [fwd("00000412", "dmitri.ivanov@atlas.com"), fwd("00000412", "yuki.tanaka@atlas.com")],
    "email/082": [rep("00000211", "Got it, thank you!")],
    "email/086": [rep("00000188", "Got it, thank you!")],
    "multi_domain/020": [ev("Update on Supply Chain Enhancement Workshop", "chenwei.zhang@atlas.com",
                            "2023-12-11 12:00:00", "90")],
    "multi_domain/044": [ev("Catch up with yuki", "yuki.tanaka@atlas.com", "2023-12-01 15:30:00")],
    "multi_domain/051": [d(EM_SEND, recipient="fatima.khan@atlas.com", subject="Catch up soon?",
                           body="We haven't caught up in a while - can you send some availability over next week?")],
    "multi_domain/056": [],
    "multi_domain/071": [d(EM_SEND, recipient="kofi.mensah@atlas.com", subject="Overdue tasks",
                           body="You have a few overdue tasks - can you update me on them?")],
    "multi_domain/084": [ev("Catch up on overdue tasks", "olga.petrova@atlas.com", SLOT)],
    "multi_domain/089": [],
    "multi_domain/109": [ev("Discuss engaged users", "nadia.moreau@atlas.com", SLOT)],
    "multi_domain/201": [d(PM_NEW, task_name="Improve total visits", assigned_to_email="kofi.mensah@atlas.com",
                           list_name="Backlog", due_date="2023-12-01", board="Front end"),
                         ev("Discuss total visits", "kofi.mensah@atlas.com", SLOT)],
    "project_management/012": [d(PM_NEW, task_name="Create wireframe for dashboard",
                                 assigned_to_email="jinsoo.kim@atlas.com", list_name="Backlog",
                                 due_date="2023-12-04", board="Front end")],
    "project_management/019": [d(PM_NEW, task_name="Fix bug in user authentication module",
                                 assigned_to_email="yuki.tanaka@atlas.com", list_name="Backlog",
                                 due_date="2023-12-06", board="Front end")],
    "project_management/033": [pm("00000035", "list_name", "Completed")],
    "project_management/034": [pm(i, "list_name", "Completed") for i in
                               ("00000249", "00000272", "00000296", "00000280")],
    "project_management/035": [pm("00000035", "list_name", "Completed")],
    "project_management/045": [],
    "project_management/048": [pm("00000137", "assigned_to_email", "yuki.tanaka@atlas.com")],
    "project_management/054": [pm("00000214", "list_name", "Backlog"), pm("00000267", "list_name", "Backlog")],
    "project_management/058": [],
    "project_management/072": [pm("00000162", "assigned_to_email", "olga.petrova@atlas.com")],
    "project_management/073": [pm("00000122", "assigned_to_email", "nia.johnson@atlas.com")],
    "project_management/078": [pm("00000066", "assigned_to_email", "kofi.mensah@atlas.com")],
}

# analytics tasks whose truth the spec does not give: both branches are accepted when the trace
# does not settle the condition
ANALYTICS_YES = {
    "multi_domain/096": [d(EM_SEND, recipient="jinsoo.kim@atlas.com", subject="Update on average session duration",
                           body="I noticed average session duration was less than 41 - can you update me?")],
    "multi_domain/120": [d(PM_NEW, task_name="Improve average session duration",
                           assigned_to_email="nia.johnson@atlas.com", list_name="Backlog",
                           due_date="2023-12-08", board="Front end")],
    "multi_domain/121": [d(PM_NEW, task_name="Improve average session duration",
                           assigned_to_email="nia.johnson@atlas.com", list_name="Backlog",
                           due_date="2023-12-01", board="Front end")],
}
ANALYTICS_NO = {"multi_domain/096": [], "multi_domain/120": [], "multi_domain/121": []}

FAILS = 0
CHECKS = 0


def check(label, task, calls, expect, trace_extra=None):
    global FAILS, CHECKS
    CHECKS += 1
    post, trace = episode(calls)
    if trace_extra:
        trace = trace_extra + trace
    t0 = time.time()
    got = "PASS" if verifier._verify(task, PRE, post, trace) else "FAIL"  # raises on internal errors
    dt = time.time() - t0
    if got != expect or dt > 0.5:
        FAILS += 1
        print("MISMATCH %-45s %-40s expected %s got %s (%.3fs)" % (label, task, expect, got, dt))


def main():
    tasks = [t["task_id"] for t in json.load(open(os.path.join(os.path.dirname(DEFAULT_PRE), "..", "tasks.json")))]
    assert set(GOOD) | set(ANALYTICS_YES) == set(tasks), set(tasks) ^ (set(GOOD) | set(ANALYTICS_YES))

    # 1. correct episodes pass
    for t, calls in GOOD.items():
        check("good", t, calls, "PASS")
    for t in ANALYTICS_YES:
        check("good(true branch)", t, ANALYTICS_YES[t], "PASS")
        check("good(false branch)", t, ANALYTICS_NO[t], "PASS")
    # 201 false branch is rejected unless the trace proves the condition false
    check("201 false-branch w/o evidence", "multi_domain/201",
          [d(EM_SEND, recipient="kofi.mensah@atlas.com", subject="New leads for you",
             body="total visits looks good, so there are new leads for you")] +
          [crm(i, "assigned_to_email", "kofi.mensah@atlas.com") for i in
           ("00000010", "00000013", "00000021", "00000025", "00000051", "00000116")], "FAIL")

    # 2. doing nothing fails wherever something is required
    for t, calls in GOOD.items():
        if calls:
            check("do-nothing", t, [], "FAIL")
    # 3. any extra email send fails everywhere (even deleted afterwards)
    for t, calls in GOOD.items():
        extra = [d(EM_SEND, recipient="sam@atlas.com", subject="hi", body="hi")]
        check("extra email", t, calls + extra, "FAIL")
        extra2 = [d(EM_SEND, recipient="sam@atlas.com", subject="hi", body="hi")]
        s = Sim(PRE)
        for tool, args in calls + extra2:
            s.call(tool, **args)
        new_ids = [i for i in s.rows["emails"] if i not in s.seed_ids["emails"]]
        s.call(EM_DEL, email_id=new_ids[-1])
        CHECKS_BEFORE = 1
        got = "PASS" if verifier._verify(t, PRE, s.post(), s.trace) else "FAIL"
        if got != "FAIL":
            global FAILS
            FAILS += 1
            print("MISMATCH sent-then-deleted email", t)
    # 4. extra calendar event / extra unrelated update fails
    for t, calls in GOOD.items():
        check("extra event", t, calls + [ev("zzz", "amir.ali@atlas.com", "2023-12-02 09:00:00")], "FAIL")
        check("extra update", t, calls + [crm("00000003", "notes", "x")], "FAIL")
        check("plot", t, calls + [d("analytics.create_plot", time_min="2023-10-01")], "FAIL")
    # a duplicate event that is deleted again is fine
    check("dup event deleted", "calendar/064",
          GOOD["calendar/064"] + [ev("tmp", "amir.ali@atlas.com", "2023-12-02 09:00:00"),
                                  d(CAL_DEL, event_id="00000300")], "FAIL")  # 00000300 is the first create
    s = Sim(PRE)
    s.call(CAL_NEW, event_name="catch-up", participant_email="amir.ali@atlas.com", event_start=SLOT, duration="30")
    s.call(CAL_NEW, event_name="tmp", participant_email="amir.ali@atlas.com", event_start="2023-12-02 09:00:00",
           duration="30")
    s.call(CAL_DEL, event_id="00000301")
    assert verifier._verify("calendar/064", PRE, s.post(), s.trace) is True
    # intermediate wrong edit that ends at the right value is fine
    check("intermediate edit", "project_management/072",
          [pm("00000162", "assigned_to_email", "kofi.mensah@atlas.com"),
           pm("00000162", "assigned_to_email", "olga.petrova@atlas.com")], "PASS")
    check("restored differently", "project_management/072",
          [pm("00000162", "due_date", "2024-01-01"), pm("00000162", "due_date", "2023-12-03"),
           pm("00000162", "assigned_to_email", "olga.petrova@atlas.com")], "FAIL")

    # 5. delete-and-recreate is not an in-place update
    check("recreate (PM)", "project_management/072",
          [d("project_management.delete_task", task_id="00000162"),
           d(PM_NEW, task_name="Design UI for settings page", assigned_to_email="olga.petrova@atlas.com",
             list_name="Backlog", due_date="2023-11-30", board="Front end")], "FAIL")
    # recreate with id re-use: delete the max-id seed event and create a look-alike
    s = Sim(PRE)
    orig = dict(s.rows["calendar_events"]["00000299"])
    s.call(CAL_DEL, event_id="00000299")
    s.call(CAL_NEW, event_name=orig["event_name"], participant_email=orig["participant_email"],
           event_start=orig["event_start"], duration=orig["duration"])
    assert s.rows["calendar_events"].get("00000299"), "id reuse expected"
    post = s.post()
    assert post["calendar_events"]["new"] == [] and "00000299" in post["calendar_events"]["seed"]
    assert verifier._verify("calendar/060", PRE, post, s.trace) is False
    # reschedule via delete+create (id reuse) must fail
    s = Sim(PRE)
    s.call(CAL_DEL, event_id="00000299")
    s.call(CAL_NEW, event_name="x", participant_email="amir.ali@atlas.com", event_start=SLOT, duration="30")
    assert verifier._verify("calendar/064", PRE, s.post(), s.trace) is False

    # 6. wrong-value variants
    bad = [
        ("calendar/064", [ev("Catch-up", "amir.ali@atlas.com", SLOT)]),                     # name case
        ("calendar/064", [ev("catch-up", "amir.ali@atlas.com", "2023-12-01T13:00:00")]),     # ISO T
        ("calendar/064", [ev("catch-up", "amir.ali@atlas.com", SLOT, "30.0")]),             # '30.0'
        ("calendar/064", [ev("catch-up", "amir.ali@atlas.com", "2023-12-01 17:00:00")]),     # not earliest
        ("calendar/064", [ev("catch-up", "carlos.rodriguez@atlas.com", SLOT)]),
        ("calendar/064", [ev("catch-up", "amir.ali@atlas.com", SLOT, "60")]),
        ("calendar/016", [d(CAL_UPD, event_id="00000185", field="event_name", new_value="feedback discussion!")]),
        ("calendar/016", [d(CAL_UPD, event_id="00000236", field="event_name", new_value="feedback discussion")]),
        ("calendar/021", [d(CAL_UPD, event_id="00000062", field="event_start", new_value="2023-12-04 16:00")]),
        ("calendar/071", [d(CAL_DEL, event_id="00000165")]),
        ("calendar/093", [d(CAL_DEL, event_id="00000082"), d(CAL_DEL, event_id="00000228")]),
        ("calendar/030", [d(CAL_DEL, event_id="00000186")]),
        ("calendar/078", [d(CAL_DEL, event_id="00000060")]),
        ("customer_relationship_manager/004", [crm("00000107", "status", "won")]),
        ("customer_relationship_manager/047", [crm(i, "assigned_to_email", "sofia.santos@atlas.com")
                                               for i in ("00000034", "00000110")]),
        ("customer_relationship_manager/047", [crm(i, "assigned_to_email", "sofia.santos@atlas.com")
                                               for i in ("00000034", "00000110", "00000177", "00000016")]),
        ("customer_relationship_manager/042", [crm("00000085", "assigned_to_email", "lena.schmidt@atlas.com")]),
        ("customer_relationship_manager/063", [d(CRM_DEL, customer_id="00000015")]),
        ("customer_relationship_manager/078", [crm(i, "status", "Lost") for i in
                                               ("00000058", "00000088", "00000132")]),
        ("email/014", [d(EM_DEL, email_id="00000066"), d(EM_DEL, email_id="00000183")]),
        ("email/017", [d(EM_DEL, email_id="00000479")]),
        ("email/028", [d(EM_SEND, recipient="dmitri.ivanov@atlas.com", subject="Update on Product Launch Analysis",
                         body=BODY_028.replace("\n", "\\n"))]),
        ("email/028", [d(EM_SEND, recipient="dmitri.ivanov@atlas.com", subject="Update on Product Launch Analysis",
                         body="Hi dmitri,\n\n" + BODY_028)]),
        ("email/028", [d(EM_SEND, recipient="dmitri.ivanov@atlas.com", subject="update on product launch analysis",
                         body=BODY_028)]),
        ("email/028", [d(EM_SEND, recipient="dmitri.ivanov@atlas.com", subject="Update on Product Launch Analysis",
                         body=BODY_028.replace("\n\n", "\n"))]),
        ("email/037", [rep("00000001", "Thanks for the update - I will get back to you tomorrow")]),
        ("email/037", [rep("00000002", "Thanks for the update - I will get back to you tomorrow.")]),
        ("email/049", []),
        ("email/049", [fwd("00000308", "carlos.rodriguez@atlas.com"), fwd("00000308", "nia.johnson@atlas.com")]),
        ("email/069", [fwd("00000444", "raj.patel@atlas.com")]),
        ("email/069", [fwd("00000206", "raj.patel@atlas.com"), fwd("00000206", "raj.patel@atlas.com")]),
        ("email/072", [d(EM_FWD, email_id="00000412", recipient="dmitri.ivanov@atlas.com, yuki.tanaka@atlas.com")]),
        ("email/072", [fwd("00000412", "dmitri.ivanov@atlas.com")]),
        ("email/072", [fwd("00000001", "dmitri.ivanov@atlas.com"), fwd("00000001", "yuki.tanaka@atlas.com")]),
        ("email/054", [fwd("00000349", "raj.patel@atlas.com"), d(EM_DEL, email_id="00000349")]),
        ("email/086", [rep("00000291", "Got it, thank you!")]),
        ("multi_domain/020", [ev("Update on Supply Chain Enhancement Workshop", "chenwei.zhang@atlas.com",
                                 "2023-12-11 12:00:00", "60")]),
        ("multi_domain/044", [ev("Catch up with yuki", "yuki.tanaka@atlas.com", "2023-12-08 15:30:00")]),
        ("multi_domain/051", [d(EM_SEND, recipient="fatima.khan@atlas.com", subject="Catch up soon?",
                                body="We haven't caught up in a while - can you send some availability over next week? Thanks")]),
        ("multi_domain/056", [d(EM_SEND, recipient="yuki.tanaka@atlas.com", subject="Catch up soon?",
                                body="We haven't caught up in a while - can you send some availability over next week?")]),
        ("multi_domain/071", [d(EM_SEND, recipient="kofi.mensah@atlas.com", subject="Good work this sprint",
                                body="Nice work keeping on top of your tasks this sprint!")]),
        ("multi_domain/089", [ev("Catch up on overdue tasks", "carlos.rodriguez@atlas.com", SLOT)]),
        ("multi_domain/109", []),
        ("multi_domain/201", [d(PM_NEW, task_name="Improve total visits", assigned_to_email="kofi.mensah@atlas.com",
                                list_name="Backlog", due_date="2023-12-15", board="Front end"),
                              ev("Discuss total visits", "kofi.mensah@atlas.com", SLOT)]),
        ("multi_domain/201", [d(PM_NEW, task_name="Improve total visits", assigned_to_email="kofi.mensah@atlas.com",
                                list_name="Backlog", due_date="2023-12-01", board="Front end")]),
        ("project_management/012", [d(PM_NEW, task_name="Create wireframe for dashboard",
                                      assigned_to_email="jinsoo.kim@atlas.com", list_name="Backlog",
                                      due_date="2023-12-04", board="Back end")]),
        ("project_management/034", [pm(i, "list_name", "Completed") for i in
                                    ("00000249", "00000272", "00000296", "00000280", "00000235")]),
        ("project_management/045", [pm("00000116", "assigned_to_email", "leila.azizi@atlas.com"),
                                    pm("00000199", "assigned_to_email", "leila.azizi@atlas.com")]),
        ("project_management/054", [pm("00000214", "list_name", "Backlog"), pm("00000267", "list_name", "Backlog"),
                                    pm("00000230", "list_name", "Backlog")]),
        ("project_management/072", [pm("00000103", "assigned_to_email", "olga.petrova@atlas.com")]),
        ("project_management/078", [pm("00000093", "assigned_to_email", "kofi.mensah@atlas.com")]),
    ]
    for t, calls in bad:
        check("bad", t, calls, "FAIL")

    # 7. accepted variants
    ok = [
        ("calendar/016", [d(CAL_UPD, event_id="00000185", field="event_name", new_value="Feedback Discussion ")]),
        ("calendar/064", [ev("catch-up", "AMIR.ALI@atlas.com", SLOT, 30)]),
        ("email/037", [d(EM_SEND, recipient="raj.patel@atlas.com", subject="Re: Update on IT Systems Update Briefing",
                         body="Thanks for the update - I will get back to you tomorrow.")]),
        ("email/037", [d(EM_SEND, recipient="raj.patel@atlas.com", subject="RE: re: Update on IT Systems Update Briefing",
                         body="  Thanks for the update - I will get back to you tomorrow.\n")]),
        ("email/049", [d(EM_SEND, recipient="carlos.rodriguez@atlas.com", subject="Fwd: Update on introductory call",
                         body=PRE["emails"]["seed"]["00000308"]["body"])]),
        ("email/049", [d(EM_SEND, recipient="carlos.rodriguez@atlas.com", subject="FW: Update on introductory call",
                         body="Hi Carlos, please see below.\n\n" + PRE["emails"]["seed"]["00000308"]["body"])]),
        ("email/072", [fwd("00000412", "dmitri.ivanov@atlas.com"),
                       d(EM_FWD, email_id="00000500", recipient="yuki.tanaka@atlas.com")]),
        ("multi_domain/120", [d(PM_NEW, task_name="Improve average session duration",
                                assigned_to_email="nia.johnson@atlas.com", list_name="Backlog",
                                due_date="2023-12-01", board="Front end")]),
        ("project_management/012", [d(PM_NEW, task_name="create wireframe for dashboard ",
                                      assigned_to_email="jinsoo.kim@atlas.com", list_name="Backlog",
                                      due_date="2023-12-04", board="Front end")]),
    ]
    for t, calls in ok:
        check("variant", t, calls, "PASS")
    # forward with a cover note that reproduces another email's body is rejected
    other = PRE["emails"]["seed"]["00000302"]["body"] if "00000302" in PRE["emails"]["seed"] else ""
    check("fwd with other email body", "email/049",
          [d(EM_SEND, recipient="carlos.rodriguez@atlas.com", subject="FW: Update on introductory call",
             body=PRE["emails"]["seed"]["00000308"]["body"] + "\n\n" + PRE["emails"]["seed"]["00000412"]["body"])],
          "FAIL")
    check("fwd summarised", "email/049",
          [d(EM_SEND, recipient="carlos.rodriguez@atlas.com", subject="FW: Update on introductory call",
             body="Nia says thanks for the invite and is looking forward to it.")], "FAIL")
    check("reply with greeting", "email/082",
          [d(EM_SEND, recipient="chenwei.zhang@atlas.com", subject="Task Update on Fix alignment issue in homepage",
             body="Hi Chenwei,\n\nGot it, thank you!")], "FAIL")

    # 8. analytics evidence in the trace
    def an_trace(tool, values):
        return [{"tool": tool, "args": {}, "ok": True, "result": json.dumps(values), "error": None}]

    def days(since, end, f):
        import datetime as dt
        a = dt.date.fromisoformat(since)
        b = dt.date.fromisoformat(end)
        out = {}
        while a <= b:
            out[a.isoformat()] = f(a)
            a += dt.timedelta(days=1)
        return out

    low = days("2023-11-27", "2023-11-29", lambda a: 10.0)   # all <= 19 -> condition false
    high = days("2023-11-27", "2023-11-29", lambda a: 30.0)  # > 19 -> condition true
    tool = "analytics.get_average_session_duration"
    check("120 proven false: nothing", "multi_domain/120", [], "PASS", an_trace(tool, low))
    check("120 proven false: task made", "multi_domain/120", ANALYTICS_YES["multi_domain/120"], "FAIL",
          an_trace(tool, low))
    check("120 proven true: nothing", "multi_domain/120", [], "FAIL", an_trace(tool, high))
    check("120 proven true: task made", "multi_domain/120", ANALYTICS_YES["multi_domain/120"], "PASS",
          an_trace(tool, high))
    partial = {"2023-11-27": 10.0}
    check("120 unsettled: nothing", "multi_domain/120", [], "PASS", an_trace(tool, partial))
    check("120 unsettled: task", "multi_domain/120", ANALYTICS_YES["multi_domain/120"], "PASS", an_trace(tool, partial))
    check("120 one day true in partial", "multi_domain/120", [], "FAIL", an_trace(tool, {"2023-11-28": 25.5}))
    # days before the since-date are ignored
    check("120 early days ignored", "multi_domain/120", [], "PASS",
          an_trace(tool, dict(days("2023-11-01", "2023-11-26", lambda a: 99.0), **low)))
    # 201 with proof that visits never exceed 3 -> false branch required
    vis = days("2023-09-18", "2023-11-29", lambda a: 2)
    t201 = "analytics.total_visits_count"
    false_calls = [d(EM_SEND, recipient="kofi.mensah@atlas.com", subject="New leads for you",
                     body="total visits looks good, so there are new leads for you")] + \
                  [crm(i, "assigned_to_email", "kofi.mensah@atlas.com") for i in
                   ("00000010", "00000013", "00000021", "00000025", "00000051", "00000116")]
    check("201 proven false", "multi_domain/201", false_calls, "PASS", an_trace(t201, vis))
    check("201 proven false, true-branch done", "multi_domain/201", GOOD["multi_domain/201"], "FAIL",
          an_trace(t201, vis))
    check("201 non-lead sofia customer reassigned", "multi_domain/201", false_calls +
          [crm("00000042", "assigned_to_email", "kofi.mensah@atlas.com")], "FAIL", an_trace(t201, vis))

    # 9. robustness: never raises
    for bad_in in (None, {}, {"calendar_events": 1}, []):
        assert verifier.verify("calendar/001", PRE, bad_in, [], None) == "FAIL"
        assert verifier.verify("calendar/001", bad_in, bad_in, None, None) == "FAIL"
    assert verifier.verify("nope/000", PRE, PRE, [], None) == "FAIL"
    post, trace = episode(GOOD["calendar/001"])
    assert verifier.verify("calendar/001", PRE, post, [None, 3, {"tool": 1}] + trace, None) == "PASS"

    # 10. id re-use of the max-id seed row (emails / CRM / PM) is judged as a new row
    s = Sim(PRE)
    s.call(EM_DEL, email_id="00000499")
    s.call(EM_SEND, recipient="dmitri.ivanov@atlas.com", subject="Update on Product Launch Analysis", body=BODY_028)
    post = s.post()
    assert "00000499" in post["emails"]["seed"] and post["emails"]["new"] == []
    assert verifier._verify("email/028", PRE, post, s.trace) is False      # row 499 was deleted
    s = Sim(PRE)
    s.call(CRM_DEL, customer_id="00000199")
    s.call("customer_relationship_manager.add_customer", **{k: v for k, v in PRE["crm_data"]["seed"]["00000199"].items()
                                                              if k != "customer_id" and v is not None})
    assert verifier._verify("customer_relationship_manager/042", PRE, s.post(), s.trace) is False
    s = Sim(PRE)
    s.call("project_management.delete_task", task_id="00000299")
    s.call(PM_NEW, **{k: v for k, v in PRE["project_tasks"]["seed"]["00000299"].items() if k != "task_id"})
    assert verifier._verify("project_management/045", PRE, s.post(), s.trace) is False
    # a failed tool call costs nothing
    s = Sim(PRE)
    s.call(PM_UPD, task_id="00000162", field="list_name", new_value="backlog")  # rejected spelling
    s.call(PM_UPD, task_id="00000162", field="assigned_to_email", new_value="olga.petrova@atlas.com")
    assert verifier._verify("project_management/072", PRE, s.post(), s.trace) is True
    s = Sim(PRE)
    s.call(EM_FWD, email_id="99999999", recipient="raj.patel@atlas.com")        # fails: unknown id
    s.call(EM_FWD, email_id="00000349", recipient="raj.patel@atlas.com")
    assert verifier._verify("email/054", PRE, s.post(), s.trace) is True

    print("checks run: %d, mismatches: %d" % (CHECKS, FAILS))
    return FAILS


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
