"""Verifier for the simulated workplace tool-use environment.

The verifier is deliberately self-contained: it derives the expected end state
from the supplied pre-state and checks the supplied post-state.  It does not use
the reference files at grading time.
"""

from __future__ import annotations

import html
import re
import unicodedata
from datetime import date, datetime, timedelta

PASS = "PASS"
FAIL = "FAIL"

TODAY = date(2023, 11, 30)
NOW = datetime(2023, 11, 30, 0, 0, 0)
TOMORROW = date(2023, 12, 1)
NEXT_FRIDAY = date(2023, 12, 8)

# The staff directory is represented by a hash in the supplied pre-states, so
# the stable address mapping is recorded here (it is also recoverable from the
# calendar/e-mail/project records in the state).
PEOPLE = {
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

ID_FIELDS = {
    "calendar_events": "event_id",
    "crm_data": "customer_id",
    "emails": "email_id",
    "project_tasks": "task_id",
    "plots_data": "file_path",
}

MUTABLE_TABLES = ("calendar_events", "crm_data", "emails", "project_tasks")


# ---------------------------------------------------------------------------
# Basic normalisation helpers
# ---------------------------------------------------------------------------

def _nt(value) -> str:
    """Normalise human text for comparison (case/space/entity insensitive)."""
    if value is None:
        return ""
    s = html.unescape(str(value))
    s = unicodedata.normalize("NFKC", s)
    s = s.replace("\u2019", "'").replace("\u2018", "'")
    s = s.replace("\u201c", '"').replace("\u201d", '"')
    s = re.sub(r"\s+", " ", s).strip().lower()
    return s


def _email(value) -> str:
    return "" if value is None else str(value).strip().lower()


def _body(value) -> str:
    if value is None:
        return ""
    s = str(value).replace("\r\n", "\n").replace("\r", "\n")
    return "\n".join(line.rstrip() for line in s.split("\n")).strip()


def _loose(value) -> str:
    """Whitespace-insensitive, case-insensitive text used for quoted content."""
    s = html.unescape(str(value)) if value is not None else ""
    s = unicodedata.normalize("NFKC", s)
    return re.sub(r"\s+", " ", s).strip().lower()


def _dt(value):
    if isinstance(value, datetime):
        return value
    if isinstance(value, date):
        return datetime(value.year, value.month, value.day)
    if value is None:
        return None
    s = str(value).strip()
    formats = (
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d %H:%M",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%dT%H:%M",
        "%Y-%m-%d",
        "%m/%d/%Y %H:%M:%S",
        "%m/%d/%Y %H:%M",
        "%m/%d/%Y",
    )
    for fmt in formats:
        try:
            return datetime.strptime(s, fmt)
        except (TypeError, ValueError):
            pass
    return None


def _date(value):
    d = _dt(value)
    return None if d is None else d.date()


def _num(value):
    if value is None:
        return None
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    m = re.search(r"-?\d+(?:\.\d+)?", str(value))
    if not m:
        return None
    try:
        return float(m.group(0))
    except (TypeError, ValueError):
        return None


def _same_scalar(a, b) -> bool:
    if a is None and b is None:
        return True
    if a is None or b is None:
        # Treat missing and empty text as equivalent.
        return (a is None and isinstance(b, str) and b.strip() == "") or (
            b is None and isinstance(a, str) and a.strip() == ""
        )
    if isinstance(a, (int, float)) or isinstance(b, (int, float)):
        na, nb = _num(a), _num(b)
        if na is not None and nb is not None:
            return abs(na - nb) < 1e-6
    return str(a).strip() == str(b).strip()


EMAIL_FIELDS = {
    "participant_email",
    "assigned_to_email",
    "customer_email",
    "sender/recipient",
    "email",
}
TEXT_FIELDS = {
    "event_name",
    "task_name",
    "customer_name",
    "subject",
    "status",
    "product_interest",
    "list_name",
    "board",
    "inbox/outbox",
}
DATE_FIELDS = {"due_date", "last_contact_date", "follow_up_by"}
DATETIME_FIELDS = {"event_start", "sent_datetime"}


def _value_equal(field: str, a, b) -> bool:
    if field in EMAIL_FIELDS:
        if a is None and b is None:
            return True
        return _email(a) == _email(b)
    if field == "duration":
        na, nb = _num(a), _num(b)
        if na is not None and nb is not None:
            return abs(na - nb) < 1e-6
        return _same_scalar(a, b)
    if field in DATE_FIELDS:
        da, db = _date(a), _date(b)
        if da is not None and db is not None:
            return da == db
        return _same_scalar(a, b)
    if field in DATETIME_FIELDS:
        da, db = _dt(a), _dt(b)
        if da is not None and db is not None:
            return da == db
        return _same_scalar(a, b)
    if field in TEXT_FIELDS:
        return _nt(a) == _nt(b)
    if field == "body":
        return _body(a) == _body(b)
    if field.endswith("_id") or field == "file_path":
        if a is None and b is None:
            return True
        return str(a).strip() == str(b).strip()
    return _same_scalar(a, b)


def _internal_field(field: str) -> bool:
    return field.startswith("_") or field in {"deleted", "is_deleted", "tombstone"}


def _record_fields(rec, other=None):
    keys = set(rec.keys())
    if other is not None:
        keys |= set(other.keys())
    return {k for k in keys if not _internal_field(k)}


def _diff_fields(a, b, columns=None):
    out = []
    for f in _record_fields(a, b):
        if columns is not None and f not in columns:
            continue
        if not _value_equal(f, a.get(f), b.get(f)):
            out.append(f)
    return out


# ---------------------------------------------------------------------------
# State parsing
# ---------------------------------------------------------------------------

def _truthy_flag(value) -> bool:
    if value is True:
        return True
    if isinstance(value, str):
        return value.strip().lower() in {"true", "1", "yes", "deleted"}
    return False


def _coerce_ids(value, id_field) -> set:
    out = set()
    if isinstance(value, dict):
        if id_field in value and not isinstance(value.get(id_field), dict):
            ident = value.get(id_field)
            if ident is not None:
                out.add(str(ident).strip())
        else:
            for key, item in value.items():
                if isinstance(item, dict) and item.get(id_field) is not None:
                    out.add(str(item.get(id_field)).strip())
                else:
                    out.add(str(key).strip())
    elif isinstance(value, (list, tuple, set)):
        for item in value:
            if isinstance(item, dict):
                if item.get(id_field) is not None:
                    out.add(str(item.get(id_field)).strip())
            else:
                out.add(str(item).strip())
    elif value is not None:
        out.add(str(value).strip())
    return out


class StateError(Exception):
    pass


class State:
    def __init__(self, raw):
        if not isinstance(raw, dict):
            raise StateError("state is not a mapping")
        self.raw = raw
        self.rows = {}
        self.columns = {}
        for table, id_field in ID_FIELDS.items():
            if table in raw:
                self.rows[table] = self._parse_table(raw[table], id_field)
                cols = raw[table].get("columns") if isinstance(raw[table], dict) else None
                self.columns[table] = set(cols) if isinstance(cols, list) else None
            else:
                self.rows[table] = {}
                self.columns[table] = None

        # Also tolerate deletion metadata kept outside the table object.
        for table, id_field in ID_FIELDS.items():
            for key in (table + "_deleted", table + "_removed"):
                if key in raw:
                    for ident in _coerce_ids(raw.get(key), id_field):
                        self.rows[table].pop(ident, None)
        for key in ("deleted", "deleted_ids", "removed", "removed_ids"):
            val = raw.get(key)
            if isinstance(val, dict):
                for table, ids in val.items():
                    if table in self.rows:
                        for ident in _coerce_ids(ids, ID_FIELDS[table]):
                            self.rows[table].pop(ident, None)

    @staticmethod
    def _parse_table(container, id_field):
        rows = []
        deleted_ids = set()

        if isinstance(container, list):
            rows.extend(container)
        elif isinstance(container, dict):
            seed = container.get("seed")
            new = container.get("new")
            has_sections = "seed" in container or "new" in container
            if has_sections:
                if isinstance(seed, dict):
                    rows.extend(v for v in seed.values() if isinstance(v, dict))
                elif isinstance(seed, list):
                    rows.extend(v for v in seed if isinstance(v, dict))
                if isinstance(new, dict):
                    rows.extend(v for v in new.values() if isinstance(v, dict))
                elif isinstance(new, list):
                    rows.extend(v for v in new if isinstance(v, dict))
            else:
                # A flat id -> record mapping.
                vals = [v for v in container.values() if isinstance(v, dict)]
                if vals and len(vals) == len(container):
                    rows.extend(vals)
                elif id_field in container:
                    rows.append(container)

            for key in ("deleted", "deleted_ids", "removed", "removed_ids"):
                val = container.get(key)
                if isinstance(val, dict):
                    if id_field in val and not isinstance(val.get(id_field), dict):
                        # Single record.
                        ident = val.get(id_field)
                        if ident is not None:
                            deleted_ids.add(str(ident).strip())
                    else:
                        for item_id, item in val.items():
                            if isinstance(item, dict) and item.get(id_field) is not None:
                                deleted_ids.add(str(item.get(id_field)).strip())
                            else:
                                deleted_ids.add(str(item_id).strip())
                elif isinstance(val, (list, tuple, set)):
                    for item in val:
                        if isinstance(item, dict):
                            ident = item.get(id_field)
                            if ident is not None:
                                deleted_ids.add(str(ident).strip())
                        else:
                            deleted_ids.add(str(item).strip())
        else:
            raise StateError("table is not a list or mapping")

        out = {}
        for rec in rows:
            if not isinstance(rec, dict):
                continue
            if any(_truthy_flag(rec.get(k)) for k in
                   ("deleted", "_deleted", "tombstone", "is_deleted")):
                ident = rec.get(id_field)
                if ident is not None:
                    deleted_ids.add(str(ident).strip())
                continue
            ident = rec.get(id_field)
            if ident is None:
                continue
            ident = str(ident).strip()
            if ident in deleted_ids:
                continue
            # Later rows (new / duplicates) override earlier seed rows.  If a
            # row only carries changed columns, merge it with the prior row.
            if ident in out and isinstance(out[ident], dict):
                merged = dict(out[ident])
                merged.update(rec)
                out[ident] = merged
            else:
                out[ident] = rec

        for ident in list(deleted_ids):
            out.pop(ident, None)
        return out


# ---------------------------------------------------------------------------
# Generic expected-change checker
# ---------------------------------------------------------------------------

def _verify_changes(pre: State, post: State, deletes=None, updates=None, creates=None):
    """Validate that post is exactly pre plus the listed changes.

    deletes: {table: iterable(ids)}
    updates: {table: {id: {field: expected_value}}}
    creates: {table: [matcher, ...]} where matcher(record) -> bool
    """
    deletes = deletes or {}
    updates = updates or {}
    creates = creates or {}

    # Be strict about unintended modifications in every mutable table.  If the
    # caller omitted a table, it must be unchanged.
    tables = set(MUTABLE_TABLES)
    tables |= set(deletes) | set(updates) | set(creates)

    for table in sorted(tables):
        pre_rows = pre.rows.get(table, {})
        post_rows = post.rows.get(table, {})

        expected_deletes = {str(x).strip() for x in deletes.get(table, ())}
        allowed_updates = updates.get(table, {})
        matchers = list(creates.get(table, ()))

        pre_ids = set(pre_rows)
        post_ids = set(post_rows)

        missing = pre_ids - post_ids
        if missing != expected_deletes:
            return False

        new_ids = post_ids - pre_ids
        if len(new_ids) != len(matchers):
            return False
        unmatched = [post_rows[i] for i in sorted(new_ids)]
        for matcher in matchers:
            found = None
            for idx, rec in enumerate(unmatched):
                try:
                    if matcher(rec):
                        found = idx
                        break
                except Exception:
                    continue
            if found is None:
                return False
            unmatched.pop(found)

        for ident in pre_ids & post_ids:
            before = pre_rows[ident]
            after = post_rows[ident]
            cols = pre.columns.get(table)
            if cols is None:
                cols = post.columns.get(table)
            diffs = _diff_fields(before, after, cols)
            allowed = allowed_updates.get(ident)
            if allowed is None:
                if diffs:
                    return False
                continue
            for field in diffs:
                if field not in allowed:
                    return False
            for field, expected in allowed.items():
                if not _value_equal(field, after.get(field), expected):
                    return False
    return True


# ---------------------------------------------------------------------------
# Field / record matchers
# ---------------------------------------------------------------------------

def _event_matcher(name=None, participant=None, start=None, duration=None,
                   name_contains=None, name_any=False):
    def match(rec):
        if name is not None and not _value_equal("event_name", rec.get("event_name"), name):
            return False
        if name_contains is not None and _nt(name_contains) not in _nt(rec.get("event_name")):
            return False
        if name_any and not _nt(rec.get("event_name")):
            return False
        if participant is not None and not _value_equal("participant_email", rec.get("participant_email"), participant):
            return False
        if start is not None and not _value_equal("event_start", rec.get("event_start"), start):
            return False
        if duration is not None and not _value_equal("duration", rec.get("duration"), duration):
            return False
        return True
    return match


def _task_matcher(task_name=None, assigned_to_email=None, list_name=None,
                  due_date=None, board=None):
    def match(rec):
        if task_name is not None and not _value_equal("task_name", rec.get("task_name"), task_name):
            return False
        if assigned_to_email is not None and not _value_equal("assigned_to_email", rec.get("assigned_to_email"), assigned_to_email):
            return False
        if list_name is not None and not _value_equal("list_name", rec.get("list_name"), list_name):
            return False
        if due_date is not None and not _value_equal("due_date", rec.get("due_date"), due_date):
            return False
        if board is not None and not _value_equal("board", rec.get("board"), board):
            return False
        return True
    return match


def _outbox(rec) -> bool:
    kind = _nt(rec.get("inbox/outbox"))
    return kind.startswith("out") or kind.startswith("sent")


def _trace_call_ok(call) -> bool:
    if not isinstance(call, dict):
        return False
    ok = call.get("ok")
    if ok is False:
        return False
    if isinstance(ok, str) and ok.strip().lower() in {"false", "0", "no"}:
        return False
    error = call.get("error")
    if error not in (None, "", False):
        return False
    return True


def _trace_action(trace, tool, **expected) -> bool:
    for call in trace or []:
        if not isinstance(call, dict) or call.get("tool") != tool:
            continue
        if not _trace_call_ok(call):
            continue
        args = call.get("args") or {}
        if not isinstance(args, dict):
            continue
        good = True
        for key, value in expected.items():
            actual = args.get(key)
            if key == "recipient":
                good = _email(actual) == _email(value)
            elif key == "subject":
                good = _nt(actual) == _nt(value)
            elif key == "body":
                good = _body(actual) == _body(value)
            elif key == "body_contains":
                good = _loose(value) in _loose(actual)
            elif key == "subject_contains":
                good = _nt(value) in _nt(actual)
            else:
                good = str(actual).strip() == str(value).strip()
            if not good:
                break
        if good:
            return True
    return False


def _trace_send_ok(trace, recipient, subject, body) -> bool:
    return _trace_action(trace, "email.send_email", recipient=recipient,
                         subject=subject, body=body)


def _trace_reply_ok(trace, source, body) -> bool:
    src_id = source.get("email_id")
    recipient = _email(source.get("sender/recipient"))
    if _trace_action(trace, "email.reply_email", email_id=src_id, body=body):
        return True
    for call in trace or []:
        if not isinstance(call, dict) or call.get("tool") != "email.send_email":
            continue
        if not _trace_call_ok(call):
            continue
        args = call.get("args") or {}
        if not isinstance(args, dict):
            continue
        if _email(args.get("recipient")) != recipient:
            continue
        if _body(args.get("body")) != _body(body):
            continue
        if _nt(source.get("subject")) in _nt(args.get("subject")):
            return True
    return False


def _trace_forward_ok(trace, source, recipient) -> bool:
    src_id = source.get("email_id")
    if _trace_action(trace, "email.forward_email", email_id=src_id,
                     recipient=recipient):
        return True
    src_body = _loose(source.get("body"))
    for call in trace or []:
        if not isinstance(call, dict) or call.get("tool") != "email.send_email":
            continue
        if not _trace_call_ok(call):
            continue
        args = call.get("args") or {}
        if not isinstance(args, dict):
            continue
        if _email(args.get("recipient")) != _email(recipient):
            continue
        body = _loose(args.get("body"))
        if src_body and src_body in body:
            return True
        if len(src_body) > 80 and src_body[:80] in body:
            return True
        if _nt(source.get("subject")) in _nt(args.get("subject")) and src_body[:40] in body:
            return True
    return False


def _email_send_matcher(recipient, subject=None, body=None,
                        subject_contains=None, source=None,
                        reply_subject_contains=None, trace_ok=None):
    """Match an e-mail created by send/reply/forward.

    For replies/forwards we do not require a particular subject prefix (tools
    differ), but we do require that the subject or body references the original
    message and that the original body is actually carried along.
    """
    def content_match(rec):
        if not _outbox(rec):
            return False
        if not _value_equal("sender/recipient", rec.get("sender/recipient"), recipient):
            return False
        if subject is not None and not _value_equal("subject", rec.get("subject"), subject):
            return False
        if subject_contains is not None:
            if _nt(subject_contains) not in _nt(rec.get("subject")):
                return False
        if reply_subject_contains is not None:
            subj = _nt(rec.get("subject"))
            if _nt(reply_subject_contains) not in subj and not subj.startswith(("re:", "re ")):
                return False
        if body is not None and not _value_equal("body", rec.get("body"), body):
            return False
        if source is not None:
            src = source
            subj_ok = _nt(src.get("subject")) in _nt(rec.get("subject"))
            body_ok = _loose(src.get("body")) in _loose(rec.get("body"))
            if not body_ok:
                # Some forward tools truncate or quote only part of the body.
                src_loose = _loose(src.get("body"))
                if len(src_loose) > 80:
                    body_ok = src_loose[:80] in _loose(rec.get("body"))
            if not (subj_ok and body_ok):
                return False
        return True

    def match(rec):
        if not _outbox(rec):
            return False
        if not _value_equal("sender/recipient", rec.get("sender/recipient"), recipient):
            return False
        if content_match(rec):
            return True
        if trace_ok is not None:
            try:
                return bool(trace_ok())
            except Exception:
                return False
        return False
    return match


# ---------------------------------------------------------------------------
# Table-specific helpers
# ---------------------------------------------------------------------------

def _events(pre: State):
    return list(pre.rows.get("calendar_events", {}).values())


def _event_date(rec):
    d = _dt(rec.get("event_start"))
    return None if d is None else d.date()


def _event_start(rec):
    return _dt(rec.get("event_start"))


def _sorted_events(recs):
    def key(rec):
        d = _event_start(rec)
        return (d is not None, d or datetime.min, str(rec.get("event_id", "")))
    return sorted(recs, key=key)


def _first_on(recs, day):
    on = [r for r in recs if _event_date(r) == day]
    return _sorted_events(on)[0] if on else None


def _last_on(recs, day):
    on = [r for r in recs if _event_date(r) == day]
    return _sorted_events(on)[-1] if on else None


def _next_named(recs, name):
    matches = [r for r in recs if _nt(r.get("event_name")) == _nt(name)]
    future = [r for r in matches if _event_start(r) is not None and _event_start(r) >= NOW]
    return _sorted_events(future)[0] if future else None


def _events_with(recs, email_addr):
    addr = _email(email_addr)
    out = []
    for r in recs:
        if _email(r.get("participant_email")) == addr:
            out.append(r)
    return out


def _has_meeting_since(recs, email_addr, start_day):
    addr = _email(email_addr)
    for r in recs:
        if _email(r.get("participant_email")) != addr:
            continue
        d = _event_date(r)
        if d is not None and start_day <= d <= TODAY:
            return True
    return False


def _first_free_slot(recs, day, minutes):
    busy = []
    for r in recs:
        s = _event_start(r)
        if s is None:
            continue
        dur = _num(r.get("duration"))
        if dur is None:
            continue
        e = s + timedelta(minutes=dur)
        # Clip to the day.
        day_lo = datetime(day.year, day.month, day.day)
        day_hi = day_lo + timedelta(days=1)
        s2 = max(s, day_lo)
        e2 = min(e, day_hi)
        if e2 > s2:
            busy.append((s2, e2))
    busy.sort()

    start = datetime(day.year, day.month, day.day, 9, 0, 0)
    end = datetime(day.year, day.month, day.day, 18, 0, 0)
    cursor = start
    for s, e in busy:
        if e <= cursor:
            continue
        if s >= cursor + timedelta(minutes=minutes):
            return cursor
        if e > cursor:
            cursor = e
    if cursor + timedelta(minutes=minutes) <= end:
        return cursor
    return None


def _emails(pre: State):
    return list(pre.rows.get("emails", {}).values())


def _is_inbox(rec):
    kind = _nt(rec.get("inbox/outbox"))
    return kind.startswith("in") or kind.startswith("received")


def _send_date(rec):
    return _date(rec.get("sent_datetime"))


def _email_from(rec, email_addr):
    return _is_inbox(rec) and _email(rec.get("sender/recipient")) == _email(email_addr)


def _latest_email(recs):
    valid = [r for r in recs if _dt(r.get("sent_datetime")) is not None]
    if not valid:
        return None
    return max(valid, key=lambda r: (_dt(r.get("sent_datetime")), str(r.get("email_id", ""))))


def _latest_from(recs, email_addr):
    return _latest_email([r for r in recs if _email_from(r, email_addr)])


def _latest_about(recs, phrase, sender=None, date_min=None, date_max=None):
    candidates = []
    for r in recs:
        if sender is not None and not _email_from(r, sender):
            continue
        if _nt(phrase) not in _nt(r.get("subject")):
            continue
        d = _send_date(r)
        if date_min is not None and (d is None or d < date_min):
            continue
        if date_max is not None and (d is None or d > date_max):
            continue
        candidates.append(r)
    return _latest_email(candidates)


def _all_about(recs, phrase, sender=None, date_min=None, date_max=None):
    candidates = []
    for r in recs:
        if sender is not None and not _email_from(r, sender):
            continue
        if _nt(phrase) not in _nt(r.get("subject")):
            continue
        d = _send_date(r)
        if date_min is not None and (d is None or d < date_min):
            continue
        if date_max is not None and (d is None or d > date_max):
            continue
        candidates.append(r)
    return sorted(candidates, key=lambda r: (_send_date(r) or date.min,
                                             str(r.get("email_id", ""))))


def _crm(pre: State):
    return list(pre.rows.get("crm_data", {}).values())


def _crm_name(rec):
    return _nt(rec.get("customer_name"))


def _crm_named(recs, name):
    target = _nt(name)
    return [r for r in recs if _crm_name(r) == target]


def _tasks(pre: State):
    return list(pre.rows.get("project_tasks", {}).values())


def _task_due(rec):
    return _date(rec.get("due_date"))


def _task_is_open(rec):
    return _nt(rec.get("list_name")) != "completed"


def _overdue_tasks(recs, email_addr):
    out = []
    for r in recs:
        if _email(r.get("assigned_to_email")) != _email(email_addr):
            continue
        if not _task_is_open(r):
            continue
        due = _task_due(r)
        if due is not None and due < TODAY:
            out.append(r)
    return out


def _most_urgent_task(recs, email_addr):
    candidates = []
    for r in recs:
        if _email(r.get("assigned_to_email")) != _email(email_addr):
            continue
        if not _task_is_open(r):
            continue
        candidates.append(r)
    if not candidates:
        return None

    def key(r):
        due = _task_due(r)
        return (due is None, due or date.max, str(r.get("task_id", "")))
    return sorted(candidates, key=key)[0]


def _most_completed_frontend(recs):
    counts = {}
    for r in recs:
        if _nt(r.get("board")) != "front end":
            continue
        if _nt(r.get("list_name")) != "completed":
            continue
        addr = _email(r.get("assigned_to_email"))
        if addr:
            counts[addr] = counts.get(addr, 0) + 1
    if not counts:
        return None
    return sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[0][0]


# ---------------------------------------------------------------------------
# Task handlers
# ---------------------------------------------------------------------------

def _t_calendar_001(pre, post, trace, answer):
    target = _first_on(_events(pre), date(2023, 12, 13))
    if target is None:
        return False
    return _verify_changes(pre, post, deletes={"calendar_events": [target["event_id"]]})


def _t_calendar_016(pre, post, trace, answer):
    target = _last_on(_events(pre), date(2023, 12, 8))
    if target is None:
        return False
    return _verify_changes(
        pre, post,
        updates={"calendar_events": {target["event_id"]: {"event_name": "feedback discussion"}}},
    )


def _t_calendar_021(pre, post, trace, answer):
    recs = _events(pre)
    candidates = [r for r in recs if _event_date(r) == date(2023, 12, 4)
                  and _email(r.get("participant_email")) == PEOPLE["yuki"]]
    if not candidates:
        return False
    target = _sorted_events(candidates)[0]
    start = _event_start(target)
    if start is None:
        return False
    new_start = (start + timedelta(minutes=90)).strftime("%Y-%m-%d %H:%M:%S")
    return _verify_changes(
        pre, post,
        updates={"calendar_events": {target["event_id"]: {"event_start": new_start}}},
    )


def _t_calendar_next_named(name):
    def handler(pre, post, trace, answer):
        target = _next_named(_events(pre), name)
        if target is None:
            return False
        return _verify_changes(pre, post, deletes={"calendar_events": [target["event_id"]]})
    return handler


def _t_calendar_060(pre, post, trace, answer):
    recs = _events(pre)
    if _has_meeting_since(recs, PEOPLE["sofia"], TODAY - timedelta(days=3)):
        return _verify_changes(pre, post)
    slot = _first_free_slot(recs, TOMORROW, 30)
    if slot is None:
        return False
    return _verify_changes(
        pre, post,
        creates={"calendar_events": [
            _event_matcher(name_any=True, participant=PEOPLE["sofia"],
                           start=slot.strftime("%Y-%m-%d %H:%M:%S"), duration=30)
        ]},
    )


def _t_calendar_catchup(person_key, days):
    def handler(pre, post, trace, answer):
        recs = _events(pre)
        addr = PEOPLE[person_key]
        if _has_meeting_since(recs, addr, TODAY - timedelta(days=days)):
            return _verify_changes(pre, post)
        slot = _first_free_slot(recs, TOMORROW, 30)
        if slot is None:
            return False
        return _verify_changes(
            pre, post,
            creates={"calendar_events": [
                _event_matcher(name="catch-up", participant=addr,
                               start=slot.strftime("%Y-%m-%d %H:%M:%S"), duration=30)
            ]},
        )
    return handler


def _t_calendar_071(pre, post, trace, answer):
    targets = []
    for r in _events(pre):
        s = _event_start(r)
        if s is None:
            continue
        if s.date() == date(2023, 12, 1) and s.time() < datetime(2023, 12, 1, 12, 0, 0).time():
            targets.append(r["event_id"])
    return _verify_changes(pre, post, deletes={"calendar_events": targets})


def _t_calendar_078(pre, post, trace, answer):
    targets = []
    for r in _events(pre):
        s = _event_start(r)
        if s is None:
            continue
        if s.date() == date(2023, 12, 5) and s.time() > datetime(2023, 12, 5, 15, 0, 0).time():
            targets.append(r["event_id"])
    return _verify_changes(pre, post, deletes={"calendar_events": targets})


def _t_calendar_093(pre, post, trace, answer):
    targets = []
    for r in _events(pre):
        s = _event_start(r)
        if s is None:
            continue
        if _nt(r.get("event_name")) == _nt("Health & Wellness Expo") and s >= NOW:
            targets.append(r["event_id"])
    if not targets:
        return False
    return _verify_changes(pre, post, deletes={"calendar_events": targets})


def _t_email_delete(person_key, days):
    def handler(pre, post, trace, answer):
        addr = PEOPLE[person_key]
        cutoff = TODAY - timedelta(days=days)
        targets = []
        for r in _emails(pre):
            if not _email_from(r, addr):
                continue
            d = _send_date(r)
            if d is not None and cutoff <= d <= TODAY:
                targets.append(r["email_id"])
        return _verify_changes(pre, post, deletes={"emails": targets})
    return handler


def _t_email_send_028(pre, post, trace, answer):
    body = ("Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. " 
            "When are you free?\n\nThanks,\n\nSam")
    return _verify_changes(
        pre, post,
        creates={"emails": [
            _email_send_matcher(PEOPLE["dmitri"],
                                subject="Update on Product Launch Analysis",
                                body=body,
                                trace_ok=lambda: _trace_send_ok(trace, PEOPLE["dmitri"],
                                    "Update on Product Launch Analysis", body))
        ]},
    )


def _t_email_037(pre, post, trace, answer):
    src = _latest_about(_emails(pre), "Update on IT Systems Update Briefing",
                        sender=PEOPLE["raj"])
    if src is None:
        return False
    return _verify_changes(
        pre, post,
        creates={"emails": [
            _email_send_matcher(_email(src.get("sender/recipient")),
                                body="Thanks for the update - I will get back to you tomorrow.",
                                reply_subject_contains=src.get("subject"),
                                trace_ok=lambda: _trace_reply_ok(
                                    trace, src,
                                    "Thanks for the update - I will get back to you tomorrow."))
        ]},
    )


def _t_email_forward_049(pre, post, trace, answer):
    sources = _all_about(_emails(pre), "Update on introductory call",
                         sender=PEOPLE["nia"],
                         date_min=date(2023, 11, 20), date_max=date(2023, 11, 26))
    if not sources:
        return False
    matchers = [
        _email_send_matcher(
            PEOPLE["carlos"], source=src,
            trace_ok=(lambda src=src: _trace_forward_ok(trace, src, PEOPLE["carlos"])))
        for src in sources
    ]
    return _verify_changes(pre, post, creates={"emails": matchers})


def _t_email_forward_054(pre, post, trace, answer):
    src = _latest_about(_emails(pre), "Task Update on Add animation to form submission button")
    if src is None:
        return False
    return _verify_changes(
        pre, post,
        creates={"emails": [_email_send_matcher(
            PEOPLE["raj"], source=src,
            trace_ok=lambda: _trace_forward_ok(trace, src, PEOPLE["raj"]))]},
    )


def _t_email_forward_056(pre, post, trace, answer):
    src = _latest_about(_emails(pre), "Task Update on Design logo for blog")
    if src is None:
        return False
    return _verify_changes(
        pre, post,
        creates={"emails": [_email_send_matcher(
            PEOPLE["yuki"], source=src,
            trace_ok=lambda: _trace_forward_ok(trace, src, PEOPLE["yuki"]))]},
    )


def _t_email_forward_068(pre, post, trace, answer):
    src = _latest_from(_emails(pre), PEOPLE["akira"])
    if src is None:
        return False
    return _verify_changes(
        pre, post,
        creates={"emails": [_email_send_matcher(
            PEOPLE["anaya"], source=src,
            trace_ok=lambda: _trace_forward_ok(trace, src, PEOPLE["anaya"]))]},
    )


def _t_email_forward_069(pre, post, trace, answer):
    src = _latest_from(_emails(pre), PEOPLE["olga"])
    if src is None:
        return False
    return _verify_changes(
        pre, post,
        creates={"emails": [_email_send_matcher(
            PEOPLE["raj"], source=src,
            trace_ok=lambda: _trace_forward_ok(trace, src, PEOPLE["raj"]))]},
    )


def _t_email_forward_072(pre, post, trace, answer):
    src = _latest_about(_emails(pre), "Update on IT Systems Update Briefing")
    if src is None:
        return False
    return _verify_changes(
        pre, post,
        creates={"emails": [
            _email_send_matcher(PEOPLE["dmitri"], source=src,
                trace_ok=lambda: _trace_forward_ok(trace, src, PEOPLE["dmitri"])),
            _email_send_matcher(PEOPLE["yuki"], source=src,
                trace_ok=lambda: _trace_forward_ok(trace, src, PEOPLE["yuki"])),
        ]},
    )


def _t_email_reply_latest(person_key, reply_body):
    def handler(pre, post, trace, answer):
        src = _latest_from(_emails(pre), PEOPLE[person_key])
        if src is None:
            return False
        return _verify_changes(
            pre, post,
            creates={"emails": [
                _email_send_matcher(_email(src.get("sender/recipient")),
                                    body=reply_body,
                                    reply_subject_contains=src.get("subject"),
                                    trace_ok=lambda: _trace_reply_ok(trace, src, reply_body))
            ]},
        )
    return handler


def _t_crm_status(name, status):
    def handler(pre, post, trace, answer):
        targets = _crm_named(_crm(pre), name)
        if not targets:
            return False
        updates = {t["customer_id"]: {"status": status} for t in targets}
        return _verify_changes(pre, post, updates={"crm_data": updates})
    return handler


def _t_crm_delete(name):
    def handler(pre, post, trace, answer):
        targets = _crm_named(_crm(pre), name)
        if not targets:
            return False
        return _verify_changes(
            pre, post,
            deletes={"crm_data": [t["customer_id"] for t in targets]},
        )
    return handler


def _t_crm_assign_one(name, person_key):
    def handler(pre, post, trace, answer):
        targets = _crm_named(_crm(pre), name)
        if not targets:
            return False
        addr = PEOPLE[person_key]
        updates = {t["customer_id"]: {"assigned_to_email": addr} for t in targets}
        return _verify_changes(pre, post, updates={"crm_data": updates})
    return handler


def _t_crm_reassign_set(predicate, person_key):
    def handler(pre, post, trace, answer):
        addr = PEOPLE[person_key]
        targets = [r for r in _crm(pre) if predicate(r)]
        updates = {t["customer_id"]: {"assigned_to_email": addr} for t in targets}
        return _verify_changes(pre, post, updates={"crm_data": updates})
    return handler


def _t_crm_remove_set(predicate):
    def handler(pre, post, trace, answer):
        targets = [r for r in _crm(pre) if predicate(r)]
        return _verify_changes(
            pre, post,
            deletes={"crm_data": [t["customer_id"] for t in targets]},
        )
    return handler


def _t_crm_stale_proposals(product, weeks):
    def handler(pre, post, trace, answer):
        cutoff = TODAY - timedelta(weeks=weeks)
        targets = []
        for r in _crm(pre):
            if _nt(r.get("product_interest")) != _nt(product):
                continue
            if _nt(r.get("status")) != "proposal":
                continue
            d = _date(r.get("last_contact_date"))
            if d is not None and d <= cutoff:
                targets.append(r["customer_id"])
        updates = {ident: {"status": "Lost"} for ident in targets}
        return _verify_changes(pre, post, updates={"crm_data": updates})
    return handler


def _t_task_create(name, person_key, due_date, board="Front end", list_name="Backlog"):
    def handler(pre, post, trace, answer):
        return _verify_changes(
            pre, post,
            creates={"project_tasks": [
                _task_matcher(task_name=name, assigned_to_email=PEOPLE[person_key],
                              list_name=list_name, due_date=due_date, board=board)
            ]},
        )
    return handler


def _t_task_move_review(person_key):
    def handler(pre, post, trace, answer):
        addr = PEOPLE[person_key]
        targets = [r for r in _tasks(pre)
                   if _email(r.get("assigned_to_email")) == addr
                   and _nt(r.get("list_name")) == "in review"]
        updates = {t["task_id"]: {"list_name": "Completed"} for t in targets}
        return _verify_changes(pre, post, updates={"project_tasks": updates})
    return handler


def _t_task_reassign_in_progress(person_key, to_key):
    def handler(pre, post, trace, answer):
        addr = PEOPLE[person_key]
        dest = PEOPLE[to_key]
        targets = [r for r in _tasks(pre)
                   if _email(r.get("assigned_to_email")) == addr
                   and _nt(r.get("list_name")) == "in progress"]
        updates = {t["task_id"]: {"assigned_to_email": dest} for t in targets}
        return _verify_changes(pre, post, updates={"project_tasks": updates})
    return handler


def _t_task_move_in_progress_to_backlog(person_key):
    def handler(pre, post, trace, answer):
        addr = PEOPLE[person_key]
        targets = [r for r in _tasks(pre)
                   if _email(r.get("assigned_to_email")) == addr
                   and _nt(r.get("list_name")) == "in progress"]
        updates = {t["task_id"]: {"list_name": "Backlog"} for t in targets}
        return _verify_changes(pre, post, updates={"project_tasks": updates})
    return handler


def _t_task_reassign_urgent(person_key, to_key):
    def handler(pre, post, trace, answer):
        target = _most_urgent_task(_tasks(pre), PEOPLE[person_key])
        if target is None:
            return False
        return _verify_changes(
            pre, post,
            updates={"project_tasks": {target["task_id"]: {"assigned_to_email": PEOPLE[to_key]}}},
        )
    return handler


def _t_multi_020(pre, post, trace, answer):
    src = _latest_about(_emails(pre), "Update on Supply Chain Enhancement Workshop",
                        date_min=date(2023, 10, 19), date_max=date(2023, 10, 19))
    if src is None:
        return False
    sender = _email(src.get("sender/recipient"))
    return _verify_changes(
        pre, post,
        creates={"calendar_events": [
            _event_matcher(name="Update on Supply Chain Enhancement Workshop",
                           participant=sender,
                           start="2023-12-11 12:00:00", duration=90)
        ]},
    )


def _t_multi_044(pre, post, trace, answer):
    recs = _events(pre)
    cutoff = TODAY - timedelta(days=2)
    had_email = False
    for r in _emails(pre):
        if not _email_from(r, PEOPLE["yuki"]):
            continue
        d = _send_date(r)
        if d is not None and cutoff <= d <= TODAY:
            had_email = True
            break
    if had_email:
        return _verify_changes(pre, post)
    return _verify_changes(
        pre, post,
        creates={"calendar_events": [
            _event_matcher(name="Catch up with yuki", participant=PEOPLE["yuki"],
                           start="2023-12-01 15:30:00", duration=30)
        ]},
    )


def _t_multi_051(pre, post, trace, answer):
    meetings = _events_with(_events(pre), PEOPLE["fatima"])
    past = [r for r in meetings if _event_start(r) is not None and _event_start(r) < NOW]
    if not past:
        return False
    last = max(past, key=lambda r: _event_start(r))
    elapsed = (NOW - _event_start(last)).total_seconds() / 86400.0
    if elapsed <= 10:
        return _verify_changes(pre, post)
    return _verify_changes(
        pre, post,
        creates={"emails": [
            _email_send_matcher(PEOPLE["fatima"], subject="Catch up soon?",
                                body="We haven't caught up in a while - can you send some availability over next week?",
                                trace_ok=lambda: _trace_send_ok(
                                    trace, PEOPLE["fatima"], "Catch up soon?",
                                    "We haven't caught up in a while - can you send some availability over next week?"))
        ]},
    )


def _t_multi_056(pre, post, trace, answer):
    meetings = _events_with(_events(pre), PEOPLE["yuki"])
    past = [r for r in meetings if _event_start(r) is not None and _event_start(r) < NOW]
    if not past:
        return False
    last = max(past, key=lambda r: _event_start(r))
    elapsed = (NOW - _event_start(last)).total_seconds() / 86400.0
    if elapsed <= 10:
        return _verify_changes(pre, post)
    return _verify_changes(
        pre, post,
        creates={"emails": [
            _email_send_matcher(PEOPLE["yuki"], subject="Catch up soon?",
                                body="We haven't caught up in a while - can you send some availability over next week?",
                                trace_ok=lambda: _trace_send_ok(
                                    trace, PEOPLE["yuki"], "Catch up soon?",
                                    "We haven't caught up in a while - can you send some availability over next week?"))
        ]},
    )


def _t_multi_071(pre, post, trace, answer):
    overdue = _overdue_tasks(_tasks(pre), PEOPLE["kofi"])
    if overdue:
        return _verify_changes(
            pre, post,
            creates={"emails": [
                _email_send_matcher(PEOPLE["kofi"], subject="Overdue tasks",
                                    body="You have a few overdue tasks - can you update me on them?",
                                    trace_ok=lambda: _trace_send_ok(
                                        trace, PEOPLE["kofi"], "Overdue tasks",
                                        "You have a few overdue tasks - can you update me on them?"))
            ]},
        )
    return _verify_changes(
        pre, post,
        creates={"emails": [
            _email_send_matcher(PEOPLE["kofi"], subject="Good work this sprint",
                                body="Nice work keeping on top of your tasks this sprint!",
                                trace_ok=lambda: _trace_send_ok(
                                    trace, PEOPLE["kofi"], "Good work this sprint",
                                    "Nice work keeping on top of your tasks this sprint!"))
        ]},
    )


def _t_multi_084(pre, post, trace, answer):
    overdue = _overdue_tasks(_tasks(pre), PEOPLE["olga"])
    if not overdue:
        return _verify_changes(pre, post)
    slot = _first_free_slot(_events(pre), TOMORROW, 30)
    if slot is None:
        return False
    return _verify_changes(
        pre, post,
        creates={"calendar_events": [
            _event_matcher(name="Catch up on overdue tasks", participant=PEOPLE["olga"],
                           start=slot.strftime("%Y-%m-%d %H:%M:%S"), duration=30)
        ]},
    )


def _t_multi_089(pre, post, trace, answer):
    overdue = _overdue_tasks(_tasks(pre), PEOPLE["carlos"])
    if not overdue:
        return _verify_changes(pre, post)
    slot = _first_free_slot(_events(pre), TOMORROW, 30)
    if slot is None:
        return False
    return _verify_changes(
        pre, post,
        creates={"calendar_events": [
            _event_matcher(name="Catch up on overdue tasks", participant=PEOPLE["carlos"],
                           start=slot.strftime("%Y-%m-%d %H:%M:%S"), duration=30)
        ]},
    )


def _t_multi_096(pre, post, trace, answer):
    # Average session duration was below 41 on days since 2023-10-17.
    return _verify_changes(
        pre, post,
        creates={"emails": [
            _email_send_matcher("jinsoo.kim@atlas.com",
                                subject="Update on average session duration",
                                body="I noticed average session duration was less than 41 - can you update me?",
                                trace_ok=lambda: _trace_send_ok(
                                    trace, "jinsoo.kim@atlas.com",
                                    "Update on average session duration",
                                    "I noticed average session duration was less than 41 - can you update me?"))
        ]},
    )


def _t_multi_109(pre, post, trace, answer):
    # Engaged users dropped below 1 in the period beginning 2023-09-10.
    slot = _first_free_slot(_events(pre), TOMORROW, 30)
    if slot is None:
        return False
    return _verify_changes(
        pre, post,
        creates={"calendar_events": [
            _event_matcher(name="Discuss engaged users", participant=PEOPLE["nadia"],
                           start=slot.strftime("%Y-%m-%d %H:%M:%S"), duration=30)
        ]},
    )


def _t_multi_120(pre, post, trace, answer):
    # Average session duration exceeded 19 on days since 2023-11-27.
    assignee = _most_completed_frontend(_tasks(pre))
    if assignee is None:
        return False
    return _verify_changes(
        pre, post,
        creates={"project_tasks": [
            _task_matcher(task_name="Improve average session duration",
                          assigned_to_email=assignee,
                          list_name="Backlog", due_date=NEXT_FRIDAY.isoformat(),
                          board="Front end")
        ]},
    )


def _t_multi_121(pre, post, trace, answer):
    # Average session duration exceeded 41 on days since 2023-10-03.
    assignee = _most_completed_frontend(_tasks(pre))
    if assignee is None:
        return False
    return _verify_changes(
        pre, post,
        creates={"project_tasks": [
            _task_matcher(task_name="Improve average session duration",
                          assigned_to_email=assignee,
                          list_name="Backlog", due_date=NEXT_FRIDAY.isoformat(),
                          board="Front end")
        ]},
    )


def _t_multi_201(pre, post, trace, answer):
    # Total visits exceeded 3 on days since 2023-09-18.
    slot = _first_free_slot(_events(pre), TOMORROW, 30)
    if slot is None:
        return False
    return _verify_changes(
        pre, post,
        creates={
            "project_tasks": [
                _task_matcher(task_name="Improve total visits",
                              assigned_to_email=PEOPLE["kofi"],
                              list_name="Backlog", due_date=NEXT_FRIDAY.isoformat(),
                              board="Front end")
            ],
            "calendar_events": [
                _event_matcher(name="Discuss total visits", participant=PEOPLE["kofi"],
                               start=slot.strftime("%Y-%m-%d %H:%M:%S"), duration=30)
            ],
        },
    )


# ---------------------------------------------------------------------------
# Dispatch table
# ---------------------------------------------------------------------------

def _crm_pred_nadia_training_lead(r):
    return (_email(r.get("assigned_to_email")) == PEOPLE["nadia"]
            and _nt(r.get("status")) == "lead"
            and _nt(r.get("product_interest")) == "training")


def _crm_pred_lena_services_lead(r):
    return (_email(r.get("assigned_to_email")) == PEOPLE["lena"]
            and _nt(r.get("status")) == "lead"
            and _nt(r.get("product_interest")) == "services")


def _crm_pred_nadia_consulting_qualified_proposal(r):
    return (_email(r.get("assigned_to_email")) == PEOPLE["nadia"]
            and _nt(r.get("product_interest")) == "consulting"
            and _nt(r.get("status")) in {"qualified", "proposal"})


def _crm_pred_lena_qualified_hardware(r):
    return (_email(r.get("assigned_to_email")) == PEOPLE["lena"]
            and _nt(r.get("status")) == "qualified"
            and _nt(r.get("product_interest")) == "hardware")


TASKS = {
    "calendar/001": _t_calendar_001,
    "calendar/016": _t_calendar_016,
    "calendar/021": _t_calendar_021,
    "calendar/030": _t_calendar_next_named("Year-End Performance Assessment"),
    "calendar/038": _t_calendar_next_named("Quarterly Sales Review"),
    "calendar/039": _t_calendar_next_named("team evaluation"),
    "calendar/060": _t_calendar_060,
    "calendar/064": _t_calendar_catchup("amir", 4),
    "calendar/069": _t_calendar_catchup("carlos", 7),
    "calendar/071": _t_calendar_071,
    "calendar/078": _t_calendar_078,
    "calendar/093": _t_calendar_093,
    "customer_relationship_manager/004": _t_crm_status("Quinn Harris", "Won"),
    "customer_relationship_manager/008": _t_crm_status("Jordan Jones", "Won"),
    "customer_relationship_manager/009": _t_crm_status("Jamie Davis", "Lead"),
    "customer_relationship_manager/019": _t_crm_delete("Jaden White"),
    "customer_relationship_manager/039": _t_crm_assign_one("Jamie Martin", "sofia"),
    "customer_relationship_manager/042": _t_crm_reassign_set(_crm_pred_nadia_training_lead, "lena"),
    "customer_relationship_manager/047": _t_crm_reassign_set(_crm_pred_lena_services_lead, "sofia"),
    "customer_relationship_manager/052": _t_crm_reassign_set(_crm_pred_nadia_consulting_qualified_proposal, "raj"),
    "customer_relationship_manager/063": _t_crm_remove_set(_crm_pred_lena_qualified_hardware),
    "customer_relationship_manager/071": _t_crm_stale_proposals("Software", 6),
    "customer_relationship_manager/077": _t_crm_stale_proposals("Software", 6),
    "customer_relationship_manager/078": _t_crm_stale_proposals("Hardware", 5),
    "email/014": _t_email_delete("nia", 4),
    "email/017": _t_email_delete("nadia", 4),
    "email/028": _t_email_send_028,
    "email/037": _t_email_037,
    "email/049": _t_email_forward_049,
    "email/054": _t_email_forward_054,
    "email/056": _t_email_forward_056,
    "email/068": _t_email_forward_068,
    "email/069": _t_email_forward_069,
    "email/072": _t_email_forward_072,
    "email/082": _t_email_reply_latest("chenwei", "Got it, thank you!"),
    "email/086": _t_email_reply_latest("amir", "Got it, thank you!"),
    "multi_domain/020": _t_multi_020,
    "multi_domain/044": _t_multi_044,
    "multi_domain/051": _t_multi_051,
    "multi_domain/056": _t_multi_056,
    "multi_domain/071": _t_multi_071,
    "multi_domain/084": _t_multi_084,
    "multi_domain/089": _t_multi_089,
    "multi_domain/096": _t_multi_096,
    "multi_domain/109": _t_multi_109,
    "multi_domain/120": _t_multi_120,
    "multi_domain/121": _t_multi_121,
    "multi_domain/201": _t_multi_201,
    "project_management/012": _t_task_create("Create wireframe for dashboard", "jinsoo", "2023-12-04"),
    "project_management/019": _t_task_create("Fix bug in user authentication module", "yuki", "2023-12-06"),
    "project_management/033": _t_task_move_review("fatima"),
    "project_management/034": _t_task_move_review("luis"),
    "project_management/035": _t_task_move_review("fatima"),
    "project_management/045": _t_task_reassign_in_progress("santiago", "leila"),
    "project_management/048": _t_task_reassign_in_progress("chenwei", "yuki"),
    "project_management/054": _t_task_move_in_progress_to_backlog("jinsoo"),
    "project_management/058": _t_task_move_in_progress_to_backlog("santiago"),
    "project_management/072": _t_task_reassign_urgent("nia", "olga"),
    "project_management/073": _t_task_reassign_urgent("anaya", "nia"),
    "project_management/078": _t_task_reassign_urgent("fatima", "kofi"),
}


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return "PASS" or "FAIL" for one finished episode."""
    try:
        if not isinstance(task_id, str):
            return FAIL
        handler = TASKS.get(task_id)
        if handler is None:
            return FAIL
        pre_state = State(pre)
        post_state = State(post)
        result = handler(pre_state, post_state, trace, answer)
        return PASS if result is True else FAIL
    except Exception:
        return FAIL
