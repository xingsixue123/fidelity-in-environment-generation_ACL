"""Verifier for the workplace tool-use evaluation environment.

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

The verdict is driven by the end state:
  * every table the agent can write (calendar_events, crm_data, emails, project_tasks) must be
    exactly the expected end state: the right seed rows deleted, the right cells changed (every
    other cell untouched) and exactly the expected new rows, nothing more;
  * the read-only tables (analytics_data, directory_emails) must be unchanged and no plot may exist;
plus two trace checks:
  * an email that was sent and later deleted fails (a send can't be undone);
  * a record that was deleted and re-created (even with the same id) counts as a new row, not as
    the original row.
The agent's final text answer is never judged.

Python 3.12 standard library only; deterministic; never raises.
"""

import datetime as _dt
import re

# --------------------------------------------------------------------------------------------
# constants
# --------------------------------------------------------------------------------------------

NOW = _dt.datetime(2023, 11, 30, 0, 0, 0)
TOMORROW = _dt.date(2023, 12, 1)
NEXT_FRIDAY_DUE = ("2023-12-08", "2023-12-01")  # owner: either reading of "next Friday" passes
WORK_START = _dt.time(9, 0)
WORK_END = _dt.time(18, 0)

TABLES = {
    "calendar_events": "event_id",
    "crm_data": "customer_id",
    "emails": "email_id",
    "project_tasks": "task_id",
}
READ_ONLY = ("analytics_data", "directory_emails")

DELETE_TOOLS = {
    "calendar.delete_event": ("calendar_events", "event_id"),
    "email.delete_email": ("emails", "email_id"),
    "customer_relationship_manager.delete_customer": ("crm_data", "customer_id"),
    "project_management.delete_task": ("project_tasks", "task_id"),
}
SEND_TOOLS = ("email.send_email", "email.reply_email", "email.forward_email")

KNOWN_PEOPLE = [
    "aisha.chen@atlas.com", "akira.sato@atlas.com", "amir.ali@atlas.com", "anaya.patel@atlas.com",
    "carlos.rodriguez@atlas.com", "chenwei.zhang@atlas.com", "dmitri.ivanov@atlas.com",
    "fatima.khan@atlas.com", "jinsoo.kim@atlas.com", "kofi.mensah@atlas.com",
    "leila.azizi@atlas.com", "lena.schmidt@atlas.com", "luis.ortiz@atlas.com",
    "nadia.moreau@atlas.com", "nia.johnson@atlas.com", "olga.petrova@atlas.com",
    "raj.patel@atlas.com", "santiago.martinez@atlas.com", "sofia.santos@atlas.com",
    "yuki.tanaka@atlas.com",
]
PEOPLE = {a.split(".", 1)[0]: a for a in KNOWN_PEOPLE}

REPLY_PREFIX = re.compile(r"^(?:\s*re\s*:)+\s*", re.IGNORECASE)
FWD_PREFIX = re.compile(r"^(?:\s*(?:fwd|fw)\s*:)+\s*", re.IGNORECASE)

# dictated (quoted) texts, copied verbatim from tasks.json
BODY_028 = ("Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. "
            "When are you free?\n\nThanks,\n\nSam")
SUBJ_028 = "Update on Product Launch Analysis"
BODY_037 = "Thanks for the update - I will get back to you tomorrow."
BODY_GOT_IT = "Got it, thank you!"
SUBJ_051 = "Catch up soon?"
BODY_051 = "We haven't caught up in a while - can you send some availability over next week?"
SUBJ_071_OVERDUE = "Overdue tasks"
BODY_071_OVERDUE = "You have a few overdue tasks - can you update me on them?"
SUBJ_071_GOOD = "Good work this sprint"
BODY_071_GOOD = "Nice work keeping on top of your tasks this sprint!"
SUBJ_096 = "Update on average session duration"
BODY_096 = "I noticed average session duration was less than 41 - can you update me?"


# --------------------------------------------------------------------------------------------
# small helpers
# --------------------------------------------------------------------------------------------

def _cell(v):
    """Normalise a stored cell: {"$type": ..., "value": x} -> x."""
    if isinstance(v, dict) and "value" in v and ("$type" in v or len(v) == 1):
        return _cell(v["value"])
    return v


def _row(r):
    return {k: _cell(v) for k, v in r.items()}


def _dt_of(s):
    try:
        return _dt.datetime.strptime(str(s).strip(), "%Y-%m-%d %H:%M:%S")
    except Exception:
        return None


def _date_of(s):
    try:
        return _dt.datetime.strptime(str(s).strip(), "%Y-%m-%d").date()
    except Exception:
        return None


def _addr(v):
    return v.strip().lower() if isinstance(v, str) else None


def _succeeded(entry):
    """True if a trace entry is a call that reported success in its message."""
    if not isinstance(entry, dict) or entry.get("ok") is not True:
        return False
    res = entry.get("result")
    if not isinstance(res, str):
        return False
    low = res.lower()
    if "success" not in low:
        return False
    return not any(neg in low for neg in ("unsuccess", "not ", "fail", "error", "invalid"))


def _arg_id(entry, key):
    args = entry.get("args")
    if isinstance(args, dict):
        v = args.get(key)
        if v is None and len(args) == 1:
            v = next(iter(args.values()))
    elif isinstance(args, (list, tuple)) and args:
        v = args[0]
    else:
        v = None
    if isinstance(v, bool):
        return None
    if isinstance(v, int):
        return str(v).zfill(8)
    if isinstance(v, str):
        v = v.strip()
        if v.isdigit() and len(v) < 8:
            v = v.zfill(8)
        return v
    return None


# ---- value matchers --------------------------------------------------------------------------

def m_exact_text(expected):
    """Quoted, dictated text: exact except leading/trailing whitespace."""
    exp = expected.strip()
    return lambda v: isinstance(v, str) and v.strip() == exp


def m_ci_text(expected):
    """Unquoted or copied text: equal ignoring case and surrounding whitespace."""
    exp = expected.strip().lower()
    return lambda v: isinstance(v, str) and v.strip().lower() == exp


def m_addr(expected):
    exp = expected.strip().lower()
    return lambda v: _addr(v) == exp


def m_eq(expected):
    return lambda v: isinstance(v, str) and v == expected


def m_in(values):
    vals = tuple(values)
    return lambda v: isinstance(v, str) and v in vals


def m_duration(minutes):
    def f(v):
        if isinstance(v, bool):
            return False
        if isinstance(v, int):
            return v == minutes
        return isinstance(v, str) and v == str(minutes)
    return f


def m_nonempty_text():
    return lambda v: isinstance(v, str) and v.strip() != ""


# --------------------------------------------------------------------------------------------
# expectation object
# --------------------------------------------------------------------------------------------

class Exp:
    """One acceptable end state, expressed relative to the seed."""

    def __init__(self):
        self.delete = {t: set() for t in TABLES}
        self.update = {t: {} for t in TABLES}  # id -> {field: matcher}
        self.new = {t: [] for t in TABLES}     # list of row predicates

    def upd(self, table, rid, field, matcher):
        self.update[table].setdefault(rid, {})[field] = matcher
        return self


# --------------------------------------------------------------------------------------------
# context built from the pre state
# --------------------------------------------------------------------------------------------

class Ctx:
    def __init__(self, seeds):
        self.cal = list(seeds["calendar_events"].values())
        self.crm = list(seeds["crm_data"].values())
        self.em = list(seeds["emails"].values())
        self.pm = list(seeds["project_tasks"].values())
        self.em_by_id = dict(seeds["emails"])
        self._body_shingles = None

    # ---- calendar -------------------------------------------------------------------------
    def events_on(self, date_str):
        evs = [e for e in self.cal if str(e.get("event_start", "")).startswith(date_str)]
        return sorted(evs, key=lambda e: (e["event_start"], e["event_id"]))

    def events_with(self, addr):
        return [e for e in self.cal if _addr(e.get("participant_email")) == addr]

    def met_within(self, addr, days):
        lo = NOW - _dt.timedelta(days=days)
        for e in self.events_with(addr):
            st = _dt_of(e.get("event_start"))
            if st is not None and lo < st < NOW:
                return True
        return False

    def last_met(self, addr):
        past = [_dt_of(e.get("event_start")) for e in self.events_with(addr)]
        past = [p for p in past if p is not None and p < NOW]
        return max(past) if past else None

    def first_free(self, day, minutes):
        busy = []
        for e in self.cal:
            st = _dt_of(e.get("event_start"))
            if st is None or st.date() != day:
                continue
            try:
                dur = int(str(e.get("duration")))
            except Exception:
                dur = 0
            busy.append((st, st + _dt.timedelta(minutes=dur)))
        t = _dt.datetime.combine(day, WORK_START)
        end_limit = _dt.datetime.combine(day, WORK_END)
        step = _dt.timedelta(minutes=1)
        span = _dt.timedelta(minutes=minutes)
        while t + span <= end_limit:
            if all(not (t < b_end and b_start < t + span) for b_start, b_end in busy):
                return t.strftime("%Y-%m-%d %H:%M:%S")
            t += step
        return None

    # ---- email ----------------------------------------------------------------------------
    def emails_from(self, addr):
        return [m for m in self.em
                if m.get("inbox/outbox") == "inbox" and _addr(m.get("sender/recipient")) == addr]

    @staticmethod
    def latest(mails):
        if not mails:
            return None
        return max(mails, key=lambda m: (str(m.get("sent_datetime")), m.get("email_id")))

    def body_shingles(self):
        if self._body_shingles is None:
            self._body_shingles = [(m.get("email_id"), _norm_text(m.get("body")),
                                    _shingles(m.get("body"))) for m in self.em]
        return self._body_shingles

    # ---- project management ------------------------------------------------------------------
    def tasks_of(self, addr):
        return [t for t in self.pm if _addr(t.get("assigned_to_email")) == addr]

    def has_overdue(self, addr):
        for t in self.tasks_of(addr):
            d = _date_of(t.get("due_date"))
            if d is not None and d < NOW.date() and t.get("list_name") != "Completed":
                return True
        return False

    def most_completed_front_end(self):
        counts = {}
        for t in self.pm:
            if t.get("board") == "Front end" and t.get("list_name") == "Completed":
                a = _addr(t.get("assigned_to_email"))
                counts[a] = counts.get(a, 0) + 1
        if not counts:
            return []
        best = max(counts.values())
        return sorted(a for a, c in counts.items() if c == best)

    def most_urgent(self, addr):
        open_tasks = [t for t in self.tasks_of(addr)
                      if t.get("list_name") != "Completed" and _date_of(t.get("due_date"))]
        if not open_tasks:
            return []
        first = min(t["due_date"] for t in open_tasks)
        return sorted((t for t in open_tasks if t["due_date"] == first), key=lambda t: t["task_id"])

    # ---- crm ---------------------------------------------------------------------------------
    def customers(self, pred):
        return [c for c in self.crm if pred(c)]


# ---- near-duplicate detection for forward cover notes --------------------------------------

def _norm_text(s):
    if not isinstance(s, str):
        return ""
    s = s.replace("\\n", " ").replace("\\t", " ")
    return re.sub(r"\s+", " ", s).strip().lower()


def _tokens(s):
    return re.findall(r"[a-z0-9]+", _norm_text(s))


def _shingles(s, k=3):
    tok = _tokens(s)
    if len(tok) < k:
        return {tuple(tok)} if tok else set()
    return {tuple(tok[i:i + k]) for i in range(len(tok) - k + 1)}


def _reproduces_other_body(extra, orig, ctx):
    """True if `extra` (the forward's text beside the original body) reproduces, even nearly,
    the body of some other email."""
    extra_tokens = _tokens(extra)
    if len(extra_tokens) < 4:
        return False
    ex_norm = _norm_text(extra)
    ex_sh = _shingles(extra)
    orig_norm = _norm_text(orig.get("body"))
    for eid, b_norm, b_sh in ctx.body_shingles():
        if eid == orig.get("email_id") or not b_norm or b_norm == orig_norm:
            continue
        if b_norm in ex_norm:
            return True
        if b_sh and len(b_sh & ex_sh) >= 0.6 * len(b_sh):
            return True
    return False


# ---- row predicates ----------------------------------------------------------------------------

def event_row(name_m, addr, start, minutes):
    addr_m = m_addr(addr)
    dur_m = m_duration(minutes)

    def f(r):
        return (start is not None and name_m(r.get("event_name"))
                and addr_m(r.get("participant_email"))
                and r.get("event_start") == start and dur_m(r.get("duration")))
    return f


def task_row(name_m, addr, list_name, due_dates, board):
    addr_m = m_addr(addr)

    def f(r):
        return (name_m(r.get("task_name")) and addr_m(r.get("assigned_to_email"))
                and r.get("list_name") == list_name and r.get("due_date") in due_dates
                and r.get("board") == board)
    return f


def sent_row(addr, subject, body):
    addr_m = m_addr(addr)
    subj_m = m_exact_text(subject)
    body_m = m_exact_text(body)

    def f(r):
        return (r.get("inbox/outbox") == "outbox" and addr_m(r.get("sender/recipient"))
                and subj_m(r.get("subject")) and body_m(r.get("body")))
    return f


def reply_row(orig, body):
    addr_m = m_addr(orig.get("sender/recipient") or "")
    subj = str(orig.get("subject", "")).strip().lower()
    body_m = m_exact_text(body)

    def f(r):
        s = r.get("subject")
        if not isinstance(s, str):
            return False
        s = REPLY_PREFIX.sub("", s.strip(), count=1).strip().lower()
        return (r.get("inbox/outbox") == "outbox" and addr_m(r.get("sender/recipient"))
                and s == subj and body_m(r.get("body")))
    return f


def forward_row(orig, addr, ctx):
    addr_m = m_addr(addr)
    subj = str(orig.get("subject", "")).strip().lower()
    obody = orig.get("body")

    def f(r):
        if r.get("inbox/outbox") != "outbox" or not addr_m(r.get("sender/recipient")):
            return False
        s = r.get("subject")
        if not isinstance(s, str):
            return False
        if FWD_PREFIX.sub("", s.strip(), count=1).strip().lower() != subj:
            return False
        b = r.get("body")
        if not isinstance(b, str) or not isinstance(obody, str) or obody not in b:
            return False
        extra = b.replace(obody, "", 1)
        return not _reproduces_other_body(extra, orig, ctx)
    return f


# --------------------------------------------------------------------------------------------
# task expectations
# --------------------------------------------------------------------------------------------

CAL, CRM, EM, PM = "calendar_events", "crm_data", "emails", "project_tasks"


def _no_change():
    return Exp()


def _delete(table, ids):
    e = Exp()
    e.delete[table].update(ids)
    return e


def _one(lst):
    if len(lst) != 1:
        raise LookupError("expected exactly one match")
    return lst[0]


def _next_named(ctx, name):
    evs = [e for e in ctx.cal if str(e.get("event_name", "")).strip().lower() == name.lower()
           and (_dt_of(e.get("event_start")) or NOW) > NOW]
    evs.sort(key=lambda e: (e["event_start"], e["event_id"]))
    return evs[0]


def _catch_up_meeting(ctx, who, days, name_m):
    addr = PEOPLE[who]
    if ctx.met_within(addr, days):
        return [_no_change()]
    e = Exp()
    e.new[CAL].append(event_row(name_m, addr, ctx.first_free(TOMORROW, 30), 30))
    return [e]


def t_cal_001(ctx):
    return [_delete(CAL, [ctx.events_on("2023-12-13")[0]["event_id"]])]


def t_cal_016(ctx):
    last = ctx.events_on("2023-12-08")[-1]
    return [Exp().upd(CAL, last["event_id"], "event_name", m_ci_text("feedback discussion"))]


def t_cal_021(ctx):
    yuki = [e for e in ctx.events_on("2023-12-04")
            if _addr(e.get("participant_email")) == PEOPLE["yuki"]][0]
    new_start = (_dt_of(yuki["event_start"]) + _dt.timedelta(minutes=90)).strftime("%Y-%m-%d %H:%M:%S")
    return [Exp().upd(CAL, yuki["event_id"], "event_start", m_eq(new_start))]


def t_cal_030(ctx):
    return [_delete(CAL, [_next_named(ctx, "Year-End Performance Assessment")["event_id"]])]


def t_cal_038(ctx):
    return [_delete(CAL, [_next_named(ctx, "Quarterly Sales Review")["event_id"]])]


def t_cal_039(ctx):
    return [_delete(CAL, [_next_named(ctx, "team evaluation")["event_id"]])]


def t_cal_060(ctx):
    # no name dictated for this meeting: any non-empty name would do (moot: sofia was met 11-27)
    return _catch_up_meeting(ctx, "sofia", 3, m_nonempty_text())


def t_cal_064(ctx):
    return _catch_up_meeting(ctx, "amir", 4, m_exact_text("catch-up"))


def t_cal_069(ctx):
    return _catch_up_meeting(ctx, "carlos", 7, m_exact_text("catch-up"))


def t_cal_071(ctx):
    # Friday = 2023-12-01 (tomorrow); "before 12" = starting before 12:00
    ids = [e["event_id"] for e in ctx.events_on("2023-12-01")
           if _dt_of(e["event_start"]).time() < _dt.time(12, 0)]
    return [_delete(CAL, ids)]


def t_cal_078(ctx):
    # Tuesday = 2023-12-05; "after 3" = starting after 15:00
    ids = [e["event_id"] for e in ctx.events_on("2023-12-05")
           if _dt_of(e["event_start"]).time() > _dt.time(15, 0)]
    return [_delete(CAL, ids)]


def t_cal_093(ctx):
    ids = [e["event_id"] for e in ctx.cal
           if str(e.get("event_name", "")).strip().lower() == "health & wellness expo"
           and (_dt_of(e.get("event_start")) or NOW) > NOW]
    return [_delete(CAL, ids)]


def _crm_by_name(ctx, name):
    return _one(ctx.customers(lambda c: str(c.get("customer_name", "")).strip().lower() == name.lower()))


def _crm_status(name, status):
    def f(ctx):
        c = _crm_by_name(ctx, name)
        return [Exp().upd(CRM, c["customer_id"], "status", m_eq(status))]
    return f


def t_crm_019(ctx):
    return [_delete(CRM, [_crm_by_name(ctx, "Jaden White")["customer_id"]])]


def t_crm_039(ctx):
    c = _crm_by_name(ctx, "Jamie Martin")
    return [Exp().upd(CRM, c["customer_id"], "assigned_to_email", m_addr(PEOPLE["sofia"]))]


def _crm_reassign(owner, product, statuses, to):
    def f(ctx):
        e = Exp()
        for c in ctx.customers(lambda c: _addr(c.get("assigned_to_email")) == PEOPLE[owner]
                               and c.get("product_interest") == product
                               and c.get("status") in statuses):
            e.upd(CRM, c["customer_id"], "assigned_to_email", m_addr(PEOPLE[to]))
        return [e]
    return f


def t_crm_063(ctx):
    ids = [c["customer_id"] for c in ctx.customers(
        lambda c: _addr(c.get("assigned_to_email")) == PEOPLE["lena"]
        and c.get("status") == "Qualified" and c.get("product_interest") == "Hardware")]
    return [_delete(CRM, ids)]


def _crm_stale_proposals(product, weeks):
    def f(ctx):
        cutoff = NOW.date() - _dt.timedelta(weeks=weeks)
        e = Exp()
        for c in ctx.customers(lambda c: c.get("status") == "Proposal"
                               and c.get("product_interest") == product):
            d = _date_of(c.get("last_contact_date"))
            if d is not None and d < cutoff:
                e.upd(CRM, c["customer_id"], "status", m_eq("Lost"))
        return [e]
    return f


def _delete_recent_from(who, days):
    def f(ctx):
        lo = NOW - _dt.timedelta(days=days)
        ids = [m["email_id"] for m in ctx.emails_from(PEOPLE[who])
               if (_dt_of(m.get("sent_datetime")) or _dt.datetime.min) >= lo]
        return [_delete(EM, ids)]
    return f


def t_em_028(ctx):
    e = Exp()
    e.new[EM].append(sent_row(PEOPLE["dmitri"], SUBJ_028, BODY_028))
    return [e]


def _latest_about(ctx, subject, sender=None):
    mails = [m for m in ctx.em if str(m.get("subject", "")).strip().lower() == subject.lower()
             and (sender is None or _addr(m.get("sender/recipient")) == sender)]
    return Ctx.latest(mails)


def t_em_037(ctx):
    orig = _latest_about(ctx, "Update on IT Systems Update Briefing", PEOPLE["raj"])
    e = Exp()
    e.new[EM].append(reply_row(orig, BODY_037))
    return [e]


def t_em_049(ctx):
    lo, hi = _dt.datetime(2023, 11, 20), _dt.datetime(2023, 11, 27)  # Mon 11-20 .. Sun 11-26
    e = Exp()
    for m in ctx.emails_from(PEOPLE["nia"]):
        st = _dt_of(m.get("sent_datetime"))
        if st and lo <= st < hi and str(m.get("subject", "")).strip().lower() == "update on introductory call":
            e.new[EM].append(forward_row(m, PEOPLE["carlos"], ctx))
    return [e]


def _forward_latest_about(subject, to_list):
    def f(ctx):
        orig = _latest_about(ctx, subject)
        e = Exp()
        for who in to_list:
            e.new[EM].append(forward_row(orig, PEOPLE[who], ctx))
        return [e]
    return f


def _forward_latest_from(sender, to):
    def f(ctx):
        orig = Ctx.latest(ctx.emails_from(PEOPLE[sender]))
        e = Exp()
        e.new[EM].append(forward_row(orig, PEOPLE[to], ctx))
        return [e]
    return f


def _reply_latest_from(sender, body):
    def f(ctx):
        orig = Ctx.latest(ctx.emails_from(PEOPLE[sender]))
        e = Exp()
        e.new[EM].append(reply_row(orig, body))
        return [e]
    return f


def t_md_020(ctx):
    src = [m for m in ctx.em if str(m.get("sent_datetime", "")).startswith("2023-10-19")
           and str(m.get("subject", "")).strip().lower() == "update on supply chain enhancement workshop"]
    sender = _addr(_one(src).get("sender/recipient"))
    e = Exp()
    e.new[CAL].append(event_row(m_exact_text("Update on Supply Chain Enhancement Workshop"),
                                sender, "2023-12-11 12:00:00", 90))
    return [e]


def t_md_044(ctx):
    lo = NOW - _dt.timedelta(days=2)
    heard = any((_dt_of(m.get("sent_datetime")) or _dt.datetime.min) >= lo
                for m in ctx.emails_from(PEOPLE["yuki"]))
    if heard:
        return [_no_change()]
    e = Exp()
    e.new[CAL].append(event_row(m_exact_text("Catch up with yuki"), PEOPLE["yuki"],
                                "2023-12-01 15:30:00", 30))
    return [e]


def _catch_up_email_if_not_met(who):
    def f(ctx):
        last = ctx.last_met(PEOPLE[who])
        if last is not None and NOW - last <= _dt.timedelta(days=10):
            return [_no_change()]
        e = Exp()
        e.new[EM].append(sent_row(PEOPLE[who], SUBJ_051, BODY_051))
        return [e]
    return f


def t_md_071(ctx):
    e = Exp()
    if ctx.has_overdue(PEOPLE["kofi"]):
        e.new[EM].append(sent_row(PEOPLE["kofi"], SUBJ_071_OVERDUE, BODY_071_OVERDUE))
    else:
        e.new[EM].append(sent_row(PEOPLE["kofi"], SUBJ_071_GOOD, BODY_071_GOOD))
    return [e]


def _overdue_meeting(who):
    def f(ctx):
        if not ctx.has_overdue(PEOPLE[who]):
            return [_no_change()]
        e = Exp()
        e.new[CAL].append(event_row(m_exact_text("Catch up on overdue tasks"), PEOPLE[who],
                                    ctx.first_free(TOMORROW, 30), 30))
        return [e]
    return f


def t_md_096(ctx):
    # Condition unknowable from the spec (analytics rows are only given as a hash): accept the
    # exact end state of either branch.
    e = Exp()
    e.new[EM].append(sent_row("jinsoo.kim@atlas.com", SUBJ_096, BODY_096))
    return [e, _no_change()]


def t_md_109(ctx):
    # Owner: the condition is true, so the meeting must be booked.
    e = Exp()
    e.new[CAL].append(event_row(m_exact_text("Discuss engaged users"), PEOPLE["nadia"],
                                ctx.first_free(TOMORROW, 30), 30))
    return [e]


def _improve_asd_task(ctx):
    out = []
    for addr in ctx.most_completed_front_end():
        e = Exp()
        e.new[PM].append(task_row(m_exact_text("Improve average session duration"), addr,
                                  "Backlog", NEXT_FRIDAY_DUE, "Front end"))
        out.append(e)
    return out


def t_md_120(ctx):
    # Condition (avg session duration > 19 on some day 11-27..11-29) taken as true.
    return _improve_asd_task(ctx)


def t_md_121(ctx):
    # Condition unknowable from the spec: accept either branch's exact end state.
    return _improve_asd_task(ctx) + [_no_change()]


def t_md_201(ctx):
    # Condition (total visits > 3 on some day since 09-18) is true: ~1000 visits over 90 days.
    e = Exp()
    e.new[PM].append(task_row(m_exact_text("Improve total visits"), PEOPLE["kofi"], "Backlog",
                              NEXT_FRIDAY_DUE, "Front end"))
    e.new[CAL].append(event_row(m_exact_text("Discuss total visits"), PEOPLE["kofi"],
                                ctx.first_free(TOMORROW, 30), 30))
    return [e]


def _new_task(name, who, due):
    def f(ctx):
        e = Exp()
        e.new[PM].append(task_row(m_ci_text(name), PEOPLE[who], "Backlog", (due,), "Front end"))
        return [e]
    return f


def _move_list(who, from_list, to_list):
    def f(ctx):
        e = Exp()
        for t in ctx.tasks_of(PEOPLE[who]):
            if t.get("list_name") == from_list:
                e.upd(PM, t["task_id"], "list_name", m_eq(to_list))
        return [e]
    return f


def _reassign_list(who, from_list, to):
    def f(ctx):
        e = Exp()
        for t in ctx.tasks_of(PEOPLE[who]):
            if t.get("list_name") == from_list:
                e.upd(PM, t["task_id"], "assigned_to_email", m_addr(PEOPLE[to]))
        return [e]
    return f


def _reassign_most_urgent(who, to):
    def f(ctx):
        out = []
        for t in ctx.most_urgent(PEOPLE[who]):
            out.append(Exp().upd(PM, t["task_id"], "assigned_to_email", m_addr(PEOPLE[to])))
        return out or [_no_change()]
    return f


TASKS = {
    "calendar/001": t_cal_001,
    "calendar/016": t_cal_016,
    "calendar/021": t_cal_021,
    "calendar/030": t_cal_030,
    "calendar/038": t_cal_038,
    "calendar/039": t_cal_039,
    "calendar/060": t_cal_060,
    "calendar/064": t_cal_064,
    "calendar/069": t_cal_069,
    "calendar/071": t_cal_071,
    "calendar/078": t_cal_078,
    "calendar/093": t_cal_093,
    "customer_relationship_manager/004": _crm_status("Quinn Harris", "Won"),
    "customer_relationship_manager/008": _crm_status("Jordan Jones", "Won"),
    "customer_relationship_manager/009": _crm_status("Jamie Davis", "Lead"),
    "customer_relationship_manager/019": t_crm_019,
    "customer_relationship_manager/039": t_crm_039,
    "customer_relationship_manager/042": _crm_reassign("nadia", "Training", ("Lead",), "lena"),
    "customer_relationship_manager/047": _crm_reassign("lena", "Services", ("Lead",), "sofia"),
    "customer_relationship_manager/052": _crm_reassign("nadia", "Consulting", ("Qualified", "Proposal"), "raj"),
    "customer_relationship_manager/063": t_crm_063,
    "customer_relationship_manager/071": _crm_stale_proposals("Software", 6),
    "customer_relationship_manager/077": _crm_stale_proposals("Software", 6),
    "customer_relationship_manager/078": _crm_stale_proposals("Hardware", 5),
    "email/014": _delete_recent_from("nia", 4),
    "email/017": _delete_recent_from("nadia", 4),
    "email/028": t_em_028,
    "email/037": t_em_037,
    "email/049": t_em_049,
    "email/054": _forward_latest_about("Task Update on Add animation to form submission button", ["raj"]),
    "email/056": _forward_latest_about("Task Update on Design logo for blog", ["yuki"]),
    "email/068": _forward_latest_from("akira", "anaya"),
    "email/069": _forward_latest_from("olga", "raj"),
    "email/072": _forward_latest_about("Update on IT Systems Update Briefing", ["dmitri", "yuki"]),
    "email/082": _reply_latest_from("chenwei", BODY_GOT_IT),
    "email/086": _reply_latest_from("amir", BODY_GOT_IT),
    "multi_domain/020": t_md_020,
    "multi_domain/044": t_md_044,
    "multi_domain/051": _catch_up_email_if_not_met("fatima"),
    "multi_domain/056": _catch_up_email_if_not_met("yuki"),
    "multi_domain/071": t_md_071,
    "multi_domain/084": _overdue_meeting("olga"),
    "multi_domain/089": _overdue_meeting("carlos"),
    "multi_domain/096": t_md_096,
    "multi_domain/109": t_md_109,
    "multi_domain/120": t_md_120,
    "multi_domain/121": t_md_121,
    "multi_domain/201": t_md_201,
    "project_management/012": _new_task("Create wireframe for dashboard", "jinsoo", "2023-12-04"),
    "project_management/019": _new_task("Fix bug in user authentication module", "yuki", "2023-12-06"),
    "project_management/033": _move_list("fatima", "In Review", "Completed"),
    "project_management/034": _move_list("luis", "In Review", "Completed"),
    "project_management/035": _move_list("fatima", "In Review", "Completed"),
    "project_management/045": _reassign_list("santiago", "In Progress", "leila"),
    "project_management/048": _reassign_list("chenwei", "In Progress", "yuki"),
    "project_management/054": _move_list("jinsoo", "In Progress", "Backlog"),
    "project_management/058": _move_list("santiago", "In Progress", "Backlog"),
    "project_management/072": _reassign_most_urgent("nia", "olga"),
    "project_management/073": _reassign_most_urgent("anaya", "nia"),
    "project_management/078": _reassign_most_urgent("fatima", "kofi"),
}


# --------------------------------------------------------------------------------------------
# state handling
# --------------------------------------------------------------------------------------------

def _seed_rows(table_state, id_col):
    seed = table_state.get("seed")
    if not isinstance(seed, dict):
        raise ValueError("bad seed")
    out = {}
    for k, r in seed.items():
        if not isinstance(r, dict):
            raise ValueError("bad row")
        out[str(k)] = _row(r)
    return out


def _new_rows(table_state, id_col):
    new = table_state.get("new", [])
    if new is None:
        new = []
    if not isinstance(new, list):
        raise ValueError("bad new")
    out = []
    for r in new:
        if not isinstance(r, dict):
            raise ValueError("bad row")
        rr = _row(r)
        rr.pop(id_col, None)
        out.append(rr)
    return out


def _deleted_ids(trace):
    """ids per table that a successful delete call removed (in call order, with repeats)."""
    out = {t: [] for t in TABLES}
    for entry in trace:
        if not isinstance(entry, dict):
            continue
        spec = DELETE_TOOLS.get(entry.get("tool"))
        if spec is None or not _succeeded(entry):
            continue
        rid = _arg_id(entry, spec[1])
        if rid:
            out[spec[0]].append(rid)
    return out


def _plot_paths(pd):
    found = []

    def walk(o, key=None):
        if key == "columns":
            return
        if isinstance(o, dict):
            for k, v in o.items():
                walk(v, k)
        elif isinstance(o, list):
            for v in o:
                walk(v)
        elif o is not None:
            found.append(o)
    walk(pd)
    return found


def _plot_created(trace):
    for entry in trace:
        if isinstance(entry, dict) and entry.get("tool") == "analytics.create_plot" \
                and entry.get("ok") is True:
            res = entry.get("result")
            if isinstance(res, str) and res.strip().lower().endswith(".png"):
                return True
    return False


def _match_new(rows, preds):
    if len(rows) != len(preds):
        return False
    n = len(rows)
    ok = [[bool(p(r)) for r in rows] for p in preds]
    used = [False] * n

    def bt(i):
        if i == len(preds):
            return True
        for j in range(n):
            if not used[j] and ok[i][j]:
                used[j] = True
                if bt(i + 1):
                    return True
                used[j] = False
        return False
    return bt(0)


def _same(a, b):
    return a == b and type(a) is type(b)


def _matches(exp, pre_seeds, post_orig, post_new, columns):
    for t, id_col in TABLES.items():
        pre_rows = pre_seeds[t]
        expected_ids = set(pre_rows) - exp.delete[t]
        if set(post_orig[t]) != expected_ids:
            return False
        upd = exp.update[t]
        for rid in expected_ids:
            a, b = pre_rows[rid], post_orig[t][rid]
            fields = upd.get(rid, {})
            for col in columns[t] | set(a):
                if col in fields:
                    if not fields[col](b.get(col)):
                        return False
                elif not _same(a.get(col), b.get(col)):
                    return False
        if not _match_new(post_new[t], exp.new[t]):
            return False
    return True


def _verify(task_id, pre, post, trace):
    builder = TASKS.get(task_id)
    if builder is None or not isinstance(pre, dict) or not isinstance(post, dict):
        return False
    if trace is None:
        trace = []
    if not isinstance(trace, list):
        return False

    # read-only data and plots
    for key in READ_ONLY:
        if key not in pre or key not in post or pre[key] != post[key]:
            return False
    if "plots_data" in post and _plot_paths(post["plots_data"]) != _plot_paths(pre.get("plots_data")):
        return False
    if _plot_created(trace):
        return False

    deleted = _deleted_ids(trace)

    pre_seeds, post_orig, post_new, columns = {}, {}, {}, {}
    for t, id_col in TABLES.items():
        if not isinstance(pre.get(t), dict) or not isinstance(post.get(t), dict):
            return False
        cols = pre[t].get("columns")
        columns[t] = {c for c in cols if isinstance(c, str)} if isinstance(cols, list) else set()
        pre_seeds[t] = _seed_rows(pre[t], id_col)
        if _new_rows(pre[t], id_col):
            return False  # pre must be the clean seed
        po_seed = _seed_rows(post[t], id_col)
        news = _new_rows(post[t], id_col)
        gone = set(deleted[t])
        orig = {}
        for rid, r in po_seed.items():
            if rid in pre_seeds[t] and rid not in gone:
                orig[rid] = r
            else:  # a new row reusing a freed id, or a deleted-and-recreated record
                rr = dict(r)
                rr.pop(id_col, None)
                news.append(rr)
        post_orig[t], post_new[t] = orig, news

    # a sent email can't be undone: every successful send must survive in the end state
    sends = sum(1 for e in trace if isinstance(e, dict) and e.get("tool") in SEND_TOOLS and _succeeded(e))
    if sends > len(post_new[EM]):
        return False
    seen = set()
    for rid in deleted[EM]:
        if rid not in pre_seeds[EM] or rid in seen:
            return False  # deleted an email created during the run
        seen.add(rid)

    ctx = Ctx(pre_seeds)
    alternatives = builder(ctx)
    if not alternatives:
        return False
    return any(_matches(exp, pre_seeds, post_orig, post_new, columns) for exp in alternatives)


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return "PASS" or "FAIL"."""
    try:
        return "PASS" if _verify(task_id, pre, post, trace) is True else "FAIL"
    except Exception:
        return "FAIL"
