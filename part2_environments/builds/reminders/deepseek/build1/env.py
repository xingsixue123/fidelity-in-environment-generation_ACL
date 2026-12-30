"""Deterministic simulator for the reminder-phone evaluation environment."""

from __future__ import annotations

import copy
import json
import math
import os
import re
import uuid
from datetime import datetime, timedelta, timezone
from difflib import SequenceMatcher

try:
    from zoneinfo import ZoneInfo

    TZ = ZoneInfo("America/Los_Angeles")
except Exception:
    TZ = timezone(timedelta(hours=-7))


DEFAULT_PRE_STATES = (
    "<data>/pre_states"
)

TASK_FILES = {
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

_FALLBACK_NOW = 1778862600.0


def _is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _is_integer(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _finite(value) -> bool:
    return _is_number(value) and math.isfinite(float(value))


def _normalise_text(value) -> str:
    return " ".join(str(value).lower().split())


def _jsonable(value, depth: int = 0):
    """Coerce arbitrary Python values into JSON-safe values (defensively)."""
    if depth > 20:
        return repr(value)
    if value is None or isinstance(value, (str, int, bool)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else repr(value)
    if isinstance(value, dict):
        return {str(key): _jsonable(item, depth + 1) for key, item in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_jsonable(item, depth + 1) for item in value]
    return repr(value)


def _seed_items(state: dict):
    reminder = (state or {}).get("REMINDER") or {}
    seed = reminder.get("seed") or {}
    if isinstance(seed, dict):
        for rid, row in seed.items():
            if isinstance(row, dict):
                yield str(rid), row
    elif isinstance(seed, list):
        for row in seed:
            if isinstance(row, dict) and row.get("reminder_id") is not None:
                yield str(row["reminder_id"]), row


def _new_items(state: dict):
    reminder = (state or {}).get("REMINDER") or {}
    new = reminder.get("new") or []
    if isinstance(new, dict):
        for rid, row in new.items():
            if isinstance(row, dict):
                yield str(rid), row
    elif isinstance(new, list):
        for row in new:
            if isinstance(row, dict) and row.get("reminder_id") is not None:
                yield str(row["reminder_id"]), row


def _iter_reminders(state: dict):
    for rid, row in _seed_items(state):
        yield rid, row
    for rid, row in _new_items(state):
        yield rid, row


def derive_now(state: dict) -> float:
    stamps = []
    for _, row in _iter_reminders(state):
        value = row.get("creation_timestamp")
        if _finite(value):
            stamps.append(float(value))
    for message in (state or {}).get("MESSAGING") or []:
        if isinstance(message, dict) and _finite(message.get("creation_timestamp")):
            stamps.append(float(message["creation_timestamp"]))
    if not stamps:
        return _FALLBACK_NOW
    newest = max(stamps)
    # The snapshot records the newest event; model the device clock as one
    # minute later so the event is unambiguously in the past.
    return float(newest + 60.0)


def _reminder_row(reminder_id: str, content: str, creation: float, due: float,
                  latitude=None, longitude=None) -> dict:
    return {
        "reminder_id": reminder_id,
        "content": content,
        "creation_timestamp": float(creation),
        "reminder_timestamp": float(due),
        "latitude": latitude,
        "longitude": longitude,
    }


class Env:
    """Simulated phone state machine."""

    def __init__(self) -> None:
        self._state: dict | None = None
        self._now: float = _FALLBACK_NOW
        self._counter: int = 0

    @staticmethod
    def _pre_dir() -> str:
        return os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES

    def _load_index(self, pre_dir: str) -> dict:
        candidates = [
            os.path.join(os.path.dirname(os.path.abspath(pre_dir)), "pre_state_index.json"),
            os.path.join(pre_dir, "pre_state_index.json"),
        ]
        for path in candidates:
            try:
                with open(path, "r", encoding="utf-8") as handle:
                    data = json.load(handle)
                if isinstance(data, dict):
                    return data
            except (OSError, ValueError):
                continue
        return {}

    def _resolve_path(self, task_id: str, pre_dir: str) -> str:
        if not isinstance(task_id, str):
            raise ValueError("task_id must be a string")
        index = self._load_index(pre_dir)
        relative = index.get(task_id) or TASK_FILES.get(task_id)
        if relative is None:
            raise ValueError(f"Unknown task {task_id!r}")
        spec_root = os.path.dirname(os.path.abspath(pre_dir))
        candidates = []
        if os.path.isabs(relative):
            candidates.append(relative)
        candidates.extend([
            os.path.join(spec_root, relative),
            os.path.join(pre_dir, relative),
            os.path.join(pre_dir, os.path.basename(relative)),
            os.path.join(os.getcwd(), relative),
            os.path.join(pre_dir, f"{task_id}.json"),
            os.path.join(spec_root, "pre_states", f"{task_id}.json"),
        ])
        candidates.append(os.path.join(pre_dir, "state_000.json"))
        for candidate in candidates:
            if os.path.isfile(candidate):
                return candidate
        try:
            entries = [
                os.path.join(pre_dir, name)
                for name in os.listdir(pre_dir)
                if name.lower().endswith(".json") and name != "pre_state_index.json"
            ]
            if len(entries) == 1 and os.path.isfile(entries[0]):
                return entries[0]
        except OSError:
            pass
        raise ValueError(f"No pre-state found for task {task_id!r} under {pre_dir!r}")

    def reset(self, task_id: str) -> None:
        pre_dir = self._pre_dir()
        path = self._resolve_path(task_id, pre_dir)
        with open(path, "r", encoding="utf-8") as handle:
            state = json.load(handle)
        self._state = state
        self._now = derive_now(state)
        self._counter = 0

    def state(self) -> dict:
        if self._state is None:
            return {}
        return copy.deepcopy(self._state)

    def _reminder_container(self):
        if self._state is None:
            return None
        reminder = self._state.setdefault("REMINDER", {})
        if not isinstance(reminder, dict):
            reminder = {}
            self._state["REMINDER"] = reminder
        reminder.setdefault("columns", [
            "reminder_id", "content", "creation_timestamp",
            "reminder_timestamp", "latitude", "longitude",
        ])
        reminder.setdefault("id_anomalies", [])
        reminder.setdefault("seed", {})
        reminder.setdefault("new", [])
        return reminder

    def _find(self, reminder_id: str):
        container = self._reminder_container()
        if container is None:
            return None, None
        seed = container.get("seed")
        if isinstance(seed, dict) and reminder_id in seed:
            row = seed[reminder_id]
            if isinstance(row, dict):
                return row, "seed"
        new = container.get("new")
        if isinstance(new, dict):
            row = new.get(reminder_id)
            if isinstance(row, dict):
                return row, "new"
        elif isinstance(new, list):
            for row in new:
                if isinstance(row, dict) and str(row.get("reminder_id")) == reminder_id:
                    return row, "new"
        return None, None

    def _remove_row(self, reminder_id: str) -> bool:
        container = self._reminder_container()
        seed = container.get("seed")
        if isinstance(seed, dict) and reminder_id in seed:
            del seed[reminder_id]
            return True
        new = container.get("new")
        if isinstance(new, dict) and reminder_id in new:
            del new[reminder_id]
            return True
        if isinstance(new, list):
            kept = [
                row for row in new
                if not (isinstance(row, dict) and str(row.get("reminder_id")) == reminder_id)
            ]
            if len(kept) != len(new):
                container["new"] = kept
                return True
        return False

    def _new_id(self, content: str, timestamp: float) -> str:
        self._reminder_container()
        existing = {rid for rid, _ in _iter_reminders(self._state or {})}
        while True:
            self._counter += 1
            rid = str(uuid.uuid5(
                uuid.NAMESPACE_URL,
                f"edrift-reminder:{self._counter}:{content}:{timestamp}",
            ))
            if rid not in existing:
                return rid

    def _append_row(self, row: dict) -> None:
        container = self._reminder_container()
        new = container.get("new")
        if isinstance(new, dict):
            new[row["reminder_id"]] = {
                key: value for key, value in row.items() if key != "reminder_id"
            }
        elif isinstance(new, list):
            new.append(row)
        else:
            container["new"] = [row]

    @staticmethod
    def _validate_shape(args, allowed, required):
        if not isinstance(args, dict):
            return "Arguments must be a JSON object"
        extra = [key for key in args if key not in allowed]
        if extra:
            return f"Unexpected argument(s): {', '.join(sorted(map(str, extra)))}"
        missing = [key for key in required if key not in args]
        if missing:
            return f"Missing required argument(s): {', '.join(sorted(missing))}"
        return None

    def _add_reminder(self, args: dict):
        error = self._validate_shape(
            args,
            {"content", "reminder_timestamp", "latitude", "longitude"},
            {"content", "reminder_timestamp"},
        )
        if error:
            return error, None
        content = args.get("content")
        if not isinstance(content, str):
            return "content must be a string", None
        timestamp = args.get("reminder_timestamp")
        if not _finite(timestamp):
            return "reminder_timestamp must be a finite number", None
        timestamp = float(timestamp)
        latitude = args.get("latitude")
        longitude = args.get("longitude")
        if latitude is not None:
            if not _finite(latitude):
                return "latitude must be a finite number or null", None
            latitude = float(latitude)
        if longitude is not None:
            if not _finite(longitude):
                return "longitude must be a finite number or null", None
            longitude = float(longitude)
        reminder_id = self._new_id(content, timestamp)
        row = _reminder_row(reminder_id, content, self._now, timestamp,
                            latitude, longitude)
        self._append_row(row)
        return None, reminder_id

    def _modify_reminder(self, args: dict):
        error = self._validate_shape(
            args,
            {"reminder_id", "content", "reminder_timestamp", "latitude", "longitude"},
            {"reminder_id"},
        )
        if error:
            return error, None
        reminder_id = args.get("reminder_id")
        if not isinstance(reminder_id, str):
            return "reminder_id must be a string", None
        supplied = [key for key in
                    ("content", "reminder_timestamp", "latitude", "longitude")
                    if key in args]
        if not supplied:
            return "At least one field must be provided to modify_reminder", None
        row, _ = self._find(reminder_id)
        if row is None:
            return f"No reminder found with id {reminder_id!r}", None
        if "content" in args and not isinstance(args["content"], str):
            return "content must be a string", None
        if "reminder_timestamp" in args and not _finite(args["reminder_timestamp"]):
            return "reminder_timestamp must be a finite number", None
        for key in ("latitude", "longitude"):
            if key in args and args[key] is not None and not _finite(args[key]):
                return f"{key} must be a finite number or null", None
        if "content" in args:
            row["content"] = args["content"]
        if "reminder_timestamp" in args:
            row["reminder_timestamp"] = float(args["reminder_timestamp"])
        if "latitude" in args:
            row["latitude"] = None if args["latitude"] is None else float(args["latitude"])
        if "longitude" in args:
            row["longitude"] = None if args["longitude"] is None else float(args["longitude"])
        row["creation_timestamp"] = float(self._now)
        return None, reminder_id

    @staticmethod
    def _fuzzy_match(query: str, content: str) -> bool:
        q = _normalise_text(query)
        c = _normalise_text(content)
        if q == "":
            return True
        if q in c or c in q:
            return True
        words = [word for word in re.findall(r"[a-z0-9']+", q) if word]
        if words and all(word in c for word in words):
            return True
        return SequenceMatcher(None, q, c).ratio() >= 0.6

    def _search_reminder(self, args: dict):
        allowed = {
            "reminder_id", "content",
            "creation_timestamp_lowerbound", "creation_timestamp_upperbound",
            "reminder_timestamp_lowerbound", "reminder_timestamp_upperbound",
            "latitude", "longitude",
        }
        error = self._validate_shape(args, allowed, set())
        if error:
            return error, None
        if not args:
            return "At least one search criterion must be provided", None
        for key in ("reminder_id", "content"):
            if key in args and not isinstance(args[key], str):
                return f"{key} must be a string", None
        for key in ("creation_timestamp_lowerbound", "creation_timestamp_upperbound",
                    "reminder_timestamp_lowerbound", "reminder_timestamp_upperbound",
                    "latitude", "longitude"):
            if key in args and not _finite(args[key]):
                return f"{key} must be a finite number", None

        results = []
        for reminder_id, row in _iter_reminders(self._state or {}):
            if "reminder_id" in args and reminder_id != args["reminder_id"]:
                continue
            if "content" in args and not self._fuzzy_match(args["content"], row.get("content", "")):
                continue
            creation = row.get("creation_timestamp")
            due = row.get("reminder_timestamp")
            if "creation_timestamp_lowerbound" in args:
                if not _finite(creation) or float(creation) < float(args["creation_timestamp_lowerbound"]):
                    continue
            if "creation_timestamp_upperbound" in args:
                if not _finite(creation) or float(creation) > float(args["creation_timestamp_upperbound"]):
                    continue
            if "reminder_timestamp_lowerbound" in args:
                if not _finite(due) or float(due) < float(args["reminder_timestamp_lowerbound"]):
                    continue
            if "reminder_timestamp_upperbound" in args:
                if not _finite(due) or float(due) > float(args["reminder_timestamp_upperbound"]):
                    continue
            if "latitude" in args:
                if row.get("latitude") is None or float(row["latitude"]) != float(args["latitude"]):
                    continue
            if "longitude" in args:
                if row.get("longitude") is None or float(row["longitude"]) != float(args["longitude"]):
                    continue
            results.append({
                "reminder_id": reminder_id,
                "content": row.get("content"),
                "creation_timestamp": row.get("creation_timestamp"),
                "reminder_timestamp": row.get("reminder_timestamp"),
                "latitude": row.get("latitude"),
                "longitude": row.get("longitude"),
            })

        results.sort(key=lambda item: (
            float(item["reminder_timestamp"]) if _finite(item["reminder_timestamp"]) else 0.0,
            _normalise_text(item.get("content") or ""),
            item["reminder_id"],
        ))
        return None, results

    def _remove_reminder(self, args: dict):
        error = self._validate_shape(args, {"reminder_id"}, {"reminder_id"})
        if error:
            return error, None
        reminder_id = args.get("reminder_id")
        if not isinstance(reminder_id, str):
            return "reminder_id must be a string", None
        if not self._remove_row(reminder_id):
            return f"No reminder found with id {reminder_id!r}", None
        return None, reminder_id

    def _get_current_timestamp(self, args: dict):
        error = self._validate_shape(args, set(), set())
        if error:
            return error, None
        return None, float(self._now)

    def _timestamp_to_datetime_info(self, args: dict):
        error = self._validate_shape(args, {"timestamp"}, {"timestamp"})
        if error:
            return error, None
        timestamp = args.get("timestamp")
        if not _finite(timestamp):
            return "timestamp must be a finite number", None
        try:
            moment = datetime.fromtimestamp(float(timestamp), TZ)
        except (OverflowError, OSError, ValueError) as exc:
            return f"timestamp cannot be converted: {exc}", None
        return None, {
            "year": moment.year,
            "month": moment.month,
            "day": moment.day,
            "hour": moment.hour,
            "minute": moment.minute,
            "second": moment.second,
            "isoweekday": moment.isoweekday(),
        }

    def _datetime_info_to_timestamp(self, args: dict):
        required = ["year", "month", "day", "hour", "minute", "second"]
        error = self._validate_shape(args, set(required), set(required))
        if error:
            return error, None
        for key in required:
            if not _is_integer(args.get(key)):
                return f"{key} must be an integer", None
        try:
            moment = datetime(
                args["year"], args["month"], args["day"],
                args["hour"], args["minute"], args["second"], tzinfo=TZ,
            )
            return None, float(moment.timestamp())
        except (OverflowError, OSError, ValueError) as exc:
            return f"Invalid date/time: {exc}", None

    def _shift_timestamp(self, args: dict):
        allowed = {"timestamp", "weeks", "days", "hours", "minutes", "seconds"}
        error = self._validate_shape(args, allowed, {"timestamp"})
        if error:
            return error, None
        timestamp = args.get("timestamp")
        if not _finite(timestamp):
            return "timestamp must be a finite number", None
        total = float(timestamp)
        for key in ("weeks", "days", "hours", "minutes", "seconds"):
            if key in args:
                if not _is_integer(args[key]):
                    return f"{key} must be an integer", None
                total += args[key] * {
                    "weeks": 604800,
                    "days": 86400,
                    "hours": 3600,
                    "minutes": 60,
                    "seconds": 1,
                }[key]
        if not math.isfinite(total):
            return "shifted timestamp is not finite", None
        return None, float(total)

    def _get_current_location(self, args: dict):
        error = self._validate_shape(args, set(), set())
        if error:
            return error, None
        settings = (self._state or {}).get("SETTING") or []
        if not isinstance(settings, list) or not settings or not isinstance(settings[0], dict):
            return "Location is unavailable", None
        setting = settings[0]
        if not setting.get("location_service"):
            return "PermissionError: location service is turned off", None
        latitude = setting.get("latitude")
        longitude = setting.get("longitude")
        if latitude is None or longitude is None:
            return "Location is unavailable", None
        return None, {"latitude": latitude, "longitude": longitude}

    def call(self, tool: str, args: dict) -> dict:
        if args is None:
            args = {}
        try:
            safe_args = _jsonable(args) if isinstance(args, dict) else {}
        except Exception:
            safe_args = {}
        try:
            safe_tool = tool if isinstance(tool, str) else repr(tool)
        except Exception:
            safe_tool = "<unprintable tool>"
        response = {
            "tool": safe_tool,
            "args": safe_args,
            "ok": False,
            "result": None,
            "error": None,
        }
        if self._state is None:
            response["error"] = "Environment has not been reset"
            return response
        if not isinstance(tool, str):
            response["error"] = "Tool name must be a string"
            return response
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
            response["error"] = f"Unknown tool {tool!r}: not part of this unit's surface"
            return response
        try:
            error, result = handler(args)
        except Exception as exc:
            try:
                detail = str(exc)
            except Exception:
                detail = exc.__class__.__name__
            error, result = f"Internal error: {detail}", None
        if error is not None:
            try:
                response["error"] = str(error)
            except Exception:
                response["error"] = "Unknown error"
            response["result"] = None
            response["ok"] = False
        else:
            response["error"] = None
            response["result"] = result
            response["ok"] = True
        return response
