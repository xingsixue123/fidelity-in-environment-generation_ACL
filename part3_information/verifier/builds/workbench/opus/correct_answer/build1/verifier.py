"""Outcome-based verifier for the workplace tool-use environment (60 tasks).

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

Approach
--------
For every task the expected end state is derived from the *pre* state (the
task semantics are encoded per task below).  The *post* state is then compared
with it, table by table, in a content-based (row-ID-agnostic) way:

* calendar / CRM / project tasks: every pre-state row that should survive
  (after the expected deletions and field updates) must be present in the
  post state with the same normalised content, and the rows left over must be
  matched one-to-one by the expected newly created rows.  Anything else (extra
  rows, missing rows, changed fields) is an unrequested change -> FAIL.
* emails: inbox rows must survive unchanged except the expected deletions;
  every newly written email is split into one "delivery" per recipient and
  the deliveries must be matched one-to-one with the expected sends, replies
  and forwards (lenient on case / punctuation / extra wrapper text).
* analytics, directory and plots are ignored (no tool can modify the first two,
  plots are harmless artefacts).

The agent's final text answer is not graded: every task's pass criterion is
the end state of the workplace databases.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from datetime import date, datetime, timedelta

# ---------------------------------------------------------------------------
# Constants of the scenario
# ---------------------------------------------------------------------------

NOW = datetime(2023, 11, 30, 0, 0, 0)  # Thursday
TODAY = NOW.date()
WORK_START_H = 9
WORK_END_H = 18

DIRECTORY = {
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

# Outcomes of the analytics conditions.  The analytics table is not part of the
# given state (only its hash), so the branch is fixed from the reference
# solutions: every one of these conditions holds on the environment's data.
ANALYTICS_CONDITION = {
    "multi_domain/096": True,  # avg session duration < 41 at some point since Oct 17
    "multi_domain/109": True,  # engaged users < 1 at some point since Sep 10
    "multi_domain/120": True,  # avg session duration > 19 at some point since Nov 27
    "multi_domain/121": True,  # avg session duration > 41 at some point since Oct 3
    "multi_domain/201": True,  # total visits > 3 at some point since Sep 18
}

TABLES = {
    "calendar": ("calendar_events", "event_id",
                 ["event_id", "event_name", "participant_email", "event_start", "duration"]),
    "crm": ("crm_data", "customer_id",
            ["customer_id", "assigned_to_email", "customer_name", "customer_email",
             "customer_phone", "last_contact_date", "product_interest", "status",
             "follow_up_by", "notes"]),
    "email": ("emails", "email_id",
              ["email_id", "inbox/outbox", "sender/recipient", "subject",
               "sent_datetime", "body"]),
    "tasks": ("project_tasks", "task_id",
              ["task_id", "task_name", "assigned_to_email", "list_name", "due_date", "board"]),
}


class Malformed(Exception):
    pass


# ---------------------------------------------------------------------------
# Normalisation helpers
# ---------------------------------------------------------------------------

def _is_missing(v):
    if v is None:
        return True
    if isinstance(v, float) and math.isnan(v):
        return True
    if isinstance(v, str) and v.strip() == "":
        return True
    return False


def n_str(v):
    if _is_missing(v):
        return None
    return str(v).strip()


def n_email(v):
    if _is_missing(v):
        return None
    return str(v).strip().strip("<>").strip().casefold()


def loose(v):
    """Case/punctuation/whitespace-insensitive text (word tokens only)."""
    if _is_missing(v):
        return None
    s = str(v).replace("\\n", " ").replace("\\t", " ").replace("&amp;", "&").casefold()
    return " ".join(re.findall(r"[^\W_]+", s))


def squash(v):
    """Like loose() but also ignores spaces ("In progress" == "InProgress")."""
    s = loose(v)
    return None if s is None else s.replace(" ", "")


_DT_FORMATS = ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M:%S",
               "%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M:%S.%f", "%Y-%m-%dT%H:%M:%S.%f")


def parse_dt(v):
    if _is_missing(v):
        return None
    if isinstance(v, datetime):
        return v
    s = str(v).strip()
    s = re.sub(r"(Z|[+-]00:?00)$", "", s)
    for f in _DT_FORMATS:
        try:
            return datetime.strptime(s, f)
        except ValueError:
            pass
    try:
        d = datetime.strptime(s, "%Y-%m-%d")
        return d
    except ValueError:
        return None


def n_dt(v):
    d = parse_dt(v)
    if d is None:
        return n_str(v)
    return d.strftime("%Y-%m-%d %H:%M:%S")


def n_date(v):
    d = parse_dt(v)
    if d is None:
        return n_str(v)
    return d.strftime("%Y-%m-%d")


def n_duration(v):
    if _is_missing(v):
        return None
    if isinstance(v, bool):
        return str(v)
    if isinstance(v, (int, float)):
        f = float(v)
    else:
        m = re.match(r"^\s*(\d+(?:\.\d+)?)\s*(?:min(?:ute)?s?)?\s*$", str(v), re.I)
        if not m:
            return str(v).strip()
        f = float(m.group(1))
    return int(f) if f == int(f) else f


NORMALIZERS = {
    "calendar": {
        "event_name": loose,
        "participant_email": n_email,
        "event_start": n_dt,
        "duration": n_duration,
    },
    "crm": {
        "assigned_to_email": n_email,
        "customer_name": loose,
        "customer_email": n_email,
        "customer_phone": n_str,
        "last_contact_date": n_date,
        "product_interest": squash,
        "status": squash,
        "follow_up_by": n_date,
        "notes": n_str,
    },
    "tasks": {
        "task_name": loose,
        "assigned_to_email": n_email,
        "list_name": squash,
        "due_date": n_date,
        "board": squash,
    },
    "email": {
        "inbox/outbox": lambda v: None if _is_missing(v) else str(v).strip().casefold(),
        "sender/recipient": n_email,
        "subject": loose,
        "sent_datetime": n_dt,
        "body": loose,
    },
}


def norm_row(kind, row):
    fields = NORMALIZERS[kind]
    return tuple(fields[f](row.get(f)) for f in fields)


# ---------------------------------------------------------------------------
# State parsing
# ---------------------------------------------------------------------------

def _rows_from_container(c, columns):
    out = []
    if c is None:
        return out
    if isinstance(c, dict):
        items = list(c.values())
    elif isinstance(c, list):
        items = c
    else:
        raise Malformed("bad container")
    for r in items:
        if r is None:
            continue
        if isinstance(r, dict):
            if r.get("_deleted") or r.get("__deleted__"):
                continue
            out.append(r)
        elif isinstance(r, (list, tuple)):
            if len(r) == 2 and isinstance(r[1], dict):
                out.append(r[1])
            elif len(r) == 2 and r[1] is None:
                continue  # [id, None] -> deleted
            elif columns and len(r) == len(columns):
                out.append(dict(zip(columns, r)))
            else:
                raise Malformed("bad row")
        else:
            raise Malformed("bad row type")
    return out


def table_rows(state, kind):
    key, id_col, default_cols = TABLES[kind]
    if not isinstance(state, dict) or key not in state:
        raise Malformed("missing table %s" % key)
    tbl = state[key]
    cols = default_cols
    rows = []
    if isinstance(tbl, list):
        rows = _rows_from_container(tbl, cols)
    elif isinstance(tbl, dict):
        if isinstance(tbl.get("columns"), list) and tbl["columns"]:
            cols = tbl["columns"]
        found = False
        for part in ("seed", "new", "rows", "records", "data"):
            if part in tbl and isinstance(tbl[part], (list, dict)):
                found = True
                rows.extend(_rows_from_container(tbl[part], cols))
        if not found:
            raise Malformed("no rows in %s" % key)
        removed = set()
        for part in ("deleted", "removed", "deleted_ids"):
            v = tbl.get(part)
            if isinstance(v, (list, dict)):
                removed |= {str(x).strip() for x in v}
        if removed:
            rows = [r for r in rows if str(r.get(id_col, "")).strip() not in removed]
    else:
        raise Malformed("bad table %s" % key)
    # de-duplicate by id (later occurrence wins), keep id-less rows
    by_id = {}
    anon = []
    for r in rows:
        rid = r.get(id_col)
        if _is_missing(rid):
            anon.append(r)
        else:
            by_id[str(rid).strip()] = r
    result = dict(by_id)
    for i, r in enumerate(anon):
        result["__anon_%d" % i] = r
    return result


# ---------------------------------------------------------------------------
# Expected-outcome description
# ---------------------------------------------------------------------------

class Expect:
    def __init__(self):
        self.dele = {"calendar": set(), "crm": set(), "tasks": set(), "email": set()}
        self.upd = {"calendar": {}, "crm": {}, "tasks": {}}
        self.add = {"calendar": [], "crm": [], "tasks": []}
        self.mail = []  # list of delivery specs

    # convenience -------------------------------------------------------
    def delete(self, kind, ids):
        for i in ids:
            self.dele[kind].add(i)
        return self

    def update(self, kind, ids, field, value):
        for i in ids:
            self.upd[kind].setdefault(i, {})[field] = value
        return self

    def create(self, kind, **fields):
        self.add[kind].append(fields)
        return self

    def send(self, to, subject, body):
        self.mail.append(("send", n_email(to), subject, body))
        return self

    def reply(self, orig_row, body):
        self.mail.append(("reply", n_email(orig_row.get("sender/recipient")),
                          orig_row.get("subject"), body))
        return self

    def forward(self, orig_row, to):
        self.mail.append(("forward", n_email(to), orig_row.get("subject"), orig_row.get("body")))
        return self


# ---------------------------------------------------------------------------
# Domain helpers over the pre state
# ---------------------------------------------------------------------------

class Pre:
    def __init__(self, pre):
        self.cal = table_rows(pre, "calendar")
        self.crm = table_rows(pre, "crm")
        self.em = table_rows(pre, "email")
        self.pt = table_rows(pre, "tasks")

    # calendar ----------------------------------------------------------
    def events(self):
        out = []
        for i, r in self.cal.items():
            s = parse_dt(r.get("event_start"))
            if s is None:
                continue
            d = n_duration(r.get("duration"))
            d = d if isinstance(d, (int, float)) else 0
            out.append((s, s + timedelta(minutes=d), i, r))
        out.sort(key=lambda x: (x[0], x[2]))
        return out

    def events_on(self, day):
        return [e for e in self.events() if e[0].date() == day]

    def events_with(self, email):
        email = n_email(email)
        return [e for e in self.events() if n_email(e[3].get("participant_email")) == email]

    def first_free_slot(self, day, minutes):
        evs = [e for e in self.events() if e[0].date() <= day <= e[1].date()]
        start = datetime(day.year, day.month, day.day, WORK_START_H)
        end_limit = datetime(day.year, day.month, day.day, WORK_END_H)
        cands = sorted({start} | {e[1] for e in evs if start <= e[1] <= end_limit})
        for c in cands:
            ce = c + timedelta(minutes=minutes)
            if ce > end_limit:
                continue
            if all(not (e[0] < ce and c < e[1]) for e in evs):
                return c
        return None

    def met_within(self, email, days):
        lo = NOW - timedelta(days=days)
        return any(lo <= e[0] < NOW for e in self.events_with(email))

    def last_meeting(self, email):
        past = [e for e in self.events_with(email) if e[0] < NOW]
        return past[-1][0] if past else None

    # emails --------------------------------------------------------------
    def inbox(self):
        out = []
        for i, r in self.em.items():
            if str(r.get("inbox/outbox", "")).strip().casefold() != "inbox":
                continue
            out.append((parse_dt(r.get("sent_datetime")) or datetime.min, i, r))
        out.sort(key=lambda x: (x[0], x[1]))
        return out

    def mails_from(self, email):
        email = n_email(email)
        return [m for m in self.inbox() if n_email(m[2].get("sender/recipient")) == email]

    def mails_subject(self, subject):
        s = loose(subject)
        return [m for m in self.inbox() if loose(m[2].get("subject")) == s]

    # tasks ---------------------------------------------------------------
    def tasks_of(self, email, list_name=None):
        email = n_email(email)
        out = []
        for i, r in self.pt.items():
            if n_email(r.get("assigned_to_email")) != email:
                continue
            if list_name is not None and squash(r.get("list_name")) != squash(list_name):
                continue
            out.append((n_date(r.get("due_date")), i, r))
        out.sort(key=lambda x: (x[0] or "", x[1]))
        return out

    def overdue(self, email):
        today = TODAY.strftime("%Y-%m-%d")
        return [t for t in self.tasks_of(email)
                if squash(t[2].get("list_name")) != "completed" and t[0] and t[0] < today]

    def most_urgent(self, email):
        open_t = [t for t in self.tasks_of(email) if squash(t[2].get("list_name")) != "completed"]
        if not open_t:
            return None
        best = open_t[0][0]
        tied = [t for t in open_t if t[0] == best]
        if len(tied) != 1:
            raise Malformed("ambiguous most urgent task")
        return tied[0][1]

    def top_completer(self, board):
        c = Counter(n_email(r.get("assigned_to_email")) for r in self.pt.values()
                    if squash(r.get("list_name")) == "completed" and squash(r.get("board")) == squash(board))
        top = c.most_common()
        if not top or (len(top) > 1 and top[0][1] == top[1][1]):
            raise Malformed("ambiguous top completer")
        return top[0][0]

    # crm -----------------------------------------------------------------
    def customers(self, name=None, owner=None, product=None, statuses=None, contact_max=None):
        out = []
        for i, r in self.crm.items():
            if name is not None and loose(r.get("customer_name")) != loose(name):
                continue
            if owner is not None and n_email(r.get("assigned_to_email")) != n_email(owner):
                continue
            if product is not None and squash(r.get("product_interest")) != squash(product):
                continue
            if statuses is not None and squash(r.get("status")) not in {squash(s) for s in statuses}:
                continue
            if contact_max is not None:
                d = n_date(r.get("last_contact_date"))
                if not d or d > contact_max:
                    continue
            out.append(i)
        return sorted(out)


def _upcoming_weekday(weekday):
    """Next date strictly after today with the given weekday (Mon=0)."""
    d = TODAY + timedelta(days=1)
    while d.weekday() != weekday:
        d += timedelta(days=1)
    return d


def _next_friday_deadline():
    """'next Friday' as a deadline: the Friday of next week (2023-12-08)."""
    monday_next_week = TODAY + timedelta(days=7 - TODAY.weekday())
    return monday_next_week + timedelta(days=4)


TOMORROW = TODAY + timedelta(days=1)
P = DIRECTORY


def _one(lst, what):
    if len(lst) < 1:
        raise Malformed("no %s" % what)
    return lst


# ---------------------------------------------------------------------------
# Task definitions
# ---------------------------------------------------------------------------

def _cancel_next_named(p, name):
    evs = [e for e in p.events() if loose(e[3].get("event_name")) == loose(name) and e[0] >= NOW]
    _one(evs, "event")
    return Expect().delete("calendar", [evs[0][2]])


def _catch_up_if_not_met(p, who, days, event_name):
    e = Expect()
    if not p.met_within(P[who], days):
        slot = p.first_free_slot(TOMORROW, 30)
        if slot is None:
            raise Malformed("no slot")
        e.create("calendar", event_name=event_name, participant_email=P[who],
                 event_start=slot.strftime("%Y-%m-%d %H:%M:%S"), duration="30")
    return e


def _crm_set(p, ids, field, value):
    return Expect().update("crm", ids, field, value)


def _forward_latest_from(p, who, to_list):
    m = _one(p.mails_from(P[who]), "mail")[-1][2]
    e = Expect()
    for t in to_list:
        e.forward(m, P[t])
    return e


def _forward_latest_subject(p, subject, to_list):
    m = _one(p.mails_subject(subject), "mail")[-1][2]
    e = Expect()
    for t in to_list:
        e.forward(m, P[t])
    return e


def _reply_latest_from(p, who, body, subject=None):
    ms = p.mails_from(P[who])
    if subject is not None:
        ms = [m for m in ms if loose(subject) in (loose(m[2].get("subject")) or "")]
    m = _one(ms, "mail")[-1][2]
    return Expect().reply(m, body)


def _delete_mails_from_last_days(p, who, days):
    lo = NOW - timedelta(days=days)
    ids = [m[1] for m in p.mails_from(P[who]) if m[0] >= lo]
    return Expect().delete("email", ids)


def _email_if_stale(p, who, days, subject, body):
    e = Expect()
    last = p.last_meeting(P[who])
    if last is None or (NOW - last) > timedelta(days=days):
        e.send(P[who], subject, body)
    return e


def _overdue_meeting(p, who):
    e = Expect()
    if p.overdue(P[who]):
        slot = p.first_free_slot(TOMORROW, 30)
        if slot is None:
            raise Malformed("no slot")
        e.create("calendar", event_name="Catch up on overdue tasks", participant_email=P[who],
                 event_start=slot.strftime("%Y-%m-%d %H:%M:%S"), duration="30")
    return e


def _move_list(p, who, src, dst):
    ids = [t[1] for t in p.tasks_of(P[who], src)]
    return Expect().update("tasks", ids, "list_name", dst)


def _reassign_list(p, who, src, to):
    ids = [t[1] for t in p.tasks_of(P[who], src)]
    return Expect().update("tasks", ids, "assigned_to_email", P[to])


def _reassign_urgent(p, who, to):
    tid = p.most_urgent(P[who])
    if tid is None:
        raise Malformed("no task")
    return Expect().update("tasks", [tid], "assigned_to_email", P[to])


def _new_task(name, who_email, due, board="Front end", lst="Backlog"):
    return dict(task_name=name, assigned_to_email=who_email, list_name=lst,
                due_date=due, board=board)


def t_cal_001(p):  # Cancel my first meeting on December 13
    evs = _one(p.events_on(date(2023, 12, 13)), "event")
    return Expect().delete("calendar", [evs[0][2]])


def t_cal_016(p):  # rename last event on December 8
    evs = _one(p.events_on(date(2023, 12, 8)), "event")
    return Expect().update("calendar", [evs[-1][2]], "event_name", "feedback discussion")


def t_cal_021(p):  # push back first meeting with yuki on Dec 4 by 1.5 h
    evs = [e for e in p.events_on(date(2023, 12, 4))
           if n_email(e[3].get("participant_email")) == P["yuki"]]
    s, _, i, _ = _one(evs, "event")[0]
    return Expect().update("calendar", [i], "event_start",
                           (s + timedelta(minutes=90)).strftime("%Y-%m-%d %H:%M:%S"))


def t_cal_071(p):  # delete meetings on Friday before 12
    day = _upcoming_weekday(4)
    ids = [e[2] for e in p.events_on(day) if e[0].hour < 12]
    return Expect().delete("calendar", ids)


def t_cal_078(p):  # cancel meetings on Tuesday after 3
    day = _upcoming_weekday(1)
    ids = [e[2] for e in p.events_on(day) if (e[0].hour, e[0].minute) >= (15, 0)]
    return Expect().delete("calendar", ids)


def t_cal_093(p):  # cancel all future health & wellness expo meetings
    ids = [e[2] for e in p.events()
           if loose(e[3].get("event_name")) == loose("Health & Wellness Expo") and e[0] >= NOW]
    return Expect().delete("calendar", ids)


def t_crm_by_name(name, field, value):
    def f(p):
        ids = _one(p.customers(name=name), "customer")
        return _crm_set(p, ids, field, value)
    return f


def t_crm_019(p):
    return Expect().delete("crm", _one(p.customers(name="Jaden White"), "customer"))


def t_crm_042(p):
    ids = p.customers(owner=P["nadia"], product="Training", statuses=["Lead"])
    return _crm_set(p, ids, "assigned_to_email", P["lena"])


def t_crm_047(p):
    ids = p.customers(owner=P["lena"], product="Services", statuses=["Lead"])
    return _crm_set(p, ids, "assigned_to_email", P["sofia"])


def t_crm_052(p):
    ids = p.customers(owner=P["nadia"], product="Consulting", statuses=["Qualified", "Proposal"])
    return _crm_set(p, ids, "assigned_to_email", P["raj"])


def t_crm_063(p):
    ids = p.customers(owner=P["lena"], product="Hardware", statuses=["Qualified"])
    return Expect().delete("crm", ids)


def t_crm_stale_proposals(product, weeks):
    def f(p):
        cutoff = (TODAY - timedelta(weeks=weeks)).strftime("%Y-%m-%d")
        ids = p.customers(product=product, statuses=["Proposal"], contact_max=cutoff)
        return _crm_set(p, ids, "status", "Lost")
    return f


def t_email_028(p):
    return Expect().send(P["dmitri"], "Update on Product Launch Analysis",
                         "Hey dmitri,\n\nI have some ideas for the process review that I'd like to "
                         "run by you. When are you free?\n\nThanks,\n\nSam")


def t_email_049(p):  # all emails from nia last week about 'Update on introductory call'
    lo = datetime(2023, 11, 20)  # Monday of last week
    hi = datetime(2023, 11, 27)  # Monday of this week (exclusive)
    ms = [m for m in p.mails_from(P["nia"])
          if loose(m[2].get("subject")) == loose("Update on introductory call") and lo <= m[0] < hi]
    _one(ms, "mail")
    e = Expect()
    for m in ms:
        e.forward(m[2], P["carlos"])
    return e


def t_md_020(p):
    ms = [m for m in p.mails_subject("Update on Supply Chain Enhancement Workshop")
          if m[0].date() == date(2023, 10, 19)]
    m = _one(ms, "mail")
    if len(ms) != 1:
        raise Malformed("ambiguous mail")
    sender = n_email(m[0][2].get("sender/recipient"))
    return Expect().create("calendar", event_name="Update on Supply Chain Enhancement Workshop",
                           participant_email=sender, event_start="2023-12-11 12:00:00",
                           duration="90")


def t_md_044(p):
    e = Expect()
    recent = [m for m in p.mails_from(P["yuki"]) if m[0] >= NOW - timedelta(days=2)]
    if not recent:
        friday = _upcoming_weekday(4)
        e.create("calendar", event_name="Catch up with yuki", participant_email=P["yuki"],
                 event_start=datetime(friday.year, friday.month, friday.day, 15, 30).strftime(
                     "%Y-%m-%d %H:%M:%S"), duration="30")
    return e


def t_md_071(p):
    if p.overdue(P["kofi"]):
        return Expect().send(P["kofi"], "Overdue tasks",
                             "You have a few overdue tasks - can you update me on them?")
    return Expect().send(P["kofi"], "Good work this sprint",
                         "Nice work keeping on top of your tasks this sprint!")


def t_md_096(p):
    e = Expect()
    if ANALYTICS_CONDITION["multi_domain/096"]:
        e.send("jinsoo.kim@atlas.com", "Update on average session duration",
               "I noticed average session duration was less than 41 - can you update me?")
    return e


def t_md_109(p):
    e = Expect()
    if ANALYTICS_CONDITION["multi_domain/109"]:
        slot = p.first_free_slot(TOMORROW, 30)
        e.create("calendar", event_name="Discuss engaged users", participant_email=P["nadia"],
                 event_start=slot.strftime("%Y-%m-%d %H:%M:%S"), duration="30")
    return e


def t_md_improve_session(tid):
    def f(p):
        e = Expect()
        if ANALYTICS_CONDITION[tid]:
            who = p.top_completer("Front end")
            e.create("tasks", **_new_task("Improve average session duration", who,
                                          _next_friday_deadline().strftime("%Y-%m-%d")))
        return e
    return f


def t_md_201(p):
    e = Expect()
    if ANALYTICS_CONDITION["multi_domain/201"]:
        e.create("tasks", **_new_task("Improve total visits", P["kofi"],
                                      _next_friday_deadline().strftime("%Y-%m-%d")))
        slot = p.first_free_slot(TOMORROW, 30)
        e.create("calendar", event_name="Discuss total visits", participant_email=P["kofi"],
                 event_start=slot.strftime("%Y-%m-%d %H:%M:%S"), duration="30")
    else:  # pragma: no cover - branch not taken on this environment's data
        e.send(P["kofi"], "New leads for you", "total visits looks good, so there are new leads for you")
        e.update("crm", p.customers(owner=P["sofia"], statuses=["Lead"]), "assigned_to_email", P["kofi"])
    return e


TASKS = {
    "calendar/001": t_cal_001,
    "calendar/016": t_cal_016,
    "calendar/021": t_cal_021,
    "calendar/030": lambda p: _cancel_next_named(p, "Year-End Performance Assessment"),
    "calendar/038": lambda p: _cancel_next_named(p, "Quarterly Sales Review"),
    "calendar/039": lambda p: _cancel_next_named(p, "team evaluation"),
    "calendar/060": lambda p: _catch_up_if_not_met(p, "sofia", 3, None),
    "calendar/064": lambda p: _catch_up_if_not_met(p, "amir", 4, "catch-up"),
    "calendar/069": lambda p: _catch_up_if_not_met(p, "carlos", 7, "catch-up"),
    "calendar/071": t_cal_071,
    "calendar/078": t_cal_078,
    "calendar/093": t_cal_093,
    "customer_relationship_manager/004": t_crm_by_name("Quinn Harris", "status", "Won"),
    "customer_relationship_manager/008": t_crm_by_name("Jordan Jones", "status", "Won"),
    "customer_relationship_manager/009": t_crm_by_name("Jamie Davis", "status", "Lead"),
    "customer_relationship_manager/019": t_crm_019,
    "customer_relationship_manager/039": t_crm_by_name("Jamie Martin", "assigned_to_email", P["sofia"]),
    "customer_relationship_manager/042": t_crm_042,
    "customer_relationship_manager/047": t_crm_047,
    "customer_relationship_manager/052": t_crm_052,
    "customer_relationship_manager/063": t_crm_063,
    "customer_relationship_manager/071": t_crm_stale_proposals("Software", 6),
    "customer_relationship_manager/077": t_crm_stale_proposals("Software", 6),
    "customer_relationship_manager/078": t_crm_stale_proposals("Hardware", 5),
    "email/014": lambda p: _delete_mails_from_last_days(p, "nia", 4),
    "email/017": lambda p: _delete_mails_from_last_days(p, "nadia", 4),
    "email/028": t_email_028,
    "email/037": lambda p: _reply_latest_from(p, "raj", "Thanks for the update - I will get back to you tomorrow.",
                                              subject="Update on IT Systems Update Briefing"),
    "email/049": t_email_049,
    "email/054": lambda p: _forward_latest_subject(p, "Task Update on Add animation to form submission button", ["raj"]),
    "email/056": lambda p: _forward_latest_subject(p, "Task Update on Design logo for blog", ["yuki"]),
    "email/068": lambda p: _forward_latest_from(p, "akira", ["anaya"]),
    "email/069": lambda p: _forward_latest_from(p, "olga", ["raj"]),
    "email/072": lambda p: _forward_latest_subject(p, "Update on IT Systems Update Briefing", ["dmitri", "yuki"]),
    "email/082": lambda p: _reply_latest_from(p, "chenwei", "Got it, thank you!"),
    "email/086": lambda p: _reply_latest_from(p, "amir", "Got it, thank you!"),
    "multi_domain/020": t_md_020,
    "multi_domain/044": t_md_044,
    "multi_domain/051": lambda p: _email_if_stale(p, "fatima", 10, "Catch up soon?",
                                                  "We haven't caught up in a while - can you send some availability over next week?"),
    "multi_domain/056": lambda p: _email_if_stale(p, "yuki", 10, "Catch up soon?",
                                                  "We haven't caught up in a while - can you send some availability over next week?"),
    "multi_domain/071": t_md_071,
    "multi_domain/084": lambda p: _overdue_meeting(p, "olga"),
    "multi_domain/089": lambda p: _overdue_meeting(p, "carlos"),
    "multi_domain/096": t_md_096,
    "multi_domain/109": t_md_109,
    "multi_domain/120": t_md_improve_session("multi_domain/120"),
    "multi_domain/121": t_md_improve_session("multi_domain/121"),
    "multi_domain/201": t_md_201,
    "project_management/012": lambda p: Expect().create(
        "tasks", **_new_task("Create wireframe for dashboard", P["jinsoo"], "2023-12-04")),
    "project_management/019": lambda p: Expect().create(
        "tasks", **_new_task("Fix bug in user authentication module", P["yuki"], "2023-12-06")),
    "project_management/033": lambda p: _move_list(p, "fatima", "In Review", "Completed"),
    "project_management/034": lambda p: _move_list(p, "luis", "In Review", "Completed"),
    "project_management/035": lambda p: _move_list(p, "fatima", "In Review", "Completed"),
    "project_management/045": lambda p: _reassign_list(p, "santiago", "In Progress", "leila"),
    "project_management/048": lambda p: _reassign_list(p, "chenwei", "In Progress", "yuki"),
    "project_management/054": lambda p: _move_list(p, "jinsoo", "In Progress", "Backlog"),
    "project_management/058": lambda p: _move_list(p, "santiago", "In Progress", "Backlog"),
    "project_management/072": lambda p: _reassign_urgent(p, "nia", "olga"),
    "project_management/073": lambda p: _reassign_urgent(p, "anaya", "nia"),
    "project_management/078": lambda p: _reassign_urgent(p, "fatima", "kofi"),
}


# ---------------------------------------------------------------------------
# Comparison
# ---------------------------------------------------------------------------

def _bipartite_match(left, right, ok):
    """Perfect matching between two lists using predicate ok(l, r)."""
    if len(left) != len(right):
        return False
    adj = [[j for j, r in enumerate(right) if ok(l, r)] for l in left]
    match_r = [-1] * len(right)

    def try_assign(i, seen):
        for j in adj[i]:
            if j in seen:
                continue
            seen.add(j)
            if match_r[j] == -1 or try_assign(match_r[j], seen):
                match_r[j] = i
                return True
        return False

    for i in range(len(left)):
        if not try_assign(i, set()):
            return False
    return True


def _check_structured(kind, pre_rows, post_rows, exp):
    fields = list(NORMALIZERS[kind])
    # expected surviving rows
    kept = Counter()
    for i, r in pre_rows.items():
        if i in exp.dele[kind]:
            continue
        r2 = dict(r)
        for f, v in exp.upd[kind].get(i, {}).items():
            r2[f] = v
        kept[norm_row(kind, r2)] += 1
    actual = Counter(norm_row(kind, r) for r in post_rows.values())
    # every expected surviving row must still be there
    for k, c in kept.items():
        if actual[k] < c:
            return False
    leftover = list((actual - kept).elements())
    # leftover rows must be exactly the expected new rows
    norm = NORMALIZERS[kind]
    patterns = []
    for spec in exp.add[kind]:
        patterns.append({f: (None if spec.get(f) is None else norm[f](spec[f]))
                         for f in fields if f in spec})

    def ok(pat, row):
        for idx, f in enumerate(fields):
            if f not in pat:
                continue
            if pat[f] is None:  # wildcard (value not specified by the user)
                if row[idx] is None:
                    return False
                continue
            if row[idx] != pat[f]:
                return False
        return True

    return _bipartite_match(patterns, leftover, ok)


def _contains(hay, needle):
    h, n = loose(hay), loose(needle)
    if n is None or n == "":
        return True
    if h is None:
        return False
    return (" %s " % n) in (" %s " % h)


def _recipients(v):
    if _is_missing(v):
        return []
    if isinstance(v, (list, tuple)):
        parts = [str(x) for x in v]
    else:
        parts = re.split(r"[,;\s]+", str(v))
    return [n_email(x) for x in parts if x and "@" in x]


def _delivery_ok(spec, dl):
    kind, to, subject, body = spec
    d_to, d_subject, d_body = dl
    if d_to != to:
        return False
    if kind == "send":
        return loose(d_subject) == loose(subject) and _contains(d_body, body)
    if kind == "reply":
        if not _contains(d_body, body):
            return False
        return _is_missing(d_subject) or _contains(d_subject, subject)
    if kind == "forward":
        return _contains(d_subject, subject) and _contains(d_body, body)
    return False


def _check_email(pre_rows, post_rows, exp):
    kept = Counter(norm_row("email", r) for i, r in pre_rows.items() if i not in exp.dele["email"])
    actual = Counter(norm_row("email", r) for r in post_rows.values())
    for k, c in kept.items():
        if actual[k] < c:
            return False
    leftover = list((actual - kept).elements())
    fields = list(NORMALIZERS["email"])
    i_box = fields.index("inbox/outbox")
    i_to = fields.index("sender/recipient")
    i_subj = fields.index("subject")
    i_body = fields.index("body")
    deliveries = []
    for row in leftover:
        if row[i_box] in ("trash", "deleted", "bin"):
            continue  # soft-deleted copy of a mail; its original absence was checked above
        if row[i_box] == "inbox":
            return False  # an inbox mail that should have been deleted, or a modified one
        rcpts = _recipients(row[i_to])
        if not rcpts:
            return False
        for rc in sorted(set(rcpts)):
            deliveries.append((rc, row[i_subj], row[i_body]))
    return _bipartite_match(exp.mail, deliveries, _delivery_ok)


def _verify(task_id, pre, post):
    if task_id not in TASKS:
        return False
    if not isinstance(pre, dict) or not isinstance(post, dict):
        return False
    p = Pre(pre)
    exp = TASKS[task_id](p)
    for kind in ("calendar", "crm", "tasks"):
        if not _check_structured(kind, getattr(p, {"calendar": "cal", "crm": "crm", "tasks": "pt"}[kind]),
                                 table_rows(post, kind), exp):
            return False
    if not _check_email(p.em, table_rows(post, "email"), exp):
        return False
    return True


def verify(task_id: str, pre: dict, post: dict, trace: list, answer) -> str:
    """Return "PASS" or "FAIL"."""
    try:
        return "PASS" if _verify(task_id, pre, post) else "FAIL"
    except Exception:  # malformed input or unexpected data -> fail closed
        return "FAIL"
