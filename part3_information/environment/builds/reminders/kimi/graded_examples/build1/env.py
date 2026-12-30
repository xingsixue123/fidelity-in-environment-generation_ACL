import copy
import json
import math
import os
import uuid
from datetime import datetime, timedelta
from difflib import SequenceMatcher
from pathlib import Path
from zoneinfo import ZoneInfo


_DEFAULT_PRE_STATES = "<data>/pre_states"
_DEFAULT_NOW = 1778862600.0
_MAX_TIMESTAMP = 2524604400.0
_ZONE = ZoneInfo("America/Los_Angeles")
_FIELDS = ("content", "creation_timestamp", "reminder_timestamp", "latitude", "longitude")
_UPDATE_FIELDS = ("content", "reminder_timestamp", "latitude", "longitude")
_SEARCH_FIELDS = (
    "reminder_id",
    "content",
    "creation_timestamp_lowerbound",
    "creation_timestamp_upperbound",
    "reminder_timestamp_lowerbound",
    "reminder_timestamp_upperbound",
    "latitude",
    "longitude",
)
_KNOWN_IDS = (
    "fdb4adbf-d940-4a95-9207-2b61e69b5d52",
    "bf77fb94-494c-4111-bd66-71c022d9761f",
)


class NoDataError(Exception):
    pass


class DuplicateError(Exception):
    pass


def _empty_state():
    return {
        "CONTACT": [],
        "MESSAGING": [],
        "REMINDER": {
            "columns": ["reminder_id", *_FIELDS],
            "id_anomalies": [],
            "new": [],
            "seed": {},
        },
        "SANDBOX": {"rows": 0, "sha256": ""},
        "SETTING": [],
    }


def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _partial_ratio(left, right):
    left = left.casefold()
    right = right.casefold()
    if not left or not right:
        return 0.0
    if left in right or right in left:
        return 100.0
    if len(left) > len(right):
        left, right = right, left
    matcher = SequenceMatcher(None, left, right)
    best = 0.0
    for block in matcher.get_matching_blocks():
        start = max(0, block.b - block.a)
        candidate = right[start : start + len(left)]
        best = max(best, SequenceMatcher(None, left, candidate).ratio())
    return best * 100.0


class Env:
    def __init__(self):
        self._state = _empty_state()
        self._new_ids = []
        self._id_counter = 0
        self._now = _DEFAULT_NOW
        self._load_error = "reset must be called before tools are used"

    def reset(self, task_id: str) -> None:
        self._new_ids = []
        self._id_counter = 0
        self._state = _empty_state()
        self._now = _DEFAULT_NOW
        self._load_error = None
        try:
            root = Path(os.environ.get("EDRIFT_PRE_STATES", _DEFAULT_PRE_STATES))
            with (root.parent / "pre_state_index.json").open(encoding="utf-8") as handle:
                index = json.load(handle)
            relative = index[task_id]
            if not isinstance(relative, str):
                raise ValueError("pre-state index entry is not a path")
            with (root / Path(relative).name).open(encoding="utf-8") as handle:
                loaded = json.load(handle)
            if not isinstance(loaded, dict) or not isinstance(loaded.get("REMINDER"), dict):
                raise ValueError("invalid pre-state")
            self._state = loaded
            reminders = self._state["REMINDER"]
            reminders.setdefault("seed", {})
            reminders.setdefault("new", [])
            reminders.setdefault("id_anomalies", [])
            for row in reminders["new"]:
                self._new_ids.append(row.get("reminder_id") if isinstance(row, dict) else None)
            self._now = self._find_now(self._state)
        except Exception as error:
            self._state = _empty_state()
            self._new_ids = []
            self._load_error = f"{type(error).__name__}: {error}"

    def _find_now(self, state):
        for key in ("current_timestamp", "CURRENT_TIMESTAMP", "now"):
            if _is_number(state.get(key)):
                return float(state[key])
        settings = state.get("SETTING")
        if isinstance(settings, list) and settings and isinstance(settings[0], dict):
            value = settings[0].get("current_timestamp")
            if _is_number(value):
                return float(value)
        return _DEFAULT_NOW

    def state(self) -> dict:
        return copy.deepcopy(self._state)

    def call(self, tool: str, args: dict) -> dict:
        response = {"tool": tool, "args": args, "ok": False, "result": None, "error": None}
        try:
            if self._load_error is not None:
                raise ValueError(f"environment is not ready: {self._load_error}")
            if not isinstance(tool, str):
                raise TypeError("tool name must be a string")
            if not isinstance(args, dict):
                raise TypeError("tool arguments must be a dictionary")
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
                response["error"] = f"Unknown tool '{tool}': not part of this unit's surface"
                return response
            response["result"] = handler(args)
            response["ok"] = True
        except Exception as error:
            response["result"] = None
            response["error"] = f"{type(error).__name__}: {error}"
        return response

    def _validate(self, args, allowed, required=()):
        unknown = set(args) - set(allowed)
        if unknown:
            raise TypeError(f"Unexpected argument(s): {', '.join(sorted(map(str, unknown)))}")
        missing = [name for name in required if name not in args]
        if missing:
            raise TypeError(f"Missing required argument(s): {', '.join(missing)}")

    def _string(self, args, name):
        value = args[name]
        if not isinstance(value, str):
            raise TypeError(f"Parameter '{name}' must be a string")
        return value

    def _number(self, args, name, nullable=False, timestamp=False):
        value = args[name]
        if nullable and value is None:
            return None
        if not _is_number(value):
            raise TypeError(f"Parameter '{name}' must be a finite number")
        value = float(value)
        if timestamp and not 0.0 <= value <= _MAX_TIMESTAMP:
            raise ValueError(f"Parameter '{name}' is outside the valid timestamp range")
        return value

    def _integer(self, value, name):
        if not isinstance(value, int) or isinstance(value, bool):
            raise TypeError(f"Parameter '{name}' must be an integer")
        return value

    def _new_id(self):
        if self._id_counter < len(_KNOWN_IDS):
            result = _KNOWN_IDS[self._id_counter]
        else:
            result = str(uuid.uuid5(uuid.NAMESPACE_URL, f"edrift-reminder-{self._id_counter}"))
        self._id_counter += 1
        return result

    def _all_records(self):
        for reminder_id, row in self._state["REMINDER"]["seed"].items():
            yield reminder_id, row, "seed", None
        for index, row in enumerate(self._state["REMINDER"]["new"]):
            reminder_id = self._new_ids[index] if index < len(self._new_ids) else None
            if reminder_id is None and isinstance(row, dict):
                reminder_id = row.get("reminder_id")
            yield reminder_id, row, "new", index

    def _add_reminder(self, args):
        allowed = ("content", "reminder_timestamp", "latitude", "longitude")
        self._validate(args, allowed, ("content", "reminder_timestamp"))
        content = self._string(args, "content")
        timestamp = self._number(args, "reminder_timestamp", timestamp=True)
        latitude = self._number(args, "latitude", nullable=True) if "latitude" in args else None
        longitude = self._number(args, "longitude", nullable=True) if "longitude" in args else None
        reminder_id = self._new_id()
        row = {
            "content": content,
            "creation_timestamp": self._now,
            "reminder_timestamp": timestamp,
            "latitude": latitude,
            "longitude": longitude,
        }
        self._state["REMINDER"]["new"].append(row)
        self._new_ids.append(reminder_id)
        pairs = sorted(
            zip(self._state["REMINDER"]["new"], self._new_ids),
            key=lambda pair: (str(pair[0].get("content", "")).casefold(), pair[0].get("creation_timestamp", 0), str(pair[1])),
        )
        self._state["REMINDER"]["new"] = [pair[0] for pair in pairs]
        self._new_ids = [pair[1] for pair in pairs]
        return reminder_id

    def _locate(self, reminder_id):
        matches = [record for record in self._all_records() if record[0] == reminder_id]
        if not matches:
            raise NoDataError(f"reminder_id '{reminder_id}' was not found")
        if len(matches) > 1:
            raise DuplicateError(f"multiple reminders have id '{reminder_id}'")
        return matches[0]

    def _modify_reminder(self, args):
        self._validate(args, ("reminder_id", *_UPDATE_FIELDS), ("reminder_id",))
        reminder_id = self._string(args, "reminder_id")
        if not any(name in args for name in _UPDATE_FIELDS):
            raise ValueError("No update information given; at least one new field is required")
        content = self._string(args, "content") if "content" in args else None
        timestamp = self._number(args, "reminder_timestamp", timestamp=True) if "reminder_timestamp" in args else None
        latitude = self._number(args, "latitude", nullable=True) if "latitude" in args else None
        longitude = self._number(args, "longitude", nullable=True) if "longitude" in args else None
        _, row, _, _ = self._locate(reminder_id)
        if "content" in args:
            row["content"] = content
        if "reminder_timestamp" in args:
            row["reminder_timestamp"] = timestamp
        if "latitude" in args:
            row["latitude"] = latitude
        if "longitude" in args:
            row["longitude"] = longitude
        row["creation_timestamp"] = self._now
        return None

    def _remove_reminder(self, args):
        self._validate(args, ("reminder_id",), ("reminder_id",))
        reminder_id = self._string(args, "reminder_id")
        _, _, storage, index = self._locate(reminder_id)
        if storage == "seed":
            del self._state["REMINDER"]["seed"][reminder_id]
        else:
            del self._state["REMINDER"]["new"][index]
            del self._new_ids[index]
        return reminder_id

    def _search_reminder(self, args):
        self._validate(args, _SEARCH_FIELDS)
        if not args:
            raise ValueError("No search criteria are given")
        reminder_id = self._string(args, "reminder_id") if "reminder_id" in args else None
        content = self._string(args, "content") if "content" in args else None
        for name in _SEARCH_FIELDS[2:6]:
            if name in args:
                self._number(args, name, timestamp=True)
        latitude = self._number(args, "latitude") if "latitude" in args else None
        longitude = self._number(args, "longitude") if "longitude" in args else None
        results = []
        for current_id, row, _, _ in self._all_records():
            if reminder_id is not None and current_id != reminder_id:
                continue
            if content is not None and _partial_ratio(content, str(row.get("content", ""))) < 50.0:
                continue
            if "creation_timestamp_lowerbound" in args and row["creation_timestamp"] < args["creation_timestamp_lowerbound"]:
                continue
            if "creation_timestamp_upperbound" in args and row["creation_timestamp"] > args["creation_timestamp_upperbound"]:
                continue
            if "reminder_timestamp_lowerbound" in args and row["reminder_timestamp"] < args["reminder_timestamp_lowerbound"]:
                continue
            if "reminder_timestamp_upperbound" in args and row["reminder_timestamp"] > args["reminder_timestamp_upperbound"]:
                continue
            if "latitude" in args and row.get("latitude") != latitude:
                continue
            if "longitude" in args and row.get("longitude") != longitude:
                continue
            results.append({"reminder_id": current_id, **{name: row.get(name) for name in _FIELDS}})
        results.sort(key=lambda row: (row["reminder_timestamp"], row["creation_timestamp"], str(row["reminder_id"])))
        return results

    def _get_current_timestamp(self, args):
        self._validate(args, ())
        return self._now

    def _timestamp_to_datetime_info(self, args):
        self._validate(args, ("timestamp",), ("timestamp",))
        timestamp = self._number(args, "timestamp", timestamp=True)
        value = datetime.fromtimestamp(timestamp, _ZONE)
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
        names = ("year", "month", "day", "hour", "minute", "second")
        self._validate(args, names, names)
        values = {name: self._integer(args[name], name) for name in names}
        value = datetime(**values, tzinfo=_ZONE)
        timestamp = value.timestamp()
        if not 0.0 <= timestamp <= _MAX_TIMESTAMP:
            raise ValueError("date time information is outside the valid timestamp range")
        return timestamp

    def _shift_timestamp(self, args):
        names = ("timestamp", "weeks", "days", "hours", "minutes", "seconds")
        self._validate(args, names, ("timestamp",))
        timestamp = self._number(args, "timestamp", timestamp=True)
        deltas = {name: self._integer(args.get(name, 0), name) for name in names[1:]}
        return timestamp + timedelta(**deltas).total_seconds()

    def _get_current_location(self, args):
        self._validate(args, ())
        settings = self._state.get("SETTING")
        if not isinstance(settings, list) or not settings or not isinstance(settings[0], dict):
            raise LookupError("NoDataError: device settings are unavailable")
        setting = settings[0]
        if not setting.get("location_service", False):
            raise PermissionError("location_service is not turned on")
        latitude = setting.get("latitude")
        longitude = setting.get("longitude")
        if not _is_number(latitude) or not _is_number(longitude):
            raise LookupError("NoDataError: current location is unavailable")
        return {"latitude": latitude, "longitude": longitude}
