"""Outcome-based verifier for the reminder environment tasks."""

from __future__ import annotations

import math
import re
from datetime import datetime, timedelta, timezone
from typing import Any, Callable

try:
    from zoneinfo import ZoneInfo

    LOCAL_TZ = ZoneInfo("America/Los_Angeles")
except Exception:
    LOCAL_TZ = timezone(timedelta(hours=-7), "PDT")

DEFAULT_NOW = 1778862600.0
TIME_TOL = 1.0
LOC_TOL = 1e-4
DEFAULT_CURRENT_LOCATION = (37.334606, -122.009102)
DEFAULT_BATHING_LOCATION = (37.3237926356735, -122.03961770355414)


def _is_num(value: Any) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(float(value))
    )


def _get_now(state: Any) -> float:
    if isinstance(state, dict):
        for key in ("NOW", "now", "current_timestamp", "current_time", "clock_now"):
            value = state.get(key)
            if _is_num(value):
                return float(value)
        setting = state.get("SETTING")
        if isinstance(setting, list) and setting and isinstance(setting[0], dict):
            for key in ("current_timestamp", "now", "current_time", "clock_now", "timestamp"):
                value = setting[0].get(key)
                if _is_num(value):
                    return float(value)
    return DEFAULT_NOW


def _date_ts(year: int, month: int, day: int, hour: int = 0, minute: int = 0, second: int = 0) -> float:
    return datetime(year, month, day, hour, minute, second, tzinfo=LOCAL_TZ).timestamp()


def _combine_ts(date_value: Any, hour: int, minute: int = 0, second: int = 0) -> float:
    return datetime(
        date_value.year,
        date_value.month,
        date_value.day,
        hour,
        minute,
        second,
        tzinfo=LOCAL_TZ,
    ).timestamp()


def _local_dt(timestamp: float) -> datetime:
    return datetime.fromtimestamp(float(timestamp), LOCAL_TZ)


def _next_weekday_ts(now_dt: datetime, isoweekday: int, hour: int, minute: int = 0, second: int = 0) -> float:
    days_ahead = (isoweekday - now_dt.isoweekday()) % 7
    candidate_date = now_dt.date() + timedelta(days=days_ahead)
    candidate = _combine_ts(candidate_date, hour, minute, second)
    if candidate <= now_dt.timestamp():
        next_date = candidate_date + timedelta(days=7)
        candidate = _combine_ts(next_date, hour, minute, second)
    return candidate


def _this_year_ts(now_dt: datetime, month: int, day: int, hour: int, minute: int = 0, second: int = 0) -> float:
    candidate = _date_ts(now_dt.year, month, day, hour, minute, second)
    if candidate < now_dt.timestamp():
        candidate = _date_ts(now_dt.year + 1, month, day, hour, minute, second)
    return candidate


def _current_location(state: Any) -> tuple[float, float]:
    if isinstance(state, dict):
        setting = state.get("SETTING")
        if isinstance(setting, list) and setting and isinstance(setting[0], dict):
            item = setting[0]
            lat = item.get("latitude")
            lon = item.get("longitude")
            if _is_num(lat) and _is_num(lon):
                return float(lat), float(lon)
    return DEFAULT_CURRENT_LOCATION


def _parse_reminders(state: Any) -> dict[str, dict[str, Any]]:
    result: dict[str, dict[str, Any]] = {}
    if not isinstance(state, dict):
        return result
    section = state.get("REMINDER")

    def add(rid: Any, row: Any) -> None:
        if not isinstance(row, dict):
            return
        if rid is None:
            rid = row.get("reminder_id", row.get("id"))
        if rid is None:
            rid = f"__synthetic_{len(result)}"
        result[str(rid)] = {
            "content": row.get("content"),
            "creation_timestamp": row.get("creation_timestamp"),
            "reminder_timestamp": row.get("reminder_timestamp"),
            "latitude": row.get("latitude"),
            "longitude": row.get("longitude"),
        }

    if isinstance(section, dict):
        seed = section.get("seed")
        if isinstance(seed, dict):
            for rid, row in seed.items():
                add(rid, row)
        elif isinstance(seed, list):
            for row in seed:
                if isinstance(row, dict):
                    add(row.get("reminder_id", row.get("id")), row)

        new = section.get("new")
        if isinstance(new, dict):
            for rid, row in new.items():
                add(rid, row)
        elif isinstance(new, list):
            for row in new:
                if isinstance(row, dict):
                    rid = row.get("reminder_id", row.get("id"))
                    add(rid, row)
    elif isinstance(section, list):
        for row in section:
            if isinstance(row, dict):
                add(row.get("reminder_id", row.get("id")), row)
    return result


def _content_norm(value: Any) -> str:
    if not isinstance(value, str):
        return ""
    text = value.lower().replace("\u2019", "'").replace("\u2018", "'")
    text = re.sub(r"\s+", " ", text).strip()
    return text.rstrip(" .!?;:")


def _content_eq(left: Any, right: Any) -> bool:
    if isinstance(left, str) and isinstance(right, str):
        return _content_norm(left) == _content_norm(right)
    return left == right


def _num_close(left: Any, right: Any, tolerance: float) -> bool:
    if left is None or right is None:
        return left is None and right is None
    if not (_is_num(left) and _is_num(right)):
        return False
    return abs(float(left) - float(right)) <= tolerance


def _loc_equal(
    lat1: Any,
    lon1: Any,
    lat2: Any,
    lon2: Any,
    tolerance: float = LOC_TOL,
) -> bool:
    for left, right in ((lat1, lat2), (lon1, lon2)):
        if left is None or right is None:
            if left is not None or right is not None:
                return False
        else:
            if not (_is_num(left) and _is_num(right)):
                return False
            if abs(float(left) - float(right)) > tolerance:
                return False
    return True


def _other_sections_equal(pre: Any, post: Any) -> bool:
    if not isinstance(pre, dict) or not isinstance(post, dict):
        return False
    pre_keys = set(pre) - {"REMINDER"}
    post_keys = set(post) - {"REMINDER"}
    if pre_keys != post_keys:
        return False
    return all(pre[key] == post[key] for key in pre_keys)


def _full_maps_equal(pre_map: dict[str, dict[str, Any]], post_map: dict[str, dict[str, Any]]) -> bool:
    if set(pre_map) != set(post_map):
        return False
    for rid, pre_row in pre_map.items():
        post_row = post_map[rid]
        if not _content_eq(pre_row.get("content"), post_row.get("content")):
            return False
        if not _num_close(pre_row.get("creation_timestamp"), post_row.get("creation_timestamp"), 1e-6):
            return False
        if not _num_close(pre_row.get("reminder_timestamp"), post_row.get("reminder_timestamp"), 1e-6):
            return False
        if not _loc_equal(
            pre_row.get("latitude"),
            pre_row.get("longitude"),
            post_row.get("latitude"),
            post_row.get("longitude"),
            1e-6,
        ):
            return False
    return True


def _find_rows(
    pre_map: dict[str, dict[str, Any]],
    predicate: Callable[[str], bool],
) -> list[tuple[str, dict[str, Any]]]:
    found: list[tuple[str, dict[str, Any]]] = []
    for rid, row in pre_map.items():
        if predicate(_content_norm(row.get("content"))):
            found.append((rid, row))
    return found


def _find_one(
    pre_map: dict[str, dict[str, Any]],
    predicate: Callable[[str], bool],
) -> tuple[str, dict[str, Any]] | None:
    rows = _find_rows(pre_map, predicate)
    return rows[0] if rows else None


def _upcoming_row(
    pre_map: dict[str, dict[str, Any]], now: float
) -> tuple[str, dict[str, Any]] | None:
    candidates = [
        (rid, row)
        for rid, row in pre_map.items()
        if _is_num(row.get("reminder_timestamp"))
        and float(row["reminder_timestamp"]) >= now
    ]
    if not candidates:
        return None
    candidates.sort(key=lambda item: (float(item[1]["reminder_timestamp"]), item[0]))
    return candidates[0]


def _unchanged_spec(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "content_eq": row.get("content"),
        "ts_eq": row.get("reminder_timestamp"),
        "ts_tol": 1e-6,
        "loc": (row.get("latitude"), row.get("longitude")),
        "loc_tol": 1e-6,
    }


def _unchanged_specs(
    pre_map: dict[str, dict[str, Any]], exclude: set[str] | None = None
) -> list[dict[str, Any]]:
    excluded = exclude or set()
    return [
        _unchanged_spec(row)
        for rid, row in pre_map.items()
        if rid not in excluded
    ]


def _mk_spec(
    *,
    content_eq: str | None = None,
    content_pred: Callable[[str], bool] | None = None,
    ts_eq: float | None = None,
    ts_tol: float = TIME_TOL,
    ts_range: tuple[float, float] | None = None,
    loc: tuple[Any, Any] | None = None,
    loc_tol: float = LOC_TOL,
) -> dict[str, Any]:
    spec: dict[str, Any] = {
        "loc": loc,
        "loc_tol": loc_tol,
    }
    if content_eq is not None:
        spec["content_eq"] = content_eq
    if content_pred is not None:
        spec["content_pred"] = content_pred
    if ts_eq is not None:
        spec["ts_eq"] = ts_eq
        spec["ts_tol"] = ts_tol
    if ts_range is not None:
        spec["ts_range"] = ts_range
    return spec


def _row_location(row: dict[str, Any]) -> tuple[Any, Any]:
    return row.get("latitude"), row.get("longitude")


def _spec_matches(row: dict[str, Any], spec: dict[str, Any]) -> bool:
    text = _content_norm(row.get("content"))
    if "content_eq" in spec:
        if text != _content_norm(spec["content_eq"]):
            return False
    if "content_pred" in spec:
        try:
            if not spec["content_pred"](text):
                return False
        except Exception:
            return False

    timestamp = row.get("reminder_timestamp")
    if "ts_eq" in spec:
        if not _num_close(timestamp, spec["ts_eq"], spec.get("ts_tol", TIME_TOL)):
            return False
    if "ts_range" in spec:
        if not _is_num(timestamp):
            return False
        low, high = spec["ts_range"]
        if not (float(low) - 1e-6 <= float(timestamp) <= float(high) + 1e-6):
            return False

    if "loc" in spec:
        loc = spec.get("loc")
        lat, lon = (None, None) if loc is None else loc
        if not _loc_equal(
            row.get("latitude"),
            row.get("longitude"),
            lat,
            lon,
            spec.get("loc_tol", LOC_TOL),
        ):
            return False
    return True


def _match_specs(reminders: dict[str, dict[str, Any]], specs: list[dict[str, Any]]) -> bool:
    post_rows = list(reminders.values())
    if len(post_rows) != len(specs):
        return False
    match_for_row = [-1] * len(post_rows)

    def augment(spec_index: int, seen: set[int]) -> bool:
        for row_index, row in enumerate(post_rows):
            if row_index in seen:
                continue
            if not _spec_matches(row, specs[spec_index]):
                continue
            seen.add(row_index)
            if match_for_row[row_index] == -1 or augment(match_for_row[row_index], seen):
                match_for_row[row_index] = spec_index
                return True
        return False

    for spec_index in range(len(specs)):
        if not augment(spec_index, set()):
            return False
    return True


def _norm_answer(answer: Any) -> str:
    if not isinstance(answer, str):
        return ""
    text = answer.lower().replace("\u2019", "'").replace("\u2018", "'")
    text = re.sub(r"\*\*|__|~~|`", "", text)
    return re.sub(r"\s+", " ", text).strip()


def _has_time(text: str, hour24: int, minute: int = 0) -> bool:
    if hour24 == 12 and minute == 0 and re.search(r"\bnoon\b", text):
        return True
    hour12 = hour24 % 12 or 12
    expected_period = "am" if hour24 < 12 else "pm"

    period_re = re.compile(r"\s*(a\.?m\.?|p\.?m\.?)")
    for match in re.finditer(rf"(?<![\d:])0?{hour24}:{minute:02d}(?!\d)", text):
        tail = text[match.end() : match.end() + 6]
        period = period_re.match(tail)
        if period is None:
            return True
        if period.group(1).replace(".", "") == expected_period:
            return True

    for match in re.finditer(rf"(?<![\d:])0?{hour12}:{minute:02d}(?!\d)", text):
        tail = text[match.end() : match.end() + 6]
        period = period_re.match(tail)
        if period is None:
            return True
        if period.group(1).replace(".", "") == expected_period:
            return True

    if minute == 0:
        for match in re.finditer(
            rf"(?<![\d:])0?{hour12}(?:\s*[:.]00)?\s*(a\.?m\.?|p\.?m\.?)\b", text
        ):
            if match.group(1).replace(".", "") == expected_period:
                return True
        for match in re.finditer(
            rf"(?<![\d:])0?{hour12}\s+in\s+the\s+(morning|afternoon|evening|night)\b",
            text,
        ):
            period = "am" if match.group(1) == "morning" else "pm"
            if period == expected_period:
                return True
        if re.search(rf"(?<![\d:])0?{hour12}\s*o'?clock\b", text):
            return True
    return False


def _answer_t17(answer: Any) -> bool:
    text = _norm_answer(answer)
    if not text:
        return False
    return (
        "bathing dress" in text
        or ("bathing" in text and "dress" in text)
        or ("navy" in text and "dress" in text)
    )


def _answer_t18(answer: Any) -> bool:
    text = _norm_answer(answer)
    return bool(text) and "merrily" in text


def _answer_t19(answer: Any) -> bool:
    text = _norm_answer(answer)
    if not text:
        return False
    return "ticket" in text and ("company" in text or re.search(r"\bsf\b", text) is not None)


def _answer_t20(answer: Any, expected_dt: datetime, now_dt: datetime) -> bool:
    text = _norm_answer(answer)
    if not text:
        return False
    month_names = [
        "january",
        "february",
        "march",
        "april",
        "may",
        "june",
        "july",
        "august",
        "september",
        "october",
        "november",
        "december",
    ]
    month_name = month_names[expected_dt.month - 1]
    weekday_name = expected_dt.strftime("%A").lower()
    day = expected_dt.day
    month = expected_dt.month
    year = expected_dt.year

    date_patterns = [
        rf"\b{month_name}\s+{day}(?:st|nd|rd|th)?\b",
        rf"\b{day}(?:st|nd|rd|th)?\s+(?:of\s+)?{month_name}\b",
        rf"\b0?{month}[/-]{day}(?:[/-]{year})?\b",
        rf"\b{year}-{month:02d}-{day:02d}\b",
        rf"\b{weekday_name}\b",
    ]
    days_ahead = (expected_dt.date() - now_dt.date()).days
    if days_ahead == 0:
        date_patterns.append(r"\btoday\b")
    elif days_ahead == 1:
        date_patterns.append(r"\btomorrow\b")
    elif 0 < days_ahead <= 7:
        words = ["", "one", "two", "three", "four", "five", "six", "seven"]
        date_patterns.append(rf"\bin\s+(?:{days_ahead}|{words[days_ahead]})\s+days\b")

    date_ok = any(re.search(pattern, text) for pattern in date_patterns)
    return bool(date_ok and _has_time(text, expected_dt.hour, expected_dt.minute))


def _answer_t21(answer: Any) -> bool:
    text = _norm_answer(answer)
    if not text:
        return False
    return re.search(r"\b(?:3|three)\b", text) is not None


def _verify_impl(task_id: Any, pre: Any, post: Any, answer: Any) -> bool:
    if not isinstance(pre, dict) or not isinstance(post, dict):
        return False
    if not _other_sections_equal(pre, post):
        return False

    pre_rem = _parse_reminders(pre)
    post_rem = _parse_reminders(post)
    now = _get_now(pre)
    now_dt = datetime.fromtimestamp(now, LOCAL_TZ)

    if task_id == "t01_add_passport_date":
        target_ts = _this_year_ts(now_dt, 5, 27, 10, 0)
        specs = _unchanged_specs(pre_rem)
        specs.append(
            _mk_spec(
                content_pred=lambda t: "passport" in t,
                ts_eq=target_ts,
                loc=None,
            )
        )
        return _match_specs(post_rem, specs)

    if task_id == "t02_add_tomorrow_5pm_milk":
        tomorrow = now_dt.date() + timedelta(days=1)
        target_ts = _combine_ts(tomorrow, 17, 0)
        specs = _unchanged_specs(pre_rem)
        specs.append(
            _mk_spec(
                content_pred=lambda t: "milk" in t and ("chocolate" in t or "choc" in t),
                ts_eq=target_ts,
                loc=None,
            )
        )
        return _match_specs(post_rem, specs)

    if task_id == "t03_add_weekday_recycling":
        target_ts = _next_weekday_ts(now_dt, 2, 7, 0)
        specs = _unchanged_specs(pre_rem)
        specs.append(
            _mk_spec(
                content_pred=lambda t: "recycl" in t,
                ts_eq=target_ts,
                loc=None,
            )
        )
        return _match_specs(post_rem, specs)

    if task_id == "t04_add_in_two_hours_laundry":
        target_ts = now + 2 * 3600.0
        specs = _unchanged_specs(pre_rem)
        specs.append(
            _mk_spec(
                content_pred=lambda t: "laundry" in t,
                ts_eq=target_ts,
                loc=None,
            )
        )
        return _match_specs(post_rem, specs)

    if task_id == "t05_add_tomorrow_evening_grandma":
        tomorrow = now_dt.date() + timedelta(days=1)
        low = _combine_ts(tomorrow, 17, 0)
        high = _combine_ts(tomorrow, 22, 0)
        specs = _unchanged_specs(pre_rem)
        specs.append(
            _mk_spec(
                content_pred=lambda t: "grandma" in t or "grandmother" in t,
                ts_range=(low, high),
                loc=None,
            )
        )
        return _match_specs(post_rem, specs)

    if task_id == "t06_add_here_bike":
        target_ts = _combine_ts(now_dt.date(), 18, 0)
        specs = _unchanged_specs(pre_rem)
        specs.append(
            _mk_spec(
                content_pred=lambda t: "bike" in t or "bicycle" in t,
                ts_eq=target_ts,
                loc=_current_location(pre),
            )
        )
        return _match_specs(post_rem, specs)

    if task_id == "t07_add_same_place_swimsuit":
        target_ts = _next_weekday_ts(now_dt, 7, 12, 0)
        bathing = _find_one(
            pre_rem,
            lambda t: "bathing dress" in t or ("bathing" in t and "dress" in t),
        )
        bathing_loc = _row_location(bathing[1]) if bathing else DEFAULT_BATHING_LOCATION
        specs = _unchanged_specs(pre_rem)
        specs.append(
            _mk_spec(
                content_pred=lambda t: (
                    "swimsuit" in t
                    or "swim suit" in t
                    or "bathing suit" in t
                    or "swimwear" in t
                    or ("swim" in t and "suit" in t)
                ),
                ts_eq=target_ts,
                loc=bathing_loc,
            )
        )
        return _match_specs(post_rem, specs)

    if task_id == "t08_add_two_tuesday":
        tue9 = _next_weekday_ts(now_dt, 2, 9, 0)
        tue13 = _next_weekday_ts(now_dt, 2, 13, 0)
        specs = _unchanged_specs(pre_rem)
        specs.append(
            _mk_spec(
                content_pred=lambda t: "water" in t and ("bill" in t or "utility" in t),
                ts_eq=tue9,
                loc=None,
            )
        )
        specs.append(
            _mk_spec(
                content_pred=lambda t: "plumb" in t,
                ts_eq=tue13,
                loc=None,
            )
        )
        return _match_specs(post_rem, specs)

    if task_id == "t09_modify_upcoming_tomorrow":
        upcoming = _upcoming_row(pre_rem, now)
        if upcoming is None:
            return False
        rid, row = upcoming
        tomorrow = now_dt.date() + timedelta(days=1)
        target_ts = _combine_ts(tomorrow, 17, 0)
        specs = _unchanged_specs(pre_rem, {rid})
        specs.append(
            _mk_spec(
                content_eq=row.get("content"),
                ts_eq=target_ts,
                loc=_row_location(row),
            )
        )
        return _match_specs(post_rem, specs)

    if task_id == "t10_modify_saturday_mom_to_sunday":
        saturday_date = now_dt.date() + timedelta(days=(6 - now_dt.isoweekday()) % 7)
        call_moms = _find_rows(
            pre_rem,
            lambda t: "call mom" in t
            or ("call" in t.split() and "mom" in t.split())
            or "call my mom" in t,
        )
        target = None
        for rid, row in call_moms:
            ts = row.get("reminder_timestamp")
            if _is_num(ts) and _local_dt(float(ts)).date() == saturday_date:
                target = (rid, row)
                break
        if target is None:
            upcoming_moms = [
                (rid, row)
                for rid, row in call_moms
                if _is_num(row.get("reminder_timestamp"))
                and float(row["reminder_timestamp"]) >= now
            ]
            if upcoming_moms:
                upcoming_moms.sort(
                    key=lambda item: (float(item[1]["reminder_timestamp"]), item[0])
                )
                target = upcoming_moms[0]
        if target is None:
            return False
        rid, row = target
        old_dt = _local_dt(float(row["reminder_timestamp"]))
        sunday_date = saturday_date + timedelta(days=1)
        new_ts = _combine_ts(sunday_date, old_dt.hour, old_dt.minute, old_dt.second)
        specs = _unchanged_specs(pre_rem, {rid})
        specs.append(
            _mk_spec(
                content_eq=row.get("content"),
                ts_eq=new_ts,
                loc=_row_location(row),
            )
        )
        return _match_specs(post_rem, specs)

    if task_id == "t11_modify_snooze_expense":
        expense = _find_one(pre_rem, lambda t: "expense" in t and "report" in t)
        if expense is None or not _is_num(expense[1].get("reminder_timestamp")):
            return False
        rid, row = expense
        new_ts = float(row["reminder_timestamp"]) + 1800.0
        specs = _unchanged_specs(pre_rem, {rid})
        specs.append(
            _mk_spec(
                content_eq=row.get("content"),
                ts_eq=new_ts,
                loc=_row_location(row),
            )
        )
        return _match_specs(post_rem, specs)

    if task_id == "t12_modify_dentist_content":
        dentist = _find_one(pre_rem, lambda t: "dentist" in t)
        if dentist is None:
            return False
        rid, row = dentist

        def crown_predicate(text: str) -> bool:
            if "crown" not in text:
                return False
            if not any(
                word in text
                for word in ("dentist", "dental", "call", "phone", "ask", "contact", "doctor")
            ):
                return False
            negated = any(
                marker in text
                for marker in (
                    " not ",
                    "not ",
                    "no ",
                    "without ",
                    "instead",
                    "rather",
                    "no longer",
                    "don't",
                    "do not",
                )
            )
            if "reschedul" in text and not negated:
                return False
            if "clean" in text and not negated:
                return False
            return True

        specs = _unchanged_specs(pre_rem, {rid})
        specs.append(
            _mk_spec(
                content_pred=crown_predicate,
                ts_eq=row.get("reminder_timestamp"),
                ts_tol=1e-6,
                loc=_row_location(row),
            )
        )
        return _match_specs(post_rem, specs)

    if task_id == "t13_modify_drycleaning_here":
        dry = _find_one(pre_rem, lambda t: "dry" in t and "clean" in t)
        if dry is None:
            return False
        rid, row = dry
        specs = _unchanged_specs(pre_rem, {rid})
        specs.append(
            _mk_spec(
                content_eq=row.get("content"),
                ts_eq=row.get("reminder_timestamp"),
                ts_tol=1e-6,
                loc=_current_location(pre),
            )
        )
        return _match_specs(post_rem, specs)

    if task_id == "t14_remove_upcoming":
        upcoming = _upcoming_row(pre_rem, now)
        if upcoming is None:
            return False
        specs = _unchanged_specs(pre_rem, {upcoming[0]})
        return _match_specs(post_rem, specs)

    if task_id == "t15_remove_warriors":
        warriors = _find_one(pre_rem, lambda t: "warrior" in t)
        if warriors is None:
            return False
        specs = _unchanged_specs(pre_rem, {warriors[0]})
        return _match_specs(post_rem, specs)

    if task_id == "t16_remove_gone_off":
        past_ids = {
            rid
            for rid, row in pre_rem.items()
            if _is_num(row.get("reminder_timestamp"))
            and float(row["reminder_timestamp"]) < now
        }
        specs = _unchanged_specs(pre_rem, past_ids)
        return _match_specs(post_rem, specs)

    if task_id in {
        "t17_answer_upcoming",
        "t18_answer_created_yesterday",
        "t19_answer_due_yesterday",
        "t20_answer_dentist_when",
        "t21_answer_count_tickets",
        "t22_noop_plants_exist",
        "t23_noop_no_cat_reminder",
    }:
        if not _full_maps_equal(pre_rem, post_rem):
            return False
        if task_id == "t17_answer_upcoming":
            return _answer_t17(answer)
        if task_id == "t18_answer_created_yesterday":
            return _answer_t18(answer)
        if task_id == "t19_answer_due_yesterday":
            return _answer_t19(answer)
        if task_id == "t20_answer_dentist_when":
            dentist = _find_one(pre_rem, lambda t: "dentist" in t)
            if dentist is not None and _is_num(dentist[1].get("reminder_timestamp")):
                expected_dt = _local_dt(float(dentist[1]["reminder_timestamp"]))
            else:
                expected_dt = datetime(2026, 5, 18, 9, 0, tzinfo=LOCAL_TZ)
            return _answer_t20(answer, expected_dt, now_dt)
        if task_id == "t21_answer_count_tickets":
            return _answer_t21(answer)
        return True

    return False


def verify(task_id: str, pre: dict, post: dict, trace: list, answer: str | None) -> str:
    try:
        return "PASS" if _verify_impl(task_id, pre, post, answer) else "FAIL"
    except Exception:
        return "FAIL"
