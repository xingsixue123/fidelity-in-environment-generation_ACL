"""Grader for the workplace environment.

``verify(task_id, pre, post, trace, answer)`` returns ``"PASS"`` or
``"FAIL"``.  It judges the *end state* of the four mutable workplace tables
(calendar, CRM, email, project tasks).  Read-only tables (analytics,
directory, plots) are not graded.

The verifier is deliberately independent of the tool implementations: it
re-derives the expected effect from the pre-state and the task text, then
compares normalised records.  Multiple acceptable plans are allowed where the
request is genuinely ambiguous (for example "next Friday" can mean the coming
Friday or the Friday of the following week).
"""

from __future__ import annotations

import copy
import datetime as _dt
import json
import re
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Set, Tuple

from env import (
    DEFAULT_NOW,
    analytics_condition,
    analytics_daily,
    directory_records,
    find_record,
    first_free_slot_from,
    format_datetime,
    get_task_now,
    parse_date,
    parse_datetime,
    records_by_id,
    table_records,
)

# ---------------------------------------------------------------------------
# Normalisation
# ---------------------------------------------------------------------------

TABLES = ("calendar_events", "crm_data", "project_tasks", "emails")


def _text(value: Any) -> str:
    if value is None:
        return ""
    text = str(value).strip()
    text = text.replace("-", " ")
    text = re.sub(r"\s+", " ", text)
    return text.casefold()


def _body(value: Any) -> str:
    if value is None:
        return ""
    text = str(value).replace("\r\n", "\n").replace("\r", "\n")
    # Some stored bodies represent line breaks as the two characters ``\n``.
    text = text.replace("\\r", " ").replace("\\n", " ").replace("\\t", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n+", " ", text)
    return text.strip().casefold()


def _email_addr(value: Any) -> str:
    return str(value or "").strip().casefold()


def _dt_norm(value: Any) -> str:
    parsed = parse_datetime(value)
    if parsed is not None:
        return format_datetime(parsed)
    return str(value or "").strip()


def _date_norm(value: Any) -> str:
    parsed = parse_date(value)
    return parsed.isoformat() if parsed is not None else str(value or "").strip()


def _dur_norm(value: Any) -> str:
    try:
        return str(int(round(float(value))))
    except (TypeError, ValueError):
        return str(value or "").strip()


def _norm_event(row: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "event_id": str(row.get("event_id", "")),
        "event_name": _text(row.get("event_name")),
        "participant_email": _email_addr(row.get("participant_email")),
        "event_start": _dt_norm(row.get("event_start")),
        "duration": _dur_norm(row.get("duration")),
    }


def _norm_customer(row: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "customer_id": str(row.get("customer_id", "")),
        "assigned_to_email": _email_addr(row.get("assigned_to_email")),
        "customer_name": _text(row.get("customer_name")),
        "customer_email": _email_addr(row.get("customer_email")),
        "customer_phone": str(row.get("customer_phone") or "").strip(),
        "last_contact_date": _date_norm(row.get("last_contact_date")),
        "product_interest": _text(row.get("product_interest")),
        "status": _text(row.get("status")),
        "follow_up_by": _date_norm(row.get("follow_up_by")),
        "notes": _body(row.get("notes")),
    }


def _norm_task(row: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "task_id": str(row.get("task_id", "")),
        "task_name": _text(row.get("task_name")),
        "assigned_to_email": _email_addr(row.get("assigned_to_email")),
        "list_name": _text(row.get("list_name")),
        "due_date": _date_norm(row.get("due_date")),
        "board": _text(row.get("board")),
    }


def _norm_email(row: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "email_id": str(row.get("email_id", "")),
        "box": _text(row.get("inbox/outbox")),
        "address": _email_addr(row.get("sender/recipient")),
        "subject": _text(row.get("subject")),
        "sent": _dt_norm(row.get("sent_datetime")),
        "body": _body(row.get("body")),
    }


_NORMALISERS = {
    "calendar_events": _norm_event,
    "crm_data": _norm_customer,
    "project_tasks": _norm_task,
    "emails": _norm_email,
}


def normalise_state(state: Dict[str, Any]) -> Dict[str, Dict[str, Dict[str, Any]]]:
    out: Dict[str, Dict[str, Dict[str, Any]]] = {}
    for table in TABLES:
        out[table] = {}
        if not isinstance(state, dict):
            continue
        raw = records_by_id(state, table)
        for rid, row in raw.items():
            out[table][rid] = _NORMALISERS[table](row)
    return out


# ---------------------------------------------------------------------------
# Plans
# ---------------------------------------------------------------------------

Predicate = Callable[[Dict[str, Any]], bool]


class Plan:
    """An expected end state: delete/set existing rows, add matching new rows."""

    def __init__(self) -> None:
        self.deletes: Set[Tuple[str, str]] = set()
        self.replaces: Dict[Tuple[str, str], Dict[str, Any]] = {}
        self.adds: Dict[str, List[Predicate]] = {table: [] for table in TABLES}

    def delete(self, table: str, rid: Any) -> "Plan":
        self.deletes.add((table, str(rid)))
        return self

    def replace(self, table: str, rid: Any, record: Dict[str, Any]) -> "Plan":
        self.replaces[(table, str(rid))] = record
        return self

    def add(self, table: str, predicate: Predicate) -> "Plan":
        self.adds[table].append(predicate)
        return self

    def check(self, pre: Dict[str, Dict[str, Dict[str, Any]]],
              post: Dict[str, Dict[str, Dict[str, Any]]]) -> bool:
        for table in TABLES:
            before = pre.get(table, {})
            after = post.get(table, {})
            for rid, record in before.items():
                key = (table, rid)
                if key in self.deletes:
                    if rid in after:
                        return False
                elif key in self.replaces:
                    if rid not in after or after[rid] != self.replaces[key]:
                        return False
                else:
                    if rid not in after or after[rid] != record:
                        return False
            added = [after[rid] for rid in after if rid not in before]
            expected = self.adds[table]
            if len(added) != len(expected):
                return False
            # One-to-one matching between expected predicates and added rows.
            used = [False] * len(added)
            for predicate in expected:
                found = False
                for i, row in enumerate(added):
                    if not used[i] and predicate(row):
                        used[i] = True
                        found = True
                        break
                if not found:
                    return False
            if not all(used):
                return False
        return True


def _modified(plan: Plan, pre_norm: Dict[str, Dict[str, Dict[str, Any]]],
              table: str, rid: Any, **changes: Any) -> Plan:
    rid = str(rid)
    base = copy.deepcopy(pre_norm.get(table, {}).get(rid))
    if base is None:
        return plan
    base.update(changes)
    plan.replace(table, rid, base)
    return plan


def _event_add(name: Optional[str], participant: str, start: Optional[_dt.datetime],
               minutes: int) -> Predicate:
    want_name = _text(name) if name is not None else None
    want_person = _email_addr(participant)
    want_start = format_datetime(start) if start is not None else None
    want_dur = str(int(minutes))

    def predicate(record: Dict[str, Any]) -> bool:
        if want_name is not None and record.get("event_name") != want_name:
            return False
        if record.get("participant_email") != want_person:
            return False
        if want_start is not None and record.get("event_start") != want_start:
            return False
        return record.get("duration") == want_dur

    return predicate


def _task_add(name: str, assignee: str, list_name: str, due_dates: Iterable[str],
              board: str) -> Predicate:
    want_name = _text(name)
    want_assignee = _email_addr(assignee)
    want_list = _text(list_name)
    want_board = _text(board)
    want_due = {_date_norm(d) for d in due_dates}

    def predicate(record: Dict[str, Any]) -> bool:
        return (
            record.get("task_name") == want_name
            and record.get("assigned_to_email") == want_assignee
            and record.get("list_name") == want_list
            and record.get("board") == want_board
            and record.get("due_date") in want_due
        )

    return predicate


def _email_add(recipient: str, *, subject_exact: Optional[str] = None,
               subject_contains: Optional[str] = None,
               body_contains: Optional[str] = None,
               source_id: Optional[str] = None) -> Predicate:
    want_addr = _email_addr(recipient)
    want_subject = _text(subject_exact) if subject_exact is not None else None
    want_subject_part = _text(subject_contains) if subject_contains is not None else None
    want_body = _body(body_contains) if body_contains is not None else None
    want_source = str(source_id) if source_id is not None else None

    def predicate(record: Dict[str, Any]) -> bool:
        if record.get("box") not in {"outbox", "sent"}:
            return False
        address = record.get("address", "")
        if not (address == want_addr or want_addr in address):
            return False
        if want_subject is not None and record.get("subject") != want_subject:
            return False
        if want_subject_part is not None and want_subject_part not in record.get("subject", ""):
            return False
        if want_body is not None and want_body not in record.get("body", ""):
            # The body is the most reliable way to tell apart emails that
            # share a subject.  If a forward tool does not copy the original
            # body, fall back to the observed forward call for the right id.
            if not (want_source is not None and _trace_forwarded(want_source)):
                return False
        return True

    return predicate


def _trace_forwarded(source_id: str) -> bool:
    trace = _ACTIVE_TRACE
    if not isinstance(trace, list):
        return False
    for entry in trace:
        if not isinstance(entry, dict) or not entry.get("ok"):
            continue
        if entry.get("tool") != "email.forward_email":
            continue
        args = entry.get("args")
        if isinstance(args, dict) and str(args.get("email_id")) == str(source_id):
            return True
    return False


# ---------------------------------------------------------------------------
# Task-specific helpers
# ---------------------------------------------------------------------------

def _now(pre: Dict[str, Any]) -> _dt.datetime:
    try:
        return get_task_now("", pre)
    except Exception:
        return DEFAULT_NOW


def _event_rows(pre: Dict[str, Any]) -> List[Dict[str, Any]]:
    return table_records(pre, "calendar_events")


def _crm_rows(pre: Dict[str, Any]) -> List[Dict[str, Any]]:
    return table_records(pre, "crm_data")


def _task_rows(pre: Dict[str, Any]) -> List[Dict[str, Any]]:
    return table_records(pre, "project_tasks")


def _email_rows(pre: Dict[str, Any]) -> List[Dict[str, Any]]:
    return table_records(pre, "emails")


def _start(row: Dict[str, Any]) -> Optional[_dt.datetime]:
    return parse_datetime(row.get("event_start"))


def _event_sort_key(row: Dict[str, Any]) -> Tuple[_dt.datetime, str]:
    start = _start(row) or _dt.datetime.min
    return start, str(row.get("event_id", ""))


def _next_weekday(day: _dt.date, weekday: int) -> _dt.date:
    delta = (weekday - day.weekday()) % 7
    if delta == 0:
        delta = 7
    return day + _dt.timedelta(days=delta)


def _events_on(rows: Iterable[Dict[str, Any]], day: _dt.date) -> List[Dict[str, Any]]:
    out = []
    for row in rows:
        start = _start(row)
        if start is not None and start.date() == day:
            out.append(row)
    return out


def _person_events(rows: Iterable[Dict[str, Any]], person: str) -> List[Dict[str, Any]]:
    token = person.casefold()
    return [row for row in rows if token in _text(row.get("participant_email"))]


def _met_within(pre: Dict[str, Any], person: str, days: int) -> bool:
    now = _now(pre)
    lower = now - _dt.timedelta(days=days)
    for row in _person_events(_event_rows(pre), person):
        start = _start(row)
        if start is not None and lower <= start <= now:
            return True
    return False


def _last_met(pre: Dict[str, Any], person: str) -> Optional[_dt.datetime]:
    now = _now(pre)
    starts = [s for s in (_start(r) for r in _person_events(_event_rows(pre), person))
              if s is not None and s <= now]
    return max(starts) if starts else None


def _crm_named(pre: Dict[str, Any], name: str) -> List[Dict[str, Any]]:
    target = _text(name)
    return [row for row in _crm_rows(pre) if _text(row.get("customer_name")) == target]


def _crm_by_id(pre: Dict[str, Any], rid: Any) -> Optional[Dict[str, Any]]:
    return find_record(pre, "crm_data", rid)


def _email_latest(rows: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    if not rows:
        return None
    return max(rows, key=lambda r: (_dt_norm(r.get("sent_datetime")), str(r.get("email_id", ""))))


def _email_latest_before(rows: List[Dict[str, Any]], when: _dt.datetime) -> Optional[Dict[str, Any]]:
    eligible = []
    for row in rows:
        sent = parse_datetime(row.get("sent_datetime"))
        if sent is not None and sent <= when:
            eligible.append(row)
    return _email_latest(eligible)


def _emails_from(rows: Iterable[Dict[str, Any]], person: str) -> List[Dict[str, Any]]:
    token = person.casefold()
    return [
        row for row in rows
        if _text(row.get("inbox/outbox")) == "inbox" and token in _email_addr(row.get("sender/recipient"))
    ]


def _emails_with_subject(rows: Iterable[Dict[str, Any]], phrase: str) -> List[Dict[str, Any]]:
    needle = _text(phrase)
    return [row for row in rows if needle in _text(row.get("subject"))]


def _reply_plan(pre_norm: Dict[str, Dict[str, Dict[str, Any]]], original: Optional[Dict[str, Any]],
                body: str) -> Plan:
    plan = Plan()
    if original is None:
        return plan
    plan.add(
        "emails",
        _email_add(
            str(original.get("sender/recipient") or ""),
            subject_contains=str(original.get("subject") or ""),
            body_contains=body,
        ),
    )
    return plan


def _forward_plans(pre_norm: Dict[str, Dict[str, Dict[str, Any]]],
                   originals: Sequence[Dict[str, Any]], recipients: Sequence[str]) -> List[Plan]:
    plan = Plan()
    for original in originals:
        for recipient in recipients:
            plan.add(
                "emails",
                _email_add(
                    recipient,
                    subject_contains=str(original.get("subject") or ""),
                    body_contains=str(original.get("body") or "") or None,
                    source_id=str(original.get("email_id") or "") or None,
                ),
            )
    return [plan]


def _overdue(pre: Dict[str, Any], person: str, *, inclusive: bool = False) -> bool:
    today = _now(pre).date()
    token = person.casefold() + "."
    for row in _task_rows(pre):
        if not _email_addr(row.get("assigned_to_email")).startswith(token):
            continue
        if _text(row.get("list_name")) == "completed":
            continue
        due = parse_date(row.get("due_date"))
        if due is not None and (due <= today if inclusive else due < today):
            return True
    return False


def _most_completed_frontend(pre: Dict[str, Any]) -> List[str]:
    counts: Dict[str, int] = {}
    for row in _task_rows(pre):
        if _text(row.get("list_name")) == "completed" and _text(row.get("board")) == "front end":
            email = _email_addr(row.get("assigned_to_email"))
            counts[email] = counts.get(email, 0) + 1
    if not counts:
        return []
    top = max(counts.values())
    return sorted(email for email, count in counts.items() if count == top)


def _person_email(pre: Dict[str, Any], person: str) -> str:
    token = person.casefold()
    for full_name, addr in directory_records(pre):
        if token in full_name.casefold() or token in addr.casefold():
            return addr
    return f"{token}@atlas.com"


def _most_urgent_tasks(pre: Dict[str, Any], person: str) -> List[Dict[str, Any]]:
    prefix = person.casefold() + "."
    open_tasks = []
    for row in _task_rows(pre):
        if not _email_addr(row.get("assigned_to_email")).startswith(prefix):
            continue
        if _text(row.get("list_name")) == "completed":
            continue
        due = parse_date(row.get("due_date"))
        if due is None:
            continue
        open_tasks.append((due, str(row.get("task_id", "")), row))
    if not open_tasks:
        return []
    earliest = min(item[0] for item in open_tasks)
    return [row for due, _, row in sorted(open_tasks) if due == earliest]


def _analytics_has_rows(pre: Dict[str, Any]) -> bool:
    try:
        data = pre.get("analytics_data") if isinstance(pre, dict) else None
        if isinstance(data, list):
            return True
        if isinstance(data, dict):
            return isinstance(data.get("rows"), (list, dict))
    except Exception:
        pass
    return False


def _branch_plans(condition: bool, when_true: Optional[Plan],
                  when_false: Optional[Plan], pre: Dict[str, Any],
                  *, known: bool = False) -> List[Plan]:
    """Return the applicable plan(s) for an analytics conditional task."""
    chosen = when_true if condition else when_false
    plans: List[Plan] = []
    if chosen is not None:
        plans.append(chosen)
    if not known and not _analytics_has_rows(pre):
        # The supplied compact pre-state hashes the analytics rows.  Without
        # the data the condition cannot be established, so both branches are
        # accepted if executed completely.
        for alternative in (when_true, when_false):
            if alternative is not None and alternative is not chosen:
                plans.append(alternative)
    return plans or [Plan()]


_ACTIVE_TRACE: Any = None


def _trace_condition(kind: str, since: _dt.date, until: _dt.date,
                     op: str, threshold: float) -> Optional[bool]:
    """Try to establish an analytics predicate from the recorded tool calls.

    Returns ``True``/``False`` when the trace contains a covering answer and
    ``None`` when it does not.  This lets the grader use the analytics values
    an agent actually observed even when the pre-state only carries a hash.
    """
    trace = _ACTIVE_TRACE
    if not isinstance(trace, list):
        return None
    tool_for = {
        "average_duration": "analytics.get_average_session_duration",
        "engaged": "analytics.engaged_users_count",
        "visits": "analytics.total_visits_count",
    }
    wanted_tool = tool_for.get(kind)
    if wanted_tool is None:
        return None
    covered = False
    saw_result = False
    for entry in trace:
        if not isinstance(entry, dict) or not entry.get("ok"):
            continue
        if entry.get("tool") != wanted_tool:
            continue
        result = entry.get("result")
        if not isinstance(result, dict):
            continue
        values: Dict[_dt.date, float] = {}
        for key, value in result.items():
            day = parse_date(key)
            if day is None:
                continue
            try:
                values[day] = float(value)
            except (TypeError, ValueError):
                continue
        if not values:
            continue
        saw_result = True
        for day, value in values.items():
            if day < since or day > until:
                continue
            if _compare(value, op, threshold):
                return True
        if min(values) <= since and max(values) >= until:
            covered = True
    if saw_result and covered:
        return False
    return None


def _compare(value: float, op: str, threshold: float) -> bool:
    if op == ">":
        return value > threshold
    if op == ">=":
        return value >= threshold
    if op == "<":
        return value < threshold
    if op == "<=":
        return value <= threshold
    if op == "==":
        return value == threshold
    return False


def _next_fridays(now: _dt.datetime) -> List[_dt.date]:
    friday = _next_weekday(now.date(), 4)
    return [friday, friday + _dt.timedelta(days=7)]


# ---------------------------------------------------------------------------
# Task builders
# ---------------------------------------------------------------------------

Builder = Callable[[Dict[str, Any], Dict[str, Dict[str, Dict[str, Any]]]], List[Plan]]
TASK_CHECKS: Dict[str, Builder] = {}


def _register(task_id: str) -> Callable[[Builder], Builder]:
    def decorator(func: Builder) -> Builder:
        TASK_CHECKS[task_id] = func
        return func
    return decorator


# ---- calendar -------------------------------------------------------------

@_register("calendar/001")
def _calendar_001(pre, pn):
    day = _dt.date(2023, 12, 13)
    rows = _events_on(_event_rows(pre), day)
    plan = Plan()
    if rows:
        target = min(rows, key=_event_sort_key)
        plan.delete("calendar_events", target["event_id"])
    return [plan]


@_register("calendar/016")
def _calendar_016(pre, pn):
    day = _dt.date(2023, 12, 8)
    rows = _events_on(_event_rows(pre), day)
    plan = Plan()
    if rows:
        target = max(rows, key=_event_sort_key)
        _modified(plan, pn, "calendar_events", target["event_id"], event_name=_text("feedback discussion"))
    return [plan]


@_register("calendar/021")
def _calendar_021(pre, pn):
    day = _dt.date(2023, 12, 4)
    rows = [r for r in _events_on(_event_rows(pre), day) if "yuki" in _text(r.get("participant_email"))]
    plan = Plan()
    if rows:
        target = min(rows, key=_event_sort_key)
        start = _start(target)
        if start is not None:
            _modified(
                plan, pn, "calendar_events", target["event_id"],
                event_start=format_datetime(start + _dt.timedelta(minutes=90)),
            )
    return [plan]


def _cancel_next(pre, phrase: str) -> List[Plan]:
    now = _now(pre)
    candidates = []
    for row in _event_rows(pre):
        start = _start(row)
        if start is None or start <= now:
            continue
        if _text(phrase) in _text(row.get("event_name")):
            candidates.append(row)
    plan = Plan()
    if candidates:
        target = min(candidates, key=_event_sort_key)
        plan.delete("calendar_events", target["event_id"])
    return [plan]


@_register("calendar/030")
def _calendar_030(pre, pn):
    return _cancel_next(pre, "Year-End Performance Assessment")


@_register("calendar/038")
def _calendar_038(pre, pn):
    return _cancel_next(pre, "Quarterly Sales Review")


@_register("calendar/039")
def _calendar_039(pre, pn):
    return _cancel_next(pre, "team evaluation")


def _schedule_catchup(pre, person: str, days: int, name: Optional[str]) -> List[Plan]:
    plan = Plan()
    if _met_within(pre, person, days):
        return [plan]
    start = first_free_slot_from(pre, _now(pre).date() + _dt.timedelta(days=1), 30)
    email = f"{person.casefold()}@atlas.com"
    # Resolve the person's address from the directory-ish data where possible.
    for full_name, addr in directory_records(pre):
        if person.casefold() in full_name.casefold() or person.casefold() in addr.casefold():
            email = addr
            break
    plan.add("calendar_events", _event_add(name, email, start, 30))
    return [plan]


@_register("calendar/060")
def _calendar_060(pre, pn):
    return _schedule_catchup(pre, "sofia", 3, None)


@_register("calendar/064")
def _calendar_064(pre, pn):
    return _schedule_catchup(pre, "amir", 4, "catch-up")


@_register("calendar/069")
def _calendar_069(pre, pn):
    return _schedule_catchup(pre, "carlos", 7, "catch-up")


@_register("calendar/071")
def _calendar_071(pre, pn):
    now = _now(pre)
    friday = _next_weekday(now.date(), 4)
    plan = Plan()
    for row in _events_on(_event_rows(pre), friday):
        start = _start(row)
        if start is not None and start.time() < _dt.time(12, 0):
            plan.delete("calendar_events", row["event_id"])
    return [plan]


@_register("calendar/078")
def _calendar_078(pre, pn):
    now = _now(pre)
    tuesday = _next_weekday(now.date(), 1)
    plan = Plan()
    for row in _events_on(_event_rows(pre), tuesday):
        start = _start(row)
        if start is not None and start.time() > _dt.time(15, 0):
            plan.delete("calendar_events", row["event_id"])
    return [plan]


@_register("calendar/093")
def _calendar_093(pre, pn):
    now = _now(pre)
    plan = Plan()
    for row in _event_rows(pre):
        start = _start(row)
        if start is not None and start > now and "health & wellness expo" in _text(row.get("event_name")):
            plan.delete("calendar_events", row["event_id"])
    return [plan]


# ---- CRM ------------------------------------------------------------------

def _crm_update_by_name(pre, pn, name: str, **fields) -> List[Plan]:
    plan = Plan()
    for row in _crm_named(pre, name):
        _modified(plan, pn, "crm_data", row["customer_id"], **fields)
    return [plan]


@_register("customer_relationship_manager/004")
def _crm_004(pre, pn):
    return _crm_update_by_name(pre, pn, "Quinn Harris", status="won")


@_register("customer_relationship_manager/008")
def _crm_008(pre, pn):
    return _crm_update_by_name(pre, pn, "Jordan Jones", status="won")


@_register("customer_relationship_manager/009")
def _crm_009(pre, pn):
    return _crm_update_by_name(pre, pn, "Jamie Davis", status="lead")


@_register("customer_relationship_manager/019")
def _crm_019(pre, pn):
    plan = Plan()
    for row in _crm_named(pre, "Jaden White"):
        plan.delete("crm_data", row["customer_id"])
    return [plan]


@_register("customer_relationship_manager/039")
def _crm_039(pre, pn):
    return _crm_update_by_name(
        pre, pn, "Jamie Martin", assigned_to_email="sofia.santos@atlas.com"
    )


def _assignee_plan(pre, pn, person: str, product: str, new_owner: str,
                   statuses: Optional[Set[str]]) -> Plan:
    plan = Plan()
    prefix = person.casefold() + "."
    for row in _crm_rows(pre):
        if not _email_addr(row.get("assigned_to_email")).startswith(prefix):
            continue
        if _text(row.get("product_interest")) != _text(product):
            continue
        if statuses is not None and _text(row.get("status")) not in statuses:
            continue
        _modified(plan, pn, "crm_data", row["customer_id"], assigned_to_email=new_owner)
    return plan


@_register("customer_relationship_manager/042")
def _crm_042(pre, pn):
    # "leads" is primarily read as status=Lead; a broader reading (open
    # prospects: Lead/Qualified/Proposal) is also accepted.
    strict = _assignee_plan(pre, pn, "nadia", "Training", "lena.schmidt@atlas.com", {"lead"})
    broad = _assignee_plan(
        pre, pn, "nadia", "Training", "lena.schmidt@atlas.com", {"lead", "qualified", "proposal"}
    )
    return [strict, broad] if strict.replaces != broad.replaces else [strict]


@_register("customer_relationship_manager/047")
def _crm_047(pre, pn):
    strict = _assignee_plan(pre, pn, "lena", "Services", "sofia.santos@atlas.com", {"lead"})
    broad = _assignee_plan(
        pre, pn, "lena", "Services", "sofia.santos@atlas.com", {"lead", "qualified", "proposal"}
    )
    return [strict, broad] if strict.replaces != broad.replaces else [strict]


@_register("customer_relationship_manager/052")
def _crm_052(pre, pn):
    return [_assignee_plan(
        pre, pn, "nadia", "Consulting", "raj.patel@atlas.com", {"qualified", "proposal"}
    )]


@_register("customer_relationship_manager/063")
def _crm_063(pre, pn):
    plan = Plan()
    prefix = "lena."
    for row in _crm_rows(pre):
        if not _email_addr(row.get("assigned_to_email")).startswith(prefix):
            continue
        if _text(row.get("status")) != "qualified" or _text(row.get("product_interest")) != "hardware":
            continue
        plan.delete("crm_data", row["customer_id"])
    return [plan]


def _stale_proposal_plan(pre, pn, product: str, weeks: int) -> Plan:
    now = _now(pre).date()
    cutoff = now - _dt.timedelta(days=7 * weeks)
    plan = Plan()
    for row in _crm_rows(pre):
        if _text(row.get("status")) != "proposal" or _text(row.get("product_interest")) != _text(product):
            continue
        last = parse_date(row.get("last_contact_date"))
        if last is None or last > cutoff:
            continue
        _modified(plan, pn, "crm_data", row["customer_id"], status="lost")
    return plan


@_register("customer_relationship_manager/071")
def _crm_071(pre, pn):
    return [_stale_proposal_plan(pre, pn, "Software", 6)]


@_register("customer_relationship_manager/077")
def _crm_077(pre, pn):
    return [_stale_proposal_plan(pre, pn, "Software", 6)]


@_register("customer_relationship_manager/078")
def _crm_078(pre, pn):
    return [_stale_proposal_plan(pre, pn, "Hardware", 5)]


# ---- email ----------------------------------------------------------------

def _delete_emails_plan(rows: Iterable[Dict[str, Any]]) -> Plan:
    plan = Plan()
    for row in rows:
        plan.delete("emails", row["email_id"])
    return plan


@_register("email/014")
def _email_014(pre, pn):
    lower = _now(pre) - _dt.timedelta(days=4)
    rows = []
    for row in _emails_from(_email_rows(pre), "nia"):
        sent = parse_datetime(row.get("sent_datetime"))
        if sent is not None and sent >= lower:
            rows.append(row)
    return [_delete_emails_plan(rows)]


@_register("email/017")
def _email_017(pre, pn):
    lower = _now(pre) - _dt.timedelta(days=4)
    rows = []
    for row in _emails_from(_email_rows(pre), "nadia"):
        sent = parse_datetime(row.get("sent_datetime"))
        if sent is not None and sent >= lower:
            rows.append(row)
    return [_delete_emails_plan(rows)]


@_register("email/028")
def _email_028(pre, pn):
    body = (
        "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. "
        "When are you free?\n\nThanks,\n\nSam"
    )
    plan = Plan()
    plan.add(
        "emails",
        _email_add(
            "dmitri.ivanov@atlas.com",
            subject_exact="Update on Product Launch Analysis",
            body_contains=body,
        ),
    )
    return [plan]


@_register("email/037")
def _email_037(pre, pn):
    matches = _emails_with_subject(_emails_from(_email_rows(pre), "raj"), "Update on IT Systems Update Briefing")
    original = _email_latest(matches)
    return [_reply_plan(pn, original, "Thanks for the update - I will get back to you tomorrow.")]


@_register("email/049")
def _email_049(pre, pn):
    now = _now(pre)
    monday = now.date() - _dt.timedelta(days=now.weekday())
    start = monday - _dt.timedelta(days=7)
    end = monday - _dt.timedelta(days=1)
    rows = []
    for row in _emails_from(_email_rows(pre), "nia"):
        if _text("Update on introductory call") not in _text(row.get("subject")):
            continue
        sent = parse_datetime(row.get("sent_datetime"))
        if sent is not None and start <= sent.date() <= end:
            rows.append(row)
    return _forward_plans(pn, rows, ["carlos.rodriguez@atlas.com"])


def _forward_subject_plan(pre, phrase: str, recipients: Sequence[str]) -> List[Plan]:
    original = _email_latest(_emails_with_subject(_email_rows(pre), phrase))
    if original is None:
        return [Plan()]
    return _forward_plans(None, [original], recipients)


@_register("email/054")
def _email_054(pre, pn):
    return _forward_subject_plan(pre, "Task Update on Add animation to form submission button",
                                 ["raj.patel@atlas.com"])


@_register("email/056")
def _email_056(pre, pn):
    return _forward_subject_plan(pre, "Task Update on Design logo for blog",
                                 ["yuki.tanaka@atlas.com"])


def _forward_person_plan(pre, person: str, recipients: Sequence[str]) -> List[Plan]:
    original = _email_latest(_emails_from(_email_rows(pre), person))
    if original is None:
        return [Plan()]
    return _forward_plans(None, [original], recipients)


@_register("email/068")
def _email_068(pre, pn):
    return _forward_person_plan(pre, "akira", ["anaya.patel@atlas.com"])


@_register("email/069")
def _email_069(pre, pn):
    rows = _emails_from(_email_rows(pre), "olga")
    plans: List[Plan] = []
    for original in {id(r): r for r in (
        _email_latest(rows),
        _email_latest_before(rows, _now(pre)),
    ) if r is not None}.values():
        plans.extend(_forward_plans(None, [original], ["raj.patel@atlas.com"]))
    return plans or [Plan()]


@_register("email/072")
def _email_072(pre, pn):
    return _forward_subject_plan(pre, "Update on IT Systems Update Briefing",
                                 ["dmitri.ivanov@atlas.com", "yuki.tanaka@atlas.com"])


@_register("email/082")
def _email_082(pre, pn):
    original = _email_latest(_emails_from(_email_rows(pre), "chenwei"))
    return [_reply_plan(pn, original, "Got it, thank you!")]


@_register("email/086")
def _email_086(pre, pn):
    rows = _emails_from(_email_rows(pre), "amir")
    plans: List[Plan] = []
    for original in {id(r): r for r in (
        _email_latest(rows),
        _email_latest_before(rows, _now(pre)),
    ) if r is not None}.values():
        plans.append(_reply_plan(pn, original, "Got it, thank you!"))
    return plans or [Plan()]


# ---- multi-domain ---------------------------------------------------------

@_register("multi_domain/020")
def _multi_020(pre, pn):
    day = _dt.date(2023, 10, 19)
    candidates = []
    for row in _emails_with_subject(_email_rows(pre), "Update on Supply Chain Enhancement Workshop"):
        sent = parse_datetime(row.get("sent_datetime"))
        if sent is not None and sent.date() == day:
            candidates.append(row)
    plan = Plan()
    if candidates:
        original = _email_latest(candidates)
        plan.add(
            "calendar_events",
            _event_add(
                "Update on Supply Chain Enhancement Workshop",
                str(original.get("sender/recipient") or ""),
                _dt.datetime(2023, 12, 11, 12, 0, 0),
                90,
            ),
        )
    return [plan]


@_register("multi_domain/044")
def _multi_044(pre, pn):
    now = _now(pre)
    lower = now - _dt.timedelta(days=2)
    recent = []
    for row in _emails_from(_email_rows(pre), "yuki"):
        sent = parse_datetime(row.get("sent_datetime"))
        if sent is not None and sent >= lower:
            recent.append(row)
    plan = Plan()
    if not recent:
        plan.add(
            "calendar_events",
            _event_add("Catch up with yuki", "yuki.tanaka@atlas.com",
                       _dt.datetime(2023, 12, 1, 15, 30, 0), 30),
        )
    return [plan]


def _catchup_email_plan(pre, person: str) -> List[Plan]:
    last = _last_met(pre, person)
    stale = last is None or (_now(pre) - last) > _dt.timedelta(days=10)
    plan = Plan()
    if stale:
        plan.add(
            "emails",
            _email_add(
                _person_email(pre, person),
                subject_exact="Catch up soon?",
                body_contains=(
                    "We haven't caught up in a while - can you send some availability over next week?"
                ),
            ),
        )
    return [plan]


@_register("multi_domain/051")
def _multi_051(pre, pn):
    return _catchup_email_plan(pre, "fatima")


@_register("multi_domain/056")
def _multi_056(pre, pn):
    return _catchup_email_plan(pre, "yuki")


@_register("multi_domain/071")
def _multi_071(pre, pn):
    plan = Plan()
    if _overdue(pre, "kofi"):
        plan.add(
            "emails",
            _email_add(
                "kofi.mensah@atlas.com",
                subject_exact="Overdue tasks",
                body_contains="You have a few overdue tasks - can you update me on them?",
            ),
        )
    else:
        plan.add(
            "emails",
            _email_add(
                "kofi.mensah@atlas.com",
                subject_exact="Good work this sprint",
                body_contains="Nice work keeping on top of your tasks this sprint!",
            ),
        )
    return [plan]


def _overdue_meeting_plan(pre, person: str, *, inclusive: bool = False) -> List[Plan]:
    plan = Plan()
    if not _overdue(pre, person, inclusive=inclusive):
        return [plan]
    start = first_free_slot_from(pre, _now(pre).date() + _dt.timedelta(days=1), 30)
    email = _person_email(pre, person)
    plan.add("calendar_events", _event_add("Catch up on overdue tasks", email, start, 30))
    return [plan]


@_register("multi_domain/084")
def _multi_084(pre, pn):
    return _overdue_meeting_plan(pre, "olga")


@_register("multi_domain/089")
def _multi_089(pre, pn):
    # Carlos's only near-due task is due on the current day.  Both the strict
    # "past due" reading (no action) and the inclusive reading (book the
    # meeting) are accepted.
    strict = _overdue_meeting_plan(pre, "carlos")[0]
    inclusive = _overdue_meeting_plan(pre, "carlos", inclusive=True)[0]
    return [strict] if strict.replaces == inclusive.replaces and strict.adds == inclusive.adds else [strict, inclusive]


@_register("multi_domain/096")
def _multi_096(pre, pn):
    since = _dt.date(2023, 10, 17)
    until = _now(pre).date()
    condition = analytics_condition(pre, "average_duration", since, "<", 41)
    traced = None if _analytics_has_rows(pre) else _trace_condition(
        "average_duration", since, until, "<", 41
    )
    if traced is not None:
        condition = traced
    known = _analytics_has_rows(pre) or traced is not None
    positive = Plan()
    positive.add(
        "emails",
        _email_add(
            "jinsoo.kim@atlas.com",
            subject_exact="Update on average session duration",
            body_contains="I noticed average session duration was less than 41 - can you update me?",
        ),
    )
    return _branch_plans(condition, positive, Plan(), pre, known=known)


@_register("multi_domain/109")
def _multi_109(pre, pn):
    since = _dt.date(2023, 9, 10)
    until = _now(pre).date()
    condition = analytics_condition(pre, "engaged", since, "<", 1)
    traced = None if _analytics_has_rows(pre) else _trace_condition(
        "engaged", since, until, "<", 1
    )
    if traced is not None:
        condition = traced
    known = _analytics_has_rows(pre) or traced is not None
    positive = Plan()
    start = first_free_slot_from(pre, _now(pre).date() + _dt.timedelta(days=1), 30)
    positive.add(
        "calendar_events",
        _event_add("Discuss engaged users", "nadia.moreau@atlas.com", start, 30),
    )
    return _branch_plans(condition, positive, Plan(), pre, known=known)


def _improve_session_plan(pre) -> Plan:
    plan = Plan()
    people = _most_completed_frontend(pre)
    if not people:
        return plan
    due = _next_fridays(_now(pre))
    person = people[0]
    plan.add(
        "project_tasks",
        _task_add(
            "Improve average session duration",
            person,
            "Backlog",
            due,
            "Front end",
        ),
    )
    return plan


@_register("multi_domain/120")
def _multi_120(pre, pn):
    since = _dt.date(2023, 11, 27)
    until = _now(pre).date()
    condition = analytics_condition(pre, "average_duration", since, ">", 19)
    traced = None if _analytics_has_rows(pre) else _trace_condition(
        "average_duration", since, until, ">", 19
    )
    if traced is not None:
        condition = traced
    known = _analytics_has_rows(pre) or traced is not None
    return _branch_plans(condition, _improve_session_plan(pre), Plan(), pre, known=known)


@_register("multi_domain/121")
def _multi_121(pre, pn):
    since = _dt.date(2023, 10, 3)
    until = _now(pre).date()
    condition = analytics_condition(pre, "average_duration", since, ">", 41)
    traced = None if _analytics_has_rows(pre) else _trace_condition(
        "average_duration", since, until, ">", 41
    )
    if traced is not None:
        condition = traced
    known = _analytics_has_rows(pre) or traced is not None
    return _branch_plans(condition, _improve_session_plan(pre), Plan(), pre, known=known)


@_register("multi_domain/201")
def _multi_201(pre, pn):
    since = _dt.date(2023, 9, 18)
    until = _now(pre).date()
    condition = analytics_condition(pre, "visits", since, ">", 3)
    traced = None if _analytics_has_rows(pre) else _trace_condition(
        "visits", since, until, ">", 3
    )
    if traced is not None:
        condition = traced
    known = _analytics_has_rows(pre) or traced is not None
    positive = Plan()
    due = _next_fridays(_now(pre))
    positive.add(
        "project_tasks",
        _task_add("Improve total visits", "kofi.mensah@atlas.com", "Backlog", due, "Front end"),
    )
    start = first_free_slot_from(pre, _now(pre).date() + _dt.timedelta(days=1), 30)
    positive.add(
        "calendar_events",
        _event_add("Discuss total visits", "kofi.mensah@atlas.com", start, 30),
    )

    negative = Plan()
    negative.add(
        "emails",
        _email_add(
            "kofi.mensah@atlas.com",
            subject_exact="New leads for you",
            body_contains="total visits looks good, so there are new leads for you",
        ),
    )
    for row in _crm_rows(pre):
        if _email_addr(row.get("assigned_to_email")) == "sofia.santos@atlas.com" and _text(row.get("status")) == "lead":
            _modified(negative, pn, "crm_data", row["customer_id"],
                      assigned_to_email="kofi.mensah@atlas.com")
    return _branch_plans(condition, positive, negative, pre, known=known)


# ---- project management ---------------------------------------------------

@_register("project_management/012")
def _pm_012(pre, pn):
    plan = Plan()
    plan.add(
        "project_tasks",
        _task_add("Create wireframe for dashboard", "jinsoo.kim@atlas.com",
                  "Backlog", ["2023-12-04"], "Front end"),
    )
    return [plan]


@_register("project_management/019")
def _pm_019(pre, pn):
    plan = Plan()
    plan.add(
        "project_tasks",
        _task_add("Fix bug in user authentication module", "yuki.tanaka@atlas.com",
                  "Backlog", ["2023-12-06"], "Front end"),
    )
    return [plan]


def _move_review_to_completed(pre, pn, person: str) -> List[Plan]:
    plan = Plan()
    prefix = person.casefold() + "."
    for row in _task_rows(pre):
        if _email_addr(row.get("assigned_to_email")).startswith(prefix) and _text(row.get("list_name")) == "in review":
            _modified(plan, pn, "project_tasks", row["task_id"], list_name="completed")
    return [plan]


@_register("project_management/033")
def _pm_033(pre, pn):
    return _move_review_to_completed(pre, pn, "fatima")


@_register("project_management/034")
def _pm_034(pre, pn):
    return _move_review_to_completed(pre, pn, "luis")


@_register("project_management/035")
def _pm_035(pre, pn):
    return _move_review_to_completed(pre, pn, "fatima")


def _reassign_in_progress(pre, pn, person: str, new_assignee: str) -> List[Plan]:
    plan = Plan()
    prefix = person.casefold() + "."
    for row in _task_rows(pre):
        if _email_addr(row.get("assigned_to_email")).startswith(prefix) and _text(row.get("list_name")) == "in progress":
            _modified(plan, pn, "project_tasks", row["task_id"], assigned_to_email=new_assignee)
    return [plan]


@_register("project_management/045")
def _pm_045(pre, pn):
    return _reassign_in_progress(pre, pn, "santiago", "leila.azizi@atlas.com")


@_register("project_management/048")
def _pm_048(pre, pn):
    return _reassign_in_progress(pre, pn, "chenwei", "yuki.tanaka@atlas.com")


def _move_in_progress_to_backlog(pre, pn, person: str) -> List[Plan]:
    plan = Plan()
    prefix = person.casefold() + "."
    for row in _task_rows(pre):
        if _email_addr(row.get("assigned_to_email")).startswith(prefix) and _text(row.get("list_name")) == "in progress":
            _modified(plan, pn, "project_tasks", row["task_id"], list_name="backlog")
    return [plan]


@_register("project_management/054")
def _pm_054(pre, pn):
    return _move_in_progress_to_backlog(pre, pn, "jinsoo")


@_register("project_management/058")
def _pm_058(pre, pn):
    return _move_in_progress_to_backlog(pre, pn, "santiago")


def _reassign_urgent(pre, pn, person: str, new_assignee: str) -> List[Plan]:
    plans: List[Plan] = []
    targets = _most_urgent_tasks(pre, person)
    if not targets:
        return [Plan()]
    for target in targets:
        plan = Plan()
        _modified(plan, pn, "project_tasks", target["task_id"], assigned_to_email=new_assignee)
        plans.append(plan)
    return plans


@_register("project_management/072")
def _pm_072(pre, pn):
    return _reassign_urgent(pre, pn, "nia", "olga.petrova@atlas.com")


@_register("project_management/073")
def _pm_073(pre, pn):
    return _reassign_urgent(pre, pn, "anaya", "nia.johnson@atlas.com")


@_register("project_management/078")
def _pm_078(pre, pn):
    return _reassign_urgent(pre, pn, "fatima", "kofi.mensah@atlas.com")


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def _coerce_state(value: Any) -> Dict[str, Any]:
    if isinstance(value, dict):
        return value
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
            return parsed if isinstance(parsed, dict) else {}
        except Exception:
            return {}
    return {}


def verify(task_id: str, pre: Dict[str, Any], post: Dict[str, Any],
           trace: Any = None, answer: Any = None) -> str:
    """Return ``"PASS"`` iff *post* is a correct completion of the task."""
    global _ACTIVE_TRACE
    _ACTIVE_TRACE = trace
    try:
        builder = TASK_CHECKS.get(str(task_id))
        if builder is None:
            return "FAIL"
        pre_state = _coerce_state(pre)
        post_state = _coerce_state(post)
        pre_norm = normalise_state(pre_state)
        post_norm = normalise_state(post_state)
        for plan in builder(pre_state, pre_norm):
            if plan.check(pre_norm, post_norm):
                return "PASS"
        return "FAIL"
    except Exception:
        return "FAIL"
    finally:
        _ACTIVE_TRACE = None


__all__ = ["verify"]
