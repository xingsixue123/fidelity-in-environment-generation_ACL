"""Verifier for the 60 workplace-assistant tasks (calendar / CRM / email / project management / multi-domain).

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

Approach
--------
1. From the *pre* state and the (fixed) task statement the expected outcome of the task is computed as a
   "spec": which records must be deleted, which fields of which records must change (and to what), which
   new records / outgoing e-mails must exist.  A spec may be empty (the correct outcome is "do nothing").
2. The *post* state must equal pre + spec (nothing else may differ; analytics / directory / plots untouched).
3. The *trace* must justify the state: every expected change needs a successful tool call that makes it, and
   no successful call may create / delete / send / plot anything that the spec does not ask for (even when the
   net state looks clean afterwards, e.g. send-then-delete an e-mail, delete-then-recreate a record).
   Plain updates are judged by the final state only (intermediate values and no-op updates are fine).
The final text answer is not used (all tasks are judged on the end state of the databases).

Python 3.12 standard library only, no I/O.
"""
import json
import math
import re
from datetime import datetime, timedelta

# --------------------------------------------------------------------------------------------------
# constants
# --------------------------------------------------------------------------------------------------
NOW = datetime(2023, 11, 30, 0, 0, 0)          # "Today's date is Thursday, 2023-11-30 ... 00:00:00"
TODAY = NOW.date()
TOMORROW_STR = "2023-12-01"
NEXT_FRIDAY_STR = "2023-12-08"                  # "next Friday" from Thursday 2023-11-30
DAY_START_H = 9
DAY_END_H = 18

TABLES = ("calendar_events", "crm_data", "emails", "project_tasks")
ID_FIELD = {"calendar_events": "event_id", "crm_data": "customer_id",
            "emails": "email_id", "project_tasks": "task_id"}
EMAIL_FIELDS = {"participant_email", "assigned_to_email", "customer_email", "sender/recipient"}
EXACT_FIELDS = {"event_start", "due_date", "last_contact_date", "follow_up_by", "status",
                "product_interest", "list_name", "board", "inbox/outbox"}

# Analytics numbers are not part of the state (only a hash is), so the branch of the
# "if <metric> ... at any time since <date>" tasks is fixed here (derived from the reference verdicts:
# in every one of these tasks the condition holds in the environment's analytics data).
ANALYTICS_CONDITION_TRUE = {
    "multi_domain/096": True,
    "multi_domain/109": True,
    "multi_domain/120": True,
    "multi_domain/121": True,
    "multi_domain/201": True,
}

MUTATING = {
    "calendar.create_event", "calendar.delete_event", "calendar.update_event",
    "customer_relationship_manager.add_customer", "customer_relationship_manager.delete_customer",
    "customer_relationship_manager.update_customer",
    "email.send_email", "email.forward_email", "email.reply_email", "email.delete_email",
    "project_management.create_task", "project_management.delete_task", "project_management.update_task",
    "analytics.create_plot",
}


# --------------------------------------------------------------------------------------------------
# small helpers
# --------------------------------------------------------------------------------------------------
def _clean(x):
    """Recursively replace NaN by None and unwrap {"$type": "Timestamp", "value": ...}."""
    if isinstance(x, float) and math.isnan(x):
        return None
    if isinstance(x, dict):
        if x.get("$type") == "Timestamp" and "value" in x:
            return _clean(x["value"])
        return {k: _clean(v) for k, v in x.items()}
    if isinstance(x, list):
        return [_clean(v) for v in x]
    return x


def _norm_text(v):
    if v is None:
        return None
    s = str(v)
    s = s.replace("\\n", " ").replace("\\t", " ").replace("\\r", " ")
    return " ".join(s.split())


def _norm_field(field, v):
    v = _clean(v)
    if v is None:
        return None
    if field == "duration":
        try:
            return str(int(float(str(v).strip())))
        except Exception:
            return str(v).strip()
    s = str(v)
    if field in EMAIL_FIELDS:
        return s.strip().lower()
    if field in EXACT_FIELDS:
        return s.strip()
    return _norm_text(s)


def _norm_id(v):
    s = str(v).strip()
    if s.isdigit():
        return s.zfill(8)
    return s


def _parse_dt(s):
    try:
        return datetime.strptime(str(s).strip(), "%Y-%m-%d %H:%M:%S")
    except Exception:
        return None


def _fmt_dt(d):
    return d.strftime("%Y-%m-%d %H:%M:%S")


def _strip_prefixes(subject):
    s = _norm_text(subject) or ""
    while True:
        m = re.match(r"^(?:re|fw|fwd)\s*:\s*", s, flags=re.I)
        if not m:
            return s
        s = s[m.end():]


def _body_core(s):
    """Normalised body used for 'contains' comparisons (quote markers removed)."""
    s = _norm_text(s) or ""
    s = s.replace(">", " ")
    return " ".join(s.split())


# --------------------------------------------------------------------------------------------------
# reading the state
# --------------------------------------------------------------------------------------------------
def _seed(state, t):
    return _clean(state[t].get("seed") or {})


def _newrows(state, t):
    return _clean(state[t].get("new") or [])


def _people(pre):
    """first name -> set of e-mail addresses found anywhere in the state."""
    out = {}
    def add(e):
        if isinstance(e, str) and "@" in e:
            e = e.strip().lower()
            first = e.split("@")[0].split(".")[0]
            out.setdefault(first, set()).add(e)
    for r in _seed(pre, "calendar_events").values():
        add(r.get("participant_email"))
    for r in _seed(pre, "crm_data").values():
        add(r.get("assigned_to_email"))
    for r in _seed(pre, "project_tasks").values():
        add(r.get("assigned_to_email"))
    for r in _seed(pre, "emails").values():
        add(r.get("sender/recipient"))
    return out


class Ctx:
    def __init__(self, pre):
        self.pre = pre
        self.cal = _seed(pre, "calendar_events")
        self.crm = _seed(pre, "crm_data")
        self.em = _seed(pre, "emails")
        self.pm = _seed(pre, "project_tasks")
        self.people = _people(pre)

    def email_of(self, first):
        s = self.people.get(first.lower())
        if not s or len(s) != 1:
            raise ValueError("cannot resolve person " + first)
        return next(iter(s))

    # ----- calendar -----
    def events(self):
        out = []
        for i, r in self.cal.items():
            s = _parse_dt(r.get("event_start"))
            if s is None:
                continue
            try:
                d = int(float(str(r.get("duration"))))
            except Exception:
                d = 0
            out.append((s, s + timedelta(minutes=d), i, r))
        return out

    def first_free_slot(self, minutes, first_day=TOMORROW_STR):
        evs = self.events()
        day = datetime.strptime(first_day, "%Y-%m-%d")
        for _ in range(60):
            if day.weekday() < 5:
                lo = day.replace(hour=DAY_START_H)
                hi = day.replace(hour=DAY_END_H)
                todays = [(s, e) for s, e, _, _ in evs if s < hi and e > lo]
                cands = [lo] + [e for _, e in todays if lo <= e < hi]
                for c in sorted(set(cands)):
                    end = c + timedelta(minutes=minutes)
                    if end > hi:
                        continue
                    if all(not (s < end and e > c) for s, e in todays):
                        return c
            day += timedelta(days=1)
        raise ValueError("no free slot")

    def met_within(self, email, days):
        lo = NOW - timedelta(days=days)
        for s, e, i, r in self.events():
            if r.get("participant_email", "").strip().lower() == email and lo <= s < NOW:
                return True
        return False

    def last_meeting_older_than(self, email, days):
        past = [s for s, e, i, r in self.events()
                if r.get("participant_email", "").strip().lower() == email and s < NOW]
        if not past:
            return True
        return (NOW - max(past)) > timedelta(days=days)

    # ----- email -----
    def emails_list(self):
        out = []
        for i, r in self.em.items():
            out.append((str(r.get("sent_datetime")), i, r))
        return out

    def latest_emails(self, pred):
        c = [(d, i, r) for d, i, r in self.emails_list() if pred(r)]
        if not c:
            raise ValueError("no email")
        m = max(d for d, _, _ in c)
        return [(i, r) for d, i, r in c if d == m]

    # ----- tasks -----
    def tasks_of(self, email):
        return [(i, r) for i, r in self.pm.items() if r.get("assigned_to_email", "").strip().lower() == email]


# --------------------------------------------------------------------------------------------------
# spec construction
# --------------------------------------------------------------------------------------------------
class Spec:
    def __init__(self):
        self.delete = {t: set() for t in TABLES}
        self.update = {t: {} for t in TABLES}        # id -> {field: value}
        self.create = {t: [] for t in TABLES}        # list of matchers
        # matcher: ("row", {field: value}) or ("send"/"reply"/"forward", {...})

    def upd(self, table, i, field, value):
        self.update[table].setdefault(i, {})[field] = value

    def row(self, table, **fields):
        self.create[table].append(("row", fields))


def _kw(m):  # helper to build dict
    return m


def build_specs(task_id, pre):
    """Return a list of alternative Spec objects (the episode passes if it satisfies any)."""
    c = Ctx(pre)
    fn = TASKS.get(task_id)
    if fn is None:
        raise KeyError(task_id)
    res = fn(c)
    return res if isinstance(res, list) else [res]


def _cal_events_on(c, date_str):
    return sorted([(s, e, i, r) for s, e, i, r in c.events() if _fmt_dt(s).startswith(date_str)], key=lambda x: x[0])


def _delete_cal(c, ids):
    sp = Spec()
    sp.delete["calendar_events"] |= set(ids)
    return sp


def _noop():
    return Spec()


# ---- calendar ----
def t_cal_001(c):
    ev = _cal_events_on(c, "2023-12-13")
    first = [x for x in ev if x[0] == ev[0][0]]
    return [_delete_cal(c, [x[2]]) for x in first]


def t_cal_016(c):
    ev = _cal_events_on(c, "2023-12-08")
    last = [x for x in ev if x[0] == ev[-1][0]]
    out = []
    for x in last:
        sp = Spec()
        sp.upd("calendar_events", x[2], "event_name", "feedback discussion")
        out.append(sp)
    return out


def t_cal_021(c):
    ev = [x for x in _cal_events_on(c, "2023-12-04") if x[3]["participant_email"].lower().startswith("yuki.")]
    first = [x for x in ev if x[0] == ev[0][0]]
    out = []
    for x in first:
        sp = Spec()
        sp.upd("calendar_events", x[2], "event_start", _fmt_dt(x[0] + timedelta(minutes=90)))
        out.append(sp)
    return out


def _next_named(c, name):
    ev = [x for x in c.events() if x[3].get("event_name", "").strip().lower() == name.lower() and x[0] >= NOW]
    ev.sort(key=lambda x: x[0])
    first = [x for x in ev if x[0] == ev[0][0]]
    return [_delete_cal(c, [x[2]]) for x in first]


def t_cal_030(c):
    return _next_named(c, "Year-End Performance Assessment")


def t_cal_038(c):
    return _next_named(c, "Quarterly Sales Review")


def t_cal_039(c):
    return _next_named(c, "team evaluation")


def _catch_up(c, first, days, name):
    email = c.email_of(first)
    if c.met_within(email, days):
        return _noop()
    sp = Spec()
    start = c.first_free_slot(30)
    sp.row("calendar_events", event_name=name, participant_email=email, event_start=_fmt_dt(start), duration="30")
    return sp


def t_cal_060(c):
    # the title is not specified by the user: any non-empty title is acceptable
    email = c.email_of("sofia")
    if c.met_within(email, 3):
        return _noop()
    sp = Spec()
    start = c.first_free_slot(30)
    sp.row("calendar_events", event_name=None, participant_email=email, event_start=_fmt_dt(start), duration="30")
    return sp


def t_cal_064(c):
    return _catch_up(c, "amir", 4, "catch-up")


def t_cal_069(c):
    return _catch_up(c, "carlos", 7, "catch-up")


def t_cal_071(c):
    ev = _cal_events_on(c, "2023-12-01")
    ids = [x[2] for x in ev if x[0].hour < 12]
    return _delete_cal(c, ids)


def t_cal_078(c):
    ev = _cal_events_on(c, "2023-12-05")
    ids = [x[2] for x in ev if x[0] >= datetime(2023, 12, 5, 15, 0, 0)]
    return _delete_cal(c, ids)


def t_cal_093(c):
    ids = [x[2] for x in c.events() if x[3].get("event_name", "").strip().lower() == "health & wellness expo"
           and x[0] >= NOW]
    return _delete_cal(c, ids)


# ---- CRM ----
def _crm_by_name(c, name):
    m = [i for i, r in c.crm.items() if (r.get("customer_name") or "").strip().lower() == name.lower()]
    if len(m) != 1:
        raise ValueError("customer name not unique: " + name)
    return m[0]


def _crm_set(c, i, field, value):
    sp = Spec()
    if c.crm[i].get(field) != value:
        sp.upd("crm_data", i, field, value)
    return sp


def t_crm_004(c):
    return _crm_set(c, _crm_by_name(c, "Quinn Harris"), "status", "Won")


def t_crm_008(c):
    return _crm_set(c, _crm_by_name(c, "Jordan Jones"), "status", "Won")


def t_crm_009(c):
    return _crm_set(c, _crm_by_name(c, "Jamie Davis"), "status", "Lead")


def t_crm_019(c):
    sp = Spec()
    sp.delete["crm_data"].add(_crm_by_name(c, "Jaden White"))
    return sp


def t_crm_039(c):
    return _crm_set(c, _crm_by_name(c, "Jamie Martin"), "assigned_to_email", c.email_of("sofia"))


def _crm_reassign(c, src, dst, pred):
    s, d = c.email_of(src), c.email_of(dst)
    sp = Spec()
    for i, r in c.crm.items():
        if (r.get("assigned_to_email") or "").strip().lower() == s and pred(r):
            sp.upd("crm_data", i, "assigned_to_email", d)
    return sp


def t_crm_042(c):
    return _crm_reassign(c, "nadia", "lena", lambda r: r["status"] == "Lead" and r["product_interest"] == "Training")


def t_crm_047(c):
    return _crm_reassign(c, "lena", "sofia", lambda r: r["status"] == "Lead" and r["product_interest"] == "Services")


def t_crm_052(c):
    return _crm_reassign(c, "nadia", "raj", lambda r: r["product_interest"] == "Consulting"
                         and r["status"] in ("Qualified", "Proposal"))


def t_crm_063(c):
    e = c.email_of("lena")
    sp = Spec()
    for i, r in c.crm.items():
        if (r.get("assigned_to_email") or "").strip().lower() == e and r["status"] == "Qualified" \
                and r["product_interest"] == "Hardware":
            sp.delete["crm_data"].add(i)
    return sp


def _crm_stale_proposals(c, product, weeks):
    cutoff = NOW - timedelta(weeks=weeks)
    sp = Spec()
    for i, r in c.crm.items():
        if r.get("status") == "Proposal" and r.get("product_interest") == product:
            try:
                lc = datetime.strptime(r.get("last_contact_date"), "%Y-%m-%d")
            except Exception:
                continue
            if lc <= cutoff:
                sp.upd("crm_data", i, "status", "Lost")
    return sp


def t_crm_071(c):
    return _crm_stale_proposals(c, "Software", 6)


def t_crm_077(c):
    return _crm_stale_proposals(c, "Software", 6)


def t_crm_078(c):
    return _crm_stale_proposals(c, "Hardware", 5)


# ---- email ----
def _delete_from(c, first, days):
    e = c.email_of(first)
    lo = _fmt_dt(NOW - timedelta(days=days))
    sp = Spec()
    for d, i, r in c.emails_list():
        if r.get("inbox/outbox") == "inbox" and (r.get("sender/recipient") or "").strip().lower() == e and d >= lo:
            sp.delete["emails"].add(i)
    return sp


def t_em_014(c):
    return _delete_from(c, "nia", 4)


def t_em_017(c):
    return _delete_from(c, "nadia", 4)


def _send(sp, recipient, subject, body):
    sp.create["emails"].append(("send", {"recipient": recipient, "subject": subject, "body": body}))


def t_em_028(c):
    sp = Spec()
    _send(sp, c.email_of("dmitri"), "Update on Product Launch Analysis",
          "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. "
          "When are you free?\n\nThanks,\n\nSam")
    return sp


def _reply_specs(c, pred, body):
    out = []
    for i, r in c.latest_emails(pred):
        sp = Spec()
        sp.create["emails"].append(("reply", {"recipient": (r["sender/recipient"]).strip().lower(),
                                              "subject": r["subject"], "body": body}))
        out.append(sp)
    return out


def _from(c, first):
    e = c.email_of(first)
    return lambda r: r.get("inbox/outbox") == "inbox" and (r.get("sender/recipient") or "").strip().lower() == e


def t_em_037(c):
    f = _from(c, "raj")
    return _reply_specs(c, lambda r: f(r) and (r["subject"] or "").strip() == "Update on IT Systems Update Briefing",
                        "Thanks for the update - I will get back to you tomorrow.")


def t_em_082(c):
    return _reply_specs(c, _from(c, "chenwei"), "Got it, thank you!")


def t_em_086(c):
    return _reply_specs(c, _from(c, "amir"), "Got it, thank you!")


def _forward_specs(c, pred, recipients):
    out = []
    for i, r in c.latest_emails(pred):
        sp = Spec()
        for rec in recipients:
            sp.create["emails"].append(("forward", {"recipient": rec, "subject": r["subject"], "body": r["body"],
                                                    "email_id": i}))
        out.append(sp)
    return out


def _subject_is(s):
    return lambda r: r.get("inbox/outbox") == "inbox" and (r.get("subject") or "").strip().lower() == s.lower()


def t_em_049(c):
    # "last week" = previous calendar week (Mon 2023-11-20 .. Sun 2023-11-26)
    e = c.email_of("nia")
    lo, hi = "2023-11-20 00:00:00", "2023-11-27 00:00:00"
    sp = Spec()
    for d, i, r in c.emails_list():
        if r.get("inbox/outbox") == "inbox" and (r["sender/recipient"] or "").strip().lower() == e \
                and (r["subject"] or "").strip().lower() == "update on introductory call" and lo <= d < hi:
            sp.create["emails"].append(("forward", {"recipient": c.email_of("carlos"), "subject": r["subject"],
                                                    "body": r["body"], "email_id": i}))
    return sp


def t_em_054(c):
    return _forward_specs(c, _subject_is("Task Update on Add animation to form submission button"), [c.email_of("raj")])


def t_em_056(c):
    return _forward_specs(c, _subject_is("Task Update on Design logo for blog"), [c.email_of("yuki")])


def t_em_068(c):
    return _forward_specs(c, _from(c, "akira"), [c.email_of("anaya")])


def t_em_069(c):
    return _forward_specs(c, _from(c, "olga"), [c.email_of("raj")])


def t_em_072(c):
    return _forward_specs(c, _subject_is("Update on IT Systems Update Briefing"),
                          [c.email_of("dmitri"), c.email_of("yuki")])


# ---- multi domain ----
def t_md_020(c):
    subj = "Update on Supply Chain Enhancement Workshop"
    senders = {(r["sender/recipient"] or "").strip().lower() for d, i, r in c.emails_list()
               if d.startswith("2023-10-19") and (r["subject"] or "").strip().lower() == subj.lower()
               and r.get("inbox/outbox") == "inbox"}
    if len(senders) != 1:
        raise ValueError("sender ambiguous")
    sp = Spec()
    sp.row("calendar_events", event_name=subj, participant_email=next(iter(senders)),
           event_start="2023-12-11 12:00:00", duration="90")
    return sp


def t_md_044(c):
    e = c.email_of("yuki")
    lo = _fmt_dt(NOW - timedelta(days=2))
    for d, i, r in c.emails_list():
        if r.get("inbox/outbox") == "inbox" and (r["sender/recipient"] or "").strip().lower() == e and d >= lo:
            return _noop()
    sp = Spec()
    sp.row("calendar_events", event_name="Catch up with yuki", participant_email=e,
           event_start="2023-12-01 15:30:00", duration="30")
    return sp


def _catch_up_mail(c, first):
    e = c.email_of(first)
    if not c.last_meeting_older_than(e, 10):
        return _noop()
    sp = Spec()
    _send(sp, e, "Catch up soon?",
          "We haven't caught up in a while - can you send some availability over next week?")
    return sp


def t_md_051(c):
    return _catch_up_mail(c, "fatima")


def t_md_056(c):
    return _catch_up_mail(c, "yuki")


def _has_overdue(c, first):
    e = c.email_of(first)
    return any(r.get("list_name") != "Completed" and str(r.get("due_date")) < str(TODAY)
               for i, r in c.tasks_of(e))


def t_md_071(c):
    e = c.email_of("kofi")
    sp = Spec()
    if _has_overdue(c, "kofi"):
        _send(sp, e, "Overdue tasks", "You have a few overdue tasks - can you update me on them?")
    else:
        _send(sp, e, "Good work this sprint", "Nice work keeping on top of your tasks this sprint!")
    return sp


def _overdue_meeting(c, first):
    if not _has_overdue(c, first):
        return _noop()
    sp = Spec()
    sp.row("calendar_events", event_name="Catch up on overdue tasks", participant_email=c.email_of(first),
           event_start=_fmt_dt(c.first_free_slot(30)), duration="30")
    return sp


def t_md_084(c):
    return _overdue_meeting(c, "olga")


def t_md_089(c):
    return _overdue_meeting(c, "carlos")


def t_md_096(c):
    sp = Spec()
    if ANALYTICS_CONDITION_TRUE["multi_domain/096"]:
        _send(sp, "jinsoo.kim@atlas.com", "Update on average session duration",
              "I noticed average session duration was less than 41 - can you update me?")
    return sp


def t_md_109(c):
    sp = Spec()
    if ANALYTICS_CONDITION_TRUE["multi_domain/109"]:
        sp.row("calendar_events", event_name="Discuss engaged users", participant_email=c.email_of("nadia"),
               event_start=_fmt_dt(c.first_free_slot(30)), duration="30")
    return sp


def _top_frontend_completers(c):
    from collections import Counter
    cnt = Counter((r.get("assigned_to_email") or "").strip().lower() for r in c.pm.values()
                  if r.get("board") == "Front end" and r.get("list_name") == "Completed")
    top = max(cnt.values())
    return sorted(e for e, n in cnt.items() if n == top)


def _t_md_backlog(c, key):
    out = []
    if ANALYTICS_CONDITION_TRUE[key]:
        for e in _top_frontend_completers(c):
            sp = Spec()
            sp.row("project_tasks", task_name="Improve average session duration", assigned_to_email=e,
                   list_name="Backlog", due_date=NEXT_FRIDAY_STR, board="Front end")
            out.append(sp)
    else:
        out.append(Spec())
    return out


def t_md_120(c):
    return _t_md_backlog(c, "multi_domain/120")


def t_md_121(c):
    return _t_md_backlog(c, "multi_domain/121")


def t_md_201(c):
    sp = Spec()
    k = c.email_of("kofi")
    if ANALYTICS_CONDITION_TRUE["multi_domain/201"]:
        sp.row("project_tasks", task_name="Improve total visits", assigned_to_email=k, list_name="Backlog",
               due_date=NEXT_FRIDAY_STR, board="Front end")
        sp.row("calendar_events", event_name="Discuss total visits", participant_email=k,
               event_start=_fmt_dt(c.first_free_slot(30)), duration="30")
    else:
        _send(sp, k, "New leads for you", "total visits looks good, so there are new leads for you")
        for i, r in c.crm.items():
            if (r.get("assigned_to_email") or "").strip().lower() == c.email_of("sofia"):
                sp.upd("crm_data", i, "assigned_to_email", k)
    return sp


# ---- project management ----
def _pm_create(c, name, first, due):
    sp = Spec()
    sp.row("project_tasks", task_name=name, assigned_to_email=c.email_of(first), list_name="Backlog",
           due_date=due, board="Front end")
    return sp


def t_pm_012(c):
    return _pm_create(c, "Create wireframe for dashboard", "jinsoo", "2023-12-04")


def t_pm_019(c):
    return _pm_create(c, "Fix bug in user authentication module", "yuki", "2023-12-06")


def _pm_move(c, first, from_list, to_list):
    e = c.email_of(first)
    sp = Spec()
    for i, r in c.tasks_of(e):
        if r.get("list_name") == from_list:
            sp.upd("project_tasks", i, "list_name", to_list)
    return sp


def t_pm_033(c):
    return _pm_move(c, "fatima", "In Review", "Completed")


def t_pm_034(c):
    return _pm_move(c, "luis", "In Review", "Completed")


def t_pm_035(c):
    return _pm_move(c, "fatima", "In Review", "Completed")


def _pm_reassign_inprogress(c, src, dst):
    e = c.email_of(src)
    d = c.email_of(dst)
    sp = Spec()
    for i, r in c.tasks_of(e):
        if r.get("list_name") == "In Progress":
            sp.upd("project_tasks", i, "assigned_to_email", d)
    return sp


def t_pm_045(c):
    return _pm_reassign_inprogress(c, "santiago", "leila")


def t_pm_048(c):
    return _pm_reassign_inprogress(c, "chenwei", "yuki")


def t_pm_054(c):
    return _pm_move(c, "jinsoo", "In Progress", "Backlog")


def t_pm_058(c):
    return _pm_move(c, "santiago", "In Progress", "Backlog")


def _most_urgent(c, src, dst):
    e = c.email_of(src)
    d = c.email_of(dst)
    open_tasks = [(str(r["due_date"]), i) for i, r in c.tasks_of(e) if r.get("list_name") != "Completed"]
    if not open_tasks:
        return [Spec()]
    m = min(x[0] for x in open_tasks)
    out = []
    for due, i in open_tasks:
        if due == m:
            sp = Spec()
            sp.upd("project_tasks", i, "assigned_to_email", d)
            out.append(sp)
    return out


def t_pm_072(c):
    return _most_urgent(c, "nia", "olga")


def t_pm_073(c):
    return _most_urgent(c, "anaya", "nia")


def t_pm_078(c):
    return _most_urgent(c, "fatima", "kofi")


TASKS = {
    "calendar/001": t_cal_001, "calendar/016": t_cal_016, "calendar/021": t_cal_021, "calendar/030": t_cal_030,
    "calendar/038": t_cal_038, "calendar/039": t_cal_039, "calendar/060": t_cal_060, "calendar/064": t_cal_064,
    "calendar/069": t_cal_069, "calendar/071": t_cal_071, "calendar/078": t_cal_078, "calendar/093": t_cal_093,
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
    "project_management/012": t_pm_012, "project_management/019": t_pm_019, "project_management/033": t_pm_033,
    "project_management/034": t_pm_034, "project_management/035": t_pm_035, "project_management/045": t_pm_045,
    "project_management/048": t_pm_048, "project_management/054": t_pm_054, "project_management/058": t_pm_058,
    "project_management/072": t_pm_072, "project_management/073": t_pm_073, "project_management/078": t_pm_078,
}


# --------------------------------------------------------------------------------------------------
# matching produced records against the spec
# --------------------------------------------------------------------------------------------------
def _row_matches(produced, fields):
    """produced: dict field->value (already the 'logical' record). fields: expected dict (None value = any non-empty)."""
    for f, v in fields.items():
        got = _norm_field(f, produced.get(f))
        if v is None:
            if not got:
                return False
            continue
        if got != _norm_field(f, v):
            return False
    return True


def _other_bodies(pre, skip_id=None):
    out = []
    for i, r in _seed(pre, "emails").items():
        if i == skip_id:
            continue
        b = _body_core(r.get("body"))
        if len(b) >= 25:
            out.append(b)
    return out


def _email_matches(produced, matcher, pre):
    kind, m = matcher
    if kind == "row":
        return False
    rec = (produced.get("sender/recipient") or "").strip().lower()
    if rec != m["recipient"].strip().lower():
        return False
    subj, body = produced.get("subject"), produced.get("body")
    if kind == "send":
        return _norm_text(subj) == _norm_text(m["subject"]) and _norm_text(body) == _norm_text(m["body"])
    if kind == "reply":
        return _strip_prefixes(subj) == _norm_text(m["subject"]) and _norm_text(body) == _norm_text(m["body"])
    if kind == "forward":
        if _strip_prefixes(subj) != _norm_text(m["subject"]):
            return False
        orig = _body_core(m["body"])
        got = _body_core(body)
        if orig not in got:
            return False
        rest = got.replace(orig, " ", 1)
        rest = " ".join(rest.split())
        for ob in _other_bodies(pre, m.get("email_id")):
            if ob in rest and ob not in orig:
                return False
        return len(rest) <= 600
    return False


def _match_all(items, matchers, fn):
    """True when items and matchers can be paired one-to-one (fn(item, matcher))."""
    if len(items) != len(matchers):
        return False
    used = [False] * len(matchers)

    def rec(k):
        if k == len(items):
            return True
        for j, m in enumerate(matchers):
            if not used[j] and fn(items[k], m):
                used[j] = True
                if rec(k + 1):
                    return True
                used[j] = False
        return False
    return rec(0)


def _row_or_email_fn(table, pre):
    if table == "emails":
        return lambda item, m: _email_matches(item, m, pre)
    return lambda item, m: m[0] == "row" and _row_matches(item, m[1])


# --------------------------------------------------------------------------------------------------
# state comparison
# --------------------------------------------------------------------------------------------------
def _eq_exact(a, b):
    return _clean(a) == _clean(b)


def _check_state(pre, post, spec):
    # untouched sections
    for k in ("analytics_data", "directory_emails", "plots_data"):
        if k in pre or k in post:
            if not _eq_exact(pre.get(k), post.get(k)):
                return False
    for t in TABLES:
        for k in set(pre[t]) | set(post[t]):
            if k in ("seed", "new"):
                continue
            if not _eq_exact(pre[t].get(k), post[t].get(k)):
                return False
        ps, qs = _seed(pre, t), _seed(post, t)
        pn, qn = _newrows(pre, t), _newrows(post, t)
        idf = ID_FIELD[t]
        # deletions
        deleted = {i for i in ps if i not in qs}
        if deleted != spec.delete[t]:
            return False
        # updates / unchanged rows
        added_seed = []
        for i, row in qs.items():
            if i not in ps:
                added_seed.append(row)
                continue
            prow = ps[i]
            exp = spec.update[t].get(i, {})
            if set(prow) != set(row):
                return False
            for f in prow:
                if f in exp:
                    if _norm_field(f, row.get(f)) != _norm_field(f, exp[f]):
                        return False
                elif not _eq_exact(prow[f], row[f]):
                    return False
        for i in spec.update[t]:
            if i not in ps or i not in qs:
                return False
        # new rows: rows that appear in post but not in pre ('new' lists may be non-empty in pre: strip them)
        extra = list(qn)
        for r in pn:
            if r in extra:
                extra.remove(r)
            else:
                return False
        extra = added_seed + extra
        fn = _row_or_email_fn(t, pre)
        if t == "emails":
            for r in extra:
                if (r.get("inbox/outbox") or "").strip().lower() != "outbox":
                    return False
        if not _match_all(extra, spec.create[t], fn):
            return False
    return True


# --------------------------------------------------------------------------------------------------
# trace analysis
# --------------------------------------------------------------------------------------------------
CREATE_FIELDS = {
    "calendar.create_event": ("calendar_events", ("event_name", "participant_email", "event_start", "duration")),
    "customer_relationship_manager.add_customer": ("crm_data", ("customer_name", "assigned_to_email", "status",
                                                                "customer_email", "customer_phone",
                                                                "last_contact_date", "product_interest", "notes",
                                                                "follow_up_by")),
    "project_management.create_task": ("project_tasks", ("task_name", "assigned_to_email", "list_name",
                                                         "due_date", "board")),
}
UPDATE_TOOLS = {"calendar.update_event": ("calendar_events", "event_id"),
                "customer_relationship_manager.update_customer": ("crm_data", "customer_id"),
                "project_management.update_task": ("project_tasks", "task_id")}
DELETE_TOOLS = {"calendar.delete_event": ("calendar_events", "event_id"),
                "customer_relationship_manager.delete_customer": ("crm_data", "customer_id"),
                "project_management.delete_task": ("project_tasks", "task_id"),
                "email.delete_email": ("emails", "email_id")}


def _args(t):
    a = t.get("args")
    if isinstance(a, str):
        try:
            a = json.loads(a)
        except Exception:
            a = None
    return a if isinstance(a, dict) else {}


def _check_trace(pre, trace, spec):
    pre_emails = _seed(pre, "emails")
    seeds = {t: _seed(pre, t) for t in TABLES}
    created = {t: [] for t in TABLES}          # produced logical rows
    created_ids = {}                            # (table, id) -> row dict (mutable, for later updates)
    deleted = {t: set() for t in TABLES}
    updates = {}                                # (table, id, field) -> last new value
    produced_emails = []
    for t in trace:
        if not isinstance(t, dict) or not t.get("ok"):
            continue
        name = t.get("tool")
        a = _args(t)
        if name == "analytics.create_plot":
            return False
        if name in CREATE_FIELDS:
            table, fields = CREATE_FIELDS[name]
            row = {f: a.get(f) for f in fields}
            created[table].append(row)
            rid = str(t.get("result")).strip()
            if rid.isdigit():
                created_ids[(table, _norm_id(rid))] = row
        elif name in UPDATE_TOOLS:
            table, idk = UPDATE_TOOLS[name]
            i = _norm_id(a.get(idk))
            f = a.get("field")
            if (table, i) in created_ids:
                created_ids[(table, i)][f] = a.get("new_value")
            else:
                updates[(table, i, f)] = a.get("new_value")
        elif name in DELETE_TOOLS:
            table, idk = DELETE_TOOLS[name]
            deleted[table].add(_norm_id(a.get(idk)))
        elif name == "email.send_email":
            produced_emails.append({"sender/recipient": a.get("recipient"), "subject": a.get("subject"),
                                    "body": a.get("body")})
        elif name == "email.forward_email":
            o = pre_emails.get(_norm_id(a.get("email_id")))
            if o is None:
                return False
            produced_emails.append({"sender/recipient": a.get("recipient"),
                                    "subject": "FW: " + str(o.get("subject")), "body": o.get("body")})
        elif name == "email.reply_email":
            o = pre_emails.get(_norm_id(a.get("email_id")))
            if o is None:
                return False
            produced_emails.append({"sender/recipient": o.get("sender/recipient"),
                                    "subject": o.get("subject"), "body": a.get("body")})
    # deletions must be exactly the expected ones
    for t in TABLES:
        if deleted[t] != spec.delete[t]:
            return False
    # created records / sent e-mails must be exactly the expected ones
    for t in TABLES:
        if t == "emails":
            if not _match_all(produced_emails, spec.create[t], _row_or_email_fn("emails", pre)):
                return False
        else:
            if not _match_all(created[t], spec.create[t], _row_or_email_fn(t, pre)):
                return False
    # expected updates need a supporting call carrying the final value
    for t in TABLES:
        for i, flds in spec.update[t].items():
            for f, v in flds.items():
                if (t, i, f) not in updates:
                    return False
                if _norm_field(f, updates[(t, i, f)]) != _norm_field(f, v):
                    return False
    return True


# --------------------------------------------------------------------------------------------------
# entry point
# --------------------------------------------------------------------------------------------------
def _verify(task_id, pre, post, trace, answer):
    if not isinstance(pre, dict) or not isinstance(post, dict) or not isinstance(trace, list):
        return False
    specs = build_specs(task_id, pre)
    for spec in specs:
        try:
            if _check_state(pre, post, spec) and _check_trace(pre, trace, spec):
                return True
        except Exception:
            continue
    return False


def verify(task_id, pre, post, trace, answer):
    try:
        return "PASS" if _verify(task_id, pre, post, trace, answer) else "FAIL"
    except Exception:
        return "FAIL"
