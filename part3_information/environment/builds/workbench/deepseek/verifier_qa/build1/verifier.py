"""Grader for the simulated workplace evaluation tasks.

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

The expected end state for every task is rebuilt from `pre` (the seeded
state), then compared against `post` with the frame rules from the
environment owner: exact rows/columns for emails, calendar, CRM and
project tasks (plus plots), read-only analytics/directory tables
untouched, trace checks for irreversibly sent/deleted records, and the
dictated-vs-copied text matching rules.
"""

from __future__ import annotations

import copy
import re
from datetime import datetime, timedelta
from difflib import SequenceMatcher

NOW_STR = "2023-11-30 00:00:00"
TODAY = "2023-11-30"

TABLES = ("calendar_events", "crm_data", "emails", "project_tasks")

ID_COLS = {
    "calendar_events": "event_id",
    "crm_data": "customer_id",
    "emails": "email_id",
    "project_tasks": "task_id",
}

NON_ID_COLS = {
    "calendar_events": ("event_name", "participant_email", "event_start", "duration"),
    "crm_data": (
        "assigned_to_email",
        "customer_name",
        "customer_email",
        "customer_phone",
        "last_contact_date",
        "product_interest",
        "status",
        "follow_up_by",
        "notes",
    ),
    "emails": ("inbox/outbox", "subject", "sender/recipient", "sent_datetime", "body"),
    "project_tasks": ("task_name", "assigned_to_email", "list_name", "due_date", "board"),
}

DELETE_TOOL = {
    "calendar_events": ("calendar.delete_event", "event_id"),
    "crm_data": ("customer_relationship_manager.delete_customer", "customer_id"),
    "emails": ("email.delete_email", "email_id"),
    "project_tasks": ("project_management.delete_task", "task_id"),
}

EMAIL_SEND_TOOLS = {
    "email.send_email",
    "email.reply_email",
    "email.forward_email",
}


def _parse_dt(value: str) -> datetime:
    return datetime.strptime(value, "%Y-%m-%d %H:%M:%S")


def _seed(pre: dict, table: str) -> dict:
    return pre.get(table, {}).get("seed", {}) or {}


def _events(pre: dict) -> list[dict]:
    return list(_seed(pre, "calendar_events").values())


def _emails_list(pre: dict) -> list[dict]:
    return list(_seed(pre, "emails").values())


def _tasks(pre: dict) -> list[dict]:
    return list(_seed(pre, "project_tasks").values())


def _customers(pre: dict) -> list[dict]:
    return list(_seed(pre, "crm_data").values())


def _directory_emails(pre: dict) -> set[str]:
    addresses: set[str] = set()
    for table, field in (
        ("calendar_events", "participant_email"),
        ("crm_data", "assigned_to_email"),
        ("emails", "sender/recipient"),
        ("project_tasks", "assigned_to_email"),
    ):
        for row in _seed(pre, table).values():
            value = row.get(field)
            if isinstance(value, str) and "@" in value:
                addresses.add(value.strip().lower())
    return addresses


def _person_email(pre: dict, first_name: str) -> str | None:
    query = first_name.strip().lower()
    matches = []
    for address in sorted(_directory_emails(pre)):
        local = address.split("@", 1)[0]
        full = " ".join(part.capitalize() for part in local.split(".") if part)
        if query in full.lower() or query in address:
            matches.append(address)
    return matches[0] if matches else None


def _event_ends(row: dict) -> datetime:
    start = _parse_dt(row["event_start"])
    try:
        minutes = int(str(row.get("duration", 0)))
    except (TypeError, ValueError):
        minutes = 0
    return start + timedelta(minutes=minutes)


def _first_free_slot(pre: dict, day: str, duration: int) -> str:
    intervals = []
    for row in _events(pre):
        if str(row.get("event_start", ""))[:10] == day:
            intervals.append((_parse_dt(row["event_start"]), _event_ends(row)))
    current = _parse_dt(day + " 09:00:00")
    limit = _parse_dt(day + " 18:00:00")
    delta = timedelta(minutes=duration)
    while current + delta <= limit:
        free = True
        for start, end in intervals:
            if current < end and current + delta > start:
                free = False
                break
        if free:
            return current.strftime("%Y-%m-%d %H:%M:%S")
        current += timedelta(minutes=1)
    return None


def _empty_spec() -> dict:
    return {
        "deletes": {table: set() for table in TABLES},
        "updates": {table: {} for table in TABLES},
        "creates": {table: [] for table in TABLES},
        "email_specs": [],
    }


def _update(spec: dict, table: str, rid: str, field: str, value, lenient: bool = False) -> None:
    spec["updates"][table].setdefault(rid, {})[field] = {
        "value": value,
        "lenient": lenient,
    }


def _delete(spec: dict, table: str, rid: str) -> None:
    spec["deletes"][table].add(rid)


def _create_event(
    spec: dict,
    name: str,
    participant_email: str,
    start: str,
    duration: str,
    *,
    lenient: bool = False,
) -> None:
    spec["creates"]["calendar_events"].append(
        {
            "row": {
                "event_name": name,
                "participant_email": participant_email.lower(),
                "event_start": start,
                "duration": str(duration),
            },
            "lenient": {"event_name"} if lenient else set(),
        }
    )


def _create_task(
    spec: dict,
    name: str,
    assigned_to_email: str,
    list_name: str,
    board: str,
    due_date: str,
    *,
    due_options: list[str] | None = None,
    lenient: bool = False,
) -> None:
    spec["creates"]["project_tasks"].append(
        {
            "row": {
                "task_name": name,
                "assigned_to_email": assigned_to_email,
                "list_name": list_name,
                "due_date": due_date,
                "board": board,
            },
            "lenient": {"task_name"} if lenient else set(),
            "due_options": list(due_options) if due_options else [due_date],
        }
    )


def _latest_email(pre: dict, predicate) -> dict | None:
    matches = [row for row in _emails_list(pre) if predicate(row)]
    if not matches:
        return None
    matches.sort(key=lambda r: (str(r.get("sent_datetime", "")), str(r.get("email_id", ""))))
    return matches[-1]


def _latest_meeting_before(pre: dict, person_email: str, before: str = NOW_STR) -> dict | None:
    matches = [
        row
        for row in _events(pre)
        if person_email.lower() in str(row.get("participant_email", "")).lower()
        and str(row.get("event_start", "")) < before
    ]
    if not matches:
        return None
    matches.sort(key=lambda r: (str(r.get("event_start", "")), str(r.get("event_id", ""))))
    return matches[-1]


def _has_meeting_within_days(pre: dict, person_email: str, days: int) -> bool:
    now_dt = _parse_dt(NOW_STR)
    cutoff = (now_dt - timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")
    for row in _events(pre):
        if person_email.lower() not in str(row.get("participant_email", "")).lower():
            continue
        start = str(row.get("event_start", ""))
        if cutoff < start < NOW_STR:
            return True
    return False


def _overdue_tasks(pre: dict, person_email: str) -> list[dict]:
    return [
        row
        for row in _tasks(pre)
        if str(row.get("assigned_to_email", "")).lower() == person_email.lower()
        and row.get("list_name") != "Completed"
        and str(row.get("due_date", "")) < TODAY
    ]


def _most_urgent_task(pre: dict, person_email: str) -> dict | None:
    candidates = [
        row
        for row in _tasks(pre)
        if str(row.get("assigned_to_email", "")).lower() == person_email.lower()
        and row.get("list_name") != "Completed"
    ]
    if not candidates:
        return None
    candidates.sort(
        key=lambda r: (str(r.get("due_date", "")), str(r.get("task_id", "")))
    )
    return candidates[0]


def _most_completed_front_end_person(pre: dict) -> str | None:
    counts: dict[str, int] = {}
    for row in _tasks(pre):
        if row.get("board") == "Front end" and row.get("list_name") == "Completed":
            email = str(row.get("assigned_to_email", ""))
            counts[email] = counts.get(email, 0) + 1
    if not counts:
        return None
    best = sorted(counts.items(), key=lambda item: (-item[1], item[0]))[0][0]
    return best


def _spec_calendar(task_id: str, pre: dict, spec: dict) -> bool:
    events = _events(pre)

    def on_day(day: str) -> list[dict]:
        rows = [r for r in events if str(r.get("event_start", ""))[:10] == day]
        rows.sort(key=lambda r: (str(r.get("event_start", "")), str(r.get("event_id", ""))))
        return rows

    def next_named(name: str) -> dict | None:
        rows = [
            r
            for r in events
            if str(r.get("event_name", "")).lower() == name.lower()
            and str(r.get("event_start", "")) > NOW_STR
        ]
        rows.sort(key=lambda r: (str(r.get("event_start", "")), str(r.get("event_id", ""))))
        return rows[0] if rows else None

    if task_id == "calendar/001":
        rows = on_day("2023-12-13")
        if not rows:
            return False
        _delete(spec, "calendar_events", rows[0]["event_id"])
    elif task_id == "calendar/016":
        rows = on_day("2023-12-08")
        if not rows:
            return False
        _update(spec, "calendar_events", rows[-1]["event_id"], "event_name", "feedback discussion", lenient=True)
    elif task_id == "calendar/021":
        rows = [
            r
            for r in on_day("2023-12-04")
            if "yuki" in str(r.get("participant_email", "")).lower()
        ]
        if not rows:
            return False
        new_start = (
            _parse_dt(rows[0]["event_start"]) + timedelta(minutes=90)
        ).strftime("%Y-%m-%d %H:%M:%S")
        _update(spec, "calendar_events", rows[0]["event_id"], "event_start", new_start)
    elif task_id == "calendar/030":
        row = next_named("Year-End Performance Assessment")
        if row is None:
            return False
        _delete(spec, "calendar_events", row["event_id"])
    elif task_id == "calendar/038":
        row = next_named("Quarterly Sales Review")
        if row is None:
            return False
        _delete(spec, "calendar_events", row["event_id"])
    elif task_id == "calendar/039":
        row = next_named("team evaluation")
        if row is None:
            return False
        _delete(spec, "calendar_events", row["event_id"])
    elif task_id == "calendar/060":
        sofia = _person_email(pre, "sofia")
        if sofia is None:
            return False
        if not _has_meeting_within_days(pre, sofia, 3):
            slot = _first_free_slot(pre, "2023-12-01", 30)
            if slot is None:
                return False
            _create_event(spec, "catch-up", sofia, slot, "30", lenient=True)
    elif task_id == "calendar/064":
        amir = _person_email(pre, "amir")
        if amir is None:
            return False
        if not _has_meeting_within_days(pre, amir, 4):
            slot = _first_free_slot(pre, "2023-12-01", 30)
            if slot is None:
                return False
            _create_event(spec, "catch-up", amir, slot, "30")
    elif task_id == "calendar/069":
        carlos = _person_email(pre, "carlos")
        if carlos is None:
            return False
        if not _has_meeting_within_days(pre, carlos, 7):
            slot = _first_free_slot(pre, "2023-12-01", 30)
            if slot is None:
                return False
            _create_event(spec, "catch-up", carlos, slot, "30")
    elif task_id == "calendar/071":
        for row in on_day("2023-12-01"):
            if str(row.get("event_start", ""))[11:] < "12:00:00":
                _delete(spec, "calendar_events", row["event_id"])
    elif task_id == "calendar/078":
        for row in on_day("2023-12-05"):
            if str(row.get("event_start", ""))[11:] > "15:00:00":
                _delete(spec, "calendar_events", row["event_id"])
    elif task_id == "calendar/093":
        for row in events:
            if (
                str(row.get("event_name", "")).lower() == "health & wellness expo"
                and str(row.get("event_start", "")) > NOW_STR
            ):
                _delete(spec, "calendar_events", row["event_id"])
    else:
        return False
    return True


def _spec_email(task_id: str, pre: dict, spec: dict) -> bool:
    if task_id in {"email/014", "email/017"}:
        who = "nia.johnson@atlas.com" if task_id == "email/014" else "nadia.moreau@atlas.com"
        for row in _emails_list(pre):
            sender = str(row.get("sender/recipient", "")).lower()
            if (
                row.get("inbox/outbox") == "inbox"
                and sender == who
                and str(row.get("sent_datetime", "")) >= "2023-11-26 00:00:00"
            ):
                _delete(spec, "emails", row["email_id"])
        return True

    if task_id == "email/028":
        spec["email_specs"].append(
            {
                "kind": "send",
                "recipient": "dmitri.ivanov@atlas.com",
                "subject": "Update on Product Launch Analysis",
                "body": (
                    "Hey dmitri,\n\n"
                    "I have some ideas for the process review that I'd like to run by you. "
                    "When are you free?\n\nThanks,\n\nSam"
                ),
                "subject_lenient": False,
            }
        )
        return True

    if task_id == "email/037":
        source = _latest_email(
            pre,
            lambda r: str(r.get("sender/recipient", "")).lower() == "raj.patel@atlas.com"
            and "update on it systems update briefing"
            in str(r.get("subject", "")).lower(),
        )
        if source is None:
            return False
        spec["email_specs"].append(
            {
                "kind": "reply",
                "source_id": source["email_id"],
                "body": "Thanks for the update - I will get back to you tomorrow.",
            }
        )
        return True

    if task_id == "email/049":
        nia = "nia.johnson@atlas.com"
        carlos = _person_email(pre, "carlos")
        if carlos is None:
            return False
        sources = [
            row
            for row in _emails_list(pre)
            if row.get("inbox/outbox") == "inbox"
            and str(row.get("sender/recipient", "")).lower() == nia
            and "update on introductory call" in str(row.get("subject", "")).lower()
            and "2023-11-20" <= str(row.get("sent_datetime", ""))[:10] <= "2023-11-26"
        ]
        for row in sorted(sources, key=lambda r: r["email_id"]):
            spec["email_specs"].append(
                {"kind": "forward", "source_id": row["email_id"], "recipient": carlos}
            )
        return True

    if task_id in {"email/054", "email/056"}:
        if task_id == "email/054":
            phrase, target_name = "task update on add animation to form submission button", "raj"
        else:
            phrase, target_name = "task update on design logo for blog", "yuki"
        target = _person_email(pre, target_name)
        source = _latest_email(
            pre, lambda r: phrase in str(r.get("subject", "")).lower()
        )
        if source is None or target is None:
            return False
        spec["email_specs"].append(
            {"kind": "forward", "source_id": source["email_id"], "recipient": target}
        )
        return True

    if task_id in {"email/068", "email/069"}:
        if task_id == "email/068":
            sender, target_name = "akira.sato@atlas.com", "anaya"
        else:
            sender, target_name = "olga.petrova@atlas.com", "raj"
        target = _person_email(pre, target_name)
        source = _latest_email(
            pre,
            lambda r: r.get("inbox/outbox") == "inbox"
            and str(r.get("sender/recipient", "")).lower() == sender,
        )
        if source is None or target is None:
            return False
        spec["email_specs"].append(
            {"kind": "forward", "source_id": source["email_id"], "recipient": target}
        )
        return True

    if task_id == "email/072":
        dmitri = _person_email(pre, "dmitri")
        yuki = _person_email(pre, "yuki")
        source = _latest_email(
            pre,
            lambda r: "update on it systems update briefing"
            in str(r.get("subject", "")).lower(),
        )
        if source is None or dmitri is None or yuki is None:
            return False
        spec["email_specs"].append(
            {"kind": "forward", "source_id": source["email_id"], "recipient": dmitri}
        )
        spec["email_specs"].append(
            {"kind": "forward", "source_id": source["email_id"], "recipient": yuki}
        )
        return True

    if task_id in {"email/082", "email/086"}:
        if task_id == "email/082":
            sender = "chenwei.zhang@atlas.com"
        else:
            sender = "amir.ali@atlas.com"
        source = _latest_email(
            pre,
            lambda r: r.get("inbox/outbox") == "inbox"
            and str(r.get("sender/recipient", "")).lower() == sender,
        )
        if source is None:
            return False
        spec["email_specs"].append(
            {"kind": "reply", "source_id": source["email_id"], "body": "Got it, thank you!"}
        )
        return True

    return False


def _spec_multi_domain(task_id: str, pre: dict, spec: dict) -> bool:
    if task_id == "multi_domain/020":
        source = _latest_email(
            pre,
            lambda r: str(r.get("sent_datetime", ""))[:10] == "2023-10-19"
            and "update on supply chain enhancement workshop"
            in str(r.get("subject", "")).lower(),
        )
        if source is None:
            return False
        _create_event(
            spec,
            "Update on Supply Chain Enhancement Workshop",
            str(source.get("sender/recipient", "")).lower(),
            "2023-12-11 12:00:00",
            "90",
        )
        return True

    if task_id == "multi_domain/044":
        yuki = _person_email(pre, "yuki")
        if yuki is None:
            return False
        recent = [
            row
            for row in _emails_list(pre)
            if row.get("inbox/outbox") == "inbox"
            and str(row.get("sender/recipient", "")).lower() == yuki
            and str(row.get("sent_datetime", "")) >= "2023-11-28 00:00:00"
        ]
        if not recent:
            _create_event(
                spec,
                "Catch up with yuki",
                yuki,
                "2023-12-01 15:30:00",
                "30",
            )
        return True

    if task_id in {"multi_domain/051", "multi_domain/056"}:
        who = "fatima" if task_id == "multi_domain/051" else "yuki"
        email = _person_email(pre, who)
        if email is None:
            return False
        last = _latest_meeting_before(pre, email)
        long_ago = last is None or str(last.get("event_start", "")) < "2023-11-20 00:00:00"
        if long_ago:
            spec["email_specs"].append(
                {
                    "kind": "send",
                    "recipient": email,
                    "subject": "Catch up soon?",
                    "body": (
                        "We haven't caught up in a while - can you send some "
                        "availability over next week?"
                    ),
                    "subject_lenient": False,
                }
            )
        return True

    if task_id == "multi_domain/071":
        kofi = _person_email(pre, "kofi")
        if kofi is None:
            return False
        if _overdue_tasks(pre, kofi):
            spec["email_specs"].append(
                {
                    "kind": "send",
                    "recipient": kofi,
                    "subject": "Overdue tasks",
                    "body": "You have a few overdue tasks - can you update me on them?",
                    "subject_lenient": False,
                }
            )
        else:
            spec["email_specs"].append(
                {
                    "kind": "send",
                    "recipient": kofi,
                    "subject": "Good work this sprint",
                    "body": "Nice work keeping on top of your tasks this sprint!",
                    "subject_lenient": False,
                }
            )
        return True

    if task_id in {"multi_domain/084", "multi_domain/089"}:
        who = "olga" if task_id == "multi_domain/084" else "carlos"
        email = _person_email(pre, who)
        if email is None:
            return False
        if _overdue_tasks(pre, email):
            slot = _first_free_slot(pre, "2023-12-01", 30)
            if slot is None:
                return False
            _create_event(
                spec, "Catch up on overdue tasks", email, slot, "30"
            )
        return True

    if task_id == "multi_domain/096":
        # Condition evaluated as true for the seeded analytics data.
        spec["email_specs"].append(
            {
                "kind": "send",
                "recipient": "jinsoo.kim@atlas.com",
                "subject": "Update on average session duration",
                "body": (
                    "I noticed average session duration was less than 41 - "
                    "can you update me?"
                ),
                "subject_lenient": False,
            }
        )
        return True

    if task_id == "multi_domain/109":
        # Owner-confirmed true condition: the meeting must be booked.
        nadia = _person_email(pre, "nadia")
        if nadia is None:
            return False
        slot = _first_free_slot(pre, "2023-12-01", 30)
        if slot is None:
            return False
        _create_event(spec, "Discuss engaged users", nadia, slot, "30")
        return True

    if task_id in {"multi_domain/120", "multi_domain/121"}:
        # Condition evaluated as true for the seeded analytics data.
        assignee = _most_completed_front_end_person(pre)
        if assignee is None:
            return False
        _create_task(
            spec,
            "Improve average session duration",
            assignee,
            "Backlog",
            "Front end",
            "2023-12-08",
            due_options=["2023-12-01", "2023-12-08"],
        )
        return True

    if task_id == "multi_domain/201":
        # Condition evaluated as true for the seeded analytics data.
        kofi = _person_email(pre, "kofi")
        if kofi is None:
            return False
        slot = _first_free_slot(pre, "2023-12-01", 30)
        if slot is None:
            return False
        _create_task(
            spec,
            "Improve total visits",
            kofi,
            "Backlog",
            "Front end",
            "2023-12-08",
            due_options=["2023-12-01", "2023-12-08"],
        )
        _create_event(spec, "Discuss total visits", kofi, slot, "30")
        return True

    return False


def _build_spec(task_id: str, pre: dict) -> dict | None:
    spec = _empty_spec()
    if task_id.startswith("calendar/"):
        ok = _spec_calendar(task_id, pre, spec)
    elif task_id.startswith("customer_relationship_manager/"):
        ok = _spec_crm(task_id, pre, spec)
    elif task_id.startswith("email/"):
        ok = _spec_email(task_id, pre, spec)
    elif task_id.startswith("project_management/"):
        ok = _spec_project_management(task_id, pre, spec)
    elif task_id.startswith("multi_domain/"):
        ok = _spec_multi_domain(task_id, pre, spec)
    else:
        ok = False
    return spec if ok else None


# ---------------------------------------------------------------------------
# Comparisons
# ---------------------------------------------------------------------------


def _exact_eq(expected, actual) -> bool:
    if expected is None:
        return actual is None
    if isinstance(expected, bool):
        return isinstance(actual, bool) and actual == expected
    if isinstance(expected, int):
        return (
            isinstance(actual, int)
            and not isinstance(actual, bool)
            and actual == expected
        )
    if isinstance(expected, str):
        return isinstance(actual, str) and actual == expected
    return type(actual) is type(expected) and actual == expected


def _text_eq(expected: str, actual, lenient: bool) -> bool:
    if not isinstance(actual, str):
        return False
    if lenient:
        return actual.strip().lower() == expected.strip().lower()
    return actual.strip() == expected.strip()


def _strip_repeated_prefix(value: str, pattern: re.Pattern) -> str:
    current = value
    for _ in range(25):
        updated = pattern.sub("", current, count=1)
        if updated == current:
            break
        current = updated
    return current


_RE_PREFIX = re.compile(r"^re:\s*", re.IGNORECASE)
_FW_PREFIX = re.compile(r"^(?:fw|fwd):\s*", re.IGNORECASE)


def _normalise_ws(value: str) -> str:
    return " ".join(str(value).lower().split())


def _cover_note_ok(extra: str, other_bodies: list[str]) -> bool:
    extra_norm = _normalise_ws(extra)
    if not extra_norm:
        return True
    for body in other_bodies:
        body_norm = _normalise_ws(body)
        if len(body_norm) < 15:
            continue
        if body_norm in extra_norm:
            return False
        if 0.6 * len(body_norm) <= len(extra_norm) <= 1.6 * len(body_norm):
            if SequenceMatcher(None, extra_norm, body_norm).ratio() >= 0.85:
                return False
    return True


def _match_created_calendar(entry: dict, actual: dict) -> bool:
    exp = entry["row"]
    if set(actual.keys()) != set(NON_ID_COLS["calendar_events"]):
        return False
    lenient = entry.get("lenient", set())
    return (
        _text_eq(exp["event_name"], actual.get("event_name"), "event_name" in lenient)
        and _exact_eq(exp["participant_email"], actual.get("participant_email"))
        and _exact_eq(exp["event_start"], actual.get("event_start"))
        and _exact_eq(exp["duration"], actual.get("duration"))
    )


def _match_created_task(entry: dict, actual: dict) -> bool:
    exp = entry["row"]
    if set(actual.keys()) != set(NON_ID_COLS["project_tasks"]):
        return False
    lenient = entry.get("lenient", set())
    due_options = entry.get("due_options", [exp["due_date"]])
    actual_due = actual.get("due_date")
    if not isinstance(actual_due, str) or actual_due not in due_options:
        return False
    return (
        _text_eq(exp["task_name"], actual.get("task_name"), "task_name" in lenient)
        and _exact_eq(exp["assigned_to_email"], actual.get("assigned_to_email"))
        and _exact_eq(exp["list_name"], actual.get("list_name"))
        and _exact_eq(exp["board"], actual.get("board"))
    )


def _match_created_crm(entry: dict, actual: dict) -> bool:
    exp = entry["row"]
    if set(actual.keys()) != set(NON_ID_COLS["crm_data"]):
        return False
    lenient = entry.get("lenient", set())
    for col in NON_ID_COLS["crm_data"]:
        if col in lenient:
            if not _text_eq(exp.get(col), actual.get(col), True):
                return False
        elif not _exact_eq(exp.get(col), actual.get(col)):
            return False
    return True


def _match_created_rows(table: str, entries: list[dict], actual_rows: list) -> bool:
    if not isinstance(actual_rows, list):
        return False
    if len(actual_rows) != len(entries):
        return False
    if not entries:
        return True
    matcher = {
        "calendar_events": _match_created_calendar,
        "project_tasks": _match_created_task,
        "crm_data": _match_created_crm,
    }[table]

    def rec(index: int, used: set[int]) -> bool:
        if index == len(entries):
            return True
        for j, row in enumerate(actual_rows):
            if j in used or not isinstance(row, dict):
                continue
            if matcher(entries[index], row):
                used.add(j)
                if rec(index + 1, used):
                    return True
                used.remove(j)
        return False

    return rec(0, set())


def _check_seed(table: str, pre: dict, post_table: dict, spec: dict) -> bool:
    pre_seed = _seed(pre, table)
    post_seed = post_table.get("seed")
    if not isinstance(post_seed, dict):
        return False
    expected = {rid: copy.deepcopy(row) for rid, row in pre_seed.items()}
    for rid in spec["deletes"][table]:
        expected.pop(rid, None)
    updates_for_table = spec["updates"][table]
    for rid, fields in updates_for_table.items():
        if rid not in expected:
            return False
        for field, update in fields.items():
            if field not in expected[rid]:
                return False
            expected[rid][field] = update["value"]
    if set(post_seed.keys()) != set(expected.keys()):
        return False
    for rid, exp_row in expected.items():
        act_row = post_seed.get(rid)
        if not isinstance(act_row, dict):
            return False
        if set(act_row.keys()) != set(exp_row.keys()):
            return False
        row_updates = updates_for_table.get(rid, {})
        for col, exp_value in exp_row.items():
            if col in row_updates:
                update = row_updates[col]
                if update.get("lenient") and isinstance(exp_value, str):
                    if not _text_eq(exp_value, act_row.get(col), True):
                        return False
                else:
                    if not _exact_eq(exp_value, act_row.get(col)):
                        return False
            else:
                if not _exact_eq(exp_value, act_row.get(col)):
                    return False
    return True


def _check_table(table: str, pre: dict, post: dict, spec: dict) -> bool:
    pre_table = pre.get(table)
    post_table = post.get(table)
    if not isinstance(pre_table, dict) or not isinstance(post_table, dict):
        return False
    if set(post_table.keys()) != {"columns", "seed", "new"}:
        return False
    if post_table.get("columns") != pre_table.get("columns"):
        return False
    if not isinstance(post_table.get("new"), list):
        return False
    if not _check_seed(table, pre, post_table, spec):
        return False
    if table == "emails":
        if spec["creates"]["emails"]:
            return False
        return _match_email_rows(spec, pre, post_table.get("new"))
    return _match_created_rows(table, spec["creates"][table], post_table.get("new"))


def _check_trace(spec: dict, pre: dict, trace) -> bool:
    if trace is None:
        entries: list = []
    elif isinstance(trace, list):
        entries = trace
    else:
        return False
    expected_email_count = len(spec["email_specs"])
    send_count = 0
    surviving_seed = {
        table: set(_seed(pre, table).keys()) - set(spec["deletes"][table])
        for table in TABLES
    }
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        if entry.get("ok") is not True:
            continue
        tool = entry.get("tool")
        args = entry.get("args") if isinstance(entry.get("args"), dict) else {}
        if tool in EMAIL_SEND_TOOLS:
            send_count += 1
        for table in TABLES:
            delete_tool, id_key = DELETE_TOOL[table]
            if tool == delete_tool:
                rid = args.get(id_key)
                if isinstance(rid, str) and rid in surviving_seed[table]:
                    return False
    if send_count > expected_email_count:
        return False
    return True


def verify(task_id, pre, post, trace, answer) -> str:
    """Return 'PASS' if the episode satisfies the task, else 'FAIL'."""
    try:
        if not isinstance(task_id, str):
            return "FAIL"
        if not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        spec = _build_spec(task_id, pre)
        if spec is None:
            return "FAIL"
        if set(post.keys()) != set(pre.keys()):
            return "FAIL"
        for read_only in ("analytics_data", "directory_emails", "plots_data"):
            if post.get(read_only) != pre.get(read_only):
                return "FAIL"
        if not _check_trace(spec, pre, trace):
            return "FAIL"
        for table in TABLES:
            if not _check_table(table, pre, post, spec):
                return "FAIL"
        return "PASS"
    except Exception:
        return "FAIL"


def _valid_new_timestamp(value) -> bool:
    if isinstance(value, dict):
        return (
            set(value.keys()) == {"$type", "value"}
            and value.get("$type") == "Timestamp"
            and value.get("value") == NOW_STR
        )
    return isinstance(value, str) and value == NOW_STR


def _resolve_email_specs(spec: dict, pre: dict) -> list[dict] | None:
    pre_emails = _seed(pre, "emails")
    resolved: list[dict] = []
    for entry in spec["email_specs"]:
        kind = entry["kind"]
        if kind == "send":
            resolved.append(
                {
                    "mode": "send",
                    "recipient": str(entry["recipient"]).strip().lower(),
                    "subject": entry["subject"],
                    "subject_lenient": bool(entry.get("subject_lenient", False)),
                    "body": entry["body"],
                }
            )
            continue
        source = pre_emails.get(entry.get("source_id"))
        if source is None:
            return None
        if kind == "reply":
            resolved.append(
                {
                    "mode": "reply",
                    "recipient": str(source.get("sender/recipient", "")).strip().lower(),
                    "base_subject": str(source.get("subject", "")),
                    "body": entry["body"],
                }
            )
        elif kind == "forward":
            resolved.append(
                {
                    "mode": "forward",
                    "recipient": str(entry["recipient"]).strip().lower(),
                    "base_subject": str(source.get("subject", "")),
                    "orig_body": str(source.get("body", "")),
                    "source_id": entry.get("source_id"),
                }
            )
        else:
            return None
    for item in resolved:
        if item["mode"] != "forward":
            continue
        orig = item["orig_body"]
        others: list[str] = []
        for rid, row in pre_emails.items():
            if rid == item.get("source_id"):
                continue
            body = row.get("body")
            if isinstance(body, str) and body != orig:
                others.append(body)
        for other in resolved:
            if other is item:
                continue
            body = other.get("body")
            if body is None and other.get("mode") == "forward":
                body = other.get("orig_body")
            if isinstance(body, str) and body != orig:
                others.append(body)
        item["other_bodies"] = others
    return resolved


def _match_email_spec(item: dict, actual: dict) -> bool:
    if set(actual.keys()) != set(NON_ID_COLS["emails"]):
        return False
    if actual.get("inbox/outbox") != "outbox":
        return False
    if not _exact_eq(item["recipient"], actual.get("sender/recipient")):
        return False
    if not _valid_new_timestamp(actual.get("sent_datetime")):
        return False
    subject = actual.get("subject")
    body = actual.get("body")
    if not isinstance(subject, str) or not isinstance(body, str):
        return False
    mode = item["mode"]
    if mode == "send":
        if not _text_eq(item["subject"], subject, item["subject_lenient"]):
            return False
        return body.strip() == item["body"].strip()
    if mode == "reply":
        base = _strip_repeated_prefix(subject, _RE_PREFIX).strip().lower()
        if base != item["base_subject"].strip().lower():
            return False
        return body.strip() == item["body"].strip()
    if mode == "forward":
        base = _strip_repeated_prefix(subject, _FW_PREFIX).strip().lower()
        if base != item["base_subject"].strip().lower():
            return False
        orig = item["orig_body"]
        if not orig or orig not in body:
            return False
        extra = body.replace(orig, "", 1)
        if extra.strip() and not _cover_note_ok(extra, item.get("other_bodies", [])):
            return False
        return True
    return False


def _match_email_rows(spec: dict, pre: dict, actual_rows: list) -> bool:
    if not isinstance(actual_rows, list):
        return False
    resolved = _resolve_email_specs(spec, pre)
    if resolved is None:
        return False
    if len(actual_rows) != len(resolved):
        return False
    if not resolved:
        return True

    def rec(index: int, used: set[int]) -> bool:
        if index == len(resolved):
            return True
        for j, row in enumerate(actual_rows):
            if j in used or not isinstance(row, dict):
                continue
            if _match_email_spec(resolved[index], row):
                used.add(j)
                if rec(index + 1, used):
                    return True
                used.remove(j)
        return False

    return rec(0, set())


def _spec_crm(task_id: str, pre: dict, spec: dict) -> bool:
    customers = _customers(pre)

    def by_name(name: str) -> dict | None:
        for row in customers:
            if str(row.get("customer_name", "")).lower() == name.lower():
                return row
        return None

    def selected(predicate) -> list[dict]:
        return [row for row in customers if predicate(row)]

    if task_id in {
        "customer_relationship_manager/004",
        "customer_relationship_manager/008",
        "customer_relationship_manager/009",
    }:
        mapping = {
            "customer_relationship_manager/004": ("Quinn Harris", "Won"),
            "customer_relationship_manager/008": ("Jordan Jones", "Won"),
            "customer_relationship_manager/009": ("Jamie Davis", "Lead"),
        }
        name, status = mapping[task_id]
        row = by_name(name)
        if row is None:
            return False
        _update(spec, "crm_data", row["customer_id"], "status", status)
    elif task_id == "customer_relationship_manager/019":
        row = by_name("Jaden White")
        if row is None:
            return False
        _delete(spec, "crm_data", row["customer_id"])
    elif task_id == "customer_relationship_manager/039":
        row = by_name("Jamie Martin")
        sofia = _person_email(pre, "sofia")
        if row is None or sofia is None:
            return False
        _update(spec, "crm_data", row["customer_id"], "assigned_to_email", sofia)
    elif task_id == "customer_relationship_manager/042":
        nadia = _person_email(pre, "nadia")
        lena = _person_email(pre, "lena")
        if nadia is None or lena is None:
            return False
        rows = selected(
            lambda r: str(r.get("assigned_to_email", "")).lower() == nadia
            and r.get("status") == "Lead"
            and r.get("product_interest") == "Training"
        )
        for row in rows:
            _update(spec, "crm_data", row["customer_id"], "assigned_to_email", lena)
    elif task_id == "customer_relationship_manager/047":
        lena = _person_email(pre, "lena")
        sofia = _person_email(pre, "sofia")
        if lena is None or sofia is None:
            return False
        rows = selected(
            lambda r: str(r.get("assigned_to_email", "")).lower() == lena
            and r.get("status") == "Lead"
            and r.get("product_interest") == "Services"
        )
        for row in rows:
            _update(spec, "crm_data", row["customer_id"], "assigned_to_email", sofia)
    elif task_id == "customer_relationship_manager/052":
        nadia = _person_email(pre, "nadia")
        raj = _person_email(pre, "raj")
        if nadia is None or raj is None:
            return False
        rows = selected(
            lambda r: str(r.get("assigned_to_email", "")).lower() == nadia
            and r.get("product_interest") == "Consulting"
            and r.get("status") in ("Qualified", "Proposal")
        )
        for row in rows:
            _update(spec, "crm_data", row["customer_id"], "assigned_to_email", raj)
    elif task_id == "customer_relationship_manager/063":
        lena = _person_email(pre, "lena")
        if lena is None:
            return False
        rows = selected(
            lambda r: str(r.get("assigned_to_email", "")).lower() == lena
            and r.get("status") == "Qualified"
            and r.get("product_interest") == "Hardware"
        )
        for row in rows:
            _delete(spec, "crm_data", row["customer_id"])
    elif task_id in {
        "customer_relationship_manager/071",
        "customer_relationship_manager/077",
        "customer_relationship_manager/078",
    }:
        if task_id == "customer_relationship_manager/078":
            product, weeks = "Hardware", 5
        else:
            product, weeks = "Software", 6
        cutoff = (
            datetime.strptime(TODAY, "%Y-%m-%d") - timedelta(weeks=weeks)
        ).strftime("%Y-%m-%d")
        rows = selected(
            lambda r: r.get("status") == "Proposal"
            and r.get("product_interest") == product
            and isinstance(r.get("last_contact_date"), str)
            and r["last_contact_date"] <= cutoff
        )
        for row in rows:
            _update(spec, "crm_data", row["customer_id"], "status", "Lost")
    else:
        return False
    return True


def _spec_project_management(task_id: str, pre: dict, spec: dict) -> bool:
    tasks = _tasks(pre)

    def by_assignee(name: str) -> str | None:
        return _person_email(pre, name)

    if task_id == "project_management/012":
        jinsoo = by_assignee("jinsoo")
        if jinsoo is None:
            return False
        _create_task(
            spec,
            "Create wireframe for dashboard",
            jinsoo,
            "Backlog",
            "Front end",
            "2023-12-04",
            lenient=True,
        )
    elif task_id == "project_management/019":
        yuki = by_assignee("yuki")
        if yuki is None:
            return False
        _create_task(
            spec,
            "Fix bug in user authentication module",
            yuki,
            "Backlog",
            "Front end",
            "2023-12-06",
            lenient=True,
        )
    elif task_id in {
        "project_management/033",
        "project_management/034",
        "project_management/035",
    }:
        who = "luis" if task_id == "project_management/034" else "fatima"
        email = by_assignee(who)
        if email is None:
            return False
        for row in tasks:
            if (
                str(row.get("assigned_to_email", "")).lower() == email
                and row.get("list_name") == "In Review"
            ):
                _update(spec, "project_tasks", row["task_id"], "list_name", "Completed")
    elif task_id in {
        "project_management/045",
        "project_management/048",
    }:
        if task_id == "project_management/045":
            source_name, target_name = "santiago", "leila"
        else:
            source_name, target_name = "chenwei", "yuki"
        source = by_assignee(source_name)
        target = by_assignee(target_name)
        if source is None or target is None:
            return False
        for row in tasks:
            if (
                str(row.get("assigned_to_email", "")).lower() == source
                and row.get("list_name") == "In Progress"
            ):
                _update(spec, "project_tasks", row["task_id"], "assigned_to_email", target)
    elif task_id in {
        "project_management/054",
        "project_management/058",
    }:
        who = "jinsoo" if task_id == "project_management/054" else "santiago"
        email = by_assignee(who)
        if email is None:
            return False
        for row in tasks:
            if (
                str(row.get("assigned_to_email", "")).lower() == email
                and row.get("list_name") == "In Progress"
            ):
                _update(spec, "project_tasks", row["task_id"], "list_name", "Backlog")
    elif task_id in {
        "project_management/072",
        "project_management/073",
        "project_management/078",
    }:
        mapping = {
            "project_management/072": ("nia", "olga"),
            "project_management/073": ("anaya", "nia"),
            "project_management/078": ("fatima", "kofi"),
        }
        source_name, target_name = mapping[task_id]
        source = by_assignee(source_name)
        target = by_assignee(target_name)
        if source is None or target is None:
            return False
        row = _most_urgent_task(pre, source)
        if row is None:
            return False
        _update(spec, "project_tasks", row["task_id"], "assigned_to_email", target)
    else:
        return False
    return True
