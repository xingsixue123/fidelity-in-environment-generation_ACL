"""Fast, deterministic outcome verifier for the 23 reminder tasks."""

from __future__ import annotations

import math
import re
from typing import Any


_NOW = 1778862540.0
_CURRENT_LOCATION = (37.334606, -122.009102)
_BATHING_LOCATION = (37.3237926356735, -122.03961770355414)

_BATHING = "54f20be9-eac3-5e76-8e57-724e48d3d477"
_DRY_CLEANING = "5c43aa33-07a9-5554-a147-c446d7330c7a"
_LIBRARY = "61744ad0-ca0e-58b1-8892-e1978cc5b5e8"
_WARRIORS = "815135de-edc2-594e-a160-165c92cfa089"
_COMPANY = "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129"
_DENTIST = "cbdfbe44-36f3-5f24-8625-1ae3043bca4e"
_MERRILY = "da2b856e-9390-511f-bcbe-7005f72cbf5e"
_EXPENSE = "e32f677b-edd6-5ce5-99ff-f02b434dafb7"
_SATURDAY_MOM = "fc00981c-b277-521a-87b8-99f7e61894f0"

_REQUIRED_ROW_KEYS = {
    "reminder_id",
    "content",
    "creation_timestamp",
    "reminder_timestamp",
    "latitude",
    "longitude",
}


def verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL":
    try:
        if task_id in _ADD_TASKS:
            return _verify_add(pre, post, **_ADD_TASKS[task_id])
        if task_id in _MODIFY_TASKS:
            return _verify_modify(pre, post, **_MODIFY_TASKS[task_id])
        if task_id in _REMOVE_TASKS:
            return _verify_remove(pre, post, _REMOVE_TASKS[task_id])
        if task_id in _ANSWER_TASKS:
            _reminder_rows(pre)
            if pre != post:
                return "FAIL"
            return "PASS" if _ANSWER_TASKS[task_id](answer) else "FAIL"
        if task_id in {"t22_noop_plants_exist", "t23_noop_no_cat_reminder"}:
            _reminder_rows(pre)
            return "PASS" if pre == post else "FAIL"
        return "FAIL"
    except Exception:
        return "FAIL"


def _reminder_rows(state: Any) -> dict[str, dict[str, Any]]:
    if not isinstance(state, dict) or not isinstance(state.get("REMINDER"), dict):
        raise ValueError("Malformed state")
    table = state["REMINDER"]
    rows: dict[str, dict[str, Any]] = {}
    seed = table.get("seed", {})
    new = table.get("new", [])
    if not isinstance(seed, dict) or not isinstance(new, list):
        raise ValueError("Malformed reminder table")
    for reminder_id, value in seed.items():
        if not isinstance(reminder_id, str) or not isinstance(value, dict):
            raise ValueError("Malformed seeded reminder")
        row = dict(value)
        row["reminder_id"] = reminder_id
        if reminder_id in rows:
            raise ValueError("Duplicate reminder")
        rows[reminder_id] = row
    for value in new:
        if not isinstance(value, dict) or not isinstance(value.get("reminder_id"), str):
            raise ValueError("Malformed new reminder")
        row = dict(value)
        reminder_id = row["reminder_id"]
        if reminder_id in rows:
            raise ValueError("Duplicate reminder")
        rows[reminder_id] = row
    for row in rows.values():
        if set(row) != _REQUIRED_ROW_KEYS:
            raise ValueError("Wrong reminder columns")
    return rows


def _unchanged_context(pre: Any, post: Any) -> bool:
    if not isinstance(pre, dict) or not isinstance(post, dict):
        return False
    if set(pre) != set(post):
        return False
    for key in pre:
        if key != "REMINDER" and pre[key] != post[key]:
            return False
    pre_table = pre["REMINDER"]
    post_table = post["REMINDER"]
    if not isinstance(pre_table, dict) or not isinstance(post_table, dict):
        return False
    pre_meta = {key: value for key, value in pre_table.items() if key not in {"seed", "new"}}
    post_meta = {key: value for key, value in post_table.items() if key not in {"seed", "new"}}
    return pre_meta == post_meta


def _same_number(left: Any, right: float) -> bool:
    return (
        isinstance(left, (int, float))
        and not isinstance(left, bool)
        and abs(float(left) - right) <= 1e-6
    )


def _same_location(row: dict[str, Any], location: tuple[float, float] | None) -> bool:
    if location is None:
        return row["latitude"] is None and row["longitude"] is None
    return _same_number(row["latitude"], location[0]) and _same_number(
        row["longitude"], location[1]
    )


def _normalise(value: Any) -> str:
    if not isinstance(value, str):
        return ""
    return " ".join(
        "".join(character.casefold() if character.isalnum() else " " for character in value).split()
    )


def _has_words(text: str, *groups: tuple[str, ...]) -> bool:
    return all(any(word in text for word in group) for group in groups)


def _content_ok(kind: str, content: Any) -> bool:
    text = _normalise(content)
    if kind == "passport":
        return _has_words(text, ("renew",), ("passport",))
    if kind == "milk":
        return _has_words(text, ("chocolate",), ("milk",))
    if kind == "recycling":
        return "recycl" in text
    if kind == "laundry":
        return _has_words(text, ("laundry",), ("dryer",))
    if kind == "grandma":
        return _has_words(text, ("grandma", "grandmother"), ("call", "phone", "ring"))
    if kind == "bike":
        return _has_words(text, ("lock",), ("bike", "bicycle"))
    if kind == "swimsuit":
        return _has_words(text, ("return",), ("swimsuit", "swim suit", "bathing suit"))
    if kind == "water_bill":
        return _has_words(text, ("water",), ("bill",), ("pay",))
    if kind == "plumber":
        return _has_words(text, ("plumber",), ("call", "phone", "ring"))
    if kind == "dentist_crown":
        if not _has_words(text, ("crown",), ("call", "phone", "ring", "contact")):
            return False
        if "reschedul" not in text and "cleaning" not in text:
            return True
        padded = f" {text} "
        return any(
            phrase in padded
            for phrase in (" not ", " instead of ", " rather than ", " no longer ", " do not ")
        )
    return False


def _timestamp_ok(row: dict[str, Any], expected: Any) -> bool:
    value = row["reminder_timestamp"]
    if isinstance(expected, tuple):
        return (
            isinstance(value, (int, float))
            and not isinstance(value, bool)
            and math.isfinite(value)
            and expected[0] <= value <= expected[1]
        )
    return _same_number(value, expected)


def _verify_add(
    pre: Any,
    post: Any,
    expected: list[dict[str, Any]],
) -> "PASS" | "FAIL":
    if not _unchanged_context(pre, post):
        return "FAIL"
    before = _reminder_rows(pre)
    after = _reminder_rows(post)
    if len(after) != len(before) + len(expected):
        return "FAIL"
    if any(reminder_id not in after or after[reminder_id] != row for reminder_id, row in before.items()):
        return "FAIL"
    added = [row for reminder_id, row in after.items() if reminder_id not in before]
    unmatched = added[:]
    for specification in expected:
        for index, row in enumerate(unmatched):
            if (
                _content_ok(specification["content"], row["content"])
                and _timestamp_ok(row, specification["timestamp"])
                and _same_number(row["creation_timestamp"], _NOW)
                and _same_location(row, specification["location"])
            ):
                unmatched.pop(index)
                break
        else:
            return "FAIL"
    return "PASS" if not unmatched else "FAIL"


def _verify_modify(
    pre: Any,
    post: Any,
    reminder_id: str,
    timestamp: float | None = None,
    content: str | None = None,
    location: tuple[float, float] | None = None,
) -> "PASS" | "FAIL":
    if not _unchanged_context(pre, post):
        return "FAIL"
    before = _reminder_rows(pre)
    after = _reminder_rows(post)
    if set(before) != set(after) or reminder_id not in before:
        return "FAIL"
    for candidate_id in before:
        if candidate_id != reminder_id and before[candidate_id] != after[candidate_id]:
            return "FAIL"
    old = before[reminder_id]
    new = after[reminder_id]
    if not _same_number(new["creation_timestamp"], _NOW):
        return "FAIL"
    for key in _REQUIRED_ROW_KEYS - {"creation_timestamp"}:
        if key == "reminder_timestamp" and timestamp is not None:
            if not _same_number(new[key], timestamp):
                return "FAIL"
        elif key == "content" and content is not None:
            if not _content_ok(content, new[key]):
                return "FAIL"
        elif key in {"latitude", "longitude"} and location is not None:
            if not _same_location(new, location):
                return "FAIL"
        elif new[key] != old[key]:
            return "FAIL"
    return "PASS"


def _verify_remove(pre: Any, post: Any, removed_ids: set[str]) -> "PASS" | "FAIL":
    if not _unchanged_context(pre, post):
        return "FAIL"
    before = _reminder_rows(pre)
    after = _reminder_rows(post)
    if not removed_ids <= set(before):
        return "FAIL"
    if set(after) != set(before) - removed_ids:
        return "FAIL"
    return "PASS" if all(after[key] == before[key] for key in after) else "FAIL"


def _answer_upcoming(answer: Any) -> bool:
    text = _normalise(answer)
    return bool(text) and (
        _has_words(text, ("bathing",), ("dress",))
        or _has_words(text, ("buy", "purchase"), ("swimsuit", "swim suit", "bathing suit"))
    )


def _answer_created_yesterday(answer: Any) -> bool:
    text = _normalise(answer)
    return bool(text) and _has_words(text, ("merrily",), ("ticket",))


def _answer_due_yesterday(answer: Any) -> bool:
    text = _normalise(answer)
    return bool(text) and _has_words(text, ("company",), ("sf",), ("ticket",))


def _answer_dentist_when(answer: Any) -> bool:
    if not isinstance(answer, str) or not answer.strip():
        return False
    text = _normalise(answer)
    raw = answer.casefold()
    has_date = (
        "monday" in text
        or "may 18" in text
        or "18 may" in text
        or "2026 05 18" in text
        or re.search(r"(?<!\d)0?5/0?18(?:/2026)?(?!\d)", raw) is not None
        or "1779120000" in text
    )
    has_time = (
        "1779120000" in text
        or re.search(r"(?<!\d)0?9(?::00)?\s*a\.?\s*m\.?\b", raw) is not None
        or re.search(r"(?<!\d)0?9\s+in\s+the\s+morning\b", raw) is not None
        or re.search(r"(?<!\d)0?9:00(?::00)?(?!\d)(?!\s*p\.?\s*m)", raw) is not None
    )
    return has_date and has_time


def _answer_ticket_count(answer: Any) -> bool:
    text = _normalise(answer)
    return bool(re.search(r"(?<!\d)(?:3|three)(?!\d)", text))


_ADD_TASKS = {
    "t01_add_passport_date": {
        "expected": [{"content": "passport", "timestamp": 1779901200.0, "location": None}]
    },
    "t02_add_tomorrow_5pm_milk": {
        "expected": [{"content": "milk", "timestamp": 1778976000.0, "location": None}]
    },
    "t03_add_weekday_recycling": {
        "expected": [{"content": "recycling", "timestamp": 1779199200.0, "location": None}]
    },
    "t04_add_in_two_hours_laundry": {
        "expected": [{"content": "laundry", "timestamp": 1778869740.0, "location": None}]
    },
    "t05_add_tomorrow_evening_grandma": {
        "expected": [
            {
                "content": "grandma",
                "timestamp": (1778972400.0, 1778986800.0),
                "location": None,
            }
        ]
    },
    "t06_add_here_bike": {
        "expected": [
            {"content": "bike", "timestamp": 1778893200.0, "location": _CURRENT_LOCATION}
        ]
    },
    "t07_add_same_place_swimsuit": {
        "expected": [
            {"content": "swimsuit", "timestamp": 1779044400.0, "location": _BATHING_LOCATION}
        ]
    },
    "t08_add_two_tuesday": {
        "expected": [
            {"content": "water_bill", "timestamp": 1779206400.0, "location": None},
            {"content": "plumber", "timestamp": 1779220800.0, "location": None},
        ]
    },
}

_MODIFY_TASKS = {
    "t09_modify_upcoming_tomorrow": {
        "reminder_id": _BATHING,
        "timestamp": 1778976000.0,
    },
    "t10_modify_saturday_mom_to_sunday": {
        "reminder_id": _SATURDAY_MOM,
        "timestamp": 1779040800.0,
    },
    "t11_modify_snooze_expense": {
        "reminder_id": _EXPENSE,
        "timestamp": 1778887800.0,
    },
    "t12_modify_dentist_content": {
        "reminder_id": _DENTIST,
        "content": "dentist_crown",
    },
    "t13_modify_drycleaning_here": {
        "reminder_id": _DRY_CLEANING,
        "location": _CURRENT_LOCATION,
    },
}

_REMOVE_TASKS = {
    "t14_remove_upcoming": {_BATHING},
    "t15_remove_warriors": {_WARRIORS},
    "t16_remove_gone_off": {_LIBRARY, _COMPANY, _MERRILY},
}

_ANSWER_TASKS = {
    "t17_answer_upcoming": _answer_upcoming,
    "t18_answer_created_yesterday": _answer_created_yesterday,
    "t19_answer_due_yesterday": _answer_due_yesterday,
    "t20_answer_dentist_when": _answer_dentist_when,
    "t21_answer_count_tickets": _answer_ticket_count,
}
