"""Verifier for the workplace tool-use environment (email / calendar / CRM / project management / analytics).

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

Grading model (see DECISIONS.md for the reasoning behind every choice):
  1. From `pre` we derive, per task, the set of acceptable end states (usually exactly one): which existing records
     must be deleted, which fields of which records must hold which values, and which new records (events, emails,
     tasks, customers) must exist.  Everything else must be unchanged.
  2. The trace is replayed on `pre` with a small simulator of the write tools.  The simulated end state must agree
     with `post` (every change in `post` must be explained by a successful tool call in the trace).
  3. Irreversible side effects visible only in the trace are rejected: every email that was sent / forwarded /
     replied must be one of the expected emails (sending something and deleting it from the outbox does not unsend
     it), and records that existed before the episode may only be deleted if the task requires deleting them
     (deleting and re-creating a record is not an innocent no-op).
  4. `post` must match one acceptable expected end state.
The final text answer is not used: every task's PASS condition is about the end state of the databases.
"""

import datetime as _dt
import json as _json
import re as _re

# --------------------------------------------------------------------------------------------------------------------
# constants
# --------------------------------------------------------------------------------------------------------------------

NOW = _dt.datetime(2023, 11, 30, 0, 0, 0)  # every task statement: "Thursday, 2023-11-30 ... 00:00:00"
TODAY = NOW.date()
WORK_START = _dt.time(9, 0)
WORK_END = _dt.time(18, 0)

KNOWN_ANALYTICS_SHA = "05d12c4a7d15a015d4e8e2b1d86231e09669324cb2998bc312dc7233979826eb"

TABLES = {
    "calendar_events": "event_id",
    "emails": "email_id",
    "crm_data": "customer_id",
    "project_tasks": "task_id",
}
OPAQUE_KEYS = ("analytics_data", "directory_emails")

EMAIL_FIELDS = {"participant_email", "sender/recipient", "assigned_to_email", "customer_email"}
ENUM_FIELDS = {"status", "product_interest", "list_name", "board", "inbox/outbox"}
STRICT_FIELDS = {"event_start", "due_date", "follow_up_by", "last_contact_date", "sent_datetime"}
NUM_FIELDS = {"duration"}

FALLBACK_PEOPLE = {
    "aisha": "aisha.chen@atlas.com", "amir": "amir.ali@atlas.com", "anaya": "anaya.patel@atlas.com",
    "carlos": "carlos.rodriguez@atlas.com", "chenwei": "chenwei.zhang@atlas.com",
    "dmitri": "dmitri.ivanov@atlas.com", "fatima": "fatima.khan@atlas.com", "jinsoo": "jinsoo.kim@atlas.com",
    "kofi": "kofi.mensah@atlas.com", "leila": "leila.azizi@atlas.com", "luis": "luis.ortiz@atlas.com",
    "nia": "nia.johnson@atlas.com", "olga": "olga.petrova@atlas.com", "santiago": "santiago.martinez@atlas.com",
    "yuki": "yuki.tanaka@atlas.com", "lena": "lena.schmidt@atlas.com", "akira": "akira.sato@atlas.com",
    "nadia": "nadia.moreau@atlas.com", "raj": "raj.patel@atlas.com", "sofia": "sofia.santos@atlas.com",
}


class _Bad(Exception):
    """Raised internally when the episode cannot be graded / is malformed -> FAIL."""


# --------------------------------------------------------------------------------------------------------------------
# normalisation helpers
# --------------------------------------------------------------------------------------------------------------------

def _unwrap(v):
    if isinstance(v, dict) and "$type" in v and "value" in v:
        return v.get("value")
    return v


def ntext(v):
    """Free text: literal '\\n' -> newline, whitespace runs collapsed, trimmed. Case is kept."""
    v = _unwrap(v)
    if v is None:
        return None
    s = str(v).replace("\\n", "\n").replace("\\t", " ")
    return " ".join(s.split())


def nemail(v):
    v = ntext(v)
    return None if v is None else v.lower()


def nnum(v):
    v = _unwrap(v)
    if v is None:
        return None
    s = str(v).strip()
    try:
        f = float(s)
        if f == int(f):
            return str(int(f))
        return repr(f)
    except (ValueError, OverflowError):
        return s


def nfield(field, v):
    v = _unwrap(v)
    if v is None:
        return None
    if field in EMAIL_FIELDS or field in ENUM_FIELDS:
        return ntext(v).lower()
    if field in NUM_FIELDS:
        return nnum(v)
    if field in STRICT_FIELDS:
        return str(v).strip()
    return ntext(v)


def nid(v):
    v = _unwrap(v)
    if v is None:
        return None
    if isinstance(v, bool):
        return None
    if isinstance(v, int):
        return str(v).zfill(8)
    s = str(v).strip().strip('"').strip("'")
    if s.isdigit() and len(s) <= 8:
        return s.zfill(8)
    return s


def norm_row(row, fields):
    return tuple(nfield(f, row.get(f)) for f in fields)


def _parse_dt(s):
    try:
        return _dt.datetime.strptime(str(_unwrap(s)).strip(), "%Y-%m-%d %H:%M:%S")
    except (ValueError, TypeError):
        return None


def _parse_date(s):
    try:
        return _dt.datetime.strptime(str(_unwrap(s)).strip()[:10], "%Y-%m-%d").date()
    except (ValueError, TypeError):
        return None


def _loads_maybe(x):
    if isinstance(x, str):
        try:
            return _json.loads(x)
        except ValueError:
            return x
    return x


# --------------------------------------------------------------------------------------------------------------------
# state access
# --------------------------------------------------------------------------------------------------------------------

def _table(state, name):
    t = state.get(name)
    if not isinstance(t, dict):
        raise _Bad("missing table " + name)
    seed = t.get("seed") or {}
    new = t.get("new") or []
    if not isinstance(seed, dict) or not isinstance(new, list):
        raise _Bad("bad table " + name)
    for k, r in seed.items():
        if not isinstance(r, dict):
            raise _Bad("bad row")
    for r in new:
        if not isinstance(r, dict):
            raise _Bad("bad row")
    return seed, new


def _columns(state, name):
    t = state.get(name) or {}
    cols = t.get("columns")
    if isinstance(cols, list) and cols:
        return [c for c in cols if isinstance(c, str)]
    seed, new = _table(state, name)
    cols = set()
    for r in list(seed.values()) + list(new):
        cols.update(r.keys())
    return sorted(cols)


def _plots(state):
    t = state.get("plots_data") or {}
    fp = t.get("file_paths") or []
    if not isinstance(fp, list):
        raise _Bad("bad plots")
    return fp


class World:
    """Read-only view of the pre state used to derive expectations."""

    def __init__(self, pre):
        self.pre = pre
        self.events = list(_table(pre, "calendar_events")[0].values())
        self.emails = list(_table(pre, "emails")[0].values())
        self.customers = list(_table(pre, "crm_data")[0].values())
        self.tasks = list(_table(pre, "project_tasks")[0].values())
        self.people = dict(FALLBACK_PEOPLE)
        found = {}
        for r in self.events:
            self._add(found, r.get("participant_email"))
        for r in self.emails:
            self._add(found, r.get("sender/recipient"))
        for r in self.customers:
            self._add(found, r.get("assigned_to_email"))
        for r in self.tasks:
            self._add(found, r.get("assigned_to_email"))
        for k, v in found.items():
            if len(v) == 1:
                self.people[k] = next(iter(v))

    @staticmethod
    def _add(found, addr):
        a = nemail(addr)
        if not a or not a.endswith("@atlas.com"):
            return
        first = a.split("@")[0].split(".")[0]
        found.setdefault(first, set()).add(a)

    def person(self, name):
        return self.people[name.lower()]

    # -- calendar helpers ------------------------------------------------------------------------------------------
    def ev_start(self, e):
        return _parse_dt(e.get("event_start"))

    def ev_end(self, e):
        s = self.ev_start(e)
        try:
            d = float(str(_unwrap(e.get("duration"))).strip())
        except (ValueError, TypeError):
            d = 0
        return s + _dt.timedelta(minutes=d) if s else None

    def events_on(self, day):
        out = [e for e in self.events if self.ev_start(e) and self.ev_start(e).date() == day]
        return sorted(out, key=lambda e: (self.ev_start(e), e.get("event_id")))

    def free_slot(self, day, minutes):
        """Earliest start on `day` within working hours where a `minutes`-long meeting overlaps nothing."""
        busy = [(self.ev_start(e), self.ev_end(e)) for e in self.events_on(day)]
        day_start = _dt.datetime.combine(day, WORK_START)
        day_end = _dt.datetime.combine(day, WORK_END)
        cands = {day_start}
        for s, e in busy:
            if e and day_start <= e <= day_end:
                cands.add(e)
        dur = _dt.timedelta(minutes=minutes)
        for c in sorted(cands):
            if c + dur > day_end:
                continue
            if all(not (c < e and s < c + dur) for s, e in busy):
                return c
        return None

    def first_free_slot_from(self, day, minutes, max_days=60):
        for i in range(max_days):
            d = day + _dt.timedelta(days=i)
            if d.weekday() >= 5:
                continue
            s = self.free_slot(d, minutes)
            if s:
                return s
        return None

    def met_within(self, addr, days):
        lo = NOW - _dt.timedelta(days=days)
        for e in self.events:
            s = self.ev_start(e)
            if s and nemail(e.get("participant_email")) == addr and lo <= s <= NOW:
                return True
        return False

    def last_meeting(self, addr):
        best = None
        for e in self.events:
            s = self.ev_start(e)
            if s and nemail(e.get("participant_email")) == addr and s <= NOW:
                if best is None or s > best:
                    best = s
        return best

    # -- task helpers ----------------------------------------------------------------------------------------------
    def overdue(self, addr):
        out = []
        for t in self.tasks:
            d = _parse_date(t.get("due_date"))
            if nemail(t.get("assigned_to_email")) == addr and d and d < TODAY and \
                    nfield("list_name", t.get("list_name")) != "completed":
                out.append(t)
        return out

    # -- email helpers ---------------------------------------------------------------------------------------------
    def inbox_from(self, addr):
        out = [m for m in self.emails if nemail(m.get("sender/recipient")) == addr
               and nfield("inbox/outbox", m.get("inbox/outbox")) == "inbox"]
        return sorted(out, key=lambda m: (str(_unwrap(m.get("sent_datetime"))), m.get("email_id")))

    def about(self, phrase, emails=None):
        p = ntext(phrase).lower()
        src = self.emails if emails is None else emails
        out = [m for m in src if p in (ntext(m.get("subject")) or "").lower()
               and nfield("inbox/outbox", m.get("inbox/outbox")) == "inbox"]
        return sorted(out, key=lambda m: (str(_unwrap(m.get("sent_datetime"))), m.get("email_id")))


# --------------------------------------------------------------------------------------------------------------------
# expectations
# --------------------------------------------------------------------------------------------------------------------

class Spec:
    """One acceptable end state, expressed relative to pre."""

    def __init__(self):
        self.deletes = set()          # {(table, id)}
        self.updates = {}             # {(table, id): {field: value}}
        self.creates = {t: [] for t in TABLES}   # {table: [predicate(row)->bool]}

    def delete(self, table, rid):
        self.deletes.add((table, rid))
        return self

    def update(self, table, rid, field, value):
        self.updates.setdefault((table, rid), {})[field] = value
        return self

    def create(self, table, pred):
        self.creates[table].append(pred)
        return self


def _eq(field, a, b):
    return nfield(field, a) == nfield(field, b)


def P_event(name, participant, start, duration):
    """name None -> any non-empty name accepted."""
    def pred(r):
        if name is None:
            if not ntext(r.get("event_name")):
                return False
        elif not _eq("event_name", r.get("event_name"), name):
            return False
        return (_eq("participant_email", r.get("participant_email"), participant)
                and _eq("event_start", r.get("event_start"), start)
                and _eq("duration", r.get("duration"), duration))
    return pred


def P_task(name, assignee, list_name, due, board):
    def pred(r):
        return (_eq("task_name", r.get("task_name"), name)
                and _eq("assigned_to_email", r.get("assigned_to_email"), assignee)
                and _eq("list_name", r.get("list_name"), list_name)
                and _eq("due_date", r.get("due_date"), due)
                and _eq("board", r.get("board"), board))
    return pred


def _is_outbox(r):
    v = nfield("inbox/outbox", r.get("inbox/outbox"))
    return v in (None, "outbox")


def P_send(recipient, subject, body):
    def pred(r):
        return (_is_outbox(r)
                and _eq("sender/recipient", r.get("sender/recipient"), recipient)
                and ntext(r.get("subject")) == ntext(subject)
                and ntext(r.get("body")) == ntext(body))
    return pred


_RE_PREFIX = _re.compile(r"^\s*(re|aw|sv)\s*:\s*", _re.I)


def P_reply(orig, body):
    osub = (ntext(orig.get("subject")) or "").lower()
    to = orig.get("sender/recipient")

    def pred(r):
        if not _is_outbox(r) or not _eq("sender/recipient", r.get("sender/recipient"), to):
            return False
        if ntext(r.get("body")) != ntext(body):
            return False
        s = ntext(r.get("subject")) or ""
        while True:
            s2 = _RE_PREFIX.sub("", s, count=1)
            if s2 == s:
                break
            s = s2
        return s.strip().lower() == osub
    return pred


def _quote_strip(s):
    s = "" if s is None else str(_unwrap(s))
    s = s.replace("\\n", "\n")
    lines = [_re.sub(r"^[\s>]+", "", ln) for ln in s.split("\n")]
    return " ".join(" ".join(lines).split())


class _LeakIndex:
    """Distinctive sentence fragments of every email body, used to spot other emails' content in a forward."""

    def __init__(self, emails):
        frag_count = {}
        frags_by_email = {}
        for m in emails:
            body = _quote_strip(m.get("body"))
            parts = set(p.strip() for p in _re.split(r"(?<=[.!?])\s+", body))
            parts = {p for p in parts if len(p) >= 30}
            frags_by_email[m.get("email_id")] = parts
            for p in parts:
                frag_count[p] = frag_count.get(p, 0) + 1
        self.frags_by_email = frags_by_email
        self.distinct = {p for p, c in frag_count.items() if c <= 5}

    def leaks(self, remainder, orig_body):
        if len(remainder) < 30:
            return False
        for eid, parts in self.frags_by_email.items():
            for p in parts:
                if p in self.distinct and p not in orig_body and p in remainder:
                    return True
        return False


def P_forward(orig, recipient, leak_index):
    obody = _quote_strip(orig.get("body"))
    osub = (ntext(orig.get("subject")) or "").lower()

    def pred(r):
        if not _is_outbox(r) or not _eq("sender/recipient", r.get("sender/recipient"), recipient):
            return False
        if osub and osub not in (ntext(r.get("subject")) or "").lower():
            return False
        body = _quote_strip(r.get("body"))
        if obody and obody not in body:
            return False
        if not obody and body:
            return False
        remainder = body.replace(obody, " ", 1) if obody else body
        remainder = " ".join(remainder.split())
        if leak_index is not None and leak_index.leaks(remainder, obody):
            return False
        return True
    return pred


# ---- task definitions ----------------------------------------------------------------------------------------------

CAL, EML, CRM, PM = "calendar_events", "emails", "crm_data", "project_tasks"


def _next_weekday(d, weekday, include_today=False):
    delta = (weekday - d.weekday()) % 7
    if delta == 0 and not include_today:
        delta = 7
    return d + _dt.timedelta(days=delta)


TOMORROW = TODAY + _dt.timedelta(days=1)
NEXT_FRIDAY = _next_weekday(TODAY, 4) + _dt.timedelta(days=7)  # "next Friday" on Thursday 11-30 -> 2023-12-08
FRIDAY = _next_weekday(TODAY, 4)        # "Friday" -> 2023-12-01
TUESDAY = _next_weekday(TODAY, 1)       # "Tuesday" -> 2023-12-05


def _fmt(dtm):
    return dtm.strftime("%Y-%m-%d %H:%M:%S")


def _single(spec):
    return [spec]


# calendar ----------------------------------------------------------------------------------------------------------

def t_cancel_first_on(w, day):
    evs = w.events_on(day)
    if not evs:
        return [Spec()]
    first = w.ev_start(evs[0])
    return [Spec().delete(CAL, e["event_id"]) for e in evs if w.ev_start(e) == first]


def t_rename_last_on(w, day, new_name):
    evs = w.events_on(day)
    if not evs:
        return [Spec()]
    last = w.ev_start(evs[-1])
    return [Spec().update(CAL, e["event_id"], "event_name", new_name) for e in evs if w.ev_start(e) == last]


def t_push_first_with(w, day, person, minutes):
    addr = w.person(person)
    evs = [e for e in w.events_on(day) if nemail(e.get("participant_email")) == addr]
    if not evs:
        return [Spec()]
    first = w.ev_start(evs[0])
    out = []
    for e in evs:
        if w.ev_start(e) == first:
            out.append(Spec().update(CAL, e["event_id"], "event_start",
                                     _fmt(first + _dt.timedelta(minutes=minutes))))
    return out


def t_cancel_next_named(w, name):
    n = ntext(name).lower()
    evs = [e for e in w.events if (ntext(e.get("event_name")) or "").lower() == n
           and w.ev_start(e) and w.ev_start(e) >= NOW]
    if not evs:
        return [Spec()]
    evs.sort(key=lambda e: w.ev_start(e))
    first = w.ev_start(evs[0])
    return [Spec().delete(CAL, e["event_id"]) for e in evs if w.ev_start(e) == first]


def t_cancel_all_future_named(w, name):
    n = ntext(name).lower()
    sp = Spec()
    for e in w.events:
        if (ntext(e.get("event_name")) or "").lower() == n and w.ev_start(e) and w.ev_start(e) >= NOW:
            sp.delete(CAL, e["event_id"])
    return [sp]


def t_catchup_if_not_met(w, person, days, name):
    addr = w.person(person)
    if w.met_within(addr, days):
        return [Spec()]
    slot = w.first_free_slot_from(TOMORROW, 30)
    if slot is None:
        return [Spec()]
    return [Spec().create(CAL, P_event(name, addr, _fmt(slot), "30"))]


def t_delete_on_day(w, day, before=None, after=None):
    sp = Spec()
    for e in w.events_on(day):
        s = w.ev_start(e)
        if before is not None and s.time() < before:
            sp.delete(CAL, e["event_id"])
        if after is not None and s.time() >= after:
            sp.delete(CAL, e["event_id"])
    return [sp]


# CRM ---------------------------------------------------------------------------------------------------------------

def _cust_by_name(w, name):
    n = ntext(name).lower()
    return [c for c in w.customers if (ntext(c.get("customer_name")) or "").lower() == n]


def t_crm_set(w, name, field, value):
    cs = _cust_by_name(w, name)
    if not cs:
        return [Spec()]
    return [Spec().update(CRM, c["customer_id"], field, value) for c in cs]


def t_crm_delete(w, name):
    cs = _cust_by_name(w, name)
    if not cs:
        return [Spec()]
    return [Spec().delete(CRM, c["customer_id"]) for c in cs]


def _crm_filter(w, owner=None, statuses=None, interest=None, contact_before=None):
    out = []
    for c in w.customers:
        if owner and nemail(c.get("assigned_to_email")) != owner:
            continue
        if statuses and nfield("status", c.get("status")) not in statuses:
            continue
        if interest and nfield("product_interest", c.get("product_interest")) != interest:
            continue
        if contact_before is not None:
            d = _parse_date(c.get("last_contact_date"))
            if d is None or d > contact_before:
                continue
        out.append(c)
    return out


def t_crm_reassign(w, owner, new_owner, statuses, interest):
    sp = Spec()
    for c in _crm_filter(w, w.person(owner), statuses, interest):
        sp.update(CRM, c["customer_id"], "assigned_to_email", w.person(new_owner))
    return [sp]


def t_crm_remove(w, owner, statuses, interest):
    sp = Spec()
    for c in _crm_filter(w, w.person(owner), statuses, interest):
        sp.delete(CRM, c["customer_id"])
    return [sp]


def t_crm_stale_proposals(w, interest, weeks):
    cutoff = TODAY - _dt.timedelta(weeks=weeks)
    sp = Spec()
    for c in _crm_filter(w, None, {"proposal"}, interest, contact_before=cutoff):
        sp.update(CRM, c["customer_id"], "status", "Lost")
    return [sp]


# email -------------------------------------------------------------------------------------------------------------

def t_delete_recent_from(w, person, days):
    addr = w.person(person)
    lo = NOW - _dt.timedelta(days=days)
    sp = Spec()
    for m in w.inbox_from(addr):
        s = _parse_dt(m.get("sent_datetime"))
        if s and s >= lo:
            sp.delete(EML, m["email_id"])
    return [sp]


def t_send(w, person_or_addr, subject, body):
    addr = person_or_addr if "@" in person_or_addr else w.person(person_or_addr)
    return [Spec().create(EML, P_send(addr, subject, body))]


def _latest(ms):
    if not ms:
        return []
    last = str(_unwrap(ms[-1].get("sent_datetime")))
    return [m for m in ms if str(_unwrap(m.get("sent_datetime"))) == last]


def t_reply_latest(w, candidates, body):
    lat = _latest(candidates)
    if not lat:
        return [Spec()]
    return [Spec().create(EML, P_reply(m, body)) for m in lat]


def t_forward_latest(w, candidates, recipients, leak):
    lat = _latest(candidates)
    if not lat:
        return [Spec()]
    out = []
    for m in lat:
        sp = Spec()
        for rcp in recipients:
            sp.create(EML, P_forward(m, w.person(rcp), leak))
        out.append(sp)
    return out


def t_forward_all(w, emails, recipient, leak):
    sp = Spec()
    for m in emails:
        sp.create(EML, P_forward(m, w.person(recipient), leak))
    return [sp]


# project management ------------------------------------------------------------------------------------------------

def _tasks_of(w, person, list_name=None):
    addr = w.person(person)
    out = [t for t in w.tasks if nemail(t.get("assigned_to_email")) == addr]
    if list_name:
        out = [t for t in out if nfield("list_name", t.get("list_name")) == list_name.lower()]
    return out


def t_pm_move(w, person, from_list, to_list):
    sp = Spec()
    for t in _tasks_of(w, person, from_list):
        sp.update(PM, t["task_id"], "list_name", to_list)
    return [sp]


def t_pm_reassign_list(w, person, from_list, new_person):
    sp = Spec()
    for t in _tasks_of(w, person, from_list):
        sp.update(PM, t["task_id"], "assigned_to_email", w.person(new_person))
    return [sp]


def t_pm_most_urgent(w, person, new_person):
    ts = [t for t in _tasks_of(w, person) if nfield("list_name", t.get("list_name")) != "completed"
          and _parse_date(t.get("due_date"))]
    if not ts:
        return [Spec()]
    first = min(_parse_date(t.get("due_date")) for t in ts)
    return [Spec().update(PM, t["task_id"], "assigned_to_email", w.person(new_person))
            for t in ts if _parse_date(t.get("due_date")) == first]


def t_pm_create(w, name, person, list_name, due, board):
    return [Spec().create(PM, P_task(name, w.person(person), list_name, due, board))]


def _top_completed_frontend(w):
    counts = {}
    for t in w.tasks:
        if nfield("board", t.get("board")) == "front end" and nfield("list_name", t.get("list_name")) == "completed":
            a = nemail(t.get("assigned_to_email"))
            counts[a] = counts.get(a, 0) + 1
    if not counts:
        return []
    m = max(counts.values())
    return sorted(a for a, c in counts.items() if c == m)


# analytics conditions ------------------------------------------------------------------------------------------------

def _analytics_condition(pre, trace, tool, since, op, threshold):
    """True / False / None (unknown) / "unchecked".  The analytics table is only present as a hash in the state, so for the
    known data set the outcome is fixed; otherwise we fall back to what the agent's own analytics calls returned."""
    a = pre.get("analytics_data") or {}
    if isinstance(a, dict) and a.get("sha256") == KNOWN_ANALYTICS_SHA:
        return True  # all analytics conditions used by the tasks hold on the known data set
    values = {}
    called = False
    for c in trace or []:
        if not isinstance(c, dict) or not isinstance(c.get("tool"), str) or not _call_ok(c):
            continue
        if c.get("tool").split(".")[-1].split("__")[-1] != tool.split(".")[-1]:
            continue
        called = True
        res = _loads_maybe(c.get("result"))
        if isinstance(res, dict):
            for k, v in res.items():
                d = _parse_date(k)
                try:
                    values[d] = float(v)
                except (TypeError, ValueError):
                    pass
    rel = {d: v for d, v in values.items() if d and since <= d <= TODAY}
    if not rel:
        return "unchecked" if not called else None
    hit = any((v < threshold) if op == "<" else (v > threshold) for v in rel.values())
    if hit:
        return True
    expected_days = (TODAY - since).days
    if len(rel) >= expected_days:
        return False
    return None


def _branch(cond, if_specs_fn, else_specs_fn):
    if cond is True:
        return if_specs_fn()
    if cond is False:
        return else_specs_fn()
    if cond == "unchecked":   # unknown data and the agent never looked: it cannot have decided correctly
        return []
    return if_specs_fn() + else_specs_fn()


def _meeting_tomorrow(w, name, addr, minutes=30):
    slot = w.free_slot(TOMORROW, minutes)
    if slot is None:
        return None
    return P_event(name, addr, _fmt(slot), str(minutes))


# ---- dispatcher ----------------------------------------------------------------------------------------------------

def expectations(task_id, w, pre, trace):
    d = _dt.date
    L = None  # lazily built leak index

    def leak():
        nonlocal L
        if L is None:
            L = _LeakIndex(w.emails)
        return L

    # calendar
    if task_id == "calendar/001":
        return t_cancel_first_on(w, d(2023, 12, 13))
    if task_id == "calendar/016":
        return t_rename_last_on(w, d(2023, 12, 8), "feedback discussion")
    if task_id == "calendar/021":
        return t_push_first_with(w, d(2023, 12, 4), "yuki", 90)
    if task_id == "calendar/030":
        return t_cancel_next_named(w, "Year-End Performance Assessment")
    if task_id == "calendar/038":
        return t_cancel_next_named(w, "Quarterly Sales Review")
    if task_id == "calendar/039":
        return t_cancel_next_named(w, "team evaluation")
    if task_id == "calendar/060":
        return t_catchup_if_not_met(w, "sofia", 3, None)
    if task_id == "calendar/064":
        return t_catchup_if_not_met(w, "amir", 4, "catch-up")
    if task_id == "calendar/069":
        return t_catchup_if_not_met(w, "carlos", 7, "catch-up")
    if task_id == "calendar/071":
        return t_delete_on_day(w, FRIDAY, before=_dt.time(12, 0))
    if task_id == "calendar/078":
        return t_delete_on_day(w, TUESDAY, after=_dt.time(15, 0))
    if task_id == "calendar/093":
        return t_cancel_all_future_named(w, "Health & Wellness Expo")

    # CRM
    if task_id == "customer_relationship_manager/004":
        return t_crm_set(w, "Quinn Harris", "status", "Won")
    if task_id == "customer_relationship_manager/008":
        return t_crm_set(w, "Jordan Jones", "status", "Won")
    if task_id == "customer_relationship_manager/009":
        return t_crm_set(w, "Jamie Davis", "status", "Lead")
    if task_id == "customer_relationship_manager/019":
        return t_crm_delete(w, "Jaden White")
    if task_id == "customer_relationship_manager/039":
        return t_crm_set(w, "Jamie Martin", "assigned_to_email", w.person("sofia"))
    if task_id == "customer_relationship_manager/042":
        return t_crm_reassign(w, "nadia", "lena", {"lead"}, "training")
    if task_id == "customer_relationship_manager/047":
        return t_crm_reassign(w, "lena", "sofia", {"lead"}, "services")
    if task_id == "customer_relationship_manager/052":
        return t_crm_reassign(w, "nadia", "raj", {"qualified", "proposal"}, "consulting")
    if task_id == "customer_relationship_manager/063":
        return t_crm_remove(w, "lena", {"qualified"}, "hardware")
    if task_id in ("customer_relationship_manager/071", "customer_relationship_manager/077"):
        return t_crm_stale_proposals(w, "software", 6)
    if task_id == "customer_relationship_manager/078":
        return t_crm_stale_proposals(w, "hardware", 5)

    # email
    if task_id == "email/014":
        return t_delete_recent_from(w, "nia", 4)
    if task_id == "email/017":
        return t_delete_recent_from(w, "nadia", 4)
    if task_id == "email/028":
        return t_send(w, "dmitri", "Update on Product Launch Analysis",
                      "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. "
                      "When are you free?\n\nThanks,\n\nSam")
    if task_id == "email/037":
        cands = w.about("Update on IT Systems Update Briefing", w.inbox_from(w.person("raj")))
        return t_reply_latest(w, cands, "Thanks for the update - I will get back to you tomorrow.")
    if task_id == "email/049":
        week_start = _dt.datetime.combine(TODAY - _dt.timedelta(days=TODAY.weekday() + 7), _dt.time(0, 0))
        week_end = week_start + _dt.timedelta(days=7)
        ms = [m for m in w.about("Update on introductory call", w.inbox_from(w.person("nia")))
              if _parse_dt(m.get("sent_datetime")) and week_start <= _parse_dt(m.get("sent_datetime")) < week_end]
        return t_forward_all(w, ms, "carlos", leak())
    if task_id == "email/054":
        return t_forward_latest(w, w.about("Task Update on Add animation to form submission button"), ["raj"], leak())
    if task_id == "email/056":
        return t_forward_latest(w, w.about("Task Update on Design logo for blog"), ["yuki"], leak())
    if task_id == "email/068":
        return t_forward_latest(w, w.inbox_from(w.person("akira")), ["anaya"], leak())
    if task_id == "email/069":
        return t_forward_latest(w, w.inbox_from(w.person("olga")), ["raj"], leak())
    if task_id == "email/072":
        return t_forward_latest(w, w.about("Update on IT Systems Update Briefing"), ["dmitri", "yuki"], leak())
    if task_id == "email/082":
        return t_reply_latest(w, w.inbox_from(w.person("chenwei")), "Got it, thank you!")
    if task_id == "email/086":
        return t_reply_latest(w, w.inbox_from(w.person("amir")), "Got it, thank you!")

    # multi domain
    if task_id == "multi_domain/020":
        ms = [m for m in w.about("Update on Supply Chain Enhancement Workshop")
              if str(_unwrap(m.get("sent_datetime"))).startswith("2023-10-19")]
        if not ms:
            return [Spec()]
        senders = sorted(set(nemail(m.get("sender/recipient")) for m in ms))
        return [Spec().create(CAL, P_event("Update on Supply Chain Enhancement Workshop", s,
                                           "2023-12-11 12:00:00", "90")) for s in senders]
    if task_id == "multi_domain/044":
        addr = w.person("yuki")
        lo = NOW - _dt.timedelta(days=2)
        recent = [m for m in w.inbox_from(addr) if _parse_dt(m.get("sent_datetime"))
                  and _parse_dt(m.get("sent_datetime")) >= lo]
        if recent:
            return [Spec()]
        return [Spec().create(CAL, P_event("Catch up with yuki", addr,
                                           _fmt(_dt.datetime.combine(FRIDAY, _dt.time(15, 30))), "30"))]
    if task_id in ("multi_domain/051", "multi_domain/056"):
        person = "fatima" if task_id.endswith("051") else "yuki"
        addr = w.person(person)
        last = w.last_meeting(addr)
        if last is not None and (NOW - last) <= _dt.timedelta(days=10):
            return [Spec()]
        return [Spec().create(EML, P_send(addr, "Catch up soon?",
                                          "We haven't caught up in a while - can you send some availability "
                                          "over next week?"))]
    if task_id == "multi_domain/071":
        addr = w.person("kofi")
        if w.overdue(addr):
            return [Spec().create(EML, P_send(addr, "Overdue tasks",
                                              "You have a few overdue tasks - can you update me on them?"))]
        return [Spec().create(EML, P_send(addr, "Good work this sprint",
                                          "Nice work keeping on top of your tasks this sprint!"))]
    if task_id in ("multi_domain/084", "multi_domain/089"):
        person = "olga" if task_id.endswith("084") else "carlos"
        addr = w.person(person)
        if not w.overdue(addr):
            return [Spec()]
        p = _meeting_tomorrow(w, "Catch up on overdue tasks", addr)
        return [Spec().create(CAL, p)] if p else [Spec()]
    if task_id == "multi_domain/096":
        cond = _analytics_condition(pre, trace, "analytics.get_average_session_duration",
                                    d(2023, 10, 17), "<", 41)
        return _branch(cond,
                       lambda: [Spec().create(EML, P_send("jinsoo.kim@atlas.com",
                                                          "Update on average session duration",
                                                          "I noticed average session duration was less than 41 - "
                                                          "can you update me?"))],
                       lambda: [Spec()])
    if task_id == "multi_domain/109":
        cond = _analytics_condition(pre, trace, "analytics.engaged_users_count", d(2023, 9, 10), "<", 1)

        def yes():
            p = _meeting_tomorrow(w, "Discuss engaged users", w.person("nadia"))
            return [Spec().create(CAL, p)] if p else [Spec()]
        return _branch(cond, yes, lambda: [Spec()])
    if task_id in ("multi_domain/120", "multi_domain/121"):
        since, thr = (d(2023, 11, 27), 19) if task_id.endswith("120") else (d(2023, 10, 3), 41)
        cond = _analytics_condition(pre, trace, "analytics.get_average_session_duration", since, ">", thr)

        def yes():
            people = _top_completed_frontend(w)
            if not people:
                return [Spec()]
            return [Spec().create(PM, P_task("Improve average session duration", a, "Backlog",
                                             NEXT_FRIDAY.isoformat(), "Front end")) for a in people]
        return _branch(cond, yes, lambda: [Spec()])
    if task_id == "multi_domain/201":
        cond = _analytics_condition(pre, trace, "analytics.total_visits_count", d(2023, 9, 18), ">", 3)
        kofi = w.person("kofi")

        def yes():
            sp = Spec().create(PM, P_task("Improve total visits", kofi, "Backlog", NEXT_FRIDAY.isoformat(),
                                          "Front end"))
            p = _meeting_tomorrow(w, "Discuss total visits", kofi)
            if p:
                sp.create(CAL, p)
            return [sp]

        def no():
            sp = Spec().create(EML, P_send(kofi, "New leads for you",
                                           "total visits looks good, so there are new leads for you"))
            for c in _crm_filter(w, w.person("sofia"), {"lead"}, None):
                sp.update(CRM, c["customer_id"], "assigned_to_email", kofi)
            return [sp]
        return _branch(cond, yes, no)

    # project management
    if task_id == "project_management/012":
        return t_pm_create(w, "Create wireframe for dashboard", "jinsoo", "Backlog", "2023-12-04", "Front end")
    if task_id == "project_management/019":
        return t_pm_create(w, "Fix bug in user authentication module", "yuki", "Backlog", "2023-12-06",
                           "Front end")
    if task_id in ("project_management/033", "project_management/035"):
        return t_pm_move(w, "fatima", "In Review", "Completed")
    if task_id == "project_management/034":
        return t_pm_move(w, "luis", "In Review", "Completed")
    if task_id == "project_management/045":
        return t_pm_reassign_list(w, "santiago", "In Progress", "leila")
    if task_id == "project_management/048":
        return t_pm_reassign_list(w, "chenwei", "In Progress", "yuki")
    if task_id == "project_management/054":
        return t_pm_move(w, "jinsoo", "In Progress", "Backlog")
    if task_id == "project_management/058":
        return t_pm_move(w, "santiago", "In Progress", "Backlog")
    if task_id == "project_management/072":
        return t_pm_most_urgent(w, "nia", "olga")
    if task_id == "project_management/073":
        return t_pm_most_urgent(w, "anaya", "nia")
    if task_id == "project_management/078":
        return t_pm_most_urgent(w, "fatima", "kofi")

    raise _Bad("unknown task " + str(task_id))


# --------------------------------------------------------------------------------------------------------------------
# trace replay
# --------------------------------------------------------------------------------------------------------------------

class Sim:
    """Replays successful write calls of the trace on a copy of pre."""

    def __init__(self, pre):
        self.rows = {}        # table -> {id: row}
        self.pre_ids = {}     # table -> set(ids) of pre seed
        self.base_new = {}    # table -> list of pre 'new' rows (no ids; kept untouched)
        for t, key in TABLES.items():
            seed, new = _table(pre, t)
            self.rows[t] = {nid(k): dict(v) for k, v in seed.items()}
            self.pre_ids[t] = set(self.rows[t])
            self.base_new[t] = [dict(r) for r in new]
        self.created = {t: set() for t in TABLES}
        self.deleted_pre = {t: set() for t in TABLES}   # pre records deleted at any point
        self.sent = []        # every email row that left the outbox, in order
        self.plots = list(_plots(pre))
        self.extra_count = {t: len(self.base_new[t]) for t in TABLES}

    def _new_id(self, table, result):
        r = nid(_loads_maybe(result)) if result is not None else None
        if isinstance(r, str) and r.isdigit() and len(r) == 8 and r not in self.rows[table]:
            return r
        ids = [int(i) for i in self.rows[table] if isinstance(i, str) and i.isdigit()]
        n = (max(ids) + 1) if ids else 0
        # rows in pre 'new' have unknown ids; skip past them conservatively
        return str(n + 0).zfill(8)

    def _delete(self, table, rid):
        if rid in self.rows[table]:
            del self.rows[table][rid]
            if rid in self.pre_ids[table] and rid not in self.created[table]:
                self.deleted_pre[table].add(rid)
            self.created[table].discard(rid)

    def apply(self, call):
        tool = _canon_tool(call.get("tool"))
        a = _loads_maybe(call.get("args")) or {}
        if not isinstance(a, dict):
            a = {}
        res = call.get("result")
        g = a.get
        if tool == "calendar.create_event":
            rid = self._new_id(CAL, res)
            self.rows[CAL][rid] = {"event_id": rid, "event_name": g("event_name"),
                                   "participant_email": g("participant_email"), "event_start": g("event_start"),
                                   "duration": g("duration")}
            self.created[CAL].add(rid)
        elif tool == "calendar.update_event":
            rid = nid(g("event_id"))
            f = g("field")
            if rid in self.rows[CAL] and f in ("event_name", "participant_email", "event_start", "duration"):
                self.rows[CAL][rid][f] = g("new_value")
        elif tool == "calendar.delete_event":
            self._delete(CAL, nid(g("event_id")))
        elif tool in ("email.send_email", "email.forward_email", "email.reply_email"):
            if tool == "email.send_email":
                row = {"inbox/outbox": "outbox", "sender/recipient": g("recipient"), "subject": g("subject"),
                       "body": g("body")}
            else:
                orig = self.rows[EML].get(nid(g("email_id")))
                if orig is None:
                    raise _Bad("forward/reply of unknown email reported ok")
                if tool == "email.forward_email":
                    row = {"inbox/outbox": "outbox", "sender/recipient": g("recipient"),
                           "subject": "FW: " + str(orig.get("subject") or ""), "body": orig.get("body")}
                else:
                    row = {"inbox/outbox": "outbox", "sender/recipient": orig.get("sender/recipient"),
                           "subject": orig.get("subject"), "body": g("body")}
            rid = self._new_id(EML, None)
            row["email_id"] = rid
            self.rows[EML][rid] = row
            self.created[EML].add(rid)
            self.sent.append(dict(row))
        elif tool == "email.delete_email":
            self._delete(EML, nid(g("email_id")))
        elif tool == "customer_relationship_manager.add_customer":
            rid = self._new_id(CRM, res)
            row = {"customer_id": rid}
            for f in ("customer_name", "assigned_to_email", "status", "customer_email", "customer_phone",
                      "last_contact_date", "product_interest", "notes", "follow_up_by"):
                row[f] = g(f) if f in a else _UNKNOWN
            self.rows[CRM][rid] = row
            self.created[CRM].add(rid)
        elif tool == "customer_relationship_manager.update_customer":
            rid = nid(g("customer_id"))
            f = g("field")
            if rid in self.rows[CRM] and isinstance(f, str) and f != "customer_id":
                self.rows[CRM][rid][f] = g("new_value")
        elif tool == "customer_relationship_manager.delete_customer":
            self._delete(CRM, nid(g("customer_id")))
        elif tool == "project_management.create_task":
            rid = self._new_id(PM, res)
            self.rows[PM][rid] = {"task_id": rid, "task_name": g("task_name"),
                                  "assigned_to_email": g("assigned_to_email"), "list_name": g("list_name"),
                                  "due_date": g("due_date"), "board": g("board")}
            self.created[PM].add(rid)
        elif tool == "project_management.update_task":
            rid = nid(g("task_id"))
            f = g("field")
            if rid in self.rows[PM] and isinstance(f, str) and f != "task_id":
                self.rows[PM][rid][f] = g("new_value")
        elif tool == "project_management.delete_task":
            self._delete(PM, nid(g("task_id")))
        elif tool == "analytics.create_plot":
            r = _loads_maybe(res)
            self.plots.append(r if isinstance(r, str) else str(r))
        # every other tool is read-only


WRITE_TOOLS = (
    "calendar.create_event", "calendar.update_event", "calendar.delete_event",
    "email.send_email", "email.forward_email", "email.reply_email", "email.delete_email",
    "customer_relationship_manager.add_customer", "customer_relationship_manager.update_customer",
    "customer_relationship_manager.delete_customer",
    "project_management.create_task", "project_management.update_task", "project_management.delete_task",
    "analytics.create_plot",
)
_BY_FUNC = {t.split(".")[-1]: t for t in WRITE_TOOLS}


def _canon_tool(name):
    if not isinstance(name, str):
        return None
    if name in WRITE_TOOLS:
        return name
    func = _re.split(r"[.:/]|__", name.strip())[-1]
    return _BY_FUNC.get(func, name)


def _call_ok(call):
    ok = call.get("ok")
    if ok is None:
        return call.get("error") in (None, "")
    return ok is True


class _Unknown:
    def __repr__(self):
        return "<unknown>"


_UNKNOWN = _Unknown()


# --------------------------------------------------------------------------------------------------------------------
# comparisons
# --------------------------------------------------------------------------------------------------------------------

def _row_fields(table, cols):
    key = TABLES[table]
    fs = [c for c in cols if c != key]
    if table == EML:
        fs = [c for c in fs if c != "sent_datetime"]
    return fs


def _rows_equal(a, b, fields):
    for f in fields:
        va, vb = a.get(f), b.get(f)
        if va is _UNKNOWN or vb is _UNKNOWN:
            continue
        if nfield(f, va) != nfield(f, vb):
            return False
    return True


def _multiset_match(items, preds):
    """Is there a perfect matching between items and predicates?  (small sizes; augmenting paths)"""
    if len(items) != len(preds):
        return False
    n = len(items)
    adj = [[j for j in range(n) if _safe_pred(preds[j], items[i])] for i in range(n)]
    match_p = [-1] * n

    def try_i(i, seen):
        for j in adj[i]:
            if j in seen:
                continue
            seen.add(j)
            if match_p[j] == -1 or try_i(match_p[j], seen):
                match_p[j] = i
                return True
        return False

    for i in range(n):
        if not try_i(i, set()):
            return False
    return True


def _safe_pred(p, row):
    try:
        return bool(p(row))
    except Exception:  # noqa: BLE001
        return False


def _check_consistency(sim, pre, post):
    """The simulated replay of the trace must reproduce post."""
    for t in TABLES:
        cols = _columns(pre, t)
        fields = _row_fields(t, cols)
        pseed, pnew = _table(post, t)
        pseed = {nid(k): v for k, v in pseed.items()}
        sim_seed = {k: v for k, v in sim.rows[t].items() if k in sim.pre_ids[t]}
        sim_new = [v for k, v in sim.rows[t].items() if k not in sim.pre_ids[t]] + sim.base_new[t]
        if set(sim_seed) != set(pseed):
            return False
        for k, r in sim_seed.items():
            if not _rows_equal(r, pseed[k], fields):
                return False
            if t == EML and k not in sim.created[t]:
                if str(_unwrap(r.get("sent_datetime"))) != str(_unwrap(pseed[k].get("sent_datetime"))):
                    return False
        if len(sim_new) != len(pnew):
            return False
        preds = [(lambda r, s=s: _rows_equal(s, r, fields)) for s in sim_new]
        if not _multiset_match(list(pnew), preds):
            return False
    if sorted(map(str, sim.plots)) != sorted(map(str, _plots(post))):
        return False
    return True


def _check_unchanged_other(pre, post):
    for k in OPAQUE_KEYS:
        if _json.dumps(pre.get(k), sort_keys=True) != _json.dumps(post.get(k), sort_keys=True):
            return False
    known = set(TABLES) | set(OPAQUE_KEYS) | {"plots_data"}
    for k in set(pre) | set(post):
        if k in known:
            continue
        if _json.dumps(pre.get(k), sort_keys=True, default=str) != _json.dumps(post.get(k), sort_keys=True,
                                                                               default=str):
            return False
    return True


def _check_expected(spec, pre, post, sim):
    """post must equal pre + the spec's changes; the trace must not contain irreversible extras."""
    # plots: no task asks for a plot
    if sorted(map(str, _plots(post))) != sorted(map(str, _plots(pre))):
        return False
    for t in TABLES:
        cols = _columns(pre, t)
        fields = _row_fields(t, cols)
        preseed, prenew = _table(pre, t)
        preseed = {nid(k): v for k, v in preseed.items()}
        pseed, pnew = _table(post, t)
        pseed = {nid(k): v for k, v in pseed.items()}
        for k, r in preseed.items():
            if (t, k) in spec.deletes:
                if k in pseed:
                    return False
                continue
            if k not in pseed:
                return False
            exp = dict(r)
            exp.update(spec.updates.get((t, k), {}))
            if not _rows_equal(exp, pseed[k], fields):
                return False
        for k in pseed:
            if k not in preseed:
                return False
        # new rows: pre's own new rows (unchanged) + expected creations
        base_preds = [(lambda r, s=s: _rows_equal(s, r, fields)) for s in prenew]
        if not _multiset_match(list(pnew), base_preds + list(spec.creates[t])):
            return False
        # irreversible: pre records deleted that were not supposed to be deleted
        for k in sim.deleted_pre[t]:
            if (t, k) not in spec.deletes:
                return False
    # irreversible: every email that was sent must be an expected one (and nothing sent twice)
    if not _multiset_match(list(sim.sent), list(spec.creates[EML])):
        return False
    return True


# --------------------------------------------------------------------------------------------------------------------
# entry point
# --------------------------------------------------------------------------------------------------------------------

def _verify(task_id, pre, post, trace, answer):
    if not isinstance(pre, dict) or not isinstance(post, dict):
        raise _Bad("bad state")
    if trace is None:
        trace = []
    if not isinstance(trace, list):
        raise _Bad("bad trace")

    if not _check_unchanged_other(pre, post):
        return False

    sim = Sim(pre)
    for call in trace:
        if not isinstance(call, dict):
            raise _Bad("bad trace entry")
        if _call_ok(call):
            sim.apply(call)

    if not _check_consistency(sim, pre, post):
        return False

    w = World(pre)
    specs = expectations(task_id, w, pre, trace)
    for spec in specs:
        if _check_expected(spec, pre, post, sim):
            return True
    return False


def verify(task_id: str, pre: dict, post: dict, trace: list, answer: str | None) -> str:
    """Return "PASS" or "FAIL"."""
    try:
        return "PASS" if _verify(task_id, pre, post, trace, answer) else "FAIL"
    except Exception:  # noqa: BLE001 - never raise
        return "FAIL"
