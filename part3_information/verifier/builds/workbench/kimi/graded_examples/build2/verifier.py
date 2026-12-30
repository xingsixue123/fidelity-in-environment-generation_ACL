"""Deterministic, state-based verifier for the G3 workplace tasks."""

from __future__ import annotations

import copy
import json
from datetime import date, datetime, timedelta
from typing import Any


NOW = datetime(2023, 11, 30)
TODAY = NOW.date()
DOMAINS = ("calendar_events", "crm_data", "emails", "project_tasks")
EMAILS = {
    "akira": "akira.sato@atlas.com",
    "amir": "amir.ali@atlas.com",
    "anaya": "anaya.patel@atlas.com",
    "carlos": "carlos.rodriguez@atlas.com",
    "chenwei": "chenwei.zhang@atlas.com",
    "dmitri": "dmitri.ivanov@atlas.com",
    "fatima": "fatima.khan@atlas.com",
    "jinsoo": "jinsoo.kim@atlas.com",
    "kofi": "kofi.mensah@atlas.com",
    "lena": "lena.schmidt@atlas.com",
    "leila": "leila.azizi@atlas.com",
    "luis": "luis.ortiz@atlas.com",
    "nadia": "nadia.moreau@atlas.com",
    "nia": "nia.johnson@atlas.com",
    "olga": "olga.petrova@atlas.com",
    "raj": "raj.patel@atlas.com",
    "santiago": "santiago.martinez@atlas.com",
    "sofia": "sofia.santos@atlas.com",
    "yuki": "yuki.tanaka@atlas.com",
}
TEXT_FIELDS = {
    "event_name", "customer_name", "task_name", "subject", "body", "notes",
    "list_name", "board", "status", "product_interest",
}
EMAIL_FIELDS = {"participant_email", "assigned_to_email", "customer_email", "sender/recipient"}
TIME_FIELDS = {"event_start", "sent_datetime"}


def _text(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ""


def _same_text(value: Any, wanted: str) -> bool:
    return isinstance(value, str) and value.strip() == wanted


def _email(value: Any) -> str:
    return value.strip().casefold() if isinstance(value, str) else ""


def _person(record: dict, field: str, person: str) -> bool:
    return _email(record.get(field)) == EMAILS[person]


def _dt(value: Any) -> datetime | None:
    if isinstance(value, dict) and value.get("$type") == "Timestamp":
        value = value.get("value")
    if not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value.strip().replace("T", " "))
    except (ValueError, TypeError):
        return None


def _day(value: Any) -> date | None:
    try:
        return date.fromisoformat(value.strip()) if isinstance(value, str) else None
    except (ValueError, TypeError):
        return None


def _records(state: dict, domain: str) -> list[dict]:
    table = state[domain]
    seeded = list(table["seed"].values())
    created = list(table["new"])
    if not all(isinstance(record, dict) for record in seeded + created):
        raise ValueError("malformed records")
    return seeded + created


def _canonical(value: Any, field: str = "") -> Any:
    if isinstance(value, dict):
        if value.get("$type") == "Timestamp" and set(value) == {"$type", "value"}:
            return _canonical(value.get("value"), "sent_datetime")
        return {key: _canonical(item, key) for key, item in sorted(value.items())}
    if isinstance(value, list):
        items = [_canonical(item, field) for item in value]
        if field == "new":
            return sorted(items, key=lambda item: json.dumps(item, sort_keys=True, ensure_ascii=False))
        return items
    if isinstance(value, str):
        result = value.strip() if field in TEXT_FIELDS | EMAIL_FIELDS | TIME_FIELDS else value
        if field in EMAIL_FIELDS:
            result = result.casefold()
        elif field in {"status", "product_interest", "list_name", "board"}:
            result = result.casefold()
        elif field in TIME_FIELDS:
            result = result.strip()
        elif field == "duration":
            try:
                result = str(int(result))
            except ValueError:
                pass
        return result
    return value


def _state_equal(actual: dict, expected: dict) -> bool:
    return _canonical(actual) == _canonical(expected)


def _delete_events(expected: dict, ids: set[str]) -> None:
    for event_id in ids:
        expected["calendar_events"]["seed"].pop(event_id, None)


def _update_seeded(expected: dict, domain: str, ids: set[str], field: str, value: str) -> None:
    for record_id in ids:
        expected[domain]["seed"][record_id][field] = value


def _first_free_slot(pre: dict, day: date, minutes: int = 30) -> str | None:
    start = datetime.combine(day, datetime.min.time()).replace(hour=9)
    close = start.replace(hour=18)
    intervals = []
    for event in _records(pre, "calendar_events"):
        event_start = _dt(event.get("event_start"))
        try:
            duration = int(event.get("duration", ""))
        except (TypeError, ValueError):
            continue
        if event_start is not None and event_start.date() == day and duration >= 0:
            intervals.append((event_start, event_start + timedelta(minutes=duration)))
    for event_start, event_end in sorted(intervals):
        if event_end <= start:
            continue
        if event_start >= close:
            break
        if start + timedelta(minutes=minutes) <= event_start:
            break
        start = max(start, event_end)
    if start + timedelta(minutes=minutes) <= close:
        return start.isoformat(sep=" ", timespec="seconds")
    return None


def _new_event(name: str, person: str, start: str, duration: int) -> dict:
    return {
        "event_name": name,
        "participant_email": EMAILS[person],
        "event_start": start,
        "duration": str(duration),
    }


def _new_task(name: str, person: str, due: str, board: str = "Front end") -> dict:
    return {
        "task_name": name,
        "assigned_to_email": EMAILS[person],
        "list_name": "Backlog",
        "due_date": due,
        "board": board,
    }


def _latest_email(pre: dict, predicate) -> dict | None:
    choices = [mail for mail in _records(pre, "emails") if predicate(mail)]
    choices = [mail for mail in choices if _dt(mail.get("sent_datetime")) is not None]
    return max(choices, key=lambda mail: (_dt(mail["sent_datetime"]), str(mail.get("email_id", ""))), default=None)


def _inbox_from(person: str):
    return lambda mail: mail.get("inbox/outbox") == "inbox" and _person(mail, "sender/recipient", person)


def _calendar_expected(task_id: str, pre: dict) -> dict | None:
    expected = copy.deepcopy(pre)
    events = _records(pre, "calendar_events")

    def on_day(day: str):
        return [event for event in events if (_dt(event.get("event_start")) or NOW).date().isoformat() == day]

    if task_id == "calendar/001":
        choices = on_day("2023-12-13")
        target = min(choices, key=lambda event: _dt(event["event_start"]), default=None)
        if target:
            _delete_events(expected, {target["event_id"]})
    elif task_id == "calendar/016":
        target = max(on_day("2023-12-08"), key=lambda event: _dt(event["event_start"]), default=None)
        if target:
            expected["calendar_events"]["seed"][target["event_id"]]["event_name"] = "feedback discussion"
    elif task_id == "calendar/021":
        choices = [event for event in on_day("2023-12-04") if _person(event, "participant_email", "yuki")]
        target = min(choices, key=lambda event: _dt(event["event_start"]), default=None)
        if target:
            new_start = _dt(target["event_start"]) + timedelta(minutes=90)
            expected["calendar_events"]["seed"][target["event_id"]]["event_start"] = new_start.isoformat(sep=" ")
    elif task_id in {"calendar/030", "calendar/038", "calendar/039"}:
        names = {
            "calendar/030": "Year-End Performance Assessment",
            "calendar/038": "Quarterly Sales Review",
            "calendar/039": "team evaluation",
        }
        choices = [event for event in events if _same_text(event.get("event_name"), names[task_id])
                   and (_dt(event.get("event_start")) or NOW) >= NOW]
        target = min(choices, key=lambda event: _dt(event["event_start"]), default=None)
        if target:
            _delete_events(expected, {target["event_id"]})
    elif task_id in {"calendar/060", "calendar/064", "calendar/069"}:
        person, days = {
            "calendar/060": ("sofia", 3),
            "calendar/064": ("amir", 4),
            "calendar/069": ("carlos", 7),
        }[task_id]
        cutoff = NOW - timedelta(days=days)
        met = any(_person(event, "participant_email", person)
                  and (start := _dt(event.get("event_start"))) is not None and cutoff <= start <= NOW
                  for event in events)
        if not met:
            slot = _first_free_slot(pre, TODAY + timedelta(days=1))
            if slot is None:
                return None
            expected["calendar_events"]["new"].append(_new_event("catch-up", person, slot, 30))
    elif task_id in {"calendar/071", "calendar/078"}:
        wanted_day, hour, before = (date(2023, 12, 1), 12, True) if task_id.endswith("071") else (date(2023, 12, 5), 15, False)
        ids = set()
        for event in events:
            start = _dt(event.get("event_start"))
            cutoff = start.replace(hour=hour, minute=0, second=0, microsecond=0)
            if start and start.date() == wanted_day and ((start < cutoff) if before else (start > cutoff)):
                ids.add(event["event_id"])
        _delete_events(expected, ids)
    elif task_id == "calendar/093":
        ids = {event["event_id"] for event in events
               if _email(event.get("event_name")) == "health & wellness expo"
               and (_dt(event.get("event_start")) or NOW) >= NOW}
        _delete_events(expected, ids)
    else:
        return None
    return expected


def _crm_expected(task_id: str, pre: dict) -> dict | None:
    expected = copy.deepcopy(pre)
    customers = _records(pre, "crm_data")
    named = {
        "customer_relationship_manager/004": ("Quinn Harris", "status", "Won"),
        "customer_relationship_manager/008": ("Jordan Jones", "status", "Won"),
        "customer_relationship_manager/009": ("Jamie Davis", "status", "Lead"),
    }
    if task_id in named:
        name, field, value = named[task_id]
        ids = {customer["customer_id"] for customer in customers if _same_text(customer.get("customer_name"), name)}
        _update_seeded(expected, "crm_data", ids, field, value)
    elif task_id == "customer_relationship_manager/019":
        ids = {customer["customer_id"] for customer in customers if _same_text(customer.get("customer_name"), "Jaden White")}
        for customer_id in ids:
            expected["crm_data"]["seed"].pop(customer_id, None)
    elif task_id == "customer_relationship_manager/039":
        ids = {customer["customer_id"] for customer in customers if _same_text(customer.get("customer_name"), "Jamie Martin")}
        _update_seeded(expected, "crm_data", ids, "assigned_to_email", EMAILS["sofia"])
    elif task_id in {"customer_relationship_manager/042", "customer_relationship_manager/047", "customer_relationship_manager/052"}:
        owner, product, destination = {
            "customer_relationship_manager/042": ("nadia", "Training", "lena"),
            "customer_relationship_manager/047": ("lena", "Services", "sofia"),
            "customer_relationship_manager/052": ("nadia", "Consulting", "raj"),
        }[task_id]
        ids = set()
        for customer in customers:
            if not _person(customer, "assigned_to_email", owner) or customer.get("product_interest") != product:
                continue
            if task_id.endswith(("042", "047")) and customer.get("status") != "Lead":
                continue
            if task_id.endswith("052") and customer.get("status") not in {"Qualified", "Proposal"}:
                continue
            ids.add(customer["customer_id"])
        _update_seeded(expected, "crm_data", ids, "assigned_to_email", EMAILS[destination])
    elif task_id == "customer_relationship_manager/063":
        ids = {customer["customer_id"] for customer in customers
               if _person(customer, "assigned_to_email", "lena") and customer.get("status") == "Qualified"
               and customer.get("product_interest") == "Hardware"}
        for customer_id in ids:
            expected["crm_data"]["seed"].pop(customer_id, None)
    elif task_id in {"customer_relationship_manager/071", "customer_relationship_manager/077", "customer_relationship_manager/078"}:
        product, weeks = ("Hardware", 5) if task_id.endswith("078") else ("Software", 6)
        cutoff = TODAY - timedelta(weeks=weeks)
        ids = set()
        for customer in customers:
            contacted = _day(customer.get("last_contact_date"))
            if (customer.get("product_interest") == product and customer.get("status") == "Proposal"
                    and contacted is not None and contacted < cutoff):
                ids.add(customer["customer_id"])
        _update_seeded(expected, "crm_data", ids, "status", "Lost")
    else:
        return None
    return expected


def _project_expected(task_id: str, pre: dict) -> dict | None:
    expected = copy.deepcopy(pre)
    tasks = _records(pre, "project_tasks")
    creations = {
        "project_management/012": ("Create wireframe for dashboard", "jinsoo", "2023-12-04"),
        "project_management/019": ("Fix bug in user authentication module", "yuki", "2023-12-06"),
    }
    if task_id in creations:
        name, person, due = creations[task_id]
        expected["project_tasks"]["new"].append(_new_task(name, person, due))
    elif task_id in {"project_management/033", "project_management/034", "project_management/035"}:
        person = "luis" if task_id.endswith("034") else "fatima"
        ids = {task["task_id"] for task in tasks if _person(task, "assigned_to_email", person)
               and task.get("list_name") == "In Review"}
        _update_seeded(expected, "project_tasks", ids, "list_name", "Completed")
    elif task_id in {"project_management/045", "project_management/048"}:
        owner, destination = ("santiago", "leila") if task_id.endswith("045") else ("chenwei", "yuki")
        ids = {task["task_id"] for task in tasks if _person(task, "assigned_to_email", owner)
               and task.get("list_name") == "In Progress"}
        _update_seeded(expected, "project_tasks", ids, "assigned_to_email", EMAILS[destination])
    elif task_id in {"project_management/054", "project_management/058"}:
        person = "jinsoo" if task_id.endswith("054") else "santiago"
        ids = {task["task_id"] for task in tasks if _person(task, "assigned_to_email", person)
               and task.get("list_name") == "In Progress"}
        _update_seeded(expected, "project_tasks", ids, "list_name", "Backlog")
    elif task_id in {"project_management/072", "project_management/073", "project_management/078"}:
        owner, destination = {
            "project_management/072": ("nia", "olga"),
            "project_management/073": ("anaya", "nia"),
            "project_management/078": ("fatima", "kofi"),
        }[task_id]
        choices = [task for task in tasks if _person(task, "assigned_to_email", owner)
                   and task.get("list_name") != "Completed" and _day(task.get("due_date")) is not None]
        target = min(choices, key=lambda task: (_day(task["due_date"]), task.get("task_id", "")), default=None)
        if target:
            expected["project_tasks"]["seed"][target["task_id"]]["assigned_to_email"] = EMAILS[destination]
    else:
        return None
    return expected


def _multi_expected(task_id: str, pre: dict) -> dict | None:
    expected = copy.deepcopy(pre)
    if task_id == "multi_domain/020":
        mail = _latest_email(pre, lambda item: _dt(item.get("sent_datetime")) is not None
                             and _dt(item["sent_datetime"]).date() == date(2023, 10, 19)
                             and _same_text(item.get("subject"), "Update on Supply Chain Enhancement Workshop"))
        if mail is None:
            return None
        expected["calendar_events"]["new"].append({
            "event_name": "Update on Supply Chain Enhancement Workshop",
            "participant_email": mail["sender/recipient"],
            "event_start": "2023-12-11 12:00:00",
            "duration": "90",
        })
    elif task_id == "multi_domain/044":
        recent = _latest_email(pre, lambda item: _inbox_from("yuki")(item)
                               and (_dt(item.get("sent_datetime")) or NOW) >= NOW - timedelta(days=2))
        if recent is None:
            expected["calendar_events"]["new"].append(_new_event("Catch up with yuki", "yuki", "2023-12-01 15:30:00", 30))
    elif task_id in {"multi_domain/084", "multi_domain/089"}:
        person = "olga" if task_id.endswith("084") else "carlos"
        overdue = any(_person(task, "assigned_to_email", person) and task.get("list_name") != "Completed"
                      and (due := _day(task.get("due_date"))) is not None and due < TODAY
                      for task in _records(pre, "project_tasks"))
        if overdue:
            slot = _first_free_slot(pre, TODAY + timedelta(days=1))
            if slot is None:
                return None
            expected["calendar_events"]["new"].append(_new_event("Catch up on overdue tasks", person, slot, 30))
    elif task_id == "multi_domain/109":
        slot = _first_free_slot(pre, TODAY + timedelta(days=1))
        if slot is None:
            return None
        expected["calendar_events"]["new"].append(_new_event("Discuss engaged users", "nadia", slot, 30))
    elif task_id in {"multi_domain/120", "multi_domain/121"}:
        counts: dict[str, int] = {}
        for task in _records(pre, "project_tasks"):
            if _email(task.get("board")) == "front end" and _email(task.get("list_name")) == "completed":
                owner = _email(task.get("assigned_to_email"))
                counts[owner] = counts.get(owner, 0) + 1
        if not counts:
            return None
        owner = min(counts, key=lambda address: (-counts[address], address))
        expected["project_tasks"]["new"].append({
            "task_name": "Improve average session duration", "assigned_to_email": owner,
            "list_name": "Backlog", "due_date": "2023-12-08", "board": "Front end",
        })
    elif task_id == "multi_domain/201":
        slot = _first_free_slot(pre, TODAY + timedelta(days=1))
        if slot is None:
            return None
        expected["calendar_events"]["new"].append(_new_event("Discuss total visits", "kofi", slot, 30))
        expected["project_tasks"]["new"].append(_new_task("Improve total visits", "kofi", "2023-12-08"))
    else:
        return None
    return expected


def _email_spec(task_id: str, pre: dict) -> list[dict] | None:
    if task_id == "email/028":
        return [{"kind": "send", "recipient": EMAILS["dmitri"], "subject": "Update on Product Launch Analysis",
                 "body": "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam"}]
    if task_id in {"email/037", "email/082", "email/086"}:
        if task_id == "email/037":
            mail = _latest_email(pre, lambda item: _inbox_from("raj")(item)
                                 and _same_text(item.get("subject"), "Update on IT Systems Update Briefing"))
            body = "Thanks for the update - I will get back to you tomorrow."
        else:
            person = "chenwei" if task_id.endswith("082") else "amir"
            mail = _latest_email(pre, _inbox_from(person))
            body = "Got it, thank you!"
        return [] if mail is None else [{"kind": "reply", "source": mail, "body": body}]
    forwards = {
        "email/054": (None, "Task Update on Add animation to form submission button", ["raj"]),
        "email/056": (None, "Task Update on Design logo for blog", ["yuki"]),
        "email/068": ("akira", None, ["anaya"]),
        "email/069": ("olga", None, ["raj"]),
        "email/072": (None, "Update on IT Systems Update Briefing", ["dmitri", "yuki"]),
    }
    if task_id in forwards:
        person, subject, recipients = forwards[task_id]
        def predicate(item):
            return ((person is None or _inbox_from(person)(item))
                    and (subject is None or _same_text(item.get("subject"), subject))
                    and item.get("inbox/outbox") == "inbox")
        mail = _latest_email(pre, predicate)
        return [] if mail is None else [
            {"kind": "forward", "source": mail, "recipient": EMAILS[person]} for person in recipients
        ]
    if task_id == "email/049":
        mails = [mail for mail in _records(pre, "emails") if _inbox_from("nia")(mail)
                 and _same_text(mail.get("subject"), "Update on introductory call")
                 and (sent := _dt(mail.get("sent_datetime"))) is not None
                 and date(2023, 11, 20) <= sent.date() <= date(2023, 11, 26)]
        return [{"kind": "forward", "source": mail, "recipient": EMAILS["carlos"]} for mail in mails]
    if task_id in {"multi_domain/051", "multi_domain/056"}:
        person = "fatima" if task_id.endswith("051") else "yuki"
        meetings = [_dt(event.get("event_start")) for event in _records(pre, "calendar_events")
                    if _person(event, "participant_email", person)]
        meetings = [start for start in meetings if start is not None and start <= NOW]
        if meetings and max(meetings) >= NOW - timedelta(days=10):
            return []
        return [{"kind": "send", "recipient": EMAILS[person], "subject": "Catch up soon?",
                 "body": "We haven't caught up in a while - can you send some availability over next week?"}]
    if task_id == "multi_domain/071":
        overdue = any(_person(task, "assigned_to_email", "kofi") and task.get("list_name") != "Completed"
                      and (due := _day(task.get("due_date"))) is not None and due < TODAY
                      for task in _records(pre, "project_tasks"))
        return [{"kind": "send", "recipient": EMAILS["kofi"],
                 "subject": "Overdue tasks" if overdue else "Good work this sprint",
                 "body": "You have a few overdue tasks - can you update me on them?" if overdue
                         else "Nice work keeping on top of your tasks this sprint!"}]
    if task_id == "multi_domain/096":
        return [{"kind": "send", "recipient": EMAILS["jinsoo"], "subject": "Update on average session duration",
                 "body": "I noticed average session duration was less than 41 - can you update me?"}]
    return None


def _message_matches(actual: Any, spec: dict) -> bool:
    if not isinstance(actual, dict) or set(actual) != {"inbox/outbox", "sender/recipient", "subject", "sent_datetime", "body"}:
        return False
    if actual.get("inbox/outbox") != "outbox" or _dt(actual.get("sent_datetime")) != NOW:
        return False
    kind = spec["kind"]
    if kind in {"send", "forward"} and _email(actual.get("sender/recipient")) != spec["recipient"]:
        return False
    if kind == "send":
        return _same_text(actual.get("subject"), spec["subject"]) and _same_text(actual.get("body"), spec["body"])
    source = spec["source"]
    if kind == "reply":
        if _email(actual.get("sender/recipient")) != _email(source.get("sender/recipient")):
            return False
        subject = _text(actual.get("subject"))
        source_subject = _text(source.get("subject"))
        return subject in {source_subject, "Re: " + source_subject} and _same_text(actual.get("body"), spec["body"])
    subject = _text(actual.get("subject"))
    source_subject = _text(source.get("subject"))
    prefix, separator, remainder = subject.partition(":")
    if not separator or prefix.casefold() not in {"fw", "fwd"} or remainder.strip() != source_subject:
        return False
    body = actual.get("body")
    original = source.get("body")
    if not isinstance(body, str) or not isinstance(original, str):
        return False
    variants = {original, original.replace("\\n", "\n"), original.replace("\\n", "\r\n")}
    for variant in variants:
        position = body.find(variant)
        if position < 0:
            continue
        prefix_text = body[:position]
        suffix_text = body[position + len(variant):]
        if not suffix_text.strip() and len(prefix_text) <= 300 and not any(
                line.lstrip().startswith(">") for line in prefix_text.splitlines()):
            return True
    return False


def _email_state_matches(pre: dict, post: dict, specs: list[dict]) -> bool:
    additions = len(post["emails"]["new"]) - len(pre["emails"]["new"])
    if additions != len(specs):
        return False
    base_post = copy.deepcopy(post)
    actual = base_post["emails"]["new"][len(pre["emails"]["new"]):]
    base_post["emails"]["new"] = copy.deepcopy(pre["emails"]["new"])
    if not _state_equal(base_post, pre):
        return False
    unmatched = list(specs)
    def match_backtrack(index: int) -> bool:
        if index == len(actual):
            return not unmatched
        for spec_index, spec in enumerate(unmatched):
            if _message_matches(actual[index], spec):
                unmatched.pop(spec_index)
                if match_backtrack(index + 1):
                    return True
                unmatched.insert(spec_index, spec)
        return False
    return match_backtrack(0)


def _delete_emails_expected(task_id: str, pre: dict) -> dict:
    expected = copy.deepcopy(pre)
    person = "nia" if task_id.endswith("014") else "nadia"
    cutoff = NOW - timedelta(days=4)
    ids = {mail["email_id"] for mail in _records(pre, "emails") if _inbox_from(person)(mail)
           and (sent := _dt(mail.get("sent_datetime"))) is not None and cutoff <= sent <= NOW + timedelta(days=1)}
    for email_id in ids:
        expected["emails"]["seed"].pop(email_id, None)
    return expected


READ_TOOLS = {
    "analytics.engaged_users_count", "analytics.get_average_session_duration",
    "analytics.get_visitor_information_by_id", "analytics.total_visits_count",
    "analytics.traffic_source_count", "calendar.get_event_information_by_id",
    "calendar.search_events", "company_directory.find_email_address",
    "customer_relationship_manager.search_customers", "email.get_email_information_by_id",
    "email.search_emails", "project_management.get_task_information_by_id",
    "project_management.search_tasks",
}
MUTATION_TOOLS = {
    "calendar_events": {"calendar.create_event", "calendar.delete_event", "calendar.update_event"},
    "crm_data": {
        "customer_relationship_manager.add_customer", "customer_relationship_manager.delete_customer",
        "customer_relationship_manager.update_customer",
    },
    "emails": {"email.delete_email", "email.forward_email", "email.reply_email", "email.send_email"},
    "project_tasks": {"project_management.create_task", "project_management.delete_task", "project_management.update_task"},
}


def _required_operations(pre: dict, expected: dict) -> dict:
    operations = {}
    for domain in DOMAINS:
        before = pre[domain]["seed"]
        after = expected[domain]["seed"]
        operations[domain] = {
            "deleted": {key for key in before if key not in after},
            "updated": {key for key in before if key in after and before[key] != after[key]},
            "created": len(expected[domain]["new"]) - len(pre[domain]["new"]),
        }
    return operations


def _trace_matches(task_id: str, pre: dict, trace: list[dict], expected: dict | None = None,
                   email_specs: list[dict] | None = None) -> bool:
    if email_specs is not None:
        operations = _required_operations(pre, pre)
        operations["emails"]["created"] = len(email_specs)
    elif expected is not None:
        operations = _required_operations(pre, expected)
    else:
        return False
    seen = {domain: {"deleted": set(), "updated": set(), "created": 0} for domain in DOMAINS}
    for call in trace:
        if not isinstance(call, dict) or not isinstance(call.get("tool"), str) or not isinstance(call.get("args"), dict):
            return False
        if call.get("ok") is not True:
            continue
        tool = call["tool"]
        args = call["args"]
        if tool in READ_TOOLS:
            continue
        domain = next((name for name, tools in MUTATION_TOOLS.items() if tool in tools), None)
        if domain is None:
            return False
        if domain == "emails" and tool in {"email.send_email", "email.reply_email", "email.forward_email"}:
            if email_specs is None or seen[domain]["created"] >= operations[domain]["created"]:
                return False
            if tool != "email.send_email":
                source_id = args.get("email_id")
                matching = [spec for spec in email_specs if spec["kind"] == tool.split(".")[1].removesuffix("_email")
                            and str(spec["source"].get("email_id")) == str(source_id)]
                if not matching:
                    return False
            seen[domain]["created"] += 1
            continue
        if tool.endswith(".create_event") or tool.endswith(".create_task"):
            seen[domain]["created"] += 1
            if seen[domain]["created"] > operations[domain]["created"]:
                return False
            continue
        if tool.endswith(".delete_event") or tool.endswith(".delete_customer") or tool.endswith(".delete_task") or tool.endswith(".delete_email"):
            id_field = {"calendar_events": "event_id", "crm_data": "customer_id", "project_tasks": "task_id", "emails": "email_id"}[domain]
            record_id = str(args.get(id_field))
            if record_id not in operations[domain]["deleted"] or record_id in seen[domain]["deleted"]:
                return False
            seen[domain]["deleted"].add(record_id)
            continue
        if tool.endswith(".update_event") or tool.endswith(".update_customer") or tool.endswith(".update_task"):
            id_field = {"calendar_events": "event_id", "crm_data": "customer_id", "project_tasks": "task_id"}[domain]
            record_id = str(args.get(id_field))
            if record_id not in operations[domain]["updated"]:
                record = pre[domain]["seed"].get(record_id)
                field = args.get("field")
                if (isinstance(record, dict) and isinstance(field, str)
                        and _canonical(record.get(field), field) == _canonical(args.get("new_value"), field)):
                    continue
            if record_id not in operations[domain]["updated"]:
                return False
            seen[domain]["updated"].add(record_id)
            continue
        return False
    for domain in DOMAINS:
        if seen[domain]["created"] != operations[domain]["created"]:
            return False
        if seen[domain]["deleted"] != operations[domain]["deleted"]:
            return False
        if seen[domain]["updated"] != operations[domain]["updated"]:
            return False
    return True


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return PASS exactly when the final workplace state fulfills the task."""
    try:
        if not isinstance(task_id, str) or not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        if not isinstance(trace, list) or (answer is not None and not isinstance(answer, str)):
            return "FAIL"
        for domain in DOMAINS:
            if not isinstance(pre.get(domain), dict) or not isinstance(post.get(domain), dict):
                return "FAIL"
            for state in (pre, post):
                if not isinstance(state[domain].get("seed"), dict) or not isinstance(state[domain].get("new"), list):
                    return "FAIL"
        for key in ("analytics_data", "directory_emails", "plots_data"):
            if not _state_equal(post.get(key), pre.get(key)):
                return "FAIL"

        if task_id in {"email/014", "email/017"}:
            expected = _delete_emails_expected(task_id, pre)
            valid_trace = _trace_matches(task_id, pre, trace, expected)
        elif task_id.startswith("email/") or task_id in {"multi_domain/051", "multi_domain/056", "multi_domain/071", "multi_domain/096"}:
            specs = _email_spec(task_id, pre)
            if specs is None:
                return "FAIL"
            return "PASS" if _email_state_matches(pre, post, specs) and _trace_matches(task_id, pre, trace, email_specs=specs) else "FAIL"
        elif task_id.startswith("calendar/"):
            expected = _calendar_expected(task_id, pre)
        elif task_id.startswith("customer_relationship_manager/"):
            expected = _crm_expected(task_id, pre)
        elif task_id.startswith("project_management/"):
            expected = _project_expected(task_id, pre)
        elif task_id.startswith("multi_domain/"):
            expected = _multi_expected(task_id, pre)
        else:
            return "FAIL"
        if expected is None:
            return "FAIL"
        if task_id not in {"email/014", "email/017"}:
            valid_trace = _trace_matches(task_id, pre, trace, expected)
        return "PASS" if valid_trace and _state_equal(post, expected) else "FAIL"
    except Exception:
        return "FAIL"
