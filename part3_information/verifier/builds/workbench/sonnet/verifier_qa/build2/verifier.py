"""Verifier for the 60-task workplace tool-use evaluation (email / calendar / CRM / PM / analytics).

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

Method
------
1. Every task's *expected end state* is computed from `pre` by task-specific rules (see DECISIONS.md):
   a set of deleted seed rows, in-place updates of seed rows, and rows that must have been added.
   Analytics-conditional tasks yield one or two admissible end states.
2. The whole post state is compared with the expected one: every cell of every seed row of emails,
   calendar, CRM and project tasks, plus the set of new rows, plus the read-only tables and plots.
3. The trace is used only for what the end state cannot show: a sent-then-deleted email, a
   deleted-and-recreated record and a created plot.  (Analytics conditions are NOT inferred from it unless
   USE_TRACE_FOR_ANALYTICS is switched on; see ANALYTICS_FACT.)
The agent's final reply is never judged.  Standard library only, no I/O, never raises.
"""

import ast
import difflib
import itertools
import json
import re
from datetime import datetime, timedelta

NOW = datetime(2023, 11, 30, 0, 0, 0)
LAST_DATA_DAY = "2023-11-29"

TABLES = {
    "emails": "email_id",
    "calendar_events": "event_id",
    "crm_data": "customer_id",
    "project_tasks": "task_id",
}
READ_ONLY = ("analytics_data", "directory_emails")

PEOPLE = {
    "aisha": "aisha.chen@atlas.com", "akira": "akira.sato@atlas.com", "amir": "amir.ali@atlas.com",
    "anaya": "anaya.patel@atlas.com", "carlos": "carlos.rodriguez@atlas.com",
    "chenwei": "chenwei.zhang@atlas.com", "dmitri": "dmitri.ivanov@atlas.com",
    "fatima": "fatima.khan@atlas.com", "jinsoo": "jinsoo.kim@atlas.com", "kofi": "kofi.mensah@atlas.com",
    "leila": "leila.azizi@atlas.com", "lena": "lena.schmidt@atlas.com", "luis": "luis.ortiz@atlas.com",
    "nadia": "nadia.moreau@atlas.com", "nia": "nia.johnson@atlas.com", "olga": "olga.petrova@atlas.com",
    "raj": "raj.patel@atlas.com", "santiago": "santiago.martinez@atlas.com",
    "sofia": "sofia.santos@atlas.com", "yuki": "yuki.tanaka@atlas.com",
}

# Fixed facts about the seeded analytics data (the data itself is not part of the specification).
# True / False: the condition of the task is fixed; None: not known to the verifier.
# 109: stated by the environment owner (engaged users < 1 on some day since Sep 10 -> the meeting must be booked).
# 201: not stated; with ~11 visits/day (1000 visits over 2023-09-01..2023-11-29) "more than 3 at any time" holds.
# 096/120/121: not stated -> both admissible end states (action done / nothing changed) are accepted.
ANALYTICS_FACT = {
    "multi_domain/096": None,
    "multi_domain/109": True,
    "multi_domain/120": None,
    "multi_domain/121": None,
    "multi_domain/201": None,
}
ANALYTICS_DEFAULT = {"multi_domain/201": True}
# The owner asked that conditions are NOT inferred from the agent's trace.  The switch below only exists so that
# the (opt-in) alternative -- reading the daily values the analytics tools returned -- stays available.
USE_TRACE_FOR_ANALYTICS = False

SEND_TOOLS = ("send_email", "reply_email", "forward_email")
DELETE_TOOLS = {
    "delete_email": "emails",
    "delete_event": "calendar_events",
    "delete_customer": "crm_data",
    "delete_task": "project_tasks",
}
ID_ARGS = {
    "emails": "email_id", "calendar_events": "event_id",
    "crm_data": "customer_id", "project_tasks": "task_id",
}
FAIL_MARKERS = (
    "not found", "invalid", "error", "fail", "cannot", "can't", "unable", "not provided", "must be",
    "missing", "required", "does not exist", "doesn't exist", "no such", "unknown", "not a valid",
)


# --------------------------------------------------------------------------------------
# generic helpers
# --------------------------------------------------------------------------------------

def _plain(v):
    """Unwrap the environment's {"$type": "Timestamp", "value": ...} cells."""
    if isinstance(v, dict) and "$type" in v and "value" in v:
        return v["value"]
    return v


def _cell(v):
    """Normalise one cell: empty -> None, everything else -> str."""
    v = _plain(v)
    if v is None:
        return None
    if isinstance(v, bool):
        return str(v)
    if isinstance(v, (int, float)):
        return str(v)
    if isinstance(v, str):
        return None if v == "" else v
    return json.dumps(v, sort_keys=True)


def _s(v):
    v = _cell(v)
    return "" if v is None else v


def _ci(v):
    return _s(v).strip().casefold()


def _dt(v):
    try:
        return datetime.strptime(_s(v).strip(), "%Y-%m-%d %H:%M:%S")
    except Exception:
        return None


def _fmt(dt):
    return dt.strftime("%Y-%m-%d %H:%M:%S")


def _addr(first):
    return PEOPLE[first]


# matchers -----------------------------------------------------------------------------

def m_exact(expected):
    e = _s(expected)
    return lambda x: _s(x) == e


def m_text(expected):
    """Dictated (quoted) text: equal except for leading/trailing whitespace."""
    e = _s(expected).strip()
    return lambda x: _s(x).strip() == e


def m_ci(expected):
    """Unquoted / copied-from-data text: equal ignoring case and surrounding whitespace."""
    e = _s(expected).strip().casefold()
    return lambda x: _s(x).strip().casefold() == e


def m_any(_x=None):
    return lambda x: True


def m_in(options):
    opts = {_s(o) for o in options}
    return lambda x: _s(x) in opts


# --------------------------------------------------------------------------------------
# expected end state
# --------------------------------------------------------------------------------------

class Exp:
    """Expected change set relative to the seed state."""

    def __init__(self, label=""):
        self.label = label
        self.deletes = {t: set() for t in TABLES}
        self.updates = {t: {} for t in TABLES}      # table -> id -> {field: matcher}
        self.new = {t: [] for t in TABLES}          # table -> [spec]; spec: callable(row)->bool

    def delete(self, table, rid):
        self.deletes[table].add(rid)

    def update(self, table, rid, field, matcher):
        self.updates[table].setdefault(rid, {})[field] = matcher

    def add(self, table, spec):
        self.new[table].append(spec)

    @property
    def n_emails(self):
        return len(self.new["emails"])


def row_spec(columns, fields):
    """Spec for a new non-email row: given fields must match, all other columns must be empty."""
    cols = [c for c in columns]

    def f(row):
        for c in cols:
            if c in fields:
                if not fields[c](row.get(c)):
                    return False
            elif _cell(row.get(c)) is not None:
                return False
        return True
    return f


def event_spec(name_matcher, email, start, duration):
    cols = ["event_name", "participant_email", "event_start", "duration"]
    return row_spec(cols, {
        "event_name": name_matcher,
        "participant_email": m_ci(email),
        "event_start": m_exact(start),
        "duration": m_exact(str(duration)),
    })


def task_spec(name_matcher, email, list_name, due_options, board):
    cols = ["task_name", "assigned_to_email", "list_name", "due_date", "board"]
    return row_spec(cols, {
        "task_name": name_matcher,
        "assigned_to_email": m_ci(email),
        "list_name": m_exact(list_name),
        "due_date": m_in(due_options),
        "board": m_exact(board),
    })


_PREFIX_RE = {
    "re": re.compile(r"^\s*re\s*:\s*", re.I),
    "fw": re.compile(r"^\s*(?:fwd|fw)\s*:\s*", re.I),
}


def _strip_prefixes(subject, kind):
    s = _s(subject)
    rx = _PREFIX_RE[kind]
    for _ in range(50):
        m = rx.match(s)
        if not m:
            break
        s = s[m.end():]
    return s.strip().casefold()


def _email_base(row, recipient):
    return (_s(row.get("inbox/outbox")).strip().casefold() == "outbox"
            and _s(row.get("sender/recipient")).strip().casefold() == recipient.strip().casefold())


def email_send_spec(recipient, subject, body):
    """send_email with fully dictated subject and body."""
    sm, bm = m_text(subject), m_text(body)

    def f(row):
        return _email_base(row, recipient) and sm(row.get("subject")) and bm(row.get("body"))
    return f


def email_reply_spec(orig, body):
    """A reply to `orig` with dictated body (reply_email, or a composed send_email)."""
    target = _s(orig.get("subject")).strip().casefold()
    recipient = _s(orig.get("sender/recipient"))
    bm = m_text(body)

    def f(row):
        return (_email_base(row, recipient)
                and _strip_prefixes(row.get("subject"), "re") == target
                and bm(row.get("body")))
    return f


def email_forward_spec(orig, recipient, other_bodies):
    """A forward of `orig` to `recipient`: original subject (FW:/Fwd: optional), body contains original verbatim."""
    target = _s(orig.get("subject")).strip().casefold()
    obody = _s(orig.get("body"))

    def f(row):
        if not _email_base(row, recipient):
            return False
        if _strip_prefixes(row.get("subject"), "fw") != target:
            return False
        body = _s(row.get("body"))
        if obody not in body:
            return False
        rest = body.replace(obody, "", 1).strip()
        if len(rest) >= 25:
            for ob in other_bodies:
                if ob == obody or not ob:
                    continue
                if ob in rest:
                    return False
                if abs(len(ob) - len(rest)) <= 0.5 * max(len(ob), 1) + 20:
                    sm = difflib.SequenceMatcher(None, rest, ob, autojunk=False)
                    if sm.real_quick_ratio() >= 0.7 and sm.quick_ratio() >= 0.7 and sm.ratio() >= 0.7:
                        return False
        return True
    return f


# --------------------------------------------------------------------------------------
# pre-state context and task rules
# --------------------------------------------------------------------------------------

class Ctx:
    def __init__(self, pre):
        self.pre = pre
        self.events = {k: dict(v) for k, v in pre["calendar_events"]["seed"].items()}
        self.emails = {k: dict(v) for k, v in pre["emails"]["seed"].items()}
        self.crm = {k: dict(v) for k, v in pre["crm_data"]["seed"].items()}
        self.tasks = {k: dict(v) for k, v in pre["project_tasks"]["seed"].items()}
        self.event_cols = list(pre["calendar_events"].get("columns") or
                               ["event_id", "event_name", "participant_email", "event_start", "duration"])
        self.task_cols = list(pre["project_tasks"].get("columns") or
                              ["task_id", "task_name", "assigned_to_email", "list_name", "due_date", "board"])
        self.event_new_cols = [c for c in self.event_cols if c != "event_id"]
        self.task_new_cols = [c for c in self.task_cols if c != "task_id"]
        self._bodies = None

    # emails ------------------------------------------------------------------------
    def other_bodies(self):
        if self._bodies is None:
            self._bodies = sorted({_s(r.get("body")) for r in self.emails.values()})
        return self._bodies

    def emails_sorted(self):
        return sorted(self.emails.values(), key=lambda r: (_s(r.get("sent_datetime")), _s(r.get("email_id"))))

    def emails_from(self, who):
        a = _addr(who)
        return [r for r in self.emails_sorted() if _ci(r.get("sender/recipient")) == a]

    def emails_about(self, subject):
        s = subject.strip().casefold()
        return [r for r in self.emails_sorted() if _ci(r.get("subject")) == s]

    # calendar ----------------------------------------------------------------------
    def events_sorted(self):
        return sorted(self.events.values(), key=lambda r: (_s(r.get("event_start")), _s(r.get("event_id"))))

    def events_on(self, day):
        return [r for r in self.events_sorted() if _s(r.get("event_start")).startswith(day)]

    def events_with(self, who):
        a = _addr(who)
        return [r for r in self.events_sorted() if _ci(r.get("participant_email")) == a]

    def first_free_slot(self, day, minutes=30):
        """Earliest start on `day` (09:00-18:00) where [start, start+minutes) overlaps no existing event."""
        d0 = datetime.strptime(day, "%Y-%m-%d")
        lo, hi = d0 + timedelta(hours=9), d0 + timedelta(hours=18)
        busy = []
        for r in self.events.values():
            s = _dt(r.get("event_start"))
            try:
                dur = int(float(_s(r.get("duration")) or 0))
            except Exception:
                dur = 0
            if s is not None:
                busy.append((s, s + timedelta(minutes=dur)))
        cands = {lo} | {e for _, e in busy if lo <= e <= hi}
        for c in sorted(cands):
            end = c + timedelta(minutes=minutes)
            if end > hi:
                continue
            if all(not (s < end and c < e) for s, e in busy):
                return c
        return None

    # tasks -------------------------------------------------------------------------
    def tasks_of(self, who, **kw):
        a = _addr(who)
        out = []
        for r in sorted(self.tasks.values(), key=lambda r: (_s(r.get("due_date")), _s(r.get("task_id")))):
            if _ci(r.get("assigned_to_email")) != a:
                continue
            if all(_s(r.get(k)) == v for k, v in kw.items()):
                out.append(r)
        return out

    def overdue_of(self, who):
        return [r for r in self.tasks_of(who)
                if _s(r.get("list_name")) != "Completed" and _s(r.get("due_date")) < "2023-11-30"]

    # crm ---------------------------------------------------------------------------
    def customers(self, **kw):
        out = []
        for r in sorted(self.crm.values(), key=lambda r: _s(r.get("customer_id"))):
            ok = True
            for k, v in kw.items():
                if k == "assigned":
                    ok = ok and _ci(r.get("assigned_to_email")) == _addr(v)
                elif k == "name":
                    ok = ok and _ci(r.get("customer_name")) == v.casefold()
                elif k == "statuses":
                    ok = ok and _s(r.get("status")) in v
                else:
                    ok = ok and _s(r.get(k)) == v
            if ok:
                out.append(r)
        return out


def _rid(row, key):
    return _s(row.get(key))


# analytics ------------------------------------------------------------------------------

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _daily_values(result):
    """Extract {date: float} from an analytics tool result (dict, JSON/py-literal string, or loose text)."""
    out = {}

    def walk(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if isinstance(k, str) and _DATE_RE.match(k.strip()) and not isinstance(v, (dict, list)):
                    try:
                        out[k.strip()] = float(v)
                    except Exception:
                        pass
                else:
                    walk(v)
        elif isinstance(o, (list, tuple)):
            for v in o:
                walk(v)

    if isinstance(result, str):
        parsed = None
        try:
            parsed = json.loads(result)
        except Exception:
            try:
                parsed = ast.literal_eval(result)
            except Exception:
                parsed = None
        if parsed is not None:
            walk(parsed)
        if not out:
            for m in re.finditer(r"""["']?(\d{4}-\d{2}-\d{2})["']?\s*:\s*["']?(-?\d+(?:\.\d+)?)""", result):
                try:
                    out[m.group(1)] = float(m.group(2))
                except Exception:
                    pass
    else:
        walk(result)
    return out


def _day_range(since, last):
    d = datetime.strptime(since, "%Y-%m-%d")
    e = datetime.strptime(last, "%Y-%m-%d")
    days = []
    while d <= e:
        days.append(d.strftime("%Y-%m-%d"))
        d += timedelta(days=1)
    return days


def analytics_condition(trace, tool_suffix, since, op, threshold):
    """True / False if the daily values the tools returned in the trace settle the condition, else None."""
    seen = {}
    for e in trace:
        try:
            if not _call_ok(e):
                continue
            tool = str(e.get("tool", ""))
            if tool.split(".")[-1] != tool_suffix:
                continue
            for d, v in _daily_values(e.get("result")).items():
                if since <= d <= "2023-11-30":
                    seen[d] = v
        except Exception:
            continue
    for d, v in seen.items():
        if (op == "<" and v < threshold) or (op == ">" and v > threshold):
            return True
    days = _day_range(since, LAST_DATA_DAY)
    if days and all(d in seen for d in days):
        return False
    return None


def _condition(tid, trace, tool_suffix, since, op, threshold):
    """Truth of an analytics condition: fixed fact, else (opt-in) trace evidence, else None (unknown)."""
    fact = ANALYTICS_FACT.get(tid)
    if fact is not None:
        return fact
    if USE_TRACE_FOR_ANALYTICS:
        return analytics_condition(trace, tool_suffix, since, op, threshold)
    return None


# rules -----------------------------------------------------------------------------------

def _mk_delete_events(C, rows):
    x = Exp("delete events")
    for r in rows:
        x.delete("calendar_events", _rid(r, "event_id"))
    return [x]


def _met_within(C, who, days):
    lo = NOW - timedelta(days=days)
    for r in C.events_with(who):
        s = _dt(r.get("event_start"))
        if s is not None and lo <= s < NOW:
            return True
    return False


def _create_event_exp(C, name_matcher, who, day, minutes=30, start=None):
    x = Exp("create event")
    if start is None:
        slot = C.first_free_slot(day, minutes)
        if slot is None:
            return None
        start = _fmt(slot)
    x.add("calendar_events", event_spec(name_matcher, _addr(who), start, minutes))
    return x


def _email_exp(spec_list):
    x = Exp("emails")
    for s in spec_list:
        x.add("emails", s)
    return x


def _noop():
    return Exp("no change")


FRIDAYS = ("2023-12-01", "2023-12-08")


def rules(tid, C, trace):
    """Return the list of admissible expected end states (Exp) for the task, or None if unknown."""
    cal, crm, em, pm, md = "calendar", "customer_relationship_manager", "email", "project_management", "multi_domain"
    dom, num = tid.split("/")
    TOM = "2023-12-01"

    # ---------------------------------------------------------------- calendar
    if dom == cal:
        if num == "001":
            evs = C.events_on("2023-12-13")
            return _mk_delete_events(C, evs[:1])
        if num == "016":
            evs = C.events_on("2023-12-08")
            x = Exp("rename last event")
            x.update("calendar_events", _rid(evs[-1], "event_id"), "event_name", m_ci("feedback discussion"))
            return [x]
        if num == "021":
            evs = [r for r in C.events_on("2023-12-04") if _addr("yuki") == _ci(r.get("participant_email"))]
            r = evs[0]
            new = _dt(r.get("event_start")) + timedelta(minutes=90)
            x = Exp("push back")
            x.update("calendar_events", _rid(r, "event_id"), "event_start", m_exact(_fmt(new)))
            return [x]
        if num in ("030", "038", "039"):
            name = {"030": "year-end performance assessment", "038": "quarterly sales review",
                    "039": "team evaluation"}[num]
            cand = [r for r in C.events_sorted()
                    if _ci(r.get("event_name")) == name and (_dt(r.get("event_start")) or NOW) >= NOW]
            return _mk_delete_events(C, cand[:1])
        if num == "060":
            if _met_within(C, "sofia", 3):
                return [_noop()]
            x = _create_event_exp(C, m_any(), "sofia", TOM)
            return [x] if x else None
        if num in ("064", "069"):
            who, days = ("amir", 4) if num == "064" else ("carlos", 7)
            if _met_within(C, who, days):
                return [_noop()]
            x = _create_event_exp(C, m_text("catch-up"), who, TOM)
            return [x] if x else None
        if num == "071":
            evs = [r for r in C.events_on(TOM) if _s(r.get("event_start"))[11:] < "12:00:00"]
            return _mk_delete_events(C, evs)
        if num == "078":
            evs = [r for r in C.events_on("2023-12-05") if _s(r.get("event_start"))[11:] >= "15:00:00"]
            return _mk_delete_events(C, evs)
        if num == "093":
            evs = [r for r in C.events_sorted()
                   if _ci(r.get("event_name")) == "health & wellness expo" and (_dt(r.get("event_start")) or NOW) >= NOW]
            return _mk_delete_events(C, evs)

    # ---------------------------------------------------------------- CRM
    if dom == crm:
        def upd(rows, field, matcher):
            x = Exp("crm update")
            for r in rows:
                x.update("crm_data", _rid(r, "customer_id"), field, matcher)
            return [x]

        if num in ("004", "008"):
            nm = "quinn harris" if num == "004" else "jordan jones"
            return upd(C.customers(name=nm), "status", m_exact("Won"))
        if num == "009":
            return upd(C.customers(name="jamie davis"), "status", m_exact("Lead"))
        if num == "019":
            x = Exp("delete customer")
            for r in C.customers(name="jaden white"):
                x.delete("crm_data", _rid(r, "customer_id"))
            return [x]
        if num == "039":
            return upd(C.customers(name="jamie martin"), "assigned_to_email", m_ci(_addr("sofia")))
        if num == "042":
            return upd(C.customers(assigned="nadia", status="Lead", product_interest="Training"),
                       "assigned_to_email", m_ci(_addr("lena")))
        if num == "047":
            return upd(C.customers(assigned="lena", status="Lead", product_interest="Services"),
                       "assigned_to_email", m_ci(_addr("sofia")))
        if num == "052":
            return upd(C.customers(assigned="nadia", product_interest="Consulting",
                                   statuses=("Qualified", "Proposal")),
                       "assigned_to_email", m_ci(_addr("raj")))
        if num == "063":
            x = Exp("delete customers")
            for r in C.customers(assigned="lena", status="Qualified", product_interest="Hardware"):
                x.delete("crm_data", _rid(r, "customer_id"))
            return [x]
        if num in ("071", "077", "078"):
            prod, weeks = ("Software", 6) if num in ("071", "077") else ("Hardware", 5)
            cutoff = (NOW - timedelta(weeks=weeks)).strftime("%Y-%m-%d")
            rows = [r for r in C.customers(status="Proposal", product_interest=prod)
                    if _s(r.get("last_contact_date")) and _s(r.get("last_contact_date")) <= cutoff]
            return upd(rows, "status", m_exact("Lost"))

    # ---------------------------------------------------------------- email
    if dom == em:
        if num in ("014", "017"):
            who = "nia" if num == "014" else "nadia"
            lo = _fmt(NOW - timedelta(days=4))
            x = Exp("delete emails")
            for r in C.emails_from(who):
                if _s(r.get("sent_datetime")) >= lo:
                    x.delete("emails", _rid(r, "email_id"))
            return [x]
        if num == "028":
            body = ("Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. "
                    "When are you free?\n\nThanks,\n\nSam")
            return [_email_exp([email_send_spec(_addr("dmitri"), "Update on Product Launch Analysis", body)])]
        if num in ("037", "082", "086"):
            if num == "037":
                cand = [r for r in C.emails_from("raj")
                        if _ci(r.get("subject")) == "update on it systems update briefing"]
                body = "Thanks for the update - I will get back to you tomorrow."
            else:
                cand = C.emails_from("chenwei" if num == "082" else "amir")
                body = "Got it, thank you!"
            if not cand:
                return None
            return [_email_exp([email_reply_spec(cand[-1], body)])]
        if num == "049":
            lo, hi = "2023-11-20 00:00:00", "2023-11-27 00:00:00"
            cand = [r for r in C.emails_from("nia")
                    if _ci(r.get("subject")) == "update on introductory call" and lo <= _s(r.get("sent_datetime")) < hi]
            return [_email_exp([email_forward_spec(r, _addr("carlos"), C.other_bodies()) for r in cand])]
        if num in ("054", "056", "072"):
            subj = {"054": "Task Update on Add animation to form submission button",
                    "056": "Task Update on Design logo for blog",
                    "072": "Update on IT Systems Update Briefing"}[num]
            cand = C.emails_about(subj)
            if not cand:
                return None
            last = cand[-1]
            tos = {"054": ["raj"], "056": ["yuki"], "072": ["dmitri", "yuki"]}[num]
            return [_email_exp([email_forward_spec(last, _addr(t), C.other_bodies()) for t in tos])]
        if num in ("068", "069"):
            who, to = ("akira", "anaya") if num == "068" else ("olga", "raj")
            cand = C.emails_from(who)
            if not cand:
                return None
            return [_email_exp([email_forward_spec(cand[-1], _addr(to), C.other_bodies())])]

    # ---------------------------------------------------------------- project management
    if dom == pm:
        if num in ("012", "019"):
            if num == "012":
                nm, who, due = "Create wireframe for dashboard", "jinsoo", "2023-12-04"
            else:
                nm, who, due = "Fix bug in user authentication module", "yuki", "2023-12-06"
            x = Exp("create task")
            x.add("project_tasks", task_spec(m_ci(nm), _addr(who), "Backlog", [due], "Front end"))
            return [x]
        if num in ("033", "034", "035"):
            who = "luis" if num == "034" else "fatima"
            x = Exp("review->completed")
            for r in C.tasks_of(who, list_name="In Review"):
                x.update("project_tasks", _rid(r, "task_id"), "list_name", m_exact("Completed"))
            return [x]
        if num in ("045", "048"):
            who, to = ("santiago", "leila") if num == "045" else ("chenwei", "yuki")
            x = Exp("reassign in progress")
            for r in C.tasks_of(who, list_name="In Progress"):
                x.update("project_tasks", _rid(r, "task_id"), "assigned_to_email", m_ci(_addr(to)))
            return [x]
        if num in ("054", "058"):
            who = "jinsoo" if num == "054" else "santiago"
            x = Exp("in progress->backlog")
            for r in C.tasks_of(who, list_name="In Progress"):
                x.update("project_tasks", _rid(r, "task_id"), "list_name", m_exact("Backlog"))
            return [x]
        if num in ("072", "073", "078"):
            who, to = {"072": ("nia", "olga"), "073": ("anaya", "nia"), "078": ("fatima", "kofi")}[num]
            open_tasks = [r for r in C.tasks_of(who) if _s(r.get("list_name")) != "Completed"]
            if not open_tasks:
                return [_noop()]
            best = min(_s(r.get("due_date")) for r in open_tasks)
            alts = []
            for r in open_tasks:
                if _s(r.get("due_date")) == best:
                    x = Exp("reassign most urgent")
                    x.update("project_tasks", _rid(r, "task_id"), "assigned_to_email", m_ci(_addr(to)))
                    alts.append(x)
            return alts

    # ---------------------------------------------------------------- multi domain
    if dom == md:
        if num == "020":
            cand = [r for r in C.emails_about("Update on Supply Chain Enhancement Workshop")
                    if _s(r.get("sent_datetime")).startswith("2023-10-19")]
            if not cand:
                return None
            sender = _s(cand[-1].get("sender/recipient")).strip().lower()
            x = Exp("event with sender")
            x.add("calendar_events", event_spec(m_text("Update on Supply Chain Enhancement Workshop"), sender,
                                                "2023-12-11 12:00:00", 90))
            return [x]
        if num == "044":
            lo = _fmt(NOW - timedelta(days=2))
            heard = any(_s(r.get("sent_datetime")) >= lo for r in C.emails_from("yuki"))
            if heard:
                return [_noop()]
            x = Exp("catch up with yuki")
            x.add("calendar_events", event_spec(m_text("Catch up with yuki"), _addr("yuki"), "2023-12-01 15:30:00", 30))
            return [x]
        if num in ("051", "056"):
            who = "fatima" if num == "051" else "yuki"
            past = [r for r in C.events_with(who) if (_dt(r.get("event_start")) or NOW) < NOW]
            long_ago = (not past) or (NOW - _dt(past[-1].get("event_start")) > timedelta(days=10))
            if not long_ago:
                return [_noop()]
            return [_email_exp([email_send_spec(
                _addr(who), "Catch up soon?",
                "We haven't caught up in a while - can you send some availability over next week?")])]
        if num == "071":
            if C.overdue_of("kofi"):
                return [_email_exp([email_send_spec(
                    _addr("kofi"), "Overdue tasks",
                    "You have a few overdue tasks - can you update me on them?")])]
            return [_email_exp([email_send_spec(
                _addr("kofi"), "Good work this sprint",
                "Nice work keeping on top of your tasks this sprint!")])]
        if num in ("084", "089"):
            who = "olga" if num == "084" else "carlos"
            if not C.overdue_of(who):
                return [_noop()]
            x = _create_event_exp(C, m_text("Catch up on overdue tasks"), who, TOM)
            return [x] if x else None
        if num == "096":
            act = _email_exp([email_send_spec(
                "jinsoo.kim@atlas.com", "Update on average session duration",
                "I noticed average session duration was less than 41 - can you update me?")])
            cond = _condition(tid, trace, "get_average_session_duration", "2023-10-17", "<", 41.0)
            return _branch(cond, act, _noop())
        if num == "109":
            x = _create_event_exp(C, m_text("Discuss engaged users"), "nadia", TOM)
            cond = _condition(tid, trace, "engaged_users_count", "2023-09-10", "<", 1.0)
            if cond is False:
                return [_noop()]
            return [x] if x else None      # condition is true (stated by the environment owner)
        if num in ("120", "121"):
            counts = {}
            for r in C.tasks.values():
                if _s(r.get("board")) == "Front end" and _s(r.get("list_name")) == "Completed":
                    a = _ci(r.get("assigned_to_email"))
                    counts[a] = counts.get(a, 0) + 1
            if not counts:
                return None
            top = max(counts.values())
            alts = []
            for a, n in counts.items():
                if n == top:
                    x = Exp("improve avg session duration")
                    x.add("project_tasks", task_spec(m_text("Improve average session duration"), a,
                                                     "Backlog", FRIDAYS, "Front end"))
                    alts.append(x)
            since, thr = ("2023-11-27", 19.0) if num == "120" else ("2023-10-03", 41.0)
            cond = _condition(tid, trace, "get_average_session_duration", since, ">", thr)
            if cond is True:
                return alts
            if cond is False:
                return [_noop()]
            return alts + [_noop()]
        if num == "201":
            true_exp = Exp("visits good")
            true_exp.add("project_tasks", task_spec(m_text("Improve total visits"), _addr("kofi"), "Backlog",
                                                    FRIDAYS, "Front end"))
            slot = C.first_free_slot(TOM, 30)
            if slot is None:
                return None
            true_exp.add("calendar_events", event_spec(m_text("Discuss total visits"), _addr("kofi"), _fmt(slot), 30))
            false_exp = _email_exp([email_send_spec(
                _addr("kofi"), "New leads for you",
                "total visits looks good, so there are new leads for you")])
            for r in C.customers(assigned="sofia", status="Lead"):
                false_exp.update("crm_data", _rid(r, "customer_id"), "assigned_to_email", m_ci(_addr("kofi")))
            cond = _condition(tid, trace, "total_visits_count", "2023-09-18", ">", 3.0)
            if cond is None:
                cond = ANALYTICS_DEFAULT.get(tid, True)
            return [true_exp] if cond else [false_exp]
    return None


def _branch(cond, act, noop):
    if cond is True:
        return [act]
    if cond is False:
        return [noop]
    return [act, noop]


# --------------------------------------------------------------------------------------
# comparing the post state with an expected end state
# --------------------------------------------------------------------------------------

def _row_equal_strict(a, b):
    keys = set(a) | set(b)
    for k in keys:
        if _cell(a.get(k)) != _cell(b.get(k)):
            return False
    return True


def _match_new(rows, specs):
    """Perfect matching between actual new rows and expected specs."""
    if len(rows) != len(specs):
        return False
    if not rows:
        return True
    n = len(rows)
    ok = [[bool(specs[j](rows[i])) for j in range(n)] for i in range(n)]
    for i in range(n):
        if not any(ok[i]):
            return False
    for perm in itertools.permutations(range(n)):
        if all(ok[i][perm[i]] for i in range(n)):
            return True
    return False


def _table_matches(table, idkey, pre_t, post_t, exp):
    pre_seed = pre_t["seed"]
    post_seed = post_t["seed"]
    post_new = post_t["new"]
    deleted = exp.deletes[table]
    expected_ids = {k for k in pre_seed if k not in deleted}
    if set(post_seed.keys()) != expected_ids:
        return False
    upd = exp.updates[table]
    for rid in upd:
        if rid not in pre_seed or rid in deleted:
            return False
    for rid in expected_ids:
        pre_row, post_row = pre_seed[rid], post_seed[rid]
        if not isinstance(post_row, dict):
            return False
        fields = upd.get(rid, {})
        keys = (set(pre_row) | set(post_row)) - {idkey}     # the id is the dict key; checked above
        for k in keys:
            if k in fields:
                if not fields[k](post_row.get(k)):
                    return False
            elif _cell(pre_row.get(k)) != _cell(post_row.get(k)):
                return False
        for k in fields:
            if k not in keys:
                return False
    rows = []
    for r in post_new:
        if not isinstance(r, dict):
            return False
        r2 = {k: v for k, v in r.items() if k != idkey}
        rows.append(r2)
    return _match_new(rows, exp.new[table])


# --------------------------------------------------------------------------------------
# trace checks
# --------------------------------------------------------------------------------------

def _call_ok(e):
    if not isinstance(e, dict) or not e.get("ok"):
        return False
    r = e.get("result")
    if isinstance(r, str):
        low = r.lower()
        if "success" in low:
            return True
        if any(m in low for m in FAIL_MARKERS):
            return False
    return True


def _norm_id(v):
    s = str(v).strip()
    if s.isdigit():
        return s.zfill(8)
    return s


def _trace_ok(trace, exp, pre):
    sends = 0
    for e in trace:
        if not isinstance(e, dict):
            return False
        if not _call_ok(e):
            continue
        tool = str(e.get("tool", ""))
        base = tool.split(".")[-1]
        args = e.get("args")
        args = args if isinstance(args, dict) else {}
        if base in SEND_TOOLS:
            sends += 1
        elif base == "create_plot":
            return False
        elif base in DELETE_TOOLS:
            table = DELETE_TOOLS[base]
            rid = args.get(ID_ARGS[table])
            if rid is None and args:
                rid = next(iter(args.values()))
            if rid is None:
                continue
            rid = _norm_id(rid)
            if rid in pre[table]["seed"] and rid not in exp.deletes[table]:
                return False      # deleted a record that has to stay (even if re-created under the same id)
    return sends == exp.n_emails


# --------------------------------------------------------------------------------------
# entry point
# --------------------------------------------------------------------------------------

def _structure_ok(state):
    if not isinstance(state, dict):
        return False
    for t in TABLES:
        tb = state.get(t)
        if not isinstance(tb, dict) or not isinstance(tb.get("seed"), dict) or not isinstance(tb.get("new"), list):
            return False
    for t in READ_ONLY:
        if not isinstance(state.get(t), dict):
            return False
    if not isinstance(state.get("plots_data"), dict):
        return False
    return True


def _verify(task_id, pre, post, trace, answer):
    if not (_structure_ok(pre) and _structure_ok(post)):
        return False
    if not isinstance(trace, list) or not all(isinstance(e, dict) for e in trace):
        return False
    # read-only tables and plots must be untouched
    for t in READ_ONLY:
        if post[t] != pre[t]:
            return False
    if post["plots_data"].get("file_paths", []) != pre["plots_data"].get("file_paths", []):
        return False
    ctx = Ctx(pre)
    alts = rules(str(task_id), ctx, trace)
    if not alts:
        return False
    for exp in alts:
        if not _trace_ok(trace, exp, pre):
            continue
        if all(_table_matches(t, TABLES[t], pre[t], post[t], exp) for t in TABLES):
            return True
    return False


def verify(task_id, pre, post, trace, answer):
    """Return "PASS" or "FAIL" (never raises)."""
    try:
        return "PASS" if _verify(task_id, pre, post, trace, answer) else "FAIL"
    except Exception:
        return "FAIL"
