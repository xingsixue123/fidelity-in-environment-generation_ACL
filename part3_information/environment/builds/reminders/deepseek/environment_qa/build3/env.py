import copy
import hashlib
import json
import math
import os
import re
import uuid
from collections import Counter
from datetime import datetime, timedelta
from functools import lru_cache
from zoneinfo import ZoneInfo


NOW = 1778862600.0
TZ = ZoneInfo("America/Los_Angeles")
DEFAULT_PRE_STATES = "<data>/pre_states"
TS_MIN = 315529200.0
TS_MAX = 2524604400.0
LAT_MIN = -90
LAT_MAX = 90
LON_MIN = -180
LON_MAX = 180

TASK_FILE_MAP = {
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

TOOL_NAMES = {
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

TOOL_SPECS = {
    "add_reminder": [
        ("content", "str", True, "<class 'str'>"),
        ("reminder_timestamp", "float", True, "<class 'float'>"),
        ("latitude", "opt_float", False, "typing.Optional[float]"),
        ("longitude", "opt_float", False, "typing.Optional[float]"),
    ],
    "modify_reminder": [
        ("reminder_id", "str", True, "<class 'str'>"),
        ("content", "str_ng", False, "typing.Union[str, tool_sandbox.common.utils.NotGiven]"),
        ("reminder_timestamp", "float_ng", False, "typing.Union[float, tool_sandbox.common.utils.NotGiven]"),
        ("latitude", "opt_float_ng", False, "typing.Union[float, NoneType, tool_sandbox.common.utils.NotGiven]"),
        ("longitude", "opt_float_ng", False, "typing.Union[float, NoneType, tool_sandbox.common.utils.NotGiven]"),
    ],
    "search_reminder": [
        ("reminder_id", "str_ng", False, "typing.Union[str, tool_sandbox.common.utils.NotGiven]"),
        ("content", "str_ng", False, "typing.Union[str, tool_sandbox.common.utils.NotGiven]"),
        ("creation_timestamp_lowerbound", "float_ng", False, "typing.Union[float, tool_sandbox.common.utils.NotGiven]"),
        ("creation_timestamp_upperbound", "float_ng", False, "typing.Union[float, tool_sandbox.common.utils.NotGiven]"),
        ("reminder_timestamp_lowerbound", "float_ng", False, "typing.Union[float, tool_sandbox.common.utils.NotGiven]"),
        ("reminder_timestamp_upperbound", "float_ng", False, "typing.Union[float, tool_sandbox.common.utils.NotGiven]"),
        ("latitude", "float_ng", False, "typing.Union[float, tool_sandbox.common.utils.NotGiven]"),
        ("longitude", "float_ng", False, "typing.Union[float, tool_sandbox.common.utils.NotGiven]"),
    ],
    "remove_reminder": [
        ("reminder_id", "str", True, "<class 'str'>"),
    ],
    "get_current_timestamp": [],
    "timestamp_to_datetime_info": [
        ("timestamp", "float", True, "<class 'float'>"),
    ],
    "datetime_info_to_timestamp": [
        ("year", "int", True, "<class 'int'>"),
        ("month", "int", True, "<class 'int'>"),
        ("day", "int", True, "<class 'int'>"),
        ("hour", "int", True, "<class 'int'>"),
        ("minute", "int", True, "<class 'int'>"),
        ("second", "int", True, "<class 'int'>"),
    ],
    "shift_timestamp": [
        ("timestamp", "float", True, "<class 'float'>"),
        ("weeks", "int", False, "<class 'int'>"),
        ("days", "int", False, "<class 'int'>"),
        ("hours", "int", False, "<class 'int'>"),
        ("minutes", "int", False, "<class 'int'>"),
        ("seconds", "int", False, "<class 'int'>"),
    ],
    "get_current_location": [],
}


class ToolError(Exception):
    def __init__(self, kind, message):
        super().__init__(message)
        self.kind = kind
        self.message = message


def _default_process(text):
    chars = [ch if ch.isalnum() else " " for ch in text.lower()]
    return " ".join("".join(chars).split())


@lru_cache(maxsize=8192)
def _lcs_length(a, b):
    if len(a) < len(b):
        a, b = b, a
    previous = [0] * (len(b) + 1)
    for char_a in a:
        current = [0] * (len(b) + 1)
        for index, char_b in enumerate(b, 1):
            if char_a == char_b:
                current[index] = previous[index - 1] + 1
            else:
                current[index] = previous[index] if previous[index] >= current[index - 1] else current[index - 1]
        previous = current
    return previous[-1]


def _ratio(a, b):
    if not a or not b:
        return 0.0
    distance = len(a) + len(b) - 2 * _lcs_length(a, b)
    return 100.0 * (1.0 - distance / (len(a) + len(b)))


def _partial_ratio(a, b):
    if not a or not b:
        return 0.0
    if len(a) > len(b):
        a, b = b, a
    shorter_length = len(a)
    best = 0.0
    for start in range(len(b)):
        score = _ratio(a, b[start:start + shorter_length])
        if score > best:
            best = score
    return best


def _token_sort_strings(a, b):
    return " ".join(sorted(a.split())), " ".join(sorted(b.split()))


def _token_sort_ratio(a, b, partial=False):
    first, second = _token_sort_strings(a, b)
    return _partial_ratio(first, second) if partial else _ratio(first, second)


def _token_set_ratio(a, b, partial=False):
    measure = _partial_ratio if partial else _ratio
    tokens_a = set(a.split())
    tokens_b = set(b.split())
    intersection = tokens_a & tokens_b
    diff_a = tokens_a - tokens_b
    diff_b = tokens_b - tokens_a
    section = " ".join(sorted(intersection))
    combined_a = (section + " " + " ".join(sorted(diff_a))).strip()
    combined_b = (section + " " + " ".join(sorted(diff_b))).strip()
    return max(measure(section, combined_a), measure(section, combined_b), measure(combined_a, combined_b))


def _wratio_processed(a, b):
    if not a or not b:
        return 0.0
    base = _ratio(a, b)
    length_ratio = max(len(a), len(b)) / min(len(a), len(b))
    if length_ratio < 1.5:
        return max(base, _token_sort_ratio(a, b) * 0.95, _token_set_ratio(a, b) * 0.95)
    partial_scale = 0.6 if length_ratio > 8.0 else 0.9
    return max(
        base,
        _partial_ratio(a, b) * partial_scale,
        _token_sort_ratio(a, b, partial=True) * 0.95 * partial_scale,
        _token_set_ratio(a, b, partial=True) * 0.95 * partial_scale,
    )


def _wratio(s1, s2):
    return _wratio_processed(_default_process(s1), _default_process(s2))


def _is_number(value):
    return type(value) in (int, float)


def _is_nan(value):
    return type(value) is float and math.isnan(value)


def _numeric_equal(first, second):
    if not _is_number(first) or not _is_number(second):
        return False
    if _is_nan(first) and _is_nan(second):
        return True
    return first == second


def _type_ok(value, kind):
    if kind in ("str", "str_ng"):
        return type(value) is str
    if kind == "int":
        return type(value) in (int, bool)
    if kind in ("float", "float_ng"):
        return type(value) in (float, int, bool)
    if kind == "opt_float":
        return value is None or type(value) in (float, int, bool)
    if kind == "opt_float_ng":
        return value is None or type(value) in (float, int, bool)
    return False


def _convert_value(value, kind):
    if kind in ("str", "str_ng"):
        return value
    if kind == "int":
        return int(value)
    if kind in ("float", "float_ng"):
        return float(value)
    if kind in ("opt_float", "opt_float_ng"):
        return None if value is None else float(value)
    return value


def _check_range(name, value, minimum, maximum):
    if math.isnan(value):
        return
    if value < minimum:
        raise ToolError("ValueError", f"Parameter '{name}' is smaller than its valid range minimum of {minimum}.")
    if value > maximum:
        raise ToolError("ValueError", f"Parameter '{name}' is larger than its valid range maximum of {maximum}.")


def _has_lone_surrogate(text):
    try:
        text.encode("utf-8")
        return False
    except UnicodeEncodeError:
        return True


class _Expr:
    def __repr__(self):
        return f"<Expr at 0x{id(self):x}>"


class Env:
    def __init__(self):
        self._loaded = False
        self._task_id = None
        self._rows = []
        self._columns = []
        self._top_keys = []
        self._data = {}
        self._initial_anomalies = []
        self._id_counter = 0

    def _pre_state_path(self, task_id):
        pre_dir = os.path.normpath(os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES))
        parent_dir = os.path.dirname(pre_dir)
        index_candidates = [
            os.path.join(parent_dir, "pre_state_index.json"),
            os.path.join(pre_dir, "pre_state_index.json"),
        ]
        index_data = None
        for index_path in index_candidates:
            if os.path.isfile(index_path):
                try:
                    with open(index_path, "r", encoding="utf-8") as handle:
                        loaded = json.load(handle)
                    if isinstance(loaded, dict):
                        index_data = loaded
                        break
                except Exception:
                    index_data = None
        entry = None
        if index_data is not None and task_id in index_data:
            entry = index_data[task_id]
        elif task_id in TASK_FILE_MAP:
            entry = TASK_FILE_MAP[task_id]
        elif index_data is not None:
            raise ValueError(f"Unknown task_id: {task_id}")
        else:
            entry = os.path.join("pre_states", "state_000.json")

        candidates = []
        if isinstance(entry, str):
            if os.path.isabs(entry):
                candidates.append(entry)
            else:
                candidates.append(os.path.join(parent_dir, entry))
                candidates.append(os.path.join(pre_dir, entry))
                candidates.append(os.path.join(pre_dir, os.path.basename(entry)))
        direct = os.path.join(pre_dir, f"{task_id}.json")
        candidates.append(direct)
        candidates.append(os.path.join(pre_dir, "state_000.json"))
        for candidate in candidates:
            if os.path.isfile(candidate):
                return candidate
        raise FileNotFoundError(f"No pre-state found for task {task_id}")

    def reset(self, task_id):
        path = self._pre_state_path(task_id)
        with open(path, "r", encoding="utf-8") as handle:
            pre_state = json.load(handle)
        self._task_id = task_id
        self._id_counter = 0
        reminder = pre_state.get("REMINDER", {})
        self._columns = list(reminder.get("columns") or [
            "reminder_id",
            "content",
            "creation_timestamp",
            "reminder_timestamp",
            "latitude",
            "longitude",
        ])
        self._top_keys = list(pre_state.keys())
        self._data = {
            key: copy.deepcopy(value)
            for key, value in pre_state.items()
            if key != "REMINDER"
        }
        self._initial_anomalies = copy.deepcopy(reminder.get("id_anomalies") or [])
        self._rows = []
        for seed_id, record in (reminder.get("seed") or {}).items():
            row = {
                "_reminder_id": seed_id,
                "_source": "seed",
                "_seed_key": seed_id,
            }
            for column in self._columns:
                if column != "reminder_id":
                    row[column] = copy.deepcopy(record.get(column))
            self._rows.append(row)
        for record in reminder.get("new") or []:
            row = {
                "_reminder_id": self._new_reminder_id(),
                "_source": "new",
                "_seed_key": None,
            }
            for column in self._columns:
                if column != "reminder_id":
                    row[column] = copy.deepcopy(record.get(column))
            self._rows.append(row)
        self._loaded = True

    def _new_reminder_id(self):
        existing = {row["_reminder_id"] for row in getattr(self, "_rows", [])}
        while True:
            self._id_counter += 1
            material = f"{self._task_id}|{self._id_counter}|{NOW}".encode("utf-8")
            digest = hashlib.sha256(material).digest()
            candidate = str(uuid.UUID(bytes=digest[:16], version=4))
            if candidate not in existing:
                return candidate

    def _state_record(self, row):
        return {
            column: copy.deepcopy(row.get(column))
            for column in self._columns
            if column != "reminder_id"
        }

    def _search_record(self, row):
        record = {}
        for column in self._columns:
            if column == "reminder_id":
                record[column] = row["_reminder_id"]
            else:
                record[column] = copy.deepcopy(row.get(column))
        return record

    def state(self):
        if not self._loaded:
            return {}
        counts = Counter(row["_reminder_id"] for row in self._rows)
        anomalies = copy.deepcopy(self._initial_anomalies)
        for reminder_id in sorted(counts):
            if counts[reminder_id] > 1 and reminder_id not in anomalies:
                anomalies.append(reminder_id)
        seed = {}
        new = []
        for row in self._rows:
            record = self._state_record(row)
            if row["_source"] == "seed":
                seed[row["_seed_key"]] = record
            else:
                new.append(record)
        reminder_state = {
            "columns": list(self._columns),
            "id_anomalies": anomalies,
            "new": new,
            "seed": seed,
        }
        result = {}
        for key in self._top_keys:
            if key == "REMINDER":
                result[key] = reminder_state
            else:
                result[key] = copy.deepcopy(self._data[key])
        if "REMINDER" not in result:
            result["REMINDER"] = reminder_state
        return result

    def _validate_call_args(self, tool, args):
        specs = TOOL_SPECS[tool]
        allowed = {name for name, _, _, _ in specs}
        for name in args:
            if name not in allowed:
                raise ToolError("TypeError", f"got an unexpected keyword argument '{name}'")
        for name, kind, required, annotation in specs:
            if required and name not in args:
                raise ToolError("TypeError", f"missing a required argument: '{name}'")
        converted = {}
        for name, kind, required, annotation in specs:
            if name not in args:
                continue
            value = args[name]
            if not _type_ok(value, kind):
                raise ToolError(
                    "TypeError",
                    f"Parameter '{name}' is of type '{type(value)}', but expected '{annotation}'.",
                )
            converted[name] = _convert_value(value, kind)
        return converted

    def call(self, tool, args):
        try:
            echo_args = copy.deepcopy(args)
        except Exception:
            echo_args = args
        response = {
            "tool": tool,
            "args": echo_args,
            "ok": False,
            "result": None,
            "error": None,
        }
        if not self._loaded:
            response["error"] = "RuntimeError: environment has not been reset"
            return response
        if not isinstance(tool, str) or tool not in TOOL_NAMES:
            response["error"] = f"Unknown tool '{tool}': not part of this unit's surface"
            return response
        if tool == "get_current_location":
            converted = {}
            raw_args = args if isinstance(args, dict) else {}
        else:
            if args is None:
                call_args = {}
            elif isinstance(args, dict):
                call_args = args
            else:
                response["error"] = "TypeError: call arguments must be a dict"
                return response
            try:
                converted = self._validate_call_args(tool, call_args)
            except ToolError as exc:
                response["error"] = f"{exc.kind}: {exc.message}"
                return response
            except Exception as exc:
                response["error"] = f"{type(exc).__name__}: {exc}"
                return response
            raw_args = call_args
        try:
            result = self._dispatch(tool, converted, raw_args)
            response["ok"] = True
            response["result"] = result
            response["error"] = None
        except ToolError as exc:
            response["ok"] = False
            response["result"] = None
            response["error"] = f"{exc.kind}: {exc.message}"
        except Exception as exc:
            response["ok"] = False
            response["result"] = None
            response["error"] = f"{type(exc).__name__}: {exc}"
        return response

    def _dispatch(self, tool, args, raw_args):
        if tool == "get_current_timestamp":
            return NOW
        if tool == "get_current_location":
            settings = self._data.get("SETTING") or []
            setting = settings[0] if settings else {}
            if not setting.get("location_service"):
                raise ToolError("PermissionError", "Location service is not enabled.")
            return {
                "latitude": copy.deepcopy(setting.get("latitude")),
                "longitude": copy.deepcopy(setting.get("longitude")),
            }
        if tool == "add_reminder":
            return self._add_reminder(args)
        if tool == "modify_reminder":
            return self._modify_reminder(args)
        if tool == "search_reminder":
            return self._search_reminder(args, raw_args)
        if tool == "remove_reminder":
            return self._remove_reminder(args)
        if tool == "timestamp_to_datetime_info":
            return self._timestamp_to_datetime_info(args)
        if tool == "datetime_info_to_timestamp":
            return self._datetime_info_to_timestamp(args)
        if tool == "shift_timestamp":
            return self._shift_timestamp(args)
        raise ToolError("Unknown tool", f"Unknown tool '{tool}'")

    def _add_reminder(self, args):
        timestamp = args["reminder_timestamp"]
        latitude = args.get("latitude")
        longitude = args.get("longitude")
        _check_range("reminder_timestamp", timestamp, TS_MIN, TS_MAX)
        if latitude is not None:
            _check_range("latitude", latitude, LAT_MIN, LAT_MAX)
        if longitude is not None:
            _check_range("longitude", longitude, LON_MIN, LON_MAX)
        content = args["content"]
        if _has_lone_surrogate(content):
            raise ToolError("PanicException", "called Result::unwrap() on an Err value: surrogates not allowed")
        reminder_id = self._new_reminder_id()
        row = {
            "_reminder_id": reminder_id,
            "_source": "new",
            "_seed_key": None,
        }
        for column in self._columns:
            if column == "reminder_id":
                continue
            if column == "content":
                row[column] = content
            elif column == "creation_timestamp":
                row[column] = NOW
            elif column == "reminder_timestamp":
                row[column] = timestamp
            elif column == "latitude":
                row[column] = latitude
            elif column == "longitude":
                row[column] = longitude
        self._rows.append(row)
        return reminder_id

    def _modify_reminder(self, args):
        reminder_id = args["reminder_id"]
        if "reminder_timestamp" in args:
            _check_range("reminder_timestamp", args["reminder_timestamp"], TS_MIN, TS_MAX)
        if "latitude" in args and args["latitude"] is not None:
            _check_range("latitude", args["latitude"], LAT_MIN, LAT_MAX)
        if "longitude" in args and args["longitude"] is not None:
            _check_range("longitude", args["longitude"], LON_MIN, LON_MAX)
        update_fields = ("content", "reminder_timestamp", "latitude", "longitude")
        if not any(field in args for field in update_fields):
            raise ToolError("ValueError", "No update information given.")
        indices = [index for index, row in enumerate(self._rows) if row["_reminder_id"] == reminder_id]
        if not indices:
            raise ToolError("NoDataError", f"No db entry matching reminder_id='{reminder_id}' found")
        if len(indices) > 1:
            raise ToolError("DuplicateError", f"Multiple entries with reminder_id='{reminder_id}' found")
        index = indices[0]
        if "content" in args and _has_lone_surrogate(args["content"]):
            self._rows.pop(index)
            raise ToolError("PanicException", "called Result::unwrap() on an Err value: surrogates not allowed")
        row = self._rows.pop(index)
        updated = dict(row)
        if "content" in args:
            updated["content"] = args["content"]
        if "reminder_timestamp" in args:
            updated["reminder_timestamp"] = args["reminder_timestamp"]
        if "latitude" in args:
            updated["latitude"] = args["latitude"]
        if "longitude" in args:
            updated["longitude"] = args["longitude"]
        updated["creation_timestamp"] = NOW
        self._rows.append(updated)
        return None

    def _remove_reminder(self, args):
        reminder_id = args["reminder_id"]
        matches = [row for row in self._rows if row["_reminder_id"] == reminder_id]
        if not matches:
            raise ToolError("NoDataError", f"No db entry matching predicate={_Expr()!r} found")
        self._rows = [row for row in self._rows if row["_reminder_id"] != reminder_id]
        return reminder_id

    def _search_reminder(self, args, raw_args):
        timestamp_bounds = (
            "creation_timestamp_lowerbound",
            "creation_timestamp_upperbound",
            "reminder_timestamp_lowerbound",
            "reminder_timestamp_upperbound",
        )
        for name in timestamp_bounds:
            if name in args:
                _check_range(name, args[name], TS_MIN, TS_MAX)
        if "latitude" in args:
            _check_range("latitude", args["latitude"], LAT_MIN, LAT_MAX)
        if "longitude" in args:
            _check_range("longitude", args["longitude"], LON_MIN, LON_MAX)
        if not args:
            raise ToolError("ValueError", "No search criteria are given.")

        if "content" in args:
            query = _default_process(args["content"])
            scored = []
            if query:
                for index, row in enumerate(self._rows):
                    content = row.get("content")
                    if not isinstance(content, str):
                        continue
                    processed = _default_process(content)
                    if not processed:
                        continue
                    score = _wratio_processed(query, processed)
                    if score >= 50.0:
                        scored.append((score, index, row))
            scored.sort(key=lambda entry: entry[0], reverse=True)
            items = [row for _, _, row in scored]
        else:
            items = list(self._rows)

        if "reminder_id" in args:
            reminder_id = args["reminder_id"]
            items = [row for row in items if row["_reminder_id"] == reminder_id]
        for name, key in (
            ("creation_timestamp_lowerbound", ("creation_timestamp", ">=")),
            ("creation_timestamp_upperbound", ("creation_timestamp", "<=")),
            ("reminder_timestamp_lowerbound", ("reminder_timestamp", ">=")),
            ("reminder_timestamp_upperbound", ("reminder_timestamp", "<=")),
        ):
            if name not in args:
                continue
            field, operator = key
            bound = args[name]
            if operator == ">=":
                items = [row for row in items if row.get(field) >= bound]
            else:
                items = [row for row in items if row.get(field) <= bound]
        if "latitude" in args:
            bound = args["latitude"]
            items = [row for row in items if row.get("latitude") is not None and row.get("latitude") == bound]
        if "longitude" in args:
            bound = args["longitude"]
            items = [row for row in items if row.get("longitude") is not None and row.get("longitude") == bound]
        return [self._search_record(row) for row in items]

    def _timestamp_to_datetime_info(self, args):
        timestamp = args["timestamp"]
        _check_range("timestamp", timestamp, TS_MIN, TS_MAX)
        try:
            local_dt = datetime.fromtimestamp(timestamp, tz=TZ)
        except Exception as exc:
            raise ToolError(type(exc).__name__, str(exc))
        return {
            "year": local_dt.year,
            "month": local_dt.month,
            "day": local_dt.day,
            "hour": local_dt.hour,
            "minute": local_dt.minute,
            "second": local_dt.second,
            "isoweekday": local_dt.isoweekday(),
        }

    def _datetime_info_to_timestamp(self, args):
        try:
            local_dt = datetime(
                args["year"],
                args["month"],
                args["day"],
                args["hour"],
                args["minute"],
                args["second"],
                tzinfo=TZ,
            )
            return float(local_dt.timestamp())
        except Exception as exc:
            raise ToolError(type(exc).__name__, str(exc))

    def _shift_timestamp(self, args):
        timestamp = args["timestamp"]
        _check_range("timestamp", timestamp, TS_MIN, TS_MAX)
        try:
            local_dt = datetime.fromtimestamp(timestamp, tz=TZ)
            shifted = local_dt + timedelta(
                weeks=args.get("weeks", 0),
                days=args.get("days", 0),
                hours=args.get("hours", 0),
                minutes=args.get("minutes", 0),
                seconds=args.get("seconds", 0),
            )
            return float(shifted.timestamp())
        except OverflowError:
            raise ToolError("OverflowError", "date value out of range")
        except Exception as exc:
            raise ToolError(type(exc).__name__, str(exc))
