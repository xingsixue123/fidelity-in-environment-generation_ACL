"""Deterministic end-state verifier for the workplace tool-use tasks."""

from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timedelta
from difflib import SequenceMatcher
import re


NOW = datetime(2023, 11, 30)
TABLES = ("emails", "calendar_events", "crm_data", "project_tasks")
EMAIL = {
    "nia": "nia.johnson@atlas.com",
    "nadia": "nadia.moreau@atlas.com",
    "raj": "raj.patel@atlas.com",
    "carlos": "carlos.rodriguez@atlas.com",
    "yuki": "yuki.tanaka@atlas.com",
    "anaya": "anaya.patel@atlas.com",
    "akira": "akira.sato@atlas.com",
    "olga": "olga.petrova@atlas.com",
    "chenwei": "chenwei.zhang@atlas.com",
    "amir": "amir.ali@atlas.com",
    "dmitri": "dmitri.ivanov@atlas.com",
    "sofia": "sofia.santos@atlas.com",
    "fatima": "fatima.khan@atlas.com",
    "kofi": "kofi.mensah@atlas.com",
    "jinsoo": "jinsoo.kim@atlas.com",
    "nina": "nia.johnson@atlas.com",
    "lena": "lena.schmidt@atlas.com",
    "luis": "luis.ortiz@atlas.com",
    "santiago": "santiago.martinez@atlas.com",
    "leila": "leila.azizi@atlas.com",
    "quinn": "sofia.santos@atlas.com",
}
ID_FIELD = {
    "emails": "email_id",
    "calendar_events": "event_id",
    "crm_data": "customer_id",
    "project_tasks": "task_id",
}


def _rows(pre, table):
    return list(pre[table]["seed"].values())


def _empty_expectation():
    return {
        table: {"delete": set(), "update": {}, "add": []}
        for table in TABLES
    }


def _delete(exp, table, ids):
    exp[table]["delete"].update(ids)


def _update(exp, table, row_id, field, value):
    exp[table]["update"].setdefault(row_id, {})[field] = value


def _text(value):
    return ("text", value)


def _event(name, participant, start, duration="30", name_exact=True):
    return {
        "event_name": name if name_exact else _text(name),
        "participant_email": participant,
        "event_start": start,
        "duration": duration,
    }


def _task(name, assignee, due, board="Front end"):
    due_values = ("choice", ("2023-12-01", "2023-12-08")) if due == "next Friday" else due
    return {
        "task_name": _text(name),
        "assigned_to_email": assignee,
        "list_name": "Backlog",
        "due_date": due_values,
        "board": board,
    }


def _email(recipient, subject, body):
    return {"kind": "send", "recipient": recipient, "subject": subject, "body": body}


def _reply(source, body):
    return {"kind": "reply", "source": deepcopy(source), "body": body}


def _forward(source, recipient):
    return {"kind": "forward", "source": deepcopy(source), "recipient": recipient}


def _latest(rows):
    return max(rows, key=lambda row: (row["sent_datetime"], row["email_id"]))


def _first_free(pre, day="2023-12-01", minutes=30):
    start = datetime.fromisoformat(day + " 09:00:00")
    close = datetime.fromisoformat(day + " 18:00:00")
    intervals = []
    for row in _rows(pre, "calendar_events"):
        begin = datetime.strptime(row["event_start"], "%Y-%m-%d %H:%M:%S")
        finish = begin + timedelta(minutes=int(row["duration"]))
        if begin.date() == start.date() or finish.date() == start.date():
            intervals.append((begin, finish))
    intervals.sort()
    candidate = start
    for begin, finish in intervals:
        if candidate + timedelta(minutes=minutes) <= begin:
            break
        if candidate < finish:
            candidate = finish
    if candidate + timedelta(minutes=minutes) > close:
        return None
    return candidate.strftime("%Y-%m-%d %H:%M:%S")


def _met_recently(pre, address, days):
    cutoff = NOW - timedelta(days=days)
    return any(
        row["participant_email"] == address
        and cutoff < datetime.strptime(row["event_start"], "%Y-%m-%d %H:%M:%S") < NOW
        for row in _rows(pre, "calendar_events")
    )


def _overdue(pre, address):
    return any(
        row["assigned_to_email"] == address
        and row["list_name"] != "Completed"
        and row["due_date"] < "2023-11-30"
        for row in _rows(pre, "project_tasks")
    )


def _expect(task_id, pre):
    exp = _empty_expectation()
    events = _rows(pre, "calendar_events")
    emails = _rows(pre, "emails")
    customers = _rows(pre, "crm_data")
    tasks = _rows(pre, "project_tasks")

    def by_name(name):
        return [row for row in customers if row["customer_name"] == name]

    def event_filter(*, day=None, name=None, participant=None, future=False):
        found = events
        if day is not None:
            found = [row for row in found if row["event_start"].startswith(day + " ")]
        if name is not None:
            found = [row for row in found if row["event_name"].casefold() == name.casefold()]
        if participant is not None:
            found = [row for row in found if row["participant_email"] == participant]
        if future:
            found = [row for row in found if row["event_start"] > "2023-11-30 00:00:00"]
        return sorted(found, key=lambda row: (row["event_start"], row["event_id"]))

    def inbox_from(address):
        return [
            row for row in emails
            if row["inbox/outbox"] == "inbox" and row["sender/recipient"] == address
        ]

    def update_customers(selected, field, value):
        for row in selected:
            _update(exp, "crm_data", row["customer_id"], field, value)

    def update_tasks(selected, field, value):
        for row in selected:
            _update(exp, "project_tasks", row["task_id"], field, value)

    if task_id == "calendar/001":
        found = event_filter(day="2023-12-13")
        if found:
            _delete(exp, "calendar_events", [found[0]["event_id"]])
    elif task_id == "calendar/016":
        found = event_filter(day="2023-12-08")
        if found:
            _update(exp, "calendar_events", found[-1]["event_id"], "event_name", _text("feedback discussion"))
    elif task_id == "calendar/021":
        found = event_filter(day="2023-12-04", participant=EMAIL["yuki"])
        if found:
            start = datetime.strptime(found[0]["event_start"], "%Y-%m-%d %H:%M:%S") + timedelta(minutes=90)
            _update(exp, "calendar_events", found[0]["event_id"], "event_start", start.strftime("%Y-%m-%d %H:%M:%S"))
    elif task_id in {"calendar/030", "calendar/038", "calendar/039"}:
        names = {
            "calendar/030": "Year-End Performance Assessment",
            "calendar/038": "Quarterly Sales Review",
            "calendar/039": "team evaluation",
        }
        found = event_filter(name=names[task_id], future=True)
        if found:
            _delete(exp, "calendar_events", [found[0]["event_id"]])
    elif task_id in {"calendar/060", "calendar/064", "calendar/069"}:
        person = {"calendar/060": "sofia", "calendar/064": "amir", "calendar/069": "carlos"}[task_id]
        days = {"calendar/060": 3, "calendar/064": 4, "calendar/069": 7}[task_id]
        if not _met_recently(pre, EMAIL[person], days):
            name = ("any", None) if task_id == "calendar/060" else "catch-up"
            exp["calendar_events"]["add"].append(
                _event(name, EMAIL[person], _first_free(pre), name_exact=True)
            )
    elif task_id == "calendar/071":
        found = [row for row in event_filter(day="2023-12-01") if row["event_start"][11:] < "12:00:00"]
        _delete(exp, "calendar_events", [row["event_id"] for row in found])
    elif task_id == "calendar/078":
        found = [row for row in event_filter(day="2023-12-05") if row["event_start"][11:] >= "15:00:00"]
        _delete(exp, "calendar_events", [row["event_id"] for row in found])
    elif task_id == "calendar/093":
        found = event_filter(name="Health & Wellness Expo", future=True)
        _delete(exp, "calendar_events", [row["event_id"] for row in found])

    elif task_id in {
        "customer_relationship_manager/004", "customer_relationship_manager/008",
        "customer_relationship_manager/009",
    }:
        name, status = {
            "customer_relationship_manager/004": ("Quinn Harris", "Won"),
            "customer_relationship_manager/008": ("Jordan Jones", "Won"),
            "customer_relationship_manager/009": ("Jamie Davis", "Lead"),
        }[task_id]
        update_customers(by_name(name), "status", status)
    elif task_id == "customer_relationship_manager/019":
        _delete(exp, "crm_data", [row["customer_id"] for row in by_name("Jaden White")])
    elif task_id == "customer_relationship_manager/039":
        update_customers(by_name("Jamie Martin"), "assigned_to_email", EMAIL["sofia"])
    elif task_id in {"customer_relationship_manager/042", "customer_relationship_manager/047"}:
        source, product, destination = (
            (EMAIL["nadia"], "Training", EMAIL["lena"])
            if task_id.endswith("/042") else (EMAIL["lena"], "Services", EMAIL["sofia"])
        )
        selected = [row for row in customers if row["assigned_to_email"] == source and row["status"] == "Lead" and row["product_interest"] == product]
        update_customers(selected, "assigned_to_email", destination)
    elif task_id == "customer_relationship_manager/052":
        selected = [row for row in customers if row["assigned_to_email"] == EMAIL["nadia"] and row["product_interest"] == "Consulting" and row["status"] in {"Qualified", "Proposal"}]
        update_customers(selected, "assigned_to_email", EMAIL["raj"])
    elif task_id == "customer_relationship_manager/063":
        selected = [row for row in customers if row["assigned_to_email"] == EMAIL["lena"] and row["status"] == "Qualified" and row["product_interest"] == "Hardware"]
        _delete(exp, "crm_data", [row["customer_id"] for row in selected])
    elif task_id in {
        "customer_relationship_manager/071", "customer_relationship_manager/077",
        "customer_relationship_manager/078",
    }:
        product = "Hardware" if task_id.endswith("/078") else "Software"
        cutoff = "2023-10-26" if product == "Hardware" else "2023-10-19"
        selected = [row for row in customers if row["status"] == "Proposal" and row["product_interest"] == product and row["last_contact_date"] < cutoff]
        update_customers(selected, "status", "Lost")

    elif task_id in {"email/014", "email/017"}:
        address = EMAIL["nia"] if task_id.endswith("/014") else EMAIL["nadia"]
        selected = [row for row in inbox_from(address) if row["sent_datetime"] >= "2023-11-26 00:00:00"]
        _delete(exp, "emails", [row["email_id"] for row in selected])
    elif task_id == "email/028":
        body = "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam"
        exp["emails"]["add"].append(_email(EMAIL["dmitri"], "Update on Product Launch Analysis", body))
    elif task_id == "email/037":
        found = [row for row in inbox_from(EMAIL["raj"]) if row["subject"].casefold() == "Update on IT Systems Update Briefing".casefold()]
        if found:
            exp["emails"]["add"].append(_reply(_latest(found), "Thanks for the update - I will get back to you tomorrow."))
    elif task_id == "email/049":
        found = [row for row in inbox_from(EMAIL["nia"]) if "2023-11-20" <= row["sent_datetime"][:10] <= "2023-11-26" and row["subject"].casefold() == "update on introductory call"]
        for row in found:
            exp["emails"]["add"].append(_forward(row, EMAIL["carlos"]))
    elif task_id in {"email/054", "email/056", "email/072"}:
        if task_id == "email/054":
            subject, recipient = "Task Update on Add animation to form submission button", EMAIL["raj"]
        elif task_id == "email/056":
            subject, recipient = "Task Update on Design logo for blog", EMAIL["yuki"]
        else:
            subject, recipient = "Update on IT Systems Update Briefing", None
        found = [row for row in emails if row["subject"].casefold() == subject.casefold()]
        if found:
            source = _latest(found)
            recipients = [EMAIL["dmitri"], EMAIL["yuki"]] if recipient is None else [recipient]
            for target in recipients:
                exp["emails"]["add"].append(_forward(source, target))
    elif task_id in {"email/068", "email/069"}:
        person, recipient = ("akira", "anaya") if task_id.endswith("/068") else ("olga", "raj")
        found = inbox_from(EMAIL[person])
        if found:
            exp["emails"]["add"].append(_forward(_latest(found), EMAIL[recipient]))
    elif task_id in {"email/082", "email/086"}:
        person = "chenwei" if task_id.endswith("/082") else "amir"
        found = inbox_from(EMAIL[person])
        if found:
            exp["emails"]["add"].append(_reply(_latest(found), "Got it, thank you!"))

    elif task_id == "multi_domain/020":
        found = [row for row in emails if row["sent_datetime"].startswith("2023-10-19 ") and row["subject"].casefold() == "update on supply chain enhancement workshop"]
        if found:
            source = _latest(found)
            exp["calendar_events"]["add"].append(_event("Update on Supply Chain Enhancement Workshop", source["sender/recipient"], "2023-12-11 12:00:00", "90"))
    elif task_id == "multi_domain/044":
        found = [row for row in inbox_from(EMAIL["yuki"]) if row["sent_datetime"] >= "2023-11-28 00:00:00"]
        if not found:
            exp["calendar_events"]["add"].append(_event("Catch up with yuki", EMAIL["yuki"], "2023-12-01 15:30:00"))
    elif task_id in {"multi_domain/051", "multi_domain/056"}:
        person = "fatima" if task_id.endswith("/051") else "yuki"
        meetings = [datetime.strptime(row["event_start"], "%Y-%m-%d %H:%M:%S") for row in events if row["participant_email"] == EMAIL[person] and row["event_start"] < "2023-11-30 00:00:00"]
        if not meetings or NOW - max(meetings) > timedelta(days=10):
            exp["emails"]["add"].append(_email(EMAIL[person], "Catch up soon?", "We haven't caught up in a while - can you send some availability over next week?"))
    elif task_id == "multi_domain/071":
        if _overdue(pre, EMAIL["kofi"]):
            exp["emails"]["add"].append(_email(EMAIL["kofi"], "Overdue tasks", "You have a few overdue tasks - can you update me on them?"))
        else:
            exp["emails"]["add"].append(_email(EMAIL["kofi"], "Good work this sprint", "Nice work keeping on top of your tasks this sprint!"))
    elif task_id in {"multi_domain/084", "multi_domain/089"}:
        person = "olga" if task_id.endswith("/084") else "carlos"
        if _overdue(pre, EMAIL[person]):
            exp["calendar_events"]["add"].append(_event("Catch up on overdue tasks", EMAIL[person], _first_free(pre)))
    elif task_id == "multi_domain/096":
        exp["emails"]["add"].append(_email(EMAIL["jinsoo"], "Update on average session duration", "I noticed average session duration was less than 41 - can you update me?"))
    elif task_id == "multi_domain/109":
        exp["calendar_events"]["add"].append(_event("Discuss engaged users", EMAIL["nadia"], _first_free(pre)))
    elif task_id in {"multi_domain/120", "multi_domain/121"}:
        counts = {}
        for row in tasks:
            if row["board"] == "Front end" and row["list_name"] == "Completed":
                counts[row["assigned_to_email"]] = counts.get(row["assigned_to_email"], 0) + 1
        assignee = max(sorted(counts), key=counts.get) if counts else None
        exp["project_tasks"]["add"].append(_task("Improve average session duration", assignee, "next Friday"))
    elif task_id == "multi_domain/201":
        exp["project_tasks"]["add"].append(_task("Improve total visits", EMAIL["kofi"], "next Friday"))
        exp["calendar_events"]["add"].append(_event("Discuss total visits", EMAIL["kofi"], _first_free(pre)))

    elif task_id in {"project_management/012", "project_management/019"}:
        name, person, due = (
            ("Create wireframe for dashboard", EMAIL["jinsoo"], "2023-12-04")
            if task_id.endswith("/012") else
            ("Fix bug in user authentication module", EMAIL["yuki"], "2023-12-06")
        )
        exp["project_tasks"]["add"].append(_task(name, person, due))
    elif task_id in {"project_management/033", "project_management/034", "project_management/035"}:
        person = EMAIL["luis"] if task_id.endswith("/034") else EMAIL["fatima"]
        update_tasks([row for row in tasks if row["assigned_to_email"] == person and row["list_name"] == "In Review"], "list_name", "Completed")
    elif task_id in {"project_management/045", "project_management/048"}:
        source, destination = (EMAIL["santiago"], EMAIL["leila"]) if task_id.endswith("/045") else (EMAIL["chenwei"], EMAIL["yuki"])
        update_tasks([row for row in tasks if row["assigned_to_email"] == source and row["list_name"] == "In Progress"], "assigned_to_email", destination)
    elif task_id in {"project_management/054", "project_management/058"}:
        person = EMAIL["jinsoo"] if task_id.endswith("/054") else EMAIL["santiago"]
        update_tasks([row for row in tasks if row["assigned_to_email"] == person and row["list_name"] == "In Progress"], "list_name", "Backlog")
    elif task_id in {"project_management/072", "project_management/073", "project_management/078"}:
        source, destination = {
            "project_management/072": (EMAIL["nia"], EMAIL["olga"]),
            "project_management/073": (EMAIL["anaya"], EMAIL["nia"]),
            "project_management/078": (EMAIL["fatima"], EMAIL["kofi"]),
        }[task_id]
        found = sorted([row for row in tasks if row["assigned_to_email"] == source], key=lambda row: (row["due_date"], row["task_id"]))
        if found:
            _update(exp, "project_tasks", found[0]["task_id"], "assigned_to_email", destination)
    else:
        return None
    return exp


def _match(actual, wanted):
    if isinstance(wanted, tuple):
        kind, value = wanted
        if kind == "text":
            return isinstance(actual, str) and actual.strip().casefold() == value.strip().casefold()
        if kind == "choice":
            return actual in value
        if kind == "any":
            return True
    return actual == wanted


def _timestamp_ok(value):
    return value == "2023-11-30 00:00:00" or value == {"$type": "Timestamp", "value": "2023-11-30 00:00:00"}


def _base_email_ok(row, spec):
    return (
        row.get("inbox/outbox") == "outbox"
        and row.get("sender/recipient") == spec["recipient"] if spec["kind"] != "reply"
        else row.get("inbox/outbox") == "outbox" and row.get("sender/recipient") == spec["source"]["sender/recipient"]
    ) and _timestamp_ok(row.get("sent_datetime"))


def _prefixed_subject(actual, original, prefixes):
    if not isinstance(actual, str):
        return False
    subject = actual.strip()
    pattern = r"^(?:(?:" + "|".join(prefixes) + r"):\s*)*"
    match = re.match(pattern, subject, flags=re.IGNORECASE)
    return match is not None and subject[match.end():].strip().casefold() == original.strip().casefold()


def _cover_ok(cover, emails):
    cover = cover.strip()
    if len(cover) < 40:
        return True
    normalized = " ".join(cover.split()).casefold()
    for row in emails:
        other = row.get("body", "")
        if not isinstance(other, str) or len(other.strip()) < 40:
            continue
        candidate = " ".join(other.split()).casefold()
        if normalized == candidate or SequenceMatcher(None, normalized, candidate).ratio() >= 0.88:
            return False
    return True


def _email_match(row, spec, original_emails):
    if not isinstance(row, dict) or not _base_email_ok(row, spec):
        return False
    source = spec.get("source")
    if spec["kind"] == "send":
        subject, body = row.get("subject"), row.get("body")
        return (
            isinstance(subject, str) and isinstance(body, str)
            and subject.strip() == spec["subject"].strip()
            and body.strip() == spec["body"].strip()
        )
    if spec["kind"] == "reply":
        body = row.get("body")
        return (
            _prefixed_subject(row.get("subject"), source["subject"], ("re",))
            and isinstance(body, str) and body.strip() == spec["body"].strip()
        )
    if not _prefixed_subject(row.get("subject"), source["subject"], ("fw", "fwd")):
        return False
    body = row.get("body")
    original = source["body"]
    if not isinstance(body, str) or original not in body:
        return False
    cover = body.replace(original, "", 1)
    return _cover_ok(cover, original_emails)


def _row_match(row, spec, table, original_emails):
    if not isinstance(row, dict):
        return False
    if table == "emails":
        return _email_match(row, spec, original_emails)
    return all(_match(row.get(field), wanted) for field, wanted in spec.items())


def _additions_match(actual, specs, table, original_emails):
    if len(actual) != len(specs):
        return False
    used = [False] * len(actual)

    def assign(index):
        if index == len(specs):
            return True
        for position, row in enumerate(actual):
            if not used[position] and _row_match(row, specs[index], table, original_emails):
                used[position] = True
                if assign(index + 1):
                    return True
                used[position] = False
        return False

    return assign(0)


def _table_ok(pre, post, table, rule, recreated_ids):
    before = pre[table]
    after = post[table]
    id_field = ID_FIELD[table]
    if not isinstance(after, dict) or set(after) != set(before):
        return False
    if after.get("columns") != before.get("columns") or not isinstance(after.get("seed"), dict) or not isinstance(after.get("new"), list):
        return False
    seed_before = before["seed"]
    seed_after = after["seed"]
    expected_columns = set(before["columns"])
    for row_id, original in seed_before.items():
        present = row_id in seed_after
        if row_id in rule["delete"] and row_id in recreated_ids:
            present = False
        if present == (row_id in rule["delete"]):
            return False
        if not present:
            continue
        row = seed_after[row_id]
        if not isinstance(row, dict) or set(row) != expected_columns or row.get(id_field) != row_id:
            return False
        changes = rule["update"].get(row_id, {})
        for field in expected_columns:
            if field in changes:
                if not _match(row.get(field), changes[field]):
                    return False
            elif row.get(field) != original.get(field):
                return False
    additions = list(after["new"])
    for row_id, row in seed_after.items():
        if row_id not in seed_before or (row_id in rule["delete"] and row_id in recreated_ids):
            if not isinstance(row, dict) or set(row) != expected_columns or row.get(id_field) != row_id:
                return False
            added = dict(row)
            added.pop(id_field, None)
            additions.append(added)
    for row in additions:
        if not isinstance(row, dict) or not set(row).issubset(expected_columns - {id_field}):
            return False
        if set(row) != expected_columns - {id_field}:
            return False
    return _additions_match(additions, rule["add"], table, _rows(pre, "emails"))


def _trace_ok(pre, trace, exp):
    if not isinstance(trace, list):
        return False
    deletes = {
        "email.delete_email": ("emails", "email_id"),
        "calendar.delete_event": ("calendar_events", "event_id"),
        "customer_relationship_manager.delete_customer": ("crm_data", "customer_id"),
        "project_management.delete_task": ("project_tasks", "task_id"),
    }
    sends = 0
    for entry in trace:
        if not isinstance(entry, dict):
            return False
        tool = entry.get("tool")
        args = entry.get("args")
        if not isinstance(tool, str) or not isinstance(args, dict) or not isinstance(entry.get("ok"), bool):
            return False
        if not entry["ok"]:
            continue
        if tool in {"email.send_email", "email.reply_email", "email.forward_email"}:
            sends += 1
        if tool in deletes:
            table, argument = deletes[tool]
            row_id = args.get(argument)
            if row_id in pre[table]["seed"] and row_id not in exp[table]["delete"]:
                return False
    return sends <= len(exp["emails"]["add"])


def _recreated_ids(trace, table):
    tools = {
        "calendar_events": "calendar.create_event",
        "crm_data": "customer_relationship_manager.add_customer",
        "project_tasks": "project_management.create_task",
    }
    tool = tools.get(table)
    if tool is None:
        return set()
    return {
        entry.get("result") for entry in trace
        if entry.get("ok") is True and entry.get("tool") == tool
        and isinstance(entry.get("result"), str)
    }


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return "PASS" or "FAIL" for one completed workplace episode."""
    try:
        if not isinstance(task_id, str) or not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        exp = _expect(task_id, pre)
        if exp is None or set(post) != set(pre) or not _trace_ok(pre, trace, exp):
            return "FAIL"
        for key in pre:
            if key not in TABLES and post.get(key) != pre[key]:
                return "FAIL"
        for table in TABLES:
            if not _table_ok(pre, post, table, exp[table], _recreated_ids(trace, table)):
                return "FAIL"
        return "PASS"
    except Exception:
        return "FAIL"
