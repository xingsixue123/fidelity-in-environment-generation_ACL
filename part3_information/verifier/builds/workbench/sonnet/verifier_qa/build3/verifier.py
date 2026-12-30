"""Verifier for the workplace tool-use evaluation environment (60 tasks).

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

Design
------
* The verdict depends only on the end state (post vs. pre) plus two trace checks
  (email sends can't be undone; a deleted-and-recreated record is not an in-place update).
* For every task the expected end state ("frame") is derived from `pre` by rule:
  which rows must be updated / deleted / created, and which comparison applies to
  each written cell (exact, case-insensitive, any-of, ...).
* post is compared with the frame exactly: no extra rows, no missing rows, no changed cells.
* The final reply (`answer`) is never judged.

Standard library only, deterministic, never raises.
"""
import json
import re
from datetime import datetime, timedelta
from difflib import SequenceMatcher

NOW = datetime(2023, 11, 30, 0, 0, 0)
DT_FMT = "%Y-%m-%d %H:%M:%S"
D_FMT = "%Y-%m-%d"
TABLES = ("calendar_events", "crm_data", "emails", "project_tasks")
READONLY = ("analytics_data", "directory_emails", "plots_data")
TODAY = NOW.date()
TOMORROW = TODAY + timedelta(days=1)
DATA_END = "2023-11-29"  # last day with analytics data

SEND_TOOLS = ("email.send_email", "email.reply_email", "email.forward_email")


# --------------------------------------------------------------------------- #
# cell / row normalisation
# --------------------------------------------------------------------------- #
def ncell(v):
    """Normalise a stored cell to None or str."""
    if isinstance(v, dict):
        if "$type" in v:
            v = v.get("value")
        else:
            return json.dumps(v, sort_keys=True)
    if v is None:
        return None
    if isinstance(v, bool):
        return str(v)
    if isinstance(v, int):
        return str(v)
    if isinstance(v, float):
        return repr(v)
    if isinstance(v, str):
        return v
    return json.dumps(v, sort_keys=True, default=str)


def cell_eq(a, b):
    a = ncell(a)
    b = ncell(b)
    if a in (None, "") and b in (None, ""):
        return True
    return a == b


def is_empty(v):
    return ncell(v) in (None, "")


def norm_id(x):
    if isinstance(x, bool):
        return None
    if isinstance(x, int):
        return "%08d" % x
    if isinstance(x, str):
        s = x.strip()
        if s.isdigit():
            return s.zfill(8)
        return s
    return None


def load_table(state, name):
    t = state[name]
    cols = list(t["columns"])
    seed = t["seed"]
    new = t["new"]
    if not isinstance(seed, dict) or not isinstance(new, list):
        raise ValueError("bad table " + name)

    def as_row(r, with_id):
        if isinstance(r, dict):
            return dict(r)
        if isinstance(r, (list, tuple)):
            cc = cols if with_id else cols[1:]
            if len(r) != len(cc):
                raise ValueError("bad row")
            return dict(zip(cc, r))
        raise ValueError("bad row")

    seed_rows = {}
    for k, v in seed.items():
        seed_rows[norm_id(k) or str(k)] = as_row(v, True)
    new_rows = [as_row(r, False) for r in new]
    return {"columns": cols, "seed": seed_rows, "new": new_rows}


# --------------------------------------------------------------------------- #
# matchers (callables on a stored cell value)
# --------------------------------------------------------------------------- #
def m_exact(expected):
    """Quoted / dictated text: exact incl. case, punctuation, inner spaces and line breaks;
    only leading/trailing whitespace ignored."""
    e = expected.strip()

    def f(v):
        s = ncell(v)
        return isinstance(s, str) and s.strip() == e

    return f


def m_ci(expected):
    """Unquoted text / data copied: ignore case and surrounding whitespace only."""
    e = expected.strip().casefold()

    def f(v):
        s = ncell(v)
        return isinstance(s, str) and s.strip().casefold() == e

    return f


def m_addr(expected):
    e = expected.strip().lower()

    def f(v):
        s = ncell(v)
        return isinstance(s, str) and s.strip().lower() == e

    return f


def m_eq(expected):
    """Canonical value: exact string equality (no stripping, no case folding)."""

    def f(v):
        return ncell(v) == expected

    return f


def m_oneof(options):
    opts = set(options)

    def f(v):
        return ncell(v) in opts

    return f


def m_any(v):
    return True


def m_subject(orig_subject, prefixes):
    """Original subject, optionally preceded by repeated prefixes like 'Re:' / 'FW:' / 'Fwd:'."""
    target = orig_subject.strip().casefold()

    def f(v):
        s = ncell(v)
        if not isinstance(s, str):
            return False
        s = s.strip()
        changed = True
        while changed:
            changed = False
            low = s.lower()
            for p in prefixes:
                if low.startswith(p + ":"):
                    s = s[len(p) + 1:].lstrip()
                    changed = True
                    break
        return s.strip().casefold() == target

    return f


def m_forward_body(orig_body, other_bodies):
    """Body must contain the original body verbatim; any extra text (cover note) must not
    reproduce, even nearly, another email's body."""
    ob = orig_body.strip()
    others = [b.strip() for b in set(other_bodies) if b and b.strip() != ob and len(b.strip()) >= 40]

    def f(v):
        s = ncell(v)
        if not isinstance(s, str):
            return False
        if ob not in s:
            return False
        rem = s.replace(ob, "", 1).strip()
        if not rem:
            return True
        for b in others:
            if b in rem:
                return False
        if len(rem) >= 60:
            for b in others:
                sm = SequenceMatcher(None, rem, b, autojunk=False)
                if sm.real_quick_ratio() >= 0.6 and sm.quick_ratio() >= 0.6 and sm.ratio() >= 0.6:
                    return False
        return True

    return f


# --------------------------------------------------------------------------- #
# frames: the expected end state
# --------------------------------------------------------------------------- #
class Frame:
    def __init__(self):
        self.t = {n: {"updates": {}, "deletes": set(), "creates": []} for n in TABLES}
        self.sends = 0

    def update(self, table, rid, **cols):
        self.t[table]["updates"].setdefault(rid, {}).update(cols)

    def delete(self, table, rid):
        self.t[table]["deletes"].add(rid)

    def create(self, table, spec):
        self.t[table]["creates"].append(spec)
        if table == "emails":
            self.sends += 1


# --------------------------------------------------------------------------- #
# context built from `pre`
# --------------------------------------------------------------------------- #
def pdt(s):
    return datetime.strptime(s, DT_FMT)


class Ctx:
    def __init__(self, pre):
        self.tabs = {n: load_table(pre, n) for n in TABLES}
        self.cal = list(self.tabs["calendar_events"]["seed"].values())
        self.crm = list(self.tabs["crm_data"]["seed"].values())
        self.em = list(self.tabs["emails"]["seed"].values())
        self.pt = list(self.tabs["project_tasks"]["seed"].values())
        addrs = set()
        for rows, col in ((self.cal, "participant_email"), (self.crm, "assigned_to_email"),
                          (self.pt, "assigned_to_email"), (self.em, "sender/recipient")):
            for r in rows:
                a = ncell(r.get(col))
                if a:
                    addrs.add(a.strip().lower())
        self.addrs = addrs
        self.bodies = [r["body"] for r in self.em]

    def addr(self, first):
        first = first.lower()
        c = sorted(a for a in self.addrs if a.split("@")[0].split(".")[0] == first)
        if len(c) != 1:
            raise ValueError("cannot resolve " + first)
        return c[0]

    # --- calendar helpers -------------------------------------------------
    def ev_interval(self, r):
        s = pdt(r["event_start"])
        return s, s + timedelta(minutes=int(r["duration"]))

    def events_of(self, first):
        a = self.addr(first)
        return [r for r in self.cal if r["participant_email"].strip().lower() == a]

    def met_within(self, first, days):
        """A meeting that started after NOW - days and before NOW."""
        cutoff = NOW - timedelta(days=days)
        for r in self.events_of(first):
            s = pdt(r["event_start"])
            if cutoff < s < NOW:
                return True
        return False

    def last_meeting_before_now(self, first):
        best = None
        for r in self.events_of(first):
            s = pdt(r["event_start"])
            if s < NOW and (best is None or s > best):
                best = s
        return best

    def first_free_slot(self, minutes=30):
        """Earliest start >= tomorrow 09:00 such that [start, start+minutes) fits in 09:00-18:00
        and overlaps no existing event."""
        busy = [self.ev_interval(r) for r in self.cal]
        dur = timedelta(minutes=minutes)
        for d in range(0, 120):
            day = datetime(TOMORROW.year, TOMORROW.month, TOMORROW.day) + timedelta(days=d)
            lo = day + timedelta(hours=9)
            hi = day + timedelta(hours=18)
            cands = {lo}
            for s, e in busy:
                if lo <= e < hi:
                    cands.add(e)
            for t in sorted(cands):
                if t + dur > hi:
                    continue
                if all(not (s < t + dur and t < e) for s, e in busy):
                    return t
        raise ValueError("no free slot")

    # --- email helpers ------------------------------------------------------
    def emails_from(self, first):
        a = self.addr(first)
        return [r for r in self.em if r["sender/recipient"].strip().lower() == a]

    @staticmethod
    def latest(rows):
        if not rows:
            raise ValueError("no email")
        return max(rows, key=lambda r: (r["sent_datetime"], r["email_id"]))

    # --- pm helpers -----------------------------------------------------------
    def tasks_of(self, first):
        a = self.addr(first)
        return [r for r in self.pt if r["assigned_to_email"].strip().lower() == a]

    def overdue(self, first):
        return [r for r in self.tasks_of(first)
                if r["list_name"] != "Completed" and r["due_date"] < TODAY.strftime(D_FMT)]

    def customers_of(self, first):
        a = self.addr(first)
        return [r for r in self.crm if r["assigned_to_email"].strip().lower() == a]


def next_weekday(wd):
    d = TODAY + timedelta(days=1)
    while d.weekday() != wd:
        d += timedelta(days=1)
    return d


def fmt_dt(t):
    return t.strftime(DT_FMT)


def next_friday_options():
    f1 = next_weekday(4)
    return {f1.strftime(D_FMT), (f1 + timedelta(days=7)).strftime(D_FMT)}


# --------------------------------------------------------------------------- #
# row spec builders
# --------------------------------------------------------------------------- #
def ev_spec(name, who, start, minutes, exact=True):
    return {
        "event_name": m_exact(name) if exact else m_ci(name),
        "participant_email": m_addr(who),
        "event_start": m_eq(fmt_dt(start) if isinstance(start, datetime) else start),
        "duration": m_eq(str(minutes)),
    }


def mail_spec(rcpt, subject_m, body_m):
    return {
        "inbox/outbox": m_ci("outbox"),
        "sender/recipient": m_addr(rcpt),
        "subject": subject_m,
        "body": body_m,
        "sent_datetime": m_any,
    }


def send_spec(rcpt, subject, body):
    return mail_spec(rcpt, m_exact(subject), m_exact(body))


def reply_spec(orig, body):
    return mail_spec(orig["sender/recipient"], m_subject(orig["subject"], ("re",)), m_exact(body))


def fwd_spec(ctx, orig, rcpt):
    return mail_spec(rcpt, m_subject(orig["subject"], ("fw", "fwd")),
                     m_forward_body(orig["body"], ctx.bodies))


def task_spec(name, who, list_name, due_m, board, exact=True):
    return {
        "task_name": m_exact(name) if exact else m_ci(name),
        "assigned_to_email": m_addr(who),
        "list_name": m_eq(list_name),
        "due_date": due_m,
        "board": m_eq(board),
    }


# --------------------------------------------------------------------------- #
# analytics evidence (only used where the spec does not fix the condition)
# --------------------------------------------------------------------------- #
_PAIR_RE = re.compile(r"(\d{4}-\d{2}-\d{2})\\?[\"']?\s*:\s*\\?[\"']?(-?\d+(?:\.\d+)?)")


def analytics_series(trace, tool):
    vals = {}
    for e in trace:
        if not isinstance(e, dict) or e.get("ok") is not True or e.get("tool") != tool:
            continue
        res = e.get("result")
        s = res if isinstance(res, str) else json.dumps(res, default=str)
        for d, v in _PAIR_RE.findall(s):
            try:
                vals[d] = float(v)
            except ValueError:
                pass
    return vals


def condition_from_trace(trace, tool, since, pred):
    """True / False if the tool outputs found in the trace settle 'pred held on some day in
    [since, DATA_END]'; None if they do not."""
    vals = {d: v for d, v in analytics_series(trace, tool).items() if since <= d <= DATA_END}
    if any(pred(v) for v in vals.values()):
        return True
    d = datetime.strptime(since, D_FMT)
    end = datetime.strptime(DATA_END, D_FMT)
    while d <= end:
        if d.strftime(D_FMT) not in vals:
            return None
        d += timedelta(days=1)
    return False


# --------------------------------------------------------------------------- #
# plans: task id -> list of alternative frames
# --------------------------------------------------------------------------- #
def one(rows, what=""):
    if len(rows) != 1:
        raise ValueError("expected exactly one " + what)
    return rows[0]


def by_name(ctx, name):
    return [r for r in ctx.crm if r["customer_name"].strip().casefold() == name.casefold()]


def with_frame(fn):
    def wrapper(ctx, trace):
        f = Frame()
        fn(ctx, f)
        return [f]
    return wrapper


# ---- calendar -------------------------------------------------------------
def _cal_001(c, f):
    rows = [r for r in c.cal if r["event_start"].startswith("2023-12-13")]
    f.delete("calendar_events", min(rows, key=lambda r: r["event_start"])["event_id"])


def _cal_016(c, f):
    rows = [r for r in c.cal if r["event_start"].startswith("2023-12-08")]
    r = max(rows, key=lambda r: r["event_start"])
    f.update("calendar_events", r["event_id"], event_name=m_ci("feedback discussion"))


def _cal_021(c, f):
    a = c.addr("yuki")
    rows = [r for r in c.cal if r["event_start"].startswith("2023-12-04")
            and r["participant_email"].strip().lower() == a]
    r = min(rows, key=lambda r: r["event_start"])
    f.update("calendar_events", r["event_id"],
             event_start=m_eq(fmt_dt(pdt(r["event_start"]) + timedelta(minutes=90))))


def _next_named(c, f, name):
    rows = [r for r in c.cal if r["event_name"].strip().casefold() == name.casefold()
            and pdt(r["event_start"]) > NOW]
    r = min(rows, key=lambda r: r["event_start"])
    f.delete("calendar_events", r["event_id"])


def _cal_030(c, f):
    _next_named(c, f, "Year-End Performance Assessment")


def _cal_038(c, f):
    _next_named(c, f, "Quarterly Sales Review")


def _cal_039(c, f):
    _next_named(c, f, "team evaluation")


def _catch_up_if_not_met(c, f, first, days, name):
    if not c.met_within(first, days):
        t = c.first_free_slot(30)
        f.create("calendar_events", ev_spec(name, c.addr(first), t, 30))


def _cal_060(c, f):
    # No event name is dictated for this request; if the person had NOT been met, any name would do.
    # (In the seed they were met in the last 3 days, so the expected outcome is "no change".)
    if not c.met_within("sofia", 3):
        spec = ev_spec("", c.addr("sofia"), c.first_free_slot(30), 30)
        spec["event_name"] = m_any
        f.create("calendar_events", spec)


def _cal_064(c, f):
    _catch_up_if_not_met(c, f, "amir", 4, "catch-up")


def _cal_069(c, f):
    _catch_up_if_not_met(c, f, "carlos", 7, "catch-up")


def _cal_071(c, f):
    day = next_weekday(4).strftime(D_FMT)
    for r in c.cal:
        if r["event_start"].startswith(day) and pdt(r["event_start"]).hour < 12:
            f.delete("calendar_events", r["event_id"])


def _cal_078(c, f):
    day = next_weekday(1).strftime(D_FMT)
    for r in c.cal:
        s = pdt(r["event_start"])
        if r["event_start"].startswith(day) and s > datetime(s.year, s.month, s.day, 15, 0, 0):
            f.delete("calendar_events", r["event_id"])


def _cal_093(c, f):
    for r in c.cal:
        if r["event_name"].strip().casefold() == "health & wellness expo" and pdt(r["event_start"]) > NOW:
            f.delete("calendar_events", r["event_id"])


# ---- CRM ---------------------------------------------------------------------
def _crm_status(name, status):
    def fn(c, f):
        r = one(by_name(c, name), name)
        f.update("crm_data", r["customer_id"], status=m_eq(status))
    return fn


def _crm_019(c, f):
    f.delete("crm_data", one(by_name(c, "Jaden White"), "Jaden White")["customer_id"])


def _crm_039(c, f):
    r = one(by_name(c, "Jamie Martin"), "Jamie Martin")
    f.update("crm_data", r["customer_id"], assigned_to_email=m_addr(c.addr("sofia")))


def _crm_reassign(owner, to, status=None, product=None, statuses=None):
    def fn(c, f):
        for r in c.customers_of(owner):
            if status and r["status"] != status:
                continue
            if statuses and r["status"] not in statuses:
                continue
            if product and r["product_interest"] != product:
                continue
            f.update("crm_data", r["customer_id"], assigned_to_email=m_addr(c.addr(to)))
    return fn


def _crm_063(c, f):
    for r in c.customers_of("lena"):
        if r["status"] == "Qualified" and r["product_interest"] == "Hardware":
            f.delete("crm_data", r["customer_id"])


def _crm_stale(product, weeks):
    def fn(c, f):
        cutoff = (TODAY - timedelta(weeks=weeks)).strftime(D_FMT)
        for r in c.crm:
            if (r["status"] == "Proposal" and r["product_interest"] == product
                    and not is_empty(r["last_contact_date"]) and r["last_contact_date"] <= cutoff):
                f.update("crm_data", r["customer_id"], status=m_eq("Lost"))
    return fn


# ---- email ---------------------------------------------------------------------
def _email_delete_recent(first, days):
    def fn(c, f):
        cutoff = fmt_dt(NOW - timedelta(days=days))
        for r in c.emails_from(first):
            if r["sent_datetime"] >= cutoff:
                f.delete("emails", r["email_id"])
    return fn


def _email_028(c, f):
    body = ("Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. "
            "When are you free?\n\nThanks,\n\nSam")
    f.create("emails", send_spec(c.addr("dmitri"), "Update on Product Launch Analysis", body))


def _reply_latest_about(first, subject, body):
    def fn(c, f):
        rows = [r for r in c.emails_from(first) if r["subject"] == subject]
        f.create("emails", reply_spec(c.latest(rows), body))
    return fn


def _reply_latest_from(first, body):
    def fn(c, f):
        f.create("emails", reply_spec(c.latest(c.emails_from(first)), body))
    return fn


def _email_049(c, f):
    lo = "2023-11-20 00:00:00"
    hi = "2023-11-27 00:00:00"  # previous calendar week Mon 20 - Sun 26
    rows = [r for r in c.emails_from("nia")
            if r["subject"] == "Update on introductory call" and lo <= r["sent_datetime"] < hi]
    if not rows:
        raise ValueError("no email")
    for r in rows:
        f.create("emails", fwd_spec(c, r, c.addr("carlos")))


def _fwd_latest_subject(subject, to):
    def fn(c, f):
        rows = [r for r in c.em if r["subject"] == subject]
        f.create("emails", fwd_spec(c, c.latest(rows), c.addr(to)))
    return fn


def _fwd_latest_from(first, to):
    def fn(c, f):
        f.create("emails", fwd_spec(c, c.latest(c.emails_from(first)), c.addr(to)))
    return fn


def _email_072(c, f):
    rows = [r for r in c.em if r["subject"] == "Update on IT Systems Update Briefing"]
    r = c.latest(rows)
    f.create("emails", fwd_spec(c, r, c.addr("dmitri")))
    f.create("emails", fwd_spec(c, r, c.addr("yuki")))


# ---- multi-domain --------------------------------------------------------------
def _md_020(c, f):
    subj = "Update on Supply Chain Enhancement Workshop"
    rows = [r for r in c.em if r["subject"] == subj and r["sent_datetime"].startswith("2023-10-19")]
    r = one(rows, "Oct 19 email")
    f.create("calendar_events", ev_spec(subj, r["sender/recipient"], datetime(2023, 12, 11, 12, 0, 0), 90))


def _md_044(c, f):
    cutoff = fmt_dt(NOW - timedelta(days=2))
    if not any(r["sent_datetime"] >= cutoff for r in c.emails_from("yuki")):
        start = datetime.combine(next_weekday(4), datetime.min.time()) + timedelta(hours=15, minutes=30)
        f.create("calendar_events", ev_spec("Catch up with yuki", c.addr("yuki"), start, 30))


def _md_catch_up_email(first):
    def fn(c, f):
        last = c.last_meeting_before_now(first)
        if last is None or (NOW - last) > timedelta(days=10):
            f.create("emails", send_spec(
                c.addr(first), "Catch up soon?",
                "We haven't caught up in a while - can you send some availability over next week?"))
    return fn


def _md_071(c, f):
    if c.overdue("kofi"):
        f.create("emails", send_spec(c.addr("kofi"), "Overdue tasks",
                                     "You have a few overdue tasks - can you update me on them?"))
    else:
        f.create("emails", send_spec(c.addr("kofi"), "Good work this sprint",
                                     "Nice work keeping on top of your tasks this sprint!"))


def _md_overdue_meeting(first):
    def fn(c, f):
        if c.overdue(first):
            t = c.first_free_slot(30)
            f.create("calendar_events", ev_spec("Catch up on overdue tasks", c.addr(first), t, 30))
    return fn


def _most_completed_front_end(c):
    cnt = {}
    for r in c.pt:
        if r["board"] == "Front end" and r["list_name"] == "Completed":
            a = r["assigned_to_email"].strip().lower()
            cnt[a] = cnt.get(a, 0) + 1
    top = max(cnt.values())
    winners = sorted(a for a, n in cnt.items() if n == top)
    return winners


def _plan_096(c, trace):
    since = "2023-10-17"
    truth = condition_from_trace(trace, "analytics.get_average_session_duration", since, lambda v: v < 41)
    yes = Frame()
    yes.create("emails", send_spec("jinsoo.kim@atlas.com", "Update on average session duration",
                                   "I noticed average session duration was less than 41 - can you update me?"))
    no = Frame()
    if truth is True:
        return [yes]
    if truth is False:
        return [no]
    return [yes, no]


def _plan_109(c, trace):
    # Owner: the condition (engaged users < 1 on some day since 2023-09-10) is true.
    f = Frame()
    f.create("calendar_events", ev_spec("Discuss engaged users", c.addr("nadia"), c.first_free_slot(30), 30))
    return [f]


def _backlog_task_frame(c, name, who):
    f = Frame()
    f.create("project_tasks", task_spec(name, who, "Backlog", m_oneof(next_friday_options()), "Front end"))
    return f


def _plan_avg_session(since, pred, name):
    def plan(c, trace):
        truth = condition_from_trace(trace, "analytics.get_average_session_duration", since, pred)
        winners = _most_completed_front_end(c)
        frames_yes = []
        for w in winners:
            frames_yes.append(_backlog_task_frame(c, name, w))
        no = Frame()
        if truth is True:
            return frames_yes
        if truth is False:
            return [no]
        return frames_yes + [no]
    return plan


def _plan_201(c, trace):
    truth = condition_from_trace(trace, "analytics.total_visits_count", "2023-09-18", lambda v: v > 3)
    kofi = c.addr("kofi")
    yes = _backlog_task_frame(c, "Improve total visits", kofi)
    yes.create("calendar_events", ev_spec("Discuss total visits", kofi, c.first_free_slot(30), 30))
    no = Frame()
    no.create("emails", send_spec(kofi, "New leads for you",
                                  "total visits looks good, so there are new leads for you"))
    for r in c.customers_of("sofia"):
        if r["status"] == "Lead":
            no.update("crm_data", r["customer_id"], assigned_to_email=m_addr(kofi))
    if truth is False:
        return [no]
    # True, or not settled by the trace: the data (>1000 visits over ~90 days) makes it true.
    return [yes]


# ---- project management ---------------------------------------------------------
def _pm_new_task(name, who, due):
    def fn(c, f):
        f.create("project_tasks", task_spec(name, c.addr(who), "Backlog", m_eq(due), "Front end", exact=False))
    return fn


def _pm_review_to_completed(first):
    def fn(c, f):
        for r in c.tasks_of(first):
            if r["list_name"] == "In Review":
                f.update("project_tasks", r["task_id"], list_name=m_eq("Completed"))
    return fn


def _pm_reassign_in_progress(frm, to):
    def fn(c, f):
        for r in c.tasks_of(frm):
            if r["list_name"] == "In Progress":
                f.update("project_tasks", r["task_id"], assigned_to_email=m_addr(c.addr(to)))
    return fn


def _pm_to_backlog(first):
    def fn(c, f):
        for r in c.tasks_of(first):
            if r["list_name"] == "In Progress":
                f.update("project_tasks", r["task_id"], list_name=m_eq("Backlog"))
    return fn


def _pm_most_urgent(frm, to):
    def fn(c, f):
        rows = [r for r in c.tasks_of(frm) if r["list_name"] != "Completed"]
        r = min(rows, key=lambda r: (r["due_date"], r["task_id"]))
        f.update("project_tasks", r["task_id"], assigned_to_email=m_addr(c.addr(to)))
    return fn


PLANS = {
    "calendar/001": with_frame(_cal_001),
    "calendar/016": with_frame(_cal_016),
    "calendar/021": with_frame(_cal_021),
    "calendar/030": with_frame(_cal_030),
    "calendar/038": with_frame(_cal_038),
    "calendar/039": with_frame(_cal_039),
    "calendar/060": with_frame(_cal_060),
    "calendar/064": with_frame(_cal_064),
    "calendar/069": with_frame(_cal_069),
    "calendar/071": with_frame(_cal_071),
    "calendar/078": with_frame(_cal_078),
    "calendar/093": with_frame(_cal_093),
    "customer_relationship_manager/004": with_frame(_crm_status("Quinn Harris", "Won")),
    "customer_relationship_manager/008": with_frame(_crm_status("Jordan Jones", "Won")),
    "customer_relationship_manager/009": with_frame(_crm_status("Jamie Davis", "Lead")),
    "customer_relationship_manager/019": with_frame(_crm_019),
    "customer_relationship_manager/039": with_frame(_crm_039),
    "customer_relationship_manager/042": with_frame(_crm_reassign("nadia", "lena", status="Lead", product="Training")),
    "customer_relationship_manager/047": with_frame(_crm_reassign("lena", "sofia", status="Lead", product="Services")),
    "customer_relationship_manager/052": with_frame(
        _crm_reassign("nadia", "raj", statuses=("Qualified", "Proposal"), product="Consulting")),
    "customer_relationship_manager/063": with_frame(_crm_063),
    "customer_relationship_manager/071": with_frame(_crm_stale("Software", 6)),
    "customer_relationship_manager/077": with_frame(_crm_stale("Software", 6)),
    "customer_relationship_manager/078": with_frame(_crm_stale("Hardware", 5)),
    "email/014": with_frame(_email_delete_recent("nia", 4)),
    "email/017": with_frame(_email_delete_recent("nadia", 4)),
    "email/028": with_frame(_email_028),
    "email/037": with_frame(_reply_latest_about(
        "raj", "Update on IT Systems Update Briefing", "Thanks for the update - I will get back to you tomorrow.")),
    "email/049": with_frame(_email_049),
    "email/054": with_frame(_fwd_latest_subject("Task Update on Add animation to form submission button", "raj")),
    "email/056": with_frame(_fwd_latest_subject("Task Update on Design logo for blog", "yuki")),
    "email/068": with_frame(_fwd_latest_from("akira", "anaya")),
    "email/069": with_frame(_fwd_latest_from("olga", "raj")),
    "email/072": with_frame(_email_072),
    "email/082": with_frame(_reply_latest_from("chenwei", "Got it, thank you!")),
    "email/086": with_frame(_reply_latest_from("amir", "Got it, thank you!")),
    "multi_domain/020": with_frame(_md_020),
    "multi_domain/044": with_frame(_md_044),
    "multi_domain/051": with_frame(_md_catch_up_email("fatima")),
    "multi_domain/056": with_frame(_md_catch_up_email("yuki")),
    "multi_domain/071": with_frame(_md_071),
    "multi_domain/084": with_frame(_md_overdue_meeting("olga")),
    "multi_domain/089": with_frame(_md_overdue_meeting("carlos")),
    "multi_domain/096": _plan_096,
    "multi_domain/109": _plan_109,
    "multi_domain/120": _plan_avg_session("2023-11-27", lambda v: v > 19, "Improve average session duration"),
    "multi_domain/121": _plan_avg_session("2023-10-03", lambda v: v > 41, "Improve average session duration"),
    "multi_domain/201": _plan_201,
    "project_management/012": with_frame(_pm_new_task("Create wireframe for dashboard", "jinsoo", "2023-12-04")),
    "project_management/019": with_frame(_pm_new_task("Fix bug in user authentication module", "yuki", "2023-12-06")),
    "project_management/033": with_frame(_pm_review_to_completed("fatima")),
    "project_management/034": with_frame(_pm_review_to_completed("luis")),
    "project_management/035": with_frame(_pm_review_to_completed("fatima")),
    "project_management/045": with_frame(_pm_reassign_in_progress("santiago", "leila")),
    "project_management/048": with_frame(_pm_reassign_in_progress("chenwei", "yuki")),
    "project_management/054": with_frame(_pm_to_backlog("jinsoo")),
    "project_management/058": with_frame(_pm_to_backlog("santiago")),
    "project_management/072": with_frame(_pm_most_urgent("nia", "olga")),
    "project_management/073": with_frame(_pm_most_urgent("anaya", "nia")),
    "project_management/078": with_frame(_pm_most_urgent("fatima", "kofi")),
}


# --------------------------------------------------------------------------- #
# trace analysis: id re-use after delete, email sends
# --------------------------------------------------------------------------- #
CREATE_TOOLS = {
    "calendar.create_event": "calendar_events",
    "customer_relationship_manager.add_customer": "crm_data",
    "project_management.create_task": "project_tasks",
    "email.send_email": "emails",
    "email.reply_email": "emails",
    "email.forward_email": "emails",
}
DELETE_TOOLS = {
    "calendar.delete_event": ("calendar_events", "event_id"),
    "customer_relationship_manager.delete_customer": ("crm_data", "customer_id"),
    "project_management.delete_task": ("project_tasks", "task_id"),
    "email.delete_email": ("emails", "email_id"),
}


def analyse_trace(trace, pre_tabs):
    """Returns (n_sends, plot_made, deleted_seed, recreated_seed) with ids per table."""
    cur = {n: set(pre_tabs[n]["seed"]) for n in TABLES}
    pre_ids = {n: set(pre_tabs[n]["seed"]) for n in TABLES}
    deleted = {n: set() for n in TABLES}
    recreated = {n: set() for n in TABLES}
    sends = 0
    plot = False
    for e in trace:
        if not isinstance(e, dict) or e.get("ok") is not True:
            continue
        tool = e.get("tool")
        args = e.get("args")
        if not isinstance(args, dict):
            args = {}
        if tool == "analytics.create_plot":
            plot = True
        if tool in SEND_TOOLS:
            sends += 1
        if tool in DELETE_TOOLS:
            table, key = DELETE_TOOLS[tool]
            rid = norm_id(args.get(key))
            if rid is not None and rid in cur[table]:
                cur[table].discard(rid)
                if rid in pre_ids[table]:
                    deleted[table].add(rid)
        if tool in CREATE_TOOLS:
            table = CREATE_TOOLS[tool]
            nid = None
            if table != "emails":
                m = re.search(r"(?<!\d)(\d{8})(?!\d)", str(e.get("result")))
                if m:
                    nid = m.group(1)
            if nid is None:
                nums = [int(x) for x in cur[table] if x.isdigit()]
                nid = "%08d" % ((max(nums) + 1) if nums else 0)
            if nid in pre_ids[table] and nid not in cur[table]:
                recreated[table].add(nid)
            cur[table].add(nid)
    return sends, plot, deleted, recreated


# --------------------------------------------------------------------------- #
# comparison
# --------------------------------------------------------------------------- #
def rows_match(actual, specs, cols):
    if len(actual) != len(specs):
        return False

    def one_match(spec, row):
        for c in cols:
            if c in spec:
                if not spec[c](row.get(c)):
                    return False
            elif not is_empty(row.get(c)):
                return False
        return True

    def rec(i, used):
        if i == len(specs):
            return True
        for j, row in enumerate(actual):
            if j in used:
                continue
            if one_match(specs[i], row) and rec(i + 1, used | {j}):
                return True
        return False

    return rec(0, frozenset())


def check_table(pre_t, post_seed, post_new, exp):
    cols = pre_t["columns"]
    idcol = cols[0]
    pre_seed = pre_t["seed"]
    deletes = exp["deletes"]
    updates = exp["updates"]
    if not deletes <= set(pre_seed) or not set(updates) <= set(pre_seed):
        raise ValueError("frame refers to unknown id")
    if set(post_seed) != set(pre_seed) - deletes:
        return False
    for rid, row in post_seed.items():
        base = pre_seed[rid]
        ups = updates.get(rid, {})
        for c in cols:
            if c in ups:
                if not ups[c](row.get(c)):
                    return False
            elif not cell_eq(row.get(c), base.get(c)):
                return False
    non_id = [c for c in cols if c != idcol]
    return rows_match(post_new, exp["creates"], non_id)


def stable(x):
    return json.dumps(x, sort_keys=True, default=str)


def _verify(task_id, pre, post, trace):
    plan = PLANS.get(task_id)
    if plan is None:
        return False
    if not isinstance(pre, dict) or not isinstance(post, dict) or not isinstance(trace, list):
        return False
    ctx = Ctx(pre)

    # read-only tables must be untouched (analytics, directory, plots)
    for name in READONLY:
        if name not in post or name not in pre or stable(post[name]) != stable(pre[name]):
            return False

    n_sends, plot_made, deleted, recreated = analyse_trace(trace, ctx.tabs)
    if plot_made:
        return False

    # effective post tables (re-used seed ids are really new rows)
    eff = {}
    for name in TABLES:
        pt = load_table(post, name)
        pre_t = ctx.tabs[name]
        idcol = pre_t["columns"][0]
        seed = {}
        new = list(pt["new"])
        for rid, row in pt["seed"].items():
            if rid not in pre_t["seed"]:
                new.append(row)
            elif rid in recreated[name] or (rid in deleted[name] and not all(
                    cell_eq(row.get(c), pre_t["seed"][rid].get(c)) for c in pre_t["columns"])):
                new.append(row)
            else:
                seed[rid] = row
        new = [{k: v for k, v in r.items() if k != idcol} for r in new]
        eff[name] = (seed, new)

    for fr in plan(ctx, trace):
        if fr.sends != n_sends:
            continue
        if all(check_table(ctx.tabs[n], eff[n][0], eff[n][1], fr.t[n]) for n in TABLES):
            return True
    return False


def verify(task_id, pre, post, trace, answer):
    """Return "PASS" or "FAIL". Never raises."""
    try:
        return "PASS" if _verify(task_id, pre, post, trace) else "FAIL"
    except Exception:
        return "FAIL"
