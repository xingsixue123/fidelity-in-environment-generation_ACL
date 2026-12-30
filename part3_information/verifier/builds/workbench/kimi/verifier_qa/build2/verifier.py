"""Deterministic, state-based verifier for the workplace task set."""

from __future__ import annotations

from datetime import datetime, timedelta
from difflib import SequenceMatcher
import re


NOW = datetime(2023, 11, 30, 0, 0, 0)
TIMESTAMP = {"$type": "Timestamp", "value": "2023-11-30 00:00:00"}
ID_FIELD = {
    "calendar_events": "event_id",
    "crm_data": "customer_id",
    "emails": "email_id",
    "project_tasks": "task_id",
}
DELETE_TOOL = {
    "calendar.delete_event": "calendar_events",
    "customer_relationship_manager.delete_customer": "crm_data",
    "email.delete_email": "emails",
    "project_management.delete_task": "project_tasks",
}
DELETE_ARGUMENT = {
    "calendar_events": "event_id",
    "crm_data": "customer_id",
    "emails": "email_id",
    "project_tasks": "task_id",
}
SEND_TOOLS = {"email.send_email", "email.reply_email", "email.forward_email"}


class _Quoted:
    def __init__(self, text: str):
        self.text = text


class _Folded:
    def __init__(self, text: str):
        self.text = text


class _Choices:
    def __init__(self, *values: str):
        self.values = values


class _EmailSpec:
    def __init__(self, kind: str, recipient: str, *, subject: str = "",
                 body: str = "", source: dict | None = None):
        self.kind = kind
        self.recipient = recipient
        self.subject = subject
        self.body = body
        self.source = source


class _Expectation:
    def __init__(self):
        self.updates = {table: {} for table in ID_FIELD}
        self.deletions = {table: set() for table in ID_FIELD}
        self.creations = {table: [] for table in ID_FIELD}

    def update(self, table: str, row_id: str, field: str, value):
        self.updates[table].setdefault(row_id, {})[field] = value

    def delete(self, table: str, row_id: str):
        self.deletions[table].add(row_id)

    def create(self, table: str, row):
        self.creations[table].append(row)


def _rows(pre: dict, table: str) -> list[dict]:
    return list(pre[table]["seed"].values())


def _latest(rows: list[dict]) -> dict | None:
    return max(rows, key=lambda row: (row["sent_datetime"], row["email_id"])) if rows else None


def _event(rows: list[dict], last: bool = False) -> dict | None:
    if not rows:
        return None
    chooser = max if last else min
    return chooser(rows, key=lambda row: (row["event_start"], row["event_id"]))


def _first_free(pre: dict, day: str, minutes: int = 30) -> str:
    start = datetime.fromisoformat(day + " 09:00:00")
    close = datetime.fromisoformat(day + " 18:00:00")
    meetings = []
    for row in _rows(pre, "calendar_events"):
        if row["event_start"].startswith(day + " "):
            begin = datetime.strptime(row["event_start"], "%Y-%m-%d %H:%M:%S")
            meetings.append((begin, begin + timedelta(minutes=int(row["duration"]))))
    meetings.sort()
    cursor = start
    for begin, end in meetings:
        if end <= cursor:
            continue
        if begin >= cursor + timedelta(minutes=minutes):
            break
        cursor = max(cursor, end)
    if cursor + timedelta(minutes=minutes) > close:
        raise ValueError("no free slot")
    return cursor.strftime("%Y-%m-%d %H:%M:%S")


def _new_event(name: str, email: str, start: str, duration: int) -> dict:
    return {
        "event_name": _Quoted(name),
        "participant_email": email,
        "event_start": start,
        "duration": str(duration),
    }


def _new_task(name, email: str, due) -> dict:
    return {
        "task_name": name,
        "assigned_to_email": email,
        "list_name": "Backlog",
        "due_date": due,
        "board": "Front end",
    }


def _send(recipient: str, subject: str, body: str) -> _EmailSpec:
    return _EmailSpec("send", recipient, subject=subject, body=body)


def _reply(source: dict, body: str) -> _EmailSpec:
    return _EmailSpec("reply", source["sender/recipient"], body=body, source=source)


def _forward(source: dict, recipient: str) -> _EmailSpec:
    return _EmailSpec("forward", recipient, source=source)


def _met_recently(pre: dict, email: str, days: int) -> bool:
    cutoff = NOW - timedelta(days=days)
    for row in _rows(pre, "calendar_events"):
        begin = datetime.strptime(row["event_start"], "%Y-%m-%d %H:%M:%S")
        if row["participant_email"] == email and cutoff < begin < NOW:
            return True
    return False


def _has_overdue(pre: dict, email: str) -> bool:
    return any(
        row["assigned_to_email"] == email
        and row["list_name"] != "Completed"
        and row["due_date"] < "2023-11-30"
        for row in _rows(pre, "project_tasks")
    )


def _build(task_id: str, pre: dict) -> _Expectation | None:
    expected = _Expectation()
    calendar = _rows(pre, "calendar_events")
    emails = _rows(pre, "emails")
    customers = _rows(pre, "crm_data")
    tasks = _rows(pre, "project_tasks")

    if task_id == "calendar/001":
        row = _event([r for r in calendar if r["event_start"].startswith("2023-12-13 ")])
        if row:
            expected.delete("calendar_events", row["event_id"])
        else:
            return None
    elif task_id == "calendar/016":
        row = _event([r for r in calendar if r["event_start"].startswith("2023-12-08 ")], True)
        if row:
            expected.update("calendar_events", row["event_id"], "event_name", _Folded("feedback discussion"))
        else:
            return None
    elif task_id == "calendar/021":
        row = _event([r for r in calendar if r["event_start"].startswith("2023-12-04 ")
                      and r["participant_email"] == "yuki.tanaka@atlas.com"])
        if not row:
            return None
        start = datetime.strptime(row["event_start"], "%Y-%m-%d %H:%M:%S") + timedelta(hours=1.5)
        expected.update("calendar_events", row["event_id"], "event_start", start.strftime("%Y-%m-%d %H:%M:%S"))
    elif task_id in {"calendar/030", "calendar/038", "calendar/039"}:
        name = {
            "calendar/030": "Year-End Performance Assessment",
            "calendar/038": "Quarterly Sales Review",
            "calendar/039": "team evaluation",
        }[task_id]
        row = _event([r for r in calendar if r["event_name"].casefold() == name.casefold()
                      and r["event_start"] > "2023-11-30 00:00:00"])
        if row:
            expected.delete("calendar_events", row["event_id"])
        else:
            return None
    elif task_id == "calendar/060":
        if not _met_recently(pre, "sofia.santos@atlas.com", 3):
            expected.create("calendar_events", _new_event(
                "catch-up", "sofia.santos@atlas.com", _first_free(pre, "2023-12-01"), 30))
    elif task_id in {"calendar/064", "calendar/069"}:
        person = "amir.ali@atlas.com" if task_id.endswith("064") else "carlos.rodriguez@atlas.com"
        days = 4 if task_id.endswith("064") else 7
        if not _met_recently(pre, person, days):
            expected.create("calendar_events", _new_event(
                "catch-up", person, _first_free(pre, "2023-12-01"), 30))
    elif task_id == "calendar/071":
        for row in calendar:
            if "2023-12-01 00:00:00" <= row["event_start"] < "2023-12-01 12:00:00":
                expected.delete("calendar_events", row["event_id"])
    elif task_id == "calendar/078":
        for row in calendar:
            if row["event_start"] > "2023-12-05 15:00:00" and row["event_start"] < "2023-12-06 00:00:00":
                expected.delete("calendar_events", row["event_id"])
    elif task_id == "calendar/093":
        for row in calendar:
            if row["event_name"].casefold() == "health & wellness expo" and row["event_start"] > "2023-11-30 00:00:00":
                expected.delete("calendar_events", row["event_id"])

    elif task_id in {
        "customer_relationship_manager/004", "customer_relationship_manager/008",
        "customer_relationship_manager/009", "customer_relationship_manager/019",
        "customer_relationship_manager/039",
    }:
        name = {
            "customer_relationship_manager/004": "Quinn Harris",
            "customer_relationship_manager/008": "Jordan Jones",
            "customer_relationship_manager/009": "Jamie Davis",
            "customer_relationship_manager/019": "Jaden White",
            "customer_relationship_manager/039": "Jamie Martin",
        }[task_id]
        matches = [r for r in customers if r["customer_name"].casefold() == name.casefold()]
        if len(matches) != 1:
            return None
        row = matches[0]
        if task_id.endswith("/019"):
            expected.delete("crm_data", row["customer_id"])
        elif task_id.endswith("/039"):
            expected.update("crm_data", row["customer_id"], "assigned_to_email", "sofia.santos@atlas.com")
        else:
            status = "Lead" if task_id.endswith("/009") else "Won"
            expected.update("crm_data", row["customer_id"], "status", status)
    elif task_id == "customer_relationship_manager/042":
        for row in customers:
            if (row["assigned_to_email"] == "nadia.moreau@atlas.com" and row["status"] == "Lead"
                    and row["product_interest"] == "Training"):
                expected.update("crm_data", row["customer_id"], "assigned_to_email", "lena.schmidt@atlas.com")
    elif task_id == "customer_relationship_manager/047":
        for row in customers:
            if (row["assigned_to_email"] == "lena.schmidt@atlas.com" and row["status"] == "Lead"
                    and row["product_interest"] == "Services"):
                expected.update("crm_data", row["customer_id"], "assigned_to_email", "sofia.santos@atlas.com")
    elif task_id == "customer_relationship_manager/052":
        for row in customers:
            if (row["assigned_to_email"] == "nadia.moreau@atlas.com"
                    and row["product_interest"] == "Consulting"
                    and row["status"] in {"Qualified", "Proposal"}):
                expected.update("crm_data", row["customer_id"], "assigned_to_email", "raj.patel@atlas.com")
    elif task_id == "customer_relationship_manager/063":
        for row in customers:
            if (row["assigned_to_email"] == "lena.schmidt@atlas.com"
                    and row["product_interest"] == "Hardware" and row["status"] == "Qualified"):
                expected.delete("crm_data", row["customer_id"])
    elif task_id in {"customer_relationship_manager/071", "customer_relationship_manager/077"}:
        for row in customers:
            if (row["status"] == "Proposal" and row["product_interest"] == "Software"
                    and row["last_contact_date"] <= "2023-10-19"):
                expected.update("crm_data", row["customer_id"], "status", "Lost")
    elif task_id == "customer_relationship_manager/078":
        for row in customers:
            if (row["status"] == "Proposal" and row["product_interest"] == "Hardware"
                    and row["last_contact_date"] <= "2023-10-26"):
                expected.update("crm_data", row["customer_id"], "status", "Lost")

    elif task_id in {"email/014", "email/017"}:
        sender = "nia.johnson@atlas.com" if task_id.endswith("014") else "nadia.moreau@atlas.com"
        for row in emails:
            if (row["inbox/outbox"] == "inbox" and row["sender/recipient"] == sender
                    and "2023-11-26 00:00:00" <= row["sent_datetime"] < "2023-11-30 00:00:00"):
                expected.delete("emails", row["email_id"])
    elif task_id == "email/028":
        expected.create("emails", _send(
            "dmitri.ivanov@atlas.com", "Update on Product Launch Analysis",
            "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam"))
    elif task_id == "email/037":
        source = _latest([r for r in emails if r["inbox/outbox"] == "inbox"
                          and r["sender/recipient"] == "raj.patel@atlas.com"
                          and r["subject"].casefold() == "update on it systems update briefing"])
        if source:
            expected.create("emails", _reply(source, "Thanks for the update - I will get back to you tomorrow."))
        else:
            return None
    elif task_id == "email/049":
        sources = [r for r in emails if r["inbox/outbox"] == "inbox"
                   and r["sender/recipient"] == "nia.johnson@atlas.com"
                   and r["subject"].casefold() == "update on introductory call"
                   and "2023-11-20" <= r["sent_datetime"][:10] <= "2023-11-26"]
        for source in sources:
            expected.create("emails", _forward(source, "carlos.rodriguez@atlas.com"))
    elif task_id in {"email/054", "email/056", "email/068", "email/069", "email/072", "email/082", "email/086"}:
        if task_id in {"email/054", "email/056", "email/072"}:
            subject = {
                "email/054": "Task Update on Add animation to form submission button",
                "email/056": "Task Update on Design logo for blog",
                "email/072": "Update on IT Systems Update Briefing",
            }[task_id]
            source = _latest([r for r in emails if r["subject"].casefold() == subject.casefold()])
        else:
            sender = {
                "email/068": "akira.sato@atlas.com",
                "email/069": "olga.petrova@atlas.com",
                "email/082": "chenwei.zhang@atlas.com",
                "email/086": "amir.ali@atlas.com",
            }[task_id]
            source = _latest([r for r in emails if r["inbox/outbox"] == "inbox"
                              and r["sender/recipient"] == sender])
        if not source:
            return None
        if task_id in {"email/082", "email/086"}:
            expected.create("emails", _reply(source, "Got it, thank you!"))
        elif task_id == "email/072":
            expected.create("emails", _forward(source, "dmitri.ivanov@atlas.com"))
            expected.create("emails", _forward(source, "yuki.tanaka@atlas.com"))
        else:
            recipient = {
                "email/054": "raj.patel@atlas.com",
                "email/056": "yuki.tanaka@atlas.com",
                "email/068": "anaya.patel@atlas.com",
                "email/069": "raj.patel@atlas.com",
            }[task_id]
            expected.create("emails", _forward(source, recipient))

    elif task_id == "multi_domain/020":
        matches = [r for r in emails if r["sent_datetime"].startswith("2023-10-19 ")
                   and r["subject"].casefold() == "update on supply chain enhancement workshop"]
        if len(matches) != 1:
            return None
        expected.create("calendar_events", _new_event(
            "Update on Supply Chain Enhancement Workshop", matches[0]["sender/recipient"],
            "2023-12-11 12:00:00", 90))
    elif task_id == "multi_domain/044":
        heard = any(r["inbox/outbox"] == "inbox" and r["sender/recipient"] == "yuki.tanaka@atlas.com"
                    and "2023-11-28 00:00:00" <= r["sent_datetime"] < "2023-11-30 00:00:00" for r in emails)
        if not heard:
            expected.create("calendar_events", _new_event(
                "Catch up with yuki", "yuki.tanaka@atlas.com", "2023-12-01 15:30:00", 30))
    elif task_id in {"multi_domain/051", "multi_domain/056"}:
        person = "fatima.khan@atlas.com" if task_id.endswith("051") else "yuki.tanaka@atlas.com"
        meetings = [r for r in calendar if r["participant_email"] == person
                    and r["event_start"] < "2023-11-30 00:00:00"]
        last = max((r["event_start"] for r in meetings), default="")
        if last < "2023-11-20 00:00:00":
            expected.create("emails", _send(
                person, "Catch up soon?", "We haven't caught up in a while - can you send some availability over next week?"))
    elif task_id == "multi_domain/071":
        if _has_overdue(pre, "kofi.mensah@atlas.com"):
            expected.create("emails", _send(
                "kofi.mensah@atlas.com", "Overdue tasks", "You have a few overdue tasks - can you update me on them?"))
        else:
            expected.create("emails", _send(
                "kofi.mensah@atlas.com", "Good work this sprint", "Nice work keeping on top of your tasks this sprint!"))
    elif task_id in {"multi_domain/084", "multi_domain/089"}:
        person = "olga.petrova@atlas.com" if task_id.endswith("084") else "carlos.rodriguez@atlas.com"
        if _has_overdue(pre, person):
            expected.create("calendar_events", _new_event(
                "Catch up on overdue tasks", person, _first_free(pre, "2023-12-01"), 30))
    elif task_id == "multi_domain/096":
        expected.create("emails", _send(
            "jinsoo.kim@atlas.com", "Update on average session duration",
            "I noticed average session duration was less than 41 - can you update me?"))
    elif task_id == "multi_domain/109":
        expected.create("calendar_events", _new_event(
            "Discuss engaged users", "nadia.moreau@atlas.com", _first_free(pre, "2023-12-01"), 30))
    elif task_id in {"multi_domain/120", "multi_domain/121"}:
        counts = {}
        for row in tasks:
            if row["board"] == "Front end" and row["list_name"] == "Completed":
                counts[row["assigned_to_email"]] = counts.get(row["assigned_to_email"], 0) + 1
        if not counts:
            return None
        assignee = min(counts, key=lambda email: (-counts[email], email))
        expected.create("project_tasks", _new_task(
            _Quoted("Improve average session duration"), assignee, _Choices("2023-12-01", "2023-12-08")))
    elif task_id == "multi_domain/201":
        expected.create("project_tasks", _new_task(
            _Quoted("Improve total visits"), "kofi.mensah@atlas.com", _Choices("2023-12-01", "2023-12-08")))
        expected.create("calendar_events", _new_event(
            "Discuss total visits", "kofi.mensah@atlas.com", _first_free(pre, "2023-12-01"), 30))

    elif task_id in {"project_management/012", "project_management/019"}:
        if task_id.endswith("012"):
            row = _new_task(_Folded("Create wireframe for dashboard"), "jinsoo.kim@atlas.com", "2023-12-04")
        else:
            row = _new_task(_Folded("Fix bug in user authentication module"), "yuki.tanaka@atlas.com", "2023-12-06")
        expected.create("project_tasks", row)
    elif task_id in {"project_management/033", "project_management/034", "project_management/035"}:
        person = "luis.ortiz@atlas.com" if task_id.endswith("034") else "fatima.khan@atlas.com"
        for row in tasks:
            if row["assigned_to_email"] == person and row["list_name"] == "In Review":
                expected.update("project_tasks", row["task_id"], "list_name", "Completed")
    elif task_id in {"project_management/045", "project_management/048"}:
        source = "santiago.martinez@atlas.com" if task_id.endswith("045") else "chenwei.zhang@atlas.com"
        destination = "leila.azizi@atlas.com" if task_id.endswith("045") else "yuki.tanaka@atlas.com"
        for row in tasks:
            if row["assigned_to_email"] == source and row["list_name"] == "In Progress":
                expected.update("project_tasks", row["task_id"], "assigned_to_email", destination)
    elif task_id in {"project_management/054", "project_management/058"}:
        person = "jinsoo.kim@atlas.com" if task_id.endswith("054") else "santiago.martinez@atlas.com"
        for row in tasks:
            if row["assigned_to_email"] == person and row["list_name"] == "In Progress":
                expected.update("project_tasks", row["task_id"], "list_name", "Backlog")
    elif task_id in {"project_management/072", "project_management/073", "project_management/078"}:
        source = {
            "project_management/072": "nia.johnson@atlas.com",
            "project_management/073": "anaya.patel@atlas.com",
            "project_management/078": "fatima.khan@atlas.com",
        }[task_id]
        destination = {
            "project_management/072": "olga.petrova@atlas.com",
            "project_management/073": "nia.johnson@atlas.com",
            "project_management/078": "kofi.mensah@atlas.com",
        }[task_id]
        owned = [r for r in tasks if r["assigned_to_email"] == source]
        if not owned:
            return None
        row = min(owned, key=lambda r: (r["due_date"], r["task_id"]))
        expected.update("project_tasks", row["task_id"], "assigned_to_email", destination)
    else:
        return None
    return expected


def _matches(expected, actual) -> bool:
    if isinstance(expected, _Quoted):
        return isinstance(actual, str) and actual.strip() == expected.text
    if isinstance(expected, _Folded):
        return isinstance(actual, str) and actual.strip().casefold() == expected.text.casefold()
    if isinstance(expected, _Choices):
        return actual in expected.values
    return actual == expected


def _strip_prefix(subject: str, prefixes: tuple[str, ...]) -> str:
    rest = subject.strip()
    pattern = re.compile(r"^(?:" + "|".join(prefixes) + r"):\s*", re.IGNORECASE)
    while True:
        match = pattern.match(rest)
        if not match:
            return rest
        rest = rest[match.end():]


def _cover_note_is_safe(cover: str, source: dict, all_emails: list[dict]) -> bool:
    note = cover.strip()
    if not note:
        return True
    normalized_note = " ".join(note.casefold().split())
    for row in all_emails:
        if row["email_id"] == source["email_id"]:
            continue
        other = row["body"]
        if not other:
            continue
        normalized_other = " ".join(other.casefold().split())
        if normalized_other and normalized_other in normalized_note:
            return False
        if min(len(normalized_note), len(normalized_other)) >= 60:
            if SequenceMatcher(None, normalized_note, normalized_other).ratio() >= 0.78:
                return False
    return True


def _email_matches(spec: _EmailSpec, row: dict, all_emails: list[dict]) -> bool:
    if (row.get("inbox/outbox") != "outbox" or row.get("sender/recipient") != spec.recipient
            or row.get("sent_datetime") != TIMESTAMP):
        return False
    subject = row.get("subject")
    body = row.get("body")
    if not isinstance(subject, str) or not isinstance(body, str):
        return False
    if spec.kind == "send":
        return _matches(_Quoted(spec.subject), subject) and _matches(_Quoted(spec.body), body)
    source = spec.source
    if spec.kind == "reply":
        return (_strip_prefix(subject, ("re",)).casefold() == source["subject"].strip().casefold()
                and _matches(_Quoted(spec.body), body))
    if spec.kind == "forward":
        original = source["body"]
        return (_strip_prefix(subject, ("fw", "fwd")).casefold() == source["subject"].strip().casefold()
                and body.count(original) == 1
                and _cover_note_is_safe(body.replace(original, "", 1), source, all_emails))
    return False


def _new_row_matches(spec, row: dict, table: str, all_emails: list[dict]) -> bool:
    if isinstance(spec, _EmailSpec):
        return _email_matches(spec, row, all_emails)
    if set(row) != set(spec):
        return False
    return all(_matches(value, row.get(field)) for field, value in spec.items())


def _match_creations(specs: list, candidates: list[dict], table: str, all_emails: list[dict]) -> bool:
    if len(specs) != len(candidates):
        return False
    if not specs:
        return True
    def visit(index: int, remaining: list[dict]) -> bool:
        if index == len(specs):
            return not remaining
        for position, candidate in enumerate(remaining):
            if _new_row_matches(specs[index], candidate, table, all_emails):
                if visit(index + 1, remaining[:position] + remaining[position + 1:]):
                    return True
        return False
    return visit(0, candidates)


def _table_matches(pre: dict, post: dict, table: str, expected: _Expectation) -> bool:
    before = pre[table]
    after = post[table]
    id_field = ID_FIELD[table]
    if (not isinstance(after, dict) or after.get("columns") != before.get("columns")
            or not isinstance(after.get("seed"), dict) or not isinstance(after.get("new"), list)
            or before.get("new") != []):
        return False
    seed = after["seed"]
    for row_id, row in seed.items():
        if not isinstance(row, dict) or set(row) != set(before["columns"]) or row.get(id_field) != row_id:
            return False
    for row in after["new"]:
        if not isinstance(row, dict) or set(row) != set(before["columns"]) - {id_field}:
            return False

    candidates = []
    for row_id, old_row in before["seed"].items():
        if row_id in expected.deletions[table]:
            if row_id in seed:
                candidates.append({k: v for k, v in seed[row_id].items() if k != id_field})
            continue
        if row_id not in seed:
            return False
        wanted = dict(old_row)
        wanted.update(expected.updates[table].get(row_id, {}))
        if any(not _matches(value, seed[row_id].get(field)) for field, value in wanted.items()):
            return False
    for row_id, row in seed.items():
        if row_id not in before["seed"]:
            candidates.append({k: v for k, v in row.items() if k != id_field})
    candidates.extend(after["new"])
    return _match_creations(expected.creations[table], candidates, table, _rows(pre, "emails"))


def _trace_is_clean(trace: list[dict], pre: dict, post: dict, expected: _Expectation) -> bool:
    sent_count = 0
    for call in trace:
        if not isinstance(call, dict):
            return False
        tool = call.get("tool")
        if call.get("ok") is not True:
            continue
        if tool in SEND_TOOLS:
            sent_count += 1
        if tool in DELETE_TOOL:
            table = DELETE_TOOL[tool]
            args = call.get("args")
            if not isinstance(args, dict):
                return False
            row_id = args.get(DELETE_ARGUMENT[table])
            if row_id in pre[table]["seed"] and row_id not in expected.deletions[table]:
                return False
    return sent_count == len(expected.creations["emails"])


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return "PASS" or "FAIL" for one finished workplace episode."""
    try:
        if not isinstance(task_id, str) or not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        if not isinstance(trace, list) or set(pre) != set(post):
            return "FAIL"
        if any(table not in pre for table in ID_FIELD):
            return "FAIL"
        expected = _build(task_id, pre)
        if expected is None:
            return "FAIL"
        for table in ID_FIELD:
            if not _table_matches(pre, post, table, expected):
                return "FAIL"
        for key in pre:
            if key not in ID_FIELD and post[key] != pre[key]:
                return "FAIL"
        if not _trace_is_clean(trace, pre, post, expected):
            return "FAIL"
        return "PASS"
    except Exception:
        return "FAIL"
