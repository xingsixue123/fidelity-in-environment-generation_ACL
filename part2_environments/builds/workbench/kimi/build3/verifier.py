"""Task-specific, end-state verifier for the sixty supplied requests."""

from __future__ import annotations

import copy
import datetime as dt
import json

from env import NOW, synthetic_analytics_rows


EMAILS = {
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


def _records(state: dict, table: str) -> list[dict]:
    group = state[table]
    return list(group["seed"].values()) + list(group["new"])


def _named(rows: list[dict], name: str, field: str = "customer_name") -> list[dict]:
    return [row for row in rows if str(row.get(field, "")).casefold() == name.casefold()]


def _update(state: dict, table: str, id_field: str, ids: set[str], field: str, value: str) -> None:
    for record in _records(state, table):
        if record[id_field] in ids:
            record[field] = value


def _delete(state: dict, table: str, id_field: str, ids: set[str]) -> None:
    group = state[table]
    group["seed"] = {key: value for key, value in group["seed"].items() if key not in ids}
    group["new"] = [record for record in group["new"] if record[id_field] not in ids]


def _next_id(state: dict, table: str, id_field: str) -> str:
    numbers = [int(row[id_field]) for row in _records(state, table) if str(row[id_field]).isdigit()]
    return f"{max(numbers, default=-1) + 1:08d}"


def _add(state: dict, table: str, id_field: str, values: dict) -> None:
    record = {id_field: _next_id(state, table, id_field), **values}
    state[table]["new"].append(record)


def _add_event(state: dict, name: str, person: str, start: str, duration: str) -> None:
    _add(state, "calendar_events", "event_id", {
        "event_name": name,
        "participant_email": EMAILS.get(person, person),
        "event_start": start,
        "duration": duration,
    })


def _add_email(state: dict, recipient: str, subject: str, body: str) -> None:
    _add(state, "emails", "email_id", {
        "inbox/outbox": "outbox",
        "sender/recipient": EMAILS.get(recipient, recipient),
        "sent_datetime": NOW.strftime("%Y-%m-%d %H:%M:%S"),
        "subject": subject,
        "body": body,
    })


def _add_reply(state: dict, original: dict, body: str) -> None:
    subject = original["subject"]
    if not subject.casefold().startswith("re:"):
        subject = "Re: " + subject
    _add_email(state, original["sender/recipient"], subject, body)


def _add_forward(state: dict, original: dict, recipient: str) -> None:
    subject = original["subject"]
    if not subject.casefold().startswith("fwd:"):
        subject = "Fwd: " + subject
    _add_email(state, EMAILS[recipient], subject, original["body"])


def _add_task(state: dict, name: str, person: str) -> None:
    _add(state, "project_tasks", "task_id", {
        "task_name": name,
        "assigned_to_email": EMAILS[person],
        "list_name": "Backlog",
        "due_date": "2023-12-08",
        "board": "Front end",
    })


def _events_on(pre: dict, day: str) -> list[dict]:
    return sorted(
        (event for event in _records(pre, "calendar_events") if event["event_start"].startswith(day)),
        key=lambda event: (event["event_start"], event["event_id"]),
    )


def _first_free(pre: dict, day: str, minutes: int = 30) -> str:
    date = dt.date.fromisoformat(day)
    cursor = dt.datetime.combine(date, dt.time(9, 0))
    close = dt.datetime.combine(date, dt.time(18, 0))
    events = sorted(_events_on(pre, day), key=lambda event: event["event_start"])
    for event in events:
        start = dt.datetime.fromisoformat(event["event_start"])
        end = start + dt.timedelta(minutes=int(event["duration"]))
        if cursor + dt.timedelta(minutes=minutes) <= start:
            break
        cursor = max(cursor, end)
    if cursor + dt.timedelta(minutes=minutes) > close:
        raise ValueError("no free slot")
    return cursor.strftime("%Y-%m-%d %H:%M:%S")


def _recent_meeting(pre: dict, person: str, days: int) -> bool:
    cutoff = NOW - dt.timedelta(days=days)
    for event in _records(pre, "calendar_events"):
        if not event["participant_email"].casefold().startswith(person + "."):
            continue
        start = dt.datetime.fromisoformat(event["event_start"])
        if cutoff <= start <= NOW:
            return True
    return False


def _latest_email(pre: dict, subject: str | None = None, sender: str | None = None, include_future: bool = False) -> dict:
    candidates = []
    for email in _records(pre, "emails"):
        sent = dt.datetime.fromisoformat(email["sent_datetime"])
        if (sent > NOW and not include_future) or email["inbox/outbox"] != "inbox":
            continue
        if subject is not None and subject.casefold() not in email["subject"].casefold():
            continue
        if sender is not None and not email["sender/recipient"].casefold().startswith(sender + "."):
            continue
        candidates.append(email)
    if not candidates:
        raise ValueError("requested source email is absent")
    return max(candidates, key=lambda email: (email["sent_datetime"], email["email_id"]))


def _overdue(pre: dict, person: str) -> bool:
    return any(
        task["assigned_to_email"].casefold().startswith(person + ".")
        and task["list_name"] != "Completed"
        and task["due_date"] < NOW.date().isoformat()
        for task in _records(pre, "project_tasks")
    )


def _analytics_condition(pre: dict, metric: str, start: str, operator: str, threshold: float) -> bool:
    rows = synthetic_analytics_rows(pre)
    end = NOW.date()
    day = dt.date.fromisoformat(start)
    while day <= end:
        daily = [row for row in rows if row["date_of_visit"] == day.isoformat()]
        if metric == "average" and daily:
            value = round(sum(float(row["session_duration_seconds"]) for row in daily) / len(daily), 1)
        elif metric == "engaged":
            value = sum(row["user_engaged"] == "True" for row in daily)
        elif metric != "average":
            value = len(daily)
        else:
            day += dt.timedelta(days=1)
            continue
        if (operator == "lt" and value < threshold) or (operator == "gt" and value > threshold):
            return True
        day += dt.timedelta(days=1)
    return False


def _expected_state(task_id: str, pre: dict) -> dict:
    expected = copy.deepcopy(pre)
    events = _records(pre, "calendar_events")
    customers = _records(pre, "crm_data")
    tasks = _records(pre, "project_tasks")

    if task_id == "calendar/001":
        target = _events_on(pre, "2023-12-13")[0]
        _delete(expected, "calendar_events", "event_id", {target["event_id"]})
    elif task_id == "calendar/016":
        target = _events_on(pre, "2023-12-08")[-1]
        _update(expected, "calendar_events", "event_id", {target["event_id"]}, "event_name", "feedback discussion")
    elif task_id == "calendar/021":
        matches = [event for event in _events_on(pre, "2023-12-04") if event["participant_email"].startswith("yuki.")]
        target = matches[0]
        start = dt.datetime.fromisoformat(target["event_start"]) + dt.timedelta(minutes=90)
        _update(expected, "calendar_events", "event_id", {target["event_id"]}, "event_start", start.strftime("%Y-%m-%d %H:%M:%S"))
    elif task_id in ("calendar/030", "calendar/038", "calendar/039"):
        name = {"calendar/030": "Year-End Performance Assessment", "calendar/038": "Quarterly Sales Review", "calendar/039": "team evaluation"}[task_id]
        future = [event for event in events if name.casefold() in event["event_name"].casefold() and dt.datetime.fromisoformat(event["event_start"]) >= NOW]
        target = min(future, key=lambda event: (event["event_start"], event["event_id"]))
        _delete(expected, "calendar_events", "event_id", {target["event_id"]})
    elif task_id in ("calendar/060", "calendar/064", "calendar/069"):
        person, days = {"calendar/060": ("sofia", 3), "calendar/064": ("amir", 4), "calendar/069": ("carlos", 7)}[task_id]
        if not _recent_meeting(pre, person, days):
            _add_event(expected, "catch-up", person, _first_free(pre, "2023-12-01"), "30")
    elif task_id == "calendar/071":
        ids = {event["event_id"] for event in _events_on(pre, "2023-12-01") if event["event_start"][11:16] < "12:00"}
        _delete(expected, "calendar_events", "event_id", ids)
    elif task_id == "calendar/078":
        ids = {event["event_id"] for event in _events_on(pre, "2023-12-05") if event["event_start"][11:16] > "15:00"}
        _delete(expected, "calendar_events", "event_id", ids)
    elif task_id == "calendar/093":
        ids = {event["event_id"] for event in events if "health & wellness expo" in event["event_name"].casefold() and dt.datetime.fromisoformat(event["event_start"]) > NOW}
        _delete(expected, "calendar_events", "event_id", ids)

    elif task_id in ("customer_relationship_manager/004", "customer_relationship_manager/008", "customer_relationship_manager/009"):
        name, status = {"customer_relationship_manager/004": ("Quinn Harris", "Won"), "customer_relationship_manager/008": ("Jordan Jones", "Won"), "customer_relationship_manager/009": ("Jamie Davis", "Lead")}[task_id]
        ids = {row["customer_id"] for row in _named(customers, name)}
        _update(expected, "crm_data", "customer_id", ids, "status", status)
    elif task_id == "customer_relationship_manager/019":
        ids = {row["customer_id"] for row in _named(customers, "Jaden White")}
        _delete(expected, "crm_data", "customer_id", ids)
    elif task_id == "customer_relationship_manager/039":
        ids = {row["customer_id"] for row in _named(customers, "Jamie Martin")}
        _update(expected, "crm_data", "customer_id", ids, "assigned_to_email", EMAILS["sofia"])
    elif task_id in ("customer_relationship_manager/042", "customer_relationship_manager/047", "customer_relationship_manager/052", "customer_relationship_manager/063"):
        if task_id.endswith("/042"):
            selected = [row for row in customers if row["assigned_to_email"].startswith("nadia.") and row["status"] == "Lead" and row["product_interest"] == "Training"]
            destination, deletion = "lena", False
        elif task_id.endswith("/047"):
            selected = [row for row in customers if row["assigned_to_email"].startswith("lena.") and row["status"] == "Lead" and row["product_interest"] == "Services"]
            destination, deletion = "sofia", False
        elif task_id.endswith("/052"):
            selected = [row for row in customers if row["assigned_to_email"].startswith("nadia.") and row["status"] in ("Qualified", "Proposal") and row["product_interest"] == "Consulting"]
            destination, deletion = "raj", False
        else:
            selected = [row for row in customers if row["assigned_to_email"].startswith("lena.") and row["status"] == "Qualified" and row["product_interest"] == "Hardware"]
            destination, deletion = "lena", True
        ids = {row["customer_id"] for row in selected}
        if deletion:
            _delete(expected, "crm_data", "customer_id", ids)
        else:
            _update(expected, "crm_data", "customer_id", ids, "assigned_to_email", EMAILS[destination])
    elif task_id in ("customer_relationship_manager/071", "customer_relationship_manager/077", "customer_relationship_manager/078"):
        product, weeks = ("Hardware", 5) if task_id.endswith("/078") else ("Software", 6)
        cutoff = (NOW - dt.timedelta(weeks=weeks)).date().isoformat()
        ids = {row["customer_id"] for row in customers if row["status"] == "Proposal" and row["product_interest"] == product and row.get("last_contact_date") and row["last_contact_date"] <= cutoff}
        _update(expected, "crm_data", "customer_id", ids, "status", "Lost")

    elif task_id in ("email/014", "email/017"):
        person = "nia" if task_id.endswith("/014") else "nadia"
        cutoff = (NOW - dt.timedelta(days=4)).date()
        ids = {email["email_id"] for email in _records(pre, "emails") if email["inbox/outbox"] == "inbox" and email["sender/recipient"].startswith(person + ".") and cutoff <= dt.datetime.fromisoformat(email["sent_datetime"]).date() <= NOW.date()}
        _delete(expected, "emails", "email_id", ids)
    elif task_id == "email/028":
        _add_email(expected, "dmitri", "Update on Product Launch Analysis", "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam")
    elif task_id == "email/037":
        original = _latest_email(pre, "Update on IT Systems Update Briefing", "raj")
        _add_reply(expected, original, "Thanks for the update - I will get back to you tomorrow.")
    elif task_id == "email/049":
        originals = [email for email in _records(pre, "emails") if email["inbox/outbox"] == "inbox" and email["sender/recipient"].startswith("nia.") and "update on introductory call" in email["subject"].casefold() and "2023-11-20" <= email["sent_datetime"][:10] <= "2023-11-26"]
        for original in originals:
            _add_forward(expected, original, "carlos")
    elif task_id in ("email/054", "email/056", "email/068", "email/069", "email/072"):
        if task_id.endswith("/054"):
            original = _latest_email(pre, "Task Update on Add animation to form submission button")
            recipients = ["raj"]
        elif task_id.endswith("/056"):
            original = _latest_email(pre, "Task Update on Design logo for blog")
            recipients = ["yuki"]
        elif task_id.endswith("/068"):
            original = _latest_email(pre, sender="akira")
            recipients = ["anaya"]
        elif task_id.endswith("/069"):
            original = _latest_email(pre, sender="olga")
            recipients = ["raj"]
        else:
            original = _latest_email(pre, "Update on IT Systems Update Briefing")
            recipients = ["dmitri", "yuki"]
        for recipient in recipients:
            _add_forward(expected, original, recipient)
    elif task_id in ("email/082", "email/086"):
        sender = "chenwei" if task_id.endswith("/082") else "amir"
        _add_reply(expected, _latest_email(pre, sender=sender), "Got it, thank you!")

    elif task_id == "multi_domain/020":
        originals = [email for email in _records(pre, "emails") if email["inbox/outbox"] == "inbox" and email["sent_datetime"].startswith("2023-10-19") and "update on supply chain enhancement workshop" in email["subject"].casefold()]
        original = max(originals, key=lambda email: (email["sent_datetime"], email["email_id"]))
        _add_event(expected, "Update on Supply Chain Enhancement Workshop", original["sender/recipient"], "2023-12-11 12:00:00", "90")
    elif task_id == "multi_domain/044":
        cutoff = NOW - dt.timedelta(days=2)
        recent = any(email["inbox/outbox"] == "inbox" and email["sender/recipient"].startswith("yuki.") and cutoff <= dt.datetime.fromisoformat(email["sent_datetime"]) <= NOW for email in _records(pre, "emails"))
        if not recent:
            _add_event(expected, "Catch up with yuki", "yuki", "2023-12-01 15:30:00", "30")
    elif task_id in ("multi_domain/051", "multi_domain/056"):
        person = "fatima" if task_id.endswith("/051") else "yuki"
        if not _recent_meeting(pre, person, 10):
            _add_email(expected, person, "Catch up soon?", "We haven't caught up in a while - can you send some availability over next week?")
    elif task_id == "multi_domain/071":
        if _overdue(pre, "kofi"):
            _add_email(expected, "kofi", "Overdue tasks", "You have a few overdue tasks - can you update me on them?")
        else:
            _add_email(expected, "kofi", "Good work this sprint", "Nice work keeping on top of your tasks this sprint!")
    elif task_id in ("multi_domain/084", "multi_domain/089"):
        person = "olga" if task_id.endswith("/084") else "carlos"
        if _overdue(pre, person):
            _add_event(expected, "Catch up on overdue tasks", person, _first_free(pre, "2023-12-01"), "30")
    elif task_id == "multi_domain/096":
        if _analytics_condition(pre, "average", "2023-10-17", "lt", 41):
            _add_email(expected, "jinsoo.kim@atlas.com", "Update on average session duration", "I noticed average session duration was less than 41 - can you update me?")
    elif task_id == "multi_domain/109":
        if _analytics_condition(pre, "engaged", "2023-09-10", "lt", 1):
            _add_event(expected, "Discuss engaged users", "nadia", _first_free(pre, "2023-12-01"), "30")
    elif task_id in ("multi_domain/120", "multi_domain/121"):
        start, threshold = ("2023-11-27", 19) if task_id.endswith("/120") else ("2023-10-03", 41)
        if _analytics_condition(pre, "average", start, "gt", threshold):
            counts = {person: sum(task["assigned_to_email"] == email and task["board"] == "Front end" and task["list_name"] == "Completed" for task in tasks) for person, email in EMAILS.items()}
            person = max(EMAILS, key=lambda name: (counts[name], -list(EMAILS).index(name)))
            _add_task(expected, "Improve average session duration", person)
    elif task_id == "multi_domain/201":
        if _analytics_condition(pre, "visits", "2023-09-18", "gt", 3):
            _add_task(expected, "Improve total visits", "kofi")
            _add_event(expected, "Discuss total visits", "kofi", _first_free(pre, "2023-12-01"), "30")
        else:
            _add_email(expected, "kofi", "New leads for you", "total visits looks good, so there are new leads for you")
            ids = {row["customer_id"] for row in customers if row["assigned_to_email"] == EMAILS["sofia"] and row["status"] == "Lead"}
            _update(expected, "crm_data", "customer_id", ids, "assigned_to_email", EMAILS["kofi"])

    elif task_id in ("project_management/012", "project_management/019"):
        name, person, due = ("Create wireframe for dashboard", "jinsoo", "2023-12-04") if task_id.endswith("/012") else ("Fix bug in user authentication module", "yuki", "2023-12-06")
        _add(expected, "project_tasks", "task_id", {"task_name": name, "assigned_to_email": EMAILS[person], "list_name": "Backlog", "due_date": due, "board": "Front end"})
    elif task_id in ("project_management/033", "project_management/034", "project_management/035"):
        person = "luis" if task_id.endswith("/034") else "fatima"
        ids = {task["task_id"] for task in tasks if task["assigned_to_email"] == EMAILS[person] and task["list_name"] == "In Review"}
        _update(expected, "project_tasks", "task_id", ids, "list_name", "Completed")
    elif task_id in ("project_management/045", "project_management/048"):
        source, destination = ("santiago", "leila") if task_id.endswith("/045") else ("chenwei", "yuki")
        ids = {task["task_id"] for task in tasks if task["assigned_to_email"] == EMAILS[source] and task["list_name"] == "In Progress"}
        _update(expected, "project_tasks", "task_id", ids, "assigned_to_email", EMAILS[destination])
    elif task_id in ("project_management/054", "project_management/058"):
        person = "jinsoo" if task_id.endswith("/054") else "santiago"
        ids = {task["task_id"] for task in tasks if task["assigned_to_email"] == EMAILS[person] and task["list_name"] == "In Progress"}
        _update(expected, "project_tasks", "task_id", ids, "list_name", "Backlog")
    elif task_id in ("project_management/072", "project_management/073", "project_management/078"):
        source, destination = {"project_management/072": ("nia", "olga"), "project_management/073": ("anaya", "nia"), "project_management/078": ("fatima", "kofi")}[task_id]
        candidates = [task for task in tasks if task["assigned_to_email"] == EMAILS[source] and task["list_name"] != "Completed"]
        target = min(candidates, key=lambda task: (task["due_date"], task["task_id"]))
        _update(expected, "project_tasks", "task_id", {target["task_id"]}, "assigned_to_email", EMAILS[destination])
    else:
        raise ValueError(f"unknown task {task_id!r}")
    return expected


def _canonical(state: dict, message_prefix: str | None = None) -> dict:
    canonical = copy.deepcopy(state)
    for table, id_field in (("calendar_events", "event_id"), ("crm_data", "customer_id"), ("emails", "email_id"), ("project_tasks", "task_id")):
        additions = []
        for record in canonical[table]["new"]:
            item = copy.deepcopy(record)
            item.pop(id_field, None)
            if table == "emails":
                item.pop("sent_datetime", None)
                subject = item.get("subject")
                if message_prefix and isinstance(subject, str) and subject.casefold().startswith(message_prefix):
                    item["subject"] = subject[len(message_prefix):].lstrip()
            additions.append(json.dumps(item, sort_keys=True, ensure_ascii=False))
        canonical[table]["new"] = sorted(additions)
    return canonical


def _valid_additions(state: dict) -> bool:
    for table, id_field in (("calendar_events", "event_id"), ("crm_data", "customer_id"), ("emails", "email_id"), ("project_tasks", "task_id")):
        group = state[table]
        if not isinstance(group["new"], list):
            return False
        seen = set(group["seed"])
        for record in group["new"]:
            if not isinstance(record, dict) or not isinstance(record.get(id_field), str) or len(record[id_field]) != 8 or not record[id_field].isdigit() or record[id_field] in seen:
                return False
            if table == "emails":
                try:
                    dt.datetime.strptime(record["sent_datetime"], "%Y-%m-%d %H:%M:%S")
                except (KeyError, TypeError, ValueError):
                    return False
            seen.add(record[id_field])
    return True


def _alternatives(task_id: str, pre: dict) -> list[dict]:
    if task_id not in ("email/069", "email/086"):
        return []
    alternative = copy.deepcopy(pre)
    if task_id == "email/069":
        original = _latest_email(pre, sender="olga", include_future=True)
        _add_forward(alternative, original, "raj")
    else:
        original = _latest_email(pre, sender="amir", include_future=True)
        _add_reply(alternative, original, "Got it, thank you!")
    return [alternative]


def verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL":
    try:
        if not _valid_additions(post):
            return "FAIL"
        if task_id in {"email/049", "email/054", "email/056", "email/068", "email/069", "email/072"}:
            prefix = "fwd:"
        elif task_id in {"email/037", "email/082", "email/086"}:
            prefix = "re:"
        else:
            prefix = None
        actual = _canonical(post, prefix)
        candidates = [_expected_state(task_id, pre), *_alternatives(task_id, pre)]
        return "PASS" if any(_canonical(expected, prefix) == actual for expected in candidates) else "FAIL"
    except Exception:
        return "FAIL"
