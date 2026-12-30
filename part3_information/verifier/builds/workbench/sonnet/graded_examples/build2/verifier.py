"""Verifier for the workplace tool-use environment (email / calendar / CRM / project management).

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

Approach
--------
1. For each of the 60 tasks, derive from the *pre* state (plus the fixed "now" given in the task
   statement: Thursday 2023-11-30 00:00:00) the exact set of changes that a correct solution makes:
   records to delete, fields to update, records to create (or emails to send).
2. The *post* state must equal "pre + exactly those changes" (strict on everything else: other
   records, other tables, plots, analytics, directory).
3. The *trace* must back that state up: every expected change needs a successful tool call, and no
   successful write call may touch anything outside the expected scope (extra emails, extra
   creations, deletes of other records, effective updates of other records, plots).
   Read-only calls, failed calls, no-op updates and transient re-updates of a target record are fine.
The final answer text is not graded (the tasks are judged on the end state of the databases).
"""

import re
from datetime import datetime, date, timedelta

NOW = datetime(2023, 11, 30, 0, 0, 0)
TODAY = NOW.date()
TOMORROW = TODAY + timedelta(days=1)

T_EMAIL = "emails"
T_CAL = "calendar_events"
T_TASK = "project_tasks"
T_CRM = "crm_data"
TABLES = (T_EMAIL, T_CAL, T_TASK, T_CRM)
ID_COL = {T_EMAIL: "email_id", T_CAL: "event_id", T_TASK: "task_id", T_CRM: "customer_id"}

ANY = object()  # wildcard: any non-empty string

# ----------------------------------------------------------------------------------------------
# normalisation helpers
# ----------------------------------------------------------------------------------------------


def _s(x):
    if x is None:
        return ""
    if isinstance(x, str):
        return x.strip()
    return str(x).strip()


def _text(x):
    return _s(x).replace("\r\n", "\n").replace("\r", "\n")


def _em(x):
    return _s(x).lower()


def _id(x):
    s = _s(x)
    return s.zfill(8) if s.isdigit() else s


_EMAILISH = {"participant_email", "assigned_to_email", "customer_email", "sender/recipient"}


def _normf(field, value):
    if field in _EMAILISH:
        return _em(value)
    return _text(value)


_DT_RE = re.compile(r"^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d$")
_D_RE = re.compile(r"^\d{4}-\d\d-\d\d$")


def _pdt(s):
    return datetime.strptime(_s(s), "%Y-%m-%d %H:%M:%S")


def _pd(s):
    return datetime.strptime(_s(s), "%Y-%m-%d").date()


# ----------------------------------------------------------------------------------------------
# expectation container
# ----------------------------------------------------------------------------------------------


class Exp:
    def __init__(self):
        self.delete = {t: set() for t in TABLES}
        self.update = {t: {} for t in TABLES}  # table -> id -> {field: value}
        self.new = {t: [] for t in TABLES}  # table -> list of spec (dict) / email spec
        self.n_email_out = 0

    def do_delete(self, table, rid):
        self.delete[table].add(rid)

    def do_update(self, table, rid, field, value):
        self.update[table].setdefault(rid, {})[field] = value

    def do_new(self, table, spec):
        self.new[table].append(spec)


# ----------------------------------------------------------------------------------------------
# data access helpers (all derived from `pre`)
# ----------------------------------------------------------------------------------------------


class Ctx:
    def __init__(self, pre):
        self.pre = pre
        self.emails = dict(pre[T_EMAIL]["seed"])
        self.events = dict(pre[T_CAL]["seed"])
        self.tasks = dict(pre[T_TASK]["seed"])
        self.crm = dict(pre[T_CRM]["seed"])
        # records in the `new` lists have no id; they are empty in all given pre-states
        self.new_events = list(pre[T_CAL].get("new", []))
        self.addr = {}
        for coll, col in ((self.events, "participant_email"), (self.tasks, "assigned_to_email"),
                          (self.crm, "assigned_to_email"), (self.emails, "sender/recipient")):
            for r in coll.values():
                a = _em(r.get(col))
                if a:
                    first = a.split(".")[0].split("@")[0]
                    self.addr.setdefault(first, set()).add(a)

    def email_of(self, name):
        name = name.lower()
        c = self.addr.get(name)
        if c and len(c) == 1:
            return next(iter(c))
        if c:
            atlas = sorted(a for a in c if a.endswith("@atlas.com"))
            if atlas:
                return atlas[0]
            return sorted(c)[0]
        return name + "@atlas.com"

    # ---- calendar
    def ev_start(self, r):
        return _pdt(r["event_start"])

    def ev_end(self, r):
        return self.ev_start(r) + timedelta(minutes=int(_s(r["duration"])))

    def all_event_records(self):
        return list(self.events.values()) + self.new_events

    def events_on(self, d):
        out = [r for r in self.events.values() if self.ev_start(r).date() == d]
        return sorted(out, key=lambda r: (self.ev_start(r), r["event_id"]))

    def free_slot(self, day, dur_min):
        """Earliest start on `day` (09:00-18:00) for a meeting of dur_min minutes that overlaps no event."""
        evs = [(self.ev_start(r), self.ev_end(r)) for r in self.all_event_records()]
        lo = datetime(day.year, day.month, day.day, 9, 0, 0)
        hi = datetime(day.year, day.month, day.day, 18, 0, 0)
        cands = [lo] + sorted(e for (s, e) in evs if lo < e < hi)
        dur = timedelta(minutes=dur_min)
        for c in cands:
            if c + dur > hi:
                continue
            if all(not (c < e and s < c + dur) for (s, e) in evs):
                return c
        return None

    def first_free_from(self, day, dur_min):
        d = day
        for _ in range(30):
            c = self.free_slot(d, dur_min)
            if c is not None:
                return c
            d = d + timedelta(days=1)
        return None

    def met_within(self, who, days):
        """Was there a meeting with `who` that started within the last `days` days (and not in the future)?"""
        lo = NOW - timedelta(days=days)
        a = self.email_of(who)
        for r in self.events.values():
            if _em(r["participant_email"]) == a and lo <= self.ev_start(r) <= NOW:
                return True
        return False

    def last_met(self, who):
        a = self.email_of(who)
        best = None
        for r in self.events.values():
            if _em(r["participant_email"]) == a:
                s = self.ev_start(r)
                if s <= NOW and (best is None or s > best):
                    best = s
        return best

    # ---- email
    def em_dt(self, r):
        return _pdt(r["sent_datetime"])

    def emails_from(self, who, since=None, until=None, subject_contains=None, subject_eq=None):
        a = self.email_of(who)
        out = []
        for r in self.emails.values():
            if _em(r["sender/recipient"]) != a or _s(r.get("inbox/outbox")) != "inbox":
                continue
            d = self.em_dt(r)
            if since is not None and d < since:
                continue
            if until is not None and d > until:
                continue
            if subject_eq is not None and _text(r["subject"]) != subject_eq:
                continue
            if subject_contains is not None and subject_contains.lower() not in _text(r["subject"]).lower():
                continue
            out.append(r)
        return sorted(out, key=lambda r: (self.em_dt(r), r["email_id"]))

    def emails_about(self, subject):
        out = [r for r in self.emails.values()
               if _s(r.get("inbox/outbox")) == "inbox" and subject.lower() in _text(r["subject"]).lower()]
        return sorted(out, key=lambda r: (self.em_dt(r), r["email_id"]))

    # ---- tasks
    def tasks_of(self, who, lists=None):
        a = self.email_of(who)
        out = [r for r in self.tasks.values() if _em(r["assigned_to_email"]) == a
               and (lists is None or _s(r["list_name"]) in lists)]
        return sorted(out, key=lambda r: (r["due_date"], r["task_id"]))

    def customers(self, assigned=None, status=None, interest=None):
        out = []
        for r in self.crm.values():
            if assigned is not None and _em(r["assigned_to_email"]) != self.email_of(assigned):
                continue
            if status is not None and _s(r["status"]) not in status:
                continue
            if interest is not None and _s(r["product_interest"]) != interest:
                continue
            out.append(r)
        return sorted(out, key=lambda r: r["customer_id"])

    def customer_by_name(self, name):
        out = [r for r in self.crm.values() if _s(r["customer_name"]).lower() == name.lower()]
        return sorted(out, key=lambda r: r["customer_id"])

    def most_completed_frontend(self):
        cnt = {}
        for r in self.tasks.values():
            if _s(r["board"]) == "Front end" and _s(r["list_name"]) == "Completed":
                a = _em(r["assigned_to_email"])
                cnt[a] = cnt.get(a, 0) + 1
        if not cnt:
            return None
        m = max(cnt.values())
        w = sorted(a for a, c in cnt.items() if c == m)
        return w[0] if len(w) == 1 else w[0]


def _next_weekday(d, weekday):
    """First date strictly after `d` that falls on `weekday` (Mon=0)."""
    x = d + timedelta(days=1)
    while x.weekday() != weekday:
        x += timedelta(days=1)
    return x


def _ds(d):
    return d.strftime("%Y-%m-%d")


def _dts(dt):
    return dt.strftime("%Y-%m-%d %H:%M:%S")


# ----------------------------------------------------------------------------------------------
# spec builders
# ----------------------------------------------------------------------------------------------


def ev_spec(name, who_email, start, dur):
    return {"event_name": name, "participant_email": who_email, "event_start": _dts(start),
            "duration": str(int(dur))}


def task_spec(name, who_email, lst, due, board):
    return {"task_name": name, "assigned_to_email": who_email, "list_name": lst, "due_date": due,
            "board": board}


def _squash(t, lower=True):
    """Whitespace/quote-insensitive form of a body (literal "\\n" sequences, real newlines and '>' markers
    are all treated as blanks)."""
    t = t.replace("\\n", " ").replace("\n", " ").replace(">", " ")
    t = re.sub(r"\s+", " ", t).strip()
    return t.lower() if lower else t


def _foreign_content(wrapper, orig_id, ctx):
    """True when `wrapper` (text around the original body) quotes content of a *different* email."""
    w = _squash(wrapper)
    if len(w) < 40:
        return False
    others = []
    for k, r in ctx.emails.items():
        if k == orig_id:
            continue
        others.append(_squash(_text(r.get("body"))))
    blob = "\x00".join(others)
    step = 8
    for i in range(0, len(w) - 39, step):
        if w[i:i + 40] in blob:
            return True
    # last window as well
    if w[-40:] in blob:
        return True
    return False


def email_send_spec(recipient, subject, body):
    recipient = recipient.lower()
    subject = _text(subject)
    body = _text(body)

    def pred(rec):
        return (_s(rec.get("inbox/outbox")) == "outbox" and _em(rec.get("sender/recipient")) == recipient
                and _text(rec.get("subject")) == subject and _text(rec.get("body")) == body)

    return {"recipient": recipient, "pred": pred, "kind": "send"}


def email_reply_spec(orig, body, ctx):
    recipient = _em(orig["sender/recipient"])
    osub = _text(orig["subject"])
    body = _text(body)
    sub_re = re.compile(r"(?:(?i:re)\s*:\s*)?" + re.escape(osub))

    def pred(rec):
        return (_s(rec.get("inbox/outbox")) == "outbox" and _em(rec.get("sender/recipient")) == recipient
                and sub_re.fullmatch(_text(rec.get("subject"))) is not None
                and _text(rec.get("body")) == body)

    return {"recipient": recipient, "pred": pred, "kind": "reply", "orig": orig["email_id"]}


def email_fwd_spec(orig, recipient, ctx):
    recipient = recipient.lower()
    osub = _text(orig["subject"])
    obody = _text(orig["body"])
    sub_re = re.compile(r"(?:(?i:fwd?)\s*:\s*)?" + re.escape(osub))
    oid = orig["email_id"]

    def pred(rec):
        if not (_s(rec.get("inbox/outbox")) == "outbox" and _em(rec.get("sender/recipient")) == recipient):
            return False
        if sub_re.fullmatch(_text(rec.get("subject"))) is None:
            return False
        body = _text(rec.get("body"))
        i = body.find(obody)
        if i >= 0:
            wrapper = body[:i] + " " + body[i + len(obody):]
        else:
            # tolerate re-quoted / re-wrapped copies of the original text (case-sensitive otherwise)
            sb, so = _squash(body, False), _squash(obody, False)
            j = sb.find(so) if so else -1
            if j < 0:
                return False
            wrapper = sb[:j] + " " + sb[j + len(so):]
        return not _foreign_content(wrapper, oid, ctx)

    return {"recipient": recipient, "pred": pred, "kind": "forward", "orig": oid}


# ----------------------------------------------------------------------------------------------
# per-task expectations
# ----------------------------------------------------------------------------------------------

SOFIA, AMIR, CARLOS = "sofia", "amir", "carlos"


def _delete_event(e, r):
    e.do_delete(T_CAL, r["event_id"])


def t_cal_001(c, e):
    evs = c.events_on(date(2023, 12, 13))
    if evs:
        _delete_event(e, evs[0])


def t_cal_016(c, e):
    evs = c.events_on(date(2023, 12, 8))
    if evs:
        last = max(evs, key=lambda r: (c.ev_start(r), r["event_id"]))
        e.do_update(T_CAL, last["event_id"], "event_name", "feedback discussion")


def t_cal_021(c, e):
    a = c.email_of("yuki")
    evs = [r for r in c.events_on(date(2023, 12, 4)) if _em(r["participant_email"]) == a]
    if evs:
        r = evs[0]
        e.do_update(T_CAL, r["event_id"], "event_start", _dts(c.ev_start(r) + timedelta(minutes=90)))


def _next_named(name):
    def f(c, e):
        cands = [r for r in c.events.values() if _s(r["event_name"]).lower() == name.lower()
                 and c.ev_start(r) >= NOW]
        if cands:
            r = min(cands, key=lambda r: (c.ev_start(r), r["event_id"]))
            _delete_event(e, r)
    return f


def _catchup(who, days, name):
    def f(c, e):
        if not c.met_within(who, days):
            start = c.first_free_from(TOMORROW, 30)
            if start is not None:
                e.do_new(T_CAL, ev_spec(name, c.email_of(who), start, 30))
    return f


def t_cal_071(c, e):
    fri = _next_weekday(TODAY, 4)
    for r in c.events_on(fri):
        if c.ev_start(r).time() < datetime(2000, 1, 1, 12, 0).time():
            _delete_event(e, r)


def t_cal_078(c, e):
    tue = _next_weekday(TODAY, 1)
    for r in c.events_on(tue):
        if c.ev_start(r).time() > datetime(2000, 1, 1, 15, 0).time():
            _delete_event(e, r)


def t_cal_093(c, e):
    for r in c.events.values():
        if _s(r["event_name"]).lower() == "health & wellness expo" and c.ev_start(r) >= NOW:
            _delete_event(e, r)


# ---- CRM


def _crm_set(name, field, value):
    def f(c, e):
        rs = c.customer_by_name(name)
        for r in rs[:1]:
            e.do_update(T_CRM, r["customer_id"], field, value)
    return f


def t_crm_019(c, e):
    for r in c.customer_by_name("Jaden White")[:1]:
        e.do_delete(T_CRM, r["customer_id"])


def _crm_reassign(src, status, interest, dst):
    def f(c, e):
        for r in c.customers(assigned=src, status=status, interest=interest):
            e.do_update(T_CRM, r["customer_id"], "assigned_to_email", c.email_of(dst))
    return f


def t_crm_063(c, e):
    for r in c.customers(assigned="lena", status={"Qualified"}, interest="Hardware"):
        e.do_delete(T_CRM, r["customer_id"])


def _crm_stale(interest, weeks):
    def f(c, e):
        cutoff = TODAY - timedelta(weeks=weeks)
        for r in c.customers(status={"Proposal"}, interest=interest):
            lc = _s(r.get("last_contact_date"))
            if lc and _pd(lc) <= cutoff:
                e.do_update(T_CRM, r["customer_id"], "status", "Lost")
    return f


# ---- email


def _del_from(who, days):
    def f(c, e):
        for r in c.emails_from(who, since=NOW - timedelta(days=days), until=NOW + timedelta(days=1)):
            e.do_delete(T_EMAIL, r["email_id"])
    return f


def t_email_028(c, e):
    e.do_new(T_EMAIL, email_send_spec(
        c.email_of("dmitri"), "Update on Product Launch Analysis",
        "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. "
        "When are you free?\n\nThanks,\n\nSam"))


def _reply_latest_from(who, text, subject_contains=None):
    def f(c, e):
        rs = c.emails_from(who, subject_contains=subject_contains)
        if rs:
            e.do_new(T_EMAIL, email_reply_spec(rs[-1], text, c))
    return f


def t_email_049(c, e):
    # "last week" = the previous calendar week (Mon 2023-11-20 .. Sun 2023-11-26)
    rs = c.emails_from("nia", since=datetime(2023, 11, 20), until=datetime(2023, 11, 26, 23, 59, 59),
                       subject_contains="Update on introductory call")
    for r in rs:
        e.do_new(T_EMAIL, email_fwd_spec(r, c.email_of("carlos"), c))


def _fwd_latest_about(subject, recipients):
    def f(c, e):
        rs = c.emails_about(subject)
        if rs:
            for rc in recipients:
                e.do_new(T_EMAIL, email_fwd_spec(rs[-1], c.email_of(rc), c))
    return f


def _fwd_latest_from(who, recipients):
    def f(c, e):
        rs = c.emails_from(who)
        if rs:
            for rc in recipients:
                e.do_new(T_EMAIL, email_fwd_spec(rs[-1], c.email_of(rc), c))
    return f


def t_email_037(c, e):
    rs = c.emails_from("raj", subject_contains="Update on IT Systems Update Briefing")
    if rs:
        e.do_new(T_EMAIL, email_reply_spec(rs[-1], "Thanks for the update - I will get back to you tomorrow.", c))


# ---- multi domain


def t_md_020(c, e):
    rs = [r for r in c.emails_about("Update on Supply Chain Enhancement Workshop")
          if c.em_dt(r).date() == date(2023, 10, 19)]
    if rs:
        sender = _em(rs[-1]["sender/recipient"])
        e.do_new(T_CAL, ev_spec("Update on Supply Chain Enhancement Workshop", sender,
                                datetime(2023, 12, 11, 12, 0, 0), 90))


def t_md_044(c, e):
    got = c.emails_from("yuki", since=NOW - timedelta(days=2), until=NOW + timedelta(days=1))
    if not got:
        e.do_new(T_CAL, ev_spec("Catch up with yuki", c.email_of("yuki"), datetime(2023, 12, 1, 15, 30, 0), 30))


def _md_catchup_email(who):
    def f(c, e):
        lm = c.last_met(who)
        if lm is None or (NOW - lm) > timedelta(days=10):
            e.do_new(T_EMAIL, email_send_spec(
                c.email_of(who), "Catch up soon?",
                "We haven't caught up in a while - can you send some availability over next week?"))
    return f


def _overdue(c, who):
    a = c.email_of(who)
    return [r for r in c.tasks.values() if _em(r["assigned_to_email"]) == a
            and _s(r["list_name"]) != "Completed" and _pd(r["due_date"]) < TODAY]


def t_md_071(c, e):
    if _overdue(c, "kofi"):
        e.do_new(T_EMAIL, email_send_spec(c.email_of("kofi"), "Overdue tasks",
                                          "You have a few overdue tasks - can you update me on them?"))
    else:
        e.do_new(T_EMAIL, email_send_spec(c.email_of("kofi"), "Good work this sprint",
                                          "Nice work keeping on top of your tasks this sprint!"))


def _md_overdue_meeting(who):
    def f(c, e):
        if _overdue(c, who):
            start = c.first_free_from(TOMORROW, 30)
            if start is not None:
                e.do_new(T_CAL, ev_spec("Catch up on overdue tasks", c.email_of(who), start, 30))
    return f


# analytics conditions cannot be recomputed from the state (only a hash of the analytics table is
# stored); the outcome below is fixed from the task design / reference solutions.
def t_md_096(c, e):
    # average session duration < 41 at some point since Oct 17  -> True
    e.do_new(T_EMAIL, email_send_spec(
        "jinsoo.kim@atlas.com", "Update on average session duration",
        "I noticed average session duration was less than 41 - can you update me?"))


def t_md_109(c, e):
    # engaged users < 1 at some point since Sep 10 -> True
    start = c.first_free_from(TOMORROW, 30)
    if start is not None:
        e.do_new(T_CAL, ev_spec("Discuss engaged users", c.email_of("nadia"), start, 30))


def _md_task_top_frontend(name):
    def f(c, e):
        who = c.most_completed_frontend()
        if who:
            due = _ds(_next_weekday(TODAY, 4) + timedelta(days=7))
            e.do_new(T_TASK, task_spec(name, who, "Backlog", due, "Front end"))
    return f


def t_md_201(c, e):
    # total visits > 3 at some point since Sep 18 -> True branch
    due = _ds(_next_weekday(TODAY, 4) + timedelta(days=7))
    e.do_new(T_TASK, task_spec("Improve total visits", c.email_of("kofi"), "Backlog", due, "Front end"))
    start = c.first_free_from(TOMORROW, 30)
    if start is not None:
        e.do_new(T_CAL, ev_spec("Discuss total visits", c.email_of("kofi"), start, 30))


# ---- project management


def _pm_new(name, who, due):
    def f(c, e):
        e.do_new(T_TASK, task_spec(name, c.email_of(who), "Backlog", due, "Front end"))
    return f


def _pm_move(who, src, dst):
    def f(c, e):
        for r in c.tasks_of(who, lists={src}):
            e.do_update(T_TASK, r["task_id"], "list_name", dst)
    return f


def _pm_reassign_list(src_who, lst, dst_who):
    def f(c, e):
        for r in c.tasks_of(src_who, lists={lst}):
            e.do_update(T_TASK, r["task_id"], "assigned_to_email", c.email_of(dst_who))
    return f


def _pm_urgent(src_who, dst_who):
    def f(c, e):
        rs = c.tasks_of(src_who, lists={"Backlog", "In Progress", "In Review"})
        if rs:
            e.do_update(T_TASK, rs[0]["task_id"], "assigned_to_email", c.email_of(dst_who))
    return f


SPECS = {
    "calendar/001": t_cal_001,
    "calendar/016": t_cal_016,
    "calendar/021": t_cal_021,
    "calendar/030": _next_named("Year-End Performance Assessment"),
    "calendar/038": _next_named("Quarterly Sales Review"),
    "calendar/039": _next_named("team evaluation"),
    "calendar/060": _catchup(SOFIA, 3, ANY),
    "calendar/064": _catchup(AMIR, 4, "catch-up"),
    "calendar/069": _catchup(CARLOS, 7, "catch-up"),
    "calendar/071": t_cal_071,
    "calendar/078": t_cal_078,
    "calendar/093": t_cal_093,
    "customer_relationship_manager/004": _crm_set("Quinn Harris", "status", "Won"),
    "customer_relationship_manager/008": _crm_set("Jordan Jones", "status", "Won"),
    "customer_relationship_manager/009": _crm_set("Jamie Davis", "status", "Lead"),
    "customer_relationship_manager/019": t_crm_019,
    "customer_relationship_manager/039": None,  # set below (needs ctx for email)
    "customer_relationship_manager/042": _crm_reassign("nadia", {"Lead"}, "Training", "lena"),
    "customer_relationship_manager/047": _crm_reassign("lena", {"Lead"}, "Services", "sofia"),
    "customer_relationship_manager/052": _crm_reassign("nadia", {"Qualified", "Proposal"}, "Consulting", "raj"),
    "customer_relationship_manager/063": t_crm_063,
    "customer_relationship_manager/071": _crm_stale("Software", 6),
    "customer_relationship_manager/077": _crm_stale("Software", 6),
    "customer_relationship_manager/078": _crm_stale("Hardware", 5),
    "email/014": _del_from("nia", 4),
    "email/017": _del_from("nadia", 4),
    "email/028": t_email_028,
    "email/037": t_email_037,
    "email/049": t_email_049,
    "email/054": _fwd_latest_about("Task Update on Add animation to form submission button", ["raj"]),
    "email/056": _fwd_latest_about("Task Update on Design logo for blog", ["yuki"]),
    "email/068": _fwd_latest_from("akira", ["anaya"]),
    "email/069": _fwd_latest_from("olga", ["raj"]),
    "email/072": _fwd_latest_about("Update on IT Systems Update Briefing", ["dmitri", "yuki"]),
    "email/082": _reply_latest_from("chenwei", "Got it, thank you!"),
    "email/086": _reply_latest_from("amir", "Got it, thank you!"),
    "multi_domain/020": t_md_020,
    "multi_domain/044": t_md_044,
    "multi_domain/051": _md_catchup_email("fatima"),
    "multi_domain/056": _md_catchup_email("yuki"),
    "multi_domain/071": t_md_071,
    "multi_domain/084": _md_overdue_meeting("olga"),
    "multi_domain/089": _md_overdue_meeting("carlos"),
    "multi_domain/096": t_md_096,
    "multi_domain/109": t_md_109,
    "multi_domain/120": _md_task_top_frontend("Improve average session duration"),   # avg session > 19 since Nov 27: True
    "multi_domain/121": _md_task_top_frontend("Improve average session duration"),   # avg session > 41 since Oct 3: True
    "multi_domain/201": t_md_201,
    "project_management/012": _pm_new("Create wireframe for dashboard", "jinsoo", "2023-12-04"),
    "project_management/019": _pm_new("Fix bug in user authentication module", "yuki", "2023-12-06"),
    "project_management/033": _pm_move("fatima", "In Review", "Completed"),
    "project_management/034": _pm_move("luis", "In Review", "Completed"),
    "project_management/035": _pm_move("fatima", "In Review", "Completed"),
    "project_management/045": _pm_reassign_list("santiago", "In Progress", "leila"),
    "project_management/048": _pm_reassign_list("chenwei", "In Progress", "yuki"),
    "project_management/054": _pm_move("jinsoo", "In Progress", "Backlog"),
    "project_management/058": _pm_move("santiago", "In Progress", "Backlog"),
    "project_management/072": _pm_urgent("nia", "olga"),
    "project_management/073": _pm_urgent("anaya", "nia"),
    "project_management/078": _pm_urgent("fatima", "kofi"),
}


def t_crm_039(c, e):
    for r in c.customer_by_name("Jamie Martin")[:1]:
        e.do_update(T_CRM, r["customer_id"], "assigned_to_email", c.email_of("sofia"))


SPECS["customer_relationship_manager/039"] = t_crm_039


# ----------------------------------------------------------------------------------------------
# state comparison
# ----------------------------------------------------------------------------------------------


def _match_new(specs, recs, kind):
    """Perfect matching between expected specs and actual new records."""
    if len(specs) != len(recs):
        return False

    def ok(spec, rec):
        if kind == T_EMAIL:
            return bool(spec["pred"](rec))
        if not isinstance(rec, dict):
            return False
        for f, v in spec.items():
            got = rec.get(f)
            if v is ANY:
                if not _s(got):
                    return False
                continue
            if f in ("duration",):
                if _s(got) != _s(v):
                    return False
            elif f == "event_start":
                if not _DT_RE.match(_s(got)) or _s(got) != v:
                    return False
            elif f == "due_date":
                if not _D_RE.match(_s(got)) or _s(got) != v:
                    return False
            else:
                if _normf(f, got) != _normf(f, v):
                    return False
        return True

    n = len(specs)
    used = [False] * len(recs)

    def bt(i):
        if i == n:
            return True
        for j in range(len(recs)):
            if not used[j] and ok(specs[i], recs[j]):
                used[j] = True
                if bt(i + 1):
                    return True
                used[j] = False
        return False

    return bt(0)


def _check_table(table, pre_t, post_t, exp):
    pre_seed, post_seed = pre_t["seed"], post_t["seed"]
    if not isinstance(post_seed, dict) or not isinstance(post_t.get("new"), list):
        return False
    if pre_t.get("columns") != post_t.get("columns"):
        return False
    dels = exp.delete[table]
    ups = exp.update[table]
    for rid in dels:
        if rid not in pre_seed:
            return False
    for rid in ups:
        if rid not in pre_seed or rid in dels:
            return False
    expected_ids = set(pre_seed) - dels
    if set(post_seed) != expected_ids:
        return False
    for rid in expected_ids:
        a, b = pre_seed[rid], post_seed[rid]
        if rid in ups:
            if set(a) != set(b):
                return False
            for f in a:
                if f in ups[rid]:
                    if _normf(f, b[f]) != _normf(f, ups[rid][f]):
                        return False
                elif a[f] != b[f]:
                    return False
        elif a != b:
            return False
    return _match_new(exp.new[table], post_t["new"], table)


# ----------------------------------------------------------------------------------------------
# trace analysis
# ----------------------------------------------------------------------------------------------

MUT = {
    "calendar.create_event": (T_CAL, "create"),
    "calendar.delete_event": (T_CAL, "delete"),
    "calendar.update_event": (T_CAL, "update"),
    "customer_relationship_manager.add_customer": (T_CRM, "create"),
    "customer_relationship_manager.delete_customer": (T_CRM, "delete"),
    "customer_relationship_manager.update_customer": (T_CRM, "update"),
    "email.send_email": (T_EMAIL, "create"),
    "email.forward_email": (T_EMAIL, "create"),
    "email.reply_email": (T_EMAIL, "create"),
    "email.delete_email": (T_EMAIL, "delete"),
    "project_management.create_task": (T_TASK, "create"),
    "project_management.delete_task": (T_TASK, "delete"),
    "project_management.update_task": (T_TASK, "update"),
    "analytics.create_plot": ("plots", "plot"),
}


def _create_sig(table, args):
    if table == T_CAL:
        return (_text(args.get("event_name")), _em(args.get("participant_email")),
                _s(args.get("event_start")), _s(args.get("duration")))
    if table == T_TASK:
        return (_text(args.get("task_name")), _em(args.get("assigned_to_email")), _s(args.get("list_name")),
                _s(args.get("due_date")), _s(args.get("board")))
    return None


def _rec_sig(table, rec):
    if table == T_CAL:
        return (_text(rec.get("event_name")), _em(rec.get("participant_email")),
                _s(rec.get("event_start")), _s(rec.get("duration")))
    if table == T_TASK:
        return (_text(rec.get("task_name")), _em(rec.get("assigned_to_email")), _s(rec.get("list_name")),
                _s(rec.get("due_date")), _s(rec.get("board")))
    return None


def _check_trace(ctx, pre, post, trace, exp):
    if not isinstance(trace, list):
        return False
    calls = []
    for t in trace:
        if not isinstance(t, dict):
            continue
        if t.get("ok") is not True:
            continue
        tool = t.get("tool")
        if tool not in MUT:
            continue
        args = t.get("args")
        if not isinstance(args, dict):
            args = {}
        calls.append((tool, args, t.get("result")))

    creates = {T_CAL: [], T_TASK: [], T_CRM: [], T_EMAIL: []}
    deletes = {t: set() for t in TABLES}
    updates = {t: {} for t in TABLES}      # table -> (id, field) -> last normalized value
    sim = {}                               # (table, id, field) -> current normalized value (for no-op detection)
    pre_seed = {T_EMAIL: ctx.emails, T_CAL: ctx.events, T_TASK: ctx.tasks, T_CRM: ctx.crm}
    idarg = {T_CAL: "event_id", T_CRM: "customer_id", T_EMAIL: "email_id", T_TASK: "task_id"}

    created_by_id = {}                     # (table, id returned by the create call) -> index in creates[table]

    for tool, args, result in calls:
        table, kind = MUT[tool]
        if kind == "plot":
            return False
        if kind == "create":
            creates[table].append((tool, dict(args)))
            if table != T_EMAIL and isinstance(result, str):
                created_by_id[(table, _id(result))] = len(creates[table]) - 1
            continue
        rid = _id(args.get(idarg[table]))
        if kind == "update" and (table, rid) in created_by_id and rid not in pre_seed[table]:
            # fixing up a record created earlier in this episode: keep the create-signature in sync
            idx = created_by_id[(table, rid)]
            creates[table][idx][1][_s(args.get("field"))] = args.get("new_value")
            continue
        if kind == "delete":
            if rid not in exp.delete[table]:
                return False
            deletes[table].add(rid)
        elif kind == "update":
            field = _s(args.get("field"))
            val = _normf(field, args.get("new_value"))
            if rid in exp.update[table]:
                pass
            elif rid not in pre_seed[table]:
                pass  # a record created during this episode (not part of the pre state)
            else:
                key = (table, rid, field)
                if key in sim:
                    cur = sim[key]
                else:
                    rec = pre_seed[table][rid]
                    cur = _normf(field, rec.get(field)) if field in rec else None
                if cur is None or cur != val:
                    return False  # effective change outside the expected scope
            sim[(table, rid, field)] = val
            updates[table][(rid, field)] = val

    # every expected deletion / update has a successful call
    for table in TABLES:
        if deletes[table] != exp.delete[table]:
            return False
        for rid, fv in exp.update[table].items():
            for f, v in fv.items():
                if updates[table].get((rid, f)) != _normf(f, v):
                    return False

    # creations: exactly the expected number, and consistent with the stored records
    for table in (T_CAL, T_TASK):
        specs = exp.new[table]
        if len(creates[table]) != len(specs):
            return False
        a = sorted(_create_sig(table, args) for _, args in creates[table])
        b = sorted(_rec_sig(table, r) for r in post[table]["new"])
        # records created by the episode live in `new`, or (after id re-use) in `seed`; the state
        # check already guarantees `new` matches the spec, so compare the trace to it.
        if a != b:
            return False
    if creates[T_CRM]:
        return False
    # emails: exactly the expected number of outbound messages, to the expected recipients
    outs = creates[T_EMAIL]
    if len(outs) != len(exp.new[T_EMAIL]):
        return False
    call_rcpts = []
    for tool, args in outs:
        if tool == "email.reply_email":
            orig = ctx.emails.get(_id(args.get("email_id")))
            if orig is None:
                return False
            call_rcpts.append(_em(orig["sender/recipient"]))
        else:
            call_rcpts.append(_em(args.get("recipient")))
    rec_rcpts = [_em(r.get("sender/recipient")) for r in post[T_EMAIL]["new"]]
    if sorted(call_rcpts) != sorted(rec_rcpts):
        return False
    # forwards / replies must refer to the expected source emails
    exp_src = sorted((s.get("kind"), s.get("orig")) for s in exp.new[T_EMAIL] if s.get("kind") in ("forward", "reply"))
    got_src = sorted(("forward" if tool == "email.forward_email" else "reply", _id(args.get("email_id")))
                     for tool, args in outs if tool in ("email.forward_email", "email.reply_email"))
    if got_src:
        # calls made with forward/reply must be a sub-multiset of the expected forwards/replies
        pool = list(exp_src)
        for g in got_src:
            if g in pool:
                pool.remove(g)
            else:
                return False
    return True


# ----------------------------------------------------------------------------------------------
# entry point
# ----------------------------------------------------------------------------------------------


def _verify(task_id, pre, post, trace, answer):
    if task_id not in SPECS:
        return False
    if not isinstance(pre, dict) or not isinstance(post, dict):
        return False
    ctx = Ctx(pre)
    exp = Exp()
    SPECS[task_id](ctx, exp)

    for table in TABLES:
        if not _check_table(table, pre[table], post[table], exp):
            return False
    # everything else must be untouched (plots, analytics data, directory)
    for k in set(pre) | set(post):
        if k in TABLES:
            continue
        if pre.get(k) != post.get(k):
            return False
    return _check_trace(ctx, pre, post, trace, exp)


def verify(task_id, pre, post, trace, answer):
    """Return "PASS" or "FAIL"."""
    try:
        return "PASS" if _verify(task_id, pre, post, trace, answer) else "FAIL"
    except Exception:
        return "FAIL"
