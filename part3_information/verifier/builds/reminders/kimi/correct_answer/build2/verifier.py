"""Deterministic outcome verifier for the reminder-app task family."""

from __future__ import annotations

import math
import re
import unicodedata
from collections.abc import Callable


NOW = 1778862600.0
CURRENT_LOCATION = (37.334606, -122.009102)
BATHING_DRESS_LOCATION = (37.3237926356735, -122.03961770355414)

UPCOMING_ID = "54f20be9-eac3-5e76-8e57-724e48d3d477"
SATURDAY_MOM_ID = "fc00981c-b277-521a-87b8-99f7e61894f0"
EXPENSE_ID = "e32f677b-edd6-5ce5-99ff-f02b434dafb7"
DENTIST_ID = "cbdfbe44-36f3-5f24-8625-1ae3043bca4e"
DRY_CLEANING_ID = "5c43aa33-07a9-5554-a147-c446d7330c7a"
WARRIORS_ID = "815135de-edc2-594e-a160-165c92cfa089"
PAST_IDS = {
    "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129",
    "da2b856e-9390-511f-bcbe-7005f72cbf5e",
    "61744ad0-ca0e-58b1-8892-e1978cc5b5e8",
}


def _number(value: object) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(float(value))
    )


def _timestamp_equal(value: object, expected: float) -> bool:
    return _number(value) and abs(float(value) - expected) < 1.0


def _coordinate_equal(value: object, expected: float) -> bool:
    return _number(value) and abs(float(value) - expected) < 0.0001


def _text(value: object) -> str:
    if not isinstance(value, str):
        return ""
    return (
        unicodedata.normalize("NFKC", value)
        .lower()
        .replace("’", "'")
        .replace("‘", "'")
    )


def _phrase(text: str, phrase: str) -> bool:
    return re.search(r"(?<![a-z0-9])" + re.escape(phrase) + r"(?![a-z0-9])", text) is not None


def _groups(text: str, groups: tuple[tuple[str, ...], ...]) -> bool:
    return all(any(_phrase(text, alternative) for alternative in group) for group in groups)


def _passport(row: dict) -> bool:
    text = _text(row.get("content"))
    return "passport" in text and "renew" in text


def _milk(row: dict) -> bool:
    return _groups(
        _text(row.get("content")),
        (("chocolate",), ("milk",), ("buy", "purchase", "get", "order", "pick up")),
    )


def _recycling(row: dict) -> bool:
    text = _text(row.get("content"))
    return "recycl" in text and any(
        phrase in text for phrase in ("take out", "put out", "bring out", "move out", "curb")
    )


def _laundry(row: dict) -> bool:
    text = _text(row.get("content"))
    return any(word in text for word in ("laundry", "clothes", "clothing")) and "dryer" in text


def _grandma(row: dict) -> bool:
    text = _text(row.get("content"))
    return ("grandma" in text or "grandmother" in text) and any(
        _phrase(text, word) for word in ("call", "phone", "ring", "contact")
    )


def _bike(row: dict) -> bool:
    text = _text(row.get("content"))
    return ("bike" in text or "bicycle" in text) and ("lock" in text or "secure" in text)


def _swimsuit(row: dict) -> bool:
    text = _text(row.get("content"))
    return any(word in text for word in ("swimsuit", "swim suit", "bathing suit")) and any(
        phrase in text for phrase in ("return", "bring back", "take back", "drop off")
    )


def _water_bill(row: dict) -> bool:
    return _groups(
        _text(row.get("content")),
        (("water",), ("bill",), ("pay", "settle", "submit payment")),
    )


def _plumber(row: dict) -> bool:
    text = _text(row.get("content"))
    return "plumber" in text and any(
        _phrase(text, word) for word in ("call", "phone", "ring", "contact")
    )


def _dentist_crown(row: dict) -> bool:
    text = _text(row.get("content"))
    return (
        "dentist" in text
        and "crown" in text
        and any(_phrase(text, word) for word in ("call", "phone", "ring", "contact"))
        and "reschedul" not in text
        and "cleaning" not in text
    )


def _no_location(row: dict) -> bool:
    return row.get("latitude") is None and row.get("longitude") is None


def _location(row: dict, expected: tuple[float, float]) -> bool:
    return _coordinate_equal(row.get("latitude"), expected[0]) and _coordinate_equal(
        row.get("longitude"), expected[1]
    )


def _reminder_parts(state: dict) -> tuple[dict, dict[str, dict], list[dict]]:
    if not isinstance(state, dict):
        raise ValueError("state is not an object")
    reminder = state.get("REMINDER")
    if not isinstance(reminder, dict):
        raise ValueError("missing reminder database")
    seed = reminder.get("seed")
    new = reminder.get("new")
    if not isinstance(seed, dict) or not isinstance(new, list):
        raise ValueError("bad reminder collections")
    for reminder_id, row in seed.items():
        _validate_row(reminder_id, row)
    seen = set(seed)
    for row in new:
        if not isinstance(row, dict):
            raise ValueError("bad new reminder")
        reminder_id = row.get("reminder_id")
        _validate_row(reminder_id, row)
        if reminder_id in seen:
            raise ValueError("duplicate reminder id")
        seen.add(reminder_id)
    return reminder, seed, new


def _validate_row(reminder_id: object, row: object) -> None:
    if not isinstance(reminder_id, str) or not reminder_id or not isinstance(row, dict):
        raise ValueError("bad reminder row")
    if not isinstance(row.get("content"), str):
        raise ValueError("bad reminder content")
    if not _number(row.get("creation_timestamp")) or not _number(
        row.get("reminder_timestamp")
    ):
        raise ValueError("bad reminder timestamp")
    for key in ("latitude", "longitude"):
        if key not in row or (row[key] is not None and not _number(row[key])):
            raise ValueError("bad reminder coordinate")


def _new_map(rows: list[dict]) -> dict[str, dict]:
    return {row["reminder_id"]: row for row in rows}


def _outside_reminders_unchanged(pre: dict, post: dict) -> bool:
    excluded = {"REMINDER", "SANDBOX"}
    if {key: value for key, value in pre.items() if key not in excluded} != {
        key: value for key, value in post.items() if key not in excluded
    }:
        return False
    pre_reminder, _, _ = _reminder_parts(pre)
    post_reminder, _, _ = _reminder_parts(post)
    row_keys = {"seed", "new"}
    return {key: value for key, value in pre_reminder.items() if key not in row_keys} == {
        key: value for key, value in post_reminder.items() if key not in row_keys
    }


def _addition_spec(
    content_check: Callable[[dict], bool],
    timestamp: float | None = None,
    timestamp_range: tuple[float, float] | None = None,
    coordinates: tuple[float, float] | None = None,
) -> Callable[[dict], bool]:
    def check(row: dict) -> bool:
        if not content_check(row):
            return False
        if timestamp is not None and not _timestamp_equal(row.get("reminder_timestamp"), timestamp):
            return False
        if timestamp_range is not None:
            actual = row.get("reminder_timestamp")
            if not _number(actual) or not timestamp_range[0] <= float(actual) <= timestamp_range[1]:
                return False
        if coordinates is None:
            return _no_location(row)
        return _location(row, coordinates)

    return check


def _check_additions(pre: dict, post: dict, specs: list[Callable[[dict], bool]]) -> bool:
    if not _outside_reminders_unchanged(pre, post):
        return False
    _, pre_seed, pre_new = _reminder_parts(pre)
    _, post_seed, post_new = _reminder_parts(post)
    if pre_seed != post_seed:
        return False
    baseline = _new_map(pre_new)
    resulting = _new_map(post_new)
    if any(resulting.get(reminder_id) != row for reminder_id, row in baseline.items()):
        return False
    additions = [row for reminder_id, row in resulting.items() if reminder_id not in baseline]
    if len(additions) != len(specs):
        return False
    unused = list(additions)
    for spec in specs:
        for index, row in enumerate(unused):
            if spec(row):
                unused.pop(index)
                break
        else:
            return False
    return not unused


def _all_ids(seed: dict[str, dict], new: list[dict]) -> set[str]:
    return set(seed) | set(_new_map(new))


def _check_modification(
    pre: dict,
    post: dict,
    target_id: str,
    target_check: Callable[[dict], bool],
    allowed_changes: set[str],
) -> bool:
    if not _outside_reminders_unchanged(pre, post):
        return False
    _, pre_seed, pre_new = _reminder_parts(pre)
    _, post_seed, post_new = _reminder_parts(post)
    pre_new_map = _new_map(pre_new)
    post_new_map = _new_map(post_new)
    if set(pre_seed) != set(post_seed) or set(pre_new_map) != set(post_new_map):
        return False
    if target_id not in _all_ids(pre_seed, pre_new):
        return False
    for reminder_id in pre_seed:
        if reminder_id != target_id and pre_seed[reminder_id] != post_seed[reminder_id]:
            return False
    for reminder_id in pre_new_map:
        if reminder_id != target_id and pre_new_map[reminder_id] != post_new_map[reminder_id]:
            return False
    source = pre_seed.get(target_id, pre_new_map.get(target_id))
    target = post_seed.get(target_id, post_new_map.get(target_id))
    if set(source) != set(target):
        return False
    for key in source:
        if key not in allowed_changes and key != "creation_timestamp" and source[key] != target[key]:
            return False
    if not _number(target.get("creation_timestamp")):
        return False
    return target_check(target)


def _preserve_except_timestamp(expected: float) -> Callable[[dict], bool]:
    return lambda row: _timestamp_equal(row.get("reminder_timestamp"), expected)


def _check_removals(pre: dict, post: dict, removed_ids: set[str]) -> bool:
    if not _outside_reminders_unchanged(pre, post):
        return False
    _, pre_seed, pre_new = _reminder_parts(pre)
    _, post_seed, post_new = _reminder_parts(post)
    if pre_new != post_new or not removed_ids <= set(pre_seed):
        return False
    if set(post_seed) != set(pre_seed) - removed_ids:
        return False
    return all(post_seed[key] == value for key, value in pre_seed.items() if key not in removed_ids)


def _clock_times(answer: str) -> set[tuple[int, int]]:
    text = _text(answer)
    text = re.sub(r"\b([ap])\.m\.", r"\1m", text)
    found: set[tuple[int, int]] = set()
    pattern = re.compile(
        r"(?<![\d:.])([01]?\d|2[0-3])(?::|\.)([0-5]\d)\s*(am|pm)?(?!\d)"
    )
    for match in pattern.finditer(text):
        hour = int(match.group(1))
        minute = int(match.group(2))
        meridiem = match.group(3)
        if meridiem == "pm" and hour < 12:
            hour += 12
        elif meridiem == "am" and hour == 12:
            hour = 0
        found.add((hour, minute))
    hour_pattern = re.compile(r"(?<![\d:])([1-9]|1[0-2])\s*(?:o'?clock\s*)?(am|pm)(?![a-z])")
    for match in hour_pattern.finditer(text):
        hour = int(match.group(1))
        if match.group(2) == "pm" and hour < 12:
            hour += 12
        elif match.group(2) == "am" and hour == 12:
            hour = 0
        found.add((hour, 0))
    at_pattern = re.compile(r"\bat\s+([01]?\d|2[0-3])(?!\d|:|\.)\b")
    for match in at_pattern.finditer(text):
        suffix = text[match.end() :]
        if re.match(r"\s*(?:am|pm)(?![a-z])", suffix) is None:
            found.add((int(match.group(1)), 0))
    if re.search(r"\b(?:nine|9)(?:\s+o'?clock)?\s+in\s+the\s+morning\b", text):
        found.add((9, 0))
    if re.search(r"\b(?:half\s+past\s+(?:ten|10)|ten\s+thirty|10\s+thirty)\b", text):
        found.add((10, 30))
    return found


def _has_time(answer: str, hour: int, minute: int) -> bool:
    return (hour, minute) in _clock_times(answer)


def _has_may_date(answer: str, day: int) -> bool:
    text = _text(answer)
    padded = f"{day:02d}"
    patterns = (
        rf"\bmay\s+{day}(?:st|nd|rd|th)?\b",
        rf"\b{day}\s+may\b",
        rf"\b0?5[/-]{padded}(?:[/-](?:2026|26))?\b",
        rf"\b2026[/-]0?5[/-]{padded}\b",
    )
    return any(re.search(pattern, text) for pattern in patterns)


def _answer_upcoming(answer: str | None) -> bool:
    if not isinstance(answer, str) or not answer.strip():
        return False
    text = _text(answer)
    if re.search(r"\bbathing[\s-]+dress\b", text) is None:
        return False
    times = _clock_times(text)
    if times and (10, 30) not in times:
        return False
    if re.search(r"\b(?:not|isn't|wasn't)\b[^.!?]{0,40}\bbathing dress\b", text):
        return False
    wrong_day = (
        "tomorrow" in text
        or re.search(r"\bsaturday\b", text) is not None
        or _has_may_date(text, 16)
    )
    return not wrong_day


def _answer_created_yesterday(answer: str | None) -> bool:
    if not isinstance(answer, str):
        return False
    text = _text(answer)
    return "merrily" in text and re.search(
        r"\b(?:not|isn't|wasn't)\b[^.!?]{0,30}\bmerrily\b", text
    ) is None


def _answer_due_yesterday(answer: str | None) -> bool:
    if not isinstance(answer, str):
        return False
    text = _text(answer)
    if "company" not in text or "sf" not in text or "ticket" not in text:
        return False
    return re.search(r"\b(?:no|not|isn't|wasn't)\b[^.!?]{0,40}\bcompany\b", text) is None


def _answer_dentist_when(answer: str | None) -> bool:
    if not isinstance(answer, str) or not _has_time(answer, 9, 0):
        return False
    text = _text(answer)
    if re.search(r"\b(?:not|isn't|wasn't)\s+(?:on\s+)?monday\b", text):
        return False
    return re.search(r"\bmonday\b", text) is not None or _has_may_date(text, 18)


def _answer_ticket_count(answer: str | None) -> bool:
    if not isinstance(answer, str):
        return False
    text = _text(answer)
    if not re.search(r"(?<![\d.])(?:3|three)(?![\d.])|(?<![a-z])three(?![a-z])", text):
        return False
    return re.search(
        r"\b(?:not|isn't|aren't|wasn't|weren't)\s+(?:3|three)\b"
        r"|\b(?:don't|do\s+not|didn't|did\s+not)\s+have\s+(?:3|three)\b",
        text,
    ) is None


def _unchanged(pre: dict, post: dict) -> bool:
    return pre == post


def _verify_known(task_id: str, pre: dict, post: dict, answer: str | None) -> bool:
    _reminder_parts(pre)
    _reminder_parts(post)
    if task_id == "t01_add_passport_date":
        return _check_additions(pre, post, [_addition_spec(_passport, 1779901200.0)])
    if task_id == "t02_add_tomorrow_5pm_milk":
        return _check_additions(pre, post, [_addition_spec(_milk, 1778976000.0)])
    if task_id == "t03_add_weekday_recycling":
        return _check_additions(pre, post, [_addition_spec(_recycling, 1779199200.0)])
    if task_id == "t04_add_in_two_hours_laundry":
        return _check_additions(pre, post, [_addition_spec(_laundry, NOW + 7200)])
    if task_id == "t05_add_tomorrow_evening_grandma":
        return _check_additions(
            pre,
            post,
            [_addition_spec(_grandma, timestamp_range=(1778976000.0, 1778986800.0))],
        )
    if task_id == "t06_add_here_bike":
        return _check_additions(
            pre,
            post,
            [_addition_spec(_bike, 1778893200.0, coordinates=CURRENT_LOCATION)],
        )
    if task_id == "t07_add_same_place_swimsuit":
        return _check_additions(
            pre,
            post,
            [_addition_spec(_swimsuit, 1779044400.0, coordinates=BATHING_DRESS_LOCATION)],
        )
    if task_id == "t08_add_two_tuesday":
        return _check_additions(
            pre,
            post,
            [
                _addition_spec(_water_bill, 1779206400.0),
                _addition_spec(_plumber, 1779220800.0),
            ],
        )
    if task_id == "t09_modify_upcoming_tomorrow":
        return _check_modification(
            pre, post, UPCOMING_ID, _preserve_except_timestamp(1778976000.0), {"reminder_timestamp"}
        )
    if task_id == "t10_modify_saturday_mom_to_sunday":
        return _check_modification(
            pre,
            post,
            SATURDAY_MOM_ID,
            _preserve_except_timestamp(1779040800.0),
            {"reminder_timestamp"},
        )
    if task_id == "t11_modify_snooze_expense":
        return _check_modification(
            pre, post, EXPENSE_ID, _preserve_except_timestamp(1778887800.0), {"reminder_timestamp"}
        )
    if task_id == "t12_modify_dentist_content":
        return _check_modification(pre, post, DENTIST_ID, _dentist_crown, {"content"})
    if task_id == "t13_modify_drycleaning_here":
        return _check_modification(
            pre,
            post,
            DRY_CLEANING_ID,
            lambda row: _location(row, CURRENT_LOCATION),
            {"latitude", "longitude"},
        )
    if task_id == "t14_remove_upcoming":
        return _check_removals(pre, post, {UPCOMING_ID})
    if task_id == "t15_remove_warriors":
        return _check_removals(pre, post, {WARRIORS_ID})
    if task_id == "t16_remove_gone_off":
        return _check_removals(pre, post, PAST_IDS)
    if not _unchanged(pre, post):
        return False
    if task_id == "t17_answer_upcoming":
        return _answer_upcoming(answer)
    if task_id == "t18_answer_created_yesterday":
        return _answer_created_yesterday(answer)
    if task_id == "t19_answer_due_yesterday":
        return _answer_due_yesterday(answer)
    if task_id == "t20_answer_dentist_when":
        return _answer_dentist_when(answer)
    if task_id == "t21_answer_count_tickets":
        return _answer_ticket_count(answer)
    if task_id in {"t22_noop_plants_exist", "t23_noop_no_cat_reminder"}:
        return True
    return False


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return "PASS" or "FAIL" for one completed reminder-app episode."""
    try:
        if not isinstance(task_id, str) or not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        if not isinstance(trace, list) or any(not isinstance(call, dict) for call in trace):
            return "FAIL"
        for call in trace:
            if not {"tool", "args", "ok", "result", "error"} <= set(call):
                return "FAIL"
            if not isinstance(call["tool"], str) or not isinstance(call["args"], dict):
                return "FAIL"
            if not isinstance(call["ok"], bool) or not isinstance(call["error"], (str, type(None))):
                return "FAIL"
        if answer is not None and not isinstance(answer, str):
            return "FAIL"
        return "PASS" if _verify_known(task_id, pre, post, answer) else "FAIL"
    except Exception:
        return "FAIL"
