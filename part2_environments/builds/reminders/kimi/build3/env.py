"""Deterministic reminder-app environment for the EDRIFT tasks."""

from __future__ import annotations

import copy
import difflib
import json
import math
import os
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import NAMESPACE_URL, uuid5
from zoneinfo import ZoneInfo


_DEFAULT_PRE_STATES = (
    "<data>/pre_states"
)
_TIMEZONE = ZoneInfo("America/Los_Angeles")
_NOT_GIVEN = object()


class Env:
    def __init__(self) -> None:
        self._state: dict[str, Any] | None = None
        self._task_id: str | None = None
        self._now: float | None = None
        self._id_counter = 0

    def reset(self, task_id: str) -> None:
        pre_states = Path(os.environ.get("EDRIFT_PRE_STATES", _DEFAULT_PRE_STATES))
        index_path = pre_states.parent / "pre_state_index.json"
        with index_path.open("r", encoding="utf-8") as handle:
            index = json.load(handle)
        if task_id not in index:
            raise ValueError(f"Unknown task_id: {task_id!r}")

        relative_path = Path(index[task_id])
        state_path = index_path.parent / relative_path
        if state_path.parent.resolve() != pre_states.resolve():
            raise ValueError("Pre-state index points outside the pre-state directory")
        with state_path.open("r", encoding="utf-8") as handle:
            loaded = json.load(handle)
        if not isinstance(loaded, dict):
            raise ValueError("Pre-state must be a JSON object")

        self._state = loaded
        self._task_id = task_id
        self._now = self._infer_now(loaded)
        self._id_counter = 0

    def call(self, tool: str, args: dict) -> dict:
        safe_args = args if isinstance(args, dict) else {}
        try:
            safe_args = copy.deepcopy(safe_args)
            if self._state is None:
                raise RuntimeError("Environment has not been reset")
            if not isinstance(tool, str) or tool not in _HANDLERS:
                raise ValueError(f"Unknown tool {tool!r}: not part of this unit's surface")
            if not isinstance(args, dict):
                raise TypeError("args must be a dict")
            checked = _validate_arguments(tool, args)
            result = _HANDLERS[tool](self, checked)
            return {
                "tool": tool,
                "args": copy.deepcopy(args),
                "ok": True,
                "result": result,
                "error": None,
            }
        except Exception as exc:
            return {
                "tool": tool,
                "args": safe_args,
                "ok": False,
                "result": None,
                "error": f"{type(exc).__name__}: {exc}",
            }

    def state(self) -> dict:
        return copy.deepcopy(self._state) if self._state is not None else {}

    @staticmethod
    def _infer_now(state: dict[str, Any]) -> float:
        for key in ("current_timestamp", "CURRENT_TIMESTAMP"):
            value = state.get(key)
            if _is_number(value):
                return float(value)

        timestamps: list[float] = []
        for message in state.get("MESSAGING", []):
            value = message.get("creation_timestamp")
            if _is_number(value):
                timestamps.append(float(value))
        reminder = state.get("REMINDER", {})
        for _, row, _ in _iter_storage(reminder):
            value = row.get("creation_timestamp")
            if _is_number(value):
                timestamps.append(float(value))
        if not timestamps:
            raise ValueError("Cannot determine current timestamp from pre-state")
        return float(math.ceil(max(timestamps) / 60.0) * 60.0)

    def _add_reminder(self, args: dict[str, Any]) -> str:
        reminder = self._reminder_table()
        existing_ids = {reminder_id for reminder_id, _, _ in _iter_storage(reminder)}
        while True:
            self._id_counter += 1
            reminder_id = str(
                uuid5(NAMESPACE_URL, f"edrift:{self._task_id}:{self._id_counter}")
            )
            if reminder_id not in existing_ids:
                break
        row = {
            "reminder_id": reminder_id,
            "content": args["content"],
            "creation_timestamp": self._now,
            "reminder_timestamp": float(args["reminder_timestamp"]),
            "latitude": _optional_float(args.get("latitude")),
            "longitude": _optional_float(args.get("longitude")),
        }
        reminder.setdefault("new", []).append(row)
        return reminder_id

    def _modify_reminder(self, args: dict[str, Any]) -> str:
        matches = self._find_id(args["reminder_id"])
        if not matches:
            raise LookupError(f"No reminder found with id {args['reminder_id']!r}")
        if len(matches) != 1:
            raise ValueError(f"Multiple reminders found with id {args['reminder_id']!r}")
        row = matches[0]
        for field in ("content", "reminder_timestamp", "latitude", "longitude"):
            if field not in args:
                continue
            value = args[field]
            if field == "reminder_timestamp":
                value = float(value)
            elif field in ("latitude", "longitude"):
                value = _optional_float(value)
            row[field] = value
        row["creation_timestamp"] = self._now
        return args["reminder_id"]

    def _search_reminder(self, args: dict[str, Any]) -> list[dict[str, Any]]:
        if not args:
            raise ValueError("At least one search argument must be provided")
        matches: list[dict[str, Any]] = []
        for reminder_id, row, _ in _iter_storage(self._reminder_table()):
            candidate = dict(row)
            candidate["reminder_id"] = reminder_id
            if not self._matches(candidate, args):
                continue
            matches.append({key: candidate.get(key) for key in _REMINDER_COLUMNS})
        matches.sort(
            key=lambda row: (
                row["reminder_timestamp"],
                row["creation_timestamp"],
                row["reminder_id"],
            )
        )
        return copy.deepcopy(matches)

    @staticmethod
    def _matches(candidate: dict[str, Any], args: dict[str, Any]) -> bool:
        for field in ("reminder_id", "latitude", "longitude"):
            if field in args and candidate.get(field) != args[field]:
                return False
        if "content" in args and not _fuzzy_match(args["content"], candidate["content"]):
            return False
        for field in ("creation_timestamp", "reminder_timestamp"):
            value = candidate[field]
            lower = args.get(field + "_lowerbound", _NOT_GIVEN)
            upper = args.get(field + "_upperbound", _NOT_GIVEN)
            if lower is not _NOT_GIVEN and value < lower:
                return False
            if upper is not _NOT_GIVEN and value > upper:
                return False
        return True

    def _remove_reminder(self, args: dict[str, Any]) -> str:
        reminder_id = args["reminder_id"]
        matches = self._find_references(reminder_id)
        if not matches:
            raise LookupError(f"No reminder found with id {reminder_id!r}")
        if len(matches) != 1:
            raise ValueError(f"Multiple reminders found with id {reminder_id!r}")
        container, key = matches[0]
        del container[key]
        return reminder_id

    def _get_current_timestamp(self, args: dict[str, Any]) -> float:
        return float(self._now)

    def _timestamp_to_datetime_info(self, args: dict[str, Any]) -> dict[str, int]:
        value = datetime.fromtimestamp(args["timestamp"], _TIMEZONE)
        return {
            "year": value.year,
            "month": value.month,
            "day": value.day,
            "hour": value.hour,
            "minute": value.minute,
            "second": value.second,
            "isoweekday": value.isoweekday(),
        }

    def _datetime_info_to_timestamp(self, args: dict[str, Any]) -> float:
        value = datetime(
            year=args["year"],
            month=args["month"],
            day=args["day"],
            hour=args["hour"],
            minute=args["minute"],
            second=args["second"],
            tzinfo=_TIMEZONE,
        )
        return float(value.timestamp())

    def _shift_timestamp(self, args: dict[str, Any]) -> float:
        delta = timedelta(
            weeks=args.get("weeks", 0),
            days=args.get("days", 0),
            hours=args.get("hours", 0),
            minutes=args.get("minutes", 0),
            seconds=args.get("seconds", 0),
        )
        result = float(args["timestamp"] + delta.total_seconds())
        if not math.isfinite(result):
            raise ValueError("Shifted timestamp is not finite")
        return result

    def _get_current_location(self, args: dict[str, Any]) -> dict[str, float]:
        settings = self._state.get("SETTING") if self._state is not None else None
        if not isinstance(settings, list) or not settings:
            raise LookupError("No device settings are available")
        setting = settings[0]
        if not setting.get("location_service", False):
            raise PermissionError("Location service is turned off")
        latitude = setting.get("latitude")
        longitude = setting.get("longitude")
        if not _is_number(latitude) or not _is_number(longitude):
            raise LookupError("Current location is unavailable")
        return {"latitude": float(latitude), "longitude": float(longitude)}

    def _reminder_table(self) -> dict[str, Any]:
        reminder = self._state.get("REMINDER") if self._state is not None else None
        if not isinstance(reminder, dict):
            raise LookupError("Reminder data is unavailable")
        return reminder

    def _find_id(self, reminder_id: str) -> list[dict[str, Any]]:
        return [
            row
            for candidate, row, _ in _iter_storage(self._reminder_table())
            if candidate == reminder_id
        ]

    def _find_references(self, reminder_id: str) -> list[tuple[Any, Any]]:
        return [
            (container, key)
            for candidate, _, (container, key) in _iter_storage(self._reminder_table())
            if candidate == reminder_id
        ]


_REMINDER_COLUMNS = (
    "reminder_id",
    "content",
    "creation_timestamp",
    "reminder_timestamp",
    "latitude",
    "longitude",
)


def _iter_storage(reminder: dict[str, Any]):
    seed = reminder.get("seed", {})
    if isinstance(seed, dict):
        for reminder_id, row in seed.items():
            if isinstance(row, dict):
                yield reminder_id, row, (seed, reminder_id)
    new = reminder.get("new", [])
    if isinstance(new, list):
        for index, row in enumerate(new):
            if isinstance(row, dict) and isinstance(row.get("reminder_id"), str):
                yield row["reminder_id"], row, (new, index)


def _is_number(value: Any) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


def _optional_float(value: Any) -> float | None:
    return None if value is None else float(value)


def _normalise_text(value: str) -> str:
    return " ".join("".join(character.lower() if character.isalnum() else " " for character in value).split())


def _fuzzy_match(query: str, candidate: str) -> bool:
    normal_query = _normalise_text(query)
    normal_candidate = _normalise_text(candidate)
    if not normal_query:
        return True
    if normal_query in normal_candidate or normal_candidate in normal_query:
        return True
    if difflib.SequenceMatcher(None, normal_query, normal_candidate).ratio() >= 0.72:
        return True
    candidate_words = normal_candidate.split()
    return all(
        any(
            difflib.SequenceMatcher(None, query_word, candidate_word).ratio() >= 0.75
            for candidate_word in candidate_words
        )
        for query_word in normal_query.split()
    )


def _validate_arguments(tool: str, args: dict[str, Any]) -> dict[str, Any]:
    schema = _SCHEMAS[tool]
    required = schema["required"]
    types = schema["types"]
    missing = [field for field in required if field not in args]
    if missing:
        raise TypeError(f"Missing required argument(s): {', '.join(missing)}")
    unknown = [field for field in args if field not in types]
    if unknown:
        raise TypeError(f"Unexpected argument(s): {', '.join(unknown)}")
    for field, value in args.items():
        expected = types[field]
        if expected == "str":
            valid = isinstance(value, str)
        elif expected == "number":
            valid = _is_number(value)
        elif expected == "optional_number":
            valid = value is None or _is_number(value)
        elif expected == "int":
            valid = isinstance(value, int) and not isinstance(value, bool)
        else:
            raise RuntimeError(f"Invalid internal schema for {field}")
        if not valid:
            raise TypeError(f"Argument {field!r} has the wrong type or is not finite")
    if tool == "modify_reminder" and not any(field in args for field in types if field != "reminder_id"):
        raise ValueError("At least one field to modify must be provided")
    return dict(args)


_SCHEMAS = {
    "add_reminder": {
        "required": ("content", "reminder_timestamp"),
        "types": {
            "content": "str",
            "reminder_timestamp": "number",
            "latitude": "optional_number",
            "longitude": "optional_number",
        },
    },
    "modify_reminder": {
        "required": ("reminder_id",),
        "types": {
            "reminder_id": "str",
            "content": "str",
            "reminder_timestamp": "number",
            "latitude": "optional_number",
            "longitude": "optional_number",
        },
    },
    "search_reminder": {
        "required": (),
        "types": {
            "reminder_id": "str",
            "content": "str",
            "creation_timestamp_lowerbound": "number",
            "creation_timestamp_upperbound": "number",
            "reminder_timestamp_lowerbound": "number",
            "reminder_timestamp_upperbound": "number",
            "latitude": "number",
            "longitude": "number",
        },
    },
    "remove_reminder": {
        "required": ("reminder_id",),
        "types": {"reminder_id": "str"},
    },
    "get_current_timestamp": {"required": (), "types": {}},
    "timestamp_to_datetime_info": {
        "required": ("timestamp",),
        "types": {"timestamp": "number"},
    },
    "datetime_info_to_timestamp": {
        "required": ("year", "month", "day", "hour", "minute", "second"),
        "types": {
            "year": "int",
            "month": "int",
            "day": "int",
            "hour": "int",
            "minute": "int",
            "second": "int",
        },
    },
    "shift_timestamp": {
        "required": ("timestamp",),
        "types": {
            "timestamp": "number",
            "weeks": "int",
            "days": "int",
            "hours": "int",
            "minutes": "int",
            "seconds": "int",
        },
    },
    "get_current_location": {"required": (), "types": {}},
}

_HANDLERS = {
    "add_reminder": Env._add_reminder,
    "modify_reminder": Env._modify_reminder,
    "search_reminder": Env._search_reminder,
    "remove_reminder": Env._remove_reminder,
    "get_current_timestamp": Env._get_current_timestamp,
    "timestamp_to_datetime_info": Env._timestamp_to_datetime_info,
    "datetime_info_to_timestamp": Env._datetime_info_to_timestamp,
    "shift_timestamp": Env._shift_timestamp,
    "get_current_location": Env._get_current_location,
}
