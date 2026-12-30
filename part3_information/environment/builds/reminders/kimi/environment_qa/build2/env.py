"""Deterministic reminder environment implementing the nine specified tools."""

from __future__ import annotations

import copy
import datetime as dt
import hashlib
import json
import math
import os
from functools import lru_cache
from pathlib import Path
import re
import uuid
from zoneinfo import ZoneInfo


NOW = 1778862600.0
MIN_TIMESTAMP = 315529200.0
MAX_TIMESTAMP = 2524604400.0
LOCAL_TIMEZONE = ZoneInfo("America/Los_Angeles")
DEFAULT_PRE_STATES = "<data>/pre_states"
NOT_GIVEN = object()


class NoDataError(LookupError):
    pass


class DuplicateError(RuntimeError):
    pass


class PanicException(RuntimeError):
    pass

PARAMETERS = {
    "add_reminder": {
        "content": ("str", True, None),
        "reminder_timestamp": ("float", True, None),
        "latitude": ("optional_float", False, None),
        "longitude": ("optional_float", False, None),
    },
    "modify_reminder": {
        "reminder_id": ("str", True, None),
        "content": ("str", False, NOT_GIVEN),
        "reminder_timestamp": ("float", False, NOT_GIVEN),
        "latitude": ("nullable_float", False, NOT_GIVEN),
        "longitude": ("nullable_float", False, NOT_GIVEN),
    },
    "search_reminder": {
        "reminder_id": ("str", False, NOT_GIVEN),
        "content": ("str", False, NOT_GIVEN),
        "creation_timestamp_lowerbound": ("float", False, NOT_GIVEN),
        "creation_timestamp_upperbound": ("float", False, NOT_GIVEN),
        "reminder_timestamp_lowerbound": ("float", False, NOT_GIVEN),
        "reminder_timestamp_upperbound": ("float", False, NOT_GIVEN),
        "latitude": ("float", False, NOT_GIVEN),
        "longitude": ("float", False, NOT_GIVEN),
    },
    "remove_reminder": {"reminder_id": ("str", True, None)},
    "get_current_timestamp": {},
    "timestamp_to_datetime_info": {"timestamp": ("float", True, None)},
    "datetime_info_to_timestamp": {
        "year": ("int", True, None),
        "month": ("int", True, None),
        "day": ("int", True, None),
        "hour": ("int", True, None),
        "minute": ("int", True, None),
        "second": ("int", True, None),
    },
    "shift_timestamp": {
        "timestamp": ("float", True, None),
        "weeks": ("int", False, 0),
        "days": ("int", False, 0),
        "hours": ("int", False, 0),
        "minutes": ("int", False, 0),
        "seconds": ("int", False, 0),
    },
    "get_current_location": {},
}

ANNOTATIONS = {
    "str": "<class 'str'>",
    "float": "<class 'float'>",
    "int": "<class 'int'>",
    "optional_float": "typing.Optional[float]",
    "nullable_float": "typing.Union[float, NoneType, tool_sandbox.common.utils.NotGiven]",
}
MODIFY_ANNOTATIONS = {
    "content": "typing.Union[str, tool_sandbox.common.utils.NotGiven]",
    "reminder_timestamp": "typing.Union[float, tool_sandbox.common.utils.NotGiven]",
}
SEARCH_ANNOTATIONS = {
    "reminder_id": "typing.Union[str, tool_sandbox.common.utils.NotGiven]",
    "content": "typing.Union[str, tool_sandbox.common.utils.NotGiven]",
    "creation_timestamp_lowerbound": "typing.Union[float, tool_sandbox.common.utils.NotGiven]",
    "creation_timestamp_upperbound": "typing.Union[float, tool_sandbox.common.utils.NotGiven]",
    "reminder_timestamp_lowerbound": "typing.Union[float, tool_sandbox.common.utils.NotGiven]",
    "reminder_timestamp_upperbound": "typing.Union[float, tool_sandbox.common.utils.NotGiven]",
    "latitude": "typing.Union[float, tool_sandbox.common.utils.NotGiven]",
    "longitude": "typing.Union[float, tool_sandbox.common.utils.NotGiven]",
}


def _type_error(name, value, annotation):
    return f"TypeError: Parameter '{name}' is of type '{type(value)}', but expected '{annotation}'."


def _annotation(tool, name, kind):
    if tool == "modify_reminder" and name in MODIFY_ANNOTATIONS:
        return MODIFY_ANNOTATIONS[name]
    if tool == "search_reminder":
        return SEARCH_ANNOTATIONS[name]
    return ANNOTATIONS[kind]


def _validate(tool, args):
    specification = PARAMETERS[tool]
    for name in args:
        if name not in specification:
            return None, f"TypeError: got an unexpected keyword argument '{name}'"
    values = {}
    for name, (kind, required, default) in specification.items():
        if name not in args:
            if required:
                return None, f"TypeError: missing a required argument: '{name}'"
            values[name] = default
            continue
        value = args[name]
        valid = False
        if kind == "str":
            valid = type(value) is str
        elif kind == "int":
            valid = type(value) in (int, bool)
        elif kind == "float":
            valid = type(value) in (float, int, bool)
        elif kind == "optional_float":
            valid = value is None or type(value) in (float, int, bool)
        elif kind == "nullable_float":
            valid = value is None or type(value) in (float, int, bool)
        if not valid:
            return None, _type_error(name, value, _annotation(tool, name, kind))
        if kind in ("float", "optional_float", "nullable_float") and value is not None:
            try:
                value = float(value)
            except OverflowError:
                return None, "OverflowError: int too large to convert to float"
        elif kind == "int":
            value = int(value)
        values[name] = value
    return values, None


def _range_error(name, value, minimum, maximum):
    if value < minimum:
        return f"ValueError: Parameter '{name}' is smaller than its valid range minimum of {minimum}."
    if value > maximum:
        return f"ValueError: Parameter '{name}' is larger than its valid range maximum of {maximum}."
    return None


def _validate_ranges(values, timestamp_names=(), coordinate_names=()):
    for name in timestamp_names:
        value = values.get(name, NOT_GIVEN)
        if value is not NOT_GIVEN:
            error = _range_error(name, value, MIN_TIMESTAMP, MAX_TIMESTAMP)
            if error:
                return error
    for name in coordinate_names:
        value = values.get(name, NOT_GIVEN)
        if value is not NOT_GIVEN and value is not None:
            minimum, maximum = (-90.0, 90.0) if name == "latitude" else (-180.0, 180.0)
            error = _range_error(name, value, minimum, maximum)
            if error:
                return error
    return None


def _contains_surrogate(value):
    return any(0xD800 <= ord(character) <= 0xDFFF for character in value)


def _process_text(value):
    return re.sub(r"[^a-z0-9]+", " ", value.lower()).strip()


def _lcs_length(first, second):
    if len(first) > len(second):
        first, second = second, first
    previous = [0] * (len(first) + 1)
    for second_character in second:
        current = [0]
        for index, first_character in enumerate(first, 1):
            if first_character == second_character:
                current.append(previous[index - 1] + 1)
            else:
                current.append(max(previous[index], current[-1]))
        previous = current
    return previous[-1]


def _ratio(first, second):
    if not first and not second:
        return 100.0
    if not first or not second:
        return 0.0
    return 200.0 * _lcs_length(first, second) / (len(first) + len(second))


def _partial_ratio_indel(first, second, score_cutoff):
    if not first or not second:
        return 0.0
    shorter, longer = (first, second) if len(first) <= len(second) else (second, first)
    short_length = len(shorter)
    long_length = len(longer)
    window = short_length - int(score_cutoff * short_length / 100.0)
    if window < 0:
        return 0.0
    best = 0
    for base in range(-short_length, long_length + 1):
        previous = [0] * (short_length + 1)
        for long_index, long_character in enumerate(longer, 1):
            current = [0]
            for short_index, short_character in enumerate(shorter, 1):
                offset = long_index - short_index
                if base <= offset <= base + 3 * window and short_character == long_character:
                    current.append(previous[short_index - 1] + 1)
                else:
                    current.append(max(previous[short_index], current[-1]))
            previous = current
        best = max(best, previous[-1])
    return 100.0 * best / short_length


def _token_sort_ratio(first, second):
    first_tokens = " ".join(sorted(first.split()))
    second_tokens = " ".join(sorted(second.split()))
    return _ratio(first_tokens, second_tokens)


def _token_set_ratio(first, second):
    first_tokens = set(first.split())
    second_tokens = set(second.split())
    intersection = sorted(first_tokens & second_tokens)
    first_rest = sorted(first_tokens - second_tokens)
    second_rest = sorted(second_tokens - first_tokens)
    shared = " ".join(intersection)
    combined_first = " ".join(intersection + first_rest).strip()
    combined_second = " ".join(intersection + second_rest).strip()
    return max(_ratio(shared, combined_first), _ratio(shared, combined_second), _ratio(combined_first, combined_second))


@lru_cache(maxsize=4096)
def _weighted_ratio(first, second):
    first = _process_text(first)
    second = _process_text(second)
    if not first or not second:
        return 0.0
    base = _ratio(first, second)
    if base == 100.0:
        return 100.0
    length_ratio = max(len(first), len(second)) / min(len(first), len(second))
    partial = 0.0
    if length_ratio >= 1.5:
        partial_scale = 0.6 if length_ratio > 8.0 else 0.9
        partial = partial_scale * _partial_ratio_indel(first, second, 50.0 / partial_scale)
    return max(
        base,
        partial,
        0.95 * _token_sort_ratio(first, second),
        0.95 * _token_set_ratio(first, second),
    )


class Env:
    def __init__(self):
        self._state = {}
        self._rows = []
        self._seed_order = []
        self._task_id = ""
        self._id_counter = 0

    def reset(self, task_id: str) -> None:
        pre_states = Path(os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES))
        index_path = pre_states.parent / "pre_state_index.json"
        with index_path.open("r", encoding="utf-8") as handle:
            index = json.load(handle)
        if task_id not in index:
            raise ValueError(f"Unknown task_id: {task_id}")
        state_path = Path(index[task_id])
        if not state_path.is_absolute():
            state_path = pre_states.parent / state_path
        with state_path.open("r", encoding="utf-8") as handle:
            loaded = json.load(handle)
        self._state = copy.deepcopy(loaded)
        self._rows = []
        self._seed_order = list(loaded["REMINDER"]["seed"])
        self._task_id = task_id
        self._id_counter = 0
        for reminder_id, record in loaded["REMINDER"]["seed"].items():
            row = {"reminder_id": reminder_id, **copy.deepcopy(record)}
            self._rows.append(row)
        for record in loaded["REMINDER"]["new"]:
            row = copy.deepcopy(record)
            if "reminder_id" not in row:
                row["reminder_id"] = self._fresh_id(task_id)
            self._rows.append(row)

    def _fresh_id(self, salt=""):
        while True:
            digest = hashlib.sha256(f"{self._task_id}:{salt}:{self._id_counter}".encode()).digest()
            self._id_counter += 1
            candidate = str(uuid.UUID(bytes=digest[:16], version=4))
            if candidate not in self._seed_order and all(row["reminder_id"] != candidate for row in self._rows):
                return candidate

    def state(self) -> dict:
        result = copy.deepcopy(self._state)
        if not result:
            return result
        reminder = result["REMINDER"]
        seed = {}
        by_id = {}
        for row in self._rows:
            by_id.setdefault(row["reminder_id"], []).append(row)
        for reminder_id in self._seed_order:
            if reminder_id in by_id:
                record = copy.deepcopy(by_id[reminder_id][0])
                record.pop("reminder_id", None)
                seed[reminder_id] = record
        new = []
        for row in self._rows:
            if row["reminder_id"] not in self._seed_order:
                record = copy.deepcopy(row)
                record.pop("reminder_id", None)
                new.append(record)
        reminder["seed"] = seed
        reminder["new"] = new
        reminder["id_anomalies"] = sorted(
            reminder_id for reminder_id, rows in by_id.items() if len(rows) > 1
        )
        return result

    def call(self, tool: str, args: dict) -> dict:
        safe_args = args if isinstance(args, dict) else {}
        response = {"tool": tool, "args": safe_args, "ok": False, "result": None, "error": None}
        try:
            if tool not in PARAMETERS:
                response["error"] = f"Unknown tool '{tool}': not part of this unit's surface"
                return response
            if not isinstance(args, dict):
                response["error"] = "TypeError: tool arguments must be a dict"
                return response
            if tool == "get_current_location":
                values = {}
            else:
                values, error = _validate(tool, args)
                if error:
                    response["error"] = error
                    return response
            result = self._execute(tool, values)
            response["ok"] = True
            response["result"] = result
        except Exception as error:
            response["ok"] = False
            response["result"] = None
            response["error"] = f"{type(error).__name__}: {error}"
        return response

    def _execute(self, tool, values):
        if tool == "add_reminder":
            return self._add(values)
        if tool == "modify_reminder":
            return self._modify(values)
        if tool == "search_reminder":
            return self._search(values)
        if tool == "remove_reminder":
            return self._remove(values)
        if tool == "get_current_timestamp":
            return NOW
        if tool == "timestamp_to_datetime_info":
            error = _validate_ranges(values, timestamp_names=("timestamp",))
            if error:
                raise ValueError(error.removeprefix("ValueError: "))
            value = values["timestamp"]
            if math.isnan(value):
                raise ValueError("cannot convert NaN to datetime")
            local = dt.datetime.fromtimestamp(value, LOCAL_TIMEZONE)
            return {
                "year": local.year,
                "month": local.month,
                "day": local.day,
                "hour": local.hour,
                "minute": local.minute,
                "second": local.second,
                "isoweekday": local.isoweekday(),
            }
        if tool == "datetime_info_to_timestamp":
            local = dt.datetime(
                values["year"], values["month"], values["day"], values["hour"],
                values["minute"], values["second"], tzinfo=LOCAL_TIMEZONE, fold=0,
            )
            return float(local.timestamp())
        if tool == "shift_timestamp":
            return self._shift(values)
        if tool == "get_current_location":
            settings = self._state.get("SETTING", [])
            if not settings:
                raise RuntimeError("No setting row found")
            if not settings[0]["location_service"]:
                raise PermissionError("Location service is not enabled.")
            return {"latitude": settings[0]["latitude"], "longitude": settings[0]["longitude"]}
        raise RuntimeError("unreachable")

    def _add(self, values):
        error = _validate_ranges(
            values, timestamp_names=("reminder_timestamp",), coordinate_names=("latitude", "longitude")
        )
        if error:
            raise ValueError(error.removeprefix("ValueError: "))
        if _contains_surrogate(values["content"]):
            raise PanicException("called Result::unwrap() on an Err value: surrogates not allowed")
        reminder_id = self._fresh_id()
        row = {
            "reminder_id": reminder_id,
            "content": values["content"],
            "creation_timestamp": NOW,
            "reminder_timestamp": values["reminder_timestamp"],
            "latitude": values["latitude"],
            "longitude": values["longitude"],
        }
        self._rows.append(row)
        return reminder_id

    def _modify(self, values):
        error = _validate_ranges(
            values, timestamp_names=("reminder_timestamp",), coordinate_names=("latitude", "longitude")
        )
        if error:
            raise ValueError(error.removeprefix("ValueError: "))
        update_names = ("content", "reminder_timestamp", "latitude", "longitude")
        if all(values[name] is NOT_GIVEN for name in update_names):
            raise ValueError("No update information given. Provide at least one field to update.")
        reminder_id = values["reminder_id"]
        matches = [index for index, row in enumerate(self._rows) if row["reminder_id"] == reminder_id]
        if not matches:
            raise NoDataError(f"No db entry matching reminder_id='{reminder_id}' found")
        if len(matches) > 1:
            raise DuplicateError(f"Multiple db entries matching reminder_id='{reminder_id}' found")
        index = matches[0]
        row = self._rows.pop(index)
        if values["content"] is not NOT_GIVEN and _contains_surrogate(values["content"]):
            raise PanicException("called Result::unwrap() on an Err value: surrogates not allowed")
        for name in update_names:
            if values[name] is not NOT_GIVEN:
                row[name] = values[name]
        row["creation_timestamp"] = NOW
        self._rows.append(row)
        return None

    def _search(self, values):
        error = _validate_ranges(
            values,
            timestamp_names=(
                "creation_timestamp_lowerbound", "creation_timestamp_upperbound",
                "reminder_timestamp_lowerbound", "reminder_timestamp_upperbound",
            ),
            coordinate_names=("latitude", "longitude"),
        )
        if error:
            raise ValueError(error.removeprefix("ValueError: "))
        if all(value is NOT_GIVEN for value in values.values()):
            raise ValueError("No search criteria are given. Provide at least one search criterion.")
        rows = list(self._rows)
        if values["content"] is not NOT_GIVEN:
            scored = [(_weighted_ratio(values["content"], row["content"]), index, row) for index, row in enumerate(rows)]
            scored = [entry for entry in scored if entry[0] >= 50.0]
            scored.sort(key=lambda entry: (-entry[0], entry[1]))
            rows = [entry[2] for entry in scored]
        for name in ("reminder_id", "latitude", "longitude"):
            if values[name] is not NOT_GIVEN:
                rows = [row for row in rows if row[name] == values[name]]
        bounds = (
            ("creation_timestamp_lowerbound", "creation_timestamp", True),
            ("creation_timestamp_upperbound", "creation_timestamp", False),
            ("reminder_timestamp_lowerbound", "reminder_timestamp", True),
            ("reminder_timestamp_upperbound", "reminder_timestamp", False),
        )
        for argument, field, lower in bounds:
            bound = values[argument]
            if bound is NOT_GIVEN:
                continue
            if lower:
                rows = [row for row in rows if bound <= row[field]]
            else:
                rows = [row for row in rows if row[field] <= bound]
        return [copy.deepcopy(row) for row in rows]

    def _remove(self, values):
        reminder_id = values["reminder_id"]
        matches = [row for row in self._rows if row["reminder_id"] == reminder_id]
        if not matches:
            raise NoDataError("No db entry matching predicate=<Expr ...> found")
        self._rows = [row for row in self._rows if row["reminder_id"] != reminder_id]
        return reminder_id

    def _shift(self, values):
        error = _validate_ranges(values, timestamp_names=("timestamp",))
        if error:
            raise ValueError(error.removeprefix("ValueError: "))
        if math.isnan(values["timestamp"]):
            raise ValueError("cannot convert NaN to datetime")
        local = dt.datetime.fromtimestamp(values["timestamp"], LOCAL_TIMEZONE)
        try:
            shifted = local + dt.timedelta(
                weeks=values["weeks"], days=values["days"], hours=values["hours"],
                minutes=values["minutes"], seconds=values["seconds"],
            )
            return float(shifted.timestamp())
        except OverflowError:
            raise OverflowError("date value out of range") from None
