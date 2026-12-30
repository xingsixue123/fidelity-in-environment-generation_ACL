"""Deterministic verifier for the supplied tool-use evaluation tasks."""

from __future__ import annotations

import datetime as _dt
import json
import math
import re
from collections import Counter
from typing import Any


_MUTATING_TOOLS = {
    "calendar.create_event",
    "calendar.delete_event",
    "calendar.update_event",
    "customer_relationship_manager.add_customer",
    "customer_relationship_manager.delete_customer",
    "customer_relationship_manager.update_customer",
    "email.delete_email",
    "email.forward_email",
    "email.reply_email",
    "email.send_email",
    "project_management.create_task",
    "project_management.delete_task",
    "project_management.update_task",
}

_MUTATED_DOMAINS = {
    "calendar_events",
    "crm_data",
    "emails",
    "project_tasks",
}

_CURRENT_DATETIME = "2023-11-30 00:00:00"
_CURRENT_DATE = "2023-11-30"
_TOMORROW = "2023-12-01"
_NEXT_FRIDAY = "2023-12-08"


def _fail() -> str:
    return "FAIL"


def _pass() -> str:
    return "PASS"


def _text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value.strip().casefold()
    return str(value).strip().casefold()


def _norm_space(value: Any) -> str:
    return re.sub(r"\s+", " ", _text(value)).strip()


def _eq(left: Any, right: Any) -> bool:
    if isinstance(left, str) or isinstance(right, str):
        return _norm_space(left) == _norm_space(right)
    return left == right


def _duration(value: Any) -> int | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number) or not number.is_integer():
        return None
    return int(number)


def _date(value: Any) -> _dt.date | None:
    try:
        return _dt.date.fromisoformat(str(value)[:10])
    except (TypeError, ValueError):
        return None


def _datetime(value: Any) -> _dt.datetime | None:
    try:
        return _dt.datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None


def _domain(state: Any, key: str) -> Any:
    if not isinstance(state, dict):
        return None
    return state.get(key)


def _records(state: Any, domain_key: str, id_key: str) -> dict[str, dict[str, Any]]:
    domain = _domain(state, domain_key)
    output: dict[str, dict[str, Any]] = {}
    if isinstance(domain, dict):
        seed = domain.get("seed")
        if isinstance(seed, dict):
            for key, value in seed.items():
                if isinstance(value, dict):
                    output[str(key)] = value
        elif isinstance(seed, list):
            for value in seed:
                if isinstance(value, dict) and id_key in value:
                    output[str(value[id_key])] = value
    elif isinstance(domain, list):
        for value in domain:
            if isinstance(value, dict) and id_key in value:
                output[str(value[id_key])] = value

    additions = domain.get("new") if isinstance(domain, dict) else None
    if isinstance(additions, list):
        for value in additions:
            if isinstance(value, dict) and id_key in value:
                output[str(value[id_key])] = value
            elif isinstance(value, str) and value in output:
                output[value] = output[value]
    return output


def _field(record: Any, key: str) -> Any:
    if not isinstance(record, dict):
        return None
    return record.get(key)


def _successful_calls(trace: Any) -> list[tuple[str, dict[str, Any]]] | None:
    if not isinstance(trace, list):
        return None
    output: list[tuple[str, dict[str, Any]]] = []
    for entry in trace:
        if not isinstance(entry, dict) or not isinstance(entry.get("tool"), str):
            return None
        args = entry.get("args")
        if not isinstance(args, dict):
            return None
        if entry.get("ok") is True:
            output.append((entry["tool"], args))
    return output


def _mutations(calls: list[tuple[str, dict[str, Any]]]) -> list[tuple[str, dict[str, Any]]]:
    return [(tool, args) for tool, args in calls if tool in _MUTATING_TOOLS]


def _required_args(args: dict[str, Any], keys: tuple[str, ...]) -> tuple[Any, ...] | None:
    if any(key not in args for key in keys):
        return None
    values: list[Any] = []
    for key in keys:
        value = args[key]
        if key in {"body", "subject", "event_name", "task_name", "field", "new_value"}:
            value = _norm_space(value)
        elif key == "duration":
            value = _duration(value)
        values.append(value)
    return tuple(values)


def _calls_match(
    calls: list[tuple[str, dict[str, Any]]],
    expected: list[tuple[str, tuple[str, ...], Any]],
) -> bool:
    expected_tools = {tool for tool, _, _ in expected}
    actual_counter: Counter[tuple[str, tuple[Any, ...]]] = Counter()
    for tool, args in calls:
        if tool not in expected_tools:
            return False
        for expected_tool, keys, _ in expected:
            if tool != expected_tool:
                continue
            signature = _required_args(args, keys)
            if signature is None:
                return False
            actual_counter[(tool, signature)] += 1

    expected_counter: Counter[tuple[str, tuple[Any, ...]]] = Counter()
    for tool, keys, values in expected:
        signature = tuple(
            _norm_space(value)
            if key in {"body", "subject", "event_name", "task_name", "field", "new_value"}
            else value
            for key, value in zip(keys, values.values())
        )
        expected_counter[(tool, signature)] += 1
    return actual_counter == expected_counter


def _relevant_keys(tool: str) -> tuple[str, ...]:
    if tool == "calendar.create_event":
        return ("event_name", "participant_email", "event_start", "duration")
    if tool == "calendar.delete_event":
        return ("event_id",)
    if tool == "calendar.update_event":
        return ("event_id", "field", "new_value")
    if tool == "customer_relationship_manager.delete_customer":
        return ("customer_id",)
    if tool == "customer_relationship_manager.update_customer":
        return ("customer_id", "field", "new_value")
    if tool == "email.delete_email":
        return ("email_id",)
    if tool == "email.forward_email":
        return ("email_id", "recipient")
    if tool == "email.reply_email":
        return ("email_id", "body")
    if tool == "email.send_email":
        return ("recipient", "subject", "body")
    if tool == "project_management.create_task":
        return ("task_name", "assigned_to_email", "list_name", "due_date", "board")
    if tool == "project_management.delete_task":
        return ("task_id",)
    if tool == "project_management.update_task":
        return ("task_id", "field", "new_value")
    return ()


def _same_mutations(
    mutations: list[tuple[str, dict[str, Any]]],
    expected: list[tuple[str, dict[str, Any]]],
) -> bool:
    specs = [(tool, _relevant_keys(tool), values) for tool, values in expected]
    return _calls_match(mutations, specs)


def _all_records_equal(pre: Any, post: Any) -> bool:
    shapes = {
        "calendar_events": "event_id",
        "crm_data": "customer_id",
        "emails": "email_id",
        "project_tasks": "task_id",
    }
    for domain, id_key in shapes.items():
        if _records(pre, domain, id_key) != _records(post, domain, id_key):
            return False
    return True


def _record_matches(record: Any, expected: dict[str, Any]) -> bool:
    if not isinstance(record, dict):
        return False
    for key, value in expected.items():
        actual = record.get(key)
        if key == "duration":
            if _duration(actual) != _duration(value):
                return False
        else:
            if not _eq(actual, value):
                return False
    return True


def _has_record(records: dict[str, dict[str, Any]], expected: dict[str, Any]) -> bool:
    return any(_record_matches(record, expected) for record in records.values())


def _future_events(pre: Any, after: str = _CURRENT_DATETIME) -> list[dict[str, Any]]:
    records = _records(pre, "calendar_events", "event_id")
    events = [record for record in records.values() if _datetime(record.get("event_start"))]
    return [event for event in events if str(event.get("event_start")) >= after]


def _events_on_date(pre: Any, day: str) -> list[dict[str, Any]]:
    return sorted(
        [event for event in _records(pre, "calendar_events", "event_id").values()
         if _eq(str(_field(event, "event_start"))[:10], day)],
        key=lambda event: str(_field(event, "event_start")),
    )


def _met_with(pre: Any, name: str, days: int) -> bool:
    start_date = (_dt.date.fromisoformat(_CURRENT_DATE) - _dt.timedelta(days=days)).isoformat()
    for event in _records(pre, "calendar_events", "event_id").values():
        participant = _text(_field(event, "participant_email"))
        event_start = str(_field(event, "event_start"))
        if name in participant and start_date <= event_start[:10] <= _CURRENT_DATE:
            return True
    return False


def _earliest_free_tomorrow(pre: Any, duration_minutes: int) -> str:
    events = [
        event for event in _records(pre, "calendar_events", "event_id").values()
        if str(_field(event, "event_start"))[:10] == _TOMORROW
    ]
    day_start = _dt.datetime.fromisoformat(f"{_TOMORROW} 09:00:00")
    day_end = _dt.datetime.fromisoformat(f"{_TOMORROW} 18:00:00")
    candidate = day_start
    while candidate + _dt.timedelta(minutes=duration_minutes) <= day_end:
        candidate_end = candidate + _dt.timedelta(minutes=duration_minutes)
        busy = False
        for event in events:
            start = _datetime(_field(event, "event_start"))
            duration = _duration(_field(event, "duration"))
            if start is None or duration is None:
                continue
            end = start + _dt.timedelta(minutes=duration)
            if candidate < end and candidate_end > start:
                busy = True
                break
        if not busy:
            return candidate.strftime("%Y-%m-%d %H:%M:%S")
        candidate += _dt.timedelta(minutes=15)
    return ""


def _email_id_for(pre: Any, predicate: Any, latest: bool = False) -> str | None:
    matches = [
        record for record in _records(pre, "emails", "email_id").values()
        if predicate(record)
    ]
    if not matches:
        return None
    if latest:
        return str(_field(max(matches, key=lambda record: str(_field(record, "sent_datetime"))), "email_id"))
    return str(_field(matches[0], "email_id"))


def _analytics_condition(trace: Any, tool: str, comparison: str, threshold: float, since: str) -> bool | None:
    if not isinstance(trace, list):
        return None
    values: list[float] = []
    covered = False
    for entry in trace:
        if not isinstance(entry, dict) or entry.get("tool") != tool or entry.get("ok") is not True:
            continue
        args = entry.get("args")
        if not isinstance(args, dict):
            return None
        start = _date(args.get("time_min"))
        end = _date(args.get("time_max"))
        if start is None or end is None:
            return None
        if start > _date(since) or end < _dt.date.fromisoformat(_CURRENT_DATE) - _dt.timedelta(days=1):
            continue
        covered = True
        result = entry.get("result")
        if isinstance(result, str):
            try:
                result = json.loads(result)
            except json.JSONDecodeError:
                return None
        if not isinstance(result, dict):
            return None
        for key, value in result.items():
            if _date(key) is None or _date(key) < _date(since):
                continue
            try:
                number = float(value)
            except (TypeError, ValueError):
                return None
            values.append(number)
    if not covered or not values:
        return None
    if comparison == "<":
        return any(value < threshold for value in values)
    if comparison == ">":
        return any(value > threshold for value in values)
    return None


def _verify_calendar(task_id: str, pre: Any, post: Any, mutations: list[tuple[str, dict[str, Any]]]) -> str:
    events = _records(pre, "calendar_events", "event_id")
    post_events = _records(post, "calendar_events", "event_id")

    if task_id == "calendar/001":
        target = _events_on_date(pre, "2023-12-13")[:1]
        if not target:
            return _fail()
        event_id = str(_field(target[0], "event_id"))
        if not _same_mutations(mutations, [("calendar.delete_event", {"event_id": event_id})]):
            return _fail()
        return _pass() if event_id not in post_events else _fail()

    if task_id == "calendar/016":
        target = _events_on_date(pre, "2023-12-08")[-1:]
        if not target:
            return _fail()
        event_id = str(_field(target[0], "event_id"))
        expected = [("calendar.update_event", {"event_id": event_id, "field": "event_name", "new_value": "feedback discussion"})]
        if not _same_mutations(mutations, expected):
            return _fail()
        return _pass() if _eq(_field(post_events.get(event_id), "event_name"), "feedback discussion") else _fail()

    if task_id == "calendar/021":
        targets = [
            event for event in _events_on_date(pre, "2023-12-04")
            if "yuki" in _text(_field(event, "participant_email"))
        ][:1]
        if not targets:
            return _fail()
        event_id = str(_field(targets[0], "event_id"))
        original_start = _datetime(_field(targets[0], "event_start"))
        if original_start is None:
            return _fail()
        new_start = (original_start + _dt.timedelta(minutes=90)).strftime("%Y-%m-%d %H:%M:%S")
        expected = [("calendar.update_event", {"event_id": event_id, "field": "event_start", "new_value": new_start})]
        if not _same_mutations(mutations, expected):
            return _fail()
        return _pass() if _eq(_field(post_events.get(event_id), "event_start"), new_start) else _fail()

    if task_id in {"calendar/030", "calendar/038", "calendar/039"}:
        phrase = {
            "calendar/030": "year-end performance assessment",
            "calendar/038": "quarterly sales review",
            "calendar/039": "team evaluation",
        }[task_id]
        target = _future_events(pre)[0:1]
        matching = [event for event in _future_events(pre) if phrase in _text(_field(event, "event_name"))]
        if not matching:
            return _fail()
        event_id = str(_field(min(matching, key=lambda event: str(_field(event, "event_start"))), "event_id"))
        if not _same_mutations(mutations, [("calendar.delete_event", {"event_id": event_id})]):
            return _fail()
        return _pass() if event_id not in post_events else _fail()

    if task_id == "calendar/060":
        if _met_with(pre, "sofia", 3):
            return _pass() if not mutations and _all_records_equal(pre, post) else _fail()
        start = _earliest_free_tomorrow(pre, 30)
        expected_record = {
            "event_name": "catch-up",
            "participant_email": "sofia.santos@atlas.com",
            "event_start": start,
            "duration": 30,
        }
        expected = [("calendar.create_event", expected_record)]
        if not _same_mutations(mutations, expected):
            return _fail()
        return _pass() if _has_record(post_events, expected_record) else _fail()

    if task_id in {"calendar/064", "calendar/069"}:
        person = "amir" if task_id == "calendar/064" else "carlos"
        days = 4 if task_id == "calendar/064" else 7
        if _met_with(pre, person, days):
            return _pass() if not mutations and _all_records_equal(pre, post) else _fail()
        start = _earliest_free_tomorrow(pre, 30)
        expected_record = {
            "event_name": "catch-up",
            "participant_email": f"{person}.{'ali' if person == 'amir' else 'rodriguez'}@atlas.com",
            "event_start": start,
            "duration": 30,
        }
        expected = [("calendar.create_event", expected_record)]
        if not _same_mutations(mutations, expected):
            return _fail()
        return _pass() if _has_record(post_events, expected_record) else _fail()

    if task_id == "calendar/071":
        targets = [event for event in _events_on_date(pre, _TOMORROW) if str(_field(event, "event_start"))[11:] < "12:00:00"]
        expected = [("calendar.delete_event", {"event_id": str(_field(event, "event_id"))}) for event in targets]
        if not _same_mutations(mutations, expected):
            return _fail()
        return _pass() if all(str(_field(event, "event_id")) not in post_events for event in targets) else _fail()

    if task_id == "calendar/078":
        targets = [
            event for event in _events_on_date(pre, "2023-12-05")
            if str(_field(event, "event_start"))[11:] >= "15:00:00"
        ]
        if targets:
            expected = [("calendar.delete_event", {"event_id": str(_field(event, "event_id"))}) for event in targets]
            if not _same_mutations(mutations, expected):
                return _fail()
            return _pass() if all(str(_field(event, "event_id")) not in post_events for event in targets) else _fail()
        return _pass() if not mutations and _all_records_equal(pre, post) else _fail()

    if task_id == "calendar/093":
        targets = [
            event for event in _future_events(pre)
            if "health & wellness expo" in _text(_field(event, "event_name"))
        ]
        if not targets:
            return _fail()
        expected = [("calendar.delete_event", {"event_id": str(_field(event, "event_id"))}) for event in targets]
        if not _same_mutations(mutations, expected):
            return _fail()
        return _pass() if all(str(_field(event, "event_id")) not in post_events for event in targets) else _fail()

    return _fail()


def _crm_records(pre: Any, post: Any) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    return _records(pre, "crm_data", "customer_id"), _records(post, "crm_data", "customer_id")


def _crm_assigned_status_interest(
    pre: Any,
    assigned_name: str,
    status: str,
    interest: str,
) -> list[dict[str, Any]]:
    return sorted(
        [
            record for record in _records(pre, "crm_data", "customer_id").values()
            if assigned_name in _text(_field(record, "assigned_to_email"))
            and _eq(_field(record, "status"), status)
            and _eq(_field(record, "product_interest"), interest)
        ],
        key=lambda record: str(_field(record, "customer_id")),
    )


def _verify_crm(task_id: str, pre: Any, post: Any, mutations: list[tuple[str, dict[str, Any]]]) -> str:
    pre_customers, post_customers = _crm_records(pre, post)

    if task_id in {"customer_relationship_manager/004", "customer_relationship_manager/008", "customer_relationship_manager/009"}:
        name = {
            "customer_relationship_manager/004": "quinn harris",
            "customer_relationship_manager/008": "jordan jones",
            "customer_relationship_manager/009": "jamie davis",
        }[task_id]
        matches = [record for record in pre_customers.values() if _eq(_field(record, "customer_name"), name)]
        if len(matches) != 1:
            return _fail()
        customer_id = str(_field(matches[0], "customer_id"))
        new_status = "Won" if task_id.endswith("004") or task_id.endswith("008") else "Lead"
        expected = [("customer_relationship_manager.update_customer", {"customer_id": customer_id, "field": "status", "new_value": new_status})]
        if not _same_mutations(mutations, expected):
            return _fail()
        return _pass() if _eq(_field(post_customers.get(customer_id), "status"), new_status) else _fail()

    if task_id == "customer_relationship_manager/019":
        matches = [record for record in pre_customers.values() if _eq(_field(record, "customer_name"), "Jaden White")]
        if len(matches) != 1:
            return _fail()
        customer_id = str(_field(matches[0], "customer_id"))
        expected = [("customer_relationship_manager.delete_customer", {"customer_id": customer_id})]
        if not _same_mutations(mutations, expected):
            return _fail()
        return _pass() if customer_id not in post_customers else _fail()

    if task_id == "customer_relationship_manager/039":
        matches = [record for record in pre_customers.values() if _eq(_field(record, "customer_name"), "Jamie Martin")]
        if len(matches) != 1:
            return _fail()
        customer_id = str(_field(matches[0], "customer_id"))
        expected = [("customer_relationship_manager.update_customer", {"customer_id": customer_id, "field": "assigned_to_email", "new_value": "sofia.santos@atlas.com"})]
        if not _same_mutations(mutations, expected):
            return _fail()
        return _pass() if _eq(_field(post_customers.get(customer_id), "assigned_to_email"), "sofia.santos@atlas.com") else _fail()

    if task_id == "customer_relationship_manager/042":
        targets = _crm_assigned_status_interest(pre, "nadia", "Lead", "Training")
    elif task_id == "customer_relationship_manager/047":
        targets = _crm_assigned_status_interest(pre, "lena", "Lead", "Services")
    elif task_id == "customer_relationship_manager/052":
        targets = [
            record for record in _records(pre, "crm_data", "customer_id").values()
            if "nadia" in _text(_field(record, "assigned_to_email"))
            and _eq(_field(record, "product_interest"), "Consulting")
            and _text(_field(record, "status")) in {"qualified", "proposal"}
        ]
    elif task_id == "customer_relationship_manager/063":
        targets = [
            record for record in _records(pre, "crm_data", "customer_id").values()
            if "lena" in _text(_field(record, "assigned_to_email"))
            and _eq(_field(record, "status"), "Qualified")
            and _eq(_field(record, "product_interest"), "Hardware")
        ]
    elif task_id in {"customer_relationship_manager/071", "customer_relationship_manager/077", "customer_relationship_manager/078"}:
        weeks = 6 if task_id.endswith("071") or task_id.endswith("077") else 5
        product = "Software" if not task_id.endswith("078") else "Hardware"
        cutoff = (_dt.date.fromisoformat(_CURRENT_DATE) - _dt.timedelta(weeks=weeks)).isoformat()
        targets = [
            record for record in _records(pre, "crm_data", "customer_id").values()
            if _eq(_field(record, "status"), "Proposal")
            and _eq(_field(record, "product_interest"), product)
            and str(_field(record, "last_contact_date")) <= cutoff
        ]
    else:
        return _fail()

    targets.sort(key=lambda record: str(_field(record, "customer_id")))
    if not targets:
        return _pass() if not mutations and _all_records_equal(pre, post) else _fail()

    if task_id == "customer_relationship_manager/063":
        expected = [
            ("customer_relationship_manager.delete_customer", {"customer_id": str(_field(record, "customer_id"))})
            for record in targets
        ]
        if not _same_mutations(mutations, expected):
            return _fail()
        return _pass() if all(str(_field(record, "customer_id")) not in post_customers for record in targets) else _fail()

    if task_id in {"customer_relationship_manager/071", "customer_relationship_manager/077", "customer_relationship_manager/078"}:
        expected = [
            ("customer_relationship_manager.update_customer", {"customer_id": str(_field(record, "customer_id")), "field": "status", "new_value": "Lost"})
            for record in targets
        ]
        if not _same_mutations(mutations, expected):
            return _fail()
        return _pass() if all(_eq(_field(post_customers.get(str(_field(record, "customer_id"))), "status"), "Lost") for record in targets) else _fail()

    recipient = "lena.schmidt@atlas.com" if task_id == "customer_relationship_manager/042" else "sofia.santos@atlas.com" if task_id == "customer_relationship_manager/047" else "raj.patel@atlas.com"
    expected = [
        ("customer_relationship_manager.update_customer", {"customer_id": str(_field(record, "customer_id")), "field": "assigned_to_email", "new_value": recipient})
        for record in targets
    ]
    if not _same_mutations(mutations, expected):
        return _fail()
    return _pass() if all(_eq(_field(post_customers.get(str(_field(record, "customer_id"))), "assigned_to_email"), recipient) for record in targets) else _fail()


def _verify_email(task_id: str, pre: Any, post: Any, mutations: list[tuple[str, dict[str, Any]]]) -> str:
    emails = _records(pre, "emails", "email_id")
    post_emails = _records(post, "emails", "email_id")
    addresses = {
        "raj": "raj.patel@atlas.com",
        "carlos": "carlos.rodriguez@atlas.com",
        "yuki": "yuki.tanaka@atlas.com",
        "anaya": "anaya.patel@atlas.com",
        "dmitri": "dmitri.ivanov@atlas.com",
    }

    if task_id in {"email/014", "email/017"}:
        sender = "nia.johnson@atlas.com" if task_id == "email/014" else "nadia.moreau@atlas.com"
        cutoff = (_dt.date.fromisoformat(_CURRENT_DATE) - _dt.timedelta(days=4)).isoformat()
        targets = sorted(
            [
                record for record in emails.values()
                if _eq(_field(record, "sender/recipient"), sender)
                and str(_field(record, "sent_datetime"))[:10] >= cutoff
                and str(_field(record, "sent_datetime"))[:10] <= _CURRENT_DATE
            ],
            key=lambda record: str(_field(record, "email_id")),
        )
        if not targets:
            return _fail()
        expected = [("email.delete_email", {"email_id": str(_field(record, "email_id"))}) for record in targets]
        if not _same_mutations(mutations, expected):
            return _fail()
        return _pass() if all(str(_field(record, "email_id")) not in post_emails for record in targets) else _fail()

    if task_id == "email/028":
        body = "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam"
        values = {"recipient": addresses["dmitri"], "subject": "Update on Product Launch Analysis", "body": body}
        if not _same_mutations(mutations, [("email.send_email", values)]):
            return _fail()
        return _pass()

    if task_id == "email/037":
        source_id = _email_id_for(
            pre,
            lambda record: _eq(_field(record, "sender/recipient"), addresses["raj"])
            and "update on it systems update briefing" in _text(_field(record, "subject")),
            latest=True,
        )
        if source_id is None:
            return _fail()
        values = {"email_id": source_id, "body": "Thanks for the update - I will get back to you tomorrow."}
        return _pass() if _same_mutations(mutations, [("email.reply_email", values)]) else _fail()

    if task_id == "email/049":
        targets = sorted(
            [
                record for record in emails.values()
                if _eq(_field(record, "sender/recipient"), "nia.johnson@atlas.com")
                and "update on introductory call" in _text(_field(record, "subject"))
                and "2023-11-20" <= str(_field(record, "sent_datetime"))[:10] <= "2023-11-26"
            ],
            key=lambda record: str(_field(record, "email_id")),
        )
        if not targets:
            return _fail()
        expected = [("email.forward_email", {"email_id": str(_field(record, "email_id")), "recipient": addresses["carlos"]}) for record in targets]
        return _pass() if _same_mutations(mutations, expected) else _fail()

    if task_id in {"email/054", "email/056"}:
        phrase = "task update on add animation to form submission button" if task_id == "email/054" else "task update on design logo for blog"
        recipient = addresses["raj"] if task_id == "email/054" else addresses["yuki"]
        source_id = _email_id_for(pre, lambda record: phrase in _text(_field(record, "subject")), latest=True)
        if source_id is None:
            return _fail()
        expected = [("email.forward_email", {"email_id": source_id, "recipient": recipient})]
        return _pass() if _same_mutations(mutations, expected) else _fail()

    if task_id in {"email/068", "email/069"}:
        sender = "akira.sato@atlas.com" if task_id == "email/068" else "olga.petrova@atlas.com"
        recipient = addresses["anaya"] if task_id == "email/068" else addresses["raj"]
        source_id = _email_id_for(pre, lambda record: _eq(_field(record, "sender/recipient"), sender), latest=True)
        if source_id is None:
            return _fail()
        expected = [("email.forward_email", {"email_id": source_id, "recipient": recipient})]
        return _pass() if _same_mutations(mutations, expected) else _fail()

    if task_id == "email/072":
        source_id = _email_id_for(pre, lambda record: "update on it systems update briefing" in _text(_field(record, "subject")), latest=True)
        if source_id is None:
            return _fail()
        expected = [
            ("email.forward_email", {"email_id": source_id, "recipient": addresses["dmitri"]}),
            ("email.forward_email", {"email_id": source_id, "recipient": addresses["yuki"]}),
        ]
        return _pass() if _same_mutations(mutations, expected) else _fail()

    if task_id in {"email/082", "email/086"}:
        sender = "chenwei.zhang@atlas.com" if task_id == "email/082" else "amir.ali@atlas.com"
        source_id = _email_id_for(pre, lambda record: _eq(_field(record, "sender/recipient"), sender), latest=True)
        if source_id is None:
            return _fail()
        expected = [("email.reply_email", {"email_id": source_id, "body": "Got it, thank you!"})]
        return _pass() if _same_mutations(mutations, expected) else _fail()

    return _fail()


def _pm_records(pre: Any, post: Any) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    return _records(pre, "project_tasks", "task_id"), _records(post, "project_tasks", "task_id")


def _assigned_tasks(pre: Any, name: str, statuses: set[str] | None = None) -> list[dict[str, Any]]:
    tasks = [
        task for task in _records(pre, "project_tasks", "task_id").values()
        if name in _text(_field(task, "assigned_to_email"))
    ]
    if statuses is not None:
        tasks = [task for task in tasks if _text(_field(task, "list_name")) in statuses]
    return sorted(tasks, key=lambda task: (str(_field(task, "due_date")), str(_field(task, "task_id"))))


def _verify_project_management(task_id: str, pre: Any, post: Any, mutations: list[tuple[str, dict[str, Any]]]) -> str:
    pre_tasks, post_tasks = _pm_records(pre, post)

    if task_id == "project_management/012":
        values = {
            "task_name": "Create wireframe for dashboard",
            "assigned_to_email": "jinsoo.kim@atlas.com",
            "list_name": "Backlog",
            "due_date": "2023-12-04",
            "board": "Front end",
        }
    elif task_id == "project_management/019":
        values = {
            "task_name": "Fix bug in user authentication module",
            "assigned_to_email": "yuki.tanaka@atlas.com",
            "list_name": "Backlog",
            "due_date": "2023-12-06",
            "board": "Front end",
        }
    elif task_id in {"project_management/012", "project_management/019"}:
        return _fail()
    else:
        values = None

    if values is not None:
        if not _same_mutations(mutations, [("project_management.create_task", values)]):
            return _fail()
        return _pass() if _has_record(post_tasks, values) else _fail()

    if task_id in {"project_management/033", "project_management/034", "project_management/035"}:
        person = "fatima" if task_id != "project_management/034" else "luis"
        targets = _assigned_tasks(pre, person, {"in review"})
        expected = [
            ("project_management.update_task", {"task_id": str(_field(task, "task_id")), "field": "list_name", "new_value": "Completed"})
            for task in targets
        ]
        if not targets or not _same_mutations(mutations, expected):
            return _fail()
        return _pass() if all(_eq(_field(post_tasks.get(str(_field(task, "task_id"))), "list_name"), "Completed") for task in targets) else _fail()

    if task_id in {"project_management/045", "project_management/048", "project_management/054", "project_management/058"}:
        person = {
            "project_management/045": "santiago",
            "project_management/048": "chenwei",
            "project_management/054": "jinsoo",
            "project_management/058": "santiago",
        }[task_id]
        targets = _assigned_tasks(pre, person, {"in progress"})
        if not targets:
            return _pass() if not mutations and _all_records_equal(pre, post) else _fail()
        if task_id in {"project_management/045", "project_management/048"}:
            recipient = "leila.azizi@atlas.com" if task_id == "project_management/045" else "yuki.tanaka@atlas.com"
            field, new_value = "assigned_to_email", recipient
        else:
            field, new_value = "list_name", "Backlog"
        expected = [
            ("project_management.update_task", {"task_id": str(_field(task, "task_id")), "field": field, "new_value": new_value})
            for task in targets
        ]
        if not _same_mutations(mutations, expected):
            return _fail()
        return _pass() if all(_eq(_field(post_tasks.get(str(_field(task, "task_id"))), field), new_value) for task in targets) else _fail()

    if task_id in {"project_management/072", "project_management/073", "project_management/078"}:
        source, recipient = {
            "project_management/072": ("nia", "olga.petrova@atlas.com"),
            "project_management/073": ("anaya", "nia.johnson@atlas.com"),
            "project_management/078": ("fatima", "kofi.mensah@atlas.com"),
        }[task_id]
        targets = [task for task in _assigned_tasks(pre, source) if _text(_field(task, "list_name")) != "completed"]
        if not targets:
            return _fail()
        target = targets[0]
        expected = [("project_management.update_task", {"task_id": str(_field(target, "task_id")), "field": "assigned_to_email", "new_value": recipient})]
        if not _same_mutations(mutations, expected):
            return _fail()
        return _pass() if _eq(_field(post_tasks.get(str(_field(target, "task_id"))), "assigned_to_email"), recipient) else _fail()

    return _fail()


def _verify_multi_domain(task_id: str, pre: Any, post: Any, trace: Any, mutations: list[tuple[str, dict[str, Any]]]) -> str:
    post_events = _records(post, "calendar_events", "event_id")
    post_tasks = _records(post, "project_tasks", "task_id")

    if task_id == "multi_domain/020":
        source_id = _email_id_for(
            pre,
            lambda record: str(_field(record, "sent_datetime"))[:10] == "2023-10-19"
            and "update on supply chain enhancement workshop" in _text(_field(record, "subject")),
        )
        if source_id is None:
            return _fail()
        sender = str(_field(_records(pre, "emails", "email_id").get(source_id), "sender/recipient"))
        values = {
            "event_name": "Update on Supply Chain Enhancement Workshop",
            "participant_email": sender,
            "event_start": "2023-12-11 12:00:00",
            "duration": 90,
        }
        if not _same_mutations(mutations, [("calendar.create_event", values)]):
            return _fail()
        return _pass() if _has_record(post_events, values) else _fail()

    if task_id == "multi_domain/044":
        cutoff = (_dt.date.fromisoformat(_CURRENT_DATE) - _dt.timedelta(days=2)).isoformat()
        heard_from_yuki = any(
            "yuki.tanaka" in _text(_field(record, "sender/recipient"))
            and cutoff <= str(_field(record, "sent_datetime"))[:10] <= _CURRENT_DATE
            for record in _records(pre, "emails", "email_id").values()
        )
        if heard_from_yuki:
            return _pass() if not mutations and _all_records_equal(pre, post) else _fail()
        values = {
            "event_name": "Catch up with yuki",
            "participant_email": "yuki.tanaka@atlas.com",
            "event_start": "2023-12-01 15:30:00",
            "duration": 30,
        }
        if not _same_mutations(mutations, [("calendar.create_event", values)]):
            return _fail()
        return _pass() if _has_record(post_events, values) else _fail()

    if task_id in {"multi_domain/051", "multi_domain/056"}:
        person = "fatima" if task_id == "multi_domain/051" else "yuki"
        meetings = [
            _datetime(_field(event, "event_start")) for event in _records(pre, "calendar_events", "event_id").values()
            if person in _text(_field(event, "participant_email"))
        ]
        meeting_days = {
            meeting.date().isoformat() for meeting in meetings
            if meeting is not None and meeting.date().isoformat() <= _CURRENT_DATE
        }
        long_ago = not meeting_days or (
            _dt.date.fromisoformat(_CURRENT_DATE) - max(_dt.date.fromisoformat(day) for day in meeting_days)
        ).days > 10
        if not long_ago:
            return _pass() if not mutations and _all_records_equal(pre, post) else _fail()
        recipient = f"{person}.{'khan' if person == 'fatima' else 'tanaka'}@atlas.com"
        values = {
            "recipient": recipient,
            "subject": "Catch up soon?",
            "body": "We haven't caught up in a while - can you send some availability over next week?",
        }
        return _pass() if _same_mutations(mutations, [("email.send_email", values)]) else _fail()

    if task_id == "multi_domain/071":
        overdue = [
            task for task in _records(pre, "project_tasks", "task_id").values()
            if "kofi" in _text(_field(task, "assigned_to_email"))
            and str(_field(task, "due_date")) < _CURRENT_DATE
            and _text(_field(task, "list_name")) != "completed"
        ]
        if overdue:
            values = {
                "recipient": "kofi.mensah@atlas.com",
                "subject": "Overdue tasks",
                "body": "You have a few overdue tasks - can you update me on them?",
            }
            return _pass() if _same_mutations(mutations, [("email.send_email", values)]) else _fail()
        values = {
            "recipient": "kofi.mensah@atlas.com",
            "subject": "Good work this sprint",
            "body": "Nice work keeping on top of your tasks this sprint!",
        }
        return _pass() if _same_mutations(mutations, [("email.send_email", values)]) else _fail()

    if task_id in {"multi_domain/084", "multi_domain/089"}:
        person = "olga" if task_id == "multi_domain/084" else "carlos"
        overdue = [
            task for task in _records(pre, "project_tasks", "task_id").values()
            if person in _text(_field(task, "assigned_to_email"))
            and str(_field(task, "due_date")) < _CURRENT_DATE
            and _text(_field(task, "list_name")) != "completed"
        ]
        if not overdue:
            return _pass() if not mutations and _all_records_equal(pre, post) else _fail()
        email = "olga.petrova@atlas.com" if person == "olga" else "carlos.rodriguez@atlas.com"
        values = {
            "event_name": "Catch up on overdue tasks",
            "participant_email": email,
            "event_start": _earliest_free_tomorrow(pre, 30),
            "duration": 30,
        }
        if not _same_mutations(mutations, [("calendar.create_event", values)]):
            return _fail()
        return _pass() if _has_record(post_events, values) else _fail()

    if task_id == "multi_domain/096":
        condition = _analytics_condition(trace, "analytics.get_average_session_duration", "<", 41.0, "2023-10-17")
        if condition is None:
            return _fail()
        if not condition:
            return _pass() if not mutations and _all_records_equal(pre, post) else _fail()
        values = {
            "recipient": "jinsoo.kim@atlas.com",
            "subject": "Update on average session duration",
            "body": "I noticed average session duration was less than 41 - can you update me?",
        }
        return _pass() if _same_mutations(mutations, [("email.send_email", values)]) else _fail()

    if task_id == "multi_domain/109":
        condition = _analytics_condition(trace, "analytics.engaged_users_count", "<", 1.0, "2023-09-10")
        if condition is None:
            return _fail()
        if not condition:
            return _pass() if not mutations and _all_records_equal(pre, post) else _fail()
        values = {
            "event_name": "Discuss engaged users",
            "participant_email": "nadia.moreau@atlas.com",
            "event_start": _earliest_free_tomorrow(pre, 30),
            "duration": 30,
        }
        if not _same_mutations(mutations, [("calendar.create_event", values)]):
            return _fail()
        return _pass() if _has_record(post_events, values) else _fail()

    if task_id in {"multi_domain/120", "multi_domain/121"}:
        threshold = 19.0 if task_id == "multi_domain/120" else 41.0
        since = "2023-11-27" if task_id == "multi_domain/120" else "2023-10-03"
        condition = _analytics_condition(trace, "analytics.get_average_session_duration", ">", threshold, since)
        if condition is None:
            return _fail()
        if not condition:
            return _pass() if not mutations and _all_records_equal(pre, post) else _fail()
        completed_counts: Counter[str] = Counter()
        for task in _records(pre, "project_tasks", "task_id").values():
            if _eq(_field(task, "board"), "Front end") and _eq(_field(task, "list_name"), "Completed"):
                completed_counts[_text(_field(task, "assigned_to_email"))] += 1
        if not completed_counts:
            return _fail()
        assignee = completed_counts.most_common(1)[0][0]
        task_values = {
            "task_name": "Improve average session duration",
            "assigned_to_email": assignee,
            "list_name": "Backlog",
            "due_date": _NEXT_FRIDAY,
            "board": "Front end",
        }
        if not _same_mutations(mutations, [("project_management.create_task", task_values)]):
            return _fail()
        return _pass() if _has_record(post_tasks, task_values) else _fail()

    if task_id == "multi_domain/201":
        condition = _analytics_condition(trace, "analytics.total_visits_count", ">", 3.0, "2023-09-18")
        if condition is None:
            return _fail()
        if condition:
            task_values = {
                "task_name": "Improve total visits",
                "assigned_to_email": "kofi.mensah@atlas.com",
                "list_name": "Backlog",
                "due_date": _NEXT_FRIDAY,
                "board": "Front end",
            }
            meeting_values = {
                "event_name": "Discuss total visits",
                "participant_email": "kofi.mensah@atlas.com",
                "event_start": _earliest_free_tomorrow(pre, 30),
                "duration": 30,
            }
            expected = [
                ("project_management.create_task", task_values),
                ("calendar.create_event", meeting_values),
            ]
            if not _same_mutations(mutations, expected):
                return _fail()
            return _pass() if _has_record(post_tasks, task_values) and _has_record(post_events, meeting_values) else _fail()

        email_values = {
            "recipient": "kofi.mensah@atlas.com",
            "subject": "New leads for you",
            "body": "total visits looks good, so there are new leads for you",
        }
        leads = sorted(
            [
                record for record in _records(pre, "crm_data", "customer_id").values()
                if "sofia" in _text(_field(record, "assigned_to_email"))
                and _eq(_field(record, "status"), "Lead")
            ],
            key=lambda record: str(_field(record, "customer_id")),
        )
        if not leads:
            return _fail()
        expected = [("email.send_email", email_values)] + [
            ("customer_relationship_manager.update_customer", {"customer_id": str(_field(record, "customer_id")), "field": "assigned_to_email", "new_value": "kofi.mensah@atlas.com"})
            for record in leads
        ]
        return _pass() if _same_mutations(mutations, expected) else _fail()

    return _fail()


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return ``"PASS"`` or ``"FAIL"`` for one finished episode."""
    try:
        task_id = str(task_id)
        calls = _successful_calls(trace)
        if calls is None:
            return _fail()
        mutations = _mutations(calls)
        if task_id.startswith("calendar/"):
            return _verify_calendar(task_id, pre, post, mutations)
        if task_id.startswith("customer_relationship_manager/"):
            return _verify_crm(task_id, pre, post, mutations)
        if task_id.startswith("email/"):
            return _verify_email(task_id, pre, post, mutations)
        if task_id.startswith("project_management/"):
            return _verify_project_management(task_id, pre, post, mutations)
        if task_id.startswith("multi_domain/"):
            return _verify_multi_domain(task_id, pre, post, trace, mutations)
        return _fail()
    except Exception:
        return _fail()
