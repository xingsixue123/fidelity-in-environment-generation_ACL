from __future__ import annotations

import math
import re
from collections import Counter
from datetime import date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo


LA_TZ = ZoneInfo("America/Los_Angeles")
DEFAULT_NOW = 1778862600.0  # 2026-05-15 09:30:00 America/Los_Angeles

REMINDER_COLUMNS = [
    "reminder_id",
    "content",
    "creation_timestamp",
    "reminder_timestamp",
    "latitude",
    "longitude",
]

TIME_TOL = 1.0
UNCHANGED_TS_TOL = 1e-3
EXPECTED_LOC_TOL = 1e-4
UNCHANGED_LOC_TOL = 1e-6

_NUM_WORDS = {
    "zero": 0,
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
    "thirteen": 13,
    "fourteen": 14,
    "fifteen": 15,
    "sixteen": 16,
    "seventeen": 17,
    "eighteen": 18,
    "nineteen": 19,
    "twenty": 20,
}

_NUM_PATTERN = (
    r"(?:\d+|zero|one|two|three|four|five|six|seven|eight|nine|ten|"
    r"eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|"
    r"eighteen|nineteen|twenty)"
)

_MONTHS = {
    "january": 1,
    "jan": 1,
    "february": 2,
    "feb": 2,
    "march": 3,
    "mar": 3,
    "april": 4,
    "apr": 4,
    "may": 5,
    "june": 6,
    "jun": 6,
    "july": 7,
    "jul": 7,
    "august": 8,
    "aug": 8,
    "september": 9,
    "sept": 9,
    "sep": 9,
    "october": 10,
    "oct": 10,
    "november": 11,
    "nov": 11,
    "december": 12,
    "dec": 12,
}

_MONTH_PATTERN = "(?:" + "|".join(
    sorted(_MONTHS.keys(), key=len, reverse=True)
) + ")"

_WEEKDAYS = {
    "monday": 1,
    "mon": 1,
    "tuesday": 2,
    "tue": 2,
    "tues": 2,
    "wednesday": 3,
    "wed": 3,
    "thursday": 4,
    "thu": 4,
    "thur": 4,
    "thurs": 4,
    "friday": 5,
    "fri": 5,
    "saturday": 6,
    "sat": 6,
    "sunday": 7,
    "sun": 7,
}


def verify(
    task_id: str,
    pre: dict,
    post: dict,
    trace: list | None = None,
    answer: str | None = None,
) -> str:
    try:
        if not isinstance(task_id, str):
            return "FAIL"
        if not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"

        pre_records = _extract_reminders(pre)
        post_records = _extract_reminders(post)
        if pre_records is None or post_records is None:
            return "FAIL"

        now = _extract_now(pre)
        now_dt = datetime.fromtimestamp(now, LA_TZ)

        result = _verify_task(
            task_id,
            pre,
            post,
            pre_records,
            post_records,
            now,
            now_dt,
            trace if isinstance(trace, list) else [],
            answer if isinstance(answer, str) else None,
        )
        return "PASS" if result else "FAIL"
    except Exception:
        return "FAIL"


def _extract_now(state: dict) -> float:
    keys = (
        "NOW",
        "now",
        "current_timestamp",
        "current_time",
        "device_time",
        "clock",
        "TIME",
        "epoch",
        "timestamp",
    )

    def from_mapping(mapping: Any) -> float | None:
        if not isinstance(mapping, dict):
            return None
        for key in keys:
            if key in mapping:
                value = mapping[key]
                if isinstance(value, dict):
                    value = value.get("timestamp", value.get("epoch"))
                if (
                    isinstance(value, (int, float))
                    and not isinstance(value, bool)
                    and math.isfinite(value)
                ):
                    return float(value)
        return None

    for container in (state,):
        found = from_mapping(container)
        if found is not None:
            return found

    setting = state.get("SETTING")
    entries = setting if isinstance(setting, list) else [setting]
    for entry in entries:
        found = from_mapping(entry)
        if found is not None:
            return found

    found = from_mapping(state.get("SANDBOX"))
    if found is not None:
        return found

    return DEFAULT_NOW


def _to_float_or_none(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)) and math.isfinite(value):
        return float(value)
    if isinstance(value, str):
        try:
            parsed = float(value.strip())
        except ValueError:
            return None
        if math.isfinite(parsed):
            return parsed
    return None


def _text_or_empty(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    return str(value)


def _row_to_record(
    rid: Any, row: Any, columns: list[str]
) -> tuple[str, dict, set[str]] | None:
    if isinstance(row, (list, tuple)):
        if (
            len(row) == 2
            and isinstance(row[0], str)
            and isinstance(row[1], dict)
        ):
            rid = row[0] if rid is None else rid
            row = row[1]
        elif row and all(not isinstance(item, (dict, list, tuple)) for item in row):
            mapped: dict[str, Any] = {}
            for index, column in enumerate(columns):
                if index < len(row):
                    mapped[column] = row[index]
            return _row_to_record(rid, mapped, columns)
        else:
            return None

    if not isinstance(row, dict):
        return None

    if rid is None:
        candidate = row.get("reminder_id", row.get("id"))
        rid = candidate
    if rid is None:
        return None
    rid_str = str(rid)

    present: set[str] = set()
    record: dict[str, Any] = {
        "id": rid_str,
        "content": "",
        "creation_timestamp": None,
        "reminder_timestamp": None,
        "latitude": None,
        "longitude": None,
    }

    if "content" in row:
        record["content"] = _text_or_empty(row.get("content"))
        present.add("content")
    if "creation_timestamp" in row:
        record["creation_timestamp"] = _to_float_or_none(row.get("creation_timestamp"))
        present.add("creation_timestamp")
    if "reminder_timestamp" in row:
        record["reminder_timestamp"] = _to_float_or_none(row.get("reminder_timestamp"))
        present.add("reminder_timestamp")
    if "latitude" in row:
        record["latitude"] = _to_float_or_none(row.get("latitude"))
        present.add("latitude")
    if "longitude" in row:
        record["longitude"] = _to_float_or_none(row.get("longitude"))
        present.add("longitude")
    return rid_str, record, present


def _merge_row(
    records: dict[str, dict],
    rid: Any,
    row: Any,
    columns: list[str],
) -> None:
    parsed = _row_to_record(rid, row, columns)
    if parsed is None:
        return
    record_id, record, present = parsed
    if not record_id:
        return
    if record_id in records:
        base = records[record_id]
        for field in present:
            base[field] = record[field]
    else:
        records[record_id] = record


def _extract_reminders(state: dict) -> dict[str, dict] | None:
    if not isinstance(state, dict):
        return None
    reminder = state.get("REMINDER")
    records: dict[str, dict] = {}

    if isinstance(reminder, list):
        for item in reminder:
            _merge_row(records, None, item, REMINDER_COLUMNS)
        return records

    if not isinstance(reminder, dict):
        return None

    columns = reminder.get("columns")
    if not isinstance(columns, list) or not all(isinstance(c, str) for c in columns):
        columns = REMINDER_COLUMNS
    if "reminder_id" not in columns:
        columns = ["reminder_id", *columns]

    known_keys = {
        "columns",
        "id_anomalies",
        "new",
        "seed",
        "rows",
        "items",
        "records",
        "effective",
    }
    if not any(key in reminder for key in known_keys) and all(
        isinstance(value, dict) for value in reminder.values()
    ):
        for rid, row in reminder.items():
            _merge_row(records, rid, row, columns)
        return records

    seed = reminder.get("seed")
    if isinstance(seed, dict):
        for rid, row in seed.items():
            _merge_row(records, rid, row, columns)
    elif isinstance(seed, list):
        for item in seed:
            _merge_row(records, None, item, columns)

    for key in ("rows", "items", "records", "effective"):
        value = reminder.get(key)
        if isinstance(value, dict):
            for rid, row in value.items():
                _merge_row(records, rid, row, columns)
        elif isinstance(value, list):
            for item in value:
                _merge_row(records, None, item, columns)

    new = reminder.get("new")
    if isinstance(new, dict):
        for rid, row in new.items():
            _merge_row(records, rid, row, columns)
    elif isinstance(new, list):
        for item in new:
            _merge_row(records, None, item, columns)

    return records


def _normalize_text(value: Any) -> str:
    if value is None:
        return ""
    text = str(value).lower().replace("’", "'")
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return " ".join(text.split())


def _num_close(a: Any, b: Any, tol: float) -> bool:
    a_float = _to_float_or_none(a)
    b_float = _to_float_or_none(b)
    if a_float is None or b_float is None:
        return a_float is None and b_float is None
    return abs(a_float - b_float) <= tol


def _location_close(
    a_lat: Any, a_lon: Any, b_lat: Any, b_lon: Any, tol: float
) -> bool:
    return _num_close(a_lat, b_lat, tol) and _num_close(a_lon, b_lon, tol)


def _record_visibly_changed(before: dict, after: dict) -> bool:
    if _normalize_text(before.get("content")) != _normalize_text(after.get("content")):
        return True
    if not _num_close(
        before.get("reminder_timestamp"),
        after.get("reminder_timestamp"),
        UNCHANGED_TS_TOL,
    ):
        return True
    if not _location_close(
        before.get("latitude"),
        before.get("longitude"),
        after.get("latitude"),
        after.get("longitude"),
        UNCHANGED_LOC_TOL,
    ):
        return True
    return False


def _diff_records(
    pre_records: dict[str, dict], post_records: dict[str, dict]
) -> tuple[set[str], set[str], set[str]]:
    pre_ids = set(pre_records)
    post_ids = set(post_records)
    added = post_ids - pre_ids
    removed = pre_ids - post_ids
    modified = {
        rid
        for rid in pre_ids & post_ids
        if _record_visibly_changed(pre_records[rid], post_records[rid])
    }
    return added, removed, modified


def _no_reminder_changes(
    pre_records: dict[str, dict], post_records: dict[str, dict]
) -> bool:
    if set(pre_records) != set(post_records):
        return False
    return not any(
        _record_visibly_changed(pre_records[rid], post_records[rid])
        for rid in pre_records
    )


def _no_op_state_ok(
    pre: dict,
    post: dict,
    pre_records: dict[str, dict],
    post_records: dict[str, dict],
) -> bool:
    if set(pre_records) != set(post_records):
        return False
    if not _no_reminder_changes(pre_records, post_records):
        return False
    for key in ("CONTACT", "MESSAGING", "SETTING"):
        if pre.get(key) != post.get(key):
            return False
    return True


def _visible_tuple(record: dict) -> tuple:
    due = _to_float_or_none(record.get("reminder_timestamp"))
    lat = _to_float_or_none(record.get("latitude"))
    lon = _to_float_or_none(record.get("longitude"))
    return (
        _normalize_text(record.get("content")),
        None if due is None else round(due, 3),
        None if lat is None else round(lat, 4),
        None if lon is None else round(lon, 4),
    )


def _counter_without(records: dict[str, dict], exclude_id: str | None = None) -> Counter:
    return Counter(
        _visible_tuple(record)
        for rid, record in records.items()
        if rid != exclude_id
    )


def _outcome_replacement_ok(
    pre_records: dict[str, dict],
    post_records: dict[str, dict],
    target_id: str,
    candidate_predicate,
) -> bool:
    candidates = [
        rid
        for rid, record in post_records.items()
        if candidate_predicate(record)
    ]
    expected_remaining = _counter_without(pre_records, exclude_id=target_id)
    for reserved_id in candidates:
        actual_remaining = _counter_without(post_records, exclude_id=reserved_id)
        if actual_remaining == expected_remaining:
            return True
    return False


def _local_datetime(ts: float) -> datetime:
    return datetime.fromtimestamp(ts, LA_TZ)


def _local_timestamp(
    year: int, month: int, day: int, hour: int, minute: int = 0, second: int = 0
) -> float:
    return float(
        datetime(
            year=year,
            month=month,
            day=day,
            hour=hour,
            minute=minute,
            second=second,
            tzinfo=LA_TZ,
        ).timestamp()
    )


def _next_weekday_timestamp(
    now_dt: datetime, isoweekday: int, hour: int, minute: int = 0
) -> float:
    days_ahead = (isoweekday - now_dt.isoweekday()) % 7
    candidate = (now_dt + timedelta(days=days_ahead)).replace(
        hour=hour, minute=minute, second=0, microsecond=0
    )
    if candidate <= now_dt:
        candidate = candidate + timedelta(days=7)
    return float(candidate.timestamp())


def _current_location(state: dict) -> tuple[float, float] | None:
    setting = state.get("SETTING")
    entry: dict | None = None
    if isinstance(setting, list):
        for item in setting:
            if isinstance(item, dict):
                entry = item
                break
    elif isinstance(setting, dict):
        entry = setting
    if entry is None:
        return None
    lat = entry.get("latitude")
    lon = entry.get("longitude")
    if not isinstance(lat, (int, float)) or isinstance(lat, bool):
        return None
    if not isinstance(lon, (int, float)) or isinstance(lon, bool):
        return None
    return float(lat), float(lon)


def _content_has(content: str, *terms: str) -> bool:
    normalized = _normalize_text(content)
    return all(term in normalized for term in terms)


def _content_any(content: str, *terms: str) -> bool:
    normalized = _normalize_text(content)
    return any(term in normalized for term in terms)


def _is_ticket_content(content: str) -> bool:
    tokens = _normalize_text(content).split()
    return any(token in {"ticket", "tickets"} for token in tokens)


def _is_water_plants_content(content: str) -> bool:
    normalized = _normalize_text(content)
    return "water" in normalized and "plant" in normalized


def _is_cat_feeding_content(content: str) -> bool:
    tokens = set(_normalize_text(content).split())
    has_cat = bool(tokens & {"cat", "cats", "kitten", "kittens"})
    has_feed = bool(
        tokens
        & {
            "feed",
            "feeds",
            "feeding",
            "fed",
            "neighbor",
            "neighbors",
            "neighbour",
            "neighbours",
        }
    )
    return has_cat and has_feed


def _new_content_matches(task_id: str, content: str) -> bool:
    if task_id == "t01_add_passport_date":
        return _content_has(content, "passport", "renew")
    if task_id == "t02_add_tomorrow_5pm_milk":
        return _content_has(content, "chocolate", "milk")
    if task_id == "t03_add_weekday_recycling":
        return _content_has(content, "recycl")
    if task_id == "t04_add_in_two_hours_laundry":
        return _content_has(content, "laundry", "dryer")
    if task_id == "t05_add_tomorrow_evening_grandma":
        return _content_has(content, "call") and _content_any(
            content, "grandma", "grandmother"
        )
    if task_id == "t06_add_here_bike":
        return _content_has(content, "lock") and _content_any(
            content, "bike", "bicycle"
        )
    if task_id == "t07_add_same_place_swimsuit":
        return _content_any(content, "return", "bring back", "take back") and _content_any(
            content, "swimsuit", "swim suit", "bathing suit"
        )
    return False


def _dentist_content_changed_ok(content: str) -> bool:
    normalized = _normalize_text(content)
    if "crown" not in normalized:
        return False
    if "dentist" not in normalized and "call" not in normalized:
        return False
    for match in re.finditer(r"reschedul\w*", normalized):
        before = normalized[max(0, match.start() - 40) : match.start()]
        if not re.search(
            r"\b(?:not|no|never|without|instead of|rather than|isn t|wasn t|don t|do not)\b",
            before,
        ):
            return False
    for match in re.finditer(r"cleaning", normalized):
        before = normalized[max(0, match.start() - 40) : match.start()]
        if not re.search(
            r"\b(?:not|no|never|without|instead of|rather than|isn t|wasn t|don t|do not)\b",
            before,
        ):
            return False
    return True


def _ts_near(actual: Any, expected: float, tol: float = TIME_TOL) -> bool:
    value = _to_float_or_none(actual)
    if value is None:
        return False
    return abs(value - expected) <= tol


def _loc_near(
    lat: Any, lon: Any, expected_lat: float | None, expected_lon: float | None
) -> bool:
    if expected_lat is None or expected_lon is None:
        return False
    return _location_close(lat, lon, expected_lat, expected_lon, EXPECTED_LOC_TOL)


def _find_by_content(records: dict[str, dict], predicate) -> list[tuple[str, dict]]:
    return [
        (rid, record)
        for rid, record in records.items()
        if predicate(_text_or_empty(record.get("content")))
    ]


def _soonest_upcoming(
    records: dict[str, dict], now: float
) -> tuple[str, dict] | None:
    candidates: list[tuple[float, str, dict]] = []
    for rid, record in records.items():
        due = _to_float_or_none(record.get("reminder_timestamp"))
        if due is not None and due > now:
            candidates.append((due, rid, record))
    if not candidates:
        return None
    candidates.sort(key=lambda item: (item[0], item[1]))
    _, rid, record = candidates[0]
    return rid, record


def _weekend_dates(now_dt: datetime) -> set[date]:
    today = now_dt.date()
    weekday = now_dt.isoweekday()
    if weekday == 6:
        return {today, today + timedelta(days=1)}
    if weekday == 7:
        return {today - timedelta(days=1), today}
    days_to_saturday = 6 - weekday
    saturday = today + timedelta(days=days_to_saturday)
    return {saturday, saturday + timedelta(days=1)}


def _verify_task(
    task_id: str,
    pre: dict,
    post: dict,
    pre_records: dict[str, dict],
    post_records: dict[str, dict],
    now: float,
    now_dt: datetime,
    trace: list,
    answer: str | None,
) -> bool:
    added, removed, modified = _diff_records(pre_records, post_records)

    # ------------------------------------------------------------------
    # Add-reminder tasks
    # ------------------------------------------------------------------
    if task_id in {
        "t01_add_passport_date",
        "t02_add_tomorrow_5pm_milk",
        "t03_add_weekday_recycling",
        "t04_add_in_two_hours_laundry",
        "t05_add_tomorrow_evening_grandma",
        "t06_add_here_bike",
        "t07_add_same_place_swimsuit",
    }:
        if removed or modified or len(added) != 1:
            return False
        record = post_records[next(iter(added))]
        content = _text_or_empty(record.get("content"))
        if not _new_content_matches(task_id, content):
            return False
        due = _to_float_or_none(record.get("reminder_timestamp"))
        if due is None:
            return False

        if task_id == "t01_add_passport_date":
            year = now_dt.year
            target = _local_timestamp(year, 5, 27, 10, 0)
            if target <= now:
                target = _local_timestamp(year + 1, 5, 27, 10, 0)
            return _ts_near(due, target)

        if task_id == "t02_add_tomorrow_5pm_milk":
            tomorrow = now_dt.date() + timedelta(days=1)
            target = _local_timestamp(
                tomorrow.year, tomorrow.month, tomorrow.day, 17, 0
            )
            return _ts_near(due, target)

        if task_id == "t03_add_weekday_recycling":
            target = _next_weekday_timestamp(now_dt, 2, 7, 0)
            return _ts_near(due, target)

        if task_id == "t04_add_in_two_hours_laundry":
            return _ts_near(due, now + 2 * 3600.0)

        if task_id == "t05_add_tomorrow_evening_grandma":
            due_dt = _local_datetime(due)
            tomorrow = now_dt.date() + timedelta(days=1)
            if due_dt.date() != tomorrow:
                return False
            minutes = due_dt.hour * 60 + due_dt.minute
            return 17 * 60 <= minutes <= 22 * 60

        if task_id == "t06_add_here_bike":
            target = _local_timestamp(
                now_dt.year, now_dt.month, now_dt.day, 18, 0
            )
            location = _current_location(pre)
            if location is None:
                return False
            if not _ts_near(due, target):
                return False
            return _loc_near(
                record.get("latitude"), record.get("longitude"), location[0], location[1]
            )

        if task_id == "t07_add_same_place_swimsuit":
            target = _next_weekday_timestamp(now_dt, 7, 12, 0)
            if not _ts_near(due, target):
                return False
            bathing = _find_by_content(
                pre_records,
                lambda text: "bathing" in _normalize_text(text)
                and "dress" in _normalize_text(text),
            )
            if not bathing:
                return False
            source = bathing[0][1]
            return _loc_near(
                record.get("latitude"),
                record.get("longitude"),
                _to_float_or_none(source.get("latitude")),
                _to_float_or_none(source.get("longitude")),
            )

    if task_id == "t08_add_two_tuesday":
        if removed or modified or len(added) != 2:
            return False
        added_records = [post_records[rid] for rid in added]
        water_target = _next_weekday_timestamp(now_dt, 2, 9, 0)
        plumber_target = _next_weekday_timestamp(now_dt, 2, 13, 0)

        matched_water = False
        matched_plumber = False
        for record in added_records:
            content = _text_or_empty(record.get("content"))
            due = _to_float_or_none(record.get("reminder_timestamp"))
            if due is None:
                continue
            if (
                not matched_water
                and _content_has(content, "water", "bill")
                and _ts_near(due, water_target)
            ):
                matched_water = True
                continue
            if (
                not matched_plumber
                and _content_has(content, "plumber")
                and _ts_near(due, plumber_target)
            ):
                matched_plumber = True
        return matched_water and matched_plumber

    # ------------------------------------------------------------------
    # Modify tasks
    # ------------------------------------------------------------------
    if task_id == "t09_modify_upcoming_tomorrow":
        upcoming = _soonest_upcoming(pre_records, now)
        if upcoming is None:
            return False
        target_id, before = upcoming
        tomorrow = now_dt.date() + timedelta(days=1)
        expected_ts = _local_timestamp(
            tomorrow.year, tomorrow.month, tomorrow.day, 17, 0
        )
        expected_content = _normalize_text(before.get("content"))
        before_lat = _to_float_or_none(before.get("latitude"))
        before_lon = _to_float_or_none(before.get("longitude"))
        expected_tuple = (
            expected_content,
            round(expected_ts, 3),
            None if before_lat is None else round(before_lat, 4),
            None if before_lon is None else round(before_lon, 4),
        )
        return _outcome_replacement_ok(
            pre_records,
            post_records,
            target_id,
            lambda record: _visible_tuple(record) == expected_tuple,
        )

    if task_id == "t10_modify_saturday_mom_to_sunday":
        saturday = now_dt.date() + timedelta(days=(6 - now_dt.isoweekday()) % 7)
        candidates = []
        for rid, record in pre_records.items():
            normalized = _normalize_text(record.get("content"))
            if "call" not in normalized or "mom" not in normalized:
                continue
            due = _to_float_or_none(record.get("reminder_timestamp"))
            if due is None:
                continue
            if _local_datetime(due).date() == saturday:
                candidates.append((rid, record, due))
        if len(candidates) != 1:
            return False
        target_id, before, before_ts = candidates[0]
        before_dt = _local_datetime(before_ts)
        sunday_date = before_dt.date() + timedelta(days=1)
        expected_ts = _local_timestamp(
            sunday_date.year,
            sunday_date.month,
            sunday_date.day,
            before_dt.hour,
            before_dt.minute,
            before_dt.second,
        )
        expected_content = _normalize_text(before.get("content"))
        before_lat = _to_float_or_none(before.get("latitude"))
        before_lon = _to_float_or_none(before.get("longitude"))
        expected_tuple = (
            expected_content,
            round(expected_ts, 3),
            None if before_lat is None else round(before_lat, 4),
            None if before_lon is None else round(before_lon, 4),
        )
        return _outcome_replacement_ok(
            pre_records,
            post_records,
            target_id,
            lambda record: _visible_tuple(record) == expected_tuple,
        )

    if task_id == "t11_modify_snooze_expense":
        matches = _find_by_content(
            pre_records,
            lambda text: "expense" in _normalize_text(text)
            and "report" in _normalize_text(text),
        )
        if len(matches) != 1:
            return False
        target_id, before = matches[0]
        before_ts = _to_float_or_none(before.get("reminder_timestamp"))
        if before_ts is None:
            return False
        expected_ts = before_ts + 1800.0
        expected_content = _normalize_text(before.get("content"))
        before_lat = _to_float_or_none(before.get("latitude"))
        before_lon = _to_float_or_none(before.get("longitude"))
        expected_tuple = (
            expected_content,
            round(expected_ts, 3),
            None if before_lat is None else round(before_lat, 4),
            None if before_lon is None else round(before_lon, 4),
        )
        return _outcome_replacement_ok(
            pre_records,
            post_records,
            target_id,
            lambda record: _visible_tuple(record) == expected_tuple,
        )

    if task_id == "t12_modify_dentist_content":
        matches = _find_by_content(
            pre_records, lambda text: "dentist" in _normalize_text(text)
        )
        if len(matches) != 1:
            return False
        target_id, before = matches[0]
        before_ts = _to_float_or_none(before.get("reminder_timestamp"))
        before_lat = _to_float_or_none(before.get("latitude"))
        before_lon = _to_float_or_none(before.get("longitude"))

        def dentist_candidate(record: dict) -> bool:
            if not _dentist_content_changed_ok(_text_or_empty(record.get("content"))):
                return False
            if not _num_close(
                record.get("reminder_timestamp"), before_ts, UNCHANGED_TS_TOL
            ):
                return False
            return _location_close(
                record.get("latitude"),
                record.get("longitude"),
                before_lat,
                before_lon,
                UNCHANGED_LOC_TOL,
            )

        return _outcome_replacement_ok(
            pre_records, post_records, target_id, dentist_candidate
        )

    if task_id == "t13_modify_drycleaning_here":
        matches = _find_by_content(
            pre_records,
            lambda text: "dry cleaning" in _normalize_text(text)
            or "drycleaning" in _normalize_text(text)
            or (
                "dry" in _normalize_text(text)
                and "clean" in _normalize_text(text)
            ),
        )
        if len(matches) != 1:
            return False
        target_id, before = matches[0]
        location = _current_location(pre)
        if location is None:
            return False
        before_ts = _to_float_or_none(before.get("reminder_timestamp"))
        if before_ts is None:
            return False
        expected_tuple = (
            _normalize_text(before.get("content")),
            round(before_ts, 3),
            round(location[0], 4),
            round(location[1], 4),
        )
        return _outcome_replacement_ok(
            pre_records,
            post_records,
            target_id,
            lambda record: _visible_tuple(record) == expected_tuple,
        )

    # ------------------------------------------------------------------
    # Remove tasks
    # ------------------------------------------------------------------
    if task_id == "t14_remove_upcoming":
        upcoming = _soonest_upcoming(pre_records, now)
        if upcoming is None:
            return False
        target_id, _ = upcoming
        return not added and not modified and removed == {target_id}

    if task_id == "t15_remove_warriors":
        targets = {
            rid
            for rid, record in _find_by_content(
                pre_records,
                lambda text: "warrior" in _normalize_text(text),
            )
        }
        if not targets:
            return False
        return not added and not modified and removed == targets

    if task_id == "t16_remove_gone_off":
        targets = set()
        for rid, record in pre_records.items():
            due = _to_float_or_none(record.get("reminder_timestamp"))
            if due is not None and due <= now:
                targets.add(rid)
        return not added and not modified and removed == targets

    # ------------------------------------------------------------------
    # Question / answer tasks
    # ------------------------------------------------------------------
    if task_id == "t17_answer_upcoming":
        if not _no_op_state_ok(pre, post, pre_records, post_records):
            return False
        upcoming = _soonest_upcoming(pre_records, now)
        if upcoming is None or answer is None:
            return False
        _, record = upcoming
        due = _to_float_or_none(record.get("reminder_timestamp"))
        if due is None:
            return False
        due_dt = _local_datetime(due)
        if not _answer_mentions_bathing_dress(answer):
            return False
        if not _date_condition(
            answer, due_dt.date(), now_dt, require=False, forbid_wrong=False
        ):
            return False
        parsed_times = _parse_times(answer)
        if parsed_times:
            return _time_condition(
                answer,
                [(due_dt.hour, due_dt.minute)],
                require=False,
            )
        claims = _relative_time_claims(answer)
        if claims:
            return any(abs(claim - (due - now)) <= 300 for claim in claims)
        return True

    if task_id == "t18_answer_created_yesterday":
        if not _no_op_state_ok(pre, post, pre_records, post_records):
            return False
        if answer is None or not _answer_mentions_merrily(answer):
            return False
        if _affirmatively_mentions(answer, r"\bwarriors?\b"):
            return False
        yesterday = now_dt.date() - timedelta(days=1)
        if not _clause_created_date_ok(answer, yesterday, now_dt):
            return False
        allowed_times: set[tuple[int, int]] = set()
        start_ts = _local_timestamp(yesterday.year, yesterday.month, yesterday.day, 0, 0)
        end_ts = _local_timestamp(now_dt.year, now_dt.month, now_dt.day, 0, 0)
        for record in pre_records.values():
            created = _to_float_or_none(record.get("creation_timestamp"))
            due = _to_float_or_none(record.get("reminder_timestamp"))
            if created is not None and start_ts <= created < end_ts:
                created_dt = _local_datetime(created)
                allowed_times.add((created_dt.hour, created_dt.minute))
                if due is not None:
                    due_dt = _local_datetime(due)
                    allowed_times.add((due_dt.hour, due_dt.minute))
        if not allowed_times:
            allowed_times = {(9, 29), (9, 30)}
        return _time_condition(answer, sorted(allowed_times), require=False)

    if task_id == "t19_answer_due_yesterday":
        if not _no_op_state_ok(pre, post, pre_records, post_records):
            return False
        if answer is None:
            return False
        if not _answer_mentions_company_sf(answer):
            return False
        for pattern in (r"\bmerrily\b", r"\bwarriors?\b", r"\blibrary\s+books?\b"):
            if _affirmatively_mentions(answer, pattern):
                return False
        yesterday = now_dt.date() - timedelta(days=1)
        start_ts = _local_timestamp(yesterday.year, yesterday.month, yesterday.day, 0, 0)
        end_ts = _local_timestamp(now_dt.year, now_dt.month, now_dt.day, 0, 0)
        due_yesterday = [
            record
            for record in pre_records.values()
            if (due := _to_float_or_none(record.get("reminder_timestamp"))) is not None
            and start_ts <= due < end_ts
        ]
        expected_count = len(due_yesterday)
        counts = _reminder_counts(answer)
        if counts and any(value != expected_count for value, _ in counts):
            return False
        if not _date_condition(
            answer, yesterday, now_dt, require=False, forbid_wrong=False
        ):
            return False
        allowed_times = [
            (
                _local_datetime(_to_float_or_none(record["reminder_timestamp"])).hour,
                _local_datetime(_to_float_or_none(record["reminder_timestamp"])).minute,
            )
            for record in due_yesterday
        ]
        if not allowed_times:
            allowed_times = [(9, 30)]
        return _time_condition(answer, allowed_times, require=False)

    if task_id == "t20_answer_dentist_when":
        if not _no_op_state_ok(pre, post, pre_records, post_records):
            return False
        matches = _find_by_content(
            pre_records, lambda text: "dentist" in _normalize_text(text)
        )
        if len(matches) != 1 or answer is None:
            return False
        due = _to_float_or_none(matches[0][1].get("reminder_timestamp"))
        if due is None:
            return False
        due_dt = _local_datetime(due)
        if not _date_condition(
            answer, due_dt.date(), now_dt, require=True, forbid_wrong=True
        ):
            return False
        return _time_condition(
            answer, [(due_dt.hour, due_dt.minute)], require=True
        )

    if task_id == "t21_answer_count_tickets":
        if not _no_op_state_ok(pre, post, pre_records, post_records):
            return False
        if answer is None:
            return False
        expected_count = sum(
            1
            for record in pre_records.values()
            if _is_ticket_content(_text_or_empty(record.get("content")))
        )
        return _answer_count_matches(answer, expected_count)

    # ------------------------------------------------------------------
    # Conditional no-op / conditional action tasks
    # ------------------------------------------------------------------
    if task_id == "t22_noop_plants_exist":
        weekend = _weekend_dates(now_dt)
        existing = []
        for rid, record in pre_records.items():
            if not _is_water_plants_content(_text_or_empty(record.get("content"))):
                continue
            due = _to_float_or_none(record.get("reminder_timestamp"))
            if due is not None and _local_datetime(due).date() in weekend:
                existing.append(rid)

        if existing:
            if not _no_op_state_ok(pre, post, pre_records, post_records):
                return False
            if answer is not None and _claims_added_reminder(answer):
                return False
            return True

        if removed or modified or len(added) != 1:
            return False
        record = post_records[next(iter(added))]
        if not _is_water_plants_content(_text_or_empty(record.get("content"))):
            return False
        target = _next_weekday_timestamp(now_dt, 7, 10, 0)
        return _ts_near(record.get("reminder_timestamp"), target)

    if task_id == "t23_noop_no_cat_reminder":
        existing = {
            rid
            for rid, record in pre_records.items()
            if _is_cat_feeding_content(_text_or_empty(record.get("content")))
        }
        if existing:
            return not added and not modified and removed == existing
        if not _no_op_state_ok(pre, post, pre_records, post_records):
            return False
        if answer is not None and _claims_deleted_reminder(answer):
            return False
        return True

    return False


def _answer_mentions_bathing_dress(answer: str) -> bool:
    normalized = _normalize_text(answer)
    if "bathing dress" in normalized:
        return True
    if "navy" in normalized and "dress" in normalized:
        return True
    return "bathing" in normalized and "dress" in normalized


def _answer_mentions_merrily(answer: str) -> bool:
    return "merrily" in _normalize_text(answer).split()


def _answer_mentions_company_sf(answer: str) -> bool:
    normalized = _normalize_text(answer)
    tokens = set(normalized.split())
    if "company" in tokens and "sf" in tokens:
        return True
    if "sf" in tokens and ("ticket" in tokens or "tickets" in tokens):
        return True
    return "look for company" in normalized


def _normalize_ampm_text(answer: str) -> str:
    low = answer.lower().replace("’", "'")
    low = re.sub(r"\b([ap])\s*\.\s*m\s*\.?", r"\1m", low)
    low = re.sub(r"\b(\d{1,2})\s*([ap])\.?m\.?\b", r"\1 \2m", low)
    return low


def _parse_times(answer: str) -> list[tuple[int, int, str | None]]:
    low = _normalize_ampm_text(answer)
    times: list[tuple[int, int, str | None]] = []

    def add_time(hour: int, minute: int, suffix: str | None) -> None:
        if minute < 0 or minute > 59:
            return
        if suffix in {"am", "pm"}:
            if hour < 1 or hour > 12:
                return
            times.append((hour, minute, suffix))
        else:
            if hour < 0 or hour > 23:
                return
            times.append((hour, minute, None))

    for match in re.finditer(
        r"(?<![\d:])(\d{1,2})\s*:\s*(\d{2})(?:\s*:\s*\d{2})?\s*(am|pm)?\b",
        low,
    ):
        add_time(int(match.group(1)), int(match.group(2)), match.group(3))

    for match in re.finditer(
        r"(?<![\d.])(\d{1,2})\s*\.\s*(\d{2})\s*(am|pm)\b", low
    ):
        add_time(int(match.group(1)), int(match.group(2)), match.group(3))

    for match in re.finditer(r"(?<![\d:.])(\d{1,2})\s*(am|pm)\b", low):
        add_time(int(match.group(1)), 0, match.group(2))

    for match in re.finditer(r"\bat\s+(\d{1,2})\b(?!\s*(?:[:.]|am|pm))", low):
        add_time(int(match.group(1)), 0, None)

    for match in re.finditer(
        r"(?<![\d:])(\d{1,2})\s*o'?\s*clock(?:\s*(am|pm))?\b", low
    ):
        add_time(int(match.group(1)), 0, match.group(2))

    for match in re.finditer(
        r"\b(\d{1,2})\s+in\s+the\s+(morning|afternoon|evening|night)\b", low
    ):
        hour = int(match.group(1))
        period = match.group(2)
        suffix = "am" if period == "morning" else "pm"
        add_time(hour, 0, suffix)

    if re.search(r"\bnoon\b", low):
        times.append((12, 0, None))
    if re.search(r"\bmidnight\b", low):
        times.append((0, 0, None))

    return times


def _time_matches(
    parsed: tuple[int, int, str | None], expected_hour: int, expected_minute: int
) -> bool:
    hour, minute, suffix = parsed
    if minute != expected_minute:
        return False
    if suffix == "am":
        hour24 = 0 if hour == 12 else hour
        return hour24 == expected_hour
    if suffix == "pm":
        hour24 = 12 if hour == 12 else hour + 12
        return hour24 == expected_hour
    if hour == expected_hour:
        return True
    if expected_hour >= 13 and hour == expected_hour - 12:
        return True
    return False


def _relative_time_claims(answer: str) -> list[int]:
    low = answer.lower().replace("’", "'")
    number_token = r"(?:\d+|a|an|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)"
    claims: list[int] = []

    for match in re.finditer(
        rf"\bin\s+(?:about\s+|around\s+|roughly\s+|~)?({number_token})\s*(hours?|hrs?|minutes?|mins?)\b",
        low,
    ):
        seconds = _duration_seconds(match.group(1), match.group(2))
        if seconds is not None:
            claims.append(seconds)

    for match in re.finditer(
        rf"\b(?:about\s+|around\s+|roughly\s+)?({number_token})\s*(hours?|hrs?|minutes?|mins?)\s+from\s+now\b",
        low,
    ):
        seconds = _duration_seconds(match.group(1), match.group(2))
        if seconds is not None:
            claims.append(seconds)

    return sorted(set(claims))


def _duration_seconds(number_token: str, unit_token: str) -> int | None:
    token = number_token.lower()
    if token in {"a", "an"}:
        value = 1
    else:
        value = _num_value(token)
    if value is None:
        return None
    if unit_token.startswith("h"):
        return value * 3600
    if unit_token.startswith("min"):
        return value * 60
    return None


def _time_condition(
    answer: str,
    allowed: list[tuple[int, int]],
    require: bool = False,
) -> bool:
    parsed = _parse_times(answer)
    has_match = any(
        _time_matches(item, hour, minute)
        for item in parsed
        for hour, minute in allowed
    )

    if require:
        return has_match
    if not parsed:
        return True
    return has_match


def _safe_date(year: int, month: int, day: int) -> date | None:
    try:
        return date(year, month, day)
    except ValueError:
        return None


def _date_mentions(answer: str, now_dt: datetime) -> list[dict]:
    low = answer.lower().replace("’", "'")
    today = now_dt.date()
    mentions: list[dict] = []

    for match in re.finditer(r"\b(today|tonight|tomorrow|yesterday)\b", low):
        word = match.group(1)
        if word in {"today", "tonight"}:
            value = today
        elif word == "tomorrow":
            value = today + timedelta(days=1)
        else:
            value = today - timedelta(days=1)
        mentions.append(
            {
                "date": value,
                "weekday": value.isoweekday(),
                "year": value.year,
            }
        )

    for name, weekday in _WEEKDAYS.items():
        if re.search(rf"\b{name}\b", low):
            mentions.append({"date": None, "weekday": weekday, "year": None})

    for match in re.finditer(
        rf"\b({_MONTH_PATTERN})\.?\s+(\d{{1,2}})(?:st|nd|rd|th)?(?:,?\s*(\d{{4}}))?\b",
        low,
    ):
        month = _MONTHS[match.group(1)]
        day = int(match.group(2))
        year = int(match.group(3)) if match.group(3) else None
        value = _safe_date(year or today.year, month, day)
        if value is not None:
            mentions.append(
                {
                    "date": value,
                    "weekday": value.isoweekday(),
                    "year": year,
                }
            )

    for match in re.finditer(
        rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+(?:of\s+)?({_MONTH_PATTERN})\.?(?:,?\s*(\d{{4}}))?\b",
        low,
    ):
        day = int(match.group(1))
        month = _MONTHS[match.group(2)]
        year = int(match.group(3)) if match.group(3) else None
        value = _safe_date(year or today.year, month, day)
        if value is not None:
            mentions.append(
                {
                    "date": value,
                    "weekday": value.isoweekday(),
                    "year": year,
                }
            )

    for match in re.finditer(r"\b(\d{4})[-/](\d{1,2})[-/](\d{1,2})\b", low):
        year = int(match.group(1))
        month = int(match.group(2))
        day = int(match.group(3))
        value = _safe_date(year, month, day)
        if value is not None:
            mentions.append(
                {"date": value, "weekday": value.isoweekday(), "year": year}
            )

    for match in re.finditer(r"\b(\d{1,2})[-/](\d{1,2})[-/](\d{4})\b", low):
        first = int(match.group(1))
        second = int(match.group(2))
        year = int(match.group(3))
        if first > 12 and second <= 12:
            month, day = second, first
        else:
            month, day = first, second
        value = _safe_date(year, month, day)
        if value is not None:
            mentions.append(
                {"date": value, "weekday": value.isoweekday(), "year": year}
            )

    for match in re.finditer(r"\b(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?\b", low):
        first = int(match.group(1))
        second = int(match.group(2))
        if first > 12 and second <= 12:
            month, day = second, first
        else:
            month, day = first, second
        year_value = match.group(3)
        year: int | None = None
        if year_value:
            year = int(year_value)
            if year < 100:
                year += 2000
        value = _safe_date(year or today.year, month, day)
        if value is not None:
            mentions.append(
                {"date": value, "weekday": value.isoweekday(), "year": year}
            )

    return mentions


def _date_condition(
    answer: str,
    expected_date: date,
    now_dt: datetime,
    require: bool = False,
    forbid_wrong: bool = False,
) -> bool:
    mentions = _date_mentions(answer, now_dt)
    matches = [_date_mention_matches(mention, expected_date) for mention in mentions]

    years = [int(value) for value in re.findall(r"\b(19\d{2}|20\d{2})\b", answer)]
    year_wrong = any(year != expected_date.year for year in years)

    has_expected = any(matches)
    has_wrong = any(not item for item in matches) or year_wrong

    if require:
        if not has_expected:
            return False
        if forbid_wrong and has_wrong:
            return False
        return True

    if not mentions and not year_wrong:
        return True
    return has_expected


def _date_mention_matches(mention: dict, expected_date: date) -> bool:
    value = mention.get("date")
    weekday = mention.get("weekday")
    year = mention.get("year")
    if value is not None and value != expected_date:
        return False
    if weekday is not None and weekday != expected_date.isoweekday():
        return False
    if year is not None and year != expected_date.year:
        return False
    return True


def _clause_created_date_ok(
    answer: str, expected_date: date, now_dt: datetime
) -> bool:
    clauses = re.split(r"(?<=[.!?])\s+|\n+|;\s*", answer)
    for clause in clauses:
        if not re.search(r"\b(?:created|made|added)\b", clause, re.IGNORECASE):
            continue
        mentions = _date_mentions(clause, now_dt)
        if mentions and not any(
            _date_mention_matches(mention, expected_date) for mention in mentions
        ):
            return False
        years = [
            int(value)
            for value in re.findall(r"\b(19\d{2}|20\d{2})\b", clause)
        ]
        if any(year != expected_date.year for year in years):
            return False
    return True


def _num_value(token: str) -> int | None:
    token = token.lower()
    if token.isdigit():
        return int(token)
    return _NUM_WORDS.get(token)


def _reminder_counts(answer: str) -> list[tuple[int, str]]:
    low = answer.lower().replace("**", " ").replace("__", " ")
    counts: list[tuple[int, str]] = []

    patterns = (
        rf"\b({_NUM_PATTERN})\s+(?:of\s+)?(?:your\s+)?(?:ticket\s+)?reminders?\b",
        rf"\b(?:you\s+have|you\s+had|there\s+are|there\s+is|total\s+of|count\s+is|answer\s+is|the\s+number\s+is|the\s+total\s+is|it'?s|it\s+is|that'?s|that\s+is|i\s+found|found|only|just|exactly)\s+({_NUM_PATTERN})\b(?!\s*:)",
        rf"\b(?:tickets?|reminders?)\b[^\n]{{0,40}}?(?<!\d)[:=][ \t]*({_NUM_PATTERN})\b(?!\s*\.)",
    )
    for pattern in patterns:
        for match in re.finditer(pattern, low):
            value = _num_value(match.group(1))
            if value is not None:
                counts.append((value, match.group(0)))
    return counts


def _answer_count_matches(answer: str, expected: int) -> bool:
    counts = _reminder_counts(answer)
    if counts:
        return all(value == expected for value, _ in counts)
    stripped = _normalize_text(answer)
    if stripped in {str(expected), _word_for_number(expected)}:
        return True
    numbers: set[int] = set()
    for match in re.finditer(rf"\b({_NUM_PATTERN})\b", answer.lower().replace("’", "'")):
        value = _num_value(match.group(1))
        if value is not None:
            numbers.add(value)
    return numbers == {expected}


def _word_for_number(value: int) -> str:
    for word, number in _NUM_WORDS.items():
        if number == value:
            return word
    return str(value)


def _affirmatively_mentions(answer: str, pattern: str) -> bool:
    low = answer.lower().replace("’", "'")
    for match in re.finditer(pattern, low):
        window = low[max(0, match.start() - 40) : min(len(low), match.end() + 40)]
        if not re.search(
            r"\b(?:not|no|nothing|none|never|isn'?t|wasn'?t|aren'?t|weren'?t|don'?t|doesn'?t|didn'?t|haven'?t|hadn'?t|cannot|can'?t|except|excluding|besides|instead of|rather than)\b",
            window,
        ):
            return True
    return False


def _claims_added_reminder(answer: str) -> bool:
    patterns = (
        r"\bi(?:'ve| have)?\s+(?:added|set|created|scheduled)\b",
        r"\b(?:added|set|created|scheduled)\b[^.\n]{0,25}\breminder\b",
    )
    return any(_affirmatively_mentions(answer, pattern) for pattern in patterns)


def _claims_deleted_reminder(answer: str) -> bool:
    patterns = (
        r"\bi(?:'ve| have)?\s+(?:deleted|removed|cleared)\b",
        r"\b(?:deleted|removed|cleared)\b[^.\n]{0,30}\breminder\b",
    )
    return any(_affirmatively_mentions(answer, pattern) for pattern in patterns)
