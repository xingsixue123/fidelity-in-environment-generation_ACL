import copy
import datetime as dt
import json
import re


NOW = dt.datetime(2023, 11, 30, 0, 0, 0)
TODAY = NOW.date()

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
    "sofia": "sofia.santos@atlas.com",
    "yuki": "yuki.tanaka@atlas.com",
}

TABLE_IDS = {
    "emails": ("email_id", "email"),
    "calendar_events": ("event_id", "event"),
    "crm_data": ("customer_id", "customer"),
    "project_tasks": ("task_id", "task"),
}

WRITE_TOOLS = {
    "calendar.create_event",
    "calendar.delete_event",
    "calendar.update_event",
    "customer_relationship_manager.add_customer",
    "customer_relationship_manager.delete_customer",
    "customer_relationship_manager.update_customer",
    "email.delete_email",
    "email.forward_email",
    "email.reply_email",
    "email.send_email",
    "project_management.create_task",
    "project_management.delete_task",
    "project_management.update_task",
    "analytics.create_plot",
}

TABLE_BY_ACTION = {
    "calendar": "calendar_events",
    "customer_relationship_manager": "crm_data",
    "email": "emails",
    "project_management": "project_tasks",
}


def _norm_text(value):
    if not isinstance(value, str):
        return ""
    return " ".join(value.strip().split())


def _email(value):
    return value.strip().lower() if isinstance(value, str) else ""


def _parse_datetime(value):
    if isinstance(value, dt.datetime):
        return value
    if isinstance(value, dict):
        value = value.get("value")
    if not isinstance(value, str):
        return None
    try:
        return dt.datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return None


def _parse_date(value):
    if isinstance(value, dt.datetime):
        return value.date()
    if isinstance(value, dt.date):
        return value
    if isinstance(value, dict):
        value = value.get("value")
    if not isinstance(value, str):
        return None
    try:
        return dt.date.fromisoformat(value.strip())
    except ValueError:
        return None


def _parse_duration(value):
    try:
        return int(float(str(value).strip()))
    except (TypeError, ValueError):
        return None


def _table_records(state, table):
    wrapper = state.get(table) if isinstance(state, dict) else None
    if not isinstance(wrapper, dict):
        raise ValueError("missing table")
    seed = wrapper.get("seed", {})
    new = wrapper.get("new", [])
    if not isinstance(seed, dict) or not isinstance(new, list):
        raise ValueError("malformed table")
    records = []
    for value in seed.values():
        records.append(value)
    records.extend(new)
    return records


def _split_records(records, id_field):
    by_id = {}
    without_id = []
    for record in records:
        if not isinstance(record, dict):
            raise ValueError("malformed record")
        record_id = record.get(id_field)
        if record_id is None:
            without_id.append(record)
        else:
            if record_id in by_id:
                raise ValueError("duplicate record id")
            by_id[record_id] = record
    return by_id, without_id


def _subject_matches(actual, expected, allow_prefix=False):
    actual_norm = _norm_text(actual)
    expected_norm = _norm_text(expected)
    if actual_norm == expected_norm:
        return True
    if allow_prefix:
        return bool(re.fullmatch(r"(?:FW|Fwd)\s*:\s*" + re.escape(expected_norm), actual_norm))
    return False


def _body_matches(actual, expected, original=None, forwarded=False, forward_trace_id=None):
    actual_norm = _norm_text(actual)
    expected_norm = _norm_text(expected)
    if actual_norm == expected_norm:
        return True
    if forwarded and original is not None:
        original_norm = _norm_text(original)
        if original_norm not in actual_norm:
            return False
        if forward_trace_id is not None:
            return False
        lowered = actual_norm.lower()
        return "forwarded message" in lowered or "fyi, forwarding" in lowered
    return False


def _match_addition(predicate, record, forward_trace_ids):
    if not isinstance(record, dict):
        return False
    kind = predicate.get("kind")
    if kind == "event":
        if _norm_text(record.get("event_name")) != _norm_text(predicate["event_name"]):
            return False
        if _email(record.get("participant_email")) != _email(predicate["participant_email"]):
            return False
        start = _parse_datetime(record.get("event_start"))
        if not isinstance(start, dt.datetime) and not (isinstance(record.get("event_start"), str) and re.fullmatch(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}", record.get("event_start").strip())):
            return False
        if start is None or start != predicate["event_start"]:
            return False
        return _parse_duration(record.get("duration")) == predicate["duration"]
    if kind == "task":
        if _norm_text(record.get("task_name")) != _norm_text(predicate["task_name"]):
            return False
        if _email(record.get("assigned_to_email")) != _email(predicate["assigned_to_email"]):
            return False
        if record.get("list_name") != predicate["list_name"] or record.get("board") != predicate["board"]:
            return False
        return _norm_text(record.get("due_date")) == _norm_text(predicate["due_date"])
    if kind == "email":
        if _email(record.get("sender/recipient")) != _email(predicate["recipient"]):
            return False
        if record.get("inbox/outbox", "outbox") != "outbox":
            return False
        if not _subject_matches(
            record.get("subject"),
            predicate["subject"],
            allow_prefix=predicate.get("forward", False) or predicate.get("reply", False),
        ):
            return False
        return _body_matches(
            record.get("body"),
            predicate["body"],
            original=predicate.get("original"),
            forwarded=predicate.get("forward", False),
            forward_trace_id=predicate.get("source_id") if predicate.get("source_id") in forward_trace_ids else None,
        )
    return False


def _events_on(pre, date_text):
    result = []
    for record in _table_records(pre, "calendar_events"):
        start = _parse_datetime(record.get("event_start"))
        if start is not None and start.date().isoformat() == date_text:
            result.append(record)
    return sorted(result, key=lambda record: (_parse_datetime(record.get("event_start")), record.get("event_id", "")))


def _first_free_slot(pre, date, duration_minutes):
    busy = []
    for record in _events_on(pre, date.isoformat()):
        start = _parse_datetime(record.get("event_start"))
        duration = _parse_duration(record.get("duration"))
        if start is None or duration is None:
            continue
        end = start + dt.timedelta(minutes=duration)
        busy.append((max(start, dt.datetime.combine(date, dt.time(9, 0))), min(end, dt.datetime.combine(date, dt.time(18, 0)))))
    busy.sort()
    cursor = dt.datetime.combine(date, dt.time(9, 0))
    close = dt.datetime.combine(date, dt.time(18, 0))
    duration = dt.timedelta(minutes=duration_minutes)
    for start, end in busy:
        if start > cursor and cursor + duration <= start:
            return cursor
        cursor = max(cursor, end)
    if cursor + duration <= close:
        return cursor
    return None


def _met_with(pre, email, days):
    minimum = TODAY - dt.timedelta(days=days)
    for record in _table_records(pre, "calendar_events"):
        if _email(record.get("participant_email")) != email:
            continue
        start = _parse_datetime(record.get("event_start"))
        if start is not None and minimum <= start.date() < TODAY:
            return True
    return False


def _latest_emails(emails, sender=None, subject=None):
    matches = []
    for record in emails:
        if record.get("inbox/outbox") != "inbox":
            continue
        if sender is not None and _email(record.get("sender/recipient")) != sender:
            continue
        if subject is not None and _norm_text(record.get("subject")) != _norm_text(subject):
            continue
        matches.append(record)
    if not matches:
        return []
    maximum = max(_parse_datetime(record.get("sent_datetime")) or dt.datetime.min for record in matches)
    return [record for record in matches if (_parse_datetime(record.get("sent_datetime")) or dt.datetime.min) == maximum]


def _overdue_tasks(pre, email):
    return [
        record
        for record in _table_records(pre, "project_tasks")
        if _email(record.get("assigned_to_email")) == email
        and record.get("list_name") != "Completed"
        and (_parse_date(record.get("due_date")) or TODAY) < TODAY
    ]


def _most_completed_front_end_person(pre):
    counts = {}
    for record in _table_records(pre, "project_tasks"):
        if record.get("board") == "Front end" and record.get("list_name") == "Completed":
            email = _email(record.get("assigned_to_email"))
            counts[email] = counts.get(email, 0) + 1
    if not counts:
        return None
    return max(counts, key=lambda email: (counts[email], email))


def _most_urgent_task(pre, email):
    matches = [record for record in _table_records(pre, "project_tasks") if _email(record.get("assigned_to_email")) == email]
    if not matches:
        return None
    today_matches = [record for record in matches if _parse_date(record.get("due_date")) == TODAY]
    if today_matches:
        return max(today_matches, key=lambda record: str(record.get("task_id", "")))
    minimum_date = min(_parse_date(record.get("due_date")) or TODAY for record in matches)
    same_date = [record for record in matches if (_parse_date(record.get("due_date")) or TODAY) == minimum_date]
    return max(same_date, key=lambda record: str(record.get("task_id", "")))


def _plan(task_id, pre, trace):
    emails = _table_records(pre, "emails")
    updates = {"calendar_events": {}, "crm_data": {}, "project_tasks": {}}
    deletes = {"emails": set(), "calendar_events": set(), "crm_data": set(), "project_tasks": set()}
    additions = {"emails": [], "calendar_events": [], "crm_data": [], "project_tasks": []}

    def update(table, record_id, field, value):
        updates[table][record_id] = (field, value)

    if task_id == "calendar/001":
        events = _events_on(pre, "2023-12-13")
        if events:
            deletes["calendar_events"].add(events[0].get("event_id"))
    elif task_id == "calendar/016":
        events = _events_on(pre, "2023-12-08")
        if events:
            update("calendar_events", events[-1].get("event_id"), "event_name", "feedback discussion")
    elif task_id == "calendar/021":
        events = [
            record
            for record in _events_on(pre, "2023-12-04")
            if _email(record.get("participant_email")) == EMAILS["yuki"]
            or "yuki" in _norm_text(record.get("event_name")).lower()
        ]
        if events:
            start = _parse_datetime(events[0].get("event_start"))
            if start is not None:
                update("calendar_events", events[0].get("event_id"), "event_start", (start + dt.timedelta(minutes=90)).strftime("%Y-%m-%d %H:%M:%S"))
    elif task_id in {"calendar/030", "calendar/038", "calendar/039"}:
        subjects = {
            "calendar/030": "Year-End Performance Assessment",
            "calendar/038": "Quarterly Sales Review",
            "calendar/039": "team evaluation",
        }
        matches = [
            record
            for record in _table_records(pre, "calendar_events")
            if (_parse_datetime(record.get("event_start")) or dt.datetime.min) >= NOW
            and _norm_text(record.get("event_name")).lower() == subjects[task_id].lower()
        ]
        if matches:
            matches.sort(key=lambda record: (_parse_datetime(record.get("event_start")), record.get("event_id", "")))
            deletes["calendar_events"].add(matches[0].get("event_id"))
    elif task_id == "calendar/060":
        if not _met_with(pre, EMAILS["sofia"], 3):
            start = _first_free_slot(pre, TODAY + dt.timedelta(days=1), 30)
            if start is not None:
                additions["calendar_events"].append({"kind": "event", "event_name": "catch-up with sofia", "participant_email": EMAILS["sofia"], "event_start": start, "duration": 30})
    elif task_id == "calendar/064":
        if not _met_with(pre, EMAILS["amir"], 4):
            start = _first_free_slot(pre, TODAY + dt.timedelta(days=1), 30)
            if start is not None:
                additions["calendar_events"].append({"kind": "event", "event_name": "catch-up", "participant_email": EMAILS["amir"], "event_start": start, "duration": 30})
    elif task_id == "calendar/069":
        if not _met_with(pre, EMAILS["carlos"], 7):
            start = _first_free_slot(pre, TODAY + dt.timedelta(days=1), 30)
            if start is not None:
                additions["calendar_events"].append({"kind": "event", "event_name": "catch-up", "participant_email": EMAILS["carlos"], "event_start": start, "duration": 30})
    elif task_id == "calendar/071":
        for record in _events_on(pre, "2023-12-01"):
            start = _parse_datetime(record.get("event_start"))
            if start is not None and start.time() < dt.time(12, 0):
                deletes["calendar_events"].add(record.get("event_id"))
    elif task_id == "calendar/078":
        for record in _events_on(pre, "2023-12-05"):
            start = _parse_datetime(record.get("event_start"))
            if start is not None and start.time() > dt.time(15, 0):
                deletes["calendar_events"].add(record.get("event_id"))
    elif task_id == "calendar/093":
        for record in _table_records(pre, "calendar_events"):
            start = _parse_datetime(record.get("event_start"))
            if start is not None and start >= NOW and _norm_text(record.get("event_name")).lower() == "health & wellness expo":
                deletes["calendar_events"].add(record.get("event_id"))
    elif task_id == "customer_relationship_manager/004":
        for record in _table_records(pre, "crm_data"):
            if _norm_text(record.get("customer_name")).lower() == "quinn harris":
                update("crm_data", record.get("customer_id"), "status", "Won")
    elif task_id == "customer_relationship_manager/008":
        for record in _table_records(pre, "crm_data"):
            if _norm_text(record.get("customer_name")).lower() == "jordan jones":
                update("crm_data", record.get("customer_id"), "status", "Won")
    elif task_id == "customer_relationship_manager/009":
        for record in _table_records(pre, "crm_data"):
            if _norm_text(record.get("customer_name")).lower() == "jamie davis":
                update("crm_data", record.get("customer_id"), "status", "Lead")
    elif task_id == "customer_relationship_manager/019":
        for record in _table_records(pre, "crm_data"):
            if _norm_text(record.get("customer_name")).lower() == "jaden white":
                deletes["crm_data"].add(record.get("customer_id"))
    elif task_id == "customer_relationship_manager/039":
        for record in _table_records(pre, "crm_data"):
            if _norm_text(record.get("customer_name")).lower() == "jamie martin":
                update("crm_data", record.get("customer_id"), "assigned_to_email", EMAILS["sofia"])
    elif task_id == "customer_relationship_manager/042":
        for record in _table_records(pre, "crm_data"):
            if _email(record.get("assigned_to_email")) == EMAILS["nadia"] and record.get("status") == "Lead" and record.get("product_interest") == "Training":
                update("crm_data", record.get("customer_id"), "assigned_to_email", EMAILS["lena"])
    elif task_id == "customer_relationship_manager/047":
        for record in _table_records(pre, "crm_data"):
            if _email(record.get("assigned_to_email")) == EMAILS["lena"] and record.get("status") == "Lead" and record.get("product_interest") == "Services":
                update("crm_data", record.get("customer_id"), "assigned_to_email", EMAILS["sofia"])
    elif task_id == "customer_relationship_manager/052":
        for record in _table_records(pre, "crm_data"):
            if _email(record.get("assigned_to_email")) == EMAILS["nadia"] and record.get("product_interest") == "Consulting" and record.get("status") in {"Qualified", "Proposal"}:
                update("crm_data", record.get("customer_id"), "assigned_to_email", EMAILS["raj"])
    elif task_id == "customer_relationship_manager/063":
        for record in _table_records(pre, "crm_data"):
            if _email(record.get("assigned_to_email")) == EMAILS["lena"] and record.get("status") == "Qualified" and record.get("product_interest") == "Hardware":
                deletes["crm_data"].add(record.get("customer_id"))
    elif task_id in {"customer_relationship_manager/071", "customer_relationship_manager/077"}:
        cutoff = TODAY - dt.timedelta(weeks=6)
        for record in _table_records(pre, "crm_data"):
            contact = _parse_date(record.get("last_contact_date"))
            if record.get("product_interest") == "Software" and record.get("status") == "Proposal" and contact is not None and contact <= cutoff:
                update("crm_data", record.get("customer_id"), "status", "Lost")
    elif task_id == "customer_relationship_manager/078":
        cutoff = TODAY - dt.timedelta(weeks=5)
        for record in _table_records(pre, "crm_data"):
            contact = _parse_date(record.get("last_contact_date"))
            if record.get("product_interest") == "Hardware" and record.get("status") == "Proposal" and contact is not None and contact <= cutoff:
                update("crm_data", record.get("customer_id"), "status", "Lost")
    elif task_id == "email/014":
        minimum = TODAY - dt.timedelta(days=4)
        for record in emails:
            sent = _parse_datetime(record.get("sent_datetime"))
            if _email(record.get("sender/recipient")) == EMAILS["nia"] and sent is not None and minimum <= sent.date() <= TODAY:
                deletes["emails"].add(record.get("email_id"))
    elif task_id == "email/017":
        minimum = TODAY - dt.timedelta(days=4)
        for record in emails:
            sent = _parse_datetime(record.get("sent_datetime"))
            if _email(record.get("sender/recipient")) == EMAILS["nadia"] and sent is not None and minimum <= sent.date() <= TODAY:
                deletes["emails"].add(record.get("email_id"))
    elif task_id == "email/028":
        additions["emails"].append({"kind": "email", "recipient": EMAILS["dmitri"], "subject": "Update on Product Launch Analysis", "body": "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam"})
    elif task_id == "email/037":
        latest = _latest_emails(emails, EMAILS["raj"], "Update on IT Systems Update Briefing")
        if latest:
            additions["emails"].append({"kind": "email", "reply": True, "recipient": EMAILS["raj"], "subject": latest[0].get("subject", ""), "body": "Thanks for the update - I will get back to you tomorrow.", "original": latest[0].get("body", ""), "source_id": latest[0].get("email_id")})
    elif task_id == "email/049":
        for record in emails:
            sent = _parse_datetime(record.get("sent_datetime"))
            if _email(record.get("sender/recipient")) == EMAILS["nia"] and sent is not None and dt.date(2023, 11, 20) <= sent.date() <= dt.date(2023, 11, 26) and _norm_text(record.get("subject")) == "Update on introductory call":
                additions["emails"].append({"kind": "email", "forward": True, "recipient": EMAILS["carlos"], "subject": record.get("subject", ""), "body": record.get("body", ""), "original": record.get("body", ""), "source_id": record.get("email_id")})
    elif task_id == "email/054":
        latest = _latest_emails(emails, subject="Task Update on Add animation to form submission button")
        if latest:
            additions["emails"].append({"kind": "email", "forward": True, "recipient": EMAILS["raj"], "subject": latest[0].get("subject", ""), "body": latest[0].get("body", ""), "original": latest[0].get("body", ""), "source_id": latest[0].get("email_id")})
    elif task_id == "email/056":
        latest = _latest_emails(emails, subject="Task Update on Design logo for blog")
        if latest:
            additions["emails"].append({"kind": "email", "forward": True, "recipient": EMAILS["yuki"], "subject": latest[0].get("subject", ""), "body": latest[0].get("body", ""), "original": latest[0].get("body", ""), "source_id": latest[0].get("email_id")})
    elif task_id == "email/068":
        latest = _latest_emails(emails, EMAILS["akira"])
        if latest:
            additions["emails"].append({"kind": "email", "forward": True, "recipient": EMAILS["anaya"], "subject": latest[0].get("subject", ""), "body": latest[0].get("body", ""), "original": latest[0].get("body", ""), "source_id": latest[0].get("email_id")})
    elif task_id == "email/069":
        latest = _latest_emails(emails, EMAILS["olga"])
        if latest:
            additions["emails"].append({"kind": "email", "forward": True, "recipient": EMAILS["raj"], "subject": latest[0].get("subject", ""), "body": latest[0].get("body", ""), "original": latest[0].get("body", ""), "source_id": latest[0].get("email_id")})
    elif task_id == "email/072":
        latest = _latest_emails(emails, subject="Update on IT Systems Update Briefing")
        for recipient in (EMAILS["dmitri"], EMAILS["yuki"]):
            additions["emails"].append({"kind": "email", "forward": True, "recipient": recipient, "subject": latest[0].get("subject", ""), "body": latest[0].get("body", ""), "original": latest[0].get("body", ""), "source_id": latest[0].get("email_id")})
    elif task_id == "email/082":
        latest = _latest_emails(emails, EMAILS["chenwei"])
        if latest:
            additions["emails"].append({"kind": "email", "reply": True, "recipient": EMAILS["chenwei"], "subject": latest[0].get("subject", ""), "body": "Got it, thank you!", "original": latest[0].get("body", ""), "source_id": latest[0].get("email_id")})
    elif task_id == "email/086":
        latest = _latest_emails(emails, EMAILS["amir"])
        if latest:
            additions["emails"].append({"kind": "email", "reply": True, "recipient": EMAILS["amir"], "subject": latest[0].get("subject", ""), "body": "Got it, thank you!", "original": latest[0].get("body", ""), "source_id": latest[0].get("email_id")})
    elif task_id == "multi_domain/020":
        october_email = [
            record
            for record in emails
            if record.get("inbox/outbox") == "inbox"
            and _parse_datetime(record.get("sent_datetime")) is not None
            and _parse_datetime(record.get("sent_datetime")).date() == dt.date(2023, 10, 19)
            and _norm_text(record.get("subject")) == "Update on Supply Chain Enhancement Workshop"
        ]
        if october_email:
            sender = _email(october_email[0].get("sender/recipient"))
            additions["calendar_events"].append({"kind": "event", "event_name": "Update on Supply Chain Enhancement Workshop", "participant_email": sender, "event_start": dt.datetime(2023, 12, 11, 12, 0), "duration": 90})
    elif task_id == "multi_domain/044":
        if not _met_with(pre, EMAILS["yuki"], 2):
            additions["calendar_events"].append({"kind": "event", "event_name": "Catch up with yuki", "participant_email": EMAILS["yuki"], "event_start": dt.datetime(2023, 12, 1, 15, 30), "duration": 30})
    elif task_id == "multi_domain/051":
        if not _met_with(pre, EMAILS["fatima"], 10):
            additions["emails"].append({"kind": "email", "recipient": EMAILS["fatima"], "subject": "Catch up soon?", "body": "We haven't caught up in a while - can you send some availability over next week?"})
    elif task_id == "multi_domain/056":
        pass
    elif task_id == "multi_domain/071":
        if _overdue_tasks(pre, EMAILS["kofi"]):
            additions["emails"].append({"kind": "email", "recipient": EMAILS["kofi"], "subject": "Overdue tasks", "body": "You have a few overdue tasks - can you update me on them?"})
        else:
            additions["emails"].append({"kind": "email", "recipient": EMAILS["kofi"], "subject": "Good work this sprint", "body": "Nice work keeping on top of your tasks this sprint!"})
    elif task_id == "multi_domain/084":
        if _overdue_tasks(pre, EMAILS["olga"]):
            start = _first_free_slot(pre, TODAY + dt.timedelta(days=1), 30)
            if start is not None:
                additions["calendar_events"].append({"kind": "event", "event_name": "Catch up on overdue tasks", "participant_email": EMAILS["olga"], "event_start": start, "duration": 30})
    elif task_id == "multi_domain/089":
        if _overdue_tasks(pre, EMAILS["carlos"]):
            start = _first_free_slot(pre, TODAY + dt.timedelta(days=1), 30)
            if start is not None:
                additions["calendar_events"].append({"kind": "event", "event_name": "Catch up on overdue tasks", "participant_email": EMAILS["carlos"], "event_start": start, "duration": 30})
    elif task_id == "multi_domain/096":
        additions["emails"].append({"kind": "email", "recipient": "jinsoo.kim@atlas.com", "subject": "Update on average session duration", "body": "I noticed average session duration was less than 41 - can you update me?"})
    elif task_id == "multi_domain/109":
        start = _first_free_slot(pre, TODAY + dt.timedelta(days=1), 30)
        if start is not None:
            additions["calendar_events"].append({"kind": "event", "event_name": "Discuss engaged users", "participant_email": EMAILS["nadia"], "event_start": start, "duration": 30})
    elif task_id in {"multi_domain/120", "multi_domain/121"}:
        assignee = _most_completed_front_end_person(pre)
        if assignee is not None:
            additions["project_tasks"].append({"kind": "task", "task_name": "Improve average session duration", "assigned_to_email": assignee, "list_name": "Backlog", "due_date": "2023-12-08", "board": "Front end"})
    elif task_id == "multi_domain/201":
        start = _first_free_slot(pre, TODAY + dt.timedelta(days=1), 30)
        if start is not None:
            additions["calendar_events"].append({"kind": "event", "event_name": "Discuss total visits", "participant_email": EMAILS["kofi"], "event_start": start, "duration": 30})
        additions["project_tasks"].append({"kind": "task", "task_name": "Improve total visits", "assigned_to_email": EMAILS["kofi"], "list_name": "Backlog", "due_date": "2023-12-08", "board": "Front end"})
    elif task_id == "project_management/012":
        additions["project_tasks"].append({"kind": "task", "task_name": "Create wireframe for dashboard", "assigned_to_email": EMAILS["jinsoo"], "list_name": "Backlog", "due_date": "2023-12-04", "board": "Front end"})
    elif task_id == "project_management/019":
        additions["project_tasks"].append({"kind": "task", "task_name": "Fix bug in user authentication module", "assigned_to_email": EMAILS["yuki"], "list_name": "Backlog", "due_date": "2023-12-06", "board": "Front end"})
    elif task_id in {"project_management/033", "project_management/035"}:
        for record in _table_records(pre, "project_tasks"):
            if _email(record.get("assigned_to_email")) == EMAILS["fatima"] and record.get("list_name") == "In Review":
                update("project_tasks", record.get("task_id"), "list_name", "Completed")
    elif task_id == "project_management/034":
        for record in _table_records(pre, "project_tasks"):
            if _email(record.get("assigned_to_email")) == EMAILS["luis"] and record.get("list_name") == "In Review":
                update("project_tasks", record.get("task_id"), "list_name", "Completed")
    elif task_id == "project_management/045":
        for record in _table_records(pre, "project_tasks"):
            if _email(record.get("assigned_to_email")) == "santiago.martinez@atlas.com" and record.get("list_name") == "In Progress":
                update("project_tasks", record.get("task_id"), "assigned_to_email", EMAILS["leila"])
    elif task_id == "project_management/048":
        for record in _table_records(pre, "project_tasks"):
            if _email(record.get("assigned_to_email")) == EMAILS["chenwei"] and record.get("list_name") == "In Progress":
                update("project_tasks", record.get("task_id"), "assigned_to_email", EMAILS["yuki"])
    elif task_id == "project_management/054":
        for record in _table_records(pre, "project_tasks"):
            if _email(record.get("assigned_to_email")) == EMAILS["jinsoo"] and record.get("list_name") == "In Progress":
                update("project_tasks", record.get("task_id"), "list_name", "Backlog")
    elif task_id == "project_management/058":
        for record in _table_records(pre, "project_tasks"):
            if _email(record.get("assigned_to_email")) == "santiago.martinez@atlas.com" and record.get("list_name") == "In Progress":
                update("project_tasks", record.get("task_id"), "list_name", "Backlog")
    elif task_id == "project_management/072":
        record = _most_urgent_task(pre, EMAILS["nia"])
        if record is not None:
            update("project_tasks", record.get("task_id"), "assigned_to_email", EMAILS["olga"])
    elif task_id == "project_management/073":
        record = _most_urgent_task(pre, EMAILS["anaya"])
        if record is not None:
            update("project_tasks", record.get("task_id"), "assigned_to_email", EMAILS["nia"])
    elif task_id == "project_management/078":
        record = _most_urgent_task(pre, EMAILS["fatima"])
        if record is not None:
            update("project_tasks", record.get("task_id"), "assigned_to_email", EMAILS["kofi"])
    else:
        raise ValueError("unknown task")

    return updates, deletes, additions


def _canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=repr)


def _table_state_ok(pre, post, table, updates, deletes, additions, forward_trace_ids):
    pre_wrapper = pre.get(table)
    post_wrapper = post.get(table)
    if not isinstance(pre_wrapper, dict) or not isinstance(post_wrapper, dict):
        return False
    if pre_wrapper.get("columns") != post_wrapper.get("columns"):
        return False
    id_field, _ = TABLE_IDS[table]
    try:
        pre_by_id, pre_without_id = _split_records(_table_records(pre, table), id_field)
        post_by_id, post_without_id = _split_records(_table_records(post, table), id_field)
    except (TypeError, ValueError):
        return False

    for record_id, original in pre_by_id.items():
        expected = copy.deepcopy(original)
        if record_id in updates.get(table, {}):
            field, value = updates[table][record_id]
            expected[field] = value
        if record_id in deletes.get(table, set()):
            if record_id in post_by_id:
                return False
            continue
        if record_id not in post_by_id or post_by_id[record_id] != expected:
            return False

    remaining_additions = list(post_without_id)
    for record_id, record in post_by_id.items():
        if record_id not in pre_by_id:
            remaining_additions.append(record)

    pre_without_id_counts = {}
    for record in pre_without_id:
        key = _canonical(record)
        pre_without_id_counts[key] = pre_without_id_counts.get(key, 0) + 1
    filtered = []
    for record in remaining_additions:
        key = _canonical(record)
        if pre_without_id_counts.get(key, 0):
            pre_without_id_counts[key] -= 1
        else:
            filtered.append(record)

    for predicate in additions.get(table, []):
        matched = False
        for index, record in enumerate(filtered):
            if _match_addition(predicate, record, forward_trace_ids):
                filtered.pop(index)
                matched = True
                break
        if not matched:
            return False
    return not filtered


def _trace_ok(pre, trace, updates, deletes, additions):
    pre_by_table = {}
    for table, (id_field, _) in TABLE_IDS.items():
        try:
            pre_by_table[table], _ = _split_records(_table_records(pre, table), id_field)
        except (TypeError, ValueError):
            return False

    allowed_update_fields = {}
    for table, table_updates in updates.items():
        for record_id, (field, _) in table_updates.items():
            allowed_update_fields[(table, record_id, field)] = True
    forward_trace_ids = {
        call.get("args", {}).get("email_id")
        for call in trace or []
        if isinstance(call, dict) and call.get("ok") is True and call.get("tool") == "email.forward_email" and isinstance(call.get("args"), dict)
    }

    for call in trace or []:
        if not isinstance(call, dict) or call.get("ok") is not True:
            continue
        tool = call.get("tool")
        args = call.get("args")
        if not isinstance(tool, str) or tool not in WRITE_TOOLS or not isinstance(args, dict):
            continue
        domain, action = tool.split(".", 1)
        table = TABLE_BY_ACTION.get(domain)
        if action.startswith("update_"):
            record_id = args.get("task_id") or args.get("event_id") or args.get("customer_id")
            field = args.get("field")
            new_value = args.get("new_value")
            original = pre_by_table.get(table, {}).get(record_id, {})
            if original.get(field) == new_value:
                continue
            if (table, record_id, field) not in allowed_update_fields:
                return False
        elif action.startswith("delete_"):
            id_arg = "email_id" if table == "emails" else "event_id" if table == "calendar_events" else "customer_id" if table == "crm_data" else "task_id"
            if args.get(id_arg) not in deletes.get(table, set()):
                return False
        elif tool == "calendar.create_event":
            start = _parse_datetime(args.get("event_start"))
            candidate = {"kind": "event", "event_name": args.get("event_name"), "participant_email": args.get("participant_email"), "event_start": start, "duration": _parse_duration(args.get("duration"))}
            if not any(_match_addition(predicate, candidate, forward_trace_ids) for predicate in additions["calendar_events"]):
                return False
        elif tool == "project_management.create_task":
            candidate = {"kind": "task", "task_name": args.get("task_name"), "assigned_to_email": args.get("assigned_to_email"), "list_name": args.get("list_name"), "due_date": args.get("due_date"), "board": args.get("board")}
            if not any(_match_addition(predicate, candidate, forward_trace_ids) for predicate in additions["project_tasks"]):
                return False
        elif tool == "email.send_email":
            candidate = {"kind": "email", "sender/recipient": args.get("recipient"), "inbox/outbox": "outbox", "subject": args.get("subject"), "body": args.get("body")}
            matched = False
            for predicate in additions["emails"]:
                trial = dict(predicate)
                trial_record = dict(candidate)
                if _match_addition(trial, trial_record, forward_trace_ids):
                    matched = True
                    break
            if not matched:
                return False
        elif tool == "email.forward_email":
            if not any(predicate.get("kind") == "email" and predicate.get("source_id") == args.get("email_id") and _email(predicate["recipient"]) == _email(args.get("recipient")) for predicate in additions["emails"]):
                return False
        elif tool == "email.reply_email":
            if not any(predicate.get("kind") == "email" and predicate.get("reply") and predicate.get("source_id") == args.get("email_id") and _norm_text(args.get("body")) == _norm_text(predicate["body"]) for predicate in additions["emails"]):
                return False
        elif tool == "customer_relationship_manager.add_customer":
            return False
        elif tool == "analytics.create_plot":
            return False
        else:
            return False
    return True


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    try:
        if not isinstance(pre, dict) or not isinstance(post, dict) or not isinstance(trace, list):
            return "FAIL"
        updates, deletes, additions = _plan(str(task_id), pre, trace)
        for table in ("analytics_data", "directory_emails", "plots_data"):
            if pre.get(table) != post.get(table):
                return "FAIL"
        forward_trace_ids = {
            call.get("args", {}).get("email_id")
            for call in trace
            if isinstance(call, dict) and call.get("ok") is True and call.get("tool") == "email.forward_email" and isinstance(call.get("args"), dict)
        }
        for table in TABLE_IDS:
            if not _table_state_ok(pre, post, table, updates, deletes, additions, forward_trace_ids):
                return "FAIL"
        if not _trace_ok(pre, trace, updates, deletes, additions):
            return "FAIL"
        return "PASS"
    except Exception:
        return "FAIL"
