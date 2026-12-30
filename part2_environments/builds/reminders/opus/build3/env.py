"""Simulated phone: reminder app + date/time and location utilities.

Usage:
    env = Env()
    env.reset("t01_add_passport_date")
    entry = env.call("get_current_timestamp", {})
    snapshot = env.state()

Python 3.10+ standard library only, deterministic (the device clock is a fixed
instant taken from the state / a documented default, never the wall clock).
"""

from __future__ import annotations

import copy
import json
import math
import os
import random
import re
import uuid
from datetime import datetime, timedelta
from difflib import SequenceMatcher

# --------------------------------------------------------------------------------------
# Configuration
# --------------------------------------------------------------------------------------

DEFAULT_PRE_STATES = (
    "<data>/pre_states"
)

# Copy of spec/pre_state_index.json (used when the index file is not found next to
# the pre-state directory).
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

# The device clock. The pre-state carries no explicit "now"; its data is built around
# Fri 2026-05-15 09:30:00 America/Los_Angeles (messages at now-62s, now-1h2m3s,
# now-1h3m3s, now-3d4h5m6s; bathing-dress reminder created now-1h, due now+1h).
DEFAULT_NOW = 1778862600.0

REMINDER_COLUMNS = [
    "reminder_id",
    "content",
    "creation_timestamp",
    "reminder_timestamp",
    "latitude",
    "longitude",
]

NOT_GIVEN_LITERAL = "NOT_GIVEN"

# --------------------------------------------------------------------------------------
# America/Los_Angeles time zone (rule based, no tz database files needed)
# --------------------------------------------------------------------------------------

_EPOCH = datetime(1970, 1, 1)
_STD_OFFSET = -8 * 3600  # PST
_DST_OFFSET = -7 * 3600  # PDT


def _nth_sunday(year: int, month: int, n: int) -> datetime:
    """n-th Sunday (n>=1) of a month, or the last one for n == -1."""
    if n > 0:
        first = datetime(year, month, 1)
        delta = (6 - first.weekday()) % 7
        return first + timedelta(days=delta + 7 * (n - 1))
    nxt = datetime(year + (month == 12), month % 12 + 1, 1)
    last = nxt - timedelta(days=1)
    return last - timedelta(days=(last.weekday() - 6) % 7)


def _dst_window_utc(year: int):
    """(start, end) of DST in UTC seconds for a year, or None (US rules)."""
    if year >= 2007:
        start, end = _nth_sunday(year, 3, 2), _nth_sunday(year, 11, 1)
    elif year >= 1987:
        start, end = _nth_sunday(year, 4, 1), _nth_sunday(year, 10, -1)
    elif year >= 1967:
        start, end = _nth_sunday(year, 4, -1), _nth_sunday(year, 10, -1)
    else:
        return None
    # Transitions happen at 02:00 local time (standard time at start, DST at end).
    s = (start + timedelta(hours=2) - _EPOCH).total_seconds() - _STD_OFFSET
    e = (end + timedelta(hours=2) - _EPOCH).total_seconds() - _DST_OFFSET
    return s, e


def _is_dst(ts: float) -> bool:
    year = (_EPOCH + timedelta(seconds=ts)).year
    window = _dst_window_utc(year)
    return bool(window) and window[0] <= ts < window[1]


def ts_to_local(ts: float) -> datetime:
    """POSIX timestamp -> naive local (America/Los_Angeles) datetime."""
    off = _DST_OFFSET if _is_dst(ts) else _STD_OFFSET
    return _EPOCH + timedelta(seconds=ts + off)


def local_to_ts(dt: datetime) -> float:
    """Naive local datetime -> POSIX timestamp (fold=0 semantics like zoneinfo)."""
    secs = (dt - _EPOCH).total_seconds()
    t_dst = secs - _DST_OFFSET
    t_std = secs - _STD_OFFSET
    if _is_dst(t_dst):  # valid DST reading (also first occurrence of ambiguous times)
        return float(t_dst)
    return float(t_std)  # standard time, or the pre-transition offset inside the gap


# --------------------------------------------------------------------------------------
# Fuzzy content matching for search_reminder
# --------------------------------------------------------------------------------------

_QUERY_STOPWORDS = {
    "a", "an", "the", "to", "my", "me", "for", "of", "on", "at", "in", "about",
    "reminder", "reminders", "remind", "i", "and", "with", "is", "it", "this",
    "that", "please", "s", "any", "all",
}


def _norm(text: str) -> str:
    return " ".join(re.sub(r"[^0-9a-z]+", " ", text.lower()).split())


def _token_match(q: str, c: str) -> bool:
    if q == c:
        return True
    if len(q) >= 3 and c.startswith(q):
        return True
    if len(c) >= 4 and q.startswith(c) and len(c) / len(q) >= 0.6:
        return True
    if len(q) >= 4 and len(c) >= 4 and SequenceMatcher(None, q, c).ratio() >= 0.8:
        return True
    return False


def fuzzy_match(query: str, content: str) -> bool:
    """Case/punctuation-insensitive fuzzy match of a search query against content."""
    q, c = _norm(query), _norm(content)
    if not q:
        return True
    if q in c or q.replace(" ", "") in c.replace(" ", ""):
        return True
    if SequenceMatcher(None, q, c).ratio() >= 0.8:
        return True
    q_tokens = [t for t in q.split() if t not in _QUERY_STOPWORDS]
    if not q_tokens:
        return False
    c_tokens = c.split()
    return all(any(_token_match(qt, ct) for ct in c_tokens) for qt in q_tokens)


# --------------------------------------------------------------------------------------
# Argument validation
# --------------------------------------------------------------------------------------


class ToolError(Exception):
    """An error reported to the agent as {"ok": False, "error": "..."}."""

    def __init__(self, kind: str, message: str):
        super().__init__(f"{kind}: {message}")


_MISSING = object()  # argument not given (and NOT_GIVEN sentinel)

# kind: "str" | "float" | "int" | "opt_float" | "ng_str" | "ng_float" | "ng_opt_float"
TOOL_PARAMS = {
    "add_reminder": [
        ("content", "str", True, None),
        ("reminder_timestamp", "float", True, None),
        ("latitude", "opt_float", False, None),
        ("longitude", "opt_float", False, None),
    ],
    "modify_reminder": [
        ("reminder_id", "str", True, None),
        ("content", "ng_str", False, _MISSING),
        ("reminder_timestamp", "ng_float", False, _MISSING),
        ("latitude", "ng_opt_float", False, _MISSING),
        ("longitude", "ng_opt_float", False, _MISSING),
    ],
    "search_reminder": [
        ("reminder_id", "ng_str_search", False, _MISSING),
        ("content", "ng_str_search", False, _MISSING),
        ("creation_timestamp_lowerbound", "ng_float_search", False, _MISSING),
        ("creation_timestamp_upperbound", "ng_float_search", False, _MISSING),
        ("reminder_timestamp_lowerbound", "ng_float_search", False, _MISSING),
        ("reminder_timestamp_upperbound", "ng_float_search", False, _MISSING),
        ("latitude", "ng_float_search", False, _MISSING),
        ("longitude", "ng_float_search", False, _MISSING),
    ],
    "remove_reminder": [("reminder_id", "str", True, None)],
    "get_current_timestamp": [],
    "timestamp_to_datetime_info": [("timestamp", "float", True, None)],
    "datetime_info_to_timestamp": [
        ("year", "int", True, None),
        ("month", "int", True, None),
        ("day", "int", True, None),
        ("hour", "int", True, None),
        ("minute", "int", True, None),
        ("second", "int", True, None),
    ],
    "shift_timestamp": [
        ("timestamp", "float", True, None),
        ("weeks", "int", False, 0),
        ("days", "int", False, 0),
        ("hours", "int", False, 0),
        ("minutes", "int", False, 0),
        ("seconds", "int", False, 0),
    ],
    "get_current_location": [],
}


def _type_name(v) -> str:
    return "null" if v is None else type(v).__name__


def _as_float(name: str, v) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise ToolError("TypeError", f"argument '{name}' must be a number, got {_type_name(v)}")
    f = float(v)
    if not math.isfinite(f):
        raise ToolError("ValueError", f"argument '{name}' must be a finite number")
    return f


def _as_int(name: str, v) -> int:
    if isinstance(v, bool):
        raise ToolError("TypeError", f"argument '{name}' must be an integer, got bool")
    if isinstance(v, int):
        return v
    if isinstance(v, float) and math.isfinite(v) and v.is_integer():
        return int(v)
    raise ToolError("TypeError", f"argument '{name}' must be an integer, got {_type_name(v)} {v!r}")


def _as_str(name: str, v) -> str:
    if not isinstance(v, str):
        raise ToolError("TypeError", f"argument '{name}' must be a string, got {_type_name(v)}")
    return v


def _convert(name: str, kind: str, v):
    if kind == "str":
        return _as_str(name, v)
    if kind == "float":
        return _as_float(name, v)
    if kind == "int":
        return _as_int(name, v)
    if kind == "opt_float":
        return None if v is None else _as_float(name, v)
    if kind in ("ng_str", "ng_float", "ng_opt_float"):
        if isinstance(v, str) and v == NOT_GIVEN_LITERAL:
            return _MISSING
        if kind == "ng_str":
            if v is None:
                raise ToolError("TypeError", f"argument '{name}' cannot be null; omit it to keep the current value")
            return _as_str(name, v)
        if kind == "ng_float":
            if v is None:
                raise ToolError("TypeError", f"argument '{name}' cannot be null; omit it to keep the current value")
            return _as_float(name, v)
        return None if v is None else _as_float(name, v)
    if kind in ("ng_str_search", "ng_float_search"):
        if v is None or (isinstance(v, str) and v == NOT_GIVEN_LITERAL):
            return _MISSING
        return _as_str(name, v) if kind == "ng_str_search" else _as_float(name, v)
    raise ToolError("InternalError", f"unknown parameter kind {kind}")


def _validate(tool: str, args) -> dict:
    if args is None:
        args = {}
    if not isinstance(args, dict):
        raise ToolError("TypeError", f"arguments must be a JSON object, got {_type_name(args)}")
    params = TOOL_PARAMS[tool]
    known = {p[0] for p in params}
    unknown = sorted(str(k) for k in args if k not in known)
    if unknown:
        allowed = ", ".join(p[0] for p in params) or "(none)"
        raise ToolError("TypeError", f"{tool}() got unexpected argument(s): {', '.join(unknown)}; allowed: {allowed}")
    out = {}
    for name, kind, required, default in params:
        if name not in args:
            if required:
                raise ToolError("TypeError", f"{tool}() missing required argument '{name}'")
            out[name] = default
            continue
        out[name] = _convert(name, kind, args[name])
    return out


def _check_lat_lon(lat, lon) -> None:
    if lat is not None and not -90.0 <= lat <= 90.0:
        raise ToolError("ValueError", f"latitude {lat} out of range [-90, 90]")
    if lon is not None and not -180.0 <= lon <= 180.0:
        raise ToolError("ValueError", f"longitude {lon} out of range [-180, 180]")


def _jsonable(obj):
    try:
        return json.loads(json.dumps(obj))
    except Exception:
        return repr(obj)


# --------------------------------------------------------------------------------------
# Environment
# --------------------------------------------------------------------------------------


class Env:
    def __init__(self, pre_states_dir: str | None = None):
        self._dir = pre_states_dir or os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES
        self._task_id = None
        self._raw = None  # pre-state (non-reminder sections are passed through)
        self._rows = []  # reminder rows: dicts with REMINDER_COLUMNS + "_origin"
        self._columns = list(REMINDER_COLUMNS)
        self._reminder_format = "sectioned"
        self._now = DEFAULT_NOW
        self._rng = random.Random(0)

    # ---------------------------------------------------------------- loading
    def _index(self) -> dict:
        path = os.path.join(os.path.dirname(os.path.normpath(self._dir)), "pre_state_index.json")
        try:
            with open(path, encoding="utf-8") as f:
                idx = json.load(f)
            if isinstance(idx, dict) and idx:
                merged = dict(TASK_INDEX)
                merged.update(idx)
                return merged
        except Exception:
            pass
        return TASK_INDEX

    def _resolve(self, task_id: str) -> str:
        rel = self._index().get(task_id)
        if rel is None:
            raise ValueError(f"unknown task id {task_id!r}")
        cand = os.path.join(self._dir, os.path.basename(rel))
        if os.path.exists(cand):
            return cand
        alt = os.path.join(os.path.dirname(os.path.normpath(self._dir)), rel)
        if os.path.exists(alt):
            return alt
        raise FileNotFoundError(f"pre-state file for {task_id!r} not found ({cand})")

    def reset(self, task_id: str) -> None:
        with open(self._resolve(task_id), encoding="utf-8") as f:
            raw = json.load(f)
        self._load(raw, task_id)

    def _load(self, raw: dict, task_id: str) -> None:
        self._task_id = task_id
        self._raw = copy.deepcopy(raw)
        self._rows = []
        rem = raw.get("REMINDER", {})
        if isinstance(rem, list):
            self._reminder_format = "list"
            for r in rem:
                self._rows.append(self._row_from(r, r.get("reminder_id"), "seed"))
        else:
            self._reminder_format = "sectioned"
            self._columns = list(rem.get("columns") or REMINDER_COLUMNS)
            for rid, r in (rem.get("seed") or {}).items():
                self._rows.append(self._row_from(r, rid, "seed"))
            for r in rem.get("new") or []:
                if isinstance(r, dict):
                    self._rows.append(self._row_from(r, r.get("reminder_id"), "new"))
            for r in rem.get("id_anomalies") or []:
                if isinstance(r, dict):
                    self._rows.append(self._row_from(r, r.get("reminder_id"), "anomaly"))
        self._now = self._find_now(raw)
        self._rng = random.Random(f"edrift-reminder-ids:{task_id}")

    @staticmethod
    def _row_from(r: dict, rid, origin: str) -> dict:
        row = {c: r.get(c) for c in REMINDER_COLUMNS}
        row["reminder_id"] = str(rid) if rid is not None else None
        row["_origin"] = origin
        return row

    @staticmethod
    def _find_now(raw: dict) -> float:
        cands = [raw.get(k) for k in ("NOW", "now", "current_timestamp")]
        settings = raw.get("SETTING")
        if isinstance(settings, list) and settings and isinstance(settings[0], dict):
            cands.append(settings[0].get("current_timestamp"))
        for c in cands:
            if isinstance(c, (int, float)) and not isinstance(c, bool) and math.isfinite(c):
                return float(c)
        return DEFAULT_NOW

    # ---------------------------------------------------------------- state
    @staticmethod
    def _public(row: dict) -> dict:
        return {c: row.get(c) for c in REMINDER_COLUMNS}

    def state(self) -> dict:
        if self._raw is None:
            return {}
        out = copy.deepcopy(self._raw)
        if self._reminder_format == "list":
            out["REMINDER"] = [self._public(r) for r in self._rows]
            return out
        seed, new, anomalies = {}, [], []
        for r in self._rows:
            pub = self._public(r)
            if r["_origin"] == "seed" and r["reminder_id"] not in seed:
                seed[r["reminder_id"]] = {k: pub[k] for k in sorted(pub) if k != "reminder_id"}
            elif r["_origin"] == "new":
                new.append(pub)
            else:
                anomalies.append(pub)
        out["REMINDER"] = {
            "columns": list(self._columns),
            "id_anomalies": anomalies,
            "new": new,
            "seed": dict(sorted(seed.items())),
        }
        return out

    # ---------------------------------------------------------------- dispatch
    def call(self, tool: str, args: dict) -> dict:
        entry = {"tool": tool if isinstance(tool, str) else _jsonable(tool),
                 "args": _jsonable(args) if args is not None else {},
                 "ok": False, "result": None, "error": None}
        try:
            if not isinstance(tool, str) or tool not in TOOL_PARAMS:
                raise ToolError("Unknown tool", f"'{tool}' is not part of this unit's surface")
            if self._raw is None:
                raise ToolError("RuntimeError", "environment not initialised; call reset(task_id) first")
            kwargs = _validate(tool, args)
            result = getattr(self, "_t_" + tool)(**kwargs)
            entry["result"] = _jsonable(result)
            entry["ok"] = True
        except ToolError as e:
            msg = str(e)
            if msg.startswith("Unknown tool: "):
                msg = f"Unknown tool '{tool}': not part of this unit's surface"
            entry["error"] = msg
        except (OverflowError, ValueError) as e:
            entry["error"] = f"ValueError: {e}"
        except Exception as e:  # never crash
            entry["error"] = f"{type(e).__name__}: {e}"
        return entry

    # ---------------------------------------------------------------- helpers
    def _new_id(self) -> str:
        existing = {r["reminder_id"] for r in self._rows}
        while True:
            rid = str(uuid.UUID(int=self._rng.getrandbits(128), version=4))
            if rid not in existing:
                return rid

    def _rows_with_id(self, rid: str) -> list:
        return [r for r in self._rows if r["reminder_id"] == rid]

    # ---------------------------------------------------------------- reminder tools
    def _t_add_reminder(self, content, reminder_timestamp, latitude, longitude):
        if not content.strip():
            raise ToolError("ValueError", "content must be a non-empty string")
        if (latitude is None) != (longitude is None):
            raise ToolError("ValueError", "latitude and longitude must be provided together")
        _check_lat_lon(latitude, longitude)
        rid = self._new_id()
        self._rows.append({
            "reminder_id": rid,
            "content": content,
            "creation_timestamp": self._now,
            "reminder_timestamp": reminder_timestamp,
            "latitude": latitude,
            "longitude": longitude,
            "_origin": "new",
        })
        return rid

    def _t_modify_reminder(self, reminder_id, content, reminder_timestamp, latitude, longitude):
        if all(v is _MISSING for v in (content, reminder_timestamp, latitude, longitude)):
            raise ToolError("ValueError", "at least one of content, reminder_timestamp, latitude, longitude must be provided")
        if (latitude is _MISSING) != (longitude is _MISSING):
            raise ToolError("ValueError", "latitude and longitude must be modified together")
        if latitude is not _MISSING and (latitude is None) != (longitude is None):
            raise ToolError("ValueError", "latitude and longitude must both be numbers or both be null")
        if content is not _MISSING and not content.strip():
            raise ToolError("ValueError", "content must be a non-empty string")
        if latitude is not _MISSING:
            _check_lat_lon(latitude, longitude)
        rows = self._rows_with_id(reminder_id)
        if not rows:
            raise ToolError("NoDataError", f"no reminder found with reminder_id {reminder_id!r}")
        if len(rows) > 1:
            raise ToolError("DuplicateError", f"multiple reminders found with reminder_id {reminder_id!r}")
        row = rows[0]
        if content is not _MISSING:
            row["content"] = content
        if reminder_timestamp is not _MISSING:
            row["reminder_timestamp"] = reminder_timestamp
        if latitude is not _MISSING:
            row["latitude"] = latitude
            row["longitude"] = longitude
        row["creation_timestamp"] = self._now
        return reminder_id

    def _t_search_reminder(self, reminder_id, content, creation_timestamp_lowerbound,
                           creation_timestamp_upperbound, reminder_timestamp_lowerbound,
                           reminder_timestamp_upperbound, latitude, longitude):
        crit = (reminder_id, content, creation_timestamp_lowerbound, creation_timestamp_upperbound,
                reminder_timestamp_lowerbound, reminder_timestamp_upperbound, latitude, longitude)
        if all(v is _MISSING for v in crit):
            raise ToolError("ValueError", "at least one search argument must be provided")

        def in_range(value, lo, hi):
            if lo is _MISSING and hi is _MISSING:
                return True
            if not isinstance(value, (int, float)):
                return False
            return (lo is _MISSING or value >= lo) and (hi is _MISSING or value <= hi)

        def coord_eq(value, target):
            if target is _MISSING:
                return True
            return isinstance(value, (int, float)) and abs(value - target) <= 1e-9

        hits = []
        for r in self._rows:
            if reminder_id is not _MISSING and r["reminder_id"] != reminder_id:
                continue
            if content is not _MISSING and not fuzzy_match(content, r.get("content") or ""):
                continue
            if not in_range(r.get("creation_timestamp"), creation_timestamp_lowerbound, creation_timestamp_upperbound):
                continue
            if not in_range(r.get("reminder_timestamp"), reminder_timestamp_lowerbound, reminder_timestamp_upperbound):
                continue
            if not coord_eq(r.get("latitude"), latitude) or not coord_eq(r.get("longitude"), longitude):
                continue
            hits.append(self._public(r))
        hits.sort(key=lambda h: (h["reminder_timestamp"] if isinstance(h["reminder_timestamp"], (int, float)) else 0.0,
                                 str(h["reminder_id"])))
        return hits

    def _t_remove_reminder(self, reminder_id):
        rows = self._rows_with_id(reminder_id)
        if not rows:
            raise ToolError("NoDataError", f"no reminder found with reminder_id {reminder_id!r}")
        self._rows = [r for r in self._rows if r["reminder_id"] != reminder_id]
        return reminder_id

    # ---------------------------------------------------------------- utility tools
    def _t_get_current_timestamp(self):
        return float(self._now)

    def _t_timestamp_to_datetime_info(self, timestamp):
        try:
            dt = ts_to_local(timestamp)
        except (OverflowError, ValueError):
            raise ToolError("ValueError", f"timestamp {timestamp} is out of the supported range")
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
        try:
            dt = datetime(year, month, day, hour, minute, second)
        except (ValueError, OverflowError) as e:
            raise ToolError("ValueError", f"invalid date/time: {e}")
        try:
            return local_to_ts(dt)
        except (OverflowError, ValueError) as e:
            raise ToolError("ValueError", f"date/time out of the supported range: {e}")

    def _t_shift_timestamp(self, timestamp, weeks, days, hours, minutes, seconds):
        try:
            base = timestamp
            if weeks or days:
                local = ts_to_local(timestamp) + timedelta(weeks=weeks, days=days)
                base = local_to_ts(local)
            result = base + hours * 3600 + minutes * 60 + seconds
            ts_to_local(result)  # range check
        except (OverflowError, ValueError) as e:
            raise ToolError("ValueError", f"shifted timestamp out of the supported range: {e}")
        return float(result)

    def _t_get_current_location(self):
        settings = self._raw.get("SETTING")
        row = settings[0] if isinstance(settings, list) and settings else settings
        if not isinstance(row, dict):
            raise ToolError("NoDataError", "device settings not available")
        if not row.get("location_service"):
            raise ToolError("PermissionError", "location_service is not turned on; cannot access current location")
        lat, lon = row.get("latitude"), row.get("longitude")
        if lat is None or lon is None:
            raise ToolError("NoDataError", "current location is not available")
        return {"latitude": lat, "longitude": lon}
