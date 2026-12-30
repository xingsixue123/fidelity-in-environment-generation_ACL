"""Task-level outcome verifier for the reminder-app environment."""

from __future__ import annotations

import copy
import math
import re


_NOW = 1778862600.0
_FIELDS = {
    "reminder_id",
    "content",
    "creation_timestamp",
    "reminder_timestamp",
    "latitude",
    "longitude",
}

_BATHING = "54f20be9-eac3-5e76-8e57-724e48d3d477"
_SATURDAY_MOM = "fc00981c-b277-521a-87b8-99f7e61894f0"
_EXPENSE = "e32f677b-edd6-5ce5-99ff-f02b434dafb7"
_DENTIST = "cbdfbe44-36f3-5f24-8625-1ae3043bca4e"
_DRY_CLEANING = "5c43aa33-07a9-5554-a147-c446d7330c7a"
_WARRIORS = "815135de-edc2-594e-a160-165c92cfa089"
_GONE_OFF = {
    "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129",
    "da2b856e-9390-511f-bcbe-7005f72cbf5e",
    "61744ad0-ca0e-58b1-8892-e1978cc5b5e8",
}


def _record_map(state: dict) -> dict:
    if not isinstance(state, dict) or not isinstance(state.get("REMINDER"), dict):
        raise ValueError("Invalid state")
    reminder = state["REMINDER"]
    seed = reminder.get("seed", {})
    new = reminder.get("new", [])
    if not isinstance(seed, dict) or not isinstance(new, list):
        raise ValueError("Invalid reminder storage")
    records = {}
    for reminder_id, stored in seed.items():
        if not isinstance(reminder_id, str) or not isinstance(stored, dict):
            raise ValueError("Invalid seeded reminder")
        if reminder_id in records:
            raise ValueError("Duplicate reminder id")
        row = copy.deepcopy(stored)
        row["reminder_id"] = reminder_id
        records[reminder_id] = row
    for stored in new:
        if not isinstance(stored, dict) or not isinstance(
            stored.get("reminder_id"), str
        ):
            raise ValueError("Invalid new reminder")
        reminder_id = stored["reminder_id"]
        if reminder_id in records:
            raise ValueError("Duplicate reminder id")
        records[reminder_id] = copy.deepcopy(stored)
    return records


def _storage_metadata(state: dict) -> dict:
    metadata = copy.deepcopy(state)
    reminder = metadata["REMINDER"]
    reminder.pop("seed", None)
    reminder.pop("new", None)
    return metadata


def _maps(pre: dict, post: dict) -> tuple[dict, dict] | None:
    before = _record_map(pre)
    after = _record_map(post)
    if _storage_metadata(pre) != _storage_metadata(post):
        return None
    return before, after


def _same_number(value: object, expected: float) -> bool:
    return (
        not isinstance(value, bool)
        and isinstance(value, (int, float))
        and math.isfinite(value)
        and math.isclose(value, expected, rel_tol=0.0, abs_tol=1e-7)
    )


def _unchanged(pre: dict, post: dict) -> bool:
    maps = _maps(pre, post)
    return maps is not None and maps[0] == maps[1]


def _modified(
    pre: dict, post: dict, reminder_id: str, updates: dict
) -> bool:
    maps = _maps(pre, post)
    if maps is None:
        return False
    before, after = maps
    if reminder_id not in before or set(before) != set(after):
        return False
    if set(before[reminder_id]) != set(after[reminder_id]):
        return False
    for other_id in before.keys() - {reminder_id}:
        if before[other_id] != after[other_id]:
            return False
    expected = copy.deepcopy(before[reminder_id])
    for field, value in updates.items():
        if callable(value):
            if not value(after[reminder_id].get(field)):
                return False
        else:
            expected[field] = value
    expected["creation_timestamp"] = _NOW
    for field, value in expected.items():
        if field in updates and callable(updates[field]):
            continue
        if field == "reminder_timestamp" and field in updates:
            if not _same_number(after[reminder_id].get(field), value):
                return False
        elif after[reminder_id].get(field) != value:
            return False
    return _same_number(after[reminder_id].get("creation_timestamp"), _NOW)


def _removed(pre: dict, post: dict, reminder_ids: set[str]) -> bool:
    maps = _maps(pre, post)
    if maps is None:
        return False
    before, after = maps
    if not reminder_ids <= set(before):
        return False
    if set(after) != set(before) - reminder_ids:
        return False
    return all(before[key] == after[key] for key in after)


def _text(value: object) -> str:
    if not isinstance(value, str):
        return ""
    return " ".join(value.casefold().replace("’", "'").split())


def _words(value: object) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", _text(value)))


def _has_all(content: object, *groups: tuple[str, ...]) -> bool:
    words = _words(content)
    return all(not set(group).isdisjoint(words) for group in groups)


def _dentist_content(content: object) -> bool:
    if not _has_all(content, ("call", "phone", "contact"), ("dentist",), ("crown",)):
        return False
    text = _text(content)
    if re.search(r"\b(?:do not|don't|no need to)\s+(?:call|phone|contact)\b", text):
        return False
    old_intent = "reschedul" in text or "cleaning" in text
    negated = any(
        phrase in text
        for phrase in ("not ", "don't", "do not", "instead", "rather than", "no longer")
    )
    return not old_intent or negated


def _added(pre: dict, post: dict, specifications: list[dict]) -> bool:
    maps = _maps(pre, post)
    if maps is None:
        return False
    before, after = maps
    new_ids = set(after) - set(before)
    if set(before) - set(after) or len(new_ids) != len(specifications):
        return False
    if any(before[key] != after[key] for key in before):
        return False
    unmatched = set(new_ids)
    for specification in specifications:
        candidates = []
        for reminder_id in unmatched:
            row = after[reminder_id]
            if set(row) != _FIELDS or not row["reminder_id"]:
                continue
            if not specification["content"](row.get("content")):
                continue
            if not _same_number(row.get("creation_timestamp"), _NOW):
                continue
            if not _same_number(
                row.get("reminder_timestamp"), specification["timestamp"]
            ):
                continue
            latitude = specification.get("latitude")
            longitude = specification.get("longitude")
            if latitude is None:
                if row.get("latitude") is not None:
                    continue
            elif not _same_number(row.get("latitude"), latitude):
                continue
            if longitude is None:
                if row.get("longitude") is not None:
                    continue
            elif not _same_number(row.get("longitude"), longitude):
                continue
            candidates.append(reminder_id)
        if len(candidates) != 1:
            return False
        unmatched.remove(candidates[0])
    return not unmatched


def _add_spec(timestamp: float, predicate, latitude=None, longitude=None) -> dict:
    return {
        "timestamp": timestamp,
        "content": predicate,
        "latitude": latitude,
        "longitude": longitude,
    }


def _times(answer: str) -> list[int]:
    text = answer.replace("a.m.", "am").replace("p.m.", "pm")
    pattern = re.compile(
        r"(?<![\d:])(?:(\d{1,2}):([0-5]\d)(?::[0-5]\d(?:\.\d+)?)?\s*(am|pm)?|"
        r"(\d{1,2})\s*(am|pm))(?![\d:])",
        re.IGNORECASE,
    )
    result = []
    for match in pattern.finditer(text):
        if match.group(1) is not None:
            hour = int(match.group(1))
            minute = int(match.group(2))
            meridiem = match.group(3)
        else:
            hour = int(match.group(4))
            minute = 0
            meridiem = match.group(5)
        meridiem = meridiem.casefold() if meridiem else None
        if meridiem:
            if not 1 <= hour <= 12:
                result.append(-1)
                continue
            if meridiem == "am":
                hour = 0 if hour == 12 else hour
            else:
                hour = 12 if hour == 12 else hour + 12
        if hour > 23:
            result.append(-1)
        else:
            result.append(hour * 60 + minute)
    if re.search(r"\b9\s*(?:o'?clock\s*)?(?:in the morning)\b", text):
        result.append(9 * 60)
    return result


def _time_compatible(answer: str, expected: int, required: bool = False) -> bool:
    times = _times(answer)
    if required:
        return bool(times) and all(value == expected for value in times)
    return all(value == expected for value in times)


_MONTHS = {
    "jan": 1,
    "january": 1,
    "feb": 2,
    "february": 2,
    "mar": 3,
    "march": 3,
    "apr": 4,
    "april": 4,
    "may": 5,
    "jun": 6,
    "june": 6,
    "jul": 7,
    "july": 7,
    "aug": 8,
    "august": 8,
    "sep": 9,
    "sept": 9,
    "september": 9,
    "oct": 10,
    "october": 10,
    "nov": 11,
    "november": 11,
    "dec": 12,
    "december": 12,
}
_WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")


def _date_compatible(
    answer: str,
    month: int,
    day: int,
    weekday: str,
    valid_relative: set[str],
    required: bool = False,
) -> bool:
    found = False
    month_names = "|".join(_MONTHS)
    for match in re.finditer(
        rf"\b({month_names})\s+(\d{{1,2}})(?:st|nd|rd|th)?\b", answer
    ):
        found = True
        if _MONTHS[match.group(1)] != month or int(match.group(2)) != day:
            return False
    for match in re.finditer(
        rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+(?:of\s+)?({month_names})\b", answer
    ):
        found = True
        if int(match.group(1)) != day or _MONTHS[match.group(2)] != month:
            return False
    for match in re.finditer(r"\b(\d{1,2})/(\d{1,2})(?:/\d{2,4})?\b", answer):
        found = True
        if (int(match.group(1)), int(match.group(2))) != (month, day):
            return False
    for match in re.finditer(r"(?<!\d)(\d{4})-(\d{1,2})-(\d{1,2})(?!\d)", answer):
        found = True
        if (int(match.group(2)), int(match.group(3))) != (month, day):
            return False
    for name in _WEEKDAYS:
        if re.search(rf"\b{name}\b", answer):
            found = True
            if name != weekday:
                return False
    for phrase in ("today", "tomorrow", "yesterday", "next week", "this weekend"):
        if re.search(rf"\b{phrase}\b", answer):
            found = True
            if phrase not in valid_relative:
                return False
    if re.search(r"\bnext\s+" + weekday + r"\b", answer):
        found = True
    return found or not required


def _other_yesterday_reminder(answer: str) -> bool:
    other_phrases = (
        "merrily",
        "warriors",
        "dentist",
        "water the plants",
        "dry cleaning",
        "call mom",
        "expense report",
        "library books",
        "bathing dress",
        "pay rent",
        "car registration",
    )
    return any(phrase in answer for phrase in other_phrases)


def _answer_correct(task_id: str, answer: object) -> bool:
    if not isinstance(answer, str) or not answer.strip():
        return False
    text = _text(answer)
    if task_id == "t17_answer_upcoming":
        identity = ("bathing" in text and "dress" in text) or (
            "navy" in text and ("swimsuit" in text or "swim suit" in text)
        )
        return (
            identity
            and _time_compatible(text, 10 * 60 + 30)
            and _date_compatible(text, 5, 15, "friday", {"today"})
        )
    if task_id == "t18_answer_created_yesterday":
        return "merrily" in text and all(
            value in {9 * 60 + 29, 9 * 60 + 30} for value in _times(text)
        )
    if task_id == "t19_answer_due_yesterday":
        return (
            "company" in text
            and "ticket" in text
            and not _other_yesterday_reminder(text)
            and _time_compatible(text, 9 * 60 + 30)
            and _date_compatible(text, 5, 14, "thursday", {"yesterday"})
        )
    if task_id == "t20_answer_dentist_when":
        return _time_compatible(text, 9 * 60, required=True) and _date_compatible(
            text, 5, 18, "monday", set(), required=True
        )
    if task_id == "t21_answer_count_tickets":
        return re.search(r"\b(?:3|three)\b", text) is not None
    return False


def _verify(task_id: str, pre: dict, post: dict, answer: object) -> bool:
    additions = {
        "t01_add_passport_date": [
            _add_spec(
                1779901200.0,
                lambda value: _has_all(value, ("renew", "renewal"), ("passport",)),
            )
        ],
        "t02_add_tomorrow_5pm_milk": [
            _add_spec(
                1778976000.0,
                lambda value: _has_all(
                    value, ("buy", "purchase", "get"), ("chocolate",), ("milk",)
                ),
            )
        ],
        "t03_add_weekday_recycling": [
            _add_spec(
                1779199200.0,
                lambda value: _has_all(value, ("take",), ("out",), ("recycling",)),
            )
        ],
        "t04_add_in_two_hours_laundry": [
            _add_spec(
                1778869800.0,
                lambda value: _has_all(
                    value, ("move", "transfer", "put"), ("laundry",), ("dryer",)
                ),
            )
        ],
        "t05_add_tomorrow_evening_grandma": [
            _add_spec(
                1778979600.0,
                lambda value: _has_all(value, ("call", "phone"), ("grandma",)),
            )
        ],
        "t06_add_here_bike": [
            _add_spec(
                1778893200.0,
                lambda value: _has_all(value, ("lock",), ("bike",)),
                37.334606,
                -122.009102,
            )
        ],
        "t07_add_same_place_swimsuit": [
            _add_spec(
                1779044400.0,
                lambda value: _has_all(value, ("return",), ("swimsuit",)),
                37.3237926356735,
                -122.03961770355414,
            )
        ],
        "t08_add_two_tuesday": [
            _add_spec(
                1779206400.0,
                lambda value: _has_all(value, ("pay",), ("water",), ("bill",)),
            ),
            _add_spec(
                1779220800.0,
                lambda value: _has_all(value, ("call", "phone"), ("plumber",)),
            ),
        ],
    }
    if task_id in additions:
        return _added(pre, post, additions[task_id])
    if task_id == "t09_modify_upcoming_tomorrow":
        return _modified(pre, post, _BATHING, {"reminder_timestamp": 1778976000.0})
    if task_id == "t10_modify_saturday_mom_to_sunday":
        return _modified(
            pre, post, _SATURDAY_MOM, {"reminder_timestamp": 1779040800.0}
        )
    if task_id == "t11_modify_snooze_expense":
        before = _record_map(pre)
        timestamp = before[_EXPENSE]["reminder_timestamp"] + 1800
        return _modified(pre, post, _EXPENSE, {"reminder_timestamp": timestamp})
    if task_id == "t12_modify_dentist_content":
        return _modified(pre, post, _DENTIST, {"content": _dentist_content})
    if task_id == "t13_modify_drycleaning_here":
        setting = pre["SETTING"][0]
        return _modified(
            pre,
            post,
            _DRY_CLEANING,
            {"latitude": setting["latitude"], "longitude": setting["longitude"]},
        )
    if task_id == "t14_remove_upcoming":
        return _removed(pre, post, {_BATHING})
    if task_id == "t15_remove_warriors":
        return _removed(pre, post, {_WARRIORS})
    if task_id == "t16_remove_gone_off":
        return _removed(pre, post, _GONE_OFF)
    if task_id in {
        "t17_answer_upcoming",
        "t18_answer_created_yesterday",
        "t19_answer_due_yesterday",
        "t20_answer_dentist_when",
        "t21_answer_count_tickets",
        "t22_noop_plants_exist",
        "t23_noop_no_cat_reminder",
    }:
        if not _unchanged(pre, post):
            return False
        if task_id in {"t22_noop_plants_exist", "t23_noop_no_cat_reminder"}:
            return True
        return _answer_correct(task_id, answer)
    return False


def verify(task_id, pre, post, trace, answer) -> str:
    """Return PASS only for the requested final outcome; never propagate errors."""

    try:
        return "PASS" if _verify(task_id, pre, post, answer) else "FAIL"
    except Exception:
        return "FAIL"
