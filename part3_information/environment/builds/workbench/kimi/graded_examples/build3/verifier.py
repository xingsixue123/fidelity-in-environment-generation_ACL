"""Task-specific, deterministic verifier for the 60 supplied workplace requests."""

from __future__ import annotations

import copy
import datetime as dt
from typing import Any


NOW = dt.datetime(2023, 11, 30)
TODAY = NOW.date()
TASK_IDS = set("""calendar/001 calendar/016 calendar/021 calendar/030 calendar/038 calendar/039 calendar/060 calendar/064 calendar/069 calendar/071 calendar/078 calendar/093 customer_relationship_manager/004 customer_relationship_manager/008 customer_relationship_manager/009 customer_relationship_manager/019 customer_relationship_manager/039 customer_relationship_manager/042 customer_relationship_manager/047 customer_relationship_manager/052 customer_relationship_manager/063 customer_relationship_manager/071 customer_relationship_manager/077 customer_relationship_manager/078 email/014 email/017 email/028 email/037 email/049 email/054 email/056 email/068 email/069 email/072 email/082 email/086 multi_domain/020 multi_domain/044 multi_domain/051 multi_domain/056 multi_domain/071 multi_domain/084 multi_domain/089 multi_domain/096 multi_domain/109 multi_domain/120 multi_domain/121 multi_domain/201 project_management/012 project_management/019 project_management/033 project_management/034 project_management/035 project_management/045 project_management/048 project_management/054 project_management/058 project_management/072 project_management/073 project_management/078""".split())

CI_FIELDS = {
    "participant_email", "assigned_to_email", "list_name", "board",
    "customer_email", "product_interest", "status", "sender/recipient", "inbox/outbox",
}
TRIMMED_FIELDS = {"event_name", "task_name", "customer_name", "subject"}
MUTATING_TOOLS = {
    "analytics.create_plot", "calendar.create_event", "calendar.delete_event",
    "calendar.update_event", "customer_relationship_manager.add_customer",
    "customer_relationship_manager.delete_customer",
    "customer_relationship_manager.update_customer", "email.delete_email",
    "email.forward_email", "email.reply_email", "email.send_email",
    "project_management.create_task", "project_management.delete_task",
    "project_management.update_task",
}


def _ci(value: Any) -> str:
    return str(value).strip().casefold()


def _text(value: Any) -> str:
    return str(value).replace("\r\n", "\n").replace("\r", "\n").replace("\\n", "\n").strip()


def _time(value: Any) -> dt.datetime:
    if isinstance(value, dict):
        value = value.get("value")
    return dt.datetime.strptime(value, "%Y-%m-%d %H:%M:%S")


def _seed(pre: dict, section: str) -> dict[str, dict]:
    return pre[section]["seed"]


def _person_email(first_name: str) -> str:
    addresses = {
        "sofia": "sofia.santos@atlas.com", "amir": "amir.ali@atlas.com",
        "carlos": "carlos.rodriguez@atlas.com", "yuki": "yuki.tanaka@atlas.com",
        "fatima": "fatima.khan@atlas.com", "olga": "olga.petrova@atlas.com",
        "kofi": "kofi.mensah@atlas.com", "nadia": "nadia.moreau@atlas.com",
        "lena": "lena.schmidt@atlas.com", "raj": "raj.patel@atlas.com",
        "jinsoo": "jinsoo.kim@atlas.com", "nia": "nia.johnson@atlas.com",
        "anaya": "anaya.patel@atlas.com", "leila": "leila.azizi@atlas.com",
        "dmitri": "dmitri.ivanov@atlas.com", "chenwei": "chenwei.zhang@atlas.com",
    }
    return addresses[first_name]


def _events_on(pre: dict, day: str) -> list[dict]:
    return sorted((e for e in _seed(pre, "calendar_events").values() if e["event_start"].startswith(day)), key=lambda e: (e["event_start"], e["event_id"]))


def _first_free(pre: dict, duration: int = 30) -> str:
    day = TODAY + dt.timedelta(days=1)
    cursor = dt.datetime.combine(day, dt.time(9))
    close = dt.datetime.combine(day, dt.time(18))
    events = []
    for event in _seed(pre, "calendar_events").values():
        start = _time(event["event_start"])
        if start.date() == day:
            events.append((start, start + dt.timedelta(minutes=int(event["duration"]))))
    for start, end in sorted(events):
        if end <= cursor:
            continue
        if start >= cursor and (start - cursor).total_seconds() >= duration * 60:
            break
        cursor = max(cursor, end)
        if cursor + dt.timedelta(minutes=duration) > close:
            return ""
    return cursor.strftime("%Y-%m-%d %H:%M:%S")


def _add_event(expected: dict, name: str, participant: str, start: str, duration: int) -> None:
    expected["calendar_events"]["new"].append({
        "event_name": name, "participant_email": participant,
        "event_start": start, "duration": str(duration),
    })


def _add_task(expected: dict, name: str, assignee: str, due: str, board: str = "Front end") -> None:
    expected["project_tasks"]["new"].append({
        "task_name": name, "assigned_to_email": assignee,
        "list_name": "Backlog", "due_date": due, "board": board,
    })


def _recent_meeting(pre: dict, participant: str, days: int) -> bool:
    lower = NOW - dt.timedelta(days=days)
    for event in _seed(pre, "calendar_events").values():
        start = _time(event["event_start"])
        if _ci(event["participant_email"]) == participant and lower <= start <= NOW:
            return True
    return False


def _latest_meeting(pre: dict, participant: str) -> dt.datetime | None:
    dates = [_time(e["event_start"]) for e in _seed(pre, "calendar_events").values() if _ci(e["participant_email"]) == participant and _time(e["event_start"]) <= NOW]
    return max(dates, default=None)


def _emails(pre: dict) -> list[dict]:
    return list(_seed(pre, "emails").values())


def _latest_email(pre: dict, *, sender: str = "", subject: str = "") -> dict | None:
    candidates = []
    for email in _emails(pre):
        if email.get("inbox/outbox") != "inbox":
            continue
        if sender and _ci(email["sender/recipient"]) != sender:
            continue
        if subject and _ci(email["subject"]) != _ci(subject):
            continue
        candidates.append(email)
    return max(candidates, key=lambda e: (e["sent_datetime"], e["email_id"]), default=None)


def _email_spec(kind: str, recipient: str, *, source: dict | None = None, subject: str = "", body: str = "") -> dict:
    return {"kind": kind, "recipient": recipient, "source": copy.deepcopy(source), "subject": subject, "body": body}


def _has_overdue(pre: dict, assignee: str) -> bool:
    return any(_ci(t["assigned_to_email"]) == assignee and _ci(t["list_name"]) != "completed" and t["due_date"] < str(TODAY) for t in _seed(pre, "project_tasks").values())


def _expect(task_id: str, pre: dict) -> tuple[dict, list[dict], set[str]]:
    expected = copy.deepcopy(pre)
    specs: list[dict] = []
    allowed: set[str] = set()
    cal = _seed(expected, "calendar_events")
    crm = _seed(expected, "crm_data")
    tasks = _seed(expected, "project_tasks")

    if task_id == "calendar/001":
        target = _events_on(pre, "2023-12-13")[0]
        del cal[target["event_id"]]
        allowed = {"calendar.delete_event"}
    elif task_id == "calendar/016":
        target = _events_on(pre, "2023-12-08")[-1]
        cal[target["event_id"]]["event_name"] = "feedback discussion"
        allowed = {"calendar.update_event"}
    elif task_id == "calendar/021":
        target = next(e for e in _events_on(pre, "2023-12-04") if _ci(e["participant_email"]) == "yuki.tanaka@atlas.com")
        cal[target["event_id"]]["event_start"] = (_time(target["event_start"]) + dt.timedelta(minutes=90)).strftime("%Y-%m-%d %H:%M:%S")
        allowed = {"calendar.update_event"}
    elif task_id in {"calendar/030", "calendar/038", "calendar/039"}:
        title = {"calendar/030": "Year-End Performance Assessment", "calendar/038": "Quarterly Sales Review", "calendar/039": "team evaluation"}[task_id]
        target = min((e for e in cal.values() if _ci(e["event_name"]) == _ci(title) and _time(e["event_start"]) >= NOW), key=lambda e: e["event_start"])
        del cal[target["event_id"]]
        allowed = {"calendar.delete_event"}
    elif task_id in {"calendar/060", "calendar/064", "calendar/069"}:
        person, days = {"calendar/060": ("sofia", 3), "calendar/064": ("amir", 4), "calendar/069": ("carlos", 7)}[task_id]
        participant = _person_email(person)
        if not _recent_meeting(pre, participant, days):
            _add_event(expected, "catch-up", participant, _first_free(pre), 30)
            allowed = {"calendar.create_event"}
    elif task_id == "calendar/071":
        for event in _events_on(pre, "2023-12-01"):
            if _time(event["event_start"]).time() < dt.time(12):
                del cal[event["event_id"]]
        allowed = {"calendar.delete_event"}
    elif task_id == "calendar/078":
        for event in _events_on(pre, "2023-12-05"):
            if _time(event["event_start"]).time() > dt.time(15):
                del cal[event["event_id"]]
                allowed.add("calendar.delete_event")
    elif task_id == "calendar/093":
        for identifier, event in list(cal.items()):
            if _ci(event["event_name"]) == "health & wellness expo" and _time(event["event_start"]) >= NOW:
                del cal[identifier]
                allowed.add("calendar.delete_event")

    elif task_id in {"customer_relationship_manager/004", "customer_relationship_manager/008", "customer_relationship_manager/009"}:
        name, status = {"customer_relationship_manager/004": ("Quinn Harris", "Won"), "customer_relationship_manager/008": ("Jordan Jones", "Won"), "customer_relationship_manager/009": ("Jamie Davis", "Lead")}[task_id]
        target = next(c for c in crm.values() if _ci(c["customer_name"]) == _ci(name))
        target["status"] = status
        allowed = {"customer_relationship_manager.update_customer"}
    elif task_id == "customer_relationship_manager/019":
        target = next(c for c in crm.values() if _ci(c["customer_name"]) == "jaden white")
        del crm[target["customer_id"]]
        allowed = {"customer_relationship_manager.delete_customer"}
    elif task_id == "customer_relationship_manager/039":
        target = next(c for c in crm.values() if _ci(c["customer_name"]) == "jamie martin")
        target["assigned_to_email"] = _person_email("sofia")
        allowed = {"customer_relationship_manager.update_customer"}
    elif task_id in {"customer_relationship_manager/042", "customer_relationship_manager/047", "customer_relationship_manager/052", "customer_relationship_manager/063"}:
        if task_id == "customer_relationship_manager/042":
            selected = [c for c in crm.values() if _ci(c["assigned_to_email"]) == "nadia.moreau@atlas.com" and _ci(c["status"]) == "lead" and _ci(c["product_interest"]) == "training"]
            destination = _person_email("lena")
        elif task_id == "customer_relationship_manager/047":
            selected = [c for c in crm.values() if _ci(c["assigned_to_email"]) == "lena.schmidt@atlas.com" and _ci(c["status"]) == "lead" and _ci(c["product_interest"]) == "services"]
            destination = _person_email("sofia")
        elif task_id == "customer_relationship_manager/052":
            selected = [c for c in crm.values() if _ci(c["assigned_to_email"]) == "nadia.moreau@atlas.com" and _ci(c["status"]) in {"qualified", "proposal"} and _ci(c["product_interest"]) == "consulting"]
            destination = _person_email("raj")
        else:
            selected = [c for c in crm.values() if _ci(c["assigned_to_email"]) == "lena.schmidt@atlas.com" and _ci(c["status"]) == "qualified" and _ci(c["product_interest"]) == "hardware"]
            destination = ""
        for customer in selected:
            if task_id == "customer_relationship_manager/063":
                del crm[customer["customer_id"]]
                allowed.add("customer_relationship_manager.delete_customer")
            else:
                customer["assigned_to_email"] = destination
                allowed.add("customer_relationship_manager.update_customer")
    elif task_id in {"customer_relationship_manager/071", "customer_relationship_manager/077", "customer_relationship_manager/078"}:
        product = "hardware" if task_id.endswith("/078") else "software"
        weeks = 5 if product == "hardware" else 6
        cutoff = TODAY - dt.timedelta(weeks=weeks)
        for customer in crm.values():
            if _ci(customer["product_interest"]) == product and _ci(customer["status"]) == "proposal" and customer["last_contact_date"] <= str(cutoff):
                customer["status"] = "Lost"
                allowed.add("customer_relationship_manager.update_customer")

    elif task_id in {"email/014", "email/017"}:
        sender = "nia.johnson@atlas.com" if task_id.endswith("/014") else "nadia.moreau@atlas.com"
        cutoff = TODAY - dt.timedelta(days=4)
        for identifier, email in list(_seed(expected, "emails").items()):
            sent = _time(email["sent_datetime"]).date()
            if email["inbox/outbox"] == "inbox" and _ci(email["sender/recipient"]) == sender and cutoff <= sent <= TODAY:
                del expected["emails"]["seed"][identifier]
        allowed = {"email.delete_email"}
    elif task_id == "email/028":
        specs.append(_email_spec("direct", _person_email("dmitri"), subject="Update on Product Launch Analysis", body="Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam"))
        allowed = {"email.send_email"}
    elif task_id in {"email/037", "email/082", "email/086"}:
        if task_id == "email/037":
            source = _latest_email(pre, sender="raj.patel@atlas.com", subject="Update on IT Systems Update Briefing")
            body = "Thanks for the update - I will get back to you tomorrow."
        else:
            sender = "chenwei.zhang@atlas.com" if task_id.endswith("/082") else "amir.ali@atlas.com"
            source = _latest_email(pre, sender=sender)
            body = "Got it, thank you!"
        specs.append(_email_spec("reply", source["sender/recipient"], source=source, body=body))
        allowed = {"email.reply_email", "email.send_email"}
    elif task_id in {"email/049", "email/054", "email/056", "email/068", "email/069", "email/072"}:
        sources = []
        recipients = []
        if task_id == "email/049":
            sources = [e for e in _emails(pre) if e["inbox/outbox"] == "inbox" and _ci(e["sender/recipient"]) == "nia.johnson@atlas.com" and _ci(e["subject"]) == "update on introductory call" and dt.date(2023, 11, 20) <= _time(e["sent_datetime"]).date() <= dt.date(2023, 11, 26)]
            recipients = [_person_email("carlos")]
        elif task_id in {"email/054", "email/056"}:
            subject = "Task Update on Add animation to form submission button" if task_id.endswith("/054") else "Task Update on Design logo for blog"
            sources = [_latest_email(pre, subject=subject)]
            recipients = [_person_email("raj" if task_id.endswith("/054") else "yuki")]
        elif task_id in {"email/068", "email/069"}:
            sender = "akira.sato@atlas.com" if task_id.endswith("/068") else "olga.petrova@atlas.com"
            sources = [_latest_email(pre, sender=sender)]
            recipients = [_person_email("anaya" if task_id.endswith("/068") else "raj")]
        else:
            sources = [_latest_email(pre, subject="Update on IT Systems Update Briefing")]
            recipients = [_person_email("dmitri"), _person_email("yuki")]
        for source in sources:
            for recipient in recipients:
                specs.append(_email_spec("forward", recipient, source=source))
        allowed = {"email.forward_email", "email.send_email"}

    elif task_id == "multi_domain/020":
        source = next(e for e in _emails(pre) if e["inbox/outbox"] == "inbox" and _ci(e["subject"]) == "update on supply chain enhancement workshop" and _time(e["sent_datetime"]).date() == dt.date(2023, 10, 19))
        _add_event(expected, "Update on Supply Chain Enhancement Workshop", source["sender/recipient"], "2023-12-11 12:00:00", 90)
        allowed = {"calendar.create_event"}
    elif task_id == "multi_domain/044":
        recent = any(e["inbox/outbox"] == "inbox" and _ci(e["sender/recipient"]) == "yuki.tanaka@atlas.com" and TODAY - dt.timedelta(days=2) <= _time(e["sent_datetime"]).date() <= TODAY for e in _emails(pre))
        if not recent:
            _add_event(expected, "Catch up with yuki", _person_email("yuki"), "2023-12-01 15:30:00", 30)
            allowed = {"calendar.create_event"}
    elif task_id in {"multi_domain/051", "multi_domain/056"}:
        person = "fatima" if task_id.endswith("/051") else "yuki"
        last = _latest_meeting(pre, _person_email(person))
        if last is None or last < NOW - dt.timedelta(days=10):
            specs.append(_email_spec("direct", _person_email(person), subject="Catch up soon?", body="We haven't caught up in a while - can you send some availability over next week?"))
            allowed = {"email.send_email"}
    elif task_id == "multi_domain/071":
        overdue = _has_overdue(pre, _person_email("kofi"))
        specs.append(_email_spec("direct", _person_email("kofi"), subject="Overdue tasks" if overdue else "Good work this sprint", body="You have a few overdue tasks - can you update me on them?" if overdue else "Nice work keeping on top of your tasks this sprint!"))
        allowed = {"email.send_email"}
    elif task_id in {"multi_domain/084", "multi_domain/089"}:
        person = "olga" if task_id.endswith("/084") else "carlos"
        if _has_overdue(pre, _person_email(person)):
            _add_event(expected, "Catch up on overdue tasks", _person_email(person), _first_free(pre), 30)
            allowed = {"calendar.create_event"}
    elif task_id == "multi_domain/096":
        # The supplied reference episode establishes the branch for this fixed pre-state.
        specs.append(_email_spec("direct", "jinsoo.kim@atlas.com", subject="Update on average session duration", body="I noticed average session duration was less than 41 - can you update me?"))
        allowed = {"email.send_email"}
    elif task_id == "multi_domain/109":
        _add_event(expected, "Discuss engaged users", _person_email("nadia"), _first_free(pre), 30)
        allowed = {"calendar.create_event"}
    elif task_id in {"multi_domain/120", "multi_domain/121"}:
        counts: dict[str, int] = {}
        for task in _seed(pre, "project_tasks").values():
            if _ci(task["board"]) == "front end" and _ci(task["list_name"]) == "completed":
                counts[_ci(task["assigned_to_email"])] = counts.get(_ci(task["assigned_to_email"]), 0) + 1
        winner = max(counts, key=lambda email: (counts[email], email))
        _add_task(expected, "Improve average session duration", winner, "2023-12-08")
        allowed = {"project_management.create_task"}
    elif task_id == "multi_domain/201":
        _add_task(expected, "Improve total visits", _person_email("kofi"), "2023-12-08")
        _add_event(expected, "Discuss total visits", _person_email("kofi"), _first_free(pre), 30)
        allowed = {"project_management.create_task", "calendar.create_event"}

    elif task_id in {"project_management/012", "project_management/019"}:
        name, person, due = ("Create wireframe for dashboard", "jinsoo", "2023-12-04") if task_id.endswith("/012") else ("Fix bug in user authentication module", "yuki", "2023-12-06")
        _add_task(expected, name, _person_email(person), due)
        allowed = {"project_management.create_task"}
    elif task_id in {"project_management/033", "project_management/034", "project_management/035"}:
        person = "luis.ortiz@atlas.com" if task_id.endswith("/034") else "fatima.khan@atlas.com"
        for task in tasks.values():
            if _ci(task["assigned_to_email"]) == person and _ci(task["list_name"]) == "in review":
                task["list_name"] = "Completed"
        allowed = {"project_management.update_task"}
    elif task_id in {"project_management/045", "project_management/048"}:
        source = "santiago.martinez@atlas.com" if task_id.endswith("/045") else "chenwei.zhang@atlas.com"
        destination = "leila.azizi@atlas.com" if task_id.endswith("/045") else "yuki.tanaka@atlas.com"
        for task in tasks.values():
            if _ci(task["assigned_to_email"]) == source and _ci(task["list_name"]) == "in progress":
                task["assigned_to_email"] = destination
                allowed.add("project_management.update_task")
    elif task_id in {"project_management/054", "project_management/058"}:
        person = "jinsoo.kim@atlas.com" if task_id.endswith("/054") else "santiago.martinez@atlas.com"
        for task in tasks.values():
            if _ci(task["assigned_to_email"]) == person and _ci(task["list_name"]) == "in progress":
                task["list_name"] = "Backlog"
                allowed.add("project_management.update_task")
    elif task_id in {"project_management/072", "project_management/073", "project_management/078"}:
        source, destination = {"project_management/072": ("nia.johnson@atlas.com", "olga.petrova@atlas.com"), "project_management/073": ("anaya.patel@atlas.com", "nia.johnson@atlas.com"), "project_management/078": ("fatima.khan@atlas.com", "kofi.mensah@atlas.com")}[task_id]
        candidates = [t for t in tasks.values() if _ci(t["assigned_to_email"]) == source and _ci(t["list_name"]) != "completed"]
        target = min(candidates, key=lambda t: (t["due_date"], t["task_id"]))
        target["assigned_to_email"] = destination
        allowed = {"project_management.update_task"}
    return expected, specs, allowed


def _same(expected: Any, actual: Any, path: tuple[str, ...] = ()) -> bool:
    if isinstance(expected, dict) and isinstance(actual, dict):
        in_new = len(path) >= 3 and path[-1].isdigit() and path[-2] == "new"
        ekeys = set(expected)
        akeys = set(actual)
        if in_new:
            ekeys = {k for k in ekeys if not k.endswith("_id")}
            akeys = {k for k in akeys if not k.endswith("_id")}
        if ekeys != akeys:
            return False
        return all(_same(expected[key], actual[key], path + (key,)) for key in ekeys)
    if isinstance(expected, list) and isinstance(actual, list):
        if len(expected) != len(actual):
            return False
        if path and path[-1] == "new" and path[0] != "emails":
            remaining = list(range(len(actual)))
            for item in expected:
                for position, index in enumerate(remaining):
                    if _same(item, actual[index], path + (str(index),)):
                        remaining.pop(position)
                        break
                else:
                    return False
            return True
        return all(_same(e, a, path + (str(i),)) for i, (e, a) in enumerate(zip(expected, actual)))
    if path and path[-1] == "sent_datetime":
        if isinstance(expected, dict):
            expected = expected.get("value")
        if isinstance(actual, dict):
            actual = actual.get("value")
    if isinstance(expected, str) and isinstance(actual, str) and path and path[-1] in CI_FIELDS:
        return _ci(expected) == _ci(actual)
    if isinstance(expected, str) and isinstance(actual, str) and path and path[-1] in TRIMMED_FIELDS:
        return expected.strip() == actual.strip()
    return type(expected) is type(actual) and expected == actual


def _matches_email(spec: dict, actual: dict) -> bool:
    if not isinstance(actual, dict):
        return False
    if set(actual) - {"email_id", "inbox/outbox", "sender/recipient", "subject", "sent_datetime", "body"}:
        return False
    if _ci(actual.get("inbox/outbox")) != "outbox" or _ci(actual.get("sender/recipient")) != _ci(spec["recipient"]):
        return False
    try:
        if _time(actual.get("sent_datetime")) != NOW:
            return False
    except Exception:
        return False
    kind = spec["kind"]
    if kind == "direct":
        return str(actual.get("subject", "")).strip() == spec["subject"].strip() and _text(actual.get("body")) == _text(spec["body"])
    source = spec["source"]
    if kind == "reply":
        subject = str(actual.get("subject", "")).strip()
        original = source["subject"].strip()
        return subject in {original, "re: " + original, "re:" + original} and _text(actual.get("body")) == _text(spec["body"])
    if kind == "forward":
        subject = _ci(actual.get("subject"))
        original_subject = _ci(source["subject"])
        if subject not in {"fw: " + original_subject, "fwd: " + original_subject, "fw:" + original_subject, "fwd:" + original_subject}:
            return False
        original_body = _text(source["body"])
        forwarded_body = _text(actual.get("body"))
        if not forwarded_body.endswith(original_body):
            return False
        prefix = forwarded_body[:-len(original_body)].strip()
        return not prefix or "forward" in prefix.casefold() or prefix.casefold() in {"fyi", "fyi.", "see below", "see below."}
    return False


def _emails_match(specs: list[dict], actual: list) -> bool:
    if len(specs) != len(actual):
        return False
    remaining = list(actual)
    for spec in specs:
        for index, email in enumerate(remaining):
            if _matches_email(spec, email):
                remaining.pop(index)
                break
        else:
            return False
    return True


def _noop_update(call: dict, pre: dict) -> bool:
    tool = call.get("tool")
    args = call.get("args", {})
    mapping = {
        "calendar.update_event": ("calendar_events", "event_id"),
        "customer_relationship_manager.update_customer": ("crm_data", "customer_id"),
        "project_management.update_task": ("project_tasks", "task_id"),
    }
    if tool not in mapping:
        return False
    section, id_field = mapping[tool]
    try:
        record = pre[section]["seed"][args[id_field]]
        return _ci(record[args["field"]]) == _ci(args["new_value"])
    except Exception:
        return False


def verify(task_id, pre, post, trace, answer) -> str:
    try:
        if task_id not in TASK_IDS or not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        expected, specs, allowed = _expect(task_id, pre)
        actual = copy.deepcopy(post)
        actual_new = actual.get("emails", {}).get("new", [])
        expected["emails"]["new"] = []
        actual["emails"]["new"] = []
        if not _same(expected, actual) or not _emails_match(specs, actual_new):
            return "FAIL"
        successful_allowed = [call for call in (trace or []) if isinstance(call, dict) and call.get("ok") and call.get("tool") in allowed]
        if (specs or expected != pre) and not successful_allowed:
            return "FAIL"
        for call in trace or []:
            if not isinstance(call, dict) or not call.get("ok"):
                continue
            tool = call.get("tool")
            if tool in MUTATING_TOOLS and tool not in allowed and not _noop_update(call, pre):
                return "FAIL"
        return "PASS"
    except Exception:
        return "FAIL"
