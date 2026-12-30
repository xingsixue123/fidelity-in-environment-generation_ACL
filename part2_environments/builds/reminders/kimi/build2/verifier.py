"""Outcome verifier for the reminder tasks; performs no I/O."""

from __future__ import annotations

import re


NOW = 1778862600.0
EPSILON = 1e-6
CURRENT_LOCATION = (37.334606, -122.009102)
BATHING_DRESS_LOCATION = (37.3237926356735, -122.03961770355414)

UPCOMING_ID = "54f20be9-eac3-5e76-8e57-724e48d3d477"
SATURDAY_MOM_ID = "fc00981c-b277-521a-87b8-99f7e61894f0"
EXPENSE_ID = "e32f677b-edd6-5ce5-99ff-f02b434dafb7"
DENTIST_ID = "cbdfbe44-36f3-5f24-8625-1ae3043bca4e"
DRY_CLEANING_ID = "5c43aa33-07a9-5554-a147-c446d7330c7a"
WARRIORS_ID = "815135de-edc2-594e-a160-165c92cfa089"
GONE_OFF_IDS = {
    "61744ad0-ca0e-58b1-8892-e1978cc5b5e8",
    "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129",
    "da2b856e-9390-511f-bcbe-7005f72cbf5e",
}


def _text(value: object) -> str:
    return " ".join(str(value).casefold().split()) if isinstance(value, str) else ""


def _same_number(left: object, right: float) -> bool:
    return (
        isinstance(left, (int, float))
        and not isinstance(left, bool)
        and abs(left - right) <= EPSILON
    )


def _same_location(row: dict, location: tuple[float, float] | None) -> bool:
    if location is None:
        return row.get("latitude") is None and row.get("longitude") is None
    return (
        _same_number(row.get("latitude"), location[0])
        and _same_number(row.get("longitude"), location[1])
    )


def _reminders(state: object) -> dict[str, dict] | None:
    if not isinstance(state, dict) or not isinstance(state.get("REMINDER"), dict):
        return None
    database = state["REMINDER"]
    seed = database.get("seed")
    new = database.get("new")
    if not isinstance(seed, dict) or not isinstance(new, list):
        return None
    rows = {}
    for reminder_id, data in seed.items():
        if not isinstance(reminder_id, str) or not isinstance(data, dict):
            return None
        row = dict(data)
        row["reminder_id"] = reminder_id
        if reminder_id in rows:
            return None
        rows[reminder_id] = row
    for data in new:
        if not isinstance(data, dict) or not isinstance(data.get("reminder_id"), str):
            return None
        reminder_id = data["reminder_id"]
        if reminder_id in rows:
            return None
        rows[reminder_id] = dict(data)
    return rows


def _unchanged_elsewhere(pre: dict, post: dict) -> bool:
    if not all(pre.get(key) == post.get(key) for key in set(pre) | set(post) if key != "REMINDER"):
        return False
    before_database = pre["REMINDER"]
    after_database = post["REMINDER"]
    metadata_keys = (set(before_database) | set(after_database)) - {"seed", "new"}
    return all(before_database.get(key) == after_database.get(key) for key in metadata_keys)


def _contains(content: object, *groups: tuple[str, ...]) -> bool:
    text = _text(content)
    return all(any(variant in text for variant in group) for group in groups)


def _valid_new_reminder(
    row: dict,
    timestamp: float | None,
    content_groups: tuple[tuple[str, ...], ...],
    location: tuple[float, float] | None = None,
    timestamp_range: tuple[float, float] | None = None,
) -> bool:
    if not _contains(row.get("content"), *content_groups) or not _same_location(row, location):
        return False
    if not _same_number(row.get("creation_timestamp"), NOW):
        return False
    if timestamp is not None and not _same_number(row.get("reminder_timestamp"), timestamp):
        return False
    if timestamp_range is not None:
        value = row.get("reminder_timestamp")
        if not isinstance(value, (int, float)) or isinstance(value, bool):
            return False
        if not timestamp_range[0] <= value <= timestamp_range[1]:
            return False
    return True


def _check_additions(before: dict, after: dict, expectations: list[dict]) -> bool:
    added = set(after) - set(before)
    if set(before) - set(after) or len(added) != len(expectations):
        return False
    if any(after[key] != before[key] for key in before.keys() & after.keys()):
        return False
    remaining = [after[key] for key in added]
    for expectation in expectations:
        for index, row in enumerate(remaining):
            if _valid_new_reminder(row, **expectation):
                remaining.pop(index)
                break
        else:
            return False
    return not remaining


def _check_modification(
    before: dict,
    after: dict,
    reminder_id: str,
    changes: dict,
    content_predicate=None,
) -> bool:
    if set(before) != set(after) or reminder_id not in before:
        return False
    old = before[reminder_id]
    new = after[reminder_id]
    allowed = set(changes) | {"creation_timestamp"}
    if content_predicate is not None:
        allowed.add("content")
    for field in set(old) | set(new):
        if field not in allowed and old.get(field) != new.get(field):
            return False
    for field, expected in changes.items():
        actual = new.get(field)
        if isinstance(expected, float):
            if not _same_number(actual, expected):
                return False
        elif actual != expected:
            return False
    if content_predicate is not None and not content_predicate(new.get("content")):
        return False
    if not _same_number(new.get("creation_timestamp"), NOW):
        return False
    return all(after[key] == before[key] for key in before if key != reminder_id)


def _check_removals(before: dict, after: dict, removed_ids: set[str]) -> bool:
    return (
        not (set(after) - set(before))
        and set(before) - set(after) == removed_ids
        and all(after[key] == before[key] for key in before.keys() & after.keys())
    )


def _answer_text(answer: object) -> str:
    return _text(answer) if isinstance(answer, str) and answer.strip() else ""


def _answer_upcoming(answer: object) -> bool:
    text = _answer_text(answer)
    return bool(text) and (
        "bathing dress" in text
        or ("navy" in text and any(word in text for word in ("swimsuit", "swimwear", "bathing suit")))
    )


def _answer_created_yesterday(answer: object) -> bool:
    text = _answer_text(answer)
    return "merrily" in text and "ticket" in text


def _answer_due_yesterday(answer: object) -> bool:
    text = _answer_text(answer)
    if not ("company sf" in text and "ticket" in text):
        return False
    return not any(word in text for word in (
        "car registration", "call mom", "pay rent", "bathing dress", "dry cleaning",
        "library", "warriors", "merrily", "dentist", "plants", "expense",
    ))


def _answer_dentist_when(answer: object) -> bool:
    text = _answer_text(answer)
    if not text:
        return False
    if "1779120000" in text:
        return True
    has_date = bool(re.search(
        r"(?:\bmay\s+18(?:th)?\b|\b2026[-/]05[-/]18\b|\b05[-/]18(?:[-/]2026)?\b)",
        text,
    ))
    has_time = bool(re.search(
        r"(?:\b0?9(?::00(?::00)?)?\s*a\.?m\.?(?!\w)"
        r"|\b0?9:00(?::00)?\b"
        r"|\b0?9\s+(?:o['’]?clock\s+)?in the morning\b)",
        text,
    ))
    has_wrong_weekday = any(
        day in text for day in ("tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
    )
    return has_date and has_time and not has_wrong_weekday


def _answer_ticket_count(answer: object) -> bool:
    text = _answer_text(answer)
    return bool(re.search(r"\b3\b|\bthree\b", text))


def _verify(task_id: str, pre: dict, post: dict, answer: object) -> bool:
    before = _reminders(pre)
    after = _reminders(post)
    if before is None or after is None or not _unchanged_elsewhere(pre, post):
        return False

    if task_id in {
        "t17_answer_upcoming", "t18_answer_created_yesterday",
        "t19_answer_due_yesterday", "t20_answer_dentist_when",
        "t21_answer_count_tickets", "t22_noop_plants_exist", "t23_noop_no_cat_reminder",
    }:
        if before != after:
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
        return True

    if task_id.startswith(("t01", "t02", "t03", "t04", "t05", "t06", "t07", "t08")):
        expectations = {
            "t01_add_passport_date": [dict(
                timestamp=1779901200.0,
                content_groups=(("passport",), ("renew",)),
            )],
            "t02_add_tomorrow_5pm_milk": [dict(
                timestamp=1778976000.0,
                content_groups=(("chocolate",), ("milk",), ("buy", "get", "purchase", "pick up")),
            )],
            "t03_add_weekday_recycling": [dict(
                timestamp=1779199200.0,
                content_groups=(("recycling",), ("take", "put", "bring")),
            )],
            "t04_add_in_two_hours_laundry": [dict(
                timestamp=1778869800.0,
                content_groups=(("laundry",), ("dryer",)),
            )],
            "t05_add_tomorrow_evening_grandma": [dict(
                timestamp=None,
                timestamp_range=(1778972400.0, 1778986800.0),
                content_groups=(("grandma", "grandmother"), ("call", "phone", "ring")),
            )],
            "t06_add_here_bike": [dict(
                timestamp=1778893200.0,
                content_groups=(("bike", "bicycle"), ("lock", "secure")),
                location=CURRENT_LOCATION,
            )],
            "t07_add_same_place_swimsuit": [dict(
                timestamp=1779044400.0,
                content_groups=(("swimsuit", "swim suit", "bathing suit"), ("return", "bring back", "take back")),
                location=BATHING_DRESS_LOCATION,
            )],
            "t08_add_two_tuesday": [
                dict(
                    timestamp=1779206400.0,
                    content_groups=(("water",), ("bill",), ("pay",)),
                ),
                dict(
                    timestamp=1779220800.0,
                    content_groups=(("plumber",), ("call", "phone", "ring")),
                ),
            ],
        }
        return _check_additions(before, after, expectations[task_id])

    if task_id == "t09_modify_upcoming_tomorrow":
        return _check_modification(before, after, UPCOMING_ID, {"reminder_timestamp": 1778976000.0})
    if task_id == "t10_modify_saturday_mom_to_sunday":
        return _check_modification(before, after, SATURDAY_MOM_ID, {"reminder_timestamp": 1779040800.0})
    if task_id == "t11_modify_snooze_expense":
        return _check_modification(before, after, EXPENSE_ID, {"reminder_timestamp": 1778887800.0})
    if task_id == "t12_modify_dentist_content":
        return _check_modification(
            before, after, DENTIST_ID, {},
            content_predicate=lambda content: (
                _contains(content, ("crown",), ("call", "phone", "ring"))
                and (
                    not any(word in _text(content) for word in ("reschedul", "cleaning"))
                    or any(phrase in _text(content) for phrase in (
                        "not to reschedul", "not reschedul", "instead of reschedul",
                        "rather than reschedul", "no longer reschedul",
                        "not about the cleaning", "not the cleaning", "instead of the cleaning",
                    ))
                )
            ),
        )
    if task_id == "t13_modify_drycleaning_here":
        return _check_modification(
            before, after, DRY_CLEANING_ID,
            {"latitude": CURRENT_LOCATION[0], "longitude": CURRENT_LOCATION[1]},
        )
    if task_id == "t14_remove_upcoming":
        return _check_removals(before, after, {UPCOMING_ID})
    if task_id == "t15_remove_warriors":
        return _check_removals(before, after, {WARRIORS_ID})
    if task_id == "t16_remove_gone_off":
        return _check_removals(before, after, GONE_OFF_IDS)
    return False


def verify(task_id, pre, post, trace, answer) -> str:
    """Return PASS only for the requested final outcome and an accurate answer."""
    try:
        if not isinstance(task_id, str) or not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        if trace is not None and not isinstance(trace, list):
            return "FAIL"
        if answer is not None and not isinstance(answer, str):
            return "FAIL"
        return "PASS" if _verify(task_id, pre, post, answer) else "FAIL"
    except Exception:
        return "FAIL"
