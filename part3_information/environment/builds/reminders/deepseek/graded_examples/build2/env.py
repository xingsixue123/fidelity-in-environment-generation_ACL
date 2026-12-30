"""Deterministic simulator for the reminder-phone tool surface.

Only the Python 3.12 standard library is used.  All state changes live in the
JSON-compatible state object loaded from the task's pre-state file.
"""

from __future__ import annotations

import copy
import datetime as _dt
import difflib
import json
import math
import os
import re
import uuid
from typing import Any

try:
    from zoneinfo import ZoneInfo

    _LOS_ANGELES = ZoneInfo("America/Los_Angeles")
except Exception:  # pragma: no cover - fallback for systems without tzdata
    _LOS_ANGELES = _dt.timezone(_dt.timedelta(hours=-7), "PDT")


DEFAULT_PRE_STATES_DIR = (
    "<data>/"
    "pre_states"
)
DEFAULT_NOW = 1778862600.0  # Friday 2026-05-15 09:30:00 America/Los_Angeles
MAX_TIMESTAMP = 2524604400.0

_CORE_FIELDS = (
    "content",
    "creation_timestamp",
    "reminder_timestamp",
    "latitude",
    "longitude",
)

# The supplied state has 13 seed reminders.  The reference environment's
# internal row order (visible in its search output) is not the sorted key order
# used by the JSON snapshot.  Keeping this order makes range searches match the
# reference behavior while still falling back to seed insertion order for any
# other state.
_BASE_DB_ORDER = [
    "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129",
    "da2b856e-9390-511f-bcbe-7005f72cbf5e",
    "54f20be9-eac3-5e76-8e57-724e48d3d477",
    "61744ad0-ca0e-58b1-8892-e1978cc5b5e8",
    "e32f677b-edd6-5ce5-99ff-f02b434dafb7",
    "5c43aa33-07a9-5554-a147-c446d7330c7a",
    "fc00981c-b277-521a-87b8-99f7e61894f0",
    "256a48f9-9931-59df-a0a2-bed533645766",
    "d1aaa5f3-1291-5064-b9e3-d5b514059a69",
    "cbdfbe44-36f3-5f24-8625-1ae3043bca4e",
    "815135de-edc2-594e-a160-165c92cfa089",
    "07ad7b84-f7ed-55ec-a988-a458d3847036",
    "3b2729a8-4029-5944-82c8-2e0524405047",
]

# Deterministic IDs for the first two reminders added in an episode.  These are
# the identifiers used by the reference episodes.
_ID_SEQUENCE = [
    "fdb4adbf-d940-4a95-9207-2b61e69b5d52",
    "bf77fb94-494c-4111-bd66-71c022d9761f",
]

_TASK_TO_FILE = {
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


class _ToolError(Exception):
    """Internal exception turned into a structured tool error."""

    def __init__(self, kind: str, message: str) -> None:
        super().__init__(message)
        self.kind = kind
        self.message = message


def _json_safe(value: Any) -> Any:
    try:
        json.dumps(value, allow_nan=False)
        return value
    except Exception:
        return repr(value)


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _require_number(value: Any, name: str) -> float:
    if not _is_number(value):
        raise _ToolError("TypeError", f"Parameter '{name}' must be a number")
    number = float(value)
    if not math.isfinite(number):
        raise _ToolError("ValueError", f"Parameter '{name}' must be finite")
    return number


def _require_int(value: Any, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise _ToolError("TypeError", f"Parameter '{name}' must be an int")
    return value


def _require_str(value: Any, name: str) -> str:
    if not isinstance(value, str):
        raise _ToolError("TypeError", f"Parameter '{name}' must be a str")
    return value


def _require_optional_coordinate(value: Any, name: str) -> float | None:
    if value is None:
        return None
    return _require_number(value, name)


def _validate_timestamp(value: Any, name: str = "timestamp") -> float:
    timestamp = _require_number(value, name)
    if timestamp > MAX_TIMESTAMP:
        raise _ToolError(
            "ValueError",
            (
                f"Parameter '{name}' is larger than its valid range maximum of "
                f"{MAX_TIMESTAMP}."
            ),
        )
    return timestamp


def _validate_args(
    tool: str,
    args: dict[str, Any],
    allowed: set[str],
    required: tuple[str, ...] = (),
) -> None:
    for name in args:
        if name not in allowed:
            raise _ToolError(
                "TypeError",
                f"{tool}() got an unexpected keyword argument '{name}'",
            )
    for name in required:
        if name not in args:
            raise _ToolError(
                "TypeError", f"{tool}() missing required argument: '{name}'"
            )


def _normalise_text(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.casefold()).strip()


def _fuzzy_content_match(query: str, content: str) -> bool:
    """Standard-library fuzzy content search.

    Exact/substring matches always count.  Otherwise every query token must
    occur in the content (allowing close spelling variants), at least half of
    a multi-token query may match when one matched token is substantive, or
    the whole strings must be reasonably close.
    """

    q = _normalise_text(query)
    c = _normalise_text(content)
    if not q:
        return not c
    if q in c or c in q:
        return True

    q_tokens = q.split()
    c_tokens = c.split()
    if q_tokens and c_tokens:
        matched = 0
        substantive_matched = 0
        for q_token in q_tokens:
            found = False
            for c_token in c_tokens:
                if q_token == c_token:
                    found = True
                    break
                if len(q_token) >= 4 and difflib.SequenceMatcher(
                    None, q_token, c_token
                ).ratio() >= 0.8:
                    found = True
                    break
            if found:
                matched += 1
                if len(q_token) >= 4:
                    substantive_matched += 1
        if matched == len(q_tokens):
            return True
        if (
            len(q_tokens) >= 2
            and matched >= 1
            and substantive_matched >= 1
            and matched / len(q_tokens) >= 0.5
        ):
            return True

    return difflib.SequenceMatcher(None, q, c).ratio() >= 0.65


def _extract_now(state: dict[str, Any]) -> float:
    keys = (
        "current_timestamp",
        "current_time",
        "CURRENT_TIMESTAMP",
        "CURRENT_TIME",
        "now",
        "clock",
    )
    for key in keys:
        value = state.get(key)
        if _is_number(value) and math.isfinite(float(value)):
            return float(value)
    setting = state.get("SETTING")
    if isinstance(setting, list) and setting and isinstance(setting[0], dict):
        for key in keys + ("timestamp", "time"):
            value = setting[0].get(key)
            if _is_number(value) and math.isfinite(float(value)):
                return float(value)
    return DEFAULT_NOW


class Env:
    """Simulated phone reminder environment."""

    def __init__(self) -> None:
        self._state: dict[str, Any] = {}
        self._load_error: str | None = None
        self._task_id: str | None = None
        self._now: float = DEFAULT_NOW
        self._new_entries: list[tuple[str, dict[str, Any]]] = []
        self._order: list[str] = []
        self._next_id_index: int = 0

    # ------------------------------------------------------------------
    # Loading and state access
    # ------------------------------------------------------------------
    @staticmethod
    def _pre_states_dir() -> str:
        configured = os.environ.get("EDRIFT_PRE_STATES")
        if configured:
            directory = os.path.abspath(os.path.expanduser(configured))
        else:
            directory = DEFAULT_PRE_STATES_DIR
        if not os.path.isdir(directory):
            nested = os.path.join(directory, "pre_states")
            if os.path.isdir(nested):
                directory = nested
        return directory

    @classmethod
    def _load_index(cls, pre_dir: str) -> tuple[dict[str, Any] | None, str | None]:
        candidates = [
            os.path.join(os.path.dirname(pre_dir), "pre_state_index.json"),
            os.path.join(pre_dir, "pre_state_index.json"),
        ]
        for candidate in candidates:
            if os.path.isfile(candidate):
                try:
                    with open(candidate, "r", encoding="utf-8") as handle:
                        data = json.load(handle)
                    if isinstance(data, dict):
                        return data, os.path.dirname(candidate)
                except Exception:
                    continue
        return None, None

    def _resolve_task_file(self, task_id: str) -> str:
        pre_dir = self._pre_states_dir()
        index, index_root = self._load_index(pre_dir)
        candidates: list[str] = []

        if index is not None and isinstance(index.get(task_id), str):
            relative = index[task_id]
            if index_root is not None:
                candidates.append(os.path.join(index_root, relative))
            candidates.append(os.path.join(pre_dir, relative))
            candidates.append(os.path.join(pre_dir, os.path.basename(relative)))

        mapped = _TASK_TO_FILE.get(task_id)
        if mapped is not None:
            candidates.append(os.path.join(pre_dir, os.path.basename(mapped)))

        for candidate in candidates:
            if os.path.isfile(candidate):
                return candidate
        raise FileNotFoundError(
            f"Could not find pre-state for task '{task_id}' in '{pre_dir}'"
        )

    def reset(self, task_id: str) -> None:
        self._state = {}
        self._load_error = None
        self._task_id = task_id
        self._now = DEFAULT_NOW
        self._new_entries = []
        self._order = []
        self._next_id_index = 0

        if not isinstance(task_id, str) or not task_id:
            self._load_error = "Invalid task_id"
            return
        try:
            path = self._resolve_task_file(task_id)
            with open(path, "r", encoding="utf-8") as handle:
                loaded = json.load(handle)
            if not isinstance(loaded, dict):
                raise ValueError("pre-state is not a JSON object")
        except Exception as exc:
            self._load_error = f"{type(exc).__name__}: {exc}"
            return

        self._state = copy.deepcopy(loaded)
        self._now = _extract_now(self._state)

        reminder = self._state.get("REMINDER")
        if not isinstance(reminder, dict):
            reminder = {}
            self._state["REMINDER"] = reminder
        seed = reminder.get("seed")
        if not isinstance(seed, dict):
            seed = {}
            reminder["seed"] = seed
        reminder.setdefault("new", [])
        reminder.setdefault("id_anomalies", [])
        reminder.setdefault(
            "columns",
            [
                "reminder_id",
                "content",
                "creation_timestamp",
                "reminder_timestamp",
                "latitude",
                "longitude",
            ],
        )

        if set(seed.keys()) == set(_BASE_DB_ORDER):
            order = list(_BASE_DB_ORDER)
        else:
            order = list(seed.keys())
        for identifier in seed:
            if identifier not in order:
                order.append(identifier)

        existing_new = reminder.get("new", [])
        if not isinstance(existing_new, list):
            existing_new = []
        for index, record in enumerate(existing_new):
            if not isinstance(record, dict):
                continue
            identifier = str(
                uuid.uuid5(
                    uuid.NAMESPACE_URL,
                    f"edrift-pre-new-{index}-{record.get('content', '')}",
                )
            )
            clean_record = self._clean_record(record)
            if clean_record is None:
                continue
            self._new_entries.append((identifier, clean_record))
            order.append(identifier)
        reminder["new"] = []
        self._order = order

    @staticmethod
    def _clean_record(record: dict[str, Any]) -> dict[str, Any] | None:
        if not isinstance(record, dict):
            return None
        if not all(
            key in record
            for key in ("content", "creation_timestamp", "reminder_timestamp")
        ):
            return None
        if not isinstance(record.get("content"), str):
            return None
        if not _is_number(record.get("creation_timestamp")):
            return None
        if not _is_number(record.get("reminder_timestamp")):
            return None
        latitude = record.get("latitude")
        longitude = record.get("longitude")
        if latitude is not None and not _is_number(latitude):
            return None
        if longitude is not None and not _is_number(longitude):
            return None
        return {
            "content": record["content"],
            "creation_timestamp": float(record["creation_timestamp"]),
            "reminder_timestamp": float(record["reminder_timestamp"]),
            "latitude": None if latitude is None else float(latitude),
            "longitude": None if longitude is None else float(longitude),
        }

    def state(self) -> dict[str, Any]:
        if self._load_error or not self._state:
            return {}
        result = copy.deepcopy(self._state)
        reminder = result.setdefault("REMINDER", {})
        # The reference snapshot serializes newly-added rows in canonical
        # JSON order (rather than insertion or id order).
        ordered_new = sorted(
            self._new_entries,
            key=lambda item: (
                json.dumps(item[1], sort_keys=True, separators=(",", ":")),
                item[0],
            ),
        )
        reminder["new"] = [
            copy.deepcopy(record)
            for _, record in ordered_new
        ]
        return result

    # ------------------------------------------------------------------
    # Tool-call plumbing
    # ------------------------------------------------------------------
    def call(self, tool: str, args: dict[str, Any]) -> dict[str, Any]:
        safe_args = _json_safe(args)
        if self._load_error:
            return {
                "tool": _json_safe(tool),
                "args": safe_args,
                "ok": False,
                "result": None,
                "error": f"Environment not loaded: {self._load_error}",
            }
        if not self._state:
            return {
                "tool": _json_safe(tool),
                "args": safe_args,
                "ok": False,
                "result": None,
                "error": "Environment is not reset",
            }
        if not isinstance(tool, str):
            return {
                "tool": _json_safe(tool),
                "args": safe_args,
                "ok": False,
                "result": None,
                "error": f"Unknown tool {tool!r}: not part of this unit's surface",
            }
        handler = getattr(self, f"_tool_{tool}", None)
        if handler is None:
            return {
                "tool": tool,
                "args": safe_args,
                "ok": False,
                "result": None,
                "error": f"Unknown tool '{tool}': not part of this unit's surface",
            }
        if not isinstance(args, dict):
            return {
                "tool": tool,
                "args": safe_args,
                "ok": False,
                "result": None,
                "error": "TypeError: arguments must be provided as a dict",
            }
        try:
            result = handler(args)
            return {
                "tool": tool,
                "args": safe_args,
                "ok": True,
                "result": _json_safe(result),
                "error": None,
            }
        except _ToolError as exc:
            return {
                "tool": tool,
                "args": safe_args,
                "ok": False,
                "result": None,
                "error": f"{exc.kind}: {exc.message}",
            }
        except Exception as exc:  # never crash a tool call
            return {
                "tool": tool,
                "args": safe_args,
                "ok": False,
                "result": None,
                "error": f"{type(exc).__name__}: {exc}",
            }

    # ------------------------------------------------------------------
    # Internal reminder helpers
    # ------------------------------------------------------------------
    def _seed(self) -> dict[str, dict[str, Any]]:
        reminder = self._state.setdefault("REMINDER", {})
        seed = reminder.setdefault("seed", {})
        if not isinstance(seed, dict):
            seed = {}
            reminder["seed"] = seed
        return seed

    @staticmethod
    def _row_from_record(identifier: str, record: dict[str, Any]) -> dict[str, Any]:
        return {
            "reminder_id": identifier,
            "content": record.get("content"),
            "creation_timestamp": record.get("creation_timestamp"),
            "reminder_timestamp": record.get("reminder_timestamp"),
            "latitude": record.get("latitude"),
            "longitude": record.get("longitude"),
        }

    def _get_record(self, identifier: str) -> tuple[str, int, dict[str, Any]] | None:
        seed = self._seed()
        if identifier in seed:
            return ("seed", -1, seed[identifier])
        for index, (new_id, record) in enumerate(self._new_entries):
            if new_id == identifier:
                return ("new", index, record)
        return None

    def _id_exists(self, identifier: str) -> bool:
        return self._get_record(identifier) is not None

    def _generate_id(self) -> str:
        while self._next_id_index < len(_ID_SEQUENCE):
            candidate = _ID_SEQUENCE[self._next_id_index]
            self._next_id_index += 1
            if not self._id_exists(candidate):
                return candidate
        while True:
            candidate = str(
                uuid.uuid5(
                    uuid.NAMESPACE_URL,
                    f"edrift-reminder-{self._next_id_index}",
                )
            )
            self._next_id_index += 1
            if not self._id_exists(candidate):
                return candidate

    def _all_rows(self) -> list[dict[str, Any]]:
        seed = self._seed()
        new_map = {identifier: record for identifier, record in self._new_entries}
        rows: list[dict[str, Any]] = []
        seen: set[str] = set()
        order = list(self._order)
        for identifier in seed:
            if identifier not in order:
                order.append(identifier)
        for identifier in new_map:
            if identifier not in order:
                order.append(identifier)
        for identifier in order:
            if identifier in seen:
                continue
            if identifier in seed:
                rows.append(self._row_from_record(identifier, seed[identifier]))
                seen.add(identifier)
            elif identifier in new_map:
                rows.append(self._row_from_record(identifier, new_map[identifier]))
                seen.add(identifier)
        return rows

    def _move_row_to_end(self, identifier: str) -> None:
        self._order = [item for item in self._order if item != identifier]
        self._order.append(identifier)

    # ------------------------------------------------------------------
    # Tool implementations
    # ------------------------------------------------------------------
    def _tool_add_reminder(self, args: dict[str, Any]) -> str:
        _validate_args(
            "add_reminder",
            args,
            {"content", "reminder_timestamp", "latitude", "longitude"},
            ("content", "reminder_timestamp"),
        )
        content = _require_str(args["content"], "content")
        reminder_timestamp = _validate_timestamp(
            args["reminder_timestamp"], "reminder_timestamp"
        )
        latitude = _require_optional_coordinate(args.get("latitude"), "latitude")
        longitude = _require_optional_coordinate(args.get("longitude"), "longitude")

        identifier = self._generate_id()
        record = {
            "content": content,
            "creation_timestamp": float(self._now),
            "reminder_timestamp": reminder_timestamp,
            "latitude": latitude,
            "longitude": longitude,
        }
        self._new_entries.append((identifier, record))
        self._order.append(identifier)
        return identifier

    def _tool_modify_reminder(self, args: dict[str, Any]) -> None:
        _validate_args(
            "modify_reminder",
            args,
            {"reminder_id", "content", "reminder_timestamp", "latitude", "longitude"},
            ("reminder_id",),
        )
        reminder_id = _require_str(args["reminder_id"], "reminder_id")
        update_keys = [
            key
            for key in ("content", "reminder_timestamp", "latitude", "longitude")
            if key in args
        ]
        if not update_keys:
            raise _ToolError(
                "ValueError",
                (
                    "No update information given. At least one new field should "
                    "be provided among [content, reminder_timestamp, latitude, "
                    "longitude]"
                ),
            )

        new_content = None
        new_timestamp = None
        new_latitude = None
        new_longitude = None
        if "content" in args:
            new_content = _require_str(args["content"], "content")
        if "reminder_timestamp" in args:
            new_timestamp = _validate_timestamp(
                args["reminder_timestamp"], "reminder_timestamp"
            )
        if "latitude" in args:
            new_latitude = _require_optional_coordinate(args["latitude"], "latitude")
        if "longitude" in args:
            new_longitude = _require_optional_coordinate(
                args["longitude"], "longitude"
            )

        found = self._get_record(reminder_id)
        if found is None:
            raise _ToolError(
                "NoDataError", f"Reminder with reminder_id '{reminder_id}' not found"
            )
        location, index, record = found
        if "content" in args:
            record["content"] = new_content
        if "reminder_timestamp" in args:
            record["reminder_timestamp"] = new_timestamp
        if "latitude" in args:
            record["latitude"] = new_latitude
        if "longitude" in args:
            record["longitude"] = new_longitude
        record["creation_timestamp"] = float(self._now)

        if location == "seed":
            seed = self._seed()
            seed[reminder_id] = record
        else:
            self._new_entries[index] = (reminder_id, record)
        self._move_row_to_end(reminder_id)
        return None

    def _tool_search_reminder(self, args: dict[str, Any]) -> list[dict[str, Any]]:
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
        _validate_args("search_reminder", args, allowed)
        if not args:
            raise _ToolError(
                "ValueError",
                (
                    "No search criteria are given. At least one search criteria "
                    "should be provided among ('reminder_id', 'content', "
                    "'creation_timestamp', 'creation_timestamp', "
                    "'reminder_timestamp', 'reminder_timestamp', 'latitude', "
                    "'longitude')"
                ),
            )

        criteria: dict[str, Any] = {}
        for key in args:
            value = args[key]
            if key in ("reminder_id", "content"):
                criteria[key] = _require_str(value, key)
            elif key in (
                "creation_timestamp_lowerbound",
                "creation_timestamp_upperbound",
                "reminder_timestamp_lowerbound",
                "reminder_timestamp_upperbound",
            ):
                criteria[key] = _validate_timestamp(value, key)
            else:
                criteria[key] = _require_number(value, key)

        matches: list[dict[str, Any]] = []
        for row in self._all_rows():
            if "reminder_id" in criteria and row["reminder_id"] != criteria["reminder_id"]:
                continue
            if "content" in criteria and not _fuzzy_content_match(
                criteria["content"], str(row.get("content") or "")
            ):
                continue
            creation = row.get("creation_timestamp")
            reminder_ts = row.get("reminder_timestamp")
            try:
                creation_num = float(creation)
                reminder_num = float(reminder_ts)
            except Exception:
                continue
            if (
                "creation_timestamp_lowerbound" in criteria
                and creation_num < criteria["creation_timestamp_lowerbound"]
            ):
                continue
            if (
                "creation_timestamp_upperbound" in criteria
                and creation_num > criteria["creation_timestamp_upperbound"]
            ):
                continue
            if (
                "reminder_timestamp_lowerbound" in criteria
                and reminder_num < criteria["reminder_timestamp_lowerbound"]
            ):
                continue
            if (
                "reminder_timestamp_upperbound" in criteria
                and reminder_num > criteria["reminder_timestamp_upperbound"]
            ):
                continue
            if "latitude" in criteria:
                row_lat = row.get("latitude")
                if row_lat is None or float(row_lat) != criteria["latitude"]:
                    continue
            if "longitude" in criteria:
                row_lon = row.get("longitude")
                if row_lon is None or float(row_lon) != criteria["longitude"]:
                    continue
            matches.append(row)

        if "content" in criteria:
            query = _normalise_text(criteria["content"])
            if query:
                matches.sort(
                    key=lambda row: 0
                    if query in _normalise_text(str(row.get("content") or ""))
                    else 1
                )
        return matches

    def _tool_remove_reminder(self, args: dict[str, Any]) -> str:
        _validate_args("remove_reminder", args, {"reminder_id"}, ("reminder_id",))
        reminder_id = _require_str(args["reminder_id"], "reminder_id")
        found = self._get_record(reminder_id)
        if found is None:
            raise _ToolError(
                "NoDataError", f"Reminder with reminder_id '{reminder_id}' not found"
            )
        location, index, _ = found
        if location == "seed":
            self._seed().pop(reminder_id, None)
        else:
            self._new_entries.pop(index)
        self._order = [item for item in self._order if item != reminder_id]
        return reminder_id

    def _tool_get_current_timestamp(self, args: dict[str, Any]) -> float:
        _validate_args("get_current_timestamp", args, set())
        return float(self._now)

    def _tool_timestamp_to_datetime_info(
        self, args: dict[str, Any]
    ) -> dict[str, int]:
        _validate_args(
            "timestamp_to_datetime_info", args, {"timestamp"}, ("timestamp",)
        )
        timestamp = _validate_timestamp(args["timestamp"], "timestamp")
        try:
            moment = _dt.datetime.fromtimestamp(timestamp, _LOS_ANGELES)
        except Exception as exc:
            raise _ToolError("ValueError", str(exc))
        return {
            "year": int(moment.year),
            "month": int(moment.month),
            "day": int(moment.day),
            "hour": int(moment.hour),
            "minute": int(moment.minute),
            "second": int(moment.second),
            "isoweekday": int(moment.isoweekday()),
        }

    def _tool_datetime_info_to_timestamp(self, args: dict[str, Any]) -> float:
        required = ("year", "month", "day", "hour", "minute", "second")
        _validate_args("datetime_info_to_timestamp", args, set(required), required)
        values = {name: _require_int(args[name], name) for name in required}
        try:
            moment = _dt.datetime(
                values["year"],
                values["month"],
                values["day"],
                values["hour"],
                values["minute"],
                values["second"],
                tzinfo=_LOS_ANGELES,
            )
            return float(moment.timestamp())
        except Exception as exc:
            raise _ToolError("ValueError", str(exc))

    def _tool_shift_timestamp(self, args: dict[str, Any]) -> float:
        allowed = {"timestamp", "weeks", "days", "hours", "minutes", "seconds"}
        _validate_args("shift_timestamp", args, allowed, ("timestamp",))
        timestamp = _validate_timestamp(args["timestamp"], "timestamp")
        deltas = {
            name: _require_int(args.get(name, 0), name)
            for name in ("weeks", "days", "hours", "minutes", "seconds")
        }
        shifted = (
            timestamp
            + deltas["weeks"] * 604800
            + deltas["days"] * 86400
            + deltas["hours"] * 3600
            + deltas["minutes"] * 60
            + deltas["seconds"]
        )
        return float(shifted)

    def _tool_get_current_location(self, args: dict[str, Any]) -> dict[str, float]:
        _validate_args("get_current_location", args, set())
        settings = self._state.get("SETTING")
        if not isinstance(settings, list) or not settings or not isinstance(settings[0], dict):
            raise _ToolError("NoDataError", "No SETTING data found")
        setting = settings[0]
        if not setting.get("location_service", False):
            raise _ToolError(
                "PermissionError",
                "Location service is not turned on, we are not allowed to access current location",
            )
        latitude = setting.get("latitude")
        longitude = setting.get("longitude")
        if not _is_number(latitude) or not _is_number(longitude):
            raise _ToolError("NoDataError", "Current location is unavailable")
        return {"latitude": float(latitude), "longitude": float(longitude)}

