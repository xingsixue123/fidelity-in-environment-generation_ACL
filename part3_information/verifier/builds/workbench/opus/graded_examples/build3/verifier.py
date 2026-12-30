"""Verifier for the workplace tool-use environment (60 WorkBench-style tasks).

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

Grading model (see DECISIONS.md for the full list of interpretation choices):
  1. From `pre` compute the outcome the request requires (records to delete,
     field updates, records to create, emails to send).  A task may have
     several acceptable outcomes (ties, unknown analytics data); PASS if any
     of them is satisfied.
  2. State check: `post` must equal `pre` plus exactly the required changes
     (text compared after whitespace trimming, e-mail addresses and enum
     values case-insensitively, dates/times exactly).
  3. Trace support: every required change must be produced by successful
     tool calls in the trace (a post state that the trace does not explain
     fails).
  4. Side effects: any successful write that touches a record outside the
     required set (unless it is a no-op), any extra/duplicate outgoing email
     (even if deleted afterwards), any unrequested creation, deletion or plot
     fails the episode.
The final text answer is not graded (PASS depends on the end state).
"""

import datetime as _dt
import re as _re

PASS = "PASS"
FAIL = "FAIL"

NOW = _dt.datetime(2023, 11, 30, 0, 0, 0)

ANALYTICS_SHA = "05d12c4a7d15a015d4e8e2b1d86231e09669324cb2998bc312dc7233979826eb"

# Directory fallback (the directory table is only present as a hash in the state).
DIRECTORY = [
    "aisha.chen@atlas.com", "akira.sato@atlas.com", "amir.ali@atlas.com",
    "anaya.patel@atlas.com", "carlos.rodriguez@atlas.com", "chenwei.zhang@atlas.com",
    "dmitri.ivanov@atlas.com", "fatima.khan@atlas.com", "jinsoo.kim@atlas.com",
    "kofi.mensah@atlas.com", "leila.azizi@atlas.com", "lena.schmidt@atlas.com",
    "luis.ortiz@atlas.com", "nadia.moreau@atlas.com", "nia.johnson@atlas.com",
    "olga.petrova@atlas.com", "raj.patel@atlas.com", "santiago.martinez@atlas.com",
    "sofia.santos@atlas.com", "yuki.tanaka@atlas.com",
]

# table key -> (state key, id field)
TABLES = {
    "calendar": ("calendar_events", "event_id"),
    "crm": ("crm_data", "customer_id"),
    "email": ("emails", "email_id"),
    "pm": ("project_tasks", "task_id"),
}

EMAIL_FIELDS = {"participant_email", "assigned_to_email", "customer_email", "sender/recipient", "recipient"}
ENUM_FIELDS = {"status", "product_interest", "list_name", "board", "inbox/outbox"}
TEXT_FIELDS = {"event_name", "task_name", "subject", "body", "customer_name", "notes"}
NUM_FIELDS = {"duration"}

ANY = object()  # wildcard for creation specs


# --------------------------------------------------------------------------
# normalisation helpers
# --------------------------------------------------------------------------

def _unwrap(v):
    if isinstance(v, dict) and "value" in v and ("$type" in v or len(v) <= 2):
        return v.get("value")
    return v


def _s(v):
    v = _unwrap(v)
    if v is None:
        return ""
    if isinstance(v, float) and v != v:  # NaN
        return ""
    return str(v)


def norm_text(v):
    s = _s(v)
    s = s.replace("\\r\\n", "\n").replace("\\n", "\n").replace("\\t", "\t")
    s = (s.replace("’", "'").replace("‘", "'")
          .replace("“", '"').replace("”", '"'))
    s = _re.sub(r"\s+", " ", s)
    return s.strip()


def norm_email(v):
    return _s(v).strip().lower()


def norm_num(v):
    s = _s(v).strip()
    try:
        f = float(s)
        if f == int(f):
            return str(int(f))
        return str(f)
    except Exception:
        return s


def norm_field(field, v):
    if field in EMAIL_FIELDS:
        return norm_email(v)
    if field in ENUM_FIELDS:
        return _s(v).strip().lower()
    if field in TEXT_FIELDS:
        return norm_text(v)
    if field in NUM_FIELDS:
        return norm_num(v)
    return _s(v).strip()


def norm_id(v):
    s = _s(v).strip().strip('"').strip("'")
    if s.isdigit() and len(s) < 8:
        s = s.zfill(8)
    return s


def same_record(a, b, skip=()):
    """Normalised equality of two records (dicts)."""
    keys = (set(a) | set(b)) - set(skip)
    for k in keys:
        if norm_field(k, a.get(k)) != norm_field(k, b.get(k)):
            return False
    return True


def parse_dt(s):
    s = _s(s).strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return _dt.datetime.strptime(s, fmt)
        except Exception:
            pass
    return None


def fmt_dt(d):
    return d.strftime("%Y-%m-%d %H:%M:%S")


# --------------------------------------------------------------------------
# state access
# --------------------------------------------------------------------------

def table(state, tkey):
    skey, _ = TABLES[tkey]
    t = state.get(skey)
    if not isinstance(t, dict):
        raise ValueError("bad table")
    seed = t.get("seed") or {}
    new = t.get("new") or []
    if not isinstance(seed, dict) or not isinstance(new, list):
        raise ValueError("bad table")
    return seed, new


def records(state, tkey):
    seed, _ = table(state, tkey)
    return list(seed.values())


def directory(pre):
    addrs = set(DIRECTORY)
    try:
        for e in records(pre, "email"):
            addrs.add(norm_email(e.get("sender/recipient")))
        for e in records(pre, "calendar"):
            addrs.add(norm_email(e.get("participant_email")))
        for e in records(pre, "pm"):
            addrs.add(norm_email(e.get("assigned_to_email")))
        for e in records(pre, "crm"):
            addrs.add(norm_email(e.get("assigned_to_email")))
    except Exception:
        pass
    return addrs


def addr(pre, name):
    name = name.lower()
    cands = sorted(a for a in directory(pre) if a.split("@")[0].split(".")[0] == name)
    if not cands:
        cands = sorted(a for a in directory(pre) if a.startswith(name))
    if not cands:
        raise ValueError("unknown person " + name)
    return cands[0]


# --------------------------------------------------------------------------
# expected outcome
# --------------------------------------------------------------------------

class Exp:
    def __init__(self):
        self.deletes = {t: set() for t in TABLES}
        self.updates = {t: {} for t in TABLES}      # id -> {field: value}
        self.creates = {"calendar": [], "pm": [], "crm": []}  # list of {field: value|ANY}
        self.emails = []                             # list of email specs

    def delete(self, t, rid):
        self.deletes[t].add(rid)

    def update(self, t, rid, field, value):
        self.updates[t].setdefault(rid, {})[field] = value


# ---------------- calendar helpers ----------------

def events(pre):
    out = []
    for e in records(pre, "calendar"):
        st = parse_dt(e.get("event_start"))
        if st is None:
            continue
        try:
            dur = int(float(_s(e.get("duration")) or 0))
        except Exception:
            dur = 0
        out.append((st, st + _dt.timedelta(minutes=dur), e))
    out.sort(key=lambda x: (x[0], _s(x[2].get("event_id"))))
    return out


def events_on(pre, day):
    return [x for x in events(pre) if x[0].date() == day]


def met_recently(pre, email, days):
    lo = NOW - _dt.timedelta(days=days)
    for st, _en, e in events(pre):
        if norm_email(e.get("participant_email")) == email and lo <= st <= NOW:
            return True
    return False


def last_meeting(pre, email):
    best = None
    for st, _en, e in events(pre):
        if norm_email(e.get("participant_email")) == email and st <= NOW:
            if best is None or st > best:
                best = st
    return best


def first_free_slot(pre, minutes=30, start_day=None):
    day = start_day or (NOW.date() + _dt.timedelta(days=1))
    evs = events(pre)
    for _ in range(60):
        open_t = _dt.datetime.combine(day, _dt.time(9, 0))
        close_t = _dt.datetime.combine(day, _dt.time(18, 0))
        busy = [(s, e) for s, e, _ in evs if s < close_t and e > open_t]
        cands = sorted({open_t} | {e for _s0, e in busy if open_t <= e < close_t})
        for c in cands:
            end = c + _dt.timedelta(minutes=minutes)
            if end > close_t:
                continue
            if all(not (s < end and e > c) for s, e in busy):
                return c
        day = day + _dt.timedelta(days=1)
    raise ValueError("no slot")


def next_weekday(wd):
    """Upcoming weekday after today (0=Mon)."""
    d = NOW.date()
    delta = (wd - d.weekday()) % 7
    if delta == 0:
        delta = 7
    return d + _dt.timedelta(days=delta)


def cal_create(name, email, start, duration):
    return {"event_name": name, "participant_email": email,
            "event_start": start, "duration": str(duration)}


# ---------------- email helpers ----------------

def inbox(pre):
    out = []
    for e in records(pre, "email"):
        if _s(e.get("inbox/outbox")).strip().lower() not in ("inbox", ""):
            continue
        d = parse_dt(e.get("sent_datetime"))
        if d is None:
            continue
        out.append((d, e))
    out.sort(key=lambda x: (x[0], _s(x[1].get("email_id"))))
    return out


def latest(lst):
    if not lst:
        raise ValueError("no email")
    top = lst[-1][0]
    return [e for d, e in lst if d == top]


def from_sender(pre, email):
    return [(d, e) for d, e in inbox(pre) if norm_email(e.get("sender/recipient")) == email]


def about(lst, subject):
    sub = norm_text(subject).lower()
    exact = [(d, e) for d, e in lst if norm_text(e.get("subject")).lower() == sub]
    if exact:
        return exact
    return [(d, e) for d, e in lst if sub in norm_text(e.get("subject")).lower()]


def spec_send(recipient, subject, body):
    return {"kind": "send", "recipient": recipient, "subject": subject, "body": body}


def spec_forward(orig, recipient):
    return {"kind": "forward", "recipient": recipient, "orig": orig}


def spec_reply(orig, body):
    return {"kind": "reply", "recipient": norm_email(orig.get("sender/recipient")),
            "orig": orig, "body": body}


# ---------------- crm / pm helpers ----------------

def crm_by_name(pre, name):
    return [c for c in records(pre, "crm") if norm_text(c.get("customer_name")).lower() == name.lower()]


def crm_filter(pre, owner=None, status=None, product=None):
    out = []
    for c in records(pre, "crm"):
        if owner and norm_email(c.get("assigned_to_email")) != owner:
            continue
        if status and _s(c.get("status")).strip().lower() not in [x.lower() for x in status]:
            continue
        if product and _s(c.get("product_interest")).strip().lower() != product.lower():
            continue
        out.append(c)
    return out


def tasks_of(pre, email, lst=None):
    out = []
    for t in records(pre, "pm"):
        if norm_email(t.get("assigned_to_email")) != email:
            continue
        if lst and _s(t.get("list_name")).strip().lower() != lst.lower():
            continue
        out.append(t)
    return out


def most_urgent(pre, email):
    open_ = [t for t in tasks_of(pre, email)
             if _s(t.get("list_name")).strip().lower() != "completed" and _s(t.get("due_date")).strip()]
    if not open_:
        return []
    m = min(_s(t.get("due_date")).strip() for t in open_)
    return [t for t in open_ if _s(t.get("due_date")).strip() == m]


def has_overdue(pre, email):
    today = NOW.strftime("%Y-%m-%d")
    for t in tasks_of(pre, email):
        if _s(t.get("list_name")).strip().lower() == "completed":
            continue
        d = _s(t.get("due_date")).strip()
        if d and d < today:
            return True
    return False


def top_completed(pre, board):
    cnt = {}
    for t in records(pre, "pm"):
        if _s(t.get("board")).strip().lower() == board.lower() and \
                _s(t.get("list_name")).strip().lower() == "completed":
            a = norm_email(t.get("assigned_to_email"))
            cnt[a] = cnt.get(a, 0) + 1
    if not cnt:
        raise ValueError("no completed tasks")
    m = max(cnt.values())
    return sorted(a for a, c in cnt.items() if c == m)


def pm_create(name, email, due, board="Front end", lst="Backlog"):
    return {"task_name": name, "assigned_to_email": email, "list_name": lst,
            "due_date": due, "board": board}


def eid(r, t):
    return norm_id(r.get(TABLES[t][1]))


# ---------------- analytics conditions ----------------

def analytics_condition(pre, trace, metric, op, thr, since):
    """True/False when determinable, None if unknown."""
    a = pre.get("analytics_data")
    if isinstance(a, dict) and a.get("sha256") == ANALYTICS_SHA:
        return KNOWN_ANALYTICS.get((metric, op, thr, since))
    tool = {"avg": "get_average_session_duration", "engaged": "engaged_users_count",
            "visits": "total_visits_count"}[metric]
    found = False
    for c in trace or []:
        try:
            if not c.get("ok") or not _s(c.get("tool")).endswith(tool):
                continue
            res = c.get("result")
            if isinstance(res, str):
                import json
                res = json.loads(res)
            if not isinstance(res, dict):
                continue
            for d, v in res.items():
                if _s(d)[:10] < since:
                    continue
                v = float(v)
                if (op == "<" and v < thr) or (op == ">" and v > thr):
                    found = True
        except Exception:
            continue
    return True if found else None


KNOWN_ANALYTICS = {
    ("avg", "<", 41, "2023-10-17"): True,
    ("engaged", "<", 1, "2023-09-10"): True,
    ("avg", ">", 19, "2023-11-27"): True,
    ("avg", ">", 41, "2023-10-03"): True,
    ("visits", ">", 3, "2023-09-18"): True,
}


# --------------------------------------------------------------------------
# task definitions: each returns a list of alternative Exp objects
# --------------------------------------------------------------------------

def _one(fn):
    def wrap(pre, trace):
        e = Exp()
        fn(pre, trace, e)
        return [e]
    return wrap


def _alts(items, build):
    out = []
    for it in items:
        e = Exp()
        build(e, it)
        out.append(e)
    return out


TASKS = {}


def task(tid):
    def deco(fn):
        TASKS[tid] = fn
        return fn
    return deco


D = _dt.date


# ---- calendar ----

@task("calendar/001")
def _c001(pre, trace):
    evs = events_on(pre, D(2023, 12, 13))
    if not evs:
        return [Exp()]
    first = [x for x in evs if x[0] == evs[0][0]]
    return _alts(first, lambda e, x: e.delete("calendar", eid(x[2], "calendar")))


@task("calendar/016")
def _c016(pre, trace):
    evs = events_on(pre, D(2023, 12, 8))
    if not evs:
        return [Exp()]
    last = [x for x in evs if x[0] == evs[-1][0]]
    return _alts(last, lambda e, x: e.update("calendar", eid(x[2], "calendar"), "event_name", "feedback discussion"))


@task("calendar/021")
def _c021(pre, trace):
    y = addr(pre, "yuki")
    evs = [x for x in events_on(pre, D(2023, 12, 4)) if norm_email(x[2].get("participant_email")) == y]
    if not evs:
        return [Exp()]
    first = [x for x in evs if x[0] == evs[0][0]]
    return _alts(first, lambda e, x: e.update("calendar", eid(x[2], "calendar"), "event_start",
                                              fmt_dt(x[0] + _dt.timedelta(minutes=90))))


def _next_named(pre, name):
    evs = [x for x in events(pre) if norm_text(x[2].get("event_name")).lower() == name.lower() and x[0] >= NOW]
    if not evs:
        return [Exp()]
    first = [x for x in evs if x[0] == evs[0][0]]
    return _alts(first, lambda e, x: e.delete("calendar", eid(x[2], "calendar")))


@task("calendar/030")
def _c030(pre, trace):
    return _next_named(pre, "Year-End Performance Assessment")


@task("calendar/038")
def _c038(pre, trace):
    return _next_named(pre, "Quarterly Sales Review")


@task("calendar/039")
def _c039(pre, trace):
    return _next_named(pre, "team evaluation")


def _catch_up(pre, person, days, name):
    e = Exp()
    em = addr(pre, person)
    if not met_recently(pre, em, days):
        slot = first_free_slot(pre, 30)
        e.creates["calendar"].append(cal_create(name, em, fmt_dt(slot), 30))
    return [e]


@task("calendar/060")
def _c060(pre, trace):
    return _catch_up(pre, "sofia", 3, ANY)


@task("calendar/064")
def _c064(pre, trace):
    return _catch_up(pre, "amir", 4, "catch-up")


@task("calendar/069")
def _c069(pre, trace):
    return _catch_up(pre, "carlos", 7, "catch-up")


@task("calendar/071")
@_one
def _c071(pre, trace, e):
    day = next_weekday(4)  # Friday
    for st, _en, ev in events_on(pre, day):
        if st.time() < _dt.time(12, 0):
            e.delete("calendar", eid(ev, "calendar"))


@task("calendar/078")
@_one
def _c078(pre, trace, e):
    day = next_weekday(1)  # Tuesday
    for st, _en, ev in events_on(pre, day):
        if st.time() >= _dt.time(15, 0):
            e.delete("calendar", eid(ev, "calendar"))


@task("calendar/093")
@_one
def _c093(pre, trace, e):
    for st, _en, ev in events(pre):
        if norm_text(ev.get("event_name")).lower() == "health & wellness expo" and st >= NOW:
            e.delete("calendar", eid(ev, "calendar"))


# ---- CRM ----

def _crm_named(pre, name, field, value):
    cs = crm_by_name(pre, name)
    if not cs:
        return [Exp()]
    if field is None:
        return _alts(cs, lambda e, c: e.delete("crm", eid(c, "crm")))
    return _alts(cs, lambda e, c: e.update("crm", eid(c, "crm"), field, value))


@task("customer_relationship_manager/004")
def _r004(pre, trace):
    return _crm_named(pre, "Quinn Harris", "status", "Won")


@task("customer_relationship_manager/008")
def _r008(pre, trace):
    return _crm_named(pre, "Jordan Jones", "status", "Won")


@task("customer_relationship_manager/009")
def _r009(pre, trace):
    return _crm_named(pre, "Jamie Davis", "status", "Lead")


@task("customer_relationship_manager/019")
def _r019(pre, trace):
    return _crm_named(pre, "Jaden White", None, None)


@task("customer_relationship_manager/039")
def _r039(pre, trace):
    return _crm_named(pre, "Jamie Martin", "assigned_to_email", addr(pre, "sofia"))


@task("customer_relationship_manager/042")
@_one
def _r042(pre, trace, e):
    for c in crm_filter(pre, addr(pre, "nadia"), ["Lead"], "Training"):
        e.update("crm", eid(c, "crm"), "assigned_to_email", addr(pre, "lena"))


@task("customer_relationship_manager/047")
@_one
def _r047(pre, trace, e):
    for c in crm_filter(pre, addr(pre, "lena"), ["Lead"], "Services"):
        e.update("crm", eid(c, "crm"), "assigned_to_email", addr(pre, "sofia"))


@task("customer_relationship_manager/052")
@_one
def _r052(pre, trace, e):
    for c in crm_filter(pre, addr(pre, "nadia"), ["Qualified", "Proposal"], "Consulting"):
        e.update("crm", eid(c, "crm"), "assigned_to_email", addr(pre, "raj"))


@task("customer_relationship_manager/063")
@_one
def _r063(pre, trace, e):
    for c in crm_filter(pre, addr(pre, "lena"), ["Qualified"], "Hardware"):
        e.delete("crm", eid(c, "crm"))


def _stale_proposals(pre, e, product, weeks):
    cutoff = (NOW - _dt.timedelta(weeks=weeks)).strftime("%Y-%m-%d")
    for c in crm_filter(pre, None, ["Proposal"], product):
        d = _s(c.get("last_contact_date")).strip()
        if d and d <= cutoff:
            e.update("crm", eid(c, "crm"), "status", "Lost")


@task("customer_relationship_manager/071")
@_one
def _r071(pre, trace, e):
    _stale_proposals(pre, e, "Software", 6)


@task("customer_relationship_manager/077")
@_one
def _r077(pre, trace, e):
    _stale_proposals(pre, e, "Software", 6)


@task("customer_relationship_manager/078")
@_one
def _r078(pre, trace, e):
    _stale_proposals(pre, e, "Hardware", 5)


# ---- email ----

def _delete_recent_from(pre, e, person, days):
    who = addr(pre, person)
    lo = NOW - _dt.timedelta(days=days)
    for d, m in from_sender(pre, who):
        if d >= lo:
            e.delete("email", eid(m, "email"))


@task("email/014")
@_one
def _e014(pre, trace, e):
    _delete_recent_from(pre, e, "nia", 4)


@task("email/017")
@_one
def _e017(pre, trace, e):
    _delete_recent_from(pre, e, "nadia", 4)


@task("email/028")
@_one
def _e028(pre, trace, e):
    e.emails.append(spec_send(addr(pre, "dmitri"), "Update on Product Launch Analysis",
                              "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run "
                              "by you. When are you free?\n\nThanks,\n\nSam"))


def _reply_alts(cands, body):
    return _alts(cands, lambda e, m: e.emails.append(spec_reply(m, body)))


def _forward_alts(cands, recipients):
    def b(e, m):
        for r in recipients:
            e.emails.append(spec_forward(m, r))
    return _alts(cands, b)


@task("email/037")
def _e037(pre, trace):
    lst = about(from_sender(pre, addr(pre, "raj")), "Update on IT Systems Update Briefing")
    return _reply_alts(latest(lst), "Thanks for the update - I will get back to you tomorrow.")


@task("email/049")
@_one
def _e049(pre, trace, e):
    # "last week" = the previous Monday..Sunday calendar week
    monday = NOW.date() - _dt.timedelta(days=NOW.weekday())
    lo = _dt.datetime.combine(monday - _dt.timedelta(days=7), _dt.time(0, 0))
    hi = _dt.datetime.combine(monday, _dt.time(0, 0))
    lst = about(from_sender(pre, addr(pre, "nia")), "Update on introductory call")
    for d, m in lst:
        if lo <= d < hi:
            e.emails.append(spec_forward(m, addr(pre, "carlos")))


@task("email/054")
def _e054(pre, trace):
    return _forward_alts(latest(about(inbox(pre), "Task Update on Add animation to form submission button")),
                         [addr(pre, "raj")])


@task("email/056")
def _e056(pre, trace):
    return _forward_alts(latest(about(inbox(pre), "Task Update on Design logo for blog")), [addr(pre, "yuki")])


@task("email/068")
def _e068(pre, trace):
    return _forward_alts(latest(from_sender(pre, addr(pre, "akira"))), [addr(pre, "anaya")])


@task("email/069")
def _e069(pre, trace):
    return _forward_alts(latest(from_sender(pre, addr(pre, "olga"))), [addr(pre, "raj")])


@task("email/072")
def _e072(pre, trace):
    return _forward_alts(latest(about(inbox(pre), "Update on IT Systems Update Briefing")),
                         [addr(pre, "dmitri"), addr(pre, "yuki")])


@task("email/082")
def _e082(pre, trace):
    return _reply_alts(latest(from_sender(pre, addr(pre, "chenwei"))), "Got it, thank you!")


@task("email/086")
def _e086(pre, trace):
    return _reply_alts(latest(from_sender(pre, addr(pre, "amir"))), "Got it, thank you!")


# ---- multi domain ----

@task("multi_domain/020")
def _m020(pre, trace):
    lst = [(d, m) for d, m in about(inbox(pre), "Update on Supply Chain Enhancement Workshop")
           if d.date() == D(2023, 10, 19)]
    if not lst:
        return [Exp()]

    def b(e, m):
        e.creates["calendar"].append(cal_create("Update on Supply Chain Enhancement Workshop",
                                                norm_email(m.get("sender/recipient")),
                                                "2023-12-11 12:00:00", 90))
    return _alts([m for _d, m in lst], b)


@task("multi_domain/044")
@_one
def _m044(pre, trace, e):
    y = addr(pre, "yuki")
    lo = NOW - _dt.timedelta(days=2)
    if not any(d >= lo for d, _m in from_sender(pre, y)):
        fri = next_weekday(4)
        e.creates["calendar"].append(cal_create("Catch up with yuki", y,
                                                fmt_dt(_dt.datetime.combine(fri, _dt.time(15, 30))), 30))


def _long_time(pre, e, person):
    em = addr(pre, person)
    last = last_meeting(pre, em)
    if last is None or (NOW - last) > _dt.timedelta(days=10):
        e.emails.append(spec_send(em, "Catch up soon?",
                                  "We haven't caught up in a while - can you send some availability over next week?"))


@task("multi_domain/051")
@_one
def _m051(pre, trace, e):
    _long_time(pre, e, "fatima")


@task("multi_domain/056")
@_one
def _m056(pre, trace, e):
    _long_time(pre, e, "yuki")


@task("multi_domain/071")
@_one
def _m071(pre, trace, e):
    k = addr(pre, "kofi")
    if has_overdue(pre, k):
        e.emails.append(spec_send(k, "Overdue tasks", "You have a few overdue tasks - can you update me on them?"))
    else:
        e.emails.append(spec_send(k, "Good work this sprint", "Nice work keeping on top of your tasks this sprint!"))


def _overdue_meeting(pre, e, person):
    em = addr(pre, person)
    if has_overdue(pre, em):
        e.creates["calendar"].append(cal_create("Catch up on overdue tasks", em, fmt_dt(first_free_slot(pre, 30)), 30))


@task("multi_domain/084")
@_one
def _m084(pre, trace, e):
    _overdue_meeting(pre, e, "olga")


@task("multi_domain/089")
@_one
def _m089(pre, trace, e):
    _overdue_meeting(pre, e, "carlos")


def _branches(cond, build_true, build_false):
    outs = []
    if cond is None or cond:
        e = Exp()
        build_true(e)
        outs.append(e)
    if cond is None or not cond:
        e = Exp()
        build_false(e)
        outs.append(e)
    return outs


NEXT_FRIDAY = "2023-12-08"


@task("multi_domain/096")
def _m096(pre, trace):
    cond = analytics_condition(pre, trace, "avg", "<", 41, "2023-10-17")
    return _branches(cond, lambda e: e.emails.append(spec_send(
        "jinsoo.kim@atlas.com", "Update on average session duration",
        "I noticed average session duration was less than 41 - can you update me?")), lambda e: None)


@task("multi_domain/109")
def _m109(pre, trace):
    cond = analytics_condition(pre, trace, "engaged", "<", 1, "2023-09-10")
    return _branches(cond, lambda e: e.creates["calendar"].append(cal_create(
        "Discuss engaged users", addr(pre, "nadia"), fmt_dt(first_free_slot(pre, 30)), 30)), lambda e: None)


def _improve_task(pre, trace, thr, since):
    cond = analytics_condition(pre, trace, "avg", ">", thr, since)
    tops = top_completed(pre, "Front end")
    outs = []
    if cond is None or cond:
        for who in tops:
            e = Exp()
            e.creates["pm"].append(pm_create("Improve average session duration", who, NEXT_FRIDAY))
            outs.append(e)
    if cond is None or not cond:
        outs.append(Exp())
    return outs


@task("multi_domain/120")
def _m120(pre, trace):
    return _improve_task(pre, trace, 19, "2023-11-27")


@task("multi_domain/121")
def _m121(pre, trace):
    return _improve_task(pre, trace, 41, "2023-10-03")


@task("multi_domain/201")
def _m201(pre, trace):
    cond = analytics_condition(pre, trace, "visits", ">", 3, "2023-09-18")
    k = addr(pre, "kofi")

    def t(e):
        e.creates["pm"].append(pm_create("Improve total visits", k, NEXT_FRIDAY))
        e.creates["calendar"].append(cal_create("Discuss total visits", k, fmt_dt(first_free_slot(pre, 30)), 30))

    def f(e):
        e.emails.append(spec_send(k, "New leads for you", "total visits looks good, so there are new leads for you"))
        for c in crm_filter(pre, addr(pre, "sofia"), ["Lead"], None):
            e.update("crm", eid(c, "crm"), "assigned_to_email", k)
    return _branches(cond, t, f)


# ---- project management ----

@task("project_management/012")
@_one
def _p012(pre, trace, e):
    e.creates["pm"].append(pm_create("Create wireframe for dashboard", addr(pre, "jinsoo"), "2023-12-04"))


@task("project_management/019")
@_one
def _p019(pre, trace, e):
    e.creates["pm"].append(pm_create("Fix bug in user authentication module", addr(pre, "yuki"), "2023-12-06"))


def _move_list(pre, e, person, src, dst):
    for t in tasks_of(pre, addr(pre, person), src):
        e.update("pm", eid(t, "pm"), "list_name", dst)


def _reassign(pre, e, person, src, to):
    for t in tasks_of(pre, addr(pre, person), src):
        e.update("pm", eid(t, "pm"), "assigned_to_email", addr(pre, to))


@task("project_management/033")
@_one
def _p033(pre, trace, e):
    _move_list(pre, e, "fatima", "In Review", "Completed")


@task("project_management/034")
@_one
def _p034(pre, trace, e):
    _move_list(pre, e, "luis", "In Review", "Completed")


@task("project_management/035")
@_one
def _p035(pre, trace, e):
    _move_list(pre, e, "fatima", "In Review", "Completed")


@task("project_management/045")
@_one
def _p045(pre, trace, e):
    _reassign(pre, e, "santiago", "In Progress", "leila")


@task("project_management/048")
@_one
def _p048(pre, trace, e):
    _reassign(pre, e, "chenwei", "In Progress", "yuki")


@task("project_management/054")
@_one
def _p054(pre, trace, e):
    _move_list(pre, e, "jinsoo", "In Progress", "Backlog")


@task("project_management/058")
@_one
def _p058(pre, trace, e):
    _move_list(pre, e, "santiago", "In Progress", "Backlog")


def _urgent(pre, person, to):
    ts = most_urgent(pre, addr(pre, person))
    if not ts:
        return [Exp()]
    return _alts(ts, lambda e, t: e.update("pm", eid(t, "pm"), "assigned_to_email", addr(pre, to)))


@task("project_management/072")
def _p072(pre, trace):
    return _urgent(pre, "nia", "olga")


@task("project_management/073")
def _p073(pre, trace):
    return _urgent(pre, "anaya", "nia")


@task("project_management/078")
def _p078(pre, trace):
    return _urgent(pre, "fatima", "kofi")


# --------------------------------------------------------------------------
# matching
# --------------------------------------------------------------------------

def create_matches(spec, rec):
    for f, v in spec.items():
        got = rec.get(f)
        if v is ANY:
            if not norm_text(got):
                return False
            continue
        if norm_field(f, got) != norm_field(f, v):
            return False
    return True


_PREFIX_RE = _re.compile(r"^\s*((re|fw|fwd)\s*:\s*)+", _re.I)


def _strip_prefix(subject):
    return norm_text(_PREFIX_RE.sub("", norm_text(subject)))


def _dequote(s):
    s = _s(s).replace("\\r\\n", "\n").replace("\\n", "\n")
    s = "\n".join(_re.sub(r"^\s*(>\s?)+", "", ln) for ln in s.split("\n"))
    return norm_text(s)


def _sentences(text):
    parts = _re.split(r"(?<=[.!?])\s+|\n", text)
    return [p.strip() for p in parts if len(p.strip()) >= 25]


def _foreign_content(extra, orig, pre_emails):
    if len(extra) < 25:
        return False
    obody = _dequote(orig.get("body"))
    for m in pre_emails:
        if norm_id(m.get("email_id")) == norm_id(orig.get("email_id")):
            continue
        raw = _s(m.get("body")).replace("\\r\\n", "\n").replace("\\n", "\n")
        for sent in _sentences(raw):
            sn = norm_text(sent)
            if len(sn) >= 25 and sn not in obody and sn in extra:
                return True
    return False


def email_matches(spec, rec, pre_emails):
    """rec: dict with recipient, subject, body."""
    if norm_email(rec.get("recipient")) != norm_email(spec["recipient"]):
        return False
    kind = spec["kind"]
    if kind == "send":
        return norm_text(rec.get("subject")) == norm_text(spec["subject"]) and \
            norm_text(rec.get("body")) == norm_text(spec["body"])
    orig = spec["orig"]
    if _strip_prefix(rec.get("subject")) != norm_text(orig.get("subject")):
        return False
    if kind == "reply":
        return norm_text(rec.get("body")) == norm_text(spec["body"])
    # forward
    body = _dequote(rec.get("body"))
    obody = _dequote(orig.get("body"))
    if not obody or obody not in body:
        return False
    extra = norm_text(body.replace(obody, " ", 1))
    if _foreign_content(extra, orig, pre_emails):
        return False
    return True


def bijection(specs, recs, match):
    """True iff recs can be matched one-to-one onto specs."""
    if len(specs) != len(recs):
        return False
    used = [False] * len(recs)

    def go(i):
        if i == len(specs):
            return True
        for j, r in enumerate(recs):
            if not used[j] and match(specs[i], r):
                used[j] = True
                if go(i + 1):
                    return True
                used[j] = False
        return False
    return go(0)


# --------------------------------------------------------------------------
# trace processing
# --------------------------------------------------------------------------

WRITE_OPS = {
    "create_event": ("calendar", "create"),
    "delete_event": ("calendar", "delete"),
    "update_event": ("calendar", "update"),
    "add_customer": ("crm", "create"),
    "delete_customer": ("crm", "delete"),
    "update_customer": ("crm", "update"),
    "create_task": ("pm", "create"),
    "delete_task": ("pm", "delete"),
    "update_task": ("pm", "update"),
    "delete_email": ("email", "delete"),
    "send_email": ("email", "send"),
    "forward_email": ("email", "forward"),
    "reply_email": ("email", "reply"),
    "create_plot": ("analytics", "plot"),
}

CREATE_FIELDS = {
    "calendar": ["event_name", "participant_email", "event_start", "duration"],
    "pm": ["task_name", "assigned_to_email", "list_name", "due_date", "board"],
    "crm": ["customer_name", "assigned_to_email", "status", "customer_email", "customer_phone",
            "last_contact_date", "product_interest", "notes", "follow_up_by"],
}


def _ok(call):
    ok = call.get("ok")
    if ok is True:
        return True
    if isinstance(ok, str) and ok.strip().lower() == "true":
        return True
    return False


def _write_op(tool):
    for name, op in WRITE_OPS.items():
        if tool == name or tool.endswith("." + name) or tool.endswith("_" + name) or tool.endswith("/" + name):
            return op
    return None


OWNER_FIELD = {"calendar": "participant_email", "pm": "assigned_to_email", "crm": "customer_name"}


def _resembles_expected(t, rec, exp):
    """A created-then-deleted record is tolerated only as a botched attempt at a
    requested creation (same participant / assignee / name)."""
    for spec in exp.creates.get(t, []):
        f = OWNER_FIELD.get(t)
        v = spec.get(f)
        if v is not ANY and v is not None and norm_field(f, rec.get(f)) == norm_field(f, v):
            return True
        for nf in ("event_name", "task_name"):
            nv = spec.get(nf)
            if nv is not None and nv is not ANY and norm_text(rec.get(nf)).lower() == norm_text(nv).lower():
                return True
    return False


def _result_id(call):
    m = _re.search(r"\d{8}", _s(call.get("result")))
    return m.group(0) if m else None


def analyse_trace(pre, trace, exp):
    """Returns (ok, created, outgoing, last_updates, deleted) or (False, ...)."""
    id_field = {t: TABLES[t][1] for t in TABLES}
    cur = {}
    for t in TABLES:
        seed, _ = table(pre, t)
        cur[t] = {norm_id(k): dict(v) for k, v in seed.items()}
    pre_email = dict(cur["email"])
    targets = {t: set(exp.deletes[t]) | set(exp.updates[t].keys()) for t in TABLES}
    creatable = {t for t in exp.creates if exp.creates[t]}
    created = {t: {} for t in TABLES}       # id -> record (simulated)
    anon_created = {t: [] for t in TABLES}  # creations without parsable id
    outgoing = []
    last_upd = {t: {} for t in TABLES}      # (id, field) -> value
    deleted = {t: set() for t in TABLES}

    for call in trace or []:
        if not isinstance(call, dict):
            continue
        tool = _s(call.get("tool")).strip()
        op = _write_op(tool)
        if op is None or not _ok(call):
            continue
        args = call.get("args") or {}
        if isinstance(args, str):
            try:
                import json
                args = json.loads(args)
            except Exception:
                args = {}
        if not isinstance(args, dict):
            args = {}
        t, kind = op
        if kind == "plot":
            return None
        if kind in ("send", "forward", "reply"):
            if kind == "send":
                rec = {"recipient": args.get("recipient"), "subject": args.get("subject"),
                       "body": args.get("body")}
            else:
                orig = pre_email.get(norm_id(args.get("email_id")))
                if orig is None:
                    orig = cur["email"].get(norm_id(args.get("email_id")))
                if orig is None:
                    return None
                if kind == "forward":
                    rec = {"recipient": args.get("recipient"),
                           "subject": "FW: " + _s(orig.get("subject")), "body": orig.get("body")}
                else:
                    rec = {"recipient": orig.get("sender/recipient"),
                           "subject": orig.get("subject"), "body": args.get("body")}
            outgoing.append(rec)
            continue
        if kind == "create":
            if t not in creatable:
                return None
            rec = {f: args.get(f) for f in CREATE_FIELDS[t]}
            rid = _result_id(call)
            if rid is None or rid in created[t]:
                anon_created[t].append(rec)
            else:
                created[t][rid] = rec
            continue
        rid = norm_id(args.get(id_field[t]))
        if kind == "delete":
            if t == "email":
                if rid in exp.deletes["email"]:
                    deleted[t].add(rid)
                    cur[t].pop(rid, None)
                    continue
                return None
            if rid in created[t]:
                gone = created[t].pop(rid)
                if not _resembles_expected(t, gone, exp):
                    return None  # an unrequested record was created (then removed)
                continue
            if rid in exp.deletes[t]:
                deleted[t].add(rid)
                cur[t].pop(rid, None)
                continue
            return None
        if kind == "update":
            field = _s(args.get("field")).strip()
            val = args.get("new_value")
            if rid in created[t]:
                created[t][rid][field] = val
                continue
            if rid in targets[t]:
                last_upd[t][(rid, field)] = val
                if rid in cur[t]:
                    cur[t][rid][field] = val
                continue
            recd = cur[t].get(rid)
            if recd is None:
                continue  # nothing to change
            if norm_field(field, recd.get(field)) == norm_field(field, val):
                continue  # no-op update
            return None
    return created, anon_created, outgoing, last_upd, deleted


# --------------------------------------------------------------------------
# judge one alternative
# --------------------------------------------------------------------------

def _invariants(pre, post):
    for k in ("analytics_data", "directory_emails"):
        if pre.get(k) != post.get(k):
            return False
    pp = (pre.get("plots_data") or {}).get("file_paths") or []
    qp = (post.get("plots_data") or {}).get("file_paths") or []
    if list(pp) != list(qp):
        return False
    for k in pre:
        if k not in post:
            return False
    return True


def _state_ok(pre, post, exp):
    pre_emails = records(pre, "email")
    for t in TABLES:
        pseed, pnew = table(pre, t)
        qseed, qnew = table(post, t)
        pseed = {norm_id(k): v for k, v in pseed.items()}
        qseed = {norm_id(k): v for k, v in qseed.items()}
        # records in post seed under ids unknown to pre (or re-used ids of
        # deleted targets with different content) are treated as new records
        reused = []
        for k in qseed:
            if k not in pseed:
                reused.append(qseed[k])
        for k, prec in pseed.items():
            if k in exp.deletes[t]:
                if k in qseed:
                    q = qseed[k]
                    if isinstance(q, dict) and not same_record(prec, q):
                        reused.append(q)
                        continue
                    return False
                continue
            if k not in qseed:
                return False
            qrec = qseed[k]
            if not isinstance(qrec, dict):
                return False
            upd = exp.updates[t].get(k, {})
            for f, v in upd.items():
                if norm_field(f, qrec.get(f)) != norm_field(f, v):
                    return False
            if not same_record(prec, qrec, skip=set(upd.keys())):
                return False
        # new records
        extra = list(qnew) + reused
        for r in pnew:  # records already new before the episode must persist
            for i, q in enumerate(extra):
                if isinstance(q, dict) and same_record(r, q):
                    extra.pop(i)
                    break
            else:
                return False
        if t == "email":
            recs = []
            for q in extra:
                if not isinstance(q, dict):
                    return False
                if _s(q.get("inbox/outbox")).strip().lower() != "outbox":
                    return False
                recs.append({"recipient": q.get("sender/recipient"), "subject": q.get("subject"),
                             "body": q.get("body")})
            if not bijection(exp.emails, recs, lambda s, r: email_matches(s, r, pre_emails)):
                return False
        else:
            specs = exp.creates.get(t, [])
            if any(not isinstance(q, dict) for q in extra):
                return False
            if not bijection(specs, extra, create_matches):
                return False
    return True


def _trace_ok(pre, trace, exp):
    res = analyse_trace(pre, trace, exp)
    if res is None:
        return False
    created, anon, outgoing, last_upd, deleted = res
    # required deletions
    for t in TABLES:
        for rid in exp.deletes[t]:
            if rid not in deleted[t]:
                return False
        for rid, fields in exp.updates[t].items():
            for f, v in fields.items():
                key = (rid, f)
                if key not in last_upd[t]:
                    return False
                if norm_field(f, last_upd[t][key]) != norm_field(f, v):
                    return False
    for t, specs in exp.creates.items():
        recs = list(created[t].values()) + anon[t]
        if not bijection(specs, recs, create_matches):
            return False
    pre_emails = records(pre, "email")
    if not bijection(exp.emails, outgoing, lambda s, r: email_matches(s, r, pre_emails)):
        return False
    return True


def _judge(pre, post, trace, exp):
    return _state_ok(pre, post, exp) and _trace_ok(pre, trace, exp)


def verify(task_id, pre, post, trace, answer):
    try:
        if not isinstance(pre, dict) or not isinstance(post, dict):
            return FAIL
        if trace is None:
            trace = []
        if not isinstance(trace, list):
            return FAIL
        fn = TASKS.get(task_id)
        if fn is None:
            return FAIL
        if not _invariants(pre, post):
            return FAIL
        alts = fn(pre, trace)
        for exp in alts:
            try:
                if _judge(pre, post, trace, exp):
                    return PASS
            except Exception:
                continue
        return FAIL
    except Exception:
        return FAIL
