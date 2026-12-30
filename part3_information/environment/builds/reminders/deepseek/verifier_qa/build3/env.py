"""Deterministic simulator for the reminder/phone evaluation environment."""

from __future__ import annotations

import copy
import json
import math
import os
import re
import uuid
from datetime import datetime
from difflib import SequenceMatcher
from typing import Any
from zoneinfo import ZoneInfo

NOW = 1778862600.0
TIMEZONE = ZoneInfo("America/Los_Angeles")
DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)

ROW_FIELDS = (
    "content",
    "creation_timestamp",
    "reminder_timestamp",
    "latitude",
    "longitude",
)

DEFAULT_COLUMNS = [
    "reminder_id",
    "content",
    "creation_timestamp",
    "reminder_timestamp",
    "latitude",
    "longitude",
]

TASK_TO_FILE = {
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

TOOL_NAMES = {
    "add_reminder",
    "modify_reminder",
    "search_reminder",
    "remove_reminder",
    "get_current_timestamp",
    "timestamp_to_datetime_info",
    "datetime_info_to_timestamp",
    "shift_timestamp",
    "get_current_location",
}


class ToolError(Exception):
    """An expected tool-call failure."""


def _is_number(value: Any) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(float(value))
    )


def _as_float(value: Any, name: str, nullable: bool = False) -> float | None:
    if value is None:
        if nullable:
            return None
        raise ToolError(f"Argument '{name}' must be a float, got null")
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ToolError(
            f"Argument '{name}' must be a float, got {type(value).__name__}"
        )
    try:
        result = float(value)
    except (OverflowError, ValueError) as exc:
        raise ToolError(f"Argument '{name}' is not a valid float: {exc}") from exc
    if not math.isfinite(result):
        raise ToolError(f"Argument '{name}' must be finite")
    return result


def _as_int(value: Any, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ToolError(
            f"Argument '{name}' must be an int, got {type(value).__name__}"
        )
    return value


def _as_str(value: Any, name: str) -> str:
    if not isinstance(value, str):
        raise ToolError(
            f"Argument '{name}' must be a string, got {type(value).__name__}"
        )
    return value


def _check_args(
    tool: str,
    args: dict,
    required: tuple[str, ...],
    optional: tuple[str, ...] = (),
) -> None:
    if not isinstance(args, dict):
        raise ToolError("Arguments must be a JSON object")
    allowed = set(required) | set(optional)
    unknown = sorted(set(args.keys()) - allowed)
    if unknown:
        raise ToolError(
            f"Unknown argument(s) for {tool}: {', '.join(repr(x) for x in unknown)}"
        )
    missing = [name for name in required if name not in args]
    if missing:
        raise ToolError(
            f"Missing required argument(s) for {tool}: "
            + ", ".join(repr(x) for x in missing)
        )


def _pre_states_dir() -> str:
    return os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES


def _load_task_map() -> dict[str, str]:
    task_map = dict(TASK_TO_FILE)
    pre_dir = os.path.abspath(_pre_states_dir())
    index_paths = [
        os.path.join(os.path.dirname(pre_dir), "pre_state_index.json"),
        os.path.join(pre_dir, "pre_state_index.json"),
    ]
    for path in index_paths:
        if os.path.isfile(path):
            try:
                with open(path, "r", encoding="utf-8") as handle:
                    loaded = json.load(handle)
                if isinstance(loaded, dict):
                    for key, value in loaded.items():
                        if isinstance(key, str) and isinstance(value, str):
                            task_map[key] = value
            except (OSError, ValueError):
                pass
    return task_map


def _resolve_pre_state_path(task_id: str) -> str:
    pre_dir = os.path.abspath(_pre_states_dir())
    task_map = _load_task_map()
    rel = task_map.get(task_id)
    if rel is None:
        raise ValueError(f"Unknown task_id {task_id!r}")
    if os.path.isabs(rel):
        candidates = [rel]
    else:
        candidates = [
            os.path.join(os.path.dirname(pre_dir), rel),
            os.path.join(pre_dir, rel),
            os.path.join(pre_dir, os.path.basename(rel)),
        ]
    for candidate in candidates:
        if os.path.isfile(candidate):
            return candidate
    raise FileNotFoundError(
        f"Pre-state file for task {task_id!r} not found; tried: {candidates}"
    )


def _normalise_row(obj: Any) -> dict:
    if not isinstance(obj, dict):
        raise ValueError("Reminder row must be an object")
    row: dict[str, Any] = {}
    for field in ROW_FIELDS:
        if field in obj:
            row[field] = copy.deepcopy(obj[field])
        elif field in ("latitude", "longitude"):
            row[field] = None
        else:
            raise ValueError(f"Reminder row is missing field {field!r}")
    return row


def _extract_new_row(item: Any) -> tuple[dict, str | None]:
    if isinstance(item, dict):
        row = _normalise_row(item)
        rid = item.get("reminder_id")
        if rid is None:
            rid = item.get("id")
        return row, rid if isinstance(rid, str) else None
    if isinstance(item, (list, tuple)):
        if len(item) == 6:
            rid, content, created, due, lat, lon = item
            return (
                {
                    "content": copy.deepcopy(content),
                    "creation_timestamp": copy.deepcopy(created),
                    "reminder_timestamp": copy.deepcopy(due),
                    "latitude": copy.deepcopy(lat),
                    "longitude": copy.deepcopy(lon),
                },
                rid if isinstance(rid, str) else None,
            )
        if len(item) == 5:
            content, created, due, lat, lon = item
            return (
                {
                    "content": copy.deepcopy(content),
                    "creation_timestamp": copy.deepcopy(created),
                    "reminder_timestamp": copy.deepcopy(due),
                    "latitude": copy.deepcopy(lat),
                    "longitude": copy.deepcopy(lon),
                },
                None,
            )
    raise ValueError("Unsupported new-reminder row format")


def _fuzzy_content_match(candidate: str, query: str) -> bool:
    """Content search: substring, token/prefix match, or high similarity."""
    if not isinstance(candidate, str) or not isinstance(query, str):
        return False
    a = re.sub(r"[^a-z0-9]+", " ", candidate.lower()).strip()
    b = re.sub(r"[^a-z0-9]+", " ", query.lower()).strip()
    if b == "":
        return False
    if b in a:
        return True
    stopwords = {
        "the",
        "a",
        "an",
        "my",
        "to",
        "for",
        "of",
        "reminder",
        "reminders",
        "todo",
    }
    atokens = a.split()
    btokens = [token for token in b.split() if token not in stopwords] or b.split()
    if btokens and atokens:
        def token_matches(qtok: str, atok: str) -> bool:
            if qtok == atok:
                return True
            if len(qtok) >= 3 and atok.startswith(qtok):
                return True
            if len(qtok) >= 4 and SequenceMatcher(None, qtok, atok).ratio() >= 0.85:
                return True
            return False

        if all(
            any(token_matches(qtok, atok) for atok in atokens)
            for qtok in btokens
        ):
            return True
        if len(btokens) == 1:
            if len(btokens[0]) >= 4 and any(
                SequenceMatcher(None, btokens[0], atok).ratio() >= 0.85
                for atok in atokens
            ):
                return True
    return SequenceMatcher(None, b, a).ratio() >= 0.85


def _safe_args(args: Any) -> Any:
    try:
        json.dumps(args, allow_nan=False)
        return copy.deepcopy(args)
    except (TypeError, ValueError):
        return {}


class Env:
    """Stateful reminder-app simulator.

    The device clock is frozen at NOW throughout every episode.
    """

    def __init__(self) -> None:
        self._task_id: str | None = None
        self._pre: dict | None = None
        self._columns: list = list(DEFAULT_COLUMNS)
        self._id_anomalies: Any = []
        self._rows: dict[str, dict] = {}
        self._seed_ids: list[str] = []
        self._new_ids: list[str] = []
        self._next_id_counter = 1

    def reset(self, task_id: str) -> None:
        if not isinstance(task_id, str):
            raise ValueError("task_id must be a string")
        path = _resolve_pre_state_path(task_id)
        with open(path, "r", encoding="utf-8") as handle:
            pre_state = json.load(handle)
        if not isinstance(pre_state, dict):
            raise ValueError("Pre-state must be a JSON object")

        self._task_id = task_id
        self._pre = copy.deepcopy(pre_state)
        self._rows = {}
        self._seed_ids = []
        self._new_ids = []
        self._next_id_counter = 1

        reminder = pre_state.get("REMINDER", {})
        if not isinstance(reminder, dict):
            reminder = {}
        columns = reminder.get("columns", DEFAULT_COLUMNS)
        self._columns = copy.deepcopy(columns if isinstance(columns, list) else DEFAULT_COLUMNS)
        self._id_anomalies = copy.deepcopy(reminder.get("id_anomalies", []))

        seed = reminder.get("seed", {})
        if isinstance(seed, dict):
            for rid in sorted(seed.keys()):
                row = _normalise_row(seed[rid])
                self._rows[rid] = {"row": row, "is_seed": True}
                self._seed_ids.append(rid)

        new_rows = reminder.get("new", [])
        if isinstance(new_rows, list):
            for item in new_rows:
                row, rid = _extract_new_row(item)
                if not rid or rid in self._rows:
                    rid = self._generate_id()
                self._rows[rid] = {"row": row, "is_seed": False}
                self._new_ids.append(rid)

    def _generate_id(self) -> str:
        while True:
            counter = self._next_id_counter
            self._next_id_counter += 1
            seed = f"edrift-reminder:{self._task_id}:{counter}"
            rid = str(uuid.uuid5(uuid.NAMESPACE_URL, seed))
            if rid not in self._rows:
                return rid

    def state(self) -> dict:
        if self._pre is None:
            raise RuntimeError("Environment has not been reset")
        output: dict[str, Any] = {}
        for key, value in self._pre.items():
            if key != "REMINDER":
                output[key] = copy.deepcopy(value)
        reminder: dict[str, Any] = {
            "columns": copy.deepcopy(self._columns),
            "id_anomalies": copy.deepcopy(self._id_anomalies),
            "new": [],
            "seed": {},
        }
        for rid in self._new_ids:
            if rid in self._rows:
                reminder["new"].append(copy.deepcopy(self._rows[rid]["row"]))
        for rid in sorted(self._seed_ids):
            if rid in self._rows:
                reminder["seed"][rid] = copy.deepcopy(self._rows[rid]["row"])
        output["REMINDER"] = reminder
        return copy.deepcopy(output)

    def call(self, tool: str, args: dict) -> dict:
        echo_args = _safe_args(args)
        try:
            if not isinstance(tool, str):
                raise ToolError(f"Unknown tool {tool!r}: not part of this unit's surface")
            if tool not in TOOL_NAMES:
                raise ToolError(
                    f"Unknown tool '{tool}': not part of this unit's surface"
                )
            if self._pre is None:
                raise ToolError("Environment has not been reset")
            if not isinstance(args, dict):
                raise ToolError("Arguments must be a JSON object")
            handler = getattr(self, f"_tool_{tool}")
            result = handler(args)
            return {
                "tool": tool,
                "args": _safe_args(args),
                "ok": True,
                "result": result,
                "error": None,
            }
        except ToolError as exc:
            return {
                "tool": tool,
                "args": echo_args,
                "ok": False,
                "result": None,
                "error": str(exc),
            }
        except Exception as exc:  # never crash the simulator
            return {
                "tool": tool,
                "args": echo_args,
                "ok": False,
                "result": None,
                "error": f"{type(exc).__name__}: {exc}",
            }

    # ---- tool implementations -------------------------------------------------

    def _tool_add_reminder(self, args: dict) -> str:
        _check_args(
            "add_reminder",
            args,
            required=("content", "reminder_timestamp"),
            optional=("latitude", "longitude"),
        )
        content = _as_str(args["content"], "content")
        reminder_timestamp = _as_float(
            args["reminder_timestamp"], "reminder_timestamp"
        )
        latitude = (
            _as_float(args["latitude"], "latitude", nullable=True)
            if "latitude" in args
            else None
        )
        longitude = (
            _as_float(args["longitude"], "longitude", nullable=True)
            if "longitude" in args
            else None
        )
        rid = self._generate_id()
        row = {
            "content": content,
            "creation_timestamp": NOW,
            "reminder_timestamp": reminder_timestamp,
            "latitude": latitude,
            "longitude": longitude,
        }
        self._rows[rid] = {"row": row, "is_seed": False}
        self._new_ids.append(rid)
        return rid

    def _tool_modify_reminder(self, args: dict) -> None:
        _check_args(
            "modify_reminder",
            args,
            required=("reminder_id",),
            optional=("content", "reminder_timestamp", "latitude", "longitude"),
        )
        edit_keys = ("content", "reminder_timestamp", "latitude", "longitude")
        if not any(key in args for key in edit_keys):
            raise ToolError(
                "ValueError: modify_reminder requires at least one field to modify"
            )
        if all(args.get(key) is None for key in edit_keys if key in args):
            raise ToolError(
                "ValueError: modify_reminder requires at least one non-None field to modify"
            )
        reminder_id = _as_str(args["reminder_id"], "reminder_id")
        updates: dict[str, Any] = {}
        if "content" in args:
            updates["content"] = _as_str(args["content"], "content")
        if "reminder_timestamp" in args:
            updates["reminder_timestamp"] = _as_float(
                args["reminder_timestamp"], "reminder_timestamp"
            )
        if "latitude" in args:
            updates["latitude"] = _as_float(
                args["latitude"], "latitude", nullable=True
            )
        if "longitude" in args:
            updates["longitude"] = _as_float(
                args["longitude"], "longitude", nullable=True
            )
        target = self._rows.get(reminder_id)
        if target is None:
            raise ToolError(
                f"NoDataError: reminder_id {reminder_id!r} was not found"
            )
        new_row = copy.deepcopy(target["row"])
        new_row.update(updates)
        new_row["creation_timestamp"] = NOW
        target["row"] = new_row
        return None

    def _tool_search_reminder(self, args: dict) -> list[dict]:
        optional = (
            "reminder_id",
            "content",
            "creation_timestamp_lowerbound",
            "creation_timestamp_upperbound",
            "reminder_timestamp_lowerbound",
            "reminder_timestamp_upperbound",
            "latitude",
            "longitude",
        )
        _check_args("search_reminder", args, required=(), optional=optional)
        if not args:
            raise ToolError(
                "ValueError: search_reminder requires at least one search criterion"
            )

        filters: dict[str, Any] = {}
        if "reminder_id" in args:
            filters["reminder_id"] = _as_str(args["reminder_id"], "reminder_id")
        if "content" in args:
            filters["content"] = _as_str(args["content"], "content")
        for name in (
            "creation_timestamp_lowerbound",
            "creation_timestamp_upperbound",
            "reminder_timestamp_lowerbound",
            "reminder_timestamp_upperbound",
            "latitude",
            "longitude",
        ):
            if name in args:
                filters[name] = _as_float(args[name], name)

        matches: list[tuple[str, dict]] = []
        for rid, entry in self._rows.items():
            row = entry["row"]
            if "reminder_id" in filters and rid != filters["reminder_id"]:
                continue
            if "content" in filters and not _fuzzy_content_match(
                row.get("content"), filters["content"]
            ):
                continue
            ok = True
            for field, bound in (
                ("creation_timestamp", "creation_timestamp_lowerbound"),
                ("creation_timestamp", "creation_timestamp_upperbound"),
                ("reminder_timestamp", "reminder_timestamp_lowerbound"),
                ("reminder_timestamp", "reminder_timestamp_upperbound"),
            ):
                if bound not in filters:
                    continue
                value = row.get(field)
                if not _is_number(value):
                    ok = False
                    break
                numeric = float(value)
                bound_value = filters[bound]
                if bound.endswith("lowerbound") and numeric < bound_value:
                    ok = False
                    break
                if bound.endswith("upperbound") and numeric > bound_value:
                    ok = False
                    break
            if not ok:
                continue
            for coordinate in ("latitude", "longitude"):
                if coordinate in filters:
                    value = row.get(coordinate)
                    if not _is_number(value) or float(value) != filters[coordinate]:
                        ok = False
                        break
            if not ok:
                continue
            result_row = {"reminder_id": rid}
            for field in ROW_FIELDS:
                result_row[field] = copy.deepcopy(row.get(field))
            matches.append((rid, result_row))

        def sort_key(item: tuple[str, dict]) -> tuple:
            rid, row = item
            due = row.get("reminder_timestamp")
            due_key = float(due) if _is_number(due) else float("inf")
            return (due_key, rid)

        matches.sort(key=sort_key)
        return [row for _, row in matches]

    def _tool_remove_reminder(self, args: dict) -> str:
        _check_args("remove_reminder", args, required=("reminder_id",))
        reminder_id = _as_str(args["reminder_id"], "reminder_id")
        if reminder_id not in self._rows:
            raise ToolError(
                f"NoDataError: reminder_id {reminder_id!r} was not found"
            )
        del self._rows[reminder_id]
        if reminder_id in self._seed_ids:
            self._seed_ids.remove(reminder_id)
        if reminder_id in self._new_ids:
            self._new_ids.remove(reminder_id)
        return reminder_id

    def _tool_get_current_timestamp(self, args: dict) -> float:
        _check_args("get_current_timestamp", args, required=())
        return NOW

    def _tool_timestamp_to_datetime_info(self, args: dict) -> dict:
        _check_args(
            "timestamp_to_datetime_info", args, required=("timestamp",)
        )
        timestamp = _as_float(args["timestamp"], "timestamp")
        try:
            dt = datetime.fromtimestamp(float(timestamp), tz=TIMEZONE)
        except (OverflowError, OSError, ValueError) as exc:
            raise ToolError(f"Invalid timestamp {timestamp!r}: {exc}") from exc
        return {
            "year": int(dt.year),
            "month": int(dt.month),
            "day": int(dt.day),
            "hour": int(dt.hour),
            "minute": int(dt.minute),
            "second": int(dt.second),
            "isoweekday": int(dt.isoweekday()),
        }

    def _tool_datetime_info_to_timestamp(self, args: dict) -> float:
        fields = (
            "year",
            "month",
            "day",
            "hour",
            "minute",
            "second",
        )
        _check_args("datetime_info_to_timestamp", args, required=fields)
        values = {name: _as_int(args[name], name) for name in fields}
        try:
            dt = datetime(
                values["year"],
                values["month"],
                values["day"],
                values["hour"],
                values["minute"],
                values["second"],
                tzinfo=TIMEZONE,
            )
            timestamp = float(dt.timestamp())
        except (OverflowError, OSError, ValueError) as exc:
            raise ToolError(f"Invalid date/time information: {exc}") from exc
        if not math.isfinite(timestamp):
            raise ToolError("Computed timestamp is not finite")
        return timestamp

    def _tool_shift_timestamp(self, args: dict) -> float:
        _check_args(
            "shift_timestamp",
            args,
            required=("timestamp",),
            optional=("weeks", "days", "hours", "minutes", "seconds"),
        )
        timestamp = _as_float(args["timestamp"], "timestamp")
        deltas = {
            name: _as_int(args[name], name) if name in args else 0
            for name in ("weeks", "days", "hours", "minutes", "seconds")
        }
        try:
            result = (
                float(timestamp)
                + deltas["weeks"] * 604800.0
                + deltas["days"] * 86400.0
                + deltas["hours"] * 3600.0
                + deltas["minutes"] * 60.0
                + deltas["seconds"]
            )
        except (OverflowError, ValueError) as exc:
            raise ToolError(f"Timestamp shift failed: {exc}") from exc
        if not math.isfinite(result):
            raise ToolError("Shifted timestamp is not finite")
        return float(result)

    def _tool_get_current_location(self, args: dict) -> dict:
        _check_args("get_current_location", args, required=())
        if self._pre is None:
            raise ToolError("Environment has not been reset")
        settings = self._pre.get("SETTING")
        if not isinstance(settings, list) or not settings or not isinstance(settings[0], dict):
            raise ToolError("NoDataError: device settings are unavailable")
        setting = settings[0]
        if setting.get("location_service") is not True:
            raise ToolError(
                "PermissionError: location_service is not turned on; "
                "current location is unavailable"
            )
        latitude = setting.get("latitude")
        longitude = setting.get("longitude")
        if not _is_number(latitude) or not _is_number(longitude):
            raise ToolError(
                "NoDataError: current latitude/longitude is unavailable"
            )
        return {
            "latitude": float(latitude),
            "longitude": float(longitude),
        }
