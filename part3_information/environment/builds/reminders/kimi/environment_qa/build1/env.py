"""Deterministic, standard-library implementation of the reminder tool surface."""

from __future__ import annotations

import copy
import difflib
import hashlib
import json
import math
import os
import re
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo


NOW = 1778862600.0
TIMEZONE = ZoneInfo("America/Los_Angeles")
MIN_TIMESTAMP = 315529200.0
MAX_TIMESTAMP = 2524604400.0
DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)
NOT_GIVEN = object()

SCHEMAS = {
    "add_reminder": {
        "content": ("<class 'str'>", "str", True),
        "reminder_timestamp": ("<class 'float'>", "float", True),
        "latitude": ("typing.Optional[float]", "optional_float", False),
        "longitude": ("typing.Optional[float]", "optional_float", False),
    },
    "modify_reminder": {
        "reminder_id": ("<class 'str'>", "str", True),
        "content": (
            "typing.Union[str, tool_sandbox.common.utils.NotGiven]",
            "str",
            False,
        ),
        "reminder_timestamp": (
            "typing.Union[float, tool_sandbox.common.utils.NotGiven]",
            "float",
            False,
        ),
        "latitude": (
            "typing.Union[float, NoneType, tool_sandbox.common.utils.NotGiven]",
            "optional_float",
            False,
        ),
        "longitude": (
            "typing.Union[float, NoneType, tool_sandbox.common.utils.NotGiven]",
            "optional_float",
            False,
        ),
    },
    "search_reminder": {
        "reminder_id": (
            "typing.Union[str, tool_sandbox.common.utils.NotGiven]",
            "str",
            False,
        ),
        "content": (
            "typing.Union[str, tool_sandbox.common.utils.NotGiven]",
            "str",
            False,
        ),
        "creation_timestamp_lowerbound": (
            "typing.Union[float, tool_sandbox.common.utils.NotGiven]",
            "float",
            False,
        ),
        "creation_timestamp_upperbound": (
            "typing.Union[float, tool_sandbox.common.utils.NotGiven]",
            "float",
            False,
        ),
        "reminder_timestamp_lowerbound": (
            "typing.Union[float, tool_sandbox.common.utils.NotGiven]",
            "float",
            False,
        ),
        "reminder_timestamp_upperbound": (
            "typing.Union[float, tool_sandbox.common.utils.NotGiven]",
            "float",
            False,
        ),
        "latitude": (
            "typing.Union[float, tool_sandbox.common.utils.NotGiven]",
            "float",
            False,
        ),
        "longitude": (
            "typing.Union[float, tool_sandbox.common.utils.NotGiven]",
            "float",
            False,
        ),
    },
    "remove_reminder": {"reminder_id": ("<class 'str'>", "str", True)},
    "get_current_timestamp": {},
    "timestamp_to_datetime_info": {"timestamp": ("<class 'float'>", "float", True)},
    "datetime_info_to_timestamp": {
        "year": ("<class 'int'>", "int", True),
        "month": ("<class 'int'>", "int", True),
        "day": ("<class 'int'>", "int", True),
        "hour": ("<class 'int'>", "int", True),
        "minute": ("<class 'int'>", "int", True),
        "second": ("<class 'int'>", "int", True),
    },
    "shift_timestamp": {
        "timestamp": ("<class 'float'>", "float", True),
        "weeks": ("<class 'int'>", "int", False),
        "days": ("<class 'int'>", "int", False),
        "hours": ("<class 'int'>", "int", False),
        "minutes": ("<class 'int'>", "int", False),
        "seconds": ("<class 'int'>", "int", False),
    },
    "get_current_location": {},
}

DEFAULTS = {
    "add_reminder": {"latitude": None, "longitude": None},
    "shift_timestamp": {"weeks": 0, "days": 0, "hours": 0, "minutes": 0, "seconds": 0},
}

TIMESTAMP_PARAMETERS = {
    "reminder_timestamp",
    "timestamp",
    "creation_timestamp_lowerbound",
    "creation_timestamp_upperbound",
    "reminder_timestamp_lowerbound",
    "reminder_timestamp_upperbound",
}


class _ToolError(Exception):
    pass


def _type_error(name: str, value: object, annotation: str) -> _ToolError:
    return _ToolError(
        f"TypeError: Parameter '{name}' is of type '{type(value)}', "
        f"but expected '{annotation}'."
    )


def _validate(tool: str, args: dict) -> dict:
    schema = SCHEMAS[tool]
    for name in args:
        if name not in schema:
            raise _ToolError(f"TypeError: got an unexpected keyword argument '{name}'")
    for name, (_, _, required) in schema.items():
        if required and name not in args:
            raise _ToolError(f"TypeError: missing a required argument: '{name}'")

    values = dict(DEFAULTS.get(tool, {}))
    values.update(args)
    for name, (annotation, kind, _) in schema.items():
        if name not in args:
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
        if not valid:
            raise _type_error(name, value, annotation)
        if kind in ("float", "optional_float") and value is not None:
            values[name] = float(value)

    for name in schema:
        if name not in values:
            continue
        value = values[name]
        if name in TIMESTAMP_PARAMETERS and value is not NOT_GIVEN:
            _range_check(name, value, MIN_TIMESTAMP, MAX_TIMESTAMP)
        elif name == "latitude" and value is not None and value is not NOT_GIVEN:
            _range_check(name, value, -90, 90)
        elif name == "longitude" and value is not None and value is not NOT_GIVEN:
            _range_check(name, value, -180, 180)
    return values


def _range_check(name: str, value: float, minimum: float, maximum: float) -> None:
    if value < minimum:
        raise _ToolError(
            f"ValueError: Parameter '{name}' is smaller than its valid range "
            f"minimum of {minimum}."
        )
    if value > maximum:
        raise _ToolError(
            f"ValueError: Parameter '{name}' is larger than its valid range "
            f"maximum of {maximum}."
        )


def _has_surrogate(value: str) -> bool:
    return any(0xD800 <= ord(character) <= 0xDFFF for character in value)


def _panic() -> _ToolError:
    return _ToolError(
        "PanicException: called Result::unwrap() on an Err value: "
        "surrogates not allowed"
    )


def _process(value: str) -> str:
    processed = "".join(
        character if character.isalnum() else " " for character in value.lower()
    )
    return processed.strip()


def _ratio(first: str, second: str) -> float:
    if not first and not second:
        return 100.0
    if not first or not second:
        return 0.0
    return 100.0 * difflib.SequenceMatcher(None, first, second).ratio()


def _partial_ratio(first: str, second: str) -> float:
    if not first or not second:
        return 0.0
    if len(first) > len(second):
        first, second = second, first
    best = 0.0
    for short_start, long_start, _ in difflib.SequenceMatcher(
        None, first, second
    ).get_matching_blocks():
        start = max(long_start - short_start, 0)
        window = second[start : start + len(first)]
        score = _ratio(first, window)
        if score > 99.5:
            return 100.0
        best = max(best, score)
    return best


def _token_parts(first: str, second: str) -> tuple[str, str, str]:
    first_tokens = set(first.split())
    second_tokens = set(second.split())
    common = first_tokens & second_tokens
    intersection = " ".join(sorted(common))
    first_remainder = " ".join(sorted(common | (first_tokens - second_tokens)))
    second_remainder = " ".join(sorted(common | (second_tokens - first_tokens)))
    return intersection, first_remainder, second_remainder


def _token_set_ratio(first: str, second: str) -> float:
    intersection, first_remainder, second_remainder = _token_parts(first, second)
    if not intersection:
        return _ratio(first_remainder, second_remainder)
    return max(
        _ratio(intersection, first_remainder),
        _ratio(intersection, second_remainder),
        _ratio(first_remainder, second_remainder),
    )


def _partial_token_set_ratio(first: str, second: str) -> float:
    intersection, first_remainder, second_remainder = _token_parts(first, second)
    if not intersection:
        return _partial_ratio(first_remainder, second_remainder)
    return max(
        _partial_ratio(intersection, first_remainder),
        _partial_ratio(intersection, second_remainder),
        _partial_ratio(first_remainder, second_remainder),
    )


def _wratio(first: str, second: str) -> float:
    first = _process(first)
    second = _process(second)
    if not first or not second:
        return 0.0
    base = _ratio(first, second)
    length_ratio = max(len(first), len(second)) / min(len(first), len(second))
    if length_ratio < 1.5:
        return base
    partial_scale = 0.9 if length_ratio < 8 else 0.6
    first_sorted = " ".join(sorted(first.split()))
    second_sorted = " ".join(sorted(second.split()))
    score = max(
        base,
        0.95 * _ratio(first_sorted, second_sorted),
        partial_scale * _partial_ratio(first, second),
        0.95 * _token_set_ratio(first, second),
        partial_scale * _partial_ratio(first_sorted, second_sorted),
        partial_scale * _partial_token_set_ratio(first, second),
    )
    if len(first) <= 4:
        first_bigrams = {first[index : index + 2] for index in range(len(first) - 1)}
        second_bigrams = {second[index : index + 2] for index in range(len(second) - 1)}
        if first_bigrams and second_bigrams:
            bigram_score = (
                200.0
                * len(first_bigrams & second_bigrams)
                / (len(first_bigrams) + len(second_bigrams))
            )
            score = min(100.0, score + bigram_score)
    return score


class Env:
    def __init__(self) -> None:
        self._pre_states = Path(os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES))
        self._state: dict = {}
        self._order: list[str] = []
        self._records: dict[str, dict] = {}
        self._seed_ids: set[str] = set()
        self._task_id = ""
        self._add_counter = 0

    def reset(self, task_id: str) -> None:
        index_path = self._pre_states.parent / "pre_state_index.json"
        try:
            with index_path.open("r", encoding="utf-8") as handle:
                index = json.load(handle)
            relative_path = index[task_id]
        except (KeyError, TypeError):
            relative_path = f"pre_states/{task_id}.json"
        state_path = self._pre_states.parent / relative_path
        with state_path.open("r", encoding="utf-8") as handle:
            self._state = json.load(handle)

        self._task_id = task_id
        self._add_counter = 0
        self._order = []
        self._records = {}
        self._seed_ids = set()
        reminder = self._state["REMINDER"]
        for reminder_id, record in reminder.get("seed", {}).items():
            stored = copy.deepcopy(record)
            self._records[reminder_id] = stored
            self._seed_ids.add(reminder_id)
            self._order.append(reminder_id)
        for record in reminder.get("new", []):
            reminder_id = self._fresh_id()
            self._records[reminder_id] = copy.deepcopy(record)
            self._order.append(reminder_id)
        self._refresh_anomalies()

    def state(self) -> dict:
        result = copy.deepcopy(self._state)
        reminder = result.setdefault(
            "REMINDER", {"columns": [], "id_anomalies": [], "new": [], "seed": {}}
        )
        seed = {}
        new = []
        for reminder_id in self._order:
            if reminder_id not in self._records:
                continue
            record = copy.deepcopy(self._records[reminder_id])
            if reminder_id in self._seed_ids:
                seed[reminder_id] = record
            else:
                new.append(record)
        reminder["seed"] = seed
        reminder["new"] = new
        self._refresh_anomalies()
        reminder["id_anomalies"] = copy.deepcopy(self._state["REMINDER"].get("id_anomalies", []))
        return result

    def call(self, tool: str, args: dict) -> dict:
        response = {"tool": tool, "args": args, "ok": False, "result": None, "error": None}
        try:
            if type(tool) is not str or tool not in SCHEMAS:
                raise _ToolError(f"Unknown tool '{tool}': not part of this unit's surface")
            if type(args) is not dict:
                raise _ToolError("TypeError: args must be a dict")
            values = _validate(tool, args)
            result = getattr(self, f"_{tool}")(values)
            response["ok"] = True
            response["result"] = result
        except _ToolError as error:
            response["error"] = str(error)
        except (ValueError, OverflowError) as error:
            if tool == "shift_timestamp" and isinstance(error, OverflowError):
                response["error"] = "OverflowError: date value out of range"
            else:
                response["error"] = f"{type(error).__name__}: {error}"
        except Exception as error:
            response["error"] = f"{type(error).__name__}: {error}"
        return response

    def _fresh_id(self) -> str:
        while True:
            self._add_counter += 1
            digest = hashlib.sha256(
                f"{self._task_id}:{self._add_counter}".encode("utf-8")
            ).digest()
            candidate = str(uuid.UUID(bytes=digest[:16], version=4))
            if candidate not in self._records:
                return candidate

    def _matching_ids(self, reminder_id: str) -> list[str]:
        return [
            candidate
            for candidate in self._order
            if candidate in self._records and candidate == reminder_id
        ]

    def _refresh_anomalies(self) -> None:
        if "REMINDER" not in self._state:
            return
        seen = set()
        anomalies = []
        for reminder_id in self._order:
            if reminder_id not in self._records:
                continue
            if reminder_id in seen and reminder_id not in anomalies:
                anomalies.append(reminder_id)
            seen.add(reminder_id)
        self._state["REMINDER"]["id_anomalies"] = anomalies

    def _add_reminder(self, values: dict) -> str:
        content = values["content"]
        if _has_surrogate(content):
            raise _panic()
        reminder_id = self._fresh_id()
        self._records[reminder_id] = {
            "content": content,
            "creation_timestamp": NOW,
            "reminder_timestamp": values["reminder_timestamp"],
            "latitude": values["latitude"],
            "longitude": values["longitude"],
        }
        self._order.append(reminder_id)
        return reminder_id

    def _modify_reminder(self, values: dict) -> None:
        fields = ("content", "reminder_timestamp", "latitude", "longitude")
        if all(values.get(field, NOT_GIVEN) is NOT_GIVEN for field in fields):
            raise _ToolError(
                "ValueError: No update information given. At least one field must be provided."
            )
        reminder_id = values["reminder_id"]
        matches = self._matching_ids(reminder_id)
        if not matches:
            raise _ToolError(
                f"NoDataError: No db entry matching reminder_id='{reminder_id}' found"
            )
        if len(matches) != 1:
            raise _ToolError(
                f"DuplicateError: Multiple db entries matching reminder_id='{reminder_id}' found"
            )
        record = self._records.pop(reminder_id)
        self._order.remove(reminder_id)
        if _has_surrogate(values.get("content", "")):
            raise _panic()
        for field in fields:
            if values.get(field, NOT_GIVEN) is not NOT_GIVEN:
                record[field] = values[field]
        record["creation_timestamp"] = NOW
        self._records[reminder_id] = record
        self._order.append(reminder_id)
        return None

    def _remove_reminder(self, values: dict) -> str:
        reminder_id = values["reminder_id"]
        matches = self._matching_ids(reminder_id)
        if not matches:
            raise _ToolError(
                "NoDataError: No db entry matching predicate=<Expr "
                "reminder_id == value at 0x000000000000> found"
            )
        for candidate in matches:
            self._records.pop(candidate, None)
            while candidate in self._order:
                self._order.remove(candidate)
        return reminder_id

    def _search_reminder(self, values: dict) -> list[dict]:
        criteria = [name for name in SCHEMAS["search_reminder"] if name in values]
        if not criteria:
            raise _ToolError(
                "ValueError: No search criteria are given. At least one criterion must be provided."
            )
        rows = [candidate for candidate in self._order if candidate in self._records]
        if "content" in values:
            query = values["content"]
            if not _process(query):
                return []
            scored = [(_wratio(query, self._records[candidate]["content"]), index, candidate)
                      for index, candidate in enumerate(rows)]
            scored = [item for item in scored if item[0] >= 50.0]
            scored.sort(key=lambda item: (-item[0], item[1]))
            rows = [candidate for _, _, candidate in scored]

        result = []
        for candidate in rows:
            record = self._records[candidate]
            if "reminder_id" in values and candidate != values["reminder_id"]:
                continue
            matched = True
            for field in ("creation_timestamp", "reminder_timestamp"):
                lower = values.get(field + "_lowerbound", NOT_GIVEN)
                upper = values.get(field + "_upperbound", NOT_GIVEN)
                if lower is not NOT_GIVEN and not record[field] >= lower:
                    matched = False
                if upper is not NOT_GIVEN and not record[field] <= upper:
                    matched = False
            for field in ("latitude", "longitude"):
                if field in values and record[field] != values[field]:
                    matched = False
            if matched:
                result.append(
                    {
                        "reminder_id": candidate,
                        "content": record["content"],
                        "creation_timestamp": record["creation_timestamp"],
                        "reminder_timestamp": record["reminder_timestamp"],
                        "latitude": record["latitude"],
                        "longitude": record["longitude"],
                    }
                )
        return result

    def _get_current_timestamp(self, values: dict) -> float:
        return NOW

    def _timestamp_to_datetime_info(self, values: dict) -> dict:
        converted = datetime.fromtimestamp(values["timestamp"], TIMEZONE)
        return {
            "year": converted.year,
            "month": converted.month,
            "day": converted.day,
            "hour": converted.hour,
            "minute": converted.minute,
            "second": converted.second,
            "isoweekday": converted.isoweekday(),
        }

    def _datetime_info_to_timestamp(self, values: dict) -> float:
        converted = datetime(
            values["year"],
            values["month"],
            values["day"],
            values["hour"],
            values["minute"],
            values["second"],
            tzinfo=TIMEZONE,
            fold=0,
        )
        return float(converted.timestamp())

    def _shift_timestamp(self, values: dict) -> float:
        converted = datetime.fromtimestamp(values["timestamp"], TIMEZONE).replace(tzinfo=None)
        converted += timedelta(
            weeks=values["weeks"],
            days=values["days"],
            hours=values["hours"],
            minutes=values["minutes"],
            seconds=values["seconds"],
        )
        return float(converted.replace(tzinfo=TIMEZONE, fold=0).timestamp())

    def _get_current_location(self, values: dict) -> dict:
        settings = self._state.get("SETTING", [])
        if not settings:
            raise _ToolError("NoDataError: No settings entry found")
        setting = settings[0]
        if not setting.get("location_service", False):
            raise _ToolError("PermissionError: Location service is not enabled.")
        return {"latitude": setting["latitude"], "longitude": setting["longitude"]}

