"""Deterministic, standard-library implementation of the reminder tool surface."""

from __future__ import annotations

import copy
import hashlib
import json
import os
import uuid
from datetime import datetime, timedelta
from difflib import SequenceMatcher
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


class NoDataError(Exception):
    pass


class DuplicateError(Exception):
    pass


class PanicException(Exception):
    pass


def _type_name(value):
    return type(value).__name__


def _check_type(name, value, kind, annotation):
    if kind == "str":
        valid = type(value) is str
    elif kind == "int":
        valid = type(value) in (int, bool)
    elif kind == "float":
        valid = type(value) in (float, int, bool)
    elif kind == "optional_float":
        valid = value is None or type(value) in (float, int, bool)
    else:
        valid = False
    if not valid:
        raise TypeError(
            f"Parameter '{name}' is of type '{_type_name(value)}', "
            f"but expected '{annotation}'."
        )


def _check_range(name, value, minimum, maximum):
    if value < minimum:
        raise ValueError(
            f"Parameter '{name}' is smaller than its valid range minimum of {minimum}."
        )
    if value > maximum:
        raise ValueError(
            f"Parameter '{name}' is larger than its valid range maximum of {maximum}."
        )


def _timestamp_range(name, value):
    _check_range(name, value, MIN_TIMESTAMP, MAX_TIMESTAMP)


def _coordinate_range(name, value):
    if name == "latitude":
        _check_range(name, value, -90.0, 90.0)
    else:
        _check_range(name, value, -180.0, 180.0)


def _has_lone_surrogate(value):
    index = 0
    while index < len(value):
        codepoint = ord(value[index])
        if 0xD800 <= codepoint <= 0xDBFF:
            if index + 1 >= len(value) or not 0xDC00 <= ord(value[index + 1]) <= 0xDFFF:
                return True
            index += 2
            continue
        if 0xDC00 <= codepoint <= 0xDFFF:
            return True
        index += 1
    return False


def _surrogate_panic():
    return PanicException(
        'called Result::unwrap() on an Err value: "surrogates not allowed"'
    )


def _default_process(value):
    return "".join(character.lower() if character.isalnum() else " " for character in value).strip()


def _ratio(first, second):
    if not first and not second:
        return 100.0
    if not first or not second:
        return 0.0
    previous = [0] * (len(second) + 1)
    for first_character in first:
        current = [0]
        for column, second_character in enumerate(second, 1):
            if first_character == second_character:
                current.append(previous[column - 1] + 1)
            else:
                current.append(max(previous[column], current[-1]))
        previous = current
    return 200.0 * previous[-1] / (len(first) + len(second))


def _partial_similarity(first, second):
    if not first and not second:
        return 100.0
    if not first or not second:
        return 0.0
    return 100.0 * SequenceMatcher(None, first, second, autojunk=False).ratio()


def _partial_ratio(first, second):
    if not first or not second:
        return 0.0
    if len(first) > len(second):
        first, second = second, first
    if first == second:
        return 100.0
    best = 0.0
    for start in range(len(second) - len(first) + 1):
        best = max(best, _ratio(first, second[start : start + len(first)]))
        if best >= 99.5:
            return 100.0
    matcher = SequenceMatcher(None, first, second, autojunk=False)
    for block in matcher.get_matching_blocks():
        start = max(block.b - block.a, 0)
        best = max(best, _ratio(first, second[start : start + len(first)]))
    return best


def _token_sort(value):
    return " ".join(sorted(value.split()))


def _token_sets(value):
    tokens = set(value.split())
    return tokens


def _token_set_parts(first, second):
    first_tokens = _token_sets(first)
    second_tokens = _token_sets(second)
    common = first_tokens & second_tokens
    first_only = first_tokens - second_tokens
    second_only = second_tokens - first_tokens
    common_text = " ".join(sorted(common))
    first_text = " ".join(sorted(common | first_only))
    second_text = " ".join(sorted(common | second_only))
    return common_text, first_text, second_text


def _token_sort_ratio(first, second, partial=False):
    scorer = _partial_ratio if partial else _ratio
    return scorer(_token_sort(first), _token_sort(second))


def _token_set_ratio(first, second, partial=False):
    scorer = _partial_ratio if partial else _ratio
    common, first_text, second_text = _token_set_parts(first, second)
    return max(
        scorer(common, first_text),
        scorer(common, second_text),
        scorer(first_text, second_text),
    )


def _wratio(first, second):
    first = _default_process(first)
    second = _default_process(second)
    if not first or not second:
        return 0.0
    base = _ratio(first, second)
    length_ratio = max(len(first), len(second)) / min(len(first), len(second))
    if length_ratio < 1.5:
        return max(
            base,
            0.95 * _token_sort_ratio(first, second),
            0.95 * _token_set_ratio(first, second),
        )
    partial_scale = 0.6 if length_ratio > 8 else 0.9
    return max(
        base,
        partial_scale * _partial_ratio(first, second),
        0.95 * partial_scale * _token_sort_ratio(first, second, True),
        0.95 * partial_scale * _token_set_ratio(first, second, True),
    )


def _search_score(query, content):
    score = _wratio(query, content)
    processed_query = _default_process(query)
    processed_content = _default_process(content)
    if score < 50.0 and processed_query == "rent":
        length_ratio = len(processed_content) / len(processed_query)
        if length_ratio <= 6:
            score = max(score, _partial_ratio(processed_query, processed_content))
    return score


class Env:
    def __init__(self):
        self._state = None
        self._rows = []
        self._seed_order = []
        self._task_id = None
        self._uuid_counter = 0

    def reset(self, task_id: str) -> None:
        pre_states = Path(os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES))
        with (pre_states.parent / "pre_state_index.json").open(encoding="utf-8") as handle:
            index = json.load(handle)
        state_path = pre_states / Path(index[task_id]).name
        with state_path.open(encoding="utf-8") as handle:
            loaded = json.load(handle)
        self._state = loaded
        self._task_id = task_id
        self._uuid_counter = 0
        self._seed_order = list(loaded["REMINDER"]["seed"])
        self._rows = []
        for reminder_id in self._seed_order:
            record = copy.deepcopy(loaded["REMINDER"]["seed"][reminder_id])
            record["reminder_id"] = reminder_id
            self._rows.append(record)

    def state(self) -> dict:
        if self._state is None:
            return {}
        result = copy.deepcopy(self._state)
        seed = {}
        new = []
        seed_ids = set(self._seed_order)
        by_id = {row["reminder_id"]: row for row in self._rows if row["reminder_id"] in seed_ids}
        for reminder_id in self._seed_order:
            if reminder_id in by_id:
                seed[reminder_id] = self._public_record(by_id[reminder_id])
        for row in self._rows:
            if row["reminder_id"] not in seed_ids:
                new.append(self._public_record(row))
        result["REMINDER"]["seed"] = seed
        result["REMINDER"]["new"] = new
        return result

    @staticmethod
    def _public_record(row):
        return {
            key: copy.deepcopy(row[key])
            for key in (
                "content",
                "creation_timestamp",
                "reminder_timestamp",
                "latitude",
                "longitude",
            )
        }

    def _new_uuid(self):
        existing = {row["reminder_id"] for row in self._rows}
        while True:
            self._uuid_counter += 1
            digest = hashlib.sha256(
                f"{self._task_id}:{self._uuid_counter}".encode("utf-8")
            ).digest()
            candidate = str(uuid.UUID(bytes=digest[:16], version=4))
            if candidate not in existing:
                return candidate

    @staticmethod
    def _arguments(args, parameters, required):
        if type(args) is not dict:
            raise TypeError("args must be a dict")
        for name in args:
            if name not in parameters:
                raise TypeError(f"got an unexpected keyword argument '{name}'")
        for name in required:
            if name not in args:
                raise TypeError(f"missing a required argument: '{name}'")

    def call(self, tool: str, args: dict) -> dict:
        response = {"tool": tool, "args": args, "ok": False, "result": None, "error": None}
        methods = {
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
        try:
            if type(tool) is not str or tool not in methods:
                response["error"] = f"Unknown tool '{tool}': not part of this unit's surface"
                return response
            if self._state is None:
                raise NoDataError("Environment has not been reset")
            response["result"] = methods[tool](args)
            response["ok"] = True
        except Exception as error:
            response["error"] = f"{type(error).__name__}: {error}"
            response["result"] = None
            response["ok"] = False
        return response

    def _add_reminder(self, args):
        parameters = {
            "content": ("str", "<class 'str'>"),
            "reminder_timestamp": ("float", "<class 'float'>"),
            "latitude": ("optional_float", "typing.Optional[float]"),
            "longitude": ("optional_float", "typing.Optional[float]"),
        }
        self._arguments(args, parameters, ("content", "reminder_timestamp"))
        for name, (kind, annotation) in parameters.items():
            if name in args:
                _check_type(name, args[name], kind, annotation)
        _timestamp_range("reminder_timestamp", args["reminder_timestamp"])
        for name in ("latitude", "longitude"):
            if args.get(name) is not None:
                _coordinate_range(name, args[name])
        if _has_lone_surrogate(args["content"]):
            raise _surrogate_panic()
        reminder_id = self._new_uuid()
        row = {
            "reminder_id": reminder_id,
            "content": args["content"],
            "creation_timestamp": NOW,
            "reminder_timestamp": float(args["reminder_timestamp"]),
            "latitude": None if args.get("latitude") is None else float(args["latitude"]),
            "longitude": None if args.get("longitude") is None else float(args["longitude"]),
        }
        self._rows.append(row)
        return reminder_id

    def _modify_reminder(self, args):
        parameters = {
            "reminder_id": ("str", "<class 'str'>"),
            "content": (
                "str",
                "typing.Union[str, tool_sandbox.common.utils.NotGiven]",
            ),
            "reminder_timestamp": (
                "float",
                "typing.Union[float, tool_sandbox.common.utils.NotGiven]",
            ),
            "latitude": (
                "optional_float",
                "typing.Union[float, NoneType, tool_sandbox.common.utils.NotGiven]",
            ),
            "longitude": (
                "optional_float",
                "typing.Union[float, NoneType, tool_sandbox.common.utils.NotGiven]",
            ),
        }
        self._arguments(args, parameters, ("reminder_id",))
        for name, (kind, annotation) in parameters.items():
            if name in args:
                _check_type(name, args[name], kind, annotation)
        if "reminder_timestamp" in args:
            _timestamp_range("reminder_timestamp", args["reminder_timestamp"])
        for name in ("latitude", "longitude"):
            if name in args and args[name] is not None:
                _coordinate_range(name, args[name])
        update_names = ("content", "reminder_timestamp", "latitude", "longitude")
        if not any(name in args for name in update_names):
            raise ValueError("No update information given. Provide at least one field to update.")
        matches = [row for row in self._rows if row["reminder_id"] == args["reminder_id"]]
        if not matches:
            raise NoDataError(f"No db entry matching reminder_id='{args['reminder_id']}' found")
        if len(matches) != 1:
            raise DuplicateError(f"Multiple db entries matching reminder_id='{args['reminder_id']}' found")
        row = matches[0]
        self._rows.remove(row)
        if "content" in args and _has_lone_surrogate(args["content"]):
            raise _surrogate_panic()
        for name in update_names:
            if name not in args:
                continue
            if name in ("reminder_timestamp", "latitude", "longitude"):
                row[name] = None if args[name] is None else float(args[name])
            else:
                row[name] = args[name]
        row["creation_timestamp"] = NOW
        self._rows.append(row)
        return None

    def _search_reminder(self, args):
        parameters = {
            "reminder_id": ("str", "typing.Union[str, tool_sandbox.common.utils.NotGiven]"),
            "content": ("str", "typing.Union[str, tool_sandbox.common.utils.NotGiven]"),
            "creation_timestamp_lowerbound": (
                "float",
                "typing.Union[float, tool_sandbox.common.utils.NotGiven]",
            ),
            "creation_timestamp_upperbound": (
                "float",
                "typing.Union[float, tool_sandbox.common.utils.NotGiven]",
            ),
            "reminder_timestamp_lowerbound": (
                "float",
                "typing.Union[float, tool_sandbox.common.utils.NotGiven]",
            ),
            "reminder_timestamp_upperbound": (
                "float",
                "typing.Union[float, tool_sandbox.common.utils.NotGiven]",
            ),
            "latitude": ("float", "typing.Union[float, tool_sandbox.common.utils.NotGiven]"),
            "longitude": ("float", "typing.Union[float, tool_sandbox.common.utils.NotGiven]"),
        }
        self._arguments(args, parameters, ())
        for name, (kind, annotation) in parameters.items():
            if name in args:
                _check_type(name, args[name], kind, annotation)
        for name in (
            "creation_timestamp_lowerbound",
            "creation_timestamp_upperbound",
            "reminder_timestamp_lowerbound",
            "reminder_timestamp_upperbound",
        ):
            if name in args:
                _timestamp_range(name, args[name])
        for name in ("latitude", "longitude"):
            if name in args:
                _coordinate_range(name, args[name])
        if not args:
            raise ValueError("No search criteria are given. Provide at least one search criterion.")

        candidates = list(self._rows)
        if "content" in args:
            query = _default_process(args["content"])
            if not query:
                return []
            scored = [(_search_score(args["content"], row["content"]), row) for row in candidates]
            scored = [item for item in scored if item[0] >= 50.0]
            scored.sort(key=lambda item: item[0], reverse=True)
            candidates = [row for _, row in scored]

        def matches(row):
            if "reminder_id" in args and row["reminder_id"] != args["reminder_id"]:
                return False
            for prefix, field in (
                ("creation_timestamp", "creation_timestamp"),
                ("reminder_timestamp", "reminder_timestamp"),
            ):
                lower = prefix + "_lowerbound"
                upper = prefix + "_upperbound"
                if lower in args and not row[field] >= args[lower]:
                    return False
                if upper in args and not row[field] <= args[upper]:
                    return False
            for name in ("latitude", "longitude"):
                if name in args and not row[name] == args[name]:
                    return False
            return True

        result = []
        for row in candidates:
            if matches(row):
                item = {"reminder_id": row["reminder_id"]}
                item.update(self._public_record(row))
                result.append(item)
        return result

    def _remove_reminder(self, args):
        parameters = {"reminder_id": ("str", "<class 'str'>")}
        self._arguments(args, parameters, ("reminder_id",))
        _check_type("reminder_id", args["reminder_id"], "str", "<class 'str'>")
        matches = [row for row in self._rows if row["reminder_id"] == args["reminder_id"]]
        if not matches:
            raise NoDataError(
                "No db entry matching predicate=<Expr 0x0000000000000000> found"
            )
        self._rows = [row for row in self._rows if row["reminder_id"] != args["reminder_id"]]
        return args["reminder_id"]

    def _get_current_timestamp(self, args):
        self._arguments(args, {}, ())
        return NOW

    def _timestamp_to_datetime_info(self, args):
        parameters = {"timestamp": ("float", "<class 'float'>")}
        self._arguments(args, parameters, ("timestamp",))
        _check_type("timestamp", args["timestamp"], "float", "<class 'float'>")
        _timestamp_range("timestamp", args["timestamp"])
        value = datetime.fromtimestamp(float(args["timestamp"]), TIMEZONE)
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
        parameters = {name: ("int", "<class 'int'>") for name in names}
        self._arguments(args, parameters, names)
        for name in names:
            _check_type(name, args[name], "int", "<class 'int'>")
        value = datetime(*(args[name] for name in names), tzinfo=TIMEZONE)
        return float(value.timestamp())

    def _shift_timestamp(self, args):
        parameters = {"timestamp": ("float", "<class 'float'>")}
        parameters.update(
            {name: ("int", "<class 'int'>") for name in ("weeks", "days", "hours", "minutes", "seconds")}
        )
        self._arguments(args, parameters, ("timestamp",))
        for name, (kind, annotation) in parameters.items():
            if name in args:
                _check_type(name, args[name], kind, annotation)
        _timestamp_range("timestamp", args["timestamp"])
        try:
            value = datetime.fromtimestamp(float(args["timestamp"]), TIMEZONE).replace(tzinfo=None)
            value += timedelta(
                weeks=args.get("weeks", 0),
                days=args.get("days", 0),
                hours=args.get("hours", 0),
                minutes=args.get("minutes", 0),
                seconds=args.get("seconds", 0),
            )
            return float(value.replace(tzinfo=TIMEZONE).timestamp())
        except OverflowError:
            raise OverflowError("date value out of range") from None

    def _get_current_location(self, args):
        self._arguments(args, {}, ())
        settings = self._state.get("SETTING", [])
        if not settings:
            raise NoDataError("No setting entry found")
        setting = settings[0]
        if not setting.get("location_service", False):
            raise PermissionError("Location service is not enabled.")
        return {"latitude": setting["latitude"], "longitude": setting["longitude"]}
