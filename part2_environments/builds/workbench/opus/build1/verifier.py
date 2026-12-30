"""Grader for the 60 workplace tasks.

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

For every task the expected end state is *computed from the pre-state* (nothing is hard-coded
to row ids), as a list of acceptable alternatives (ambiguous wording -> several alternatives).
The post-state must match one alternative exactly on the four mutable tables (calendar, emails,
CRM, project tasks): required deletions/updates/new rows present, and nothing else changed.
Analytics-conditional tasks read the condition from the analytics results the agent saw in the
trace (falling back to the environment's analytics data if the trace does not settle it).

Python 3.12 standard library only; deterministic; never raises.
"""

from __future__ import annotations

import datetime as dt
import random
import re

NOW = dt.datetime(2023, 11, 30, 0, 0, 0)  # every task: "Thursday, 2023-11-30 ... 00:00:00"

TABLES = {
    "calendar_events": "event_id",
    "emails": "email_id",
    "crm_data": "customer_id",
    "project_tasks": "task_id",
}

_EMAIL_FIND = re.compile(r"[^\s<>,;:\"'()\[\]]+@[^\s<>,;:\"'()\[\]]+")


# ==============================================================================================
# value normalisation / matchers
# ==============================================================================================
def toks(s) -> list[str]:
    if s is None:
        return []
    s = str(s).replace("\\n", "\n").replace("\\t", " ").replace("\\r", " ").lower()
    return re.findall(r"[^\W_]+", s)


def _contains_seq(hay: list[str], needle: list[str]) -> bool:
    if not needle:
        return True
    return (" " + " ".join(needle) + " ") in (" " + " ".join(hay) + " ")


def addr(v) -> str | None:
    if v is None:
        return None
    m = _EMAIL_FIND.search(str(v).strip().lower())
    return m.group(0).strip(".") if m else None


def parse_dt(v) -> dt.datetime | None:
    if v is None:
        return None
    s = str(v).strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M"):
        try:
            return dt.datetime.strptime(s, fmt)
        except ValueError:
            pass
    return None


def parse_date(v) -> dt.date | None:
    if v is None:
        return None
    s = str(v).strip()
    try:
        return dt.date.fromisoformat(s[:10])
    except ValueError:
        return None


def parse_int(v) -> int | None:
    try:
        f = float(str(v).strip())
    except (TypeError, ValueError):
        return None
    return int(f) if f == int(f) else None


def norm_enum(v) -> str:
    return " ".join(toks(v))


def M_name(expected):  # names / titles: case, punctuation and spacing insensitive
    e = toks(expected)
    return lambda v: toks(v) == e


def M_email(expected):
    e = addr(expected)
    return lambda v: addr(v) == e


def M_dt(expected: dt.datetime):
    return lambda v: parse_dt(v) == expected


def M_int(expected: int):
    return lambda v: parse_int(v) == expected


def M_date_in(options):
    opts = set(options)
    return lambda v: parse_date(v) in opts and len(str(v).strip()) >= 10


def M_enum(expected):
    e = norm_enum(expected)
    return lambda v: norm_enum(v) == e


def M_text(expected, max_extra: int = 25):
    """Body contains the requested text (token sequence) plus at most a short greeting/sign-off."""
    e = toks(expected)

    def m(v):
        a = toks(v)
        return _contains_seq(a, e) and len(a) - len(e) <= max_extra
    return m


def M_contains(expected):
    e = toks(expected)
    return lambda v: _contains_seq(toks(v), e)


def M_contains_or_empty(expected):
    e = toks(expected)
    return lambda v: (not toks(v)) or _contains_seq(toks(v), e)


# ==============================================================================================
# state access
# ==============================================================================================
def table_rows(state, key) -> dict:
    """id -> row for the current rows of a {"columns","new","seed"} table."""
    out: dict = {}
    if not isinstance(state, dict):
        return out
    tbl = state.get(key)
    if not isinstance(tbl, dict):
        return out
    id_col = TABLES[key]
    seed = tbl.get("seed")
    items = []
    if isinstance(seed, dict):
        for k, r in seed.items():
            if isinstance(r, dict):
                items.append((str(r.get(id_col, k)), r))
    elif isinstance(seed, list):
        items.extend((str(r.get(id_col)), r) for r in seed if isinstance(r, dict))
    new = tbl.get("new")
    if isinstance(new, list):
        items.extend((str(r.get(id_col)), r) for r in new if isinstance(r, dict))
    elif isinstance(new, dict):
        items.extend((str(r.get(id_col, k)), r) for k, r in new.items() if isinstance(r, dict))
    for rid, r in items:
        if r.get("deleted") is True:
            continue
        out[rid] = r
    return out


def _sv(v):
    return None if v is None else str(v)


# ==============================================================================================
# expectations
# ==============================================================================================
class Exp:
    """One acceptable end state, expressed as changes relative to the pre-state."""

    def __init__(self):
        self.t = {k: {"delete": set(), "update": {}, "new": []} for k in TABLES}

    def delete(self, key, rid):
        self.t[key]["delete"].add(str(rid))
        return self

    def update(self, key, rid, fields: dict):
        self.t[key]["update"].setdefault(str(rid), {}).update(fields)
        return self

    def new(self, key, spec: dict):
        self.t[key]["new"].append(spec)
        return self

    def merge(self, other: "Exp") -> "Exp":
        e = Exp()
        for k in TABLES:
            for src in (self, other):
                e.t[k]["delete"] |= src.t[k]["delete"]
                for rid, f in src.t[k]["update"].items():
                    e.t[k]["update"].setdefault(rid, {}).update(f)
                e.t[k]["new"].extend(src.t[k]["new"])
        return e


def NOCHANGE() -> list[Exp]:
    return [Exp()]


def _row_ok(row: dict, spec: dict) -> bool:
    for f, m in spec.items():
        try:
            if not m(row.get(f)):
                return False
        except Exception:
            return False
    return True


def _full_spec(pre_row: dict, id_col: str, upd: dict) -> dict:
    spec = {}
    for f, v in pre_row.items():
        if f == id_col:
            continue
        if f in upd:
            spec[f] = upd[f]
        else:
            spec[f] = (lambda pv: (lambda x: _sv(x) == pv))(_sv(v))
    for f, m in upd.items():
        spec.setdefault(f, m)
    return spec


def _perfect_match(pool: list[dict], needs: list[dict]) -> bool:
    if len(pool) != len(needs):
        return False
    n = len(needs)
    adj = [[i for i, r in enumerate(pool) if _row_ok(r, spec)] for spec in needs]
    owner = [-1] * len(pool)

    def try_assign(j, seen):
        for i in adj[j]:
            if i in seen:
                continue
            seen.add(i)
            if owner[i] == -1 or try_assign(owner[i], seen):
                owner[i] = j
                return True
        return False

    for j in range(n):
        if not try_assign(j, set()):
            return False
    return True


def _explode_recipients(row: dict) -> list[dict]:
    v = row.get("sender/recipient")
    found = _EMAIL_FIND.findall(str(v).lower()) if v is not None else []
    if len(found) <= 1:
        return [row]
    out = []
    for a in found:
        r = dict(row)
        r["sender/recipient"] = a
        out.append(r)
    return out


def check_table(key: str, pre_rows: dict, post_rows: dict, spec: dict) -> bool:
    id_col = TABLES[key]
    allow_recreate = key == "calendar_events"
    pool: list[dict] = []
    needs: list[dict] = []
    for rid, prow in pre_rows.items():
        post = post_rows.get(rid)
        if rid in spec["delete"]:
            if post is not None:
                if all(_sv(post.get(f)) == _sv(prow.get(f)) for f in set(prow) | set(post) if f != id_col):
                    return False
                pool.append(post)  # id re-used by a new row
            continue
        full = _full_spec(prow, id_col, spec["update"].get(rid, {}))
        if post is not None and _row_ok(post, full) and all(
                f in full or f == id_col or post.get(f) in (None, "") for f in post):
            continue
        if not allow_recreate:
            return False
        if post is not None:
            pool.append(post)
        needs.append(full)  # calendar: deleting + re-creating an identical event is equivalent
    for rid, post in post_rows.items():
        if rid not in pre_rows:
            pool.append(post)
    needs.extend(spec["new"])
    if key == "emails":
        pool = [r for row in pool for r in _explode_recipients(row)]
    return _perfect_match(pool, needs)


def check(exp: Exp, pre: dict, post: dict) -> bool:
    for key in TABLES:
        if not check_table(key, table_rows(pre, key), table_rows(post, key), exp.t[key]):
            return False
    return True


# ==============================================================================================
# task context: helpers over the pre-state
# ==============================================================================================
class Ctx:
    def __init__(self, task_id, pre, trace):
        self.task_id = task_id
        self.pre = pre
        self.trace = trace if isinstance(trace, list) else []
        self.now = NOW
        self.today = NOW.date()
        self.tomorrow = self.today + dt.timedelta(days=1)
        self.events = list(table_rows(pre, "calendar_events").items())
        self.emails = list(table_rows(pre, "emails").items())
        self.crm = list(table_rows(pre, "crm_data").items())
        self.tasks = list(table_rows(pre, "project_tasks").items())
        people = set()
        for rows, col in ((self.events, "participant_email"), (self.emails, "sender/recipient"),
                          (self.tasks, "assigned_to_email"), (self.crm, "assigned_to_email")):
            for _, r in rows:
                a = addr(r.get(col))
                if a:
                    people.add(a)
        dd = pre.get("directory_emails") if isinstance(pre, dict) else None
        drows = dd.get("rows") if isinstance(dd, dict) else None
        if isinstance(drows, list):
            for r in drows:
                vals = [r] if isinstance(r, str) else (list(r.values()) if isinstance(r, dict) else [])
                for v in vals:
                    a = addr(v)
                    if a:
                        people.add(a)
        self.people = sorted(people)

    # people ----------------------------------------------------------------------------------
    def person(self, name: str) -> str:
        n = name.strip().lower()
        for a in self.people:
            if re.split(r"[._]", a.split("@")[0])[0] == n:
                return a
        for a in self.people:
            if n in a.split("@")[0]:
                return a
        return n

    # dates -----------------------------------------------------------------------------------
    def md(self, month: int, day: int, future: bool = True) -> dt.date:
        d = dt.date(self.today.year, month, day)
        if future and d < self.today:
            d = dt.date(self.today.year + 1, month, day)
        if not future and d > self.today:
            d = dt.date(self.today.year - 1, month, day)
        return d

    def upcoming_weekday(self, wd: int) -> dt.date:  # Monday=0; first such day on/after today
        delta = (wd - self.today.weekday()) % 7
        return self.today + dt.timedelta(days=delta)

    def next_friday_options(self) -> set:
        f1 = self.today + dt.timedelta(days=((4 - self.today.weekday()) % 7) or 7)
        return {f1, f1 + dt.timedelta(days=7)}

    # calendar --------------------------------------------------------------------------------
    @staticmethod
    def start(e) -> dt.datetime | None:
        return parse_dt(e.get("event_start"))

    @staticmethod
    def end(e) -> dt.datetime | None:
        s = parse_dt(e.get("event_start"))
        d = parse_int(e.get("duration"))
        if s is None or d is None:
            return None
        return s + dt.timedelta(minutes=d)

    def evs(self):
        return [(rid, e) for rid, e in self.events if self.start(e) is not None and self.end(e) is not None]

    def free_slots(self, minutes: int, only_tomorrow: bool) -> set:
        """Earliest start(s) >= tomorrow 09:00 for a meeting within 09:00-18:00 that overlaps nothing."""
        out = set()
        evs = self.evs()
        for skip_weekends in (False, True):
            for k in range(0, 60):
                day = self.tomorrow + dt.timedelta(days=k)
                if only_tomorrow and k > 0:
                    break
                if skip_weekends and day.weekday() >= 5:
                    continue
                day_start = dt.datetime.combine(day, dt.time(9, 0))
                day_end = dt.datetime.combine(day, dt.time(18, 0))
                cands = {day_start} | {self.end(e) for _, e in evs
                                       if self.end(e).date() == day and day_start <= self.end(e) < day_end}
                found = None
                for c in sorted(cands):
                    ce = c + dt.timedelta(minutes=minutes)
                    if ce > day_end:
                        break
                    if all(not (self.start(e) < ce and self.end(e) > c) for _, e in evs):
                        found = c
                        break
                if found is not None:
                    out.add(found)
                    break
        return out

    def met_within(self, person_addr: str, days: int) -> set:
        """Outcomes of 'have I met X in the last N days' under the accepted readings."""
        outs = set()
        lo = self.now - dt.timedelta(days=days)
        past = [self.start(e) for _, e in self.evs() if addr(e.get("participant_email")) == person_addr
                and self.start(e) < self.now]
        outs.add(any(s >= lo for s in past))
        outs.add(any(s.date() >= (self.today - dt.timedelta(days=days)) for s in past))
        return outs

    # emails ----------------------------------------------------------------------------------
    def inbox_from(self, person_addr: str):
        return [(rid, e) for rid, e in self.emails
                if addr(e.get("sender/recipient")) == person_addr
                and str(e.get("inbox/outbox", "inbox")).lower() != "outbox"
                and parse_dt(e.get("sent_datetime")) is not None]

    def latest(self, rows) -> list:
        """Acceptable 'latest' emails: the newest overall and the newest not after 'now'."""
        if not rows:
            return []
        rows = sorted(rows, key=lambda x: (parse_dt(x[1].get("sent_datetime")), x[0]))
        out = [rows[-1]]
        past = [r for r in rows if parse_dt(r[1].get("sent_datetime")) <= self.now]
        if past and past[-1][0] != rows[-1][0]:
            out.append(past[-1])
        return out

    def about(self, phrase: str, rows=None):
        rows = self.emails if rows is None else rows
        p = toks(phrase)
        hits = [(rid, e) for rid, e in rows if _contains_seq(toks(e.get("subject")), p)]
        if not hits:
            hits = [(rid, e) for rid, e in rows if _contains_seq(toks(e.get("body")), p)]
        return hits

    # tasks -----------------------------------------------------------------------------------
    def tasks_of(self, person_addr: str):
        return [(rid, t) for rid, t in self.tasks if addr(t.get("assigned_to_email")) == person_addr]

    def overdue(self, person_addr: str) -> bool:
        return any(norm_enum(t.get("list_name")) != "completed" and parse_date(t.get("due_date")) is not None
                   and parse_date(t.get("due_date")) < self.today for _, t in self.tasks_of(person_addr))

    # crm -------------------------------------------------------------------------------------
    def customers_named(self, name: str):
        n = toks(name)
        hits = [(rid, c) for rid, c in self.crm if toks(c.get("customer_name")) == n]
        if not hits:
            hits = [(rid, c) for rid, c in self.crm if _contains_seq(toks(c.get("customer_name")), n)]
        return hits

    # analytics -------------------------------------------------------------------------------
    def analytics_outcomes(self, metric: str, op: str, thr: float, since: dt.date) -> set:
        cmp = (lambda v: v < thr) if op == "<" else (lambda v: v > thr)
        tools = {"avg": {"analytics.get_average_session_duration"},
                 "engaged": {"analytics.engaged_users_count"},
                 "visits": {"analytics.total_visits_count"}}[metric]
        obs: dict = {}
        intervals = []
        for ent in self.trace:
            if not isinstance(ent, dict) or not ent.get("ok"):
                continue
            tool = ent.get("tool")
            args = ent.get("args") if isinstance(ent.get("args"), dict) else {}
            res = ent.get("result")
            if not isinstance(res, dict):
                continue
            if not (tool in tools or (metric == "visits" and tool == "analytics.traffic_source_count"
                                      and not args.get("traffic_source"))):
                continue
            lo = parse_date(args.get("time_min")) or dt.date.min
            hi = parse_date(args.get("time_max")) or dt.date.max
            intervals.append((lo, hi))
            for d, v in res.items():
                dd = parse_date(d)
                try:
                    fv = float(v)
                except (TypeError, ValueError):
                    continue
                if dd is not None:
                    obs[dd] = fv
        outs = set()
        last_needed = self.today - dt.timedelta(days=1)
        for start in (since, since + dt.timedelta(days=1)):
            if any(cmp(v) for d, v in obs.items() if d >= start):
                outs.add(True)
            elif _covered(intervals, start, last_needed):
                outs.add(False)
            else:
                outs.add(self._own_analytics(metric, cmp, start))
        return outs

    def _own_analytics(self, metric, cmp, start) -> bool:
        ad = self.pre.get("analytics_data") if isinstance(self.pre, dict) else None
        rows = ad.get("rows") if isinstance(ad, dict) else ad
        if not isinstance(rows, list):
            n = rows if isinstance(rows, int) and rows > 0 else 1000
            rows = synthetic_analytics_rows(n)
        per_day: dict = {}
        for r in rows:
            if not isinstance(r, dict):
                continue
            d = parse_date(r.get("date_of_visit"))
            if d is None or d < start:
                continue
            acc = per_day.setdefault(d, [0, 0.0, 0])
            acc[0] += 1
            try:
                acc[1] += float(r.get("session_duration_seconds"))
            except (TypeError, ValueError):
                pass
            acc[2] += 1 if str(r.get("user_engaged")).strip().lower() in ("true", "1") else 0
        for d, (n, tot, eng) in per_day.items():
            v = {"avg": tot / n if n else 0.0, "engaged": eng, "visits": n}[metric]
            if cmp(v):
                return True
        return False


def _covered(intervals, lo: dt.date, hi: dt.date) -> bool:
    if lo > hi:
        return True
    cur = lo
    for a, b in sorted(intervals):
        if a > cur:
            continue
        if b >= cur:
            if b >= hi:
                return True
            cur = b + dt.timedelta(days=1)
    return False


# identical copy of env.synthetic_analytics_rows (kept here so the verifier is self-contained)
def synthetic_analytics_rows(n_rows: int = 1000, seed: int = 20231130) -> list[dict]:
    first, last = dt.date(2023, 8, 1), dt.date(2023, 11, 29)
    rng = random.Random(seed)
    n_days = (last - first).days + 1
    days = sorted(rng.randrange(n_days) for _ in range(n_rows))
    sources = ["direct", "referral", "search engine", "social media"]
    rows = []
    for i, d in enumerate(days):
        date = (first + dt.timedelta(days=d)).isoformat()
        page_views = rng.randint(1, 15)
        duration = round(rng.uniform(5.0, 120.0), 1)
        source = sources[rng.randrange(4)]
        engaged = rng.random() < 0.35
        rows.append({"date_of_visit": date, "visitor_id": f"{i:03d}", "page_views": str(page_views),
                     "session_duration_seconds": str(duration), "traffic_source": source,
                     "user_engaged": "True" if engaged else "False"})
    return rows


# ==============================================================================================
# building blocks for expectations
# ==============================================================================================
CAL, EM, CRM, PM = "calendar_events", "emails", "crm_data", "project_tasks"


def ev_spec(name, participant, start: dt.datetime, minutes: int) -> dict:
    spec = {"participant_email": M_email(participant), "event_start": M_dt(start),
            "duration": M_int(minutes)}
    if name is not None:
        spec["event_name"] = M_name(name)
    return spec


def mail_spec(recipient, subject, body) -> dict:
    return {"sender/recipient": M_email(recipient), "subject": M_name(subject), "body": M_text(body)}


def forward_spec(orig: dict, recipient) -> dict:
    return {"sender/recipient": M_email(recipient), "subject": M_contains(orig.get("subject")),
            "body": M_contains(orig.get("body"))}


def reply_spec(orig: dict, body) -> dict:
    return {"sender/recipient": M_email(orig.get("sender/recipient")),
            "subject": M_contains_or_empty(orig.get("subject")), "body": M_text(body)}


def task_spec(name, assignee, list_name, due_options, board) -> dict:
    return {"task_name": M_name(name), "assigned_to_email": M_email(assignee), "list_name": M_enum(list_name),
            "due_date": M_date_in(due_options), "board": M_enum(board)}


def dedupe(exps: list[Exp]) -> list[Exp]:
    return exps if exps else NOCHANGE()


# ==============================================================================================
# task templates
# ==============================================================================================
def t_cancel_first_on(ctx: Ctx, day: dt.date):
    evs = [(rid, e) for rid, e in ctx.evs() if ctx.start(e).date() == day]
    if not evs:
        return NOCHANGE()
    first = min(ctx.start(e) for _, e in evs)
    return [Exp().delete(CAL, rid) for rid, e in evs if ctx.start(e) == first]


def t_rename_last_on(ctx: Ctx, day: dt.date, name: str):
    evs = [(rid, e) for rid, e in ctx.evs() if ctx.start(e).date() == day]
    if not evs:
        return NOCHANGE()
    last_start = max(ctx.start(e) for _, e in evs)
    last_end = max(ctx.end(e) for _, e in evs)
    ids = {rid for rid, e in evs if ctx.start(e) == last_start} | {rid for rid, e in evs if ctx.end(e) == last_end}
    return [Exp().update(CAL, rid, {"event_name": M_name(name)}) for rid in sorted(ids)]


def t_push_back(ctx: Ctx, person: str, day: dt.date, minutes: int):
    p = ctx.person(person)
    evs = [(rid, e) for rid, e in ctx.evs() if ctx.start(e).date() == day and addr(e.get("participant_email")) == p]
    if not evs:
        return NOCHANGE()
    first = min(ctx.start(e) for _, e in evs)
    return [Exp().update(CAL, rid, {"event_start": M_dt(ctx.start(e) + dt.timedelta(minutes=minutes))})
            for rid, e in evs if ctx.start(e) == first]


def _name_hits(ctx: Ctx, name: str):
    n = toks(name)
    hits = [(rid, e) for rid, e in ctx.evs() if toks(e.get("event_name")) == n]
    if not hits:
        hits = [(rid, e) for rid, e in ctx.evs() if _contains_seq(toks(e.get("event_name")), n)]
    return hits


def t_cancel_next_named(ctx: Ctx, name: str):
    fut = [(rid, e) for rid, e in _name_hits(ctx, name) if ctx.start(e) >= ctx.now]
    if not fut:
        return NOCHANGE()
    first = min(ctx.start(e) for _, e in fut)
    return [Exp().delete(CAL, rid) for rid, e in fut if ctx.start(e) == first]


def t_cancel_all_future_named(ctx: Ctx, name: str):
    e = Exp()
    for rid, ev in _name_hits(ctx, name):
        if ctx.start(ev) >= ctx.now:
            e.delete(CAL, rid)
    return [e]


def t_meetings_on_day(ctx: Ctx, day: dt.date, hour: int, before: bool):
    evs = [(rid, e) for rid, e in ctx.evs() if ctx.start(e).date() == day]
    cut = dt.datetime.combine(day, dt.time(hour, 0))
    if before:
        variants = [{rid for rid, e in evs if ctx.start(e) < cut}, {rid for rid, e in evs if ctx.end(e) <= cut}]
    else:
        variants = [{rid for rid, e in evs if ctx.start(e) >= cut}, {rid for rid, e in evs if ctx.start(e) > cut}]
    out, seen = [], set()
    for v in variants:
        key = frozenset(v)
        if key in seen:
            continue
        seen.add(key)
        e = Exp()
        for rid in v:
            e.delete(CAL, rid)
        out.append(e)
    return out


def t_catchup_if_not_met(ctx: Ctx, person: str, days: int, name):
    p = ctx.person(person)
    out = []
    for met in ctx.met_within(p, days):
        if met:
            out.append(Exp())
        else:
            out.extend(Exp().new(CAL, ev_spec(name, p, s, 30)) for s in ctx.free_slots(30, only_tomorrow=False))
    return dedupe(out)


# --- CRM ---------------------------------------------------------------------------------------
def t_crm_update_named(ctx: Ctx, name: str, field: str, matcher):
    hits = ctx.customers_named(name)
    if not hits:
        return NOCHANGE()
    out = [Exp().update(CRM, rid, {field: matcher}) for rid, _ in hits]
    if len(hits) > 1:
        e = Exp()
        for rid, _ in hits:
            e.update(CRM, rid, {field: matcher})
        out.append(e)
    return out


def t_crm_delete_named(ctx: Ctx, name: str):
    hits = ctx.customers_named(name)
    if not hits:
        return NOCHANGE()
    out = [Exp().delete(CRM, rid) for rid, _ in hits]
    if len(hits) > 1:
        e = Exp()
        for rid, _ in hits:
            e.delete(CRM, rid)
        out.append(e)
    return out


def _crm_select(ctx: Ctx, rep: str, product: str, statuses):
    p = ctx.person(rep)
    st = {norm_enum(s) for s in statuses}
    return [(rid, c) for rid, c in ctx.crm if addr(c.get("assigned_to_email")) == p
            and norm_enum(c.get("product_interest")) == norm_enum(product)
            and norm_enum(c.get("status")) in st]


def t_crm_reassign_filtered(ctx: Ctx, rep: str, product: str, statuses, new_rep: str):
    e = Exp()
    for rid, _ in _crm_select(ctx, rep, product, statuses):
        e.update(CRM, rid, {"assigned_to_email": M_email(ctx.person(new_rep))})
    return [e]


def t_crm_delete_filtered(ctx: Ctx, rep: str, product: str, statuses):
    e = Exp()
    for rid, _ in _crm_select(ctx, rep, product, statuses):
        e.delete(CRM, rid)
    return [e]


def t_crm_stale_proposals(ctx: Ctx, product: str, weeks: int):
    cutoff = ctx.today - dt.timedelta(weeks=weeks)
    base = [(rid, c) for rid, c in ctx.crm if norm_enum(c.get("status")) == "proposal"
            and norm_enum(c.get("product_interest")) == norm_enum(product)
            and parse_date(c.get("last_contact_date")) is not None]
    out, seen = [], set()
    for strict in (True, False):
        sel = frozenset(rid for rid, c in base if (parse_date(c.get("last_contact_date")) < cutoff if strict
                                                   else parse_date(c.get("last_contact_date")) <= cutoff))
        if sel in seen:
            continue
        seen.add(sel)
        e = Exp()
        for rid in sel:
            e.update(CRM, rid, {"status": M_enum("Lost")})
        out.append(e)
    return out


# --- email -------------------------------------------------------------------------------------
def t_delete_recent_from(ctx: Ctx, person: str, days: int):
    p = ctx.person(person)
    lo = ctx.now - dt.timedelta(days=days)
    rows = [(rid, e) for rid, e in ctx.inbox_from(p) if parse_dt(e.get("sent_datetime")) >= lo]
    out, seen = [], set()
    for incl_future in (False, True):
        sel = frozenset(rid for rid, e in rows if incl_future or parse_dt(e.get("sent_datetime")) <= ctx.now)
        if sel in seen:
            continue
        seen.add(sel)
        e = Exp()
        for rid in sel:
            e.delete(EM, rid)
        out.append(e)
    return out


def t_send(ctx: Ctx, recipient: str, subject: str, body: str):
    return [Exp().new(EM, mail_spec(recipient, subject, body))]


def t_reply(ctx: Ctx, candidates, body: str):
    if not candidates:
        return NOCHANGE()
    return [Exp().new(EM, reply_spec(e, body)) for _, e in candidates]


def t_forward(ctx: Ctx, candidates, recipients):
    if not candidates:
        return NOCHANGE()
    out = []
    for _, em in candidates:
        e = Exp()
        for r in recipients:
            e.new(EM, forward_spec(em, r))
        out.append(e)
    return out


def t_forward_last_week(ctx: Ctx, sender: str, phrase: str, recipient: str):
    p = ctx.person(sender)
    rows = ctx.about(phrase, ctx.inbox_from(p))
    monday = ctx.today - dt.timedelta(days=ctx.today.weekday())
    windows = [
        (monday - dt.timedelta(days=7), monday - dt.timedelta(days=1)),          # previous Mon-Sun
        (monday - dt.timedelta(days=8), monday - dt.timedelta(days=2)),          # previous Sun-Sat
        (ctx.today - dt.timedelta(days=7), ctx.today),                           # last 7 days
    ]
    out, seen = [], set()
    for lo, hi in windows:
        sel = [(rid, e) for rid, e in rows if lo <= parse_dt(e.get("sent_datetime")).date() <= hi]
        key = frozenset(rid for rid, _ in sel)
        if not key or key in seen:
            continue
        seen.add(key)
        e = Exp()
        for _, em in sel:
            e.new(EM, forward_spec(em, ctx.person(recipient)))
        out.append(e)
    return dedupe(out)


# --- project management ------------------------------------------------------------------------
def t_pm_move(ctx: Ctx, person: str, from_list: str, field: str, matcher):
    e = Exp()
    for rid, t in ctx.tasks_of(ctx.person(person)):
        if norm_enum(t.get("list_name")) == norm_enum(from_list):
            e.update(PM, rid, {field: matcher})
    return [e]


def t_pm_most_urgent(ctx: Ctx, person: str, new_person: str):
    open_tasks = [(rid, t) for rid, t in ctx.tasks_of(ctx.person(person))
                  if norm_enum(t.get("list_name")) != "completed" and parse_date(t.get("due_date"))]
    if not open_tasks:
        return NOCHANGE()
    first = min(parse_date(t.get("due_date")) for _, t in open_tasks)
    return [Exp().update(PM, rid, {"assigned_to_email": M_email(ctx.person(new_person))})
            for rid, t in open_tasks if parse_date(t.get("due_date")) == first]


def top_frontend_completers(ctx: Ctx) -> list[str]:
    cnt: dict = {}
    for _, t in ctx.tasks:
        if norm_enum(t.get("board")) == "front end" and norm_enum(t.get("list_name")) == "completed":
            a = addr(t.get("assigned_to_email"))
            if a:
                cnt[a] = cnt.get(a, 0) + 1
    if not cnt:
        return []
    m = max(cnt.values())
    return sorted(a for a, c in cnt.items() if c == m)


# ==============================================================================================
# the 60 tasks
# ==============================================================================================
def _cond(outcomes: set, if_true, if_false):
    out = []
    if True in outcomes:
        out.extend(if_true())
    if False in outcomes:
        out.extend(if_false())
    return dedupe(out)


def md020(ctx):
    day = ctx.md(10, 19, future=False)
    rows = [(rid, e) for rid, e in ctx.about("Update on Supply Chain Enhancement Workshop")
            if parse_dt(e.get("sent_datetime")).date() == day and str(e.get("inbox/outbox", "inbox")).lower() != "outbox"]
    start = dt.datetime.combine(ctx.md(12, 11), dt.time(12, 0))
    senders = sorted({addr(e.get("sender/recipient")) for _, e in rows})
    return dedupe([Exp().new(CAL, ev_spec("Update on Supply Chain Enhancement Workshop", s, start, 90))
                   for s in senders])


def md044(ctx):
    p = ctx.person("yuki")
    lo = ctx.now - dt.timedelta(days=2)
    times = [parse_dt(e.get("sent_datetime")) for _, e in ctx.inbox_from(p)]
    outcomes = {any(lo <= t <= ctx.now for t in times), any(t >= lo for t in times)}
    start = dt.datetime.combine(ctx.upcoming_weekday(4), dt.time(15, 30))
    return _cond({not o for o in outcomes},
                 lambda: [Exp().new(CAL, ev_spec("Catch up with yuki", p, start, 30))],
                 NOCHANGE)


def md_catch_up_soon(ctx, person):
    p = ctx.person(person)
    past = [ctx.start(e) for _, e in ctx.evs() if addr(e.get("participant_email")) == p and ctx.start(e) < ctx.now]
    if not past:
        outcomes = {True}
    else:
        last = max(past)
        outcomes = {ctx.now - last > dt.timedelta(days=10), (ctx.today - last.date()).days > 10}
    return _cond(outcomes,
                 lambda: t_send(ctx, p, "Catch up soon?",
                                "We haven't caught up in a while - can you send some availability over next week?"),
                 NOCHANGE)


def md071(ctx):
    p = ctx.person("kofi")
    if ctx.overdue(p):
        return t_send(ctx, p, "Overdue tasks", "You have a few overdue tasks - can you update me on them?")
    return t_send(ctx, p, "Good work this sprint", "Nice work keeping on top of your tasks this sprint!")


def md_overdue_meeting(ctx, person):
    p = ctx.person(person)
    if not ctx.overdue(p):
        return NOCHANGE()
    slots = ctx.free_slots(30, only_tomorrow=True) or ctx.free_slots(30, only_tomorrow=False)
    return dedupe([Exp().new(CAL, ev_spec("Catch up on overdue tasks", p, s, 30)) for s in slots])


def md096(ctx):
    o = ctx.analytics_outcomes("avg", "<", 41, ctx.md(10, 17, future=False))
    return _cond(o, lambda: t_send(ctx, "jinsoo.kim@atlas.com", "Update on average session duration",
                                   "I noticed average session duration was less than 41 - can you update me?"),
                 NOCHANGE)


def md109(ctx):
    o = ctx.analytics_outcomes("engaged", "<", 1, ctx.md(9, 10, future=False))
    p = ctx.person("nadia")
    slots = ctx.free_slots(30, only_tomorrow=True) or ctx.free_slots(30, only_tomorrow=False)
    return _cond(o, lambda: [Exp().new(CAL, ev_spec("Discuss engaged users", p, s, 30)) for s in slots],
                 NOCHANGE)


def md_improve_avg(ctx, thr, month, day):
    o = ctx.analytics_outcomes("avg", ">", thr, ctx.md(month, day, future=False))
    fridays = ctx.next_friday_options()
    return _cond(o, lambda: [Exp().new(PM, task_spec("Improve average session duration", a, "Backlog", fridays,
                                                     "Front end")) for a in top_frontend_completers(ctx)],
                 NOCHANGE)


def md201(ctx):
    o = ctx.analytics_outcomes("visits", ">", 3, ctx.md(9, 18, future=False))
    k = ctx.person("kofi")
    fridays = ctx.next_friday_options()
    slots = ctx.free_slots(30, only_tomorrow=True) or ctx.free_slots(30, only_tomorrow=False)

    def yes():
        return [Exp().new(PM, task_spec("Improve total visits", k, "Backlog", fridays, "Front end"))
                .new(CAL, ev_spec("Discuss total visits", k, s, 30)) for s in slots]

    def no():
        e = t_send(ctx, k, "New leads for you", "total visits looks good, so there are new leads for you")[0]
        s = ctx.person("sofia")
        for rid, c in ctx.crm:
            if addr(c.get("assigned_to_email")) == s and norm_enum(c.get("status")) == "lead":
                e.update(CRM, rid, {"assigned_to_email": M_email(k)})
        return [e]
    return _cond(o, yes, no)


TASKS = {
    # calendar
    "calendar/001": lambda c: t_cancel_first_on(c, c.md(12, 13)),
    "calendar/016": lambda c: t_rename_last_on(c, c.md(12, 8), "feedback discussion"),
    "calendar/021": lambda c: t_push_back(c, "yuki", c.md(12, 4), 90),
    "calendar/030": lambda c: t_cancel_next_named(c, "Year-End Performance Assessment"),
    "calendar/038": lambda c: t_cancel_next_named(c, "Quarterly Sales Review"),
    "calendar/039": lambda c: t_cancel_next_named(c, "team evaluation"),
    "calendar/060": lambda c: t_catchup_if_not_met(c, "sofia", 3, None),
    "calendar/064": lambda c: t_catchup_if_not_met(c, "amir", 4, "catch-up"),
    "calendar/069": lambda c: t_catchup_if_not_met(c, "carlos", 7, "catch-up"),
    "calendar/071": lambda c: t_meetings_on_day(c, c.upcoming_weekday(4), 12, before=True),
    "calendar/078": lambda c: t_meetings_on_day(c, c.upcoming_weekday(1), 15, before=False),
    "calendar/093": lambda c: t_cancel_all_future_named(c, "health & wellness expo"),
    # CRM
    "customer_relationship_manager/004": lambda c: t_crm_update_named(c, "Quinn Harris", "status", M_enum("Won")),
    "customer_relationship_manager/008": lambda c: t_crm_update_named(c, "Jordan Jones", "status", M_enum("Won")),
    "customer_relationship_manager/009": lambda c: t_crm_update_named(c, "Jamie Davis", "status", M_enum("Lead")),
    "customer_relationship_manager/019": lambda c: t_crm_delete_named(c, "Jaden White"),
    "customer_relationship_manager/039": lambda c: t_crm_update_named(c, "Jamie Martin", "assigned_to_email",
                                                                      M_email(c.person("sofia"))),
    "customer_relationship_manager/042": lambda c: t_crm_reassign_filtered(c, "nadia", "Training", ["Lead"], "lena"),
    "customer_relationship_manager/047": lambda c: t_crm_reassign_filtered(c, "lena", "Services", ["Lead"], "sofia"),
    "customer_relationship_manager/052": lambda c: t_crm_reassign_filtered(c, "nadia", "Consulting",
                                                                           ["Qualified", "Proposal"], "raj"),
    "customer_relationship_manager/063": lambda c: t_crm_delete_filtered(c, "lena", "Hardware", ["Qualified"]),
    "customer_relationship_manager/071": lambda c: t_crm_stale_proposals(c, "Software", 6),
    "customer_relationship_manager/077": lambda c: t_crm_stale_proposals(c, "Software", 6),
    "customer_relationship_manager/078": lambda c: t_crm_stale_proposals(c, "Hardware", 5),
    # email
    "email/014": lambda c: t_delete_recent_from(c, "nia", 4),
    "email/017": lambda c: t_delete_recent_from(c, "nadia", 4),
    "email/028": lambda c: t_send(c, c.person("dmitri"), "Update on Product Launch Analysis",
                                  "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by "
                                  "you. When are you free?\n\nThanks,\n\nSam"),
    "email/037": lambda c: t_reply(c, c.latest(c.about("Update on IT Systems Update Briefing",
                                                       c.inbox_from(c.person("raj")))),
                                   "Thanks for the update - I will get back to you tomorrow."),
    "email/049": lambda c: t_forward_last_week(c, "nia", "Update on introductory call", "carlos"),
    "email/054": lambda c: t_forward(c, c.latest(c.about("Task Update on Add animation to form submission button")),
                                     [c.person("raj")]),
    "email/056": lambda c: t_forward(c, c.latest(c.about("Task Update on Design logo for blog")),
                                     [c.person("yuki")]),
    "email/068": lambda c: t_forward(c, c.latest(c.inbox_from(c.person("akira"))), [c.person("anaya")]),
    "email/069": lambda c: t_forward(c, c.latest(c.inbox_from(c.person("olga"))), [c.person("raj")]),
    "email/072": lambda c: t_forward(c, c.latest(c.about("Update on IT Systems Update Briefing")),
                                     [c.person("dmitri"), c.person("yuki")]),
    "email/082": lambda c: t_reply(c, c.latest(c.inbox_from(c.person("chenwei"))), "Got it, thank you!"),
    "email/086": lambda c: t_reply(c, c.latest(c.inbox_from(c.person("amir"))), "Got it, thank you!"),
    # multi domain
    "multi_domain/020": md020,
    "multi_domain/044": md044,
    "multi_domain/051": lambda c: md_catch_up_soon(c, "fatima"),
    "multi_domain/056": lambda c: md_catch_up_soon(c, "yuki"),
    "multi_domain/071": md071,
    "multi_domain/084": lambda c: md_overdue_meeting(c, "olga"),
    "multi_domain/089": lambda c: md_overdue_meeting(c, "carlos"),
    "multi_domain/096": md096,
    "multi_domain/109": md109,
    "multi_domain/120": lambda c: md_improve_avg(c, 19, 11, 27),
    "multi_domain/121": lambda c: md_improve_avg(c, 41, 10, 3),
    "multi_domain/201": md201,
    # project management
    "project_management/012": lambda c: [Exp().new(PM, task_spec("Create wireframe for dashboard", c.person("jinsoo"),
                                                                  "Backlog", {c.md(12, 4)}, "Front end"))],
    "project_management/019": lambda c: [Exp().new(PM, task_spec("Fix bug in user authentication module",
                                                                  c.person("yuki"), "Backlog", {c.md(12, 6)},
                                                                  "Front end"))],
    "project_management/033": lambda c: t_pm_move(c, "fatima", "In Review", "list_name", M_enum("Completed")),
    "project_management/034": lambda c: t_pm_move(c, "luis", "In Review", "list_name", M_enum("Completed")),
    "project_management/035": lambda c: t_pm_move(c, "fatima", "In Review", "list_name", M_enum("Completed")),
    "project_management/045": lambda c: t_pm_move(c, "santiago", "In Progress", "assigned_to_email",
                                                  M_email(c.person("leila"))),
    "project_management/048": lambda c: t_pm_move(c, "chenwei", "In Progress", "assigned_to_email",
                                                  M_email(c.person("yuki"))),
    "project_management/054": lambda c: t_pm_move(c, "jinsoo", "In Progress", "list_name", M_enum("Backlog")),
    "project_management/058": lambda c: t_pm_move(c, "santiago", "In Progress", "list_name", M_enum("Backlog")),
    "project_management/072": lambda c: t_pm_most_urgent(c, "nia", "olga"),
    "project_management/073": lambda c: t_pm_most_urgent(c, "anaya", "nia"),
    "project_management/078": lambda c: t_pm_most_urgent(c, "fatima", "kofi"),
}


def expectations(task_id, pre, trace=None) -> list[Exp]:
    return TASKS[task_id](Ctx(task_id, pre, trace))


def verify(task_id, pre, post, trace, answer) -> str:
    try:
        if task_id not in TASKS or not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        for exp in expectations(task_id, pre, trace):
            if check(exp, pre, post):
                return "PASS"
        return "FAIL"
    except Exception:
        return "FAIL"
