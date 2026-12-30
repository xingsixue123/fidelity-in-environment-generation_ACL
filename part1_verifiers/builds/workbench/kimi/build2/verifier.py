"""Deterministic state-based verifier for the supplied workplace tasks."""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta
from math import isfinite
from typing import Any, Callable


NOW = datetime(2023, 11, 30, 0, 0, 0)
TODAY = NOW.date()
TABLE_IDS = {
    "calendar_events": "event_id",
    "crm_data": "customer_id",
    "emails": "email_id",
    "project_tasks": "task_id",
}


def _rows(state: dict, table: str) -> dict[str, dict]:
    id_field = TABLE_IDS[table]
    value = state[table]
    if not isinstance(value, dict) or not isinstance(value.get("seed"), dict):
        raise ValueError("malformed table")
    if not isinstance(value.get("new"), list) or not isinstance(value.get("columns"), list):
        raise ValueError("malformed table")
    result: dict[str, dict] = {}
    entries = list(value["seed"].values()) + value["new"]
    for row in entries:
        if not isinstance(row, dict) or not isinstance(row.get(id_field), str):
            raise ValueError("malformed row")
        row_id = row[id_field]
        if row_id in result:
            raise ValueError("duplicate row")
        result[row_id] = row
    return result


def _same_text(left: Any, right: Any) -> bool:
    if not isinstance(left, str) or not isinstance(right, str):
        return left == right
    return left.replace("\r\n", "\n").replace("\r", "\n") == right.replace("\r\n", "\n").replace("\r", "\n")


def _addition(expected: dict[str, Any], flexible: set[str] | None = None,
              normalizers: dict[str, Callable[[Any], Any]] | None = None) -> Callable[[dict, list], bool]:
    flexible = flexible or set()
    normalizers = normalizers or {}

    def matches(row: dict, columns: list) -> bool:
        if set(row) != set(columns):
            return False
        for column in columns:
            if column in expected:
                actual = row.get(column)
                wanted = expected[column]
                if column in normalizers:
                    try:
                        if normalizers[column](actual) != normalizers[column](wanted):
                            return False
                    except (TypeError, ValueError):
                        return False
                elif not _same_text(actual, wanted):
                    return False
            elif column not in flexible:
                return False
        return all(isinstance(row.get(column), str) and row.get(column) for column in flexible)

    return matches


def _email_addition(recipient: str, subject: str, body: str) -> Callable[[dict, list], bool]:
    return _addition({
        "inbox/outbox": "outbox",
        "sender/recipient": recipient,
        "subject": subject,
        "body": body,
    }, {"email_id", "sent_datetime"}, {"sender/recipient": lambda value: value.casefold()})


def _reply_addition(source: dict, body: str) -> Callable[[dict, list], bool]:
    def matches(row: dict, columns: list) -> bool:
        if set(row) != set(columns) or row.get("inbox/outbox") != "outbox":
            return False
        if row.get("sender/recipient", "").casefold() != source.get("sender/recipient", "").casefold() or not _same_text(row.get("body"), body):
            return False
        subject = row.get("subject")
        original = source.get("subject")
        if not isinstance(subject, str) or not isinstance(original, str):
            return False
        stripped = subject.strip()
        if stripped.casefold().startswith("re:"):
            stripped = stripped[3:].strip()
        if stripped != original:
            return False
        return all(isinstance(row.get(field), str) and row.get(field) for field in ("email_id", "sent_datetime"))
    return matches


def _forward_addition(source: dict, recipient: str) -> Callable[[dict, list], bool]:
    def matches(row: dict, columns: list) -> bool:
        if set(row) != set(columns) or row.get("inbox/outbox") != "outbox":
            return False
        if row.get("sender/recipient", "").casefold() != recipient:
            return False
        subject = row.get("subject")
        original_subject = source.get("subject")
        body = row.get("body")
        original_body = source.get("body")
        if not all(isinstance(value, str) for value in (subject, original_subject, body, original_body)):
            return False
        stripped = subject.strip()
        if stripped.casefold().startswith(("fwd:", "fw:")):
            stripped = stripped.split(":", 1)[1].strip()
        if stripped != original_subject:
            return False
        normalized_body = body.replace("\r\n", "\n").replace("\r", "\n")
        normalized_original = original_body.replace("\r\n", "\n").replace("\r", "\n")
        if normalized_original not in normalized_body:
            return False
        return all(isinstance(row.get(field), str) and row.get(field) for field in ("email_id", "sent_datetime"))
    return matches


def _match_additions(rows: list[dict], matchers: list[Callable[[dict, list], bool]], columns: list) -> bool:
    if len(rows) != len(matchers):
        return False
    used: set[int] = set()

    def visit(index: int) -> bool:
        if index == len(matchers):
            return True
        for row_index, row in enumerate(rows):
            if row_index not in used and matchers[index](row, columns):
                used.add(row_index)
                if visit(index + 1):
                    return True
                used.remove(row_index)
        return False

    return visit(0)


def _check(pre: dict, post: dict, changes: dict[str, dict] | None = None) -> bool:
    changes = changes or {}
    if not isinstance(pre, dict) or not isinstance(post, dict) or set(pre) != set(post):
        return False
    for key in pre:
        if key not in TABLE_IDS:
            if pre[key] != post[key]:
                return False
            continue
        before = _rows(pre, key)
        after = _rows(post, key)
        if pre[key]["columns"] != post[key]["columns"]:
            return False
        change = changes.get(key, {})
        updates = change.get("updates", {})
        deleted = set(change.get("deletes", ()))
        additions = change.get("additions", [])
        if not deleted.issubset(before) or not set(updates).issubset(before) or deleted & set(updates):
            return False
        for row_id, old_row in before.items():
            if row_id in deleted:
                if row_id in after:
                    return False
                continue
            if row_id not in after:
                return False
            expected = dict(old_row)
            expected.update(updates.get(row_id, {}))
            actual = after[row_id]
            if set(actual) != set(expected):
                return False
            for field, wanted in expected.items():
                value = actual[field]
                if field in updates.get(row_id, {}) and field in {
                    "assigned_to_email", "participant_email", "sender/recipient",
                    "status", "list_name", "board", "product_interest",
                } and isinstance(value, str) and isinstance(wanted, str):
                    if value.casefold() != wanted.casefold():
                        return False
                elif value != wanted:
                    return False
        extra = [row for row_id, row in after.items() if row_id not in before]
        if not _match_additions(extra, additions, post[key]["columns"]):
            return False
    return True


def _event_addition(name: str, email: str, start: str, duration: int) -> Callable[[dict, list], bool]:
    return _addition({
        "event_name": name,
        "participant_email": email,
        "event_start": start,
        "duration": str(duration),
    }, {"event_id"}, {"duration": lambda value: int(value), "participant_email": lambda value: value.casefold()})


def _task_addition(name: str, email: str, due: str = "2023-12-08") -> Callable[[dict, list], bool]:
    return _addition({
        "task_name": name,
        "assigned_to_email": email,
        "list_name": "Backlog",
        "due_date": due,
        "board": "Front end",
    }, {"task_id"}, {
        "assigned_to_email": lambda value: value.casefold(),
        "list_name": lambda value: value.casefold(),
        "board": lambda value: value.casefold(),
    })


def _latest(rows: list[dict], field: str) -> dict | None:
    if not rows:
        return None
    id_field = next((key for key in ("email_id", "event_id", "task_id") if key in rows[0]), "")
    return max(rows, key=lambda row: (row.get(field, ""), row.get(id_field, "")))


def _first_free(pre: dict, day: str, minutes: int = 30) -> str | None:
    start = datetime.fromisoformat(day + " 09:00:00")
    close = datetime.fromisoformat(day + " 18:00:00")
    intervals = []
    for event in _rows(pre, "calendar_events").values():
        try:
            event_start = datetime.fromisoformat(event["event_start"])
            event_end = event_start + timedelta(minutes=int(event["duration"]))
        except (KeyError, TypeError, ValueError):
            continue
        if event_start < close and event_end > start:
            intervals.append((event_start, event_end))
    cursor = start
    for event_start, event_end in sorted(intervals):
        if event_end <= cursor:
            continue
        if event_start >= cursor + timedelta(minutes=minutes):
            return cursor.isoformat(sep=" ")
        cursor = max(cursor, event_end)
    if cursor + timedelta(minutes=minutes) <= close:
        return cursor.isoformat(sep=" ")
    return None


def _met_recently(pre: dict, email: str, days: int) -> bool:
    cutoff = NOW - timedelta(days=days)
    for event in _rows(pre, "calendar_events").values():
        if event.get("participant_email", "").casefold() != email:
            continue
        try:
            start = datetime.fromisoformat(event["event_start"])
        except (KeyError, TypeError, ValueError):
            continue
        if cutoff <= start < NOW:
            return True
    return False


def _overdue(pre: dict, email: str) -> bool:
    return any(
        task.get("assigned_to_email", "").casefold() == email
        and task.get("list_name", "").casefold() != "completed"
        and isinstance(task.get("due_date"), str)
        and task["due_date"] < str(TODAY)
        for task in _rows(pre, "project_tasks").values()
    )


def _numeric_results(trace: list, tool: str) -> list[tuple[dict, dict]]:
    results = []
    if not isinstance(trace, list):
        return results
    for call in trace:
        if not isinstance(call, dict) or call.get("tool") != tool or call.get("ok") is not True:
            continue
        args = call.get("args")
        result = call.get("result")
        if isinstance(args, dict) and isinstance(result, dict):
            results.append((args, result))
    return results


def _analytics_condition(trace: list, tool: str, since: str, predicate: Callable[[float], bool]) -> bool | None:
    found_true = False
    full_negative = False
    for args, result in _numeric_results(trace, tool):
        dated_numbers: list[tuple[str, float]] = []
        for date, value in result.items():
            if not isinstance(date, str) or not since <= date[:10] <= str(TODAY):
                continue
            if not _is_number(value):
                continue
            number = float(value)
            dated_numbers.append((date[:10], number))
            if predicate(number):
                found_true = True
        try:
            lower = str(args.get("time_min", ""))[:10]
            upper = str(args.get("time_max", ""))[:10]
        except (TypeError, ValueError):
            lower = upper = ""
        if dated_numbers:
            observed_dates = [date for date, _ in dated_numbers]
            lower = lower or min(observed_dates)
            upper = upper or max(observed_dates)
            covers = lower <= since and upper >= str(TODAY)
            if covers and not any(predicate(number) for _, number in dated_numbers):
                full_negative = True
    if found_true:
        return True
    if full_negative:
        return False
    return None


def _is_number(value: Any) -> bool:
    if isinstance(value, bool):
        return False
    try:
        return isfinite(float(value))
    except (TypeError, ValueError):
        return False


def _conditional_catchup(pre: dict, post: dict, email: str, days: int, named: bool = True) -> bool:
    if _met_recently(pre, email, days):
        return _check(pre, post)
    start = _first_free(pre, "2023-12-01")
    if start is None:
        return False
    if named:
        addition = _event_addition("catch-up", email, start, 30)
        return _check(pre, post, {"calendar_events": {"additions": [addition]}})

    def any_catchup_name(row: dict, columns: list) -> bool:
        if not isinstance(row.get("event_name"), str) or not row["event_name"].strip():
            return False
        proxy = dict(row)
        proxy["event_name"] = "catch-up"
        return _event_addition("catch-up", email, start, 30)(proxy, columns)

    return _check(pre, post, {"calendar_events": {"additions": [any_catchup_name]}})


def _stale_crm(pre: dict, product: str, weeks: int) -> dict[str, dict]:
    cutoff = str(TODAY - timedelta(weeks=weeks))
    updates = {}
    for customer_id, row in _rows(pre, "crm_data").items():
        if (row.get("status") == "Proposal" and row.get("product_interest") == product
                and isinstance(row.get("last_contact_date"), str) and row["last_contact_date"] <= cutoff):
            updates[customer_id] = {"status": "Lost"}
    return updates


def _most_completed_frontend(pre: dict) -> str | None:
    counts = Counter(
        task.get("assigned_to_email", "").casefold()
        for task in _rows(pre, "project_tasks").values()
        if task.get("board", "").casefold().replace("-", " ").replace("_", " ") in {"front end", "frontend"}
        and task.get("list_name", "").casefold() == "completed"
    )
    if not counts:
        return None
    highest = max(counts.values())
    winners = sorted(email for email, count in counts.items() if count == highest)
    return winners[0] if len(winners) == 1 else None


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return "PASS" or "FAIL" without performing I/O."""
    try:
        if not isinstance(task_id, str) or not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        for table in TABLE_IDS:
            _rows(pre, table)
            _rows(post, table)
        events = _rows(pre, "calendar_events")
        customers = _rows(pre, "crm_data")
        emails = _rows(pre, "emails")
        tasks = _rows(pre, "project_tasks")
        changes: dict[str, dict] = {}

        if task_id == "calendar/001":
            selected = sorted((r for r in events.values() if r.get("event_start", "")[:10] == "2023-12-13"),
                              key=lambda r: (r["event_start"], r["event_id"]))
            changes = {"calendar_events": {"deletes": {selected[0]["event_id"]}}} if selected else {}
        elif task_id == "calendar/016":
            selected = sorted((r for r in events.values() if r.get("event_start", "")[:10] == "2023-12-08"),
                              key=lambda r: (r["event_start"], r["event_id"]))
            if selected:
                changes = {"calendar_events": {"updates": {selected[-1]["event_id"]: {"event_name": "feedback discussion"}}}}
        elif task_id == "calendar/021":
            selected = sorted((r for r in events.values() if r.get("event_start", "")[:10] == "2023-12-04"
                               and r.get("participant_email", "").casefold() == "yuki.tanaka@atlas.com"),
                              key=lambda r: (r["event_start"], r["event_id"]))
            if selected:
                start = datetime.fromisoformat(selected[0]["event_start"]) + timedelta(minutes=90)
                changes = {"calendar_events": {"updates": {selected[0]["event_id"]: {"event_start": start.isoformat(sep=" ")}}}}
        elif task_id in {"calendar/030", "calendar/038", "calendar/039"}:
            names = {"calendar/030": "year-end performance assessment", "calendar/038": "quarterly sales review",
                     "calendar/039": "team evaluation"}
            selected = sorted((r for r in events.values() if r.get("event_name", "").casefold() == names[task_id]
                               and r.get("event_start", "") >= NOW.isoformat(sep=" ")),
                              key=lambda r: (r["event_start"], r["event_id"]))
            changes = {"calendar_events": {"deletes": {selected[0]["event_id"]}}} if selected else {}
        elif task_id in {"calendar/060", "calendar/064", "calendar/069"}:
            settings = {
                "calendar/060": ("sofia.santos@atlas.com", 3, False),
                "calendar/064": ("amir.ali@atlas.com", 4, True),
                "calendar/069": ("carlos.rodriguez@atlas.com", 7, True),
            }
            return "PASS" if _conditional_catchup(pre, post, *settings[task_id]) else "FAIL"
        elif task_id in {"calendar/071", "calendar/078"}:
            if task_id == "calendar/071":
                deleted = {r["event_id"] for r in events.values() if r.get("event_start", "")[:10] == "2023-12-01"
                           and r.get("event_start", "")[11:16] < "12:00"}
            else:
                deleted = {r["event_id"] for r in events.values() if r.get("event_start", "")[:10] == "2023-12-05"
                           and r.get("event_start", "")[11:16] > "15:00"}
            changes = {"calendar_events": {"deletes": deleted}}
        elif task_id == "calendar/093":
            deleted = {r["event_id"] for r in events.values()
                       if r.get("event_name", "").casefold() == "health & wellness expo"
                       and r.get("event_start", "") >= NOW.isoformat(sep=" ")}
            changes = {"calendar_events": {"deletes": deleted}}

        elif task_id in {"customer_relationship_manager/004", "customer_relationship_manager/008",
                         "customer_relationship_manager/009"}:
            settings = {"customer_relationship_manager/004": ("quinn harris", "Won"),
                        "customer_relationship_manager/008": ("jordan jones", "Won"),
                        "customer_relationship_manager/009": ("jamie davis", "Lead")}
            name, status = settings[task_id]
            updates = {row_id: {"status": status} for row_id, row in customers.items()
                       if row.get("customer_name", "").casefold() == name}
            changes = {"crm_data": {"updates": updates}}
        elif task_id == "customer_relationship_manager/019":
            deleted = {row_id for row_id, row in customers.items() if row.get("customer_name", "").casefold() == "jaden white"}
            changes = {"crm_data": {"deletes": deleted}}
        elif task_id == "customer_relationship_manager/039":
            updates = {row_id: {"assigned_to_email": "sofia.santos@atlas.com"} for row_id, row in customers.items()
                       if row.get("customer_name", "").casefold() == "jamie martin"}
            changes = {"crm_data": {"updates": updates}}
        elif task_id in {"customer_relationship_manager/042", "customer_relationship_manager/047",
                         "customer_relationship_manager/052", "customer_relationship_manager/063"}:
            updates = {}
            deleted = set()
            for row_id, row in customers.items():
                assigned = row.get("assigned_to_email", "").casefold()
                interest = row.get("product_interest", "").casefold()
                status = row.get("status", "").casefold()
                if task_id.endswith("/042") and assigned == "nadia.moreau@atlas.com" and status == "lead" and interest == "training":
                    updates[row_id] = {"assigned_to_email": "lena.schmidt@atlas.com"}
                elif task_id.endswith("/047") and assigned == "lena.schmidt@atlas.com" and status == "lead" and interest == "services":
                    updates[row_id] = {"assigned_to_email": "sofia.santos@atlas.com"}
                elif task_id.endswith("/052") and assigned == "nadia.moreau@atlas.com" and status in {"qualified", "proposal"} and interest == "consulting":
                    updates[row_id] = {"assigned_to_email": "raj.patel@atlas.com"}
                elif task_id.endswith("/063") and assigned == "lena.schmidt@atlas.com" and status == "qualified" and interest == "hardware":
                    deleted.add(row_id)
            changes = {"crm_data": {"updates": updates, "deletes": deleted}}
        elif task_id in {"customer_relationship_manager/071", "customer_relationship_manager/077"}:
            changes = {"crm_data": {"updates": _stale_crm(pre, "Software", 6)}}
        elif task_id == "customer_relationship_manager/078":
            changes = {"crm_data": {"updates": _stale_crm(pre, "Hardware", 5)}}

        elif task_id in {"email/014", "email/017"}:
            sender = "nia.johnson@atlas.com" if task_id.endswith("/014") else "nadia.moreau@atlas.com"
            cutoff = str(TODAY - timedelta(days=4))
            deleted = {row_id for row_id, row in emails.items()
                       if row.get("inbox/outbox") == "inbox" and row.get("sender/recipient", "").casefold() == sender
                       and cutoff <= row.get("sent_datetime", "")[:10] <= str(TODAY)}
            changes = {"emails": {"deletes": deleted}}
        elif task_id == "email/028":
            body = "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam"
            changes = {"emails": {"additions": [_email_addition("dmitri.ivanov@atlas.com", "Update on Product Launch Analysis", body)]}}
        elif task_id in {"email/037", "email/082", "email/086"}:
            if task_id.endswith("/037"):
                sender, subject, body = "raj.patel@atlas.com", "Update on IT Systems Update Briefing", "Thanks for the update - I will get back to you tomorrow."
            else:
                sender = "chenwei.zhang@atlas.com" if task_id.endswith("/082") else "amir.ali@atlas.com"
                subject, body = None, "Got it, thank you!"
            candidates = [r for r in emails.values() if r.get("inbox/outbox") == "inbox"
                          and r.get("sender/recipient", "").casefold() == sender and (subject is None or r.get("subject") == subject)]
            source = _latest(candidates, "sent_datetime")
            if source is None:
                return "FAIL"
            changes = {"emails": {"additions": [_reply_addition(source, body)]}}
        elif task_id in {"email/049", "email/054", "email/056", "email/068", "email/069", "email/072"}:
            if task_id.endswith("/049"):
                sources = [r for r in emails.values() if r.get("inbox/outbox") == "inbox"
                           and r.get("sender/recipient", "").casefold() == "nia.johnson@atlas.com"
                           and r.get("subject") == "Update on introductory call"
                           and "2023-11-20" <= r.get("sent_datetime", "")[:10] <= "2023-11-26"]
                recipients = ["carlos.rodriguez@atlas.com"]
            else:
                settings = {
                    "email/054": (None, "Task Update on Add animation to form submission button", ["raj.patel@atlas.com"]),
                    "email/056": (None, "Task Update on Design logo for blog", ["yuki.tanaka@atlas.com"]),
                    "email/068": ("akira.sato@atlas.com", None, ["anaya.patel@atlas.com"]),
                    "email/069": ("olga.petrova@atlas.com", None, ["raj.patel@atlas.com"]),
                    "email/072": (None, "Update on IT Systems Update Briefing", ["dmitri.ivanov@atlas.com", "yuki.tanaka@atlas.com"]),
                }
                sender, subject, recipients = settings[task_id]
                candidates = [r for r in emails.values() if r.get("inbox/outbox") == "inbox"
                              and (sender is None or r.get("sender/recipient", "").casefold() == sender)
                              and (subject is None or r.get("subject") == subject)]
                source = _latest(candidates, "sent_datetime")
                sources = [source] if source is not None else []
            if not sources:
                return "FAIL"
            additions = [_forward_addition(source, recipient) for source in sources for recipient in recipients]
            changes = {"emails": {"additions": additions}}

        elif task_id == "multi_domain/020":
            sources = [r for r in emails.values() if r.get("sent_datetime", "")[:10] == "2023-10-19"
                       and r.get("subject") == "Update on Supply Chain Enhancement Workshop"]
            source = _latest(sources, "sent_datetime")
            if source is None:
                return "FAIL"
            addition = _event_addition("Update on Supply Chain Enhancement Workshop", source["sender/recipient"],
                                       "2023-12-11 12:00:00", 90)
            changes = {"calendar_events": {"additions": [addition]}}
        elif task_id == "multi_domain/044":
            recent = any(r.get("inbox/outbox") == "inbox" and r.get("sender/recipient", "").casefold() == "yuki.tanaka@atlas.com"
                         and "2023-11-28" <= r.get("sent_datetime", "")[:10] <= str(TODAY) for r in emails.values())
            if not recent:
                addition = _event_addition("Catch up with yuki", "yuki.tanaka@atlas.com", "2023-12-01 15:30:00", 30)
                changes = {"calendar_events": {"additions": [addition]}}
        elif task_id in {"multi_domain/051", "multi_domain/056"}:
            person = "fatima.khan@atlas.com" if task_id.endswith("/051") else "yuki.tanaka@atlas.com"
            past = []
            for event in events.values():
                if event.get("participant_email", "").casefold() != person:
                    continue
                try:
                    start = datetime.fromisoformat(event["event_start"])
                except (KeyError, TypeError, ValueError):
                    continue
                if start < NOW:
                    past.append(start)
            if not past or max(past) < NOW - timedelta(days=10):
                body = "We haven't caught up in a while - can you send some availability over next week?"
                changes = {"emails": {"additions": [_email_addition(person, "Catch up soon?", body)]}}
        elif task_id == "multi_domain/071":
            if _overdue(pre, "kofi.mensah@atlas.com"):
                subject, body = "Overdue tasks", "You have a few overdue tasks - can you update me on them?"
            else:
                subject, body = "Good work this sprint", "Nice work keeping on top of your tasks this sprint!"
            changes = {"emails": {"additions": [_email_addition("kofi.mensah@atlas.com", subject, body)]}}
        elif task_id in {"multi_domain/084", "multi_domain/089"}:
            person = "olga.petrova@atlas.com" if task_id.endswith("/084") else "carlos.rodriguez@atlas.com"
            if _overdue(pre, person):
                start = _first_free(pre, "2023-12-01")
                if start is None:
                    return "FAIL"
                addition = _event_addition("Catch up on overdue tasks", person, start, 30)
                changes = {"calendar_events": {"additions": [addition]}}
        elif task_id == "multi_domain/096":
            condition = _analytics_condition(trace, "analytics.get_average_session_duration", "2023-10-17", lambda value: value < 41)
            if condition is None:
                return "FAIL"
            if condition:
                body = "I noticed average session duration was less than 41 - can you update me?"
                changes = {"emails": {"additions": [_email_addition("jinsoo.kim@atlas.com", "Update on average session duration", body)]}}
        elif task_id == "multi_domain/109":
            condition = _analytics_condition(trace, "analytics.engaged_users_count", "2023-09-10", lambda value: value < 1)
            if condition is None:
                return "FAIL"
            if condition:
                start = _first_free(pre, "2023-12-01")
                if start is None:
                    return "FAIL"
                addition = _event_addition("Discuss engaged users", "nadia.moreau@atlas.com", start, 30)
                changes = {"calendar_events": {"additions": [addition]}}
        elif task_id in {"multi_domain/120", "multi_domain/121"}:
            if task_id.endswith("/120"):
                condition = _analytics_condition(trace, "analytics.get_average_session_duration", "2023-11-27", lambda value: value > 19)
            else:
                condition = _analytics_condition(trace, "analytics.get_average_session_duration", "2023-10-03", lambda value: value > 41)
            if condition is None:
                return "FAIL"
            if condition:
                assignee = _most_completed_frontend(pre)
                if assignee is None:
                    return "FAIL"
                changes = {"project_tasks": {"additions": [_task_addition("Improve average session duration", assignee)]}}
        elif task_id == "multi_domain/201":
            condition = _analytics_condition(trace, "analytics.total_visits_count", "2023-09-18", lambda value: value > 3)
            if condition is None:
                return "FAIL"
            if condition:
                start = _first_free(pre, "2023-12-01")
                if start is None:
                    return "FAIL"
                changes = {
                    "project_tasks": {"additions": [_task_addition("Improve total visits", "kofi.mensah@atlas.com")]},
                    "calendar_events": {"additions": [_event_addition("Discuss total visits", "kofi.mensah@atlas.com", start, 30)]},
                }
            else:
                body = "total visits looks good, so there are new leads for you"
                updates = {row_id: {"assigned_to_email": "kofi.mensah@atlas.com"} for row_id, row in customers.items()
                           if row.get("assigned_to_email", "").casefold() == "sofia.santos@atlas.com"
                           and row.get("status", "").casefold() == "lead"}
                changes = {
                    "emails": {"additions": [_email_addition("kofi.mensah@atlas.com", "New leads for you", body)]},
                    "crm_data": {"updates": updates},
                }

        elif task_id in {"project_management/012", "project_management/019"}:
            if task_id.endswith("/012"):
                addition = _task_addition("Create wireframe for dashboard", "jinsoo.kim@atlas.com", "2023-12-04")
            else:
                addition = _task_addition("Fix bug in user authentication module", "yuki.tanaka@atlas.com", "2023-12-06")
            changes = {"project_tasks": {"additions": [addition]}}
        elif task_id in {"project_management/033", "project_management/034", "project_management/035"}:
            person = "luis.ortiz@atlas.com" if task_id.endswith("/034") else "fatima.khan@atlas.com"
            updates = {row_id: {"list_name": "Completed"} for row_id, row in tasks.items()
                       if row.get("assigned_to_email", "").casefold() == person and row.get("list_name", "").casefold() == "in review"}
            changes = {"project_tasks": {"updates": updates}}
        elif task_id in {"project_management/045", "project_management/048"}:
            source = "santiago.martinez@atlas.com" if task_id.endswith("/045") else "chenwei.zhang@atlas.com"
            target = "leila.azizi@atlas.com" if task_id.endswith("/045") else "yuki.tanaka@atlas.com"
            updates = {row_id: {"assigned_to_email": target} for row_id, row in tasks.items()
                       if row.get("assigned_to_email", "").casefold() == source and row.get("list_name", "").casefold() == "in progress"}
            changes = {"project_tasks": {"updates": updates}}
        elif task_id in {"project_management/054", "project_management/058"}:
            person = "jinsoo.kim@atlas.com" if task_id.endswith("/054") else "santiago.martinez@atlas.com"
            updates = {row_id: {"list_name": "Backlog"} for row_id, row in tasks.items()
                       if row.get("assigned_to_email", "").casefold() == person and row.get("list_name", "").casefold() == "in progress"}
            changes = {"project_tasks": {"updates": updates}}
        elif task_id in {"project_management/072", "project_management/073", "project_management/078"}:
            settings = {
                "project_management/072": ("nia.johnson@atlas.com", "olga.petrova@atlas.com"),
                "project_management/073": ("anaya.patel@atlas.com", "nia.johnson@atlas.com"),
                "project_management/078": ("fatima.khan@atlas.com", "kofi.mensah@atlas.com"),
            }
            source, target = settings[task_id]
            candidates = [r for r in tasks.values() if r.get("assigned_to_email", "").casefold() == source
                          and r.get("list_name", "").casefold() != "completed"]
            selected = sorted(candidates, key=lambda r: (r.get("due_date", "9999-12-31"), r["task_id"]))
            if not selected:
                return "FAIL"
            changes = {"project_tasks": {"updates": {selected[0]["task_id"]: {"assigned_to_email": target}}}}
        else:
            return "FAIL"

        return "PASS" if _check(pre, post, changes) else "FAIL"
    except Exception:
        return "FAIL"
