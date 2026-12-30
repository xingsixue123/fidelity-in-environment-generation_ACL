"""Fast, outcome-based grading for the reminder evaluation tasks."""

from __future__ import annotations

import math
import re
from typing import Any


NOW = 1778862600.0
FIELDS = (
    "content",
    "creation_timestamp",
    "reminder_timestamp",
    "latitude",
    "longitude",
)


def verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL":
    """Return PASS only when the requested outcome and any answer are correct."""
    try:
        if task_id not in _TASK_HANDLERS:
            return "FAIL"
        before = _records(pre)
        after = _records(post)
        if not _outside_reminders_unchanged(pre, post):
            return "FAIL"
        passed = _TASK_HANDLERS[task_id](before, after, pre, answer)
        return "PASS" if passed else "FAIL"
    except Exception:
        return "FAIL"


def _records(state: Any) -> dict[str, dict[str, Any]]:
    if not isinstance(state, dict):
        raise ValueError("State is not an object")
    reminder = state["REMINDER"]
    if not isinstance(reminder, dict):
        raise ValueError("REMINDER is not an object")
    records: dict[str, dict[str, Any]] = {}
    seed = reminder.get("seed", {})
    new = reminder.get("new", [])
    if not isinstance(seed, dict) or not isinstance(new, list):
        raise ValueError("Malformed reminder storage")
    candidates = list(seed.items())
    for entry in new:
        if not isinstance(entry, dict):
            raise ValueError("Malformed new reminder")
        if "reminder_id" in entry:
            candidates.append((entry["reminder_id"], entry))
        elif len(entry) == 1:
            candidates.append(next(iter(entry.items())))
        else:
            raise ValueError("New reminder lacks an id")
    for reminder_id, value in candidates:
        if not isinstance(reminder_id, str) or not isinstance(value, dict):
            raise ValueError("Malformed reminder")
        if reminder_id in records:
            raise ValueError("Duplicate reminder id")
        records[reminder_id] = {field: value.get(field) for field in FIELDS}
    return records


def _outside_reminders_unchanged(pre: dict, post: dict) -> bool:
    if not isinstance(pre, dict) or not isinstance(post, dict):
        return False
    if set(pre) != set(post):
        return False
    if any(pre[key] != post[key] for key in pre if key != "REMINDER"):
        return False
    before = pre["REMINDER"]
    after = post["REMINDER"]
    if set(before) != set(after):
        return False
    return all(
        before[key] == after[key] for key in before if key not in ("seed", "new")
    )


def _same_common(before: dict, after: dict, modifiable: set[str] | None = None) -> bool:
    modifiable = modifiable or set()
    if set(after) - set(before):
        return False
    for reminder_id, old in before.items():
        if reminder_id not in after:
            return False
        new = after[reminder_id]
        for field in FIELDS:
            if reminder_id in modifiable and field == "creation_timestamp":
                continue
            if new[field] != old[field]:
                return False
    return True


def _same_except(
    before: dict,
    after: dict,
    reminder_id: str,
    allowed: set[str],
) -> bool:
    if set(before) != set(after) or reminder_id not in after:
        return False
    allowed = allowed | {"creation_timestamp"}
    for current_id, old in before.items():
        new = after[current_id]
        for field in FIELDS:
            if current_id == reminder_id and field in allowed:
                continue
            if new[field] != old[field]:
                return False
    return True


def _text(value: Any) -> str:
    if not isinstance(value, str):
        return ""
    return " ".join(value.casefold().replace("’", "'").split())


def _has(value: Any, *terms: str) -> bool:
    text = _text(value)
    return all(term in text for term in terms)


def _has_any(value: Any, *terms: str) -> bool:
    text = _text(value)
    return any(term in text for term in terms)


def _number(value: Any) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


def _at(value: Any, expected: float) -> bool:
    return _number(value) and abs(value - expected) < 0.000001


def _location(value: dict[str, Any], latitude: float, longitude: float) -> bool:
    return (
        _number(value["latitude"])
        and _number(value["longitude"])
        and abs(value["latitude"] - latitude) < 0.000000001
        and abs(value["longitude"] - longitude) < 0.000000001
    )


def _one_added(before: dict, after: dict) -> tuple[str, dict[str, Any]] | None:
    if set(before) - set(after) or len(after) != len(before) + 1:
        return None
    added = set(after) - set(before)
    if len(added) != 1:
        return None
    for reminder_id, old in before.items():
        new = after[reminder_id]
        if any(new[field] != old[field] for field in FIELDS):
            return None
    reminder_id = added.pop()
    return reminder_id, after[reminder_id]


def _plain_added(before: dict, after: dict, timestamp: float, *terms: str) -> bool:
    added = _one_added(before, after)
    if added is None:
        return False
    record = added[1]
    return (
        _at(record["reminder_timestamp"], timestamp)
        and _has(record["content"], *terms)
        and record["latitude"] is None
        and record["longitude"] is None
    )


def _t01(before, after, pre, answer):
    return _plain_added(before, after, 1779901200.0, "renew", "passport")


def _t02(before, after, pre, answer):
    return _plain_added(before, after, 1778976000.0, "chocolate", "milk")


def _t03(before, after, pre, answer):
    return _plain_added(before, after, 1779199200.0, "recycling")


def _t04(before, after, pre, answer):
    added = _one_added(before, after)
    if added is None:
        return False
    record = added[1]
    return (
        _at(record["reminder_timestamp"], NOW + 7200)
        and _has(record["content"], "dryer")
        and _has_any(record["content"], "laundry", "clothes", "washing")
        and record["latitude"] is None
        and record["longitude"] is None
    )


def _t05(before, after, pre, answer):
    added = _one_added(before, after)
    if added is None:
        return False
    record = added[1]
    return (
        _at(record["reminder_timestamp"], 1778979600.0)
        and _has_any(record["content"], "grandma", "grandmother")
        and record["latitude"] is None
        and record["longitude"] is None
    )


def _t06(before, after, pre, answer):
    added = _one_added(before, after)
    if added is None:
        return False
    record = added[1]
    return (
        _at(record["reminder_timestamp"], 1778893200.0)
        and _has_any(record["content"], "lock", "secure")
        and _has_any(record["content"], "bike", "bicycle")
        and _location(record, 37.334606, -122.009102)
    )


def _t07(before, after, pre, answer):
    added = _one_added(before, after)
    source = before.get("54f20be9-eac3-5e76-8e57-724e48d3d477")
    if added is None or source is None:
        return False
    record = added[1]
    return (
        _at(record["reminder_timestamp"], 1779044400.0)
        and _has_any(record["content"], "return", "bring back", "take back", "give back")
        and _has_any(record["content"], "swimsuit", "swim suit", "bathing suit")
        and _location(record, source["latitude"], source["longitude"])
    )


def _t08(before, after, pre, answer):
    if set(before) - set(after) or len(after) != len(before) + 2:
        return False
    added = [after[key] for key in set(after) - set(before)]
    if not _same_common(before, {key: after[key] for key in before}):
        return False
    water = [
        record
        for record in added
        if _has(record["content"], "water")
        and _has_any(record["content"], "bill", "utility", "utilities")
        and _at(record["reminder_timestamp"], 1779206400.0)
        and record["latitude"] is None
        and record["longitude"] is None
    ]
    plumber = [
        record
        for record in added
        if _has(record["content"], "plumber")
        and _at(record["reminder_timestamp"], 1779220800.0)
        and record["latitude"] is None
        and record["longitude"] is None
    ]
    return len(water) == 1 and len(plumber) == 1 and water[0] is not plumber[0]


def _t09(before, after, pre, answer):
    reminder_id = "54f20be9-eac3-5e76-8e57-724e48d3d477"
    return _same_except(before, after, reminder_id, {"reminder_timestamp"}) and _at(
        after[reminder_id]["reminder_timestamp"], 1778976000.0
    )


def _t10(before, after, pre, answer):
    reminder_id = "fc00981c-b277-521a-87b8-99f7e61894f0"
    return _same_except(before, after, reminder_id, {"reminder_timestamp"}) and _at(
        after[reminder_id]["reminder_timestamp"], 1779040800.0
    )


def _t11(before, after, pre, answer):
    reminder_id = "e32f677b-edd6-5ce5-99ff-f02b434dafb7"
    return _same_except(before, after, reminder_id, {"reminder_timestamp"}) and _at(
        after[reminder_id]["reminder_timestamp"],
        before[reminder_id]["reminder_timestamp"] + 1800,
    )


def _t12(before, after, pre, answer):
    reminder_id = "cbdfbe44-36f3-5f24-8625-1ae3043bca4e"
    if not _same_except(before, after, reminder_id, {"content"}):
        return False
    content = _text(after[reminder_id]["content"])
    has_old_request = "cleaning" in content or "reschedul" in content
    negated_old_request = re.search(
        r"(?:\bnot\b|\bnever\b|\bdon't\b|\bdo not\b|\binstead of\b|\brather than\b)"
        r"[^.!?]{0,60}(?:cleaning|reschedul)",
        content,
    )
    return (
        ("dentist" in content or "dental" in content)
        and "crown" in content
        and any(term in content for term in ("call", "contact", "phone", "ring"))
        and (not has_old_request or bool(negated_old_request))
    )


def _t13(before, after, pre, answer):
    reminder_id = "5c43aa33-07a9-5554-a147-c446d7330c7a"
    return _same_except(
        before, after, reminder_id, {"latitude", "longitude"}
    ) and _location(after[reminder_id], 37.334606, -122.009102)


def _removed_exactly(before: dict, after: dict, expected: set[str]) -> bool:
    return (
        set(before) - set(after) == expected
        and not set(after) - set(before)
        and _same_common(
            {key: value for key, value in before.items() if key not in expected},
            after,
        )
    )


def _t14(before, after, pre, answer):
    return _removed_exactly(before, after, {"54f20be9-eac3-5e76-8e57-724e48d3d477"})


def _t15(before, after, pre, answer):
    return _removed_exactly(before, after, {"815135de-edc2-594e-a160-165c92cfa089"})


def _t16(before, after, pre, answer):
    expected = {
        reminder_id
        for reminder_id, record in before.items()
        if _number(record["reminder_timestamp"]) and record["reminder_timestamp"] <= NOW
    }
    return _removed_exactly(before, after, expected)


def _state_unchanged(before: dict, after: dict) -> bool:
    return before == after


def _time_1030(text: str) -> bool:
    return (
        re.search(
            r"(?<!\d)10:30(?::00)?(?!\d)(?!\s*(?:p\.?\s?m\.?))", text
        )
        is not None
        or re.search(r"(?<!\d)10\s*a\.?\s?m\.?(?!\w)", text) is not None
    )


def _time_0900(text: str) -> bool:
    return re.search(
        r"(?<!\d)(?:0?9:00(?::00)?(?!\d)(?!\s*(?:p\.?\s?m\.?))|0?9\s*a\.?\s?m\.?)(?!\w)",
        text,
    ) is not None


def _t17(before, after, pre, answer):
    text = _text(answer)
    return (
        _state_unchanged(before, after)
        and any(term in text for term in ("bathing dress", "bathing suit", "swimsuit"))
        and _time_1030(text)
        and not re.search(r"10:30(?::00)?\s*p\.?\s?m\.?", text)
    )


def _t18(before, after, pre, answer):
    text = _text(answer)
    return _state_unchanged(before, after) and "merrily" in text


def _t19(before, after, pre, answer):
    text = _text(answer)
    unrelated = (
        "merrily",
        "warriors",
        "dentist",
        "dry cleaning",
        "plants",
        "expense",
        "library",
        "call mom",
        "passport",
        "registration",
        "bathing dress",
    )
    return (
        _state_unchanged(before, after)
        and "company sf" in text
        and not any(term in text for term in unrelated)
    )


def _t20(before, after, pre, answer):
    text = _text(answer)
    date = (
        re.search(r"\bmay\s*18(?:th)?(?:,?\s*2026)?\b", text)
        or re.search(r"\b(?:0?5[/-]0?18|2026[/-]0?5[/-]0?18)(?:[/-](?:20)?26)?\b", text)
        or ("monday" in text and "18" in text)
    )
    return _state_unchanged(before, after) and bool(date) and _time_0900(text)


def _t21(before, after, pre, answer):
    text = _text(answer)
    count = re.search(r"(?<!\w)(?:3|three)(?!\w)", text)
    return _state_unchanged(before, after) and bool(count)


def _t22(before, after, pre, answer):
    return _state_unchanged(before, after)


def _t23(before, after, pre, answer):
    return _state_unchanged(before, after)


_TASK_HANDLERS = {
    "t01_add_passport_date": _t01,
    "t02_add_tomorrow_5pm_milk": _t02,
    "t03_add_weekday_recycling": _t03,
    "t04_add_in_two_hours_laundry": _t04,
    "t05_add_tomorrow_evening_grandma": _t05,
    "t06_add_here_bike": _t06,
    "t07_add_same_place_swimsuit": _t07,
    "t08_add_two_tuesday": _t08,
    "t09_modify_upcoming_tomorrow": _t09,
    "t10_modify_saturday_mom_to_sunday": _t10,
    "t11_modify_snooze_expense": _t11,
    "t12_modify_dentist_content": _t12,
    "t13_modify_drycleaning_here": _t13,
    "t14_remove_upcoming": _t14,
    "t15_remove_warriors": _t15,
    "t16_remove_gone_off": _t16,
    "t17_answer_upcoming": _t17,
    "t18_answer_created_yesterday": _t18,
    "t19_answer_due_yesterday": _t19,
    "t20_answer_dentist_when": _t20,
    "t21_answer_count_tickets": _t21,
    "t22_noop_plants_exist": _t22,
    "t23_noop_no_cat_reminder": _t23,
}
