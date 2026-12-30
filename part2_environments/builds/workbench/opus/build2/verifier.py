"""Outcome verifier for the simulated-workplace tasks.

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

The verdict is about the end state of the workplace databases (calendar, CRM, emails, project
tasks): post must equal pre transformed by exactly what the request requires - nothing missing
and nothing extra.  Rows are compared by content (IDs ignored), so e.g. "delete + re-create" is
accepted as an update.  The expected transformation is derived from `pre` at verification time.
The trace is only consulted for analytics tasks, to learn the analytics values the agent saw.
The agent's final answer text is not graded.
"""

from __future__ import annotations

import datetime as _dt
import os
import re
import sys
from collections import Counter

try:  # shared helpers (same directory)
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import env as _env  # noqa: E402
except Exception:  # pragma: no cover - verifier still works without env.py for non-analytics data
    _env = None

DEFAULT_NOW = "2023-11-30 00:00:00"

DIRECTORY = list(getattr(_env, "DIRECTORY", [])) or [
    "aisha.chen@atlas.com", "akira.sato@atlas.com", "amir.ali@atlas.com", "anaya.patel@atlas.com",
    "carlos.rodriguez@atlas.com", "chenwei.zhang@atlas.com", "dmitri.ivanov@atlas.com",
    "fatima.khan@atlas.com", "jinsoo.kim@atlas.com", "kofi.mensah@atlas.com",
    "leila.azizi@atlas.com", "lena.schmidt@atlas.com", "luis.ortiz@atlas.com",
    "nadia.moreau@atlas.com", "nia.johnson@atlas.com", "olga.petrova@atlas.com",
    "raj.patel@atlas.com", "santiago.martinez@atlas.com", "sofia.santos@atlas.com",
    "yuki.tanaka@atlas.com",
]

TABLES = {
    "calendar_events": ("event_id", ["event_id", "event_name", "participant_email", "event_start", "duration"]),
    "crm_data": ("customer_id", ["customer_id", "assigned_to_email", "customer_name", "customer_email",
                                 "customer_phone", "last_contact_date", "product_interest", "status",
                                 "follow_up_by", "notes"]),
    "emails": ("email_id", ["email_id", "inbox/outbox", "sender/recipient", "subject", "sent_datetime", "body"]),
    "project_tasks": ("task_id", ["task_id", "task_name", "assigned_to_email", "list_name", "due_date", "board"]),
}


# =============================================================================================
# parsing / normalisation
# =============================================================================================

_DATE_RE = re.compile(r"^\s*(\d{4})-(\d{1,2})-(\d{1,2})")
_DT_RE = re.compile(r"^\s*(\d{4})-(\d{1,2})-(\d{1,2})[ T](\d{1,2}):(\d{2})(?::(\d{2}))?")


def pdate(s):
    if isinstance(s, _dt.datetime):
        return s.date()
    if isinstance(s, _dt.date):
        return s
    m = _DATE_RE.match(str(s)) if s is not None else None
    if not m:
        return None
    try:
        return _dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return None


def pdt(s):
    if isinstance(s, _dt.datetime):
        return s
    m = _DT_RE.match(str(s)) if s is not None else None
    if not m:
        return None
    try:
        return _dt.datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)), int(m.group(4)),
                            int(m.group(5)), int(m.group(6) or 0))
    except ValueError:
        return None


def pint(s):
    try:
        f = float(str(s).strip())
    except Exception:
        return None
    if f != f or f != int(f):
        return None
    return int(f)


_QUOTES = "'\"`“”‘’"


def ntext(s):
    """Lenient text normalisation: literal \\n, quotes/dashes, whitespace and case."""
    s = "" if s is None else str(s)
    s = s.replace("\\r\\n", " ").replace("\\n", " ").replace("\\t", " ")
    s = (s.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
         .replace("—", "-").replace("–", "-"))
    s = re.sub(r"\s+", " ", s).strip().lower()
    return s


def nname(s):
    s = ntext(s).strip(_QUOTES + " ")
    s = s.rstrip(".").strip()
    return s


def nemail(s):
    return ("" if s is None else str(s)).strip().strip(_QUOTES + "<> ").lower()


def nenum(s):
    return re.sub(r"[\s_\-]+", "", ("" if s is None else str(s)).lower())


def nval(v):
    if v is None:
        return ""
    return str(v).strip()


# ---- matchers -------------------------------------------------------------------------------

def m_exact(v):
    target = nval(v)
    return lambda x: nval(x) == target


def m_name(s):
    target = nname(s)
    return lambda x: nname(x) == target


def m_email(s):
    target = nemail(s)
    return lambda x: nemail(x) == target


def m_enum(s):
    target = nenum(s)
    return lambda x: nenum(x) == target


def m_dt(d):
    return lambda x: pdt(x) == d


def m_int(n):
    return lambda x: pint(x) == n


def m_date_in(dates):
    ds = set(dates)
    return lambda x: pdate(x) in ds


def m_contains(s):
    target = ntext(s).strip(_QUOTES + " ")
    return lambda x: target in ntext(x)


def m_nonempty():
    return lambda x: nval(x) != ""


def m_any():
    return lambda x: True


# =============================================================================================
# state access
# =============================================================================================

def table_rows(state, tname):
    """id -> row for a table of a state dict (seed dict/list + new list/dict)."""
    idcol = TABLES[tname][0]
    out = {}
    tab = state.get(tname) if isinstance(state, dict) else None
    if tab is None:
        return out
    items = []
    if isinstance(tab, list):
        items = tab
    elif isinstance(tab, dict):
        if "seed" in tab or "new" in tab:
            for part in ("seed", "new"):
                p = tab.get(part)
                if isinstance(p, dict):
                    items.extend(p.values())
                elif isinstance(p, list):
                    items.extend(p)
        else:
            items = [v for v in tab.values() if isinstance(v, dict)]
    n = 0
    for r in items:
        if not isinstance(r, dict):
            continue
        rid = r.get(idcol)
        key = str(rid) if rid is not None else "__noid_%d" % n
        while key in out:
            n += 1
            key = "%s__dup%d" % (key, n)
        out[key] = r
        n += 1
    return out


class Exp:
    """Expected transformation of pre -> post."""

    def __init__(self):
        self.deletes = {t: set() for t in TABLES}
        self.mods = {t: {} for t in TABLES}
        self.news = {t: [] for t in TABLES}

    def copy(self):
        e = Exp()
        for t in TABLES:
            e.deletes[t] = set(self.deletes[t])
            e.mods[t] = {k: dict(v) for k, v in self.mods[t].items()}
            e.news[t] = list(self.news[t])
        return e

    def delete(self, t, rid):
        self.deletes[t].add(rid)
        return self

    def modify(self, t, rid, **fields):
        self.mods[t].setdefault(rid, {}).update(fields)
        return self

    def new(self, t, spec):
        self.news[t].append(spec)
        return self


def _key(row, cols, idcol):
    return tuple(nval(row.get(c)) for c in cols if c != idcol)


def _matching(rows, specs):
    """Perfect bipartite matching rows <-> specs (each spec: {field: matcher})."""
    n = len(rows)
    if n != len(specs):
        return False
    if n == 0:
        return True
    adj = []
    for r in rows:
        a = []
        for j, sp in enumerate(specs):
            ok = True
            for f, m in sp.items():
                try:
                    if not m(r.get(f)):
                        ok = False
                        break
                except Exception:
                    ok = False
                    break
            if ok:
                a.append(j)
        if not a:
            return False
        adj.append(a)
    match_spec = [-1] * n

    def augment(i, seen):
        for j in adj[i]:
            if j in seen:
                continue
            seen.add(j)
            if match_spec[j] == -1 or augment(match_spec[j], seen):
                match_spec[j] = i
                return True
        return False

    for i in range(n):
        if not augment(i, set()):
            return False
    return True


def check_table(tname, pre_rows, post_rows, exp):
    idcol, cols = TABLES[tname]
    deletes, mods, news = exp.deletes[tname], exp.mods[tname], exp.news[tname]
    keep = Counter()
    fuzzy = []
    for rid, r in pre_rows.items():
        if rid in deletes:
            continue
        if rid in mods:
            spec = {c: m_exact(r.get(c)) for c in cols if c != idcol}
            spec.update(mods[rid])
            fuzzy.append(spec)
        else:
            keep[_key(r, cols, idcol)] += 1
    fuzzy.extend(news)
    leftovers = []
    for r in post_rows.values():
        k = _key(r, cols, idcol)
        if keep.get(k, 0) > 0:
            keep[k] -= 1
        else:
            leftovers.append(r)
            if len(leftovers) > len(fuzzy):
                return False
    if any(v > 0 for v in keep.values()):
        return False
    return _matching(leftovers, fuzzy)


def check_all(pre, post, exp):
    for t in TABLES:
        if not check_table(t, table_rows(pre, t), table_rows(post, t), exp):
            return False
    return True


# =============================================================================================
# domain helpers on the pre-state
# =============================================================================================

def person_email(name):
    n = name.strip().lower()
    hits = [e for e in DIRECTORY if e.split("@")[0].split(".")[0] == n]
    if not hits:
        hits = [e for e in DIRECTORY if n in e.split("@")[0]]
    return hits[0] if hits else n


class Ctx:
    def __init__(self, pre, now):
        self.pre = pre
        self.now = now
        self.today = now.date()
        self.events = list(table_rows(pre, "calendar_events").items())
        self.emails = list(table_rows(pre, "emails").items())
        self.customers = list(table_rows(pre, "crm_data").items())
        self.tasks = list(table_rows(pre, "project_tasks").items())

    # ---- calendar
    @staticmethod
    def span(e):
        s = pdt(e.get("event_start"))
        d = pint(e.get("duration")) or 0
        if s is None:
            return None, None
        return s, s + _dt.timedelta(minutes=d)

    def events_on(self, day):
        out = []
        for rid, e in self.events:
            s, en = self.span(e)
            if s is not None and s.date() == day:
                out.append((s, rid, e))
        out.sort(key=lambda x: (x[0], x[1]))
        return out

    def free_slot(self, first_day, minutes, max_days=14, same_day_only=False):
        for k in range(max_days):
            day = first_day + _dt.timedelta(days=k)
            if not same_day_only and day.weekday() >= 5:
                continue
            busy = []
            for rid, e in self.events:
                s, en = self.span(e)
                if s is None:
                    continue
                if s.date() <= day <= en.date():
                    busy.append((s, en))
            open_t = _dt.datetime(day.year, day.month, day.day, 9, 0)
            close_t = _dt.datetime(day.year, day.month, day.day, 18, 0)
            cands = sorted({open_t} | {en for s, en in busy if open_t <= en <= close_t})
            for t in cands:
                t_end = t + _dt.timedelta(minutes=minutes)
                if t_end > close_t:
                    continue
                if all(not (s < t_end and en > t) for s, en in busy):
                    return t
            if same_day_only:
                return None
        return None

    def next_weekday(self, weekday):
        """The coming <weekday> (today counts if it is that weekday)."""
        return self.today + _dt.timedelta(days=(weekday - self.today.weekday()) % 7)

    def last_met(self, email):
        best = None
        for rid, e in self.events:
            if nemail(e.get("participant_email")) != nemail(email):
                continue
            s, en = self.span(e)
            if s is not None and s < self.now and (best is None or s > best):
                best = s
        return best

    def met_within(self, email, days):
        lo = self.now - _dt.timedelta(days=days)
        for rid, e in self.events:
            if nemail(e.get("participant_email")) != nemail(email):
                continue
            s, en = self.span(e)
            if s is not None and lo <= s < self.now:
                return True
        return False

    # ---- email
    def inbox_from(self, email):
        return [(rid, e) for rid, e in self.emails
                if nemail(e.get("sender/recipient")) == nemail(email) and nenum(e.get("inbox/outbox")) == "inbox"]

    @staticmethod
    def latest(items):
        """All (rid, row) sharing the maximal sent_datetime (ties -> several alternatives)."""
        dated = [(pdt(e.get("sent_datetime")), rid, e) for rid, e in items]
        dated = [x for x in dated if x[0] is not None]
        if not dated:
            return []
        mx = max(x[0] for x in dated)
        return [(rid, e) for d, rid, e in dated if d == mx]

    def about(self, subject, items=None):
        items = self.emails if items is None else items
        s = ntext(subject)
        return [(rid, e) for rid, e in items if s in ntext(e.get("subject"))]

    # ---- tasks
    def tasks_of(self, email, list_name=None):
        out = []
        for rid, t in self.tasks:
            if nemail(t.get("assigned_to_email")) != nemail(email):
                continue
            if list_name is not None and nenum(t.get("list_name")) != nenum(list_name):
                continue
            out.append((rid, t))
        return out

    def overdue(self, email):
        out = []
        for rid, t in self.tasks_of(email):
            d = pdate(t.get("due_date"))
            if d is not None and d < self.today and nenum(t.get("list_name")) != "completed":
                out.append((rid, t))
        return out

    def most_urgent(self, email):
        open_tasks = [(pdate(t.get("due_date")), rid, t) for rid, t in self.tasks_of(email)
                      if nenum(t.get("list_name")) != "completed" and pdate(t.get("due_date")) is not None]
        if not open_tasks:
            return []
        mn = min(x[0] for x in open_tasks)
        return [rid for d, rid, t in open_tasks if d == mn]

    def top_completed(self, board):
        c = Counter(nemail(t.get("assigned_to_email")) for rid, t in self.tasks
                    if nenum(t.get("board")) == nenum(board) and nenum(t.get("list_name")) == "completed")
        if not c:
            return []
        mx = max(c.values())
        return sorted(e for e, v in c.items() if v == mx)

    # ---- crm
    def customers_where(self, **conds):
        out = []
        for rid, c in self.customers:
            ok = True
            for f, v in conds.items():
                if f == "status_in":
                    if nenum(c.get("status")) not in {nenum(x) for x in v}:
                        ok = False
                elif f in ("assigned_to_email",):
                    if nemail(c.get(f)) != nemail(v):
                        ok = False
                elif f == "customer_name":
                    if nname(c.get(f)) != nname(v):
                        ok = False
                else:
                    if nenum(c.get(f)) != nenum(v):
                        ok = False
            if ok:
                out.append(rid)
        return out


# ---- spec builders ---------------------------------------------------------------------------

def new_event(name, email, start, minutes):
    return {
        "event_name": m_name(name) if name is not None else m_nonempty(),
        "participant_email": m_email(email),
        "event_start": m_dt(start),
        "duration": m_int(minutes),
    }


def new_email(recipient, subject_matcher, body_matcher):
    return {
        "inbox/outbox": m_enum("outbox"),
        "sender/recipient": m_email(recipient),
        "subject": subject_matcher,
        "body": body_matcher,
        "sent_datetime": m_any(),
    }


def forward_spec(orig, recipient):
    return new_email(recipient, m_contains(orig.get("subject")), m_contains(orig.get("body")))


def reply_spec(orig, text):
    return new_email(orig.get("sender/recipient"), m_contains(orig.get("subject")), m_contains(text))


def new_task(name, email_matcher, list_name, due_dates, board):
    return {
        "task_name": m_name(name),
        "assigned_to_email": email_matcher,
        "list_name": m_enum(list_name),
        "due_date": m_date_in(due_dates),
        "board": m_enum(board),
    }


def product(alts_lists):
    """Cartesian product of alternative lists of callables (Exp -> None)."""
    combos = [[]]
    for alts in alts_lists:
        combos = [c + [a] for c in combos for a in alts]
    return combos


def build(*option_groups):
    """Each option group is a list of functions applied to an Exp; one per group is chosen."""
    out = []
    for combo in product(option_groups):
        e = Exp()
        for f in combo:
            f(e)
        out.append(e)
    return out


def noop(e):
    return None


# =============================================================================================
# analytics conditions
# =============================================================================================

_METRIC_TOOL = {
    "average_session_duration": "analytics.get_average_session_duration",
    "engaged_users": "analytics.engaged_users_count",
    "total_visits": "analytics.total_visits_count",
}


def _canon_tool(name):
    if _env is not None:
        try:
            return _env.resolve_tool(name)
        except Exception:
            return None
    return name


def _truth_rows(pre):
    meta = pre.get("analytics_data") if isinstance(pre, dict) else None
    rows = None
    if isinstance(meta, list):
        rows = meta
    elif isinstance(meta, dict):
        for k in ("rows", "data", "seed"):
            if isinstance(meta.get(k), list):
                rows = meta[k]
                break
            if isinstance(meta.get(k), dict) and meta[k] and all(isinstance(v, dict) for v in meta[k].values()):
                rows = list(meta[k].values())
                break
    if rows is not None:
        out = []
        for r in rows:
            if not isinstance(r, dict):
                continue
            eng = r.get("user_engaged")
            out.append({
                "date_of_visit": str(pdate(r.get("date_of_visit")) or ""),
                "visitor_id": str(r.get("visitor_id")),
                "page_views": str(r.get("page_views")),
                "session_duration_seconds": str(r.get("session_duration_seconds")),
                "traffic_source": str(r.get("traffic_source")),
                "user_engaged": "True" if str(eng).strip().lower() in ("true", "1", "yes") else "False",
            })
        return out
    if _env is None:
        return None
    return _env.analytics_rows(meta if isinstance(meta, dict) else {})


def _daily(rows, metric, lo, hi, source=None):
    if _env is not None:
        return _env.analytics_daily(rows, metric, lo, hi, source)
    return None


def _trace_is_foreign(trace, rows):
    """True if some analytics result in the trace disagrees with the analytics rows we know."""
    if rows is None:
        return True
    for entry in trace or []:
        if not isinstance(entry, dict) or not entry.get("ok"):
            continue
        tool = _canon_tool(entry.get("tool"))
        res = entry.get("result")
        args = entry.get("args") if isinstance(entry.get("args"), dict) else {}
        metric = None
        source = None
        for m, t in _METRIC_TOOL.items():
            if tool == t:
                metric = m
        if tool == "analytics.traffic_source_count":
            metric = "traffic_source"
            source = str(args.get("traffic_source", "")).strip().lower()
            if _env is not None:
                source = _env.norm_enum(source, _env.TRAFFIC_SOURCES) or source
        if tool == "analytics.get_visitor_information_by_id" and isinstance(res, dict):
            vid = str(res.get("visitor_id"))
            mine = [r for r in rows if r["visitor_id"] == vid]
            if not mine or any(nval(mine[0].get(k)) != nval(v) for k, v in res.items() if k in mine[0]):
                return True
            continue
        if metric is None or not isinstance(res, dict):
            continue
        dates = [pdate(k) for k in res]
        if any(d is None for d in dates):
            continue
        truth = _daily(rows, metric, None, None, source)
        if truth is None:
            return True
        for k, v in res.items():
            d = str(pdate(k))
            try:
                fv = float(v)
            except Exception:
                return True
            if d not in truth or abs(float(truth[d]) - fv) > 1e-6:
                return True
    return False


def analytics_condition(pre, trace, metric, op, threshold, since, ctx):
    """True / False / None(unknown) for '<metric> was <op> <threshold> at any time since <since>'."""
    lo, hi = since.isoformat(), ctx.today.isoformat()

    def holds(series):
        vals = []
        for v in series.values():
            try:
                vals.append(float(v))
            except Exception:
                pass
        if op == "<":
            return any(v < threshold for v in vals)
        return any(v > threshold for v in vals)

    evidence = {}
    tool_name = _METRIC_TOOL[metric]
    for entry in trace or []:
        if not isinstance(entry, dict) or not entry.get("ok"):
            continue
        if _canon_tool(entry.get("tool")) != tool_name:
            continue
        res = entry.get("result")
        if not isinstance(res, dict):
            continue
        for k, v in res.items():
            d = pdate(k)
            if d is None or not (lo <= d.isoformat() <= hi):
                continue
            try:
                evidence[d.isoformat()] = float(v)
            except Exception:
                pass
    try:
        rows = _truth_rows(pre)
    except Exception:
        rows = None
    foreign = _trace_is_foreign(trace, rows)
    if not foreign and rows is not None:
        truth = _daily(rows, metric, lo, hi)
        if truth is not None:
            return holds(truth)
    if evidence:
        return holds(evidence)
    return None


# =============================================================================================
# task specifications
# =============================================================================================

CAL, CRM, EM, PM = "calendar_events", "crm_data", "emails", "project_tasks"


def _d(s):
    return pdate(s)


def spec_cancel_nth_on_day(ctx, day, which):
    evs = ctx.events_on(day)
    if not evs:
        return build([noop])
    t = evs[0][0] if which == "first" else evs[-1][0]
    rids = [rid for s, rid, e in evs if s == t]
    return build([lambda e, r=r: e.delete(CAL, r) for r in rids])


def spec_rename_last_on_day(ctx, day, new_name):
    evs = ctx.events_on(day)
    if not evs:
        return build([noop])
    t = evs[-1][0]
    rids = [rid for s, rid, e in evs if s == t]
    return build([lambda e, r=r: e.modify(CAL, r, event_name=m_name(new_name)) for r in rids])


def spec_push_back(ctx, day, person, minutes):
    em = person_email(person)
    evs = [(s, rid, e) for s, rid, e in ctx.events_on(day) if nemail(e.get("participant_email")) == em]
    if not evs:
        return build([noop])
    t = evs[0][0]
    rids = [rid for s, rid, e in evs if s == t]
    return build([lambda e, r=r: e.modify(CAL, r, event_start=m_dt(t + _dt.timedelta(minutes=minutes)))
                  for r in rids])


def spec_cancel_next_named(ctx, name):
    cands = []
    for rid, e in ctx.events:
        s, en = ctx.span(e)
        if s is not None and s >= ctx.now and nname(e.get("event_name")) == nname(name):
            cands.append((s, rid))
    if not cands:
        return build([noop])
    t = min(c[0] for c in cands)
    return build([lambda e, r=r: e.delete(CAL, r) for s, r in cands if s == t])


def spec_cancel_all_future_named(ctx, name):
    exp = Exp()
    for rid, e in ctx.events:
        s, en = ctx.span(e)
        if s is not None and s >= ctx.now and nname(e.get("event_name")) == nname(name):
            exp.delete(CAL, rid)
    return [exp]


def spec_catch_up_if_not_met(ctx, person, days, name, minutes=30):
    em = person_email(person)
    if ctx.met_within(em, days):
        return build([noop])
    slot = ctx.free_slot(ctx.today + _dt.timedelta(days=1), minutes)
    if slot is None:
        return build([noop])
    return build([lambda e: e.new(CAL, new_event(name, em, slot, minutes))])


def spec_delete_on_weekday(ctx, weekday, hour, before):
    day = ctx.next_weekday(weekday)
    sure, optional = [], []
    boundary = _dt.datetime(day.year, day.month, day.day, hour, 0)
    for s, rid, e in ctx.events_on(day):
        if before:
            if s < boundary:
                sure.append(rid)
        else:
            if s > boundary:
                sure.append(rid)
            elif s == boundary:
                optional.append(rid)  # "after 3" vs a meeting starting exactly at 3
    groups = [[lambda e, r=r: e.delete(CAL, r)] for r in sure]
    groups += [[noop, lambda e, r=r: e.delete(CAL, r)] for r in optional]
    return build(*groups) if groups else build([noop])


def spec_crm_update_by_name(ctx, name, **fields):
    rids = ctx.customers_where(customer_name=name)
    exp = Exp()
    for r in rids:
        exp.modify(CRM, r, **fields)
    return [exp]


def spec_crm_delete_where(ctx, **conds):
    exp = Exp()
    for r in ctx.customers_where(**conds):
        exp.delete(CRM, r)
    return [exp]


def spec_crm_modify_where(ctx, fields, **conds):
    exp = Exp()
    for r in ctx.customers_where(**conds):
        exp.modify(CRM, r, **fields)
    return [exp]


def spec_stale_proposals(ctx, product_name, weeks):
    cutoff = ctx.today - _dt.timedelta(weeks=weeks)
    sure, optional = [], []
    for rid in ctx.customers_where(status="Proposal", product_interest=product_name):
        c = dict(ctx.customers)[rid]
        d = pdate(c.get("last_contact_date"))
        if d is None:
            continue
        if d < cutoff:
            sure.append(rid)
        elif d == cutoff:
            optional.append(rid)
    groups = [[lambda e, r=r: e.modify(CRM, r, status=m_enum("Lost"))] for r in sure]
    groups += [[noop, lambda e, r=r: e.modify(CRM, r, status=m_enum("Lost"))] for r in optional]
    return build(*groups) if groups else build([noop])


def spec_delete_recent_from(ctx, person, days):
    em = person_email(person)
    lo = ctx.now - _dt.timedelta(days=days)
    exp = Exp()
    for rid, e in ctx.inbox_from(em):
        d = pdt(e.get("sent_datetime"))
        if d is not None and d >= lo:
            exp.delete(EM, rid)
    return [exp]


def spec_send(recipient, subject, body):
    return build([lambda e: e.new(EM, new_email(recipient, m_name(subject), m_contains(body)))])


def spec_forward_latest(ctx, items, recipients):
    latest = Ctx.latest(items)
    if not latest:
        return build([noop])
    opts = []
    for rid, orig in latest:
        def f(e, orig=orig):
            for rcp in recipients:
                e.new(EM, forward_spec(orig, rcp))
        opts.append(f)
    return build(opts)


def spec_reply_latest(ctx, items, text):
    latest = Ctx.latest(items)
    if not latest:
        return build([noop])
    return build([lambda e, orig=orig: e.new(EM, reply_spec(orig, text)) for rid, orig in latest])


def spec_new_meeting_tomorrow(ctx, name, person_or_email, minutes=30):
    em = person_or_email if "@" in person_or_email else person_email(person_or_email)
    slot = ctx.free_slot(ctx.today + _dt.timedelta(days=1), minutes, same_day_only=True)
    if slot is None:
        return None
    return lambda e: e.new(CAL, new_event(name, em, slot, minutes))


def next_fridays(ctx):
    first = ctx.today + _dt.timedelta(days=(4 - ctx.today.weekday()) % 7 or 7)
    return [first, first + _dt.timedelta(days=7)]


def _either(cond, yes_groups, no_groups):
    """cond True -> yes, False -> no, None (unknown) -> either."""
    if cond is True:
        return build(*yes_groups)
    if cond is False:
        return build(*no_groups)
    return build(*yes_groups) + build(*no_groups)


def expectations(task_id, ctx, pre, trace):
    T = task_id
    D = lambda s: _d(s)  # noqa: E731

    # ---------------- calendar
    if T == "calendar/001":
        return spec_cancel_nth_on_day(ctx, D("2023-12-13"), "first")
    if T == "calendar/016":
        return spec_rename_last_on_day(ctx, D("2023-12-08"), "feedback discussion")
    if T == "calendar/021":
        return spec_push_back(ctx, D("2023-12-04"), "yuki", 90)
    if T == "calendar/030":
        return spec_cancel_next_named(ctx, "Year-End Performance Assessment")
    if T == "calendar/038":
        return spec_cancel_next_named(ctx, "Quarterly Sales Review")
    if T == "calendar/039":
        return spec_cancel_next_named(ctx, "team evaluation")
    if T == "calendar/060":
        return spec_catch_up_if_not_met(ctx, "sofia", 3, None)
    if T == "calendar/064":
        return spec_catch_up_if_not_met(ctx, "amir", 4, "catch-up")
    if T == "calendar/069":
        return spec_catch_up_if_not_met(ctx, "carlos", 7, "catch-up")
    if T == "calendar/071":
        return spec_delete_on_weekday(ctx, 4, 12, before=True)
    if T == "calendar/078":
        return spec_delete_on_weekday(ctx, 1, 15, before=False)
    if T == "calendar/093":
        return spec_cancel_all_future_named(ctx, "Health & Wellness Expo")

    # ---------------- CRM
    crm = "customer_relationship_manager/"
    if T == crm + "004":
        return spec_crm_update_by_name(ctx, "Quinn Harris", status=m_enum("Won"))
    if T == crm + "008":
        return spec_crm_update_by_name(ctx, "Jordan Jones", status=m_enum("Won"))
    if T == crm + "009":
        return spec_crm_update_by_name(ctx, "Jamie Davis", status=m_enum("Lead"))
    if T == crm + "019":
        exp = Exp()
        for r in ctx.customers_where(customer_name="Jaden White"):
            exp.delete(CRM, r)
        return [exp]
    if T == crm + "039":
        return spec_crm_update_by_name(ctx, "Jamie Martin", assigned_to_email=m_email(person_email("sofia")))
    if T == crm + "042":
        return spec_crm_modify_where(ctx, {"assigned_to_email": m_email(person_email("lena"))},
                                     assigned_to_email=person_email("nadia"), product_interest="Training",
                                     status="Lead")
    if T == crm + "047":
        return spec_crm_modify_where(ctx, {"assigned_to_email": m_email(person_email("sofia"))},
                                     assigned_to_email=person_email("lena"), product_interest="Services",
                                     status="Lead")
    if T == crm + "052":
        return spec_crm_modify_where(ctx, {"assigned_to_email": m_email(person_email("raj"))},
                                     assigned_to_email=person_email("nadia"), product_interest="Consulting",
                                     status_in=["Qualified", "Proposal"])
    if T == crm + "063":
        return spec_crm_delete_where(ctx, assigned_to_email=person_email("lena"), status="Qualified",
                                     product_interest="Hardware")
    if T in (crm + "071", crm + "077"):
        return spec_stale_proposals(ctx, "Software", 6)
    if T == crm + "078":
        return spec_stale_proposals(ctx, "Hardware", 5)

    # ---------------- email
    if T == "email/014":
        return spec_delete_recent_from(ctx, "nia", 4)
    if T == "email/017":
        return spec_delete_recent_from(ctx, "nadia", 4)
    if T == "email/028":
        return spec_send(person_email("dmitri"), "Update on Product Launch Analysis",
                         "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. "
                         "When are you free?\n\nThanks,\n\nSam")
    if T == "email/037":
        items = ctx.about("Update on IT Systems Update Briefing", ctx.inbox_from(person_email("raj")))
        return spec_reply_latest(ctx, items, "Thanks for the update - I will get back to you tomorrow.")
    if T == "email/049":
        this_monday = ctx.today - _dt.timedelta(days=ctx.today.weekday())
        lo, hi = this_monday - _dt.timedelta(days=7), this_monday
        items = [(rid, e) for rid, e in ctx.about("Update on introductory call", ctx.inbox_from(person_email("nia")))
                 if pdt(e.get("sent_datetime")) is not None and lo <= pdt(e.get("sent_datetime")).date() < hi]
        exp = Exp()
        for rid, e in items:
            exp.new(EM, forward_spec(e, person_email("carlos")))
        return [exp]
    if T == "email/054":
        return spec_forward_latest(ctx, ctx.about("Task Update on Add animation to form submission button"),
                                   [person_email("raj")])
    if T == "email/056":
        return spec_forward_latest(ctx, ctx.about("Task Update on Design logo for blog"), [person_email("yuki")])
    if T == "email/068":
        return spec_forward_latest(ctx, ctx.inbox_from(person_email("akira")), [person_email("anaya")])
    if T == "email/069":
        return spec_forward_latest(ctx, ctx.inbox_from(person_email("olga")), [person_email("raj")])
    if T == "email/072":
        return spec_forward_latest(ctx, ctx.about("Update on IT Systems Update Briefing"),
                                   [person_email("dmitri"), person_email("yuki")])
    if T == "email/082":
        return spec_reply_latest(ctx, ctx.inbox_from(person_email("chenwei")), "Got it, thank you!")
    if T == "email/086":
        return spec_reply_latest(ctx, ctx.inbox_from(person_email("amir")), "Got it, thank you!")

    # ---------------- multi domain
    md = "multi_domain/"
    if T == md + "020":
        subj = "Update on Supply Chain Enhancement Workshop"
        items = [(rid, e) for rid, e in ctx.about(subj)
                 if pdate(e.get("sent_datetime")) == _dt.date(2023, 10, 19) and nenum(e.get("inbox/outbox")) == "inbox"]
        start = _dt.datetime(2023, 12, 11, 12, 0)
        senders = sorted({nemail(e.get("sender/recipient")) for rid, e in items})
        if not senders:
            return build([noop])
        return build([lambda e, s=s: e.new(CAL, new_event(subj, s, start, 90)) for s in senders])
    if T == md + "044":
        em = person_email("yuki")
        lo = ctx.now - _dt.timedelta(days=2)
        recent = [1 for rid, e in ctx.inbox_from(em)
                  if pdt(e.get("sent_datetime")) is not None and pdt(e.get("sent_datetime")) >= lo]
        if recent:
            return build([noop])
        fri = ctx.next_weekday(4)
        start = _dt.datetime(fri.year, fri.month, fri.day, 15, 30)
        return build([lambda e: e.new(CAL, new_event("Catch up with yuki", em, start, 30))])
    if T in (md + "051", md + "056"):
        person = "fatima" if T.endswith("051") else "yuki"
        em = person_email(person)
        last = ctx.last_met(em)
        send = lambda e: e.new(EM, new_email(em, m_name("Catch up soon?"), m_contains(  # noqa: E731
            "We haven't caught up in a while - can you send some availability over next week?")))
        if last is None:
            return build([send])
        gap = (ctx.today - last.date()).days
        if gap > 10:
            return build([send])
        if gap == 10:
            return build([send, noop])
        return build([noop])
    if T == md + "071":
        em = person_email("kofi")
        if ctx.overdue(em):
            return spec_send(em, "Overdue tasks", "You have a few overdue tasks - can you update me on them?")
        return spec_send(em, "Good work this sprint", "Nice work keeping on top of your tasks this sprint!")
    if T in (md + "084", md + "089"):
        person = "olga" if T.endswith("084") else "carlos"
        em = person_email(person)
        if not ctx.overdue(em):
            return build([noop])
        f = spec_new_meeting_tomorrow(ctx, "Catch up on overdue tasks", em)
        return build([f]) if f else build([noop])
    if T == md + "096":
        cond = analytics_condition(pre, trace, "average_session_duration", "<", 41, _dt.date(2023, 10, 17), ctx)
        send = lambda e: e.new(EM, new_email("jinsoo.kim@atlas.com", m_name("Update on average session duration"),  # noqa: E731
                                             m_contains("I noticed average session duration was less than 41 - "
                                                        "can you update me?")))
        return _either(cond, [[send]], [[noop]])
    if T == md + "109":
        cond = analytics_condition(pre, trace, "engaged_users", "<", 1, _dt.date(2023, 9, 10), ctx)
        f = spec_new_meeting_tomorrow(ctx, "Discuss engaged users", "nadia")
        return _either(cond, [[f or noop]], [[noop]])
    if T in (md + "120", md + "121"):
        if T.endswith("120"):
            cond = analytics_condition(pre, trace, "average_session_duration", ">", 19, _dt.date(2023, 11, 27), ctx)
        else:
            cond = analytics_condition(pre, trace, "average_session_duration", ">", 41, _dt.date(2023, 10, 3), ctx)
        tops = ctx.top_completed("Front end")
        fridays = next_fridays(ctx)
        opts = [lambda e, who=who: e.new(PM, new_task("Improve average session duration", m_email(who), "Backlog",
                                                      fridays, "Front end")) for who in tops] or [noop]
        return _either(cond, [opts], [[noop]])
    if T == md + "201":
        cond = analytics_condition(pre, trace, "total_visits", ">", 3, _dt.date(2023, 9, 18), ctx)
        kofi = person_email("kofi")
        fridays = next_fridays(ctx)
        task = lambda e: e.new(PM, new_task("Improve total visits", m_email(kofi), "Backlog", fridays,  # noqa: E731
                                            "Front end"))
        meet = spec_new_meeting_tomorrow(ctx, "Discuss total visits", kofi) or noop
        mail = lambda e: e.new(EM, new_email(kofi, m_name("New leads for you"),  # noqa: E731
                                             m_contains("total visits looks good, so there are new leads for you")))

        def leads(e):
            for r in ctx.customers_where(assigned_to_email=person_email("sofia"), status="Lead"):
                e.modify(CRM, r, assigned_to_email=m_email(kofi))
        return _either(cond, [[task], [meet]], [[mail], [leads]])

    # ---------------- project management
    pm = "project_management/"
    if T == pm + "012":
        return build([lambda e: e.new(PM, new_task("Create wireframe for dashboard", m_email(person_email("jinsoo")),
                                                   "Backlog", [_dt.date(2023, 12, 4)], "Front end"))])
    if T == pm + "019":
        return build([lambda e: e.new(PM, new_task("Fix bug in user authentication module",
                                                   m_email(person_email("yuki")), "Backlog",
                                                   [_dt.date(2023, 12, 6)], "Front end"))])
    if T in (pm + "033", pm + "035", pm + "034"):
        person = "luis" if T.endswith("034") else "fatima"
        exp = Exp()
        for rid, t in ctx.tasks_of(person_email(person), "In Review"):
            exp.modify(PM, rid, list_name=m_enum("Completed"))
        return [exp]
    if T in (pm + "045", pm + "048"):
        src, dst = ("santiago", "leila") if T.endswith("045") else ("chenwei", "yuki")
        exp = Exp()
        for rid, t in ctx.tasks_of(person_email(src), "In Progress"):
            exp.modify(PM, rid, assigned_to_email=m_email(person_email(dst)))
        return [exp]
    if T in (pm + "054", pm + "058"):
        person = "jinsoo" if T.endswith("054") else "santiago"
        exp = Exp()
        for rid, t in ctx.tasks_of(person_email(person), "In Progress"):
            exp.modify(PM, rid, list_name=m_enum("Backlog"))
        return [exp]
    if T in (pm + "072", pm + "073", pm + "078"):
        src, dst = {"072": ("nia", "olga"), "073": ("anaya", "nia"), "078": ("fatima", "kofi")}[T[-3:]]
        rids = ctx.most_urgent(person_email(src))
        if not rids:
            return build([noop])
        return build([lambda e, r=r: e.modify(PM, r, assigned_to_email=m_email(person_email(dst))) for r in rids])

    return None


# =============================================================================================
# entry point
# =============================================================================================

def _now_for(task_id):
    s = DEFAULT_NOW
    if _env is not None:
        s = getattr(_env, "TASK_NOW", {}).get(task_id, DEFAULT_NOW)
    return pdt(s)


def _verify(task_id, pre, post, trace, answer):
    if not isinstance(post, dict):
        return False
    if not isinstance(pre, dict) or not pre:
        if _env is None:
            return False
        e = _env.Env()
        e.reset(task_id)
        pre = e.state()
    if not isinstance(trace, list):
        trace = []
    ctx = Ctx(pre, _now_for(task_id))
    alts = expectations(task_id, ctx, pre, trace)
    if not alts:
        return False
    for exp in alts:
        if check_all(pre, post, exp):
            return True
    return False


def verify(task_id, pre, post, trace, answer):
    try:
        return "PASS" if _verify(task_id, pre, post, trace, answer) else "FAIL"
    except Exception:
        return "FAIL"
