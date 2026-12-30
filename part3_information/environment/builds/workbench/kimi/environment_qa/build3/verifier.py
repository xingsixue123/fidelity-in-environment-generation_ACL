import copy
import datetime as dt
import difflib
import json
import re


NOW = dt.datetime(2023, 11, 30)
TIMESTAMP = {"$type": "Timestamp", "value": "2023-11-30 00:00:00"}
TABLES = {
    "calendar_events": "event_id",
    "crm_data": "customer_id",
    "emails": "email_id",
    "project_tasks": "task_id",
}
DELETE_TOOLS = {
    "calendar.delete_event": ("calendar_events", "event_id"),
    "email.delete_email": ("emails", "email_id"),
    "customer_relationship_manager.delete_customer": ("crm_data", "customer_id"),
    "project_management.delete_task": ("project_tasks", "task_id"),
}
SEND_TOOLS = {"email.send_email", "email.reply_email", "email.forward_email"}


def _rows(pre, table):
    return list(pre[table]["seed"].values())


def _person(rows, first_name, field="assigned_to_email"):
    return [row for row in rows if first_name.lower() in row[field].lower()]


def _delete(expected, table, ids):
    for row_id in ids:
        expected[table]["seed"].pop(row_id, None)


def _update(expected, table, row_id, field, value):
    expected[table]["seed"][row_id][field] = value


def _add(expected, table, row):
    expected[table]["new"].append(copy.deepcopy(row))
    expected[table]["new"].sort(key=lambda item: json.dumps(item, sort_keys=True, ensure_ascii=False))


def _event(expected, name, participant, start="2023-12-01 13:00:00", duration="30"):
    _add(expected, "calendar_events", {
        "event_name": name,
        "participant_email": participant,
        "event_start": start,
        "duration": duration,
    })


def _task(expected, name, assignee, due="2023-12-08"):
    _add(expected, "project_tasks", {
        "task_name": name,
        "assigned_to_email": assignee,
        "list_name": "Backlog",
        "due_date": due,
        "board": "Front end",
    })


def _send(specs, recipient, subject, body):
    specs.append({"kind": "send", "recipient": recipient, "subject": subject, "body": body})


def _reply(specs, source, body):
    specs.append({
        "kind": "reply", "recipient": source["sender/recipient"],
        "subject": source["subject"], "body": body,
    })


def _forward(specs, source, recipient):
    specs.append({
        "kind": "forward", "recipient": recipient,
        "subject": source["subject"], "body": source["body"],
    })


def _latest(rows):
    return max(rows, key=lambda row: row["sent_datetime"]) if rows else None


def _expect(task_id, pre):
    expected = copy.deepcopy(pre)
    specs = []
    options = {"loose_names": [], "alternative_due_dates": False}
    events = _rows(pre, "calendar_events")
    customers = _rows(pre, "crm_data")
    emails = _rows(pre, "emails")
    tasks = _rows(pre, "project_tasks")

    if task_id == "calendar/001":
        chosen = min((row for row in events if row["event_start"].startswith("2023-12-13")), key=lambda row: row["event_start"])
        _delete(expected, "calendar_events", [chosen["event_id"]])
    elif task_id == "calendar/016":
        chosen = max((row for row in events if row["event_start"].startswith("2023-12-08")), key=lambda row: row["event_start"])
        _update(expected, "calendar_events", chosen["event_id"], "event_name", "feedback discussion")
        options["loose_names"].append(("seed", "calendar_events", chosen["event_id"], "event_name"))
    elif task_id == "calendar/021":
        chosen = min((row for row in events if "yuki" in row["participant_email"] and row["event_start"].startswith("2023-12-04")), key=lambda row: row["event_start"])
        start = dt.datetime.fromisoformat(chosen["event_start"]) + dt.timedelta(minutes=90)
        _update(expected, "calendar_events", chosen["event_id"], "event_start", start.strftime("%Y-%m-%d %H:%M:%S"))
    elif task_id in ("calendar/030", "calendar/038", "calendar/039"):
        phrase = {
            "calendar/030": "year-end performance assessment",
            "calendar/038": "quarterly sales review",
            "calendar/039": "team evaluation",
        }[task_id]
        chosen = min((row for row in events if phrase in row["event_name"].lower() and row["event_start"] > "2023-11-30 00:00:00"), key=lambda row: row["event_start"])
        _delete(expected, "calendar_events", [chosen["event_id"]])
    elif task_id in ("calendar/060", "calendar/064", "calendar/069"):
        person, days = {"calendar/060": ("sofia", 3), "calendar/064": ("amir", 4), "calendar/069": ("carlos", 7)}[task_id]
        cutoff = NOW - dt.timedelta(days=days)
        met = any(person in row["participant_email"] and cutoff < dt.datetime.fromisoformat(row["event_start"]) < NOW for row in events)
        if not met:
            _event(expected, "catch-up", {"sofia": "sofia.santos@atlas.com", "amir": "amir.ali@atlas.com", "carlos": "carlos.rodriguez@atlas.com"}[person])
    elif task_id == "calendar/071":
        ids = [row["event_id"] for row in events if row["event_start"].startswith("2023-12-01") and dt.datetime.fromisoformat(row["event_start"]).time() < dt.time(12)]
        _delete(expected, "calendar_events", ids)
    elif task_id == "calendar/078":
        ids = [row["event_id"] for row in events if row["event_start"].startswith("2023-12-05") and dt.datetime.fromisoformat(row["event_start"]).time() > dt.time(15)]
        _delete(expected, "calendar_events", ids)
    elif task_id == "calendar/093":
        ids = [row["event_id"] for row in events if "health & wellness expo" in row["event_name"].lower() and row["event_start"] > "2023-11-30 00:00:00"]
        _delete(expected, "calendar_events", ids)

    elif task_id in ("customer_relationship_manager/004", "customer_relationship_manager/008", "customer_relationship_manager/009"):
        name, status = {
            "customer_relationship_manager/004": ("Quinn Harris", "Won"),
            "customer_relationship_manager/008": ("Jordan Jones", "Won"),
            "customer_relationship_manager/009": ("Jamie Davis", "Lead"),
        }[task_id]
        chosen = next(row for row in customers if row["customer_name"] == name)
        _update(expected, "crm_data", chosen["customer_id"], "status", status)
    elif task_id == "customer_relationship_manager/019":
        chosen = next(row for row in customers if row["customer_name"] == "Jaden White")
        _delete(expected, "crm_data", [chosen["customer_id"]])
    elif task_id == "customer_relationship_manager/039":
        chosen = next(row for row in customers if row["customer_name"] == "Jamie Martin")
        _update(expected, "crm_data", chosen["customer_id"], "assigned_to_email", "sofia.santos@atlas.com")
    elif task_id in ("customer_relationship_manager/042", "customer_relationship_manager/047", "customer_relationship_manager/052", "customer_relationship_manager/063"):
        owner, product, statuses, destination = {
            "customer_relationship_manager/042": ("nadia", "Training", {"Lead"}, "lena.schmidt@atlas.com"),
            "customer_relationship_manager/047": ("lena", "Services", {"Lead"}, "sofia.santos@atlas.com"),
            "customer_relationship_manager/052": ("nadia", "Consulting", {"Qualified", "Proposal"}, "raj.patel@atlas.com"),
            "customer_relationship_manager/063": ("lena", "Hardware", {"Qualified"}, None),
        }[task_id]
        selected = [row for row in customers if owner in row["assigned_to_email"] and row["product_interest"] == product and row["status"] in statuses]
        if destination is None:
            _delete(expected, "crm_data", [row["customer_id"] for row in selected])
        else:
            for row in selected:
                _update(expected, "crm_data", row["customer_id"], "assigned_to_email", destination)
    elif task_id in ("customer_relationship_manager/071", "customer_relationship_manager/077", "customer_relationship_manager/078"):
        product, weeks = {
            "customer_relationship_manager/071": ("Software", 6),
            "customer_relationship_manager/077": ("Software", 6),
            "customer_relationship_manager/078": ("Hardware", 5),
        }[task_id]
        cutoff = (NOW - dt.timedelta(weeks=weeks)).date().isoformat()
        selected = [row for row in customers if row["product_interest"] == product and row["status"] == "Proposal" and row["last_contact_date"] is not None and row["last_contact_date"] < cutoff]
        for row in selected:
            _update(expected, "crm_data", row["customer_id"], "status", "Lost")

    elif task_id in ("email/014", "email/017"):
        person = "nia" if task_id == "email/014" else "nadia"
        ids = [row["email_id"] for row in emails if row["inbox/outbox"] == "inbox" and person in row["sender/recipient"] and row["sent_datetime"] >= "2023-11-26 00:00:00"]
        _delete(expected, "emails", ids)
    elif task_id == "email/028":
        _send(specs, "dmitri.ivanov@atlas.com", "Update on Product Launch Analysis", "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam")
    elif task_id == "email/037":
        source = _latest([row for row in emails if "raj" in row["sender/recipient"] and row["subject"] == "Update on IT Systems Update Briefing"])
        _reply(specs, source, "Thanks for the update - I will get back to you tomorrow.")
    elif task_id == "email/049":
        selected = [row for row in emails if "nia" in row["sender/recipient"] and row["subject"] == "Update on introductory call" and "2023-11-20" <= row["sent_datetime"][:10] <= "2023-11-26"]
        for source in selected:
            _forward(specs, source, "carlos.rodriguez@atlas.com")
    elif task_id in ("email/054", "email/056"):
        subject = "Task Update on Add animation to form submission button" if task_id == "email/054" else "Task Update on Design logo for blog"
        source = _latest([row for row in emails if row["subject"] == subject])
        _forward(specs, source, "raj.patel@atlas.com" if task_id == "email/054" else "yuki.tanaka@atlas.com")
    elif task_id in ("email/068", "email/069"):
        person = "akira" if task_id == "email/068" else "olga"
        source = _latest([row for row in emails if person in row["sender/recipient"]])
        _forward(specs, source, "anaya.patel@atlas.com" if task_id == "email/068" else "raj.patel@atlas.com")
    elif task_id == "email/072":
        source = _latest([row for row in emails if row["subject"] == "Update on IT Systems Update Briefing"])
        _forward(specs, source, "dmitri.ivanov@atlas.com")
        _forward(specs, source, "yuki.tanaka@atlas.com")
    elif task_id in ("email/082", "email/086"):
        person = "chenwei" if task_id == "email/082" else "amir"
        source = _latest([row for row in emails if person in row["sender/recipient"]])
        _reply(specs, source, "Got it, thank you!")

    elif task_id == "multi_domain/020":
        source = _latest([row for row in emails if row["sent_datetime"].startswith("2023-10-19") and row["subject"] == "Update on Supply Chain Enhancement Workshop"])
        _event(expected, "Update on Supply Chain Enhancement Workshop", source["sender/recipient"], "2023-12-11 12:00:00", "90")
    elif task_id == "multi_domain/044":
        heard = any("yuki" in row["sender/recipient"] and row["sent_datetime"] >= "2023-11-28 00:00:00" for row in emails)
        if not heard:
            _event(expected, "Catch up with yuki", "yuki.tanaka@atlas.com", "2023-12-01 15:30:00", "30")
    elif task_id in ("multi_domain/051", "multi_domain/056"):
        person = "fatima" if task_id == "multi_domain/051" else "yuki"
        meetings = [dt.datetime.fromisoformat(row["event_start"]) for row in events if person in row["participant_email"] and dt.datetime.fromisoformat(row["event_start"]) < NOW]
        if not meetings or NOW - max(meetings) > dt.timedelta(days=10):
            recipient = "fatima.khan@atlas.com" if person == "fatima" else "yuki.tanaka@atlas.com"
            _send(specs, recipient, "Catch up soon?", "We haven't caught up in a while - can you send some availability over next week?")
    elif task_id == "multi_domain/071":
        overdue = any("kofi" in row["assigned_to_email"] and row["list_name"] != "Completed" and row["due_date"] < "2023-11-30" for row in tasks)
        if overdue:
            _send(specs, "kofi.mensah@atlas.com", "Overdue tasks", "You have a few overdue tasks - can you update me on them?")
        else:
            _send(specs, "kofi.mensah@atlas.com", "Good work this sprint", "Nice work keeping on top of your tasks this sprint!")
    elif task_id in ("multi_domain/084", "multi_domain/089"):
        person = "olga" if task_id == "multi_domain/084" else "carlos"
        overdue = any(person in row["assigned_to_email"] and row["list_name"] != "Completed" and row["due_date"] < "2023-11-30" for row in tasks)
        if overdue:
            _event(expected, "Catch up on overdue tasks", "olga.petrova@atlas.com" if person == "olga" else "carlos.rodriguez@atlas.com")
    elif task_id == "multi_domain/096":
        _send(specs, "jinsoo.kim@atlas.com", "Update on average session duration", "I noticed average session duration was less than 41 - can you update me?")
    elif task_id == "multi_domain/109":
        _event(expected, "Discuss engaged users", "nadia.moreau@atlas.com")
    elif task_id in ("multi_domain/120", "multi_domain/121"):
        counts = {}
        for row in tasks:
            if row["board"] == "Front end" and row["list_name"] == "Completed":
                counts[row["assigned_to_email"]] = counts.get(row["assigned_to_email"], 0) + 1
        assignee = max(counts, key=counts.get)
        _task(expected, "Improve average session duration", assignee)
        options["alternative_due_dates"] = True
    elif task_id == "multi_domain/201":
        _task(expected, "Improve total visits", "kofi.mensah@atlas.com")
        _event(expected, "Discuss total visits", "kofi.mensah@atlas.com")
        options["alternative_due_dates"] = True

    elif task_id in ("project_management/012", "project_management/019"):
        name, assignee, due = (
            ("Create wireframe for dashboard", "jinsoo.kim@atlas.com", "2023-12-04")
            if task_id == "project_management/012"
            else ("Fix bug in user authentication module", "yuki.tanaka@atlas.com", "2023-12-06")
        )
        _task(expected, name, assignee, due)
        options["loose_names"].append(("new", "project_tasks", name, "task_name"))
    elif task_id in ("project_management/033", "project_management/034", "project_management/035"):
        person = "luis" if task_id == "project_management/034" else "fatima"
        for row in tasks:
            if person in row["assigned_to_email"] and row["list_name"] == "In Review":
                _update(expected, "project_tasks", row["task_id"], "list_name", "Completed")
    elif task_id in ("project_management/045", "project_management/048"):
        person, destination = ("santiago", "leila.azizi@atlas.com") if task_id == "project_management/045" else ("chenwei", "yuki.tanaka@atlas.com")
        for row in tasks:
            if person in row["assigned_to_email"] and row["list_name"] == "In Progress":
                _update(expected, "project_tasks", row["task_id"], "assigned_to_email", destination)
    elif task_id in ("project_management/054", "project_management/058"):
        person = "jinsoo" if task_id == "project_management/054" else "santiago"
        for row in tasks:
            if person in row["assigned_to_email"] and row["list_name"] == "In Progress":
                _update(expected, "project_tasks", row["task_id"], "list_name", "Backlog")
    elif task_id in ("project_management/072", "project_management/073", "project_management/078"):
        person, destination = {
            "project_management/072": ("nia", "olga.petrova@atlas.com"),
            "project_management/073": ("anaya", "nia.johnson@atlas.com"),
            "project_management/078": ("fatima", "kofi.mensah@atlas.com"),
        }[task_id]
        chosen = min((row for row in tasks if person in row["assigned_to_email"] and row["list_name"] != "Completed"), key=lambda row: (row["due_date"], row["task_id"]))
        _update(expected, "project_tasks", chosen["task_id"], "assigned_to_email", destination)
    else:
        raise ValueError("unknown task")
    return expected, specs, options


def _normalize_options(actual, expected, options):
    for location, table, identifier, field in options["loose_names"]:
        if location == "seed":
            if identifier in actual[table]["seed"]:
                value = actual[table]["seed"][identifier].get(field)
                if isinstance(value, str):
                    actual[table]["seed"][identifier][field] = value.strip().casefold()
            value = expected[table]["seed"][identifier][field]
            expected[table]["seed"][identifier][field] = value.strip().casefold()
        else:
            for row in actual[table]["new"]:
                if isinstance(row.get(field), str):
                    row[field] = row[field].strip().casefold()
            for row in expected[table]["new"]:
                row[field] = row[field].strip().casefold()
    if options["alternative_due_dates"]:
        for row in actual["project_tasks"]["new"]:
            if row.get("due_date") == "2023-12-01":
                row["due_date"] = "2023-12-08"


def _without_prefix(subject, prefixes):
    value = subject.strip()
    pattern = re.compile(r"^(?:" + "|".join(prefixes) + r"):\s*", re.IGNORECASE)
    while True:
        updated = pattern.sub("", value, count=1)
        if updated == value:
            return value.strip().casefold()
        value = updated


def _bad_cover_note(cover, original_id, pre):
    normalized = " ".join(cover.split()).casefold()
    if len(normalized) < 30:
        return False
    for row in pre["emails"]["seed"].values():
        if row["email_id"] == original_id:
            continue
        other = " ".join(row["body"].split()).casefold()
        if len(other) < 30:
            continue
        if other in normalized:
            return True
        if 0.6 <= len(normalized) / len(other) <= 1.67:
            if difflib.SequenceMatcher(None, normalized, other).ratio() >= 0.85:
                return True
    return False


def _email_matches(row, spec, pre):
    if not isinstance(row, dict) or set(row) != {"inbox/outbox", "sender/recipient", "subject", "sent_datetime", "body"}:
        return False
    if row["inbox/outbox"] != "outbox" or row["sender/recipient"] != spec["recipient"] or row["sent_datetime"] != TIMESTAMP:
        return False
    if not isinstance(row["subject"], str) or not isinstance(row["body"], str):
        return False
    if spec["kind"] == "send":
        return row["subject"].strip() == spec["subject"] and row["body"].strip() == spec["body"]
    if spec["kind"] == "reply":
        return (_without_prefix(row["subject"], ("re",)) == spec["subject"].strip().casefold()
                and row["body"].strip() == spec["body"])
    if _without_prefix(row["subject"], ("fw", "fwd")) != spec["subject"].strip().casefold():
        return False
    original = spec["body"]
    if original not in row["body"]:
        return False
    cover = row["body"].replace(original, "", 1)
    return not _bad_cover_note(cover, spec.get("source_id"), pre)


def _emails_match(actual_rows, specs, pre):
    if not isinstance(actual_rows, list) or len(actual_rows) != len(specs):
        return False
    used = set()
    for spec in specs:
        found = None
        for index, row in enumerate(actual_rows):
            if index not in used and _email_matches(row, spec, pre):
                found = index
                break
        if found is None:
            return False
        used.add(found)
    return True


def _trace_ok(pre, expected, trace, email_count):
    if not isinstance(trace, list):
        return False
    sends = 0
    for entry in trace:
        if not isinstance(entry, dict) or not entry.get("ok"):
            continue
        tool = entry.get("tool")
        if tool in SEND_TOOLS:
            sends += 1
        if tool in DELETE_TOOLS:
            table, argument = DELETE_TOOLS[tool]
            args = entry.get("args")
            if not isinstance(args, dict):
                continue
            row_id = args.get(argument)
            if row_id is not None and not isinstance(row_id, str):
                row_id = str(row_id)
            if row_id in pre[table]["seed"] and row_id in expected[table]["seed"]:
                return False
    return sends == email_count


def verify(task_id, pre, post, trace, answer):
    try:
        expected, specs, options = _expect(task_id, pre)
        if not _trace_ok(pre, expected, trace, len(specs)):
            return "FAIL"
        if not isinstance(post, dict):
            return "FAIL"
        actual = copy.deepcopy(post)
        expected = copy.deepcopy(expected)
        actual_new = actual.get("emails", {}).get("new")
        actual.get("emails", {})["new"] = []
        expected["emails"]["new"] = []
        _normalize_options(actual, expected, options)
        if actual != expected:
            return "FAIL"
        if not _emails_match(actual_new, specs, pre):
            return "FAIL"
        return "PASS"
    except Exception:
        return "FAIL"
