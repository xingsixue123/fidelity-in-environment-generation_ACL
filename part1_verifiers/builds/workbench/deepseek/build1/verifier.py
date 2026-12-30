"""Deterministic verifier for the simulated workplace tool-use environment.

Only the Python standard library is used.  The verifier never mutates its
arguments and never performs I/O at grading time.
"""

from __future__ import annotations

import ast
import datetime as _dt
import json
import re
from typing import Any, Callable, Iterable


# ---------------------------------------------------------------------------
# Constants describing the episode clock (as supplied to the agent).
# ---------------------------------------------------------------------------

NOW = _dt.datetime(2023, 11, 30, 0, 0, 0)
TODAY = NOW.date()

WEEKDAYS = {
    "monday": 0,
    "tuesday": 1,
    "wednesday": 2,
    "thursday": 3,
    "friday": 4,
    "saturday": 5,
    "sunday": 6,
}

MUTABLE_DOMAINS = ("calendar_events", "crm_data", "emails", "project_tasks")
ID_FIELDS = {
    "calendar_events": "event_id",
    "crm_data": "customer_id",
    "emails": "email_id",
    "project_tasks": "task_id",
}

# ---------------------------------------------------------------------------
# Small normalisation helpers.
# ---------------------------------------------------------------------------

def _text(value: Any) -> str:
    """Normalise free text for semantic comparison.

    Literal ``\\n`` sequences occur in the seeded email bodies, so they are
    turned into real newlines before whitespace is collapsed.
    """

    if value is None:
        return ""
    s = str(value)
    s = s.replace("\\r\\n", "\n").replace("\\n", "\n").replace("\\r", "\n")
    s = (s.replace("\u2018", "'").replace("\u2019", "'")
         .replace("\u201c", '"').replace("\u201d", '"')
         .replace("\u2013", "-").replace("\u2014", "-"))
    s = " ".join(s.split())
    return s.strip().lower()


_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+")


def _email(value: Any) -> str:
    if value is None:
        return ""
    s = str(value).strip().lower()
    match = _EMAIL_RE.search(s)
    return match.group(0) if match else s


def _id(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, int):
        return str(value).zfill(8)
    s = str(value).strip()
    # Numeric ids in this environment are zero padded to eight characters.
    if s.isdigit() and len(s) < 8:
        return s.zfill(8)
    return s


def _first_local(address: Any) -> str:
    addr = _email(address)
    if "@" in addr:
        addr = addr.split("@", 1)[0]
    return addr.split(".", 1)[0].strip()


def _as_float(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        m = re.search(r"-?\d+(?:\.\d+)?", value.replace(",", ""))
        if m:
            try:
                return float(m.group(0))
            except ValueError:
                return None
    return None


_STRICT_NUMBER_RE = re.compile(r"^[+-]?\d+(?:\.\d+)?$")


def _strict_float(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        text = value.strip().replace(",", "")
        if _STRICT_NUMBER_RE.match(text):
            try:
                return float(text)
            except ValueError:
                return None
    return None


def _parse_dt(value: Any) -> _dt.datetime | None:
    if isinstance(value, _dt.datetime):
        return value.replace(tzinfo=None)
    if isinstance(value, _dt.date):
        return _dt.datetime.combine(value, _dt.time())
    if value is None:
        return None
    s = str(value).strip()
    if not s:
        return None
    s = s.replace("T", " ").replace("Z", "")
    # Drop a trailing timezone, if present.
    if re.search(r"[+-]\d\d:?\d\d$", s):
        s = re.sub(r"[+-]\d\d:?\d\d$", "", s).strip()
    for fmt in (
        "%Y-%m-%d %H:%M:%S.%f",
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d %H:%M",
        "%Y-%m-%d",
        "%Y/%m/%d %H:%M:%S",
        "%Y/%m/%d",
    ):
        try:
            return _dt.datetime.strptime(s, fmt)
        except ValueError:
            pass
    try:
        return _dt.datetime.fromisoformat(s)
    except ValueError:
        return None


def _parse_date(value: Any) -> _dt.date | None:
    dt = _parse_dt(value)
    return dt.date() if dt is not None else None


def _duration(value: Any) -> float | None:
    return _as_float(value)


def _is_missing(value: Any) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


def _field_equal(domain: str, field: str, actual: Any, expected: Any) -> bool:
    """Compare one record field, tolerating representations the tools use."""

    if callable(expected):
        try:
            return bool(expected(actual))
        except Exception:
            return False

    if field in ("assigned_to_email", "participant_email", "customer_email",
                 "sender/recipient", "recipient", "recipient_email", "to"):
        return _email(actual) == _email(expected)

    if field in ("event_start", "sent_datetime", "sent_date"):
        a = _parse_dt(actual)
        e = _parse_dt(expected)
        return a is not None and e is not None and a == e

    if field in ("due_date", "last_contact_date", "follow_up_by"):
        a = _parse_date(actual)
        e = _parse_date(expected)
        return a is not None and e is not None and a == e

    if field in ("duration",):
        a = _duration(actual)
        e = _duration(expected)
        return a is not None and e is not None and abs(a - e) < 1e-6

    if field in ("event_id", "customer_id", "task_id", "email_id"):
        return _id(actual) == _id(expected)

    if field in ("status", "product_interest", "list_name", "board"):
        return _text(actual) == _text(expected)

    # Names, subjects and bodies are compared case/whitespace insensitively.
    if field in ("event_name", "task_name", "customer_name", "subject", "body",
                 "notes", "inbox/outbox"):
        return _text(actual) == _text(expected)

    if actual == expected:
        return True
    return _text(actual) == _text(expected)


# ---------------------------------------------------------------------------
# State normalisation.
# ---------------------------------------------------------------------------

def _clean_record(record: dict) -> dict:
    return {str(k): v for k, v in record.items()}


def _records_from_domain(domain_state: Any, id_field: str) -> dict[str, dict]:
    result: dict[str, dict] = {}
    if not isinstance(domain_state, dict):
        return result

    for bucket in ("seed", "new"):
        value = domain_state.get(bucket)
        if isinstance(value, dict):
            for key, rec in value.items():
                if isinstance(rec, dict):
                    rid = rec.get(id_field)
                    if _is_missing(rid):
                        rid = key
                    result[_id(rid)] = _clean_record(rec)
        elif isinstance(value, list):
            for index, rec in enumerate(value):
                if isinstance(rec, dict):
                    rid = rec.get(id_field)
                    if _is_missing(rid):
                        rid = "_added_%s_%d" % (bucket, index)
                    result[_id(rid)] = _clean_record(rec)
    return result


class Context:
    def __init__(self, pre: dict, post: dict, trace: Any, answer: Any):
        if not isinstance(pre, dict) or not isinstance(post, dict):
            raise ValueError("pre/post is not a mapping")

        self.raw_pre = pre
        self.raw_post = post
        self.trace = trace if isinstance(trace, list) else []
        self.answer = "" if answer is None else str(answer)
        self._diff_cache: dict[str, tuple[list[str], list[str], dict[str, dict]]] = {}
        self._person_email_cache: dict[str, str] = {}

        self.pre: dict[str, dict[str, dict]] = {}
        self.post: dict[str, dict[str, dict]] = {}
        self.columns: dict[str, list[str]] = {}

        for domain in MUTABLE_DOMAINS:
            id_field = ID_FIELDS[domain]
            pre_domain = pre.get(domain)
            post_domain = post.get(domain)
            if (not isinstance(pre_domain, dict) or not isinstance(post_domain, dict)
                    or not pre_domain or not post_domain):
                raise ValueError("state domain %s is malformed" % domain)
            self.pre[domain] = _records_from_domain(pre_domain, id_field)
            self.post[domain] = _records_from_domain(post_domain, id_field)

            cols = pre_domain.get("columns") if isinstance(pre_domain, dict) else None
            if isinstance(cols, list) and all(isinstance(c, str) for c in cols):
                self.columns[domain] = list(cols)
            else:
                keys: list[str] = []
                for rec in self.pre[domain].values():
                    for key in rec:
                        if key not in keys:
                            keys.append(key)
                self.columns[domain] = keys

    # -- people -------------------------------------------------------------

    def person_email(self, name: str) -> str:
        key = _text(name)
        if key in self._person_email_cache:
            return self._person_email_cache[key]

        # Collect all addresses that start with this first name.
        found: list[str] = []
        for domain in ("calendar_events", "emails", "crm_data", "project_tasks"):
            for rec in self.pre[domain].values():
                for field in ("participant_email", "assigned_to_email",
                              "sender/recipient"):
                    addr = _email(rec.get(field))
                    if _first_local(addr) == key and addr not in found:
                        found.append(addr)
        if found:
            # Prefer the conventional first.last@atlas.com form.
            for addr in found:
                if addr.endswith("@atlas.com") and "." in addr.split("@", 1)[0]:
                    self._person_email_cache[key] = addr
                    return addr
            self._person_email_cache[key] = found[0]
            return found[0]

        fallback = key + "@atlas.com"
        self._person_email_cache[key] = fallback
        return fallback

    # -- diffs --------------------------------------------------------------

    def diff(self, domain: str) -> tuple[list[str], list[str], dict[str, dict]]:
        if domain in self._diff_cache:
            return self._diff_cache[domain]

        pre = self.pre[domain]
        post = self.post[domain]
        removed = sorted(set(pre) - set(post))
        added = sorted(set(post) - set(pre))

        updated: dict[str, dict] = {}
        fields = self.columns.get(domain) or []
        for rid in set(pre) & set(post):
            a = pre[rid]
            b = post[rid]
            if fields:
                relevant = list(fields)
            else:
                relevant = list(dict.fromkeys(list(a) + list(b)))
            changed: dict[str, tuple[Any, Any]] = {}
            for field in relevant:
                av = a.get(field)
                bv = b.get(field)
                # Missing and explicit null are equivalent here.
                if av is None and bv is None:
                    continue
                if field in ("duration",):
                    an = _duration(av)
                    bn = _duration(bv)
                    if an is not None and bn is not None and abs(an - bn) < 1e-6:
                        continue
                if field in ("event_start", "sent_datetime"):
                    an = _parse_dt(av)
                    bn = _parse_dt(bv)
                    if an is not None and bn is not None and an == bn:
                        continue
                if field in ("due_date", "last_contact_date", "follow_up_by"):
                    an = _parse_date(av)
                    bn = _parse_date(bv)
                    if an is not None and bn is not None and an == bn:
                        continue
                if av == bv:
                    continue
                changed[field] = (av, bv)
            if changed:
                updated[rid] = changed

        result = (removed, added, updated)
        self._diff_cache[domain] = result
        return result


# ---------------------------------------------------------------------------
# Generic plan verification.
# ---------------------------------------------------------------------------

def _match_added_records(records: list[dict], matchers: list[Callable[[dict], bool]]) -> bool:
    if len(records) != len(matchers):
        return False
    if not records:
        return True

    used = [False] * len(matchers)

    def recurse(index: int) -> bool:
        if index == len(records):
            return True
        for j, matcher in enumerate(matchers):
            if used[j]:
                continue
            try:
                ok = bool(matcher(records[index]))
            except Exception:
                ok = False
            if ok:
                used[j] = True
                if recurse(index + 1):
                    return True
                used[j] = False
        return False

    return recurse(0)


def _verify_domain(ctx: Context, domain: str, spec: dict) -> bool:
    removed, added, updated = ctx.diff(domain)
    expected_removed = set(spec.get("removed", ()))
    expected_updated = spec.get("updated", {}) or {}
    expected_added = spec.get("added", []) or []

    if set(removed) != expected_removed:
        return False
    if set(updated) != set(expected_updated):
        return False

    for rid, field_expectations in expected_updated.items():
        actual_fields = updated.get(rid, {})
        if set(actual_fields) != set(field_expectations):
            return False
        for field, expected in field_expectations.items():
            _, actual_value = actual_fields[field]
            if not _field_equal(domain, field, actual_value, expected):
                return False

    added_records = [ctx.post[domain][rid] for rid in added]
    return _match_added_records(added_records, list(expected_added))


def verify_plan(ctx: Context, plan: dict[str, dict] | None) -> bool:
    plan = plan or {}
    for domain in MUTABLE_DOMAINS:
        spec = plan.get(domain, {}) or {}
        if not _verify_domain(ctx, domain, spec):
            return False
    return True


def no_change_plan() -> dict:
    return {}


# ---------------------------------------------------------------------------
# Calendar helpers.
# ---------------------------------------------------------------------------

def _event_start(rec: dict) -> _dt.datetime | None:
    return _parse_dt(rec.get("event_start"))


def _event_duration(rec: dict) -> float | None:
    return _duration(rec.get("duration"))


def _event_end(rec: dict) -> _dt.datetime | None:
    start = _event_start(rec)
    dur = _event_duration(rec)
    if start is None or dur is None:
        return None
    return start + _dt.timedelta(minutes=dur)


def _cal_events(ctx: Context) -> list[dict]:
    return list(ctx.pre["calendar_events"].values())


def _event_person(rec: dict) -> str:
    return _first_local(rec.get("participant_email"))


def _events_named(ctx: Context, phrase: str) -> list[dict]:
    wanted = _text(phrase)
    return [r for r in _cal_events(ctx) if _text(r.get("event_name")) == wanted]


def _events_on(ctx: Context, date: _dt.date) -> list[dict]:
    out = []
    for rec in _cal_events(ctx):
        start = _event_start(rec)
        if start is not None and start.date() == date:
            out.append(rec)
    return sorted(out, key=lambda r: (_event_start(r) or _dt.datetime.max,
                                       _id(r.get("event_id"))))


def _next_named_event(ctx: Context, phrase: str, after: _dt.datetime = NOW) -> dict | None:
    candidates = []
    for rec in _events_named(ctx, phrase):
        start = _event_start(rec)
        if start is not None and start >= after:
            candidates.append(rec)
    if not candidates:
        return None
    return min(candidates, key=lambda r: (_event_start(r), _id(r.get("event_id"))))


def _next_weekday(base: _dt.date, weekday: int, include_today: bool = False) -> _dt.date:
    delta = (weekday - base.weekday()) % 7
    if delta == 0 and not include_today:
        delta = 7
    return base + _dt.timedelta(days=delta)


def _event_matcher(name: str, person_email: str, start: _dt.datetime,
                   duration: float) -> Callable[[dict], bool]:
    def matcher(rec: dict) -> bool:
        if _text(rec.get("event_name")) != _text(name):
            return False
        if _email(rec.get("participant_email")) != _email(person_email):
            return False
        actual_start = _parse_dt(rec.get("event_start"))
        if actual_start != start:
            return False
        actual_duration = _duration(rec.get("duration"))
        return actual_duration is not None and abs(actual_duration - duration) < 1e-6

    return matcher


def _free_slot(ctx: Context, day: _dt.date, duration: float) -> _dt.datetime | None:
    """Earliest free slot in business hours on ``day`` for the user."""

    day_start = _dt.datetime.combine(day, _dt.time(9, 0))
    day_end = _dt.datetime.combine(day, _dt.time(18, 0))
    busy: list[tuple[_dt.datetime, _dt.datetime]] = []
    for rec in _cal_events(ctx):
        start = _event_start(rec)
        end = _event_end(rec)
        if start is None or end is None:
            continue
        if end <= day_start or start >= day_end:
            continue
        busy.append((max(start, day_start), min(end, day_end)))

    busy.sort()
    cursor = day_start
    for start, end in busy:
        if start - cursor >= _dt.timedelta(minutes=duration):
            return cursor
        if end > cursor:
            cursor = end
    if day_end - cursor >= _dt.timedelta(minutes=duration):
        return cursor
    return None


def _user_has_met_within(ctx: Context, person: str, days: int) -> bool:
    key = _text(person)
    window_start = NOW - _dt.timedelta(days=days)
    for rec in _cal_events(ctx):
        if _event_person(rec) != key:
            continue
        start = _event_start(rec)
        if start is None:
            continue
        # A meeting later today has not happened yet at the current time.
        if window_start <= start < NOW:
            return True
    return False


def _last_meeting_before_now(ctx: Context, person: str) -> dict | None:
    key = _text(person)
    candidates = []
    for rec in _cal_events(ctx):
        if _event_person(rec) != key:
            continue
        start = _event_start(rec)
        if start is not None and start < NOW:
            candidates.append(rec)
    if not candidates:
        return None
    return max(candidates, key=lambda r: (_event_start(r), _id(r.get("event_id"))))


def _schedule_event_plan(ctx: Context, name: str, person: str,
                         start: _dt.datetime, duration: float) -> dict:
    email = ctx.person_email(person)
    return {
        "calendar_events": {
            "added": [_event_matcher(name, email, start, duration)]
        }
    }


# ---------------------------------------------------------------------------
# CRM helpers.
# ---------------------------------------------------------------------------

def _crm_records(ctx: Context) -> list[dict]:
    return list(ctx.pre["crm_data"].values())


def _crm_by_name(ctx: Context, name: str) -> dict | None:
    wanted = _text(name)
    matches = [r for r in _crm_records(ctx) if _text(r.get("customer_name")) == wanted]
    if len(matches) == 1:
        return matches[0]
    return None


def _crm_status_plan(ctx: Context, name: str, status: str) -> dict:
    rec = _crm_by_name(ctx, name)
    if rec is None:
        return {"_impossible": True}
    rid = _id(rec.get("customer_id"))
    return {"crm_data": {"updated": {rid: {"status": status}}}}


def _crm_assign_plan(ctx: Context, name: str, target: str) -> dict:
    rec = _crm_by_name(ctx, name)
    if rec is None:
        return {"_impossible": True}
    rid = _id(rec.get("customer_id"))
    return {"crm_data": {"updated": {rid: {"assigned_to_email": ctx.person_email(target)}}}}


def _crm_bulk_assign(ctx: Context, owner: str, target: str,
                     product: str | None = None,
                     statuses: Iterable[str] | None = None) -> dict:
    wanted_owner = _text(owner)
    wanted_product = _text(product) if product is not None else None
    wanted_statuses = {_text(s) for s in statuses} if statuses is not None else None
    updates: dict[str, dict] = {}
    for rec in _crm_records(ctx):
        if _first_local(rec.get("assigned_to_email")) != wanted_owner:
            continue
        if wanted_product is not None and _text(rec.get("product_interest")) != wanted_product:
            continue
        if wanted_statuses is not None and _text(rec.get("status")) not in wanted_statuses:
            continue
        rid = _id(rec.get("customer_id"))
        updates[rid] = {"assigned_to_email": ctx.person_email(target)}
    if not updates:
        return {}
    return {"crm_data": {"updated": updates}}


def _crm_delete_plan(ctx: Context, name: str) -> dict:
    rec = _crm_by_name(ctx, name)
    if rec is None:
        return {"_impossible": True}
    rid = _id(rec.get("customer_id"))
    return {"crm_data": {"removed": {rid}}}


def _crm_stale_proposal_plan(ctx: Context, product: str, weeks: int) -> dict:
    cutoff = TODAY - _dt.timedelta(weeks=weeks)
    updates: dict[str, dict] = {}
    for rec in _crm_records(ctx):
        if _text(rec.get("product_interest")) != _text(product):
            continue
        if _text(rec.get("status")) != "proposal":
            continue
        last = _parse_date(rec.get("last_contact_date"))
        if last is not None and last <= cutoff:
            rid = _id(rec.get("customer_id"))
            updates[rid] = {"status": "Lost"}
    if not updates:
        return {}
    return {"crm_data": {"updated": updates}}


# ---------------------------------------------------------------------------
# Email helpers.
# ---------------------------------------------------------------------------

def _email_records(ctx: Context) -> list[dict]:
    return list(ctx.pre["emails"].values())


def _email_dt(rec: dict) -> _dt.datetime | None:
    return _parse_dt(rec.get("sent_datetime", rec.get("sent_date")))


def _email_sender(rec: dict) -> str:
    if _text(rec.get("inbox/outbox")) == "outbox":
        return ""
    return _email(rec.get("sender/recipient", rec.get("sender")))


def _email_subject(rec: dict) -> str:
    return _text(rec.get("subject"))


def _email_body(rec: dict) -> str:
    return _text(rec.get("body"))


def _email_from_person(rec: dict, person: str) -> bool:
    return _first_local(_email_sender(rec)) == _text(person)


def _email_about(rec: dict, subject: str) -> bool:
    wanted = _text(subject)
    actual = _email_subject(rec)
    return bool(wanted) and (wanted in actual or actual in wanted)


def _latest_email(ctx: Context, predicate: Callable[[dict], bool]) -> dict | None:
    candidates = [r for r in _email_records(ctx) if predicate(r)]
    if not candidates:
        return None
    return max(candidates, key=lambda r: (_email_dt(r) or _dt.datetime.min,
                                           _id(r.get("email_id"))))


def _emails_in_last_days(ctx: Context, person: str, days: int) -> list[dict]:
    start = NOW - _dt.timedelta(days=days)
    end = NOW + _dt.timedelta(days=1)
    out = []
    for rec in _email_records(ctx):
        if not _email_from_person(rec, person):
            continue
        when = _email_dt(rec)
        if when is not None and start <= when < end:
            out.append(rec)
    return out


def _emails_last_week(ctx: Context, person: str) -> list[dict]:
    monday_this_week = TODAY - _dt.timedelta(days=TODAY.weekday())
    monday_last_week = monday_this_week - _dt.timedelta(days=7)
    sunday_last_week = monday_this_week - _dt.timedelta(days=1)
    out = []
    for rec in _email_records(ctx):
        if not _email_from_person(rec, person):
            continue
        when = _email_dt(rec)
        if when is not None and monday_last_week <= when.date() <= sunday_last_week:
            out.append(rec)
    return out


def _email_delete_plan(ctx: Context, records: list[dict]) -> dict:
    if not records:
        return {}
    ids = {_id(r.get("email_id")) for r in records}
    ids.discard("")
    if not ids:
        return {"_impossible": True}
    return {"emails": {"removed": ids}}


# -- added-email matchers ---------------------------------------------------

def _record_subject(rec: dict) -> str:
    for key in ("subject", "title"):
        value = rec.get(key)
        if value is not None:
            return _text(value)
    return ""


def _record_body(rec: dict) -> str:
    for key in ("body", "content", "text"):
        value = rec.get(key)
        if value is not None:
            return _text(value)
    return ""


def _record_recipient(rec: dict) -> str:
    for key in ("sender/recipient", "recipient", "recipient_email", "to"):
        value = rec.get(key)
        if isinstance(value, str) and "@" in value:
            return _email(value)
    return ""


def _is_outbox(rec: dict) -> bool:
    bucket = _text(rec.get("inbox/outbox"))
    if not bucket:
        return True
    return bucket in ("outbox", "sent", "sent email", "outgoing")


def _email_state_send(rec: dict, to: str, subject: str, body: str) -> bool:
    if not _is_outbox(rec):
        return False
    if _record_recipient(rec) != _email(to):
        return False
    if _record_subject(rec) != _text(subject):
        return False
    return _record_body(rec) == _text(body)


def _email_state_reply(rec: dict, target: dict, body: str) -> bool:
    if not _is_outbox(rec):
        return False
    if _record_recipient(rec) != _email_sender(target):
        return False
    if _text(body) not in _record_body(rec):
        return False
    subject = _record_subject(rec)
    original = _email_subject(target)
    return bool(original) and (original in subject or subject.startswith("re"))


def _email_state_forward(rec: dict, target: dict, to: str) -> bool:
    if not _is_outbox(rec):
        return False
    if _record_recipient(rec) != _email(to):
        return False
    subject = _record_subject(rec)
    original_subject = _email_subject(target)
    original_body = _email_body(target)
    forwarded_body = _record_body(rec)
    # The forwarded message must carry the original content; matching merely
    # on a repeated subject would accept forwarding the wrong message in a
    # thread.
    if original_body:
        return original_body in forwarded_body
    if original_subject:
        return original_subject in subject and (
            "fwd" in subject or "forward" in subject)
    return False


# -- trace helpers ----------------------------------------------------------

def _trace_arg(entry: dict, *names: str) -> Any:
    args = entry.get("args")
    if not isinstance(args, dict):
        return None
    for name in names:
        if name in args:
            return args.get(name)
    return None


def _trace_ok(entry: dict) -> bool:
    ok = entry.get("ok", True)
    if ok is False:
        return False
    if isinstance(ok, str) and ok.strip().lower() in ("false", "0", "no", "error"):
        return False
    return True


def _trace_match_send(entry: dict, to: str, subject: str, body: str) -> bool:
    if entry.get("tool") != "email.send_email" or not _trace_ok(entry):
        return False
    if _email(_trace_arg(entry, "recipient", "to", "recipient_email")) != _email(to):
        return False
    if _text(_trace_arg(entry, "subject", "title")) != _text(subject):
        return False
    return _text(_trace_arg(entry, "body", "content", "text")) == _text(body)


def _trace_match_reply(entry: dict, target: dict, body: str) -> bool:
    if entry.get("tool") != "email.reply_email" or not _trace_ok(entry):
        return False
    if _id(_trace_arg(entry, "email_id", "id")) != _id(target.get("email_id")):
        return False
    return _text(_trace_arg(entry, "body", "content", "text")) == _text(body)


def _trace_match_forward(entry: dict, target: dict, to: str) -> bool:
    if entry.get("tool") != "email.forward_email" or not _trace_ok(entry):
        return False
    if _id(_trace_arg(entry, "email_id", "id")) != _id(target.get("email_id")):
        return False
    return _email(_trace_arg(entry, "recipient", "to", "recipient_email")) == _email(to)


def _action_state_match(action: dict, rec: dict) -> bool:
    kind = action.get("kind")
    if kind == "send":
        return _email_state_send(rec, action["to"], action["subject"], action["body"])
    if kind == "reply":
        return _email_state_reply(rec, action["target"], action["body"])
    if kind == "forward":
        return _email_state_forward(rec, action["target"], action["to"])
    return False


def _action_trace_match(action: dict, entry: dict) -> bool:
    kind = action.get("kind")
    if kind == "send":
        return _trace_match_send(entry, action["to"], action["subject"], action["body"])
    if kind == "reply":
        return _trace_match_reply(entry, action["target"], action["body"])
    if kind == "forward":
        return _trace_match_forward(entry, action["target"], action["to"])
    return False


def _action_loose_match(action: dict, rec: dict) -> bool:
    """A representation-tolerant match used only together with trace evidence."""

    if not _is_outbox(rec):
        return False
    kind = action.get("kind")
    if kind in ("send", "forward"):
        return _record_recipient(rec) == _email(action.get("to"))
    if kind == "reply":
        target = action.get("target") or {}
        return _record_recipient(rec) == _email_sender(target)
    return False


def _match_email_actions(records: list[dict], actions: list[dict]) -> set[int] | None:
    """Return the strong action indices covered by distinct added records.

    Every added record must correspond to some requested action.  A record
    may correspond strongly (content matches) or loosely (only recipient
    matches); loosely matched actions still require trace evidence.  This
    lets a correctly executed action pass even if the environment serialises
    a forwarded/replied message body differently from the original.
    """

    if len(records) > len(actions):
        return None

    best: set[int] | None = None
    used = [False] * len(actions)

    def recurse(i: int, strong: set[int]) -> None:
        nonlocal best
        if i == len(records):
            if best is None or len(strong) > len(best):
                best = set(strong)
            return
        for j, action in enumerate(actions):
            if used[j]:
                continue
            strong_match = _action_state_match(action, records[i])
            if not strong_match and not _action_loose_match(action, records[i]):
                continue
            used[j] = True
            if strong_match:
                strong.add(j)
                recurse(i + 1, strong)
                strong.discard(j)
            else:
                recurse(i + 1, strong)
            used[j] = False

    recurse(0, set())

    if best is None:
        return None
    return best


def verify_email_actions(ctx: Context, actions: list[dict],
                         base_plan: dict | None = None) -> bool:
    """Verify email actions and an optional plan for the other domains."""

    plan = base_plan or {}

    # Non-email domains.
    for domain in MUTABLE_DOMAINS:
        if domain == "emails":
            continue
        if not _verify_domain(ctx, domain, plan.get(domain, {}) or {}):
            return False

    removed, added, updated = ctx.diff("emails")
    if removed or updated:
        return False

    records = [ctx.post["emails"][rid] for rid in added]
    covered = _match_email_actions(records, actions)
    if covered is None:
        return False

    # Actions not represented by an added record must be proven by the trace.
    for index, action in enumerate(actions):
        if index in covered:
            continue
        if not any(_action_trace_match(action, entry)
                   for entry in ctx.trace if isinstance(entry, dict)):
            return False

    return True


# ---------------------------------------------------------------------------
# Project-management helpers.
# ---------------------------------------------------------------------------

def _task_records(ctx: Context) -> list[dict]:
    return list(ctx.pre["project_tasks"].values())


def _task_matcher(name: str, assignee: str, list_name: str,
                  due: Any, board: str) -> Callable[[dict], bool]:
    if isinstance(due, _dt.date):
        allowed_dates = {due}
    else:
        allowed_dates = {d for d in due if isinstance(d, _dt.date)}

    def matcher(rec: dict) -> bool:
        if _text(rec.get("task_name")) != _text(name):
            return False
        if _email(rec.get("assigned_to_email")) != _email(assignee):
            return False
        if _text(rec.get("list_name")) != _text(list_name):
            return False
        if _parse_date(rec.get("due_date")) not in allowed_dates:
            return False
        return _text(rec.get("board")) == _text(board)

    return matcher


def _tasks_of(ctx: Context, person: str, list_name: str | None = None) -> list[dict]:
    key = _text(person)
    out = []
    for rec in _task_records(ctx):
        if _first_local(rec.get("assigned_to_email")) != key:
            continue
        if list_name is not None and _text(rec.get("list_name")) != _text(list_name):
            continue
        out.append(rec)
    return out


def _move_tasks_plan(tasks: list[dict], list_name: str) -> dict:
    if not tasks:
        return {}
    updates = {}
    for rec in tasks:
        rid = _id(rec.get("task_id"))
        updates[rid] = {"list_name": list_name}
    return {"project_tasks": {"updated": updates}}


def _assign_tasks_plan(tasks: list[dict], assignee: str) -> dict:
    if not tasks:
        return {}
    updates = {}
    for rec in tasks:
        rid = _id(rec.get("task_id"))
        updates[rid] = {"assigned_to_email": assignee}
    return {"project_tasks": {"updated": updates}}


def _most_urgent_task(ctx: Context, person: str) -> dict | None:
    candidates = [r for r in _tasks_of(ctx, person)
                  if _text(r.get("list_name")) != "completed"]
    candidates = [r for r in candidates if _parse_date(r.get("due_date")) is not None]
    if not candidates:
        return None
    return min(candidates, key=lambda r: (_parse_date(r.get("due_date")),
                                          _id(r.get("task_id"))))


def _most_completed_frontend(ctx: Context) -> str:
    counts: dict[str, int] = {}
    for rec in _task_records(ctx):
        if _text(rec.get("board")) == "front end" and _text(rec.get("list_name")) == "completed":
            addr = _email(rec.get("assigned_to_email"))
            counts[addr] = counts.get(addr, 0) + 1
    if not counts:
        return ""
    return max(counts, key=lambda addr: (counts[addr], addr))


def _next_friday_deadlines() -> set[_dt.date]:
    # "Next Friday" is genuinely ambiguous when today is Thursday.  Both the
    # upcoming Friday and the Friday of the following week are accepted.
    return {
        _next_weekday(TODAY, WEEKDAYS["friday"]),
        _next_weekday(TODAY, WEEKDAYS["friday"]) + _dt.timedelta(days=7),
    }


def _new_task_plan(ctx: Context, name: str, assignee: str, due: Any) -> dict:
    return {
        "project_tasks": {
            "added": [_task_matcher(name, assignee, "Backlog", due, "Front end")]
        }
    }


# ---------------------------------------------------------------------------
# Analytics helpers (used by conditional multi-domain tasks).
# ---------------------------------------------------------------------------

def _maybe_literal(value: Any) -> Any:
    if not isinstance(value, str):
        return value
    s = value.strip()
    if not s or s[0] not in "[{":
        return value
    try:
        return json.loads(s)
    except Exception:
        pass
    try:
        return ast.literal_eval(s)
    except Exception:
        return value


def _date_from_key(key: Any) -> _dt.date | None:
    if isinstance(key, _dt.datetime):
        return key.date()
    if isinstance(key, _dt.date):
        return key
    if not isinstance(key, str):
        return None
    return _parse_date(key)


def _numbers_inside(value: Any) -> list[float]:
    if isinstance(value, bool) or value is None:
        return []
    if isinstance(value, (int, float)):
        return [float(value)]
    if isinstance(value, str):
        f = _strict_float(value)
        return [] if f is None else [f]
    if isinstance(value, dict):
        out: list[float] = []
        for v in value.values():
            out.extend(_numbers_inside(v))
        return out
    if isinstance(value, (list, tuple)):
        out = []
        for v in value:
            out.extend(_numbers_inside(v))
        return out
    return []


def _dated_values(value: Any) -> list[tuple[_dt.date | None, float]]:
    """Extract (date, numeric value) pairs from a tool result."""

    value = _maybe_literal(value)

    out: list[tuple[_dt.date | None, float]] = []

    if isinstance(value, dict):
        for key, item in value.items():
            day = _date_from_key(key)
            if day is not None and not isinstance(item, (dict, list)):
                f = _strict_float(item)
                if f is not None:
                    out.append((day, f))
                    continue
            out.extend(_dated_values(item))
        return out

    if isinstance(value, (list, tuple)):
        for item in value:
            item = _maybe_literal(item)
            if isinstance(item, dict):
                day = None
                for df in ("date_of_visit", "date", "day", "time"):
                    if df in item:
                        day = _parse_date(item.get(df))
                        if day is not None:
                            break
                if day is not None:
                    for key in ("value", "count", "average_session_duration",
                                "session_duration_seconds", "engaged_users",
                                "total_visits"):
                        if key in item:
                            f = _strict_float(item.get(key))
                            if f is not None:
                                out.append((day, f))
                                break
                    else:
                        # Take the first numeric leaf that is not the date.
                        for key, val in item.items():
                            if key in ("date_of_visit", "date", "day", "time"):
                                continue
                            f = _strict_float(val)
                            if f is not None:
                                out.append((day, f))
                                break
                else:
                    out.extend(_dated_values(item))
            elif isinstance(item, (dict, list)):
                out.extend(_dated_values(item))
        return out

    # A scalar is returned undated; the caller decides whether it is useful.
    if isinstance(value, (int, float)) or (isinstance(value, str) and _strict_float(value) is not None):
        f = _strict_float(value)
        if f is not None:
            out.append((None, f))
    return out


def _analytics_condition(ctx: Context, tools: set[str], since: _dt.date,
                         comparator: Callable[[float], bool]) -> bool | None:
    """Evaluate an ``at any time since`` analytics condition.

    The read-only analytics table is not embedded in the state file, so the
    query results in the trace are used when available.  ``None`` means the
    trace did not contain enough information to decide.
    """

    values_in_range: list[float] = []
    covered = False

    for entry in ctx.trace:
        if not isinstance(entry, dict):
            continue
        if entry.get("tool") not in tools:
            continue
        if not _trace_ok(entry):
            continue

        args = entry.get("args")
        if not isinstance(args, dict):
            args = {}
        t_min = _parse_date(args.get("time_min", args.get("start_date")))
        t_max = _parse_date(args.get("time_max", args.get("end_date")))
        covers = ((t_min is None or t_min <= since)
                  and (t_max is None or t_max >= TODAY))

        result = _maybe_literal(entry.get("result"))
        pairs = _dated_values(result)

        has_in_range = False
        for day, number in pairs:
            if day is None:
                if covers:
                    values_in_range.append(number)
                    has_in_range = True
            elif since <= day <= TODAY:
                values_in_range.append(number)
                has_in_range = True

        # A scalar result is only meaningful if the query covered the range.
        if covers and not pairs:
            for number in _numbers_inside(result):
                values_in_range.append(number)
                has_in_range = True

        if covers and has_in_range:
            covered = True

    if any(comparator(v) for v in values_in_range):
        return True
    if covered and values_in_range:
        return False
    return None


def _analytics_truth(ctx: Context, tools: set[str], since: _dt.date,
                     comparator: Callable[[float], bool]) -> bool:
    result = _analytics_condition(ctx, tools, since, comparator)
    if result is None:
        # The sample analytics data (and the tool documentation) show values
        # spanning well past each task threshold.  Default to the condition
        # being true when no query evidence is available.
        return True
    return result


# ---------------------------------------------------------------------------
# Calendar task handlers.
# ---------------------------------------------------------------------------

def _calendar_first_on(ctx: Context, day: _dt.date) -> dict | None:
    events = _events_on(ctx, day)
    return events[0] if events else None


def _calendar_last_on(ctx: Context, day: _dt.date) -> dict | None:
    events = _events_on(ctx, day)
    return events[-1] if events else None


def h_calendar_001(ctx: Context) -> bool:
    rec = _calendar_first_on(ctx, _dt.date(2023, 12, 13))
    if rec is None:
        return False
    return verify_plan(ctx, {"calendar_events": {"removed": {_id(rec.get("event_id"))}}})


def h_calendar_016(ctx: Context) -> bool:
    rec = _calendar_last_on(ctx, _dt.date(2023, 12, 8))
    if rec is None:
        return False
    rid = _id(rec.get("event_id"))
    return verify_plan(ctx, {
        "calendar_events": {"updated": {rid: {"event_name": "feedback discussion"}}}
    })


def h_calendar_021(ctx: Context) -> bool:
    candidates = []
    for rec in _events_on(ctx, _dt.date(2023, 12, 4)):
        if _event_person(rec) == "yuki":
            candidates.append(rec)
    if not candidates:
        return False
    rec = min(candidates, key=lambda r: (_event_start(r), _id(r.get("event_id"))))
    rid = _id(rec.get("event_id"))
    return verify_plan(ctx, {
        "calendar_events": {
            "updated": {rid: {"event_start": _dt.datetime(2023, 12, 4, 16, 0, 0)}}
        }
    })


def _next_named_handler(ctx: Context, name: str) -> bool:
    rec = _next_named_event(ctx, name)
    if rec is None:
        return False
    return verify_plan(ctx, {"calendar_events": {"removed": {_id(rec.get("event_id"))}}})


def h_calendar_030(ctx: Context) -> bool:
    return _next_named_handler(ctx, "Year-End Performance Assessment")


def h_calendar_038(ctx: Context) -> bool:
    return _next_named_handler(ctx, "Quarterly Sales Review")


def h_calendar_039(ctx: Context) -> bool:
    return _next_named_handler(ctx, "team evaluation")


def h_calendar_060(ctx: Context) -> bool:
    if _user_has_met_within(ctx, "sofia", 3):
        return verify_plan(ctx, {})
    slot = _free_slot(ctx, _dt.date(2023, 12, 1), 30)
    if slot is None:
        return False
    return verify_plan(ctx, _schedule_event_plan(ctx, "catch-up", "sofia", slot, 30))


def h_calendar_064(ctx: Context) -> bool:
    if _user_has_met_within(ctx, "amir", 4):
        return verify_plan(ctx, {})
    slot = _free_slot(ctx, _dt.date(2023, 12, 1), 30)
    if slot is None:
        return False
    return verify_plan(ctx, _schedule_event_plan(ctx, "catch-up", "amir", slot, 30))


def h_calendar_069(ctx: Context) -> bool:
    if _user_has_met_within(ctx, "carlos", 7):
        return verify_plan(ctx, {})
    slot = _free_slot(ctx, _dt.date(2023, 12, 1), 30)
    if slot is None:
        return False
    return verify_plan(ctx, _schedule_event_plan(ctx, "catch-up", "carlos", slot, 30))


def h_calendar_071(ctx: Context) -> bool:
    friday = _next_weekday(TODAY, WEEKDAYS["friday"])
    targets = []
    for rec in _events_on(ctx, friday):
        start = _event_start(rec)
        if start is not None and start.time() < _dt.time(12, 0):
            targets.append(rec)
    if not targets:
        return verify_plan(ctx, {})
    return verify_plan(ctx, {
        "calendar_events": {"removed": {_id(r.get("event_id")) for r in targets}}
    })


def h_calendar_078(ctx: Context) -> bool:
    tuesday = _next_weekday(TODAY, WEEKDAYS["tuesday"])
    targets = []
    for rec in _events_on(ctx, tuesday):
        start = _event_start(rec)
        if start is not None and start.time() > _dt.time(15, 0):
            targets.append(rec)
    if not targets:
        return verify_plan(ctx, {})
    return verify_plan(ctx, {
        "calendar_events": {"removed": {_id(r.get("event_id")) for r in targets}}
    })


def h_calendar_093(ctx: Context) -> bool:
    targets = []
    for rec in _cal_events(ctx):
        if _text(rec.get("event_name")) != "health & wellness expo":
            continue
        start = _event_start(rec)
        if start is not None and start >= NOW:
            targets.append(rec)
    if not targets:
        return verify_plan(ctx, {})
    return verify_plan(ctx, {
        "calendar_events": {"removed": {_id(r.get("event_id")) for r in targets}}
    })


# ---------------------------------------------------------------------------
# CRM task handlers.
# ---------------------------------------------------------------------------

def h_crm_004(ctx: Context) -> bool:
    return verify_plan(ctx, _crm_status_plan(ctx, "Quinn Harris", "Won"))


def h_crm_008(ctx: Context) -> bool:
    return verify_plan(ctx, _crm_status_plan(ctx, "Jordan Jones", "Won"))


def h_crm_009(ctx: Context) -> bool:
    return verify_plan(ctx, _crm_status_plan(ctx, "Jamie Davis", "Lead"))


def h_crm_019(ctx: Context) -> bool:
    return verify_plan(ctx, _crm_delete_plan(ctx, "Jaden White"))


def h_crm_039(ctx: Context) -> bool:
    return verify_plan(ctx, _crm_assign_plan(ctx, "Jamie Martin", "sofia"))


def h_crm_042(ctx: Context) -> bool:
    return verify_plan(ctx, _crm_bulk_assign(ctx, "nadia", "lena", "Training"))


def h_crm_047(ctx: Context) -> bool:
    return verify_plan(ctx, _crm_bulk_assign(ctx, "lena", "sofia", "Services"))


def h_crm_052(ctx: Context) -> bool:
    return verify_plan(ctx, _crm_bulk_assign(
        ctx, "nadia", "raj", "Consulting", ("Qualified", "Proposal")))


def h_crm_063(ctx: Context) -> bool:
    # Delete all Lena/Hardware records that are currently Qualified.
    targets = {}
    for rec in _crm_records(ctx):
        if _first_local(rec.get("assigned_to_email")) != "lena":
            continue
        if _text(rec.get("product_interest")) != "hardware":
            continue
        if _text(rec.get("status")) != "qualified":
            continue
        targets[_id(rec.get("customer_id"))] = True
    if not targets:
        return verify_plan(ctx, {})
    return verify_plan(ctx, {"crm_data": {"removed": set(targets)}})


def h_crm_071(ctx: Context) -> bool:
    return verify_plan(ctx, _crm_stale_proposal_plan(ctx, "Software", 6))


def h_crm_077(ctx: Context) -> bool:
    return verify_plan(ctx, _crm_stale_proposal_plan(ctx, "Software", 6))


def h_crm_078(ctx: Context) -> bool:
    return verify_plan(ctx, _crm_stale_proposal_plan(ctx, "Hardware", 5))


# ---------------------------------------------------------------------------
# Email task handlers.
# ---------------------------------------------------------------------------

def _send_action(ctx: Context, person: str, subject: str, body: str) -> dict:
    return {
        "kind": "send",
        "to": ctx.person_email(person),
        "subject": subject,
        "body": body,
    }


def h_email_014(ctx: Context) -> bool:
    targets = _emails_in_last_days(ctx, "nia", 4)
    return verify_plan(ctx, _email_delete_plan(ctx, targets))


def h_email_017(ctx: Context) -> bool:
    targets = _emails_in_last_days(ctx, "nadia", 4)
    return verify_plan(ctx, _email_delete_plan(ctx, targets))


def h_email_028(ctx: Context) -> bool:
    body = ("Hey dmitri,\n\n"
            "I have some ideas for the process review that I'd like to run by you. "
            "When are you free?\n\n"
            "Thanks,\n\n"
            "Sam")
    action = _send_action(ctx, "dmitri", "Update on Product Launch Analysis", body)
    return verify_email_actions(ctx, [action])


def h_email_037(ctx: Context) -> bool:
    target = _latest_email(ctx, lambda r: _email_from_person(r, "raj")
                           and _email_about(r, "Update on IT Systems Update Briefing"))
    if target is None:
        return False
    action = {
        "kind": "reply",
        "target": target,
        "body": "Thanks for the update - I will get back to you tomorrow.",
    }
    return verify_email_actions(ctx, [action])


def h_email_049(ctx: Context) -> bool:
    targets = [r for r in _emails_last_week(ctx, "nia")
               if _email_about(r, "Update on introductory call")]
    if not targets:
        return verify_email_actions(ctx, [])
    to = ctx.person_email("carlos")
    actions = [{"kind": "forward", "target": r, "to": to} for r in targets]
    return verify_email_actions(ctx, actions)


def _forward_latest_about(ctx: Context, subject: str, person: str) -> bool:
    target = _latest_email(ctx, lambda r: _email_about(r, subject))
    if target is None:
        return False
    action = {"kind": "forward", "target": target, "to": ctx.person_email(person)}
    return verify_email_actions(ctx, [action])


def h_email_054(ctx: Context) -> bool:
    return _forward_latest_about(
        ctx, "Task Update on Add animation to form submission button", "raj")


def h_email_056(ctx: Context) -> bool:
    return _forward_latest_about(
        ctx, "Task Update on Design logo for blog", "yuki")


def h_email_068(ctx: Context) -> bool:
    target = _latest_email(ctx, lambda r: _email_from_person(r, "akira"))
    if target is None:
        return False
    action = {"kind": "forward", "target": target, "to": ctx.person_email("anaya")}
    return verify_email_actions(ctx, [action])


def h_email_069(ctx: Context) -> bool:
    target = _latest_email(ctx, lambda r: _email_from_person(r, "olga"))
    if target is None:
        return False
    action = {"kind": "forward", "target": target, "to": ctx.person_email("raj")}
    return verify_email_actions(ctx, [action])


def h_email_072(ctx: Context) -> bool:
    target = _latest_email(ctx, lambda r: _email_about(r, "Update on IT Systems Update Briefing"))
    if target is None:
        return False
    actions = [
        {"kind": "forward", "target": target, "to": ctx.person_email("dmitri")},
        {"kind": "forward", "target": target, "to": ctx.person_email("yuki")},
    ]
    return verify_email_actions(ctx, actions)


def _reply_latest_from(ctx: Context, person: str, body: str) -> bool:
    target = _latest_email(ctx, lambda r: _email_from_person(r, person))
    if target is None:
        return False
    action = {"kind": "reply", "target": target, "body": body}
    return verify_email_actions(ctx, [action])


def h_email_082(ctx: Context) -> bool:
    return _reply_latest_from(ctx, "chenwei", "Got it, thank you!")


def h_email_086(ctx: Context) -> bool:
    return _reply_latest_from(ctx, "amir", "Got it, thank you!")


# ---------------------------------------------------------------------------
# Project-management task handlers.
# ---------------------------------------------------------------------------

def h_project_012(ctx: Context) -> bool:
    return verify_plan(ctx, _new_task_plan(
        ctx, "Create wireframe for dashboard", ctx.person_email("jinsoo"),
        _dt.date(2023, 12, 4)))


def h_project_019(ctx: Context) -> bool:
    return verify_plan(ctx, _new_task_plan(
        ctx, "Fix bug in user authentication module", ctx.person_email("yuki"),
        _dt.date(2023, 12, 6)))


def h_project_033(ctx: Context) -> bool:
    return verify_plan(ctx, _move_tasks_plan(_tasks_of(ctx, "fatima", "In Review"),
                                             "Completed"))


def h_project_034(ctx: Context) -> bool:
    return verify_plan(ctx, _move_tasks_plan(_tasks_of(ctx, "luis", "In Review"),
                                             "Completed"))


def h_project_035(ctx: Context) -> bool:
    return verify_plan(ctx, _move_tasks_plan(_tasks_of(ctx, "fatima", "In Review"),
                                             "Completed"))


def h_project_045(ctx: Context) -> bool:
    return verify_plan(ctx, _move_tasks_plan([], "Backlog"))


def h_project_048(ctx: Context) -> bool:
    return verify_plan(ctx, _assign_tasks_plan(
        _tasks_of(ctx, "chenwei", "In Progress"), ctx.person_email("yuki")))


def h_project_054(ctx: Context) -> bool:
    return verify_plan(ctx, _move_tasks_plan(
        _tasks_of(ctx, "jinsoo", "In Progress"), "Backlog"))


def h_project_058(ctx: Context) -> bool:
    return verify_plan(ctx, _move_tasks_plan(
        _tasks_of(ctx, "santiago", "In Progress"), "Backlog"))


def h_project_072(ctx: Context) -> bool:
    rec = _most_urgent_task(ctx, "nia")
    if rec is None:
        return False
    return verify_plan(ctx, _assign_tasks_plan([rec], ctx.person_email("olga")))


def h_project_073(ctx: Context) -> bool:
    rec = _most_urgent_task(ctx, "anaya")
    if rec is None:
        return False
    return verify_plan(ctx, _assign_tasks_plan([rec], ctx.person_email("nia")))


def h_project_078(ctx: Context) -> bool:
    rec = _most_urgent_task(ctx, "fatima")
    if rec is None:
        return False
    return verify_plan(ctx, _assign_tasks_plan([rec], ctx.person_email("kofi")))


# ---------------------------------------------------------------------------
# Multi-domain task handlers.
# ---------------------------------------------------------------------------

def h_multi_020(ctx: Context) -> bool:
    target = _latest_email(ctx, lambda r: _parse_date(r.get("sent_datetime")) == _dt.date(2023, 10, 19)
                           and _email_about(r, "Update on Supply Chain Enhancement Workshop"))
    if target is None:
        return False
    sender = _email_sender(target)
    if not sender:
        return False
    return verify_plan(ctx, {
        "calendar_events": {
            "added": [_event_matcher(
                "Update on Supply Chain Enhancement Workshop", sender,
                _dt.datetime(2023, 12, 11, 12, 0, 0), 90)]
        }
    })


def h_multi_044(ctx: Context) -> bool:
    recent = _emails_in_last_days(ctx, "yuki", 2)
    if recent:
        return verify_plan(ctx, {})
    return verify_plan(ctx, _schedule_event_plan(
        ctx, "Catch up with yuki", "yuki",
        _dt.datetime(2023, 12, 1, 15, 30, 0), 30))


def h_multi_051(ctx: Context) -> bool:
    last = _last_meeting_before_now(ctx, "fatima")
    too_long = True
    if last is not None and _event_start(last) is not None:
        too_long = (NOW - _event_start(last)) > _dt.timedelta(days=10)
    if not too_long:
        return verify_email_actions(ctx, [])
    action = _send_action(
        ctx, "fatima", "Catch up soon?",
        "We haven't caught up in a while - can you send some availability over next week?")
    return verify_email_actions(ctx, [action])


def h_multi_056(ctx: Context) -> bool:
    last = _last_meeting_before_now(ctx, "yuki")
    too_long = True
    if last is not None and _event_start(last) is not None:
        too_long = (NOW - _event_start(last)) > _dt.timedelta(days=10)
    if not too_long:
        return verify_email_actions(ctx, [])
    action = _send_action(
        ctx, "yuki", "Catch up soon?",
        "We haven't caught up in a while - can you send some availability over next week?")
    return verify_email_actions(ctx, [action])


def _person_has_overdue(ctx: Context, person: str) -> bool:
    for rec in _tasks_of(ctx, person):
        if _text(rec.get("list_name")) == "completed":
            continue
        due = _parse_date(rec.get("due_date"))
        if due is not None and due < TODAY:
            return True
    return False


def h_multi_071(ctx: Context) -> bool:
    if _person_has_overdue(ctx, "kofi"):
        action = _send_action(
            ctx, "kofi", "Overdue tasks",
            "You have a few overdue tasks - can you update me on them?")
    else:
        action = _send_action(
            ctx, "kofi", "Good work this sprint",
            "Nice work keeping on top of your tasks this sprint!")
    return verify_email_actions(ctx, [action])


def h_multi_084(ctx: Context) -> bool:
    if not _person_has_overdue(ctx, "olga"):
        return verify_plan(ctx, {})
    slot = _free_slot(ctx, _dt.date(2023, 12, 1), 30)
    if slot is None:
        return False
    return verify_plan(ctx, _schedule_event_plan(
        ctx, "Catch up on overdue tasks", "olga", slot, 30))


def h_multi_089(ctx: Context) -> bool:
    if not _person_has_overdue(ctx, "carlos"):
        return verify_plan(ctx, {})
    slot = _free_slot(ctx, _dt.date(2023, 12, 1), 30)
    if slot is None:
        return False
    return verify_plan(ctx, _schedule_event_plan(
        ctx, "Catch up on overdue tasks", "carlos", slot, 30))


def h_multi_096(ctx: Context) -> bool:
    condition = _analytics_truth(
        ctx, {"analytics.get_average_session_duration"},
        _dt.date(2023, 10, 17), lambda v: v < 41)
    if not condition:
        return verify_plan(ctx, {})
    action = _send_action(
        ctx, "jinsoo", "Update on average session duration",
        "I noticed average session duration was less than 41 - can you update me?")
    return verify_email_actions(ctx, [action])


def h_multi_109(ctx: Context) -> bool:
    condition = _analytics_truth(
        ctx, {"analytics.engaged_users_count"},
        _dt.date(2023, 9, 10), lambda v: v < 1)
    if not condition:
        return verify_plan(ctx, {})
    slot = _free_slot(ctx, _dt.date(2023, 12, 1), 30)
    if slot is None:
        return False
    return verify_plan(ctx, _schedule_event_plan(
        ctx, "Discuss engaged users", "nadia", slot, 30))


def _frontend_task_plan(ctx: Context, metric_name: str, assignee: str,
                        due: Any) -> dict:
    return _new_task_plan(ctx, "Improve " + metric_name, assignee, due)


def h_multi_120(ctx: Context) -> bool:
    condition = _analytics_truth(
        ctx, {"analytics.get_average_session_duration"},
        _dt.date(2023, 11, 27), lambda v: v > 19)
    if not condition:
        return verify_plan(ctx, {})
    assignee = _most_completed_frontend(ctx)
    if not assignee:
        return False
    due = _next_friday_deadlines()
    return verify_plan(ctx, _frontend_task_plan(ctx, "average session duration",
                                                assignee, due))


def h_multi_121(ctx: Context) -> bool:
    condition = _analytics_truth(
        ctx, {"analytics.get_average_session_duration"},
        _dt.date(2023, 10, 3), lambda v: v > 41)
    if not condition:
        return verify_plan(ctx, {})
    assignee = _most_completed_frontend(ctx)
    if not assignee:
        return False
    due = _next_friday_deadlines()
    return verify_plan(ctx, _frontend_task_plan(ctx, "average session duration",
                                                assignee, due))


def h_multi_201(ctx: Context) -> bool:
    condition = _analytics_truth(
        ctx, {"analytics.total_visits_count"},
        _dt.date(2023, 9, 18), lambda v: v > 3)
    due = _next_friday_deadlines()
    if condition:
        plan = _frontend_task_plan(ctx, "total visits", ctx.person_email("kofi"), due)
        slot = _free_slot(ctx, _dt.date(2023, 12, 1), 30)
        if slot is None:
            return False
        event_plan = _schedule_event_plan(
            ctx, "Discuss total visits", "kofi", slot, 30)
        plan["calendar_events"] = event_plan["calendar_events"]
        return verify_plan(ctx, plan)

    # Otherwise: email Kofi and give them all of Sofia's leads.
    crm_plan = _crm_bulk_assign(ctx, "sofia", "kofi")
    action = _send_action(
        ctx, "kofi", "New leads for you",
        "total visits looks good, so there are new leads for you")
    return verify_email_actions(ctx, [action], base_plan=crm_plan)


# ---------------------------------------------------------------------------
# Dispatch table.
# ---------------------------------------------------------------------------

TASK_HANDLERS: dict[str, Callable[[Context], bool]] = {
    "calendar/001": h_calendar_001,
    "calendar/016": h_calendar_016,
    "calendar/021": h_calendar_021,
    "calendar/030": h_calendar_030,
    "calendar/038": h_calendar_038,
    "calendar/039": h_calendar_039,
    "calendar/060": h_calendar_060,
    "calendar/064": h_calendar_064,
    "calendar/069": h_calendar_069,
    "calendar/071": h_calendar_071,
    "calendar/078": h_calendar_078,
    "calendar/093": h_calendar_093,
    "customer_relationship_manager/004": h_crm_004,
    "customer_relationship_manager/008": h_crm_008,
    "customer_relationship_manager/009": h_crm_009,
    "customer_relationship_manager/019": h_crm_019,
    "customer_relationship_manager/039": h_crm_039,
    "customer_relationship_manager/042": h_crm_042,
    "customer_relationship_manager/047": h_crm_047,
    "customer_relationship_manager/052": h_crm_052,
    "customer_relationship_manager/063": h_crm_063,
    "customer_relationship_manager/071": h_crm_071,
    "customer_relationship_manager/077": h_crm_077,
    "customer_relationship_manager/078": h_crm_078,
    "email/014": h_email_014,
    "email/017": h_email_017,
    "email/028": h_email_028,
    "email/037": h_email_037,
    "email/049": h_email_049,
    "email/054": h_email_054,
    "email/056": h_email_056,
    "email/068": h_email_068,
    "email/069": h_email_069,
    "email/072": h_email_072,
    "email/082": h_email_082,
    "email/086": h_email_086,
    "multi_domain/020": h_multi_020,
    "multi_domain/044": h_multi_044,
    "multi_domain/051": h_multi_051,
    "multi_domain/056": h_multi_056,
    "multi_domain/071": h_multi_071,
    "multi_domain/084": h_multi_084,
    "multi_domain/089": h_multi_089,
    "multi_domain/096": h_multi_096,
    "multi_domain/109": h_multi_109,
    "multi_domain/120": h_multi_120,
    "multi_domain/121": h_multi_121,
    "multi_domain/201": h_multi_201,
    "project_management/012": h_project_012,
    "project_management/019": h_project_019,
    "project_management/033": h_project_033,
    "project_management/034": h_project_034,
    "project_management/035": h_project_035,
    "project_management/045": h_project_045,
    "project_management/048": h_project_048,
    "project_management/054": h_project_054,
    "project_management/058": h_project_058,
    "project_management/072": h_project_072,
    "project_management/073": h_project_073,
    "project_management/078": h_project_078,
}


def verify(task_id: str, pre: dict, post: dict, trace: list[dict],
           answer: str | None) -> str:
    """Return ``"PASS"`` or ``"FAIL"`` for one finished episode."""

    try:
        if not isinstance(task_id, str):
            return "FAIL"
        handler = TASK_HANDLERS.get(task_id)
        if handler is None:
            return "FAIL"
        ctx = Context(pre, post, trace, answer)
        return "PASS" if bool(handler(ctx)) else "FAIL"
    except Exception:
        # The verifier must never raise, even for malformed input.
        return "FAIL"
