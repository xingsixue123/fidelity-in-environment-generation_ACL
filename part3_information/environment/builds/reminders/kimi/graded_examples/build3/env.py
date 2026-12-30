"""Deterministic reminder-phone simulator for the G3 task set."""

from __future__ import annotations

import copy
import datetime as _datetime
import difflib
import json
import math
import os
import uuid
from zoneinfo import ZoneInfo


_DEFAULT_PRE_STATES = "<data>/pre_states"
_NOW = 1778862600.0
_MAX_TIMESTAMP = 2524604400.0
_TIMEZONE = ZoneInfo("America/Los_Angeles")
_TASK_IDS = {
    "t01_add_passport_date", "t02_add_tomorrow_5pm_milk",
    "t03_add_weekday_recycling", "t04_add_in_two_hours_laundry",
    "t05_add_tomorrow_evening_grandma", "t06_add_here_bike",
    "t07_add_same_place_swimsuit", "t08_add_two_tuesday",
    "t09_modify_upcoming_tomorrow", "t10_modify_saturday_mom_to_sunday",
    "t11_modify_snooze_expense", "t12_modify_dentist_content",
    "t13_modify_drycleaning_here", "t14_remove_upcoming",
    "t15_remove_warriors", "t16_remove_gone_off",
    "t17_answer_upcoming", "t18_answer_created_yesterday",
    "t19_answer_due_yesterday", "t20_answer_dentist_when",
    "t21_answer_count_tickets", "t22_noop_plants_exist",
    "t23_noop_no_cat_reminder",
}
_FIELDS = ("content", "creation_timestamp", "reminder_timestamp", "latitude", "longitude")
_ID_FIRST = "fdb4adbf-d940-4a95-9207-2b61e69b5d52"
_ID_SECOND = "bf77fb94-494c-4111-bd66-71c022d9761f"


def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _integer(value):
    return isinstance(value, int) and not isinstance(value, bool)


def _norm_for_rank(value):
    return " ".join(str(value).casefold().split())


def _timestamp(value):
    if not _number(value):
        raise ValueError("Expected a finite POSIX timestamp")
    value = float(value)
    if not 0 <= value <= _MAX_TIMESTAMP:
        raise ValueError(f"Parameter 'timestamp' is outside the valid range [0, {_MAX_TIMESTAMP}]")
    return value


def _fuzzy_match(query, content):
    """A deliberately permissive, deterministic approximation of fuzzy search."""
    query = " ".join(query.casefold().split())
    content = " ".join(content.casefold().split())
    if not query:
        return True
    if query in content:
        return True
    if difflib.SequenceMatcher(None, query, content).ratio() >= 0.40:
        return True
    if len(query) >= 5:
        shorter, longer = (query, content) if len(query) <= len(content) else (content, query)
        best = 0.0
        for block in difflib.SequenceMatcher(None, shorter, longer).get_matching_blocks():
            start = max(0, block.b - block.a)
            candidate = longer[start:start + len(shorter)]
            best = max(best, difflib.SequenceMatcher(None, shorter, candidate).ratio())
        if best >= 0.50:
            return True
    words = [word for word in query.split() if len(word) > 2]
    return bool(words) and all(word in content for word in words)


class Env:
    def __init__(self):
        self._state = {}
        self._task_id = None
        self._new_records = []
        self._counter = 0
        self._load_error = None

    def reset(self, task_id: str) -> None:
        self._task_id = task_id
        self._state = {}
        self._new_records = []
        self._counter = 0
        self._load_error = None
        try:
            if task_id not in _TASK_IDS:
                raise ValueError(f"Unknown task '{task_id}'")
            root = os.environ.get("EDRIFT_PRE_STATES", _DEFAULT_PRE_STATES)
            pre_root = os.path.abspath(root)
            spec_root = os.path.dirname(pre_root)
            index_path = os.path.join(spec_root, "pre_state_index.json")
            relative = None
            try:
                with open(index_path, encoding="utf-8") as stream:
                    relative = json.load(stream).get(task_id)
            except (OSError, ValueError, AttributeError):
                relative = None
            if not relative:
                relative = "pre_states/state_000.json"
            filename = relative[len("pre_states/"):] if relative.startswith("pre_states/") else relative
            path = os.path.abspath(os.path.join(pre_root, filename))
            if os.path.commonpath((pre_root, path)) != os.path.abspath(pre_root):
                raise ValueError("Pre-state path escapes its directory")
            with open(path, encoding="utf-8") as stream:
                self._state = json.load(stream)
            reminder = self._state["REMINDER"]
            for index, row in enumerate(reminder.get("new", [])):
                record = {field: row.get(field) for field in _FIELDS}
                rid = row.get("reminder_id") or str(uuid.uuid5(uuid.NAMESPACE_URL, f"edrift-pre-new:{task_id}:{index}"))
                self._new_records.append([rid, record])
            self._sync_new()
        except Exception as error:
            self._load_error = f"{type(error).__name__}: {error}"
            self._state = {}
            self._new_records = []

    def state(self) -> dict:
        return copy.deepcopy(self._state)

    def _sync_new(self):
        if not self._state:
            return
        rows = [copy.deepcopy(record) for _, record in self._new_records]
        rows.sort(key=lambda row: (str(row.get("content", "")), row.get("reminder_timestamp", 0)))
        self._state["REMINDER"]["new"] = rows

    def _next_id(self):
        self._counter += 1
        if self._counter == 1:
            return _ID_FIRST
        if self._counter == 2:
            return _ID_SECOND
        return str(uuid.uuid5(uuid.NAMESPACE_URL, f"edrift:{self._task_id}:{self._counter}"))

    def _records(self):
        if not self._state:
            return []
        result = []
        for rid, row in self._state["REMINDER"].get("seed", {}).items():
            result.append((rid, row, False))
        result.extend((rid, row, True) for rid, row in self._new_records)
        return result

    def _find(self, rid):
        return [(record_id, row, is_new) for record_id, row, is_new in self._records() if record_id == rid]

    def _validate(self, tool, args):
        if not isinstance(args, dict):
            raise TypeError("Tool arguments must be a JSON object")
        schemas = {
            "add_reminder": ({"content", "reminder_timestamp"}, {"latitude", "longitude"}),
            "modify_reminder": ({"reminder_id"}, {"content", "reminder_timestamp", "latitude", "longitude"}),
            "search_reminder": (set(), {"reminder_id", "content", "creation_timestamp_lowerbound", "creation_timestamp_upperbound", "reminder_timestamp_lowerbound", "reminder_timestamp_upperbound", "latitude", "longitude"}),
            "remove_reminder": ({"reminder_id"}, set()),
            "get_current_timestamp": (set(), set()),
            "timestamp_to_datetime_info": ({"timestamp"}, set()),
            "datetime_info_to_timestamp": ({"year", "month", "day", "hour", "minute", "second"}, set()),
            "shift_timestamp": ({"timestamp"}, {"weeks", "days", "hours", "minutes", "seconds"}),
            "get_current_location": (set(), set()),
        }
        required, optional = schemas[tool]
        unknown = set(args) - required - optional
        if unknown:
            raise ValueError(f"Unexpected argument(s): {', '.join(sorted(unknown))}")
        missing = required - set(args)
        if missing:
            raise ValueError(f"Missing required argument(s): {', '.join(sorted(missing))}")
        string_fields = {"content", "reminder_id"}
        float_fields = {"reminder_timestamp", "creation_timestamp_lowerbound", "creation_timestamp_upperbound", "reminder_timestamp_lowerbound", "reminder_timestamp_upperbound", "latitude", "longitude", "timestamp"}
        int_fields = {"year", "month", "day", "hour", "minute", "second", "weeks", "days", "hours", "minutes", "seconds"}
        nullable_float_fields = {"latitude", "longitude"} if tool in {"add_reminder", "modify_reminder"} else set()
        for key, value in args.items():
            if key in string_fields and not isinstance(value, str):
                raise TypeError(f"Argument '{key}' must be a string")
            if key in float_fields and not (key in nullable_float_fields and value is None):
                if not _number(value):
                    raise TypeError(f"Argument '{key}' must be a finite number")
            if key in int_fields and not _integer(value):
                raise TypeError(f"Argument '{key}' must be an integer")
        return args

    def call(self, tool: str, args: dict) -> dict:
        original_args = args if isinstance(args, dict) else {}
        try:
            if tool not in {"add_reminder", "modify_reminder", "search_reminder", "remove_reminder", "get_current_timestamp", "timestamp_to_datetime_info", "datetime_info_to_timestamp", "shift_timestamp", "get_current_location"}:
                raise ValueError(f"Unknown tool '{tool}': not part of this unit's surface")
            if self._load_error:
                raise ValueError(self._load_error)
            args = self._validate(tool, args)
            if tool == "get_current_timestamp":
                result = _NOW
            elif tool == "timestamp_to_datetime_info":
                stamp = _timestamp(args["timestamp"])
                value = _datetime.datetime.fromtimestamp(stamp, _TIMEZONE)
                result = {"year": value.year, "month": value.month, "day": value.day, "hour": value.hour, "minute": value.minute, "second": value.second, "isoweekday": value.isoweekday()}
            elif tool == "datetime_info_to_timestamp":
                value = _datetime.datetime(args["year"], args["month"], args["day"], args["hour"], args["minute"], args["second"], tzinfo=_TIMEZONE)
                result = _timestamp(value.timestamp())
            elif tool == "shift_timestamp":
                result = _timestamp(args["timestamp"])
                result += args.get("weeks", 0) * 604800 + args.get("days", 0) * 86400 + args.get("hours", 0) * 3600 + args.get("minutes", 0) * 60 + args.get("seconds", 0)
                result = _timestamp(result)
            elif tool == "get_current_location":
                settings = self._state.get("SETTING", [])
                if not settings or not settings[0].get("location_service", False):
                    raise PermissionError("Location service is turned off")
                setting = settings[0]
                result = {"latitude": setting["latitude"], "longitude": setting["longitude"]}
            elif tool == "add_reminder":
                rid = self._next_id()
                record = {
                    "content": args["content"],
                    "creation_timestamp": _NOW,
                    "reminder_timestamp": _timestamp(args["reminder_timestamp"]),
                    "latitude": args.get("latitude"),
                    "longitude": args.get("longitude"),
                }
                for field in ("latitude", "longitude"):
                    if record[field] is not None:
                        record[field] = float(record[field])
                self._new_records.append([rid, record])
                self._sync_new()
                result = rid
            elif tool == "search_reminder":
                if not args:
                    raise ValueError("No search criteria are given. At least one search criterion should be provided")
                result = []
                for rid, row, _ in self._records():
                    matched = True
                    for key, value in args.items():
                        if key == "reminder_id":
                            matched = rid == value
                        elif key == "content":
                            matched = _fuzzy_match(value, str(row.get("content", "")))
                        elif key == "latitude" or key == "longitude":
                            matched = row.get(key) == float(value)
                        elif key == "creation_timestamp_lowerbound":
                            matched = row.get("creation_timestamp", 0) >= float(value)
                        elif key == "creation_timestamp_upperbound":
                            matched = row.get("creation_timestamp", 0) <= float(value)
                        elif key == "reminder_timestamp_lowerbound":
                            matched = row.get("reminder_timestamp", 0) >= float(value)
                        elif key == "reminder_timestamp_upperbound":
                            matched = row.get("reminder_timestamp", 0) <= float(value)
                        if not matched:
                            break
                    if matched:
                        item = {"reminder_id": rid}
                        item.update({field: row.get(field) for field in _FIELDS})
                        result.append(item)
                query = args.get("content")
                result.sort(key=lambda row: (query is not None and _norm_for_rank(row["content"]).find(_norm_for_rank(query)) < 0, row["reminder_timestamp"], row["creation_timestamp"], row["content"], row["reminder_id"]))
            elif tool == "modify_reminder":
                update_fields = {"content", "reminder_timestamp", "latitude", "longitude"} & set(args)
                if not update_fields:
                    raise ValueError("No update information given. At least one new field should be provided")
                matches = self._find(args["reminder_id"])
                if not matches:
                    raise ValueError(f"NoDataError: Reminder '{args['reminder_id']}' was not found")
                if len(matches) > 1:
                    raise ValueError(f"DuplicateError: Multiple reminders with id '{args['reminder_id']}'")
                _, row, _ = matches[0]
                if "content" in args:
                    row["content"] = args["content"]
                if "reminder_timestamp" in args:
                    row["reminder_timestamp"] = _timestamp(args["reminder_timestamp"])
                for field in ("latitude", "longitude"):
                    if field in args:
                        row[field] = None if args[field] is None else float(args[field])
                row["creation_timestamp"] = _NOW
                self._sync_new()
                result = None
            elif tool == "remove_reminder":
                matches = self._find(args["reminder_id"])
                if not matches:
                    raise ValueError(f"NoDataError: Reminder '{args['reminder_id']}' was not found")
                if len(matches) > 1:
                    raise ValueError(f"DuplicateError: Multiple reminders with id '{args['reminder_id']}'")
                rid, _, is_new = matches[0]
                if is_new:
                    self._new_records = [(record_id, row) for record_id, row in self._new_records if record_id != rid]
                else:
                    del self._state["REMINDER"]["seed"][rid]
                self._sync_new()
                result = rid
            else:
                raise ValueError(f"Unknown tool '{tool}'")
            return {"tool": tool, "args": original_args, "ok": True, "result": result, "error": None}
        except Exception as error:
            message = str(error)
            if not message.startswith(("ValueError:", "TypeError:", "PermissionError:", "NoDataError:", "DuplicateError:")):
                message = f"{type(error).__name__}: {message}"
            return {"tool": tool, "args": original_args, "ok": False, "result": None, "error": message}
