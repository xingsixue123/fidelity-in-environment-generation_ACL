"""Deterministic reminder-phone simulator for the EDRIFT tasks."""

from __future__ import annotations

import copy
import difflib
import json
import math
import os
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
import uuid
from zoneinfo import ZoneInfo


_DEFAULT_PRE_STATES = (
    "<data>/pre_states"
)
_TASK_FILE = "state_000.json"
_TASK_IDS = (
    "t01_add_passport_date",
    "t02_add_tomorrow_5pm_milk",
    "t03_add_weekday_recycling",
    "t04_add_in_two_hours_laundry",
    "t05_add_tomorrow_evening_grandma",
    "t06_add_here_bike",
    "t07_add_same_place_swimsuit",
    "t08_add_two_tuesday",
    "t09_modify_upcoming_tomorrow",
    "t10_modify_saturday_mom_to_sunday",
    "t11_modify_snooze_expense",
    "t12_modify_dentist_content",
    "t13_modify_drycleaning_here",
    "t14_remove_upcoming",
    "t15_remove_warriors",
    "t16_remove_gone_off",
    "t17_answer_upcoming",
    "t18_answer_created_yesterday",
    "t19_answer_due_yesterday",
    "t20_answer_dentist_when",
    "t21_answer_count_tickets",
    "t22_noop_plants_exist",
    "t23_noop_no_cat_reminder",
)
_TZ = ZoneInfo("America/Los_Angeles")
_MISSING = object()


class _ToolError(Exception):
    pass


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _current_timestamp(state: dict[str, Any]) -> float:
    """The device clock is one hour after the newest seeded creation time."""
    reminders = state["REMINDER"]["seed"]
    return float(max(row["creation_timestamp"] for row in reminders.values()) + 3600)


class Env:
    def __init__(self) -> None:
        self._state: dict[str, Any] = {}
        self._task_id: str | None = None
        self._now = 0.0
        self._id_counter = 0

    def reset(self, task_id: str) -> None:
        if task_id not in _TASK_IDS:
            raise ValueError(f"Unknown task_id: {task_id!r}")
        directory = Path(os.environ.get("EDRIFT_PRE_STATES", _DEFAULT_PRE_STATES))
        with (directory / _TASK_FILE).open("r", encoding="utf-8") as handle:
            loaded = json.load(handle)
        self._state = loaded
        self._task_id = task_id
        self._now = _current_timestamp(loaded)
        self._id_counter = 0

    def call(self, tool: str, args: dict) -> dict:
        record_tool = tool if isinstance(tool, str) else repr(tool)
        try:
            record_args = copy.deepcopy(args)
        except Exception:
            record_args = repr(args)
        try:
            if not isinstance(tool, str) or tool not in _TOOL_SPECS:
                raise _ToolError(f"Unknown tool {record_tool!r}: not part of this unit's surface")
            if not isinstance(args, dict):
                raise _ToolError("Arguments must be a JSON object")
            if not self._state:
                raise _ToolError("Environment has not been reset")
            self._validate_arguments(tool, args)
            handler = getattr(self, f"_tool_{tool}")
            result = handler(args)
            return {"tool": tool, "args": record_args, "ok": True, "result": result, "error": None}
        except Exception as exc:
            return {
                "tool": record_tool,
                "args": record_args,
                "ok": False,
                "result": None,
                "error": str(exc) or exc.__class__.__name__,
            }

    def state(self) -> dict:
        return copy.deepcopy(self._state)

    def _validate_arguments(self, tool: str, args: dict) -> None:
        parameters, required = _TOOL_SPECS[tool]
        unknown = set(args) - set(parameters)
        if unknown:
            raise _ToolError(f"Unexpected argument(s): {', '.join(sorted(map(str, unknown)))}")
        missing = [name for name in required if name not in args]
        if missing:
            raise _ToolError(f"Missing required argument(s): {', '.join(missing)}")
        for name, value in args.items():
            kind = parameters[name]
            valid = True
            if kind == "str":
                valid = isinstance(value, str)
            elif kind == "float":
                valid = _is_number(value)
            elif kind == "optional_float":
                valid = value is None or _is_number(value)
            elif kind == "int":
                valid = isinstance(value, int) and not isinstance(value, bool)
            if not valid:
                raise _ToolError(f"Argument {name!r} has the wrong type or a non-finite value")

    def _tool_add_reminder(self, args: dict) -> str:
        reminder_id = self._new_id()
        row = {
            "reminder_id": reminder_id,
            "content": args["content"],
            "creation_timestamp": float(self._now),
            "reminder_timestamp": float(args["reminder_timestamp"]),
            "latitude": self._optional_float(args, "latitude"),
            "longitude": self._optional_float(args, "longitude"),
        }
        self._state["REMINDER"]["new"].append(row)
        return reminder_id

    def _tool_modify_reminder(self, args: dict) -> str:
        fields = ("content", "reminder_timestamp", "latitude", "longitude")
        if not any(name in args for name in fields):
            raise _ToolError("ValueError: at least one field to modify must be provided")
        matches = self._find_entries(args["reminder_id"])
        if not matches:
            raise _ToolError(f"NoDataError: reminder {args['reminder_id']!r} was not found")
        if len(matches) != 1:
            raise _ToolError(f"DuplicateError: multiple reminders have id {args['reminder_id']!r}")
        row = matches[0][2]
        for name in fields:
            if name not in args:
                continue
            if name == "content":
                row[name] = args[name]
            elif name in ("latitude", "longitude"):
                row[name] = self._optional_float(args, name)
            else:
                row[name] = float(args[name])
        row["creation_timestamp"] = float(self._now)
        return args["reminder_id"]

    def _tool_search_reminder(self, args: dict) -> list[dict]:
        if not args:
            raise _ToolError("ValueError: at least one search criterion must be provided")
        matches = []
        for storage, key, row in self._all_entries():
            reminder_id = self._entry_id(storage, key, row)
            if "reminder_id" in args and reminder_id != args["reminder_id"]:
                continue
            if "content" in args and not self._fuzzy_match(row["content"], args["content"]):
                continue
            if not self._in_range(row, args, "creation_timestamp"):
                continue
            if not self._in_range(row, args, "reminder_timestamp"):
                continue
            if "latitude" in args and row["latitude"] != args["latitude"]:
                continue
            if "longitude" in args and row["longitude"] != args["longitude"]:
                continue
            result = copy.deepcopy(row)
            result["reminder_id"] = reminder_id
            matches.append(result)
        return matches

    def _tool_remove_reminder(self, args: dict) -> str:
        matches = self._find_entries(args["reminder_id"])
        if not matches:
            raise _ToolError(f"NoDataError: reminder {args['reminder_id']!r} was not found")
        if len(matches) != 1:
            raise _ToolError(f"DuplicateError: multiple reminders have id {args['reminder_id']!r}")
        storage, key, _ = matches[0]
        if storage == "seed":
            del self._state["REMINDER"]["seed"][key]
        else:
            del self._state["REMINDER"]["new"][key]
        return args["reminder_id"]

    def _tool_get_current_timestamp(self, args: dict) -> float:
        return float(self._now)

    def _tool_timestamp_to_datetime_info(self, args: dict) -> dict:
        try:
            value = datetime.fromtimestamp(float(args["timestamp"]), _TZ)
        except (ValueError, OverflowError, OSError) as exc:
            raise _ToolError(f"Timestamp is out of range: {exc}") from exc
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
        try:
            value = datetime(
                args["year"],
                args["month"],
                args["day"],
                args["hour"],
                args["minute"],
                args["second"],
                tzinfo=_TZ,
            )
            result = value.timestamp()
        except (ValueError, OverflowError, OSError) as exc:
            raise _ToolError(f"Invalid date/time: {exc}") from exc
        if not math.isfinite(result):
            raise _ToolError("Invalid date/time: non-finite timestamp")
        return float(result)

    def _tool_shift_timestamp(self, args: dict) -> float:
        try:
            delta = timedelta(
                weeks=args.get("weeks", 0),
                days=args.get("days", 0),
                hours=args.get("hours", 0),
                minutes=args.get("minutes", 0),
                seconds=args.get("seconds", 0),
            )
            result = float(args["timestamp"]) + delta.total_seconds()
        except (ValueError, OverflowError) as exc:
            raise _ToolError(f"Timestamp shift is out of range: {exc}") from exc
        if not math.isfinite(result):
            raise _ToolError("Timestamp shift is out of range")
        return float(result)

    def _tool_get_current_location(self, args: dict) -> dict:
        settings = self._state.get("SETTING")
        if not isinstance(settings, list) or not settings or not isinstance(settings[0], dict):
            raise _ToolError("NoDataError: device settings are unavailable")
        setting = settings[0]
        if setting.get("location_service") is not True:
            raise _ToolError("PermissionError: location_service is turned off")
        if "latitude" not in setting or "longitude" not in setting:
            raise _ToolError("NoDataError: current location is unavailable")
        latitude = setting["latitude"]
        longitude = setting["longitude"]
        if not _is_number(latitude) or not _is_number(longitude):
            raise _ToolError("NoDataError: current location is invalid")
        return {"latitude": latitude, "longitude": longitude}

    @staticmethod
    def _optional_float(args: dict, name: str) -> float | None:
        value = args.get(name)
        return None if value is None else float(value)

    def _new_id(self) -> str:
        existing = {self._entry_id(storage, key, row) for storage, key, row in self._all_entries()}
        while True:
            self._id_counter += 1
            candidate = str(uuid.uuid5(uuid.NAMESPACE_URL, f"edrift:{self._task_id}:{self._id_counter}"))
            if candidate not in existing:
                return candidate

    def _all_entries(self) -> list[tuple[str, Any, dict]]:
        reminder = self._state["REMINDER"]
        entries = [("seed", key, row) for key, row in reminder["seed"].items()]
        entries.extend(("new", index, row) for index, row in enumerate(reminder["new"]))
        return entries

    @staticmethod
    def _entry_id(storage: str, key: Any, row: dict) -> str:
        return key if storage == "seed" else row["reminder_id"]

    def _find_entries(self, reminder_id: str) -> list[tuple[str, Any, dict]]:
        return [
            entry for entry in self._all_entries()
            if self._entry_id(entry[0], entry[1], entry[2]) == reminder_id
        ]

    @staticmethod
    def _fuzzy_match(candidate: str, query: str) -> bool:
        candidate_folded = candidate.casefold()
        query_folded = query.casefold()
        if query_folded in candidate_folded:
            return True
        return difflib.SequenceMatcher(None, candidate_folded, query_folded).ratio() >= 0.6

    @staticmethod
    def _in_range(row: dict, args: dict, field: str) -> bool:
        lower = args.get(f"{field}_lowerbound", _MISSING)
        upper = args.get(f"{field}_upperbound", _MISSING)
        if lower is not _MISSING and row[field] < lower:
            return False
        if upper is not _MISSING and row[field] > upper:
            return False
        return True


_TOOL_SPECS = {
    "add_reminder": (
        {
            "content": "str",
            "reminder_timestamp": "float",
            "latitude": "optional_float",
            "longitude": "optional_float",
        },
        ("content", "reminder_timestamp"),
    ),
    "modify_reminder": (
        {
            "reminder_id": "str",
            "content": "str",
            "reminder_timestamp": "float",
            "latitude": "optional_float",
            "longitude": "optional_float",
        },
        ("reminder_id",),
    ),
    "search_reminder": (
        {
            "reminder_id": "str",
            "content": "str",
            "creation_timestamp_lowerbound": "float",
            "creation_timestamp_upperbound": "float",
            "reminder_timestamp_lowerbound": "float",
            "reminder_timestamp_upperbound": "float",
            "latitude": "float",
            "longitude": "float",
        },
        (),
    ),
    "remove_reminder": ({"reminder_id": "str"}, ("reminder_id",)),
    "get_current_timestamp": ({}, ()),
    "timestamp_to_datetime_info": ({"timestamp": "float"}, ("timestamp",)),
    "datetime_info_to_timestamp": (
        {"year": "int", "month": "int", "day": "int", "hour": "int", "minute": "int", "second": "int"},
        ("year", "month", "day", "hour", "minute", "second"),
    ),
    "shift_timestamp": (
        {"timestamp": "float", "weeks": "int", "days": "int", "hours": "int", "minutes": "int", "seconds": "int"},
        ("timestamp",),
    ),
    "get_current_location": ({}, ()),
}
