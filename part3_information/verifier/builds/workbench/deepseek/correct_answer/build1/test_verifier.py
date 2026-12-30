"""Hand-made regression tests for verifier.py (not used for grading)."""

import copy
import json
import os
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from verifier import verify, FAIL, PASS

SPEC = "<data>/spec"
REF = "<data>/correct_answers"

with open(os.path.join(SPEC, "pre_states/state_000.json")) as f:
    PRE = json.load(f)

IDF = {
    "calendar_events": "event_id",
    "crm_data": "customer_id",
    "emails": "email_id",
    "project_tasks": "task_id",
}
COUNTER = [90000000]


def clone():
    return copy.deepcopy(PRE)


def update(state, table, ident, field, value):
    rec = state[table]["seed"].get(str(ident))
    if rec is not None:
        rec[field] = value
        return
    for row in state[table]["new"]:
        if str(row.get(IDF[table])) == str(ident):
            row[field] = value
            return
    raise KeyError(ident)


def delete(state, table, ident):
    state[table]["seed"].pop(str(ident), None)
    state[table]["new"] = [r for r in state[table]["new"]
                           if str(r.get(IDF[table])) != str(ident)]


def create(state, table, **fields):
    COUNTER[0] += 1
    row = dict(fields)
    row[IDF[table]] = str(COUNTER[0])
    state[table].setdefault("new", []).append(row)
    return row


def simulate(calls):
    state = clone()
    for call in calls:
        tool = call.get("tool", "")
        args = call.get("args", {}) or {}
        if tool == "calendar.delete_event":
            delete(state, "calendar_events", args.get("event_id"))
        elif tool == "calendar.update_event" and args.get("field"):
            update(state, "calendar_events", args.get("event_id"),
                   args["field"], args.get("new_value"))
        elif tool == "calendar.create_event":
            create(state, "calendar_events",
                   event_name=args.get("event_name"),
                   participant_email=args.get("participant_email"),
                   event_start=args.get("event_start"),
                   duration=args.get("duration"))
        elif tool == "customer_relationship_manager.delete_customer":
            delete(state, "crm_data", args.get("customer_id"))
        elif tool == "customer_relationship_manager.update_customer" and args.get("field"):
            update(state, "crm_data", args.get("customer_id"),
                   args["field"], args.get("new_value"))
        elif tool == "email.delete_email":
            delete(state, "emails", args.get("email_id"))
        elif tool == "email.send_email":
            create(state, "emails", **{"inbox/outbox": "outbox",
                   "sender/recipient": args.get("recipient"),
                   "subject": args.get("subject"),
                   "sent_datetime": "2023-11-30 00:00:00",
                   "body": args.get("body")})
        elif tool == "email.forward_email":
            src = state["emails"]["seed"].get(str(args.get("email_id")))
            if src:
                create(state, "emails", **{"inbox/outbox": "outbox",
                       "sender/recipient": args.get("recipient"),
                       "subject": "FW: " + str(src.get("subject")),
                       "sent_datetime": "2023-11-30 00:00:00",
                       "body": src.get("body")})
        elif tool == "email.reply_email":
            src = state["emails"]["seed"].get(str(args.get("email_id")))
            if src:
                create(state, "emails", **{"inbox/outbox": "outbox",
                       "sender/recipient": src.get("sender/recipient"),
                       "subject": "Re: " + str(src.get("subject")),
                       "sent_datetime": "2023-11-30 00:00:00",
                       "body": args.get("body")})
        elif tool == "project_management.create_task":
            create(state, "project_tasks",
                   task_name=args.get("task_name"),
                   assigned_to_email=args.get("assigned_to_email"),
                   list_name=args.get("list_name"),
                   due_date=args.get("due_date"),
                   board=args.get("board"))
        elif tool == "project_management.delete_task":
            delete(state, "project_tasks", args.get("task_id"))
        elif tool == "project_management.update_task" and args.get("field"):
            update(state, "project_tasks", args.get("task_id"),
                   args["field"], args.get("new_value"))
    return state


def run(task_id, state=None, trace=None, answer=None):
    if state is None:
        state = clone()
    return verify(task_id, PRE, state, trace or [], answer)


def test_all_references_pass():
    with open(os.path.join(SPEC, "tasks.json")) as f:
        tasks = json.load(f)
    for task in tasks:
        tid = task["task_id"]
        with open(os.path.join(REF, tid + ".json")) as f:
            ref = json.load(f)
        post = simulate(ref.get("tool_calls", []))
        assert run(tid, post, ref.get("tool_calls", []), ref.get("final_answer")) == PASS, tid


def test_wrong_calendar_delete():
    s = clone()
    delete(s, "calendar_events", "00000256")
    delete(s, "calendar_events", "00000100")  # unrelated event on Dec 13
    assert run("calendar/001", s) == FAIL


def test_wrong_calendar_name():
    s = clone()
    update(s, "calendar_events", "00000185", "event_name", "not the requested name")
    assert run("calendar/016", s) == FAIL


def test_wrong_shift():
    s = clone()
    update(s, "calendar_events", "00000062", "event_start", "2023-12-04 15:30:00")
    assert run("calendar/021", s) == FAIL


def test_extra_event_in_noop():
    s = clone()
    create(s, "calendar_events", event_name="unrequested", participant_email="x@y.z",
           event_start="2023-12-01 09:00:00", duration="30")
    assert run("calendar/060", s) == FAIL


def test_email_wrong_body():
    s = clone()
    create(s, "emails", **{"inbox/outbox": "outbox",
           "sender/recipient": "dmitri.ivanov@atlas.com",
           "subject": "Update on Product Launch Analysis",
           "sent_datetime": "2023-11-30 00:00:00",
           "body": "wrong"})
    assert run("email/028", s) == FAIL


def test_email_delete_incomplete():
    s = clone()
    delete(s, "emails", "00000479")
    assert run("email/017", s) == FAIL


def test_email_delete_extra():
    s = clone()
    delete(s, "emails", "00000479")
    delete(s, "emails", "00000070")
    delete(s, "emails", "00000066")  # Nia's email, not Nadia's
    assert run("email/017", s) == FAIL


def test_crm_partial_multi_update():
    s = clone()
    for ident in ("00000195", "00000058", "00000132"):
        update(s, "crm_data", ident, "status", "Lost")
    assert run("customer_relationship_manager/078", s) == FAIL


def test_crm_noop_extra_change():
    s = clone()
    ident = "00000031"  # Nadia lead, Consulting (not Training)
    update(s, "crm_data", ident, "assigned_to_email", "lena.schmidt@atlas.com")
    assert run("customer_relationship_manager/042", s) == FAIL


def test_project_partial_multi_update():
    s = clone()
    for ident in ("00000249", "00000272", "00000296"):
        update(s, "project_tasks", ident, "list_name", "Completed")
    assert run("project_management/034", s) == FAIL


def test_project_wrong_assignee():
    s = clone()
    create(s, "project_tasks", task_name="Create wireframe for dashboard",
           assigned_to_email="yuki.tanaka@atlas.com", list_name="Backlog",
           due_date="2023-12-04", board="Front end")
    assert run("project_management/012", s) == FAIL


def test_multi_wrong_assignee():
    s = clone()
    create(s, "project_tasks", task_name="Improve average session duration",
           assigned_to_email="leila.azizi@atlas.com", list_name="Backlog",
           due_date="2023-12-08", board="Front end")
    assert run("multi_domain/120", s) == FAIL


def test_multi_missing_meeting():
    s = clone()
    create(s, "project_tasks", task_name="Improve total visits",
           assigned_to_email="kofi.mensah@atlas.com", list_name="Backlog",
           due_date="2023-12-08", board="Front end")
    assert run("multi_domain/201", s) == FAIL


def test_project_noop_unrelated_change():
    s = clone()
    update(s, "project_tasks", "00000001", "list_name", "Backlog")
    assert run("project_management/058", s) == FAIL


def test_multi_noop_extra_email():
    s = clone()
    create(s, "emails", **{"inbox/outbox": "outbox",
           "sender/recipient": "carlos.rodriguez@atlas.com",
           "subject": "hi", "sent_datetime": "2023-11-30 00:00:00",
           "body": "hi"})
    assert run("multi_domain/089", s) == FAIL


def test_malformed_inputs_fail():
    assert verify(None, PRE, clone(), [], None) == FAIL
    assert verify("calendar/001", None, clone(), [], None) == FAIL
    assert verify("calendar/001", PRE, None, [], None) == FAIL
    assert verify("no/such/task", PRE, clone(), [], None) == FAIL
    assert verify("calendar/001", [], clone(), [], None) == FAIL


def test_case_insensitive_correctness():
    s = clone()
    update(s, "calendar_events", "00000185", "event_name", "Feedback Discussion")
    assert run("calendar/016", s) == PASS

    s = clone()
    create(s, "project_tasks", task_name="Create Wireframe For Dashboard",
           assigned_to_email="jinsoo.kim@atlas.com", list_name="backlog",
           due_date="2023-12-04", board="Front end")
    assert run("project_management/012", s) == PASS

    s = clone()
    create(s, "calendar_events", event_name="catch-up",
           participant_email="AMIR.ALI@ATLAS.COM",
           event_start="2023-12-01 13:00:00", duration=30)
    assert run("calendar/064", s) == PASS


def test_override_and_tombstone_representations():
    # An update represented as a replacement row in 'new' rather than an
    # in-place seed edit.
    s = clone()
    rec = dict(s["calendar_events"]["seed"]["00000062"])
    rec["event_start"] = "2023-12-04 16:00:00"
    s["calendar_events"]["new"].append(rec)
    assert run("calendar/021", s) == PASS

    # A deletion represented by a tombstone in 'new'.
    s = clone()
    s["calendar_events"]["new"].append({"event_id": "00000256", "_deleted": True})
    assert run("calendar/001", s) == PASS


def test_partial_update_row_in_new():
    # 'new' carries only the changed columns for an existing id.
    s = clone()
    s["calendar_events"]["new"].append({"event_id": "00000185",
                                        "event_name": "feedback discussion"})
    assert run("calendar/016", s) == PASS

    s = clone()
    s["project_tasks"]["new"].append({"task_id": "00000035",
                                      "list_name": "Completed"})
    assert run("project_management/033", s) == PASS


def test_forward_and_reply_forms():
    # A reply represented with a Re: subject.
    s = clone()
    create(s, "emails", **{"inbox/outbox": "outbox",
           "sender/recipient": "raj.patel@atlas.com",
           "subject": "Re: Update on IT Systems Update Briefing",
           "sent_datetime": "2023-11-30 00:00:00",
           "body": "Thanks for the update - I will get back to you tomorrow."})
    assert run("email/037", s) == PASS

    # A forward represented with a forward wrapper that includes the source body.
    s = clone()
    src = s["emails"]["seed"]["00000415"]
    create(s, "emails", **{"inbox/outbox": "outbox",
           "sender/recipient": "yuki.tanaka@atlas.com",
           "subject": "Fwd: Task Update on Design logo for blog",
           "sent_datetime": "2023-11-30 00:00:00",
           "body": "---------- Forwarded message ---------\n\n" + src["body"]})
    assert run("email/056", s) == PASS


def test_trace_fallback_for_email_representation():
    # The state stores a forwarding wrapper unlike our default guess, but the
    # trace records a successful correct forward call.
    s = clone()
    create(s, "emails", **{"inbox/outbox": "outbox",
           "sender/recipient": "carlos.rodriguez@atlas.com",
           "subject": "Fwd: Update on introductory call",
           "sent_datetime": "2023-11-30 00:00:00",
           "body": "see attached"})
    trace = [{"tool": "email.forward_email",
              "args": {"email_id": "00000308",
                       "recipient": "carlos.rodriguez@atlas.com"},
              "ok": True, "result": "Email forwarded successfully.", "error": None}]
    assert run("email/049", s, trace) == PASS
    assert run("email/049", s, []) == FAIL

    # A failed call does not grant credit.
    bad_trace = [dict(trace[0], ok=False, error="failed")]
    assert run("email/049", s, bad_trace) == FAIL


def test_trace_fallback_for_send():
    s = clone()
    create(s, "emails", **{"inbox/outbox": "outbox",
           "sender/recipient": "jinsoo.kim@atlas.com",
           "subject": "Update on average session duration",
           "sent_datetime": "2023-11-30 00:00:00",
           "body": "stored differently"})
    trace = [{"tool": "email.send_email",
              "args": {"recipient": "jinsoo.kim@atlas.com",
                       "subject": "Update on average session duration",
                       "body": "I noticed average session duration was less than 41 - can you update me?"},
              "ok": True, "result": "Email sent successfully.", "error": None}]
    assert run("multi_domain/096", s, trace) == PASS
    assert run("multi_domain/096", s, []) == FAIL


if __name__ == "__main__":
    tests = [(name, fn) for name, fn in sorted(globals().items())
             if name.startswith("test_") and callable(fn)]
    failed = 0
    for name, fn in tests:
        try:
            fn()
            print("ok  ", name)
        except Exception as exc:
            failed += 1
            print("FAIL", name, repr(exc))
    print(f"{len(tests) - failed}/{len(tests)} passed")
    sys.exit(1 if failed else 0)
