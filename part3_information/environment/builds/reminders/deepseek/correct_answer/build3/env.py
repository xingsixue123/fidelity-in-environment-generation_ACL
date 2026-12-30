from __future__ import annotations

import copy
import json
import math
import os
import re
import uuid
from datetime import datetime
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo


LA_TZ = ZoneInfo("America/Los_Angeles")

DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)

DEFAULT_NOW = 1778862600.0  # 2026-05-15 09:30:00 America/Los_Angeles

REMINDER_COLUMNS = [
    "reminder_id",
    "content",
    "creation_timestamp",
    "reminder_timestamp",
    "latitude",
    "longitude",
]

DEFAULT_TASK_FILES = {
    "t01_add_passport_date": "pre_states/state_000.json",
    "t02_add_tomorrow_5pm_milk": "pre_states/state_000.json",
    "t03_add_weekday_recycling": "pre_states/state_000.json",
    "t04_add_in_two_hours_laundry": "pre_states/state_000.json",
    "t05_add_tomorrow_evening_grandma": "pre_states/state_000.json",
    "t06_add_here_bike": "pre_states/state_000.json",
    "t07_add_same_place_swimsuit": "pre_states/state_000.json",
    "t08_add_two_tuesday": "pre_states/state_000.json",
    "t09_modify_upcoming_tomorrow": "pre_states/state_000.json",
    "t10_modify_saturday_mom_to_sunday": "pre_states/state_000.json",
    "t11_modify_snooze_expense": "pre_states/state_000.json",
    "t12_modify_dentist_content": "pre_states/state_000.json",
    "t13_modify_drycleaning_here": "pre_states/state_000.json",
    "t14_remove_upcoming": "pre_states/state_000.json",
    "t15_remove_warriors": "pre_states/state_000.json",
    "t16_remove_gone_off": "pre_states/state_000.json",
    "t17_answer_upcoming": "pre_states/state_000.json",
    "t18_answer_created_yesterday": "pre_states/state_000.json",
    "t19_answer_due_yesterday": "pre_states/state_000.json",
    "t20_answer_dentist_when": "pre_states/state_000.json",
    "t21_answer_count_tickets": "pre_states/state_000.json",
    "t22_noop_plants_exist": "pre_states/state_000.json",
    "t23_noop_no_cat_reminder": "pre_states/state_000.json",
}

_NAMESPACE = uuid.UUID("8b5c2f5c-7d20-5e8e-9e16-2a3c4d5e6f70")

_STOPWORDS = {
    "a",
    "an",
    "and",
    "at",
    "for",
    "i",
    "in",
    "me",
    "my",
    "of",
    "on",
    "or",
    "the",
    "to",
    "your",
}


class _CallError(Exception):
    pass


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

    found = from_mapping(state)
    if found is not None:
        return found

    setting = state.get("SETTING")
    if isinstance(setting, list):
        for entry in setting:
            found = from_mapping(entry)
            if found is not None:
                return found
    elif isinstance(setting, dict):
        found = from_mapping(setting)
        if found is not None:
            return found

    sandbox = state.get("SANDBOX")
    if isinstance(sandbox, dict):
        found = from_mapping(sandbox)
        if found is not None:
            return found

    return DEFAULT_NOW


def _is_number(value: Any) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


def _require_str(args: dict, name: str) -> str:
    if name not in args:
        raise _CallError(f"ValueError: missing required argument '{name}'")
    value = args[name]
    if not isinstance(value, str):
        raise _CallError(f"TypeError: argument '{name}' must be a string")
    return value


def _optional_str(args: dict, name: str, default: str | None = None) -> str | None:
    if name not in args:
        return default
    value = args[name]
    if not isinstance(value, str):
        raise _CallError(f"TypeError: argument '{name}' must be a string")
    return value


def _require_float(args: dict, name: str) -> float:
    if name not in args:
        raise _CallError(f"ValueError: missing required argument '{name}'")
    value = args[name]
    if not _is_number(value):
        raise _CallError(f"TypeError: argument '{name}' must be a number")
    return float(value)


def _optional_float(
    args: dict, name: str, default: float | None = None, nullable: bool = False
) -> float | None:
    if name not in args:
        return default
    value = args[name]
    if value is None and nullable:
        return None
    if not _is_number(value):
        suffix = " or null" if nullable else ""
        raise _CallError(f"TypeError: argument '{name}' must be a number{suffix}")
    return float(value)


def _require_int(args: dict, name: str) -> int:
    if name not in args:
        raise _CallError(f"ValueError: missing required argument '{name}'")
    value = args[name]
    if isinstance(value, bool):
        raise _CallError(f"TypeError: argument '{name}' must be an integer")
    if isinstance(value, int):
        return value
    if isinstance(value, float) and math.isfinite(value) and value.is_integer():
        return int(value)
    raise _CallError(f"TypeError: argument '{name}' must be an integer")


def _optional_int(args: dict, name: str, default: int = 0) -> int:
    if name not in args:
        return default
    return _require_int(args, name)


def _check_allowed_keys(tool: str, args: dict, allowed: set[str]) -> None:
    unknown = sorted(set(args) - allowed, key=str)
    if unknown:
        joined = ", ".join(repr(key) for key in unknown)
        raise _CallError(f"ValueError: unknown argument(s) for {tool}: {joined}")


def _normalize_text(value: Any) -> str:
    if value is None:
        return ""
    text = str(value).lower().replace("’", "'")
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return " ".join(text.split())


def _stem(token: str) -> str:
    if len(token) > 3 and token.endswith("ies"):
        return token[:-3] + "y"
    if len(token) > 3 and token.endswith("es"):
        return token[:-2]
    if len(token) > 2 and token.endswith("s"):
        return token[:-1]
    return token


def _fuzzy_content_match(query: str, content: str) -> bool:
    q = _normalize_text(query)
    c = _normalize_text(content)

    if not q:
        return True
    if q in c:
        return True

    q_tokens = q.split()
    c_tokens = c.split()
    c_stems = [_stem(token) for token in c_tokens]
    significant = [token for token in q_tokens if token not in _STOPWORDS]
    if not significant:
        significant = q_tokens

    if significant:
        all_matched = True
        for query_token in significant:
            query_stem = _stem(query_token)
            matched = False
            for content_token, content_stem in zip(c_tokens, c_stems):
                if query_token == content_token or query_stem == content_stem:
                    matched = True
                    break
                if min(len(query_token), len(content_token)) >= 3:
                    ratio = SequenceMatcher(
                        None, query_token, content_token
                    ).ratio()
                    if ratio >= 0.8:
                        matched = True
                        break
            if not matched:
                all_matched = False
                break
        if all_matched:
            return True

    if SequenceMatcher(None, q, c).ratio() >= 0.7:
        return True

    if len(q) >= 4 and len(c) >= len(q):
        best = 0.0
        for index in range(len(c) - len(q) + 1):
            ratio = SequenceMatcher(None, q, c[index : index + len(q)]).ratio()
            if ratio > best:
                best = ratio
                if best >= 0.85:
                    return True

    return False


class Env:
    def __init__(self) -> None:
        self._state: dict | None = None
        self._task_id: str | None = None
        self._now: float = DEFAULT_NOW
        self._id_seq: int = 0

    def reset(self, task_id: str) -> None:
        loaded = self._load_pre_state(task_id)
        if not isinstance(loaded, dict):
            raise ValueError("pre-state must be a JSON object")
        self._state = copy.deepcopy(loaded)
        self._task_id = task_id
        self._now = _extract_now(self._state)
        self._id_seq = 0

    def state(self) -> dict:
        if self._state is None:
            return {}
        return copy.deepcopy(self._state)

    def call(self, tool: str, args: dict | None = None) -> dict:
        echo_args: Any = {} if args is None else args
        try:
            if not isinstance(tool, str):
                raise _CallError(
                    f"Unknown tool '{tool}': not part of this unit's surface"
                )
            if tool not in _TOOL_HANDLERS:
                raise _CallError(
                    f"Unknown tool '{tool}': not part of this unit's surface"
                )
            if self._state is None:
                raise _CallError("RuntimeError: environment has not been reset")
            if args is None:
                args = {}
            if not isinstance(args, dict):
                raise _CallError("TypeError: tool arguments must be a JSON object/dict")
            echo_args = copy.deepcopy(args)
            result = _TOOL_HANDLERS[tool](self, args)
            return {
                "tool": tool,
                "args": echo_args,
                "ok": True,
                "result": result,
                "error": None,
            }
        except Exception as exc:
            if isinstance(exc, _CallError):
                message = str(exc)
            else:
                message = f"{type(exc).__name__}: {exc}"
            try:
                echoed = copy.deepcopy(echo_args)
            except Exception:
                echoed = echo_args if isinstance(echo_args, (dict, list, str, int, float, bool)) or echo_args is None else {}
            tool_name = tool if isinstance(tool, str) else str(tool)
            return {
                "tool": tool_name,
                "args": echoed,
                "ok": False,
                "result": None,
                "error": message,
            }

    def _load_pre_state(self, task_id: str) -> dict:
        pre_dir = Path(os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES))

        index_path: Path | None = None
        if pre_dir.is_file() and pre_dir.suffix == ".json":
            index_path = pre_dir
            pre_dir = pre_dir.parent
        else:
            for candidate in (
                pre_dir / "pre_state_index.json",
                pre_dir.parent / "pre_state_index.json",
            ):
                if candidate.is_file():
                    index_path = candidate
                    break

        mapping: dict[str, str] | None = None
        if index_path is not None:
            with index_path.open("r", encoding="utf-8") as handle:
                raw_mapping = json.load(handle)
            if isinstance(raw_mapping, dict):
                mapping = raw_mapping

        if mapping is None:
            mapping = DEFAULT_TASK_FILES

        if task_id not in mapping:
            raise ValueError(f"Unknown task_id {task_id!r}: no pre-state mapping found")

        relative = mapping[task_id]
        if not isinstance(relative, str):
            raise ValueError(f"Invalid pre-state path for task_id {task_id!r}")

        candidates: list[Path] = []
        if index_path is not None:
            spec_root = index_path.parent
            candidates.append(spec_root / relative)
            candidates.append(spec_root / Path(relative).name)
        candidates.append(pre_dir / relative)
        candidates.append(pre_dir / Path(relative).name)
        candidates.append(pre_dir / "pre_states" / Path(relative).name)
        candidates.append(pre_dir.parent / relative)

        for candidate in candidates:
            if candidate.is_file():
                with candidate.open("r", encoding="utf-8") as handle:
                    return json.load(handle)

        raise FileNotFoundError(
            f"Pre-state file not found for task_id {task_id!r} (looked for {relative!r})"
        )

    def _reminder_storage(self, create: bool = False) -> dict:
        if self._state is None:
            raise _CallError("RuntimeError: environment has not been reset")
        reminder = self._state.get("REMINDER")
        if not isinstance(reminder, dict):
            if not create:
                raise _CallError("NoDataError: REMINDER table is unavailable")
            reminder = {
                "columns": list(REMINDER_COLUMNS),
                "id_anomalies": [],
                "new": [],
                "seed": {},
            }
            self._state["REMINDER"] = reminder
        if create:
            if not isinstance(reminder.get("seed"), dict):
                reminder["seed"] = {}
            if not isinstance(reminder.get("new"), list):
                reminder["new"] = []
            if not isinstance(reminder.get("columns"), list):
                reminder["columns"] = list(REMINDER_COLUMNS)
            if not isinstance(reminder.get("id_anomalies"), list):
                reminder["id_anomalies"] = []
        return reminder

    def _iter_reminder_entries(self) -> list[tuple[str | None, dict, str, Any]]:
        reminder = self._reminder_storage()
        entries: list[tuple[str | None, dict, str, Any]] = []
        seed = reminder.get("seed")
        if isinstance(seed, dict):
            for reminder_id, row in seed.items():
                if isinstance(row, dict):
                    entries.append((str(reminder_id), row, "seed", reminder_id))
        new = reminder.get("new")
        if isinstance(new, list):
            for index, row in enumerate(new):
                if isinstance(row, dict):
                    reminder_id = row.get("reminder_id")
                    if not isinstance(reminder_id, str):
                        reminder_id = None
                    entries.append((reminder_id, row, "new", index))
        elif isinstance(new, dict):
            for reminder_id, row in new.items():
                if isinstance(row, dict):
                    entries.append((str(reminder_id), row, "new", reminder_id))
        return entries

    def _find_reminder(self, reminder_id: str) -> list[tuple[str, dict, str, Any]]:
        return [
            (rid, row, source, loc)
            for rid, row, source, loc in self._iter_reminder_entries()
            if rid == reminder_id
        ]

    def _all_reminder_ids(self) -> set[str]:
        return {rid for rid, _, _, _ in self._iter_reminder_entries() if rid is not None}

    def _as_reminder_record(self, reminder_id: str, row: dict) -> dict:
        columns = self._reminder_storage().get("columns", REMINDER_COLUMNS)
        if not isinstance(columns, list):
            columns = REMINDER_COLUMNS
        record: dict[str, Any] = {"reminder_id": reminder_id}
        for column in REMINDER_COLUMNS[1:]:
            record[column] = row.get(column)
        for column in columns:
            if column not in record:
                record[column] = row.get(column)
        ordered = {column: record.get(column) for column in columns if column in record}
        if "reminder_id" not in ordered:
            ordered = {"reminder_id": reminder_id, **ordered}
        return ordered


def _tool_add_reminder(env: Env, args: dict) -> str:
    _check_allowed_keys(
        "add_reminder", args, {"content", "reminder_timestamp", "latitude", "longitude"}
    )
    content = _require_str(args, "content")
    reminder_timestamp = _require_float(args, "reminder_timestamp")
    latitude = _optional_float(args, "latitude", default=None, nullable=True)
    longitude = _optional_float(args, "longitude", default=None, nullable=True)

    reminder = env._reminder_storage(create=True)
    existing_ids = env._all_reminder_ids()

    reminder_id = ""
    while True:
        env._id_seq += 1
        key = "|".join(
            [
                str(env._id_seq),
                content,
                repr(reminder_timestamp),
                repr(latitude),
                repr(longitude),
                repr(env._now),
            ]
        )
        reminder_id = str(uuid.uuid5(_NAMESPACE, key))
        if reminder_id not in existing_ids:
            break

    row = {
        "reminder_id": reminder_id,
        "content": content,
        "creation_timestamp": float(env._now),
        "reminder_timestamp": float(reminder_timestamp),
        "latitude": latitude,
        "longitude": longitude,
    }
    new_store = reminder.get("new")
    if isinstance(new_store, list):
        new_store.append(row)
    elif isinstance(new_store, dict):
        new_store[reminder_id] = row
    else:
        reminder["new"] = [row]
    return reminder_id


def _tool_modify_reminder(env: Env, args: dict) -> str:
    _check_allowed_keys(
        "modify_reminder",
        args,
        {"reminder_id", "content", "reminder_timestamp", "latitude", "longitude"},
    )
    reminder_id = _require_str(args, "reminder_id")

    optional_names = ("content", "reminder_timestamp", "latitude", "longitude")
    if not any(name in args for name in optional_names):
        raise _CallError(
            "ValueError: modify_reminder requires at least one field to modify"
        )

    content = _optional_str(args, "content") if "content" in args else None
    reminder_timestamp = (
        _require_float(args, "reminder_timestamp")
        if "reminder_timestamp" in args
        else None
    )
    latitude_provided = "latitude" in args
    longitude_provided = "longitude" in args
    latitude = (
        _optional_float(args, "latitude", nullable=True) if latitude_provided else None
    )
    longitude = (
        _optional_float(args, "longitude", nullable=True)
        if longitude_provided
        else None
    )

    matches = env._find_reminder(reminder_id)
    if not matches:
        raise _CallError(
            f"NoDataError: reminder with id {reminder_id!r} was not found"
        )
    reminder_store = env._reminder_storage()
    anomalies = reminder_store.get("id_anomalies", [])
    if len(matches) > 1 or (isinstance(anomalies, list) and reminder_id in anomalies):
        raise _CallError(
            f"DuplicateError: multiple reminders found with id {reminder_id!r}"
        )

    _, row, _, _ = matches[0]
    if "content" in args:
        row["content"] = content
    if "reminder_timestamp" in args:
        row["reminder_timestamp"] = float(reminder_timestamp)
    if latitude_provided:
        row["latitude"] = latitude
    if longitude_provided:
        row["longitude"] = longitude
    row["creation_timestamp"] = float(env._now)
    return reminder_id


def _tool_search_reminder(env: Env, args: dict) -> list[dict]:
    allowed = {
        "reminder_id",
        "content",
        "creation_timestamp_lowerbound",
        "creation_timestamp_upperbound",
        "reminder_timestamp_lowerbound",
        "reminder_timestamp_upperbound",
        "latitude",
        "longitude",
    }
    _check_allowed_keys("search_reminder", args, allowed)
    if not args:
        raise _CallError(
            "ValueError: search_reminder requires at least one search criterion"
        )

    reminder_id_filter = (
        _optional_str(args, "reminder_id") if "reminder_id" in args else None
    )
    content_filter = (
        _optional_str(args, "content") if "content" in args else None
    )
    creation_lb = (
        _require_float(args, "creation_timestamp_lowerbound")
        if "creation_timestamp_lowerbound" in args
        else None
    )
    creation_ub = (
        _require_float(args, "creation_timestamp_upperbound")
        if "creation_timestamp_upperbound" in args
        else None
    )
    reminder_lb = (
        _require_float(args, "reminder_timestamp_lowerbound")
        if "reminder_timestamp_lowerbound" in args
        else None
    )
    reminder_ub = (
        _require_float(args, "reminder_timestamp_upperbound")
        if "reminder_timestamp_upperbound" in args
        else None
    )
    latitude_filter = (
        _require_float(args, "latitude") if "latitude" in args else None
    )
    longitude_filter = (
        _require_float(args, "longitude") if "longitude" in args else None
    )

    results: list[dict] = []
    for rid, row, _, _ in env._iter_reminder_entries():
        if rid is None:
            continue
        record = env._as_reminder_record(rid, row)

        if reminder_id_filter is not None and rid != reminder_id_filter:
            continue
        if content_filter is not None:
            content_value = record.get("content")
            if not isinstance(content_value, str):
                content_value = "" if content_value is None else str(content_value)
            if not _fuzzy_content_match(content_filter, content_value):
                continue

        created = record.get("creation_timestamp")
        if not _is_number(created):
            if creation_lb is not None or creation_ub is not None:
                continue
        else:
            created_float = float(created)
            if creation_lb is not None and created_float < creation_lb:
                continue
            if creation_ub is not None and created_float > creation_ub:
                continue

        due = record.get("reminder_timestamp")
        if not _is_number(due):
            if reminder_lb is not None or reminder_ub is not None:
                continue
        else:
            due_float = float(due)
            if reminder_lb is not None and due_float < reminder_lb:
                continue
            if reminder_ub is not None and due_float > reminder_ub:
                continue

        if latitude_filter is not None:
            lat = record.get("latitude")
            if not _is_number(lat) or float(lat) != latitude_filter:
                continue
        if longitude_filter is not None:
            lon = record.get("longitude")
            if not _is_number(lon) or float(lon) != longitude_filter:
                continue

        results.append(record)

    def sort_key(record: dict) -> tuple[float, str]:
        due = record.get("reminder_timestamp")
        due_value = float(due) if _is_number(due) else float("inf")
        return (due_value, str(record.get("reminder_id", "")))

    results.sort(key=sort_key)
    return results


def _tool_remove_reminder(env: Env, args: dict) -> str:
    _check_allowed_keys("remove_reminder", args, {"reminder_id"})
    reminder_id = _require_str(args, "reminder_id")
    matches = env._find_reminder(reminder_id)
    if not matches:
        raise _CallError(
            f"NoDataError: reminder with id {reminder_id!r} was not found"
        )

    reminder = env._reminder_storage()
    seed = reminder.get("seed")
    if isinstance(seed, dict) and reminder_id in seed:
        del seed[reminder_id]

    new = reminder.get("new")
    if isinstance(new, list):
        reminder["new"] = [
            row
            for row in new
            if not (isinstance(row, dict) and row.get("reminder_id") == reminder_id)
        ]
    elif isinstance(new, dict):
        new.pop(reminder_id, None)

    return reminder_id


def _tool_get_current_timestamp(env: Env, args: dict) -> float:
    _check_allowed_keys("get_current_timestamp", args, set())
    return float(env._now)


def _tool_timestamp_to_datetime_info(env: Env, args: dict) -> dict:
    _check_allowed_keys("timestamp_to_datetime_info", args, {"timestamp"})
    timestamp = _require_float(args, "timestamp")
    try:
        dt = datetime.fromtimestamp(timestamp, LA_TZ)
    except (OverflowError, OSError, ValueError) as exc:
        raise _CallError(f"ValueError: invalid timestamp: {exc}") from exc
    return {
        "year": int(dt.year),
        "month": int(dt.month),
        "day": int(dt.day),
        "hour": int(dt.hour),
        "minute": int(dt.minute),
        "second": int(dt.second),
        "isoweekday": int(dt.isoweekday()),
    }


def _tool_datetime_info_to_timestamp(env: Env, args: dict) -> float:
    fields = ("year", "month", "day", "hour", "minute", "second")
    _check_allowed_keys("datetime_info_to_timestamp", args, set(fields))
    values = {field: _require_int(args, field) for field in fields}
    try:
        dt = datetime(
            year=values["year"],
            month=values["month"],
            day=values["day"],
            hour=values["hour"],
            minute=values["minute"],
            second=values["second"],
            tzinfo=LA_TZ,
        )
        timestamp = float(dt.timestamp())
    except (OverflowError, OSError, ValueError) as exc:
        raise _CallError(f"ValueError: invalid date/time: {exc}") from exc
    if not math.isfinite(timestamp):
        raise _CallError("ValueError: resulting timestamp is not finite")
    return timestamp


def _tool_shift_timestamp(env: Env, args: dict) -> float:
    allowed = {"timestamp", "weeks", "days", "hours", "minutes", "seconds"}
    _check_allowed_keys("shift_timestamp", args, allowed)
    timestamp = _require_float(args, "timestamp")
    weeks = _optional_int(args, "weeks", 0)
    days = _optional_int(args, "days", 0)
    hours = _optional_int(args, "hours", 0)
    minutes = _optional_int(args, "minutes", 0)
    seconds = _optional_int(args, "seconds", 0)
    delta_seconds = (
        weeks * 7 * 24 * 3600
        + days * 24 * 3600
        + hours * 3600
        + minutes * 60
        + seconds
    )
    shifted = timestamp + delta_seconds
    if not math.isfinite(shifted):
        raise _CallError("ValueError: shifted timestamp is not finite")
    return float(shifted)


def _tool_get_current_location(env: Env, args: dict) -> dict:
    _check_allowed_keys("get_current_location", args, set())
    setting = env._state.get("SETTING") if env._state is not None else None
    entry: dict | None = None
    if isinstance(setting, list):
        for item in setting:
            if isinstance(item, dict):
                entry = item
                break
    elif isinstance(setting, dict):
        entry = setting

    if entry is None:
        raise _CallError("NoDataError: current location settings are unavailable")
    if not entry.get("location_service"):
        raise _CallError("PermissionError: location service is not turned on")

    latitude = entry.get("latitude")
    longitude = entry.get("longitude")
    if not _is_number(latitude) or not _is_number(longitude):
        raise _CallError("NoDataError: current location is unavailable")
    return {"latitude": float(latitude), "longitude": float(longitude)}


_TOOL_HANDLERS = {
    "add_reminder": _tool_add_reminder,
    "modify_reminder": _tool_modify_reminder,
    "search_reminder": _tool_search_reminder,
    "remove_reminder": _tool_remove_reminder,
    "get_current_timestamp": _tool_get_current_timestamp,
    "timestamp_to_datetime_info": _tool_timestamp_to_datetime_info,
    "datetime_info_to_timestamp": _tool_datetime_info_to_timestamp,
    "shift_timestamp": _tool_shift_timestamp,
    "get_current_location": _tool_get_current_location,
}
