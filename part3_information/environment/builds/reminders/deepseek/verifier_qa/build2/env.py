"""Simulated phone environment for the reminder + utility tool benchmark.

The device clock is frozen at 1778862600 (2026-05-15 09:30:00 PDT).
All state lives in a JSON-compatible dict matching the pre-state files.
"""

from __future__ import annotations

import copy
import difflib
import json
import math
import os
import uuid
from datetime import datetime, timedelta, timezone

try:
    from zoneinfo import ZoneInfo

    LOCAL_TZ = ZoneInfo("America/Los_Angeles")
except Exception:  # pragma: no cover - fallback for systems without tzdata
    LOCAL_TZ = timezone(timedelta(hours=-7))


NOW = 1778862600.0

DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)

# Embedded fallback map (all tasks in this unit share state_000.json).
TASK_FILES = {
    "t01_add_passport_date": "state_000.json",
    "t02_add_tomorrow_5pm_milk": "state_000.json",
    "t03_add_weekday_recycling": "state_000.json",
    "t04_add_in_two_hours_laundry": "state_000.json",
    "t05_add_tomorrow_evening_grandma": "state_000.json",
    "t06_add_here_bike": "state_000.json",
    "t07_add_same_place_swimsuit": "state_000.json",
    "t08_add_two_tuesday": "state_000.json",
    "t09_modify_upcoming_tomorrow": "state_000.json",
    "t10_modify_saturday_mom_to_sunday": "state_000.json",
    "t11_modify_snooze_expense": "state_000.json",
    "t12_modify_dentist_content": "state_000.json",
    "t13_modify_drycleaning_here": "state_000.json",
    "t14_remove_upcoming": "state_000.json",
    "t15_remove_warriors": "state_000.json",
    "t16_remove_gone_off": "state_000.json",
    "t17_answer_upcoming": "state_000.json",
    "t18_answer_created_yesterday": "state_000.json",
    "t19_answer_due_yesterday": "state_000.json",
    "t20_answer_dentist_when": "state_000.json",
    "t21_answer_count_tickets": "state_000.json",
    "t22_noop_plants_exist": "state_000.json",
    "t23_noop_no_cat_reminder": "state_000.json",
}


class ToolError(Exception):
    """A rejected tool call (reported as ok=False, result=None)."""


def _is_number(value) -> bool:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    try:
        return math.isfinite(float(value))
    except (OverflowError, ValueError):
        return False


def _fail(message: str):
    raise ToolError(message)


def _check_args(args: dict, allowed: set[str]) -> None:
    extra = sorted(set(args.keys()) - allowed)
    if extra:
        _fail("Unexpected argument(s): " + ", ".join(extra))


def _required(args: dict, name: str):
    if name not in args:
        _fail(f"Missing required argument '{name}'")
    return args[name]


def _str_value(value, name: str) -> str:
    if not isinstance(value, str):
        _fail(f"Argument '{name}' must be a string")
    return value


def _float_value(value, name: str) -> float:
    if not _is_number(value):
        _fail(f"Argument '{name}' must be a finite number")
    return float(value)


def _optional_float_value(value, name: str):
    if value is None:
        return None
    return _float_value(value, name)


def _int_value(value, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        _fail(f"Argument '{name}' must be an integer")
    return value


def _normalize_text(text: str) -> str:
    return " ".join(text.lower().replace("_", " ").split())


def _fuzzy_content_match(query: str, content: str) -> bool:
    q = _normalize_text(query)
    c = _normalize_text(content)
    if not q:
        return True
    if q in c or (c and c in q):
        return True
    q_tokens = q.split()
    c_tokens = c.split()
    if q_tokens:
        matched = 0
        for token in q_tokens:
            for other in c_tokens:
                if (
                    token == other
                    or other.startswith(token)
                    or token.startswith(other)
                    or difflib.SequenceMatcher(None, token, other).ratio() >= 0.8
                ):
                    matched += 1
                    break
        if matched == len(q_tokens):
            return True
    return difflib.SequenceMatcher(None, q, c).ratio() >= 0.65


class Env:
    def __init__(self):
        self._state: dict | None = None
        self._task_id: str | None = None
        self._new_ids: list[str] = []
        self._next_id = 0

    # ------------------------------------------------------------------ reset / state
    def reset(self, task_id: str) -> None:
        self._state = None
        self._task_id = None
        self._new_ids = []
        self._next_id = 0
        if not isinstance(task_id, str):
            raise ValueError("task_id must be a string")
        pre_dir = os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES
        path = self._resolve_pre_path(task_id, pre_dir)
        with open(path, "r", encoding="utf-8") as fh:
            state = json.load(fh)
        if not isinstance(state, dict):
            raise ValueError(f"Invalid pre-state file: {path}")
        self._state = state
        self._task_id = task_id

    @staticmethod
    def _resolve_pre_path(task_id: str, pre_dir: str) -> str:
        if os.path.isfile(pre_dir):
            return pre_dir
        abs_pre = os.path.abspath(pre_dir)
        entry = None
        index_paths = [
            os.path.join(abs_pre, "pre_state_index.json"),
            os.path.join(os.path.dirname(abs_pre), "pre_state_index.json"),
        ]
        for index_path in index_paths:
            try:
                with open(index_path, "r", encoding="utf-8") as fh:
                    index = json.load(fh)
            except Exception:
                continue
            if isinstance(index, dict) and isinstance(index.get(task_id), str):
                entry = index[task_id]
                break
        if entry is None:
            entry = TASK_FILES.get(task_id)
        if entry is None:
            raise ValueError(f"Unknown task_id: {task_id!r}")
        candidates = [
            os.path.join(abs_pre, os.path.basename(entry)),
            os.path.join(os.path.dirname(abs_pre), entry),
            os.path.join(abs_pre, entry),
        ]
        for candidate in candidates:
            if os.path.isfile(candidate):
                return candidate
        fallback = TASK_FILES.get(task_id)
        if fallback:
            candidate = os.path.join(abs_pre, fallback)
            if os.path.isfile(candidate):
                return candidate
        raise FileNotFoundError(
            f"Pre-state file for task {task_id!r} was not found under {pre_dir!r}"
        )

    def state(self) -> dict:
        if self._state is None:
            raise RuntimeError("Environment not initialized; call reset() first")
        return copy.deepcopy(self._state)

    # ------------------------------------------------------------------ dispatch
    def call(self, tool: str, args: dict) -> dict:
        tool_field = tool if isinstance(tool, str) else str(tool)
        echoed_args = self._echo_args(args)
        if self._state is None:
            return {
                "tool": tool_field,
                "args": echoed_args,
                "ok": False,
                "result": None,
                "error": "Environment not initialized; call reset() first",
            }
        if not isinstance(tool, str):
            return {
                "tool": tool_field,
                "args": echoed_args,
                "ok": False,
                "result": None,
                "error": "Tool name must be a string",
            }
        handlers = {
            "add_reminder": self._add_reminder,
            "modify_reminder": self._modify_reminder,
            "search_reminder": self._search_reminder,
            "remove_reminder": self._remove_reminder,
            "get_current_timestamp": self._get_current_timestamp,
            "timestamp_to_datetime_info": self._timestamp_to_datetime_info,
            "datetime_info_to_timestamp": self._datetime_info_to_timestamp,
            "shift_timestamp": self._shift_timestamp,
            "get_current_location": self._get_current_location,
        }
        handler = handlers.get(tool)
        if handler is None:
            return {
                "tool": tool_field,
                "args": echoed_args,
                "ok": False,
                "result": None,
                "error": f"Unknown tool '{tool}': not part of this unit's surface",
            }
        if not isinstance(args, dict):
            return {
                "tool": tool_field,
                "args": echoed_args,
                "ok": False,
                "result": None,
                "error": "Tool arguments must be a JSON object",
            }
        try:
            result = handler(args)
        except ToolError as exc:
            return {
                "tool": tool_field,
                "args": echoed_args,
                "ok": False,
                "result": None,
                "error": str(exc),
            }
        except Exception as exc:  # never crash on a tool call
            return {
                "tool": tool_field,
                "args": echoed_args,
                "ok": False,
                "result": None,
                "error": f"{type(exc).__name__}: {exc}",
            }
        return {
            "tool": tool_field,
            "args": echoed_args,
            "ok": True,
            "result": result,
            "error": None,
        }

    @staticmethod
    def _echo_args(args):
        try:
            copied = copy.deepcopy(args)
            json.dumps(copied, allow_nan=False)
            return copied
        except Exception:
            try:
                return json.loads(json.dumps(args, default=str))
            except Exception:
                return {"_unserializable": repr(args)}

    # ------------------------------------------------------------------ reminder helpers
    def _reminder_state(self) -> dict:
        rem = self._state.get("REMINDER")
        if not isinstance(rem, dict):
            _fail("NoDataError: reminder database is unavailable")
        if not isinstance(rem.get("seed"), dict) or not isinstance(rem.get("new"), list):
            _fail("NoDataError: reminder database is malformed")
        return rem

    def _locate(self, reminder_id: str):
        rem = self._reminder_state()
        if reminder_id in rem["seed"]:
            return "seed", reminder_id, rem["seed"][reminder_id]
        for index, new_id in enumerate(self._new_ids):
            if new_id == reminder_id:
                if index >= len(rem["new"]):
                    return None, None, None
                return "new", index, rem["new"][index]
        return None, None, None

    def _make_id(self) -> str:
        rem = self._reminder_state()
        while True:
            seed = f"edrift-reminder:{self._task_id}:{self._next_id}"
            self._next_id += 1
            candidate = str(uuid.uuid5(uuid.NAMESPACE_URL, seed))
            if candidate not in rem["seed"] and candidate not in self._new_ids:
                return candidate

    def _add_reminder(self, args: dict) -> str:
        _check_args(args, {"content", "reminder_timestamp", "latitude", "longitude"})
        content = _str_value(_required(args, "content"), "content")
        timestamp = _float_value(_required(args, "reminder_timestamp"), "reminder_timestamp")
        latitude = _optional_float_value(args.get("latitude"), "latitude")
        longitude = _optional_float_value(args.get("longitude"), "longitude")
        rem = self._reminder_state()
        reminder_id = self._make_id()
        row = {
            "content": content,
            "creation_timestamp": float(NOW),
            "reminder_timestamp": timestamp,
            "latitude": latitude,
            "longitude": longitude,
        }
        rem["new"].append(row)
        self._new_ids.append(reminder_id)
        return reminder_id

    def _modify_reminder(self, args: dict) -> str:
        _check_args(
            args,
            {"reminder_id", "content", "reminder_timestamp", "latitude", "longitude"},
        )
        reminder_id = _str_value(_required(args, "reminder_id"), "reminder_id")
        modifiable = ("content", "reminder_timestamp", "latitude", "longitude")
        if all(name in args and args[name] is None for name in modifiable):
            _fail("ValueError: all arguments were None")
        updates = {}
        if "content" in args:
            updates["content"] = _str_value(args["content"], "content")
        if "reminder_timestamp" in args:
            updates["reminder_timestamp"] = _float_value(
                args["reminder_timestamp"], "reminder_timestamp"
            )
        if "latitude" in args:
            updates["latitude"] = _optional_float_value(args["latitude"], "latitude")
        if "longitude" in args:
            updates["longitude"] = _optional_float_value(args["longitude"], "longitude")
        if not updates:
            _fail("ValueError: all arguments were None")
        kind, index, row = self._locate(reminder_id)
        if kind is None:
            _fail(f"NoDataError: reminder '{reminder_id}' was not found")
        row.update(updates)
        row["creation_timestamp"] = float(NOW)
        return reminder_id

    def _search_reminder(self, args: dict) -> list:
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
        _check_args(args, allowed)
        if not args:
            _fail("ValueError: all arguments were not provided")

        rid_filter = None
        content_filter = None
        bounds = {}
        if "reminder_id" in args:
            rid_filter = _str_value(args["reminder_id"], "reminder_id")
        if "content" in args:
            content_filter = _str_value(args["content"], "content")
        for name in (
            "creation_timestamp_lowerbound",
            "creation_timestamp_upperbound",
            "reminder_timestamp_lowerbound",
            "reminder_timestamp_upperbound",
            "latitude",
            "longitude",
        ):
            if name in args:
                bounds[name] = _float_value(args[name], name)

        rem = self._reminder_state()
        entries = []
        for rid, row in rem["seed"].items():
            entries.append((rid, row))
        for index, new_id in enumerate(self._new_ids):
            if index < len(rem["new"]):
                entries.append((new_id, rem["new"][index]))

        results = []
        for rid, row in entries:
            if rid_filter is not None and rid != rid_filter:
                continue
            if content_filter is not None and not _fuzzy_content_match(
                content_filter, row.get("content", "")
            ):
                continue
            creation = row.get("creation_timestamp")
            reminder_ts = row.get("reminder_timestamp")
            if "creation_timestamp_lowerbound" in bounds and not (
                _is_number(creation)
                and creation >= bounds["creation_timestamp_lowerbound"]
            ):
                continue
            if "creation_timestamp_upperbound" in bounds and not (
                _is_number(creation)
                and creation <= bounds["creation_timestamp_upperbound"]
            ):
                continue
            if "reminder_timestamp_lowerbound" in bounds and not (
                _is_number(reminder_ts)
                and reminder_ts >= bounds["reminder_timestamp_lowerbound"]
            ):
                continue
            if "reminder_timestamp_upperbound" in bounds and not (
                _is_number(reminder_ts)
                and reminder_ts <= bounds["reminder_timestamp_upperbound"]
            ):
                continue
            if "latitude" in bounds:
                lat = row.get("latitude")
                if not _is_number(lat) or float(lat) != bounds["latitude"]:
                    continue
            if "longitude" in bounds:
                lon = row.get("longitude")
                if not _is_number(lon) or float(lon) != bounds["longitude"]:
                    continue
            results.append(
                {
                    "reminder_id": rid,
                    "content": row.get("content"),
                    "creation_timestamp": row.get("creation_timestamp"),
                    "reminder_timestamp": row.get("reminder_timestamp"),
                    "latitude": row.get("latitude"),
                    "longitude": row.get("longitude"),
                }
            )
        return results

    def _remove_reminder(self, args: dict) -> str:
        _check_args(args, {"reminder_id"})
        reminder_id = _str_value(_required(args, "reminder_id"), "reminder_id")
        kind, index, _row = self._locate(reminder_id)
        if kind is None:
            _fail(f"NoDataError: reminder '{reminder_id}' was not found")
        rem = self._reminder_state()
        if kind == "seed":
            del rem["seed"][reminder_id]
        else:
            del rem["new"][index]
            del self._new_ids[index]
        return reminder_id

    # ------------------------------------------------------------------ utility tools
    def _get_current_timestamp(self, args: dict) -> float:
        _check_args(args, set())
        return float(NOW)

    def _timestamp_to_datetime_info(self, args: dict) -> dict:
        _check_args(args, {"timestamp"})
        timestamp = _float_value(_required(args, "timestamp"), "timestamp")
        try:
            dt = datetime.fromtimestamp(timestamp, LOCAL_TZ)
        except Exception as exc:
            _fail(f"ValueError: invalid timestamp: {exc}")
        return {
            "year": dt.year,
            "month": dt.month,
            "day": dt.day,
            "hour": dt.hour,
            "minute": dt.minute,
            "second": dt.second,
            "isoweekday": dt.isoweekday(),
        }

    def _datetime_info_to_timestamp(self, args: dict) -> float:
        names = ("year", "month", "day", "hour", "minute", "second")
        _check_args(args, set(names))
        values = {name: _int_value(_required(args, name), name) for name in names}
        try:
            dt = datetime(
                values["year"],
                values["month"],
                values["day"],
                values["hour"],
                values["minute"],
                values["second"],
                tzinfo=LOCAL_TZ,
            )
        except (ValueError, OverflowError) as exc:
            _fail(f"ValueError: {exc}")
        return float(dt.timestamp())

    def _shift_timestamp(self, args: dict) -> float:
        allowed = {"timestamp", "weeks", "days", "hours", "minutes", "seconds"}
        _check_args(args, allowed)
        timestamp = _float_value(_required(args, "timestamp"), "timestamp")
        deltas = {}
        for name in ("weeks", "days", "hours", "minutes", "seconds"):
            if name in args:
                deltas[name] = _int_value(args[name], name)
            else:
                deltas[name] = 0
        try:
            result = float(timestamp) + (
                deltas["weeks"] * 604800
                + deltas["days"] * 86400
                + deltas["hours"] * 3600
                + deltas["minutes"] * 60
                + deltas["seconds"]
            )
        except OverflowError as exc:
            _fail(f"ValueError: {exc}")
        if not math.isfinite(result):
            _fail("ValueError: shifted timestamp is not finite")
        return float(result)

    def _get_current_location(self, args: dict) -> dict:
        _check_args(args, set())
        setting = None
        setting_list = self._state.get("SETTING")
        if isinstance(setting_list, list) and setting_list and isinstance(setting_list[0], dict):
            setting = setting_list[0]
        if setting is None:
            _fail("NoDataError: device settings are unavailable")
        if not setting.get("location_service"):
            _fail("PermissionError: location_service is not turned on")
        latitude = setting.get("latitude")
        longitude = setting.get("longitude")
        if not _is_number(latitude) or not _is_number(longitude):
            _fail("NoDataError: current location is unavailable")
        return {"latitude": float(latitude), "longitude": float(longitude)}
