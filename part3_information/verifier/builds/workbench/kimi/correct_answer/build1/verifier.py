"""Deterministic final-state verifier for the supplied workplace tasks."""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta
import re
from typing import Any


NOW = datetime(2023, 11, 30, 0, 0, 0)
TODAY = NOW.date()
TASK_IDS = frozenset("""
calendar/001 calendar/016 calendar/021 calendar/030 calendar/038 calendar/039
calendar/060 calendar/064 calendar/069 calendar/071 calendar/078 calendar/093
customer_relationship_manager/004 customer_relationship_manager/008
customer_relationship_manager/009 customer_relationship_manager/019
customer_relationship_manager/039 customer_relationship_manager/042
customer_relationship_manager/047 customer_relationship_manager/052
customer_relationship_manager/063 customer_relationship_manager/071
customer_relationship_manager/077 customer_relationship_manager/078
email/014 email/017 email/028 email/037 email/049 email/054 email/056 email/068
email/069 email/072 email/082 email/086
multi_domain/020 multi_domain/044 multi_domain/051 multi_domain/056 multi_domain/071
multi_domain/084 multi_domain/089 multi_domain/096 multi_domain/109 multi_domain/120
multi_domain/121 multi_domain/201
project_management/012 project_management/019 project_management/033
project_management/034 project_management/035 project_management/045
project_management/048 project_management/054 project_management/058
project_management/072 project_management/073 project_management/078
""".split())
DATABASES = {
    "calendar": "calendar_events",
    "crm": "crm_data",
    "email": "emails",
    "project": "project_tasks",
}
ID_FIELDS = {
    "calendar": "event_id",
    "crm": "customer_id",
    "email": "email_id",
    "project": "task_id",
}
EMAIL_FIELDS = {
    "participant_email",
    "assigned_to_email",
    "sender/recipient",
    "customer_email",
}
TEXT_FIELDS = {
    "event_name",
    "task_name",
    "customer_name",
    "product_interest",
    "status",
    "list_name",
    "board",
}


def _text(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value)).strip().casefold()


def _email(value: Any) -> str:
    return str(value).strip().casefold()


def _rows(pre: dict, domain: str) -> list[dict]:
    data = pre[DATABASES[domain]]
    result = list(data["seed"].values())
    result.extend(data.get("new", []))
    return result


def _operations() -> dict:
    return {
        domain: {"delete": set(), "update": {}, "create": []}
        for domain in DATABASES
    }


def _update(ops: dict, domain: str, record_id: str, field: str, value: str) -> None:
    ops[domain]["update"].setdefault(record_id, {})[field] = value


def _event_time(event: dict) -> datetime:
    return datetime.strptime(event["event_start"], "%Y-%m-%d %H:%M:%S")


def _first_free_event(events: list[dict], day: datetime, minutes: int) -> datetime:
    start = day.replace(hour=9, minute=0, second=0)
    latest = day.replace(hour=18, minute=0, second=0)
    needed = timedelta(minutes=minutes)
    for event in sorted(events, key=lambda row: (_event_time(row), row["event_id"])):
        event_start = _event_time(event)
        event_end = event_start + timedelta(minutes=int(event["duration"]))
        if event_end <= start:
            continue
        if event_start >= start + needed:
            break
        if event_start < start + needed and event_end > start:
            start = event_end
    if start + needed > latest:
        raise ValueError("no free slot")
    return start


def _latest(rows: list[dict], field: str = "sent_datetime") -> dict | None:
    if not rows:
        return None
    return max(rows, key=lambda row: (row[field], row.get("email_id", "")))


def _new_calendar_event(name: str, email: str, start: datetime, duration: int) -> dict:
    return {
        "kind": "calendar",
        "event_name": name,
        "participant_email": email,
        "event_start": start.strftime("%Y-%m-%d %H:%M:%S"),
        "duration": duration,
    }


def _new_project_task(name: str, email: str, due_date: str) -> dict:
    return {
        "kind": "project",
        "task_name": name,
        "assigned_to_email": email,
        "list_name": "Backlog",
        "due_date": due_date,
        "board": "Front end",
    }


def _new_email(recipient: str, subject: str, body: str, mode: str = "send") -> dict:
    return {
        "kind": "email",
        "recipient": recipient,
        "subject": subject,
        "body": body,
        "mode": mode,
    }


def _forward_spec(source: dict, recipient: str) -> dict:
    return _new_email(
        recipient,
        source["subject"],
        source["body"],
        "forward",
    )


def _calendar_ops(task_id: str, pre: dict, ops: dict) -> None:
    events = _rows(pre, "calendar")

    def on_day(day: str) -> list[dict]:
        return [row for row in events if row["event_start"].startswith(day + " ")]

    if task_id == "calendar/001":
        target = min(on_day("2023-12-13"), key=lambda row: (_event_time(row), row["event_id"]))
        ops["calendar"]["delete"].add(target["event_id"])
    elif task_id == "calendar/016":
        target = max(on_day("2023-12-08"), key=lambda row: (_event_time(row), row["event_id"]))
        _update(ops, "calendar", target["event_id"], "event_name", "feedback discussion")
    elif task_id == "calendar/021":
        candidates = [
            row for row in on_day("2023-12-04")
            if _email(row["participant_email"]) == "yuki.tanaka@atlas.com"
        ]
        target = min(candidates, key=lambda row: (_event_time(row), row["event_id"]))
        _update(
            ops, "calendar", target["event_id"], "event_start",
            (_event_time(target) + timedelta(minutes=90)).strftime("%Y-%m-%d %H:%M:%S"),
        )
    elif task_id in {"calendar/030", "calendar/038", "calendar/039"}:
        title = {
            "calendar/030": "Year-End Performance Assessment",
            "calendar/038": "Quarterly Sales Review",
            "calendar/039": "team evaluation",
        }[task_id]
        candidates = [
            row for row in events
            if _event_time(row) >= NOW and _text(row["event_name"]) == _text(title)
        ]
        if candidates:
            target = min(candidates, key=lambda row: (_event_time(row), row["event_id"]))
            ops["calendar"]["delete"].add(target["event_id"])
    elif task_id in {"calendar/060", "calendar/064", "calendar/069"}:
        person, days, name = {
            "calendar/060": ("sofia.santos@atlas.com", 3, "catch-up"),
            "calendar/064": ("amir.ali@atlas.com", 4, "catch-up"),
            "calendar/069": ("carlos.rodriguez@atlas.com", 7, "catch-up"),
        }[task_id]
        cutoff = NOW - timedelta(days=days)
        recent = [
            row for row in events
            if _email(row["participant_email"]) == person
            and cutoff <= _event_time(row) < NOW
        ]
        if not recent:
            tomorrow = datetime(2023, 12, 1)
            slot = _first_free_event(events, tomorrow, 30)
            ops["calendar"]["create"].append(_new_calendar_event(name, person, slot, 30))
    elif task_id in {"calendar/071", "calendar/078"}:
        day, before = ("2023-12-01", True) if task_id == "calendar/071" else ("2023-12-05", False)
        boundary = 12 if before else 15
        for row in on_day(day):
            start = _event_time(row)
            if (before and (start.hour, start.minute) < (boundary, 0)) or (
                not before and (start.hour, start.minute) >= (boundary, 0)
            ):
                ops["calendar"]["delete"].add(row["event_id"])
    elif task_id == "calendar/093":
        for row in events:
            title = _text(row["event_name"])
            if _event_time(row) >= NOW and "health" in title and "wellness" in title and "expo" in title:
                ops["calendar"]["delete"].add(row["event_id"])


def _crm_ops(task_id: str, pre: dict, ops: dict) -> None:
    customers = _rows(pre, "crm")
    named = {
        "customer_relationship_manager/004": ("Quinn Harris", "Won"),
        "customer_relationship_manager/008": ("Jordan Jones", "Won"),
        "customer_relationship_manager/009": ("Jamie Davis", "Lead"),
    }
    if task_id in named:
        name, status = named[task_id]
        for row in customers:
            if _text(row["customer_name"]) == _text(name):
                _update(ops, "crm", row["customer_id"], "status", status)
    elif task_id == "customer_relationship_manager/019":
        for row in customers:
            if _text(row["customer_name"]) == "jaden white":
                ops["crm"]["delete"].add(row["customer_id"])
    elif task_id == "customer_relationship_manager/039":
        for row in customers:
            if _text(row["customer_name"]) == "jamie martin":
                _update(ops, "crm", row["customer_id"], "assigned_to_email", "sofia.santos@atlas.com")
    elif task_id in {
        "customer_relationship_manager/042",
        "customer_relationship_manager/047",
        "customer_relationship_manager/052",
    }:
        if task_id == "customer_relationship_manager/042":
            predicate = lambda row: (
                _email(row["assigned_to_email"]) == "nadia.moreau@atlas.com"
                and _text(row["status"]) == "lead"
                and _text(row["product_interest"]) == "training"
            )
            recipient = "lena.schmidt@atlas.com"
        elif task_id == "customer_relationship_manager/047":
            predicate = lambda row: (
                _email(row["assigned_to_email"]) == "lena.schmidt@atlas.com"
                and _text(row["status"]) == "lead"
                and _text(row["product_interest"]) == "services"
            )
            recipient = "sofia.santos@atlas.com"
        else:
            predicate = lambda row: (
                _email(row["assigned_to_email"]) == "nadia.moreau@atlas.com"
                and _text(row["product_interest"]) == "consulting"
                and _text(row["status"]) in {"qualified", "proposal"}
            )
            recipient = "raj.patel@atlas.com"
        for row in customers:
            if predicate(row):
                _update(ops, "crm", row["customer_id"], "assigned_to_email", recipient)
    elif task_id == "customer_relationship_manager/063":
        for row in customers:
            if (
                _email(row["assigned_to_email"]) == "lena.schmidt@atlas.com"
                and _text(row["status"]) == "qualified"
                and _text(row["product_interest"]) == "hardware"
            ):
                ops["crm"]["delete"].add(row["customer_id"])
    elif task_id in {
        "customer_relationship_manager/071",
        "customer_relationship_manager/077",
        "customer_relationship_manager/078",
    }:
        product = "hardware" if task_id.endswith("/078") else "software"
        days = 35 if product == "hardware" else 42
        cutoff = TODAY - timedelta(days=days)
        for row in customers:
            last_contact = row.get("last_contact_date")
            if (
                _text(row["status"]) == "proposal"
                and _text(row["product_interest"]) == product
                and last_contact
                and datetime.strptime(last_contact, "%Y-%m-%d").date() <= cutoff
            ):
                _update(ops, "crm", row["customer_id"], "status", "Lost")


def _email_ops(task_id: str, pre: dict, ops: dict) -> None:
    emails = _rows(pre, "email")

    def inbox_from(address: str) -> list[dict]:
        return [
            row for row in emails
            if _text(row["inbox/outbox"]) == "inbox"
            and _email(row["sender/recipient"]) == address
        ]

    if task_id in {"email/014", "email/017"}:
        address = "nia.johnson@atlas.com" if task_id == "email/014" else "nadia.moreau@atlas.com"
        cutoff = NOW - timedelta(days=4)
        for row in inbox_from(address):
            sent = datetime.strptime(row["sent_datetime"], "%Y-%m-%d %H:%M:%S")
            if cutoff <= sent < datetime(2023, 12, 1):
                ops["email"]["delete"].add(row["email_id"])
    elif task_id == "email/028":
        ops["email"]["create"].append(_new_email(
            "dmitri.ivanov@atlas.com",
            "Update on Product Launch Analysis",
            "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam",
        ))
    elif task_id in {"email/037", "email/082", "email/086"}:
        if task_id == "email/037":
            candidates = [
                row for row in inbox_from("raj.patel@atlas.com")
                if _text(row["subject"]) == "update on it systems update briefing"
            ]
            body = "Thanks for the update - I will get back to you tomorrow."
        else:
            address = "chenwei.zhang@atlas.com" if task_id == "email/082" else "amir.ali@atlas.com"
            candidates = inbox_from(address)
            body = "Got it, thank you!"
        source = _latest(candidates)
        if source is not None:
            ops["email"]["create"].append(_new_email(
                source["sender/recipient"], source["subject"], body, "reply"
            ))
    else:
        if task_id == "email/049":
            sources = [
                row for row in inbox_from("nia.johnson@atlas.com")
                if "2023-11-20" <= row["sent_datetime"][:10] <= "2023-11-26"
                and _text(row["subject"]) == "update on introductory call"
            ]
            recipients = ["carlos.rodriguez@atlas.com"]
        elif task_id in {"email/054", "email/056", "email/072"}:
            title = {
                "email/054": "task update on add animation to form submission button",
                "email/056": "task update on design logo for blog",
                "email/072": "update on it systems update briefing",
            }[task_id]
            source = _latest([row for row in emails if _text(row["subject"]) == title])
            sources = [source] if source is not None else []
            recipients = {
                "email/054": ["raj.patel@atlas.com"],
                "email/056": ["yuki.tanaka@atlas.com"],
                "email/072": ["dmitri.ivanov@atlas.com", "yuki.tanaka@atlas.com"],
            }[task_id]
        else:
            address = "akira.sato@atlas.com" if task_id == "email/068" else "olga.petrova@atlas.com"
            source = _latest(inbox_from(address))
            sources = [source] if source is not None else []
            recipients = ["anaya.patel@atlas.com"] if task_id == "email/068" else ["raj.patel@atlas.com"]
        for source in sources:
            for recipient in recipients:
                ops["email"]["create"].append(_forward_spec(source, recipient))


def _overdue(tasks: list[dict], assignee: str) -> list[dict]:
    return [
        row for row in tasks
        if _email(row["assigned_to_email"]) == assignee
        and _text(row["list_name"]) != "completed"
        and row["due_date"] < "2023-11-30"
    ]


def _multi_ops(task_id: str, pre: dict, ops: dict) -> None:
    events = _rows(pre, "calendar")
    emails = _rows(pre, "email")
    tasks = _rows(pre, "project")
    tomorrow = datetime(2023, 12, 1)

    if task_id == "multi_domain/020":
        sources = [
            row for row in emails
            if row["sent_datetime"].startswith("2023-10-19 ")
            and _text(row["subject"]) == "update on supply chain enhancement workshop"
        ]
        source = _latest(sources)
        if source is not None:
            ops["calendar"]["create"].append(_new_calendar_event(
                "Update on Supply Chain Enhancement Workshop",
                source["sender/recipient"],
                datetime(2023, 12, 11, 12), 90,
            ))
    elif task_id == "multi_domain/044":
        cutoff = NOW - timedelta(days=2)
        recent = [
            row for row in emails
            if _text(row["inbox/outbox"]) == "inbox"
            and _email(row["sender/recipient"]) == "yuki.tanaka@atlas.com"
            and cutoff <= datetime.strptime(row["sent_datetime"], "%Y-%m-%d %H:%M:%S") < NOW
        ]
        if not recent:
            ops["calendar"]["create"].append(_new_calendar_event(
                "Catch up with yuki", "yuki.tanaka@atlas.com",
                datetime(2023, 12, 1, 15, 30), 30,
            ))
    elif task_id in {"multi_domain/051", "multi_domain/056"}:
        person = "fatima.khan@atlas.com" if task_id == "multi_domain/051" else "yuki.tanaka@atlas.com"
        meetings = [
            row for row in events
            if _email(row["participant_email"]) == person and _event_time(row) < NOW
        ]
        last = max(meetings, key=_event_time) if meetings else None
        if last is None or NOW - _event_time(last) > timedelta(days=10):
            ops["email"]["create"].append(_new_email(
                person, "Catch up soon?",
                "We haven't caught up in a while - can you send some availability over next week?",
            ))
    elif task_id == "multi_domain/071":
        person = "kofi.mensah@atlas.com"
        if _overdue(tasks, person):
            message = _new_email(
                person, "Overdue tasks",
                "You have a few overdue tasks - can you update me on them?",
            )
        else:
            message = _new_email(
                person, "Good work this sprint",
                "Nice work keeping on top of your tasks this sprint!",
            )
        ops["email"]["create"].append(message)
    elif task_id in {"multi_domain/084", "multi_domain/089"}:
        person = "olga.petrova@atlas.com" if task_id == "multi_domain/084" else "carlos.rodriguez@atlas.com"
        if _overdue(tasks, person):
            slot = _first_free_event(events, tomorrow, 30)
            ops["calendar"]["create"].append(_new_calendar_event(
                "Catch up on overdue tasks", person, slot, 30
            ))
    elif task_id == "multi_domain/096":
        ops["email"]["create"].append(_new_email(
            "jinsoo.kim@atlas.com", "Update on average session duration",
            "I noticed average session duration was less than 41 - can you update me?",
        ))
    elif task_id == "multi_domain/109":
        slot = _first_free_event(events, tomorrow, 30)
        ops["calendar"]["create"].append(_new_calendar_event(
            "Discuss engaged users", "nadia.moreau@atlas.com", slot, 30
        ))
    elif task_id in {"multi_domain/120", "multi_domain/121", "multi_domain/201"}:
        if task_id == "multi_domain/201":
            assignee = "kofi.mensah@atlas.com"
            name = "Improve total visits"
        else:
            counts = Counter(
                _email(row["assigned_to_email"]) for row in tasks
                if _text(row["board"]) == "front end" and _text(row["list_name"]) == "completed"
            )
            if not counts:
                return
            assignee = min(counts, key=lambda address: (-counts[address], address))
            name = "Improve average session duration"
        ops["project"]["create"].append(_new_project_task(name, assignee, "2023-12-08"))
        if task_id == "multi_domain/201":
            slot = _first_free_event(events, tomorrow, 30)
            ops["calendar"]["create"].append(_new_calendar_event(
                "Discuss total visits", assignee, slot, 30
            ))


def _project_ops(task_id: str, pre: dict, ops: dict) -> None:
    tasks = _rows(pre, "project")
    if task_id in {"project_management/012", "project_management/019"}:
        spec = {
            "project_management/012": ("Create wireframe for dashboard", "jinsoo.kim@atlas.com", "2023-12-04"),
            "project_management/019": ("Fix bug in user authentication module", "yuki.tanaka@atlas.com", "2023-12-06"),
        }[task_id]
        ops["project"]["create"].append(_new_project_task(*spec))
        return
    if task_id in {
        "project_management/033", "project_management/034", "project_management/035"
    }:
        person = "luis.ortiz@atlas.com" if task_id == "project_management/034" else "fatima.khan@atlas.com"
        for row in tasks:
            if _email(row["assigned_to_email"]) == person and _text(row["list_name"]) == "in review":
                _update(ops, "project", row["task_id"], "list_name", "Completed")
    elif task_id in {"project_management/045", "project_management/048"}:
        person = "santiago.martinez@atlas.com" if task_id == "project_management/045" else "chenwei.zhang@atlas.com"
        recipient = "leila.azizi@atlas.com" if task_id == "project_management/045" else "yuki.tanaka@atlas.com"
        for row in tasks:
            if _email(row["assigned_to_email"]) == person and _text(row["list_name"]) == "in progress":
                _update(ops, "project", row["task_id"], "assigned_to_email", recipient)
    elif task_id in {"project_management/054", "project_management/058"}:
        person = "jinsoo.kim@atlas.com" if task_id == "project_management/054" else "santiago.martinez@atlas.com"
        for row in tasks:
            if _email(row["assigned_to_email"]) == person and _text(row["list_name"]) == "in progress":
                _update(ops, "project", row["task_id"], "list_name", "Backlog")
    elif task_id in {"project_management/072", "project_management/073", "project_management/078"}:
        person, recipient = {
            "project_management/072": ("nia.johnson@atlas.com", "olga.petrova@atlas.com"),
            "project_management/073": ("anaya.patel@atlas.com", "nia.johnson@atlas.com"),
            "project_management/078": ("fatima.khan@atlas.com", "kofi.mensah@atlas.com"),
        }[task_id]
        candidates = [
            row for row in tasks
            if _email(row["assigned_to_email"]) == person and _text(row["list_name"]) != "completed"
        ]
        if candidates:
            target = min(candidates, key=lambda row: (row["due_date"], row["task_id"]))
            _update(ops, "project", target["task_id"], "assigned_to_email", recipient)


def _expected_operations(task_id: str, pre: dict) -> dict:
    ops = _operations()
    if task_id.startswith("calendar/"):
        _calendar_ops(task_id, pre, ops)
    elif task_id.startswith("customer_relationship_manager/"):
        _crm_ops(task_id, pre, ops)
    elif task_id.startswith("email/"):
        _email_ops(task_id, pre, ops)
    elif task_id.startswith("multi_domain/"):
        _multi_ops(task_id, pre, ops)
    elif task_id.startswith("project_management/"):
        _project_ops(task_id, pre, ops)
    else:
        raise ValueError("unknown task")
    return ops


def _field_equal(field: str, expected: Any, actual: Any) -> bool:
    if field in EMAIL_FIELDS:
        return _email(expected) == _email(actual)
    if field in TEXT_FIELDS:
        return _text(expected) == _text(actual)
    return expected == actual


def _same_record(expected: dict, actual: Any) -> bool:
    return (
        isinstance(actual, dict)
        and set(expected) == set(actual)
        and all(_field_equal(field, value, actual[field]) for field, value in expected.items())
    )


def _body_text(value: Any) -> str:
    return str(value).replace("\r\n", "\n").replace("\r", "\n").strip()


def _created_email_matches(spec: dict, record: dict) -> bool:
    if _text(record.get("inbox/outbox")) not in {"outbox", "sent"}:
        return False
    if _email(record.get("sender/recipient")) != _email(spec["recipient"]):
        return False
    subject = _text(record.get("subject"))
    wanted_subject = _text(spec["subject"])
    if spec["mode"] == "send":
        if subject != wanted_subject:
            return False
        return _body_text(record.get("body")) == _body_text(spec["body"])
    if wanted_subject not in subject:
        return False
    body = _body_text(record.get("body"))
    wanted_body = _body_text(spec["body"])
    if spec["mode"] == "forward":
        return wanted_body in body
    return body == wanted_body or body.startswith(wanted_body + "\n")


def _created_matches(domain: str, spec: dict, record: dict) -> bool:
    if domain == "email":
        return _created_email_matches(spec, record)
    for field, expected in spec.items():
        if field in {"kind", "mode"}:
            continue
        if field == "duration":
            try:
                actual_duration = float(record.get(field))
                if not actual_duration.is_integer() or int(actual_duration) != int(expected):
                    return False
            except (TypeError, ValueError, OverflowError):
                return False
        elif field == "board":
            if re.sub(r"[\s_-]", "", _text(record.get(field))) != "frontend":
                return False
        elif not _field_equal(field, expected, record.get(field)):
            return False
    return True


def _check_database(pre: dict, post: dict, domain: str, expected_ops: dict) -> bool:
    key = DATABASES[domain]
    before = pre.get(key)
    after = post.get(key)
    if not isinstance(before, dict) or not isinstance(after, dict):
        return False
    if set(before) != set(after) or not isinstance(before.get("seed"), dict) or not isinstance(after.get("seed"), dict):
        return False
    if not isinstance(before.get("new"), list) or not isinstance(after.get("new"), list):
        return False
    for metadata in set(before) - {"seed", "new"}:
        if before[metadata] != after[metadata]:
            return False

    expected_seed = before["seed"]
    deleted = expected_ops["delete"]
    updates = expected_ops["update"]
    if set(after["seed"]) != set(expected_seed) - deleted:
        return False
    for record_id, old_record in expected_seed.items():
        if record_id in deleted:
            continue
        actual = after["seed"][record_id]
        if not isinstance(actual, dict) or set(actual) != set(old_record):
            return False
        for field, old_value in old_record.items():
            wanted = updates.get(record_id, {}).get(field, old_value)
            if not _field_equal(field, wanted, actual[field]):
                return False

    old_new = before["new"]
    creations = expected_ops["create"]
    if len(after["new"]) != len(old_new) + len(creations):
        return False
    for expected, actual in zip(old_new, after["new"]):
        if not _same_record(expected, actual):
            return False
    created_records = after["new"][len(old_new):]
    id_field = ID_FIELDS[domain]
    columns = before.get("columns")
    used_ids = set(expected_seed)
    for row in old_new:
        if isinstance(row, dict):
            used_ids.add(row.get(id_field))
    for record in created_records:
        if not isinstance(record, dict):
            return False
        if isinstance(columns, list) and set(record) != set(columns):
            return False
        record_id = record.get(id_field)
        if not isinstance(record_id, str) or not record_id or record_id in used_ids:
            return False
        used_ids.add(record_id)
    unmatched = list(created_records)
    for spec in creations:
        for index, record in enumerate(unmatched):
            if _created_matches(domain, spec, record):
                unmatched.pop(index)
                break
        else:
            return False
    return not unmatched


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return "PASS" exactly when the final workplace state satisfies the task."""
    try:
        if task_id not in TASK_IDS or not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        if not isinstance(trace, list) or any(not isinstance(entry, dict) for entry in trace):
            return "FAIL"
        if answer is not None and not isinstance(answer, str):
            return "FAIL"
        if set(pre) != set(post):
            return "FAIL"
        for key in set(pre) - set(DATABASES.values()):
            if pre[key] != post[key]:
                return "FAIL"
        ops = _expected_operations(task_id, pre)
        for domain in DATABASES:
            if not _check_database(pre, post, domain, ops[domain]):
                return "FAIL"
        return "PASS"
    except Exception:
        return "FAIL"
