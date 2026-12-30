#!/usr/bin/env python3
"""Verifier for the synthetic workplace tool-use environment.

The verifier receives the complete pre/post state snapshots and the ordered
tool trace.  It computes the required end state from the known task semantics
and compares it with the observed post state.

Only the Python 3.12 standard library is used.  verify() never raises: any
malformed input or internal error is reported as FAIL.
"""

from __future__ import annotations

import ast
import datetime as _dt
import json
import re

# The scenario date/time given to the agent by every task statement.
NOW = _dt.datetime(2023, 11, 30, 0, 0, 0)
TODAY = NOW.date()

ID_FIELDS = {
    "calendar_events": "event_id",
    "crm_data": "customer_id",
    "emails": "email_id",
    "project_tasks": "task_id",
}
MAIN_TABLES = tuple(ID_FIELDS)
_DELETE = object()


class _Fail(Exception):
    pass


def verify(task_id, pre, post, trace, answer):
    """Return "PASS" or "FAIL" for one finished episode."""
    try:
        return _verify(task_id, pre, post, trace, answer)
    except _Fail:
        return "FAIL"
    except Exception:
        return "FAIL"


# ---------------------------------------------------------------------------
# State normalisation
# ---------------------------------------------------------------------------

def _is_deleted_record(rec):
    if not isinstance(rec, dict):
        return False
    for key in ("deleted", "is_deleted", "isDeleted", "_deleted", "__deleted__"):
        value = rec.get(key)
        if value is True or value == 1:
            return True
        if isinstance(value, str) and value.strip().lower() in ("true", "yes", "1"):
            return True
    return False


def _materialize_table(state, table, id_field):
    """Return {record_id: record} for one table.

    Supports the snapshot format used by the specification (a dict with
    ``seed`` and ``new``), as well as plain lists and id->record maps.  For a
    differential snapshot, ``new`` entries override ``seed`` entries with the
    same id, which also covers environments that record updates as a new row.
    """
    if not isinstance(state, dict):
        raise _Fail("state is not a dict")
    t = state.get(table)
    out = {}

    def add(rec, fallback_id=None):
        if not isinstance(rec, dict):
            return
        rid = rec.get(id_field)
        if rid is None:
            rid = fallback_id
        if rid is None:
            return
        rid = str(rid)
        if _is_deleted_record(rec):
            out.pop(rid, None)
        elif rid in out and isinstance(out[rid], dict):
            # A differential snapshot may carry a full replacement or a
            # patch-style row; merging supports both.
            merged = dict(out[rid])
            merged.update(rec)
            out[rid] = merged
        else:
            out[rid] = rec

    if isinstance(t, dict) and ("seed" in t or "new" in t):
        seed = t.get("seed")
        if isinstance(seed, dict):
            for key, rec in seed.items():
                add(rec, key)
        elif isinstance(seed, list):
            for rec in seed:
                add(rec)
        new = t.get("new")
        if isinstance(new, dict):
            for key, rec in new.items():
                add(rec, key)
        elif isinstance(new, list):
            for rec in new:
                add(rec)
    elif isinstance(t, dict) and isinstance(t.get("rows"), list):
        for rec in t["rows"]:
            add(rec)
    elif isinstance(t, dict):
        # Could be an id -> record mapping.
        for key, rec in t.items():
            add(rec, key)
    elif isinstance(t, list):
        for rec in t:
            add(rec)
    return out


def _canon_value(value):
    if isinstance(value, bool):
        return value
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        if value.is_integer():
            return str(int(value))
        return str(value)
    if value is None:
        return None
    if isinstance(value, str):
        return value.strip().lower()
    return value


def _canon_record(rec):
    if not isinstance(rec, dict):
        return rec
    return {
        key: _canon_value(value)
        for key, value in rec.items()
        if not str(key).startswith("_")
    }


def _records_equal(actual, expected):
    """True when every field of the expected record is present and equal.

    Extra bookkeeping fields on the actual record are ignored: the tools only
    ever expose the documented columns, but snapshots may carry metadata.
    """
    actual_rec = _canon_record(actual)
    expected_rec = _canon_record(expected)
    if not isinstance(actual_rec, dict) or not isinstance(expected_rec, dict):
        return actual_rec == expected_rec
    for key, value in expected_rec.items():
        if key not in actual_rec or actual_rec[key] != value:
            return False
    return True


def _text(value):
    if value is None:
        return ""
    return str(value)


def _norm_text(value):
    """Whitespace/punctuation-insensitive text for subjects and bodies."""
    if value is None:
        return ""
    s = str(value)
    # Email bodies in the seed data use literal backslash-n sequences; task
    # text uses real newlines.
    s = s.replace("\\r\\n", " ").replace("\\n", " ").replace("\\r", " ")
    s = s.replace("\r\n", " ").replace("\n", " ").replace("\t", " ")
    s = s.lower()
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return s.strip()


def _text_eq(a, b):
    return _norm_text(a) == _norm_text(b)


def _text_contains(haystack, needle):
    n = _norm_text(needle)
    if not n:
        return True
    return n in _norm_text(haystack)


def _norm_email(value):
    s = _text(value).strip().lower()
    m = re.search(r"[\w.+-]+@[\w.-]+", s)
    return m.group(0) if m else s


def _email_eq(a, b):
    left = _norm_email(a)
    right = _norm_email(b)
    if left == right:
        return True
    if "@" in left and "@" in right:
        # Two full addresses must match exactly (a different domain is a
        # different person).
        return False
    left_first = _local_first_part(left)
    right_first = _local_first_part(right)
    return bool(left_first) and left_first == right_first


def _parse_dt(value):
    if isinstance(value, _dt.datetime):
        return value
    if isinstance(value, _dt.date):
        return _dt.datetime.combine(value, _dt.time())
    if value is None:
        return None
    s = str(value).strip()
    if not s:
        return None
    s2 = s.replace("T", " ")
    if s2.endswith("Z"):
        s2 = s2[:-1]
    # Drop a trailing timezone offset such as +00:00.
    s2 = re.sub(r"[+-]\d\d:\d\d$", "", s2).strip()
    for fmt in (
        "%Y-%m-%d %H:%M:%S.%f",
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d %H:%M",
        "%Y-%m-%d",
        "%Y/%m/%d %H:%M:%S",
        "%Y/%m/%d",
    ):
        try:
            return _dt.datetime.strptime(s2, fmt)
        except ValueError:
            pass
    return None


def _parse_date(value):
    if isinstance(value, _dt.datetime):
        return value.date()
    if isinstance(value, _dt.date):
        return value
    d = _parse_dt(value)
    return d.date() if d is not None else None


def _fmt_dt(value):
    return value.strftime("%Y-%m-%d %H:%M:%S")


def _parse_int(value):
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value)
    if value is None:
        return None
    try:
        return int(float(str(value).strip()))
    except (TypeError, ValueError):
        return None


def _local_first_part(email_value):
    if not isinstance(email_value, str):
        return ""
    local = email_value.strip().lower().split("@")[0]
    return re.split(r"[._+\-\s]+", local)[0] if local else ""


def _is_person(value, first_name):
    return _local_first_part(value) == str(first_name).strip().lower()


def _resolve_employee_email(pre_tables, first_name):
    """Resolve an employee first name to the email used in the seed data."""
    wanted = str(first_name).strip().lower()
    candidates = set()
    employee_fields = ("participant_email", "sender/recipient", "assigned_to_email")
    for table in MAIN_TABLES:
        for rec in pre_tables.get(table, {}).values():
            if not isinstance(rec, dict):
                continue
            for field in employee_fields:
                value = rec.get(field)
                if isinstance(value, str) and "@" in value:
                    if _local_first_part(value) == wanted:
                        candidates.add(value.strip().lower())
    builtin = {
        "aisha": "aisha.chen@atlas.com",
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
    if candidates:
        return sorted(candidates)[0]
    if wanted in builtin:
        return builtin[wanted]
    return None


def _email_recipient(rec):
    if not isinstance(rec, dict):
        return None
    wanted = ("sender/recipient", "recipient", "recipient_email", "to", "to_email")
    lowered = {str(key).strip().lower(): value for key, value in rec.items()}
    for key in wanted:
        value = lowered.get(key)
        if isinstance(value, str):
            return value
    return None


def _entry_ok(entry):
    if not isinstance(entry, dict):
        return False
    value = entry.get("ok")
    if value is True or value == 1:
        return True
    return isinstance(value, str) and value.strip().lower() in ("true", "yes", "1")


def _trace_calls(trace, tool):
    if not isinstance(trace, list):
        return []
    return [
        entry
        for entry in trace
        if isinstance(entry, dict) and entry.get("tool") == tool and _entry_ok(entry)
    ]


# ---------------------------------------------------------------------------
# Analytics helpers
# ---------------------------------------------------------------------------

_DATE_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})")


def _maybe_decode(value):
    if not isinstance(value, str):
        return value
    s = value.strip()
    if not s:
        return value
    try:
        return json.loads(s)
    except Exception:
        pass
    try:
        return ast.literal_eval(s)
    except Exception:
        return value


def _to_float(value):
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value.strip())
        except ValueError:
            return None
    return None


def _date_key(value):
    if not isinstance(value, str):
        return None
    m = _DATE_RE.match(value.strip())
    if not m:
        return None
    try:
        return _dt.date.fromisoformat(m.group(1))
    except ValueError:
        return None


def _extract_observations(result):
    """Extract (date, numeric value) observations from an analytics result."""
    obj = _maybe_decode(result)
    observations = set()

    def walk(node):
        if isinstance(node, dict):
            date_map = {}
            for key, value in node.items():
                d = _date_key(key)
                if d is not None:
                    f = _to_float(value)
                    if f is not None:
                        date_map[d] = f
                    elif isinstance(value, dict):
                        for inner in value.values():
                            inner_f = _to_float(inner)
                            if inner_f is not None:
                                observations.add((d, inner_f))
            if date_map:
                for d, f in date_map.items():
                    observations.add((d, f))
                # Still look inside for other shapes, but a date->number map
                # is the canonical result form.
            # Record-style entries: a date field plus a numeric metric field.
            record_date = None
            numeric_values = []
            for key, value in node.items():
                d = _date_key(value)
                if d is not None:
                    record_date = d
                f = _to_float(value)
                if f is not None and not isinstance(value, bool):
                    numeric_values.append(f)
            if record_date is not None and numeric_values:
                # Prefer fields whose name looks metric-like.
                preferred = []
                for key, value in node.items():
                    if _date_key(value) is not None:
                        continue
                    lowered = str(key).lower()
                    if any(
                        token in lowered
                        for token in (
                            "value",
                            "average",
                            "duration",
                            "engaged",
                            "visit",
                            "count",
                            "metric",
                            "total",
                        )
                    ):
                        f = _to_float(value)
                        if f is not None and not isinstance(value, bool):
                            preferred.append(f)
                for f in preferred or numeric_values:
                    observations.add((record_date, f))
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)
        else:
            decoded = _maybe_decode(node)
            if decoded is not node:
                walk(decoded)

    walk(obj)
    return sorted(observations)


def _extract_scalar(result):
    obj = _maybe_decode(result)
    if isinstance(obj, bool):
        return None
    if isinstance(obj, (int, float)):
        return float(obj)
    if isinstance(obj, str):
        try:
            return float(obj.strip())
        except ValueError:
            return None
    if isinstance(obj, dict):
        for key in (
            "value",
            "average_session_duration",
            "average",
            "mean",
            "result",
            "count",
        ):
            if key in obj:
                found = _extract_scalar(obj[key])
                if found is not None:
                    return found
    return None


def _arg_date(args, *keys):
    if not isinstance(args, dict):
        return None
    for key in keys:
        if key in args:
            d = _parse_date(args[key])
            if d is not None:
                return d
    return None


def _merge_intervals(intervals):
    if not intervals:
        return []
    intervals = sorted(intervals)
    merged = [list(intervals[0])]
    for start, end in intervals[1:]:
        if start <= merged[-1][1] + _dt.timedelta(days=1):
            if end > merged[-1][1]:
                merged[-1][1] = end
        else:
            merged.append([start, end])
    return [(a, b) for a, b in merged]


def _intervals_cover(intervals, start, end):
    for a, b in _merge_intervals(intervals):
        if a <= start and b >= end:
            return True
    return False


def _eval_metric(trace, tool, window_start, predicate):
    """Return True/False/None for "predicate(value) at any date in window"."""
    observations = []
    intervals = []

    for entry in _trace_calls(trace, tool):
        result = entry.get("result")
        args = entry.get("args") if isinstance(entry.get("args"), dict) else {}
        obs = _extract_observations(result)
        observations.extend(obs)

        arg_min = _arg_date(args, "time_min", "start_date", "date_min", "start")
        arg_max = _arg_date(args, "time_max", "end_date", "date_max", "end")

        observed_dates = [d for d, _ in obs]
        if arg_min is not None:
            cov_start = arg_min
        elif observed_dates:
            # No explicit lower bound: be generous and treat the call as a
            # full-history query.
            cov_start = _dt.date(1, 1, 1)
        else:
            cov_start = None

        if arg_max is not None:
            cov_end = arg_max
        elif observed_dates:
            cov_end = max(max(observed_dates), TODAY)
        else:
            cov_end = TODAY

        if cov_start is not None and cov_end is not None:
            intervals.append((cov_start, cov_end))

        # A scalar result is usable only when it describes a single day.
        if not obs:
            scalar = _extract_scalar(result)
            if scalar is not None and arg_min is not None and arg_max == arg_min:
                observations.append((arg_min, scalar))

    in_window = [
        value
        for d, value in observations
        if window_start <= d <= TODAY
    ]
    if any(predicate(value) for value in in_window):
        return True
    # A negative answer requires both data in the window and proof that the
    # query covered the whole window.  An empty result is not evidence that
    # the condition was false.
    if in_window and _intervals_cover(intervals, window_start, TODAY):
        return False
    return None


# ---------------------------------------------------------------------------
# Calendar helpers
# ---------------------------------------------------------------------------

def _event_start(rec):
    return _parse_dt(rec.get("event_start"))


def _event_duration(rec):
    return _parse_int(rec.get("duration"))


def _events_on(events, day):
    out = []
    for rec in events:
        start = _event_start(rec)
        if start is not None and start.date() == day:
            out.append((start, str(rec.get("event_id", "")), rec))
    out.sort(key=lambda item: (item[0], item[1]))
    return out


def _next_weekday(day, weekday):
    d = day + _dt.timedelta(days=1)
    while d.weekday() != weekday:
        d += _dt.timedelta(days=1)
    return d


def _free_slot(events, day, duration_minutes, work_start_hour=9, work_end_hour=18):
    day_start = _dt.datetime.combine(day, _dt.time(work_start_hour, 0))
    day_end = _dt.datetime.combine(day, _dt.time(work_end_hour, 0))
    busy = []
    for rec in events:
        start = _event_start(rec)
        length = _event_duration(rec)
        if start is None or length is None:
            continue
        end = start + _dt.timedelta(minutes=length)
        if end <= day_start or start >= day_end:
            continue
        busy.append((max(start, day_start), min(end, day_end)))
    busy.sort()
    merged = []
    for start, end in busy:
        if merged and start <= merged[-1][1]:
            if end > merged[-1][1]:
                merged[-1][1] = end
        else:
            merged.append([start, end])

    cursor = day_start
    need = _dt.timedelta(minutes=duration_minutes)
    for start, end in merged:
        if start - cursor >= need:
            return cursor
        if end > cursor:
            cursor = end
    if day_end - cursor >= need:
        return cursor
    return None


# ---------------------------------------------------------------------------
# Task evaluation
# ---------------------------------------------------------------------------

class _Context:
    def __init__(self, pre, post, trace, answer):
        self.pre_state = pre
        self.post_state = post
        self.trace = trace if isinstance(trace, list) else []
        self.answer = answer
        self.pre = {
            table: _materialize_table(pre, table, ID_FIELDS[table])
            for table in MAIN_TABLES
        }
        self.post = {
            table: _materialize_table(post, table, ID_FIELDS[table])
            for table in MAIN_TABLES
        }
        self.changes = {table: {} for table in MAIN_TABLES}
        self.new_matchers = {table: [] for table in MAIN_TABLES}

    # -- building expected state -------------------------------------------
    def update(self, table, record_id, **fields):
        record_id = str(record_id)
        if record_id not in self.pre[table]:
            raise _Fail("update target not found")
        expected = self.changes[table].get(record_id)
        if expected is _DELETE or not isinstance(expected, dict):
            expected = dict(self.pre[table][record_id])
        expected.update(fields)
        self.changes[table][record_id] = expected

    def delete(self, table, record_id):
        record_id = str(record_id)
        if record_id not in self.pre[table]:
            raise _Fail("delete target not found")
        self.changes[table][record_id] = _DELETE

    def add_matcher(self, table, matcher):
        self.new_matchers[table].append(matcher)

    # -- task data access ---------------------------------------------------
    def events(self):
        return list(self.pre["calendar_events"].values())

    def customers(self):
        return list(self.pre["crm_data"].values())

    def emails(self):
        return list(self.pre["emails"].values())

    def tasks(self):
        return list(self.pre["project_tasks"].values())

    def employee_email(self, first_name):
        return _resolve_employee_email(self.pre, first_name)


def _sorted_by_start(records):
    out = []
    for rec in records:
        start = _event_start(rec)
        if start is not None:
            out.append((start, str(rec.get("event_id", "")), rec))
    out.sort(key=lambda item: (item[0], item[1]))
    return out


def _customers_starting_with(customers, name):
    wanted = str(name).strip().lower()
    return [rec for rec in customers if _local_first_part(rec.get("assigned_to_email")) == wanted]


def _customer_name_matches(rec, name):
    return _text_eq(rec.get("customer_name"), name)


def _status_eq(rec, status):
    return _text_eq(rec.get("status"), status)


def _product_eq(rec, product):
    return _text_eq(rec.get("product_interest"), product)


def _task_list_eq(rec, list_name):
    return _text_eq(rec.get("list_name"), list_name)


def _task_board_eq(rec, board):
    return _text_eq(rec.get("board"), board)


def _is_overdue(rec):
    due = _parse_date(rec.get("due_date"))
    if due is None:
        return False
    if _task_list_eq(rec, "Completed"):
        return False
    return due < TODAY


def _latest_email(emails, predicate):
    matches = [rec for rec in emails if predicate(rec)]
    if not matches:
        return None
    matches.sort(
        key=lambda rec: (
            _parse_dt(rec.get("sent_datetime")) or _dt.datetime.min,
            str(rec.get("email_id", "")),
        )
    )
    return matches[-1]


def _most_urgent(tasks, first_name):
    candidates = []
    for rec in tasks:
        if _local_first_part(rec.get("assigned_to_email")) != first_name.lower():
            continue
        if _task_list_eq(rec, "Completed"):
            continue
        due = _parse_date(rec.get("due_date"))
        key_due = due if due is not None else _dt.date.max
        candidates.append((key_due, str(rec.get("task_id", "")), rec))
    if not candidates:
        return None
    candidates.sort(key=lambda item: (item[0], item[1]))
    return candidates[0][2]


# -- new-record matchers ----------------------------------------------------

def _match_event(name=None, participant=None, start=None, duration=None):
    def matcher(rec):
        if name is not None and not _text_eq(rec.get("event_name"), name):
            return False
        if participant is not None:
            if isinstance(participant, (set, list, tuple)):
                if not any(_email_eq(rec.get("participant_email"), p) for p in participant):
                    return False
            elif not _email_eq(rec.get("participant_email"), participant):
                return False
        if start is not None:
            actual = _event_start(rec)
            if actual is None or actual != start:
                return False
        if duration is not None:
            if _event_duration(rec) != duration:
                return False
        return True

    return matcher


def _match_task(name=None, assignee=None, list_name=None, due_date=None, board=None):
    def matcher(rec):
        if name is not None and not _text_eq(rec.get("task_name"), name):
            return False
        if assignee is not None:
            if isinstance(assignee, (set, list, tuple)):
                if not any(_email_eq(rec.get("assigned_to_email"), a) for a in assignee):
                    return False
            elif not _email_eq(rec.get("assigned_to_email"), assignee):
                return False
        if list_name is not None and not _text_eq(rec.get("list_name"), list_name):
            return False
        if due_date is not None:
            actual = _parse_date(rec.get("due_date"))
            if actual is None:
                return False
            if isinstance(due_date, (set, list, tuple)):
                if actual not in due_date:
                    return False
            elif actual != due_date:
                return False
        if board is not None and not _text_eq(rec.get("board"), board):
            return False
        return True

    return matcher


def _trace_forward_ok(trace, source_id, recipient):
    for entry in _trace_calls(trace, "email.forward_email"):
        args = entry.get("args") if isinstance(entry.get("args"), dict) else {}
        if str(args.get("email_id")) != str(source_id):
            continue
        target = args.get("recipient")
        if target is None:
            target = args.get("to")
        if target is None:
            target = args.get("to_email")
        if _email_eq(target, recipient):
            return True
    return False


def _trace_reply_ok(trace, source_id, recipient, body=None):
    for entry in _trace_calls(trace, "email.reply_email"):
        args = entry.get("args") if isinstance(entry.get("args"), dict) else {}
        if str(args.get("email_id")) != str(source_id):
            continue
        if recipient is not None and args.get("recipient") is not None:
            if not _email_eq(args.get("recipient"), recipient):
                continue
        if body is not None and not _text_eq(args.get("body"), body):
            continue
        return True
    return False


def _match_sent_email(recipient, subject, body):
    def matcher(rec):
        if not _email_eq(_email_recipient(rec), recipient):
            return False
        if not _text_eq(rec.get("subject"), subject):
            return False
        if not _text_contains(rec.get("body"), body):
            return False
        return True

    return matcher


def _match_reply_email(source, body, trace):
    source_id = str(source.get("email_id", ""))
    source_subject = source.get("subject")
    source_sender = source.get("sender/recipient")
    trace_ok = _trace_reply_ok(trace, source_id, source_sender, body)

    def matcher(rec):
        if not _email_eq(_email_recipient(rec), source_sender):
            return False
        if trace_ok:
            return True
        if not _text_contains(rec.get("subject"), source_subject):
            return False
        if not _text_contains(rec.get("body"), body):
            return False
        return True

    return matcher


def _match_forward_email(source, recipient, trace, subject_unique=True):
    source_id = str(source.get("email_id", ""))
    source_subject = source.get("subject")
    source_body = source.get("body")
    trace_ok = _trace_forward_ok(trace, source_id, recipient)

    def matcher(rec):
        if not _email_eq(_email_recipient(rec), recipient):
            return False
        if trace_ok:
            return True
        if not _text_contains(rec.get("subject"), source_subject):
            return False
        if _text_contains(rec.get("body"), source_body):
            return True
        # If the subject identifies a single source email, the forward is
        # unambiguous even when the tool does not echo the body.
        if subject_unique:
            return True
        return False

    return matcher


# ---------------------------------------------------------------------------
# Verification core
# ---------------------------------------------------------------------------

def _match_all(matchers, records):
    if not matchers:
        return len(records) == 0
    if len(records) < len(matchers):
        return False
    # Try the most constrained matcher first.
    best_index = 0
    best_candidates = None
    for i, matcher in enumerate(matchers):
        candidates = [j for j, rec in enumerate(records) if matcher(rec)]
        if best_candidates is None or len(candidates) < len(best_candidates):
            best_index = i
            best_candidates = candidates
        if not candidates:
            return False
    matcher = matchers[best_index]
    rest = matchers[:best_index] + matchers[best_index + 1 :]
    for j in best_candidates:
        if _match_all(rest, records[:j] + records[j + 1 :]):
            return True
    return False


def _check_end_state(ctx):
    for table in MAIN_TABLES:
        pre_table = ctx.pre[table]
        post_table = ctx.post[table]
        changes = ctx.changes.get(table, {})
        expected = {}
        for record_id, rec in pre_table.items():
            if record_id in changes:
                changed = changes[record_id]
                if changed is _DELETE:
                    continue
                expected[record_id] = changed
            else:
                expected[record_id] = rec

        for record_id, rec in changes.items():
            if record_id not in pre_table:
                raise _Fail("change refers to a record that did not exist")

        # Every record that should still exist must match exactly.
        for record_id, expected_rec in expected.items():
            if record_id not in post_table:
                raise _Fail("record missing from post state")
            if not _records_equal(post_table[record_id], expected_rec):
                raise _Fail("record was changed incorrectly")

        # Every record not accounted for must satisfy one of the new-record
        # matchers.
        extras = [
            rec for record_id, rec in post_table.items() if record_id not in expected
        ]
        matchers = list(ctx.new_matchers.get(table, []))
        if not _match_all(matchers, extras):
            raise _Fail("unexpected or missing new records")


# ---------------------------------------------------------------------------
# Individual tasks
# ---------------------------------------------------------------------------

def _apply_task(task_id, ctx):
    events = ctx.events()
    customers = ctx.customers()
    emails = ctx.emails()
    tasks = ctx.tasks()

    if task_id == "calendar/001":
        on_day = _events_on(events, _dt.date(2023, 12, 13))
        if not on_day:
            raise _Fail("no event found")
        ctx.delete("calendar_events", on_day[0][2]["event_id"])

    elif task_id == "calendar/016":
        on_day = _events_on(events, _dt.date(2023, 12, 8))
        if not on_day:
            raise _Fail("no event found")
        ctx.update(
            "calendar_events",
            on_day[-1][2]["event_id"],
            event_name="feedback discussion",
        )

    elif task_id == "calendar/021":
        candidates = [
            rec
            for rec in events
            if (_event_start(rec) is not None)
            and _event_start(rec).date() == _dt.date(2023, 12, 4)
            and _is_person(rec.get("participant_email"), "yuki")
        ]
        ordered = _sorted_by_start(candidates)
        if not ordered:
            raise _Fail("no event found")
        start, _, rec = ordered[0]
        ctx.update(
            "calendar_events",
            rec["event_id"],
            event_start=_fmt_dt(start + _dt.timedelta(hours=1, minutes=30)),
        )

    elif task_id in ("calendar/030", "calendar/038", "calendar/039"):
        name_map = {
            "calendar/030": "Year-End Performance Assessment",
            "calendar/038": "Quarterly Sales Review",
            "calendar/039": "team evaluation",
        }
        wanted = name_map[task_id]
        candidates = [
            rec
            for rec in events
            if _text_eq(rec.get("event_name"), wanted)
            and _event_start(rec) is not None
            and _event_start(rec) > NOW
        ]
        ordered = _sorted_by_start(candidates)
        if not ordered:
            raise _Fail("no future event found")
        ctx.delete("calendar_events", ordered[0][2]["event_id"])

    elif task_id in ("calendar/060", "calendar/064", "calendar/069"):
        spec = {
            "calendar/060": ("sofia", 3, None),
            "calendar/064": ("amir", 4, "catch-up"),
            "calendar/069": ("carlos", 7, "catch-up"),
        }[task_id]
        person, days, name = spec
        cutoff = NOW - _dt.timedelta(days=days)
        met = any(
            _event_start(rec) is not None
            and cutoff <= _event_start(rec) <= NOW
            and _is_person(rec.get("participant_email"), person)
            for rec in events
        )
        if not met:
            start = _free_slot(events, TODAY + _dt.timedelta(days=1), 30)
            if start is None:
                raise _Fail("no free slot")
            target_email = ctx.employee_email(person)
            ctx.add_matcher(
                "calendar_events",
                _match_event(name=name, participant=target_email, start=start, duration=30),
            )

    elif task_id == "calendar/071":
        friday = _next_weekday(TODAY, 4)
        for start, _, rec in _events_on(events, friday):
            if start.time() < _dt.time(12, 0):
                ctx.delete("calendar_events", rec["event_id"])

    elif task_id == "calendar/078":
        tuesday = _next_weekday(TODAY, 1)
        for start, _, rec in _events_on(events, tuesday):
            if start.time() > _dt.time(15, 0):
                ctx.delete("calendar_events", rec["event_id"])

    elif task_id == "calendar/093":
        for rec in events:
            name = _norm_text(rec.get("event_name"))
            start = _event_start(rec)
            if (
                start is not None
                and start > NOW
                and "health" in name
                and "wellness" in name
                and "expo" in name
            ):
                ctx.delete("calendar_events", rec["event_id"])

    elif task_id in ("customer_relationship_manager/004", "customer_relationship_manager/008", "customer_relationship_manager/009"):
        spec = {
            "customer_relationship_manager/004": ("Quinn Harris", "Won"),
            "customer_relationship_manager/008": ("Jordan Jones", "Won"),
            "customer_relationship_manager/009": ("Jamie Davis", "Lead"),
        }[task_id]
        name, status = spec
        targets = [rec for rec in customers if _customer_name_matches(rec, name)]
        if not targets:
            raise _Fail("customer not found")
        for rec in targets:
            ctx.update("crm_data", rec["customer_id"], status=status)

    elif task_id == "customer_relationship_manager/019":
        targets = [rec for rec in customers if _customer_name_matches(rec, "Jaden White")]
        if not targets:
            raise _Fail("customer not found")
        for rec in targets:
            ctx.delete("crm_data", rec["customer_id"])

    elif task_id == "customer_relationship_manager/039":
        targets = [rec for rec in customers if _customer_name_matches(rec, "Jamie Martin")]
        if not targets:
            raise _Fail("customer not found")
        target_email = ctx.employee_email("sofia")
        for rec in targets:
            ctx.update("crm_data", rec["customer_id"], assigned_to_email=target_email)

    elif task_id == "customer_relationship_manager/042":
        target_email = ctx.employee_email("lena")
        for rec in _customers_starting_with(customers, "nadia"):
            if _product_eq(rec, "Training"):
                ctx.update("crm_data", rec["customer_id"], assigned_to_email=target_email)

    elif task_id == "customer_relationship_manager/047":
        target_email = ctx.employee_email("sofia")
        for rec in _customers_starting_with(customers, "lena"):
            if _product_eq(rec, "Services"):
                ctx.update("crm_data", rec["customer_id"], assigned_to_email=target_email)

    elif task_id == "customer_relationship_manager/052":
        target_email = ctx.employee_email("raj")
        for rec in _customers_starting_with(customers, "nadia"):
            if _product_eq(rec, "Consulting") and (
                _status_eq(rec, "Qualified") or _status_eq(rec, "Proposal")
            ):
                ctx.update("crm_data", rec["customer_id"], assigned_to_email=target_email)

    elif task_id == "customer_relationship_manager/063":
        for rec in _customers_starting_with(customers, "lena"):
            if _status_eq(rec, "Qualified") and _product_eq(rec, "Hardware"):
                ctx.delete("crm_data", rec["customer_id"])

    elif task_id in ("customer_relationship_manager/071", "customer_relationship_manager/077", "customer_relationship_manager/078"):
        if task_id == "customer_relationship_manager/078":
            product = "Hardware"
            weeks = 5
        else:
            product = "Software"
            weeks = 6
        cutoff = TODAY - _dt.timedelta(weeks=weeks)
        for rec in customers:
            if not _status_eq(rec, "Proposal") or not _product_eq(rec, product):
                continue
            last = _parse_date(rec.get("last_contact_date"))
            if last is not None and last <= cutoff:
                ctx.update("crm_data", rec["customer_id"], status="Lost")

    elif task_id in ("email/014", "email/017"):
        person = "nia" if task_id == "email/014" else "nadia"
        cutoff = NOW - _dt.timedelta(days=4)
        for rec in emails:
            sent = _parse_dt(rec.get("sent_datetime"))
            if (
                _is_person(rec.get("sender/recipient"), person)
                and sent is not None
                and cutoff <= sent <= NOW
            ):
                ctx.delete("emails", rec["email_id"])

    elif task_id == "email/028":
        recipient = ctx.employee_email("dmitri")
        subject = "Update on Product Launch Analysis"
        body = (
            "Hey dmitri,\n\n"
            "I have some ideas for the process review that I'd like to run by you. "
            "When are you free?\n\n"
            "Thanks,\n\n"
            "Sam"
        )
        ctx.add_matcher("emails", _match_sent_email(recipient, subject, body))

    elif task_id == "email/037":
        source = _latest_email(
            emails,
            lambda rec: _is_person(rec.get("sender/recipient"), "raj")
            and _text_eq(rec.get("subject"), "Update on IT Systems Update Briefing"),
        )
        if source is None:
            raise _Fail("source email not found")
        body = "Thanks for the update - I will get back to you tomorrow."
        ctx.add_matcher("emails", _match_reply_email(source, body, ctx.trace))

    elif task_id == "email/049":
        prev_monday = TODAY - _dt.timedelta(days=TODAY.weekday() + 7)
        prev_sunday = prev_monday + _dt.timedelta(days=6)
        recipient = ctx.employee_email("carlos")
        matching_subject_count = sum(
            1
            for rec in emails
            if _text_contains(rec.get("subject"), "Update on introductory call")
        )
        for rec in emails:
            sent_date = _parse_date(rec.get("sent_datetime"))
            if (
                _is_person(rec.get("sender/recipient"), "nia")
                and _text_contains(rec.get("subject"), "Update on introductory call")
                and sent_date is not None
                and prev_monday <= sent_date <= prev_sunday
            ):
                ctx.add_matcher(
                    "emails",
                    _match_forward_email(
                        rec,
                        recipient,
                        ctx.trace,
                        subject_unique=(matching_subject_count == 1),
                    ),
                )

    elif task_id in ("email/054", "email/056"):
        if task_id == "email/054":
            subject = "Task Update on Add animation to form submission button"
            person = "raj"
        else:
            subject = "Task Update on Design logo for blog"
            person = "yuki"
        source = _latest_email(emails, lambda rec: _text_eq(rec.get("subject"), subject))
        if source is None:
            raise _Fail("source email not found")
        recipient = ctx.employee_email(person)
        subject_count = sum(
            1 for rec in emails if _text_eq(rec.get("subject"), subject)
        )
        ctx.add_matcher(
            "emails",
            _match_forward_email(
                source, recipient, ctx.trace, subject_unique=(subject_count == 1)
            ),
        )

    elif task_id == "email/068":
        source = _latest_email(
            emails, lambda rec: _is_person(rec.get("sender/recipient"), "akira")
        )
        if source is None:
            raise _Fail("source email not found")
        recipient = ctx.employee_email("anaya")
        subject_count = sum(
            1 for rec in emails if _text_eq(rec.get("subject"), source.get("subject"))
        )
        ctx.add_matcher(
            "emails",
            _match_forward_email(
                source, recipient, ctx.trace, subject_unique=(subject_count == 1)
            ),
        )

    elif task_id == "email/069":
        source = _latest_email(
            emails, lambda rec: _is_person(rec.get("sender/recipient"), "olga")
        )
        if source is None:
            raise _Fail("source email not found")
        recipient = ctx.employee_email("raj")
        subject_count = sum(
            1 for rec in emails if _text_eq(rec.get("subject"), source.get("subject"))
        )
        ctx.add_matcher(
            "emails",
            _match_forward_email(
                source, recipient, ctx.trace, subject_unique=(subject_count == 1)
            ),
        )

    elif task_id == "email/072":
        source = _latest_email(
            emails,
            lambda rec: _text_eq(rec.get("subject"), "Update on IT Systems Update Briefing"),
        )
        if source is None:
            raise _Fail("source email not found")
        subject_count = sum(
            1
            for rec in emails
            if _text_eq(rec.get("subject"), "Update on IT Systems Update Briefing")
        )
        for person in ("dmitri", "yuki"):
            recipient = ctx.employee_email(person)
            ctx.add_matcher(
                "emails",
                _match_forward_email(
                    source, recipient, ctx.trace, subject_unique=(subject_count == 1)
                ),
            )

    elif task_id in ("email/082", "email/086"):
        person = "chenwei" if task_id == "email/082" else "amir"
        source = _latest_email(
            emails, lambda rec: _is_person(rec.get("sender/recipient"), person)
        )
        if source is None:
            raise _Fail("source email not found")
        ctx.add_matcher("emails", _match_reply_email(source, "Got it, thank you!", ctx.trace))

    elif task_id == "multi_domain/020":
        sources = [
            rec
            for rec in emails
            if _parse_date(rec.get("sent_datetime")) == _dt.date(2023, 10, 19)
            and _text_eq(rec.get("subject"), "Update on Supply Chain Enhancement Workshop")
        ]
        if not sources:
            raise _Fail("source email not found")
        source = sources[0]
        sender = source.get("sender/recipient")
        start = _dt.datetime(2023, 12, 11, 12, 0, 0)
        ctx.add_matcher(
            "calendar_events",
            _match_event(
                name="Update on Supply Chain Enhancement Workshop",
                participant=sender,
                start=start,
                duration=90,
            ),
        )

    elif task_id == "multi_domain/044":
        cutoff = NOW - _dt.timedelta(days=2)
        heard = any(
            _is_person(rec.get("sender/recipient"), "yuki")
            and _parse_dt(rec.get("sent_datetime")) is not None
            and cutoff <= _parse_dt(rec.get("sent_datetime")) <= NOW
            for rec in emails
        )
        if not heard:
            start = _dt.datetime(2023, 12, 1, 15, 30, 0)
            ctx.add_matcher(
                "calendar_events",
                _match_event(
                    name="Catch up with yuki",
                    participant=ctx.employee_email("yuki"),
                    start=start,
                    duration=30,
                ),
            )

    elif task_id in ("multi_domain/051", "multi_domain/056"):
        person = "fatima" if task_id == "multi_domain/051" else "yuki"
        last_meeting = None
        for rec in events:
            start = _event_start(rec)
            if start is not None and start <= NOW and _is_person(rec.get("participant_email"), person):
                if last_meeting is None or start > last_meeting:
                    last_meeting = start
        needs_email = last_meeting is None or (NOW - last_meeting) > _dt.timedelta(days=10)
        if needs_email:
            ctx.add_matcher(
                "emails",
                _match_sent_email(
                    ctx.employee_email(person),
                    "Catch up soon?",
                    "We haven't caught up in a while - can you send some availability over next week?",
                ),
            )

    elif task_id == "multi_domain/071":
        overdue = any(
            _local_first_part(rec.get("assigned_to_email")) == "kofi" and _is_overdue(rec)
            for rec in tasks
        )
        recipient = ctx.employee_email("kofi")
        if overdue:
            ctx.add_matcher(
                "emails",
                _match_sent_email(
                    recipient,
                    "Overdue tasks",
                    "You have a few overdue tasks - can you update me on them?",
                ),
            )
        else:
            ctx.add_matcher(
                "emails",
                _match_sent_email(
                    recipient,
                    "Good work this sprint",
                    "Nice work keeping on top of your tasks this sprint!",
                ),
            )

    elif task_id in ("multi_domain/084", "multi_domain/089"):
        person = "olga" if task_id == "multi_domain/084" else "carlos"
        overdue = any(
            _local_first_part(rec.get("assigned_to_email")) == person and _is_overdue(rec)
            for rec in tasks
        )
        if overdue:
            start = _free_slot(events, TODAY + _dt.timedelta(days=1), 30)
            if start is None:
                raise _Fail("no free slot")
            ctx.add_matcher(
                "calendar_events",
                _match_event(
                    name="Catch up on overdue tasks",
                    participant=ctx.employee_email(person),
                    start=start,
                    duration=30,
                ),
            )

    elif task_id == "multi_domain/096":
        result = _eval_metric(
            ctx.trace,
            "analytics.get_average_session_duration",
            _dt.date(2023, 10, 17),
            lambda value: value < 41,
        )
        if result is None:
            raise _Fail("analytics condition not established")
        if result:
            ctx.add_matcher(
                "emails",
                _match_sent_email(
                    "jinsoo.kim@atlas.com",
                    "Update on average session duration",
                    "I noticed average session duration was less than 41 - can you update me?",
                ),
            )

    elif task_id == "multi_domain/109":
        result = _eval_metric(
            ctx.trace,
            "analytics.engaged_users_count",
            _dt.date(2023, 9, 10),
            lambda value: value < 1,
        )
        if result is None:
            raise _Fail("analytics condition not established")
        if result:
            start = _free_slot(events, TODAY + _dt.timedelta(days=1), 30)
            if start is None:
                raise _Fail("no free slot")
            ctx.add_matcher(
                "calendar_events",
                _match_event(
                    name="Discuss engaged users",
                    participant=ctx.employee_email("nadia"),
                    start=start,
                    duration=30,
                ),
            )

    elif task_id in ("multi_domain/120", "multi_domain/121"):
        if task_id == "multi_domain/120":
            window_start = _dt.date(2023, 11, 27)
            predicate = lambda value: value > 19
        else:
            window_start = _dt.date(2023, 10, 3)
            predicate = lambda value: value > 41
        result = _eval_metric(
            ctx.trace,
            "analytics.get_average_session_duration",
            window_start,
            predicate,
        )
        if result is None:
            raise _Fail("analytics condition not established")
        if result:
            counts = {}
            for rec in tasks:
                if _task_board_eq(rec, "Front end") and _task_list_eq(rec, "Completed"):
                    email = _text(rec.get("assigned_to_email")).strip().lower()
                    counts[email] = counts.get(email, 0) + 1
            if not counts:
                raise _Fail("no completed front-end tasks")
            best = max(counts.values())
            assignees = {email for email, count in counts.items() if count == best}
            due_dates = {_dt.date(2023, 12, 1), _dt.date(2023, 12, 8)}
            ctx.add_matcher(
                "project_tasks",
                _match_task(
                    name="Improve average session duration",
                    assignee=assignees,
                    list_name="Backlog",
                    due_date=due_dates,
                    board="Front end",
                ),
            )

    elif task_id == "multi_domain/201":
        result = _eval_metric(
            ctx.trace,
            "analytics.total_visits_count",
            _dt.date(2023, 9, 18),
            lambda value: value > 3,
        )
        if result is None:
            raise _Fail("analytics condition not established")
        kofi = ctx.employee_email("kofi")
        if result:
            due_dates = {_dt.date(2023, 12, 1), _dt.date(2023, 12, 8)}
            ctx.add_matcher(
                "project_tasks",
                _match_task(
                    name="Improve total visits",
                    assignee=kofi,
                    list_name="Backlog",
                    due_date=due_dates,
                    board="Front end",
                ),
            )
            start = _free_slot(events, TODAY + _dt.timedelta(days=1), 30)
            if start is None:
                raise _Fail("no free slot")
            ctx.add_matcher(
                "calendar_events",
                _match_event(
                    name="Discuss total visits",
                    participant=kofi,
                    start=start,
                    duration=30,
                ),
            )
        else:
            ctx.add_matcher(
                "emails",
                _match_sent_email(
                    kofi,
                    "New leads for you",
                    "total visits looks good, so there are new leads for you",
                ),
            )
            for rec in customers:
                if _local_first_part(rec.get("assigned_to_email")) == "sofia":
                    ctx.update("crm_data", rec["customer_id"], assigned_to_email=kofi)

    elif task_id == "project_management/012":
        ctx.add_matcher(
            "project_tasks",
            _match_task(
                name="Create wireframe for dashboard",
                assignee=ctx.employee_email("jinsoo"),
                list_name="Backlog",
                due_date=_dt.date(2023, 12, 4),
                board="Front end",
            ),
        )

    elif task_id == "project_management/019":
        ctx.add_matcher(
            "project_tasks",
            _match_task(
                name="Fix bug in user authentication module",
                assignee=ctx.employee_email("yuki"),
                list_name="Backlog",
                due_date=_dt.date(2023, 12, 6),
                board="Front end",
            ),
        )

    elif task_id in ("project_management/033", "project_management/035"):
        for rec in tasks:
            if _local_first_part(rec.get("assigned_to_email")) == "fatima" and _task_list_eq(
                rec, "In Review"
            ):
                ctx.update("project_tasks", rec["task_id"], list_name="Completed")

    elif task_id == "project_management/034":
        for rec in tasks:
            if _local_first_part(rec.get("assigned_to_email")) == "luis" and _task_list_eq(
                rec, "In Review"
            ):
                ctx.update("project_tasks", rec["task_id"], list_name="Completed")

    elif task_id in ("project_management/045", "project_management/048"):
        if task_id == "project_management/045":
            person, target = "santiago", "leila"
        else:
            person, target = "chenwei", "yuki"
        target_email = ctx.employee_email(target)
        for rec in tasks:
            if _local_first_part(rec.get("assigned_to_email")) == person and _task_list_eq(
                rec, "In Progress"
            ):
                ctx.update("project_tasks", rec["task_id"], assigned_to_email=target_email)

    elif task_id in ("project_management/054", "project_management/058"):
        person = "jinsoo" if task_id == "project_management/054" else "santiago"
        for rec in tasks:
            if _local_first_part(rec.get("assigned_to_email")) == person and _task_list_eq(
                rec, "In Progress"
            ):
                ctx.update("project_tasks", rec["task_id"], list_name="Backlog")

    elif task_id in ("project_management/072", "project_management/073", "project_management/078"):
        spec = {
            "project_management/072": ("nia", "olga"),
            "project_management/073": ("anaya", "nia"),
            "project_management/078": ("fatima", "kofi"),
        }[task_id]
        person, target = spec
        urgent = _most_urgent(tasks, person)
        if urgent is not None:
            ctx.update(
                "project_tasks",
                urgent["task_id"],
                assigned_to_email=ctx.employee_email(target),
            )

    else:
        raise _Fail("unknown task id")


def _verify(task_id, pre, post, trace, answer):
    if not isinstance(task_id, str):
        raise _Fail("bad task id")
    task_id = task_id.strip()
    if not isinstance(pre, dict) or not isinstance(post, dict):
        raise _Fail("bad state")
    if trace is None:
        trace = []
    if not isinstance(trace, list):
        raise _Fail("bad trace")

    ctx = _Context(pre, post, trace, answer)
    _apply_task(task_id, ctx)
    _check_end_state(ctx)
    return "PASS"
