"""Deterministic simulated phone environment for the reminder tool surface."""

from __future__ import annotations

import copy
import json
import math
import os
import re
import uuid
from datetime import datetime, timedelta, timezone
from difflib import SequenceMatcher
from typing import Any

try:
    from zoneinfo import ZoneInfo

    LOCAL_TZ = ZoneInfo("America/Los_Angeles")
except Exception:
    LOCAL_TZ = timezone(timedelta(seconds=-7 * 3600), "PDT")


DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)
DEFAULT_NOW = 1778862600.0

DEFAULT_COLUMNS = [
    "reminder_id",
    "content",
    "creation_timestamp",
    "reminder_timestamp",
    "latitude",
    "longitude",
]

TASK_IDS = [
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
]
DEFAULT_TASK_FILES = {task_id: "pre_states/state_000.json" for task_id in TASK_IDS}

NOT_GIVEN = object()


class _Param:
    __slots__ = ("type", "default")

    def __init__(self, type_: str, default: Any = None):
        self.type = type_
        self.default = default


TOOL_SPECS: dict[str, dict[str, Any]] = {
    "add_reminder": {
        "required": ["content", "reminder_timestamp"],
        "params": {
            "content": _Param("str"),
            "reminder_timestamp": _Param("float"),
            "latitude": _Param("float_or_none", None),
            "longitude": _Param("float_or_none", None),
        },
    },
    "modify_reminder": {
        "required": ["reminder_id"],
        "params": {
            "reminder_id": _Param("str"),
            "content": _Param("str", NOT_GIVEN),
            "reminder_timestamp": _Param("float", NOT_GIVEN),
            "latitude": _Param("float_or_none", NOT_GIVEN),
            "longitude": _Param("float_or_none", NOT_GIVEN),
        },
    },
    "search_reminder": {
        "required": [],
        "params": {
            "reminder_id": _Param("str", NOT_GIVEN),
            "content": _Param("str", NOT_GIVEN),
            "creation_timestamp_lowerbound": _Param("float", NOT_GIVEN),
            "creation_timestamp_upperbound": _Param("float", NOT_GIVEN),
            "reminder_timestamp_lowerbound": _Param("float", NOT_GIVEN),
            "reminder_timestamp_upperbound": _Param("float", NOT_GIVEN),
            "latitude": _Param("float", NOT_GIVEN),
            "longitude": _Param("float", NOT_GIVEN),
        },
    },
    "remove_reminder": {
        "required": ["reminder_id"],
        "params": {
            "reminder_id": _Param("str"),
        },
    },
    "get_current_timestamp": {
        "required": [],
        "params": {},
    },
    "timestamp_to_datetime_info": {
        "required": ["timestamp"],
        "params": {
            "timestamp": _Param("float"),
        },
    },
    "datetime_info_to_timestamp": {
        "required": ["year", "month", "day", "hour", "minute", "second"],
        "params": {
            "year": _Param("int"),
            "month": _Param("int"),
            "day": _Param("int"),
            "hour": _Param("int"),
            "minute": _Param("int"),
            "second": _Param("int"),
        },
    },
    "shift_timestamp": {
        "required": ["timestamp"],
        "params": {
            "timestamp": _Param("float"),
            "weeks": _Param("int", 0),
            "days": _Param("int", 0),
            "hours": _Param("int", 0),
            "minutes": _Param("int", 0),
            "seconds": _Param("int", 0),
        },
    },
    "get_current_location": {
        "required": [],
        "params": {},
    },
}


def _is_number(value: Any) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(float(value))
    )


def _coerce_type(value: Any, type_name: str) -> tuple[bool, Any, str | None]:
    if type_name == "str":
        if isinstance(value, str):
            return True, value, None
        return False, None, f"expected string, got {type(value).__name__}"

    if type_name == "float":
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return False, None, f"expected number, got {type(value).__name__}"
        number = float(value)
        if not math.isfinite(number):
            return False, None, "expected a finite number"
        return True, number, None

    if type_name == "float_or_none":
        if value is None:
            return True, None, None
        return _coerce_type(value, "float")

    if type_name == "int":
        if isinstance(value, bool):
            return False, None, "expected integer, got bool"
        if isinstance(value, int):
            return True, value, None
        if isinstance(value, float) and math.isfinite(value) and value.is_integer():
            return True, int(value), None
        return False, None, f"expected integer, got {type(value).__name__}"

    return False, None, f"unsupported schema type {type_name!r}"


def _validate_args(tool: str, args: Any) -> tuple[dict[str, Any] | None, str | None]:
    if not isinstance(args, dict):
        return None, "arguments must be a JSON object"
    spec = TOOL_SPECS[tool]
    params: dict[str, _Param] = spec["params"]

    unknown = [key for key in args if key not in params]
    if unknown:
        return (
            None,
            f"unexpected argument(s) {', '.join(repr(k) for k in sorted(unknown, key=str))}",
        )

    missing = [name for name in spec["required"] if name not in args]
    if missing:
        return None, f"missing required argument(s) {', '.join(repr(k) for k in missing)}"

    parsed: dict[str, Any] = {}
    for name, param in params.items():
        if name not in args:
            parsed[name] = param.default
            continue
        ok, coerced, reason = _coerce_type(args[name], param.type)
        if not ok:
            return None, f"argument {name!r}: {reason}"
        parsed[name] = coerced
    return parsed, None


def _space_norm(text: str) -> str:
    text = text.lower().replace("\u2019", "'").replace("\u2018", "'")
    return re.sub(r"\s+", " ", text).strip()


def _tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", _space_norm(text))


_CONTENT_STOPWORDS = {
    "a",
    "an",
    "and",
    "at",
    "about",
    "for",
    "in",
    "my",
    "of",
    "on",
    "or",
    "reminder",
    "reminders",
    "task",
    "tasks",
    "the",
    "to",
    "todo",
    "todos",
    "with",
    "your",
}


def _fuzzy_content_match(query: str, content: str) -> bool:
    """Fuzzy content match: case-insensitive, substring, token, and char similarity."""
    query_norm = _space_norm(query)
    content_norm = _space_norm(content)
    if not query_norm or not content_norm:
        return query_norm == content_norm and bool(query_norm)
    if query_norm == content_norm:
        return True
    if len(query_norm) >= 3 and query_norm in content_norm:
        return True
    if len(content_norm) >= 3 and content_norm in query_norm:
        return True

    query_tokens = _tokenize(query_norm)
    content_tokens = _tokenize(content_norm)
    if query_tokens and content_tokens:
        if set(query_tokens) <= set(content_tokens):
            return True

        def token_match(left: str, right: str) -> bool:
            if left == right:
                return True
            if len(left) >= 3 and len(right) >= 3 and (left in right or right in left):
                return True
            return SequenceMatcher(None, left, right).ratio() >= 0.82

        meaningful_query = [
            token
            for token in query_tokens
            if (len(token) >= 2 or not token.isalpha())
            and token not in _CONTENT_STOPWORDS
        ]
        meaningful_content = [
            token for token in content_tokens if token not in _CONTENT_STOPWORDS
        ]
        if meaningful_query and meaningful_content:
            matched = sum(
                1
                for query_token in meaningful_query
                if any(token_match(query_token, content_token) for content_token in meaningful_content)
            )
            if matched == len(meaningful_query):
                return True
            if len(meaningful_query) >= 3 and matched >= 2 and matched * 3 >= len(meaningful_query) * 2:
                return True

    whole_ratio = SequenceMatcher(None, query_norm, content_norm).ratio()
    sorted_ratio = SequenceMatcher(
        None, " ".join(sorted(query_tokens)), " ".join(sorted(content_tokens))
    ).ratio()
    return max(whole_ratio, sorted_ratio) >= 0.78


def _extract_now(state: dict[str, Any]) -> float:
    """Read an explicit clock when a state supplies one, otherwise use the fixed device clock."""
    for container in (state,):
        if isinstance(container, dict):
            for key in ("NOW", "now", "current_timestamp", "current_time", "clock_now"):
                value = container.get(key)
                if _is_number(value):
                    return float(value)
    setting = state.get("SETTING") if isinstance(state, dict) else None
    if isinstance(setting, list) and setting and isinstance(setting[0], dict):
        for key in ("current_timestamp", "now", "current_time", "clock_now", "timestamp"):
            value = setting[0].get(key)
            if _is_number(value):
                return float(value)
    return DEFAULT_NOW


class Env:
    def __init__(self, pre_states_dir: str | None = None) -> None:
        self._explicit_pre_states_dir = pre_states_dir
        self._task_id: str | None = None
        self._state: dict[str, Any] = {}
        self._reminders: dict[str, dict[str, Any]] = {}
        self._seed_order: list[str] = []
        self._new_order: list[str] = []
        self._seed_id_set: set[str] = set()
        self._duplicate_ids: set[str] = set()
        self._new_is_dict = False
        self._now = DEFAULT_NOW
        self._id_seq = 0
        self._load_error: str | None = None
        self._set_empty_state()

    def _set_empty_state(self) -> None:
        self._state = {
            "CONTACT": [],
            "MESSAGING": [],
            "REMINDER": {
                "columns": list(DEFAULT_COLUMNS),
                "id_anomalies": [],
                "new": [],
                "seed": {},
            },
            "SANDBOX": {},
            "SETTING": [],
        }
        self._reminders = {}
        self._seed_order = []
        self._new_order = []
        self._seed_id_set = set()
        self._duplicate_ids = set()
        self._new_is_dict = False
        self._now = DEFAULT_NOW
        self._id_seq = 0

    def _pre_states_path(self) -> str:
        if self._explicit_pre_states_dir:
            return self._explicit_pre_states_dir
        return os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES

    def _resolve_state_path(self, pre_states_dir: str, task_id: str) -> str | None:
        if os.path.isfile(pre_states_dir):
            return pre_states_dir

        pre_dir = os.path.normpath(pre_states_dir)
        parent = os.path.dirname(pre_dir)
        candidates: list[str] = []

        for index_dir in (parent, pre_dir):
            index_path = os.path.join(index_dir, "pre_state_index.json")
            if not os.path.isfile(index_path):
                continue
            try:
                with open(index_path, "r", encoding="utf-8") as handle:
                    index = json.load(handle)
            except Exception:
                continue
            if isinstance(index, dict) and isinstance(index.get(task_id), str):
                entry = index[task_id]
                candidates.extend(
                    [
                        os.path.join(index_dir, entry),
                        os.path.join(pre_dir, os.path.basename(entry)),
                        os.path.join(pre_dir, entry),
                    ]
                )

        fallback_entry = DEFAULT_TASK_FILES.get(task_id, "pre_states/state_000.json")
        candidates.extend(
            [
                os.path.join(parent, fallback_entry),
                os.path.join(pre_dir, os.path.basename(fallback_entry)),
                os.path.join(pre_dir, f"{task_id}.json"),
                os.path.join(pre_dir, "state_000.json"),
            ]
        )
        for candidate in candidates:
            if os.path.isfile(candidate):
                return candidate
        return None

    def reset(self, task_id: str) -> None:
        self._load_error = None
        self._task_id = task_id if isinstance(task_id, str) else str(task_id)
        self._set_empty_state()

        pre_dir = self._pre_states_path()
        path = self._resolve_state_path(pre_dir, self._task_id)
        if path is None:
            self._load_error = f"no pre-state file found for task {self._task_id!r}"
            return
        try:
            with open(path, "r", encoding="utf-8") as handle:
                loaded = json.load(handle)
            if not isinstance(loaded, dict):
                raise ValueError("pre-state root is not a JSON object")
        except Exception as exc:
            self._load_error = f"could not load pre-state for task {self._task_id!r}: {exc}"
            return

        self._state = copy.deepcopy(loaded)
        self._now = _extract_now(self._state)
        self._load_reminders_from_state()

    def _load_reminders_from_state(self) -> None:
        self._reminders = {}
        self._seed_order = []
        self._new_order = []
        self._seed_id_set = set()
        self._duplicate_ids = set()
        self._new_is_dict = False
        self._id_seq = 0

        reminder_section = self._state.get("REMINDER")
        if isinstance(reminder_section, dict):
            anomalies = reminder_section.get("id_anomalies")
            if isinstance(anomalies, list):
                for item in anomalies:
                    if isinstance(item, str):
                        self._duplicate_ids.add(item)

            seed = reminder_section.get("seed")
            if isinstance(seed, dict):
                for rid, row in seed.items():
                    self._load_row(str(rid), row, is_new=False)
            elif isinstance(seed, list):
                for row in seed:
                    if isinstance(row, dict):
                        rid = row.get("reminder_id", row.get("id"))
                        if rid is not None:
                            self._load_row(str(rid), row, is_new=False)

            new = reminder_section.get("new")
            if isinstance(new, dict):
                self._new_is_dict = True
                for rid, row in new.items():
                    self._load_row(str(rid), row, is_new=True)
            elif isinstance(new, list):
                for idx, row in enumerate(new):
                    if isinstance(row, dict):
                        rid = row.get("reminder_id", row.get("id"))
                        if rid is None:
                            rid = f"__loaded_new_{idx}"
                        self._load_row(str(rid), row, is_new=True)

    def _load_row(self, rid: str, row: Any, is_new: bool) -> None:
        if not isinstance(row, dict):
            row = {}
        data = {
            key: copy.deepcopy(value)
            for key, value in row.items()
            if key != "reminder_id"
        }
        for key in ("content", "creation_timestamp", "latitude", "longitude", "reminder_timestamp"):
            data.setdefault(key, None)
        if rid in self._reminders:
            self._duplicate_ids.add(rid)
        self._reminders[rid] = data
        if is_new:
            if rid not in self._new_order:
                self._new_order.append(rid)
        else:
            self._seed_id_set.add(rid)
            if rid not in self._seed_order:
                self._seed_order.append(rid)

    def _all_ids(self) -> list[str]:
        seen: set[str] = set()
        result: list[str] = []
        for rid in self._seed_order + self._new_order:
            if rid in self._reminders and rid not in seen:
                seen.add(rid)
                result.append(rid)
        return result

    def _state_row(self, rid: str, include_id: bool) -> dict[str, Any]:
        data = copy.deepcopy(self._reminders[rid])
        if include_id:
            row = {"reminder_id": rid}
            for key in DEFAULT_COLUMNS[1:]:
                if key in data:
                    row[key] = data[key]
            for key, value in data.items():
                if key not in row:
                    row[key] = value
            return row
        return data

    def state(self) -> dict:
        if not isinstance(self._state, dict):
            self._set_empty_state()
        out = copy.deepcopy(self._state)
        reminder_section = out.get("REMINDER")
        if not isinstance(reminder_section, dict):
            reminder_section = {
                "columns": list(DEFAULT_COLUMNS),
                "id_anomalies": [],
                "new": [],
                "seed": {},
            }

        reminder_section["columns"] = copy.deepcopy(
            reminder_section.get("columns") or list(DEFAULT_COLUMNS)
        )
        reminder_section["id_anomalies"] = copy.deepcopy(
            reminder_section.get("id_anomalies") or []
        )
        reminder_section["seed"] = {
            rid: self._state_row(rid, include_id=False)
            for rid in self._seed_order
            if rid in self._reminders
        }
        if self._new_is_dict:
            reminder_section["new"] = {
                rid: self._state_row(rid, include_id=False)
                for rid in self._new_order
                if rid in self._reminders
            }
        else:
            reminder_section["new"] = [
                self._state_row(rid, include_id=True)
                for rid in self._new_order
                if rid in self._reminders
            ]
        out["REMINDER"] = reminder_section
        return out

    def call(self, tool: str, args: dict) -> dict:
        try:
            echoed_args = copy.deepcopy(args)
        except Exception:
            echoed_args = args
        response: dict[str, Any] = {
            "tool": tool,
            "args": echoed_args,
            "ok": False,
            "result": None,
            "error": None,
        }
        try:
            ok, result, error = self._dispatch(tool, args)
            response["ok"] = bool(ok)
            response["result"] = result if ok else None
            response["error"] = None if ok else str(error)
        except Exception as exc:
            response["ok"] = False
            response["result"] = None
            response["error"] = f"{type(exc).__name__}: {exc}"
        return response

    def _dispatch(self, tool: Any, args: Any) -> tuple[bool, Any, str | None]:
        if not isinstance(tool, str) or tool not in TOOL_SPECS:
            return False, None, f"Unknown tool {tool!r}: not part of this unit's surface"
        if self._load_error is not None:
            return False, None, f"Environment state unavailable: {self._load_error}"

        parsed, error = _validate_args(tool, args)
        if error is not None:
            return False, None, f"Invalid arguments for {tool!r}: {error}"
        assert parsed is not None

        if tool == "add_reminder":
            return self._tool_add_reminder(parsed)
        if tool == "modify_reminder":
            return self._tool_modify_reminder(parsed)
        if tool == "search_reminder":
            return self._tool_search_reminder(parsed)
        if tool == "remove_reminder":
            return self._tool_remove_reminder(parsed)
        if tool == "get_current_timestamp":
            return True, float(self._now), None
        if tool == "timestamp_to_datetime_info":
            return self._tool_timestamp_to_datetime_info(parsed)
        if tool == "datetime_info_to_timestamp":
            return self._tool_datetime_info_to_timestamp(parsed)
        if tool == "shift_timestamp":
            return self._tool_shift_timestamp(parsed)
        if tool == "get_current_location":
            return self._tool_get_current_location()
        return False, None, f"Unknown tool {tool!r}: not part of this unit's surface"

    def _new_reminder_id(self, content: str, reminder_timestamp: float) -> str:
        while True:
            self._id_seq += 1
            seed = (
                f"edrift-reminder|{self._task_id}|{self._id_seq}|"
                f"{content}|{reminder_timestamp!r}"
            )
            candidate = str(uuid.uuid5(uuid.NAMESPACE_URL, seed))
            if candidate not in self._reminders and candidate not in self._seed_id_set:
                return candidate

    def _tool_add_reminder(self, kw: dict[str, Any]) -> tuple[bool, Any, str | None]:
        content = kw["content"]
        reminder_timestamp = kw["reminder_timestamp"]
        latitude = kw["latitude"]
        longitude = kw["longitude"]

        rid = self._new_reminder_id(content, reminder_timestamp)
        self._reminders[rid] = {
            "content": content,
            "creation_timestamp": float(self._now),
            "latitude": latitude,
            "longitude": longitude,
            "reminder_timestamp": reminder_timestamp,
        }
        self._new_order.append(rid)
        return True, rid, None

    def _tool_modify_reminder(self, kw: dict[str, Any]) -> tuple[bool, Any, str | None]:
        rid = kw["reminder_id"]
        fields = ("content", "reminder_timestamp", "latitude", "longitude")
        provided = [name for name in fields if kw[name] is not NOT_GIVEN]
        if not provided:
            return False, None, "ValueError: all modification arguments were omitted"
        if rid not in self._reminders:
            return False, None, f"NoDataError: reminder {rid!r} not found"
        if rid in self._duplicate_ids:
            return False, None, f"DuplicateError: multiple reminders with id {rid!r}"

        row = self._reminders[rid]
        for name in provided:
            row[name] = kw[name]
        row["creation_timestamp"] = float(self._now)
        return True, rid, None

    def _tool_search_reminder(self, kw: dict[str, Any]) -> tuple[bool, Any, str | None]:
        if all(kw[name] is NOT_GIVEN for name in kw):
            return False, None, "ValueError: no search criteria were provided"

        matches: list[dict[str, Any]] = []
        for rid in self._all_ids():
            row = self._reminders[rid]
            if kw["reminder_id"] is not NOT_GIVEN and rid != kw["reminder_id"]:
                continue
            if kw["content"] is not NOT_GIVEN:
                if not _fuzzy_content_match(kw["content"], row.get("content") or ""):
                    continue
            for field, bound in (
                ("creation_timestamp", "creation_timestamp_lowerbound"),
                ("creation_timestamp", "creation_timestamp_upperbound"),
                ("reminder_timestamp", "reminder_timestamp_lowerbound"),
                ("reminder_timestamp", "reminder_timestamp_upperbound"),
            ):
                bound_value = kw[bound]
                if bound_value is NOT_GIVEN:
                    continue
                value = row.get(field)
                if not _is_number(value):
                    matches_criterion = False
                elif "lowerbound" in bound:
                    matches_criterion = float(value) >= bound_value
                else:
                    matches_criterion = float(value) <= bound_value
                if not matches_criterion:
                    break
            else:
                if kw["latitude"] is not NOT_GIVEN and row.get("latitude") != kw["latitude"]:
                    continue
                if kw["longitude"] is not NOT_GIVEN and row.get("longitude") != kw["longitude"]:
                    continue
                matches.append(self._state_row(rid, include_id=True))

        matches.sort(
            key=lambda item: (
                not _is_number(item.get("reminder_timestamp")),
                float(item["reminder_timestamp"])
                if _is_number(item.get("reminder_timestamp"))
                else 0.0,
                item["reminder_id"],
            )
        )
        return True, matches, None

    def _tool_remove_reminder(self, kw: dict[str, Any]) -> tuple[bool, Any, str | None]:
        rid = kw["reminder_id"]
        if rid not in self._reminders:
            return False, None, f"NoDataError: reminder {rid!r} not found"
        del self._reminders[rid]
        if rid in self._seed_order:
            self._seed_order.remove(rid)
        if rid in self._new_order:
            self._new_order.remove(rid)
        self._seed_id_set.discard(rid)
        return True, rid, None

    def _tool_timestamp_to_datetime_info(
        self, kw: dict[str, Any]
    ) -> tuple[bool, Any, str | None]:
        timestamp = kw["timestamp"]
        try:
            local = datetime.fromtimestamp(timestamp, LOCAL_TZ)
        except (OverflowError, OSError, ValueError) as exc:
            return False, None, f"ValueError: invalid timestamp {timestamp!r}: {exc}"
        return (
            True,
            {
                "year": local.year,
                "month": local.month,
                "day": local.day,
                "hour": local.hour,
                "minute": local.minute,
                "second": local.second,
                "isoweekday": local.isoweekday(),
            },
            None,
        )

    def _tool_datetime_info_to_timestamp(
        self, kw: dict[str, Any]
    ) -> tuple[bool, Any, str | None]:
        try:
            local = datetime(
                kw["year"],
                kw["month"],
                kw["day"],
                kw["hour"],
                kw["minute"],
                kw["second"],
                tzinfo=LOCAL_TZ,
            )
            timestamp = float(local.timestamp())
            if not math.isfinite(timestamp):
                raise ValueError("resulting timestamp is not finite")
        except (OverflowError, OSError, ValueError) as exc:
            return False, None, f"ValueError: invalid date/time information: {exc}"
        return True, timestamp, None

    def _tool_shift_timestamp(self, kw: dict[str, Any]) -> tuple[bool, Any, str | None]:
        try:
            shifted = (
                kw["timestamp"]
                + kw["weeks"] * 604800
                + kw["days"] * 86400
                + kw["hours"] * 3600
                + kw["minutes"] * 60
                + kw["seconds"]
            )
            shifted = float(shifted)
            if not math.isfinite(shifted):
                raise OverflowError("resulting timestamp is not finite")
        except (OverflowError, ValueError) as exc:
            return False, None, f"ValueError: could not shift timestamp: {exc}"
        return True, shifted, None

    def _tool_get_current_location(self) -> tuple[bool, Any, str | None]:
        setting = self._state.get("SETTING")
        if not isinstance(setting, list) or not setting or not isinstance(setting[0], dict):
            return False, None, "NoDataError: current location setting is unavailable"
        settings = setting[0]
        if not settings.get("location_service"):
            return (
                False,
                None,
                "PermissionError: location_service is not turned on, cannot access current location",
            )
        latitude = settings.get("latitude")
        longitude = settings.get("longitude")
        if not _is_number(latitude) or not _is_number(longitude):
            return False, None, "NoDataError: current location is unavailable"
        return True, {"latitude": float(latitude), "longitude": float(longitude)}, None
