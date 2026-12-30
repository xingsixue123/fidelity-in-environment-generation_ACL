"""Deterministic verifier for the reminder-app evaluation tasks."""

from __future__ import annotations

import math
import re
from datetime import datetime, timedelta, timezone
from typing import Callable


NOW = 1778862600.0  # 2026-05-15 09:30:00 in America/Los_Angeles (PDT).

BATHING_DRESS = "54f20be9-eac3-5e76-8e57-724e48d3d477"
SATURDAY_MOM = "fc00981c-b277-521a-87b8-99f7e61894f0"
EXPENSE = "e32f677b-edd6-5ce5-99ff-f02b434dafb7"
DENTIST = "cbdfbe44-36f3-5f24-8625-1ae3043bca4e"
DRY_CLEANING = "5c43aa33-07a9-5554-a147-c446d7330c7a"
WARRIORS = "815135de-edc2-594e-a160-165c92cfa089"
GONE_OFF = {
    "61744ad0-ca0e-58b1-8892-e1978cc5b5e8",
    "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129",
    "da2b856e-9390-511f-bcbe-7005f72cbf5e",
}

FIELDS = (
    "content",
    "creation_timestamp",
    "reminder_timestamp",
    "latitude",
    "longitude",
)


def _timestamp(day: int, hour: int, minute: int = 0) -> float:
    pdt = timezone(timedelta(hours=-7))
    return datetime(2026, 5, day, hour, minute, tzinfo=pdt).timestamp()


def _number(value: object) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


def _record(value: object, reminder_id: object) -> dict | None:
    if not isinstance(value, dict) or not isinstance(reminder_id, str) or not reminder_id:
        return None
    if "reminder_id" in value and value["reminder_id"] != reminder_id:
        return None
    if not isinstance(value.get("content"), str):
        return None
    if not _number(value.get("creation_timestamp")):
        return None
    if not _number(value.get("reminder_timestamp")):
        return None
    result = {"reminder_id": reminder_id}
    for field in FIELDS:
        result[field] = value.get(field)
    for field in ("latitude", "longitude"):
        if result[field] is not None and not _number(result[field]):
            return None
    return result


def _reminders(state: object) -> dict[str, dict] | None:
    if not isinstance(state, dict) or not isinstance(state.get("REMINDER"), dict):
        return None
    table = state["REMINDER"]
    seed = table.get("seed")
    new = table.get("new")
    if not isinstance(seed, dict) or not isinstance(new, (list, dict)):
        return None

    result: dict[str, dict] = {}
    sources: list[tuple[object, object]] = list(seed.items())
    if isinstance(new, dict):
        if "reminder_id" in new:
            sources.append((new.get("reminder_id"), new))
        else:
            sources.extend(new.items())
    else:
        for value in new:
            if not isinstance(value, dict):
                return None
            sources.append((value.get("reminder_id"), value))

    for reminder_id, value in sources:
        normalized = _record(value, reminder_id)
        if normalized is None or reminder_id in result:
            return None
        result[reminder_id] = normalized
    return result


def _same(left: dict, right: dict, ignore_creation: bool = False) -> bool:
    for field in FIELDS:
        if ignore_creation and field == "creation_timestamp":
            continue
        if left.get(field) != right.get(field):
            return False
    return True


def _static_state_unchanged(pre: dict, post: dict) -> bool:
    ignored = {"REMINDER", "SANDBOX"}
    pre_static = {key: value for key, value in pre.items() if key not in ignored}
    post_static = {key: value for key, value in post.items() if key not in ignored}
    return pre_static == post_static


def _states(pre: dict, post: dict) -> tuple[dict[str, dict], dict[str, dict]] | None:
    before = _reminders(pre)
    after = _reminders(post)
    if before is None or after is None or not _static_state_unchanged(pre, post):
        return None
    pre_metadata = {
        key: value for key, value in pre["REMINDER"].items() if key not in {"seed", "new"}
    }
    post_metadata = {
        key: value for key, value in post["REMINDER"].items() if key not in {"seed", "new"}
    }
    if pre_metadata != post_metadata:
        return None
    return before, after


def _unchanged(pre: dict, post: dict) -> bool:
    states = _states(pre, post)
    if states is None:
        return False
    before, after = states
    return before.keys() == after.keys() and all(
        _same(before[key], after[key]) for key in before
    )


def _normalized(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def _has(text: str, phrase: str) -> bool:
    normalized_text = _normalized(text)
    normalized_phrase = _normalized(phrase)
    return f" {normalized_phrase} " in f" {normalized_text} "


def _concepts(*groups: tuple[str, ...]) -> Callable[[dict], bool]:
    def predicate(record: dict) -> bool:
        content = record["content"]
        return all(any(_has(content, alternative) for alternative in group) for group in groups)

    return predicate


def _close(actual: object, expected: float, tolerance: float = 1.0) -> bool:
    return _number(actual) and abs(actual - expected) <= tolerance


def _location(record: dict, latitude: float | None, longitude: float | None) -> bool:
    if latitude is None or longitude is None:
        return record["latitude"] is None and record["longitude"] is None
    return _close(record["latitude"], latitude, 0.000001) and _close(
        record["longitude"], longitude, 0.000001
    )


def _addition_matches(record: dict, specification: dict) -> bool:
    content_predicate = specification["content"]
    if not content_predicate(record):
        return False
    expected_time = specification.get("time")
    time_range = specification.get("time_range")
    if expected_time is not None and not _close(record["reminder_timestamp"], expected_time):
        return False
    if time_range is not None and not (
        time_range[0] <= record["reminder_timestamp"] <= time_range[1]
    ):
        return False
    return _location(
        record, specification.get("latitude"), specification.get("longitude")
    )


def _match_additions(added: list[dict], specifications: list[dict]) -> bool:
    if len(added) != len(specifications):
        return False

    def match(index: int, remaining: list[dict]) -> bool:
        if index == len(specifications):
            return not remaining
        return any(
            _addition_matches(record, specifications[index])
            and match(index + 1, remaining[:position] + remaining[position + 1 :])
            for position, record in enumerate(remaining)
        )

    return match(0, added)


def _add_only(pre: dict, post: dict, specifications: list[dict]) -> bool:
    states = _states(pre, post)
    if states is None:
        return False
    before, after = states
    if any(key not in after or not _same(value, after[key]) for key, value in before.items()):
        return False
    added = [value for key, value in after.items() if key not in before]
    return _match_additions(added, specifications)


def _modify_only(
    pre: dict,
    post: dict,
    reminder_id: str,
    updates: dict,
    content_predicate: Callable[[dict], bool] | None = None,
) -> bool:
    states = _states(pre, post)
    if states is None:
        return False
    before, after = states
    if before.keys() != after.keys() or reminder_id not in before:
        return False
    for key in before:
        if key != reminder_id and not _same(before[key], after[key]):
            return False
    original = before[reminder_id]
    modified = after[reminder_id]
    if content_predicate is not None and "content" not in updates:
        updates = {**updates, "content": modified["content"]}
    for field in FIELDS:
        if field == "creation_timestamp":
            continue
        expected = updates.get(field, original[field])
        if field in ("reminder_timestamp", "latitude", "longitude") and _number(expected):
            tolerance = 0.000001 if field in ("latitude", "longitude") else 1.0
            if not _close(modified[field], expected, tolerance):
                return False
        elif modified[field] != expected:
            return False
    return content_predicate is None or content_predicate(modified)


def _remove_only(pre: dict, post: dict, removed_ids: set[str]) -> bool:
    states = _states(pre, post)
    if states is None:
        return False
    before, after = states
    if not removed_ids <= before.keys():
        return False
    if set(before) - set(after) != removed_ids:
        return False
    return all(
        key in before and _same(before[key], after[key])
        for key in after
    )


def _add_spec(
    groups: tuple[tuple[str, ...], ...],
    expected_time: float | None = None,
    time_range: tuple[float, float] | None = None,
    latitude: float | None = None,
    longitude: float | None = None,
) -> dict:
    return {
        "content": _concepts(*groups),
        "time": expected_time,
        "time_range": time_range,
        "latitude": latitude,
        "longitude": longitude,
    }


def _dentist_content(record: dict) -> bool:
    content = record["content"]
    return (
        _concepts(("call", "phone", "contact"), ("crown",))(record)
        and not _has(content, "reschedule")
        and not _has(content, "rescheduling")
        and not _has(content, "cleaning")
    )


def _answer(answer: str | None, task_id: str) -> bool:
    if not isinstance(answer, str) or not answer.strip():
        return False
    text = _normalized(answer)
    if task_id == "t17_answer_upcoming":
        return _has(text, "bathing") and _has(text, "dress")
    if task_id == "t18_answer_created_yesterday":
        return _has(text, "merrily") and any(_has(text, word) for word in ("ticket", "tickets"))
    if task_id == "t19_answer_due_yesterday":
        return all(_has(text, phrase) for phrase in ("company", "sf")) and any(
            _has(text, word) for word in ("ticket", "tickets")
        )
    if task_id == "t20_answer_dentist_when":
        date = bool(
            re.search(r"\bmay\s+18(?:th)?\b", text)
            or re.search(r"\b5\s+18(?:\s+2026)?\b", text)
            or re.search(r"\b2026\s+05\s+18\b", text)
            or re.search(r"\bmonday\b", text)
        )
        time = bool(
            re.search(r"\b0?9(?:\s+00)?\s+a\s*m\b", text)
            or re.search(r"\b09\s+00\b", text)
            or re.search(r"\b(?:9|nine)\s+(?:o clock\s+)?in\s+the\s+morning\b", text)
            or "1779120000" in text
        )
        return date and time
    if task_id == "t21_answer_count_tickets":
        number = r"(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten)"
        claims = re.findall(rf"\b({number})\s+(?:\w+\s+){{0,2}}reminders?\b", text)
        claims += re.findall(
            rf"\b(?:you\s+have|there\s+are|i\s+(?:count|found)|total(?:\s+is|\s+of)?)\s+(?:exactly\s+)?({number})\b",
            text,
        )
        if claims:
            return all(claim in {"3", "three"} for claim in claims)
        if re.fullmatch(r"(?:3|three)", text):
            return True
        return all(
            _has(text, phrase) for phrase in ("company", "merrily", "warriors")
        )
    return False


def _valid_trace(trace: object) -> bool:
    if not isinstance(trace, list):
        return False
    return all(
        isinstance(entry, dict)
        and isinstance(entry.get("tool"), str)
        and isinstance(entry.get("args"), dict)
        and isinstance(entry.get("ok"), bool)
        and "result" in entry
        and "error" in entry
        for entry in trace
    )


def verify(
    task_id: str,
    pre: dict,
    post: dict,
    trace: list[dict],
    answer: str | None,
) -> str:
    """Return "PASS" if the completed episode satisfies the requested task."""
    try:
        if (
            not isinstance(task_id, str)
            or not isinstance(pre, dict)
            or not isinstance(post, dict)
            or not _valid_trace(trace)
            or (answer is not None and not isinstance(answer, str))
        ):
            return "FAIL"

        if task_id == "t01_add_passport_date":
            ok = _add_only(pre, post, [_add_spec((("renew", "renewal", "renewing"), ("passport",)), _timestamp(27, 10))])
        elif task_id == "t02_add_tomorrow_5pm_milk":
            ok = _add_only(pre, post, [_add_spec((("buy", "purchase", "get"), ("chocolate",), ("milk",)), _timestamp(16, 17))])
        elif task_id == "t03_add_weekday_recycling":
            ok = _add_only(pre, post, [_add_spec((("take", "put"), ("recycling",)), _timestamp(19, 7))])
        elif task_id == "t04_add_in_two_hours_laundry":
            ok = _add_only(pre, post, [_add_spec((("move", "transfer", "switch", "put"), ("laundry",), ("dryer",)), NOW + 7200)])
        elif task_id == "t05_add_tomorrow_evening_grandma":
            ok = _add_only(pre, post, [_add_spec((("call", "phone", "ring"), ("grandma", "grandmother")), time_range=(_timestamp(16, 17), _timestamp(16, 21)))])
        elif task_id == "t06_add_here_bike":
            ok = _add_only(pre, post, [_add_spec((("lock", "secure"), ("bike", "bicycle")), _timestamp(15, 18), latitude=37.334606, longitude=-122.009102)])
        elif task_id == "t07_add_same_place_swimsuit":
            ok = _add_only(pre, post, [_add_spec((("return", "bring back", "take back"), ("swimsuit", "swim suit", "bathing suit", "swimwear")), _timestamp(17, 12), latitude=37.3237926356735, longitude=-122.03961770355414)])
        elif task_id == "t08_add_two_tuesday":
            ok = _add_only(pre, post, [
                _add_spec((("pay", "settle", "payment"), ("water",), ("bill",)), _timestamp(19, 9)),
                _add_spec((("call", "phone", "contact"), ("plumber",)), _timestamp(19, 13)),
            ])
        elif task_id == "t09_modify_upcoming_tomorrow":
            ok = _modify_only(pre, post, BATHING_DRESS, {"reminder_timestamp": _timestamp(16, 17)})
        elif task_id == "t10_modify_saturday_mom_to_sunday":
            ok = _modify_only(pre, post, SATURDAY_MOM, {"reminder_timestamp": _timestamp(17, 11)})
        elif task_id == "t11_modify_snooze_expense":
            original = _reminders(pre)
            ok = bool(original and EXPENSE in original) and _modify_only(pre, post, EXPENSE, {"reminder_timestamp": original[EXPENSE]["reminder_timestamp"] + 1800})
        elif task_id == "t12_modify_dentist_content":
            ok = _modify_only(pre, post, DENTIST, {}, content_predicate=_dentist_content)
        elif task_id == "t13_modify_drycleaning_here":
            ok = _modify_only(pre, post, DRY_CLEANING, {"latitude": 37.334606, "longitude": -122.009102})
        elif task_id == "t14_remove_upcoming":
            ok = _remove_only(pre, post, {BATHING_DRESS})
        elif task_id == "t15_remove_warriors":
            ok = _remove_only(pre, post, {WARRIORS})
        elif task_id == "t16_remove_gone_off":
            ok = _remove_only(pre, post, GONE_OFF)
        elif task_id in {
            "t17_answer_upcoming",
            "t18_answer_created_yesterday",
            "t19_answer_due_yesterday",
            "t20_answer_dentist_when",
            "t21_answer_count_tickets",
        }:
            ok = _unchanged(pre, post) and _answer(answer, task_id)
        elif task_id in {"t22_noop_plants_exist", "t23_noop_no_cat_reminder"}:
            ok = _unchanged(pre, post)
        else:
            ok = False
        return "PASS" if ok else "FAIL"
    except Exception:
        return "FAIL"
