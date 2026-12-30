"""End-state verifier for the 60 supplied workplace requests."""

from __future__ import annotations

import copy
import datetime as dt
from collections import Counter
from typing import Any


NOW = dt.datetime(2023, 11, 30)
TODAY = NOW.date()
NAMES = {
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
ID_FIELDS = {
    "calendar_events": "event_id", "crm_data": "customer_id",
    "emails": "email_id", "project_tasks": "task_id",
}
FORWARD_TASKS = {"email/049", "email/054", "email/056", "email/068", "email/069", "email/072"}
REPLY_TASKS = {"email/037", "email/082", "email/086"}


def _records(state: dict, section: str) -> list[dict]:
    data = state.get(section, {})
    seed = list(data.get("seed", {}).values()) if isinstance(data.get("seed", {}), dict) else []
    new = list(data.get("new", [])) if isinstance(data.get("new", []), list) else []
    return seed + new


_all_records = _records


def _next_id(state: dict, section: str) -> str:
    field = ID_FIELDS[section]
    values = [int(str(row[field])) for row in _all_records(state, section) if str(row.get(field, "")).isdigit()]
    return f"{max(values, default=-1) + 1:08d}"


def _delete(state: dict, section: str, identifiers) -> None:
    identifiers = set(identifiers)
    field = ID_FIELDS[section]
    data = state[section]
    for identifier in identifiers:
        data.get("seed", {}).pop(identifier, None)
    data["new"] = [row for row in data.get("new", []) if row.get(field) not in identifiers]


def _update(state: dict, section: str, identifiers, field: str, value: Any) -> None:
    identifiers = set(identifiers)
    key = ID_FIELDS[section]
    for row in _all_records(state, section):
        if row.get(key) in identifiers:
            row[field] = value


def _event(state: dict, name: str, participant: str, start: str, duration: int) -> None:
    state["calendar_events"].setdefault("new", []).append({
        "event_id": _next_id(state, "calendar_events"), "event_name": name,
        "participant_email": participant, "event_start": start, "duration": str(duration),
    })


def _email(state: dict, recipient: str, subject: str, body: str) -> None:
    state["emails"].setdefault("new", []).append({
        "email_id": _next_id(state, "emails"), "inbox/outbox": "outbox",
        "sender/recipient": recipient, "subject": subject,
        "sent_datetime": "2023-11-30 00:00:00", "body": body,
    })


def _task(state: dict, name: str, assignee: str, due: str = "2023-12-08") -> None:
    state["project_tasks"].setdefault("new", []).append({
        "task_id": _next_id(state, "project_tasks"), "task_name": name,
        "assigned_to_email": assignee, "list_name": "Backlog", "due_date": due, "board": "Front end",
    })


def _parse_datetime(value: Any) -> dt.datetime:
    return dt.datetime.strptime(str(value), "%Y-%m-%d %H:%M:%S")


def _latest_email(state: dict, sender: str | None = None, subject: str | None = None) -> dict | None:
    matches = []
    for email in _all_records(state, "emails"):
        if email.get("inbox/outbox", "inbox") != "inbox":
            continue
        if sender is not None and email.get("sender/recipient") != sender:
            continue
        if subject is not None and subject.casefold() not in str(email.get("subject", "")).casefold():
            continue
        matches.append(email)
    return max(matches, key=lambda row: (str(row.get("sent_datetime", "")), str(row.get("email_id", ""))), default=None)


def _forward(state: dict, source: dict | None, recipient: str) -> None:
    if source is not None:
        _email(state, recipient, str(source.get("subject", "")), str(source.get("body", "")))


def _reply(state: dict, source: dict | None, body: str) -> None:
    if source is not None:
        _email(state, str(source.get("sender/recipient", "")), "Re: " + str(source.get("subject", "")), body)


def _first_free(state: dict, duration: int = 30) -> str:
    day = TODAY + dt.timedelta(days=1)
    while True:
        candidate = dt.datetime.combine(day, dt.time(9))
        close = dt.datetime.combine(day, dt.time(18))
        while candidate + dt.timedelta(minutes=duration) <= close:
            conflict = False
            for event in _all_records(state, "calendar_events"):
                try:
                    start = _parse_datetime(event["event_start"])
                    end = start + dt.timedelta(minutes=int(event["duration"]))
                except (KeyError, TypeError, ValueError):
                    continue
                if candidate < end and candidate + dt.timedelta(minutes=duration) > start:
                    candidate = end
                    conflict = True
                    break
            if not conflict:
                return candidate.strftime("%Y-%m-%d %H:%M:%S")
        day += dt.timedelta(days=1)


def _met_within(state: dict, person: str, days: int) -> bool:
    for event in _all_records(state, "calendar_events"):
        if event.get("participant_email") != NAMES[person]:
            continue
        try:
            start = _parse_datetime(event["event_start"])
        except (KeyError, ValueError):
            continue
        if NOW - dt.timedelta(days=days) <= start < NOW:
            return True
    return False


def _overdue(state: dict, person: str) -> bool:
    return any(
        row.get("assigned_to_email") == NAMES[person]
        and row.get("list_name") != "Completed"
        and str(row.get("due_date", "9999-12-31")) < "2023-11-30"
        for row in _all_records(state, "project_tasks")
    )


def _numbers(value: Any) -> list[tuple[str | None, float]]:
    if isinstance(value, dict):
        result = []
        for key, item in value.items():
            if isinstance(item, (int, float)) and not isinstance(item, bool):
                result.append((str(key), float(item)))
        return result
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return [(None, float(value))]
    return []


def _analytics_condition(task_id: str, trace: Any) -> bool:
    """Use observed aggregate results because this corpus stores analytics only as a checksum."""
    if task_id == "multi_domain/109":
        tool, since, threshold, greater = "analytics.engaged_users_count", "2023-09-10", 1.0, False
    elif task_id == "multi_domain/201":
        tool, since, threshold, greater = "analytics.total_visits_count", "2023-09-18", 3.0, True
    else:
        tool = "analytics.get_average_session_duration"
        if task_id == "multi_domain/096":
            since, threshold, greater = "2023-10-17", 41.0, False
        elif task_id == "multi_domain/120":
            since, threshold, greater = "2023-11-27", 19.0, True
        else:
            since, threshold, greater = "2023-10-03", 41.0, True
    if not isinstance(trace, list):
        return False
    for call in trace:
        if not isinstance(call, dict) or call.get("tool") != tool or not call.get("ok"):
            continue
        for day, number in _numbers(call.get("result")):
            if day is not None:
                try:
                    if dt.datetime.strptime(day, "%Y-%m-%d").date().isoformat() < since:
                        continue
                except ValueError:
                    continue
            if (greater and number > threshold) or (not greater and number < threshold):
                return True
    return False


def _expected(task_id: str, pre: dict, trace: Any) -> dict | None:
    state = copy.deepcopy(pre)
    events = _all_records(state, "calendar_events")
    customers = _all_records(state, "crm_data")
    emails = _all_records(state, "emails")
    tasks = _all_records(state, "project_tasks")

    if task_id == "calendar/001":
        selected = [row for row in events if str(row.get("event_start", "")).startswith("2023-12-13")]
        chosen = min(selected, key=lambda row: (row["event_start"], row["event_id"]), default=None)
        if chosen:
            _delete(state, "calendar_events", [chosen["event_id"]])
    elif task_id == "calendar/016":
        selected = [row for row in events if str(row.get("event_start", "")).startswith("2023-12-08")]
        chosen = max(selected, key=lambda row: (row["event_start"], row["event_id"]), default=None)
        if chosen:
            _update(state, "calendar_events", [chosen["event_id"]], "event_name", "feedback discussion")
    elif task_id == "calendar/021":
        selected = [row for row in events if str(row.get("event_start", "")).startswith("2023-12-04") and row.get("participant_email") == NAMES["yuki"]]
        chosen = min(selected, key=lambda row: (row["event_start"], row["event_id"]), default=None)
        if chosen:
            start = _parse_datetime(chosen["event_start"]) + dt.timedelta(minutes=90)
            _update(state, "calendar_events", [chosen["event_id"]], "event_start", start.strftime("%Y-%m-%d %H:%M:%S"))
    elif task_id in {"calendar/030", "calendar/038", "calendar/039"}:
        name = {"calendar/030": "Year-End Performance Assessment", "calendar/038": "Quarterly Sales Review", "calendar/039": "team evaluation"}[task_id]
        selected = [row for row in events if str(row.get("event_name", "")).casefold() == name.casefold() and _parse_datetime(row["event_start"]) >= NOW]
        chosen = min(selected, key=lambda row: (row["event_start"], row["event_id"]), default=None)
        if chosen:
            _delete(state, "calendar_events", [chosen["event_id"]])
    elif task_id in {"calendar/060", "calendar/064", "calendar/069"}:
        person, days = {"calendar/060": ("sofia", 3), "calendar/064": ("amir", 4), "calendar/069": ("carlos", 7)}[task_id]
        if not _met_within(state, person, days):
            _event(state, "catch-up", NAMES[person], _first_free(state), 30)
    elif task_id == "calendar/071":
        identifiers = [row["event_id"] for row in events if str(row.get("event_start", "")).startswith("2023-12-01") and str(row["event_start"])[11:16] < "12:00"]
        _delete(state, "calendar_events", identifiers)
    elif task_id == "calendar/078":
        identifiers = [row["event_id"] for row in events if str(row.get("event_start", "")).startswith("2023-12-05") and str(row["event_start"])[11:16] >= "15:00"]
        _delete(state, "calendar_events", identifiers)
    elif task_id == "calendar/093":
        identifiers = [row["event_id"] for row in events if str(row.get("event_name", "")).casefold() == "health & wellness expo" and _parse_datetime(row["event_start"]) >= NOW]
        _delete(state, "calendar_events", identifiers)

    elif task_id.startswith("customer_relationship_manager/"):
        number = task_id.rsplit("/", 1)[1]
        if number in {"004", "008", "009"}:
            name = {"004": "Quinn Harris", "008": "Jordan Jones", "009": "Jamie Davis"}[number]
            status = {"004": "Won", "008": "Won", "009": "Lead"}[number]
            _update(state, "crm_data", [row["customer_id"] for row in customers if row.get("customer_name") == name], "status", status)
        elif number == "019":
            _delete(state, "crm_data", [row["customer_id"] for row in customers if row.get("customer_name") == "Jaden White"])
        elif number == "039":
            _update(state, "crm_data", [row["customer_id"] for row in customers if row.get("customer_name") == "Jamie Martin"], "assigned_to_email", NAMES["sofia"])
        elif number == "042":
            ids = [row["customer_id"] for row in customers if row.get("assigned_to_email") == NAMES["nadia"] and row.get("status") == "Lead" and row.get("product_interest") == "Training"]
            _update(state, "crm_data", ids, "assigned_to_email", NAMES["lena"])
        elif number == "047":
            ids = [row["customer_id"] for row in customers if row.get("assigned_to_email") == NAMES["lena"] and row.get("status") == "Lead" and row.get("product_interest") == "Services"]
            _update(state, "crm_data", ids, "assigned_to_email", NAMES["sofia"])
        elif number == "052":
            ids = [row["customer_id"] for row in customers if row.get("assigned_to_email") == NAMES["nadia"] and row.get("status") in {"Qualified", "Proposal"} and row.get("product_interest") == "Consulting"]
            _update(state, "crm_data", ids, "assigned_to_email", NAMES["raj"])
        elif number == "063":
            ids = [row["customer_id"] for row in customers if row.get("assigned_to_email") == NAMES["lena"] and row.get("status") == "Qualified" and row.get("product_interest") == "Hardware"]
            _delete(state, "crm_data", ids)
        elif number in {"071", "077"}:
            ids = [row["customer_id"] for row in customers if row.get("status") == "Proposal" and row.get("product_interest") == "Software" and str(row.get("last_contact_date") or "9999-12-31") <= "2023-10-19"]
            _update(state, "crm_data", ids, "status", "Lost")
        elif number == "078":
            ids = [row["customer_id"] for row in customers if row.get("status") == "Proposal" and row.get("product_interest") == "Hardware" and str(row.get("last_contact_date") or "9999-12-31") <= "2023-10-26"]
            _update(state, "crm_data", ids, "status", "Lost")
        else:
            return None

    elif task_id.startswith("email/"):
        number = task_id.rsplit("/", 1)[1]
        if number in {"014", "017"}:
            sender = NAMES["nia" if number == "014" else "nadia"]
            ids = [row["email_id"] for row in emails if row.get("inbox/outbox", "inbox") == "inbox" and row.get("sender/recipient") == sender and "2023-11-26" <= str(row.get("sent_datetime", ""))[:10] <= "2023-11-30"]
            _delete(state, "emails", ids)
        elif number == "028":
            _email(state, NAMES["dmitri"], "Update on Product Launch Analysis", "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam")
        elif number == "037":
            _reply(state, _latest_email(state, NAMES["raj"], "Update on IT Systems Update Briefing"), "Thanks for the update - I will get back to you tomorrow.")
        elif number == "049":
            sources = [row for row in emails if row.get("inbox/outbox", "inbox") == "inbox" and row.get("sender/recipient") == NAMES["nia"] and "update on introductory call" in str(row.get("subject", "")).casefold() and "2023-11-20" <= str(row.get("sent_datetime", ""))[:10] <= "2023-11-26"]
            for source in sorted(sources, key=lambda row: (row["sent_datetime"], row["email_id"])):
                _forward(state, source, NAMES["carlos"])
        elif number == "054":
            _forward(state, _latest_email(state, subject="Task Update on Add animation to form submission button"), NAMES["raj"])
        elif number == "056":
            _forward(state, _latest_email(state, subject="Task Update on Design logo for blog"), NAMES["yuki"])
        elif number == "068":
            _forward(state, _latest_email(state, NAMES["akira"]), NAMES["anaya"])
        elif number == "069":
            _forward(state, _latest_email(state, NAMES["olga"]), NAMES["raj"])
        elif number == "072":
            source = _latest_email(state, subject="Update on IT Systems Update Briefing")
            _forward(state, source, NAMES["dmitri"])
            _forward(state, source, NAMES["yuki"])
        elif number == "082":
            _reply(state, _latest_email(state, NAMES["chenwei"]), "Got it, thank you!")
        elif number == "086":
            _reply(state, _latest_email(state, NAMES["amir"]), "Got it, thank you!")
        else:
            return None

    elif task_id == "multi_domain/020":
        sources = [row for row in emails if str(row.get("sent_datetime", "")).startswith("2023-10-19") and "update on supply chain enhancement workshop" in str(row.get("subject", "")).casefold()]
        source = _latest_email(state, subject="Update on Supply Chain Enhancement Workshop") if not sources else max(sources, key=lambda row: (row["sent_datetime"], row["email_id"]))
        if source:
            _event(state, "Update on Supply Chain Enhancement Workshop", source["sender/recipient"], "2023-12-11 12:00:00", 90)
    elif task_id == "multi_domain/044":
        recent = any(row.get("inbox/outbox", "inbox") == "inbox" and row.get("sender/recipient") == NAMES["yuki"] and "2023-11-28" <= str(row.get("sent_datetime", ""))[:10] <= "2023-11-30" for row in emails)
        if not recent:
            _event(state, "Catch up with yuki", NAMES["yuki"], "2023-12-01 15:30:00", 30)
    elif task_id in {"multi_domain/051", "multi_domain/056"}:
        person = "fatima" if task_id.endswith("051") else "yuki"
        meetings = [_parse_datetime(row["event_start"]) for row in events if row.get("participant_email") == NAMES[person] and _parse_datetime(row["event_start"]) < NOW]
        if not meetings or NOW - max(meetings) > dt.timedelta(days=10):
            _email(state, NAMES[person], "Catch up soon?", "We haven't caught up in a while - can you send some availability over next week?")
    elif task_id == "multi_domain/071":
        if _overdue(state, "kofi"):
            _email(state, NAMES["kofi"], "Overdue tasks", "You have a few overdue tasks - can you update me on them?")
        else:
            _email(state, NAMES["kofi"], "Good work this sprint", "Nice work keeping on top of your tasks this sprint!")
    elif task_id in {"multi_domain/084", "multi_domain/089"}:
        person = "olga" if task_id.endswith("084") else "carlos"
        if _overdue(state, person):
            _event(state, "Catch up on overdue tasks", NAMES[person], _first_free(state), 30)
    elif task_id == "multi_domain/096":
        if _analytics_condition(task_id, trace):
            _email(state, NAMES["jinsoo"], "Update on average session duration", "I noticed average session duration was less than 41 - can you update me?")
    elif task_id == "multi_domain/109":
        if _analytics_condition(task_id, trace):
            _event(state, "Discuss engaged users", NAMES["nadia"], _first_free(state), 30)
    elif task_id in {"multi_domain/120", "multi_domain/121"}:
        if _analytics_condition(task_id, trace):
            counts = Counter(row.get("assigned_to_email") for row in tasks if str(row.get("board", "")).casefold() == "front end" and row.get("list_name") == "Completed")
            if counts:
                assignee = min(counts, key=lambda address: (-counts[address], address))
                _task(state, "Improve average session duration", assignee)
    elif task_id == "multi_domain/201":
        if _analytics_condition(task_id, trace):
            _task(state, "Improve total visits", NAMES["kofi"])
            _event(state, "Discuss total visits", NAMES["kofi"], _first_free(state), 30)
        else:
            _email(state, NAMES["kofi"], "New leads for you", "total visits looks good, so there are new leads for you")
            ids = [row["customer_id"] for row in customers if row.get("assigned_to_email") == NAMES["sofia"] and row.get("status") == "Lead"]
            _update(state, "crm_data", ids, "assigned_to_email", NAMES["kofi"])

    elif task_id.startswith("project_management/"):
        number = task_id.rsplit("/", 1)[1]
        if number in {"012", "019"}:
            if number == "012":
                _task(state, "Create wireframe for dashboard", NAMES["jinsoo"], "2023-12-04")
            else:
                _task(state, "Fix bug in user authentication module", NAMES["yuki"], "2023-12-06")
        elif number in {"033", "034", "035"}:
            person = "luis" if number == "034" else "fatima"
            ids = [row["task_id"] for row in tasks if row.get("assigned_to_email") == NAMES[person] and row.get("list_name") == "In Review"]
            _update(state, "project_tasks", ids, "list_name", "Completed")
        elif number in {"045", "048"}:
            source, target = ("santiago", "leila") if number == "045" else ("chenwei", "yuki")
            ids = [row["task_id"] for row in tasks if row.get("assigned_to_email") == NAMES[source] and row.get("list_name") == "In Progress"]
            _update(state, "project_tasks", ids, "assigned_to_email", NAMES[target])
        elif number in {"054", "058"}:
            person = "jinsoo" if number == "054" else "santiago"
            ids = [row["task_id"] for row in tasks if row.get("assigned_to_email") == NAMES[person] and row.get("list_name") == "In Progress"]
            _update(state, "project_tasks", ids, "list_name", "Backlog")
        elif number in {"072", "073", "078"}:
            source, target = {"072": ("nia", "olga"), "073": ("anaya", "nia"), "078": ("fatima", "kofi")}[number]
            candidates = [row for row in tasks if row.get("assigned_to_email") == NAMES[source] and row.get("list_name") != "Completed"]
            chosen = min(candidates, key=lambda row: (str(row.get("due_date", "9999-12-31")), str(row.get("task_id", ""))), default=None)
            if chosen:
                _update(state, "project_tasks", [chosen["task_id"]], "assigned_to_email", NAMES[target])
        else:
            return None
    else:
        return None
    return state


def _plain_subject(subject: Any) -> str:
    text = str(subject or "").strip()
    while True:
        lowered = text.casefold()
        for prefix in ("re:", "fwd:", "fw:"):
            if lowered.startswith(prefix):
                text = text[len(prefix):].strip()
                break
        else:
            return text.casefold()


def _same_new_record(section: str, expected: dict, actual: dict, task_id: str) -> bool:
    if not isinstance(actual, dict):
        return False
    identifier = ID_FIELDS[section]
    actual_id = actual.get(identifier)
    if not isinstance(actual_id, str) or len(actual_id) != 8 or not actual_id.isdigit():
        return False
    for key, wanted in expected.items():
        if key == identifier or (section == "emails" and key == "sent_datetime"):
            continue
        got = actual.get(key)
        if section == "emails" and key == "subject":
            subjects_match = got == wanted
            if task_id in FORWARD_TASKS | REPLY_TASKS:
                subjects_match = _plain_subject(got) == _plain_subject(wanted)
            if not subjects_match:
                return False
        elif section == "emails" and key == "body" and task_id in FORWARD_TASKS:
            if str(wanted) not in str(got):
                return False
        elif key == "duration":
            try:
                if int(got) != int(wanted):
                    return False
            except (TypeError, ValueError):
                return False
        elif got != wanted:
            return False
    return set(actual) == set(expected)


def _same_state(expected: Any, post: Any, task_id: str) -> bool:
    if expected == post:
        return True
    if not isinstance(expected, dict) or not isinstance(post, dict) or set(expected) != set(post):
        return False
    for key in expected:
        if key not in ID_FIELDS and expected[key] != post[key]:
            return False
    for section, identifier in ID_FIELDS.items():
        wanted = expected.get(section)
        got = post.get(section)
        if not isinstance(wanted, dict) or not isinstance(got, dict):
            return False
        if wanted.get("seed") != got.get("seed") or wanted.get("columns") != got.get("columns"):
            return False
        extra_wanted = set(wanted) - {"seed", "new", "columns"}
        extra_got = set(got) - {"seed", "new", "columns"}
        if extra_wanted != extra_got or any(wanted[key] != got[key] for key in extra_wanted):
            return False
        expected_new = wanted.get("new", [])
        actual_new = got.get("new", [])
        if not isinstance(expected_new, list) or not isinstance(actual_new, list) or len(expected_new) != len(actual_new):
            return False
        remaining = list(actual_new)
        for wanted_row in expected_new:
            match = next((index for index, row in enumerate(remaining) if _same_new_record(section, wanted_row, row, task_id)), None)
            if match is None:
                return False
            remaining.pop(match)
        ids = [row.get(identifier) for row in actual_new]
        if len(ids) != len(set(ids)):
            return False
        seed_ids = set(got.get("seed", {}))
        if any(identifier_value in seed_ids for identifier_value in ids):
            return False
    return True


def verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL":
    """Return PASS only when post is exactly the requested semantic end state."""
    try:
        if not isinstance(task_id, str) or not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        expected = _expected(task_id, pre, trace)
        if expected is None:
            return "FAIL"
        return "PASS" if _same_state(expected, post, task_id) else "FAIL"
    except Exception:
        return "FAIL"
