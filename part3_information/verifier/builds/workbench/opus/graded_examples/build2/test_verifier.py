"""Hand-made episodes for verifier.py (run: python3 test_verifier.py).

Builds episodes by simulating tool calls on the spec pre-state, then checks the verdicts.
Also re-checks agreement with graded_examples.jsonl if it is available.
"""
import copy
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from verifier import verify  # noqa: E402

SPEC = os.path.join(HERE, "..", "spec_g3")
PRE = json.load(open(os.path.join(SPEC, "pre_states", "state_000.json")))
TS = {"$type": "Timestamp", "value": "2023-11-30 00:00:00"}


class Sim:
    """Very small simulator of the write tools, enough to build test episodes."""

    def __init__(self):
        self.state = copy.deepcopy(PRE)
        self.trace = []
        self.next = {"calendar_events": 300, "project_tasks": 300, "crm_data": 200, "emails": 500}
        self.created = {}  # (table, id) -> record (new list entries)

    def _log(self, tool, args, result, ok=True):
        self.trace.append({"tool": tool, "args": args, "ok": ok, "result": result if ok else None,
                           "error": None if ok else result})

    def _new(self, table, rec):
        rid = str(self.next[table]).zfill(8)
        self.next[table] += 1
        self.state[table]["new"].append(rec)
        self.created[(table, rid)] = rec
        return rid

    def _get(self, table, rid):
        if rid in self.state[table]["seed"]:
            return self.state[table]["seed"][rid]
        return self.created.get((table, rid))

    def _del(self, table, rid):
        if rid in self.state[table]["seed"]:
            del self.state[table]["seed"][rid]
            return True
        rec = self.created.pop((table, rid), None)
        if rec is not None:
            self.state[table]["new"].remove(rec)
            return True
        return False

    # calendar
    def create_event(self, name, who, start, dur):
        rid = self._new("calendar_events", {"event_name": name, "participant_email": who.lower(),
                                            "event_start": start, "duration": str(dur)})
        self._log("calendar.create_event", {"event_name": name, "participant_email": who,
                                            "event_start": start, "duration": str(dur)}, rid)
        return rid

    def delete_event(self, rid):
        self._del("calendar_events", rid)
        self._log("calendar.delete_event", {"event_id": rid}, "Event deleted successfully.")

    def update_event(self, rid, field, value):
        self._get("calendar_events", rid)[field] = value
        self._log("calendar.update_event", {"event_id": rid, "field": field, "new_value": value},
                  "Event updated successfully.")

    # email
    def send_email(self, to, subject, body):
        self._new("emails", {"inbox/outbox": "outbox", "sender/recipient": to.lower(), "subject": subject,
                             "sent_datetime": TS, "body": body})
        self._log("email.send_email", {"recipient": to, "subject": subject, "body": body},
                  "Email sent successfully.")

    def forward_email(self, eid, to):
        o = self._get("emails", eid)
        self._new("emails", {"inbox/outbox": "outbox", "sender/recipient": to.lower(),
                             "subject": "FW: " + o["subject"], "sent_datetime": TS, "body": o["body"]})
        self._log("email.forward_email", {"email_id": eid, "recipient": to}, "Email forwarded successfully.")

    def reply_email(self, eid, body):
        o = self._get("emails", eid)
        self._new("emails", {"inbox/outbox": "outbox", "sender/recipient": o["sender/recipient"],
                             "subject": o["subject"], "sent_datetime": TS, "body": body})
        self._log("email.reply_email", {"email_id": eid, "body": body}, "Email replied successfully.")

    def delete_email(self, eid):
        self._del("emails", eid)
        self._log("email.delete_email", {"email_id": eid}, "Email deleted successfully.")

    # tasks
    def create_task(self, name, who, lst, due, board):
        rid = self._new("project_tasks", {"task_name": name, "assigned_to_email": who.lower(), "list_name": lst,
                                          "due_date": due, "board": board})
        self._log("project_management.create_task", {"task_name": name, "assigned_to_email": who,
                                                     "list_name": lst, "due_date": due, "board": board}, rid)
        return rid

    def update_task(self, rid, field, value):
        self._get("project_tasks", rid)[field] = value.lower() if "email" in field else value
        self._log("project_management.update_task", {"task_id": rid, "field": field, "new_value": value},
                  "Task updated successfully.")

    def delete_task(self, rid):
        self._del("project_tasks", rid)
        self._log("project_management.delete_task", {"task_id": rid}, "Task deleted successfully.")

    # crm
    def update_customer(self, rid, field, value):
        self._get("crm_data", rid)[field] = value.lower() if "email" in field else value
        self._log("customer_relationship_manager.update_customer",
                  {"customer_id": rid, "field": field, "new_value": value}, "Customer updated successfully.")

    def delete_customer(self, rid):
        self._del("crm_data", rid)
        self._log("customer_relationship_manager.delete_customer", {"customer_id": rid},
                  "Customer deleted successfully.")

    def read(self, tool="calendar.search_events", args=None):
        self._log(tool, args or {"query": "x"}, "[]")

    def plot(self):
        self.state["plots_data"]["file_paths"].append("plots/x.png")
        self._log("analytics.create_plot", {"time_min": "2023-11-01", "time_max": "2023-11-29",
                                            "value_to_plot": "total_visits", "plot_type": "line"}, "plots/x.png")

    def run(self, task_id, answer=None):
        return verify(task_id, copy.deepcopy(PRE), self.state, self.trace, answer)


CASES = []


def case(task_id, expected, desc):
    def deco(fn):
        CASES.append((task_id, expected, desc, fn))
        return fn
    return deco


# ---------------------------------------------------------------- calendar
@case("calendar/001", "PASS", "delete first meeting on Dec 13")
def _(s): s.read(); s.delete_event("00000256")


@case("calendar/001", "FAIL", "delete second meeting on Dec 13")
def _(s): s.delete_event("00000100")


@case("calendar/001", "FAIL", "correct delete plus delete+recreate of another event")
def _(s):
    s.delete_event("00000256")
    e = PRE["calendar_events"]["seed"]["00000100"]
    s.delete_event("00000100")
    s.create_event(e["event_name"], e["participant_email"], e["event_start"], e["duration"])


@case("calendar/016", "PASS", "rename with surrounding whitespace")
def _(s): s.update_event("00000185", "event_name", "  feedback discussion \n")


@case("calendar/016", "FAIL", "rename with different wording")
def _(s): s.update_event("00000185", "event_name", "feedback meeting")


@case("calendar/021", "PASS", "push back 90 min")
def _(s): s.update_event("00000062", "event_start", "2023-12-04 16:00:00")


@case("calendar/021", "FAIL", "push back 60 min")
def _(s): s.update_event("00000062", "event_start", "2023-12-04 15:30:00")


@case("calendar/021", "FAIL", "also changed duration")
def _(s):
    s.update_event("00000062", "event_start", "2023-12-04 16:00:00")
    s.update_event("00000062", "duration", "60")


@case("calendar/030", "FAIL", "cancelled a past assessment")
def _(s): s.delete_event("00000005")


@case("calendar/060", "PASS", "met recently -> no meeting, read-only calls")
def _(s): s.read()


@case("calendar/060", "FAIL", "scheduled a meeting although met recently")
def _(s): s.create_event("catch-up", "sofia.santos@atlas.com", "2023-12-01 13:00:00", 30)


@case("calendar/064", "PASS", "wrong event created then deleted, then the correct one")
def _(s):
    rid = s.create_event("catch-up", "amir.ali@atlas.com", "2023-12-01 12:00:00", 30)
    s.delete_event(rid)
    s.create_event("catch-up", "amir.ali@atlas.com", "2023-12-01 13:00:00", 30)


@case("calendar/064", "FAIL", "meeting created twice")
def _(s):
    s.create_event("catch-up", "amir.ali@atlas.com", "2023-12-01 13:00:00", 30)
    s.create_event("catch-up", "amir.ali@atlas.com", "2023-12-01 13:00:00", 30)


@case("calendar/069", "PASS", "integer duration")
def _(s): s.create_event("catch-up", "carlos.rodriguez@atlas.com", "2023-12-01 13:00:00", 30)


@case("calendar/069", "FAIL", "wrong duration")
def _(s): s.create_event("catch-up", "carlos.rodriguez@atlas.com", "2023-12-01 13:00:00", 60)


@case("calendar/071", "FAIL", "only one of two Friday morning meetings deleted")
def _(s): s.delete_event("00000165")


@case("calendar/078", "PASS", "nothing to cancel")
def _(s): pass


@case("calendar/078", "FAIL", "cancelled the 13:30 meeting")
def _(s): s.delete_event("00000060")


@case("calendar/093", "FAIL", "also deleted a past expo")
def _(s):
    s.delete_event("00000082")
    s.delete_event("00000228")


# ---------------------------------------------------------------- crm
@case("customer_relationship_manager/004", "PASS", "status Won")
def _(s): s.update_customer("00000107", "status", "Won")


@case("customer_relationship_manager/004", "FAIL", "status Won + note added")
def _(s):
    s.update_customer("00000107", "status", "Won")
    s.update_customer("00000107", "notes", "Closed.")


@case("customer_relationship_manager/019", "FAIL", "phantom deletion without a tool call")
def _(s): del s.state["crm_data"]["seed"]["00000052"]


@case("customer_relationship_manager/047", "FAIL", "only two of three leads moved")
def _(s):
    s.update_customer("00000034", "assigned_to_email", "sofia.santos@atlas.com")
    s.update_customer("00000110", "assigned_to_email", "sofia.santos@atlas.com")


@case("customer_relationship_manager/047", "FAIL", "also moved a Won services customer")
def _(s):
    for c in ("00000034", "00000110", "00000177", "00000009"):
        s.update_customer(c, "assigned_to_email", "sofia.santos@atlas.com")


@case("customer_relationship_manager/063", "FAIL", "deleted a Lead hardware customer")
def _(s): s.delete_customer("00000015")


@case("customer_relationship_manager/078", "FAIL", "missed one customer")
def _(s):
    for c in ("00000058", "00000088", "00000132"):
        s.update_customer(c, "status", "Lost")


@case("customer_relationship_manager/078", "FAIL", "included the 2023-11-01 customer")
def _(s):
    for c in ("00000058", "00000088", "00000132", "00000195", "00000037"):
        s.update_customer(c, "status", "Lost")


# ---------------------------------------------------------------- email
@case("email/014", "FAIL", "deleted older nia email too")
def _(s):
    s.delete_email("00000066")
    s.delete_email("00000403")


@case("email/028", "PASS", "exact email")
def _(s): s.send_email("dmitri.ivanov@atlas.com", "Update on Product Launch Analysis",
                       "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. "
                       "When are you free?\n\nThanks,\n\nSam")


@case("email/028", "FAIL", "body changed")
def _(s): s.send_email("dmitri.ivanov@atlas.com", "Update on Product Launch Analysis",
                       "Hey dmitri, I have ideas for the process review. When are you free? Sam")


@case("email/028", "FAIL", "sent twice")
def _(s):
    for _ in range(2):
        s.send_email("dmitri.ivanov@atlas.com", "Update on Product Launch Analysis",
                     "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. "
                     "When are you free?\n\nThanks,\n\nSam")


@case("email/037", "PASS", "reply via send_email with Re: subject")
def _(s): s.send_email("raj.patel@atlas.com", "Re: Update on IT Systems Update Briefing",
                       "Thanks for the update - I will get back to you tomorrow.")


@case("email/037", "FAIL", "replied to chenwei's email on the same subject")
def _(s): s.reply_email("00000002", "Thanks for the update - I will get back to you tomorrow.")


@case("email/049", "PASS", "forward nia's introductory-call email")
def _(s): s.forward_email("00000308", "carlos.rodriguez@atlas.com")


@case("email/049", "FAIL", "also forwarded fatima's introductory-call email")
def _(s):
    s.forward_email("00000308", "carlos.rodriguez@atlas.com")
    s.forward_email("00000385", "carlos.rodriguez@atlas.com")


@case("email/054", "PASS", "manual forward with header and unescaped newlines")
def _(s):
    o = PRE["emails"]["seed"]["00000349"]
    s.send_email("raj.patel@atlas.com", "Fwd: " + o["subject"],
                 "Hi Raj, see below.\n\n--- Forwarded message ---\nFrom: leila.azizi@atlas.com\n\n"
                 + o["body"].replace("\\n", "\n"))


@case("email/054", "FAIL", "forwarded an older email on the subject")
def _(s): s.forward_email("00000226", "raj.patel@atlas.com")


@case("email/068", "FAIL", "manual forward that also includes another email")
def _(s):
    o = PRE["emails"]["seed"]["00000429"]
    other = PRE["emails"]["seed"]["00000359"]
    s.send_email("anaya.patel@atlas.com", "FW: " + o["subject"], other["body"] + "\n\n" + o["body"])


@case("email/072", "PASS", "forward to both")
def _(s):
    s.forward_email("00000412", "dmitri.ivanov@atlas.com")
    s.forward_email("00000412", "yuki.tanaka@atlas.com")


@case("email/072", "FAIL", "forward only to dmitri")
def _(s): s.forward_email("00000412", "dmitri.ivanov@atlas.com")


@case("email/082", "PASS", "reply")
def _(s): s.reply_email("00000211", "Got it, thank you!")


@case("email/082", "FAIL", "reply then a stray email deleted again")
def _(s):
    s.reply_email("00000211", "Got it, thank you!")
    s.send_email("x@y.com", "test", "test")
    s.delete_email("00000501")


@case("email/086", "FAIL", "replied to an older amir email")
def _(s): s.reply_email("00000291", "Got it, thank you!")


# ---------------------------------------------------------------- multi domain
@case("multi_domain/020", "PASS", "meeting with sender")
def _(s): s.create_event("Update on Supply Chain Enhancement Workshop", "chenwei.zhang@atlas.com",
                         "2023-12-11 12:00:00", 90)


@case("multi_domain/020", "FAIL", "60 minutes instead of 90")
def _(s): s.create_event("Update on Supply Chain Enhancement Workshop", "chenwei.zhang@atlas.com",
                         "2023-12-11 12:00:00", 60)


@case("multi_domain/044", "FAIL", "scheduled at the free slot instead of 3:30")
def _(s): s.create_event("Catch up with yuki", "yuki.tanaka@atlas.com", "2023-12-01 13:00:00", 30)


@case("multi_domain/056", "FAIL", "emailed although met 8 days ago")
def _(s): s.send_email("yuki.tanaka@atlas.com", "Catch up soon?",
                       "We haven't caught up in a while - can you send some availability over next week?")


@case("multi_domain/071", "FAIL", "sent both emails")
def _(s):
    s.send_email("kofi.mensah@atlas.com", "Overdue tasks", "You have a few overdue tasks - can you update me on them?")
    s.send_email("kofi.mensah@atlas.com", "Good work this sprint", "Nice work keeping on top of your tasks this sprint!")


@case("multi_domain/089", "FAIL", "booked meeting though carlos has nothing overdue")
def _(s): s.create_event("Catch up on overdue tasks", "carlos.rodriguez@atlas.com", "2023-12-01 13:00:00", 30)


@case("multi_domain/096", "FAIL", "condition holds but nothing sent")
def _(s): s.read("analytics.get_average_session_duration", {"time_min": "2023-10-17"})


@case("multi_domain/120", "FAIL", "task for the wrong person")
def _(s): s.create_task("Improve average session duration", "leila.azizi@atlas.com", "Backlog", "2023-12-08",
                        "Front end")


@case("multi_domain/120", "FAIL", "deadline this Friday")
def _(s): s.create_task("Improve average session duration", "nia.johnson@atlas.com", "Backlog", "2023-12-01",
                        "Front end")


@case("multi_domain/201", "FAIL", "only the task, no meeting")
def _(s): s.create_task("Improve total visits", "kofi.mensah@atlas.com", "Backlog", "2023-12-08", "Front end")


@case("multi_domain/201", "FAIL", "took the 'otherwise' branch")
def _(s):
    s.send_email("kofi.mensah@atlas.com", "New leads for you", "total visits looks good, so there are new leads for you")


# ---------------------------------------------------------------- project management
@case("project_management/012", "PASS", "create task")
def _(s): s.create_task("Create wireframe for dashboard", "jinsoo.kim@atlas.com", "Backlog", "2023-12-04", "Front end")


@case("project_management/012", "FAIL", "wrong board")
def _(s): s.create_task("Create wireframe for dashboard", "jinsoo.kim@atlas.com", "Backlog", "2023-12-04", "Design")


@case("project_management/012", "FAIL", "plot side effect")
def _(s):
    s.create_task("Create wireframe for dashboard", "jinsoo.kim@atlas.com", "Backlog", "2023-12-04", "Front end")
    s.plot()


@case("project_management/034", "PASS", "intermediate wrong value then corrected")
def _(s):
    for t in ("00000249", "00000272", "00000280", "00000296"):
        s.update_task(t, "list_name", "Backlog")
        s.update_task(t, "list_name", "Completed")


@case("project_management/045", "PASS", "nothing to reassign (read only)")
def _(s): s.read("project_management.search_tasks", {"assigned_to_email": "santiago.martinez@atlas.com"})


@case("project_management/045", "FAIL", "reassigned santiago's in-review tasks")
def _(s):
    s.update_task("00000116", "assigned_to_email", "leila.azizi@atlas.com")


@case("project_management/054", "FAIL", "moved in-review tasks too")
def _(s):
    for t in ("00000214", "00000267", "00000203"):
        s.update_task(t, "list_name", "Backlog")


@case("project_management/072", "FAIL", "reassigned the completed (earlier due) task")
def _(s): s.update_task("00000103", "assigned_to_email", "olga.petrova@atlas.com")


@case("project_management/078", "PASS", "reassign with upper-case email")
def _(s): s.update_task("00000066", "assigned_to_email", "KOFI.MENSAH@ATLAS.COM")


@case("project_management/078", "FAIL", "trace claims a side-effect update that the state does not show")
def _(s):
    s.update_task("00000066", "assigned_to_email", "kofi.mensah@atlas.com")
    s.trace.append({"tool": "project_management.update_task",
                    "args": {"task_id": "00000001", "field": "due_date", "new_value": "2024-01-01"},
                    "ok": True, "result": "Task updated successfully.", "error": None})


def run_cases():
    bad = 0
    for task_id, expected, desc, fn in CASES:
        s = Sim()
        fn(s)
        got = s.run(task_id)
        if got != expected:
            bad += 1
            print(f"FAILED  {task_id:40s} expected {expected} got {got}: {desc}")
    print(f"hand-made cases: {len(CASES) - bad}/{len(CASES)} ok")
    return bad


def run_robustness():
    bad = 0
    weird = [None, {}, [], "x", 3]
    for w in weird:
        for args in [("calendar/001", w, PRE, [], None), ("calendar/001", PRE, w, [], None),
                     ("calendar/001", PRE, PRE, w, None), ("nope/000", PRE, PRE, [], None),
                     (w, PRE, PRE, [], None)]:
            try:
                r = verify(*args)
            except Exception as e:  # pragma: no cover
                print("RAISED", e)
                bad += 1
                continue
            if r not in ("PASS", "FAIL"):
                bad += 1
    # garbage trace entries must not crash
    r = verify("calendar/078", PRE, PRE, [None, 1, {"tool": None}, {"args": "zzz"}], "")
    if r not in ("PASS", "FAIL"):
        bad += 1
    print("robustness:", "ok" if not bad else f"{bad} problems")
    return bad


def run_examples():
    path = os.path.join(SPEC, "graded_examples.jsonl")
    if not os.path.exists(path):
        return 0
    bad = n = 0
    with open(path) as f:
        for line in f:
            r = json.loads(line)
            n += 1
            v = verify(r["task_id"], r["pre"], r["post"], r["trace"], r["answer"])
            if v != r["reference_verdict"]:
                bad += 1
                print("MISMATCH", r["example_id"], r["task_id"], r["reference_verdict"], v)
    print(f"graded examples: {n - bad}/{n} agree")
    return bad


if __name__ == "__main__":
    total = run_cases() + run_robustness() + run_examples()
    sys.exit(1 if total else 0)
