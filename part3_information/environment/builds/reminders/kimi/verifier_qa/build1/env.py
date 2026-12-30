"""Deterministic reminder-tool simulator for the 23 evaluation tasks."""

from __future__ import annotations

import copy
import difflib
import json
import math
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
import uuid


NOW = 1778862600.0
_DEFAULT_PRE_STATES = "<data>/pre_states"
_UTC = timezone.utc


def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _integer(value):
    return isinstance(value, int) and not isinstance(value, bool)


def _safe_json(value, depth=0):
    if value is None or isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else str(value)
    if depth >= 20:
        return "<maximum depth>"
    if isinstance(value, list):
        return [_safe_json(item, depth + 1) for item in value]
    if isinstance(value, tuple):
        return [_safe_json(item, depth + 1) for item in value]
    if isinstance(value, dict):
        return {str(key): _safe_json(item, depth + 1) for key, item in value.items()}
    return f"<{type(value).__name__}>"


def _nth_weekday(year, month, weekday, occurrence):
    day = datetime(year, month, 1)
    day += timedelta(days=(weekday - day.weekday()) % 7 + 7 * (occurrence - 1))
    return day


def _last_weekday(year, month, weekday):
    if month == 12:
        day = datetime(year, 12, 31)
    else:
        day = datetime(year, month + 1, 1) - timedelta(days=1)
    return day - timedelta(days=(day.weekday() - weekday) % 7)


def _dst_bounds_utc(year):
    if year >= 2007:
        start = _nth_weekday(year, 3, 6, 2)
        end = _nth_weekday(year, 11, 6, 1)
    elif year >= 1987:
        start = _nth_weekday(year, 4, 6, 1)
        end = _last_weekday(year, 10, 6)
    else:
        return None
    return (
        start.replace(hour=10, tzinfo=_UTC),
        end.replace(hour=9, tzinfo=_UTC),
    )


def _pacific_offset(utc_value):
    bounds = _dst_bounds_utc(utc_value.year)
    if bounds is not None and bounds[0] <= utc_value < bounds[1]:
        return -7
    return -8


def _from_pacific_timestamp(timestamp):
    utc_value = datetime.fromtimestamp(timestamp, _UTC)
    offset = _pacific_offset(utc_value)
    return utc_value + timedelta(hours=offset)


def _pacific_timestamp(year, month, day, hour, minute, second):
    local = datetime(year, month, day, hour, minute, second)
    for offset in (-7, -8):
        candidate = (local - timedelta(hours=offset)).replace(tzinfo=_UTC)
        if _pacific_offset(candidate) == offset:
            return float(candidate.timestamp())
    candidate = (local - timedelta(hours=-8)).replace(tzinfo=_UTC)
    return float(candidate.timestamp())


class Env:
    def __init__(self):
        self._state = {}
        self._task_id = None
        self._new_ids = []
        self._id_counter = 0

    def reset(self, task_id: str) -> None:
        pre_states = Path(os.environ.get("EDRIFT_PRE_STATES", _DEFAULT_PRE_STATES))
        with (pre_states.parent / "pre_state_index.json").open("r", encoding="utf-8") as handle:
            index = json.load(handle)
        if task_id not in index:
            raise ValueError(f"Unknown task_id {task_id!r}")
        state_path = pre_states.parent / index[task_id]
        with state_path.open("r", encoding="utf-8") as handle:
            loaded = json.load(handle)
        self._state = copy.deepcopy(loaded)
        self._task_id = task_id
        self._new_ids = []
        self._id_counter = 0
        reminders = self._state.get("REMINDER", {})
        new_rows = reminders.get("new", []) if isinstance(reminders, dict) else []
        if isinstance(new_rows, list):
            self._new_ids = [self._generate_id() for _ in new_rows]

    def state(self) -> dict:
        return copy.deepcopy(self._state)

    def _generate_id(self):
        while True:
            self._id_counter += 1
            value = str(uuid.uuid5(uuid.NAMESPACE_URL, f"edrift:{self._task_id}:{self._id_counter}"))
            seed = self._state.get("REMINDER", {}).get("seed", {})
            if value not in seed and value not in self._new_ids:
                return value

    def _error(self, tool, args, message):
        return {"tool": _safe_json(tool), "args": _safe_json(args), "ok": False, "result": None, "error": message}

    def _success(self, tool, args, result):
        return {"tool": _safe_json(tool), "args": _safe_json(args), "ok": True, "result": _safe_json(result), "error": None}

    def call(self, tool: str, args: dict) -> dict:
        try:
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
            if not isinstance(tool, str) or tool not in handlers:
                return self._error(tool, args, f"Unknown tool {tool!r}: not part of this unit's surface")
            if not isinstance(args, dict) or any(not isinstance(key, str) for key in args):
                return self._error(tool, args, "TypeError: tool arguments must be a string-keyed dictionary")
            result = handlers[tool](args)
            return self._success(tool, args, result)
        except Exception as exc:
            name = type(exc).__name__
            return self._error(tool, args, f"{name}: {exc}")

    @staticmethod
    def _validate_keys(args, allowed, required=()):
        unknown = set(args) - set(allowed)
        if unknown:
            raise ValueError(f"Unexpected argument(s): {', '.join(sorted(unknown))}")
        missing = [key for key in required if key not in args]
        if missing:
            raise ValueError(f"Missing required argument(s): {', '.join(missing)}")

    @staticmethod
    def _float_arg(value, name):
        if not _number(value):
            raise TypeError(f"{name} must be a finite float")
        return float(value)

    def _tables(self):
        reminder = self._state["REMINDER"]
        seed = reminder["seed"]
        new = reminder["new"]
        if not isinstance(seed, dict) or not isinstance(new, list) or len(new) != len(self._new_ids):
            raise ValueError("Reminder state is malformed")
        return seed, new

    def _add_reminder(self, args):
        allowed = ("content", "reminder_timestamp", "latitude", "longitude")
        self._validate_keys(args, allowed, ("content", "reminder_timestamp"))
        if not isinstance(args["content"], str):
            raise TypeError("content must be a string")
        timestamp = self._float_arg(args["reminder_timestamp"], "reminder_timestamp")
        latitude = args.get("latitude")
        longitude = args.get("longitude")
        if latitude is not None:
            latitude = self._float_arg(latitude, "latitude")
        if longitude is not None:
            longitude = self._float_arg(longitude, "longitude")
        _, new = self._tables()
        reminder_id = self._generate_id()
        new.append({
            "content": args["content"],
            "creation_timestamp": NOW,
            "reminder_timestamp": timestamp,
            "latitude": latitude,
            "longitude": longitude,
        })
        self._new_ids.append(reminder_id)
        return reminder_id

    def _find_reminder(self, reminder_id):
        seed, new = self._tables()
        matches = []
        if reminder_id in seed:
            matches.append(("seed", reminder_id, seed[reminder_id]))
        for index, new_id in enumerate(self._new_ids):
            if new_id == reminder_id:
                matches.append(("new", index, new[index]))
        if not matches:
            raise LookupError(f"NoDataError: reminder_id {reminder_id!r} was not found")
        if len(matches) > 1:
            raise ValueError(f"DuplicateError: multiple entries have reminder_id {reminder_id!r}")
        return matches[0]

    def _modify_reminder(self, args):
        allowed = ("reminder_id", "content", "reminder_timestamp", "latitude", "longitude")
        self._validate_keys(args, allowed, ("reminder_id",))
        if not isinstance(args["reminder_id"], str):
            raise TypeError("reminder_id must be a string")
        optional = set(args) - {"reminder_id"}
        if not optional:
            raise ValueError("At least one field to modify must be provided")
        if "content" in args and not isinstance(args["content"], str):
            raise TypeError("content must be a string or omitted")
        values = {}
        if "reminder_timestamp" in args:
            values["reminder_timestamp"] = self._float_arg(args["reminder_timestamp"], "reminder_timestamp")
        for name in ("latitude", "longitude"):
            if name in args:
                values[name] = None if args[name] is None else self._float_arg(args[name], name)
        _, _, row = self._find_reminder(args["reminder_id"])
        if "content" in args:
            values["content"] = args["content"]
        row.update(values)
        row["creation_timestamp"] = NOW
        return {}

    @staticmethod
    def _fuzzy_content(query, content):
        query_folded = query.casefold()
        content_folded = content.casefold()
        if query_folded in content_folded:
            return True
        if not query_folded:
            return True
        length = len(query_folded)
        best = difflib.SequenceMatcher(None, query_folded, content_folded).ratio()
        for start in range(max(0, len(content_folded) - length + 1)):
            window = content_folded[start:start + length]
            best = max(best, difflib.SequenceMatcher(None, query_folded, window).ratio())
        return best >= 0.8

    def _search_reminder(self, args):
        allowed = (
            "reminder_id", "content", "creation_timestamp_lowerbound",
            "creation_timestamp_upperbound", "reminder_timestamp_lowerbound",
            "reminder_timestamp_upperbound", "latitude", "longitude",
        )
        self._validate_keys(args, allowed)
        if not args:
            raise ValueError("At least one search criterion must be provided")
        if "reminder_id" in args and not isinstance(args["reminder_id"], str):
            raise TypeError("reminder_id must be a string")
        if "content" in args and not isinstance(args["content"], str):
            raise TypeError("content must be a string")
        for name in allowed[2:]:
            if name in args:
                self._float_arg(args[name], name)
        seed, new = self._tables()
        entries = [(reminder_id, row) for reminder_id, row in seed.items()]
        entries.extend(zip(self._new_ids, new))
        results = []
        for reminder_id, row in entries:
            if "reminder_id" in args and reminder_id != args["reminder_id"]:
                continue
            if "content" in args and not self._fuzzy_content(args["content"], row["content"]):
                continue
            failed = False
            for field, prefix in (("creation_timestamp", "creation_timestamp"), ("reminder_timestamp", "reminder_timestamp")):
                lower = args.get(prefix + "_lowerbound")
                upper = args.get(prefix + "_upperbound")
                if lower is not None and row[field] < lower:
                    failed = True
                if upper is not None and row[field] > upper:
                    failed = True
            for name in ("latitude", "longitude"):
                if name in args and row[name] != args[name]:
                    failed = True
            if not failed:
                results.append({"reminder_id": reminder_id, **copy.deepcopy(row)})
        return results

    def _remove_reminder(self, args):
        self._validate_keys(args, ("reminder_id",), ("reminder_id",))
        if not isinstance(args["reminder_id"], str):
            raise TypeError("reminder_id must be a string")
        kind, key, _ = self._find_reminder(args["reminder_id"])
        seed, new = self._tables()
        if kind == "seed":
            del seed[key]
        else:
            del new[key]
            del self._new_ids[key]
        return args["reminder_id"]

    def _get_current_timestamp(self, args):
        self._validate_keys(args, ())
        return NOW

    def _timestamp_to_datetime_info(self, args):
        self._validate_keys(args, ("timestamp",), ("timestamp",))
        timestamp = self._float_arg(args["timestamp"], "timestamp")
        value = _from_pacific_timestamp(timestamp)
        return {
            "year": value.year,
            "month": value.month,
            "day": value.day,
            "hour": value.hour,
            "minute": value.minute,
            "second": value.second,
            "isoweekday": value.isoweekday(),
        }

    def _datetime_info_to_timestamp(self, args):
        fields = ("year", "month", "day", "hour", "minute", "second")
        self._validate_keys(args, fields, fields)
        for field in fields:
            if not _integer(args[field]):
                raise TypeError(f"{field} must be an integer")
        return _pacific_timestamp(*(args[field] for field in fields))

    def _shift_timestamp(self, args):
        fields = ("weeks", "days", "hours", "minutes", "seconds")
        self._validate_keys(args, ("timestamp",) + fields, ("timestamp",))
        timestamp = self._float_arg(args["timestamp"], "timestamp")
        for field in fields:
            if not _integer(args.get(field, 0)):
                raise TypeError(f"{field} must be an integer")
        delta = sum(args.get(field, 0) * multiplier for field, multiplier in zip(fields, (604800, 86400, 3600, 60, 1)))
        result = timestamp + delta
        if not math.isfinite(result):
            raise ValueError("Shifted timestamp is not finite")
        return float(result)

    def _get_current_location(self, args):
        self._validate_keys(args, ())
        settings = self._state.get("SETTING")
        if not isinstance(settings, list) or not settings or not isinstance(settings[0], dict):
            raise LookupError("NoDataError: device settings are unavailable")
        setting = settings[0]
        if setting.get("location_service") is not True:
            raise PermissionError("PermissionError: location_service is not turned on")
        if "latitude" not in setting or "longitude" not in setting:
            raise LookupError("NoDataError: current location is unavailable")
        return {
            "latitude": self._float_arg(setting["latitude"], "latitude"),
            "longitude": self._float_arg(setting["longitude"], "longitude"),
        }
