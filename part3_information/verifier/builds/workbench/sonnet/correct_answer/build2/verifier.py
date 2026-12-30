"""Verifier for the workplace tool-use evaluation (60 user-request tasks).

Approach
--------
For every task the expected end state is *computed from the pre-state* (no hard-coded record ids):
the task text is turned into a set of expected record-level changes (deletions, modifications,
creations, sent e-mails).  The actual change (pre -> post) is computed per database as a multiset
difference of normalised records (ids ignored, text case-insensitive, whitespace collapsed) and must
equal the expected change exactly: wrong targets, missing changes and unrequested side effects all FAIL.
See DECISIONS.md for every interpretation choice.

Python 3.12 standard library only; deterministic; never raises (any problem -> "FAIL").
"""
from __future__ import annotations

import html
import re
from collections import Counter
from datetime import date, datetime, time, timedelta

NOW = datetime(2023, 11, 30, 0, 0, 0)          # every task states this as the current date/time
TODAY = NOW.date()
TOMORROW = TODAY + timedelta(days=1)            # Friday 2023-12-01
NEXT_FRIDAY = date(2023, 12, 8)                 # "next Friday" (today is Thursday 2023-11-30)
MAX_EXTRA_BODY = 120                            # chars of greeting / sign-off tolerated around a quoted body

# Employees (company directory; the directory itself is not part of the state, only a hash).
_FALLBACK_DIR = {
    "akira": "akira.sato@atlas.com", "aisha": "aisha.chen@atlas.com", "amir": "amir.ali@atlas.com",
    "anaya": "anaya.patel@atlas.com", "carlos": "carlos.rodriguez@atlas.com",
    "chenwei": "chenwei.zhang@atlas.com", "dmitri": "dmitri.ivanov@atlas.com",
    "fatima": "fatima.khan@atlas.com", "jinsoo": "jinsoo.kim@atlas.com", "kofi": "kofi.mensah@atlas.com",
    "lena": "lena.schmidt@atlas.com", "leila": "leila.azizi@atlas.com", "luis": "luis.ortiz@atlas.com",
    "nadia": "nadia.moreau@atlas.com", "nia": "nia.johnson@atlas.com", "olga": "olga.petrova@atlas.com",
    "raj": "raj.patel@atlas.com", "santiago": "santiago.martinez@atlas.com",
    "sofia": "sofia.santos@atlas.com", "yuki": "yuki.tanaka@atlas.com",
}


# --------------------------------------------------------------------------------------
# normalisation helpers
# --------------------------------------------------------------------------------------
_PUNCT = {"–": "-", "—": "-", "‘": "'", "’": "'", "“": '"', "”": '"', " ": " "}


def _t(x) -> str:
    """Case-insensitive, whitespace-collapsed text (None / NaN -> empty)."""
    if x is None or (isinstance(x, float) and x != x):
        return ""
    s = html.unescape(str(x))
    for a, b in _PUNCT.items():
        s = s.replace(a, b)
    return " ".join(s.split()).casefold()


def _body(x) -> str:
    """Normalised e-mail body (literal backslash-n sequences used in the seed data count as whitespace)."""
    s = "" if x is None else str(x)
    s = s.replace("\\r\\n", " ").replace("\\n", " ")
    return _t(s)


def _addr(x) -> str:
    m = re.search(r"[A-Za-z0-9_.+\-]+@[A-Za-z0-9.\-]+", "" if x is None else str(x))
    return m.group(0).casefold() if m else _t(x)


def _safe_date(s):
    try:
        return _parse_dt(s).date()
    except Exception:
        return None


def _parse_dt(s) -> datetime:
    s = str(s).strip().replace("T", " ")
    for f in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(s, f)
        except ValueError:
            pass
    raise ValueError(s)


def _dtn(s) -> str:
    try:
        return _parse_dt(s).strftime("%Y-%m-%d %H:%M:%S")
    except Exception:
        return _t(s)


def _dn(s) -> str:
    try:
        return _parse_dt(s).strftime("%Y-%m-%d")
    except Exception:
        return _t(s)


def _int(x):
    try:
        return int(float(str(x).strip()))
    except Exception:
        return _t(x)


# --------------------------------------------------------------------------------------
# state access
# --------------------------------------------------------------------------------------
def _records(section) -> list:
    """All records of a table: seed (dict id->rec or list) plus new (list or dict)."""
    out = []
    if not isinstance(section, dict):
        raise ValueError("bad section")
    for key in ("seed", "new"):
        v = section.get(key)
        if isinstance(v, dict):
            out.extend(v.values())
        elif isinstance(v, list):
            out.extend(v)
    # (a record flagged as deleted, if the environment ever kept such tombstones, counts as removed)
    return [dict(r) for r in out if isinstance(r, dict) and not r.get("deleted") and not r.get("is_deleted")]


def _cal_norm(r):
    return (_t(r.get("event_name")), _addr(r.get("participant_email")), _dtn(r.get("event_start")),
            _int(r.get("duration")))


_CRM_F = ("customer_name", "assigned_to_email", "customer_email", "customer_phone", "last_contact_date",
          "product_interest", "status", "follow_up_by", "notes")


def _crm_norm(r):
    out = []
    for f in _CRM_F:
        v = r.get(f)
        if f in ("assigned_to_email",):
            out.append(_addr(v))
        elif f in ("last_contact_date", "follow_up_by"):
            out.append(_dn(v) if v not in (None, "") else "")
        else:
            out.append(_t(v))
    return tuple(out)


def _pm_norm(r):
    return (_t(r.get("task_name")), _addr(r.get("assigned_to_email")), _t(r.get("list_name")),
            _dn(r.get("due_date")), _t(r.get("board")))


def _em_norm(r):
    return (_addr(r.get("sender/recipient")), _t(r.get("subject")), str(r.get("sent_datetime", "")).strip(),
            _body(r.get("body")))


def _diff(pre_recs, post_recs, norm):
    """Multiset difference: (records only in pre, records only in post)."""
    cp = Counter(norm(r) for r in post_recs)
    removed = []
    for r in pre_recs:
        n = norm(r)
        if cp[n] > 0:
            cp[n] -= 1
        else:
            removed.append(r)
    cq = Counter(norm(r) for r in pre_recs)
    added = []
    for r in post_recs:
        n = norm(r)
        if cq[n] > 0:
            cq[n] -= 1
        else:
            added.append(r)
    return removed, added


def _match_specs(specs, actual, pred) -> bool:
    """Perfect matching between expected specs and actual items (pred(spec, item))."""
    if len(specs) != len(actual):
        return False
    used = [False] * len(actual)

    def rec(i):
        if i == len(specs):
            return True
        for j, a in enumerate(actual):
            if not used[j] and pred(specs[i], a):
                used[j] = True
                if rec(i + 1):
                    return True
                used[j] = False
        return False

    return rec(0)


def _tuple_pred(spec, act):
    return len(spec) == len(act) and all(s is None or s == a for s, a in zip(spec, act))


# --------------------------------------------------------------------------------------
# the "world" (pre-state) with query helpers
# --------------------------------------------------------------------------------------
class World:
    def __init__(self, pre):
        self.cal = _records(pre["calendar_events"])
        self.crm = _records(pre["crm_data"])
        self.em = _records(pre["emails"])
        self.pm = _records(pre["project_tasks"])
        for e in self.cal:
            e["_start"] = _parse_dt(e["event_start"])
            e["_dur"] = int(float(str(e["duration"])))
        for m in self.em:
            m["_dt"] = _parse_dt(m["sent_datetime"])
        self._dir = None

    # ---- directory -------------------------------------------------------------
    def email_of(self, first: str) -> str:
        first = first.casefold()
        if self._dir is None:
            d = {}
            srcs = ([e["participant_email"] for e in self.cal] + [c["assigned_to_email"] for c in self.crm]
                    + [t["assigned_to_email"] for t in self.pm] + [m["sender/recipient"] for m in self.em])
            for a in srcs:
                a = _addr(a)
                if "@" in a:
                    d.setdefault(a.split("@")[0].split(".")[0], set()).add(a)
            self._dir = d
        c = self._dir.get(first)
        if c and len(c) == 1:
            return next(iter(c))
        return _FALLBACK_DIR[first]

    # ---- calendar --------------------------------------------------------------
    def events_on(self, day: date, who: str | None = None):
        out = [e for e in self.cal if e["_start"].date() == day]
        if who:
            a = self.email_of(who)
            out = [e for e in out if _addr(e["participant_email"]) == a]
        return sorted(out, key=lambda e: e["_start"])

    def met_since(self, who: str, since: datetime) -> bool:
        a = self.email_of(who)
        return any(_addr(e["participant_email"]) == a and since <= e["_start"] <= NOW for e in self.cal)

    def last_met(self, who: str):
        a = self.email_of(who)
        past = [e["_start"] for e in self.cal if _addr(e["participant_email"]) == a and e["_start"] <= NOW]
        return max(past) if past else None

    def free_slot(self, day: date, dur: int) -> datetime:
        """Earliest start (>= 9:00, end <= 18:00) on `day` where a `dur`-minute meeting overlaps nothing."""
        evs = [(e["_start"], e["_start"] + timedelta(minutes=e["_dur"])) for e in self.cal
               if e["_start"].date() == day]
        d0 = datetime.combine(day, time(9, 0))
        d1 = datetime.combine(day, time(18, 0))
        cands = sorted({d0} | {en for _, en in evs if en > d0})
        for t in cands:
            end = t + timedelta(minutes=dur)
            if end > d1:
                continue
            if all(end <= s or t >= en for s, en in evs):
                return t
        raise ValueError("no free slot")

    # ---- crm -------------------------------------------------------------------
    def crm_named(self, name: str):
        return [c for c in self.crm if _t(c["customer_name"]) == _t(name)]

    # ---- e-mail ----------------------------------------------------------------
    def mails_from(self, who: str):
        a = self.email_of(who)
        return [m for m in self.em if _addr(m["sender/recipient"]) == a]

    def latest(self, mails):
        if not mails:
            raise ValueError("no mail")
        mx = max(m["_dt"] for m in mails)
        return [m for m in mails if m["_dt"] == mx]

    # ---- tasks -----------------------------------------------------------------
    def tasks_of(self, who: str):
        a = self.email_of(who)
        return [t for t in self.pm if _addr(t["assigned_to_email"]) == a]


# --------------------------------------------------------------------------------------
# scenario construction
# --------------------------------------------------------------------------------------
def _sc(**kw):
    base = dict(cal_rm=[], cal_mod=[], cal_add=[], crm_rm=[], crm_mod=[], pm_rm=[], pm_mod=[], pm_add=[],
                em_rm=[], em_send=[])
    base.update(kw)
    return base


def _cal_spec(name, who_email, start: datetime, dur):
    return (None if name is None else _t(name), _addr(who_email), start.strftime("%Y-%m-%d %H:%M:%S"), int(dur))


def _pm_spec(name, email, lst, due: date, board):
    return (_t(name), _addr(email), _t(lst), due.strftime("%Y-%m-%d"), _t(board))


def _send(to, subject, body):
    return {"to": _addr(to), "subject_eq": subject, "body_eq": body}


def _forward(w: World, rec, to):
    return {"to": _addr(to), "subject_has": rec["subject"], "body_has": rec["body"]}


def _reply(rec, body):
    return {"to": _addr(rec["sender/recipient"]), "subject_has": rec["subject"], "body_eq": body}


def _crm_set(c, **ch):
    return (c, ch)


# ---- calendar tasks -----------------------------------------------------------------
def t_cal_001(w):
    return [_sc(cal_rm=[w.events_on(date(2023, 12, 13))[0]])]


def t_cal_016(w):
    return [_sc(cal_mod=[(w.events_on(date(2023, 12, 8))[-1], {"event_name": "feedback discussion"})])]


def t_cal_021(w):
    e = w.events_on(date(2023, 12, 4), "yuki")[0]
    return [_sc(cal_mod=[(e, {"event_start": (e["_start"] + timedelta(minutes=90)).strftime("%Y-%m-%d %H:%M:%S")})])]


def _next_named(w, name):
    c = [e for e in w.cal if _t(e["event_name"]) == _t(name) and e["_start"] >= NOW]
    if not c:
        return _sc()
    mn = min(e["_start"] for e in c)
    return _sc(cal_rm=[e for e in c if e["_start"] == mn][:1])


def t_cal_030(w):
    return [_next_named(w, "Year-End Performance Assessment")]


def t_cal_038(w):
    return [_next_named(w, "Quarterly Sales Review")]


def t_cal_039(w):
    return [_next_named(w, "team evaluation")]


def _catch_up(w, who, days, name, dur=30):
    if w.met_since(who, NOW - timedelta(days=days)):
        return [_sc()]
    start = w.free_slot(TOMORROW, dur)
    return [_sc(cal_add=[_cal_spec(name, w.email_of(who), start, dur)])]


def t_cal_060(w):
    return _catch_up(w, "sofia", 3, None)       # no title requested -> wildcard


def t_cal_064(w):
    return _catch_up(w, "amir", 4, "catch-up")


def t_cal_069(w):
    return _catch_up(w, "carlos", 7, "catch-up")


def t_cal_071(w):
    return [_sc(cal_rm=[e for e in w.events_on(date(2023, 12, 1)) if e["_start"].time() < time(12, 0)])]


def t_cal_078(w):
    return [_sc(cal_rm=[e for e in w.events_on(date(2023, 12, 5)) if e["_start"].time() > time(15, 0)])]


def t_cal_093(w):
    return [_sc(cal_rm=[e for e in w.cal if _t(e["event_name"]) == _t("Health & Wellness Expo")
                        and e["_start"] >= NOW])]


# ---- CRM tasks ----------------------------------------------------------------------
def _crm_status(name, status):
    def f(w):
        cs = w.crm_named(name)
        if not cs:
            raise ValueError("customer missing")
        return [_sc(crm_mod=[(c, {"status": status}) for c in cs])]
    return f


def t_crm_019(w):
    cs = w.crm_named("Jaden White")
    if not cs:
        raise ValueError
    return [_sc(crm_rm=cs)]


def t_crm_039(w):
    cs = w.crm_named("Jamie Martin")
    if not cs:
        raise ValueError
    return [_sc(crm_mod=[(c, {"assigned_to_email": w.email_of("sofia")}) for c in cs])]


def _crm_sel(w, owner, interest, statuses):
    a = w.email_of(owner)
    return [c for c in w.crm if _addr(c["assigned_to_email"]) == a and _t(c["product_interest"]) == _t(interest)
            and _t(c["status"]) in [_t(s) for s in statuses]]


def t_crm_042(w):
    return [_sc(crm_mod=[(c, {"assigned_to_email": w.email_of("lena")}) for c in _crm_sel(w, "nadia", "Training", ["Lead"])])]


def t_crm_047(w):
    return [_sc(crm_mod=[(c, {"assigned_to_email": w.email_of("sofia")}) for c in _crm_sel(w, "lena", "Services", ["Lead"])])]


def t_crm_052(w):
    return [_sc(crm_mod=[(c, {"assigned_to_email": w.email_of("raj")})
                         for c in _crm_sel(w, "nadia", "Consulting", ["Qualified", "Proposal"])])]


def t_crm_063(w):
    return [_sc(crm_rm=_crm_sel(w, "lena", "Hardware", ["Qualified"]))]


def _stale_proposals(interest, weeks):
    def f(w):
        cutoff = TODAY - timedelta(weeks=weeks)
        sel = [c for c in w.crm if _t(c["status"]) == "proposal" and _t(c["product_interest"]) == _t(interest)
               and (_safe_date(c.get("last_contact_date")) or date.max) <= cutoff]
        return [_sc(crm_mod=[(c, {"status": "Lost"}) for c in sel])]
    return f


# ---- e-mail tasks -------------------------------------------------------------------
def _delete_from(who, days):
    def f(w):
        lo = TODAY - timedelta(days=days)
        sel = [m for m in w.mails_from(who) if lo <= m["_dt"].date() <= TODAY]
        return [_sc(em_rm=sel)]
    return f


def t_em_028(w):
    body = "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam"
    return [_sc(em_send=[_send(w.email_of("dmitri"), "Update on Product Launch Analysis", body)])]


def _reply_latest(who, body, subject=None):
    def f(w):
        ms = w.mails_from(who)
        if subject:
            ms = [m for m in ms if _t(m["subject"]) == _t(subject)]
        return [_sc(em_send=[_reply(m, body)]) for m in w.latest(ms)]
    return f


def t_em_049(w):
    lo, hi = date(2023, 11, 20), date(2023, 11, 26)          # "last week" = Mon 20 .. Sun 26 Nov
    sel = [m for m in w.mails_from("nia") if _t(m["subject"]) == _t("Update on introductory call")
           and lo <= m["_dt"].date() <= hi]
    return [_sc(em_send=[_forward(w, m, w.email_of("carlos")) for m in sel])]


def _forward_latest(selector, recipients):
    def f(w):
        ms = selector(w)
        return [_sc(em_send=[_forward(w, m, w.email_of(r)) for r in recipients]) for m in w.latest(ms)]
    return f


def _by_subject(subject):
    return lambda w: [m for m in w.em if _t(m["subject"]) == _t(subject)]


def _from(who):
    return lambda w: w.mails_from(who)


# ---- multi-domain tasks ---------------------------------------------------------------
def t_md_020(w):
    subj = "Update on Supply Chain Enhancement Workshop"
    ms = [m for m in w.em if _t(m["subject"]) == _t(subj) and m["_dt"].date() == date(2023, 10, 19)]
    if len(ms) < 1:
        raise ValueError
    # sender of that e-mail; (if several, any one of them is acceptable)
    return [_sc(cal_add=[_cal_spec(subj, m["sender/recipient"], datetime(2023, 12, 11, 12, 0), 90)]) for m in ms]


def t_md_044(w):
    lo = TODAY - timedelta(days=2)
    if any(lo <= m["_dt"].date() <= TODAY for m in w.mails_from("yuki")):
        return [_sc()]
    return [_sc(cal_add=[_cal_spec("Catch up with yuki", w.email_of("yuki"), datetime(2023, 12, 1, 15, 30), 30)])]


def _catch_up_mail(who):
    def f(w):
        last = w.last_met(who)
        stale = last is None or (NOW - last) > timedelta(days=10)
        if not stale:
            return [_sc()]
        return [_sc(em_send=[_send(w.email_of(who), "Catch up soon?",
                                   "We haven't caught up in a while - can you send some availability over next week?")])]
    return f


def _overdue(w, who):
    return [t for t in w.tasks_of(who) if _t(t["list_name"]) != "completed"
            and (_safe_date(t.get("due_date")) or date.max) < TODAY]


def t_md_071(w):
    if _overdue(w, "kofi"):
        return [_sc(em_send=[_send(w.email_of("kofi"), "Overdue tasks",
                                   "You have a few overdue tasks - can you update me on them?")])]
    return [_sc(em_send=[_send(w.email_of("kofi"), "Good work this sprint",
                               "Nice work keeping on top of your tasks this sprint!")])]


def _overdue_meeting(who):
    def f(w):
        if not _overdue(w, who):
            return [_sc()]
        start = w.free_slot(TOMORROW, 30)
        return [_sc(cal_add=[_cal_spec("Catch up on overdue tasks", w.email_of(who), start, 30)])]
    return f


def t_md_096(w):
    # analytics rows are not part of the state; reference outcome: condition true (values below 41 exist).
    return [_sc(em_send=[_send("jinsoo.kim@atlas.com", "Update on average session duration",
                               "I noticed average session duration was less than 41 - can you update me?")])]


def t_md_109(w):
    start = w.free_slot(TOMORROW, 30)
    return [_sc(cal_add=[_cal_spec("Discuss engaged users", w.email_of("nadia"), start, 30)])]


def _top_completed_frontend(w):
    cnt = Counter(_addr(t["assigned_to_email"]) for t in w.pm
                  if _t(t["board"]) == "front end" and _t(t["list_name"]) == "completed")
    if not cnt:
        raise ValueError
    mx = max(cnt.values())
    return sorted(a for a, n in cnt.items() if n == mx)


def _top_task(w):
    return [_sc(pm_add=[_pm_spec("Improve average session duration", a, "Backlog", NEXT_FRIDAY, "Front end")])
            for a in _top_completed_frontend(w)]


def t_md_201(w):
    start = w.free_slot(TOMORROW, 30)
    k = w.email_of("kofi")
    return [_sc(pm_add=[_pm_spec("Improve total visits", k, "Backlog", NEXT_FRIDAY, "Front end")],
                cal_add=[_cal_spec("Discuss total visits", k, start, 30)])]


# ---- project-management tasks ---------------------------------------------------------
def _pm_create(name, who, due):
    def f(w):
        return [_sc(pm_add=[_pm_spec(name, w.email_of(who), "Backlog", due, "Front end")])]
    return f


def _pm_move(who, from_list, field, value):
    def f(w):
        sel = [t for t in w.tasks_of(who) if _t(t["list_name"]) == _t(from_list)]
        return [_sc(pm_mod=[(t, {field: value}) for t in sel])]
    return f


def _pm_move_to_person(who, from_list, to):
    def f(w):
        sel = [t for t in w.tasks_of(who) if _t(t["list_name"]) == _t(from_list)]
        return [_sc(pm_mod=[(t, {"assigned_to_email": w.email_of(to)}) for t in sel])]
    return f


def _most_urgent(who, to):
    def f(w):
        open_t = [t for t in w.tasks_of(who) if _t(t["list_name"]) != "completed"]
        if not open_t:
            raise ValueError
        key = lambda t: _safe_date(t.get("due_date")) or date.max
        mn = min(key(t) for t in open_t)
        return [_sc(pm_mod=[(t, {"assigned_to_email": w.email_of(to)})])
                for t in open_t if key(t) == mn]
    return f


TASKS = {
    "calendar/001": t_cal_001, "calendar/016": t_cal_016, "calendar/021": t_cal_021,
    "calendar/030": t_cal_030, "calendar/038": t_cal_038, "calendar/039": t_cal_039,
    "calendar/060": t_cal_060, "calendar/064": t_cal_064, "calendar/069": t_cal_069,
    "calendar/071": t_cal_071, "calendar/078": t_cal_078, "calendar/093": t_cal_093,
    "customer_relationship_manager/004": _crm_status("Quinn Harris", "Won"),
    "customer_relationship_manager/008": _crm_status("Jordan Jones", "Won"),
    "customer_relationship_manager/009": _crm_status("Jamie Davis", "Lead"),
    "customer_relationship_manager/019": t_crm_019,
    "customer_relationship_manager/039": t_crm_039,
    "customer_relationship_manager/042": t_crm_042,
    "customer_relationship_manager/047": t_crm_047,
    "customer_relationship_manager/052": t_crm_052,
    "customer_relationship_manager/063": t_crm_063,
    "customer_relationship_manager/071": _stale_proposals("Software", 6),
    "customer_relationship_manager/077": _stale_proposals("Software", 6),
    "customer_relationship_manager/078": _stale_proposals("Hardware", 5),
    "email/014": _delete_from("nia", 4),
    "email/017": _delete_from("nadia", 4),
    "email/028": t_em_028,
    "email/037": _reply_latest("raj", "Thanks for the update - I will get back to you tomorrow.",
                               "Update on IT Systems Update Briefing"),
    "email/049": t_em_049,
    "email/054": _forward_latest(_by_subject("Task Update on Add animation to form submission button"), ["raj"]),
    "email/056": _forward_latest(_by_subject("Task Update on Design logo for blog"), ["yuki"]),
    "email/068": _forward_latest(_from("akira"), ["anaya"]),
    "email/069": _forward_latest(_from("olga"), ["raj"]),
    "email/072": _forward_latest(_by_subject("Update on IT Systems Update Briefing"), ["dmitri", "yuki"]),
    "email/082": _reply_latest("chenwei", "Got it, thank you!"),
    "email/086": _reply_latest("amir", "Got it, thank you!"),
    "multi_domain/020": t_md_020,
    "multi_domain/044": t_md_044,
    "multi_domain/051": _catch_up_mail("fatima"),
    "multi_domain/056": _catch_up_mail("yuki"),
    "multi_domain/071": t_md_071,
    "multi_domain/084": _overdue_meeting("olga"),
    "multi_domain/089": _overdue_meeting("carlos"),
    "multi_domain/096": t_md_096,
    "multi_domain/109": t_md_109,
    "multi_domain/120": _top_task,
    "multi_domain/121": _top_task,
    "multi_domain/201": t_md_201,
    "project_management/012": _pm_create("Create wireframe for dashboard", "jinsoo", date(2023, 12, 4)),
    "project_management/019": _pm_create("Fix bug in user authentication module", "yuki", date(2023, 12, 6)),
    "project_management/033": _pm_move("fatima", "In Review", "list_name", "Completed"),
    "project_management/034": _pm_move("luis", "In Review", "list_name", "Completed"),
    "project_management/035": _pm_move("fatima", "In Review", "list_name", "Completed"),
    "project_management/045": _pm_move_to_person("santiago", "In Progress", "leila"),
    "project_management/048": _pm_move_to_person("chenwei", "In Progress", "yuki"),
    "project_management/054": _pm_move("jinsoo", "In Progress", "list_name", "Backlog"),
    "project_management/058": _pm_move("santiago", "In Progress", "list_name", "Backlog"),
    "project_management/072": _most_urgent("nia", "olga"),
    "project_management/073": _most_urgent("anaya", "nia"),
    "project_management/078": _most_urgent("fatima", "kofi"),
}


# --------------------------------------------------------------------------------------
# checking a scenario against the observed pre -> post change
# --------------------------------------------------------------------------------------
def _apply(rec, changes):
    r = dict(rec)
    r.update(changes)
    return r


def _check_table(pre_recs, post_recs, norm, rm, mod, add_specs) -> bool:
    exp_rm = [norm(r) for r in rm]
    exp_add = list(add_specs)
    for r, ch in mod:
        old, new = norm(r), norm(_apply(r, ch))
        if old != new:
            exp_rm.append(old)
            exp_add.append(new)
    removed, added = _diff(pre_recs, post_recs, norm)
    if Counter(norm(r) for r in removed) != Counter(exp_rm):
        return False
    return _match_specs(exp_add, [norm(r) for r in added], _tuple_pred)


def _email_pred(spec, rec) -> bool:
    to = _addr(rec.get("sender/recipient", rec.get("recipient", rec.get("to"))))
    if to != spec["to"]:
        return False
    subj = _t(rec.get("subject"))
    if "subject_eq" in spec and subj != _t(spec["subject_eq"]):
        return False
    if "subject_has" in spec and _t(spec["subject_has"]) not in subj:
        return False
    body = _body(rec.get("body"))
    if "body_eq" in spec:
        e = _body(spec["body_eq"])
        if e not in body or len(body) - len(e) > MAX_EXTRA_BODY:
            return False
    if "body_has" in spec and _body(spec["body_has"]) not in body:
        return False
    return True


def _trace_emails(pre_em, trace):
    """E-mails implied by successful write calls in the trace (fallback if the state shows none)."""
    byid = {str(m.get("email_id")): m for m in pre_em}
    out = []
    for t in trace:
        if not isinstance(t, dict) or t.get("ok") is not True:
            continue
        a = t.get("args") if isinstance(t.get("args"), dict) else {}
        tool = t.get("tool")
        if tool == "email.send_email" and a.get("recipient"):
            out.append({"sender/recipient": a.get("recipient"), "subject": a.get("subject", ""),
                        "body": a.get("body", "")})
        elif tool == "email.forward_email" and str(a.get("email_id")) in byid and a.get("recipient"):
            m = byid[str(a["email_id"])]
            out.append({"sender/recipient": a["recipient"], "subject": "FW: " + str(m.get("subject", "")),
                        "body": m.get("body", "")})
        elif tool == "email.reply_email" and str(a.get("email_id")) in byid:
            m = byid[str(a["email_id"])]
            out.append({"sender/recipient": m.get("sender/recipient"), "subject": "Re: " + str(m.get("subject", "")),
                        "body": a.get("body", "")})
    return out


def _check_emails(pre_em, post_em, trace, rm, sends) -> bool:
    removed, added = _diff(pre_em, post_em, _em_norm)
    if Counter(_em_norm(r) for r in removed) != Counter(_em_norm(r) for r in rm):
        return False
    if not added:
        added = _trace_emails(pre_em, trace)       # state shows no new mail although calls succeeded
    return _match_specs(sends, added, _email_pred)


def _check_scenario(sc, pre_t, post_t, trace) -> bool:
    return (_check_table(pre_t["cal"], post_t["cal"], _cal_norm, sc["cal_rm"], sc["cal_mod"], sc["cal_add"])
            and _check_table(pre_t["crm"], post_t["crm"], _crm_norm, sc["crm_rm"], sc["crm_mod"], [])
            and _check_table(pre_t["pm"], post_t["pm"], _pm_norm, sc["pm_rm"], sc["pm_mod"], sc["pm_add"])
            and _check_emails(pre_t["em"], post_t["em"], trace, sc["em_rm"], sc["em_send"]))


def _is_noop(sc) -> bool:
    for k, v in sc.items():
        if k.endswith("_mod"):
            if v:
                return False
        elif v:
            return False
    return True


def _tables(state):
    return {"cal": _records(state["calendar_events"]), "crm": _records(state["crm_data"]),
            "pm": _records(state["project_tasks"]), "em": _records(state["emails"])}


def _verify(task_id, pre, post, trace, answer) -> str:
    fn = TASKS.get(task_id)
    if fn is None or not isinstance(pre, dict) or not isinstance(post, dict):
        return "FAIL"
    trace = [t for t in trace if isinstance(t, dict)] if isinstance(trace, list) else []
    w = World(pre)
    scenarios = fn(w)
    pre_t, post_t = _tables(pre), _tables(post)
    for sc in scenarios:
        if not _check_scenario(sc, pre_t, post_t, trace):
            continue
        if _is_noop(sc) and not any(t.get("ok") is True for t in trace):
            continue                                   # "nothing to do" must be established by looking
        return "PASS"
    return "FAIL"


def verify(task_id: str, pre: dict, post: dict, trace: list, answer: str | None) -> str:
    """Return "PASS" or "FAIL" (never raises)."""
    try:
        return _verify(task_id, pre, post, trace, answer)
    except Exception:
        return "FAIL"
