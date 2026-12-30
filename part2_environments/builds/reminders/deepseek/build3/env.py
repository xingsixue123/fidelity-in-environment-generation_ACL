"""Deterministic simulated phone environment for the reminder benchmark."""
from __future__ import annotations
import copy
import difflib
import json
import math
import os
import re
import uuid
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

DEFAULT_PRE_STATES = "<data>/pre_states"
TIME_ZONE = ZoneInfo("America/Los_Angeles")
FALLBACK_NOW = 1778862600.0
_UUID_NAMESPACE = uuid.UUID("8b9a6f22-1c41-5b72-9d55-2f6a6b0d3c11")

class ToolError(Exception):
    pass

def _is_number(value: Any) -> bool:
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        return False
    try:
        return math.isfinite(float(value))
    except (OverflowError, ValueError):
        return False

def _require_str(value: Any, name: str) -> str:
    if not isinstance(value, str):
        raise ToolError(f"Invalid argument '{name}': expected a string")
    return value

def _require_float(value: Any, name: str) -> float:
    if not _is_number(value):
        raise ToolError(f"Invalid argument '{name}': expected a number")
    return float(value)

def _optional_float(value: Any, name: str) -> float | None:
    if value is None:
        return None
    return _require_float(value, name)

def _require_int(value: Any, name: str) -> int:
    if isinstance(value, bool):
        raise ToolError(f"Invalid argument '{name}': expected an integer")
    if isinstance(value, int):
        return value
    if isinstance(value, float) and math.isfinite(value) and value.is_integer():
        return int(value)
    raise ToolError(f"Invalid argument '{name}': expected an integer")

def _check_keys(args: dict, required: dict, optional: dict) -> None:
    unknown = set(args) - set(required) - set(optional)
    if unknown:
        names = ", ".join(sorted(str(k) for k in unknown))
        raise ToolError(f"Unexpected argument(s): {names}")
    for name in required:
        if name not in args:
            raise ToolError(f"Missing required argument '{name}'")

def _json_safe(value: Any) -> Any:
    try:
        json.dumps(value)
        return value
    except Exception:
        return {"_unserializable": "<unprintable value>"}


def _reminder_container(state: Any) -> dict | None:
    if isinstance(state, dict) and isinstance(state.get("REMINDER"), dict):
        return state["REMINDER"]
    return None

def _iter_state_rows(state: Any):
    reminder = _reminder_container(state)
    if reminder is None:
        return
    seed = reminder.get("seed")
    if isinstance(seed, dict):
        for key, row in seed.items():
            if isinstance(row, dict):
                yield "seed", key, row
    elif isinstance(seed, list):
        for index, row in enumerate(seed):
            if isinstance(row, dict):
                yield "seed", index, row
    new = reminder.get("new")
    if isinstance(new, dict):
        for key, row in new.items():
            if isinstance(row, dict):
                yield "new_dict", key, row
    elif isinstance(new, list):
        for index, row in enumerate(new):
            if isinstance(row, dict):
                yield "new", index, row

def _row_id(source: str, key: Any, row: dict) -> str | None:
    value = row.get("reminder_id")
    if value is None and source.startswith("seed") and not isinstance(key, int):
        value = key
    if value is None:
        return None
    return str(value)

def _iter_rows_with_ids(state: Any):
    for source, key, row in _iter_state_rows(state):
        yield source, key, _row_id(source, key, row), row

def _derive_now(state: Any) -> float:
    """Derive the clock from past events: reminder creations and messages."""
    timestamps: list[float] = []
    for _source, _key, _rid, row in _iter_rows_with_ids(state):
        value = row.get("creation_timestamp")
        if _is_number(value):
            timestamps.append(float(value))
    if isinstance(state, dict):
        messages = state.get("MESSAGING")
        if isinstance(messages, list):
            for message in messages:
                if isinstance(message, dict):
                    value = message.get("creation_timestamp")
                    if _is_number(value):
                        timestamps.append(float(value))
    if not timestamps:
        return FALLBACK_NOW
    latest = max(timestamps)
    return float(math.ceil(latest / 300.0) * 300.0)

def _normalise(text: Any) -> str:
    if not isinstance(text, str):
        return ""
    return re.sub(r"\s+", " ", text.strip().lower())

def _fuzzy_match(query: str, text: str) -> bool:
    q = _normalise(query)
    t = _normalise(text)
    if not q:
        return True
    if q in t or t in q:
        return True
    q_tokens = set(re.findall(r"[a-z0-9]+", q))
    t_tokens = set(re.findall(r"[a-z0-9]+", t))
    if q_tokens and q_tokens <= t_tokens:
        return True
    return difflib.SequenceMatcher(None, q, t).ratio() >= 0.6

class Env:
    """A small deterministic simulator for the reminder phone."""

    def __init__(self) -> None:
        self.task_id: str | None = None
        self._data: dict = {}
        self._seed: dict[str, dict] = {}
        self._new: list[dict] = []
        self._new_was_dict = False
        self._now: float = FALLBACK_NOW
        self._sequence = 0

    def reset(self, task_id: str) -> None:
        _path, raw = self._load_for_task(task_id)
        data = copy.deepcopy(raw)
        if not isinstance(data, dict):
            raise ValueError(f"Pre-state for {task_id!r} is not a JSON object")
        self.task_id = str(task_id)
        self._data = data
        self._sequence = 0
        self._now = _derive_now(data)
        reminder = data.get("REMINDER")
        if not isinstance(reminder, dict):
            reminder = {}
            data["REMINDER"] = reminder
        seed = reminder.get("seed", {})
        if isinstance(seed, dict):
            self._seed = {
                str(key): copy.deepcopy(row)
                for key, row in seed.items()
                if isinstance(row, dict)
            }
        elif isinstance(seed, list):
            self._seed = {}
            for row in seed:
                if isinstance(row, dict) and row.get("reminder_id") is not None:
                    self._seed[str(row["reminder_id"])] = copy.deepcopy(row)
        else:
            self._seed = {}
        new = reminder.get("new", [])
        self._new_was_dict = isinstance(new, dict)
        if isinstance(new, dict):
            self._new = [copy.deepcopy(row) for row in new.values()
                         if isinstance(row, dict)]
        elif isinstance(new, list):
            self._new = [copy.deepcopy(row) for row in new
                         if isinstance(row, dict)]
        else:
            self._new = []
        reminder.setdefault("columns", [])
        reminder.setdefault("id_anomalies", [])

    @staticmethod
    def _load_for_task(task_id: str) -> tuple[str, dict]:
        directory = os.path.normpath(
            os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES)
        )
        index_candidates = [
            os.path.join(directory, "pre_state_index.json"),
            os.path.join(os.path.dirname(directory), "pre_state_index.json"),
        ]
        for index_path in index_candidates:
            if not os.path.isfile(index_path):
                continue
            try:
                with open(index_path, "r", encoding="utf-8") as handle:
                    index = json.load(handle)
            except (OSError, json.JSONDecodeError):
                continue
            if not isinstance(index, dict) or task_id not in index:
                continue
            relative = index[task_id]
            if not isinstance(relative, str):
                continue
            bases = [
                os.path.dirname(index_path),
                directory,
                os.path.dirname(os.path.dirname(index_path)),
            ]
            for base in bases:
                candidate = os.path.normpath(os.path.join(base, relative))
                if os.path.isfile(candidate):
                    with open(candidate, "r", encoding="utf-8") as handle:
                        return candidate, json.load(handle)
            if os.path.isabs(relative) and os.path.isfile(relative):
                with open(relative, "r", encoding="utf-8") as handle:
                    return relative, json.load(handle)

        for name in (f"{task_id}.json", f"{task_id}"):
            candidate = os.path.join(directory, name)
            if os.path.isfile(candidate):
                with open(candidate, "r", encoding="utf-8") as handle:
                    return candidate, json.load(handle)
        try:
            files = sorted(
                os.path.join(directory, name)
                for name in os.listdir(directory)
                if name.endswith(".json") and name != "pre_state_index.json"
            )
        except OSError:
            files = []
        if len(files) == 1:
            with open(files[0], "r", encoding="utf-8") as handle:
                return files[0], json.load(handle)
        raise FileNotFoundError(f"No pre-state found for task_id {task_id!r}")

    def state(self) -> dict:
        data = copy.deepcopy(self._data)
        reminder = data.setdefault("REMINDER", {})
        reminder["seed"] = copy.deepcopy(self._seed)
        if self._new_was_dict:
            reminder["new"] = {
                str(row.get("reminder_id", index)): copy.deepcopy(row)
                for index, row in enumerate(self._new)
            }
        else:
            reminder["new"] = copy.deepcopy(self._new)
        reminder.setdefault("columns", [])
        reminder.setdefault("id_anomalies", [])
        return data

    def _all_records(self):
        for reminder_id, row in self._seed.items():
            yield "seed", reminder_id, reminder_id, row
        for index, row in enumerate(self._new):
            yield "new", index, _row_id("new", index, row), row

    def _find_records(self, reminder_id: str):
        return [
            (source, key, row)
            for source, key, rid, row in self._all_records()
            if rid == reminder_id
        ]

    def _new_reminder_id(self, content: str, timestamp: float,
                         latitude: Any, longitude: Any) -> str:
        while True:
            self._sequence += 1
            fingerprint = (
                f"{self.task_id}|{self._sequence}|{content}|{timestamp!r}|"
                f"{latitude!r}|{longitude!r}"
            )
            candidate = str(uuid.uuid5(_UUID_NAMESPACE, fingerprint))
            if not self._find_records(candidate):
                return candidate

    def call(self, tool: str, args: dict) -> dict:
        try:
            safe_args = _json_safe(args) if isinstance(args, dict) else {}
        except Exception:
            safe_args = {"_unserializable": "<unprintable arguments>"}
        if isinstance(tool, str):
            safe_tool = tool
        else:
            try:
                safe_tool = repr(tool)
            except Exception:
                safe_tool = "<unprintable tool>"
        response = {
            "tool": safe_tool,
            "args": safe_args,
            "ok": False,
            "result": None,
            "error": None,
        }
        try:
            if not isinstance(tool, str):
                raise ToolError("Tool name must be a string")
            if not isinstance(args, dict):
                raise ToolError("Tool arguments must be an object")
            handler = self._TOOLS.get(tool)
            if handler is None:
                raise ToolError(
                    f"Unknown tool '{tool}': not part of this unit's surface"
                )
            response["result"] = handler(self, args)
            response["ok"] = True
        except ToolError as exc:
            response["error"] = str(exc)
        except Exception as exc:
            response["error"] = f"{type(exc).__name__}: {exc}"
        return response

    def _tool_add_reminder(self, args: dict):
        required = {"content": _require_str,
                    "reminder_timestamp": _require_float}
        optional = {"latitude": _optional_float,
                    "longitude": _optional_float}
        _check_keys(args, required, optional)
        content = _require_str(args["content"], "content")
        timestamp = _require_float(args["reminder_timestamp"],
                                   "reminder_timestamp")
        latitude = _optional_float(args.get("latitude"), "latitude")
        longitude = _optional_float(args.get("longitude"), "longitude")
        reminder_id = self._new_reminder_id(content, timestamp, latitude,
                                            longitude)
        self._new.append({
            "reminder_id": reminder_id,
            "content": content,
            "creation_timestamp": float(self._now),
            "reminder_timestamp": timestamp,
            "latitude": latitude,
            "longitude": longitude,
        })
        return reminder_id

    def _tool_modify_reminder(self, args: dict):
        required = {"reminder_id": _require_str}
        optional = {
            "content": _require_str,
            "reminder_timestamp": _require_float,
            "latitude": _optional_float,
            "longitude": _optional_float,
        }
        _check_keys(args, required, optional)
        reminder_id = _require_str(args["reminder_id"], "reminder_id")
        provided = [name for name in optional if name in args]
        if not provided:
            raise ToolError("ValueError: At least one field must be provided")
        matches = self._find_records(reminder_id)
        if not matches:
            raise ToolError(f"NoDataError: No reminder with id {reminder_id!r}")
        if len(matches) > 1:
            raise ToolError(
                f"DuplicateError: Multiple reminders with id {reminder_id!r}"
            )
        _source, _key, row = matches[0]
        if "content" in args:
            row["content"] = _require_str(args["content"], "content")
        if "reminder_timestamp" in args:
            row["reminder_timestamp"] = _require_float(
                args["reminder_timestamp"], "reminder_timestamp")
        if "latitude" in args:
            row["latitude"] = _optional_float(args["latitude"], "latitude")
        if "longitude" in args:
            row["longitude"] = _optional_float(args["longitude"], "longitude")
        row["creation_timestamp"] = float(self._now)
        return reminder_id

    def _tool_search_reminder(self, args: dict):
        optional = {
            "reminder_id": _require_str,
            "content": _require_str,
            "creation_timestamp_lowerbound": _require_float,
            "creation_timestamp_upperbound": _require_float,
            "reminder_timestamp_lowerbound": _require_float,
            "reminder_timestamp_upperbound": _require_float,
            "latitude": _require_float,
            "longitude": _require_float,
        }
        _check_keys(args, {}, optional)
        if not args:
            raise ToolError("ValueError: At least one search criterion is required")
        for name, validator in optional.items():
            if name in args:
                validator(args[name], name)
        results = []
        for _source, _key, rid, row in self._all_records():
            if "reminder_id" in args and rid != args["reminder_id"]:
                continue
            if "content" in args and not _fuzzy_match(
                args["content"], row.get("content", "")
            ):
                continue
            if "creation_timestamp_lowerbound" in args:
                value = row.get("creation_timestamp")
                if not _is_number(value) or value < args[
                    "creation_timestamp_lowerbound"
                ]:
                    continue
            if "creation_timestamp_upperbound" in args:
                value = row.get("creation_timestamp")
                if not _is_number(value) or value > args[
                    "creation_timestamp_upperbound"
                ]:
                    continue
            if "reminder_timestamp_lowerbound" in args:
                value = row.get("reminder_timestamp")
                if not _is_number(value) or value < args[
                    "reminder_timestamp_lowerbound"
                ]:
                    continue
            if "reminder_timestamp_upperbound" in args:
                value = row.get("reminder_timestamp")
                if not _is_number(value) or value > args[
                    "reminder_timestamp_upperbound"
                ]:
                    continue
            if "latitude" in args:
                value = row.get("latitude")
                if not _is_number(value) or float(value) != float(
                    args["latitude"]
                ):
                    continue
            if "longitude" in args:
                value = row.get("longitude")
                if not _is_number(value) or float(value) != float(
                    args["longitude"]
                ):
                    continue
            results.append({
                "reminder_id": rid,
                "content": row.get("content"),
                "creation_timestamp": row.get("creation_timestamp"),
                "reminder_timestamp": row.get("reminder_timestamp"),
                "latitude": row.get("latitude"),
                "longitude": row.get("longitude"),
            })

        results.sort(key=lambda item: (
            item["reminder_timestamp"]
            if _is_number(item["reminder_timestamp"]) else float("inf"),
            item["reminder_id"] or "",
        ))
        return results

    def _tool_remove_reminder(self, args: dict):
        _check_keys(args, {"reminder_id": _require_str}, {})
        reminder_id = _require_str(args["reminder_id"], "reminder_id")
        matches = self._find_records(reminder_id)
        if not matches:
            raise ToolError(f"NoDataError: No reminder with id {reminder_id!r}")
        if len(matches) > 1:
            raise ToolError(
                f"DuplicateError: Multiple reminders with id {reminder_id!r}"
            )
        source, key, _row = matches[0]
        if source == "seed":
            del self._seed[key]
        else:
            del self._new[key]
        return reminder_id

    def _tool_get_current_timestamp(self, args: dict):
        _check_keys(args, {}, {})
        return float(self._now)

    def _tool_timestamp_to_datetime_info(self, args: dict):
        _check_keys(args, {"timestamp": _require_float}, {})
        timestamp = _require_float(args["timestamp"], "timestamp")
        try:
            moment = datetime.fromtimestamp(timestamp, TIME_ZONE)
        except (OverflowError, OSError, ValueError) as exc:
            raise ToolError(f"ValueError: Invalid timestamp: {exc}") from exc
        return {
            "year": moment.year,
            "month": moment.month,
            "day": moment.day,
            "hour": moment.hour,
            "minute": moment.minute,
            "second": moment.second,
            "isoweekday": moment.isoweekday(),
        }

    def _tool_datetime_info_to_timestamp(self, args: dict):
        names = ("year", "month", "day", "hour", "minute", "second")
        _check_keys(args, {name: _require_int for name in names}, {})
        values = {name: _require_int(args[name], name) for name in names}
        try:
            moment = datetime(
                values["year"], values["month"], values["day"],
                values["hour"], values["minute"], values["second"],
                tzinfo=TIME_ZONE,
            )
        except ValueError as exc:
            raise ToolError(f"ValueError: Invalid date/time: {exc}") from exc
        return float(moment.timestamp())

    def _tool_shift_timestamp(self, args: dict):
        required = {"timestamp": _require_float}
        optional = {
            "weeks": _require_int,
            "days": _require_int,
            "hours": _require_int,
            "minutes": _require_int,
            "seconds": _require_int,
        }
        _check_keys(args, required, optional)
        timestamp = _require_float(args["timestamp"], "timestamp")
        deltas = {name: _require_int(args.get(name, 0), name)
                  for name in optional}
        return float(
            timestamp
            + deltas["weeks"] * 7 * 24 * 3600
            + deltas["days"] * 24 * 3600
            + deltas["hours"] * 3600
            + deltas["minutes"] * 60
            + deltas["seconds"]
        )

    def _tool_get_current_location(self, args: dict):
        _check_keys(args, {}, {})
        setting = None
        settings = self._data.get("SETTING")
        if isinstance(settings, list):
            for candidate in settings:
                if isinstance(candidate, dict):
                    setting = candidate
                    break
        elif isinstance(settings, dict):
            setting = settings
        if not isinstance(setting, dict):
            raise ToolError("NoDataError: Device settings are unavailable")
        if not setting.get("location_service", False):
            raise ToolError("PermissionError: Location service is not turned on")
        latitude = setting.get("latitude")
        longitude = setting.get("longitude")
        if not _is_number(latitude) or not _is_number(longitude):
            raise ToolError("NoDataError: Current location is unavailable")
        return {"latitude": float(latitude), "longitude": float(longitude)}

    _TOOLS = {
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


__all__ = ["Env"]
