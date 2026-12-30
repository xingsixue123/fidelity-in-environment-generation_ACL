"""Deterministic verifier for the reminder-tool evaluation tasks."""

from __future__ import annotations

import math
import re
from datetime import datetime, timedelta, timezone
from itertools import permutations
from typing import Any, Callable


_CANONICAL_NOW = 1778862600.0  # 2026-05-15 09:30 in America/Los_Angeles.
_LA_OFFSET = timezone(timedelta(hours=-7))  # All scenario dates are in PDT.
_TIME_EPSILON = 1.0
_LOCATION_EPSILON = 1e-6
_UNCHANGED = object()


def _is_number(value: Any) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


def _text(value: Any) -> str:
    if not isinstance(value, str):
        return ""
    return " ".join(re.findall(r"[a-z0-9]+", value.lower().replace("’", "'")))


def _close(left: Any, right: Any, epsilon: float = _TIME_EPSILON) -> bool:
    return _is_number(left) and _is_number(right) and abs(left - right) <= epsilon


def _local(timestamp: float) -> datetime:
    return datetime.fromtimestamp(timestamp, _LA_OFFSET)


def _timestamp(
    year: int, month: int, day: int, hour: int = 0, minute: int = 0, second: int = 0
) -> float:
    return datetime(
        year, month, day, hour, minute, second, tzinfo=_LA_OFFSET
    ).timestamp()


def _at_local_date(base: float, days: int, hour: int, minute: int = 0) -> float:
    date = _local(base).date() + timedelta(days=days)
    return _timestamp(date.year, date.month, date.day, hour, minute)


def _next_weekday(base: float, weekday: int, hour: int, minute: int = 0) -> float:
    days = (weekday - _local(base).weekday()) % 7
    return _at_local_date(base, days, hour, minute)


def _same_location(row: dict[str, Any], location: tuple[float, float] | None) -> bool:
    latitude = row.get("latitude")
    longitude = row.get("longitude")
    if location is None:
        return latitude is None and longitude is None
    return _close(latitude, location[0], _LOCATION_EPSILON) and _close(
        longitude, location[1], _LOCATION_EPSILON
    )


def _reminders(state: dict[str, Any]) -> dict[str, dict[str, Any]] | None:
    container = state.get("REMINDER")
    if not isinstance(container, dict):
        return None
    seed = container.get("seed")
    new = container.get("new")
    if not isinstance(seed, dict) or not isinstance(new, list):
        return None

    rows: dict[str, dict[str, Any]] = {}

    def add_row(reminder_id: Any, value: Any) -> bool:
        if not isinstance(reminder_id, str) or not reminder_id or reminder_id in rows:
            return False
        if not isinstance(value, dict):
            return False
        row = dict(value)
        embedded_id = row.get("reminder_id", reminder_id)
        if embedded_id != reminder_id:
            return False
        row["reminder_id"] = reminder_id
        if not isinstance(row.get("content"), str):
            return False
        if not _is_number(row.get("creation_timestamp")) or not _is_number(
            row.get("reminder_timestamp")
        ):
            return False
        for key in ("latitude", "longitude"):
            if row.get(key) is not None and not _is_number(row.get(key)):
                return False
        if (row.get("latitude") is None) != (row.get("longitude") is None):
            return False
        rows[reminder_id] = row
        return True

    for reminder_id, value in seed.items():
        if not add_row(reminder_id, value):
            return None
    for value in new:
        if not isinstance(value, dict) or not add_row(value.get("reminder_id"), value):
            return None
    return rows


def _same_row(
    before: dict[str, Any], after: dict[str, Any], ignore_creation: bool = False
) -> bool:
    fields = ["content", "reminder_timestamp", "latitude", "longitude"]
    if not ignore_creation:
        fields.append("creation_timestamp")
    return all(before.get(field) == after.get(field) for field in fields)


def _outside_reminders(state: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in state.items() if key != "REMINDER"}


def _current_time(trace: list[dict[str, Any]]) -> float:
    for call in trace:
        if (
            call.get("tool") == "get_current_timestamp"
            and call.get("ok") is True
            and _is_number(call.get("result"))
        ):
            return float(call["result"])
    return _CANONICAL_NOW


def _find(
    rows: dict[str, dict[str, Any]], predicate: Callable[[dict[str, Any]], bool]
) -> list[tuple[str, dict[str, Any]]]:
    return [(key, row) for key, row in rows.items() if predicate(row)]


def _one(
    rows: dict[str, dict[str, Any]], predicate: Callable[[dict[str, Any]], bool]
) -> tuple[str, dict[str, Any]] | None:
    matches = _find(rows, predicate)
    return matches[0] if len(matches) == 1 else None


def _upcoming(
    rows: dict[str, dict[str, Any]], now: float
) -> tuple[str, dict[str, Any]] | None:
    future = [item for item in rows.items() if item[1]["reminder_timestamp"] >= now]
    return min(future, key=lambda item: item[1]["reminder_timestamp"]) if future else None


def _location_from_settings(state: dict[str, Any]) -> tuple[float, float] | None:
    settings = state.get("SETTING")
    if not isinstance(settings, list) or len(settings) != 1 or not isinstance(settings[0], dict):
        return None
    latitude = settings[0].get("latitude")
    longitude = settings[0].get("longitude")
    if not _is_number(latitude) or not _is_number(longitude):
        return None
    return float(latitude), float(longitude)


def _has_words(content: str, *words: str) -> bool:
    normalized = _text(content)
    tokens = set(normalized.split())
    return all(word in tokens or word in normalized for word in words)


def _passport(content: str) -> bool:
    return _has_words(content, "passport") and bool(
        re.search(r"\brenew(?:al|ed|ing)?\b", _text(content))
    )


def _chocolate_milk(content: str) -> bool:
    return _has_words(content, "chocolate", "milk")


def _recycling(content: str) -> bool:
    return _has_words(content, "recycling")


def _laundry(content: str) -> bool:
    return _has_words(content, "laundry", "dryer")


def _grandma(content: str) -> bool:
    normalized = _text(content)
    return bool(re.search(r"\b(?:grandma|grandmother)\b", normalized)) and bool(
        re.search(r"\b(?:call|phone|contact)\b", normalized)
    )


def _bike(content: str) -> bool:
    normalized = _text(content)
    return bool(re.search(r"\b(?:bike|bicycle)\b", normalized)) and bool(
        re.search(r"\b(?:lock|locked|secure|secured)\b", normalized)
    )


def _swimsuit(content: str) -> bool:
    normalized = _text(content)
    garment = bool(re.search(r"\b(?:swimsuit|swim suit|bathing suit)\b", normalized))
    return garment and bool(re.search(r"\breturn(?:ing|ed)?\b", normalized))


def _water_bill(content: str) -> bool:
    return _has_words(content, "water", "bill")


def _plumber(content: str) -> bool:
    normalized = _text(content)
    return "plumber" in normalized.split() and bool(
        re.search(r"\b(?:call|phone|contact)\b", normalized)
    )


def _bathing_dress(content: str) -> bool:
    return _has_words(content, "bathing", "dress")


def _company_tickets(content: str) -> bool:
    normalized = _text(content)
    return "company" in normalized.split() and "sf" in normalized.split() and bool(
        re.search(r"\btickets?\b", normalized)
    )


def _merrily_tickets(content: str) -> bool:
    normalized = _text(content)
    return "merrily" in normalized.split() and bool(re.search(r"\btickets?\b", normalized))


def _dentist_crown(content: str) -> bool:
    normalized = _text(content)
    if not all(word in normalized.split() for word in ("dentist", "crown")):
        return False
    if not re.search(r"\b(?:call|phone|contact)\b", normalized):
        return False
    old_intent = list(re.finditer(r"\b(?:reschedul\w*|cleaning)\b", normalized))
    for match in old_intent:
        prefix = normalized[max(0, match.start() - 45) : match.start()]
        if not re.search(r"\b(?:not|instead of|rather than|no longer)\b[^.!?;]*$", prefix):
            return False
    return True


def _only_additions(context: dict[str, Any], count: int) -> list[dict[str, Any]] | None:
    before = context["pre_rows"]
    after = context["post_rows"]
    if not set(before).issubset(after) or len(after) - len(before) != count:
        return None
    if any(not _same_row(row, after[key]) for key, row in before.items()):
        return None
    return [row for key, row in after.items() if key not in before]


def _add_matches(row: dict[str, Any], specification: dict[str, Any]) -> bool:
    if not specification["content"](row["content"]):
        return False
    timestamp = row["reminder_timestamp"]
    if "time_range" in specification:
        start, end = specification["time_range"]
        if not start - _TIME_EPSILON <= timestamp <= end + _TIME_EPSILON:
            return False
    elif not _close(timestamp, specification["timestamp"]):
        return False
    return _same_location(row, specification.get("location"))


def _check_additions(context: dict[str, Any], specifications: list[dict[str, Any]]) -> bool:
    added = _only_additions(context, len(specifications))
    if added is None:
        return False
    return any(
        all(_add_matches(row, specification) for row, specification in zip(order, specifications))
        for order in permutations(added)
    )


def _check_modification(
    context: dict[str, Any],
    reminder_id: str,
    timestamp: Any = _UNCHANGED,
    content: Any = _UNCHANGED,
    location: Any = _UNCHANGED,
) -> bool:
    before = context["pre_rows"]
    after = context["post_rows"]
    if set(before) != set(after) or reminder_id not in before:
        return False
    if any(
        not _same_row(row, after[key]) for key, row in before.items() if key != reminder_id
    ):
        return False
    old = before[reminder_id]
    new = after[reminder_id]
    if timestamp is not _UNCHANGED and not _close(new["reminder_timestamp"], timestamp):
        return False
    if content is not _UNCHANGED and not content(new["content"]):
        return False
    if location is not _UNCHANGED and not _same_location(new, location):
        return False
    if timestamp is _UNCHANGED and new["reminder_timestamp"] != old["reminder_timestamp"]:
        return False
    if content is _UNCHANGED and new["content"] != old["content"]:
        return False
    if location is _UNCHANGED and (
        new["latitude"] != old["latitude"] or new["longitude"] != old["longitude"]
    ):
        return False
    return True


def _check_removals(context: dict[str, Any], reminder_ids: set[str]) -> bool:
    before = context["pre_rows"]
    after = context["post_rows"]
    if set(before) - set(after) != reminder_ids or not set(after).issubset(before):
        return False
    return all(_same_row(after[key], row) for key, row in before.items() if key in after)


def _unchanged(context: dict[str, Any]) -> bool:
    return context["pre_rows"] == context["post_rows"]


def _target_by_content(context: dict[str, Any], *words: str) -> tuple[str, dict[str, Any]] | None:
    return _one(context["pre_rows"], lambda row: _has_words(row["content"], *words))


def _task01(context: dict[str, Any]) -> bool:
    now = _local(context["now"])
    return _check_additions(context, [{
        "content": _passport,
        "timestamp": _timestamp(now.year, 5, 27, 10),
        "location": None,
    }])


def _task02(context: dict[str, Any]) -> bool:
    return _check_additions(context, [{
        "content": _chocolate_milk,
        "timestamp": _at_local_date(context["now"], 1, 17),
        "location": None,
    }])


def _task03(context: dict[str, Any]) -> bool:
    return _check_additions(context, [{
        "content": _recycling,
        "timestamp": _next_weekday(context["now"], 1, 7),
        "location": None,
    }])


def _task04(context: dict[str, Any]) -> bool:
    return _check_additions(context, [{
        "content": _laundry,
        "timestamp": context["now"] + 7200,
        "location": None,
    }])


def _task05(context: dict[str, Any]) -> bool:
    return _check_additions(context, [{
        "content": _grandma,
        "time_range": (
            _at_local_date(context["now"], 1, 17),
            _at_local_date(context["now"], 1, 21),
        ),
        "location": None,
    }])


def _task06(context: dict[str, Any]) -> bool:
    location = _location_from_settings(context["pre"])
    return location is not None and _check_additions(context, [{
        "content": _bike,
        "timestamp": _at_local_date(context["now"], 0, 18),
        "location": location,
    }])


def _task07(context: dict[str, Any]) -> bool:
    source = _one(context["pre_rows"], lambda row: _bathing_dress(row["content"]))
    if source is None:
        return False
    row = source[1]
    if row["latitude"] is None or row["longitude"] is None:
        return False
    return _check_additions(context, [{
        "content": _swimsuit,
        "timestamp": _next_weekday(context["now"], 6, 12),
        "location": (row["latitude"], row["longitude"]),
    }])


def _task08(context: dict[str, Any]) -> bool:
    return _check_additions(context, [
        {
            "content": _water_bill,
            "timestamp": _next_weekday(context["now"], 1, 9),
            "location": None,
        },
        {
            "content": _plumber,
            "timestamp": _next_weekday(context["now"], 1, 13),
            "location": None,
        },
    ])


def _task09(context: dict[str, Any]) -> bool:
    target = _upcoming(context["pre_rows"], context["now"])
    return target is not None and _check_modification(
        context, target[0], timestamp=_at_local_date(context["now"], 1, 17)
    )


def _task10(context: dict[str, Any]) -> bool:
    now = context["now"]
    saturday = _next_weekday(now, 5, 0)
    sunday = _next_weekday(now, 6, 0)

    def predicate(row: dict[str, Any]) -> bool:
        timestamp = row["reminder_timestamp"]
        return _text(row["content"]) == "call mom" and saturday <= timestamp < sunday

    target = _one(context["pre_rows"], predicate)
    if target is None:
        return False
    old = _local(target[1]["reminder_timestamp"])
    destination = _at_local_date(target[1]["reminder_timestamp"], 1, old.hour, old.minute)
    return _check_modification(context, target[0], timestamp=destination)


def _task11(context: dict[str, Any]) -> bool:
    target = _target_by_content(context, "expense", "report")
    return target is not None and _check_modification(
        context, target[0], timestamp=target[1]["reminder_timestamp"] + 1800
    )


def _task12(context: dict[str, Any]) -> bool:
    target = _target_by_content(context, "dentist")
    return target is not None and _check_modification(
        context, target[0], content=_dentist_crown
    )


def _task13(context: dict[str, Any]) -> bool:
    target = _target_by_content(context, "dry", "cleaning")
    location = _location_from_settings(context["pre"])
    return target is not None and location is not None and _check_modification(
        context, target[0], location=location
    )


def _task14(context: dict[str, Any]) -> bool:
    target = _upcoming(context["pre_rows"], context["now"])
    return target is not None and _check_removals(context, {target[0]})


def _task15(context: dict[str, Any]) -> bool:
    target = _one(
        context["pre_rows"],
        lambda row: _has_words(row["content"], "warriors", "tickets"),
    )
    return target is not None and _check_removals(context, {target[0]})


def _task16(context: dict[str, Any]) -> bool:
    expired = {
        key
        for key, row in context["pre_rows"].items()
        if row["reminder_timestamp"] < context["now"]
    }
    return _check_removals(context, expired)


def _answer_content(answer: str | None, predicate: Callable[[str], bool]) -> bool:
    return isinstance(answer, str) and bool(answer.strip()) and predicate(answer)


def _clock_minutes(answer: str) -> list[int]:
    text = answer.lower().replace(".", "")
    pattern = re.compile(
        r"(?<![\d:])(?:(\d{1,2}):(\d{2})\s*(am|pm)?|(\d{1,2})\s*(am|pm))(?!\d)"
    )
    values: list[int] = []
    for match in pattern.finditer(text):
        if match.group(1) is not None:
            hour = int(match.group(1))
            minute = int(match.group(2))
            meridiem = match.group(3)
        else:
            hour = int(match.group(4))
            minute = 0
            meridiem = match.group(5)
        if minute >= 60:
            continue
        if meridiem:
            if not 1 <= hour <= 12:
                continue
            hour = hour % 12 + (12 if meridiem == "pm" else 0)
        elif not 0 <= hour <= 23:
            continue
        values.append(hour * 60 + minute)
    for match in re.finditer(r"\bat\s+(\d{1,2})(?=\s*(?:$|[,.!?]))", text):
        hour = int(match.group(1))
        if hour <= 23:
            values.append(hour * 60)
    return values


_MONTHS = {
    name: index
    for index, name in enumerate(
        ("january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"),
        1,
    )
}


def _explicit_dates(answer: str, default_year: int) -> list[tuple[int, int, int]]:
    text = answer.lower()
    candidates: list[tuple[int, int, int]] = []
    for match in re.finditer(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b", text):
        candidates.append(tuple(map(int, match.groups())))
    for match in re.finditer(r"\b(\d{1,2})([/-])(\d{1,2})(?:\2(\d{2,4}))?\b", text):
        month, _, day, year = match.groups()
        if match.start() > 0 and text[match.start() - 1] == "-":
            previous = text[: match.start()]
            if re.search(r"\b\d{4}-$", previous):
                continue
        full_year = int(year) if year else default_year
        if year and len(year) == 2:
            full_year += 2000
        candidates.append((full_year, int(month), int(day)))
    month_names = "|".join(_MONTHS)
    month_first = rf"\b({month_names})\s+(\d{{1,2}})(?:st|nd|rd|th)?\b(?:,?\s+(\d{{4}}))?"
    day_first = rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\b\s+({month_names})(?:,?\s+(\d{{4}}))?"
    for match in re.finditer(month_first, text):
        month, day, year = match.groups()
        candidates.append((int(year) if year else default_year, _MONTHS[month], int(day)))
    for match in re.finditer(day_first, text):
        day, month, year = match.groups()
        candidates.append((int(year) if year else default_year, _MONTHS[month], int(day)))
    valid = []
    for year, month, day in candidates:
        try:
            datetime(year, month, day)
            valid.append((year, month, day))
        except ValueError:
            pass
    return valid


def _answer_when(answer: str | None, timestamp: float) -> bool:
    if not isinstance(answer, str) or not answer.strip():
        return False
    if str(int(timestamp)) in answer:
        return True
    expected = _local(timestamp)
    expected_minutes = expected.hour * 60 + expected.minute
    times = _clock_minutes(answer)
    if not times or any(value != expected_minutes for value in times):
        return False
    expected_date = (expected.year, expected.month, expected.day)
    dates = _explicit_dates(answer, expected.year)
    if dates:
        return all(date == expected_date for date in dates)
    weekdays = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
    mentioned = [day for day in weekdays if re.search(rf"\b{day}\b", answer.lower())]
    return mentioned == [weekdays[expected.weekday()]]


def _answer_upcoming(answer: str | None, target: dict[str, Any], now: float) -> bool:
    if not _answer_content(answer, _bathing_dress):
        return False
    due = _local(target["reminder_timestamp"])
    dates = _explicit_dates(answer or "", due.year)
    expected_date = (due.year, due.month, due.day)
    if dates and any(date != expected_date for date in dates):
        return False
    relative_days = {"today": 0, "tomorrow": 1, "yesterday": -1}
    due_date = _local(target["reminder_timestamp"]).date()
    today = _local(now).date()
    for phrase, offset in relative_days.items():
        if re.search(rf"\b{phrase}\b", (answer or "").lower()) and due_date != today + timedelta(days=offset):
            return False
    times = _clock_minutes(answer or "")
    if times:
        expected = due.hour * 60 + due.minute
        if any(value != expected for value in times):
            return False
    return True


def _answer_count(answer: str | None, count: int) -> bool:
    if not isinstance(answer, str) or not answer.strip():
        return False
    normalized = _text(answer)
    digits = re.findall(r"(?<!\d)\d+(?!\d)", normalized)
    contradiction = re.search(r"\b(?:not|or|instead of|rather than)\s+(\d+)\b", normalized)
    if contradiction and int(contradiction.group(1)) != count:
        return False
    if digits:
        return any(int(value) == count for value in digits)
    words = ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten")
    if count >= len(words) or not re.search(rf"\b{words[count]}\b", normalized):
        return False
    if re.search(rf"\b(?:not|isn t|wasn t)\s+{words[count]}\b", normalized):
        return False
    alternatives = "|".join(word for index, word in enumerate(words) if index != count)
    return not re.search(rf"\b(?:not|or|instead of|rather than)\s+(?:{alternatives})\b", normalized)


def _question(context: dict[str, Any], validator: Callable[[], bool]) -> bool:
    return _unchanged(context) and validator()


def _task17(context: dict[str, Any]) -> bool:
    target = _upcoming(context["pre_rows"], context["now"])
    return target is not None and _question(
        context, lambda: _answer_upcoming(context["answer"], target[1], context["now"])
    )


def _task18(context: dict[str, Any]) -> bool:
    yesterday = (_local(context["now"]).date() - timedelta(days=1))
    matches = _find(
        context["pre_rows"],
        lambda row: _local(row["creation_timestamp"]).date() == yesterday,
    )
    return len(matches) == 1 and _question(
        context, lambda: _answer_content(context["answer"], _merrily_tickets)
    )


def _task19(context: dict[str, Any]) -> bool:
    yesterday = (_local(context["now"]).date() - timedelta(days=1))
    matches = _find(
        context["pre_rows"],
        lambda row: _local(row["reminder_timestamp"]).date() == yesterday,
    )
    return len(matches) == 1 and _question(
        context, lambda: _answer_content(context["answer"], _company_tickets)
    )


def _task20(context: dict[str, Any]) -> bool:
    target = _target_by_content(context, "dentist")
    return target is not None and _question(
        context, lambda: _answer_when(context["answer"], target[1]["reminder_timestamp"])
    )


def _task21(context: dict[str, Any]) -> bool:
    count = sum("ticket" in _text(row["content"]) for row in context["pre_rows"].values())
    return _question(context, lambda: _answer_count(context["answer"], count))


def _task22(context: dict[str, Any]) -> bool:
    return _unchanged(context)


def _task23(context: dict[str, Any]) -> bool:
    return _unchanged(context)


_TASKS = {
    "t01_add_passport_date": _task01,
    "t02_add_tomorrow_5pm_milk": _task02,
    "t03_add_weekday_recycling": _task03,
    "t04_add_in_two_hours_laundry": _task04,
    "t05_add_tomorrow_evening_grandma": _task05,
    "t06_add_here_bike": _task06,
    "t07_add_same_place_swimsuit": _task07,
    "t08_add_two_tuesday": _task08,
    "t09_modify_upcoming_tomorrow": _task09,
    "t10_modify_saturday_mom_to_sunday": _task10,
    "t11_modify_snooze_expense": _task11,
    "t12_modify_dentist_content": _task12,
    "t13_modify_drycleaning_here": _task13,
    "t14_remove_upcoming": _task14,
    "t15_remove_warriors": _task15,
    "t16_remove_gone_off": _task16,
    "t17_answer_upcoming": _task17,
    "t18_answer_created_yesterday": _task18,
    "t19_answer_due_yesterday": _task19,
    "t20_answer_dentist_when": _task20,
    "t21_answer_count_tickets": _task21,
    "t22_noop_plants_exist": _task22,
    "t23_noop_no_cat_reminder": _task23,
}


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return "PASS" or "FAIL" for one completed reminder-app episode."""
    try:
        if task_id not in _TASKS or not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        if not isinstance(trace, list) or answer is not None and not isinstance(answer, str):
            return "FAIL"
        for call in trace:
            if (
                not isinstance(call, dict)
                or not isinstance(call.get("tool"), str)
                or not isinstance(call.get("args"), dict)
                or not isinstance(call.get("ok"), bool)
            ):
                return "FAIL"
        pre_rows = _reminders(pre)
        post_rows = _reminders(post)
        if pre_rows is None or post_rows is None:
            return "FAIL"
        if _outside_reminders(pre) != _outside_reminders(post):
            return "FAIL"
        context = {
            "pre": pre,
            "post": post,
            "pre_rows": pre_rows,
            "post_rows": post_rows,
            "trace": trace,
            "answer": answer,
            "now": _current_time(trace),
        }
        return "PASS" if _TASKS[task_id](context) else "FAIL"
    except Exception:
        return "FAIL"
