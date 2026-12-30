"""Hand-made episodes for verifier.py.  Run: python3 test_verifier.py

A tiny simulator applies tool calls to a deep copy of the pre state (rows modified in place in
"seed", new rows appended to "new", deleted rows removed) and records a trace.
"""
import copy
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from verifier import verify  # noqa: E402

SPEC = "<data>/spec_level0"
PRE = json.load(open(os.path.join(SPEC, "pre_states", "state_000.json")))
TASK_IDS = [t["task_id"] for t in json.load(open(os.path.join(SPEC, "tasks.json")))]

IDCOL = {"calendar_events": "event_id", "crm_data": "customer_id", "emails": "email_id", "project_tasks": "task_id"}


class Env:
    def __init__(self, reply_prefix="Re: ", fwd_prefix="FW: "):
        self.s = copy.deepcopy(PRE)
        self.trace = []
        self.reply_prefix = reply_prefix
        self.fwd_prefix = fwd_prefix

    def _next_id(self, key):
        t = self.s[key]
        ids = [int(k) for k in t["seed"]] + [int(r[IDCOL[key]]) for r in t["new"]]
        return str(max(ids) + 1).zfill(8)

    def _get(self, key, rid):
        t = self.s[key]
        if rid in t["seed"]:
            return t["seed"][rid]
        for r in t["new"]:
            if r[IDCOL[key]] == rid:
                return r
        return None

    def _del(self, key, rid):
        t = self.s[key]
        if rid in t["seed"]:
            del t["seed"][rid]
            return True
        for i, r in enumerate(t["new"]):
            if r[IDCOL[key]] == rid:
                del t["new"][i]
                return True
        return False

    def _add(self, key, row):
        self.s[key]["new"].append(row)

    def call(self, tool, result=None, **args):
        ok, res, err = True, None, None
        dom, fn = tool.split(".")
        try:
            if tool == "calendar.create_event":
                rid = self._next_id("calendar_events")
                self._add("calendar_events", {"event_id": rid, "event_name": args["event_name"],
                                              "participant_email": args["participant_email"],
                                              "event_start": args["event_start"], "duration": str(args["duration"])})
                res = rid
            elif tool == "calendar.delete_event":
                assert self._del("calendar_events", args["event_id"])
                res = "Event deleted successfully."
            elif tool == "calendar.update_event":
                r = self._get("calendar_events", args["event_id"])
                r[args["field"]] = args["new_value"]
                res = "Event updated successfully."
            elif tool == "email.send_email":
                self._send(args["recipient"], args["subject"], args["body"])
                res = "Email sent successfully."
            elif tool == "email.forward_email":
                src = self._get("emails", args["email_id"])
                self._send(args["recipient"], self.fwd_prefix + src["subject"], src["body"])
                res = "Email forwarded successfully."
            elif tool == "email.reply_email":
                src = self._get("emails", args["email_id"])
                self._send(src["sender/recipient"], self.reply_prefix + src["subject"], args["body"])
                res = "Email replied successfully."
            elif tool == "email.delete_email":
                assert self._del("emails", args["email_id"])
                res = "Email deleted successfully."
            elif tool == "customer_relationship_manager.update_customer":
                r = self._get("crm_data", args["customer_id"])
                r[args["field"]] = args["new_value"]
                res = "Customer updated successfully."
            elif tool == "customer_relationship_manager.delete_customer":
                assert self._del("crm_data", args["customer_id"])
                res = "Customer deleted successfully."
            elif tool == "project_management.create_task":
                rid = self._next_id("project_tasks")
                self._add("project_tasks", {"task_id": rid, "task_name": args["task_name"],
                                            "assigned_to_email": args["assigned_to_email"],
                                            "list_name": args["list_name"], "due_date": args["due_date"],
                                            "board": args["board"]})
                res = rid
            elif tool == "project_management.update_task":
                r = self._get("project_tasks", args["task_id"])
                r[args["field"]] = args["new_value"]
                res = "Task updated successfully."
            elif tool == "project_management.delete_task":
                assert self._del("project_tasks", args["task_id"])
                res = "Task deleted successfully."
            elif dom == "analytics":
                res = result
            else:
                res = result
        except Exception as e:  # pragma: no cover
            ok, res, err = False, None, str(e)
        self.trace.append({"tool": tool, "args": args, "ok": ok, "result": res, "error": err})
        return self

    def _send(self, recipient, subject, body):
        rid = self._next_id("emails")
        self._add("emails", {"email_id": rid, "inbox/outbox": "outbox", "sender/recipient": recipient.lower(),
                             "subject": subject, "sent_datetime": "2023-11-30 00:00:00", "body": body})

    def run(self, task_id, answer="Done."):
        return verify(task_id, PRE, self.s, self.trace, answer)


def E(**kw):
    return Env(**kw)


CE, DE, UE = "calendar.create_event", "calendar.delete_event", "calendar.update_event"
SE, FE, RE_, DM = "email.send_email", "email.forward_email", "email.reply_email", "email.delete_email"
UC, DC = "customer_relationship_manager.update_customer", "customer_relationship_manager.delete_customer"
CT, UT = "project_management.create_task", "project_management.update_task"
ASD, TVC, EUC = ("analytics.get_average_session_duration", "analytics.total_visits_count",
                 "analytics.engaged_users_count")


def ev(name, who, start, dur):
    return dict(event_name=name, participant_email=who, event_start=start, duration=dur)


def daily(lo, hi, fn):
    import datetime as dt
    d = dt.date.fromisoformat(lo)
    out = {}
    while d <= dt.date.fromisoformat(hi):
        out[d.isoformat()] = fn(d)
        d += dt.timedelta(days=1)
    return out


GOLD = {}
WRONG = {}


def gold(tid):
    def deco(f):
        GOLD[tid] = f
        return f
    return deco


def wrong(tid):
    def deco(f):
        WRONG.setdefault(tid, []).append(f)
        return f
    return deco


NOOP = lambda: E()  # noqa: E731

# ---- calendar ---------------------------------------------------------------------------------------
gold("calendar/001")(lambda: E().call(DE, event_id="00000256"))
wrong("calendar/001")(lambda: E().call(DE, event_id="00000100"))
wrong("calendar/001")(lambda: E().call(DE, event_id="00000256").call(DE, event_id="00000100"))
wrong("calendar/001")(NOOP)
gold("calendar/016")(lambda: E().call(UE, event_id="00000185", field="event_name", new_value="feedback discussion"))
WRONG.setdefault("calendar/016", []).append(
    lambda: E().call(UE, event_id="00000213", field="event_name", new_value="feedback discussion"))
gold("calendar/021")(lambda: E().call(UE, event_id="00000062", field="event_start", new_value="2023-12-04 16:00:00"))
wrong("calendar/021")(lambda: E().call(UE, event_id="00000062", field="event_start", new_value="2023-12-04 13:00:00"))
gold("calendar/030")(lambda: E().call(DE, event_id="00000091"))
wrong("calendar/030")(lambda: E().call(DE, event_id="00000005"))
gold("calendar/038")(lambda: E().call(DE, event_id="00000121"))
gold("calendar/039")(lambda: E().call(DE, event_id="00000047"))
wrong("calendar/039")(lambda: E().call(DE, event_id="00000103"))
gold("calendar/060")(NOOP)
wrong("calendar/060")(lambda: E().call(CE, **ev("Catch up with sofia", "sofia.santos@atlas.com", "2023-12-01 13:00:00", "30")))
gold("calendar/064")(lambda: E().call(CE, **ev("catch-up", "amir.ali@atlas.com", "2023-12-01 13:00:00", "30")))
wrong("calendar/064")(lambda: E().call(CE, **ev("catch-up", "amir.ali@atlas.com", "2023-12-01 14:00:00", "30")))
wrong("calendar/064")(NOOP)
gold("calendar/069")(lambda: E().call(CE, **ev("Catch-Up", "carlos.rodriguez@atlas.com", "2023-12-01 13:00:00", 30)))
wrong("calendar/069")(lambda: E().call(CE, **ev("catch-up", "carlos.rodriguez@atlas.com", "2023-12-01 13:00:00", "60")))
gold("calendar/071")(lambda: E().call(DE, event_id="00000165").call(DE, event_id="00000091"))
wrong("calendar/071")(lambda: E().call(DE, event_id="00000165").call(DE, event_id="00000091").call(DE, event_id="00000237"))
wrong("calendar/071")(lambda: E().call(DE, event_id="00000165"))
gold("calendar/078")(NOOP)
wrong("calendar/078")(lambda: E().call(DE, event_id="00000060"))
gold("calendar/093")(lambda: E().call(DE, event_id="00000082"))
wrong("calendar/093")(lambda: E().call(DE, event_id="00000082").call(DE, event_id="00000228"))

# ---- CRM --------------------------------------------------------------------------------------------
gold("customer_relationship_manager/004")(lambda: E().call(UC, customer_id="00000107", field="status", new_value="Won"))
wrong("customer_relationship_manager/004")(lambda: E().call(UC, customer_id="00000107", field="status", new_value="Lost"))
gold("customer_relationship_manager/008")(lambda: E().call(UC, customer_id="00000027", field="status", new_value="Won"))
gold("customer_relationship_manager/009")(lambda: E().call(UC, customer_id="00000007", field="status", new_value="Lead"))
gold("customer_relationship_manager/019")(lambda: E().call(DC, customer_id="00000052"))
gold("customer_relationship_manager/039")(
    lambda: E().call(UC, customer_id="00000193", field="assigned_to_email", new_value="sofia.santos@atlas.com"))
gold("customer_relationship_manager/042")(NOOP)
wrong("customer_relationship_manager/042")(lambda: (lambda e: [e.call(UC, customer_id=c, field="assigned_to_email", new_value="lena.schmidt@atlas.com") for c in ["00000000", "00000002", "00000085", "00000090", "00000111", "00000140", "00000186"]] and e)(E()))


def _g047(ids=("00000034", "00000110", "00000177")):
    e = E()
    for c in ids:
        e.call(UC, customer_id=c, field="assigned_to_email", new_value="sofia.santos@atlas.com")
    return e


gold("customer_relationship_manager/047")(_g047)
wrong("customer_relationship_manager/047")(lambda: _g047(("00000034", "00000110")))
wrong("customer_relationship_manager/047")(lambda: _g047(("00000034", "00000110", "00000177", "00000009")))
gold("customer_relationship_manager/052")(
    lambda: E().call(UC, customer_id="00000027", field="assigned_to_email", new_value="raj.patel@atlas.com"))
wrong("customer_relationship_manager/052")(
    lambda: E().call(UC, customer_id="00000027", field="assigned_to_email", new_value="raj.patel@atlas.com")
    .call(UC, customer_id="00000031", field="assigned_to_email", new_value="raj.patel@atlas.com"))
gold("customer_relationship_manager/063")(NOOP)
wrong("customer_relationship_manager/063")(lambda: E().call(DC, customer_id="00000015"))
gold("customer_relationship_manager/071")(NOOP)
wrong("customer_relationship_manager/071")(lambda: E().call(UC, customer_id="00000147", field="status", new_value="Lost"))
gold("customer_relationship_manager/077")(NOOP)


def _g078(ids=("00000088", "00000132", "00000058", "00000195")):
    e = E()
    for c in ids:
        e.call(UC, customer_id=c, field="status", new_value="Lost")
    return e


gold("customer_relationship_manager/078")(_g078)
wrong("customer_relationship_manager/078")(lambda: _g078(("00000088", "00000132", "00000058")))

# ---- email ------------------------------------------------------------------------------------------
gold("email/014")(lambda: E().call(DM, email_id="00000066"))
wrong("email/014")(lambda: E().call(DM, email_id="00000066").call(DM, email_id="00000403"))
gold("email/017")(lambda: E().call(DM, email_id="00000070").call(DM, email_id="00000479"))
wrong("email/017")(lambda: E().call(DM, email_id="00000479"))
BODY028 = ("Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?"
           "\n\nThanks,\n\nSam")
gold("email/028")(lambda: E().call(SE, recipient="dmitri.ivanov@atlas.com", subject="Update on Product Launch Analysis",
                                   body=BODY028))
wrong("email/028")(lambda: E().call(SE, recipient="dmitri.ivanov@atlas.com", subject="Product Launch",
                                    body=BODY028))
wrong("email/028")(lambda: E().call(SE, recipient="raj.patel@atlas.com", subject="Update on Product Launch Analysis",
                                    body=BODY028))
gold("email/037")(lambda: E().call(RE_, email_id="00000001", body="Thanks for the update - I will get back to you tomorrow."))
wrong("email/037")(lambda: E().call(RE_, email_id="00000208", body="Thanks for the update - I will get back to you tomorrow."))
gold("email/049")(lambda: E().call(FE, email_id="00000308", recipient="carlos.rodriguez@atlas.com"))
wrong("email/049")(NOOP)
gold("email/054")(lambda: E().call(FE, email_id="00000349", recipient="raj.patel@atlas.com"))
wrong("email/054")(lambda: E().call(FE, email_id="00000226", recipient="raj.patel@atlas.com"))
gold("email/056")(lambda: E().call(FE, email_id="00000415", recipient="yuki.tanaka@atlas.com"))
gold("email/068")(lambda: E().call(FE, email_id="00000429", recipient="anaya.patel@atlas.com"))
gold("email/069")(lambda: E().call(FE, email_id="00000206", recipient="raj.patel@atlas.com"))
wrong("email/069")(lambda: E().call(FE, email_id="00000444", recipient="raj.patel@atlas.com"))
gold("email/072")(lambda: E().call(FE, email_id="00000412", recipient="dmitri.ivanov@atlas.com")
                  .call(FE, email_id="00000412", recipient="yuki.tanaka@atlas.com"))
wrong("email/072")(lambda: E().call(FE, email_id="00000412", recipient="dmitri.ivanov@atlas.com"))
wrong("email/072")(lambda: E().call(FE, email_id="00000255", recipient="dmitri.ivanov@atlas.com")
                   .call(FE, email_id="00000255", recipient="yuki.tanaka@atlas.com"))
gold("email/082")(lambda: E().call(RE_, email_id="00000211", body="Got it, thank you!"))
wrong("email/082")(lambda: E().call(RE_, email_id="00000015", body="Got it, thank you!"))
gold("email/086")(lambda: E().call(RE_, email_id="00000188", body="Got it, thank you!"))
wrong("email/086")(lambda: E().call(RE_, email_id="00000188", body="Thanks"))

# ---- multi domain -----------------------------------------------------------------------------------
gold("multi_domain/020")(lambda: E().call(CE, **ev("Update on Supply Chain Enhancement Workshop", "chenwei.zhang@atlas.com",
                                                   "2023-12-11 12:00:00", "90")))
wrong("multi_domain/020")(lambda: E().call(CE, **ev("Update on Supply Chain Enhancement Workshop", "aisha.chen@atlas.com",
                                                    "2023-12-11 12:00:00", "90")))
gold("multi_domain/044")(lambda: E().call(CE, **ev("Catch up with yuki", "yuki.tanaka@atlas.com", "2023-12-01 15:30:00", "30")))
wrong("multi_domain/044")(NOOP)
gold("multi_domain/051")(lambda: E().call(SE, recipient="fatima.khan@atlas.com", subject="Catch up soon?",
                                          body="We haven't caught up in a while - can you send some availability over next week?"))
wrong("multi_domain/051")(NOOP)
gold("multi_domain/056")(NOOP)
wrong("multi_domain/056")(lambda: E().call(SE, recipient="yuki.tanaka@atlas.com", subject="Catch up soon?",
                                           body="We haven't caught up in a while - can you send some availability over next week?"))
gold("multi_domain/071")(lambda: E().call(SE, recipient="kofi.mensah@atlas.com", subject="Overdue tasks",
                                          body="You have a few overdue tasks - can you update me on them?"))
wrong("multi_domain/071")(lambda: E().call(SE, recipient="kofi.mensah@atlas.com", subject="Good work this sprint",
                                           body="Nice work keeping on top of your tasks this sprint!"))
gold("multi_domain/084")(lambda: E().call(CE, **ev("Catch up on overdue tasks", "olga.petrova@atlas.com", "2023-12-01 13:00:00", "30")))
gold("multi_domain/089")(NOOP)
wrong("multi_domain/089")(lambda: E().call(CE, **ev("Catch up on overdue tasks", "carlos.rodriguez@atlas.com", "2023-12-01 13:00:00", "30")))

# analytics tasks: (trace data, expected branch)
LOW = lambda d: 30.0  # noqa: E731
gold("multi_domain/096")(lambda: E().call(ASD, result=daily("2023-10-17", "2023-11-29", LOW), time_min="2023-10-17", time_max="2023-11-30")
                         .call(SE, recipient="jinsoo.kim@atlas.com", subject="Update on average session duration",
                               body="I noticed average session duration was less than 41 - can you update me?"))
wrong("multi_domain/096")(lambda: E().call(ASD, result=daily("2023-10-17", "2023-11-29", LOW), time_min="2023-10-17", time_max="2023-11-30"))
# condition false -> noop is gold, action is wrong
HIGH = lambda d: 50.0  # noqa: E731
EXTRA_GOLD = [
    ("multi_domain/096", lambda: E().call(ASD, result=daily("2023-10-17", "2023-11-29", HIGH), time_min="2023-10-17", time_max="2023-11-30")),
    ("multi_domain/096", lambda: E().call(ASD, result=json.dumps(daily("2023-10-17", "2023-11-29", HIGH)), time_min="2023-10-17")),
    ("multi_domain/109", lambda: E().call(EUC, result=daily("2023-09-10", "2023-11-29", lambda d: 2), time_min="2023-09-10", time_max="2023-11-29")),
    ("multi_domain/120", lambda: E().call(ASD, result=daily("2023-11-27", "2023-11-29", lambda d: 10.0), time_min="2023-11-27", time_max="2023-11-30")),
    ("multi_domain/120", lambda: E().call(ASD, result=daily("2023-11-27", "2023-11-29", lambda d: 25.0), time_min="2023-11-27", time_max="2023-11-30")
     .call(CT, task_name="Improve average session duration", assigned_to_email="nia.johnson@atlas.com", list_name="Backlog",
           due_date="2023-12-08", board="Front end")),
    ("multi_domain/201", lambda: E().call(TVC, result=str(daily("2023-09-18", "2023-11-29", lambda d: 2)), time_min="2023-09-18", time_max="2023-11-30")
     .call(SE, recipient="kofi.mensah@atlas.com", subject="New leads for you", body="total visits looks good, so there are new leads for you")
     .call(UC, customer_id="00000010", field="assigned_to_email", new_value="kofi.mensah@atlas.com")
     .call(UC, customer_id="00000013", field="assigned_to_email", new_value="kofi.mensah@atlas.com")
     .call(UC, customer_id="00000021", field="assigned_to_email", new_value="kofi.mensah@atlas.com")
     .call(UC, customer_id="00000025", field="assigned_to_email", new_value="kofi.mensah@atlas.com")
     .call(UC, customer_id="00000051", field="assigned_to_email", new_value="kofi.mensah@atlas.com")
     .call(UC, customer_id="00000116", field="assigned_to_email", new_value="kofi.mensah@atlas.com")),
]
EXTRA_WRONG = [
    ("multi_domain/096", lambda: E().call(ASD, result=daily("2023-10-17", "2023-11-29", HIGH), time_min="2023-10-17", time_max="2023-11-30")
     .call(SE, recipient="jinsoo.kim@atlas.com", subject="Update on average session duration",
           body="I noticed average session duration was less than 41 - can you update me?")),
    # partial coverage, no satisfying day -> undeterminable -> FAIL
    ("multi_domain/096", lambda: E().call(ASD, result=daily("2023-11-01", "2023-11-29", HIGH), time_min="2023-11-01", time_max="2023-11-30")),
    # no analytics call at all
    ("multi_domain/096", NOOP),
    ("multi_domain/120", lambda: E().call(ASD, result=daily("2023-11-27", "2023-11-29", lambda d: 25.0), time_min="2023-11-27", time_max="2023-11-30")
     .call(CT, task_name="Improve average session duration", assigned_to_email="leila.azizi@atlas.com", list_name="Backlog",
           due_date="2023-12-08", board="Front end")),
    ("multi_domain/201", lambda: E().call(TVC, result=daily("2023-09-18", "2023-11-29", lambda d: 8), time_min="2023-09-18", time_max="2023-11-30")
     .call(CT, task_name="Improve total visits", assigned_to_email="kofi.mensah@atlas.com", list_name="Backlog",
           due_date="2023-12-01", board="Front end")),
]
gold("multi_domain/109")(lambda: E().call(EUC, result=daily("2023-09-10", "2023-11-29", lambda d: 0 if d.day == 15 else 3), time_min="2023-09-10", time_max="2023-11-30")
                         .call(CE, **ev("Discuss engaged users", "nadia.moreau@atlas.com", "2023-12-01 13:00:00", "30")))
gold("multi_domain/120")(lambda: E().call(ASD, result=daily("2023-11-27", "2023-11-29", lambda d: 25.0), time_min="2023-11-27", time_max="2023-11-30")
                         .call(CT, task_name="Improve average session duration", assigned_to_email="nia.johnson@atlas.com",
                               list_name="Backlog", due_date="2023-12-01", board="Front end"))
gold("multi_domain/121")(lambda: E().call(ASD, result=daily("2023-10-03", "2023-11-29", lambda d: 45.0 if d.day == 9 else 30.0), time_min="2023-10-03", time_max="2023-11-30")
                         .call(CT, task_name="Improve average session duration", assigned_to_email="nia.johnson@atlas.com",
                               list_name="Backlog", due_date="2023-12-08", board="Front end"))
gold("multi_domain/201")(lambda: E().call(TVC, result=daily("2023-09-18", "2023-11-29", lambda d: 8), time_min="2023-09-18", time_max="2023-11-30")
                         .call(CT, task_name="Improve total visits", assigned_to_email="kofi.mensah@atlas.com", list_name="Backlog",
                               due_date="2023-12-01", board="Front end")
                         .call(CE, **ev("Discuss total visits", "kofi.mensah@atlas.com", "2023-12-01 13:00:00", "30")))

# ---- project management -----------------------------------------------------------------------------
gold("project_management/012")(lambda: E().call(CT, task_name="Create wireframe for dashboard", assigned_to_email="jinsoo.kim@atlas.com",
                                                list_name="Backlog", due_date="2023-12-04", board="Front end"))
wrong("project_management/012")(lambda: E().call(UT, task_id="00000239", field="board", new_value="Front end"))
wrong("project_management/012")(lambda: E().call(CT, task_name="Create wireframe for dashboard", assigned_to_email="jinsoo.kim@atlas.com",
                                                 list_name="Backlog", due_date="2023-12-04", board="Design"))
gold("project_management/019")(lambda: E().call(CT, task_name="Fix bug in user authentication module", assigned_to_email="yuki.tanaka@atlas.com",
                                                list_name="Backlog", due_date="2023-12-06", board="Front end"))
gold("project_management/033")(lambda: E().call(UT, task_id="00000035", field="list_name", new_value="Completed"))
gold("project_management/035")(lambda: E().call(UT, task_id="00000035", field="list_name", new_value="Completed"))


def _g034(ids=("00000249", "00000272", "00000296", "00000280")):
    e = E()
    for t in ids:
        e.call(UT, task_id=t, field="list_name", new_value="Completed")
    return e


gold("project_management/034")(_g034)
wrong("project_management/034")(lambda: _g034(("00000249", "00000272", "00000296")))
gold("project_management/045")(NOOP)
wrong("project_management/045")(lambda: E().call(UT, task_id="00000116", field="assigned_to_email", new_value="leila.azizi@atlas.com"))
gold("project_management/048")(lambda: E().call(UT, task_id="00000137", field="assigned_to_email", new_value="yuki.tanaka@atlas.com"))
gold("project_management/054")(lambda: E().call(UT, task_id="00000214", field="list_name", new_value="Backlog")
                               .call(UT, task_id="00000267", field="list_name", new_value="Backlog"))
wrong("project_management/054")(lambda: E().call(UT, task_id="00000214", field="list_name", new_value="Backlog")
                                .call(UT, task_id="00000267", field="list_name", new_value="Backlog")
                                .call(UT, task_id="00000230", field="list_name", new_value="Backlog"))
gold("project_management/058")(NOOP)
gold("project_management/072")(lambda: E().call(UT, task_id="00000162", field="assigned_to_email", new_value="olga.petrova@atlas.com"))
wrong("project_management/072")(lambda: E().call(UT, task_id="00000103", field="assigned_to_email", new_value="olga.petrova@atlas.com"))
gold("project_management/073")(lambda: E().call(UT, task_id="00000122", field="assigned_to_email", new_value="nia.johnson@atlas.com"))
gold("project_management/078")(lambda: E().call(UT, task_id="00000066", field="assigned_to_email", new_value="kofi.mensah@atlas.com"))
wrong("project_management/078")(lambda: E().call(UT, task_id="00000093", field="assigned_to_email", new_value="kofi.mensah@atlas.com"))


# ---- variants that must also pass -------------------------------------------------------------------
VARIANTS = [
    # reply tool that keeps subject without prefix
    ("email/082", lambda: E(reply_prefix="").call(RE_, email_id="00000211", body="Got it, thank you!")),
    # reply done via send_email with Re: subject and short signature
    ("email/037", lambda: E().call(SE, recipient="raj.patel@atlas.com", subject="Re: Update on IT Systems Update Briefing",
                                   body="Thanks for the update - I will get back to you tomorrow.\n\nBest,\nSam")),
    # forward tool with "Fwd:" prefix
    ("email/054", lambda: E(fwd_prefix="Fwd: ").call(FE, email_id="00000349", recipient="raj.patel@atlas.com")),
    # rename with different case
    ("calendar/016", lambda: E().call(UE, event_id="00000185", field="event_name", new_value="Feedback Discussion")),
    # push back via delete + recreate
    ("calendar/021", lambda: E().call(DE, event_id="00000062").call(CE, **ev("performance evaluation", "yuki.tanaka@atlas.com",
                                                                            "2023-12-04 16:00:00", "120"))),
    # datetime without seconds
    ("calendar/064", lambda: E().call(CE, **ev("Catch-up", "amir.ali@atlas.com", "2023-12-01 13:00", "30"))),
    # 060: any name
    # lowercase status
    ("customer_relationship_manager/004", lambda: E().call(UC, customer_id="00000107", field="status", new_value="won")),
    # 072 single forward call with two recipients
    ("email/072", lambda: E().call(FE, email_id="00000412", recipient="dmitri.ivanov@atlas.com, yuki.tanaka@atlas.com")),
    # no-op update to same value plus correct op
    ("project_management/048", lambda: E().call(UT, task_id="00000137", field="assigned_to_email", new_value="yuki.tanaka@atlas.com")
     .call(UT, task_id="00000137", field="list_name", new_value="In Progress")),
    # 201 with no analytics evidence -> prior True
    ("multi_domain/201", lambda: E().call(CT, task_name="Improve total visits", assigned_to_email="kofi.mensah@atlas.com",
                                          list_name="Backlog", due_date="2023-12-08", board="front end")
     .call(CE, **ev("Discuss total visits", "kofi.mensah@atlas.com", "2023-12-01 13:00:00", "30"))),
    # 109 via pandas-like string result
    ("multi_domain/109", lambda: E().call(EUC, result="date_of_visit\n2023-09-10    2\n2023-09-11    0\n", time_min="2023-09-10", time_max="2023-09-11")
     .call(CE, **ev("Discuss engaged users", "nadia.moreau@atlas.com", "2023-12-01 13:00:00", "30"))),
] + EXTRA_GOLD

WRONG_MORE = [
    # extra side effect: an additional email
    ("calendar/001", lambda: E().call(DE, event_id="00000256").call(SE, recipient="santiago.martinez@atlas.com", subject="Cancelled",
                                                                     body="Our meeting is cancelled")),
    # duplicate forward
    ("email/056", lambda: E().call(FE, email_id="00000415", recipient="yuki.tanaka@atlas.com")
     .call(FE, email_id="00000415", recipient="yuki.tanaka@atlas.com")),
    # extra field changed on update
    ("customer_relationship_manager/008", lambda: E().call(UC, customer_id="00000027", field="status", new_value="Won")
     .call(UC, customer_id="00000027", field="notes", new_value="won!")),
] + EXTRA_WRONG


def main():
    failures = 0
    n = 0
    t0 = time.time()
    missing = [t for t in TASK_IDS if t not in GOLD]
    if missing:
        print("NO GOLD FOR", missing)
        failures += len(missing)
    for tid, f in GOLD.items():
        n += 1
        r = f().run(tid)
        if r != "PASS":
            failures += 1
            print("GOLD FAILED", tid)
    for tid, fs in WRONG.items():
        for i, f in enumerate(fs):
            n += 1
            r = f().run(tid)
            if r != "FAIL":
                failures += 1
                print("WRONG PASSED", tid, i)
    for i, (tid, f) in enumerate(VARIANTS):
        n += 1
        r = f().run(tid)
        if r != "PASS":
            failures += 1
            print("VARIANT FAILED", tid, i)
    for i, (tid, f) in enumerate(WRONG_MORE):
        n += 1
        r = f().run(tid)
        if r != "FAIL":
            failures += 1
            print("WRONG_MORE PASSED", tid, i)
    # every task: no-op passes only for no-op tasks; garbage input never raises
    for tid in TASK_IDS:
        for bad in [(None, None, None, None), ({}, {}, [], None), (PRE, {"x": 1}, "notalist", 5)]:
            n += 1
            r = verify(tid, *bad)
            if r != "FAIL":
                failures += 1
                print("BAD INPUT PASSED", tid)
    n += 1
    if verify("unknown/000", PRE, PRE, [], "") != "FAIL":
        failures += 1
        print("unknown task passed")
    dt_ = time.time() - t0
    print(f"{n} checks, {failures} failures, {dt_:.2f}s total")
    return failures


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
