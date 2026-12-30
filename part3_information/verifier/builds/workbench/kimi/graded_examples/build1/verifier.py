"""Deterministic, state-based grader for the 60 workplace tasks."""

from __future__ import annotations

import re
from collections import Counter
from datetime import datetime, timedelta


NOW = datetime(2023, 11, 30, 0, 0, 0)
TODAY = NOW.date()
TABLES = ("calendar_events", "crm_data", "emails", "project_tasks")
EMAILS = {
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
ID_FIELDS = {
    "calendar_events": "event_id",
    "crm_data": "customer_id",
    "emails": "email_id",
    "project_tasks": "task_id",
}
EMAIL_FIELDS = {"participant_email", "assigned_to_email", "sender/recipient", "customer_email"}
CASE_FIELDS = {"status", "product_interest", "list_name", "board", "inbox/outbox"}


def _email(name: str) -> str:
    return EMAILS[name]


def _text(value: object) -> str:
    return value if isinstance(value, str) else ""


def _fold(value: object) -> str:
    return _text(value).strip().casefold()


def _dt(value: object) -> datetime:
    if not isinstance(value, str):
        raise ValueError("not a datetime")
    return datetime.strptime(value, "%Y-%m-%d %H:%M:%S")


def _date(value: object):
    if not isinstance(value, str):
        raise ValueError("not a date")
    return datetime.strptime(value, "%Y-%m-%d").date()


def _table(state: dict, section: str) -> tuple[dict, list]:
    table = state[section]
    if not isinstance(table, dict) or not isinstance(table.get("seed"), dict) or not isinstance(table.get("new"), list):
        raise ValueError("bad table")
    return table["seed"], table["new"]


def _plan() -> dict:
    return {"updates": {s: {} for s in TABLES}, "deletes": {s: set() for s in TABLES}, "new": {s: [] for s in TABLES}}


def _update(plan: dict, section: str, row_id: str, field: str, value: object) -> None:
    plan["updates"][section].setdefault(row_id, {})[field] = value


def _delete(plan: dict, section: str, row_id: str) -> None:
    plan["deletes"][section].add(row_id)


def _event(name: str | None, participant: str, start: str, minutes: int) -> dict:
    return {"event_name": name, "participant_email": participant, "event_start": start, "duration": minutes}


def _task(name: str, assignee: str, due: str, board: str = "Front end") -> dict:
    return {"task_name": name, "assigned_to_email": assignee, "list_name": "Backlog", "due_date": due, "board": board}


def _outgoing(recipient: str, subject: str, body: str, kind: str = "send", source: dict | None = None) -> dict:
    return {
        "sender/recipient": recipient,
        "subject": subject,
        "body": body,
        "_kind": kind,
        "_source": source,
        "_source_id": source.get("email_id") if source else None,
    }


def _events_on(seed: dict, day: str) -> list[dict]:
    return sorted(
        (row for row in seed.values() if isinstance(row, dict) and _text(row.get("event_start")).startswith(day + " ")),
        key=lambda row: (row["event_start"], _text(row.get("event_id"))),
    )


def _latest(rows: list[dict]) -> dict | None:
    if not rows:
        return None
    return max(rows, key=lambda row: (_text(row.get("sent_datetime")), _text(row.get("email_id"))))


def _met_recently(seed: dict, person: str, days: int) -> bool:
    address = _email(person)
    for row in seed.values():
        if not isinstance(row, dict) or _fold(row.get("participant_email")) != address:
            continue
        try:
            start = _dt(row.get("event_start"))
        except (ValueError, TypeError):
            continue
        if NOW - timedelta(days=days) <= start <= NOW:
            return True
    return False


def _first_free(seed: dict, new_rows: list, day, minutes: int = 30) -> str:
    intervals = []
    for row in list(seed.values()) + new_rows:
        if not isinstance(row, dict):
            continue
        try:
            start = _dt(row.get("event_start"))
            duration = int(row.get("duration"))
        except (ValueError, TypeError):
            continue
        if start.date() == day:
            intervals.append((start, start + timedelta(minutes=duration)))
    intervals.sort()
    cursor = datetime.combine(day, datetime.min.time()) + timedelta(hours=9)
    close = cursor + timedelta(hours=9)
    for start, end in intervals:
        if end <= cursor:
            continue
        if start > cursor and start - cursor >= timedelta(minutes=minutes):
            break
        cursor = max(cursor, end)
    if cursor + timedelta(minutes=minutes) > close:
        raise ValueError("no free slot")
    return cursor.strftime("%Y-%m-%d %H:%M:%S")


def _has_overdue(tasks: dict, person: str) -> bool:
    address = _email(person)
    return any(
        isinstance(row, dict)
        and _fold(row.get("assigned_to_email")) == address
        and _fold(row.get("list_name")) != "completed"
        and _text(row.get("due_date")) < str(TODAY)
        for row in tasks.values()
    )


def _select_named(rows: dict, field: str, name: str) -> list[str]:
    return sorted(row_id for row_id, row in rows.items() if isinstance(row, dict) and _fold(row.get(field)) == name.casefold())


def _build_plan(task_id: str, pre: dict) -> dict:
    plan = _plan()
    calendar, calendar_new = _table(pre, "calendar_events")
    crm, _ = _table(pre, "crm_data")
    emails, _ = _table(pre, "emails")
    tasks, _ = _table(pre, "project_tasks")

    if task_id == "calendar/001":
        rows = _events_on(calendar, "2023-12-13")
        if rows:
            _delete(plan, "calendar_events", rows[0]["event_id"])
    elif task_id == "calendar/016":
        rows = _events_on(calendar, "2023-12-08")
        if rows:
            _update(plan, "calendar_events", rows[-1]["event_id"], "event_name", "feedback discussion")
    elif task_id == "calendar/021":
        rows = [r for r in _events_on(calendar, "2023-12-04") if _fold(r.get("participant_email")) == _email("yuki")]
        if rows:
            start = _dt(rows[0]["event_start"]) + timedelta(minutes=90)
            _update(plan, "calendar_events", rows[0]["event_id"], "event_start", start.strftime("%Y-%m-%d %H:%M:%S"))
    elif task_id in {"calendar/030", "calendar/038", "calendar/039"}:
        title = {
            "calendar/030": "Year-End Performance Assessment",
            "calendar/038": "Quarterly Sales Review",
            "calendar/039": "team evaluation",
        }[task_id]
        rows = [r for r in calendar.values() if isinstance(r, dict) and _fold(r.get("event_name")) == title.casefold()]
        rows = [r for r in rows if _dt(r["event_start"]) >= NOW]
        rows.sort(key=lambda r: (r["event_start"], r["event_id"]))
        if rows:
            _delete(plan, "calendar_events", rows[0]["event_id"])
    elif task_id in {"calendar/060", "calendar/064", "calendar/069"}:
        person, days = {"calendar/060": ("sofia", 3), "calendar/064": ("amir", 4), "calendar/069": ("carlos", 7)}[task_id]
        if not _met_recently(calendar, person, days):
            start = _first_free(calendar, calendar_new, TODAY + timedelta(days=1))
            title = None if task_id == "calendar/060" else "catch-up"
            plan["new"]["calendar_events"].append(_event(title, _email(person), start, 30))
    elif task_id == "calendar/071":
        for row in _events_on(calendar, "2023-12-01"):
            if _dt(row["event_start"]).time() < datetime(2023, 1, 1, 12).time():
                _delete(plan, "calendar_events", row["event_id"])
    elif task_id == "calendar/078":
        for row in _events_on(calendar, "2023-12-05"):
            if _dt(row["event_start"]).time() > datetime(2023, 1, 1, 15).time():
                _delete(plan, "calendar_events", row["event_id"])
    elif task_id == "calendar/093":
        for row_id, row in calendar.items():
            if isinstance(row, dict) and _fold(row.get("event_name")) == "health & wellness expo" and _dt(row["event_start"]) >= NOW:
                _delete(plan, "calendar_events", row_id)

    elif task_id in {"customer_relationship_manager/004", "customer_relationship_manager/008", "customer_relationship_manager/009"}:
        name, status = {
            "customer_relationship_manager/004": ("Quinn Harris", "Won"),
            "customer_relationship_manager/008": ("Jordan Jones", "Won"),
            "customer_relationship_manager/009": ("Jamie Davis", "Lead"),
        }[task_id]
        for row_id in _select_named(crm, "customer_name", name):
            _update(plan, "crm_data", row_id, "status", status)
    elif task_id == "customer_relationship_manager/019":
        for row_id in _select_named(crm, "customer_name", "Jaden White"):
            _delete(plan, "crm_data", row_id)
    elif task_id == "customer_relationship_manager/039":
        for row_id in _select_named(crm, "customer_name", "Jamie Martin"):
            _update(plan, "crm_data", row_id, "assigned_to_email", _email("sofia"))
    elif task_id in {"customer_relationship_manager/042", "customer_relationship_manager/047"}:
        owner, product, destination = {
            "customer_relationship_manager/042": ("nadia", "training", "lena"),
            "customer_relationship_manager/047": ("lena", "services", "sofia"),
        }[task_id]
        for row_id, row in crm.items():
            if (_fold(row.get("assigned_to_email")) == _email(owner) and _fold(row.get("status")) == "lead"
                    and _fold(row.get("product_interest")) == product):
                _update(plan, "crm_data", row_id, "assigned_to_email", _email(destination))
    elif task_id == "customer_relationship_manager/052":
        for row_id, row in crm.items():
            if (_fold(row.get("assigned_to_email")) == _email("nadia")
                    and _fold(row.get("product_interest")) == "consulting"
                    and _fold(row.get("status")) in {"qualified", "proposal"}):
                _update(plan, "crm_data", row_id, "assigned_to_email", _email("raj"))
    elif task_id == "customer_relationship_manager/063":
        for row_id, row in crm.items():
            if (_fold(row.get("assigned_to_email")) == _email("lena") and _fold(row.get("status")) == "qualified"
                    and _fold(row.get("product_interest")) == "hardware"):
                _delete(plan, "crm_data", row_id)
    elif task_id in {"customer_relationship_manager/071", "customer_relationship_manager/077", "customer_relationship_manager/078"}:
        product, weeks = {
            "customer_relationship_manager/071": ("software", 6),
            "customer_relationship_manager/077": ("software", 6),
            "customer_relationship_manager/078": ("hardware", 5),
        }[task_id]
        cutoff = TODAY - timedelta(weeks=weeks)
        for row_id, row in crm.items():
            if (_fold(row.get("product_interest")) == product and _fold(row.get("status")) == "proposal"
                    and _date(row.get("last_contact_date")) <= cutoff):
                _update(plan, "crm_data", row_id, "status", "Lost")

    elif task_id in {"email/014", "email/017"}:
        person = "nia" if task_id == "email/014" else "nadia"
        for row_id, row in emails.items():
            if (_fold(row.get("sender/recipient")) == _email(person) and _fold(row.get("inbox/outbox")) == "inbox"
                    and NOW - timedelta(days=4) <= _dt(row.get("sent_datetime")) <= NOW):
                _delete(plan, "emails", row_id)
    elif task_id == "email/028":
        body = "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam"
        plan["new"]["emails"].append(_outgoing(_email("dmitri"), "Update on Product Launch Analysis", body))
    elif task_id in {"email/037", "email/082", "email/086"}:
        if task_id == "email/037":
            candidates = [r for r in emails.values() if _fold(r.get("sender/recipient")) == _email("raj")
                          and _fold(r.get("subject")) == "update on it systems update briefing"]
            body = "Thanks for the update - I will get back to you tomorrow."
        elif task_id == "email/082":
            candidates = [r for r in emails.values() if _fold(r.get("sender/recipient")) == _email("chenwei")
                          and _fold(r.get("inbox/outbox")) == "inbox"]
            body = "Got it, thank you!"
        else:
            candidates = [r for r in emails.values() if _fold(r.get("sender/recipient")) == _email("amir")
                          and _fold(r.get("inbox/outbox")) == "inbox"]
            body = "Got it, thank you!"
        source = _latest(candidates)
        if source:
            plan["new"]["emails"].append(_outgoing(source["sender/recipient"], source["subject"], body, "reply", source))
    elif task_id in {"email/049", "email/054", "email/056", "email/068", "email/069", "email/072"}:
        if task_id == "email/049":
            sources = [r for r in emails.values() if _fold(r.get("sender/recipient")) == _email("nia")
                       and _fold(r.get("subject")) == "update on introductory call"
                       and "2023-11-20" <= _text(r.get("sent_datetime"))[:10] <= "2023-11-26"]
            recipients = [_email("carlos")]
        elif task_id in {"email/054", "email/056", "email/072"}:
            subject = {
                "email/054": "task update on add animation to form submission button",
                "email/056": "task update on design logo for blog",
                "email/072": "update on it systems update briefing",
            }[task_id]
            source = _latest([r for r in emails.values() if _fold(r.get("subject")) == subject])
            sources = [source] if source else []
            recipients = {"email/054": [_email("raj")], "email/056": [_email("yuki")],
                          "email/072": [_email("dmitri"), _email("yuki")]}[task_id]
        else:
            person = "akira" if task_id == "email/068" else "olga"
            source = _latest([r for r in emails.values() if _fold(r.get("sender/recipient")) == _email(person)
                              and _fold(r.get("inbox/outbox")) == "inbox"])
            sources = [source] if source else []
            recipients = [_email("anaya")] if task_id == "email/068" else [_email("raj")]
        for source in sources:
            for recipient in recipients:
                plan["new"]["emails"].append(_outgoing(recipient, source["subject"], source["body"], "forward", source))

    elif task_id == "multi_domain/020":
        source = _latest([r for r in emails.values() if _text(r.get("sent_datetime")).startswith("2023-10-19 ")
                          and _fold(r.get("subject")) == "update on supply chain enhancement workshop"])
        if source:
            plan["new"]["calendar_events"].append(_event("Update on Supply Chain Enhancement Workshop", source["sender/recipient"],
                                                         "2023-12-11 12:00:00", 90))
    elif task_id == "multi_domain/044":
        recent = [r for r in emails.values() if _fold(r.get("sender/recipient")) == _email("yuki")
                  and NOW - timedelta(days=2) <= _dt(r.get("sent_datetime")) <= NOW]
        if not recent:
            plan["new"]["calendar_events"].append(_event("Catch up with yuki", _email("yuki"), "2023-12-01 15:30:00", 30))
    elif task_id in {"multi_domain/051", "multi_domain/056"}:
        person = "fatima" if task_id == "multi_domain/051" else "yuki"
        meetings = [_dt(r["event_start"]) for r in calendar.values() if isinstance(r, dict)
                    and _fold(r.get("participant_email")) == _email(person) and _dt(r["event_start"]) <= NOW]
        if not meetings or max(meetings) < NOW - timedelta(days=10):
            plan["new"]["emails"].append(_outgoing(_email(person), "Catch up soon?",
                "We haven't caught up in a while - can you send some availability over next week?"))
    elif task_id == "multi_domain/071":
        if _has_overdue(tasks, "kofi"):
            outgoing = _outgoing(_email("kofi"), "Overdue tasks", "You have a few overdue tasks - can you update me on them?")
        else:
            outgoing = _outgoing(_email("kofi"), "Good work this sprint", "Nice work keeping on top of your tasks this sprint!")
        plan["new"]["emails"].append(outgoing)
    elif task_id in {"multi_domain/084", "multi_domain/089", "multi_domain/109"}:
        if task_id == "multi_domain/109":
            person, title, needed = "nadia", "Discuss engaged users", True
        else:
            person = "olga" if task_id == "multi_domain/084" else "carlos"
            title, needed = "Catch up on overdue tasks", _has_overdue(tasks, person)
        if needed:
            start = _first_free(calendar, calendar_new, TODAY + timedelta(days=1))
            plan["new"]["calendar_events"].append(_event(title, _email(person), start, 30))
    elif task_id == "multi_domain/096":
        plan["new"]["emails"].append(_outgoing("jinsoo.kim@atlas.com", "Update on average session duration",
            "I noticed average session duration was less than 41 - can you update me?"))
    elif task_id in {"multi_domain/120", "multi_domain/121"}:
        counts = Counter(_fold(r.get("assigned_to_email")) for r in tasks.values()
                         if _fold(r.get("board")) == "front end" and _fold(r.get("list_name")) == "completed")
        if counts:
            highest = max(counts.values())
            winners = [address for address, count in counts.items() if count == highest]
            if len(winners) == 1:
                plan["new"]["project_tasks"].append(_task("Improve average session duration", winners[0], "2023-12-08"))
    elif task_id == "multi_domain/201":
        start = _first_free(calendar, calendar_new, TODAY + timedelta(days=1))
        plan["new"]["project_tasks"].append(_task("Improve total visits", _email("kofi"), "2023-12-08"))
        plan["new"]["calendar_events"].append(_event("Discuss total visits", _email("kofi"), start, 30))

    elif task_id in {"project_management/012", "project_management/019"}:
        name, person, due = {
            "project_management/012": ("Create wireframe for dashboard", "jinsoo", "2023-12-04"),
            "project_management/019": ("Fix bug in user authentication module", "yuki", "2023-12-06"),
        }[task_id]
        plan["new"]["project_tasks"].append(_task(name, _email(person), due))
    elif task_id in {"project_management/033", "project_management/034", "project_management/035"}:
        person = "luis" if task_id == "project_management/034" else "fatima"
        for row_id, row in tasks.items():
            if _fold(row.get("assigned_to_email")) == _email(person) and _fold(row.get("list_name")) == "in review":
                _update(plan, "project_tasks", row_id, "list_name", "Completed")
    elif task_id in {"project_management/045", "project_management/048"}:
        source, destination = {"project_management/045": ("santiago", "leila"),
                               "project_management/048": ("chenwei", "yuki")}[task_id]
        for row_id, row in tasks.items():
            if _fold(row.get("assigned_to_email")) == _email(source) and _fold(row.get("list_name")) == "in progress":
                _update(plan, "project_tasks", row_id, "assigned_to_email", _email(destination))
    elif task_id in {"project_management/054", "project_management/058"}:
        person = "jinsoo" if task_id == "project_management/054" else "santiago"
        for row_id, row in tasks.items():
            if _fold(row.get("assigned_to_email")) == _email(person) and _fold(row.get("list_name")) == "in progress":
                _update(plan, "project_tasks", row_id, "list_name", "Backlog")
    elif task_id in {"project_management/072", "project_management/073", "project_management/078"}:
        source, destination = {"project_management/072": ("nia", "olga"), "project_management/073": ("anaya", "nia"),
                               "project_management/078": ("fatima", "kofi")}[task_id]
        candidates = [r for r in tasks.values() if _fold(r.get("assigned_to_email")) == _email(source)
                      and _fold(r.get("list_name")) != "completed"]
        candidates.sort(key=lambda r: (_text(r.get("due_date")), _text(r.get("task_id"))))
        if candidates:
            _update(plan, "project_tasks", candidates[0]["task_id"], "assigned_to_email", _email(destination))
    else:
        raise ValueError("unknown task")
    return plan


def _same_field(actual: object, expected: object, field: str, updated: bool = False) -> bool:
    if field in EMAIL_FIELDS:
        return _fold(actual) == _fold(expected)
    if field == "duration":
        try:
            return int(actual) == int(expected)
        except (ValueError, TypeError):
            return False
    if field in CASE_FIELDS:
        return _fold(actual) == _fold(expected)
    if updated and field in {"event_name", "task_name"}:
        return isinstance(actual, str) and actual.strip() == expected
    return actual == expected


def _match_event(actual: dict, expected: dict) -> bool:
    for field, wanted in expected.items():
        value = actual.get(field)
        if field == "event_name":
            if wanted is None:
                if not isinstance(value, str) or not value.strip():
                    return False
            elif not isinstance(value, str) or value.strip() != wanted:
                return False
        elif not _same_field(value, wanted, field):
            return False
    return True


def _match_task(actual: dict, expected: dict) -> bool:
    return all(
        (actual.get(field).strip() == wanted if field == "task_name" and isinstance(actual.get(field), str)
         else _same_field(actual.get(field), wanted, field))
        for field, wanted in expected.items()
    )


def _forward_body(actual: object, original: object) -> bool:
    if not isinstance(actual, str) or not isinstance(original, str):
        return False
    if actual.strip() == original.strip():
        return True
    trimmed = actual.rstrip()
    if not trimmed.endswith(original):
        return False
    prefix = trimmed[:-len(original)]
    return bool(re.search(r"(?:\r?\n){2}(?:-+\s*Forwarded message\s*-+|Begin forwarded message:)\s*\r?\n$", prefix, re.I)) and len(prefix) <= 2000


def _match_email(actual: dict, expected: dict) -> bool:
    if _fold(actual.get("inbox/outbox")) != "outbox":
        return False
    if _fold(actual.get("sender/recipient")) != expected["sender/recipient"]:
        return False
    subject = actual.get("subject")
    body = actual.get("body")
    if not isinstance(subject, str) or not isinstance(body, str):
        return False
    kind = expected["_kind"]
    if kind == "send":
        return subject.strip() == expected["subject"] and body.strip() == expected["body"]
    if kind == "reply":
        plain = subject.strip()
        original = expected["subject"].strip()
        return (plain == original or plain.casefold() == ("re: " + original).casefold()) and body.strip() == expected["body"]
    plain = re.sub(r"^(?:fw|fwd)\s*:\s*", "", subject.strip(), flags=re.I)
    return plain == expected["subject"].strip() and _forward_body(body, expected["body"])


def _match_new(section: str, actual: dict, expected: dict) -> bool:
    if not isinstance(actual, dict):
        return False
    if section == "calendar_events":
        return _match_event(actual, expected)
    if section == "project_tasks":
        return _match_task(actual, expected)
    if section == "emails":
        return _match_email(actual, expected)
    return False


def _additions_match(section: str, actual_rows: list, expected_rows: list) -> bool:
    if len(actual_rows) != len(expected_rows):
        return False
    used = set()

    def assign(index: int) -> bool:
        if index == len(expected_rows):
            return True
        for actual_index, actual in enumerate(actual_rows):
            if actual_index not in used and _match_new(section, actual, expected_rows[index]):
                used.add(actual_index)
                if assign(index + 1):
                    return True
                used.remove(actual_index)
        return False

    return assign(0)


def _check_state(pre: dict, post: dict, plan: dict) -> bool:
    if set(pre) != set(post):
        return False
    for key in pre:
        if key not in TABLES and pre[key] != post[key]:
            return False
    for section in TABLES:
        pre_table, post_table = pre[section], post[section]
        if not isinstance(post_table, dict):
            return False
        if any(pre_table.get(key) != post_table.get(key) for key in set(pre_table) | set(post_table) if key not in {"seed", "new"}):
            return False
        pre_seed, pre_new = _table(pre, section)
        post_seed, post_new = _table(post, section)
        deleted = plan["deletes"][section]
        updates = plan["updates"][section]
        if set(post_seed) != set(pre_seed) - deleted:
            return False
        for row_id in post_seed:
            before = pre_seed[row_id]
            after = post_seed[row_id]
            if not isinstance(before, dict) or not isinstance(after, dict):
                return False
            changes = updates.get(row_id, {})
            if set(before) | set(changes) != set(after):
                return False
            for field in set(before) | set(changes):
                expected = changes.get(field, before.get(field))
                if not _same_field(after.get(field), expected, field, field in changes):
                    return False
        baseline = len(pre_new)
        if len(post_new) < baseline or post_new[:baseline] != pre_new:
            return False
        if not _additions_match(section, post_new[baseline:], plan["new"][section]):
            return False
    return True


def _noop_update(pre: dict, section: str, args: dict) -> bool:
    id_field = ID_FIELDS[section]
    row_id = args.get(id_field)
    seed, _ = _table(pre, section)
    row = seed.get(row_id)
    if not isinstance(row, dict):
        return True
    field = args.get("field")
    return isinstance(field, str) and field in row and _same_field(args.get("new_value"), row[field], field)


def _check_trace(pre: dict, trace: list, plan: dict) -> bool:
    created = Counter()
    mutation_tools = {
        "calendar.delete_event": ("calendar_events", "delete"),
        "calendar.update_event": ("calendar_events", "update"),
        "calendar.create_event": ("calendar_events", "create"),
        "customer_relationship_manager.delete_customer": ("crm_data", "delete"),
        "customer_relationship_manager.update_customer": ("crm_data", "update"),
        "customer_relationship_manager.add_customer": ("crm_data", "create"),
        "email.delete_email": ("emails", "delete"),
        "email.send_email": ("emails", "create"),
        "email.forward_email": ("emails", "create"),
        "email.reply_email": ("emails", "create"),
        "project_management.delete_task": ("project_tasks", "delete"),
        "project_management.update_task": ("project_tasks", "update"),
        "project_management.create_task": ("project_tasks", "create"),
    }
    for call in trace:
        if not isinstance(call, dict) or not isinstance(call.get("tool"), str) or not isinstance(call.get("args"), dict) or not isinstance(call.get("ok"), bool):
            return False
        tool, args = call["tool"], call["args"]
        if not call["ok"]:
            continue
        if tool == "analytics.create_plot":
            return False
        if tool not in mutation_tools:
            continue
        section, operation = mutation_tools[tool]
        id_field = ID_FIELDS[section]
        row_id = args.get(id_field)
        if operation == "create" and section == "emails" and tool == "email.reply_email":
            row_id = args.get("email_id")
        if operation == "update":
            allowed = plan["updates"][section].get(row_id, {})
            if args.get("field") not in allowed and not _noop_update(pre, section, args):
                return False
        elif operation == "delete":
            seed, _ = _table(pre, section)
            if row_id in seed and row_id not in plan["deletes"][section]:
                return False
        else:
            created[section] += 1
            if created[section] > len(plan["new"][section]):
                return False
            if section == "emails":
                recipient = args.get("recipient")
                if recipient is None and tool == "email.reply_email":
                    source = next((r for r in plan["new"][section] if r.get("_source_id") == row_id), None)
                    recipient = source["sender/recipient"] if source else None
                allowed_recipients = {_fold(row["sender/recipient"]) for row in plan["new"][section]}
                if _fold(recipient) not in allowed_recipients:
                    return False
                if tool in {"email.reply_email", "email.forward_email"}:
                    source_ids = {_text(row.get("_source_id")) for row in plan["new"][section]}
                    if _text(row_id) not in source_ids:
                        return False
            elif section == "calendar_events":
                allowed = {_fold(row["participant_email"]) for row in plan["new"][section]}
                if _fold(args.get("participant_email")) not in allowed:
                    return False
            elif section == "project_tasks":
                allowed = {_fold(row["assigned_to_email"]) for row in plan["new"][section]}
                if _fold(args.get("assigned_to_email")) not in allowed:
                    return False
            else:
                return False
    return True


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return PASS only when the requested final state exists without extra effects."""
    try:
        if not isinstance(task_id, str) or not isinstance(pre, dict) or not isinstance(post, dict) or not isinstance(trace, list):
            return "FAIL"
        if any(section not in pre or section not in post for section in TABLES):
            return "FAIL"
        for section in TABLES:
            _table(pre, section)
            _table(post, section)
        plan = _build_plan(task_id, pre)
        required_effect = any(plan["deletes"][s] or plan["updates"][s] or plan["new"][s] for s in TABLES)
        if required_effect and not trace:
            return "FAIL"
        return "PASS" if _check_trace(pre, trace, plan) and _check_state(pre, post, plan) else "FAIL"
    except Exception:
        return "FAIL"
