"""Deterministic end-state verifier for the workplace task suite."""

from __future__ import annotations

from collections import Counter
from datetime import date, datetime, time, timedelta
import json
import re
from typing import Any


NOW = datetime(2023, 11, 30, 0, 0, 0)
TODAY = NOW.date()
DOMAINS = {
    "calendar": "calendar_events",
    "crm": "crm_data",
    "email": "emails",
    "project": "project_tasks",
}
EMAILS = {
    name: f"{local}@atlas.com"
    for name, local in {
        "amir": "amir.ali",
        "anaya": "anaya.patel",
        "akira": "akira.sato",
        "carlos": "carlos.rodriguez",
        "chenwei": "chenwei.zhang",
        "dmitri": "dmitri.ivanov",
        "fatima": "fatima.khan",
        "jinsoo": "jinsoo.kim",
        "kofi": "kofi.mensah",
        "leila": "leila.azizi",
        "lena": "lena.schmidt",
        "luis": "luis.ortiz",
        "nadia": "nadia.moreau",
        "nia": "nia.johnson",
        "olga": "olga.petrova",
        "raj": "raj.patel",
        "santiago": "santiago.martinez",
        "sofia": "sofia.santos",
        "yuki": "yuki.tanaka",
    }.items()
}


def _rows(pre: dict, domain: str) -> dict[str, dict]:
    value = pre[DOMAINS[domain]]["seed"]
    if not isinstance(value, dict) or not all(
        isinstance(key, str) and isinstance(row, dict) for key, row in value.items()
    ):
        raise ValueError("invalid seed")
    return value


def _email(address: str) -> str:
    return address.strip().casefold()


def _same_text(left: Any, right: str) -> bool:
    return isinstance(left, str) and left.strip() == right.strip()


def _body_text(value: Any) -> str:
    if not isinstance(value, str):
        return ""
    return value.replace("\r\n", "\n").replace("\r", "\n").replace("\\n", "\n").strip()


def _same_body(left: Any, right: str) -> bool:
    return _body_text(left) == _body_text(right)


def _date(value: Any) -> date | None:
    if not isinstance(value, str):
        return None
    try:
        return date.fromisoformat(value.strip()[:10])
    except ValueError:
        return None


def _datetime(value: Any) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value.strip().replace("T", " "))
    except ValueError:
        return None


def _same_datetime(left: Any, right: str) -> bool:
    parsed = _datetime(left)
    return parsed is not None and parsed == datetime.fromisoformat(right)


def _same_day(left: Any, right: str) -> bool:
    parsed = _date(left)
    return parsed is not None and parsed == date.fromisoformat(right)


def _minutes(value: Any) -> int | None:
    if isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return int(number) if number.is_integer() and number >= 0 else None


def _person_rows(pre: dict, domain: str, field: str, person: str) -> list[dict]:
    address = EMAILS[person]
    return [
        row for row in _rows(pre, domain).values()
        if _email(str(row.get(field, ""))) == address
    ]


def _latest_email(pre: dict, *, person: str | None = None, subject: str | None = None) -> dict:
    candidates = []
    for row in _rows(pre, "email").values():
        if row.get("inbox/outbox") != "inbox":
            continue
        if person is not None and _email(str(row.get("sender/recipient", ""))) != EMAILS[person]:
            continue
        if subject is not None and row.get("subject") != subject:
            continue
        if _datetime(row.get("sent_datetime")) is not None:
            candidates.append(row)
    if not candidates:
        raise ValueError("requested source email does not exist")
    return max(candidates, key=lambda row: (row["sent_datetime"], row["email_id"]))


def _send(recipient: str, subject: str, body: str) -> dict:
    return {"kind": "email", "recipient": EMAILS.get(recipient, recipient), "subject": subject, "body": body}


def _reply(source: dict, body: str) -> dict:
    return {"kind": "email", "recipient": source["sender/recipient"], "body": body, "reply_to": source}


def _forward(source: dict, recipient: str) -> dict:
    return {"kind": "email", "recipient": EMAILS[recipient], "forward_of": source}


def _event(person: str, name: str | None, start: str, duration: int) -> dict:
    return {
        "kind": "event", "participant_email": EMAILS[person], "event_name": name,
        "event_start": start, "duration": duration,
    }


def _task(person: str, name: str, due: str) -> dict:
    return {
        "kind": "task", "assigned_to_email": EMAILS.get(person, person), "task_name": name,
        "list_name": "Backlog", "due_date": due, "board": "Front end",
    }


def _first_free(pre: dict, start_day: date, duration: int) -> str:
    events = list(_rows(pre, "calendar").values())
    for offset in range(45):
        day = start_day + timedelta(days=offset)
        cursor = datetime.combine(day, time(9, 0))
        close = datetime.combine(day, time(18, 0))
        intervals = []
        for event in events:
            start = _datetime(event.get("event_start"))
            length = _minutes(event.get("duration"))
            if start is None or length is None or start.date() != day:
                continue
            intervals.append((start, start + timedelta(minutes=length)))
        for start, end in sorted(intervals):
            if end <= cursor:
                continue
            if start >= close:
                break
            if start >= cursor + timedelta(minutes=duration):
                return cursor.strftime("%Y-%m-%d %H:%M:%S")
            cursor = max(cursor, end)
        if cursor + timedelta(minutes=duration) <= close:
            return cursor.strftime("%Y-%m-%d %H:%M:%S")
    raise ValueError("no free meeting slot")


def _met_recently(pre: dict, person: str, days: int) -> bool:
    cutoff = NOW - timedelta(days=days)
    for event in _person_rows(pre, "calendar", "participant_email", person):
        start = _datetime(event.get("event_start"))
        if start is not None and cutoff <= start < NOW:
            return True
    return False


def _has_overdue(pre: dict, person: str) -> bool:
    for task in _person_rows(pre, "project", "assigned_to_email", person):
        due = _date(task.get("due_date"))
        if due is not None and due < TODAY and task.get("list_name") != "Completed":
            return True
    return False


def _numeric_values(result: Any, start: date) -> list[float]:
    if isinstance(result, str):
        try:
            result = json.loads(result)
        except (ValueError, TypeError):
            return []
    if isinstance(result, dict) and len(result) == 1:
        only_value = next(iter(result.values()))
        if isinstance(only_value, dict):
            result = only_value
    if not isinstance(result, dict):
        return []
    values = []
    for key, value in result.items():
        if isinstance(key, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", key):
            observed = _date(key)
            if observed is None or not start <= observed <= TODAY:
                continue
        if isinstance(value, bool):
            continue
        try:
            values.append(float(value))
        except (TypeError, ValueError):
            continue
    return values


def _analytics_condition(trace: list[dict], tool: str, start_text: str, threshold: float, above: bool) -> bool | None:
    if not isinstance(trace, list):
        return None
    start = date.fromisoformat(start_text)
    complete_negative_evidence = False
    for entry in trace:
        if not isinstance(entry, dict) or entry.get("tool") != tool or entry.get("ok") is not True:
            continue
        args = entry.get("args")
        if not isinstance(args, dict):
            continue
        time_min = args.get("time_min")
        parsed_min = _date(time_min) if time_min is not None else None
        if time_min is not None and (parsed_min is None or parsed_min > TODAY):
            continue
        time_max = args.get("time_max")
        parsed_max = None
        if time_max is not None:
            parsed_max = _date(time_max)
            if parsed_max is None or parsed_max < start:
                continue
        values = _numeric_values(entry.get("result"), start)
        if not values:
            continue
        if any(value > threshold if above else value < threshold for value in values):
            return True
        covers_start = time_min is None or (parsed_min is not None and parsed_min <= start)
        covers_end = time_max is None or (parsed_max is not None and parsed_max >= TODAY - timedelta(days=1))
        if covers_start and covers_end:
            complete_negative_evidence = True
    return False if complete_negative_evidence else None


def _expectation(task_id: str, pre: dict, trace: list[dict]) -> dict:
    expected = {"updates": {}, "deletes": {}, "adds": {}}

    def update(domain: str, ids: list[str], field: str, value: str) -> None:
        expected["updates"].setdefault(domain, {}).update({item: {field: value} for item in ids})

    def delete(domain: str, ids: list[str]) -> None:
        expected["deletes"].setdefault(domain, set()).update(ids)

    def add(domain: str, *specs: dict) -> None:
        expected["adds"].setdefault(domain, []).extend(specs)

    def matching_customers(**conditions: Any) -> list[str]:
        answer = []
        for customer_id, row in _rows(pre, "crm").items():
            matched = True
            for field, wanted in conditions.items():
                actual = row.get(field)
                if field == "assigned_to_email":
                    wanted = EMAILS[wanted]
                    matched = matched and _email(str(actual)) == wanted
                elif field == "status_set":
                    matched = matched and row.get("status") in wanted
                elif field == "last_contact_max":
                    actual = row.get("last_contact_date")
                    actual_date = _date(actual)
                    matched = matched and actual_date is not None and actual_date <= wanted
                else:
                    matched = matched and actual == wanted
            if matched:
                answer.append(customer_id)
        return answer

    if task_id == "calendar/001":
        events = [row for row in _rows(pre, "calendar").values() if _date(row.get("event_start")) == date(2023, 12, 13)]
        delete("calendar", [min(events, key=lambda row: (row["event_start"], row["event_id"]))["event_id"]])
    elif task_id == "calendar/016":
        events = [row for row in _rows(pre, "calendar").values() if _date(row.get("event_start")) == date(2023, 12, 8)]
        update("calendar", [max(events, key=lambda row: (row["event_start"], row["event_id"]))["event_id"]], "event_name", "feedback discussion")
    elif task_id == "calendar/021":
        events = [row for row in _person_rows(pre, "calendar", "participant_email", "yuki") if _date(row.get("event_start")) == date(2023, 12, 4)]
        first = min(events, key=lambda row: (row["event_start"], row["event_id"]))
        start = datetime.fromisoformat(first["event_start"]) + timedelta(minutes=90)
        update("calendar", [first["event_id"]], "event_start", start.strftime("%Y-%m-%d %H:%M:%S"))
    elif task_id in {"calendar/030", "calendar/038", "calendar/039"}:
        title = {"calendar/030": "Year-End Performance Assessment", "calendar/038": "Quarterly Sales Review", "calendar/039": "team evaluation"}[task_id]
        events = [row for row in _rows(pre, "calendar").values() if row.get("event_name", "").casefold() == title.casefold() and (_datetime(row.get("event_start")) or NOW) >= NOW]
        delete("calendar", [min(events, key=lambda row: (row["event_start"], row["event_id"]))["event_id"]])
    elif task_id in {"calendar/060", "calendar/064", "calendar/069"}:
        person, days = {"calendar/060": ("sofia", 3), "calendar/064": ("amir", 4), "calendar/069": ("carlos", 7)}[task_id]
        if not _met_recently(pre, person, days):
            name = None if task_id == "calendar/060" else "catch-up"
            add("calendar", _event(person, name, _first_free(pre, date(2023, 12, 1), 30), 30))
    elif task_id == "calendar/071":
        ids = [row["event_id"] for row in _rows(pre, "calendar").values() if _date(row.get("event_start")) == date(2023, 12, 1) and (_datetime(row.get("event_start")) or NOW).time() < time(12, 0)]
        delete("calendar", ids)
    elif task_id == "calendar/078":
        ids = [row["event_id"] for row in _rows(pre, "calendar").values() if _date(row.get("event_start")) == date(2023, 12, 5) and (_datetime(row.get("event_start")) or NOW).time() > time(15, 0)]
        delete("calendar", ids)
    elif task_id == "calendar/093":
        delete("calendar", [row["event_id"] for row in _rows(pre, "calendar").values() if row.get("event_name", "").casefold() == "health & wellness expo" and (_datetime(row.get("event_start")) or NOW) >= NOW])

    elif task_id in {"customer_relationship_manager/004", "customer_relationship_manager/008", "customer_relationship_manager/009"}:
        name, status = {"customer_relationship_manager/004": ("Quinn Harris", "Won"), "customer_relationship_manager/008": ("Jordan Jones", "Won"), "customer_relationship_manager/009": ("Jamie Davis", "Lead")}[task_id]
        update("crm", matching_customers(customer_name=name), "status", status)
    elif task_id == "customer_relationship_manager/019":
        delete("crm", matching_customers(customer_name="Jaden White"))
    elif task_id == "customer_relationship_manager/039":
        update("crm", matching_customers(customer_name="Jamie Martin"), "assigned_to_email", EMAILS["sofia"])
    elif task_id in {"customer_relationship_manager/042", "customer_relationship_manager/047"}:
        source, product, target = ("nadia", "Training", "lena") if task_id.endswith("/042") else ("lena", "Services", "sofia")
        update("crm", matching_customers(assigned_to_email=source, status="Lead", product_interest=product), "assigned_to_email", EMAILS[target])
    elif task_id == "customer_relationship_manager/052":
        update("crm", matching_customers(assigned_to_email="nadia", status_set={"Qualified", "Proposal"}, product_interest="Consulting"), "assigned_to_email", EMAILS["raj"])
    elif task_id == "customer_relationship_manager/063":
        delete("crm", matching_customers(assigned_to_email="lena", status="Qualified", product_interest="Hardware"))
    elif task_id in {"customer_relationship_manager/071", "customer_relationship_manager/077", "customer_relationship_manager/078"}:
        weeks, product = (5, "Hardware") if task_id.endswith("/078") else (6, "Software")
        update("crm", matching_customers(status="Proposal", product_interest=product, last_contact_max=TODAY - timedelta(weeks=weeks)), "status", "Lost")

    elif task_id in {"email/014", "email/017"}:
        person = "nia" if task_id.endswith("/014") else "nadia"
        ids = []
        for row in _person_rows(pre, "email", "sender/recipient", person):
            sent = _datetime(row.get("sent_datetime"))
            if row.get("inbox/outbox") == "inbox" and sent is not None and NOW - timedelta(days=4) <= sent <= NOW + timedelta(days=1):
                ids.append(row["email_id"])
        delete("email", ids)
    elif task_id == "email/028":
        add("email", _send("dmitri", "Update on Product Launch Analysis", "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam"))
    elif task_id == "email/037":
        add("email", _reply(_latest_email(pre, person="raj", subject="Update on IT Systems Update Briefing"), "Thanks for the update - I will get back to you tomorrow."))
    elif task_id == "email/049":
        for row in _rows(pre, "email").values():
            sent = _date(row.get("sent_datetime"))
            if row.get("subject") == "Update on introductory call" and _email(str(row.get("sender/recipient", ""))) == EMAILS["nia"] and sent is not None and date(2023, 11, 20) <= sent <= date(2023, 11, 26):
                add("email", _forward(row, "carlos"))
    elif task_id == "email/054":
        add("email", _forward(_latest_email(pre, subject="Task Update on Add animation to form submission button"), "raj"))
    elif task_id == "email/056":
        add("email", _forward(_latest_email(pre, subject="Task Update on Design logo for blog"), "yuki"))
    elif task_id in {"email/068", "email/069"}:
        source_person, recipient = ("akira", "anaya") if task_id.endswith("/068") else ("olga", "raj")
        add("email", _forward(_latest_email(pre, person=source_person), recipient))
    elif task_id == "email/072":
        source = _latest_email(pre, subject="Update on IT Systems Update Briefing")
        add("email", _forward(source, "dmitri"), _forward(source, "yuki"))
    elif task_id in {"email/082", "email/086"}:
        person = "chenwei" if task_id.endswith("/082") else "amir"
        add("email", _reply(_latest_email(pre, person=person), "Got it, thank you!"))

    elif task_id == "multi_domain/020":
        source = None
        for row in _rows(pre, "email").values():
            if _date(row.get("sent_datetime")) == date(2023, 10, 19) and row.get("subject") == "Update on Supply Chain Enhancement Workshop":
                source = row
                break
        if source is None:
            raise ValueError("source email missing")
        add("calendar", {"kind": "event", "participant_email": source["sender/recipient"], "event_name": "Update on Supply Chain Enhancement Workshop", "event_start": "2023-12-11 12:00:00", "duration": 90})
    elif task_id == "multi_domain/044":
        recent = False
        for row in _person_rows(pre, "email", "sender/recipient", "yuki"):
            sent = _datetime(row.get("sent_datetime"))
            if row.get("inbox/outbox") == "inbox" and sent is not None and NOW - timedelta(days=2) <= sent < NOW:
                recent = True
        if not recent:
            add("calendar", _event("yuki", "Catch up with yuki", "2023-12-01 15:30:00", 30))
    elif task_id in {"multi_domain/051", "multi_domain/056"}:
        person = "fatima" if task_id.endswith("/051") else "yuki"
        meetings = [_datetime(row.get("event_start")) for row in _person_rows(pre, "calendar", "participant_email", person)]
        meetings = [item for item in meetings if item is not None and item < NOW]
        if not meetings or NOW - max(meetings) > timedelta(days=10):
            add("email", _send(person, "Catch up soon?", "We haven't caught up in a while - can you send some availability over next week?"))
    elif task_id == "multi_domain/071":
        if _has_overdue(pre, "kofi"):
            add("email", _send("kofi", "Overdue tasks", "You have a few overdue tasks - can you update me on them?"))
        else:
            add("email", _send("kofi", "Good work this sprint", "Nice work keeping on top of your tasks this sprint!"))
    elif task_id in {"multi_domain/084", "multi_domain/089"}:
        person = "olga" if task_id.endswith("/084") else "carlos"
        if _has_overdue(pre, person):
            add("calendar", _event(person, "Catch up on overdue tasks", _first_free(pre, date(2023, 12, 1), 30), 30))
    elif task_id == "multi_domain/096":
        condition = _analytics_condition(trace, "analytics.get_average_session_duration", "2023-10-17", 41, False)
        if condition is None:
            raise ValueError("missing analytics evidence")
        if condition:
            add("email", _send("jinsoo.kim@atlas.com", "Update on average session duration", "I noticed average session duration was less than 41 - can you update me?"))
    elif task_id == "multi_domain/109":
        condition = _analytics_condition(trace, "analytics.engaged_users_count", "2023-09-10", 1, False)
        if condition is None:
            raise ValueError("missing analytics evidence")
        if condition:
            add("calendar", _event("nadia", "Discuss engaged users", _first_free(pre, date(2023, 12, 1), 30), 30))
    elif task_id in {"multi_domain/120", "multi_domain/121"}:
        start, threshold = ("2023-11-27", 19) if task_id.endswith("/120") else ("2023-10-03", 41)
        condition = _analytics_condition(trace, "analytics.get_average_session_duration", start, threshold, True)
        if condition is None:
            raise ValueError("missing analytics evidence")
        if condition:
            counts = Counter(row["assigned_to_email"] for row in _rows(pre, "project").values() if row.get("board", "").casefold() == "front end" and row.get("list_name") == "Completed")
            if not counts:
                raise ValueError("no completed front-end tasks")
            person = max(counts, key=lambda address: (counts[address], address))
            add("project", _task(person, "Improve average session duration", "2023-12-08"))
    elif task_id == "multi_domain/201":
        condition = _analytics_condition(trace, "analytics.total_visits_count", "2023-09-18", 3, True)
        if condition is None:
            raise ValueError("missing analytics evidence")
        if condition:
            add("project", _task("kofi", "Improve total visits", "2023-12-08"))
            add("calendar", _event("kofi", "Discuss total visits", _first_free(pre, date(2023, 12, 1), 30), 30))
        else:
            add("email", _send("kofi", "New leads for you", "total visits looks good, so there are new leads for you"))
            update("crm", matching_customers(assigned_to_email="sofia", status="Lead"), "assigned_to_email", EMAILS["kofi"])

    elif task_id in {"project_management/012", "project_management/019"}:
        person, name, due = ("jinsoo", "Create wireframe for dashboard", "2023-12-04") if task_id.endswith("/012") else ("yuki", "Fix bug in user authentication module", "2023-12-06")
        add("project", _task(person, name, due))
    elif task_id in {"project_management/033", "project_management/034", "project_management/035"}:
        person = "luis" if task_id.endswith("/034") else "fatima"
        ids = [row["task_id"] for row in _person_rows(pre, "project", "assigned_to_email", person) if row.get("list_name") == "In Review"]
        update("project", ids, "list_name", "Completed")
    elif task_id in {"project_management/045", "project_management/048"}:
        source, target = ("santiago", "leila") if task_id.endswith("/045") else ("chenwei", "yuki")
        ids = [row["task_id"] for row in _person_rows(pre, "project", "assigned_to_email", source) if row.get("list_name") == "In Progress"]
        update("project", ids, "assigned_to_email", EMAILS[target])
    elif task_id in {"project_management/054", "project_management/058"}:
        person = "jinsoo" if task_id.endswith("/054") else "santiago"
        ids = [row["task_id"] for row in _person_rows(pre, "project", "assigned_to_email", person) if row.get("list_name") == "In Progress"]
        update("project", ids, "list_name", "Backlog")
    elif task_id in {"project_management/072", "project_management/073", "project_management/078"}:
        source, target = {"project_management/072": ("nia", "olga"), "project_management/073": ("anaya", "nia"), "project_management/078": ("fatima", "kofi")}[task_id]
        tasks = [row for row in _person_rows(pre, "project", "assigned_to_email", source) if row.get("list_name") != "Completed" and _date(row.get("due_date")) is not None]
        if not tasks:
            raise ValueError("no urgent task")
        urgent = min(tasks, key=lambda row: (row["due_date"], row["task_id"]))
        update("project", [urgent["task_id"]], "assigned_to_email", EMAILS[target])
    else:
        raise ValueError("unknown task")
    return expected


def _match_addition(row: Any, spec: dict) -> bool:
    if not isinstance(row, dict):
        return False
    kind = spec["kind"]
    if kind == "event":
        if set(row) != {"event_id", "event_name", "participant_email", "event_start", "duration"}:
            return False
        name = row.get("event_name")
        if spec["event_name"] is None:
            if not isinstance(name, str) or not name.strip():
                return False
        elif not isinstance(name, str) or name.strip().casefold() != spec["event_name"].casefold():
            return False
        return (
            _email(str(row.get("participant_email", ""))) == spec["participant_email"]
            and _same_datetime(row.get("event_start"), spec["event_start"])
            and _minutes(row.get("duration")) == spec["duration"]
            and isinstance(row.get("event_id"), str) and re.fullmatch(r"\d{8}", row["event_id"]) is not None
        )
    if kind == "task":
        if set(row) != {"task_id", "task_name", "assigned_to_email", "list_name", "due_date", "board"}:
            return False
        board = row.get("board")
        list_name = row.get("list_name")
        return (
            isinstance(row.get("task_id"), str) and re.fullmatch(r"\d{8}", row["task_id"]) is not None
            and isinstance(row.get("task_name"), str) and row["task_name"].strip() == spec["task_name"]
            and _email(str(row.get("assigned_to_email", ""))) == spec["assigned_to_email"]
            and isinstance(list_name, str) and list_name.strip().casefold() == spec["list_name"].casefold()
            and isinstance(board, str) and re.sub(r"[-\s]", "", board).casefold() == "frontend"
            and _same_day(row.get("due_date"), spec["due_date"])
        )
    if kind == "email":
        if set(row) != {"email_id", "inbox/outbox", "sender/recipient", "sent_datetime", "subject", "body"}:
            return False
        if row.get("inbox/outbox") != "outbox" or _email(str(row.get("sender/recipient", ""))) != spec["recipient"]:
            return False
        if not isinstance(row.get("email_id"), str) or re.fullmatch(r"\d{8}", row["email_id"]) is None:
            return False
        if _datetime(row.get("sent_datetime")) is None:
            return False
        subject = row.get("subject")
        if not isinstance(subject, str):
            return False
        if "reply_to" in spec:
            original = spec["reply_to"]["subject"]
            if subject.strip().casefold() not in {original.casefold(), f"re: {original}".casefold()}:
                return False
            return _same_body(row.get("body"), spec["body"])
        if "forward_of" in spec:
            source = spec["forward_of"]
            stripped = subject.strip()
            original = source["subject"]
            prefix = re.match(r"(?i)\s*(?:fwd?|forward)\s*:\s*", stripped)
            if prefix:
                stripped = stripped[prefix.end():]
            if stripped != original:
                return False
            original_body = _body_text(source.get("body"))
            return bool(original_body) and original_body in _body_text(row.get("body"))
        return _same_text(subject, spec["subject"]) and _same_body(row.get("body"), spec["body"])
    return False


def _additions_match(rows: list, specs: list[dict]) -> bool:
    if len(rows) != len(specs):
        return False
    used = [False] * len(rows)

    def assign(index: int) -> bool:
        if index == len(specs):
            return True
        for row_index, row in enumerate(rows):
            if not used[row_index] and _match_addition(row, specs[index]):
                used[row_index] = True
                if assign(index + 1):
                    return True
                used[row_index] = False
        return False

    return assign(0)


def _check_domain(pre: dict, post: dict, domain: str, expected: dict) -> bool:
    key = DOMAINS[domain]
    before, after = pre[key], post[key]
    if not isinstance(after, dict) or set(after) != set(before) or after.get("columns") != before.get("columns"):
        return False
    before_seed, after_seed = before["seed"], after.get("seed")
    before_new, after_new = before.get("new", []), after.get("new")
    if not isinstance(after_seed, dict) or not isinstance(before_new, list) or not isinstance(after_new, list):
        return False
    if after_new[:len(before_new)] != before_new:
        return False
    updates = expected["updates"].get(domain, {})
    deleted = expected["deletes"].get(domain, set())
    for row_id, original in before_seed.items():
        if row_id in deleted:
            if row_id in after_seed:
                return False
            continue
        current = after_seed.get(row_id)
        if not isinstance(current, dict):
            return False
        wanted = dict(original)
        wanted.update(updates.get(row_id, {}))
        if current != wanted:
            return False
    if set(after_seed) != set(before_seed) - deleted:
        return False
    additions = after_new[len(before_new):]
    if not _additions_match(additions, expected["adds"].get(domain, [])):
        return False
    ids = [row.get({"calendar": "event_id", "crm": "customer_id", "email": "email_id", "project": "task_id"}[domain]) for row in additions if isinstance(row, dict)]
    return len(ids) == len(set(ids)) and not set(ids) & set(before_seed)


def _verify(task_id: str, pre: dict, post: dict, trace: list[dict]) -> str:
    if not isinstance(pre, dict) or not isinstance(post, dict) or not isinstance(trace, list):
        return "FAIL"
    if set(pre) != set(post):
        return "FAIL"
    expected = _expectation(task_id, pre, trace)
    changed = set(expected["updates"]) | set(expected["deletes"]) | set(expected["adds"])
    for key in pre:
        if key not in {DOMAINS[domain] for domain in changed} and post[key] != pre[key]:
            return "FAIL"
    for domain in changed:
        if not _check_domain(pre, post, domain, expected):
            return "FAIL"
    return "PASS"


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return "PASS" or "FAIL" for one completed workplace episode."""
    try:
        return _verify(task_id, pre, post, trace)
    except Exception:
        return "FAIL"
