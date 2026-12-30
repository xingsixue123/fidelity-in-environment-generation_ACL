"""Deterministic reminder-app environment for the 23 supplied tasks."""

from __future__ import annotations

import copy
import difflib
import hashlib
import json
import math
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo


_DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)
_NOW = 1778862600.0
_TZ = ZoneInfo("America/Los_Angeles")
_UTC7 = timezone(timedelta(hours=-7))
_TASK_IDS = frozenset(
    {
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
    }
)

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
    "add_reminder": {"content", "reminder_timestamp"},
    "modify_reminder": {"reminder_id"},
    "search_reminder": set(),
    "remove_reminder": {"reminder_id"},
    "get_current_timestamp": set(),
    "timestamp_to_datetime_info": {"timestamp"},
    "datetime_info_to_timestamp": {
        "year",
        "month",
        "day",
        "hour",
        "minute",
        "second",
    },
    "shift_timestamp": {"timestamp"},
    "get_current_location": set(),
}


def _number(value: object, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"{name} must be a float")
    value = float(value)
    if not math.isfinite(value):
        raise ValueError(f"{name} must be finite")
    return value


def _integer(value: object, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be an int")
    return value


def _validate(tool: str, args: dict) -> None:
    schema = _SCHEMAS[tool]
    unknown = sorted(set(args) - set(schema))
    if unknown:
        raise ValueError(f"Unexpected argument(s): {', '.join(unknown)}")
    missing = sorted(_REQUIRED[tool] - set(args))
    if missing:
        raise ValueError(f"Missing required argument(s): {', '.join(missing)}")
    for name, value in args.items():
        kind = schema[name]
        if kind == "str":
            if not isinstance(value, str):
                raise TypeError(f"{name} must be a string")
        elif kind == "float":
            _number(value, name)
        elif kind == "int":
            _integer(value, name)
        elif kind == "optional_float" and value is not None:
            _number(value, name)


def _normal_text(value: str) -> str:
    return " ".join(value.casefold().replace("_", " ").split())


def _fuzzy_match(query: str, content: str) -> bool:
    """Case-insensitive phrase, token, and typo-tolerant matching."""

    query_norm = _normal_text(query)
    content_norm = _normal_text(content)
    if not query_norm:
        return not content_norm
    if query_norm in content_norm or (content_norm and content_norm in query_norm):
        return True
    query_tokens = query_norm.split()
    content_tokens = content_norm.split()
    if query_tokens and all(
        any(
            difflib.SequenceMatcher(None, token, candidate).ratio() >= 0.80
            for candidate in content_tokens
        )
        for token in query_tokens
    ):
        return True
    return difflib.SequenceMatcher(None, query_norm, content_norm).ratio() >= 0.60


class Env:
    def __init__(self) -> None:
        self._state: dict | None = None
        self._serial = 0

    def reset(self, task_id: str) -> None:
        if task_id not in _TASK_IDS:
            raise ValueError(f"Unknown task_id: {task_id!r}")
        root = Path(os.environ.get("EDRIFT_PRE_STATES", _DEFAULT_PRE_STATES))
        with (root.parent / "pre_state_index.json").open(
            "r", encoding="utf-8"
        ) as handle:
            index = json.load(handle)
        relative_path = index[task_id]
        state_path = root.parent / relative_path
        with state_path.open("r", encoding="utf-8") as handle:
            self._state = json.load(handle)
        self._serial = 0

    def state(self) -> dict:
        return copy.deepcopy(self._state) if self._state is not None else {}

    def call(self, tool: str, args: dict) -> dict:
        try:
            trace_args = copy.deepcopy(args)
            json.dumps(trace_args, allow_nan=False)
        except Exception:
            trace_args = repr(args)
        response = {
            "tool": tool,
            "args": trace_args,
            "ok": False,
            "result": None,
            "error": None,
        }
        try:
            if self._state is None:
                raise RuntimeError("Environment has not been reset")
            if not isinstance(tool, str) or tool not in _SCHEMAS:
                raise ValueError(f"Unknown tool {tool!r}: not part of this unit's surface")
            if not isinstance(args, dict):
                raise TypeError("args must be a dictionary")
            _validate(tool, args)
            handler = getattr(self, f"_call_{tool}")
            result = handler(args)
            json.dumps(result, allow_nan=False)
            response["ok"] = True
            response["result"] = result
        except Exception as exc:
            response["error"] = f"{type(exc).__name__}: {exc}"
        return response

    def _rows(self):
        reminder = self._state["REMINDER"]
        seed = reminder.setdefault("seed", {})
        new = reminder.setdefault("new", [])
        for key, row in seed.items():
            yield seed, key, key, row
        for index, row in enumerate(new):
            yield new, index, row.get("reminder_id"), row

    @staticmethod
    def _public_row(reminder_id: str, row: dict) -> dict:
        return {
            "reminder_id": reminder_id,
            "content": row.get("content"),
            "creation_timestamp": row.get("creation_timestamp"),
            "reminder_timestamp": row.get("reminder_timestamp"),
            "latitude": row.get("latitude"),
            "longitude": row.get("longitude"),
        }

    def _new_id(self, content: str, timestamp: float) -> str:
        existing = {reminder_id for _, _, reminder_id, _ in self._rows()}
        while True:
            self._serial += 1
            digest = hashlib.sha256(
                f"{_NOW}:{self._serial}:{content}:{timestamp}".encode("utf-8")
            ).hexdigest()
            raw = bytearray.fromhex(digest[:32])
            raw[6] = (raw[6] & 0x0F) | 0x50
            raw[8] = (raw[8] & 0x3F) | 0x80
            hex_id = bytes(raw).hex()
            reminder_id = (
                f"{hex_id[:8]}-{hex_id[8:12]}-{hex_id[12:16]}-"
                f"{hex_id[16:20]}-{hex_id[20:]}"
            )
            if reminder_id not in existing:
                return reminder_id

    def _call_add_reminder(self, args: dict) -> str:
        timestamp = _number(args["reminder_timestamp"], "reminder_timestamp")
        latitude = args.get("latitude")
        longitude = args.get("longitude")
        if latitude is not None:
            latitude = _number(latitude, "latitude")
        if longitude is not None:
            longitude = _number(longitude, "longitude")
        content = args["content"]
        reminder_id = self._new_id(content, timestamp)
        self._state["REMINDER"].setdefault("new", []).append(
            {
                "reminder_id": reminder_id,
                "content": content,
                "creation_timestamp": _NOW,
                "reminder_timestamp": timestamp,
                "latitude": latitude,
                "longitude": longitude,
            }
        )
        return reminder_id

    def _call_modify_reminder(self, args: dict) -> str:
        updates = set(args) - {"reminder_id"}
        if not updates:
            raise ValueError("At least one field to modify must be provided")
        reminder_id = args["reminder_id"]
        matches = [row for row in self._rows() if row[2] == reminder_id]
        if not matches:
            raise LookupError(f"No reminder found with id {reminder_id!r}")
        if len(matches) > 1:
            raise ValueError(f"Multiple reminders found with id {reminder_id!r}")
        row = matches[0][3]
        for name in updates:
            value = args[name]
            if name in {"reminder_timestamp", "latitude", "longitude"} and value is not None:
                value = _number(value, name)
            row[name] = value
        row["creation_timestamp"] = _NOW
        return reminder_id

    def _call_search_reminder(self, args: dict) -> list:
        if not args:
            raise ValueError("At least one search criterion must be provided")
        matches = []
        for _, _, reminder_id, row in self._rows():
            public = self._public_row(reminder_id, row)
            matched = True
            for name, criterion in args.items():
                if name == "content":
                    matched = _fuzzy_match(criterion, public["content"] or "")
                elif name == "reminder_id":
                    matched = public["reminder_id"] == criterion
                elif name.endswith("_lowerbound"):
                    field = name[: -len("_lowerbound")]
                    value = public[field]
                    matched = value is not None and value >= _number(criterion, name)
                elif name.endswith("_upperbound"):
                    field = name[: -len("_upperbound")]
                    value = public[field]
                    matched = value is not None and value <= _number(criterion, name)
                else:
                    matched = public[name] == criterion
                if not matched:
                    break
            if matched:
                matches.append(public)
        return matches

    def _call_remove_reminder(self, args: dict) -> str:
        reminder_id = args["reminder_id"]
        matches = [row for row in self._rows() if row[2] == reminder_id]
        if not matches:
            raise LookupError(f"No reminder found with id {reminder_id!r}")
        if len(matches) > 1:
            raise ValueError(f"Multiple reminders found with id {reminder_id!r}")
        container, key, _, _ = matches[0]
        if isinstance(container, list):
            del container[key]
        else:
            del container[key]
        return reminder_id

    def _call_get_current_timestamp(self, args: dict) -> float:
        return _NOW

    def _call_timestamp_to_datetime_info(self, args: dict) -> dict:
        timestamp = _number(args["timestamp"], "timestamp")
        try:
            value = datetime.fromtimestamp(timestamp, _TZ)
        except (OverflowError, OSError, ValueError):
            value = datetime.fromtimestamp(timestamp, _UTC7)
        return {
            "year": value.year,
            "month": value.month,
            "day": value.day,
            "hour": value.hour,
            "minute": value.minute,
            "second": value.second,
            "isoweekday": value.isoweekday(),
        }

    def _call_datetime_info_to_timestamp(self, args: dict) -> float:
        fields = {
            name: _integer(args[name], name)
            for name in ("year", "month", "day", "hour", "minute", "second")
        }
        return datetime(**fields, tzinfo=_TZ).timestamp()

    def _call_shift_timestamp(self, args: dict) -> float:
        result = _number(args["timestamp"], "timestamp")
        for name, width in (
            ("weeks", 604800),
            ("days", 86400),
            ("hours", 3600),
            ("minutes", 60),
            ("seconds", 1),
        ):
            result += _integer(args.get(name, 0), name) * width
        if not math.isfinite(result):
            raise ValueError("Shifted timestamp must be finite")
        return float(result)

    def _call_get_current_location(self, args: dict) -> dict:
        settings = self._state.get("SETTING") or []
        if not settings or not settings[0].get("location_service"):
            raise PermissionError("Location service is not turned on")
        setting = settings[0]
        if setting.get("latitude") is None or setting.get("longitude") is None:
            raise LookupError("Current location is unavailable")
        return {
            "latitude": setting["latitude"],
            "longitude": setting["longitude"],
        }
