from __future__ import annotations

import copy
import hashlib
import json
import math
import os
import re
from datetime import datetime, timedelta, timezone

try:
    from zoneinfo import ZoneInfo
    try:
        _LOCAL_TZ = ZoneInfo("America/Los_Angeles")
    except Exception:
        _LOCAL_TZ = timezone(timedelta(hours=-7))
except Exception:
    _LOCAL_TZ = timezone(timedelta(hours=-7))

NOW = 1778862600.0
MIN_TIMESTAMP = 315529200.0
MAX_TIMESTAMP = 2524604400.0
MIN_LATITUDE = -90.0
MAX_LATITUDE = 90.0
MIN_LONGITUDE = -180.0
MAX_LONGITUDE = 180.0

DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)

TASK_FILE_MAP = {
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

_FIELD_ORDER_NEW = [
    "content",
    "creation_timestamp",
    "reminder_timestamp",
    "latitude",
    "longitude",
]


class ToolError(Exception):
    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


def _validate_and_bind(tool: str, args: dict, schema: list) -> dict:
    if args is None:
        args = {}
    if not isinstance(args, dict):
        raise ToolError("TypeError: arguments must be a JSON object")
    allowed = {p[0] for p in schema}
    for key in args:
        if key not in allowed:
            raise ToolError(
                f"TypeError: got an unexpected keyword argument '{key}'"
            )
    bound = {}
    for name, kind, annotation, required in schema:
        if name not in args:
            if required:
                raise ToolError(
                    f"TypeError: missing a required argument: '{name}'"
                )
            continue
        value = args[name]
        bound[name] = _coerce_value(name, value, kind, annotation)
    return bound


def _type_error(name: str, value, annotation: str):
    raise ToolError(
        f"TypeError: Parameter '{name}' is of type '{type(value)}', "
        f"but expected '{annotation}'."
    )


def _coerce_value(name: str, value, kind: str, annotation: str):
    if kind == "str":
        if isinstance(value, bool) or not isinstance(value, str):
            _type_error(name, value, annotation)
        return value
    if kind == "float":
        if isinstance(value, bool):
            return float(value)
        if isinstance(value, (int, float)):
            return float(value)
        _type_error(name, value, annotation)
    if kind == "int":
        if isinstance(value, bool):
            return int(value)
        if isinstance(value, int):
            return int(value)
        _type_error(name, value, annotation)
    if kind == "opt_float":
        if value is None:
            return None
        if isinstance(value, bool):
            return float(value)
        if isinstance(value, (int, float)):
            return float(value)
        _type_error(name, value, annotation)
    _type_error(name, value, annotation)


def _check_range(name: str, value: float, low: float, high: float) -> None:
    if value is None:
        return
    if isinstance(value, float) and math.isnan(value):
        return
    if value < low:
        raise ToolError(
            f"ValueError: Parameter '{name}' is smaller than its valid range "
            f"minimum of {low}."
        )
    if value > high:
        raise ToolError(
            f"ValueError: Parameter '{name}' is larger than its valid range "
            f"maximum of {high}."
        )


def _check_timestamp_range(name: str, value: float) -> None:
    _check_range(name, value, MIN_TIMESTAMP, MAX_TIMESTAMP)


def _check_latitude_range(name: str, value) -> None:
    if value is not None:
        _check_range(name, value, MIN_LATITUDE, MAX_LATITUDE)


def _check_longitude_range(name: str, value) -> None:
    if value is not None:
        _check_range(name, value, MIN_LONGITUDE, MAX_LONGITUDE)


def _has_lone_surrogate(text: str) -> bool:
    return any(0xD800 <= ord(ch) <= 0xDFFF for ch in text)


# ---------------------------------------------------------------------------
# Fuzzy matching (standard-library approximation of rapidfuzz fuzz.WRatio)
# ---------------------------------------------------------------------------

_ALNUM_RE = re.compile(r"(?ui)\W")


def _default_process(text: str) -> str:
    return _ALNUM_RE.sub(" ", text).lower().strip()


def _lcs_length(a: str, b: str) -> int:
    if not a or not b:
        return 0
    if len(a) < len(b):
        a, b = b, a
    prev = [0] * (len(b) + 1)
    for ca in a:
        cur = [0] * (len(b) + 1)
        for j, cb in enumerate(b, 1):
            if ca == cb:
                cur[j] = prev[j - 1] + 1
            else:
                left = cur[j - 1]
                up = prev[j]
                cur[j] = left if left >= up else up
        prev = cur
    return prev[-1]


def _lcs_ratio(a: str, b: str) -> float:
    if not a or not b:
        return 0.0
    lcs = _lcs_length(a, b)
    return 200.0 * lcs / (len(a) + len(b))


def _partial_ratio(a: str, b: str) -> float:
    if not a or not b:
        return 0.0
    if len(a) > len(b):
        a, b = b, a
    m = len(a)
    best = 0.0
    for i in range(len(b) - m + 1):
        score = _lcs_ratio(a, b[i : i + m])
        if score > best:
            best = score
    return best


def _sort_tokens(text: str) -> str:
    return " ".join(sorted(text.split()))


def _token_sort_ratio(a: str, b: str) -> float:
    return _lcs_ratio(_sort_tokens(a), _sort_tokens(b))


def _token_set_parts(a: str, b: str):
    ta = set(a.split())
    tb = set(b.split())
    inter = ta & tb
    diff_a = ta - tb
    diff_b = tb - ta
    section = " ".join(sorted(inter))
    combined_1 = " ".join(sorted(inter | diff_a))
    combined_2 = " ".join(sorted(inter | diff_b))
    return ta, tb, section, combined_1, combined_2


def _token_set_ratio(a: str, b: str) -> float:
    ta, tb, sect, c1, c2 = _token_set_parts(a, b)
    if ta == tb:
        return 100.0
    return max(_lcs_ratio(sect, c1), _lcs_ratio(sect, c2), _lcs_ratio(c1, c2))


def _partial_token_sort_ratio(a: str, b: str) -> float:
    return _partial_ratio(_sort_tokens(a), _sort_tokens(b))


def _partial_token_set_ratio(a: str, b: str) -> float:
    ta, tb, sect, c1, c2 = _token_set_parts(a, b)
    if ta == tb:
        return 100.0
    return max(
        _partial_ratio(sect, c1),
        _partial_ratio(sect, c2),
        _partial_ratio(c1, c2),
    )


def _wratio(s1: str, s2: str) -> float:
    a = _default_process(s1)
    b = _default_process(s2)
    if not a or not b:
        return 0.0
    if len(a) > len(b):
        a, b = b, a
    base = _lcs_ratio(a, b)
    if not a or len(b) < 3:
        return base
    partial = _partial_ratio(a, b)
    token_sort = _token_sort_ratio(a, b)
    token_set = _token_set_ratio(a, b)
    partial_token_sort = _partial_token_sort_ratio(a, b)
    partial_token_set = _partial_token_set_ratio(a, b)
    partial_scale = 1.0 if len(b) <= 5 * len(a) else 0.9
    return max(
        base,
        partial * partial_scale,
        token_sort * 0.95,
        token_set * 0.95,
        partial_token_sort * 0.855,
        partial_token_set * 0.855,
    )


# ---------------------------------------------------------------------------
# Tool schemas
# ---------------------------------------------------------------------------

_TOOL_SCHEMAS = {
    "add_reminder": [
        ("content", "str", "<class 'str'>", True),
        ("reminder_timestamp", "float", "<class 'float'>", True),
        ("latitude", "opt_float", "typing.Optional[float]", False),
        ("longitude", "opt_float", "typing.Optional[float]", False),
    ],
    "modify_reminder": [
        ("reminder_id", "str", "<class 'str'>", True),
        (
            "content",
            "str",
            "typing.Union[str, tool_sandbox.common.utils.NotGiven]",
            False,
        ),
        (
            "reminder_timestamp",
            "float",
            "typing.Union[float, tool_sandbox.common.utils.NotGiven]",
            False,
        ),
        (
            "latitude",
            "opt_float",
            "typing.Union[float, NoneType, tool_sandbox.common.utils.NotGiven]",
            False,
        ),
        (
            "longitude",
            "opt_float",
            "typing.Union[float, NoneType, tool_sandbox.common.utils.NotGiven]",
            False,
        ),
    ],
    "search_reminder": [
        (
            "reminder_id",
            "str",
            "typing.Union[str, tool_sandbox.common.utils.NotGiven]",
            False,
        ),
        (
            "content",
            "str",
            "typing.Union[str, tool_sandbox.common.utils.NotGiven]",
            False,
        ),
        (
            "creation_timestamp_lowerbound",
            "float",
            "typing.Union[float, tool_sandbox.common.utils.NotGiven]",
            False,
        ),
        (
            "creation_timestamp_upperbound",
            "float",
            "typing.Union[float, tool_sandbox.common.utils.NotGiven]",
            False,
        ),
        (
            "reminder_timestamp_lowerbound",
            "float",
            "typing.Union[float, tool_sandbox.common.utils.NotGiven]",
            False,
        ),
        (
            "reminder_timestamp_upperbound",
            "float",
            "typing.Union[float, tool_sandbox.common.utils.NotGiven]",
            False,
        ),
        (
            "latitude",
            "float",
            "typing.Union[float, tool_sandbox.common.utils.NotGiven]",
            False,
        ),
        (
            "longitude",
            "float",
            "typing.Union[float, tool_sandbox.common.utils.NotGiven]",
            False,
        ),
    ],
    "remove_reminder": [
        ("reminder_id", "str", "<class 'str'>", True),
    ],
    "get_current_timestamp": [],
    "timestamp_to_datetime_info": [
        ("timestamp", "float", "<class 'float'>", True),
    ],
    "datetime_info_to_timestamp": [
        ("year", "int", "<class 'int'>", True),
        ("month", "int", "<class 'int'>", True),
        ("day", "int", "<class 'int'>", True),
        ("hour", "int", "<class 'int'>", True),
        ("minute", "int", "<class 'int'>", True),
        ("second", "int", "<class 'int'>", True),
    ],
    "shift_timestamp": [
        ("timestamp", "float", "<class 'float'>", True),
        ("weeks", "int", "<class 'int'>", False),
        ("days", "int", "<class 'int'>", False),
        ("hours", "int", "<class 'int'>", False),
        ("minutes", "int", "<class 'int'>", False),
        ("seconds", "int", "<class 'int'>", False),
    ],
    "get_current_location": [],
}


class Env:
    def __init__(self):
        self._pre_states_dir = os.environ.get(
            "EDRIFT_PRE_STATES", DEFAULT_PRE_STATES
        )
        self._raw_cache = {}
        self._loaded = False
        self._task_id = None
        self._fixed = {}
        self._columns = []
        self._rows = []
        self._seed_order = []
        self._next_counter = 0

    # -- loading -----------------------------------------------------------
    def _index_candidates(self):
        base = os.path.normpath(self._pre_states_dir)
        return [
            os.path.join(base, "pre_state_index.json"),
            os.path.join(os.path.dirname(base), "pre_state_index.json"),
        ]

    def _task_index(self):
        for path in self._index_candidates():
            try:
                if os.path.isfile(path):
                    with open(path, "r", encoding="utf-8") as fh:
                        data = json.load(fh)
                    if isinstance(data, dict):
                        return data
            except Exception:
                continue
        return {}

    def _resolve_state_path(self, task_id: str) -> str:
        idx = self._task_index()
        ref = idx.get(task_id) if isinstance(idx.get(task_id), str) else None
        if ref is None:
            ref = TASK_FILE_MAP.get(task_id)
        if ref is None:
            raise ValueError(f"Unknown task_id: {task_id}")
        base = os.path.normpath(self._pre_states_dir)
        candidates = []
        if os.path.isabs(ref):
            candidates.append(ref)
        else:
            # The documented index stores paths relative to the spec dir.
            candidates.append(os.path.join(base, ref))
            # Also accept an index that names files inside the pre-states dir.
            candidates.append(os.path.join(base, os.path.basename(ref)))
            candidates.append(os.path.join(os.path.dirname(base), ref))
        for cand in candidates:
            if os.path.isfile(cand):
                return cand
        raise FileNotFoundError(f"Pre-state file not found for task {task_id}")

    def _load_raw_state(self, task_id: str) -> dict:
        path = self._resolve_state_path(task_id)
        cached = self._raw_cache.get(path)
        if cached is None:
            with open(path, "r", encoding="utf-8") as fh:
                cached = json.load(fh)
            self._raw_cache[path] = cached
        return copy.deepcopy(cached)

    def reset(self, task_id: str) -> None:
        raw = self._load_raw_state(task_id)
        self._task_id = task_id
        self._fixed = {
            key: copy.deepcopy(raw[key])
            for key in ("CONTACT", "MESSAGING", "SANDBOX", "SETTING")
            if key in raw
        }
        rem = raw.get("REMINDER", {})
        self._columns = copy.deepcopy(rem.get("columns", []))
        self._seed_order = list(rem.get("seed", {}).keys())
        self._rows = []
        for rid, record in rem.get("seed", {}).items():
            self._rows.append(
                {
                    "reminder_id": rid,
                    "_seed": True,
                    "fields": copy.deepcopy(record),
                }
            )
        # Pre-states contain no episode-created rows; if one ever did, preserve
        # it with a synthetic internal id while keeping it in the "new" table.
        for idx, record in enumerate(rem.get("new", []) or []):
            self._rows.append(
                {
                    "reminder_id": f"__pre_new_{idx}",
                    "_seed": False,
                    "fields": copy.deepcopy(record),
                }
            )
        self._next_counter = 0
        self._loaded = True

    # -- internal row helpers ---------------------------------------------
    def _find_rows(self, reminder_id: str):
        return [r for r in self._rows if r["reminder_id"] == reminder_id]

    def _new_reminder_id(self) -> str:
        existing = {r["reminder_id"] for r in self._rows} | set(self._seed_order)
        while True:
            digest = hashlib.sha256(
                f"reminder-{self._next_counter}".encode("ascii")
            ).hexdigest()
            self._next_counter += 1
            rid = (
                f"{digest[0:8]}-{digest[8:12]}-4{digest[13:16]}-"
                f"8{digest[17:20]}-{digest[20:32]}"
            )
            if rid not in existing:
                return rid

    def _new_record(self, content, reminder_timestamp, latitude, longitude):
        return {
            "content": content,
            "creation_timestamp": NOW,
            "reminder_timestamp": reminder_timestamp,
            "latitude": latitude,
            "longitude": longitude,
        }

    def state(self) -> dict:
        if not self._loaded:
            return {}
        seed = {}
        for rid in self._seed_order:
            rows = self._find_rows(rid)
            for row in rows:
                if row["_seed"]:
                    seed[rid] = copy.deepcopy(row["fields"])
                    break
        # Any unexpected seed rows not in the original ordering.
        for row in self._rows:
            if row["_seed"] and row["reminder_id"] not in seed:
                seed[row["reminder_id"]] = copy.deepcopy(row["fields"])
        new = []
        for row in self._rows:
            if not row["_seed"]:
                new.append(copy.deepcopy(row["fields"]))
        id_counts = {}
        for row in self._rows:
            rid = row["reminder_id"]
            id_counts[rid] = id_counts.get(rid, 0) + 1
        id_anomalies = sorted(rid for rid, cnt in id_counts.items() if cnt > 1)
        reminder = {
            "columns": copy.deepcopy(self._columns),
            "id_anomalies": id_anomalies,
            "new": new,
            "seed": seed,
        }
        return {
            "CONTACT": copy.deepcopy(self._fixed.get("CONTACT")),
            "MESSAGING": copy.deepcopy(self._fixed.get("MESSAGING")),
            "REMINDER": reminder,
            "SANDBOX": copy.deepcopy(self._fixed.get("SANDBOX")),
            "SETTING": copy.deepcopy(self._fixed.get("SETTING")),
        }

    # -- public call -------------------------------------------------------
    def call(self, tool: str, args: dict) -> dict:
        response = {
            "tool": tool,
            "args": self._copy_args(args),
            "ok": False,
            "result": None,
            "error": None,
        }
        try:
            if not isinstance(tool, str) or tool not in _TOOL_SCHEMAS:
                raise ToolError(
                    f"Unknown tool '{tool}': not part of this unit's surface"
                )
            if not self._loaded:
                raise ToolError(
                    "RuntimeError: no state loaded; call reset(task_id) first"
                )
            bound = _validate_and_bind(
                tool, args, _TOOL_SCHEMAS[tool]
            )
            result = self._dispatch(tool, bound)
            response["ok"] = True
            response["result"] = result
            response["error"] = None
        except ToolError as exc:
            response["ok"] = False
            response["result"] = None
            response["error"] = exc.message
        except Exception as exc:  # never crash
            response["ok"] = False
            response["result"] = None
            response["error"] = f"{type(exc).__name__}: {exc}"
        return response

    @staticmethod
    def _copy_args(args):
        try:
            return copy.deepcopy(args)
        except Exception:
            return args

    def _dispatch(self, tool: str, bound: dict):
        if tool == "get_current_timestamp":
            return NOW

        if tool == "get_current_location":
            return self._tool_get_current_location()

        if tool == "add_reminder":
            return self._tool_add_reminder(bound)

        if tool == "modify_reminder":
            return self._tool_modify_reminder(bound)

        if tool == "search_reminder":
            return self._tool_search_reminder(bound)

        if tool == "remove_reminder":
            return self._tool_remove_reminder(bound)

        if tool == "timestamp_to_datetime_info":
            return self._tool_timestamp_to_datetime_info(bound)

        if tool == "datetime_info_to_timestamp":
            return self._tool_datetime_info_to_timestamp(bound)

        if tool == "shift_timestamp":
            return self._tool_shift_timestamp(bound)

        raise ToolError(
            f"Unknown tool '{tool}': not part of this unit's surface"
        )

    def _tool_get_current_location(self):
        settings = self._fixed.get("SETTING")
        if not isinstance(settings, list) or not settings:
            raise ToolError("NoDataError: No db entry matching setting found")
        row = settings[0]
        if not isinstance(row, dict) or not row.get("location_service", False):
            raise ToolError("PermissionError: Location service is not enabled.")
        return {
            "latitude": row.get("latitude"),
            "longitude": row.get("longitude"),
        }

    def _tool_add_reminder(self, bound: dict):
        content = bound["content"]
        reminder_timestamp = bound["reminder_timestamp"]
        latitude = bound.get("latitude", None)
        longitude = bound.get("longitude", None)
        _check_timestamp_range("reminder_timestamp", reminder_timestamp)
        _check_latitude_range("latitude", latitude)
        _check_longitude_range("longitude", longitude)
        if _has_lone_surrogate(content):
            raise ToolError(
                "PanicException: called Result::unwrap() on an Err value: "
                "surrogates not allowed"
            )
        rid = self._new_reminder_id()
        record = self._new_record(
            content, reminder_timestamp, latitude, longitude
        )
        self._rows.append(
            {"reminder_id": rid, "_seed": False, "fields": record}
        )
        return rid

    def _tool_modify_reminder(self, bound: dict):
        reminder_id = bound["reminder_id"]
        if "reminder_timestamp" in bound:
            _check_timestamp_range(
                "reminder_timestamp", bound["reminder_timestamp"]
            )
        if "latitude" in bound:
            _check_latitude_range("latitude", bound["latitude"])
        if "longitude" in bound:
            _check_longitude_range("longitude", bound["longitude"])

        given_fields = [
            k
            for k in ("content", "reminder_timestamp", "latitude", "longitude")
            if k in bound
        ]
        if not given_fields:
            raise ToolError("ValueError: No update information given.")

        matches = self._find_rows(reminder_id)
        if not matches:
            raise ToolError(
                "NoDataError: No db entry matching "
                f"reminder_id='{reminder_id}' found"
            )
        if len(matches) > 1:
            raise ToolError(
                "DuplicateError: Multiple entries with "
                f"reminder_id='{reminder_id}' found"
            )
        row = matches[0]

        if "content" in bound and _has_lone_surrogate(bound["content"]):
            # The reference implementation deletes the row and then fails while
            # re-adding it, so the reminder is gone despite the error.
            self._rows.remove(row)
            raise ToolError(
                "PanicException: called Result::unwrap() on an Err value: "
                "surrogates not allowed"
            )

        fields = row["fields"]
        for name in given_fields:
            fields[name] = bound[name]
        fields["creation_timestamp"] = NOW
        # Delete and re-append to the end of the table (order observable via
        # search_reminder when no content criterion is given).
        self._rows.remove(row)
        self._rows.append(row)
        return None

    def _tool_search_reminder(self, bound: dict):
        for name in (
            "creation_timestamp_lowerbound",
            "creation_timestamp_upperbound",
            "reminder_timestamp_lowerbound",
            "reminder_timestamp_upperbound",
        ):
            if name in bound:
                _check_timestamp_range(name, bound[name])
        if "latitude" in bound:
            _check_latitude_range("latitude", bound["latitude"])
        if "longitude" in bound:
            _check_longitude_range("longitude", bound["longitude"])

        if not bound:
            raise ToolError("ValueError: No search criteria are given.")

        indexed_rows = list(enumerate(self._rows))
        if "content" in bound:
            query = bound["content"]
            scored = []
            for idx, row in indexed_rows:
                score = _wratio(query, row["fields"].get("content", ""))
                if score >= 50.0:
                    scored.append((score, idx, row))
            scored.sort(key=lambda item: (-item[0], item[1]))
            candidates = [(idx, row) for _, idx, row in scored]
        else:
            candidates = indexed_rows

        results = []
        for _, row in candidates:
            fields = row["fields"]
            if "reminder_id" in bound and row["reminder_id"] != bound["reminder_id"]:
                continue
            if "creation_timestamp_lowerbound" in bound:
                val = fields.get("creation_timestamp")
                if not _cmp_num(val, bound["creation_timestamp_lowerbound"], ">="):
                    continue
            if "creation_timestamp_upperbound" in bound:
                val = fields.get("creation_timestamp")
                if not _cmp_num(val, bound["creation_timestamp_upperbound"], "<="):
                    continue
            if "reminder_timestamp_lowerbound" in bound:
                val = fields.get("reminder_timestamp")
                if not _cmp_num(val, bound["reminder_timestamp_lowerbound"], ">="):
                    continue
            if "reminder_timestamp_upperbound" in bound:
                val = fields.get("reminder_timestamp")
                if not _cmp_num(val, bound["reminder_timestamp_upperbound"], "<="):
                    continue
            if "latitude" in bound:
                val = fields.get("latitude")
                if val is None or not _exact_num_eq(val, bound["latitude"]):
                    continue
            if "longitude" in bound:
                val = fields.get("longitude")
                if val is None or not _exact_num_eq(val, bound["longitude"]):
                    continue
            results.append(
                {
                    "reminder_id": row["reminder_id"],
                    "content": fields.get("content"),
                    "creation_timestamp": fields.get("creation_timestamp"),
                    "reminder_timestamp": fields.get("reminder_timestamp"),
                    "latitude": fields.get("latitude"),
                    "longitude": fields.get("longitude"),
                }
            )
        return results

    def _tool_remove_reminder(self, bound: dict):
        reminder_id = bound["reminder_id"]
        matches = self._find_rows(reminder_id)
        if not matches:
            raise ToolError(
                "NoDataError: No db entry matching predicate="
                f"<Expr reminder_id == '{reminder_id}'> found"
            )
        for row in matches:
            self._rows.remove(row)
        return reminder_id

    def _tool_timestamp_to_datetime_info(self, bound: dict):
        ts = bound["timestamp"]
        _check_timestamp_range("timestamp", ts)
        dt = datetime.fromtimestamp(ts, tz=_LOCAL_TZ)
        return {
            "year": dt.year,
            "month": dt.month,
            "day": dt.day,
            "hour": dt.hour,
            "minute": dt.minute,
            "second": dt.second,
            "isoweekday": dt.isoweekday(),
        }

    def _tool_datetime_info_to_timestamp(self, bound: dict):
        dt = datetime(
            bound["year"],
            bound["month"],
            bound["day"],
            bound["hour"],
            bound["minute"],
            bound["second"],
            tzinfo=_LOCAL_TZ,
        )
        return float(dt.timestamp())

    def _tool_shift_timestamp(self, bound: dict):
        ts = bound["timestamp"]
        _check_timestamp_range("timestamp", ts)
        dt = datetime.fromtimestamp(ts, tz=_LOCAL_TZ)
        try:
            delta = timedelta(
                weeks=bound.get("weeks", 0),
                days=bound.get("days", 0),
                hours=bound.get("hours", 0),
                minutes=bound.get("minutes", 0),
                seconds=bound.get("seconds", 0),
            )
            shifted = dt + delta
            return float(shifted.timestamp())
        except OverflowError:
            raise ToolError("OverflowError: date value out of range")


def _cmp_num(value, bound, op: str) -> bool:
    if value is None:
        return False
    try:
        fvalue = float(value)
        fbound = float(bound)
    except Exception:
        return False
    if math.isnan(fvalue) or math.isnan(fbound):
        return False
    if op == ">=":
        return fvalue >= fbound
    return fvalue <= fbound


def _exact_num_eq(a, b) -> bool:
    try:
        fa = float(a)
        fb = float(b)
    except Exception:
        return False
    if math.isnan(fa) or math.isnan(fb):
        return False
    return fa == fb
