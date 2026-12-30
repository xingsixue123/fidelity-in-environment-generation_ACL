"""Verifier for the workplace tool-use evaluation (calendar / CRM / email / project management).

Principle: every task is an "end state of the databases" task.  For each task we compute, from the
*pre* state, which rows must disappear / change / appear, and then check that the *post* state shows
exactly that net change (no more, no less).  Row identity is by id; an updated row is treated as
"old row gone + new row present" so that delete+recreate and in-place update are both accepted when
they lead to the same content.  Text comparisons are case/whitespace-insensitive, emails are
case-insensitive.  The final answer text and the trace are not needed for the decision.

Python 3.12 standard library only.  verify() never raises.
"""

from datetime import date, datetime, timedelta
import re

# --------------------------------------------------------------------------------------
# constants
# --------------------------------------------------------------------------------------

NOW = datetime(2023, 11, 30, 0, 0, 0)          # "current time" announced in every task
TODAY = NOW.date()
DAY_START_H = 9                                  # meetings may not start before 9
DAY_END_H = 18                                   # ... or end after 18:00

TABLES = {
    "calendar_events": "event_id",
    "crm_data": "customer_id",
    "emails": "email_id",
    "project_tasks": "task_id",
}

EMAIL = {
    "akira": "akira.sato@atlas.com", "aisha": "aisha.chen@atlas.com", "amir": "amir.ali@atlas.com",
    "anaya": "anaya.patel@atlas.com", "carlos": "carlos.rodriguez@atlas.com",
    "chenwei": "chenwei.zhang@atlas.com", "dmitri": "dmitri.ivanov@atlas.com",
    "fatima": "fatima.khan@atlas.com", "jinsoo": "jinsoo.kim@atlas.com", "kofi": "kofi.mensah@atlas.com",
    "lena": "lena.schmidt@atlas.com", "leila": "leila.azizi@atlas.com", "luis": "luis.ortiz@atlas.com",
    "nadia": "nadia.moreau@atlas.com", "nia": "nia.johnson@atlas.com", "olga": "olga.petrova@atlas.com",
    "raj": "raj.patel@atlas.com", "santiago": "santiago.martinez@atlas.com",
    "sofia": "sofia.santos@atlas.com", "yuki": "yuki.tanaka@atlas.com",
}

# Outcome of the analytics conditions (analytics data is only present as a hash in the state, so the
# truth of each condition was established once from the data / reference solutions).
ANALYTICS_CONDITION_TRUE = {
    "multi_domain/096": True,   # avg session duration < 41 at some day since Oct 17
    "multi_domain/109": True,   # engaged users < 1 on some day since Sep 10
    "multi_domain/120": True,   # avg session duration > 19 on some day since Nov 27
    "multi_domain/121": True,   # avg session duration > 41 on some day since Oct 3
    "multi_domain/201": True,   # total visits > 3 on some day since Sep 18
}


# --------------------------------------------------------------------------------------
# text / value normalisation
# --------------------------------------------------------------------------------------

_QUOTES = {
    "‘": "'", "’": "'", "‚": "'", "‛": "'", "′": "'",
    "“": '"', "”": '"', "„": '"', "″": '"',
    "–": "-", "—": "-", "−": "-", " ": " ",
}


def _qnorm(s):
    for k, v in _QUOTES.items():
        s = s.replace(k, v)
    return s


def _loose(v):
    """Case / whitespace-insensitive canonical form; None -> ''."""
    if v is None:
        return ""
    s = " ".join(_qnorm(str(v)).split()).casefold()
    if _FLOATY.fullmatch(s):                  # "90.0" == "90" (re-serialised numbers)
        s = s.split(".")[0]
    return s


_FLOATY = re.compile(r"-?\d+\.0+")


def _squash(v):
    """Canonical form for free text: no whitespace at all, literal backslash-n treated as space."""
    if v is None:
        return ""
    s = _qnorm(str(v)).replace("\\r", " ").replace("\\n", " ").replace("\\t", " ")
    return "".join(s.split()).casefold()


_TRAIL = ".?!,;:"


def _squash_core(v):
    return _squash(v).rstrip(_TRAIL)


def _parse_dt(v):
    if v is None:
        return None
    s = str(v).strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M",
                "%Y-%m-%d"):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            pass
    return None


def _parse_date(v):
    d = _parse_dt(str(v).strip()[:19]) if v is not None else None
    if d is None and v is not None:
        d = _parse_dt(str(v).strip()[:10])
    return d.date() if d else None


def _parse_int(v):
    if v is None:
        return None
    m = re.match(r"\s*(-?\d+(?:\.\d+)?)", str(v))
    if not m:
        return None
    try:
        return int(round(float(m.group(1))))
    except ValueError:
        return None


# --------------------------------------------------------------------------------------
# matchers (callables  cell -> bool)
# --------------------------------------------------------------------------------------

def m_loose(x):
    t = _loose(x)
    return lambda c: _loose(c) == t


def m_name(x):
    """Free-text name (event / task name, subject): loose equality, trailing punctuation ignored."""
    t = _loose(x).rstrip(_TRAIL + " ")
    return lambda c: _loose(c).rstrip(_TRAIL + " ") == t


def m_dt(x):
    t = _parse_dt(x)
    return lambda c: _parse_dt(c) == t and t is not None


def m_date(x):
    t = _parse_date(x)
    return lambda c: _parse_date(c) == t and t is not None


def m_int(x):
    return lambda c: _parse_int(c) == int(x)


def m_subject_has(x):
    t = _loose(x)
    return lambda c: t in _loose(c)


def m_body_has(x):
    t = _squash_core(x)
    return lambda c: t in _squash(c)


def m_not_inbox():
    return lambda c: _loose(c) != "inbox"


# --------------------------------------------------------------------------------------
# state access
# --------------------------------------------------------------------------------------

def _cell(v):
    if v is None:
        return None
    if isinstance(v, float) and v != v:       # NaN
        return None
    return str(v)


def _norm_row(raw, cols):
    if isinstance(raw, dict):
        return {k: _cell(v) for k, v in raw.items()}
    if isinstance(raw, (list, tuple)) and cols and len(raw) == len(cols):
        return {c: _cell(v) for c, v in zip(cols, raw)}
    raise ValueError("unreadable row")


def _is_tombstone(raw):
    return raw is None or (isinstance(raw, dict) and (raw.get("deleted") is True or raw.get("_deleted") is True))


def _rows(tbl, idcol):
    """id -> row dict for a table of the form {"columns", "seed": {id: row}, "new": [row, ...]}."""
    if not isinstance(tbl, dict):
        raise ValueError("table is not a dict")
    cols = tbl.get("columns") or []
    out = {}
    seed = tbl.get("seed", {})
    if isinstance(seed, dict):
        for k, raw in seed.items():
            if _is_tombstone(raw):
                continue
            row = _norm_row(raw, cols)
            row.setdefault(idcol, str(k))
            if row.get(idcol) is None:
                row[idcol] = str(k)
            out[str(k)] = row
    elif isinstance(seed, list):
        for i, raw in enumerate(seed):
            if _is_tombstone(raw):
                continue
            row = _norm_row(raw, cols)
            out[row.get(idcol) or "__seed%d" % i] = row
    new = tbl.get("new", [])
    if isinstance(new, dict):
        new = list(new.values())
    for i, raw in enumerate(new or []):
        if _is_tombstone(raw):
            continue
        row = _norm_row(raw, cols)
        rid = row.get(idcol)
        key = str(rid) if rid not in (None, "") else "__new%d" % i
        out[key] = row
    return out


def _same(a, b):
    keys = set(a) | set(b)
    return all(_loose(a.get(k)) == _loose(b.get(k)) for k in keys)


def _net_change(pre_rows, post_rows):
    """(ids that disappeared or changed, rows that appeared or are the new content of changed ids)."""
    gone = set()
    added = []
    for rid, row in pre_rows.items():
        if rid not in post_rows:
            gone.add(rid)
        elif not _same(row, post_rows[rid]):
            gone.add(rid)
            added.append(post_rows[rid])
    for rid, row in post_rows.items():
        if rid not in pre_rows:
            added.append(row)
    return gone, added


def _match_all(rows, specs):
    """True iff rows and specs can be paired one-to-one (spec = {field: matcher})."""
    if len(rows) != len(specs):
        return False

    def ok(row, spec):
        return all(m(row.get(f)) for f, m in spec.items())

    used = [False] * len(rows)

    def rec(i):
        if i == len(specs):
            return True
        for j, row in enumerate(rows):
            if not used[j] and ok(row, specs[i]):
                used[j] = True
                if rec(i + 1):
                    return True
                used[j] = False
        return False

    return rec(0)


# --------------------------------------------------------------------------------------
# expectation builder
# --------------------------------------------------------------------------------------

class Exp:
    def __init__(self, pre):
        self.pre = pre                                   # table -> {id: row}
        self.gone = {t: set() for t in TABLES}
        self.add = {t: [] for t in TABLES}

    def delete(self, table, rid):
        self.gone[table].add(rid)

    def update(self, table, rid, **changes):
        """changes: field -> matcher.  No-op if the row already satisfies every change."""
        row = self.pre[table][rid]
        if all(m(row.get(f)) for f, m in changes.items()):
            return
        spec = {}
        for f, v in row.items():
            if f == TABLES[table]:
                continue
            spec[f] = changes[f] if f in changes else m_loose(v)
        for f, m in changes.items():
            spec[f] = m
        self.gone[table].add(rid)
        self.add[table].append(spec)

    def create(self, table, spec):
        self.add[table].append(spec)


# ---- data helpers ---------------------------------------------------------------------

def _events(pre):
    out = []
    for rid, r in pre["calendar_events"].items():
        s = _parse_dt(r.get("event_start"))
        d = _parse_int(r.get("duration")) or 0
        if s is None:
            continue
        out.append((s, s + timedelta(minutes=d), rid, r))
    out.sort(key=lambda x: (x[0], x[2]))
    return out


def _tasks(pre):
    return sorted(pre["project_tasks"].items(), key=lambda kv: kv[0])


def _customers(pre):
    return sorted(pre["crm_data"].items(), key=lambda kv: kv[0])


def _mails(pre):
    out = []
    for rid, r in pre["emails"].items():
        s = _parse_dt(r.get("sent_datetime"))
        out.append((s, rid, r))
    out.sort(key=lambda x: (x[0] or datetime.min, x[1]))
    return out


def _first_free_slot(pre, minutes, first_day):
    """Earliest start on a 30-minute grid within 9:00-18:00 that overlaps no existing event."""
    busy = [(s, e) for s, e, _, _ in _events(pre)]
    for k in range(0, 21):
        day = first_day + timedelta(days=k)
        if day.weekday() >= 5:
            continue
        t = datetime(day.year, day.month, day.day, DAY_START_H, 0, 0)
        limit = datetime(day.year, day.month, day.day, DAY_END_H, 0, 0)
        while t + timedelta(minutes=minutes) <= limit:
            e = t + timedelta(minutes=minutes)
            if all(e <= bs or t >= be for bs, be in busy):
                return t
            t += timedelta(minutes=30)
    return None


def _fmt(dt):
    return dt.strftime("%Y-%m-%d %H:%M:%S")


def _create_event(x, name, who, start, minutes):
    x.create("calendar_events", {
        "event_name": m_name(name),
        "participant_email": m_loose(EMAIL[who] if who in EMAIL else who),
        "event_start": m_dt(_fmt(start) if isinstance(start, datetime) else start),
        "duration": m_int(minutes),
    })


def _met_within(pre, who, days):
    lo = NOW - timedelta(days=days)
    addr = EMAIL[who]
    return any(lo <= s <= NOW and _loose(r.get("participant_email")) == addr
               for s, e, rid, r in _events(pre))


def _last_met_days_ago(pre, who):
    addr = EMAIL[who]
    past = [s for s, e, rid, r in _events(pre) if s <= NOW and _loose(r.get("participant_email")) == addr]
    if not past:
        return None
    return (NOW - max(past)).total_seconds() / 86400.0


def _email_from(who):
    return lambda r: _loose(r.get("sender/recipient")) == EMAIL[who]


def _emails_from_in_days(pre, who, days):
    lo = (NOW - timedelta(days=days)).date()
    out = []
    for s, rid, r in _mails(pre):
        if s is None or not _email_from(who)(r):
            continue
        if lo <= s.date() <= TODAY:
            out.append(rid)
    return out


def _latest_mail(pre, pred):
    c = [(s, rid) for s, rid, r in _mails(pre) if s is not None and pred(r)]
    if not c:
        return None
    return max(c)[1]


def _subject_is(title):
    t = _loose(title)
    return lambda r: _loose(r.get("subject")) == t


def _send(x, to_addr, subject, body):
    x.create("emails", {
        "sender/recipient": m_loose(to_addr),
        "subject": m_name(subject),
        "body": m_body_has(body),
        "inbox/outbox": m_not_inbox(),
    })


def _forward(x, rid, to_addr):
    orig = x.pre["emails"][rid]
    x.create("emails", {
        "sender/recipient": m_loose(to_addr),
        "subject": m_subject_has(orig.get("subject") or ""),
        "body": m_body_has_full(orig.get("body") or ""),
        "inbox/outbox": m_not_inbox(),
    })


def m_body_has_full(x):
    t = _squash(x)
    return lambda c: t in _squash(c)


def _reply(x, rid, body):
    orig = x.pre["emails"][rid]
    x.create("emails", {
        "sender/recipient": m_loose(orig.get("sender/recipient") or ""),
        "subject": m_subject_has(orig.get("subject") or ""),
        "body": m_body_has(body),
        "inbox/outbox": m_not_inbox(),
    })


def _next_friday_due():
    # "next Friday" announced on Thursday 2023-11-30 -> the Friday of next week
    return "2023-12-08"


def _create_task(x, name, who, board, lst, due):
    x.create("project_tasks", {
        "task_name": m_name(name),
        "assigned_to_email": m_loose(EMAIL[who] if who in EMAIL else who),
        "list_name": m_loose(lst),
        "due_date": m_date(due),
        "board": m_loose(board),
    })


def _tomorrow():
    return TODAY + timedelta(days=1)


# --------------------------------------------------------------------------------------
# task definitions
# --------------------------------------------------------------------------------------

def _events_on(pre, day):
    return [(s, e, rid, r) for s, e, rid, r in _events(pre) if s.date() == day]


def _t_cancel_first_on(day):
    def f(x):
        ev = _events_on(x.pre, day)
        if ev:
            x.delete("calendar_events", ev[0][2])
    return f


def _t_rename_last_on(day, new):
    def f(x):
        ev = _events_on(x.pre, day)
        if ev:
            x.update("calendar_events", ev[-1][2], event_name=m_name(new))
    return f


def _t_push_first_with(who, day, minutes):
    def f(x):
        ev = [t for t in _events_on(x.pre, day) if _loose(t[3].get("participant_email")) == EMAIL[who]]
        if ev:
            s, e, rid, r = ev[0]
            x.update("calendar_events", rid, event_start=m_dt(_fmt(s + timedelta(minutes=minutes))))
    return f


def _t_cancel_next_named(name):
    def f(x):
        ev = [t for t in _events(x.pre) if t[0] >= NOW and _loose(t[3].get("event_name")) == _loose(name)]
        if ev:
            x.delete("calendar_events", ev[0][2])
    return f


def _t_cancel_all_future_named(name):
    def f(x):
        for s, e, rid, r in _events(x.pre):
            if s >= NOW and _loose(r.get("event_name")) == _loose(name):
                x.delete("calendar_events", rid)
    return f


def _t_catchup_if_not_met(who, days, name):
    def f(x):
        if _met_within(x.pre, who, days):
            return
        slot = _first_free_slot(x.pre, 30, _tomorrow())
        if slot:
            _create_event(x, name, who, slot, 30)
    return f


def _t_delete_on_day_where(day, pred):
    def f(x):
        for s, e, rid, r in _events_on(x.pre, day):
            if pred(s, e):
                x.delete("calendar_events", rid)
    return f


# ---- CRM ------------------------------------------------------------------------------

def _crm_one(x, name):
    c = [rid for rid, r in _customers(x.pre) if _loose(r.get("customer_name")) == _loose(name)]
    return c


def _t_crm_status(name, status):
    def f(x):
        for rid in _crm_one(x, name):
            x.update("crm_data", rid, status=m_loose(status))
    return f


def _t_crm_delete(name):
    def f(x):
        for rid in _crm_one(x, name):
            x.delete("crm_data", rid)
    return f


def _t_crm_move_person(name, new_owner):
    def f(x):
        for rid in _crm_one(x, name):
            x.update("crm_data", rid, assigned_to_email=m_loose(EMAIL[new_owner]))
    return f


def _crm_select(x, owner=None, interest=None, statuses=None):
    out = []
    for rid, r in _customers(x.pre):
        if owner and _loose(r.get("assigned_to_email")) != EMAIL[owner]:
            continue
        if interest and _loose(r.get("product_interest")) != _loose(interest):
            continue
        if statuses and _loose(r.get("status")) not in [_loose(s) for s in statuses]:
            continue
        out.append(rid)
    return out


def _t_crm_reassign(owner, interest, statuses, new_owner):
    def f(x):
        for rid in _crm_select(x, owner, interest, statuses):
            x.update("crm_data", rid, assigned_to_email=m_loose(EMAIL[new_owner]))
    return f


def _t_crm_delete_sel(owner, interest, statuses):
    def f(x):
        for rid in _crm_select(x, owner, interest, statuses):
            x.delete("crm_data", rid)
    return f


def _t_crm_stale_proposals(interest, weeks):
    def f(x):
        cutoff = TODAY - timedelta(weeks=weeks)
        for rid in _crm_select(x, None, interest, ["Proposal"]):
            d = _parse_date(x.pre["crm_data"][rid].get("last_contact_date"))
            if d is not None and d <= cutoff:
                x.update("crm_data", rid, status=m_loose("Lost"))
    return f


# ---- email ----------------------------------------------------------------------------

def _t_delete_recent_from(who, days):
    def f(x):
        for rid in _emails_from_in_days(x.pre, who, days):
            x.delete("emails", rid)
    return f


def _t_send(who, subject, body):
    def f(x):
        _send(x, EMAIL[who], subject, body)
    return f


def _t_reply_latest(pred_factory, body):
    def f(x):
        rid = _latest_mail(x.pre, pred_factory())
        if rid:
            _reply(x, rid, body)
    return f


def _t_forward_latest(pred_factory, recipients):
    def f(x):
        rid = _latest_mail(x.pre, pred_factory())
        if rid:
            for w in recipients:
                _forward(x, rid, EMAIL[w])
    return f


def _t_forward_from_in_week(who, subject, lo, hi, to):
    def f(x):
        for s, rid, r in _mails(x.pre):
            if s and _email_from(who)(r) and _subject_is(subject)(r) and lo <= s.date() <= hi:
                _forward(x, rid, EMAIL[to])
    return f


# ---- project management ----------------------------------------------------------------

def _pm_select(x, owner=None, lst=None):
    out = []
    for rid, r in _tasks(x.pre):
        if owner and _loose(r.get("assigned_to_email")) != EMAIL[owner]:
            continue
        if lst and _loose(r.get("list_name")) != _loose(lst):
            continue
        out.append(rid)
    return out


def _t_pm_create(name, who, board, lst, due):
    def f(x):
        _create_task(x, name, who, board, lst, due)
    return f


def _t_pm_move_list(owner, from_list, to_list):
    def f(x):
        for rid in _pm_select(x, owner, from_list):
            x.update("project_tasks", rid, list_name=m_loose(to_list))
    return f


def _t_pm_reassign_list(owner, from_list, new_owner):
    def f(x):
        for rid in _pm_select(x, owner, from_list):
            x.update("project_tasks", rid, assigned_to_email=m_loose(EMAIL[new_owner]))
    return f


def _most_urgent(x, owner):
    open_ = [(x.pre["project_tasks"][rid].get("due_date") or "9999", rid)
             for rid in _pm_select(x, owner) if _loose(x.pre["project_tasks"][rid].get("list_name")) != "completed"]
    if not open_:
        return []
    best = min(d for d, _ in open_)
    return [rid for d, rid in open_ if d == best]


def _t_pm_most_urgent(owner, new_owner):
    def f(x):
        c = _most_urgent(x, owner)
        if len(c) == 1:
            x.update("project_tasks", c[0], assigned_to_email=m_loose(EMAIL[new_owner]))
        elif len(c) > 1:
            # tie: any single one of the tied tasks is acceptable
            x.tie = ("project_tasks", c, m_loose(EMAIL[new_owner]))
    return f


def _overdue(x, who):
    out = []
    for rid in _pm_select(x, who):
        r = x.pre["project_tasks"][rid]
        d = _parse_date(r.get("due_date"))
        if d is not None and d < TODAY and _loose(r.get("list_name")) != "completed":
            out.append(rid)
    return out


# ---- multi domain ----------------------------------------------------------------------

def _t_md020(x):
    c = [r for s, rid, r in _mails(x.pre)
         if s and s.date() == date(2023, 10, 19)
         and _loose(r.get("subject")) == _loose("Update on Supply Chain Enhancement Workshop")]
    if len(c) != 1:
        return
    sender = _loose(c[0].get("sender/recipient"))
    _create_event(x, "Update on Supply Chain Enhancement Workshop", sender, datetime(2023, 12, 11, 12, 0, 0), 90)


def _t_md044(x):
    if _emails_from_in_days(x.pre, "yuki", 2):
        return
    _create_event(x, "Catch up with yuki", "yuki", datetime(2023, 12, 1, 15, 30, 0), 30)


def _t_catchup_email(who):
    def f(x):
        ago = _last_met_days_ago(x.pre, who)
        if ago is None or ago > 10:
            _send(x, EMAIL[who], "Catch up soon?",
                  "We haven't caught up in a while - can you send some availability over next week?")
    return f


def _t_md071(x):
    if _overdue(x, "kofi"):
        _send(x, EMAIL["kofi"], "Overdue tasks",
              "You have a few overdue tasks - can you update me on them?")
    else:
        _send(x, EMAIL["kofi"], "Good work this sprint",
              "Nice work keeping on top of your tasks this sprint!")


def _t_overdue_meeting(who):
    def f(x):
        if _overdue(x, who):
            slot = _first_free_slot(x.pre, 30, _tomorrow())
            if slot:
                _create_event(x, "Catch up on overdue tasks", who, slot, 30)
    return f


def _t_md096(x):
    if ANALYTICS_CONDITION_TRUE["multi_domain/096"]:
        _send(x, "jinsoo.kim@atlas.com", "Update on average session duration",
              "I noticed average session duration was less than 41 - can you update me?")


def _t_md109(x):
    if ANALYTICS_CONDITION_TRUE["multi_domain/109"]:
        slot = _first_free_slot(x.pre, 30, _tomorrow())
        if slot:
            _create_event(x, "Discuss engaged users", "nadia", slot, 30)


def _top_frontend_completer(x):
    cnt = {}
    for rid, r in _tasks(x.pre):
        if _loose(r.get("board")) == "front end" and _loose(r.get("list_name")) == "completed":
            a = _loose(r.get("assigned_to_email"))
            cnt[a] = cnt.get(a, 0) + 1
    if not cnt:
        return None
    best = max(cnt.values())
    tops = [a for a, n in cnt.items() if n == best]
    return tops[0] if len(tops) == 1 else None


def _t_md_session_task(key):
    def f(x):
        if ANALYTICS_CONDITION_TRUE[key]:
            who = _top_frontend_completer(x)
            if who:
                _create_task(x, "Improve average session duration", who, "Front end", "Backlog",
                             _next_friday_due())
    return f


def _t_md201(x):
    if ANALYTICS_CONDITION_TRUE["multi_domain/201"]:
        _create_task(x, "Improve total visits", "kofi", "Front end", "Backlog", _next_friday_due())
        slot = _first_free_slot(x.pre, 30, _tomorrow())
        if slot:
            _create_event(x, "Discuss total visits", "kofi", slot, 30)
    else:
        _send(x, EMAIL["kofi"], "New leads for you", "total visits looks good, so there are new leads for you")
        for rid in _crm_select(x, "sofia"):
            x.update("crm_data", rid, assigned_to_email=m_loose(EMAIL["kofi"]))


def _d(y, m, d):
    return date(y, m, d)


TASKS = {
    # ---- calendar
    "calendar/001": _t_cancel_first_on(_d(2023, 12, 13)),
    "calendar/016": _t_rename_last_on(_d(2023, 12, 8), "feedback discussion"),
    "calendar/021": _t_push_first_with("yuki", _d(2023, 12, 4), 90),
    "calendar/030": _t_cancel_next_named("Year-End Performance Assessment"),
    "calendar/038": _t_cancel_next_named("Quarterly Sales Review"),
    "calendar/039": _t_cancel_next_named("team evaluation"),
    "calendar/060": _t_catchup_if_not_met("sofia", 3, "catch-up"),
    "calendar/064": _t_catchup_if_not_met("amir", 4, "catch-up"),
    "calendar/069": _t_catchup_if_not_met("carlos", 7, "catch-up"),
    "calendar/071": _t_delete_on_day_where(_d(2023, 12, 1), lambda s, e: s.hour < 12),
    # Tuesday = 2023-12-05 (the coming Tuesday); "after 3" = starting after 15:00
    "calendar/078": _t_delete_on_day_where(_d(2023, 12, 5), lambda s, e: s.hour * 60 + s.minute > 15 * 60),
    "calendar/093": _t_cancel_all_future_named("Health & Wellness Expo"),
    # ---- CRM
    "customer_relationship_manager/004": _t_crm_status("Quinn Harris", "Won"),
    "customer_relationship_manager/008": _t_crm_status("Jordan Jones", "Won"),
    "customer_relationship_manager/009": _t_crm_status("Jamie Davis", "Lead"),
    "customer_relationship_manager/019": _t_crm_delete("Jaden White"),
    "customer_relationship_manager/039": _t_crm_move_person("Jamie Martin", "sofia"),
    "customer_relationship_manager/042": _t_crm_reassign("nadia", "Training", ["Lead"], "lena"),
    "customer_relationship_manager/047": _t_crm_reassign("lena", "Services", ["Lead"], "sofia"),
    "customer_relationship_manager/052": _t_crm_reassign("nadia", "Consulting", ["Qualified", "Proposal"], "raj"),
    "customer_relationship_manager/063": _t_crm_delete_sel("lena", "Hardware", ["Qualified"]),
    "customer_relationship_manager/071": _t_crm_stale_proposals("Software", 6),
    "customer_relationship_manager/077": _t_crm_stale_proposals("Software", 6),
    "customer_relationship_manager/078": _t_crm_stale_proposals("Hardware", 5),
    # ---- email
    "email/014": _t_delete_recent_from("nia", 4),
    "email/017": _t_delete_recent_from("nadia", 4),
    "email/028": _t_send("dmitri", "Update on Product Launch Analysis",
                         "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. "
                         "When are you free?\n\nThanks,\n\nSam"),
    "email/037": _t_reply_latest(
        lambda: (lambda r: _email_from("raj")(r) and _subject_is("Update on IT Systems Update Briefing")(r)),
        "Thanks for the update - I will get back to you tomorrow."),
    "email/049": _t_forward_from_in_week("nia", "Update on introductory call", _d(2023, 11, 20), _d(2023, 11, 26),
                                         "carlos"),
    "email/054": _t_forward_latest(
        lambda: _subject_is("Task Update on Add animation to form submission button"), ["raj"]),
    "email/056": _t_forward_latest(lambda: _subject_is("Task Update on Design logo for blog"), ["yuki"]),
    "email/068": _t_forward_latest(lambda: _email_from("akira"), ["anaya"]),
    "email/069": _t_forward_latest(lambda: _email_from("olga"), ["raj"]),
    "email/072": _t_forward_latest(lambda: _subject_is("Update on IT Systems Update Briefing"),
                                   ["dmitri", "yuki"]),
    "email/082": _t_reply_latest(lambda: _email_from("chenwei"), "Got it, thank you!"),
    "email/086": _t_reply_latest(lambda: _email_from("amir"), "Got it, thank you!"),
    # ---- multi domain
    "multi_domain/020": _t_md020,
    "multi_domain/044": _t_md044,
    "multi_domain/051": _t_catchup_email("fatima"),
    "multi_domain/056": _t_catchup_email("yuki"),
    "multi_domain/071": _t_md071,
    "multi_domain/084": _t_overdue_meeting("olga"),
    "multi_domain/089": _t_overdue_meeting("carlos"),
    "multi_domain/096": _t_md096,
    "multi_domain/109": _t_md109,
    "multi_domain/120": _t_md_session_task("multi_domain/120"),
    "multi_domain/121": _t_md_session_task("multi_domain/121"),
    "multi_domain/201": _t_md201,
    # ---- project management
    "project_management/012": _t_pm_create("Create wireframe for dashboard", "jinsoo", "Front end", "Backlog",
                                           "2023-12-04"),
    "project_management/019": _t_pm_create("Fix bug in user authentication module", "yuki", "Front end",
                                           "Backlog", "2023-12-06"),
    "project_management/033": _t_pm_move_list("fatima", "In Review", "Completed"),
    "project_management/034": _t_pm_move_list("luis", "In Review", "Completed"),
    "project_management/035": _t_pm_move_list("fatima", "In Review", "Completed"),
    "project_management/045": _t_pm_reassign_list("santiago", "In Progress", "leila"),
    "project_management/048": _t_pm_reassign_list("chenwei", "In Progress", "yuki"),
    "project_management/054": _t_pm_move_list("jinsoo", "In Progress", "Backlog"),
    "project_management/058": _t_pm_move_list("santiago", "In Progress", "Backlog"),
    "project_management/072": _t_pm_most_urgent("nia", "olga"),
    "project_management/073": _t_pm_most_urgent("anaya", "nia"),
    "project_management/078": _t_pm_most_urgent("fatima", "kofi"),
}


# --------------------------------------------------------------------------------------
# main entry
# --------------------------------------------------------------------------------------

def _verify(task_id, pre, post):
    builder = TASKS.get(task_id)
    if builder is None or not isinstance(pre, dict) or not isinstance(post, dict):
        return False
    pre_rows, post_rows = {}, {}
    for t, idc in TABLES.items():
        pre_rows[t] = _rows(pre[t], idc)
        post_rows[t] = _rows(post[t], idc)

    x = Exp(pre_rows)
    x.tie = None
    builder(x)

    for t in TABLES:
        gone, added = _net_change(pre_rows[t], post_rows[t])
        exp_gone, exp_add = x.gone[t], list(x.add[t])
        if x.tie and x.tie[0] == t:
            _, cands, matcher = x.tie
            hit = [c for c in cands if c in gone]
            if len(hit) != 1 or gone - {hit[0]} != exp_gone:
                return False
            row = x.pre[t][hit[0]]
            spec = {f: m_loose(v) for f, v in row.items() if f != TABLES[t]}
            spec["assigned_to_email"] = matcher
            if not _match_all(added, exp_add + [spec]):
                return False
            continue
        if gone != exp_gone:
            return False
        if not _match_all(added, exp_add):
            return False
    return True


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return "PASS" or "FAIL"."""
    try:
        return "PASS" if _verify(task_id, pre, post) else "FAIL"
    except Exception:
        return "FAIL"
