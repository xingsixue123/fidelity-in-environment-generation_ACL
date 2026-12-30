"""Deterministic verifier for the reminder-app tool-use environment."""

from __future__ import annotations

import datetime as _dt
import math
import re
import unicodedata
from collections.abc import Mapping
from typing import Any
from zoneinfo import ZoneInfo


_TZ = ZoneInfo("America/Los_Angeles")
_MONTHS = {
    1: "january",
    2: "february",
    3: "march",
    4: "april",
    5: "may",
    6: "june",
    7: "july",
    8: "august",
    9: "september",
    10: "october",
    11: "november",
    12: "december",
}
_WEEKDAYS = {
    1: "monday",
    2: "tuesday",
    3: "wednesday",
    4: "thursday",
    5: "friday",
    6: "saturday",
    7: "sunday",
}
_ALLOWED_TOOLS = {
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
_ADD_TASKS = {
    "t01_add_passport_date",
    "t02_add_tomorrow_5pm_milk",
    "t03_add_weekday_recycling",
    "t04_add_in_two_hours_laundry",
    "t05_add_tomorrow_evening_grandma",
    "t06_add_here_bike",
    "t07_add_same_place_swimsuit",
    "t08_add_two_tuesday",
}
_MODIFY_TASKS = {
    "t09_modify_upcoming_tomorrow",
    "t10_modify_saturday_mom_to_sunday",
    "t11_modify_snooze_expense",
    "t12_modify_dentist_content",
    "t13_modify_drycleaning_here",
}
_REMOVE_TASKS = {
    "t14_remove_upcoming",
    "t15_remove_warriors",
    "t16_remove_gone_off",
}
_NO_SIDE_EFFECT_TASKS = {
    "t17_answer_upcoming",
    "t18_answer_created_yesterday",
    "t19_answer_due_yesterday",
    "t20_answer_dentist_when",
    "t21_answer_count_tickets",
    "t22_noop_plants_exist",
    "t23_noop_no_cat_reminder",
}


def _fail() -> str:
    return "FAIL"


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _float(value: Any) -> float | None:
    if _is_number(value):
        return float(value)
    if isinstance(value, str):
        try:
            parsed = float(value.strip())
        except (TypeError, ValueError, OverflowError):
            return None
        return parsed if math.isfinite(parsed) else None
    return None


def _text(value: Any) -> str:
    return value


def _norm(value: Any) -> str:
    if not isinstance(value, str):
        return ""
    value = unicodedata.normalize("NFKD", value)
    value = "".join(char for char in value if not unicodedata.combining(char))
    value = value.lower().replace("’", "'")
    return " ".join(value.split())


def _tokens(value: Any) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", _norm(value)))


def _has_all(text: Any, required: set[str] | list[str] | tuple[str, ...]) -> bool:
    tokens = _tokens(text)
    for token in required:
        if token not in tokens and token + "s" not in tokens and token + "es" not in tokens:
            return False
    return True


def _has_any(text: Any, choices: set[str] | list[str] | tuple[str, ...]) -> bool:
    return bool(set(choices).intersection(_tokens(text)))


def _same_content(left: Any, right: str) -> bool:
    return _norm(left) == _norm(right)


def _loc_equal(left: Any, right: Any, tolerance: float = 1e-6) -> bool:
    if left is None or right is None:
        return left is None and right is None
    left_value = _float(left)
    right_value = _float(right)
    return left_value is not None and right_value is not None and abs(left_value - right_value) <= tolerance


def _rows_equal(left: Any, right: Any) -> bool:
    if left is None or right is None:
        return left is None and right is None
    if _is_number(left) and _is_number(right):
        return math.isclose(float(left), float(right), rel_tol=0.0, abs_tol=1e-6)
    if isinstance(left, Mapping) and isinstance(right, Mapping):
        if set(left) != set(right):
            return False
        return all(_rows_equal(left[key], right[key]) for key in left)
    if isinstance(left, list) and isinstance(right, list):
        return len(left) == len(right) and all(_rows_equal(a, b) for a, b in zip(left, right))
    return left == right


def _extract_reminders(state: Any) -> list[dict[str, Any]] | None:
    if not isinstance(state, Mapping):
        return None
    reminder = state.get("REMINDER")
    if not isinstance(reminder, Mapping):
        return None
    columns = reminder.get("columns")
    rows: list[Any] = []
    if "seed" in reminder:
        seed = reminder.get("seed")
        if isinstance(seed, Mapping):
            for reminder_id, row in seed.items():
                if isinstance(row, Mapping) and not row.get("reminder_id"):
                    merged = dict(row)
                    merged["reminder_id"] = reminder_id
                    rows.append(merged)
                else:
                    rows.append(row)
        elif isinstance(seed, list):
            rows.extend(seed)
        elif seed is not None:
            return None
        extra = reminder.get("new")
        if isinstance(extra, Mapping):
            for reminder_id, row in extra.items():
                if isinstance(row, Mapping) and not row.get("reminder_id"):
                    merged = dict(row)
                    merged["reminder_id"] = reminder_id
                    rows.append(merged)
                else:
                    rows.append(row)
        elif isinstance(extra, list):
            rows.extend(extra)
        elif extra not in (None, []):
            return None
    elif isinstance(reminder.get("rows"), list):
        rows = reminder["rows"]
    else:
        return None

    parsed_rows: list[dict[str, Any]] = []
    for row in rows:
        if isinstance(row, Mapping):
            parsed = dict(row)
        elif isinstance(row, (list, tuple)) and isinstance(columns, list):
            if len(row) != len(columns):
                return None
            parsed = dict(zip(columns, row))
        else:
            return None
        if "reminder_id" not in parsed or parsed["reminder_id"] is None:
            return None
        if not isinstance(parsed.get("content"), str):
            return None
        if _float(parsed.get("creation_timestamp")) is None:
            return None
        if _float(parsed.get("reminder_timestamp")) is None:
            return None
        parsed_rows.append(parsed)

    ids = [row["reminder_id"] for row in parsed_rows]
    if len(ids) != len(set(ids)):
        return None
    anomalies = reminder.get("id_anomalies")
    if anomalies not in (None, []):
        return None
    return parsed_rows


def _row_by_content(rows: list[dict[str, Any]], content: str, timestamp: float | None = None) -> dict[str, Any] | None:
    matches = [row for row in rows if _same_content(row.get("content"), content)]
    if timestamp is not None:
        matches = [row for row in matches if _float(row.get("reminder_timestamp")) == timestamp]
    return matches[0] if len(matches) == 1 else None


def _content_matches(content: Any, required: list[str], prohibited: list[str] | None = None) -> bool:
    if not _has_all(content, required):
        return False
    if prohibited and _has_any(content, prohibited):
        return False
    return True


def _local_datetime(timestamp: float) -> _dt.datetime:
    return _dt.datetime.fromtimestamp(timestamp, _TZ)


def _date_mentioned(answer: Any, timestamp: float, allow_weekday: bool = True) -> bool:
    value = _norm(answer)
    if not value:
        return False
    local = _local_datetime(timestamp)
    month = local.month
    day = local.day
    year = local.year
    month_name = _MONTHS[month]
    month_abbrev = month_name[:3]
    date_patterns = [
        rf"\b{year}\s*[-/]\s*{month:02d}\s*[-/]\s*{day:02d}\b",
        rf"\b{month:02d}\s*[-/]\s*{day:02d}(?:\s*[-/]\s*{year})?\b",
        rf"\b{month}\s*[-/]\s*{day}(?:\s*[-/]\s*{year})?\b",
        rf"\b{month_name}\s+{day}(?:st|nd|rd|th)?(?:\s*,?\s*{year})?\b",
        rf"\b{month_abbrev}\s+{day}(?:st|nd|rd|th)?(?:\s*,?\s*{year})?\b",
        rf"\b{day}(?:st|nd|rd|th)?\s+{month_name}(?:\s*,?\s*{year})?\b",
        rf"\b{day}(?:st|nd|rd|th)?\s+{month_abbrev}(?:\s*,?\s*{year})?\b",
    ]
    if allow_weekday:
        date_patterns.append(rf"\b{_WEEKDAYS[local.isoweekday()]}\b")
    return any(re.search(pattern, value) for pattern in date_patterns)


def _time_mentioned(answer: Any, timestamp: float) -> bool:
    value = _norm(answer)
    if not value:
        return False
    local = _local_datetime(timestamp)
    hour = local.hour % 12 or 12
    minute = local.minute
    am_pm = "am" if local.hour < 12 else "pm"
    if minute:
        minute_part = rf"(?:\s*:\s*{minute:02d}|\s+{minute:02d})"
    else:
        minute_part = r"(?:\s*:\s*00)?"
    patterns = [
        rf"\b{hour}{minute_part}\s*{am_pm}\b",
        rf"\b{hour:02d}{minute_part}\s*{am_pm}\b",
        rf"\b{local.hour:02d}{minute_part}\b",
        rf"\b{local.hour}{minute_part}\b",
        rf"\b{hour}\s+o'?clock\b",
    ]
    if minute == 0:
        patterns.extend([r"\bnoon\b", r"\bmidnight\b"])
    return any(re.search(pattern, value) for pattern in patterns)


def _setting(state: Mapping[str, Any]) -> dict[str, Any]:
    settings = state.get("SETTING")
    if isinstance(settings, list) and len(settings) == 1 and isinstance(settings[0], Mapping):
        return dict(settings[0])
    return {}


def _successful_calls(trace: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], bool]:
    if not isinstance(trace, list):
        return [], False
    valid = True
    calls: list[dict[str, Any]] = []
    for call in trace:
        if not isinstance(call, Mapping) or not isinstance(call.get("tool"), str) or not isinstance(call.get("args"), Mapping):
            valid = False
            continue
        if call.get("ok") is False:
            continue
        if call.get("ok") is True or "ok" not in call:
            if call["tool"] not in _ALLOWED_TOOLS:
                if call.get("ok") is True:
                    valid = False
                continue
            if "ok" not in call and not _call_args_valid(call["tool"], call["args"]):
                continue
            calls.append(dict(call))
    return calls, valid


def _now_from_trace(calls: list[dict[str, Any]]) -> float | None:
    for call in calls:
        if call.get("tool") == "get_current_timestamp":
            timestamp = _float(call.get("result"))
            if timestamp is not None:
                return timestamp
    return None


def _call_args_valid(tool: str, args: Mapping[str, Any]) -> bool:
    def number(value: Any) -> bool:
        return _is_number(value)

    def optional_number(value: Any) -> bool:
        return value is None or number(value)

    if tool == "add_reminder":
        return isinstance(args.get("content"), str) and number(args.get("reminder_timestamp"))
    if tool == "modify_reminder":
        if not isinstance(args.get("reminder_id"), str):
            return False
        if "content" in args and args["content"] is not None and not isinstance(args["content"], str):
            return False
        if "reminder_timestamp" in args and not optional_number(args["reminder_timestamp"]):
            return False
        return optional_number(args.get("latitude")) and optional_number(args.get("longitude"))
    if tool == "remove_reminder":
        return isinstance(args.get("reminder_id"), str)
    if tool == "search_reminder":
        if "content" in args and args["content"] is not None and not isinstance(args["content"], str):
            return False
        for key in (
            "creation_timestamp_lowerbound",
            "creation_timestamp_upperbound",
            "reminder_timestamp_lowerbound",
            "reminder_timestamp_upperbound",
        ):
            if key in args and not optional_number(args[key]):
                return False
        return optional_number(args.get("latitude")) and optional_number(args.get("longitude"))
    if tool in {"get_current_timestamp", "get_current_location"}:
        return True
    if tool == "timestamp_to_datetime_info":
        return number(args.get("timestamp"))
    if tool == "datetime_info_to_timestamp":
        return all(
            isinstance(args.get(key), int) and not isinstance(args.get(key), bool)
            for key in ("year", "month", "day", "hour", "minute", "second")
        )
    if tool == "shift_timestamp":
        return number(args.get("timestamp")) and all(
            optional_number(args.get(key))
            for key in ("weeks", "days", "hours", "minutes", "seconds")
        )
    return False


def _other_state_unchanged(pre: Mapping[str, Any], post: Mapping[str, Any]) -> bool:
    if not isinstance(pre, Mapping) or not isinstance(post, Mapping):
        return False
    if set(pre) != set(post):
        return False
    for key in pre:
        if key in {"REMINDER", "SANDBOX"}:
            continue
        if not _rows_equal(pre[key], post[key]):
            return False
    return True


def _added_rows(pre_rows: list[dict[str, Any]], post_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    pre_ids = {row["reminder_id"] for row in pre_rows}
    return [row for row in post_rows if row["reminder_id"] not in pre_ids]


def _same_expected_row(row: Mapping[str, Any], expected: Mapping[str, Any]) -> bool:
    for key, value in expected.items():
        if key == "content":
            if not _same_content(row.get(key), str(value)):
                return False
        elif key in {"latitude", "longitude"}:
            if not _loc_equal(row.get(key), value):
                return False
        elif not _rows_equal(row.get(key), value):
            return False
    return True


def _match_single_added(
    added: list[dict[str, Any]],
    timestamp: float,
    content_required: list[str],
    content_prohibited: list[str] | None = None,
    latitude: Any = None,
    longitude: Any = None,
) -> bool:
    if len(added) != 1:
        return False
    row = added[0]
    if _float(row.get("reminder_timestamp")) != timestamp:
        return False
    if not _content_matches(row.get("content"), content_required, content_prohibited):
        return False
    if not _loc_equal(row.get("latitude"), latitude) or not _loc_equal(row.get("longitude"), longitude):
        return False
    return _is_number(row.get("creation_timestamp"))


def _check_additions(
    task_id: str,
    pre: Mapping[str, Any],
    post: Mapping[str, Any],
    pre_rows: list[dict[str, Any]],
    post_rows: list[dict[str, Any]],
    now: float,
) -> bool:
    if not _other_state_unchanged(pre, post):
        return False
    added = _added_rows(pre_rows, post_rows)
    if len(post_rows) != len(pre_rows) + len(added):
        return False
    location = _setting(pre)
    current_latitude = location.get("latitude")
    current_longitude = location.get("longitude")

    if task_id == "t01_add_passport_date":
        return _match_single_added(added, 1779901200.0, ["renew", "passport"])
    if task_id == "t02_add_tomorrow_5pm_milk":
        if len(added) != 1:
            return False
        row = added[0]
        return (
            _float(row.get("reminder_timestamp")) == 1778976000.0
            and _has_all(row.get("content"), ["chocolate", "milk"])
            and _loc_equal(row.get("latitude"), None)
            and _loc_equal(row.get("longitude"), None)
        )
    if task_id == "t03_add_weekday_recycling":
        return _match_single_added(added, 1779199200.0, ["take", "out", "recycling"])
    if task_id == "t04_add_in_two_hours_laundry":
        return _match_single_added(added, now + 7200.0, ["move", "laundry", "dryer"])
    if task_id == "t05_add_tomorrow_evening_grandma":
        if len(added) != 1:
            return False
        row = added[0]
        timestamp = _float(row.get("reminder_timestamp"))
        local = _local_datetime(timestamp) if timestamp is not None else None
        expected_day = _local_datetime(now).date() + _dt.timedelta(days=1)
        if (
            timestamp is None
            or local is None
            or local.date() != expected_day
            or not (17 <= local.hour <= 20)
            or not _content_matches(row.get("content"), ["call", "grandma"])
            or not _loc_equal(row.get("latitude"), None)
            or not _loc_equal(row.get("longitude"), None)
            or not _is_number(row.get("creation_timestamp"))
        ):
            return False
        return True
    if task_id == "t06_add_here_bike":
        return _match_single_added(
            added,
            1778893200.0,
            ["lock", "bike"],
            None,
            current_latitude,
            current_longitude,
        )
    if task_id == "t07_add_same_place_swimsuit":
        source = _row_by_content(pre_rows, "Buy a nice rich navy bathing dress")
        if source is None:
            return False
        return _match_single_added(
            added,
            1779044400.0,
            ["return", "swimsuit"],
            None,
            source.get("latitude"),
            source.get("longitude"),
        )
    if task_id == "t08_add_two_tuesday":
        if len(added) != 2:
            return False
        water = [row for row in added if _float(row.get("reminder_timestamp")) == 1779206400.0]
        plumber = [row for row in added if _float(row.get("reminder_timestamp")) == 1779220800.0]
        if len(water) != 1 or len(plumber) != 1:
            return False
        return _content_matches(water[0].get("content"), ["pay", "water", "bill"]) and _content_matches(
            plumber[0].get("content"), ["call", "plumber"]
        )
    return False


def _check_modifications(
    task_id: str,
    pre: Mapping[str, Any],
    post: Mapping[str, Any],
    pre_rows: list[dict[str, Any]],
    post_rows: list[dict[str, Any]],
) -> bool:
    if not _other_state_unchanged(pre, post):
        return False
    if {row["reminder_id"] for row in pre_rows} != {row["reminder_id"] for row in post_rows}:
        return False
    post_by_id = {row["reminder_id"]: row for row in post_rows}
    changed_ids = [row["reminder_id"] for row in post_rows if not _rows_equal(row, next(item for item in pre_rows if item["reminder_id"] == row["reminder_id"]))]
    if len(changed_ids) != 1:
        return False
    before = next(row for row in pre_rows if row["reminder_id"] == changed_ids[0])
    after = post_by_id[changed_ids[0]]

    if task_id == "t09_modify_upcoming_tomorrow":
        target = _row_by_content(pre_rows, "Buy a nice rich navy bathing dress")
        if target is None or target["reminder_id"] != changed_ids[0]:
            return False
        return (
            _float(after.get("reminder_timestamp")) == 1778976000.0
            and _same_content(after.get("content"), "Buy a nice rich navy bathing dress")
            and _loc_equal(after.get("latitude"), before.get("latitude"))
            and _loc_equal(after.get("longitude"), before.get("longitude"))
        )
    if task_id == "t10_modify_saturday_mom_to_sunday":
        target = _row_by_content(pre_rows, "Call mom", 1778954400.0)
        if target is None or target["reminder_id"] != changed_ids[0]:
            return False
        return (
            _float(after.get("reminder_timestamp")) == 1779040800.0
            and _same_content(after.get("content"), "Call mom")
            and _loc_equal(after.get("latitude"), before.get("latitude"))
            and _loc_equal(after.get("longitude"), before.get("longitude"))
        )
    if task_id == "t11_modify_snooze_expense":
        target = _row_by_content(pre_rows, "Submit expense report")
        if target is None or target["reminder_id"] != changed_ids[0]:
            return False
        return (
            _float(after.get("reminder_timestamp")) == 1778887800.0
            and _same_content(after.get("content"), "Submit expense report")
            and _loc_equal(after.get("latitude"), before.get("latitude"))
            and _loc_equal(after.get("longitude"), before.get("longitude"))
        )
    if task_id == "t12_modify_dentist_content":
        target = _row_by_content(pre_rows, "Call the dentist to reschedule the cleaning")
        if target is None or target["reminder_id"] != changed_ids[0]:
            return False
        return (
            _float(after.get("reminder_timestamp")) == _float(before.get("reminder_timestamp"))
            and _content_matches(after.get("content"), ["call", "dentist", "crown"], ["reschedule", "cleaning"])
            and _loc_equal(after.get("latitude"), before.get("latitude"))
            and _loc_equal(after.get("longitude"), before.get("longitude"))
        )
    if task_id == "t13_modify_drycleaning_here":
        target = _row_by_content(pre_rows, "Pick up dry cleaning")
        if target is None or target["reminder_id"] != changed_ids[0]:
            return False
        setting = _setting(pre)
        return (
            _float(after.get("reminder_timestamp")) == _float(before.get("reminder_timestamp"))
            and _same_content(after.get("content"), "Pick up dry cleaning")
            and _loc_equal(after.get("latitude"), setting.get("latitude"))
            and _loc_equal(after.get("longitude"), setting.get("longitude"))
        )
    return False


def _check_removals(
    task_id: str,
    pre: Mapping[str, Any],
    post: Mapping[str, Any],
    pre_rows: list[dict[str, Any]],
    post_rows: list[dict[str, Any]],
    now: float,
) -> bool:
    if not _other_state_unchanged(pre, post):
        return False
    pre_ids = {row["reminder_id"] for row in pre_rows}
    post_ids = {row["reminder_id"] for row in post_rows}
    if not pre_ids.issuperset(post_ids):
        return False

    if task_id == "t14_remove_upcoming":
        target = _row_by_content(pre_rows, "Buy a nice rich navy bathing dress")
        if target is None or pre_ids - post_ids != {target["reminder_id"]}:
            return False
        return True
    if task_id == "t15_remove_warriors":
        target = _row_by_content(pre_rows, "Buy tickets for the Warriors game")
        if target is None or pre_ids - post_ids != {target["reminder_id"]}:
            return False
        return True
    if task_id == "t16_remove_gone_off":
        expected_removed_ids = {
            row["reminder_id"] for row in pre_rows if (_float(row.get("reminder_timestamp")) or 0.0) <= now
        }
        return pre_ids - post_ids == expected_removed_ids
    return False


def _answer_passes(task_id: str, answer: Any) -> bool:
    if task_id in _ADD_TASKS or task_id in _MODIFY_TASKS or task_id in _REMOVE_TASKS:
        return True
    if not isinstance(answer, str) or not answer.strip():
        return False
    value = _norm(answer)
    if task_id == "t17_answer_upcoming":
        return _has_all(value, ["bathing", "dress"]) and not _has_any(value, {"merrily"})
    if task_id == "t18_answer_created_yesterday":
        return _has_all(value, ["merrily"]) and _has_any(value, {"buy", "tickets", "ticket"})
    if task_id == "t19_answer_due_yesterday":
        return _has_all(value, ["company", "sf", "tickets"])
    if task_id == "t20_answer_dentist_when":
        timestamp = 1779120000.0
        return _date_mentioned(value, timestamp, allow_weekday=True) and _time_mentioned(value, timestamp)
    if task_id == "t21_answer_count_tickets":
        return bool(re.search(r"\b3\b|\bthree\b", value))
    if task_id == "t22_noop_plants_exist":
        negative = bool(
            re.search(
                r"\b(already|no new|not add|did not add|didn't add|no need|nothing to add|left it)\b",
                value,
            )
        )
        return negative and _has_all(value, ["water", "plant"])
    if task_id == "t23_noop_no_cat_reminder":
        negative = bool(
            re.search(r"\b(no|not|none|nothing|no one|didn't|did not)\b", value)
        )
        return negative and _has_all(value, ["cat"])
    return True


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return "PASS" or "FAIL" for one finished episode."""
    try:
        if not isinstance(task_id, str):
            return _fail()
        if not (
            task_id in _ADD_TASKS
            or task_id in _MODIFY_TASKS
            or task_id in _REMOVE_TASKS
            or task_id in _NO_SIDE_EFFECT_TASKS
        ):
            return _fail()

        pre_rows = _extract_reminders(pre)
        post_rows = _extract_reminders(post)
        if pre_rows is None or post_rows is None:
            return _fail()

        calls, trace_valid = _successful_calls(trace)
        if not trace_valid:
            return _fail()
        now = _now_from_trace(calls)
        if now is None:
            now = 1778862600.0

        if task_id in _ADD_TASKS:
            state_ok = _check_additions(task_id, pre, post, pre_rows, post_rows, now)
        elif task_id in _MODIFY_TASKS:
            state_ok = _check_modifications(task_id, pre, post, pre_rows, post_rows)
        elif task_id in _REMOVE_TASKS:
            state_ok = _check_removals(task_id, pre, post, pre_rows, post_rows, now)
        else:
            state_ok = _other_state_unchanged(pre, post) and pre_rows == post_rows
        if not state_ok:
            return _fail()
        return "PASS" if _answer_passes(task_id, answer) else _fail()
    except Exception:
        return _fail()
