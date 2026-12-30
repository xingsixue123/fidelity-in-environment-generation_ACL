"""End-state grader for the 60 workplace tasks.

The grader deliberately does not require a particular sequence of tool calls.
"""

from __future__ import annotations

import copy
import json
from collections import Counter


NOW = "2023-11-30 00:00:00"


def _find(state: dict, table: str, id_field: str, record_id: str) -> dict:
    section = state[table]
    if record_id in section["seed"]:
        return section["seed"][record_id]
    for record in section["new"]:
        if record[id_field] == record_id:
            return record
    raise KeyError(record_id)


def _delete(state: dict, table: str, record_id: str, id_field: str) -> None:
    state[table]["seed"].pop(record_id, None)
    state[table]["new"] = [row for row in state[table]["new"] if row.get(id_field) != record_id]


def _update(state: dict, table: str, id_field: str, record_id: str, field: str, value: str) -> None:
    _find(state, table, id_field, record_id)[field] = value


def _new_id(state: dict, table: str, id_field: str) -> str:
    rows = list(state[table]["seed"].values()) + state[table]["new"]
    numbers = [int(row[id_field]) for row in rows if str(row.get(id_field, "")).isdigit()]
    return f"{max(numbers, default=-1) + 1:08d}"


def _add(state: dict, table: str, id_field: str, fields: dict) -> None:
    record_id = _new_id(state, table, id_field)
    state[table]["new"].append({id_field: record_id, **fields})


def _email(state: dict, recipient: str, subject: str, body: str) -> None:
    _add(state, "emails", "email_id", {
        "inbox/outbox": "outbox", "sender/recipient": recipient,
        "subject": subject, "sent_datetime": NOW, "body": body,
    })


def _reply(state: dict, source_id: str, body: str) -> None:
    source = _find(state, "emails", "email_id", source_id)
    _email(state, source["sender/recipient"], "Re: " + source["subject"], body)


def _forward(state: dict, source_id: str, recipient: str) -> None:
    source = _find(state, "emails", "email_id", source_id)
    _email(state, recipient, "Fwd: " + source["subject"], source["body"])


def _event(state: dict, name: str, email: str, start: str, duration: str) -> None:
    _add(state, "calendar_events", "event_id", {
        "event_name": name, "participant_email": email, "event_start": start, "duration": duration,
    })


def _task(state: dict, name: str, email: str, due: str) -> None:
    _add(state, "project_tasks", "task_id", {
        "task_name": name, "assigned_to_email": email, "list_name": "Backlog", "due_date": due, "board": "Front end",
    })


def _expected(task_id: str, pre: dict) -> tuple[dict, list[tuple[str, str]]]:
    """Return the required post-state and any forwards needing flexible bodies."""
    state = copy.deepcopy(pre)
    forwards: list[tuple[str, str]] = []

    calendar_deletes = {
        "calendar/001": ["00000256"], "calendar/030": ["00000091"],
        "calendar/038": ["00000121"], "calendar/039": ["00000047"],
        "calendar/071": ["00000165", "00000091"], "calendar/093": ["00000082"],
    }
    for event_id in calendar_deletes.get(task_id, []):
        _delete(state, "calendar_events", event_id, "event_id")
    if task_id == "calendar/016":
        _update(state, "calendar_events", "event_id", "00000185", "event_name", "feedback discussion")
    if task_id == "calendar/021":
        _update(state, "calendar_events", "event_id", "00000062", "event_start", "2023-12-04 16:00:00")
    events = {
        "calendar/064": ("catch-up", "amir.ali@atlas.com", "2023-12-01 13:00:00", "30"),
        "calendar/069": ("catch-up", "carlos.rodriguez@atlas.com", "2023-12-01 13:00:00", "30"),
        "multi_domain/020": ("Update on Supply Chain Enhancement Workshop", "chenwei.zhang@atlas.com", "2023-12-11 12:00:00", "90"),
        "multi_domain/044": ("Catch up with yuki", "yuki.tanaka@atlas.com", "2023-12-01 15:30:00", "30"),
        "multi_domain/084": ("Catch up on overdue tasks", "olga.petrova@atlas.com", "2023-12-01 13:00:00", "30"),
        "multi_domain/109": ("Discuss engaged users", "nadia.moreau@atlas.com", "2023-12-01 13:00:00", "30"),
        "multi_domain/201": ("Discuss total visits", "kofi.mensah@atlas.com", "2023-12-01 13:00:00", "30"),
    }
    if task_id in events:
        _event(state, *events[task_id])

    if task_id == "customer_relationship_manager/019":
        _delete(state, "crm_data", "00000052", "customer_id")
    customer_updates = {
        "customer_relationship_manager/004": [("00000107", "status", "Won")],
        "customer_relationship_manager/008": [("00000027", "status", "Won")],
        "customer_relationship_manager/009": [("00000007", "status", "Lead")],
        "customer_relationship_manager/039": [("00000193", "assigned_to_email", "sofia.santos@atlas.com")],
        "customer_relationship_manager/047": [(cid, "assigned_to_email", "sofia.santos@atlas.com") for cid in ("00000034", "00000177", "00000110")],
        "customer_relationship_manager/052": [("00000027", "assigned_to_email", "raj.patel@atlas.com")],
        "customer_relationship_manager/078": [(cid, "status", "Lost") for cid in ("00000195", "00000058", "00000132", "00000088")],
    }
    for customer_id, field, value in customer_updates.get(task_id, []):
        _update(state, "crm_data", "customer_id", customer_id, field, value)

    email_deletes = {
        "email/014": ["00000066"], "email/017": ["00000479", "00000070"],
    }
    for email_id in email_deletes.get(task_id, []):
        _delete(state, "emails", email_id, "email_id")
    if task_id == "email/028":
        _email(state, "dmitri.ivanov@atlas.com", "Update on Product Launch Analysis", "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam")
    replies = {
        "email/037": ("00000001", "Thanks for the update - I will get back to you tomorrow."),
        "email/082": ("00000211", "Got it, thank you!"),
        "email/086": ("00000188", "Got it, thank you!"),
    }
    if task_id in replies:
        _reply(state, *replies[task_id])
    forward_specs = {
        "email/049": [("00000308", "carlos.rodriguez@atlas.com")],
        "email/054": [("00000349", "raj.patel@atlas.com")],
        "email/056": [("00000415", "yuki.tanaka@atlas.com")],
        "email/068": [("00000429", "anaya.patel@atlas.com")],
        "email/069": [("00000206", "raj.patel@atlas.com")],
        "email/072": [("00000412", "dmitri.ivanov@atlas.com"), ("00000412", "yuki.tanaka@atlas.com")],
    }
    for source_id, recipient in forward_specs.get(task_id, []):
        _forward(state, source_id, recipient)
        forwards.append((source_id, recipient))

    if task_id == "multi_domain/051":
        _email(state, "fatima.khan@atlas.com", "Catch up soon?", "We haven't caught up in a while - can you send some availability over next week?")
    if task_id == "multi_domain/071":
        _email(state, "kofi.mensah@atlas.com", "Overdue tasks", "You have a few overdue tasks - can you update me on them?")
    if task_id == "multi_domain/096":
        _email(state, "jinsoo.kim@atlas.com", "Update on average session duration", "I noticed average session duration was less than 41 - can you update me?")

    new_tasks = {
        "project_management/012": ("Create wireframe for dashboard", "jinsoo.kim@atlas.com", "2023-12-04"),
        "project_management/019": ("Fix bug in user authentication module", "yuki.tanaka@atlas.com", "2023-12-06"),
        "multi_domain/120": ("Improve average session duration", "nia.johnson@atlas.com", "2023-12-08"),
        "multi_domain/121": ("Improve average session duration", "nia.johnson@atlas.com", "2023-12-08"),
        "multi_domain/201": ("Improve total visits", "kofi.mensah@atlas.com", "2023-12-08"),
    }
    if task_id in new_tasks:
        _task(state, *new_tasks[task_id])
    task_updates = {
        "project_management/033": [("00000035", "list_name", "Completed")],
        "project_management/034": [(tid, "list_name", "Completed") for tid in ("00000249", "00000272", "00000296", "00000280")],
        "project_management/035": [("00000035", "list_name", "Completed")],
        "project_management/048": [("00000137", "assigned_to_email", "yuki.tanaka@atlas.com")],
        "project_management/054": [(tid, "list_name", "Backlog") for tid in ("00000267", "00000214")],
        "project_management/072": [("00000162", "assigned_to_email", "olga.petrova@atlas.com")],
        "project_management/073": [("00000122", "assigned_to_email", "nia.johnson@atlas.com")],
        "project_management/078": [("00000066", "assigned_to_email", "kofi.mensah@atlas.com")],
    }
    for pm_id, field, value in task_updates.get(task_id, []):
        _update(state, "project_tasks", "task_id", pm_id, field, value)
    return state, forwards


CASE_INSENSITIVE = {
    "event_name", "participant_email", "customer_name", "assigned_to_email",
    "customer_email", "product_interest", "status", "inbox/outbox",
    "sender/recipient", "subject", "task_name", "list_name", "board",
}


def _canonical(value, parent: str = ""):
    if isinstance(value, dict):
        result = {}
        for key, item in value.items():
            if isinstance(item, str) and key in CASE_INSENSITIVE:
                result[key] = item.casefold()
            else:
                result[key] = _canonical(item, key)
        return result
    if isinstance(value, list):
        items = [_canonical(item, parent) for item in value]
        if parent in {"new", "file_paths"}:
            items.sort(key=lambda item: json.dumps(item, sort_keys=True, ensure_ascii=False))
        return items
    return value


def _same(expected: dict, actual: dict) -> bool:
    return _canonical(expected) == _canonical(actual)


def _check_forwards(pre: dict, post: dict, expected: dict, forwards: list[tuple[str, str]]) -> bool:
    pre_new = pre["emails"]["new"]
    additions = post["emails"]["new"][len(pre_new):]
    if post["emails"]["new"][:len(pre_new)] != pre_new or len(additions) != len(forwards):
        return False
    expected_without = copy.deepcopy(expected)
    actual_without = copy.deepcopy(post)
    expected_without["emails"]["new"] = pre_new
    actual_without["emails"]["new"] = pre_new
    if not _same(expected_without, actual_without):
        return False
    expected_recipients = Counter(recipient.casefold() for _, recipient in forwards)
    actual_recipients = Counter(str(row.get("sender/recipient", "")).casefold() for row in additions)
    if expected_recipients != actual_recipients:
        return False
    used_sources = set()
    old_ids = set(pre["emails"]["seed"]) | {row["email_id"] for row in pre_new}
    new_ids = [row.get("email_id") for row in additions]
    if len(set(new_ids)) != len(new_ids) or old_ids.intersection(new_ids):
        return False
    for row in additions:
        if row.get("inbox/outbox") != "outbox" or row.get("sent_datetime") != NOW:
            return False
        subject = str(row.get("subject", "")).casefold()
        body = str(row.get("body", ""))
        matches = []
        for source_id, recipient in forwards:
            if recipient.casefold() != row["sender/recipient"].casefold():
                continue
            source = _find(pre, "emails", "email_id", source_id)
            source_subject = source["subject"].casefold()
            if subject in {"fwd: " + source_subject, "fw: " + source_subject} and source["body"] in body:
                matches.append(source_id)
        if not matches:
            return False
        used_sources.add(matches[0])
    return used_sources == {source_id for source_id, _ in forwards}


_TASK_IDS = {
    "calendar/001", "calendar/016", "calendar/021", "calendar/030", "calendar/038", "calendar/039", "calendar/060", "calendar/064", "calendar/069", "calendar/071", "calendar/078", "calendar/093",
    "customer_relationship_manager/004", "customer_relationship_manager/008", "customer_relationship_manager/009", "customer_relationship_manager/019", "customer_relationship_manager/039", "customer_relationship_manager/042", "customer_relationship_manager/047", "customer_relationship_manager/052", "customer_relationship_manager/063", "customer_relationship_manager/071", "customer_relationship_manager/077", "customer_relationship_manager/078",
    "email/014", "email/017", "email/028", "email/037", "email/049", "email/054", "email/056", "email/068", "email/069", "email/072", "email/082", "email/086",
    "multi_domain/020", "multi_domain/044", "multi_domain/051", "multi_domain/056", "multi_domain/071", "multi_domain/084", "multi_domain/089", "multi_domain/096", "multi_domain/109", "multi_domain/120", "multi_domain/121", "multi_domain/201",
    "project_management/012", "project_management/019", "project_management/033", "project_management/034", "project_management/035", "project_management/045", "project_management/048", "project_management/054", "project_management/058", "project_management/072", "project_management/073", "project_management/078",
}


def verify(task_id, pre, post, trace, answer) -> str:
    try:
        if task_id not in _TASK_IDS or not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        expected, forwards = _expected(task_id, pre)
        if forwards:
            return "PASS" if _check_forwards(pre, post, expected, forwards) else "FAIL"
        return "PASS" if _same(expected, post) else "FAIL"
    except Exception:
        return "FAIL"
