"""Verifier for the workplace tool-use evaluation (calendar / CRM / email / project management).

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

Design
------
* The expected end state of every task is *computed from the pre state* (never hard-coded), so the
  verifier keeps working if the pre state is modified.  Only the task parameters (names, dates, ...)
  that are written in the user request are encoded here.
* The post state is compared with the expected state table by table (calendar, CRM, emails, tasks).
  Anything that is not asked for (extra rows, extra deletions, changed fields) fails the episode.
  Row ids are ignored (delete + re-create with identical content is accepted).
* Analytics data is not part of the state (only a hash), so for the five analytics-conditional
  tasks the truth of the condition is read from the agent's own successful analytics calls in the
  trace (see DECISIONS.md).
* Standard library only, deterministic, never raises (returns "FAIL" on any problem).
"""

import ast
import json
import re
from collections import Counter
from datetime import date, datetime, timedelta

NOW = datetime(2023, 11, 30, 0, 0, 0)
TODAY = NOW.date()
TOMORROW = TODAY + timedelta(days=1)

TABLE_ID = {
    "calendar_events": "event_id",
    "crm_data": "customer_id",
    "emails": "email_id",
    "project_tasks": "task_id",
}


# --------------------------------------------------------------------------- normalisation helpers
def norm_text(s):
    if s is None:
        return ""
    s = str(s)
    s = s.replace("\\n", " ").replace("\\t", " ")
    for a, b in (("’", "'"), ("‘", "'"), ("“", '"'), ("”", '"'),
                 ("–", "-"), ("—", "-"), (" ", " ")):
        s = s.replace(a, b)
    s = re.sub(r"\s+", " ", s).strip()
    return s.casefold()


def norm_body(s):
    s = norm_text(s)
    return s.rstrip(" .!")


def norm_email(s):
    return "" if s is None else str(s).strip().lower()


def norm_id(s):
    s = "" if s is None else str(s).strip()
    if s.isdigit():
        return s.zfill(8)
    return s


def parse_dt(s):
    s = str(s).strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M",
                "%Y-%m-%d"):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            pass
    raise ValueError("bad datetime %r" % (s,))


def canon_dt(s):
    try:
        return parse_dt(s).strftime("%Y-%m-%d %H:%M:%S")
    except Exception:
        return norm_text(s)


def canon_date(s):
    s = "" if s is None else str(s).strip()
    m = re.match(r"^(\d{4}-\d{2}-\d{2})", s)
    return m.group(1) if m else norm_text(s)


def canon_int(s):
    try:
        return str(int(float(str(s).strip())))
    except Exception:
        return norm_text(s)


def canon_plain(s):
    return "" if s is None else norm_text(s)


# --------------------------------------------------------------------------- table loading
def _as_row(item, columns):
    if isinstance(item, dict):
        return dict(item)
    if isinstance(item, (list, tuple)) and columns and len(item) == len(columns):
        return dict(zip(columns, item))
    return None


def load_table(state, tname):
    """-> list of (id, row dict) for non-deleted rows (seed rows + new rows)."""
    t = state[tname]
    idcol = TABLE_ID[tname]
    out = []
    if isinstance(t, list):
        raw_seed, raw_new, columns = t, [], None
    else:
        raw_seed = t.get("seed", {}) if "seed" in t else {}
        raw_new = t.get("new", []) or []
        columns = t.get("columns")
        if "seed" not in t and "new" not in t:
            raw_seed = {k: v for k, v in t.items() if isinstance(v, dict)}
    if isinstance(raw_seed, dict):
        seed_items = list(raw_seed.items())
    else:
        seed_items = [(None, r) for r in raw_seed]
    for k, r in seed_items:
        row = _as_row(r, columns)
        if row is None:
            continue
        rid = norm_id(row.get(idcol, k))
        row[idcol] = rid
        out.append((rid, row))
    n = 0
    for r in raw_new:
        row = _as_row(r, columns)
        if row is None:
            continue
        n += 1
        rid = norm_id(row.get(idcol)) if row.get(idcol) not in (None, "") else "new%d" % n
        row[idcol] = rid
        out.append((rid, row))
    return out


class Pre(object):
    def __init__(self, state):
        self.events = [r for _, r in load_table(state, "calendar_events")]
        self.crm = [r for _, r in load_table(state, "crm_data")]
        self.emails = [r for _, r in load_table(state, "emails")]
        self.tasks = [r for _, r in load_table(state, "project_tasks")]
        self._addr = None

    def address(self, name):
        if self._addr is None:
            s = set()
            for r in self.emails:
                s.add(norm_email(r.get("sender/recipient")))
            for r in self.events:
                s.add(norm_email(r.get("participant_email")))
            for r in self.crm:
                s.add(norm_email(r.get("assigned_to_email")))
            for r in self.tasks:
                s.add(norm_email(r.get("assigned_to_email")))
            self._addr = sorted(x for x in s if "@" in x)
        name = name.lower()
        hits = [a for a in self._addr if a.split("@")[0].split(".")[0] == name]
        if len(hits) != 1:
            raise ValueError("cannot resolve %s" % name)
        return hits[0]


# --------------------------------------------------------------------------- canonical rows
def canon_event(r, ignore_name=False):
    return (
        "*" if ignore_name else canon_plain(r.get("event_name")),
        norm_email(r.get("participant_email")),
        canon_dt(r.get("event_start")),
        canon_int(r.get("duration")),
    )


def canon_crm(r):
    return (
        canon_plain(r.get("customer_name")),
        norm_email(r.get("assigned_to_email")),
        norm_email(r.get("customer_email")),
        canon_plain(r.get("customer_phone")),
        canon_date(r.get("last_contact_date")) if r.get("last_contact_date") else "",
        canon_plain(r.get("product_interest")),
        canon_plain(r.get("status")),
        canon_date(r.get("follow_up_by")) if r.get("follow_up_by") else "",
        canon_plain(r.get("notes")),
    )


def canon_task(r):
    return (
        canon_plain(r.get("task_name")),
        norm_email(r.get("assigned_to_email")),
        canon_plain(r.get("list_name")),
        canon_date(r.get("due_date")),
        canon_plain(r.get("board")),
    )


def raw_email_key(r):
    return tuple("" if r.get(k) is None else str(r.get(k))
                 for k in ("inbox/outbox", "sender/recipient", "subject", "sent_datetime", "body"))


# --------------------------------------------------------------------------- expectation container
class Exp(object):
    def __init__(self):
        self.ev_del = set()
        self.ev_upd = {}
        self.ev_new = []
        self.ev_ignore_name = False
        self.crm_del = set()
        self.crm_upd = {}
        self.crm_new = []
        self.pt_del = set()
        self.pt_upd = {}
        self.pt_new = []
        self.em_del = set()
        self.em_new = []  # list of matcher specs (dicts)


def ev_dict(name, email, start, duration):
    if isinstance(start, datetime):
        start = start.strftime("%Y-%m-%d %H:%M:%S")
    return {"event_name": name, "participant_email": email, "event_start": start,
            "duration": str(duration)}


def task_dict(name, email, list_name, due, board):
    if isinstance(due, date):
        due = due.isoformat()
    return {"task_name": name, "assigned_to_email": email, "list_name": list_name,
            "due_date": due, "board": board}


def send_spec(to, subject, body):
    return {"kind": "send", "to": norm_email(to), "subject": subject, "body": body}


def fwd_spec(to, src):
    return {"kind": "forward", "to": norm_email(to), "src": src}


def reply_spec(src, body):
    return {"kind": "reply", "src": src, "body": body}


# --------------------------------------------------------------------------- selectors on the pre state
def ev_start(r):
    return parse_dt(r["event_start"])


def ev_end(r):
    return ev_start(r) + timedelta(minutes=int(float(r["duration"])))


def em_dt(r):
    return parse_dt(r["sent_datetime"])


def events_on(P, day):
    return sorted([r for r in P.events if ev_start(r).date() == day], key=ev_start)


def first_free_slot(P, dur_min, start_day=TOMORROW):
    """Earliest start (09:00-18:00 window, no overlap with any existing event) from start_day on."""
    for k in range(0, 60):
        day = start_day + timedelta(days=k)
        if day.weekday() >= 5:
            continue
        evs = [(ev_start(r), ev_end(r)) for r in events_on(P, day)]
        lo = datetime(day.year, day.month, day.day, 9, 0)
        hi = datetime(day.year, day.month, day.day, 18, 0)
        cands = sorted(set([lo] + [e for _, e in evs if e >= lo]))
        for c in cands:
            e = c + timedelta(minutes=dur_min)
            if c < lo or e > hi:
                continue
            if all(e <= s or c >= en for s, en in evs):
                return c
    raise ValueError("no free slot")


def met_within(P, email, days):
    lo = NOW - timedelta(days=days)
    return any(norm_email(r["participant_email"]) == email and lo <= ev_start(r) <= NOW
               for r in P.events)


def emails_from(P, email, subject=None):
    out = []
    for r in P.emails:
        if norm_email(r.get("sender/recipient")) != email:
            continue
        if subject is not None and norm_text(r.get("subject")) != norm_text(subject):
            continue
        out.append(r)
    return sorted(out, key=em_dt)


def latest(rows):
    if not rows:
        raise ValueError("no rows")
    return sorted(rows, key=em_dt)[-1]


def crm_by_name(P, name):
    hits = [r for r in P.crm if canon_plain(r["customer_name"]) == norm_text(name)]
    if len(hits) != 1:
        raise ValueError("customer %s" % name)
    return hits[0]


def open_task(r):
    return canon_plain(r.get("list_name")) != "completed"


def overdue_tasks(P, email):
    return [r for r in P.tasks
            if norm_email(r["assigned_to_email"]) == email and open_task(r)
            and parse_dt(r["due_date"]).date() < TODAY]


# --------------------------------------------------------------------------- task expectations
def x_cal_delete_ids(ids):
    e = Exp()
    e.ev_del = set(ids)
    return e


def exp_c001(P, ctx):
    day = events_on(P, date(2023, 12, 13))
    return x_cal_delete_ids([day[0]["event_id"]])


def exp_c016(P, ctx):
    day = events_on(P, date(2023, 12, 8))
    e = Exp()
    e.ev_upd[day[-1]["event_id"]] = {"event_name": "feedback discussion"}
    return e


def exp_c021(P, ctx):
    yuki = P.address("yuki")
    day = [r for r in events_on(P, date(2023, 12, 4)) if norm_email(r["participant_email"]) == yuki]
    r = day[0]
    new_start = ev_start(r) + timedelta(minutes=90)
    e = Exp()
    e.ev_upd[r["event_id"]] = {"event_start": new_start.strftime("%Y-%m-%d %H:%M:%S")}
    return e


def make_cancel_next(name):
    def f(P, ctx):
        cands = [r for r in P.events if norm_text(r["event_name"]) == norm_text(name)
                 and ev_start(r) >= NOW]
        cands.sort(key=ev_start)
        return x_cal_delete_ids([cands[0]["event_id"]])
    return f


def make_catchup(who, days, name):
    def f(P, ctx):
        email = P.address(who)
        e = Exp()
        if met_within(P, email, days):
            return e
        slot = first_free_slot(P, 30)
        e.ev_new.append(ev_dict(name or "*", email, slot, 30))
        if name is None:
            e.ev_ignore_name = True
        return e
    return f


def exp_c071(P, ctx):
    day = events_on(P, date(2023, 12, 1))
    cut = datetime(2023, 12, 1, 12, 0)
    return x_cal_delete_ids([r["event_id"] for r in day if ev_start(r) < cut])


def exp_c078(P, ctx):
    day = events_on(P, date(2023, 12, 5))
    cut = datetime(2023, 12, 5, 15, 0)
    return x_cal_delete_ids([r["event_id"] for r in day if ev_start(r) >= cut])


def exp_c093(P, ctx):
    return x_cal_delete_ids([r["event_id"] for r in P.events
                             if norm_text(r["event_name"]) == "health & wellness expo"
                             and ev_start(r) >= NOW])


# ---- CRM
def make_crm_update_name(name, field, value):
    def f(P, ctx):
        r = crm_by_name(P, name)
        e = Exp()
        e.crm_upd[r["customer_id"]] = {field: value}
        return e
    return f


def make_crm_reassign_name(name, to):
    def f(P, ctx):
        r = crm_by_name(P, name)
        e = Exp()
        e.crm_upd[r["customer_id"]] = {"assigned_to_email": P.address(to)}
        return e
    return f


def exp_crm019(P, ctx):
    r = crm_by_name(P, "Jaden White")
    e = Exp()
    e.crm_del.add(r["customer_id"])
    return e


def crm_select(P, owner, interest=None, statuses=None):
    owner = P.address(owner)
    out = []
    for r in P.crm:
        if norm_email(r["assigned_to_email"]) != owner:
            continue
        if interest and canon_plain(r["product_interest"]) != norm_text(interest):
            continue
        if statuses and canon_plain(r["status"]) not in [norm_text(s) for s in statuses]:
            continue
        out.append(r)
    return out


def make_crm_reassign_bulk(owner, to, interest=None, statuses=None):
    def f(P, ctx):
        e = Exp()
        dest = P.address(to)
        for r in crm_select(P, owner, interest, statuses):
            e.crm_upd[r["customer_id"]] = {"assigned_to_email": dest}
        return e
    return f


def exp_crm063(P, ctx):
    e = Exp()
    for r in crm_select(P, "lena", "Hardware", ["Qualified"]):
        e.crm_del.add(r["customer_id"])
    return e


def make_crm_stale(interest, weeks):
    def f(P, ctx):
        cutoff = TODAY - timedelta(days=7 * weeks)
        e = Exp()
        for r in P.crm:
            if canon_plain(r["status"]) != "proposal":
                continue
            if canon_plain(r["product_interest"]) != norm_text(interest):
                continue
            if parse_dt(r["last_contact_date"]).date() <= cutoff:
                e.crm_upd[r["customer_id"]] = {"status": "Lost"}
        return e
    return f


# ---- email
def exp_e_delete_from(who, days):
    def f(P, ctx):
        email = P.address(who)
        lo = NOW - timedelta(days=days)
        e = Exp()
        for r in emails_from(P, email):
            if em_dt(r) >= lo:
                e.em_del.add(r["email_id"])
        return e
    return f


def exp_e028(P, ctx):
    e = Exp()
    e.em_new.append(send_spec(
        P.address("dmitri"), "Update on Product Launch Analysis",
        "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. "
        "When are you free?\n\nThanks,\n\nSam"))
    return e


def make_reply_latest(sender, body, subject=None):
    def f(P, ctx):
        src = latest(emails_from(P, P.address(sender), subject))
        e = Exp()
        e.em_new.append(reply_spec(src, body))
        return e
    return f


def exp_e049(P, ctx):
    nia = P.address("nia")
    lo = datetime(2023, 11, 20)  # previous calendar week (Mon 20 - Sun 26)
    hi = datetime(2023, 11, 27)
    srcs = [r for r in emails_from(P, nia, "Update on introductory call") if lo <= em_dt(r) < hi]
    e = Exp()
    for s in srcs:
        e.em_new.append(fwd_spec(P.address("carlos"), s))
    return e


def make_forward_latest(to_names, sender=None, subject=None):
    def f(P, ctx):
        if sender:
            rows = emails_from(P, P.address(sender), subject)
        else:
            rows = [r for r in P.emails if norm_text(r["subject"]) == norm_text(subject)]
        src = latest(rows)
        e = Exp()
        for n in to_names:
            e.em_new.append(fwd_spec(P.address(n), src))
        return e
    return f


# ---- multi domain
def exp_m020(P, ctx):
    subj = "Update on Supply Chain Enhancement Workshop"
    rows = [r for r in P.emails if norm_text(r["subject"]) == norm_text(subj)
            and em_dt(r).date() == date(2023, 10, 19)]
    if len(rows) != 1:
        raise ValueError("source email")
    e = Exp()
    e.ev_new.append(ev_dict(subj, norm_email(rows[0]["sender/recipient"]),
                            datetime(2023, 12, 11, 12, 0), 90))
    return e


def exp_m044(P, ctx):
    yuki = P.address("yuki")
    lo = NOW - timedelta(days=2)
    hi = datetime(2023, 12, 1)
    e = Exp()
    if any(lo <= em_dt(r) < hi for r in emails_from(P, yuki)):
        return e
    e.ev_new.append(ev_dict("Catch up with yuki", yuki, datetime(2023, 12, 1, 15, 30), 30))
    return e


def make_haven_t_met(who):
    def f(P, ctx):
        email = P.address(who)
        past = [ev_start(r) for r in P.events
                if norm_email(r["participant_email"]) == email and ev_start(r) <= NOW]
        e = Exp()
        if past and (NOW - max(past)) <= timedelta(days=10):
            return e
        e.em_new.append(send_spec(
            email, "Catch up soon?",
            "We haven't caught up in a while - can you send some availability over next week?"))
        return e
    return f


def exp_m071(P, ctx):
    kofi = P.address("kofi")
    e = Exp()
    if overdue_tasks(P, kofi):
        e.em_new.append(send_spec(kofi, "Overdue tasks",
                                  "You have a few overdue tasks - can you update me on them?"))
    else:
        e.em_new.append(send_spec(kofi, "Good work this sprint",
                                  "Nice work keeping on top of your tasks this sprint!"))
    return e


def make_overdue_meeting(who):
    def f(P, ctx):
        email = P.address(who)
        e = Exp()
        if overdue_tasks(P, email):
            e.ev_new.append(ev_dict("Catch up on overdue tasks", email, first_free_slot(P, 30), 30))
        return e
    return f


# ---- analytics-conditional tasks
ANALYTICS = {
    # task: (tool, since, predicate)
    "multi_domain/096": ("get_average_session_duration", date(2023, 10, 17), lambda v: v < 41),
    "multi_domain/109": ("engaged_users_count", date(2023, 9, 10), lambda v: v < 1),
    "multi_domain/120": ("get_average_session_duration", date(2023, 11, 27), lambda v: v > 19),
    "multi_domain/121": ("get_average_session_duration", date(2023, 10, 3), lambda v: v > 41),
    "multi_domain/201": ("total_visits_count", date(2023, 9, 18), lambda v: v > 3),
}

_DATE_VAL = re.compile(r"(\d{4}-\d{2}-\d{2})(?:[ T][0-9:]+)?\W{0,4}\s*[:=]\s*[\"']?(-?\d+(?:\.\d+)?)")


def extract_date_values(obj, out=None, depth=0):
    """Collect {date: value} pairs from an arbitrary (possibly stringified) tool result."""
    if out is None:
        out = {}
    if depth > 6 or obj is None:
        return out
    if isinstance(obj, str):
        parsed = None
        try:
            parsed = json.loads(obj)
        except Exception:
            try:
                parsed = ast.literal_eval(obj)
            except Exception:
                parsed = None
        if isinstance(parsed, (dict, list)):
            return extract_date_values(parsed, out, depth + 1)
        for m in _DATE_VAL.finditer(obj):
            try:
                out[m.group(1)] = float(m.group(2))
            except Exception:
                pass
        return out
    if isinstance(obj, dict):
        for k, v in obj.items():
            ks = str(k)
            if re.match(r"^\d{4}-\d{2}-\d{2}", ks) and not isinstance(v, (dict, list)):
                try:
                    out[ks[:10]] = float(v)
                    continue
                except Exception:
                    pass
            extract_date_values(v, out, depth + 1)
        return out
    if isinstance(obj, (list, tuple)):
        for v in obj:
            extract_date_values(v, out, depth + 1)
    return out


def _to_date(s, default):
    try:
        return date.fromisoformat(canon_date(s)) if s else default
    except Exception:
        return None


def analytics_truth(trace, tool, since, pred):
    """True / False / None(unknown) from the agent's own successful analytics calls.

    True  : some observed day in [since, today] satisfies the predicate.
    False : the queried ranges fully cover [since, today] and no observed day satisfies it.
    None  : not enough evidence in the trace.
    """
    values = {}
    intervals = []
    for t in trace or []:
        if not isinstance(t, dict) or not t.get("ok"):
            continue
        name = str(t.get("tool", ""))
        if not name.startswith("analytics.") or name.split(".")[-1] != tool:
            continue
        args = t.get("args") if isinstance(t.get("args"), dict) else {}
        res = t.get("result")
        if res is None:
            continue
        got = extract_date_values(res)
        if not got and not isinstance(res, (dict, list)):
            continue  # unparseable result: no information
        for d, v in got.items():
            values[d] = v
        lo = _to_date(args.get("time_min"), date.min)
        hi = _to_date(args.get("time_max"), date.max)
        if lo is not None and hi is not None:
            intervals.append((lo, hi))
    s, today = since.isoformat(), TODAY.isoformat()
    for d, v in values.items():
        if s <= d <= today and pred(v):
            return True
    covered_until = since - timedelta(days=1)
    for lo, hi in sorted(intervals):
        if lo > covered_until + timedelta(days=1):
            break
        if hi > covered_until:
            covered_until = hi
    return False if covered_until >= TODAY else None


def then_exp_096(P):
    e = Exp()
    e.em_new.append(send_spec(
        P.address("jinsoo"), "Update on average session duration",
        "I noticed average session duration was less than 41 - can you update me?"))
    return e


def then_exp_109(P):
    e = Exp()
    e.ev_new.append(ev_dict("Discuss engaged users", P.address("nadia"),
                            first_free_slot(P, 30), 30))
    return e


def then_exp_front_task(P):
    nxt_friday = date(2023, 12, 8)
    counts = Counter(norm_email(r["assigned_to_email"]) for r in P.tasks
                     if canon_plain(r["board"]) == "front end"
                     and canon_plain(r["list_name"]) == "completed")
    if not counts:
        raise ValueError("no completed front end tasks")
    top = max(counts.values())
    winners = [k for k, v in counts.items() if v == top]
    if len(winners) != 1:
        raise ValueError("tie")
    e = Exp()
    e.pt_new.append(task_dict("Improve average session duration", winners[0], "Backlog",
                              nxt_friday, "Front end"))
    return e


def then_exp_201(P):
    kofi = P.address("kofi")
    e = Exp()
    e.pt_new.append(task_dict("Improve total visits", kofi, "Backlog", date(2023, 12, 8), "Front end"))
    e.ev_new.append(ev_dict("Discuss total visits", kofi, first_free_slot(P, 30), 30))
    return e


def else_exp_201(P):
    kofi = P.address("kofi")
    e = Exp()
    e.em_new.append(send_spec(kofi, "New leads for you",
                              "total visits looks good, so there are new leads for you"))
    for r in crm_select(P, "sofia"):
        e.crm_upd[r["customer_id"]] = {"assigned_to_email": kofi}
    return e


THEN_ELSE = {
    "multi_domain/096": (then_exp_096, None),
    "multi_domain/109": (then_exp_109, None),
    "multi_domain/120": (then_exp_front_task, None),
    "multi_domain/121": (then_exp_front_task, None),
    "multi_domain/201": (then_exp_201, else_exp_201),
}


# ---- project management
def make_pm_create(name, who, due, board="Front end"):
    def f(P, ctx):
        e = Exp()
        e.pt_new.append(task_dict(name, P.address(who), "Backlog", due, board))
        return e
    return f


def make_pm_update_list(who, from_list, to_list):
    def f(P, ctx):
        email = P.address(who)
        e = Exp()
        for r in P.tasks:
            if norm_email(r["assigned_to_email"]) == email and \
                    canon_plain(r["list_name"]) == norm_text(from_list):
                e.pt_upd[r["task_id"]] = {"list_name": to_list}
        return e
    return f


def make_pm_reassign_list(who, to, from_list):
    def f(P, ctx):
        email = P.address(who)
        dest = P.address(to)
        e = Exp()
        for r in P.tasks:
            if norm_email(r["assigned_to_email"]) == email and \
                    canon_plain(r["list_name"]) == norm_text(from_list):
                e.pt_upd[r["task_id"]] = {"assigned_to_email": dest}
        return e
    return f


def make_pm_most_urgent(who, to):
    """Earliest due date among the person's open (not Completed) tasks; ties: any one tied task."""
    def f(P, ctx):
        email = P.address(who)
        rows = [r for r in P.tasks if norm_email(r["assigned_to_email"]) == email and open_task(r)]
        best = min(parse_dt(r["due_date"]) for r in rows)
        tied = [r for r in rows if parse_dt(r["due_date"]) == best]
        e = Exp()
        dest = P.address(to)
        e.pt_upd[tied[0]["task_id"]] = {"assigned_to_email": dest}
        e.pt_tied = [r["task_id"] for r in tied]
        e.pt_dest = dest
        return e
    return f


EXPECT = {
    # ---------------- calendar
    "calendar/001": exp_c001,
    "calendar/016": exp_c016,
    "calendar/021": exp_c021,
    "calendar/030": make_cancel_next("Year-End Performance Assessment"),
    "calendar/038": make_cancel_next("Quarterly Sales Review"),
    "calendar/039": make_cancel_next("team evaluation"),
    "calendar/060": make_catchup("sofia", 3, None),
    "calendar/064": make_catchup("amir", 4, "catch-up"),
    "calendar/069": make_catchup("carlos", 7, "catch-up"),
    "calendar/071": exp_c071,
    "calendar/078": exp_c078,
    "calendar/093": exp_c093,
    # ---------------- CRM
    "customer_relationship_manager/004": make_crm_update_name("Quinn Harris", "status", "Won"),
    "customer_relationship_manager/008": make_crm_update_name("Jordan Jones", "status", "Won"),
    "customer_relationship_manager/009": make_crm_update_name("Jamie Davis", "status", "Lead"),
    "customer_relationship_manager/019": exp_crm019,
    "customer_relationship_manager/039": make_crm_reassign_name("Jamie Martin", "sofia"),
    "customer_relationship_manager/042": make_crm_reassign_bulk("nadia", "lena", "Training"),
    "customer_relationship_manager/047": make_crm_reassign_bulk("lena", "sofia", "Services"),
    "customer_relationship_manager/052": make_crm_reassign_bulk("nadia", "raj", "Consulting",
                                                                ["Qualified", "Proposal"]),
    "customer_relationship_manager/063": exp_crm063,
    "customer_relationship_manager/071": make_crm_stale("Software", 6),
    "customer_relationship_manager/077": make_crm_stale("Software", 6),
    "customer_relationship_manager/078": make_crm_stale("Hardware", 5),
    # ---------------- email
    "email/014": exp_e_delete_from("nia", 4),
    "email/017": exp_e_delete_from("nadia", 4),
    "email/028": exp_e028,
    "email/037": make_reply_latest("raj", "Thanks for the update - I will get back to you tomorrow.",
                                   "Update on IT Systems Update Briefing"),
    "email/049": exp_e049,
    "email/054": make_forward_latest(["raj"], None,
                                     "Task Update on Add animation to form submission button"),
    "email/056": make_forward_latest(["yuki"], None, "Task Update on Design logo for blog"),
    "email/068": make_forward_latest(["anaya"], "akira"),
    "email/069": make_forward_latest(["raj"], "olga"),
    "email/072": make_forward_latest(["dmitri", "yuki"], None,
                                     "Update on IT Systems Update Briefing"),
    "email/082": make_reply_latest("chenwei", "Got it, thank you!"),
    "email/086": make_reply_latest("amir", "Got it, thank you!"),
    # ---------------- multi domain
    "multi_domain/020": exp_m020,
    "multi_domain/044": exp_m044,
    "multi_domain/051": make_haven_t_met("fatima"),
    "multi_domain/056": make_haven_t_met("yuki"),
    "multi_domain/071": exp_m071,
    "multi_domain/084": make_overdue_meeting("olga"),
    "multi_domain/089": make_overdue_meeting("carlos"),
    # ---------------- project management
    "project_management/012": make_pm_create("Create wireframe for dashboard", "jinsoo",
                                             date(2023, 12, 4)),
    "project_management/019": make_pm_create("Fix bug in user authentication module", "yuki",
                                             date(2023, 12, 6)),
    "project_management/033": make_pm_update_list("fatima", "In Review", "Completed"),
    "project_management/034": make_pm_update_list("luis", "In Review", "Completed"),
    "project_management/035": make_pm_update_list("fatima", "In Review", "Completed"),
    "project_management/045": make_pm_reassign_list("santiago", "leila", "In Progress"),
    "project_management/048": make_pm_reassign_list("chenwei", "yuki", "In Progress"),
    "project_management/054": make_pm_update_list("jinsoo", "In Progress", "Backlog"),
    "project_management/058": make_pm_update_list("santiago", "In Progress", "Backlog"),
    "project_management/072": make_pm_most_urgent("nia", "olga"),
    "project_management/073": make_pm_most_urgent("anaya", "nia"),
    "project_management/078": make_pm_most_urgent("fatima", "kofi"),
}


# --------------------------------------------------------------------------- comparison engine
def _ok_calls(trace, suffix):
    out = []
    for t in trace or []:
        if not isinstance(t, dict) or not t.get("ok"):
            continue
        if str(t.get("tool", "")).split(".")[-1] == suffix and str(t.get("tool", "")).startswith("email"):
            args = t.get("args")
            out.append(args if isinstance(args, dict) else {})
    return out


def body_matches(actual, expected, slack):
    a, e = norm_body(actual), norm_body(expected)
    if not e:
        return True
    if e not in a:
        return False
    return slack is None or len(a) <= len(e) + slack


def make_matcher(spec, trace):
    kind = spec["kind"]
    if kind == "send":
        def m(row):
            return (norm_email(row.get("sender/recipient")) == spec["to"]
                    and norm_text(row.get("subject")) == norm_text(spec["subject"])
                    and body_matches(row.get("body"), spec["body"], 30))
        return m
    src = spec["src"]
    src_id = norm_id(src["email_id"])
    if kind == "forward":
        to = spec["to"]
        evid = any(norm_id(a.get("email_id")) == src_id and norm_email(a.get("recipient")) == to
                   for a in _ok_calls(trace, "forward_email"))

        def m(row):
            if norm_email(row.get("sender/recipient")) != to:
                return False
            subj_ok = norm_text(src.get("subject")) in norm_text(row.get("subject"))
            body_ok = norm_body(src.get("body")) in norm_body(row.get("body"))
            return (subj_ok and body_ok) or evid
        return m
    if kind == "reply":
        to = norm_email(src.get("sender/recipient"))
        evid = any(norm_id(a.get("email_id")) == src_id for a in _ok_calls(trace, "reply_email"))

        def m(row):
            if norm_email(row.get("sender/recipient")) != to:
                return False
            if not body_matches(row.get("body"), spec["body"], None):
                return False
            subj_ok = norm_text(src.get("subject")) in norm_text(row.get("subject"))
            return subj_ok or evid
        return m
    raise ValueError(kind)


def _one_to_one(rows, matchers):
    if len(rows) != len(matchers):
        return False

    def rec(i, used):
        if i == len(rows):
            return True
        for j, m in enumerate(matchers):
            if j in used:
                continue
            if m(rows[i]):
                if rec(i + 1, used | {j}):
                    return True
        return False
    return rec(0, frozenset())


def check_state(P_rows, post_rows, idcol, canon, dels, upds, news):
    expected = Counter()
    for r in P_rows:
        rid = r[idcol]
        if rid in dels:
            continue
        rr = dict(r)
        rr.update(upds.get(rid, {}))
        expected[canon(rr)] += 1
    for n in news:
        expected[canon(n)] += 1
    actual = Counter(canon(r) for r in post_rows)
    return expected == actual


def check_emails(P, post_emails, exp, trace):
    surviving = Counter(raw_email_key(r) for r in P.emails if r["email_id"] not in exp.em_del)
    leftover = []
    for r in post_emails:
        k = raw_email_key(r)
        if surviving[k] > 0:
            surviving[k] -= 1
        else:
            leftover.append(r)
    if sum(surviving.values()) > 0:
        return False
    matchers = [make_matcher(s, trace) for s in exp.em_new]
    return _one_to_one(leftover, matchers)


def evaluate(P, post, exp, trace):
    ev_rows = [r for _, r in load_table(post, "calendar_events")]
    crm_rows = [r for _, r in load_table(post, "crm_data")]
    em_rows = [r for _, r in load_table(post, "emails")]
    pt_rows = [r for _, r in load_table(post, "project_tasks")]
    ign = exp.ev_ignore_name
    if not check_state(P.events, ev_rows, "event_id", lambda r: canon_event(r, ign),
                       exp.ev_del, exp.ev_upd,
                       [dict(n, event_name="*") if ign else n for n in exp.ev_new]):
        return False
    if not check_state(P.crm, crm_rows, "customer_id", canon_crm,
                       exp.crm_del, exp.crm_upd, exp.crm_new):
        return False
    if not check_state(P.tasks, pt_rows, "task_id", canon_task,
                       exp.pt_del, exp.pt_upd, exp.pt_new):
        return False
    return check_emails(P, em_rows, exp, trace)


def evaluate_most_urgent(P, post, exp, trace):
    """Any single tied most-urgent task may be the one reassigned."""
    for tid in exp.pt_tied:
        e2 = Exp()
        e2.pt_upd[tid] = {"assigned_to_email": exp.pt_dest}
        if evaluate(P, post, e2, trace):
            return True
    return False


def verify(task_id, pre, post, trace, answer):
    try:
        if not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        if not isinstance(trace, list):
            trace = []
        P = Pre(pre)
        if task_id in THEN_ELSE:
            tool, since, pred = ANALYTICS[task_id]
            then_f, else_f = THEN_ELSE[task_id]
            truth = analytics_truth(trace, tool, since, pred)
            if truth is False:
                exp = else_f(P) if else_f else Exp()
            else:
                # True, or unknown (no usable evidence): the "then" branch is the only accepted outcome
                exp = then_f(P)
            return "PASS" if evaluate(P, post, exp, trace) else "FAIL"
        f = EXPECT.get(task_id)
        if f is None:
            return "FAIL"
        exp = f(P, None)
        if hasattr(exp, "pt_tied"):
            return "PASS" if evaluate_most_urgent(P, post, exp, trace) else "FAIL"
        return "PASS" if evaluate(P, post, exp, trace) else "FAIL"
    except Exception:
        return "FAIL"
