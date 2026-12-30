"""Deterministic state verifier for the supplied workplace tool-use tasks."""

from __future__ import annotations

import datetime as dt
import json
import re
from collections import Counter
from typing import Any, Callable, Iterable


PASS = "PASS"
FAIL = "FAIL"

_SECTION_TABLES = {
    "calendar": "calendar_events",
    "crm": "crm_data",
    "email": "emails",
    "tasks": "project_tasks",
}
_ID_FIELDS = {
    "calendar_events": "event_id",
    "crm_data": "customer_id",
    "emails": "email_id",
    "project_tasks": "task_id",
}

_CURRENT_DATE = dt.date(2023, 11, 30)
_BUSINESS_START = dt.time(9, 0)
_BUSINESS_END = dt.time(18, 0)

_PEOPLE = {
    "akira": "akira.sato@atlas.com",
    "amir": "amir.ali@atlas.com",
    "anaya": "anaya.patel@atlas.com",
    "carlos": "carlos.rodriguez@atlas.com",
    "chenwei": "chenwei.zhang@atlas.com",
    "dmitri": "dmitri.ivanov@atlas.com",
    "fatima": "fatima.khan@atlas.com",
    "jinsoo": "jinsoo.kim@atlas.com",
    "kofi": "kofi.mensah@atlas.com",
    "leila": "leila.azizi@atlas.com",
    "lena": "lena.schmidt@atlas.com",
    "luis": "luis.ortiz@atlas.com",
    "nadia": "nadia.moreau@atlas.com",
    "nia": "nia.johnson@atlas.com",
    "olga": "olga.petrova@atlas.com",
    "raj": "raj.patel@atlas.com",
    "santiago": "santiago.martinez@atlas.com",
    "sofia": "sofia.santos@atlas.com",
    "yuki": "yuki.tanaka@atlas.com",
}


def _text(value: Any) -> str:
    if value is None:
        return ""
    if not isinstance(value, str):
        value = str(value)
    return re.sub(r"\s+", " ", value).strip().casefold()


def _same_text(left: Any, right: Any) -> bool:
    return _text(left) == _text(right)


def _as_dict(value: Any) -> dict[Any, Any]:
    return value if isinstance(value, dict) else {}


def _section(state: Any, section: str) -> Any:
    if not isinstance(state, dict):
        return None
    return state.get(section)


def _rows(section: Any, id_field: str) -> dict[str, dict[str, Any]]:
    if not isinstance(section, dict):
        return {}

    result: dict[str, dict[str, Any]] = {}
    seed = section.get("seed")
    if isinstance(seed, dict):
        for key, row in seed.items():
            if not isinstance(row, dict):
                return {}
            row_id = row.get(id_field, key)
            result[str(row_id)] = dict(row)
    elif seed is not None:
        return {}

    new_rows = section.get("new")
    if new_rows is None:
        return result
    if isinstance(new_rows, dict):
        for key, row in new_rows.items():
            if row is None:
                result.pop(str(key), None)
                continue
            if not isinstance(row, dict):
                return {}
            row_id = row.get(id_field, key)
            result[str(row_id)] = dict(row)
    elif isinstance(new_rows, list):
        for row in new_rows:
            if row is None:
                continue
            if not isinstance(row, dict):
                return {}
            row_id = row.get(id_field, row.get("id"))
            if row_id is None:
                return {}
            result[str(row_id)] = dict(row)
    else:
        return {}
    return result


def _all_rows(state: Any) -> dict[str, dict[str, dict[str, Any]]]:
    return {
        section: _rows(state.get(section), id_field)
        for section, id_field in _ID_FIELDS.items()
    }


def _valid_state(state: Any) -> bool:
    if not isinstance(state, dict):
        return False
    for section in _ID_FIELDS:
        value = state.get(section)
        if not isinstance(value, dict) or not isinstance(value.get("seed"), dict):
            return False
        new_rows = value.get("new")
        if new_rows is None:
            continue
        if isinstance(new_rows, list):
            if any(row is not None and not isinstance(row, dict) for row in new_rows):
                return False
        elif not isinstance(new_rows, dict):
            return False
    return True


def _row_diff(pre_rows: dict[str, dict[str, Any]], post_rows: dict[str, dict[str, Any]]) -> tuple[set[str], set[str], set[str]]:
    added = set(post_rows) - set(pre_rows)
    removed = set(pre_rows) - set(post_rows)
    changed = {
        row_id
        for row_id in set(pre_rows) & set(post_rows)
        if pre_rows[row_id] != post_rows[row_id]
    }
    return added, removed, changed


def _only_changed_sections(pre: Any, post: Any, allowed: Iterable[str]) -> bool:
    pre_rows = _all_rows(pre)
    post_rows = _all_rows(post)
    allowed = set(allowed)
    for section in pre_rows:
        if section in allowed:
            continue
        if pre_rows[section] != post_rows.get(section):
            return False
    return True


def _valid_success(trace: Any) -> list[dict[str, Any]]:
    if not isinstance(trace, list):
        return []
    return [
        call
        for call in trace
        if isinstance(call, dict) and call.get("ok") is True
    ]


def _call_arg(call: dict[str, Any], *names: str) -> Any:
    args = call.get("args")
    if not isinstance(args, dict):
        return None
    for name in names:
        if name in args and args[name] is not None:
            return args[name]
    return None


def _mutations(trace: Any, *tools: str) -> list[dict[str, Any]]:
    return [call for call in _valid_success(trace) if call.get("tool") in tools]


def _parse_dt(value: Any) -> dt.datetime | None:
    if not isinstance(value, str):
        return None
    try:
        return dt.datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return None


def _event_duration(row: dict[str, Any]) -> dt.timedelta:
    try:
        return dt.timedelta(minutes=int(str(row.get("duration", "0"))))
    except (TypeError, ValueError):
        return dt.timedelta()


def _free_slot_start(events: Iterable[dict[str, Any]], day: dt.date, minutes: int) -> dt.time:
    start = dt.datetime.combine(day, _BUSINESS_START)
    end = dt.datetime.combine(day, _BUSINESS_END)
    duration = dt.timedelta(minutes=minutes)
    busy = []
    for event in events:
        event_start = _parse_dt(event.get("event_start"))
        if event_start is None:
            continue
        event_end = event_start + _event_duration(event)
        busy.append((event_start, event_end))

    current = start
    while current + duration <= end:
        if all(current + duration <= busy_start or current >= busy_end for busy_start, busy_end in busy):
            return current.time()
        current += dt.timedelta(minutes=15)
    raise ValueError("no free slot")


def _events(state: Any) -> dict[str, dict[str, Any]]:
    return _rows(_section(state, "calendar_events"), "event_id")


def _emails(state: Any) -> dict[str, dict[str, Any]]:
    return _rows(_section(state, "emails"), "email_id")


def _crm(state: Any) -> dict[str, dict[str, Any]]:
    return _rows(_section(state, "crm_data"), "customer_id")


def _tasks(state: Any) -> dict[str, dict[str, Any]]:
    return _rows(_section(state, "project_tasks"), "task_id")


def _created_rows(pre_rows: dict[str, dict[str, Any]], post_rows: dict[str, dict[str, Any]]) -> dict[str, dict[str, Any]]:
    added, _, _ = _row_diff(pre_rows, post_rows)
    return {row_id: post_rows[row_id] for row_id in added}


def _changed_ids(pre_rows: dict[str, dict[str, Any]], post_rows: dict[str, dict[str, Any]]) -> set[str]:
    _, _, changed = _row_diff(pre_rows, post_rows)
    return changed


def _updated_field(
    pre_rows: dict[str, dict[str, Any]],
    post_rows: dict[str, dict[str, Any]],
    row_id: str,
    field: str,
    expected: Any,
) -> bool:
    if row_id not in pre_rows or row_id not in post_rows:
        return False
    if _changed_ids(pre_rows, post_rows) != {row_id}:
        return False
    return _same_text(post_rows[row_id].get(field), expected)


def _deleted_only(pre_rows: dict[str, dict[str, Any]], post_rows: dict[str, dict[str, Any]], ids: set[str]) -> bool:
    _, removed, _ = _row_diff(pre_rows, post_rows)
    return removed == ids


def _created_exact(
    pre_rows: dict[str, dict[str, Any]],
    post_rows: dict[str, dict[str, Any]],
    expected: dict[str, Any],
    text_fields: Iterable[str] = (),
) -> bool:
    created = _created_rows(pre_rows, post_rows)
    if len(created) != 1:
        return False
    row = next(iter(created.values()))
    for key, value in expected.items():
        if not _same_text(row.get(key), value):
            return False
    for key in text_fields:
        if _text(row.get(key)) != _text(expected[key]):
            return False
    return True


def _selected_event(rows: dict[str, dict[str, Any]], predicate: Callable[[dict[str, Any]], bool], latest: bool = False) -> str | None:
    matching = [row for row in rows.values() if predicate(row)]
    if not matching:
        return None
    if latest:
        return max(matching, key=lambda row: (_parse_dt(row.get("event_start")) or dt.datetime.min)).get("event_id")
    return min(matching, key=lambda row: (_parse_dt(row.get("event_start")) or dt.datetime.max)).get("event_id")


def _analytics_condition(trace: Any, tool: str, minimum: int | None, maximum: int | None, fallback: bool) -> bool:
    values: list[float] = []
    for call in _valid_success(trace):
        if call.get("tool") != tool:
            continue
        result = call.get("result")
        if isinstance(result, str):
            try:
                result = json.loads(result)
            except (json.JSONDecodeError, TypeError):
                pass
        if isinstance(result, dict):
            for value in result.values():
                try:
                    values.append(float(value))
                except (TypeError, ValueError):
                    pass
        else:
            try:
                values.append(float(result))
            except (TypeError, ValueError):
                pass
    if not values:
        return fallback
    if minimum is not None and any(value > minimum for value in values):
        return True
    if maximum is not None and any(value < maximum for value in values):
        return True
    return False


def _most_completed_front_end(tasks: dict[str, dict[str, Any]]) -> set[str]:
    counts: Counter[str] = Counter(
        _text(row.get("assigned_to_email"))
        for row in tasks.values()
        if _same_text(row.get("board"), "Front end") and _same_text(row.get("list_name"), "Completed")
    )
    if not counts:
        return set()
    best = max(counts.values())
    return {email for email, count in counts.items() if count == best}


def _email_window_deleted(
    pre_emails: dict[str, dict[str, Any]],
    post_emails: dict[str, dict[str, Any]],
    sender: str,
    first_date: dt.date,
) -> bool:
    target_ids = {
        email_id
        for email_id, row in pre_emails.items()
        if _same_text(row.get("inbox/outbox"), "inbox")
        and _text(row.get("sender/recipient")).startswith(sender)
        and (sent := _parse_dt(row.get("sent_datetime"))) is not None
        and sent.date() >= first_date
        and sent.date() <= _CURRENT_DATE
    }
    return _deleted_only(pre_emails, post_emails, target_ids)


def _matching_emails(
    emails: dict[str, dict[str, Any]],
    *,
    sender: str | None = None,
    subject: str | None = None,
    first_date: dt.date | None = None,
    last_date: dt.date | None = None,
) -> set[str]:
    result = set()
    for email_id, row in emails.items():
        if not _same_text(row.get("inbox/outbox"), "inbox"):
            continue
        if sender is not None and not _text(row.get("sender/recipient")).startswith(sender):
            continue
        if subject is not None and not _same_text(row.get("subject"), subject):
            continue
        sent = _parse_dt(row.get("sent_datetime"))
        if sent is None:
            continue
        if first_date is not None and sent.date() < first_date:
            continue
        if last_date is not None and sent.date() > last_date:
            continue
        result.add(email_id)
    return result


def _forward_evidence(
    trace: Any,
    pre_emails: dict[str, dict[str, Any]],
    post_emails: dict[str, dict[str, Any]],
    original_ids: set[str],
    recipient: str,
) -> bool:
    required = {(email_id, _text(recipient)) for email_id in original_ids}
    if not _created_rows(pre_emails, post_emails):
        return False
    for call in _mutations(trace, "email.forward_email", "email.send_email"):
        destination = _text(_call_arg(call, "recipient"))
        if destination != _text(recipient):
            continue
        email_id = _text(_call_arg(call, "email_id"))
        subject = _text(_call_arg(call, "subject"))
        body = _text(_call_arg(call, "body"))
        for original_id in original_ids:
            original = pre_emails.get(original_id, {})
            original_subject = _text(original.get("subject"))
            original_body = _text(original.get("body"))
            if (
                not email_id
                or email_id == _text(original_id)
                or (subject and original_subject and original_subject in subject)
                or (body and original_body and original_body in body)
            ):
                required.discard((original_id, destination))
    return not required


def _reply_evidence(
    trace: Any,
    pre_emails: dict[str, dict[str, Any]],
    post_emails: dict[str, dict[str, Any]],
    original_id: str,
    recipient: str,
    body: str,
) -> bool:
    original = pre_emails.get(original_id)
    if original is None:
        return False
    if not _created_rows(pre_emails, post_emails):
        return False
    for call in _mutations(trace, "email.reply_email", "email.send_email"):
        destination = _text(_call_arg(call, "recipient", "sender/recipient"))
        sent_body = _text(_call_arg(call, "body"))
        email_id = _text(_call_arg(call, "email_id"))
        if destination and destination != _text(recipient):
            continue
        if _text(sent_body) != _text(body):
            continue
        if call.get("tool") == "email.reply_email" and email_id and email_id != _text(original_id):
            continue
        return True
    return False


def _calendar_create_only(
    pre: Any,
    post: Any,
    *,
    event_name: str,
    participant: str,
    start: str,
    duration: str,
) -> bool:
    pre_rows = _rows(_section(pre, "calendar_events"), "event_id")
    post_rows = _rows(_section(post, "calendar_events"), "event_id")
    if not _only_changed_sections(pre, post, ["calendar_events"]):
        return False
    return _created_exact(
        pre_rows,
        post_rows,
        {
            "event_name": event_name,
            "participant_email": participant,
            "event_start": start,
            "duration": duration,
        },
    )


def _calendar_noop(pre: Any, post: Any) -> bool:
    return _only_changed_sections(pre, post, [])


def _calendar_delete_only(pre: Any, post: Any, ids: set[str]) -> bool:
    if not _only_changed_sections(pre, post, ["calendar_events"]):
        return False
    pre_rows = _rows(_section(pre, "calendar_events"), "event_id")
    post_rows = _rows(_section(post, "calendar_events"), "event_id")
    return _deleted_only(pre_rows, post_rows, ids)


def _calendar_update_only(pre: Any, post: Any, event_id: str, field: str, value: str) -> bool:
    if not _only_changed_sections(pre, post, ["calendar_events"]):
        return False
    pre_rows = _rows(_section(pre, "calendar_events"), "event_id")
    post_rows = _rows(_section(post, "calendar_events"), "event_id")
    return _updated_field(pre_rows, post_rows, event_id, field, value)


def _crm_update_only(pre: Any, post: Any, updates: dict[str, tuple[str, str]]) -> bool:
    if not _only_changed_sections(pre, post, ["crm_data"]):
        return False
    pre_rows = _rows(_section(pre, "crm_data"), "customer_id")
    post_rows = _rows(_section(post, "crm_data"), "customer_id")
    if _changed_ids(pre_rows, post_rows) != set(updates):
        return False
    return all(
        _same_text(post_rows[row_id].get(field), value)
        for row_id, (field, value) in updates.items()
    )


def _crm_delete_only(pre: Any, post: Any, ids: set[str]) -> bool:
    if not _only_changed_sections(pre, post, ["crm_data"]):
        return False
    pre_rows = _rows(_section(pre, "crm_data"), "customer_id")
    post_rows = _rows(_section(post, "crm_data"), "customer_id")
    return _deleted_only(pre_rows, post_rows, ids)


def _email_send_only(
    pre: Any,
    post: Any,
    recipient: str,
    subject: str,
    body: str,
) -> bool:
    if not _only_changed_sections(pre, post, ["emails"]):
        return False
    pre_emails = _emails(pre)
    post_emails = _emails(post)
    created = _created_rows(pre_emails, post_emails).values()
    return any(
        _same_text(row.get("inbox/outbox"), "outbox")
        and _same_text(row.get("sender/recipient"), recipient)
        and _same_text(row.get("subject"), subject)
        and _text(row.get("body")) == _text(body)
        for row in created
    )


def _task_create_only(
    pre: Any,
    post: Any,
    *,
    name: str,
    assignee: str,
    list_name: str,
    due_date: str,
    board: str,
) -> bool:
    if not _only_changed_sections(pre, post, ["project_tasks"]):
        return False
    pre_rows = _tasks(pre)
    post_rows = _tasks(post)
    return _created_exact(
        pre_rows,
        post_rows,
        {
            "task_name": name,
            "assigned_to_email": assignee,
            "list_name": list_name,
            "due_date": due_date,
            "board": board,
        },
    )


def _task_update_only(pre: Any, post: Any, updates: dict[str, tuple[str, str]]) -> bool:
    if not _only_changed_sections(pre, post, ["project_tasks"]):
        return False
    pre_rows = _tasks(pre)
    post_rows = _tasks(post)
    if _changed_ids(pre_rows, post_rows) != set(updates):
        return False
    return all(
        _same_text(post_rows[row_id].get(field), value)
        for row_id, (field, value) in updates.items()
    )


def _no_changes(pre: Any, post: Any) -> bool:
    return _only_changed_sections(pre, post, [])


def _calendar_events_named(events: dict[str, dict[str, Any]], phrase: str, since: dt.date | None = None) -> set[str]:
    result = set()
    for event_id, row in events.items():
        if not _same_text(row.get("event_name"), phrase):
            continue
        start = _parse_dt(row.get("event_start"))
        if start is None or (since is not None and start.date() < since):
            continue
        result.add(str(event_id))
    return result


def _last_week_dates() -> tuple[dt.date, dt.date]:
    sunday = _CURRENT_DATE - dt.timedelta(days=_CURRENT_DATE.weekday() + 1)
    return sunday - dt.timedelta(days=6), sunday


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    try:
        if not isinstance(task_id, str) or not isinstance(pre, dict) or not isinstance(post, dict):
            return FAIL
        if not _valid_state(pre) or not _valid_state(post):
            return FAIL
        if not isinstance(trace, list) or not all(isinstance(item, dict) for item in trace):
            return FAIL

        events_pre = _events(pre)
        emails_pre = _emails(pre)
        crm_pre = _crm(pre)
        tasks_pre = _tasks(pre)
        events_post = _events(post)
        emails_post = _emails(post)
        crm_post = _crm(post)
        tasks_post = _tasks(post)

        if task_id == "calendar/001":
            event_id = _selected_event(events_pre, lambda row: _parse_dt(row.get("event_start")) is not None and (_parse_dt(row.get("event_start")).date() == dt.date(2023, 12, 13)))
            return PASS if event_id and _calendar_delete_only(pre, post, {event_id}) else FAIL

        if task_id == "calendar/016":
            event_id = _selected_event(events_pre, lambda row: _parse_dt(row.get("event_start")) is not None and (_parse_dt(row.get("event_start")).date() == dt.date(2023, 12, 8)), latest=True)
            return PASS if event_id and _calendar_update_only(pre, post, event_id, "event_name", "Feedback Discussion") else FAIL

        if task_id == "calendar/021":
            event_id = _selected_event(events_pre, lambda row: _text(row.get("participant_email")) == _PEOPLE["yuki"] and _parse_dt(row.get("event_start")) is not None and (_parse_dt(row.get("event_start")).date() == dt.date(2023, 12, 4)))
            old = _parse_dt(events_pre[event_id]["event_start"]) if event_id else None
            new = old + dt.timedelta(minutes=90) if old else None
            return PASS if event_id and new and _calendar_update_only(pre, post, event_id, "event_start", new.strftime("%Y-%m-%d %H:%M:%S")) else FAIL

        if task_id == "calendar/030":
            ids = _calendar_events_named(events_pre, "Year-End Performance Assessment", _CURRENT_DATE)
            event_id = min(ids, key=lambda eid: _parse_dt(events_pre[eid]["event_start"]) or dt.datetime.max) if ids else None
            return PASS if event_id and _calendar_delete_only(pre, post, {event_id}) else FAIL

        if task_id == "calendar/038":
            ids = _calendar_events_named(events_pre, "Quarterly Sales Review", _CURRENT_DATE)
            event_id = min(ids, key=lambda eid: _parse_dt(events_pre[eid]["event_start"]) or dt.datetime.max) if ids else None
            return PASS if event_id and _calendar_delete_only(pre, post, {event_id}) else FAIL

        if task_id == "calendar/039":
            ids = _calendar_events_named(events_pre, "team evaluation", _CURRENT_DATE)
            event_id = min(ids, key=lambda eid: _parse_dt(events_pre[eid]["event_start"]) or dt.datetime.max) if ids else None
            return PASS if event_id and _calendar_delete_only(pre, post, {event_id}) else FAIL

        if task_id in {"calendar/060"}:
            sofia = _PEOPLE["sofia"]
            met_recently = any(
                _text(row.get("participant_email")) == sofia
                and (start := _parse_dt(row.get("event_start"))) is not None
                and dt.date(2023, 11, 27) <= start.date() <= dt.date(2023, 11, 30)
                for row in events_pre.values()
            )
            return PASS if met_recently and _calendar_noop(pre, post) else FAIL

        if task_id in {"calendar/064", "calendar/069"}:
            person = "amir" if task_id == "calendar/064" else "carlos"
            days = 4 if task_id == "calendar/064" else 7
            address = _PEOPLE[person]
            met_recently = any(
                _text(row.get("participant_email")) == address
                and (start := _parse_dt(row.get("event_start"))) is not None
                and dt.date(2023, 11, 30) - dt.timedelta(days=days) <= start.date() <= _CURRENT_DATE
                for row in events_pre.values()
            )
            if met_recently:
                return PASS if _calendar_noop(pre, post) else FAIL
            free_start = _free_slot_start(events_pre.values(), dt.date(2023, 12, 1), 30)
            return PASS if _calendar_create_only(
                pre, post,
                event_name="catch-up",
                participant=address,
                start=dt.datetime.combine(dt.date(2023, 12, 1), free_start).strftime("%Y-%m-%d %H:%M:%S"),
                duration="30",
            ) else FAIL

        if task_id == "calendar/071":
            ids = {
                event_id
                for event_id, row in events_pre.items()
                if (start := _parse_dt(row.get("event_start"))) is not None
                and start.date() == dt.date(2023, 12, 1)
                and start.time() < dt.time(12, 0)
            }
            return PASS if _calendar_delete_only(pre, post, ids) else FAIL

        if task_id == "calendar/078":
            ids = {
                event_id
                for event_id, row in events_pre.items()
                if (start := _parse_dt(row.get("event_start"))) is not None
                and start.date() == dt.date(2023, 12, 5)
                and start.time() > dt.time(15, 0)
            }
            return PASS if _calendar_delete_only(pre, post, ids) else FAIL

        if task_id == "calendar/093":
            ids = _calendar_events_named(events_pre, "Health & Wellness Expo", _CURRENT_DATE)
            return PASS if _calendar_delete_only(pre, post, ids) else FAIL

        if task_id in {"customer_relationship_manager/004", "customer_relationship_manager/008", "customer_relationship_manager/009"}:
            name = {"customer_relationship_manager/004": "Quinn Harris", "customer_relationship_manager/008": "Jordan Jones", "customer_relationship_manager/009": "Jamie Davis"}[task_id]
            matches = [row_id for row_id, row in crm_pre.items() if _same_text(row.get("customer_name"), name)]
            if len(matches) != 1:
                return FAIL
            return PASS if _crm_update_only(pre, post, {matches[0]: ("status", "Won" if task_id != "customer_relationship_manager/009" else "Lead")}) else FAIL

        if task_id == "customer_relationship_manager/019":
            matches = {row_id for row_id, row in crm_pre.items() if _same_text(row.get("customer_name"), "Jaden White")}
            return PASS if matches and _crm_delete_only(pre, post, matches) else FAIL

        if task_id == "customer_relationship_manager/039":
            matches = [row_id for row_id, row in crm_pre.items() if _same_text(row.get("customer_name"), "Jamie Martin")]
            if len(matches) != 1:
                return FAIL
            return PASS if _crm_update_only(pre, post, {matches[0]: ("assigned_to_email", _PEOPLE["sofia"])}) else FAIL

        if task_id in {"customer_relationship_manager/042", "customer_relationship_manager/047"}:
            source = _PEOPLE["nadia"] if task_id.endswith("042") else _PEOPLE["lena"]
            destination = _PEOPLE["lena"] if task_id.endswith("042") else _PEOPLE["sofia"]
            updates = {
                row_id: ("assigned_to_email", destination)
                for row_id, row in crm_pre.items()
                if _same_text(row.get("assigned_to_email"), source)
                and _same_text(row.get("product_interest"), "Training" if task_id.endswith("042") else "Services")
                and _same_text(row.get("status"), "Lead")
            }
            return PASS if _crm_update_only(pre, post, updates) else FAIL

        if task_id == "customer_relationship_manager/052":
            updates = {
                row_id: ("assigned_to_email", _PEOPLE["raj"])
                for row_id, row in crm_pre.items()
                if _same_text(row.get("assigned_to_email"), _PEOPLE["nadia"])
                and _same_text(row.get("product_interest"), "Consulting")
                and _same_text(row.get("status"), "Qualified")
            }
            return PASS if _crm_update_only(pre, post, updates) else FAIL

        if task_id == "customer_relationship_manager/063":
            matches = {
                row_id
                for row_id, row in crm_pre.items()
                if _same_text(row.get("assigned_to_email"), _PEOPLE["lena"])
                and _same_text(row.get("product_interest"), "Hardware")
                and _same_text(row.get("status"), "Qualified")
            }
            return PASS if _crm_delete_only(pre, post, matches) else FAIL

        if task_id in {"customer_relationship_manager/071", "customer_relationship_manager/077"}:
            threshold = _CURRENT_DATE - dt.timedelta(days=42)
            matches = {
                row_id
                for row_id, row in crm_pre.items()
                if _same_text(row.get("product_interest"), "Software")
                and _same_text(row.get("status"), "Proposal")
                and (last := _parse_dt(row.get("last_contact_date"))) is not None
                and last.date() <= threshold
            }
            return PASS if _crm_update_only(pre, post, {row_id: ("status", "Lost") for row_id in matches}) else FAIL

        if task_id == "customer_relationship_manager/078":
            threshold = _CURRENT_DATE - dt.timedelta(days=35)
            matches = {
                row_id
                for row_id, row in crm_pre.items()
                if _same_text(row.get("product_interest"), "Hardware")
                and _same_text(row.get("status"), "Proposal")
                and (last := _parse_dt(row.get("last_contact_date"))) is not None
                and last.date() <= threshold
            }
            return PASS if _crm_update_only(pre, post, {row_id: ("status", "Lost") for row_id in matches}) else FAIL

        if task_id == "email/014":
            return PASS if _email_window_deleted(emails_pre, emails_post, "nia", dt.date(2023, 11, 26)) else FAIL

        if task_id == "email/017":
            return PASS if _email_window_deleted(emails_pre, emails_post, "nadia", dt.date(2023, 11, 26)) else FAIL

        if task_id == "email/028":
            return PASS if _email_send_only(
                pre, post,
                _PEOPLE["dmitri"],
                "Update on Product Launch Analysis",
                "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam",
            ) else FAIL

        if task_id == "email/037":
            original_ids = _matching_emails(emails_pre, sender="raj", subject="Update on IT Systems Update Briefing")
            if not original_ids:
                return FAIL
            latest = max(original_ids, key=lambda eid: _parse_dt(emails_pre[eid].get("sent_datetime")) or dt.datetime.min)
            return PASS if (
                _only_changed_sections(pre, post, ["emails"])
                and _reply_evidence(trace, emails_pre, emails_post, latest, _PEOPLE["raj"], "Thanks for the update - I will get back to you tomorrow.")
            ) else FAIL

        if task_id == "email/049":
            first, last = _last_week_dates()
            original_ids = _matching_emails(emails_pre, sender="nia", subject="Update on introductory call", first_date=first, last_date=last)
            return PASS if (
                original_ids
                and _only_changed_sections(pre, post, ["emails"])
                and _forward_evidence(trace, emails_pre, emails_post, original_ids, _PEOPLE["carlos"])
            ) else FAIL

        if task_id in {"email/054", "email/056"}:
            subject = "Task Update on Add animation to form submission button" if task_id.endswith("054") else "Task Update on Design logo for blog"
            recipient = _PEOPLE["raj"] if task_id.endswith("054") else _PEOPLE["yuki"]
            original_ids = _matching_emails(emails_pre, subject=subject)
            if not original_ids:
                return FAIL
            latest = max(original_ids, key=lambda eid: _parse_dt(emails_pre[eid].get("sent_datetime")) or dt.datetime.min)
            return PASS if (
                _only_changed_sections(pre, post, ["emails"])
                and _forward_evidence(trace, emails_pre, emails_post, {latest}, recipient)
            ) else FAIL

        if task_id in {"email/068", "email/069"}:
            sender = "akira" if task_id.endswith("068") else "olga"
            recipient = _PEOPLE["anaya"] if task_id.endswith("068") else _PEOPLE["raj"]
            original_ids = _matching_emails(emails_pre, sender=sender)
            if not original_ids:
                return FAIL
            latest = max(original_ids, key=lambda eid: _parse_dt(emails_pre[eid].get("sent_datetime")) or dt.datetime.min)
            return PASS if (
                _only_changed_sections(pre, post, ["emails"])
                and _forward_evidence(trace, emails_pre, emails_post, {latest}, recipient)
            ) else FAIL

        if task_id == "email/072":
            original_ids = _matching_emails(emails_pre, subject="Update on IT Systems Update Briefing")
            if not original_ids:
                return FAIL
            latest = max(original_ids, key=lambda eid: _parse_dt(emails_pre[eid].get("sent_datetime")) or dt.datetime.min)
            return PASS if _only_changed_sections(pre, post, ["emails"]) and all(
                _forward_evidence(trace, emails_pre, emails_post, {latest}, recipient)
                for recipient in (_PEOPLE["dmitri"], _PEOPLE["yuki"])
            ) else FAIL

        if task_id in {"email/082", "email/086"}:
            sender = "chenwei" if task_id.endswith("082") else "amir"
            original_ids = _matching_emails(emails_pre, sender=sender)
            if not original_ids:
                return FAIL
            latest = max(original_ids, key=lambda eid: _parse_dt(emails_pre[eid].get("sent_datetime")) or dt.datetime.min)
            return PASS if (
                _only_changed_sections(pre, post, ["emails"])
                and _reply_evidence(trace, emails_pre, emails_post, latest, _PEOPLE[sender], "Got it, thank you!")
            ) else FAIL

        if task_id == "multi_domain/020":
            original_ids = _matching_emails(emails_pre, subject="Update on Supply Chain Enhancement Workshop", first_date=dt.date(2023, 10, 19), last_date=dt.date(2023, 10, 19))
            if len(original_ids) != 1:
                return FAIL
            sender = _text(next(emails_pre[eid].get("sender/recipient") for eid in original_ids))
            return PASS if _calendar_create_only(
                pre, post,
                event_name="Update on Supply Chain Enhancement Workshop",
                participant=sender,
                start="2023-12-11 12:00:00",
                duration="90",
            ) else FAIL

        if task_id == "multi_domain/044":
            yuki = _PEOPLE["yuki"]
            has_recent_email = any(
                _text(row.get("inbox/outbox")) == "inbox"
                and _text(row.get("sender/recipient")) == yuki
                and (sent := _parse_dt(row.get("sent_datetime"))) is not None
                and sent.date() >= dt.date(2023, 11, 29)
                and sent.date() <= _CURRENT_DATE
                for row in emails_pre.values()
            )
            if has_recent_email:
                return PASS if _no_changes(pre, post) else FAIL
            return PASS if _calendar_create_only(
                pre, post,
                event_name="Catch up with yuki",
                participant=yuki,
                start="2023-12-01 15:30:00",
                duration="30",
            ) else FAIL

        if task_id in {"multi_domain/051", "multi_domain/056"}:
            person = "fatima" if task_id.endswith("051") else "yuki"
            address = _PEOPLE[person]
            last_meeting = max(
                (
                    start
                    for row in events_pre.values()
                    if _text(row.get("participant_email")) == address
                    and (start := _parse_dt(row.get("event_start"))) is not None
                    and start <= dt.datetime.combine(_CURRENT_DATE, dt.time.min)
                ),
                default=None,
            )
            if last_meeting is not None and (_CURRENT_DATE - last_meeting.date()).days <= 10:
                return PASS if _no_changes(pre, post) else FAIL
            return PASS if _email_send_only(
                pre, post,
                address,
                "Catch up soon?",
                "We haven't caught up in a while - can you send some availability over next week?",
            ) else FAIL

        if task_id in {"multi_domain/071", "multi_domain/084", "multi_domain/089"}:
            person = "kofi" if task_id.endswith("071") else "olga" if task_id.endswith("084") else "carlos"
            address = _PEOPLE[person]
            overdue = any(
                _text(row.get("assigned_to_email")) == address
                and not _same_text(row.get("list_name"), "Completed")
                and (due := _parse_dt(row.get("due_date"))) is not None
                and due.date() < _CURRENT_DATE
                for row in tasks_pre.values()
            )
            if not overdue:
                return PASS if _no_changes(pre, post) else FAIL
            if task_id == "multi_domain/071":
                return PASS if _email_send_only(
                    pre, post,
                    address,
                    "Overdue tasks",
                    "You have a few overdue tasks - can you update me on them?",
                ) else FAIL
            free_start = _free_slot_start(events_pre.values(), dt.date(2023, 12, 1), 30)
            return PASS if _calendar_create_only(
                pre, post,
                event_name="Catch up on overdue tasks",
                participant=address,
                start=dt.datetime.combine(dt.date(2023, 12, 1), free_start).strftime("%Y-%m-%d %H:%M:%S"),
                duration="30",
            ) else FAIL

        if task_id == "multi_domain/096":
            condition = _analytics_condition(trace, "analytics.get_average_session_duration", maximum=41, minimum=None, fallback=True)
            if not condition:
                return PASS if _no_changes(pre, post) else FAIL
            return PASS if _email_send_only(
                pre, post,
                "jinsoo.kim@atlas.com",
                "Update on average session duration",
                "I noticed average session duration was less than 41 - can you update me?",
            ) else FAIL

        if task_id == "multi_domain/109":
            condition = _analytics_condition(trace, "analytics.engaged_users_count", maximum=1, minimum=None, fallback=True)
            if not condition:
                return PASS if _no_changes(pre, post) else FAIL
            free_start = _free_slot_start(events_pre.values(), dt.date(2023, 12, 1), 30)
            return PASS if _calendar_create_only(
                pre, post,
                event_name="Discuss engaged users",
                participant=_PEOPLE["nadia"],
                start=dt.datetime.combine(dt.date(2023, 12, 1), free_start).strftime("%Y-%m-%d %H:%M:%S"),
                duration="30",
            ) else FAIL

        if task_id in {"multi_domain/120", "multi_domain/121"}:
            if task_id.endswith("120"):
                condition = _analytics_condition(trace, "analytics.get_average_session_duration", minimum=19, maximum=None, fallback=True)
            else:
                condition = _analytics_condition(trace, "analytics.get_average_session_duration", minimum=41, maximum=None, fallback=True)
            if not condition:
                return PASS if _no_changes(pre, post) else FAIL
            assignees = _most_completed_front_end(tasks_pre)
            if len(assignees) != 1:
                return FAIL
            return PASS if _task_create_only(
                pre, post,
                name="Improve average session duration",
                assignee=next(iter(assignees)),
                list_name="Backlog",
                due_date="2023-12-08",
                board="Front end",
            ) else FAIL

        if task_id == "multi_domain/201":
            condition = _analytics_condition(trace, "analytics.total_visits_count", minimum=3, maximum=None, fallback=True)
            if condition:
                if not _only_changed_sections(pre, post, ["calendar_events", "project_tasks"]):
                    return FAIL
                task_ok = _task_create_only(
                    {"project_tasks": pre.get("project_tasks")},
                    {"project_tasks": post.get("project_tasks")},
                    name="Improve total visits",
                    assignee=_PEOPLE["kofi"],
                    list_name="Backlog",
                    due_date="2023-12-08",
                    board="Front end",
                )
                free_start = _free_slot_start(events_pre.values(), dt.date(2023, 12, 1), 30)
                meeting_ok = _calendar_create_only(
                    {"calendar_events": pre.get("calendar_events")},
                    {"calendar_events": post.get("calendar_events")},
                    event_name="Discuss total visits",
                    participant=_PEOPLE["kofi"],
                    start=dt.datetime.combine(dt.date(2023, 12, 1), free_start).strftime("%Y-%m-%d %H:%M:%S"),
                    duration="30",
                )
                return PASS if task_ok and meeting_ok else FAIL

            if not _only_changed_sections(pre, post, ["crm_data", "emails"]):
                return FAIL
            email_ok = _email_send_only(
                {"emails": pre.get("emails")},
                {"emails": post.get("emails")},
                _PEOPLE["kofi"],
                "New leads for you",
                "total visits looks good, so there are new leads for you",
            )
            leads = {
                row_id: ("assigned_to_email", _PEOPLE["kofi"])
                for row_id, row in crm_pre.items()
                if _same_text(row.get("assigned_to_email"), _PEOPLE["sofia"]) and _same_text(row.get("status"), "Lead")
            }
            crm_ok = _crm_update_only(
                {"crm_data": pre.get("crm_data")},
                {"crm_data": post.get("crm_data")},
                leads,
            )
            return PASS if email_ok and crm_ok else FAIL

        if task_id in {"project_management/012", "project_management/019"}:
            if task_id.endswith("012"):
                return PASS if _task_create_only(
                    pre, post,
                    name="Create wireframe for dashboard",
                    assignee=_PEOPLE["jinsoo"],
                    list_name="Backlog",
                    due_date="2023-12-04",
                    board="Front end",
                ) else FAIL
            return PASS if _task_create_only(
                pre, post,
                name="Fix bug in user authentication module",
                assignee=_PEOPLE["yuki"],
                list_name="Backlog",
                due_date="2023-12-06",
                board="Front end",
            ) else FAIL

        if task_id in {"project_management/033", "project_management/034", "project_management/035"}:
            person = "fatima" if task_id != "project_management/034" else "luis"
            address = _PEOPLE[person]
            updates = {
                row_id: ("list_name", "Completed")
                for row_id, row in tasks_pre.items()
                if _text(row.get("assigned_to_email")) == _text(address)
                and _same_text(row.get("list_name"), "In Review")
            }
            return PASS if _task_update_only(pre, post, updates) else FAIL

        if task_id in {"project_management/045", "project_management/048"}:
            source = _PEOPLE["santiago"] if task_id.endswith("045") else _PEOPLE["chenwei"]
            destination = _PEOPLE["leila"] if task_id.endswith("045") else _PEOPLE["yuki"]
            updates = {
                row_id: ("assigned_to_email", destination)
                for row_id, row in tasks_pre.items()
                if _text(row.get("assigned_to_email")) == _text(source)
                and _same_text(row.get("list_name"), "In Progress")
            }
            return PASS if _task_update_only(pre, post, updates) else FAIL

        if task_id in {"project_management/054", "project_management/058"}:
            address = _PEOPLE["jinsoo"] if task_id.endswith("054") else _PEOPLE["santiago"]
            updates = {
                row_id: ("list_name", "Backlog")
                for row_id, row in tasks_pre.items()
                if _text(row.get("assigned_to_email")) == _text(address)
                and _same_text(row.get("list_name"), "In Progress")
            }
            return PASS if _task_update_only(pre, post, updates) else FAIL

        if task_id in {"project_management/072", "project_management/073", "project_management/078"}:
            source = "nia" if task_id.endswith("072") else "anaya" if task_id.endswith("073") else "fatima"
            destination = "olga" if task_id.endswith("072") else "nia" if task_id.endswith("073") else "kofi"
            source_email = _PEOPLE[source]
            destination_email = _PEOPLE[destination]
            candidates = [
                row_id
                for row_id, row in tasks_pre.items()
                if _text(row.get("assigned_to_email")) == _text(source_email)
                and not _same_text(row.get("list_name"), "Completed")
                and (due := _parse_dt(row.get("due_date"))) is not None
            ]
            if not candidates:
                candidates = [
                    row_id
                    for row_id, row in tasks_pre.items()
                    if _text(row.get("assigned_to_email")) == _text(source_email)
                    and (due := _parse_dt(row.get("due_date"))) is not None
                ]
            if not candidates:
                return FAIL
            urgent_date = min(_parse_dt(tasks_pre[row_id]["due_date"]).date() for row_id in candidates)
            urgent_ids = {
                row_id
                for row_id in candidates
                if _parse_dt(tasks_pre[row_id]["due_date"]).date() == urgent_date
            }
            if len(urgent_ids) != 1:
                return FAIL
            return PASS if _task_update_only(pre, post, {next(iter(urgent_ids)): ("assigned_to_email", destination_email)}) else FAIL

        return FAIL
    except Exception:
        return FAIL
