"""Verifier for the 60-task workplace tool-use environment (calendar / CRM / email / project management /
analytics).  Python 3.12 standard library only, deterministic, no I/O.

Design
------
* For every task the *expected end state* is computed from the ``pre`` state (never hard-coded), so the
  verifier follows the data it is given.
* Each database table (calendar, CRM, emails, tasks) is compared as a multiset of rows with the id column
  ignored:  ``expected_base_rows`` (pre rows after the required edits/deletions) must all still be present,
  and every *extra* row in ``post`` must be one of the rows the task asks to create (matched by predicates).
  Anything else (wrong edit, collateral edit, extra email, duplicate event ...) -> FAIL.
* Analytics conditions are not part of the state (only a hash is stored), so they are evaluated from the
  analytics tool results found in the trace.
* verify() never raises: any internal problem -> "FAIL".
See DECISIONS.md for every interpretation choice.
"""
import ast
import datetime as dt
import json
import re
from collections import Counter

NOW = dt.datetime(2023, 11, 30, 0, 0, 0)
TODAY = NOW.date()
WORK_START = dt.time(9, 0)
WORK_END = dt.time(18, 0)

CAL, CRM, PM, EM = "calendar_events", "crm_data", "project_tasks", "emails"

COLS = {
    CAL: ["event_id", "event_name", "participant_email", "event_start", "duration"],
    CRM: ["customer_id", "assigned_to_email", "customer_name", "customer_email", "customer_phone",
          "last_contact_date", "product_interest", "status", "follow_up_by", "notes"],
    PM: ["task_id", "task_name", "assigned_to_email", "list_name", "due_date", "board"],
    EM: ["email_id", "inbox/outbox", "sender/recipient", "subject", "sent_datetime", "body"],
}
ID_COL = {CAL: "event_id", CRM: "customer_id", PM: "task_id", EM: "email_id"}
DATE_COLS = {"due_date", "last_contact_date", "follow_up_by"}
DATETIME_COLS = {"event_start", "sent_datetime"}


# --------------------------------------------------------------------------------------------------
# generic helpers
# --------------------------------------------------------------------------------------------------
def ntext(s):
    """Normalise free text: literal escape sequences, quotes, dashes, whitespace, case."""
    if s is None:
        return ""
    s = str(s)
    s = s.replace("\\r\\n", " ").replace("\\n", " ").replace("\\t", " ").replace("\\r", " ")
    for a, b in (("‘", "'"), ("’", "'"), ("“", '"'), ("”", '"'), ("–", "-"),
                 ("—", "-"), ("‑", "-"), (" ", " ")):
        s = s.replace(a, b)
    return re.sub(r"\s+", " ", s).strip().casefold()


def parse_dt(v):
    if isinstance(v, dt.datetime):
        return v
    if v is None:
        return None
    s = str(v).strip().replace("T", " ")
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return dt.datetime.strptime(s[:19] if fmt.endswith("%S") else s, fmt)
        except ValueError:
            continue
    m = re.match(r"^(\d{4}-\d{2}-\d{2})[ T](\d{2}:\d{2})(:\d{2})?", s)
    if m:
        try:
            return dt.datetime.strptime(m.group(1) + " " + m.group(2) + (m.group(3) or ":00"), "%Y-%m-%d %H:%M:%S")
        except ValueError:
            return None
    return None


def parse_date(v):
    d = parse_dt(v)
    return d.date() if d else None


def nv(v):
    """Normalise a single cell value (None / NaN / '' / 'None' -> None)."""
    if v is None:
        return None
    if isinstance(v, bool):
        return str(v).casefold()
    if isinstance(v, float):
        if v != v:
            return None
        return str(int(v)) if v == int(v) else repr(v)
    if isinstance(v, int):
        return str(v)
    s = re.sub(r"\s+", " ", str(v)).strip()
    if s == "" or s.casefold() in ("none", "nan", "null", "nat"):
        return None
    if re.fullmatch(r"-?\d+(\.\d+)?", s):
        try:
            f = float(s)
            return str(int(f)) if f == int(f) else s
        except ValueError:
            pass
    return s.casefold()


def canon(domain, row):
    out = []
    for c in COLS[domain][1:]:
        v = row.get(c)
        if c in DATETIME_COLS:
            d = parse_dt(v)
            out.append(d.strftime("%Y-%m-%d %H:%M:%S") if d else nv(v))
        elif c in DATE_COLS:
            d = parse_date(v) if v not in (None, "") else None
            out.append(d.isoformat() if d else nv(v))
        else:
            out.append(nv(v))
    return tuple(out)


def idnorm(x):
    s = str(x).strip() if x is not None else ""
    return s.lstrip("0") if s.isdigit() else s.casefold()


# --------------------------------------------------------------------------------------------------
# state access
# --------------------------------------------------------------------------------------------------
def _to_row(r, cols):
    if isinstance(r, dict):
        return dict(r)
    if isinstance(r, (list, tuple)) and cols and len(r) == len(cols):
        return dict(zip(cols, r))
    return None


def _flagged_deleted(r):
    for k in ("_deleted", "deleted", "is_deleted"):
        if k in r and r[k] in (True, 1, "true", "True"):
            return True
    return False


def get_rows(state, key):
    """All *current* rows of a table: seed rows (minus deleted ones) + new rows, as dicts."""
    t = state[key]
    cols = list(t.get("columns") or COLS[key])
    idc = ID_COL[key]
    gone = set()
    for k in ("deleted", "deleted_ids", "removed", "removed_ids"):
        d = t.get(k)
        if isinstance(d, dict):
            d = list(d.keys())
        if isinstance(d, (list, tuple, set)):
            for x in d:
                gone.add(idnorm(x.get(idc) if isinstance(x, dict) else x))
    rows = []
    for part in ("seed", "new", "rows"):
        p = t.get(part)
        if p is None:
            continue
        if isinstance(p, dict):
            items = list(p.items())
        elif isinstance(p, (list, tuple)):
            items = [(None, x) for x in p]
        else:
            continue
        for k, r in items:
            r = _to_row(r, cols)
            if r is None or _flagged_deleted(r):
                continue
            if idc not in r and k is not None:
                r[idc] = k
            if part == "seed" and idnorm(r.get(idc)) in gone:
                continue
            rows.append(r)
    return rows


def local_first(email):
    return str(email).split("@")[0].split(".")[0].casefold()


def build_people(pre):
    people = {}
    for key, col in ((CAL, "participant_email"), (CRM, "assigned_to_email"), (EM, "sender/recipient"),
                     (PM, "assigned_to_email")):
        try:
            for r in get_rows(pre, key):
                e = r.get(col)
                if e and "@" in str(e):
                    people.setdefault(local_first(e), set()).add(str(e).strip().casefold())
        except Exception:
            pass
    return people


class Ctx:
    def __init__(self, pre, post, trace, answer):
        self.pre, self.post, self.trace, self.answer = pre, post, trace or [], answer
        self.people = build_people(pre)
        self.rows = {k: get_rows(pre, k) for k in (CAL, CRM, PM, EM)}

    def email_of(self, first):
        c = self.people.get(first.casefold())
        if not c or len(c) != 1:
            raise ValueError("cannot resolve " + first)
        return next(iter(c))


# --------------------------------------------------------------------------------------------------
# calendar helpers
# --------------------------------------------------------------------------------------------------
def ev_start(r):
    return parse_dt(r.get("event_start"))


def ev_dur(r):
    try:
        return int(float(str(r.get("duration")).strip()))
    except Exception:
        return 0


def ev_end(r):
    s = ev_start(r)
    return s + dt.timedelta(minutes=ev_dur(r)) if s else None


def events_on(ctx, day):
    return sorted([r for r in ctx.rows[CAL] if ev_start(r) and ev_start(r).date() == day],
                  key=lambda r: (ev_start(r), ev_end(r)))


def with_person(rows, first, col="participant_email"):
    return [r for r in rows if local_first(r.get(col) or "") == first.casefold()]


def first_free_slot(ctx, dur_min, from_day):
    """Earliest start >= 09:00 on or after from_day (weekdays) such that [start, start+dur] lies inside
    09:00-18:00 and overlaps no existing event."""
    dur = dt.timedelta(minutes=dur_min)
    day = from_day
    for _ in range(60):
        if day.weekday() < 5:
            evs = events_on(ctx, day)
            cands = {dt.datetime.combine(day, WORK_START)}
            for e in evs:
                en = ev_end(e)
                if en and en.date() == day:
                    cands.add(en)
            limit = dt.datetime.combine(day, WORK_END)
            for s in sorted(cands):
                if s < dt.datetime.combine(day, WORK_START) or s + dur > limit:
                    continue
                if all(not (s < ev_end(e) and ev_start(e) < s + dur) for e in evs):
                    return s
        day += dt.timedelta(days=1)
    return None


# --------------------------------------------------------------------------------------------------
# expectation container
# --------------------------------------------------------------------------------------------------
class Exp:
    def __init__(self):
        self.base = {CAL: None, CRM: None, PM: None, EM: None}  # lists of row dicts (expected existing rows)
        self.cal_create = []   # dict(name, to, starts, dur)
        self.pm_create = []    # dict(name, assignee, list, board, dues)
        self.email_actions = []  # dict(kind, to, ...)
        self.analytics = None  # dict(tool, since, op, thr) -> condition evaluated by caller

    def init_base(self, ctx):
        for k in self.base:
            self.base[k] = [dict(r) for r in ctx.rows[k]]


def drop(rows, ids, idc):
    ids = {idnorm(i) for i in ids}
    return [r for r in rows if idnorm(r.get(idc)) not in ids]


def setf(rows, ids, idc, field, value):
    ids = {idnorm(i) for i in ids}
    for r in rows:
        if idnorm(r.get(idc)) in ids:
            r[field] = value


# --------------------------------------------------------------------------------------------------
# matching of extra rows to creation predicates
# --------------------------------------------------------------------------------------------------
def cal_match(pred, row):
    if ntext(row.get("participant_email")) != pred["to"]:
        return False
    s = ev_start(row)
    if s is None or s not in pred["starts"]:
        return False
    if ev_dur(row) != pred["dur"]:
        return False
    nm = ntext(row.get("event_name"))
    if pred["name"] is None:
        return nm != ""
    return nm == ntext(pred["name"])


def pm_match(pred, row):
    if ntext(row.get("task_name")) != ntext(pred["name"]):
        return False
    if ntext(row.get("assigned_to_email")) != pred["assignee"]:
        return False
    if ntext(row.get("list_name")) != ntext(pred["list"]):
        return False
    if ntext(row.get("board")) != ntext(pred["board"]):
        return False
    d = parse_date(row.get("due_date"))
    return d is not None and d in pred["dues"]


def bipartite(preds, rows, match):
    if len(preds) != len(rows):
        return False
    if not preds:
        return True

    def rec(i, used):
        if i == len(preds):
            return True
        for j, r in enumerate(rows):
            if j not in used and match(preds[i], r):
                if rec(i + 1, used | {j}):
                    return True
        return False

    return rec(0, frozenset())


def split_extra(domain, base_rows, post_rows):
    """Returns (missing_count, extra_rows)."""
    remaining = Counter(canon(domain, r) for r in base_rows)
    extra = []
    for r in post_rows:
        c = canon(domain, r)
        if remaining.get(c, 0) > 0:
            remaining[c] -= 1
        else:
            extra.append(r)
    missing = sum(v for v in remaining.values() if v > 0)
    return missing, extra


# --------------------------------------------------------------------------------------------------
# e-mail checking (state first, trace as fallback)
# --------------------------------------------------------------------------------------------------
def ok_calls(trace, tool):
    out = []
    for t in trace:
        if isinstance(t, dict) and t.get("tool") == tool and t.get("ok") is True and isinstance(t.get("args"), dict):
            out.append(t)
    return out


def body_has(body, wanted):
    return ntext(wanted) in ntext(body)


def email_row_matches(act, row, trace):
    if ntext(row.get("sender/recipient")) != act["to"]:
        return False
    body, subj = row.get("body"), row.get("subject")
    k = act["kind"]
    if k == "send":
        return ntext(subj) == ntext(act["subject"]) and body_has(body, act["body"])
    if k == "reply":
        if not body_has(body, act["body"]):
            return False
        for c in ok_calls(trace, "email.reply_email"):
            if idnorm(c["args"].get("email_id")) == idnorm(act["orig_id"]) and body_has(c["args"].get("body"), act["body"]):
                return True
        return ntext(act["orig_subject"]) in ntext(subj) and ntext(subj) != ""
    if k == "forward":
        for c in ok_calls(trace, "email.forward_email"):
            if idnorm(c["args"].get("email_id")) == idnorm(act["orig_id"]) and ntext(c["args"].get("recipient")) == act["to"]:
                return True
        ob = ntext(act["orig_body"])
        return ob != "" and ob in ntext(body)
    return False


def email_trace_matches(act, call):
    a = call["args"]
    k = act["kind"]
    if call["tool"] == "email.send_email" and k == "send":
        return (ntext(a.get("recipient")) == act["to"] and ntext(a.get("subject")) == ntext(act["subject"])
                and body_has(a.get("body"), act["body"]))
    if call["tool"] == "email.reply_email" and k == "reply":
        return idnorm(a.get("email_id")) == idnorm(act["orig_id"]) and body_has(a.get("body"), act["body"])
    if call["tool"] == "email.forward_email" and k == "forward":
        return idnorm(a.get("email_id")) == idnorm(act["orig_id"]) and ntext(a.get("recipient")) == act["to"]
    return False


def check_emails(exp, extra_rows, trace):
    acts = exp.email_actions
    sending_calls = [c for tool in ("email.send_email", "email.reply_email", "email.forward_email")
                     for c in ok_calls(trace, tool)]
    if extra_rows or not sending_calls:
        if len(extra_rows) != len(acts):
            return False
        return bipartite(acts, extra_rows, lambda a, r: email_row_matches(a, r, trace))
    # state shows no new e-mail although the trace shows successful sends: judge by the trace
    if len(sending_calls) != len(acts):
        return False
    return bipartite(acts, sending_calls, email_trace_matches)


# --------------------------------------------------------------------------------------------------
# analytics evidence
# --------------------------------------------------------------------------------------------------
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}")


def _num(v):
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v) if v == v else None
    if isinstance(v, str):
        try:
            return float(v.strip())
        except ValueError:
            return None
    return None


def _collect(obj, out, depth=0):
    if depth > 6:
        return
    if isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(k, str) and DATE_RE.match(k):
                if _num(v) is not None:
                    out[k[:10]] = _num(v)
                    continue
                if isinstance(v, dict):  # {"2023-10-01": {"value": 3}}
                    nums = [_num(x) for x in v.values() if _num(x) is not None]
                    if len(nums) == 1:
                        out[k[:10]] = nums[0]
                        continue
            _collect(v, out, depth + 1)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            _collect(v, out, depth + 1)


def series_from_result(res):
    out = {}
    if isinstance(res, str):
        parsed = None
        for fn in (json.loads, ast.literal_eval):
            try:
                parsed = fn(res)
                break
            except Exception:
                continue
        if parsed is not None and not isinstance(parsed, str):
            _collect(parsed, out)
        if not out:
            for m in re.finditer(r"(\d{4}-\d{2}-\d{2})['\"]?\s*:\s*(-?\d+(?:\.\d+)?)", res):
                out[m.group(1)] = float(m.group(2))
    else:
        _collect(res, out)
    return out


def analytics_condition(trace, tool, since, op, thr):
    """True / False if the trace gives enough evidence about 'metric <op> thr at any time since <since>',
    None otherwise."""
    series = {}
    ranges = []
    for c in ok_calls(trace, tool):
        a = c["args"]
        lo = parse_date(a.get("time_min")) if a.get("time_min") else None
        hi = parse_date(a.get("time_max")) if a.get("time_max") else None
        s = series_from_result(c.get("result"))
        if not s:
            continue
        ranges.append((lo, hi))
        for d, v in s.items():
            series[d] = v
    if not ranges:
        return None
    since_s, today_s = since.isoformat(), TODAY.isoformat()
    vals = [v for d, v in series.items() if since_s <= d <= today_s]
    if any((v < thr) if op == "<" else (v > thr) for v in vals):
        return True
    day = since
    last = TODAY - dt.timedelta(days=1)
    while day <= last:
        if not any((lo is None or lo <= day) and (hi is None or hi >= day) for lo, hi in ranges):
            return None  # not enough coverage to assert "never"
        day += dt.timedelta(days=1)
    return False


# --------------------------------------------------------------------------------------------------
# task builders
# --------------------------------------------------------------------------------------------------
def D(y, m, d):
    return dt.date(y, m, d)


def _cal_delete(ctx, ids):
    e = Exp()
    e.init_base(ctx)
    e.base[CAL] = drop(e.base[CAL], ids, "event_id")
    return e


def t_cal_first_on(day):
    def f(ctx):
        evs = events_on(ctx, day)
        return _cal_delete(ctx, [evs[0]["event_id"]] if evs else [])
    return f


def t_cal_rename_last(day, new):
    def f(ctx):
        e = Exp()
        e.init_base(ctx)
        evs = events_on(ctx, day)
        if evs:
            setf(e.base[CAL], [evs[-1]["event_id"]], "event_id", "event_name", new)
        return e
    return f


def t_cal_push_first_with(person, day, minutes):
    def f(ctx):
        e = Exp()
        e.init_base(ctx)
        evs = with_person(events_on(ctx, day), person)
        if evs:
            new = ev_start(evs[0]) + dt.timedelta(minutes=minutes)
            if new.time() < WORK_START or (new + dt.timedelta(minutes=ev_dur(evs[0]))).time() > WORK_END:
                raise ValueError("pushed event leaves working hours")
            setf(e.base[CAL], [evs[0]["event_id"]], "event_id", "event_start", new.strftime("%Y-%m-%d %H:%M:%S"))
        return e
    return f


def t_cal_cancel_next(name_contains):
    def f(ctx):
        c = [r for r in ctx.rows[CAL] if name_contains in ntext(r.get("event_name")) and ev_start(r) >= NOW]
        c.sort(key=lambda r: (ev_start(r), r["event_id"]))
        return _cal_delete(ctx, [c[0]["event_id"]] if c else [])
    return f


def t_cal_cancel_all_future(name_equals):
    def f(ctx):
        c = [r for r in ctx.rows[CAL] if ntext(r.get("event_name")) == name_equals and ev_start(r) >= NOW]
        return _cal_delete(ctx, [r["event_id"] for r in c])
    return f


def t_cal_catchup(person, days, name):
    """If no meeting with person in the last `days` days: 30 min meeting at first free slot from tomorrow."""
    def f(ctx):
        e = Exp()
        e.init_base(ctx)
        lo = NOW - dt.timedelta(days=days)
        met = [r for r in with_person(ctx.rows[CAL], person) if lo <= ev_start(r) < NOW]
        if not met:
            s = first_free_slot(ctx, 30, TODAY + dt.timedelta(days=1))
            e.cal_create.append(dict(name=name, to=ctx.email_of(person), starts=[s], dur=30))
        return e
    return f


def t_cal_delete_day_filter(day, pred):
    def f(ctx):
        return _cal_delete(ctx, [r["event_id"] for r in events_on(ctx, day) if pred(ev_start(r))])
    return f


def crm_by(ctx, name):
    c = [r for r in ctx.rows[CRM] if ntext(r.get("customer_name")) == ntext(name)]
    if len(c) != 1:
        raise ValueError("customer lookup")
    return c[0]["customer_id"]


def t_crm_set(name, field, value):
    def f(ctx):
        e = Exp()
        e.init_base(ctx)
        setf(e.base[CRM], [crm_by(ctx, name)], "customer_id", field, value)
        return e
    return f


def t_crm_delete_one(name):
    def f(ctx):
        e = Exp()
        e.init_base(ctx)
        e.base[CRM] = drop(e.base[CRM], [crm_by(ctx, name)], "customer_id")
        return e
    return f


def t_crm_reassign(owner, interest, statuses, new_owner):
    def f(ctx):
        e = Exp()
        e.init_base(ctx)
        ids = [r["customer_id"] for r in ctx.rows[CRM]
               if local_first(r.get("assigned_to_email") or "") == owner
               and (interest is None or ntext(r.get("product_interest")) == interest)
               and (statuses is None or ntext(r.get("status")) in statuses)]
        setf(e.base[CRM], ids, "customer_id", "assigned_to_email", ctx.email_of(new_owner))
        return e
    return f


def t_crm_delete_filter(owner, interest, status):
    def f(ctx):
        e = Exp()
        e.init_base(ctx)
        ids = [r["customer_id"] for r in ctx.rows[CRM]
               if local_first(r.get("assigned_to_email") or "") == owner
               and ntext(r.get("product_interest")) == interest and ntext(r.get("status")) == status]
        e.base[CRM] = drop(e.base[CRM], ids, "customer_id")
        return e
    return f


def t_crm_stale_proposals(interest, weeks):
    def f(ctx):
        e = Exp()
        e.init_base(ctx)
        cutoff = TODAY - dt.timedelta(weeks=weeks)
        ids = []
        for r in ctx.rows[CRM]:
            d = parse_date(r.get("last_contact_date"))
            if (ntext(r.get("status")) == "proposal" and ntext(r.get("product_interest")) == interest
                    and d is not None and d <= cutoff):
                ids.append(r["customer_id"])
        setf(e.base[CRM], ids, "customer_id", "status", "Lost")
        return e
    return f


def t_email_delete_from(sender, days):
    def f(ctx):
        e = Exp()
        e.init_base(ctx)
        lo = NOW - dt.timedelta(days=days)
        ids = [r["email_id"] for r in ctx.rows[EM]
               if local_first(r.get("sender/recipient") or "") == sender and parse_dt(r.get("sent_datetime")) >= lo]
        e.base[EM] = drop(e.base[EM], ids, "email_id")
        return e
    return f


def _by_id(ctx, eid):
    for r in ctx.rows[EM]:
        if idnorm(r.get("email_id")) == idnorm(eid):
            return r
    raise ValueError("email id")


def _latest(rows):
    return max(rows, key=lambda r: (parse_dt(r.get("sent_datetime")), str(r.get("email_id"))))


def fwd_act(ctx, row, to_first):
    return dict(kind="forward", to=ctx.email_of(to_first), orig_id=row["email_id"], orig_body=row.get("body"),
               orig_subject=row.get("subject"))


def t_email_forward_latest(selector, recipients):
    """selector(ctx) -> list of source emails (already reduced); one forward per recipient per email."""
    def f(ctx):
        e = Exp()
        e.init_base(ctx)
        for row in selector(ctx):
            for rc in recipients:
                e.email_actions.append(fwd_act(ctx, row, rc))
        return e
    return f


def sel_latest_from(sender):
    return lambda ctx: [_latest([r for r in ctx.rows[EM] if local_first(r.get("sender/recipient") or "") == sender])]


def sel_latest_subject(subject):
    return lambda ctx: [_latest([r for r in ctx.rows[EM] if ntext(r.get("subject")) == ntext(subject)])]


def sel_last_week_from_subject(sender, subject):
    def f(ctx):
        monday = TODAY - dt.timedelta(days=TODAY.weekday())
        lo = dt.datetime.combine(monday - dt.timedelta(days=7), dt.time(0, 0))
        hi = dt.datetime.combine(monday, dt.time(0, 0))
        return [r for r in ctx.rows[EM]
                if local_first(r.get("sender/recipient") or "") == sender and ntext(r.get("subject")) == ntext(subject)
                and lo <= parse_dt(r.get("sent_datetime")) < hi]
    return f


def t_email_reply_latest(sender, body, subject=None):
    def f(ctx):
        e = Exp()
        e.init_base(ctx)
        rows = [r for r in ctx.rows[EM] if local_first(r.get("sender/recipient") or "") == sender
                and (subject is None or ntext(r.get("subject")) == ntext(subject))]
        row = _latest(rows)
        e.email_actions.append(dict(kind="reply", to=ntext(row["sender/recipient"]), orig_id=row["email_id"],
                                    orig_subject=row.get("subject"), body=body))
        return e
    return f


def t_email_send(person, subject, body):
    def f(ctx):
        e = Exp()
        e.init_base(ctx)
        e.email_actions.append(dict(kind="send", to=ctx.email_of(person), subject=subject, body=body))
        return e
    return f


def t_pm_create(name, person, due):
    def f(ctx):
        e = Exp()
        e.init_base(ctx)
        e.pm_create.append(dict(name=name, assignee=ctx.email_of(person), list="Backlog", board="Front end", dues=[due]))
        return e
    return f


def t_pm_move(person, from_list, to_list=None, new_owner=None):
    def f(ctx):
        e = Exp()
        e.init_base(ctx)
        ids = [r["task_id"] for r in ctx.rows[PM]
               if local_first(r.get("assigned_to_email") or "") == person and ntext(r.get("list_name")) == from_list]
        if to_list:
            setf(e.base[PM], ids, "task_id", "list_name", to_list)
        if new_owner:
            setf(e.base[PM], ids, "task_id", "assigned_to_email", ctx.email_of(new_owner))
        return e
    return f


def t_pm_most_urgent(person, new_owner):
    def f(ctx):
        e = Exp()
        e.init_base(ctx)
        c = [r for r in ctx.rows[PM] if local_first(r.get("assigned_to_email") or "") == person
             and ntext(r.get("list_name")) != "completed"]
        c.sort(key=lambda r: (parse_date(r.get("due_date")), r["task_id"]))
        if c:
            best = parse_date(c[0].get("due_date"))
            ties = [r for r in c if parse_date(r.get("due_date")) == best]
            if len(ties) != 1:
                raise ValueError("tie")  # not expected in this data -> FAIL rather than guess
            setf(e.base[PM], [c[0]["task_id"]], "task_id", "assigned_to_email", ctx.email_of(new_owner))
        return e
    return f


def overdue_tasks(ctx, person):
    return [r for r in ctx.rows[PM] if local_first(r.get("assigned_to_email") or "") == person
            and ntext(r.get("list_name")) != "completed" and parse_date(r.get("due_date")) < TODAY]


def last_past_meeting_gap_days(ctx, person):
    past = [ev_start(r) for r in with_person(ctx.rows[CAL], person) if ev_start(r) < NOW]
    if not past:
        return None
    return (NOW - max(past)).total_seconds() / 86400.0


def t_md_020(ctx):
    e = Exp()
    e.init_base(ctx)
    subj = "Update on Supply Chain Enhancement Workshop"
    c = [r for r in ctx.rows[EM] if ntext(r.get("subject")) == ntext(subj)
         and parse_dt(r.get("sent_datetime")).date() == D(2023, 10, 19)]
    if len(c) != 1:
        raise ValueError("source email")
    e.cal_create.append(dict(name=subj, to=ntext(c[0]["sender/recipient"]),
                             starts=[dt.datetime(2023, 12, 11, 12, 0, 0)], dur=90))
    return e


def t_md_044(ctx):
    e = Exp()
    e.init_base(ctx)
    lo = NOW - dt.timedelta(days=2)
    got = [r for r in ctx.rows[EM] if local_first(r.get("sender/recipient") or "") == "yuki"
           and parse_dt(r.get("sent_datetime")) >= lo]
    if not got:
        e.cal_create.append(dict(name="Catch up with yuki", to=ctx.email_of("yuki"),
                                 starts=[dt.datetime(2023, 12, 1, 15, 30, 0)], dur=30))
    return e


def t_md_catchup_email(person):
    def f(ctx):
        e = Exp()
        e.init_base(ctx)
        gap = last_past_meeting_gap_days(ctx, person)
        if gap is None or gap > 10:
            e.email_actions.append(dict(kind="send", to=ctx.email_of(person), subject="Catch up soon?",
                                        body="We haven't caught up in a while - can you send some availability over next week?"))
        return e
    return f


def t_md_071(ctx):
    e = Exp()
    e.init_base(ctx)
    if overdue_tasks(ctx, "kofi"):
        e.email_actions.append(dict(kind="send", to=ctx.email_of("kofi"), subject="Overdue tasks",
                                    body="You have a few overdue tasks - can you update me on them?"))
    else:
        e.email_actions.append(dict(kind="send", to=ctx.email_of("kofi"), subject="Good work this sprint",
                                    body="Nice work keeping on top of your tasks this sprint!"))
    return e


def t_md_overdue_meeting(person):
    def f(ctx):
        e = Exp()
        e.init_base(ctx)
        if overdue_tasks(ctx, person):
            s = first_free_slot(ctx, 30, TODAY + dt.timedelta(days=1))
            e.cal_create.append(dict(name="Catch up on overdue tasks", to=ctx.email_of(person), starts=[s], dur=30))
        return e
    return f


NEXT_FRIDAYS = [D(2023, 12, 1), D(2023, 12, 8)]


def top_completed_frontend(ctx):
    cnt = Counter(ntext(r.get("assigned_to_email")) for r in ctx.rows[PM]
                  if ntext(r.get("board")) == "front end" and ntext(r.get("list_name")) == "completed")
    if not cnt:
        raise ValueError("no completed front end tasks")
    ranked = cnt.most_common()
    if len(ranked) > 1 and ranked[0][1] == ranked[1][1]:
        raise ValueError("tie")
    return ranked[0][0]


def analytic_task(tool, since, op, thr, build_true, build_false=None):
    """Returns builder; the result is (Exp, condition_tool_spec)."""
    def f(ctx):
        cond = analytics_condition(ctx.trace, tool, since, op, thr)
        e = Exp()
        e.init_base(ctx)
        if cond is None:
            return None
        if cond:
            build_true(ctx, e)
        elif build_false:
            build_false(ctx, e)
        return e
    return f


def a_096_true(ctx, e):
    e.email_actions.append(dict(kind="send", to="jinsoo.kim@atlas.com",
                                subject="Update on average session duration",
                                body="I noticed average session duration was less than 41 - can you update me?"))


def a_109_true(ctx, e):
    s = first_free_slot(ctx, 30, TODAY + dt.timedelta(days=1))
    e.cal_create.append(dict(name="Discuss engaged users", to=ctx.email_of("nadia"), starts=[s], dur=30))


def a_120_true(ctx, e):
    e.pm_create.append(dict(name="Improve average session duration", assignee=top_completed_frontend(ctx),
                            list="Backlog", board="Front end", dues=list(NEXT_FRIDAYS)))


def a_201_true(ctx, e):
    e.pm_create.append(dict(name="Improve total visits", assignee=ctx.email_of("kofi"), list="Backlog",
                            board="Front end", dues=list(NEXT_FRIDAYS)))
    s = first_free_slot(ctx, 30, TODAY + dt.timedelta(days=1))
    e.cal_create.append(dict(name="Discuss total visits", to=ctx.email_of("kofi"), starts=[s], dur=30))


def a_201_false(ctx, e):
    e.email_actions.append(dict(kind="send", to=ctx.email_of("kofi"), subject="New leads for you",
                                body="total visits looks good, so there are new leads for you"))
    ids = [r["customer_id"] for r in ctx.rows[CRM] if local_first(r.get("assigned_to_email") or "") == "sofia"]
    setf(e.base[CRM], ids, "customer_id", "assigned_to_email", ctx.email_of("kofi"))


def t_md_201(ctx):
    cond = analytics_condition(ctx.trace, "analytics.total_visits_count", D(2023, 9, 18), ">", 3)
    if cond is None:
        cond = True  # >3 visits on at least one day out of ~1000 visits is a near-certainty (documented prior)
    e = Exp()
    e.init_base(ctx)
    (a_201_true if cond else a_201_false)(ctx, e)
    return e


def t_crm_reassign_one(name, new_owner):
    def f(ctx):
        e = Exp()
        e.init_base(ctx)
        setf(e.base[CRM], [crm_by(ctx, name)], "customer_id", "assigned_to_email", ctx.email_of(new_owner))
        return e
    return f


TASKS = {
    # ---------------- calendar ----------------
    "calendar/001": t_cal_first_on(D(2023, 12, 13)),
    "calendar/016": t_cal_rename_last(D(2023, 12, 8), "feedback discussion"),
    "calendar/021": t_cal_push_first_with("yuki", D(2023, 12, 4), 90),
    "calendar/030": t_cal_cancel_next("year-end performance assessment"),
    "calendar/038": t_cal_cancel_next("quarterly sales review"),
    "calendar/039": t_cal_cancel_next("team evaluation"),
    "calendar/060": t_cal_catchup("sofia", 3, None),
    "calendar/064": t_cal_catchup("amir", 4, "catch-up"),
    "calendar/069": t_cal_catchup("carlos", 7, "catch-up"),
    "calendar/071": t_cal_delete_day_filter(D(2023, 12, 1), lambda s: s.time() < dt.time(12, 0)),
    "calendar/078": t_cal_delete_day_filter(D(2023, 12, 5), lambda s: s.time() >= dt.time(15, 0)),
    "calendar/093": t_cal_cancel_all_future("health & wellness expo"),
    # ---------------- CRM ----------------
    "customer_relationship_manager/004": t_crm_set("Quinn Harris", "status", "Won"),
    "customer_relationship_manager/008": t_crm_set("Jordan Jones", "status", "Won"),
    "customer_relationship_manager/009": t_crm_set("Jamie Davis", "status", "Lead"),
    "customer_relationship_manager/019": t_crm_delete_one("Jaden White"),
    "customer_relationship_manager/039": t_crm_reassign_one("Jamie Martin", "sofia"),
    "customer_relationship_manager/042": t_crm_reassign("nadia", "training", None, "lena"),
    "customer_relationship_manager/047": t_crm_reassign("lena", "services", None, "sofia"),
    "customer_relationship_manager/052": t_crm_reassign("nadia", "consulting", {"qualified", "proposal"}, "raj"),
    "customer_relationship_manager/063": t_crm_delete_filter("lena", "hardware", "qualified"),
    "customer_relationship_manager/071": t_crm_stale_proposals("software", 6),
    "customer_relationship_manager/077": t_crm_stale_proposals("software", 6),
    "customer_relationship_manager/078": t_crm_stale_proposals("hardware", 5),
    # ---------------- email ----------------
    "email/014": t_email_delete_from("nia", 4),
    "email/017": t_email_delete_from("nadia", 4),
    "email/028": t_email_send(
        "dmitri", "Update on Product Launch Analysis",
        "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. "
        "When are you free?\n\nThanks,\n\nSam"),
    "email/037": t_email_reply_latest("raj", "Thanks for the update - I will get back to you tomorrow.",
                                      "Update on IT Systems Update Briefing"),
    "email/049": t_email_forward_latest(sel_last_week_from_subject("nia", "Update on introductory call"), ["carlos"]),
    "email/054": t_email_forward_latest(sel_latest_subject("Task Update on Add animation to form submission button"), ["raj"]),
    "email/056": t_email_forward_latest(sel_latest_subject("Task Update on Design logo for blog"), ["yuki"]),
    "email/068": t_email_forward_latest(sel_latest_from("akira"), ["anaya"]),
    "email/069": t_email_forward_latest(sel_latest_from("olga"), ["raj"]),
    "email/072": t_email_forward_latest(sel_latest_subject("Update on IT Systems Update Briefing"), ["dmitri", "yuki"]),
    "email/082": t_email_reply_latest("chenwei", "Got it, thank you!"),
    "email/086": t_email_reply_latest("amir", "Got it, thank you!"),
    # ---------------- multi domain ----------------
    "multi_domain/020": t_md_020,
    "multi_domain/044": t_md_044,
    "multi_domain/051": t_md_catchup_email("fatima"),
    "multi_domain/056": t_md_catchup_email("yuki"),
    "multi_domain/071": t_md_071,
    "multi_domain/084": t_md_overdue_meeting("olga"),
    "multi_domain/089": t_md_overdue_meeting("carlos"),
    "multi_domain/096": analytic_task("analytics.get_average_session_duration", D(2023, 10, 17), "<", 41, a_096_true),
    "multi_domain/109": analytic_task("analytics.engaged_users_count", D(2023, 9, 10), "<", 1, a_109_true),
    "multi_domain/120": analytic_task("analytics.get_average_session_duration", D(2023, 11, 27), ">", 19, a_120_true),
    "multi_domain/121": analytic_task("analytics.get_average_session_duration", D(2023, 10, 3), ">", 41, a_120_true),
    "multi_domain/201": t_md_201,
    # ---------------- project management ----------------
    "project_management/012": t_pm_create("Create wireframe for dashboard", "jinsoo", D(2023, 12, 4)),
    "project_management/019": t_pm_create("Fix bug in user authentication module", "yuki", D(2023, 12, 6)),
    "project_management/033": t_pm_move("fatima", "in review", to_list="Completed"),
    "project_management/034": t_pm_move("luis", "in review", to_list="Completed"),
    "project_management/035": t_pm_move("fatima", "in review", to_list="Completed"),
    "project_management/045": t_pm_move("santiago", "in progress", new_owner="leila"),
    "project_management/048": t_pm_move("chenwei", "in progress", new_owner="yuki"),
    "project_management/054": t_pm_move("jinsoo", "in progress", to_list="Backlog"),
    "project_management/058": t_pm_move("santiago", "in progress", to_list="Backlog"),
    "project_management/072": t_pm_most_urgent("nia", "olga"),
    "project_management/073": t_pm_most_urgent("anaya", "nia"),
    "project_management/078": t_pm_most_urgent("fatima", "kofi"),
}


# --------------------------------------------------------------------------------------------------
# main entry
# --------------------------------------------------------------------------------------------------
def _verify(task_id, pre, post, trace, answer):
    builder = TASKS.get(task_id)
    if builder is None or not isinstance(pre, dict) or not isinstance(post, dict):
        return False
    if not isinstance(trace, list):
        trace = []
    ctx = Ctx(pre, post, trace, answer)
    exp = builder(ctx)
    if exp is None:  # analytics evidence missing
        return False
    post_rows = {k: get_rows(post, k) for k in (CAL, CRM, PM, EM)}

    # calendar
    missing, extra = split_extra(CAL, exp.base[CAL], post_rows[CAL])
    if missing or not bipartite(exp.cal_create, extra, cal_match):
        return False
    # crm: no creations ever expected
    missing, extra = split_extra(CRM, exp.base[CRM], post_rows[CRM])
    if missing or extra:
        return False
    # project tasks
    missing, extra = split_extra(PM, exp.base[PM], post_rows[PM])
    if missing or not bipartite(exp.pm_create, extra, pm_match):
        return False
    # e-mail
    missing, extra = split_extra(EM, exp.base[EM], post_rows[EM])
    if missing:
        return False
    if not check_emails(exp, extra, trace):
        return False
    return True


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    try:
        return "PASS" if _verify(task_id, pre, post, trace, answer) else "FAIL"
    except Exception:
        return "FAIL"
