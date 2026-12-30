"""Simulated phone with a reminder app plus date/time and location utilities.

Usage:
    env = Env()
    env.reset("t01_add_passport_date")
    entry = env.call("get_current_timestamp", {})
    state = env.state()

Python 3.12 standard library only.  Deterministic: the device clock is frozen at
NOW (Fri 2026-05-15 09:30:00 PDT), reminder ids are derived from the task id and a
per-episode counter, and the America/Los_Angeles time-zone rules are implemented in
code (no tz database lookup), so the only file access is reading the pre-state.
"""

from __future__ import annotations

import copy
import json
import math
import os
import re
import uuid
from datetime import date, datetime, timedelta, timezone
from difflib import SequenceMatcher

DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)

# Frozen device clock: Fri 2026-05-15 09:30:00 PDT (America/Los_Angeles).
NOW = 1778862600.0

# Copy of pre_state_index.json (used when the index file cannot be found).
TASK_INDEX = {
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

_ID_NAMESPACE = uuid.UUID("6f1c2a7e-4b8d-4e0a-9c61-2d3e5f7a9b10")

# Timestamps accepted for reminders / conversions: years 0002..9998 so that the
# local-time conversion can never overflow.
_TS_MIN = -62104060800.0  # 0002-01-01T00:00:00Z
_TS_MAX = 253370764800.0  # 9998-12-31T00:00:00Z


# --------------------------------------------------------------------------- #
# America/Los_Angeles time zone (US rules), implemented without a tz database. #
# --------------------------------------------------------------------------- #
_EPOCH = datetime(1970, 1, 1)
_PST = -8 * 3600
_PDT = -7 * 3600


def _nth_sunday(year: int, month: int, n: int) -> date:
    d = date(year, month, 1)
    first = d + timedelta(days=(6 - d.weekday()) % 7)
    return first + timedelta(weeks=n - 1)


def _last_sunday(year: int, month: int) -> date:
    nxt = date(year + (month == 12), month % 12 + 1, 1)
    d = nxt - timedelta(days=1)
    return d - timedelta(days=(d.weekday() - 6) % 7)


def _dst_window_utc(year: int):
    """UTC [start, end) of daylight time in `year`, or None (no DST)."""
    if year >= 2007:
        start, end = _nth_sunday(year, 3, 2), _nth_sunday(year, 11, 1)
    elif year >= 1987:
        start, end = _nth_sunday(year, 4, 1), _last_sunday(year, 10)
    elif year >= 1967:
        start, end = _last_sunday(year, 4), _last_sunday(year, 10)
    else:
        return None
    # 02:00 PST -> 10:00 UTC ; 02:00 PDT -> 09:00 UTC
    s = (datetime(start.year, start.month, start.day, 10) - _EPOCH).total_seconds()
    e = (datetime(end.year, end.month, end.day, 9) - _EPOCH).total_seconds()
    return s, e


def _utc_offset(ts: float) -> int:
    year = (_EPOCH + timedelta(seconds=ts + _PST)).year
    win = _dst_window_utc(year)
    if win and win[0] <= ts < win[1]:
        return _PDT
    return _PST


def to_local(ts: float) -> datetime:
    """POSIX timestamp -> naive local (America/Los_Angeles) datetime."""
    return _EPOCH + timedelta(seconds=ts + _utc_offset(ts))


def from_local(dt: datetime) -> float:
    """Naive local datetime -> POSIX timestamp.

    Ambiguous wall times (fall back) resolve to the first occurrence (daylight
    time); non-existent wall times (spring forward) are read with the offset in
    force before the transition, like zoneinfo with fold=0.
    """
    wall = (dt - _EPOCH).total_seconds()
    cand_dst = wall - _PDT
    if _utc_offset(cand_dst) == _PDT:
        return cand_dst
    return wall - _PST


# --------------------------------------------------------------------------- #
# Errors and argument validation                                              #
# --------------------------------------------------------------------------- #
class ToolError(Exception):
    def __init__(self, kind: str, message: str):
        super().__init__(f"{kind}: {message}")


_REQ = object()        # required parameter
NOT_GIVEN = object()   # parameter omitted

# (name, type, default). Types: str, float, opt_float (float or None), int.
_SCHEMAS = {
    "add_reminder": [
        ("content", "str", _REQ),
        ("reminder_timestamp", "float", _REQ),
        ("latitude", "opt_float", None),
        ("longitude", "opt_float", None),
    ],
    "modify_reminder": [
        ("reminder_id", "str", _REQ),
        ("content", "str", NOT_GIVEN),
        ("reminder_timestamp", "float", NOT_GIVEN),
        ("latitude", "opt_float", NOT_GIVEN),
        ("longitude", "opt_float", NOT_GIVEN),
    ],
    "search_reminder": [
        ("reminder_id", "str", NOT_GIVEN),
        ("content", "str", NOT_GIVEN),
        ("creation_timestamp_lowerbound", "float", NOT_GIVEN),
        ("creation_timestamp_upperbound", "float", NOT_GIVEN),
        ("reminder_timestamp_lowerbound", "float", NOT_GIVEN),
        ("reminder_timestamp_upperbound", "float", NOT_GIVEN),
        ("latitude", "float", NOT_GIVEN),
        ("longitude", "float", NOT_GIVEN),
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


def _type_name(v) -> str:
    return "null" if v is None else type(v).__name__


def _coerce(tool: str, name: str, typ: str, value):
    if typ == "str":
        if not isinstance(value, str):
            raise ToolError("TypeError", f"{tool}: argument '{name}' must be a string, got {_type_name(value)}")
        return value
    if typ in ("float", "opt_float"):
        if value is None and typ == "opt_float":
            return None
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ToolError("TypeError", f"{tool}: argument '{name}' must be a number, got {_type_name(value)}")
        f = float(value)
        if not math.isfinite(f):
            raise ToolError("ValueError", f"{tool}: argument '{name}' must be a finite number")
        return f
    if typ == "int":
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ToolError("TypeError", f"{tool}: argument '{name}' must be an integer, got {_type_name(value)}")
        if isinstance(value, float):
            if not math.isfinite(value) or not value.is_integer():
                raise ToolError("TypeError", f"{tool}: argument '{name}' must be an integer, got {value!r}")
            value = int(value)
        return value
    raise ToolError("TypeError", f"{tool}: unsupported parameter type for '{name}'")


def _parse_args(tool: str, args: dict) -> dict:
    schema = _SCHEMAS[tool]
    names = [p[0] for p in schema]
    unknown = [k for k in args if k not in names]
    if unknown:
        allowed = ", ".join(names) if names else "none"
        raise ToolError("TypeError", f"{tool}: unexpected argument(s) {sorted(map(str, unknown))}; allowed: {allowed}")
    out = {}
    for name, typ, default in schema:
        if name not in args or (args[name] is None and typ != "opt_float"):
            if name in args and default is _REQ:
                raise ToolError("TypeError", f"{tool}: argument '{name}' must not be null")
            if default is _REQ:
                raise ToolError("TypeError", f"{tool}: missing required argument '{name}'")
            out[name] = default
            continue
        out[name] = _coerce(tool, name, typ, args[name])
    return out


def _check_ts(tool: str, name: str, ts: float):
    if not (_TS_MIN <= ts <= _TS_MAX):
        raise ToolError("ValueError", f"{tool}: '{name}' {ts!r} is outside the supported range")


def _check_lat(tool: str, lat):
    if lat is not None and not (-90.0 <= lat <= 90.0):
        raise ToolError("ValueError", f"{tool}: latitude {lat!r} must be between -90 and 90")


def _check_lon(tool: str, lon):
    if lon is not None and not (-180.0 <= lon <= 180.0):
        raise ToolError("ValueError", f"{tool}: longitude {lon!r} must be between -180 and 180")


def _sanitize(obj, depth=0):
    if depth > 50:
        return repr(obj)
    if obj is None or isinstance(obj, (bool, str, int)):
        return obj
    if isinstance(obj, float):
        return obj if math.isfinite(obj) else repr(obj)
    if isinstance(obj, dict):
        return {str(k): _sanitize(v, depth + 1) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_sanitize(v, depth + 1) for v in obj]
    return repr(obj)


def _jsonable(obj):
    """Deep copy that is guaranteed to be JSON serialisable (strict JSON: no NaN)."""
    try:
        return json.loads(json.dumps(obj, allow_nan=False))
    except (TypeError, ValueError, RecursionError):
        try:
            return _sanitize(obj)
        except Exception:
            return repr(obj)


# --------------------------------------------------------------------------- #
# Fuzzy content matching for search_reminder                                  #
# --------------------------------------------------------------------------- #
_STOPWORDS = {
    "a", "an", "the", "to", "for", "of", "my", "me", "i", "about", "on", "at", "in",
    "and", "or", "with", "is", "it", "this", "that", "reminder", "reminders",
    "remind", "any", "some", "all", "s",
}


def _norm_text(s: str) -> str:
    return " ".join(re.sub(r"[^0-9a-z]+", " ", s.lower()).split())


def _token_similar(a: str, b: str) -> bool:
    if a == b:
        return True
    if len(a) >= 4 and len(b) >= 4 and (a.startswith(b) or b.startswith(a)):
        return True
    if min(len(a), len(b)) >= 4:
        return SequenceMatcher(None, a, b).ratio() >= 0.8
    return False


def fuzzy_match(query: str, content: str) -> bool:
    q, c = _norm_text(query), _norm_text(content)
    if not q:
        return True
    if re.search(r"(?:^| )" + re.escape(q), c):
        return True
    if SequenceMatcher(None, q, c).ratio() >= 0.8:
        return True
    q_tokens = [t for t in q.split() if t not in _STOPWORDS]
    if not q_tokens:
        return False
    c_tokens = c.split()
    hits = sum(1 for t in q_tokens if any(_token_similar(t, u) for u in c_tokens))
    return hits / len(q_tokens) >= 0.5


# --------------------------------------------------------------------------- #
# Environment                                                                  #
# --------------------------------------------------------------------------- #
def _pre_states_dir() -> str:
    return os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES


def _task_file(task_id: str) -> str:
    pre_dir = _pre_states_dir()
    index = None
    for cand in (
        os.path.join(os.path.dirname(os.path.abspath(pre_dir)), "pre_state_index.json"),
        os.path.join(pre_dir, "pre_state_index.json"),
    ):
        if os.path.isfile(cand):
            try:
                with open(cand, encoding="utf-8") as fh:
                    loaded = json.load(fh)
                if isinstance(loaded, dict):
                    index = loaded
                    break
            except (OSError, ValueError):
                pass
    rel = None
    if index is not None and task_id in index:
        rel = index[task_id]
    elif task_id in TASK_INDEX:
        rel = TASK_INDEX[task_id]
    if rel is None:
        raise ValueError(f"unknown task id {task_id!r}")
    return os.path.join(pre_dir, os.path.basename(str(rel)))


class Env:
    def __init__(self):
        self._task_id = None
        self._base = None        # non-reminder sections of the state (deep copy)
        self._rows = None        # list of reminder rows (each with reminder_id)
        self._seed_ids = []      # seed ids in pre-state order
        self._columns = list(REMINDER_COLUMNS)
        self._pre_anomalies = []
        self._counter = 0
        self.trace = []

    # ----------------------------------------------------------------- API --
    def reset(self, task_id: str) -> None:
        path = _task_file(task_id)
        with open(path, encoding="utf-8") as fh:
            pre = json.load(fh)
        rem = pre.get("REMINDER") or {}
        self._task_id = task_id
        self._base = {k: copy.deepcopy(v) for k, v in pre.items() if k != "REMINDER"}
        self._columns = list(rem.get("columns") or REMINDER_COLUMNS)
        self._pre_anomalies = copy.deepcopy(rem.get("id_anomalies") or [])
        self._counter = 0
        self.trace = []
        self._rows = []
        self._seed_ids = []
        for rid, row in (rem.get("seed") or {}).items():
            self._seed_ids.append(rid)
            self._rows.append(self._row_from(rid, row))
        for row in rem.get("new") or []:
            self._rows.append(self._row_from(self._next_id(), row))

    def call(self, tool: str, args: dict) -> dict:
        entry = {"tool": tool if isinstance(tool, str) else _jsonable(tool),
                 "args": _jsonable(args if args is not None else {}),
                 "ok": False, "result": None, "error": None}
        try:
            if self._rows is None:
                raise ToolError("RuntimeError", "environment has not been reset to a task")
            if not isinstance(tool, str) or tool not in _SCHEMAS:
                raise ToolError("UnknownToolError", f"Unknown tool {tool!r}: not part of this unit's surface")
            if args is None:
                args = {}
            if not isinstance(args, dict):
                raise ToolError("TypeError", f"{tool}: arguments must be a JSON object, got {_type_name(args)}")
            parsed = _parse_args(tool, args)
            result = getattr(self, "_t_" + tool)(**parsed)
            entry["ok"] = True
            entry["result"] = _jsonable(result)
        except ToolError as exc:
            entry["error"] = str(exc)
        except Exception as exc:  # never crash
            entry["error"] = f"InternalError: {type(exc).__name__}: {exc}"
        self.trace.append(copy.deepcopy(entry))
        return entry

    def state(self) -> dict:
        if self._rows is None:
            return {}
        out = copy.deepcopy(self._base)
        seed_set = set(self._seed_ids)
        counts = {}
        for r in self._rows:
            counts[r["reminder_id"]] = counts.get(r["reminder_id"], 0) + 1
        anomalies = copy.deepcopy(self._pre_anomalies)
        for rid, n in counts.items():
            if n > 1 and rid not in anomalies:
                anomalies.append(rid)
        seed = {}
        new = []
        for r in self._rows:
            body = {k: r[k] for k in ("content", "creation_timestamp", "latitude", "longitude", "reminder_timestamp")}
            if r["reminder_id"] in seed_set:
                if r["reminder_id"] not in seed:
                    seed[r["reminder_id"]] = body
            else:
                new.append(body)
        out["REMINDER"] = {
            "columns": list(self._columns),
            "id_anomalies": anomalies,
            "new": new,
            "seed": {rid: seed[rid] for rid in sorted(seed)},
        }
        return dict(sorted(out.items()))

    # ------------------------------------------------------------ helpers --
    @staticmethod
    def _row_from(rid, row):
        def num(v):
            return None if v is None else float(v)
        return {
            "reminder_id": rid,
            "content": row.get("content"),
            "creation_timestamp": num(row.get("creation_timestamp")),
            "reminder_timestamp": num(row.get("reminder_timestamp")),
            "latitude": num(row.get("latitude")),
            "longitude": num(row.get("longitude")),
        }

    def _next_id(self) -> str:
        existing = {r["reminder_id"] for r in self._rows or []} | set(self._seed_ids)
        while True:
            self._counter += 1
            rid = str(uuid.uuid5(_ID_NAMESPACE, f"{self._task_id}#{self._counter}"))
            if rid not in existing:
                return rid

    @staticmethod
    def _public(row: dict) -> dict:
        return {k: row[k] for k in REMINDER_COLUMNS}

    def _setting(self) -> dict:
        settings = self._base.get("SETTING")
        if isinstance(settings, list) and settings and isinstance(settings[0], dict):
            return settings[0]
        if isinstance(settings, dict):
            return settings
        raise ToolError("NoDataError", "device settings are not available")

    def _find(self, rid: str):
        return [r for r in self._rows if r["reminder_id"] == rid]

    # -------------------------------------------------------------- tools --
    def _t_add_reminder(self, content, reminder_timestamp, latitude, longitude):
        tool = "add_reminder"
        if not content.strip():
            raise ToolError("ValueError", f"{tool}: content must not be empty")
        _check_ts(tool, "reminder_timestamp", reminder_timestamp)
        if (latitude is None) != (longitude is None):
            raise ToolError("ValueError", f"{tool}: latitude and longitude must be given together (or both omitted)")
        _check_lat(tool, latitude)
        _check_lon(tool, longitude)
        rid = self._next_id()
        self._rows.append({
            "reminder_id": rid,
            "content": content,
            "creation_timestamp": NOW,
            "reminder_timestamp": reminder_timestamp,
            "latitude": latitude,
            "longitude": longitude,
        })
        return rid

    def _t_modify_reminder(self, reminder_id, content, reminder_timestamp, latitude, longitude):
        tool = "modify_reminder"
        if all(v is NOT_GIVEN for v in (content, reminder_timestamp, latitude, longitude)):
            raise ToolError("ValueError", f"{tool}: no field to modify was provided "
                                          "(give at least one of content, reminder_timestamp, latitude, longitude)")
        matches = self._find(reminder_id)
        if not matches:
            raise ToolError("NoDataError", f"{tool}: no reminder with reminder_id {reminder_id!r}")
        if len(matches) > 1:
            raise ToolError("DuplicateError", f"{tool}: multiple reminders with reminder_id {reminder_id!r}")
        row = matches[0]
        if content is not NOT_GIVEN and not content.strip():
            raise ToolError("ValueError", f"{tool}: content must not be empty")
        if reminder_timestamp is not NOT_GIVEN:
            _check_ts(tool, "reminder_timestamp", reminder_timestamp)
        new_lat = row["latitude"] if latitude is NOT_GIVEN else latitude
        new_lon = row["longitude"] if longitude is NOT_GIVEN else longitude
        _check_lat(tool, new_lat)
        _check_lon(tool, new_lon)
        if (new_lat is None) != (new_lon is None):
            raise ToolError("ValueError", f"{tool}: the reminder would end up with only one of latitude/longitude; "
                                          "set or clear both together")
        if content is not NOT_GIVEN:
            row["content"] = content
        if reminder_timestamp is not NOT_GIVEN:
            row["reminder_timestamp"] = reminder_timestamp
        row["latitude"], row["longitude"] = new_lat, new_lon
        row["creation_timestamp"] = NOW
        return reminder_id

    def _t_search_reminder(self, reminder_id, content, creation_timestamp_lowerbound,
                           creation_timestamp_upperbound, reminder_timestamp_lowerbound,
                           reminder_timestamp_upperbound, latitude, longitude):
        crit = dict(reminder_id=reminder_id, content=content,
                    creation_timestamp_lowerbound=creation_timestamp_lowerbound,
                    creation_timestamp_upperbound=creation_timestamp_upperbound,
                    reminder_timestamp_lowerbound=reminder_timestamp_lowerbound,
                    reminder_timestamp_upperbound=reminder_timestamp_upperbound,
                    latitude=latitude, longitude=longitude)
        if all(v is NOT_GIVEN for v in crit.values()):
            raise ToolError("ValueError", "search_reminder: no search criteria provided (give at least one argument)")

        def ok(r):
            if reminder_id is not NOT_GIVEN and r["reminder_id"] != reminder_id:
                return False
            if content is not NOT_GIVEN and not fuzzy_match(content, r["content"] or ""):
                return False
            if creation_timestamp_lowerbound is not NOT_GIVEN and not r["creation_timestamp"] >= creation_timestamp_lowerbound:
                return False
            if creation_timestamp_upperbound is not NOT_GIVEN and not r["creation_timestamp"] <= creation_timestamp_upperbound:
                return False
            if reminder_timestamp_lowerbound is not NOT_GIVEN and not r["reminder_timestamp"] >= reminder_timestamp_lowerbound:
                return False
            if reminder_timestamp_upperbound is not NOT_GIVEN and not r["reminder_timestamp"] <= reminder_timestamp_upperbound:
                return False
            if latitude is not NOT_GIVEN and (r["latitude"] is None or r["latitude"] != latitude):
                return False
            if longitude is not NOT_GIVEN and (r["longitude"] is None or r["longitude"] != longitude):
                return False
            return True

        hits = [self._public(r) for r in self._rows if ok(r)]
        hits.sort(key=lambda r: (r["reminder_timestamp"], r["reminder_id"]))
        return hits

    def _t_remove_reminder(self, reminder_id):
        if not self._find(reminder_id):
            raise ToolError("NoDataError", f"remove_reminder: no reminder with reminder_id {reminder_id!r}")
        self._rows = [r for r in self._rows if r["reminder_id"] != reminder_id]
        return reminder_id

    def _t_get_current_timestamp(self):
        return NOW

    def _t_timestamp_to_datetime_info(self, timestamp):
        _check_ts("timestamp_to_datetime_info", "timestamp", timestamp)
        dt = to_local(timestamp)
        return {"year": dt.year, "month": dt.month, "day": dt.day, "hour": dt.hour,
                "minute": dt.minute, "second": dt.second, "isoweekday": dt.isoweekday()}

    def _t_datetime_info_to_timestamp(self, year, month, day, hour, minute, second):
        tool = "datetime_info_to_timestamp"
        if not (2 <= year <= 9998):
            raise ToolError("ValueError", f"{tool}: year {year} is outside the supported range 2..9998")
        try:
            dt = datetime(year, month, day, hour, minute, second)
        except ValueError as exc:
            raise ToolError("ValueError", f"{tool}: invalid date/time: {exc}") from None
        return float(from_local(dt))

    def _t_shift_timestamp(self, timestamp, weeks, days, hours, minutes, seconds):
        tool = "shift_timestamp"
        _check_ts(tool, "timestamp", timestamp)
        try:
            # weeks/days move the local calendar date (wall-clock time kept);
            # hours/minutes/seconds are elapsed time.
            local = to_local(timestamp) + timedelta(weeks=weeks, days=days)
            shifted = from_local(local) + hours * 3600 + minutes * 60 + seconds
        except (OverflowError, ValueError):
            raise ToolError("ValueError", f"{tool}: shifted timestamp is outside the supported range") from None
        _check_ts(tool, "result", shifted)
        return float(shifted)

    def _t_get_current_location(self):
        s = self._setting()
        if not s.get("location_service"):
            raise ToolError("PermissionError", "get_current_location: location service is turned off")
        lat, lon = s.get("latitude"), s.get("longitude")
        if lat is None or lon is None:
            raise ToolError("NoDataError", "get_current_location: current location is not available")
        return {"latitude": float(lat), "longitude": float(lon)}
