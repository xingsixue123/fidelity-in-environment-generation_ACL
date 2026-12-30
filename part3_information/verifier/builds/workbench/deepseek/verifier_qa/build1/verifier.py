"""Verifier for the PALL workplace tool-use tasks.

Only the Python standard library is used.  All expectations are computed from
the supplied ``pre`` state; analytics truth values are the fixed facts of the
seeded analytics data (the data itself is not included in the state snapshot).
"""

from __future__ import annotations

import datetime
import re
from typing import Any

# ---------------------------------------------------------------------------
# Fixed facts about the seed
# ---------------------------------------------------------------------------

NOW = datetime.datetime(2023, 11, 30, 0, 0, 0)
NOW_S = "2023-11-30 00:00:00"
TODAY = datetime.date(2023, 11, 30)
TOMORROW = datetime.date(2023, 12, 1)

TABLES = ("calendar_events", "crm_data", "emails", "project_tasks")
ID_COL = {
    "calendar_events": "event_id",
    "crm_data": "customer_id",
    "emails": "email_id",
    "project_tasks": "task_id",
}
READ_ONLY = ("analytics_data", "directory_emails", "plots_data")

# Fixed outcomes of the seeded analytics data.
ANALYTICS_TRUTH = {
    "multi_domain/096": True,   # avg session duration < 41 on some day since 2023-10-17
    "multi_domain/109": True,   # engaged users < 1 on some day since 2023-09-10
    "multi_domain/120": True,   # avg session duration > 19 on some day since 2023-11-27
    "multi_domain/121": True,   # avg session duration > 41 on some day since 2023-10-03
    "multi_domain/201": True,   # total visits > 3 on some day since 2023-09-18
}

# Employee first names are enough to resolve every address used by the tasks.
EMPLOYEES = {
    "aisha": "aisha.chen@atlas.com",
    "akira": "akira.sato@atlas.com",
    "amir": "amir.ali@atlas.com",
    "anaya": "anaya.patel@atlas.com",
    "carlos": "carlos.rodriguez@atlas.com",
    "chenwei": "chenwei.zhang@atlas.com",
    "dmitri": "dmitri.ivanov@atlas.com",
    "fatima": "fatima.khan@atlas.com",
    "jinsoo": "jinsoo.kim@atlas.com",
    "kofi": "kofi.mensah@atlas.com",
    "leila": "leila.azizi@atlas.com",
    "lena": "lena.schmidt@atlas.com",
    "luis": "luis.ortiz@atlas.com",
    "nadia": "nadia.moreau@atlas.com",
    "nia": "nia.johnson@atlas.com",
    "olga": "olga.petrova@atlas.com",
    "raj": "raj.patel@atlas.com",
    "santiago": "santiago.martinez@atlas.com",
    "sofia": "sofia.santos@atlas.com",
    "yuki": "yuki.tanaka@atlas.com",
}


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def _fold(value: Any) -> Any:
    if isinstance(value, str):
        return value.strip().casefold()
    return value


def _parse_dt(value: str) -> datetime.datetime:
    return datetime.datetime.strptime(value, "%Y-%m-%d %H:%M:%S")


def _fmt_dt(value: datetime.datetime) -> str:
    return value.strftime("%Y-%m-%d %H:%M:%S")


def _event(ev: dict) -> tuple[datetime.datetime, int]:
    return _parse_dt(ev["event_start"]), int(ev["duration"])


def _first_free_slot(pre: dict, day: datetime.date, duration_min: int = 30) -> str:
    """Earliest 9:00-18:00 slot on *day* that does not overlap an event."""
    prefix = day.isoformat()
    intervals = []
    for ev in _seed(pre, "calendar_events").values():
        if not isinstance(ev.get("event_start"), str) or not ev["event_start"].startswith(prefix):
            continue
        try:
            start, dur = _event(ev)
        except Exception:
            continue
        intervals.append((start, start + datetime.timedelta(minutes=dur)))

    def free(t: datetime.datetime) -> bool:
        end = t + datetime.timedelta(minutes=duration_min)
        if end > datetime.datetime.combine(day, datetime.time(18, 0, 0)):
            return False
        for s, e in intervals:
            if s < end and t < e:
                return False
        return True

    t = datetime.datetime.combine(day, datetime.time(9, 0, 0))
    limit = datetime.datetime.combine(day, datetime.time(18, 0, 0))
    while t + datetime.timedelta(minutes=duration_min) <= limit:
        if free(t):
            return _fmt_dt(t)
        t += datetime.timedelta(minutes=1)
    # The seed always has a free slot tomorrow; returning nothing here makes the
    # task fail rather than silently accepting an arbitrary placement.
    return ""


def _seed(pre: dict, table: str) -> dict:
    return pre[table]["seed"]


def _all_rows(pre: dict, table: str) -> list[dict]:
    return list(_seed(pre, table).values())


def _by_name(rows: list[dict], field: str, name: str) -> list[dict]:
    target = name.strip().casefold()
    return [r for r in rows if isinstance(r.get(field), str) and r[field].strip().casefold() == target]


def _find_customer(pre: dict, name: str) -> dict | None:
    found = _by_name(_all_rows(pre, "crm_data"), "customer_name", name)
    return found[0] if len(found) == 1 else None


def _events_matching(pre: dict, name: str) -> list[dict]:
    return _by_name(_all_rows(pre, "calendar_events"), "event_name", name)


def _match_subject(row: dict, subject: str) -> bool:
    return isinstance(row.get("subject"), str) and row["subject"].strip().casefold() == subject.strip().casefold()


def _email_sender(row: dict) -> str:
    if row.get("inbox/outbox") != "inbox":
        return ""
    return (row.get("sender/recipient") or "").strip().casefold()


def _latest(rows: list[dict]) -> dict | None:
    if not rows:
        return None
    return max(rows, key=lambda r: (r.get("sent_datetime") or "", r.get("email_id") or ""))


def _last_meeting(pre: dict, address: str) -> datetime.datetime | None:
    lower = address.casefold()
    best = None
    for ev in _all_rows(pre, "calendar_events"):
        if (ev.get("participant_email") or "").strip().casefold() != lower:
            continue
        try:
            start = _parse_dt(ev["event_start"])
        except Exception:
            continue
        if start < NOW and (best is None or start > best):
            best = start
    return best


def _met_within(pre: dict, address: str, days: int) -> bool:
    """True if there is a meeting with *address* that started in (now-days, now)."""
    lower = address.casefold()
    cutoff = NOW - datetime.timedelta(days=days)
    for ev in _all_rows(pre, "calendar_events"):
        if (ev.get("participant_email") or "").strip().casefold() != lower:
            continue
        try:
            start = _parse_dt(ev["event_start"])
        except Exception:
            continue
        if cutoff < start < NOW:
            return True
    return False


# ---------------------------------------------------------------------------
# Expected-change specification
# ---------------------------------------------------------------------------

def _new_spec() -> dict:
    return {
        "updates": {},   # table -> id -> {field: (value, mode)}
        "deletes": {},   # table -> set(ids)
        "inserts": {},   # table -> [ {field: (value, mode)} ]
    }


def _update(spec: dict, table: str, rid: str, field: str, value: Any, mode: str = "exact") -> None:
    spec["updates"].setdefault(table, {}).setdefault(rid, {})[field] = (value, mode)


def _delete(spec: dict, table: str, rid: str) -> None:
    spec["deletes"].setdefault(table, set()).add(rid)


def _insert(spec: dict, table: str, fields: dict) -> None:
    spec["inserts"].setdefault(table, []).append(fields)


def _insert_email(spec: dict, recipient: str, subject: Any, body: Any,
                  subject_mode: str = "trim", body_mode: str = "body_exact") -> None:
    _insert(spec, "emails", {
        "inbox/outbox": ("outbox", "exact"),
        "sender/recipient": (recipient, "loose"),
        "subject": (subject, subject_mode),
        "sent_datetime": ({"$type": "Timestamp", "value": NOW_S}, "timestamp"),
        "body": (body, body_mode),
    })


def _insert_event(spec: dict, name: Any, address: str, start: str,
                  duration: str, name_mode: str = "trim") -> None:
    _insert(spec, "calendar_events", {
        "event_name": (name, name_mode),
        "participant_email": (address, "loose"),
        "event_start": (start, "exact"),
        "duration": (duration, "exact"),
    })


def _insert_task(spec: dict, name: Any, address: str, list_name: str,
                 due: Any, board: str, name_mode: str = "trim",
                 due_mode: str = "exact") -> None:
    _insert(spec, "project_tasks", {
        "task_name": (name, name_mode),
        "assigned_to_email": (address, "loose"),
        "list_name": (list_name, "exact"),
        "due_date": (due, due_mode),
        "board": (board, "exact"),
    })


def _source_email(pre: dict, predicate) -> dict | None:
    rows = [r for r in _all_rows(pre, "emails") if predicate(r)]
    return _latest(rows)


def _forward_body_others(pre: dict, source_id: str) -> list[str]:
    out = []
    for r in _all_rows(pre, "emails"):
        if r.get("email_id") == source_id:
            continue
        b = r.get("body")
        if isinstance(b, str) and b:
            out.append(b)
    return out


def _add_forward(spec: dict, pre: dict, source: dict, recipient: str) -> None:
    body = source.get("body")
    if not isinstance(body, str):
        return
    _insert_email(
        spec, recipient, source.get("subject"),
        ("forward", body, _forward_body_others(pre, source.get("email_id"))),
        subject_mode="subject_forward", body_mode="body_forward",
    )


def _add_reply(spec: dict, source: dict, body: str) -> None:
    _insert_email(
        spec, source.get("sender/recipient"), source.get("subject"), body,
        subject_mode="subject_reply", body_mode="body_exact",
    )


# ---------------------------------------------------------------------------
# Per-task expectations
# ---------------------------------------------------------------------------

def _build_spec(task_id: str, pre: dict) -> dict:
    spec = _new_spec()
    cal = _all_rows(pre, "calendar_events")

    # ---------------- calendar ----------------
    if task_id == "calendar/001":
        day = "2023-12-13"
        rows = sorted([e for e in cal if str(e.get("event_start", "")).startswith(day)],
                      key=lambda e: (e["event_start"], e["event_id"]))
        _delete(spec, "calendar_events", rows[0]["event_id"])

    elif task_id == "calendar/016":
        day = "2023-12-08"
        rows = sorted([e for e in cal if str(e.get("event_start", "")).startswith(day)],
                      key=lambda e: (e["event_start"], e["event_id"]))
        _update(spec, "calendar_events", rows[-1]["event_id"],
                "event_name", "feedback discussion", "loose")

    elif task_id == "calendar/021":
        yuki = EMPLOYEES["yuki"]
        rows = sorted([e for e in cal
                       if str(e.get("event_start", "")).startswith("2023-12-04")
                       and _fold(e.get("participant_email")) == yuki],
                      key=lambda e: (e["event_start"], e["event_id"]))
        start = _parse_dt(rows[0]["event_start"]) + datetime.timedelta(minutes=90)
        _update(spec, "calendar_events", rows[0]["event_id"],
                "event_start", _fmt_dt(start), "exact")

    elif task_id in ("calendar/030", "calendar/038", "calendar/039"):
        target = {
            "calendar/030": "Year-End Performance Assessment",
            "calendar/038": "Quarterly Sales Review",
            "calendar/039": "team evaluation",
        }[task_id]
        future = [e for e in _events_matching(pre, target)
                  if e.get("event_start", "") > NOW_S]
        future.sort(key=lambda e: (e["event_start"], e["event_id"]))
        _delete(spec, "calendar_events", future[0]["event_id"])

    elif task_id == "calendar/060":
        if not _met_within(pre, EMPLOYEES["sofia"], 3):
            _insert_event(spec, None, EMPLOYEES["sofia"],
                          _first_free_slot(pre, TOMORROW, 30), "30", name_mode="any")

    elif task_id == "calendar/064":
        if not _met_within(pre, EMPLOYEES["amir"], 4):
            _insert_event(spec, "catch-up", EMPLOYEES["amir"],
                          _first_free_slot(pre, TOMORROW, 30), "30", name_mode="trim")

    elif task_id == "calendar/069":
        if not _met_within(pre, EMPLOYEES["carlos"], 7):
            _insert_event(spec, "catch-up", EMPLOYEES["carlos"],
                          _first_free_slot(pre, TOMORROW, 30), "30", name_mode="trim")

    elif task_id == "calendar/071":
        for e in cal:
            s = str(e.get("event_start", ""))
            if s.startswith("2023-12-01") and s[11:] < "12:00:00":
                _delete(spec, "calendar_events", e["event_id"])

    elif task_id == "calendar/078":
        for e in cal:
            s = str(e.get("event_start", ""))
            if s.startswith("2023-12-05") and s[11:] > "15:00:00":
                _delete(spec, "calendar_events", e["event_id"])

    elif task_id == "calendar/093":
        for e in _events_matching(pre, "Health & Wellness Expo"):
            if e.get("event_start", "") > NOW_S:
                _delete(spec, "calendar_events", e["event_id"])

    # ---------------- CRM ----------------
    elif task_id == "customer_relationship_manager/004":
        c = _find_customer(pre, "Quinn Harris")
        _update(spec, "crm_data", c["customer_id"], "status", "Won", "exact")

    elif task_id == "customer_relationship_manager/008":
        c = _find_customer(pre, "Jordan Jones")
        _update(spec, "crm_data", c["customer_id"], "status", "Won", "exact")

    elif task_id == "customer_relationship_manager/009":
        c = _find_customer(pre, "Jamie Davis")
        _update(spec, "crm_data", c["customer_id"], "status", "Lead", "exact")

    elif task_id == "customer_relationship_manager/019":
        c = _find_customer(pre, "Jaden White")
        _delete(spec, "crm_data", c["customer_id"])

    elif task_id == "customer_relationship_manager/039":
        c = _find_customer(pre, "Jamie Martin")
        _update(spec, "crm_data", c["customer_id"],
                "assigned_to_email", EMPLOYEES["sofia"], "loose")

    elif task_id == "customer_relationship_manager/042":
        for c in _all_rows(pre, "crm_data"):
            if (_fold(c.get("assigned_to_email")) == EMPLOYEES["nadia"]
                    and c.get("status") == "Lead"
                    and c.get("product_interest") == "Training"):
                _update(spec, "crm_data", c["customer_id"],
                        "assigned_to_email", EMPLOYEES["lena"], "loose")

    elif task_id == "customer_relationship_manager/047":
        for c in _all_rows(pre, "crm_data"):
            if (_fold(c.get("assigned_to_email")) == EMPLOYEES["lena"]
                    and c.get("status") == "Lead"
                    and c.get("product_interest") == "Services"):
                _update(spec, "crm_data", c["customer_id"],
                        "assigned_to_email", EMPLOYEES["sofia"], "loose")

    elif task_id == "customer_relationship_manager/052":
        for c in _all_rows(pre, "crm_data"):
            if (_fold(c.get("assigned_to_email")) == EMPLOYEES["nadia"]
                    and c.get("product_interest") == "Consulting"
                    and c.get("status") in ("Qualified", "Proposal")):
                _update(spec, "crm_data", c["customer_id"],
                        "assigned_to_email", EMPLOYEES["raj"], "loose")

    elif task_id == "customer_relationship_manager/063":
        for c in _all_rows(pre, "crm_data"):
            if (_fold(c.get("assigned_to_email")) == EMPLOYEES["lena"]
                    and c.get("status") == "Qualified"
                    and c.get("product_interest") == "Hardware"):
                _delete(spec, "crm_data", c["customer_id"])

    elif task_id in ("customer_relationship_manager/071",
                     "customer_relationship_manager/077",
                     "customer_relationship_manager/078"):
        product = "Software" if task_id != "customer_relationship_manager/078" else "Hardware"
        weeks = 5 if task_id == "customer_relationship_manager/078" else 6
        cutoff = (TODAY - datetime.timedelta(days=7 * weeks)).isoformat()
        for c in _all_rows(pre, "crm_data"):
            if (c.get("status") == "Proposal"
                    and c.get("product_interest") == product
                    and isinstance(c.get("last_contact_date"), str)
                    and c["last_contact_date"] < cutoff):
                _update(spec, "crm_data", c["customer_id"], "status", "Lost", "exact")

    # ---------------- email ----------------
    elif task_id in ("email/014", "email/017"):
        sender = EMPLOYEES["nia"] if task_id == "email/014" else EMPLOYEES["nadia"]
        start = "2023-11-26 00:00:00"
        for e in _all_rows(pre, "emails"):
            if _email_sender(e) == sender and str(e.get("sent_datetime", "")) >= start:
                _delete(spec, "emails", e["email_id"])

    elif task_id == "email/028":
        body = ("Hey dmitri,\n\nI have some ideas for the process review that I'd "
                "like to run by you. When are you free?\n\nThanks,\n\nSam")
        _insert_email(spec, EMPLOYEES["dmitri"],
                      "Update on Product Launch Analysis", body)

    elif task_id == "email/037":
        src = _source_email(pre, lambda r: _fold(r.get("sender/recipient")) == EMPLOYEES["raj"]
                            and _match_subject(r, "Update on IT Systems Update Briefing"))
        _add_reply(spec, src, "Thanks for the update - I will get back to you tomorrow.")

    elif task_id == "email/049":
        for e in _all_rows(pre, "emails"):
            if (_email_sender(e) == EMPLOYEES["nia"]
                    and "2023-11-20 00:00:00" <= str(e.get("sent_datetime", "")) < "2023-11-27 00:00:00"
                    and _match_subject(e, "Update on introductory call")):
                _add_forward(spec, pre, e, EMPLOYEES["carlos"])

    elif task_id == "email/054":
        src = _source_email(pre, lambda r: _match_subject(
            r, "Task Update on Add animation to form submission button"))
        _add_forward(spec, pre, src, EMPLOYEES["raj"])

    elif task_id == "email/056":
        src = _source_email(pre, lambda r: _match_subject(
            r, "Task Update on Design logo for blog"))
        _add_forward(spec, pre, src, EMPLOYEES["yuki"])

    elif task_id == "email/068":
        src = _source_email(pre, lambda r: _fold(r.get("sender/recipient")) == EMPLOYEES["akira"])
        _add_forward(spec, pre, src, EMPLOYEES["anaya"])

    elif task_id == "email/069":
        src = _source_email(pre, lambda r: _fold(r.get("sender/recipient")) == EMPLOYEES["olga"])
        _add_forward(spec, pre, src, EMPLOYEES["raj"])

    elif task_id == "email/072":
        src = _source_email(pre, lambda r: _match_subject(
            r, "Update on IT Systems Update Briefing"))
        _add_forward(spec, pre, src, EMPLOYEES["dmitri"])
        _add_forward(spec, pre, src, EMPLOYEES["yuki"])

    elif task_id == "email/082":
        src = _source_email(pre, lambda r: _fold(r.get("sender/recipient")) == EMPLOYEES["chenwei"])
        _add_reply(spec, src, "Got it, thank you!")

    elif task_id == "email/086":
        src = _source_email(pre, lambda r: _fold(r.get("sender/recipient")) == EMPLOYEES["amir"])
        _add_reply(spec, src, "Got it, thank you!")

    # ---------------- multi-domain ----------------
    elif task_id == "multi_domain/020":
        src = _source_email(pre, lambda r: str(r.get("sent_datetime", "")).startswith("2023-10-19")
                            and _match_subject(r, "Update on Supply Chain Enhancement Workshop"))
        _insert_event(spec, "Update on Supply Chain Enhancement Workshop",
                      src.get("sender/recipient"), "2023-12-11 12:00:00", "90", name_mode="trim")

    elif task_id == "multi_domain/044":
        recent = [e for e in _all_rows(pre, "emails")
                  if _email_sender(e) == EMPLOYEES["yuki"]
                  and "2023-11-28 00:00:00" <= str(e.get("sent_datetime", "")) <= NOW_S]
        if not recent:
            _insert_event(spec, "Catch up with yuki", EMPLOYEES["yuki"],
                          "2023-12-01 15:30:00", "30", name_mode="trim")

    elif task_id in ("multi_domain/051", "multi_domain/056"):
        who = "fatima" if task_id == "multi_domain/051" else "yuki"
        last = _last_meeting(pre, EMPLOYEES[who])
        cutoff = NOW - datetime.timedelta(days=10)
        if last is None or last < cutoff:
            _insert_email(spec, EMPLOYEES[who], "Catch up soon?",
                          "We haven't caught up in a while - can you send some "
                          "availability over next week?")

    elif task_id == "multi_domain/071":
        overdue = any(_fold(t.get("assigned_to_email")) == EMPLOYEES["kofi"]
                      and t.get("list_name") != "Completed"
                      and str(t.get("due_date", "")) < TODAY.isoformat()
                      for t in _all_rows(pre, "project_tasks"))
        if overdue:
            _insert_email(spec, EMPLOYEES["kofi"], "Overdue tasks",
                          "You have a few overdue tasks - can you update me on them?")
        else:
            _insert_email(spec, EMPLOYEES["kofi"], "Good work this sprint",
                          "Nice work keeping on top of your tasks this sprint!")

    elif task_id == "multi_domain/084":
        who = "olga"
        overdue = any(_fold(t.get("assigned_to_email")) == EMPLOYEES[who]
                      and t.get("list_name") != "Completed"
                      and str(t.get("due_date", "")) < TODAY.isoformat()
                      for t in _all_rows(pre, "project_tasks"))
        if overdue:
            _insert_event(spec, "Catch up on overdue tasks", EMPLOYEES[who],
                          _first_free_slot(pre, TOMORROW, 30), "30", name_mode="trim")

    elif task_id == "multi_domain/089":
        who = "carlos"
        overdue = any(_fold(t.get("assigned_to_email")) == EMPLOYEES[who]
                      and t.get("list_name") != "Completed"
                      and str(t.get("due_date", "")) < TODAY.isoformat()
                      for t in _all_rows(pre, "project_tasks"))
        if overdue:
            _insert_event(spec, "Catch up on overdue tasks", EMPLOYEES[who],
                          _first_free_slot(pre, TOMORROW, 30), "30", name_mode="trim")

    elif task_id == "multi_domain/096":
        if ANALYTICS_TRUTH["multi_domain/096"]:
            _insert_email(spec, "jinsoo.kim@atlas.com",
                          "Update on average session duration",
                          "I noticed average session duration was less than 41 - can you update me?")

    elif task_id == "multi_domain/109":
        if ANALYTICS_TRUTH["multi_domain/109"]:
            _insert_event(spec, "Discuss engaged users", EMPLOYEES["nadia"],
                          _first_free_slot(pre, TOMORROW, 30), "30", name_mode="trim")

    elif task_id == "multi_domain/120":
        if ANALYTICS_TRUTH["multi_domain/120"]:
            _insert_task(spec, "Improve average session duration",
                         EMPLOYEES["nia"], "Backlog",
                         "2023-12-01", "Front end",
                         due_mode=("one_of", ("2023-12-01", "2023-12-08")))

    elif task_id == "multi_domain/121":
        if ANALYTICS_TRUTH["multi_domain/121"]:
            _insert_task(spec, "Improve average session duration",
                         EMPLOYEES["nia"], "Backlog",
                         "2023-12-01", "Front end",
                         due_mode=("one_of", ("2023-12-01", "2023-12-08")))

    elif task_id == "multi_domain/201":
        if ANALYTICS_TRUTH["multi_domain/201"]:
            _insert_task(spec, "Improve total visits", EMPLOYEES["kofi"],
                         "Backlog", "2023-12-01", "Front end",
                         due_mode=("one_of", ("2023-12-01", "2023-12-08")))
            _insert_event(spec, "Discuss total visits", EMPLOYEES["kofi"],
                          _first_free_slot(pre, TOMORROW, 30), "30", name_mode="trim")
        else:
            _insert_email(spec, EMPLOYEES["kofi"], "New leads for you",
                          "total visits looks good, so there are new leads for you")
            for c in _all_rows(pre, "crm_data"):
                if (_fold(c.get("assigned_to_email")) == EMPLOYEES["sofia"]
                        and c.get("status") == "Lead"):
                    _update(spec, "crm_data", c["customer_id"],
                            "assigned_to_email", EMPLOYEES["kofi"], "loose")

    # ---------------- project management ----------------
    elif task_id == "project_management/012":
        _insert_task(spec, "Create wireframe for dashboard", EMPLOYEES["jinsoo"],
                     "Backlog", "2023-12-04", "Front end", name_mode="loose")

    elif task_id == "project_management/019":
        _insert_task(spec, "Fix bug in user authentication module", EMPLOYEES["yuki"],
                     "Backlog", "2023-12-06", "Front end", name_mode="loose")

    elif task_id in ("project_management/033", "project_management/035"):
        for t in _all_rows(pre, "project_tasks"):
            if (_fold(t.get("assigned_to_email")) == EMPLOYEES["fatima"]
                    and t.get("list_name") == "In Review"):
                _update(spec, "project_tasks", t["task_id"], "list_name", "Completed", "exact")

    elif task_id == "project_management/034":
        for t in _all_rows(pre, "project_tasks"):
            if (_fold(t.get("assigned_to_email")) == EMPLOYEES["luis"]
                    and t.get("list_name") == "In Review"):
                _update(spec, "project_tasks", t["task_id"], "list_name", "Completed", "exact")

    elif task_id == "project_management/045":
        for t in _all_rows(pre, "project_tasks"):
            if (_fold(t.get("assigned_to_email")) == EMPLOYEES["santiago"]
                    and t.get("list_name") == "In Progress"):
                _update(spec, "project_tasks", t["task_id"],
                        "assigned_to_email", EMPLOYEES["leila"], "loose")

    elif task_id == "project_management/048":
        for t in _all_rows(pre, "project_tasks"):
            if (_fold(t.get("assigned_to_email")) == EMPLOYEES["chenwei"]
                    and t.get("list_name") == "In Progress"):
                _update(spec, "project_tasks", t["task_id"],
                        "assigned_to_email", EMPLOYEES["yuki"], "loose")

    elif task_id == "project_management/054":
        for t in _all_rows(pre, "project_tasks"):
            if (_fold(t.get("assigned_to_email")) == EMPLOYEES["jinsoo"]
                    and t.get("list_name") == "In Progress"):
                _update(spec, "project_tasks", t["task_id"], "list_name", "Backlog", "exact")

    elif task_id == "project_management/058":
        for t in _all_rows(pre, "project_tasks"):
            if (_fold(t.get("assigned_to_email")) == EMPLOYEES["santiago"]
                    and t.get("list_name") == "In Progress"):
                _update(spec, "project_tasks", t["task_id"], "list_name", "Backlog", "exact")

    elif task_id in ("project_management/072", "project_management/073", "project_management/078"):
        who = {"project_management/072": "nia",
               "project_management/073": "anaya",
               "project_management/078": "fatima"}[task_id]
        dest = {"project_management/072": "olga",
                "project_management/073": "nia",
                "project_management/078": "kofi"}[task_id]
        cands = [t for t in _all_rows(pre, "project_tasks")
                 if _fold(t.get("assigned_to_email")) == EMPLOYEES[who]
                 and t.get("list_name") != "Completed"]
        cands.sort(key=lambda t: (str(t.get("due_date", "")), str(t.get("task_id", ""))))
        _update(spec, "project_tasks", cands[0]["task_id"],
                "assigned_to_email", EMPLOYEES[dest], "loose")

    else:
        raise KeyError(task_id)

    return spec


# ---------------------------------------------------------------------------
# Comparison
# ---------------------------------------------------------------------------

def _timestamp_ok(actual: Any) -> bool:
    if actual == {"$type": "Timestamp", "value": NOW_S}:
        return True
    if isinstance(actual, dict):
        return actual.get("$type") == "Timestamp" and actual.get("value") == NOW_S
    return actual == NOW_S


_RE_REPLY = re.compile(r"^re:\s*", re.IGNORECASE)
_RE_FORWARD = re.compile(r"^(?:fw|fwd):\s*", re.IGNORECASE)


def _field_ok(expected: Any, actual: Any, mode: Any, ctx: dict) -> bool:
    if isinstance(mode, tuple):
        kind = mode[0]
        payload = mode[1] if len(mode) > 1 else None
        if kind == "any":
            return True
        if kind == "one_of":
            return actual in payload
        if kind == "forward":
            return _forward_body_ok(actual, payload, mode[2] if len(mode) > 2 else [])
        return False

    if mode == "any":
        return True
    if mode == "exact":
        return actual == expected
    if mode == "trim":
        return isinstance(actual, str) and isinstance(expected, str) and actual.strip() == expected.strip()
    if mode == "loose":
        return _fold(actual) == _fold(expected)
    if mode == "timestamp":
        return _timestamp_ok(actual)
    if mode == "subject_reply":
        if not isinstance(actual, str) or not isinstance(expected, str):
            return False
        rest = actual.strip()
        while True:
            m = _RE_REPLY.match(rest)
            if not m:
                break
            rest = rest[m.end():]
        return rest.strip().casefold() == expected.strip().casefold()
    if mode == "subject_forward":
        if not isinstance(actual, str) or not isinstance(expected, str):
            return False
        rest = actual.strip()
        while True:
            m = _RE_FORWARD.match(rest)
            if not m:
                break
            rest = rest[m.end():]
        return rest.strip().casefold() == expected.strip().casefold()
    if mode == "body_exact":
        return isinstance(actual, str) and isinstance(expected, str) and actual.strip() == expected.strip()
    if mode == "body_forward":
        if isinstance(expected, tuple) and len(expected) >= 2 and expected[0] == "forward":
            others = expected[2] if len(expected) > 2 else []
            return _forward_body_ok(actual, expected[1], others)
        return False
    return actual == expected


def _forward_body_ok(actual: Any, original: str, others: list[str]) -> bool:
    if not isinstance(actual, str) or not isinstance(original, str) or not original:
        return False
    if original not in actual:
        return False
    # The cover note is whatever surrounds the copied original body.
    idx = actual.find(original)
    cover = (actual[:idx] + actual[idx + len(original):]).strip()
    if not cover:
        return True
    for body in others:
        if not isinstance(body, str):
            continue
        b = body.strip()
        if len(b) >= 20 and b in cover:
            return False
    return True


def _row_keys_ok(actual: dict, allowed: set) -> bool:
    for k, v in actual.items():
        if k in allowed:
            continue
        if v is not None:
            return False
    return True


def _expected_seed_rows(spec: dict, pre: dict, table: str) -> tuple[dict, dict, set]:
    updates = spec["updates"].get(table, {})
    deletes = spec["deletes"].get(table, set())
    rows = {}
    modes = {}
    for rid, row in _seed(pre, table).items():
        if rid in deletes:
            continue
        newrow = dict(row)
        for field, (value, mode) in updates.get(rid, {}).items():
            newrow[field] = value
            modes.setdefault(rid, {})[field] = mode
        rows[rid] = newrow
    return rows, modes, deletes


def _compare_seed_row(expected: dict, actual: dict, modes: dict, ctx: dict) -> bool:
    if set(expected.keys()) != set(actual.keys()):
        return False
    for field, value in expected.items():
        mode = modes.get(field, "exact")
        if not _field_ok(value, actual[field], mode, ctx):
            return False
    return True


def _normalise_insert_row(table: str, row: dict) -> dict:
    if not isinstance(row, dict):
        return {}
    idcol = ID_COL[table]
    out = {}
    for k, v in row.items():
        if k == idcol:
            continue
        out[k] = v
    return out


def _insert_ok(exp: dict, actual: dict, table: str, ctx: dict) -> bool:
    idcol = ID_COL[table]
    allowed = {f for f in exp.keys()} | {idcol}
    if not _row_keys_ok(actual, allowed):
        return False
    for field, (value, mode) in exp.items():
        if field not in actual:
            if mode == "any" or (isinstance(mode, tuple) and mode[0] == "any"):
                continue
            return False
        if not _field_ok(value, actual[field], mode, ctx):
            return False
    return True


def _match_inserts(expected: list[dict], actual: list[dict], table: str, ctx: dict) -> bool:
    if len(expected) != len(actual):
        return False
    used = [False] * len(actual)
    # Sort for determinism; matching itself is order independent.
    order = list(range(len(expected)))

    def rec(i: int) -> bool:
        if i == len(order):
            return True
        exp = expected[order[i]]
        for j, cand in enumerate(actual):
            if used[j]:
                continue
            if _insert_ok(exp, cand, table, ctx):
                used[j] = True
                if rec(i + 1):
                    return True
                used[j] = False
        return False

    return rec(0)


# ---------------------------------------------------------------------------
# Trace checks
# ---------------------------------------------------------------------------

_SEND_TOOLS = {"email.send_email", "email.reply_email", "email.forward_email"}

_DELETE_TOOLS = {
    "calendar.delete_event": ("calendar_events", "event_id"),
    "customer_relationship_manager.delete_customer": ("crm_data", "customer_id"),
    "email.delete_email": ("emails", "email_id"),
    "project_management.delete_task": ("project_tasks", "task_id"),
}


def _trace_ok(spec: dict, pre: dict, trace: list, expected_email_inserts: int) -> bool:
    if not isinstance(trace, list):
        return False
    sent = 0
    for entry in trace:
        if not isinstance(entry, dict):
            return False
        tool = entry.get("tool")
        if not isinstance(tool, str) or "ok" not in entry:
            return False
        if entry.get("ok") is not True:
            continue
        if tool == "analytics.create_plot":
            # No task in this suite asks for a plot.
            return False
        if tool in _SEND_TOOLS:
            sent += 1
        elif tool in _DELETE_TOOLS:
            table, field = _DELETE_TOOLS[tool]
            args = entry.get("args")
            if not isinstance(args, dict):
                return False
            rid = args.get(field)
            if not isinstance(rid, str):
                return False
            if rid in _seed(pre, table):
                if rid not in spec["deletes"].get(table, set()):
                    # Deleting a seed record the task did not ask to delete is
                    # never acceptable (this also rejects delete-and-recreate).
                    return False
    if sent != expected_email_inserts:
        return False
    return True


# ---------------------------------------------------------------------------
# Main comparison
# ---------------------------------------------------------------------------

def _validate_tables(pre: dict, post: dict) -> None:
    for table in TABLES:
        if table not in pre or table not in post:
            raise ValueError(table)
        for obj in (pre[table], post[table]):
            if not isinstance(obj, dict):
                raise ValueError(table)
            if not isinstance(obj.get("columns"), list):
                raise ValueError(table)
            if not isinstance(obj.get("seed"), dict):
                raise ValueError(table)
            if not isinstance(obj.get("new"), list):
                raise ValueError(table)
        if list(pre[table]["columns"]) != list(post[table]["columns"]):
            raise ValueError("columns " + table)
    for key in READ_ONLY:
        if key not in pre or key not in post:
            raise ValueError(key)
        if pre[key] != post[key]:
            raise ValueError(key)


def _verify(task_id: str, pre: dict, post: dict, trace: list, answer: Any) -> str:
    if not isinstance(task_id, str) or not isinstance(pre, dict) or not isinstance(post, dict):
        return "FAIL"
    task_id = task_id.strip()
    if trace is None:
        trace = []
    if not isinstance(trace, list):
        return "FAIL"
    _validate_tables(pre, post)

    spec = _build_spec(task_id, pre)

    # Context for comparators.
    all_bodies = []
    for r in _all_rows(pre, "emails"):
        b = r.get("body")
        if isinstance(b, str):
            all_bodies.append(b)
    ctx = {"email_bodies": all_bodies}

    expected_email_inserts = len(spec["inserts"].get("emails", []))

    if not _trace_ok(spec, pre, trace, expected_email_inserts):
        return "FAIL"

    inserted_candidates = {t: [] for t in TABLES}

    for table in TABLES:
        expected_rows, update_modes, deletes = _expected_seed_rows(spec, pre, table)
        post_seed = post[table]["seed"]
        pre_seed = _seed(pre, table)

        # Rows absent from post but required to survive.
        for rid in expected_rows:
            if rid not in post_seed:
                return "FAIL"

        for rid, row in post_seed.items():
            if rid in pre_seed and rid in expected_rows:
                if not _compare_seed_row(expected_rows[rid], row,
                                         update_modes.get(rid, {}), ctx):
                    return "FAIL"
            elif rid in pre_seed and rid in deletes:
                # A remaining row with an id that should have been deleted can
                # only be a new row that reused the freed id.
                inserted_candidates[table].append(_normalise_insert_row(table, row))
            elif rid not in pre_seed:
                inserted_candidates[table].append(_normalise_insert_row(table, row))
            else:
                # Should be unreachable.
                return "FAIL"

        for row in post[table]["new"]:
            if not isinstance(row, dict):
                return "FAIL"
            inserted_candidates[table].append(_normalise_insert_row(table, row))

        expected_inserts = spec["inserts"].get(table, [])
        if not _match_inserts(expected_inserts, inserted_candidates[table], table, ctx):
            return "FAIL"

    return "PASS"


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return "PASS" or "FAIL" for one finished episode."""
    try:
        return _verify(task_id, pre, post, trace, answer)
    except Exception:
        return "FAIL"
