from __future__ import annotations

import copy
import importlib.util
import json
from pathlib import Path

SPEC = Path("<data>/spec")
ID_FIELDS = {
    "calendar_events": "event_id",
    "crm_data": "customer_id",
    "emails": "email_id",
    "project_tasks": "task_id",
}


def load_verifier():
    path = Path(__file__).with_name("verifier.py")
    spec = importlib.util.spec_from_file_location("verifier", path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def state():
    return json.loads((SPEC / "pre_states" / "state_000.json").read_text())


def verifier():
    return load_verifier()


def updated_state(state, table, *, remove=(), updates=None, create=None):
    result = copy.deepcopy(state)
    section = result[table]
    section["new"] = list(section["new"])
    for record_id in remove:
        section["seed"].pop(record_id, None)
    for record_id, fields in (updates or {}).items():
        section["seed"][record_id].update(fields)
    if create:
        record_id = f"99{len(section['new']) + 1:06d}"
        section["new"].append({ID_FIELDS[table]: record_id, **create})
    return result


def email_outbox(state, record_id, recipient, subject, body):
    result = copy.deepcopy(state)
    result["emails"]["new"] = list(result["emails"]["new"])
    result["emails"]["new"].append(
        {
            "email_id": record_id,
            "inbox/outbox": "outbox",
            "sender/recipient": recipient,
            "subject": subject,
            "sent_datetime": "2023-11-30 16:00:00",
            "body": body,
        }
    )
    return result


def forward_outbox(state, record_id, recipient, subject, body):
    return email_outbox(state, record_id, recipient, subject, body)


def test_delete_calendar_meeting():
    state = state()
    verifier = verifier()
    post = updated_state(state, "calendar_events", remove={"00000256"})
    assert verifier.verify("calendar/001", state, post, [], "Cancelled.") == "PASS"
    assert verifier.verify("calendar/001", state, state, [], "No change.") == "FAIL"


def test_update_calendar_name():
    state = state()
    verifier = verifier()
    post = updated_state(
        state,
        "calendar_events",
        updates={"00000185": {"event_name": "Feedback Discussion"}},
    )
    assert verifier.verify("calendar/016", state, post, [], "Renamed.") == "PASS"


def test_crm_status_and_delete():
    state = state()
    verifier = verifier()
    post = updated_state(
        state,
        "crm_data",
        updates={"00000107": {"status": "Won"}},
    )
    assert verifier.verify(
        "customer_relationship_manager/004", state, post, [], "Updated."
    ) == "PASS"
    post = updated_state(state, "crm_data", remove={"00000052"})
    assert verifier.verify(
        "customer_relationship_manager/019", state, post, [], "Deleted."
    ) == "PASS"


def test_send_email_exact_content():
    state = state()
    verifier = verifier()
    body = "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam"
    post = email_outbox(
        state,
        "99000001",
        "dmitri.ivanov@atlas.com",
        "Update on Product Launch Analysis",
        body,
    )
    assert verifier.verify("email/028", state, post, [], "Sent.") == "PASS"


def test_forward_requires_trace_and_state():
    state = state()
    verifier = verifier()
    trace = [
        {
            "tool": "email.forward_email",
            "args": {"email_id": "00000308", "recipient": "carlos.rodriguez@atlas.com"},
            "ok": True,
            "result": "Email forwarded successfully.",
            "error": None,
        }
    ]
    post = email_outbox(
        state,
        "99000001",
        "carlos.rodriguez@atlas.com",
        "Fwd: Update on introductory call",
        "Original email body",
    )
    assert verifier.verify("email/049", state, post, trace, "Forwarded.") == "PASS"
    assert verifier.verify("email/049", state, post, [], "Forwarded.") == "FAIL"


def test_analytics_condition_true_and_false():
    state = state()
    verifier = verifier()
    trace_true = [
        {
            "tool": "analytics.get_average_session_duration",
            "args": {"time_min": "2023-10-17", "time_max": "2023-11-30"},
            "ok": True,
            "result": '{"2023-10-17": 40.0}',
            "error": None,
        }
    ]
    post = email_outbox(
        state,
        "99000001",
        "jinsoo.kim@atlas.com",
        "Update on average session duration",
        "I noticed average session duration was less than 41 - can you update me?",
    )
    assert verifier.verify("multi_domain/096", state, post, trace_true, "Sent.") == "PASS"

    trace_false = [dict(trace_true[0], result='{"2023-10-17": 41.0}')]
    assert verifier.verify("multi_domain/096", state, state, trace_false, "No send.") == "PASS"
    assert verifier.verify("multi_domain/096", state, state, [], "No send.") == "FAIL"


def test_create_project_task():
    state = state()
    verifier = verifier()
    create = {
        "task_name": "Create wireframe for dashboard",
        "assigned_to_email": "jinsoo.kim@atlas.com",
        "list_name": "Backlog",
        "due_date": "2023-12-04",
        "board": "Front end",
    }
    post = updated_state(state, "project_tasks", create=create)
    assert verifier.verify(
        "project_management/012", state, post, [], "Created."
    ) == "PASS"


def test_malformed_inputs_fail():
    state = state()
    verifier = verifier()
    assert verifier.verify("no/such/task", state, state, [], "") == "FAIL"
    assert verifier.verify("calendar/078", state, {}, [], "") == "FAIL"
    assert verifier.verify("calendar/078", state, state, [{"tool": "x"}], "") == "FAIL"
