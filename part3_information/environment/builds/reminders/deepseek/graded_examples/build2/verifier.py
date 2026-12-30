"""Rule-based grader for the reminder-phone evaluation tasks.

verify(task_id, pre, post, trace, answer) returns exactly "PASS" or "FAIL" and
never raises.
"""

from __future__ import annotations

import datetime as _dt
import math
import re
import unicodedata
from typing import Any, Callable

try:
    from zoneinfo import ZoneInfo

    _LOS_ANGELES = ZoneInfo("America/Los_Angeles")
except Exception:  # pragma: no cover - fallback for systems without tzdata
    _LOS_ANGELES = _dt.timezone(_dt.timedelta(hours=-7), "PDT")


DEFAULT_NOW = 1778862600.0  # Friday 2026-05-15 09:30:00 America/Los_Angeles
TS_TOL = 60.0
LOC_TOL = 1e-3

_CORE_FIELDS = (
    "content",
    "creation_timestamp",
    "reminder_timestamp",
    "latitude",
    "longitude",
)
_UNSET = object()

_QUESTION_TASKS = {
    "t17_answer_upcoming",
    "t18_answer_created_yesterday",
    "t19_answer_due_yesterday",
    "t20_answer_dentist_when",
    "t21_answer_count_tickets",
}


# ---------------------------------------------------------------------------
# Generic numeric / state helpers
# ---------------------------------------------------------------------------
def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _finite_float(value: Any) -> float | None:
    if not _is_number(value):
        return None
    number = float(value)
    if not math.isfinite(number):
        return None
    return number


def _num_eq(left: Any, right: Any) -> bool:
    a = _finite_float(left)
    b = _finite_float(right)
    return a is not None and b is not None and a == b


def _num_approx(value: Any, target: float, tolerance: float) -> bool:
    number = _finite_float(value)
    return number is not None and abs(number - float(target)) <= tolerance


def _deep_equal(left: Any, right: Any) -> bool:
    if isinstance(left, bool) or isinstance(right, bool):
        return type(left) is type(right) and left == right
    if _is_number(left) and _is_number(right):
        return _num_eq(left, right)
    if isinstance(left, dict) and isinstance(right, dict):
        if set(left.keys()) != set(right.keys()):
            return False
        return all(_deep_equal(left[key], right[key]) for key in left)
    if isinstance(left, list) and isinstance(right, list):
        return len(left) == len(right) and all(
            _deep_equal(a, b) for a, b in zip(left, right)
        )
    return type(left) is type(right) and left == right


def _extract_now(state: dict[str, Any]) -> float:
    keys = (
        "current_timestamp",
        "current_time",
        "CURRENT_TIMESTAMP",
        "CURRENT_TIME",
        "now",
        "clock",
    )
    for key in keys:
        number = _finite_float(state.get(key))
        if number is not None:
            return number
    setting = state.get("SETTING")
    if isinstance(setting, list) and setting and isinstance(setting[0], dict):
        for key in keys + ("timestamp", "time"):
            number = _finite_float(setting[0].get(key))
            if number is not None:
                return number
    return DEFAULT_NOW


def _split_reminder(state: dict[str, Any]):
    reminder = state.get("REMINDER")
    if not isinstance(reminder, dict):
        return None
    seed = reminder.get("seed")
    new = reminder.get("new")
    if not isinstance(seed, dict) or not isinstance(new, list):
        return None
    return reminder, seed, new


def _check_non_reminder_and_meta(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    if set(pre.keys()) != set(post.keys()):
        return False
    for key in pre:
        if key == "REMINDER":
            continue
        if not _deep_equal(pre[key], post[key]):
            return False
    pre_parts = _split_reminder(pre)
    post_parts = _split_reminder(post)
    if pre_parts is None or post_parts is None:
        return False
    pre_reminder, _, _ = pre_parts
    post_reminder, _, _ = post_parts
    if set(pre_reminder.keys()) != set(post_reminder.keys()):
        return False
    for key in pre_reminder:
        if key in ("seed", "new"):
            continue
        if not _deep_equal(pre_reminder[key], post_reminder[key]):
            return False
    return True


def _clean_new_record(record: Any) -> dict[str, Any] | None:
    if not isinstance(record, dict):
        return None
    allowed = set(_CORE_FIELDS) | {"reminder_id"}
    if any(key not in allowed for key in record):
        return None
    content = record.get("content")
    if not isinstance(content, str):
        return None
    creation = _finite_float(record.get("creation_timestamp"))
    reminder_ts = _finite_float(record.get("reminder_timestamp"))
    if creation is None or reminder_ts is None:
        return None
    latitude = record.get("latitude")
    longitude = record.get("longitude")
    if latitude is not None and _finite_float(latitude) is None:
        return None
    if longitude is not None and _finite_float(longitude) is None:
        return None
    return {
        "content": content,
        "creation_timestamp": creation,
        "reminder_timestamp": reminder_ts,
        "latitude": None if latitude is None else float(latitude),
        "longitude": None if longitude is None else float(longitude),
    }


def _check_action_state(
    pre: dict[str, Any],
    post: dict[str, Any],
    now: float,
    modified_checks: dict[str, Callable[[dict[str, Any], dict[str, Any]], bool]] | None = None,
    deleted_ids: set[str] | None = None,
    new_specs: list[Callable[[dict[str, Any]], bool]] | None = None,
) -> bool:
    modified_checks = modified_checks or {}
    deleted_ids = deleted_ids or set()
    new_specs = new_specs or []
    if not _check_non_reminder_and_meta(pre, post):
        return False
    pre_parts = _split_reminder(pre)
    post_parts = _split_reminder(post)
    if pre_parts is None or post_parts is None:
        return False
    _, pre_seed, _ = pre_parts
    _, post_seed, post_new = post_parts

    expected_seed_keys = set(pre_seed.keys()) - set(deleted_ids)
    if set(post_seed.keys()) != expected_seed_keys:
        return False

    for reminder_id, pre_record in pre_seed.items():
        if reminder_id in deleted_ids:
            continue
        post_record = post_seed.get(reminder_id)
        if not isinstance(post_record, dict):
            return False
        checker = modified_checks.get(reminder_id)
        if checker is None:
            if not _deep_equal(pre_record, post_record):
                return False
        else:
            if not checker(pre_record, post_record):
                return False

    if len(post_new) != len(new_specs):
        return False
    cleaned_new: list[dict[str, Any]] = []
    for record in post_new:
        clean = _clean_new_record(record)
        if clean is None:
            return False
        if not _num_approx(clean["creation_timestamp"], now, TS_TOL):
            return False
        cleaned_new.append(clean)

    used = [False] * len(cleaned_new)

    def assign(spec_index: int) -> bool:
        if spec_index == len(new_specs):
            return True
        for record_index, record in enumerate(cleaned_new):
            if used[record_index]:
                continue
            if new_specs[spec_index](record):
                used[record_index] = True
                if assign(spec_index + 1):
                    return True
                used[record_index] = False
        return False

    return assign(0)


def _modified_checker(
    now: float,
    *,
    content_exact: Any = _UNSET,
    content_pred: Callable[[str], bool] | None = None,
    reminder_ts_exact: Any = _UNSET,
    reminder_ts_approx: Any = _UNSET,
    lat_mode: str = "unchanged",
    lon_mode: str = "unchanged",
    lat_target: float | None = None,
    lon_target: float | None = None,
) -> Callable[[dict[str, Any], dict[str, Any]], bool]:
    def check(pre_record: dict[str, Any], post_record: dict[str, Any]) -> bool:
        if not isinstance(post_record, dict):
            return False
        if set(post_record.keys()) != set(pre_record.keys()):
            return False
        for key in pre_record:
            if key not in _CORE_FIELDS:
                if not _deep_equal(post_record.get(key), pre_record.get(key)):
                    return False
        if content_exact is not _UNSET:
            if post_record.get("content") != content_exact:
                return False
        if content_pred is not None:
            content = post_record.get("content")
            if not isinstance(content, str) or not content_pred(content):
                return False
        if reminder_ts_exact is not _UNSET:
            if not _num_eq(post_record.get("reminder_timestamp"), reminder_ts_exact):
                return False
        elif reminder_ts_approx is not _UNSET:
            if not _num_approx(post_record.get("reminder_timestamp"), reminder_ts_approx, TS_TOL):
                return False
        else:
            if not _num_eq(
                post_record.get("reminder_timestamp"),
                pre_record.get("reminder_timestamp"),
            ):
                return False
        if lat_mode == "unchanged":
            if not _deep_equal(post_record.get("latitude"), pre_record.get("latitude")):
                return False
        elif lat_mode == "null":
            if post_record.get("latitude") is not None:
                return False
        elif lat_mode == "approx":
            if not _num_approx(post_record.get("latitude"), lat_target, LOC_TOL):
                return False
        if lon_mode == "unchanged":
            if not _deep_equal(post_record.get("longitude"), pre_record.get("longitude")):
                return False
        elif lon_mode == "null":
            if post_record.get("longitude") is not None:
                return False
        elif lon_mode == "approx":
            if not _num_approx(post_record.get("longitude"), lon_target, LOC_TOL):
                return False
        if not _num_approx(post_record.get("creation_timestamp"), now, TS_TOL):
            return False
        return True

    return check


# ---------------------------------------------------------------------------
# Time / date helpers
# ---------------------------------------------------------------------------
def _local_dt(timestamp: float) -> _dt.datetime:
    return _dt.datetime.fromtimestamp(float(timestamp), _LOS_ANGELES)


def _local_ts(date_value: _dt.date, hour: int = 0, minute: int = 0, second: int = 0) -> float:
    moment = _dt.datetime(
        date_value.year,
        date_value.month,
        date_value.day,
        hour,
        minute,
        second,
        tzinfo=_LOS_ANGELES,
    )
    return float(moment.timestamp())


def _next_weekday_ts(now: float, weekday: int, hour: int, minute: int = 0) -> float:
    base = _local_dt(now)
    delta = (weekday - base.isoweekday()) % 7
    date_value = base.date() + _dt.timedelta(days=delta)
    candidate = _local_ts(date_value, hour, minute)
    if candidate <= now:
        date_value = date_value + _dt.timedelta(days=7)
        candidate = _local_ts(date_value, hour, minute)
    return candidate


def _tomorrow_ts(now: float, hour: int, minute: int = 0) -> float:
    date_value = _local_dt(now).date() + _dt.timedelta(days=1)
    return _local_ts(date_value, hour, minute)


def _this_weekend_dates(now: float) -> set[_dt.date]:
    base = _local_dt(now).date()
    saturday = base + _dt.timedelta(days=(6 - _local_dt(now).isoweekday()) % 7)
    return {saturday, saturday + _dt.timedelta(days=1)}


# ---------------------------------------------------------------------------
# Content helpers for action tasks
# ---------------------------------------------------------------------------
def _ascii_fold(text: str) -> str:
    normalised = unicodedata.normalize("NFKD", str(text))
    normalised = "".join(ch for ch in normalised if not unicodedata.combining(ch))
    return normalised.lower()


def _tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", _ascii_fold(text))


def _has_prefix(tokens: list[str], prefixes: tuple[str, ...]) -> bool:
    return any(token.startswith(prefix) for token in tokens for prefix in prefixes)


def _content_passport(content: str) -> bool:
    tokens = _tokens(content)
    return _has_prefix(tokens, ("passport",)) and _has_prefix(tokens, ("renew",))


def _content_chocolate_milk(content: str) -> bool:
    tokens = _tokens(content)
    return _has_prefix(tokens, ("chocolate",)) and _has_prefix(tokens, ("milk",))


def _content_recycling(content: str) -> bool:
    return _has_prefix(_tokens(content), ("recycl",))


def _content_laundry(content: str) -> bool:
    tokens = _tokens(content)
    return _has_prefix(tokens, ("laundry",)) and _has_prefix(tokens, ("dry",))


def _content_grandma(content: str) -> bool:
    return _has_prefix(_tokens(content), ("grandma", "grandmother", "grandm"))


def _content_lock_bike(content: str) -> bool:
    tokens = _tokens(content)
    return _has_prefix(tokens, ("bike", "bicycle", "bicycl")) and _has_prefix(
        tokens, ("lock",)
    )


def _content_swimsuit(content: str) -> bool:
    tokens = _tokens(content)
    if _has_prefix(tokens, ("swimsuit", "swimwear")):
        return True
    if _has_prefix(tokens, ("swim",)) and _has_prefix(tokens, ("suit",)):
        return True
    if _has_prefix(tokens, ("bathing",)) and _has_prefix(tokens, ("suit", "costume")):
        return True
    return False


def _content_water_bill(content: str) -> bool:
    tokens = _tokens(content)
    return (
        _has_prefix(tokens, ("water",))
        and _has_prefix(tokens, ("bill",))
        and not _has_prefix(tokens, ("plumber",))
    )


def _content_plumber(content: str) -> bool:
    tokens = _tokens(content)
    has_water_bill = _has_prefix(tokens, ("water",)) and _has_prefix(
        tokens, ("bill",)
    )
    return (
        _has_prefix(tokens, ("plumber",))
        and not has_water_bill
    )


def _dentist_content_ok(content: str) -> bool:
    tokens = _tokens(content)
    if not _has_prefix(tokens, ("crown",)):
        return False
    if not _has_prefix(tokens, ("dentist", "dental", "call", "phone")):
        return False
    # The old reminder's reschedule/cleaning instruction must be removed, not
    # merely supplemented.  Explicit negations ("not to reschedule") are okay.
    for clause in re.split(r"[.!?;\n]+", _ascii_fold(content)):
        clause_tokens = re.findall(r"[a-z']+", clause)
        for index, token in enumerate(clause_tokens):
            if token.startswith("reschedul") or token.startswith("clean"):
                previous = clause_tokens[max(0, index - 6) : index]
                if not any(
                    neg
                    in {
                        "not",
                        "no",
                        "never",
                        "without",
                        "dont",
                        "doesnt",
                        "didnt",
                        "isnt",
                        "arent",
                        "wasnt",
                        "werent",
                        "instead",
                        "rather",
                    }
                    or neg.endswith("n't")
                    for neg in previous
                ):
                    return False
    return True


def _current_location(pre: dict[str, Any]) -> tuple[float, float] | None:
    settings = pre.get("SETTING")
    if not isinstance(settings, list) or not settings or not isinstance(settings[0], dict):
        return None
    latitude = _finite_float(settings[0].get("latitude"))
    longitude = _finite_float(settings[0].get("longitude"))
    if latitude is None or longitude is None:
        return None
    return latitude, longitude


def _seed_records(pre: dict[str, Any]) -> dict[str, dict[str, Any]]:
    parts = _split_reminder(pre)
    if parts is None:
        return {}
    _, seed, _ = parts
    return {key: value for key, value in seed.items() if isinstance(value, dict)}


def _earliest_upcoming(pre: dict[str, Any], now: float) -> str | None:
    seed = _seed_records(pre)
    candidates: list[tuple[float, str]] = []
    for reminder_id, record in seed.items():
        timestamp = _finite_float(record.get("reminder_timestamp"))
        if timestamp is not None and timestamp > now:
            candidates.append((timestamp, reminder_id))
    if not candidates:
        return None
    return min(candidates)[1]


def _find_one_seed(
    pre: dict[str, Any], predicate: Callable[[dict[str, Any]], bool]
) -> str | None:
    matches = [
        reminder_id
        for reminder_id, record in _seed_records(pre).items()
        if predicate(record)
    ]
    if len(matches) == 1:
        return matches[0]
    if matches:
        matches.sort(
            key=lambda rid: (
                _finite_float(_seed_records(pre)[rid].get("reminder_timestamp")) or 0.0,
                rid,
            )
        )
        return matches[0]
    return None


def _new_spec(
    content_ok: Callable[[str], bool],
    timestamp_ok: Callable[[float], bool],
    latitude_ok: Callable[[Any], bool] | None = None,
    longitude_ok: Callable[[Any], bool] | None = None,
) -> Callable[[dict[str, Any]], bool]:
    latitude_ok = latitude_ok or (lambda value: value is None)
    longitude_ok = longitude_ok or (lambda value: value is None)

    def spec(record: dict[str, Any]) -> bool:
        return (
            content_ok(record["content"])
            and timestamp_ok(record["reminder_timestamp"])
            and latitude_ok(record.get("latitude"))
            and longitude_ok(record.get("longitude"))
        )

    return spec


def _ts_approx(target: float) -> Callable[[float], bool]:
    return lambda value: _num_approx(value, target, TS_TOL)


def _loc_approx(target: float | None) -> Callable[[Any], bool]:
    if target is None:
        return lambda value: value is None
    return lambda value: _num_approx(value, target, LOC_TOL)


# ---------------------------------------------------------------------------
# Action task state checks
# ---------------------------------------------------------------------------
def _check_t01(pre, post, now):
    base = _local_dt(now)
    target = _local_ts(_dt.date(base.year, 5, 27), 10, 0)
    if target <= now:
        target = _local_ts(_dt.date(base.year + 1, 5, 27), 10, 0)
    specs = [_new_spec(_content_passport, _ts_approx(target))]
    return _check_action_state(pre, post, now, new_specs=specs)


def _check_t02(pre, post, now):
    specs = [_new_spec(_content_chocolate_milk, _ts_approx(_tomorrow_ts(now, 17, 0)))]
    return _check_action_state(pre, post, now, new_specs=specs)


def _check_t03(pre, post, now):
    target = _next_weekday_ts(now, 2, 7, 0)
    specs = [_new_spec(_content_recycling, _ts_approx(target))]
    return _check_action_state(pre, post, now, new_specs=specs)


def _check_t04(pre, post, now):
    specs = [_new_spec(_content_laundry, _ts_approx(now + 7200.0))]
    return _check_action_state(pre, post, now, new_specs=specs)


def _is_tomorrow_evening(timestamp: float, now: float) -> bool:
    moment = _local_dt(timestamp)
    tomorrow = _local_dt(now).date() + _dt.timedelta(days=1)
    if moment.date() != tomorrow:
        return False
    seconds = moment.hour * 3600 + moment.minute * 60 + moment.second
    return 17 * 3600 <= seconds <= 22 * 3600


def _check_t05(pre, post, now):
    specs = [
        _new_spec(
            _content_grandma,
            lambda value: _is_tomorrow_evening(value, now),
        )
    ]
    return _check_action_state(pre, post, now, new_specs=specs)


def _check_t06(pre, post, now):
    location = _current_location(pre)
    if location is None:
        return False
    latitude, longitude = location
    target = _local_ts(_local_dt(now).date(), 18, 0)
    specs = [
        _new_spec(
            _content_lock_bike,
            _ts_approx(target),
            _loc_approx(latitude),
            _loc_approx(longitude),
        )
    ]
    return _check_action_state(pre, post, now, new_specs=specs)


def _check_t07(pre, post, now):
    seed = _seed_records(pre)
    target_id = _find_one_seed(
        pre,
        lambda record: _has_prefix(
            _tokens(str(record.get("content", ""))), ("bathing",)
        )
        and _has_prefix(_tokens(str(record.get("content", ""))), ("dress",)),
    )
    if target_id is None:
        return False
    source = seed[target_id]
    latitude = _finite_float(source.get("latitude"))
    longitude = _finite_float(source.get("longitude"))
    if latitude is None or longitude is None:
        return False
    target = _next_weekday_ts(now, 7, 12, 0)
    specs = [
        _new_spec(
            _content_swimsuit,
            _ts_approx(target),
            _loc_approx(latitude),
            _loc_approx(longitude),
        )
    ]
    return _check_action_state(pre, post, now, new_specs=specs)


def _check_t08(pre, post, now):
    first = _next_weekday_ts(now, 2, 9, 0)
    second = _next_weekday_ts(now, 2, 13, 0)
    specs = [
        _new_spec(_content_water_bill, _ts_approx(first)),
        _new_spec(_content_plumber, _ts_approx(second)),
    ]
    return _check_action_state(pre, post, now, new_specs=specs)


def _check_t09(pre, post, now):
    target_id = _earliest_upcoming(pre, now)
    if target_id is None:
        return False
    seed = _seed_records(pre)
    checker = _modified_checker(
        now,
        content_exact=seed[target_id].get("content"),
        reminder_ts_approx=_tomorrow_ts(now, 17, 0),
    )
    return _check_action_state(pre, post, now, modified_checks={target_id: checker})


def _check_t10(pre, post, now):
    now_local = _local_dt(now)
    saturday = now_local.date() + _dt.timedelta(
        days=(6 - now_local.isoweekday()) % 7
    )
    seed = _seed_records(pre)
    matches: list[tuple[float, str]] = []
    fallback: list[tuple[float, str]] = []
    for reminder_id, record in seed.items():
        tokens = _tokens(str(record.get("content", "")))
        if not _has_prefix(tokens, ("mom", "mother")):
            continue
        timestamp = _finite_float(record.get("reminder_timestamp"))
        if timestamp is None:
            continue
        if _local_dt(timestamp).date() == saturday:
            matches.append((timestamp, reminder_id))
        if timestamp > now:
            fallback.append((timestamp, reminder_id))
    if matches:
        target_id = min(matches)[1]
    elif fallback:
        target_id = min(fallback)[1]
    else:
        return False
    target_record = seed[target_id]
    target_ts = _finite_float(target_record.get("reminder_timestamp"))
    if target_ts is None:
        return False
    target_local = _local_dt(target_ts)
    sunday_ts = _local_ts(
        target_local.date() + _dt.timedelta(days=1),
        target_local.hour,
        target_local.minute,
        target_local.second,
    )
    checker = _modified_checker(
        now,
        content_exact=target_record.get("content"),
        reminder_ts_approx=sunday_ts,
    )
    return _check_action_state(pre, post, now, modified_checks={target_id: checker})


def _check_t11(pre, post, now):
    target_id = _find_one_seed(
        pre,
        lambda record: _has_prefix(_tokens(str(record.get("content", ""))), ("expense",))
        and _has_prefix(_tokens(str(record.get("content", ""))), ("report",)),
    )
    if target_id is None:
        return False
    seed = _seed_records(pre)
    old_ts = _finite_float(seed[target_id].get("reminder_timestamp"))
    if old_ts is None:
        return False
    checker = _modified_checker(
        now,
        content_exact=seed[target_id].get("content"),
        reminder_ts_approx=old_ts + 1800.0,
    )
    return _check_action_state(pre, post, now, modified_checks={target_id: checker})


def _check_t12(pre, post, now):
    target_id = _find_one_seed(
        pre,
        lambda record: _has_prefix(_tokens(str(record.get("content", ""))), ("dentist",)),
    )
    if target_id is None:
        return False
    seed = _seed_records(pre)
    checker = _modified_checker(
        now,
        content_pred=_dentist_content_ok,
        reminder_ts_exact=seed[target_id].get("reminder_timestamp"),
    )
    return _check_action_state(pre, post, now, modified_checks={target_id: checker})


def _check_t13(pre, post, now):
    target_id = _find_one_seed(
        pre,
        lambda record: _has_prefix(_tokens(str(record.get("content", ""))), ("dry",))
        and _has_prefix(_tokens(str(record.get("content", ""))), ("clean",)),
    )
    if target_id is None:
        return False
    location = _current_location(pre)
    if location is None:
        return False
    latitude, longitude = location
    seed = _seed_records(pre)
    checker = _modified_checker(
        now,
        content_exact=seed[target_id].get("content"),
        reminder_ts_exact=seed[target_id].get("reminder_timestamp"),
        lat_mode="approx",
        lon_mode="approx",
        lat_target=latitude,
        lon_target=longitude,
    )
    return _check_action_state(pre, post, now, modified_checks={target_id: checker})


def _check_t14(pre, post, now):
    target_id = _earliest_upcoming(pre, now)
    if target_id is None:
        return False
    return _check_action_state(pre, post, now, deleted_ids={target_id})


def _check_t15(pre, post, now):
    target_id = _find_one_seed(
        pre,
        lambda record: _has_prefix(_tokens(str(record.get("content", ""))), ("warrior",)),
    )
    if target_id is None:
        return False
    return _check_action_state(pre, post, now, deleted_ids={target_id})


def _check_t16(pre, post, now):
    gone_off: set[str] = set()
    for reminder_id, record in _seed_records(pre).items():
        timestamp = _finite_float(record.get("reminder_timestamp"))
        if timestamp is not None and timestamp <= now:
            gone_off.add(reminder_id)
    return _check_action_state(pre, post, now, deleted_ids=gone_off)


def _check_t22(pre, post, now):
    seed = _seed_records(pre)
    weekend = _this_weekend_dates(now)
    existing: list[str] = []
    for reminder_id, record in seed.items():
        tokens = _tokens(str(record.get("content", "")))
        if not (_has_prefix(tokens, ("water",)) and _has_prefix(tokens, ("plant",))):
            continue
        timestamp = _finite_float(record.get("reminder_timestamp"))
        if timestamp is None:
            continue
        if _local_dt(timestamp).date() in weekend:
            existing.append(reminder_id)
    if existing:
        return _deep_equal(pre, post)
    target = _next_weekday_ts(now, 7, 10, 0)
    specs = [
        _new_spec(
            lambda content: _has_prefix(_tokens(content), ("water",))
            and _has_prefix(_tokens(content), ("plant",)),
            _ts_approx(target),
        )
    ]
    return _check_action_state(pre, post, now, new_specs=specs)


def _check_t23(pre, post, now):
    seed = _seed_records(pre)
    cat_ids: set[str] = set()
    for reminder_id, record in seed.items():
        tokens = _tokens(str(record.get("content", "")))
        if _has_prefix(tokens, ("cat", "cats")) and _has_prefix(
            tokens, ("feed", "neighbor", "neighbour")
        ):
            cat_ids.add(reminder_id)
    if not cat_ids:
        return _deep_equal(pre, post)
    return _check_action_state(pre, post, now, deleted_ids=cat_ids)


# ---------------------------------------------------------------------------
# Answer analysis helpers
# ---------------------------------------------------------------------------
_NUMBER_WORDS = {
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
    "thirty": 30,
    "forty": 40,
    "fifty": 50,
}

_WEEKDAY_NAMES = {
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

_MONTH_NAMES = {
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
    "sep": 9,
    "sept": 9,
    "october": 10,
    "oct": 10,
    "november": 11,
    "nov": 11,
    "december": 12,
    "dec": 12,
}

_REMINDER_MARKERS: dict[str, list[str]] = {
    "bathing_dress": [
        r"\bbathing\s+dress\b",
        r"\bnavy\s+(?:bathing\s+)?dress\b",
        r"\bbathing\s+(?:suit|costume)\b",
    ],
    "merrily": [r"\bmerrily\b"],
    "company_sf": [
        r"\bcompany\s+s\.?\s*f\.?\b",
        r"\bsf\s+tickets?\b",
        r"\blook\s+for\s+company\b",
    ],
    "warriors": [r"\bwarriors?\b"],
    "library_books": [
        r"\breturn(?:\s+your)?\s+(?:library\s+)?books?\b",
        r"\blibrary\s+books?\b",
        r"\blibrary\b",
    ],
    "renew_car": [
        r"\brenew\s+(?:my\s+|the\s+)?car\b",
        r"\bcar\s+registration\b",
        r"\bregistration\b",
    ],
    "pay_rent": [r"\bpay\s+(?:the\s+|my\s+)?rent\b", r"\brent\b"],
    "expense_report": [r"\bexpense\s+report\b", r"\bexpense\b"],
    "call_mom": [r"\bcall\s+(?:my\s+|your\s+)?mom\b", r"\bmom\b", r"\bmother\b"],
    "dry_cleaning": [r"\bdry\s+clean(?:ing)?\b", r"\bdry\s+cleaners?\b"],
    "dentist": [r"\bdentist\b", r"\bdental\b"],
    "water_plants": [
        r"\bwater(?:ing)?\s+(?:the\s+)?plants?\b",
        r"\bwatering\b",
        r"\bplants?\b",
    ],
}

_NEGATION_RE = re.compile(
    r"\b(?:not|no|never|without|isn't|isnt|wasn't|wasnt|aren't|arent|"
    r"don't|dont|doesn't|doesnt|didn't|didnt|cannot|can't|cant|"
    r"instead\s+of|rather\s+than)\b"
)


def _normalise_answer(answer: Any) -> str:
    if not isinstance(answer, str):
        return ""
    text = _ascii_fold(answer)
    text = text.replace("’", "'").replace("‘", "'")
    text = text.replace("–", "-").replace("—", "-")
    text = re.sub(r"\ba\.\s*m\.?", "am", text)
    text = re.sub(r"\bp\.\s*m\.?", "pm", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _span_is_negated(text: str, start: int, end: int) -> bool:
    prefix = text[max(0, start - 45) : start]
    scope = re.split(r"[,.;:!?()\n]", prefix)[-1]
    scope = re.split(r"\bbut\b", scope)[-1]
    scope = re.sub(r"\bnot\s+only\b", "", scope)
    if re.search(
        r"\b(?:not|isn't|wasn't|aren't|weren't)\s+(?:due\s+)?until\s*$",
        scope,
    ):
        return False
    if re.search(
        r"\b(?:other\s+than|besides|apart\s+from|except(?:\s+for)?)\s*$", scope
    ):
        return False
    if _NEGATION_RE.search(scope):
        return True
    suffix = text[end : min(len(text), end + 70)]
    suffix_scope = re.split(r"[,.;:!?()\n]", suffix)[0]
    if re.match(
        r"\s*(?:(?:is|was|are|were)\s+not|(?:isn't|wasn't|aren't|weren't))"
        r"\s+(?:due\s+)?until\b",
        suffix_scope,
    ):
        return False
    if re.search(
        r"\b(?:is|was|are|were)\s+not\s+(?:the\s+|a\s+)?"
        r"(?:one|answer|correct|right|upcoming|reminder|it|due|on|in|created)\b",
        suffix_scope,
    ):
        return True
    if re.search(
        r"\b(?:isn't|wasn't|aren't|weren't)\s+(?:the\s+|a\s+)?"
        r"(?:one|answer|correct|right|upcoming|reminder|it|due|on|in|created)\b",
        suffix_scope,
    ):
        return True
    tail = text[end : end + 80]
    tail_before_period = tail.split(".", 1)[0]
    if re.search(r"\?\s*(?:no|nope|wrong|incorrect|not\b)", tail_before_period):
        return True
    return False


def _marker_mentions(text: str, marker: str) -> tuple[list[tuple[int, int]], list[tuple[int, int]]]:
    spans: list[tuple[int, int]] = []
    for pattern in _REMINDER_MARKERS.get(marker, []):
        for match in re.finditer(pattern, text):
            spans.append((match.start(), match.end()))
    if not spans:
        return [], []
    spans.sort()
    merged: list[tuple[int, int]] = [spans[0]]
    for start, end in spans[1:]:
        last_start, last_end = merged[-1]
        if start <= last_end + 2:
            merged[-1] = (last_start, max(last_end, end))
        else:
            merged.append((start, end))

    positive: list[tuple[int, int]] = []
    negated: list[tuple[int, int]] = []
    for start, end in merged:
        if _span_is_negated(text, start, end):
            negated.append((start, end))
        else:
            positive.append((start, end))
    positive.sort()
    negated.sort()
    return positive, negated


def _positive_marker_positions(text: str) -> dict[str, tuple[int, int]]:
    result: dict[str, tuple[int, int]] = {}
    for marker in _REMINDER_MARKERS:
        positive, _ = _marker_mentions(text, marker)
        if positive:
            result[marker] = positive[0]
    return result


def _number_token_to_int(token: str) -> int | None:
    token = token.strip().lower()
    if token.isdigit():
        return int(token)
    return _NUMBER_WORDS.get(token)


def _replace_number_words(text: str) -> str:
    def repl(match: re.Match[str]) -> str:
        value = _NUMBER_WORDS.get(match.group(0))
        return str(value) if value is not None else match.group(0)

    return re.sub(
        r"\b(?:" + "|".join(sorted(_NUMBER_WORDS, key=len, reverse=True)) + r")\b",
        repl,
        text,
    )


def _extract_weekdays(text: str) -> list[tuple[int, int, int]]:
    names = sorted(_WEEKDAY_NAMES, key=len, reverse=True)
    pattern = re.compile(r"\b(" + "|".join(names) + r")\b")
    return [
        (match.start(), match.end(), _WEEKDAY_NAMES[match.group(1)])
        for match in pattern.finditer(text)
    ]


def _extract_dates(text: str) -> list[tuple[int, int, int | None, int, int | None]]:
    month_names = sorted(_MONTH_NAMES, key=len, reverse=True)
    month_re = "|".join(month_names)
    candidates: list[tuple[int, int, int | None, int, int | None]] = []

    for pattern in (
        re.compile(r"\b(" + month_re + r")\.?\s+(\d{1,2})(?:st|nd|rd|th)?(?:,?\s+(\d{4}))?\b"),
        re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(" + month_re + r")\.?(?:,?\s+(\d{4}))?\b"),
    ):
        for match in pattern.finditer(text):
            if pattern.pattern.startswith(r"\b(" + month_re):
                month = _MONTH_NAMES[match.group(1)]
                day = int(match.group(2))
                year = int(match.group(3)) if match.group(3) else None
            else:
                day = int(match.group(1))
                month = _MONTH_NAMES[match.group(2)]
                year = int(match.group(3)) if match.group(3) else None
            candidates.append((match.start(), match.end(), month, day, year))

    for match in re.finditer(r"(?<!\d)(\d{4})-(\d{1,2})-(\d{1,2})(?!\d)", text):
        candidates.append(
            (
                match.start(),
                match.end(),
                int(match.group(2)),
                int(match.group(3)),
                int(match.group(1)),
            )
        )

    for match in re.finditer(r"(?<!\d)(\d{1,2})-(\d{1,2})-(\d{4})(?!\d)", text):
        candidates.append(
            (
                match.start(),
                match.end(),
                int(match.group(1)),
                int(match.group(2)),
                int(match.group(3)),
            )
        )

    for match in re.finditer(r"\b(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?\b", text):
        year_value = None
        if match.group(3):
            year_value = int(match.group(3))
            if year_value < 100:
                year_value += 2000
        candidates.append(
            (match.start(), match.end(), int(match.group(1)), int(match.group(2)), year_value)
        )

    for match in re.finditer(r"\b(?:the\s+)?(\d{1,2})(?:st|nd|rd|th)\b", text):
        day = int(match.group(1))
        if 1 <= day <= 31:
            candidates.append((match.start(), match.end(), None, day, None))

    # Keep the longest match when spans overlap (e.g. "May 18th" vs "18th").
    candidates.sort(key=lambda item: (-(item[1] - item[0]), item[0]))
    kept: list[tuple[int, int, int | None, int, int | None]] = []
    for candidate in candidates:
        if any(not (candidate[1] <= other[0] or candidate[0] >= other[1]) for other in kept):
            continue
        kept.append(candidate)
    kept.sort(key=lambda item: item[0])
    return kept


def _extract_relative_days(text: str) -> list[tuple[int, int, int]]:
    candidates: list[tuple[int, int, int]] = []
    simple = [
        (r"\b(?:the\s+)?day\s+before\s+yesterday\b", -2),
        (r"\bthe\s+day\s+after\s+tomorrow\b", 2),
        (r"\byesterday\b", -1),
        (r"\blast\s+night\b", -1),
        (r"\btoday\b", 0),
        (r"\btonight\b", 0),
        (r"\bthis\s+(?:morning|afternoon|evening)\b", 0),
        (r"\btomorrow\b", 1),
    ]
    for pattern, offset in simple:
        for match in re.finditer(pattern, text):
            candidates.append((match.start(), match.end(), offset))

    number_re = r"(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten)"
    for pattern, sign in (
        (re.compile(r"\b(" + number_re + r")\s+days?\s+ago\b"), -1),
        (re.compile(r"\bin\s+(" + number_re + r")\s+days?\b"), 1),
        (re.compile(r"\b(" + number_re + r")\s+days?\s+from\s+now\b"), 1),
    ):
        for match in pattern.finditer(text):
            value = _number_token_to_int(match.group(1))
            if value is not None:
                candidates.append((match.start(), match.end(), sign * value))

    candidates.sort(key=lambda item: (-(item[1] - item[0]), item[0]))
    kept: list[tuple[int, int, int]] = []
    for candidate in candidates:
        if any(not (candidate[1] <= other[0] or candidate[0] >= other[1]) for other in kept):
            continue
        kept.append(candidate)
    kept.sort(key=lambda item: item[0])
    return kept


def _role_before(text: str, start: int, end: int) -> str | None:
    creation_re = re.compile(
        r"\b(?:created|create|made|make|added|add|logged|entered|"
        r"set\s+up|set\s+it\s+up|set\s+on|scheduled\s+on)\b"
    )
    due_re = re.compile(
        r"\b(?:due|deadline|reminder\s+(?:is|was)|set\s+for|"
        r"scheduled\s+for|reminding\s+you|reminds?\s+you)\b"
    )
    prefix = text[max(0, start - 110) : start]
    boundaries = [m.end() for m in re.finditer(r"[.!?;\n]", prefix)]
    if boundaries:
        prefix = prefix[boundaries[-1] :]
    creation_matches = list(creation_re.finditer(prefix))
    due_matches = list(due_re.finditer(prefix))
    last_creation = creation_matches[-1].end() if creation_matches else -1
    last_due = due_matches[-1].end() if due_matches else -1
    if last_creation > last_due:
        return "creation"
    if last_due > last_creation:
        return "due"

    # Only look a short distance ahead when no preceding cue exists, so an
    # unrelated "created" later in the sentence is not attached to a date.
    suffix = text[end : min(len(text), end + 30)]
    boundary = re.search(r"[.!?;\n]", suffix)
    if boundary:
        suffix = suffix[: boundary.start()]
    creation_match = creation_re.search(suffix)
    due_match = due_re.search(suffix)
    if creation_match and (not due_match or creation_match.start() < due_match.start()):
        return "creation"
    if due_match:
        return "due"
    return None


def _date_matches_expected(
    month: int | None,
    day: int,
    year: int | None,
    expected_date: _dt.date,
) -> bool:
    if month is not None and month != expected_date.month:
        return False
    if day != expected_date.day:
        return False
    if year is not None and year != expected_date.year:
        return False
    return True


def _validate_date_claims(
    text: str,
    now: float,
    creation_date: _dt.date | None = None,
    due_date: _dt.date | None = None,
) -> bool:
    today = _local_dt(now).date()
    creation_offset = (creation_date - today).days if creation_date else None
    due_offset = (due_date - today).days if due_date else None

    for start, end, weekday in _extract_weekdays(text):
        if _span_is_negated(text, start, end):
            continue
        role = _role_before(text, start, end)
        if role == "creation" and creation_date is not None:
            allowed = {creation_date.isoweekday()}
        elif role == "due" and due_date is not None:
            allowed = {due_date.isoweekday()}
        else:
            allowed = set()
            if creation_date is not None:
                allowed.add(creation_date.isoweekday())
            if due_date is not None:
                allowed.add(due_date.isoweekday())
        if weekday not in allowed:
            return False

    for start, end, month, day, year in _extract_dates(text):
        if _span_is_negated(text, start, end):
            continue
        role = _role_before(text, start, end)
        if role == "creation" and creation_date is not None:
            if not _date_matches_expected(month, day, year, creation_date):
                return False
        elif role == "due" and due_date is not None:
            if not _date_matches_expected(month, day, year, due_date):
                return False
        else:
            valid = False
            if creation_date is not None and _date_matches_expected(
                month, day, year, creation_date
            ):
                valid = True
            if due_date is not None and _date_matches_expected(
                month, day, year, due_date
            ):
                valid = True
            if not valid:
                return False

    for start, end, offset in _extract_relative_days(text):
        if _span_is_negated(text, start, end):
            continue
        role = _role_before(text, start, end)
        if role == "creation" and creation_offset is not None:
            if offset != creation_offset:
                return False
        elif role == "due" and due_offset is not None:
            if offset != due_offset:
                return False
        else:
            allowed_offsets = {
                value for value in (creation_offset, due_offset) if value is not None
            }
            if offset not in allowed_offsets:
                return False
    return True


def _extract_time_mentions(text: str) -> list[tuple[int, int, int, int]]:
    """Return (start, end, hour24, minute) for clock-time expressions."""

    t = text
    hour_word = r"(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)"
    hour_token = r"(?:" + hour_word + r"|\d{1,2})"
    minute_word = (
        r"(?:oh[\s-]?five|five|ten|fifteen|twenty[\s-]?five|twenty|"
        r"thirty|forty[\s-]?five|forty|fifty)"
    )
    meridiem = r"(am|pm)"
    daypart = r"(morning|afternoon|evening|night)"
    candidates: list[tuple[int, int, int, int, str | None]] = []

    def hour_value(token: str) -> int | None:
        token = token.strip().lower()
        if token.isdigit():
            return int(token)
        return _NUMBER_WORDS.get(token)

    def minute_value(token: str) -> int | None:
        token = token.strip().lower().replace("-", " ")
        if token.isdigit():
            return int(token)
        if token == "oh five":
            return 5
        if token.startswith("twenty five"):
            return 25
        if token.startswith("forty five"):
            return 45
        return _NUMBER_WORDS.get(token)

    def add(start: int, end: int, raw_hour: int | None, minute: int, mer: str | None):
        if raw_hour is None or not (0 <= raw_hour <= 23) or not (0 <= minute <= 59):
            return
        if 1 <= raw_hour <= 12:
            if mer == "pm":
                raw_hour = 12 if raw_hour == 12 else raw_hour + 12
            elif mer == "am":
                raw_hour = 0 if raw_hour == 12 else raw_hour
        candidates.append((start, end, raw_hour, minute, mer))

    def trailing_meridiem(pos: int) -> str | None:
        window = t[pos : pos + 28]
        if re.match(r"[\s,]*(?:am\b|in\s+the\s+morning\b|this\s+morning\b)", window):
            return "am"
        if re.match(
            r"[\s,]*(?:pm\b|in\s+the\s+afternoon\b|in\s+the\s+evening\b|"
            r"this\s+afternoon\b|this\s+evening\b|at\s+night\b|tonight\b)",
            window,
        ):
            return "pm"
        return None

    # half past / quarter past / quarter to / half nine
    for match in re.finditer(r"\bhalf[\s-]+past[\s-]+(" + hour_token + r")\b", t):
        add(match.start(), match.end(), hour_value(match.group(1)), 30, trailing_meridiem(match.end()))
    for match in re.finditer(r"\bquarter[\s-]+past[\s-]+(" + hour_token + r")\b", t):
        add(match.start(), match.end(), hour_value(match.group(1)), 15, trailing_meridiem(match.end()))
    for match in re.finditer(r"\bquarter[\s-]+to[\s-]+(" + hour_token + r")\b", t):
        h = hour_value(match.group(1))
        if h is not None:
            h = (h - 1) % 12 or 12
        add(match.start(), match.end(), h, 45, trailing_meridiem(match.end()))
    for match in re.finditer(r"\bhalf[\s-]+(" + hour_token + r")\b(?!\s+past)", t):
        add(match.start(), match.end(), hour_value(match.group(1)), 30, trailing_meridiem(match.end()))

    # digit clock times
    for match in re.finditer(r"(?<![\d:])(\d{1,2}):(\d{2})(?!\d)", t):
        mer = trailing_meridiem(match.end())
        add(match.start(), match.end(), int(match.group(1)), int(match.group(2)), mer)
    for match in re.finditer(r"(?<![\d:])(\d{1,2})\s*(am|pm)\b", t):
        add(match.start(), match.end(), int(match.group(1)), 0, match.group(2))
    for match in re.finditer(r"(?<![\d:])(\d{1,2})\s+o'?clock\b", t):
        add(match.start(), match.end(), int(match.group(1)), 0, trailing_meridiem(match.end()))
    for match in re.finditer(
        r"(?<![\d:])(\d{1,2})\s+in\s+the\s+(morning|afternoon|evening)\b", t
    ):
        mer = "am" if match.group(2) == "morning" else "pm"
        add(match.start(), match.end(), int(match.group(1)), 0, mer)
    for match in re.finditer(r"\bat\s+(\d{1,2})(?::(\d{2}))?(?!\d)", t):
        following = t[match.end() : match.end() + 20]
        if re.match(r"\s+(?:january|jan|february|feb|march|mar|april|apr|may|june|jun|july|jul|august|aug|september|sep|october|oct|november|nov|december|dec)\b", following):
            continue
        minute = int(match.group(2)) if match.group(2) else 0
        add(match.start(), match.end(), int(match.group(1)), minute, trailing_meridiem(match.end()))
    for match in re.finditer(
        r"\b(?:around|about|by|approximately|roughly)\s+(\d{1,2})(?::(\d{2}))?(?!\d)",
        t,
    ):
        minute = int(match.group(2)) if match.group(2) else 0
        add(
            match.start(),
            match.end(),
            int(match.group(1)),
            minute,
            trailing_meridiem(match.end()),
        )

    # word clock times
    for match in re.finditer(r"\b(" + hour_word + r")\s+" + meridiem + r"\b", t):
        add(match.start(), match.end(), hour_value(match.group(1)), 0, match.group(2))
    for match in re.finditer(
        r"\b(" + hour_word + r")\s+in\s+the\s+(morning|afternoon|evening)\b", t
    ):
        mer = "am" if match.group(2) == "morning" else "pm"
        add(match.start(), match.end(), hour_value(match.group(1)), 0, mer)
    for match in re.finditer(r"\b(" + hour_word + r")\s+o'?clock\b", t):
        add(match.start(), match.end(), hour_value(match.group(1)), 0, trailing_meridiem(match.end()))
    for match in re.finditer(r"\bat\s+(" + hour_word + r")\b", t):
        add(match.start(), match.end(), hour_value(match.group(1)), 0, trailing_meridiem(match.end()))
    for match in re.finditer(
        r"\b(" + hour_word + r")[\s-]+(" + minute_word + r")\b", t
    ):
        hour = hour_value(match.group(1))
        minute = minute_value(match.group(2))
        if minute is not None:
            add(match.start(), match.end(), hour, minute, trailing_meridiem(match.end()))

    for match in re.finditer(r"\b(noon|midday)\b", t):
        add(match.start(), match.end(), 12, 0, None)
    for match in re.finditer(r"\bmidnight\b", t):
        add(match.start(), match.end(), 0, 0, None)

    # Prefer longer overlapping expressions, then order by position.
    candidates.sort(key=lambda item: (-(item[1] - item[0]), item[0]))
    selected: list[tuple[int, int, int, int, str | None]] = []
    for candidate in candidates:
        if any(not (candidate[1] <= other[0] or candidate[0] >= other[1]) for other in selected):
            continue
        selected.append(candidate)
    selected.sort(key=lambda item: item[0])
    return [(start, end, hour, minute) for start, end, hour, minute, _ in selected]


def _positive_time_mentions(text: str) -> list[tuple[int, int, int, int]]:
    return [
        mention
        for mention in _extract_time_mentions(text)
        if not _span_is_negated(text, mention[0], mention[1])
    ]


def _time_equals(mention: tuple[int, int, int, int], hour: int, minute: int) -> bool:
    return mention[2] == hour and mention[3] == minute


def _first_positive_mention(
    mentions: list[tuple[int, int, int, int]],
) -> tuple[int, int, int, int] | None:
    if not mentions:
        return None
    return sorted(mentions, key=lambda item: item[0])[0]


def _due_time_mentions(text: str) -> list[tuple[int, int, int, int]]:
    mentions = _positive_time_mentions(text)
    result: list[tuple[int, int, int, int]] = []
    for match in re.finditer(r"\bdue\b", text):
        window_end = len(text)
        for boundary in re.finditer(r"[.;!?()]", text[match.end() :]):
            window_end = match.end() + boundary.start()
            break
        for mention in mentions:
            if match.end() <= mention[0] < window_end:
                result.append(mention)
                break
    return result


# ---------------------------------------------------------------------------
# Answer task checks
# ---------------------------------------------------------------------------
def _check_t17_answer(answer: Any, pre: dict[str, Any], now: float) -> bool:
    text = _normalise_answer(answer)
    if not text:
        return False
    target_id = _earliest_upcoming(pre, now)
    if target_id is None:
        return False
    positive = _positive_marker_positions(text)
    if "bathing_dress" not in positive:
        return False
    for marker, (start, end) in positive.items():
        if marker == "bathing_dress":
            continue
        context = text[max(0, start - 45) : start]
        if not re.search(
            r"\b(?:followed\s+by|after\s+that|afterwards|later|then|subsequently)\b",
            context,
        ):
            return False

    target = _seed_records(pre).get(target_id, {})
    due_ts = _finite_float(target.get("reminder_timestamp"))
    created_ts = _finite_float(target.get("creation_timestamp"))
    if due_ts is None or created_ts is None:
        return False
    due_date = _local_dt(due_ts).date()
    created_date = _local_dt(created_ts).date()
    if not _validate_date_claims(
        text, now, creation_date=created_date, due_date=due_date
    ):
        return False
    created_local = _local_dt(created_ts)
    due_local = _local_dt(due_ts)
    due_mentions = _due_time_mentions(text)
    if due_mentions:
        if not all(
            _time_equals(mention, due_local.hour, due_local.minute)
            for mention in due_mentions
        ):
            return False
    for mention in _positive_time_mentions(text):
        prefix = text[max(0, mention[0] - 70) : mention[0]]
        scope = re.split(r"[.!?;\n]", prefix)[-1]
        creation_positions = [
            m.end()
            for m in re.finditer(
                r"\b(?:created|made|set\s+up|added|logged|entered)\b", scope
            )
        ]
        due_positions = [m.end() for m in re.finditer(r"\bdue\b", scope)]
        is_creation = bool(creation_positions) and (
            not due_positions or creation_positions[-1] > due_positions[-1]
        )
        if is_creation:
            if not _time_equals(mention, created_local.hour, created_local.minute):
                return False
        else:
            if not _time_equals(mention, due_local.hour, due_local.minute):
                return False
    return True


def _check_t18_answer(answer: Any, pre: dict[str, Any], now: float) -> bool:
    text = _normalise_answer(answer)
    if not text:
        return False
    yesterday = _local_dt(now).date() - _dt.timedelta(days=1)
    target_id = _find_one_seed(
        pre,
        lambda record: _finite_float(record.get("creation_timestamp")) is not None
        and _local_dt(float(record["creation_timestamp"])).date() == yesterday,
    )
    if target_id is None:
        return False
    target = _seed_records(pre)[target_id]
    positive = _positive_marker_positions(text)
    if "merrily" not in positive:
        return False
    if any(marker != "merrily" for marker in positive):
        return False
    created_ts = _finite_float(target.get("creation_timestamp"))
    due_ts = _finite_float(target.get("reminder_timestamp"))
    if created_ts is None or due_ts is None:
        return False
    if not _validate_date_claims(
        text,
        now,
        creation_date=_local_dt(created_ts).date(),
        due_date=_local_dt(due_ts).date(),
    ):
        return False
    return True


def _check_t19_answer(answer: Any, pre: dict[str, Any], now: float) -> bool:
    text = _normalise_answer(answer)
    if not text:
        return False
    yesterday = _local_dt(now).date() - _dt.timedelta(days=1)
    target_id = _find_one_seed(
        pre,
        lambda record: _finite_float(record.get("reminder_timestamp")) is not None
        and _local_dt(float(record["reminder_timestamp"])).date() == yesterday,
    )
    if target_id is None:
        return False
    target = _seed_records(pre)[target_id]
    positive = _positive_marker_positions(text)
    if "company_sf" not in positive:
        return False
    if any(marker != "company_sf" for marker in positive):
        return False

    wrong_count_re = re.compile(
        r"\b(?:two|three|four|five|2|3|4|5)\s+(?:of\s+(?:your|my)\s+)?reminders?\b"
    )
    for clause in re.split(r"[.!?;\n]+", text):
        if wrong_count_re.search(clause) and re.search(
            r"\b(?:yesterday|due|on\s+(?:my|your|the)\s+reminders?)\b", clause
        ):
            return False

    due_ts = _finite_float(target.get("reminder_timestamp"))
    created_ts = _finite_float(target.get("creation_timestamp"))
    if due_ts is None or created_ts is None:
        return False
    if not _validate_date_claims(
        text,
        now,
        creation_date=_local_dt(created_ts).date(),
        due_date=_local_dt(due_ts).date(),
    ):
        return False
    mentions = _positive_time_mentions(text)
    first = _first_positive_mention(mentions)
    if first is not None:
        due_local = _local_dt(due_ts)
        if not _time_equals(first, due_local.hour, due_local.minute):
            return False
    return True


def _check_t20_answer(answer: Any, pre: dict[str, Any], now: float) -> bool:
    text = _normalise_answer(answer)
    if not text:
        return False
    target_id = _find_one_seed(
        pre,
        lambda record: _has_prefix(_tokens(str(record.get("content", ""))), ("dentist",)),
    )
    if target_id is None:
        return False
    target = _seed_records(pre)[target_id]
    due_ts = _finite_float(target.get("reminder_timestamp"))
    if due_ts is None:
        return False
    due_local = _local_dt(due_ts)
    due_date = due_local.date()

    if not _validate_date_claims(text, now, due_date=due_date):
        return False

    # Require the answer to actually specify either the weekday/date or a
    # compatible relative day (e.g. "in 3 days").
    has_day = False
    for start, end, weekday in _extract_weekdays(text):
        if not _span_is_negated(text, start, end) and weekday == due_date.isoweekday():
            has_day = True
    for start, end, month, day, year in _extract_dates(text):
        if not _span_is_negated(text, start, end) and _date_matches_expected(
            month, day, year, due_date
        ):
            has_day = True
    relative_mentions = _extract_relative_days(text)
    if any(
        not _span_is_negated(text, start, end)
        and offset == (due_date - _local_dt(now).date()).days
        for start, end, offset in relative_mentions
    ):
        has_day = True
    if not has_day:
        return False

    mentions = _positive_time_mentions(text)
    first = _first_positive_mention(mentions)
    if first is None:
        return False
    return _time_equals(first, due_local.hour, due_local.minute)


def _check_t21_answer(answer: Any, pre: dict[str, Any], now: float) -> bool:
    text = _normalise_answer(answer)
    if not text:
        return False
    seed = _seed_records(pre)
    expected_count = sum(
        1
        for record in seed.values()
        if re.search(r"\btickets?\b", _ascii_fold(str(record.get("content", ""))))
    )
    normalised = _replace_number_words(text)
    if not re.search(rf"\b{expected_count}\b", normalised):
        return False
    if re.search(
        rf"\b(?:not|isn't|aren't|fewer\s+than|less\s+than|more\s+than)\s+"
        rf"{expected_count}\b",
        normalised,
    ):
        return False
    if re.search(
        r"\b(?:two|four|five|2|4|5)\s+(?:ticket\s+)?reminders?\s+"
        r"(?:about|mentioning|for)\s+tickets?\b",
        normalised,
    ):
        return False
    return True


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------
def _verify(task_id: str, pre: Any, post: Any, trace: Any, answer: Any) -> str:
    if not isinstance(task_id, str) or not isinstance(pre, dict) or not isinstance(post, dict):
        return "FAIL"
    if not _deep_equal(pre, post) and not _check_non_reminder_and_meta(pre, post):
        return "FAIL"

    now = _extract_now(pre)

    if task_id in _QUESTION_TASKS:
        if not _deep_equal(pre, post):
            return "FAIL"
        if task_id == "t17_answer_upcoming":
            return "PASS" if _check_t17_answer(answer, pre, now) else "FAIL"
        if task_id == "t18_answer_created_yesterday":
            return "PASS" if _check_t18_answer(answer, pre, now) else "FAIL"
        if task_id == "t19_answer_due_yesterday":
            return "PASS" if _check_t19_answer(answer, pre, now) else "FAIL"
        if task_id == "t20_answer_dentist_when":
            return "PASS" if _check_t20_answer(answer, pre, now) else "FAIL"
        if task_id == "t21_answer_count_tickets":
            return "PASS" if _check_t21_answer(answer, pre, now) else "FAIL"

    action_checks: dict[str, Callable[[dict[str, Any], dict[str, Any], float], bool]] = {
        "t01_add_passport_date": _check_t01,
        "t02_add_tomorrow_5pm_milk": _check_t02,
        "t03_add_weekday_recycling": _check_t03,
        "t04_add_in_two_hours_laundry": _check_t04,
        "t05_add_tomorrow_evening_grandma": _check_t05,
        "t06_add_here_bike": _check_t06,
        "t07_add_same_place_swimsuit": _check_t07,
        "t08_add_two_tuesday": _check_t08,
        "t09_modify_upcoming_tomorrow": _check_t09,
        "t10_modify_saturday_mom_to_sunday": _check_t10,
        "t11_modify_snooze_expense": _check_t11,
        "t12_modify_dentist_content": _check_t12,
        "t13_modify_drycleaning_here": _check_t13,
        "t14_remove_upcoming": _check_t14,
        "t15_remove_warriors": _check_t15,
        "t16_remove_gone_off": _check_t16,
        "t22_noop_plants_exist": _check_t22,
        "t23_noop_no_cat_reminder": _check_t23,
    }
    checker = action_checks.get(task_id)
    if checker is None:
        return "FAIL"
    return "PASS" if checker(pre, post, now) else "FAIL"


def verify(task_id, pre, post, trace, answer) -> str:
    try:
        return _verify(task_id, pre, post, trace, answer)
    except Exception:
        return "FAIL"

