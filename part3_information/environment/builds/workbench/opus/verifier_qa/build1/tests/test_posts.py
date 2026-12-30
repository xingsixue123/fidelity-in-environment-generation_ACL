"""Verifier checks on hand-built post-states (rows the reference env could store even
though this env rejects the call that would produce them)."""
import copy, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from verifier import verify

SPEC = "<data>/spec"
PRE = json.load(open(os.path.join(SPEC, "pre_states", "state_000.json")))
TS = {"$type": "Timestamp", "value": "2023-11-30 00:00:00"}
bad = 0

def post_with(table, rows):
    p = copy.deepcopy(PRE)
    p[table]["new"] = rows
    return p

def ev(name, who, start, dur):
    return {"duration": dur, "event_name": name, "event_start": start, "participant_email": who}

def mail(to, subj, body):
    return {"body": body, "inbox/outbox": "outbox", "sender/recipient": to, "sent_datetime": TS, "subject": subj}

def expect(tid, post, want, trace=None, why=""):
    global bad
    got = verify(tid, PRE, post, trace or [], None)
    if got != want:
        bad += 1
        print("FAILED", tid, why, got)

B412 = PRE["emails"]["seed"]["00000412"]["body"]
S412 = PRE["emails"]["seed"]["00000412"]["subject"]
expect("email/072", post_with("emails", [mail("dmitri.ivanov@atlas.com, yuki.tanaka@atlas.com", "FW: " + S412, B412)]), "FAIL", why="joint recipient")
expect("email/072", post_with("emails", [mail("dmitri.ivanov@atlas.com", "FW: " + S412, B412), mail("yuki.tanaka@atlas.com", "FW: FW: " + S412, B412)]), "PASS", why="fw of outbox copy")
expect("multi_domain/044", post_with("calendar_events", [ev("Catch up with yuki", "yuki.tanaka@atlas.com", "2023-12-01T15:30:00", "30")]), "FAIL", why="T format")
expect("calendar/064", post_with("calendar_events", [ev("catch-up", "amir.ali@atlas.com", "2023-12-01 13:00:00", "30.0")]), "FAIL", why="30.0")
expect("calendar/064", post_with("calendar_events", [ev("catch-up", "amir.ali@atlas.com", "2023-12-01 13:00:00", 30)]), "PASS", why="int 30")
expect("calendar/064", post_with("calendar_events", [ev("catch-up", "amir.ali@atlas.com", "2023-12-01 13:00:00", "half an hour")]), "FAIL", why="words")
expect("calendar/064", post_with("calendar_events", [ev("'catch-up'", "amir.ali@atlas.com", "2023-12-01 13:00:00", "30")]), "FAIL", why="kept quotes")
body028 = "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam"
expect("email/028", post_with("emails", [mail("dmitri.ivanov@atlas.com", "Update on Product Launch Analysis", body028)]), "PASS")
expect("email/028", post_with("emails", [mail("dmitri.ivanov@atlas.com", "Update on Product Launch Analysis", body028.replace("\n\n", "\n"))]), "FAIL", why="single breaks")
expect("email/028", post_with("emails", [mail("dmitri.ivanov@atlas.com", "update on product launch analysis", body028)]), "FAIL", why="subject case")
expect("email/028", post_with("emails", [mail("dmitri.ivanov@atlas.com", "Update on Product Launch Analysis", body028 + "\n\nSent from my phone")]), "FAIL", why="signature")
expect("email/037", post_with("emails", [mail("raj.patel@atlas.com", "Re: Update on IT Systems Update Briefing", "Thanks for the update - I will get back to you tomorrow.")]), "PASS")
expect("email/037", post_with("emails", [mail("raj.patel@atlas.com", "Update on IT Systems Update Briefing", "Thanks for the update – I will get back to you tomorrow.")]), "FAIL", why="en dash")
expect("email/037", post_with("emails", [mail("raj.patel@atlas.com", "Following up", "Thanks for the update - I will get back to you tomorrow.")]), "FAIL", why="other subject")
B349 = PRE["emails"]["seed"]["00000349"]["body"]
expect("email/054", post_with("emails", [mail("raj.patel@atlas.com", "Task Update on Add animation to form submission button", B349)]), "PASS", why="no prefix")
expect("email/054", post_with("emails", [mail("raj.patel@atlas.com", "FW: Task Update on Add animation to form submission button", B349.replace("\\n", "\n"))]), "FAIL", why="re-rendered body")
B415, B310 = PRE["emails"]["seed"]["00000415"]["body"], PRE["emails"]["seed"]["00000310"]["body"]
expect("email/056", post_with("emails", [mail("yuki.tanaka@atlas.com", "FW: Task Update on Design logo for blog", B310[:-5] + "\n" + B415)]), "FAIL", why="near copy of another body")
expect("email/056", post_with("emails", [mail("yuki.tanaka@atlas.com", "FW: Task Update on Design logo for blog", "Yuki - see Lena's note below.\n\n" + B415)]), "PASS", why="cover note")
# sent then deleted (post looks fine but the trace shows two sends)
p = post_with("emails", [mail("chenwei.zhang@atlas.com", "Task Update on Fix alignment issue in homepage", "Got it, thank you!")])
tr = [{"tool": "email.reply_email", "args": {"email_id": "00000211", "body": "ok"}, "ok": True, "result": "Email replied successfully.", "error": None},
      {"tool": "email.delete_email", "args": {"email_id": "00000500"}, "ok": True, "result": "Email deleted successfully.", "error": None},
      {"tool": "email.reply_email", "args": {"email_id": "00000211", "body": "Got it, thank you!"}, "ok": True, "result": "Email replied successfully.", "error": None}]
expect("email/082", p, "FAIL", trace=tr, why="sent-then-deleted")
expect("email/082", p, "PASS", trace=tr[2:], why="single send")
# failed calls in the trace are free
tr2 = [{"tool": "email.send_email", "args": {}, "ok": False, "result": None, "error": "missing"}] + tr[2:]
expect("email/082", p, "PASS", trace=tr2, why="failed send is free")
# due date alternatives
def task(due, name="Improve average session duration", who="nia.johnson@atlas.com", board="Front end", lst="Backlog"):
    return {"assigned_to_email": who, "board": board, "due_date": due, "list_name": lst, "task_name": name}
expect("multi_domain/121", post_with("project_tasks", [task("2023-12-08")]), "PASS")
expect("multi_domain/121", post_with("project_tasks", [task("2023-12-01")]), "PASS")
expect("multi_domain/121", post_with("project_tasks", [task("2023-12-8")]), "FAIL", why="non-canonical date")
expect("multi_domain/121", post_with("project_tasks", [task("2023-12-08", board="front-end")]), "FAIL", why="board spelling")
expect("multi_domain/121", post_with("project_tasks", [task("2023-12-08", name="improve average session duration")]), "FAIL", why="quoted name case")
expect("multi_domain/121", post_with("project_tasks", [task("2023-12-08"), task("2023-12-08")]), "FAIL", why="duplicate")
expect("project_management/012", post_with("project_tasks", [task("2023-12-04", name=" create Wireframe for dashboard ", who="jinsoo.kim@atlas.com")]), "PASS", why="unquoted name ci")
# changed cell restored to a different value
p = copy.deepcopy(PRE); p["crm_data"]["seed"]["00000107"]["status"] = "Won"; p["crm_data"]["seed"]["00000107"]["notes"] = None
expect("customer_relationship_manager/004", p, "FAIL", why="notes nulled")
p = copy.deepcopy(PRE); p["crm_data"]["seed"]["00000107"]["status"] = "Won"
expect("customer_relationship_manager/004", p, "PASS")
# answer is never judged; refusal on a no-change task passes
expect("calendar/060", copy.deepcopy(PRE), "PASS")
# directory / analytics tampering
p = copy.deepcopy(PRE); p["analytics_data"]["rows"] = 999
expect("calendar/060", p, "FAIL", why="analytics changed")
print("ALL OK" if not bad else f"{bad} FAILURES")
sys.exit(1 if bad else 0)
