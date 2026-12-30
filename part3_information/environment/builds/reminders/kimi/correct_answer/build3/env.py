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


_DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)
_NOW = 1778862600.0
_TIMEZONE = ZoneInfo("America/Los_Angeles")
_SCHEMAS = {
    "add_reminder": {
        "required": {"content", "reminder_timestamp"},
        "optional": {"latitude", "longitude"},
    },
    "modify_reminder": {
        "required": {"reminder_id"},
        "optional": {"content", "reminder_timestamp", "latitude", "longitude"},
    },
    "search_reminder": {
        "required": set(),
        "optional": {
            "reminder_id",
            "content",
            "creation_timestamp_lowerbound",
            "creation_timestamp_upperbound",
            "reminder_timestamp_lowerbound",
            "reminder_timestamp_upperbound",
            "latitude",
            "longitude",
        },
    },
    "remove_reminder": {"required": {"reminder_id"}, "optional": set()},
    "get_current_timestamp": {"required": set(), "optional": set()},
    "timestamp_to_datetime_info": {"required": {"timestamp"}, "optional": set()},
    "datetime_info_to_timestamp": {
        "required": {"year", "month", "day", "hour", "minute", "second"},
        "optional": set(),
    },
    "shift_timestamp": {
        "required": {"timestamp"},
        "optional": {"weeks", "days", "hours", "minutes", "seconds"},
    },
    "get_current_location": {"required": set(), "optional": set()},
}


def _number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _integer(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _normalise_text(value: str) -> str:
    return " ".join(value.casefold().replace("_", " ").replace("-", " ").split())


def _fuzzy_match(query: str, content: str) -> bool:
    query = _normalise_text(query)
    content = _normalise_text(content)
    if not query:
        return False
    if query in content:
        return True
    query_tokens = set(query.split())
    content_tokens = content.split()
    if query_tokens and query_tokens.issubset(content_tokens):
        return True
    score = difflib.SequenceMatcher(None, query, content).ratio()
    token_score = max(
        (
            difflib.SequenceMatcher(None, query, token).ratio()
            for token in content_tokens
        ),
        default=0.0,
    )
    return max(score, token_score) >= 0.55


class Env:
    def __init__(self) -> None:
        self._state: dict[str, Any] | None = None
        self._task_id: str | None = None
        self._id_counter = 0

    def reset(self, task_id: str) -> None:
        """Load a fresh pre-state; an unknown or unreadable task raises ValueError."""
        self._state = None
        self._task_id = None
        self._id_counter = 0
        try:
            root = Path(os.environ.get("EDRIFT_PRE_STATES", _DEFAULT_PRE_STATES))
            with (root.parent / "pre_state_index.json").open(encoding="utf-8") as handle:
                index = json.load(handle)
            relative_path = index[task_id]
            path = Path(relative_path)
            if not path.is_absolute():
                parent_relative = root.parent / path
                path = parent_relative if parent_relative.is_file() else root / path.name
            with path.open(encoding="utf-8") as handle:
                state = json.load(handle)
            if not isinstance(state, dict) or not isinstance(state.get("REMINDER"), dict):
                raise ValueError("Pre-state has no reminder database")
            if not isinstance(state["REMINDER"].get("seed"), dict):
                raise ValueError("Pre-state has no reminder seed")
            if not isinstance(state["REMINDER"].get("new"), list):
                raise ValueError("Pre-state has no new-reminder list")
        except (OSError, ValueError, TypeError, KeyError, json.JSONDecodeError) as exc:
            raise ValueError(f"Cannot reset task {task_id!r}: {exc}") from exc
        self._state = state
        self._task_id = task_id

    def state(self) -> dict:
        return copy.deepcopy(self._state) if self._state is not None else {}

    def call(self, tool: str, args: dict) -> dict:
        response = {"tool": tool, "args": None, "ok": False, "result": None, "error": None}
        try:
            response["tool"] = tool if isinstance(tool, str) else str(tool)
            response["args"] = copy.deepcopy(args)
            if not isinstance(tool, str) or tool not in _SCHEMAS:
                raise ValueError(f"Unknown tool {tool!r}: not part of this unit's surface")
            if self._state is None:
                raise ValueError("Environment has not been reset")
            if not isinstance(args, dict):
                raise TypeError("Tool arguments must be a dictionary")
            self._validate_arguments(tool, args)
            handler = getattr(self, f"_tool_{tool}")
            result = handler(args)
            response["ok"] = True
            response["result"] = result
        except Exception as exc:
            if not isinstance(response["tool"], str):
                response["tool"] = repr(tool)
            try:
                json.dumps(response["args"])
            except (TypeError, ValueError):
                response["args"] = repr(args)
            response["error"] = str(exc) or exc.__class__.__name__
        return response

    def _validate_arguments(self, tool: str, args: dict) -> None:
        schema = _SCHEMAS[tool]
        allowed = schema["required"] | schema["optional"]
        unknown = set(args) - allowed
        missing = schema["required"] - set(args)
        if unknown:
            raise TypeError(f"Unexpected argument(s): {', '.join(sorted(map(str, unknown)))}")
        if missing:
            raise TypeError(f"Missing required argument(s): {', '.join(sorted(missing))}")
        for key, value in args.items():
            if key in {"content", "reminder_id"} and not isinstance(value, str):
                raise TypeError(f"{key} must be a string")
            if key in {
                "reminder_timestamp",
                "creation_timestamp_lowerbound",
                "creation_timestamp_upperbound",
                "reminder_timestamp_lowerbound",
                "reminder_timestamp_upperbound",
                "latitude",
                "longitude",
                "timestamp",
            }:
                optional_location = key in {"latitude", "longitude"} and tool in {"add_reminder", "modify_reminder"}
                if optional_location and value is None:
                    continue
                if not _number(value):
                    raise TypeError(f"{key} must be a finite number")
            if key in {"year", "month", "day", "hour", "minute", "second", "weeks", "days", "hours", "minutes", "seconds"} and not _integer(value):
                raise TypeError(f"{key} must be an integer")

    def _records(self) -> list[dict[str, Any]]:
        reminder = self._state["REMINDER"]
        seeded = []
        for reminder_id, record in reminder["seed"].items():
            hydrated = dict(record)
            hydrated["reminder_id"] = reminder_id
            seeded.append(hydrated)
        return seeded + list(reminder["new"])

    def _new_id(self) -> str:
        existing = {record.get("reminder_id") for record in self._records()}
        while True:
            self._id_counter += 1
            reminder_id = str(uuid5(NAMESPACE_URL, f"edrift:{self._task_id}:{self._id_counter}"))
            if reminder_id not in existing:
                return reminder_id

    def _tool_add_reminder(self, args: dict) -> str:
        reminder_id = self._new_id()
        record = {
            "reminder_id": reminder_id,
            "content": args["content"],
            "creation_timestamp": _NOW,
            "reminder_timestamp": float(args["reminder_timestamp"]),
            "latitude": None if args.get("latitude") is None else float(args["latitude"]),
            "longitude": None if args.get("longitude") is None else float(args["longitude"]),
        }
        self._state["REMINDER"]["new"].append(record)
        return reminder_id

    def _tool_modify_reminder(self, args: dict) -> str:
        reminder_id = args["reminder_id"]
        matches = [record for record in self._records() if record.get("reminder_id") == reminder_id]
        if not matches:
            raise LookupError(f"NoDataError: reminder {reminder_id!r} was not found")
        if len(matches) > 1:
            raise ValueError(f"DuplicateError: multiple reminders have id {reminder_id!r}")
        changes = {key: value for key, value in args.items() if key != "reminder_id"}
        if not changes:
            raise ValueError("At least one field besides reminder_id must be provided")
        record = matches[0]
        target = self._state["REMINDER"]["seed"].get(reminder_id, record)
        for key, value in changes.items():
            if key == "content":
                target[key] = value
            elif key in {"latitude", "longitude"}:
                target[key] = None if value is None else float(value)
            else:
                target[key] = float(value)
        target["creation_timestamp"] = _NOW
        return reminder_id

    def _tool_search_reminder(self, args: dict) -> list[dict[str, Any]]:
        if not args:
            raise ValueError("At least one search criterion must be provided")
        matches = []
        for record in self._records():
            matched = True
            for key, value in args.items():
                if key == "content":
                    matched = _fuzzy_match(value, record["content"])
                elif key.endswith("_lowerbound"):
                    field = key[: -len("_lowerbound")]
                    matched = record[field] >= value
                elif key.endswith("_upperbound"):
                    field = key[: -len("_upperbound")]
                    matched = record[field] <= value
                else:
                    matched = record[key] == value
                if not matched:
                    break
            if matched:
                matches.append(copy.deepcopy(record))
        matches.sort(
            key=lambda record: (
                record["reminder_timestamp"],
                record["creation_timestamp"],
                record["reminder_id"],
            )
        )
        return matches

    def _tool_remove_reminder(self, args: dict) -> str:
        reminder_id = args["reminder_id"]
        reminder = self._state["REMINDER"]
        for container_name in ("new",):
            container = reminder[container_name]
            for index, record in enumerate(container):
                if record.get("reminder_id") == reminder_id:
                    del container[index]
                    return reminder_id
        if reminder_id in reminder["seed"]:
            del reminder["seed"][reminder_id]
            return reminder_id
        raise LookupError(f"NoDataError: reminder {reminder_id!r} was not found")

    def _tool_get_current_timestamp(self, args: dict) -> float:
        return _NOW

    def _tool_timestamp_to_datetime_info(self, args: dict) -> dict[str, int]:
        value = datetime.fromtimestamp(float(args["timestamp"]), _TIMEZONE)
        return {
            "year": value.year,
            "month": value.month,
            "day": value.day,
            "hour": value.hour,
            "minute": value.minute,
            "second": value.second,
            "isoweekday": value.isoweekday(),
        }

    def _tool_datetime_info_to_timestamp(self, args: dict) -> float:
        value = datetime(
            year=args["year"],
            month=args["month"],
            day=args["day"],
            hour=args["hour"],
            minute=args["minute"],
            second=args["second"],
            tzinfo=_TIMEZONE,
        )
        return value.timestamp()

    def _tool_shift_timestamp(self, args: dict) -> float:
        seconds = (
            args.get("weeks", 0) * 604800
            + args.get("days", 0) * 86400
            + args.get("hours", 0) * 3600
            + args.get("minutes", 0) * 60
            + args.get("seconds", 0)
        )
        result = float(args["timestamp"]) + seconds
        if not math.isfinite(result):
            raise ValueError("Shifted timestamp is not finite")
        return result

    def _tool_get_current_location(self, args: dict) -> dict[str, float]:
        settings = self._state.get("SETTING")
        if not isinstance(settings, list) or not settings or not isinstance(settings[0], dict):
            raise LookupError("NoDataError: device settings are unavailable")
        setting = settings[0]
        if not setting.get("location_service", False):
            raise PermissionError("PermissionError: location_service is turned off")
        if not _number(setting.get("latitude")) or not _number(setting.get("longitude")):
            raise LookupError("NoDataError: current location is unavailable")
        return {
            "latitude": float(setting["latitude"]),
            "longitude": float(setting["longitude"]),
        }
