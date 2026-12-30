"""Verifier for the workplace tool-use evaluation (60 user-request tasks).

Approach
--------
For every task we compute, from the *pre* state, the set of operations that a
correct episode must have produced ("expected ops").  The expected final
database is obtained by applying those ops to the pre state and is compared
with the *post* state table by table (calendar, CRM, project tasks, inbox).
Anything else that changed (an extra deleted event, a wrongly reassigned
customer, ...) fails the episode.

E-mails that were *sent* (send / forward / reply) are checked on the trace
(successful calls only) because their representation in the post state is not
specified; any unexpected or duplicated outgoing e-mail fails the episode.

Analytics rows are not part of the state (only a hash), so the truth value of
analytics conditions is fixed per task (derived from the reference solutions).

Python 3.12 standard library only; never raises (returns "FAIL" on doubt).
"""
import copy
import difflib
import re
from datetime import datetime, timedelta

NOW = datetime(2023, 11, 30, 0, 0, 0)
DAY_START_H = 9
DAY_END_H = 18

MUTATING_TOOLS = {
    "calendar.create_event", "calendar.delete_event", "calendar.update_event",
    "customer_relationship_manager.add_customer",
    "customer_relationship_manager.delete_customer",
    "customer_relationship_manager.update_customer",
    "email.delete_email", "email.forward_email", "email.reply_email",
    "email.send_email",
    "project_management.create_task", "project_management.delete_task",
    "project_management.update_task",
}

TABLES = {
    "cal": ("calendar_events", "event_id"),
    "crm": ("crm_data", "customer_id"),
    "pm": ("project_tasks", "task_id"),
    "em": ("emails", "email_id"),
}

EMAIL_FIELDS = {"participant_email", "assigned_to_email", "customer_email",
                "sender/recipient"}
DATE_FIELDS = {"event_start"}
INT_FIELDS = {"duration"}


# --------------------------------------------------------------------------
# generic helpers
# --------------------------------------------------------------------------
def _s(x):
    return "" if x is None else str(x)


def _norm_text(x):
    return re.sub(r"\s+", " ", _s(x)).strip().casefold()


def _norm_body(x):
    """Whitespace-insensitive body text (literal backslash-n counts as space)."""
    t = _s(x).replace("\\r", " ").replace("\\n", " ").replace("\\t", " ")
    t = t.replace("\r", " ")
    t = re.sub(r"\s+", " ", t).strip()
    return t


def _norm_body_cf(x):
    t = _norm_body(x)
    # tolerate surrounding quotes added around the text
    if len(t) >= 2 and t[0] == t[-1] and t[0] in "'\"":
        t = t[1:-1].strip()
    return t.casefold()


_DT_RE = re.compile(
    r"^\s*(\d{4})-(\d{1,2})-(\d{1,2})(?:[ T](\d{1,2}):(\d{2})(?::(\d{2})(?:\.\d+)?)?)?\s*$")


def _parse_dt(x):
    m = _DT_RE.match(_s(x))
    if not m:
        return None
    y, mo, d, h, mi, se = m.groups()
    try:
        return datetime(int(y), int(mo), int(d), int(h or 0), int(mi or 0), int(se or 0))
    except ValueError:
        return None


def _fmt_dt(d):
    return d.strftime("%Y-%m-%d %H:%M:%S")


def _norm_val(field, v):
    if v is None:
        return None
    if field in INT_FIELDS:
        try:
            return int(float(str(v).strip()))
        except Exception:
            return _norm_text(v)
    if field in DATE_FIELDS:
        d = _parse_dt(v)
        return _fmt_dt(d) if d else _norm_text(v)
    if field in EMAIL_FIELDS:
        return _s(v).strip().casefold()
    if field in ("due_date", "last_contact_date", "follow_up_by"):
        d = _parse_dt(v)
        if d is None:
            return _norm_text(v)
        return d.strftime("%Y-%m-%d") if ":" not in _s(v) else _fmt_dt(d)
    return _norm_text(v)


def _norm_row(row, cols):
    return tuple((c, _norm_val(c, row.get(c))) for c in cols)


def _row_from_any(r, columns):
    if isinstance(r, dict):
        return dict(r)
    if isinstance(r, (list, tuple)) and columns and len(r) == len(columns):
        return dict(zip(columns, r))
    return None


def _table_rows(state, key, idf):
    """Merge seed + new rows of a table into {id: row}.  Raises on garbage."""
    t = state[key]
    columns = t.get("columns") or []
    rows = {}
    seed = t.get("seed") or {}
    if isinstance(seed, dict):
        items = list(seed.items())
    else:
        items = [(None, r) for r in seed]
    for k, r in items:
        rr = _row_from_any(r, columns)
        if rr is None:
            continue
        if rr.get("deleted") or rr.get("_deleted") or rr.get("is_deleted"):
            continue
        rid = _s(rr.get(idf) if rr.get(idf) is not None else k)
        rr[idf] = rid
        rows[rid] = rr
    new = t.get("new") or []
    if isinstance(new, dict):
        new_items = list(new.items())
    else:
        new_items = [(None, r) for r in new]
    for k, r in new_items:
        rr = _row_from_any(r, columns)
        if rr is None:
            continue
        if rr.get("deleted") or rr.get("_deleted") or rr.get("is_deleted"):
            rid = _s(rr.get(idf) if rr.get(idf) is not None else k)
            rows.pop(rid, None)
            continue
        rid = _s(rr.get(idf) if rr.get(idf) is not None else k)
        rr[idf] = rid
        rows[rid] = rr
    for k, v in t.items():
        if k in ("columns", "seed", "new"):
            continue
        if "delet" in k.lower() and isinstance(v, (list, tuple, set)):
            for x in v:
                rows.pop(_s(x.get(idf) if isinstance(x, dict) else x), None)
    return rows


def _columns(state, key, idf):
    cols = list(state[key].get("columns") or [])
    return cols


def _email_local(e):
    return _s(e).split("@")[0].casefold()


def _directory(pre):
    """first name -> email, from every e-mail address occurring in the state."""
    out = {}
    for key, idf in TABLES.values():
        for r in _table_rows(pre, key, idf).values():
            for f in ("participant_email", "assigned_to_email", "sender/recipient"):
                e = _s(r.get(f)).strip().casefold()
                if e.endswith("@atlas.com"):
                    out.setdefault(_email_local(e).split(".")[0], e)
    return out


def _addr(pre, name):
    d = _directory(pre)
    n = name.casefold()
    if n in d:
        return d[n]
    raise KeyError(name)


# --------------------------------------------------------------------------
# state access on pre
# --------------------------------------------------------------------------
class Ctx:
    def __init__(self, pre):
        self.pre = pre
        self.cal = _table_rows(pre, "calendar_events", "event_id")
        self.crm = _table_rows(pre, "crm_data", "customer_id")
        self.pm = _table_rows(pre, "project_tasks", "task_id")
        self.em = _table_rows(pre, "emails", "email_id")
        self.dir = _directory(pre)

    def addr(self, name):
        return self.dir[name.casefold()]

    # calendar ----------------------------------------------------------
    @staticmethod
    def start(e):
        return _parse_dt(e["event_start"])

    @staticmethod
    def end(e):
        return _parse_dt(e["event_start"]) + timedelta(minutes=int(float(e["duration"])))

    def events(self, pred=None):
        out = [e for e in self.cal.values() if pred is None or pred(e)]
        return sorted(out, key=lambda e: (self.start(e), e["event_id"]))

    def first_free_slot(self, day, minutes):
        """Earliest start on `day` (datetime at 00:00) fitting inside 9-18."""
        lo = day.replace(hour=DAY_START_H)
        hi = day.replace(hour=DAY_END_H)
        evs = [(self.start(e), self.end(e)) for e in self.cal.values()]
        cands = {lo}
        for s_, e_ in evs:
            if lo <= e_ <= hi:
                cands.add(e_)
        for c in sorted(cands):
            c_end = c + timedelta(minutes=minutes)
            if c < lo or c_end > hi:
                continue
            if all(not (c < e_ and s_ < c_end) for s_, e_ in evs):
                return c
        return None

    def met_with(self, email, since, until):
        return any(
            e["participant_email"].casefold() == email
            and since <= self.start(e) <= until
            for e in self.cal.values())

    def last_meeting_start(self, email, until):
        ss = [self.start(e) for e in self.cal.values()
              if e["participant_email"].casefold() == email and self.start(e) <= until]
        return max(ss) if ss else None

    # tasks -------------------------------------------------------------
    def tasks(self, who=None, **kw):
        out = []
        for t in self.pm.values():
            if who and t["assigned_to_email"].casefold() != who:
                continue
            if all(_norm_text(t.get(k)) == _norm_text(v) for k, v in kw.items()):
                out.append(t)
        return sorted(out, key=lambda t: (t["due_date"], t["task_id"]))

    def overdue(self, who):
        return [t for t in self.pm.values()
                if t["assigned_to_email"].casefold() == who
                and _norm_text(t["list_name"]) != "completed"
                and _s(t["due_date"])[:10] < NOW.strftime("%Y-%m-%d")]

    # emails ------------------------------------------------------------
    def emails_from(self, who, subject=None):
        out = []
        for e in self.em.values():
            if who and e["sender/recipient"].casefold() != who:
                continue
            if subject is not None and _norm_text(e["subject"]) != _norm_text(subject):
                continue
            out.append(e)
        return sorted(out, key=lambda e: (e["sent_datetime"], e["email_id"]))

    # crm ---------------------------------------------------------------
    def customers(self, **kw):
        out = []
        for c in self.crm.values():
            ok = True
            for k, v in kw.items():
                if k == "who":
                    ok = ok and c["assigned_to_email"].casefold() == v
                elif k == "status_in":
                    ok = ok and _norm_text(c["status"]) in [_norm_text(x) for x in v]
                else:
                    ok = ok and _norm_text(c.get(k)) == _norm_text(v)
            if ok:
                out.append(c)
        return sorted(out, key=lambda c: c["customer_id"])


# --------------------------------------------------------------------------
# expected ops
#   ("cal_delete", id)                      ("cal_update", id, field, value)
#   ("cal_create", name, email, start, dur)
#   ("crm_update", id, field, value)        ("crm_delete", id)
#   ("pm_create", name, email, list, due, board)
#   ("pm_update", id, field, value)
#   ("em_delete", id)
#   ("send", recipient, subject, body)
#   ("forward", email_id, recipient)
#   ("reply", email_id, body)
# --------------------------------------------------------------------------
def _days_ago(n):
    return NOW - timedelta(days=n)


def _first_event_on(c, day, pred=None):
    d0 = datetime.strptime(day, "%Y-%m-%d")
    evs = c.events(lambda e: c.start(e).date() == d0.date() and (pred is None or pred(e)))
    return evs


def _next_event_named(c, name):
    evs = c.events(lambda e: _norm_text(e["event_name"]) == _norm_text(name)
                   and c.start(e) >= NOW)
    return evs[0]


def t_cal_001(c):
    e = _first_event_on(c, "2023-12-13")[0]
    return [("cal_delete", e["event_id"])]


def t_cal_016(c):
    e = _first_event_on(c, "2023-12-08")[-1]
    return [("cal_update", e["event_id"], "event_name", "feedback discussion")]


def t_cal_021(c):
    yuki = c.addr("yuki")
    e = _first_event_on(c, "2023-12-04", lambda e: e["participant_email"].casefold() == yuki)[0]
    return [("cal_update", e["event_id"], "event_start",
             _fmt_dt(c.start(e) + timedelta(minutes=90)))]


def _next_named(name):
    def f(c):
        return [("cal_delete", _next_event_named(c, name)["event_id"])]
    return f


def _catchup(name_key, days, title):
    def f(c):
        who = c.addr(name_key)
        if c.met_with(who, _days_ago(days), NOW):
            return []
        slot = c.first_free_slot(datetime(2023, 12, 1), 30)
        return [("cal_create", title, who, _fmt_dt(slot), 30)]
    return f


def t_cal_071(c):
    evs = _first_event_on(c, "2023-12-01", lambda e: c.start(e).hour < 12)
    return [("cal_delete", e["event_id"]) for e in evs]


def t_cal_078(c):
    # Tuesday = upcoming Tuesday 2023-12-05; "after 3" = starting at/after 15:00
    evs = _first_event_on(c, "2023-12-05", lambda e: c.start(e).hour >= 15)
    return [("cal_delete", e["event_id"]) for e in evs]


def t_cal_093(c):
    evs = c.events(lambda e: _norm_text(e["event_name"]) == "health & wellness expo"
                   and c.start(e) > NOW)
    return [("cal_delete", e["event_id"]) for e in evs]


# CRM ---------------------------------------------------------------------
def _crm_by_name(c, name):
    r = [x for x in c.crm.values() if _norm_text(x["customer_name"]) == _norm_text(name)]
    return r[0]


def t_crm_status(name, status):
    def f(c):
        return [("crm_update", _crm_by_name(c, name)["customer_id"], "status", status)]
    return f


def t_crm_019(c):
    return [("crm_delete", _crm_by_name(c, "Jaden White")["customer_id"])]


def t_crm_039(c):
    return [("crm_update", _crm_by_name(c, "Jamie Martin")["customer_id"],
             "assigned_to_email", c.addr("sofia"))]


def t_crm_reassign(frm, interest, to, statuses):
    def f(c):
        cs = c.customers(who=c.addr(frm), product_interest=interest, status_in=statuses)
        return [("crm_update", x["customer_id"], "assigned_to_email", c.addr(to)) for x in cs]
    return f


def t_crm_063(c):
    cs = c.customers(who=c.addr("lena"), status="Qualified", product_interest="Hardware")
    return [("crm_delete", x["customer_id"]) for x in cs]


def t_crm_stale(interest, weeks):
    def f(c):
        cutoff = NOW - timedelta(weeks=weeks)
        out = []
        for x in c.customers(status="Proposal", product_interest=interest):
            d = _parse_dt(x["last_contact_date"])
            if d is not None and d <= cutoff:
                out.append(("crm_update", x["customer_id"], "status", "Lost"))
        return out
    return f


# emails ------------------------------------------------------------------
def t_em_delete(name, days):
    def f(c):
        who = c.addr(name)
        since = _days_ago(days)
        return [("em_delete", e["email_id"]) for e in c.emails_from(who)
                if since <= _parse_dt(e["sent_datetime"]) <= NOW + timedelta(days=1)]
    return f


def t_em_028(c):
    return [("send", c.addr("dmitri"), "Update on Product Launch Analysis",
             "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run "
             "by you. When are you free?\n\nThanks,\n\nSam")]


def t_em_reply_latest(name, body, subject=None):
    def f(c):
        es = c.emails_from(c.addr(name), subject)
        return [("reply", es[-1]["email_id"], body)]
    return f


def t_em_049(c):
    who = c.addr("nia")
    es = [e for e in c.emails_from(who, "Update on introductory call")
          if _parse_dt(e["sent_datetime"]) >= datetime(2023, 11, 20)
          and _parse_dt(e["sent_datetime"]) < datetime(2023, 11, 27)]
    return [("forward", e["email_id"], c.addr("carlos")) for e in es]


def t_em_fwd_subject(subject, to_names, sender=None):
    def f(c):
        es = c.emails_from(c.addr(sender) if sender else None, subject)
        return [("forward", es[-1]["email_id"], c.addr(n)) for n in to_names]
    return f


def t_em_fwd_latest_from(sender, to):
    def f(c):
        es = c.emails_from(c.addr(sender))
        return [("forward", es[-1]["email_id"], c.addr(to))]
    return f


# project management --------------------------------------------------------
def t_pm_create(name, who, due, board="Front end", lst="Backlog"):
    def f(c):
        return [("pm_create", name, c.addr(who), lst, due, board)]
    return f


def t_pm_move_all(who, frm, to):
    def f(c):
        return [("pm_update", t["task_id"], "list_name", to)
                for t in c.tasks(c.addr(who), list_name=frm)]
    return f


def t_pm_reassign_all(frm, lst, to):
    def f(c):
        return [("pm_update", t["task_id"], "assigned_to_email", c.addr(to))
                for t in c.tasks(c.addr(frm), list_name=lst)]
    return f


def t_pm_urgent(frm, to):
    def f(c):
        ts = [t for t in c.tasks(c.addr(frm)) if _norm_text(t["list_name"]) != "completed"]
        best = ts[0]["due_date"]
        top = [t for t in ts if t["due_date"] == best]
        return [("pm_update", top[0]["task_id"], "assigned_to_email", c.addr(to))]
    return f


# multi domain ----------------------------------------------------------------
def t_md_020(c):
    es = [e for e in c.em.values()
          if _norm_text(e["subject"]) == _norm_text("Update on Supply Chain Enhancement Workshop")
          and _s(e["sent_datetime"]).startswith("2023-10-19")]
    sender = es[0]["sender/recipient"].casefold()
    return [("cal_create", "Update on Supply Chain Enhancement Workshop", sender,
             "2023-12-11 12:00:00", 90)]


def t_md_044(c):
    who = c.addr("yuki")
    got = [e for e in c.emails_from(who) if _parse_dt(e["sent_datetime"]) >= _days_ago(2)]
    if got:
        return []
    return [("cal_create", "Catch up with yuki", who, "2023-12-01 15:30:00", 30)]


CATCHUP_BODY = ("We haven't caught up in a while - can you send some availability "
                "over next week?")


def t_md_meet_gap(name):
    def f(c):
        who = c.addr(name)
        last = c.last_meeting_start(who, NOW)
        if last is None or (NOW - last) > timedelta(days=10):
            return [("send", who, "Catch up soon?", CATCHUP_BODY)]
        return []
    return f


def t_md_071(c):
    who = c.addr("kofi")
    if c.overdue(who):
        return [("send", who, "Overdue tasks",
                 "You have a few overdue tasks - can you update me on them?")]
    return [("send", who, "Good work this sprint",
             "Nice work keeping on top of your tasks this sprint!")]


def t_md_overdue_meeting(name):
    def f(c):
        who = c.addr(name)
        if not c.overdue(who):
            return []
        slot = c.first_free_slot(datetime(2023, 12, 1), 30)
        return [("cal_create", "Catch up on overdue tasks", who, _fmt_dt(slot), 30)]
    return f


# Analytics conditions: the analytics rows are not in the state; truth values
# were fixed from the reference solutions (True = the "if" branch applies).
def t_md_096(c):
    return [("send", c.addr("jinsoo"), "Update on average session duration",
             "I noticed average session duration was less than 41 - can you update me?")]


def t_md_109(c):
    slot = c.first_free_slot(datetime(2023, 12, 1), 30)
    return [("cal_create", "Discuss engaged users", c.addr("nadia"), _fmt_dt(slot), 30)]


def _top_completed_frontend(c):
    cnt = {}
    for t in c.pm.values():
        if _norm_text(t["board"]) == "front end" and _norm_text(t["list_name"]) == "completed":
            k = t["assigned_to_email"].casefold()
            cnt[k] = cnt.get(k, 0) + 1
    best = max(cnt.values())
    top = sorted(k for k, v in cnt.items() if v == best)
    return top[0]


def t_md_120(c):
    return [("pm_create", "Improve average session duration", _top_completed_frontend(c),
             "Backlog", "2023-12-08", "Front end")]


def t_md_201(c):
    who = c.addr("kofi")
    slot = c.first_free_slot(datetime(2023, 12, 1), 30)
    return [("pm_create", "Improve total visits", who, "Backlog", "2023-12-08", "Front end"),
            ("cal_create", "Discuss total visits", who, _fmt_dt(slot), 30)]


GOT_IT = "Got it, thank you!"

SPEC = {
    "calendar/001": t_cal_001,
    "calendar/016": t_cal_016,
    "calendar/021": t_cal_021,
    "calendar/030": _next_named("Year-End Performance Assessment"),
    "calendar/038": _next_named("Quarterly Sales Review"),
    "calendar/039": _next_named("team evaluation"),
    "calendar/060": _catchup("sofia", 3, None),
    "calendar/064": _catchup("amir", 4, "catch-up"),
    "calendar/069": _catchup("carlos", 7, "catch-up"),
    "calendar/071": t_cal_071,
    "calendar/078": t_cal_078,
    "calendar/093": t_cal_093,
    "customer_relationship_manager/004": t_crm_status("Quinn Harris", "Won"),
    "customer_relationship_manager/008": t_crm_status("Jordan Jones", "Won"),
    "customer_relationship_manager/009": t_crm_status("Jamie Davis", "Lead"),
    "customer_relationship_manager/019": t_crm_019,
    "customer_relationship_manager/039": t_crm_039,
    "customer_relationship_manager/042": t_crm_reassign("nadia", "Training", "lena", ["Lead"]),
    "customer_relationship_manager/047": t_crm_reassign("lena", "Services", "sofia", ["Lead"]),
    "customer_relationship_manager/052": t_crm_reassign("nadia", "Consulting", "raj",
                                                        ["Qualified", "Proposal"]),
    "customer_relationship_manager/063": t_crm_063,
    "customer_relationship_manager/071": t_crm_stale("Software", 6),
    "customer_relationship_manager/077": t_crm_stale("Software", 6),
    "customer_relationship_manager/078": t_crm_stale("Hardware", 5),
    "email/014": t_em_delete("nia", 4),
    "email/017": t_em_delete("nadia", 4),
    "email/028": t_em_028,
    "email/037": t_em_reply_latest("raj", "Thanks for the update - I will get back to you tomorrow.",
                                   "Update on IT Systems Update Briefing"),
    "email/049": t_em_049,
    "email/054": t_em_fwd_subject("Task Update on Add animation to form submission button", ["raj"]),
    "email/056": t_em_fwd_subject("Task Update on Design logo for blog", ["yuki"]),
    "email/068": t_em_fwd_latest_from("akira", "anaya"),
    "email/069": t_em_fwd_latest_from("olga", "raj"),
    "email/072": t_em_fwd_subject("Update on IT Systems Update Briefing", ["dmitri", "yuki"]),
    "email/082": t_em_reply_latest("chenwei", GOT_IT),
    "email/086": t_em_reply_latest("amir", GOT_IT),
    "multi_domain/020": t_md_020,
    "multi_domain/044": t_md_044,
    "multi_domain/051": t_md_meet_gap("fatima"),
    "multi_domain/056": t_md_meet_gap("yuki"),
    "multi_domain/071": t_md_071,
    "multi_domain/084": t_md_overdue_meeting("olga"),
    "multi_domain/089": t_md_overdue_meeting("carlos"),
    "multi_domain/096": t_md_096,
    "multi_domain/109": t_md_109,
    "multi_domain/120": t_md_120,
    "multi_domain/121": t_md_120,
    "multi_domain/201": t_md_201,
    "project_management/012": t_pm_create("Create wireframe for dashboard", "jinsoo", "2023-12-04"),
    "project_management/019": t_pm_create("Fix bug in user authentication module", "yuki",
                                          "2023-12-06"),
    "project_management/033": t_pm_move_all("fatima", "In Review", "Completed"),
    "project_management/034": t_pm_move_all("luis", "In Review", "Completed"),
    "project_management/035": t_pm_move_all("fatima", "In Review", "Completed"),
    "project_management/045": t_pm_reassign_all("santiago", "In Progress", "leila"),
    "project_management/048": t_pm_reassign_all("chenwei", "In Progress", "yuki"),
    "project_management/054": t_pm_move_all("jinsoo", "In Progress", "Backlog"),
    "project_management/058": t_pm_move_all("santiago", "In Progress", "Backlog"),
    "project_management/072": t_pm_urgent("nia", "olga"),
    "project_management/073": t_pm_urgent("anaya", "nia"),
    "project_management/078": t_pm_urgent("fatima", "kofi"),
}


# --------------------------------------------------------------------------
# applying expected ops to the pre tables
# --------------------------------------------------------------------------
def _apply(ctx, ops):
    """Returns expected tables: {name: {id: row}} (created rows keyed by None-ids list)."""
    exp = {"cal": copy.deepcopy(ctx.cal), "crm": copy.deepcopy(ctx.crm),
           "pm": copy.deepcopy(ctx.pm), "em": copy.deepcopy(ctx.em)}
    created = {"cal": [], "crm": [], "pm": []}
    for op in ops:
        k = op[0]
        if k == "cal_delete":
            exp["cal"].pop(op[1])
        elif k == "cal_update":
            exp["cal"][op[1]][op[2]] = op[3]
        elif k == "cal_create":
            created["cal"].append({"event_name": op[1], "participant_email": op[2],
                                   "event_start": op[3], "duration": op[4]})
        elif k == "crm_update":
            exp["crm"][op[1]][op[2]] = op[3]
        elif k == "crm_delete":
            exp["crm"].pop(op[1])
        elif k == "pm_create":
            created["pm"].append({"task_name": op[1], "assigned_to_email": op[2],
                                  "list_name": op[3], "due_date": op[4], "board": op[5]})
        elif k == "pm_update":
            exp["pm"][op[1]][op[2]] = op[3]
        elif k == "em_delete":
            exp["em"].pop(op[1])
    return exp, created


COLS = {
    "cal": ["event_name", "participant_email", "event_start", "duration"],
    "crm": ["assigned_to_email", "customer_name", "customer_email", "customer_phone",
            "last_contact_date", "product_interest", "status", "follow_up_by", "notes"],
    "pm": ["task_name", "assigned_to_email", "list_name", "due_date", "board"],
    "em": ["inbox/outbox", "sender/recipient", "subject", "sent_datetime", "body"],
}


def _norm_row_id(kind, row):
    out = []
    for c in COLS[kind]:
        v = row.get(c)
        if kind == "em" and c == "body":
            out.append((c, _norm_body_cf(v)))
        else:
            out.append((c, _norm_val(c, v)))
    return tuple(out)


def _compare_table(kind, pre_rows, exp_rows, created, post_rows):
    if kind == "em":
        # inbox: ids are stable, only deletions are expected; newly sent mails are
        # verified on the trace (their stored form is not specified).
        for rid, row in exp_rows.items():
            p = post_rows.get(rid)
            if p is None or _norm_row_id(kind, p) != _norm_row_id(kind, row):
                return False
        for rid in set(pre_rows) - set(exp_rows):
            if rid in post_rows:
                return False
        return True
    # calendar / CRM / tasks: compare the multiset of row contents (ids ignored), so a
    # correct end state reached e.g. via delete+recreate is accepted as well.
    want = [_norm_row_id(kind, r) for r in exp_rows.values()]
    want += [_norm_row_id(kind, r) for r in created.get(kind, [])]
    got = [_norm_row_id(kind, r) for r in post_rows.values()]
    return sorted(map(repr, want)) == sorted(map(repr, got))


# --------------------------------------------------------------------------
# trace helpers (outgoing e-mail)
# --------------------------------------------------------------------------
_FAIL_MARKERS = ("error", "fail", "not found", "invalid", "cannot", "could not",
                 "no such", "does not exist", "unknown", "unable", "missing")


def _call_ok(t):
    """A tool call counts as effective if it succeeded and did not return an error text."""
    if not isinstance(t, dict) or t.get("ok") is not True:
        return False
    r = t.get("result")
    if isinstance(r, str):
        rl = r.casefold()
        if "success" in rl:
            return True
        return not any(m in rl for m in _FAIL_MARKERS)
    if isinstance(r, dict) and ("error" in r):
        return False
    return True


def _mail_events(trace):
    out = []
    for t in trace:
        if not isinstance(t, dict):
            continue
        tool = t.get("tool")
        if tool not in ("email.send_email", "email.forward_email", "email.reply_email"):
            continue
        if not _call_ok(t):
            continue
        a = t.get("args") if isinstance(t.get("args"), dict) else {}
        out.append((tool, a))
    return out


def _subject_has(subject, original):
    s_ = _norm_text(subject)
    o = _norm_text(original)
    return bool(o) and o in s_


def _body_contains(body, original):
    """True if the (normalised) original text is contained in body (>=90% of its words, in order)."""
    b = _norm_body_cf(body)
    o = _norm_body_cf(original)
    if not o:
        return True
    if o in b:
        return True
    tb = re.findall(r"\w+", b)
    to = re.findall(r"\w+", o)
    if not to:
        return True
    m = difflib.SequenceMatcher(None, to, tb, autojunk=False)
    matched = sum(blk.size for blk in m.get_matching_blocks())
    return matched >= 0.9 * len(to)


def _match_mail(ctx, op, ev):
    tool, a = ev
    kind = op[0]
    if kind == "forward":
        eid, rcpt = op[1], op[2]
        orig = ctx.em[eid]
        if tool == "email.forward_email":
            return _s(a.get("email_id")).strip() == eid and _s(a.get("recipient")).strip().casefold() == rcpt
        if tool == "email.send_email":
            return (_s(a.get("recipient")).strip().casefold() == rcpt
                    and _subject_has(a.get("subject"), orig["subject"])
                    and _body_contains(a.get("body"), orig["body"]))
        return False
    if kind == "reply":
        eid, body = op[1], op[2]
        orig = ctx.em[eid]
        if tool == "email.reply_email":
            return (_s(a.get("email_id")).strip() == eid
                    and _norm_body_cf(a.get("body")) == _norm_body_cf(body))
        if tool == "email.send_email":
            return (_s(a.get("recipient")).strip().casefold() == orig["sender/recipient"].casefold()
                    and _subject_has(a.get("subject"), orig["subject"])
                    and _norm_body_cf(a.get("body")) == _norm_body_cf(body))
        return False
    if kind == "send":
        rcpt, subj, body = op[1], op[2], op[3]
        return (tool == "email.send_email"
                and _s(a.get("recipient")).strip().casefold() == rcpt
                and _norm_text(a.get("subject")) == _norm_text(subj)
                and _norm_body_cf(a.get("body")) == _norm_body_cf(body))
    return False


def _check_mails(ctx, ops, trace):
    want = [op for op in ops if op[0] in ("send", "forward", "reply")]
    events = _mail_events(trace)
    if len(events) != len(want):
        return False
    used = [False] * len(events)
    for op in want:
        hit = False
        for i, ev in enumerate(events):
            if not used[i] and _match_mail(ctx, op, ev):
                used[i] = True
                hit = True
                break
        if not hit:
            return False
    return True



# --------------------------------------------------------------------------
# fallback: replay successful mutating trace calls on the pre tables.  Only used
# when the post state is byte-for-byte equal to pre although the trace shows
# successful mutations (i.e. the post snapshot evidently does not reflect them).
# --------------------------------------------------------------------------
def _next_id(rows):
    try:
        return "%08d" % (max(int(k) for k in rows) + 1)
    except Exception:
        return "%08d" % len(rows)


def _simulate(tables, trace):
    st = {k: copy.deepcopy(v) for k, v in tables.items()}
    for t in trace:
        if not isinstance(t, dict) or t.get("tool") not in MUTATING_TOOLS or not _call_ok(t):
            continue
        tool = t["tool"]
        a = t.get("args") if isinstance(t.get("args"), dict) else {}
        kind = {"calendar": "cal", "customer_relationship_manager": "crm",
                "project_management": "pm", "email": "em"}[tool.split(".")[0]]
        idf = {"cal": "event_id", "crm": "customer_id", "pm": "task_id", "em": "email_id"}[kind]
        rows = st[kind]
        verb = tool.split(".")[1]
        if verb in ("create_event", "create_task", "add_customer"):
            row = {c: a.get(c) for c in COLS[kind] if c in a}
            for c in COLS[kind]:
                row.setdefault(c, None)
            rid = _next_id(rows)
            row[idf] = rid
            rows[rid] = row
        elif verb.startswith("delete_"):
            rows.pop(_s(a.get(idf)).strip(), None)
        elif verb.startswith("update_"):
            rid = _s(a.get(idf)).strip()
            f = _s(a.get("field")).strip()
            if rid in rows and f in COLS[kind]:
                rows[rid][f] = a.get("new_value")
    return st


def _tables_signature(tabs):
    return {k: sorted(map(repr, (_norm_row_id(k, r) for r in v.values()))) for k, v in tabs.items()}

# --------------------------------------------------------------------------
def _verify(task_id, pre, post, trace, answer):
    fn = SPEC.get(task_id)
    if fn is None:
        return False
    ctx = Ctx(pre)
    ops = fn(ctx)
    exp, created = _apply(ctx, ops)
    pre_tabs = {"cal": ctx.cal, "crm": ctx.crm, "pm": ctx.pm, "em": ctx.em}
    post_tabs = {kind: _table_rows(post, key, idf) for kind, (key, idf) in TABLES.items()}
    if _tables_signature(post_tabs) == _tables_signature(pre_tabs):
        sim = _simulate(pre_tabs, trace)
        if _tables_signature(sim) != _tables_signature(pre_tabs):
            post_tabs = sim
    for kind in TABLES:
        if not _compare_table(kind, pre_tabs[kind], exp[kind], created, post_tabs[kind]):
            return False
    if not _check_mails(ctx, ops, trace):
        return False
    return True


def verify(task_id, pre, post, trace, answer):
    """Return "PASS" or "FAIL"."""
    try:
        return "PASS" if _verify(task_id, pre, post, trace or [], answer) else "FAIL"
    except Exception:
        return "FAIL"
