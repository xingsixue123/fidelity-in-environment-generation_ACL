"""Grader for the workplace environment.

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

Grading is outcome based (every task's pass_means is "the end state of the workplace databases is what
the request requires"):
  * From `pre` the checker for a task derives one or more acceptable end states ("outcomes": rows to
    delete, field updates, and predicates that newly created rows must satisfy).  Several outcomes are
    produced only where the request is genuinely ambiguous.
  * `post` passes if it equals one acceptable outcome.  Tables are compared as multisets of normalised
    rows, ignoring record IDs (so delete+recreate is equivalent to an update), case of emails/names/enums,
    whitespace and punctuation in free text.  Every change not required by the outcome is a failure;
    analytics plots and appended CRM notes on the records being changed are tolerated.
  * `trace` is only used to learn analytics values the environment served (for the analytics-conditional
    tasks); `answer` is not used.
Never raises: any internal problem yields "FAIL".  Standard library only, deterministic.
"""
from __future__ import annotations

import datetime as dt
import html
import json
import re
from collections import Counter

DEFAULT_NOW = "2023-11-30 00:00:00"  # stated in every task prompt
TASK_NOW: dict = {}  # per-task override; all tasks use DEFAULT_NOW

# Outcome of each analytics condition when the trace does not reveal it.  Established from the
# reference solutions (which observed the real data) and identical on the environment's data.
ANALYTICS_DEFAULT = True

# --------------------------------------------------------------------------- normalisation

_WORD = re.compile(r"[^\W_]+")
_ADDR = re.compile(r"[^\s,;<>\"'()\[\]:]+@[^\s,;<>\"'()\[\]]+")


def _text(s) -> str:
    """Case/whitespace/punctuation-insensitive text; literal '\\n' sequences and HTML entities decoded."""
    s = html.unescape("" if s is None else str(s))
    s = s.replace("\\n", " ").replace("\\t", " ").replace("\\r", " ")
    return " ".join(_WORD.findall(s.casefold()))


def _contains(hay, needle) -> bool:
    n = _text(needle)
    return True if not n else (" " + n + " ") in (" " + _text(hay) + " ")


def _addrs(s) -> set:
    return {a.strip(".").lower() for a in _ADDR.findall("" if s is None else str(s))}


def _email(s) -> str:
    found = sorted(_addrs(s))
    return ",".join(found) if found else ("" if s is None else str(s)).strip().lower()


def _parse_dt(s):
    if isinstance(s, dt.datetime):
        return s
    m = re.match(r"^\s*(\d{4}-\d{2}-\d{2})(?:[ T](\d{1,2}):(\d{2})(?::(\d{2}))?)?", "" if s is None else str(s))
    if not m:
        return None
    try:
        return dt.datetime.fromisoformat(f"{m.group(1)} {int(m.group(2) or 0):02d}:{m.group(3) or '00'}:"
                                         f"{m.group(4) or '00'}")
    except ValueError:
        return None


def _parse_date(s):
    d = _parse_dt(s)
    return d.date() if d else None


def _ndt(s) -> str:
    d = _parse_dt(s)
    return d.strftime("%Y-%m-%d %H:%M:%S") if d else str(s or "").strip()


def _ndate(s) -> str:
    d = _parse_date(s)
    return d.isoformat() if d else str(s or "").strip()


def _nint(s) -> str:
    try:
        f = float(str(s).strip())
        return str(int(f)) if f == int(f) else str(f)
    except (TypeError, ValueError, OverflowError):
        return str(s or "").strip()


def _nraw(s) -> str:
    return "" if s is None else str(s).strip()


SPEC = {
    "calendar_events": ("event_id", [("event_name", _text), ("participant_email", _email),
                                     ("event_start", _ndt), ("duration", _nint)]),
    "emails": ("email_id", [("inbox/outbox", _text), ("sender/recipient", _email), ("subject", _text),
                            ("sent_datetime", _ndt), ("body", _text)]),
    # CRM notes are compared separately (appending a note to a changed record is tolerated).
    "crm_data": ("customer_id", [("assigned_to_email", _email), ("customer_name", _text),
                                 ("customer_email", _email), ("customer_phone", _nraw),
                                 ("last_contact_date", _ndate), ("product_interest", _text),
                                 ("status", _text), ("follow_up_by", _ndate)]),
    "project_tasks": ("task_id", [("task_name", _text), ("assigned_to_email", _email), ("list_name", _text),
                                  ("due_date", _ndate), ("board", _text)]),
}
CAL, EML, CRM, TSK = "calendar_events", "emails", "crm_data", "project_tasks"


def _norm(table, row) -> tuple:
    return tuple(fn(row.get(f)) for f, fn in SPEC[table][1])


def _rows(state, table) -> dict:
    t = (state or {}).get(table) or {}
    idc = SPEC[table][0]
    out = {}
    seed = t.get("seed") or {}
    for k, r in (seed.items() if isinstance(seed, dict) else enumerate(seed)):
        if isinstance(r, dict):
            out[str(r.get(idc, k))] = r
    new = t.get("new") or []
    for i, r in enumerate(new.values() if isinstance(new, dict) else new):
        if isinstance(r, dict):
            key = str(r.get(idc)) if r.get(idc) is not None else f"__new{i}"
            out[key if key not in out else f"{key}__dup{i}"] = r
    return out


# --------------------------------------------------------------------------- outcomes & matching

class Outcome:
    def __init__(self):
        self.dels = {t: set() for t in SPEC}
        self.upds = {t: {} for t in SPEC}
        self.creates = {t: [] for t in SPEC}

    def delete(self, table, ids):
        self.dels[table].update(ids)
        return self

    def update(self, table, ids, **fields):
        for i in ids:
            self.upds[table].setdefault(i, {}).update(fields)
        return self

    def create(self, table, pred):
        self.creates[table].append(pred)
        return self


def _assign(units, preds) -> bool:
    """Perfect matching between units (new rows / deliveries) and predicates."""
    if len(units) != len(preds):
        return False
    ok = [[p(u) for p in preds] for u in units]
    owner = [-1] * len(preds)

    def augment(u, seen):
        for j in range(len(preds)):
            if ok[u][j] and j not in seen:
                seen.add(j)
                if owner[j] < 0 or augment(owner[j], seen):
                    owner[j] = u
                    return True
        return False

    return all(augment(u, set()) for u in range(len(units)))


class Ctx:
    def __init__(self, task_id, pre, post, trace):
        self.task_id = task_id
        self.now = _parse_dt(TASK_NOW.get(task_id, DEFAULT_NOW))
        self.today = self.now.date()
        self.pre = {t: _rows(pre, t) for t in SPEC}
        self.post = {t: _rows(post, t) for t in SPEC}
        self.trace = trace if isinstance(trace, list) else []
        self._post_norm = {}
        for t in SPEC:
            c, by = Counter(), {}
            for r in self.post[t].values():
                n = _norm(t, r)
                c[n] += 1
                by.setdefault(n, []).append(r)
            self._post_norm[t] = (c, by)
        self._pre_norm = {t: {rid: _norm(t, r) for rid, r in self.pre[t].items()} for t in SPEC}
        self.directory = self._directory()

    # ------------------------------------------------------------ matching
    def matches(self, o: Outcome) -> bool:
        for t in SPEC:
            expected = Counter()
            for rid, r in self.pre[t].items():
                if rid in o.dels[t]:
                    continue
                if rid in o.upds[t]:
                    expected[_norm(t, {**r, **o.upds[t][rid]})] += 1
                else:
                    expected[self._pre_norm[t][rid]] += 1
            post_c, by = self._post_norm[t]
            if expected - post_c:
                return False
            extra = []
            for n, c in (post_c - expected).items():
                extra.extend(by[n][:c])
            if t == EML:  # one unit per (email, recipient) so multi-recipient emails also work
                units = [(r, a) for r in extra for a in (sorted(_addrs(r.get("sender/recipient"))) or [""])]
            else:
                units = extra
            if not _assign(units, o.creates[t]):
                return False
        # CRM notes: unchanged, except appended text on records the outcome updates.
        for rid, r in self.pre[CRM].items():
            p = self.post[CRM].get(rid)
            if p is None or _text(p.get("notes")) == _text(r.get("notes")):
                continue
            if _text(p.get("customer_name")) != _text(r.get("customer_name")):
                continue  # ID reused by a different record; covered by the multiset comparison
            if rid not in o.upds[CRM] or not _contains(p.get("notes"), r.get("notes")):
                return False
        return True

    # ------------------------------------------------------------ data access (pre-state)
    def _directory(self):
        addrs = Counter()
        for t, f in ((CAL, "participant_email"), (EML, "sender/recipient"), (TSK, "assigned_to_email"),
                     (CRM, "assigned_to_email")):
            for r in self.pre[t].values():
                for a in _addrs(r.get(f)):
                    addrs[a] += 1
        doms = Counter(a.split("@")[1] for a in addrs.elements())
        if not doms:
            return []
        dom = doms.most_common(1)[0][0]
        return sorted(a for a in addrs if a.endswith("@" + dom))

    def person(self, name) -> list:
        n = name.casefold()
        hits = [a for a in self.directory if re.split(r"[._]", a.split("@")[0])[0] == n]
        return hits or [a for a in self.directory if n in a.split("@")[0]]

    def events(self):
        out = []
        for rid, r in self.pre[CAL].items():
            s = _parse_dt(r.get("event_start"))
            if s is None:
                continue
            try:
                m = int(float(str(r.get("duration"))))
            except (TypeError, ValueError):
                m = 0
            out.append((rid, r, s, s + dt.timedelta(minutes=m)))
        return out

    def inbox(self):
        out = []
        for rid, r in self.pre[EML].items():
            if _text(r.get("inbox/outbox")) == "outbox":
                continue
            d = _parse_dt(r.get("sent_datetime"))
            if d is not None:
                out.append((rid, r, d))
        return out

    def tasks(self):
        return list(self.pre[TSK].items())

    def customers(self):
        return list(self.pre[CRM].items())

    # ------------------------------------------------------------ date helpers
    def weekday_after_today(self, wd: int) -> dt.date:
        """The coming <weekday> (strictly after today)."""
        delta = (wd - self.today.weekday()) % 7 or 7
        return self.today + dt.timedelta(days=delta)

    def next_week_friday(self) -> dt.date:
        monday_next = self.today + dt.timedelta(days=7 - self.today.weekday())
        return monday_next + dt.timedelta(days=4)

    def free_slots(self, minutes, only_tomorrow):
        """Earliest free slot(s) from tomorrow inside 09:00-18:00 (weekend-skipping and not)."""
        evs = self.events()
        res = []
        for skip_weekend in (True, False):
            day = self.today + dt.timedelta(days=1)
            found = None
            for _ in range(60):
                if not (skip_weekend and day.weekday() >= 5):
                    open_, close = (dt.datetime.combine(day, dt.time(9)), dt.datetime.combine(day, dt.time(18)))
                    day_evs = [(s, e) for _, _, s, e in evs if s < close and e > open_]
                    cands = sorted({open_} | {e for _, e in day_evs if open_ <= e <= close})
                    for c in cands:
                        end = c + dt.timedelta(minutes=minutes)
                        if end <= close and not any(s < end and c < e for s, e in day_evs):
                            found = c
                            break
                if found or only_tomorrow:
                    break
                day += dt.timedelta(days=1)
            if found and found not in res:
                res.append(found)
        return res

    # ------------------------------------------------------------ analytics from the trace
    def analytics_any(self, tool, since: dt.date, cond) -> bool:
        covered = False
        for e in self.trace:
            if not isinstance(e, dict) or e.get("tool") != tool or not e.get("ok"):
                continue
            res = e.get("result")
            if isinstance(res, str):
                try:
                    res = json.loads(res)
                except ValueError:
                    res = None
            if not isinstance(res, dict):
                continue
            for k, v in res.items():
                d = _parse_date(k)
                try:
                    x = float(v)
                except (TypeError, ValueError):
                    continue
                if d is not None and since <= d <= self.today and cond(x):
                    return True
            args = e.get("args") if isinstance(e.get("args"), dict) else {}
            lo, hi = _parse_date(args.get("time_min")), _parse_date(args.get("time_max"))
            if (lo is None or lo <= since) and (hi is None or hi >= self.today):
                covered = True
        return False if covered else ANALYTICS_DEFAULT


# --------------------------------------------------------------------------- predicates for new rows

def p_event(name, participant, start: dt.datetime, minutes):
    def pred(r):
        return ((name is None or _text(r.get("event_name")) == _text(name)) and bool(_text(r.get("event_name")))
                and _email(r.get("participant_email")) == participant.lower()
                and _ndt(r.get("event_start")) == start.strftime("%Y-%m-%d %H:%M:%S")
                and _nint(r.get("duration")) == str(minutes))
    return pred


def p_task(name, assignee, list_name, board, due: dt.date):
    def pred(r):
        return (_text(r.get("task_name")) == _text(name) and _email(r.get("assigned_to_email")) == assignee.lower()
                and _text(r.get("list_name")) == _text(list_name) and _text(r.get("board")) == _text(board)
                and _ndate(r.get("due_date")) == due.isoformat())
    return pred


def p_send(recipient, subject, body):
    def pred(unit):
        r, a = unit
        return a == recipient.lower() and _text(r.get("subject")) == _text(subject) and _contains(r.get("body"), body)
    return pred


def _strip_prefixes(subject) -> str:
    t = _text(subject)
    while True:
        for p in ("re ", "fw ", "fwd "):
            if t.startswith(p):
                t = t[len(p):]
                break
        else:
            return t


def p_reply(orig, body):
    to = _email(orig.get("sender/recipient"))

    def pred(unit):
        r, a = unit
        return (a == to and _contains(_strip_prefixes(r.get("subject")), orig.get("subject"))
                and _contains(r.get("body"), body))
    return pred


def p_forward(orig, recipient):
    def pred(unit):
        r, a = unit
        return (a == recipient.lower() and _contains(r.get("body"), orig.get("body"))
                and (_contains(r.get("subject"), orig.get("subject")) or _contains(r.get("body"), orig.get("subject"))))
    return pred


# --------------------------------------------------------------------------- task logic helpers

def _dedupe(outcomes):
    """Drop repeated outcomes (only those without creation predicates, which cannot be compared)."""
    seen, out = set(), []
    for o in outcomes:
        if any(o.creates[t] for t in SPEC):
            out.append(o)
            continue
        key = repr(([sorted(o.dels[t]) for t in SPEC],
                    [sorted((k, sorted(map(str, v.items()))) for k, v in o.upds[t].items()) for t in SPEC]))
        if key not in seen:
            seen.add(key)
            out.append(o)
    return out


def _each(cands, make):
    """One outcome per candidate (ambiguous target); no change if there is no candidate."""
    return [make(c) for c in cands] if cands else [Outcome()]


def _extreme(items, key, last=False):
    if not items:
        return []
    k = (max if last else min)(key(i) for i in items)
    return [i for i in items if key(i) == k]


def _named(name, rows_field):
    """Rows whose field equals `name` (normalised); falls back to containment."""
    exact = [x for x in rows_field if _text(x[1]) == _text(name)]
    return exact or [x for x in rows_field if _contains(x[1], name)]


# ---- calendar
def cal_first_on_day(ctx, day, last=False, who=None):
    evs = [e for e in ctx.events() if e[2].date() == day
           and (who is None or _email(e[1].get("participant_email")) in who)]
    outs = []
    for key in ((lambda e: e[2]), (lambda e: e[3])) if last else ((lambda e: e[2]),):
        outs.extend(_extreme(evs, key, last))
    return list({e[0]: e for e in outs}.values())


def cal_next_named(ctx, name):
    evs = [e for e in ctx.events() if e[2] >= ctx.now]
    named = [e for e, _ in _named(name, [(e, e[1].get("event_name")) for e in evs])]
    return _extreme(named, lambda e: e[2])


def cal_delete_next(ctx, name):
    return _each(cal_next_named(ctx, name), lambda e: Outcome().delete(CAL, [e[0]]))


def met_recently(ctx, who, days):
    lo = ctx.now - dt.timedelta(days=days)
    return any(lo <= s < ctx.now for _, r, s, _ in ctx.events() if _email(r.get("participant_email")) in who)


def cal_catch_up(ctx, person, days, name):
    outs = []
    for who in ctx.person(person):
        if met_recently(ctx, {who}, days):
            outs.append(Outcome())
            continue
        for slot in ctx.free_slots(30, only_tomorrow=False):
            outs.append(Outcome().create(CAL, p_event(name, who, slot, 30)))
    return outs or [Outcome()]


def cal_delete_on_day(ctx, day, selectors):
    outs = []
    for sel in selectors:
        ids = [e[0] for e in ctx.events() if e[2].date() == day and sel(e)]
        outs.append(Outcome().delete(CAL, ids))
    return outs


# ---- CRM
def crm_by_name(ctx, name):
    return [rid for rid, _ in _named(name, [(rid, r.get("customer_name")) for rid, r in ctx.customers()])]


def crm_select(ctx, owner=None, status=None, product=None, lcd_before=None, inclusive=True):
    out = []
    for rid, r in ctx.customers():
        if owner is not None and _email(r.get("assigned_to_email")) not in owner:
            continue
        if status is not None and _text(r.get("status")) not in {_text(s) for s in status}:
            continue
        if product is not None and _text(r.get("product_interest")) != _text(product):
            continue
        if lcd_before is not None:
            d = _parse_date(r.get("last_contact_date"))
            if d is None or (d > lcd_before if inclusive else d >= lcd_before):
                continue
        out.append(rid)
    return out


def crm_bulk(ctx, owner_name, status, product, new_owner_name=None, delete=False, set_status=None):
    outs = []
    for owner in ctx.person(owner_name):
        ids = crm_select(ctx, {owner}, status, product)
        if delete:
            outs.append(Outcome().delete(CRM, ids))
        elif set_status:
            outs.append(Outcome().update(CRM, ids, status=set_status))
        else:
            for new in ctx.person(new_owner_name):
                outs.append(Outcome().update(CRM, ids, assigned_to_email=new))
    return outs or [Outcome()]


def crm_stale_proposals(ctx, product, weeks):
    cutoff = ctx.today - dt.timedelta(weeks=weeks)
    return [Outcome().update(CRM, crm_select(ctx, None, ["Proposal"], product, cutoff, inclusive=inc), status="Lost")
            for inc in (True, False)]


# ---- email
def from_person(ctx, person):
    who = set(ctx.person(person))
    return [e for e in ctx.inbox() if _email(e[1].get("sender/recipient")) in who]


def about(emails, topic):
    """Emails 'about' a topic: subject contains it; alternatively subject or body."""
    a = [e for e in emails if _contains(e[1].get("subject"), topic)]
    b = [e for e in emails if _contains(e[1].get("subject"), topic) or _contains(e[1].get("body"), topic)]
    return [a, b]


def latest(emails):
    return _extreme(emails, lambda e: (e[2], e[0]), last=True)


def em_forward_latest(ctx, groups, recipients):
    outs = []
    for g in groups:
        for e in latest(g):
            for rcpts in _product([ctx.person(p) for p in recipients]):
                o = Outcome()
                for a in rcpts:
                    o.create(EML, p_forward(e[1], a))
                outs.append(o)
    return outs or [Outcome()]


def em_reply_latest(ctx, groups, body):
    outs = [Outcome().create(EML, p_reply(e[1], body)) for g in groups for e in latest(g)]
    return outs or [Outcome()]


def _product(lists):
    res = [[]]
    for lst in lists:
        res = [r + [x] for r in res for x in lst]
    return res


# ---- project management
def tasks_of(ctx, person, list_name=None):
    who = set(ctx.person(person))
    return [(rid, r) for rid, r in ctx.tasks() if _email(r.get("assigned_to_email")) in who
            and (list_name is None or _text(r.get("list_name")) == _text(list_name))]


def pm_bulk(ctx, person, in_list, **update):
    ids = [rid for rid, _ in tasks_of(ctx, person, in_list)]
    return [Outcome().update(TSK, ids, **update)]


def pm_reassign_bulk(ctx, person, in_list, new_person):
    ids = [rid for rid, _ in tasks_of(ctx, person, in_list)]
    return [Outcome().update(TSK, ids, assigned_to_email=a) for a in ctx.person(new_person)] or [Outcome()]


def overdue(ctx, person, variant):
    lists_ok = ({"backlog", "in progress", "in review"} if variant == 0 else {"backlog", "in progress"})
    return [rid for rid, r in tasks_of(ctx, person) if _text(r.get("list_name")) in lists_ok
            and (_parse_date(r.get("due_date")) or dt.date.max) < ctx.today]


def most_urgent(ctx, person):
    open_ = [(rid, r) for rid, r in tasks_of(ctx, person) if _text(r.get("list_name")) != "completed"
             and _parse_date(r.get("due_date"))]
    return _extreme(open_, lambda x: _parse_date(x[1].get("due_date")))


def pm_reassign_urgent(ctx, person, new_person):
    return [Outcome().update(TSK, [rid], assigned_to_email=a)
            for rid, _ in most_urgent(ctx, person) for a in ctx.person(new_person)] or [Outcome()]


def top_completed_front_end(ctx):
    c = Counter(_email(r.get("assigned_to_email")) for _, r in ctx.tasks()
                if _text(r.get("board")) == "front end" and _text(r.get("list_name")) == "completed")
    if not c:
        return []
    m = max(c.values())
    return sorted(a for a, n in c.items() if n == m)


def meeting_tomorrow(ctx, name, who):
    slots = ctx.free_slots(30, only_tomorrow=True)
    return [p_event(name, who, s, 30) for s in slots]


# --------------------------------------------------------------------------- the 60 tasks

def _d(s):
    return dt.date.fromisoformat(s)


def _at(day: dt.date, h, m=0):
    return dt.datetime.combine(day, dt.time(h, m))


def t_calendar_001(c):
    return _each(cal_first_on_day(c, _d("2023-12-13")), lambda e: Outcome().delete(CAL, [e[0]]))


def t_calendar_016(c):
    return _each(cal_first_on_day(c, _d("2023-12-08"), last=True),
                 lambda e: Outcome().update(CAL, [e[0]], event_name="feedback discussion"))


def t_calendar_021(c):
    who = set(c.person("yuki"))
    return _each(cal_first_on_day(c, _d("2023-12-04"), who=who),
                 lambda e: Outcome().update(CAL, [e[0]], event_start=e[2] + dt.timedelta(minutes=90)))


def t_calendar_030(c):
    return cal_delete_next(c, "Year-End Performance Assessment")


def t_calendar_038(c):
    return cal_delete_next(c, "Quarterly Sales Review")


def t_calendar_039(c):
    return cal_delete_next(c, "team evaluation")


def t_calendar_060(c):
    return cal_catch_up(c, "sofia", 3, None)  # no name requested: any non-empty name


def t_calendar_064(c):
    return cal_catch_up(c, "amir", 4, "catch-up")


def t_calendar_069(c):
    return cal_catch_up(c, "carlos", 7, "catch-up")


def t_calendar_071(c):
    fri = c.weekday_after_today(4)
    noon = _at(fri, 12)
    return cal_delete_on_day(c, fri, [lambda e: e[2] < noon, lambda e: e[3] <= noon])


def t_calendar_078(c):
    tue = c.weekday_after_today(1)
    three = _at(tue, 15)
    return cal_delete_on_day(c, tue, [lambda e: e[2] >= three, lambda e: e[2] > three])


def t_calendar_093(c):
    evs = [e for e in c.events() if e[2] >= c.now]
    ids = [e[0] for e, _ in _named("Health & Wellness Expo", [(e, e[1].get("event_name")) for e in evs])]
    return [Outcome().delete(CAL, ids)]


def _crm_set(c, name, **fields):
    return _each(crm_by_name(c, name), lambda rid: Outcome().update(CRM, [rid], **fields))


def t_crm_004(c):
    return _crm_set(c, "Quinn Harris", status="Won")


def t_crm_008(c):
    return _crm_set(c, "Jordan Jones", status="Won")


def t_crm_009(c):
    return _crm_set(c, "Jamie Davis", status="Lead")


def t_crm_019(c):
    return _each(crm_by_name(c, "Jaden White"), lambda rid: Outcome().delete(CRM, [rid]))


def t_crm_039(c):
    return [o for a in c.person("sofia") for o in _crm_set(c, "Jamie Martin", assigned_to_email=a)]


def t_crm_042(c):
    return crm_bulk(c, "nadia", ["Lead"], "Training", "lena")


def t_crm_047(c):
    return crm_bulk(c, "lena", ["Lead"], "Services", "sofia")


def t_crm_052(c):
    return crm_bulk(c, "nadia", ["Qualified", "Proposal"], "Consulting", "raj")


def t_crm_063(c):
    return crm_bulk(c, "lena", ["Qualified"], "Hardware", delete=True)


def t_crm_071(c):
    return crm_stale_proposals(c, "Software", 6)


def t_crm_077(c):
    return crm_stale_proposals(c, "Software", 6)


def t_crm_078(c):
    return crm_stale_proposals(c, "Hardware", 5)


def _delete_recent_from(c, person, days):
    lo = c.now - dt.timedelta(days=days)
    return [Outcome().delete(EML, [e[0] for e in from_person(c, person) if e[2] >= lo])]


def t_email_014(c):
    return _delete_recent_from(c, "nia", 4)


def t_email_017(c):
    return _delete_recent_from(c, "nadia", 4)


def t_email_028(c):
    body = ("Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. "
            "When are you free?\n\nThanks,\n\nSam")
    return [Outcome().create(EML, p_send(a, "Update on Product Launch Analysis", body)) for a in c.person("dmitri")]


def t_email_037(c):
    return em_reply_latest(c, about(from_person(c, "raj"), "Update on IT Systems Update Briefing"),
                           "Thanks for the update - I will get back to you tomorrow.")


def t_email_049(c):
    outs = []
    mon = c.today - dt.timedelta(days=c.today.weekday() + 7)
    for lo in (mon, mon - dt.timedelta(days=1)):  # Mon-Sun week, or Sun-Sat week
        hi = lo + dt.timedelta(days=6)
        for g in about(from_person(c, "nia"), "Update on introductory call"):
            sel = [e for e in g if lo <= e[2].date() <= hi]
            for a in c.person("carlos"):
                o = Outcome()
                for e in sel:
                    o.create(EML, p_forward(e[1], a))
                outs.append(o)
    return outs or [Outcome()]


def t_email_054(c):
    return em_forward_latest(c, about(c.inbox(), "Task Update on Add animation to form submission button"), ["raj"])


def t_email_056(c):
    return em_forward_latest(c, about(c.inbox(), "Task Update on Design logo for blog"), ["yuki"])


def t_email_068(c):
    return em_forward_latest(c, [from_person(c, "akira")], ["anaya"])


def t_email_069(c):
    return em_forward_latest(c, [from_person(c, "olga")], ["raj"])


def t_email_072(c):
    return em_forward_latest(c, about(c.inbox(), "Update on IT Systems Update Briefing"), ["dmitri", "yuki"])


def t_email_082(c):
    return em_reply_latest(c, [from_person(c, "chenwei")], "Got it, thank you!")


def t_email_086(c):
    return em_reply_latest(c, [from_person(c, "amir")], "Got it, thank you!")


def t_multi_020(c):
    outs = []
    for g in about(c.inbox(), "Update on Supply Chain Enhancement Workshop"):
        for e in g:
            if e[2].date() == _d("2023-10-19"):
                who = _email(e[1].get("sender/recipient"))
                outs.append(Outcome().create(CAL, p_event("Update on Supply Chain Enhancement Workshop", who,
                                                          _at(_d("2023-12-11"), 12), 90)))
    return outs or [Outcome()]


def t_multi_044(c):
    lo = c.now - dt.timedelta(days=2)
    if any(e[2] >= lo for e in from_person(c, "yuki")):
        return [Outcome()]
    fri = c.weekday_after_today(4)
    return [Outcome().create(CAL, p_event("Catch up with yuki", a, _at(fri, 15, 30), 30)) for a in c.person("yuki")]


def _catch_up_email(c, person):
    outs = []
    for who in c.person(person):
        past = [s for _, r, s, _ in c.events() if _email(r.get("participant_email")) == who and s < c.now]
        last = max(past) if past else None
        conds = {True} if last is None else {(c.now - last) > dt.timedelta(days=10),
                                             (c.today - last.date()).days > 10}
        for cond in conds:
            if cond:
                outs.append(Outcome().create(EML, p_send(
                    who, "Catch up soon?",
                    "We haven't caught up in a while - can you send some availability over next week?")))
            else:
                outs.append(Outcome())
    return outs or [Outcome()]


def t_multi_051(c):
    return _catch_up_email(c, "fatima")


def t_multi_056(c):
    return _catch_up_email(c, "yuki")


def t_multi_071(c):
    outs = []
    for who in c.person("kofi"):
        for variant in (0, 1):
            if overdue(c, "kofi", variant):
                pred = p_send(who, "Overdue tasks", "You have a few overdue tasks - can you update me on them?")
            else:
                pred = p_send(who, "Good work this sprint", "Nice work keeping on top of your tasks this sprint!")
            outs.append(Outcome().create(EML, pred))
    return outs or [Outcome()]


def _overdue_meeting(c, person):
    outs = []
    for who in c.person(person):
        for variant in (0, 1):
            if overdue(c, person, variant):
                preds = meeting_tomorrow(c, "Catch up on overdue tasks", who)
                outs.extend(Outcome().create(CAL, p) for p in preds)
                if not preds:
                    outs.append(Outcome())
            else:
                outs.append(Outcome())
    return outs or [Outcome()]


def t_multi_084(c):
    return _overdue_meeting(c, "olga")


def t_multi_089(c):
    return _overdue_meeting(c, "carlos")


def t_multi_096(c):
    if not c.analytics_any("analytics.get_average_session_duration", _d("2023-10-17"), lambda x: x < 41):
        return [Outcome()]
    return [Outcome().create(EML, p_send("jinsoo.kim@atlas.com", "Update on average session duration",
                                         "I noticed average session duration was less than 41 - can you update me?"))]


def t_multi_109(c):
    if not c.analytics_any("analytics.engaged_users_count", _d("2023-09-10"), lambda x: x < 1):
        return [Outcome()]
    outs = [Outcome().create(CAL, p) for a in c.person("nadia") for p in meeting_tomorrow(c, "Discuss engaged users", a)]
    return outs or [Outcome()]


def _improve_task(c, since, cond):
    if not c.analytics_any("analytics.get_average_session_duration", _d(since), cond):
        return [Outcome()]
    outs = [Outcome().create(TSK, p_task("Improve average session duration", a, "Backlog", "Front end",
                                         c.next_week_friday())) for a in top_completed_front_end(c)]
    return outs or [Outcome()]


def t_multi_120(c):
    return _improve_task(c, "2023-11-27", lambda x: x > 19)


def t_multi_121(c):
    return _improve_task(c, "2023-10-03", lambda x: x > 41)


def t_multi_201(c):
    outs = []
    for who in c.person("kofi"):
        if c.analytics_any("analytics.total_visits_count", _d("2023-09-18"), lambda x: x > 3):
            for p in meeting_tomorrow(c, "Discuss total visits", who):
                outs.append(Outcome().create(TSK, p_task("Improve total visits", who, "Backlog", "Front end",
                                                         c.next_week_friday())).create(CAL, p))
        else:
            for sofia in c.person("sofia"):
                ids = crm_select(c, {sofia}, ["Lead"])
                outs.append(Outcome().update(CRM, ids, assigned_to_email=who).create(EML, p_send(
                    who, "New leads for you", "total visits looks good, so there are new leads for you")))
    return outs or [Outcome()]


def _new_task(c, name, person, due):
    return [Outcome().create(TSK, p_task(name, a, "Backlog", "Front end", _d(due))) for a in c.person(person)]


def t_pm_012(c):
    return _new_task(c, "Create wireframe for dashboard", "jinsoo", "2023-12-04")


def t_pm_019(c):
    return _new_task(c, "Fix bug in user authentication module", "yuki", "2023-12-06")


def t_pm_033(c):
    return pm_bulk(c, "fatima", "In Review", list_name="Completed")


def t_pm_034(c):
    return pm_bulk(c, "luis", "In Review", list_name="Completed")


def t_pm_035(c):
    return pm_bulk(c, "fatima", "In Review", list_name="Completed")


def t_pm_045(c):
    return pm_reassign_bulk(c, "santiago", "In Progress", "leila")


def t_pm_048(c):
    return pm_reassign_bulk(c, "chenwei", "In Progress", "yuki")


def t_pm_054(c):
    return pm_bulk(c, "jinsoo", "In Progress", list_name="Backlog")


def t_pm_058(c):
    return pm_bulk(c, "santiago", "In Progress", list_name="Backlog")


def t_pm_072(c):
    return pm_reassign_urgent(c, "nia", "olga")


def t_pm_073(c):
    return pm_reassign_urgent(c, "anaya", "nia")


def t_pm_078(c):
    return pm_reassign_urgent(c, "fatima", "kofi")


_PREFIX = {"calendar": "calendar", "customer_relationship_manager": "crm", "email": "email",
           "multi_domain": "multi", "project_management": "pm"}
CHECKS = {}
for _tid in [
    "calendar/001", "calendar/016", "calendar/021", "calendar/030", "calendar/038", "calendar/039",
    "calendar/060", "calendar/064", "calendar/069", "calendar/071", "calendar/078", "calendar/093",
    "customer_relationship_manager/004", "customer_relationship_manager/008", "customer_relationship_manager/009",
    "customer_relationship_manager/019", "customer_relationship_manager/039", "customer_relationship_manager/042",
    "customer_relationship_manager/047", "customer_relationship_manager/052", "customer_relationship_manager/063",
    "customer_relationship_manager/071", "customer_relationship_manager/077", "customer_relationship_manager/078",
    "email/014", "email/017", "email/028", "email/037", "email/049", "email/054", "email/056", "email/068",
    "email/069", "email/072", "email/082", "email/086",
    "multi_domain/020", "multi_domain/044", "multi_domain/051", "multi_domain/056", "multi_domain/071",
    "multi_domain/084", "multi_domain/089", "multi_domain/096", "multi_domain/109", "multi_domain/120",
    "multi_domain/121", "multi_domain/201",
    "project_management/012", "project_management/019", "project_management/033", "project_management/034",
    "project_management/035", "project_management/045", "project_management/048", "project_management/054",
    "project_management/058", "project_management/072", "project_management/073", "project_management/078",
]:
    _dom, _num = _tid.split("/")
    CHECKS[_tid] = globals()[f"t_{_PREFIX[_dom]}_{_num}"]


def expected_outcomes(task_id, pre, post=None, trace=None):
    """Acceptable outcomes for a task (exposed for tests/debugging)."""
    ctx = Ctx(task_id, pre, post if post is not None else pre, trace)
    return ctx, _dedupe(CHECKS[task_id](ctx))


def verify(task_id, pre, post, trace, answer) -> str:
    try:
        if task_id not in CHECKS or not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        ctx, outcomes = expected_outcomes(task_id, pre, post, trace)
        return "PASS" if any(ctx.matches(o) for o in outcomes) else "FAIL"
    except Exception:
        return "FAIL"
