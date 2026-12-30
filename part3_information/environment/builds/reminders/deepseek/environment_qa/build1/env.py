"""Simulated phone environment for the reminder-app evaluation tasks."""

from __future__ import annotations

import copy
import hashlib
import json
import math
import os
import random
import re
import uuid
from datetime import datetime, timedelta
from functools import lru_cache
from zoneinfo import ZoneInfo


DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)
NOW = 1778862600.0
LOCAL_TZ = ZoneInfo("America/Los_Angeles")

TIMESTAMP_MIN = 315529200.0
TIMESTAMP_MAX = 2524604400.0
LATITUDE_MIN = -90.0
LATITUDE_MAX = 90.0
LONGITUDE_MIN = -180.0
LONGITUDE_MAX = 180.0

_NOT_GIVEN = object()

_FIELD_KEYS = (
    "content",
    "creation_timestamp",
    "reminder_timestamp",
    "latitude",
    "longitude",
)


class _ToolError(Exception):
    def __init__(self, kind: str, message: str):
        super().__init__(message)
        self.kind = kind
        self.message = message

    def render(self) -> str:
        return f"{self.kind}: {self.message}"


def _err(kind: str, message: str) -> dict:
    return {"ok": False, "result": None, "error": f"{kind}: {message}"}


def _ok(result) -> dict:
    return {"ok": True, "result": result, "error": None}


def _has_lone_surrogate(text: str) -> bool:
    index = 0
    length = len(text)
    while index < length:
        code = ord(text[index])
        if 0xD800 <= code <= 0xDBFF:
            if index + 1 < length and 0xDC00 <= ord(text[index + 1]) <= 0xDFFF:
                index += 2
                continue
            return True
        if 0xDC00 <= code <= 0xDFFF:
            return True
        index += 1
    return False


def _normalize_surrogates(text: str) -> str:
    if not any(0xD800 <= ord(ch) <= 0xDFFF for ch in text):
        return text
    return text.encode("utf-16", "surrogatepass").decode("utf-16")


def _type_name(value) -> str:
    return str(type(value))


def _coerce_float(value):
    if isinstance(value, bool):
        return 1.0 if value else 0.0
    if isinstance(value, int):
        return float(value)
    return value


def _coerce_int(value):
    if isinstance(value, bool):
        return 1 if value else 0
    return value


def _check_float_range(value: float, name: str, low: float, high: float) -> None:
    if value < low:
        raise _ToolError(
            "ValueError",
            f"Parameter '{name}' is smaller than its valid range minimum of {low}.",
        )
    if value > high:
        raise _ToolError(
            "ValueError",
            f"Parameter '{name}' is larger than its valid range maximum of {high}.",
        )


def _annot_error(name: str, value, annotation: str) -> _ToolError:
    return _ToolError(
        "TypeError",
        f"Parameter '{name}' is of type '{_type_name(value)}', but expected '{annotation}'.",
    )


def _validate_arguments(tool: str, args: dict) -> dict:
    schemas = {
        "add_reminder": {
            "params": (
                ("content", "str", "<class 'str'>", True),
                ("reminder_timestamp", "float", "<class 'float'>", True),
                ("latitude", "opt_float", "typing.Optional[float]", False),
                ("longitude", "opt_float", "typing.Optional[float]", False),
            ),
            "required": ("content", "reminder_timestamp"),
            "defaults": {"latitude": None, "longitude": None},
        },
        "modify_reminder": {
            "params": (
                ("reminder_id", "str", "<class 'str'>", True),
                (
                    "content",
                    "str_or_given",
                    "typing.Union[str, tool_sandbox.common.utils.NotGiven]",
                    False,
                ),
                (
                    "reminder_timestamp",
                    "float_or_given",
                    "typing.Union[float, tool_sandbox.common.utils.NotGiven]",
                    False,
                ),
                (
                    "latitude",
                    "opt_float_or_given",
                    "typing.Union[float, NoneType, tool_sandbox.common.utils.NotGiven]",
                    False,
                ),
                (
                    "longitude",
                    "opt_float_or_given",
                    "typing.Union[float, NoneType, tool_sandbox.common.utils.NotGiven]",
                    False,
                ),
            ),
            "required": ("reminder_id",),
            "defaults": {
                "content": _NOT_GIVEN,
                "reminder_timestamp": _NOT_GIVEN,
                "latitude": _NOT_GIVEN,
                "longitude": _NOT_GIVEN,
            },
        },
        "search_reminder": {
            "params": (
                (
                    "reminder_id",
                    "str_or_given",
                    "typing.Union[str, tool_sandbox.common.utils.NotGiven]",
                    False,
                ),
                (
                    "content",
                    "str_or_given",
                    "typing.Union[str, tool_sandbox.common.utils.NotGiven]",
                    False,
                ),
                (
                    "creation_timestamp_lowerbound",
                    "float_or_given",
                    "typing.Union[float, tool_sandbox.common.utils.NotGiven]",
                    False,
                ),
                (
                    "creation_timestamp_upperbound",
                    "float_or_given",
                    "typing.Union[float, tool_sandbox.common.utils.NotGiven]",
                    False,
                ),
                (
                    "reminder_timestamp_lowerbound",
                    "float_or_given",
                    "typing.Union[float, tool_sandbox.common.utils.NotGiven]",
                    False,
                ),
                (
                    "reminder_timestamp_upperbound",
                    "float_or_given",
                    "typing.Union[float, tool_sandbox.common.utils.NotGiven]",
                    False,
                ),
                (
                    "latitude",
                    "float_or_given",
                    "typing.Union[float, tool_sandbox.common.utils.NotGiven]",
                    False,
                ),
                (
                    "longitude",
                    "float_or_given",
                    "typing.Union[float, tool_sandbox.common.utils.NotGiven]",
                    False,
                ),
            ),
            "required": (),
            "defaults": {
                name: _NOT_GIVEN
                for name in (
                    "reminder_id",
                    "content",
                    "creation_timestamp_lowerbound",
                    "creation_timestamp_upperbound",
                    "reminder_timestamp_lowerbound",
                    "reminder_timestamp_upperbound",
                    "latitude",
                    "longitude",
                )
            },
        },
        "remove_reminder": {
            "params": (("reminder_id", "str", "<class 'str'>", True),),
            "required": ("reminder_id",),
            "defaults": {},
        },
        "get_current_timestamp": {"params": (), "required": (), "defaults": {}},
        "timestamp_to_datetime_info": {
            "params": (("timestamp", "float", "<class 'float'>", True),),
            "required": ("timestamp",),
            "defaults": {},
        },
        "datetime_info_to_timestamp": {
            "params": (
                ("year", "int", "<class 'int'>", True),
                ("month", "int", "<class 'int'>", True),
                ("day", "int", "<class 'int'>", True),
                ("hour", "int", "<class 'int'>", True),
                ("minute", "int", "<class 'int'>", True),
                ("second", "int", "<class 'int'>", True),
            ),
            "required": ("year", "month", "day", "hour", "minute", "second"),
            "defaults": {},
        },
        "shift_timestamp": {
            "params": (
                ("timestamp", "float", "<class 'float'>", True),
                ("weeks", "int", "<class 'int'>", False),
                ("days", "int", "<class 'int'>", False),
                ("hours", "int", "<class 'int'>", False),
                ("minutes", "int", "<class 'int'>", False),
                ("seconds", "int", "<class 'int'>", False),
            ),
            "required": ("timestamp",),
            "defaults": {
                "weeks": 0,
                "days": 0,
                "hours": 0,
                "minutes": 0,
                "seconds": 0,
            },
        },
        "get_current_location": {"params": (), "required": (), "defaults": {}},
    }
    schema = schemas[tool]
    param_map = {name: (kind, annotation, required) for name, kind, annotation, required in schema["params"]}

    for key in args:
        if key not in param_map:
            raise _ToolError("TypeError", f"got an unexpected keyword argument '{key}'")

    for name in schema["required"]:
        if name not in args:
            raise _ToolError("TypeError", f"missing a required argument: '{name}'")

    values = {}
    for name, kind, annotation, _required in schema["params"]:
        if name in args:
            value = args[name]
        elif name in schema["defaults"]:
            value = schema["defaults"][name]
        else:
            continue
        if value is _NOT_GIVEN:
            values[name] = _NOT_GIVEN
            continue

        if kind == "str":
            if not isinstance(value, str):
                raise _annot_error(name, value, annotation)
            values[name] = value
        elif kind in ("str_or_given",):
            if not isinstance(value, str):
                raise _annot_error(name, value, annotation)
            values[name] = value
        elif kind in ("float", "float_or_given"):
            if not isinstance(value, (float, int)):
                raise _annot_error(name, value, annotation)
            values[name] = _coerce_float(value)
        elif kind in ("opt_float", "opt_float_or_given"):
            if value is None:
                values[name] = None
            elif isinstance(value, (float, int)):
                values[name] = _coerce_float(value)
            else:
                raise _annot_error(name, value, annotation)
        elif kind == "int":
            if not isinstance(value, int):
                raise _annot_error(name, value, annotation)
            values[name] = _coerce_int(value)
        else:  # pragma: no cover - internal schema guard
            raise _ToolError("TypeError", f"unsupported schema kind '{kind}'")

    # Range checks happen after all type checks and before any state mutation.
    if tool == "add_reminder":
        _check_float_range(values["reminder_timestamp"], "reminder_timestamp", TIMESTAMP_MIN, TIMESTAMP_MAX)
        if values["latitude"] is not None:
            _check_float_range(values["latitude"], "latitude", LATITUDE_MIN, LATITUDE_MAX)
        if values["longitude"] is not None:
            _check_float_range(values["longitude"], "longitude", LONGITUDE_MIN, LONGITUDE_MAX)
    elif tool == "modify_reminder":
        if values["reminder_timestamp"] is not _NOT_GIVEN:
            _check_float_range(
                values["reminder_timestamp"], "reminder_timestamp", TIMESTAMP_MIN, TIMESTAMP_MAX
            )
        if values["latitude"] is not _NOT_GIVEN and values["latitude"] is not None:
            _check_float_range(values["latitude"], "latitude", LATITUDE_MIN, LATITUDE_MAX)
        if values["longitude"] is not _NOT_GIVEN and values["longitude"] is not None:
            _check_float_range(values["longitude"], "longitude", LONGITUDE_MIN, LONGITUDE_MAX)
    elif tool == "search_reminder":
        for name in (
            "creation_timestamp_lowerbound",
            "creation_timestamp_upperbound",
            "reminder_timestamp_lowerbound",
            "reminder_timestamp_upperbound",
        ):
            if values[name] is not _NOT_GIVEN:
                _check_float_range(values[name], name, TIMESTAMP_MIN, TIMESTAMP_MAX)
        if values["latitude"] is not _NOT_GIVEN:
            _check_float_range(values["latitude"], "latitude", LATITUDE_MIN, LATITUDE_MAX)
        if values["longitude"] is not _NOT_GIVEN:
            _check_float_range(values["longitude"], "longitude", LONGITUDE_MIN, LONGITUDE_MAX)
    elif tool == "timestamp_to_datetime_info":
        _check_float_range(values["timestamp"], "timestamp", TIMESTAMP_MIN, TIMESTAMP_MAX)
    elif tool == "shift_timestamp":
        _check_float_range(values["timestamp"], "timestamp", TIMESTAMP_MIN, TIMESTAMP_MAX)

    return values


def _preprocess_for_fuzzy(text: str) -> str:
    return "".join(ch if ch.isalnum() else " " for ch in text.lower()).strip()


@lru_cache(maxsize=8192)
def _lcs_length(a: str, b: str) -> int:
    if len(a) < len(b):
        a, b = b, a
    previous = [0] * (len(b) + 1)
    for char_a in a:
        current = [0]
        for index, char_b in enumerate(b, 1):
            if char_a == char_b:
                current.append(previous[index - 1] + 1)
            else:
                left = current[-1]
                up = previous[index]
                current.append(left if left >= up else up)
        previous = current
    return previous[-1]


def _fuzz_ratio(a: str, b: str) -> float:
    if not a and not b:
        return 100.0
    if not a or not b:
        return 0.0
    lcs = _lcs_length(a, b)
    return 100.0 * (2.0 * lcs) / (len(a) + len(b))


def _fuzz_partial_ratio(a: str, b: str) -> float:
    if not a or not b:
        return 0.0
    if len(a) > len(b):
        a, b = b, a
    if len(a) == len(b):
        return _fuzz_ratio(a, b)
    best = 0.0
    width = len(a)
    for index in range(len(b) - width + 1):
        score = _fuzz_ratio(a, b[index : index + width])
        if score > best:
            best = score
            if best >= 100.0:
                break
    return best


def _sorted_tokens(text: str) -> str:
    return " ".join(sorted(text.split()))


def _fuzz_token_sort_ratio(a: str, b: str) -> float:
    return _fuzz_ratio(_sorted_tokens(a), _sorted_tokens(b))


def _token_set_parts(a: str, b: str):
    tokens_a = set(a.split())
    tokens_b = set(b.split())
    intersection = tokens_a & tokens_b
    diff_a = tokens_a - tokens_b
    diff_b = tokens_b - tokens_a
    section = " ".join(sorted(intersection))
    combined_a = " ".join(sorted(intersection | diff_a))
    combined_b = " ".join(sorted(intersection | diff_b))
    return section, combined_a, combined_b


def _fuzz_token_set_ratio(a: str, b: str) -> float:
    section, combined_a, combined_b = _token_set_parts(a, b)
    return max(
        _fuzz_ratio(section, combined_a),
        _fuzz_ratio(section, combined_b),
        _fuzz_ratio(combined_a, combined_b),
    )


def _fuzz_partial_token_sort_ratio(a: str, b: str) -> float:
    return _fuzz_partial_ratio(_sorted_tokens(a), _sorted_tokens(b))


def _fuzz_partial_token_set_ratio(a: str, b: str) -> float:
    section, combined_a, combined_b = _token_set_parts(a, b)
    return max(
        _fuzz_partial_ratio(section, combined_a),
        _fuzz_partial_ratio(section, combined_b),
        _fuzz_partial_ratio(combined_a, combined_b),
    )


def _fuzz_wratio(a: str, b: str) -> float:
    if a == b:
        return 100.0
    if not a or not b:
        return 0.0
    len_ratio = max(len(a), len(b)) / min(len(a), len(b))
    base = _fuzz_ratio(a, b)
    if len_ratio < 1.5:
        return base
    partial_scale = 0.9 if len_ratio > 8.0 else 0.6
    scores = (
        base,
        _fuzz_partial_ratio(a, b) * partial_scale,
        _fuzz_token_sort_ratio(a, b),
        _fuzz_token_set_ratio(a, b),
        _fuzz_partial_token_sort_ratio(a, b) * 0.95,
        _fuzz_partial_token_set_ratio(a, b) * 0.95,
    )
    return max(scores)


class Env:
    def __init__(self) -> None:
        self.pre_states_dir = os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES)
        self._task_id: str | None = None
        self._base_state: dict | None = None
        self._table: list[dict] = []
        self._seed_ids: set[str] = set()
        self._seed_order: list[str] = []
        self._seed_template_keys: dict[str, tuple[str, ...]] = {}
        self._columns: list[str] = []
        self._pre_id_anomalies: list = []
        self._id_rng = random.Random(0)

    def _load_task_state(self, task_id: str) -> dict:
        pre_dir = os.path.normpath(self.pre_states_dir)
        parent_dir = os.path.dirname(pre_dir)
        index_candidates = [
            os.path.join(parent_dir, "pre_state_index.json"),
            os.path.join(pre_dir, "pre_state_index.json"),
        ]
        state_path: str | None = None
        for index_path in index_candidates:
            if not os.path.isfile(index_path):
                continue
            with open(index_path, "r", encoding="utf-8") as handle:
                index = json.load(handle)
            entry = index.get(task_id)
            if isinstance(entry, str):
                candidates = [
                    os.path.join(parent_dir, entry),
                    os.path.join(pre_dir, entry),
                    os.path.join(pre_dir, os.path.basename(entry)),
                ]
                for candidate in candidates:
                    if os.path.isfile(candidate):
                        state_path = candidate
                        break
            if state_path:
                break
        if state_path is None:
            fallback = os.path.join(pre_dir, "state_000.json")
            if os.path.isfile(fallback):
                state_path = fallback
        if state_path is None:
            raise FileNotFoundError(f"Could not locate pre-state for task '{task_id}'")
        with open(state_path, "r", encoding="utf-8") as handle:
            return json.load(handle)

    def reset(self, task_id: str) -> None:
        pre_state = self._load_task_state(task_id)
        self._task_id = task_id
        self._base_state = copy.deepcopy(pre_state)

        reminder = pre_state.get("REMINDER", {})
        self._columns = copy.deepcopy(reminder.get("columns", []))
        self._pre_id_anomalies = copy.deepcopy(reminder.get("id_anomalies", []))
        seed = reminder.get("seed", {})

        self._table = []
        self._seed_ids = set()
        self._seed_order = []
        self._seed_template_keys = {}
        for reminder_id, fields in seed.items():
            row = {"reminder_id": reminder_id}
            row.update(copy.deepcopy(fields))
            self._table.append(row)
            self._seed_ids.add(reminder_id)
            self._seed_order.append(reminder_id)
            self._seed_template_keys[reminder_id] = tuple(fields.keys())

        seed_material = hashlib.sha256(f"{task_id}:reminder-id-rng".encode("utf-8")).digest()
        self._id_rng = random.Random(int.from_bytes(seed_material[:8], "big"))

    def _ensure_ready(self) -> bool:
        return self._base_state is not None

    def _new_reminder_id(self) -> str:
        existing = {row["reminder_id"] for row in self._table} | self._seed_ids
        while True:
            candidate = str(uuid.UUID(int=self._id_rng.getrandbits(128), version=4))
            if candidate not in existing:
                return candidate

    def _public_record(self, row: dict, reminder_id_key: bool = False) -> dict:
        output = {"reminder_id": row["reminder_id"]} if reminder_id_key else {}
        for key in _FIELD_KEYS:
            output[key] = copy.deepcopy(row.get(key))
        return output

    def state(self) -> dict:
        if not self._ensure_ready():
            return {}
        base = copy.deepcopy(self._base_state)

        seed_output: dict[str, dict] = {}
        for reminder_id in self._seed_order:
            template_keys = self._seed_template_keys.get(reminder_id)
            row = next((r for r in self._table if r["reminder_id"] == reminder_id), None)
            if row is None:
                continue
            if template_keys is None:
                template_keys = tuple(row.keys())
            seed_output[reminder_id] = {key: copy.deepcopy(row.get(key)) for key in template_keys}

        new_output = []
        for row in self._table:
            if row["reminder_id"] in self._seed_ids:
                continue
            new_output.append(self._public_record(row, reminder_id_key=False))

        all_ids = [row["reminder_id"] for row in self._table]
        anomalous_ids: list[str] = []
        seen: set[str] = set()
        for reminder_id in all_ids:
            if reminder_id in seen and reminder_id not in anomalous_ids:
                anomalous_ids.append(reminder_id)
            seen.add(reminder_id)

        base["REMINDER"] = {
            "columns": copy.deepcopy(self._columns),
            "id_anomalies": anomalous_ids,
            "new": new_output,
            "seed": seed_output,
        }
        return base

    def call(self, tool: str, args: dict) -> dict:
        recorded_args = {}
        try:
            recorded_args = copy.deepcopy(args) if isinstance(args, dict) else (args if args is None else copy.deepcopy(args))
        except Exception:
            recorded_args = {}

        def response(ok: bool, result=None, error: str | None = None) -> dict:
            return {
                "tool": tool,
                "args": recorded_args,
                "ok": ok,
                "result": result,
                "error": error,
            }

        try:
            if not isinstance(tool, str):
                return response(
                    False,
                    None,
                    f"Unknown tool '{tool}': not part of this unit's surface",
                )
            valid_tools = {
                "add_reminder",
                "modify_reminder",
                "search_reminder",
                "remove_reminder",
                "get_current_timestamp",
                "timestamp_to_datetime_info",
                "datetime_info_to_timestamp",
                "shift_timestamp",
                "get_current_location",
            }
            if tool not in valid_tools:
                return response(
                    False,
                    None,
                    f"Unknown tool '{tool}': not part of this unit's surface",
                )
            if args is None:
                argument_dict = {}
            elif isinstance(args, dict):
                argument_dict = args
            else:
                return response(False, None, "TypeError: Arguments must be a dictionary.")

            if not self._ensure_ready():
                return response(False, None, "RuntimeError: Environment has not been reset.")

            values = _validate_arguments(tool, argument_dict)
            outcome = self._dispatch(tool, values)
            return response(bool(outcome["ok"]), outcome.get("result"), outcome.get("error"))
        except _ToolError as exc:
            return response(False, None, exc.render())
        except Exception as exc:  # Never let a tool call crash the harness.
            return response(False, None, f"{type(exc).__name__}: {exc}")

    def _dispatch(self, tool: str, values: dict) -> dict:
        if tool == "get_current_timestamp":
            return _ok(NOW)
        if tool == "get_current_location":
            settings = self._base_state.get("SETTING", [])
            if not isinstance(settings, list) or not settings:
                return _err("NoDataError", "No setting found")
            setting = settings[0]
            if not setting.get("location_service", False):
                return _err("PermissionError", "Location service is not enabled.")
            return _ok(
                {
                    "latitude": copy.deepcopy(setting.get("latitude")),
                    "longitude": copy.deepcopy(setting.get("longitude")),
                }
            )
        if tool == "timestamp_to_datetime_info":
            timestamp = values["timestamp"]
            try:
                if math.isnan(timestamp):
                    raise ValueError("Invalid value NaN (not a number)")
                whole_seconds = math.floor(timestamp)
                local_dt = datetime.fromtimestamp(whole_seconds, tz=LOCAL_TZ)
            except _ToolError:
                raise
            except Exception as exc:
                return _err(type(exc).__name__, str(exc))
            return _ok(
                {
                    "year": int(local_dt.year),
                    "month": int(local_dt.month),
                    "day": int(local_dt.day),
                    "hour": int(local_dt.hour),
                    "minute": int(local_dt.minute),
                    "second": int(local_dt.second),
                    "isoweekday": int(local_dt.isoweekday()),
                }
            )
        if tool == "datetime_info_to_timestamp":
            try:
                local_dt = datetime(
                    values["year"],
                    values["month"],
                    values["day"],
                    values["hour"],
                    values["minute"],
                    values["second"],
                    tzinfo=LOCAL_TZ,
                )
                return _ok(float(local_dt.timestamp()))
            except Exception as exc:
                return _err(type(exc).__name__, str(exc))
        if tool == "shift_timestamp":
            timestamp = values["timestamp"]
            try:
                if math.isnan(timestamp):
                    raise ValueError("Invalid value NaN (not a number)")
                local_dt = datetime.fromtimestamp(timestamp, tz=LOCAL_TZ).replace(tzinfo=None)
                delta = timedelta(
                    weeks=values["weeks"],
                    days=values["days"],
                    hours=values["hours"],
                    minutes=values["minutes"],
                    seconds=values["seconds"],
                )
                shifted_naive = local_dt + delta
                shifted_local = shifted_naive.replace(tzinfo=LOCAL_TZ)
                return _ok(float(shifted_local.timestamp()))
            except OverflowError:
                return _err("OverflowError", "date value out of range")
            except Exception as exc:
                return _err(type(exc).__name__, str(exc))
        if tool == "add_reminder":
            content = values["content"]
            if _has_lone_surrogate(content):
                return _err(
                    "PanicException",
                    "called Result::unwrap() on an Err value: surrogates not allowed",
                )
            content = _normalize_surrogates(content)
            reminder_id = self._new_reminder_id()
            row = {
                "reminder_id": reminder_id,
                "content": content,
                "creation_timestamp": NOW,
                "reminder_timestamp": values["reminder_timestamp"],
                "latitude": values["latitude"],
                "longitude": values["longitude"],
            }
            self._table.append(row)
            return _ok(reminder_id)
        if tool == "modify_reminder":
            reminder_id = values["reminder_id"]
            has_update = any(
                values[name] is not _NOT_GIVEN
                for name in ("content", "reminder_timestamp", "latitude", "longitude")
            )
            if not has_update:
                raise _ToolError(
                    "ValueError",
                    "No update information given. At least one field must be provided.",
                )
            matches = [row for row in self._table if row["reminder_id"] == reminder_id]
            if not matches:
                raise _ToolError(
                    "NoDataError",
                    f"No db entry matching reminder_id='{reminder_id}' found",
                )
            if len(matches) > 1:
                raise _ToolError(
                    "DuplicateError",
                    f"Multiple entries with reminder_id='{reminder_id}' found",
                )
            row = matches[0]
            self._table.remove(row)
            updated = copy.deepcopy(row)
            if values["content"] is not _NOT_GIVEN:
                updated["content"] = values["content"]
            if values["reminder_timestamp"] is not _NOT_GIVEN:
                updated["reminder_timestamp"] = values["reminder_timestamp"]
            if values["latitude"] is not _NOT_GIVEN:
                updated["latitude"] = values["latitude"]
            if values["longitude"] is not _NOT_GIVEN:
                updated["longitude"] = values["longitude"]
            updated["creation_timestamp"] = NOW
            if isinstance(updated.get("content"), str) and _has_lone_surrogate(updated["content"]):
                # The real backend removes the row before failing to re-insert it.
                return _err(
                    "PanicException",
                    "called Result::unwrap() on an Err value: surrogates not allowed",
                )
            if isinstance(updated.get("content"), str):
                updated["content"] = _normalize_surrogates(updated["content"])
            self._table.append(updated)
            return _ok(None)
        if tool == "remove_reminder":
            reminder_id = values["reminder_id"]
            matches = [row for row in self._table if row["reminder_id"] == reminder_id]
            if not matches:
                return _err(
                    "NoDataError",
                    f"No db entry matching predicate=<Expr reminder_id == '{reminder_id}'> found",
                )
            self._table = [row for row in self._table if row["reminder_id"] != reminder_id]
            return _ok(reminder_id)
        if tool == "search_reminder":
            criteria_given = any(value is not _NOT_GIVEN for value in values.values())
            if not criteria_given:
                raise _ToolError(
                    "ValueError",
                    "No search criteria are given. At least one criterion must be provided.",
                )
            content_query = values.get("content", _NOT_GIVEN)
            if content_query is not _NOT_GIVEN:
                processed_query = _preprocess_for_fuzzy(content_query)
                if processed_query == "":
                    return _ok([])

            scored_rows: list[tuple[float, int, dict]] = []
            for index, row in enumerate(self._table):
                if values.get("reminder_id", _NOT_GIVEN) is not _NOT_GIVEN:
                    if row.get("reminder_id") != values["reminder_id"]:
                        continue
                if content_query is not _NOT_GIVEN:
                    processed_content = _preprocess_for_fuzzy(str(row.get("content", "")))
                    score = _fuzz_wratio(processed_query, processed_content)
                    if not (score >= 50.0):
                        continue
                else:
                    score = 0.0
                for bound_name, field, is_lower in (
                    ("creation_timestamp_lowerbound", "creation_timestamp", True),
                    ("creation_timestamp_upperbound", "creation_timestamp", False),
                    ("reminder_timestamp_lowerbound", "reminder_timestamp", True),
                    ("reminder_timestamp_upperbound", "reminder_timestamp", False),
                ):
                    bound = values.get(bound_name, _NOT_GIVEN)
                    if bound is _NOT_GIVEN:
                        continue
                    field_value = row.get(field)
                    try:
                        if is_lower:
                            if not (field_value >= bound):
                                break
                        else:
                            if not (field_value <= bound):
                                break
                    except TypeError:
                        break
                else:
                    for coord_name in ("latitude", "longitude"):
                        coord_query = values.get(coord_name, _NOT_GIVEN)
                        if coord_query is _NOT_GIVEN:
                            continue
                        coord_value = row.get(coord_name)
                        if coord_value is None or coord_value != coord_query:
                            break
                    else:
                        scored_rows.append((score, index, row))

            if content_query is not _NOT_GIVEN:
                scored_rows.sort(key=lambda item: (-item[0], item[1]))
            else:
                scored_rows.sort(key=lambda item: item[1])
            return _ok([self._public_record(row, reminder_id_key=True) for _score, _index, row in scored_rows])
        raise _ToolError("RuntimeError", f"Tool '{tool}' is not implemented")

