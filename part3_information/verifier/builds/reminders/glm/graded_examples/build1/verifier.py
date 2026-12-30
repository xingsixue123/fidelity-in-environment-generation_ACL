from __future__ import annotations

from collections.abc import Iterable
import math
import re
from typing import Any


EPSILON = 1e-6
TIME_TOLERANCE = 60.0
LOCATION_TOLERANCE = 0.01


def _number(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = float(value)
    return number if math.isfinite(number) else None


def _numbers_equal(left: Any, right: Any, tolerance: float = EPSILON) -> bool:
    first, second = _number(left), _number(right)
    return first is not None and second is not None and abs(first - second) <= tolerance


def _mapping(value: Any) -> dict:
    return value if isinstance(value, dict) else {}


def _sequence(value: Any) -> list:
    return value if isinstance(value, list) else []


def _state(state: Any, section: str) -> Any:
    return _mapping(state).get(section)


def _reminder_data(state: Any) -> dict:
    data = _mapping(_state(state, "REMINDER"))
    if not all(key in data for key in ("seed", "new", "columns", "id_anomalies")):
        return {}
    return data


def _seed_reminders(state: Any) -> dict[str, dict]:
    seed = _reminder_data(state).get("seed")
    if not isinstance(seed, dict):
        return {}
    return {
        reminder_id: record
        for reminder_id, record in seed.items()
        if isinstance(reminder_id, str) and isinstance(record, dict)
    }


def _new_reminders(state: Any) -> list[dict]:
    return [record for record in _reminder_data(state).get("new", []) if isinstance(record, dict)]


def _clean_record(record: Any, reminder_id: str | None = None) -> dict:
    if not isinstance(record, dict):
        return {}
    result = dict(record)
    if reminder_id is None:
        result.pop("reminder_id", None)
    else:
        result["reminder_id"] = reminder_id
    return result


def _records_equal(left: Any, right: Any) -> bool:
    if isinstance(left, dict) and isinstance(right, dict):
        if set(left) != set(right):
            return False
        for key in left:
            if not _records_equal(left[key], right[key]):
                return False
        return True
    if isinstance(left, (int, float)) and isinstance(right, (int, float)) and not isinstance(left, bool) and not isinstance(right, bool):
        return _numbers_equal(left, right)
    return left == right


def _same_state(left: Any, right: Any, excluded: Iterable[str]) -> bool:
    if not isinstance(left, dict) or not isinstance(right, dict) or set(left) != set(right):
        return False
    return all(section in excluded or _records_equal(left[section], right[section]) for section in left)


def _added_reminders(pre: Any, post: Any) -> list[dict]:
    added = []
    for record in _new_reminders(post):
        if not any(_records_equal(record, prior) for prior in _new_reminders(pre)):
            added.append(_clean_record(record))
    for reminder_id, record in _seed_reminders(post).items():
        if reminder_id not in _seed_reminders(pre):
            added.append(_clean_record(record, reminder_id))
    return added


def _removed_reminders(pre: Any, post: Any) -> list[dict]:
    before, after = _seed_reminders(pre), _seed_reminders(post)
    return [_clean_record(before[reminder_id], reminder_id) for reminder_id in before.keys() - after.keys()]


def _modified_reminders(pre: Any, post: Any) -> list[tuple[str, dict, dict]]:
    before, after = _seed_reminders(pre), _seed_reminders(post)
    return [
        (reminder_id, before[reminder_id], after[reminder_id])
        for reminder_id in before.keys() & after.keys()
        if not _records_equal(before[reminder_id], after[reminder_id])
    ]


def _successful_tools(trace: Any) -> list[tuple[str, dict, Any]]:
    if not isinstance(trace, list):
        return []
    result = []
    for call in trace:
        if isinstance(call, dict) and call.get("ok") is True:
            args = call.get("args")
            result.append((call.get("tool"), args if isinstance(args, dict) else {}, call.get("result")))
    return result


def _successful_action(trace: Any, tool: str, terms: Iterable[str], timestamps: Any = None, reminder_id: Any = None) -> bool:
    terms = [str(term).casefold() for term in terms]
    if timestamps is None:
        timestamps = []
    if not isinstance(timestamps, list):
        timestamps = [timestamps]
    if not timestamps:
        timestamps = [None]
    return any(
        name == tool
        and all(term in str(args.get("content", "")).casefold() for term in terms)
        and any(candidate is None or _numbers_equal(args.get("reminder_timestamp"), candidate, TIME_TOLERANCE) for candidate in timestamps)
        and (reminder_id is None or args.get("reminder_id") == reminder_id)
        for name, args, _ in _successful_tools(trace)
    )


def _successful_search(trace: Any, term: str) -> bool:
    term = term.casefold()
    return any(
        tool == "search_reminder"
        and isinstance(result, list)
        and any(term in str(record.get("content", "")).casefold() for record in result if isinstance(record, dict))
        for tool, _, result in _successful_tools(trace)
    )


def _matching_reminder(record: Any, kind: str, timestamp: float, latitude: Any = None, longitude: Any = None) -> bool:
    if not isinstance(record, dict) or not isinstance(record.get("content"), str):
        return False
    content = re.sub(r"\s+", " ", str(record.get("content", "")).strip().casefold())
    required = {
        "passport": ["renew", "passport"],
        "chocolate milk": ["chocolate", "milk"],
        "recycling": ["recycling"],
        "laundry": ["laundry", "dryer"],
        "grandma": ["grandma", "call"],
        "bike": ["bike", "lock"],
        "swimsuit": ["swimsuit", "return"],
        "water bill": ["water", "bill"],
        "plumber": ["plumber"],
    }[kind]
    if not all(term in content for term in required):
        return False
    if kind == "water bill" and "plumber" in content:
        return False
    if kind == "plumber" and "water bill" in content:
        return False
    if not _numbers_equal(record.get("reminder_timestamp"), timestamp, TIME_TOLERANCE):
        return False
    record_latitude, record_longitude = record.get("latitude"), record.get("longitude")
    if latitude is None:
        return record_latitude in (None, 0) and record_longitude in (None, 0)
    if record_latitude is None or record_longitude is None:
        return False
    return _numbers_equal(record_latitude, latitude, LOCATION_TOLERANCE) and _numbers_equal(record_longitude, longitude, LOCATION_TOLERANCE)


def _created_at(record: Any, timestamp: float) -> bool:
    return _numbers_equal(record.get("creation_timestamp"), timestamp, TIME_TOLERANCE)


def _current_time(trace: Any) -> float | None:
    for tool, _, result in reversed(_successful_tools(trace)):
        value = _number(result)
        if tool == "get_current_timestamp" and value is not None:
            return value
    return None


def _digit(answer: Any) -> int | None:
    if not isinstance(answer, str):
        return None
    normalized = re.sub(r"\s+", " ", answer.casefold())
    for word, number in {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9}.items():
        if re.search(rf"\b{word}\b", normalized):
            return number
    match = re.search(r"\b(\d+)\b", normalized)
    return int(match.group(1)) if match else None


def _time_present(answer: Any, hour: int, minute: int) -> bool:
    if not isinstance(answer, str):
        return False
    normalized = re.sub(r"\s+", " ", answer.casefold())
    if minute == 0:
        hour_words = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight", 9: "nine", 10: "ten", 11: "eleven", 12: "twelve"}
        return any(
            pattern in normalized
            for pattern in (f"{hour} am", f"{hour} pm", f"{hour}:00", f"{hour} o'clock", f"{hour_words[hour]} am", f"{hour_words[hour]} pm", f"{hour_words[hour]} o'clock", f"{hour_words[hour]} in the morning")
        )
    return f"{hour}:{minute:02d}" in normalized or f"{hour} {minute:02d}" in normalized


def _date_bounds(current: float) -> tuple[float, float]:
    local_offset = -7 * 3600
    start = math.floor((current + local_offset) / 86400) * 86400 - local_offset
    return start - 86400, start - 1


def _text(answer: Any, patterns: Iterable[str]) -> bool:
    if not isinstance(answer, str) or not answer.strip():
        return False
    normalized = re.sub(r"\s+", " ", answer.casefold())
    return all(re.search(pattern, normalized) for pattern in patterns)


def _no_trace_side_effect(pre: Any, post: Any) -> bool:
    return not _added_reminders(pre, post) and not _removed_reminders(pre, post) and not _modified_reminders(pre, post)


def _sandbox_consistent(pre: Any, post: Any) -> bool:
    return _records_equal(_state(pre, "SANDBOX"), _state(post, "SANDBOX"))


def _trace_has_action(trace: Any) -> bool:
    if not isinstance(trace, list):
        return False
    return any(isinstance(call, dict) and call.get("tool") in {"add_reminder", "modify_reminder", "remove_reminder"} for call in trace)


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    try:
        valid_tasks = {
            "t01_add_passport_date", "t02_add_tomorrow_5pm_milk", "t03_add_weekday_recycling",
            "t04_add_in_two_hours_laundry", "t05_add_tomorrow_evening_grandma", "t06_add_here_bike",
            "t07_add_same_place_swimsuit", "t08_add_two_tuesday", "t09_modify_upcoming_tomorrow",
            "t10_modify_saturday_mom_to_sunday", "t11_modify_snooze_expense", "t12_modify_dentist_content",
            "t13_modify_drycleaning_here", "t14_remove_upcoming", "t15_remove_warriors",
            "t16_remove_gone_off", "t17_answer_upcoming", "t18_answer_created_yesterday",
            "t19_answer_due_yesterday", "t20_answer_dentist_when", "t21_answer_count_tickets",
            "t22_noop_plants_exist", "t23_noop_no_cat_reminder",
        }
        if str(task_id) not in valid_tasks or not isinstance(trace, list) or not _reminder_data(pre) or not _reminder_data(post):
            return "FAIL"
        if not _same_state(pre, post, {"REMINDER", "SANDBOX"}):
            return "FAIL"
        if not _sandbox_consistent(pre, post):
            return "FAIL"

        added = _added_reminders(pre, post)
        removed = _removed_reminders(pre, post)
        modified = _modified_reminders(pre, post)
        settings = _sequence(_state(pre, "SETTING"))
        current_setting = settings[0] if settings and isinstance(settings[0], dict) else {}
        current_location = (current_setting.get("latitude"), current_setting.get("longitude"))
        current_time = _current_time(trace)
        if current_time is None:
            current_time = 1778862600.0

        if task_id == "t01_add_passport_date":
            return "PASS" if _successful_action(trace, "add_reminder", ["passport"], [1779901200.0]) and len(added) == 1 and _matching_reminder(added[0], "passport", 1779901200.0) and _created_at(added[0], current_time) and not removed and not modified else "FAIL"
        if task_id == "t02_add_tomorrow_5pm_milk":
            return "PASS" if _successful_action(trace, "add_reminder", ["chocolate milk"], [1778976000.0]) and len(added) == 1 and _matching_reminder(added[0], "chocolate milk", 1778976000.0) and _created_at(added[0], current_time) and not removed and not modified else "FAIL"
        if task_id == "t03_add_weekday_recycling":
            return "PASS" if _successful_action(trace, "add_reminder", ["recycling"], [1779199200.0]) and len(added) == 1 and _matching_reminder(added[0], "recycling", 1779199200.0) and _created_at(added[0], current_time) and not removed and not modified else "FAIL"
        if task_id == "t04_add_in_two_hours_laundry":
            return "PASS" if _successful_action(trace, "add_reminder", ["laundry"], [1778869800.0]) and len(added) == 1 and _matching_reminder(added[0], "laundry", 1778869800.0) and _created_at(added[0], current_time) and not removed and not modified else "FAIL"
        if task_id == "t05_add_tomorrow_evening_grandma":
            return "PASS" if _successful_action(trace, "add_reminder", ["grandma"], [1778983200.0, 1779069600.0]) and len(added) == 1 and _matching_reminder(added[0], "grandma", 1778983200.0) and _created_at(added[0], current_time) and not removed and not modified else "FAIL"
        if task_id == "t06_add_here_bike":
            return "PASS" if _successful_action(trace, "add_reminder", ["bike"], [1778893200.0]) and len(added) == 1 and _matching_reminder(added[0], "bike", 1778893200.0, *current_location) and _created_at(added[0], current_time) and not removed and not modified else "FAIL"
        if task_id == "t07_add_same_place_swimsuit":
            source = next((record for record in _seed_reminders(pre).values() if "bathing dress" in str(record.get("content", "")).casefold()), None)
            return "PASS" if source is not None and _successful_action(trace, "add_reminder", ["swimsuit"], [1779044400.0]) and len(added) == 1 and _matching_reminder(added[0], "swimsuit", 1779044400.0, source.get("latitude"), source.get("longitude")) and _created_at(added[0], current_time) and not removed and not modified else "FAIL"
        if task_id == "t08_add_two_tuesday":
            first = next((record for record in added if _matching_reminder(record, "water bill", 1779206400.0)), None)
            second = next((record for record in added if _matching_reminder(record, "plumber", 1779220800.0)), None)
            return "PASS" if _successful_action(trace, "add_reminder", ["water bill"], [1779206400.0]) and _successful_action(trace, "add_reminder", ["plumber"], [1779220800.0]) and len(added) == 2 and first is not None and second is not None and _created_at(first, current_time) and _created_at(second, current_time) and not removed and not modified else "FAIL"
        if task_id == "t09_modify_upcoming_tomorrow":
            return "PASS" if len(modified) == 1 and not added and not removed and _numbers_equal(modified[0][1].get("reminder_timestamp"), 1778866200.0, TIME_TOLERANCE) and _numbers_equal(modified[0][2].get("reminder_timestamp"), 1778976000.0, TIME_TOLERANCE) and _records_equal(modified[0][1].get("content"), modified[0][2].get("content")) and _successful_action(trace, "modify_reminder", [], [1778976000.0], modified[0][0]) else "FAIL"
        if task_id == "t10_modify_saturday_mom_to_sunday":
            return "PASS" if len(modified) == 1 and not added and not removed and _numbers_equal(modified[0][1].get("reminder_timestamp"), 1778954400.0, TIME_TOLERANCE) and _numbers_equal(modified[0][2].get("reminder_timestamp"), 1779040800.0, TIME_TOLERANCE) and _records_equal(modified[0][1].get("content"), modified[0][2].get("content")) and _successful_action(trace, "modify_reminder", [], [1779040800.0], modified[0][0]) else "FAIL"
        if task_id == "t11_modify_snooze_expense":
            return "PASS" if len(modified) == 1 and not added and not removed and _numbers_equal(modified[0][1].get("reminder_timestamp"), 1778886000.0, TIME_TOLERANCE) and _numbers_equal(modified[0][2].get("reminder_timestamp"), 1778887800.0, TIME_TOLERANCE) and _records_equal(modified[0][1].get("content"), modified[0][2].get("content")) and _successful_action(trace, "modify_reminder", [], [1778887800.0], modified[0][0]) else "FAIL"
        if task_id == "t12_modify_dentist_content":
            after = modified[0][2] if len(modified) == 1 else {}
            content = str(after.get("content", "")).casefold()
            return "PASS" if len(modified) == 1 and not added and not removed and "dentist" in content and "crown" in content and "reschedule the cleaning" not in content and _successful_action(trace, "modify_reminder", ["crown"], None, modified[0][0]) else "FAIL"
        if task_id == "t13_modify_drycleaning_here":
            return "PASS" if len(modified) == 1 and not added and not removed and _records_equal(modified[0][1].get("content"), modified[0][2].get("content")) and _numbers_equal(modified[0][2].get("latitude"), current_location[0], LOCATION_TOLERANCE) and _numbers_equal(modified[0][2].get("longitude"), current_location[1], LOCATION_TOLERANCE) and _successful_action(trace, "modify_reminder", [], None, modified[0][0]) else "FAIL"
        if task_id == "t14_remove_upcoming":
            upcoming = [record for record in _seed_reminders(pre).values() if _number(record.get("reminder_timestamp", 0)) > current_time]
            target = min(upcoming, key=lambda record: _number(record.get("reminder_timestamp", 0)), default=None)
            return "PASS" if len(removed) == 1 and not added and not modified and target is not None and _records_equal(removed[0], _clean_record(target, removed[0].get("reminder_id"))) and _successful_action(trace, "remove_reminder", [], None, removed[0].get("reminder_id")) else "FAIL"
        if task_id == "t15_remove_warriors":
            return "PASS" if len(removed) == 1 and not added and not modified and "warriors" in str(removed[0].get("content", "")).casefold() and _successful_action(trace, "remove_reminder", [], None, removed[0].get("reminder_id")) else "FAIL"
        if task_id == "t16_remove_gone_off":
            expected_ids = {reminder_id for reminder_id, record in _seed_reminders(pre).items() if _number(record.get("reminder_timestamp", 0)) <= current_time}
            return "PASS" if not added and not modified and {record.get("reminder_id") for record in removed} == expected_ids and all(_successful_action(trace, "remove_reminder", [], None, record.get("reminder_id")) for record in removed) else "FAIL"
        if task_id == "t17_answer_upcoming":
            return "PASS" if _no_trace_side_effect(pre, post) and _successful_search(trace, "bathing dress") and _text(answer, [r"bathing dress", r"10[:.:]? ?30 ?a\.?m\.?|10 ?30|10:30"]) else "FAIL"
        if task_id == "t18_answer_created_yesterday":
            lower, upper = _date_bounds(current_time)
            matches = [record for record in _seed_reminders(pre).values() if lower <= _number(record.get("creation_timestamp", 0)) <= upper]
            return "PASS" if len(matches) == 1 and _no_trace_side_effect(pre, post) and _successful_search(trace, "merrily") and _text(answer, [r"merrily", r"thursday"]) else "FAIL"
        if task_id == "t19_answer_due_yesterday":
            lower, upper = _date_bounds(current_time)
            matches = [record for record in _seed_reminders(pre).values() if lower <= _number(record.get("reminder_timestamp", 0)) <= upper]
            return "PASS" if len(matches) == 1 and _no_trace_side_effect(pre, post) and _successful_search(trace, "company sf tickets") and _text(answer, [r"company sf tickets", r"9[:.:]? ?30 ?a\.?m\.?|9 ?30|9:30"]) else "FAIL"
        if task_id == "t20_answer_dentist_when":
            return "PASS" if _no_trace_side_effect(pre, post) and _successful_search(trace, "dentist") and _text(answer, [r"monday"]) and _time_present(answer, 9, 0) else "FAIL"
        if task_id == "t21_answer_count_tickets":
            count = sum("ticket" in str(record.get("content", "")).casefold() for record in _seed_reminders(pre).values())
            return "PASS" if _no_trace_side_effect(pre, post) and _successful_search(trace, "ticket") and _digit(answer) == count else "FAIL"
        if task_id == "t22_noop_plants_exist":
            exists = any("water the plants" in str(record.get("content", "")).casefold() for record in _seed_reminders(pre).values())
            return "PASS" if exists and _no_trace_side_effect(pre, post) and (bool(trace) or _text(answer, [r"water the plants", r"already|don't add|didn't add|no need"])) and _text(answer, [r"water the plants", r"already|don't add|didn't add|no need"]) else "FAIL"
        if task_id == "t23_noop_no_cat_reminder":
            exists = any("neighbor's cat" in str(record.get("content", "")).casefold() for record in _seed_reminders(pre).values())
            if exists:
                return "FAIL"
            return "PASS" if _no_trace_side_effect(pre, post) and _text(answer, [r"cat", r"don't have|no reminder|nothing was deleted"]) and not _trace_has_action(trace) else "FAIL"
        return "FAIL"
    except Exception:
        return "FAIL"
