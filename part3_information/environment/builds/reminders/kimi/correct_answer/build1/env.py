"""Deterministic reminder, date/time, and location tool simulator."""

from __future__ import annotations

import copy
import difflib
import json
import math
import os
from datetime import datetime
from pathlib import Path
from typing import Any
from uuid import NAMESPACE_URL, uuid5
from zoneinfo import ZoneInfo


DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)
CURRENT_TIMESTAMP = 1778862600.0
TIMEZONE = ZoneInfo("America/Los_Angeles")
FIELDS = (
    "reminder_id",
    "content",
    "creation_timestamp",
    "reminder_timestamp",
    "latitude",
    "longitude",
)


class Env:
    def __init__(self) -> None:
        self._state: dict[str, Any] | None = None
        self._task_id: str | None = None
        self._serial = 0

    def reset(self, task_id: str) -> None:
        """Load a fresh copy of the pre-state associated with task_id."""
        pre_states = Path(os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES))
        index_path = pre_states.parent / "pre_state_index.json"
        with index_path.open("r", encoding="utf-8") as handle:
            index = json.load(handle)
        if not isinstance(index, dict) or task_id not in index:
            raise ValueError(f"Unknown task_id {task_id!r}")
        state_path = pre_states.parent / index[task_id]
        with state_path.open("r", encoding="utf-8") as handle:
            loaded = json.load(handle)
        if not isinstance(loaded, dict):
            raise ValueError(f"Pre-state for {task_id!r} is not a JSON object")
        self._state = loaded
        self._task_id = task_id
        self._serial = 0

    def call(self, tool: str, args: dict) -> dict:
        """Execute one tool and always return a trace-shaped result."""
        safe_args = args if isinstance(args, dict) else {}
        try:
            safe_args = copy.deepcopy(safe_args)
        except Exception:
            safe_args = {}
        try:
            if self._state is None:
                raise RuntimeError("Environment has not been reset")
            if not isinstance(tool, str) or tool not in _HANDLERS:
                raise ValueError(
                    f"Unknown tool {tool!r}: not part of this unit's surface"
                )
            if not isinstance(args, dict):
                raise TypeError("Tool arguments must be a JSON object")
            result = _HANDLERS[tool](self, args)
            json.dumps(result, allow_nan=False)
            return {
                "tool": tool,
                "args": safe_args,
                "ok": True,
                "result": result,
                "error": None,
            }
        except Exception as exc:
            message = str(exc) or exc.__class__.__name__
            return {
                "tool": tool,
                "args": safe_args,
                "ok": False,
                "result": None,
                "error": message,
            }

    def state(self) -> dict:
        """Return an isolated, JSON-serialisable snapshot of the full state."""
        return copy.deepcopy(self._state) if self._state is not None else {}

    def _validate(self, tool: str, args: dict) -> None:
        schema = _SCHEMAS[tool]
        required = _REQUIRED[tool]
        unexpected = sorted(set(args) - set(schema))
        if unexpected:
            raise TypeError(f"Unexpected argument(s): {', '.join(map(repr, unexpected))}")
        missing = sorted(name for name in required if name not in args)
        if missing:
            raise TypeError(f"Missing required argument(s): {', '.join(missing)}")
        for name, value in args.items():
            kind = schema[name]
            if kind == "str" and not isinstance(value, str):
                raise TypeError(f"{name} must be a string")
            if kind == "int" and (not isinstance(value, int) or isinstance(value, bool)):
                raise TypeError(f"{name} must be an integer")
            if kind == "float":
                if not isinstance(value, (int, float)) or isinstance(value, bool):
                    raise TypeError(f"{name} must be a number")
                if not math.isfinite(value):
                    raise ValueError(f"{name} must be finite")
            if kind == "optional_float" and value is not None:
                if not isinstance(value, (int, float)) or isinstance(value, bool):
                    raise TypeError(f"{name} must be a number or null")
                if not math.isfinite(value):
                    raise ValueError(f"{name} must be finite")

    def _records(self) -> list[tuple[str, str | int, str, dict[str, Any]]]:
        reminder = self._state["REMINDER"]
        records: list[tuple[str, str | int, str, dict[str, Any]]] = []
        seed = reminder.get("seed", {})
        if not isinstance(seed, dict):
            raise ValueError("Malformed REMINDER.seed")
        for reminder_id, value in seed.items():
            if not isinstance(value, dict):
                raise ValueError("Malformed seeded reminder")
            records.append(("seed", reminder_id, reminder_id, value))
        new = reminder.get("new", [])
        if not isinstance(new, list):
            raise ValueError("Malformed REMINDER.new")
        for index, value in enumerate(new):
            if not isinstance(value, dict):
                raise ValueError("Malformed new reminder")
            if "reminder_id" in value:
                reminder_id = value["reminder_id"]
                fields = value
            elif len(value) == 1:
                reminder_id, fields = next(iter(value.items()))
            else:
                raise ValueError("New reminder has no reminder_id")
            if not isinstance(reminder_id, str) or not isinstance(fields, dict):
                raise ValueError("Malformed new reminder")
            records.append(("new", index, reminder_id, fields))
        return records

    @staticmethod
    def _public(reminder_id: str, value: dict[str, Any]) -> dict[str, Any]:
        result = {"reminder_id": reminder_id}
        for field in FIELDS[1:]:
            result[field] = copy.deepcopy(value.get(field))
        return result

    def _add(self, args: dict) -> str:
        self._validate("add_reminder", args)
        assert self._task_id is not None and self._state is not None
        existing = {record[2] for record in self._records()}
        while True:
            self._serial += 1
            reminder_id = str(
                uuid5(NAMESPACE_URL, f"edrift:{self._task_id}:{self._serial}")
            )
            if reminder_id not in existing:
                break
        entry = {
            "reminder_id": reminder_id,
            "content": args["content"],
            "creation_timestamp": CURRENT_TIMESTAMP,
            "reminder_timestamp": float(args["reminder_timestamp"]),
            "latitude": args.get("latitude"),
            "longitude": args.get("longitude"),
        }
        self._state["REMINDER"].setdefault("new", []).append(entry)
        return reminder_id

    def _modify(self, args: dict) -> str:
        self._validate("modify_reminder", args)
        if len(args) == 1:
            raise ValueError("At least one field other than reminder_id must be provided")
        reminder_id = args["reminder_id"]
        matches = [item for item in self._records() if item[2] == reminder_id]
        if not matches:
            raise ValueError(f"No reminder found with id {reminder_id!r}")
        if len(matches) > 1:
            raise ValueError(f"Multiple reminders found with id {reminder_id!r}")
        value = matches[0][3]
        for field in ("content", "reminder_timestamp", "latitude", "longitude"):
            if field in args:
                updated = args[field]
                if field == "reminder_timestamp":
                    updated = float(updated)
                value[field] = updated
        value["creation_timestamp"] = CURRENT_TIMESTAMP
        return reminder_id

    def _search(self, args: dict) -> list[dict[str, Any]]:
        self._validate("search_reminder", args)
        if not args:
            raise ValueError("At least one search criterion must be provided")
        results = []
        for _, _, reminder_id, value in self._records():
            if "reminder_id" in args and reminder_id != args["reminder_id"]:
                continue
            if "content" in args and not _fuzzy_match(
                args["content"], str(value.get("content", ""))
            ):
                continue
            if not _in_ranges(value, args):
                continue
            if "latitude" in args and value.get("latitude") != args["latitude"]:
                continue
            if "longitude" in args and value.get("longitude") != args["longitude"]:
                continue
            results.append(self._public(reminder_id, value))
        return results

    def _remove(self, args: dict) -> str:
        self._validate("remove_reminder", args)
        reminder_id = args["reminder_id"]
        matches = [item for item in self._records() if item[2] == reminder_id]
        if not matches:
            raise ValueError(f"No reminder found with id {reminder_id!r}")
        if len(matches) > 1:
            raise ValueError(f"Multiple reminders found with id {reminder_id!r}")
        section, key, _, _ = matches[0]
        if section == "seed":
            del self._state["REMINDER"]["seed"][key]
        else:
            del self._state["REMINDER"]["new"][key]
        return reminder_id


def _normalise_text(value: str) -> str:
    characters = (
        character.casefold() if character.isalnum() else " " for character in value
    )
    return " ".join("".join(characters).split())


def _fuzzy_match(query: str, content: str) -> bool:
    normal_query = _normalise_text(query)
    normal_content = _normalise_text(content)
    if not normal_query:
        return True
    if normal_query in normal_content:
        return True
    if normal_query.replace(" ", "") in normal_content.replace(" ", ""):
        return True
    content_words = normal_content.split()
    query_words = normal_query.split()
    return bool(content_words) and all(
        max(
            difflib.SequenceMatcher(None, word, candidate).ratio()
            for candidate in content_words
        )
        >= 0.72
        for word in query_words
    )


def _in_ranges(value: dict[str, Any], args: dict[str, Any]) -> bool:
    for prefix, field in (
        ("creation_timestamp", "creation_timestamp"),
        ("reminder_timestamp", "reminder_timestamp"),
    ):
        lower_name = f"{prefix}_lowerbound"
        upper_name = f"{prefix}_upperbound"
        if lower_name not in args and upper_name not in args:
            continue
        timestamp = value.get(field)
        if not isinstance(timestamp, (int, float)) or isinstance(timestamp, bool):
            return False
        lower = args.get(lower_name)
        upper = args.get(upper_name)
        if lower_name in args and timestamp < lower:
            return False
        if upper_name in args and timestamp > upper:
            return False
    return True


def _get_current_timestamp(env: Env, args: dict) -> float:
    env._validate("get_current_timestamp", args)
    return CURRENT_TIMESTAMP


def _timestamp_to_datetime_info(env: Env, args: dict) -> dict[str, int]:
    env._validate("timestamp_to_datetime_info", args)
    converted = datetime.fromtimestamp(args["timestamp"], TIMEZONE)
    return {
        "year": converted.year,
        "month": converted.month,
        "day": converted.day,
        "hour": converted.hour,
        "minute": converted.minute,
        "second": converted.second,
        "isoweekday": converted.isoweekday(),
    }


def _datetime_info_to_timestamp(env: Env, args: dict) -> float:
    env._validate("datetime_info_to_timestamp", args)
    converted = datetime(
        args["year"],
        args["month"],
        args["day"],
        args["hour"],
        args["minute"],
        args["second"],
        tzinfo=TIMEZONE,
    )
    result = converted.timestamp()
    if not math.isfinite(result):
        raise ValueError("Resulting timestamp is not finite")
    return result


def _shift_timestamp(env: Env, args: dict) -> float:
    env._validate("shift_timestamp", args)
    result = args["timestamp"] + (
        args.get("weeks", 0) * 604800
        + args.get("days", 0) * 86400
        + args.get("hours", 0) * 3600
        + args.get("minutes", 0) * 60
        + args.get("seconds", 0)
    )
    if not math.isfinite(result):
        raise ValueError("Shifted timestamp is not finite")
    return float(result)


def _get_current_location(env: Env, args: dict) -> dict[str, float]:
    env._validate("get_current_location", args)
    settings = env._state.get("SETTING") if env._state else None
    if not isinstance(settings, list) or not settings or not isinstance(settings[0], dict):
        raise ValueError("No device settings are available")
    setting = settings[0]
    if setting.get("location_service") is not True:
        raise PermissionError("Location service is turned off")
    latitude = setting.get("latitude")
    longitude = setting.get("longitude")
    if (
        not isinstance(latitude, (int, float))
        or isinstance(latitude, bool)
        or not isinstance(longitude, (int, float))
        or isinstance(longitude, bool)
        or not math.isfinite(latitude)
        or not math.isfinite(longitude)
    ):
        raise ValueError("Current location is unavailable")
    return {"latitude": latitude, "longitude": longitude}


_SCHEMAS = {
    "add_reminder": {
        "content": "str",
        "reminder_timestamp": "float",
        "latitude": "optional_float",
        "longitude": "optional_float",
    },
    "modify_reminder": {
        "reminder_id": "str",
        "content": "str",
        "reminder_timestamp": "float",
        "latitude": "optional_float",
        "longitude": "optional_float",
    },
    "search_reminder": {
        "reminder_id": "str",
        "content": "str",
        "creation_timestamp_lowerbound": "float",
        "creation_timestamp_upperbound": "float",
        "reminder_timestamp_lowerbound": "float",
        "reminder_timestamp_upperbound": "float",
        "latitude": "float",
        "longitude": "float",
    },
    "remove_reminder": {"reminder_id": "str"},
    "get_current_timestamp": {},
    "timestamp_to_datetime_info": {"timestamp": "float"},
    "datetime_info_to_timestamp": {
        "year": "int",
        "month": "int",
        "day": "int",
        "hour": "int",
        "minute": "int",
        "second": "int",
    },
    "shift_timestamp": {
        "timestamp": "float",
        "weeks": "int",
        "days": "int",
        "hours": "int",
        "minutes": "int",
        "seconds": "int",
    },
    "get_current_location": {},
}
_REQUIRED = {
    "add_reminder": ("content", "reminder_timestamp"),
    "modify_reminder": ("reminder_id",),
    "search_reminder": (),
    "remove_reminder": ("reminder_id",),
    "get_current_timestamp": (),
    "timestamp_to_datetime_info": ("timestamp",),
    "datetime_info_to_timestamp": ("year", "month", "day", "hour", "minute", "second"),
    "shift_timestamp": ("timestamp",),
    "get_current_location": (),
}
_HANDLERS = {
    "add_reminder": Env._add,
    "modify_reminder": Env._modify,
    "search_reminder": Env._search,
    "remove_reminder": Env._remove,
    "get_current_timestamp": _get_current_timestamp,
    "timestamp_to_datetime_info": _timestamp_to_datetime_info,
    "datetime_info_to_timestamp": _datetime_info_to_timestamp,
    "shift_timestamp": _shift_timestamp,
    "get_current_location": _get_current_location,
}
