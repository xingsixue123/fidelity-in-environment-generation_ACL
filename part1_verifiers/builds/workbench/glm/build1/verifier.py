from __future__ import annotations

import ast
import datetime as dt
import json
import re
from collections import Counter
from typing import Any


CURRENT_DATE = dt.date(2023, 11, 30)
CURRENT_DATETIME = dt.datetime(2023, 11, 30, 0, 0, 0)
WORK_START = dt.datetime.combine(CURRENT_DATE + dt.timedelta(days=1), dt.time(9, 0))
WORK_END = dt.datetime.combine(CURRENT_DATE + dt.timedelta(days=1), dt.time(18, 0))

MUTABLE_TABLES = {
    "calendar_events": "event_id",
    "crm_data": "customer_id",
    "emails": "email_id",
    "project_tasks": "task_id",
}


def _text(value: Any) -> str:
    if value is None:
        return ""
    return str(value)


def _norm(value: Any) -> str:
    return re.sub(r"\s+", " ", _text(value)).strip().casefold()


def _same(value: Any, expected: Any) -> bool:
    return _norm(value) == _norm(expected)


def _contains(value: Any, expected: str) -> bool:
    return _norm(expected) in _norm(value)


def _dt(value: Any) -> dt.datetime | None:
    value = _text(value).strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
        try:
            return dt.datetime.strptime(value, fmt)
        except ValueError:
            pass
    return None


def _date(value: Any) -> dt.date | None:
    try:
        return dt.date.fromisoformat(_text(value)[:10])
    except (TypeError, ValueError):
        return None


def _num(value: Any) -> float | int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return value
    try:
        return float(_text(value).strip())
    except (TypeError, ValueError):
        return None


def _mapping(value: Any) -> dict[Any, Any] | None:
    if isinstance(value, dict):
        return value
    if not isinstance(value, str):
        return None
    stripped = value.strip()
    if not stripped:
        return None
    for parser in (json.loads, ast.literal_eval):
        try:
            parsed = parser(stripped)
            if isinstance(parsed, dict):
                return parsed
        except (ValueError, TypeError, SyntaxError):
            pass
    return None


def _numbers(value: Any) -> list[float | int]:
    mapping = _mapping(value)
    if mapping is not None:
        values: list[Any] = list(mapping.values())
    else:
        number = _num(value)
        values = [number] if number is not None else []
    return [item for item in (_num(value) for value in values) if item is not None]


def _valid_trace(trace: Any) -> bool:
    if not isinstance(trace, list):
        return False
    for call in trace:
        if not isinstance(call, dict) or not isinstance(call.get("tool"), str):
            return False
        if not isinstance(call.get("args"), dict):
            return False
        if "ok" not in call:
            return False
    return True


def _records(state: dict[str, Any], table: str) -> dict[str, dict[str, Any]] | None:
    section = state.get(table)
    if not isinstance(section, dict):
        return None
    result: dict[str, dict[str, Any]] = {}
    seed = section.get("seed")
    if isinstance(seed, dict):
        for record_id, record in seed.items():
            if not isinstance(record, dict):
                return None
            result[_text(record_id)] = record
    elif seed is not None:
        return None
    new = section.get("new")
    if isinstance(new, list):
        for record in new:
            if not isinstance(record, dict):
                return None
            record_id = record.get(MUTABLE_TABLES[table])
            if record_id is None:
                return None
            result[_text(record_id)] = record
    elif isinstance(new, dict):
        for record_id, record in new.items():
            if not isinstance(record, dict):
                return None
            result[_text(record_id)] = record
    elif new is not None:
        return None
    return result


def _known_emails(state: dict[str, Any]) -> dict[str, str]:
    known: dict[str, str] = {}
    for table in MUTABLE_TABLES:
        records = _records(state, table)
        if records is None:
            continue
        for record in records.values():
            for value in record.values():
                value = _text(value).strip().casefold()
                if "@" in value and " " not in value and value.endswith("@atlas.com"):
                    local = value.split("@", 1)[0]
                    if "." in local and len(local.split(".", 1)[0]) > 1:
                        known.setdefault(local.split(".", 1)[0], value)
    return known


def _email_for(name: str, state: dict[str, Any]) -> str | None:
    local = _norm(name).replace(" ", ".")
    first = local.split(".", 1)[0]
    known = _known_emails(state)
    return known.get(local) or known.get(first)


def _called(trace: list[dict[str, Any]], tool: str) -> bool:
    return any(call.get("tool") == tool and call.get("ok") is True for call in trace)


def _successful_calls(trace: list[dict[str, Any]], tool: str) -> list[dict[str, Any]]:
    return [call for call in trace if call.get("tool") == tool and call.get("ok") is True]


def _analytics_condition(
    trace: list[dict[str, Any]], tool: str, comparison: str, threshold: float, start: dt.date
) -> bool | None:
    full_range_seen = False
    found = False
    for call in _successful_calls(trace, tool):
        args = call.get("args", {})
        call_start = _date(args.get("time_min"))
        call_end = _date(args.get("time_max"))
        if call_start is not None and call_end is not None:
            if call_start <= start and call_end >= CURRENT_DATE:
                full_range_seen = True
        mapping = _mapping(call.get("result"))
        if mapping is None:
            if call_start is not None and call_end is not None and start <= call_start and call_end <= CURRENT_DATE:
                for value in _numbers(call.get("result")):
                    if (comparison == "<" and value < threshold) or (comparison == ">" and value > threshold):
                        found = True
            continue
        for key, value in mapping.items():
            key_date = _date(key)
            if key_date is not None and (key_date < start or key_date > CURRENT_DATE):
                continue
            for number in _numbers(value):
                if (comparison == "<" and number < threshold) or (comparison == ">" and number > threshold):
                    found = True
    if found:
        return True
    return False if full_range_seen else None


def _first_free_slot(pre: dict[str, Any], duration_minutes: int = 30) -> dt.datetime | None:
    events = _records(pre, "calendar_events")
    if events is None:
        return None
    busy: list[tuple[dt.datetime, dt.datetime]] = []
    for event in events.values():
        start = _dt(event.get("event_start"))
        duration = _num(event.get("duration"))
        if start is None or duration is None:
            continue
        busy.append((start, start + dt.timedelta(minutes=float(duration))))
    candidate = WORK_START
    while candidate + dt.timedelta(minutes=duration_minutes) <= WORK_END:
        candidate_end = candidate + dt.timedelta(minutes=duration_minutes)
        if not any(start < candidate_end and candidate < end for start, end in busy):
            return candidate
        candidate += dt.timedelta(minutes=1)
    return None


def _calendar_create_plan(
    pre: dict[str, Any],
    event_name: str,
    participant_name: str,
    start: dt.datetime,
    duration: int,
) -> dict[str, Any] | None:
    participant_email = _email_for(participant_name, pre)
    if participant_email is None:
        return None
    return {
        "creates": [
            {
                "event_name": event_name,
                "participant_email": participant_email,
                "event_start": start.strftime("%Y-%m-%d %H:%M:%S"),
                "duration": str(duration),
            }
        ]
    }


def _email_ids(
    pre: dict[str, Any],
    sender_prefix: str | None = None,
    subject: str | None = None,
    date_min: dt.date | None = None,
    date_max: dt.date | None = None,
) -> set[str]:
    emails = _records(pre, "emails") or {}
    selected: set[str] = set()
    for email_id, email in emails.items():
        if email.get("inbox/outbox") != "inbox":
            continue
        if sender_prefix and not _norm(email.get("sender/recipient")).startswith(_norm(sender_prefix)):
            continue
        if subject and not _contains(email.get("subject"), subject):
            continue
        sent_date = _date(email.get("sent_datetime"))
        if sent_date is None:
            continue
        if date_min and sent_date < date_min:
            continue
        if date_max and sent_date > date_max:
            continue
        selected.add(email_id)
    return selected


def _latest_email(
    pre: dict[str, Any],
    sender_prefix: str | None = None,
    subject: str | None = None,
    date_min: dt.date | None = None,
    date_max: dt.date | None = None,
) -> str | None:
    emails = _records(pre, "emails") or {}
    candidates = _email_ids(pre, sender_prefix, subject, date_min, date_max)
    if not candidates:
        return None
    return max(candidates, key=lambda email_id: _text(emails[email_id].get("sent_datetime")))


def _crm_ids(
    pre: dict[str, Any],
    assigned_name: str | None = None,
    status: str | tuple[str, ...] | None = None,
    product: str | None = None,
    last_contact_max: dt.date | None = None,
    customer_name: str | None = None,
) -> set[str]:
    customers = _records(pre, "crm_data") or {}
    assigned_email = _email_for(assigned_name, pre) if assigned_name else None
    selected: set[str] = set()
    for customer_id, customer in customers.items():
        if assigned_email and not _same(customer.get("assigned_to_email"), assigned_email):
            continue
        if customer_name and not _same(customer.get("customer_name"), customer_name):
            continue
        if isinstance(status, str):
            if not _same(customer.get("status"), status):
                continue
        elif status is not None and not any(_same(customer.get("status"), item) for item in status):
            continue
        if product and not _same(customer.get("product_interest"), product):
            continue
        contact_date = _date(customer.get("last_contact_date"))
        if last_contact_max and (contact_date is None or contact_date > last_contact_max):
            continue
        selected.add(customer_id)
    return selected


def _pm_ids(
    pre: dict[str, Any],
    assigned_name: str | None = None,
    list_name: str | None = None,
    board: str | None = None,
) -> set[str]:
    tasks = _records(pre, "project_tasks") or {}
    assigned_email = _email_for(assigned_name, pre) if assigned_name else None
    return {
        task_id
        for task_id, task in tasks.items()
        if (assigned_email is None or _same(task.get("assigned_to_email"), assigned_email))
        and (list_name is None or _same(task.get("list_name"), list_name))
        and (board is None or _same(task.get("board"), board))
    }


def _most_urgent_task(pre: dict[str, Any], assigned_name: str) -> str | None:
    tasks = _records(pre, "project_tasks")
    if tasks is None:
        return None
    assigned_email = _email_for(assigned_name, pre)
    candidates = [
        (task.get("due_date"), task_id)
        for task_id, task in tasks.items()
        if assigned_email and _same(task.get("assigned_to_email"), assigned_email)
    ]
    if not candidates:
        return None
    return min(candidates, key=lambda item: (_text(item[0]), item[1]))[1]


def _calendar_plan(task_id: str, pre: dict[str, Any]) -> dict[str, Any] | None:
    events = _records(pre, "calendar_events")
    if events is None:
        return None

    def event_on(date_text: str, name_contains: str | None = None, participant: str | None = None):
        participant_email = _email_for(participant, pre) if participant else None
        matching = []
        for event_id, event in events.items():
            if not _text(event.get("event_start")).startswith(date_text):
                continue
            if name_contains and not _contains(event.get("event_name"), name_contains):
                continue
            if participant_email and not _same(event.get("participant_email"), participant_email):
                continue
            matching.append((_text(event.get("event_start")), event_id))
        return None if not matching else min(matching)[1]

    def last_event_on(date_text: str) -> str | None:
        matching = [
            (_text(event.get("event_start")), event_id)
            for event_id, event in events.items()
            if _text(event.get("event_start")).startswith(date_text)
        ]
        return None if not matching else max(matching)[1]

    removed: set[str] = set()
    updates: dict[str, dict[str, str]] = {}
    creates: list[dict[str, str]] = []

    if task_id == "calendar/001":
        event_id = event_on("2023-12-13")
        if event_id:
            removed.add(event_id)
    elif task_id == "calendar/016":
        event_id = last_event_on("2023-12-08")
        if event_id:
            updates[event_id] = {"event_name": "feedback discussion"}
    elif task_id == "calendar/021":
        event_id = event_on("2023-12-04", participant="yuki")
        if event_id:
            start = _dt(events[event_id].get("event_start"))
            if start:
                updates[event_id] = {
                    "event_start": (start + dt.timedelta(hours=1, minutes=30)).strftime(
                        "%Y-%m-%d %H:%M:%S"
                    )
                }
    elif task_id == "calendar/030":
        event_id = event_on("2023-12-01", name_contains="Year-End Performance Assessment")
        if event_id:
            removed.add(event_id)
    elif task_id == "calendar/038":
        event_id = event_on("2023-12-07", name_contains="Quarterly Sales Review")
        if event_id:
            removed.add(event_id)
    elif task_id == "calendar/039":
        event_id = event_on("2023-12-18", name_contains="team evaluation")
        if event_id:
            removed.add(event_id)
    elif task_id == "calendar/060":
        if not any(
            _same(event.get("participant_email"), _email_for("sofia", pre) or "")
            and _date(event.get("event_start")) is not None
            and _date(event.get("event_start")) >= CURRENT_DATE - dt.timedelta(days=3)
            and _date(event.get("event_start")) < CURRENT_DATE
            for event in events.values()
        ):
            slot = _first_free_slot(pre)
            if slot is None:
                return None
            create = _calendar_create_plan(pre, "catch up", "sofia", slot, 30)
            if create is None:
                return None
            creates = create["creates"]
    elif task_id in {"calendar/064", "calendar/069"}:
        person = "amir" if task_id.endswith("064") else "carlos"
        days = 4 if person == "amir" else 7
        person_email = _email_for(person, pre)
        if not any(
            _same(event.get("participant_email"), person_email or "")
            and _date(event.get("event_start")) is not None
            and _date(event.get("event_start")) >= CURRENT_DATE - dt.timedelta(days=days)
            and _date(event.get("event_start")) < CURRENT_DATE
            for event in events.values()
        ):
            slot = _first_free_slot(pre)
            if slot is None:
                return None
            create = _calendar_create_plan(pre, "catch-up", person, slot, 30)
            if create is None:
                return None
            creates = create["creates"]
    elif task_id == "calendar/071":
        removed = {
            event_id
            for event_id, event in events.items()
            if _text(event.get("event_start")).startswith("2023-12-01")
            and _dt(event.get("event_start")) is not None
            and _dt(event.get("event_start")).time() < dt.time(12, 0)
        }
    elif task_id == "calendar/078":
        removed = {
            event_id
            for event_id, event in events.items()
            if _text(event.get("event_start")).startswith("2023-12-05")
            and _dt(event.get("event_start")) is not None
            and _dt(event.get("event_start")).time() >= dt.time(15, 0)
        }
    elif task_id == "calendar/093":
        removed = {
            event_id
            for event_id, event in events.items()
            if _contains(event.get("event_name"), "Health & Wellness Expo")
            and _dt(event.get("event_start")) is not None
            and _dt(event.get("event_start")) > CURRENT_DATETIME
        }
    else:
        return None

    return {"removed": removed, "updates": updates, "creates": creates}


def _email_plan(
    task_id: str, pre: dict[str, Any], trace: list[dict[str, Any]]
) -> dict[str, Any] | None:
    removed: set[str] = set()
    sends: list[dict[str, str]] = []
    forwards: list[tuple[str, str]] = []
    replies: list[dict[str, str]] = []
    outbox_kind = "none"

    if task_id == "email/014":
        removed = _email_ids(pre, "nia", date_min=CURRENT_DATE - dt.timedelta(days=4))
    elif task_id == "email/017":
        removed = _email_ids(pre, "nadia", date_min=CURRENT_DATE - dt.timedelta(days=4))
    elif task_id == "email/028":
        recipient = _email_for("dmitri", pre)
        if recipient:
            sends.append(
                {
                    "recipient": recipient,
                    "subject": "Update on Product Launch Analysis",
                    "body": "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam",
                }
            )
            outbox_kind = "exact"
    elif task_id == "email/037":
        email_id = _latest_email(pre, "raj", "Update on IT Systems Update Briefing")
        recipient = _email_for("raj", pre)
        if email_id and recipient:
            replies.append({"email_id": email_id, "recipient": recipient, "body": "Thanks for the update - I will get back to you tomorrow."})
            outbox_kind = "reply"
    elif task_id == "email/049":
        email_ids = _email_ids(
            pre,
            "nia",
            "Update on introductory call",
            date_min=dt.date(2023, 11, 20),
            date_max=dt.date(2023, 11, 26),
        )
        recipient = _email_for("carlos", pre)
        if email_ids and recipient:
            for email_id in email_ids:
                forwards.append((email_id, recipient))
            outbox_kind = "forward"
    elif task_id in {"email/054", "email/056"}:
        subject = (
            "Task Update on Add animation to form submission button"
            if task_id.endswith("054")
            else "Task Update on Design logo for blog"
        )
        email_id = _latest_email(pre, subject=subject)
        recipient = _email_for("raj" if task_id.endswith("054") else "yuki", pre)
        if email_id and recipient:
            forwards.append((email_id, recipient))
            outbox_kind = "forward"
    elif task_id == "email/068":
        email_id = _latest_email(pre, "akira")
        recipient = _email_for("anaya", pre)
        if email_id and recipient:
            forwards.append((email_id, recipient))
            outbox_kind = "forward"
    elif task_id == "email/069":
        email_id = _latest_email(pre, "olga")
        recipient = _email_for("raj", pre)
        if email_id and recipient:
            forwards.append((email_id, recipient))
            outbox_kind = "forward"
    elif task_id == "email/072":
        email_id = _latest_email(pre, subject="Update on IT Systems Update Briefing")
        if email_id:
            for person in ("dmitri", "yuki"):
                recipient = _email_for(person, pre)
                if recipient:
                    forwards.append((email_id, recipient))
            outbox_kind = "forward"
    elif task_id == "email/082":
        email_id = _latest_email(pre, "chenwei")
        recipient = _email_for("chenwei", pre)
        if email_id and recipient:
            replies.append({"email_id": email_id, "recipient": recipient, "body": "Got it, thank you!"})
            outbox_kind = "reply"
    elif task_id == "email/086":
        email_id = _latest_email(pre, "amir")
        recipient = _email_for("amir", pre)
        if email_id and recipient:
            replies.append({"email_id": email_id, "recipient": recipient, "body": "Got it, thank you!"})
            outbox_kind = "reply"
    else:
        return None

    return {
        "removed": removed,
        "sends": sends,
        "forwards": forwards,
        "replies": replies,
        "outbox_kind": outbox_kind,
    }


def _crm_plan(task_id: str, pre: dict[str, Any]) -> dict[str, Any] | None:
    updates: dict[str, dict[str, str]] = {}
    removed: set[str] = set()
    if task_id == "customer_relationship_manager/004":
        for customer_id in _crm_ids(pre, customer_name="Quinn Harris"):
            updates[customer_id] = {"status": "Won"}
    elif task_id == "customer_relationship_manager/008":
        for customer_id in _crm_ids(pre, customer_name="Jordan Jones"):
            updates[customer_id] = {"status": "Won"}
    elif task_id == "customer_relationship_manager/009":
        for customer_id in _crm_ids(pre, customer_name="Jamie Davis"):
            updates[customer_id] = {"status": "Lead"}
    elif task_id == "customer_relationship_manager/019":
        removed = _crm_ids(pre, customer_name="Jaden White")
    elif task_id == "customer_relationship_manager/039":
        assigned_email = _email_for("Sofia", pre)
        for customer_id in _crm_ids(pre, customer_name="Jamie Martin"):
            if assigned_email:
                updates[customer_id] = {"assigned_to_email": assigned_email}
    elif task_id == "customer_relationship_manager/042":
        assigned_email = _email_for("Lena", pre)
        for customer_id in _crm_ids(pre, "Nadia", "Lead", "Training"):
            if assigned_email:
                updates[customer_id] = {"assigned_to_email": assigned_email}
    elif task_id == "customer_relationship_manager/047":
        assigned_email = _email_for("Sofia", pre)
        for customer_id in _crm_ids(pre, "Lena", "Lead", "Services"):
            if assigned_email:
                updates[customer_id] = {"assigned_to_email": assigned_email}
    elif task_id == "customer_relationship_manager/052":
        assigned_email = _email_for("Raj", pre)
        for customer_id in _crm_ids(pre, "Nadia", ("Qualified", "Proposal"), "Consulting"):
            if assigned_email:
                updates[customer_id] = {"assigned_to_email": assigned_email}
    elif task_id == "customer_relationship_manager/063":
        pass
    elif task_id in {"customer_relationship_manager/071", "customer_relationship_manager/077"}:
        pass
    elif task_id == "customer_relationship_manager/078":
        for customer_id in _crm_ids(
            pre, status="Proposal", product="Hardware", last_contact_max=CURRENT_DATE - dt.timedelta(days=35)
        ):
            updates[customer_id] = {"status": "Lost"}
    else:
        return None
    return {"updates": updates, "removed": removed}


def _pm_plan(task_id: str, pre: dict[str, Any]) -> dict[str, Any] | None:
    updates: dict[str, dict[str, str]] = {}
    creates: list[dict[str, str]] = []
    if task_id in {"project_management/012", "project_management/019"}:
        person = "jinsoo" if task_id.endswith("012") else "yuki"
        due_date = "2023-12-04" if task_id.endswith("012") else "2023-12-06"
        task_name = (
            "Create wireframe for dashboard"
            if task_id.endswith("012")
            else "Fix bug in user authentication module"
        )
        assigned_email = _email_for(person, pre)
        if assigned_email is None:
            return None
        creates.append(
            {
                "task_name": task_name,
                "assigned_to_email": assigned_email,
                "list_name": "Backlog",
                "due_date": due_date,
                "board": "Front end",
            }
        )
    elif task_id in {"project_management/033", "project_management/034", "project_management/035"}:
        person = "fatima" if task_id.endswith("033") else ("luis" if task_id.endswith("034") else "fatima")
        for task_id_value in _pm_ids(pre, person, "In Review"):
            updates[task_id_value] = {"list_name": "Completed"}
    elif task_id in {"project_management/045", "project_management/048"}:
        source = "santiago" if task_id.endswith("045") else "chenwei"
        target = "leila" if task_id.endswith("045") else "yuki"
        assigned_email = _email_for(target, pre)
        if assigned_email is None:
            return None
        for task_id_value in _pm_ids(pre, source, "In Progress"):
            updates[task_id_value] = {"assigned_to_email": assigned_email}
    elif task_id in {"project_management/054", "project_management/058"}:
        person = "jinsoo" if task_id.endswith("054") else "santiago"
        for task_id_value in _pm_ids(pre, person, "In Progress"):
            updates[task_id_value] = {"list_name": "Backlog"}
    elif task_id in {"project_management/072", "project_management/073", "project_management/078"}:
        source = {"072": "nia", "073": "anaya", "078": "fatima"}[task_id[-3:]]
        target = {"072": "olga", "073": "nia", "078": "kofi"}[task_id[-3:]]
        assigned_email = _email_for(target, pre)
        task_id_value = _most_urgent_task(pre, source)
        if task_id_value and assigned_email:
            updates[task_id_value] = {"assigned_to_email": assigned_email}
    else:
        return None
    return {"updates": updates, "creates": creates}


def _multi_plan(
    task_id: str, pre: dict[str, Any], trace: list[dict[str, Any]]
) -> dict[str, Any] | None:
    calendar: dict[str, Any] = {"removed": set(), "updates": {}, "creates": []}
    email: dict[str, Any] = {
        "removed": set(),
        "sends": [],
        "forwards": [],
        "replies": [],
        "outbox_kind": "none",
    }
    crm: dict[str, Any] = {"updates": {}, "removed": set()}
    pm: dict[str, Any] = {"updates": {}, "creates": []}

    if task_id == "multi_domain/020":
        email_id = _latest_email(
            pre,
            subject="Update on Supply Chain Enhancement Workshop",
            date_min=dt.date(2023, 10, 19),
            date_max=dt.date(2023, 10, 19),
        )
        sender_email = (_records(pre, "emails") or {}).get(email_id or "", {}).get("sender/recipient")
        slot = dt.datetime(2023, 12, 11, 12, 0)
        if sender_email is None:
            return None
        calendar["creates"] = [
            {
                "event_name": "Update on Supply Chain Enhancement Workshop",
                "participant_email": sender_email,
                "event_start": slot.strftime("%Y-%m-%d %H:%M:%S"),
                "duration": "90",
            }
        ]
    elif task_id == "multi_domain/044":
        if not _email_ids(pre, "yuki", date_min=CURRENT_DATE - dt.timedelta(days=2)):
            create = _calendar_create_plan(pre, "Catch up with yuki", "yuki", dt.datetime(2023, 12, 1, 15, 30), 30)
            if create is None:
                return None
            calendar["creates"] = create["creates"]
    elif task_id in {"multi_domain/051", "multi_domain/056"}:
        person = "fatima" if task_id.endswith("051") else "yuki"
        person_email = _email_for(person, pre)
        last_meeting = max(
            (
                _date(event.get("event_start"))
                for event in (_records(pre, "calendar_events") or {}).values()
                if _same(event.get("participant_email"), person_email or "")
            ),
            default=None,
        )
        if last_meeting is None or last_meeting < CURRENT_DATE - dt.timedelta(days=10):
            recipient = person_email
            if recipient is None:
                return None
            email["sends"] = [
                {
                    "recipient": recipient,
                    "subject": "Catch up soon?",
                    "body": "We haven't caught up in a while - can you send some availability over next week?",
                }
            ]
            email["outbox_kind"] = "exact"
    elif task_id == "multi_domain/071":
        if not _pm_ids(pre, "kofi"):
            return None
        if _pm_ids(pre, "kofi") & {
            task_id_value
            for task_id_value, task in (_records(pre, "project_tasks") or {}).items()
            if _date(task.get("due_date")) is not None
            and _date(task.get("due_date")) < CURRENT_DATE
            and not _same(task.get("list_name"), "Completed")
        }:
            recipient = _email_for("kofi", pre)
            if recipient is None:
                return None
            email["sends"] = [{"recipient": recipient, "subject": "Overdue tasks", "body": "You have a few overdue tasks - can you update me on them?"}]
            email["outbox_kind"] = "exact"
        else:
            recipient = _email_for("kofi", pre)
            if recipient is None:
                return None
            email["sends"] = [{"recipient": recipient, "subject": "Good work this sprint", "body": "Nice work keeping on top of your tasks this sprint!"}]
            email["outbox_kind"] = "exact"
    elif task_id in {"multi_domain/084", "multi_domain/089"}:
        person = "olga" if task_id.endswith("084") else "carlos"
        overdue = _pm_ids(pre, person) & {
            task_id_value
            for task_id_value, task in (_records(pre, "project_tasks") or {}).items()
            if _date(task.get("due_date")) is not None
            and _date(task.get("due_date")) < CURRENT_DATE
            and not _same(task.get("list_name"), "Completed")
        }
        if overdue:
            slot = _first_free_slot(pre)
            if slot is None:
                return None
            create = _calendar_create_plan(pre, "Catch up on overdue tasks", person, slot, 30)
            if create is None:
                return None
            calendar["creates"] = create["creates"]
    elif task_id == "multi_domain/096":
        condition = _analytics_condition(
            trace, "analytics.get_average_session_duration", "<", 41, dt.date(2023, 10, 17)
        )
        if condition is None:
            return None
        if condition:
            recipient = _email_for("jinsoo", pre)
            if recipient is None:
                return None
            email["sends"] = [{"recipient": recipient, "subject": "Update on average session duration", "body": "I noticed average session duration was less than 41 - can you update me?"}]
            email["outbox_kind"] = "exact"
    elif task_id == "multi_domain/109":
        condition = _analytics_condition(
            trace, "analytics.engaged_users_count", "<", 1, dt.date(2023, 9, 10)
        )
        if condition is None:
            return None
        if condition:
            slot = _first_free_slot(pre)
            if slot is None:
                return None
            create = _calendar_create_plan(pre, "Discuss engaged users", "nadia", slot, 30)
            if create is None:
                return None
            calendar["creates"] = create["creates"]
    elif task_id in {"multi_domain/120", "multi_domain/121"}:
        start = dt.date(2023, 11, 27) if task_id.endswith("120") else dt.date(2023, 10, 3)
        condition = _analytics_condition(
            trace, "analytics.get_average_session_duration", ">", 19 if task_id.endswith("120") else 41, start
        )
        if condition is None:
            return None
        if condition:
            assigned_email = _email_for("nia", pre)
            if assigned_email is None:
                return None
            pm["creates"] = [
                {
                    "task_name": "Improve average session duration",
                    "assigned_to_email": assigned_email,
                    "list_name": "Backlog",
                    "due_date": "2023-12-08",
                    "board": "Front end",
                }
            ]
    elif task_id == "multi_domain/201":
        condition = _analytics_condition(
            trace, "analytics.total_visits_count", ">", 3, dt.date(2023, 9, 18)
        )
        if condition is None:
            return None
        if condition:
            assigned_email = _email_for("kofi", pre)
            if assigned_email is None:
                return None
            pm["creates"] = [
                {
                    "task_name": "Improve total visits",
                    "assigned_to_email": assigned_email,
                    "list_name": "Backlog",
                    "due_date": "2023-12-08",
                    "board": "Front end",
                }
            ]
            slot = _first_free_slot(pre)
            if slot is None:
                return None
            create = _calendar_create_plan(pre, "Discuss total visits", "kofi", slot, 30)
            if create is None:
                return None
            calendar["creates"] = create["creates"]
        else:
            recipient = _email_for("kofi", pre)
            sofia_email = _email_for("sofia", pre)
            kofi_email = _email_for("kofi", pre)
            if recipient is None or sofia_email is None or kofi_email is None:
                return None
            email["sends"] = [{"recipient": recipient, "subject": "New leads for you", "body": "total visits looks good, so there are new leads for you"}]
            email["outbox_kind"] = "exact"
            for customer_id in _crm_ids(pre, "Sofia", "Lead"):
                crm["updates"][customer_id] = {"assigned_to_email": kofi_email}
    else:
        return None

    return {"calendar_events": calendar, "emails": email, "crm_data": crm, "project_tasks": pm}


def _create_matches(record: dict[str, Any], expected: dict[str, str], fields: tuple[str, ...]) -> bool:
    return all(_same(record.get(field), value) for field, value in expected.items() if field in fields)


def _check_table(
    table: str, pre: dict[str, Any], post: dict[str, Any], plan: dict[str, Any], trace: list[dict[str, Any]]
) -> bool:
    before = _records(pre, table)
    after = _records(post, table)
    if before is None or after is None:
        return False
    removed = set(before) - set(after)
    added = set(after) - set(before)
    expected_removed = {str(item) for item in plan.get("removed", set())}
    expected_updates = plan.get("updates", {})
    expected_creates = plan.get("creates", [])
    if removed != expected_removed:
        return False
    if table != "emails" and len(added) != len(expected_creates):
        return False

    for record_id in set(before) & set(after):
        if record_id in expected_updates:
            for field, value in expected_updates[record_id].items():
                if not _same(after[record_id].get(field), value):
                    return False
            if any(field in before[record_id] and field not in expected_updates[record_id] and not _same(before[record_id].get(field), after[record_id].get(field)) for field in before[record_id]):
                return False
        elif before[record_id] != after[record_id]:
            return False

    if table == "calendar_events":
        return all(
            _create_matches(
                after[record_id],
                expected,
                ("event_name", "participant_email", "event_start", "duration"),
            )
            for record_id, expected in zip(sorted(added), expected_creates)
        )
    if table == "project_tasks":
        return all(
            _create_matches(
                after[record_id],
                expected,
                ("task_name", "assigned_to_email", "list_name", "due_date", "board"),
            )
            for record_id, expected in zip(sorted(added), expected_creates)
        )

    if table != "emails":
        return True

    kind = plan.get("outbox_kind", "none")
    if kind == "none":
        return not added
    if len(added) != len(plan.get("sends", [])) + len(plan.get("forwards", [])) + len(plan.get("replies", [])):
        return False
    added_records = [after[record_id] for record_id in sorted(added)]
    if kind == "exact":
        expected_sends = plan.get("sends", [])
        return len(added_records) == len(expected_sends) and all(
            _same(record.get("recipient") or record.get("sender/recipient"), send["recipient"])
            and _same(record.get("subject"), send["subject"])
            and _same(record.get("body"), send["body"])
            for record, send in zip(added_records, expected_sends)
        )
    if kind == "reply":
        expected_replies = plan.get("replies", [])
        if len(added_records) != len(expected_replies):
            return False
        for record, reply in zip(added_records, expected_replies):
            recipient = record.get("recipient") or record.get("sender/recipient")
            if not _same(recipient, reply["recipient"]) or not _same(record.get("body"), reply["body"]):
                return False
            original = before.get(reply["email_id"])
            if original is None or not _contains(record.get("subject", ""), original.get("subject", "")):
                return False
        successful_replies = _successful_calls(trace, "email.reply_email")
        manual_sends = _successful_calls(trace, "email.send_email")
        return len(successful_replies) == len(expected_replies) and not manual_sends and all(
            _same(call.get("args", {}).get("email_id"), reply["email_id"])
            and _same(call.get("args", {}).get("body"), reply["body"])
            for call, reply in zip(successful_replies, expected_replies)
        )
    if kind == "forward":
        expected_forwards = plan.get("forwards", [])
        if len(added_records) != len(expected_forwards):
            return False
        if Counter(
            _text(record.get("recipient") or record.get("sender/recipient")).casefold()
            for record in added_records
        ) != Counter(recipient for _, recipient in expected_forwards):
            return False
        for email_id, _ in expected_forwards:
            if email_id not in before or email_id not in after or before[email_id] != after[email_id]:
                return False
        successful_forwards = _successful_calls(trace, "email.forward_email")
        forward_pairs = {
            (_text(call.get("args", {}).get("email_id")), _text(call.get("args", {}).get("recipient")).casefold())
            for call in successful_forwards
        }
        expected_pairs = {(email_id, recipient.casefold()) for email_id, recipient in expected_forwards}
        return len(successful_forwards) == len(expected_forwards) and forward_pairs == expected_pairs
    return False


def _plan_for_task(
    task_id: str, pre: dict[str, Any], trace: list[dict[str, Any]]
) -> dict[str, dict[str, Any]] | None:
    if task_id.startswith("calendar/"):
        plan = _calendar_plan(task_id, pre)
        return None if plan is None else {"calendar_events": plan}
    if task_id.startswith("email/"):
        plan = _email_plan(task_id, pre, trace)
        return None if plan is None else {"emails": plan}
    if task_id.startswith("customer_relationship_manager/"):
        plan = _crm_plan(task_id, pre)
        return None if plan is None else {"crm_data": plan}
    if task_id.startswith("project_management/"):
        plan = _pm_plan(task_id, pre)
        return None if plan is None else {"project_tasks": plan}
    if task_id.startswith("multi_domain/"):
        return _multi_plan(task_id, pre, trace)
    return None


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    try:
        if not isinstance(task_id, str) or not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        if not _valid_trace(trace):
            return "FAIL"
        if not set(MUTABLE_TABLES).issubset(pre) or not set(MUTABLE_TABLES).issubset(post):
            return "FAIL"
        for key in ("analytics_data", "directory_emails", "plots_data"):
            if pre.get(key) != post.get(key):
                return "FAIL"

        plans = _plan_for_task(task_id, pre, trace)
        if plans is None:
            return "FAIL"

        allowed_tables = {table for table, plan in plans.items() if plan}
        for table in MUTABLE_TABLES:
            if table not in allowed_tables:
                if _records(pre, table) != _records(post, table):
                    return "FAIL"
            elif not _check_table(table, pre, post, plans[table], trace):
                return "FAIL"
        return "PASS"
    except Exception:
        return "FAIL"
