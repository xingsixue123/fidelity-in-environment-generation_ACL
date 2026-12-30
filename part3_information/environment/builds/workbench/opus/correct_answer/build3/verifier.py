"""Outcome verifier for the workplace environment.

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

Grading is on the end state of the workplace databases (calendar, CRM, email, project
tasks).  For every task the expected end state is derived from `pre` (so it follows the
data, not hard-coded IDs), then compared with `post`:

* every table is compared as a multiset of records with IDs ignored and values normalised
  (emails/enums case-insensitive, names compared on their alphanumeric words, ...), so a
  delete+recreate that yields the same record is as good as an in-place update;
* records the agent had to create (events, tasks, outgoing emails) are matched one-to-one
  against expectation specs that may use predicates (e.g. "body contains the requested text",
  "body contains the forwarded email's body");
* anything else that changed (extra emails, extra deletions, ...) makes the episode FAIL.
Plots (analytics.create_plot) are ignored.  The trace and the final answer are not needed
for the decision (PASS is defined on the end state).
See DECISIONS.md.
"""
from __future__ import annotations

import datetime as _dt
import os
import re
import sys
from collections import Counter

_HERE = os.path.dirname(os.path.abspath(__file__))

DEFAULT_NOW = _dt.datetime(2023, 11, 30, 0, 0, 0)

# Branch outcomes of the analytics conditions in case env.py cannot be imported
# (they agree with the synthetic analytics data shipped in env.py).
_ANALYTICS_FALLBACK = {
    ("average_session_duration", "<", 41.0, "2023-10-17"): True,
    ("engaged_users", "<", 1.0, "2023-09-10"): True,
    ("average_session_duration", ">", 19.0, "2023-11-27"): True,
    ("average_session_duration", ">", 41.0, "2023-10-03"): True,
    ("total_visits", ">", 3.0, "2023-09-18"): True,
}

DIRECTORY = [
    "aisha.chen@atlas.com", "akira.sato@atlas.com", "amir.ali@atlas.com",
    "anaya.patel@atlas.com", "carlos.rodriguez@atlas.com", "chenwei.zhang@atlas.com",
    "dmitri.ivanov@atlas.com", "fatima.khan@atlas.com", "jinsoo.kim@atlas.com",
    "kofi.mensah@atlas.com", "leila.azizi@atlas.com", "lena.schmidt@atlas.com",
    "luis.ortiz@atlas.com", "nadia.moreau@atlas.com", "nia.johnson@atlas.com",
    "olga.petrova@atlas.com", "raj.patel@atlas.com", "santiago.martinez@atlas.com",
    "sofia.santos@atlas.com", "yuki.tanaka@atlas.com",
]

TABLES = {
    "calendar_events": "event_id",
    "crm_data": "customer_id",
    "emails": "email_id",
    "project_tasks": "task_id",
}


# ======================================================================================
# Normalisation
# ======================================================================================
def _s(v) -> str:
    return "" if v is None else str(v)


def n_email(v) -> str:
    s = _s(v).strip().lower()
    if s.startswith("mailto:"):
        s = s[7:]
    return s.strip("<> \"'")


def n_words(v) -> list:
    s = _s(v).replace("\\n", " ").replace("\\t", " ").lower()
    s = s.replace("’", "'").replace("‘", "'")
    return re.findall(r"[a-z0-9]+", s)


def n_name(v) -> str:
    return " ".join(n_words(v))


def n_enum(v) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[-_]", " ", _s(v).strip().lower()))


def n_text(v) -> str:
    return re.sub(r"\s+", " ", _s(v).replace("\\n", " ")).strip()


def _try_date(s: str):
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"):
        try:
            return _dt.datetime.strptime(s, fmt)
        except ValueError:
            pass
    return None


def n_date(v) -> str:
    s = _s(v).strip()
    d = _try_date(s)
    return d.strftime("%Y-%m-%d") if d else s


def n_dt(v) -> str:
    s = _s(v).strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M"):
        try:
            return _dt.datetime.strptime(s, fmt).strftime("%Y-%m-%d %H:%M:%S")
        except ValueError:
            pass
    return s


def n_int(v) -> str:
    s = _s(v).strip()
    try:
        f = float(s)
        if f == int(f):
            return str(int(f))
    except ValueError:
        pass
    return s


def n_body(v) -> str:
    return " ".join(n_words(v))


CANON = {
    "calendar_events": [("event_name", n_name), ("participant_email", n_email),
                        ("event_start", n_dt), ("duration", n_int)],
    "crm_data": [("assigned_to_email", n_email), ("customer_name", n_name), ("customer_email", n_email),
                 ("customer_phone", n_text), ("last_contact_date", n_date), ("product_interest", n_enum),
                 ("status", n_enum), ("follow_up_by", n_date), ("notes", n_text)],
    "project_tasks": [("task_name", n_name), ("assigned_to_email", n_email), ("list_name", n_enum),
                      ("due_date", n_date), ("board", n_enum)],
    "emails": [("inbox/outbox", n_enum), ("sender/recipient", n_email), ("subject", n_name),
               ("sent_datetime", n_dt), ("body", n_body)],
}


def canon(table: str, rec: dict) -> tuple:
    return tuple(fn(rec.get(f)) for f, fn in CANON[table])


# ======================================================================================
# Predicates used in expectation specs
# ======================================================================================
def _contains_seq(hay: list, needle: list) -> bool:
    if not needle:
        return True
    return (" " + " ".join(needle) + " ") in (" " + " ".join(hay) + " ")


def contains_text(expected: str):
    exp = n_words(expected)
    return lambda v: _contains_seq(n_words(v), exp)


def same_words(expected: str):
    exp = n_words(expected)
    return lambda v: n_words(v) == exp


def forwarded_body(original_body: str):
    """The outgoing body carries the original email's full text (all words, in order)."""
    orig = n_words(original_body)
    return lambda v: bool(orig) and _contains_seq(n_words(v), orig)


ANY = lambda v: True  # noqa: E731


# ======================================================================================
# Expectations
# ======================================================================================
class Exp:
    def __init__(self, label: str = ""):
        self.label = label
        self.remove = {t: set() for t in TABLES}
        self.modify = {t: {} for t in TABLES}
        self.add = {t: [] for t in TABLES}

    def copy(self, label: str | None = None) -> "Exp":
        e = Exp(self.label if label is None else label)
        for t in TABLES:
            e.remove[t] = set(self.remove[t])
            e.modify[t] = {k: dict(v) for k, v in self.modify[t].items()}
            e.add[t] = list(self.add[t])
        return e

    # builders
    def delete(self, table, rid):
        self.remove[table].add(rid)
        return self

    def set(self, table, rid, field, value):
        self.modify[table].setdefault(rid, {})[field] = value
        return self

    def create(self, table, spec: dict):
        self.add[table].append(spec)
        return self


def _records(state, table) -> list:
    """[(rid, record)] for seed + new of one table, tolerant to shape variations."""
    out = []
    t = state.get(table) if isinstance(state, dict) else None
    if not isinstance(t, dict):
        return out
    idf = TABLES[table]
    seed = t.get("seed")
    if isinstance(seed, dict):
        for k, r in seed.items():
            if isinstance(r, dict):
                out.append((_s(r.get(idf, k)), r))
    elif isinstance(seed, list):
        for r in seed:
            if isinstance(r, dict):
                out.append((_s(r.get(idf)), r))
    new = t.get("new")
    if isinstance(new, dict):
        new = list(new.values())
    if isinstance(new, list):
        for r in new:
            if isinstance(r, dict):
                out.append((_s(r.get(idf)), r))
    return out


def _spec_match(table: str, spec: dict, rec: dict) -> bool:
    for field, want in spec.items():
        if field == "__record__":
            if not want(rec):
                return False
            continue
        got = rec.get(field)
        if callable(want):
            if not want(got):
                return False
        else:
            fn = dict(CANON[table]).get(field, n_text)
            if fn(got) != fn(want):
                return False
    return True


def _perfect_match(table: str, specs: list, recs: list) -> bool:
    if len(specs) != len(recs):
        return False
    n = len(specs)
    ok = [[_spec_match(table, specs[i], recs[j]) for j in range(n)] for i in range(n)]
    used = [False] * n

    def bt(i):
        if i == n:
            return True
        for j in range(n):
            if not used[j] and ok[i][j]:
                used[j] = True
                if bt(i + 1):
                    return True
                used[j] = False
        return False

    return bt(0)


def _table_matches(table: str, exp: Exp, pre: dict, post: dict) -> bool:
    expected = Counter()
    for rid, rec in _records(pre, table):
        if rid in exp.remove[table]:
            continue
        mods = exp.modify[table].get(rid)
        if mods:
            rec = dict(rec)
            rec.update(mods)
        expected[canon(table, rec)] += 1
    actual = Counter()
    raw_by_canon: dict[tuple, list] = {}
    for _rid, rec in _records(post, table):
        c = canon(table, rec)
        actual[c] += 1
        raw_by_canon.setdefault(c, []).append(rec)
    if expected - actual:
        return False
    extra = actual - expected
    extra_recs = []
    for c, k in extra.items():
        extra_recs.extend(raw_by_canon[c][:k])
    return _perfect_match(table, exp.add[table], extra_recs)


def _state_matches(exp: Exp, pre: dict, post: dict) -> bool:
    return all(_table_matches(t, exp, pre, post) for t in TABLES)


# ======================================================================================
# Context: questions about the pre-state
# ======================================================================================
def _pdt(s):
    try:
        return _dt.datetime.strptime(_s(s).strip(), "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return None


def _pdate(s):
    try:
        return _dt.datetime.strptime(_s(s).strip(), "%Y-%m-%d").date()
    except ValueError:
        return None


class Ctx:
    WORK_START = _dt.time(9, 0)
    WORK_END = _dt.time(18, 0)

    def __init__(self, pre: dict, now: _dt.datetime):
        self.pre = pre
        self.now = now
        self.today = now.date()
        self.events = _records(pre, "calendar_events")
        self.customers = _records(pre, "crm_data")
        self.emails = _records(pre, "emails")
        self.tasks = _records(pre, "project_tasks")

    # ---- people
    def addr(self, first: str) -> str:
        first = first.lower()
        pool = list(DIRECTORY)
        for table, fields in (("calendar_events", ["participant_email"]), ("emails", ["sender/recipient"]),
                              ("project_tasks", ["assigned_to_email"]), ("crm_data", ["assigned_to_email"])):
            for _rid, r in _records(self.pre, table):
                for f in fields:
                    a = n_email(r.get(f))
                    if a.endswith("@atlas.com") and a not in pool:
                        pool.append(a)
        for a in pool:
            if a.split("@")[0].split(".")[0] == first:
                return a
        return first + "@atlas.com"  # should not happen

    # ---- dates
    def upcoming(self, weekday: int) -> _dt.date:
        """Next occurrence of weekday (Mon=0) strictly after today."""
        delta = (weekday - self.today.weekday()) % 7
        return self.today + _dt.timedelta(days=delta or 7)

    def next_week_friday(self) -> _dt.date:
        monday_next = self.today + _dt.timedelta(days=7 - self.today.weekday())
        return monday_next + _dt.timedelta(days=4)

    # ---- calendar
    def ev_times(self, rec):
        st = _pdt(rec.get("event_start"))
        if st is None:
            return None, None
        try:
            dur = int(float(_s(rec.get("duration")) or 0))
        except ValueError:
            dur = 0
        return st, st + _dt.timedelta(minutes=dur)

    def events_on(self, day: _dt.date) -> list:
        out = []
        for rid, r in self.events:
            st, en = self.ev_times(r)
            if st is not None and st.date() == day:
                out.append((st, rid, r))
        out.sort(key=lambda x: (x[0], x[1]))
        return out

    def free_slot(self, day: _dt.date, minutes: int, max_days: int = 14) -> _dt.datetime:
        for _ in range(max_days):
            if day.weekday() < 5:
                busy = []
                for rid, r in self.events:
                    st, en = self.ev_times(r)
                    if st is not None and st.date() <= day <= en.date():
                        busy.append((st, en))
                day_start = _dt.datetime.combine(day, self.WORK_START)
                day_end = _dt.datetime.combine(day, self.WORK_END)
                cands = sorted({day_start} | {en for _st, en in busy if day_start <= en < day_end})
                for c in cands:
                    e = c + _dt.timedelta(minutes=minutes)
                    if e > day_end:
                        continue
                    if all(not (c < en and st < e) for st, en in busy):
                        return c
            day += _dt.timedelta(days=1)
        return _dt.datetime.combine(day, self.WORK_START)

    def met_since(self, person: str, cutoff: _dt.datetime) -> bool:
        for _rid, r in self.events:
            if n_email(r.get("participant_email")) != person:
                continue
            st, en = self.ev_times(r)
            if st is not None and st < self.now and en > cutoff:
                return True
        return False

    def last_meeting(self, person: str):
        best = None
        for _rid, r in self.events:
            if n_email(r.get("participant_email")) != person:
                continue
            st, _en = self.ev_times(r)
            if st is not None and st < self.now and (best is None or st > best):
                best = st
        return best

    # ---- email
    def emails_from(self, person: str) -> list:
        return [(rid, r) for rid, r in self.emails
                if n_email(r.get("sender/recipient")) == person and n_enum(r.get("inbox/outbox")) == "inbox"]

    @staticmethod
    def latest(items: list) -> list:
        """All (rid, rec) sharing the maximal sent_datetime (ties -> alternatives)."""
        if not items:
            return []
        top = max(_s(r.get("sent_datetime")) for _rid, r in items)
        return [(rid, r) for rid, r in items if _s(r.get("sent_datetime")) == top]

    def about(self, subject: str) -> list:
        want = n_words(subject)
        return [(rid, r) for rid, r in self.emails
                if _contains_seq(n_words(r.get("subject")), want)
                and n_enum(r.get("inbox/outbox")) == "inbox"]

    # ---- tasks
    def tasks_of(self, person: str, list_name: str | None = None) -> list:
        return [(rid, r) for rid, r in self.tasks
                if n_email(r.get("assigned_to_email")) == person
                and (list_name is None or n_enum(r.get("list_name")) == n_enum(list_name))]

    def overdue(self, person: str) -> list:
        out = []
        for rid, r in self.tasks_of(person):
            d = _pdate(r.get("due_date"))
            if n_enum(r.get("list_name")) != "completed" and d is not None and d < self.today:
                out.append((rid, r))
        return out

    def most_urgent(self, person: str) -> list:
        open_tasks = [(rid, r) for rid, r in self.tasks_of(person) if n_enum(r.get("list_name")) != "completed"]
        if not open_tasks:
            return []
        top = min(_s(r.get("due_date")) for _rid, r in open_tasks)
        return [(rid, r) for rid, r in open_tasks if _s(r.get("due_date")) == top]

    # ---- CRM
    def customer(self, name: str) -> list:
        return [(rid, r) for rid, r in self.customers if n_name(r.get("customer_name")) == n_name(name)]

    def customers_where(self, **conds) -> list:
        out = []
        for rid, r in self.customers:
            ok = True
            for f, v in conds.items():
                if f == "status_in":
                    ok = n_enum(r.get("status")) in {n_enum(x) for x in v}
                elif f == "last_contact_on_or_before":
                    d = _pdate(r.get("last_contact_date"))
                    ok = d is not None and d <= v
                elif f in ("assigned_to_email",):
                    ok = n_email(r.get(f)) == n_email(v)
                else:
                    ok = n_enum(r.get(f)) == n_enum(v)
                if not ok:
                    break
            if ok:
                out.append((rid, r))
        return out


# ======================================================================================
# Analytics conditions
# ======================================================================================
_ANALYTICS_CACHE: dict = {}


def analytics_condition(metric: str, op: str, threshold: float, since: str) -> bool:
    key = (metric, op, float(threshold), since)
    if key in _ANALYTICS_CACHE:
        return _ANALYTICS_CACHE[key]
    result = None
    try:
        if _HERE not in sys.path:
            sys.path.insert(0, _HERE)
        import env as _env  # noqa: WPS433
        daily = _env.analytics_daily(metric)
        vals = [v for d, v in daily.items() if d >= since]
        if op == "<":
            result = any(v < threshold for v in vals)
        else:
            result = any(v > threshold for v in vals)
    except Exception:
        result = _ANALYTICS_FALLBACK.get(key, True)
    _ANALYTICS_CACHE[key] = result
    return result


# ======================================================================================
# Spec builders
# ======================================================================================
def ev_spec(name, email, start: _dt.datetime, minutes: int) -> dict:
    return {
        "event_name": ANY if name is None else (lambda v, _n=name: n_name(v) == n_name(_n)),
        "participant_email": email,
        "event_start": start.strftime("%Y-%m-%d %H:%M:%S"),
        "duration": str(minutes),
    }


def task_spec(name, email, list_name, due: _dt.date, board) -> dict:
    return {"task_name": name, "assigned_to_email": email, "list_name": list_name,
            "due_date": due.isoformat(), "board": board}


def mail_spec(recipient, subject_pred, body_pred) -> dict:
    return {"sender/recipient": recipient, "subject": subject_pred, "body": body_pred}


def forward_spec(recipient, original: dict) -> dict:
    """A forward: to `recipient`, carrying the original body, and naming the original subject
    (in the subject line - forward_email uses "FW: <subject>" - or quoted in the body)."""
    subj = n_words(original.get("subject"))
    body_ok = forwarded_body(original.get("body"))

    def full(rec):
        return body_ok(rec.get("body")) and (
            _contains_seq(n_words(rec.get("subject")), subj) or _contains_seq(n_words(rec.get("body")), subj))

    return {"sender/recipient": recipient, "__record__": full}


def reply_spec(original: dict, text: str) -> dict:
    return mail_spec(n_email(original.get("sender/recipient")),
                     contains_text(_s(original.get("subject"))), contains_text(text))


def send_spec(recipient, subject, body) -> dict:
    return mail_spec(recipient, same_words(subject), contains_text(body))


def _alts_over(choices: list, build) -> list:
    """One alternative expectation per element of `choices` (ties)."""
    if not choices:
        return [Exp("nothing to do")]
    return [build(c) for c in choices]


# ======================================================================================
# Task logic
# ======================================================================================
def t_cal_first_on_day(c: Ctx, day, last=False, action=None):
    evs = c.events_on(day)
    if not evs:
        return [Exp()]
    key = evs[-1][0] if last else evs[0][0]
    tied = [x for x in evs if x[0] == key]
    return [action(Exp(), rid, r) for _st, rid, r in tied]


def t_cancel_next_named(c: Ctx, name: str):
    cands = []
    for rid, r in c.events:
        st, _en = c.ev_times(r)
        if st is not None and st >= c.now and n_name(r.get("event_name")) == n_name(name):
            cands.append((st, rid))
    if not cands:
        return [Exp()]
    first = min(cands)[0]
    return [Exp().delete("calendar_events", rid) for st, rid in cands if st == first]


def t_catch_up_if_not_met(c: Ctx, first: str, days: int, name):
    person = c.addr(first)
    if c.met_since(person, c.now - _dt.timedelta(days=days)):
        return [Exp("already met")]
    slot = c.free_slot(c.today + _dt.timedelta(days=1), 30)
    return [Exp().create("calendar_events", ev_spec(name, person, slot, 30))]


def t_delete_events(c: Ctx, pred):
    e = Exp()
    for rid, r in c.events:
        st, en = c.ev_times(r)
        if st is not None and pred(st, en, r):
            e.delete("calendar_events", rid)
    return [e]


def build_expectations(task_id: str, c: Ctx) -> list:
    T = task_id
    day = lambda m, d: _dt.date(2023, m, d)  # noqa: E731
    tomorrow = c.today + _dt.timedelta(days=1)

    # ------------------------------------------------------------------ calendar
    if T == "calendar/001":
        return t_cal_first_on_day(c, day(12, 13), action=lambda e, rid, r: e.delete("calendar_events", rid))
    if T == "calendar/016":
        return t_cal_first_on_day(c, day(12, 8), last=True,
                                  action=lambda e, rid, r: e.set("calendar_events", rid, "event_name", "feedback discussion"))
    if T == "calendar/021":
        yuki = c.addr("yuki")
        evs = [x for x in c.events_on(day(12, 4)) if n_email(x[2].get("participant_email")) == yuki]
        if not evs:
            return [Exp()]
        first = evs[0][0]
        return [Exp().set("calendar_events", rid, "event_start",
                          (st + _dt.timedelta(minutes=90)).strftime("%Y-%m-%d %H:%M:%S"))
                for st, rid, _r in evs if st == first]
    if T == "calendar/030":
        return t_cancel_next_named(c, "Year-End Performance Assessment")
    if T == "calendar/038":
        return t_cancel_next_named(c, "Quarterly Sales Review")
    if T == "calendar/039":
        return t_cancel_next_named(c, "team evaluation")
    if T == "calendar/060":
        return t_catch_up_if_not_met(c, "sofia", 3, None)
    if T == "calendar/064":
        return t_catch_up_if_not_met(c, "amir", 4, "catch-up")
    if T == "calendar/069":
        return t_catch_up_if_not_met(c, "carlos", 7, "catch-up")
    if T == "calendar/071":
        fri = c.upcoming(4)
        return t_delete_events(c, lambda st, en, r: st.date() == fri and st.time() < _dt.time(12, 0))
    if T == "calendar/078":
        tue = c.upcoming(1)
        return t_delete_events(c, lambda st, en, r: st.date() == tue and st.time() >= _dt.time(15, 0))
    if T == "calendar/093":
        return t_delete_events(c, lambda st, en, r: st >= c.now
                               and n_name(r.get("event_name")) == n_name("Health & Wellness Expo"))

    # ------------------------------------------------------------------ CRM
    crm = "crm_data"

    def by_name(name, build):
        return _alts_over(c.customer(name), lambda x: build(Exp(), x[0]))

    def bulk(matches, build):
        e = Exp()
        for rid, _r in matches:
            build(e, rid)
        return [e]

    if T == "customer_relationship_manager/004":
        return by_name("Quinn Harris", lambda e, rid: e.set(crm, rid, "status", "Won"))
    if T == "customer_relationship_manager/008":
        return by_name("Jordan Jones", lambda e, rid: e.set(crm, rid, "status", "Won"))
    if T == "customer_relationship_manager/009":
        return by_name("Jamie Davis", lambda e, rid: e.set(crm, rid, "status", "Lead"))
    if T == "customer_relationship_manager/019":
        return by_name("Jaden White", lambda e, rid: e.delete(crm, rid))
    if T == "customer_relationship_manager/039":
        sofia = c.addr("sofia")
        return by_name("Jamie Martin", lambda e, rid: e.set(crm, rid, "assigned_to_email", sofia))
    if T == "customer_relationship_manager/042":
        lena = c.addr("lena")
        m = c.customers_where(assigned_to_email=c.addr("nadia"), product_interest="Training", status="Lead")
        return bulk(m, lambda e, rid: e.set(crm, rid, "assigned_to_email", lena))
    if T == "customer_relationship_manager/047":
        sofia = c.addr("sofia")
        m = c.customers_where(assigned_to_email=c.addr("lena"), product_interest="Services", status="Lead")
        return bulk(m, lambda e, rid: e.set(crm, rid, "assigned_to_email", sofia))
    if T == "customer_relationship_manager/052":
        raj = c.addr("raj")
        m = c.customers_where(assigned_to_email=c.addr("nadia"), product_interest="Consulting",
                              status_in=["Qualified", "Proposal"])
        return bulk(m, lambda e, rid: e.set(crm, rid, "assigned_to_email", raj))
    if T == "customer_relationship_manager/063":
        m = c.customers_where(assigned_to_email=c.addr("lena"), product_interest="Hardware", status="Qualified")
        return bulk(m, lambda e, rid: e.delete(crm, rid))
    if T in ("customer_relationship_manager/071", "customer_relationship_manager/077",
             "customer_relationship_manager/078"):
        product, weeks = ("Hardware", 5) if T.endswith("078") else ("Software", 6)
        cutoff = c.today - _dt.timedelta(weeks=weeks)
        m = c.customers_where(status="Proposal", product_interest=product, last_contact_on_or_before=cutoff)
        return bulk(m, lambda e, rid: e.set(crm, rid, "status", "Lost"))

    # ------------------------------------------------------------------ email
    if T in ("email/014", "email/017"):
        person = c.addr("nia" if T == "email/014" else "nadia")
        cutoff = c.now - _dt.timedelta(days=4)
        e = Exp()
        for rid, r in c.emails_from(person):
            sd = _pdt(r.get("sent_datetime"))
            if sd is not None and sd >= cutoff:
                e.delete("emails", rid)
        return [e]
    if T == "email/028":
        return [Exp().create("emails", send_spec(
            c.addr("dmitri"), "Update on Product Launch Analysis",
            "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. "
            "When are you free?\n\nThanks,\n\nSam"))]
    if T == "email/037":
        raj = c.addr("raj")
        cands = [x for x in c.about("Update on IT Systems Update Briefing")
                 if n_email(x[1].get("sender/recipient")) == raj]
        return _alts_over(Ctx.latest(cands), lambda x: Exp().create(
            "emails", reply_spec(x[1], "Thanks for the update - I will get back to you tomorrow.")))
    if T == "email/049":
        nia, carlos = c.addr("nia"), c.addr("carlos")
        start_last_week = c.today - _dt.timedelta(days=c.today.weekday() + 7)
        end_last_week = start_last_week + _dt.timedelta(days=6)
        e = Exp()
        for _rid, r in c.about("Update on introductory call"):
            sd = _pdt(r.get("sent_datetime"))
            if n_email(r.get("sender/recipient")) == nia and sd and start_last_week <= sd.date() <= end_last_week:
                e.create("emails", forward_spec(carlos, r))
        return [e]
    if T in ("email/054", "email/056", "email/072"):
        subject, recipients = {
            "email/054": ("Task Update on Add animation to form submission button", ["raj"]),
            "email/056": ("Task Update on Design logo for blog", ["yuki"]),
            "email/072": ("Update on IT Systems Update Briefing", ["dmitri", "yuki"]),
        }[T]

        def fwd(x):
            e = Exp()
            for who in recipients:
                e.create("emails", forward_spec(c.addr(who), x[1]))
            return e
        return _alts_over(Ctx.latest(c.about(subject)), fwd)
    if T in ("email/068", "email/069"):
        sender, to = ("akira", "anaya") if T == "email/068" else ("olga", "raj")
        return _alts_over(Ctx.latest(c.emails_from(c.addr(sender))),
                          lambda x: Exp().create("emails", forward_spec(c.addr(to), x[1])))
    if T in ("email/082", "email/086"):
        sender = "chenwei" if T == "email/082" else "amir"
        return _alts_over(Ctx.latest(c.emails_from(c.addr(sender))),
                          lambda x: Exp().create("emails", reply_spec(x[1], "Got it, thank you!")))

    # ------------------------------------------------------------------ multi-domain
    if T == "multi_domain/020":
        subj = "Update on Supply Chain Enhancement Workshop"
        cands = [x for x in c.about(subj) if _s(x[1].get("sent_datetime"))[:10] == "2023-10-19"]
        start = _dt.datetime(2023, 12, 11, 12, 0, 0)
        senders = sorted({n_email(r.get("sender/recipient")) for _rid, r in cands})
        return _alts_over(senders, lambda s: Exp().create("calendar_events", ev_spec(subj, s, start, 90)))
    if T == "multi_domain/044":
        yuki = c.addr("yuki")
        cutoff = c.now - _dt.timedelta(days=2)
        recent = [1 for _rid, r in c.emails_from(yuki) if (_pdt(r.get("sent_datetime")) or c.now) >= cutoff]
        if recent:
            return [Exp("yuki emailed recently")]
        start = _dt.datetime.combine(c.upcoming(4), _dt.time(15, 30))
        return [Exp().create("calendar_events", ev_spec("Catch up with yuki", yuki, start, 30))]
    if T in ("multi_domain/051", "multi_domain/056"):
        person = c.addr("fatima" if T.endswith("051") else "yuki")
        last = c.last_meeting(person)
        if last is not None and (c.now - last) <= _dt.timedelta(days=10):
            return [Exp("met recently")]
        return [Exp().create("emails", send_spec(
            person, "Catch up soon?",
            "We haven't caught up in a while - can you send some availability over next week?"))]
    if T == "multi_domain/071":
        kofi = c.addr("kofi")
        if c.overdue(kofi):
            spec = send_spec(kofi, "Overdue tasks", "You have a few overdue tasks - can you update me on them?")
        else:
            spec = send_spec(kofi, "Good work this sprint", "Nice work keeping on top of your tasks this sprint!")
        return [Exp().create("emails", spec)]
    if T in ("multi_domain/084", "multi_domain/089"):
        person = c.addr("olga" if T.endswith("084") else "carlos")
        if not c.overdue(person):
            return [Exp("no overdue tasks")]
        slot = c.free_slot(tomorrow, 30, max_days=1)
        return [Exp().create("calendar_events", ev_spec("Catch up on overdue tasks", person, slot, 30))]
    if T == "multi_domain/096":
        if not analytics_condition("average_session_duration", "<", 41.0, "2023-10-17"):
            return [Exp("condition false")]
        return [Exp().create("emails", send_spec(
            "jinsoo.kim@atlas.com", "Update on average session duration",
            "I noticed average session duration was less than 41 - can you update me?"))]
    if T == "multi_domain/109":
        if not analytics_condition("engaged_users", "<", 1.0, "2023-09-10"):
            return [Exp("condition false")]
        slot = c.free_slot(tomorrow, 30, max_days=1)
        return [Exp().create("calendar_events", ev_spec("Discuss engaged users", c.addr("nadia"), slot, 30))]
    if T in ("multi_domain/120", "multi_domain/121"):
        thr, since = (19.0, "2023-11-27") if T.endswith("120") else (41.0, "2023-10-03")
        if not analytics_condition("average_session_duration", ">", thr, since):
            return [Exp("condition false")]
        counts = Counter(n_email(r.get("assigned_to_email")) for _rid, r in c.tasks
                         if n_enum(r.get("board")) == "front end" and n_enum(r.get("list_name")) == "completed")
        if not counts:
            return [Exp()]
        top = max(counts.values())
        due = c.next_week_friday()
        return [Exp().create("project_tasks", task_spec("Improve average session duration", who,
                                                         "Backlog", due, "Front end"))
                for who in sorted(w for w, k in counts.items() if k == top)]
    if T == "multi_domain/201":
        kofi = c.addr("kofi")
        if analytics_condition("total_visits", ">", 3.0, "2023-09-18"):
            slot = c.free_slot(tomorrow, 30, max_days=1)
            e = Exp()
            e.create("project_tasks", task_spec("Improve total visits", kofi, "Backlog", c.next_week_friday(), "Front end"))
            e.create("calendar_events", ev_spec("Discuss total visits", kofi, slot, 30))
            return [e]
        e = Exp()
        e.create("emails", send_spec(kofi, "New leads for you", "total visits looks good, so there are new leads for you"))
        for rid, _r in c.customers_where(assigned_to_email=c.addr("sofia"), status="Lead"):
            e.set(crm, rid, "assigned_to_email", kofi)
        return [e]

    # ------------------------------------------------------------------ project management
    pm = "project_tasks"
    if T == "project_management/012":
        return [Exp().create(pm, task_spec("Create wireframe for dashboard", c.addr("jinsoo"), "Backlog",
                                           day(12, 4), "Front end"))]
    if T == "project_management/019":
        return [Exp().create(pm, task_spec("Fix bug in user authentication module", c.addr("yuki"), "Backlog",
                                           day(12, 6), "Front end"))]
    if T in ("project_management/033", "project_management/034", "project_management/035"):
        who = "luis" if T.endswith("034") else "fatima"
        return bulk(c.tasks_of(c.addr(who), "In Review"), lambda e, rid: e.set(pm, rid, "list_name", "Completed"))
    if T in ("project_management/045", "project_management/048"):
        src, dst = ("santiago", "leila") if T.endswith("045") else ("chenwei", "yuki")
        dst_a = c.addr(dst)
        return bulk(c.tasks_of(c.addr(src), "In Progress"), lambda e, rid: e.set(pm, rid, "assigned_to_email", dst_a))
    if T in ("project_management/054", "project_management/058"):
        who = "jinsoo" if T.endswith("054") else "santiago"
        return bulk(c.tasks_of(c.addr(who), "In Progress"), lambda e, rid: e.set(pm, rid, "list_name", "Backlog"))
    if T in ("project_management/072", "project_management/073", "project_management/078"):
        src, dst = {"project_management/072": ("nia", "olga"), "project_management/073": ("anaya", "nia"),
                    "project_management/078": ("fatima", "kofi")}[T]
        dst_a = c.addr(dst)
        return _alts_over(c.most_urgent(c.addr(src)),
                          lambda x: Exp().set(pm, x[0], "assigned_to_email", dst_a))

    return None  # unknown task


# ======================================================================================
# Entry point
# ======================================================================================
def _load_pre(task_id):
    if _HERE not in sys.path:
        sys.path.insert(0, _HERE)
    import env as _env  # noqa: WPS433
    e = _env.Env()
    e.reset(task_id)
    return e.state()


def verify(task_id, pre, post, trace, answer) -> str:
    try:
        if not isinstance(post, dict) or not post:
            return "FAIL"
        if not isinstance(pre, dict) or not pre:
            pre = _load_pre(task_id)
        ctx = Ctx(pre, DEFAULT_NOW)
        alts = build_expectations(str(task_id), ctx)
        if not alts:
            return "FAIL"
        for exp in alts:
            if _state_matches(exp, pre, post):
                return "PASS"
        return "FAIL"
    except Exception:
        return "FAIL"
