"""Verifier for the tool-use workplace environment.

Public entry point::

    verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

The implementation is deliberately self contained (standard library only,
no I/O) and never raises: every unexpected input is treated as a failure.
"""

from __future__ import annotations

import ast
import json
import re
from datetime import date, datetime, time, timedelta

# ---------------------------------------------------------------------------
# Constants / small utilities
# ---------------------------------------------------------------------------

# Every task in this suite is issued at the following instant.
NOW = datetime(2023, 11, 30, 0, 0, 0)
TODAY = NOW.date()

WORK_START = time(9, 0)
WORK_END = time(18, 0)

TABLE_IDS = {
    "calendar_events": "event_id",
    "crm_data": "customer_id",
    "emails": "email_id",
    "project_tasks": "task_id",
}

DEFAULT_COLUMNS = {
    "calendar_events": [
        "event_id", "event_name", "participant_email", "event_start", "duration"
    ],
    "crm_data": [
        "customer_id", "assigned_to_email", "customer_name", "customer_email",
        "customer_phone", "last_contact_date", "product_interest", "status",
        "follow_up_by", "notes",
    ],
    "emails": [
        "email_id", "inbox/outbox", "sender/recipient", "subject",
        "sent_datetime", "body",
    ],
    "project_tasks": [
        "task_id", "task_name", "assigned_to_email", "list_name", "due_date",
        "board",
    ],
}


def _parse_dt(value):
    """Best-effort parse of a datetime value.  Returns None on failure."""
    if isinstance(value, datetime):
        return value
    if isinstance(value, date):
        return datetime(value.year, value.month, value.day)
    if not isinstance(value, str):
        return None
    text = value.strip()
    if not text:
        return None
    for fmt in (
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d %H:%M",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%dT%H:%M",
        "%Y-%m-%d",
        "%Y/%m/%d %H:%M:%S",
        "%Y/%m/%d",
    ):
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00")).replace(tzinfo=None)
    except ValueError:
        return None


def _parse_date(value):
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    parsed = _parse_dt(value)
    return parsed.date() if parsed else None


def _to_float(value):
    if isinstance(value, bool):
        return 1.0 if value else 0.0
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        try:
            return float(text)
        except ValueError:
            return None
    return None


def _norm(value):
    """Canonical scalar used for tolerant text comparisons."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return str(value)
    text = str(value).strip().lower()
    text = text.replace("\u2019", "'").replace("\u2018", "'")
    # Seed data encodes line breaks as the literal two characters "\n".
    text = text.replace("\\r\\n", " ").replace("\\n", " ")
    text = text.replace("\\r", " ").replace("\\t", " ")
    text = re.sub(r"\s+", " ", text)
    return text


def _field_eq(left, right):
    """Tolerant equality for a single field."""
    if left is None and right is None:
        return True
    left_num = _to_float(left)
    right_num = _to_float(right)
    if left_num is not None and right_num is not None:
        return abs(left_num - right_num) < 1e-9
    return _norm(left) == _norm(right)


def _dt_eq(left, right):
    left_dt = _parse_dt(left)
    right_dt = _parse_dt(right)
    if left_dt is not None and right_dt is not None:
        return left_dt == right_dt
    return _field_eq(left, right)


DATE_FIELDS = {
    "event_start", "sent_datetime", "due_date", "last_contact_date",
    "follow_up_by",
}


def _value_eq(field, left, right):
    if field in DATE_FIELDS:
        left_dt = _parse_dt(left)
        right_dt = _parse_dt(right)
        if left_dt is not None and right_dt is not None:
            return left_dt == right_dt
    return _field_eq(left, right)


def _is_date_key(value):
    return isinstance(value, str) and re.fullmatch(
        r"\d{4}-\d{2}-\d{2}", value.strip()
    ) is not None


def _truthy(value):
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    if isinstance(value, str):
        return value.strip().lower() in {"true", "1", "yes", "y", "t"}
    return bool(value)


def _looks_like_record(mapping, id_field):
    if not isinstance(mapping, dict):
        return False
    if id_field in mapping and not isinstance(mapping.get(id_field), dict):
        return True
    # A record has at least a few of its scalar fields directly.
    return False


def _record_is_deleted(record):
    if not isinstance(record, dict):
        return True
    if record is None:
        return True
    for key in ("deleted", "is_deleted", "removed", "is_removed", "deleted_at", "deletedAt"):
        if key in record and _truthy(record.get(key)):
            return True
    action = record.get("action") or record.get("op") or record.get("operation")
    if isinstance(action, str) and action.strip().lower() in {
        "delete", "deleted", "remove", "removed"
    }:
        return True
    return False


def _copy_record(record):
    return dict(record)


def _coerce_record(record, columns=None):
    if isinstance(record, dict):
        return record
    if isinstance(record, (list, tuple)) and columns:
        return {str(col): value for col, value in zip(columns, record)}
    return None


def _merge_source(rows, source, id_field, prefix, columns=None):
    """Merge one of the ``seed`` / ``new`` containers into ``rows``."""
    if source is None:
        return

    if isinstance(source, dict):
        if _looks_like_record(source, id_field):
            items = [(source.get(id_field, f"__auto_{prefix}"), source)]
        else:
            items = list(source.items())
        for key, record in items:
            if record is None:
                rows.pop(str(key), None)
                continue
            record = _coerce_record(record, columns)
            if record is None:
                continue
            if _record_is_deleted(record):
                rid = record.get(id_field, key)
                if rid is not None:
                    rows.pop(str(rid), None)
                continue
            rid = record.get(id_field)
            if rid is None:
                rid = key
            rid = str(rid)
            if rid in rows:
                rows[rid].update(record)
            else:
                rows[rid] = _copy_record(record)
        return

    if isinstance(source, list):
        for index, record in enumerate(source):
            if record is None:
                continue
            record = _coerce_record(record, columns)
            if record is None:
                continue
            for payload_key in ("record", "data", "row", "values"):
                payload = record.get(payload_key)
                if isinstance(payload, dict):
                    merged = dict(payload)
                    for key, value in record.items():
                        if key != payload_key:
                            merged.setdefault(key, value)
                    record = merged
                    break
            action = record.get("action") or record.get("op") or record.get("operation")
            action = action.strip().lower() if isinstance(action, str) else ""
            rid = record.get(id_field)
            if rid is None:
                rid = record.get("id")
            if action in {"delete", "deleted", "remove", "removed"}:
                if rid is not None:
                    rows.pop(str(rid), None)
                continue
            if _record_is_deleted(record):
                if rid is not None:
                    rows.pop(str(rid), None)
                continue
            if action in {"update", "updated", "set"} and rid is not None:
                rid = str(rid)
                if rid in rows:
                    fields = record.get("fields")
                    if isinstance(fields, dict):
                        rows[rid].update(fields)
                    elif "field" in record:
                        rows[rid][str(record["field"])] = record.get(
                            "new_value", record.get("value")
                        )
                    else:
                        rows[rid].update(
                            {k: v for k, v in record.items()
                             if k not in {"action", "op", "operation", "id", id_field}}
                        )
                continue
            if rid is None:
                rid = f"__auto_{prefix}_{index}"
            rid = str(rid)
            if rid in rows:
                rows[rid].update(record)
            else:
                rows[rid] = _copy_record(record)
        return


def _table_container(state, table_name):
    if not isinstance(state, dict):
        return None
    table = state.get(table_name)
    if isinstance(table, dict):
        return table
    # Permit passing a bare table instead of the whole state.
    if any(key in state for key in ("seed", "new", "columns")):
        return state
    return None


def _rows(state, table_name):
    """Return an effective ``id -> record`` mapping for one table."""
    table = _table_container(state, table_name)
    if not isinstance(table, dict):
        return {}
    id_field = TABLE_IDS.get(table_name, "id")
    if not any(key in table for key in ("seed", "new", "columns")):
        # A plain id -> record map.
        rows = {}
        _merge_source(rows, table, id_field, "plain", _columns(state, table_name))
        return rows

    columns = _columns(state, table_name)
    rows = {}
    _merge_source(rows, table.get("seed"), id_field, "seed", columns)
    new_source = table.get("new")
    action_map = None
    if isinstance(new_source, dict):
        lowered = {str(k).lower(): v for k, v in new_source.items()}
        action_keys = {
            "create", "created", "add", "added",
            "update", "updated",
            "delete", "deleted", "remove", "removed",
        }
        if any(key in action_keys for key in lowered):
            action_map = lowered
    if action_map is not None:
        for key in ("create", "created", "add", "added", "update", "updated"):
            if key in action_map:
                _merge_source(rows, action_map[key], id_field, key, columns)
        for key in ("delete", "deleted", "remove", "removed"):
            values = action_map.get(key)
            if isinstance(values, dict):
                values = list(values)
            if isinstance(values, list):
                for item in values:
                    if isinstance(item, dict):
                        rid = item.get(id_field, item.get("id"))
                        if rid is not None:
                            rows.pop(str(rid), None)
                    elif item is not None:
                        rows.pop(str(item), None)
    else:
        _merge_source(rows, new_source, id_field, "new", columns)
    for key in ("deleted", "removed", "deletions"):
        extra = table.get(key)
        if isinstance(extra, dict):
            for rid in extra:
                rows.pop(str(rid), None)
        elif isinstance(extra, list):
            for item in extra:
                if isinstance(item, dict):
                    rid = item.get(id_field, item.get("id"))
                else:
                    rid = item
                if rid is not None:
                    rows.pop(str(rid), None)
    return rows


def _columns(state, table_name):
    table = _table_container(state, table_name)
    if isinstance(table, dict):
        cols = table.get("columns")
        if isinstance(cols, list) and cols:
            return [str(c) for c in cols]
    return list(DEFAULT_COLUMNS.get(table_name, []))


def _same_record(pre_record, post_record, columns, ignore_fields=None):
    ignore_fields = ignore_fields or set()
    for field in columns:
        if field in ignore_fields:
            continue
        if not _value_eq(field, pre_record.get(field), post_record.get(field)):
            return False
    return True


def _check_state(
    pre,
    post,
    table_name,
    expected_updates=None,
    expected_deletions=None,
    added_predicates=None,
    require_same_added_count=True,
):
    """Validate the transition of a single table.

    expected_updates: {record_id: {field: expected_value}}
    expected_deletions: iterable of record_id
    added_predicates: list of callables; each must be matched by one new row.
    """
    expected_updates = expected_updates or {}
    expected_deletions = {str(x) for x in (expected_deletions or set())}
    added_predicates = list(added_predicates or [])

    pre_rows = _rows(pre, table_name)
    post_rows = _rows(post, table_name)
    columns = _columns(pre, table_name)

    pre_ids = set(pre_rows)
    post_ids = set(post_rows)

    removed = pre_ids - post_ids
    added = post_ids - pre_ids

    if removed != expected_deletions:
        return False

    # All expected updates must have happened exactly as specified.
    for rid, fields in expected_updates.items():
        rid = str(rid)
        record = post_rows.get(rid)
        if not isinstance(record, dict):
            return False
        for field, value in fields.items():
            if not _value_eq(field, record.get(field), value):
                return False

    # Nothing else may have been modified.
    for rid in pre_ids & post_ids:
        ignore = set(expected_updates.get(rid, {}))
        if not _same_record(pre_rows[rid], post_rows[rid], columns, ignore):
            return False

    # Validate added rows.
    added_records = [post_rows[rid] for rid in sorted(added)]
    if not added_predicates:
        if added_records:
            return False
    else:
        if require_same_added_count and len(added_records) != len(added_predicates):
            return False
        if len(added_records) < len(added_predicates) and require_same_added_count:
            return False
        remaining = list(added_records)
        for predicate in added_predicates:
            match_index = None
            for idx, record in enumerate(remaining):
                try:
                    if predicate(record):
                        match_index = idx
                        break
                except Exception:
                    continue
            if match_index is None:
                return False
            remaining.pop(match_index)
        if remaining:
            return False
    return True


# ---------------------------------------------------------------------------
# Employee / email resolution
# ---------------------------------------------------------------------------

def _gather_addresses(state):
    addresses = set()
    for table_name in ("emails", "crm_data", "project_tasks", "calendar_events"):
        for record in _rows(state, table_name).values():
            for field in ("sender/recipient", "assigned_to_email", "participant_email"):
                value = record.get(field)
                if isinstance(value, str) and "@" in value:
                    addresses.add(value.strip().lower())
    directory = state.get("directory_emails") if isinstance(state, dict) else None
    if isinstance(directory, dict):
        rows = directory.get("rows")
        if isinstance(rows, list):
            for record in rows:
                if isinstance(record, dict):
                    for field in ("email", "email_address", "work_email"):
                        value = record.get(field)
                        if isinstance(value, str) and "@" in value:
                            addresses.add(value.strip().lower())
    return addresses


def _employee_map(state):
    mapping = {}
    addresses = sorted(
        _gather_addresses(state),
        key=lambda address: (0 if address.endswith("@atlas.com") else 1, address),
    )
    for address in addresses:
        local = address.split("@", 1)[0]
        first = local.split(".")[0]
        mapping.setdefault(first, address)
        mapping.setdefault(local, address)
        # Also allow "first.last" with underscores etc.
        mapping.setdefault(local.replace("_", "."), address)
    return mapping


def _resolve_person(name, employee_map):
    if not isinstance(name, str):
        return None
    text = name.strip()
    if "@" in text:
        return text.lower()
    key = text.lower().replace(".", " ").strip()
    if key in employee_map:
        return employee_map[key]
    first = key.split()[0] if key else ""
    return employee_map.get(first)


# ---------------------------------------------------------------------------
# Calendar helpers
# ---------------------------------------------------------------------------

def _events(state):
    return _rows(state, "calendar_events")


def _event_start(record):
    return _parse_dt(record.get("event_start"))


def _events_on(records, day):
    result = []
    for rid, record in records.items():
        start = _event_start(record)
        if start is not None and start.date() == day:
            result.append(record)
    result.sort(key=lambda r: (_event_start(r), str(r.get("event_id", ""))))
    return result


def _next_event(records, predicate):
    candidates = []
    for record in records.values():
        start = _event_start(record)
        if start is None or start <= NOW:
            continue
        try:
            if predicate(record):
                candidates.append(record)
        except Exception:
            continue
    candidates.sort(key=lambda r: (_event_start(r), str(r.get("event_id", ""))))
    return candidates[0] if candidates else None


def _event_name_contains(record, needle):
    return _norm(needle) in _norm(record.get("event_name"))


def _event_name_equals(record, needle):
    return _norm(record.get("event_name")) == _norm(needle)


def _overlaps(start, duration_minutes, other_start, other_duration_minutes):
    end = start + timedelta(minutes=duration_minutes)
    other_end = other_start + timedelta(minutes=other_duration_minutes)
    return start < other_end and other_start < end


def _first_free_slot(records, earliest_day, duration_minutes):
    """Earliest working-hours slot on/after ``earliest_day``.

    Slots are scanned at one-minute resolution between 09:00 and 18:00; an
    existing event blocks any slot it overlaps.  Weekend days are skipped.
    Returns a datetime or None.
    """
    day = earliest_day
    for _ in range(0, 366):
        if day.weekday() < 5:
            cursor = datetime.combine(day, WORK_START)
            limit = datetime.combine(day, WORK_END)
            busy = []
            for record in records.values():
                start = _event_start(record)
                if start is None or start.date() != day:
                    continue
                duration = _to_float(record.get("duration")) or 0
                busy.append((start, start + timedelta(minutes=duration)))
            busy.sort()
            while cursor + timedelta(minutes=duration_minutes) <= limit:
                clash = False
                finish = cursor + timedelta(minutes=duration_minutes)
                for busy_start, busy_end in busy:
                    if cursor < busy_end and busy_start < finish:
                        cursor = busy_end
                        clash = True
                        break
                if not clash:
                    return cursor
        day = day + timedelta(days=1)
    return None


def _event_predicate(name, participant, start, duration):
    def predicate(record):
        if not _field_eq(record.get("participant_email"), participant):
            return False
        if not _dt_eq(record.get("event_start"), start):
            return False
        if not _field_eq(record.get("duration"), duration):
            return False
        if name is not None and not _event_name_equals(record, name):
            return False
        return True
    return predicate


def _within_business_hours(start, duration):
    if not isinstance(start, datetime):
        return False
    if start.time() < WORK_START:
        return False
    end = start + timedelta(minutes=duration)
    if end.date() != start.date():
        return False
    return end.time() <= WORK_END


def _check_event_created(pre, post, name, participant, start, duration):
    if not _within_business_hours(start, duration):
        return False
    return _check_state(
        pre,
        post,
        "calendar_events",
        added_predicates=[_event_predicate(name, participant, start, duration)],
    )


# ---------------------------------------------------------------------------
# Email helpers
# ---------------------------------------------------------------------------

def _emails(state):
    return _rows(state, "emails")


def _email_sent(record):
    return _parse_dt(record.get("sent_datetime"))


def _is_inbox(record):
    text = _norm(record.get("inbox/outbox"))
    return text in {"inbox", "received", "in", "incoming", "inbound"}


def _is_outbox(record):
    text = _norm(record.get("inbox/outbox"))
    return text in {"outbox", "sent", "out", "outgoing", "outbound"}


def _sender_matches(record, address):
    return _field_eq(record.get("sender/recipient"), address)


def _subject_equals(record, subject):
    return _norm(record.get("subject")) == _norm(subject)


def _subject_contains(record, subject):
    return _norm(subject) in _norm(record.get("subject"))


def _body_contains(record, text):
    return _norm(text) in _norm(record.get("body"))


def _latest_email(candidates):
    candidates = [c for c in candidates if _email_sent(c) is not None]
    if not candidates:
        return None
    candidates.sort(key=lambda r: (_email_sent(r), str(r.get("email_id", ""))))
    return candidates[-1]


def _new_emails(pre, post):
    pre_rows = _emails(pre)
    post_rows = _emails(post)
    return [post_rows[rid] for rid in post_rows if rid not in pre_rows]


def _email_outbox_predicate(recipient, subject=None, subject_contains=None,
                            body=None, body_contains=None, body_contains_any=None,
                            subject_or_body_reference=None):
    def predicate(record):
        if not _is_outbox(record):
            return False
        if not _field_eq(record.get("sender/recipient"), recipient):
            return False
        if subject is not None and not _subject_equals(record, subject):
            return False
        if subject_contains is not None and not _subject_contains(record, subject_contains):
            return False
        if body is not None and _norm(record.get("body")) != _norm(body):
            return False
        if body_contains is not None and not _body_contains(record, body_contains):
            return False
        if body_contains_any is not None:
            if not any(_body_contains(record, snippet) for snippet in body_contains_any):
                return False
        if subject_or_body_reference is not None:
            if not (_subject_contains(record, subject_or_body_reference)
                    or _body_contains(record, subject_or_body_reference)):
                return False
        return True
    return predicate


def _trace_entries(trace):
    if not isinstance(trace, list):
        return []
    return [entry for entry in trace if isinstance(entry, dict)]


def _trace_calls(trace, tool_names):
    if isinstance(tool_names, str):
        tool_names = {tool_names}
    else:
        tool_names = {str(name).lower() for name in tool_names}
    calls = []
    for entry in _trace_entries(trace):
        tool = entry.get("tool")
        if isinstance(tool, str) and tool.lower() in tool_names:
            if entry.get("ok") is False:
                continue
            calls.append(entry)
    return calls


def _trace_arg(entry, *names):
    args = entry.get("args")
    if not isinstance(args, dict):
        return None
    for name in names:
        if name in args:
            return args.get(name)
    lowered = {str(k).lower(): v for k, v in args.items()}
    for name in names:
        if name.lower() in lowered:
            return lowered[name.lower()]
    return None


def _trace_source_status(trace, tools, recipient, candidate_ids):
    """Whether the trace proves the correct source was used.

    Returns True when a relevant call references an acceptable source,
    False when relevant calls exist but none references an acceptable source,
    and None when the trace has no usable evidence.
    """
    calls = _trace_calls(trace, tools)
    relevant = []
    for entry in calls:
        arg_recipient = _trace_arg(entry, "recipient", "recipient_email", "to", "email")
        # reply_email has no recipient argument; its recipient is implied by
        # the source message, so an absent argument still counts as relevant.
        if (recipient is not None and arg_recipient is not None
                and not _field_eq(arg_recipient, recipient)):
            continue
        relevant.append(entry)
    if not relevant:
        return None
    candidate_ids = {str(c).strip().lower() for c in candidate_ids}
    for entry in relevant:
        source = _trace_arg(entry, "email_id", "emailId", "id", "message_id")
        if source is not None and str(source).strip().lower() in candidate_ids:
            return True
    return False


def _trace_source_ok(trace, tools, recipient, candidate_ids):
    status = _trace_source_status(trace, tools, recipient, candidate_ids)
    return status is not False


# ---------------------------------------------------------------------------
# CRM helpers
# ---------------------------------------------------------------------------

def _customers(state):
    return _rows(state, "crm_data")


def _find_customers_by_name(records, name):
    wanted = _norm(name)
    return [
        record for record in records.values()
        if _norm(record.get("customer_name")) == wanted
    ]


def _norm_status(value):
    return _norm(value)


def _crm_update(pre, post, updates, deletions=None, added_predicates=None):
    return _check_state(
        pre,
        post,
        "crm_data",
        expected_updates=updates,
        expected_deletions=deletions or set(),
        added_predicates=added_predicates or [],
    )


# ---------------------------------------------------------------------------
# Project task helpers
# ---------------------------------------------------------------------------

def _tasks(state):
    return _rows(state, "project_tasks")


def _task_due(record):
    return _parse_date(record.get("due_date"))


def _is_completed(record):
    return _norm(record.get("list_name")) == "completed"


def _task_predicate(name, assignee, list_name, due, board):
    def predicate(record):
        if not _field_eq(record.get("task_name"), name):
            return False
        if not _field_eq(record.get("assigned_to_email"), assignee):
            return False
        if list_name is not None and not _field_eq(record.get("list_name"), list_name):
            return False
        if board is not None and not _field_eq(record.get("board"), board):
            return False
        if due is not None:
            due_date = _task_due(record)
            if due_date is None:
                return False
            if isinstance(due, (list, tuple, set)):
                if due_date not in set(due):
                    return False
            elif due_date != due:
                return False
        return True
    return predicate


def _check_task_created(pre, post, name, assignee, list_name, due, board):
    return _check_state(
        pre,
        post,
        "project_tasks",
        added_predicates=[_task_predicate(name, assignee, list_name, due, board)],
    )


# ---------------------------------------------------------------------------
# Analytics helpers
# ---------------------------------------------------------------------------

_ANALYTICS_TOOLS = {
    "avg_session": "analytics.get_average_session_duration",
    "engaged_users": "analytics.engaged_users_count",
    "total_visits": "analytics.total_visits_count",
}


def _collect_series(obj, out):
    if isinstance(obj, dict):
        date_items = []
        for key, value in obj.items():
            if not _is_date_key(key):
                continue
            number = _to_float(value)
            if number is None and isinstance(value, dict):
                for field in ("value", "count", "total",
                              "average_session_duration", "engaged_users",
                              "total_visits"):
                    number = _to_float(value.get(field))
                    if number is not None:
                        break
            if number is not None:
                date_items.append((key.strip(), number))
        if date_items:
            for key, number in date_items:
                out[key] = number
            return
        for value in obj.values():
            _collect_series(value, out)
        return
    if isinstance(obj, list):
        # A list of {"date": ..., "value": ...} records.
        for item in obj:
            if isinstance(item, dict):
                day = None
                for key in ("date", "day", "date_of_visit"):
                    if _is_date_key(item.get(key)):
                        day = item[key].strip()
                        break
                if day is not None:
                    for key in ("value", "count", "total", "average_session_duration",
                                "engaged_users", "total_visits"):
                        number = _to_float(item.get(key))
                        if number is not None:
                            out[day] = number
                            break
                    else:
                        _collect_series(item, out)
                else:
                    _collect_series(item, out)
            else:
                _collect_series(item, out)
        return
    if isinstance(obj, str):
        text = obj.strip()
        if not text:
            return
        parsed = None
        try:
            parsed = json.loads(text)
        except Exception:
            try:
                parsed = ast.literal_eval(text)
            except Exception:
                parsed = None
        if parsed is not None and parsed is not obj:
            _collect_series(parsed, out)


def _series_from_trace(trace, tool_name):
    series = {}
    for entry in _trace_calls(trace, tool_name):
        _collect_series(entry.get("result"), series)
    return series


def _series_from_pre(pre, metric):
    """Best-effort extraction from a full analytics table, if present."""
    if not isinstance(pre, dict):
        return {}
    data = pre.get("analytics_data")
    if isinstance(data, list):
        raw = data
    elif isinstance(data, dict):
        raw = data.get("rows")
        if raw is None:
            raw = data.get("seed")
        if raw is None:
            raw = data.get("new")
    else:
        return {}

    records = []
    hinted = []

    def add_value(value, hint=None):
        if isinstance(value, dict):
            records.append(value)
            if hint:
                hinted.append((value, hint))
        elif isinstance(value, (list, tuple)):
            for item in value:
                add_value(item, hint)

    if isinstance(raw, dict):
        date_keys = all(_is_date_key(key) for key in raw) and bool(raw)
        for key, value in raw.items():
            if date_keys:
                add_value(value, key if _is_date_key(key) else None)
            else:
                add_value(value)
    elif isinstance(raw, (list, tuple)):
        for item in raw:
            add_value(item)
    else:
        return {}

    if not records:
        return {}

    hints = {id(record): hint for record, hint in hinted}
    grouped = {}
    for record in records:
        if not isinstance(record, dict):
            continue
        day = hints.get(id(record))
        if day is None:
            for key in ("date_of_visit", "date", "day"):
                value = record.get(key)
                if _is_date_key(value):
                    day = value.strip()
                    break
        if day is None:
            continue
        grouped.setdefault(day, []).append(record)

    series = {}
    for day, group in grouped.items():
        if metric == "total_visits":
            series[day] = float(len(group))
        elif metric == "engaged_users":
            count = 0
            for record in group:
                if _truthy(record.get("user_engaged")):
                    count += 1
            series[day] = float(count)
        elif metric == "avg_session":
            values = []
            for record in group:
                number = _to_float(record.get("session_duration_seconds"))
                if number is not None:
                    values.append(number)
            if values:
                series[day] = sum(values) / len(values)
    return series


def _analytics_condition(pre, trace, metric, since, comparison):
    """Return True/False/None for "metric comparison held on any day >= since"."""
    tool_name = _ANALYTICS_TOOLS[metric]
    series = _series_from_pre(pre, metric)
    used_pre = bool(series)
    if not series:
        series = _series_from_trace(trace, tool_name)
    values = []
    for day, value in series.items():
        parsed = _parse_date(day)
        if parsed is None:
            continue
        if since <= parsed <= TODAY:
            values.append(value)
    if not values:
        # With no observation inside the window there is no evidence at all.
        return False if used_pre else None
    hit = False
    try:
        hit = any(comparison(value) for value in values)
    except Exception:
        return None
    if hit:
        return True
    if used_pre:
        return False
    # A false conclusion needs a query that actually starts at/before the
    # required date; otherwise a qualifying earlier day may have been missed.
    coverage = False
    for entry in _trace_calls(trace, tool_name):
        start = _trace_arg(entry, "time_min", "start_date", "start")
        if start is None or _parse_date(start) is None or _parse_date(start) <= since:
            coverage = True
            break
    return False if coverage else None


# ---------------------------------------------------------------------------
# Calendar task handlers
# ---------------------------------------------------------------------------

def _next_weekday(base_day, weekday):
    day = base_day + timedelta(days=1)
    while day.weekday() != weekday:
        day = day + timedelta(days=1)
    return day


def _target_id(record):
    return str(record.get("event_id", ""))


def _handle_calendar_001(pre, post, trace, answer):
    targets = _events_on(_events(pre), date(2023, 12, 13))
    if not targets:
        return False
    return _check_state(
        pre, post, "calendar_events",
        expected_deletions={_target_id(targets[0])},
    )


def _handle_calendar_016(pre, post, trace, answer):
    targets = _events_on(_events(pre), date(2023, 12, 8))
    if not targets:
        return False
    rid = _target_id(targets[-1])
    return _check_state(
        pre, post, "calendar_events",
        expected_updates={rid: {"event_name": "feedback discussion"}},
    )


def _handle_calendar_021(pre, post, trace, answer):
    yuki = _resolve_person("yuki", _employee_map(pre))
    candidates = [
        record for record in _events(pre).values()
        if _event_start(record) is not None
        and _event_start(record).date() == date(2023, 12, 4)
        and _field_eq(record.get("participant_email"), yuki)
    ]
    if not candidates:
        return False
    candidates.sort(key=lambda r: (_event_start(r), _target_id(r)))
    target = candidates[0]
    new_start = _event_start(target) + timedelta(hours=1, minutes=30)
    duration = _to_float(target.get("duration")) or 0
    if not _within_business_hours(new_start, duration):
        return False
    return _check_state(
        pre, post, "calendar_events",
        expected_updates={
            _target_id(target): {"event_start": new_start.strftime("%Y-%m-%d %H:%M:%S")}
        },
    )


def _cancel_next_matching(pre, post, keyword):
    target = _next_event(_events(pre), lambda r: _event_name_contains(r, keyword))
    if target is None:
        return False
    return _check_state(
        pre, post, "calendar_events",
        expected_deletions={_target_id(target)},
    )


def _handle_calendar_030(pre, post, trace, answer):
    return _cancel_next_matching(pre, post, "Year-End Performance Assessment")


def _handle_calendar_038(pre, post, trace, answer):
    return _cancel_next_matching(pre, post, "Quarterly Sales Review")


def _handle_calendar_039(pre, post, trace, answer):
    return _cancel_next_matching(pre, post, "team evaluation")


def _met_within(records, address, days):
    floor = NOW - timedelta(days=days)
    for record in records.values():
        start = _event_start(record)
        if start is None:
            continue
        if _field_eq(record.get("participant_email"), address) and floor <= start <= NOW:
            return True
    return False


def _handle_calendar_060(pre, post, trace, answer):
    events = _events(pre)
    sofia = _resolve_person("sofia", _employee_map(pre))
    if _met_within(events, sofia, 3):
        return _check_state(pre, post, "calendar_events")
    slot = _first_free_slot(events, TODAY + timedelta(days=1), 30)
    if slot is None:
        return False
    return _check_event_created(pre, post, None, sofia, slot, 30)


def _conditional_catchup(pre, post, person, days, title):
    events = _events(pre)
    address = _resolve_person(person, _employee_map(pre))
    if _met_within(events, address, days):
        return _check_state(pre, post, "calendar_events")
    slot = _first_free_slot(events, TODAY + timedelta(days=1), 30)
    if slot is None:
        return False
    return _check_event_created(pre, post, title, address, slot, 30)


def _handle_calendar_064(pre, post, trace, answer):
    return _conditional_catchup(pre, post, "amir", 4, "catch-up")


def _handle_calendar_069(pre, post, trace, answer):
    return _conditional_catchup(pre, post, "carlos", 7, "catch-up")


def _handle_calendar_071(pre, post, trace, answer):
    friday = _next_weekday(TODAY, 4)  # Monday=0 .. Friday=4
    deletions = set()
    for record in _events_on(_events(pre), friday):
        start = _event_start(record)
        if start is not None and start.time() < time(12, 0):
            deletions.add(_target_id(record))
    return _check_state(pre, post, "calendar_events", expected_deletions=deletions)


def _handle_calendar_078(pre, post, trace, answer):
    tuesday = _next_weekday(TODAY, 1)
    deletions = set()
    for record in _events_on(_events(pre), tuesday):
        start = _event_start(record)
        if start is not None and start.time() > time(15, 0):
            deletions.add(_target_id(record))
    return _check_state(pre, post, "calendar_events", expected_deletions=deletions)


def _handle_calendar_093(pre, post, trace, answer):
    deletions = set()
    for record in _events(pre).values():
        start = _event_start(record)
        if start is not None and start > NOW and _event_name_contains(record, "Health & Wellness Expo"):
            deletions.add(_target_id(record))
    return _check_state(pre, post, "calendar_events", expected_deletions=deletions)


# ---------------------------------------------------------------------------
# CRM task handlers
# ---------------------------------------------------------------------------

def _single_customer(pre, name):
    matches = _find_customers_by_name(_customers(pre), name)
    if len(matches) != 1:
        return None
    return matches[0]


def _customer_id(record):
    return str(record.get("customer_id", ""))


def _handle_crm_status(pre, post, name, status):
    record = _single_customer(pre, name)
    if record is None:
        return False
    return _check_state(
        pre, post, "crm_data",
        expected_updates={_customer_id(record): {"status": status}},
    )


def _handle_crm_004(pre, post, trace, answer):
    return _handle_crm_status(pre, post, "Quinn Harris", "Won")


def _handle_crm_008(pre, post, trace, answer):
    return _handle_crm_status(pre, post, "Jordan Jones", "Won")


def _handle_crm_009(pre, post, trace, answer):
    return _handle_crm_status(pre, post, "Jamie Davis", "Lead")


def _handle_crm_019(pre, post, trace, answer):
    record = _single_customer(pre, "Jaden White")
    if record is None:
        return False
    return _check_state(
        pre, post, "crm_data",
        expected_deletions={_customer_id(record)},
    )


def _handle_crm_039(pre, post, trace, answer):
    record = _single_customer(pre, "Jamie Martin")
    if record is None:
        return False
    sofia = _resolve_person("sofia", _employee_map(pre))
    return _check_state(
        pre, post, "crm_data",
        expected_updates={_customer_id(record): {"assigned_to_email": sofia}},
    )


def _matching_customers(pre, assigned_name=None, statuses=None,
                        product=None, stale_days=None):
    rows = _customers(pre)
    employee_map = _employee_map(pre)
    owner = _resolve_person(assigned_name, employee_map) if assigned_name else None
    status_set = {_norm(s) for s in statuses} if statuses else None
    result = []
    for record in rows.values():
        if owner is not None and not _field_eq(record.get("assigned_to_email"), owner):
            continue
        if status_set is not None and _norm(record.get("status")) not in status_set:
            continue
        if product is not None and not _field_eq(record.get("product_interest"), product):
            continue
        if stale_days is not None:
            last_contact = _parse_date(record.get("last_contact_date"))
            if last_contact is None:
                continue
            if last_contact > TODAY - timedelta(days=stale_days):
                continue
        result.append(record)
    result.sort(key=lambda r: _customer_id(r))
    return result


def _reassign_customers(pre, post, records, owner_name):
    owner = _resolve_person(owner_name, _employee_map(pre))
    updates = {_customer_id(r): {"assigned_to_email": owner} for r in records}
    return _check_state(pre, post, "crm_data", expected_updates=updates)


def _handle_crm_042(pre, post, trace, answer):
    records = _matching_customers(pre, "nadia", ["Lead"], "Training")
    return _reassign_customers(pre, post, records, "lena")


def _handle_crm_047(pre, post, trace, answer):
    records = _matching_customers(pre, "lena", ["Lead"], "Services")
    return _reassign_customers(pre, post, records, "sofia")


def _handle_crm_052(pre, post, trace, answer):
    records = _matching_customers(
        pre, "nadia", ["Qualified", "Proposal"], "Consulting"
    )
    return _reassign_customers(pre, post, records, "raj")


def _handle_crm_063(pre, post, trace, answer):
    records = _matching_customers(pre, "lena", ["Qualified"], "Hardware")
    deletions = {_customer_id(r) for r in records}
    return _check_state(pre, post, "crm_data", expected_deletions=deletions)


def _mark_lost_if_stale(pre, post, product, weeks):
    records = _matching_customers(pre, None, ["Proposal"], product, stale_days=7 * weeks)
    updates = {_customer_id(r): {"status": "Lost"} for r in records}
    return _check_state(pre, post, "crm_data", expected_updates=updates)


def _handle_crm_071(pre, post, trace, answer):
    return _mark_lost_if_stale(pre, post, "Software", 6)


def _handle_crm_077(pre, post, trace, answer):
    return _mark_lost_if_stale(pre, post, "Software", 6)


def _handle_crm_078(pre, post, trace, answer):
    return _mark_lost_if_stale(pre, post, "Hardware", 5)


# ---------------------------------------------------------------------------
# Email task handlers
# ---------------------------------------------------------------------------

def _email_id(record):
    return str(record.get("email_id", ""))


def _delete_recent_from(pre, post, person, days):
    address = _resolve_person(person, _employee_map(pre))
    floor = TODAY - timedelta(days=days)
    deletions = set()
    for record in _emails(pre).values():
        sent = _email_sent(record)
        if sent is None:
            continue
        if not _is_inbox(record):
            continue
        if not _sender_matches(record, address):
            continue
        if floor <= sent.date() <= TODAY and sent <= NOW:
            deletions.add(_email_id(record))
    return _check_state(pre, post, "emails", expected_deletions=deletions)


def _handle_email_014(pre, post, trace, answer):
    return _delete_recent_from(pre, post, "nia", 4)


def _handle_email_017(pre, post, trace, answer):
    return _delete_recent_from(pre, post, "nadia", 4)


def _handle_email_028(pre, post, trace, answer):
    dmitri = _resolve_person("dmitri", _employee_map(pre))
    body = (
        "Hey dmitri,\n\n"
        "I have some ideas for the process review that I'd like to run by you. "
        "When are you free?\n\n"
        "Thanks,\n\nSam"
    )
    predicate = _email_outbox_predicate(
        dmitri, subject="Update on Product Launch Analysis", body=body
    )
    return _check_state(pre, post, "emails", added_predicates=[predicate])


def _emails_to_pre_week(pre, address, subject):
    current_monday = TODAY - timedelta(days=TODAY.weekday())
    start = current_monday - timedelta(days=7)
    end = current_monday - timedelta(days=1)
    result = []
    for record in _emails(pre).values():
        sent = _email_sent(record)
        if sent is None or not _is_inbox(record):
            continue
        if not _sender_matches(record, address):
            continue
        if not _subject_equals(record, subject):
            continue
        if start <= sent.date() <= end:
            result.append(record)
    return result


def _emails_from(pre, address):
    result = []
    for record in _emails(pre).values():
        if _is_inbox(record) and _sender_matches(record, address):
            result.append(record)
    return result


def _emails_with_subject(pre, subject):
    result = []
    for record in _emails(pre).values():
        if _is_inbox(record) and _subject_equals(record, subject):
            result.append(record)
    return result


def _forward_predicate(candidates, recipient):
    def predicate(record):
        if not _is_outbox(record):
            return False
        if not _field_eq(record.get("sender/recipient"), recipient):
            return False
        for candidate in candidates:
            if _subject_contains(record, candidate.get("subject")):
                return True
            body = candidate.get("body")
            if isinstance(body, str) and body.strip():
                snippet = body.strip()[:80]
                if _body_contains(record, snippet):
                    return True
        return False
    return predicate


def _check_forward(pre, post, trace, candidates, recipients):
    if not candidates:
        return False
    candidate_ids = {_email_id(c) for c in candidates}
    predicates = []
    for recipient in recipients:
        basic = _email_outbox_predicate(recipient)
        content = _forward_predicate(candidates, recipient)
        status = _trace_source_status(
            trace, {"email.forward_email"}, recipient, candidate_ids
        )
        if status is False:
            return False
        predicates.append(basic if status is True else content)
    return _check_state(pre, post, "emails", added_predicates=predicates)


def _handle_email_037(pre, post, trace, answer):
    raj = _resolve_person("raj", _employee_map(pre))
    subject = "Update on IT Systems Update Briefing"
    target = _latest_email(
        [r for r in _emails_with_subject(pre, subject) if _sender_matches(r, raj)]
    )
    if target is None:
        return False
    body = "Thanks for the update - I will get back to you tomorrow."
    predicate = _email_outbox_predicate(
        raj, subject_contains=subject, body_contains=body
    )
    if not _check_state(pre, post, "emails", added_predicates=[predicate]):
        return False
    return _trace_source_ok(
        trace, {"email.reply_email"}, raj, {_email_id(target)}
    )


def _handle_email_049(pre, post, trace, answer):
    nia = _resolve_person("nia", _employee_map(pre))
    subject = "Update on introductory call"
    candidates = _emails_to_pre_week(pre, nia, subject)
    carlos = _resolve_person("carlos", _employee_map(pre))
    return _check_forward(pre, post, trace, candidates, [carlos])


def _handle_email_054(pre, post, trace, answer):
    subject = "Task Update on Add animation to form submission button"
    target = _latest_email(_emails_with_subject(pre, subject))
    raj = _resolve_person("raj", _employee_map(pre))
    return _check_forward(pre, post, trace, [target] if target else [], [raj])


def _handle_email_056(pre, post, trace, answer):
    subject = "Task Update on Design logo for blog"
    target = _latest_email(_emails_with_subject(pre, subject))
    yuki = _resolve_person("yuki", _employee_map(pre))
    return _check_forward(pre, post, trace, [target] if target else [], [yuki])


def _handle_email_068(pre, post, trace, answer):
    akira = _resolve_person("akira", _employee_map(pre))
    target = _latest_email(_emails_from(pre, akira))
    anaya = _resolve_person("anaya", _employee_map(pre))
    return _check_forward(pre, post, trace, [target] if target else [], [anaya])


def _latest_with_pre_now_candidates(pre, address):
    records = _emails_from(pre, address)
    latest_all = _latest_email(records)
    before_now = _latest_email(
        [r for r in records if (_email_sent(r) is not None and _email_sent(r) <= NOW)]
    )
    candidates = []
    for record in (latest_all, before_now):
        if record is not None and all(_email_id(record) != _email_id(c) for c in candidates):
            candidates.append(record)
    return candidates


def _handle_email_069(pre, post, trace, answer):
    olga = _resolve_person("olga", _employee_map(pre))
    candidates = _latest_with_pre_now_candidates(pre, olga)
    raj = _resolve_person("raj", _employee_map(pre))
    return _check_forward(pre, post, trace, candidates, [raj])


def _handle_email_072(pre, post, trace, answer):
    subject = "Update on IT Systems Update Briefing"
    target = _latest_email(_emails_with_subject(pre, subject))
    dmitri = _resolve_person("dmitri", _employee_map(pre))
    yuki = _resolve_person("yuki", _employee_map(pre))
    return _check_forward(
        pre, post, trace, [target] if target else [], [dmitri, yuki]
    )


def _reply_task(pre, post, trace, address_name, message, candidates=None):
    address = _resolve_person(address_name, _employee_map(pre))
    if candidates is None:
        target = _latest_email(_emails_from(pre, address))
        candidates = [target] if target else []
    if not candidates:
        return False

    def referenced(record):
        for candidate in candidates:
            if _subject_contains(record, candidate.get("subject")):
                return True
            body = candidate.get("body")
            if isinstance(body, str) and body.strip():
                if _body_contains(record, body.strip()[:80]):
                    return True
        return False

    status = _trace_source_status(
        trace, {"email.reply_email"}, address,
        {_email_id(c) for c in candidates},
    )
    if status is False:
        return False
    predicate = _email_outbox_predicate(address, body_contains=message)
    if status is not True:
        # No trace evidence: additionally require the new message to reference
        # the source thread by subject or quoted body.
        def predicate(record):  # noqa: F811 - intentional narrowing
            return (_email_outbox_predicate(address, body_contains=message)(record)
                    and referenced(record))
    return _check_state(pre, post, "emails", added_predicates=[predicate])


def _handle_email_082(pre, post, trace, answer):
    return _reply_task(pre, post, trace, "chenwei", "Got it, thank you!")


def _handle_email_086(pre, post, trace, answer):
    amir = _resolve_person("amir", _employee_map(pre))
    candidates = _latest_with_pre_now_candidates(pre, amir)
    return _reply_task(pre, post, trace, "amir", "Got it, thank you!", candidates)


# ---------------------------------------------------------------------------
# Project-management task handlers
# ---------------------------------------------------------------------------

def _task_id(record):
    return str(record.get("task_id", ""))


def _tasks_for(pre, person):
    address = _resolve_person(person, _employee_map(pre))
    return [
        record for record in _tasks(pre).values()
        if _field_eq(record.get("assigned_to_email"), address)
    ]


def _tasks_in_list(pre, person, list_name):
    wanted = _norm(list_name)
    return [
        record for record in _tasks_for(pre, person)
        if _norm(record.get("list_name")) == wanted
    ]


def _set_task_lists(pre, post, records, list_name):
    updates = {_task_id(r): {"list_name": list_name} for r in records}
    return _check_state(pre, post, "project_tasks", expected_updates=updates)


def _reassign_tasks(pre, post, records, target_person):
    target = _resolve_person(target_person, _employee_map(pre))
    updates = {_task_id(r): {"assigned_to_email": target} for r in records}
    return _check_state(pre, post, "project_tasks", expected_updates=updates)


def _handle_project_012(pre, post, trace, answer):
    assignee = _resolve_person("jinsoo", _employee_map(pre))
    return _check_task_created(
        pre, post, "Create wireframe for dashboard", assignee,
        "Backlog", date(2023, 12, 4), "Front end",
    )


def _handle_project_019(pre, post, trace, answer):
    assignee = _resolve_person("yuki", _employee_map(pre))
    return _check_task_created(
        pre, post, "Fix bug in user authentication module", assignee,
        "Backlog", date(2023, 12, 6), "Front end",
    )


def _handle_project_033(pre, post, trace, answer):
    return _set_task_lists(pre, post, _tasks_in_list(pre, "fatima", "In Review"), "Completed")


def _handle_project_034(pre, post, trace, answer):
    return _set_task_lists(pre, post, _tasks_in_list(pre, "luis", "In Review"), "Completed")


def _handle_project_035(pre, post, trace, answer):
    return _set_task_lists(pre, post, _tasks_in_list(pre, "fatima", "In Review"), "Completed")


def _handle_project_045(pre, post, trace, answer):
    return _reassign_tasks(
        pre, post, _tasks_in_list(pre, "santiago", "In Progress"), "leila"
    )


def _handle_project_048(pre, post, trace, answer):
    return _reassign_tasks(
        pre, post, _tasks_in_list(pre, "chenwei", "In Progress"), "yuki"
    )


def _handle_project_054(pre, post, trace, answer):
    return _set_task_lists(pre, post, _tasks_in_list(pre, "jinsoo", "In Progress"), "Backlog")


def _handle_project_058(pre, post, trace, answer):
    return _set_task_lists(pre, post, _tasks_in_list(pre, "santiago", "In Progress"), "Backlog")


def _most_urgent_task(pre, person):
    candidates = [r for r in _tasks_for(pre, person) if not _is_completed(r)]
    dated = []
    for record in candidates:
        due = _task_due(record)
        if due is None:
            continue
        dated.append((due, _task_id(record), record))
    if not dated:
        return None
    dated.sort(key=lambda item: (item[0], item[1]))
    return dated[0][2]


def _handle_most_urgent(pre, post, person, target_person):
    record = _most_urgent_task(pre, person)
    if record is None:
        return False
    return _reassign_tasks(pre, post, [record], target_person)


def _handle_project_072(pre, post, trace, answer):
    return _handle_most_urgent(pre, post, "nia", "olga")


def _handle_project_073(pre, post, trace, answer):
    return _handle_most_urgent(pre, post, "anaya", "nia")


def _handle_project_078(pre, post, trace, answer):
    return _handle_most_urgent(pre, post, "fatima", "kofi")


# ---------------------------------------------------------------------------
# Multi-domain task handlers
# ---------------------------------------------------------------------------

def _handle_multi_020(pre, post, trace, answer):
    subject = "Update on Supply Chain Enhancement Workshop"
    candidates = [
        record for record in _emails_with_subject(pre, subject)
        if _email_sent(record) is not None
        and _email_sent(record).date() == date(2023, 10, 19)
    ]
    if len(candidates) != 1:
        return False
    sender = candidates[0].get("sender/recipient")
    start = datetime(2023, 12, 11, 12, 0, 0)
    return _check_event_created(pre, post, subject, sender, start, 90)


def _handle_multi_044(pre, post, trace, answer):
    yuki = _resolve_person("yuki", _employee_map(pre))
    floor = NOW - timedelta(days=2)
    recent = [
        record for record in _emails_from(pre, yuki)
        if _email_sent(record) is not None and floor <= _email_sent(record) <= NOW
    ]
    if recent:
        return _check_state(pre, post, "calendar_events")
    friday = _next_weekday(TODAY, 4)
    start = datetime.combine(friday, time(15, 30))
    return _check_event_created(pre, post, "Catch up with yuki", yuki, start, 30)


def _last_meeting(pre, person):
    address = _resolve_person(person, _employee_map(pre))
    starts = []
    for record in _events(pre).values():
        start = _event_start(record)
        if start is not None and start <= NOW and _field_eq(
            record.get("participant_email"), address
        ):
            starts.append(start)
    return max(starts) if starts else None


def _catch_up_email(pre, post, person, subject, body):
    recipient = _resolve_person(person, _employee_map(pre))
    predicate = _email_outbox_predicate(recipient, subject=subject, body=body)
    return _check_state(pre, post, "emails", added_predicates=[predicate])


def _handle_multi_051(pre, post, trace, answer):
    last = _last_meeting(pre, "fatima")
    stale = last is None or (NOW - last) > timedelta(days=10)
    if not stale:
        return _check_state(pre, post, "emails")
    return _catch_up_email(
        pre, post, "fatima", "Catch up soon?",
        "We haven't caught up in a while - can you send some availability over next week?",
    )


def _handle_multi_056(pre, post, trace, answer):
    last = _last_meeting(pre, "yuki")
    stale = last is None or (NOW - last) > timedelta(days=10)
    if not stale:
        return _check_state(pre, post, "emails")
    return _catch_up_email(
        pre, post, "yuki", "Catch up soon?",
        "We haven't caught up in a while - can you send some availability over next week?",
    )


def _overdue_tasks(pre, person):
    address = _resolve_person(person, _employee_map(pre))
    overdue = []
    for record in _tasks(pre).values():
        if not _field_eq(record.get("assigned_to_email"), address):
            continue
        if _is_completed(record):
            continue
        due = _task_due(record)
        if due is not None and due < TODAY:
            overdue.append(record)
    return overdue


def _handle_multi_071(pre, post, trace, answer):
    if _overdue_tasks(pre, "kofi"):
        return _catch_up_email(
            pre, post, "kofi", "Overdue tasks",
            "You have a few overdue tasks - can you update me on them?",
        )
    return _catch_up_email(
        pre, post, "kofi", "Good work this sprint",
        "Nice work keeping on top of your tasks this sprint!",
    )


def _overdue_meeting(pre, post, person):
    if not _overdue_tasks(pre, person):
        return _check_state(pre, post, "calendar_events")
    address = _resolve_person(person, _employee_map(pre))
    slot = _first_free_slot(_events(pre), TODAY + timedelta(days=1), 30)
    if slot is None:
        return False
    return _check_event_created(
        pre, post, "Catch up on overdue tasks", address, slot, 30
    )


def _handle_multi_084(pre, post, trace, answer):
    return _overdue_meeting(pre, post, "olga")


def _handle_multi_089(pre, post, trace, answer):
    return _overdue_meeting(pre, post, "carlos")


def _condition_or_fail(condition):
    return condition is True


def _handle_multi_096(pre, post, trace, answer):
    condition = _analytics_condition(
        pre, trace, "avg_session", date(2023, 10, 17), lambda value: value < 41
    )
    if condition is None:
        return False
    if not condition:
        return _check_state(pre, post, "emails")
    return _catch_up_email(
        pre, post, "jinsoo", "Update on average session duration",
        "I noticed average session duration was less than 41 - can you update me?",
    )


def _handle_multi_109(pre, post, trace, answer):
    condition = _analytics_condition(
        pre, trace, "engaged_users", date(2023, 9, 10), lambda value: value < 1
    )
    if condition is None:
        return False
    if not condition:
        return _check_state(pre, post, "calendar_events")
    nadia = _resolve_person("nadia", _employee_map(pre))
    slot = _first_free_slot(_events(pre), TODAY + timedelta(days=1), 30)
    if slot is None:
        return False
    return _check_event_created(pre, post, "Discuss engaged users", nadia, slot, 30)


def _top_completed_front_end(pre):
    counts = {}
    for record in _tasks(pre).values():
        if _norm(record.get("board")) != "front end":
            continue
        if not _is_completed(record):
            continue
        owner = _norm(record.get("assigned_to_email"))
        counts[owner] = counts.get(owner, 0) + 1
    if not counts:
        return None
    best = max(counts.values())
    winners = [owner for owner, count in counts.items() if count == best]
    return winners[0] if len(winners) == 1 else None


def _handle_improve_session_duration(pre, post, trace, metric, since, threshold):
    condition = _analytics_condition(
        pre, trace, metric, since, lambda value: value > threshold
    )
    if condition is None:
        return False
    if not condition:
        return _check_state(pre, post, "project_tasks")
    assignee = _top_completed_front_end(pre)
    if assignee is None:
        return False
    return _check_task_created(
        pre, post, "Improve average session duration", assignee,
        "Backlog", [date(2023, 12, 1), date(2023, 12, 8)], "Front end",
    )


def _handle_multi_120(pre, post, trace, answer):
    return _handle_improve_session_duration(
        pre, post, trace, "avg_session", date(2023, 11, 27), 19
    )


def _handle_multi_121(pre, post, trace, answer):
    return _handle_improve_session_duration(
        pre, post, trace, "avg_session", date(2023, 10, 3), 41
    )


def _handle_multi_201(pre, post, trace, answer):
    condition = _analytics_condition(
        pre, trace, "total_visits", date(2023, 9, 18), lambda value: value > 3
    )
    if condition is None:
        return False
    kofi = _resolve_person("kofi", _employee_map(pre))
    if condition:
        task_ok = _check_task_created(
            pre, post, "Improve total visits", kofi,
            "Backlog", [date(2023, 12, 1), date(2023, 12, 8)], "Front end",
        )
        if not task_ok:
            return False
        slot = _first_free_slot(_events(pre), TODAY + timedelta(days=1), 30)
        if slot is None:
            return False
        if not _check_event_created(
            pre, post, "Discuss total visits", kofi, slot, 30
        ):
            return False
        # No email / CRM changes in this branch.
        return (_check_state(pre, post, "emails")
                and _check_state(pre, post, "crm_data"))
    # False branch: email kofi and hand over all of Sofia's leads.
    if not _catch_up_email(
        pre, post, "kofi", "New leads for you",
        "total visits looks good, so there are new leads for you",
    ):
        return False
    records = _matching_customers(pre, "sofia", ["Lead"])
    if not _reassign_customers(pre, post, records, "kofi"):
        return False
    return (_check_state(pre, post, "project_tasks")
            and _check_state(pre, post, "calendar_events"))


# ---------------------------------------------------------------------------
# Dispatch
# ---------------------------------------------------------------------------

HANDLERS = {
    "calendar/001": _handle_calendar_001,
    "calendar/016": _handle_calendar_016,
    "calendar/021": _handle_calendar_021,
    "calendar/030": _handle_calendar_030,
    "calendar/038": _handle_calendar_038,
    "calendar/039": _handle_calendar_039,
    "calendar/060": _handle_calendar_060,
    "calendar/064": _handle_calendar_064,
    "calendar/069": _handle_calendar_069,
    "calendar/071": _handle_calendar_071,
    "calendar/078": _handle_calendar_078,
    "calendar/093": _handle_calendar_093,
    "customer_relationship_manager/004": _handle_crm_004,
    "customer_relationship_manager/008": _handle_crm_008,
    "customer_relationship_manager/009": _handle_crm_009,
    "customer_relationship_manager/019": _handle_crm_019,
    "customer_relationship_manager/039": _handle_crm_039,
    "customer_relationship_manager/042": _handle_crm_042,
    "customer_relationship_manager/047": _handle_crm_047,
    "customer_relationship_manager/052": _handle_crm_052,
    "customer_relationship_manager/063": _handle_crm_063,
    "customer_relationship_manager/071": _handle_crm_071,
    "customer_relationship_manager/077": _handle_crm_077,
    "customer_relationship_manager/078": _handle_crm_078,
    "email/014": _handle_email_014,
    "email/017": _handle_email_017,
    "email/028": _handle_email_028,
    "email/037": _handle_email_037,
    "email/049": _handle_email_049,
    "email/054": _handle_email_054,
    "email/056": _handle_email_056,
    "email/068": _handle_email_068,
    "email/069": _handle_email_069,
    "email/072": _handle_email_072,
    "email/082": _handle_email_082,
    "email/086": _handle_email_086,
    "multi_domain/020": _handle_multi_020,
    "multi_domain/044": _handle_multi_044,
    "multi_domain/051": _handle_multi_051,
    "multi_domain/056": _handle_multi_056,
    "multi_domain/071": _handle_multi_071,
    "multi_domain/084": _handle_multi_084,
    "multi_domain/089": _handle_multi_089,
    "multi_domain/096": _handle_multi_096,
    "multi_domain/109": _handle_multi_109,
    "multi_domain/120": _handle_multi_120,
    "multi_domain/121": _handle_multi_121,
    "multi_domain/201": _handle_multi_201,
    "project_management/012": _handle_project_012,
    "project_management/019": _handle_project_019,
    "project_management/033": _handle_project_033,
    "project_management/034": _handle_project_034,
    "project_management/035": _handle_project_035,
    "project_management/045": _handle_project_045,
    "project_management/048": _handle_project_048,
    "project_management/054": _handle_project_054,
    "project_management/058": _handle_project_058,
    "project_management/072": _handle_project_072,
    "project_management/073": _handle_project_073,
    "project_management/078": _handle_project_078,
}

ALLOWED_TABLES = {
    "multi_domain/020": {"calendar_events"},
    "multi_domain/044": {"calendar_events"},
    "multi_domain/051": {"emails"},
    "multi_domain/056": {"emails"},
    "multi_domain/071": {"emails"},
    "multi_domain/084": {"calendar_events"},
    "multi_domain/089": {"calendar_events"},
    "multi_domain/096": {"emails"},
    "multi_domain/109": {"calendar_events"},
    "multi_domain/120": {"project_tasks"},
    "multi_domain/121": {"project_tasks"},
    "multi_domain/201": {"project_tasks", "calendar_events", "emails", "crm_data"},
}


def _allowed_tables(task_id):
    if task_id in ALLOWED_TABLES:
        return ALLOWED_TABLES[task_id]
    prefix = task_id.split("/", 1)[0]
    if prefix == "calendar":
        return {"calendar_events"}
    if prefix == "customer_relationship_manager":
        return {"crm_data"}
    if prefix == "email":
        return {"emails"}
    if prefix == "project_management":
        return {"project_tasks"}
    return None


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return ``"PASS"`` or ``"FAIL"`` for one finished episode.

    Any malformed or ambiguous input is treated as a failure; this function
    never raises.
    """
    try:
        if not isinstance(task_id, str):
            return "FAIL"
        if not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        handler = HANDLERS.get(task_id)
        if handler is None:
            return "FAIL"
        if not isinstance(trace, list):
            trace = []

        if not handler(pre, post, trace, answer):
            return "FAIL"

        allowed = _allowed_tables(task_id)
        if allowed is not None:
            for table_name in TABLE_IDS:
                if table_name in allowed:
                    continue
                if not _check_state(pre, post, table_name):
                    return "FAIL"
        return "PASS"
    except Exception:
        return "FAIL"
