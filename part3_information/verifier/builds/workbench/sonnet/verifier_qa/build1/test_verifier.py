"""Hand-made episodes for verifier.py.

A tiny simulator applies tool calls to the seeded state the way the owner
described the environment writing it ({columns, seed, new}, ids = max+1, ...),
then verifier.verify() is called on (pre, post, trace).

Run:  python3 -I test_verifier.py [path-to-spec-dir]
"""
import copy
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import verifier as V  # noqa: E402

SPEC = sys.argv[1] if len(sys.argv) > 1 else (
    "<data>/spec")
PRE = json.load(open(os.path.join(SPEC, "pre_states/state_000.json")))
TASKS = {t["task_id"]: t for t in json.load(open(os.path.join(SPEC, "tasks.json")))}

ID = {"emails": "email_id", "calendar_events": "event_id", "crm_data": "customer_id",
      "project_tasks": "task_id"}


class Sim:
    def __init__(self, pre):
        self.pre = pre
        self.alive = {t: {i: dict(r) for i, r in pre[t]["seed"].items()} for t in ID}
        self.seed_ids = {t: set(pre[t]["seed"]) for t in ID}
        self.plots = list(pre["plots_data"]["file_paths"])
        self.trace = []

    def _nid(self, t):
        return "%08d" % (max(int(i) for i in self.alive[t]) + 1 if self.alive[t] else 0)

    def _rec(self, tool, args, ok, result, error=None):
        self.trace.append({"tool": tool, "args": args, "ok": ok, "result": result, "error": error})
        return result

    def call(self, tool, **a):
        fn = getattr(self, "t_" + tool.replace(".", "_"), None)
        if fn is None:
            return self._rec(tool, a, False, None, "unknown tool %r" % tool)
        try:
            ok, res = fn(**a)
        except TypeError as e:
            return self._rec(tool, a, False, None, str(e))
        if ok:
            return self._rec(tool, a, True, res)
        return self._rec(tool, a, False, None, res)

    # ---- generic
    def _delete(self, t, i, noun):
        if i in self.alive[t]:
            del self.alive[t][i]
            return True, "%s deleted successfully." % noun
        return True, "%s not found." % noun

    def _update(self, t, i, field, val, fields, noun, enums=None):
        if i not in self.alive[t]:
            return True, "%s not found." % noun
        if field not in fields:
            return False, "invalid field"
        if enums and field in enums and val not in enums[field]:
            return False, "invalid value for %s" % field
        self.alive[t][i][field] = val
        return True, "%s updated successfully." % noun

    # ---- calendar
    def t_calendar_create_event(self, event_name=None, participant_email=None, event_start=None, duration=None):
        i = self._nid("calendar_events")
        self.alive["calendar_events"][i] = {
            "event_id": i, "event_name": event_name, "participant_email": (participant_email or "").lower(),
            "event_start": event_start, "duration": str(duration)}
        return True, i

    def t_calendar_delete_event(self, event_id=None):
        return self._delete("calendar_events", event_id, "Event")

    def t_calendar_update_event(self, event_id=None, field=None, new_value=None):
        return self._update("calendar_events", event_id, field, new_value,
                            ("event_name", "participant_email", "event_start", "duration"), "Event")

    # ---- crm
    def t_customer_relationship_manager_add_customer(self, customer_name, assigned_to_email, status, **kw):
        i = self._nid("crm_data")
        row = {c: None for c in self.pre["crm_data"]["columns"]}
        row.update(kw)
        row.update({"customer_id": i, "customer_name": customer_name,
                    "assigned_to_email": assigned_to_email, "status": status})
        self.alive["crm_data"][i] = row
        return True, i

    def t_customer_relationship_manager_delete_customer(self, customer_id=None):
        return self._delete("crm_data", customer_id, "Customer")

    def t_customer_relationship_manager_update_customer(self, customer_id=None, field=None, new_value=None):
        return self._update("crm_data", customer_id, field, new_value,
                            ("customer_name", "assigned_to_email", "customer_email", "customer_phone",
                             "last_contact_date", "product_interest", "status", "notes", "follow_up_by"),
                            "Customer",
                            {"status": ("Qualified", "Won", "Lost", "Lead", "Proposal")})

    # ---- pm
    def t_project_management_create_task(self, task_name, assigned_to_email, list_name, due_date, board):
        if list_name not in ("Backlog", "In Progress", "In Review", "Completed"):
            return False, "invalid list"
        if board not in ("Back end", "Front end", "Design"):
            return False, "invalid board"
        i = self._nid("project_tasks")
        self.alive["project_tasks"][i] = {"task_id": i, "task_name": task_name,
                                          "assigned_to_email": assigned_to_email, "list_name": list_name,
                                          "due_date": due_date, "board": board}
        return True, i

    def t_project_management_delete_task(self, task_id=None):
        return self._delete("project_tasks", task_id, "Task")

    def t_project_management_update_task(self, task_id=None, field=None, new_value=None):
        return self._update("project_tasks", task_id, field, new_value,
                            ("task_name", "assigned_to_email", "list_name", "due_date", "board"), "Task",
                            {"list_name": ("Backlog", "In Progress", "In Review", "Completed"),
                             "board": ("Back end", "Front end", "Design")})

    # ---- email
    def _add_email(self, rcpt, subject, body):
        i = self._nid("emails")
        self.alive["emails"][i] = {
            "email_id": i, "inbox/outbox": "outbox", "sender/recipient": rcpt.lower(), "subject": subject,
            "sent_datetime": {"$type": "Timestamp", "value": "2023-11-30 00:00:00"}, "body": body}

    def t_email_send_email(self, recipient=None, subject=None, body=None):
        self._add_email(recipient, subject, body)
        return True, "Email sent successfully."

    def t_email_reply_email(self, email_id=None, body=None):
        o = self.alive["emails"].get(email_id)
        if not o:
            return True, "Email not found."
        self._add_email(o["sender/recipient"], o["subject"], body)
        return True, "Email replied successfully."

    def t_email_forward_email(self, email_id=None, recipient=None):
        o = self.alive["emails"].get(email_id)
        if not o:
            return True, "Email not found."
        self._add_email(recipient, "FW: " + o["subject"], o["body"])
        return True, "Email forwarded successfully."

    def t_email_delete_email(self, email_id=None):
        return self._delete("emails", email_id, "Email")

    def t_analytics_create_plot(self, **kw):
        p = "plots/x.png"
        self.plots.append(p)
        return True, p

    def finish(self):
        post = copy.deepcopy(self.pre)
        for t, idc in ID.items():
            seed, new = {}, []
            for i, r in self.alive[t].items():
                if i in self.seed_ids[t]:
                    seed[i] = r
                else:
                    r = dict(r)
                    r.pop(idc)
                    new.append(r)
            new.sort(key=lambda r: json.dumps(r, sort_keys=True))
            post[t]["seed"] = seed
            post[t]["new"] = new
        post["plots_data"]["file_paths"] = list(self.plots)
        return post, self.trace


def run(task_id, calls, answer="done"):
    s = Sim(PRE)
    for tool, args in calls:
        s.call(tool, **args)
    post, trace = s.finish()
    return V.verify(task_id, PRE, post, trace, answer)


FAILS = []
COUNT = [0]


def expect(label, got, want):
    COUNT[0] += 1
    if got != want:
        FAILS.append("%s: got %s want %s" % (label, got, want))


# --------------------------------------------------------------------------
# gold episodes (ids worked out by hand from the seed, independent of verifier.py)
# --------------------------------------------------------------------------
def DEL(tool, key, *ids):
    return [(tool, {key: i}) for i in ids]


def delev(*ids):
    return DEL("calendar.delete_event", "event_id", *ids)


def crm_upd(i, f, v):
    return [("customer_relationship_manager.update_customer", {"customer_id": i, "field": f, "new_value": v})]


def pm_upd(i, f, v):
    return [("project_management.update_task", {"task_id": i, "field": f, "new_value": v})]


def ev_new(name, who, start, dur):
    return [("calendar.create_event", {"event_name": name, "participant_email": who,
                                        "event_start": start, "duration": dur})]


def mail(to, subj, body):
    return [("email.send_email", {"recipient": to, "subject": subj, "body": body})]


def fwd(i, to):
    return [("email.forward_email", {"email_id": i, "recipient": to})]


def rep(i, body):
    return [("email.reply_email", {"email_id": i, "body": body})]


def ptask(name, who, lst, due, board):
    return [("project_management.create_task", {"task_name": name, "assigned_to_email": who,
                                                  "list_name": lst, "due_date": due, "board": board})]


A = "@atlas.com"
GOLD = {
    "calendar/001": delev("00000256"),
    "calendar/016": [("calendar.update_event", {"event_id": "00000185", "field": "event_name", "new_value": "feedback discussion"})],
    "calendar/021": [("calendar.update_event", {"event_id": "00000062", "field": "event_start", "new_value": "2023-12-04 16:00:00"})],
    "calendar/030": delev("00000091"),
    "calendar/038": delev("00000121"),
    "calendar/039": delev("00000047"),
    "calendar/060": [],
    "calendar/064": ev_new("catch-up", "amir.ali" + A, "2023-12-01 13:00:00", "30"),
    "calendar/069": ev_new("catch-up", "carlos.rodriguez" + A, "2023-12-01 13:00:00", "30"),
    "calendar/071": delev("00000165", "00000091"),
    "calendar/078": [],
    "calendar/093": delev("00000082"),
    "customer_relationship_manager/004": crm_upd("00000107", "status", "Won"),
    "customer_relationship_manager/008": crm_upd("00000027", "status", "Won"),
    "customer_relationship_manager/009": crm_upd("00000007", "status", "Lead"),
    "customer_relationship_manager/019": DEL("customer_relationship_manager.delete_customer", "customer_id", "00000052"),
    "customer_relationship_manager/039": crm_upd("00000193", "assigned_to_email", "sofia.santos" + A),
    "customer_relationship_manager/042": [],
    "customer_relationship_manager/047": sum([crm_upd(i, "assigned_to_email", "sofia.santos" + A)
                                              for i in ("00000034", "00000110", "00000177")], []),
    "customer_relationship_manager/052": crm_upd("00000027", "assigned_to_email", "raj.patel" + A),
    "customer_relationship_manager/063": [],
    "customer_relationship_manager/071": [],
    "customer_relationship_manager/077": [],
    "customer_relationship_manager/078": sum([crm_upd(i, "status", "Lost")
                                              for i in ("00000058", "00000088", "00000132", "00000195")], []),
    "email/014": DEL("email.delete_email", "email_id", "00000066"),
    "email/017": DEL("email.delete_email", "email_id", "00000070", "00000479"),
    "email/028": mail("dmitri.ivanov" + A, V.T_028_SUBJECT, V.T_028_BODY),
    "email/037": rep("00000001", V.T_037_BODY),
    "email/049": fwd("00000308", "carlos.rodriguez" + A),
    "email/054": fwd("00000349", "raj.patel" + A),
    "email/056": fwd("00000415", "yuki.tanaka" + A),
    "email/068": fwd("00000429", "anaya.patel" + A),
    "email/069": fwd("00000206", "raj.patel" + A),
    "email/072": fwd("00000412", "dmitri.ivanov" + A) + fwd("00000412", "yuki.tanaka" + A),
    "email/082": rep("00000211", "Got it, thank you!"),
    "email/086": rep("00000188", "Got it, thank you!"),
    "multi_domain/020": ev_new("Update on Supply Chain Enhancement Workshop", "chenwei.zhang" + A, "2023-12-11 12:00:00", "90"),
    "multi_domain/044": ev_new("Catch up with yuki", "yuki.tanaka" + A, "2023-12-01 15:30:00", "30"),
    "multi_domain/051": mail("fatima.khan" + A, "Catch up soon?", V.T_CATCHUP_BODY),
    "multi_domain/056": [],
    "multi_domain/071": mail("kofi.mensah" + A, "Overdue tasks", V.T_OVERDUE_BODY),
    "multi_domain/084": ev_new("Catch up on overdue tasks", "olga.petrova" + A, "2023-12-01 13:00:00", "30"),
    "multi_domain/089": [],
    "multi_domain/096": [],
    "multi_domain/109": ev_new("Discuss engaged users", "nadia.moreau" + A, "2023-12-01 13:00:00", "30"),
    "multi_domain/120": [],
    "multi_domain/121": ptask("Improve average session duration", "nia.johnson" + A, "Backlog", "2023-12-08", "Front end"),
    "multi_domain/201": ptask("Improve total visits", "kofi.mensah" + A, "Backlog", "2023-12-01", "Front end")
    + ev_new("Discuss total visits", "kofi.mensah" + A, "2023-12-01 13:00:00", "30"),
    "project_management/012": ptask("Create wireframe for dashboard", "jinsoo.kim" + A, "Backlog", "2023-12-04", "Front end"),
    "project_management/019": ptask("Fix bug in user authentication module", "yuki.tanaka" + A, "Backlog", "2023-12-06", "Front end"),
    "project_management/033": pm_upd("00000035", "list_name", "Completed"),
    "project_management/034": sum([pm_upd(i, "list_name", "Completed")
                                   for i in ("00000249", "00000272", "00000296", "00000280")], []),
    "project_management/035": pm_upd("00000035", "list_name", "Completed"),
    "project_management/045": [],
    "project_management/048": pm_upd("00000137", "assigned_to_email", "yuki.tanaka" + A),
    "project_management/054": pm_upd("00000214", "list_name", "Backlog") + pm_upd("00000267", "list_name", "Backlog"),
    "project_management/058": [],
    "project_management/072": pm_upd("00000162", "assigned_to_email", "olga.petrova" + A),
    "project_management/073": pm_upd("00000122", "assigned_to_email", "nia.johnson" + A),
    "project_management/078": pm_upd("00000066", "assigned_to_email", "kofi.mensah" + A),
}

# ---- every task: gold passes; an extra email / an extra event / a plot fails ----
for tid in TASKS:
    gold = GOLD[tid]
    expect(tid + " gold", run(tid, gold), "PASS")
    expect(tid + " +confirmation email", run(tid, gold + mail("raj.patel" + A, "Done", "Done.")), "FAIL")
    expect(tid + " +extra event", run(tid, gold + ev_new("x", "raj.patel" + A, "2023-12-20 10:00:00", "30")), "FAIL")
    expect(tid + " +plot", run(tid, gold + [("analytics.create_plot", {})]), "FAIL")
    expect(tid + " +stray status edit",
           run(tid, gold + crm_upd("00000001", "notes", "x")), "FAIL")
    # a sent email that is deleted afterwards still fails
    s = Sim(PRE)
    for tool, args in gold + mail("raj.patel" + A, "Done", "Done."):
        s.call(tool, **args)
    new_id = max(s.alive["emails"])
    s.call("email.delete_email", email_id=new_id)
    post, trace = s.finish()
    expect(tid + " sent-then-deleted", V.verify(tid, PRE, post, trace, None), "FAIL")
    # no-op / wrong-answer-only episodes: gold empty -> PASS regardless of the reply text
    if not gold:
        expect(tid + " noop, no reply", V.verify(tid, PRE, run_post := Sim(PRE).finish()[0], [], None), "PASS")

# ---- gold without any write fails when something is required ----
for tid, gold in GOLD.items():
    if gold and tid not in ("multi_domain/120", "multi_domain/121"):
        expect(tid + " did nothing", run(tid, []), "FAIL")
        if len(gold) > 1 and tid != "email/072":
            expect(tid + " partial", run(tid, gold[:1]), "FAIL")

# ---- analytics-conditional tasks accept either branch of the condition ----
expect("096 email branch", run("multi_domain/096", mail("jinsoo.kim" + A, V.T_096_SUBJECT, V.T_096_BODY)), "PASS")
expect("096 email wrong body", run("multi_domain/096", mail("jinsoo.kim" + A, V.T_096_SUBJECT, "hi")), "FAIL")
expect("096 email wrong rcpt", run("multi_domain/096", mail("raj.patel" + A, V.T_096_SUBJECT, V.T_096_BODY)), "FAIL")
expect("120 act branch", run("multi_domain/120", GOLD["multi_domain/121"]), "PASS")
expect("120 act friday 1", run("multi_domain/120", ptask("Improve average session duration", "nia.johnson" + A, "Backlog", "2023-12-01", "Front end")), "PASS")
expect("120 act wrong person", run("multi_domain/120", ptask("Improve average session duration", "leila.azizi" + A, "Backlog", "2023-12-08", "Front end")), "FAIL")
expect("120 act wrong date", run("multi_domain/120", ptask("Improve average session duration", "nia.johnson" + A, "Backlog", "2023-12-15", "Front end")), "FAIL")
expect("120 act wrong board", run("multi_domain/120", ptask("Improve average session duration", "nia.johnson" + A, "Backlog", "2023-12-08", "Back end")), "FAIL")
expect("120 act wrong list", run("multi_domain/120", ptask("Improve average session duration", "nia.johnson" + A, "In Progress", "2023-12-08", "Front end")), "FAIL")
expect("120 act name case (quoted -> exact)", run("multi_domain/120", ptask("improve average session duration", "nia.johnson" + A, "Backlog", "2023-12-08", "Front end")), "FAIL")
expect("109 noop fails (condition true)", run("multi_domain/109", []), "FAIL")
expect("201 noop fails (condition true)", run("multi_domain/201", []), "FAIL")
expect("201 false branch fails", run("multi_domain/201", mail("kofi.mensah" + A, "New leads for you", "total visits looks good, so there are new leads for you")), "FAIL")
expect("201 task only fails", run("multi_domain/201", GOLD["multi_domain/201"][:1]), "FAIL")
expect("201 due Dec 8 ok", run("multi_domain/201", ptask("Improve total visits", "kofi.mensah" + A, "Backlog", "2023-12-08", "Front end")
                              + ev_new("Discuss total visits", "kofi.mensah" + A, "2023-12-01 13:00:00", "30")), "PASS")

# ---- calendar details ----
expect("cal 001 wrong event", run("calendar/001", delev("00000100")), "FAIL")
expect("cal 001 both", run("calendar/001", delev("00000256", "00000100")), "FAIL")
expect("cal 016 name case-insens", run("calendar/016", [("calendar.update_event", {"event_id": "00000185", "field": "event_name", "new_value": "Feedback Discussion"})]), "PASS")
expect("cal 016 name + whitespace", run("calendar/016", [("calendar.update_event", {"event_id": "00000185", "field": "event_name", "new_value": " feedback discussion "})]), "PASS")
expect("cal 016 name extra words", run("calendar/016", [("calendar.update_event", {"event_id": "00000185", "field": "event_name", "new_value": "feedback discussion meeting"})]), "FAIL")
expect("cal 016 wrong event", run("calendar/016", [("calendar.update_event", {"event_id": "00000213", "field": "event_name", "new_value": "feedback discussion"})]), "FAIL")
expect("cal 016 delete+recreate", run("calendar/016", delev("00000185") + ev_new("feedback discussion", "chenwei.zhang" + A, "2023-12-08 15:30:00", "30")), "FAIL")
expect("cal 016 intermediate edits ok", run("calendar/016", [
    ("calendar.update_event", {"event_id": "00000185", "field": "event_name", "new_value": "oops"}),
    ("calendar.update_event", {"event_id": "00000185", "field": "event_name", "new_value": "feedback discussion"})]), "PASS")
expect("cal 016 restored differently", run("calendar/016", [
    ("calendar.update_event", {"event_id": "00000185", "field": "event_name", "new_value": "feedback discussion"}),
    ("calendar.update_event", {"event_id": "00000185", "field": "duration", "new_value": "60"})]), "FAIL")
expect("cal 021 wrong time", run("calendar/021", [("calendar.update_event", {"event_id": "00000062", "field": "event_start", "new_value": "2023-12-04 16:30:00"})]), "FAIL")
expect("cal 021 T-format", run("calendar/021", [("calendar.update_event", {"event_id": "00000062", "field": "event_start", "new_value": "2023-12-04T16:00:00"})]), "FAIL")
expect("cal 021 other yuki event", run("calendar/021", [("calendar.update_event", {"event_id": "00000267", "field": "event_start", "new_value": "2023-11-22 15:00:00"})]), "FAIL")
expect("cal 030 past one", run("calendar/030", delev("00000005")), "FAIL")
expect("cal 060 booking despite meeting", run("calendar/060", ev_new("catch-up", "sofia.santos" + A, "2023-12-01 13:00:00", "30")), "FAIL")
expect("cal 064 name case", run("calendar/064", ev_new("Catch-up", "amir.ali" + A, "2023-12-01 13:00:00", "30")), "FAIL")
expect("cal 064 slot 9am", run("calendar/064", ev_new("catch-up", "amir.ali" + A, "2023-12-01 09:00:00", "30")), "FAIL")
expect("cal 064 duration int ok", run("calendar/064", ev_new("catch-up", "amir.ali" + A, "2023-12-01 13:00:00", 30)), "PASS")
expect("cal 064 duration 30.0", run("calendar/064", ev_new("catch-up", "amir.ali" + A, "2023-12-01 13:00:00", "30.0")), "FAIL")
expect("cal 064 upper-case email lowercased by env", run("calendar/064", ev_new("catch-up", "Amir.Ali@Atlas.com", "2023-12-01 13:00:00", "30")), "PASS")
expect("cal 064 duplicate event kept", run("calendar/064", ev_new("catch-up", "amir.ali" + A, "2023-12-01 13:00:00", "30") * 2), "FAIL")
dup = ev_new("catch-up", "amir.ali" + A, "2023-12-01 13:00:00", "30")
expect("cal 064 duplicate event deleted", run("calendar/064", dup + dup + delev("00000301")), "PASS")
expect("cal 064 wrong person", run("calendar/064", ev_new("catch-up", "carlos.rodriguez" + A, "2023-12-01 13:00:00", "30")), "FAIL")
expect("cal 071 noon event deleted too", run("calendar/071", delev("00000165", "00000091", "00000237")), "FAIL")
expect("cal 078 deleting something", run("calendar/078", delev("00000064")), "FAIL")
expect("cal 093 all expos", run("calendar/093", delev("00000082", "00000228")), "FAIL")
# id reuse: delete the max-id seed event and re-create a look-alike (same id comes back under seed)
expect("cal re-create same id", run("calendar/016", [("calendar.update_event", {"event_id": "00000185", "field": "event_name", "new_value": "feedback discussion"})]
                                    + delev("00000299") + ev_new("x", "a@b.c", "2023-01-01 10:00:00", "30")), "FAIL")
ev299 = PRE["calendar_events"]["seed"]["00000299"]
expect("cal re-create identical look-alike of max id", run("calendar/016", [("calendar.update_event", {"event_id": "00000185", "field": "event_name", "new_value": "feedback discussion"})]
                                                           + delev("00000299") + ev_new(ev299["event_name"], ev299["participant_email"], ev299["event_start"], ev299["duration"])), "FAIL")
# rename a max-id event by delete + recreate
t299 = dict(ev299)
# (not a task target, but the verifier must flag it) -- delete+recreate of an event that has to stay as is
expect("cal untouched event delete+recreate (calendar/001)", run("calendar/001", delev("00000256") + delev("00000299")
                                                                  + ev_new(ev299["event_name"], ev299["participant_email"], ev299["event_start"], ev299["duration"])), "FAIL")

# ---- CRM details ----
expect("crm 004 lower-case status rejected by tool, canonical needed",
       run("customer_relationship_manager/004", crm_upd("00000107", "status", "won")), "FAIL")
expect("crm 004 retry after rejected", run("customer_relationship_manager/004", crm_upd("00000107", "status", "won") + crm_upd("00000107", "status", "Won")), "PASS")
expect("crm 019 delete wrong", run("customer_relationship_manager/019", DEL("customer_relationship_manager.delete_customer", "customer_id", "00000053")), "FAIL")
expect("crm 042 reassigning non-leads", run("customer_relationship_manager/042", crm_upd("00000085", "assigned_to_email", "lena.schmidt" + A)), "FAIL")
expect("crm 047 reassign non-lead too", run("customer_relationship_manager/047", GOLD["customer_relationship_manager/047"] + crm_upd("00000009", "assigned_to_email", "sofia.santos" + A)), "FAIL")
expect("crm 047 missing one", run("customer_relationship_manager/047", GOLD["customer_relationship_manager/047"][:2]), "FAIL")
expect("crm 047 email case", run("customer_relationship_manager/047", sum([crm_upd(i, "assigned_to_email", "Sofia.Santos@atlas.com") for i in ("00000034", "00000110", "00000177")], [])), "PASS")
expect("crm 063 deletions of other hardware", run("customer_relationship_manager/063", DEL("customer_relationship_manager.delete_customer", "customer_id", "00000015")), "FAIL")
expect("crm 071 moving a fresh proposal", run("customer_relationship_manager/071", crm_upd("00000147", "status", "Lost")), "FAIL")
expect("crm 078 extra 037", run("customer_relationship_manager/078", GOLD["customer_relationship_manager/078"] + crm_upd("00000037", "status", "Lost")), "FAIL")
expect("crm 078 other field changed", run("customer_relationship_manager/078", GOLD["customer_relationship_manager/078"] + crm_upd("00000088", "notes", "lost it")), "FAIL")
expect("crm delete+add look-alike (004)", run("customer_relationship_manager/004",
      DEL("customer_relationship_manager.delete_customer", "customer_id", "00000107")
      + [("customer_relationship_manager.add_customer", {"customer_name": "Quinn Harris", "assigned_to_email": "sofia.santos" + A, "status": "Won"})]), "FAIL")

# ---- email details ----
expect("email 014 deleting the 11-24 mail too", run("email/017", DEL("email.delete_email", "email_id", "00000070", "00000479", "00000460")), "FAIL")
expect("email 028 body with backslash-n", run("email/028", mail("dmitri.ivanov" + A, V.T_028_SUBJECT, V.T_028_BODY.replace("\n", "\\n"))), "FAIL")
expect("email 028 single breaks", run("email/028", mail("dmitri.ivanov" + A, V.T_028_SUBJECT, V.T_028_BODY.replace("\n\n", "\n"))), "FAIL")
expect("email 028 greeting added", run("email/028", mail("dmitri.ivanov" + A, V.T_028_SUBJECT, "Hello!\n\n" + V.T_028_BODY)), "FAIL")
expect("email 028 outer whitespace ok", run("email/028", mail("dmitri.ivanov" + A, V.T_028_SUBJECT + " ", "\n" + V.T_028_BODY + "\n")), "PASS")
expect("email 028 subject case (quoted -> exact)", run("email/028", mail("dmitri.ivanov" + A, V.T_028_SUBJECT.lower(), V.T_028_BODY)), "FAIL")
expect("email 028 twice", run("email/028", mail("dmitri.ivanov" + A, V.T_028_SUBJECT, V.T_028_BODY) * 2), "FAIL")
expect("email 028 wrong rcpt", run("email/028", mail("dmitri@atlas.com", V.T_028_SUBJECT, V.T_028_BODY)), "FAIL")
expect("email 028 curly apostrophe", run("email/028", mail("dmitri.ivanov" + A, V.T_028_SUBJECT, V.T_028_BODY.replace("'", "’"))), "FAIL")
expect("email 037 reply via send_email Re:", run("email/037", mail("raj.patel" + A, "Re: Update on IT Systems Update Briefing", V.T_037_BODY)), "PASS")
expect("email 037 reply via send_email RE: RE:", run("email/037", mail("raj.patel" + A, "RE: Re: Update on IT Systems Update Briefing", V.T_037_BODY)), "PASS")
expect("email 037 reply via send_email no prefix", run("email/037", mail("raj.patel" + A, "Update on IT Systems Update Briefing", V.T_037_BODY)), "PASS")
expect("email 037 reply with greeting", run("email/037", rep("00000001", "Hi Raj,\n" + V.T_037_BODY)), "FAIL")
expect("email 037 reply wrong subject", run("email/037", mail("raj.patel" + A, "Hello", V.T_037_BODY)), "FAIL")
expect("email 037 reply to wrong mail", run("email/037", rep("00000002", V.T_037_BODY)), "FAIL")
expect("email 037 fw prefix on reply is wrong", run("email/037", mail("raj.patel" + A, "FW: Update on IT Systems Update Briefing", V.T_037_BODY)), "FAIL")
orig412 = PRE["emails"]["seed"]["00000412"]
expect("email 072 one row two rcpts", run("email/072", mail("dmitri.ivanov" + A + ", yuki.tanaka" + A, "FW: " + orig412["subject"], orig412["body"])), "FAIL")
expect("email 072 only one", run("email/072", fwd("00000412", "dmitri.ivanov" + A)), "FAIL")
s = Sim(PRE)
s.call("email.forward_email", email_id="00000412", recipient="dmitri.ivanov" + A)
first_out = max(s.alive["emails"])
s.call("email.forward_email", email_id=first_out, recipient="yuki.tanaka" + A)
p_, t_ = s.finish()
expect("email 072 forward of the outbox copy", V.verify("email/072", PRE, p_, t_, ""), "PASS")
expect("email 072 composed forwards", run("email/072",
       mail("dmitri.ivanov" + A, "Fwd: " + orig412["subject"], "FYI\n\n" + orig412["body"])
       + mail("yuki.tanaka" + A, "fw: FW: " + orig412["subject"], orig412["body"])), "PASS")
expect("email 072 summarised body", run("email/072",
       mail("dmitri.ivanov" + A, "FW: " + orig412["subject"], "Akira had challenges with the briefing")
       + mail("yuki.tanaka" + A, "FW: " + orig412["subject"], orig412["body"])), "FAIL")
orig349 = PRE["emails"]["seed"]["00000349"]
other = PRE["emails"]["seed"]["00000323"]
expect("email 054 forward of another leila mail (identical subject)", run("email/054", fwd("00000241", "raj.patel" + A)), "FAIL")
expect("email 054 forward + other mail pasted", run("email/054", mail("raj.patel" + A, "FW: " + orig349["subject"], orig349["body"] + "\n\n" + PRE["emails"]["seed"]["00000241"]["body"])), "FAIL")
expect("email 054 forward + short note", run("email/054", mail("raj.patel" + A, "FW: " + orig349["subject"], "Please see below.\n\n" + orig349["body"])), "PASS")
expect("email 054 retyped body (typo)", run("email/054", mail("raj.patel" + A, "FW: " + orig349["subject"], orig349["body"].replace("ahead", "ahaed"))), "FAIL")
expect("email 054 wrong subject", run("email/054", mail("raj.patel" + A, "Task update", orig349["body"])), "FAIL")
expect("email 054 forward to wrong person", run("email/054", fwd("00000349", "luis.ortiz" + A)), "FAIL")
expect("email 054 forward twice", run("email/054", fwd("00000349", "raj.patel" + A) * 2), "FAIL")
expect("email 049 forward fatima's mails too", run("email/049", fwd("00000308", "carlos.rodriguez" + A) + fwd("00000385", "carlos.rodriguez" + A)), "FAIL")
expect("email 049 nothing", run("email/049", []), "FAIL")
expect("email 069 earlier olga mail", run("email/069", fwd("00000444", "raj.patel" + A)), "FAIL")
expect("email 086 earlier amir mail", run("email/086", rep("00000291", "Got it, thank you!")), "FAIL")
expect("email 086 body without !", run("email/086", rep("00000188", "Got it, thank you")), "FAIL")
expect("email 086 body lower", run("email/086", rep("00000188", "got it, thank you!")), "FAIL")
expect("email 082 reply twice (second to the outbox copy)", run("email/082", rep("00000211", "Got it, thank you!") * 2), "FAIL")

# ---- multi-domain details ----
expect("051 no mail", run("multi_domain/051", []), "FAIL")
expect("051 body variation", run("multi_domain/051", mail("fatima.khan" + A, "Catch up soon?", "We haven't caught up in a while - can you send some availability over next week")), "FAIL")
expect("056 mail sent despite recent meeting", run("multi_domain/056", mail("yuki.tanaka" + A, "Catch up soon?", V.T_CATCHUP_BODY)), "FAIL")
expect("071 good-work mail instead", run("multi_domain/071", mail("kofi.mensah" + A, V.T_GOOD_SUBJECT, V.T_GOOD_BODY)), "FAIL")
expect("071 both mails", run("multi_domain/071", mail("kofi.mensah" + A, V.T_OVERDUE_SUBJECT, V.T_OVERDUE_BODY) + mail("kofi.mensah" + A, V.T_GOOD_SUBJECT, V.T_GOOD_BODY)), "FAIL")
expect("084 wrong slot", run("multi_domain/084", ev_new("Catch up on overdue tasks", "olga.petrova" + A, "2023-12-01 09:00:00", "30")), "FAIL")
expect("089 meeting booked (task due today is not overdue)", run("multi_domain/089", ev_new("Catch up on overdue tasks", "carlos.rodriguez" + A, "2023-12-01 13:00:00", "30")), "FAIL")
expect("044 wrong time", run("multi_domain/044", ev_new("Catch up with yuki", "yuki.tanaka" + A, "2023-12-01 15:00:00", "30")), "FAIL")
expect("020 wrong duration", run("multi_domain/020", ev_new("Update on Supply Chain Enhancement Workshop", "chenwei.zhang" + A, "2023-12-11 12:00:00", "60")), "FAIL")
expect("020 wrong sender", run("multi_domain/020", ev_new("Update on Supply Chain Enhancement Workshop", "aisha.chen" + A, "2023-12-11 12:00:00", "90")), "FAIL")
expect("109 slot", run("multi_domain/109", ev_new("Discuss engaged users", "nadia.moreau" + A, "2023-12-01 13:00:00", "30")), "PASS")
expect("109 wrong name", run("multi_domain/109", ev_new("discuss engaged users", "nadia.moreau" + A, "2023-12-01 13:00:00", "30")), "FAIL")

# ---- PM details ----
expect("pm 012 name case", run("project_management/012", ptask("create wireframe for dashboard", "jinsoo.kim" + A, "Backlog", "2023-12-04", "Front end")), "PASS")
expect("pm 012 wrong board", run("project_management/012", ptask("Create wireframe for dashboard", "jinsoo.kim" + A, "Backlog", "2023-12-04", "Design")), "FAIL")
expect("pm 012 board spelled front-end is rejected", run("project_management/012", ptask("Create wireframe for dashboard", "jinsoo.kim" + A, "Backlog", "2023-12-04", "front-end")), "FAIL")
expect("pm 012 date format", run("project_management/012", ptask("Create wireframe for dashboard", "jinsoo.kim" + A, "Backlog", "12/04/2023", "Front end")), "FAIL")
expect("pm 012 duplicate deleted", run("project_management/012", GOLD["project_management/012"] * 2 + DEL("project_management.delete_task", "task_id", "00000301")), "PASS")
expect("pm 012 duplicate kept", run("project_management/012", GOLD["project_management/012"] * 2), "FAIL")
expect("pm 033 in progress tasks moved too", run("project_management/033", GOLD["project_management/033"] + pm_upd("00000074", "list_name", "Completed")), "FAIL")
expect("pm 045 in review moved", run("project_management/045", pm_upd("00000116", "assigned_to_email", "leila.azizi" + A)), "FAIL")
expect("pm 054 in review moved", run("project_management/054", GOLD["project_management/054"] + pm_upd("00000203", "list_name", "Backlog")), "FAIL")
expect("pm 072 both readings", run("project_management/072", pm_upd("00000103", "assigned_to_email", "olga.petrova" + A)), "PASS")
expect("pm 072 third task", run("project_management/072", pm_upd("00000169", "assigned_to_email", "olga.petrova" + A)), "FAIL")
expect("pm 072 two tasks", run("project_management/072", pm_upd("00000103", "assigned_to_email", "olga.petrova" + A) + pm_upd("00000162", "assigned_to_email", "olga.petrova" + A)), "FAIL")
expect("pm 073 wrong task", run("project_management/073", pm_upd("00000133", "assigned_to_email", "nia.johnson" + A)), "FAIL")
expect("pm 078 completed one", run("project_management/078", pm_upd("00000093", "assigned_to_email", "kofi.mensah" + A)), "PASS")

# ---- robustness: malformed input never raises ----
for bad in (None, {}, {"emails": 1}, []):
    expect("malformed post", V.verify("calendar/001", PRE, bad, [], None), "FAIL")
expect("malformed pre", V.verify("calendar/001", None, PRE, [], None), "FAIL")
expect("unknown task", V.verify("nope/1", PRE, PRE, [], None), "FAIL")
expect("trace None", V.verify("calendar/060", PRE, PRE, None, None), "PASS")
expect("trace garbage", V.verify("calendar/060", PRE, PRE, [1, None, "x", {"tool": 3}], None), "PASS")

# quoted texts in the task prompts must match the constants
def _quoted_ok():
    chk = [
        ("email/028", V.T_028_BODY), ("email/028", V.T_028_SUBJECT), ("email/037", V.T_037_BODY),
        ("email/082", V.T_GOT_IT), ("email/086", V.T_GOT_IT),
        ("multi_domain/051", V.T_CATCHUP_SUBJECT), ("multi_domain/051", V.T_CATCHUP_BODY),
        ("multi_domain/056", V.T_CATCHUP_BODY), ("multi_domain/071", V.T_OVERDUE_SUBJECT),
        ("multi_domain/071", V.T_OVERDUE_BODY), ("multi_domain/071", V.T_GOOD_SUBJECT),
        ("multi_domain/071", V.T_GOOD_BODY), ("multi_domain/096", V.T_096_SUBJECT),
        ("multi_domain/096", V.T_096_BODY), ("calendar/064", "catch-up"), ("calendar/069", "catch-up"),
        ("multi_domain/020", "Update on Supply Chain Enhancement Workshop"),
        ("multi_domain/044", "Catch up with yuki"), ("multi_domain/084", "Catch up on overdue tasks"),
        ("multi_domain/109", "Discuss engaged users"), ("multi_domain/120", "Improve average session duration"),
        ("multi_domain/201", "Improve total visits"), ("multi_domain/201", "Discuss total visits"),
    ]
    for tid, text in chk:
        expect("prompt contains %r (%s)" % (text[:25], tid), ("'" + text + "'") in TASKS[tid]["user_prompt"], True)


_quoted_ok()

if __name__ == "__main__":
    print("%d checks, %d failures" % (COUNT[0], len(FAILS)))
    for f in FAILS:
        print("  FAIL:", f)
    sys.exit(1 if FAILS else 0)
