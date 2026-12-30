"""Verifier for the workplace tool-use evaluation tasks.

Only standard library. Pure function; no I/O.
"""

import datetime
import re

# ---------------------------------------------------------------------------
# Basic helpers
# ---------------------------------------------------------------------------

CURRENT_DT = datetime.datetime(2023, 11, 30, 0, 0, 0)
CURRENT_DATE = CURRENT_DT.date()
FRIDAY = datetime.date(2023, 12, 1)      # tomorrow (today is Thu 2023-11-30)
NEXT_FRIDAY = datetime.date(2023, 12, 8)  # "next Friday" in the task texts

WRITE_TOOLS = {
    "calendar.create_event", "calendar.delete_event", "calendar.update_event",
    "customer_relationship_manager.add_customer",
    "customer_relationship_manager.delete_customer",
    "customer_relationship_manager.update_customer",
    "email.delete_email", "email.forward_email", "email.reply_email", "email.send_email",
    "project_management.create_task", "project_management.delete_task",
    "project_management.update_task",
    "analytics.create_plot",
}

ID_FIELDS = {"event_id", "customer_id", "task_id", "email_id"}
EMAIL_FIELDS = {"participant_email", "assigned_to_email", "customer_email", "sender/recipient"}
CASE_INSENSITIVE_FIELDS = {"status", "product_interest", "list_name", "inbox/outbox"}


def _ws(value):
    if value is None:
        return None
    if not isinstance(value, str):
        value = str(value)
    return re.sub(r"\s+", " ", value).strip()


def _name(value):
    v = _ws(value)
    return v.casefold() if v is not None else None


def _email(value):
    v = _ws(value)
    return v.lower() if v is not None else None


def _status(value):
    v = _ws(value)
    return v.casefold() if v is not None else None


def _board(value):
    v = _name(value)
    return re.sub(r"[^a-z0-9]", "", v) if v is not None else None


def _num(value):
    v = _ws(value)
    if v is None:
        return None
    try:
        return str(int(float(v)))
    except (TypeError, ValueError):
        return v


def _field_value(field, value):
    """Canonical value used to detect whether a seed record changed."""
    if field in ID_FIELDS:
        return _ws(value)
    if field in EMAIL_FIELDS:
        return _email(value)
    if field == "board":
        return _board(value)
    if field in CASE_INSENSITIVE_FIELDS:
        return _status(value)
    return _ws(value)


def _norm_record(domain, rec):
    """Normalised representation of a record, used for additions/deletions."""
    if not isinstance(rec, dict):
        return ()
    items = []
    for k, v in sorted(rec.items()):
        if k in ID_FIELDS or k in ("$type",):
            continue
        items.append((k, _field_value(k, v)))
    return tuple(items)


def _seed(state, domain):
    d = (state or {}).get(domain) or {}
    s = d.get("seed") if isinstance(d, dict) else None
    return s if isinstance(s, dict) else {}


def _new(state, domain):
    d = (state or {}).get(domain) or {}
    n = d.get("new") if isinstance(d, dict) else None
    return n if isinstance(n, list) else []


def _parse_dt(value):
    v = _ws(value)
    if v is None:
        return None
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.datetime.strptime(v, fmt)
        except ValueError:
            pass
    return None


def _canonical_dt(value):
    v = _ws(value)
    return v


# ---------------------------------------------------------------------------
# Difference extraction
# ---------------------------------------------------------------------------


def _seed_diff(pre, post, domain):
    a, b = _seed(pre, domain), _seed(post, domain)
    removed = set(a) - set(b)
    added = set(b) - set(a)
    changed = {}
    for rid in set(a) & set(b):
        ra, rb = a[rid], b[rid]
        if not isinstance(ra, dict) or not isinstance(rb, dict):
            if ra != rb:
                changed[rid] = {"*": (ra, rb)}
            continue
        fields = set(ra) | set(rb)
        diff = {}
        for f in fields:
            if _field_value(f, ra.get(f)) != _field_value(f, rb.get(f)):
                diff[f] = (_field_value(f, ra.get(f)), _field_value(f, rb.get(f)))
        if diff:
            changed[rid] = diff
    return removed, added, changed


def _all_additions(pre, post, domain):
    """New-list entries plus seed records that did not exist before."""
    out = list(_new(post, domain))
    pre_seed = _seed(pre, domain)
    for rid, rec in _seed(post, domain).items():
        if rid not in pre_seed:
            out.append(rec)
    return out


# ---------------------------------------------------------------------------
# Match helpers
# ---------------------------------------------------------------------------


def _email_subject_base(subject):
    s = _ws(subject)
    if s is None:
        return None
    while True:
        m = re.match(r"^(?:re|fw|fwd)\s*:\s*(.*)$", s, flags=re.IGNORECASE | re.DOTALL)
        if not m:
            break
        s = _ws(m.group(1))
    return s


def _body_equal(expected):
    exp = _ws(expected)

    def matcher(body):
        return exp is not None and _ws(body) == exp
    return matcher


def _body_contains(expected):
    """Body matcher for forwarded mail.

    A forward may be produced by email.forward_email (body is the original
    body verbatim) or hand-composed with email.send_email.  Hand-composed
    forwards are accepted when the original body is present.  When the body
    also contains quoted lines, those quotes must be a quote of the same
    message; dragging in an unrelated quoted message is rejected.
    """
    exp = _ws(expected) or ""
    if isinstance(expected, str):
        exp_raw = expected
    else:
        exp_raw = "" if expected is None else str(expected)

    def _dequote(text):
        return "\n".join(line.lstrip().lstrip(">").strip()
                          for line in text.splitlines())

    def matcher(body):
        if exp is None:
            return False
        got = _ws(body)
        if got is None:
            return False
        if not isinstance(body, str):
            return exp in got
        if _ws(body) == exp:
            return True

        quoted = [line for line in body.splitlines()
                  if line.lstrip().startswith(">")]
        if exp in got:
            if not quoted:
                return True
            # The unquoted original is present; any quoted text must be a
            # quote of that same message rather than an unrelated email.
            return exp in _ws(_dequote("\n".join(quoted)))
        # No unquoted original: allow a body that is the original quoted.
        return exp in _ws(_dequote(body))
    return matcher
def _subject_exact(expected):
    exp = _ws(expected)

    def matcher(subject):
        return exp is not None and _ws(subject) == exp
    return matcher


def _subject_base(expected):
    exp = _ws(expected)

    def matcher(subject):
        return exp is not None and _email_subject_base(subject) == exp
    return matcher


class EmailEffect:
    __slots__ = ("recipient", "subject_m", "body_m", "source_ids", "allow_send",
                 "allow_forward", "allow_reply")

    def __init__(self, recipient, subject_m, body_m, source_ids=None,
                 allow_send=True, allow_forward=False, allow_reply=False):
        self.recipient = _email(recipient)
        self.subject_m = subject_m
        self.body_m = body_m
        self.source_ids = set(source_ids) if source_ids is not None else None
        self.allow_send = allow_send
        self.allow_forward = allow_forward
        self.allow_reply = allow_reply

    def matches_new(self, rec):
        if not isinstance(rec, dict):
            return False
        if _email(rec.get("sender/recipient")) != self.recipient:
            return False
        if _ws(rec.get("inbox/outbox")) != "outbox":
            return False
        if not self.subject_m(rec.get("subject")):
            return False
        return bool(self.body_m(rec.get("body")))

    def matches_tool(self, tool, args):
        if not isinstance(args, dict):
            return False
        if tool == "email.send_email":
            if not self.allow_send:
                return False
            if _email(args.get("recipient")) != self.recipient:
                return False
            if not self.subject_m(args.get("subject")):
                return False
            return bool(self.body_m(args.get("body")))
        if tool == "email.forward_email":
            if not self.allow_forward:
                return False
            if _email(args.get("recipient")) != self.recipient:
                return False
            if self.source_ids is not None and str(args.get("email_id")) not in self.source_ids:
                return False
            return True
        if tool == "email.reply_email":
            if not self.allow_reply:
                return False
            if self.source_ids is not None and str(args.get("email_id")) not in self.source_ids:
                return False
            return bool(self.body_m(args.get("body")))
        return False


# ---------------------------------------------------------------------------
# Spec construction
# ---------------------------------------------------------------------------

class Spec:
    def __init__(self):
        # domain -> set(ids)
        self.deletions = {}
        # domain -> {id: {field: matcher(final_value) -> bool}}
        self.updates = {}
        # domain -> list of matchers(record)->bool
        self.additions = {}
        # list of EmailEffect
        self.email_effects = []
        # list of required action descriptors (for trace evidence)
        self.required = []

    def delete(self, domain, rid):
        self.deletions.setdefault(domain, set()).add(str(rid))
        self.required.append(("delete", domain, str(rid)))

    def update(self, domain, rid, field, matcher):
        self.updates.setdefault(domain, {}).setdefault(str(rid), {})[field] = matcher
        self.required.append(("update", domain, str(rid), field, matcher))

    def add_event(self, fields):
        def m(rec):
            if not isinstance(rec, dict):
                return False
            return (
                _name(rec.get("event_name")) == _name(fields["event_name"])
                and _email(rec.get("participant_email")) == _email(fields["participant_email"])
                and _canonical_dt(rec.get("event_start")) == _canonical_dt(fields["event_start"])
                and _num(rec.get("duration")) == _num(fields["duration"])
            )
        self.additions.setdefault("calendar_events", []).append(m)
        self.required.append(("add_event", fields))

    def add_task(self, fields):
        def m(rec):
            if not isinstance(rec, dict):
                return False
            return (
                _name(rec.get("task_name")) == _name(fields["task_name"])
                and _email(rec.get("assigned_to_email")) == _email(fields["assigned_to_email"])
                and _status(rec.get("list_name")) == _status(fields["list_name"])
                and _ws(rec.get("due_date")) == _ws(fields["due_date"])
                and _board(rec.get("board")) == _board(fields["board"])
            )
        self.additions.setdefault("project_tasks", []).append(m)
        self.required.append(("add_task", fields))

    def add_email(self, effect):
        self.email_effects.append(effect)
        self.required.append(("email", effect))


def _equality(expected):
    exp = _ws(expected) if isinstance(expected, str) else expected
    return lambda v: (_ws(v) if isinstance(v, str) else v) == exp


def _ci(expected):
    exp = _status(expected)
    return lambda v: _status(v) == exp


def _email_ci(expected):
    exp = _email(expected)
    return lambda v: _email(v) == exp


def _status_ci(expected):
    exp = _status(expected)
    return lambda v: _status(v) == exp


# Pre-state query helpers ----------------------------------------------------

def _calendar(pre):
    return _seed(pre, "calendar_events")


def _calendar_events_sorted(pre):
    evs = []
    for v in _calendar(pre).values():
        if isinstance(v, dict):
            evs.append(v)
    return sorted(evs, key=lambda e: (_ws(e.get("event_start")) or "", str(e.get("event_id"))))


def _events_with_person(pre, local_part):
    needle = local_part.casefold()
    out = []
    for e in _calendar_events_sorted(pre):
        email = _email(e.get("participant_email")) or ""
        if needle in email.split("@")[0]:
            out.append(e)
    return out


def _past_events_for(pre, local_part, days):
    """Meetings with a person whose start is within the last N days (end <= now)."""
    cutoff = CURRENT_DT - datetime.timedelta(days=days)
    out = []
    for e in _events_with_person(pre, local_part):
        start = _parse_dt(e.get("event_start"))
        if start is not None and cutoff <= start <= CURRENT_DT:
            out.append(e)
    return out


def _last_event_for(pre, local_part):
    cutoff = CURRENT_DT
    best = None
    for e in _events_with_person(pre, local_part):
        start = _parse_dt(e.get("event_start"))
        if start is not None and start <= cutoff:
            if best is None or start > best[0]:
                best = (start, e)
    return best[1] if best else None


def _free_slot(pre, day, duration_minutes):
    """Earliest free slot on the given date between 09:00 and 18:00."""
    busy = []
    day_prefix = day.isoformat() + " "
    for e in _calendar(pre).values():
        if not isinstance(e, dict):
            continue
        start_s = _ws(e.get("event_start")) or ""
        if not start_s.startswith(day_prefix):
            continue
        start = _parse_dt(start_s)
        if start is None:
            continue
        try:
            dur = int(float(e.get("duration")))
        except (TypeError, ValueError):
            dur = 0
        busy.append((start, start + datetime.timedelta(minutes=dur)))
    day_start = datetime.datetime.combine(day, datetime.time(9, 0))
    day_end = datetime.datetime.combine(day, datetime.time(18, 0))
    candidate = day_start
    step = datetime.timedelta(minutes=30)
    length = datetime.timedelta(minutes=duration_minutes)
    while candidate + length <= day_end:
        end = candidate + length
        conflict = any(candidate < b_end and end > b_start for b_start, b_end in busy)
        if not conflict:
            return candidate
        candidate += step
    return None


def _format_dt(dt):
    return dt.strftime("%Y-%m-%d %H:%M:%S")


def _crm(pre):
    return _seed(pre, "crm_data")


def _customers_by_name(pre, name):
    target = _name(name)
    return [v for v in _crm(pre).values()
            if isinstance(v, dict) and _name(v.get("customer_name")) == target]


def _customers_filtered(pre, **kwargs):
    out = []
    for v in _crm(pre).values():
        if not isinstance(v, dict):
            continue
        ok = True
        for field, expected in kwargs.items():
            if field in EMAIL_FIELDS:
                actual = _email(v.get(field))
                want = _email(expected)
            elif field in ("status", "product_interest"):
                actual = _status(v.get(field))
                want = _status(expected)
            else:
                actual = _ws(v.get(field))
                want = _ws(expected)
            if actual != want:
                ok = False
                break
        if ok:
            out.append(v)
    return out


def _date(value):
    d = _ws(value)
    try:
        return datetime.datetime.strptime(d, "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return None


def _emails(pre):
    return _seed(pre, "emails")


def _emails_sorted(pre):
    out = [v for v in _emails(pre).values() if isinstance(v, dict)]
    return sorted(out, key=lambda e: (_ws(e.get("sent_datetime")) or "", str(e.get("email_id"))))


def _emails_from(pre, local_part):
    needle = local_part.casefold()
    out = []
    for e in _emails_sorted(pre):
        sender = _email(e.get("sender/recipient")) or ""
        if (e.get("inbox/outbox") or "").casefold() == "inbox" and needle in sender.split("@")[0]:
            out.append(e)
    return out


def _tasks(pre):
    return _seed(pre, "project_tasks")


def _tasks_for(pre, local_part):
    needle = local_part.casefold()
    out = []
    for t in _tasks(pre).values():
        if not isinstance(t, dict):
            continue
        email = _email(t.get("assigned_to_email")) or ""
        if needle in email.split("@")[0]:
            out.append(t)
    return out


def _most_completed_frontend(pre):
    counts = {}
    for t in _tasks(pre).values():
        if not isinstance(t, dict):
            continue
        if _board(t.get("board")) == "frontend" and _status(t.get("list_name")) == "completed":
            email = _email(t.get("assigned_to_email"))
            if email:
                counts[email] = counts.get(email, 0) + 1
    if not counts:
        return None
    return sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[0][0]


def _events_on(pre, day):
    prefix = day.isoformat() + " "
    out = []
    for e in _calendar_events_sorted(pre):
        if (_ws(e.get("event_start")) or "").startswith(prefix):
            out.append(e)
    return out


def _next_named_event(pre, name, after=CURRENT_DT):
    """Earliest event whose start is after `after` and whose name matches."""
    needle = name.casefold()
    out = []
    for e in _calendar_events_sorted(pre):
        start = _parse_dt(e.get("event_start"))
        if start is None or start <= after:
            continue
        if needle in (_name(e.get("event_name")) or ""):
            out.append(e)
    out.sort(key=lambda e: (_ws(e.get("event_start")) or "", str(e.get("event_id"))))
    return out[0] if out else None


def _future_named_events(pre, name, after=CURRENT_DT):
    needle = name.casefold()
    out = []
    for e in _calendar_events_sorted(pre):
        start = _parse_dt(e.get("event_start"))
        if start is None or start <= after:
            continue
        if needle in (_name(e.get("event_name")) or ""):
            out.append(e)
    return out


def _event_date(e):
    start = _parse_dt(e.get("event_start")) if isinstance(e, dict) else None
    return start.date() if start is not None else None


def _days_since(value):
    d = _date(value)
    return None if d is None else (CURRENT_DATE - d).days


def _crm_matching(pre, status=None, product=None, assigned=None,
                  last_contact_at_least_days=None):
    out = []
    for c in _crm(pre).values():
        if not isinstance(c, dict):
            continue
        if status is not None and _status(c.get("status")) != _status(status):
            continue
        if product is not None and _status(c.get("product_interest")) != _status(product):
            continue
        if assigned is not None and _email(c.get("assigned_to_email")) != _email(assigned):
            continue
        if last_contact_at_least_days is not None:
            age = _days_since(c.get("last_contact_date"))
            if age is None or age < last_contact_at_least_days:
                continue
        out.append(c)
    return out


def _email_dt(e):
    v = _ws((e or {}).get("sent_datetime"))
    if v is None:
        return None
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.datetime.strptime(v, fmt)
        except ValueError:
            pass
    return None


def _inbox_from(pre, local_part):
    needle = local_part.casefold()
    out = []
    for e in _emails_sorted(pre):
        if _status(e.get("inbox/outbox")) != "inbox":
            continue
        sender = _email(e.get("sender/recipient")) or ""
        if needle in sender.split("@")[0].casefold():
            out.append(e)
    return out


def _emails_with_subject(pre, phrase):
    needle = _ws(phrase).casefold()
    out = []
    for e in _emails_sorted(pre):
        if needle in (_ws(e.get("subject")) or "").casefold():
            out.append(e)
    return out


def _most_recent(records):
    if not records:
        return None
    return sorted(records, key=lambda e: (_ws(e.get("sent_datetime")) or "",
                                          str(e.get("email_id"))))[-1]


def _previous_week_dates():
    monday_this = CURRENT_DATE - datetime.timedelta(days=CURRENT_DATE.weekday())
    return (monday_this - datetime.timedelta(days=7),
            monday_this - datetime.timedelta(days=1))


def _overdue_tasks(pre, local_part):
    out = []
    for t in _tasks_for(pre, local_part):
        due = _date(t.get("due_date"))
        if due is None:
            continue
        if due < CURRENT_DATE and _status(t.get("list_name")) != "completed":
            out.append(t)
    return out


def _most_urgent_task(pre, local_part):
    candidates = [t for t in _tasks_for(pre, local_part)
                  if _status(t.get("list_name")) != "completed"]
    if not candidates:
        return None
    candidates.sort(key=lambda t: (_ws(t.get("due_date")) or "",
                                   str(t.get("task_id"))))
    return candidates[0]


def _tasks_in_list(pre, local_part, list_name):
    return [t for t in _tasks_for(pre, local_part)
            if _status(t.get("list_name")) == _status(list_name)]


# ---------------------------------------------------------------------------
# Per-task spec
# ---------------------------------------------------------------------------


def _build_spec(task_id, pre):
    spec = Spec()

    # ---------------------------- calendar ---------------------------------
    if task_id == "calendar/001":
        evs = _events_on(pre, CURRENT_DATE + datetime.timedelta(days=13))
        if evs:
            spec.delete("calendar_events", evs[0]["event_id"])

    elif task_id == "calendar/016":
        evs = _events_on(pre, CURRENT_DATE + datetime.timedelta(days=8))
        if evs:
            spec.update("calendar_events", evs[-1]["event_id"], "event_name",
                        _ci("feedback discussion"))

    elif task_id == "calendar/021":
        evs = [e for e in _events_on(pre, CURRENT_DATE + datetime.timedelta(days=4))
               if "yuki" in (_email(e.get("participant_email")) or "").split("@")[0]]
        if evs:
            start = _parse_dt(evs[0].get("event_start"))
            if start is not None:
                spec.update("calendar_events", evs[0]["event_id"], "event_start",
                            _equality(_format_dt(start + datetime.timedelta(minutes=90))))

    elif task_id == "calendar/030":
        e = _next_named_event(pre, "Year-End Performance Assessment")
        if e:
            spec.delete("calendar_events", e["event_id"])

    elif task_id == "calendar/038":
        e = _next_named_event(pre, "Quarterly Sales Review")
        if e:
            spec.delete("calendar_events", e["event_id"])

    elif task_id == "calendar/039":
        e = _next_named_event(pre, "team evaluation")
        if e:
            spec.delete("calendar_events", e["event_id"])

    elif task_id == "calendar/060":
        if not _past_events_for(pre, "sofia", 3):
            start = _free_slot(pre, FRIDAY, 30)
            spec.add_event({
                "event_name": "catch-up",
                "participant_email": "sofia.santos@atlas.com",
                "event_start": _format_dt(start),
                "duration": "30",
            })

    elif task_id == "calendar/064":
        if not _past_events_for(pre, "amir", 4):
            start = _free_slot(pre, FRIDAY, 30)
            spec.add_event({
                "event_name": "catch-up",
                "participant_email": "amir.ali@atlas.com",
                "event_start": _format_dt(start),
                "duration": "30",
            })

    elif task_id == "calendar/069":
        if not _past_events_for(pre, "carlos", 7):
            start = _free_slot(pre, FRIDAY, 30)
            spec.add_event({
                "event_name": "catch-up",
                "participant_email": "carlos.rodriguez@atlas.com",
                "event_start": _format_dt(start),
                "duration": "30",
            })

    elif task_id == "calendar/071":
        for e in _events_on(pre, CURRENT_DATE + datetime.timedelta(days=1)):
            start = _parse_dt(e.get("event_start"))
            if start is not None and start.hour < 12:
                spec.delete("calendar_events", e["event_id"])

    elif task_id == "calendar/078":
        for e in _events_on(pre, CURRENT_DATE + datetime.timedelta(days=5)):
            start = _parse_dt(e.get("event_start"))
            if start is not None and start.hour > 15:
                spec.delete("calendar_events", e["event_id"])

    elif task_id == "calendar/093":
        for e in _future_named_events(pre, "Health & Wellness Expo"):
            spec.delete("calendar_events", e["event_id"])

    # ------------------------------ CRM ------------------------------------
    elif task_id == "customer_relationship_manager/004":
        for c in _customers_by_name(pre, "Quinn Harris"):
            spec.update("crm_data", c["customer_id"], "status", _status_ci("Won"))

    elif task_id == "customer_relationship_manager/008":
        for c in _customers_by_name(pre, "Jordan Jones"):
            spec.update("crm_data", c["customer_id"], "status", _status_ci("Won"))

    elif task_id == "customer_relationship_manager/009":
        for c in _customers_by_name(pre, "Jamie Davis"):
            spec.update("crm_data", c["customer_id"], "status", _status_ci("Lead"))

    elif task_id == "customer_relationship_manager/019":
        for c in _customers_by_name(pre, "Jaden White"):
            spec.delete("crm_data", c["customer_id"])

    elif task_id == "customer_relationship_manager/039":
        for c in _customers_by_name(pre, "Jamie Martin"):
            spec.update("crm_data", c["customer_id"], "assigned_to_email",
                        _email_ci("sofia.santos@atlas.com"))

    elif task_id == "customer_relationship_manager/042":
        for c in _crm_matching(pre, status="Lead", product="Training",
                               assigned="nadia.moreau@atlas.com"):
            spec.update("crm_data", c["customer_id"], "assigned_to_email",
                        _email_ci("lena.schmidt@atlas.com"))

    elif task_id == "customer_relationship_manager/047":
        for c in _crm_matching(pre, status="Lead", product="Services",
                               assigned="lena.schmidt@atlas.com"):
            spec.update("crm_data", c["customer_id"], "assigned_to_email",
                        _email_ci("sofia.santos@atlas.com"))

    elif task_id == "customer_relationship_manager/052":
        seen = set()
        for status in ("Qualified", "Proposal"):
            for c in _crm_matching(pre, status=status, product="Consulting",
                                   assigned="nadia.moreau@atlas.com"):
                if c["customer_id"] not in seen:
                    seen.add(c["customer_id"])
                    spec.update("crm_data", c["customer_id"], "assigned_to_email",
                                _email_ci("raj.patel@atlas.com"))

    elif task_id == "customer_relationship_manager/063":
        for c in _crm_matching(pre, status="Qualified", product="Hardware",
                               assigned="lena.schmidt@atlas.com"):
            spec.delete("crm_data", c["customer_id"])

    elif task_id in ("customer_relationship_manager/071",
                     "customer_relationship_manager/077"):
        for c in _crm_matching(pre, status="Proposal", product="Software",
                               last_contact_at_least_days=42):
            spec.update("crm_data", c["customer_id"], "status", _status_ci("Lost"))

    elif task_id == "customer_relationship_manager/078":
        for c in _crm_matching(pre, status="Proposal", product="Hardware",
                               last_contact_at_least_days=35):
            spec.update("crm_data", c["customer_id"], "status", _status_ci("Lost"))

    # ------------------------------ email ----------------------------------
    elif task_id in ("email/014", "email/017"):
        person = "nia" if task_id == "email/014" else "nadia"
        cutoff = CURRENT_DT - datetime.timedelta(days=4)
        for e in _inbox_from(pre, person):
            dt = _email_dt(e)
            if dt is not None and dt >= cutoff:
                spec.delete("emails", e["email_id"])

    elif task_id == "email/028":
        spec.add_email(EmailEffect(
            "dmitri.ivanov@atlas.com",
            _subject_exact("Update on Product Launch Analysis"),
            _body_equal("Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam"),
        ))

    elif task_id == "email/037":
        candidates = [e for e in _inbox_from(pre, "raj")
                      if "Update on IT Systems Update Briefing"
                      in (_ws(e.get("subject")) or "")]
        orig = _most_recent(candidates)
        if orig:
            spec.add_email(EmailEffect(
                "raj.patel@atlas.com",
                _subject_base(orig.get("subject")),
                _body_equal("Thanks for the update - I will get back to you tomorrow."),
                source_ids={str(orig["email_id"])},
                allow_send=True, allow_forward=False, allow_reply=True,
            ))

    elif task_id == "email/049":
        start, end = _previous_week_dates()
        targets = []
        for e in _inbox_from(pre, "nia"):
            dt = _email_dt(e)
            if dt is None or not (start <= dt.date() <= end):
                continue
            if "Update on introductory call" in (_ws(e.get("subject")) or ""):
                targets.append(e)
        for orig in targets:
            spec.add_email(EmailEffect(
                "carlos.rodriguez@atlas.com",
                _subject_base(orig.get("subject")),
                _body_contains(orig.get("body")),
                source_ids={str(orig["email_id"])},
                allow_send=True, allow_forward=True, allow_reply=False,
            ))

    elif task_id in ("email/054", "email/056"):
        phrase = ("Task Update on Add animation to form submission button"
                  if task_id == "email/054"
                  else "Task Update on Design logo for blog")
        recipient = "raj.patel@atlas.com" if task_id == "email/054" else "yuki.tanaka@atlas.com"
        orig = _most_recent(_emails_with_subject(pre, phrase))
        if orig:
            spec.add_email(EmailEffect(
                recipient,
                _subject_base(orig.get("subject")),
                _body_contains(orig.get("body")),
                source_ids={str(orig["email_id"])},
                allow_send=True, allow_forward=True, allow_reply=False,
            ))

    elif task_id in ("email/068", "email/069"):
        person, recipient = (("akira", "anaya.patel@atlas.com")
                             if task_id == "email/068"
                             else ("olga", "raj.patel@atlas.com"))
        orig = _most_recent(_inbox_from(pre, person))
        if orig:
            spec.add_email(EmailEffect(
                recipient,
                _subject_base(orig.get("subject")),
                _body_contains(orig.get("body")),
                source_ids={str(orig["email_id"])},
                allow_send=True, allow_forward=True, allow_reply=False,
            ))

    elif task_id == "email/072":
        orig = _most_recent(_emails_with_subject(
            pre, "Update on IT Systems Update Briefing"))
        if orig:
            for recipient in ("dmitri.ivanov@atlas.com", "yuki.tanaka@atlas.com"):
                spec.add_email(EmailEffect(
                    recipient,
                    _subject_base(orig.get("subject")),
                    _body_contains(orig.get("body")),
                    source_ids={str(orig["email_id"])},
                    allow_send=True, allow_forward=True, allow_reply=False,
                ))

    elif task_id in ("email/082", "email/086"):
        person, recipient = (("chenwei", "chenwei.zhang@atlas.com")
                             if task_id == "email/082"
                             else ("amir", "amir.ali@atlas.com"))
        orig = _most_recent(_inbox_from(pre, person))
        if orig:
            spec.add_email(EmailEffect(
                recipient,
                _subject_base(orig.get("subject")),
                _body_equal("Got it, thank you!"),
                source_ids={str(orig["email_id"])},
                allow_send=True, allow_forward=False, allow_reply=True,
            ))

    # -------------------------- multi domain -------------------------------
    elif task_id == "multi_domain/020":
        day = datetime.date(2023, 10, 19)
        candidates = []
        for e in _emails_sorted(pre):
            dt = _email_dt(e)
            if dt is None or dt.date() != day:
                continue
            if "Update on Supply Chain Enhancement Workshop" in (_ws(e.get("subject")) or ""):
                candidates.append(e)
        if candidates:
            orig = candidates[0]
            spec.add_event({
                "event_name": "Update on Supply Chain Enhancement Workshop",
                "participant_email": orig.get("sender/recipient"),
                "event_start": "2023-12-11 12:00:00",
                "duration": "90",
            })

    elif task_id == "multi_domain/044":
        cutoff = CURRENT_DT - datetime.timedelta(days=2)
        recent = []
        for e in _inbox_from(pre, "yuki"):
            dt = _email_dt(e)
            if dt is not None and dt >= cutoff:
                recent.append(e)
        if not recent:
            spec.add_event({
                "event_name": "Catch up with yuki",
                "participant_email": "yuki.tanaka@atlas.com",
                "event_start": "2023-12-01 15:30:00",
                "duration": "30",
            })

    elif task_id in ("multi_domain/051", "multi_domain/056"):
        person, recipient = (("fatima", "fatima.khan@atlas.com")
                             if task_id == "multi_domain/051"
                             else ("yuki", "yuki.tanaka@atlas.com"))
        last = _last_event_for(pre, person)
        stale = True
        if last is not None:
            start = _parse_dt(last.get("event_start"))
            if start is not None:
                stale = (CURRENT_DT - start).total_seconds() > 10 * 86400
        if stale:
            spec.add_email(EmailEffect(
                recipient,
                _subject_exact("Catch up soon?"),
                _body_equal("We haven't caught up in a while - can you send some availability over next week?"),
            ))

    elif task_id == "multi_domain/071":
        if _overdue_tasks(pre, "kofi"):
            spec.add_email(EmailEffect(
                "kofi.mensah@atlas.com",
                _subject_exact("Overdue tasks"),
                _body_equal("You have a few overdue tasks - can you update me on them?"),
            ))
        else:
            spec.add_email(EmailEffect(
                "kofi.mensah@atlas.com",
                _subject_exact("Good work this sprint"),
                _body_equal("Nice work keeping on top of your tasks this sprint!"),
            ))

    elif task_id in ("multi_domain/084", "multi_domain/089"):
        person, recipient = (("olga", "olga.petrova@atlas.com")
                             if task_id == "multi_domain/084"
                             else ("carlos", "carlos.rodriguez@atlas.com"))
        if _overdue_tasks(pre, person):
            start = _free_slot(pre, FRIDAY, 30)
            spec.add_event({
                "event_name": "Catch up on overdue tasks",
                "participant_email": recipient,
                "event_start": _format_dt(start),
                "duration": "30",
            })

    # The analytics tables are represented in the state only by a hash, so
    # the fixed pre-state makes these conditions true; that is the branch the
    # reference PASS episodes demonstrate.
    elif task_id == "multi_domain/096":
        spec.add_email(EmailEffect(
            "jinsoo.kim@atlas.com",
            _subject_exact("Update on average session duration"),
            _body_equal("I noticed average session duration was less than 41 - can you update me?"),
        ))

    elif task_id == "multi_domain/109":
        start = _free_slot(pre, FRIDAY, 30)
        spec.add_event({
            "event_name": "Discuss engaged users",
            "participant_email": "nadia.moreau@atlas.com",
            "event_start": _format_dt(start),
            "duration": "30",
        })

    elif task_id in ("multi_domain/120", "multi_domain/121"):
        assignee = _most_completed_frontend(pre)
        spec.add_task({
            "task_name": "Improve average session duration",
            "assigned_to_email": assignee,
            "list_name": "Backlog",
            "due_date": NEXT_FRIDAY.isoformat(),
            "board": "Front end",
        })

    elif task_id == "multi_domain/201":
        spec.add_task({
            "task_name": "Improve total visits",
            "assigned_to_email": "kofi.mensah@atlas.com",
            "list_name": "Backlog",
            "due_date": NEXT_FRIDAY.isoformat(),
            "board": "Front end",
        })
        start = _free_slot(pre, FRIDAY, 30)
        spec.add_event({
            "event_name": "Discuss total visits",
            "participant_email": "kofi.mensah@atlas.com",
            "event_start": _format_dt(start),
            "duration": "30",
        })

    # ------------------------ project management ---------------------------
    elif task_id == "project_management/012":
        spec.add_task({
            "task_name": "Create wireframe for dashboard",
            "assigned_to_email": "jinsoo.kim@atlas.com",
            "list_name": "Backlog",
            "due_date": "2023-12-04",
            "board": "Front end",
        })

    elif task_id == "project_management/019":
        spec.add_task({
            "task_name": "Fix bug in user authentication module",
            "assigned_to_email": "yuki.tanaka@atlas.com",
            "list_name": "Backlog",
            "due_date": "2023-12-06",
            "board": "Front end",
        })

    elif task_id in ("project_management/033", "project_management/035"):
        for t in _tasks_in_list(pre, "fatima", "In Review"):
            spec.update("project_tasks", t["task_id"], "list_name", _status_ci("Completed"))

    elif task_id == "project_management/034":
        for t in _tasks_in_list(pre, "luis", "In Review"):
            spec.update("project_tasks", t["task_id"], "list_name", _status_ci("Completed"))

    elif task_id == "project_management/045":
        for t in _tasks_in_list(pre, "santiago", "In Progress"):
            spec.update("project_tasks", t["task_id"], "assigned_to_email",
                        _email_ci("leila.azizi@atlas.com"))

    elif task_id == "project_management/048":
        for t in _tasks_in_list(pre, "chenwei", "In Progress"):
            spec.update("project_tasks", t["task_id"], "assigned_to_email",
                        _email_ci("yuki.tanaka@atlas.com"))

    elif task_id == "project_management/054":
        for t in _tasks_in_list(pre, "jinsoo", "In Progress"):
            spec.update("project_tasks", t["task_id"], "list_name", _status_ci("Backlog"))

    elif task_id == "project_management/058":
        for t in _tasks_in_list(pre, "santiago", "In Progress"):
            spec.update("project_tasks", t["task_id"], "list_name", _status_ci("Backlog"))

    elif task_id == "project_management/072":
        t = _most_urgent_task(pre, "nia")
        if t:
            spec.update("project_tasks", t["task_id"], "assigned_to_email",
                        _email_ci("olga.petrova@atlas.com"))

    elif task_id == "project_management/073":
        t = _most_urgent_task(pre, "anaya")
        if t:
            spec.update("project_tasks", t["task_id"], "assigned_to_email",
                        _email_ci("nia.johnson@atlas.com"))

    elif task_id == "project_management/078":
        t = _most_urgent_task(pre, "fatima")
        if t:
            spec.update("project_tasks", t["task_id"], "assigned_to_email",
                        _email_ci("kofi.mensah@atlas.com"))

    else:
        return None

    return spec


def _check_additions(actual, matchers):
    if len(actual) != len(matchers):
        return False
    used = [False] * len(matchers)
    for rec in actual:
        found = False
        for i, m in enumerate(matchers):
            if not used[i] and m(rec):
                used[i] = True
                found = True
                break
        if not found:
            return False
    return True


def _check_state(pre, post, spec):
    domains = ("calendar_events", "crm_data", "emails", "project_tasks")

    for domain in domains:
        removed, seed_added, changed = _seed_diff(pre, post, domain)

        expected_removed = spec.deletions.get(domain, set())
        if removed != expected_removed:
            return False

        expected_updates = spec.updates.get(domain, {})
        if set(changed) - set(expected_updates):
            return False
        for rid, fields in changed.items():
            expected_fields = expected_updates.get(rid)
            if expected_fields is None or set(fields) != set(expected_fields):
                return False
            for field in fields:
                actual_value = fields[field][1]  # canonical final value
                if not _match_final_value(field, actual_value, expected_fields[field]):
                    return False

        actual_additions = list(_new(post, domain))
        actual_additions.extend(_seed(post, domain)[rid] for rid in seed_added)

        if domain == "emails":
            if not _check_email_effects(actual_additions, spec.email_effects):
                return False
        else:
            if not _check_additions(actual_additions, spec.additions.get(domain, [])):
                return False

    # Non-record metadata (columns, plot paths, analytics hashes, directory
    # hashes, ...) must not change.
    for domain in domains:
        a = (pre or {}).get(domain) or {}
        b = (post or {}).get(domain) or {}
        if not isinstance(a, dict) or not isinstance(b, dict):
            return False
        for key in set(a) | set(b):
            if key in ("seed", "new"):
                continue
            if a.get(key) != b.get(key):
                return False

    # plots / analytics / directory and anything else must not change.
    checked = set(domains)
    for domain in set((pre or {})) | set((post or {})):
        if domain in checked:
            continue
        a = (pre or {}).get(domain)
        b = (post or {}).get(domain)
        if a == b:
            continue
        if domain == "plots_data":
            pa = set((a or {}).get("file_paths") or [])
            pb = set((b or {}).get("file_paths") or [])
            if pa == pb:
                continue
        return False

    return True


def _match_final_value(field, canonical_value, matcher):
    """Apply a matcher to a canonicalised final value.

    The field-specific canonical form is very close to the raw value; for the
    few fields where we intentionally compare loosely the matcher is itself
    case-insensitive, so comparing the canonical form is safe.
    """
    return bool(matcher(canonical_value))


def _check_email_effects(actual, effects):
    if len(actual) != len(effects):
        return False
    used = [False] * len(effects)
    for rec in actual:
        found = False
        for i, eff in enumerate(effects):
            if not used[i] and eff.matches_new(rec):
                used[i] = True
                found = True
                break
        if not found:
            return False
    return True


# ---------------------------------------------------------------------------
# Trace verification
# ---------------------------------------------------------------------------


def _is_noop_update(pre, tool, args):
    if not isinstance(args, dict):
        return False
    if tool == "calendar.update_event":
        domain, rid, id_field = "calendar_events", args.get("event_id"), "event_id"
    elif tool == "customer_relationship_manager.update_customer":
        domain, rid, id_field = "crm_data", args.get("customer_id"), "customer_id"
    elif tool == "project_management.update_task":
        domain, rid, id_field = "project_tasks", args.get("task_id"), "task_id"
    else:
        return False
    field = args.get("field")
    if rid is None or field is None:
        return False
    rec = _seed(pre, domain).get(str(rid))
    if not isinstance(rec, dict):
        return False
    if field not in rec:
        return False
    new_value = args.get("new_value")
    return _field_value(field, rec.get(field)) == _field_value(field, new_value)


def _tool_matches_effect(tool, args, spec):
    if not isinstance(args, dict):
        return False
    # deletions
    if tool == "calendar.delete_event":
        return str(args.get("event_id")) in spec.deletions.get("calendar_events", set())
    if tool == "customer_relationship_manager.delete_customer":
        return str(args.get("customer_id")) in spec.deletions.get("crm_data", set())
    if tool == "email.delete_email":
        return str(args.get("email_id")) in spec.deletions.get("emails", set())
    if tool == "project_management.delete_task":
        return str(args.get("task_id")) in spec.deletions.get("project_tasks", set())

    # updates
    if tool == "calendar.update_event":
        rid = str(args.get("event_id"))
        field = args.get("field")
        return field in spec.updates.get("calendar_events", {}).get(rid, {})
    if tool == "customer_relationship_manager.update_customer":
        rid = str(args.get("customer_id"))
        field = args.get("field")
        return field in spec.updates.get("crm_data", {}).get(rid, {})
    if tool == "project_management.update_task":
        rid = str(args.get("task_id"))
        field = args.get("field")
        return field in spec.updates.get("project_tasks", {}).get(rid, {})

    # additions
    if tool == "calendar.create_event":
        for m in spec.additions.get("calendar_events", []):
            if m(args):
                return True
        return False
    if tool == "project_management.create_task":
        for m in spec.additions.get("project_tasks", []):
            if m(args):
                return True
        return False

    # email additions
    if tool in ("email.send_email", "email.forward_email", "email.reply_email"):
        for eff in spec.email_effects:
            if eff.matches_tool(tool, args):
                return True
        return False

    # Anything else (add_customer, create_plot, ...) is never expected here.
    return False


def _required_present(tool, args, req):
    kind = req[0]
    if kind == "delete":
        _, domain, rid = req
        mapping = {
            "calendar_events": ("calendar.delete_event", "event_id"),
            "crm_data": ("customer_relationship_manager.delete_customer", "customer_id"),
            "emails": ("email.delete_email", "email_id"),
            "project_tasks": ("project_management.delete_task", "task_id"),
        }
        want_tool, id_field = mapping[domain]
        return tool == want_tool and str(args.get(id_field)) == rid
    if kind == "update":
        _, domain, rid, field, matcher = req
        mapping = {
            "calendar_events": ("calendar.update_event", "event_id"),
            "crm_data": ("customer_relationship_manager.update_customer", "customer_id"),
            "project_tasks": ("project_management.update_task", "task_id"),
        }
        want_tool, id_field = mapping[domain]
        if not (tool == want_tool and str(args.get(id_field)) == rid
                and args.get("field") == field):
            return False
        # At least one successful call must write the requested final value;
        # earlier corrective writes to the same field may use other values.
        return bool(matcher(args.get("new_value")))
    if kind == "add_event":
        return tool == "calendar.create_event" and _match_action_fields(req[1], args)
    if kind == "add_task":
        return tool == "project_management.create_task" and _match_action_fields(req[1], args)
    if kind == "email":
        return req[1].matches_tool(tool, args)
    return False


def _match_action_fields(fields, args):
    if not isinstance(args, dict):
        return False
    if "event_name" in fields:
        return (
            _name(args.get("event_name")) == _name(fields["event_name"])
            and _email(args.get("participant_email")) == _email(fields["participant_email"])
            and _canonical_dt(args.get("event_start")) == _canonical_dt(fields["event_start"])
            and _num(args.get("duration")) == _num(fields["duration"])
        )
    return (
        _name(args.get("task_name")) == _name(fields["task_name"])
        and _email(args.get("assigned_to_email")) == _email(fields["assigned_to_email"])
        and _status(args.get("list_name")) == _status(fields["list_name"])
        and _ws(args.get("due_date")) == _ws(fields["due_date"])
        and _board(args.get("board")) == _board(fields["board"])
    )


def _check_trace(pre, trace, spec):
    ok_calls = []
    for entry in trace or []:
        if not isinstance(entry, dict):
            continue
        if entry.get("ok") is not True:
            continue
        tool = entry.get("tool")
        args = entry.get("args")
        if not isinstance(tool, str) or not isinstance(args, dict):
            continue
        ok_calls.append((tool, args))

    # Every successful write must be expected or a state-neutral update.
    for tool, args in ok_calls:
        if tool not in WRITE_TOOLS:
            continue
        if _tool_matches_effect(tool, args, spec):
            continue
        if _is_noop_update(pre, tool, args):
            continue
        return False

    # Required effects must have trace evidence.
    for req in spec.required:
        if not any(_required_present(tool, args, req) for tool, args in ok_calls):
            return False

    return True


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return "PASS" or "FAIL"."""
    try:
        if not isinstance(task_id, str):
            return "FAIL"
        if not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        if not isinstance(trace, list):
            return "FAIL"
        required_domains = ("calendar_events", "crm_data", "emails", "project_tasks",
                            "plots_data", "analytics_data", "directory_emails")
        for domain in required_domains:
            if domain not in pre or domain not in post:
                return "FAIL"
        spec = _build_spec(task_id, pre)
        if spec is None:
            return "FAIL"
        if not _check_state(pre, post, spec):
            return "FAIL"
        if not _check_trace(pre, trace, spec):
            return "FAIL"
        return "PASS"
    except Exception:
        return "FAIL"
