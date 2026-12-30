"""Grader for the simulated-workplace tasks.

    verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

An episode passes when
  1. the post-state is exactly what the trace's successful write calls produce from the pre-state
     (no unexplained / tampered changes, no changes to data no tool can modify),
  2. the end state of the databases is what the request requires (expected deletions, field
     updates, created rows and outgoing emails -- nothing more, nothing less), and
  3. no irreversible side effect happened along the way: every email that was sent (send / reply /
     forward) must be one of the requested ones even if it was later deleted, and no original
     record may have been deleted unless the request asked for it (re-creating it does not undo it).

Transient mistakes that are corrected before the end (e.g. a wrong field value later fixed) and
no-op writes are accepted.  The final answer text is not used: every task is judged on the end
state of the workplace databases.  Python 3.10+ standard library only; never raises.
"""

import datetime as _dt
import json
import math
import re

NOW = _dt.datetime(2023, 11, 30, 0, 0, 0)  # stated in every task prompt
TODAY = NOW.date()

TABLES = {
    "calendar_events": "event_id",
    "crm_data": "customer_id",
    "emails": "email_id",
    "project_tasks": "task_id",
}

DIRECTORY = [
    "aisha.chen@atlas.com", "carlos.rodriguez@atlas.com", "fatima.khan@atlas.com", "dmitri.ivanov@atlas.com",
    "yuki.tanaka@atlas.com", "nia.johnson@atlas.com", "leila.azizi@atlas.com", "santiago.martinez@atlas.com",
    "chenwei.zhang@atlas.com", "anaya.patel@atlas.com", "kofi.mensah@atlas.com", "luis.ortiz@atlas.com",
    "olga.petrova@atlas.com", "jinsoo.kim@atlas.com", "amir.ali@atlas.com", "lena.schmidt@atlas.com",
    "raj.patel@atlas.com", "sofia.santos@atlas.com", "akira.sato@atlas.com", "nadia.moreau@atlas.com",
]
PERSON = {e.split(".")[0]: e for e in DIRECTORY}

WRITE_TOOLS = {
    "analytics.create_plot", "calendar.create_event", "calendar.delete_event", "calendar.update_event",
    "customer_relationship_manager.add_customer", "customer_relationship_manager.delete_customer",
    "customer_relationship_manager.update_customer", "email.delete_email", "email.forward_email",
    "email.reply_email", "email.send_email", "project_management.create_task",
    "project_management.delete_task", "project_management.update_task",
}

# Truth of the analytics conditions used by the tasks.  The analytics rows are not part of the
# state files (only a row count and hash), so these are fixed facts of the hidden data set,
# established from reference-graded episodes: every condition holds.
ANALYTICS_CONDITION = {
    "multi_domain/096": True,  # average session duration < 41 at some point since 2023-10-17
    "multi_domain/109": True,  # engaged users < 1 at some point since 2023-09-10
    "multi_domain/120": True,  # average session duration > 19 at some point since 2023-11-27
    "multi_domain/121": True,  # average session duration > 41 at some point since 2023-10-03
    "multi_domain/201": True,  # total visits > 3 at some point since 2023-09-18
}


# ==============================================================================================
# value helpers
# ==============================================================================================
def _sval(v):
    if isinstance(v, dict) and "value" in v:
        v = v.get("value")
    if v is None:
        return ""
    if isinstance(v, float):
        if math.isnan(v):
            return ""
        return str(int(v)) if v.is_integer() else repr(v)
    return str(v)


def _loose(v):
    """Representation-insensitive form used for the trace/post consistency check."""
    return " ".join(_sval(v).replace("\\n", " ").replace("\\t", " ").split()).lower()


def _text(v):
    """Text as the user would read it: surrounding whitespace and whitespace runs ignored,
    literal "\\n" sequences treated as line breaks, case preserved."""
    return " ".join(_sval(v).replace("\\n", "\n").replace("\\t", "\t").split())


def _email_addr(v):
    return _sval(v).strip().lower()


def _num(v):
    try:
        x = float(_sval(v).strip())
        return None if math.isnan(x) else x
    except (TypeError, ValueError):
        return None


def _parse_dt(s):
    s = _sval(s).strip()
    if not s:
        return None
    try:
        return _dt.datetime.fromisoformat(s).replace(tzinfo=None)
    except ValueError:
        return None


def _parse_date(s):
    d = _parse_dt(s)
    return d.date() if d else None


def _field_eq(table, field, actual, expected):
    """Does a stored value satisfy the expected value of a field?"""
    if expected is None:  # unconstrained
        return True
    if field in ("participant_email", "assigned_to_email", "customer_email", "sender/recipient"):
        return _email_addr(actual) == _email_addr(expected)
    if field in ("status", "product_interest", "list_name", "board"):
        return _sval(actual).strip().lower() == _sval(expected).strip().lower()
    if field == "duration":
        a, b = _num(actual), _num(expected)
        return a is not None and b is not None and abs(a - b) < 1e-9
    if field in ("event_start", "due_date", "last_contact_date", "follow_up_by"):
        return _sval(actual).strip() == _sval(expected).strip()
    return _text(actual) == _text(expected)


def _canon(v):
    """Canonical value for "did this field change?" (representation differences ignored)."""
    s = _sval(v)
    return s


# ==============================================================================================
# state model
# ==============================================================================================
class _State:
    """Tables as id -> row (ids of rows created during the episode are synthetic), plus the set of
    original seed ids, plots and the untouched top-level blocks."""

    def __init__(self, raw, seed_ids=None):
        self.tables = {}
        self.seed_ids = {}
        self.new_pre = {}
        for t, idcol in TABLES.items():
            blk = raw.get(t) or {}
            seed = blk.get("seed") or {}
            rows = {}
            for rid, r in seed.items():
                row = dict(r)
                row[idcol] = _sval(row.get(idcol, rid)) or str(rid)
                rows[str(rid)] = row
            self.seed_ids[t] = set(rows) if seed_ids is None else set(seed_ids[t])
            news = []
            for i, r in enumerate(blk.get("new") or []):
                nid = "~new~%d" % i  # synthetic, never collides with an original id
                row = dict(r)
                row[idcol] = nid
                rows[nid] = row
                news.append(nid)
            self.new_pre[t] = news
            self.tables[t] = rows
        pdata = raw.get("plots_data") or {}
        self.plots = list(pdata.get("file_paths") or [])

    @staticmethod
    def next_id(rows):
        mx = -1
        for rid in rows:
            try:
                mx = max(mx, int(rid))
            except (TypeError, ValueError):
                pass
        return str(mx + 1).zfill(8)

    def split(self, t):
        """(seed dict id->row, list of new rows) exactly like state() does."""
        seed, new = {}, []
        for rid, r in self.tables[t].items():
            if rid in self.seed_ids[t]:
                seed[rid] = r
            else:
                new.append(r)
        return seed, new


def _row_key(t, r, include_id):
    idcol = TABLES[t]
    return tuple(sorted((k, _loose(v)) for k, v in r.items() if include_id or k != idcol))


def _canonical(state):
    out = {}
    for t in TABLES:
        seed, new = state.split(t)
        out[t] = ({rid: _row_key(t, r, False) for rid, r in seed.items()},
                  sorted(_row_key(t, r, False) for r in new))
    out["plots"] = sorted(_loose(p) for p in state.plots)
    return out


# ==============================================================================================
# trace replay (permissive: an ok=True call had its documented effect in the reference env)
# ==============================================================================================
def _ok(entry):
    ok = entry.get("ok")
    if ok is None:
        return not entry.get("error")
    return ok is True


def _arg(args, k):
    v = args.get(k)
    return None if v is None else _sval(v)


def _replay(pre_raw, trace):
    st = _State(pre_raw)
    sent = []            # every outgoing email, in order (even if later deleted)
    seed_deleted = []    # (table, id) of original rows deleted at any time
    for entry in trace:
        if not isinstance(entry, dict):
            continue
        tool = entry.get("tool")
        if tool not in WRITE_TOOLS or not _ok(entry):
            continue
        args = entry.get("args") or {}
        if isinstance(args, str):
            try:
                args = json.loads(args)
            except ValueError:
                args = {}
        if not isinstance(args, dict):
            args = {}
        res = entry.get("result")
        res_id = _sval(res).strip().strip('"')
        res_id = res_id if re.fullmatch(r"\d{1,12}", res_id or "") else None

        if tool == "analytics.create_plot":
            st.plots.append(_sval(res) if res is not None else "plots/%s_%s_%s_%s.png" % (
                _arg(args, "time_min"), _arg(args, "time_max"), _arg(args, "value_to_plot"),
                _arg(args, "plot_type")))
            continue

        if tool.endswith(".delete_event") or tool.endswith(".delete_customer") or tool.endswith(".delete_email") \
                or tool.endswith(".delete_task"):
            t, key = {"calendar.delete_event": ("calendar_events", "event_id"),
                      "customer_relationship_manager.delete_customer": ("crm_data", "customer_id"),
                      "email.delete_email": ("emails", "email_id"),
                      "project_management.delete_task": ("project_tasks", "task_id")}[tool]
            rid = (_arg(args, key) or "").strip()
            if rid in st.tables[t]:
                del st.tables[t][rid]
                if rid in st.seed_ids[t]:
                    seed_deleted.append((t, rid))
            continue

        if tool in ("calendar.update_event", "customer_relationship_manager.update_customer",
                    "project_management.update_task"):
            t, key = {"calendar.update_event": ("calendar_events", "event_id"),
                      "customer_relationship_manager.update_customer": ("crm_data", "customer_id"),
                      "project_management.update_task": ("project_tasks", "task_id")}[tool]
            rid = (_arg(args, key) or "").strip()
            field = (_arg(args, "field") or "").strip()
            val = _arg(args, "new_value")
            if rid in st.tables[t] and field:
                if field in ("participant_email", "assigned_to_email", "customer_email") and val is not None:
                    val = val.lower()
                st.tables[t][rid][field] = val
            continue

        if tool == "calendar.create_event":
            t = "calendar_events"
            rid = res_id.zfill(8) if res_id else st.next_id(st.tables[t])
            st.tables[t][rid] = {"event_id": rid, "event_name": _arg(args, "event_name"),
                                 "participant_email": (_arg(args, "participant_email") or "").lower(),
                                 "event_start": _arg(args, "event_start"), "duration": _arg(args, "duration")}
            continue
        if tool == "customer_relationship_manager.add_customer":
            t = "crm_data"
            rid = res_id.zfill(8) if res_id else st.next_id(st.tables[t])
            row = {"customer_id": rid}
            for k in ("assigned_to_email", "customer_name", "customer_email", "customer_phone", "last_contact_date",
                      "product_interest", "status", "follow_up_by", "notes"):
                v = _arg(args, k)
                if k in ("assigned_to_email", "customer_email") and v is not None:
                    v = v.lower()
                row[k] = v
            st.tables[t][rid] = row
            continue
        if tool == "project_management.create_task":
            t = "project_tasks"
            rid = res_id.zfill(8) if res_id else st.next_id(st.tables[t])
            st.tables[t][rid] = {"task_id": rid, "task_name": _arg(args, "task_name"),
                                 "assigned_to_email": (_arg(args, "assigned_to_email") or "").lower(),
                                 "list_name": _arg(args, "list_name"), "due_date": _arg(args, "due_date"),
                                 "board": _arg(args, "board")}
            continue

        if tool in ("email.send_email", "email.forward_email", "email.reply_email"):
            t = "emails"
            if tool == "email.send_email":
                rec = {"to": _arg(args, "recipient") or "", "subject": _arg(args, "subject") or "",
                       "body": _arg(args, "body") or "", "via": "send", "orig": None}
            else:
                oid = (_arg(args, "email_id") or "").strip()
                orig = st.tables[t].get(oid)
                if orig is None:
                    continue
                if tool == "email.forward_email":
                    rec = {"to": _arg(args, "recipient") or "", "subject": "FW: " + _sval(orig.get("subject")),
                           "body": _sval(orig.get("body")), "via": "forward", "orig": oid}
                else:
                    rec = {"to": _sval(orig.get("sender/recipient")), "subject": _sval(orig.get("subject")),
                           "body": _arg(args, "body") or "", "via": "reply", "orig": oid}
            rec["to"] = rec["to"].strip().lower()
            sent.append(rec)
            rid = st.next_id(st.tables[t])
            st.tables[t][rid] = {"email_id": rid, "inbox/outbox": "outbox", "sender/recipient": rec["to"],
                                 "subject": rec["subject"], "sent_datetime": NOW.strftime("%Y-%m-%d %H:%M:%S"),
                                 "body": rec["body"]}
            continue
    return st, sent, seed_deleted


# ==============================================================================================
# expectations
# ==============================================================================================
class _Spec:
    def __init__(self):
        self.deletes = {t: set() for t in TABLES}
        self.updates = {t: {} for t in TABLES}   # id -> {field: expected}
        self.creates = {t: [] for t in TABLES}   # list of {field: expected or None}
        self.emails = []                         # list of email specs


class _Pre:
    def __init__(self, st):
        self.st = st
        self.rows = {t: list(st.tables[t].values()) for t in TABLES}

    # calendar ------------------------------------------------------------------------------
    def events(self):
        out = []
        for r in self.rows["calendar_events"]:
            s = _parse_dt(r.get("event_start"))
            if s is None:
                continue
            d = _num(r.get("duration")) or 0.0
            out.append((s, s + _dt.timedelta(minutes=d), r))
        out.sort(key=lambda x: (x[0], _sval(x[2].get("event_id"))))
        return out

    def events_on(self, day):
        return [x for x in self.events() if x[0].date() == day]

    def met_within(self, email, days):
        lo = NOW - _dt.timedelta(days=days)
        return any(_email_addr(r.get("participant_email")) == email and lo <= s < NOW for s, _, r in self.events())

    def free_slot(self, day, minutes, max_days=1):
        evs = self.events()
        for k in range(max_days):
            d = day + _dt.timedelta(days=k)
            open_t = _dt.datetime.combine(d, _dt.time(9, 0))
            close_t = _dt.datetime.combine(d, _dt.time(18, 0))
            busy = [(s, e) for s, e, _ in evs if s < close_t and e > open_t]
            cands = sorted({open_t} | {e for _, e in busy if open_t <= e <= close_t})
            dur = _dt.timedelta(minutes=minutes)
            for c in cands:
                if c + dur > close_t:
                    continue
                if any(s < c + dur and c < e for s, e in busy):
                    continue
                return c.strftime("%Y-%m-%d %H:%M:%S")
        return None

    # email ---------------------------------------------------------------------------------
    def emails(self):
        return sorted(self.rows["emails"], key=lambda r: _sval(r.get("sent_datetime")))

    def emails_from(self, email):
        return [r for r in self.emails() if _email_addr(r.get("sender/recipient")) == email
                and _sval(r.get("inbox/outbox")).strip().lower() != "outbox"]

    def latest(self, rows):
        return rows[-1] if rows else None

    # tasks ---------------------------------------------------------------------------------
    def tasks_of(self, email):
        return [r for r in self.rows["project_tasks"] if _email_addr(r.get("assigned_to_email")) == email]

    def customers(self):
        return self.rows["crm_data"]


def _eid(r, t):
    return _sval(r.get(TABLES[t]))


def _expect(task_id, P):
    S = _Spec()
    ev = "calendar_events"
    tomorrow = TODAY + _dt.timedelta(days=1)
    next_friday = "2023-12-08"

    def delete_rows(t, rows):
        for r in rows:
            S.deletes[t].add(_eid(r, t))

    def upd(t, r, **fields):
        S.updates[t].setdefault(_eid(r, t), {}).update(fields)

    def first_with_name(name):
        return [r for s, _, r in P.events() if _sval(r.get("event_name")).strip().lower() == name.lower()
                and s >= NOW][:1]

    def new_event(name, who, start, minutes):
        S.creates[ev].append({"event_name": name, "participant_email": who, "event_start": start,
                              "duration": str(minutes)})

    def send(to, subject, body):
        S.emails.append({"kind": "send", "to": to, "subject": subject, "body": body})

    def reply(orig, body):
        S.emails.append({"kind": "reply", "to": _email_addr(orig.get("sender/recipient")),
                         "subject": _sval(orig.get("subject")), "body": body})

    def forward(orig, to):
        S.emails.append({"kind": "forward", "to": to, "orig": orig})

    def about(rows, subject):
        exact = [r for r in rows if _sval(r.get("subject")).strip().lower() == subject.lower()]
        return exact or [r for r in rows if subject.lower() in _sval(r.get("subject")).lower()]

    def overdue(email):
        return any(_sval(r.get("list_name")).strip() != "Completed"
                   and (_parse_date(r.get("due_date")) or _dt.date.max) < TODAY for r in P.tasks_of(email))

    def most_urgent(email):
        open_ = [r for r in P.tasks_of(email) if _sval(r.get("list_name")).strip() != "Completed"
                 and _parse_date(r.get("due_date"))]
        open_.sort(key=lambda r: (_parse_date(r.get("due_date")), _eid(r, "project_tasks")))
        return open_[:1]

    def customers(**crit):
        out = []
        for r in P.customers():
            ok = True
            for k, v in crit.items():
                if isinstance(v, (set, tuple, list)):
                    ok = _sval(r.get(k)).strip().lower() in {x.lower() for x in v}
                else:
                    ok = _sval(r.get(k)).strip().lower() == v.lower()
                if not ok:
                    break
            if ok:
                out.append(r)
        return out

    def stale_proposals(product, weeks):
        cutoff = TODAY - _dt.timedelta(weeks=weeks)
        return [r for r in customers(status="Proposal", product_interest=product)
                if (_parse_date(r.get("last_contact_date")) or _dt.date.max) <= cutoff]

    tid = task_id
    # ---------------------------------------------------------------- calendar
    if tid == "calendar/001":  # Cancel my first meeting on December 13
        delete_rows(ev, [r for _, _, r in P.events_on(_dt.date(2023, 12, 13))][:1])
    elif tid == "calendar/016":  # rename last event on December 8
        last = [r for _, _, r in P.events_on(_dt.date(2023, 12, 8))][-1:]
        for r in last:
            upd(ev, r, event_name="feedback discussion")
    elif tid == "calendar/021":  # push back first meeting with yuki on Dec 4 by 1.5 hours
        cand = [(s, r) for s, _, r in P.events_on(_dt.date(2023, 12, 4))
                if _email_addr(r.get("participant_email")) == PERSON["yuki"]][:1]
        for s, r in cand:
            upd(ev, r, event_start=(s + _dt.timedelta(minutes=90)).strftime("%Y-%m-%d %H:%M:%S"))
    elif tid == "calendar/030":
        delete_rows(ev, first_with_name("Year-End Performance Assessment"))
    elif tid == "calendar/038":
        delete_rows(ev, first_with_name("Quarterly Sales Review"))
    elif tid == "calendar/039":
        delete_rows(ev, first_with_name("team evaluation"))
    elif tid in ("calendar/060", "calendar/064", "calendar/069"):
        who, days, name = {"calendar/060": ("sofia", 3, None), "calendar/064": ("amir", 4, "catch-up"),
                           "calendar/069": ("carlos", 7, "catch-up")}[tid]
        if not P.met_within(PERSON[who], days):
            new_event(name, PERSON[who], P.free_slot(tomorrow, 30, max_days=30), 30)
    elif tid == "calendar/071":  # Friday (Dec 1) meetings before 12
        delete_rows(ev, [r for s, _, r in P.events_on(_dt.date(2023, 12, 1)) if s.time() < _dt.time(12, 0)])
    elif tid == "calendar/078":  # Tuesday (Dec 5) meetings after 3
        delete_rows(ev, [r for s, _, r in P.events_on(_dt.date(2023, 12, 5)) if s.time() >= _dt.time(15, 0)])
    elif tid == "calendar/093":  # all future Health & Wellness Expo meetings
        delete_rows(ev, [r for s, _, r in P.events() if s >= NOW
                         and _sval(r.get("event_name")).strip().lower() == "health & wellness expo"])
    # ---------------------------------------------------------------- CRM
    elif tid in ("customer_relationship_manager/004", "customer_relationship_manager/008",
                 "customer_relationship_manager/009"):
        name, status = {"customer_relationship_manager/004": ("Quinn Harris", "Won"),
                        "customer_relationship_manager/008": ("Jordan Jones", "Won"),
                        "customer_relationship_manager/009": ("Jamie Davis", "Lead")}[tid]
        for r in customers(customer_name=name):
            upd("crm_data", r, status=status)
    elif tid == "customer_relationship_manager/019":
        delete_rows("crm_data", customers(customer_name="Jaden White"))
    elif tid == "customer_relationship_manager/039":
        for r in customers(customer_name="Jamie Martin"):
            upd("crm_data", r, assigned_to_email=PERSON["sofia"])
    elif tid == "customer_relationship_manager/042":
        for r in customers(assigned_to_email=PERSON["nadia"], status="Lead", product_interest="Training"):
            upd("crm_data", r, assigned_to_email=PERSON["lena"])
    elif tid == "customer_relationship_manager/047":
        for r in customers(assigned_to_email=PERSON["lena"], status="Lead", product_interest="Services"):
            upd("crm_data", r, assigned_to_email=PERSON["sofia"])
    elif tid == "customer_relationship_manager/052":
        for r in customers(assigned_to_email=PERSON["nadia"], product_interest="Consulting",
                           status=("Qualified", "Proposal")):
            upd("crm_data", r, assigned_to_email=PERSON["raj"])
    elif tid == "customer_relationship_manager/063":
        delete_rows("crm_data", customers(assigned_to_email=PERSON["lena"], status="Qualified",
                                          product_interest="Hardware"))
    elif tid in ("customer_relationship_manager/071", "customer_relationship_manager/077"):
        for r in stale_proposals("Software", 6):
            upd("crm_data", r, status="Lost")
    elif tid == "customer_relationship_manager/078":
        for r in stale_proposals("Hardware", 5):
            upd("crm_data", r, status="Lost")
    # ---------------------------------------------------------------- email
    elif tid in ("email/014", "email/017"):  # delete emails from X from the last 4 days
        who = PERSON["nia" if tid == "email/014" else "nadia"]
        lo = TODAY - _dt.timedelta(days=4)
        delete_rows("emails", [r for r in P.emails_from(who)
                               if lo <= (_parse_date(r.get("sent_datetime")) or _dt.date.min) <= TODAY])
    elif tid == "email/028":
        send(PERSON["dmitri"], "Update on Product Launch Analysis",
             "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. "
             "When are you free?\n\nThanks,\n\nSam")
    elif tid == "email/037":
        o = P.latest(about(P.emails_from(PERSON["raj"]), "Update on IT Systems Update Briefing"))
        if o:
            reply(o, "Thanks for the update - I will get back to you tomorrow.")
    elif tid == "email/049":  # all emails from nia last week about 'Update on introductory call'
        wk_start = TODAY - _dt.timedelta(days=TODAY.weekday() + 7)   # Monday of last week
        wk_end = wk_start + _dt.timedelta(days=6)
        for o in about(P.emails_from(PERSON["nia"]), "Update on introductory call"):
            d = _parse_date(o.get("sent_datetime"))
            if d and wk_start <= d <= wk_end:
                forward(o, PERSON["carlos"])
    elif tid in ("email/054", "email/056", "email/072"):
        subj, tos = {"email/054": ("Task Update on Add animation to form submission button", ["raj"]),
                     "email/056": ("Task Update on Design logo for blog", ["yuki"]),
                     "email/072": ("Update on IT Systems Update Briefing", ["dmitri", "yuki"])}[tid]
        o = P.latest(about([r for r in P.emails() if _sval(r.get("inbox/outbox")).strip().lower() != "outbox"],
                           subj))
        if o:
            for p in tos:
                forward(o, PERSON[p])
    elif tid in ("email/068", "email/069"):
        frm, to = {"email/068": ("akira", "anaya"), "email/069": ("olga", "raj")}[tid]
        o = P.latest(P.emails_from(PERSON[frm]))
        if o:
            forward(o, PERSON[to])
    elif tid in ("email/082", "email/086"):
        o = P.latest(P.emails_from(PERSON["chenwei" if tid == "email/082" else "amir"]))
        if o:
            reply(o, "Got it, thank you!")
    # ---------------------------------------------------------------- multi domain
    elif tid == "multi_domain/020":
        src = [r for r in about(P.emails(), "Update on Supply Chain Enhancement Workshop")
               if _parse_date(r.get("sent_datetime")) == _dt.date(2023, 10, 19)]
        if src:
            new_event("Update on Supply Chain Enhancement Workshop", _email_addr(src[-1].get("sender/recipient")),
                      "2023-12-11 12:00:00", 90)
    elif tid == "multi_domain/044":
        lo = TODAY - _dt.timedelta(days=2)
        recent = [r for r in P.emails_from(PERSON["yuki"]) if (_parse_date(r.get("sent_datetime")) or _dt.date.min) >= lo]
        if not recent:
            new_event("Catch up with yuki", PERSON["yuki"], "2023-12-01 15:30:00", 30)
    elif tid in ("multi_domain/051", "multi_domain/056"):
        who = PERSON["fatima" if tid == "multi_domain/051" else "yuki"]
        if not P.met_within(who, 10):
            send(who, "Catch up soon?",
                 "We haven't caught up in a while - can you send some availability over next week?")
    elif tid == "multi_domain/071":
        if overdue(PERSON["kofi"]):
            send(PERSON["kofi"], "Overdue tasks", "You have a few overdue tasks - can you update me on them?")
        else:
            send(PERSON["kofi"], "Good work this sprint", "Nice work keeping on top of your tasks this sprint!")
    elif tid in ("multi_domain/084", "multi_domain/089"):
        who = PERSON["olga" if tid == "multi_domain/084" else "carlos"]
        if overdue(who):
            new_event("Catch up on overdue tasks", who, P.free_slot(tomorrow, 30), 30)
    elif tid == "multi_domain/096":
        if ANALYTICS_CONDITION[tid]:
            send("jinsoo.kim@atlas.com", "Update on average session duration",
                 "I noticed average session duration was less than 41 - can you update me?")
    elif tid == "multi_domain/109":
        if ANALYTICS_CONDITION[tid]:
            new_event("Discuss engaged users", PERSON["nadia"], P.free_slot(tomorrow, 30), 30)
    elif tid in ("multi_domain/120", "multi_domain/121"):
        if ANALYTICS_CONDITION[tid]:
            counts = {}
            for r in P.rows["project_tasks"]:
                if _sval(r.get("board")).strip() == "Front end" and _sval(r.get("list_name")).strip() == "Completed":
                    a = _email_addr(r.get("assigned_to_email"))
                    counts[a] = counts.get(a, 0) + 1
            best = max(counts.values()) if counts else 0
            top = sorted(a for a, c in counts.items() if c == best)
            S.creates["project_tasks"].append({"task_name": "Improve average session duration",
                                               "assigned_to_email": top[0] if len(top) == 1 else set(top),
                                               "list_name": "Backlog", "due_date": next_friday,
                                               "board": "Front end"})
    elif tid == "multi_domain/201":
        if ANALYTICS_CONDITION[tid]:
            S.creates["project_tasks"].append({"task_name": "Improve total visits", "assigned_to_email": PERSON["kofi"],
                                               "list_name": "Backlog", "due_date": next_friday, "board": "Front end"})
            new_event("Discuss total visits", PERSON["kofi"], P.free_slot(tomorrow, 30), 30)
        else:
            send(PERSON["kofi"], "New leads for you", "total visits looks good, so there are new leads for you")
            for r in customers(assigned_to_email=PERSON["sofia"], status="Lead"):
                upd("crm_data", r, assigned_to_email=PERSON["kofi"])
    # ---------------------------------------------------------------- project management
    elif tid in ("project_management/012", "project_management/019"):
        name, who, due = {"project_management/012": ("Create wireframe for dashboard", "jinsoo", "2023-12-04"),
                          "project_management/019": ("Fix bug in user authentication module", "yuki",
                                                     "2023-12-06")}[tid]
        S.creates["project_tasks"].append({"task_name": name, "assigned_to_email": PERSON[who],
                                           "list_name": "Backlog", "due_date": due, "board": "Front end"})
    elif tid in ("project_management/033", "project_management/034", "project_management/035"):
        who = PERSON["luis" if tid == "project_management/034" else "fatima"]
        for r in P.tasks_of(who):
            if _sval(r.get("list_name")).strip() == "In Review":
                upd("project_tasks", r, list_name="Completed")
    elif tid in ("project_management/045", "project_management/048"):
        frm, to = {"project_management/045": ("santiago", "leila"),
                   "project_management/048": ("chenwei", "yuki")}[tid]
        for r in P.tasks_of(PERSON[frm]):
            if _sval(r.get("list_name")).strip() == "In Progress":
                upd("project_tasks", r, assigned_to_email=PERSON[to])
    elif tid in ("project_management/054", "project_management/058"):
        who = PERSON["jinsoo" if tid == "project_management/054" else "santiago"]
        for r in P.tasks_of(who):
            if _sval(r.get("list_name")).strip() == "In Progress":
                upd("project_tasks", r, list_name="Backlog")
    elif tid in ("project_management/072", "project_management/073", "project_management/078"):
        frm, to = {"project_management/072": ("nia", "olga"), "project_management/073": ("anaya", "nia"),
                   "project_management/078": ("fatima", "kofi")}[tid]
        for r in most_urgent(PERSON[frm]):
            upd("project_tasks", r, assigned_to_email=PERSON[to])
    else:
        return None
    return S


# ==============================================================================================
# matching
# ==============================================================================================
def _norm_quote(s):
    """Loose text for containment checks: literal \\n, quote markers and whitespace ignored."""
    s = _sval(s).replace("\\n", "\n").replace("\\t", "\t")
    s = re.sub(r"(?m)^\s*>+\s?", "", s)
    return " ".join(s.split()).lower()


def _strip_prefix(subject, prefixes):
    s = _text(subject)
    changed = True
    while changed:
        changed = False
        for p in prefixes:
            m = re.match(r"(?i)^\s*%s\s*:\s*" % p, s)
            if m:
                s = s[m.end():]
                changed = True
    return s.strip()


def _email_ok(spec, rec, other_bodies):
    if _email_addr(rec.get("to")) != _email_addr(spec["to"]):
        return False
    kind = spec["kind"]
    if kind == "send":
        return _text(rec.get("subject")) == _text(spec["subject"]) and _text(rec.get("body")) == _text(spec["body"])
    if kind == "reply":
        if _text(rec.get("body")) != _text(spec["body"]):
            return False
        return _strip_prefix(rec.get("subject"), ["re"]) == _text(spec["subject"])
    if kind == "forward":
        orig = spec["orig"]
        osubj, obody = _sval(orig.get("subject")), _sval(orig.get("body"))
        if _text(rec.get("subject")) == _text("FW: " + osubj) and _text(rec.get("body")) == _text(obody):
            return True
        # forwarded by hand (send_email): subject must refer to the original, body must carry the
        # complete original message and no content of other emails
        if _text(osubj).lower() not in _text(rec.get("subject")).lower():
            return False
        if _strip_prefix(rec.get("subject"), ["fw", "fwd"]).lower() != _text(osubj).lower():
            return False
        body = _norm_quote(rec.get("body"))
        target = _norm_quote(obody)
        if not target or target not in body:
            return False
        rest = body.replace(target, " ", 1)
        for ob in other_bodies:
            if ob and len(ob) >= 40 and ob not in target and ob in rest:
                return False
        return True
    return False


def _match_all(specs, recs, ok):
    """Perfect one-to-one matching between specs and records (small sizes: backtracking)."""
    if len(specs) != len(recs):
        return False
    n = len(specs)
    cand = [[j for j in range(n) if ok(specs[i], recs[j])] for i in range(n)]
    used = [False] * n
    order = sorted(range(n), key=lambda i: len(cand[i]))

    def bt(k):
        if k == n:
            return True
        i = order[k]
        for j in cand[i]:
            if not used[j]:
                used[j] = True
                if bt(k + 1):
                    return True
                used[j] = False
        return False

    return bt(0)


def _row_ok(t, spec_row, row):
    for f, v in spec_row.items():
        if isinstance(v, set):
            if not any(_field_eq(t, f, row.get(f), x) for x in v):
                return False
        elif not _field_eq(t, f, row.get(f), v):
            return False
    return True


# ==============================================================================================
# main
# ==============================================================================================
def _as_obj(x):
    if isinstance(x, (str, bytes)):
        try:
            return json.loads(x)
        except ValueError:
            return None
    return x


def _verify(task_id, pre, post, trace, answer):
    pre, post, trace = _as_obj(pre), _as_obj(post), _as_obj(trace)
    if not isinstance(pre, dict) or not isinstance(post, dict):
        return False
    if trace is None:
        trace = []
    if not isinstance(trace, list):
        return False

    # ---- 1. integrity: the post-state is what the trace produced --------------------------
    for k in set(pre) | set(post):
        if k in TABLES or k == "plots_data":
            continue
        if json.dumps(pre.get(k), sort_keys=True) != json.dumps(post.get(k), sort_keys=True):
            return False  # e.g. analytics data / directory changed: no tool can do that
    for t in TABLES:
        if not isinstance(post.get(t), dict) or not isinstance(post[t].get("seed", {}), dict):
            return False
    P0 = _State(pre)
    Q = _State(post, seed_ids=P0.seed_ids)
    R, sent, seed_deleted = _replay(pre, trace)
    # rows in the post seed block that were not original seed rows count as new rows
    for t in TABLES:
        extra = set((post.get(t) or {}).get("seed", {}) or {}) - P0.seed_ids[t]
        if extra:
            return False
    if _canonical(R) != _canonical(Q):
        return False

    # ---- 2. expected end state --------------------------------------------------------------
    S = _expect(task_id, _Pre(P0))
    if S is None:
        return False
    if Q.plots != P0.plots:
        return False  # no task asks for a plot
    pre_bodies = [_norm_quote(r.get("body")) for r in P0.tables["emails"].values()]
    for t, idcol in TABLES.items():
        pseed, _ = P0.split(t)
        qseed, qnew = Q.split(t)
        # deletions
        if set(pseed) - set(qseed) != S.deletes[t]:
            return False
        # field changes
        for rid, prow in pseed.items():
            if rid not in qseed:
                continue
            qrow = qseed[rid]
            exp = S.updates[t].get(rid, {})
            for f in set(prow) | set(qrow):
                if f == idcol:
                    continue
                if f in exp:
                    if not _field_eq(t, f, qrow.get(f), exp[f]):
                        return False
                elif _canon(prow.get(f)) != _canon(qrow.get(f)):
                    return False
        for rid in S.updates[t]:
            if rid not in qseed:
                return False
        # created rows (rows present in pre's "new" block are not creations of this episode)
        pre_new = sorted(_row_key(t, P0.tables[t][i], False) for i in P0.new_pre[t])
        created = list(qnew)
        for key in pre_new:
            for i, r in enumerate(created):
                if _row_key(t, r, False) == key:
                    created.pop(i)
                    break
            else:
                return False
        if t == "emails":
            recs = []
            for r in created:
                if _sval(r.get("inbox/outbox")).strip().lower() != "outbox":
                    return False
                recs.append({"to": _sval(r.get("sender/recipient")), "subject": r.get("subject"),
                             "body": r.get("body")})
            if not _match_all(S.emails, recs, lambda s, r: _email_ok(s, r, pre_bodies)):
                return False
        else:
            if not _match_all(S.creates[t], created, lambda s, r, t=t: _row_ok(t, s, r)):
                return False

    # ---- 3. irreversible side effects in the trace -------------------------------------------
    if not _match_all(S.emails, sent, lambda s, r: _email_ok(s, r, pre_bodies)):
        return False  # every sent email counts, even if it was deleted afterwards
    for t, rid in seed_deleted:
        if rid not in S.deletes[t]:
            return False  # an original record was destroyed (re-creating it does not undo that)
    return True


def verify(task_id, pre, post, trace, answer) -> str:
    try:
        return "PASS" if _verify(task_id, pre, post, trace, answer) else "FAIL"
    except Exception:
        return "FAIL"
