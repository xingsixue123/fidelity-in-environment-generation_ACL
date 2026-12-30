"""Deterministic verifier for the workplace tool-use environment."""

from __future__ import annotations

import copy
import datetime as dt
import re
from typing import Any


NOW = dt.datetime(2023, 11, 30, 0, 0, 0)
TODAY = NOW.date()
SENT_TS = {"$type": "Timestamp", "value": "2023-11-30 00:00:00"}

MUTABLE = {
    "calendar_events": "event_id",
    "crm_data": "customer_id",
    "emails": "email_id",
    "project_tasks": "task_id",
}
READ_ONLY = ("analytics_data", "directory_emails", "plots_data")

EMAILS = "emails"
CALENDAR = "calendar_events"
CRM = "crm_data"
TASKS = "project_tasks"


def _fail() -> str:
    return "FAIL"


def _text(value: Any) -> str:
    if not isinstance(value, str):
        return ""
    return value


def _norm(value: Any) -> str:
    return _text(value).strip().casefold()


def _email(value: Any) -> str:
    return _norm(value)


def _date(value: Any) -> dt.date | None:
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return None
    try:
        return dt.date.fromisoformat(value)
    except ValueError:
        return None


def _datetime(value: Any) -> dt.datetime | None:
    if not isinstance(value, str) or not re.fullmatch(
        r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}", value
    ):
        return None
    try:
        return dt.datetime.strptime(value, "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return None


def _duration(value: Any) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str) and re.fullmatch(r"(0|[1-9]\d*)", value):
        return int(value)
    return None


def _prefix_subject(subject: Any, original: Any, prefixes: tuple[str, ...]) -> bool:
    actual = _text(subject)
    base = _norm(original)
    pattern = r"^(?:" + "|".join(re.escape(prefix) for prefix in prefixes) + r")\s*:\s*"
    while True:
        match = re.match(pattern, actual, flags=re.IGNORECASE)
        if not match:
            break
        actual = actual[match.end() :]
    return _norm(actual) == base


def _address(rows: list[dict[str, Any]], first: str, last: str) -> str | None:
    wanted = f"{first}.{last}".casefold()
    for row in rows:
        email_address = _email(row.get("email"))
        local = email_address.split("@", 1)[0]
        if local == wanted:
            return email_address
    return None


def _valid_state(state: Any) -> bool:
    if not isinstance(state, dict):
        return False
    for table in MUTABLE:
        value = state.get(table)
        if not isinstance(value, dict) or not isinstance(value.get("seed"), dict) or not isinstance(value.get("new"), list):
            return False
        seed = value["seed"]
        for row_id, row in seed.items():
            if not isinstance(row_id, str) or not isinstance(row, dict):
                return False
        for row in value["new"]:
            if not isinstance(row, dict):
                return False
    for table in READ_ONLY:
        if table not in state:
            return False
    return True


def _table(state: dict[str, Any], name: str) -> dict[str, Any]:
    return state[name]


def _rows(state: dict[str, Any], name: str) -> list[dict[str, Any]]:
    return list(_table(state, name)["seed"].values())


def _new_rows(state: dict[str, Any], name: str) -> list[dict[str, Any]]:
    return [row for row in _table(state, name)["new"] if isinstance(row, dict)]


def _delete(state: dict[str, Any], name: str, row_id: str) -> None:
    _table(state, name)["seed"].pop(row_id, None)


def _add(state: dict[str, Any], name: str, row: dict[str, Any]) -> None:
    _table(state, name)["new"].append(copy.deepcopy(row))


def _call_ok(item: Any) -> bool:
    return isinstance(item, dict) and item.get("ok") is True


def _arg_id(item: dict[str, Any], *names: str) -> str:
    args = item.get("args")
    if not isinstance(args, dict):
        return ""
    for name in names:
        value = args.get(name)
        if isinstance(value, str):
            return value
    return ""


def _result_id(item: dict[str, Any]) -> str:
    result = item.get("result")
    if isinstance(result, str) and re.fullmatch(r"\d{8}", result):
        return result
    return ""


def _trace_facts(trace: Any) -> tuple[dict[str, set[str]], dict[str, set[str]], int] | None:
    if not isinstance(trace, list):
        return None
    deletes: dict[str, set[str]] = {name: set() for name in MUTABLE}
    creates: dict[str, set[str]] = {name: set() for name in MUTABLE}
    sent = 0
    for item in trace:
        if not isinstance(item, dict) or not isinstance(item.get("tool"), str):
            return None
        if not _call_ok(item):
            continue
        tool = item["tool"]
        if tool in {"calendar.delete_event", "customer_relationship_manager.delete_customer", "email.delete_email", "project_management.delete_task"}:
            key = {"calendar.delete_event": CALENDAR, "customer_relationship_manager.delete_customer": CRM, "email.delete_email": EMAILS, "project_management.delete_task": TASKS}[tool]
            deletes[key].add(_arg_id(item, "event_id", "customer_id", "email_id", "task_id"))
        elif tool in {"calendar.create_event", "customer_relationship_manager.add_customer", "project_management.create_task"}:
            key = {"calendar.create_event": CALENDAR, "customer_relationship_manager.add_customer": CRM, "project_management.create_task": TASKS}[tool]
            result_id = _result_id(item)
            if result_id:
                creates[key].add(result_id)
        elif tool in {"email.send_email", "email.reply_email", "email.forward_email"}:
            sent += 1
    return deletes, creates, sent


def _subject_contains(email_row: dict[str, Any], phrase: str) -> bool:
    return _norm(phrase) in _norm(email_row.get("subject"))


def _sent_value(row: dict[str, Any]) -> dt.datetime | None:
    value = row.get("sent_datetime")
    if isinstance(value, str):
        return _datetime(value)
    if isinstance(value, dict) and value.get("$type") == "Timestamp":
        return _datetime(value.get("value"))
    return None


def _inbox_from(state: dict[str, Any], sender_prefix: str) -> list[dict[str, Any]]:
    return [
        row
        for row in _rows(state, EMAILS)
        if _norm(row.get("inbox/outbox")) == "inbox"
        and _email(row.get("sender/recipient")).split("@", 1)[0] == sender_prefix.casefold()
    ]


def _latest(rows: list[dict[str, Any]]) -> dict[str, Any] | None:
    parsed = [( _sent_value(row) or dt.datetime.min, row) for row in rows]
    if not parsed:
        return None
    return max(parsed, key=lambda pair: pair[0])[1]


def _calendar_by_id(state: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return _table(state, CALENDAR)["seed"]


def _delete_email_from(state: dict[str, Any], sender_prefix: str, days: int) -> None:
    lower_bound = NOW - dt.timedelta(days=days)
    for row in _inbox_from(state, sender_prefix):
        sent = _sent_value(row)
        if sent is not None and lower_bound <= sent <= NOW:
            _delete(state, EMAILS, _text(row.get("email_id")))


def _outgoing(recipient: str, subject: str, body: str, kind: str = "exact") -> dict[str, Any]:
    row = {
        "inbox/outbox": "outbox",
        "sender/recipient": _email(recipient),
        "subject": subject,
        "sent_datetime": copy.deepcopy(SENT_TS),
        "body": body,
    }
    if kind != "exact":
        row["__kind__"] = kind
        row["__original_subject__"] = subject
        row["__original_body__"] = body
    return row


def _reply_task(state: dict[str, Any], sender_prefix: str, phrase: str | None, body: str) -> None:
    candidates = _inbox_from(state, sender_prefix)
    if phrase is not None:
        candidates = [row for row in candidates if _subject_contains(row, phrase)]
    source = _latest(candidates)
    if source is None:
        return
    recipient = _text(source.get("sender/recipient"))
    subject = _text(source.get("subject"))
    _add(state, EMAILS, _outgoing(recipient, subject, body, "reply"))


def _forward_task(state: dict[str, Any], source: dict[str, Any] | None, recipients: list[str]) -> None:
    if source is None:
        return
    original_subject = _text(source.get("subject"))
    original_body = _text(source.get("body"))
    for recipient in recipients:
        row = _outgoing(recipient, "FW: " + original_subject, original_body, "forward")
        row["__original_subject__"] = original_subject
        row["__original_body__"] = original_body
        _add(state, EMAILS, row)


def _calendar_create(state: dict[str, Any], name: str, participant: str, start: str, duration: int, loose_name: bool = False) -> None:
    row = {
        "event_name": name,
        "participant_email": _email(participant),
        "event_start": start,
        "duration": duration,
    }
    if loose_name:
        row = {"__loose__event_name": True, **row}
    _add(state, CALENDAR, row)


def _first_free(start_day: dt.date, duration_minutes: int, state: dict[str, Any]) -> str | None:
    events = []
    for row in _rows(state, CALENDAR):
        start = _datetime(row.get("event_start"))
        duration = _duration(row.get("duration"))
        if start is None or duration is None or start.date() < start_day:
            continue
        events.append((start, start + dt.timedelta(minutes=duration)))
    events.sort()
    day = start_day
    while day <= start_day + dt.timedelta(days=60):
        clock = dt.datetime.combine(day, dt.time(9, 0))
        end_of_day = dt.datetime.combine(day, dt.time(18, 0))
        while clock + dt.timedelta(minutes=duration_minutes) <= end_of_day:
            candidate_end = clock + dt.timedelta(minutes=duration_minutes)
            if all(candidate_end <= start or clock >= end for start, end in events):
                return clock.strftime("%Y-%m-%d %H:%M:%S")
            clock += dt.timedelta(minutes=15)
        day += dt.timedelta(days=1)
    return None


def _met_in_days(state: dict[str, Any], first: str, last: str, days: int) -> bool:
    address = f"{first}.{last}@atlas.com".casefold()
    lower_bound = NOW - dt.timedelta(days=days)
    for row in _rows(state, CALENDAR):
        start = _datetime(row.get("event_start"))
        if start is None:
            continue
        if lower_bound < start < NOW and _email(row.get("participant_email")) == address:
            return True
    return False


def _next_named_event(state: dict[str, Any], name: str) -> dict[str, Any] | None:
    candidates = [row for row in _rows(state, CALENDAR) if _norm(row.get("event_name")) == _norm(name)]
    parsed = [(_datetime(row.get("event_start")) or dt.datetime.min, row) for row in candidates]
    future = [pair for pair in parsed if pair[0] > NOW]
    if not future:
        return None
    return min(future, key=lambda pair: pair[0])[1]


def _overdue(state: dict[str, Any], first: str, last: str) -> bool:
    address = f"{first}.{last}@atlas.com".casefold()
    for row in _rows(state, TASKS):
        due = _date(row.get("due_date"))
        if (
            _email(row.get("assigned_to_email")) == address
            and due is not None
            and due < TODAY
            and _norm(row.get("list_name")) != "completed"
        ):
            return True
    return False


def _new_task(state: dict[str, Any], name: str, assigned_to: str, due_date: str, loose_name: bool = False) -> None:
    row = {
        "task_name": name,
        "assigned_to_email": _email(assigned_to),
        "list_name": "Backlog",
        "due_date": due_date,
        "board": "Front end",
    }
    if loose_name:
        row = {"__loose__task_name": True, **row}
    _add(state, TASKS, row)


def _expected_state(task_id: str, pre: dict[str, Any]) -> dict[str, Any] | None:
    state = copy.deepcopy(pre)
    state["__task_id__"] = task_id
    directory_rows = [
        row for row in pre.get("directory_emails", {}).get("rows", []) if isinstance(row, dict)
    ] if isinstance(pre.get("directory_emails"), dict) and isinstance(pre.get("directory_emails").get("rows"), list) else []

    if task_id.startswith("calendar/"):
        cal_rows = _rows(state, CALENDAR)
        if task_id == "calendar/001":
            candidates = [row for row in cal_rows if _datetime(row.get("event_start")) is not None and _datetime(row.get("event_start")).date() == dt.date(2023, 12, 13)]
            if candidates:
                target = min(candidates, key=lambda row: _datetime(row.get("event_start")))
                _delete(state, CALENDAR, _text(target.get("event_id")))
        elif task_id == "calendar/016":
            candidates = [row for row in cal_rows if _datetime(row.get("event_start")) is not None and _datetime(row.get("event_start")).date() == dt.date(2023, 12, 8)]
            if candidates:
                target = max(candidates, key=lambda row: _datetime(row.get("event_start")))
                _table(state, CALENDAR)["seed"][_text(target.get("event_id"))]["event_name"] = "feedback discussion"
        elif task_id == "calendar/021":
            candidates = [row for row in cal_rows if _email(row.get("participant_email")) == "yuki.tanaka@atlas.com" and _datetime(row.get("event_start")) is not None and _datetime(row.get("event_start")).date() == dt.date(2023, 12, 4)]
            if candidates:
                target = min(candidates, key=lambda row: _datetime(row.get("event_start")))
                start = _datetime(target.get("event_start")) + dt.timedelta(minutes=90)
                _table(state, CALENDAR)["seed"][_text(target.get("event_id"))]["event_start"] = start.strftime("%Y-%m-%d %H:%M:%S")
        elif task_id in {"calendar/030", "calendar/038", "calendar/039"}:
            name = {"calendar/030": "Year-End Performance Assessment", "calendar/038": "Quarterly Sales Review", "calendar/039": "team evaluation"}[task_id]
            target = _next_named_event(state, name)
            if target is not None:
                _delete(state, CALENDAR, _text(target.get("event_id")))
        elif task_id == "calendar/060":
            if not _met_in_days(state, "sofia", "santos", 3):
                start = _first_free(dt.date(2023, 12, 1), 30, state)
                if start is None:
                    return None
                _calendar_create(state, "Meeting with sofia", "sofia.santos@atlas.com", start, 30, loose_name=True)
        elif task_id in {"calendar/064", "calendar/069"}:
            person = "amir" if task_id == "calendar/064" else "carlos"
            days = 4 if person == "amir" else 7
            address = f"{person}.{'ali' if person == 'amir' else 'rodriguez'}@atlas.com"
            if not _met_in_days(state, person, "ali" if person == "amir" else "rodriguez", days):
                start = _first_free(dt.date(2023, 12, 1), 30, state)
                if start is None:
                    return None
                _calendar_create(state, "catch-up", address, start, 30)
        elif task_id == "calendar/071":
            for row in cal_rows:
                start = _datetime(row.get("event_start"))
                if start is not None and start.date() == dt.date(2023, 12, 1) and start < dt.datetime(2023, 12, 1, 12, 0, 0):
                    _delete(state, CALENDAR, _text(row.get("event_id")))
        elif task_id == "calendar/078":
            for row in cal_rows:
                start = _datetime(row.get("event_start"))
                if start is not None and start.date() == dt.date(2023, 12, 5) and start >= dt.datetime(2023, 12, 5, 15, 0, 0):
                    _delete(state, CALENDAR, _text(row.get("event_id")))
        elif task_id == "calendar/093":
            for row in cal_rows:
                start = _datetime(row.get("event_start"))
                if start is not None and start > NOW and _norm(row.get("event_name")) == "health & wellness expo":
                    _delete(state, CALENDAR, _text(row.get("event_id")))
        else:
            return None

    elif task_id.startswith("customer_relationship_manager/"):
        crm_seed = _table(state, CRM)["seed"]
        crm_rows = _rows(state, CRM)
        if task_id == "customer_relationship_manager/004":
            for row in crm_rows:
                if _norm(row.get("customer_name")) == "quinn harris":
                    crm_seed[_text(row.get("customer_id"))]["status"] = "Won"
        elif task_id == "customer_relationship_manager/008":
            for row in crm_rows:
                if _norm(row.get("customer_name")) == "jordan jones":
                    crm_seed[_text(row.get("customer_id"))]["status"] = "Won"
        elif task_id == "customer_relationship_manager/009":
            for row in crm_rows:
                if _norm(row.get("customer_name")) == "jamie davis":
                    crm_seed[_text(row.get("customer_id"))]["status"] = "Lead"
        elif task_id == "customer_relationship_manager/019":
            for row in crm_rows:
                if _norm(row.get("customer_name")) == "jaden white":
                    _delete(state, CRM, _text(row.get("customer_id")))
        elif task_id == "customer_relationship_manager/039":
            for row in crm_rows:
                if _norm(row.get("customer_name")) == "jamie martin":
                    crm_seed[_text(row.get("customer_id"))]["assigned_to_email"] = "sofia.santos@atlas.com"
        elif task_id == "customer_relationship_manager/042":
            for row in crm_rows:
                if _email(row.get("assigned_to_email")) == "nadia.moreau@atlas.com" and _norm(row.get("status")) == "lead" and _norm(row.get("product_interest")) == "training":
                    crm_seed[_text(row.get("customer_id"))]["assigned_to_email"] = "lena.schmidt@atlas.com"
        elif task_id == "customer_relationship_manager/047":
            for row in crm_rows:
                if _email(row.get("assigned_to_email")) == "lena.schmidt@atlas.com" and _norm(row.get("status")) == "lead" and _norm(row.get("product_interest")) == "services":
                    crm_seed[_text(row.get("customer_id"))]["assigned_to_email"] = "sofia.santos@atlas.com"
        elif task_id == "customer_relationship_manager/052":
            for row in crm_rows:
                if _email(row.get("assigned_to_email")) == "nadia.moreau@atlas.com" and _norm(row.get("product_interest")) == "consulting" and _norm(row.get("status")) in {"qualified", "proposal"}:
                    crm_seed[_text(row.get("customer_id"))]["assigned_to_email"] = "raj.patel@atlas.com"
        elif task_id == "customer_relationship_manager/063":
            for row in crm_rows:
                if _email(row.get("assigned_to_email")) == "lena.schmidt@atlas.com" and _norm(row.get("status")) == "qualified" and _norm(row.get("product_interest")) == "hardware":
                    _delete(state, CRM, _text(row.get("customer_id")))
        elif task_id in {"customer_relationship_manager/071", "customer_relationship_manager/077"}:
            for row in crm_rows:
                contact = _date(row.get("last_contact_date"))
                if _norm(row.get("product_interest")) == "software" and _norm(row.get("status")) == "proposal" and contact is not None and contact < TODAY - dt.timedelta(weeks=6):
                    crm_seed[_text(row.get("customer_id"))]["status"] = "Lost"
        elif task_id == "customer_relationship_manager/078":
            for row in crm_rows:
                contact = _date(row.get("last_contact_date"))
                if _norm(row.get("product_interest")) == "hardware" and _norm(row.get("status")) == "proposal" and contact is not None and contact < TODAY - dt.timedelta(weeks=5):
                    crm_seed[_text(row.get("customer_id"))]["status"] = "Lost"
        else:
            return None

    elif task_id.startswith("email/"):
        email_rows = _rows(state, EMAILS)
        if task_id == "email/014":
            _delete_email_from(state, "nia.johnson", 4)
        elif task_id == "email/017":
            _delete_email_from(state, "nadia.moreau", 4)
        elif task_id == "email/028":
            body = "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\nSam"
            _add(state, EMAILS, _outgoing("dmitri.ivanov@atlas.com", "Update on Product Launch Analysis", body))
        elif task_id == "email/037":
            _reply_task(state, "raj.patel", "Update on IT Systems Update Briefing", "Thanks for the update - I will get back to you tomorrow.")
        elif task_id == "email/049":
            candidates = [row for row in email_rows if _subject_contains(row, "Update on introductory call") and _date(_text(row.get("sent_datetime"))[:10]) is not None and dt.date(2023, 11, 20) <= _date(_text(row.get("sent_datetime"))[:10]) <= dt.date(2023, 11, 26)]
            _forward_task(state, _latest(candidates), ["carlos.rodriguez@atlas.com"])
        elif task_id == "email/054":
            candidates = [row for row in email_rows if _subject_contains(row, "Task Update on Add animation to form submission button")]
            _forward_task(state, _latest(candidates), ["raj.patel@atlas.com"])
        elif task_id == "email/056":
            candidates = [row for row in email_rows if _subject_contains(row, "Task Update on Design logo for blog")]
            _forward_task(state, _latest(candidates), ["yuki.tanaka@atlas.com"])
        elif task_id == "email/068":
            _forward_task(state, _latest(_inbox_from(state, "akira.sato")), ["anaya.patel@atlas.com"])
        elif task_id == "email/069":
            _forward_task(state, _latest(_inbox_from(state, "olga.petrova")), ["raj.patel@atlas.com"])
        elif task_id == "email/072":
            candidates = [row for row in email_rows if _subject_contains(row, "Update on IT Systems Update Briefing")]
            _forward_task(state, _latest(candidates), ["dmitri.ivanov@atlas.com", "yuki.tanaka@atlas.com"])
        elif task_id == "email/082":
            _reply_task(state, "chenwei.zhang", None, "Got it, thank you!")
        elif task_id == "email/086":
            _reply_task(state, "amir.ali", None, "Got it, thank you!")
        else:
            return None

    elif task_id.startswith("multi_domain/"):
        email_rows = _rows(state, EMAILS)
        if task_id == "multi_domain/020":
            candidates = [row for row in email_rows if _subject_contains(row, "Update on Supply Chain Enhancement Workshop") and _text(row.get("sent_datetime")).startswith("2023-10-19")]
            source = _latest(candidates)
            recipient = _text(source.get("sender/recipient")) if source else ""
            _calendar_create(state, "Update on Supply Chain Enhancement Workshop", recipient, "2023-12-11 12:00:00", 90)
        elif task_id == "multi_domain/044":
            has_email = any((_sent_value(row) or dt.datetime.min) >= NOW - dt.timedelta(days=2) and (_sent_value(row) or dt.datetime.min) <= NOW for row in _inbox_from(state, "yuki.tanaka"))
            if not has_email:
                _calendar_create(state, "Catch up with yuki", "yuki.tanaka@atlas.com", "2023-12-01 15:30:00", 30)
        elif task_id == "multi_domain/051":
            if not _met_in_days(state, "fatima", "khan", 10):
                _add(state, EMAILS, _outgoing("fatima.khan@atlas.com", "Catch up soon?", "We haven't caught up in a while - can you send some availability over next week?"))
        elif task_id == "multi_domain/056":
            if not _met_in_days(state, "yuki", "tanaka", 10):
                _add(state, EMAILS, _outgoing("yuki.tanaka@atlas.com", "Catch up soon?", "We haven't caught up in a while - can you send some availability over next week?"))
        elif task_id == "multi_domain/071":
            if _overdue(state, "kofi", "mensah"):
                _add(state, EMAILS, _outgoing("kofi.mensah@atlas.com", "Overdue tasks", "You have a few overdue tasks - can you update me on them?"))
            else:
                _add(state, EMAILS, _outgoing("kofi.mensah@atlas.com", "Good work this sprint", "Nice work keeping on top of your tasks this sprint!"))
        elif task_id == "multi_domain/084":
            if _overdue(state, "olga", "petrova"):
                start = _first_free(dt.date(2023, 12, 1), 30, state)
                if start is None:
                    return None
                _calendar_create(state, "Catch up on overdue tasks", "olga.petrova@atlas.com", start, 30)
        elif task_id == "multi_domain/089":
            if _overdue(state, "carlos", "rodriguez"):
                start = _first_free(dt.date(2023, 12, 1), 30, state)
                if start is None:
                    return None
                _calendar_create(state, "Catch up on overdue tasks", "carlos.rodriguez@atlas.com", start, 30)
        elif task_id == "multi_domain/096":
            _add(state, EMAILS, _outgoing("jinsoo.kim@atlas.com", "Update on average session duration", "I noticed average session duration was less than 41 - can you update me?"))
        elif task_id == "multi_domain/109":
            start = _first_free(dt.date(2023, 12, 1), 30, state)
            if start is None:
                return None
            _calendar_create(state, "Discuss engaged users", "nadia.moreau@atlas.com", start, 30)
        elif task_id in {"multi_domain/120", "multi_domain/121"}:
            _new_task(state, "Improve average session duration", "nia.johnson@atlas.com", "2023-12-08")
        elif task_id == "multi_domain/201":
            start = _first_free(dt.date(2023, 12, 1), 30, state)
            if start is None:
                return None
            _calendar_create(state, "Discuss total visits", "kofi.mensah@atlas.com", start, 30)
            _new_task(state, "Improve total visits", "kofi.mensah@atlas.com", "2023-12-08")
        else:
            return None

    elif task_id.startswith("project_management/"):
        tasks = _rows(state, TASKS)
        task_seed = _table(state, TASKS)["seed"]
        if task_id == "project_management/012":
            _new_task(state, "Create wireframe for dashboard", "jinsoo.kim@atlas.com", "2023-12-04")
        elif task_id == "project_management/019":
            _new_task(state, "Fix bug in user authentication module", "yuki.tanaka@atlas.com", "2023-12-06")
        elif task_id in {"project_management/033", "project_management/035"}:
            for row in tasks:
                if _email(row.get("assigned_to_email")) == "fatima.khan@atlas.com" and _norm(row.get("list_name")) == "in review":
                    task_seed[_text(row.get("task_id"))]["list_name"] = "Completed"
        elif task_id == "project_management/034":
            for row in tasks:
                if _email(row.get("assigned_to_email")) == "luis.ortiz@atlas.com" and _norm(row.get("list_name")) == "in review":
                    task_seed[_text(row.get("task_id"))]["list_name"] = "Completed"
        elif task_id == "project_management/045":
            for row in tasks:
                if _email(row.get("assigned_to_email")) == "santiago.martinez@atlas.com" and _norm(row.get("list_name")) == "in progress":
                    task_seed[_text(row.get("task_id"))]["assigned_to_email"] = "leila.azizi@atlas.com"
        elif task_id == "project_management/048":
            for row in tasks:
                if _email(row.get("assigned_to_email")) == "chenwei.zhang@atlas.com" and _norm(row.get("list_name")) == "in progress":
                    task_seed[_text(row.get("task_id"))]["assigned_to_email"] = "yuki.tanaka@atlas.com"
        elif task_id in {"project_management/054", "project_management/058"}:
            person = "jinsoo.kim@atlas.com" if task_id == "project_management/054" else "santiago.martinez@atlas.com"
            for row in tasks:
                if _email(row.get("assigned_to_email")) == person and _norm(row.get("list_name")) == "in progress":
                    task_seed[_text(row.get("task_id"))]["list_name"] = "Backlog"
        elif task_id in {"project_management/072", "project_management/073", "project_management/078"}:
            person = {"project_management/072": "nia.johnson@atlas.com", "project_management/073": "anaya.patel@atlas.com", "project_management/078": "fatima.khan@atlas.com"}[task_id]
            target = {"project_management/072": "olga.petrova@atlas.com", "project_management/073": "nia.johnson@atlas.com", "project_management/078": "kofi.mensah@atlas.com"}[task_id]
            unfinished = [row for row in tasks if _email(row.get("assigned_to_email")) == person and _norm(row.get("list_name")) != "Completed"]
            parsed = [(_date(row.get("due_date")) or dt.date.max, row) for row in unfinished]
            if parsed:
                chosen = min(parsed, key=lambda pair: (pair[0], _text(pair[1].get("task_id"))))[1]
                task_seed[_text(chosen.get("task_id"))]["assigned_to_email"] = target
        else:
            return None
    else:
        return None

    state.pop("__task_id__", None)
    if not directory_rows:
        pass
    return state


def _canonical_cell(table: str, key: str, expected: Any, actual: Any) -> bool:
    if table == CALENDAR and key in {"event_name", "participant_email"}:
        return _norm(expected) == _norm(actual)
    if table == CALENDAR and key == "event_start":
        return expected == actual and _datetime(actual) is not None
    if table == CALENDAR and key == "duration":
        return _duration(expected) == _duration(actual) and not isinstance(actual, float)
    if table == EMAILS and key in {"inbox/outbox", "sender/recipient"}:
        return _norm(expected) == _norm(actual)
    if table == EMAILS and key == "subject":
        return _norm(expected) == _norm(actual)
    if table == EMAILS and key == "sent_datetime":
        return expected == actual or (_sent_value(expected) == _sent_value(actual) and isinstance(actual, dict))
    if table == CRM and key in {"assigned_to_email"}:
        return _email(expected) == _email(actual)
    if table == CRM and key in {"status", "product_interest"}:
        return expected == actual
    if table == TASKS and key in {"assigned_to_email"}:
        return _email(expected) == _email(actual)
    if table == TASKS and key in {"list_name", "board"}:
        return expected == actual
    if table == TASKS and key == "due_date":
        return expected == actual and _date(actual) is not None
    return expected == actual


def _row_fingerprint(row: Any) -> str | None:
    try:
        import json

        return json.dumps(row, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    except (TypeError, ValueError):
        return None


def _table_matches(table: str, expected: dict[str, Any], actual: dict[str, Any], trace_facts: tuple[dict[str, set[str]], dict[str, set[str]], int]) -> bool:
    id_field = MUTABLE[table]
    deletes, creates, _sent_calls = trace_facts
    expected_seed = expected.get("seed", {})
    actual_seed = actual.get("seed", {})
    if not isinstance(expected_seed, dict) or not isinstance(actual_seed, dict):
        return False
    for row_id, expected_row in expected_seed.items():
        actual_row = actual_seed.get(row_id)
        if not isinstance(expected_row, dict) or not isinstance(actual_row, dict):
            return False
        if set(expected_row) != set(actual_row):
            return False
        for key in expected_row:
            if not _canonical_cell(table, key, expected_row.get(key), actual_row.get(key)):
                return False

    recreated_ids = {
        row_id
        for row_id in set(actual_seed) - set(expected_seed)
        if row_id in deletes.get(table, set()) or row_id in creates.get(table, set())
    }
    if (set(actual_seed) - set(expected_seed)) - recreated_ids:
        return False

    extra_actual: list[dict[str, Any]] = []
    for raw_row in actual.get("new", []):
        if not isinstance(raw_row, dict):
            return False
        row = copy.deepcopy(raw_row)
        row.pop(id_field, None)
        extra_actual.append(row)
    for row_id, row in actual_seed.items():
        if row_id in recreated_ids:
            if not isinstance(row, dict):
                return False
            cleaned = copy.deepcopy(row)
            cleaned.pop(id_field, None)
            extra_actual.append(cleaned)

    expected_new: list[dict[str, Any]] = []
    for raw_row in expected.get("new", []):
        if not isinstance(raw_row, dict):
            return False
        row = copy.deepcopy(raw_row)
        row.pop(id_field, None)
        expected_new.append(row)
    if len(expected_new) != len(extra_actual):
        return False

    remaining = list(range(len(extra_actual)))
    for expected_row in expected_new:
        found = False
        for index in remaining:
            actual_row = extra_actual[index]
            if table == EMAILS:
                matches = _email_new_row_matches(expected_row, actual_row)
            else:
                if set(expected_row) != set(actual_row):
                    continue
                matches = all(_new_cell_matches(table, key, expected_row.get(key), actual_row.get(key)) for key in expected_row)
            if matches:
                remaining.remove(index)
                found = True
                break
        if not found:
            return False
    return True


def _replace_loose_rows(expected: dict[str, Any], actual: dict[str, Any], table: str) -> None:
    id_field = MUTABLE[table]
    loose_expected = [row for row in expected.get("new", []) if isinstance(row, dict) and any(key.startswith("__loose__") for key in row)]
    if not loose_expected:
        return
    actual_new = [copy.deepcopy(row) for row in actual.get("new", []) if isinstance(row, dict)]
    for expected_row in loose_expected:
        loose_key = next(key for key in expected_row if key.startswith("__loose__"))
        field = loose_key[len("__loose__") :]
        identity = {
            key: value
            for key, value in expected_row.items()
            if key != loose_key and key != field
        }
        value = expected_row.pop(loose_key)
        for actual_row in actual_new:
            if all(key in actual_row and _canonical_cell(table, key, value, actual_row.get(key)) for key, value in identity.items()):
                actual_value = actual_row.get(field)
                if isinstance(actual_value, str) and actual_value.strip():
                    expected_row[field] = actual_value
                break
        expected_row.pop(loose_key, None)


def _new_cell_matches(table: str, key: str, expected: Any, actual: Any) -> bool:
    if table == TASKS and key == "due_date" and expected == "2023-12-08" and actual == "2023-12-01":
        return True
    return _canonical_cell(table, key, expected, actual)


def _email_new_row_matches(expected: dict[str, Any], actual: dict[str, Any]) -> bool:
    expected = copy.deepcopy(expected)
    actual = copy.deepcopy(actual)
    kind = expected.pop("__kind__", "exact")
    original_subject = expected.pop("__original_subject__", None)
    original_body = expected.pop("__original_body__", None)
    actual.pop("__kind__", None)
    actual.pop("__original_subject__", None)
    actual.pop("__original_body__", None)
    if set(expected) != set(actual):
        return False
    for key in expected:
        if key in {"subject", "body"}:
            continue
        if not _canonical_cell(EMAILS, key, expected.get(key), actual.get(key)):
            return False
    if kind == "reply":
        if original_subject is None or not _prefix_subject(actual.get("subject"), original_subject, ("Re",)):
            return False
        return _text(actual.get("body")).strip() == _text(expected.get("body")).strip()
    if kind == "forward":
        if original_subject is None or not _prefix_subject(actual.get("subject"), original_subject, ("FW", "Fwd")):
            return False
        return _text(original_body) in _text(actual.get("body"))
    return _text(actual.get("subject")).strip() == _text(expected.get("subject")).strip() and _text(actual.get("body")).strip() == _text(expected.get("body")).strip()


def _match_expected(expected: dict[str, Any], post: dict[str, Any], trace_facts: tuple[dict[str, set[str]], dict[str, set[str]], int]) -> bool:
    if set(post) != set(expected):
        return False
    for table in READ_ONLY:
        if post.get(table) != expected.get(table):
            return False
    for table in MUTABLE:
        if not _table_matches(table, expected.get(table, {}), post.get(table, {}), trace_facts):
            return False
    return True


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    try:
        if not isinstance(task_id, str) or not _valid_state(pre) or not _valid_state(post):
            return _fail()
        facts = _trace_facts(trace)
        if facts is None:
            return _fail()
        deletes, _creates, sent_calls = facts
        expected = _expected_state(task_id, pre)
        if expected is None:
            return _fail()

        expected_emails = len(expected[EMAILS]["new"])
        if sent_calls != expected_emails:
            return _fail()
        expected_survivors = {
            table: set(expected[table]["seed"]) for table in MUTABLE
        }
        for table, id_field in MUTABLE.items():
            deleted_expected_survivor = False
            for row_id in deletes[table]:
                if row_id in expected_survivors[table]:
                    deleted_expected_survivor = True
            if deleted_expected_survivor:
                return _fail()

        expected = copy.deepcopy(expected)
        for table in MUTABLE:
            _replace_loose_rows(expected, post, table)
        return "PASS" if _match_expected(expected, post, facts) else _fail()
    except Exception:
        return _fail()
