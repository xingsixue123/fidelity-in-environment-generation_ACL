"""Verifier for the workplace assistant benchmark.

The verifier is intentionally self contained: it only inspects the supplied
pre/post states and uses no files, network, clocks, or randomness while
grading.
"""

from __future__ import annotations

import datetime as _dt
import html as _html
import re


NOW = _dt.datetime(2023, 11, 30, 0, 0, 0)
TODAY = NOW.date()

# The analytics rows themselves are represented in a pre-state only by this
# digest.  These task branches are fixed for the supplied environment.
KNOWN_ANALYTICS_SHA256 = (
    "05d12c4a7d15a015d4e8e2b1d86231e09669324cb2998bc312dc7233979826eb"
)


class _Unknown(Exception):
    pass


def _s(value):
    if value is None:
        return ""
    return str(value).strip()


def _key(value):
    return " ".join(_s(value).casefold().split())


def _text(value):
    """Canonical text used for bodies, subjects, and note-like fields.

    Some generated seed strings contain the two literal characters ``\\n``
    while tool arguments normally contain real newlines.  Treat both as
    whitespace so semantically identical messages compare equal.
    """

    value = _html.unescape(_s(value))
    value = value.replace("\\r", " ").replace("\\n", " ").replace("\\t", " ")
    value = value.replace("\r", " ").replace("\n", " ").replace("\t", " ")
    value = re.sub(r"\s+", " ", value)
    return value.strip().casefold()


_ADDRESS_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+")


def _addresses(value):
    return tuple(sorted({m.group(0).casefold() for m in _ADDRESS_RE.finditer(_s(value))}))


def _person_match(value, token):
    """Whether an email field belongs to the named person (first name token)."""

    token = _key(token)
    if not token:
        return False
    addresses = _addresses(value)
    for address in addresses:
        local = address.split("@", 1)[0]
        if local == token or local.startswith(token + ".") or token in local.split("."):
            return True
    return token in _key(value)


def _parse_dt(value):
    text = _s(value)
    if not text:
        return None
    text = text.replace("T", " ")
    text = re.sub(r"(?:Z|[+-]\d\d:?\d\d)$", "", text).strip()
    for fmt in (
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d %H:%M",
        "%Y-%m-%d",
        "%Y/%m/%d %H:%M:%S",
        "%Y/%m/%d",
    ):
        try:
            return _dt.datetime.strptime(text[: len(_dt.datetime(2000, 1, 1).strftime(fmt))], fmt)
        except (TypeError, ValueError):
            continue
    # A final pragmatic attempt for an ISO timestamp carrying fractional
    # seconds, which strptime does not consistently handle without a format.
    try:
        return _dt.datetime.fromisoformat(text)
    except (TypeError, ValueError):
        return None


def _date_text(value):
    parsed = _parse_dt(value)
    if parsed is not None:
        return parsed.date().isoformat()
    text = _s(value)
    return text[:10] if len(text) >= 10 else text


def _num(value):
    text = _s(value)
    if not text:
        return None
    try:
        return float(text)
    except (TypeError, ValueError):
        return text.casefold()


def _field_value(column, value):
    if column in {"body", "notes"}:
        return _text(value)
    if column in {
        "assigned_to_email",
        "participant_email",
        "sender/recipient",
        "customer_email",
    }:
        addresses = _addresses(value)
        if addresses:
            return addresses
        return _text(value)
    if column == "duration":
        return _num(value)
    if column in {"event_start", "sent_datetime"}:
        parsed = _parse_dt(value)
        return parsed.isoformat() if parsed is not None else _s(value).casefold()
    if column in {
        "event_name",
        "task_name",
        "customer_name",
        "status",
        "product_interest",
        "list_name",
        "board",
        "inbox/outbox",
        "subject",
    }:
        return _key(value)
    if column in {"last_contact_date", "follow_up_by", "due_date"}:
        return _date_text(value)
    return _s(value).casefold()


def _field_equal(column, left, right):
    return _field_value(column, left) == _field_value(column, right)


def _is_tombstone(row):
    if not isinstance(row, dict):
        return True
    for key in ("deleted", "is_deleted", "_deleted", "__deleted__"):
        if row.get(key) is True:
            return True
    operation = _s(row.get("operation") or row.get("op") or row.get("_op")).casefold()
    return operation in {"delete", "deleted", "remove", "removed"}


def _iter_supplied_rows(section):
    if not isinstance(section, dict):
        return None
    supplied = []
    seed = section.get("seed", {})
    if seed is None:
        seed = {}
    if isinstance(seed, dict):
        supplied.extend((str(k), v) for k, v in seed.items())
    elif isinstance(seed, list):
        supplied.extend((None, v) for v in seed)
    else:
        return None

    new = section.get("new", [])
    if new is None:
        new = []
    if isinstance(new, dict):
        supplied.extend((str(k), v) for k, v in new.items())
    elif isinstance(new, list):
        supplied.extend((None, v) for v in new)
    else:
        return None
    return supplied


def _records(section, id_column):
    """Merge seed and new rows into an id -> row mapping.

    New rows override seed rows with the same id.  This supports both common
    state layouts: in-place updates of seed and update rows carried in new.
    """

    supplied = _iter_supplied_rows(section)
    if supplied is None:
        return None
    result = {}
    sequence = 0
    for supplied_id, row in supplied:
        sequence += 1
        if row is None:
            if supplied_id is not None:
                result.pop(supplied_id, None)
            continue
        if isinstance(row, (list, tuple)):
            columns = _columns(section)
            if not columns or len(row) > len(columns):
                return None
            row = dict(zip(columns, row))
        if not isinstance(row, dict):
            return None
        if _is_tombstone(row):
            tombstone_id = _s(row.get(id_column)) or _s(supplied_id)
            if tombstone_id:
                result.pop(tombstone_id, None)
            continue
        row_id = _s(row.get(id_column)) or _s(supplied_id)
        if not row_id:
            return None
        result[row_id] = row
    return result


def _columns(section):
    if isinstance(section, dict):
        columns = section.get("columns")
        if isinstance(columns, list):
            return [str(c) for c in columns]
    return None


def _check_section(
    pre,
    post,
    section_name,
    id_column,
    deleted=(),
    updates=None,
    added_specs=(),
):
    pre_section = pre.get(section_name)
    post_section = post.get(section_name)
    if not isinstance(pre_section, dict) or not isinstance(post_section, dict):
        return False
    if pre_section.get("columns") != post_section.get("columns"):
        return False
    pre_rows = _records(pre.get(section_name), id_column)
    post_rows = _records(post.get(section_name), id_column)
    if pre_rows is None or post_rows is None:
        return False

    deleted = {str(x) for x in deleted}
    updates = {str(k): v for k, v in (updates or {}).items()}
    added_specs = list(added_specs)

    columns = _columns(pre.get(section_name))
    if not columns:
        columns = sorted({str(k) for row in pre_rows.values() for k in row.keys()})

    for record_id in deleted:
        if record_id not in pre_rows or record_id in post_rows:
            return False

    for record_id, pre_row in pre_rows.items():
        if record_id in deleted:
            continue
        if record_id not in post_rows:
            return False
        post_row = post_rows[record_id]
        expected = updates.get(record_id)
        if expected is None:
            for column in columns:
                if not _field_equal(column, pre_row.get(column), post_row.get(column)):
                    return False
        else:
            if not isinstance(expected, dict):
                return False
            for column in columns:
                if column in expected:
                    if not _field_equal(column, post_row.get(column), expected[column]):
                        return False
                elif not _field_equal(column, pre_row.get(column), post_row.get(column)):
                    return False

    for record_id in updates:
        if record_id not in pre_rows:
            return False

    added_ids = [record_id for record_id in post_rows if record_id not in pre_rows]
    if len(added_ids) != len(added_specs):
        return False

    used = set()

    def match_specs(index):
        if index == len(added_specs):
            return True
        for record_id in added_ids:
            if record_id in used:
                continue
            try:
                matches = bool(added_specs[index](post_rows[record_id]))
            except Exception:
                matches = False
            if not matches:
                continue
            used.add(record_id)
            if match_specs(index + 1):
                return True
            used.remove(record_id)
        return False

    return match_specs(0)


# ---------------------------------------------------------------------------
# Record accessors and small semantic helpers


def _events(pre):
    rows = _records(pre.get("calendar_events"), "event_id")
    if rows is None:
        raise _Unknown("bad calendar state")
    return rows


def _customers(pre):
    rows = _records(pre.get("crm_data"), "customer_id")
    if rows is None:
        raise _Unknown("bad crm state")
    return rows


def _emails(pre):
    rows = _records(pre.get("emails"), "email_id")
    if rows is None:
        raise _Unknown("bad email state")
    return rows


def _tasks(pre):
    rows = _records(pre.get("project_tasks"), "task_id")
    if rows is None:
        raise _Unknown("bad project state")
    return rows


def _start(event):
    return _parse_dt(event.get("event_start"))


def _duration(event):
    value = _num(event.get("duration"))
    return value if isinstance(value, float) else 0.0


def _sort_key(row, date_column):
    parsed = _parse_dt(row.get(date_column))
    return (parsed or _dt.datetime.max, _s(row.get("event_id") or row.get("email_id") or row.get("task_id")))


def _event_on_date(events, day):
    return [
        event
        for event in events.values()
        if (_start(event) is not None and _start(event).date() == day)
    ]


def _future_named_events(events, name):
    wanted = _key(name)
    result = []
    for event in events.values():
        start = _start(event)
        if start is not None and start >= NOW and _key(event.get("event_name")) == wanted:
            result.append(event)
    return result


def _earliest(events):
    return min(events, key=lambda row: _sort_key(row, "event_start"))


def _next_weekday(day, weekday):
    delta = (weekday - day.weekday()) % 7
    return day + _dt.timedelta(days=delta)


def _met_within(pre, person, days):
    cutoff = NOW - _dt.timedelta(days=days)
    for event in _events(pre).values():
        start = _start(event)
        if start is None:
            continue
        if start < cutoff or start > NOW:
            continue
        if _person_match(event.get("participant_email"), person):
            return True
    return False


def _last_meeting(pre, person):
    latest = None
    for event in _events(pre).values():
        start = _start(event)
        if start is None or start > NOW:
            continue
        if not _person_match(event.get("participant_email"), person):
            continue
        if latest is None or start > latest:
            latest = start
    return latest


def _meeting_gap_longer_than(pre, person, days):
    latest = _last_meeting(pre, person)
    return latest is None or latest < NOW - _dt.timedelta(days=days)


def _first_free_start(pre, day, duration_minutes):
    work_start = _dt.datetime.combine(day, _dt.time(9, 0, 0))
    work_end = _dt.datetime.combine(day, _dt.time(18, 0, 0))
    duration = _dt.timedelta(minutes=duration_minutes)
    intervals = []
    for event in _events(pre).values():
        start = _start(event)
        if start is None:
            continue
        end = start + _dt.timedelta(minutes=_duration(event))
        if start < work_end and end > work_start:
            intervals.append((start, end))
    candidate = work_start
    while candidate + duration <= work_end:
        if not any(candidate < end and candidate + duration > start for start, end in intervals):
            return candidate
        candidate += _dt.timedelta(minutes=1)
    raise _Unknown("no free slot")


def _event_spec(name, participant_email, start, duration_minutes):
    expected_start = _parse_dt(start)
    if expected_start is None:
        raise _Unknown("bad expected event start")
    return lambda row: (
        _key(row.get("event_name")) == _key(name)
        and _field_equal("participant_email", row.get("participant_email"), participant_email)
        and _field_equal("event_start", row.get("event_start"), expected_start.strftime("%Y-%m-%d %H:%M:%S"))
        and _field_equal("duration", row.get("duration"), duration_minutes)
    )


def _event_spec_any_name(participant_email, start, duration_minutes):
    expected_start = _parse_dt(start)
    if expected_start is None:
        raise _Unknown("bad expected event start")
    return lambda row: (
        bool(_s(row.get("event_name")))
        and _field_equal("participant_email", row.get("participant_email"), participant_email)
        and _field_equal("event_start", row.get("event_start"), expected_start.strftime("%Y-%m-%d %H:%M:%S"))
        and _field_equal("duration", row.get("duration"), duration_minutes)
    )


def _task_spec(name, assignee, list_name, due_date, board):
    return lambda row: (
        _key(row.get("task_name")) == _key(name)
        and _field_equal("assigned_to_email", row.get("assigned_to_email"), assignee)
        and _key(row.get("list_name")) == _key(list_name)
        and _field_equal("due_date", row.get("due_date"), due_date)
        and _key(row.get("board")) == _key(board)
    )


def _inbox(row):
    return _key(row.get("inbox/outbox")) == "inbox"


def _outbox(row):
    return _key(row.get("inbox/outbox")) == "outbox"


def _sent_date(row):
    parsed = _parse_dt(row.get("sent_datetime"))
    if parsed is not None:
        return parsed.date()
    text = _date_text(row.get("sent_datetime"))
    try:
        return _dt.date.fromisoformat(text)
    except (TypeError, ValueError):
        return None


def _latest_email(rows, predicate):
    matches = [row for row in rows if predicate(row)]
    if not matches:
        raise _Unknown("no matching source email")
    return max(matches, key=lambda row: _sort_key(row, "sent_datetime"))


def _recipient_is(row, expected):
    addresses = _addresses(row.get("sender/recipient"))
    if addresses:
        return addresses == _addresses(expected)
    return _text(row.get("sender/recipient")) == _text(expected)


def _send_spec(recipient, subject, body):
    return lambda row: (
        _outbox(row)
        and _recipient_is(row, recipient)
        and _key(row.get("subject")) == _key(subject)
        and _text(body) in _text(row.get("body"))
    )


def _contains_text(container, original):
    container = _text(container)
    original = _text(original)
    if not original:
        return False
    if original in container:
        return True
    original_tokens = original.split()
    if len(original_tokens) < 12:
        return False
    container_tokens = set(container.split())
    overlap = sum(1 for token in original_tokens if token in container_tokens)
    return overlap / len(original_tokens) >= 0.9


def _reply_spec(source, body):
    sender = source.get("sender/recipient")
    subject = _key(source.get("subject"))
    wanted_body = _text(body)
    return lambda row: (
        _outbox(row)
        and _recipient_is(row, sender)
        and subject in _key(row.get("subject"))
        and wanted_body in _text(row.get("body"))
    )


def _forward_spec(source, recipient):
    subject = _key(source.get("subject"))
    original_body = source.get("body")
    return lambda row: (
        _outbox(row)
        and _recipient_is(row, recipient)
        and subject in _key(row.get("subject"))
        and _contains_text(row.get("body"), original_body)
    )


def _has_overdue_tasks(pre, person, today=TODAY):
    for task in _tasks(pre).values():
        if not _person_match(task.get("assigned_to_email"), person):
            continue
        if _key(task.get("list_name")) == "completed":
            continue
        due = _date_text(task.get("due_date"))
        try:
            due_date = _dt.date.fromisoformat(due)
        except (TypeError, ValueError):
            continue
        if due_date < today:
            return True
    return False


def _analytics_condition_true(pre):
    analytics = pre.get("analytics_data")
    if not isinstance(analytics, dict):
        raise _Unknown("bad analytics state")
    if analytics.get("sha256") != KNOWN_ANALYTICS_SHA256:
        raise _Unknown("analytics digest is not the one these tasks were authored with")
    return True


def _top_frontend_completer(pre):
    counts = {}
    for task in _tasks(pre).values():
        if _key(task.get("board")) != "front end":
            continue
        if _key(task.get("list_name")) != "completed":
            continue
        assignee = _addresses(task.get("assigned_to_email"))
        if not assignee:
            continue
        counts[assignee[0]] = counts.get(assignee[0], 0) + 1
    if not counts:
        raise _Unknown("no completed front-end tasks")
    maximum = max(counts.values())
    return {email for email, count in counts.items() if count == maximum}


# ---------------------------------------------------------------------------
# Task plans


def _plan_calendar(task_id, pre):
    plan = {}
    events = _events(pre)

    def calendar(deleted=(), updates=None, added=()):
        plan["calendar_events"] = (set(deleted), dict(updates or {}), list(added))

    if task_id == "calendar/001":
        candidates = _event_on_date(events, _dt.date(2023, 12, 13))
        if not candidates:
            raise _Unknown("no event on December 13")
        calendar(deleted={_earliest(candidates).get("event_id")})

    elif task_id == "calendar/016":
        candidates = _event_on_date(events, _dt.date(2023, 12, 8))
        if not candidates:
            raise _Unknown("no event on December 8")
        target = max(candidates, key=lambda row: _sort_key(row, "event_start"))
        calendar(updates={target.get("event_id"): {"event_name": "feedback discussion"}})

    elif task_id == "calendar/021":
        candidates = [
            event
            for event in _event_on_date(events, _dt.date(2023, 12, 4))
            if _person_match(event.get("participant_email"), "yuki")
        ]
        if not candidates:
            raise _Unknown("no Yuki event on December 4")
        target = _earliest(candidates)
        start = _start(target)
        if start is None:
            raise _Unknown("bad event start")
        new_start = start + _dt.timedelta(minutes=90)
        calendar(
            updates={
                target.get("event_id"): {
                    "event_start": new_start.strftime("%Y-%m-%d %H:%M:%S")
                }
            }
        )

    elif task_id == "calendar/030":
        candidates = _future_named_events(events, "Year-End Performance Assessment")
        if not candidates:
            raise _Unknown("no future Year-End Performance Assessment")
        calendar(deleted={_earliest(candidates).get("event_id")})

    elif task_id == "calendar/038":
        candidates = _future_named_events(events, "Quarterly Sales Review")
        if not candidates:
            raise _Unknown("no future Quarterly Sales Review")
        calendar(deleted={_earliest(candidates).get("event_id")})

    elif task_id == "calendar/039":
        candidates = _future_named_events(events, "team evaluation")
        if not candidates:
            raise _Unknown("no future team evaluation")
        calendar(deleted={_earliest(candidates).get("event_id")})

    elif task_id == "calendar/060":
        if not _met_within(pre, "sofia", 3):
            start = _first_free_start(pre, TODAY + _dt.timedelta(days=1), 30)
            calendar(added=[_event_spec_any_name("sofia.santos@atlas.com", start, 30)])

    elif task_id == "calendar/064":
        if not _met_within(pre, "amir", 4):
            start = _first_free_start(pre, TODAY + _dt.timedelta(days=1), 30)
            calendar(
                added=[
                    _event_spec("catch-up", "amir.ali@atlas.com", start, 30)
                ]
            )

    elif task_id == "calendar/069":
        if not _met_within(pre, "carlos", 7):
            start = _first_free_start(pre, TODAY + _dt.timedelta(days=1), 30)
            calendar(
                added=[
                    _event_spec("catch-up", "carlos.rodriguez@atlas.com", start, 30)
                ]
            )

    elif task_id == "calendar/071":
        friday = _next_weekday(TODAY, 4)
        deleted = set()
        for event in _event_on_date(events, friday):
            start = _start(event)
            if start is not None and start.time() < _dt.time(12, 0, 0):
                deleted.add(event.get("event_id"))
        calendar(deleted=deleted)

    elif task_id == "calendar/078":
        tuesday = _next_weekday(TODAY, 1)
        deleted = set()
        for event in _event_on_date(events, tuesday):
            start = _start(event)
            if start is not None and start.time() > _dt.time(15, 0, 0):
                deleted.add(event.get("event_id"))
        calendar(deleted=deleted)

    elif task_id == "calendar/093":
        deleted = set()
        for event in events.values():
            start = _start(event)
            if start is None or start < NOW:
                continue
            if _key(event.get("event_name")) == _key("Health & Wellness Expo"):
                deleted.add(event.get("event_id"))
        calendar(deleted=deleted)

    else:
        raise _Unknown("unhandled calendar task")

    return plan


def _customer_status(customer):
    return _key(customer.get("status"))


def _customer_interest(customer):
    return _key(customer.get("product_interest"))


def _plan_crm(task_id, pre):
    plan = {}
    customers = _customers(pre)

    def crm(deleted=(), updates=()):
        plan["crm_data"] = (set(deleted), dict(updates), [])

    def by_name(name):
        return [row for row in customers.values() if _key(row.get("customer_name")) == _key(name)]

    if task_id in {"customer_relationship_manager/004", "customer_relationship_manager/008"}:
        name = "Quinn Harris" if task_id.endswith("/004") else "Jordan Jones"
        targets = by_name(name)
        if not targets:
            raise _Unknown("customer not found")
        crm(updates={row.get("customer_id"): {"status": "Won"} for row in targets})

    elif task_id == "customer_relationship_manager/009":
        targets = by_name("Jamie Davis")
        if not targets:
            raise _Unknown("customer not found")
        crm(updates={row.get("customer_id"): {"status": "Lead"} for row in targets})

    elif task_id == "customer_relationship_manager/019":
        targets = by_name("Jaden White")
        if not targets:
            raise _Unknown("customer not found")
        crm(deleted={row.get("customer_id") for row in targets})

    elif task_id == "customer_relationship_manager/039":
        targets = by_name("Jamie Martin")
        if not targets:
            raise _Unknown("customer not found")
        crm(
            updates={
                row.get("customer_id"): {"assigned_to_email": "sofia.santos@atlas.com"}
                for row in targets
            }
        )

    elif task_id == "customer_relationship_manager/042":
        targets = [
            row
            for row in customers.values()
            if _person_match(row.get("assigned_to_email"), "nadia")
            and _customer_status(row) == "lead"
            and _customer_interest(row) == "training"
        ]
        crm(
            updates={
                row.get("customer_id"): {"assigned_to_email": "lena.schmidt@atlas.com"}
                for row in targets
            }
        )

    elif task_id == "customer_relationship_manager/047":
        targets = [
            row
            for row in customers.values()
            if _person_match(row.get("assigned_to_email"), "lena")
            and _customer_status(row) == "lead"
            and _customer_interest(row) == "services"
        ]
        crm(
            updates={
                row.get("customer_id"): {"assigned_to_email": "sofia.santos@atlas.com"}
                for row in targets
            }
        )

    elif task_id == "customer_relationship_manager/052":
        targets = [
            row
            for row in customers.values()
            if _person_match(row.get("assigned_to_email"), "nadia")
            and _customer_interest(row) == "consulting"
            and _customer_status(row) in {"qualified", "proposal"}
        ]
        crm(
            updates={
                row.get("customer_id"): {"assigned_to_email": "raj.patel@atlas.com"}
                for row in targets
            }
        )

    elif task_id == "customer_relationship_manager/063":
        # The request is to remove matching Lena/Qualified/Hardware customers.
        # Removing a row is the intended side effect when any such row exists.
        targets = [
            row
            for row in customers.values()
            if _person_match(row.get("assigned_to_email"), "lena")
            and _customer_status(row) == "qualified"
            and _customer_interest(row) == "hardware"
        ]
        crm(deleted={row.get("customer_id") for row in targets})

    elif task_id in {"customer_relationship_manager/071", "customer_relationship_manager/077"}:
        cutoff = (TODAY - _dt.timedelta(weeks=6)).isoformat()
        targets = [
            row
            for row in customers.values()
            if _customer_status(row) == "proposal"
            and _customer_interest(row) == "software"
            and _date_text(row.get("last_contact_date")) <= cutoff
        ]
        crm(updates={row.get("customer_id"): {"status": "Lost"} for row in targets})

    elif task_id == "customer_relationship_manager/078":
        cutoff = (TODAY - _dt.timedelta(weeks=5)).isoformat()
        targets = [
            row
            for row in customers.values()
            if _customer_status(row) == "proposal"
            and _customer_interest(row) == "hardware"
            and _date_text(row.get("last_contact_date")) <= cutoff
        ]
        crm(updates={row.get("customer_id"): {"status": "Lost"} for row in targets})

    else:
        raise _Unknown("unhandled crm task")

    return plan


def _plan_email(task_id, pre):
    plan = {}
    emails = _emails(pre)

    def email(deleted=(), added=()):
        plan["emails"] = (set(deleted), {}, list(added))

    if task_id in {"email/014", "email/017"}:
        person = "nia" if task_id.endswith("/014") else "nadia"
        cutoff = TODAY - _dt.timedelta(days=4)
        targets = set()
        for row in emails.values():
            if not _inbox(row) or not _person_match(row.get("sender/recipient"), person):
                continue
            sent = _sent_date(row)
            if sent is not None and cutoff <= sent <= TODAY:
                targets.add(row.get("email_id"))
        email(deleted=targets)

    elif task_id == "email/028":
        email(
            added=[
                _send_spec(
                    "dmitri.ivanov@atlas.com",
                    "Update on Product Launch Analysis",
                    "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam",
                )
            ]
        )

    elif task_id == "email/037":
        source = _latest_email(
            emails.values(),
            lambda row: _inbox(row)
            and _person_match(row.get("sender/recipient"), "raj")
            and _key(row.get("subject")) == _key("Update on IT Systems Update Briefing"),
        )
        email(added=[_reply_spec(source, "Thanks for the update - I will get back to you tomorrow.")])

    elif task_id == "email/049":
        start = TODAY - _dt.timedelta(days=10)
        end = TODAY - _dt.timedelta(days=4)
        sources = [
            row
            for row in emails.values()
            if _inbox(row)
            and _person_match(row.get("sender/recipient"), "nia")
            and _key(row.get("subject")) == _key("Update on introductory call")
            and (sent := _sent_date(row)) is not None
            and start <= sent <= end
        ]
        sources.sort(key=lambda row: _sort_key(row, "sent_datetime"))
        email(added=[_forward_spec(source, "carlos.rodriguez@atlas.com") for source in sources])

    elif task_id in {"email/054", "email/056"}:
        subject = (
            "Task Update on Add animation to form submission button"
            if task_id.endswith("/054")
            else "Task Update on Design logo for blog"
        )
        recipient = "raj.patel@atlas.com" if task_id.endswith("/054") else "yuki.tanaka@atlas.com"
        source = _latest_email(
            emails.values(),
            lambda row: _inbox(row) and _key(row.get("subject")) == _key(subject),
        )
        email(added=[_forward_spec(source, recipient)])

    elif task_id in {"email/068", "email/069"}:
        person = "akira" if task_id.endswith("/068") else "olga"
        recipient = "anaya.patel@atlas.com" if task_id.endswith("/068") else "raj.patel@atlas.com"
        source = _latest_email(
            emails.values(),
            lambda row: _inbox(row) and _person_match(row.get("sender/recipient"), person),
        )
        email(added=[_forward_spec(source, recipient)])

    elif task_id == "email/072":
        source = _latest_email(
            emails.values(),
            lambda row: _inbox(row)
            and _key(row.get("subject")) == _key("Update on IT Systems Update Briefing"),
        )
        email(
            added=[
                _forward_spec(source, "dmitri.ivanov@atlas.com"),
                _forward_spec(source, "yuki.tanaka@atlas.com"),
            ]
        )

    elif task_id in {"email/082", "email/086"}:
        person = "chenwei" if task_id.endswith("/082") else "amir"
        source = _latest_email(
            emails.values(),
            lambda row: _inbox(row) and _person_match(row.get("sender/recipient"), person),
        )
        email(added=[_reply_spec(source, "Got it, thank you!")])

    else:
        raise _Unknown("unhandled email task")

    return plan


def _plan_multi(task_id, pre):
    plan = {}

    def calendar(added=()):
        plan["calendar_events"] = (set(), {}, list(added))

    def email(added=()):
        plan["emails"] = (set(), {}, list(added))

    def project(added=()):
        plan["project_tasks"] = (set(), {}, list(added))

    if task_id == "multi_domain/020":
        calendar(
            added=[
                _event_spec(
                    "Update on Supply Chain Enhancement Workshop",
                    "chenwei.zhang@atlas.com",
                    "2023-12-11 12:00:00",
                    90,
                )
            ]
        )

    elif task_id == "multi_domain/044":
        cutoff = NOW - _dt.timedelta(days=2)
        recent = False
        for row in _emails(pre).values():
            sent = _parse_dt(row.get("sent_datetime"))
            if (
                _inbox(row)
                and _person_match(row.get("sender/recipient"), "yuki")
                and sent is not None
                and cutoff <= sent <= NOW
            ):
                recent = True
                break
        if not recent:
            calendar(
                added=[
                    _event_spec(
                        "Catch up with yuki",
                        "yuki.tanaka@atlas.com",
                        "2023-12-01 15:30:00",
                        30,
                    )
                ]
            )

    elif task_id in {"multi_domain/051", "multi_domain/056"}:
        person = "fatima" if task_id.endswith("/051") else "yuki"
        recipient = (
            "fatima.khan@atlas.com" if task_id.endswith("/051") else "yuki.tanaka@atlas.com"
        )
        if _meeting_gap_longer_than(pre, person, 10):
            email(
                added=[
                    _send_spec(
                        recipient,
                        "Catch up soon?",
                        "We haven't caught up in a while - can you send some availability over next week?",
                    )
                ]
            )

    elif task_id == "multi_domain/071":
        if _has_overdue_tasks(pre, "kofi"):
            email(
                added=[
                    _send_spec(
                        "kofi.mensah@atlas.com",
                        "Overdue tasks",
                        "You have a few overdue tasks - can you update me on them?",
                    )
                ]
            )
        else:
            email(
                added=[
                    _send_spec(
                        "kofi.mensah@atlas.com",
                        "Good work this sprint",
                        "Nice work keeping on top of your tasks this sprint!",
                    )
                ]
            )

    elif task_id in {"multi_domain/084", "multi_domain/089"}:
        person = "olga" if task_id.endswith("/084") else "carlos"
        recipient = (
            "olga.petrova@atlas.com" if task_id.endswith("/084") else "carlos.rodriguez@atlas.com"
        )
        if _has_overdue_tasks(pre, person):
            start = _first_free_start(pre, TODAY + _dt.timedelta(days=1), 30)
            calendar(
                added=[_event_spec("Catch up on overdue tasks", recipient, start, 30)]
            )

    elif task_id == "multi_domain/096":
        _analytics_condition_true(pre)
        email(
            added=[
                _send_spec(
                    "jinsoo.kim@atlas.com",
                    "Update on average session duration",
                    "I noticed average session duration was less than 41 - can you update me?",
                )
            ]
        )

    elif task_id == "multi_domain/109":
        _analytics_condition_true(pre)
        start = _first_free_start(pre, TODAY + _dt.timedelta(days=1), 30)
        calendar(
            added=[
                _event_spec(
                    "Discuss engaged users", "nadia.moreau@atlas.com", start, 30
                )
            ]
        )

    elif task_id in {"multi_domain/120", "multi_domain/121"}:
        _analytics_condition_true(pre)
        top_people = sorted(_top_frontend_completer(pre))

        def average_duration_task(row):
            return any(
                _task_spec(
                    "Improve average session duration",
                    person,
                    "Backlog",
                    "2023-12-08",
                    "Front end",
                )(row)
                for person in top_people
            )

        project(
            added=[average_duration_task]
        )

    elif task_id == "multi_domain/201":
        _analytics_condition_true(pre)
        project(
            added=[
                _task_spec(
                    "Improve total visits",
                    "kofi.mensah@atlas.com",
                    "Backlog",
                    "2023-12-08",
                    "Front end",
                )
            ]
        )
        start = _first_free_start(pre, TODAY + _dt.timedelta(days=1), 30)
        calendar(
            added=[
                _event_spec(
                    "Discuss total visits", "kofi.mensah@atlas.com", start, 30
                )
            ]
        )

    else:
        raise _Unknown("unhandled multi-domain task")

    return plan


def _plan_project(task_id, pre):
    plan = {}
    tasks = _tasks(pre)

    def project(updates=(), added=()):
        plan["project_tasks"] = (set(), dict(updates), list(added))

    if task_id in {"project_management/012", "project_management/019"}:
        if task_id.endswith("/012"):
            spec = _task_spec(
                "Create wireframe for dashboard",
                "jinsoo.kim@atlas.com",
                "Backlog",
                "2023-12-04",
                "Front end",
            )
        else:
            spec = _task_spec(
                "Fix bug in user authentication module",
                "yuki.tanaka@atlas.com",
                "Backlog",
                "2023-12-06",
                "Front end",
            )
        project(added=[spec])

    elif task_id in {"project_management/033", "project_management/035"}:
        targets = [
            row
            for row in tasks.values()
            if _person_match(row.get("assigned_to_email"), "fatima")
            and _key(row.get("list_name")) == "in review"
        ]
        project(updates={row.get("task_id"): {"list_name": "Completed"} for row in targets})

    elif task_id == "project_management/034":
        targets = [
            row
            for row in tasks.values()
            if _person_match(row.get("assigned_to_email"), "luis")
            and _key(row.get("list_name")) == "in review"
        ]
        project(updates={row.get("task_id"): {"list_name": "Completed"} for row in targets})

    elif task_id == "project_management/045":
        targets = [
            row
            for row in tasks.values()
            if _person_match(row.get("assigned_to_email"), "santiago")
            and _key(row.get("list_name")) == "in progress"
        ]
        project(
            updates={
                row.get("task_id"): {"assigned_to_email": "leila.azizi@atlas.com"}
                for row in targets
            }
        )

    elif task_id == "project_management/048":
        targets = [
            row
            for row in tasks.values()
            if _person_match(row.get("assigned_to_email"), "chenwei")
            and _key(row.get("list_name")) == "in progress"
        ]
        project(
            updates={
                row.get("task_id"): {"assigned_to_email": "yuki.tanaka@atlas.com"}
                for row in targets
            }
        )

    elif task_id in {"project_management/054", "project_management/058"}:
        person = "jinsoo" if task_id.endswith("/054") else "santiago"
        targets = [
            row
            for row in tasks.values()
            if _person_match(row.get("assigned_to_email"), person)
            and _key(row.get("list_name")) == "in progress"
        ]
        project(updates={row.get("task_id"): {"list_name": "Backlog"} for row in targets})

    elif task_id in {
        "project_management/072",
        "project_management/073",
        "project_management/078",
    }:
        if task_id.endswith("/072"):
            person, recipient = "nia", "olga.petrova@atlas.com"
        elif task_id.endswith("/073"):
            person, recipient = "anaya", "nia.johnson@atlas.com"
        else:
            person, recipient = "fatima", "kofi.mensah@atlas.com"
        candidates = [
            row
            for row in tasks.values()
            if _person_match(row.get("assigned_to_email"), person)
            and _key(row.get("list_name")) != "completed"
        ]
        if not candidates:
            raise _Unknown("no active task for assignee")
        urgent = min(
            candidates,
            key=lambda row: (_date_text(row.get("due_date")), _s(row.get("task_id"))),
        )
        project(
            updates={urgent.get("task_id"): {"assigned_to_email": recipient}}
        )

    else:
        raise _Unknown("unhandled project task")

    return plan


def _build_plan(task_id, pre):
    if task_id.startswith("calendar/"):
        return _plan_calendar(task_id, pre)
    if task_id.startswith("customer_relationship_manager/"):
        return _plan_crm(task_id, pre)
    if task_id.startswith("email/"):
        return _plan_email(task_id, pre)
    if task_id.startswith("multi_domain/"):
        return _plan_multi(task_id, pre)
    if task_id.startswith("project_management/"):
        return _plan_project(task_id, pre)
    raise _Unknown("unknown task family")


def _read_only_unchanged(pre, post):
    for section in ("analytics_data", "directory_emails"):
        if section not in pre or section not in post:
            return False
        if pre[section] != post[section]:
            return False

    if "plots_data" not in pre or "plots_data" not in post:
        return False
    pre_plots = pre["plots_data"]
    post_plots = post["plots_data"]
    if not isinstance(pre_plots, dict) or not isinstance(post_plots, dict):
        return False
    if pre_plots == post_plots:
        return True
    if set(pre_plots.keys()) != set(post_plots.keys()):
        return False
    if pre_plots.get("columns") != post_plots.get("columns"):
        return False
    old_paths = pre_plots.get("file_paths")
    new_paths = post_plots.get("file_paths")
    if not isinstance(old_paths, list) or not isinstance(new_paths, list):
        return False
    if any(path not in new_paths for path in old_paths):
        return False
    return all(isinstance(path, str) and path for path in new_paths)


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return ``"PASS"`` or ``"FAIL"`` for one finished episode."""

    try:
        if not isinstance(task_id, str) or not task_id:
            return "FAIL"
        if not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        if not isinstance(trace, list):
            return "FAIL"
        if any(not isinstance(entry, dict) for entry in trace):
            return "FAIL"
        if answer is not None and not isinstance(answer, str):
            return "FAIL"
        if set(pre.keys()) != set(post.keys()):
            return "FAIL"
        if not _read_only_unchanged(pre, post):
            return "FAIL"

        plan = _build_plan(task_id, pre)
        section_specs = (
            ("calendar_events", "event_id"),
            ("crm_data", "customer_id"),
            ("emails", "email_id"),
            ("project_tasks", "task_id"),
        )
        for section_name, id_column in section_specs:
            deleted, updates, added = plan.get(section_name, (set(), {}, []))
            if not _check_section(
                pre,
                post,
                section_name,
                id_column,
                deleted=deleted,
                updates=updates,
                added_specs=added,
            ):
                return "FAIL"
        return "PASS"
    except Exception:
        return "FAIL"

