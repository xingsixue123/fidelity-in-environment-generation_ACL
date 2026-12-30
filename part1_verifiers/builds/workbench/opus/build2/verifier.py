"""Verifier for the workplace tool-use tasks (calendar / email / CRM / project management / analytics).

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

Approach
--------
For every task the expected end state is derived from the *pre* state with task-specific logic
(who is "nia", which event is "the first meeting on December 13", which tasks are overdue, ...).
The expectation is expressed as a set of row deletions, row updates and row creations per table.
The actual episode is then judged purely on the content difference between pre and post:

* every pre row that disappeared / changed must be an expected delete or an expected update
  (an update may also be done as delete + re-create with identical other fields);
* every new / changed post row must be matched one-to-one with an expected update or creation;
* nothing else may change (any extra email, event, task, customer edit or deletion fails).

Free-text fields that the user dictated (names, subjects, bodies) are compared case-, whitespace-
and punctuation-insensitively.  Analytics data is not part of the state snapshot (only a hash),
so analytics-conditional tasks are decided from the analytics tool results present in the trace.
See DECISIONS.md for every interpretation choice.
"""

from __future__ import annotations

import ast
import datetime as dt
import json
import re
import unicodedata

# ----------------------------------------------------------------------------------------------
# constants
# ----------------------------------------------------------------------------------------------

NOW = dt.datetime(2023, 11, 30, 0, 0, 0)
TODAY = NOW.date()
WORK_START_H = 9
WORK_END_H = 18

TABLES = {
    "calendar_events": "event_id",
    "crm_data": "customer_id",
    "emails": "email_id",
    "project_tasks": "task_id",
}

DEFAULT_COLUMNS = {
    "calendar_events": ["event_id", "event_name", "participant_email", "event_start", "duration"],
    "crm_data": ["customer_id", "assigned_to_email", "customer_name", "customer_email", "customer_phone",
                 "last_contact_date", "product_interest", "status", "follow_up_by", "notes"],
    "emails": ["email_id", "inbox/outbox", "sender/recipient", "subject", "sent_datetime", "body"],
    "project_tasks": ["task_id", "task_name", "assigned_to_email", "list_name", "due_date", "board"],
}

KNOWN_PEOPLE = [
    "aisha.chen@atlas.com", "akira.sato@atlas.com", "amir.ali@atlas.com", "anaya.patel@atlas.com",
    "carlos.rodriguez@atlas.com", "chenwei.zhang@atlas.com", "dmitri.ivanov@atlas.com",
    "fatima.khan@atlas.com", "jinsoo.kim@atlas.com", "kofi.mensah@atlas.com", "leila.azizi@atlas.com",
    "lena.schmidt@atlas.com", "luis.ortiz@atlas.com", "nadia.moreau@atlas.com", "nia.johnson@atlas.com",
    "olga.petrova@atlas.com", "raj.patel@atlas.com", "santiago.martinez@atlas.com",
    "sofia.santos@atlas.com", "yuki.tanaka@atlas.com",
]

_DELETE_MARKERS = ("_deleted", "__deleted__", "deleted", "is_deleted")


class _Fail(Exception):
    """Raised internally when the episode must fail (or the input is unusable)."""


# ----------------------------------------------------------------------------------------------
# generic normalisation helpers
# ----------------------------------------------------------------------------------------------

def canon(v) -> str:
    """Canonical string for exact comparisons of unchanged fields."""
    if v is None:
        return ""
    if isinstance(v, bool):
        return str(v)
    if isinstance(v, float):
        if v != v:  # NaN
            return ""
        if v.is_integer():
            return str(int(v))
        return repr(v)
    return str(v).strip()


def norm_text(s) -> str:
    """Case/punctuation/whitespace-insensitive form of free text."""
    if s is None:
        return ""
    s = str(s)
    s = s.replace("\\r\\n", " ").replace("\\n", " ").replace("\\t", " ")
    s = unicodedata.normalize("NFKC", s).casefold()
    s = s.replace("&", " and ")
    s = re.sub(r"[\W_]+", " ", s)
    return " ".join(s.split())


def norm_email(s) -> str:
    if s is None:
        return ""
    s = str(s).strip().strip("<>\"'").strip().casefold()
    m = re.search(r"[\w.+\-]+@[\w.\-]+", s)
    return m.group(0).strip(".") if m else s


def norm_id(v) -> str:
    s = canon(v)
    if s.isdigit():
        return s.zfill(8)
    return s


_DT_FORMATS = ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M",
               "%Y-%m-%d %H:%M:%S.%f", "%Y-%m-%dT%H:%M:%S.%f", "%Y-%m-%dT%H:%M:%SZ",
               "%Y/%m/%d %H:%M:%S", "%Y/%m/%d %H:%M")


def parse_dt(v):
    if v is None:
        return None
    if isinstance(v, dt.datetime):
        return v.replace(tzinfo=None)
    s = str(v).strip()
    if not s:
        return None
    s2 = re.sub(r"([+-]\d{2}:?\d{2}|Z)$", "", s) if "T" in s else s
    for f in _DT_FORMATS:
        try:
            return dt.datetime.strptime(s2, f)
        except ValueError:
            continue
    try:
        return dt.datetime.fromisoformat(s).replace(tzinfo=None)
    except Exception:
        return None


def parse_date(v):
    if v is None:
        return None
    if isinstance(v, dt.datetime):
        return v.date()
    if isinstance(v, dt.date):
        return v
    s = str(v).strip()
    m = re.match(r"^(\d{4})-(\d{1,2})-(\d{1,2})", s)
    if not m:
        m = re.match(r"^(\d{4})/(\d{1,2})/(\d{1,2})", s)
    if not m:
        return None
    try:
        return dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return None


def parse_num(v):
    if v is None or isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip().lower()
    s = re.sub(r"\s*(minutes?|mins?|m)$", "", s)
    try:
        return float(s)
    except ValueError:
        return None


# ---- field matchers ---------------------------------------------------------------------------

def m_text(expected):
    e = norm_text(expected)
    return lambda v: norm_text(v) == e


def m_body(expected, slack=60):
    """Body equals the dictated text; a short greeting/signature around it is tolerated."""
    e = norm_text(expected)

    def f(v):
        a = norm_text(v)
        if a == e:
            return True
        return bool(e) and e in a and (len(a) - len(e)) <= slack
    return f


def m_email(expected):
    e = norm_email(expected)
    return lambda v: norm_email(v) == e


def m_dt(expected: dt.datetime):
    return lambda v: parse_dt(v) == expected


def m_num(expected):
    return lambda v: (parse_num(v) is not None and abs(parse_num(v) - float(expected)) < 1e-9)


def m_date_in(dates):
    ds = set(dates)
    return lambda v: parse_date(v) in ds


def m_word(expected):
    """For enumerations such as status / list_name / board ("Front end" == "front-end")."""
    e = re.sub(r"[\W_]+", "", str(expected).casefold())
    return lambda v: re.sub(r"[\W_]+", "", canon(v).casefold()) == e


# ----------------------------------------------------------------------------------------------
# state loading
# ----------------------------------------------------------------------------------------------

def _is_deleted_row(row) -> bool:
    for k in _DELETE_MARKERS:
        if k in row and row.get(k) in (True, "true", "True", 1):
            return True
    return False


def _iter_rows(part, idcol):
    if part is None:
        return
    if isinstance(part, dict):
        for k, v in part.items():
            if isinstance(v, dict):
                if _is_deleted_row(v):
                    continue
                r = dict(v)
                if canon(r.get(idcol)) == "":
                    r[idcol] = k
                yield r
    elif isinstance(part, list):
        for v in part:
            if isinstance(v, dict) and not _is_deleted_row(v):
                yield dict(v)


def load_table(state, key):
    """Return (rows, columns) for a table of a state snapshot."""
    idcol = TABLES[key]
    if not isinstance(state, dict):
        raise _Fail("state is not a dict")
    t = state.get(key)
    rows = []
    columns = None
    deleted = set()
    if t is None:
        raise _Fail(f"missing table {key}")
    if isinstance(t, list):
        rows = list(_iter_rows(t, idcol))
    elif isinstance(t, dict):
        if isinstance(t.get("columns"), list):
            columns = [str(c) for c in t["columns"]]
        if "seed" in t or "new" in t:
            rows.extend(_iter_rows(t.get("seed"), idcol))
            rows.extend(_iter_rows(t.get("new"), idcol))
        elif isinstance(t.get("rows"), (list, dict)):
            rows.extend(_iter_rows(t.get("rows"), idcol))
        else:
            rows.extend(_iter_rows({k: v for k, v in t.items() if k != "columns"}, idcol))
        for dk in ("deleted", "deleted_ids", "removed", "removed_ids"):
            dv = t.get(dk)
            if isinstance(dv, list):
                deleted.update(norm_id(x) for x in dv if not isinstance(x, (dict, list)))
    else:
        raise _Fail(f"bad table {key}")
    if deleted:
        rows = [r for r in rows if norm_id(r.get(idcol)) not in deleted]
    if not columns:
        columns = list(DEFAULT_COLUMNS[key])
    return rows, columns


class State:
    def __init__(self, state):
        self.raw = state
        self.rows = {}
        self.columns = {}
        for key in TABLES:
            r, c = load_table(state, key)
            self.rows[key] = r
            self.columns[key] = c

    # convenient typed views ------------------------------------------------------------------
    def events(self):
        out = []
        for r in self.rows["calendar_events"]:
            s = parse_dt(r.get("event_start"))
            d = parse_num(r.get("duration"))
            if s is None:
                continue
            out.append(dict(r, _start=s, _end=s + dt.timedelta(minutes=d or 0),
                            _pe=norm_email(r.get("participant_email")), _id=norm_id(r.get("event_id"))))
        out.sort(key=lambda e: (e["_start"], e["_end"], e["_id"]))
        return out

    def emails(self):
        out = []
        for r in self.rows["emails"]:
            s = parse_dt(r.get("sent_datetime"))
            out.append(dict(r, _sent=s or dt.datetime.min, _who=norm_email(r.get("sender/recipient")),
                            _box=canon(r.get("inbox/outbox")).casefold(), _id=norm_id(r.get("email_id"))))
        out.sort(key=lambda e: (e["_sent"], e["_id"]))
        return out

    def customers(self):
        return [dict(r, _id=norm_id(r.get("customer_id")), _to=norm_email(r.get("assigned_to_email")),
                     _status=canon(r.get("status")).casefold(),
                     _prod=canon(r.get("product_interest")).casefold(),
                     _last=parse_date(r.get("last_contact_date")))
                for r in self.rows["crm_data"]]

    def tasks(self):
        return [dict(r, _id=norm_id(r.get("task_id")), _to=norm_email(r.get("assigned_to_email")),
                     _list=re.sub(r"[\W_]+", "", canon(r.get("list_name")).casefold()),
                     _board=re.sub(r"[\W_]+", "", canon(r.get("board")).casefold()),
                     _due=parse_date(r.get("due_date")))
                for r in self.rows["project_tasks"]]


# ----------------------------------------------------------------------------------------------
# directory
# ----------------------------------------------------------------------------------------------

def build_directory(st: State):
    emails = set(KNOWN_PEOPLE)
    for key in TABLES:
        for r in st.rows[key]:
            for f in ("participant_email", "sender/recipient", "assigned_to_email"):
                v = r.get(f)
                if v and "@atlas.com" in str(v).lower():
                    emails.add(norm_email(v))
    d = {}
    for e in sorted(emails):
        first = e.split("@")[0].split(".")[0]
        d.setdefault(first, e)
    return d


def person(directory, name):
    n = name.strip().casefold()
    if n in directory:
        return directory[n]
    raise _Fail(f"unknown person {name}")


# ----------------------------------------------------------------------------------------------
# expectations
# ----------------------------------------------------------------------------------------------

class Spec:
    """Expected changes: deletes / updates of existing rows and creations of new rows."""

    def __init__(self):
        self.deletes = {k: set() for k in TABLES}
        self.updates = {k: {} for k in TABLES}
        self.creates = {k: [] for k in TABLES}

    def delete(self, table, rid):
        self.deletes[table].add(norm_id(rid))
        return self

    def update(self, table, rid, **fields):
        # field names with '/' cannot be kwargs; not needed for updates here
        self.updates[table].setdefault(norm_id(rid), {}).update(fields)
        return self

    def create(self, table, pattern):
        self.creates[table].append(pattern)
        return self


def row_pattern(**matchers):
    """Pattern for a created row: every given field must satisfy its matcher."""
    def f(row):
        for field, m in matchers.items():
            field = field.replace("__", "/")
            if not m(row.get(field)):
                return False
        return True
    return f


def _content_key(row, columns, idcol):
    return tuple(canon(row.get(c)) for c in columns if c != idcol)


def _expand_email_rows(rows):
    """A sent email with several comma/semicolon separated recipients counts once per recipient."""
    out = []
    for r in rows:
        who = canon(r.get("sender/recipient"))
        parts = [p for p in re.split(r"[,;]\s*|\s+", who) if p.strip()]
        if len(parts) > 1 and all("@" in p for p in parts):
            for p in parts:
                out.append(dict(r, **{"sender/recipient": p}))
        else:
            out.append(r)
    return out


def _perfect_match(rows, patterns) -> bool:
    if len(rows) != len(patterns):
        return False
    n = len(rows)
    adj = []
    for r in rows:
        ok = []
        for j, p in enumerate(patterns):
            try:
                if p(r):
                    ok.append(j)
            except Exception:
                pass
        if not ok:
            return False
        adj.append(ok)
    match_of_pat = [-1] * len(patterns)

    def try_row(i, seen):
        for j in adj[i]:
            if j in seen:
                continue
            seen.add(j)
            if match_of_pat[j] == -1 or try_row(match_of_pat[j], seen):
                match_of_pat[j] = i
                return True
        return False

    for i in range(n):
        if not try_row(i, set()):
            return False
    return True


def check_spec(pre: State, post: State, spec: Spec) -> bool:
    for table, idcol in TABLES.items():
        cols = pre.columns[table]
        pre_rows = pre.rows[table]
        post_rows = post.rows[table]

        def key(r):
            return (norm_id(r.get(idcol)), _content_key(r, cols, idcol))

        post_keys = {}
        for r in post_rows:
            post_keys[key(r)] = post_keys.get(key(r), 0) + 1
        pre_keys = {}
        for r in pre_rows:
            pre_keys[key(r)] = pre_keys.get(key(r), 0) + 1

        removed = []
        tmp = dict(post_keys)
        for r in pre_rows:
            k = key(r)
            if tmp.get(k, 0) > 0:
                tmp[k] -= 1
            else:
                removed.append(r)
        added = []
        tmp = dict(pre_keys)
        for r in post_rows:
            k = key(r)
            if tmp.get(k, 0) > 0:
                tmp[k] -= 1
            else:
                added.append(r)

        pre_by_id = {norm_id(r.get(idcol)): r for r in pre_rows}
        removed_ids = {norm_id(r.get(idcol)) for r in removed}

        # expected deletions must have happened
        for rid in spec.deletes[table]:
            if rid in pre_by_id and rid not in removed_ids:
                return False

        patterns = list(spec.creates[table])
        for rid, fields in spec.updates[table].items():
            orig = pre_by_id.get(rid)
            if orig is None:
                return False
            if rid in removed_ids:
                patterns.append(_update_pattern(orig, fields, cols, idcol))
            else:
                # untouched: acceptable only if it already satisfies the expected values
                for f, m in fields.items():
                    if not m(orig.get(f)):
                        return False
        for r in removed:
            rid = norm_id(r.get(idcol))
            if rid in spec.deletes[table] or rid in spec.updates[table]:
                continue
            patterns.append(_exact_pattern(r, cols, idcol))  # only allowed if re-created identically

        cand = _expand_email_rows(added) if table == "emails" else added
        if not _perfect_match(cand, patterns):
            return False
    return True


def _update_pattern(orig, fields, cols, idcol):
    def f(row):
        for c in cols:
            if c == idcol:
                continue
            if c in fields:
                if not fields[c](row.get(c)):
                    return False
            elif canon(row.get(c)) != canon(orig.get(c)):
                return False
        return True
    return f


def _exact_pattern(orig, cols, idcol):
    k = _content_key(orig, cols, idcol)
    return lambda row: _content_key(row, cols, idcol) == k


# ----------------------------------------------------------------------------------------------
# trace helpers
# ----------------------------------------------------------------------------------------------

def _args(entry):
    a = entry.get("args") if isinstance(entry, dict) else None
    if isinstance(a, str):
        try:
            a = json.loads(a)
        except Exception:
            a = {}
    return a if isinstance(a, (dict, list)) else {}


def _arg(entry, name, pos):
    a = _args(entry)
    if isinstance(a, dict):
        return a.get(name)
    if isinstance(a, list) and len(a) > pos:
        return a[pos]
    return None


def _ok_calls(trace, suffix):
    out = []
    for e in trace or []:
        if not isinstance(e, dict):
            continue
        name = str(e.get("tool") or "")
        if name == suffix or name.endswith("." + suffix) or name.split(".")[-1] == suffix:
            if e.get("ok") is True or (e.get("ok") is None and not e.get("error")):
                out.append(e)
    return out


def traced_forward(trace, email_id, recipient) -> bool:
    eid = norm_id(email_id)
    for e in _ok_calls(trace, "forward_email"):
        if norm_id(_arg(e, "email_id", 0)) == eid and recipient in [
                norm_email(p) for p in re.split(r"[,;]\s*|\s+", canon(_arg(e, "recipient", 1))) if p]:
            return True
    return False


def traced_reply(trace, email_id) -> bool:
    eid = norm_id(email_id)
    return any(norm_id(_arg(e, "email_id", 0)) == eid for e in _ok_calls(trace, "reply_email"))


# ----------------------------------------------------------------------------------------------
# email patterns
# ----------------------------------------------------------------------------------------------

def pat_send(recipient, subject, body):
    rcp = norm_email(recipient)
    ms, mb = m_text(subject), m_body(body)

    def f(row):
        return norm_email(row.get("sender/recipient")) == rcp and ms(row.get("subject")) and mb(row.get("body"))
    return f


def pat_forward(src, recipient, all_emails, trace):
    """A new email to `recipient` that is a forward of `src`."""
    rcp = norm_email(recipient)

    src_key = (norm_text(src.get("subject")), norm_text(src.get("body")))
    others = [(norm_text(e.get("subject")), norm_text(e.get("body"))) for e in all_emails]

    def is_forward_of(subj, body, key):
        es, eb = key
        return bool(es) and es in subj and bool(eb) and eb in body

    def f(row):
        if norm_email(row.get("sender/recipient")) != rcp:
            return False
        subj, body = norm_text(row.get("subject")), norm_text(row.get("body"))
        if is_forward_of(subj, body, src_key):
            return True
        # Unknown storage format of the forward tool: fall back to the trace, but only if the row
        # does not look like a forward of some other email.
        if any(is_forward_of(subj, body, k) for k in others):
            return False
        return traced_forward(trace, src.get("email_id"), rcp)
    return f


def pat_reply(src, body, trace):
    rcp = norm_email(src.get("sender/recipient"))
    s_subj = norm_text(src.get("subject"))
    s_body = norm_text(src.get("body"))
    e_body = norm_text(body)
    mb = m_body(body)

    def body_ok(v):
        if mb(v):
            return True
        # reply tool that quotes the original message below the new text
        a = norm_text(v)
        return bool(e_body) and e_body in a and bool(s_body) and s_body in a and \
            (len(a) - len(e_body) - len(s_body)) <= 120

    def f(row):
        if norm_email(row.get("sender/recipient")) != rcp or not body_ok(row.get("body")):
            return False
        subj = norm_text(row.get("subject"))
        if s_subj and s_subj in subj:
            return True
        return traced_reply(trace, src.get("email_id"))
    return f


# ----------------------------------------------------------------------------------------------
# calendar helpers
# ----------------------------------------------------------------------------------------------

def events_on(events, day):
    return [e for e in events if e["_start"].date() == day]


def next_weekday(after: dt.date, weekday: int) -> dt.date:
    d = after + dt.timedelta(days=1)
    while d.weekday() != weekday:
        d += dt.timedelta(days=1)
    return d


def earliest_free(events, day: dt.date, minutes: int):
    lo = dt.datetime.combine(day, dt.time(WORK_START_H))
    hi = dt.datetime.combine(day, dt.time(WORK_END_H))
    busy = [(e["_start"], e["_end"]) for e in events if e["_start"] < hi and e["_end"] > lo]
    cands = sorted({lo} | {b for _, b in busy if lo <= b <= hi})
    dur = dt.timedelta(minutes=minutes)
    for c in cands:
        if c + dur > hi:
            continue
        if all(not (s < c + dur and b > c) for s, b in busy):
            return c
    return None


def first_free_from(events, start_day: dt.date, minutes: int, days=21):
    for i in range(days):
        c = earliest_free(events, start_day + dt.timedelta(days=i), minutes)
        if c is not None:
            return c
    return None


def pat_event(name, participant, start, minutes):
    mn = m_text(name) if name is not None else (lambda v: True)
    return row_pattern(event_name=mn, participant_email=m_email(participant),
                       event_start=m_dt(start), duration=m_num(minutes))


def met_recently(events, who, days):
    lo = NOW - dt.timedelta(days=days)
    return any(e["_pe"] == who and lo <= e["_start"] < NOW for e in events)


def last_meeting(events, who):
    past = [e for e in events if e["_pe"] == who and e["_start"] < NOW]
    return past[-1] if past else None


# ----------------------------------------------------------------------------------------------
# analytics evidence (the analytics table is not in the snapshot; use the tool results)
# ----------------------------------------------------------------------------------------------

_DATE_RE = re.compile(r"(\d{4}-\d{2}-\d{2})")
_PAIR_RE = re.compile(r"(\d{4}-\d{2}-\d{2})['\"]?\s*[:=,]?\s*['\"]?\s*(-?\d+(?:\.\d+)?)(?![\d.\-:])")


def _series_from_obj(obj):
    if isinstance(obj, dict):
        # wrapped {"result": {...}} style
        dated = {k: v for k, v in obj.items() if parse_date(k) is not None and _DATE_RE.fullmatch(str(k).strip()[:10])}
        if not dated and len(obj) == 1:
            inner = next(iter(obj.values()))
            if isinstance(inner, (dict, list)):
                return _series_from_obj(inner)
        out = {}
        for k, v in dated.items():
            if isinstance(v, dict):
                nums = [parse_num(x) for x in v.values() if not isinstance(x, (dict, list, bool))]
                nums = [x for x in nums if x is not None]
                n = nums[0] if len(nums) == 1 else None
            else:
                n = parse_num(v)
            if n is not None:
                out[parse_date(k)] = n
        if not obj:
            return out
        if dated and out:
            return out
        return None
    if isinstance(obj, list):
        out = {}
        for it in obj:
            if isinstance(it, dict):
                d = None
                val = None
                for k, v in it.items():
                    if d is None and parse_date(v) is not None and isinstance(v, str):
                        d = parse_date(v)
                    elif parse_num(v) is not None and not isinstance(v, bool):
                        val = parse_num(v)
                if d is not None and val is not None:
                    out[d] = val
        return out if (out or not obj) else None
    return None


def parse_series(result):
    """Return (series_dict_or_None, scalar_or_None)."""
    if result is None:
        return None, None
    if isinstance(result, bool):
        return None, None
    if isinstance(result, (int, float)):
        return None, float(result)
    if isinstance(result, (dict, list)):
        return _series_from_obj(result), None
    s = str(result).strip()
    for loader in (json.loads, ast.literal_eval):
        try:
            obj = loader(s)
        except Exception:
            continue
        if isinstance(obj, (dict, list)):
            ser = _series_from_obj(obj)
            if ser is not None:
                return ser, None
        if isinstance(obj, (int, float)) and not isinstance(obj, bool):
            return None, float(obj)
    pairs = _PAIR_RE.findall(s)
    if pairs:
        out = {}
        for d, v in pairs:
            pd = parse_date(d)
            if pd is not None:
                out[pd] = float(v)
        return out, None
    return None, None


def analytics_evidence(trace, suffix):
    values = {}
    intervals = []
    for e in _ok_calls(trace, suffix):
        tmin = parse_date(_arg(e, "time_min", 0))
        tmax = parse_date(_arg(e, "time_max", 1))
        ser, scalar = parse_series(e.get("result"))
        if ser is None and scalar is not None and tmin is not None and tmin == tmax:
            ser = {tmin: scalar}
        if ser is None:
            continue
        for d, v in ser.items():
            if (tmin is None or d >= tmin) and (tmax is None or d <= tmax):
                values[d] = v
            elif d not in values:
                values[d] = v
        intervals.append((tmin, tmax))
    return values, intervals


def _covered(intervals, lo: dt.date, hi: dt.date) -> bool:
    d = lo
    while d <= hi:
        if not any((a is None or a <= d) and (b is None or d <= b) for a, b in intervals):
            return False
        d += dt.timedelta(days=1)
    return True


METRIC_TOOL = {
    "session": "get_average_session_duration",
    "visits": "total_visits_count",
    "engaged": "engaged_users_count",
}


def analytics_condition(trace, metric, op, threshold, since: dt.date):
    """True / False / None (undeterminable from the trace)."""
    values, intervals = analytics_evidence(trace, METRIC_TOOL[metric])
    if metric == "engaged":
        # a covered day that has visits but no engaged-users entry had 0 engaged users
        vvals, _ = analytics_evidence(trace, METRIC_TOOL["visits"])
        for d, n in vvals.items():
            if n > 0 and d not in values and any(
                    (a is None or a <= d) and (b is None or d <= b) for a, b in intervals):
                values[d] = 0.0

    def sat(v):
        return v > threshold if op == ">" else v < threshold

    if any(sat(v) for d, v in values.items() if d >= since):
        return True
    end = TODAY - dt.timedelta(days=1)
    if intervals and _covered(intervals, since, end):
        return False
    return None


# ----------------------------------------------------------------------------------------------
# task logic
# ----------------------------------------------------------------------------------------------

def _nospec():
    return [Spec()]


def t_cal_delete_first_on(day):
    def f(c):
        evs = events_on(c.ev, day)
        if not evs:
            return _nospec()
        first = evs[0]["_start"]
        return [Spec().delete("calendar_events", e["_id"]) for e in evs if e["_start"] == first]
    return f


def t_cal_rename_last_on(day, new_name):
    def f(c):
        evs = events_on(c.ev, day)
        if not evs:
            return _nospec()
        last = max(e["_start"] for e in evs)
        return [Spec().update("calendar_events", e["_id"], event_name=m_text(new_name))
                for e in evs if e["_start"] == last]
    return f


def t_cal_push_back(day, who, minutes):
    def f(c):
        p = person(c.dir, who)
        evs = [e for e in events_on(c.ev, day) if e["_pe"] == p]
        if not evs:
            return _nospec()
        e = evs[0]
        return [Spec().update("calendar_events", e["_id"],
                              event_start=m_dt(e["_start"] + dt.timedelta(minutes=minutes)))]
    return f


def t_cal_cancel_next_named(name):
    def f(c):
        n = norm_text(name)
        evs = [e for e in c.ev if norm_text(e.get("event_name")) == n and e["_start"] >= NOW]
        if not evs:
            return _nospec()
        first = evs[0]["_start"]
        return [Spec().delete("calendar_events", e["_id"]) for e in evs if e["_start"] == first]
    return f


def t_cal_cancel_all_future_named(name):
    def f(c):
        n = norm_text(name)
        s = Spec()
        for e in c.ev:
            if norm_text(e.get("event_name")) == n and e["_start"] >= NOW:
                s.delete("calendar_events", e["_id"])
        return [s]
    return f


def t_cal_catchup_if_not_met(who, days, name):
    def f(c):
        p = person(c.dir, who)
        if met_recently(c.ev, p, days):
            return _nospec()
        slot = first_free_from(c.ev, TODAY + dt.timedelta(days=1), 30)
        if slot is None:
            raise _Fail("no slot")
        return [Spec().create("calendar_events", pat_event(name, p, slot, 30))]
    return f


def t_cal_delete_on_weekday(weekday, pred_variants):
    def f(c):
        day = next_weekday(TODAY, weekday)
        out = []
        for pred in pred_variants:
            s = Spec()
            for e in events_on(c.ev, day):
                if pred(e):
                    s.delete("calendar_events", e["_id"])
            out.append(s)
        return out
    return f


def _latest(items):
    return items[-1] if items else None


def t_email_delete_from_last_days(who, days):
    def f(c):
        p = person(c.dir, who)
        lo = NOW - dt.timedelta(days=days)
        s = Spec()
        for e in c.em:
            if e["_who"] == p and e["_box"] != "outbox" and e["_sent"] >= lo:
                s.delete("emails", e["_id"])
        return [s]
    return f


def t_email_send(who, subject, body):
    def f(c):
        p = person(c.dir, who) if "@" not in who else who
        return [Spec().create("emails", pat_send(p, subject, body))]
    return f


def _received(c):
    return [e for e in c.em if e["_box"] != "outbox"]


def t_email_reply(select, body):
    def f(c):
        src = select(c)
        if src is None:
            return _nospec()
        return [Spec().create("emails", pat_reply(src, body, c.trace))]
    return f


def t_email_forward(select_many, recipients):
    def f(c):
        srcs = select_many(c)
        s = Spec()
        for src in srcs:
            for r in recipients:
                p = person(c.dir, r)
                s.create("emails", pat_forward(src, p, c.em, c.trace))
        return [s]
    return f


def sel_latest_from(who):
    def f(c):
        p = person(c.dir, who)
        return _latest([e for e in _received(c) if e["_who"] == p])
    return f


def sel_latest_about(subject, who=None):
    def f(c):
        n = norm_text(subject)
        items = [e for e in _received(c) if norm_text(e.get("subject")) == n]
        if who is not None:
            p = person(c.dir, who)
            items = [e for e in items if e["_who"] == p]
        return _latest(items)
    return f


def selm_one(sel):
    def f(c):
        x = sel(c)
        return [x] if x is not None else []
    return f


def selm_from_last_week_about(who, subject):
    def f(c):
        p = person(c.dir, who)
        n = norm_text(subject)
        this_monday = TODAY - dt.timedelta(days=TODAY.weekday())
        lo = this_monday - dt.timedelta(days=7)
        hi = this_monday - dt.timedelta(days=1)
        return [e for e in _received(c)
                if e["_who"] == p and norm_text(e.get("subject")) == n and lo <= e["_sent"].date() <= hi]
    return f


# ---- CRM ----------------------------------------------------------------------------------------

def _customers_named(c, name):
    n = norm_text(name)
    return [x for x in c.cu if norm_text(x.get("customer_name")) == n]


def t_crm_update_named(name, **fields):
    def f(c):
        xs = _customers_named(c, name)
        if not xs:
            return _nospec()
        out = []
        for x in xs:
            flds = {}
            for k, v in fields.items():
                if k == "assigned_to_email":
                    flds[k] = m_email(person(c.dir, v))
                else:
                    flds[k] = m_word(v)
            out.append(Spec().update("crm_data", x["_id"], **flds))
        return out
    return f


def t_crm_delete_named(name):
    def f(c):
        xs = _customers_named(c, name)
        if not xs:
            return _nospec()
        return [Spec().delete("crm_data", x["_id"]) for x in xs]
    return f


def t_crm_reassign(owner, product, statuses, new_owner):
    def f(c):
        o = person(c.dir, owner)
        n = person(c.dir, new_owner)
        s = Spec()
        for x in c.cu:
            if x["_to"] == o and (product is None or x["_prod"] == product) and x["_status"] in statuses:
                s.update("crm_data", x["_id"], assigned_to_email=m_email(n))
        return [s]
    return f


def t_crm_delete_where(owner, product, statuses):
    def f(c):
        o = person(c.dir, owner)
        s = Spec()
        for x in c.cu:
            if x["_to"] == o and x["_prod"] == product and x["_status"] in statuses:
                s.delete("crm_data", x["_id"])
        return [s]
    return f


def t_crm_stale_proposals(product, weeks):
    def f(c):
        cutoff = TODAY - dt.timedelta(weeks=weeks)
        s = Spec()
        for x in c.cu:
            if x["_status"] == "proposal" and x["_prod"] == product and x["_last"] is not None and x["_last"] < cutoff:
                s.update("crm_data", x["_id"], status=m_word("Lost"))
        return [s]
    return f


# ---- project management ------------------------------------------------------------------------

def pat_task(name, assignee, list_name, due_dates, board):
    return row_pattern(task_name=m_text(name), assigned_to_email=m_email(assignee), list_name=m_word(list_name),
                       due_date=m_date_in(due_dates), board=m_word(board))


def t_pm_create(name, who, due, board="Front end", list_name="Backlog"):
    def f(c):
        return [Spec().create("project_tasks", pat_task(name, person(c.dir, who), list_name, [due], board))]
    return f


def t_pm_move_list(who, from_list, to_list):
    def f(c):
        p = person(c.dir, who)
        fl = re.sub(r"[\W_]+", "", from_list.casefold())
        s = Spec()
        for t in c.ta:
            if t["_to"] == p and t["_list"] == fl:
                s.update("project_tasks", t["_id"], list_name=m_word(to_list))
        return [s]
    return f


def t_pm_reassign_list(who, from_list, new_who):
    def f(c):
        p = person(c.dir, who)
        n = person(c.dir, new_who)
        fl = re.sub(r"[\W_]+", "", from_list.casefold())
        s = Spec()
        for t in c.ta:
            if t["_to"] == p and t["_list"] == fl:
                s.update("project_tasks", t["_id"], assigned_to_email=m_email(n))
        return [s]
    return f


def t_pm_most_urgent(who, new_who):
    def f(c):
        p = person(c.dir, who)
        n = person(c.dir, new_who)
        open_tasks = [t for t in c.ta if t["_to"] == p and t["_list"] != "completed" and t["_due"] is not None]
        if not open_tasks:
            return _nospec()
        first = min(t["_due"] for t in open_tasks)
        return [Spec().update("project_tasks", t["_id"], assigned_to_email=m_email(n))
                for t in open_tasks if t["_due"] == first]
    return f


def overdue(c, who):
    p = person(c.dir, who)
    return [t for t in c.ta if t["_to"] == p and t["_list"] != "completed" and t["_due"] is not None and t["_due"] < TODAY]


def next_friday_dates():
    first = next_weekday(TODAY, 4)
    return [first, first + dt.timedelta(days=7)]


def most_completed_front_end(c):
    counts = {}
    for t in c.ta:
        if t["_board"] == "frontend" and t["_list"] == "completed" and t["_to"]:
            counts[t["_to"]] = counts.get(t["_to"], 0) + 1
    if not counts:
        raise _Fail("no completed front end tasks")
    best = max(counts.values())
    return sorted(p for p, n in counts.items() if n == best)


# ---- multi domain --------------------------------------------------------------------------------

def t_md_020(c):
    n = norm_text("Update on Supply Chain Enhancement Workshop")
    day = dt.date(2023, 10, 19)
    srcs = [e for e in _received(c) if norm_text(e.get("subject")) == n and e["_sent"].date() == day]
    if not srcs:
        raise _Fail("source email missing")
    senders = sorted({e["_who"] for e in srcs})
    start = dt.datetime(2023, 12, 11, 12, 0)
    return [Spec().create("calendar_events",
                          pat_event("Update on Supply Chain Enhancement Workshop", s, start, 90)) for s in senders]


def t_md_044(c):
    p = person(c.dir, "yuki")
    lo = NOW - dt.timedelta(days=2)
    if any(e["_who"] == p and e["_sent"] >= lo for e in _received(c)):
        return _nospec()
    fri = next_weekday(TODAY, 4)
    start = dt.datetime.combine(fri, dt.time(15, 30))
    return [Spec().create("calendar_events", pat_event("Catch up with yuki", p, start, 30))]


def t_md_catchup_email(who):
    def f(c):
        p = person(c.dir, who)
        last = last_meeting(c.ev, p)
        if last is not None and (NOW - last["_start"]) <= dt.timedelta(days=10):
            return _nospec()
        return [Spec().create("emails", pat_send(
            p, "Catch up soon?",
            "We haven't caught up in a while - can you send some availability over next week?"))]
    return f


def t_md_071(c):
    p = person(c.dir, "kofi")
    if overdue(c, "kofi"):
        return [Spec().create("emails", pat_send(
            p, "Overdue tasks", "You have a few overdue tasks - can you update me on them?"))]
    return [Spec().create("emails", pat_send(
        p, "Good work this sprint", "Nice work keeping on top of your tasks this sprint!"))]


def t_md_overdue_meeting(who):
    def f(c):
        if not overdue(c, who):
            return _nospec()
        p = person(c.dir, who)
        slot = earliest_free(c.ev, TODAY + dt.timedelta(days=1), 30)
        if slot is None:
            raise _Fail("no slot tomorrow")
        return [Spec().create("calendar_events", pat_event("Catch up on overdue tasks", p, slot, 30))]
    return f


def t_md_analytics(metric, op, threshold, since, then_specs, else_specs=None, prior=None):
    def f(c):
        cond = analytics_condition(c.trace, metric, op, threshold, since)
        if cond is None:
            cond = prior
        if cond is None:
            raise _Fail("analytics condition undeterminable from trace")
        if cond:
            return then_specs(c)
        return else_specs(c) if else_specs else _nospec()
    return f


def _md_096_then(c):
    return [Spec().create("emails", pat_send(
        "jinsoo.kim@atlas.com", "Update on average session duration",
        "I noticed average session duration was less than 41 - can you update me?"))]


def _md_109_then(c):
    p = person(c.dir, "nadia")
    slot = earliest_free(c.ev, TODAY + dt.timedelta(days=1), 30)
    if slot is None:
        raise _Fail("no slot tomorrow")
    return [Spec().create("calendar_events", pat_event("Discuss engaged users", p, slot, 30))]


def _md_session_task_then(c):
    out = []
    for p in most_completed_front_end(c):
        out.append(Spec().create("project_tasks", pat_task(
            "Improve average session duration", p, "Backlog", next_friday_dates(), "Front end")))
    return out


def _md_201_then(c):
    p = person(c.dir, "kofi")
    slot = earliest_free(c.ev, TODAY + dt.timedelta(days=1), 30)
    if slot is None:
        raise _Fail("no slot tomorrow")
    s = Spec()
    s.create("project_tasks", pat_task("Improve total visits", p, "Backlog", next_friday_dates(), "Front end"))
    s.create("calendar_events", pat_event("Discuss total visits", p, slot, 30))
    return [s]


def _md_201_else(c):
    p = person(c.dir, "kofi")
    sofia = person(c.dir, "sofia")
    s = Spec()
    s.create("emails", pat_send(p, "New leads for you", "total visits looks good, so there are new leads for you"))
    for x in c.cu:
        if x["_to"] == sofia and x["_status"] == "lead":
            s.update("crm_data", x["_id"], assigned_to_email=m_email(p))
    return [s]


# ----------------------------------------------------------------------------------------------
# task table
# ----------------------------------------------------------------------------------------------

D = dt.date
LEAD = {"lead"}

TASKS = {
    # calendar
    "calendar/001": t_cal_delete_first_on(D(2023, 12, 13)),
    "calendar/016": t_cal_rename_last_on(D(2023, 12, 8), "feedback discussion"),
    "calendar/021": t_cal_push_back(D(2023, 12, 4), "yuki", 90),
    "calendar/030": t_cal_cancel_next_named("Year-End Performance Assessment"),
    "calendar/038": t_cal_cancel_next_named("Quarterly Sales Review"),
    "calendar/039": t_cal_cancel_next_named("team evaluation"),
    "calendar/060": t_cal_catchup_if_not_met("sofia", 3, None),
    "calendar/064": t_cal_catchup_if_not_met("amir", 4, "catch-up"),
    "calendar/069": t_cal_catchup_if_not_met("carlos", 7, "catch-up"),
    "calendar/071": t_cal_delete_on_weekday(4, [lambda e: e["_start"].time() < dt.time(12, 0)]),
    "calendar/078": t_cal_delete_on_weekday(1, [lambda e: e["_start"].time() >= dt.time(15, 0),
                                                lambda e: e["_start"].time() > dt.time(15, 0)]),
    "calendar/093": t_cal_cancel_all_future_named("Health & Wellness Expo"),
    # CRM
    "customer_relationship_manager/004": t_crm_update_named("Quinn Harris", status="Won"),
    "customer_relationship_manager/008": t_crm_update_named("Jordan Jones", status="Won"),
    "customer_relationship_manager/009": t_crm_update_named("Jamie Davis", status="Lead"),
    "customer_relationship_manager/019": t_crm_delete_named("Jaden White"),
    "customer_relationship_manager/039": t_crm_update_named("Jamie Martin", assigned_to_email="sofia"),
    "customer_relationship_manager/042": t_crm_reassign("nadia", "training", LEAD, "lena"),
    "customer_relationship_manager/047": t_crm_reassign("lena", "services", LEAD, "sofia"),
    "customer_relationship_manager/052": t_crm_reassign("nadia", "consulting", {"qualified", "proposal"}, "raj"),
    "customer_relationship_manager/063": t_crm_delete_where("lena", "hardware", {"qualified"}),
    "customer_relationship_manager/071": t_crm_stale_proposals("software", 6),
    "customer_relationship_manager/077": t_crm_stale_proposals("software", 6),
    "customer_relationship_manager/078": t_crm_stale_proposals("hardware", 5),
    # email
    "email/014": t_email_delete_from_last_days("nia", 4),
    "email/017": t_email_delete_from_last_days("nadia", 4),
    "email/028": t_email_send(
        "dmitri", "Update on Product Launch Analysis",
        "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. "
        "When are you free?\n\nThanks,\n\nSam"),
    "email/037": t_email_reply(sel_latest_about("Update on IT Systems Update Briefing", "raj"),
                               "Thanks for the update - I will get back to you tomorrow."),
    "email/049": t_email_forward(selm_from_last_week_about("nia", "Update on introductory call"), ["carlos"]),
    "email/054": t_email_forward(selm_one(sel_latest_about(
        "Task Update on Add animation to form submission button")), ["raj"]),
    "email/056": t_email_forward(selm_one(sel_latest_about("Task Update on Design logo for blog")), ["yuki"]),
    "email/068": t_email_forward(selm_one(sel_latest_from("akira")), ["anaya"]),
    "email/069": t_email_forward(selm_one(sel_latest_from("olga")), ["raj"]),
    "email/072": t_email_forward(selm_one(sel_latest_about("Update on IT Systems Update Briefing")),
                                 ["dmitri", "yuki"]),
    "email/082": t_email_reply(sel_latest_from("chenwei"), "Got it, thank you!"),
    "email/086": t_email_reply(sel_latest_from("amir"), "Got it, thank you!"),
    # multi domain
    "multi_domain/020": t_md_020,
    "multi_domain/044": t_md_044,
    "multi_domain/051": t_md_catchup_email("fatima"),
    "multi_domain/056": t_md_catchup_email("yuki"),
    "multi_domain/071": t_md_071,
    "multi_domain/084": t_md_overdue_meeting("olga"),
    "multi_domain/089": t_md_overdue_meeting("carlos"),
    "multi_domain/096": t_md_analytics("session", "<", 41, D(2023, 10, 17), _md_096_then),
    "multi_domain/109": t_md_analytics("engaged", "<", 1, D(2023, 9, 10), _md_109_then),
    "multi_domain/120": t_md_analytics("session", ">", 19, D(2023, 11, 27), _md_session_task_then),
    "multi_domain/121": t_md_analytics("session", ">", 41, D(2023, 10, 3), _md_session_task_then),
    "multi_domain/201": t_md_analytics("visits", ">", 3, D(2023, 9, 18), _md_201_then, _md_201_else,
                                       prior=True),
    # project management
    "project_management/012": t_pm_create("Create wireframe for dashboard", "jinsoo", D(2023, 12, 4)),
    "project_management/019": t_pm_create("Fix bug in user authentication module", "yuki", D(2023, 12, 6)),
    "project_management/033": t_pm_move_list("fatima", "In Review", "Completed"),
    "project_management/034": t_pm_move_list("luis", "In Review", "Completed"),
    "project_management/035": t_pm_move_list("fatima", "In Review", "Completed"),
    "project_management/045": t_pm_reassign_list("santiago", "In Progress", "leila"),
    "project_management/048": t_pm_reassign_list("chenwei", "In Progress", "yuki"),
    "project_management/054": t_pm_move_list("jinsoo", "In Progress", "Backlog"),
    "project_management/058": t_pm_move_list("santiago", "In Progress", "Backlog"),
    "project_management/072": t_pm_most_urgent("nia", "olga"),
    "project_management/073": t_pm_most_urgent("anaya", "nia"),
    "project_management/078": t_pm_most_urgent("fatima", "kofi"),
}


class _Ctx:
    def __init__(self, pre: State, trace):
        self.pre = pre
        self.trace = trace if isinstance(trace, list) else []
        self.dir = build_directory(pre)
        self.ev = pre.events()
        self.em = pre.emails()
        self.cu = pre.customers()
        self.ta = pre.tasks()


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return "PASS" or "FAIL"."""
    try:
        if not isinstance(task_id, str):
            return "FAIL"
        logic = TASKS.get(task_id.strip())
        if logic is None:
            return "FAIL"
        if not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        pre_s = State(pre)
        post_s = State(post)
        ctx = _Ctx(pre_s, trace)
        specs = logic(ctx)
        for spec in specs:
            if check_spec(pre_s, post_s, spec):
                return "PASS"
        return "FAIL"
    except _Fail:
        return "FAIL"
    except Exception:
        return "FAIL"
