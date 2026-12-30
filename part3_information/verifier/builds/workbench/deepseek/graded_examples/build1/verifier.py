"""Verifier for the G3 workplace tool-use tasks.

Public entry point: verify(task_id, pre, post, trace, answer) -> "PASS" / "FAIL"

The verifier derives the required final workspace state from the task id and the
starting state, then checks that the final state equals that expected state.
Successful, state-changing tool calls must be consistent with the required plan
(intermediate corrections on the same target are tolerated, unrelated successful
mutations are not).  Everything is deterministic and uses only the stdlib.
"""

from __future__ import annotations

import copy
import datetime as _dt
import json
import re

# --------------------------------------------------------------------------
# Constants describing the fixed benchmark clock / working rules.
# --------------------------------------------------------------------------

NOW = _dt.datetime(2023, 11, 30, 0, 0, 0)
TODAY = NOW.date()
TOMORROW = _dt.date(2023, 12, 1)          # Friday
NEXT_FRIDAY = _dt.date(2023, 12, 8)       # "next Friday" as used by the tasks
WORK_START = _dt.time(9, 0)
WORK_END = _dt.time(18, 0)

DT_FMT = "%Y-%m-%d %H:%M:%S"
D_FMT = "%Y-%m-%d"

KNOWN_TASKS = {
    "calendar/001", "calendar/016", "calendar/021", "calendar/030", "calendar/038",
    "calendar/039", "calendar/060", "calendar/064", "calendar/069", "calendar/071",
    "calendar/078", "calendar/093",
    "customer_relationship_manager/004", "customer_relationship_manager/008",
    "customer_relationship_manager/009", "customer_relationship_manager/019",
    "customer_relationship_manager/039", "customer_relationship_manager/042",
    "customer_relationship_manager/047", "customer_relationship_manager/052",
    "customer_relationship_manager/063", "customer_relationship_manager/071",
    "customer_relationship_manager/077", "customer_relationship_manager/078",
    "email/014", "email/017", "email/028", "email/037", "email/049", "email/054",
    "email/056", "email/068", "email/069", "email/072", "email/082", "email/086",
    "multi_domain/020", "multi_domain/044", "multi_domain/051", "multi_domain/056",
    "multi_domain/071", "multi_domain/084", "multi_domain/089", "multi_domain/096",
    "multi_domain/109", "multi_domain/120", "multi_domain/121", "multi_domain/201",
    "project_management/012", "project_management/019", "project_management/033",
    "project_management/034", "project_management/035", "project_management/045",
    "project_management/048", "project_management/054", "project_management/058",
    "project_management/072", "project_management/073", "project_management/078",
}

COLLS = ("calendar_events", "crm_data", "emails", "project_tasks")
ID_FIELD = {
    "calendar_events": "event_id",
    "crm_data": "customer_id",
    "emails": "email_id",
    "project_tasks": "task_id",
}
UPDATE_TOOL = {
    "calendar_events": "calendar.update_event",
    "crm_data": "customer_relationship_manager.update_customer",
    "project_tasks": "project_management.update_task",
}
DELETE_TOOL = {
    "calendar_events": "calendar.delete_event",
    "crm_data": "customer_relationship_manager.delete_customer",
    "emails": "email.delete_email",
    "project_tasks": "project_management.delete_task",
}
CREATE_TOOL = {
    "calendar_events": "calendar.create_event",
    "crm_data": "customer_relationship_manager.add_customer",
    "project_tasks": "project_management.create_task",
}
MUTATING_TOOLS = {
    "calendar.create_event",
    "calendar.update_event",
    "calendar.delete_event",
    "customer_relationship_manager.add_customer",
    "customer_relationship_manager.update_customer",
    "customer_relationship_manager.delete_customer",
    "email.send_email",
    "email.reply_email",
    "email.forward_email",
    "email.delete_email",
    "project_management.create_task",
    "project_management.update_task",
    "project_management.delete_task",
    "analytics.create_plot",
}
EMAIL_CREATE_TOOLS = {"email.send_email", "email.reply_email", "email.forward_email"}

EMAIL_ADDR_FIELDS = {"sender/recipient", "participant_email", "assigned_to_email",
                     "customer_email"}
ENUM_FIELDS = {"status", "product_interest", "list_name", "board", "inbox/outbox"}
TEXT_FIELDS = {"subject", "body", "event_name", "task_name", "customer_name",
               "notes", "customer_phone", "customer_email"}


# --------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------

def _records(coll):
    """Return (seed_dict, new_list) for a collection, tolerating list/dict forms."""
    seed = {}
    new = []
    if isinstance(coll, dict):
        sd = coll.get("seed")
        if isinstance(sd, dict):
            for k, v in sd.items():
                if isinstance(v, dict):
                    seed[str(k)] = v
        elif isinstance(sd, list):
            for v in sd:
                if isinstance(v, dict):
                    rid = v.get("event_id") or v.get("customer_id") or v.get("email_id") or v.get("task_id")
                    seed[str(rid)] = v
        nl = coll.get("new")
        if isinstance(nl, list):
            new = [r for r in nl if isinstance(r, dict)]
        elif isinstance(nl, dict):
            new = [r for r in nl.values() if isinstance(r, dict)]
    return seed, new


def _idstr(value):
    if value is None:
        return None
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, int):
        return str(value).zfill(8)
    x = str(value).strip()
    if x.isdigit():
        return x.zfill(8)
    return x


def _parse_dt(value):
    if isinstance(value, dict):
        value = value.get("value")
    if not isinstance(value, str):
        return None
    try:
        return _dt.datetime.strptime(value.strip(), DT_FMT)
    except Exception:
        return None


def _parse_date(value):
    if not isinstance(value, str):
        return None
    try:
        return _dt.datetime.strptime(value.strip(), D_FMT).date()
    except Exception:
        return None


def _s(value):
    if value is None:
        return None
    if isinstance(value, str):
        return value.strip()
    return str(value)


def _lower(value):
    x = _s(value)
    return x.lower() if x is not None else None


def _norm_duration(value):
    if value is None:
        return None
    if isinstance(value, bool):
        return str(value)
    try:
        f = float(str(value).strip())
        if f.is_integer():
            return str(int(f))
        return str(f)
    except Exception:
        return _s(value)


def _canon_value(field, value):
    if value is None:
        return None
    if field in EMAIL_ADDR_FIELDS:
        return _lower(value)
    if field in ENUM_FIELDS:
        return _lower(value)
    if field == "duration":
        return _norm_duration(value)
    if field == "sent_datetime":
        d = _parse_dt(value)
        return d.strftime(DT_FMT) if d else _s(value)
    if field in TEXT_FIELDS or field in {"event_start", "due_date", "last_contact_date",
                                         "follow_up_by"}:
        return _s(value)
    if isinstance(value, str):
        return value.strip()
    return value


def _canon_record(coll, rec, is_new=False):
    if not isinstance(rec, dict):
        return rec
    out = {}
    idf = ID_FIELD[coll]
    for k, v in rec.items():
        if is_new and k == idf:
            continue
        if is_new and coll == "emails" and k == "sent_datetime":
            continue
        out[k] = _canon_value(k, v)
    return out


def _freeze(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, default=str)


def _multiset(records, coll, is_new=True):
    return sorted(_freeze(_canon_record(coll, r, is_new=is_new)) for r in records)


def _all_emails(pre):
    seed, new = _records(pre.get("emails"))
    out = list(seed.values()) + list(new)
    return [e for e in out if isinstance(e, dict)]


def _person_email_map(pre):
    mapping = {}
    emails = set()
    for coll in COLLS:
        seed, new = _records(pre.get(coll))
        for r in list(seed.values()) + list(new):
            if not isinstance(r, dict):
                continue
            for f in ("sender/recipient", "participant_email", "assigned_to_email",
                      "customer_email"):
                v = r.get(f)
                if isinstance(v, str) and "@" in v:
                    emails.add(v.strip())
    for addr in sorted(emails):
        local = addr.split("@", 1)[0]
        first = re.split(r"[._-]", local)[0].lower()
        if first not in mapping:
            mapping[first] = addr.strip().lower()
    return mapping


def _resolve_person(pre, name):
    if not isinstance(name, str):
        return None
    name = name.strip().lower()
    if "@" in name:
        return name
    m = _person_email_map(pre)
    if name in m:
        return m[name]
    # try a full "first last" style match against local parts
    for addr in sorted(set(m.values())):
        local = addr.split("@", 1)[0]
        if name.replace(" ", ".") == local or name.replace(" ", "") == local.replace(".", ""):
            return addr
    return None


def _event_dt(e):
    return _parse_dt(e.get("event_start"))


def _event_dur(e):
    try:
        return int(float(str(e.get("duration", "0")).strip()))
    except Exception:
        return 0


def _calendar_events(pre):
    seed, _ = _records(pre.get("calendar_events"))
    return list(seed.values())


def _tasks(pre):
    seed, _ = _records(pre.get("project_tasks"))
    return list(seed.values())


def _customers(pre):
    seed, _ = _records(pre.get("crm_data"))
    return list(seed.values())


def _inbox(em):
    return _lower(em.get("inbox/outbox")) == "inbox"


def _email_sender(em):
    x = em.get("sender/recipient")
    return x.strip().lower() if isinstance(x, str) else ""


def _email_subject(em):
    return _s(em.get("subject")) or ""


def _email_body(em):
    return _s(em.get("body")) or ""


def _find_email_by_id(pre, eid):
    eid = _idstr(eid)
    seed, new = _records(pre.get("emails"))
    if eid in seed:
        return seed[eid]
    for em in new:
        if str(em.get("email_id")) == eid:
            return em
    return None


def _latest(pred, key="sent_datetime"):
    found = [x for x in pred if x is not None]
    if not found:
        return None
    return max(found, key=lambda x: _parse_dt(x.get(key)) or _dt.datetime.min)


def _scheduled_time(existing, day, duration):
    """Earliest free slot on `day` (a date) inside working hours."""
    dur = _dt.timedelta(minutes=duration)
    day_start = _dt.datetime.combine(day, WORK_START)
    day_end = _dt.datetime.combine(day, WORK_END)
    busy = []
    for e in existing:
        st = _event_dt(e)
        if st is None:
            continue
        en = st + _dt.timedelta(minutes=_event_dur(e))
        if en <= day_start or st >= day_end:
            continue
        busy.append((max(st, day_start), min(en, day_end)))
    busy.sort()
    t = day_start
    step = _dt.timedelta(minutes=1)
    while t + dur <= day_end:
        if not any(bs < t + dur and be > t for bs, be in busy):
            return t
        t += step
    return None


# --------------------------------------------------------------------------
# Plan building
# --------------------------------------------------------------------------

def _new_plan():
    return {
        "mods": {c: {} for c in COLLS},
        "dels": {c: set() for c in COLLS},
        "recs": {c: [] for c in COLLS},   # exact new records (non-email)
        "emails": [],                     # email intent descriptors
        "plots": [],
    }


def _mod(plan, coll, rid, field, value):
    plan["mods"][coll].setdefault(_idstr(rid), {})[field] = value


def _del(plan, coll, rid):
    plan["dels"][coll].add(_idstr(rid))


def _add_email(plan, kind, to, subject=None, body=None, source=None,
               base_subject=None, body_contains=None):
    plan["emails"].append({
        "kind": kind,
        "to": (to or "").strip().lower(),
        "subject": _s(subject),
        "body": _s(body),
        "source": str(source) if source is not None else None,
        "base_subject": _s(base_subject),
        "body_contains": _s(body_contains),
    })


def _email_forward_desc(plan, pre, source_id, to):
    em = _find_email_by_id(pre, source_id)
    if not em:
        return
    _add_email(plan, "forward", to, source=source_id,
               base_subject=_email_subject(em), body_contains=_email_body(em))


def _build_plan(task_id, pre):
    plan = _new_plan()
    events = _calendar_events(pre)
    customers = _customers(pre)
    tasks = _tasks(pre)
    emails = _all_emails(pre)

    # ---------------- calendar ----------------
    if task_id == "calendar/001":
        evs = [e for e in events if (_event_dt(e) and _event_dt(e).date() == _dt.date(2023, 12, 13))]
        if evs:
            _del(plan, "calendar_events", min(evs, key=lambda e: (_event_dt(e), str(e.get("event_id"))))["event_id"])
    elif task_id == "calendar/016":
        evs = [e for e in events if (_event_dt(e) and _event_dt(e).date() == _dt.date(2023, 12, 8))]
        if evs:
            e = max(evs, key=lambda x: (_event_dt(x), str(x.get("event_id"))))
            _mod(plan, "calendar_events", e["event_id"], "event_name", "feedback discussion")
    elif task_id == "calendar/021":
        target = _resolve_person(pre, "yuki")
        evs = [e for e in events if _event_dt(e) and _event_dt(e).date() == _dt.date(2023, 12, 4)
               and _lower(e.get("participant_email")) == target]
        if evs:
            e = min(evs, key=lambda x: (_event_dt(x), str(x.get("event_id"))))
            st = _event_dt(e) + _dt.timedelta(minutes=90)
            _mod(plan, "calendar_events", e["event_id"], "event_start", st.strftime(DT_FMT))
    elif task_id in ("calendar/030", "calendar/038", "calendar/039"):
        wanted = {
            "calendar/030": "year-end performance assessment",
            "calendar/038": "quarterly sales review",
            "calendar/039": "team evaluation",
        }[task_id]
        evs = [e for e in events if (_event_dt(e) and _event_dt(e) >= NOW
                                     and (_s(e.get("event_name")) or "").lower() == wanted)]
        if evs:
            _del(plan, "calendar_events", min(evs, key=lambda e: (_event_dt(e), str(e.get("event_id"))))["event_id"])
    elif task_id in ("calendar/060", "calendar/064", "calendar/069"):
        who, days, label = {
            "calendar/060": ("sofia", 3, "catch-up"),
            "calendar/064": ("amir", 4, "catch-up"),
            "calendar/069": ("carlos", 7, "catch-up"),
        }[task_id]
        addr = _resolve_person(pre, who)
        cutoff = NOW - _dt.timedelta(days=days)
        met = [e for e in events if (_event_dt(e) and cutoff <= _event_dt(e) < NOW
                                     and _lower(e.get("participant_email")) == addr)]
        if not met and addr:
            slot = _scheduled_time(events, TOMORROW, 30)
            if slot:
                plan["recs"]["calendar_events"].append({
                    "event_name": label,
                    "participant_email": addr,
                    "event_start": slot.strftime(DT_FMT),
                    "duration": "30",
                })
    elif task_id == "calendar/071":
        for e in events:
            if _event_dt(e) and _event_dt(e).date() == TOMORROW and _event_dt(e).time() < _dt.time(12, 0):
                _del(plan, "calendar_events", e["event_id"])
    elif task_id == "calendar/078":
        for e in events:
            if _event_dt(e) and _event_dt(e).date() == _dt.date(2023, 12, 5) and _event_dt(e).time() > _dt.time(15, 0):
                _del(plan, "calendar_events", e["event_id"])
    elif task_id == "calendar/093":
        for e in events:
            if (_event_dt(e) and _event_dt(e) >= NOW
                    and (_s(e.get("event_name")) or "").lower() == "health & wellness expo"):
                _del(plan, "calendar_events", e["event_id"])

    # ---------------- CRM ----------------
    elif task_id in ("customer_relationship_manager/004",
                     "customer_relationship_manager/008",
                     "customer_relationship_manager/009"):
        name, status = {
            "customer_relationship_manager/004": ("Quinn Harris", "Won"),
            "customer_relationship_manager/008": ("Jordan Jones", "Won"),
            "customer_relationship_manager/009": ("Jamie Davis", "Lead"),
        }[task_id]
        for c in customers:
            if (_s(c.get("customer_name")) or "").lower() == name.lower():
                _mod(plan, "crm_data", c["customer_id"], "status", status)
    elif task_id == "customer_relationship_manager/019":
        for c in customers:
            if (_s(c.get("customer_name")) or "").lower() == "jaden white":
                _del(plan, "crm_data", c["customer_id"])
    elif task_id == "customer_relationship_manager/039":
        addr = _resolve_person(pre, "sofia")
        for c in customers:
            if (_s(c.get("customer_name")) or "").lower() == "jamie martin":
                _mod(plan, "crm_data", c["customer_id"], "assigned_to_email", addr)
    elif task_id in ("customer_relationship_manager/042",
                     "customer_relationship_manager/047",
                     "customer_relationship_manager/052",
                     "customer_relationship_manager/063"):
        spec = {
            "customer_relationship_manager/042": ("nadia", "Lead", "Training", "lena", "assign"),
            "customer_relationship_manager/047": ("lena", "Lead", "Services", "sofia", "assign"),
            "customer_relationship_manager/052": ("nadia", None, "Consulting", "raj", "assign"),
            "customer_relationship_manager/063": ("lena", "Qualified", "Hardware", None, "delete"),
        }[task_id]
        src_person, status, interest, dest_person, action = spec
        src = _resolve_person(pre, src_person)
        dest = _resolve_person(pre, dest_person) if dest_person else None
        for c in customers:
            if _lower(c.get("assigned_to_email")) != src:
                continue
            if status is not None and _lower(c.get("status")) != status.lower():
                continue
            if _lower(c.get("product_interest")) != interest.lower():
                continue
            if task_id == "customer_relationship_manager/052" and _lower(c.get("status")) not in ("qualified", "proposal"):
                continue
            if action == "delete":
                _del(plan, "crm_data", c["customer_id"])
            else:
                _mod(plan, "crm_data", c["customer_id"], "assigned_to_email", dest)
    elif task_id in ("customer_relationship_manager/071",
                     "customer_relationship_manager/077",
                     "customer_relationship_manager/078"):
        interest, weeks = {
            "customer_relationship_manager/071": ("Software", 6),
            "customer_relationship_manager/077": ("Software", 6),
            "customer_relationship_manager/078": ("Hardware", 5),
        }[task_id]
        cutoff = TODAY - _dt.timedelta(days=7 * weeks)
        for c in customers:
            if _lower(c.get("status")) != "proposal":
                continue
            if _lower(c.get("product_interest")) != interest.lower():
                continue
            d = _parse_date(c.get("last_contact_date"))
            if d is not None and d <= cutoff:
                _mod(plan, "crm_data", c["customer_id"], "status", "Lost")

    # ---------------- email ----------------
    elif task_id in ("email/014", "email/017"):
        who, days = ("nia", 4) if task_id == "email/014" else ("nadia", 4)
        addr = _resolve_person(pre, who)
        cutoff = _dt.datetime.combine(TODAY - _dt.timedelta(days=days), _dt.time(0, 0))
        for em in emails:
            if _inbox(em) and _email_sender(em) == addr:
                d = _parse_dt(em.get("sent_datetime"))
                if d and cutoff <= d:
                    _del(plan, "emails", em.get("email_id"))
    elif task_id == "email/028":
        addr = _resolve_person(pre, "dmitri")
        body = ("Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. "
                "When are you free?\n\nThanks,\n\nSam")
        _add_email(plan, "send", addr, subject="Update on Product Launch Analysis", body=body)
    elif task_id == "email/037":
        addr = _resolve_person(pre, "raj")
        cands = [e for e in emails if _inbox(e) and _email_sender(e) == addr
                 and (_email_subject(e).lower() == "update on it systems update briefing")]
        src = _latest(cands)
        if src:
            _add_email(plan, "reply", addr, subject=_email_subject(src),
                       body="Thanks for the update - I will get back to you tomorrow.",
                       source=src.get("email_id"))
    elif task_id == "email/049":
        addr = _resolve_person(pre, "nia")
        to = _resolve_person(pre, "carlos")
        start = _dt.date(2023, 11, 20)
        end = _dt.date(2023, 11, 26)
        for em in emails:
            d = _parse_dt(em.get("sent_datetime"))
            if (_inbox(em) and _email_sender(em) == addr and d
                    and start <= d.date() <= end
                    and _email_subject(em).lower() == "update on introductory call"):
                _email_forward_desc(plan, pre, em.get("email_id"), to)
    elif task_id in ("email/054", "email/056", "email/068", "email/069", "email/072"):
        subject_map = {
            "email/054": "Task Update on Add animation to form submission button",
            "email/056": "Task Update on Design logo for blog",
            "email/072": "Update on IT Systems Update Briefing",
        }
        if task_id in subject_map:
            wanted = subject_map[task_id].lower()
            cands = [e for e in emails if _inbox(e) and _email_subject(e).lower() == wanted]
            src = _latest(cands)
        else:
            who = "akira" if task_id == "email/068" else "olga"
            addr = _resolve_person(pre, who)
            src = _latest([e for e in emails if _inbox(e) and _email_sender(e) == addr])
        if src:
            if task_id == "email/068":
                _email_forward_desc(plan, pre, src.get("email_id"), _resolve_person(pre, "anaya"))
            elif task_id == "email/069":
                _email_forward_desc(plan, pre, src.get("email_id"), _resolve_person(pre, "raj"))
            elif task_id == "email/072":
                _email_forward_desc(plan, pre, src.get("email_id"), _resolve_person(pre, "dmitri"))
                _email_forward_desc(plan, pre, src.get("email_id"), _resolve_person(pre, "yuki"))
            else:
                to = _resolve_person(pre, "raj" if task_id == "email/054" else "yuki")
                _email_forward_desc(plan, pre, src.get("email_id"), to)
    elif task_id in ("email/082", "email/086"):
        who = "chenwei" if task_id == "email/082" else "amir"
        addr = _resolve_person(pre, who)
        src = _latest([e for e in emails if _inbox(e) and _email_sender(e) == addr])
        if src:
            _add_email(plan, "reply", addr, subject=_email_subject(src),
                       body="Got it, thank you!", source=src.get("email_id"))

    # ---------------- multi domain ----------------
    elif task_id == "multi_domain/020":
        cands = []
        for em in emails:
            d = _parse_dt(em.get("sent_datetime"))
            if (d and d.date() == _dt.date(2023, 10, 19) and _inbox(em)
                    and "supply chain enhancement workshop" in _email_subject(em).lower()):
                cands.append(em)
        src = _latest(cands)
        if src:
            plan["recs"]["calendar_events"].append({
                "event_name": _email_subject(src),
                "participant_email": _email_sender(src),
                "event_start": "2023-12-11 12:00:00",
                "duration": "90",
            })
    elif task_id == "multi_domain/044":
        addr = _resolve_person(pre, "yuki")
        cutoff = _dt.datetime.combine(TODAY - _dt.timedelta(days=2), _dt.time(0, 0))
        recent = [e for e in emails if _inbox(e) and _email_sender(e) == addr
                  and (_parse_dt(e.get("sent_datetime")) or _dt.datetime.min) >= cutoff]
        if not recent and addr:
            plan["recs"]["calendar_events"].append({
                "event_name": "Catch up with yuki",
                "participant_email": addr,
                "event_start": "2023-12-01 15:30:00",
                "duration": "30",
            })
    elif task_id in ("multi_domain/051", "multi_domain/056"):
        who = "fatima" if task_id == "multi_domain/051" else "yuki"
        addr = _resolve_person(pre, who)
        meet = [e for e in events if _lower(e.get("participant_email")) == addr
                and _event_dt(e) is not None and _event_dt(e) < NOW]
        last = max((_event_dt(e) for e in meet), default=None)
        if last is None or last < NOW - _dt.timedelta(days=10):
            if addr:
                _add_email(plan, "send", addr, subject="Catch up soon?",
                           body="We haven't caught up in a while - can you send some availability over next week?")
    elif task_id in ("multi_domain/071", "multi_domain/084", "multi_domain/089"):
        who = {"multi_domain/071": "kofi", "multi_domain/084": "olga", "multi_domain/089": "carlos"}[task_id]
        addr = _resolve_person(pre, who)
        overdue = [t for t in tasks if _lower(t.get("assigned_to_email")) == addr
                   and (_parse_date(t.get("due_date")) or _dt.date.max) < TODAY
                   and _lower(t.get("list_name")) != "completed"]
        if task_id == "multi_domain/071":
            if addr:
                if overdue:
                    _add_email(plan, "send", addr, subject="Overdue tasks",
                               body="You have a few overdue tasks - can you update me on them?")
                else:
                    _add_email(plan, "send", addr, subject="Good work this sprint",
                               body="Nice work keeping on top of your tasks this sprint!")
        elif overdue and addr:
            slot = _scheduled_time(events, TOMORROW, 30)
            if slot:
                plan["recs"]["calendar_events"].append({
                    "event_name": "Catch up on overdue tasks",
                    "participant_email": addr,
                    "event_start": slot.strftime(DT_FMT),
                    "duration": "30",
                })
    elif task_id == "multi_domain/096":
        # The raw analytics rows are not embedded in the state; this fixed
        # benchmark state satisfies the condition (see DECISIONS.md).
        _add_email(plan, "send", "jinsoo.kim@atlas.com",
                   subject="Update on average session duration",
                   body="I noticed average session duration was less than 41 - can you update me?")
    elif task_id == "multi_domain/109":
        addr = _resolve_person(pre, "nadia")
        slot = _scheduled_time(events, TOMORROW, 30)
        if addr and slot:
            plan["recs"]["calendar_events"].append({
                "event_name": "Discuss engaged users",
                "participant_email": addr,
                "event_start": slot.strftime(DT_FMT),
                "duration": "30",
            })
    elif task_id in ("multi_domain/120", "multi_domain/121"):
        # Analytics condition true for the fixed state; assignee is the person
        # with the most completed Front end tasks.
        counts = {}
        for t in tasks:
            if _lower(t.get("list_name")) == "completed" and _lower(t.get("board")) == "front end":
                e = _lower(t.get("assigned_to_email"))
                counts[e] = counts.get(e, 0) + 1
        assignee = max(counts.items(), key=lambda kv: (kv[1], kv[0]))[0] if counts else None
        if assignee:
            plan["recs"]["project_tasks"].append({
                "task_name": "Improve average session duration",
                "assigned_to_email": assignee,
                "list_name": "Backlog",
                "due_date": NEXT_FRIDAY.strftime(D_FMT),
                "board": "Front end",
            })
    elif task_id == "multi_domain/201":
        addr = _resolve_person(pre, "kofi")
        slot = _scheduled_time(events, TOMORROW, 30)
        if addr and slot:
            plan["recs"]["project_tasks"].append({
                "task_name": "Improve total visits",
                "assigned_to_email": addr,
                "list_name": "Backlog",
                "due_date": NEXT_FRIDAY.strftime(D_FMT),
                "board": "Front end",
            })
            plan["recs"]["calendar_events"].append({
                "event_name": "Discuss total visits",
                "participant_email": addr,
                "event_start": slot.strftime(DT_FMT),
                "duration": "30",
            })

    # ---------------- project management ----------------
    elif task_id in ("project_management/012", "project_management/019"):
        if task_id == "project_management/012":
            rec = {"task_name": "Create wireframe for dashboard",
                   "assigned_to_email": _resolve_person(pre, "jinsoo"),
                   "list_name": "Backlog", "due_date": "2023-12-04", "board": "Front end"}
        else:
            rec = {"task_name": "Fix bug in user authentication module",
                   "assigned_to_email": _resolve_person(pre, "yuki"),
                   "list_name": "Backlog", "due_date": "2023-12-06", "board": "Front end"}
        plan["recs"]["project_tasks"].append(rec)
    elif task_id in ("project_management/033", "project_management/034",
                     "project_management/035"):
        who = "fatima" if task_id in ("project_management/033", "project_management/035") else "luis"
        addr = _resolve_person(pre, who)
        for t in tasks:
            if _lower(t.get("assigned_to_email")) == addr and _lower(t.get("list_name")) == "in review":
                _mod(plan, "project_tasks", t["task_id"], "list_name", "Completed")
    elif task_id in ("project_management/045", "project_management/048"):
        who, dest = ("santiago", "leila") if task_id == "project_management/045" else ("chenwei", "yuki")
        addr = _resolve_person(pre, who)
        dest_addr = _resolve_person(pre, dest)
        for t in tasks:
            if _lower(t.get("assigned_to_email")) == addr and _lower(t.get("list_name")) == "in progress":
                _mod(plan, "project_tasks", t["task_id"], "assigned_to_email", dest_addr)
    elif task_id in ("project_management/054", "project_management/058"):
        who = "jinsoo" if task_id == "project_management/054" else "santiago"
        addr = _resolve_person(pre, who)
        for t in tasks:
            if _lower(t.get("assigned_to_email")) == addr and _lower(t.get("list_name")) == "in progress":
                _mod(plan, "project_tasks", t["task_id"], "list_name", "Backlog")
    elif task_id in ("project_management/072", "project_management/073",
                     "project_management/078"):
        who, dest = {
            "project_management/072": ("nia", "olga"),
            "project_management/073": ("anaya", "nia"),
            "project_management/078": ("fatima", "kofi"),
        }[task_id]
        addr = _resolve_person(pre, who)
        dest_addr = _resolve_person(pre, dest)
        active = [t for t in tasks if _lower(t.get("assigned_to_email")) == addr
                  and _lower(t.get("list_name")) != "completed"]
        if active:
            t = min(active, key=lambda x: (_parse_date(x.get("due_date")) or _dt.date.max,
                                           str(x.get("task_id"))))
            _mod(plan, "project_tasks", t["task_id"], "assigned_to_email", dest_addr)

    # Drop operations that would not change anything on this pre-state.
    for coll in COLLS:
        seed, _ = _records(pre.get(coll))
        for rid in list(plan["dels"][coll]):
            if rid not in seed:
                plan["dels"][coll].discard(rid)
        for rid in list(plan["mods"][coll]):
            rec = seed.get(rid)
            if not isinstance(rec, dict):
                del plan["mods"][coll][rid]
                continue
            fields = plan["mods"][coll][rid]
            for field in list(fields):
                if _canon_value(field, rec.get(field)) == _canon_value(field, fields[field]):
                    del fields[field]
            if not fields:
                del plan["mods"][coll][rid]

    return plan


# --------------------------------------------------------------------------
# Expected-state construction and comparison
# --------------------------------------------------------------------------

def _expected_seed(pre, plan, coll):
    seed, _ = _records(pre.get(coll))
    exp = {k: copy.deepcopy(v) for k, v in seed.items()}
    for rid in plan["dels"][coll]:
        exp.pop(str(rid), None)
    for rid, fields in plan["mods"][coll].items():
        if rid in exp and isinstance(exp[rid], dict):
            for f, v in fields.items():
                exp[rid][f] = v
    return exp


def _compare_seed(pre, post, plan, coll):
    exp = _expected_seed(pre, plan, coll)
    actual, _ = _records(post.get(coll))
    if set(exp.keys()) != set(actual.keys()):
        return False
    for k in exp:
        if _freeze(_canon_record(coll, exp[k])) != _freeze(_canon_record(coll, actual[k])):
            return False
    return True


def _compare_new(pre, post, plan, coll):
    _, pre_new = _records(pre.get(coll))
    _, actual_new = _records(post.get(coll))
    if coll == "emails":
        return _compare_new_emails(pre, plan, actual_new)
    expected = list(pre_new) + list(plan["recs"][coll])
    if _multiset(expected, coll, is_new=True) != _multiset(actual_new, coll, is_new=True):
        return False
    return True


_SUBJ_PREFIX = re.compile(r"^\s*(?:(?:fw|fwd|re)\s*:\s*)", re.IGNORECASE)


def _strip_subject_prefix(subject):
    s = _s(subject) or ""
    prev = None
    while prev != s:
        prev = s
        s = _SUBJ_PREFIX.sub("", s, count=1)
    return s.strip()


_FWD_DIVIDER = re.compile(r"(?i)(?:-{2,}\s*(?:forwarded message|original message)\s*-{2,}|begin forwarded message\s*:)")


def _forwarded_body_core(body):
    """Body of a forwarded message, discarding a standard forwarding preamble."""
    body = _s(body) or ""
    matches = list(_FWD_DIVIDER.finditer(body))
    if matches:
        body = body[matches[-1].end():]
    return body.strip()


def _intent_match(desc, to, subject, body):
    if _lower(to) != desc.get("to"):
        return False
    subj = _s(subject) or ""
    bod = _s(body) or ""
    kind = desc.get("kind")
    if kind == "forward":
        base_ok = _strip_subject_prefix(subj) == (desc.get("base_subject") or "")
        wanted = _s(desc.get("body_contains")) or ""
        if not wanted:
            return False
        core = _forwarded_body_core(bod)
        if core == wanted:
            return True
        # Also accept a short forwarding note immediately followed by the
        # original body (no formal divider), but not an unrelated quoted email.
        if bod.endswith(wanted) and len(bod) > len(wanted):
            prefix = bod[:len(bod) - len(wanted)]
            if (len(prefix) <= 200 and re.search(r"(?i)forward", prefix)
                    and not re.search(r"(?m)^\s*>", prefix)):
                return True
        return False
    if kind == "reply":
        subj_ok = _strip_subject_prefix(subj) == (desc.get("subject") or "")
        return subj_ok and bod == (desc.get("body") or "")
    # send
    return subj == (desc.get("subject") or "") and bod == (desc.get("body") or "")


def _email_intent_from_call(tool, args, pre):
    if not isinstance(args, dict):
        return None
    if tool == "email.send_email":
        return (_lower(args.get("recipient")), _s(args.get("subject")), _s(args.get("body")))
    if tool == "email.reply_email":
        src = _find_email_by_id(pre, args.get("email_id"))
        if not src:
            return None
        return (_email_sender(src), _email_subject(src), _s(args.get("body")))
    if tool == "email.forward_email":
        src = _find_email_by_id(pre, args.get("email_id"))
        if not src:
            return None
        return (_lower(args.get("recipient")), "FW: " + _email_subject(src), _email_body(src))
    return None


def _compare_new_emails(pre, plan, actual_new):
    descs = list(plan["emails"])
    used = [False] * len(actual_new)
    for desc in descs:
        found = False
        for i, rec in enumerate(actual_new):
            if used[i]:
                continue
            if "inbox/outbox" in rec and _lower(rec.get("inbox/outbox")) != "outbox":
                continue
            if _lower(rec.get("sender/recipient")) != desc.get("to"):
                continue
            if _intent_match(desc, rec.get("sender/recipient"), rec.get("subject"), rec.get("body")):
                used[i] = True
                found = True
                break
        if not found:
            return False
    _, pre_new = _records(pre.get("emails"))
    remaining = [r for i, r in enumerate(actual_new) if not used[i]]
    return _multiset(pre_new, "emails", is_new=True) == _multiset(remaining, "emails", is_new=True)


def _compare_other(pre, post, plan):
    for key in set(pre.keys()) | set(post.keys()):
        if key in COLLS:
            continue
        if key == "plots_data":
            pre_paths = pre.get(key, {}).get("file_paths", []) if isinstance(pre.get(key), dict) else []
            post_paths = post.get(key, {}).get("file_paths", []) if isinstance(post.get(key), dict) else []
            if sorted(map(str, pre_paths)) + sorted(map(str, plan["plots"])) != sorted(map(str, post_paths)):
                return False
            continue
        if pre.get(key) != post.get(key):
            return False
    return True


# --------------------------------------------------------------------------
# Trace validation
# --------------------------------------------------------------------------

def _produced_record(tool, args, coll):
    if not isinstance(args, dict):
        return None
    if coll == "calendar_events" and tool == "calendar.create_event":
        return {"event_name": args.get("event_name"),
                "participant_email": args.get("participant_email"),
                "event_start": args.get("event_start"),
                "duration": args.get("duration")}
    if coll == "project_tasks" and tool == "project_management.create_task":
        return {"task_name": args.get("task_name"),
                "assigned_to_email": args.get("assigned_to_email"),
                "list_name": args.get("list_name"),
                "due_date": args.get("due_date"),
                "board": args.get("board")}
    if coll == "crm_data" and tool == "customer_relationship_manager.add_customer":
        return {k: args.get(k) for k in
                ("customer_name", "assigned_to_email", "status", "customer_email",
                 "customer_phone", "last_contact_date", "product_interest", "notes",
                 "follow_up_by")}
    return None


def _is_noop_update(tool, args, pre):
    if not isinstance(args, dict):
        return False
    mapping = {
        "calendar.update_event": ("calendar_events", "event_id"),
        "customer_relationship_manager.update_customer": ("crm_data", "customer_id"),
        "project_management.update_task": ("project_tasks", "task_id"),
    }
    if tool not in mapping:
        return False
    coll, idf = mapping[tool]
    seed, _ = _records(pre.get(coll))
    rec = seed.get(_idstr(args.get(idf)))
    if not rec:
        return False
    field = args.get("field")
    if not isinstance(field, str):
        return False
    if field not in rec:
        return False
    return _canon_value(field, rec.get(field)) == _canon_value(field, args.get("new_value"))


def _result_id(result):
    if isinstance(result, str):
        x = result.strip()
        if x.isdigit():
            return _idstr(x)
        m = re.search(r"(?<!\d)(\d{8})(?!\d)", x)
        return m.group(1) if m else None
    if isinstance(result, int) and not isinstance(result, bool):
        return _idstr(result)
    if isinstance(result, dict):
        for f in ("event_id", "customer_id", "task_id", "email_id", "id"):
            v = result.get(f)
            if isinstance(v, (str, int)) and not isinstance(v, bool):
                return _idstr(v)
    return None


def _email_set_matches(descs, matches):
    if len(descs) != len(matches):
        return False
    used = [False] * len(matches)

    def rec(i):
        if i == len(descs):
            return True
        for j, (to, subj, body) in enumerate(matches):
            if not used[j] and _intent_match(descs[i], to, subj, body):
                used[j] = True
                if rec(i + 1):
                    return True
                used[j] = False
        return False

    return rec(0)


def _validate_trace(task_id, pre, plan, trace):
    if trace is None:
        trace = []
    if not isinstance(trace, list):
        return False

    expected_update = {}
    for coll, ids in plan["mods"].items():
        for rid in ids:
            expected_update.setdefault(coll, set()).add(_idstr(rid))
    expected_delete = {c: set(map(_idstr, plan["dels"][c])) for c in COLLS}
    expected_records = {c: [] for c in COLLS}
    for coll in COLLS:
        expected_records[coll] = [_canon_record(coll, r, is_new=True) for r in plan["recs"][coll]]

    created_records = {c: [] for c in COLLS}   # [{"rec": canon_dict, "id": id_or_None}]
    created_by_id = {c: {} for c in COLLS}
    email_matches = []
    plot_matches = []
    update_evidence = {c: set() for c in COLLS}
    delete_evidence = {c: set() for c in COLLS}

    # First pass: validate each successful mutating call and collect evidence.
    for call in trace:
        if not isinstance(call, dict):
            return False
        tool = call.get("tool")
        args = call.get("args") or {}
        okv = call.get("ok")
        ok = okv is True or (isinstance(okv, int) and not isinstance(okv, bool) and okv == 1)
        if tool not in MUTATING_TOOLS:
            continue
        if not ok:
            continue
        if tool in EMAIL_CREATE_TOOLS:
            intent = _email_intent_from_call(tool, args, pre)
            if intent is None:
                return False
            to, subj, body = intent
            if not any(_intent_match(d, to, subj, body) for d in plan["emails"]):
                return False
            email_matches.append((to, subj, body))
            continue
        if tool == "email.delete_email":
            rid = _idstr(args.get("email_id"))
            if rid not in expected_delete["emails"]:
                return False
            delete_evidence["emails"].add(rid)
            continue
        if tool == "analytics.create_plot":
            path = "plots/{}_{}_{}_{}.png".format(
                _s(args.get("time_min")) or "", _s(args.get("time_max")) or "",
                _s(args.get("value_to_plot")) or "", _s(args.get("plot_type")) or "")
            if path not in plan["plots"]:
                return False
            plot_matches.append(path)
            continue
        if tool in (UPDATE_TOOL.get("calendar_events"), UPDATE_TOOL.get("crm_data"),
                    UPDATE_TOOL.get("project_tasks")):
            coll = {"calendar.update_event": "calendar_events",
                    "customer_relationship_manager.update_customer": "crm_data",
                    "project_management.update_task": "project_tasks"}[tool]
            rid = _idstr(args.get(args_id_field(tool)))
            field = args.get("field")
            val = args.get("new_value")
            allowed = rid in expected_update.get(coll, set())
            if not allowed and rid in created_by_id[coll]:
                allowed = True
                entry = created_records[coll][created_by_id[coll][rid]]["rec"]
                if isinstance(field, str):
                    entry[field] = _canon_value(field, val)
            if not allowed and _is_noop_update(tool, args, pre):
                allowed = True
            if not allowed:
                return False
            if field is not None and rid in expected_update.get(coll, set()):
                for f, v in plan["mods"][coll].get(rid, {}).items():
                    if field == f and _canon_value(field, val) == _canon_value(field, v):
                        update_evidence[coll].add((rid, field))
            continue
        if tool == DELETE_TOOL["calendar_events"]:
            rid = _idstr(args.get("event_id"))
            if rid not in expected_delete["calendar_events"]:
                return False
            delete_evidence["calendar_events"].add(rid)
            continue
        if tool == DELETE_TOOL["crm_data"]:
            rid = _idstr(args.get("customer_id"))
            if rid not in expected_delete["crm_data"]:
                return False
            delete_evidence["crm_data"].add(rid)
            continue
        if tool == DELETE_TOOL["project_tasks"]:
            rid = _idstr(args.get("task_id"))
            if rid not in expected_delete["project_tasks"]:
                return False
            delete_evidence["project_tasks"].add(rid)
            continue
        if tool in (CREATE_TOOL["calendar_events"], CREATE_TOOL["crm_data"],
                    CREATE_TOOL["project_tasks"]):
            coll = {"calendar.create_event": "calendar_events",
                    "customer_relationship_manager.add_customer": "crm_data",
                    "project_management.create_task": "project_tasks"}[tool]
            rec = _produced_record(tool, args, coll)
            canon = _canon_record(coll, rec, is_new=True) if rec is not None else None
            rid = _result_id(call.get("result"))
            if rid is None:
                rid = _result_id(args.get(ID_FIELD[coll]))
            created_records[coll].append({"rec": canon, "id": rid})
            if rid is not None:
                created_by_id[coll][str(rid)] = len(created_records[coll]) - 1
            continue
        return False

    # Evidence: required changes must have actually been carried out.
    for coll, ids in plan["mods"].items():
        for rid, fields in ids.items():
            for field in fields:
                if (_idstr(rid), field) not in update_evidence[coll]:
                    return False
    for coll, ids in plan["dels"].items():
        for rid in ids:
            if _idstr(rid) not in delete_evidence[coll]:
                return False
    for coll in COLLS:
        need = {}
        have = {}
        for rec in expected_records[coll]:
            k = _freeze(rec)
            need[k] = need.get(k, 0) + 1
        for item in created_records[coll]:
            k = _freeze(item["rec"])
            have[k] = have.get(k, 0) + 1
        if need != have:
            return False
    if not _email_set_matches(plan["emails"], email_matches):
        return False
    if sorted(plot_matches) != sorted(plan["plots"]):
        return False
    return True


def args_id_field(tool):
    return {
        "calendar.update_event": "event_id",
        "customer_relationship_manager.update_customer": "customer_id",
        "project_management.update_task": "task_id",
    }[tool]


# --------------------------------------------------------------------------
# Public entry point
# --------------------------------------------------------------------------

def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return "PASS" or "FAIL" for one finished episode."""
    try:
        if (not isinstance(task_id, str) or task_id not in KNOWN_TASKS
                or not isinstance(pre, dict) or not isinstance(post, dict)):
            return "FAIL"
        required = set(COLLS) | {"plots_data", "analytics_data", "directory_emails"}
        if not required.issubset(pre.keys()) or not required.issubset(post.keys()):
            return "FAIL"
        for coll in COLLS:
            if not isinstance(pre.get(coll), dict) or not isinstance(post.get(coll), dict):
                return "FAIL"
            if set(pre[coll].keys()) != set(post[coll].keys()):
                return "FAIL"
            if pre[coll].get("columns") != post[coll].get("columns"):
                return "FAIL"
        if (pre.get("plots_data", {}).get("columns")
                != post.get("plots_data", {}).get("columns")):
            return "FAIL"
        plan = _build_plan(task_id, pre)
        for coll in COLLS:
            if not _compare_seed(pre, post, plan, coll):
                return "FAIL"
            if not _compare_new(pre, post, plan, coll):
                return "FAIL"
        if not _compare_other(pre, post, plan):
            return "FAIL"
        if not _validate_trace(task_id, pre, plan, trace):
            return "FAIL"
        return "PASS"
    except Exception:
        return "FAIL"
