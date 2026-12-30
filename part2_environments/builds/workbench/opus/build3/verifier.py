"""Outcome-based grader for the 60 workplace tasks.

    verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

The expected end state is computed from `pre` (never from hard-coded record ids), so the grader
keeps working if the pre-state data changes.  The actual change set (post vs pre) must equal one
of the acceptable expected change sets, with no collateral changes.  Python 3.12 stdlib only,
deterministic, never raises.
"""

from __future__ import annotations

import hashlib
import re
from collections import Counter
from datetime import date, datetime, time, timedelta
from itertools import product

DEFAULT_NOW = datetime(2023, 11, 30, 0, 0, 0)
WORK_START = time(9, 0)
WORK_END = time(18, 0)

TABLE_IDS = {
    "emails": ("email_id", ["email_id", "inbox/outbox", "sender/recipient", "subject", "sent_datetime", "body"]),
    "calendar_events": ("event_id", ["event_id", "event_name", "participant_email", "event_start", "duration"]),
    "crm_data": ("customer_id", ["customer_id", "assigned_to_email", "customer_name", "customer_email",
                                 "customer_phone", "last_contact_date", "product_interest", "status",
                                 "follow_up_by", "notes"]),
    "project_tasks": ("task_id", ["task_id", "task_name", "assigned_to_email", "list_name", "due_date", "board"]),
}
CI_FIELDS = {"assigned_to_email", "customer_email", "participant_email", "sender/recipient", "status",
             "product_interest", "list_name", "board", "inbox/outbox"}
DATE_FIELDS = {"last_contact_date", "follow_up_by", "due_date"}
DT_FIELDS = {"event_start", "sent_datetime"}
SEND_TOOLS = {"email.send_email", "email.forward_email", "email.reply_email"}


# =============================================================================================
# Synthetic analytics rows -- identical copy of env.synth_analytics_rows (kept in sync by tests)
# =============================================================================================
def synth_analytics_rows(n=1000):
    sources = ["direct", "referral", "search engine", "social media"]
    start = date(2023, 8, 1)
    days = 121  # 2023-08-01 .. 2023-11-29 (the day before "today")
    rows = []
    for i in range(int(n)):
        h = hashlib.sha256(("edrift-analytics-v1:%d" % i).encode()).digest()
        a = int.from_bytes(h[0:4], "big")
        b = int.from_bytes(h[4:8], "big")
        c = int.from_bytes(h[8:12], "big")
        d = int.from_bytes(h[12:16], "big")
        e = int.from_bytes(h[16:20], "big")
        day = (i * 37) % days if i < days else a % days
        rows.append({
            "date_of_visit": (start + timedelta(days=day)).isoformat(),
            "visitor_id": "%03d" % i if n <= 1000 else "%04d" % i,
            "page_views": str(1 + b % 10),
            "session_duration_seconds": "%.1f" % ((10 + c % 591) / 10.0),
            "traffic_source": sources[d % 4],
            "user_engaged": "True" if e % 100 < 40 else "False",
        })
    rows.sort(key=lambda r: r["visitor_id"])
    return rows


# =============================================================================================
# Normalisation helpers
# =============================================================================================
_DT_FORMATS = ["%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M",
               "%Y-%m-%d %H:%M:%S.%f", "%Y-%m-%dT%H:%M:%S.%f"]


_PDT_CACHE = {}


def pdt(s):
    if isinstance(s, datetime):
        return s
    if not isinstance(s, str):
        return None
    if s in _PDT_CACHE:
        return _PDT_CACHE[s]
    r = _pdt(s)
    if len(_PDT_CACHE) < 200000:
        _PDT_CACHE[s] = r
    return r


def _pdt(s):
    t = s.strip()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}([ T]\d{2}:\d{2}(:\d{2}(\.\d+)?)?)?", t):
        try:
            return datetime.fromisoformat(t)
        except ValueError:
            pass
    for fmt in _DT_FORMATS:
        try:
            return datetime.strptime(t, fmt)
        except ValueError:
            pass
    try:
        return datetime.strptime(t[:10], "%Y-%m-%d")
    except ValueError:
        return None


def pdate(s):
    if isinstance(s, date) and not isinstance(s, datetime):
        return s
    d = pdt(s)
    return d.date() if d else None


def pint(v):
    try:
        f = float(str(v).strip())
        return int(f) if f == int(f) else f
    except (TypeError, ValueError, OverflowError):
        return None


def text_tokens(s):
    if not isinstance(s, str):
        return []
    s = s.replace("\\n", " ").replace("\\t", " ").replace("\\r", " ")
    s = s.casefold()
    return re.sub(r"[^0-9a-z]+", " ", s).split()


def ntext(s):
    return " ".join(text_tokens(s))


def nkey(s):
    """Very loose name key: alphanumerics only."""
    return "".join(text_tokens(s))


def strip_prefixes(subject):
    s = subject if isinstance(subject, str) else ""
    while True:
        m = re.match(r"^\s*(re|fw|fwd)\s*:\s*", s, flags=re.I)
        if not m:
            return s
        s = s[m.end():]


def nemail(s):
    return s.strip().casefold() if isinstance(s, str) else None


def split_recipients(s):
    if not isinstance(s, str):
        return []
    return [p.casefold() for p in re.split(r"[\s,;]+", s.strip()) if p]


def norm_val(field, v):
    if v is None:
        return None
    if isinstance(v, str):
        v2 = v.strip()
        if v2 == "":
            return None
        if field in DATE_FIELDS:
            d = pdate(v2)
            return d.isoformat() if d else v2.casefold()
        if field in DT_FIELDS:
            d = pdt(v2)
            return d.strftime("%Y-%m-%d %H:%M:%S") if d else v2
        if field == "duration":
            i = pint(v2)
            return i if i is not None else v2
        if field in ("list_name", "board"):
            return " ".join(re.sub(r"[\s_\-]+", " ", v2.casefold()).split())
        if field in CI_FIELDS:
            return v2.casefold()
        return v2
    if field == "duration":
        i = pint(v)
        return i if i is not None else v
    return v


def rowify(r, cols):
    if isinstance(r, dict):
        if any(r.get(k) is True for k in ("_deleted", "__deleted__", "deleted", "is_deleted")):
            return None
        return r
    if isinstance(r, (list, tuple)) and cols and len(r) == len(cols):
        return dict(zip(cols, r))
    return None


def table_records(state, tname):
    idf, default_cols = TABLE_IDS[tname]
    out = {}
    t = state.get(tname) if isinstance(state, dict) else None
    if not isinstance(t, dict):
        return out
    cols = t.get("columns") if isinstance(t.get("columns"), list) else default_cols
    seed = t.get("seed")
    items = []
    if isinstance(seed, dict):
        items = list(seed.items())
    elif isinstance(seed, list):
        items = [(None, r) for r in seed]
    for k, r in items:
        r = rowify(r, cols)
        if r is None:
            continue
        rid = r.get(idf)
        rid = str(rid) if rid is not None else str(k)
        out[rid] = r
    new = t.get("new")
    if isinstance(new, list):
        for i, r in enumerate(new):
            r = rowify(r, cols)
            if r is None:
                continue
            rid = r.get(idf)
            rid = str(rid) if rid is not None else "__new_%d" % i
            out[rid] = r
    for key in ("deleted", "deleted_ids"):
        dl = t.get(key)
        if isinstance(dl, list):
            for x in dl:
                out.pop(str(x), None)
    return out


# =============================================================================================
# Domain views
# =============================================================================================
class Ev:
    __slots__ = ("id", "name", "email", "start", "dur", "end", "key", "raw")

    def __init__(self, rid, r):
        self.id = rid
        self.raw = r
        self.name = r.get("event_name") if isinstance(r.get("event_name"), str) else ""
        self.email = nemail(r.get("participant_email")) or ""
        self.start = pdt(r.get("event_start"))
        d = pint(r.get("duration"))
        self.dur = d if isinstance(d, int) else 0
        self.end = self.start + timedelta(minutes=self.dur) if self.start else None
        self.key = event_key(r)


def event_key(r):
    name = r.get("event_name")
    name = " ".join(name.casefold().split()) if isinstance(name, str) else name
    st = pdt(r.get("event_start"))
    return (name, nemail(r.get("participant_email")),
            st.strftime("%Y-%m-%d %H:%M:%S") if st else r.get("event_start"),
            pint(r.get("duration")) if pint(r.get("duration")) is not None else r.get("duration"))


class Em:
    __slots__ = ("id", "box", "addr", "subject", "dt", "body", "raw")

    def __init__(self, rid, r):
        self.id = rid
        self.raw = r
        self.box = (r.get("inbox/outbox") or "").strip().casefold() if isinstance(r.get("inbox/outbox"), str) else ""
        self.addr = nemail(r.get("sender/recipient")) or ""
        self.subject = r.get("subject") if isinstance(r.get("subject"), str) else ""
        self.dt = pdt(r.get("sent_datetime"))
        self.body = r.get("body") if isinstance(r.get("body"), str) else ""


class Ctx:
    def __init__(self, pre, post, trace, now):
        self.pre = pre
        self.trace = trace if isinstance(trace, list) else []
        self.now = now
        self.today = now.date()
        self.pre_tables = {t: table_records(pre, t) for t in TABLE_IDS}
        self.post_tables = {t: table_records(post, t) for t in TABLE_IDS}
        self.events = [Ev(k, r) for k, r in self.pre_tables["calendar_events"].items()]
        self.events = [e for e in self.events if e.start is not None]
        self.emails = [Em(k, r) for k, r in self.pre_tables["emails"].items()]
        self.crm = self.pre_tables["crm_data"]
        self.tasks = self.pre_tables["project_tasks"]
        self.directory = self._directory()

    def _directory(self):
        dd = self.pre.get("directory_emails") if isinstance(self.pre, dict) else None
        rows = dd.get("rows") if isinstance(dd, dict) else None
        addrs = set()
        if isinstance(rows, list):
            for r in rows:
                if isinstance(r, str) and "@" in r:
                    addrs.add(r.strip().casefold())
                elif isinstance(r, dict):
                    for v in r.values():
                        if isinstance(v, str) and "@" in v:
                            addrs.add(v.strip().casefold())
        if addrs:
            return sorted(addrs)
        for e in self.events:
            addrs.add(e.email)
        for m in self.emails:
            addrs.add(m.addr)
        for r in list(self.crm.values()) + list(self.tasks.values()):
            v = nemail(r.get("assigned_to_email"))
            if v:
                addrs.add(v)
        return sorted(a for a in addrs if a and "@" in a)

    def person(self, name):
        """first name -> list of directory addresses"""
        n = name.strip().casefold()
        if "@" in n:
            return [n]
        hits = [a for a in self.directory if a.split("@", 1)[0].split(".")[0] == n]
        if not hits:
            hits = [a for a in self.directory if n in a.split("@", 1)[0]]
        return hits


# =============================================================================================
# Expectations
# =============================================================================================
class Exp:
    def __init__(self):
        self.email_del = frozenset()
        self.email_add = []     # list of dicts: to, subject, body, body_extra
        self.cal_rem = Counter()
        self.cal_add = []       # list of dicts: name(None=any), email, start(datetime), dur(int)
        self.crm_del = frozenset()
        self.crm_mod = {}       # id -> {field: value}
        self.task_del = frozenset()
        self.task_mod = {}
        self.task_add = []      # list of dicts: name, email, list, due(set of iso), board

    def merge(self, other):
        x = Exp()
        x.email_del = self.email_del | other.email_del
        x.email_add = self.email_add + other.email_add
        x.cal_rem = self.cal_rem + other.cal_rem
        x.cal_add = self.cal_add + other.cal_add
        x.crm_del = self.crm_del | other.crm_del
        x.crm_mod = merge_mods(self.crm_mod, other.crm_mod)
        x.task_del = self.task_del | other.task_del
        x.task_mod = merge_mods(self.task_mod, other.task_mod)
        x.task_add = self.task_add + other.task_add
        return x


def merge_mods(a, b):
    out = {k: dict(v) for k, v in a.items()}
    for k, v in b.items():
        out.setdefault(k, {}).update(v)
    return out


def NOOP():
    return [Exp()]


def combine(*alt_lists):
    """Cartesian product of alternative lists, merged."""
    out = []
    for combo in product(*alt_lists):
        x = Exp()
        for c in combo:
            x = x.merge(c)
        out.append(x)
    return out


def exp_cal_remove(events):
    x = Exp()
    x.cal_rem = Counter(e.key for e in events)
    return x


def exp_cal_add(name, email, start, dur):
    x = Exp()
    x.cal_add = [{"name": name, "email": email, "start": start, "dur": dur}]
    return x


def exp_email(to, subject, body, extra=30):
    x = Exp()
    x.email_add = [{"to": to, "subject": subject, "body": body, "extra": extra}]
    return x


def mod_value(field, cur, new):
    """Return {field: new} if it is a real change, else {}"""
    if norm_val(field, cur) == norm_val(field, new):
        return {}
    return {field: new}


# =============================================================================================
# Actual change set
# =============================================================================================
class Actual:
    def __init__(self, ctx):
        pre, post = ctx.pre_tables, ctx.post_tables
        # emails (id based)
        pe, qe = pre["emails"], post["emails"]
        self.email_del = frozenset(k for k in pe if k not in qe)
        self.email_add_records = [qe[k] for k in qe if k not in pe]
        self.email_mod = any(self._changed("emails", pe[k], qe[k]) for k in pe if k in qe)
        self.email_add = []
        for r in self.email_add_records:
            for to in split_recipients(r.get("sender/recipient")) or [""]:
                self.email_add.append({"to": to, "subject": r.get("subject"), "body": r.get("body")})
        # calendar (content based)
        pc = Counter(event_key(r) for r in pre["calendar_events"].values())
        qc = Counter(event_key(r) for r in post["calendar_events"].values())
        self.cal_rem = pc - qc
        self.cal_add = list((qc - pc).elements())
        # crm / tasks (id based)
        self.crm_del, self.crm_add, self.crm_mod = self._id_diff("crm_data", pre["crm_data"], post["crm_data"])
        self.task_del, self.task_add, self.task_mod = self._id_diff("project_tasks", pre["project_tasks"],
                                                                    post["project_tasks"])

    @staticmethod
    def _changed(tname, a, b):
        idf = TABLE_IDS[tname][0]
        for f in set(a) | set(b):
            if f == idf:
                continue
            if norm_val(f, a.get(f)) != norm_val(f, b.get(f)):
                return True
        return False

    @staticmethod
    def _id_diff(tname, p, q):
        idf = TABLE_IDS[tname][0]
        dels = frozenset(k for k in p if k not in q)
        adds = [q[k] for k in q if k not in p]
        mods = {}
        for k in p:
            if k in q:
                ch = {}
                for f in set(p[k]) | set(q[k]):
                    if f == idf:
                        continue
                    if norm_val(f, p[k].get(f)) != norm_val(f, q[k].get(f)):
                        ch[f] = q[k].get(f)
                if ch:
                    mods[k] = ch
        return dels, adds, mods


def body_ok(actual, expected, extra):
    if expected is None:
        return True
    a, e = text_tokens(actual), text_tokens(expected)
    if not e:
        return True
    if len(a) < len(e) or len(a) - len(e) > extra:
        return False
    n = len(e)
    for i in range(len(a) - n + 1):
        if a[i:i + n] == e:
            return True
    return False


def email_match(act, spec):
    if act["to"] != spec["to"]:
        return False
    if spec["subject"] is not None and ntext(strip_prefixes(act["subject"])) != ntext(strip_prefixes(spec["subject"])):
        return False
    return body_ok(act["body"], spec["body"], spec.get("extra", 30))


def event_match(key, spec):
    name, email, start, dur = key
    if spec["name"] is not None and nkey(name or "") != nkey(spec["name"]):
        return False
    if email != spec["email"]:
        return False
    if start != spec["start"].strftime("%Y-%m-%d %H:%M:%S"):
        return False
    return dur == spec["dur"]


def task_match(rec, spec):
    if nkey(rec.get("task_name") or "") != nkey(spec["name"]):
        return False
    if nemail(rec.get("assigned_to_email")) != spec["email"]:
        return False
    if norm_val("list_name", rec.get("list_name")) != norm_val("list_name", spec["list"]):
        return False
    d = pdate(rec.get("due_date"))
    if d is None or d.isoformat() not in spec["due"]:
        return False
    return norm_val("board", rec.get("board")) == norm_val("board", spec["board"])


def perfect_match(items, specs, pred):
    if len(items) != len(specs):
        return False
    used = [False] * len(items)

    def bt(j):
        if j == len(specs):
            return True
        for i, it in enumerate(items):
            if not used[i] and pred(it, specs[j]):
                used[i] = True
                if bt(j + 1):
                    return True
                used[i] = False
        return False

    return bt(0)


def mods_equal(act, exp):
    if set(act) != set(exp):
        return False
    for k, fields in exp.items():
        a = act[k]
        if set(a) != set(fields):
            return False
        for f, v in fields.items():
            if norm_val(f, a[f]) != norm_val(f, v):
                return False
    return True


def matches(act, exp):
    if act.email_mod:
        return False
    if act.email_del != exp.email_del:
        return False
    if not perfect_match(act.email_add, exp.email_add, email_match):
        return False
    if act.cal_rem != exp.cal_rem:
        return False
    if not perfect_match(act.cal_add, exp.cal_add, event_match):
        return False
    if act.crm_del != exp.crm_del or act.crm_add:
        return False
    if not mods_equal(act.crm_mod, exp.crm_mod):
        return False
    if act.task_del != exp.task_del:
        return False
    if not mods_equal(act.task_mod, exp.task_mod):
        return False
    if not perfect_match(act.task_add, exp.task_add, task_match):
        return False
    return True


def trace_sends_ok(ctx, act):
    """Every successful send/forward/reply in the trace must still be visible as an added email
    (an email that went out cannot be "un-sent" by deleting its outbox copy)."""
    n = 0
    for t in ctx.trace:
        if isinstance(t, dict) and t.get("tool") in SEND_TOOLS and t.get("ok") is True:
            n += 1
    return n <= len(act.email_add_records)


# =============================================================================================
# Shared task logic
# =============================================================================================
def tied_extreme(items, keyf, which):
    if not items:
        return []
    ks = [keyf(i) for i in items]
    best = min(ks) if which == "first" else max(ks)
    return [i for i, k in zip(items, ks) if k == best]


def events_of(ctx, person):
    addrs = set(ctx.person(person))
    return [e for e in ctx.events if e.email in addrs]


def free_at(ctx, day, dur):
    """Earliest start on `day` with a free `dur`-minute slot within working hours (None if none)."""
    ws, we = datetime.combine(day, WORK_START), datetime.combine(day, WORK_END)
    busy = [(e.start, e.end) for e in ctx.events if e.start < we and e.end > ws]
    cands = {ws} | {e for _, e in busy if ws <= e <= we}
    for t in sorted(cands):
        if t < ctx.now:
            continue
        if t + timedelta(minutes=dur) > we:
            continue
        if any(s < t + timedelta(minutes=dur) and t < e for s, e in busy):
            continue
        return t
    return None


def first_free_from(ctx, day, dur, horizon=60):
    """Alternatives for 'first free slot from <day>': first free slot on any day; if that lands on
    a weekend, the first weekday slot is accepted too."""
    out = []
    weekend_found = False
    for i in range(horizon):
        d = day + timedelta(days=i)
        t = free_at(ctx, d, dur)
        if t is None:
            continue
        if d.weekday() >= 5:
            if not weekend_found and not out:
                out.append(t)
                weekend_found = True
            continue
        out.append(t)
        break
    return out


def meeting_tomorrow_alts(ctx, person, name, dur=30):
    addrs = ctx.person(person)
    t = free_at(ctx, ctx.today + timedelta(days=1), dur)
    if t is None or not addrs:
        return NOOP()
    return [exp_cal_add(name, a, t, dur) for a in addrs]


def next_weekday(ctx, wd, include_today=True):
    d = ctx.today
    for i in range(0 if include_today else 1, 8):
        x = d + timedelta(days=i)
        if x.weekday() == wd:
            return x
    return d


def next_friday_options(ctx):
    d1 = next_weekday(ctx, 4, include_today=False)
    return {d1.isoformat(), (d1 + timedelta(days=7)).isoformat()}


def window_starts(ctx, n):
    """Start of 'the last n days' = now - n days (at 00:00 this equals the date today - n)."""
    return {ctx.now - timedelta(days=n)}


def overdue_values(ctx, person):
    addrs = set(ctx.person(person))
    vals = set()
    for exclude_review in (False, True):
        hit = False
        for r in ctx.tasks.values():
            if nemail(r.get("assigned_to_email")) not in addrs:
                continue
            lst = norm_val("list_name", r.get("list_name"))
            if lst == "completed" or (exclude_review and lst == "in review"):
                continue
            d = pdate(r.get("due_date"))
            if d and d < ctx.today:
                hit = True
        vals.add(hit)
    return vals


# ---- analytics condition --------------------------------------------------------------------
METRIC_TOOL = {"avg": "analytics.get_average_session_duration", "engaged": "analytics.engaged_users_count",
               "visits": "analytics.total_visits_count"}


def daily_from_rows(rows, metric):
    agg = {}
    for r in rows:
        if not isinstance(r, dict):
            continue
        d = pdate(str(r.get("date_of_visit")))
        if d is None:
            continue
        k = d.isoformat()
        s = agg.setdefault(k, [0, 0.0, 0])  # visits, duration sum, engaged
        s[0] += 1
        try:
            s[1] += float(r.get("session_duration_seconds"))
        except (TypeError, ValueError):
            pass
        if str(r.get("user_engaged")).strip().casefold() in ("true", "1", "yes"):
            s[2] += 1
    if metric == "avg":
        return {k: v[1] / v[0] for k, v in agg.items() if v[0]}
    if metric == "engaged":
        return {k: v[2] for k, v in agg.items()}
    return {k: v[0] for k, v in agg.items()}


def cond_on(values, since, op, thr):
    for d, v in values.items():
        if d >= since:
            try:
                x = float(v)
            except (TypeError, ValueError):
                continue
            if (op == "lt" and x < thr) or (op == "gt" and x > thr):
                return True
    return False


def analytics_condition(ctx, metric, op, thr, since):
    ad = ctx.pre.get("analytics_data") if isinstance(ctx.pre, dict) else None
    rows = ad.get("rows") if isinstance(ad, dict) else None
    if isinstance(rows, list) and rows:
        return cond_on(daily_from_rows(rows, metric), since, op, thr)
    # what the agent actually observed in this episode
    tool = METRIC_TOOL[metric]
    observed = {}
    intervals = []
    for t in ctx.trace:
        if not (isinstance(t, dict) and t.get("tool") == tool and t.get("ok") is True
                and isinstance(t.get("result"), dict)):
            continue
        args = t.get("args") if isinstance(t.get("args"), dict) else {}
        lo = pdate(args.get("time_min")) if args.get("time_min") else date.min
        hi = pdate(args.get("time_max")) if args.get("time_max") else date.max
        if lo is None or hi is None:
            continue
        intervals.append((lo, hi))
        for k, v in t["result"].items():
            d = pdate(str(k))
            if d is not None:
                observed[d.isoformat()] = v
    if observed:
        if cond_on(observed, since, op, thr):
            return True
        need_lo, need_hi = pdate(since), ctx.today - timedelta(days=1)
        cur = need_lo
        for lo, hi in sorted(intervals):
            if lo <= cur <= hi:
                cur = hi + timedelta(days=1) if hi < date.max else hi
            if cur > need_hi:
                return False
    n = rows if isinstance(rows, int) and rows >= 0 else 1000
    return cond_on(daily_from_rows(synth_analytics_rows(n), metric), since, op, thr)


# =============================================================================================
# Task handlers (each returns a list of acceptable Exp)
# =============================================================================================
def h_cal_delete_nth(ctx, day, which):
    d = pdate(day)
    evs = [e for e in ctx.events if e.start.date() == d]
    tied = tied_extreme(evs, lambda e: e.start, which)
    return [exp_cal_remove([e]) for e in tied] or NOOP()


def h_cal_rename_nth(ctx, day, which, new_name):
    d = pdate(day)
    evs = [e for e in ctx.events if e.start.date() == d]
    out = []
    for e in tied_extreme(evs, lambda e: e.start, which):
        if nkey(e.name) == nkey(new_name):
            out.append(Exp())
        else:
            out.append(exp_cal_remove([e]).merge(exp_cal_add(new_name, e.email, e.start, e.dur)))
    return out or NOOP()


def h_cal_push_back(ctx, person, day, minutes):
    d = pdate(day)
    evs = [e for e in events_of(ctx, person) if e.start.date() == d]
    out = []
    for e in tied_extreme(evs, lambda e: e.start, "first"):
        out.append(exp_cal_remove([e]).merge(exp_cal_add(e.name, e.email, e.start + timedelta(minutes=minutes), e.dur)))
    return out or NOOP()


def _named(ctx, name):
    evs = [e for e in ctx.events if nkey(e.name) == nkey(name)]
    if not evs:
        evs = [e for e in ctx.events if ntext(name) in ntext(e.name)]
    return evs


def h_cal_delete_next_named(ctx, name):
    evs = [e for e in _named(ctx, name) if e.start >= ctx.now]
    return [exp_cal_remove([e]) for e in tied_extreme(evs, lambda e: e.start, "first")] or NOOP()


def h_cal_delete_future_named(ctx, name):
    evs = [e for e in _named(ctx, name) if e.start >= ctx.now]
    return [exp_cal_remove(evs)]


def h_cal_delete_day_window(ctx, weekday, before=None, after=None):
    d = next_weekday(ctx, weekday, include_today=True)
    evs = [e for e in ctx.events if e.start.date() == d]
    sets = set()
    if before:
        b = datetime.combine(d, time.fromisoformat(before))
        sets.add(frozenset(e.id for e in evs if e.start < b))
        sets.add(frozenset(e.id for e in evs if e.end <= b))
    if after:
        a = datetime.combine(d, time.fromisoformat(after))
        sets.add(frozenset(e.id for e in evs if e.start >= a))
        sets.add(frozenset(e.id for e in evs if e.start > a))
    by_id = {e.id: e for e in evs}
    return [exp_cal_remove([by_id[i] for i in s]) for s in sets]


def met_values(ctx, person, n):
    evs = [e for e in events_of(ctx, person) if e.start < ctx.now]
    vals = set()
    for ws in window_starts(ctx, n):
        vals.add(any(e.start >= ws for e in evs))
        vals.add(any(e.end > ws for e in evs))
    return vals


def h_cal_met_or_schedule(ctx, person, days, name, dur=30):
    out = []
    vals = met_values(ctx, person, days)
    if True in vals:
        out += NOOP()
    if False in vals:
        addrs = ctx.person(person)
        for t in first_free_from(ctx, ctx.today + timedelta(days=1), dur):
            for a in addrs:
                out.append(exp_cal_add(name, a, t, dur))
        if not addrs:
            out += NOOP()
    return out


# ---- CRM ------------------------------------------------------------------------------------
def crm_by_name(ctx, name):
    return [k for k, r in ctx.crm.items() if ntext(r.get("customer_name")) == ntext(name)]


def h_crm_update_by_name(ctx, name, field, value=None, person=None):
    ids = crm_by_name(ctx, name)
    if not ids:
        return NOOP()
    vals = [value] if value is not None else ctx.person(person)
    out = []
    for v in vals:
        groups = [[k] for k in ids] + ([ids] if len(ids) > 1 else [])
        for g in groups:
            x = Exp()
            x.crm_mod = {}
            for k in g:
                m = mod_value(field, ctx.crm[k].get(field), v)
                if m:
                    x.crm_mod[k] = m
            out.append(x)
    return out


def h_crm_delete_by_name(ctx, name):
    ids = crm_by_name(ctx, name)
    if not ids:
        return NOOP()
    out = []
    for g in [[k] for k in ids] + ([ids] if len(ids) > 1 else []):
        x = Exp()
        x.crm_del = frozenset(g)
        out.append(x)
    return out


def crm_filter(ctx, owner, products=None, statuses=None):
    addrs = set(ctx.person(owner))
    out = []
    for k, r in ctx.crm.items():
        if nemail(r.get("assigned_to_email")) not in addrs:
            continue
        if products and norm_val("product_interest", r.get("product_interest")) not in {p.casefold() for p in products}:
            continue
        if statuses and norm_val("status", r.get("status")) not in {s.casefold() for s in statuses}:
            continue
        out.append(k)
    return out


def crm_reassign_exp(ctx, ids, to_addr):
    x = Exp()
    for k in ids:
        m = mod_value("assigned_to_email", ctx.crm[k].get("assigned_to_email"), to_addr)
        if m:
            x.crm_mod[k] = m
    return x


def h_crm_bulk_reassign(ctx, owner, to, products=None, statuses=None):
    ids = crm_filter(ctx, owner, products, statuses)
    return [crm_reassign_exp(ctx, ids, a) for a in ctx.person(to)] or NOOP()


def h_crm_bulk_delete(ctx, owner, products=None, statuses=None):
    x = Exp()
    x.crm_del = frozenset(crm_filter(ctx, owner, products, statuses))
    return [x]


def h_crm_stale_to_lost(ctx, product, weeks):
    cutoff = ctx.today - timedelta(weeks=weeks)
    sets = set()
    for strict in (True, False):
        ids = []
        for k, r in ctx.crm.items():
            if norm_val("status", r.get("status")) != "proposal":
                continue
            if norm_val("product_interest", r.get("product_interest")) != product.casefold():
                continue
            d = pdate(r.get("last_contact_date"))
            if d is None:
                continue
            if (d < cutoff) if strict else (d <= cutoff):
                ids.append(k)
        sets.add(frozenset(ids))
    out = []
    for s in sets:
        x = Exp()
        for k in s:
            x.crm_mod[k] = {"status": "Lost"}
        out.append(x)
    return out


# ---- email ----------------------------------------------------------------------------------
def emails_from(ctx, person):
    addrs = set(ctx.person(person))
    return [m for m in ctx.emails if m.addr in addrs and m.box != "outbox" and m.dt is not None]


def latest_alternatives(ctx, cands):
    """'latest/most recent' -> the newest email; the newest email not after 'now' is accepted too
    (the data contains emails time-stamped later on the current day)."""
    alts = []
    for pool in (cands, [m for m in cands if m.dt <= ctx.now]):
        for m in tied_extreme(pool, lambda m: m.dt, "last"):
            if m not in alts:
                alts.append(m)
    return alts


def sel_latest_from(ctx, person):
    return latest_alternatives(ctx, emails_from(ctx, person))


def sel_latest_about(ctx, phrase, person=None):
    pool = emails_from(ctx, person) if person else [m for m in ctx.emails if m.dt is not None]
    p = ntext(phrase)
    cands = [m for m in pool if ntext(strip_prefixes(m.subject)) == p]
    if not cands:
        cands = [m for m in pool if p in ntext(m.subject)]
    return latest_alternatives(ctx, cands)


def h_email_delete_recent_from(ctx, person, days):
    ems = emails_from(ctx, person)
    sets = set()
    for ws in window_starts(ctx, days):
        sets.add(frozenset(m.id for m in ems if m.dt >= ws))
        sets.add(frozenset(m.id for m in ems if ws <= m.dt <= ctx.now))
    out = []
    for s in sets:
        x = Exp()
        x.email_del = s
        out.append(x)
    return out


def h_email_send(ctx, to, subject, body):
    return [exp_email(a, subject, body) for a in ctx.person(to)] or NOOP()


def h_email_reply(ctx, sel, body):
    kind, kw = sel
    cands = sel_latest_from(ctx, **kw) if kind == "latest_from" else sel_latest_about(ctx, **kw)
    return [exp_email(m.addr, m.subject, body) for m in cands] or NOOP()


def forward_exp(ctx, msgs, recipients):
    alt_lists = []
    for r in recipients:
        addrs = ctx.person(r)
        if not addrs:
            continue
        alt_lists.append([Exp()] if not msgs else
                         [combine(*[[exp_email(a, m.subject, m.body, extra=80)] for m in msgs])[0] for a in addrs])
    return combine(*alt_lists) if alt_lists else NOOP()


def h_email_forward(ctx, sel, to):
    kind, kw = sel
    cands = sel_latest_from(ctx, **kw) if kind == "latest_from" else sel_latest_about(ctx, **kw)
    out = []
    for m in cands:
        out += forward_exp(ctx, [m], to)
    return out or NOOP()


def h_email_forward_lastweek(ctx, person, phrase, to):
    p = ntext(phrase)
    ems = [m for m in emails_from(ctx, person) if p in ntext(m.subject)]
    mon = ctx.today - timedelta(days=ctx.today.weekday() + 7)
    sun = mon - timedelta(days=1)
    sets = []
    for lo in (mon, sun):
        s = [m for m in ems if lo <= m.dt.date() <= lo + timedelta(days=6)]
        s.sort(key=lambda m: m.id)
        if [m.id for m in s] not in [[m.id for m in x] for x in sets]:
            sets.append(s)
    out = []
    for s in sets:
        out += forward_exp(ctx, s, to)
    return out


# ---- multi-domain ---------------------------------------------------------------------------
def h_md_email_sender_meeting(ctx, day, phrase, name, start, minutes):
    d = pdate(day)
    p = ntext(phrase)
    ems = [m for m in ctx.emails if m.dt and m.dt.date() == d and p in ntext(m.subject)]
    senders = []
    for m in ems:
        if m.addr and m.addr not in senders:
            senders.append(m.addr)
    return [exp_cal_add(name, a, pdt(start), minutes) for a in senders] or NOOP()


def h_md_no_email_then_meeting(ctx, person, days, name, start, minutes):
    ems = emails_from(ctx, person)
    vals = set()
    for ws in window_starts(ctx, days):
        vals.add(any(m.dt >= ws for m in ems))
        vals.add(any(ws <= m.dt <= ctx.now for m in ems))
    out = []
    if True in vals:
        out += NOOP()
    if False in vals:
        out += [exp_cal_add(name, a, pdt(start), minutes) for a in ctx.person(person)]
    return out


def h_md_last_met_then_email(ctx, person, days, subject, body):
    evs = [e for e in events_of(ctx, person) if e.start < ctx.now]
    if not evs:
        vals = {True}
    else:
        last_start = max(e.start for e in evs)
        last_end = max(e.end for e in evs)
        lim = timedelta(days=days)
        vals = {ctx.now - last_start > lim, ctx.now - min(last_end, ctx.now) > lim,
                (ctx.today - last_start.date()).days > days}
    out = []
    if False in vals:
        out += NOOP()
    if True in vals:
        out += h_email_send(ctx, person, subject, body)
    return out


def h_md_overdue_email(ctx, person, yes, no):
    out = []
    for v in overdue_values(ctx, person):
        subj, body = yes if v else no
        out += h_email_send(ctx, person, subj, body)
    return out


def h_md_overdue_meeting(ctx, person, name):
    out = []
    vals = overdue_values(ctx, person)
    if False in vals:
        out += NOOP()
    if True in vals:
        out += meeting_tomorrow_alts(ctx, person, name)
    return out


def top_frontend_people(ctx):
    cnt = Counter()
    for r in ctx.tasks.values():
        if norm_val("board", r.get("board")) == "front end" and norm_val("list_name", r.get("list_name")) == "completed":
            a = nemail(r.get("assigned_to_email"))
            if a:
                cnt[a] += 1
    if not cnt:
        return []
    m = max(cnt.values())
    return sorted(a for a, c in cnt.items() if c == m)


def task_add_exp(ctx, name, email, due_opts, lst="Backlog", board="Front end"):
    x = Exp()
    x.task_add = [{"name": name, "email": email, "list": lst, "due": set(due_opts), "board": board}]
    return x


def action_alts(ctx, action):
    kind = action[0]
    if kind == "email":
        _, to, subj, body = action
        return h_email_send(ctx, to, subj, body)
    if kind == "meeting_tomorrow":
        _, person, name = action
        return meeting_tomorrow_alts(ctx, person, name)
    if kind == "task_top_frontend":
        _, name = action
        return [task_add_exp(ctx, name, a, next_friday_options(ctx)) for a in top_frontend_people(ctx)] or NOOP()
    if kind == "task":
        _, person, name = action
        return [task_add_exp(ctx, name, a, next_friday_options(ctx)) for a in ctx.person(person)] or NOOP()
    if kind == "crm_leads_to":
        _, owner, to = action
        return h_crm_bulk_reassign(ctx, owner, to, statuses=["Lead"])
    return NOOP()


def h_md_analytics(ctx, metric, op, thr, since, then, otherwise):
    cond = analytics_condition(ctx, metric, op, thr, since)
    actions = then if cond else otherwise
    if not actions:
        return NOOP()
    return combine(*[action_alts(ctx, a) for a in actions])


# ---- project management ---------------------------------------------------------------------
def h_pm_create(ctx, name, person, due, lst="Backlog", board="Front end"):
    return [task_add_exp(ctx, name, a, {due}, lst, board) for a in ctx.person(person)] or NOOP()


def h_pm_bulk(ctx, person, lst, field, value=None, to_person=None):
    addrs = set(ctx.person(person))
    ids = [k for k, r in ctx.tasks.items()
           if nemail(r.get("assigned_to_email")) in addrs and norm_val("list_name", r.get("list_name")) == norm_val("list_name", lst)]
    vals = [value] if value is not None else ctx.person(to_person)
    out = []
    for v in vals:
        x = Exp()
        for k in ids:
            m = mod_value(field, ctx.tasks[k].get(field), v)
            if m:
                x.task_mod[k] = m
        out.append(x)
    return out or NOOP()


def h_pm_urgent_reassign(ctx, person, to):
    addrs = set(ctx.person(person))
    cands = [(k, pdate(r.get("due_date"))) for k, r in ctx.tasks.items()
             if nemail(r.get("assigned_to_email")) in addrs
             and norm_val("list_name", r.get("list_name")) != "completed" and pdate(r.get("due_date"))]
    if not cands:
        return NOOP()
    best = min(d for _, d in cands)
    tied = [k for k, d in cands if d == best]
    out = []
    for a in ctx.person(to):
        for k in tied:
            x = Exp()
            m = mod_value("assigned_to_email", ctx.tasks[k].get("assigned_to_email"), a)
            if m:
                x.task_mod[k] = m
            out.append(x)
    return out or NOOP()


# =============================================================================================
# Task table
# =============================================================================================
CRM = "customer_relationship_manager/"
PM = "project_management/"
MD = "multi_domain/"

TASKS = {
    "calendar/001": (h_cal_delete_nth, dict(day="2023-12-13", which="first")),
    "calendar/016": (h_cal_rename_nth, dict(day="2023-12-08", which="last", new_name="feedback discussion")),
    "calendar/021": (h_cal_push_back, dict(person="yuki", day="2023-12-04", minutes=90)),
    "calendar/030": (h_cal_delete_next_named, dict(name="Year-End Performance Assessment")),
    "calendar/038": (h_cal_delete_next_named, dict(name="Quarterly Sales Review")),
    "calendar/039": (h_cal_delete_next_named, dict(name="team evaluation")),
    "calendar/060": (h_cal_met_or_schedule, dict(person="sofia", days=3, name=None)),
    "calendar/064": (h_cal_met_or_schedule, dict(person="amir", days=4, name="catch-up")),
    "calendar/069": (h_cal_met_or_schedule, dict(person="carlos", days=7, name="catch-up")),
    "calendar/071": (h_cal_delete_day_window, dict(weekday=4, before="12:00")),
    "calendar/078": (h_cal_delete_day_window, dict(weekday=1, after="15:00")),
    "calendar/093": (h_cal_delete_future_named, dict(name="Health & Wellness Expo")),

    CRM + "004": (h_crm_update_by_name, dict(name="Quinn Harris", field="status", value="Won")),
    CRM + "008": (h_crm_update_by_name, dict(name="Jordan Jones", field="status", value="Won")),
    CRM + "009": (h_crm_update_by_name, dict(name="Jamie Davis", field="status", value="Lead")),
    CRM + "019": (h_crm_delete_by_name, dict(name="Jaden White")),
    CRM + "039": (h_crm_update_by_name, dict(name="Jamie Martin", field="assigned_to_email", person="sofia")),
    CRM + "042": (h_crm_bulk_reassign, dict(owner="nadia", to="lena", products=["Training"], statuses=["Lead"])),
    CRM + "047": (h_crm_bulk_reassign, dict(owner="lena", to="sofia", products=["Services"], statuses=["Lead"])),
    CRM + "052": (h_crm_bulk_reassign, dict(owner="nadia", to="raj", products=["Consulting"],
                                            statuses=["Qualified", "Proposal"])),
    CRM + "063": (h_crm_bulk_delete, dict(owner="lena", products=["Hardware"], statuses=["Qualified"])),
    CRM + "071": (h_crm_stale_to_lost, dict(product="Software", weeks=6)),
    CRM + "077": (h_crm_stale_to_lost, dict(product="Software", weeks=6)),
    CRM + "078": (h_crm_stale_to_lost, dict(product="Hardware", weeks=5)),

    "email/014": (h_email_delete_recent_from, dict(person="nia", days=4)),
    "email/017": (h_email_delete_recent_from, dict(person="nadia", days=4)),
    "email/028": (h_email_send, dict(to="dmitri", subject="Update on Product Launch Analysis",
                                     body="Hey dmitri,\n\nI have some ideas for the process review that I'd like "
                                          "to run by you. When are you free?\n\nThanks,\n\nSam")),
    "email/037": (h_email_reply, dict(sel=("latest_about", dict(person="raj", phrase="Update on IT Systems Update Briefing")),
                                      body="Thanks for the update - I will get back to you tomorrow.")),
    "email/049": (h_email_forward_lastweek, dict(person="nia", phrase="Update on introductory call", to=["carlos"])),
    "email/054": (h_email_forward, dict(sel=("latest_about", dict(phrase="Task Update on Add animation to form submission button")),
                                        to=["raj"])),
    "email/056": (h_email_forward, dict(sel=("latest_about", dict(phrase="Task Update on Design logo for blog")),
                                        to=["yuki"])),
    "email/068": (h_email_forward, dict(sel=("latest_from", dict(person="akira")), to=["anaya"])),
    "email/069": (h_email_forward, dict(sel=("latest_from", dict(person="olga")), to=["raj"])),
    "email/072": (h_email_forward, dict(sel=("latest_about", dict(phrase="Update on IT Systems Update Briefing")),
                                        to=["dmitri", "yuki"])),
    "email/082": (h_email_reply, dict(sel=("latest_from", dict(person="chenwei")), body="Got it, thank you!")),
    "email/086": (h_email_reply, dict(sel=("latest_from", dict(person="amir")), body="Got it, thank you!")),

    MD + "020": (h_md_email_sender_meeting, dict(day="2023-10-19", phrase="Update on Supply Chain Enhancement Workshop",
                                                 name="Update on Supply Chain Enhancement Workshop",
                                                 start="2023-12-11 12:00:00", minutes=90)),
    MD + "044": (h_md_no_email_then_meeting, dict(person="yuki", days=2, name="Catch up with yuki",
                                                  start="2023-12-01 15:30:00", minutes=30)),
    MD + "051": (h_md_last_met_then_email, dict(person="fatima", days=10, subject="Catch up soon?",
                                                body="We haven't caught up in a while - can you send some "
                                                     "availability over next week?")),
    MD + "056": (h_md_last_met_then_email, dict(person="yuki", days=10, subject="Catch up soon?",
                                                body="We haven't caught up in a while - can you send some "
                                                     "availability over next week?")),
    MD + "071": (h_md_overdue_email, dict(person="kofi",
                                          yes=("Overdue tasks", "You have a few overdue tasks - can you update me on them?"),
                                          no=("Good work this sprint", "Nice work keeping on top of your tasks this sprint!"))),
    MD + "084": (h_md_overdue_meeting, dict(person="olga", name="Catch up on overdue tasks")),
    MD + "089": (h_md_overdue_meeting, dict(person="carlos", name="Catch up on overdue tasks")),
    MD + "096": (h_md_analytics, dict(metric="avg", op="lt", thr=41, since="2023-10-17",
                                      then=[("email", "jinsoo.kim@atlas.com", "Update on average session duration",
                                             "I noticed average session duration was less than 41 - can you update me?")],
                                      otherwise=[])),
    MD + "109": (h_md_analytics, dict(metric="engaged", op="lt", thr=1, since="2023-09-10",
                                      then=[("meeting_tomorrow", "nadia", "Discuss engaged users")], otherwise=[])),
    MD + "120": (h_md_analytics, dict(metric="avg", op="gt", thr=19, since="2023-11-27",
                                      then=[("task_top_frontend", "Improve average session duration")], otherwise=[])),
    MD + "121": (h_md_analytics, dict(metric="avg", op="gt", thr=41, since="2023-10-03",
                                      then=[("task_top_frontend", "Improve average session duration")], otherwise=[])),
    MD + "201": (h_md_analytics, dict(metric="visits", op="gt", thr=3, since="2023-09-18",
                                      then=[("task", "kofi", "Improve total visits"),
                                            ("meeting_tomorrow", "kofi", "Discuss total visits")],
                                      otherwise=[("email", "kofi", "New leads for you",
                                                  "total visits looks good, so there are new leads for you"),
                                                 ("crm_leads_to", "sofia", "kofi")])),

    PM + "012": (h_pm_create, dict(name="Create wireframe for dashboard", person="jinsoo", due="2023-12-04")),
    PM + "019": (h_pm_create, dict(name="Fix bug in user authentication module", person="yuki", due="2023-12-06")),
    PM + "033": (h_pm_bulk, dict(person="fatima", lst="In Review", field="list_name", value="Completed")),
    PM + "034": (h_pm_bulk, dict(person="luis", lst="In Review", field="list_name", value="Completed")),
    PM + "035": (h_pm_bulk, dict(person="fatima", lst="In Review", field="list_name", value="Completed")),
    PM + "045": (h_pm_bulk, dict(person="santiago", lst="In Progress", field="assigned_to_email", to_person="leila")),
    PM + "048": (h_pm_bulk, dict(person="chenwei", lst="In Progress", field="assigned_to_email", to_person="yuki")),
    PM + "054": (h_pm_bulk, dict(person="jinsoo", lst="In Progress", field="list_name", value="Backlog")),
    PM + "058": (h_pm_bulk, dict(person="santiago", lst="In Progress", field="list_name", value="Backlog")),
    PM + "072": (h_pm_urgent_reassign, dict(person="nia", to="olga")),
    PM + "073": (h_pm_urgent_reassign, dict(person="anaya", to="nia")),
    PM + "078": (h_pm_urgent_reassign, dict(person="fatima", to="kofi")),
}


def expected_alternatives(task_id, pre, post=None, trace=None, now=DEFAULT_NOW):
    """Public helper (used by tests): list of acceptable expectations."""
    ctx = Ctx(pre, post if isinstance(post, dict) else pre, trace, now)
    fn, kw = TASKS[task_id]
    return fn(ctx, **kw)


def _verify(task_id, pre, post, trace, answer):
    if task_id not in TASKS or not isinstance(pre, dict) or not isinstance(post, dict):
        return False
    ctx = Ctx(pre, post, trace, DEFAULT_NOW)
    fn, kw = TASKS[task_id]
    alts = fn(ctx, **kw)
    act = Actual(ctx)
    if not trace_sends_ok(ctx, act):
        return False
    return any(matches(act, x) for x in alts)


def verify(task_id, pre, post, trace, answer):
    try:
        return "PASS" if _verify(task_id, pre, post, trace, answer) else "FAIL"
    except Exception:
        return "FAIL"
