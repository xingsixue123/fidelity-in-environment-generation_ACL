"""Verifier for the workplace tool-use environment (60 user-request tasks).

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

Approach: every task is judged on the end state of the four mutable workplace
databases (calendar, CRM, email, project management).  For each task the
expected outcome is computed from the *pre* state (who/what the request refers
to), then the diff pre -> post is required to be exactly that outcome: the
requested deletions, the requested field changes, the requested new rows, and
nothing else.  Comparisons are tolerant of formatting (case of e-mail
addresses / enum values, whitespace, punctuation in names, datetime formats,
"30" vs "30.0" durations).  The final text answer is not graded (pass_means is
about the database end state).  See DECISIONS.md for every interpretation.
"""

import datetime as _dt
import html as _html
import json as _json
import re as _re
import unicodedata as _ud

# ---------------------------------------------------------------------------
# constants taken from the task statements (all tasks share the same clock)
# ---------------------------------------------------------------------------
NOW = _dt.datetime(2023, 11, 30, 0, 0, 0)
TODAY = NOW.date()
TOMORROW = TODAY + _dt.timedelta(days=1)          # Friday 2023-12-01
NEXT_FRIDAY = _dt.date(2023, 12, 8)               # Friday of next week
WORK_START = _dt.time(9, 0)
WORK_END = _dt.time(18, 0)

KNOWN_ANALYTICS_SHA = "05d12c4a7d15a015d4e8e2b1d86231e09669324cb2998bc312dc7233979826eb"

TABLES = {
    "calendar": ("calendar_events", "event_id",
                 ["event_id", "event_name", "participant_email", "event_start", "duration"]),
    "crm": ("crm_data", "customer_id",
            ["customer_id", "assigned_to_email", "customer_name", "customer_email",
             "customer_phone", "last_contact_date", "product_interest", "status",
             "follow_up_by", "notes"]),
    "email": ("emails", "email_id",
              ["email_id", "inbox/outbox", "sender/recipient", "subject", "sent_datetime", "body"]),
    "pm": ("project_tasks", "task_id",
           ["task_id", "task_name", "assigned_to_email", "list_name", "due_date", "board"]),
}

FALLBACK_DIRECTORY = {
    n.split(".")[0]: n for n in [
        "aisha.chen@atlas.com", "akira.sato@atlas.com", "amir.ali@atlas.com",
        "anaya.patel@atlas.com", "carlos.rodriguez@atlas.com", "chenwei.zhang@atlas.com",
        "dmitri.ivanov@atlas.com", "fatima.khan@atlas.com", "jinsoo.kim@atlas.com",
        "kofi.mensah@atlas.com", "leila.azizi@atlas.com", "lena.schmidt@atlas.com",
        "luis.ortiz@atlas.com", "nadia.moreau@atlas.com", "nia.johnson@atlas.com",
        "olga.petrova@atlas.com", "raj.patel@atlas.com", "santiago.martinez@atlas.com",
        "sofia.santos@atlas.com", "yuki.tanaka@atlas.com"]
}


class _Fail(Exception):
    pass


# ---------------------------------------------------------------------------
# value helpers
# ---------------------------------------------------------------------------
def _s(v):
    if v is None:
        return ""
    if isinstance(v, float) and v != v:  # NaN
        return ""
    return str(v)


def _is_blank(v):
    return _s(v).strip() in ("", "nan", "NaN", "None", "null", "NaT")


def _clean_text(v):
    s = _s(v).replace("\\r", " ").replace("\\n", "\n").replace("\\t", " ")
    s = _html.unescape(s)
    s = _ud.normalize("NFKC", s)
    return s


def toks(v):
    """Case/punctuation-insensitive token list."""
    s = _clean_text(v).casefold().replace("&", " and ")
    return _re.findall(r"[a-z0-9]+", s)


def _contains_seq(hay, needle):
    if not needle:
        return True
    h = " " + " ".join(hay) + " "
    n = " " + " ".join(needle) + " "
    return n in h


def _remove_seq(hay, needle):
    """Remove the first contiguous occurrence of needle from hay (token lists)."""
    if not needle:
        return list(hay)
    n = len(needle)
    for i in range(len(hay) - n + 1):
        if hay[i:i + n] == needle:
            return hay[:i] + hay[i + n:]
    return list(hay)


_ADDR_RE = _re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)+")


def addrs(v):
    return {a.lower().strip(".") for a in _ADDR_RE.findall(_s(v))}


_DT_RE = _re.compile(r"(\d{4})-(\d{1,2})-(\d{1,2})(?:[ T]+(\d{1,2}):(\d{2})(?::(\d{2}))?)?")


def parse_dt(v):
    if isinstance(v, _dt.datetime):
        return v.replace(tzinfo=None, microsecond=0)
    m = _DT_RE.search(_s(v))
    if not m:
        return None
    try:
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
        hh = int(m.group(4)) if m.group(4) else 0
        mi = int(m.group(5)) if m.group(5) else 0
        ss = int(m.group(6)) if m.group(6) else 0
        return _dt.datetime(y, mo, d, hh, mi, ss)
    except (ValueError, TypeError):
        return None


def parse_date(v):
    d = parse_dt(v)
    return d.date() if d else None


def parse_num(v):
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    m = _re.search(r"-?\d+(?:\.\d+)?", _s(v))
    if not m:
        return None
    try:
        return float(m.group(0))
    except ValueError:
        return None


def _alnum(v):
    return "".join(toks(v))


DT_COLS = {"event_start", "sent_datetime"}
DATE_COLS = {"due_date", "last_contact_date", "follow_up_by"}
NUM_COLS = {"duration"}
CI_COLS = {"participant_email", "assigned_to_email", "customer_email", "sender/recipient",
           "status", "product_interest", "list_name", "board", "inbox/outbox"}


def norm_cell(col, v):
    if _is_blank(v):
        return ""
    if col in DT_COLS:
        d = parse_dt(v)
        if d:
            return d.isoformat()
    if col in DATE_COLS:
        d = parse_date(v)
        if d:
            return d.isoformat()
    if col in NUM_COLS:
        n = parse_num(v)
        if n is not None:
            return repr(n)
    s = " ".join(_clean_text(v).split())
    if col in CI_COLS:
        s = s.casefold()
    return s


# ---------------------------------------------------------------------------
# state handling
# ---------------------------------------------------------------------------
def _table_rows(tbl, idcol):
    """Return {key: row} for a table in any of the plausible serialisations."""
    rows = {}
    if isinstance(tbl, dict) and ("seed" in tbl or "new" in tbl):
        seed = tbl.get("seed")
        if isinstance(seed, dict):
            for k, v in seed.items():
                if v is None:
                    continue  # tombstone
                if not isinstance(v, dict):
                    raise _Fail("bad seed row")
                if not v.get("_deleted") and v.get("deleted") is not True:
                    rows[str(k)] = v
        elif isinstance(seed, list):
            for i, r in enumerate(seed):
                if isinstance(r, dict):
                    rows[str(r.get(idcol, "seed#%d" % i))] = r
        elif seed is not None:
            raise _Fail("bad seed")
        # optional explicit deletion / update overlays
        for dk in ("deleted", "deleted_ids", "removed", "removed_ids"):
            dl = tbl.get(dk)
            if isinstance(dl, (list, set, tuple)):
                for x in dl:
                    rows.pop(str(x.get(idcol) if isinstance(x, dict) else x), None)
            elif isinstance(dl, dict):
                for x in dl:
                    rows.pop(str(x), None)
        for uk in ("updated", "updates", "modified", "changed"):
            ul = tbl.get(uk)
            if isinstance(ul, dict):
                for k, v in ul.items():
                    if str(k) in rows and isinstance(v, dict):
                        r = dict(rows[str(k)])
                        r.update(v)
                        rows[str(k)] = r
        new = tbl.get("new")
        if isinstance(new, dict):
            new = list(new.values())
        if isinstance(new, list):
            for i, r in enumerate(new):
                if not isinstance(r, dict):
                    raise _Fail("bad new row")
                if not r.get("_deleted"):
                    rows["new#%s#%d" % (_s(r.get(idcol)), i)] = r
        elif new is not None:
            raise _Fail("bad new")
        return rows
    if isinstance(tbl, dict):
        if "rows" in tbl and isinstance(tbl["rows"], list):
            tbl = tbl["rows"]
        else:
            for k, v in tbl.items():
                if isinstance(v, dict):
                    rows[str(k)] = v
            return rows
    if isinstance(tbl, list):
        for i, r in enumerate(tbl):
            if isinstance(r, dict):
                rows[str(r.get(idcol, "row#%d" % i))] = r
        return rows
    raise _Fail("unparseable table")


def load_tables(state):
    if not isinstance(state, dict):
        raise _Fail("state not a dict")
    out = {}
    for t, (key, idcol, _cols) in TABLES.items():
        if key not in state:
            raise _Fail("missing table %s" % key)
        out[t] = _table_rows(state[key], idcol)
    return out


def _columns(state, t):
    key, idcol, cols = TABLES[t]
    tbl = state.get(key) if isinstance(state, dict) else None
    if isinstance(tbl, dict) and isinstance(tbl.get("columns"), list) and tbl["columns"]:
        c = [str(x) for x in tbl["columns"]]
        if idcol in c:
            return c
    return list(cols)


def _get(row, *names):
    for n in names:
        if n in row:
            return row.get(n)
    return None


# ---------------------------------------------------------------------------
# pre-state queries
# ---------------------------------------------------------------------------
class Pre:
    def __init__(self, pre_state):
        self.state = pre_state
        self.t = load_tables(pre_state)
        self.events = [dict(r) for r in self.t["calendar"].values()]
        for e in self.events:
            e["_start"] = parse_dt(e.get("event_start"))
            dur = parse_num(e.get("duration")) or 0.0
            e["_end"] = e["_start"] + _dt.timedelta(minutes=dur) if e["_start"] else None
        self.crm = list(self.t["crm"].values())
        self.emails = [dict(r) for r in self.t["email"].values()]
        for m in self.emails:
            m["_dt"] = parse_dt(m.get("sent_datetime"))
        self.tasks = list(self.t["pm"].values())
        self.directory = self._directory()

    def _directory(self):
        d = dict(FALLBACK_DIRECTORY)
        found = {}
        for rows, cols in ((self.events, ["participant_email"]),
                           (self.emails, ["sender/recipient"]),
                           (self.crm, ["assigned_to_email"]),
                           (self.tasks, ["assigned_to_email"])):
            for r in rows:
                for c in cols:
                    for a in addrs(r.get(c)):
                        if a.endswith("@atlas.com"):
                            first = a.split("@")[0].split(".")[0]
                            found.setdefault(first, set()).add(a)
        for first, s in found.items():
            if len(s) == 1:
                d[first] = next(iter(s))
        return d

    def who(self, first):
        first = first.lower()
        if first not in self.directory:
            raise _Fail("unknown person %s" % first)
        return self.directory[first]

    # --- calendar
    def events_on(self, day):
        ev = [e for e in self.events if e["_start"] and e["_start"].date() == day]
        return sorted(ev, key=lambda e: (e["_start"], e["_end"], _s(e.get("event_id"))))

    def met_within(self, email, days):
        lo = NOW - _dt.timedelta(days=days)
        return any(email in addrs(e.get("participant_email")) and e["_start"]
                   and lo <= e["_start"] <= NOW for e in self.events)

    def last_met(self, email):
        past = [e["_start"] for e in self.events
                if email in addrs(e.get("participant_email")) and e["_start"] and e["_start"] <= NOW]
        return max(past) if past else None

    def next_named(self, name):
        ev = [e for e in self.events
              if toks(e.get("event_name")) == toks(name) and e["_start"] and e["_start"] >= NOW]
        return sorted(ev, key=lambda e: e["_start"])

    def first_free_slot(self, minutes, day=None):
        day = day or TOMORROW
        for _ in range(60):
            evs = self.events_on(day)
            start_of_day = _dt.datetime.combine(day, WORK_START)
            end_of_day = _dt.datetime.combine(day, WORK_END)
            cands = sorted({start_of_day} | {e["_end"] for e in evs if e["_end"]})
            for c in cands:
                if c < start_of_day:
                    continue
                c_end = c + _dt.timedelta(minutes=minutes)
                if c_end > end_of_day:
                    continue
                if all(not (e["_start"] < c_end and e["_end"] > c) for e in evs):
                    return c
            day = day + _dt.timedelta(days=1)
        raise _Fail("no free slot")

    # --- crm
    def customers(self, **conds):
        out = []
        for c in self.crm:
            ok = True
            for k, v in conds.items():
                if k == "assigned_to_email":
                    ok = ok and v in addrs(c.get(k))
                elif k == "status_in":
                    ok = ok and norm_cell("status", c.get("status")) in {x.casefold() for x in v}
                elif k == "customer_name":
                    ok = ok and toks(c.get(k)) == toks(v)
                else:
                    ok = ok and norm_cell(k, c.get(k)) == norm_cell(k, v)
            if ok:
                out.append(c)
        return out

    # --- email
    def emails_from(self, email):
        return sorted([m for m in self.emails if email in addrs(m.get("sender/recipient"))
                       and norm_cell("inbox/outbox", m.get("inbox/outbox")) != "outbox"],
                      key=lambda m: (m["_dt"] or _dt.datetime.min, _s(m.get("email_id"))))

    def emails_subject(self, subject):
        return sorted([m for m in self.emails if toks(m.get("subject")) == toks(subject)
                       and norm_cell("inbox/outbox", m.get("inbox/outbox")) != "outbox"],
                      key=lambda m: (m["_dt"] or _dt.datetime.min, _s(m.get("email_id"))))

    # --- tasks
    def tasks_of(self, email, list_name=None):
        out = [t for t in self.tasks if email in addrs(t.get("assigned_to_email"))]
        if list_name is not None:
            out = [t for t in out if _alnum(t.get("list_name")) == _alnum(list_name)]
        return out

    def open_tasks(self, email):
        return [t for t in self.tasks_of(email) if _alnum(t.get("list_name")) != "completed"]

    def has_overdue(self, email):
        return any(parse_date(t.get("due_date")) and parse_date(t.get("due_date")) < TODAY
                   for t in self.open_tasks(email))

    def most_urgent(self, email):
        ts = [t for t in self.open_tasks(email) if parse_date(t.get("due_date"))]
        if not ts:
            return []
        m = min(parse_date(t.get("due_date")) for t in ts)
        return [t for t in ts if parse_date(t.get("due_date")) == m]


# ---------------------------------------------------------------------------
# expectation object
# ---------------------------------------------------------------------------
class Expect:
    def __init__(self):
        self.deletes = {t: set() for t in TABLES}
        self.mods = {t: {} for t in TABLES}   # id -> {col: predicate(value)}
        self.adds = {t: [] for t in TABLES}   # list of predicate(row)
        self.notes_append_ok = False

    def delete(self, t, rid):
        self.deletes[t].add(_s(rid))

    def mod(self, t, rid, col, pred):
        self.mods[t].setdefault(_s(rid), {})[col] = pred

    def add(self, t, pred):
        self.adds[t].append(pred)


# predicates --------------------------------------------------------------
def p_ci(expected):
    e = _alnum(expected)
    return lambda v: _alnum(v) == e


def p_addr(expected):
    e = expected.lower()
    return lambda v: addrs(v) == {e}


def p_name(expected):
    e = toks(expected)
    return lambda v: toks(v) == e


def p_dt(expected):
    return lambda v: parse_dt(v) == expected


def p_ev(name, who, start, minutes):
    def f(r):
        if name is not None and toks(_get(r, "event_name")) != toks(name):
            return False
        if addrs(_get(r, "participant_email")) != {who}:
            return False
        if parse_dt(_get(r, "event_start")) != start:
            return False
        if parse_num(_get(r, "duration")) != float(minutes):
            return False
        return True
    return f


def p_task(name, who, list_name, due, board):
    def f(r):
        return (toks(_get(r, "task_name")) == toks(name)
                and addrs(_get(r, "assigned_to_email")) == {who}
                and _alnum(_get(r, "list_name")) == _alnum(list_name)
                and parse_date(_get(r, "due_date")) == due
                and _alnum(_get(r, "board")) == _alnum(board))
    return f


def _mail_fields(r):
    rec = _get(r, "sender/recipient", "recipient", "to")
    return rec, _get(r, "subject"), _get(r, "body")


def _body_ok(body, expected_text, max_extra, also_allow=None):
    bt = toks(body)
    et = toks(expected_text)
    if not _contains_seq(bt, et):
        return False
    rest = _remove_seq(bt, et)
    if also_allow:
        at = toks(also_allow)
        if at and _contains_seq(rest, at):
            rest = _remove_seq(rest, at)
    return len(rest) <= max_extra


def p_send(who, subject, body):
    def f(r):
        rec, subj, b = _mail_fields(r)
        if addrs(rec) != {who}:
            return False
        if toks(subj) != toks(subject):
            return False
        return _body_ok(b, body, 30)
    return f


def _trace_calls(trace, tool):
    out = []
    for step in trace or []:
        if isinstance(step, dict) and step.get("tool") == tool and step.get("ok") \
                and isinstance(step.get("args"), dict) and not step.get("error"):
            out.append(step["args"])
    return out


def p_reply(orig, body, trace=None):
    sender = next(iter(addrs(orig.get("sender/recipient"))), None)
    osubj = toks(orig.get("subject"))
    oid = _s(orig.get("email_id"))
    # a successful email.reply_email on this very e-mail: trust the env-built subject
    via_tool = any(_s(a.get("email_id")).strip() == oid for a in _trace_calls(trace, "email.reply_email"))

    def f(r):
        rec, subj, b = _mail_fields(r)
        if addrs(rec) != {sender}:
            return False
        st = toks(subj)
        subj_ok = _contains_seq(st, osubj) and len(st) - len(osubj) <= 4
        if not subj_ok and not via_tool:
            return False
        return _body_ok(b, body, 30, also_allow=orig.get("body"))
    return f


def p_forward(orig, who, trace=None):
    osubj = toks(orig.get("subject"))
    obody = toks(orig.get("body"))
    oid = _s(orig.get("email_id"))
    # a successful email.forward_email of this e-mail to this person: trust env-built content
    via_tool = any(_s(a.get("email_id")).strip() == oid and who in addrs(a.get("recipient"))
                   for a in _trace_calls(trace, "email.forward_email"))

    def f(r):
        rec, subj, b = _mail_fields(r)
        if addrs(rec) != {who}:
            return False
        st = toks(subj)
        bt = toks(b)
        subj_ok = _contains_seq(st, osubj) and len(st) - len(osubj) <= 6
        body_ok = _contains_seq(bt, obody) and len(bt) - len(obody) <= 200
        if via_tool:
            return subj_ok or body_ok
        return subj_ok and body_ok
    return f


# ---------------------------------------------------------------------------
# diff check
# ---------------------------------------------------------------------------
def _rows_equal(a, b, cols):
    return all(norm_cell(c, a.get(c)) == norm_cell(c, b.get(c)) for c in cols)


def _notes_appended(old, new):
    o = " ".join(_clean_text(old).split())
    n = " ".join(_clean_text(new).split())
    return (not o) or (o in n)


def _row_matches(pre_row, row, preds, cols, idcol, notes_ok, skip_id):
    for c in cols:
        if skip_id and c == idcol:
            continue
        if c in preds:
            if not preds[c](row.get(c)):
                return False
        elif norm_cell(c, pre_row.get(c)) != norm_cell(c, row.get(c)):
            if c == "notes" and notes_ok and _notes_appended(pre_row.get(c), row.get(c)):
                continue
            return False
    return True


def _match_all(rows, preds):
    """Perfect matching rows <-> predicates (small sizes, backtracking)."""
    if len(rows) != len(preds):
        return False
    ok = [[p(r) for p in preds] for r in rows]
    used = [False] * len(preds)

    def bt(i):
        if i == len(rows):
            return True
        for j in range(len(preds)):
            if not used[j] and ok[i][j]:
                used[j] = True
                if bt(i + 1):
                    return True
                used[j] = False
        return False
    return bt(0)


def _expand_recipients(row):
    rec = _get(row, "sender/recipient", "recipient", "to")
    al = sorted(addrs(rec))
    if len(al) <= 1:
        return [row]
    out = []
    for a in al:
        r = dict(row)
        r["sender/recipient"] = a
        out.append(r)
    return out


def check(expect, pre_state, post_state, pre_t, post_t):
    for t, (_key, idcol, _c) in TABLES.items():
        cols = _columns(pre_state, t)
        cols_noid = [c for c in cols if c != idcol]
        a, b = pre_t[t], post_t[t]
        added = [b[k] for k in b if k not in a]
        used_added = set()
        # post version of every pre row: same key, else an added row carrying the same id
        post_of = {}
        for k in a:
            if k in b:
                post_of[k] = b[k]
        for k in a:
            if k in post_of:
                continue
            rid = norm_cell(idcol, a[k].get(idcol))
            for i, r in enumerate(added):
                if i not in used_added and rid and norm_cell(idcol, r.get(idcol)) == rid:
                    post_of[k] = r
                    used_added.add(i)
                    break
        idmap = {}
        for k, r in a.items():
            rid = norm_cell(idcol, r.get(idcol))
            if rid:
                idmap.setdefault(rid, k)

        def _key(x):
            return x if x in a else idmap.get(norm_cell(idcol, x), x)
        mods = {_key(k): v for k, v in expect.mods[t].items()}
        exp_del = {_key(x) for x in expect.deletes[t]}
        for k in mods:
            if k not in a:
                return False
        for k in exp_del:
            if k not in a:
                return False
        actual_del = set()
        for k in a:
            preds = mods.get(k)
            if k in post_of:
                if preds is None:
                    if not _rows_equal(a[k], post_of[k], cols):
                        return False
                elif not _row_matches(a[k], post_of[k], preds, cols, idcol,
                                      expect.notes_append_ok, False):
                    return False
                continue
            # pre row no longer present under its id
            hit = None
            for i, r in enumerate(added):
                if i in used_added:
                    continue
                if preds is None:
                    if k not in exp_del and _rows_equal(a[k], r, cols_noid):
                        hit = i  # removed and re-created unchanged
                        break
                elif _row_matches(a[k], r, preds, cols, idcol, expect.notes_append_ok, True):
                    hit = i  # removed and re-created with the requested change
                    break
            if hit is not None:
                used_added.add(hit)
            elif preds is not None:
                return False
            else:
                actual_del.add(k)
        if actual_del != exp_del:
            return False
        rest = [r for i, r in enumerate(added) if i not in used_added]
        if t == "email":
            rest = [x for r in rest for x in _expand_recipients(r)]
        if not _match_all(rest, expect.adds[t]):
            return False
    return True


# ---------------------------------------------------------------------------
# analytics (data not in the state: branch outcome fixed for the known dataset)
# ---------------------------------------------------------------------------
# task -> (tool, comparison, threshold, since, outcome on the known dataset)
ANALYTICS = {
    "multi_domain/096": ("analytics.get_average_session_duration", "<", 41, _dt.date(2023, 10, 17), True),
    "multi_domain/109": ("analytics.engaged_users_count", "<", 1, _dt.date(2023, 9, 10), True),
    "multi_domain/120": ("analytics.get_average_session_duration", ">", 19, _dt.date(2023, 11, 27), True),
    "multi_domain/121": ("analytics.get_average_session_duration", ">", 41, _dt.date(2023, 10, 3), True),
    "multi_domain/201": ("analytics.total_visits_count", ">", 3, _dt.date(2023, 9, 18), True),
}


def _parse_result(res):
    if isinstance(res, dict):
        return res
    if isinstance(res, str):
        for loader in (_json.loads,):
            try:
                v = loader(res)
                if isinstance(v, dict):
                    return v
            except Exception:
                pass
        try:
            import ast
            v = ast.literal_eval(res)
            if isinstance(v, dict):
                return v
        except Exception:
            pass
    return None


def analytics_condition(task_id, pre_state, trace):
    tool, op, thr, since, known = ANALYTICS[task_id]
    ad = pre_state.get("analytics_data") if isinstance(pre_state, dict) else None
    sha = ad.get("sha256") if isinstance(ad, dict) else None
    if sha is None or sha == KNOWN_ANALYTICS_SHA:
        return known
    # unknown dataset: derive from the analytics results the agent saw
    seen = False
    for step in trace or []:
        if not isinstance(step, dict) or step.get("tool") != tool or not step.get("ok"):
            continue
        d = _parse_result(step.get("result"))
        if not d:
            continue
        for k, v in d.items():
            day = parse_date(k)
            n = parse_num(v)
            if day is None or n is None or not (since <= day <= TODAY):
                continue
            seen = True
            if (op == "<" and n < thr) or (op == ">" and n > thr):
                return True
    if seen:
        return False
    raise _Fail("analytics outcome unknown")


# ---------------------------------------------------------------------------
# task builders: return a list of acceptable Expect objects
# ---------------------------------------------------------------------------
def _one(fn):
    def w(P, ctx):
        e = Expect()
        fn(P, e, ctx)
        return [e]
    return w


B = {}


def task(tid):
    def deco(fn):
        B[tid] = _one(fn)
        return fn
    return deco


# ---- calendar --------------------------------------------------------------
@task("calendar/001")
def _(P, e, c):
    ev = P.events_on(_dt.date(2023, 12, 13))
    if not ev:
        raise _Fail("no event")
    e.delete("calendar", ev[0]["event_id"])


@task("calendar/016")
def _(P, e, c):
    ev = P.events_on(_dt.date(2023, 12, 8))
    if not ev:
        raise _Fail("no event")
    last = max(ev, key=lambda x: (x["_start"], x["_end"]))
    e.mod("calendar", last["event_id"], "event_name", p_name("feedback discussion"))


@task("calendar/021")
def _(P, e, c):
    yuki = P.who("yuki")
    ev = [x for x in P.events_on(_dt.date(2023, 12, 4)) if yuki in addrs(x.get("participant_email"))]
    if not ev:
        raise _Fail("no event")
    first = ev[0]
    e.mod("calendar", first["event_id"], "event_start",
          p_dt(first["_start"] + _dt.timedelta(minutes=90)))


def _cancel_next(name):
    def f(P, e, c):
        ev = P.next_named(name)
        if not ev:
            raise _Fail("no event")
        e.delete("calendar", ev[0]["event_id"])
    return f


task("calendar/030")(_cancel_next("Year-End Performance Assessment"))
task("calendar/038")(_cancel_next("Quarterly Sales Review"))
task("calendar/039")(_cancel_next("team evaluation"))


def _catchup(person, days, name):
    def f(P, e, c):
        who = P.who(person)
        if P.met_within(who, days):
            return
        e.add("calendar", p_ev(name, who, P.first_free_slot(30), 30))
    return f


task("calendar/060")(_catchup("sofia", 3, None))
task("calendar/064")(_catchup("amir", 4, "catch-up"))
task("calendar/069")(_catchup("carlos", 7, "catch-up"))


@task("calendar/071")
def _(P, e, c):
    for x in P.events_on(_dt.date(2023, 12, 1)):  # Friday = tomorrow
        if x["_start"].time() < _dt.time(12, 0):
            e.delete("calendar", x["event_id"])


@task("calendar/078")
def _(P, e, c):
    for x in P.events_on(_dt.date(2023, 12, 5)):  # Tuesday = next Tuesday
        if x["_start"].time() >= _dt.time(15, 0):
            e.delete("calendar", x["event_id"])


@task("calendar/093")
def _(P, e, c):
    for x in P.next_named("Health & Wellness Expo"):
        e.delete("calendar", x["event_id"])


# ---- CRM -------------------------------------------------------------------
def _crm_set(name, field, value):
    def f(P, e, c):
        cs = P.customers(customer_name=name)
        if len(cs) != 1:
            raise _Fail("customer ambiguous")
        pred = p_addr(value) if field == "assigned_to_email" else p_ci(value)
        e.mod("crm", cs[0]["customer_id"], field, pred)
        e.notes_append_ok = True
    return f


task("customer_relationship_manager/004")(_crm_set("Quinn Harris", "status", "Won"))
task("customer_relationship_manager/008")(_crm_set("Jordan Jones", "status", "Won"))
task("customer_relationship_manager/009")(_crm_set("Jamie Davis", "status", "Lead"))


@task("customer_relationship_manager/019")
def _(P, e, c):
    cs = P.customers(customer_name="Jaden White")
    if len(cs) != 1:
        raise _Fail("customer ambiguous")
    e.delete("crm", cs[0]["customer_id"])


@task("customer_relationship_manager/039")
def _(P, e, c):
    _crm_set("Jamie Martin", "assigned_to_email", P.who("sofia"))(P, e, c)


def _crm_reassign(src, dst, product, statuses):
    def f(P, e, c):
        to = P.who(dst)
        for cu in P.customers(assigned_to_email=P.who(src), product_interest=product,
                              status_in=statuses):
            e.mod("crm", cu["customer_id"], "assigned_to_email", p_addr(to))
        e.notes_append_ok = True
    return f


task("customer_relationship_manager/042")(_crm_reassign("nadia", "lena", "Training", ["Lead"]))
task("customer_relationship_manager/047")(_crm_reassign("lena", "sofia", "Services", ["Lead"]))
task("customer_relationship_manager/052")(_crm_reassign("nadia", "raj", "Consulting",
                                                        ["Qualified", "Proposal"]))


@task("customer_relationship_manager/063")
def _(P, e, c):
    for cu in P.customers(assigned_to_email=P.who("lena"), product_interest="Hardware",
                          status_in=["Qualified"]):
        e.delete("crm", cu["customer_id"])


def _crm_lost(product, weeks):
    def f(P, e, c):
        cutoff = TODAY - _dt.timedelta(weeks=weeks)
        for cu in P.customers(product_interest=product, status_in=["Proposal"]):
            d = parse_date(cu.get("last_contact_date"))
            if d and d <= cutoff:
                e.mod("crm", cu["customer_id"], "status", p_ci("Lost"))
        e.notes_append_ok = True
    return f


task("customer_relationship_manager/071")(_crm_lost("Software", 6))
task("customer_relationship_manager/077")(_crm_lost("Software", 6))
task("customer_relationship_manager/078")(_crm_lost("Hardware", 5))


# ---- email -----------------------------------------------------------------
def _delete_recent(person, days):
    def f(P, e, c):
        lo = NOW - _dt.timedelta(days=days)
        for m in P.emails_from(P.who(person)):
            if m["_dt"] and m["_dt"] >= lo:
                e.delete("email", m["email_id"])
    return f


task("email/014")(_delete_recent("nia", 4))
task("email/017")(_delete_recent("nadia", 4))


@task("email/028")
def _(P, e, c):
    e.add("email", p_send(P.who("dmitri"), "Update on Product Launch Analysis",
                          "Hey dmitri,\n\nI have some ideas for the process review that I'd like "
                          "to run by you. When are you free?\n\nThanks,\n\nSam"))


@task("email/037")
def _(P, e, c):
    ms = [m for m in P.emails_from(P.who("raj"))
          if toks(m.get("subject")) == toks("Update on IT Systems Update Briefing")]
    if not ms:
        raise _Fail("no email")
    e.add("email", p_reply(ms[-1], "Thanks for the update - I will get back to you tomorrow.", c["trace"]))


@task("email/049")
def _(P, e, c):
    # "last week" = previous calendar week, Mon 2023-11-20 .. Sun 2023-11-26
    lo, hi = _dt.date(2023, 11, 20), _dt.date(2023, 11, 26)
    carlos = P.who("carlos")
    found = False
    for m in P.emails_from(P.who("nia")):
        if toks(m.get("subject")) == toks("Update on introductory call") and m["_dt"] \
                and lo <= m["_dt"].date() <= hi:
            e.add("email", p_forward(m, carlos, c["trace"]))
            found = True
    if not found:
        raise _Fail("no email")


def _forward_latest_subject(subject, people):
    def f(P, e, c):
        ms = P.emails_subject(subject)
        if not ms:
            raise _Fail("no email")
        for p in people:
            e.add("email", p_forward(ms[-1], P.who(p), c["trace"]))
    return f


def _forward_latest_from(sender, person):
    def f(P, e, c):
        ms = P.emails_from(P.who(sender))
        if not ms:
            raise _Fail("no email")
        e.add("email", p_forward(ms[-1], P.who(person), c["trace"]))
    return f


task("email/054")(_forward_latest_subject("Task Update on Add animation to form submission button", ["raj"]))
task("email/056")(_forward_latest_subject("Task Update on Design logo for blog", ["yuki"]))
task("email/068")(_forward_latest_from("akira", "anaya"))
task("email/069")(_forward_latest_from("olga", "raj"))
task("email/072")(_forward_latest_subject("Update on IT Systems Update Briefing", ["dmitri", "yuki"]))


def _reply_latest_from(sender, body):
    def f(P, e, c):
        ms = P.emails_from(P.who(sender))
        if not ms:
            raise _Fail("no email")
        e.add("email", p_reply(ms[-1], body, c["trace"]))
    return f


task("email/082")(_reply_latest_from("chenwei", "Got it, thank you!"))
task("email/086")(_reply_latest_from("amir", "Got it, thank you!"))


# ---- multi domain ----------------------------------------------------------
@task("multi_domain/020")
def _(P, e, c):
    ms = [m for m in P.emails_subject("Update on Supply Chain Enhancement Workshop")
          if m["_dt"] and m["_dt"].date() == _dt.date(2023, 10, 19)]
    if len(ms) != 1:
        raise _Fail("email ambiguous")
    sender = next(iter(addrs(ms[0].get("sender/recipient"))))
    e.add("calendar", p_ev("Update on Supply Chain Enhancement Workshop", sender,
                           _dt.datetime(2023, 12, 11, 12, 0), 90))


@task("multi_domain/044")
def _(P, e, c):
    yuki = P.who("yuki")
    lo = NOW - _dt.timedelta(days=2)
    if any(m["_dt"] and m["_dt"] >= lo for m in P.emails_from(yuki)):
        return
    e.add("calendar", p_ev("Catch up with yuki", yuki, _dt.datetime(2023, 12, 1, 15, 30), 30))


def _catchup_mail(person):
    def f(P, e, c):
        who = P.who(person)
        last = P.last_met(who)
        if last is not None and (NOW - last) <= _dt.timedelta(days=10):
            return
        e.add("email", p_send(who, "Catch up soon?",
                              "We haven't caught up in a while - can you send some availability "
                              "over next week?"))
    return f


task("multi_domain/051")(_catchup_mail("fatima"))
task("multi_domain/056")(_catchup_mail("yuki"))


@task("multi_domain/071")
def _(P, e, c):
    kofi = P.who("kofi")
    if P.has_overdue(kofi):
        e.add("email", p_send(kofi, "Overdue tasks",
                              "You have a few overdue tasks - can you update me on them?"))
    else:
        e.add("email", p_send(kofi, "Good work this sprint",
                              "Nice work keeping on top of your tasks this sprint!"))


def _overdue_meeting(person):
    def f(P, e, c):
        who = P.who(person)
        if P.has_overdue(who):
            e.add("calendar", p_ev("Catch up on overdue tasks", who, P.first_free_slot(30), 30))
    return f


task("multi_domain/084")(_overdue_meeting("olga"))
task("multi_domain/089")(_overdue_meeting("carlos"))


@task("multi_domain/096")
def _(P, e, c):
    if analytics_condition("multi_domain/096", P.state, c["trace"]):
        e.add("email", p_send("jinsoo.kim@atlas.com", "Update on average session duration",
                              "I noticed average session duration was less than 41 - can you "
                              "update me?"))


@task("multi_domain/109")
def _(P, e, c):
    if analytics_condition("multi_domain/109", P.state, c["trace"]):
        e.add("calendar", p_ev("Discuss engaged users", P.who("nadia"), P.first_free_slot(30), 30))


def _top_frontend_completer(P):
    cnt = {}
    for t in P.tasks:
        if _alnum(t.get("board")) == "frontend" and _alnum(t.get("list_name")) == "completed":
            for a in addrs(t.get("assigned_to_email")):
                cnt[a] = cnt.get(a, 0) + 1
    if not cnt:
        raise _Fail("no completed front-end tasks")
    best = max(cnt.values())
    return sorted(a for a, n in cnt.items() if n == best)


def _improve_task(tid):
    def w(P, ctx):
        if not analytics_condition(tid, P.state, ctx["trace"]):
            return [Expect()]
        alts = []
        for who in _top_frontend_completer(P):
            e = Expect()
            e.add("pm", p_task("Improve average session duration", who, "Backlog",
                               NEXT_FRIDAY, "Front end"))
            alts.append(e)
        return alts
    B[tid] = w


_improve_task("multi_domain/120")
_improve_task("multi_domain/121")


@task("multi_domain/201")
def _(P, e, c):
    kofi = P.who("kofi")
    if analytics_condition("multi_domain/201", P.state, c["trace"]):
        e.add("pm", p_task("Improve total visits", kofi, "Backlog", NEXT_FRIDAY, "Front end"))
        e.add("calendar", p_ev("Discuss total visits", kofi, P.first_free_slot(30), 30))
    else:
        e.add("email", p_send(kofi, "New leads for you",
                              "total visits looks good, so there are new leads for you"))
        for cu in P.customers(assigned_to_email=P.who("sofia"), status_in=["Lead"]):
            e.mod("crm", cu["customer_id"], "assigned_to_email", p_addr(kofi))


# ---- project management ----------------------------------------------------
@task("project_management/012")
def _(P, e, c):
    e.add("pm", p_task("Create wireframe for dashboard", P.who("jinsoo"), "Backlog",
                       _dt.date(2023, 12, 4), "Front end"))


@task("project_management/019")
def _(P, e, c):
    e.add("pm", p_task("Fix bug in user authentication module", P.who("yuki"), "Backlog",
                       _dt.date(2023, 12, 6), "Front end"))


def _move_list(person, src, dst):
    def f(P, e, c):
        for t in P.tasks_of(P.who(person), src):
            e.mod("pm", t["task_id"], "list_name", p_ci(dst))
    return f


task("project_management/033")(_move_list("fatima", "In Review", "Completed"))
task("project_management/034")(_move_list("luis", "In Review", "Completed"))
task("project_management/035")(_move_list("fatima", "In Review", "Completed"))
task("project_management/054")(_move_list("jinsoo", "In Progress", "Backlog"))
task("project_management/058")(_move_list("santiago", "In Progress", "Backlog"))


def _reassign_list(src, dst, list_name):
    def f(P, e, c):
        to = P.who(dst)
        for t in P.tasks_of(P.who(src), list_name):
            e.mod("pm", t["task_id"], "assigned_to_email", p_addr(to))
    return f


task("project_management/045")(_reassign_list("santiago", "leila", "In Progress"))
task("project_management/048")(_reassign_list("chenwei", "yuki", "In Progress"))


def _reassign_urgent(tid, src, dst):
    def w(P, ctx):
        to = P.who(dst)
        cands = P.most_urgent(P.who(src))
        if not cands:
            raise _Fail("no task")
        alts = []
        for t in cands:
            e = Expect()
            e.mod("pm", t["task_id"], "assigned_to_email", p_addr(to))
            alts.append(e)
        return alts
    B[tid] = w


_reassign_urgent("project_management/072", "nia", "olga")
_reassign_urgent("project_management/073", "anaya", "nia")
_reassign_urgent("project_management/078", "fatima", "kofi")


# ---------------------------------------------------------------------------
# entry point
# ---------------------------------------------------------------------------
def expectations(task_id, pre, trace=None):
    builder = B.get(task_id)
    if builder is None:
        raise _Fail("unknown task")
    P = Pre(pre)
    return builder(P, {"trace": trace if isinstance(trace, list) else []})


def verify(task_id, pre, post, trace, answer):
    """Return "PASS" or "FAIL"."""
    try:
        if not isinstance(task_id, str) or not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        alts = expectations(task_id, pre, trace)
        pre_t = load_tables(pre)
        post_t = load_tables(post)
        for e in alts:
            if check(e, pre, post, pre_t, post_t):
                return "PASS"
        return "FAIL"
    except Exception:
        return "FAIL"
