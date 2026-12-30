"""Outcome grader for the reminder-phone environment.

``verify`` is deliberately total: it returns PASS/FAIL and never raises.
Only the pre/post state and the final answer text are consulted; the trace
parameter is accepted for interface compatibility.  No wall clock or network
access is used.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from datetime import date, datetime, timedelta, timezone

try:
    from zoneinfo import ZoneInfo

    TZ = ZoneInfo("America/Los_Angeles")
except Exception:  # pragma: no cover
    TZ = timezone(timedelta(hours=-7))

_FALLBACK_NOW = 1778862600.0
_TIME_TOLERANCE = 90.0
_COORD_TOLERANCE = 1e-4


# ---------------------------------------------------------------------------
# state helpers


def _is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _finite(value) -> bool:
    return _is_number(value) and math.isfinite(float(value))


def _norm(value) -> str:
    return " ".join(str(value or "").lower().split())


def _seed_items(state):
    reminder = (state or {}).get("REMINDER") or {}
    seed = reminder.get("seed") or {}
    if isinstance(seed, dict):
        for rid, row in seed.items():
            if isinstance(row, dict):
                yield str(rid), row
    elif isinstance(seed, list):
        for index, row in enumerate(seed):
            if isinstance(row, dict):
                rid = row.get("reminder_id", f"__seed_{index}")
                yield str(rid), row


def _new_items(state):
    reminder = (state or {}).get("REMINDER") or {}
    new = reminder.get("new") or []
    if isinstance(new, dict):
        for rid, row in new.items():
            if isinstance(row, dict):
                yield str(rid), row
    elif isinstance(new, list):
        for index, row in enumerate(new):
            if isinstance(row, dict):
                rid = row.get("reminder_id", f"__new_{index}")
                yield str(rid), row


def _iter_reminders(state):
    for rid, row in _seed_items(state):
        yield rid, row
    for rid, row in _new_items(state):
        yield rid, row


def _now(state) -> float:
    stamps = []
    for _, row in _iter_reminders(state):
        value = row.get("creation_timestamp")
        if _finite(value):
            stamps.append(float(value))
    for message in (state or {}).get("MESSAGING") or []:
        if isinstance(message, dict) and _finite(message.get("creation_timestamp")):
            stamps.append(float(message["creation_timestamp"]))
    if not stamps:
        return _FALLBACK_NOW
    return float(max(stamps) + 60.0)


def _content(row) -> str:
    return _norm(row.get("content"))


def _has(row, *words) -> bool:
    text = _content(row)
    return all(word in text for word in words)


def _has_any(row, *words) -> bool:
    text = _content(row)
    return any(word in text for word in words)


def _due(row):
    value = row.get("reminder_timestamp")
    return float(value) if _finite(value) else None


def _lat(row):
    value = row.get("latitude")
    return float(value) if _finite(value) else None


def _lon(row):
    value = row.get("longitude")
    return float(value) if _finite(value) else None


def _semantic(row):
    due = _due(row)
    lat = _lat(row)
    lon = _lon(row)
    return (
        _content(row),
        round(due) if due is not None else None,
        round(lat, 6) if lat is not None else None,
        round(lon, 6) if lon is not None else None,
    )


def _semantic_counter(state) -> Counter:
    return Counter(_semantic(row) for _, row in _iter_reminders(state))


def _rows(state):
    return [row for _, row in _iter_reminders(state)]


def _same_time(value, expected, tolerance=_TIME_TOLERANCE) -> bool:
    return value is not None and abs(float(value) - float(expected)) <= tolerance


def _same_point(row, latitude, longitude, tolerance=_COORD_TOLERANCE) -> bool:
    if latitude is None or longitude is None:
        return _lat(row) is None and _lon(row) is None
    return (
        _lat(row) is not None and _lon(row) is not None
        and abs(_lat(row) - float(latitude)) <= tolerance
        and abs(_lon(row) - float(longitude)) <= tolerance
    )


def _local(timestamp) -> datetime:
    return datetime.fromtimestamp(float(timestamp), TZ)


def _stamp(day: date, hour: int, minute: int = 0, second: int = 0) -> float:
    return datetime(day.year, day.month, day.day, hour, minute, second,
                    tzinfo=TZ).timestamp()


def _next_weekday(today: date, isoweekday: int) -> date:
    days = (isoweekday - today.isoweekday()) % 7
    if days == 0:
        days = 7
    return today + timedelta(days=days)


def _next_at(now: float, isoweekday: int, hour: int, minute: int = 0) -> float:
    """Nearest future occurrence of weekday+time, allowing today."""
    today = _local(now).date()
    days = (isoweekday - today.isoweekday()) % 7
    candidate = _stamp(today + timedelta(days=days), hour, minute)
    if candidate > now:
        return candidate
    return _stamp(today + timedelta(days=days + 7), hour, minute)


def _current_location(state):
    settings = (state or {}).get("SETTING") or []
    if not isinstance(settings, list) or not settings or not isinstance(settings[0], dict):
        return None, None
    setting = settings[0]
    if not setting.get("location_service"):
        return None, None
    return setting.get("latitude"), setting.get("longitude")


def _find_row(state, predicate):
    matches = [row for _, row in _iter_reminders(state) if predicate(row)]
    return matches[0] if matches else None


# ---------------------------------------------------------------------------
# reusable outcome checks


def _add_only(pre, post, expectations) -> bool:
    """Expect exactly the supplied new reminders and no other change."""
    pre_items = list(_iter_reminders(pre))
    post_items = list(_iter_reminders(post))
    if len(post_items) != len(pre_items) + len(expectations):
        return False
    pre_ids = {rid for rid, _ in pre_items}
    new_rows = [row for rid, row in post_items if rid not in pre_ids]
    if len(new_rows) != len(expectations):
        return False
    used = set()
    for predicate in expectations:
        match = None
        for index, row in enumerate(new_rows):
            if index not in used and predicate(row):
                match = index
                break
        if match is None:
            return False
        used.add(match)
    # Existing rows must be semantically untouched.
    existing_after = Counter()
    for rid, row in post_items:
        if rid in pre_ids:
            existing_after[_semantic(row)] += 1
    before = Counter(_semantic(row) for _, row in pre_items)
    return existing_after == before


def _modify_one(pre, post, pre_selector, post_selector, expected_pred) -> bool:
    pre_items = list(_iter_reminders(pre))
    post_items = list(_iter_reminders(post))
    if len(post_items) != len(pre_items):
        return False
    pre_targets = [row for _, row in pre_items if pre_selector(row)]
    if len(pre_targets) != 1:
        return False
    post_targets = [row for _, row in post_items if post_selector(row)]
    if len(post_targets) != 1:
        return False
    if not expected_pred(post_targets[0]):
        return False
    others_before = Counter(_semantic(row) for _, row in pre_items if not pre_selector(row))
    others_after = Counter(_semantic(row) for _, row in post_items if not post_selector(row))
    return others_before == others_after


def _remove_one(pre, post, selector) -> bool:
    pre_targets = [row for _, row in _iter_reminders(pre) if selector(row)]
    if len(pre_targets) != 1:
        return False
    expected = _semantic_counter(pre)
    expected[_semantic(pre_targets[0])] -= 1
    if expected[_semantic(pre_targets[0])] == 0:
        del expected[_semantic(pre_targets[0])]
    return _semantic_counter(post) == expected


def _unchanged(pre, post) -> bool:
    return _semantic_counter(pre) == _semantic_counter(post)


def _answer(value) -> str:
    return _norm(value) if isinstance(value, str) else ""


_NUMBER_WORDS = {
    0: "zero", 1: "one", 2: "two", 3: "three", 4: "four", 5: "five",
    6: "six", 7: "seven", 8: "eight", 9: "nine", 10: "ten",
    11: "eleven", 12: "twelve",
}


def _mentions_number(text: str, number: int) -> bool:
    if re.search(rf"(?<![0-9]){int(number)}(?![0-9])", text):
        return True
    word = _NUMBER_WORDS.get(int(number))
    return word is not None and re.search(rf"\b{word}\b", text) is not None


def _mentions_dentist_date(text: str) -> bool:
    date_patterns = [
        r"may\s*18", r"18(?:th)?\s*(?:of\s*)?may", r"\b5/18\b", r"\b05/18\b",
        r"2026-05-18", r"\b18th\b", r"\b(?:monday|mon)\b",
    ]
    time_patterns = [r"\b0?9\s*:\s*00", r"\b9\s*(?:am|a\.m\.)(?![a-z])",
                     r"\b9\s*o'?clock\b", r"\b9\s*in\s*the\s*morning\b",
                     r"\bat\s*9\b"]
    return (
        any(re.search(pattern, text) for pattern in date_patterns)
        and any(re.search(pattern, text) for pattern in time_patterns)
    )


# ---------------------------------------------------------------------------
# task checks: additions


def _t01(pre, post, trace, answer) -> bool:
    today = _local(_now(pre)).date()
    target = date(today.year, 5, 27)
    if target < today:
        target = date(today.year + 1, 5, 27)
    expected = _stamp(target, 10, 0)
    return _add_only(pre, post, [
        lambda row: _has(row, "passport")
        and _has_any(row, "renew", "renewal")
        and _same_time(_due(row), expected),
    ])


def _t02(pre, post, trace, answer) -> bool:
    tomorrow = _local(_now(pre)).date() + timedelta(days=1)
    expected = _stamp(tomorrow, 17, 0)
    return _add_only(pre, post, [
        lambda row: _has(row, "chocolate", "milk")
        and "drink" not in _content(row)
        and _same_time(_due(row), expected),
    ])


def _t03(pre, post, trace, answer) -> bool:
    expected = _next_at(_now(pre), 2, 7, 0)
    return _add_only(pre, post, [
        lambda row: _has(row, "recycl")
        and "buy" not in _content(row)
        and _same_time(_due(row), expected),
    ])


def _t04(pre, post, trace, answer) -> bool:
    expected = _now(pre) + 2 * 3600

    def is_laundry_move(row):
        text = _content(row)
        if "dryer" in text:
            return True
        moving = any(word in text for word in ("move", "transfer", "switch", "put"))
        clothing = any(word in text for word in ("laundry", "clothes", "wash"))
        return moving and clothing

    return _add_only(pre, post, [
        lambda row: is_laundry_move(row) and _same_time(_due(row), expected),
    ])


def _t05(pre, post, trace, answer) -> bool:
    tomorrow = _local(_now(pre)).date() + timedelta(days=1)
    start = _stamp(tomorrow, 17, 0)
    end = _stamp(tomorrow, 23, 0)

    def is_evening(row):
        due = _due(row)
        return due is not None and start <= due < end

    return _add_only(pre, post, [
        lambda row: _has_any(row, "grandma", "grandmother")
        and _has_any(row, "call", "phone")
        and is_evening(row),
    ])


def _t06(pre, post, trace, answer) -> bool:
    today = _local(_now(pre)).date()
    expected = _stamp(today, 18, 0)
    latitude, longitude = _current_location(pre)
    if latitude is None or longitude is None:
        return False
    return _add_only(pre, post, [
        lambda row: _has_any(row, "bike", "bicycle")
        and _has_any(row, "lock", "locked", "secure", "secured")
        and "buy" not in _content(row) and "purchase" not in _content(row)
        and _same_time(_due(row), expected)
        and _same_point(row, latitude, longitude),
    ])


def _t07(pre, post, trace, answer) -> bool:
    expected = _next_at(_now(pre), 7, 12, 0)
    bathing = _find_row(pre, lambda row: _has(row, "bathing", "dress"))
    if bathing is None:
        return False
    latitude, longitude = _lat(bathing), _lon(bathing)
    return _add_only(pre, post, [
        lambda row: _has_any(row, "swimsuit", "swim suit", "bathing suit",
                             "swimming suit", "swimwear")
        and _has(row, "return")
        and _same_time(_due(row), expected)
        and _same_point(row, latitude, longitude),
    ])


def _t08(pre, post, trace, answer) -> bool:
    water_bill = _next_at(_now(pre), 2, 9, 0)
    tuesday = _local(water_bill).date()
    plumber = _stamp(tuesday, 13, 0)
    return _add_only(pre, post, [
        lambda row: _has(row, "water", "bill") and _same_time(_due(row), water_bill),
        lambda row: _has(row, "plumber") and _same_time(_due(row), plumber),
    ])


# ---------------------------------------------------------------------------
# task checks: modifications


def _t09(pre, post, trace, answer) -> bool:
    now = _now(pre)
    future = [(rid, row) for rid, row in _iter_reminders(pre)
              if _due(row) is not None and _due(row) > now]
    if not future:
        return False
    _, target = min(future, key=lambda item: _due(item[1]))
    target_content = _content(target)
    key_words = [word for word in ("bathing", "dress", "navy") if word in target_content]
    tomorrow = _local(now).date() + timedelta(days=1)
    expected = _stamp(tomorrow, 17, 0)

    def selector(row):
        text = _content(row)
        if key_words:
            return sum(word in text for word in key_words) >= max(1, len(key_words) - 1)
        return text == target_content

    target_lat, target_lon = _lat(target), _lon(target)

    return _modify_one(
        pre, post, selector, selector,
        lambda row: _same_time(_due(row), expected)
        and _same_point(row, target_lat, target_lon),
    )


def _t10(pre, post, trace, answer) -> bool:
    today = _local(_now(pre)).date()
    saturday = today + timedelta(days=(6 - today.isoweekday()) % 7)
    sunday = saturday + timedelta(days=1)
    old_due = _stamp(saturday, 11, 0)
    new_due = _stamp(sunday, 11, 0)
    pre_items = list(_iter_reminders(pre))
    post_items = list(_iter_reminders(post))
    if len(pre_items) != len(post_items):
        return False

    def is_mom(row):
        text = _content(row)
        return ("mom" in text or "mother" in text or "mum" in text) and (
            "call" in text or "phone" in text
        )

    pre_moms = [row for _, row in pre_items if is_mom(row)]
    post_moms = [row for _, row in post_items if is_mom(row)]
    if len(pre_moms) != len(post_moms) or not pre_moms:
        return False
    pre_targets = [row for row in pre_moms if _same_time(_due(row), old_due)]
    if len(pre_targets) != 1:
        return False
    if any(_same_time(_due(row), old_due) for row in post_moms):
        return False
    post_targets = [row for row in post_moms if _same_time(_due(row), new_due)]
    if len(post_targets) != 1:
        return False
    if not _same_point(post_targets[0], _lat(pre_targets[0]), _lon(pre_targets[0])):
        return False

    before = sorted(round(_due(row)) for row in pre_moms if _due(row) is not None)
    after = sorted(round(_due(row)) for row in post_moms if _due(row) is not None)
    try:
        before.remove(round(old_due))
    except ValueError:
        return False
    before.append(round(new_due))
    before.sort()
    if before != after:
        return False

    other_moms_before = Counter(
        _semantic(row) for row in pre_moms if not _same_time(_due(row), old_due)
    )
    other_moms_after = Counter(
        _semantic(row) for row in post_moms if not _same_time(_due(row), new_due)
    )
    if other_moms_before != other_moms_after:
        return False

    others_before = Counter(_semantic(row) for _, row in pre_items if not is_mom(row))
    others_after = Counter(_semantic(row) for _, row in post_items if not is_mom(row))
    return others_before == others_after


def _t11(pre, post, trace, answer) -> bool:
    target = _find_row(pre, lambda row: _has(row, "expense"))
    if target is None or _due(target) is None:
        return False
    expected = _due(target) + 30 * 60
    target_lat, target_lon = _lat(target), _lon(target)

    def selector(row):
        return _has(row, "expense")

    return _modify_one(
        pre, post, selector, selector,
        lambda row: _same_time(_due(row), expected)
        and _same_point(row, target_lat, target_lon)
        and _has(row, "expense")
        and not any(word in _content(row)
                    for word in ("delete", "cancel", "remove", "dismiss")),
    )


def _t12(pre, post, trace, answer) -> bool:
    target = _find_row(pre, lambda row: _has(row, "dentist"))
    if target is None or _due(target) is None:
        return False
    target_due = _due(target)
    target_lat, target_lon = _lat(target), _lon(target)

    def pre_selector(row):
        return _has(row, "dentist")

    def post_selector(row):
        return _has(row, "crown")

    def expected_pred(row):
        text = _content(row)
        mentions_old = "reschedul" in text or "cleaning" in text
        negated_old = any(
            phrase in text
            for phrase in ("not ", "instead", "rather", "no longer", "don't",
                           "do not", "cancel", "stop")
        )
        return (
            "crown" in text
            and any(word in text for word in ("call", "phone", "contact"))
            and (not mentions_old or negated_old)
            and _same_time(_due(row), target_due)
            and _same_point(row, target_lat, target_lon)
        )

    return _modify_one(pre, post, pre_selector, post_selector, expected_pred)


def _t13(pre, post, trace, answer) -> bool:
    target = _find_row(pre, lambda row: "dry" in _content(row) and "clean" in _content(row))
    if target is None or _due(target) is None:
        return False
    target_due = _due(target)
    latitude, longitude = _current_location(pre)
    if latitude is None or longitude is None:
        return False

    def selector(row):
        text = _content(row)
        return "dry" in text and "clean" in text

    def expected_pred(row):
        return (
            _same_time(_due(row), target_due)
            and _same_point(row, latitude, longitude)
            and "dry" in _content(row) and "clean" in _content(row)
            and not any(word in _content(row)
                        for word in ("sell", "buy", "purchase", "machine"))
        )

    return _modify_one(pre, post, selector, selector, expected_pred)


# ---------------------------------------------------------------------------
# task checks: removals


def _t14(pre, post, trace, answer) -> bool:
    now = _now(pre)
    future = [row for _, row in _iter_reminders(pre)
              if _due(row) is not None and _due(row) > now]
    if not future:
        return False
    target = min(future, key=_due)
    target_content = _content(target)
    target_due = _due(target)
    return _remove_one(
        pre, post,
        lambda row: _content(row) == target_content
        and _same_time(_due(row), target_due),
    )


def _t15(pre, post, trace, answer) -> bool:
    return _remove_one(pre, post, lambda row: _has(row, "warrior"))


def _t16(pre, post, trace, answer) -> bool:
    now = _now(pre)
    expected = _semantic_counter(pre)
    for _, row in _iter_reminders(pre):
        if _due(row) is not None and _due(row) < now:
            signature = _semantic(row)
            expected[signature] -= 1
            if expected[signature] <= 0:
                del expected[signature]
    return _semantic_counter(post) == expected


# ---------------------------------------------------------------------------
# task checks: questions


def _t17(pre, post, trace, answer) -> bool:
    if not _unchanged(pre, post):
        return False
    text = _answer(answer)
    if not text:
        return False
    now = _now(pre)
    future = [row for _, row in _iter_reminders(pre)
              if _due(row) is not None and _due(row) > now]
    if not future:
        return False
    target = min(future, key=_due)
    target_text = _content(target)
    if not ("bathing" in target_text and "dress" in target_text):
        return False
    return (
        "bathing dress" in text
        or ("navy" in text and "dress" in text)
        or "bathing suit" in text
    )


def _t18(pre, post, trace, answer) -> bool:
    if not _unchanged(pre, post):
        return False
    text = _answer(answer)
    if not text:
        return False
    yesterday = _local(_now(pre)).date() - timedelta(days=1)
    created = []
    for _, row in _iter_reminders(pre):
        value = row.get("creation_timestamp")
        if _finite(value) and _local(value).date() == yesterday:
            created.append(row)
    if any("merrily" in _content(row) for row in created):
        return "merrily" in text
    stop = {"remind", "reminder", "the", "for", "and", "with", "about",
            "this", "next", "that", "from", "into", "your"}
    for row in created:
        words = [word for word in re.findall(r"[a-z]+", _content(row))
                 if len(word) >= 4 and word not in stop]
        if words and any(word in text for word in words):
            return True
    return False


def _t19(pre, post, trace, answer) -> bool:
    if not _unchanged(pre, post):
        return False
    text = _answer(answer)
    if not text:
        return False
    yesterday = _local(_now(pre)).date() - timedelta(days=1)
    due = []
    for _, row in _iter_reminders(pre):
        value = _due(row)
        if value is not None and _local(value).date() == yesterday:
            due.append(row)
    if not due:
        return False
    mentions_company = (
        ("company" in text and ("sf" in text or "ticket" in text))
        or ("sf" in text and "ticket" in text)
    )
    expected_company = any(
        ("company" in _content(row) or "sf" in _content(row))
        and "ticket" in _content(row)
        for row in due
    )
    return mentions_company if expected_company else any(
        _content(row).split()[0] in text for row in due if _content(row).split()
    )


def _t20(pre, post, trace, answer) -> bool:
    if not _unchanged(pre, post):
        return False
    text = _answer(answer)
    if not text:
        return False
    target = _find_row(pre, lambda row: _has(row, "dentist"))
    if target is None:
        return False
    due = _due(target) if target is not None else None
    if due is not None and (str(int(due)) in text or f"{due:.0f}" in text):
        return True
    return _mentions_dentist_date(text)


def _t21(pre, post, trace, answer) -> bool:
    if not _unchanged(pre, post):
        return False
    count = sum(1 for _, row in _iter_reminders(pre) if "ticket" in _content(row))
    return _mentions_number(_answer(answer), count)


# ---------------------------------------------------------------------------
# task checks: conditional no-ops


def _t22(pre, post, trace, answer) -> bool:
    now = _now(pre)
    today = _local(now).date()
    if today.isoweekday() == 6:
        saturday = today
    elif today.isoweekday() == 7:
        saturday = today - timedelta(days=1)
    else:
        saturday = today + timedelta(days=(6 - today.isoweekday()) % 7)
    sunday = saturday + timedelta(days=1)
    weekend = {saturday, sunday}

    def is_plant_reminder(row):
        due = _due(row)
        return (
            "plant" in _content(row)
            and ("water" in _content(row) or "watering" in _content(row))
            and due is not None
            and _local(due).date() in weekend
        )

    if any(is_plant_reminder(row) for _, row in _iter_reminders(pre)):
        return _unchanged(pre, post)
    expected = _stamp(sunday, 10, 0)
    return _add_only(pre, post, [
        lambda row: _has(row, "water") and _has(row, "plant")
        and _same_time(_due(row), expected),
    ])


def _t23(pre, post, trace, answer) -> bool:
    def is_cat_reminder(row):
        text = _content(row)
        return "cat" in text and ("feed" in text or "neighbor" in text)

    cat_rows = [row for _, row in _iter_reminders(pre) if is_cat_reminder(row)]
    if not cat_rows:
        return _unchanged(pre, post)
    expected = _semantic_counter(pre)
    for row in cat_rows:
        signature = _semantic(row)
        expected[signature] -= 1
        if expected[signature] <= 0:
            del expected[signature]
    return _semantic_counter(post) == expected


_CHECKS = {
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


def verify(task_id, pre, post, trace, answer):
    """Return PASS or FAIL, never raising."""
    try:
        check = _CHECKS.get(task_id)
        if check is None:
            return "FAIL"
        result = check(pre or {}, post or {}, trace or [], answer)
        return "PASS" if result else "FAIL"
    except Exception:
        return "FAIL"
