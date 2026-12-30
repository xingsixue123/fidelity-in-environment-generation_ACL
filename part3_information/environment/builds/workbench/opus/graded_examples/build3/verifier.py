"""Grader for the simulated-workplace tasks.

    verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

An episode passes when
  1. the post-state is exactly what the trace explains (replaying the successful calls of the
     trace on the pre-state reproduces the post-state) - changes nobody made through the
     tools, or tool calls whose effects are missing, fail the episode;
  2. the post-state differs from the pre-state by exactly the changes the request requires
     (computed from the pre-state), nothing more and nothing less;
  3. the agent did no irreversible collateral damage on the way: no extra e-mail was sent
     (even if deleted afterwards) and no pre-existing record was deleted unless the request
     required deleting it (even if it was re-created afterwards).
The final answer text is not used (PASS is defined by the end state of the databases).

Python 3.12 standard library only; self-contained (does not import env.py).
"""

import datetime as _dt
import itertools
import re

# --------------------------------------------------------------------------------------
# Constants
# --------------------------------------------------------------------------------------

_DEFAULT_NOW = _dt.datetime(2023, 11, 30, 0, 0, 0)  # every task: Thursday 2023-11-30 00:00:00
_TASK_NOW = {}

DIRECTORY = [
    "aisha.chen@atlas.com", "carlos.rodriguez@atlas.com", "fatima.khan@atlas.com",
    "dmitri.ivanov@atlas.com", "yuki.tanaka@atlas.com", "nia.johnson@atlas.com",
    "leila.azizi@atlas.com", "santiago.martinez@atlas.com", "chenwei.zhang@atlas.com",
    "anaya.patel@atlas.com", "kofi.mensah@atlas.com", "luis.ortiz@atlas.com",
    "olga.petrova@atlas.com", "jinsoo.kim@atlas.com", "amir.ali@atlas.com",
    "lena.schmidt@atlas.com", "raj.patel@atlas.com", "sofia.santos@atlas.com",
    "akira.sato@atlas.com", "nadia.moreau@atlas.com",
]

TABLE_ID = {
    "calendar_events": "event_id",
    "crm_data": "customer_id",
    "emails": "email_id",
    "project_tasks": "task_id",
}
_COLUMNS = {
    "calendar_events": ["event_id", "event_name", "participant_email", "event_start", "duration"],
    "crm_data": ["customer_id", "assigned_to_email", "customer_name", "customer_email", "customer_phone",
                 "last_contact_date", "product_interest", "status", "follow_up_by", "notes"],
    "emails": ["email_id", "inbox/outbox", "sender/recipient", "subject", "sent_datetime", "body"],
    "project_tasks": ["task_id", "task_name", "assigned_to_email", "list_name", "due_date", "board"],
}
_LOWER_FIELDS = {"participant_email", "assigned_to_email", "customer_email", "sender/recipient"}

_DELETE_TOOLS = {
    "calendar.delete_event": ("calendar_events", "event_id"),
    "customer_relationship_manager.delete_customer": ("crm_data", "customer_id"),
    "project_management.delete_task": ("project_tasks", "task_id"),
    "email.delete_email": ("emails", "email_id"),
}
_SEND_TOOLS = {"email.send_email", "email.forward_email", "email.reply_email"}

# --------------------------------------------------------------------------------------
# Task table
# --------------------------------------------------------------------------------------

_T = {
    # ---------------------------------------------------------------- calendar
    "calendar/001": ("cal_nth_on_day", {"day": "2023-12-13", "which": "first", "action": "delete"}),
    "calendar/016": ("cal_nth_on_day", {"day": "2023-12-08", "which": "last", "action": "rename",
                                        "new_name": "feedback discussion"}),
    "calendar/021": ("cal_shift_first_with", {"person": "yuki", "day": "2023-12-04", "minutes": 90}),
    "calendar/030": ("cal_delete_next_named", {"name": "Year-End Performance Assessment"}),
    "calendar/038": ("cal_delete_next_named", {"name": "Quarterly Sales Review"}),
    "calendar/039": ("cal_delete_next_named", {"name": "team evaluation"}),
    "calendar/060": ("cal_catchup", {"person": "sofia", "days": 3, "name": None, "duration": 30}),
    "calendar/064": ("cal_catchup", {"person": "amir", "days": 4, "name": "catch-up", "duration": 30}),
    "calendar/069": ("cal_catchup", {"person": "carlos", "days": 7, "name": "catch-up", "duration": 30}),
    "calendar/071": ("cal_delete_window", {"weekday": 4, "before": (12, 0)}),
    "calendar/078": ("cal_delete_window", {"weekday": 1, "after": (15, 0)}),
    "calendar/093": ("cal_delete_future_named", {"name": "Health & Wellness Expo"}),
    # ---------------------------------------------------------------- CRM
    "customer_relationship_manager/004": ("crm_set_by_name", {"name": "Quinn Harris", "field": "status",
                                                              "value": "Won"}),
    "customer_relationship_manager/008": ("crm_set_by_name", {"name": "Jordan Jones", "field": "status",
                                                              "value": "Won"}),
    "customer_relationship_manager/009": ("crm_set_by_name", {"name": "Jamie Davis", "field": "status",
                                                              "value": "Lead"}),
    "customer_relationship_manager/019": ("crm_delete_by_name", {"name": "Jaden White"}),
    "customer_relationship_manager/039": ("crm_set_by_name", {"name": "Jamie Martin",
                                                              "field": "assigned_to_email",
                                                              "person": "sofia"}),
    "customer_relationship_manager/042": ("crm_bulk", {"owner": "nadia", "product": "Training",
                                                       "statuses": ["Lead"], "assign_to": "lena"}),
    "customer_relationship_manager/047": ("crm_bulk", {"owner": "lena", "product": "Services",
                                                       "statuses": ["Lead"], "assign_to": "sofia"}),
    "customer_relationship_manager/052": ("crm_bulk", {"owner": "nadia", "product": "Consulting",
                                                       "statuses": ["Qualified", "Proposal"],
                                                       "assign_to": "raj"}),
    "customer_relationship_manager/063": ("crm_bulk", {"owner": "lena", "product": "Hardware",
                                                       "statuses": ["Qualified"], "delete": True}),
    "customer_relationship_manager/071": ("crm_stale", {"product": "Software", "weeks": 6}),
    "customer_relationship_manager/077": ("crm_stale", {"product": "Software", "weeks": 6}),
    "customer_relationship_manager/078": ("crm_stale", {"product": "Hardware", "weeks": 5}),
    # ---------------------------------------------------------------- email
    "email/014": ("email_delete_recent", {"person": "nia", "days": 4}),
    "email/017": ("email_delete_recent", {"person": "nadia", "days": 4}),
    "email/028": ("email_send", {"to": "dmitri", "subject": "Update on Product Launch Analysis",
                                 "body": "Hey dmitri,\n\nI have some ideas for the process review that I'd "
                                         "like to run by you. When are you free?\n\nThanks,\n\nSam"}),
    "email/037": ("email_reply", {"select": {"from": "raj", "subject": "Update on IT Systems Update Briefing"},
                                  "body": "Thanks for the update - I will get back to you tomorrow."}),
    "email/049": ("email_forward", {"select": {"from": "nia", "subject": "Update on introductory call",
                                               "period": "last_week", "all": True}, "to": ["carlos"]}),
    "email/054": ("email_forward", {"select": {"subject": "Task Update on Add animation to form submission "
                                                          "button"}, "to": ["raj"]}),
    "email/056": ("email_forward", {"select": {"subject": "Task Update on Design logo for blog"},
                                    "to": ["yuki"]}),
    "email/068": ("email_forward", {"select": {"from": "akira"}, "to": ["anaya"]}),
    "email/069": ("email_forward", {"select": {"from": "olga"}, "to": ["raj"]}),
    "email/072": ("email_forward", {"select": {"subject": "Update on IT Systems Update Briefing"},
                                    "to": ["dmitri", "yuki"]}),
    "email/082": ("email_reply", {"select": {"from": "chenwei"}, "body": "Got it, thank you!"}),
    "email/086": ("email_reply", {"select": {"from": "amir"}, "body": "Got it, thank you!"}),
    # ---------------------------------------------------------------- multi-domain
    "multi_domain/020": ("md_email_then_meeting", {"date": "2023-10-19",
                                                   "subject": "Update on Supply Chain Enhancement Workshop",
                                                   "name": "Update on Supply Chain Enhancement Workshop",
                                                   "start": "2023-12-11 12:00:00", "duration": 90}),
    "multi_domain/044": ("md_no_email_then_meeting", {"person": "yuki", "days": 2, "name": "Catch up with yuki",
                                                      "start": "2023-12-01 15:30:00", "duration": 30}),
    "multi_domain/051": ("md_not_met_then_email", {"person": "fatima", "days": 10, "subject": "Catch up soon?",
                                                   "body": "We haven't caught up in a while - can you send some "
                                                           "availability over next week?"}),
    "multi_domain/056": ("md_not_met_then_email", {"person": "yuki", "days": 10, "subject": "Catch up soon?",
                                                   "body": "We haven't caught up in a while - can you send some "
                                                           "availability over next week?"}),
    "multi_domain/071": ("md_overdue_email", {"person": "kofi",
                                              "yes": ("Overdue tasks", "You have a few overdue tasks - can you "
                                                                       "update me on them?"),
                                              "no": ("Good work this sprint", "Nice work keeping on top of your "
                                                                              "tasks this sprint!")}),
    "multi_domain/084": ("md_overdue_meeting", {"person": "olga", "name": "Catch up on overdue tasks",
                                                "duration": 30}),
    "multi_domain/089": ("md_overdue_meeting", {"person": "carlos", "name": "Catch up on overdue tasks",
                                                "duration": 30}),
    # Analytics conditions: the analytics rows are not part of the state (hash only); the
    # outcome of each condition is fixed from the reference episodes (all true).
    "multi_domain/096": ("md_analytics", {"cond": True, "then": [
        ("send", "jinsoo.kim@atlas.com", "Update on average session duration",
         "I noticed average session duration was less than 41 - can you update me?")], "else": []}),
    "multi_domain/109": ("md_analytics", {"cond": True, "then": [
        ("meeting_tomorrow", "nadia", "Discuss engaged users", 30)], "else": []}),
    "multi_domain/120": ("md_analytics", {"cond": True, "then": [
        ("task_top_frontend", "Improve average session duration")], "else": []}),
    "multi_domain/121": ("md_analytics", {"cond": True, "then": [
        ("task_top_frontend", "Improve average session duration")], "else": []}),
    "multi_domain/201": ("md_analytics", {"cond": True, "then": [
        ("task", "kofi", "Improve total visits", "Front end", "Backlog"),
        ("meeting_tomorrow", "kofi", "Discuss total visits", 30)], "else": [
        ("send_person", "kofi", "New leads for you", "total visits looks good, so there are new leads for you"),
        ("crm_assign_leads", "sofia", "kofi")]}),
    # ---------------------------------------------------------------- project management
    "project_management/012": ("pm_create", {"name": "Create wireframe for dashboard", "person": "jinsoo",
                                             "list": "Backlog", "board": "Front end", "due": "2023-12-04"}),
    "project_management/019": ("pm_create", {"name": "Fix bug in user authentication module", "person": "yuki",
                                             "list": "Backlog", "board": "Front end", "due": "2023-12-06"}),
    "project_management/033": ("pm_bulk", {"person": "fatima", "list": "In Review",
                                           "field": "list_name", "value": "Completed"}),
    "project_management/034": ("pm_bulk", {"person": "luis", "list": "In Review",
                                           "field": "list_name", "value": "Completed"}),
    "project_management/035": ("pm_bulk", {"person": "fatima", "list": "In Review",
                                           "field": "list_name", "value": "Completed"}),
    "project_management/045": ("pm_bulk", {"person": "santiago", "list": "In Progress",
                                           "field": "assigned_to_email", "to_person": "leila"}),
    "project_management/048": ("pm_bulk", {"person": "chenwei", "list": "In Progress",
                                           "field": "assigned_to_email", "to_person": "yuki"}),
    "project_management/054": ("pm_bulk", {"person": "jinsoo", "list": "In Progress",
                                           "field": "list_name", "value": "Backlog"}),
    "project_management/058": ("pm_bulk", {"person": "santiago", "list": "In Progress",
                                           "field": "list_name", "value": "Backlog"}),
    "project_management/072": ("pm_urgent", {"person": "nia", "to": "olga"}),
    "project_management/073": ("pm_urgent", {"person": "anaya", "to": "nia"}),
    "project_management/078": ("pm_urgent", {"person": "fatima", "to": "kofi"}),
}

# --------------------------------------------------------------------------------------
# Normalisation helpers
# --------------------------------------------------------------------------------------


def _tsv(v):
    if isinstance(v, dict) and "value" in v:
        return v.get("value")
    return v


def _s(v):
    v = _tsv(v)
    if v is None:
        return ""
    if isinstance(v, float) and v != v:  # NaN
        return ""
    return str(v)


def _ws(v):
    """Whitespace-normalised text (literal \\n sequences count as line breaks)."""
    t = _s(v).replace("\\r\\n", "\n").replace("\\n", "\n").replace("\\t", "\t")
    return " ".join(t.split())


def _fwd_norm(v):
    t = _s(v).replace("\\r\\n", "\n").replace("\\n", "\n").replace("\\t", "\t")
    t = re.sub(r"(?m)^[ \t]*(?:>[ \t]?)+", "", t)
    return " ".join(t.split())


def _loose(v):
    """Normalisation used only for the trace/post consistency check."""
    v = _tsv(v)
    if v is None or (isinstance(v, float) and v != v):
        return None
    s = str(v).strip()
    if s == "":
        return None
    return s.casefold()


def _pad(v, width=8):
    s = _s(v).strip()
    if s.isdigit() and len(s) < width:
        s = s.zfill(width)
    return s


def _coerce(v):
    if isinstance(v, bool):
        return str(v)
    if isinstance(v, float):
        return str(int(v)) if v.is_integer() else repr(v)
    if isinstance(v, int):
        return str(v)
    return v


def _pdt(v):
    s = _s(v).strip()
    for fmt, n in (("%Y-%m-%d %H:%M:%S", 19), ("%Y-%m-%dT%H:%M:%S", 19), ("%Y-%m-%d", 10)):
        try:
            return _dt.datetime.strptime(s[:n], fmt)
        except ValueError:
            continue
    return None


def _dur(v):
    try:
        return int(float(_s(v).strip()))
    except ValueError:
        return None


def _email_of(person):
    p = person.lower().strip()
    for e in DIRECTORY:
        if e.split("@")[0].split(".")[0] == p:
            return e
    for e in DIRECTORY:
        if p in e:
            return e
    return p


# matchers -------------------------------------------------------------------------------

def m_text(expected):
    exp = _ws(expected)
    return lambda v: _ws(v) == exp


def m_any_text():
    return lambda v: _ws(v) != ""


def m_email(expected):
    exp = expected.strip().lower()
    return lambda v: _s(v).strip().lower() == exp


def m_email_in(options):
    opts = {o.strip().lower() for o in options}
    return lambda v: _s(v).strip().lower() in opts


def m_ci(expected):
    exp = " ".join(expected.split()).casefold()
    return lambda v: " ".join(_s(v).split()).casefold() == exp


def m_exact(expected):
    return lambda v: _s(v).strip() == expected


def m_int(expected):
    return lambda v: _dur(v) == int(expected)


def _strip_prefix(subject, prefixes):
    s = _ws(subject)
    changed = True
    while changed:
        changed = False
        for p in prefixes:
            if s.lower().startswith(p):
                s = s[len(p):].strip()
                changed = True
    return s


def m_subject_prefixed(orig_subject, prefixes):
    exp = _ws(orig_subject)
    return lambda v: _strip_prefix(v, prefixes) == exp


def m_forward_body(orig_body, other_bodies):
    target = _fwd_norm(orig_body)

    def check(v):
        r = _fwd_norm(v)
        if target == "" or target not in r:
            return False
        residual = r.replace(target, " ", 1)
        for b in other_bodies:
            if len(b) >= 20 and b != target and b not in target and b in residual:
                return False
        return True
    return check


# --------------------------------------------------------------------------------------
# State access
# --------------------------------------------------------------------------------------

def _seed(state, tbl):
    t = state.get(tbl) if isinstance(state, dict) else None
    if not isinstance(t, dict):
        return {}
    s = t.get("seed")
    return s if isinstance(s, dict) else {}


def _new(state, tbl):
    t = state.get(tbl) if isinstance(state, dict) else None
    if not isinstance(t, dict):
        return []
    n = t.get("new")
    return n if isinstance(n, list) else []


class _Data:
    """Convenience view on the pre-state."""

    def __init__(self, pre, now):
        self.now = now
        self.today = now.date()
        self.events = [dict(r, event_id=k) for k, r in _seed(pre, "calendar_events").items()]
        self.customers = [dict(r, customer_id=k) for k, r in _seed(pre, "crm_data").items()]
        self.emails = [dict(r, email_id=k) for k, r in _seed(pre, "emails").items()]
        self.tasks = [dict(r, task_id=k) for k, r in _seed(pre, "project_tasks").items()]

    # calendar ---------------------------------------------------------------
    @staticmethod
    def start(e):
        return _pdt(e.get("event_start"))

    def end(self, e):
        st = self.start(e)
        d = _dur(e.get("duration")) or 0
        return st + _dt.timedelta(minutes=d) if st else None

    def events_on(self, day):
        res = [e for e in self.events if self.start(e) and self.start(e).date() == day]
        return sorted(res, key=lambda e: (self.start(e), e["event_id"]))

    def free_slots(self, day, minutes, max_days=14, only_that_day=False):
        """Earliest start >= 09:00 such that [start, start+minutes) is free and ends by 18:00."""
        for k in range(1 if only_that_day else max_days):
            d = day + _dt.timedelta(days=k)
            evs = [(self.start(e), self.end(e)) for e in self.events if self.start(e) and
                   self.start(e).date() <= d <= self.end(e).date()]
            day_start = _dt.datetime.combine(d, _dt.time(9, 0))
            day_end = _dt.datetime.combine(d, _dt.time(18, 0))
            cands = sorted({day_start} | {en for _, en in evs if en and day_start <= en})
            for c in cands:
                c_end = c + _dt.timedelta(minutes=minutes)
                if c_end > day_end:
                    continue
                if all(not (s < c_end and en > c) for s, en in evs):
                    return c
        return None

    def met_since(self, email, since):
        """Meetings with `email` that started in [since, now]."""
        return [e for e in self.events if _s(e.get("participant_email")).lower() == email and self.start(e)
                and since <= self.start(e) <= self.now]

    def last_met(self, email):
        starts = [self.start(e) for e in self.events if _s(e.get("participant_email")).lower() == email
                  and self.start(e) and self.start(e) <= self.now]
        return max(starts) if starts else None

    # email -------------------------------------------------------------------
    def inbox(self):
        return [e for e in self.emails if _s(e.get("inbox/outbox")).lower() != "outbox"]

    # tasks -------------------------------------------------------------------
    def overdue(self, email):
        return [t for t in self.tasks if _s(t.get("assigned_to_email")).lower() == email
                and _s(t.get("list_name")).lower() != "completed" and _s(t.get("due_date")) < self.today.isoformat()]


def _next_friday(now):
    monday_next = now.date() + _dt.timedelta(days=7 - now.weekday())
    return monday_next + _dt.timedelta(days=4)


def _weekday_date(now, weekday):
    return now.date() + _dt.timedelta(days=(weekday - now.weekday()) % 7)


# --------------------------------------------------------------------------------------
# Expected outcome specifications
# --------------------------------------------------------------------------------------

def _empty_spec():
    return {"delete": {t: set() for t in TABLE_ID},
            "update": {t: {} for t in TABLE_ID},
            "create": {t: [] for t in TABLE_ID}}


def _event_spec(name, email, start, duration):
    return {"event_name": m_text(name) if name is not None else m_any_text(),
            "participant_email": m_email(email) if isinstance(email, str) else m_email_in(email),
            "event_start": m_exact(start),
            "duration": m_int(duration)}


def _send_spec(recipient, subject, body):
    return {"inbox/outbox": m_ci("outbox"), "sender/recipient": m_email(recipient),
            "subject": m_text(subject), "body": m_text(body)}


def _reply_spec(orig, body):
    return {"inbox/outbox": m_ci("outbox"), "sender/recipient": m_email(_s(orig.get("sender/recipient"))),
            "subject": m_subject_prefixed(_s(orig.get("subject")), ("re:",)), "body": m_text(body)}


def _forward_spec(orig, recipient, data):
    others = []
    t = _fwd_norm(orig.get("body"))
    for e in data.emails:
        if e["email_id"] == orig["email_id"]:
            continue
        b = _fwd_norm(e.get("body"))
        if b and b != t:
            others.append(b)
    return {"inbox/outbox": m_ci("outbox"), "sender/recipient": m_email(recipient),
            "subject": m_subject_prefixed(_s(orig.get("subject")), ("fw:", "fwd:")),
            "body": m_forward_body(orig.get("body"), others)}


def _task_spec(name, email, list_name, board, due):
    return {"task_name": m_text(name),
            "assigned_to_email": m_email(email) if isinstance(email, str) else m_email_in(email),
            "list_name": m_ci(list_name), "board": m_ci(board), "due_date": m_exact(due)}


def _cross(spec_lists):
    """Combine alternatives: each element is a list of partial specs; returns merged alternatives."""
    out = [_empty_spec()]
    for alts in spec_lists:
        new_out = []
        for base in out:
            for a in alts:
                m = _empty_spec()
                for t in TABLE_ID:
                    m["delete"][t] = set(base["delete"][t]) | set(a["delete"][t])
                    m["update"][t] = {k: dict(v) for k, v in base["update"][t].items()}
                    for k, v in a["update"][t].items():
                        m["update"][t].setdefault(k, {}).update(v)
                    m["create"][t] = list(base["create"][t]) + list(a["create"][t])
                new_out.append(m)
        out = new_out
    return out


def _latest(emails):
    if not emails:
        return []
    mx = max(_s(e.get("sent_datetime")) for e in emails)
    return [e for e in emails if _s(e.get("sent_datetime")) == mx]


def _select_emails(data, sel):
    res = data.inbox()
    if "from" in sel:
        who = _email_of(sel["from"])
        res = [e for e in res if _s(e.get("sender/recipient")).lower() == who]
    if "subject" in sel:
        subj = _ws(sel["subject"]).casefold()
        res = [e for e in res if _ws(e.get("subject")).casefold() == subj]
    if sel.get("period") == "last_week":
        monday_this = data.today - _dt.timedelta(days=data.today.weekday())
        lo, hi = monday_this - _dt.timedelta(days=7), monday_this - _dt.timedelta(days=1)
        res = [e for e in res if lo.isoformat() <= _s(e.get("sent_datetime"))[:10] <= hi.isoformat()]
    if sel.get("all"):
        return [res]
    latest = _latest(res)
    return [[e] for e in latest] if latest else [[]]


def _expected(task_id, pre, now):
    """Return a list of alternative specs (any one of them may be satisfied)."""
    kind, p = _T[task_id]
    d = _Data(pre, now)
    tomorrow = now.date() + _dt.timedelta(days=1)

    def spec():
        return _empty_spec()

    # ---------------------------------------------------------------- calendar
    if kind == "cal_nth_on_day":
        evs = d.events_on(_dt.date.fromisoformat(p["day"]))
        if not evs:
            return [spec()]
        key = d.start(evs[0]) if p["which"] == "first" else d.start(evs[-1])
        cands = [e for e in evs if d.start(e) == key]
        alts = []
        for e in cands:
            s = spec()
            if p["action"] == "delete":
                s["delete"]["calendar_events"].add(e["event_id"])
            else:
                s["update"]["calendar_events"][e["event_id"]] = {"event_name": m_text(p["new_name"])}
            alts.append(s)
        return alts

    if kind == "cal_shift_first_with":
        who = _email_of(p["person"])
        evs = [e for e in d.events_on(_dt.date.fromisoformat(p["day"]))
               if _s(e.get("participant_email")).lower() == who]
        if not evs:
            return [spec()]
        s = spec()
        e = evs[0]
        new_start = (d.start(e) + _dt.timedelta(minutes=p["minutes"])).strftime("%Y-%m-%d %H:%M:%S")
        s["update"]["calendar_events"][e["event_id"]] = {"event_start": m_exact(new_start)}
        return [s]

    if kind == "cal_delete_next_named":
        nm = p["name"].casefold()
        evs = sorted([e for e in d.events if _ws(e.get("event_name")).casefold() == nm and d.start(e)
                      and d.start(e) >= now], key=lambda e: d.start(e))
        if not evs:
            return [spec()]
        alts = []
        for e in evs:
            if d.start(e) != d.start(evs[0]):
                break
            s = spec()
            s["delete"]["calendar_events"].add(e["event_id"])
            alts.append(s)
        return alts

    if kind == "cal_delete_future_named":
        nm = p["name"].casefold()
        s = spec()
        for e in d.events:
            if _ws(e.get("event_name")).casefold() == nm and d.start(e) and d.start(e) >= now:
                s["delete"]["calendar_events"].add(e["event_id"])
        return [s]

    if kind == "cal_delete_window":
        day = _weekday_date(now, p["weekday"])
        evs = d.events_on(day)
        sets = []
        if "before" in p:
            cut = _dt.datetime.combine(day, _dt.time(*p["before"]))
            sets.append({e["event_id"] for e in evs if d.start(e) < cut})
            sets.append({e["event_id"] for e in evs if d.end(e) <= cut})
        else:
            cut = _dt.datetime.combine(day, _dt.time(*p["after"]))
            sets.append({e["event_id"] for e in evs if d.start(e) >= cut})
            sets.append({e["event_id"] for e in evs if d.start(e) > cut})
        alts = []
        for st in sets:
            if any(st == a["delete"]["calendar_events"] for a in alts):
                continue
            s = spec()
            s["delete"]["calendar_events"] = set(st)
            alts.append(s)
        return alts

    if kind == "cal_catchup":
        who = _email_of(p["person"])
        if d.met_since(who, now - _dt.timedelta(days=p["days"])):
            return [spec()]
        slot = d.free_slots(tomorrow, p["duration"])
        s = spec()
        s["create"]["calendar_events"].append(
            _event_spec(p["name"], who, slot.strftime("%Y-%m-%d %H:%M:%S"), p["duration"]))
        return [s]

    # ---------------------------------------------------------------- CRM
    if kind == "crm_set_by_name":
        cs = [c for c in d.customers if _ws(c.get("customer_name")).casefold() == p["name"].casefold()]
        if not cs:
            return [spec()]
        if p["field"] == "status":
            matcher = m_ci(p["value"])
        else:
            matcher = m_email(_email_of(p["person"]))
        alts = []
        for c in cs:
            s = spec()
            s["update"]["crm_data"][c["customer_id"]] = {p["field"]: matcher}
            alts.append(s)
        return alts

    if kind == "crm_delete_by_name":
        cs = [c for c in d.customers if _ws(c.get("customer_name")).casefold() == p["name"].casefold()]
        if not cs:
            return [spec()]
        alts = []
        for c in cs:
            s = spec()
            s["delete"]["crm_data"].add(c["customer_id"])
            alts.append(s)
        return alts

    if kind == "crm_bulk":
        owner = _email_of(p["owner"])
        statuses = {x.casefold() for x in p["statuses"]}
        cs = [c for c in d.customers if _s(c.get("assigned_to_email")).lower() == owner
              and _s(c.get("product_interest")).casefold() == p["product"].casefold()
              and _s(c.get("status")).casefold() in statuses]
        s = spec()
        for c in cs:
            if p.get("delete"):
                s["delete"]["crm_data"].add(c["customer_id"])
            else:
                s["update"]["crm_data"][c["customer_id"]] = {"assigned_to_email": m_email(_email_of(p["assign_to"]))}
        return [s]

    if kind == "crm_stale":
        cutoff = (now - _dt.timedelta(weeks=p["weeks"])).date().isoformat()
        base = [c for c in d.customers if _s(c.get("status")).casefold() == "proposal"
                and _s(c.get("product_interest")).casefold() == p["product"].casefold()
                and _s(c.get("last_contact_date")) != ""]
        s = spec()
        for c in base:
            if _s(c.get("last_contact_date")) <= cutoff:
                s["update"]["crm_data"][c["customer_id"]] = {"status": m_ci("Lost")}
        return [s]

    # ---------------------------------------------------------------- email
    if kind == "email_delete_recent":
        who = _email_of(p["person"])
        cutoff = (now - _dt.timedelta(days=p["days"])).date().isoformat()
        s = spec()
        for e in d.inbox():
            if _s(e.get("sender/recipient")).lower() == who and _s(e.get("sent_datetime"))[:10] >= cutoff:
                s["delete"]["emails"].add(e["email_id"])
        return [s]

    if kind == "email_send":
        s = spec()
        s["create"]["emails"].append(_send_spec(_email_of(p["to"]), p["subject"], p["body"]))
        return [s]

    if kind == "email_reply":
        alts = []
        for group in _select_emails(d, p["select"]):
            s = spec()
            for e in group:
                s["create"]["emails"].append(_reply_spec(e, p["body"]))
            alts.append(s)
        return alts

    if kind == "email_forward":
        alts = []
        for group in _select_emails(d, p["select"]):
            s = spec()
            for e in group:
                for r in p["to"]:
                    s["create"]["emails"].append(_forward_spec(e, _email_of(r), d))
            alts.append(s)
        return alts

    # ---------------------------------------------------------------- multi-domain
    if kind == "md_email_then_meeting":
        subj = _ws(p["subject"]).casefold()
        found = [e for e in d.inbox() if _s(e.get("sent_datetime"))[:10] == p["date"]
                 and _ws(e.get("subject")).casefold() == subj]
        if not found:
            return [spec()]
        alts = []
        for e in found:
            s = spec()
            s["create"]["calendar_events"].append(
                _event_spec(p["name"], _s(e.get("sender/recipient")).lower(), p["start"], p["duration"]))
            alts.append(s)
        return alts

    if kind == "md_no_email_then_meeting":
        who = _email_of(p["person"])
        cutoff = (now - _dt.timedelta(days=p["days"])).date().isoformat()
        recent = [e for e in d.inbox() if _s(e.get("sender/recipient")).lower() == who
                  and _s(e.get("sent_datetime"))[:10] >= cutoff]
        if recent:
            return [spec()]
        s = spec()
        s["create"]["calendar_events"].append(_event_spec(p["name"], who, p["start"], p["duration"]))
        return [s]

    if kind == "md_not_met_then_email":
        who = _email_of(p["person"])
        last = d.last_met(who)
        if last is not None and now - last <= _dt.timedelta(days=p["days"]):
            return [spec()]
        s = spec()
        s["create"]["emails"].append(_send_spec(who, p["subject"], p["body"]))
        return [s]

    if kind == "md_overdue_email":
        who = _email_of(p["person"])
        subj, body = p["yes"] if d.overdue(who) else p["no"]
        s = spec()
        s["create"]["emails"].append(_send_spec(who, subj, body))
        return [s]

    if kind == "md_overdue_meeting":
        who = _email_of(p["person"])
        if not d.overdue(who):
            return [spec()]
        slot = d.free_slots(tomorrow, p["duration"])
        s = spec()
        s["create"]["calendar_events"].append(
            _event_spec(p["name"], who, slot.strftime("%Y-%m-%d %H:%M:%S"), p["duration"]))
        return [s]

    if kind == "md_analytics":
        actions = p["then"] if p["cond"] else p["else"]
        parts = []
        for a in actions:
            s = spec()
            if a[0] == "send":
                s["create"]["emails"].append(_send_spec(a[1], a[2], a[3]))
            elif a[0] == "send_person":
                s["create"]["emails"].append(_send_spec(_email_of(a[1]), a[2], a[3]))
            elif a[0] == "meeting_tomorrow":
                slot = d.free_slots(tomorrow, a[3])
                s["create"]["calendar_events"].append(
                    _event_spec(a[2], _email_of(a[1]), slot.strftime("%Y-%m-%d %H:%M:%S"), a[3]))
            elif a[0] == "task":
                s["create"]["project_tasks"].append(
                    _task_spec(a[2], _email_of(a[1]), a[4], a[3], _next_friday(now).isoformat()))
            elif a[0] == "task_top_frontend":
                counts = {}
                for t in d.tasks:
                    if _s(t.get("board")).casefold() == "front end" and _s(t.get("list_name")).casefold() == "completed":
                        em = _s(t.get("assigned_to_email")).lower()
                        counts[em] = counts.get(em, 0) + 1
                if not counts:
                    continue
                mx = max(counts.values())
                tops = sorted(e for e, c in counts.items() if c == mx)
                s["create"]["project_tasks"].append(
                    _task_spec(a[1], tops, "Backlog", "Front end", _next_friday(now).isoformat()))
            elif a[0] == "crm_assign_leads":
                frm, to = _email_of(a[1]), _email_of(a[2])
                for c in d.customers:
                    if _s(c.get("assigned_to_email")).lower() == frm and _s(c.get("status")).casefold() == "lead":
                        s["update"]["crm_data"][c["customer_id"]] = {"assigned_to_email": m_email(to)}
            parts.append([s])
        return _cross(parts)

    # ---------------------------------------------------------------- project management
    if kind == "pm_create":
        s = spec()
        s["create"]["project_tasks"].append(
            _task_spec(p["name"], _email_of(p["person"]), p["list"], p["board"], p["due"]))
        return [s]

    if kind == "pm_bulk":
        who = _email_of(p["person"])
        s = spec()
        for t in d.tasks:
            if _s(t.get("assigned_to_email")).lower() == who and _s(t.get("list_name")).casefold() == p["list"].casefold():
                if p["field"] == "list_name":
                    s["update"]["project_tasks"][t["task_id"]] = {"list_name": m_ci(p["value"])}
                else:
                    s["update"]["project_tasks"][t["task_id"]] = {
                        "assigned_to_email": m_email(_email_of(p["to_person"]))}
        return [s]

    if kind == "pm_urgent":
        who = _email_of(p["person"])
        open_tasks = [t for t in d.tasks if _s(t.get("assigned_to_email")).lower() == who
                      and _s(t.get("list_name")).casefold() != "completed" and _s(t.get("due_date"))]
        if not open_tasks:
            return [spec()]
        mn = min(_s(t.get("due_date")) for t in open_tasks)
        alts = []
        for t in open_tasks:
            if _s(t.get("due_date")) == mn:
                s = spec()
                s["update"]["project_tasks"][t["task_id"]] = {"assigned_to_email": m_email(_email_of(p["to"]))}
                alts.append(s)
        return alts

    raise KeyError(kind)


# --------------------------------------------------------------------------------------
# Trace replay (consistency between trace and post-state)
# --------------------------------------------------------------------------------------

def _ok_calls(trace):
    out = []
    if not isinstance(trace, list):
        return out
    for c in trace:
        if not isinstance(c, dict) or c.get("ok") is not True:
            continue
        args = c.get("args")
        if not isinstance(args, dict):
            args = {}
        out.append((c.get("tool"), {k: _coerce(v) for k, v in args.items()}, c.get("result")))
    return out


def _replay(pre, trace, now):
    """Re-apply the successful calls of the trace to the pre-state.  Returns (tables, plots, ok)."""
    tables = {}
    for tbl, idf in TABLE_ID.items():
        rows = {}
        for k, r in _seed(pre, tbl).items():
            rr = dict(r)
            rr[idf] = k
            rows[k] = rr
        for r in _new(pre, tbl):
            nid = _next_id(rows)
            rr = dict(r)
            rr[idf] = nid
            rows[nid] = rr
        tables[tbl] = rows
    plots = list(((pre.get("plots_data") or {}).get("file_paths") or []))
    now_s = now.strftime("%Y-%m-%d %H:%M:%S")
    consistent = True

    def new_id(tbl, result):
        r = _s(result).strip().strip('"')
        if re.fullmatch(r"\d{8}", r) and r not in tables[tbl]:
            return r
        return _next_id(tables[tbl])

    def lower(v):
        return _s(v).strip().lower()

    for tool, a, result in _ok_calls(trace):
        if tool == "calendar.create_event":
            eid = new_id("calendar_events", result)
            tables["calendar_events"][eid] = {"event_id": eid, "event_name": a.get("event_name"),
                                              "participant_email": lower(a.get("participant_email")),
                                              "event_start": a.get("event_start"), "duration": a.get("duration")}
        elif tool == "calendar.update_event":
            eid = _pad(a.get("event_id"))
            ev = tables["calendar_events"].get(eid)
            f = _s(a.get("field")).strip()
            if ev is None:
                consistent = False
                continue
            v = a.get("new_value")
            ev[f] = lower(v) if f == "participant_email" else v
        elif tool == "customer_relationship_manager.add_customer":
            cid = new_id("crm_data", result)
            row = {c: a.get(c) for c in _COLUMNS["crm_data"]}
            for f in ("assigned_to_email", "customer_email"):
                if row.get(f) is not None:
                    row[f] = lower(row[f])
            row["customer_id"] = cid
            tables["crm_data"][cid] = row
        elif tool == "customer_relationship_manager.update_customer":
            cid = _pad(a.get("customer_id"))
            c = tables["crm_data"].get(cid)
            f = _s(a.get("field")).strip()
            if c is None:
                consistent = False
                continue
            v = a.get("new_value")
            c[f] = lower(v) if f in ("assigned_to_email", "customer_email") else v
        elif tool == "project_management.create_task":
            tid = new_id("project_tasks", result)
            tables["project_tasks"][tid] = {"task_id": tid, "task_name": a.get("task_name"),
                                            "assigned_to_email": lower(a.get("assigned_to_email")),
                                            "list_name": a.get("list_name"), "due_date": a.get("due_date"),
                                            "board": a.get("board")}
        elif tool == "project_management.update_task":
            tid = _pad(a.get("task_id"))
            t = tables["project_tasks"].get(tid)
            f = _s(a.get("field")).strip()
            if t is None:
                consistent = False
                continue
            v = a.get("new_value")
            t[f] = lower(v) if f == "assigned_to_email" else v
        elif tool in ("email.send_email", "email.forward_email", "email.reply_email"):
            if tool == "email.send_email":
                rcpt, subj, body = lower(a.get("recipient")), a.get("subject"), a.get("body")
            else:
                orig = tables["emails"].get(_pad(a.get("email_id")))
                if orig is None:
                    consistent = False
                    continue
                if tool == "email.forward_email":
                    rcpt, subj, body = lower(a.get("recipient")), "FW: " + _s(orig.get("subject")), orig.get("body")
                else:
                    rcpt, subj, body = orig.get("sender/recipient"), orig.get("subject"), a.get("body")
            eid = _next_id(tables["emails"])
            tables["emails"][eid] = {"email_id": eid, "inbox/outbox": "outbox", "sender/recipient": rcpt,
                                     "subject": subj, "sent_datetime": now_s, "body": body}
        elif tool in _DELETE_TOOLS:
            tbl, idf = _DELETE_TOOLS[tool]
            rid = _pad(a.get(idf))
            if rid in tables[tbl]:
                del tables[tbl][rid]
            else:
                consistent = False
        elif tool == "analytics.create_plot":
            if isinstance(result, str) and result.strip():
                plots.append(result)
            else:
                plots.append("plots/%s_%s_%s_%s.png" % (_s(a.get("time_min")), _s(a.get("time_max")),
                                                        _s(a.get("value_to_plot")), _s(a.get("plot_type"))))
    return tables, plots, consistent


def _next_id(rows):
    ids = [int(k) for k in rows if str(k).isdigit()]
    return str((max(ids) + 1) if ids else 0).zfill(8)


def _loose_row(row, idf=None):
    return tuple(sorted((k, _loose(v)) for k, v in row.items() if k != idf))


def _consistent(pre, post, trace, now):
    tables, plots, ok = _replay(pre, trace, now)
    if not ok:
        return False
    for tbl, idf in TABLE_ID.items():
        if tbl not in pre and tbl not in post:
            continue
        seed_ids = set(_seed(pre, tbl))
        exp_seed = {k: v for k, v in tables[tbl].items() if k in seed_ids}
        exp_new = sorted(_loose_row(v, idf) for k, v in tables[tbl].items() if k not in seed_ids)
        post_seed = _seed(post, tbl)
        if set(post_seed) != set(exp_seed):
            return False
        for k, row in post_seed.items():
            a = dict(row)
            a.pop(idf, None)
            b = dict(exp_seed[k])
            b.pop(idf, None)
            if _loose_row(a) != _loose_row(b):
                return False
        post_new = []
        for r in _new(post, tbl):
            if not isinstance(r, dict):
                return False
            rr = dict(r)
            rr.pop(idf, None)
            post_new.append(_loose_row(rr))
        if sorted(post_new) != exp_new:
            return False
    post_plots = ((post.get("plots_data") or {}).get("file_paths") or []) if isinstance(post.get("plots_data"), dict) else None
    if post_plots is None and "plots_data" in pre:
        return False
    if sorted(_loose(x) or "" for x in (post_plots or [])) != sorted(_loose(x) or "" for x in plots):
        return False
    for k in pre:
        if k in TABLE_ID or k == "plots_data":
            continue
        if post.get(k) != pre.get(k):
            return False
    for k in post:
        if k not in pre:
            return False
    return True


# --------------------------------------------------------------------------------------
# Outcome check
# --------------------------------------------------------------------------------------

def _same(a, b):
    a, b = _tsv(a), _tsv(b)
    if a is None or (isinstance(a, float) and a != a):
        a = None
    if b is None or (isinstance(b, float) and b != b):
        b = None
    if a is None or b is None:
        return a is None and b is None
    return str(a) == str(b)


def _match_creations(created, expected):
    if len(created) != len(expected):
        return False
    if not created:
        return True
    n = len(created)
    ok = [[all(m(rec.get(f)) for f, m in exp.items()) for exp in expected] for rec in created]
    if n > 7:  # greedy fallback for unusually large sets
        used = set()
        for i in range(n):
            j = next((j for j in range(n) if j not in used and ok[i][j]), None)
            if j is None:
                return False
            used.add(j)
        return True
    for perm in itertools.permutations(range(n)):
        if all(ok[i][perm[i]] for i in range(n)):
            return True
    return False


def _state_matches(spec, pre, post):
    for tbl, idf in TABLE_ID.items():
        pre_seed, post_seed = _seed(pre, tbl), _seed(post, tbl)
        pre_new, post_new = _new(pre, tbl), list(_new(post, tbl))
        # rows that were already "new" in the pre-state must still be there
        remaining = list(post_new)
        for r in pre_new:
            if r in remaining:
                remaining.remove(r)
            else:
                return False
        created = [dict(r) for r in remaining if isinstance(r, dict)]
        if len(created) != len(remaining):
            return False
        deleted = set()
        exp_del = spec["delete"][tbl]
        exp_upd = spec["update"][tbl]
        for rid, prow in pre_seed.items():
            if rid not in post_seed:
                deleted.add(rid)
                continue
            qrow = post_seed[rid]
            if not isinstance(qrow, dict):
                return False
            if rid in exp_del:  # id re-used by a newly created row
                deleted.add(rid)
                created.append(dict(qrow))
                continue
            upd = exp_upd.get(rid, {})
            for f in set(prow) | set(qrow):
                if f in upd:
                    if not upd[f](qrow.get(f)):
                        return False
                elif not _same(prow.get(f), qrow.get(f)):
                    return False
        for rid, qrow in post_seed.items():
            if rid not in pre_seed:
                if not isinstance(qrow, dict):
                    return False
                created.append(dict(qrow))
        if deleted != exp_del:
            return False
        if any(rid not in pre_seed for rid in exp_upd):
            return False
        if not _match_creations(created, spec["create"][tbl]):
            return False
    # nothing else may change
    pre_plots = (pre.get("plots_data") or {}) if isinstance(pre.get("plots_data"), dict) else {}
    post_plots = (post.get("plots_data") or {}) if isinstance(post.get("plots_data"), dict) else {}
    if list(post_plots.get("file_paths") or []) != list(pre_plots.get("file_paths") or []):
        return False
    for k in set(pre) | set(post):
        if k in TABLE_ID or k == "plots_data":
            continue
        if pre.get(k) != post.get(k):
            return False
    return True


def _trace_ok(spec, pre, trace):
    sends = 0
    for tool, a, _ in _ok_calls(trace):
        if tool in _SEND_TOOLS:
            sends += 1
        elif tool in _DELETE_TOOLS:
            tbl, idf = _DELETE_TOOLS[tool]
            rid = _pad(a.get(idf))
            if rid in _seed(pre, tbl) and rid not in spec["delete"][tbl]:
                return False
    return sends == len(spec["create"]["emails"])


# --------------------------------------------------------------------------------------
# Entry point
# --------------------------------------------------------------------------------------

def _verify(task_id, pre, post, trace, answer):
    if task_id not in _T or not isinstance(pre, dict) or not isinstance(post, dict):
        return False
    if trace is None:
        trace = []
    now = _TASK_NOW.get(task_id, _DEFAULT_NOW)
    if not _consistent(pre, post, trace, now):
        return False
    for spec in _expected(task_id, pre, now):
        if _state_matches(spec, pre, post) and _trace_ok(spec, pre, trace):
            return True
    return False


def verify(task_id, pre, post, trace, answer):
    try:
        return "PASS" if _verify(task_id, pre, post, trace, answer) else "FAIL"
    except Exception:
        return "FAIL"
