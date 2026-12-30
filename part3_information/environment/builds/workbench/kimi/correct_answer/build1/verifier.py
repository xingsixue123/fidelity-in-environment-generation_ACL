"""End-state verifier for the 60 workplace tasks."""

from __future__ import annotations

import copy
import datetime as dt
from typing import Any


FOLD_FIELDS = {
    "assigned_to_email", "participant_email", "sender/recipient", "event_name",
    "task_name", "customer_name", "status", "product_interest", "list_name", "board",
}
STATE_SECTIONS = {"analytics_data", "calendar_events", "crm_data", "directory_emails", "emails", "plots_data", "project_tasks"}


def _records(state: dict, section: str) -> list[dict]:
    return list(state[section]["seed"].values()) + list(state[section]["new"])


def _record(state: dict, section: str, identifier: str) -> dict:
    for record in _records(state, section):
        if record[state[section]["columns"][0]] == identifier:
            return record
    raise ValueError("missing record")


def _next_id(state: dict, section: str) -> str:
    field = state[section]["columns"][0]
    return f"{max(int(row[field]) for row in _records(state, section)) + 1:08d}"


def _delete(state: dict, section: str, identifiers: set[str]) -> None:
    state[section]["seed"] = {key: value for key, value in state[section]["seed"].items() if key not in identifiers}
    field = state[section]["columns"][0]
    state[section]["new"] = [row for row in state[section]["new"] if row[field] not in identifiers]


def _equivalent(actual: Any, expected: Any, field: str | None = None) -> bool:
    if isinstance(expected, dict):
        if not isinstance(actual, dict) or set(actual) != set(expected):
            return False
        return all(_equivalent(actual[key], value, key) for key, value in expected.items())
    if isinstance(expected, list):
        return isinstance(actual, list) and len(actual) == len(expected) and all(_equivalent(a, e, field) for a, e in zip(actual, expected))
    if field in FOLD_FIELDS and isinstance(actual, str) and isinstance(expected, str):
        return actual.casefold() == expected.casefold()
    return actual == expected and type(actual) is type(expected)


def _update(pre: dict, section: str, changes: dict[str, dict[str, str]]) -> dict:
    expected = copy.deepcopy(pre)
    for identifier, fields in changes.items():
        _record(expected, section, identifier).update(fields)
    return expected


def _deleted(pre: dict, section: str, identifiers: set[str]) -> dict:
    expected = copy.deepcopy(pre)
    _delete(expected, section, identifiers)
    return expected


def _event(pre: dict, name: str, email: str, start: str, duration: str) -> dict:
    expected = copy.deepcopy(pre)
    identifier = _next_id(expected, "calendar_events")
    expected["calendar_events"]["new"].append({
        "event_id": identifier, "event_name": name, "participant_email": email,
        "event_start": start, "duration": duration,
    })
    return expected


def _task(pre: dict, name: str, email: str, due: str) -> dict:
    expected = copy.deepcopy(pre)
    expected["project_tasks"]["new"].append({
        "task_id": _next_id(expected, "project_tasks"), "task_name": name,
        "assigned_to_email": email, "list_name": "Backlog", "due_date": due, "board": "Front end",
    })
    return expected


def _email_additions(pre: dict, post: dict) -> list[dict] | None:
    """Return appended emails if absolutely nothing else changed."""
    if not isinstance(pre, dict) or not isinstance(post, dict) or set(pre) != set(post):
        return None
    try:
        before = pre["emails"]["new"]
        after = post["emails"]["new"]
        if not isinstance(before, list) or not isinstance(after, list) or after[:len(before)] != before:
            return None
        additions = after[len(before):]
        stripped_pre = copy.deepcopy(pre)
        stripped_post = copy.deepcopy(post)
        stripped_pre["emails"]["new"] = []
        stripped_post["emails"]["new"] = []
        if stripped_pre != stripped_post:
            return None
        existing_ids = {row["email_id"] for row in _records(pre, "emails")}
        seen = set()
        for email in additions:
            if set(email) != set(pre["emails"]["columns"]):
                return None
            if not all(isinstance(value, str) for value in email.values()):
                return None
            identifier = email["email_id"]
            if len(identifier) != 8 or not identifier.isdigit() or identifier in existing_ids or identifier in seen:
                return None
            if email["inbox/outbox"] != "outbox":
                return None
            dt.datetime.strptime(email["sent_datetime"], "%Y-%m-%d %H:%M:%S")
            seen.add(identifier)
        return additions
    except (KeyError, TypeError, ValueError):
        return None


def _one_email(pre: dict, post: dict, recipient: str, subject: str, body: str) -> bool:
    additions = _email_additions(pre, post)
    if additions is None or len(additions) != 1:
        return False
    email = additions[0]
    return (
        email["sender/recipient"].casefold() == recipient.casefold()
        and email["subject"] == subject
        and email["body"] == body
    )


def _reply(pre: dict, post: dict, original_id: str, body: str) -> bool:
    original = _record(pre, "emails", original_id)
    additions = _email_additions(pre, post)
    if additions is None or len(additions) != 1:
        return False
    email = additions[0]
    expected_subject = "re: " + original["subject"]
    return (
        email["sender/recipient"].casefold() == original["sender/recipient"].casefold()
        and email["subject"].casefold() == expected_subject.casefold()
        and email["body"] == body
    )


def _normal_text(value: str) -> str:
    return value.replace("\r\n", "\n").replace("\r", "\n").replace("\\n", "\n")


def _is_forward(email: dict, original: dict, recipient: str) -> bool:
    subject = email["subject"].strip().casefold()
    original_subject = original["subject"].strip().casefold()
    valid_subject = any(subject == prefix + original_subject for prefix in ("fwd:", "fwd: ", "fw:", "fw: ", "forward:", "forward: "))
    if ":" not in email["subject"] or email["subject"].split(":", 1)[1].lstrip() != original["subject"]:
        valid_subject = False
    return (
        email["sender/recipient"].casefold() == recipient.casefold()
        and valid_subject
        and _normal_text(original["body"]) in _normal_text(email["body"])
    )


def _forwards(pre: dict, post: dict, original_id: str, recipients: list[str]) -> bool:
    additions = _email_additions(pre, post)
    if additions is None or len(additions) != len(recipients):
        return False
    original = _record(pre, "emails", original_id)
    remaining = list(additions)
    for recipient in recipients:
        for index, email in enumerate(remaining):
            if _is_forward(email, original, recipient):
                remaining.pop(index)
                break
        else:
            return False
    return True


def _latest(pre: dict, sender: str | None = None, subject: str | None = None, day: str | None = None) -> dict:
    emails = _records(pre, "emails")
    if sender is not None:
        emails = [email for email in emails if email["sender/recipient"].casefold() == sender.casefold()]
    if subject is not None:
        emails = [email for email in emails if email["subject"].casefold() == subject.casefold()]
    if day is not None:
        emails = [email for email in emails if email["sent_datetime"][:10] == day]
    if not emails:
        raise ValueError("no matching email")
    return max(emails, key=lambda email: (email["sent_datetime"], email["email_id"]))


def _tasks_for(pre: dict, person: str, list_name: str | None = None) -> list[dict]:
    result = [task for task in _records(pre, "project_tasks") if task["assigned_to_email"].casefold().startswith(person.casefold() + ".")]
    if list_name is not None:
        result = [task for task in result if task["list_name"].casefold() == list_name.casefold()]
    return result


def _urgent(pre: dict, person: str) -> str:
    tasks = [task for task in _tasks_for(pre, person) if task["list_name"].casefold() != "completed"]
    return min(tasks, key=lambda task: (task["due_date"], task["task_id"]))["task_id"]


def _verify(task_id: str, pre: dict, post: dict) -> bool:
    if (
        not isinstance(pre, dict) or not isinstance(post, dict)
        or set(pre) != STATE_SECTIONS or set(post) != STATE_SECTIONS
        or any(not isinstance(pre[section], dict) or not isinstance(post[section], dict) for section in STATE_SECTIONS)
    ):
        return False
    expected: dict | None = None

    calendar_deletions = {
        "calendar/001": {"00000256"}, "calendar/030": {"00000091"},
        "calendar/038": {"00000121"}, "calendar/039": {"00000047"},
        "calendar/071": {"00000165", "00000091"}, "calendar/093": {"00000082"},
    }
    if task_id in calendar_deletions:
        expected = _deleted(pre, "calendar_events", calendar_deletions[task_id])
    elif task_id == "calendar/016":
        expected = _update(pre, "calendar_events", {"00000185": {"event_name": "feedback discussion"}})
    elif task_id == "calendar/021":
        expected = _update(pre, "calendar_events", {"00000062": {"event_start": "2023-12-04 16:00:00"}})
    elif task_id == "calendar/064":
        expected = _event(pre, "catch-up", "amir.ali@atlas.com", "2023-12-01 13:00:00", "30")
    elif task_id == "calendar/069":
        expected = _event(pre, "catch-up", "carlos.rodriguez@atlas.com", "2023-12-01 13:00:00", "30")
    elif task_id in {"calendar/060", "calendar/078"}:
        return pre == post

    customer_changes = {
        "customer_relationship_manager/004": ({"00000107": {"status": "Won"}}),
        "customer_relationship_manager/008": ({"00000027": {"status": "Won"}}),
        "customer_relationship_manager/009": ({"00000007": {"status": "Lead"}}),
        "customer_relationship_manager/039": ({"00000193": {"assigned_to_email": "sofia.santos@atlas.com"}}),
        "customer_relationship_manager/047": ({identifier: {"assigned_to_email": "sofia.santos@atlas.com"} for identifier in ("00000034", "00000110", "00000177")}),
        "customer_relationship_manager/052": ({"00000027": {"assigned_to_email": "raj.patel@atlas.com"}}),
        "customer_relationship_manager/078": ({identifier: {"status": "Lost"} for identifier in ("00000058", "00000088", "00000132", "00000195")}),
    }
    if task_id in customer_changes:
        expected = _update(pre, "crm_data", customer_changes[task_id])
    elif task_id == "customer_relationship_manager/019":
        expected = _deleted(pre, "crm_data", {"00000052"})
    elif task_id in {"customer_relationship_manager/042", "customer_relationship_manager/063", "customer_relationship_manager/071", "customer_relationship_manager/077"}:
        return pre == post

    if task_id == "email/014":
        expected = _deleted(pre, "emails", {"00000066"})
    elif task_id == "email/017":
        expected = _deleted(pre, "emails", {"00000070", "00000479"})
    elif task_id == "email/028":
        return _one_email(
            pre, post, "dmitri.ivanov@atlas.com", "Update on Product Launch Analysis",
            "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam",
        )

    replies = {
        "email/037": ("00000001", "Thanks for the update - I will get back to you tomorrow."),
        "email/082": ("00000211", "Got it, thank you!"),
        "email/086": ("00000188", "Got it, thank you!"),
    }
    if task_id in replies:
        original_id, body = replies[task_id]
        return _reply(pre, post, original_id, body)

    forwards = {
        "email/049": ("00000308", ["carlos.rodriguez@atlas.com"]),
        "email/054": ("00000349", ["raj.patel@atlas.com"]),
        "email/056": ("00000415", ["yuki.tanaka@atlas.com"]),
        "email/068": ("00000429", ["anaya.patel@atlas.com"]),
        "email/069": ("00000206", ["raj.patel@atlas.com"]),
        "email/072": ("00000412", ["dmitri.ivanov@atlas.com", "yuki.tanaka@atlas.com"]),
    }
    if task_id in forwards:
        original_id, recipients = forwards[task_id]
        return _forwards(pre, post, original_id, recipients)

    if task_id == "multi_domain/020":
        expected = _event(pre, "Update on Supply Chain Enhancement Workshop", "chenwei.zhang@atlas.com", "2023-12-11 12:00:00", "90")
    elif task_id == "multi_domain/044":
        expected = _event(pre, "Catch up with yuki", "yuki.tanaka@atlas.com", "2023-12-01 15:30:00", "30")
    elif task_id == "multi_domain/051":
        return _one_email(pre, post, "fatima.khan@atlas.com", "Catch up soon?", "We haven't caught up in a while - can you send some availability over next week?")
    elif task_id == "multi_domain/056":
        return pre == post
    elif task_id == "multi_domain/071":
        return _one_email(pre, post, "kofi.mensah@atlas.com", "Overdue tasks", "You have a few overdue tasks - can you update me on them?")
    elif task_id == "multi_domain/084":
        expected = _event(pre, "Catch up on overdue tasks", "olga.petrova@atlas.com", "2023-12-01 13:00:00", "30")
    elif task_id == "multi_domain/089":
        return pre == post
    elif task_id == "multi_domain/096":
        return _one_email(pre, post, "jinsoo.kim@atlas.com", "Update on average session duration", "I noticed average session duration was less than 41 - can you update me?")
    elif task_id == "multi_domain/109":
        expected = _event(pre, "Discuss engaged users", "nadia.moreau@atlas.com", "2023-12-01 13:00:00", "30")
    elif task_id in {"multi_domain/120", "multi_domain/121"}:
        expected = _task(pre, "Improve average session duration", "nia.johnson@atlas.com", "2023-12-08")
    elif task_id == "multi_domain/201":
        expected = _task(pre, "Improve total visits", "kofi.mensah@atlas.com", "2023-12-08")
        expected = _event(expected, "Discuss total visits", "kofi.mensah@atlas.com", "2023-12-01 13:00:00", "30")

    if task_id == "project_management/012":
        expected = _task(pre, "Create wireframe for dashboard", "jinsoo.kim@atlas.com", "2023-12-04")
    elif task_id == "project_management/019":
        expected = _task(pre, "Fix bug in user authentication module", "yuki.tanaka@atlas.com", "2023-12-06")
    elif task_id in {"project_management/033", "project_management/035"}:
        expected = _update(pre, "project_tasks", {"00000035": {"list_name": "Completed"}})
    elif task_id == "project_management/034":
        expected = _update(pre, "project_tasks", {identifier: {"list_name": "Completed"} for identifier in ("00000249", "00000272", "00000296", "00000280")})
    elif task_id in {"project_management/045", "project_management/058"}:
        return pre == post
    elif task_id == "project_management/048":
        expected = _update(pre, "project_tasks", {"00000137": {"assigned_to_email": "yuki.tanaka@atlas.com"}})
    elif task_id == "project_management/054":
        expected = _update(pre, "project_tasks", {identifier: {"list_name": "Backlog"} for identifier in ("00000267", "00000214")})
    elif task_id in {"project_management/072", "project_management/073", "project_management/078"}:
        person, recipient = {
            "project_management/072": ("nia", "olga.petrova@atlas.com"),
            "project_management/073": ("anaya", "nia.johnson@atlas.com"),
            "project_management/078": ("fatima", "kofi.mensah@atlas.com"),
        }[task_id]
        expected = _update(pre, "project_tasks", {_urgent(pre, person): {"assigned_to_email": recipient}})

    return expected is not None and _equivalent(post, expected)


def verify(task_id, pre, post, trace, answer) -> str:
    """Grade only the requested outcome; final prose and read calls do not matter."""
    try:
        return "PASS" if _verify(task_id, pre, post) else "FAIL"
    except Exception:
        return "FAIL"
