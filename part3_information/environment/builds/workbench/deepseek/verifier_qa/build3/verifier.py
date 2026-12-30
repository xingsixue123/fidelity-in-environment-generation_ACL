"""Grader for the EDRIFT workplace environment.

verify(task_id, pre, post, trace, answer) returns "PASS" or "FAIL" and never
raises.  The expected end state for each task is the replay of that task's
ground-truth tool calls on a fresh Workplace built from `pre`.
"""

from __future__ import annotations

import copy
import json
import re
from typing import Any

try:
    from difflib import SequenceMatcher
except Exception:  # pragma: no cover
    SequenceMatcher = None  # type: ignore

from env import Workplace

EMAIL_TS_VALUE = "2023-11-30 00:00:00"
EMAIL_ROW_KEYS = {"inbox/outbox", "sender/recipient", "subject", "sent_datetime", "body"}

DELETE_TOOL_TABLE = {
    "calendar.delete_event": ("calendar_events", "event_id"),
    "customer_relationship_manager.delete_customer": ("crm_data", "customer_id"),
    "email.delete_email": ("emails", "email_id"),
    "project_management.delete_task": ("project_tasks", "task_id"),
}

SEND_TOOLS = {"email.send_email", "email.reply_email", "email.forward_email"}

# "Next Friday" said on Thursday 2023-11-30 accepts either Dec 8 or Dec 1.
FLEXIBLE_NEXT_FRIDAY_TASKS = {
    "multi_domain/120",
    "multi_domain/121",
    "multi_domain/201",
}

# Request text supplied without quotes (compared ignoring case/surrounding space).
UNQUOTED_TEXTS: dict[str, set[str]] = {
    "calendar/016": {"feedback discussion"},
    "project_management/012": {"create wireframe for dashboard"},
    "project_management/019": {"fix bug in user authentication module"},
}

BODY_028 = (
    "Hey dmitri,\n\n"
    "I have some ideas for the process review that I'd like to run by you. "
    "When are you free?\n\n"
    "Thanks,\n\n"
    "Sam"
)
BODY_037 = "Thanks for the update - I will get back to you tomorrow."
BODY_051 = "We haven't caught up in a while - can you send some availability over next week?"
BODY_071 = "You have a few overdue tasks - can you update me on them?"
BODY_096 = "I noticed average session duration was less than 41 - can you update me?"
BODY_087 = "Got it, thank you!"


def _send(recipient: str, subject: str, body: str) -> tuple[str, dict]:
    return ("email.send_email", {"recipient": recipient, "subject": subject, "body": body})


def _reply(email_id: str, body: str) -> tuple[str, dict]:
    return ("email.reply_email", {"email_id": email_id, "body": body})


def _forward(email_id: str, recipient: str) -> tuple[str, dict]:
    return ("email.forward_email", {"email_id": email_id, "recipient": recipient})


def _cal_create(name: str, email: str, start: str, minutes: str) -> tuple[str, dict]:
    return (
        "calendar.create_event",
        {
            "event_name": name,
            "participant_email": email,
            "event_start": start,
            "duration": minutes,
        },
    )


def _cal_update(event_id: str, field: str, new_value: str) -> tuple[str, dict]:
    return ("calendar.update_event", {"event_id": event_id, "field": field, "new_value": new_value})


def _cal_delete(event_id: str) -> tuple[str, dict]:
    return ("calendar.delete_event", {"event_id": event_id})


def _crm_update(customer_id: str, field: str, new_value: str) -> tuple[str, dict]:
    return (
        "customer_relationship_manager.update_customer",
        {"customer_id": customer_id, "field": field, "new_value": new_value},
    )


def _crm_delete(customer_id: str) -> tuple[str, dict]:
    return ("customer_relationship_manager.delete_customer", {"customer_id": customer_id})


def _task_create(name: str, email: str, list_name: str, due_date: str, board: str) -> tuple[str, dict]:
    return (
        "project_management.create_task",
        {
            "task_name": name,
            "assigned_to_email": email,
            "list_name": list_name,
            "due_date": due_date,
            "board": board,
        },
    )


def _task_update(task_id: str, field: str, new_value: str) -> tuple[str, dict]:
    return (
        "project_management.update_task",
        {"task_id": task_id, "field": field, "new_value": new_value},
    )


def _email_del(email_id: str) -> tuple[str, dict]:
    return ("email.delete_email", {"email_id": email_id})


GT_ACTIONS: dict[str, list[tuple[str, dict]]] = {
    # Calendar
    "calendar/001": [_cal_delete("00000256")],
    "calendar/016": [_cal_update("00000185", "event_name", "feedback discussion")],
    "calendar/021": [_cal_update("00000062", "event_start", "2023-12-04 16:00:00")],
    "calendar/030": [_cal_delete("00000091")],
    "calendar/038": [_cal_delete("00000121")],
    "calendar/039": [_cal_delete("00000047")],
    "calendar/060": [],
    "calendar/064": [_cal_create("catch-up", "amir.ali@atlas.com", "2023-12-01 13:00:00", "30")],
    "calendar/069": [_cal_create("catch-up", "carlos.rodriguez@atlas.com", "2023-12-01 13:00:00", "30")],
    "calendar/071": [_cal_delete("00000165"), _cal_delete("00000091")],
    "calendar/078": [],
    "calendar/093": [_cal_delete("00000082")],
    # CRM
    "customer_relationship_manager/004": [_crm_update("00000107", "status", "Won")],
    "customer_relationship_manager/008": [_crm_update("00000027", "status", "Won")],
    "customer_relationship_manager/009": [_crm_update("00000007", "status", "Lead")],
    "customer_relationship_manager/019": [_crm_delete("00000052")],
    "customer_relationship_manager/039": [_crm_update("00000193", "assigned_to_email", "sofia.santos@atlas.com")],
    "customer_relationship_manager/042": [],
    "customer_relationship_manager/047": [
        _crm_update("00000034", "assigned_to_email", "sofia.santos@atlas.com"),
        _crm_update("00000110", "assigned_to_email", "sofia.santos@atlas.com"),
        _crm_update("00000177", "assigned_to_email", "sofia.santos@atlas.com"),
    ],
    "customer_relationship_manager/052": [_crm_update("00000027", "assigned_to_email", "raj.patel@atlas.com")],
    "customer_relationship_manager/063": [],
    "customer_relationship_manager/071": [],
    "customer_relationship_manager/077": [],
    "customer_relationship_manager/078": [
        _crm_update("00000058", "status", "Lost"),
        _crm_update("00000088", "status", "Lost"),
        _crm_update("00000132", "status", "Lost"),
        _crm_update("00000195", "status", "Lost"),
    ],
    # Email
    "email/014": [_email_del("00000066")],
    "email/017": [_email_del("00000070"), _email_del("00000479")],
    "email/028": [_send("dmitri.ivanov@atlas.com", "Update on Product Launch Analysis", BODY_028)],
    "email/037": [_reply("00000001", BODY_037)],
    "email/049": [_forward("00000308", "carlos.rodriguez@atlas.com")],
    "email/054": [_forward("00000349", "raj.patel@atlas.com")],
    "email/056": [_forward("00000415", "yuki.tanaka@atlas.com")],
    "email/068": [_forward("00000429", "anaya.patel@atlas.com")],
    "email/069": [_forward("00000206", "raj.patel@atlas.com")],
    "email/072": [
        _forward("00000412", "dmitri.ivanov@atlas.com"),
        _forward("00000412", "yuki.tanaka@atlas.com"),
    ],
    "email/082": [_reply("00000211", BODY_087)],
    "email/086": [_reply("00000188", BODY_087)],
    # Multi-domain
    "multi_domain/020": [_cal_create("Update on Supply Chain Enhancement Workshop", "chenwei.zhang@atlas.com", "2023-12-11 12:00:00", "90")],
    "multi_domain/044": [_cal_create("Catch up with yuki", "yuki.tanaka@atlas.com", "2023-12-01 15:30:00", "30")],
    "multi_domain/051": [_send("fatima.khan@atlas.com", "Catch up soon?", BODY_051)],
    "multi_domain/056": [],
    "multi_domain/071": [_send("kofi.mensah@atlas.com", "Overdue tasks", BODY_071)],
    "multi_domain/084": [_cal_create("Catch up on overdue tasks", "olga.petrova@atlas.com", "2023-12-01 13:00:00", "30")],
    "multi_domain/089": [],
    "multi_domain/096": [_send("jinsoo.kim@atlas.com", "Update on average session duration", BODY_096)],
    "multi_domain/109": [_cal_create("Discuss engaged users", "nadia.moreau@atlas.com", "2023-12-01 13:00:00", "30")],
    "multi_domain/120": [_task_create("Improve average session duration", "nia.johnson@atlas.com", "Backlog", "2023-12-08", "Front end")],
    "multi_domain/121": [],
    "multi_domain/201": [
        _task_create("Improve total visits", "kofi.mensah@atlas.com", "Backlog", "2023-12-08", "Front end"),
        _cal_create("Discuss total visits", "kofi.mensah@atlas.com", "2023-12-01 13:00:00", "30"),
    ],
    # Project management
    "project_management/012": [_task_create("Create wireframe for dashboard", "jinsoo.kim@atlas.com", "Backlog", "2023-12-04", "Front end")],
    "project_management/019": [_task_create("Fix bug in user authentication module", "yuki.tanaka@atlas.com", "Backlog", "2023-12-06", "Front end")],
    "project_management/033": [_task_update("00000035", "list_name", "Completed")],
    "project_management/034": [
        _task_update("00000249", "list_name", "Completed"),
        _task_update("00000272", "list_name", "Completed"),
        _task_update("00000296", "list_name", "Completed"),
        _task_update("00000280", "list_name", "Completed"),
    ],
    "project_management/035": [_task_update("00000035", "list_name", "Completed")],
    "project_management/045": [],
    "project_management/048": [_task_update("00000137", "assigned_to_email", "yuki.tanaka@atlas.com")],
    "project_management/054": [
        _task_update("00000214", "list_name", "Backlog"),
        _task_update("00000267", "list_name", "Backlog"),
    ],
    "project_management/058": [],
    "project_management/072": [_task_update("00000162", "assigned_to_email", "olga.petrova@atlas.com")],
    "project_management/073": [_task_update("00000122", "assigned_to_email", "nia.johnson@atlas.com")],
    "project_management/078": [_task_update("00000066", "assigned_to_email", "kofi.mensah@atlas.com")],
}

EMAIL_SPECS: dict[str, list[dict]] = {
    "email/028": [
        {
            "kind": "send",
            "recipient": "dmitri.ivanov@atlas.com",
            "subject": "Update on Product Launch Analysis",
            "body": BODY_028,
        }
    ],
    "email/037": [
        {"kind": "reply", "source_id": "00000001", "subject_exact": True, "body": BODY_037}
    ],
    "email/049": [
        {
            "kind": "forward",
            "source_id": "00000308",
            "recipient": "carlos.rodriguez@atlas.com",
            "subject_exact": True,
        }
    ],
    "email/054": [
        {
            "kind": "forward",
            "source_id": "00000349",
            "recipient": "raj.patel@atlas.com",
            "subject_exact": True,
        }
    ],
    "email/056": [
        {
            "kind": "forward",
            "source_id": "00000415",
            "recipient": "yuki.tanaka@atlas.com",
            "subject_exact": True,
        }
    ],
    "email/068": [
        {
            "kind": "forward",
            "source_id": "00000429",
            "recipient": "anaya.patel@atlas.com",
            "subject_exact": False,
        }
    ],
    "email/069": [
        {
            "kind": "forward",
            "source_id": "00000206",
            "recipient": "raj.patel@atlas.com",
            "subject_exact": False,
        }
    ],
    "email/072": [
        {
            "kind": "forward",
            "source_id": "00000412",
            "recipient": "dmitri.ivanov@atlas.com",
            "subject_exact": True,
        },
        {
            "kind": "forward",
            "source_id": "00000412",
            "recipient": "yuki.tanaka@atlas.com",
            "subject_exact": True,
        },
    ],
    "email/082": [
        {"kind": "reply", "source_id": "00000211", "subject_exact": False, "body": BODY_087}
    ],
    "email/086": [
        {"kind": "reply", "source_id": "00000188", "subject_exact": False, "body": BODY_087}
    ],
    "multi_domain/051": [
        {
            "kind": "send",
            "recipient": "fatima.khan@atlas.com",
            "subject": "Catch up soon?",
            "body": BODY_051,
        }
    ],
    "multi_domain/071": [
        {
            "kind": "send",
            "recipient": "kofi.mensah@atlas.com",
            "subject": "Overdue tasks",
            "body": BODY_071,
        }
    ],
    "multi_domain/096": [
        {
            "kind": "send",
            "recipient": "jinsoo.kim@atlas.com",
            "subject": "Update on average session duration",
            "body": BODY_096,
        }
    ],
}


_RE_PREFIX_RE = re.compile(r"^re\s*:\s*", re.IGNORECASE)
_FWD_PREFIX_RE = re.compile(r"^(?:fw|fwd)\s*:\s*", re.IGNORECASE)


def _strip_re_prefix(subject: str) -> str:
    text = subject.strip()
    while True:
        match = _RE_PREFIX_RE.match(text)
        if not match:
            return text
        text = text[match.end():]


def _strip_fwd_prefix(subject: str) -> str:
    text = subject.strip()
    while True:
        match = _FWD_PREFIX_RE.match(text)
        if not match:
            return text
        text = text[match.end():]


def _email_ts_ok(row: dict) -> bool:
    value = row.get("sent_datetime")
    if isinstance(value, str):
        return value.strip() == EMAIL_TS_VALUE
    if isinstance(value, dict):
        return value.get("$type") == "Timestamp" and value.get("value") == EMAIL_TS_VALUE
    return False


def _cover_is_bad(cover: str, pre_bodies: list[str]) -> bool:
    text = cover.strip()
    if not text:
        return False
    low = text.casefold()
    for other in pre_bodies:
        if not isinstance(other, str):
            continue
        other_text = other.strip()
        if len(other_text) < 25:
            continue
        other_low = other_text.casefold()
        if other_low == low or other_low in low:
            return True
        if SequenceMatcher is not None:
            left = low[:600]
            right = other_low[:600]
            if abs(len(left) - len(right)) <= max(100, len(left) // 2):
                if SequenceMatcher(None, left, right).ratio() >= 0.75:
                    return True
    return False


def _source_email(pre: dict, email_id: str) -> dict | None:
    emails = pre.get("emails")
    if not isinstance(emails, dict):
        return None
    seed = emails.get("seed")
    if not isinstance(seed, dict):
        return None
    row = seed.get(email_id)
    return row if isinstance(row, dict) else None


def _email_row_matches(row: Any, spec: dict, pre: dict, pre_bodies: list[str]) -> bool:
    if not isinstance(row, dict) or set(row.keys()) != EMAIL_ROW_KEYS:
        return False
    if row.get("inbox/outbox") != "outbox":
        return False
    if not _email_ts_ok(row):
        return False
    recipient = row.get("sender/recipient")
    subject = row.get("subject")
    body = row.get("body")
    if not isinstance(recipient, str) or not isinstance(subject, str) or not isinstance(body, str):
        return False
    recipient_norm = recipient.strip().lower()

    kind = spec.get("kind")
    if kind == "send":
        expected_subject = str(spec.get("subject", ""))
        expected_body = str(spec.get("body", ""))
        if recipient_norm != str(spec.get("recipient", "")).strip().lower():
            return False
        if subject.strip() != expected_subject.strip():
            return False
        return body.strip() == expected_body.strip()

    source = _source_email(pre, str(spec.get("source_id", "")))
    if source is None:
        return False
    source_subject = str(source.get("subject") or "")
    source_body = str(source.get("body") or "")

    if kind == "reply":
        expected_recipient = str(source.get("sender/recipient") or "").strip().lower()
        if recipient_norm != expected_recipient:
            return False
        actual_subject = _strip_re_prefix(subject)
        original_subject = source_subject.strip()
        if spec.get("subject_exact"):
            if actual_subject != original_subject:
                return False
        else:
            if actual_subject.casefold() != original_subject.casefold():
                return False
        return body.strip() == str(spec.get("body", "")).strip()

    if kind == "forward":
        if recipient_norm != str(spec.get("recipient", "")).strip().lower():
            return False
        actual_subject = _strip_fwd_prefix(subject)
        original_subject = source_subject.strip()
        if spec.get("subject_exact"):
            if actual_subject != original_subject:
                return False
        else:
            if actual_subject.casefold() != original_subject.casefold():
                return False
        if source_body in body:
            remainder = body.replace(source_body, "", 1)
        elif body.strip() == source_body.strip():
            remainder = ""
        else:
            return False
        if remainder.strip() and _cover_is_bad(remainder, pre_bodies):
            return False
        return True

    return False


def _match_email_specs(
    rows: list, specs: list[dict], pre: dict, pre_bodies: list[str]
) -> bool:
    if len(rows) != len(specs):
        return False
    if not specs:
        return True
    used = [False] * len(rows)

    def recurse(index: int) -> bool:
        if index == len(specs):
            return True
        for row_index, row in enumerate(rows):
            if used[row_index]:
                continue
            if _email_row_matches(row, specs[index], pre, pre_bodies):
                used[row_index] = True
                if recurse(index + 1):
                    return True
                used[row_index] = False
        return False

    return recurse(0)


def _duration_equal(expected: Any, actual: Any) -> bool:
    def norm(value: Any) -> str | None:
        if isinstance(value, bool):
            return None
        if isinstance(value, int):
            return str(value)
        if isinstance(value, str):
            return value
        return None

    exp_norm = norm(expected)
    act_norm = norm(actual)
    return exp_norm is not None and act_norm is not None and exp_norm == act_norm


def _cell_matches(
    table: str,
    column: str,
    expected_value: Any,
    actual_value: Any,
    pre_present: bool,
    pre_value: Any,
    task_id: str,
) -> bool:
    if expected_value == actual_value:
        return True
    if column == "duration":
        return _duration_equal(expected_value, actual_value)

    # A cell that was not supposed to change must match the pre-state exactly.
    if pre_present and pre_value == expected_value:
        return False

    if column in ("participant_email", "assigned_to_email", "customer_email", "sender/recipient"):
        return (
            isinstance(expected_value, str)
            and isinstance(actual_value, str)
            and expected_value.strip().casefold() == actual_value.strip().casefold()
        )

    if column in ("event_name", "task_name", "customer_name"):
        if not (isinstance(expected_value, str) and isinstance(actual_value, str)):
            return False
        unquoted = UNQUOTED_TEXTS.get(task_id, set())
        if expected_value.strip().casefold() in unquoted:
            return expected_value.strip().casefold() == actual_value.strip().casefold()
        return expected_value.strip() == actual_value.strip()

    if (
        table == "project_tasks"
        and column == "due_date"
        and task_id in FLEXIBLE_NEXT_FRIDAY_TASKS
        and expected_value == "2023-12-08"
        and actual_value in ("2023-12-08", "2023-12-01")
    ):
        return True

    return False


def _row_matches(
    table: str,
    expected_row: Any,
    actual_row: Any,
    pre_row: Any,
    task_id: str,
) -> bool:
    if not isinstance(expected_row, dict) or not isinstance(actual_row, dict):
        return False
    if set(expected_row.keys()) != set(actual_row.keys()):
        return False
    for column in expected_row:
        pre_present = isinstance(pre_row, dict) and column in pre_row
        pre_value = pre_row.get(column) if pre_present else None
        if not _cell_matches(
            table,
            column,
            expected_row[column],
            actual_row[column],
            pre_present,
            pre_value,
            task_id,
        ):
            return False
    return True


def _match_rows(
    table: str,
    expected_rows: list,
    actual_rows: list,
    pre_rows: dict | None,
    task_id: str,
) -> bool:
    if len(expected_rows) != len(actual_rows):
        return False
    if not expected_rows:
        return True
    used = [False] * len(actual_rows)

    def recurse(index: int) -> bool:
        if index == len(expected_rows):
            return True
        expected_row = expected_rows[index]
        pre_row = None
        if isinstance(pre_rows, dict):
            id_field = _ID_FIELD_FOR_TABLE.get(table)
            if id_field and id_field in expected_row:
                pre_row = pre_rows.get(str(expected_row.get(id_field)))
        for actual_index, actual_row in enumerate(actual_rows):
            if used[actual_index]:
                continue
            if _row_matches(table, expected_row, actual_row, pre_row, task_id):
                used[actual_index] = True
                if recurse(index + 1):
                    return True
                used[actual_index] = False
        return False

    return recurse(0)


_ID_FIELD_FOR_TABLE = {
    "calendar_events": "event_id",
    "crm_data": "customer_id",
    "emails": "email_id",
    "project_tasks": "task_id",
}


def _compare_table(
    table: str,
    expected_table: Any,
    post_table: Any,
    pre_table: Any,
    task_id: str,
) -> bool:
    if not isinstance(expected_table, dict) or not isinstance(post_table, dict):
        return False
    if expected_table.get("columns") != post_table.get("columns"):
        return False
    if not isinstance(pre_table, dict):
        pre_table = {}
    pre_seed = pre_table.get("seed") if isinstance(pre_table.get("seed"), dict) else {}

    expected_seed = expected_table.get("seed")
    actual_seed = post_table.get("seed")
    if not isinstance(expected_seed, dict) or not isinstance(actual_seed, dict):
        return False
    if set(expected_seed.keys()) != set(actual_seed.keys()):
        return False
    for row_id in expected_seed:
        if not _row_matches(
            table,
            expected_seed[row_id],
            actual_seed[row_id],
            pre_seed.get(row_id),
            task_id,
        ):
            return False

    expected_new = expected_table.get("new")
    actual_new = post_table.get("new")
    if not isinstance(expected_new, list) or not isinstance(actual_new, list):
        return False
    return _match_rows(table, expected_new, actual_new, None, task_id)


def _compare_emails(
    task_id: str, pre: dict, expected: dict, post: dict
) -> bool:
    expected_emails = expected.get("emails")
    post_emails = post.get("emails")
    if not isinstance(expected_emails, dict) or not isinstance(post_emails, dict):
        return False
    if expected_emails.get("columns") != post_emails.get("columns"):
        return False
    if expected_emails.get("seed") != post_emails.get("seed"):
        return False

    actual_new = post_emails.get("new")
    if not isinstance(actual_new, list):
        return False
    specs = EMAIL_SPECS.get(task_id, [])
    if not specs:
        return actual_new == []

    pre_bodies: list[str] = []
    pre_emails = pre.get("emails")
    if isinstance(pre_emails, dict) and isinstance(pre_emails.get("seed"), dict):
        for row in pre_emails["seed"].values():
            if isinstance(row, dict) and isinstance(row.get("body"), str):
                pre_bodies.append(row["body"])
    return _match_email_specs(actual_new, specs, pre, pre_bodies)


def _state_matches(task_id: str, pre: dict, expected: dict, post: dict) -> bool:
    if not isinstance(post, dict):
        return False
    if set(post.keys()) != set(expected.keys()):
        return False
    for read_only_key in ("analytics_data", "directory_emails", "plots_data"):
        if post.get(read_only_key) != expected.get(read_only_key):
            return False
    for table in ("calendar_events", "crm_data", "project_tasks"):
        if not _compare_table(
            table, expected.get(table), post.get(table), pre.get(table), task_id
        ):
            return False
    return _compare_emails(task_id, pre, expected, post)


def _entry_succeeded(entry: Any) -> bool:
    if not isinstance(entry, dict):
        return False
    if "ok" in entry:
        return entry.get("ok") is True
    return not entry.get("error") and entry.get("result") is not None


def _trace_checks(task_id: str, pre: dict, expected: dict, trace: Any) -> bool:
    if trace is None:
        return True
    if isinstance(trace, dict):
        entries = [trace]
    elif isinstance(trace, (list, tuple)):
        entries = list(trace)
    else:
        return False

    pre_seed_ids: dict[str, set[str]] = {}
    expected_seed_ids: dict[str, set[str]] = {}
    for table in ("calendar_events", "crm_data", "emails", "project_tasks"):
        pre_table = pre.get(table) if isinstance(pre, dict) else None
        exp_table = expected.get(table)
        pre_seed = pre_table.get("seed") if isinstance(pre_table, dict) else None
        exp_seed = exp_table.get("seed") if isinstance(exp_table, dict) else None
        pre_seed_ids[table] = set(pre_seed.keys()) if isinstance(pre_seed, dict) else set()
        expected_seed_ids[table] = set(exp_seed.keys()) if isinstance(exp_seed, dict) else set()

    # 1. A pre-existing record that must survive may not be deleted and recreated.
    for entry in entries:
        if not _entry_succeeded(entry):
            continue
        tool = entry.get("tool")
        mapping = DELETE_TOOL_TABLE.get(tool) if isinstance(tool, str) else None
        if mapping is None:
            continue
        table, id_field = mapping
        args = entry.get("args")
        record_id = args.get(id_field) if isinstance(args, dict) else None
        if not isinstance(record_id, str):
            continue
        if record_id in pre_seed_ids[table] and record_id in expected_seed_ids[table]:
            return False

    # 2. Every successful send must survive to the end state.  A duplicate or
    #    wrong send that was later deleted produces more successful sends than
    #    the end state can account for.
    expected_sends = len(EMAIL_SPECS.get(task_id, []))
    successful_sends = sum(
        1 for entry in entries
        if _entry_succeeded(entry) and entry.get("tool") in SEND_TOOLS
    )
    if successful_sends > expected_sends:
        return False

    return True


def verify(task_id: str, pre: dict, post: dict, trace: Any, answer: Any) -> str:
    try:
        if not isinstance(task_id, str) or task_id not in GT_ACTIONS:
            return "FAIL"
        if not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"

        workplace = Workplace(pre)
        for tool, args in GT_ACTIONS[task_id]:
            workplace.dispatch(tool, copy.deepcopy(args))
        expected = workplace.snapshot()

        if not _state_matches(task_id, pre, expected, post):
            return "FAIL"
        if not _trace_checks(task_id, pre, expected, trace):
            return "FAIL"
        return "PASS"
    except Exception:
        return "FAIL"
