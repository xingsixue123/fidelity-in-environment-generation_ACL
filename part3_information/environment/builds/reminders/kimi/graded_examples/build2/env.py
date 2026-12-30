from __future__ import annotations

import copy
import difflib
import json
import math
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
import uuid


DEFAULT_PRE_STATES = "<data>/pre_states"
UTC = timezone.utc


def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _is_integer(value):
    return isinstance(value, int) and not isinstance(value, bool)


def _nth_weekday(year, month, weekday, occurrence):
    day = datetime(year, month, 1)
    day += timedelta(days=(weekday - day.weekday()) % 7 + 7 * (occurrence - 1))
    return day


def _utc_offset(timestamp):
    utc_time = datetime.fromtimestamp(timestamp, UTC).replace(tzinfo=None)
    year = utc_time.year
    dst_start = _nth_weekday(year, 3, 6, 2).replace(hour=10)
    dst_end = _nth_weekday(year, 11, 6, 1).replace(hour=9)
    return timedelta(hours=-7 if dst_start <= utc_time < dst_end else -8)


def _local_to_timestamp(year, month, day, hour, minute, second):
    local = datetime(year, month, day, hour, minute, second)
    dst_start = _nth_weekday(year, 3, 6, 2).replace(hour=2)
    spring_gap_end = dst_start + timedelta(hours=1)
    dst_end = _nth_weekday(year, 11, 6, 1).replace(hour=2)
    is_dst = spring_gap_end <= local < dst_end
    offset = timedelta(hours=-7 if is_dst else -8)
    return (local.replace(tzinfo=timezone(offset))).timestamp()


class Env:
    def __init__(self):
        self._state = None
        self._new_ids = []
        self._id_counter = 0
        self._now = 1778862600.0

    def reset(self, task_id: str) -> None:
        directory = Path(os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES))
        index_path = directory.parent / "pre_state_index.json"
        if not index_path.is_file():
            index_path = directory / "pre_state_index.json"
        with index_path.open("r", encoding="utf-8") as handle:
            index = json.load(handle)
        if task_id not in index:
            raise ValueError(f"Unknown task_id {task_id!r}")
        relative_path = Path(index[task_id])
        state_path = relative_path if relative_path.is_absolute() else directory.parent / relative_path
        with state_path.open("r", encoding="utf-8") as handle:
            self._state = json.load(handle)
        reminder = self._state.get("REMINDER", {})
        self._new_ids = [self._next_id() for _ in reminder.get("new", [])]
        self._id_counter = len(self._new_ids)
        timestamps = [
            row.get("creation_timestamp")
            for row in self._state.get("MESSAGING", [])
            if isinstance(row, dict) and _is_number(row.get("creation_timestamp"))
        ]
        self._now = float(math.ceil(max(timestamps) / 300) * 300) if timestamps else 1778862600.0

    def state(self) -> dict:
        return copy.deepcopy(self._state) if self._state is not None else {}

    def call(self, tool: str, args: dict) -> dict:
        response = {"tool": tool, "args": args, "ok": False, "result": None, "error": None}
        try:
            if self._state is None:
                raise ValueError("Environment has not been reset")
            if not isinstance(args, dict):
                raise TypeError("Tool arguments must be a dictionary")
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
            if tool not in handlers:
                raise ValueError(f"Unknown tool {tool!r}: not part of this unit's surface")
            response["result"] = handlers[tool](args)
            response["ok"] = True
        except Exception as error:
            response["error"] = f"{type(error).__name__}: {error}"
        return response

    def _validate(self, args, schema, required=()):
        unknown = set(args) - set(schema)
        if unknown:
            raise TypeError(f"Unexpected argument(s): {', '.join(sorted(map(str, unknown)))}")
        missing = [name for name in required if name not in args]
        if missing:
            raise TypeError(f"Missing required argument(s): {', '.join(missing)}")
        for name, value in args.items():
            kind = schema[name]
            valid = {
                "str": isinstance(value, str),
                "float": _is_number(value),
                "int": _is_integer(value),
                "optional_float": value is None or _is_number(value),
            }[kind]
            if not valid:
                raise TypeError(f"Argument {name!r} has an invalid type or non-finite value")
        for name, lower, upper in (("latitude", -90, 90), ("longitude", -180, 180)):
            if name in args and args[name] is not None and not lower <= args[name] <= upper:
                raise ValueError(f"Argument {name!r} must be between {lower} and {upper}")

    def _next_id(self):
        fixed = ("fdb4adbf-d940-4a95-9207-2b61e69b5d52", "bf77fb94-494c-4111-bd66-71c022d9761f")
        if self._id_counter < len(fixed):
            value = fixed[self._id_counter]
        else:
            value = str(uuid.uuid5(uuid.NAMESPACE_URL, f"edrift-reminder-{self._id_counter}"))
        self._id_counter += 1
        return value

    def _reminder(self):
        reminder = self._state.get("REMINDER")
        if not isinstance(reminder, dict) or not isinstance(reminder.get("seed"), dict) or not isinstance(reminder.get("new"), list):
            raise ValueError("Reminder data is missing or malformed")
        return reminder

    def _rows(self):
        reminder = self._reminder()
        rows = []
        for reminder_id, data in reminder["seed"].items():
            row = dict(data)
            row["reminder_id"] = reminder_id
            rows.append(row)
        for index, data in enumerate(reminder["new"]):
            row = dict(data)
            row["reminder_id"] = self._new_ids[index]
            rows.append(row)
        return rows

    def _add_reminder(self, args):
        schema = {"content": "str", "reminder_timestamp": "float", "latitude": "optional_float", "longitude": "optional_float"}
        self._validate(args, schema, ("content", "reminder_timestamp"))
        row = {
            "content": args["content"],
            "creation_timestamp": self._now,
            "reminder_timestamp": float(args["reminder_timestamp"]),
            "latitude": args.get("latitude"),
            "longitude": args.get("longitude"),
        }
        self._reminder()["new"].insert(0, row)
        reminder_id = self._next_id()
        self._new_ids.insert(0, reminder_id)
        return reminder_id

    def _locate(self, reminder_id):
        reminder = self._reminder()
        seed_matches = [key for key in reminder["seed"] if key == reminder_id]
        new_matches = [index for index, value in enumerate(self._new_ids) if value == reminder_id]
        if len(seed_matches) + len(new_matches) > 1:
            raise LookupError(f"DuplicateError: Multiple reminders have id {reminder_id!r}")
        if not seed_matches and not new_matches:
            raise LookupError(f"NoDataError: Reminder {reminder_id!r} was not found")
        return seed_matches[0] if seed_matches else new_matches[0]

    def _modify_reminder(self, args):
        schema = {
            "reminder_id": "str", "content": "str", "reminder_timestamp": "float",
            "latitude": "optional_float", "longitude": "optional_float",
        }
        self._validate(args, schema, ("reminder_id",))
        updates = {key: args[key] for key in schema if key != "reminder_id" and key in args}
        if not updates:
            raise ValueError("No update information given. At least one new field should be provided")
        location = self._locate(args["reminder_id"])
        reminder = self._reminder()
        row = reminder["seed"][location] if isinstance(location, str) else reminder["new"][location]
        for key, value in updates.items():
            row[key] = float(value) if key == "reminder_timestamp" else value
        row["creation_timestamp"] = self._now
        return None

    @staticmethod
    def _fuzzy_match(query, content):
        query = " ".join(query.casefold().split())
        content = " ".join(content.casefold().split())
        if query in content:
            return True
        if not query or not content:
            return False
        query_tokens = set(query.split())
        content_tokens = set(content.split())
        if query_tokens and query_tokens <= content_tokens:
            return True
        shared = query_tokens & content_tokens
        if shared and len(shared) >= max(1, len(query_tokens) // 2):
            return True
        width = len(query)
        windows = [content[index:index + width] for index in range(max(1, len(content) - width + 1))]
        return max(difflib.SequenceMatcher(None, query, window).ratio() for window in windows) >= 0.45

    def _search_reminder(self, args):
        schema = {
            "reminder_id": "str", "content": "str",
            "creation_timestamp_lowerbound": "float", "creation_timestamp_upperbound": "float",
            "reminder_timestamp_lowerbound": "float", "reminder_timestamp_upperbound": "float",
            "latitude": "float", "longitude": "float",
        }
        self._validate(args, schema)
        if not args:
            raise ValueError("No search criteria are given. At least one search criterion must be provided")
        matches = []
        for row in self._rows():
            matched = True
            for key, value in args.items():
                if key == "content":
                    matched = self._fuzzy_match(value, row[key])
                elif key == "reminder_id" or key in ("latitude", "longitude"):
                    matched = row.get(key) == value
                elif key.endswith("lowerbound"):
                    field = key[:-11]
                    matched = _is_number(row.get(field)) and row[field] >= value
                elif key.endswith("upperbound"):
                    field = key[:-11]
                    matched = _is_number(row.get(field)) and row[field] <= value
                if not matched:
                    break
            if matched:
                matches.append(row)
        matches.sort(key=lambda row: (row["reminder_timestamp"], row["creation_timestamp"], row["reminder_id"]))
        columns = self._reminder().get("columns", [])
        keys = ["reminder_id", *(columns or ["content", "creation_timestamp", "reminder_timestamp", "latitude", "longitude"])]
        return [{key: row.get(key) for key in dict.fromkeys(keys)} for row in matches]

    def _remove_reminder(self, args):
        self._validate(args, {"reminder_id": "str"}, ("reminder_id",))
        location = self._locate(args["reminder_id"])
        reminder = self._reminder()
        if isinstance(location, str):
            del reminder["seed"][location]
        else:
            del reminder["new"][location]
            del self._new_ids[location]
        return args["reminder_id"]

    def _get_current_timestamp(self, args):
        self._validate(args, {})
        return self._now

    def _timestamp_to_datetime_info(self, args):
        self._validate(args, {"timestamp": "float"}, ("timestamp",))
        timestamp = float(args["timestamp"])
        if timestamp > 2524604400.0:
            raise ValueError("Parameter 'timestamp' is larger than its valid range maximum of 2524604400.0")
        offset = _utc_offset(timestamp)
        value = datetime.fromtimestamp(timestamp, UTC).replace(tzinfo=None) + offset
        return {
            "year": value.year, "month": value.month, "day": value.day,
            "hour": value.hour, "minute": value.minute, "second": value.second,
            "isoweekday": value.isoweekday(),
        }

    def _datetime_info_to_timestamp(self, args):
        schema = {key: "int" for key in ("year", "month", "day", "hour", "minute", "second")}
        self._validate(args, schema, tuple(schema))
        return float(_local_to_timestamp(**args))

    def _shift_timestamp(self, args):
        schema = {"timestamp": "float", **{key: "int" for key in ("weeks", "days", "hours", "minutes", "seconds")}}
        self._validate(args, schema, ("timestamp",))
        delta = (
            args.get("weeks", 0) * 604800 + args.get("days", 0) * 86400
            + args.get("hours", 0) * 3600 + args.get("minutes", 0) * 60 + args.get("seconds", 0)
        )
        result = float(args["timestamp"] + delta)
        if not math.isfinite(result):
            raise ValueError("Shifted timestamp is not finite")
        return result

    def _get_current_location(self, args):
        self._validate(args, {})
        settings = self._state.get("SETTING")
        if not isinstance(settings, list) or not settings or not isinstance(settings[0], dict):
            raise ValueError("NoDataError: Device settings are unavailable")
        setting = settings[0]
        if not setting.get("location_service"):
            raise PermissionError("Location service is turned off")
        if not _is_number(setting.get("latitude")) or not _is_number(setting.get("longitude")):
            raise ValueError("NoDataError: Current location is unavailable")
        return {"latitude": setting["latitude"], "longitude": setting["longitude"]}
