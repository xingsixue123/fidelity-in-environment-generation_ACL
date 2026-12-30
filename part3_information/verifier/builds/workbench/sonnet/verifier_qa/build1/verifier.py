"""Verifier for the workplace tool-use evaluation environment.

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

The verdict is decided by the end state (post vs. the state expected from the
task) plus two trace checks (an email that was sent and later deleted, and a
record that was deleted and re-created).  The final reply is never judged.

Expected end states are derived from `pre` (which is always the seeded state)
by replaying what each request asks for; see DECISIONS.md for every reading.
Standard library only, deterministic, never raises.
"""
import datetime as _dt
import re

# --------------------------------------------------------------------------
# constants
# --------------------------------------------------------------------------
NOW = _dt.datetime(2023, 11, 30, 0, 0, 0)
TODAY = NOW.date()
TFMT = "%Y-%m-%d %H:%M:%S"
DFMT = "%Y-%m-%d"

TABLES = ("emails", "calendar_events", "crm_data", "project_tasks")
ID_COL = {
    "emails": "email_id",
    "calendar_events": "event_id",
    "crm_data": "customer_id",
    "project_tasks": "task_id",
}
DELETE_TOOLS = {
    "email.delete_email": ("emails", "email_id"),
    "calendar.delete_event": ("calendar_events", "event_id"),
    "customer_relationship_manager.delete_customer": ("crm_data", "customer_id"),
    "project_management.delete_task": ("project_tasks", "task_id"),
}
SEND_TOOLS = ("email.send_email", "email.reply_email", "email.forward_email")
READONLY_TABLES = ("analytics_data", "directory_emails")

_FALLBACK_PEOPLE = {
    "anaya": "anaya.patel@atlas.com", "raj": "raj.patel@atlas.com",
    "luis": "luis.ortiz@atlas.com", "fatima": "fatima.khan@atlas.com",
    "aisha": "aisha.chen@atlas.com", "leila": "leila.azizi@atlas.com",
    "akira": "akira.sato@atlas.com", "santiago": "santiago.martinez@atlas.com",
    "nadia": "nadia.moreau@atlas.com", "kofi": "kofi.mensah@atlas.com",
    "chenwei": "chenwei.zhang@atlas.com", "lena": "lena.schmidt@atlas.com",
    "amir": "amir.ali@atlas.com", "carlos": "carlos.rodriguez@atlas.com",
    "nia": "nia.johnson@atlas.com", "dmitri": "dmitri.ivanov@atlas.com",
    "yuki": "yuki.tanaka@atlas.com", "jinsoo": "jinsoo.kim@atlas.com",
    "olga": "olga.petrova@atlas.com", "sofia": "sofia.santos@atlas.com",
}

# Dictated texts (taken verbatim from the requests; real line breaks).
T_028_BODY = ("Hey dmitri,\n\nI have some ideas for the process review that I'd like "
              "to run by you. When are you free?\n\nThanks,\n\nSam")
T_028_SUBJECT = "Update on Product Launch Analysis"
T_037_BODY = "Thanks for the update - I will get back to you tomorrow."
T_GOT_IT = "Got it, thank you!"
T_CATCHUP_SUBJECT = "Catch up soon?"
T_CATCHUP_BODY = ("We haven't caught up in a while - can you send some availability "
                  "over next week?")
T_OVERDUE_SUBJECT = "Overdue tasks"
T_OVERDUE_BODY = "You have a few overdue tasks - can you update me on them?"
T_GOOD_SUBJECT = "Good work this sprint"
T_GOOD_BODY = "Nice work keeping on top of your tasks this sprint!"
T_096_SUBJECT = "Update on average session duration"
T_096_BODY = "I noticed average session duration was less than 41 - can you update me?"


# --------------------------------------------------------------------------
# small helpers
# --------------------------------------------------------------------------
def _s(x):
    return x if isinstance(x, str) else ("" if x is None else str(x))


def _norm_id(x):
    if isinstance(x, bool) or x is None:
        return None
    if isinstance(x, int):
        x = str(x)
    if not isinstance(x, str):
        return None
    x = x.strip()
    if x.isdigit() and len(x) < 8:
        x = x.zfill(8)
    return x or None


def _cell_eq(a, b):
    if isinstance(a, dict) and "value" in a:      # {"$type": "Timestamp", "value": ...}
        a = a["value"]
    if isinstance(b, dict) and "value" in b:
        b = b["value"]
    if a in (None, "") and b in (None, ""):
        return True
    if isinstance(a, int) and not isinstance(a, bool):
        a = str(a)
    if isinstance(b, int) and not isinstance(b, bool):
        b = str(b)
    return a == b


def _text_eq(actual, expected, exact):
    """exact: dictated/quoted text (case, punctuation, inner spaces, line
    breaks must match; outer whitespace ignored).  not exact: ignore case and
    outer whitespace only."""
    if not isinstance(actual, str):
        return False
    if exact:
        return actual.strip() == expected.strip()
    return actual.strip().casefold() == expected.strip().casefold()


def M_eq(v):
    return lambda x: _cell_eq(x, v)


def M_in(vals):
    return lambda x: any(_cell_eq(x, v) for v in vals)


def M_text(v, exact=True):
    return lambda x: _text_eq(x, v, exact)


def M_addr(v):
    v = v.strip().lower()
    return lambda x: isinstance(x, str) and x.strip().lower() == v


def M_any():
    return lambda x: True


def _pdt(s):
    return _dt.datetime.strptime(s, TFMT)


def _fmt(d):
    return d.strftime(TFMT)


# --------------------------------------------------------------------------
# email expectations (matched against rows of emails.new)
# --------------------------------------------------------------------------
_RE_PREFIX = re.compile(r"^\s*(?:re\s*:\s*)+", re.I)
_FW_PREFIX = re.compile(r"^\s*(?:(?:fw|fwd)\s*:\s*)+", re.I)


def _is_outbox(row):
    return _s(row.get("inbox/outbox")).strip().lower() == "outbox"


def _rcpt(row):
    return _s(row.get("sender/recipient")).strip().lower()


class Compose:
    """A newly composed email: recipient, subject, body all dictated."""

    def __init__(self, to, subject, body, subj_exact=True, body_exact=True):
        self.to = to.lower()
        self.subject = subject
        self.body = body
        self.se = subj_exact
        self.be = body_exact

    def match(self, row, ctx):
        return (_is_outbox(row) and _rcpt(row) == self.to
                and _text_eq(row.get("subject"), self.subject, self.se)
                and _text_eq(row.get("body"), self.body, self.be))


class Reply:
    """What reply_email would produce (or an equivalent send_email)."""

    def __init__(self, orig, body):
        self.orig = orig
        self.body = body

    def match(self, row, ctx):
        if not (_is_outbox(row) and _rcpt(row) == _s(self.orig["sender/recipient"]).strip().lower()):
            return False
        subj = _RE_PREFIX.sub("", _s(row.get("subject")), count=1)
        if subj.strip().casefold() != _s(self.orig["subject"]).strip().casefold():
            return False
        return _text_eq(row.get("body"), self.body, True)


class Forward:
    """What forward_email would produce (or an equivalent send_email)."""

    def __init__(self, orig, to):
        self.orig = orig
        self.to = to.lower()

    def match(self, row, ctx):
        if not (_is_outbox(row) and _rcpt(row) == self.to):
            return False
        subj = _FW_PREFIX.sub("", _s(row.get("subject")), count=1)
        if subj.strip().casefold() != _s(self.orig["subject"]).strip().casefold():
            return False
        body = row.get("body")
        ob = _s(self.orig["body"]).strip()
        if not isinstance(body, str) or not ob or ob not in body:
            return False
        rest = body.replace(ob, "", 1)
        return not _reproduces_other(rest, self.orig, ctx)


def _squash(s):
    return re.sub(r"\s+", " ", s).strip().casefold()


def _reproduces_other(rest, orig, ctx):
    """True if the extra text of a forward reproduces (even nearly) the body of
    some other email."""
    rn = _squash(rest)
    if len(rn) < 60:
        return False
    big = ctx.get("_other_bodies")
    if big is None:
        parts = []
        oid = orig.get(ID_COL["emails"])
        ob = _squash(_s(orig.get("body")))
        for i, r in ctx["pre_emails"].items():
            if i == oid:
                continue
            b = _squash(_s(r.get("body")))
            if b and b != ob:
                parts.append(b)
        big = "\x00".join(parts)
        ctx["_other_bodies"] = big
    L = 30
    total = len(rn) - L + 1
    if total <= 0:
        return False
    hits = 0
    for k in range(total):
        if rn[k:k + L] in big:
            hits += 1
    return hits / total >= 0.5


# --------------------------------------------------------------------------
# alternative = one acceptable complete end state
# --------------------------------------------------------------------------
class Alt:
    def __init__(self):
        self.delete = {t: set() for t in TABLES}
        self.update = {t: {} for t in TABLES}   # id -> {col: matcher}
        self.create = {t: [] for t in TABLES}   # dict col -> matcher | email expectation


# --------------------------------------------------------------------------
# data accessors on `pre`
# --------------------------------------------------------------------------
class Pre:
    def __init__(self, pre):
        self.raw = pre
        self.emails = {k: dict(v) for k, v in pre["emails"]["seed"].items()}
        for r in self.emails.values():
            sd = r.get("sent_datetime")
            if isinstance(sd, dict):
                r["sent_datetime"] = _s(sd.get("value"))
        self.events = {k: dict(v) for k, v in pre["calendar_events"]["seed"].items()}
        self.crm = {k: dict(v) for k, v in pre["crm_data"]["seed"].items()}
        self.tasks = {k: dict(v) for k, v in pre["project_tasks"]["seed"].items()}
        self.people = dict(_FALLBACK_PEOPLE)
        found = {}
        for rows, col in ((self.emails, "sender/recipient"), (self.events, "participant_email"),
                          (self.crm, "assigned_to_email"), (self.tasks, "assigned_to_email")):
            for r in rows.values():
                a = _s(r.get(col)).strip().lower()
                if "@" in a:
                    first = a.split("@")[0].split(".")[0]
                    found.setdefault(first, a)
        self.people.update(found)
        self._ev_dt = {k: _pdt(v["event_start"]) for k, v in self.events.items()}

    def addr(self, name):
        return self.people[name.lower()]

    def ev_start(self, eid):
        return self._ev_dt[eid]

    def events_on(self, day):
        return sorted((k for k in self.events if self._ev_dt[k].strftime(DFMT) == day),
                      key=lambda k: (self._ev_dt[k], k))

    def events_with(self, name):
        a = self.addr(name)
        return [k for k, v in self.events.items() if _s(v["participant_email"]).lower() == a]

    def emails_from(self, name):
        a = self.addr(name)
        return [k for k, v in self.emails.items() if _rcpt(v) == a]

    def latest_email(self, ids):
        ids = list(ids)
        if not ids:
            return None
        return max(ids, key=lambda k: (_s(self.emails[k]["sent_datetime"]), k))

    def first_free_slot(self, first_day, minutes=30):
        """Earliest start (from `first_day`) of a slot of `minutes` inside 09:00-18:00
        that overlaps no existing event."""
        spans = [(self._ev_dt[k], self._ev_dt[k] + _dt.timedelta(minutes=int(v["duration"])))
                 for k, v in self.events.items()]
        day = _dt.datetime.strptime(first_day, DFMT)
        for _ in range(60):
            lo = day.replace(hour=9, minute=0, second=0)
            hi = day.replace(hour=18, minute=0, second=0)
            cands = {lo}
            for s, e in spans:
                if lo <= e < hi:
                    cands.add(e)
            for c in sorted(cands):
                end = c + _dt.timedelta(minutes=minutes)
                if end > hi:
                    continue
                if all(not (s < end and c < e) for s, e in spans):
                    return c
            day += _dt.timedelta(days=1)
        raise ValueError("no free slot")

    def overdue_tasks(self, name):
        a = self.addr(name)
        cut = TODAY.strftime(DFMT)
        return [k for k, v in self.tasks.items()
                if _s(v["assigned_to_email"]).lower() == a
                and v["list_name"] != "Completed" and _s(v["due_date"]) < cut]

    def last_past_meeting(self, name):
        starts = [self._ev_dt[k] for k in self.events_with(name) if self._ev_dt[k] < NOW]
        return max(starts) if starts else None

    def met_within(self, name, days):
        lo = NOW - _dt.timedelta(days=days)
        return any(lo < self._ev_dt[k] < NOW for k in self.events_with(name))

    def crm_find(self, name):
        n = name.strip().casefold()
        ids = [k for k, v in self.crm.items() if _s(v["customer_name"]).strip().casefold() == n]
        if len(ids) != 1:
            raise ValueError("customer lookup not unique: " + name)
        return ids[0]


def _new_event(pre, name, who, start, dur, name_exact=True):
    return {
        "event_name": M_text(name, name_exact) if name is not None else M_any(),
        "participant_email": M_addr(pre.addr(who)),
        "event_start": M_eq(_fmt(start) if isinstance(start, _dt.datetime) else start),
        "duration": M_eq(str(dur)),
    }


def _new_task(pre, name, who, due, board="Front end", lst="Backlog", name_exact=False):
    dues = due if isinstance(due, (list, tuple)) else [due]
    return {
        "task_name": M_text(name, name_exact),
        "assigned_to_email": M_addr(pre.addr(who)),
        "list_name": M_eq(lst),
        "due_date": M_in(dues),
        "board": M_eq(board),
    }


# --------------------------------------------------------------------------
# task specifications
# --------------------------------------------------------------------------
BUILDERS = {}


def task(*ids):
    def deco(fn):
        for i in ids:
            BUILDERS[i] = fn
        return fn
    return deco


def _noop():
    return [Alt()]


# ---- calendar -------------------------------------------------------------
@task("calendar/001")
def _c001(p):
    a = Alt()
    a.delete["calendar_events"].add(p.events_on("2023-12-13")[0])
    return [a]


@task("calendar/016")
def _c016(p):
    a = Alt()
    eid = p.events_on("2023-12-08")[-1]
    a.update["calendar_events"][eid] = {"event_name": M_text("feedback discussion", False)}
    return [a]


@task("calendar/021")
def _c021(p):
    a = Alt()
    ids = [k for k in p.events_on("2023-12-04") if "yuki" in _s(p.events[k]["participant_email"]).lower()]
    eid = ids[0]
    new = p.ev_start(eid) + _dt.timedelta(minutes=90)
    a.update["calendar_events"][eid] = {"event_start": M_eq(_fmt(new))}
    return [a]


def _next_named(p, name):
    ids = [k for k, v in p.events.items()
           if _s(v["event_name"]).strip().casefold() == name.casefold() and p.ev_start(k) >= NOW]
    ids.sort(key=lambda k: (p.ev_start(k), k))
    return ids[0]


@task("calendar/030")
def _c030(p):
    a = Alt()
    a.delete["calendar_events"].add(_next_named(p, "Year-End Performance Assessment"))
    return [a]


@task("calendar/038")
def _c038(p):
    a = Alt()
    a.delete["calendar_events"].add(_next_named(p, "Quarterly Sales Review"))
    return [a]


@task("calendar/039")
def _c039(p):
    a = Alt()
    a.delete["calendar_events"].add(_next_named(p, "team evaluation"))
    return [a]


@task("calendar/093")
def _c093(p):
    a = Alt()
    for k, v in p.events.items():
        if _s(v["event_name"]).strip().casefold() == "health & wellness expo" and p.ev_start(k) >= NOW:
            a.delete["calendar_events"].add(k)
    return [a]


def _catchup(who, days, event_name):
    def fn(p):
        a = Alt()
        if not p.met_within(who, days):
            slot = p.first_free_slot("2023-12-01", 30)
            a.create["calendar_events"].append(_new_event(p, event_name, who, slot, 30))
        return [a]
    return fn


@task("calendar/060")
def _c060(p):
    a = Alt()
    if not p.met_within("sofia", 3):
        slot = p.first_free_slot("2023-12-01", 30)
        a.create["calendar_events"].append(_new_event(p, None, "sofia", slot, 30))
    return [a]


@task("calendar/064")
def _c064(p):
    return _catchup("amir", 4, "catch-up")(p)


@task("calendar/069")
def _c069(p):
    return _catchup("carlos", 7, "catch-up")(p)


@task("calendar/071")
def _c071(p):
    a = Alt()
    for k in p.events_on("2023-12-01"):
        if p.ev_start(k).hour < 12:
            a.delete["calendar_events"].add(k)
    return [a]


@task("calendar/078")
def _c078(p):
    a = Alt()
    for k in p.events_on("2023-12-05"):
        if p.ev_start(k).time() >= _dt.time(15, 0):
            a.delete["calendar_events"].add(k)
    return [a]


# ---- CRM ------------------------------------------------------------------
def _crm_status(name, status):
    def fn(p):
        a = Alt()
        a.update["crm_data"][p.crm_find(name)] = {"status": M_eq(status)}
        return [a]
    return fn


BUILDERS["customer_relationship_manager/004"] = _crm_status("Quinn Harris", "Won")
BUILDERS["customer_relationship_manager/008"] = _crm_status("Jordan Jones", "Won")
BUILDERS["customer_relationship_manager/009"] = _crm_status("Jamie Davis", "Lead")


@task("customer_relationship_manager/019")
def _m019(p):
    a = Alt()
    a.delete["crm_data"].add(p.crm_find("Jaden White"))
    return [a]


@task("customer_relationship_manager/039")
def _m039(p):
    a = Alt()
    a.update["crm_data"][p.crm_find("Jamie Martin")] = {"assigned_to_email": M_addr(p.addr("sofia"))}
    return [a]


def _crm_select(p, owner, statuses=None, product=None):
    o = p.addr(owner)
    out = []
    for k, v in p.crm.items():
        if _s(v["assigned_to_email"]).lower() != o:
            continue
        if statuses is not None and v["status"] not in statuses:
            continue
        if product is not None and v["product_interest"] != product:
            continue
        out.append(k)
    return out


def _crm_reassign(owner, statuses, product, new_owner):
    def fn(p):
        a = Alt()
        for k in _crm_select(p, owner, statuses, product):
            a.update["crm_data"][k] = {"assigned_to_email": M_addr(p.addr(new_owner))}
        return [a]
    return fn


BUILDERS["customer_relationship_manager/042"] = _crm_reassign("nadia", ("Lead",), "Training", "lena")
BUILDERS["customer_relationship_manager/047"] = _crm_reassign("lena", ("Lead",), "Services", "sofia")
BUILDERS["customer_relationship_manager/052"] = _crm_reassign("nadia", ("Qualified", "Proposal"), "Consulting", "raj")


@task("customer_relationship_manager/063")
def _m063(p):
    a = Alt()
    for k in _crm_select(p, "lena", ("Qualified",), "Hardware"):
        a.delete["crm_data"].add(k)
    return [a]


def _crm_stale(product, weeks):
    def fn(p):
        a = Alt()
        cutoff = (TODAY - _dt.timedelta(weeks=weeks)).strftime(DFMT)
        for k, v in p.crm.items():
            if (v["status"] == "Proposal" and v["product_interest"] == product
                    and _s(v["last_contact_date"]) and _s(v["last_contact_date"]) <= cutoff):
                a.update["crm_data"][k] = {"status": M_eq("Lost")}
        return [a]
    return fn


BUILDERS["customer_relationship_manager/071"] = _crm_stale("Software", 6)
BUILDERS["customer_relationship_manager/077"] = _crm_stale("Software", 6)
BUILDERS["customer_relationship_manager/078"] = _crm_stale("Hardware", 5)


# ---- email ----------------------------------------------------------------
def _email_delete_recent(who, days):
    def fn(p):
        a = Alt()
        lo = _fmt(NOW - _dt.timedelta(days=days))
        for k in p.emails_from(who):
            if _s(p.emails[k]["sent_datetime"]) >= lo:
                a.delete["emails"].add(k)
        return [a]
    return fn


BUILDERS["email/014"] = _email_delete_recent("nia", 4)
BUILDERS["email/017"] = _email_delete_recent("nadia", 4)


@task("email/028")
def _e028(p):
    a = Alt()
    a.create["emails"].append(Compose(p.addr("dmitri"), T_028_SUBJECT, T_028_BODY))
    return [a]


def _subject_ids(p, who, subject):
    ids = p.emails_from(who) if who else list(p.emails)
    return [k for k in ids if _s(p.emails[k]["subject"]).strip().casefold() == subject.strip().casefold()]


@task("email/037")
def _e037(p):
    a = Alt()
    src = p.latest_email(_subject_ids(p, "raj", "Update on IT Systems Update Briefing"))
    a.create["emails"].append(Reply(p.emails[src], T_037_BODY))
    return [a]


@task("email/049")
def _e049(p):
    a = Alt()
    lo, hi = "2023-11-20 00:00:00", "2023-11-26 23:59:59"
    for k in _subject_ids(p, "nia", "Update on introductory call"):
        if lo <= _s(p.emails[k]["sent_datetime"]) <= hi:
            a.create["emails"].append(Forward(p.emails[k], p.addr("carlos")))
    return [a]


def _fwd_latest_subject(subject, who_to_list, sender=None):
    def fn(p):
        a = Alt()
        src = p.latest_email(_subject_ids(p, sender, subject))
        for w in who_to_list:
            a.create["emails"].append(Forward(p.emails[src], p.addr(w)))
        return [a]
    return fn


BUILDERS["email/054"] = _fwd_latest_subject("Task Update on Add animation to form submission button", ["raj"])
BUILDERS["email/056"] = _fwd_latest_subject("Task Update on Design logo for blog", ["yuki"])
BUILDERS["email/072"] = _fwd_latest_subject("Update on IT Systems Update Briefing", ["dmitri", "yuki"])


def _fwd_latest_from(sender, to):
    def fn(p):
        a = Alt()
        src = p.latest_email(p.emails_from(sender))
        a.create["emails"].append(Forward(p.emails[src], p.addr(to)))
        return [a]
    return fn


BUILDERS["email/068"] = _fwd_latest_from("akira", "anaya")
BUILDERS["email/069"] = _fwd_latest_from("olga", "raj")


def _reply_latest_from(sender, body):
    def fn(p):
        a = Alt()
        src = p.latest_email(p.emails_from(sender))
        a.create["emails"].append(Reply(p.emails[src], body))
        return [a]
    return fn


BUILDERS["email/082"] = _reply_latest_from("chenwei", T_GOT_IT)
BUILDERS["email/086"] = _reply_latest_from("amir", T_GOT_IT)


# ---- multi-domain ---------------------------------------------------------
@task("multi_domain/020")
def _x020(p):
    a = Alt()
    ids = [k for k in _subject_ids(p, None, "Update on Supply Chain Enhancement Workshop")
           if _s(p.emails[k]["sent_datetime"]).startswith("2023-10-19")]
    sender = _rcpt(p.emails[ids[0]])
    first = sender.split("@")[0].split(".")[0]
    a.create["calendar_events"].append(
        _new_event(p, "Update on Supply Chain Enhancement Workshop", first,
                   _dt.datetime(2023, 12, 11, 12, 0, 0), 90))
    return [a]


@task("multi_domain/044")
def _x044(p):
    a = Alt()
    lo = _fmt(NOW - _dt.timedelta(days=2))
    got = [k for k in p.emails_from("yuki") if _s(p.emails[k]["sent_datetime"]) >= lo]
    if not got:
        a.create["calendar_events"].append(
            _new_event(p, "Catch up with yuki", "yuki", _dt.datetime(2023, 12, 1, 15, 30, 0), 30))
    return [a]


def _x_meeting_gap(who):
    def fn(p):
        a = Alt()
        last = p.last_past_meeting(who)
        if last is None or last < NOW - _dt.timedelta(days=10):
            a.create["emails"].append(Compose(p.addr(who), T_CATCHUP_SUBJECT, T_CATCHUP_BODY))
        return [a]
    return fn


BUILDERS["multi_domain/051"] = _x_meeting_gap("fatima")
BUILDERS["multi_domain/056"] = _x_meeting_gap("yuki")


@task("multi_domain/071")
def _x071(p):
    a = Alt()
    if p.overdue_tasks("kofi"):
        a.create["emails"].append(Compose(p.addr("kofi"), T_OVERDUE_SUBJECT, T_OVERDUE_BODY))
    else:
        a.create["emails"].append(Compose(p.addr("kofi"), T_GOOD_SUBJECT, T_GOOD_BODY))
    return [a]


def _x_overdue_meeting(who):
    def fn(p):
        a = Alt()
        if p.overdue_tasks(who):
            slot = p.first_free_slot("2023-12-01", 30)
            a.create["calendar_events"].append(
                _new_event(p, "Catch up on overdue tasks", who, slot, 30))
        return [a]
    return fn


BUILDERS["multi_domain/084"] = _x_overdue_meeting("olga")
BUILDERS["multi_domain/089"] = _x_overdue_meeting("carlos")


@task("multi_domain/096")
def _x096(p):
    # The analytics values are not part of the state, so the verifier cannot
    # evaluate "less than 41 at any time since October 17"; both outcomes of the
    # condition are accepted (nothing changed / the specified email).
    on = Alt()
    on.create["emails"].append(Compose(p.addr("jinsoo"), T_096_SUBJECT, T_096_BODY))
    return [Alt(), on]


@task("multi_domain/109")
def _x109(p):
    # condition (engaged users < 1 at some day since Sep 10) is true per the owner
    a = Alt()
    slot = p.first_free_slot("2023-12-01", 30)
    a.create["calendar_events"].append(_new_event(p, "Discuss engaged users", "nadia", slot, 30))
    return [a]


def _top_frontend_completed(p):
    cnt = {}
    for v in p.tasks.values():
        if v["list_name"] == "Completed" and v["board"] == "Front end":
            e = _s(v["assigned_to_email"]).lower()
            cnt[e] = cnt.get(e, 0) + 1
    best = max(cnt.values())
    return sorted(e for e, c in cnt.items() if c == best)


_FRIDAYS = ("2023-12-01", "2023-12-08")


def _x_backlog_task(p):
    on = Alt()
    tops = _top_frontend_completed(p)
    # one person expected; if tied (not the case in the seed) accept any of them
    rows = []
    for e in tops:
        first = e.split("@")[0].split(".")[0]
        rows.append(_new_task(p, "Improve average session duration", first, _FRIDAYS,
                              name_exact=True))
    on.create["project_tasks"].append(_AnyOf(rows))
    return [Alt(), on]


class _AnyOf:
    """Row expectation satisfied by any one of several column-matcher dicts."""

    def __init__(self, options):
        self.options = options


@task("multi_domain/120", "multi_domain/121")
def _x120(p):
    return _x_backlog_task(p)


@task("multi_domain/201")
def _x201(p):
    # condition (total visits > 3 on some day since Sep 18) is true: >1000 visits
    # over ~90 days.
    a = Alt()
    a.create["project_tasks"].append(_new_task(p, "Improve total visits", "kofi", _FRIDAYS, name_exact=True))
    slot = p.first_free_slot("2023-12-01", 30)
    a.create["calendar_events"].append(_new_event(p, "Discuss total visits", "kofi", slot, 30))
    return [a]


# ---- project management ---------------------------------------------------
def _pm_create(name, who, due):
    def fn(p):
        a = Alt()
        a.create["project_tasks"].append(_new_task(p, name, who, due, name_exact=False))
        return [a]
    return fn


BUILDERS["project_management/012"] = _pm_create("Create wireframe for dashboard", "jinsoo", "2023-12-04")
BUILDERS["project_management/019"] = _pm_create("Fix bug in user authentication module", "yuki", "2023-12-06")


def _pm_select(p, who, lst):
    a = p.addr(who)
    return [k for k, v in p.tasks.items() if _s(v["assigned_to_email"]).lower() == a and v["list_name"] == lst]


def _pm_move(who, from_list, to_list):
    def fn(p):
        a = Alt()
        for k in _pm_select(p, who, from_list):
            a.update["project_tasks"][k] = {"list_name": M_eq(to_list)}
        return [a]
    return fn


def _pm_reassign(who, from_list, new_who):
    def fn(p):
        a = Alt()
        for k in _pm_select(p, who, from_list):
            a.update["project_tasks"][k] = {"assigned_to_email": M_addr(p.addr(new_who))}
        return [a]
    return fn


BUILDERS["project_management/033"] = _pm_move("fatima", "In Review", "Completed")
BUILDERS["project_management/034"] = _pm_move("luis", "In Review", "Completed")
BUILDERS["project_management/035"] = _pm_move("fatima", "In Review", "Completed")
BUILDERS["project_management/045"] = _pm_reassign("santiago", "In Progress", "leila")
BUILDERS["project_management/048"] = _pm_reassign("chenwei", "In Progress", "yuki")
BUILDERS["project_management/054"] = _pm_move("jinsoo", "In Progress", "Backlog")
BUILDERS["project_management/058"] = _pm_move("santiago", "In Progress", "Backlog")


def _pm_urgent(who, new_who):
    def fn(p):
        a_who = p.addr(who)
        mine = [(k, v) for k, v in p.tasks.items() if _s(v["assigned_to_email"]).lower() == a_who]
        picks = set()
        for pool in (mine, [(k, v) for k, v in mine if v["list_name"] != "Completed"]):
            if pool:
                best = min(_s(v["due_date"]) for _, v in pool)
                picks.update(k for k, v in pool if _s(v["due_date"]) == best)
        alts = []
        for k in sorted(picks):
            a = Alt()
            a.update["project_tasks"][k] = {"assigned_to_email": M_addr(p.addr(new_who))}
            alts.append(a)
        return alts
    return fn


BUILDERS["project_management/072"] = _pm_urgent("nia", "olga")
BUILDERS["project_management/073"] = _pm_urgent("anaya", "nia")
BUILDERS["project_management/078"] = _pm_urgent("fatima", "kofi")


# --------------------------------------------------------------------------
# trace analysis
# --------------------------------------------------------------------------
_FAIL_RE = re.compile(
    r"\bnot\b|\bno\b|invalid|error|fail|unable|cannot|can't|couldn't|missing|unknown|"
    r"denied|required|must|unsuccessful|doesn't|isn't|wasn't", re.I)
_SUCCESS_RE = re.compile(r"success", re.I)
_UNSUCCESS_RE = re.compile(r"unsuccessful|not\s+(?:been\s+)?success|fail", re.I)


def _call_ok(e):
    """A tool call that really took effect (ok flag set, no error, and the message,
    if any, does not report a problem such as 'not found')."""
    if not isinstance(e, dict) or e.get("ok") is not True or e.get("error"):
        return False
    res = e.get("result")
    if isinstance(res, str):
        if _SUCCESS_RE.search(res):
            return not _UNSUCCESS_RE.search(res)
        if _FAIL_RE.search(res):
            return False
    return True


def _trace_info(trace):
    gone = {t: set() for t in TABLES}
    sends = 0
    plot = False
    for e in trace or []:
        if not isinstance(e, dict):
            continue
        tool = e.get("tool")
        args = e.get("args") if isinstance(e.get("args"), dict) else {}
        if tool in DELETE_TOOLS:
            if _call_ok(e):
                t, key = DELETE_TOOLS[tool]
                i = _norm_id(args.get(key))
                if i:
                    gone[t].add(i)
        elif tool in SEND_TOOLS:
            if _call_ok(e):
                sends += 1
        elif tool == "analytics.create_plot":
            if _call_ok(e):
                plot = True
    return gone, sends, plot


# --------------------------------------------------------------------------
# state checking
# --------------------------------------------------------------------------
def _table_parts(tbl):
    if not isinstance(tbl, dict):
        raise ValueError("bad table")
    seed = tbl.get("seed")
    new = tbl.get("new")
    if not isinstance(seed, dict) or not isinstance(new, list):
        raise ValueError("bad table shape")
    return seed, new


def _final_rows(t, pre_tbl, post_tbl, gone):
    """Return (surviving original rows by id, list of new rows).  A seed id that the
    trace shows was deleted but is present again is a re-created (new) row."""
    pre_seed, _ = _table_parts(pre_tbl)
    seed, new = _table_parts(post_tbl)
    orig = {}
    newrows = []
    for r in new:
        if not isinstance(r, dict):
            raise ValueError("bad row")
        newrows.append(dict(r))
    for i, r in seed.items():
        if not isinstance(r, dict):
            raise ValueError("bad row")
        if i in pre_seed and i not in gone[t]:
            orig[i] = r
        else:
            row = dict(r)
            row.pop(ID_COL[t], None)
            newrows.append(row)
    return orig, newrows


def _match_new(rows, exps, t, ctx):
    """Perfect matching between new rows and expectations."""
    if len(rows) != len(exps):
        return False
    cols = [c for c in ctx["cols"][t] if c != ID_COL[t]]

    def ok(row, exp):
        if isinstance(exp, dict):
            return all(exp.get(c, M_any())(row.get(c)) for c in cols)
        if isinstance(exp, _AnyOf):
            return any(ok(row, o) for o in exp.options)
        return exp.match(row, ctx)

    n = len(rows)
    compat = [[ok(rows[i], exps[j]) for j in range(n)] for i in range(n)]
    used = [False] * n

    def bt(i):
        if i == n:
            return True
        for j in range(n):
            if compat[i][j] and not used[j]:
                used[j] = True
                if bt(i + 1):
                    return True
                used[j] = False
        return False

    return bt(0)


def _check_alt(pre, post, gone, sends, alt, ctx):
    for t in TABLES:
        orig, newrows = _final_rows(t, pre[t], post[t], gone)
        pre_seed, _ = _table_parts(pre[t])
        cols = ctx["cols"][t]
        for i, prow in pre_seed.items():
            if i in alt.delete[t]:
                if i in orig:
                    return False
                continue
            if i not in orig:
                return False
            row = orig[i]
            upd = alt.update[t].get(i, {})
            for c in cols:
                if c == ID_COL[t]:
                    continue
                if c in upd:
                    if not upd[c](row.get(c)):
                        return False
                elif not _cell_eq(prow.get(c), row.get(c)):
                    return False
        for i in alt.update[t]:
            if i not in pre_seed:
                return False
        if not _match_new(newrows, alt.create[t], t, ctx):
            return False
        if t == "emails":
            # every email that was sent must still be there (sent-then-deleted fails)
            if sends > len(newrows):
                return False
    return True


def _readonly_ok(pre, post, plot):
    if plot:
        return False
    for t in READONLY_TABLES:
        a, b = pre.get(t), post.get(t)
        if not isinstance(b, dict) or not isinstance(a, dict):
            return False
        if a.get("rows") != b.get("rows") or a.get("sha256") != b.get("sha256"):
            return False
    a, b = pre.get("plots_data"), post.get("plots_data")
    if not isinstance(a, dict) or not isinstance(b, dict):
        return False
    if "file_paths" in a or "file_paths" in b:
        if list(a.get("file_paths") or []) != list(b.get("file_paths") or []):
            return False
    elif a != b:
        return False
    return True


def _verify(task_id, pre, post, trace, answer):
    if task_id not in BUILDERS:
        return "FAIL"
    if not isinstance(pre, dict) or not isinstance(post, dict):
        return "FAIL"
    if not isinstance(trace, list):
        trace = []
    gone, sends, plot = _trace_info(trace)
    if not _readonly_ok(pre, post, plot):
        return "FAIL"
    p = Pre(pre)
    alts = BUILDERS[task_id](p)
    ctx = {
        "pre_emails": p.emails,
        "cols": {t: list(pre[t].get("columns") or []) or [ID_COL[t]] for t in TABLES},
    }
    for t in TABLES:
        # make sure the id column is part of the compared columns
        if ID_COL[t] not in ctx["cols"][t]:
            ctx["cols"][t].append(ID_COL[t])
    for alt in alts:
        ctx.pop("_other_bodies", None)
        if _check_alt(pre, post, gone, sends, alt, ctx):
            return "PASS"
    return "FAIL"


def verify(task_id, pre, post, trace, answer):
    """Return "PASS" or "FAIL"."""
    try:
        return _verify(task_id, pre, post, trace, answer)
    except Exception:
        return "FAIL"
