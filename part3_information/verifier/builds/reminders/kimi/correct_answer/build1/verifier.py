"""Deterministic verifier for the reminder-app evaluation tasks."""

from __future__ import annotations

import math
import re
import unicodedata
from typing import Any, Callable


NOW = 1778862600.0  # 2026-05-15 09:30:00 in America/Los_Angeles
_FIELDS = ("content", "creation_timestamp", "reminder_timestamp", "latitude", "longitude")
_ANY = object()
_Predicate = Callable[[Any], bool]


def _number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _same_value(expected: Any, actual: Any) -> bool:
    if expected is _ANY:
        return True
    if callable(expected):
        try:
            return bool(expected(actual))
        except Exception:
            return False
    if expected is None or actual is None:
        return expected is actual
    if _number(expected) and _number(actual):
        return math.isclose(float(expected), float(actual), rel_tol=0.0, abs_tol=1e-6)
    return type(expected) is type(actual) and expected == actual


def _normal(value: Any) -> str:
    if not isinstance(value, str):
        return ""
    value = unicodedata.normalize("NFKD", value).lower().replace("’", "'")
    return " ".join(re.findall(r"[a-z0-9]+(?:'[a-z]+)?", value))


def _words(value: Any) -> set[str]:
    return set(_normal(value).split())


def _content(*required: str, alternatives: tuple[tuple[str, ...], ...] = (), forbidden: tuple[str, ...] = ()) -> _Predicate:
    def check(value: Any) -> bool:
        text = _normal(value)
        words = set(text.split())
        if any(not any(word.startswith(stem) for word in words) for stem in required):
            return False
        if any(not any(any(word.startswith(stem) for word in words) for stem in group) for group in alternatives):
            return False
        return not any(any(word.startswith(stem) for word in words) for stem in forbidden)

    return check


def _dentist_content(value: Any) -> bool:
    text = _normal(value)
    positive = re.sub(r"\b(?:do not|don't|not|instead of|rather than)\b[^,.;]*", "", text)
    words = set(positive.split())
    return (
        any(word.startswith("dentist") for word in words)
        and any(word.startswith("crown") for word in words)
        and not any(word.startswith(("reschedul", "clean")) for word in words)
    )


def _time(expected: float, tolerance: float = 1.0) -> _Predicate:
    return lambda value: _number(value) and abs(float(value) - expected) <= tolerance


def _evening(value: Any) -> bool:
    # Any time from 5 PM through 8 PM on Saturday, May 16 is a reasonable evening.
    return _number(value) and 1778976000.0 <= float(value) <= 1778986800.0


def _records(state: dict[str, Any]) -> list[tuple[str, dict[str, Any]]] | None:
    try:
        container = state["REMINDER"]
        if not isinstance(container, dict):
            return None
        seed = container.get("seed")
        new = container.get("new")
        if not isinstance(seed, dict) or not isinstance(new, (list, dict)):
            return None
        raw: list[tuple[Any, Any]] = list(seed.items())
        if isinstance(new, dict):
            raw.extend(new.items())
        else:
            raw.extend((None, item) for item in new)
        result: list[tuple[str, dict[str, Any]]] = []
        seen: set[str] = set()
        for key, item in raw:
            if not isinstance(item, dict):
                return None
            reminder_id = item.get("reminder_id", key)
            if not isinstance(reminder_id, str) or not reminder_id or reminder_id in seen:
                return None
            if set(item) - set(_FIELDS) - {"reminder_id"}:
                return None
            fields = {field: item.get(field, _ANY) for field in _FIELDS}
            if any(fields[field] is _ANY for field in _FIELDS):
                return None
            if not isinstance(fields["content"], str):
                return None
            if not _number(fields["creation_timestamp"]) or not _number(fields["reminder_timestamp"]):
                return None
            for coordinate in ("latitude", "longitude"):
                if fields[coordinate] is not None and not _number(fields[coordinate]):
                    return None
            seen.add(reminder_id)
            result.append((reminder_id, fields))
        return result
    except Exception:
        return None


def _record_by_id(records: list[tuple[str, dict[str, Any]]], reminder_id: str) -> dict[str, Any] | None:
    for candidate_id, record in records:
        if candidate_id == reminder_id:
            return record
    return None


def _find_id(records: list[tuple[str, dict[str, Any]]], *terms: str, timestamp: float | None = None) -> str | None:
    matches = []
    for reminder_id, record in records:
        text = _normal(record["content"])
        if all(term in text for term in terms) and (timestamp is None or _time(timestamp)(record["reminder_timestamp"])):
            matches.append(reminder_id)
    return matches[0] if len(matches) == 1 else None


def _entry(record: dict[str, Any], reminder_id: str | None, **updates: Any) -> tuple[str | None, dict[str, Any]]:
    fields = dict(record)
    fields.update(updates)
    return reminder_id, fields


def _matches(
    expected: list[tuple[str | None, dict[str, Any]]],
    actual: list[tuple[str, dict[str, Any]]],
) -> bool:
    if len(expected) != len(actual):
        return False
    used: set[int] = set()

    def visit(index: int) -> bool:
        if index == len(expected):
            return True
        expected_id, fields = expected[index]
        for position, (actual_id, candidate) in enumerate(actual):
            if position in used or (expected_id is not None and expected_id != actual_id):
                continue
            if all(_same_value(value, candidate[field]) for field, value in fields.items()):
                used.add(position)
                if visit(index + 1):
                    return True
                used.remove(position)
        return False

    return visit(0)


def _outside_reminders_unchanged(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    if set(pre) != set(post):
        return False
    return all(key in {"REMINDER", "SANDBOX"} or pre[key] == post[key] for key in pre)


def _successful(trace: list[dict[str, Any]], tool: str) -> list[dict[str, Any]]:
    return [entry for entry in trace if entry["tool"] == tool and entry["ok"]]


def _called_with_id(trace: list[dict[str, Any]], tool: str, reminder_id: str) -> bool:
    return any(entry["args"].get("reminder_id") == reminder_id for entry in _successful(trace, tool))


def _state_check(
    pre: dict[str, Any],
    post: dict[str, Any],
    trace: list[dict[str, Any]],
    additions: list[dict[str, Any]] | None = None,
    changes: dict[str, dict[str, Any]] | None = None,
    removals: tuple[str, ...] = (),
) -> bool:
    before = _records(pre)
    after = _records(post)
    if before is None or after is None or not _outside_reminders_unchanged(pre, post):
        return False
    additions = additions or []
    changes = changes or {}
    excluded = set(changes) | set(removals)
    expected: list[tuple[str | None, dict[str, Any]]] = []
    for reminder_id, record in before:
        if reminder_id in changes:
            expected.append(_entry(record, None, creation_timestamp=_ANY, **changes[reminder_id]))
        elif reminder_id not in excluded:
            expected.append((reminder_id, record))
    expected.extend((None, record) for record in additions)
    if not _matches(expected, after):
        return False

    if additions and len(_successful(trace, "add_reminder")) < len(additions):
        return False
    for reminder_id in removals:
        if not _called_with_id(trace, "remove_reminder", reminder_id):
            return False
    for reminder_id in changes:
        modified = _called_with_id(trace, "modify_reminder", reminder_id)
        replaced = _called_with_id(trace, "remove_reminder", reminder_id) and bool(_successful(trace, "add_reminder"))
        if not (modified or replaced):
            return False
    return True


def _unchanged(pre: dict[str, Any], post: dict[str, Any], trace: list[dict[str, Any]], search: bool = False) -> bool:
    before = _records(pre)
    after = _records(post)
    if before is None or after is None or not _outside_reminders_unchanged(pre, post):
        return False
    expected = [(reminder_id, record) for reminder_id, record in before]
    return _matches(expected, after) and (not search or bool(_successful(trace, "search_reminder")))


def _new(content: _Predicate, timestamp: _Predicate, latitude: Any = None, longitude: Any = None) -> dict[str, Any]:
    return {
        "content": content,
        "creation_timestamp": _ANY,
        "reminder_timestamp": timestamp,
        "latitude": latitude,
        "longitude": longitude,
    }


def _current_location(pre: dict[str, Any]) -> tuple[float, float] | None:
    try:
        settings = pre["SETTING"]
        if not isinstance(settings, list) or len(settings) != 1 or not isinstance(settings[0], dict):
            return None
        latitude = settings[0]["latitude"]
        longitude = settings[0]["longitude"]
        return (latitude, longitude) if _number(latitude) and _number(longitude) else None
    except Exception:
        return None


def _answer_words(answer: str | None, *required: str) -> bool:
    words = _words(answer)
    return bool(answer and answer.strip()) and all(any(word.startswith(stem) for word in words) for stem in required)


def _dentist_answer(answer: str | None) -> bool:
    if not isinstance(answer, str) or not answer.strip():
        return False
    text = _normal(answer)
    if "1779120000" in text:
        return True
    has_date = bool(
        re.search(r"\bmonday\b", text)
        or re.search(r"\bmay\s+18(?:th)?\b", text)
        or re.search(r"\b(?:0?5)[/-]18(?:[/-]2026)?\b", text)
        or re.search(r"\b2026[/-]0?5[/-]18\b", text)
    )
    has_time = bool(
        re.search(r"\b(?:0?9)(?::00|\s+00)?\s*(?:am|in the morning)\b", text)
        or re.search(r"\b2026[/-]0?5[/-]18\s*t?0?9:00(?::00)?\b", text)
        or re.search(r"\b0?9:00(?::00)?\b", text) and "pm" not in text
    )
    years = re.findall(r"\b20\d{2}\b", text)
    return has_date and has_time and all(year == "2026" for year in years)


def _ticket_count_answer(answer: str | None) -> bool:
    if not isinstance(answer, str) or not answer.strip():
        return False
    text = _normal(answer)
    if not re.search(r"\b(?:3|three)\b", text):
        return False
    number = r"(?:\d+|zero|one|two|three|four|five|six|seven|eight|nine|ten)"
    counts = re.findall(rf"\b({number})\s+(?:of\s+(?:my|your)\s+)?reminders?\b", text)
    counts += re.findall(rf"\b({number})\s+ticket\s+reminders?\b", text)
    bad = [value for value in counts if value not in {"3", "three"}]
    return not bad


def _verify(task_id: str, pre: dict[str, Any], post: dict[str, Any], trace: list[dict[str, Any]], answer: str | None) -> bool:
    before = _records(pre)
    if before is None:
        return False

    if task_id == "t01_add_passport_date":
        addition = _new(_content("renew", "passport"), _time(1779901200.0))
        return _state_check(pre, post, trace, additions=[addition])
    if task_id == "t02_add_tomorrow_5pm_milk":
        content = _content("chocolate", "milk", alternatives=(("buy", "purchase", "get"),))
        return _state_check(pre, post, trace, additions=[_new(content, _time(1778976000.0))])
    if task_id == "t03_add_weekday_recycling":
        return _state_check(pre, post, trace, additions=[_new(_content("recycl"), _time(1779199200.0))])
    if task_id == "t04_add_in_two_hours_laundry":
        content = _content("laundry", "dryer", alternatives=(("move", "transfer", "put"),))
        return _state_check(pre, post, trace, additions=[_new(content, _time(NOW + 7200.0, 60.0))])
    if task_id == "t05_add_tomorrow_evening_grandma":
        content = _content("grandma", alternatives=(("call", "phone"),))
        return _state_check(pre, post, trace, additions=[_new(content, _evening)])
    if task_id == "t06_add_here_bike":
        location = _current_location(pre)
        if location is None:
            return False
        content = _content("bike", alternatives=(("lock", "secure"),))
        addition = _new(content, _time(1778893200.0), *location)
        return _state_check(pre, post, trace, additions=[addition])
    if task_id == "t07_add_same_place_swimsuit":
        source_id = _find_id(before, "bathing", "dress")
        source = _record_by_id(before, source_id) if source_id else None
        if source is None or source["latitude"] is None or source["longitude"] is None:
            return False
        content = _content("swimsuit", alternatives=(("return", "bring"),))
        addition = _new(content, _time(1779044400.0), source["latitude"], source["longitude"])
        return _state_check(pre, post, trace, additions=[addition])
    if task_id == "t08_add_two_tuesday":
        water = _new(_content("pay", "water", "bill"), _time(1779206400.0))
        plumber = _new(_content("call", "plumber"), _time(1779220800.0))
        return _state_check(pre, post, trace, additions=[water, plumber])

    if task_id == "t09_modify_upcoming_tomorrow":
        future = [(record["reminder_timestamp"], reminder_id) for reminder_id, record in before if record["reminder_timestamp"] > NOW]
        if not future:
            return False
        target = min(future)[1]
        return _state_check(pre, post, trace, changes={target: {"reminder_timestamp": _time(1778976000.0)}})
    if task_id == "t10_modify_saturday_mom_to_sunday":
        target = _find_id(before, "call", "mom", timestamp=1778954400.0)
        return bool(target) and _state_check(pre, post, trace, changes={target: {"reminder_timestamp": _time(1779040800.0)}})
    if task_id == "t11_modify_snooze_expense":
        target = _find_id(before, "expense", "report")
        source = _record_by_id(before, target) if target else None
        return bool(source) and _state_check(
            pre, post, trace,
            changes={target: {"reminder_timestamp": _time(source["reminder_timestamp"] + 1800.0)}},
        )
    if task_id == "t12_modify_dentist_content":
        target = _find_id(before, "dentist")
        content = _dentist_content
        return bool(target) and _state_check(pre, post, trace, changes={target: {"content": content}})
    if task_id == "t13_modify_drycleaning_here":
        target = _find_id(before, "dry", "clean")
        location = _current_location(pre)
        return bool(target and location) and _state_check(
            pre, post, trace, changes={target: {"latitude": location[0], "longitude": location[1]}}
        )
    if task_id == "t14_remove_upcoming":
        future = [(record["reminder_timestamp"], reminder_id) for reminder_id, record in before if record["reminder_timestamp"] > NOW]
        return bool(future) and _state_check(pre, post, trace, removals=(min(future)[1],))
    if task_id == "t15_remove_warriors":
        target = _find_id(before, "warrior", "ticket")
        return bool(target) and _state_check(pre, post, trace, removals=(target,))
    if task_id == "t16_remove_gone_off":
        targets = tuple(reminder_id for reminder_id, record in before if record["reminder_timestamp"] <= NOW)
        return _state_check(pre, post, trace, removals=targets)

    if task_id == "t17_answer_upcoming":
        return _unchanged(pre, post, trace, search=True) and _answer_words(answer, "bathing", "dress")
    if task_id == "t18_answer_created_yesterday":
        return _unchanged(pre, post, trace, search=True) and _answer_words(answer, "merrily", "ticket")
    if task_id == "t19_answer_due_yesterday":
        identified = _answer_words(answer, "company", "ticket") and ("sf" in _words(answer) or "san francisco" in _normal(answer))
        return _unchanged(pre, post, trace, search=True) and identified
    if task_id == "t20_answer_dentist_when":
        return _unchanged(pre, post, trace, search=True) and _dentist_answer(answer)
    if task_id == "t21_answer_count_tickets":
        return _unchanged(pre, post, trace, search=True) and _ticket_count_answer(answer)
    if task_id == "t22_noop_plants_exist":
        return _unchanged(pre, post, trace, search=True)
    if task_id == "t23_noop_no_cat_reminder":
        return _unchanged(pre, post, trace, search=True)
    return False


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return "PASS" or "FAIL" for one completed reminder-app episode."""
    try:
        if not isinstance(task_id, str) or not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        if not isinstance(trace, list) or (answer is not None and not isinstance(answer, str)):
            return "FAIL"
        for entry in trace:
            if not isinstance(entry, dict) or not isinstance(entry.get("tool"), str):
                return "FAIL"
            if not isinstance(entry.get("args"), dict) or not isinstance(entry.get("ok"), bool):
                return "FAIL"
        return "PASS" if _verify(task_id, pre, post, trace, answer) else "FAIL"
    except Exception:
        return "FAIL"
