from __future__ import annotations

import copy
import json
import math
import os
import uuid
from datetime import datetime
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from common import NOW, TASK_IDS, TIME_ZONE

DEFAULT_PRE_STATES = "<data>/pre_states"
NOT_GIVEN = object()

TOOL_SPECS = {
    "add_reminder": {
        "content": (str, True, NOT_GIVEN),
        "reminder_timestamp": ("float", True, NOT_GIVEN),
        "latitude": ("optional_float", False, None),
        "longitude": ("optional_float", False, None),
    },
    "modify_reminder": {
        "reminder_id": (str, True, NOT_GIVEN),
        "content": (str, False, NOT_GIVEN),
        "reminder_timestamp": ("float", False, NOT_GIVEN),
        "latitude": ("optional_float", False, NOT_GIVEN),
        "longitude": ("optional_float", False, NOT_GIVEN),
    },
    "search_reminder": {
        "reminder_id": (str, False, NOT_GIVEN),
        "content": (str, False, NOT_GIVEN),
        "creation_timestamp_lowerbound": ("float", False, NOT_GIVEN),
        "creation_timestamp_upperbound": ("float", False, NOT_GIVEN),
        "reminder_timestamp_lowerbound": ("float", False, NOT_GIVEN),
        "reminder_timestamp_upperbound": ("float", False, NOT_GIVEN),
        "latitude": ("float", False, NOT_GIVEN),
        "longitude": ("float", False, NOT_GIVEN),
    },
    "remove_reminder": {
        "reminder_id": (str, True, NOT_GIVEN),
    },
    "get_current_timestamp": {},
    "timestamp_to_datetime_info": {
        "timestamp": ("float", True, NOT_GIVEN),
    },
    "datetime_info_to_timestamp": {
        "year": ("int", True, NOT_GIVEN),
        "month": ("int", True, NOT_GIVEN),
        "day": ("int", True, NOT_GIVEN),
        "hour": ("int", True, NOT_GIVEN),
        "minute": ("int", True, NOT_GIVEN),
        "second": ("int", True, NOT_GIVEN),
    },
    "shift_timestamp": {
        "timestamp": ("float", True, NOT_GIVEN),
        "weeks": ("int", False, 0),
        "days": ("int", False, 0),
        "hours": ("int", False, 0),
        "minutes": ("int", False, 0),
        "seconds": ("int", False, 0),
    },
    "get_current_location": {},
}


def _valid_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _validate_args(tool: str, args: dict[str, Any]) -> dict[str, Any]:
    spec = TOOL_SPECS[tool]
    unexpected = set(args) - set(spec)
    if unexpected:
        names = ", ".join(sorted(map(str, unexpected)))
        raise ValueError(f"Unexpected argument(s): {names}")
    cleaned = {}
    for name, (kind, required, default) in spec.items():
        if name not in args:
            if required:
                raise ValueError(f"Missing required argument '{name}'")
            if default is not NOT_GIVEN:
                cleaned[name] = default
            continue
        value = args[name]
        if kind is str:
            if not isinstance(value, str):
                raise TypeError(f"Argument '{name}' must be a string")
        elif kind == "int":
            if not isinstance(value, int) or isinstance(value, bool):
                raise TypeError(f"Argument '{name}' must be an integer")
        elif kind == "float":
            if not _valid_number(value):
                raise TypeError(f"Argument '{name}' must be a finite number")
            value = float(value)
        elif kind == "optional_float":
            if value is not None:
                if not _valid_number(value):
                    raise TypeError(f"Argument '{name}' must be a finite number or null")
                value = float(value)
        cleaned[name] = value
    return cleaned


def _fuzzy_match(query: str, content: str) -> bool:
    query_folded = query.casefold()
    content_folded = content.casefold()
    if query_folded in content_folded:
        return True
    if SequenceMatcher(None, query_folded, content_folded).ratio() >= 0.6:
        return True
    words = content_folded.split()
    return any(SequenceMatcher(None, query_folded, word).ratio() >= 0.6 for word in words)


class Env:
    def __init__(self) -> None:
        self._state: dict[str, Any] = {}
        self._task_id: str | None = None
        self._new_ids: list[str] = []
        self._id_counter = 0
        self._reset_error: str | None = "Environment has not been reset"

    def reset(self, task_id: str) -> None:
        self._state = {}
        self._task_id = task_id if isinstance(task_id, str) else None
        self._new_ids = []
        self._id_counter = 0
        self._reset_error = None
        try:
            if task_id not in TASK_IDS:
                raise ValueError(f"Unknown task '{task_id}'")
            pre_root = Path(os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES))
            index_path = pre_root.parent / "pre_state_index.json"
            with index_path.open("r", encoding="utf-8") as handle:
                index = json.load(handle)
            relative_path = index[task_id]
            state_path = pre_root.parent / relative_path
            with state_path.open("r", encoding="utf-8") as handle:
                state = json.load(handle)
            if not isinstance(state, dict):
                raise ValueError("Pre-state must be a JSON object")
            self._state = state
        except Exception as exc:
            self._state = {}
            self._reset_error = f"{type(exc).__name__}: {exc}"

    def state(self) -> dict:
        try:
            return copy.deepcopy(self._state)
        except Exception:
            return {}

    def call(self, tool: str, args: dict) -> dict:
        entry = {"tool": tool, "args": args, "ok": False, "result": None, "error": None}
        try:
            if not isinstance(tool, str) or tool not in TOOL_SPECS:
                raise ValueError(f"Unknown tool {tool!r}: not part of this unit's surface")
            if not isinstance(args, dict):
                raise TypeError("Tool arguments must be a dictionary")
            cleaned = _validate_args(tool, args)
            handler = getattr(self, f"_tool_{tool}")
            result = handler(cleaned)
            entry["ok"] = True
            entry["result"] = result
        except Exception as exc:
            entry["result"] = None
            entry["error"] = f"{type(exc).__name__}: {exc}"
        return entry

    def _require_state(self) -> None:
        if self._reset_error is not None or not self._state:
            raise ValueError(self._reset_error or "Environment state is unavailable")

    def _reminder_rows(self) -> list[tuple[str, dict[str, Any], bool, int | None]]:
        self._require_state()
        reminder = self._state["REMINDER"]
        rows = []
        for reminder_id, row in reminder["seed"].items():
            rows.append((reminder_id, row, True, None))
        for index, row in enumerate(reminder["new"]):
            rows.append((self._new_ids[index], row, False, index))
        return rows

    def _new_reminder_id(self) -> str:
        seed = self._state["REMINDER"]["seed"]
        while True:
            self._id_counter += 1
            name = f"edrift:{self._task_id}:{self._id_counter}"
            reminder_id = str(uuid.uuid5(uuid.NAMESPACE_URL, name))
            if reminder_id not in seed and reminder_id not in self._new_ids:
                return reminder_id

    def _tool_add_reminder(self, args: dict[str, Any]) -> str:
        self._require_state()
        row = {
            "content": args["content"],
            "creation_timestamp": NOW,
            "reminder_timestamp": args["reminder_timestamp"],
            "latitude": args.get("latitude"),
            "longitude": args.get("longitude"),
        }
        reminder_id = self._new_reminder_id()
        self._state["REMINDER"]["new"].append(row)
        self._new_ids.append(reminder_id)
        return reminder_id

    def _tool_modify_reminder(self, args: dict[str, Any]) -> str:
        reminder_id = args["reminder_id"]
        matches = [item for item in self._reminder_rows() if item[0] == reminder_id]
        if not matches:
            raise ValueError(f"NoDataError: reminder_id '{reminder_id}' was not found")
        if len(matches) > 1:
            raise ValueError(f"DuplicateError: multiple entries have id '{reminder_id}'")
        fields = {"content", "reminder_timestamp", "latitude", "longitude"}
        supplied = fields & set(args)
        if not supplied:
            raise ValueError("At least one reminder field must be provided")
        row = matches[0][1]
        for field in supplied:
            row[field] = args[field]
        row["creation_timestamp"] = NOW
        return reminder_id

    def _tool_search_reminder(self, args: dict[str, Any]) -> list[dict[str, Any]]:
        if not args:
            raise ValueError("At least one search criterion must be provided")
        matches = []
        for reminder_id, row, _, _ in self._reminder_rows():
            included = True
            for field, criterion in args.items():
                if field == "reminder_id":
                    included = reminder_id == criterion
                elif field == "content":
                    included = _fuzzy_match(criterion, row["content"])
                elif field in {"latitude", "longitude"}:
                    included = row[field] == criterion
                else:
                    source_field, bound = field.rsplit("_", 1)
                    value = row[source_field]
                    if bound == "lowerbound":
                        included = value >= criterion
                    else:
                        included = value <= criterion
                if not included:
                    break
            if included:
                matches.append({"reminder_id": reminder_id, **copy.deepcopy(row)})
        return matches

    def _tool_remove_reminder(self, args: dict[str, Any]) -> str:
        reminder_id = args["reminder_id"]
        matches = [item for item in self._reminder_rows() if item[0] == reminder_id]
        if not matches:
            raise ValueError(f"NoDataError: reminder_id '{reminder_id}' was not found")
        if len(matches) > 1:
            raise ValueError(f"DuplicateError: multiple entries have id '{reminder_id}'")
        _, _, is_seed, index = matches[0]
        if is_seed:
            del self._state["REMINDER"]["seed"][reminder_id]
        else:
            del self._state["REMINDER"]["new"][index]
            del self._new_ids[index]
        return reminder_id

    def _tool_get_current_timestamp(self, args: dict[str, Any]) -> float:
        return NOW

    def _tool_timestamp_to_datetime_info(self, args: dict[str, Any]) -> dict[str, int]:
        value = datetime.fromtimestamp(args["timestamp"], ZoneInfo(TIME_ZONE))
        return {
            "year": value.year,
            "month": value.month,
            "day": value.day,
            "hour": value.hour,
            "minute": value.minute,
            "second": value.second,
            "isoweekday": value.isoweekday(),
        }

    def _tool_datetime_info_to_timestamp(self, args: dict[str, Any]) -> float:
        value = datetime(
            year=args["year"],
            month=args["month"],
            day=args["day"],
            hour=args["hour"],
            minute=args["minute"],
            second=args["second"],
            tzinfo=ZoneInfo(TIME_ZONE),
        )
        return float(value.timestamp())

    def _tool_shift_timestamp(self, args: dict[str, Any]) -> float:
        offset = (
            args.get("weeks", 0) * 7 * 86400
            + args.get("days", 0) * 86400
            + args.get("hours", 0) * 3600
            + args.get("minutes", 0) * 60
            + args.get("seconds", 0)
        )
        return float(args["timestamp"] + offset)

    def _tool_get_current_location(self, args: dict[str, Any]) -> dict[str, float]:
        self._require_state()
        settings = self._state.get("SETTING")
        if not isinstance(settings, list) or not settings:
            raise ValueError("NoDataError: device settings are unavailable")
        setting = settings[0]
        if "location_service" not in setting:
            raise ValueError("NoDataError: location_service setting is unavailable")
        if not setting["location_service"]:
            raise PermissionError("Location service is turned off")
        if "latitude" not in setting or "longitude" not in setting:
            raise ValueError("NoDataError: current location is unavailable")
        latitude = setting["latitude"]
        longitude = setting["longitude"]
        if not _valid_number(latitude) or not _valid_number(longitude):
            raise ValueError("Current location coordinates are invalid")
        return {"latitude": float(latitude), "longitude": float(longitude)}
