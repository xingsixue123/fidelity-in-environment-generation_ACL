"""Simulated phone: reminder app + date/time and location utilities.

Usage:
    env = Env()
    env.reset("t01_add_passport_date")
    entry = env.call("get_current_timestamp", {})
    post = env.state()

Python standard library only. Deterministic: the device clock is frozen (see
`derive_now`), new reminder ids are uuid5 values derived from the task id and a
counter, and local time is America/Los_Angeles computed from built-in US DST
rules (no tz database / file access).
"""
from __future__ import annotations

import copy
import json
import math
import os
import re
import uuid
from datetime import datetime, timedelta
from difflib import SequenceMatcher

# --------------------------------------------------------------------------- #
# Configuration
# --------------------------------------------------------------------------- #
DEFAULT_PRE_STATES = (
    "<data>/pre_states"
)

# Device clock when no clock is recorded in the state:
# Fri 2026-05-15 09:30:00 America/Los_Angeles (PDT). The seed data is built
# around this instant ("Merrily" went off 1 minute ago, the bathing-dress
# reminder was created 1 hour ago and is due in 1 hour, ...).
DEFAULT_NOW = 1778862600.0

# Copy of spec/pre_state_index.json (used if the index file cannot be read).
TASK_PRE_STATE = {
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

REMINDER_COLUMNS = [
    "reminder_id",
    "content",
    "creation_timestamp",
    "reminder_timestamp",
    "latitude",
    "longitude",
]

# Supported timestamp range: 1900-01-01 .. 2999-12-31 (UTC).
MIN_TS = -2208988800.0
MAX_TS = 32503593600.0
MIN_YEAR, MAX_YEAR = 1900, 2999

# --------------------------------------------------------------------------- #
# America/Los_Angeles local time without a tz database
# --------------------------------------------------------------------------- #
_EPOCH = datetime(1970, 1, 1)
_PST = -8 * 3600
_PDT = -7 * 3600


def _nth_sunday(year: int, month: int, n: int) -> datetime:
    """n-th Sunday (n >= 1) of a month, or the last Sunday when n == -1."""
    if n > 0:
        first = datetime(year, month, 1)
        return first + timedelta(days=(6 - first.weekday()) % 7 + 7 * (n - 1))
    nxt = datetime(year + 1, 1, 1) if month == 12 else datetime(year, month + 1, 1)
    last = nxt - timedelta(days=1)
    return last - timedelta(days=(last.weekday() - 6) % 7)


def _dst_window_utc(year: int):
    """(start, end) of daylight time in POSIX seconds, or None (no DST)."""
    if year >= 2007:
        start, end = _nth_sunday(year, 3, 2), _nth_sunday(year, 11, 1)
    elif year >= 1987:
        start, end = _nth_sunday(year, 4, 1), _nth_sunday(year, 10, -1)
    elif year >= 1967:
        start, end = _nth_sunday(year, 4, -1), _nth_sunday(year, 10, -1)
    else:
        return None
    # Spring forward at 02:00 standard time, fall back at 02:00 daylight time.
    s = (start - _EPOCH).total_seconds() + 2 * 3600 - _PST
    e = (end - _EPOCH).total_seconds() + 2 * 3600 - _PDT
    return s, e


def utc_offset(ts: float) -> int:
    year = (_EPOCH + timedelta(seconds=ts)).year
    win = _dst_window_utc(year)
    if win and win[0] <= ts < win[1]:
        return _PDT
    return _PST


def ts_to_local(ts: float) -> datetime:
    """POSIX timestamp -> naive local (America/Los_Angeles) datetime."""
    return _EPOCH + timedelta(seconds=ts + utc_offset(ts))


def local_to_ts(local: datetime) -> float:
    """Naive local datetime -> POSIX timestamp (fold=0 semantics:
    ambiguous times take the earlier/daylight offset, non-existent times are
    read with the pre-transition/standard offset)."""
    base = (local - _EPOCH).total_seconds()
    cand_dst = base - _PDT
    if utc_offset(cand_dst) == _PDT:
        return cand_dst
    return base - _PST


def derive_now(state) -> float:
    """Device clock. Uses an explicit clock in the state if one exists,
    otherwise DEFAULT_NOW."""
    keys = ("now", "NOW", "current_timestamp", "CURRENT_TIMESTAMP", "clock", "CLOCK")
    containers = []
    if isinstance(state, dict):
        containers.append(state)
        setting = state.get("SETTING")
        if isinstance(setting, list) and setting and isinstance(setting[0], dict):
            containers.append(setting[0])
        elif isinstance(setting, dict):
            containers.append(setting)
    for c in containers:
        for k in keys:
            v = c.get(k)
            if isinstance(v, dict):
                v = v.get("timestamp", v.get("now"))
            if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v):
                return float(v)
    return DEFAULT_NOW


# --------------------------------------------------------------------------- #
# Fuzzy content matching (search_reminder)
# --------------------------------------------------------------------------- #
_SEARCH_STOPWORDS = {
    "a", "an", "the", "to", "for", "of", "my", "me", "on", "at", "in", "and",
    "about", "with", "reminder", "reminders", "remind", "is", "it", "that",
}
FUZZY_TOKEN_THRESHOLD = 0.8
FUZZY_PARTIAL_THRESHOLD = 0.85


def _norm_text(s: str) -> str:
    s = s.lower().replace("\u2019", "'")
    s = re.sub(r"'s\b", "", s)
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return " ".join(s.split())


def _token_ok(q: str, ctoks) -> bool:
    for c in ctoks:
        if c == q:
            return True
        if len(q) >= 3 and c.startswith(q):
            return True
        if len(c) >= 4 and q.startswith(c):
            return True
        if (len(q) >= 4 and abs(len(q) - len(c)) <= 2
                and SequenceMatcher(None, q, c).ratio() >= FUZZY_TOKEN_THRESHOLD):
            return True
    return False


def fuzzy_match(query: str, content: str) -> bool:
    q = _norm_text(query)
    c = _norm_text(content)
    if not q:
        return True  # empty query matches everything
    if q in c or q.replace(" ", "") in c.replace(" ", ""):
        return True
    ctoks = c.split()
    qtoks = [t for t in q.split() if t not in _SEARCH_STOPWORDS and len(t) > 1]
    if qtoks and all(_token_ok(t, ctoks) for t in qtoks):
        return True
    # Best-window partial ratio for typos inside a phrase.
    n = len(q)
    if 4 <= n and len(c) >= n and len(c) <= 1000:
        best = 0.0
        for i in range(0, len(c) - n + 1):
            r = SequenceMatcher(None, q, c[i:i + n]).ratio()
            if r > best:
                best = r
        if best >= FUZZY_PARTIAL_THRESHOLD:
            return True
    return False


# --------------------------------------------------------------------------- #
# Argument validation
# --------------------------------------------------------------------------- #
class ToolError(Exception):
    pass


_NG = object()  # NOT_GIVEN sentinel
_REQ = object()  # marks required parameters

# kind: "str", "float", "int", "float?" (float or null),
# suffix "|NG": parameter may be NOT_GIVEN (null / "NOT_GIVEN" -> not given;
# for "float?|NG" null is a real value meaning "no location").
TOOL_PARAMS = {
    "add_reminder": [
        ("content", "str", _REQ),
        ("reminder_timestamp", "float", _REQ),
        ("latitude", "float?", None),
        ("longitude", "float?", None),
    ],
    "modify_reminder": [
        ("reminder_id", "str", _REQ),
        ("content", "str|NG", _NG),
        ("reminder_timestamp", "float|NG", _NG),
        ("latitude", "float?|NG", _NG),
        ("longitude", "float?|NG", _NG),
    ],
    "search_reminder": [
        ("reminder_id", "str|NG", _NG),
        ("content", "str|NG", _NG),
        ("creation_timestamp_lowerbound", "float|NG", _NG),
        ("creation_timestamp_upperbound", "float|NG", _NG),
        ("reminder_timestamp_lowerbound", "float|NG", _NG),
        ("reminder_timestamp_upperbound", "float|NG", _NG),
        ("latitude", "float|NG", _NG),
        ("longitude", "float|NG", _NG),
    ],
    "remove_reminder": [("reminder_id", "str", _REQ)],
    "get_current_timestamp": [],
    "timestamp_to_datetime_info": [("timestamp", "float", _REQ)],
    "datetime_info_to_timestamp": [
        ("year", "int", _REQ),
        ("month", "int", _REQ),
        ("day", "int", _REQ),
        ("hour", "int", _REQ),
        ("minute", "int", _REQ),
        ("second", "int", _REQ),
    ],
    "shift_timestamp": [
        ("timestamp", "float", _REQ),
        ("weeks", "int", 0),
        ("days", "int", 0),
        ("hours", "int", 0),
        ("minutes", "int", 0),
        ("seconds", "int", 0),
    ],
    "get_current_location": [],
}

_TYPE_NAMES = {"str": "string", "float": "number", "int": "integer", "float?": "number or null"}


def _short(v) -> str:
    r = repr(v)
    return r if len(r) <= 60 else r[:57] + "..."


def _is_number(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _coerce(name: str, kind: str, value):
    ng = kind.endswith("|NG")
    base = kind[:-3] if ng else kind
    if ng and isinstance(value, str) and value == "NOT_GIVEN":
        return _NG
    if value is None:
        if base == "float?":
            return None
        if ng:
            return _NG
        raise ToolError(f"Invalid argument '{name}': expected {_TYPE_NAMES[base]}, got null")
    if base == "str":
        if isinstance(value, str):
            return value
    elif base in ("float", "float?"):
        if _is_number(value):
            if not math.isfinite(value):
                raise ToolError(f"Invalid argument '{name}': must be a finite number, got {_short(value)}")
            return float(value)
    elif base == "int":
        if isinstance(value, int) and not isinstance(value, bool):
            return value
        if isinstance(value, float) and math.isfinite(value) and value == int(value):
            return int(value)
    raise ToolError(
        f"Invalid argument '{name}': expected {_TYPE_NAMES[base]}, "
        f"got {type(value).__name__} {_short(value)}"
    )


def _bind(tool: str, args: dict) -> dict:
    spec = TOOL_PARAMS[tool]
    known = {p[0] for p in spec}
    unexpected = sorted(str(k) for k in args if k not in known)
    if unexpected:
        allowed = ", ".join(p[0] for p in spec) or "(none)"
        raise ToolError(
            f"Unexpected argument(s) for '{tool}': {', '.join(unexpected)}. Allowed: {allowed}"
        )
    bound = {}
    missing = []
    for name, kind, default in spec:
        if name in args:
            val = args[name]
            if val is None and default is not _REQ and default is not _NG and kind != "float?":
                bound[name] = default  # null for a defaulted parameter -> default
                continue
            bound[name] = _coerce(name, kind, val)
        elif default is _REQ:
            missing.append(name)
        else:
            bound[name] = default
    if missing:
        raise ToolError(f"Missing required argument(s) for '{tool}': {', '.join(missing)}")
    return bound


def _check_ts(name: str, ts: float) -> None:
    if not (MIN_TS <= ts <= MAX_TS):
        raise ToolError(
            f"Invalid argument '{name}': timestamp {ts} is outside the supported range "
            f"(years {MIN_YEAR}-{MAX_YEAR})"
        )


def _check_latlon(lat, lon) -> None:
    if (lat is None) != (lon is None):
        raise ToolError(
            "ValueError: latitude and longitude must be provided together "
            "(both numbers, or both null for no location)"
        )
    if lat is not None and not (-90.0 <= lat <= 90.0):
        raise ToolError(f"ValueError: latitude must be between -90 and 90, got {lat}")
    if lon is not None and not (-180.0 <= lon <= 180.0):
        raise ToolError(f"ValueError: longitude must be between -180 and 180, got {lon}")


def _check_content(content: str) -> None:
    if not content.strip():
        raise ToolError("ValueError: reminder content must not be empty")


def _jsonable(v):
    try:
        json.dumps(v, allow_nan=False)
        return copy.deepcopy(v)
    except Exception:
        if isinstance(v, dict):
            return {str(k): _jsonable(x) for k, x in v.items()}
        if isinstance(v, (list, tuple)):
            return [_jsonable(x) for x in v]
        if isinstance(v, float):
            return repr(v)
        return repr(v)


# --------------------------------------------------------------------------- #
# Environment
# --------------------------------------------------------------------------- #
class Env:
    def __init__(self):
        self._state = None
        self._task_id = None
        self._rows = []          # list of [origin, row_dict]; origin in seed/anomaly/new
        self._reminder_form = None  # "dict" (seed/new/id_anomalies) or "list"
        self._reminder_meta = {}
        self._now = DEFAULT_NOW
        self._id_counter = 0
        self._anomaly_passthrough = []

    # ------------------------------ lifecycle ------------------------------ #
    @staticmethod
    def _pre_states_dir() -> str:
        return os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES

    def _resolve_path(self, task_id: str) -> str:
        d = self._pre_states_dir()
        index = None
        for cand in (
            os.path.join(os.path.dirname(os.path.normpath(d)), "pre_state_index.json"),
            os.path.join(d, "pre_state_index.json"),
        ):
            try:
                with open(cand, "r", encoding="utf-8") as fh:
                    index = json.load(fh)
                break
            except Exception:
                continue
        rel = None
        if isinstance(index, dict) and isinstance(index.get(task_id), str):
            rel = index[task_id]
        elif task_id in TASK_PRE_STATE:
            rel = TASK_PRE_STATE[task_id]
        if rel is None:
            raise ValueError(f"Unknown task id {task_id!r}")
        return os.path.join(d, os.path.basename(rel))

    def reset(self, task_id: str) -> None:
        path = self._resolve_path(task_id)
        with open(path, "r", encoding="utf-8") as fh:
            state = json.load(fh)
        self._load(task_id, state)

    def _load(self, task_id: str, state: dict) -> None:
        self._task_id = task_id
        self._state = copy.deepcopy(state)
        self._now = derive_now(self._state)
        self._id_counter = 0
        self._rows = []
        self._anomaly_passthrough = []
        rem = self._state.get("REMINDER")
        if isinstance(rem, list):
            self._reminder_form = "list"
            for r in rem:
                if isinstance(r, dict):
                    self._rows.append(["seed", self._normalize_row(r.get("reminder_id"), r)])
            self._reminder_meta = {}
        else:
            self._reminder_form = "dict"
            rem = rem if isinstance(rem, dict) else {}
            self._reminder_meta = {
                k: v for k, v in rem.items() if k not in ("seed", "new", "id_anomalies")
            }
            self._reminder_meta.setdefault("columns", list(REMINDER_COLUMNS))
            seed = rem.get("seed") or {}
            if isinstance(seed, dict):
                for rid, r in seed.items():
                    if isinstance(r, dict):
                        self._rows.append(["seed", self._normalize_row(rid, r)])
            for r in rem.get("id_anomalies") or []:
                if isinstance(r, dict) and "reminder_id" in r and "content" in r:
                    self._rows.append(["anomaly", self._normalize_row(r.get("reminder_id"), r)])
                else:
                    self._anomaly_passthrough.append(r)
            for r in rem.get("new") or []:
                if isinstance(r, dict):
                    self._rows.append(["new", self._normalize_row(r.get("reminder_id"), r)])

    @staticmethod
    def _normalize_row(rid, r: dict) -> dict:
        row = {"reminder_id": rid}
        for c in REMINDER_COLUMNS[1:]:
            row[c] = r.get(c)
        return row

    def state(self) -> dict:
        if self._state is None:
            return {}
        out = copy.deepcopy(self._state)
        if self._reminder_form == "list":
            out["REMINDER"] = [copy.deepcopy(r) for _, r in self._rows]
            return out
        rem = {}
        rem["columns"] = copy.deepcopy(self._reminder_meta.get("columns", REMINDER_COLUMNS))
        anomalies = [copy.deepcopy(r) for o, r in self._rows if o == "anomaly"]
        anomalies += copy.deepcopy(self._anomaly_passthrough)
        rem["id_anomalies"] = anomalies
        rem["new"] = [copy.deepcopy(r) for o, r in self._rows if o == "new"]
        seed = {}
        for o, r in self._rows:
            if o == "seed":
                seed[r["reminder_id"]] = {k: copy.deepcopy(v) for k, v in r.items() if k != "reminder_id"}
        rem["seed"] = seed
        for k, v in self._reminder_meta.items():
            if k not in rem:
                rem[k] = copy.deepcopy(v)
        out["REMINDER"] = rem
        return out

    # -------------------------------- calls -------------------------------- #
    def call(self, tool: str, args: dict) -> dict:
        shown_args = _jsonable(args if args is not None else {})
        entry = {"tool": tool if isinstance(tool, str) else _short(tool),
                 "args": shown_args, "ok": False, "result": None, "error": None}
        try:
            if not isinstance(tool, str) or tool not in TOOL_PARAMS:
                entry["error"] = f"Unknown tool {tool!r}: not part of this unit's surface"
                return entry
            if args is None:
                args = {}
            if not isinstance(args, dict):
                entry["error"] = f"Arguments for '{tool}' must be a JSON object, got {type(args).__name__}"
                return entry
            if self._state is None:
                entry["error"] = "Environment has not been reset to a task"
                return entry
            bound = _bind(tool, args)
            result = getattr(self, "_t_" + tool)(**bound)
            json.dumps(result, allow_nan=False)
            entry["ok"] = True
            entry["result"] = result
        except ToolError as e:
            entry["error"] = str(e)
        except Exception as e:  # never crash
            entry["error"] = f"InternalError: {type(e).__name__}: {e}"
        return entry

    # ----------------------------- reminder helpers ------------------------ #
    def _new_id(self) -> str:
        existing = {r["reminder_id"] for _, r in self._rows}
        while True:
            self._id_counter += 1
            rid = str(uuid.uuid5(uuid.NAMESPACE_URL,
                                 f"edrift-reminder/{self._task_id}/{self._id_counter}"))
            if rid not in existing:
                return rid

    def _find(self, rid: str):
        return [entry for entry in self._rows if entry[1]["reminder_id"] == rid]

    @staticmethod
    def _public(row: dict) -> dict:
        return {c: row.get(c) for c in REMINDER_COLUMNS}

    # --------------------------------- tools ------------------------------- #
    def _t_add_reminder(self, content, reminder_timestamp, latitude, longitude):
        _check_content(content)
        _check_ts("reminder_timestamp", reminder_timestamp)
        _check_latlon(latitude, longitude)
        rid = self._new_id()
        row = {
            "reminder_id": rid,
            "content": content,
            "creation_timestamp": self._now,
            "reminder_timestamp": reminder_timestamp,
            "latitude": latitude,
            "longitude": longitude,
        }
        self._rows.append(["new", row])
        return rid

    def _t_modify_reminder(self, reminder_id, content, reminder_timestamp, latitude, longitude):
        updates = {
            k: v
            for k, v in (("content", content), ("reminder_timestamp", reminder_timestamp),
                         ("latitude", latitude), ("longitude", longitude))
            if v is not _NG
        }
        if not updates:
            raise ToolError(
                "ValueError: no update information provided; give at least one of "
                "content, reminder_timestamp, latitude, longitude"
            )
        if "content" in updates:
            _check_content(updates["content"])
        if "reminder_timestamp" in updates:
            _check_ts("reminder_timestamp", updates["reminder_timestamp"])
        matches = self._find(reminder_id)
        if not matches:
            raise ToolError(f"NoDataError: no reminder found with reminder_id {reminder_id!r}")
        if len(matches) > 1:
            raise ToolError(f"DuplicateError: multiple reminders found with reminder_id {reminder_id!r}")
        row = matches[0][1]
        new_lat = updates.get("latitude", row.get("latitude"))
        new_lon = updates.get("longitude", row.get("longitude"))
        _check_latlon(new_lat, new_lon)
        row.update(updates)
        row["creation_timestamp"] = self._now
        return self._public(row)

    def _t_search_reminder(self, **crit):
        given = {k: v for k, v in crit.items() if v is not _NG}
        if not given:
            raise ToolError(
                "ValueError: no search criteria provided; give at least one of "
                + ", ".join(p[0] for p in TOOL_PARAMS["search_reminder"])
            )
        out = []
        for _, row in self._rows:
            if "reminder_id" in given and row.get("reminder_id") != given["reminder_id"]:
                continue
            if "content" in given and not fuzzy_match(given["content"], str(row.get("content") or "")):
                continue
            ok = True
            for field, key_lb, key_ub in (
                ("creation_timestamp", "creation_timestamp_lowerbound", "creation_timestamp_upperbound"),
                ("reminder_timestamp", "reminder_timestamp_lowerbound", "reminder_timestamp_upperbound"),
            ):
                v = row.get(field)
                if key_lb in given and not (_is_number(v) and v >= given[key_lb]):
                    ok = False
                if key_ub in given and not (_is_number(v) and v <= given[key_ub]):
                    ok = False
            for field in ("latitude", "longitude"):
                if field in given:
                    v = row.get(field)
                    if not (_is_number(v) and abs(v - given[field]) <= 1e-9):
                        ok = False
            if ok:
                out.append(self._public(row))
        out.sort(key=lambda r: (
            r["reminder_timestamp"] if _is_number(r["reminder_timestamp"]) else float("inf"),
            str(r["reminder_id"]),
        ))
        return out

    def _t_remove_reminder(self, reminder_id):
        matches = self._find(reminder_id)
        if not matches:
            raise ToolError(f"NoDataError: no reminder found with reminder_id {reminder_id!r}")
        self._rows = [e for e in self._rows if e[1]["reminder_id"] != reminder_id]
        return reminder_id

    def _t_get_current_timestamp(self):
        return float(self._now)

    def _t_timestamp_to_datetime_info(self, timestamp):
        _check_ts("timestamp", timestamp)
        dt = ts_to_local(timestamp)
        return {
            "year": dt.year,
            "month": dt.month,
            "day": dt.day,
            "hour": dt.hour,
            "minute": dt.minute,
            "second": dt.second,
            "isoweekday": dt.isoweekday(),
        }

    def _t_datetime_info_to_timestamp(self, year, month, day, hour, minute, second):
        if not (MIN_YEAR <= year <= MAX_YEAR):
            raise ToolError(f"ValueError: year must be between {MIN_YEAR} and {MAX_YEAR}, got {year}")
        try:
            local = datetime(year, month, day, hour, minute, second)
        except ValueError as e:
            raise ToolError(f"ValueError: invalid date/time ({e})")
        return float(local_to_ts(local))

    def _t_shift_timestamp(self, timestamp, weeks, days, hours, minutes, seconds):
        _check_ts("timestamp", timestamp)
        total_days = 7 * weeks + days
        if abs(total_days) > 1_200_000 or abs(hours) > 30_000_000 or abs(minutes) > 2e9 or abs(seconds) > 1e11:
            raise ToolError("ValueError: shift is outside the supported range")
        ts = timestamp
        if total_days:
            # Calendar days/weeks keep the local wall-clock time (DST-aware).
            local = ts_to_local(ts) + timedelta(days=total_days)
            if not (MIN_YEAR <= local.year <= MAX_YEAR):
                raise ToolError("ValueError: shifted timestamp is outside the supported range")
            ts = local_to_ts(local)
        ts = ts + hours * 3600 + minutes * 60 + seconds
        if not (MIN_TS <= ts <= MAX_TS):
            raise ToolError("ValueError: shifted timestamp is outside the supported range")
        return float(ts)

    def _t_get_current_location(self):
        setting = self._state.get("SETTING")
        if isinstance(setting, list):
            setting = setting[0] if setting and isinstance(setting[0], dict) else None
        if not isinstance(setting, dict):
            raise ToolError("NoDataError: device settings are unavailable")
        if not setting.get("location_service", False):
            raise ToolError(
                "PermissionError: location service is turned off; current location is unavailable"
            )
        lat, lon = setting.get("latitude"), setting.get("longitude")
        if not (_is_number(lat) and _is_number(lon)):
            raise ToolError("NoDataError: current location is unavailable")
        return {"latitude": float(lat), "longitude": float(lon)}
