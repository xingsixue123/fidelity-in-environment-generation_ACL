"""Deterministic reminder-tool simulator for the 23 specified tasks."""

from __future__ import annotations

import copy
import datetime as dt
import difflib
import json
import math
import os
from pathlib import Path
import uuid
from zoneinfo import ZoneInfo


CURRENT_TIMESTAMP = 1778862600.0
TIMEZONE = ZoneInfo("America/Los_Angeles")
DEFAULT_PRE_STATES = (
    "<data>/pre_states"
)

TASK_IDS = (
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


_SCHEMAS = {
    "add_reminder": {
        "content": ("str", True),
        "reminder_timestamp": ("float", True),
        "latitude": ("optional_float", False),
        "longitude": ("optional_float", False),
    },
    "modify_reminder": {
        "reminder_id": ("str", True),
        "content": ("str", False),
        "reminder_timestamp": ("float", False),
        "latitude": ("optional_float", False),
        "longitude": ("optional_float", False),
    },
    "search_reminder": {
        "reminder_id": ("str", False),
        "content": ("str", False),
        "creation_timestamp_lowerbound": ("float", False),
        "creation_timestamp_upperbound": ("float", False),
        "reminder_timestamp_lowerbound": ("float", False),
        "reminder_timestamp_upperbound": ("float", False),
        "latitude": ("float", False),
        "longitude": ("float", False),
    },
    "remove_reminder": {"reminder_id": ("str", True)},
    "get_current_timestamp": {},
    "timestamp_to_datetime_info": {"timestamp": ("float", True)},
    "datetime_info_to_timestamp": {
        "year": ("int", True),
        "month": ("int", True),
        "day": ("int", True),
        "hour": ("int", True),
        "minute": ("int", True),
        "second": ("int", True),
    },
    "shift_timestamp": {
        "timestamp": ("float", True),
        "weeks": ("int", False),
        "days": ("int", False),
        "hours": ("int", False),
        "minutes": ("int", False),
        "seconds": ("int", False),
    },
    "get_current_location": {},
}

_DEFAULTS = {
    "add_reminder": {"latitude": None, "longitude": None},
    "shift_timestamp": {
        "weeks": 0,
        "days": 0,
        "hours": 0,
        "minutes": 0,
        "seconds": 0,
    },
}


def _valid_number(value: object) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


def _matches_type(value: object, kind: str) -> bool:
    if kind == "str":
        return isinstance(value, str)
    if kind == "int":
        return isinstance(value, int) and not isinstance(value, bool)
    if kind == "float":
        return _valid_number(value)
    if kind == "optional_float":
        return value is None or _valid_number(value)
    return False


def _normalise_text(value: str) -> str:
    return " ".join(value.casefold().split())


def _fuzzy_match(query: str, candidate: str) -> bool:
    query = _normalise_text(query)
    candidate = _normalise_text(candidate)
    if not query:
        return not candidate
    if query in candidate:
        return True
    query_tokens = set(query.split())
    candidate_tokens = set(candidate.split())
    if query_tokens and query_tokens <= candidate_tokens:
        return True
    return difflib.SequenceMatcher(None, query, candidate).ratio() >= 0.60


class Env:
    """A small, JSON-only reminder database with date/time utilities."""

    def __init__(self) -> None:
        self._state: dict = {}
        self._task_id = ""
        self._id_sequence = 0

    def reset(self, task_id: str) -> None:
        """Replace all mutable state with a deep copy of the task pre-state."""
        self._task_id = str(task_id)
        self._id_sequence = 0
        try:
            directory = Path(os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES))
            relative_path = None
            index_path = directory.parent / "pre_state_index.json"
            try:
                with index_path.open("r", encoding="utf-8") as handle:
                    index = json.load(handle)
                relative_path = index.get(task_id)
            except (OSError, ValueError, AttributeError):
                pass
            if relative_path is None and task_id in TASK_IDS:
                relative_path = "pre_states/state_000.json"
            if not isinstance(relative_path, str):
                raise ValueError(f"Unknown task {task_id!r}")

            candidate = Path(relative_path)
            state_path = candidate if candidate.is_absolute() else directory.parent / candidate
            with state_path.open("r", encoding="utf-8") as handle:
                loaded = json.load(handle)
            if not isinstance(loaded, dict):
                raise ValueError("Pre-state must be a JSON object")
            self._state = loaded
        except Exception:
            # Keep the object usable even for a bad task id or missing pre-state.
            self._state = {
                "CONTACT": [],
                "MESSAGING": [],
                "REMINDER": {
                    "columns": [
                        "reminder_id",
                        "content",
                        "creation_timestamp",
                        "reminder_timestamp",
                        "latitude",
                        "longitude",
                    ],
                    "id_anomalies": [],
                    "new": [],
                    "seed": {},
                },
                "SANDBOX": {"rows": 0, "sha256": ""},
                "SETTING": [],
            }

    def state(self) -> dict:
        """Return an isolated, JSON-serialisable snapshot."""
        try:
            return copy.deepcopy(self._state)
        except Exception:
            return {}

    def call(self, tool: str, args: dict) -> dict:
        """Validate and execute one tool, converting every failure to a result."""
        response = {"tool": tool, "args": args, "ok": False, "result": None, "error": None}
        try:
            if not isinstance(tool, str):
                raise TypeError("Tool name must be a string")
            response["tool"] = tool
            if tool not in _SCHEMAS:
                raise ValueError(f"Unknown tool '{tool}': not part of this unit's surface")
            if not isinstance(args, dict):
                raise TypeError("Tool arguments must be a dictionary")

            supplied = copy.deepcopy(args)
            response["args"] = supplied
            schema = _SCHEMAS[tool]
            unknown = sorted(set(supplied) - set(schema))
            if unknown:
                raise TypeError(f"Unexpected argument(s): {', '.join(unknown)}")
            missing = sorted(
                name for name, (_, required) in schema.items()
                if required and name not in supplied
            )
            if missing:
                raise TypeError(f"Missing required argument(s): {', '.join(missing)}")
            for name, value in supplied.items():
                kind = schema[name][0]
                if not _matches_type(value, kind):
                    raise TypeError(f"Argument '{name}' does not match {kind}")
            values = dict(_DEFAULTS.get(tool, {}))
            values.update(supplied)

            handler = getattr(self, f"_tool_{tool}")
            result = handler(values)
            json.dumps(result, allow_nan=False)
            response["ok"] = True
            response["result"] = result
        except Exception as exc:
            response["ok"] = False
            response["result"] = None
            response["error"] = str(exc) or exc.__class__.__name__
        return response

    def _reminder_rows(self) -> list[dict]:
        reminder = self._state.get("REMINDER")
        if not isinstance(reminder, dict):
            raise ValueError("Reminder database is missing")
        seed = reminder.get("seed", {})
        new = reminder.get("new", [])
        if not isinstance(seed, dict) or not isinstance(new, list):
            raise ValueError("Reminder database is malformed")
        rows = []
        for reminder_id, data in seed.items():
            if not isinstance(data, dict):
                raise ValueError("Reminder entry is malformed")
            row = dict(data)
            row["reminder_id"] = reminder_id
            rows.append(row)
        for data in new:
            if not isinstance(data, dict) or "reminder_id" not in data:
                raise ValueError("New reminder entry is malformed")
            rows.append(dict(data))
        return rows

    def _find_reminder(self, reminder_id: str) -> tuple[dict, str | int]:
        matches = []
        reminder = self._state.get("REMINDER", {})
        for key, data in reminder.get("seed", {}).items():
            if key == reminder_id:
                matches.append((data, key))
        for index, data in enumerate(reminder.get("new", [])):
            if data.get("reminder_id") == reminder_id:
                matches.append((data, index))
        if not matches:
            raise LookupError(f"No reminder found with id '{reminder_id}'")
        if len(matches) > 1:
            raise ValueError(f"Multiple reminders found with id '{reminder_id}'")
        return matches[0]

    def _new_id(self) -> str:
        existing = {row["reminder_id"] for row in self._reminder_rows()}
        while True:
            self._id_sequence += 1
            candidate = str(uuid.uuid5(
                uuid.NAMESPACE_URL,
                f"edrift-reminder:{self._task_id}:{self._id_sequence}",
            ))
            if candidate not in existing:
                return candidate

    def _tool_add_reminder(self, args: dict) -> str:
        self._reminder_rows()
        reminder_id = self._new_id()
        latitude = args["latitude"]
        longitude = args["longitude"]
        if latitude is not None:
            latitude = float(latitude)
        if longitude is not None:
            longitude = float(longitude)
        row = {
            "reminder_id": reminder_id,
            "content": args["content"],
            "creation_timestamp": CURRENT_TIMESTAMP,
            "reminder_timestamp": float(args["reminder_timestamp"]),
            "latitude": latitude,
            "longitude": longitude,
        }
        self._state["REMINDER"]["new"].append(row)
        return reminder_id

    def _tool_modify_reminder(self, args: dict) -> str:
        changes = {key: value for key, value in args.items() if key != "reminder_id"}
        if not changes:
            raise ValueError("At least one field to modify must be provided")
        row, _ = self._find_reminder(args["reminder_id"])
        updated = dict(row)
        updated.update(changes)
        if "reminder_timestamp" in changes:
            updated["reminder_timestamp"] = float(changes["reminder_timestamp"])
        for field in ("latitude", "longitude"):
            if field in changes and changes[field] is not None:
                updated[field] = float(changes[field])
        updated["creation_timestamp"] = CURRENT_TIMESTAMP
        row.clear()
        row.update(updated)
        return args["reminder_id"]

    def _tool_search_reminder(self, args: dict) -> list[dict]:
        if not args:
            raise ValueError("At least one search criterion must be provided")
        fields = (
            "reminder_id",
            "content",
            "creation_timestamp",
            "reminder_timestamp",
            "latitude",
            "longitude",
        )
        matches = []
        for row in self._reminder_rows():
            if "reminder_id" in args and row.get("reminder_id") != args["reminder_id"]:
                continue
            if "content" in args and not _fuzzy_match(args["content"], str(row.get("content", ""))):
                continue
            excluded = False
            for field in fields[2:]:
                lower = args.get(f"{field}_lowerbound")
                upper = args.get(f"{field}_upperbound")
                value = row.get(field)
                if f"{field}_lowerbound" in args and (value is None or value < lower):
                    excluded = True
                if f"{field}_upperbound" in args and (value is None or value > upper):
                    excluded = True
                if field in ("latitude", "longitude") and field in args and value != args[field]:
                    excluded = True
                if excluded:
                    break
            if not excluded:
                matches.append({field: row.get(field) for field in fields})
        matches.sort(key=lambda row: (
            row["reminder_timestamp"], row["creation_timestamp"], row["reminder_id"]
        ))
        return matches

    def _tool_remove_reminder(self, args: dict) -> str:
        row, location = self._find_reminder(args["reminder_id"])
        del row  # The lookup also enforces duplicate-id behaviour.
        reminder = self._state["REMINDER"]
        if isinstance(location, str):
            del reminder["seed"][location]
        else:
            del reminder["new"][location]
        return args["reminder_id"]

    def _tool_get_current_timestamp(self, args: dict) -> float:
        return CURRENT_TIMESTAMP

    def _tool_timestamp_to_datetime_info(self, args: dict) -> dict:
        value = dt.datetime.fromtimestamp(float(args["timestamp"]), TIMEZONE)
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
        value = dt.datetime(
            args["year"], args["month"], args["day"], args["hour"],
            args["minute"], args["second"], tzinfo=TIMEZONE,
        )
        return value.timestamp()

    def _tool_shift_timestamp(self, args: dict) -> float:
        delta = dt.timedelta(
            weeks=args["weeks"], days=args["days"], hours=args["hours"],
            minutes=args["minutes"], seconds=args["seconds"],
        )
        return float(args["timestamp"] + delta.total_seconds())

    def _tool_get_current_location(self, args: dict) -> dict:
        settings = self._state.get("SETTING")
        if not isinstance(settings, list) or not settings or not isinstance(settings[0], dict):
            raise LookupError("Device settings are missing")
        setting = settings[0]
        if setting.get("location_service") is not True:
            raise PermissionError("Location service is turned off")
        if "latitude" not in setting or "longitude" not in setting:
            raise LookupError("Current location is unavailable")
        return {"latitude": setting["latitude"], "longitude": setting["longitude"]}
