"""Deterministic end-state verifier for the workplace tool-use tasks."""

from __future__ import annotations

from collections import Counter
from copy import deepcopy
from datetime import datetime, timedelta
import re
from typing import Any


NOW = datetime(2023, 11, 30)
TOMORROW = "2023-12-01"


class _AnyText:
    pass


class _Contains:
    def __init__(self, text: str):
        self.text = text


class _Subject:
    def __init__(self, kind: str, text: str):
        self.kind = kind
        self.text = text


class _ReplyBody:
    def __init__(self, reply: str, original: str):
        self.reply = reply
        self.original = original


ANY_TEXT = _AnyText()


def _concrete(value: Any) -> Any:
    if isinstance(value, _AnyText):
        return "test-id-or-timestamp"
    if isinstance(value, _Contains):
        return value.text
    if isinstance(value, _Subject):
        return value.text
    if isinstance(value, _ReplyBody):
        return value.reply
    if isinstance(value, dict):
        return {key: _concrete(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_concrete(item) for item in value]
    return value


def _table(state: dict, name: str) -> dict:
    table = state[name]
    if not isinstance(table, dict):
        raise ValueError("bad table")
    if not isinstance(table.get("seed"), dict) or not isinstance(table.get("new"), list):
        raise ValueError("bad table contents")
    return table


def _rows(state: dict, table: str) -> dict:
    return _table(state, table)["seed"]


def _update(state: dict, table: str, row_id: str, field: str, value: Any) -> None:
    _rows(state, table)[row_id][field] = value


def _delete(state: dict, table: str, row_id: str) -> None:
    del _rows(state, table)[row_id]


def _add(state: dict, table: str, row: dict) -> None:
    _table(state, table)["new"].append(row)


def _new_event(name: str, participant: str, start: str, duration: int) -> dict:
    return {
        "event_id": ANY_TEXT,
        "event_name": name,
        "participant_email": participant,
        "event_start": start,
        "duration": str(duration),
    }


def _new_task(name: str, assignee: str, due: str) -> dict:
    return {
        "task_id": ANY_TEXT,
        "task_name": name,
        "assigned_to_email": assignee,
        "list_name": "Backlog",
        "due_date": due,
        "board": "Front end",
    }


def _new_email(recipient: str, subject: Any, body: Any) -> dict:
    return {
        "email_id": ANY_TEXT,
        "inbox/outbox": "outbox",
        "sender/recipient": recipient,
        "subject": subject,
        "sent_datetime": ANY_TEXT,
        "body": body,
    }


def _event_sort_key(row: dict) -> tuple:
    return row["event_start"], row["event_id"]


def _events_on(state: dict, day: str) -> list[dict]:
    return sorted(
        (row for row in _rows(state, "calendar_events").values() if row["event_start"].startswith(day)),
        key=_event_sort_key,
    )


def _next_event(state: dict, name: str) -> dict:
    candidates = [
        row
        for row in _rows(state, "calendar_events").values()
        if row["event_name"].casefold() == name.casefold()
        and row["event_start"] >= "2023-11-30 00:00:00"
    ]
    return min(candidates, key=_event_sort_key)


def _first_free_slot(state: dict, day: str, minutes: int = 30) -> str:
    cursor = datetime.fromisoformat(day + " 09:00:00")
    close = datetime.fromisoformat(day + " 18:00:00")
    events = []
    for row in _rows(state, "calendar_events").values():
        start = datetime.fromisoformat(row["event_start"])
        end = start + timedelta(minutes=int(row["duration"]))
        if start.date().isoformat() == day or end.date().isoformat() == day:
            events.append((start, end))
    for start, end in sorted(events):
        if end <= cursor:
            continue
        if cursor + timedelta(minutes=minutes) <= start:
            break
        cursor = max(cursor, end)
    if cursor + timedelta(minutes=minutes) > close:
        raise ValueError("no free slot")
    return cursor.strftime("%Y-%m-%d %H:%M:%S")


def _latest_email(state: dict, *, sender: str | None = None, subject: str | None = None) -> dict:
    candidates = []
    for row in _rows(state, "emails").values():
        if row["inbox/outbox"].casefold() != "inbox":
            continue
        if sender is not None and sender.casefold() not in row["sender/recipient"].casefold():
            continue
        if subject is not None and row["subject"].casefold() != subject.casefold():
            continue
        candidates.append(row)
    return max(candidates, key=lambda row: (row["sent_datetime"], row["email_id"]))


def _forward(state: dict, source: dict, recipients: list[str]) -> None:
    for recipient in recipients:
        _add(
            state,
            "emails",
            _new_email(
                recipient,
                _Subject("forward", source["subject"]),
                _Contains(source["body"]),
            ),
        )


def _reply(state: dict, source: dict, body: str) -> None:
    _add(
        state,
        "emails",
        _new_email(
            source["sender/recipient"],
            _Subject("reply", source["subject"]),
            _ReplyBody(body, source["body"]),
        ),
    )


def _reassign_matching(
    state: dict,
    table: str,
    assignee: str,
    new_assignee: str,
    **filters: str,
) -> None:
    id_field = "customer_id" if table == "crm_data" else "task_id"
    for row_id, row in list(_rows(state, table).items()):
        if row["assigned_to_email"].casefold() != assignee.casefold():
            continue
        if all(row[key].casefold() == value.casefold() for key, value in filters.items()):
            _update(state, table, row_id, "assigned_to_email", new_assignee)
        if id_field not in row:
            raise ValueError("bad row")


def _move_tasks(state: dict, assignee: str, old_list: str, new_list: str) -> None:
    for row_id, row in list(_rows(state, "project_tasks").items()):
        if (
            row["assigned_to_email"].casefold() == assignee.casefold()
            and row["list_name"].casefold() == old_list.casefold()
        ):
            _update(state, "project_tasks", row_id, "list_name", new_list)


def _most_urgent_open_task(state: dict, assignee: str) -> dict:
    return min(
        (
            row
            for row in _rows(state, "project_tasks").values()
            if row["assigned_to_email"].casefold() == assignee.casefold()
            and row["list_name"].casefold() != "completed"
        ),
        key=lambda row: (row["due_date"], row["task_id"]),
    )


def _has_overdue_tasks(state: dict, assignee: str) -> bool:
    return any(
        row["assigned_to_email"].casefold() == assignee.casefold()
        and row["list_name"].casefold() != "completed"
        and row["due_date"] < "2023-11-30"
        for row in _rows(state, "project_tasks").values()
    )


def _expected(task_id: str, pre: dict) -> dict:
    state = deepcopy(pre)

    if task_id == "calendar/001":
        _delete(state, "calendar_events", _events_on(state, "2023-12-13")[0]["event_id"])
    elif task_id == "calendar/016":
        row = _events_on(state, "2023-12-08")[-1]
        _update(state, "calendar_events", row["event_id"], "event_name", "feedback discussion")
    elif task_id == "calendar/021":
        row = min(
            (
                row
                for row in _events_on(state, "2023-12-04")
                if "yuki.tanaka@atlas.com" == row["participant_email"].casefold()
            ),
            key=_event_sort_key,
        )
        start = datetime.fromisoformat(row["event_start"]) + timedelta(minutes=90)
        _update(state, "calendar_events", row["event_id"], "event_start", start.strftime("%Y-%m-%d %H:%M:%S"))
    elif task_id in {"calendar/030", "calendar/038", "calendar/039"}:
        names = {
            "calendar/030": "Year-End Performance Assessment",
            "calendar/038": "Quarterly Sales Review",
            "calendar/039": "team evaluation",
        }
        _delete(state, "calendar_events", _next_event(state, names[task_id])["event_id"])
    elif task_id in {"calendar/060", "calendar/064", "calendar/069"}:
        settings = {
            "calendar/060": ("sofia.santos@atlas.com", 3),
            "calendar/064": ("amir.ali@atlas.com", 4),
            "calendar/069": ("carlos.rodriguez@atlas.com", 7),
        }
        participant, days = settings[task_id]
        cutoff = (NOW - timedelta(days=days)).date().isoformat()
        met = any(
            row["participant_email"].casefold() == participant
            and cutoff <= row["event_start"][:10] <= "2023-11-30"
            for row in _rows(state, "calendar_events").values()
        )
        if not met:
            start = _first_free_slot(state, TOMORROW)
            _add(state, "calendar_events", _new_event("catch-up", participant, start, 30))
    elif task_id == "calendar/071":
        for row in list(_events_on(state, TOMORROW)):
            if row["event_start"][11:16] < "12:00":
                _delete(state, "calendar_events", row["event_id"])
    elif task_id == "calendar/078":
        for row in list(_events_on(state, "2023-12-05")):
            if row["event_start"][11:16] > "15:00":
                _delete(state, "calendar_events", row["event_id"])
    elif task_id == "calendar/093":
        for row_id, row in list(_rows(state, "calendar_events").items()):
            if (
                row["event_name"].casefold() == "health & wellness expo"
                and row["event_start"] >= "2023-11-30 00:00:00"
            ):
                _delete(state, "calendar_events", row_id)

    elif task_id in {
        "customer_relationship_manager/004",
        "customer_relationship_manager/008",
        "customer_relationship_manager/009",
        "customer_relationship_manager/019",
        "customer_relationship_manager/039",
    }:
        settings = {
            "customer_relationship_manager/004": ("Quinn Harris", "status", "Won"),
            "customer_relationship_manager/008": ("Jordan Jones", "status", "Won"),
            "customer_relationship_manager/009": ("Jamie Davis", "status", "Lead"),
            "customer_relationship_manager/019": ("Jaden White", "delete", None),
            "customer_relationship_manager/039": ("Jamie Martin", "assigned_to_email", "sofia.santos@atlas.com"),
        }
        name, field, value = settings[task_id]
        matches = [row for row in _rows(state, "crm_data").values() if row["customer_name"].casefold() == name.casefold()]
        if len(matches) != 1:
            raise ValueError("ambiguous customer")
        if field == "delete":
            _delete(state, "crm_data", matches[0]["customer_id"])
        else:
            _update(state, "crm_data", matches[0]["customer_id"], field, value)
    elif task_id in {"customer_relationship_manager/042", "customer_relationship_manager/047"}:
        settings = {
            "customer_relationship_manager/042": ("nadia.moreau@atlas.com", "lena.schmidt@atlas.com", "Training"),
            "customer_relationship_manager/047": ("lena.schmidt@atlas.com", "sofia.santos@atlas.com", "Services"),
        }
        old, new, product = settings[task_id]
        _reassign_matching(state, "crm_data", old, new, status="Lead", product_interest=product)
    elif task_id == "customer_relationship_manager/052":
        for row_id, row in list(_rows(state, "crm_data").items()):
            if (
                row["assigned_to_email"].casefold() == "nadia.moreau@atlas.com"
                and row["product_interest"].casefold() == "consulting"
                and row["status"].casefold() in {"qualified", "proposal"}
            ):
                _update(state, "crm_data", row_id, "assigned_to_email", "raj.patel@atlas.com")
    elif task_id == "customer_relationship_manager/063":
        for row_id, row in list(_rows(state, "crm_data").items()):
            if (
                row["assigned_to_email"].casefold() == "lena.schmidt@atlas.com"
                and row["status"].casefold() == "qualified"
                and row["product_interest"].casefold() == "hardware"
            ):
                _delete(state, "crm_data", row_id)
    elif task_id in {
        "customer_relationship_manager/071",
        "customer_relationship_manager/077",
        "customer_relationship_manager/078",
    }:
        product = "Hardware" if task_id.endswith("/078") else "Software"
        cutoff = "2023-10-26" if product == "Hardware" else "2023-10-19"
        for row_id, row in list(_rows(state, "crm_data").items()):
            if (
                row["product_interest"].casefold() == product.casefold()
                and row["status"].casefold() == "proposal"
                and row["last_contact_date"] <= cutoff
            ):
                _update(state, "crm_data", row_id, "status", "Lost")

    elif task_id in {"email/014", "email/017"}:
        sender = "nia.johnson@atlas.com" if task_id.endswith("/014") else "nadia.moreau@atlas.com"
        for row_id, row in list(_rows(state, "emails").items()):
            if (
                row["inbox/outbox"].casefold() == "inbox"
                and row["sender/recipient"].casefold() == sender
                and "2023-11-26" <= row["sent_datetime"][:10] <= "2023-11-30"
            ):
                _delete(state, "emails", row_id)
    elif task_id == "email/028":
        _add(
            state,
            "emails",
            _new_email(
                "dmitri.ivanov@atlas.com",
                "Update on Product Launch Analysis",
                "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam",
            ),
        )
    elif task_id == "email/037":
        source = _latest_email(state, sender="raj.patel@atlas.com", subject="Update on IT Systems Update Briefing")
        _reply(state, source, "Thanks for the update - I will get back to you tomorrow.")
    elif task_id == "email/049":
        candidates = [
            row
            for row in _rows(state, "emails").values()
            if row["inbox/outbox"].casefold() == "inbox"
            and row["sender/recipient"].casefold() == "nia.johnson@atlas.com"
            and row["subject"].casefold() == "update on introductory call"
            and "2023-11-20" <= row["sent_datetime"][:10] <= "2023-11-26"
        ]
        for source in candidates:
            _forward(state, source, ["carlos.rodriguez@atlas.com"])
    elif task_id == "email/054":
        source = _latest_email(state, subject="Task Update on Add animation to form submission button")
        _forward(state, source, ["raj.patel@atlas.com"])
    elif task_id == "email/056":
        source = _latest_email(state, subject="Task Update on Design logo for blog")
        _forward(state, source, ["yuki.tanaka@atlas.com"])
    elif task_id == "email/068":
        _forward(state, _latest_email(state, sender="akira.sato@atlas.com"), ["anaya.patel@atlas.com"])
    elif task_id == "email/069":
        _forward(state, _latest_email(state, sender="olga.petrova@atlas.com"), ["raj.patel@atlas.com"])
    elif task_id == "email/072":
        source = _latest_email(state, subject="Update on IT Systems Update Briefing")
        _forward(state, source, ["dmitri.ivanov@atlas.com", "yuki.tanaka@atlas.com"])
    elif task_id in {"email/082", "email/086"}:
        sender = "chenwei.zhang@atlas.com" if task_id.endswith("/082") else "amir.ali@atlas.com"
        _reply(state, _latest_email(state, sender=sender), "Got it, thank you!")

    elif task_id == "multi_domain/020":
        candidates = [
            row
            for row in _rows(state, "emails").values()
            if row["sent_datetime"][:10] == "2023-10-19"
            and row["subject"].casefold() == "update on supply chain enhancement workshop"
        ]
        if len(candidates) != 1:
            raise ValueError("ambiguous source email")
        _add(
            state,
            "calendar_events",
            _new_event(
                "Update on Supply Chain Enhancement Workshop",
                candidates[0]["sender/recipient"],
                "2023-12-11 12:00:00",
                90,
            ),
        )
    elif task_id == "multi_domain/044":
        recent = any(
            row["inbox/outbox"].casefold() == "inbox"
            and row["sender/recipient"].casefold() == "yuki.tanaka@atlas.com"
            and "2023-11-28" <= row["sent_datetime"][:10] <= "2023-11-30"
            for row in _rows(state, "emails").values()
        )
        if not recent:
            _add(
                state,
                "calendar_events",
                _new_event("Catch up with yuki", "yuki.tanaka@atlas.com", "2023-12-01 15:30:00", 30),
            )
    elif task_id in {"multi_domain/051", "multi_domain/056"}:
        participant = "fatima.khan@atlas.com" if task_id.endswith("/051") else "yuki.tanaka@atlas.com"
        meetings = [
            row
            for row in _rows(state, "calendar_events").values()
            if row["participant_email"].casefold() == participant
            and row["event_start"] < "2023-11-30 00:00:00"
        ]
        last = max(meetings, key=_event_sort_key) if meetings else None
        due = last is None or (NOW - datetime.fromisoformat(last["event_start"])).days > 10
        if due:
            _add(
                state,
                "emails",
                _new_email(
                    participant,
                    "Catch up soon?",
                    "We haven't caught up in a while - can you send some availability over next week?",
                ),
            )
    elif task_id == "multi_domain/071":
        overdue = _has_overdue_tasks(state, "kofi.mensah@atlas.com")
        _add(
            state,
            "emails",
            _new_email(
                "kofi.mensah@atlas.com",
                "Overdue tasks" if overdue else "Good work this sprint",
                "You have a few overdue tasks - can you update me on them?"
                if overdue
                else "Nice work keeping on top of your tasks this sprint!",
            ),
        )
    elif task_id in {"multi_domain/084", "multi_domain/089"}:
        participant = "olga.petrova@atlas.com" if task_id.endswith("/084") else "carlos.rodriguez@atlas.com"
        if _has_overdue_tasks(state, participant):
            _add(
                state,
                "calendar_events",
                _new_event(
                    "Catch up on overdue tasks",
                    participant,
                    _first_free_slot(state, TOMORROW),
                    30,
                ),
            )
    elif task_id == "multi_domain/096":
        _add(
            state,
            "emails",
            _new_email(
                "jinsoo.kim@atlas.com",
                "Update on average session duration",
                "I noticed average session duration was less than 41 - can you update me?",
            ),
        )
    elif task_id == "multi_domain/109":
        _add(
            state,
            "calendar_events",
            _new_event("Discuss engaged users", "nadia.moreau@atlas.com", _first_free_slot(state, TOMORROW), 30),
        )
    elif task_id in {"multi_domain/120", "multi_domain/121"}:
        counts = Counter(
            row["assigned_to_email"].casefold()
            for row in _rows(state, "project_tasks").values()
            if row["board"].casefold() == "front end" and row["list_name"].casefold() == "completed"
        )
        highest = max(counts.values())
        assignee = min(email for email, count in counts.items() if count == highest)
        _add(state, "project_tasks", _new_task("Improve average session duration", assignee, "2023-12-08"))
    elif task_id == "multi_domain/201":
        _add(state, "project_tasks", _new_task("Improve total visits", "kofi.mensah@atlas.com", "2023-12-08"))
        _add(
            state,
            "calendar_events",
            _new_event("Discuss total visits", "kofi.mensah@atlas.com", _first_free_slot(state, TOMORROW), 30),
        )

    elif task_id in {"project_management/012", "project_management/019"}:
        settings = {
            "project_management/012": ("Create wireframe for dashboard", "jinsoo.kim@atlas.com", "2023-12-04"),
            "project_management/019": ("Fix bug in user authentication module", "yuki.tanaka@atlas.com", "2023-12-06"),
        }
        _add(state, "project_tasks", _new_task(*settings[task_id]))
    elif task_id in {"project_management/033", "project_management/034", "project_management/035"}:
        assignee = "luis.ortiz@atlas.com" if task_id.endswith("/034") else "fatima.khan@atlas.com"
        _move_tasks(state, assignee, "In Review", "Completed")
    elif task_id == "project_management/045":
        _reassign_matching(
            state,
            "project_tasks",
            "santiago.martinez@atlas.com",
            "leila.azizi@atlas.com",
            list_name="In Progress",
        )
    elif task_id == "project_management/048":
        _reassign_matching(
            state,
            "project_tasks",
            "chenwei.zhang@atlas.com",
            "yuki.tanaka@atlas.com",
            list_name="In Progress",
        )
    elif task_id == "project_management/054":
        _move_tasks(state, "jinsoo.kim@atlas.com", "In Progress", "Backlog")
    elif task_id == "project_management/058":
        _move_tasks(state, "santiago.martinez@atlas.com", "In Progress", "Backlog")
    elif task_id in {"project_management/072", "project_management/073", "project_management/078"}:
        settings = {
            "project_management/072": ("nia.johnson@atlas.com", "olga.petrova@atlas.com"),
            "project_management/073": ("anaya.patel@atlas.com", "nia.johnson@atlas.com"),
            "project_management/078": ("fatima.khan@atlas.com", "kofi.mensah@atlas.com"),
        }
        old, new = settings[task_id]
        row = _most_urgent_open_task(state, old)
        _update(state, "project_tasks", row["task_id"], "assigned_to_email", new)
    else:
        raise ValueError("unknown task")

    return state


def _fold(value: Any) -> Any:
    if isinstance(value, str):
        return " ".join(value.casefold().split())
    return value


def _normal_value(table: str, field: str, value: Any) -> Any:
    folded_fields = {
        "event_name",
        "participant_email",
        "assigned_to_email",
        "customer_name",
        "customer_email",
        "product_interest",
        "status",
        "task_name",
        "list_name",
        "board",
        "inbox/outbox",
        "sender/recipient",
        "subject",
    }
    if field in folded_fields:
        return _fold(value)
    if field == "duration" and isinstance(value, (str, int)) and not isinstance(value, bool):
        try:
            return int(value)
        except (ValueError, TypeError):
            return value
    return value


def _unescape_lines(value: str) -> str:
    return value.replace("\\r\\n", "\n").replace("\\n", "\n").replace("\\r", "\n")


def _contains(actual: Any, expected: str) -> bool:
    if not isinstance(actual, str):
        return False
    actual_text = _unescape_lines(actual)
    expected_text = _unescape_lines(expected)
    if expected_text in actual_text:
        return True
    compact_actual = re.sub(r"[\s>]+", "", actual_text)
    compact_expected = re.sub(r"[\s>]+", "", expected_text)
    return compact_expected in compact_actual


def _subject_matches(actual: Any, expected: _Subject) -> bool:
    if not isinstance(actual, str):
        return False
    actual_text = _fold(actual)
    expected_text = _fold(expected.text)
    if actual_text == expected_text:
        return True
    pattern = r"^(?:fw|fwd|forward)\s*:\s*" if expected.kind == "forward" else r"^re\s*:\s*"
    return re.sub(pattern, "", actual_text) == expected_text


def _reply_body_matches(actual: Any, expected: _ReplyBody) -> bool:
    if not isinstance(actual, str):
        return False
    actual_text = _unescape_lines(actual).strip()
    if actual_text == _unescape_lines(expected.reply).strip():
        return True
    return _contains(actual_text, expected.reply) and _contains(actual_text, expected.original)


def _record_matches(table: str, expected: dict, actual: Any, is_new: bool) -> bool:
    if not isinstance(actual, dict) or set(expected) != set(actual):
        return False
    id_fields = {"event_id", "email_id", "customer_id", "task_id"}
    for field, wanted in expected.items():
        got = actual[field]
        if is_new and (field in id_fields or field == "sent_datetime"):
            if not isinstance(wanted, _AnyText) or not isinstance(got, str) or not got:
                return False
        elif isinstance(wanted, _Contains):
            if not _contains(got, wanted.text):
                return False
        elif isinstance(wanted, _Subject):
            if not _subject_matches(got, wanted):
                return False
        elif isinstance(wanted, _ReplyBody):
            if not _reply_body_matches(got, wanted):
                return False
        elif _normal_value(table, field, wanted) != _normal_value(table, field, got):
            return False
    return True


def _table_matches(table: str, expected: dict, actual: Any) -> bool:
    if not isinstance(actual, dict) or set(actual) != set(expected):
        return False
    if actual.get("columns") != expected.get("columns"):
        return False
    expected_seed = expected.get("seed")
    actual_seed = actual.get("seed")
    if not isinstance(expected_seed, dict) or not isinstance(actual_seed, dict):
        return False
    if set(expected_seed) != set(actual_seed):
        return False
    for row_id, row in expected_seed.items():
        if not _record_matches(table, row, actual_seed[row_id], False):
            return False
    expected_new = expected.get("new")
    actual_new = actual.get("new")
    if not isinstance(expected_new, list) or not isinstance(actual_new, list) or len(expected_new) != len(actual_new):
        return False
    unmatched = list(actual_new)
    for wanted in expected_new:
        for index, candidate in enumerate(unmatched):
            if _record_matches(table, wanted, candidate, True):
                unmatched.pop(index)
                break
        else:
            return False
    return not unmatched


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return "PASS" or "FAIL" for one completed workplace episode."""
    try:
        if not isinstance(task_id, str) or not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        if not isinstance(trace, list) or any(not isinstance(call, dict) for call in trace):
            return "FAIL"
        if answer is not None and not isinstance(answer, str):
            return "FAIL"
        if set(pre) != set(post):
            return "FAIL"
        expected = _expected(task_id, pre)
        if expected is post:
            post = _concrete(post)
        if set(expected) != set(post):
            return "FAIL"
        tables = {"calendar_events", "crm_data", "emails", "project_tasks"}
        for name, wanted in expected.items():
            if name in tables:
                if not _table_matches(name, wanted, post.get(name)):
                    return "FAIL"
            elif post.get(name) != wanted:
                return "FAIL"
        return "PASS"
    except Exception:
        return "FAIL"
