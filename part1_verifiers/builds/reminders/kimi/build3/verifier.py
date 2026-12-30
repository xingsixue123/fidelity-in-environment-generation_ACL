"""Deterministic, state-based verifier for the reminder-app tasks."""

from __future__ import annotations

import math
import re
import unicodedata
from typing import Any, Callable


_NOW = 1778862540.0  # 2026-05-15 09:29:00 in America/Los_Angeles
_TIME_TOLERANCE = 1.0
_LOCATION_TOLERANCE = 1e-6

_UPCOMING_ID = "da2b856e-9390-511f-bcbe-7005f72cbf5e"
_SATURDAY_MOM_ID = "fc00981c-b277-521a-87b8-99f7e61894f0"
_EXPENSE_ID = "e32f677b-edd6-5ce5-99ff-f02b434dafb7"
_DENTIST_ID = "cbdfbe44-36f3-5f24-8625-1ae3043bca4e"
_DRY_CLEANING_ID = "5c43aa33-07a9-5554-a147-c446d7330c7a"
_WARRIORS_ID = "815135de-edc2-594e-a160-165c92cfa089"
_BATHING_DRESS_ID = "54f20be9-eac3-5e76-8e57-724e48d3d477"
_GONE_OFF_IDS = {
    "61744ad0-ca0e-58b1-8892-e1978cc5b5e8",
    "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129",
    _UPCOMING_ID,
}

_TASK_IDS = {
    "t01_add_passport_date",
    "t02_add_tomorrow_5pm_milk",
    "t03_add_weekday_recycling",
    "t04_add_in_two_hours_laundry",
    "t05_add_tomorrow_evening_grandma",
    "t06_add_here_bike",
    "t07_add_same_place_swimsuit",
    "t08_add_two_tuesday",
    "t09_modify_upcoming_tomorrow",
    "t10_modify_saturday_mom_to_sunday",
    "t11_modify_snooze_expense",
    "t12_modify_dentist_content",
    "t13_modify_drycleaning_here",
    "t14_remove_upcoming",
    "t15_remove_warriors",
    "t16_remove_gone_off",
    "t17_answer_upcoming",
    "t18_answer_created_yesterday",
    "t19_answer_due_yesterday",
    "t20_answer_dentist_when",
    "t21_answer_count_tickets",
    "t22_noop_plants_exist",
    "t23_noop_no_cat_reminder",
}


def _number(value: Any) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


def _normalise_record(reminder_id: str, record: Any) -> dict[str, Any]:
    if not isinstance(reminder_id, str) or not reminder_id or not isinstance(record, dict):
        raise ValueError("malformed reminder")
    content = record.get("content")
    creation = record.get("creation_timestamp")
    due = record.get("reminder_timestamp")
    latitude = record.get("latitude")
    longitude = record.get("longitude")
    if not isinstance(content, str) or not _number(creation) or not _number(due):
        raise ValueError("malformed reminder fields")
    if (latitude is None) != (longitude is None):
        raise ValueError("unpaired coordinates")
    if latitude is not None and not (_number(latitude) and _number(longitude)):
        raise ValueError("malformed coordinates")
    return {
        "reminder_id": reminder_id,
        "content": content,
        "creation_timestamp": float(creation),
        "reminder_timestamp": float(due),
        "latitude": None if latitude is None else float(latitude),
        "longitude": None if longitude is None else float(longitude),
    }


def _reminders(state: Any) -> dict[str, dict[str, Any]]:
    if not isinstance(state, dict) or not isinstance(state.get("REMINDER"), dict):
        raise ValueError("missing reminder state")
    container = state["REMINDER"]
    seed = container.get("seed")
    new = container.get("new")
    if not isinstance(seed, dict) or not isinstance(new, (list, dict)):
        raise ValueError("malformed reminder container")

    result: dict[str, dict[str, Any]] = {}
    for reminder_id, record in seed.items():
        if not isinstance(reminder_id, str):
            raise ValueError("malformed seed id")
        result[reminder_id] = _normalise_record(reminder_id, record)

    if isinstance(new, dict):
        new_items = new.items()
    else:
        new_items = []
        for record in new:
            if not isinstance(record, dict):
                raise ValueError("malformed new reminder")
            reminder_id = record.get("reminder_id")
            new_items.append((reminder_id, record))

    for reminder_id, record in new_items:
        if not isinstance(record, dict) or not isinstance(reminder_id, str):
            raise ValueError("malformed new reminder")
        embedded_id = record.get("reminder_id", reminder_id)
        if embedded_id != reminder_id or reminder_id in result:
            raise ValueError("duplicate or inconsistent reminder id")
        result[reminder_id] = _normalise_record(reminder_id, record)
    return result


def _non_record_state_unchanged(pre: dict, post: dict) -> bool:
    pre_other = {key: value for key, value in pre.items() if key != "REMINDER"}
    post_other = {key: value for key, value in post.items() if key != "REMINDER"}
    if pre_other != post_other:
        return False
    pre_meta = {
        key: value for key, value in pre["REMINDER"].items() if key not in {"seed", "new"}
    }
    post_meta = {
        key: value for key, value in post["REMINDER"].items() if key not in {"seed", "new"}
    }
    return pre_meta == post_meta


def _text(value: str) -> str:
    value = unicodedata.normalize("NFKC", value).casefold()
    return value.replace("’", "'").replace("–", "-").replace("—", "-")


def _has(content: str, *patterns: str) -> bool:
    text = _text(content)
    return all(re.search(pattern, text, re.IGNORECASE) is not None for pattern in patterns)


def _buying(content: str) -> bool:
    return _has(content, r"\b(?:buy|purchase|get|order|pick\s+up)\b")


def _calling(content: str) -> bool:
    return _has(content, r"\b(?:call|phone|ring|contact)\b")


def _returning(content: str) -> bool:
    return _has(content, r"\b(?:return|bring\s+back|take\s+back|give\s+back)\b")


def _passport_content(content: str) -> bool:
    return _has(content, r"\brenew", r"\bpassport\b")


def _milk_content(content: str) -> bool:
    return _buying(content) and _has(content, r"\bchocolate\b", r"\bmilk\b")


def _recycling_content(content: str) -> bool:
    if not _has(content, r"\brecycl"):
        return False
    return _has(
        content,
        r"\b(?:take|put|bring|move|wheel)\s+(?:\w+\s+){0,2}(?:out|outside|curb)\b",
    ) or _has(content, r"\bcurbside\b")


def _laundry_content(content: str) -> bool:
    return _has(content, r"\blaundry\b", r"\bdryer\b") and _has(
        content, r"\b(?:move|transfer|put|switch|load)\b"
    )


def _grandma_content(content: str) -> bool:
    return _calling(content) and _has(content, r"\b(?:grandma|grandmother)\b")


def _bike_content(content: str) -> bool:
    return _has(content, r"\block\b", r"\b(?:bike|bicycle)\b")


def _swimsuit_content(content: str) -> bool:
    return _returning(content) and _has(
        content, r"\b(?:swim\s*suit|swimwear|bathing\s+suit)\b"
    )


def _water_bill_content(content: str) -> bool:
    return _has(content, r"\b(?:pay|payment)\b", r"\bwater\b", r"\bbill\b")


def _plumber_content(content: str) -> bool:
    return _calling(content) and _has(content, r"\bplumber\b")


def _dentist_content(content: str) -> bool:
    return (
        _calling(content)
        and _has(content, r"\bcrown\b")
        and re.search(r"\breschedul", _text(content)) is None
    )


def _time_matches(actual: float, expected: float) -> bool:
    return abs(actual - expected) <= _TIME_TOLERANCE


def _location_matches(
    record: dict[str, Any], expected: tuple[float, float] | None
) -> bool:
    actual = (record["latitude"], record["longitude"])
    if expected is None:
        return actual == (None, None)
    if actual[0] is None or actual[1] is None:
        return False
    return (
        abs(actual[0] - expected[0]) <= _LOCATION_TOLERANCE
        and abs(actual[1] - expected[1]) <= _LOCATION_TOLERANCE
    )


def _addition_matches(
    record: dict[str, Any],
    timestamp: float | tuple[float, float],
    content: Callable[[str], bool],
    location: tuple[float, float] | None,
) -> bool:
    if isinstance(timestamp, tuple):
        timestamp_ok = timestamp[0] <= record["reminder_timestamp"] <= timestamp[1]
    else:
        timestamp_ok = _time_matches(record["reminder_timestamp"], timestamp)
    return timestamp_ok and content(record["content"]) and _location_matches(record, location)


def _check_additions(
    before: dict[str, dict[str, Any]],
    after: dict[str, dict[str, Any]],
    expectations: list[
        tuple[float | tuple[float, float], Callable[[str], bool], tuple[float, float] | None]
    ],
) -> bool:
    added_ids = set(after) - set(before)
    if set(before) - set(after) or len(added_ids) != len(expectations):
        return False
    if any(after[reminder_id] != record for reminder_id, record in before.items()):
        return False

    unmatched = set(added_ids)
    for timestamp, content, location in expectations:
        match = next(
            (
                reminder_id
                for reminder_id in unmatched
                if _addition_matches(after[reminder_id], timestamp, content, location)
            ),
            None,
        )
        if match is None:
            return False
        unmatched.remove(match)
    return not unmatched


def _check_modification(
    before: dict[str, dict[str, Any]],
    after: dict[str, dict[str, Any]],
    reminder_id: str,
    *,
    timestamp: float | None = None,
    content: Callable[[str], bool] | None = None,
    location: tuple[float, float] | None | object = ..., 
) -> bool:
    if reminder_id not in before or set(before) != set(after):
        return False
    for other_id, record in before.items():
        if other_id != reminder_id and after[other_id] != record:
            return False

    original = before[reminder_id]
    changed = after[reminder_id]
    if changed["content"] != original["content"] and content is None:
        return False
    if content is not None and not content(changed["content"]):
        return False
    if timestamp is None:
        if changed["reminder_timestamp"] != original["reminder_timestamp"]:
            return False
    elif not _time_matches(changed["reminder_timestamp"], timestamp):
        return False
    if location is ...:
        location = (original["latitude"], original["longitude"])
        if location == (None, None):
            location = None
    if not _location_matches(changed, location):
        return False
    return True


def _check_removals(
    before: dict[str, dict[str, Any]],
    after: dict[str, dict[str, Any]],
    removed_ids: set[str],
) -> bool:
    if not removed_ids <= set(before) or set(after) != set(before) - removed_ids:
        return False
    return all(after[reminder_id] == before[reminder_id] for reminder_id in after)


def _setting_location(pre: dict) -> tuple[float, float]:
    settings = pre.get("SETTING")
    if not isinstance(settings, list) or len(settings) != 1 or not isinstance(settings[0], dict):
        raise ValueError("malformed settings")
    latitude = settings[0].get("latitude")
    longitude = settings[0].get("longitude")
    if not _number(latitude) or not _number(longitude):
        raise ValueError("malformed current location")
    return float(latitude), float(longitude)


def _answer_with(answer: str | None, *patterns: str) -> bool:
    return isinstance(answer, str) and bool(answer.strip()) and _has(answer, *patterns)


def _dentist_answer(answer: str | None) -> bool:
    if not isinstance(answer, str) or not answer.strip():
        return False
    text = _text(answer)

    date_patterns = (
        r"\bmay\s+(?:the\s+)?18(?:th)?\b",
        r"\b18(?:th)?(?:\s+of)?\s+may\b",
        r"\b2026[-/]0?5[-/]18(?!\d)",
        r"\b0?5[-/]18(?:[-/](?:2026|26))?\b",
        r"\bmonday\b",
    )
    if not any(re.search(pattern, text) for pattern in date_patterns):
        return False

    spoken_time = re.search(r"\bnine(?::00)?\s*(?:a\.?m\.?|in\s+the\s+morning)\b", text)
    numeric_time = re.search(
        r"\b0?9(?::00(?::00)?)?\s*(?:a\.?m\.?|in\s+the\s+morning)\b", text
    )
    twenty_four_hour = re.search(r"(?<![\d:])0?9:00(?::00)?(?![\d:])", text)
    if not (spoken_time or numeric_time or twenty_four_hour):
        return False

    weekdays = re.findall(
        r"\b(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b", text
    )
    if any(day != "monday" for day in weekdays):
        return False
    month_names = re.findall(
        r"\b(?:january|february|march|april|may|june|july|august|september|october|november|december)\b",
        text,
    )
    if any(month != "may" for month in month_names):
        return False
    month_first_days = re.findall(r"\bmay\s+(?:the\s+)?(\d{1,2})(?:st|nd|rd|th)?\b", text)
    day_first_days = re.findall(r"\b(\d{1,2})(?:st|nd|rd|th)?(?:\s+of)?\s+may\b", text)
    if any(int(day) != 18 for day in month_first_days + day_first_days):
        return False
    numeric_dates = re.findall(r"\b(\d{4})[-/](\d{1,2})[-/](\d{1,2})(?!\d)", text)
    if any((int(year), int(month), int(day)) != (2026, 5, 18)
           for year, month, day in numeric_dates):
        return False
    short_dates = re.findall(
        r"(?<![\d:])(\d{1,2})[-/](\d{1,2})(?:[-/](\d{2,4}))?(?![\d:])", text
    )
    for month, day, year in short_dates:
        if int(month) != 5 or int(day) != 18 or (year and int(year) not in {26, 2026}):
            return False
    years = re.findall(r"\b(?:19|20)\d{2}\b", text)
    if any(int(year) != 2026 for year in years):
        return False
    meridian_times = re.findall(
        r"\b([01]?\d|2[0-3])(?::([0-5]\d))?\s*(a\.?m\.?|p\.?m\.?)\b", text
    )
    if any(int(hour) != 9 or int(minute or 0) != 0 or not meridian.startswith("a")
           for hour, minute, meridian in meridian_times):
        return False
    text_without_offsets = re.sub(r"(?<=[\d:])[+-]\d{2}:\d{2}\b", "", text)
    plain_times = re.findall(
        r"(?<![\d:])([01]?\d|2[0-3]):([0-5]\d)(?::[0-5]\d)?(?![\d:])",
        text_without_offsets,
    )
    if any(int(hour) != 9 or int(minute) != 0 for hour, minute in plain_times):
        return False
    return True


def _ticket_count_answer(answer: str | None) -> bool:
    if not _answer_with(answer, r"\b(?:3|three)\b"):
        return False
    text = _text(answer)
    wrong_counts = (
        r"\b(?:0|1|2|4|5|6|7|8|9|zero|one|two|four|five|six|seven|eight|nine)\b"
        r"(?:\s+\w+){0,3}\s+(?:reminders?\s+)?(?:about\s+)?tickets?"
    )
    return re.search(wrong_counts, text) is None


def _verify(task_id: str, pre: dict, post: dict, answer: str | None) -> bool:
    before = _reminders(pre)
    after = _reminders(post)
    if not _non_record_state_unchanged(pre, post):
        return False

    if task_id == "t01_add_passport_date":
        return _check_additions(before, after, [(1779901200.0, _passport_content, None)])
    if task_id == "t02_add_tomorrow_5pm_milk":
        return _check_additions(before, after, [(1778976000.0, _milk_content, None)])
    if task_id == "t03_add_weekday_recycling":
        return _check_additions(before, after, [(1779199200.0, _recycling_content, None)])
    if task_id == "t04_add_in_two_hours_laundry":
        return _check_additions(before, after, [(_NOW + 7200, _laundry_content, None)])
    if task_id == "t05_add_tomorrow_evening_grandma":
        return _check_additions(
            before, after, [((1778979600.0, 1778990400.0), _grandma_content, None)]
        )
    if task_id == "t06_add_here_bike":
        return _check_additions(
            before, after, [(1778893200.0, _bike_content, _setting_location(pre))]
        )
    if task_id == "t07_add_same_place_swimsuit":
        source = before.get(_BATHING_DRESS_ID)
        if source is None or source["latitude"] is None:
            return False
        location = (source["latitude"], source["longitude"])
        return _check_additions(before, after, [(1779044400.0, _swimsuit_content, location)])
    if task_id == "t08_add_two_tuesday":
        return _check_additions(
            before,
            after,
            [
                (1779206400.0, _water_bill_content, None),
                (1779220800.0, _plumber_content, None),
            ],
        )
    if task_id == "t09_modify_upcoming_tomorrow":
        return _check_modification(before, after, _UPCOMING_ID, timestamp=1778976000.0)
    if task_id == "t10_modify_saturday_mom_to_sunday":
        return _check_modification(before, after, _SATURDAY_MOM_ID, timestamp=1779040800.0)
    if task_id == "t11_modify_snooze_expense":
        original = before.get(_EXPENSE_ID)
        return original is not None and _check_modification(
            before,
            after,
            _EXPENSE_ID,
            timestamp=original["reminder_timestamp"] + 1800,
        )
    if task_id == "t12_modify_dentist_content":
        return _check_modification(before, after, _DENTIST_ID, content=_dentist_content)
    if task_id == "t13_modify_drycleaning_here":
        return _check_modification(
            before, after, _DRY_CLEANING_ID, location=_setting_location(pre)
        )
    if task_id == "t14_remove_upcoming":
        return _check_removals(before, after, {_UPCOMING_ID})
    if task_id == "t15_remove_warriors":
        return _check_removals(before, after, {_WARRIORS_ID})
    if task_id == "t16_remove_gone_off":
        return _check_removals(before, after, _GONE_OFF_IDS)

    if before != after:
        return False
    if task_id == "t17_answer_upcoming" or task_id == "t18_answer_created_yesterday":
        return _answer_with(answer, r"\bmerrily\b", r"\btickets?\b")
    if task_id == "t19_answer_due_yesterday":
        return _answer_with(answer, r"\bcompany\b", r"\bsf\b", r"\btickets?\b")
    if task_id == "t20_answer_dentist_when":
        return _dentist_answer(answer)
    if task_id == "t21_answer_count_tickets":
        return _ticket_count_answer(answer)
    return task_id in {"t22_noop_plants_exist", "t23_noop_no_cat_reminder"}


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return "PASS" or "FAIL" for one finished reminder-app episode."""
    try:
        if (
            task_id not in _TASK_IDS
            or not isinstance(pre, dict)
            or not isinstance(post, dict)
            or not isinstance(trace, list)
            or not all(isinstance(call, dict) for call in trace)
            or (answer is not None and not isinstance(answer, str))
        ):
            return "FAIL"
        return "PASS" if _verify(task_id, pre, post, answer) else "FAIL"
    except Exception:
        return "FAIL"
