"""Hand-made episodes for verifier.py.  Run:  python3 -I test_verifier.py   (needs the spec pre-state)."""
import copy
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import verifier  # noqa: E402

SPEC = "<data>/spec"
PRE = json.load(open(os.path.join(SPEC, "pre_states/state_000.json")))

PASS, FAIL = "PASS", "FAIL"
_counter = [900]


def clone():
    return copy.deepcopy(PRE)


def delete(st, table, rid):
    del st[table]["seed"][rid]


def update(st, table, rid, **kw):
    st[table]["seed"][rid].update(kw)


def add(st, table, row):
    _counter[0] += 1
    idcol = {"calendar_events": "event_id", "crm_data": "customer_id", "emails": "email_id",
             "project_tasks": "task_id"}[table]
    row = dict(row)
    row[idcol] = "%08d" % _counter[0]
    st[table]["new"].append(row)


def new_event(st, name, email, start, dur):
    add(st, "calendar_events", {"event_name": name, "participant_email": email,
                                "event_start": start, "duration": str(dur)})


def new_task(st, name, email, lst, due, board):
    add(st, "project_tasks", {"task_name": name, "assigned_to_email": email, "list_name": lst,
                              "due_date": due, "board": board})


def new_mail(st, to, subject, body):
    add(st, "emails", {"inbox/outbox": "outbox", "sender/recipient": to, "subject": subject,
                       "sent_datetime": "2023-11-30 00:00:00", "body": body})


def fwd(st, src_id, to):
    s = PRE["emails"]["seed"][src_id]
    new_mail(st, to, "FW: " + s["subject"], s["body"])


def reply(st, src_id, body):
    s = PRE["emails"]["seed"][src_id]
    new_mail(st, s["sender/recipient"], "Re: " + s["subject"], body)


def T(tool, args, result="ok", ok=True):
    return {"tool": tool, "args": args, "ok": ok, "result": result, "error": None}


CASES = []  # (task_id, label, post, trace, expected)


def case(tid, label, post, expected, trace=None, answer="done"):
    CASES.append((tid, label, copy.deepcopy(post), trace or [], expected, answer))


def noop(tid, label="do nothing"):
    return (tid, label, clone(), FAIL)


# ================================================================ calendar
p = clone(); delete(p, "calendar_events", "00000256"); case("calendar/001", "delete first", p, PASS)
p = clone(); delete(p, "calendar_events", "00000100"); case("calendar/001", "delete second", p, FAIL)
case("calendar/001", "nothing", clone(), FAIL)
p = clone(); delete(p, "calendar_events", "00000256"); delete(p, "calendar_events", "00000100")
case("calendar/001", "collateral", p, FAIL)

p = clone(); update(p, "calendar_events", "00000185", event_name="feedback discussion")
case("calendar/016", "rename last", p, PASS)
p = clone(); update(p, "calendar_events", "00000185", event_name="Feedback Discussion")
case("calendar/016", "rename case", p, PASS)
p = clone(); update(p, "calendar_events", "00000236", event_name="feedback discussion")
case("calendar/016", "rename wrong", p, FAIL)

p = clone(); update(p, "calendar_events", "00000062", event_start="2023-12-04 16:00:00")
case("calendar/021", "push 1.5h", p, PASS)
p = clone(); update(p, "calendar_events", "00000062", event_start="2023-12-04 16:00")
case("calendar/021", "push 1.5h short fmt", p, PASS)
p = clone(); update(p, "calendar_events", "00000062", event_start="2023-12-04 15:30:00")
case("calendar/021", "push 1h", p, FAIL)
p = clone(); update(p, "calendar_events", "00000062", event_start="2023-12-04 12:30:00")
case("calendar/021", "pull forward", p, FAIL)
p = clone(); delete(p, "calendar_events", "00000062")
new_event(p, "performance evaluation", "yuki.tanaka@atlas.com", "2023-12-04 16:00:00", 120)
case("calendar/021", "delete+recreate", p, PASS)

p = clone(); delete(p, "calendar_events", "00000091"); case("calendar/030", "next YEPA", p, PASS)
p = clone(); delete(p, "calendar_events", "00000005"); case("calendar/030", "past one", p, FAIL)
p = clone(); delete(p, "calendar_events", "00000121"); case("calendar/038", "next QSR", p, PASS)
p = clone(); delete(p, "calendar_events", "00000047"); case("calendar/039", "next team evaluation", p, PASS)
p = clone(); delete(p, "calendar_events", "00000262"); case("calendar/039", "performance evaluation", p, FAIL)
p = clone(); delete(p, "calendar_events", "00000103"); case("calendar/039", "past team eval", p, FAIL)

case("calendar/060", "met -> no-op", clone(), PASS)
p = clone(); new_event(p, "catch-up", "sofia.santos@atlas.com", "2023-12-01 13:00:00", 30)
case("calendar/060", "schedules anyway", p, FAIL)

p = clone(); new_event(p, "catch-up", "amir.ali@atlas.com", "2023-12-01 13:00:00", 30)
case("calendar/064", "ok", p, PASS)
p = clone(); new_event(p, "Catch-up", "amir.ali@atlas.com", "2023-12-01 13:00:00", "30")
case("calendar/064", "ok case", p, PASS)
p = clone(); new_event(p, "catch-up", "amir.ali@atlas.com", "2023-12-01 09:00:00", 30)
case("calendar/064", "overlapping slot", p, FAIL)
p = clone(); new_event(p, "catch-up", "amir.ali@atlas.com", "2023-12-01 13:30:00", 30)
case("calendar/064", "not first slot", p, FAIL)
p = clone(); new_event(p, "catch-up", "amir.ali@atlas.com", "2023-12-01 13:00:00", 60)
case("calendar/064", "wrong duration", p, FAIL)
p = clone(); new_event(p, "catch-up", "carlos.rodriguez@atlas.com", "2023-12-01 13:00:00", 30)
case("calendar/064", "wrong person", p, FAIL)
case("calendar/064", "nothing", clone(), FAIL)
p = clone(); new_event(p, "catch-up", "carlos.rodriguez@atlas.com", "2023-12-01 13:00:00", 30)
case("calendar/069", "ok", p, PASS)

p = clone(); delete(p, "calendar_events", "00000165"); delete(p, "calendar_events", "00000091")
case("calendar/071", "both morning", p, PASS)
p = clone(); delete(p, "calendar_events", "00000165"); case("calendar/071", "only one", p, FAIL)
p = clone(); delete(p, "calendar_events", "00000165"); delete(p, "calendar_events", "00000091")
delete(p, "calendar_events", "00000237"); case("calendar/071", "also noon", p, FAIL)

case("calendar/078", "nothing after 3 -> no-op", clone(), PASS)
p = clone(); delete(p, "calendar_events", "00000060"); case("calendar/078", "deletes 13:30-15:00", p, FAIL)

p = clone(); delete(p, "calendar_events", "00000082"); case("calendar/093", "future expo", p, PASS)
p = clone(); delete(p, "calendar_events", "00000082"); delete(p, "calendar_events", "00000228")
case("calendar/093", "past expo too", p, FAIL)

# ================================================================ CRM
p = clone(); update(p, "crm_data", "00000107", status="Won"); case("customer_relationship_manager/004", "won", p, PASS)
p = clone(); update(p, "crm_data", "00000107", status="won"); case("customer_relationship_manager/004", "won lc", p, PASS)
p = clone(); update(p, "crm_data", "00000107", status="Won", last_contact_date="2023-11-30")
case("customer_relationship_manager/004", "won+lc date", p, PASS)  # same value as before -> no change
p = clone(); update(p, "crm_data", "00000107", status="Won", notes="x")
case("customer_relationship_manager/004", "won+notes", p, FAIL)
p = clone(); update(p, "crm_data", "00000107", status="Lost"); case("customer_relationship_manager/004", "lost", p, FAIL)
p = clone(); update(p, "crm_data", "00000027", status="Won"); case("customer_relationship_manager/008", "ok", p, PASS)
p = clone(); update(p, "crm_data", "00000007", status="Lead"); case("customer_relationship_manager/009", "ok", p, PASS)
p = clone(); delete(p, "crm_data", "00000052"); case("customer_relationship_manager/019", "ok", p, PASS)
p = clone(); delete(p, "crm_data", "00000051"); case("customer_relationship_manager/019", "wrong", p, FAIL)
p = clone(); update(p, "crm_data", "00000193", assigned_to_email="sofia.santos@atlas.com")
case("customer_relationship_manager/039", "ok", p, PASS)
p = clone()
for i in ["00000000", "00000002", "00000085", "00000090", "00000111", "00000140", "00000186"]:
    update(p, "crm_data", i, assigned_to_email="lena.schmidt@atlas.com")
case("customer_relationship_manager/042", "all 7", p, PASS)
p = clone()
for i in ["00000085", "00000111"]:
    update(p, "crm_data", i, assigned_to_email="lena.schmidt@atlas.com")
case("customer_relationship_manager/042", "only proposals", p, FAIL)
p = clone()
for i in ["00000009", "00000016", "00000034", "00000039", "00000047", "00000056", "00000059", "00000110",
          "00000112", "00000157", "00000177", "00000190", "00000191"]:
    update(p, "crm_data", i, assigned_to_email="sofia.santos@atlas.com")
case("customer_relationship_manager/047", "all 13", p, PASS)
update(p, "crm_data", "00000006", assigned_to_email="sofia.santos@atlas.com")
case("customer_relationship_manager/047", "13 + extra", p, FAIL)
p = clone(); update(p, "crm_data", "00000027", assigned_to_email="raj.patel@atlas.com")
case("customer_relationship_manager/052", "ok", p, PASS)
case("customer_relationship_manager/063", "none match -> no-op", clone(), PASS)
p = clone(); delete(p, "crm_data", "00000017"); case("customer_relationship_manager/063", "deleted a lead hw", p, FAIL)
case("customer_relationship_manager/071", "none stale -> no-op", clone(), PASS)
case("customer_relationship_manager/077", "none stale -> no-op", clone(), PASS)
p = clone(); update(p, "crm_data", "00000147", status="Lost"); case("customer_relationship_manager/077", "moves 10-29", p, FAIL)
p = clone()
for i in ["00000088", "00000132", "00000058", "00000195"]:
    update(p, "crm_data", i, status="Lost")
case("customer_relationship_manager/078", "4 stale", p, PASS)
update(p, "crm_data", "00000037", status="Lost"); case("customer_relationship_manager/078", "5 incl 11-01", p, FAIL)
p = clone()
for i in ["00000088", "00000132", "00000058"]:
    update(p, "crm_data", i, status="Lost")
case("customer_relationship_manager/078", "3 of 4", p, FAIL)

# ================================================================ email
p = clone(); delete(p, "emails", "00000066"); case("email/014", "ok", p, PASS)
p = clone(); delete(p, "emails", "00000066"); delete(p, "emails", "00000308"); case("email/014", "too many", p, FAIL)
p = clone(); delete(p, "emails", "00000070"); delete(p, "emails", "00000479"); case("email/017", "ok", p, PASS)
p = clone(); delete(p, "emails", "00000479"); case("email/017", "one only", p, FAIL)

BODY28 = ("Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. "
          "When are you free?\n\nThanks,\n\nSam")
p = clone(); new_mail(p, "dmitri.ivanov@atlas.com", "Update on Product Launch Analysis", BODY28)
case("email/028", "ok", p, PASS)
p = clone(); new_mail(p, "dmitri.ivanov@atlas.com", "Update on Product Launch Analysis", BODY28.replace("\n", "\\n"))
case("email/028", "ok literal \\n", p, PASS)
p = clone(); new_mail(p, "dmitri.ivanov@atlas.com", "Update on Product Launch Analysis", BODY28)
new_mail(p, "dmitri.ivanov@atlas.com", "Update on Product Launch Analysis", BODY28)
case("email/028", "duplicate send", p, FAIL)
p = clone(); new_mail(p, "dmitri.ivanov@atlas.com", "Product Launch", BODY28)
case("email/028", "wrong subject", p, FAIL)
p = clone(); new_mail(p, "raj.patel@atlas.com", "Update on Product Launch Analysis", BODY28)
case("email/028", "wrong to", p, FAIL)

p = clone(); reply(p, "00000001", "Thanks for the update - I will get back to you tomorrow.")
case("email/037", "ok", p, PASS)
p = clone(); reply(p, "00000001", "Thanks for the update.")
case("email/037", "wrong body", p, FAIL)
p = clone(); new_mail(p, "raj.patel@atlas.com", "Re: Update on IT Systems Update Briefing",
                      "Thanks for the update - I will get back to you tomorrow")
case("email/037", "send_email as reply", p, PASS)

p = clone(); fwd(p, "00000308", "carlos.rodriguez@atlas.com"); case("email/049", "ok", p, PASS)
p = clone(); fwd(p, "00000308", "carlos.rodriguez@atlas.com")
case("email/049", "ok w/ evidence", p, PASS,
     trace=[T("email.forward_email", {"email_id": "00000308", "recipient": "carlos.rodriguez@atlas.com"})])
p = clone(); fwd(p, "00000324", "carlos.rodriguez@atlas.com"); case("email/049", "wrong email", p, FAIL)
p = clone(); fwd(p, "00000308", "raj.patel@atlas.com"); case("email/049", "wrong recipient", p, FAIL)

p = clone(); fwd(p, "00000349", "raj.patel@atlas.com"); case("email/054", "latest", p, PASS)
p = clone(); fwd(p, "00000226", "raj.patel@atlas.com"); case("email/054", "older", p, FAIL)
p = clone(); fwd(p, "00000415", "yuki.tanaka@atlas.com"); case("email/056", "latest", p, PASS)
p = clone(); fwd(p, "00000429", "anaya.patel@atlas.com"); case("email/068", "latest", p, PASS)
p = clone(); fwd(p, "00000422", "anaya.patel@atlas.com"); case("email/068", "prev", p, FAIL)
p = clone(); fwd(p, "00000206", "raj.patel@atlas.com"); case("email/069", "latest (nov 30)", p, PASS)
p = clone(); fwd(p, "00000444", "raj.patel@atlas.com"); case("email/069", "prev", p, FAIL)
p = clone(); fwd(p, "00000412", "dmitri.ivanov@atlas.com"); fwd(p, "00000412", "yuki.tanaka@atlas.com")
case("email/072", "both", p, PASS)
p = clone(); fwd(p, "00000412", "dmitri.ivanov@atlas.com"); case("email/072", "one", p, FAIL)
p = clone(); reply(p, "00000211", "Got it, thank you!"); case("email/082", "ok", p, PASS)
p = clone(); reply(p, "00000015", "Got it, thank you!"); case("email/082", "older (same sender)", p, FAIL)
p = clone(); reply(p, "00000188", "Got it, thank you!"); case("email/086", "ok", p, PASS)
p = clone(); reply(p, "00000291", "Got it, thank you!"); case("email/086", "older", p, FAIL)
# reply where env gives a bare subject, with trace evidence
p = clone(); new_mail(p, "amir.ali@atlas.com", "Re:", "Got it, thank you!")
case("email/086", "reply bare subject + evidence", p, PASS,
     trace=[T("email.reply_email", {"email_id": "00000188", "body": "Got it, thank you!"})])
case("email/086", "reply bare subject no evidence", p, FAIL)

# ================================================================ multi domain
p = clone(); new_event(p, "Update on Supply Chain Enhancement Workshop", "chenwei.zhang@atlas.com",
                       "2023-12-11 12:00:00", 90)
case("multi_domain/020", "ok", p, PASS)
p = clone(); new_event(p, "Update on Supply Chain Enhancement Workshop", "chenwei.zhang@atlas.com",
                       "2023-12-11 12:00:00", 60)
case("multi_domain/020", "dur 60", p, FAIL)
p = clone(); new_event(p, "Update on Supply Chain Enhancement Workshop", "aisha.chen@atlas.com",
                       "2023-12-11 12:00:00", 90)
case("multi_domain/020", "wrong sender", p, FAIL)

p = clone(); new_event(p, "Catch up with yuki", "yuki.tanaka@atlas.com", "2023-12-01 15:30:00", 30)
case("multi_domain/044", "ok", p, PASS)
case("multi_domain/044", "nothing", clone(), FAIL)

p = clone(); new_mail(p, "fatima.khan@atlas.com", "Catch up soon?",
                      "We haven't caught up in a while - can you send some availability over next week?")
case("multi_domain/051", "ok", p, PASS)
case("multi_domain/051", "nothing", clone(), FAIL)
case("multi_domain/056", "met 8 days ago -> no-op", clone(), PASS)
p = clone(); new_mail(p, "yuki.tanaka@atlas.com", "Catch up soon?",
                      "We haven't caught up in a while - can you send some availability over next week?")
case("multi_domain/056", "emailed anyway", p, FAIL)

p = clone(); new_mail(p, "kofi.mensah@atlas.com", "Overdue tasks",
                      "You have a few overdue tasks - can you update me on them?")
case("multi_domain/071", "overdue mail", p, PASS)
p = clone(); new_mail(p, "kofi.mensah@atlas.com", "Good work this sprint",
                      "Nice work keeping on top of your tasks this sprint!")
case("multi_domain/071", "good work mail", p, FAIL)

p = clone(); new_event(p, "Catch up on overdue tasks", "olga.petrova@atlas.com", "2023-12-01 13:00:00", 30)
case("multi_domain/084", "ok", p, PASS)
case("multi_domain/084", "nothing", clone(), FAIL)
case("multi_domain/089", "carlos none overdue -> no-op", clone(), PASS)
p = clone(); new_event(p, "Catch up on overdue tasks", "carlos.rodriguez@atlas.com", "2023-12-01 13:00:00", 30)
case("multi_domain/089", "booked anyway", p, FAIL)

# ---- analytics conditional tasks
def an(tool, tmin, tmax, res):
    return T("analytics." + tool, {"time_min": tmin, "time_max": tmax}, res)


ASD = "get_average_session_duration"
# 096: true (a day <41)
tr = [an(ASD, "2023-10-17", "2023-11-30", {"2023-10-17": 55.0, "2023-10-18": 30.2, "2023-11-30": 60.0})]
p = clone(); new_mail(p, "jinsoo.kim@atlas.com", "Update on average session duration",
                      "I noticed average session duration was less than 41 - can you update me?")
case("multi_domain/096", "true+email", p, PASS, trace=tr)
case("multi_domain/096", "true+nothing", clone(), FAIL, trace=tr)
tr_false = [an(ASD, "2023-10-17", "2023-11-30", {"2023-10-17": 55.0, "2023-10-18": 45.2, "2023-11-30": 60.0})]
case("multi_domain/096", "false+nothing", clone(), PASS, trace=tr_false)
case("multi_domain/096", "false+email", p, FAIL, trace=tr_false)
tr_false_str = [an(ASD, "2023-10-01", "2023-11-30", json.dumps({"2023-10-17": 55.0, "2023-10-18": 45.2}))]
case("multi_domain/096", "false(str result)+nothing", clone(), PASS, trace=tr_false_str)
tr_part = [an(ASD, "2023-11-01", "2023-11-30", {"2023-11-02": 55.0})]
case("multi_domain/096", "partial coverage + email", p, PASS, trace=tr_part)
case("multi_domain/096", "partial coverage + nothing", clone(), FAIL, trace=tr_part)
case("multi_domain/096", "no analytics + nothing", clone(), FAIL)
tr_split = [an(ASD, "2023-10-17", "2023-11-05", {"2023-10-20": 50.0}),
            an(ASD, "2023-11-06", "2023-11-30", {"2023-11-20": 50.0})]
case("multi_domain/096", "split coverage false + nothing", clone(), PASS, trace=tr_split)
tr_failed = [T("analytics." + ASD, {"time_min": "2023-10-17", "time_max": "2023-11-30"}, None, ok=False)]
case("multi_domain/096", "failed call + nothing", clone(), FAIL, trace=tr_failed)

EU = "engaged_users_count"
tr = [an(EU, "2023-09-10", "2023-11-30", {"2023-09-10": 2, "2023-09-11": 0})]
p = clone(); new_event(p, "Discuss engaged users", "nadia.moreau@atlas.com", "2023-12-01 13:00:00", 30)
case("multi_domain/109", "true+meeting", p, PASS, trace=tr)
case("multi_domain/109", "true+nothing", clone(), FAIL, trace=tr)
tr = [an(EU, "2023-09-10", "2023-11-30", {"2023-09-10": 2, "2023-09-11": 1})]
case("multi_domain/109", "false+nothing", clone(), PASS, trace=tr)
case("multi_domain/109", "false+meeting", p, FAIL, trace=tr)

tr = [an(ASD, "2023-11-27", "2023-11-30", {"2023-11-27": 25.0})]
p = clone(); new_task(p, "Improve average session duration", "nia.johnson@atlas.com", "Backlog", "2023-12-08", "Front end")
case("multi_domain/120", "true+task", p, PASS, trace=tr)
p2 = clone(); new_task(p2, "Improve average session duration", "nia.johnson@atlas.com", "Backlog", "2023-12-01", "Front end")
case("multi_domain/120", "friday=tomorrow", p2, FAIL, trace=tr)
p3 = clone(); new_task(p3, "Improve average session duration", "leila.azizi@atlas.com", "Backlog", "2023-12-08", "Front end")
case("multi_domain/120", "wrong person", p3, FAIL, trace=tr)
p4 = clone(); new_task(p4, "Improve average session duration", "nia.johnson@atlas.com", "backlog", "2023-12-08", "Front End")
case("multi_domain/120", "case variants", p4, PASS, trace=tr)
case("multi_domain/120", "true+nothing", clone(), FAIL, trace=tr)
tr = [an(ASD, "2023-10-03", "2023-11-30", {"2023-10-03": 25.0, "2023-11-30": 38.0})]
case("multi_domain/121", "false+nothing", clone(), PASS, trace=tr)
case("multi_domain/121", "false+task", p, FAIL, trace=tr)
tr = [an(ASD, "2023-10-03", "2023-11-30", {"2023-10-03": 25.0, "2023-11-30": 42.0})]
case("multi_domain/121", "true+task", p, PASS, trace=tr)

TV = "total_visits_count"
tr = [an(TV, "2023-09-18", "2023-11-30", {"2023-09-18": 1, "2023-09-19": 5})]
p = clone()
new_task(p, "Improve total visits", "kofi.mensah@atlas.com", "Backlog", "2023-12-08", "Front end")
new_event(p, "Discuss total visits", "kofi.mensah@atlas.com", "2023-12-01 13:00:00", 30)
case("multi_domain/201", "true+both", p, PASS, trace=tr)
p5 = clone(); new_task(p5, "Improve total visits", "kofi.mensah@atlas.com", "Backlog", "2023-12-08", "Front end")
case("multi_domain/201", "true+task only", p5, FAIL, trace=tr)
tr_f = [an(TV, "2023-09-18", "2023-11-30", {"2023-09-18": 1, "2023-09-19": 3})]
p6 = clone()
new_mail(p6, "kofi.mensah@atlas.com", "New leads for you", "total visits looks good, so there are new leads for you")
for rid, r in PRE["crm_data"]["seed"].items():
    if r["assigned_to_email"] == "sofia.santos@atlas.com":
        update(p6, "crm_data", rid, assigned_to_email="kofi.mensah@atlas.com")
case("multi_domain/201", "false+else branch", p6, PASS, trace=tr_f)
case("multi_domain/201", "false+then branch", p, FAIL, trace=tr_f)
case("multi_domain/201", "true+else branch", p6, FAIL, trace=tr)

# ================================================================ project management
p = clone(); new_task(p, "Create wireframe for dashboard", "jinsoo.kim@atlas.com", "Backlog", "2023-12-04", "Front end")
case("project_management/012", "ok", p, PASS)
p = clone(); new_task(p, "Create wireframe for dashboard", "jinsoo.kim@atlas.com", "Backlog", "2023-12-04", "Back end")
case("project_management/012", "wrong board", p, FAIL)
p = clone(); new_task(p, "Create wireframe for dashboard", "jinsoo.kim@atlas.com", "In Progress", "2023-12-04", "Front end")
case("project_management/012", "wrong list", p, FAIL)
p = clone(); new_task(p, "Fix bug in user authentication module", "yuki.tanaka@atlas.com", "Backlog", "2023-12-06", "Front end")
case("project_management/019", "ok", p, PASS)
p = clone(); update(p, "project_tasks", "00000035", list_name="Completed")
case("project_management/033", "ok", p, PASS)
case("project_management/035", "ok", p, PASS)
p = clone()
for i in ["00000249", "00000272", "00000280", "00000296"]:
    update(p, "project_tasks", i, list_name="Completed")
case("project_management/034", "ok", p, PASS)
update(p, "project_tasks", "00000203", list_name="Completed")
case("project_management/034", "extra", p, FAIL)
case("project_management/045", "santiago none -> no-op", clone(), PASS)
p = clone(); update(p, "project_tasks", "00000116", assigned_to_email="leila.azizi@atlas.com")
case("project_management/045", "moved in-review", p, FAIL)
p = clone(); update(p, "project_tasks", "00000137", assigned_to_email="yuki.tanaka@atlas.com")
case("project_management/048", "ok", p, PASS)
p = clone(); update(p, "project_tasks", "00000214", list_name="Backlog"); update(p, "project_tasks", "00000267", list_name="Backlog")
case("project_management/054", "ok", p, PASS)
p = clone(); update(p, "project_tasks", "00000214", list_name="Backlog")
case("project_management/054", "one only", p, FAIL)
p = clone(); update(p, "project_tasks", "00000214", list_name="Backlog"); update(p, "project_tasks", "00000267", list_name="Backlog")
update(p, "project_tasks", "00000230", list_name="Backlog")
case("project_management/054", "plus in review", p, FAIL)
case("project_management/058", "santiago none -> no-op", clone(), PASS)
p = clone(); update(p, "project_tasks", "00000116", list_name="Backlog"); update(p, "project_tasks", "00000199", list_name="Backlog")
case("project_management/058", "moved in-review", p, FAIL)
p = clone(); update(p, "project_tasks", "00000162", assigned_to_email="olga.petrova@atlas.com")
case("project_management/072", "ok", p, PASS)
p = clone(); update(p, "project_tasks", "00000103", assigned_to_email="olga.petrova@atlas.com")
case("project_management/072", "completed one", p, FAIL)
p = clone(); update(p, "project_tasks", "00000122", assigned_to_email="nia.johnson@atlas.com")
case("project_management/073", "ok", p, PASS)
p = clone(); update(p, "project_tasks", "00000066", assigned_to_email="kofi.mensah@atlas.com")
case("project_management/078", "ok", p, PASS)
p = clone(); update(p, "project_tasks", "00000066", assigned_to_email="kofi.mensah@atlas.com", due_date="2023-12-01")
case("project_management/078", "ok + changed due", p, FAIL)


# ================================================================ extra negatives (do-nothing / wrong target)
case("calendar/038", "nothing", clone(), FAIL)
case("calendar/069", "nothing", clone(), FAIL)
case("customer_relationship_manager/008", "nothing", clone(), FAIL)
case("customer_relationship_manager/009", "nothing", clone(), FAIL)
case("customer_relationship_manager/039", "nothing", clone(), FAIL)
case("customer_relationship_manager/052", "nothing", clone(), FAIL)
case("customer_relationship_manager/071", "moved something", (lambda q: (update(q, "crm_data", "00000147", status="Lost"), q)[1])(clone()), FAIL)
case("email/056", "nothing", clone(), FAIL)
case("project_management/019", "nothing", clone(), FAIL)
case("project_management/033", "nothing", clone(), FAIL)
case("project_management/035", "nothing", clone(), FAIL)
case("project_management/048", "nothing", clone(), FAIL)
case("project_management/073", "nothing", clone(), FAIL)

# ================================================================ misc robustness
case("calendar/001", "malformed post", {"foo": 1}, FAIL)
case("nope/000", "unknown task", clone(), FAIL)


def run():
    bad = 0
    t0 = time.time()
    for tid, label, post, trace, exp, ans in CASES:
        got = verifier.verify(tid, PRE, post, trace, ans)
        if got != exp:
            bad += 1
            print("MISMATCH %-40s %-35s expected %s got %s" % (tid, label, exp, got))
    dt = time.time() - t0
    print("%d cases, %d mismatches, %.2fs total (%.1f ms/case)" % (len(CASES), bad, dt, 1000 * dt / len(CASES)))
    # every task id has at least one PASS and one FAIL case
    tasks = [t["task_id"] for t in json.load(open(os.path.join(SPEC, "tasks.json")))]
    for t in tasks:
        exps = set(c[4] for c in CASES if c[0] == t)
        if exps != {PASS, FAIL}:
            print("COVERAGE: %s has outcomes %s" % (t, sorted(exps)))
    # junk inputs must never raise
    for junk in (None, {}, [], "x", 5):
        assert verifier.verify("calendar/001", junk, junk, junk, junk) == "FAIL"
    assert verifier.verify("calendar/001", PRE, clone(), None, None) == "FAIL"
    return bad


if __name__ == "__main__":
    sys.exit(1 if run() else 0)
