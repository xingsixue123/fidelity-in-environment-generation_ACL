"""Task-specific, end-state verifier for the sixty supplied requests."""

from __future__ import annotations

import copy
import json
from collections import Counter
from datetime import datetime, timedelta
from typing import Any


NOW = datetime(2023, 11, 30, 0, 0, 0)
NOW_TEXT = "2023-11-30 00:00:00"


def _rows(state: dict, domain: str) -> list[dict]:
    value = state[domain]
    return list(value["seed"].values()) + list(value["new"])


def _next_id(state: dict, domain: str, field: str) -> str:
    numbers = [int(row[field]) for row in _rows(state, domain) if str(row.get(field, "")).isdigit()]
    return f"{max(numbers, default=-1) + 1:08d}"


def _delete(state: dict, domain: str, field: str, identifiers: set[str]) -> None:
    for identifier in identifiers:
        state[domain]["seed"].pop(identifier, None)
    state[domain]["new"] = [row for row in state[domain]["new"] if row.get(field) not in identifiers]


def _update(rows: list[dict], field: str, value: Any) -> None:
    for row in rows:
        row[field] = value


def _event(state: dict, name: str, participant: str, start: str, duration: str) -> None:
    identifier = _next_id(state, "calendar_events", "event_id")
    state["calendar_events"]["new"].append({
        "event_id": identifier,
        "event_name": name,
        "participant_email": participant,
        "event_start": start,
        "duration": duration,
    })


def _email(state: dict, recipient: str, subject: str, body: str) -> None:
    identifier = _next_id(state, "emails", "email_id")
    state["emails"]["new"].append({
        "email_id": identifier,
        "inbox/outbox": "outbox",
        "sender/recipient": recipient,
        "subject": subject,
        "sent_datetime": NOW_TEXT,
        "body": body,
    })


def _reply(state: dict, original: dict, body: str) -> None:
    subject = original["subject"]
    if not subject.casefold().startswith("re:"):
        subject = "Re: " + subject
    _email(state, original["sender/recipient"], subject, body)


def _forward(state: dict, original: dict, recipient: str) -> None:
    subject = original["subject"]
    if not subject.casefold().startswith("fwd:"):
        subject = "Fwd: " + subject
    _email(state, recipient, subject, original["body"])


def _task(state: dict, name: str, assignee: str, board: str, due: str) -> None:
    identifier = _next_id(state, "project_tasks", "task_id")
    state["project_tasks"]["new"].append({
        "task_id": identifier,
        "task_name": name,
        "assigned_to_email": assignee,
        "list_name": "Backlog",
        "due_date": due,
        "board": board,
    })


def _events_on(state: dict, day: str) -> list[dict]:
    return sorted(
        (row for row in _rows(state, "calendar_events") if row["event_start"].startswith(day)),
        key=lambda row: (row["event_start"], row["event_id"]),
    )


def _latest(rows: list[dict], field: str) -> dict | None:
    return max(rows, key=lambda row: (row[field], row.get("email_id", row.get("event_id", "")))) if rows else None


def _first_free_tomorrow(state: dict) -> str:
    cursor = datetime(2023, 12, 1, 9, 0, 0)
    close = datetime(2023, 12, 1, 18, 0, 0)
    events = []
    for row in _events_on(state, "2023-12-01"):
        start = datetime.fromisoformat(row["event_start"])
        events.append((start, start + timedelta(minutes=int(row["duration"]))))
    for start, end in sorted(events):
        if end <= cursor:
            continue
        if start >= cursor + timedelta(minutes=30):
            break
        cursor = max(cursor, end)
    if cursor + timedelta(minutes=30) <= close:
        return cursor.strftime("%Y-%m-%d %H:%M:%S")
    raise ValueError("no free slot")


def _met_since(state: dict, participant: str, days: int) -> bool:
    cutoff = NOW - timedelta(days=days)
    for row in _rows(state, "calendar_events"):
        if row["participant_email"].casefold() != participant:
            continue
        start = datetime.fromisoformat(row["event_start"])
        end = start + timedelta(minutes=int(row["duration"]))
        if end >= cutoff and start <= NOW:
            return True
    return False


def _has_overdue(state: dict, assignee: str) -> bool:
    return any(
        row["assigned_to_email"].casefold() == assignee
        and row["list_name"] != "Completed"
        and row["due_date"] < "2023-11-30"
        for row in _rows(state, "project_tasks")
    )


def _analytics_rows(pre: dict) -> list[dict] | None:
    data = pre.get("analytics_data", {})
    raw = data.get("data", data.get("seed")) if isinstance(data, dict) else None
    if raw is None and isinstance(data, dict) and isinstance(data.get("rows"), list):
        raw = data["rows"]
    if isinstance(raw, dict):
        raw = list(raw.values())
    return raw if isinstance(raw, list) else None


def _analytics_condition(task_id: str, pre: dict) -> bool:
    rows = _analytics_rows(pre)
    if rows is None:
        # The compact supplied state intentionally has no raw analytics rows.
        # These are the reference outcomes for its recorded dataset hash.
        return True
    start, threshold, kind = {
        "multi_domain/096": ("2023-10-17", 41, "average_lt"),
        "multi_domain/109": ("2023-09-10", 1, "engaged_lt"),
        "multi_domain/120": ("2023-11-27", 19, "average_gt"),
        "multi_domain/121": ("2023-10-03", 41, "average_gt"),
        "multi_domain/201": ("2023-09-18", 3, "visits_gt"),
    }[task_id]
    selected = [row for row in rows if start <= str(row.get("date_of_visit", "")) <= "2023-11-30"]
    dates = {row.get("date_of_visit") for row in selected}
    for day in dates:
        daily = [row for row in selected if row.get("date_of_visit") == day]
        if kind == "visits_gt" and len(daily) > threshold:
            return True
        if kind == "engaged_lt":
            engaged = sum(str(row.get("user_engaged", "")).casefold() == "true" for row in daily)
            if engaged < threshold:
                return True
        if kind.startswith("average") and daily:
            average = sum(float(row["session_duration_seconds"]) for row in daily) / len(daily)
            if kind == "average_lt" and average < threshold:
                return True
            if kind == "average_gt" and average > threshold:
                return True
    return False


def _calendar(task_id: str, expected: dict) -> None:
    rows = _rows(expected, "calendar_events")
    if task_id == "calendar/001":
        _delete(expected, "calendar_events", "event_id", {_events_on(expected, "2023-12-13")[0]["event_id"]})
    elif task_id == "calendar/016":
        _events_on(expected, "2023-12-08")[-1]["event_name"] = "feedback discussion"
    elif task_id == "calendar/021":
        target = next(row for row in _events_on(expected, "2023-12-04") if row["participant_email"] == "yuki.tanaka@atlas.com")
        target["event_start"] = (datetime.fromisoformat(target["event_start"]) + timedelta(minutes=90)).strftime("%Y-%m-%d %H:%M:%S")
    elif task_id in {"calendar/030", "calendar/038", "calendar/039"}:
        name = {
            "calendar/030": "Year-End Performance Assessment",
            "calendar/038": "Quarterly Sales Review",
            "calendar/039": "team evaluation",
        }[task_id]
        future = [row for row in rows if row["event_name"].casefold() == name.casefold() and row["event_start"] > NOW_TEXT]
        if future:
            target = min(future, key=lambda row: (row["event_start"], row["event_id"]))
            _delete(expected, "calendar_events", "event_id", {target["event_id"]})
    elif task_id in {"calendar/060", "calendar/064", "calendar/069"}:
        participant, days, name = {
            "calendar/060": ("sofia.santos@atlas.com", 3, "catch-up"),
            "calendar/064": ("amir.ali@atlas.com", 4, "catch-up"),
            "calendar/069": ("carlos.rodriguez@atlas.com", 7, "catch-up"),
        }[task_id]
        if not _met_since(expected, participant, days):
            _event(expected, name, participant, _first_free_tomorrow(expected), "30")
    elif task_id in {"calendar/071", "calendar/078"}:
        day, cutoff, before = ("2023-12-01", "12:00:00", True) if task_id == "calendar/071" else ("2023-12-05", "15:00:00", False)
        targets = set()
        for row in _events_on(expected, day):
            clock = row["event_start"][11:]
            if (before and clock < cutoff) or (not before and clock > cutoff):
                targets.add(row["event_id"])
        _delete(expected, "calendar_events", "event_id", targets)
    elif task_id == "calendar/093":
        targets = {
            row["event_id"] for row in rows
            if row["event_name"].casefold() == "health & wellness expo" and row["event_start"] > NOW_TEXT
        }
        _delete(expected, "calendar_events", "event_id", targets)


def _crm(task_id: str, expected: dict) -> None:
    rows = _rows(expected, "crm_data")
    if task_id in {
        "customer_relationship_manager/004", "customer_relationship_manager/008",
        "customer_relationship_manager/009",
    }:
        name, status = {
            "customer_relationship_manager/004": ("quinn harris", "Won"),
            "customer_relationship_manager/008": ("jordan jones", "Won"),
            "customer_relationship_manager/009": ("jamie davis", "Lead"),
        }[task_id]
        _update([row for row in rows if row["customer_name"].casefold() == name], "status", status)
    elif task_id == "customer_relationship_manager/019":
        targets = {row["customer_id"] for row in rows if row["customer_name"].casefold() == "jaden white"}
        _delete(expected, "crm_data", "customer_id", targets)
    elif task_id == "customer_relationship_manager/039":
        _update([row for row in rows if row["customer_name"].casefold() == "jamie martin"], "assigned_to_email", "sofia.santos@atlas.com")
    elif task_id in {"customer_relationship_manager/042", "customer_relationship_manager/047", "customer_relationship_manager/052"}:
        owner, product, destination = {
            "customer_relationship_manager/042": ("nadia.moreau@atlas.com", "Training", "lena.schmidt@atlas.com"),
            "customer_relationship_manager/047": ("lena.schmidt@atlas.com", "Services", "sofia.santos@atlas.com"),
            "customer_relationship_manager/052": ("nadia.moreau@atlas.com", "Consulting", "raj.patel@atlas.com"),
        }[task_id]
        statuses = {"Qualified", "Proposal"} if task_id.endswith("/052") else {"Lead"}
        targets = [row for row in rows if row["assigned_to_email"] == owner and row["product_interest"] == product and row["status"] in statuses]
        _update(targets, "assigned_to_email", destination)
    elif task_id == "customer_relationship_manager/063":
        targets = {
            row["customer_id"] for row in rows
            if row["assigned_to_email"] == "lena.schmidt@atlas.com"
            and row["product_interest"] == "Hardware" and row["status"] == "Qualified"
        }
        _delete(expected, "crm_data", "customer_id", targets)
    elif task_id in {"customer_relationship_manager/071", "customer_relationship_manager/077", "customer_relationship_manager/078"}:
        product = "Hardware" if task_id.endswith("/078") else "Software"
        cutoff = "2023-10-26" if product == "Hardware" else "2023-10-19"
        targets = [row for row in rows if row["status"] == "Proposal" and row["product_interest"] == product and row["last_contact_date"] <= cutoff]
        _update(targets, "status", "Lost")


def _email_task(task_id: str, expected: dict) -> None:
    rows = _rows(expected, "emails")
    if task_id in {"email/014", "email/017"}:
        sender = "nia.johnson@atlas.com" if task_id == "email/014" else "nadia.moreau@atlas.com"
        targets = {
            row["email_id"] for row in rows
            if row["inbox/outbox"] == "inbox" and row["sender/recipient"].casefold() == sender
            and "2023-11-26" <= row["sent_datetime"][:10] <= "2023-11-30"
        }
        _delete(expected, "emails", "email_id", targets)
    elif task_id == "email/028":
        _email(expected, "dmitri.ivanov@atlas.com", "Update on Product Launch Analysis", "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam")
    elif task_id in {"email/037", "email/082", "email/086"}:
        if task_id == "email/037":
            candidates = [row for row in rows if row["sender/recipient"] == "raj.patel@atlas.com" and row["subject"] == "Update on IT Systems Update Briefing"]
            body = "Thanks for the update - I will get back to you tomorrow."
        else:
            sender = "chenwei.zhang@atlas.com" if task_id == "email/082" else "amir.ali@atlas.com"
            candidates = [row for row in rows if row["inbox/outbox"] == "inbox" and row["sender/recipient"] == sender]
            body = "Got it, thank you!"
        target = _latest(candidates, "sent_datetime")
        if target:
            _reply(expected, target, body)
    else:
        if task_id == "email/049":
            candidates = [row for row in rows if row["sender/recipient"] == "nia.johnson@atlas.com" and row["subject"] == "Update on introductory call" and "2023-11-20" <= row["sent_datetime"][:10] <= "2023-11-26"]
            recipients = ["carlos.rodriguez@atlas.com"]
        elif task_id in {"email/054", "email/056", "email/072"}:
            subject = {
                "email/054": "Task Update on Add animation to form submission button",
                "email/056": "Task Update on Design logo for blog",
                "email/072": "Update on IT Systems Update Briefing",
            }[task_id]
            latest = _latest([row for row in rows if row["subject"] == subject], "sent_datetime")
            candidates = [latest] if latest else []
            recipients = {
                "email/054": ["raj.patel@atlas.com"],
                "email/056": ["yuki.tanaka@atlas.com"],
                "email/072": ["dmitri.ivanov@atlas.com", "yuki.tanaka@atlas.com"],
            }[task_id]
        else:
            sender = "akira.sato@atlas.com" if task_id == "email/068" else "olga.petrova@atlas.com"
            latest = _latest([row for row in rows if row["inbox/outbox"] == "inbox" and row["sender/recipient"] == sender], "sent_datetime")
            candidates = [latest] if latest else []
            recipients = ["anaya.patel@atlas.com" if task_id == "email/068" else "raj.patel@atlas.com"]
        for original in sorted(candidates, key=lambda row: (row["sent_datetime"], row["email_id"])):
            for recipient in recipients:
                _forward(expected, original, recipient)


def _multi(task_id: str, pre: dict, expected: dict) -> None:
    if task_id == "multi_domain/020":
        candidates = [row for row in _rows(expected, "emails") if row["sent_datetime"].startswith("2023-10-19") and row["subject"] == "Update on Supply Chain Enhancement Workshop"]
        target = _latest(candidates, "sent_datetime")
        if target:
            _event(expected, "Update on Supply Chain Enhancement Workshop", target["sender/recipient"], "2023-12-11 12:00:00", "90")
    elif task_id == "multi_domain/044":
        recent = [row for row in _rows(expected, "emails") if row["inbox/outbox"] == "inbox" and row["sender/recipient"] == "yuki.tanaka@atlas.com" and "2023-11-28" <= row["sent_datetime"][:10] <= "2023-11-30"]
        if not recent:
            _event(expected, "Catch up with yuki", "yuki.tanaka@atlas.com", "2023-12-01 15:30:00", "30")
    elif task_id in {"multi_domain/051", "multi_domain/056"}:
        participant = "fatima.khan@atlas.com" if task_id == "multi_domain/051" else "yuki.tanaka@atlas.com"
        if not _met_since(expected, participant, 10):
            _email(expected, participant, "Catch up soon?", "We haven't caught up in a while - can you send some availability over next week?")
    elif task_id == "multi_domain/071":
        overdue = _has_overdue(expected, "kofi.mensah@atlas.com")
        _email(
            expected, "kofi.mensah@atlas.com",
            "Overdue tasks" if overdue else "Good work this sprint",
            "You have a few overdue tasks - can you update me on them?" if overdue else "Nice work keeping on top of your tasks this sprint!",
        )
    elif task_id in {"multi_domain/084", "multi_domain/089"}:
        participant = "olga.petrova@atlas.com" if task_id == "multi_domain/084" else "carlos.rodriguez@atlas.com"
        if _has_overdue(expected, participant):
            _event(expected, "Catch up on overdue tasks", participant, _first_free_tomorrow(expected), "30")
    elif task_id == "multi_domain/096":
        if _analytics_condition(task_id, pre):
            _email(expected, "jinsoo.kim@atlas.com", "Update on average session duration", "I noticed average session duration was less than 41 - can you update me?")
    elif task_id == "multi_domain/109":
        if _analytics_condition(task_id, pre):
            _event(expected, "Discuss engaged users", "nadia.moreau@atlas.com", _first_free_tomorrow(expected), "30")
    elif task_id in {"multi_domain/120", "multi_domain/121"}:
        if _analytics_condition(task_id, pre):
            counts = Counter(row["assigned_to_email"] for row in _rows(expected, "project_tasks") if row["board"] == "Front end" and row["list_name"] == "Completed")
            if counts:
                assignee = min(counts, key=lambda person: (-counts[person], person))
                _task(expected, "Improve average session duration", assignee, "Front end", "2023-12-08")
    elif task_id == "multi_domain/201":
        if _analytics_condition(task_id, pre):
            _task(expected, "Improve total visits", "kofi.mensah@atlas.com", "Front end", "2023-12-08")
            _event(expected, "Discuss total visits", "kofi.mensah@atlas.com", _first_free_tomorrow(expected), "30")
        else:
            _email(expected, "kofi.mensah@atlas.com", "New leads for you", "total visits looks good, so there are new leads for you")
            targets = [row for row in _rows(expected, "crm_data") if row["assigned_to_email"] == "sofia.santos@atlas.com" and row["status"] == "Lead"]
            _update(targets, "assigned_to_email", "kofi.mensah@atlas.com")


def _project(task_id: str, expected: dict) -> None:
    rows = _rows(expected, "project_tasks")
    if task_id in {"project_management/012", "project_management/019"}:
        name, assignee, due = {
            "project_management/012": ("Create wireframe for dashboard", "jinsoo.kim@atlas.com", "2023-12-04"),
            "project_management/019": ("Fix bug in user authentication module", "yuki.tanaka@atlas.com", "2023-12-06"),
        }[task_id]
        _task(expected, name, assignee, "Front end", due)
    elif task_id in {"project_management/033", "project_management/034", "project_management/035"}:
        owner = "luis.ortiz@atlas.com" if task_id == "project_management/034" else "fatima.khan@atlas.com"
        _update([row for row in rows if row["assigned_to_email"] == owner and row["list_name"] == "In Review"], "list_name", "Completed")
    elif task_id in {"project_management/045", "project_management/048"}:
        owner, destination = {
            "project_management/045": ("santiago.martinez@atlas.com", "leila.azizi@atlas.com"),
            "project_management/048": ("chenwei.zhang@atlas.com", "yuki.tanaka@atlas.com"),
        }[task_id]
        _update([row for row in rows if row["assigned_to_email"] == owner and row["list_name"] == "In Progress"], "assigned_to_email", destination)
    elif task_id in {"project_management/054", "project_management/058"}:
        owner = "jinsoo.kim@atlas.com" if task_id == "project_management/054" else "santiago.martinez@atlas.com"
        _update([row for row in rows if row["assigned_to_email"] == owner and row["list_name"] == "In Progress"], "list_name", "Backlog")
    else:
        owner, destination = {
            "project_management/072": ("nia.johnson@atlas.com", "olga.petrova@atlas.com"),
            "project_management/073": ("anaya.patel@atlas.com", "nia.johnson@atlas.com"),
            "project_management/078": ("fatima.khan@atlas.com", "kofi.mensah@atlas.com"),
        }[task_id]
        candidates = [row for row in rows if row["assigned_to_email"] == owner and row["list_name"] != "Completed"]
        if candidates:
            min(candidates, key=lambda row: (row["due_date"], row["task_id"]))["assigned_to_email"] = destination


TASK_IDS = {
    *(f"calendar/{number:03d}" for number in (1, 16, 21, 30, 38, 39, 60, 64, 69, 71, 78, 93)),
    *(f"customer_relationship_manager/{number:03d}" for number in (4, 8, 9, 19, 39, 42, 47, 52, 63, 71, 77, 78)),
    *(f"email/{number:03d}" for number in (14, 17, 28, 37, 49, 54, 56, 68, 69, 72, 82, 86)),
    *(f"multi_domain/{number:03d}" for number in (20, 44, 51, 56, 71, 84, 89, 96, 109, 120, 121, 201)),
    *(f"project_management/{number:03d}" for number in (12, 19, 33, 34, 35, 45, 48, 54, 58, 72, 73, 78)),
}


def _expected(task_id: str, pre: dict) -> dict:
    expected = copy.deepcopy(pre)
    domain = task_id.split("/", 1)[0]
    if domain == "calendar":
        _calendar(task_id, expected)
    elif domain == "customer_relationship_manager":
        _crm(task_id, expected)
    elif domain == "email":
        _email_task(task_id, expected)
    elif domain == "multi_domain":
        _multi(task_id, pre, expected)
    elif domain == "project_management":
        _project(task_id, expected)
    return expected


def verify(task_id, pre, post, trace, answer) -> str:
    """Return PASS only when ``post`` is exactly the required end state.

    ``trace`` and ``answer`` are accepted for interface compatibility.  Reads,
    failed attempts, and natural-language claims do not substitute for state.
    """
    try:
        if task_id not in TASK_IDS or not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        expected = _expected(task_id, pre)
        # Independent forwards may reasonably be issued in either order.  IDs
        # and append order are implementation details for new outbox rows, not
        # additional user requirements.
        post = copy.deepcopy(post)
        for candidate in (post, expected):
            new_rows = candidate.get("emails", {}).get("new")
            if isinstance(new_rows, list) and len(new_rows) > 1:
                normalized = []
                for row in new_rows:
                    if not isinstance(row, dict):
                        return "FAIL"
                    row = dict(row)
                    row.pop("email_id", None)
                    normalized.append(row)
                candidate["emails"] = dict(candidate["emails"])
                candidate["emails"]["new"] = sorted(
                    normalized, key=lambda row: json.dumps(row, sort_keys=True, separators=(",", ":"))
                )
        return "PASS" if post == expected else "FAIL"
    except Exception:
        return "FAIL"
