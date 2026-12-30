"""Hand-made episodes for verifier.py.

A tiny simulator applies tool calls to a copy of the pre state (mutating `seed`,
appending to `new`) and records a trace; each episode states the verdict we expect.
Run:  python3 test_verifier.py
"""

import copy
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import verifier as V  # noqa: E402

SPEC = os.path.join(HERE, "..", "spec")
PRE = json.load(open(os.path.join(SPEC, "pre_states", "state_000.json")))

TBL = {"calendar": ("calendar_events", "event_id"), "crm": ("crm_data", "customer_id"),
       "email": ("emails", "email_id"), "pm": ("project_tasks", "task_id")}


class Sim:
    def __init__(self, reply_subject="Re: {s}", fwd_subject="FW: {s}", empty_reply_subject=False):
        self.state = copy.deepcopy(PRE)
        self.trace = []
        self.reply_subject = reply_subject
        self.fwd_subject = fwd_subject
        self.empty_reply_subject = empty_reply_subject

    # helpers
    def _tbl(self, k):
        return self.state[TBL[k][0]]

    def _all(self, k):
        t = self._tbl(k)
        return list(t["seed"].values()) + list(t["new"])

    def _find(self, k, rid):
        t = self._tbl(k)
        if rid in t["seed"]:
            return t["seed"][rid]
        for r in t["new"]:
            if r[TBL[k][1]] == rid:
                return r
        return None

    def _remove(self, k, rid):
        t = self._tbl(k)
        if rid in t["seed"]:
            del t["seed"][rid]
            return True
        for i, r in enumerate(t["new"]):
            if r[TBL[k][1]] == rid:
                del t["new"][i]
                return True
        return False

    def _new_id(self, k):
        ids = [int(r[TBL[k][1]]) for r in self._all(k)]
        return str(max(ids) + 1).zfill(8)

    def _log(self, tool, args, result):
        self.trace.append({"tool": tool, "args": args, "ok": True, "result": result, "error": None})
        return result

    # calendar
    def create_event(self, name, who, start, duration):
        eid = self._new_id("calendar")
        self._tbl("calendar")["new"].append({"event_id": eid, "event_name": name, "participant_email": who,
                                             "event_start": start, "duration": str(duration)})
        return self._log("calendar.create_event", {"event_name": name, "participant_email": who,
                                                   "event_start": start, "duration": str(duration)}, eid)

    def delete_event(self, eid):
        ok = self._remove("calendar", eid)
        return self._log("calendar.delete_event", {"event_id": eid},
                         "Event deleted successfully." if ok else "Event not found.")

    def update_event(self, eid, field, value):
        self._find("calendar", eid)[field] = value
        return self._log("calendar.update_event", {"event_id": eid, "field": field, "new_value": value},
                         "Event updated successfully.")

    # email
    def send_email(self, to, subject, body, log=True):
        eid = self._new_id("email")
        self._tbl("email")["new"].append({"email_id": eid, "inbox/outbox": "outbox", "sender/recipient": to,
                                          "subject": subject, "sent_datetime": "2023-11-30 00:00:00",
                                          "body": body})
        if log:
            self._log("email.send_email", {"recipient": to, "subject": subject, "body": body},
                      "Email sent successfully.")

    def forward(self, eid, to):
        e = self._find("email", eid)
        self.send_email(to, self.fwd_subject.format(s=e["subject"]), e["body"], log=False)
        return self._log("email.forward_email", {"email_id": eid, "recipient": to}, "Email forwarded successfully.")

    def reply(self, eid, body):
        e = self._find("email", eid)
        subj = "" if self.empty_reply_subject else self.reply_subject.format(s=e["subject"])
        self.send_email(e["sender/recipient"], subj, body, log=False)
        return self._log("email.reply_email", {"email_id": eid, "body": body}, "Email replied successfully.")

    def delete_email(self, eid):
        self._remove("email", eid)
        return self._log("email.delete_email", {"email_id": eid}, "Email deleted successfully.")

    # crm
    def update_customer(self, cid, field, value):
        self._find("crm", cid)[field] = value
        return self._log("customer_relationship_manager.update_customer",
                         {"customer_id": cid, "field": field, "new_value": value}, "Customer updated successfully.")

    def delete_customer(self, cid):
        self._remove("crm", cid)
        return self._log("customer_relationship_manager.delete_customer", {"customer_id": cid},
                         "Customer deleted successfully.")

    # pm
    def create_task(self, name, who, list_name, due, board):
        tid = self._new_id("pm")
        self._tbl("pm")["new"].append({"task_id": tid, "task_name": name, "assigned_to_email": who,
                                       "list_name": list_name, "due_date": due, "board": board})
        return self._log("project_management.create_task", {"task_name": name, "assigned_to_email": who,
                                                            "list_name": list_name, "due_date": due,
                                                            "board": board}, tid)

    def update_task(self, tid, field, value):
        self._find("pm", tid)[field] = value
        return self._log("project_management.update_task", {"task_id": tid, "field": field, "new_value": value},
                         "Task updated successfully.")

    # analytics (results are supplied by the test)
    def analytics(self, fn, tmin, tmax, result):
        args = {}
        if tmin:
            args["time_min"] = tmin
        if tmax:
            args["time_max"] = tmax
        return self._log("analytics." + fn, args, result)


def run(task, sim, answer="Done."):
    return V.verify(task, copy.deepcopy(PRE), sim.state, sim.trace, answer)


CASES = []


def case(task, expected, desc):
    def deco(fn):
        CASES.append((task, expected, desc, fn))
        return fn
    return deco


def S(**kw):
    return Sim(**kw)


# ----------------------------------------------------------------- calendar
@case("calendar/001", "PASS", "delete first Dec 13 meeting")
def _(s): s.delete_event("00000256")
@case("calendar/001", "FAIL", "deleted second Dec 13 meeting")
def _(s): s.delete_event("00000100")
@case("calendar/001", "FAIL", "deleted both")
def _(s): s.delete_event("00000256"); s.delete_event("00000100")
@case("calendar/001", "FAIL", "no action")
def _(s): pass
@case("calendar/016", "PASS", "rename last Dec 8 event")
def _(s): s.update_event("00000185", "event_name", "feedback discussion")
@case("calendar/016", "PASS", "rename with different case")
def _(s): s.update_event("00000185", "event_name", "Feedback Discussion")
@case("calendar/016", "FAIL", "renamed first event")
def _(s): s.update_event("00000236", "event_name", "feedback discussion")
@case("calendar/021", "PASS", "push back yuki 1.5h")
def _(s): s.update_event("00000062", "event_start", "2023-12-04 16:00:00")
@case("calendar/021", "PASS", "push back via delete+recreate")
def _(s):
    s.delete_event("00000062")
    s.create_event("performance evaluation", "yuki.tanaka@atlas.com", "2023-12-04 16:00:00", 120)
@case("calendar/021", "FAIL", "pushed back 1 hour")
def _(s): s.update_event("00000062", "event_start", "2023-12-04 15:30:00")
@case("calendar/030", "PASS", "cancel next YEPA")
def _(s): s.delete_event("00000091")
@case("calendar/030", "FAIL", "cancelled past YEPA")
def _(s): s.delete_event("00000005")
@case("calendar/038", "PASS", "cancel next QSR")
def _(s): s.delete_event("00000121")
@case("calendar/039", "PASS", "cancel next team evaluation")
def _(s): s.delete_event("00000047")
@case("calendar/039", "FAIL", "cancelled past team evaluation")
def _(s): s.delete_event("00000103")
@case("calendar/060", "PASS", "met sofia on Nov 27 -> nothing")
def _(s): pass
@case("calendar/060", "FAIL", "scheduled a meeting anyway")
def _(s): s.create_event("catch-up", "sofia.santos@atlas.com", "2023-12-01 13:00:00", 30)
@case("calendar/064", "PASS", "catch-up with amir at 13:00")
def _(s): s.create_event("catch-up", "amir.ali@atlas.com", "2023-12-01 13:00:00", 30)
@case("calendar/064", "PASS", "catch-up name case variant")
def _(s): s.create_event("Catch-Up", "amir.ali@atlas.com", "2023-12-01 13:00:00", "30")
@case("calendar/064", "FAIL", "wrong slot 17:00")
def _(s): s.create_event("catch-up", "amir.ali@atlas.com", "2023-12-01 17:00:00", 30)
@case("calendar/064", "FAIL", "60 minutes")
def _(s): s.create_event("catch-up", "amir.ali@atlas.com", "2023-12-01 13:00:00", 60)
@case("calendar/064", "FAIL", "meeting plus invite email")
def _(s):
    s.create_event("catch-up", "amir.ali@atlas.com", "2023-12-01 13:00:00", 30)
    s.send_email("amir.ali@atlas.com", "catch-up", "See you at 1pm")
@case("calendar/069", "PASS", "catch-up with carlos")
def _(s): s.create_event("catch-up", "carlos.rodriguez@atlas.com", "2023-12-01 13:00:00", 30)
@case("calendar/069", "FAIL", "nothing")
def _(s): pass
@case("calendar/071", "PASS", "delete two Friday morning meetings")
def _(s): s.delete_event("00000165"); s.delete_event("00000091")
@case("calendar/071", "FAIL", "only one")
def _(s): s.delete_event("00000165")
@case("calendar/071", "FAIL", "also the 12:00 one")
def _(s): s.delete_event("00000165"); s.delete_event("00000091"); s.delete_event("00000237")
@case("calendar/078", "PASS", "no Tuesday meetings after 3 -> nothing")
def _(s): pass
@case("calendar/078", "FAIL", "deleted the 13:30-15:00 meeting")
def _(s): s.delete_event("00000060")
@case("calendar/093", "PASS", "delete future H&W expo")
def _(s): s.delete_event("00000082")
@case("calendar/093", "FAIL", "deleted past ones too")
def _(s):
    for e in ["00000082", "00000228", "00000127"]:
        s.delete_event(e)


# ----------------------------------------------------------------- crm
@case("customer_relationship_manager/004", "PASS", "Quinn Harris won")
def _(s): s.update_customer("00000107", "status", "Won")
@case("customer_relationship_manager/004", "FAIL", "set to Lost")
def _(s): s.update_customer("00000107", "status", "Lost")
@case("customer_relationship_manager/008", "PASS", "Jordan Jones won")
def _(s): s.update_customer("00000027", "status", "Won")
@case("customer_relationship_manager/009", "PASS", "Jamie Davis lead")
def _(s): s.update_customer("00000007", "status", "Lead")
@case("customer_relationship_manager/019", "PASS", "delete Jaden White")
def _(s): s.delete_customer("00000052")
@case("customer_relationship_manager/019", "FAIL", "set lost instead of delete")
def _(s): s.update_customer("00000052", "status", "Lost")
@case("customer_relationship_manager/039", "PASS", "Jamie Martin to sofia")
def _(s): s.update_customer("00000193", "assigned_to_email", "sofia.santos@atlas.com")
@case("customer_relationship_manager/042", "PASS", "all 7 training customers to lena")
def _(s):
    for c in ["00000140", "00000085", "00000186", "00000000", "00000090", "00000002", "00000111"]:
        s.update_customer(c, "assigned_to_email", "lena.schmidt@atlas.com")
@case("customer_relationship_manager/042", "FAIL", "only first 5 (search limit)")
def _(s):
    for c in ["00000140", "00000085", "00000186", "00000000", "00000090"]:
        s.update_customer(c, "assigned_to_email", "lena.schmidt@atlas.com")
@case("customer_relationship_manager/047", "PASS", "all 13 services customers to sofia")
def _(s):
    for c in ["00000009", "00000016", "00000034", "00000039", "00000047", "00000056", "00000059", "00000110",
              "00000112", "00000157", "00000177", "00000190", "00000191"]:
        s.update_customer(c, "assigned_to_email", "sofia.santos@atlas.com")
@case("customer_relationship_manager/052", "PASS", "Jordan Jones to raj")
def _(s): s.update_customer("00000027", "assigned_to_email", "raj.patel@atlas.com")
@case("customer_relationship_manager/052", "FAIL", "also moved the Lead one")
def _(s):
    s.update_customer("00000027", "assigned_to_email", "raj.patel@atlas.com")
    s.update_customer("00000031", "assigned_to_email", "raj.patel@atlas.com")
@case("customer_relationship_manager/063", "PASS", "no qualified hardware -> nothing")
def _(s): pass
@case("customer_relationship_manager/063", "FAIL", "deleted hardware leads")
def _(s): s.delete_customer("00000015")
@case("customer_relationship_manager/071", "PASS", "no stale software proposals -> nothing")
def _(s): pass
@case("customer_relationship_manager/077", "FAIL", "moved Avery Thompson (4.5 weeks)")
def _(s): s.update_customer("00000147", "status", "Lost")
@case("customer_relationship_manager/078", "PASS", "4 stale hardware proposals lost")
def _(s):
    for c in ["00000088", "00000195", "00000132", "00000058"]:
        s.update_customer(c, "status", "Lost")
@case("customer_relationship_manager/078", "FAIL", "missed Taylor Jones (Oct 25)")
def _(s):
    for c in ["00000088", "00000132", "00000058"]:
        s.update_customer(c, "status", "Lost")


# ----------------------------------------------------------------- email
@case("email/014", "PASS", "delete nia Nov 28")
def _(s): s.delete_email("00000066")
@case("email/014", "FAIL", "deleted an older nia email too")
def _(s): s.delete_email("00000066"); s.delete_email("00000403")
@case("email/017", "PASS", "delete nadia Nov 26 + Nov 29")
def _(s): s.delete_email("00000070"); s.delete_email("00000479")
@case("email/017", "FAIL", "only Nov 29")
def _(s): s.delete_email("00000479")
BODY028 = ("Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. "
           "When are you free?\n\nThanks,\n\nSam")
@case("email/028", "PASS", "send exact email")
def _(s): s.send_email("dmitri.ivanov@atlas.com", "Update on Product Launch Analysis", BODY028)
@case("email/028", "PASS", "literal \\n escapes and capitalised name")
def _(s): s.send_email("dmitri.ivanov@atlas.com", "Update on Product Launch Analysis",
                       BODY028.replace("\n", "\\n").replace("dmitri", "Dmitri"))
@case("email/028", "FAIL", "wrong subject")
def _(s): s.send_email("dmitri.ivanov@atlas.com", "Process review", BODY028)
@case("email/028", "FAIL", "sent twice")
def _(s):
    s.send_email("dmitri.ivanov@atlas.com", "Update on Product Launch Analysis", BODY028)
    s.send_email("dmitri.ivanov@atlas.com", "Update on Product Launch Analysis", BODY028)
@case("email/037", "PASS", "reply to raj")
def _(s): s.reply("00000001", "Thanks for the update - I will get back to you tomorrow.")
@case("email/037", "PASS", "reply, env leaves subject empty -> trace fallback")
def _(s):
    s.empty_reply_subject = True
    s.reply("00000001", "Thanks for the update - I will get back to you tomorrow.")
@case("email/037", "FAIL", "replied to raj's other email")
def _(s): s.reply("00000143", "Thanks for the update - I will get back to you tomorrow.")
@case("email/049", "PASS", "forward nia Nov 21 to carlos")
def _(s): s.forward("00000308", "carlos.rodriguez@atlas.com")
@case("email/049", "FAIL", "also forwarded fatima ones")
def _(s):
    s.forward("00000308", "carlos.rodriguez@atlas.com")
    s.forward("00000385", "carlos.rodriguez@atlas.com")
@case("email/054", "PASS", "forward latest to raj")
def _(s): s.forward("00000349", "raj.patel@atlas.com")
@case("email/054", "FAIL", "forwarded luis's older one")
def _(s): s.forward("00000226", "raj.patel@atlas.com")
@case("email/056", "PASS", "forward to yuki")
def _(s): s.forward("00000415", "yuki.tanaka@atlas.com")
@case("email/068", "PASS", "forward akira latest to anaya")
def _(s): s.forward("00000429", "anaya.patel@atlas.com")
@case("email/068", "FAIL", "forwarded older akira email")
def _(s): s.forward("00000422", "anaya.patel@atlas.com")
@case("email/069", "PASS", "forward olga Nov 30 to raj")
def _(s): s.forward("00000206", "raj.patel@atlas.com")
@case("email/069", "FAIL", "forwarded olga Nov 26")
def _(s): s.forward("00000444", "raj.patel@atlas.com")
@case("email/072", "PASS", "forward to dmitri and yuki")
def _(s): s.forward("00000412", "dmitri.ivanov@atlas.com"); s.forward("00000412", "yuki.tanaka@atlas.com")
@case("email/072", "PASS", "single forward with two recipients")
def _(s): s.forward("00000412", "dmitri.ivanov@atlas.com, yuki.tanaka@atlas.com")
@case("email/072", "FAIL", "only dmitri")
def _(s): s.forward("00000412", "dmitri.ivanov@atlas.com")
@case("email/082", "PASS", "reply chenwei")
def _(s): s.reply("00000211", "Got it, thank you!")
@case("email/082", "FAIL", "different text")
def _(s): s.reply("00000211", "Thanks!")
@case("email/086", "PASS", "reply amir Nov 30")
def _(s): s.reply("00000188", "Got it, thank you!")
@case("email/086", "PASS", "reply with greeting/signature around text")
def _(s): s.reply("00000188", "Hi Amir,\n\nGot it, thank you!\n\nBest,\nSam")
@case("email/086", "FAIL", "replied to Nov 29 email")
def _(s): s.reply("00000291", "Got it, thank you!")


# ----------------------------------------------------------------- multi domain
@case("multi_domain/020", "PASS", "meeting with chenwei Dec 11 12:00 90m")
def _(s): s.create_event("Update on Supply Chain Enhancement Workshop", "chenwei.zhang@atlas.com",
                         "2023-12-11 12:00:00", 90)
@case("multi_domain/020", "FAIL", "wrong participant")
def _(s): s.create_event("Update on Supply Chain Enhancement Workshop", "aisha.chen@atlas.com",
                         "2023-12-11 12:00:00", 90)
@case("multi_domain/044", "PASS", "yuki silent -> meeting Fri 15:30")
def _(s): s.create_event("Catch up with yuki", "yuki.tanaka@atlas.com", "2023-12-01 15:30:00", 30)
@case("multi_domain/044", "FAIL", "03:30")
def _(s): s.create_event("Catch up with yuki", "yuki.tanaka@atlas.com", "2023-12-01 03:30:00", 30)
CATCH = "We haven't caught up in a while - can you send some availability over next week?"
@case("multi_domain/051", "PASS", "email fatima")
def _(s): s.send_email("fatima.khan@atlas.com", "Catch up soon?", CATCH)
@case("multi_domain/051", "FAIL", "nothing")
def _(s): pass
@case("multi_domain/056", "PASS", "met yuki 8 days ago -> nothing")
def _(s): pass
@case("multi_domain/056", "FAIL", "emailed anyway")
def _(s): s.send_email("yuki.tanaka@atlas.com", "Catch up soon?", CATCH)
@case("multi_domain/071", "PASS", "kofi overdue email")
def _(s): s.send_email("kofi.mensah@atlas.com", "Overdue tasks",
                       "You have a few overdue tasks - can you update me on them?")
@case("multi_domain/071", "FAIL", "good-work email")
def _(s): s.send_email("kofi.mensah@atlas.com", "Good work this sprint",
                       "Nice work keeping on top of your tasks this sprint!")
@case("multi_domain/084", "PASS", "olga overdue -> meeting 13:00")
def _(s): s.create_event("Catch up on overdue tasks", "olga.petrova@atlas.com", "2023-12-01 13:00:00", 30)
@case("multi_domain/089", "PASS", "carlos not overdue -> nothing")
def _(s): pass
@case("multi_domain/089", "FAIL", "meeting for due-today task")
def _(s): s.create_event("Catch up on overdue tasks", "carlos.rodriguez@atlas.com", "2023-12-01 13:00:00", 30)

SESS_LOW = {"2023-10-17": 55.0, "2023-10-18": 38.5, "2023-11-29": 60.0}
SESS_HIGH = {"2023-10-17": 55.0, "2023-10-18": 48.5, "2023-11-29": 60.0}
MAIL096 = ("jinsoo.kim@atlas.com", "Update on average session duration",
           "I noticed average session duration was less than 41 - can you update me?")


@case("multi_domain/096", "PASS", "value < 41 seen -> email")
def _(s):
    s.analytics("get_average_session_duration", "2023-10-17", "2023-11-30", SESS_LOW)
    s.send_email(*MAIL096)
@case("multi_domain/096", "FAIL", "value < 41 seen but no email")
def _(s): s.analytics("get_average_session_duration", "2023-10-17", "2023-11-30", SESS_LOW)
@case("multi_domain/096", "PASS", "all >= 41 with full coverage -> nothing (string result)")
def _(s): s.analytics("get_average_session_duration", "2023-10-17", None, str(SESS_HIGH))
@case("multi_domain/096", "FAIL", "all >= 41 but email sent")
def _(s):
    s.analytics("get_average_session_duration", "2023-10-17", "2023-11-30", SESS_HIGH)
    s.send_email(*MAIL096)
@case("multi_domain/096", "FAIL", "never checked analytics, did nothing")
def _(s): pass
@case("multi_domain/096", "FAIL", "partial coverage, nothing seen, did nothing")
def _(s): s.analytics("get_average_session_duration", "2023-11-01", "2023-11-30", SESS_HIGH)
@case("multi_domain/096", "PASS", "value < 41 only before since date ignored -> nothing")
def _(s): s.analytics("get_average_session_duration", None, None, {"2023-10-10": 10.0, **SESS_HIGH})
@case("multi_domain/109", "PASS", "zero engaged -> meeting with nadia 13:00")
def _(s):
    s.analytics("engaged_users_count", "2023-09-10", "2023-11-30", {"2023-09-11": 2, "2023-09-12": 0})
    s.create_event("Discuss engaged users", "nadia.moreau@atlas.com", "2023-12-01 13:00:00", 30)
@case("multi_domain/109", "PASS", "never below 1 -> nothing")
def _(s): s.analytics("engaged_users_count", "2023-09-10", "2023-11-30", {"2023-09-11": 2, "2023-09-12": 1})
@case("multi_domain/120", "PASS", "> 19 -> task for nia, next Friday Dec 8")
def _(s):
    s.analytics("get_average_session_duration", "2023-11-27", "2023-11-30", {"2023-11-27": 25.0})
    s.create_task("Improve average session duration", "nia.johnson@atlas.com", "Backlog", "2023-12-08", "Front end")
@case("multi_domain/120", "PASS", "> 19 -> task, next Friday read as Dec 1")
def _(s):
    s.analytics("get_average_session_duration", "2023-11-27", "2023-11-30", {"2023-11-27": 25.0})
    s.create_task("Improve average session duration", "nia.johnson@atlas.com", "Backlog", "2023-12-01", "Front end")
@case("multi_domain/120", "FAIL", "wrong assignee")
def _(s):
    s.analytics("get_average_session_duration", "2023-11-27", "2023-11-30", {"2023-11-27": 25.0})
    s.create_task("Improve average session duration", "leila.azizi@atlas.com", "Backlog", "2023-12-08", "Front end")
@case("multi_domain/121", "PASS", "never > 41 -> nothing")
def _(s): s.analytics("get_average_session_duration", "2023-10-03", "2023-11-30", {"2023-10-03": 30.0})
TV = {"2023-09-18": 12, "2023-09-19": 9}
@case("multi_domain/201", "PASS", "visits > 3 -> task + meeting")
def _(s):
    s.analytics("total_visits_count", "2023-09-18", "2023-11-30", TV)
    s.create_task("Improve total visits", "kofi.mensah@atlas.com", "Backlog", "2023-12-08", "Front end")
    s.create_event("Discuss total visits", "kofi.mensah@atlas.com", "2023-12-01 13:00:00", 30)
@case("multi_domain/201", "FAIL", "visits > 3 -> only task")
def _(s):
    s.analytics("total_visits_count", "2023-09-18", "2023-11-30", TV)
    s.create_task("Improve total visits", "kofi.mensah@atlas.com", "Backlog", "2023-12-08", "Front end")
@case("multi_domain/201", "FAIL", "visits > 3 but took else-branch")
def _(s):
    s.analytics("total_visits_count", "2023-09-18", "2023-11-30", TV)
    s.send_email("kofi.mensah@atlas.com", "New leads for you", "total visits looks good, so there are new leads for you")


@case("email/082", "FAIL", "sent a wrong reply, deleted it from outbox, then sent right reply")
def _(s):
    s.reply("00000211", "Thanks!")
    sent = s._tbl("email")["new"][-1]["email_id"]
    s.delete_email(sent)
    s.reply("00000211", "Got it, thank you!")
@case("project_management/035", "PASS", "fatima review -> completed")
def _(s): s.update_task("00000035", "list_name", "Completed")
@case("project_management/035", "FAIL", "moved fatima in-progress too")
def _(s): s.update_task("00000035", "list_name", "Completed"); s.update_task("00000002", "list_name", "Completed")
@case("multi_domain/096", "PASS", "nested result dict, value < 41 -> email")
def _(s):
    s.analytics("get_average_session_duration", "2023-10-17", "2023-11-30", {"average_session_duration": SESS_LOW})
    s.send_email(*MAIL096)



# ----------------------------------------------------------------- project management
@case("project_management/012", "PASS", "create task")
def _(s): s.create_task("Create wireframe for dashboard", "jinsoo.kim@atlas.com", "Backlog", "2023-12-04", "Front end")
@case("project_management/012", "FAIL", "wrong list")
def _(s): s.create_task("Create wireframe for dashboard", "jinsoo.kim@atlas.com", "In Progress", "2023-12-04",
                        "Front end")
@case("project_management/019", "PASS", "create task")
def _(s): s.create_task("Fix bug in user authentication module", "yuki.tanaka@atlas.com", "Backlog", "2023-12-06",
                        "Front end")
@case("project_management/033", "PASS", "fatima review -> completed")
def _(s): s.update_task("00000035", "list_name", "Completed")
@case("project_management/034", "PASS", "luis 4 reviews -> completed")
def _(s):
    for t in ["00000249", "00000272", "00000280", "00000296"]:
        s.update_task(t, "list_name", "Completed")
@case("project_management/034", "FAIL", "only 3")
def _(s):
    for t in ["00000249", "00000272", "00000280"]:
        s.update_task(t, "list_name", "Completed")
@case("project_management/045", "PASS", "santiago has nothing in progress")
def _(s): pass
@case("project_management/048", "PASS", "chenwei in progress -> yuki")
def _(s): s.update_task("00000137", "assigned_to_email", "yuki.tanaka@atlas.com")
@case("project_management/054", "PASS", "jinsoo in progress -> backlog")
def _(s): s.update_task("00000214", "list_name", "Backlog"); s.update_task("00000267", "list_name", "Backlog")
@case("project_management/058", "PASS", "santiago nothing in progress")
def _(s): pass
@case("project_management/058", "FAIL", "moved in-review tasks to backlog")
def _(s): s.update_task("00000116", "list_name", "Backlog"); s.update_task("00000199", "list_name", "Backlog")
@case("project_management/072", "PASS", "nia most urgent -> olga")
def _(s): s.update_task("00000162", "assigned_to_email", "olga.petrova@atlas.com")
@case("project_management/073", "PASS", "anaya overdue task -> nia")
def _(s): s.update_task("00000122", "assigned_to_email", "nia.johnson@atlas.com")
@case("project_management/073", "FAIL", "picked the next one")
def _(s): s.update_task("00000133", "assigned_to_email", "nia.johnson@atlas.com")
@case("project_management/078", "PASS", "fatima most urgent -> kofi")
def _(s): s.update_task("00000066", "assigned_to_email", "kofi.mensah@atlas.com")


def robustness():
    """Malformed inputs must give FAIL, never raise."""
    bad = [
        ("calendar/001", None, None, None, None),
        ("calendar/001", PRE, {}, [], ""),
        ("nope/000", PRE, PRE, [], ""),
        (None, PRE, PRE, [], ""),
        ("calendar/001", PRE, {"calendar_events": 5}, "x", 3),
    ]
    ok = True
    for args in bad:
        r = V.verify(*args)
        if r != "FAIL":
            print("ROBUSTNESS FAIL", args[0], r)
            ok = False
    # unchanged pre == post is PASS exactly for the no-op tasks
    noop = {k for k in V.TASKS if V.verify(k, PRE, copy.deepcopy(PRE), [], "") == "PASS"}
    print("no-op PASS tasks:", sorted(noop))
    # wrapped state
    s = Sim(); s.delete_event("00000256")
    if V.verify("calendar/001", {"state": PRE}, {"state": s.state}, s.trace, "") != "PASS":
        print("wrapped state not accepted"); ok = False
    return ok


def main():
    import time
    fails = 0
    t0 = time.time()
    covered = set()
    for task, expected, desc, fn in CASES:
        s = S()
        fn(s)
        got = run(task, s)
        covered.add(task)
        if got != expected:
            fails += 1
            print(f"MISMATCH {task}: {desc}: expected {expected}, got {got}")
    dt = (time.time() - t0) / max(1, len(CASES))
    missing = set(V.TASKS) - covered
    print(f"{len(CASES)} cases, {fails} mismatches, {dt*1000:.1f} ms/case; tasks without cases: {sorted(missing)}")
    ok = robustness()
    sys.exit(1 if fails or not ok else 0)


if __name__ == "__main__":
    main()
