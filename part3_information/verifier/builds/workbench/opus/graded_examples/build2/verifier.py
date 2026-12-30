"""Verifier for the workplace tool-use tasks (email / calendar / CRM / project management / analytics).

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

Grading model (see DECISIONS.md for every interpretation choice):
  1. From `pre` we compute the expected end state of the task as a set of
     expected deletions, field modifications and newly created records
     (possibly several acceptable alternatives).
  2. The actual change set (pre -> post) must equal one alternative exactly:
     no missing changes, no extra changes anywhere (including plots, analytics
     data and the directory).
  3. The trace must be consistent with the end state: every change in `post`
     must be backed by a successful tool call (no phantom edits), every email
     that was sent must still be in the outbox (sending is irreversible), and
     no pre-existing record may be deleted unless its deletion is part of the
     expected outcome (delete + recreate is not allowed).
The final text answer is not graded (PASS means the end state of the databases).
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timedelta

PASS = "PASS"
FAIL = "FAIL"

NOW = datetime(2023, 11, 30, 0, 0, 0)
TODAY = NOW.strftime("%Y-%m-%d")
TOMORROW = NOW + timedelta(days=1)
NEXT_FRIDAY = "2023-12-08"  # Friday of next week (said on Thursday 2023-11-30)
WORK_START_MIN = 9 * 60
WORK_END_MIN = 18 * 60

KNOWN_ANALYTICS_SHA = "05d12c4a7d15a015d4e8e2b1d86231e09669324cb2998bc312dc7233979826eb"

TABLES = {
    "calendar_events": "event_id",
    "emails": "email_id",
    "project_tasks": "task_id",
    "crm_data": "customer_id",
}

EMAIL_FIELDS = {"participant_email", "assigned_to_email", "sender/recipient", "customer_email", "recipient"}
DATE_FIELDS = {"due_date", "last_contact_date", "follow_up_by"}

FALLBACK_PEOPLE = {
    "aisha": "aisha.chen@atlas.com", "akira": "akira.sato@atlas.com", "amir": "amir.ali@atlas.com",
    "anaya": "anaya.patel@atlas.com", "carlos": "carlos.rodriguez@atlas.com",
    "chenwei": "chenwei.zhang@atlas.com", "dmitri": "dmitri.ivanov@atlas.com",
    "fatima": "fatima.khan@atlas.com", "jinsoo": "jinsoo.kim@atlas.com", "kofi": "kofi.mensah@atlas.com",
    "leila": "leila.azizi@atlas.com", "lena": "lena.schmidt@atlas.com", "luis": "luis.ortiz@atlas.com",
    "nadia": "nadia.moreau@atlas.com", "nia": "nia.johnson@atlas.com", "olga": "olga.petrova@atlas.com",
    "raj": "raj.patel@atlas.com", "santiago": "santiago.martinez@atlas.com", "sofia": "sofia.santos@atlas.com",
    "yuki": "yuki.tanaka@atlas.com",
}

# Positional parameter order of the write tools (used if a trace gives args as a list).
PARAM_ORDER = {
    "calendar.create_event": ["event_name", "participant_email", "event_start", "duration"],
    "calendar.delete_event": ["event_id"],
    "calendar.update_event": ["event_id", "field", "new_value"],
    "email.delete_email": ["email_id"],
    "email.forward_email": ["email_id", "recipient"],
    "email.reply_email": ["email_id", "body"],
    "email.send_email": ["recipient", "subject", "body"],
    "project_management.create_task": ["task_name", "assigned_to_email", "list_name", "due_date", "board"],
    "project_management.delete_task": ["task_id"],
    "project_management.update_task": ["task_id", "field", "new_value"],
    "customer_relationship_manager.add_customer": [
        "customer_name", "assigned_to_email", "status", "customer_email", "customer_phone",
        "last_contact_date", "product_interest", "notes", "follow_up_by"],
    "customer_relationship_manager.delete_customer": ["customer_id"],
    "customer_relationship_manager.update_customer": ["customer_id", "field", "new_value"],
    "analytics.create_plot": ["time_min", "time_max", "value_to_plot", "plot_type"],
}


class _Malformed(Exception):
    pass


# ----------------------------------------------------------------------------
# small normalisation helpers
# ----------------------------------------------------------------------------

def _unwrap(v):
    if isinstance(v, dict) and "value" in v and ("$type" in v or len(v) == 1):
        return v.get("value")
    if isinstance(v, float) and v != v:  # NaN
        return None
    return v


def _ws(s) -> str:
    return " ".join(str(s).split())


def norm_field(field: str, v):
    v = _unwrap(v)
    if v is None:
        return None
    s = v if isinstance(v, str) else (json.dumps(v, sort_keys=True) if isinstance(v, (dict, list)) else str(v))
    if field in EMAIL_FIELDS:
        return _ws(s).lower()
    if field == "duration":
        t = s.strip()
        try:
            f = float(t)
            if f == int(f):
                return str(int(f))
            return str(f)
        except (TypeError, ValueError):
            return t
    if s.strip() == "" and field in ("notes", "customer_phone", "customer_email"):
        return None
    return _ws(s)


def loose(v) -> str:
    v = _unwrap(v)
    if v is None:
        return ""
    return _ws(v).lower()


def norm_id(v) -> str:
    v = _unwrap(v)
    if v is None:
        return ""
    if isinstance(v, float) and v == int(v):
        v = int(v)
    s = str(v).strip()
    if s.isdigit():
        return s.zfill(8)
    return s


def canon_tool(name) -> str:
    if not isinstance(name, str):
        return ""
    n = name.strip().lower()
    n = re.sub(r"[/:]+", ".", n)
    n = n.replace("__", ".")
    if n.startswith("crm."):
        n = "customer_relationship_manager." + n[4:]
    if n.startswith("functions."):
        n = n[len("functions."):]
    if "." not in n:
        for pref in ("customer_relationship_manager", "project_management", "company_directory", "calendar",
                     "email", "analytics"):
            if n.startswith(pref + "_"):
                n = pref + "." + n[len(pref) + 1:]
                break
    return n


def parse_dt(s):
    s = _unwrap(s)
    if not isinstance(s, str):
        return None
    try:
        return datetime.strptime(s.strip(), "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return None


def alnum(s) -> str:
    s = str(s).replace("\\n", " ").replace("\\t", " ")
    return re.sub(r"[^0-9a-z]+", "", s.lower())


def body_ws(s) -> str:
    """Whitespace-normalised body where literal backslash-n counts as whitespace."""
    return _ws(str(_unwrap(s) or "").replace("\\n", "\n").replace("\\t", "\t"))


# ----------------------------------------------------------------------------
# state loading
# ----------------------------------------------------------------------------

class Table:
    def __init__(self, name, records, new_list):
        self.name = name
        self.records = records  # id -> record (dict)
        self.new = new_list  # list of records without (reliable) ids


def load_table(state, name):
    t = state.get(name)
    if not isinstance(t, dict):
        raise _Malformed(name)
    seed = t.get("seed", {})
    new = t.get("new", [])
    if seed is None:
        seed = {}
    if new is None:
        new = []
    if not isinstance(seed, dict) or not isinstance(new, list):
        raise _Malformed(name)
    recs = {}
    for k, r in seed.items():
        if not isinstance(r, dict):
            raise _Malformed(name)
        recs[norm_id(k)] = r
    for r in new:
        if not isinstance(r, dict):
            raise _Malformed(name)
    return Table(name, recs, list(new))


def rec_equal(a, b) -> bool:
    keys = set(a) | set(b)
    for k in keys:
        if norm_field(k, a.get(k)) != norm_field(k, b.get(k)):
            return False
    return True


def changed_fields(a, b):
    out = {}
    for k in set(a) | set(b):
        if norm_field(k, a.get(k)) != norm_field(k, b.get(k)):
            out[k] = b.get(k)
    return out


# ----------------------------------------------------------------------------
# trace helpers
# ----------------------------------------------------------------------------

class Call:
    def __init__(self, tool, args, ok, result):
        self.tool = tool
        self.args = args
        self.ok = ok
        self.result = result


def load_trace(trace):
    calls = []
    if trace is None:
        return calls
    if not isinstance(trace, list):
        raise _Malformed("trace")
    for e in trace:
        if not isinstance(e, dict):
            continue
        tool = canon_tool(e.get("tool"))
        args = e.get("args")
        if isinstance(args, str):
            try:
                args = json.loads(args)
            except ValueError:
                args = {}
        if isinstance(args, list):
            order = PARAM_ORDER.get(tool, [])
            args = {order[i]: a for i, a in enumerate(args) if i < len(order)}
        if not isinstance(args, dict):
            args = {}
        ok = e.get("ok")
        if ok is None:
            ok = e.get("error") in (None, "") and e.get("result") is not None
        ok = ok is True or (isinstance(ok, str) and ok.lower() == "true")
        calls.append(Call(tool, args, ok, e.get("result")))
    return calls


def arg(call, *names):
    for n in names:
        if n in call.args:
            return call.args[n]
    return None


# ----------------------------------------------------------------------------
# domain helpers
# ----------------------------------------------------------------------------

class Ctx:
    def __init__(self, pre):
        self.pre = pre
        self.events = load_table(pre, "calendar_events").records
        self.emails = load_table(pre, "emails").records
        self.tasks = load_table(pre, "project_tasks").records
        self.crm = load_table(pre, "crm_data").records
        self._people = None

    def person(self, first):
        if self._people is None:
            addrs = set()
            for e in self.events.values():
                addrs.add(loose(e.get("participant_email")))
            for t in self.tasks.values():
                addrs.add(loose(t.get("assigned_to_email")))
            for c in self.crm.values():
                addrs.add(loose(c.get("assigned_to_email")))
            for m in self.emails.values():
                addrs.add(loose(m.get("sender/recipient")))
            self._people = sorted(a for a in addrs if a.endswith("@atlas.com"))
        first = first.lower()
        cands = [a for a in self._people if a.split("@")[0].split(".")[0] == first]
        if len(cands) == 1:
            return cands[0]
        return FALLBACK_PEOPLE.get(first, cands[0] if cands else first)


def ev_start(e):
    return parse_dt(e.get("event_start"))


def ev_dur_min(e):
    try:
        return int(float(str(_unwrap(e.get("duration"))).strip()))
    except (TypeError, ValueError):
        return 0


def events_on(ctx, day):
    out = []
    for eid, e in ctx.events.items():
        s = ev_start(e)
        if s is not None and s.strftime("%Y-%m-%d") == day:
            out.append((s, eid, e))
    out.sort(key=lambda x: (x[0], x[1]))
    return out


def first_free_slots(ctx, length=30):
    """Earliest free slot(s) of `length` minutes from tomorrow (working hours 9-18).

    Returns a set of acceptable start strings (continuous search and 30-minute grid search;
    normally identical)."""
    results = set()
    day = TOMORROW
    for _ in range(14):
        if day.weekday() < 5:
            ds = day.strftime("%Y-%m-%d")
            busy = []
            for eid, e in ctx.events.items():
                s = ev_start(e)
                if s is None:
                    continue
                end = s + timedelta(minutes=ev_dur_min(e))
                d0 = datetime(day.year, day.month, day.day)
                d1 = d0 + timedelta(days=1)
                if end <= d0 or s >= d1:
                    continue
                bs = max(0, int((s - d0).total_seconds() // 60))
                be = min(24 * 60, int((end - d0).total_seconds() // 60) + (1 if (end - d0).total_seconds() % 60 else 0))
                busy.append((bs, be))

            def free(st):
                en = st + length
                if st < WORK_START_MIN or en > WORK_END_MIN:
                    return False
                return all(en <= bs or st >= be for bs, be in busy)

            cont = [WORK_START_MIN] + [be for _, be in busy if WORK_START_MIN <= be]
            cont = sorted(c for c in cont if free(c))
            grid = [m for m in range(WORK_START_MIN, WORK_END_MIN, 30) if free(m)]
            found = False
            for lst in (cont, grid):
                if lst:
                    m = lst[0]
                    results.add(f"{ds} {m // 60:02d}:{m % 60:02d}:00")
                    found = True
            if found:
                return results
        day += timedelta(days=1)
    return results


def met_within(ctx, email, days):
    lo = NOW - timedelta(days=days)
    for e in ctx.events.values():
        if loose(e.get("participant_email")) != email:
            continue
        s = ev_start(e)
        if s is not None and lo <= s < NOW:
            return True
    return False


def last_meeting(ctx, email):
    best = None
    for e in ctx.events.values():
        if loose(e.get("participant_email")) != email:
            continue
        s = ev_start(e)
        if s is not None and s < NOW and (best is None or s > best):
            best = s
    return best


def email_dt(m):
    return parse_dt(m.get("sent_datetime"))


def emails_from(ctx, addr, inbox_only=True):
    out = []
    for mid, m in ctx.emails.items():
        if inbox_only and loose(m.get("inbox/outbox")) not in ("inbox", ""):
            continue
        if loose(m.get("sender/recipient")) == addr:
            out.append((email_dt(m) or datetime.min, mid, m))
    out.sort(key=lambda x: (x[0], x[1]))
    return out


def emails_about(ctx, subject, inbox_only=True):
    out = []
    sl = subject.lower()
    for mid, m in ctx.emails.items():
        if inbox_only and loose(m.get("inbox/outbox")) not in ("inbox", ""):
            continue
        if sl in str(_unwrap(m.get("subject")) or "").lower():
            out.append((email_dt(m) or datetime.min, mid, m))
    out.sort(key=lambda x: (x[0], x[1]))
    return out


def latest_ids(lst):
    """ids of the latest element(s) in a (dt, id, rec) sorted list (ties -> several)."""
    if not lst:
        return []
    top = lst[-1][0]
    return [mid for dt, mid, _ in lst if dt == top]


def overdue_tasks(ctx, email):
    out = []
    for tid, t in ctx.tasks.items():
        if loose(t.get("assigned_to_email")) != email:
            continue
        if norm_field("list_name", t.get("list_name")) == "Completed":
            continue
        d = norm_field("due_date", t.get("due_date"))
        if d and d < TODAY:
            out.append(tid)
    return out


# ----------------------------------------------------------------------------
# expectation specs
# ----------------------------------------------------------------------------

class Spec:
    def __init__(self):
        self.dels = {t: set() for t in TABLES}
        self.mods = {t: {} for t in TABLES}
        self.news = {t: [] for t in TABLES}

    def delete(self, table, rid):
        self.dels[table].add(rid)
        return self

    def modify(self, ctx_records, table, rid, field, value):
        cur = ctx_records.get(rid, {})
        if norm_field(field, cur.get(field)) != norm_field(field, value):
            self.mods[table].setdefault(rid, {})[field] = value
        return self

    def create(self, table, matcher):
        self.news[table].append(matcher)
        return self

    def copy(self):
        s = Spec()
        for t in TABLES:
            s.dels[t] = set(self.dels[t])
            s.mods[t] = {k: dict(v) for k, v in self.mods[t].items()}
            s.news[t] = list(self.news[t])
        return s


def text_eq(a, b):
    return norm_field("text", a) == norm_field("text", b)


def m_event(name, participant, start, duration):
    def f(r):
        if name is not None and not text_eq(r.get("event_name"), name):
            return False
        if norm_field("participant_email", r.get("participant_email")) != participant:
            return False
        st = _unwrap(r.get("event_start"))
        if not isinstance(st, str) or st.strip() not in start:
            return False
        return norm_field("duration", r.get("duration")) == str(duration)
    return f


def m_task(name, assignee_set, list_name, due, board):
    def f(r):
        return (text_eq(r.get("task_name"), name)
                and norm_field("assigned_to_email", r.get("assigned_to_email")) in assignee_set
                and norm_field("list_name", r.get("list_name")) == list_name
                and norm_field("due_date", r.get("due_date")) == due
                and norm_field("board", r.get("board")) == board)
    return f


def _is_outbox(r):
    return loose(r.get("inbox/outbox")) == "outbox"


def m_send(recipient, subject, body):
    def f(r):
        return (_is_outbox(r)
                and norm_field("sender/recipient", r.get("sender/recipient")) == recipient
                and text_eq(r.get("subject"), subject)
                and text_eq(r.get("body"), body))
    return f


_RE_PREFIX = re.compile(r"^\s*(re|aw)\s*:\s*", re.I)
_FW_PREFIX = re.compile(r"^\s*(fw|fwd|forward|forwarded)\s*:\s*", re.I)


def m_reply(orig, body):
    recipient = norm_field("sender/recipient", orig.get("sender/recipient"))
    subj = _ws(_unwrap(orig.get("subject")) or "")

    def f(r):
        if not _is_outbox(r):
            return False
        if norm_field("sender/recipient", r.get("sender/recipient")) != recipient:
            return False
        s = _ws(_unwrap(r.get("subject")) or "")
        s2 = _RE_PREFIX.sub("", s, count=1)
        if s != subj and _ws(s2) != subj:
            return False
        return text_eq(r.get("body"), body)
    return f


def m_forward(ctx, orig_id, recipient):
    orig = ctx.emails[orig_id]
    subj = _ws(_unwrap(orig.get("subject")) or "")
    obody = body_ws(orig.get("body"))
    oalnum = alnum(orig.get("body"))
    others = []
    for mid, m in ctx.emails.items():
        if mid == orig_id:
            continue
        a = alnum(m.get("body"))
        if len(a) >= 40 and a not in oalnum:
            others.append(a)

    def f(r):
        if not _is_outbox(r):
            return False
        if norm_field("sender/recipient", r.get("sender/recipient")) != recipient:
            return False
        s = _ws(_unwrap(r.get("subject")) or "")
        stripped = s
        for _ in range(3):
            stripped = _FW_PREFIX.sub("", stripped, count=1)
        if _ws(stripped) != subj:
            return False
        b = body_ws(r.get("body"))
        if obody not in b:
            return False
        rest = alnum(b.replace(obody, " ", 1))
        if rest:
            for a in others:
                if a in rest:
                    return False
        return True
    return f


# ----------------------------------------------------------------------------
# analytics conditions
# ----------------------------------------------------------------------------

ANALYTICS_TOOL = {
    "avg_session": "analytics.get_average_session_duration",
    "engaged": "analytics.engaged_users_count",
    "visits": "analytics.total_visits_count",
}


def analytics_condition(pre, calls, metric, op, threshold, since):
    """True / False / None(unknown)."""
    a = pre.get("analytics_data")
    if isinstance(a, dict) and a.get("sha256") == KNOWN_ANALYTICS_SHA:
        # Determined from the known analytics table: every condition used by the tasks holds.
        return True
    tool = ANALYTICS_TOOL[metric]
    for c in calls:
        if not c.ok or c.tool != tool:
            continue
        res = c.result
        if isinstance(res, str):
            try:
                res = json.loads(res)
            except ValueError:
                continue
        if not isinstance(res, dict):
            continue
        for d, v in res.items():
            if not isinstance(d, str) or d[:10] < since:
                continue
            try:
                fv = float(v)
            except (TypeError, ValueError):
                continue
            if (op == "<" and fv < threshold) or (op == ">" and fv > threshold):
                return True
    # Without the known table we cannot prove the condition false (coverage of the
    # observed results is unknown) -> both branches are acceptable.
    return None


# ----------------------------------------------------------------------------
# task definitions -> list of acceptable Specs
# ----------------------------------------------------------------------------

def expected_specs(task_id, ctx: Ctx, pre, calls):
    E, T, C, M = "calendar_events", "project_tasks", "crm_data", "emails"
    P = ctx.person
    specs = []

    def one(s):
        specs.append(s)
        return specs

    # ------------------------------------------------------------ calendar
    if task_id == "calendar/001":
        evs = events_on(ctx, "2023-12-13")
        if not evs:
            return one(Spec())
        first = evs[0][0]
        for s, eid, _ in evs:
            if s == first:
                specs.append(Spec().delete(E, eid))
        return specs

    if task_id == "calendar/016":
        evs = events_on(ctx, "2023-12-08")
        if not evs:
            return one(Spec())
        last = evs[-1][0]
        for s, eid, _ in evs:
            if s == last:
                specs.append(Spec().modify(ctx.events, E, eid, "event_name", "feedback discussion"))
        return specs

    if task_id == "calendar/021":
        yuki = P("yuki")
        evs = [x for x in events_on(ctx, "2023-12-04") if loose(x[2].get("participant_email")) == yuki]
        if not evs:
            return one(Spec())
        first = evs[0][0]
        for s, eid, _ in evs:
            if s == first:
                ns = (s + timedelta(minutes=90)).strftime("%Y-%m-%d %H:%M:%S")
                specs.append(Spec().modify(ctx.events, E, eid, "event_start", ns))
        return specs

    if task_id in ("calendar/030", "calendar/038", "calendar/039"):
        name = {"calendar/030": "year-end performance assessment",
                "calendar/038": "quarterly sales review",
                "calendar/039": "team evaluation"}[task_id]
        cands = sorted((ev_start(e), eid) for eid, e in ctx.events.items()
                       if loose(e.get("event_name")) == name and ev_start(e) is not None and ev_start(e) >= NOW)
        if not cands:
            return one(Spec())
        for s, eid in cands:
            if s == cands[0][0]:
                specs.append(Spec().delete(E, eid))
        return specs

    if task_id in ("calendar/060", "calendar/064", "calendar/069"):
        who, days, name = {"calendar/060": ("sofia", 3, None),
                           "calendar/064": ("amir", 4, "catch-up"),
                           "calendar/069": ("carlos", 7, "catch-up")}[task_id]
        addr = P(who)
        if met_within(ctx, addr, days):
            return one(Spec())
        return one(Spec().create(E, m_event(name, addr, first_free_slots(ctx), 30)))

    if task_id == "calendar/071":
        s = Spec()
        for st, eid, _ in events_on(ctx, "2023-12-01"):
            if st.hour < 12:
                s.delete(E, eid)
        return one(s)

    if task_id == "calendar/078":
        s = Spec()
        for st, eid, _ in events_on(ctx, "2023-12-05"):
            if st.hour * 60 + st.minute >= 15 * 60:
                s.delete(E, eid)
        return one(s)

    if task_id == "calendar/093":
        s = Spec()
        for eid, e in ctx.events.items():
            st = ev_start(e)
            if loose(e.get("event_name")) == "health & wellness expo" and st is not None and st >= NOW:
                s.delete(E, eid)
        return one(s)

    # ------------------------------------------------------------ CRM
    def crm_by_name(n):
        return [cid for cid, c in ctx.crm.items() if loose(c.get("customer_name")) == n.lower()]

    if task_id in ("customer_relationship_manager/004", "customer_relationship_manager/008",
                   "customer_relationship_manager/009"):
        name, status = {"customer_relationship_manager/004": ("Quinn Harris", "Won"),
                        "customer_relationship_manager/008": ("Jordan Jones", "Won"),
                        "customer_relationship_manager/009": ("Jamie Davis", "Lead")}[task_id]
        s = Spec()
        for cid in crm_by_name(name):
            s.modify(ctx.crm, C, cid, "status", status)
        return one(s)

    if task_id == "customer_relationship_manager/019":
        s = Spec()
        for cid in crm_by_name("Jaden White"):
            s.delete(C, cid)
        return one(s)

    if task_id == "customer_relationship_manager/039":
        s = Spec()
        for cid in crm_by_name("Jamie Martin"):
            s.modify(ctx.crm, C, cid, "assigned_to_email", P("sofia"))
        return one(s)

    def crm_filter(owner, products, statuses):
        out = []
        for cid, c in ctx.crm.items():
            if loose(c.get("assigned_to_email")) != owner:
                continue
            if norm_field("product_interest", c.get("product_interest")) not in products:
                continue
            if norm_field("status", c.get("status")) not in statuses:
                continue
            out.append(cid)
        return out

    if task_id == "customer_relationship_manager/042":
        s = Spec()
        for cid in crm_filter(P("nadia"), {"Training"}, {"Lead"}):
            s.modify(ctx.crm, C, cid, "assigned_to_email", P("lena"))
        return one(s)

    if task_id == "customer_relationship_manager/047":
        s = Spec()
        for cid in crm_filter(P("lena"), {"Services"}, {"Lead"}):
            s.modify(ctx.crm, C, cid, "assigned_to_email", P("sofia"))
        return one(s)

    if task_id == "customer_relationship_manager/052":
        s = Spec()
        for cid in crm_filter(P("nadia"), {"Consulting"}, {"Qualified", "Proposal"}):
            s.modify(ctx.crm, C, cid, "assigned_to_email", P("raj"))
        return one(s)

    if task_id == "customer_relationship_manager/063":
        s = Spec()
        for cid in crm_filter(P("lena"), {"Hardware"}, {"Qualified"}):
            s.delete(C, cid)
        return one(s)

    if task_id in ("customer_relationship_manager/071", "customer_relationship_manager/077",
                   "customer_relationship_manager/078"):
        product, weeks = {"customer_relationship_manager/071": ("Software", 6),
                          "customer_relationship_manager/077": ("Software", 6),
                          "customer_relationship_manager/078": ("Hardware", 5)}[task_id]
        cutoff = (NOW - timedelta(weeks=weeks)).strftime("%Y-%m-%d")
        variants = []
        for strict in (False, True):
            ids = []
            for cid, c in ctx.crm.items():
                if norm_field("status", c.get("status")) != "Proposal":
                    continue
                if norm_field("product_interest", c.get("product_interest")) != product:
                    continue
                d = norm_field("last_contact_date", c.get("last_contact_date"))
                if not d:
                    continue
                if (d < cutoff) if strict else (d <= cutoff):
                    ids.append(cid)
            if sorted(ids) not in variants:
                variants.append(sorted(ids))
        for ids in variants:
            s = Spec()
            for cid in ids:
                s.modify(ctx.crm, C, cid, "status", "Lost")
            specs.append(s)
        return specs

    # ------------------------------------------------------------ email
    if task_id in ("email/014", "email/017"):
        who = "nia" if task_id == "email/014" else "nadia"
        lo = (NOW - timedelta(days=4)).strftime("%Y-%m-%d")
        s = Spec()
        for dt, mid, m in emails_from(ctx, P(who)):
            if dt.strftime("%Y-%m-%d") >= lo:
                s.delete(M, mid)
        return one(s)

    if task_id == "email/028":
        body = ("Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. "
                "When are you free?\n\nThanks,\n\nSam")
        return one(Spec().create(M, m_send(P("dmitri"), "Update on Product Launch Analysis", body)))

    if task_id == "email/037":
        lst = [x for x in emails_about(ctx, "Update on IT Systems Update Briefing")
               if loose(x[2].get("sender/recipient")) == P("raj")]
        for mid in latest_ids(lst):
            specs.append(Spec().create(M, m_reply(ctx.emails[mid],
                                                  "Thanks for the update - I will get back to you tomorrow.")))
        return specs or one(Spec())

    if task_id == "email/049":
        # "last week" = previous calendar week Mon 2023-11-20 .. Sun 2023-11-26
        s = Spec()
        for dt, mid, m in emails_about(ctx, "Update on introductory call"):
            if loose(m.get("sender/recipient")) != P("nia"):
                continue
            d = dt.strftime("%Y-%m-%d")
            if "2023-11-20" <= d <= "2023-11-26":
                s.create(M, m_forward(ctx, mid, P("carlos")))
        return one(s)

    if task_id in ("email/054", "email/056", "email/072"):
        subj, rcpts = {"email/054": ("Task Update on Add animation to form submission button", ["raj"]),
                       "email/056": ("Task Update on Design logo for blog", ["yuki"]),
                       "email/072": ("Update on IT Systems Update Briefing", ["dmitri", "yuki"])}[task_id]
        for mid in latest_ids(emails_about(ctx, subj)):
            s = Spec()
            for r in rcpts:
                s.create(M, m_forward(ctx, mid, P(r)))
            specs.append(s)
        return specs or one(Spec())

    if task_id in ("email/068", "email/069"):
        frm, to = {"email/068": ("akira", "anaya"), "email/069": ("olga", "raj")}[task_id]
        for mid in latest_ids(emails_from(ctx, P(frm))):
            specs.append(Spec().create(M, m_forward(ctx, mid, P(to))))
        return specs or one(Spec())

    if task_id in ("email/082", "email/086"):
        frm = "chenwei" if task_id == "email/082" else "amir"
        for mid in latest_ids(emails_from(ctx, P(frm))):
            specs.append(Spec().create(M, m_reply(ctx.emails[mid], "Got it, thank you!")))
        return specs or one(Spec())

    # ------------------------------------------------------------ multi domain
    if task_id == "multi_domain/020":
        senders = []
        for dt, mid, m in emails_about(ctx, "Update on Supply Chain Enhancement Workshop"):
            if dt.strftime("%Y-%m-%d") == "2023-10-19":
                a = loose(m.get("sender/recipient"))
                if a not in senders:
                    senders.append(a)
        for a in senders:
            specs.append(Spec().create(E, m_event("Update on Supply Chain Enhancement Workshop", a,
                                                  {"2023-12-11 12:00:00"}, 90)))
        return specs or one(Spec())

    if task_id == "multi_domain/044":
        yuki = P("yuki")
        lo = (NOW - timedelta(days=2)).strftime("%Y-%m-%d")
        recent = [x for x in emails_from(ctx, yuki) if x[0].strftime("%Y-%m-%d") >= lo]
        if recent:
            return one(Spec())
        return one(Spec().create(E, m_event("Catch up with yuki", yuki, {"2023-12-01 15:30:00"}, 30)))

    if task_id in ("multi_domain/051", "multi_domain/056"):
        who = "fatima" if task_id == "multi_domain/051" else "yuki"
        addr = P(who)
        last = last_meeting(ctx, addr)
        if last is not None and last >= NOW - timedelta(days=10):
            return one(Spec())
        return one(Spec().create(M, m_send(addr, "Catch up soon?",
                                           "We haven't caught up in a while - can you send some availability "
                                           "over next week?")))

    if task_id == "multi_domain/071":
        kofi = P("kofi")
        if overdue_tasks(ctx, kofi):
            return one(Spec().create(M, m_send(kofi, "Overdue tasks",
                                               "You have a few overdue tasks - can you update me on them?")))
        return one(Spec().create(M, m_send(kofi, "Good work this sprint",
                                           "Nice work keeping on top of your tasks this sprint!")))

    if task_id in ("multi_domain/084", "multi_domain/089"):
        addr = P("olga" if task_id == "multi_domain/084" else "carlos")
        if not overdue_tasks(ctx, addr):
            return one(Spec())
        return one(Spec().create(E, m_event("Catch up on overdue tasks", addr, first_free_slots(ctx), 30)))

    def cond_specs(cond, true_spec_fn, false_spec_fn):
        if cond is True:
            return [true_spec_fn()]
        if cond is False:
            return [false_spec_fn()]
        return [true_spec_fn(), false_spec_fn()]

    if task_id == "multi_domain/096":
        cond = analytics_condition(pre, calls, "avg_session", "<", 41, "2023-10-17")
        return cond_specs(cond,
                          lambda: Spec().create(M, m_send("jinsoo.kim@atlas.com", "Update on average session duration",
                                                          "I noticed average session duration was less than 41 - "
                                                          "can you update me?")),
                          lambda: Spec())

    if task_id == "multi_domain/109":
        cond = analytics_condition(pre, calls, "engaged", "<", 1, "2023-09-10")
        return cond_specs(cond,
                          lambda: Spec().create(E, m_event("Discuss engaged users", P("nadia"),
                                                           first_free_slots(ctx), 30)),
                          lambda: Spec())

    if task_id in ("multi_domain/120", "multi_domain/121"):
        thr, since = (19, "2023-11-27") if task_id == "multi_domain/120" else (41, "2023-10-03")
        cond = analytics_condition(pre, calls, "avg_session", ">", thr, since)
        counts = {}
        for t in ctx.tasks.values():
            if norm_field("board", t.get("board")) == "Front end" and \
                    norm_field("list_name", t.get("list_name")) == "Completed":
                a = loose(t.get("assigned_to_email"))
                counts[a] = counts.get(a, 0) + 1
        top = max(counts.values()) if counts else 0
        best = {a for a, n in counts.items() if n == top}
        return cond_specs(cond,
                          lambda: Spec().create(T, m_task("Improve average session duration", best, "Backlog",
                                                          NEXT_FRIDAY, "Front end")),
                          lambda: Spec())

    if task_id == "multi_domain/201":
        cond = analytics_condition(pre, calls, "visits", ">", 3, "2023-09-18")
        kofi = P("kofi")

        def true_spec():
            return (Spec().create(T, m_task("Improve total visits", {kofi}, "Backlog", NEXT_FRIDAY, "Front end"))
                    .create(E, m_event("Discuss total visits", kofi, first_free_slots(ctx), 30)))

        def false_spec():
            s = Spec().create(M, m_send(kofi, "New leads for you",
                                        "total visits looks good, so there are new leads for you"))
            for cid, c in ctx.crm.items():
                if loose(c.get("assigned_to_email")) == P("sofia") and norm_field("status", c.get("status")) == "Lead":
                    s.modify(ctx.crm, C, cid, "assigned_to_email", kofi)
            return s
        return cond_specs(cond, true_spec, false_spec)

    # ------------------------------------------------------------ project management
    if task_id == "project_management/012":
        return one(Spec().create(T, m_task("Create wireframe for dashboard", {P("jinsoo")}, "Backlog",
                                           "2023-12-04", "Front end")))

    if task_id == "project_management/019":
        return one(Spec().create(T, m_task("Fix bug in user authentication module", {P("yuki")}, "Backlog",
                                           "2023-12-06", "Front end")))

    def tasks_of(addr, list_name):
        return [tid for tid, t in ctx.tasks.items()
                if loose(t.get("assigned_to_email")) == addr and norm_field("list_name", t.get("list_name")) == list_name]

    if task_id in ("project_management/033", "project_management/034", "project_management/035"):
        who = {"project_management/033": "fatima", "project_management/034": "luis",
               "project_management/035": "fatima"}[task_id]
        s = Spec()
        for tid in tasks_of(P(who), "In Review"):
            s.modify(ctx.tasks, T, tid, "list_name", "Completed")
        return one(s)

    if task_id in ("project_management/045", "project_management/048"):
        frm, to = {"project_management/045": ("santiago", "leila"),
                   "project_management/048": ("chenwei", "yuki")}[task_id]
        s = Spec()
        for tid in tasks_of(P(frm), "In Progress"):
            s.modify(ctx.tasks, T, tid, "assigned_to_email", P(to))
        return one(s)

    if task_id in ("project_management/054", "project_management/058"):
        who = "jinsoo" if task_id == "project_management/054" else "santiago"
        s = Spec()
        for tid in tasks_of(P(who), "In Progress"):
            s.modify(ctx.tasks, T, tid, "list_name", "Backlog")
        return one(s)

    if task_id in ("project_management/072", "project_management/073", "project_management/078"):
        frm, to = {"project_management/072": ("nia", "olga"),
                   "project_management/073": ("anaya", "nia"),
                   "project_management/078": ("fatima", "kofi")}[task_id]
        addr = P(frm)
        cands = sorted((norm_field("due_date", t.get("due_date")) or "9999", tid) for tid, t in ctx.tasks.items()
                       if loose(t.get("assigned_to_email")) == addr
                       and norm_field("list_name", t.get("list_name")) != "Completed")
        if not cands:
            return one(Spec())
        for d, tid in cands:
            if d == cands[0][0]:
                specs.append(Spec().modify(ctx.tasks, T, tid, "assigned_to_email", P(to)))
        return specs

    raise _Malformed("unknown task " + str(task_id))


# ----------------------------------------------------------------------------
# actual change extraction
# ----------------------------------------------------------------------------

DELETE_TOOL = {
    "calendar_events": ("calendar.delete_event", "event_id"),
    "emails": ("email.delete_email", "email_id"),
    "project_tasks": ("project_management.delete_task", "task_id"),
    "crm_data": ("customer_relationship_manager.delete_customer", "customer_id"),
}
UPDATE_TOOL = {
    "calendar_events": ("calendar.update_event", "event_id"),
    "project_tasks": ("project_management.update_task", "task_id"),
    "crm_data": ("customer_relationship_manager.update_customer", "customer_id"),
}
SEND_TOOLS = ("email.send_email", "email.forward_email", "email.reply_email")


class Changes:
    def __init__(self):
        self.deleted = set()
        self.modified = {}  # id -> {field: post value}
        self.created = []  # list of records


def trace_deleted_ids(calls, table):
    tool, idf = DELETE_TOOL[table]
    return {norm_id(arg(c, idf, "id")) for c in calls if c.ok and c.tool == tool}


def compute_changes(pre_t: Table, post_t: Table, table, calls):
    ch = Changes()
    del_in_trace = trace_deleted_ids(calls, table)
    for rid, r in pre_t.records.items():
        if rid not in post_t.records:
            ch.deleted.add(rid)
            continue
        pr = post_t.records[rid]
        if rec_equal(r, pr):
            continue
        if rid in del_in_trace:
            # id reused after a delete + create: treat as deletion + creation
            ch.deleted.add(rid)
            ch.created.append(pr)
            continue
        ch.modified[rid] = changed_fields(r, pr)
    for rid, r in post_t.records.items():
        if rid not in pre_t.records:
            ch.created.append(r)
    # 'new' lists: anything beyond what was already present in pre
    remaining = list(pre_t.new)
    for r in post_t.new:
        for i, q in enumerate(remaining):
            if rec_equal(q, r):
                remaining.pop(i)
                break
        else:
            ch.created.append(r)
    if remaining:
        # a pre-existing un-keyed record disappeared
        ch.deleted.add("__pre_new_removed__")
    return ch


def match_all(records, matchers):
    """Perfect matching between created records and matchers."""
    if len(records) != len(matchers):
        return False
    n = len(records)
    ok = [[bool(m(r)) for m in matchers] for r in records]
    used = [False] * n

    def bt(i):
        if i == n:
            return True
        for j in range(n):
            if not used[j] and ok[i][j]:
                used[j] = True
                if bt(i + 1):
                    return True
                used[j] = False
        return False
    return bt(0)


def spec_matches(spec: Spec, changes, pre_tables, post_tables):
    for table in TABLES:
        ch = changes[table]
        if ch.deleted != spec.dels[table]:
            return False
        exp_mods = spec.mods[table]
        if set(ch.modified) != set(exp_mods):
            return False
        for rid, fields in exp_mods.items():
            actual = ch.modified[rid]
            if set(actual) != set(fields):
                return False
            for f, v in fields.items():
                if norm_field(f, actual[f]) != norm_field(f, v):
                    return False
        if not match_all(ch.created, spec.news[table]):
            return False
    return True


# ----------------------------------------------------------------------------
# trace consistency checks
# ----------------------------------------------------------------------------

def trace_consistent(changes, calls, pre_ctx: Ctx, pre_tables, post_tables):
    ok_calls = [c for c in calls if c.ok]

    # no plot files may be created
    if any(c.tool == "analytics.create_plot" for c in ok_calls):
        return False

    for table in TABLES:
        ch = changes[table]
        # deletions must be backed by a delete call ...
        traced = trace_deleted_ids(calls, table)
        for rid in ch.deleted:
            if rid not in traced:
                return False
        # ... and every successful delete of a pre-existing record must stick
        for rid in traced:
            if rid in pre_tables[table].records and rid not in ch.deleted:
                return False

        # modifications must be backed by an update call with that value
        if ch.modified:
            if table not in UPDATE_TOOL:
                return False
            tool, idf = UPDATE_TOOL[table]
            for rid, fields in ch.modified.items():
                for f, v in fields.items():
                    found = False
                    for c in ok_calls:
                        if c.tool != tool or norm_id(arg(c, idf, "id")) != rid:
                            continue
                        if str(arg(c, "field") or "").strip().lower() != f.lower():
                            continue
                        if loose_value_eq(f, arg(c, "new_value", "value"), v):
                            found = True
                            break
                    if not found:
                        return False

    # the last successful update of every (record, field) must be visible in post,
    # unless the record was deleted afterwards
    for table, (tool, idf) in UPDATE_TOOL.items():
        last = {}
        for c in ok_calls:
            if c.tool == tool:
                key = (norm_id(arg(c, idf, "id")), str(arg(c, "field") or "").strip().lower())
                last[key] = arg(c, "new_value", "value")
        post_recs = post_tables[table].records
        for (rid, f), v in last.items():
            if rid not in post_recs:
                continue  # deleted (deletions are checked above) or never existed
            if rid in changes[table].deleted:
                continue  # id re-used after delete + create
            rec = post_recs[rid]
            fkey = next((k for k in rec if str(k).lower() == f), None)
            if fkey is None:
                continue  # not a stored column; the env would not have applied it
            if not loose_value_eq(fkey, v, rec.get(fkey)):
                return False

    # every successful creation that was not deleted again must be visible in post
    if not creations_visible(ok_calls, post_tables):
        return False

    # creations must be backed by create calls
    ev_calls = [c for c in ok_calls if c.tool == "calendar.create_event"]
    for r in changes["calendar_events"].created:
        if not any(loose_value_eq("participant_email", arg(c, "participant_email"), r.get("participant_email"))
                   and loose_value_eq("event_start", arg(c, "event_start"), r.get("event_start"))
                   for c in ev_calls):
            return False
    if len(changes["calendar_events"].created) > len(ev_calls):
        return False

    tk_calls = [c for c in ok_calls if c.tool == "project_management.create_task"]
    for r in changes["project_tasks"].created:
        if not any(loose_value_eq("task_name", arg(c, "task_name"), r.get("task_name"))
                   and loose_value_eq("assigned_to_email", arg(c, "assigned_to_email"), r.get("assigned_to_email"))
                   for c in tk_calls):
            return False
    if len(changes["project_tasks"].created) > len(tk_calls):
        return False

    cu_calls = [c for c in ok_calls if c.tool == "customer_relationship_manager.add_customer"]
    for r in changes["crm_data"].created:
        if not any(loose_value_eq("customer_name", arg(c, "customer_name"), r.get("customer_name"))
                   for c in cu_calls):
            return False
    if len(changes["crm_data"].created) > len(cu_calls):
        return False

    # e-mails: sending is irreversible -> every successful send must be in the outbox and vice versa
    send_calls = [c for c in ok_calls if c.tool in SEND_TOOLS]
    created_mails = changes["emails"].created
    if len(send_calls) != len(created_mails):
        return False
    call_rcpts = []
    for c in send_calls:
        if c.tool == "email.reply_email":
            orig = pre_ctx.emails.get(norm_id(arg(c, "email_id", "id")))
            call_rcpts.append(loose(orig.get("sender/recipient")) if orig else None)
        else:
            call_rcpts.append(loose(arg(c, "recipient", "to")))
    mail_rcpts = [loose(r.get("sender/recipient")) for r in created_mails]
    pool = list(mail_rcpts)
    unknown = 0
    for rc in call_rcpts:
        if rc is None:
            unknown += 1
            continue
        if rc in pool:
            pool.remove(rc)
        else:
            return False
    if len(pool) != unknown:
        return False
    return True


def _dt_any(v):
    v = _unwrap(v)
    if not isinstance(v, str):
        return None
    t = v.strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(t, fmt)
        except ValueError:
            pass
    return None


def loose_value_eq(field, a, b) -> bool:
    """Lenient equality between a tool argument and a stored value (env may normalise)."""
    if loose(a) == loose(b):
        return True
    if norm_field(field, a) == norm_field(field, b):
        return True
    try:
        if float(str(_unwrap(a)).strip()) == float(str(_unwrap(b)).strip()):
            return True
    except (TypeError, ValueError):
        pass
    da, db = _dt_any(a), _dt_any(b)
    return da is not None and da == db


def creations_visible(ok_calls, post_tables):
    spec = {
        "calendar.create_event": ("calendar_events", "calendar.delete_event", "event_id",
                                  ("participant_email", "event_start")),
        "project_management.create_task": ("project_tasks", "project_management.delete_task", "task_id",
                                           ("task_name", "assigned_to_email")),
        "customer_relationship_manager.add_customer": ("crm_data", "customer_relationship_manager.delete_customer",
                                                       "customer_id", ("customer_name",)),
    }
    for ctool, (table, dtool, idf, keys) in spec.items():
        pool = list(post_tables[table].records.values()) + list(post_tables[table].new)
        for i, c in enumerate(ok_calls):
            if c.tool != ctool:
                continue
            new_id = norm_id(c.result) if isinstance(c.result, (str, int)) else ""
            # deleted later in the trace?
            if new_id and any(d.tool == dtool and norm_id(arg(d, idf, "id")) == new_id for d in ok_calls[i + 1:]):
                continue
            hit = None
            for j, r in enumerate(pool):
                if all(loose_value_eq(k, arg(c, k), r.get(k)) for k in keys):
                    hit = j
                    break
            if hit is None:
                return False
            pool.pop(hit)
    return True


# ----------------------------------------------------------------------------
# entry point
# ----------------------------------------------------------------------------

def _other_state_unchanged(pre, post):
    if set(pre.keys()) != set(post.keys()):
        return False
    for k in pre:
        if k in TABLES:
            a, b = pre[k], post[k]
            if not isinstance(b, dict):
                return False
            for kk in set(a) | set(b):
                if kk in ("seed", "new"):
                    continue
                if json.dumps(a.get(kk), sort_keys=True) != json.dumps(b.get(kk), sort_keys=True):
                    return False
            continue
        if json.dumps(pre[k], sort_keys=True) != json.dumps(post[k], sort_keys=True):
            return False
    return True


def _verify(task_id, pre, post, trace, answer):
    if not isinstance(task_id, str) or not isinstance(pre, dict) or not isinstance(post, dict):
        return FAIL
    task_id = task_id.strip()
    calls = load_trace(trace)
    if not _other_state_unchanged(pre, post):
        return FAIL
    ctx = Ctx(pre)
    pre_tables = {t: load_table(pre, t) for t in TABLES}
    post_tables = {t: load_table(post, t) for t in TABLES}
    changes = {t: compute_changes(pre_tables[t], post_tables[t], t, calls) for t in TABLES}

    specs = expected_specs(task_id, ctx, pre, calls)
    if not any(spec_matches(s, changes, pre_tables, post_tables) for s in specs):
        return FAIL
    if not trace_consistent(changes, calls, ctx, pre_tables, post_tables):
        return FAIL
    return PASS


def verify(task_id: str, pre: dict, post: dict, trace: list, answer: str | None) -> str:
    """Return "PASS" or "FAIL"."""
    try:
        return _verify(task_id, pre, post, trace, answer)
    except Exception:  # never raise
        return FAIL
