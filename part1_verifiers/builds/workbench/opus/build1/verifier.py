"""Verifier for the workplace tool-use environment (60 user-request tasks).

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

Approach
--------
For every task the expected outcome is *computed from the given pre-state* (not
hard-coded ids), following the reading documented in DECISIONS.md. A task yields
one or more acceptable "expectations"; each expectation lists, per table, which
pre-existing records must be deleted, which fields of which records must change
(and to what), and which new records must appear. The post-state must match one
expectation exactly: every other record must be unchanged and no other record may
be created (strict side-effect policy). Comparisons of free text are normalised
(case, whitespace, punctuation) and record ids / timestamps of new records are
ignored, so equivalent ways of reaching the same end state are accepted.

Conditions that depend on the analytics data (which is only present as a hash in
the state) are decided from the analytics tool results recorded in the trace.
"""

from __future__ import annotations

import ast
import json
import re
from datetime import date, datetime, timedelta

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

NOW = datetime(2023, 11, 30, 0, 0, 0)          # "current time" told to the agent
TODAY = NOW.date()
TOMORROW = TODAY + timedelta(days=1)            # Friday 2023-12-01
DAY_START_H = 9                                  # meetings not before 9am
DAY_END_H = 18                                   # ... nor ending after 6pm

TABLES = {
    "emails": ("emails", "email_id"),
    "calendar": ("calendar_events", "event_id"),
    "crm": ("crm_data", "customer_id"),
    "tasks": ("project_tasks", "task_id"),
}

FALLBACK_PEOPLE = {
    "aisha": "aisha.chen@atlas.com", "akira": "akira.sato@atlas.com",
    "amir": "amir.ali@atlas.com", "anaya": "anaya.patel@atlas.com",
    "carlos": "carlos.rodriguez@atlas.com", "chenwei": "chenwei.zhang@atlas.com",
    "dmitri": "dmitri.ivanov@atlas.com", "fatima": "fatima.khan@atlas.com",
    "jinsoo": "jinsoo.kim@atlas.com", "kofi": "kofi.mensah@atlas.com",
    "leila": "leila.azizi@atlas.com", "lena": "lena.schmidt@atlas.com",
    "luis": "luis.ortiz@atlas.com", "nadia": "nadia.moreau@atlas.com",
    "nia": "nia.johnson@atlas.com", "olga": "olga.petrova@atlas.com",
    "raj": "raj.patel@atlas.com", "santiago": "santiago.martinez@atlas.com",
    "sofia": "sofia.santos@atlas.com", "yuki": "yuki.tanaka@atlas.com",
}

_EMAIL_RE = re.compile(r"[a-z0-9_.+\-]+@[a-z0-9\-]+(?:\.[a-z0-9\-]+)+")


class _Malformed(Exception):
    pass


# ---------------------------------------------------------------------------
# Normalisation helpers
# ---------------------------------------------------------------------------

def _s(v) -> str:
    if v is None:
        return ""
    if isinstance(v, float) and v != v:  # NaN
        return ""
    return str(v)


def _txt(v) -> str:
    """Loose text: unescape literal \\n, casefold, non-alphanumerics -> space."""
    s = _s(v).replace("\\r", " ").replace("\\n", " ").replace("\\t", " ")
    s = s.casefold()
    s = re.sub(r"[^0-9a-z]+", " ", s)
    return " ".join(s.split())


def _compact(v) -> str:
    return _txt(v).replace(" ", "")


def _contains_text(haystack, needle) -> bool:
    n = _txt(needle)
    if not n:
        return True
    return (" " + n + " ") in (" " + _txt(haystack) + " ")


def _emails_in(v) -> list:
    return _EMAIL_RE.findall(_s(v).casefold())


def _dt(v):
    if v is None:
        return None
    if isinstance(v, datetime):
        return v.replace(tzinfo=None)
    if isinstance(v, date):
        return datetime(v.year, v.month, v.day)
    s = _s(v).strip()
    if not s:
        return None
    s = s.replace("T", " ").rstrip("Z").strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d",
                "%Y-%m-%d %H:%M:%S.%f", "%Y/%m/%d %H:%M:%S", "%Y/%m/%d"):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            pass
    try:
        d = datetime.fromisoformat(s)
        return d.replace(tzinfo=None)
    except (ValueError, TypeError):
        return None


def _date(v):
    d = _dt(v)
    return d.date() if d else None


def _num(v):
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v) if v == v else None
    m = re.match(r"\s*(-?\d+(?:\.\d+)?)", _s(v))
    return float(m.group(1)) if m else None


_DATE_FIELDS = {"event_start", "sent_datetime", "due_date", "last_contact_date", "follow_up_by"}
_EMAILISH_FIELDS = {"participant_email", "assigned_to_email", "customer_email", "sender/recipient"}


def _canon(field, v):
    """Canonical form used to decide whether an untouched field was changed."""
    s = _s(v).strip()
    if s.casefold() in ("", "none", "nan", "null", "nat"):
        return ""
    if field in _DATE_FIELDS:
        d = _dt(s)
        if d is not None:
            return d.isoformat()
    if field == "duration":
        n = _num(s)
        if n is not None:
            return repr(float(n))
    if field in _EMAILISH_FIELDS:
        return s.casefold()
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return repr(float(v))
    return s


# ---------------------------------------------------------------------------
# State materialisation
# ---------------------------------------------------------------------------

def _norm_id(x) -> str:
    s = _s(x).strip()
    if re.fullmatch(r"\d+(\.0+)?", s):
        s = s.split(".")[0]
        return s.zfill(8)
    return s


def _is_deleted_flag(rec) -> bool:
    for k in ("deleted", "is_deleted", "_deleted"):
        v = rec.get(k)
        if v is True or _s(v).casefold() in ("true", "1", "yes"):
            return True
    if _s(rec.get("inbox/outbox")).casefold() in ("trash", "deleted"):
        return True
    return False


def _as_rec(v, columns):
    if v is None:
        return None
    if isinstance(v, dict):
        return dict(v)
    if isinstance(v, (list, tuple)) and columns and len(v) == len(columns):
        return dict(zip(columns, v))
    if isinstance(v, (str, int)):
        return "SKIP"  # e.g. a list of ids; carries no record content
    raise _Malformed("bad record")


def _table(state, key, idcol) -> dict:
    if not isinstance(state, dict):
        raise _Malformed("state not a dict")
    t = state.get(key)
    recs: dict = {}
    if t is None:
        raise _Malformed("missing table " + key)
    if isinstance(t, list):
        t = {"rows": t}
    if not isinstance(t, dict):
        raise _Malformed("bad table " + key)
    columns = t.get("columns") if isinstance(t.get("columns"), list) else []
    anon = 0
    for src in ("seed", "rows", "records", "data", "current", "new", "added", "created"):
        obj = t.get(src)
        if isinstance(obj, dict):
            items = list(obj.items())
        elif isinstance(obj, list):
            items = [(None, x) for x in obj]
        else:
            continue
        for k, v in items:
            r = _as_rec(v, columns)
            if r == "SKIP":
                continue
            if r is None:
                if k is not None:
                    recs.pop(_norm_id(k), None)
                continue
            rid = r.get(idcol)
            if rid is None or _s(rid).strip() == "":
                rid = k
            if rid is None:
                anon += 1
                rid = "__anon_%d" % anon
            recs[_norm_id(rid)] = r
    for dk in ("deleted", "deleted_ids", "removed", "removed_ids", "tombstones"):
        obj = t.get(dk)
        if isinstance(obj, dict):
            obj = list(obj.keys())
        if isinstance(obj, list):
            for x in obj:
                if isinstance(x, dict):
                    x = x.get(idcol)
                recs.pop(_norm_id(x), None)
    for uk in ("updated", "updates", "modified", "patches"):
        obj = t.get(uk)
        if isinstance(obj, dict):
            for k, patch in obj.items():
                nk = _norm_id(k)
                if isinstance(patch, dict) and nk in recs:
                    recs[nk] = dict(recs[nk], **patch)
    return {k: r for k, r in recs.items() if not _is_deleted_flag(r)}


def _plots(state) -> set:
    t = state.get("plots_data") if isinstance(state, dict) else None
    out = set()
    if isinstance(t, dict):
        for k, v in t.items():
            if k == "columns":
                continue
            if isinstance(v, list):
                for x in v:
                    out.add(json.dumps(x, sort_keys=True, default=str))
            elif isinstance(v, dict):
                for kk, x in v.items():
                    out.add(json.dumps([kk, x], sort_keys=True, default=str))
    elif isinstance(t, list):
        for x in t:
            out.add(json.dumps(x, sort_keys=True, default=str))
    return out


# ---------------------------------------------------------------------------
# Expectations and matching
# ---------------------------------------------------------------------------

class Exp:
    def __init__(self):
        self.dels = {t: set() for t in TABLES}
        self.upds = {t: {} for t in TABLES}
        self.adds = {t: [] for t in TABLES}

    def delete(self, t, rid):
        self.dels[t].add(_norm_id(rid))
        return self

    def update(self, t, rid, field, pred):
        self.upds[t].setdefault(_norm_id(rid), {})[field] = pred
        return self

    def add(self, t, pred):
        self.adds[t].append(pred)
        return self

    def copy(self):
        e = Exp()
        for t in TABLES:
            e.dels[t] = set(self.dels[t])
            e.upds[t] = {k: dict(v) for k, v in self.upds[t].items()}
            e.adds[t] = list(self.adds[t])
        return e


def _bipartite(items, slots) -> bool:
    """True iff there is a perfect matching items<->slots (slot(item) -> bool)."""
    if len(items) != len(slots):
        return False
    n = len(items)
    if n == 0:
        return True
    adj = []
    for it in items:
        row = []
        for j, sl in enumerate(slots):
            try:
                ok = bool(sl(it))
            except Exception:
                ok = False
            if ok:
                row.append(j)
        if not row:
            return False
        adj.append(row)
    match_slot = [-1] * n

    def try_item(i, seen):
        for j in adj[i]:
            if j in seen:
                continue
            seen.add(j)
            if match_slot[j] == -1 or try_item(match_slot[j], seen):
                match_slot[j] = i
                return True
        return False

    for i in range(n):
        if not try_item(i, set()):
            return False
    return True


def _expand_email_recipients(rec):
    """A new email addressed to several people counts once per recipient."""
    addrs = _emails_in(rec.get("sender/recipient", rec.get("recipient", rec.get("to"))))
    if len(addrs) <= 1:
        return [rec]
    out = []
    for a in addrs:
        r = dict(rec)
        r["sender/recipient"] = a
        out.append(r)
    return out


def _check_table(tname, pre_recs, post_recs, dels, upds, adds) -> bool:
    idcol = TABLES[tname][1]
    post_only = [r for pid, r in post_recs.items() if pid not in pre_recs]
    if tname == "emails":
        expanded = []
        for r in post_only:
            expanded.extend(_expand_email_recipients(r))
        post_only = expanded
    slots = []
    for pid, prer in pre_recs.items():
        if pid in dels:
            if pid in post_recs:
                return False
            continue
        upd = upds.get(pid, {})
        fields = [f for f in prer.keys() if f != idcol]
        for f in upd:
            if f not in fields:
                fields.append(f)

        def matches(rec, prer=prer, upd=upd, fields=fields):
            for f in fields:
                if f in upd:
                    if not upd[f](rec.get(f)):
                        return False
                elif _canon(f, rec.get(f)) != _canon(f, prer.get(f)):
                    return False
            return True

        if pid in post_recs:
            if not matches(post_recs[pid]):
                return False
        else:
            # deleted although it should still exist: accept only if an
            # equivalent record was re-created (delete + create pattern)
            slots.append(matches)
    slots.extend(adds)
    return _bipartite(post_only, slots)


def _check(exp: Exp, pre_tabs, post_tabs) -> bool:
    for t in TABLES:
        if not _check_table(t, pre_tabs[t], post_tabs[t], exp.dels[t], exp.upds[t], exp.adds[t]):
            return False
    return True


# ---- field predicates ------------------------------------------------------

def P_text(expected):
    target = _compact(expected)
    return lambda v: _compact(v) == target


def P_ci(expected):
    return P_text(expected)


def P_addr(expected):
    exp = expected.casefold()
    return lambda v: _emails_in(v) == [exp]


def P_dt(expected: datetime):
    return lambda v: _dt(v) == expected


def P_date_in(expected_dates):
    s = set(expected_dates)
    return lambda v: _date(v) in s


# ---- new-record predicates -------------------------------------------------

def new_event(participant, start: datetime, duration_min, name=None):
    def pred(r):
        if _emails_in(r.get("participant_email", r.get("participant"))) != [participant.casefold()]:
            return False
        if _dt(r.get("event_start", r.get("start"))) != start:
            return False
        d = _num(r.get("duration"))
        if d is None or abs(d - float(duration_min)) > 1e-6:
            return False
        if name is not None and _compact(r.get("event_name", r.get("name"))) != _compact(name):
            return False
        return True
    return pred


def new_task(name, assignee, list_name, due_dates, board):
    dues = set(due_dates)

    def pred(r):
        return (_compact(r.get("task_name")) == _compact(name)
                and _emails_in(r.get("assigned_to_email")) == [assignee.casefold()]
                and _compact(r.get("list_name")) == _compact(list_name)
                and _date(r.get("due_date")) in dues
                and _compact(r.get("board")) == _compact(board))
    return pred


def _email_to(r):
    return _emails_in(r.get("sender/recipient", r.get("recipient", r.get("to"))))


def _not_inbox(r):
    return _s(r.get("inbox/outbox")).strip().casefold() != "inbox"


def new_mail(to, subject, body):
    """A freshly composed email: exact (normalised) subject, body contains text."""
    def pred(r):
        return (_not_inbox(r) and _email_to(r) == [to.casefold()]
                and _compact(r.get("subject")) == _compact(subject)
                and _contains_text(r.get("body"), body))
    return pred


def fwd_mail(orig, to):
    """Forward of `orig` (pre-state email record) to `to`."""
    def pred(r):
        return (_not_inbox(r) and _email_to(r) == [to.casefold()]
                and _compact(orig.get("subject")) in _compact(r.get("subject"))
                and _contains_text(r.get("body"), orig.get("body")))
    return pred


def reply_mail(orig, body):
    """Reply to `orig`: goes to its sender, keeps its subject, contains text."""
    to = (_emails_in(orig.get("sender/recipient")) or [""])[0]

    def pred(r):
        return (_not_inbox(r) and _email_to(r) == [to]
                and _compact(orig.get("subject")) in _compact(r.get("subject"))
                and _contains_text(r.get("body"), body))
    return pred


# ---------------------------------------------------------------------------
# Pre-state context
# ---------------------------------------------------------------------------

class Ctx:
    def __init__(self, pre_tabs):
        self.tabs = pre_tabs
        self.events = []
        for rid, r in pre_tabs["calendar"].items():
            st = _dt(r.get("event_start"))
            du = _num(r.get("duration"))
            if st is None:
                continue
            en = st + timedelta(minutes=du or 0)
            self.events.append({"id": rid, "rec": r, "start": st, "end": en,
                                "name": r.get("event_name"),
                                "who": (_emails_in(r.get("participant_email")) or [""])[0]})
        self.emails = []
        for rid, r in pre_tabs["emails"].items():
            self.emails.append({"id": rid, "rec": r, "sent": _dt(r.get("sent_datetime")),
                                "who": (_emails_in(r.get("sender/recipient")) or [""])[0],
                                "subject": r.get("subject"),
                                "inbox": _s(r.get("inbox/outbox")).casefold() == "inbox"})
        self.tasks = [{"id": rid, "rec": r, "due": _date(r.get("due_date")),
                       "who": (_emails_in(r.get("assigned_to_email")) or [""])[0],
                       "list": _compact(r.get("list_name")), "board": _compact(r.get("board"))}
                      for rid, r in pre_tabs["tasks"].items()]
        self.crm = [{"id": rid, "rec": r,
                     "who": (_emails_in(r.get("assigned_to_email")) or [""])[0],
                     "name": _compact(r.get("customer_name")),
                     "status": _compact(r.get("status")),
                     "product": _compact(r.get("product_interest")),
                     "last": _date(r.get("last_contact_date"))}
                    for rid, r in pre_tabs["crm"].items()]
        # first name -> address
        people = {}
        addrs = set()
        for e in self.events:
            addrs.add(e["who"])
        for e in self.emails:
            addrs.add(e["who"])
        for t in self.tasks:
            addrs.add(t["who"])
        for c in self.crm:
            addrs.add(c["who"])
        for a in sorted(x for x in addrs if x):
            first = a.split("@")[0].split(".")[0]
            people.setdefault(first, a)
        self.people = people

    def person(self, name):
        n = name.casefold()
        return self.people.get(n) or FALLBACK_PEOPLE.get(n) or n

    # ---- calendar helpers ----
    def events_on(self, d):
        return sorted((e for e in self.events if e["start"].date() == d),
                      key=lambda e: (e["start"], e["end"], e["id"]))

    def first_free(self, d, minutes):
        lo = datetime(d.year, d.month, d.day, DAY_START_H)
        hi = datetime(d.year, d.month, d.day, DAY_END_H)
        busy = [(e["start"], e["end"]) for e in self.events
                if e["start"] < hi and e["end"] > lo]
        cands = sorted({lo} | {en for _, en in busy if lo <= en <= hi})
        dur = timedelta(minutes=minutes)
        for c in cands:
            end = c + dur
            if end > hi:
                continue
            if all(not (c < be and bs < end) for bs, be in busy):
                return c
        return None

    def met_within(self, who, days):
        lo = NOW - timedelta(days=days)
        return any(e["who"] == who and lo <= e["start"] < NOW for e in self.events)

    def last_meeting(self, who):
        past = [e["start"] for e in self.events if e["who"] == who and e["start"] < NOW]
        return max(past) if past else None

    # ---- task helpers ----
    def overdue(self, who):
        return [t for t in self.tasks if t["who"] == who and t["due"] is not None
                and t["due"] < TODAY and t["list"] != "completed"]


def _min_ties(items, key):
    if not items:
        return []
    k = min(key(x) for x in items)
    return [x for x in items if key(x) == k]


def _max_ties(items, key):
    if not items:
        return []
    k = max(key(x) for x in items)
    return [x for x in items if key(x) == k]


def _alts(base: Exp, choices, fn):
    """One alternative per choice; if no choice exists, the base (no-op)."""
    if not choices:
        return [base]
    out = []
    for c in choices:
        e = base.copy()
        fn(e, c)
        out.append(e)
    return out


# ---------------------------------------------------------------------------
# Analytics evidence from the trace
# ---------------------------------------------------------------------------

def _parse_result(res):
    if isinstance(res, (dict, list, int, float)) and not isinstance(res, bool):
        return res
    if isinstance(res, str):
        s = res.strip()
        for loader in (json.loads, ast.literal_eval):
            try:
                return loader(s)
            except Exception:
                pass
        # dicts embedded in text
        m = re.search(r"\{.*\}", s, re.S)
        if m:
            for loader in (json.loads, ast.literal_eval):
                try:
                    return loader(m.group(0))
                except Exception:
                    pass
        n = _num(s)
        if n is not None and re.fullmatch(r"\s*-?\d+(\.\d+)?\s*", s):
            return n
    return None


def _date_dict(obj, depth=0):
    if depth > 3:
        return None
    if isinstance(obj, dict):
        if not obj:
            return {}
        good = {}
        for k, v in obj.items():
            d = _date(k)
            n = _num(v)
            if d is None or n is None:
                good = None
                break
            good[d] = n
        if good is not None:
            return good
        for v in obj.values():
            r = _date_dict(v, depth + 1)
            if r is not None:
                return r
    if isinstance(obj, list):
        merged = {}
        found = False
        for x in obj:
            if isinstance(x, (list, tuple)) and len(x) == 2:
                d, n = _date(x[0]), _num(x[1])
                if d is not None and n is not None:
                    merged[d] = n
                    found = True
            elif isinstance(x, dict):
                d = _date(x.get("date") or x.get("date_of_visit") or x.get("day"))
                vals = [v for k, v in x.items() if k not in ("date", "date_of_visit", "day")]
                if d is not None and len(vals) == 1 and _num(vals[0]) is not None:
                    merged[d] = _num(vals[0])
                    found = True
        if found:
            return merged
    return None


_PAIR_RE = re.compile(r"(\d{4}-\d{2}-\d{2})(?:[ T]\d{2}:\d{2}(?::\d{2})?)?['\"]?\s*[:=,]?\s*(-?\d+(?:\.\d+)?)")


def _date_pairs_from_text(s):
    """Last-resort parser for textual results such as '2023-10-17: 35.2'."""
    out = {}
    for ds, vs in _PAIR_RE.findall(s or ""):
        d = _date(ds)
        if d is not None:
            out[d] = float(vs)
    return out or None


_METRIC_TOOLS = {
    "session": "get_average_session_duration",
    "engaged": "engaged_users_count",
    "visits": "total_visits_count",
}


def _tool_short(name):
    s = _s(name)
    for sep in (".", "__", "/"):
        if sep in s:
            s = s.split(sep)[-1]
    return s.strip()


def _analytics_condition(trace, metric, since: date, op, thr, prior=True):
    """Decide "metric <op> thr on any day since `since`" from trace evidence."""
    tool = _METRIC_TOOLS[metric]
    cmp = (lambda v: v < thr) if op == "<" else (lambda v: v > thr)
    values = {}
    covered = []
    for st in trace or []:
        if not isinstance(st, dict) or _tool_short(st.get("tool")) != tool:
            continue
        if st.get("ok") is False or st.get("error"):
            continue
        args = st.get("args")
        lo = hi = None
        if isinstance(args, dict):
            lo, hi = args.get("time_min"), args.get("time_max")
        elif isinstance(args, (list, tuple)):
            lo = args[0] if len(args) > 0 else None
            hi = args[1] if len(args) > 1 else None
        lo_d = _date(lo) if lo not in (None, "") else date.min
        hi_d = _date(hi) if hi not in (None, "") else date.max
        raw = st.get("result")
        res = _parse_result(raw)
        dd = _date_dict(res)
        if dd is None and isinstance(raw, str):
            dd = _date_pairs_from_text(raw)
        if dd is None:
            # an aggregate average over a window inside the asked period is
            # enough to prove the existence of a qualifying day
            if (metric == "session" and isinstance(res, (int, float)) and lo_d is not None
                    and hi_d is not None and lo_d >= since and hi_d >= lo_d and cmp(float(res))):
                return True
            continue
        values.update(dd)
        if lo_d is not None and hi_d is not None:
            covered.append((lo_d, hi_d))
    relevant = [v for d, v in values.items() if since <= d <= TODAY]
    if any(cmp(v) for v in relevant):
        return True
    # conclusive "no": the queried windows cover [since, yesterday]
    need_hi = TODAY - timedelta(days=1)
    cur = since
    for lo_d, hi_d in sorted(covered):
        if lo_d > cur:
            break
        if hi_d >= need_hi:
            return False
        if hi_d >= cur:
            cur = hi_d + timedelta(days=1)
    return prior


# ---------------------------------------------------------------------------
# Task logic
# ---------------------------------------------------------------------------

def _cal_delete_first_on(C, d):
    return _alts(Exp(), _min_ties(C.events_on(d), lambda e: e["start"]),
                 lambda e, ev: e.delete("calendar", ev["id"]))


def _cal_delete_next_named(C, name):
    fut = [e for e in C.events if _compact(e["name"]) == _compact(name) and e["start"] >= NOW]
    return _alts(Exp(), _min_ties(fut, lambda e: e["start"]),
                 lambda e, ev: e.delete("calendar", ev["id"]))


def _cal_catchup(C, who_name, days, ev_name):
    who = C.person(who_name)
    if C.met_within(who, days):
        return [Exp()]
    slot = C.first_free(TOMORROW, 30)
    if slot is None:
        return [Exp()]
    return [Exp().add("calendar", new_event(who, slot, 30, ev_name))]


def t_cal_001(C, tr):
    return _cal_delete_first_on(C, date(2023, 12, 13))


def t_cal_016(C, tr):
    evs = _max_ties(C.events_on(date(2023, 12, 8)), lambda e: e["start"])
    return _alts(Exp(), evs, lambda e, ev: e.update("calendar", ev["id"], "event_name",
                                                    P_text("feedback discussion")))


def t_cal_021(C, tr):
    yuki = C.person("yuki")
    evs = [e for e in C.events_on(date(2023, 12, 4)) if e["who"] == yuki]
    return _alts(Exp(), _min_ties(evs, lambda e: e["start"]),
                 lambda e, ev: e.update("calendar", ev["id"], "event_start",
                                        P_dt(ev["start"] + timedelta(minutes=90))))


def t_cal_030(C, tr):
    return _cal_delete_next_named(C, "Year-End Performance Assessment")


def t_cal_038(C, tr):
    return _cal_delete_next_named(C, "Quarterly Sales Review")


def t_cal_039(C, tr):
    return _cal_delete_next_named(C, "team evaluation")


def t_cal_060(C, tr):
    return _cal_catchup(C, "sofia", 3, None)


def t_cal_064(C, tr):
    return _cal_catchup(C, "amir", 4, "catch-up")


def t_cal_069(C, tr):
    return _cal_catchup(C, "carlos", 7, "catch-up")


def t_cal_071(C, tr):
    fri = date(2023, 12, 1)
    e = Exp()
    for ev in C.events_on(fri):
        if ev["start"].hour < 12:
            e.delete("calendar", ev["id"])
    return [e]


def t_cal_078(C, tr):
    tue = date(2023, 12, 5)
    out = []
    for incl in (False, True):
        e = Exp()
        for ev in C.events_on(tue):
            t = ev["start"].time()
            three = datetime(2000, 1, 1, 15).time()
            if t > three or (incl and t == three):
                e.delete("calendar", ev["id"])
        out.append(e)
    return out


def t_cal_093(C, tr):
    e = Exp()
    for ev in C.events:
        if _compact(ev["name"]) == _compact("Health & Wellness Expo") and ev["start"] >= NOW:
            e.delete("calendar", ev["id"])
    return [e]


# ---- CRM ----

def _crm_by_name(C, name):
    return [c for c in C.crm if c["name"] == _compact(name)]


def _crm_set_field(C, name, field, pred):
    return _alts(Exp(), _crm_by_name(C, name), lambda e, c: e.update("crm", c["id"], field, pred))


def t_crm_004(C, tr):
    return _crm_set_field(C, "Quinn Harris", "status", P_ci("Won"))


def t_crm_008(C, tr):
    return _crm_set_field(C, "Jordan Jones", "status", P_ci("Won"))


def t_crm_009(C, tr):
    return _crm_set_field(C, "Jamie Davis", "status", P_ci("Lead"))


def t_crm_019(C, tr):
    return _alts(Exp(), _crm_by_name(C, "Jaden White"), lambda e, c: e.delete("crm", c["id"]))


def t_crm_039(C, tr):
    return _crm_set_field(C, "Jamie Martin", "assigned_to_email", P_addr(C.person("sofia")))


def _crm_reassign_leads(C, base, owner, product, new_owner):
    """'X's leads': accept status == Lead, or all of X's customers."""
    own, new = C.person(owner), C.person(new_owner)
    out = []
    for only_leads in (True, False):
        e = base.copy()
        for c in C.crm:
            if c["who"] != own:
                continue
            if product is not None and c["product"] != _compact(product):
                continue
            if only_leads and c["status"] != "lead":
                continue
            e.update("crm", c["id"], "assigned_to_email", P_addr(new))
        out.append(e)
    return out


def t_crm_042(C, tr):
    return _crm_reassign_leads(C, Exp(), "nadia", "Training", "lena")


def t_crm_047(C, tr):
    return _crm_reassign_leads(C, Exp(), "lena", "Services", "sofia")


def t_crm_052(C, tr):
    e = Exp()
    nadia, raj = C.person("nadia"), C.person("raj")
    for c in C.crm:
        if c["who"] == nadia and c["product"] == "consulting" and c["status"] in ("qualified", "proposal"):
            e.update("crm", c["id"], "assigned_to_email", P_addr(raj))
    return [e]


def t_crm_063(C, tr):
    e = Exp()
    lena = C.person("lena")
    for c in C.crm:
        if c["who"] == lena and c["status"] == "qualified" and c["product"] == "hardware":
            e.delete("crm", c["id"])
    return [e]


def _crm_stale_proposals(C, product, weeks):
    cutoff = TODAY - timedelta(weeks=weeks)
    out = []
    for inclusive in (False, True):
        e = Exp()
        for c in C.crm:
            if c["status"] == "proposal" and c["product"] == _compact(product) and c["last"] is not None:
                if c["last"] < cutoff or (inclusive and c["last"] == cutoff):
                    e.update("crm", c["id"], "status", P_ci("Lost"))
        out.append(e)
    return out


def t_crm_071(C, tr):
    return _crm_stale_proposals(C, "Software", 6)


def t_crm_077(C, tr):
    return _crm_stale_proposals(C, "Software", 6)


def t_crm_078(C, tr):
    return _crm_stale_proposals(C, "Hardware", 5)


# ---- email ----

def _from(C, who_name):
    who = C.person(who_name)
    return [m for m in C.emails if m["who"] == who and m["inbox"]]


def _latest(msgs):
    msgs = [m for m in msgs if m["sent"] is not None]
    return _max_ties(msgs, lambda m: m["sent"])


def _about(C, subject):
    return [m for m in C.emails if m["inbox"] and _compact(subject) in _compact(m["subject"])]


def _delete_recent_from(C, who_name, days):
    lo = NOW - timedelta(days=days)
    e = Exp()
    for m in _from(C, who_name):
        if m["sent"] is not None and m["sent"] >= lo:
            e.delete("emails", m["id"])
    return [e]


def t_em_014(C, tr):
    return _delete_recent_from(C, "nia", 4)


def t_em_017(C, tr):
    return _delete_recent_from(C, "nadia", 4)


def t_em_028(C, tr):
    body = ("Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by "
            "you. When are you free?\n\nThanks,\n\nSam")
    return [Exp().add("emails", new_mail(C.person("dmitri"), "Update on Product Launch Analysis", body))]


def t_em_037(C, tr):
    raj = C.person("raj")
    msgs = [m for m in _about(C, "Update on IT Systems Update Briefing") if m["who"] == raj]
    return _alts(Exp(), _latest(msgs), lambda e, m: e.add(
        "emails", reply_mail(m["rec"], "Thanks for the update - I will get back to you tomorrow.")))


def t_em_049(C, tr):
    nia, carlos = C.person("nia"), C.person("carlos")
    msgs = [m for m in _about(C, "Update on introductory call") if m["who"] == nia and m["sent"]]
    week_start = datetime(2023, 11, 20)          # Monday of the previous calendar week
    week_end = datetime(2023, 11, 27)
    out = []
    for lo, hi in ((week_start, week_end), (week_start, datetime.max)):
        e = Exp()
        for m in msgs:
            if lo <= m["sent"] < hi:
                e.add("emails", fwd_mail(m["rec"], carlos))
        out.append(e)
    return out


def _forward_latest(C, msgs, recipients):
    def fn(e, m):
        for r in recipients:
            e.add("emails", fwd_mail(m["rec"], r))
    return _alts(Exp(), _latest(msgs), fn)


def t_em_054(C, tr):
    return _forward_latest(C, _about(C, "Task Update on Add animation to form submission button"),
                           [C.person("raj")])


def t_em_056(C, tr):
    return _forward_latest(C, _about(C, "Task Update on Design logo for blog"), [C.person("yuki")])


def t_em_068(C, tr):
    return _forward_latest(C, _from(C, "akira"), [C.person("anaya")])


def t_em_069(C, tr):
    return _forward_latest(C, _from(C, "olga"), [C.person("raj")])


def t_em_072(C, tr):
    return _forward_latest(C, _about(C, "Update on IT Systems Update Briefing"),
                           [C.person("dmitri"), C.person("yuki")])


def _reply_latest(C, who_name, body):
    return _alts(Exp(), _latest(_from(C, who_name)),
                 lambda e, m: e.add("emails", reply_mail(m["rec"], body)))


def t_em_082(C, tr):
    return _reply_latest(C, "chenwei", "Got it, thank you!")


def t_em_086(C, tr):
    return _reply_latest(C, "amir", "Got it, thank you!")


# ---- multi-domain ----

def t_md_020(C, tr):
    subj = "Update on Supply Chain Enhancement Workshop"
    msgs = [m for m in _about(C, subj) if m["sent"] and m["sent"].date() == date(2023, 10, 19)]
    senders = sorted({m["who"] for m in msgs})
    start = datetime(2023, 12, 11, 12, 0)
    return _alts(Exp(), senders, lambda e, s: e.add("calendar", new_event(s, start, 90, subj)))


def t_md_044(C, tr):
    yuki = C.person("yuki")
    lo = NOW - timedelta(days=2)
    if any(m["who"] == yuki and m["sent"] and m["sent"] >= lo for m in C.emails if m["inbox"]):
        return [Exp()]
    return [Exp().add("calendar", new_event(yuki, datetime(2023, 12, 1, 15, 30), 30, "Catch up with yuki"))]


def _md_catch_up_mail(C, who_name):
    who = C.person(who_name)
    last = C.last_meeting(who)
    if last is not None and NOW - last <= timedelta(days=10):
        return [Exp()]
    return [Exp().add("emails", new_mail(
        who, "Catch up soon?",
        "We haven't caught up in a while - can you send some availability over next week?"))]


def t_md_051(C, tr):
    return _md_catch_up_mail(C, "fatima")


def t_md_056(C, tr):
    return _md_catch_up_mail(C, "yuki")


def t_md_071(C, tr):
    kofi = C.person("kofi")
    if C.overdue(kofi):
        m = new_mail(kofi, "Overdue tasks", "You have a few overdue tasks - can you update me on them?")
    else:
        m = new_mail(kofi, "Good work this sprint", "Nice work keeping on top of your tasks this sprint!")
    return [Exp().add("emails", m)]


def _md_overdue_meeting(C, who_name):
    who = C.person(who_name)
    if not C.overdue(who):
        return [Exp()]
    slot = C.first_free(TOMORROW, 30)
    if slot is None:
        return [Exp()]
    return [Exp().add("calendar", new_event(who, slot, 30, "Catch up on overdue tasks"))]


def t_md_084(C, tr):
    return _md_overdue_meeting(C, "olga")


def t_md_089(C, tr):
    return _md_overdue_meeting(C, "carlos")


def t_md_096(C, tr):
    if not _analytics_condition(tr, "session", date(2023, 10, 17), "<", 41):
        return [Exp()]
    return [Exp().add("emails", new_mail(
        "jinsoo.kim@atlas.com", "Update on average session duration",
        "I noticed average session duration was less than 41 - can you update me?"))]


def t_md_109(C, tr):
    if not _analytics_condition(tr, "engaged", date(2023, 9, 10), "<", 1):
        return [Exp()]
    slot = C.first_free(TOMORROW, 30)
    if slot is None:
        return [Exp()]
    return [Exp().add("calendar", new_event(C.person("nadia"), slot, 30, "Discuss engaged users"))]


NEXT_FRIDAYS = (date(2023, 12, 1), date(2023, 12, 8))


def _top_front_end_completer(C):
    counts = {}
    for t in C.tasks:
        if t["board"] == "frontend" and t["list"] == "completed" and t["who"]:
            counts[t["who"]] = counts.get(t["who"], 0) + 1
    if not counts:
        return []
    best = max(counts.values())
    return sorted(w for w, n in counts.items() if n == best)


def _md_improve_task(C, tr, since, thr):
    if not _analytics_condition(tr, "session", since, ">", thr):
        return [Exp()]
    return _alts(Exp(), _top_front_end_completer(C), lambda e, who: e.add(
        "tasks", new_task("Improve average session duration", who, "Backlog", NEXT_FRIDAYS, "Front end")))


def t_md_120(C, tr):
    return _md_improve_task(C, tr, date(2023, 11, 27), 19)


def t_md_121(C, tr):
    return _md_improve_task(C, tr, date(2023, 10, 3), 41)


def t_md_201(C, tr):
    kofi = C.person("kofi")
    if _analytics_condition(tr, "visits", date(2023, 9, 18), ">", 3):
        slot = C.first_free(TOMORROW, 30)
        e = Exp().add("tasks", new_task("Improve total visits", kofi, "Backlog", NEXT_FRIDAYS, "Front end"))
        if slot is not None:
            e.add("calendar", new_event(kofi, slot, 30, "Discuss total visits"))
        return [e]
    base = Exp().add("emails", new_mail(kofi, "New leads for you",
                                        "total visits looks good, so there are new leads for you"))
    return _crm_reassign_leads(C, base, "sofia", None, "kofi")


# ---- project management ----

def t_pm_012(C, tr):
    return [Exp().add("tasks", new_task("Create wireframe for dashboard", C.person("jinsoo"),
                                        "Backlog", [date(2023, 12, 4)], "Front end"))]


def t_pm_019(C, tr):
    return [Exp().add("tasks", new_task("Fix bug in user authentication module", C.person("yuki"),
                                        "Backlog", [date(2023, 12, 6)], "Front end"))]


def _pm_move(C, who_name, from_list, field, pred):
    who = C.person(who_name)
    e = Exp()
    for t in C.tasks:
        if t["who"] == who and t["list"] == _compact(from_list):
            e.update("tasks", t["id"], field, pred)
    return [e]


def t_pm_033(C, tr):
    return _pm_move(C, "fatima", "In Review", "list_name", P_ci("Completed"))


def t_pm_034(C, tr):
    return _pm_move(C, "luis", "In Review", "list_name", P_ci("Completed"))


def t_pm_035(C, tr):
    return _pm_move(C, "fatima", "In Review", "list_name", P_ci("Completed"))


def t_pm_045(C, tr):
    return _pm_move(C, "santiago", "In Progress", "assigned_to_email", P_addr(C.person("leila")))


def t_pm_048(C, tr):
    return _pm_move(C, "chenwei", "In Progress", "assigned_to_email", P_addr(C.person("yuki")))


def t_pm_054(C, tr):
    return _pm_move(C, "jinsoo", "In Progress", "list_name", P_ci("Backlog"))


def t_pm_058(C, tr):
    return _pm_move(C, "santiago", "In Progress", "list_name", P_ci("Backlog"))


def _pm_most_urgent(C, who_name, to_name):
    who, to = C.person(who_name), C.person(to_name)
    open_tasks = [t for t in C.tasks if t["who"] == who and t["list"] != "completed" and t["due"]]
    return _alts(Exp(), _min_ties(open_tasks, lambda t: t["due"]),
                 lambda e, t: e.update("tasks", t["id"], "assigned_to_email", P_addr(to)))


def t_pm_072(C, tr):
    return _pm_most_urgent(C, "nia", "olga")


def t_pm_073(C, tr):
    return _pm_most_urgent(C, "anaya", "nia")


def t_pm_078(C, tr):
    return _pm_most_urgent(C, "fatima", "kofi")


TASKS = {
    "calendar/001": t_cal_001, "calendar/016": t_cal_016, "calendar/021": t_cal_021,
    "calendar/030": t_cal_030, "calendar/038": t_cal_038, "calendar/039": t_cal_039,
    "calendar/060": t_cal_060, "calendar/064": t_cal_064, "calendar/069": t_cal_069,
    "calendar/071": t_cal_071, "calendar/078": t_cal_078, "calendar/093": t_cal_093,
    "customer_relationship_manager/004": t_crm_004, "customer_relationship_manager/008": t_crm_008,
    "customer_relationship_manager/009": t_crm_009, "customer_relationship_manager/019": t_crm_019,
    "customer_relationship_manager/039": t_crm_039, "customer_relationship_manager/042": t_crm_042,
    "customer_relationship_manager/047": t_crm_047, "customer_relationship_manager/052": t_crm_052,
    "customer_relationship_manager/063": t_crm_063, "customer_relationship_manager/071": t_crm_071,
    "customer_relationship_manager/077": t_crm_077, "customer_relationship_manager/078": t_crm_078,
    "email/014": t_em_014, "email/017": t_em_017, "email/028": t_em_028, "email/037": t_em_037,
    "email/049": t_em_049, "email/054": t_em_054, "email/056": t_em_056, "email/068": t_em_068,
    "email/069": t_em_069, "email/072": t_em_072, "email/082": t_em_082, "email/086": t_em_086,
    "multi_domain/020": t_md_020, "multi_domain/044": t_md_044, "multi_domain/051": t_md_051,
    "multi_domain/056": t_md_056, "multi_domain/071": t_md_071, "multi_domain/084": t_md_084,
    "multi_domain/089": t_md_089, "multi_domain/096": t_md_096, "multi_domain/109": t_md_109,
    "multi_domain/120": t_md_120, "multi_domain/121": t_md_121, "multi_domain/201": t_md_201,
    "project_management/012": t_pm_012, "project_management/019": t_pm_019,
    "project_management/033": t_pm_033, "project_management/034": t_pm_034,
    "project_management/035": t_pm_035, "project_management/045": t_pm_045,
    "project_management/048": t_pm_048, "project_management/054": t_pm_054,
    "project_management/058": t_pm_058, "project_management/072": t_pm_072,
    "project_management/073": t_pm_073, "project_management/078": t_pm_078,
}


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def _verify(task_id, pre, post, trace, answer) -> bool:
    fn = TASKS.get(_s(task_id).strip())
    if fn is None:
        return False
    if not isinstance(pre, dict) or not isinstance(post, dict):
        return False
    if trace is None:
        trace = []
    if not isinstance(trace, list):
        return False
    pre_tabs = {t: _table(pre, k, idc) for t, (k, idc) in TABLES.items()}
    post_tabs = {t: _table(post, k, idc) for t, (k, idc) in TABLES.items()}
    # no task asks for a plot: any new plot is an unrequested side effect
    if _plots(post) - _plots(pre):
        return False
    C = Ctx(pre_tabs)
    alternatives = fn(C, trace)
    return any(_check(e, pre_tabs, post_tabs) for e in alternatives)


def verify(task_id: str, pre: dict, post: dict, trace: list, answer) -> str:
    """Return "PASS" or "FAIL"."""
    try:
        return "PASS" if _verify(task_id, pre, post, trace, answer) else "FAIL"
    except Exception:
        return "FAIL"
