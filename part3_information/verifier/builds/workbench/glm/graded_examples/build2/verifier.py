"""Deterministic end-state verifier for the G3 workplace tool-use tasks."""

from __future__ import annotations

import copy
import datetime as dt
from collections import Counter
from typing import Any


_WEEKDAY = {
    "monday": 0,
    "tuesday": 1,
    "wednesday": 2,
    "thursday": 3,
    "friday": 4,
    "saturday": 5,
    "sunday": 6,
}

_STATUS = {"qualified", "won", "lost", "lead", "proposal"}
_PRODUCT = {"software", "hardware", "services", "consulting", "training"}
_LIST_NAME = {"backlog", "in progress", "in review", "completed"}
_BOARD = {"back end", "front end", "design"}


def _fail() -> str:
    return "FAIL"


def _is_dict(value: Any) -> bool:
    return isinstance(value, dict)


def _rows(state: dict, database: str) -> dict:
    container = state.get(database)
    if not _is_dict(container):
        return {}
    rows = container.get("seed")
    return rows if _is_dict(rows) else {}


def _new_rows(state: dict, database: str) -> list:
    container = state.get(database)
    if not _is_dict(container):
        return []
    rows = container.get("new")
    return rows if isinstance(rows, list) else []


def _text(value: Any) -> str:
    if value is None:
        return ""
    if not isinstance(value, str):
        return str(value)
    return value


def _lower(value: Any) -> str:
    return _text(value).lower()


def _email(value: Any) -> str:
    return _lower(value)


def _parse_datetime(value: Any) -> dt.datetime | None:
    if isinstance(value, dict):
        value = value.get("value")
    if not isinstance(value, str):
        return None
    normalized = value.replace("T", " ")
    try:
        return dt.datetime.strptime(normalized, "%Y-%m-%d %H:%M:%S")
    except (TypeError, ValueError):
        return None


def _same_datetime(left: Any, right: Any) -> bool:
    if left == right:
        return True
    left_dt = _parse_datetime(left)
    right_dt = _parse_datetime(right)
    return left_dt is not None and left_dt == right_dt


def _valid_state(state: Any) -> bool:
    if not _is_dict(state):
        return False
    required = {
        "analytics_data",
        "calendar_events",
        "crm_data",
        "directory_emails",
        "emails",
        "plots_data",
        "project_tasks",
    }
    if not required.issubset(state):
        return False
    for database in (
        "calendar_events",
        "crm_data",
        "emails",
        "project_tasks",
    ):
        container = state.get(database)
        if not _is_dict(container) or not _is_dict(container.get("seed")) or not isinstance(container.get("new"), list):
            return False
    directory = state.get("directory_emails")
    if not _is_dict(directory):
        return False
    for database in ("analytics_data", "plots_data"):
        if not _is_dict(state.get(database)):
            return False
    return True


def _canonical_crm_row(row: Any) -> dict | None:
    if not _is_dict(row):
        return None
    result = copy.deepcopy(row)
    for field in ("assigned_to_email", "customer_email"):
        if field in result:
            result[field] = _email(result.get(field))
    if "status" in result:
        status = _lower(result.get("status"))
        if status not in _STATUS:
            return None
        result["status"] = status.title()
    if "product_interest" in result:
        product = _lower(result.get("product_interest"))
        if product not in _PRODUCT:
            return None
        result["product_interest"] = product.title()
    return result


def _canonical_event_row(row: Any) -> dict | None:
    if not _is_dict(row):
        return None
    result = copy.deepcopy(row)
    if "participant_email" in result:
        result["participant_email"] = _email(result.get("participant_email"))
    if "duration" in result:
        result["duration"] = _text(result.get("duration"))
    return result


def _canonical_task_row(row: Any) -> dict | None:
    if not _is_dict(row):
        return None
    result = copy.deepcopy(row)
    if "assigned_to_email" in result:
        result["assigned_to_email"] = _email(result.get("assigned_to_email"))
    if "list_name" in result:
        list_name = _lower(result.get("list_name"))
        if list_name not in _LIST_NAME:
            return None
        result["list_name"] = {
            "backlog": "Backlog",
            "in progress": "In Progress",
            "in review": "In Review",
            "completed": "Completed",
        }[list_name]
    if "board" in result:
        board = _lower(result.get("board"))
        if board not in _BOARD:
            return None
        result["board"] = {"back end": "Back end", "front end": "Front end", "design": "Design"}[board]
    return result


def _canonical_rows(database: str, rows: Any) -> dict | None:
    if not _is_dict(rows):
        return None
    result: dict[str, Any] = {}
    for row_id, row in rows.items():
        if database == "crm_data":
            canonical = _canonical_crm_row(row)
        elif database == "calendar_events":
            canonical = _canonical_event_row(row)
        elif database == "project_tasks":
            canonical = _canonical_task_row(row)
        else:
            canonical = copy.deepcopy(row)
        if canonical is None:
            return None
        result[str(row_id)] = canonical
    return result


def _normalize_seed(database: str, state: dict) -> dict | None:
    container = state.get(database)
    if not _is_dict(container):
        return None
    normalized = copy.deepcopy(container)
    normalized["seed"] = _canonical_rows(database, normalized.get("seed"))
    if normalized["seed"] is None:
        return None
    return normalized


def _next_weekday(today: dt.date, weekday_name: str) -> dt.date:
    weekday = _WEEKDAY[weekday_name]
    days_ahead = (weekday - today.weekday()) % 7
    if days_ahead == 0:
        days_ahead = 7
    return today + dt.timedelta(days=days_ahead)


def _events_on_or_after(state: dict, start: str) -> list[tuple[str, dict]]:
    return sorted(
        (
            (event_id, row)
            for event_id, row in _rows(state, "calendar_events").items()
            if _text(row.get("event_start")) >= start
        ),
        key=lambda item: (_text(item[1].get("event_start")), str(item[0])),
    )


def _first_free_slot(state: dict, day: dt.date, duration: int) -> str | None:
    day_start = dt.datetime.combine(day, dt.time(9, 0))
    day_end = dt.datetime.combine(day, dt.time(18, 0))
    intervals: list[tuple[dt.datetime, dt.datetime]] = []
    for _, event in _rows(state, "calendar_events").items():
        start = _parse_datetime(event.get("event_start"))
        try:
            event_duration = int(event.get("duration", "0"))
        except (TypeError, ValueError):
            return None
        if start is None:
            return None
        end = start + dt.timedelta(minutes=event_duration)
        if start < day_end and end > day_start:
            intervals.append((max(start, day_start), min(end, day_end)))
    intervals.sort()
    cursor = day_start
    for start, end in intervals:
        if cursor + dt.timedelta(minutes=duration) <= start:
            return cursor.strftime("%Y-%m-%d %H:%M:%S")
        cursor = max(cursor, end)
    if cursor + dt.timedelta(minutes=duration) <= day_end:
        return cursor.strftime("%Y-%m-%d %H:%M:%S")
    return None


def _canonical_email_body(body: Any) -> str:
    return _text(body).replace("\r\n", "\n")


def _forward_email_specs(
    state: dict, email_ids: list[str], recipients: list[str]
) -> list[dict]:
    source_rows = _rows(state, "emails")
    specs: list[dict] = []
    for email_id in email_ids:
        source = source_rows.get(email_id)
        if not _is_dict(source):
            return []
        subject = "FW: " + _text(source.get("subject"))
        body = _canonical_email_body(source.get("body"))
        for recipient in recipients:
            specs.append(
                {
                    "recipient": _email(recipient),
                    "subject": subject,
                    "bodies": (body,),
                }
            )
    return specs


def _crm_matches(
    state: dict,
    assigned_to: str | None = None,
    statuses: set[str] | None = None,
    products: set[str] | None = None,
) -> list[str]:
    matches: list[str] = []
    for customer_id, row in _rows(state, "crm_data").items():
        if assigned_to is not None and _email(row.get("assigned_to_email")) != _email(assigned_to):
            continue
        if statuses is not None and _lower(row.get("status")) not in statuses:
            continue
        if products is not None and _lower(row.get("product_interest")) not in products:
            continue
        matches.append(str(customer_id))
    return sorted(matches)


def _expected_emails(state: dict, task_id: str) -> tuple[list[dict], dict[str, Any], list[dict]] | None:
    source_rows = _rows(state, "emails")
    deletions: set[str] = set()
    updates: dict[str, dict[str, Any]] = {}
    new_emails: list[dict] = []

    if task_id == "email/014":
        cutoff = "2023-11-26"
        deletions = {
            email_id
            for email_id, row in source_rows.items()
            if _email(row.get("sender/recipient")) == "nia.johnson@atlas.com"
            and _text(row.get("sent_datetime"))[:10] >= cutoff
            and _text(row.get("sent_datetime"))[:10] <= "2023-11-30"
        }
    elif task_id == "email/017":
        cutoff = "2023-11-26"
        deletions = {
            email_id
            for email_id, row in source_rows.items()
            if _email(row.get("sender/recipient")) == "nadia.moreau@atlas.com"
            and _text(row.get("sent_datetime"))[:10] >= cutoff
            and _text(row.get("sent_datetime"))[:10] <= "2023-11-30"
        }
    elif task_id == "email/028":
        body = " Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam\n"
        new_emails.append(
            {
                "recipient": "dmitri.ivanov@atlas.com",
                "subject": " Update on Product Launch Analysis\n",
                "bodies": (body, body.strip()),
            }
        )
    elif task_id == "email/037":
        matches = [
            (email_id, row)
            for email_id, row in source_rows.items()
            if _email(row.get("sender/recipient")) == "raj.patel@atlas.com"
            and _lower(row.get("subject")) == "update on it systems update briefing"
        ]
        if not matches:
            return None
        reply_to = max(matches, key=lambda item: _text(item[1].get("sent_datetime")))[0]
        body = " Thanks for the update - I will get back to you tomorrow.\n"
        new_emails.append(
            {
                "recipient": "raj.patel@atlas.com",
                "subject": "Update on IT Systems Update Briefing",
                "bodies": (body, body.strip()),
            }
        )
    elif task_id == "email/049":
        matches = [
            email_id
            for email_id, row in source_rows.items()
            if _email(row.get("sender/recipient")) == "nia.johnson@atlas.com"
            and "2023-11-20" <= _text(row.get("sent_datetime"))[:10] <= "2023-11-26"
            and _lower(row.get("subject")) == "update on introductory call"
        ]
        specs = _forward_email_specs(state, sorted(matches), ["carlos.rodriguez@atlas.com"])
        if len(specs) != len(matches):
            return None
        new_emails.extend(specs)
    elif task_id in {"email/054", "email/056"}:
        subject = (
            "Task Update on Add animation to form submission button"
            if task_id == "email/054"
            else "Task Update on Design logo for blog"
        )
        matches = [
            (email_id, row)
            for email_id, row in source_rows.items()
            if _lower(row.get("subject")) == _lower(subject)
        ]
        if not matches:
            return None
        latest_id = max(matches, key=lambda item: _text(item[1].get("sent_datetime")))[0]
        recipient = "raj.patel@atlas.com" if task_id == "email/054" else "yuki.tanaka@atlas.com"
        specs = _forward_email_specs(state, [latest_id], [recipient])
        if not specs:
            return None
        new_emails.extend(specs)
    elif task_id in {"email/068", "email/069"}:
        sender = "akira.sato@atlas.com" if task_id == "email/068" else "olga.petrova@atlas.com"
        recipient = "anaya.patel@atlas.com" if task_id == "email/068" else "raj.patel@atlas.com"
        matches = [
            (email_id, row)
            for email_id, row in source_rows.items()
            if _email(row.get("sender/recipient")) == sender
        ]
        if not matches:
            return None
        latest_id, latest_row = max(matches, key=lambda item: _text(item[1].get("sent_datetime")))
        specs = _forward_email_specs(state, [latest_id], [recipient])
        if not specs:
            return None
        if task_id == "email/069":
            specs[0]["bodies"] = specs[0]["bodies"] + (
                "FYI, forwarding this.\n\n---------- Forwarded message ----------\n"
                + _canonical_email_body(latest_row.get("body")),
            )
            specs[0]["subject"] = "Fwd: " + _text(latest_row.get("subject"))
        new_emails.extend(specs)
    elif task_id == "email/072":
        matches = [
            (email_id, row)
            for email_id, row in source_rows.items()
            if _lower(row.get("subject")) == "update on it systems update briefing"
        ]
        if not matches:
            return None
        latest_id = max(matches, key=lambda item: _text(item[1].get("sent_datetime")))[0]
        specs = _forward_email_specs(
            state, [latest_id], ["dmitri.ivanov@atlas.com", "yuki.tanaka@atlas.com"]
        )
        if len(specs) != 2:
            return None
        new_emails.extend(specs)
    elif task_id in {"email/082", "email/086"}:
        sender = "chenwei.zhang@atlas.com" if task_id == "email/082" else "amir.ali@atlas.com"
        matches = [
            (email_id, row)
            for email_id, row in source_rows.items()
            if _email(row.get("sender/recipient")) == sender
        ]
        if not matches:
            return None
        latest_id, latest_row = max(matches, key=lambda item: _text(item[1].get("sent_datetime")))
        new_emails.append(
            {
                "recipient": sender,
                "subject": _text(latest_row.get("subject")),
                "bodies": ("Got it, thank you!",),
            }
        )
    elif task_id == "multi_domain/051":
        body = " We haven't caught up in a while - can you send some availability over next week?\n"
        new_emails.append(
            {
                "recipient": "fatima.khan@atlas.com",
                "subject": " Catch up soon?\n",
                "bodies": (body,),
            }
        )
    elif task_id == "multi_domain/071":
        new_emails.append(
            {
                "recipient": "kofi.mensah@atlas.com",
                "subject": "Overdue tasks",
                "bodies": ("You have a few overdue tasks - can you update me on them?",),
            }
        )
    elif task_id == "multi_domain/096":
        new_emails.append(
            {
                "recipient": "jinsoo.kim@atlas.com",
                "subject": "Update on average session duration",
                "bodies": (
                    "I noticed average session duration was less than 41 - can you update me?",
                ),
            }
        )
    else:
        return ([], {}, [])

    return (new_emails, updates, sorted(deletions))


def _expected_plan(
    task_id: str, state: dict
) -> tuple[dict[str, Any], list[dict], list[dict], dict[str, list[str]], list[dict]] | None:
    """Return seed updates, new records, deletions, and expected new-email specs."""
    email_result = _expected_emails(state, task_id)
    if email_result is None:
        return None
    expected_email_specs, email_updates, email_deletions = email_result
    task_updates: dict[str, dict[str, Any]] = {}
    crm_updates: dict[str, dict[str, Any]] = {}
    new_events: list[dict] = []
    new_tasks: list[dict] = []
    deletions: dict[str, list[str]] = {"emails": email_deletions}
    calendar_updates: dict[str, dict[str, Any]] = {}

    if task_id == "calendar/001":
        matches = _events_on_or_after(state, "2023-12-13 00:00:00")
        if not matches:
            return None
        deletions["calendar_events"] = [matches[0][0]]
    elif task_id == "calendar/016":
        matches = _events_on_or_after(state, "2023-12-08 00:00:00")
        on_day = [(event_id, row) for event_id, row in matches if row.get("event_start").startswith("2023-12-08")]
        if not on_day:
            return None
        event_id = max(on_day, key=lambda item: item[1].get("event_start"))[0]
        calendar_updates[event_id] = {"event_name": "feedback discussion"}
    elif task_id == "calendar/021":
        matches = [
            (event_id, row)
            for event_id, row in _events_on_or_after(state, "2023-12-04 00:00:00")
            if _email(row.get("participant_email")) == "yuki.tanaka@atlas.com"
            and row.get("event_start").startswith("2023-12-04")
        ]
        if not matches:
            return None
        event_id = min(matches, key=lambda item: item[1].get("event_start"))[0]
        calendar_updates[event_id] = {"event_start": "2023-12-04 16:00:00"}
    elif task_id == "calendar/030":
        matches = [
            (event_id, row)
            for event_id, row in _events_on_or_after(state, "2023-11-30 00:00:00")
            if _lower(row.get("event_name")) == "year-end performance assessment"
        ]
        if not matches:
            return None
        deletions["calendar_events"] = [matches[0][0]]
    elif task_id == "calendar/038":
        matches = [
            (event_id, row)
            for event_id, row in _events_on_or_after(state, "2023-11-30 00:00:00")
            if _lower(row.get("event_name")) == "quarterly sales review"
        ]
        if not matches:
            return None
        deletions["calendar_events"] = [matches[0][0]]
    elif task_id == "calendar/039":
        matches = [
            (event_id, row)
            for event_id, row in _events_on_or_after(state, "2023-11-30 00:00:00")
            if _lower(row.get("event_name")) == "team evaluation"
        ]
        if not matches:
            return None
        deletions["calendar_events"] = [matches[0][0]]
    elif task_id in {"calendar/060", "calendar/064", "calendar/069"}:
        person = {"calendar/060": "sofia.santos@atlas.com", "calendar/064": "amir.ali@atlas.com", "calendar/069": "carlos.rodriguez@atlas.com"}[task_id]
        days = {"calendar/060": 3, "calendar/064": 4, "calendar/069": 7}[task_id]
        cutoff = (dt.date(2023, 11, 30) - dt.timedelta(days=days)).isoformat()
        has_met = any(
            _email(row.get("participant_email")) == person
            and cutoff <= _text(row.get("event_start"))[:10] <= "2023-11-30"
            for row in _rows(state, "calendar_events").values()
        )
        if not has_met:
            slot = _first_free_slot(state, dt.date(2023, 12, 1), 30)
            if slot is None:
                return None
            new_events.append(
                {
                    "duration": "30",
                    "event_name": "catch-up",
                    "event_start": slot,
                    "participant_email": person,
                }
            )
    elif task_id == "calendar/071":
        deletions["calendar_events"] = [
            event_id
            for event_id, row in _rows(state, "calendar_events").items()
            if row.get("event_start").startswith("2023-12-01")
            and _parse_datetime(row.get("event_start")) is not None
            and _parse_datetime(row.get("event_start")).time() < dt.time(12, 0)
        ]
    elif task_id == "calendar/078":
        deletions["calendar_events"] = [
            event_id
            for event_id, row in _rows(state, "calendar_events").items()
            if row.get("event_start").startswith("2023-12-05")
            and _parse_datetime(row.get("event_start")) is not None
            and _parse_datetime(row.get("event_start")).time() >= dt.time(15, 0)
        ]
    elif task_id == "calendar/093":
        deletions["calendar_events"] = [
            event_id
            for event_id, row in _rows(state, "calendar_events").items()
            if "health & wellness expo" in _lower(row.get("event_name"))
            and _text(row.get("event_start")) > "2023-11-30 00:00:00"
        ]
    elif task_id in {"customer_relationship_manager/004", "customer_relationship_manager/008"}:
        name = "quinn harris" if task_id.endswith("004") else "jordan jones"
        matches = [customer_id for customer_id, row in _rows(state, "crm_data").items() if _lower(row.get("customer_name")) == name]
        if len(matches) != 1:
            return None
        crm_updates[matches[0]] = {"status": "Won"}
    elif task_id == "customer_relationship_manager/009":
        matches = [customer_id for customer_id, row in _rows(state, "crm_data").items() if _lower(row.get("customer_name")) == "jamie davis"]
        if len(matches) != 1:
            return None
        crm_updates[matches[0]] = {"status": "Lead"}
    elif task_id == "customer_relationship_manager/019":
        matches = [customer_id for customer_id, row in _rows(state, "crm_data").items() if _lower(row.get("customer_name")) == "jaden white"]
        if len(matches) != 1:
            return None
        deletions["crm_data"] = matches
    elif task_id == "customer_relationship_manager/039":
        matches = [customer_id for customer_id, row in _rows(state, "crm_data").items() if _lower(row.get("customer_name")) == "jamie martin"]
        if len(matches) != 1:
            return None
        crm_updates[matches[0]] = {"assigned_to_email": "sofia.santos@atlas.com"}
    elif task_id == "customer_relationship_manager/042":
        matches = _crm_matches(state, "nadia.moreau@atlas.com", {"lead"}, {"training"})
        crm_updates.update({customer_id: {"assigned_to_email": "lena.schmidt@atlas.com"} for customer_id in matches})
    elif task_id == "customer_relationship_manager/047":
        matches = _crm_matches(state, "lena.schmidt@atlas.com", {"lead"}, {"services"})
        crm_updates.update({customer_id: {"assigned_to_email": "sofia.santos@atlas.com"} for customer_id in matches})
    elif task_id == "customer_relationship_manager/052":
        matches = _crm_matches(state, "nadia.moreau@atlas.com", {"qualified", "proposal"}, {"consulting"})
        crm_updates.update({customer_id: {"assigned_to_email": "raj.patel@atlas.com"} for customer_id in matches})
    elif task_id == "customer_relationship_manager/063":
        deletions["crm_data"] = _crm_matches(state, "lena.schmidt@atlas.com", {"qualified"}, {"hardware"})
    elif task_id in {"customer_relationship_manager/071", "customer_relationship_manager/077"}:
        matches = [
            customer_id
            for customer_id, row in _rows(state, "crm_data").items()
            if _lower(row.get("status")) == "proposal"
            and _lower(row.get("product_interest")) == "software"
            and _text(row.get("last_contact_date")) <= "2023-10-19"
        ]
        crm_updates.update({customer_id: {"status": "Lost"} for customer_id in matches})
    elif task_id == "customer_relationship_manager/078":
        matches = [
            customer_id
            for customer_id, row in _rows(state, "crm_data").items()
            if _lower(row.get("status")) == "proposal"
            and _lower(row.get("product_interest")) == "hardware"
            and _text(row.get("last_contact_date")) <= "2023-10-25"
        ]
        crm_updates.update({customer_id: {"status": "Lost"} for customer_id in matches})
    elif task_id == "multi_domain/020":
        matches = [
            (email_id, row)
            for email_id, row in _rows(state, "emails").items()
            if _text(row.get("sent_datetime")).startswith("2023-10-19")
            and _lower(row.get("subject")) == "update on supply chain enhancement workshop"
        ]
        if len(matches) != 1:
            return None
        sender = _email(matches[0][1].get("sender/recipient"))
        new_events.append(
            {
                "duration": "90",
                "event_name": "Update on Supply Chain Enhancement Workshop",
                "event_start": "2023-12-11 12:00:00",
                "participant_email": sender,
            }
        )
    elif task_id == "multi_domain/044":
        has_email = any(
            _email(row.get("sender/recipient")) == "yuki.tanaka@atlas.com"
            and "2023-11-28" <= _text(row.get("sent_datetime"))[:10] <= "2023-11-30"
            for row in _rows(state, "emails").values()
        )
        if not has_email:
            new_events.append(
                {
                    "duration": "30",
                    "event_name": "Catch up with yuki",
                    "event_start": "2023-12-01 15:30:00",
                    "participant_email": "yuki.tanaka@atlas.com",
                }
            )
    elif task_id == "multi_domain/056":
        matches = [
            row
            for row in _rows(state, "calendar_events").values()
            if _email(row.get("participant_email")) == "yuki.tanaka@atlas.com"
            and _parse_datetime(row.get("event_start")) is not None
            and _parse_datetime(row.get("event_start")) < dt.datetime(2023, 11, 30)
        ]
        if not matches:
            return None
        latest = max(_parse_datetime(row.get("event_start")) for row in matches)
        if (dt.datetime(2023, 11, 30) - latest).days > 10:
            new_emails = [
                {
                    "recipient": "yuki.tanaka@atlas.com",
                    "subject": " Catch up soon?\n",
                    "bodies": (" We haven't caught up in a while - can you send some availability over next week?\n",),
                }
            ]
    elif task_id in {"multi_domain/084", "multi_domain/089"}:
        person = "olga.petrova@atlas.com" if task_id == "multi_domain/084" else "carlos.rodriguez@atlas.com"
        overdue = [
            row
            for row in _rows(state, "project_tasks").values()
            if _email(row.get("assigned_to_email")) == person
            and _text(row.get("due_date")) < "2023-11-30"
            and _lower(row.get("list_name")) != "completed"
        ]
        if overdue:
            slot = _first_free_slot(state, dt.date(2023, 12, 1), 30)
            if slot is None:
                return None
            new_events.append(
                {
                    "duration": "30",
                    "event_name": "Catch up on overdue tasks",
                    "event_start": slot,
                    "participant_email": person,
                }
            )
    elif task_id in {"multi_domain/109", "multi_domain/120", "multi_domain/121"}:
        if task_id == "multi_domain/109":
            new_events.append(
                {
                    "duration": "30",
                    "event_name": "Discuss engaged users",
                    "event_start": "2023-12-01 13:00:00",
                    "participant_email": "nadia.moreau@atlas.com",
                }
            )
        else:
            new_tasks.append(
                {
                    "assigned_to_email": "nia.johnson@atlas.com",
                    "board": "Front end",
                    "due_date": "2023-12-08",
                    "list_name": "Backlog",
                    "task_name": "Improve average session duration",
                }
            )
    elif task_id == "multi_domain/201":
        new_events.append(
            {
                "duration": "30",
                "event_name": "Discuss total visits",
                "event_start": "2023-12-01 13:00:00",
                "participant_email": "kofi.mensah@atlas.com",
            }
        )
        new_tasks.append(
            {
                "assigned_to_email": "kofi.mensah@atlas.com",
                "board": "Front end",
                "due_date": "2023-12-08",
                "list_name": "Backlog",
                "task_name": "Improve total visits",
            }
        )
    elif task_id == "project_management/012":
        new_tasks.append(
            {
                "assigned_to_email": "jinsoo.kim@atlas.com",
                "board": "Front end",
                "due_date": "2023-12-04",
                "list_name": "Backlog",
                "task_name": "Create wireframe for dashboard",
            }
        )
    elif task_id == "project_management/019":
        new_tasks.append(
            {
                "assigned_to_email": "yuki.tanaka@atlas.com",
                "board": "Front end",
                "due_date": "2023-12-06",
                "list_name": "Backlog",
                "task_name": " Fix bug in user authentication module\n",
            }
        )
    elif task_id in {"project_management/033", "project_management/034", "project_management/035"}:
        person = {"project_management/033": "fatima.khan@atlas.com", "project_management/034": "luis.ortiz@atlas.com", "project_management/035": "fatima.khan@atlas.com"}[task_id]
        matches = [
            task_key
            for task_key, row in _rows(state, "project_tasks").items()
            if _email(row.get("assigned_to_email")) == person
            and _lower(row.get("list_name")) == "in review"
        ]
        task_updates.update({task_key: {"list_name": "Completed"} for task_key in matches})
    elif task_id in {"project_management/045", "project_management/048"}:
        source = "santiago.martinez@atlas.com" if task_id.endswith("045") else "chenwei.zhang@atlas.com"
        target = "leila.azizi@atlas.com" if task_id.endswith("045") else "yuki.tanaka@atlas.com"
        matches = [
            task_key
            for task_key, row in _rows(state, "project_tasks").items()
            if _email(row.get("assigned_to_email")) == source
            and _lower(row.get("list_name")) == "in progress"
        ]
        task_updates.update({task_key: {"assigned_to_email": target} for task_key in matches})
    elif task_id in {"project_management/054", "project_management/058"}:
        source = "jinsoo.kim@atlas.com" if task_id.endswith("054") else "santiago.martinez@atlas.com"
        matches = [
            task_key
            for task_key, row in _rows(state, "project_tasks").items()
            if _email(row.get("assigned_to_email")) == source
            and _lower(row.get("list_name")) == "in progress"
        ]
        task_updates.update({task_key: {"list_name": "Backlog"} for task_key in matches})
    elif task_id in {"project_management/072", "project_management/073", "project_management/078"}:
        source = {"project_management/072": "nia.johnson@atlas.com", "project_management/073": "anaya.patel@atlas.com", "project_management/078": "fatima.khan@atlas.com"}[task_id]
        target = {"project_management/072": "olga.petrova@atlas.com", "project_management/073": "nia.johnson@atlas.com", "project_management/078": "kofi.mensah@atlas.com"}[task_id]
        matches = [
            (task_key, row)
            for task_key, row in _rows(state, "project_tasks").items()
            if _email(row.get("assigned_to_email")) == source
            and _lower(row.get("list_name")) != "completed"
        ]
        if not matches:
            return None
        selected = min(matches, key=lambda item: (_text(item[1].get("due_date")), _board_rank(item[1].get("board")), str(item[0])))[0]
        task_updates[selected] = {"assigned_to_email": target}
    else:
        return None

    seed_updates = {
        "calendar_events": calendar_updates,
        "crm_data": crm_updates,
        "project_tasks": task_updates,
    }
    return (seed_updates, new_events, new_tasks, deletions, expected_email_specs)


def _board_rank(value: Any) -> int:
    return {"Back end": 0, "Front end": 1, "Design": 2}.get(_text(value), 3)


def _apply_seed_changes(
    state: dict,
    updates: dict[str, dict[str, dict[str, Any]]],
    deletions: dict[str, list[str]],
) -> dict:
    expected = copy.deepcopy(state)
    for database, row_ids in deletions.items():
        for row_id in row_ids:
            expected[database]["seed"].pop(str(row_id), None)
    for database, database_updates in updates.items():
        for row_id, changes in database_updates.items():
            row = expected[database]["seed"].get(str(row_id))
            if _is_dict(row):
                row.update(changes)
    return expected


def _new_event_key(row: Any) -> tuple | None:
    if not _is_dict(row):
        return None
    required = {"duration", "event_name", "event_start", "participant_email"}
    if set(row) != required:
        return None
    canonical = _canonical_event_row(row)
    if canonical is None:
        return None
    return (
        _text(canonical.get("duration")),
        _text(canonical.get("event_name")).strip(),
        _text(canonical.get("event_start")),
        _email(canonical.get("participant_email")),
    )


def _new_task_key(row: Any) -> tuple | None:
    if not _is_dict(row):
        return None
    required = {"assigned_to_email", "board", "due_date", "list_name", "task_name"}
    if set(row) != required:
        return None
    canonical = _canonical_task_row(row)
    if canonical is None:
        return None
    return (
        _email(canonical.get("assigned_to_email")),
        _text(canonical.get("board")),
        _text(canonical.get("due_date")),
        _text(canonical.get("list_name")),
        _text(canonical.get("task_name")).strip(),
    )


def _new_email_matches(row: Any, specs: list[dict]) -> int | None:
    if not _is_dict(row):
        return None
    recipient = _email(row.get("sender/recipient"))
    subject = _text(row.get("subject"))
    body = _canonical_email_body(row.get("body"))
    for index, spec in enumerate(specs):
        if recipient != spec["recipient"] or subject != spec["subject"]:
            continue
        if body in spec["bodies"]:
            return index
    return None


def _compare_new_rows(state: dict, expected_email_specs: list[dict], new_events: list[dict], new_tasks: list[dict]) -> bool:
    actual_emails = _new_rows(state, "emails")
    if len(actual_emails) != len(expected_email_specs):
        return False
    remaining = list(range(len(expected_email_specs)))
    for row in actual_emails:
        match = _new_email_matches(row, expected_email_specs)
        if match is None or match not in remaining:
            return False
        remaining.remove(match)

    actual_events = [_new_event_key(row) for row in _new_rows(state, "calendar_events")]
    expected_events = [_new_event_key(row) for row in new_events]
    if Counter(key for key in actual_events if key is not None) != Counter(expected_events) or any(key is None for key in actual_events):
        return False

    actual_tasks = [_new_task_key(row) for row in _new_rows(state, "project_tasks")]
    expected_tasks = [_new_task_key(row) for row in new_tasks]
    if Counter(key for key in actual_tasks if key is not None) != Counter(expected_tasks) or any(key is None for key in actual_tasks):
        return False
    return True


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return "PASS" or "FAIL" for one completed episode."""
    try:
        if not isinstance(task_id, str) or not _valid_state(pre) or not _valid_state(post):
            return _fail()
        if not isinstance(trace, list):
            return _fail()
        plan = _expected_plan(task_id, pre)
        if plan is None:
            return _fail()
        updates, new_events, new_tasks, deletions, email_specs = plan
        expected = _apply_seed_changes(pre, updates, deletions)

        for database in ("calendar_events", "crm_data", "emails", "project_tasks"):
            expected_database = _normalize_seed(database, expected)
            actual_database = _normalize_seed(database, post)
            if expected_database is None or actual_database is None:
                return _fail()
            if expected_database.get("columns") != actual_database.get("columns"):
                return _fail()
            if expected_database.get("seed") != actual_database.get("seed"):
                return _fail()

        for database in ("analytics_data", "plots_data", "directory_emails"):
            if pre.get(database) != post.get(database):
                return _fail()

        if not _compare_new_rows(post, email_specs, new_events, new_tasks):
            return _fail()
        return "PASS"
    except Exception:
        return _fail()
