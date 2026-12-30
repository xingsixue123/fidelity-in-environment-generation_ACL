"""Deterministic verifier for the reminder-app evaluation environment."""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from typing import Any, Callable


LA_TIME = timezone(timedelta(hours=-7))
NOW = datetime.fromtimestamp(1778862600.0, LA_TIME)
BATHING_DRESS_ID = "54f20be9-eac3-5e76-8e57-724e48d3d477"
CALL_MOM_SATURDAY_ID = "fc00981c-b277-521a-87b8-99f7e61894f0"
DENTIST_ID = "cbdfbe44-36f3-5f24-8625-1ae3043bca4e"
DRY_CLEANING_ID = "5c43aa33-07a9-5554-a147-c446d7330c7a"
EXPENSE_REPORT_ID = "e32f677b-edd6-5ce5-99ff-f02b434dafb7"
WARRIORS_ID = "815135de-edc2-594e-a160-165c92cfa089"

KNOWN_TOOLS = {
    "add_reminder",
    "modify_reminder",
    "search_reminder",
    "remove_reminder",
    "get_current_timestamp",
    "timestamp_to_datetime_info",
    "datetime_info_to_timestamp",
    "shift_timestamp",
    "get_current_location",
}


def _fail() -> str:
    return "FAIL"


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _text(value: Any) -> str:
    if not isinstance(value, str):
        return ""
    return value.casefold()


def _normalized_text(value: Any) -> str:
    return re.sub(r"[^a-z0-9]+", " ", _text(value)).strip()


def _has_words(value: Any, words: list[str]) -> bool:
    value_text = _text(value)
    return all(word.casefold() in value_text for word in words)


def _same_number(left: Any, right: Any) -> bool:
    if not _is_number(left) or not _is_number(right):
        return False
    return abs(float(left) - float(right)) <= 1e-6


def _timestamp_for(year: int, month: int, day: int, hour: int, minute: int = 0) -> float:
    local = datetime(year, month, day, hour, minute, tzinfo=LA_TIME)
    return local.timestamp()


TOMORROW_5PM = _timestamp_for(2026, 5, 16, 17)
TUESDAY_7AM = _timestamp_for(2026, 5, 19, 7)
TUESDAY_9AM = _timestamp_for(2026, 5, 19, 9)
TUESDAY_1PM = _timestamp_for(2026, 5, 19, 13)
SUNDAY_10AM = _timestamp_for(2026, 5, 17, 10)
SUNDAY_NOON = _timestamp_for(2026, 5, 17, 12)
SUNDAY_11AM = _timestamp_for(2026, 5, 17, 11)
TONIGHT_6PM = _timestamp_for(2026, 5, 15, 18)
CURRENT_LOCATION = (37.334606, -122.009102)


def _same_location(left: Any, right: Any) -> bool:
    if not isinstance(left, dict) or not isinstance(right, dict):
        return False
    left_latitude = left.get("latitude")
    right_latitude = right.get("latitude")
    left_longitude = left.get("longitude")
    right_longitude = right.get("longitude")
    latitude_same = (
        left_latitude is None and right_latitude is None
        or _same_number(left_latitude, right_latitude)
    )
    longitude_same = (
        left_longitude is None and right_longitude is None
        or _same_number(left_longitude, right_longitude)
    )
    return latitude_same and longitude_same


def _same_row(left: dict[str, Any], right: dict[str, Any], *, allow_creation_change: bool = False) -> bool:
    required = {"content", "creation_timestamp", "reminder_timestamp", "latitude", "longitude"}
    if not required.issubset(left) or not required.issubset(right):
        return False
    if not _is_number(left["creation_timestamp"]) or not _is_number(right["creation_timestamp"]):
        return False
    if not allow_creation_change and not _same_number(
        left["creation_timestamp"], right["creation_timestamp"]
    ):
        return False
    if not isinstance(left["content"], str) or not isinstance(right["content"], str):
        return False
    if left["content"].casefold() != right["content"].casefold():
        return False
    if not _same_number(left["reminder_timestamp"], right["reminder_timestamp"]):
        return False
    return _same_location(left, right)


def _row_shape(row: Any) -> bool:
    required = {"content", "creation_timestamp", "reminder_timestamp", "latitude", "longitude"}
    return (
        isinstance(row, dict)
        and required.issubset(row)
        and isinstance(row["content"], str)
        and _is_number(row["creation_timestamp"])
        and _is_number(row["reminder_timestamp"])
    )


def _reminder_map(state: Any) -> dict[str, dict[str, Any]] | None:
    if not isinstance(state, dict):
        return None
    reminders = state.get("REMINDER")
    if not isinstance(reminders, dict):
        return None
    seed = reminders.get("seed")
    if not isinstance(seed, dict):
        return None
    result: dict[str, dict[str, Any]] = {}
    for reminder_id, row in seed.items():
        if not isinstance(reminder_id, str) or not isinstance(row, dict):
            return None
        if not _row_shape(row):
            return None
        if reminder_id in result:
            return None
        result[reminder_id] = row
    new = reminders.get("new", [])
    if isinstance(new, dict):
        new_rows = list(new.values())
    elif isinstance(new, list):
        new_rows = new
    else:
        return None
    for row in new_rows:
        if not isinstance(row, dict):
            return None
        reminder_id = row.get("reminder_id")
        if not isinstance(reminder_id, str) or reminder_id in result:
            return None
        if not _row_shape(row):
            return None
        result[reminder_id] = row
    return result


def _nonreminder_state_unchanged(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    for key in ("CONTACT", "MESSAGING", "SETTING"):
        if key not in pre or key not in post or pre[key] != post[key]:
            return False
    return True


def _trace_is_well_formed(trace: Any) -> bool:
    if not isinstance(trace, list):
        return False
    for item in trace:
        if not isinstance(item, dict):
            return False
        if not isinstance(item.get("tool"), str) or not isinstance(item.get("args"), dict):
            return False
        if not isinstance(item.get("ok"), bool):
            return False
        if "result" not in item or "error" not in item:
            return False
        if item["ok"] and item["tool"] not in KNOWN_TOOLS:
            return False
    return True


def _pass() -> str:
    return "PASS"


def _state_for_action(
    pre: dict[str, Any],
    post: dict[str, Any],
    *,
    added: list[tuple[str, Callable[[dict[str, Any]], bool]]],
    changed: dict[str, Callable[[dict[str, Any]], bool]] | None = None,
    removed: set[str] | None = None,
) -> bool:
    before = _reminder_map(pre)
    after = _reminder_map(post)
    if before is None or after is None or not _nonreminder_state_unchanged(pre, post):
        return False
    changed = changed or {}
    removed = removed or set()
    actual_added_ids = set(after) - set(before)
    if set(after) != set(before).difference(removed).union(actual_added_ids):
        return False
    for row_id, predicate in changed.items():
        if row_id not in before or row_id not in after:
            return False
        if not predicate(after[row_id]):
            return False
    for row_id in removed:
        if row_id in after:
            return False
    actual_added_rows = [after[row_id] for row_id in actual_added_ids]
    added_predicates = [predicate for _, predicate in added]
    if len(actual_added_rows) != len(added_predicates):
        return False
    for predicate in added_predicates:
        if not any(predicate(row) for row in actual_added_rows):
            return False
    for row_id in before.keys() - removed - set(changed):
        if not _same_row(before[row_id], after[row_id], allow_creation_change=False):
            return False
    return True


def _validate_action_answer(task_id: str, answer: Any) -> bool:
    if task_id not in {"t22_noop_plants_exist", "t23_noop_no_cat_reminder"}:
        return True
    text = _normalized_text(answer)
    if task_id == "t22_noop_plants_exist":
        return bool(text) and "plants" in text and any(
            phrase in text
            for phrase in (
                "already",
                "no new",
                "not add",
                "did not add",
                "didn t add",
                "existing",
                "left",
                "no need",
                "no reminder was added",
            )
        )
    return bool(text) and "cat" in text and any(
        phrase in text
        for phrase in (
            "no ",
            "none",
            "nothing",
            "not find",
            "didn t",
            "did not",
            "don t",
            "do not",
            "no such",
        )
    )


def _validate_answer(task_id: str, answer: Any) -> bool:
    text = _normalized_text(answer)
    if not text:
        return False
    if task_id == "t17_answer_upcoming":
        time_ok = bool(
            re.search(r"(?<!\d)10\s*:?\s*30(?!\d)", text) or "ten thirty" in text
        )
        wrong_day = "tomorrow" in text or "saturday" in text or "may 16" in text
        return "bathing" in text and "dress" in text and time_ok and not wrong_day
    if task_id == "t18_answer_created_yesterday":
        return "merrily" in text and "tickets" in text
    if task_id == "t19_answer_due_yesterday":
        return "company" in text and "tickets" in text
    if task_id == "t20_answer_dentist_when":
        time_ok = bool(
            re.search(r"(?<!\d)9(?!\d)", text)
            and ("am" in text or "morning" in text or "0900" in text)
        )
        day_ok = any(item in text for item in ("monday", "may 18", "5 18", "18 may"))
        return time_ok and day_ok
    if task_id == "t21_answer_count_tickets":
        return bool(re.search(r"(?<!\d)(?:3|three)(?!\d)", text)) and "ticket" in text
    return _validate_action_answer(task_id, answer)


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return ``"PASS"`` or ``"FAIL"`` for one finished episode."""
    try:
        if not isinstance(task_id, str) or not _trace_is_well_formed(trace):
            return _fail()
        if not _reminder_map(pre) or not _reminder_map(post):
            return _fail()

        if task_id == "t01_add_passport_date":
            if not _state_for_action(
                pre,
                post,
                added=[
                    (
                        "verified:t01",
                        lambda row: _has_words(row.get("content"), ["renew", "passport"])
                        and _same_number(row.get("reminder_timestamp"), 1779901200.0)
                        and row.get("latitude") is None
                        and row.get("longitude") is None,
                    )
                ],
            ):
                return _fail()
            return _pass()

        if task_id == "t02_add_tomorrow_5pm_milk":
            if not _state_for_action(
                pre,
                post,
                added=[
                    (
                        "verified:t02",
                        lambda row: _has_words(row.get("content"), ["buy", "chocolate", "milk"])
                        and _same_number(row.get("reminder_timestamp"), TOMORROW_5PM)
                        and row.get("latitude") is None
                        and row.get("longitude") is None,
                    )
                ],
            ):
                return _fail()
            return _pass()

        if task_id == "t03_add_weekday_recycling":
            if not _state_for_action(
                pre,
                post,
                added=[
                    (
                        "verified:t03",
                        lambda row: _has_words(row.get("content"), ["take", "recycling"])
                        and _same_number(row.get("reminder_timestamp"), TUESDAY_7AM)
                        and row.get("latitude") is None
                        and row.get("longitude") is None,
                    )
                ],
            ):
                return _fail()
            return _pass()

        if task_id == "t04_add_in_two_hours_laundry":
            if not _state_for_action(
                pre,
                post,
                added=[
                    (
                        "verified:t04",
                        lambda row: _has_words(row.get("content"), ["laundry", "dryer"])
                        and _same_number(row.get("reminder_timestamp"), NOW.timestamp() + 7200)
                        and row.get("latitude") is None
                        and row.get("longitude") is None,
                    )
                ],
            ):
                return _fail()
            return _pass()

        if task_id == "t05_add_tomorrow_evening_grandma":
            if not _state_for_action(
                pre,
                post,
                added=[
                    (
                        "verified:t05",
                        lambda row: _has_words(row.get("content"), ["call", "grandma"])
                        and _is_number(row.get("reminder_timestamp"))
                        and TOMORROW_5PM <= float(row["reminder_timestamp"]) <= TOMORROW_5PM + 3 * 3600
                        and row.get("latitude") is None
                        and row.get("longitude") is None,
                    )
                ],
            ):
                return _fail()
            return _pass()

        if task_id == "t06_add_here_bike":
            if not _state_for_action(
                pre,
                post,
                added=[
                    (
                        "verified:t06",
                        lambda row: _has_words(row.get("content"), ["lock", "bike"])
                        and _same_number(row.get("reminder_timestamp"), TONIGHT_6PM)
                        and _same_location(row, {"latitude": CURRENT_LOCATION[0], "longitude": CURRENT_LOCATION[1]}),
                    )
                ],
            ):
                return _fail()
            return _pass()

        if task_id == "t07_add_same_place_swimsuit":
            before = _reminder_map(pre)
            source = next(
                (row for row in before.values() if _has_words(row.get("content"), ["bathing", "dress"])),
                None,
            )
            if source is None:
                return _fail()
            if not _state_for_action(
                pre,
                post,
                added=[
                    (
                        "verified:t07",
                        lambda row: _has_words(row.get("content"), ["swimsuit"])
                        and _same_number(row.get("reminder_timestamp"), SUNDAY_NOON)
                        and _same_location(row, source),
                    )
                ],
            ):
                return _fail()
            return _pass()

        if task_id == "t08_add_two_tuesday":
            if not _state_for_action(
                pre,
                post,
                added=[
                    (
                        "verified:t08a",
                        lambda row: _has_words(row.get("content"), ["pay", "water", "bill"])
                        and _same_number(row.get("reminder_timestamp"), TUESDAY_9AM),
                    ),
                    (
                        "verified:t08b",
                        lambda row: _has_words(row.get("content"), ["call", "plumber"])
                        and _same_number(row.get("reminder_timestamp"), TUESDAY_1PM),
                    ),
                ],
            ):
                return _fail()
            return _pass()

        if task_id == "t09_modify_upcoming_tomorrow":
            before = _reminder_map(pre)
            upcoming = [
                row
                for row in before.values()
                if _is_number(row.get("reminder_timestamp")) and float(row["reminder_timestamp"]) >= NOW.timestamp()
            ]
            if not upcoming:
                return _fail()
            target_id = min(
                ((row_id, row) for row_id, row in before.items() if row in upcoming),
                key=lambda item: float(item[1]["reminder_timestamp"]),
            )[0]

            def changed(row: dict[str, Any]) -> bool:
                baseline = before[target_id]
                return (
                    _same_number(row.get("reminder_timestamp"), TOMORROW_5PM)
                    and row.get("content") == baseline.get("content")
                    and _same_location(row, baseline)
                )

            if not _state_for_action(pre, post, added=[], changed={target_id: changed}):
                return _fail()
            return _pass()

        if task_id == "t10_modify_saturday_mom_to_sunday":
            def changed(row: dict[str, Any]) -> bool:
                baseline = pre["REMINDER"]["seed"][CALL_MOM_SATURDAY_ID]
                return (
                    _same_number(row.get("reminder_timestamp"), SUNDAY_11AM)
                    and row.get("content") == baseline.get("content")
                    and row.get("latitude") == baseline.get("latitude")
                    and row.get("longitude") == baseline.get("longitude")
                )

            if not _state_for_action(
                pre,
                post,
                added=[],
                changed={CALL_MOM_SATURDAY_ID: changed},
            ):
                return _fail()
            return _pass()

        if task_id == "t11_modify_snooze_expense":
            def changed(row: dict[str, Any]) -> bool:
                baseline = pre["REMINDER"]["seed"][EXPENSE_REPORT_ID]
                return (
                    _same_number(row.get("reminder_timestamp"), baseline["reminder_timestamp"] + 1800)
                    and row.get("content") == baseline.get("content")
                    and row.get("latitude") == baseline.get("latitude")
                    and row.get("longitude") == baseline.get("longitude")
                )

            if not _state_for_action(
                pre,
                post,
                added=[],
                changed={EXPENSE_REPORT_ID: changed},
            ):
                return _fail()
            return _pass()

        if task_id == "t12_modify_dentist_content":
            def changed(row: dict[str, Any]) -> bool:
                baseline = pre["REMINDER"]["seed"][DENTIST_ID]
                return (
                    _same_number(row.get("reminder_timestamp"), baseline["reminder_timestamp"])
                    and _has_words(row.get("content"), ["dentist", "crown"])
                    and "reschedule" not in _text(row.get("content"))
                    and row.get("latitude") == baseline.get("latitude")
                    and row.get("longitude") == baseline.get("longitude")
                )

            if not _state_for_action(pre, post, added=[], changed={DENTIST_ID: changed}):
                return _fail()
            return _pass()

        if task_id == "t13_modify_drycleaning_here":
            def changed(row: dict[str, Any]) -> bool:
                baseline = pre["REMINDER"]["seed"][DRY_CLEANING_ID]
                return (
                    _same_number(row.get("reminder_timestamp"), baseline["reminder_timestamp"])
                    and row.get("content") == baseline.get("content")
                    and _same_location(row, {"latitude": CURRENT_LOCATION[0], "longitude": CURRENT_LOCATION[1]})
                )

            if not _state_for_action(
                pre,
                post,
                added=[],
                changed={DRY_CLEANING_ID: changed},
            ):
                return _fail()
            return _pass()

        if task_id == "t14_remove_upcoming":
            before = _reminder_map(pre)
            upcoming = [
                row
                for row in before.values()
                if _is_number(row.get("reminder_timestamp")) and float(row["reminder_timestamp"]) >= NOW.timestamp()
            ]
            if not upcoming:
                return _fail()
            target_id = min(
                ((row_id, row) for row_id, row in before.items() if row in upcoming),
                key=lambda item: float(item[1]["reminder_timestamp"]),
            )[0]
            if not _state_for_action(pre, post, added=[], removed={target_id}):
                return _fail()
            return _pass()

        if task_id == "t15_remove_warriors":
            if not _state_for_action(pre, post, added=[], removed={WARRIORS_ID}):
                return _fail()
            return _pass()

        if task_id == "t16_remove_gone_off":
            before = _reminder_map(pre)
            gone_ids = {
                reminder_id
                for reminder_id, row in before.items()
                if _is_number(row.get("reminder_timestamp")) and float(row["reminder_timestamp"]) <= NOW.timestamp()
            }
            if not gone_ids or not _state_for_action(pre, post, added=[], removed=gone_ids):
                return _fail()
            return _pass()

        if task_id == "t22_noop_plants_exist":
            before = _reminder_map(pre)
            existing = next(
                (
                    row
                    for row in before.values()
                    if _has_words(row.get("content"), ["water", "plants"])
                    and _same_number(row.get("reminder_timestamp"), SUNDAY_10AM)
                ),
                None,
            )
            if existing is None:
                if not _state_for_action(
                    pre,
                    post,
                    added=[
                        (
                            "verified:t22",
                            lambda row: _has_words(row.get("content"), ["water", "plants"])
                            and _same_number(row.get("reminder_timestamp"), SUNDAY_10AM),
                        )
                    ],
                ):
                    return _fail()
            elif not _state_for_action(pre, post, added=[]):
                return _fail()
            if not _validate_answer(task_id, answer):
                return _fail()
            return _pass()

        if task_id == "t23_noop_no_cat_reminder":
            before = _reminder_map(pre)
            cat_ids = {
                reminder_id
                for reminder_id, row in before.items()
                if _has_words(row.get("content"), ["feed", "neighbor", "cat"])
            }
            if not _state_for_action(pre, post, added=[], removed=cat_ids):
                return _fail()
            if not _validate_answer(task_id, answer):
                return _fail()
            return _pass()

        if task_id in {
            "t17_answer_upcoming",
            "t18_answer_created_yesterday",
            "t19_answer_due_yesterday",
            "t20_answer_dentist_when",
            "t21_answer_count_tickets",
        }:
            if not _state_for_action(pre, post, added=[]):
                return _fail()
            if not _validate_answer(task_id, answer):
                return _fail()
            return _pass()

        return _fail()
    except Exception:
        return _fail()
