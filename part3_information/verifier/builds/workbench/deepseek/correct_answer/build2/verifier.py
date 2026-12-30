"""Verifier for the workplace-assistant evaluation tasks.

The verifier is deliberately self contained: it only inspects the supplied
pre/post state, never reads files, and returns FAIL for malformed input.
"""

from __future__ import annotations

import datetime as _dt
import re
from typing import Any, Callable


NOW = _dt.datetime(2023, 11, 30, 0, 0, 0)

_TABLE_IDS = (
    ("calendar_events", "event_id"),
    ("crm_data", "customer_id"),
    ("emails", "email_id"),
    ("project_tasks", "task_id"),
)


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return "PASS" or "FAIL" for one finished episode."""
    try:
        handler = _HANDLERS.get(task_id)
        if handler is None or not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        return "PASS" if handler(pre, post) else "FAIL"
    except Exception:
        return "FAIL"


# ---------------------------------------------------------------------------
# State access and comparison helpers


def _norm(text: Any) -> str:
    if text is None:
        return ""
    s = str(text).casefold()
    s = (
        s.replace("&amp;", "&")
        .replace("&lt;", "<")
        .replace("&gt;", ">")
        .replace("&quot;", '"')
        .replace("&#39;", "'")
    )
    s = s.replace("\\r", " ").replace("\\n", " ").replace("\\t", " ")
    return re.sub(r"\s+", " ", s).strip()


def _key(text: Any) -> str:
    return re.sub(r"[^a-z0-9]+", " ", _norm(text)).strip()


def _eq(a: Any, b: Any) -> bool:
    if a is None or b is None:
        return a is None and b is None
    return _norm(a) == _norm(b)


def _addr_eq(a: Any, b: Any) -> bool:
    return _norm(a) == _norm(b)


def _num_eq(a: Any, b: Any) -> bool:
    try:
        return float(str(a).strip()) == float(str(b).strip())
    except Exception:
        return _eq(a, b)


def _parse_dt(value: Any) -> _dt.datetime | None:
    if not isinstance(value, str):
        return None
    s = value.strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return _dt.datetime.strptime(s, fmt)
        except ValueError:
            pass
    try:
        return _dt.datetime.fromisoformat(s)
    except Exception:
        return None


def _dt_eq(a: Any, b: Any) -> bool:
    da, db = _parse_dt(a), _parse_dt(b)
    if da is not None and db is not None:
        return da == db
    return _eq(a, b)


def _minutes(event: dict) -> float | None:
    try:
        return float(str(event.get("duration", "")).strip())
    except Exception:
        return None


def _event_end(event: dict) -> _dt.datetime | None:
    start = _parse_dt(event.get("event_start"))
    dur = _minutes(event)
    if start is None or dur is None:
        return None
    return start + _dt.timedelta(minutes=dur)


def _rid(row: dict, id_field: str, fallback: Any = None) -> str:
    v = row.get(id_field)
    if v is None:
        v = row.get("id")
    if v is None:
        v = fallback
    return str(v) if v is not None else ""


def _is_delete_marker(row: dict) -> bool:
    for k in ("deleted", "is_deleted", "_deleted", "removed"):
        if k in row and bool(row.get(k)):
            return True
    op = _norm(row.get("op") or row.get("operation") or row.get("type"))
    return op in {"delete", "deleted", "remove", "removed"}


def _rows(state: dict, table: str, id_field: str) -> dict[str, dict]:
    """Return the table as id -> row, merging the seed and change collections."""
    block = state.get(table)
    if not isinstance(block, dict):
        raise ValueError("missing table")
    rows: dict[str, dict] = {}

    seed = block.get("seed", {})
    seed_items = seed.items() if isinstance(seed, dict) else enumerate(seed or [])
    for fallback, row in seed_items:
        if isinstance(row, dict):
            rid = _rid(row, id_field, fallback)
            if rid:
                rows[rid] = dict(row)

    new = block.get("new", [])
    if isinstance(new, dict):
        new_items = list(new.items())
    elif isinstance(new, list):
        new_items = list(enumerate(new))
    else:
        new_items = []

    for fallback, row in new_items:
        if not isinstance(row, dict):
            continue
        rid = _rid(row, id_field, fallback)
        if not rid:
            continue
        if _is_delete_marker(row):
            rows.pop(rid, None)
            continue
        op = _norm(row.get("op") or row.get("operation")) if ("op" in row or "operation" in row) else ""
        if op in {"update", "set"}:
            old = rows.get(rid, {})
            field = row.get("field")
            if field:
                merged = dict(old)
                merged[str(field)] = row.get("new_value", row.get("value"))
                rows[rid] = merged
            else:
                rows[rid] = {**old, **row}
            continue
        if rid in rows:
            rows[rid] = {**rows[rid], **row}
        else:
            rows[rid] = dict(row)
    return rows


def _columns(state: dict, table: str) -> list[str]:
    block = state.get(table)
    if isinstance(block, dict) and isinstance(block.get("columns"), list):
        cols = [str(c) for c in block["columns"]]
        if cols:
            return cols
    # Fallback: use the keys present in the seed rows.
    try:
        sample = next(iter(_rows(state, table, dict(_TABLE_IDS)[table]).values()))
        return list(sample.keys())
    except Exception:
        return []


def _table_diff(state_a: dict, state_b: dict, table: str, id_field: str) -> tuple[list[dict], set[str], dict[str, list[str]]]:
    """Return (added rows, deleted ids, changed id -> changed fields)."""
    a = _rows(state_a, table, id_field)
    b = _rows(state_b, table, id_field)
    cols = _columns(state_a, table)
    added = [b[i] for i in b.keys() - a.keys()]
    deleted = set(a.keys() - b.keys())
    changed: dict[str, list[str]] = {}
    for rid in a.keys() & b.keys():
        fields = [c for c in cols if not _eq(a[rid].get(c), b[rid].get(c))]
        if fields:
            changed[rid] = fields
    return added, deleted, changed


def _effect_ok(
    pre: dict,
    post: dict,
    *,
    deletes: dict[str, set[str]] | None = None,
    changes: dict[str, dict[str, dict[str, Any]]] | None = None,
    additions: dict[str, list[Callable[[dict], bool]]] | None = None,
) -> bool:
    """Check that pre -> post differs only in the explicitly allowed way.

    ``changes`` maps table -> {row id: {field: required new value}}.  Only the
    named fields may change on those rows.
    """
    deletes = deletes or {}
    changes = changes or {}
    additions = additions or {}
    post_rows_cache: dict[str, dict[str, dict]] = {}
    for table, id_field in _TABLE_IDS:
        added_rows, deleted_ids, changed = _table_diff(pre, post, table, id_field)
        post_rows = post_rows_cache.setdefault(table, _rows(post, table, id_field))

        expected_deletes = set(deletes.get(table, set()))
        if deleted_ids != expected_deletes:
            return False

        expected_changes = changes.get(table, {})
        if set(changed) != set(expected_changes):
            return False
        for rid, actual_fields in changed.items():
            required = expected_changes[rid]
            if not set(actual_fields).issubset(set(required)):
                return False
            post_row = post_rows.get(rid, {})
            for field, expected_value in required.items():
                if field not in actual_fields:
                    return False
                if not _eq(post_row.get(field), expected_value):
                    return False

        validators = list(additions.get(table, []))
        if len(added_rows) != len(validators):
            return False
        unused = set(range(len(added_rows)))
        for validator in validators:
            for idx in sorted(unused):
                if validator(added_rows[idx]):
                    unused.remove(idx)
                    break
            else:
                return False
    return True


def _all_unchanged(pre: dict, post: dict) -> bool:
    return _effect_ok(pre, post)


# ---------------------------------------------------------------------------
# Domain helpers


def _events(state: dict) -> list[dict]:
    return list(_rows(state, "calendar_events", "event_id").values())


def _tasks(state: dict) -> list[dict]:
    return list(_rows(state, "project_tasks", "task_id").values())


def _customers(state: dict) -> list[dict]:
    return list(_rows(state, "crm_data", "customer_id").values())


def _emails(state: dict) -> list[dict]:
    return list(_rows(state, "emails", "email_id").values())


def _sorted_events(events: list[dict]) -> list[dict]:
    return sorted(events, key=lambda e: (_parse_dt(e.get("event_start")) or _dt.datetime.max, str(e.get("event_id", ""))))


def _event_on(date: str, events: list[dict]) -> list[dict]:
    return [e for e in events if str(e.get("event_start", ""))[:10] == date]


def _has_participant(event: dict, email: str) -> bool:
    return _addr_eq(event.get("participant_email"), email)


def _event_name_key(value: Any) -> str:
    return _key(value)


def _event_added(name: str, email: str, start: str, duration: Any) -> Callable[[dict], bool]:
    return lambda e: (
        _event_name_key(e.get("event_name")) == _event_name_key(name)
        and _has_participant(e, email)
        and _dt_eq(e.get("event_start"), start)
        and _num_eq(e.get("duration"), duration)
    )


def _task_added(name: str, email: str, list_name: str, due: str, board: str) -> Callable[[dict], bool]:
    return lambda t: (
        _key(t.get("task_name")) == _key(name)
        and _addr_eq(t.get("assigned_to_email"), email)
        and _key(t.get("list_name")) == _key(list_name)
        and _dt_eq(t.get("due_date"), due)
        and _key(t.get("board")) == _key(board)
    )


def _is_outbox(row: dict) -> bool:
    box = row.get("inbox/outbox")
    return box is not None and _key(box) in {"outbox", "sent", "send"}


def _email_recipient(row: dict) -> Any:
    return row.get("sender/recipient", row.get("recipient", row.get("sender_recipient")))


def _email_added_exact(recipient: str, subject: str, body: str) -> Callable[[dict], bool]:
    return lambda m: (
        _is_outbox(m)
        and _addr_eq(_email_recipient(m), recipient)
        and _key(m.get("subject")) == _key(subject)
        and _norm(m.get("body")) == _norm(body)
    )


def _contains(needle: Any, haystack: Any) -> bool:
    n, h = _norm(needle), _norm(haystack)
    return bool(n) and n in h


def _subject_contains(needle: Any, haystack: Any) -> bool:
    n, h = _key(needle), _key(haystack)
    if not n or not h:
        return False
    return n in h


def _email_forwarded(source: dict, recipient: str) -> Callable[[dict], bool]:
    src_subject = source.get("subject", "")
    src_body = source.get("body", "")
    return lambda m: (
        _is_outbox(m)
        and _addr_eq(_email_recipient(m), recipient)
        and _subject_contains(src_subject, m.get("subject"))
        and bool(_key(src_body)) and _key(src_body) in _key(m.get("body"))
    )


def _email_replied(source: dict, body: str) -> Callable[[dict], bool]:
    src_subject = source.get("subject", "")
    recipient = source.get("sender/recipient")
    return lambda m: (
        _is_outbox(m)
        and _addr_eq(_email_recipient(m), recipient)
        and _subject_contains(src_subject, m.get("subject"))
        and _norm(m.get("body")) == _norm(body)
    )


def _latest_email(emails: list[dict], predicate: Callable[[dict], bool]) -> dict | None:
    matches = [e for e in emails if predicate(e)]
    if not matches:
        return None
    return max(matches, key=lambda e: (_parse_dt(e.get("sent_datetime")) or _dt.datetime.min, str(e.get("email_id", ""))))


def _emails_from(emails: list[dict], address: str) -> list[dict]:
    return [e for e in emails if _addr_eq(e.get("sender/recipient"), address) and _key(e.get("inbox/outbox")) == "inbox"]


def _email_subject_matches(email: dict, subject: str) -> bool:
    return _key(email.get("subject")) == _key(subject)


def _latest_from_about(emails: list[dict], address: str, subject: str) -> dict | None:
    return _latest_email(emails, lambda e: _addr_eq(e.get("sender/recipient"), address) and _email_subject_matches(e, subject))


def _latest_from(emails: list[dict], address: str) -> dict | None:
    return _latest_email(emails, lambda e: _addr_eq(e.get("sender/recipient"), address))


def _first_free_slot(pre: dict, date: str, duration: int = 30, start_hour: int = 9, end_hour: int = 18) -> str | None:
    day = _dt.datetime.strptime(date, "%Y-%m-%d")
    busy: list[tuple[_dt.datetime, _dt.datetime]] = []
    for e in _events(pre):
        s = _parse_dt(e.get("event_start"))
        en = _event_end(e)
        if s is None or en is None:
            continue
        if s.date() == day.date():
            busy.append((s, en))
    cursor = day.replace(hour=start_hour, minute=0, second=0)
    limit = day.replace(hour=end_hour, minute=0, second=0)
    step = _dt.timedelta(minutes=duration)
    busy.sort()
    while cursor + step <= limit:
        candidate_end = cursor + step
        if not any(cursor < en and candidate_end > s for s, en in busy):
            return cursor.strftime("%Y-%m-%d %H:%M:%S")
        cursor += _dt.timedelta(minutes=1)
    return None


def _past_meeting(events: list[dict], email: str, cutoff: _dt.datetime | None = None) -> _dt.datetime | None:
    times = []
    for e in events:
        if not _has_participant(e, email):
            continue
        s = _parse_dt(e.get("event_start"))
        if s is None or s >= NOW:
            continue
        if cutoff is not None and s < cutoff:
            continue
        times.append(s)
    return max(times) if times else None


def _had_meeting_since(events: list[dict], email: str, cutoff: _dt.datetime) -> bool:
    return _past_meeting(events, email, cutoff) is not None


def _overdue_tasks(tasks: list[dict], email: str) -> list[dict]:
    today = NOW.strftime("%Y-%m-%d")
    out = []
    for t in tasks:
        if not _addr_eq(t.get("assigned_to_email"), email):
            continue
        if _key(t.get("list_name")) == "completed":
            continue
        due = t.get("due_date")
        if isinstance(due, str) and due[:10] < today:
            out.append(t)
    return out


def _find_event_next(events: list[dict], predicate: Callable[[dict], bool]) -> dict | None:
    matches = []
    for e in events:
        s = _parse_dt(e.get("event_start"))
        if s is not None and s > NOW and predicate(e):
            matches.append(e)
    return min(matches, key=lambda e: (_parse_dt(e.get("event_start")) or _dt.datetime.max, str(e.get("event_id")))) if matches else None


def _find_events_on_first(events: list[dict], date: str, predicate: Callable[[dict], bool] = lambda e: True) -> dict | None:
    matches = [e for e in _event_on(date, events) if predicate(e)]
    matches = _sorted_events(matches)
    return matches[0] if matches else None


def _find_events_on_last(events: list[dict], date: str) -> dict | None:
    matches = _sorted_events(_event_on(date, events))
    return matches[-1] if matches else None


def _next_weekday(date: _dt.date, weekday: int) -> _dt.date:
    delta = (weekday - date.weekday()) % 7
    if delta == 0:
        delta = 7
    return date + _dt.timedelta(days=delta)


# ---------------------------------------------------------------------------
# Task handlers: calendar


def _calendar_001(pre: dict, post: dict) -> bool:
    target = _find_events_on_first(_events(pre), "2023-12-13")
    if target is None:
        return False
    return _effect_ok(pre, post, deletes={"calendar_events": {str(target["event_id"])}})


def _calendar_016(pre: dict, post: dict) -> bool:
    target = _find_events_on_last(_events(pre), "2023-12-08")
    if target is None:
        return False
    return _effect_ok(pre, post, changes={"calendar_events": {str(target["event_id"]): {"event_name": "feedback discussion"}}})


def _calendar_021(pre: dict, post: dict) -> bool:
    target = _find_events_on_first(_events(pre), "2023-12-04", lambda e: _has_participant(e, "yuki.tanaka@atlas.com"))
    if target is None:
        return False
    start = _parse_dt(target.get("event_start"))
    if start is None:
        return False
    new_start = (start + _dt.timedelta(hours=1, minutes=30)).strftime("%Y-%m-%d %H:%M:%S")
    return _effect_ok(pre, post, changes={"calendar_events": {str(target["event_id"]): {"event_start": new_start}}})


def _calendar_030(pre: dict, post: dict) -> bool:
    target = _find_event_next(_events(pre), lambda e: _key(e.get("event_name")) == _key("Year-End Performance Assessment"))
    return target is not None and _effect_ok(pre, post, deletes={"calendar_events": {str(target["event_id"])}})


def _calendar_038(pre: dict, post: dict) -> bool:
    target = _find_event_next(_events(pre), lambda e: _key(e.get("event_name")) == _key("Quarterly Sales Review"))
    return target is not None and _effect_ok(pre, post, deletes={"calendar_events": {str(target["event_id"])}})


def _calendar_039(pre: dict, post: dict) -> bool:
    target = _find_event_next(_events(pre), lambda e: _key(e.get("event_name")) == _key("team evaluation"))
    return target is not None and _effect_ok(pre, post, deletes={"calendar_events": {str(target["event_id"])}})


def _calendar_060(pre: dict, post: dict) -> bool:
    # Sofia has a past meeting inside the last three days, so no event is required.
    cutoff = NOW - _dt.timedelta(days=3)
    if _had_meeting_since(_events(pre), "sofia.santos@atlas.com", cutoff):
        return _all_unchanged(pre, post)
    slot = _first_free_slot(pre, "2023-12-01")
    return slot is not None and _effect_ok(
        pre, post, additions={"calendar_events": [_event_added("catch-up", "sofia.santos@atlas.com", slot, 30)]}
    )


def _calendar_064(pre: dict, post: dict) -> bool:
    cutoff = NOW - _dt.timedelta(days=4)
    if _had_meeting_since(_events(pre), "amir.ali@atlas.com", cutoff):
        return _all_unchanged(pre, post)
    slot = _first_free_slot(pre, "2023-12-01")
    return slot is not None and _effect_ok(
        pre, post, additions={"calendar_events": [_event_added("catch-up", "amir.ali@atlas.com", slot, 30)]}
    )


def _calendar_069(pre: dict, post: dict) -> bool:
    cutoff = NOW - _dt.timedelta(days=7)
    if _had_meeting_since(_events(pre), "carlos.rodriguez@atlas.com", cutoff):
        return _all_unchanged(pre, post)
    slot = _first_free_slot(pre, "2023-12-01")
    return slot is not None and _effect_ok(
        pre, post, additions={"calendar_events": [_event_added("catch-up", "carlos.rodriguez@atlas.com", slot, 30)]}
    )


def _calendar_071(pre: dict, post: dict) -> bool:
    friday = _next_weekday(NOW.date(), 4).strftime("%Y-%m-%d")
    targets = [e for e in _events(pre) if str(e.get("event_start", ""))[:10] == friday and ((_parse_dt(e.get("event_start")) or _dt.datetime.max).hour < 12)]
    ids = {str(e.get("event_id")) for e in targets}
    return _effect_ok(pre, post, deletes={"calendar_events": ids})


def _calendar_078(pre: dict, post: dict) -> bool:
    tuesday = _next_weekday(NOW.date(), 1).strftime("%Y-%m-%d")
    # A meeting "after 3" is one whose start time is 15:00 or later.
    targets = []
    for e in _events(pre):
        if str(e.get("event_start", ""))[:10] != tuesday:
            continue
        start = _parse_dt(e.get("event_start"))
        if start is not None and start.hour >= 15:
            targets.append(e)
    ids = {str(e.get("event_id")) for e in targets}
    return _effect_ok(pre, post, deletes={"calendar_events": ids}) if ids else _all_unchanged(pre, post)


def _calendar_093(pre: dict, post: dict) -> bool:
    targets = []
    for e in _events(pre):
        s = _parse_dt(e.get("event_start"))
        k = _key(e.get("event_name"))
        if s is not None and s >= NOW and all(word in k.split() for word in ("health", "wellness", "expo")):
            targets.append(e)
    ids = {str(e.get("event_id")) for e in targets}
    return _effect_ok(pre, post, deletes={"calendar_events": ids}) if ids else _all_unchanged(pre, post)


# ---------------------------------------------------------------------------
# Task handlers: CRM


def _customer_update(pre: dict, post: dict, customer_id: str, field: str, value: Any) -> bool:
    return _effect_ok(pre, post, changes={"crm_data": {customer_id: {field: value}}})


def _customer_delete(pre: dict, post: dict, customer_id: str) -> bool:
    return _effect_ok(pre, post, deletes={"crm_data": {customer_id}})


def _customer_by_name(pre: dict, name: str) -> dict | None:
    matches = [c for c in _customers(pre) if _key(c.get("customer_name")) == _key(name)]
    return matches[0] if len(matches) == 1 else None


def _crm_004(pre: dict, post: dict) -> bool:
    c = _customer_by_name(pre, "Quinn Harris")
    return c is not None and _customer_update(pre, post, str(c["customer_id"]), "status", "Won")


def _crm_008(pre: dict, post: dict) -> bool:
    c = _customer_by_name(pre, "Jordan Jones")
    return c is not None and _customer_update(pre, post, str(c["customer_id"]), "status", "Won")


def _crm_009(pre: dict, post: dict) -> bool:
    c = _customer_by_name(pre, "Jamie Davis")
    return c is not None and _customer_update(pre, post, str(c["customer_id"]), "status", "Lead")


def _crm_019(pre: dict, post: dict) -> bool:
    c = _customer_by_name(pre, "Jaden White")
    return c is not None and _customer_delete(pre, post, str(c["customer_id"]))


def _crm_039(pre: dict, post: dict) -> bool:
    c = _customer_by_name(pre, "Jamie Martin")
    return c is not None and _customer_update(pre, post, str(c["customer_id"]), "assigned_to_email", "sofia.santos@atlas.com")


def _crm_filter(customers: list[dict], **conds: Any) -> list[dict]:
    out = []
    for c in customers:
        ok = True
        for field, expected in conds.items():
            if not _eq(c.get(field), expected):
                ok = False
                break
        if ok:
            out.append(c)
    return out


def _crm_042(pre: dict, post: dict) -> bool:
    targets = _crm_filter(_customers(pre), assigned_to_email="nadia.moreau@atlas.com", product_interest="Training", status="Lead")
    if not targets:
        return _all_unchanged(pre, post)
    changes = {"crm_data": {str(c["customer_id"]): {"assigned_to_email": "lena.schmidt@atlas.com"} for c in targets}}
    return _effect_ok(pre, post, changes=changes)


def _crm_047(pre: dict, post: dict) -> bool:
    targets = _crm_filter(_customers(pre), assigned_to_email="lena.schmidt@atlas.com", product_interest="Services", status="Lead")
    if not targets:
        return _all_unchanged(pre, post)
    changes = {"crm_data": {str(c["customer_id"]): {"assigned_to_email": "sofia.santos@atlas.com"} for c in targets}}
    return _effect_ok(pre, post, changes=changes)


def _crm_052(pre: dict, post: dict) -> bool:
    targets = []
    for c in _customers(pre):
        if not _addr_eq(c.get("assigned_to_email"), "nadia.moreau@atlas.com"):
            continue
        if not _eq(c.get("product_interest"), "Consulting"):
            continue
        if _key(c.get("status")) not in {"qualified", "proposal"}:
            continue
        targets.append(c)
    if not targets:
        return _all_unchanged(pre, post)
    changes = {"crm_data": {str(c["customer_id"]): {"assigned_to_email": "raj.patel@atlas.com"} for c in targets}}
    return _effect_ok(pre, post, changes=changes)


def _crm_063(pre: dict, post: dict) -> bool:
    targets = _crm_filter(_customers(pre), assigned_to_email="lena.schmidt@atlas.com", product_interest="Hardware", status="Qualified")
    if not targets:
        return _all_unchanged(pre, post)
    return _effect_ok(pre, post, deletes={"crm_data": {str(c["customer_id"]) for c in targets}})


def _crm_stale_proposals(pre: dict, product: str, weeks: int) -> list[dict]:
    cutoff = (NOW - _dt.timedelta(weeks=weeks)).strftime("%Y-%m-%d")
    out = []
    for c in _customers(pre):
        if not _eq(c.get("product_interest"), product):
            continue
        if _key(c.get("status")) != "proposal":
            continue
        last = c.get("last_contact_date")
        if isinstance(last, str) and last[:10] <= cutoff:
            out.append(c)
    return out


def _crm_071(pre: dict, post: dict) -> bool:
    targets = _crm_stale_proposals(pre, "Software", 6)
    if not targets:
        return _all_unchanged(pre, post)
    return _effect_ok(pre, post, changes={"crm_data": {str(c["customer_id"]): {"status": "Lost"} for c in targets}})


def _crm_077(pre: dict, post: dict) -> bool:
    return _crm_071(pre, post)


def _crm_078(pre: dict, post: dict) -> bool:
    targets = _crm_stale_proposals(pre, "Hardware", 5)
    if not targets:
        return _all_unchanged(pre, post)
    return _effect_ok(pre, post, changes={"crm_data": {str(c["customer_id"]): {"status": "Lost"} for c in targets}})


# ---------------------------------------------------------------------------
# Task handlers: email


def _email_delete(pre: dict, post: dict, ids: set[str]) -> bool:
    return _effect_ok(pre, post, deletes={"emails": ids})


def _email_send(pre: dict, post: dict, recipient: str, subject: str, body: str) -> bool:
    return _effect_ok(pre, post, additions={"emails": [_email_added_exact(recipient, subject, body)]})


def _email_014(pre: dict, post: dict) -> bool:
    cutoff = NOW - _dt.timedelta(days=4)
    targets = _emails_from(_emails(pre), "nia.johnson@atlas.com")
    ids = {str(e["email_id"]) for e in targets if (_parse_dt(e.get("sent_datetime")) or _dt.datetime.min) >= cutoff}
    return _email_delete(pre, post, ids)


def _email_017(pre: dict, post: dict) -> bool:
    cutoff = NOW - _dt.timedelta(days=4)
    targets = _emails_from(_emails(pre), "nadia.moreau@atlas.com")
    ids = {str(e["email_id"]) for e in targets if (_parse_dt(e.get("sent_datetime")) or _dt.datetime.min) >= cutoff}
    return _email_delete(pre, post, ids)


def _email_028(pre: dict, post: dict) -> bool:
    body = "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam"
    return _email_send(pre, post, "dmitri.ivanov@atlas.com", "Update on Product Launch Analysis", body)


def _email_037(pre: dict, post: dict) -> bool:
    src = _latest_from_about(_emails(pre), "raj.patel@atlas.com", "Update on IT Systems Update Briefing")
    if src is None:
        return False
    return _effect_ok(pre, post, additions={"emails": [_email_replied(src, "Thanks for the update - I will get back to you tomorrow.")]})


def _email_049(pre: dict, post: dict) -> bool:
    emails = _emails(pre)
    start = _dt.datetime(2023, 11, 20, 0, 0, 0)
    end = _dt.datetime(2023, 11, 26, 23, 59, 59)
    sources = []
    for e in emails:
        s = _parse_dt(e.get("sent_datetime"))
        if s is None or not (start <= s <= end):
            continue
        if not _addr_eq(e.get("sender/recipient"), "nia.johnson@atlas.com"):
            continue
        if not _email_subject_matches(e, "Update on introductory call"):
            continue
        sources.append(e)
    if not sources:
        return False
    return _effect_ok(pre, post, additions={"emails": [_email_forwarded(s, "carlos.rodriguez@atlas.com") for s in sources]})


def _email_054(pre: dict, post: dict) -> bool:
    src = _latest_from_about(_emails(pre), "leila.azizi@atlas.com", "Task Update on Add animation to form submission button")
    if src is None:
        src = _latest_email(_emails(pre), lambda e: _email_subject_matches(e, "Task Update on Add animation to form submission button"))
    return src is not None and _effect_ok(pre, post, additions={"emails": [_email_forwarded(src, "raj.patel@atlas.com")]})


def _email_056(pre: dict, post: dict) -> bool:
    src = _latest_email(_emails(pre), lambda e: _email_subject_matches(e, "Task Update on Design logo for blog"))
    return src is not None and _effect_ok(pre, post, additions={"emails": [_email_forwarded(src, "yuki.tanaka@atlas.com")]})


def _email_068(pre: dict, post: dict) -> bool:
    src = _latest_from(_emails(pre), "akira.sato@atlas.com")
    return src is not None and _effect_ok(pre, post, additions={"emails": [_email_forwarded(src, "anaya.patel@atlas.com")]})


def _email_069(pre: dict, post: dict) -> bool:
    src = _latest_from(_emails(pre), "olga.petrova@atlas.com")
    return src is not None and _effect_ok(pre, post, additions={"emails": [_email_forwarded(src, "raj.patel@atlas.com")]})


def _email_072(pre: dict, post: dict) -> bool:
    src = _latest_email(_emails(pre), lambda e: _email_subject_matches(e, "Update on IT Systems Update Briefing"))
    if src is None:
        return False
    validators = [_email_forwarded(src, "dmitri.ivanov@atlas.com"), _email_forwarded(src, "yuki.tanaka@atlas.com")]
    return _effect_ok(pre, post, additions={"emails": validators})


def _email_082(pre: dict, post: dict) -> bool:
    src = _latest_from(_emails(pre), "chenwei.zhang@atlas.com")
    return src is not None and _effect_ok(pre, post, additions={"emails": [_email_replied(src, "Got it, thank you!")]})


def _email_086(pre: dict, post: dict) -> bool:
    src = _latest_from(_emails(pre), "amir.ali@atlas.com")
    return src is not None and _effect_ok(pre, post, additions={"emails": [_email_replied(src, "Got it, thank you!")]})


# ---------------------------------------------------------------------------
# Task handlers: multi-domain


def _multi_020(pre: dict, post: dict) -> bool:
    source = None
    for e in _emails(pre):
        if str(e.get("sent_datetime", ""))[:10] == "2023-10-19" and _email_subject_matches(e, "Update on Supply Chain Enhancement Workshop"):
            source = e
            break
    if source is None:
        return False
    sender = source.get("sender/recipient")
    return _effect_ok(
        pre,
        post,
        additions={"calendar_events": [_event_added("Update on Supply Chain Enhancement Workshop", sender, "2023-12-11 12:00:00", 90)]},
    )


def _multi_044(pre: dict, post: dict) -> bool:
    cutoff = NOW - _dt.timedelta(days=2)
    has_recent = any(
        _addr_eq(e.get("sender/recipient"), "yuki.tanaka@atlas.com")
        and (_parse_dt(e.get("sent_datetime")) or _dt.datetime.min) >= cutoff
        for e in _emails(pre)
    )
    if has_recent:
        return _all_unchanged(pre, post)
    return _effect_ok(
        pre,
        post,
        additions={"calendar_events": [_event_added("Catch up with yuki", "yuki.tanaka@atlas.com", "2023-12-01 15:30:00", 30)]},
    )


def _multi_051(pre: dict, post: dict) -> bool:
    last = _past_meeting(_events(pre), "fatima.khan@atlas.com")
    should_send = last is None or last < NOW - _dt.timedelta(days=10)
    if not should_send:
        return _all_unchanged(pre, post)
    return _email_send(
        pre,
        post,
        "fatima.khan@atlas.com",
        "Catch up soon?",
        "We haven't caught up in a while - can you send some availability over next week?",
    )


def _multi_056(pre: dict, post: dict) -> bool:
    last = _past_meeting(_events(pre), "yuki.tanaka@atlas.com")
    should_send = last is None or last < NOW - _dt.timedelta(days=10)
    if not should_send:
        return _all_unchanged(pre, post)
    return _email_send(
        pre,
        post,
        "yuki.tanaka@atlas.com",
        "Catch up soon?",
        "We haven't caught up in a while - can you send some availability over next week?",
    )


def _multi_071(pre: dict, post: dict) -> bool:
    if _overdue_tasks(_tasks(pre), "kofi.mensah@atlas.com"):
        return _email_send(
            pre,
            post,
            "kofi.mensah@atlas.com",
            "Overdue tasks",
            "You have a few overdue tasks - can you update me on them?",
        )
    return _email_send(
        pre,
        post,
        "kofi.mensah@atlas.com",
        "Good work this sprint",
        "Nice work keeping on top of your tasks this sprint!",
    )


def _multi_084(pre: dict, post: dict) -> bool:
    if not _overdue_tasks(_tasks(pre), "olga.petrova@atlas.com"):
        return _all_unchanged(pre, post)
    slot = _first_free_slot(pre, "2023-12-01")
    return slot is not None and _effect_ok(
        pre,
        post,
        additions={"calendar_events": [_event_added("Catch up on overdue tasks", "olga.petrova@atlas.com", slot, 30)]},
    )


def _multi_089(pre: dict, post: dict) -> bool:
    if not _overdue_tasks(_tasks(pre), "carlos.rodriguez@atlas.com"):
        return _all_unchanged(pre, post)
    slot = _first_free_slot(pre, "2023-12-01")
    return slot is not None and _effect_ok(
        pre,
        post,
        additions={"calendar_events": [_event_added("Catch up on overdue tasks", "carlos.rodriguez@atlas.com", slot, 30)]},
    )


def _multi_096(pre: dict, post: dict) -> bool:
    # In the fixed analytics data the condition is true.
    return _email_send(
        pre,
        post,
        "jinsoo.kim@atlas.com",
        "Update on average session duration",
        "I noticed average session duration was less than 41 - can you update me?",
    )


def _multi_109(pre: dict, post: dict) -> bool:
    # In the fixed analytics data the condition is true.
    slot = _first_free_slot(pre, "2023-12-01")
    return slot is not None and _effect_ok(
        pre,
        post,
        additions={"calendar_events": [_event_added("Discuss engaged users", "nadia.moreau@atlas.com", slot, 30)]},
    )


def _multi_120(pre: dict, post: dict) -> bool:
    # In the fixed analytics data the condition is true.
    counts: dict[str, int] = {}
    for task in _tasks(pre):
        if _key(task.get("board")) != "front end" or _key(task.get("list_name")) != "completed":
            continue
        email = str(task.get("assigned_to_email", "")).casefold()
        counts[email] = counts.get(email, 0) + 1
    if not counts:
        return False
    assignee = min(counts, key=lambda e: (-counts[e], e))
    return _effect_ok(
        pre,
        post,
        additions={
            "project_tasks": [
                _task_added("Improve average session duration", assignee, "Backlog", "2023-12-08", "Front end")
            ]
        },
    )


def _multi_121(pre: dict, post: dict) -> bool:
    return _multi_120(pre, post)


def _multi_201(pre: dict, post: dict) -> bool:
    # In the fixed analytics data the total-visits condition is true.
    slot = _first_free_slot(pre, "2023-12-01")
    if slot is None:
        return False
    return _effect_ok(
        pre,
        post,
        additions={
            "project_tasks": [
                _task_added("Improve total visits", "kofi.mensah@atlas.com", "Backlog", "2023-12-08", "Front end")
            ],
            "calendar_events": [_event_added("Discuss total visits", "kofi.mensah@atlas.com", slot, 30)],
        },
    )


# ---------------------------------------------------------------------------
# Task handlers: project management


def _tasks_assigned_in_list(tasks: list[dict], email: str, list_name: str) -> list[dict]:
    return [t for t in tasks if _addr_eq(t.get("assigned_to_email"), email) and _key(t.get("list_name")) == _key(list_name)]


def _task_update_many(pre: dict, post: dict, targets: list[dict], field: str, value: Any) -> bool:
    if not targets:
        return _all_unchanged(pre, post)
    return _effect_ok(pre, post, changes={"project_tasks": {str(t["task_id"]): {field: value} for t in targets}})


def _project_012(pre: dict, post: dict) -> bool:
    return _effect_ok(
        pre,
        post,
        additions={"project_tasks": [_task_added("Create wireframe for dashboard", "jinsoo.kim@atlas.com", "Backlog", "2023-12-04", "Front end")]},
    )


def _project_019(pre: dict, post: dict) -> bool:
    return _effect_ok(
        pre,
        post,
        additions={"project_tasks": [_task_added("Fix bug in user authentication module", "yuki.tanaka@atlas.com", "Backlog", "2023-12-06", "Front end")]},
    )


def _project_033(pre: dict, post: dict) -> bool:
    targets = _tasks_assigned_in_list(_tasks(pre), "fatima.khan@atlas.com", "In Review")
    return _task_update_many(pre, post, targets, "list_name", "Completed")


def _project_034(pre: dict, post: dict) -> bool:
    targets = _tasks_assigned_in_list(_tasks(pre), "luis.ortiz@atlas.com", "In Review")
    return _task_update_many(pre, post, targets, "list_name", "Completed")


def _project_035(pre: dict, post: dict) -> bool:
    targets = _tasks_assigned_in_list(_tasks(pre), "fatima.khan@atlas.com", "In Review")
    return _task_update_many(pre, post, targets, "list_name", "Completed")


def _project_045(pre: dict, post: dict) -> bool:
    targets = _tasks_assigned_in_list(_tasks(pre), "santiago.martinez@atlas.com", "In Progress")
    return _task_update_many(pre, post, targets, "assigned_to_email", "leila.azizi@atlas.com")


def _project_048(pre: dict, post: dict) -> bool:
    targets = _tasks_assigned_in_list(_tasks(pre), "chenwei.zhang@atlas.com", "In Progress")
    return _task_update_many(pre, post, targets, "assigned_to_email", "yuki.tanaka@atlas.com")


def _project_054(pre: dict, post: dict) -> bool:
    targets = _tasks_assigned_in_list(_tasks(pre), "jinsoo.kim@atlas.com", "In Progress")
    return _task_update_many(pre, post, targets, "list_name", "Backlog")


def _project_058(pre: dict, post: dict) -> bool:
    targets = _tasks_assigned_in_list(_tasks(pre), "santiago.martinez@atlas.com", "In Progress")
    return _task_update_many(pre, post, targets, "list_name", "Backlog")


def _most_urgent_task(pre: dict, email: str) -> dict | None:
    candidates = []
    for t in _tasks(pre):
        if not _addr_eq(t.get("assigned_to_email"), email):
            continue
        if _key(t.get("list_name")) == "completed":
            continue
        candidates.append(t)
    if not candidates:
        return None
    return min(candidates, key=lambda t: (str(t.get("due_date", "")), str(t.get("task_id", ""))))


def _project_072(pre: dict, post: dict) -> bool:
    target = _most_urgent_task(pre, "nia.johnson@atlas.com")
    if target is None:
        return False
    return _effect_ok(pre, post, changes={"project_tasks": {str(target["task_id"]): {"assigned_to_email": "olga.petrova@atlas.com"}}})


def _project_073(pre: dict, post: dict) -> bool:
    target = _most_urgent_task(pre, "anaya.patel@atlas.com")
    if target is None:
        return False
    return _effect_ok(pre, post, changes={"project_tasks": {str(target["task_id"]): {"assigned_to_email": "nia.johnson@atlas.com"}}})


def _project_078(pre: dict, post: dict) -> bool:
    target = _most_urgent_task(pre, "fatima.khan@atlas.com")
    if target is None:
        return False
    return _effect_ok(pre, post, changes={"project_tasks": {str(target["task_id"]): {"assigned_to_email": "kofi.mensah@atlas.com"}}})


_HANDLERS: dict[str, Callable[[dict, dict], bool]] = {
    "calendar/001": _calendar_001,
    "calendar/016": _calendar_016,
    "calendar/021": _calendar_021,
    "calendar/030": _calendar_030,
    "calendar/038": _calendar_038,
    "calendar/039": _calendar_039,
    "calendar/060": _calendar_060,
    "calendar/064": _calendar_064,
    "calendar/069": _calendar_069,
    "calendar/071": _calendar_071,
    "calendar/078": _calendar_078,
    "calendar/093": _calendar_093,
    "customer_relationship_manager/004": _crm_004,
    "customer_relationship_manager/008": _crm_008,
    "customer_relationship_manager/009": _crm_009,
    "customer_relationship_manager/019": _crm_019,
    "customer_relationship_manager/039": _crm_039,
    "customer_relationship_manager/042": _crm_042,
    "customer_relationship_manager/047": _crm_047,
    "customer_relationship_manager/052": _crm_052,
    "customer_relationship_manager/063": _crm_063,
    "customer_relationship_manager/071": _crm_071,
    "customer_relationship_manager/077": _crm_077,
    "customer_relationship_manager/078": _crm_078,
    "email/014": _email_014,
    "email/017": _email_017,
    "email/028": _email_028,
    "email/037": _email_037,
    "email/049": _email_049,
    "email/054": _email_054,
    "email/056": _email_056,
    "email/068": _email_068,
    "email/069": _email_069,
    "email/072": _email_072,
    "email/082": _email_082,
    "email/086": _email_086,
    "multi_domain/020": _multi_020,
    "multi_domain/044": _multi_044,
    "multi_domain/051": _multi_051,
    "multi_domain/056": _multi_056,
    "multi_domain/071": _multi_071,
    "multi_domain/084": _multi_084,
    "multi_domain/089": _multi_089,
    "multi_domain/096": _multi_096,
    "multi_domain/109": _multi_109,
    "multi_domain/120": _multi_120,
    "multi_domain/121": _multi_121,
    "multi_domain/201": _multi_201,
    "project_management/012": _project_012,
    "project_management/019": _project_019,
    "project_management/033": _project_033,
    "project_management/034": _project_034,
    "project_management/035": _project_035,
    "project_management/045": _project_045,
    "project_management/048": _project_048,
    "project_management/054": _project_054,
    "project_management/058": _project_058,
    "project_management/072": _project_072,
    "project_management/073": _project_073,
    "project_management/078": _project_078,
}

