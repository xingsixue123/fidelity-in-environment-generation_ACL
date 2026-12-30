"""Task-level verifier for the 60 workplace episodes."""

from __future__ import annotations

import copy
import json
from collections import Counter
from datetime import datetime, timedelta
from typing import Any


NOW_DATE = "2023-11-30"
NOW = "2023-11-30 00:00:00"

EMAILS = {
    "aisha": "aisha.chen@atlas.com", "akira": "akira.sato@atlas.com",
    "amir": "amir.ali@atlas.com", "anaya": "anaya.patel@atlas.com",
    "carlos": "carlos.rodriguez@atlas.com", "chenwei": "chenwei.zhang@atlas.com",
    "dmitri": "dmitri.ivanov@atlas.com", "fatima": "fatima.khan@atlas.com",
    "jinsoo": "jinsoo.kim@atlas.com", "kofi": "kofi.mensah@atlas.com",
    "leila": "leila.azizi@atlas.com", "lena": "lena.schmidt@atlas.com",
    "luis": "luis.ortiz@atlas.com", "nadia": "nadia.moreau@atlas.com",
    "nia": "nia.johnson@atlas.com", "olga": "olga.petrova@atlas.com",
    "raj": "raj.patel@atlas.com", "santiago": "santiago.martinez@atlas.com",
    "sofia": "sofia.santos@atlas.com", "yuki": "yuki.tanaka@atlas.com",
}

WRITE_TOOLS = {
    "calendar_events": {"calendar.create_event", "calendar.update_event", "calendar.delete_event"},
    "crm_data": {"customer_relationship_manager.add_customer", "customer_relationship_manager.update_customer", "customer_relationship_manager.delete_customer"},
    "emails": {"email.send_email", "email.reply_email", "email.forward_email", "email.delete_email"},
    "project_tasks": {"project_management.create_task", "project_management.update_task", "project_management.delete_task"},
    "plots_data": {"analytics.create_plot"},
}

ID_FIELDS = {"calendar_events": "event_id", "crm_data": "customer_id", "emails": "email_id", "project_tasks": "task_id"}
EMAIL_FIELDS = {"participant_email", "assigned_to_email", "customer_email", "sender/recipient", "recipient"}
TRIMMED_FIELDS = {"event_name", "task_name", "customer_name", "subject", "body"}
STATUS = {x.lower(): x for x in ("Qualified", "Won", "Lost", "Lead", "Proposal")}
LIST = {x.lower(): x for x in ("Backlog", "In Progress", "In Review", "Completed")}
BOARD = {x.lower(): x for x in ("Back end", "Front end", "Design")}


def _rows(state: dict, domain: str) -> list[dict]:
    return list(state.get(domain, {}).get("seed", {}).values())


def _dt(value: Any) -> datetime:
    if isinstance(value, dict):
        value = value.get("value", "")
    return datetime.strptime(str(value), "%Y-%m-%d %H:%M:%S")


def _latest(rows: list[dict], field: str = "sent_datetime") -> dict | None:
    return max(rows, key=lambda row: (str(row.get(field, "")), str(row.get("email_id", row.get("event_id", "")))), default=None)


def _first_free(state: dict, day: str, minutes: int = 30) -> str:
    start = datetime.strptime(day + " 09:00:00", "%Y-%m-%d %H:%M:%S")
    close = datetime.strptime(day + " 18:00:00", "%Y-%m-%d %H:%M:%S")
    intervals = []
    for event in _rows(state, "calendar_events"):
        event_start = _dt(event["event_start"])
        event_end = event_start + timedelta(minutes=int(event["duration"]))
        if event_start.date() == start.date() or event_end.date() == start.date():
            intervals.append((event_start, event_end))
    intervals.sort()
    cursor = start
    for event_start, event_end in intervals:
        if event_end <= cursor:
            continue
        if cursor + timedelta(minutes=minutes) <= event_start:
            break
        cursor = max(cursor, event_end)
    if cursor + timedelta(minutes=minutes) > close:
        raise ValueError("no free slot")
    return cursor.strftime("%Y-%m-%d %H:%M:%S")


def _new_email(recipient: str, subject: str, body: str) -> dict:
    return {"inbox/outbox": "outbox", "sender/recipient": recipient, "subject": subject,
            "sent_datetime": {"$type": "Timestamp", "value": NOW}, "body": body}


def _new_event(name: str, participant: str, start: str, duration: int) -> dict:
    return {"event_name": name, "participant_email": participant, "event_start": start, "duration": str(duration)}


def _new_task(name: str, assignee: str, due: str) -> dict:
    return {"task_name": name, "assigned_to_email": assignee, "list_name": "Backlog", "due_date": due, "board": "Front end"}


def _delete_where(expected: dict, domain: str, predicate) -> None:
    seed = expected[domain]["seed"]
    for record_id in [key for key, row in seed.items() if predicate(row)]:
        del seed[record_id]


def _update_where(expected: dict, domain: str, predicate, field: str, value: Any) -> None:
    for row in expected[domain]["seed"].values():
        if predicate(row):
            row[field] = value


def _email_filter(state: dict, sender: str | None = None, subject: str | None = None,
                  date_min: str | None = None, date_max: str | None = None,
                  exact_day: str | None = None) -> list[dict]:
    result = []
    for row in _rows(state, "emails"):
        sent = str(row.get("sent_datetime", ""))
        if row.get("inbox/outbox") != "inbox":
            continue
        if sender is not None and row.get("sender/recipient", "").lower() != sender:
            continue
        if subject is not None and row.get("subject", "").strip() != subject:
            continue
        if date_min is not None and sent[:10] < date_min:
            continue
        if date_max is not None and sent[:10] > date_max:
            continue
        if exact_day is not None and sent[:10] != exact_day:
            continue
        result.append(row)
    return result


def _expected_state(task_id: str, pre: dict) -> dict:
    expected = copy.deepcopy(pre)
    events = lambda: expected["calendar_events"]["new"]
    tasks = lambda: expected["project_tasks"]["new"]
    outgoing = lambda: expected["emails"]["new"]

    if task_id == "calendar/001":
        day_rows = [row for row in _rows(pre, "calendar_events") if row["event_start"][:10] == "2023-12-13"]
        target = min(day_rows, key=lambda row: (row["event_start"], row["event_id"]))
        del expected["calendar_events"]["seed"][target["event_id"]]
    elif task_id == "calendar/016":
        day_rows = [row for row in _rows(pre, "calendar_events") if row["event_start"][:10] == "2023-12-08"]
        target = _latest(day_rows, "event_start")
        expected["calendar_events"]["seed"][target["event_id"]]["event_name"] = "feedback discussion"
    elif task_id == "calendar/021":
        candidates = [row for row in _rows(pre, "calendar_events") if row["event_start"][:10] == "2023-12-04" and row["participant_email"].lower() == EMAILS["yuki"]]
        target = min(candidates, key=lambda row: (row["event_start"], row["event_id"]))
        target_start = _dt(target["event_start"]) + timedelta(minutes=90)
        expected["calendar_events"]["seed"][target["event_id"]]["event_start"] = target_start.strftime("%Y-%m-%d %H:%M:%S")
    elif task_id in {"calendar/030", "calendar/038", "calendar/039", "calendar/093"}:
        names = {"calendar/030": "year-end performance assessment", "calendar/038": "quarterly sales review", "calendar/039": "team evaluation", "calendar/093": "health & wellness expo"}
        matching = [row for row in _rows(pre, "calendar_events") if row["event_name"].strip().lower() == names[task_id] and row["event_start"] >= NOW]
        if task_id == "calendar/093":
            targets = matching
        else:
            targets = [min(matching, key=lambda row: (row["event_start"], row["event_id"]))]
        ids = {row["event_id"] for row in targets}
        _delete_where(expected, "calendar_events", lambda row: row["event_id"] in ids)
    elif task_id in {"calendar/060", "calendar/064", "calendar/069"}:
        person, days = {"calendar/060": ("sofia", 3), "calendar/064": ("amir", 4), "calendar/069": ("carlos", 7)}[task_id]
        cutoff = (datetime.strptime(NOW_DATE, "%Y-%m-%d") - timedelta(days=days)).strftime("%Y-%m-%d")
        met = any(row["participant_email"].lower() == EMAILS[person] and cutoff <= row["event_start"][:10] <= NOW_DATE and row["event_start"] < NOW for row in _rows(pre, "calendar_events"))
        if not met:
            events().append(_new_event("catch-up", EMAILS[person], _first_free(pre, "2023-12-01"), 30))
    elif task_id == "calendar/071":
        _delete_where(expected, "calendar_events", lambda row: row["event_start"][:10] == "2023-12-01" and row["event_start"][11:] < "12:00:00")
    elif task_id == "calendar/078":
        _delete_where(expected, "calendar_events", lambda row: row["event_start"][:10] == "2023-12-05" and row["event_start"][11:] > "15:00:00")

    elif task_id in {"customer_relationship_manager/004", "customer_relationship_manager/008", "customer_relationship_manager/009"}:
        name, status = {"customer_relationship_manager/004": ("Quinn Harris", "Won"), "customer_relationship_manager/008": ("Jordan Jones", "Won"), "customer_relationship_manager/009": ("Jamie Davis", "Lead")}[task_id]
        _update_where(expected, "crm_data", lambda row: row["customer_name"] == name, "status", status)
    elif task_id == "customer_relationship_manager/019":
        _delete_where(expected, "crm_data", lambda row: row["customer_name"] == "Jaden White")
    elif task_id == "customer_relationship_manager/039":
        _update_where(expected, "crm_data", lambda row: row["customer_name"] == "Jamie Martin", "assigned_to_email", EMAILS["sofia"])
    elif task_id == "customer_relationship_manager/042":
        _update_where(expected, "crm_data", lambda row: row["assigned_to_email"].lower() == EMAILS["nadia"] and row["status"] == "Lead" and row["product_interest"] == "Training", "assigned_to_email", EMAILS["lena"])
    elif task_id == "customer_relationship_manager/047":
        _update_where(expected, "crm_data", lambda row: row["assigned_to_email"].lower() == EMAILS["lena"] and row["status"] == "Lead" and row["product_interest"] == "Services", "assigned_to_email", EMAILS["sofia"])
    elif task_id == "customer_relationship_manager/052":
        _update_where(expected, "crm_data", lambda row: row["assigned_to_email"].lower() == EMAILS["nadia"] and row["product_interest"] == "Consulting" and row["status"] in {"Qualified", "Proposal"}, "assigned_to_email", EMAILS["raj"])
    elif task_id == "customer_relationship_manager/063":
        _delete_where(expected, "crm_data", lambda row: row["assigned_to_email"].lower() == EMAILS["lena"] and row["status"] == "Qualified" and row["product_interest"] == "Hardware")
    elif task_id in {"customer_relationship_manager/071", "customer_relationship_manager/077", "customer_relationship_manager/078"}:
        product = "Hardware" if task_id.endswith("/078") else "Software"
        cutoff = "2023-10-26" if product == "Hardware" else "2023-10-19"
        _update_where(expected, "crm_data", lambda row: row["status"] == "Proposal" and row["product_interest"] == product and row.get("last_contact_date") is not None and row["last_contact_date"] <= cutoff, "status", "Lost")

    elif task_id == "email/014":
        ids = {row["email_id"] for row in _email_filter(pre, EMAILS["nia"], date_min="2023-11-26", date_max=NOW_DATE)}
        _delete_where(expected, "emails", lambda row: row["email_id"] in ids)
    elif task_id == "email/017":
        ids = {row["email_id"] for row in _email_filter(pre, EMAILS["nadia"], date_min="2023-11-26", date_max=NOW_DATE)}
        _delete_where(expected, "emails", lambda row: row["email_id"] in ids)
    elif task_id == "email/028":
        outgoing().append(_new_email(EMAILS["dmitri"], "Update on Product Launch Analysis", "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam"))

    elif task_id == "multi_domain/020":
        source = _latest(_email_filter(pre, subject="Update on Supply Chain Enhancement Workshop", exact_day="2023-10-19"))
        events().append(_new_event("Update on Supply Chain Enhancement Workshop", source["sender/recipient"].lower(), "2023-12-11 12:00:00", 90))
    elif task_id == "multi_domain/044":
        heard = _email_filter(pre, EMAILS["yuki"], date_min="2023-11-28", date_max=NOW_DATE)
        if not heard:
            events().append(_new_event("Catch up with yuki", EMAILS["yuki"], "2023-12-01 15:30:00", 30))
    elif task_id in {"multi_domain/051", "multi_domain/056"}:
        person = "fatima" if task_id.endswith("/051") else "yuki"
        meetings = [row for row in _rows(pre, "calendar_events") if row["participant_email"].lower() == EMAILS[person] and row["event_start"] < NOW]
        last = _latest(meetings, "event_start")
        if last is None or last["event_start"][:10] < "2023-11-20":
            outgoing().append(_new_email(EMAILS[person], "Catch up soon?", "We haven't caught up in a while - can you send some availability over next week?"))
    elif task_id == "multi_domain/071":
        overdue = any(row["assigned_to_email"].lower() == EMAILS["kofi"] and row["list_name"] != "Completed" and row["due_date"] < NOW_DATE for row in _rows(pre, "project_tasks"))
        if overdue:
            outgoing().append(_new_email(EMAILS["kofi"], "Overdue tasks", "You have a few overdue tasks - can you update me on them?"))
        else:
            outgoing().append(_new_email(EMAILS["kofi"], "Good work this sprint", "Nice work keeping on top of your tasks this sprint!"))
    elif task_id in {"multi_domain/084", "multi_domain/089"}:
        person = "olga" if task_id.endswith("/084") else "carlos"
        overdue = any(row["assigned_to_email"].lower() == EMAILS[person] and row["list_name"] != "Completed" and row["due_date"] < NOW_DATE for row in _rows(pre, "project_tasks"))
        if overdue:
            events().append(_new_event("Catch up on overdue tasks", EMAILS[person], _first_free(pre, "2023-12-01"), 30))
    elif task_id == "multi_domain/096":
        outgoing().append(_new_email(EMAILS["jinsoo"], "Update on average session duration", "I noticed average session duration was less than 41 - can you update me?"))
    elif task_id == "multi_domain/109":
        events().append(_new_event("Discuss engaged users", EMAILS["nadia"], _first_free(pre, "2023-12-01"), 30))
    elif task_id in {"multi_domain/120", "multi_domain/121"}:
        counts = Counter(row["assigned_to_email"].lower() for row in _rows(pre, "project_tasks") if row["board"] == "Front end" and row["list_name"] == "Completed")
        assignee = min(counts, key=lambda email: (-counts[email], email))
        tasks().append(_new_task("Improve average session duration", assignee, "2023-12-08"))
    elif task_id == "multi_domain/201":
        events().append(_new_event("Discuss total visits", EMAILS["kofi"], _first_free(pre, "2023-12-01"), 30))
        tasks().append(_new_task("Improve total visits", EMAILS["kofi"], "2023-12-08"))

    elif task_id in {"project_management/012", "project_management/019"}:
        name, person, due = ("Create wireframe for dashboard", "jinsoo", "2023-12-04") if task_id.endswith("/012") else ("Fix bug in user authentication module", "yuki", "2023-12-06")
        tasks().append(_new_task(name, EMAILS[person], due))
    elif task_id in {"project_management/033", "project_management/034", "project_management/035"}:
        person = "luis" if task_id.endswith("/034") else "fatima"
        _update_where(expected, "project_tasks", lambda row: row["assigned_to_email"].lower() == EMAILS[person] and row["list_name"] == "In Review", "list_name", "Completed")
    elif task_id in {"project_management/045", "project_management/048"}:
        source, destination = ("santiago", "leila") if task_id.endswith("/045") else ("chenwei", "yuki")
        _update_where(expected, "project_tasks", lambda row: row["assigned_to_email"].lower() == EMAILS[source] and row["list_name"] == "In Progress", "assigned_to_email", EMAILS[destination])
    elif task_id in {"project_management/054", "project_management/058"}:
        person = "jinsoo" if task_id.endswith("/054") else "santiago"
        _update_where(expected, "project_tasks", lambda row: row["assigned_to_email"].lower() == EMAILS[person] and row["list_name"] == "In Progress", "list_name", "Backlog")
    elif task_id in {"project_management/072", "project_management/073", "project_management/078"}:
        source, destination = {"project_management/072": ("nia", "olga"), "project_management/073": ("anaya", "nia"), "project_management/078": ("fatima", "kofi")}[task_id]
        candidates = [row for row in _rows(pre, "project_tasks") if row["assigned_to_email"].lower() == EMAILS[source] and row["list_name"] != "Completed"]
        target = min(candidates, key=lambda row: (row["due_date"], row["task_id"]))
        expected["project_tasks"]["seed"][target["task_id"]]["assigned_to_email"] = EMAILS[destination]
    else:
        raise ValueError("unknown task")
    return expected


def _canonical_value(value: Any, field: str | None = None) -> Any:
    if isinstance(value, dict):
        if value.get("$type") == "Timestamp" and set(value) == {"$type", "value"}:
            return _canonical_value(value.get("value"), field)
        return {key: _canonical_value(item, key) for key, item in value.items()}
    if isinstance(value, list):
        return [_canonical_value(item, field) for item in value]
    if isinstance(value, str):
        if field in EMAIL_FIELDS:
            return value.lower()
        if field == "duration":
            return str(int(value)) if value.isdigit() else value
        if field == "body":
            return value.replace("\\n", "\n").strip()
        if field in TRIMMED_FIELDS:
            return value.strip()
        if field == "status":
            return STATUS.get(value.lower(), value)
        if field == "list_name":
            return LIST.get(value.lower(), value)
        if field == "board":
            return BOARD.get(value.lower().replace("-", " "), value)
    return value


def _canonical_state(state: dict) -> dict:
    result = _canonical_value(copy.deepcopy(state))
    for domain, id_field in ID_FIELDS.items():
        table = result.get(domain)
        if not isinstance(table, dict):
            continue
        new = table.get("new")
        if isinstance(new, list):
            cleaned = []
            for row in new:
                if isinstance(row, dict):
                    row = dict(row)
                    row.pop(id_field, None)
                cleaned.append(row)
            table["new"] = sorted(cleaned, key=lambda row: json.dumps(row, sort_keys=True, default=str))
    plots = result.get("plots_data", {}).get("file_paths")
    if isinstance(plots, list):
        result["plots_data"]["file_paths"] = sorted(plots)
    return result


def _email_semantics(task_id: str, pre: dict, post: dict) -> bool:
    pre_base, post_base = copy.deepcopy(pre), copy.deepcopy(post)
    before_rows = pre_base["emails"]["new"]
    pre_base["emails"]["new"] = []
    post_base["emails"]["new"] = []
    if _canonical_state(pre_base) != _canonical_state(post_base):
        return False
    before = Counter(json.dumps(row, sort_keys=True) for row in _canonical_state({"emails": {"new": before_rows}})["emails"]["new"])
    after_rows = post["emails"]["new"]
    after = Counter(json.dumps(row, sort_keys=True) for row in _canonical_state({"emails": {"new": after_rows}})["emails"]["new"])
    if any(after[key] < count for key, count in before.items()):
        return False
    remaining = after - before
    additions = []
    for row in after_rows:
        key = json.dumps(_canonical_state({"emails": {"new": [row]}})["emails"]["new"][0], sort_keys=True)
        if remaining[key]:
            additions.append(row)
            remaining[key] -= 1

    direct = {
        "email/028": [(EMAILS["dmitri"], "Update on Product Launch Analysis", "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam", False)],
    }
    reply_sources = {"email/037": (EMAILS["raj"], "Update on IT Systems Update Briefing", "Thanks for the update - I will get back to you tomorrow."),
                     "email/082": (EMAILS["chenwei"], None, "Got it, thank you!"),
                     "email/086": (EMAILS["amir"], None, "Got it, thank you!")}
    if task_id in reply_sources:
        sender, subject, body = reply_sources[task_id]
        source = _latest(_email_filter(pre, sender=sender, subject=subject))
        direct[task_id] = [(source["sender/recipient"].lower(), source["subject"], body, True)]
    forward_specs = {
        "email/049": [("nia", "Update on introductory call", "2023-11-20", "2023-11-26", False, ["carlos"])],
        "email/054": [(None, "Task Update on Add animation to form submission button", None, None, True, ["raj"])],
        "email/056": [(None, "Task Update on Design logo for blog", None, None, True, ["yuki"])],
        "email/068": [("akira", None, None, None, True, ["anaya"])],
        "email/069": [("olga", None, None, None, True, ["raj"])],
        "email/072": [(None, "Update on IT Systems Update Briefing", None, None, True, ["dmitri", "yuki"])],
    }
    forced_native = {"email/068"}
    specifications = []
    native_only = task_id in forced_native
    if task_id in direct:
        specifications = [("direct",) + spec for spec in direct[task_id]]
    elif task_id in forward_specs:
        for sender, subject, start, end, latest, recipients in forward_specs[task_id]:
            matches = _email_filter(pre, EMAILS.get(sender) if sender else None, subject, start, end)
            selected = [_latest(matches)] if latest else sorted(matches, key=lambda row: (row["sent_datetime"], row["email_id"]))
            for source in selected:
                for recipient in recipients:
                    specifications.append(("forward", source, EMAILS[recipient]))
    else:
        return False
    if len(additions) != len(specifications):
        return False
    unmatched = list(additions)
    for spec in specifications:
        found = None
        for index, row in enumerate(unmatched):
            if not isinstance(row, dict) or set(row) - {"email_id", "inbox/outbox", "sender/recipient", "subject", "sent_datetime", "body"}:
                continue
            if row.get("inbox/outbox") != "outbox" or _timestamp_text(row.get("sent_datetime")) != NOW:
                continue
            recipient = str(row.get("sender/recipient", "")).lower()
            subject = str(row.get("subject", "")).strip()
            body = _body(row.get("body"))
            if spec[0] == "direct":
                _, wanted_recipient, wanted_subject, wanted_body, is_reply = spec
                valid_subjects = {wanted_subject.strip()}
                if is_reply:
                    valid_subjects.add("Re: " + wanted_subject.strip())
                valid = recipient == wanted_recipient and subject in valid_subjects and body == _body(wanted_body)
                if native_only and body != _body(wanted_body):
                    continue
            else:
                _, source, wanted_recipient = spec
                original_subject = source["subject"].strip()
                valid_subject = subject.lower() in {"fw: " + original_subject.lower(), "fwd: " + original_subject.lower()}
                valid = recipient == wanted_recipient and valid_subject and _body(source["body"]) in body
                if native_only and body != _body(source["body"]):
                    continue
            if valid:
                found = index
                break
        if found is None:
            return False
        unmatched.pop(found)
    return not unmatched


def _timestamp_text(value: Any) -> str:
    if isinstance(value, dict):
        value = value.get("value", "")
    return str(value)


def _body(value: Any) -> str:
    return str(value).replace("\\n", "\n").strip()


def _has_write_evidence(pre: dict, expected: dict, trace: Any) -> bool:
    if not isinstance(trace, list):
        return False
    entries = [entry for entry in trace if isinstance(entry, dict) and entry.get("ok") is True]
    successful = {entry.get("tool") for entry in entries}
    for domain, tools in WRITE_TOOLS.items():
        before = _canonical_state({domain: pre.get(domain)})[domain]
        after = _canonical_state({domain: expected.get(domain)})[domain]
        if before != after:
            if not successful.intersection(tools):
                return False
    operation_groups = {
        "calendar_events": ({"calendar.create_event"}, {"calendar.delete_event"}),
        "crm_data": ({"customer_relationship_manager.add_customer"}, {"customer_relationship_manager.delete_customer"}),
        "emails": ({"email.send_email", "email.reply_email", "email.forward_email"}, {"email.delete_email"}),
        "project_tasks": ({"project_management.create_task"}, {"project_management.delete_task"}),
        "plots_data": ({"analytics.create_plot"}, set()),
    }
    for domain, (creates, deletes) in operation_groups.items():
        create_count = sum(entry.get("tool") in creates for entry in entries)
        delete_count = sum(entry.get("tool") in deletes for entry in entries)
        if domain == "plots_data":
            added = len(expected.get(domain, {}).get("file_paths", [])) - len(pre.get(domain, {}).get("file_paths", []))
            removed = 0
        else:
            added = len(expected.get(domain, {}).get("new", [])) - len(pre.get(domain, {}).get("new", []))
            removed = len(pre.get(domain, {}).get("seed", {})) - len(expected.get(domain, {}).get("seed", {}))
        if create_count != added or delete_count != removed:
            return False
    return True


def verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL":
    try:
        if not isinstance(task_id, str) or not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        email_creation = task_id in {"email/028", "email/037", "email/049", "email/054", "email/056", "email/068", "email/069", "email/072", "email/082", "email/086"}
        expected = None if email_creation else _expected_state(task_id, pre)
        if not _has_write_evidence(pre, post, trace):
            return "FAIL"
        if email_creation:
            return "PASS" if _email_semantics(task_id, pre, post) else "FAIL"
        return "PASS" if _canonical_state(expected) == _canonical_state(post) else "FAIL"
    except Exception:
        return "FAIL"
