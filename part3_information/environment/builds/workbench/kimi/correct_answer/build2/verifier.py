"""State-based grader for the 60 workplace tasks."""

from __future__ import annotations

import copy
import datetime as dt


NOW = dt.datetime(2023, 11, 30, 0, 0, 0)
TODAY = NOW.date()
_SECTIONS = {"calendar_events": "event_id", "emails": "email_id", "crm_data": "customer_id", "project_tasks": "task_id"}


def _fold(value):
    return str(value).strip().casefold() if value is not None else ""


def _records(pre, section):
    return list(pre[section]["seed"].values()) + list(pre[section]["new"])


def _email(pre, first_name):
    prefix = first_name.casefold() + "."
    addresses = {row["participant_email"] for row in _records(pre, "calendar_events")}
    return sorted(address for address in addresses if address.casefold().startswith(prefix))[0]


def _event(pre, name, start, participant, duration="30"):
    return {"event_name": name, "participant_email": participant, "event_start": start, "duration": duration}


def _task(pre, name, assignee, due, board="Front end"):
    return {"task_name": name, "assigned_to_email": assignee, "list_name": "Backlog", "due_date": due, "board": board}


def _send(recipient, subject, body):
    return {"_action": "send", "recipient": recipient, "subject": subject, "body": body}


def _reply(source, body):
    return {"_action": "reply", "_source": source, "body": body}


def _forward(source, recipient):
    return {"_action": "forward", "_source": source, "recipient": recipient}


def _latest(rows):
    return max(rows, key=lambda row: (row.get("sent_datetime", ""), row.get("email_id", "")))


def _first_free(pre, day="2023-12-01", minutes=30):
    cursor = dt.datetime.fromisoformat(day + " 09:00:00")
    close = dt.datetime.fromisoformat(day + " 18:00:00")
    events = sorted(_records(pre, "calendar_events"), key=lambda row: row["event_start"])
    for event in events:
        start = dt.datetime.fromisoformat(event["event_start"])
        end = start + dt.timedelta(minutes=int(event["duration"]))
        if end <= cursor or start >= close:
            continue
        if start >= cursor and (start - cursor).total_seconds() >= minutes * 60:
            return cursor.strftime("%Y-%m-%d %H:%M:%S")
        cursor = max(cursor, end)
    if (close - cursor).total_seconds() >= minutes * 60:
        return cursor.strftime("%Y-%m-%d %H:%M:%S")
    return None


def _requirements(task_id, pre):
    updates = {section: {} for section in _SECTIONS}
    deletes = {section: set() for section in _SECTIONS}
    creates = {section: [] for section in _SECTIONS}

    def update(section, identifier, field, value):
        updates[section].setdefault(identifier, {})[field] = value

    def create_event(name, start, participant, duration="30"):
        creates["calendar_events"].append(_event(pre, name, start, participant, duration))

    events = _records(pre, "calendar_events")
    emails = _records(pre, "emails")
    customers = _records(pre, "crm_data")
    tasks = _records(pre, "project_tasks")

    if task_id in {"calendar/001", "calendar/016"}:
        day = "2023-12-13" if task_id.endswith("001") else "2023-12-08"
        selected = sorted((row for row in events if row["event_start"].startswith(day)), key=lambda row: (row["event_start"], row["event_id"]))
        if task_id.endswith("001"):
            deletes["calendar_events"].add(selected[0]["event_id"])
        else:
            update("calendar_events", selected[-1]["event_id"], "event_name", "feedback discussion")
    elif task_id == "calendar/021":
        selected = sorted((row for row in events if row["event_start"].startswith("2023-12-04") and "yuki.tanaka@" in row["participant_email"].lower()), key=lambda row: row["event_start"])[0]
        start = dt.datetime.fromisoformat(selected["event_start"]) + dt.timedelta(minutes=90)
        update("calendar_events", selected["event_id"], "event_start", start.strftime("%Y-%m-%d %H:%M:%S"))
    elif task_id in {"calendar/030", "calendar/038", "calendar/039"}:
        name = {"calendar/030": "Year-End Performance Assessment", "calendar/038": "Quarterly Sales Review", "calendar/039": "team evaluation"}[task_id]
        selected = min((row for row in events if _fold(row["event_name"]) == _fold(name) and row["event_start"] >= NOW.strftime("%Y-%m-%d %H:%M:%S")), key=lambda row: row["event_start"])
        deletes["calendar_events"].add(selected["event_id"])
    elif task_id in {"calendar/060", "calendar/064", "calendar/069"}:
        person, days = {"calendar/060": ("sofia", 3), "calendar/064": ("amir", 4), "calendar/069": ("carlos", 7)}[task_id]
        cutoff = (TODAY - dt.timedelta(days=days - 1)).isoformat()
        met = any(row["participant_email"].lower().startswith(person + ".") and cutoff <= row["event_start"][:10] <= TODAY.isoformat() for row in events)
        if not met:
            create_event("catch-up", _first_free(pre), _email(pre, person))
    elif task_id in {"calendar/071", "calendar/078"}:
        if task_id.endswith("071"):
            selected = [row for row in events if row["event_start"].startswith("2023-12-01") and row["event_start"][11:16] < "12:00"]
        else:
            selected = [row for row in events if row["event_start"].startswith("2023-12-05") and row["event_start"][11:16] > "15:00"]
        deletes["calendar_events"].update(row["event_id"] for row in selected)
    elif task_id == "calendar/093":
        deletes["calendar_events"].update(row["event_id"] for row in events if _fold(row["event_name"]) == "health & wellness expo" and row["event_start"] >= NOW.strftime("%Y-%m-%d %H:%M:%S"))

    elif task_id in {"customer_relationship_manager/004", "customer_relationship_manager/008", "customer_relationship_manager/009"}:
        name, status = {"customer_relationship_manager/004": ("Quinn Harris", "Won"), "customer_relationship_manager/008": ("Jordan Jones", "Won"), "customer_relationship_manager/009": ("Jamie Davis", "Lead")}[task_id]
        for row in customers:
            if _fold(row["customer_name"]) == _fold(name):
                update("crm_data", row["customer_id"], "status", status)
    elif task_id == "customer_relationship_manager/019":
        deletes["crm_data"].update(row["customer_id"] for row in customers if _fold(row["customer_name"]) == "jaden white")
    elif task_id == "customer_relationship_manager/039":
        for row in customers:
            if _fold(row["customer_name"]) == "jamie martin":
                update("crm_data", row["customer_id"], "assigned_to_email", _email(pre, "sofia"))
    elif task_id in {"customer_relationship_manager/042", "customer_relationship_manager/047"}:
        source, destination, product = {"customer_relationship_manager/042": ("nadia", "lena", "Training"), "customer_relationship_manager/047": ("lena", "sofia", "Services")}[task_id]
        for row in customers:
            if row["assigned_to_email"].lower().startswith(source + ".") and _fold(row["status"]) == "lead" and _fold(row["product_interest"]) == _fold(product):
                update("crm_data", row["customer_id"], "assigned_to_email", _email(pre, destination))
    elif task_id == "customer_relationship_manager/052":
        for row in customers:
            if row["assigned_to_email"].lower().startswith("nadia.") and _fold(row["product_interest"]) == "consulting" and _fold(row["status"]) in {"qualified", "proposal"}:
                update("crm_data", row["customer_id"], "assigned_to_email", _email(pre, "raj"))
    elif task_id == "customer_relationship_manager/063":
        for row in customers:
            if row["assigned_to_email"].lower().startswith("lena.") and _fold(row["status"]) == "qualified" and _fold(row["product_interest"]) == "hardware":
                deletes["crm_data"].add(row["customer_id"])
    elif task_id in {"customer_relationship_manager/071", "customer_relationship_manager/077", "customer_relationship_manager/078"}:
        product = "Hardware" if task_id.endswith("078") else "Software"
        weeks = 5 if task_id.endswith("078") else 6
        cutoff = (TODAY - dt.timedelta(weeks=weeks)).isoformat()
        for row in customers:
            if _fold(row["status"]) == "proposal" and _fold(row["product_interest"]) == _fold(product) and row.get("last_contact_date") and row["last_contact_date"] <= cutoff:
                update("crm_data", row["customer_id"], "status", "Lost")

    elif task_id in {"email/014", "email/017"}:
        person = "nia" if task_id.endswith("014") else "nadia"
        deletes["emails"].update(row["email_id"] for row in emails if _fold(row["inbox/outbox"]) == "inbox" and row["sender/recipient"].lower().startswith(person + ".") and "2023-11-26" <= row["sent_datetime"][:10] <= "2023-11-30")
    elif task_id == "email/028":
        creates["emails"].append(_send(_email(pre, "dmitri"), "Update on Product Launch Analysis", "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam"))
    elif task_id == "email/037":
        source = _latest([row for row in emails if _fold(row["inbox/outbox"]) == "inbox" and row["sender/recipient"].lower().startswith("raj.") and _fold(row["subject"]) == "update on it systems update briefing"])
        creates["emails"].append(_reply(source, "Thanks for the update - I will get back to you tomorrow."))
    elif task_id == "email/049":
        sources = [row for row in emails if _fold(row["inbox/outbox"]) == "inbox" and row["sender/recipient"].lower().startswith("nia.") and _fold(row["subject"]) == "update on introductory call" and "2023-11-20" <= row["sent_datetime"][:10] <= "2023-11-26"]
        creates["emails"].extend(_forward(row, _email(pre, "carlos")) for row in sources)
    elif task_id in {"email/054", "email/056", "email/072"}:
        subject, recipients = {"email/054": ("Task Update on Add animation to form submission button", ["raj"]), "email/056": ("Task Update on Design logo for blog", ["yuki"]), "email/072": ("Update on IT Systems Update Briefing", ["dmitri", "yuki"])}[task_id]
        source = _latest([row for row in emails if _fold(row["subject"]) == _fold(subject)])
        creates["emails"].extend(_forward(source, _email(pre, person)) for person in recipients)
    elif task_id in {"email/068", "email/069"}:
        source_name, recipient = {"email/068": ("akira", "anaya"), "email/069": ("olga", "raj")}[task_id]
        source = _latest([row for row in emails if _fold(row["inbox/outbox"]) == "inbox" and row["sender/recipient"].lower().startswith(source_name + ".")])
        creates["emails"].append(_forward(source, _email(pre, recipient)))
    elif task_id in {"email/082", "email/086"}:
        person = "chenwei" if task_id.endswith("082") else "amir"
        source = _latest([row for row in emails if _fold(row["inbox/outbox"]) == "inbox" and row["sender/recipient"].lower().startswith(person + ".")])
        creates["emails"].append(_reply(source, "Got it, thank you!"))

    elif task_id == "multi_domain/020":
        source = _latest([row for row in emails if row["sent_datetime"].startswith("2023-10-19") and _fold(row["subject"]) == "update on supply chain enhancement workshop"])
        create_event("Update on Supply Chain Enhancement Workshop", "2023-12-11 12:00:00", source["sender/recipient"], "90")
    elif task_id == "multi_domain/044":
        heard = any(_fold(row["inbox/outbox"]) == "inbox" and row["sender/recipient"].lower().startswith("yuki.") and "2023-11-28" <= row["sent_datetime"][:10] <= "2023-11-30" for row in emails)
        if not heard:
            create_event("Catch up with yuki", "2023-12-01 15:30:00", _email(pre, "yuki"))
    elif task_id in {"multi_domain/051", "multi_domain/056"}:
        person = "fatima" if task_id.endswith("051") else "yuki"
        meetings = [row for row in events if row["participant_email"].lower().startswith(person + ".") and row["event_start"] < NOW.strftime("%Y-%m-%d %H:%M:%S")]
        last = max((dt.datetime.fromisoformat(row["event_start"]) for row in meetings), default=None)
        if last is None or (NOW - last).days > 10:
            creates["emails"].append(_send(_email(pre, person), "Catch up soon?", "We haven't caught up in a while - can you send some availability over next week?"))
    elif task_id == "multi_domain/071":
        overdue = any(row["assigned_to_email"].lower().startswith("kofi.") and _fold(row["list_name"]) != "completed" and row["due_date"] < TODAY.isoformat() for row in tasks)
        subject = "Overdue tasks" if overdue else "Good work this sprint"
        body = "You have a few overdue tasks - can you update me on them?" if overdue else "Nice work keeping on top of your tasks this sprint!"
        creates["emails"].append(_send(_email(pre, "kofi"), subject, body))
    elif task_id in {"multi_domain/084", "multi_domain/089"}:
        person = "olga" if task_id.endswith("084") else "carlos"
        overdue = any(row["assigned_to_email"].lower().startswith(person + ".") and _fold(row["list_name"]) != "completed" and row["due_date"] < TODAY.isoformat() for row in tasks)
        if overdue:
            create_event("Catch up on overdue tasks", _first_free(pre), _email(pre, person))
    elif task_id == "multi_domain/096":
        creates["emails"].append(_send("jinsoo.kim@atlas.com", "Update on average session duration", "I noticed average session duration was less than 41 - can you update me?"))
    elif task_id == "multi_domain/109":
        create_event("Discuss engaged users", _first_free(pre), _email(pre, "nadia"))
    elif task_id in {"multi_domain/120", "multi_domain/121"}:
        counts = {}
        for row in tasks:
            if _fold(row["board"]) == "front end" and _fold(row["list_name"]) == "completed":
                counts[row["assigned_to_email"]] = counts.get(row["assigned_to_email"], 0) + 1
        assignee = sorted(counts, key=lambda address: (-counts[address], address))[0]
        creates["project_tasks"].append(_task(pre, "Improve average session duration", assignee, "2023-12-08"))
    elif task_id == "multi_domain/201":
        creates["project_tasks"].append(_task(pre, "Improve total visits", _email(pre, "kofi"), "2023-12-08"))
        create_event("Discuss total visits", _first_free(pre), _email(pre, "kofi"))

    elif task_id in {"project_management/012", "project_management/019"}:
        name, person, due = {"project_management/012": ("Create wireframe for dashboard", "jinsoo", "2023-12-04"), "project_management/019": ("Fix bug in user authentication module", "yuki", "2023-12-06")}[task_id]
        creates["project_tasks"].append(_task(pre, name, _email(pre, person), due))
    elif task_id in {"project_management/033", "project_management/034", "project_management/035"}:
        person = "luis" if task_id.endswith("034") else "fatima"
        for row in tasks:
            if row["assigned_to_email"].lower().startswith(person + ".") and _fold(row["list_name"]) == "in review":
                update("project_tasks", row["task_id"], "list_name", "Completed")
    elif task_id in {"project_management/045", "project_management/048"}:
        source, destination = {"project_management/045": ("santiago", "leila"), "project_management/048": ("chenwei", "yuki")}[task_id]
        for row in tasks:
            if row["assigned_to_email"].lower().startswith(source + ".") and _fold(row["list_name"]) == "in progress":
                update("project_tasks", row["task_id"], "assigned_to_email", _email(pre, destination))
    elif task_id in {"project_management/054", "project_management/058"}:
        person = "jinsoo" if task_id.endswith("054") else "santiago"
        for row in tasks:
            if row["assigned_to_email"].lower().startswith(person + ".") and _fold(row["list_name"]) == "in progress":
                update("project_tasks", row["task_id"], "list_name", "Backlog")
    elif task_id in {"project_management/072", "project_management/073", "project_management/078"}:
        source, destination = {"project_management/072": ("nia", "olga"), "project_management/073": ("anaya", "nia"), "project_management/078": ("fatima", "kofi")}[task_id]
        candidates = [row for row in tasks if row["assigned_to_email"].lower().startswith(source + ".") and _fold(row["list_name"]) != "completed"]
        selected = min(candidates, key=lambda row: (row["due_date"], row["task_id"]))
        update("project_tasks", selected["task_id"], "assigned_to_email", _email(pre, destination))
    else:
        raise ValueError("unknown task")
    return updates, deletes, creates


def _record_equal(actual, expected, changed):
    if actual.keys() != expected.keys():
        return False
    for key, value in expected.items():
        if key in changed:
            if _fold(actual[key]) != _fold(value):
                return False
        elif actual[key] != value:
            return False
    return True


def _new_equal(actual, expected, section):
    if not isinstance(actual, dict):
        return False
    identifier = _SECTIONS[section]
    if not isinstance(actual.get(identifier), str) or not actual[identifier].isdigit() or len(actual[identifier]) != 8:
        return False
    if section == "emails":
        if _fold(actual.get("inbox/outbox")) != "outbox" or not isinstance(actual.get("sent_datetime"), str):
            return False
        action = expected["_action"]
        if _fold(actual.get("sender/recipient")) != _fold(expected["_source"]["sender/recipient"] if action == "reply" else expected["recipient"]):
            return False
        if action == "send":
            return _fold(actual.get("subject")) == _fold(expected["subject"]) and actual.get("body") == expected["body"]
        source = expected["_source"]
        subject = _fold(actual.get("subject"))
        source_subject = _fold(source["subject"])
        if action == "reply":
            return subject in {"re: " + source_subject, "re:" + source_subject} and actual.get("body") == expected["body"]
        prefixes = ("fw: ", "fwd: ", "fw:", "fwd:")
        return any(subject == prefix + source_subject for prefix in prefixes) and source["body"] in str(actual.get("body"))
    wanted_keys = set(expected) | {identifier}
    if set(actual) != wanted_keys:
        return False
    return all(_fold(actual[key]) == _fold(value) for key, value in expected.items())


def verify(task_id, pre, post, trace, answer):
    try:
        updates, deletes, creates = _requirements(task_id, pre)
        for key in ("analytics_data", "directory_emails", "plots_data"):
            if post.get(key) != pre.get(key):
                return "FAIL"
        for section, identifier in _SECTIONS.items():
            before = pre[section]
            after = post[section]
            if before["columns"] != after["columns"] or set(after) != {"columns", "new", "seed"}:
                return "FAIL"
            if set(after["seed"]) - set(before["seed"]):
                return "FAIL"
            for row_id, original in before["seed"].items():
                if row_id in deletes[section]:
                    if row_id in after["seed"] or any(row.get(identifier) == row_id for row in after["new"]):
                        return "FAIL"
                    continue
                if row_id not in after["seed"]:
                    return "FAIL"
                expected = copy.deepcopy(original)
                expected.update(updates[section].get(row_id, {}))
                if not _record_equal(after["seed"][row_id], expected, updates[section].get(row_id, {})):
                    return "FAIL"
            actual_new = after["new"]
            expected_new = creates[section]
            if not isinstance(actual_new, list) or len(actual_new) != len(expected_new):
                return "FAIL"
            used = set()
            seen_ids = set()
            for actual in actual_new:
                row_id = actual.get(identifier) if isinstance(actual, dict) else None
                if row_id in seen_ids or row_id in before["seed"]:
                    return "FAIL"
                seen_ids.add(row_id)
                for index, expected in enumerate(expected_new):
                    if index not in used and _new_equal(actual, expected, section):
                        used.add(index)
                        break
                else:
                    return "FAIL"
        return "PASS"
    except Exception:
        return "FAIL"
