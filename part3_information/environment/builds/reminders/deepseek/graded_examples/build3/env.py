"""Deterministic simulator for the reminder-phone evaluation environment.

The environment exposes nine tools over a JSON world state.  All clock and
location reads are derived from the pre-state (or the fixed device clock for
this task family) so tool behaviour is completely deterministic.
"""

from __future__ import annotations

import copy
import difflib
import hashlib
import json
import math
import os
import re
import uuid
from datetime import datetime, timedelta, timezone

try:
    from zoneinfo import ZoneInfo

    LOCAL_TZ = ZoneInfo("America/Los_Angeles")
except Exception:  # pragma: no cover - only used if the host lacks tzdata
    LOCAL_TZ = timezone(timedelta(hours=-7))

DEFAULT_PRE_STATES_DIR = (
    "<data>/"
    "pre_states"
)
DEFAULT_NOW = 1778862600.0  # 2026-05-15 09:30:00 America/Los_Angeles
MIN_TIMESTAMP = 0.0
MAX_TIMESTAMP = 2524604400.0  # maximum accepted by the timestamp utility

# Fallback mapping in case the index file cannot be located.  Values are
# resolved relative to either the index directory or the pre-states directory.
DEFAULT_TASK_MAP = {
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

# Deterministic UUIDs used for the first additions in an episode.  The first
# two values match the reference simulator; later ids are stable UUIDv5 values.
_REFERENCE_UUIDS = (
    "fdb4adbf-d940-4a95-9207-2b61e69b5d52",
    "bf77fb94-494c-4111-bd66-71c022d9761f",
)

_STOPWORDS = {
    "a",
    "an",
    "the",
    "for",
    "to",
    "of",
    "my",
    "your",
    "and",
    "or",
    "on",
    "in",
    "at",
    "up",
    "is",
    "are",
}


def _is_number(value) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(float(value))
    )


def _is_int(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _json_safe(value):
    """Return a JSON-serialisable copy, preserving ordinary values exactly."""
    try:
        json.dumps(value)
        return copy.deepcopy(value)
    except Exception:
        if isinstance(value, dict):
            return {str(k): _json_safe(v) for k, v in value.items()}
        if isinstance(value, (list, tuple)):
            return [_json_safe(v) for v in value]
        if isinstance(value, (str, int, float, bool)) or value is None:
            return value
        return repr(value)


def _normalise_text(text: str) -> str:
    text = text.lower().replace("\u2019", "'").replace("\u2018", "'")
    text = re.sub(r"[^a-z0-9' ]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+(?:'[a-z0-9]+)?", text.lower())


def _seq_ratio(first: str, second: str) -> float:
    """Small stdlib-only string similarity."""
    return difflib.SequenceMatcher(None, first, second).ratio()


def _fuzzy_content_match(query: str, content: str) -> bool:
    """Fuzzy content match used by search_reminder.

    Exact substring matches always qualify.  Otherwise every meaningful query
    token must be present as a fuzzy token match, which keeps searches precise
    while tolerating small typos and word-order changes.
    """
    query_norm = _normalise_text(query)
    content_norm = _normalise_text(content)
    if not query_norm:
        return not content_norm
    if query_norm in content_norm:
        return True
    if not content_norm:
        return False

    query_tokens = _tokens(query_norm)
    content_tokens = _tokens(content_norm)
    if not query_tokens or not content_tokens:
        return False

    meaningful = [tok for tok in query_tokens if tok not in _STOPWORDS]
    if not meaningful:
        meaningful = query_tokens

    def token_matches(query_token: str) -> bool:
        for content_token in content_tokens:
            if query_token == content_token:
                return True
            if (
                len(query_token) >= 3
                and len(content_token) >= 3
                and (query_token in content_token or content_token in query_token)
            ):
                return True
            if _seq_ratio(query_token, content_token) >= 0.7:
                return True
        return False

    if all(token_matches(tok) for tok in meaningful):
        return True

    # Whole-string similarity catches longer near-exact phrasings whose words
    # may not be individually distinctive.
    return _seq_ratio(query_norm, content_norm) >= 0.68


def _extract_now(state: dict | None) -> float:
    if isinstance(state, dict):
        for key in ("CURRENT_TIMESTAMP", "NOW", "current_timestamp", "now"):
            value = state.get(key)
            if _is_number(value):
                return float(value)
        setting = state.get("SETTING")
        if isinstance(setting, list) and setting and isinstance(setting[0], dict):
            for key in ("current_timestamp", "now", "timestamp"):
                value = setting[0].get(key)
                if _is_number(value):
                    return float(value)
    return DEFAULT_NOW


class Env:
    def __init__(self, pre_states_dir: str | None = None) -> None:
        self._pre_states_dir_override = pre_states_dir
        self._state: dict | None = None
        self._reset_error: str | None = None
        self._new_ids: list[str] = []
        self._id_counter = 0
        self._now = DEFAULT_NOW

    # ------------------------------------------------------------------
    # Loading / state
    # ------------------------------------------------------------------
    def _pre_states_dir(self) -> str:
        if self._pre_states_dir_override:
            return os.path.abspath(self._pre_states_dir_override)
        configured = os.environ.get("EDRIFT_PRE_STATES")
        if configured:
            return os.path.abspath(configured)
        return os.path.abspath(DEFAULT_PRE_STATES_DIR)

    def _load_index(self) -> tuple[dict, str]:
        pre_dir = self._pre_states_dir()
        candidates = [
            os.path.join(os.path.dirname(pre_dir), "pre_state_index.json"),
            os.path.join(pre_dir, "pre_state_index.json"),
        ]
        for path in candidates:
            try:
                with open(path, "r", encoding="utf-8") as handle:
                    data = json.load(handle)
                if isinstance(data, dict):
                    return data, path
            except Exception:
                continue
        return dict(DEFAULT_TASK_MAP), os.path.join(os.path.dirname(pre_dir), "pre_state_index.json")

    def _resolve_state_path(self, task_id: str) -> str | None:
        index, index_path = self._load_index()
        entry = index.get(task_id)
        if entry is None:
            return None
        if not isinstance(entry, str):
            return None
        index_dir = os.path.dirname(os.path.abspath(index_path))
        pre_dir = self._pre_states_dir()
        candidates = []
        if os.path.isabs(entry):
            candidates.append(entry)
        candidates.extend(
            [
                os.path.join(index_dir, entry),
                os.path.join(pre_dir, entry),
                os.path.join(pre_dir, os.path.basename(entry)),
                os.path.join(index_dir, "pre_states", os.path.basename(entry)),
            ]
        )
        for path in candidates:
            if os.path.isfile(path):
                return path
        return None

    def reset(self, task_id: str) -> None:
        path = self._resolve_state_path(task_id) if isinstance(task_id, str) else None
        if path is None:
            self._state = None
            self._new_ids = []
            self._id_counter = 0
            self._reset_error = f"Unknown or unavailable task_id: {task_id!r}"
            return
        try:
            with open(path, "r", encoding="utf-8") as handle:
                loaded = json.load(handle)
            if not isinstance(loaded, dict):
                raise ValueError("pre-state root must be a JSON object")
        except Exception as exc:
            self._state = None
            self._new_ids = []
            self._id_counter = 0
            self._reset_error = f"{type(exc).__name__}: {exc}"
            return

        self._state = copy.deepcopy(loaded)
        self._reset_error = None
        self._now = _extract_now(self._state)
        self._id_counter = 0
        reminder = self._state.get("REMINDER")
        new_rows = reminder.get("new", []) if isinstance(reminder, dict) else []
        if not isinstance(new_rows, list):
            new_rows = []
            if isinstance(reminder, dict):
                reminder["new"] = new_rows
        self._new_ids = [f"pre-existing-new-{i}" for i in range(len(new_rows))]

    def state(self) -> dict:
        if not isinstance(self._state, dict):
            return {}
        return copy.deepcopy(self._state)

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _response(self, tool, args, ok, result=None, error=None) -> dict:
        return {
            "tool": _json_safe(tool),
            "args": _json_safe(args),
            "ok": bool(ok),
            "result": _json_safe(result),
            "error": None if ok else str(error),
        }

    def _error(self, tool, args, message: str) -> dict:
        return self._response(tool, args, False, None, message)

    def _next_uuid(self) -> str:
        index = self._id_counter
        self._id_counter += 1
        def deterministic_uuid4(counter: int) -> str:
            digest = hashlib.sha256(
                f"edrift-reminder-{counter}".encode("utf-8")
            ).digest()[:16]
            return str(uuid.UUID(bytes=digest, version=4))

        if index < len(_REFERENCE_UUIDS):
            candidate = _REFERENCE_UUIDS[index]
        else:
            candidate = deterministic_uuid4(index)
        existing = set()
        reminder = self._state.get("REMINDER", {}) if isinstance(self._state, dict) else {}
        if isinstance(reminder, dict) and isinstance(reminder.get("seed"), dict):
            existing.update(reminder["seed"].keys())
        existing.update(self._new_ids)
        while candidate in existing:
            candidate = deterministic_uuid4(self._id_counter)
            self._id_counter += 1
        return candidate

    def _validate_args(
        self,
        tool: str,
        args: dict,
        allowed: set[str],
        required: set[str],
    ) -> str | None:
        unknown = sorted(set(args) - allowed)
        if unknown:
            return f"TypeError: Unexpected argument(s) for '{tool}': {', '.join(unknown)}"
        missing = sorted(required - set(args))
        if missing:
            return (
                f"TypeError: Missing required argument(s) for '{tool}': "
                f"{', '.join(missing)}"
            )
        return None

    def _check_str(self, tool: str, args: dict, name: str, allow_none: bool = False) -> str | None:
        value = args[name]
        if value is None and allow_none:
            return None
        if not isinstance(value, str):
            return f"TypeError: Argument '{name}' for '{tool}' must be a string"
        return None

    def _check_number(
        self, tool: str, args: dict, name: str, allow_none: bool = False
    ) -> str | None:
        value = args[name]
        if value is None and allow_none:
            return None
        if not _is_number(value):
            return f"TypeError: Argument '{name}' for '{tool}' must be a finite number"
        return None

    def _check_int(self, tool: str, args: dict, name: str) -> str | None:
        if not _is_int(args[name]):
            return f"TypeError: Argument '{name}' for '{tool}' must be an integer"
        return None

    def _check_timestamp_range(self, name: str, value: float) -> str | None:
        if value > MAX_TIMESTAMP:
            return (
                f"ValueError: Parameter '{name}' is larger than its valid range "
                f"maximum of {MAX_TIMESTAMP}."
            )
        if value < MIN_TIMESTAMP:
            return (
                f"ValueError: Parameter '{name}' is smaller than its valid range "
                f"minimum of {MIN_TIMESTAMP}."
            )
        return None

    def _reminder_table(self):
        if not isinstance(self._state, dict):
            return None, None
        reminder = self._state.get("REMINDER")
        if not isinstance(reminder, dict):
            return None, None
        seed = reminder.get("seed")
        new = reminder.get("new")
        if not isinstance(seed, dict) or not isinstance(new, list):
            return None, None
        return seed, new

    def _all_reminder_entries(self) -> list[tuple[str, dict]]:
        seed, new = self._reminder_table()
        if seed is None or new is None:
            return []
        entries: list[tuple[str, dict]] = []
        for rid, row in seed.items():
            if isinstance(row, dict):
                entries.append((rid, row))
        for index, row in enumerate(new):
            if not isinstance(row, dict):
                continue
            rid = (
                self._new_ids[index]
                if index < len(self._new_ids)
                else f"new-{index}"
            )
            entries.append((rid, row))
        return entries

    def _find_reminder(self, reminder_id: str):
        seed, new = self._reminder_table()
        if seed is None or new is None:
            return None, None, "NoDataError: Reminder storage is unavailable"
        in_seed = reminder_id in seed and isinstance(seed.get(reminder_id), dict)
        new_indices = []
        for index, row in enumerate(new):
            if index < len(self._new_ids) and self._new_ids[index] == reminder_id:
                new_indices.append(index)
        if in_seed and new_indices:
            return None, None, f"DuplicateError: Multiple reminders found with id '{reminder_id}'"
        if len(new_indices) > 1:
            return None, None, f"DuplicateError: Multiple reminders found with id '{reminder_id}'"
        if in_seed:
            return "seed", reminder_id, None
        if new_indices:
            return "new", new_indices[0], None
        return None, None, f"NoDataError: No reminder found with id '{reminder_id}'"

    # ------------------------------------------------------------------
    # Tool implementations
    # ------------------------------------------------------------------
    def _tool_add_reminder(self, args: dict) -> dict:
        content = args["content"]
        reminder_timestamp = float(args["reminder_timestamp"])
        latitude = (
            None if args.get("latitude") is None else float(args["latitude"])
        )
        longitude = (
            None if args.get("longitude") is None else float(args["longitude"])
        )
        seed, new = self._reminder_table()
        if seed is None or new is None:
            return self._error("add_reminder", args, "NoDataError: Reminder storage is unavailable")
        new_id = self._next_uuid()
        row = {
            "content": content,
            "creation_timestamp": float(self._now),
            "reminder_timestamp": reminder_timestamp,
            "latitude": latitude,
            "longitude": longitude,
        }
        new.append(row)
        self._new_ids.append(new_id)
        return self._response("add_reminder", args, True, new_id, None)

    def _tool_modify_reminder(self, args: dict) -> dict:
        reminder_id = args["reminder_id"]
        sentinel = object()
        content = args.get("content", sentinel)
        reminder_timestamp = args.get("reminder_timestamp", sentinel)
        latitude = args.get("latitude", sentinel)
        longitude = args.get("longitude", sentinel)
        if (
            content is sentinel
            and reminder_timestamp is sentinel
            and latitude is sentinel
            and longitude is sentinel
        ):
            return self._error(
                "modify_reminder",
                args,
                "ValueError: No update information given. At least one new field "
                "should be provided among [content, reminder_timestamp, latitude, "
                "longitude] in order to modify reminder",
            )
        if content is not sentinel and not isinstance(content, str):
            return self._error(
                "modify_reminder", args,
                "TypeError: Argument 'content' for 'modify_reminder' must be a string",
            )
        if reminder_timestamp is not sentinel and not _is_number(reminder_timestamp):
            return self._error(
                "modify_reminder", args,
                "TypeError: Argument 'reminder_timestamp' for 'modify_reminder' must be a finite number",
            )
        for name, value in (("latitude", latitude), ("longitude", longitude)):
            if value is not sentinel and value is not None and not _is_number(value):
                return self._error(
                    "modify_reminder", args,
                    f"TypeError: Argument '{name}' for 'modify_reminder' must be a finite number or null",
                )

        location, key, error = self._find_reminder(reminder_id)
        if error:
            return self._error("modify_reminder", args, error)
        seed, new = self._reminder_table()
        row = seed[key] if location == "seed" else new[key]
        if content is not sentinel:
            row["content"] = content
        if reminder_timestamp is not sentinel:
            row["reminder_timestamp"] = float(reminder_timestamp)
        if latitude is not sentinel:
            row["latitude"] = None if latitude is None else float(latitude)
        if longitude is not sentinel:
            row["longitude"] = None if longitude is None else float(longitude)
        row["creation_timestamp"] = float(self._now)
        return self._response("modify_reminder", args, True, None, None)

    def _tool_search_reminder(self, args: dict) -> dict:
        criteria = [
            "reminder_id",
            "content",
            "creation_timestamp_lowerbound",
            "creation_timestamp_upperbound",
            "reminder_timestamp_lowerbound",
            "reminder_timestamp_upperbound",
            "latitude",
            "longitude",
        ]
        if not any(name in args for name in criteria):
            return self._error(
                "search_reminder",
                args,
                "ValueError: No search criteria are given. At least one search "
                "criteria should be provided among ('reminder_id', 'content', "
                "'creation_timestamp', 'creation_timestamp', 'reminder_timestamp', "
                "'reminder_timestamp', 'latitude', 'longitude')",
            )
        seed, new = self._reminder_table()
        if seed is None or new is None:
            return self._error(
                "search_reminder", args, "NoDataError: Reminder storage is unavailable"
            )
        for name in ("reminder_id", "content"):
            if name in args and not isinstance(args[name], str):
                return self._error(
                    "search_reminder", args,
                    f"TypeError: Argument '{name}' for 'search_reminder' must be a string",
                )
        for name in (
            "creation_timestamp_lowerbound",
            "creation_timestamp_upperbound",
            "reminder_timestamp_lowerbound",
            "reminder_timestamp_upperbound",
            "latitude",
            "longitude",
        ):
            if name in args and not _is_number(args[name]):
                return self._error(
                    "search_reminder", args,
                    f"TypeError: Argument '{name}' for 'search_reminder' must be a finite number",
                )

        entries = self._all_reminder_entries()
        results = []
        for reminder_id, row in entries:
            if "reminder_id" in args and reminder_id != args["reminder_id"]:
                continue
            if "content" in args and not _fuzzy_content_match(
                args["content"], str(row.get("content", ""))
            ):
                continue
            creation = row.get("creation_timestamp")
            reminder_ts = row.get("reminder_timestamp")
            if "creation_timestamp_lowerbound" in args:
                if not _is_number(creation) or float(creation) < float(
                    args["creation_timestamp_lowerbound"]
                ):
                    continue
            if "creation_timestamp_upperbound" in args:
                if not _is_number(creation) or float(creation) > float(
                    args["creation_timestamp_upperbound"]
                ):
                    continue
            if "reminder_timestamp_lowerbound" in args:
                if not _is_number(reminder_ts) or float(reminder_ts) < float(
                    args["reminder_timestamp_lowerbound"]
                ):
                    continue
            if "reminder_timestamp_upperbound" in args:
                if not _is_number(reminder_ts) or float(reminder_ts) > float(
                    args["reminder_timestamp_upperbound"]
                ):
                    continue
            if "latitude" in args:
                value = row.get("latitude")
                if not _is_number(value) or float(value) != float(args["latitude"]):
                    continue
            if "longitude" in args:
                value = row.get("longitude")
                if not _is_number(value) or float(value) != float(args["longitude"]):
                    continue
            results.append(
                {
                    "reminder_id": reminder_id,
                    "content": row.get("content"),
                    "creation_timestamp": row.get("creation_timestamp"),
                    "reminder_timestamp": row.get("reminder_timestamp"),
                    "latitude": row.get("latitude"),
                    "longitude": row.get("longitude"),
                }
            )
        return self._response("search_reminder", args, True, results, None)

    def _tool_remove_reminder(self, args: dict) -> dict:
        reminder_id = args["reminder_id"]
        location, key, error = self._find_reminder(reminder_id)
        if error:
            return self._error("remove_reminder", args, error)
        seed, new = self._reminder_table()
        if location == "seed":
            del seed[key]
        else:
            index = int(key)
            del new[index]
            if index < len(self._new_ids):
                del self._new_ids[index]
        return self._response("remove_reminder", args, True, reminder_id, None)

    def _tool_get_current_timestamp(self, args: dict) -> dict:
        return self._response(
            "get_current_timestamp", args, True, float(self._now), None
        )

    def _tool_timestamp_to_datetime_info(self, args: dict) -> dict:
        timestamp = float(args["timestamp"])
        range_error = self._check_timestamp_range("timestamp", timestamp)
        if range_error:
            return self._error("timestamp_to_datetime_info", args, range_error)
        try:
            dt = datetime.fromtimestamp(timestamp, LOCAL_TZ)
        except Exception as exc:
            return self._error(
                "timestamp_to_datetime_info", args,
                f"ValueError: {exc}",
            )
        result = {
            "year": dt.year,
            "month": dt.month,
            "day": dt.day,
            "hour": dt.hour,
            "minute": dt.minute,
            "second": dt.second,
            "isoweekday": dt.isoweekday(),
        }
        return self._response("timestamp_to_datetime_info", args, True, result, None)

    def _tool_datetime_info_to_timestamp(self, args: dict) -> dict:
        try:
            dt = datetime(
                int(args["year"]),
                int(args["month"]),
                int(args["day"]),
                int(args["hour"]),
                int(args["minute"]),
                int(args["second"]),
                tzinfo=LOCAL_TZ,
            )
            timestamp = float(dt.timestamp())
        except Exception as exc:
            return self._error(
                "datetime_info_to_timestamp", args,
                f"ValueError: {exc}",
            )
        range_error = self._check_timestamp_range("timestamp", timestamp)
        if range_error:
            return self._error("datetime_info_to_timestamp", args, range_error)
        return self._response(
            "datetime_info_to_timestamp", args, True, timestamp, None
        )

    def _tool_shift_timestamp(self, args: dict) -> dict:
        timestamp = float(args["timestamp"])
        weeks = int(args.get("weeks", 0))
        days = int(args.get("days", 0))
        hours = int(args.get("hours", 0))
        minutes = int(args.get("minutes", 0))
        seconds = int(args.get("seconds", 0))
        shifted = float(
            timestamp
            + weeks * 604800
            + days * 86400
            + hours * 3600
            + minutes * 60
            + seconds
        )
        return self._response("shift_timestamp", args, True, shifted, None)

    def _tool_get_current_location(self, args: dict) -> dict:
        if not isinstance(self._state, dict):
            return self._error(
                "get_current_location", args,
                "RuntimeError: Environment is not initialized",
            )
        settings = self._state.get("SETTING")
        if not isinstance(settings, list) or not settings or not isinstance(
            settings[0], dict
        ):
            return self._error(
                "get_current_location", args,
                "NoDataError: Device settings are unavailable",
            )
        setting = settings[0]
        if setting.get("location_service") is not True:
            return self._error(
                "get_current_location",
                args,
                "PermissionError: location_service is not turned on, we are not allowed to access current location",
            )
        latitude = setting.get("latitude")
        longitude = setting.get("longitude")
        if not _is_number(latitude) or not _is_number(longitude):
            return self._error(
                "get_current_location", args,
                "NoDataError: Current location coordinates are unavailable",
            )
        return self._response(
            "get_current_location",
            args,
            True,
            {"latitude": float(latitude), "longitude": float(longitude)},
            None,
        )

    # ------------------------------------------------------------------
    # Dispatch
    # ------------------------------------------------------------------
    def call(self, tool: str, args: dict) -> dict:
        if not isinstance(args, dict):
            return self._error(tool, args, "TypeError: Tool arguments must be a dictionary")
        if not isinstance(tool, str):
            return self._error(tool, args, f"Unknown tool {tool!r}: not part of this unit's surface")
        if self._state is None:
            return self._error(
                tool,
                args,
                "RuntimeError: Environment is not initialized. Call reset(task_id) first."
                + (f" ({self._reset_error})" if self._reset_error else ""),
            )

        handlers = {
            "add_reminder": (
                {"content", "reminder_timestamp", "latitude", "longitude"},
                {"content", "reminder_timestamp"},
                self._tool_add_reminder,
            ),
            "modify_reminder": (
                {"reminder_id", "content", "reminder_timestamp", "latitude", "longitude"},
                {"reminder_id"},
                self._tool_modify_reminder,
            ),
            "search_reminder": (
                {
                    "reminder_id",
                    "content",
                    "creation_timestamp_lowerbound",
                    "creation_timestamp_upperbound",
                    "reminder_timestamp_lowerbound",
                    "reminder_timestamp_upperbound",
                    "latitude",
                    "longitude",
                },
                set(),
                self._tool_search_reminder,
            ),
            "remove_reminder": (
                {"reminder_id"},
                {"reminder_id"},
                self._tool_remove_reminder,
            ),
            "get_current_timestamp": (set(), set(), self._tool_get_current_timestamp),
            "timestamp_to_datetime_info": (
                {"timestamp"},
                {"timestamp"},
                self._tool_timestamp_to_datetime_info,
            ),
            "datetime_info_to_timestamp": (
                {"year", "month", "day", "hour", "minute", "second"},
                {"year", "month", "day", "hour", "minute", "second"},
                self._tool_datetime_info_to_timestamp,
            ),
            "shift_timestamp": (
                {"timestamp", "weeks", "days", "hours", "minutes", "seconds"},
                {"timestamp"},
                self._tool_shift_timestamp,
            ),
            "get_current_location": (set(), set(), self._tool_get_current_location),
        }

        if tool not in handlers:
            return self._error(
                tool,
                args,
                f"Unknown tool '{tool}': not part of this unit's surface",
            )
        allowed, required, handler = handlers[tool]
        try:
            validation_error = self._validate_args(tool, args, allowed, required)
            if validation_error:
                return self._error(tool, args, validation_error)

            # Type checks shared across tools.
            if tool == "add_reminder":
                for name in ("content",):
                    err = self._check_str(tool, args, name)
                    if err:
                        return self._error(tool, args, err)
                for name in ("reminder_timestamp",):
                    err = self._check_number(tool, args, name)
                    if err:
                        return self._error(tool, args, err)
                for name in ("latitude", "longitude"):
                    if name in args:
                        err = self._check_number(tool, args, name, allow_none=True)
                        if err:
                            return self._error(tool, args, err)
            elif tool == "modify_reminder":
                err = self._check_str(tool, args, "reminder_id")
                if err:
                    return self._error(tool, args, err)
            elif tool == "remove_reminder":
                err = self._check_str(tool, args, "reminder_id")
                if err:
                    return self._error(tool, args, err)
            elif tool == "timestamp_to_datetime_info":
                err = self._check_number(tool, args, "timestamp")
                if err:
                    return self._error(tool, args, err)
            elif tool == "shift_timestamp":
                err = self._check_number(tool, args, "timestamp")
                if err:
                    return self._error(tool, args, err)
                for name in ("weeks", "days", "hours", "minutes", "seconds"):
                    if name in args:
                        err = self._check_int(tool, args, name)
                        if err:
                            return self._error(tool, args, err)
            elif tool == "datetime_info_to_timestamp":
                for name in ("year", "month", "day", "hour", "minute", "second"):
                    err = self._check_int(tool, args, name)
                    if err:
                        return self._error(tool, args, err)

            return handler(args)
        except Exception as exc:  # never let a malformed call crash the simulator
            return self._error(tool, args, f"{type(exc).__name__}: {exc}")
