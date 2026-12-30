"""Deterministic simulator for the reminder, clock, and location tools."""

from __future__ import annotations

import copy
import json
import math
import os
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo


NOW = 1778862600.0
TIMEZONE = ZoneInfo("America/Los_Angeles")
DEFAULT_PRE_STATE_DIR = (
    "<data>/"
    "pre_states"
)


class Env:
    def __init__(self) -> None:
        self._state: dict = {}
        self._task_id: str | None = None
        self._id_counter = 0
        self._new_ids: dict[str, dict] = {}

    def reset(self, task_id: str) -> None:
        directory = Path(os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATE_DIR))
        index_path = directory.parent / "pre_state_index.json"
        with index_path.open("r", encoding="utf-8") as handle:
            index = json.load(handle)
        if task_id not in index:
            raise ValueError(f"Unknown task_id {task_id!r}")
        relative_path = Path(index[task_id])
        candidates = []
        if relative_path.is_absolute():
            candidates.append(relative_path)
        else:
            candidates.extend((directory.parent / relative_path, directory / relative_path))
        state_path = next((path for path in candidates if path.is_file()), None)
        if state_path is None:
            raise FileNotFoundError(f"No pre-state file for {task_id!r}")
        with state_path.open("r", encoding="utf-8") as handle:
            loaded = json.load(handle)
        if not isinstance(loaded, dict):
            raise ValueError("The pre-state must be a JSON object")
        self._state = loaded
        self._task_id = task_id
        self._id_counter = 0
        self._new_ids = {}

    def state(self) -> dict:
        return copy.deepcopy(self._state)

    def call(self, tool: str, args: dict) -> dict:
        result = None
        error = None
        try:
            if not isinstance(tool, str):
                raise ValueError("Tool name must be a string")
            if not isinstance(args, dict):
                raise TypeError("Tool arguments must be a dictionary")
            if not all(isinstance(key, str) for key in args):
                raise TypeError("Tool argument names must be strings")
            if tool not in _HANDLERS:
                result = None
                error = f"Unknown tool {tool!r}: not part of this unit's surface"
            else:
                if not self._state:
                    raise RuntimeError("Environment has not been reset")
                result = _HANDLERS[tool](self, args)
        except Exception as exc:
            result = None
            error = str(exc) or exc.__class__.__name__
        return {
            "tool": tool,
            "args": copy.deepcopy(args),
            "ok": error is None,
            "result": result,
            "error": error,
        }

    def _new_id(self) -> str:
        existing = set(self._state.get("REMINDER", {}).get("seed", {}))
        while True:
            self._id_counter += 1
            identifier = f"generated-{self._id_counter:08d}"
            if identifier not in existing and identifier not in self._new_ids:
                return identifier


def _fail(message: str) -> None:
    raise ValueError(message)


def _reject_unknown(args: dict, allowed: set[str]) -> None:
    unknown = sorted(set(args) - allowed)
    if unknown:
        _fail(f"Unknown argument(s): {', '.join(unknown)}")


def _require(args: dict, names: tuple[str, ...]) -> None:
    missing = [name for name in names if name not in args]
    if missing:
        _fail(f"Missing required argument(s): {', '.join(missing)}")


def _string(value: object, name: str, *, nonempty: bool = False) -> str:
    if not isinstance(value, str) or (nonempty and not value.strip()):
        _fail(f"{name} must be a {'non-empty ' if nonempty else ''}string")
    return value


def _number(value: object, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        _fail(f"{name} must be a number")
    number = float(value)
    if not math.isfinite(number):
        _fail(f"{name} must be finite")
    return number


def _integer(value: object, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        _fail(f"{name} must be an integer")
    return value


def _optional_number(args: dict, name: str, default: object = None) -> float | None | object:
    if name not in args:
        return default
    if args[name] is None:
        return None
    return _number(args[name], name)


def _check_coordinates(latitude: float | None, longitude: float | None) -> None:
    if (latitude is None) != (longitude is None):
        _fail("latitude and longitude must be supplied together")
    if latitude is not None and not -90.0 <= latitude <= 90.0:
        _fail("latitude must be between -90 and 90")
    if longitude is not None and not -180.0 <= longitude <= 180.0:
        _fail("longitude must be between -180 and 180")


def _reminder_table(state: dict) -> dict:
    table = state.get("REMINDER")
    if not isinstance(table, dict):
        _fail("Reminder data is missing")
    if not isinstance(table.get("seed"), dict) or not isinstance(table.get("new"), list):
        _fail("Reminder data is malformed")
    return table


def _add_reminder(env: Env, args: dict) -> str:
    allowed = {"content", "reminder_timestamp", "latitude", "longitude"}
    _reject_unknown(args, allowed)
    _require(args, ("content", "reminder_timestamp"))
    content = _string(args["content"], "content", nonempty=True)
    timestamp = _number(args["reminder_timestamp"], "reminder_timestamp")
    latitude = _optional_number(args, "latitude")
    longitude = _optional_number(args, "longitude")
    _check_coordinates(latitude, longitude)
    identifier = env._new_id()
    row = {
        "content": content,
        "creation_timestamp": NOW,
        "reminder_timestamp": timestamp,
        "latitude": latitude,
        "longitude": longitude,
    }
    _reminder_table(env._state)["new"].append(row)
    env._new_ids[identifier] = row
    return identifier


def _find_reminder(env: Env, identifier: str) -> dict:
    state = env._state
    table = _reminder_table(state)
    if identifier in table["seed"]:
        return table["seed"][identifier]
    if identifier in env._new_ids:
        return env._new_ids[identifier]
    return _fail(f"No reminder found with id {identifier!r}")


def _modify_reminder(env: Env, args: dict) -> str:
    allowed = {
        "reminder_id",
        "content",
        "reminder_timestamp",
        "latitude",
        "longitude",
    }
    _reject_unknown(args, allowed)
    _require(args, ("reminder_id",))
    identifier = _string(args["reminder_id"], "reminder_id", nonempty=True)
    if not (set(args) - {"reminder_id"}):
        _fail("At least one field to modify must be provided")
    row = _find_reminder(env, identifier)
    updated = dict(row)
    if "content" in args:
        updated["content"] = _string(args["content"], "content", nonempty=True)
    if "reminder_timestamp" in args:
        updated["reminder_timestamp"] = _number(
            args["reminder_timestamp"], "reminder_timestamp"
        )
    if "latitude" in args:
        updated["latitude"] = _optional_number(args, "latitude")
    if "longitude" in args:
        updated["longitude"] = _optional_number(args, "longitude")
    _check_coordinates(updated.get("latitude"), updated.get("longitude"))
    updated["creation_timestamp"] = NOW
    row.clear()
    row.update(updated)
    return identifier


def _fuzzy_match(needle: str, haystack: str) -> bool:
    """Case-insensitive token search with conservative typo tolerance."""

    import difflib

    needle = needle.casefold().strip()
    haystack = haystack.casefold()
    if not needle:
        return True
    if needle in haystack:
        return True
    needle_words = needle.split()
    haystack_words = haystack.split()
    if len(needle_words) > 1:
        return all(_fuzzy_match(word, haystack) for word in needle_words)
    word = needle_words[0]
    for candidate in haystack_words:
        if len(word) >= 4 and len(candidate) >= 4:
            if difflib.SequenceMatcher(None, word, candidate).ratio() >= 0.8:
                return True
    return False


def _public_row(identifier: str, row: dict) -> dict:
    return {
        "reminder_id": identifier,
        "content": row.get("content"),
        "creation_timestamp": row.get("creation_timestamp"),
        "reminder_timestamp": row.get("reminder_timestamp"),
        "latitude": row.get("latitude"),
        "longitude": row.get("longitude"),
    }


def _search_reminder(env: Env, args: dict) -> list[dict]:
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
    _reject_unknown(args, allowed)
    if not args:
        _fail("At least one search criterion must be provided")
    if "reminder_id" in args:
        _string(args["reminder_id"], "reminder_id", nonempty=True)
    if "content" in args:
        _string(args["content"], "content")
    for name in allowed - {"reminder_id", "content", "latitude", "longitude"}:
        if name in args:
            _number(args[name], name)
    if "latitude" in args:
        _number(args["latitude"], "latitude")
    if "longitude" in args:
        _number(args["longitude"], "longitude")

    table = _reminder_table(env._state)
    matches = []
    rows = list(table["seed"].items()) + list(env._new_ids.items())
    for identifier, row in rows:
        if "reminder_id" in args and identifier != args["reminder_id"]:
            continue
        if "content" in args and not _fuzzy_match(args["content"], row.get("content", "")):
            continue
        failed = False
        for prefix, field in (
            ("creation_timestamp", "creation_timestamp"),
            ("reminder_timestamp", "reminder_timestamp"),
        ):
            value = row.get(field)
            lower = args.get(prefix + "_lowerbound")
            upper = args.get(prefix + "_upperbound")
            if lower is not None and value < float(lower):
                failed = True
            if upper is not None and value > float(upper):
                failed = True
        if failed:
            continue
        if "latitude" in args and row.get("latitude") != args["latitude"]:
            continue
        if "longitude" in args and row.get("longitude") != args["longitude"]:
            continue
        matches.append(_public_row(identifier, row))
    matches.sort(key=lambda row: (row["reminder_timestamp"], row["reminder_id"]))
    return matches


def _remove_reminder(env: Env, args: dict) -> str:
    _reject_unknown(args, {"reminder_id"})
    _require(args, ("reminder_id",))
    identifier = _string(args["reminder_id"], "reminder_id", nonempty=True)
    table = _reminder_table(env._state)
    if identifier not in table["seed"]:
        if identifier not in env._new_ids:
            _fail(f"No reminder found with id {identifier!r}")
        row = env._new_ids.pop(identifier)
        for index, candidate in enumerate(table["new"]):
            if candidate is row:
                del table["new"][index]
                break
    else:
        del table["seed"][identifier]
    return identifier


def _get_current_timestamp(env: Env, args: dict) -> float:
    _reject_unknown(args, set())
    return NOW


def _timestamp_to_datetime_info(env: Env, args: dict) -> dict:
    _reject_unknown(args, {"timestamp"})
    _require(args, ("timestamp",))
    timestamp = _number(args["timestamp"], "timestamp")
    try:
        value = datetime.fromtimestamp(timestamp, TIMEZONE)
    except (OverflowError, OSError, ValueError) as exc:
        raise ValueError(f"Invalid timestamp: {exc}") from exc
    return {
        "year": value.year,
        "month": value.month,
        "day": value.day,
        "hour": value.hour,
        "minute": value.minute,
        "second": value.second,
        "isoweekday": value.isoweekday(),
    }


def _datetime_info_to_timestamp(env: Env, args: dict) -> float:
    fields = ("year", "month", "day", "hour", "minute", "second")
    _reject_unknown(args, set(fields))
    _require(args, fields)
    values = {name: _integer(args[name], name) for name in fields}
    try:
        value = datetime(tzinfo=TIMEZONE, **values)
    except ValueError as exc:
        raise ValueError(f"Invalid date/time: {exc}") from exc
    return float(value.timestamp())


def _shift_timestamp(env: Env, args: dict) -> float:
    fields = ("weeks", "days", "hours", "minutes", "seconds")
    _reject_unknown(args, {"timestamp", *fields})
    _require(args, ("timestamp",))
    timestamp = _number(args["timestamp"], "timestamp")
    deltas = {name: _integer(args.get(name, 0), name) for name in fields}
    shifted = datetime.fromtimestamp(timestamp, TIMEZONE) + timedelta(**deltas)
    return float(shifted.timestamp())


def _get_current_location(env: Env, args: dict) -> dict:
    _reject_unknown(args, set())
    settings = env._state.get("SETTING")
    if not isinstance(settings, list) or not settings or not isinstance(settings[0], dict):
        _fail("Location settings are missing")
    setting = settings[0]
    if not setting.get("location_service", False):
        raise PermissionError("Location service is turned off")
    if "latitude" not in setting or "longitude" not in setting:
        _fail("Current location is missing")
    return {
        "latitude": _number(setting["latitude"], "latitude"),
        "longitude": _number(setting["longitude"], "longitude"),
    }


_HANDLERS = {
    "add_reminder": _add_reminder,
    "modify_reminder": _modify_reminder,
    "search_reminder": _search_reminder,
    "remove_reminder": _remove_reminder,
    "get_current_timestamp": _get_current_timestamp,
    "timestamp_to_datetime_info": _timestamp_to_datetime_info,
    "datetime_info_to_timestamp": _datetime_info_to_timestamp,
    "shift_timestamp": _shift_timestamp,
    "get_current_location": _get_current_location,
}
