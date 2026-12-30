"""Hand-made episode tests for verifier.py.

Run with ``SPEC_DIR=/path/to/spec python test_verifier.py``.  The tests use
the real pre-state from the specification and apply representative tool
effects by hand.
"""

import copy
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import verifier as v

SPEC_DIR = os.environ.get(
    "SPEC_DIR",
    "<data>/"
    "spec",
)
_PRE_PATH = os.path.join(SPEC_DIR, "pre_states", "state_000.json")
if not os.path.exists(_PRE_PATH):
    print("spec not found at %s; skipping" % _PRE_PATH)
    raise SystemExit(0)
PRE = json.load(open(_PRE_PATH))
FAILURES = []


def cp():
    return copy.deepcopy(PRE)


def upd(state, table, rid, **fields):
    state[table]["seed"][rid].update(fields)


def dele(state, table, rid):
    del state[table]["seed"][rid]


def add(state, table, record):
    state[table]["new"].append(record)


def check(task_id, post, expected="PASS", trace=None, answer=None):
    got = v.verify(task_id, PRE, post, trace or [], answer)
    if got != expected:
        FAILURES.append((task_id, expected, got))


def trace(tool, result, args=None):
    return [{"tool": tool, "args": args or {}, "ok": True,
             "result": result, "error": None}]


def email(rid, to, subject, body):
    return {"email_id": rid, "inbox/outbox": "outbox",
            "sender/recipient": to, "subject": subject,
            "sent_datetime": "2023-11-30 01:00:00", "body": body}


def event(rid, name, to, start, duration):
    return {"event_id": rid, "event_name": name, "participant_email": to,
            "event_start": start, "duration": str(duration)}


def task(rid, name, to, list_name, due, board):
    return {"task_id": rid, "task_name": name, "assigned_to_email": to,
            "list_name": list_name, "due_date": due, "board": board}


def run():
    # Unchanged state for tasks whose correct action is a no-op.
    for task_id in [
        "calendar/060", "calendar/078",
        "customer_relationship_manager/042",
        "customer_relationship_manager/063",
        "customer_relationship_manager/071",
        "customer_relationship_manager/077",
        "project_management/045", "project_management/058",
        "multi_domain/056", "multi_domain/089",
    ]:
        check(task_id, cp())

    # Calendar deletions / updates.
    state = cp(); dele(state, "calendar_events", "00000256")
    check("calendar/001", state)
    state = cp(); upd(state, "calendar_events", "00000185", event_name="feedback discussion")
    check("calendar/016", state)
    state = cp(); upd(state, "calendar_events", "00000062", event_start="2023-12-04 16:00:00")
    check("calendar/021", state)
    state = cp(); dele(state, "calendar_events", "00000091")
    check("calendar/030", state)
    state = cp(); dele(state, "calendar_events", "00000121")
    check("calendar/038", state)
    state = cp(); dele(state, "calendar_events", "00000047")
    check("calendar/039", state)
    state = cp(); dele(state, "calendar_events", "00000165"); dele(state, "calendar_events", "00000091")
    check("calendar/071", state)
    state = cp(); dele(state, "calendar_events", "00000082")
    check("calendar/093", state)
    state = cp(); add(state, "calendar_events", event("00000999", "catch-up", "amir.ali@atlas.com", "2023-12-01 13:00:00", 30))
    check("calendar/064", state)
    state = cp(); add(state, "calendar_events", event("00000999", "catch-up", "carlos.rodriguez@atlas.com", "2023-12-01 13:00:00", 30))
    check("calendar/069", state)

    # CRM.
    state = cp(); upd(state, "crm_data", "00000107", status="Won")
    check("customer_relationship_manager/004", state)
    state = cp(); upd(state, "crm_data", "00000027", status="Won")
    check("customer_relationship_manager/008", state)
    state = cp(); upd(state, "crm_data", "00000007", status="Lead")
    check("customer_relationship_manager/009", state)
    state = cp(); dele(state, "crm_data", "00000052")
    check("customer_relationship_manager/019", state)
    state = cp(); upd(state, "crm_data", "00000193", assigned_to_email="sofia.santos@atlas.com")
    check("customer_relationship_manager/039", state)
    state = cp()
    for rid in ("00000034", "00000110", "00000177"):
        upd(state, "crm_data", rid, assigned_to_email="sofia.santos@atlas.com")
    check("customer_relationship_manager/047", state)
    state = cp(); upd(state, "crm_data", "00000027", assigned_to_email="raj.patel@atlas.com")
    check("customer_relationship_manager/052", state)
    state = cp()
    for rid in ("00000058", "00000088", "00000132", "00000195"):
        upd(state, "crm_data", rid, status="Lost")
    check("customer_relationship_manager/078", state)

    # Email.
    state = cp(); dele(state, "emails", "00000066")
    check("email/014", state)
    state = cp(); dele(state, "emails", "00000070"); dele(state, "emails", "00000479")
    check("email/017", state)
    body = ("Hey dmitri,\n\nI have some ideas for the process review that I'd like "
            "to run by you. When are you free?\n\nThanks,\n\nSam")
    state = cp(); add(state, "emails", email("00000500", "dmitri.ivanov@atlas.com",
                                            "Update on Product Launch Analysis", body))
    check("email/028", state)
    state = cp(); add(state, "emails", email("00000500", "raj.patel@atlas.com",
                                            "Re: Update on IT Systems Update Briefing",
                                            "Thanks for the update - I will get back to you tomorrow."))
    check("email/037", state, trace=trace(
        "email.reply_email", "ok",
        {"email_id": "00000001", "body": "Thanks for the update - I will get back to you tomorrow."}))

    def forward_case(task_id, src, to):
        original = PRE["emails"]["seed"][src]
        state = cp()
        add(state, "emails", email("00000500", to, "Fwd: " + original["subject"],
                                   "Forwarded:\n" + original["body"]))
        check(task_id, state, trace=trace(
            "email.forward_email", "ok", {"email_id": src, "recipient": to}))

    forward_case("email/049", "00000308", "carlos.rodriguez@atlas.com")
    forward_case("email/054", "00000349", "raj.patel@atlas.com")
    forward_case("email/056", "00000415", "yuki.tanaka@atlas.com")
    forward_case("email/068", "00000429", "anaya.patel@atlas.com")
    forward_case("email/069", "00000206", "raj.patel@atlas.com")

    original = PRE["emails"]["seed"]["00000412"]
    state = cp()
    for i, to in enumerate(("dmitri.ivanov@atlas.com", "yuki.tanaka@atlas.com")):
        add(state, "emails", email("0000050%d" % i, to, "Fwd: " + original["subject"],
                                   "Forwarded:\n" + original["body"]))
    check("email/072", state, trace=[
        {"tool": "email.forward_email", "args": {"email_id": "00000412", "recipient": to},
         "ok": True, "result": "ok", "error": None}
        for to in ("dmitri.ivanov@atlas.com", "yuki.tanaka@atlas.com")
    ])

    for task_id, src, to in [
        ("email/082", "00000211", "chenwei.zhang@atlas.com"),
        ("email/086", "00000188", "amir.ali@atlas.com"),
    ]:
        original = PRE["emails"]["seed"][src]
        state = cp()
        add(state, "emails", email("00000500", to, "Re: " + original["subject"],
                                   "Got it, thank you!"))
        check(task_id, state, trace=trace(
            "email.reply_email", "ok", {"email_id": src, "body": "Got it, thank you!"}))

    # Project management.
    state = cp(); add(state, "project_tasks", task("00000999", "Create wireframe for dashboard",
                                                   "jinsoo.kim@atlas.com", "Backlog", "2023-12-04", "Front end"))
    check("project_management/012", state)
    state = cp(); add(state, "project_tasks", task("00000999", "Fix bug in user authentication module",
                                                   "yuki.tanaka@atlas.com", "Backlog", "2023-12-06", "Front end"))
    check("project_management/019", state)
    for task_id in ("project_management/033", "project_management/035"):
        state = cp()
        for rid, record in PRE["project_tasks"]["seed"].items():
            if record["assigned_to_email"] == "fatima.khan@atlas.com" and record["list_name"] == "In Review":
                upd(state, "project_tasks", rid, list_name="Completed")
        check(task_id, state)
    state = cp()
    for rid, record in PRE["project_tasks"]["seed"].items():
        if record["assigned_to_email"] == "luis.ortiz@atlas.com" and record["list_name"] == "In Review":
            upd(state, "project_tasks", rid, list_name="Completed")
    check("project_management/034", state)
    state = cp()
    for rid, record in PRE["project_tasks"]["seed"].items():
        if record["assigned_to_email"] == "chenwei.zhang@atlas.com" and record["list_name"] == "In Progress":
            upd(state, "project_tasks", rid, assigned_to_email="yuki.tanaka@atlas.com")
    check("project_management/048", state)
    state = cp()
    for rid, record in PRE["project_tasks"]["seed"].items():
        if record["assigned_to_email"] == "jinsoo.kim@atlas.com" and record["list_name"] == "In Progress":
            upd(state, "project_tasks", rid, list_name="Backlog")
    check("project_management/054", state)
    for task_id, rid, to in [
        ("project_management/072", "00000162", "olga.petrova@atlas.com"),
        ("project_management/073", "00000122", "nia.johnson@atlas.com"),
        ("project_management/078", "00000066", "kofi.mensah@atlas.com"),
    ]:
        state = cp(); upd(state, "project_tasks", rid, assigned_to_email=to)
        check(task_id, state)

    # Multi-domain.
    state = cp(); add(state, "calendar_events", event(
        "00000999", "Update on Supply Chain Enhancement Workshop", "chenwei.zhang@atlas.com",
        "2023-12-11 12:00:00", 90))
    check("multi_domain/020", state)
    state = cp(); add(state, "calendar_events", event(
        "00000999", "Catch up with yuki", "yuki.tanaka@atlas.com", "2023-12-01 15:30:00", 30))
    check("multi_domain/044", state)
    state = cp(); add(state, "emails", email(
        "00000500", "fatima.khan@atlas.com", "Catch up soon?",
        "We haven't caught up in a while - can you send some availability over next week?"))
    check("multi_domain/051", state)
    state = cp(); add(state, "emails", email(
        "00000500", "kofi.mensah@atlas.com", "Overdue tasks",
        "You have a few overdue tasks - can you update me on them?"))
    check("multi_domain/071", state)
    state = cp(); add(state, "calendar_events", event(
        "00000999", "Catch up on overdue tasks", "olga.petrova@atlas.com", "2023-12-01 13:00:00", 30))
    check("multi_domain/084", state)
    state = cp(); add(state, "emails", email(
        "00000500", "jinsoo.kim@atlas.com", "Update on average session duration",
        "I noticed average session duration was less than 41 - can you update me?"))
    check("multi_domain/096", state, trace=trace(
        "analytics.get_average_session_duration", {"2023-10-17": 40.9}))
    state = cp(); add(state, "calendar_events", event(
        "00000999", "Discuss engaged users", "nadia.moreau@atlas.com", "2023-12-01 13:00:00", 30))
    check("multi_domain/109", state, trace=trace(
        "analytics.engaged_users_count", {"2023-09-10": 0, "2023-09-11": 2}))
    state = cp(); add(state, "project_tasks", task(
        "00000999", "Improve average session duration", "nia.johnson@atlas.com",
        "Backlog", "2023-12-08", "Front end"))
    check("multi_domain/120", state, trace=trace(
        "analytics.get_average_session_duration", {"2023-11-27": 20.0}))
    check("multi_domain/121", state, trace=trace(
        "analytics.get_average_session_duration", {"2023-10-03": 41.5}))
    state = cp()
    add(state, "project_tasks", task("00000999", "Improve total visits", "kofi.mensah@atlas.com",
                                     "Backlog", "2023-12-08", "Front end"))
    add(state, "calendar_events", event("00000998", "Discuss total visits", "kofi.mensah@atlas.com",
                                        "2023-12-01 13:00:00", 30))
    check("multi_domain/201", state, trace=trace(
        "analytics.total_visits_count", {"2023-09-18": 4}))
    state = cp()
    add(state, "emails", email("00000500", "kofi.mensah@atlas.com", "New leads for you",
                               "total visits looks good, so there are new leads for you"))
    for rid, record in PRE["crm_data"]["seed"].items():
        if record["assigned_to_email"] == "sofia.santos@atlas.com" and record["status"] == "Lead":
            upd(state, "crm_data", rid, assigned_to_email="kofi.mensah@atlas.com")
    check("multi_domain/201", state, trace=trace(
        "analytics.total_visits_count", {"2023-09-18": 3}))

    # Negative examples.
    state = cp(); dele(state, "calendar_events", "00000100")
    check("calendar/001", state, "FAIL")
    state = cp(); upd(state, "crm_data", "00000107", status="Lost")
    check("customer_relationship_manager/004", state, "FAIL")
    state = cp(); upd(state, "crm_data", "00000034", assigned_to_email="sofia.santos@atlas.com")
    check("customer_relationship_manager/042", state, "FAIL")
    state = cp(); dele(state, "emails", "00000066"); dele(state, "emails", "00000183")
    check("email/014", state, "FAIL")
    check("email/049", cp(), "FAIL")
    state = cp(); add(state, "project_tasks", task(
        "00000999", "Create wireframe for dashboard", "jinsoo.kim@atlas.com",
        "Backlog", "2023-12-05", "Front end"))
    check("project_management/012", state, "FAIL")
    state = cp(); add(state, "calendar_events", event(
        "00000999", "Catch up on overdue tasks", "carlos.rodriguez@atlas.com",
        "2023-12-01 13:00:00", 30))
    check("multi_domain/089", state, "FAIL")

    # Never raises.
    for args in [
        ("nope", {}, {}, [], None),
        ("calendar/001", None, None, None, None),
        ("calendar/001", {}, {}, [], None),
    ]:
        check(args[0], args[1], "FAIL", trace=args[3], answer=args[4])

    if FAILURES:
        for item in FAILURES:
            print("FAILED", item)
        raise SystemExit(1)
    print("all verifier tests passed")


if __name__ == "__main__":
    run()
