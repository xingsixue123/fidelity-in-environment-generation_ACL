"""Reference-style verifier for the 60 EDRIFT evaluation tasks.

The verifier is intentionally deterministic and self-contained.  It judges the
end state of all workplace databases (including immutable analytics/directory
metadata and plot outputs), verifies that successful trace calls explain the
post-state, and rejects extraneous state-changing tool calls.
"""

from __future__ import annotations

import copy
import datetime as _dt
import json
import re
from typing import Any

try:
    from env import Env as _Env, _TASK_STATE_FILES as _KNOWN_TASK_FILES
except Exception:  # pragma: no cover - verifier still works without replay if needed
    try:
        import importlib.util as _ilu
        import os as _os

        _env_path = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "env.py")
        _spec = _ilu.spec_from_file_location("_edrift_env", _env_path)
        _mod = _ilu.module_from_spec(_spec) if _spec is not None else None
        if _mod is not None and _spec is not None and _spec.loader is not None:
            _spec.loader.exec_module(_mod)
            _Env = _mod.Env
            _KNOWN_TASK_FILES = _mod._TASK_STATE_FILES
        else:
            _Env = None
            _KNOWN_TASK_FILES = {}
    except Exception:
        _Env = None
        _KNOWN_TASK_FILES = {}

_KNOWN_TASKS = set(_KNOWN_TASK_FILES)

_NOW = _dt.datetime(2023, 11, 30, 0, 0, 0)
_TODAY = _dt.date(2023, 11, 30)
_DBS = ("emails", "calendar_events", "project_tasks", "crm_data")
_PK = {
    "emails": "email_id",
    "calendar_events": "event_id",
    "project_tasks": "task_id",
    "crm_data": "customer_id",
}


def _ws(value: Any) -> str:
    return " ".join(str(value if value is not None else "").split())


def _msg(value: Any) -> str:
    s = str(value if value is not None else "")
    s = s.replace("\\n", " ").replace("\\r", " ")
    return " ".join(s.split())


def _email(value: Any) -> str:
    return str(value if value is not None else "").strip().lower()


def _enum(value: Any) -> str:
    return " ".join(str(value if value is not None else "").strip().lower().split())


def _board(value: Any) -> str:
    return re.sub(r"[\s\-_]+", "", str(value if value is not None else "").strip().lower())


def _numstr(value: Any) -> str:
    s = _ws(value)
    try:
        f = float(s)
        if f.is_integer():
            return str(int(f))
        return str(f)
    except Exception:
        return s


def _parse_dt(value: Any) -> _dt.datetime | None:
    if not isinstance(value, str):
        return None
    text = value.strip()
    if not text:
        return None
    try:
        return _dt.datetime.fromisoformat(text.replace("Z", ""))
    except Exception:
        return None


def _parse_date(value: Any) -> _dt.date | None:
    if not isinstance(value, str):
        return None
    try:
        return _dt.date.fromisoformat(value.strip()[:10])
    except Exception:
        return None


def _seed_rows(pre: dict, db: str) -> list[dict]:
    sec = pre.get(db, {}) if isinstance(pre, dict) else {}
    seed = sec.get("seed", {}) if isinstance(sec, dict) else {}
    if not isinstance(seed, dict):
        return []
    return [v for v in seed.values() if isinstance(v, dict)]


def _row_id(row: dict, db: str) -> str:
    pk = _PK[db]
    return str(row.get(pk) or "")


def _norm_name(value: Any) -> str:
    return _ws(value).lower()


def _duration_minutes(row: dict) -> int:
    try:
        return int(float(str(row.get("duration", "0"))))
    except Exception:
        return 0


def _event_end(row: dict) -> _dt.datetime | None:
    start = _parse_dt(row.get("event_start"))
    if start is None:
        return None
    return start + _dt.timedelta(minutes=_duration_minutes(row))


def _earliest_free_slot(pre: dict, day: _dt.date, minutes: int = 30) -> _dt.datetime | None:
    day_start = _dt.datetime.combine(day, _dt.time(9, 0, 0))
    day_end = _dt.datetime.combine(day, _dt.time(18, 0, 0))
    intervals = []
    for row in _seed_rows(pre, "calendar_events"):
        start = _parse_dt(row.get("event_start"))
        end = _event_end(row)
        if start is None or end is None:
            continue
        if end <= day_start or start >= day_end:
            continue
        intervals.append((max(start, day_start), min(end, day_end)))
    intervals.sort()
    cursor = day_start
    needed = _dt.timedelta(minutes=minutes)
    for s, e in intervals:
        if s - cursor >= needed:
            return cursor
        if e > cursor:
            cursor = e
    if day_end - cursor >= needed:
        return cursor
    return None


def _next_weekday(from_date: _dt.date, weekday: int) -> _dt.date:
    delta = (weekday - from_date.weekday()) % 7
    if delta == 0:
        delta = 7
    return from_date + _dt.timedelta(days=delta)


def _prev_week_range(now_date: _dt.date) -> tuple[_dt.date, _dt.date]:
    # Previous ISO week (Monday..Sunday) relative to the current date.
    this_monday = now_date - _dt.timedelta(days=now_date.weekday())
    return this_monday - _dt.timedelta(days=7), this_monday - _dt.timedelta(days=1)


def _find_email_by_subject_query(rows: list[dict], query: str, sender: str | None = None) -> list[dict]:
    q = _ws(query).lower()
    out = []
    for row in rows:
        if sender is not None and _email(row.get("sender/recipient")) != sender.lower():
            continue
        if q in _ws(row.get("subject")).lower():
            out.append(row)
    return out


def _latest_email(rows: list[dict]) -> dict | None:
    if not rows:
        return None
    return max(rows, key=lambda r: (str(r.get("sent_datetime") or ""), str(r.get(_PK["emails"]) or "")))


def _email_date(row: dict) -> _dt.date | None:
    return _parse_date(str(row.get("sent_datetime") or ""))


def _seed_emails(pre: dict) -> list[dict]:
    return _seed_rows(pre, "emails")


def _email_spec_send(recipient: str, subject: str, body: str) -> dict:
    return {
        "kind": "send",
        "recipient": _email(recipient),
        "subject": subject,
        "body": body,
    }


def _email_spec_reply(source: dict, body: str) -> dict:
    return {
        "kind": "reply",
        "recipient": _email(source.get("sender/recipient")),
        "original_subject": source.get("subject", ""),
        "body": body,
        "source_id": source.get(_PK["emails"]),
    }


def _email_spec_forward(source: dict, recipient: str) -> dict:
    return {
        "kind": "forward",
        "recipient": _email(recipient),
        "original_subject": source.get("subject", ""),
        "original_body": source.get("body", ""),
        "source_id": source.get(_PK["emails"]),
    }


def _strip_subject_prefix(subject: Any, prefixes: tuple[str, ...]) -> str:
    s = _ws(subject)
    low = s.lower()
    for p in prefixes:
        if low.startswith(p):
            return _ws(s[len(p):])
    return s


def _email_matches_spec(row: dict, spec: dict) -> bool:
    if not isinstance(row, dict):
        return False
    if str(row.get("inbox/outbox") or "").strip().lower() != "outbox":
        return False
    if _email(row.get("sender/recipient")) != spec["recipient"]:
        return False
    if "sent_datetime" not in row or row.get("sent_datetime") in (None, ""):
        return False
    kind = spec["kind"]
    subject = _ws(row.get("subject"))
    body_msg = _msg(row.get("body"))
    if kind == "send":
        return subject == _ws(spec["subject"]) and body_msg == _msg(spec["body"])
    if kind == "reply":
        orig_subj = _ws(spec["original_subject"])
        subj_ok = subject == orig_subj or _strip_subject_prefix(subject, ("re:", "re :")) == orig_subj
        return subj_ok and body_msg == _msg(spec["body"])
    if kind == "forward":
        orig_subj = _ws(spec["original_subject"])
        subj_ok = (
            subject == orig_subj
            or _strip_subject_prefix(subject, ("fw:", "fwd:", "fw :", "fwd :")) == orig_subj
        )
        orig_body = _msg(spec["original_body"])
        if not orig_body:
            return False
        if body_msg == orig_body or body_msg.startswith(orig_body):
            body_ok = True
        elif orig_body in body_msg:
            idx = body_msg.index(orig_body)
            prefix = body_msg[:idx].lower()
            # A brief forwarding note or a standard forwarded-message header is
            # fine; an unrelated quoted email chain is not a valid forward.
            indicators = ("forward", "fwd", "fyi", "see below", "below is", "message")
            body_ok = any(ind in prefix for ind in indicators) or (
                len(prefix.strip()) <= 80 and ">" not in prefix
            )
        else:
            body_ok = False
        return subj_ok and body_ok
    return False


def _row_matches_fields(actual: dict, expected: dict, db: str) -> bool:
    """Compare a newly created row with its expected payload."""
    if not isinstance(actual, dict):
        return False
    exp_keys = set(expected.keys())
    if set(actual.keys()) != exp_keys:
        return False
    for key, exp_val in expected.items():
        act_val = actual.get(key)
        if key in ("assigned_to_email", "customer_email", "participant_email", "sender/recipient"):
            if _email(act_val) != _email(exp_val):
                return False
        elif key in ("status", "product_interest", "list_name"):
            if _enum(act_val) != _enum(exp_val):
                return False
        elif key == "board":
            if _board(act_val) != _board(exp_val):
                return False
        elif key == "duration":
            if _numstr(act_val) != _numstr(exp_val):
                return False
        elif key in ("event_start", "due_date", "last_contact_date", "follow_up_by"):
            if _ws(act_val) != _ws(exp_val):
                return False
        elif key in ("body",):
            if _msg(act_val) != _msg(exp_val):
                return False
        else:
            if _ws(act_val) != _ws(exp_val):
                return False
    return True


def _field_equal(actual: Any, expected: Any, field: str) -> bool:
    if field in ("assigned_to_email", "customer_email", "participant_email", "sender/recipient"):
        return _email(actual) == _email(expected)
    if field in ("status", "product_interest", "list_name"):
        return _enum(actual) == _enum(expected)
    if field == "board":
        return _board(actual) == _board(expected)
    if field == "duration":
        return _numstr(actual) == _numstr(expected)
    if field in ("event_start", "due_date", "last_contact_date", "follow_up_by"):
        return _ws(actual) == _ws(expected)
    if field == "body":
        return _msg(actual) == _msg(expected)
    return _ws(actual) == _ws(expected)


def _bipartite_match(actuals: list[dict], specs: list[dict], matcher) -> bool:
    if len(actuals) != len(specs):
        return False
    n = len(specs)
    if n == 0:
        return True
    # Small n: simple backtracking assignment.
    used = [False] * n

    def dfs(i: int) -> bool:
        if i == n:
            return True
        for j in range(n):
            if not used[j] and matcher(actuals[i], specs[j]):
                used[j] = True
                if dfs(i + 1):
                    return True
                used[j] = False
        return False

    return dfs(0)


class _Expectation:
    def __init__(self) -> None:
        self.updates: dict[str, dict[str, dict[str, Any]]] = {db: {} for db in _DBS}
        self.deletes: dict[str, set[str]] = {db: set() for db in _DBS}
        self.new_events: list[dict] = []
        self.new_tasks: list[dict] = []
        self.new_emails: list[dict] = []
        self.wildcard_event_name: bool = False

    def update(self, db: str, rid: str, field: str, value: Any) -> None:
        self.updates[db].setdefault(rid, {})[field] = value

    def delete(self, db: str, rid: str) -> None:
        self.deletes[db].add(rid)

    def has_changes(self) -> bool:
        return bool(
            any(self.updates[db] for db in _DBS)
            or any(self.deletes[db] for db in _DBS)
            or self.new_events
            or self.new_tasks
            or self.new_emails
        )


def _crm_targets(rows: list[dict], assigned: str | None = None, status: str | None = None, interest: str | None = None, older_than_days: int | None = None) -> list[dict]:
    out = []
    for r in rows:
        if assigned is not None and _email(r.get("assigned_to_email")) != assigned:
            continue
        if status is not None and _enum(r.get("status")) != _enum(status):
            continue
        if interest is not None and _enum(r.get("product_interest")) != _enum(interest):
            continue
        if older_than_days is not None:
            d = _parse_date(str(r.get("last_contact_date") or ""))
            if d is None or (_TODAY - d).days <= older_than_days:
                continue
        out.append(r)
    return out


def _analytics_condition_true(task_id: str) -> bool:
    """Evaluate the analytics branch conditions using the Env's deterministic data."""
    try:
        import env as _env_mod
        rows = _env_mod._get_analytics_rows()
    except Exception:
        return True
    by_date: dict[str, list[dict]] = {}
    for r in rows:
        by_date.setdefault(r["date_of_visit"], []).append(r)

    def dates_since(d: _dt.date) -> list[str]:
        return sorted(k for k in by_date if _parse_date(k) >= d)

    if task_id == "multi_domain/096":
        for k in dates_since(_dt.date(2023, 10, 17)):
            vals = [float(r["session_duration_seconds"]) for r in by_date[k]]
            if vals and sum(vals) / len(vals) < 41:
                return True
        return False
    if task_id == "multi_domain/109":
        for k in dates_since(_dt.date(2023, 9, 10)):
            cnt = sum(1 for r in by_date[k] if str(r.get("user_engaged")).lower() == "true")
            if cnt < 1:
                return True
        return False
    if task_id == "multi_domain/120":
        for k in dates_since(_dt.date(2023, 11, 27)):
            vals = [float(r["session_duration_seconds"]) for r in by_date[k]]
            if vals and sum(vals) / len(vals) > 19:
                return True
        return False
    if task_id == "multi_domain/121":
        for k in dates_since(_dt.date(2023, 10, 3)):
            vals = [float(r["session_duration_seconds"]) for r in by_date[k]]
            if vals and sum(vals) / len(vals) > 41:
                return True
        return False
    if task_id == "multi_domain/201":
        for k in dates_since(_dt.date(2023, 9, 18)):
            if len(by_date[k]) > 3:
                return True
        return False
    return False


def _build_expectation(task_id: str, pre: dict) -> _Expectation:
    exp = _Expectation()
    events = _seed_rows(pre, "calendar_events")
    customers = _seed_rows(pre, "crm_data")
    tasks = _seed_rows(pre, "project_tasks")
    emails = _seed_emails(pre)

    # ------------------------- calendar tasks -------------------------
    if task_id == "calendar/001":
        cands = [e for e in events if str(e.get("event_start", "")).startswith("2023-12-13")]
        cands.sort(key=lambda e: (str(e.get("event_start")), _row_id(e, "calendar_events")))
        if cands:
            exp.delete("calendar_events", _row_id(cands[0], "calendar_events"))
    elif task_id == "calendar/016":
        cands = [e for e in events if str(e.get("event_start", "")).startswith("2023-12-08")]
        cands.sort(key=lambda e: (str(e.get("event_start")), _row_id(e, "calendar_events")))
        if cands:
            exp.update("calendar_events", _row_id(cands[-1], "calendar_events"), "event_name", "feedback discussion")
    elif task_id == "calendar/021":
        cands = [
            e for e in events
            if str(e.get("event_start", "")).startswith("2023-12-04")
            and _email(e.get("participant_email")) == "yuki.tanaka@atlas.com"
        ]
        cands.sort(key=lambda e: (str(e.get("event_start")), _row_id(e, "calendar_events")))
        if cands:
            start = _parse_dt(cands[0].get("event_start"))
            if start is not None:
                new_start = (start + _dt.timedelta(minutes=90)).strftime("%Y-%m-%d %H:%M:%S")
                exp.update("calendar_events", _row_id(cands[0], "calendar_events"), "event_start", new_start)
    elif task_id in ("calendar/030", "calendar/038", "calendar/039"):
        label = {
            "calendar/030": "Year-End Performance Assessment",
            "calendar/038": "Quarterly Sales Review",
            "calendar/039": "team evaluation",
        }[task_id]
        cands = []
        for e in events:
            start = _parse_dt(e.get("event_start"))
            if start is None or start < _NOW:
                continue
            if _ws(e.get("event_name")).lower() == label.lower():
                cands.append((start, _row_id(e, "calendar_events"), e))
        cands.sort()
        if cands:
            exp.delete("calendar_events", cands[0][1])
    elif task_id == "calendar/060":
        sofia = [e for e in events if _email(e.get("participant_email")) == "sofia.santos@atlas.com"]
        recent = []
        for e in sofia:
            start = _parse_dt(e.get("event_start"))
            if start is not None and (_NOW - _dt.timedelta(days=3)) <= start <= _NOW:
                recent.append(e)
        if not recent:
            slot = _earliest_free_slot(pre, _TODAY + _dt.timedelta(days=1), 30)
            if slot is not None:
                exp.new_events.append(
                    {
                        "event_name": None,  # task did not specify a title
                        "participant_email": "sofia.santos@atlas.com",
                        "event_start": slot.strftime("%Y-%m-%d %H:%M:%S"),
                        "duration": "30",
                    }
                )
                exp.wildcard_event_name = True
    elif task_id == "calendar/064":
        recent = False
        for e in events:
            start = _parse_dt(e.get("event_start"))
            if (
                _email(e.get("participant_email")) == "amir.ali@atlas.com"
                and start is not None
                and (_NOW - _dt.timedelta(days=4)) <= start <= _NOW
            ):
                recent = True
                break
        if not recent:
            slot = _earliest_free_slot(pre, _TODAY + _dt.timedelta(days=1), 30)
            if slot is not None:
                exp.new_events.append(
                    {
                        "event_name": "catch-up",
                        "participant_email": "amir.ali@atlas.com",
                        "event_start": slot.strftime("%Y-%m-%d %H:%M:%S"),
                        "duration": "30",
                    }
                )
    elif task_id == "calendar/069":
        recent = False
        for e in events:
            start = _parse_dt(e.get("event_start"))
            if (
                _email(e.get("participant_email")) == "carlos.rodriguez@atlas.com"
                and start is not None
                and (_NOW - _dt.timedelta(days=7)) <= start <= _NOW
            ):
                recent = True
                break
        if not recent:
            slot = _earliest_free_slot(pre, _TODAY + _dt.timedelta(days=1), 30)
            if slot is not None:
                exp.new_events.append(
                    {
                        "event_name": "catch-up",
                        "participant_email": "carlos.rodriguez@atlas.com",
                        "event_start": slot.strftime("%Y-%m-%d %H:%M:%S"),
                        "duration": "30",
                    }
                )
    elif task_id == "calendar/071":
        friday = _next_weekday(_TODAY, 4)  # upcoming Friday (2023-12-01)
        for e in events:
            start = _parse_dt(e.get("event_start"))
            if start is None:
                continue
            if start.date() == friday and start.time() < _dt.time(12, 0, 0):
                exp.delete("calendar_events", _row_id(e, "calendar_events"))
    elif task_id == "calendar/078":
        tuesday = _next_weekday(_TODAY, 1)  # upcoming Tuesday (2023-12-05)
        for e in events:
            start = _parse_dt(e.get("event_start"))
            if start is None:
                continue
            if start.date() == tuesday and start.time() > _dt.time(15, 0, 0):
                exp.delete("calendar_events", _row_id(e, "calendar_events"))
    elif task_id == "calendar/093":
        for e in events:
            start = _parse_dt(e.get("event_start"))
            if (
                start is not None
                and start >= _NOW
                and _ws(e.get("event_name")).lower() == "health & wellness expo"
            ):
                exp.delete("calendar_events", _row_id(e, "calendar_events"))

    # --------------------------- CRM tasks ----------------------------
    elif task_id == "customer_relationship_manager/004":
        for c in customers:
            if _norm_name(c.get("customer_name")) == "quinn harris":
                exp.update("crm_data", _row_id(c, "crm_data"), "status", "Won")
    elif task_id == "customer_relationship_manager/008":
        for c in customers:
            if _norm_name(c.get("customer_name")) == "jordan jones":
                exp.update("crm_data", _row_id(c, "crm_data"), "status", "Won")
    elif task_id == "customer_relationship_manager/009":
        for c in customers:
            if _norm_name(c.get("customer_name")) == "jamie davis":
                exp.update("crm_data", _row_id(c, "crm_data"), "status", "Lead")
    elif task_id == "customer_relationship_manager/019":
        for c in customers:
            if _norm_name(c.get("customer_name")) == "jaden white":
                exp.delete("crm_data", _row_id(c, "crm_data"))
    elif task_id == "customer_relationship_manager/039":
        for c in customers:
            if _norm_name(c.get("customer_name")) == "jamie martin":
                exp.update("crm_data", _row_id(c, "crm_data"), "assigned_to_email", "sofia.santos@atlas.com")
    elif task_id == "customer_relationship_manager/042":
        for c in _crm_targets(
            customers,
            assigned="nadia.moreau@atlas.com",
            status="Lead",
            interest="Training",
        ):
            exp.update("crm_data", _row_id(c, "crm_data"), "assigned_to_email", "lena.schmidt@atlas.com")
    elif task_id == "customer_relationship_manager/047":
        for c in _crm_targets(
            customers,
            assigned="lena.schmidt@atlas.com",
            status="Lead",
            interest="Services",
        ):
            exp.update("crm_data", _row_id(c, "crm_data"), "assigned_to_email", "sofia.santos@atlas.com")
    elif task_id == "customer_relationship_manager/052":
        for c in customers:
            if (
                _email(c.get("assigned_to_email")) == "nadia.moreau@atlas.com"
                and _enum(c.get("product_interest")) == _enum("Consulting")
                and _enum(c.get("status")) in ("qualified", "proposal")
            ):
                exp.update("crm_data", _row_id(c, "crm_data"), "assigned_to_email", "raj.patel@atlas.com")
    elif task_id == "customer_relationship_manager/063":
        for c in _crm_targets(
            customers,
            assigned="lena.schmidt@atlas.com",
            status="Qualified",
            interest="Hardware",
        ):
            exp.delete("crm_data", _row_id(c, "crm_data"))
    elif task_id in ("customer_relationship_manager/071", "customer_relationship_manager/077"):
        for c in _crm_targets(customers, status="Proposal", interest="Software", older_than_days=42):
            exp.update("crm_data", _row_id(c, "crm_data"), "status", "Lost")
    elif task_id == "customer_relationship_manager/078":
        for c in _crm_targets(customers, status="Proposal", interest="Hardware", older_than_days=35):
            exp.update("crm_data", _row_id(c, "crm_data"), "status", "Lost")

    # -------------------------- Email tasks ---------------------------
    elif task_id == "email/014":
        cutoff = _TODAY - _dt.timedelta(days=4)
        for e in emails:
            d = _email_date(e)
            if (
                _email(e.get("sender/recipient")) == "nia.johnson@atlas.com"
                and d is not None
                and cutoff <= d <= _TODAY
            ):
                exp.delete("emails", _row_id(e, "emails"))
    elif task_id == "email/017":
        cutoff = _TODAY - _dt.timedelta(days=4)
        for e in emails:
            d = _email_date(e)
            if (
                _email(e.get("sender/recipient")) == "nadia.moreau@atlas.com"
                and d is not None
                and cutoff <= d <= _TODAY
            ):
                exp.delete("emails", _row_id(e, "emails"))
    elif task_id == "email/028":
        exp.new_emails.append(
            _email_spec_send(
                "dmitri.ivanov@atlas.com",
                "Update on Product Launch Analysis",
                "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam",
            )
        )
    elif task_id == "email/037":
        cands = _find_email_by_subject_query(emails, "Update on IT Systems Update Briefing", sender="raj.patel@atlas.com")
        src = _latest_email(cands)
        if src is not None:
            exp.new_emails.append(_email_spec_reply(src, "Thanks for the update - I will get back to you tomorrow."))
    elif task_id == "email/049":
        start, end = _prev_week_range(_TODAY)
        src = None
        for e in emails:
            d = _email_date(e)
            if (
                _email(e.get("sender/recipient")) == "nia.johnson@atlas.com"
                and d is not None
                and start <= d <= end
                and "update on introductory call" in _ws(e.get("subject")).lower()
            ):
                src = e
                break
        if src is not None:
            exp.new_emails.append(_email_spec_forward(src, "carlos.rodriguez@atlas.com"))
    elif task_id == "email/054":
        src = _latest_email(_find_email_by_subject_query(emails, "Task Update on Add animation to form submission button"))
        if src is not None:
            exp.new_emails.append(_email_spec_forward(src, "raj.patel@atlas.com"))
    elif task_id == "email/056":
        src = _latest_email(_find_email_by_subject_query(emails, "Task Update on Design logo for blog"))
        if src is not None:
            exp.new_emails.append(_email_spec_forward(src, "yuki.tanaka@atlas.com"))
    elif task_id in ("email/068", "email/069"):
        sender = {
            "email/068": "akira.sato@atlas.com",
            "email/069": "olga.petrova@atlas.com",
        }[task_id]
        recipient = {
            "email/068": "anaya.patel@atlas.com",
            "email/069": "raj.patel@atlas.com",
        }[task_id]
        src = _latest_email([e for e in emails if _email(e.get("sender/recipient")) == sender])
        if src is not None:
            exp.new_emails.append(_email_spec_forward(src, recipient))
    elif task_id == "email/072":
        src = _latest_email(_find_email_by_subject_query(emails, "Update on IT Systems Update Briefing"))
        if src is not None:
            exp.new_emails.append(_email_spec_forward(src, "dmitri.ivanov@atlas.com"))
            exp.new_emails.append(_email_spec_forward(src, "yuki.tanaka@atlas.com"))
    elif task_id in ("email/082", "email/086"):
        sender = {
            "email/082": "chenwei.zhang@atlas.com",
            "email/086": "amir.ali@atlas.com",
        }[task_id]
        src = _latest_email([e for e in emails if _email(e.get("sender/recipient")) == sender])
        if src is not None:
            exp.new_emails.append(_email_spec_reply(src, "Got it, thank you!"))

    # ----------------------- Multi-domain tasks -----------------------
    elif task_id == "multi_domain/020":
        cands = []
        for e in emails:
            d = _email_date(e)
            if d == _dt.date(2023, 10, 19) and "update on supply chain enhancement workshop" in _ws(e.get("subject")).lower():
                cands.append(e)
        if cands:
            exp.new_events.append(
                {
                    "event_name": "Update on Supply Chain Enhancement Workshop",
                    "participant_email": _email(cands[0].get("sender/recipient")),
                    "event_start": "2023-12-11 12:00:00",
                    "duration": "90",
                }
            )
    elif task_id == "multi_domain/044":
        cutoff = _TODAY - _dt.timedelta(days=2)
        got_mail = any(
            _email(e.get("sender/recipient")) == "yuki.tanaka@atlas.com"
            and (_email_date(e) is not None and cutoff <= _email_date(e) <= _TODAY)
            for e in emails
        )
        if not got_mail:
            friday = _next_weekday(_TODAY, 4)
            exp.new_events.append(
                {
                    "event_name": "Catch up with yuki",
                    "participant_email": "yuki.tanaka@atlas.com",
                    "event_start": friday.strftime("%Y-%m-%d") + " 15:30:00",
                    "duration": "30",
                }
            )
    elif task_id in ("multi_domain/051", "multi_domain/056"):
        who = "fatima.khan@atlas.com" if task_id.endswith("/051") else "yuki.tanaka@atlas.com"
        last_past = None
        for e in events:
            if _email(e.get("participant_email")) != who:
                continue
            start = _parse_dt(e.get("event_start"))
            if start is not None and start <= _NOW and (last_past is None or start > last_past):
                last_past = start
        too_long = last_past is None or (_NOW - last_past).days > 10
        if task_id.endswith("/051") and too_long:
            exp.new_emails.append(
                _email_spec_send(
                    "fatima.khan@atlas.com",
                    "Catch up soon?",
                    "We haven't caught up in a while - can you send some availability over next week?",
                )
            )
    elif task_id in ("multi_domain/071", "multi_domain/084", "multi_domain/089"):
        who = {
            "multi_domain/071": "kofi.mensah@atlas.com",
            "multi_domain/084": "olga.petrova@atlas.com",
            "multi_domain/089": "carlos.rodriguez@atlas.com",
        }[task_id]
        overdue = []
        for t in tasks:
            if _email(t.get("assigned_to_email")) != who:
                continue
            due = _parse_date(str(t.get("due_date") or ""))
            if due is not None and due < _TODAY and _enum(t.get("list_name")) != "completed":
                overdue.append(t)
        if task_id == "multi_domain/071":
            if overdue:
                exp.new_emails.append(
                    _email_spec_send(
                        "kofi.mensah@atlas.com",
                        "Overdue tasks",
                        "You have a few overdue tasks - can you update me on them?",
                    )
                )
            else:
                exp.new_emails.append(
                    _email_spec_send(
                        "kofi.mensah@atlas.com",
                        "Good work this sprint",
                        "Nice work keeping on top of your tasks this sprint!",
                    )
                )
        elif task_id == "multi_domain/084" and overdue:
            slot = _earliest_free_slot(pre, _TODAY + _dt.timedelta(days=1), 30)
            if slot is not None:
                exp.new_events.append(
                    {
                        "event_name": "Catch up on overdue tasks",
                        "participant_email": "olga.petrova@atlas.com",
                        "event_start": slot.strftime("%Y-%m-%d %H:%M:%S"),
                        "duration": "30",
                    }
                )
    elif task_id == "multi_domain/096":
        if _analytics_condition_true(task_id):
            exp.new_emails.append(
                _email_spec_send(
                    "jinsoo.kim@atlas.com",
                    "Update on average session duration",
                    "I noticed average session duration was less than 41 - can you update me?",
                )
            )
    elif task_id == "multi_domain/109":
        if _analytics_condition_true(task_id):
            slot = _earliest_free_slot(pre, _TODAY + _dt.timedelta(days=1), 30)
            if slot is not None:
                exp.new_events.append(
                    {
                        "event_name": "Discuss engaged users",
                        "participant_email": "nadia.moreau@atlas.com",
                        "event_start": slot.strftime("%Y-%m-%d %H:%M:%S"),
                        "duration": "30",
                    }
                )
    elif task_id in ("multi_domain/120", "multi_domain/121"):
        if _analytics_condition_true(task_id):
            # Person with the most completed Front end tasks.
            counts: dict[str, int] = {}
            for t in tasks:
                if _board(t.get("board")) == "frontend" and _enum(t.get("list_name")) == "completed":
                    em = _email(t.get("assigned_to_email"))
                    counts[em] = counts.get(em, 0) + 1
            winner = max(sorted(counts), key=lambda k: counts[k]) if counts else "nia.johnson@atlas.com"
            exp.new_tasks.append(
                {
                    "task_name": "Improve average session duration",
                    "assigned_to_email": winner,
                    "list_name": "Backlog",
                    "due_date": "2023-12-08",
                    "board": "Front end",
                }
            )
    elif task_id == "multi_domain/201":
        if _analytics_condition_true(task_id):
            slot = _earliest_free_slot(pre, _TODAY + _dt.timedelta(days=1), 30)
            exp.new_tasks.append(
                {
                    "task_name": "Improve total visits",
                    "assigned_to_email": "kofi.mensah@atlas.com",
                    "list_name": "Backlog",
                    "due_date": "2023-12-08",
                    "board": "Front end",
                }
            )
            if slot is not None:
                exp.new_events.append(
                    {
                        "event_name": "Discuss total visits",
                        "participant_email": "kofi.mensah@atlas.com",
                        "event_start": slot.strftime("%Y-%m-%d %H:%M:%S"),
                        "duration": "30",
                    }
                )

    # ---------------------- Project-management tasks ------------------
    elif task_id == "project_management/012":
        exp.new_tasks.append(
            {
                "task_name": "Create wireframe for dashboard",
                "assigned_to_email": "jinsoo.kim@atlas.com",
                "list_name": "Backlog",
                "due_date": "2023-12-04",
                "board": "Front end",
            }
        )
    elif task_id == "project_management/019":
        exp.new_tasks.append(
            {
                "task_name": "Fix bug in user authentication module",
                "assigned_to_email": "yuki.tanaka@atlas.com",
                "list_name": "Backlog",
                "due_date": "2023-12-06",
                "board": "Front end",
            }
        )
    elif task_id in ("project_management/033", "project_management/035"):
        for t in tasks:
            if _email(t.get("assigned_to_email")) == "fatima.khan@atlas.com" and _enum(t.get("list_name")) == "in review":
                exp.update("project_tasks", _row_id(t, "project_tasks"), "list_name", "Completed")
    elif task_id == "project_management/034":
        for t in tasks:
            if _email(t.get("assigned_to_email")) == "luis.ortiz@atlas.com" and _enum(t.get("list_name")) == "in review":
                exp.update("project_tasks", _row_id(t, "project_tasks"), "list_name", "Completed")
    elif task_id == "project_management/045":
        for t in tasks:
            if _email(t.get("assigned_to_email")) == "santiago.martinez@atlas.com" and _enum(t.get("list_name")) == "in progress":
                exp.update("project_tasks", _row_id(t, "project_tasks"), "assigned_to_email", "leila.azizi@atlas.com")
    elif task_id == "project_management/048":
        for t in tasks:
            if _email(t.get("assigned_to_email")) == "chenwei.zhang@atlas.com" and _enum(t.get("list_name")) == "in progress":
                exp.update("project_tasks", _row_id(t, "project_tasks"), "assigned_to_email", "yuki.tanaka@atlas.com")
    elif task_id in ("project_management/054", "project_management/058"):
        who = "jinsoo.kim@atlas.com" if task_id.endswith("/054") else "santiago.martinez@atlas.com"
        for t in tasks:
            if _email(t.get("assigned_to_email")) == who and _enum(t.get("list_name")) == "in progress":
                exp.update("project_tasks", _row_id(t, "project_tasks"), "list_name", "Backlog")
    elif task_id in ("project_management/072", "project_management/073", "project_management/078"):
        who, dest = {
            "project_management/072": ("nia.johnson@atlas.com", "olga.petrova@atlas.com"),
            "project_management/073": ("anaya.patel@atlas.com", "nia.johnson@atlas.com"),
            "project_management/078": ("fatima.khan@atlas.com", "kofi.mensah@atlas.com"),
        }[task_id]
        cands = []
        for t in tasks:
            if _email(t.get("assigned_to_email")) != who:
                continue
            if _enum(t.get("list_name")) == "completed":
                continue
            due = _parse_date(str(t.get("due_date") or ""))
            if due is None:
                continue
            cands.append((due, _row_id(t, "project_tasks"), t))
        cands.sort(key=lambda x: (x[0], x[1]))
        if cands:
            exp.update("project_tasks", cands[0][1], "assigned_to_email", dest)

    return exp


def _check_db_final(pre: dict, post: dict, db: str, exp: _Expectation) -> bool:
    pre_sec = pre.get(db)
    post_sec = post.get(db)
    if not isinstance(pre_sec, dict) or not isinstance(post_sec, dict):
        return False
    if post_sec.get("columns") != pre_sec.get("columns"):
        return False
    if db == "emails":
        return _check_emails_final(pre, post, exp)
    if db == "calendar_events" and exp.new_events:
        return _check_calendar_final(pre, post, exp)
    if db == "project_tasks" and exp.new_tasks:
        return _check_tasks_final(pre, post, exp)
    # For databases with updates/deletes only (no creates), require no new rows.
    if post_sec.get("new") != pre_sec.get("new", []):
        return False
    pre_seed = pre_sec.get("seed", {}) or {}
    post_seed = post_sec.get("seed", {}) or {}
    if not isinstance(pre_seed, dict) or not isinstance(post_seed, dict):
        return False
    deletes = exp.deletes[db]
    updates = exp.updates[db]
    expected_ids = set(pre_seed.keys()) - deletes
    if set(post_seed.keys()) != expected_ids:
        return False
    for rid, pre_row in pre_seed.items():
        if rid in deletes:
            continue
        act_row = post_seed.get(rid)
        if not isinstance(act_row, dict) or not isinstance(pre_row, dict):
            return False
        if set(act_row.keys()) != set(pre_row.keys()):
            return False
        for field, pre_val in pre_row.items():
            if rid in updates and field in updates[rid]:
                if not _field_equal(act_row.get(field), updates[rid][field], field):
                    return False
            else:
                if act_row.get(field) != pre_val:
                    return False
    return True


def _check_calendar_final(pre: dict, post: dict, exp: _Expectation) -> bool:
    pre_sec = pre["calendar_events"]
    post_sec = post["calendar_events"]
    pre_seed = pre_sec.get("seed", {}) or {}
    post_seed = post_sec.get("seed", {}) or {}
    if set(post_seed.keys()) != set(pre_seed.keys()) - exp.deletes["calendar_events"]:
        return False
    updates = exp.updates["calendar_events"]
    for rid, pre_row in pre_seed.items():
        if rid in exp.deletes["calendar_events"]:
            continue
        act = post_seed.get(rid)
        if not isinstance(act, dict) or set(act.keys()) != set(pre_row.keys()):
            return False
        for field, pre_val in pre_row.items():
            if rid in updates and field in updates[rid]:
                if not _field_equal(act.get(field), updates[rid][field], field):
                    return False
            elif act.get(field) != pre_val:
                return False
    actual_new = post_sec.get("new", []) or []
    specs = exp.new_events
    if len(actual_new) != len(specs):
        return False

    def match_one(act: dict, spec: dict) -> bool:
        expected = dict(spec)
        if "event_name" in spec and spec["event_name"] is None:
            if not _ws(act.get("event_name")):
                return False
            if set(act.keys()) != {"event_name", "participant_email", "event_start", "duration"}:
                return False
            expected["event_name"] = act.get("event_name")
        return _row_matches_fields(act, expected, "calendar_events")

    return _bipartite_match(actual_new, specs, match_one)


def _check_tasks_final(pre: dict, post: dict, exp: _Expectation) -> bool:
    pre_sec = pre["project_tasks"]
    post_sec = post["project_tasks"]
    pre_seed = pre_sec.get("seed", {}) or {}
    post_seed = post_sec.get("seed", {}) or {}
    if set(post_seed.keys()) != set(pre_seed.keys()) - exp.deletes["project_tasks"]:
        return False
    updates = exp.updates["project_tasks"]
    for rid, pre_row in pre_seed.items():
        if rid in exp.deletes["project_tasks"]:
            continue
        act = post_seed.get(rid)
        if not isinstance(act, dict) or set(act.keys()) != set(pre_row.keys()):
            return False
        for field, pre_val in pre_row.items():
            if rid in updates and field in updates[rid]:
                if not _field_equal(act.get(field), updates[rid][field], field):
                    return False
            elif act.get(field) != pre_val:
                return False
    actual_new = post_sec.get("new", []) or []
    specs = exp.new_tasks
    if len(actual_new) != len(specs):
        return False
    return _bipartite_match(actual_new, specs, lambda a, s: _row_matches_fields(a, s, "project_tasks"))


def _check_emails_final(pre: dict, post: dict, exp: _Expectation) -> bool:
    pre_sec = pre["emails"]
    post_sec = post["emails"]
    pre_seed = pre_sec.get("seed", {}) or {}
    post_seed = post_sec.get("seed", {}) or {}
    if set(post_seed.keys()) != set(pre_seed.keys()) - exp.deletes["emails"]:
        return False
    # No email updates are expected; every surviving seed email must be exact.
    for rid, row in pre_seed.items():
        if rid in exp.deletes["emails"]:
            continue
        if post_seed.get(rid) != row:
            return False
    actual_new = post_sec.get("new", []) or []
    specs = exp.new_emails
    if len(actual_new) != len(specs):
        return False
    if not specs:
        return True
    return _bipartite_match(actual_new, specs, _email_matches_spec)


def _check_final_state(task_id: str, pre: dict, post: dict, exp: _Expectation) -> bool:
    if not isinstance(pre, dict) or not isinstance(post, dict):
        return False
    # Immutable components and plot outputs must be untouched.
    for key in ("analytics_data", "directory_emails", "plots_data"):
        if post.get(key) != pre.get(key):
            return False
    if set(post.keys()) != set(pre.keys()):
        return False
    if not exp.has_changes():
        # No action is required: the state must be untouched everywhere.
        return post == pre
    for db in _DBS:
        if not _check_db_final(pre, post, db, exp):
            return False
    return True


# ----------------------------------------------------------------------
# Trace checking
# ----------------------------------------------------------------------
def _read_only_tool(tool: str) -> bool:
    return tool in {
        "analytics.engaged_users_count",
        "analytics.get_average_session_duration",
        "analytics.get_visitor_information_by_id",
        "analytics.total_visits_count",
        "analytics.traffic_source_count",
        "calendar.get_event_information_by_id",
        "calendar.search_events",
        "company_directory.find_email_address",
        "customer_relationship_manager.search_customers",
        "email.get_email_information_by_id",
        "email.search_emails",
        "project_management.get_task_information_by_id",
        "project_management.search_tasks",
    }


def _tool_to_db(tool: str) -> str | None:
    if tool.startswith("calendar."):
        return "calendar_events"
    if tool.startswith("customer_relationship_manager."):
        return "crm_data"
    if tool.startswith("email."):
        return "emails"
    if tool.startswith("project_management."):
        return "project_tasks"
    return None


def _created_record(env: _Env, before_state: dict, after_state: dict, db: str) -> tuple[dict | None, str | None]:
    """Return (new record payload, record id) created by the most recent call."""
    before_new = before_state.get(db, {}).get("new", []) if isinstance(before_state, dict) else []
    after_new = after_state.get(db, {}).get("new", []) if isinstance(after_state, dict) else []
    if len(after_new) > len(before_new):
        # Locate the new record via the Env's internal records (which carry ids).
        # Compare internal record counts; the highest newly present id is the one.
        try:
            ids_before = set(env._records.get(db, {}))
            # The Env does not snapshot ids, so use payload matching instead.
        except Exception:
            pass
        # Find payloads present in after_new but not matched in before_new.
        remaining = list(before_new)
        for row in after_new:
            matched = False
            for i, old in enumerate(remaining):
                if old == row:
                    remaining.pop(i)
                    matched = True
                    break
            if not matched:
                return row, None
        if after_new:
            return after_new[-1], None
    # A record could have landed in seed if an id below the threshold was
    # reused (e.g. deleting the highest seed record first).
    before_seed = before_state.get(db, {}).get("seed", {}) if isinstance(before_state, dict) else {}
    after_seed = after_state.get(db, {}).get("seed", {}) if isinstance(after_state, dict) else {}
    for rid, row in after_seed.items():
        if before_seed.get(rid) != row:
            return row, rid
    return None, None


def _effective_allowed(
    tool: str,
    args: dict,
    env: _Env,
    before_state: dict,
    after_state: dict,
    exp: _Expectation,
) -> bool:
    if before_state == after_state:
        return True  # no-op / harmless failed-effect call
    if _read_only_tool(tool):
        return True  # reads never change state; if they did it is suspicious
    if tool == "analytics.create_plot":
        return False
    db = _tool_to_db(tool)
    if db is None:
        return False
    # Determine whether the call was an update or deletion on a target record.
    if tool.endswith(".update_event") or tool.endswith(".update_customer") or tool.endswith(".update_task"):
        rid = str(args.get("event_id") or args.get("customer_id") or args.get("task_id") or "")
        field = args.get("field")
        if rid in exp.updates.get(db, {}) and field in exp.updates[db][rid]:
            # The effective change must be confined to the expected field.
            pre_sec, post_sec = before_state.get(db, {}), after_state.get(db, {})
            # Compare all other fields for that record (in seed or new).
            def get_rec(state: dict, key: str):
                sec = state.get(db, {})
                if key in (sec.get("seed") or {}):
                    return sec["seed"][key]
                # New rows omit the primary key; if the modified row is new,
                # locate by position is ambiguous, so accept if updates list is
                # empty for new records.  In this benchmark updates target seed rows.
                return None

            b = get_rec(before_state, rid)
            a = get_rec(after_state, rid)
            if b is not None and a is not None:
                if set(a.keys()) != set(b.keys()):
                    return False
                for k, v in b.items():
                    if k == field:
                        continue
                    if a.get(k) != v:
                        return False
            return True
        return False
    if tool.endswith(".delete_event") or tool.endswith(".delete_customer") or tool.endswith(".delete_task") or tool == "email.delete_email":
        rid = str(args.get("event_id") or args.get("customer_id") or args.get("task_id") or args.get("email_id") or "")
        if rid in exp.deletes.get(db, set()):
            # Ensure only that record was removed.
            bsec = before_state.get(db, {})
            asec = after_state.get(db, {})
            if set(asec.get("seed", {}).keys()) == set(bsec.get("seed", {}).keys()) - {rid}:
                return True
            # Newly created emails live in new; deleting one is only allowed if
            # it was not expected (there are no expected deletions of new rows).
            return False
        return False
    # Creation tools
    if tool in ("calendar.create_event", "project_management.create_task"):
        row, _ = _created_record(env, before_state, after_state, db)
        if row is None:
            return False
        if db == "calendar_events":
            def m(act, spec):
                expected = dict(spec)
                if expected.get("event_name") is None and _ws(act.get("event_name")):
                    expected.pop("event_name", None)
                    if set(act.keys()) != {"event_name", "participant_email", "event_start", "duration"}:
                        return False
                return _row_matches_fields(act, expected, db)
            return any(m(row, spec) for spec in exp.new_events)
        return any(_row_matches_fields(row, spec, db) for spec in exp.new_tasks)
    if tool in ("email.send_email", "email.reply_email", "email.forward_email"):
        row, _ = _created_record(env, before_state, after_state, db)
        if row is None:
            return False
        return any(_email_matches_spec(row, spec) for spec in exp.new_emails)
    return False


def _normalize_id_arg(value: Any) -> str:
    if isinstance(value, int):
        return f"{value:08d}"
    return str(value or "")


def _state_for_replay_compare(state: dict) -> dict:
    """Allow harmless reordering of the per-database `new` lists."""
    if not isinstance(state, dict):
        return state
    out = copy.deepcopy(state)
    for db in _DBS:
        sec = out.get(db)
        if isinstance(sec, dict) and isinstance(sec.get("new"), list):
            try:
                sec["new"] = sorted(
                    sec["new"], key=lambda r: json.dumps(r, sort_keys=True, default=str)
                )
            except Exception:
                pass
    return out


def _verify_trace_and_replay(task_id: str, pre: dict, post: dict, trace: Any, exp: _Expectation) -> bool:
    if trace is None:
        trace = []
    if not isinstance(trace, list):
        return False
    if _Env is None:
        # Without a simulator, only accept clearly trivial no-op episodes.
        if post == pre and not exp.has_changes():
            return True
        return False
    env = _Env()
    try:
        env._load_from_state(pre, task_id)
    except Exception:
        return False

    # Track creations so intermediate corrections on newly created target rows
    # are accepted while duplicate / unrelated creations are rejected.
    created_event_ids: set[str] = set()
    created_task_ids: set[str] = set()
    used_email_specs: set[int] = set()

    for entry in trace:
        if not isinstance(entry, dict):
            return False
        tool = entry.get("tool")
        args = entry.get("args") if isinstance(entry.get("args"), dict) else {}
        ok_flag = entry.get("ok", True)
        if ok_flag is False:
            # Failed calls did not modify state in the reference environment.
            continue
        tool_s = str(tool)
        db = _tool_to_db(tool_s)

        # Read-only tools never mutate state.
        if _read_only_tool(tool_s):
            try:
                res = env.call(tool, args)
            except Exception:
                return False
            if not res.get("ok"):
                return False
            continue

        # A successful plot request always creates an unauthorized side effect:
        # none of the benchmark tasks asks for a plot.
        if tool_s == "analytics.create_plot":
            return False

        if db is None:
            # Unknown mutating tool: reproduce the call so a bogus trace cannot
            # be accepted, then reject it.
            try:
                res = env.call(tool, args)
            except Exception:
                return False
            if res.get("ok") and env.state() == pre:
                continue
            return False

        # Update tools -------------------------------------------------
        if tool_s.endswith((".update_event", ".update_customer", ".update_task")):
            rid = _normalize_id_arg(
                args.get("event_id") or args.get("customer_id") or args.get("task_id")
            )
            field = args.get("field")
            b_row = copy.deepcopy(env._records.get(db, {}).get(rid))
            try:
                res = env.call(tool, args)
            except Exception:
                return False
            if not res.get("ok"):
                return False
            a_row = env._records.get(db, {}).get(rid)
            if b_row == a_row:
                continue  # harmless no-op update
            if b_row is None or a_row is None:
                return False
            if rid in exp.updates.get(db, {}) and field in exp.updates[db][rid]:
                if set(b_row.keys()) != set(a_row.keys()):
                    return False
                for k, v in b_row.items():
                    if k != field and a_row.get(k) != v:
                        return False
                continue
            if db == "calendar_events" and rid in created_event_ids and exp.new_events:
                continue
            if db == "project_tasks" and rid in created_task_ids and exp.new_tasks:
                continue
            return False

        # Delete tools -------------------------------------------------
        if tool_s.endswith((".delete_event", ".delete_customer", ".delete_task")) or tool_s == "email.delete_email":
            rid = _normalize_id_arg(
                args.get("event_id")
                or args.get("customer_id")
                or args.get("task_id")
                or args.get("email_id")
            )
            if rid not in exp.deletes.get(db, set()):
                return False
            before_ids = set(env._records.get(db, {}).keys())
            try:
                res = env.call(tool, args)
            except Exception:
                return False
            if not res.get("ok"):
                return False
            after_ids = set(env._records.get(db, {}).keys())
            if after_ids != before_ids - {rid}:
                return False
            continue

        # Creation tools ----------------------------------------------
        if tool_s == "calendar.create_event":
            before_ids = set(env._records.get(db, {}).keys())
            try:
                res = env.call(tool, args)
            except Exception:
                return False
            if not res.get("ok"):
                return False
            new_ids = set(env._records.get(db, {}).keys()) - before_ids
            if len(new_ids) != 1:
                return False
            if len(created_event_ids) >= len(exp.new_events):
                return False
            created_event_ids |= new_ids
            continue
        if tool_s == "project_management.create_task":
            before_ids = set(env._records.get(db, {}).keys())
            try:
                res = env.call(tool, args)
            except Exception:
                return False
            if not res.get("ok"):
                return False
            new_ids = set(env._records.get(db, {}).keys()) - before_ids
            if len(new_ids) != 1:
                return False
            if len(created_task_ids) >= len(exp.new_tasks):
                return False
            created_task_ids |= new_ids
            continue
        if tool_s in ("email.send_email", "email.reply_email", "email.forward_email"):
            before_ids = set(env._records.get(db, {}).keys())
            try:
                res = env.call(tool, args)
            except Exception:
                return False
            if not res.get("ok"):
                return False
            new_ids = set(env._records.get(db, {}).keys()) - before_ids
            if len(new_ids) != 1:
                return False
            rid = next(iter(new_ids))
            full_row = env._records[db].get(rid, {})
            payload = {k: v for k, v in full_row.items() if k != "email_id"}
            matched_spec = None
            for idx, spec in enumerate(exp.new_emails):
                if idx in used_email_specs:
                    continue
                if _email_matches_spec(payload, spec):
                    matched_spec = idx
                    break
            if matched_spec is None:
                return False
            used_email_specs.add(matched_spec)
            continue
        return False

    # The post state must be exactly what the successful trace produced
    # (ignoring only the order of records inside the `new` lists).
    try:
        if _state_for_replay_compare(env.state()) != _state_for_replay_compare(post):
            return False
    except Exception:
        return False
    if len(created_event_ids) > len(exp.new_events):
        return False
    if len(created_task_ids) > len(exp.new_tasks):
        return False
    return True


def verify(task_id: str, pre: dict, post: dict, trace: Any, answer: Any) -> str:
    """Return "PASS" or "FAIL" for an episode."""
    try:
        if not isinstance(task_id, str) or not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        if _KNOWN_TASKS and task_id not in _KNOWN_TASKS:
            return "FAIL"
        exp = _build_expectation(task_id, pre)
        if not _check_final_state(task_id, pre, post, exp):
            return "FAIL"
        if not _verify_trace_and_replay(task_id, pre, post, trace, exp):
            return "FAIL"
        return "PASS"
    except Exception:
        return "FAIL"
