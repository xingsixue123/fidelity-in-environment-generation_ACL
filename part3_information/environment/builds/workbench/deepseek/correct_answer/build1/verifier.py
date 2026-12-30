"""End-state verifier for the workplace evaluation environment."""

from __future__ import annotations

import html
import re
from collections import Counter
from datetime import date, datetime, time, timedelta
from itertools import permutations

NOW = datetime(2023, 11, 30, 0, 0, 0)
TODAY = NOW.date()

DYNAMIC_DOMAINS = {
    "calendar_events": "event_id",
    "crm_data": "customer_id",
    "emails": "email_id",
    "project_tasks": "task_id",
}

CRM_STATUS_CANON = {
    "qualified": "qualified",
    "won": "won",
    "lost": "lost",
    "lead": "lead",
    "proposal": "proposal",
}
PRODUCT_CANON = {
    "software": "software",
    "hardware": "hardware",
    "services": "services",
    "consulting": "consulting",
    "training": "training",
}
LIST_CANON = {
    "backlog": "backlog",
    "in progress": "in progress",
    "inprogress": "in progress",
    "in review": "in review",
    "inreview": "in review",
    "completed": "completed",
}
BOARD_CANON = {
    "back end": "back end",
    "backend": "back end",
    "front end": "front end",
    "frontend": "front end",
    "design": "design",
}




def _text(value) -> str:
    if value is None:
        return ""
    text = html.unescape(str(value))
    text = text.replace("\\n", "\n").replace("\\t", "\t").replace("\\r", "\n")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    return text


def _words(value) -> str:
    text = _text(value).casefold()
    text = re.sub(r"[^0-9a-z]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _email_addr(value) -> str:
    text = str(value or "").strip()
    match = re.search(r"[^<>\s]+@[^<>\s]+", text)
    if match:
        return match.group(0).strip(".,;:").lower()
    return text.lower()


def _canon_choice(value, mapping: dict[str, str]) -> str:
    key = re.sub(r"[\s_\-]+", " ", str(value or "").strip().lower()).strip()
    if key in mapping:
        return mapping[key]
    compact = key.replace(" ", "")
    for source, canonical in mapping.items():
        if source.replace(" ", "") == compact:
            return canonical
    return key


def _canon_status(value) -> str:
    return _canon_choice(value, CRM_STATUS_CANON)


def _canon_product(value) -> str:
    return _canon_choice(value, PRODUCT_CANON)


def _canon_list(value) -> str:
    return _canon_choice(value, LIST_CANON)


def _canon_board(value) -> str:
    return _canon_choice(value, BOARD_CANON)


def _parse_dt(value) -> datetime | None:
    if isinstance(value, datetime):
        return value
    text = str(value or "").strip()
    for fmt in (
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d %H:%M",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%dT%H:%M",
    ):
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    try:
        return datetime.strptime(text, "%Y-%m-%d")
    except ValueError:
        return None


def _dt_cmp(value) -> str:
    parsed = _parse_dt(value)
    if parsed is not None:
        return parsed.strftime("%Y-%m-%d %H:%M:%S")
    return str(value or "").strip().lower()


def _parse_date(value) -> date | None:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value or "").strip()
    for fmt in (
        "%Y-%m-%d",
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d %H:%M",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%dT%H:%M",
    ):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


def _date_cmp(value) -> str:
    parsed = _parse_date(value)
    return parsed.isoformat() if parsed is not None else str(value or "").strip()


def _duration_num(value):
    try:
        number = float(str(value).strip())
        return round(number, 6)
    except (TypeError, ValueError):
        return str(value or "").strip().lower()




def _canon_event(record: dict) -> dict:
    return {
        "event_name": _words(record.get("event_name")),
        "participant_email": _email_addr(record.get("participant_email")),
        "event_start": _dt_cmp(record.get("event_start")),
        "duration": _duration_num(record.get("duration")),
    }


def _canon_crm(record: dict) -> dict:
    return {
        "assigned_to_email": _email_addr(record.get("assigned_to_email")),
        "customer_name": _words(record.get("customer_name")),
        "customer_email": _email_addr(record.get("customer_email")),
        "customer_phone": re.sub(r"\s+", " ", str(record.get("customer_phone") or "")).strip(),
        "last_contact_date": _date_cmp(record.get("last_contact_date")),
        "product_interest": _canon_product(record.get("product_interest")),
        "status": _canon_status(record.get("status")),
        "follow_up_by": _date_cmp(record.get("follow_up_by")),
        "notes": _words(record.get("notes")),
    }


def _canon_email(record: dict) -> dict:
    return {
        "inbox/outbox": _words(record.get("inbox/outbox")),
        "sender/recipient": _email_addr(
            record.get("sender/recipient") or record.get("recipient")
        ),
        "subject": _words(record.get("subject")),
        "sent_datetime": _dt_cmp(
            record.get("sent_datetime") or record.get("sent_date")
        ),
        "body": _words(record.get("body")),
    }


def _canon_task(record: dict) -> dict:
    return {
        "task_name": _words(record.get("task_name")),
        "assigned_to_email": _email_addr(record.get("assigned_to_email")),
        "list_name": _canon_list(record.get("list_name")),
        "due_date": _date_cmp(record.get("due_date")),
        "board": _canon_board(record.get("board")),
    }


CANON_FUNCTIONS = {
    "calendar_events": _canon_event,
    "crm_data": _canon_crm,
    "emails": _canon_email,
    "project_tasks": _canon_task,
}




def _domain_records(state: dict, domain: str, id_field: str) -> dict[str, dict]:
    if not isinstance(state, dict):
        return {}
    container = state.get(domain)
    if not isinstance(container, dict):
        return {}
    records: dict[str, dict] = {}
    seed = container.get("seed")
    if isinstance(seed, dict):
        for key, value in seed.items():
            if isinstance(value, dict):
                record_id = value.get(id_field)
                if record_id is None:
                    record_id = key
                records[str(record_id)] = value
    new = container.get("new")
    if isinstance(new, list):
        for value in new:
            if isinstance(value, dict):
                record_id = value.get(id_field)
                if record_id is not None:
                    records[str(record_id)] = value
    elif isinstance(new, dict):
        for key, value in new.items():
            if isinstance(value, dict):
                record_id = value.get(id_field) or key
                records[str(record_id)] = value
    return records


def _canon_maps(pre: dict, post: dict, domain: str):
    id_field = DYNAMIC_DOMAINS[domain]
    canon = CANON_FUNCTIONS[domain]
    pre_records = _domain_records(pre, domain, id_field)
    post_records = _domain_records(post, domain, id_field)
    pre_map = {rid: canon(record) for rid, record in pre_records.items()}
    post_map = {rid: canon(record) for rid, record in post_records.items()}
    return pre_records, post_records, pre_map, post_map


def _static_domains_equal(pre: dict, post: dict) -> bool:
    if not isinstance(pre, dict) or not isinstance(post, dict):
        return False
    keys = set(pre.keys()) | set(post.keys())
    for key in keys:
        if key in DYNAMIC_DOMAINS:
            continue
        if pre.get(key) != post.get(key):
            return False
    return True


def _check_no_change(pre_map: dict, post_map: dict) -> bool:
    return pre_map == post_map


def _check_delete(expected_ids: set[str]):
    def check(pre_map: dict, post_map: dict) -> bool:
        removed = set(pre_map) - set(post_map)
        added = set(post_map) - set(pre_map)
        changed = {
            rid for rid in set(pre_map) & set(post_map) if pre_map[rid] != post_map[rid]
        }
        return removed == set(expected_ids) and not added and not changed

    return check


def _check_update(updates: dict[str, dict]):
    """updates maps id -> canonical field/value pairs that must change."""

    def check(pre_map: dict, post_map: dict) -> bool:
        removed = set(pre_map) - set(post_map)
        added = set(post_map) - set(pre_map)
        if removed or added:
            return False
        changed = {
            rid for rid in set(pre_map) & set(post_map) if pre_map[rid] != post_map[rid]
        }
        if changed - set(updates):
            return False
        for rid, fields in updates.items():
            if rid not in pre_map or rid not in post_map:
                return False
            expected = dict(pre_map[rid])
            expected.update(fields)
            if post_map[rid] != expected:
                return False
        return True

    return check


def _check_create(predicates: list):
    def check(pre_map: dict, post_map: dict) -> bool:
        removed = set(pre_map) - set(post_map)
        if removed:
            return False
        changed = {
            rid for rid in set(pre_map) & set(post_map) if pre_map[rid] != post_map[rid]
        }
        if changed:
            return False
        added = sorted(set(post_map) - set(pre_map))
        if len(added) != len(predicates):
            return False
        for order in permutations(added):
            if all(
                predicate(post_map[rid]) for predicate, rid in zip(predicates, order)
            ):
                return True
        return False

    return check


def _check_delete_and_update(deletions: set[str], updates: dict[str, dict]):
    def check(pre_map: dict, post_map: dict) -> bool:
        removed = set(pre_map) - set(post_map)
        added = set(post_map) - set(pre_map)
        if removed != set(deletions) or added:
            return False
        changed = {
            rid for rid in set(pre_map) & set(post_map) if pre_map[rid] != post_map[rid]
        }
        if changed - set(updates):
            return False
        for rid, fields in updates.items():
            expected = dict(pre_map[rid])
            expected.update(fields)
            if post_map.get(rid) != expected:
                return False
        return True

    return check


def _verify_state(pre: dict, post: dict, checkers: dict) -> bool:
    if not isinstance(pre, dict) or not isinstance(post, dict):
        return False
    if not _static_domains_equal(pre, post):
        return False
    for domain in DYNAMIC_DOMAINS:
        _, _, pre_map, post_map = _canon_maps(pre, post, domain)
        checker = checkers.get(domain, _check_no_change)
        if not checker(pre_map, post_map):
            return False
    return True




def _pre_calendar(pre: dict) -> dict[str, dict]:
    return _domain_records(pre, "calendar_events", "event_id")


def _pre_crm(pre: dict) -> dict[str, dict]:
    return _domain_records(pre, "crm_data", "customer_id")


def _pre_emails(pre: dict) -> dict[str, dict]:
    return _domain_records(pre, "emails", "email_id")


def _pre_tasks(pre: dict) -> dict[str, dict]:
    return _domain_records(pre, "project_tasks", "task_id")


def _events_on_day(records: dict[str, dict], day_iso: str) -> list[dict]:
    matches = []
    for record in records.values():
        parsed = _parse_dt(record.get("event_start"))
        if parsed is not None and parsed.date().isoformat() == day_iso:
            matches.append(record)
    matches.sort(
        key=lambda record: (
            _parse_dt(record.get("event_start")) or datetime.min,
            str(record.get("event_id", "")),
        )
    )
    return matches


def _event_matches_name(record: dict, name: str) -> bool:
    return _words(record.get("event_name")) == _words(name)


def _next_named_event(records: dict[str, dict], name: str) -> dict | None:
    target = _words(name)
    candidates = []
    for record in records.values():
        if _words(record.get("event_name")) != target:
            continue
        start = _parse_dt(record.get("event_start"))
        if start is None or start < NOW:
            continue
        candidates.append((start, str(record.get("event_id", "")), record))
    candidates.sort(key=lambda item: (item[0], item[1]))
    return candidates[0][2] if candidates else None


def _met_within_days(records: dict[str, dict], address: str, days: int) -> bool:
    target = _email_addr(address)
    cutoff = NOW - timedelta(days=days)
    for record in records.values():
        if _email_addr(record.get("participant_email")) != target:
            continue
        start = _parse_dt(record.get("event_start"))
        if start is not None and cutoff <= start <= NOW:
            return True
    return False


def _first_free_slot(records: dict[str, dict], day_iso: str, duration_minutes: int = 30) -> datetime | None:
    work_start = datetime.fromisoformat(f"{day_iso} 09:00:00")
    work_end = datetime.fromisoformat(f"{day_iso} 18:00:00")
    intervals = []
    for record in records.values():
        start = _parse_dt(record.get("event_start"))
        if start is None:
            continue
        duration = _duration_num(record.get("duration"))
        if not isinstance(duration, (int, float)):
            duration = 0.0
        end = start + timedelta(minutes=float(duration))
        if end <= work_start or start >= work_end:
            continue
        intervals.append((max(start, work_start), min(end, work_end)))
    intervals.sort()
    pointer = work_start
    slot = timedelta(minutes=duration_minutes)
    for start, end in intervals:
        if pointer + slot <= start:
            return pointer
        if end > pointer:
            pointer = end
        if pointer + slot > work_end:
            return None
    if pointer + slot <= work_end:
        return pointer
    return None


def _find_crm_by_name(records: dict[str, dict], name: str) -> list[dict]:
    target = _words(name)
    return [
        record
        for record in records.values()
        if _words(record.get("customer_name")) == target
    ]


def _email_sender_matches(record: dict, address: str) -> bool:
    return _email_addr(record.get("sender/recipient")) == _email_addr(address)


def _email_date(record: dict) -> date | None:
    return _parse_date(record.get("sent_datetime"))


def _latest_email_from(records: dict[str, dict], address: str) -> dict | None:
    candidates = []
    for record in records.values():
        if not _email_sender_matches(record, address):
            continue
        sent = _parse_dt(record.get("sent_datetime"))
        candidates.append((sent or datetime.min, str(record.get("email_id", "")), record))
    if not candidates:
        return None
    candidates.sort(key=lambda item: (item[0], item[1]), reverse=True)
    return candidates[0][2]


def _latest_email_about(records: dict[str, dict], subject: str) -> dict | None:
    target = _words(subject)
    candidates = []
    for record in records.values():
        if target and target not in _words(record.get("subject")):
            continue
        sent = _parse_dt(record.get("sent_datetime"))
        candidates.append((sent or datetime.min, str(record.get("email_id", "")), record))
    if not candidates:
        return None
    candidates.sort(key=lambda item: (item[0], item[1]), reverse=True)
    return candidates[0][2]


def _tasks_assigned(records: dict[str, dict], address: str) -> list[dict]:
    target = _email_addr(address)
    return [
        record
        for record in records.values()
        if _email_addr(record.get("assigned_to_email")) == target
    ]


def _most_urgent_task(records: dict[str, dict], address: str) -> dict | None:
    candidates = []
    for record in _tasks_assigned(records, address):
        if _canon_list(record.get("list_name")) == "completed":
            continue
        due = _parse_date(record.get("due_date")) or date.max
        candidates.append((due, str(record.get("task_id", "")), record))
    if not candidates:
        return None
    candidates.sort(key=lambda item: (item[0], item[1]))
    return candidates[0][2]


def _has_overdue_tasks(records: dict[str, dict], address: str) -> bool:
    for record in _tasks_assigned(records, address):
        if _canon_list(record.get("list_name")) == "completed":
            continue
        due = _parse_date(record.get("due_date"))
        if due is not None and due < TODAY:
            return True
    return False




def _event_predicate(name: str, participant: str, start: datetime, duration: int):
    expected_name = _words(name)
    expected_participant = _email_addr(participant)
    expected_start = start.strftime("%Y-%m-%d %H:%M:%S")
    expected_duration = round(float(duration), 6)

    def predicate(record: dict) -> bool:
        return (
            record["event_name"] == expected_name
            and record["participant_email"] == expected_participant
            and record["event_start"] == expected_start
            and record["duration"] == expected_duration
        )

    return predicate


def _task_predicate(
    name: str,
    assignee: str,
    list_name: str,
    due_date: str,
    board: str,
):
    expected_name = _words(name)
    expected_assignee = _email_addr(assignee)
    expected_list = _canon_list(list_name)
    expected_due = _date_cmp(due_date)
    expected_board = _canon_board(board)

    def predicate(record: dict) -> bool:
        return (
            record["task_name"] == expected_name
            and record["assigned_to_email"] == expected_assignee
            and record["list_name"] == expected_list
            and record["due_date"] == expected_due
            and record["board"] == expected_board
        )

    return predicate


def _email_predicate(
    recipient: str,
    *,
    subject_equals: str | None = None,
    subject_contains: str | None = None,
    body_equals: str | None = None,
    body_contains: str | None = None,
):
    expected_recipient = _email_addr(recipient)
    expected_subject = _words(subject_equals) if subject_equals is not None else None
    contained_subject = _words(subject_contains) if subject_contains is not None else None
    expected_body = _words(body_equals) if body_equals is not None else None
    contained_body = _words(body_contains) if body_contains is not None else None

    def predicate(record: dict) -> bool:
        if record["inbox/outbox"] != "outbox":
            return False
        if record["sender/recipient"] != expected_recipient:
            return False
        if expected_subject is not None and record["subject"] != expected_subject:
            return False
        if contained_subject is not None and contained_subject not in record["subject"]:
            return False
        if expected_body is not None and record["body"] != expected_body:
            return False
        if contained_body is not None and contained_body not in record["body"]:
            return False
        return True

    return predicate




def _verify_task(task_id: str, pre: dict, post: dict) -> bool:
    if task_id == "calendar/001":
        events = _events_on_day(_pre_calendar(pre), "2023-12-13")
        if not events:
            return False
        return _verify_state(
            pre,
            post,
            {"calendar_events": _check_delete({str(events[0]["event_id"])})},
        )

    if task_id == "calendar/016":
        events = _events_on_day(_pre_calendar(pre), "2023-12-08")
        if not events:
            return False
        target = str(events[-1]["event_id"])
        return _verify_state(
            pre,
            post,
            {
                "calendar_events": _check_update(
                    {target: {"event_name": _words("feedback discussion")}}
                )
            },
        )

    if task_id == "calendar/021":
        events = [
            record
            for record in _events_on_day(_pre_calendar(pre), "2023-12-04")
            if _email_addr(record.get("participant_email")) == "yuki.tanaka@atlas.com"
        ]
        if not events:
            return False
        target = str(events[0]["event_id"])
        new_start = _dt_cmp("2023-12-04 16:00:00")
        return _verify_state(
            pre,
            post,
            {"calendar_events": _check_update({target: {"event_start": new_start}})},
        )

    if task_id in ("calendar/030", "calendar/038", "calendar/039"):
        name = {
            "calendar/030": "Year-End Performance Assessment",
            "calendar/038": "Quarterly Sales Review",
            "calendar/039": "team evaluation",
        }[task_id]
        event = _next_named_event(_pre_calendar(pre), name)
        if not event:
            return False
        return _verify_state(
            pre,
            post,
            {"calendar_events": _check_delete({str(event["event_id"])})},
        )

    if task_id == "calendar/060":
        cal = _pre_calendar(pre)
        met = _met_within_days(cal, "sofia.santos@atlas.com", 3)
        if not met:
            slot = _first_free_slot(cal, "2023-12-01", 30)
            if slot is None:
                return False
            pred = _event_predicate(
                "catch-up", "sofia.santos@atlas.com", slot, 30
            )
            return _verify_state(
                pre, post, {"calendar_events": _check_create([pred])}
            )
        return _verify_state(pre, post, {})

    if task_id in ("calendar/064", "calendar/069"):
        person, days = (
            ("amir.ali@atlas.com", 4)
            if task_id == "calendar/064"
            else ("carlos.rodriguez@atlas.com", 7)
        )
        cal = _pre_calendar(pre)
        met = _met_within_days(cal, person, days)
        if met:
            return _verify_state(pre, post, {})
        slot = _first_free_slot(cal, "2023-12-01", 30)
        if slot is None:
            return False
        return _verify_state(
            pre,
            post,
            {
                "calendar_events": _check_create(
                    [_event_predicate("catch-up", person, slot, 30)]
                )
            },
        )

    if task_id == "calendar/071":
        friday = (TODAY + timedelta(days=(4 - TODAY.weekday()) % 7)).isoformat()
        events = [
            record
            for record in _events_on_day(_pre_calendar(pre), friday)
            if (_parse_dt(record.get("event_start")) or datetime.max).time() < time(12, 0)
        ]
        return _verify_state(
            pre,
            post,
            {
                "calendar_events": _check_delete(
                    {str(record["event_id"]) for record in events}
                )
            },
        )

    if task_id == "calendar/078":
        tuesday_delta = (1 - TODAY.weekday()) % 7
        if tuesday_delta == 0:
            tuesday_delta = 7
        tuesday = (TODAY + timedelta(days=tuesday_delta)).isoformat()
        events = [
            record
            for record in _events_on_day(_pre_calendar(pre), tuesday)
            if (_parse_dt(record.get("event_start")) or datetime.min).time() > time(15, 0)
        ]
        return _verify_state(
            pre,
            post,
            {
                "calendar_events": _check_delete(
                    {str(record["event_id"]) for record in events}
                )
            },
        )

    if task_id == "calendar/093":
        to_delete = set()
        for record in _pre_calendar(pre).values():
            if _words(record.get("event_name")) != _words("Health & Wellness Expo"):
                continue
            start = _parse_dt(record.get("event_start"))
            if start is not None and start >= NOW:
                to_delete.add(str(record["event_id"]))
        return _verify_state(
            pre, post, {"calendar_events": _check_delete(to_delete)}
        )

    if task_id in (
        "customer_relationship_manager/004",
        "customer_relationship_manager/008",
        "customer_relationship_manager/009",
        "customer_relationship_manager/019",
        "customer_relationship_manager/039",
    ):
        crm = _pre_crm(pre)
        if task_id.endswith("/004"):
            matches = _find_crm_by_name(crm, "Quinn Harris")
            if len(matches) != 1:
                return False
            return _verify_state(
                pre,
                post,
                {
                    "crm_data": _check_update(
                        {str(matches[0]["customer_id"]): {"status": "won"}}
                    )
                },
            )
        if task_id.endswith("/008"):
            matches = _find_crm_by_name(crm, "Jordan Jones")
            if len(matches) != 1:
                return False
            return _verify_state(
                pre,
                post,
                {
                    "crm_data": _check_update(
                        {str(matches[0]["customer_id"]): {"status": "won"}}
                    )
                },
            )
        if task_id.endswith("/009"):
            matches = _find_crm_by_name(crm, "Jamie Davis")
            if len(matches) != 1:
                return False
            return _verify_state(
                pre,
                post,
                {
                    "crm_data": _check_update(
                        {str(matches[0]["customer_id"]): {"status": "lead"}}
                    )
                },
            )
        if task_id.endswith("/019"):
            matches = _find_crm_by_name(crm, "Jaden White")
            if len(matches) != 1:
                return False
            return _verify_state(
                pre,
                post,
                {
                    "crm_data": _check_delete(
                        {str(matches[0]["customer_id"])}
                    )
                },
            )
        if task_id.endswith("/039"):
            matches = _find_crm_by_name(crm, "Jamie Martin")
            if len(matches) != 1:
                return False
            return _verify_state(
                pre,
                post,
                {
                    "crm_data": _check_update(
                        {
                            str(matches[0]["customer_id"]): {
                                "assigned_to_email": _email_addr(
                                    "sofia.santos@atlas.com"
                                )
                            }
                        }
                    )
                },
            )

    if task_id in (
        "customer_relationship_manager/042",
        "customer_relationship_manager/047",
    ):
        crm = _pre_crm(pre)
        source = "nadia.moreau@atlas.com" if task_id.endswith("/042") else "lena.schmidt@atlas.com"
        interest = "training" if task_id.endswith("/042") else "services"
        updates = {}
        for record in crm.values():
            if (
                _email_addr(record.get("assigned_to_email")) == source
                and _canon_status(record.get("status")) == "lead"
                and _canon_product(record.get("product_interest")) == interest
            ):
                updates[str(record["customer_id"])] = {
                    "assigned_to_email": _email_addr("lena.schmidt@atlas.com")
                    if task_id.endswith("/042")
                    else _email_addr("sofia.santos@atlas.com")
                }
        return _verify_state(pre, post, {"crm_data": _check_update(updates)})

    if task_id == "customer_relationship_manager/052":
        crm = _pre_crm(pre)
        updates = {}
        for record in crm.values():
            if (
                _email_addr(record.get("assigned_to_email"))
                == "nadia.moreau@atlas.com"
                and _canon_product(record.get("product_interest")) == "consulting"
                and _canon_status(record.get("status")) in ("qualified", "proposal")
            ):
                updates[str(record["customer_id"])] = {
                    "assigned_to_email": _email_addr("raj.patel@atlas.com")
                }
        return _verify_state(pre, post, {"crm_data": _check_update(updates)})

    if task_id == "customer_relationship_manager/063":
        crm = _pre_crm(pre)
        deletions = {
            str(record["customer_id"])
            for record in crm.values()
            if _email_addr(record.get("assigned_to_email"))
            == "lena.schmidt@atlas.com"
            and _canon_status(record.get("status")) == "qualified"
            and _canon_product(record.get("product_interest")) == "hardware"
        }
        return _verify_state(
            pre, post, {"crm_data": _check_delete(deletions)}
        )

    if task_id in (
        "customer_relationship_manager/071",
        "customer_relationship_manager/077",
        "customer_relationship_manager/078",
    ):
        crm = _pre_crm(pre)
        weeks = 5 if task_id.endswith("/078") else 6
        interest = "hardware" if task_id.endswith("/078") else "software"
        cutoff = TODAY - timedelta(weeks=weeks)
        updates = {}
        for record in crm.values():
            if (
                _canon_status(record.get("status")) == "proposal"
                and _canon_product(record.get("product_interest")) == interest
            ):
                last_contact = _parse_date(record.get("last_contact_date"))
                if last_contact is not None and last_contact <= cutoff:
                    updates[str(record["customer_id"])] = {"status": "lost"}
        return _verify_state(pre, post, {"crm_data": _check_update(updates)})

    if task_id in ("email/014", "email/017"):
        emails = _pre_emails(pre)
        sender = (
            "nia.johnson@atlas.com"
            if task_id.endswith("/014")
            else "nadia.moreau@atlas.com"
        )
        cutoff = (NOW - timedelta(days=4)).date()
        deletions = set()
        for record in emails.values():
            if not _email_sender_matches(record, sender):
                continue
            sent_day = _email_date(record)
            if sent_day is not None and cutoff <= sent_day <= TODAY:
                deletions.add(str(record["email_id"]))
        return _verify_state(pre, post, {"emails": _check_delete(deletions)})

    if task_id == "email/028":
        body = (
            "Hey dmitri,\n\nI have some ideas for the process review that I'd like "
            "to run by you. When are you free?\n\nThanks,\n\nSam"
        )
        return _verify_state(
            pre,
            post,
            {
                "emails": _check_create(
                    [
                        _email_predicate(
                            "dmitri.ivanov@atlas.com",
                            subject_equals="Update on Product Launch Analysis",
                            body_equals=body,
                        )
                    ]
                )
            },
        )

    if task_id in ("email/037", "email/082", "email/086"):
        emails = _pre_emails(pre)
        if task_id == "email/037":
            raj = _latest_email_from(emails, "raj.patel@atlas.com")
            subject_matches = [
                record
                for record in emails.values()
                if _email_sender_matches(record, "raj.patel@atlas.com")
                and _words("Update on IT Systems Update Briefing")
                in _words(record.get("subject"))
            ]
            if subject_matches:
                subject_matches.sort(
                    key=lambda record: (
                        _parse_dt(record.get("sent_datetime")) or datetime.min,
                        str(record.get("email_id", "")),
                    ),
                    reverse=True,
                )
                raj = subject_matches[0]
            if not raj:
                return False
            original = raj
            recipient = _email_addr(raj.get("sender/recipient"))
            body = "Thanks for the update - I will get back to you tomorrow."
        elif task_id == "email/082":
            original = _latest_email_from(emails, "chenwei.zhang@atlas.com")
            if not original:
                return False
            recipient = "chenwei.zhang@atlas.com"
            body = "Got it, thank you!"
        else:
            original = _latest_email_from(emails, "amir.ali@atlas.com")
            if not original:
                return False
            recipient = "amir.ali@atlas.com"
            body = "Got it, thank you!"
        return _verify_state(
            pre,
            post,
            {
                "emails": _check_create(
                    [
                        _email_predicate(
                            recipient,
                            subject_contains=str(original.get("subject") or ""),
                            body_equals=body,
                        )
                    ]
                )
            },
        )

    if task_id == "email/049":
        emails = _pre_emails(pre)
        week_start = TODAY - timedelta(days=TODAY.weekday() + 7)
        week_end = week_start + timedelta(days=6)
        originals = []
        for record in emails.values():
            if not _email_sender_matches(record, "nia.johnson@atlas.com"):
                continue
            if _words("Update on introductory call") not in _words(
                record.get("subject")
            ):
                continue
            sent_day = _email_date(record)
            if sent_day is not None and week_start <= sent_day <= week_end:
                originals.append(record)
        predicates = [
            _email_predicate(
                "carlos.rodriguez@atlas.com",
                subject_contains=str(record.get("subject") or ""),
                body_contains=str(record.get("body") or ""),
            )
            for record in originals
        ]
        return _verify_state(
            pre, post, {"emails": _check_create(predicates)}
        )

    if task_id in ("email/054", "email/056", "email/068", "email/069", "email/072"):
        emails = _pre_emails(pre)
        if task_id == "email/054":
            original = _latest_email_about(
                emails, "Task Update on Add animation to form submission button"
            )
            recipients = ["raj.patel@atlas.com"]
        elif task_id == "email/056":
            original = _latest_email_about(
                emails, "Task Update on Design logo for blog"
            )
            recipients = ["yuki.tanaka@atlas.com"]
        elif task_id == "email/068":
            original = _latest_email_from(emails, "akira.sato@atlas.com")
            recipients = ["anaya.patel@atlas.com"]
        elif task_id == "email/069":
            original = _latest_email_from(emails, "olga.petrova@atlas.com")
            recipients = ["raj.patel@atlas.com"]
        else:
            original = _latest_email_about(
                emails, "Update on IT Systems Update Briefing"
            )
            recipients = ["dmitri.ivanov@atlas.com", "yuki.tanaka@atlas.com"]
        if not original:
            return False
        original_body = str(original.get("body") or "")
        original_subject = str(original.get("subject") or "")
        predicates = [
            _email_predicate(
                recipient,
                subject_contains=original_subject,
                body_contains=original_body,
            )
            for recipient in recipients
        ]
        return _verify_state(
            pre, post, {"emails": _check_create(predicates)}
        )

    if task_id in ("project_management/012", "project_management/019"):
        if task_id.endswith("/012"):
            pred = _task_predicate(
                "Create wireframe for dashboard",
                "jinsoo.kim@atlas.com",
                "Backlog",
                "2023-12-04",
                "Front end",
            )
        else:
            pred = _task_predicate(
                "Fix bug in user authentication module",
                "yuki.tanaka@atlas.com",
                "Backlog",
                "2023-12-06",
                "Front end",
            )
        return _verify_state(
            pre, post, {"project_tasks": _check_create([pred])}
        )

    if task_id in (
        "project_management/033",
        "project_management/034",
        "project_management/035",
    ):
        tasks = _pre_tasks(pre)
        email = (
            "luis.ortiz@atlas.com"
            if task_id.endswith("/034")
            else "fatima.khan@atlas.com"
        )
        updates = {}
        for record in _tasks_assigned(tasks, email):
            if _canon_list(record.get("list_name")) == "in review":
                updates[str(record["task_id"])] = {"list_name": "completed"}
        return _verify_state(
            pre, post, {"project_tasks": _check_update(updates)}
        )

    if task_id in (
        "project_management/045",
        "project_management/048",
        "project_management/054",
        "project_management/058",
    ):
        tasks = _pre_tasks(pre)
        if task_id.endswith("/045"):
            source, dest = "santiago.martinez@atlas.com", "leila.azizi@atlas.com"
        elif task_id.endswith("/048"):
            source, dest = "chenwei.zhang@atlas.com", "yuki.tanaka@atlas.com"
        else:
            source = (
                "jinsoo.kim@atlas.com"
                if task_id.endswith("/054")
                else "santiago.martinez@atlas.com"
            )
            dest = None
        updates = {}
        for record in _tasks_assigned(tasks, source):
            if _canon_list(record.get("list_name")) != "in progress":
                continue
            rid = str(record["task_id"])
            if dest is None:
                updates[rid] = {"list_name": "backlog"}
            else:
                updates[rid] = {"assigned_to_email": _email_addr(dest)}
        return _verify_state(
            pre, post, {"project_tasks": _check_update(updates)}
        )

    if task_id in (
        "project_management/072",
        "project_management/073",
        "project_management/078",
    ):
        tasks = _pre_tasks(pre)
        source, dest = {
            "project_management/072": (
                "nia.johnson@atlas.com",
                "olga.petrova@atlas.com",
            ),
            "project_management/073": (
                "anaya.patel@atlas.com",
                "nia.johnson@atlas.com",
            ),
            "project_management/078": (
                "fatima.khan@atlas.com",
                "kofi.mensah@atlas.com",
            ),
        }[task_id]
        urgent = _most_urgent_task(tasks, source)
        if not urgent:
            return False
        return _verify_state(
            pre,
            post,
            {
                "project_tasks": _check_update(
                    {
                        str(urgent["task_id"]): {
                            "assigned_to_email": _email_addr(dest)
                        }
                    }
                )
            },
        )

    if task_id == "multi_domain/020":
        emails = _pre_emails(pre)
        target_email = None
        for record in emails.values():
            sent_day = _email_date(record)
            if (
                sent_day == date(2023, 10, 19)
                and _words("Update on Supply Chain Enhancement Workshop")
                in _words(record.get("subject"))
            ):
                target_email = _email_addr(record.get("sender/recipient"))
                break
        if not target_email:
            return False
        return _verify_state(
            pre,
            post,
            {
                "calendar_events": _check_create(
                    [
                        _event_predicate(
                            "Update on Supply Chain Enhancement Workshop",
                            target_email,
                            datetime(2023, 12, 11, 12, 0, 0),
                            90,
                        )
                    ]
                )
            },
        )

    if task_id == "multi_domain/044":
        emails = _pre_emails(pre)
        cutoff = TODAY - timedelta(days=2)
        has_recent = any(
            _email_sender_matches(record, "yuki.tanaka@atlas.com")
            and (sent_day := _email_date(record)) is not None
            and cutoff <= sent_day <= TODAY
            for record in emails.values()
        )
        if has_recent:
            return _verify_state(pre, post, {})
        return _verify_state(
            pre,
            post,
            {
                "calendar_events": _check_create(
                    [
                        _event_predicate(
                            "Catch up with yuki",
                            "yuki.tanaka@atlas.com",
                            datetime(2023, 12, 1, 15, 30, 0),
                            30,
                        )
                    ]
                )
            },
        )

    if task_id in ("multi_domain/051", "multi_domain/056"):
        cal = _pre_calendar(pre)
        person = (
            "fatima.khan@atlas.com"
            if task_id.endswith("/051")
            else "yuki.tanaka@atlas.com"
        )
        last_meeting = None
        for record in cal.values():
            if _email_addr(record.get("participant_email")) != person:
                continue
            start = _parse_dt(record.get("event_start"))
            if start is None or start > NOW:
                continue
            if last_meeting is None or start > last_meeting:
                last_meeting = start
        should_email = last_meeting is None or (NOW - last_meeting) > timedelta(days=10)
        if not should_email:
            return _verify_state(pre, post, {})
        return _verify_state(
            pre,
            post,
            {
                "emails": _check_create(
                    [
                        _email_predicate(
                            person,
                            subject_equals="Catch up soon?",
                            body_equals=(
                                "We haven't caught up in a while - can you send some "
                                "availability over next week?"
                            ),
                        )
                    ]
                )
            },
        )

    if task_id == "multi_domain/071":
        tasks = _pre_tasks(pre)
        overdue = _has_overdue_tasks(tasks, "kofi.mensah@atlas.com")
        if overdue:
            pred = _email_predicate(
                "kofi.mensah@atlas.com",
                subject_equals="Overdue tasks",
                body_equals="You have a few overdue tasks - can you update me on them?",
            )
        else:
            pred = _email_predicate(
                "kofi.mensah@atlas.com",
                subject_equals="Good work this sprint",
                body_equals="Nice work keeping on top of your tasks this sprint!",
            )
        return _verify_state(
            pre, post, {"emails": _check_create([pred])}
        )

    if task_id in ("multi_domain/084", "multi_domain/089"):
        tasks = _pre_tasks(pre)
        overdue = _has_overdue_tasks(tasks, "olga.petrova@atlas.com" if task_id.endswith("/084") else "carlos.rodriguez@atlas.com")
        if not overdue:
            return _verify_state(pre, post, {})
        slot = _first_free_slot(_pre_calendar(pre), "2023-12-01", 30)
        if slot is None:
            return False
        return _verify_state(
            pre,
            post,
            {
                "calendar_events": _check_create(
                    [
                        _event_predicate(
                            "Catch up on overdue tasks",
                            "olga.petrova@atlas.com",
                            slot,
                            30,
                        )
                    ]
                )
            },
        )

    if task_id == "multi_domain/096":
        return _verify_state(
            pre,
            post,
            {
                "emails": _check_create(
                    [
                        _email_predicate(
                            "jinsoo.kim@atlas.com",
                            subject_equals="Update on average session duration",
                            body_equals=(
                                "I noticed average session duration was less than 41 - "
                                "can you update me?"
                            ),
                        )
                    ]
                )
            },
        )

    if task_id == "multi_domain/109":
        slot = _first_free_slot(_pre_calendar(pre), "2023-12-01", 30)
        if slot is None:
            return False
        return _verify_state(
            pre,
            post,
            {
                "calendar_events": _check_create(
                    [
                        _event_predicate(
                            "Discuss engaged users",
                            "nadia.moreau@atlas.com",
                            slot,
                            30,
                        )
                    ]
                )
            },
        )

    if task_id in ("multi_domain/120", "multi_domain/121"):
        tasks = _pre_tasks(pre)
        counts = Counter(
            _email_addr(record.get("assigned_to_email"))
            for record in tasks.values()
            if _canon_board(record.get("board")) == "front end"
            and _canon_list(record.get("list_name")) == "completed"
        )
        if not counts:
            return False
        top_count = max(counts.values())
        top_people = sorted(person for person, count in counts.items() if count == top_count)
        assignee = top_people[0]
        pred = _task_predicate(
            "Improve average session duration",
            assignee,
            "Backlog",
            "2023-12-08",
            "Front end",
        )
        return _verify_state(
            pre, post, {"project_tasks": _check_create([pred])}
        )

    if task_id == "multi_domain/201":
        slot = _first_free_slot(_pre_calendar(pre), "2023-12-01", 30)
        if slot is None:
            return False
        task_pred = _task_predicate(
            "Improve total visits",
            "kofi.mensah@atlas.com",
            "Backlog",
            "2023-12-08",
            "Front end",
        )
        event_pred = _event_predicate(
            "Discuss total visits",
            "kofi.mensah@atlas.com",
            slot,
            30,
        )
        return _verify_state(
            pre,
            post,
            {
                "project_tasks": _check_create([task_pred]),
                "calendar_events": _check_create([event_pred]),
            },
        )

    return False


def verify(task_id, pre, post, trace=None, answer=None) -> str:
    """Return PASS iff the post-state fulfills the task's requested outcome."""

    try:
        if not isinstance(task_id, str) or not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        return "PASS" if _verify_task(task_id, pre, post) else "FAIL"
    except Exception:
        return "FAIL"
