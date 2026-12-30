"""Simulated phone: reminder app + date/time + location utilities.

Python 3.12 standard library only, deterministic (frozen device clock), no network,
no file access other than the pre-state files (and their index).

    env = Env()
    env.reset("t01_add_passport_date")
    env.call("get_current_timestamp", {})   # -> {"tool","args","ok","result","error"}
    env.state()                             # full JSON state, same structure as the pre-state
"""

from __future__ import annotations

import copy
import datetime as _dt
import difflib
import hashlib
import json
import math
import os
import re
import uuid

# --------------------------------------------------------------------------------------
# configuration
# --------------------------------------------------------------------------------------

DEFAULT_PRE_STATES = (
    "<data>/pre_states"
)

# Copy of pre_state_index.json (used when the index file next to the pre-state dir is absent).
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

# The pre-states carry no explicit clock.  The seed data is laid out relative to this instant
# (e.g. "Buy tickets for Merrily next week" was created exactly 24 h before it and rang 60 s
# before it); it is Friday 2026-05-15 09:30:00 America/Los_Angeles (PDT).
DEFAULT_NOW = 1778862600.0

REMINDER_COLUMNS = [
    "reminder_id",
    "content",
    "creation_timestamp",
    "reminder_timestamp",
    "latitude",
    "longitude",
]

# --------------------------------------------------------------------------------------
# America/Los_Angeles time zone (rules implemented in code: no tz database file access)
# --------------------------------------------------------------------------------------

_EPOCH = _dt.datetime(1970, 1, 1)
_PST = -8 * 3600
_PDT = -7 * 3600
_MIN_TS = -62135596800.0 + 2 * 86400  # a little after 0001-01-01
_MAX_TS = 253402300799.0 - 2 * 86400  # a little before 9999-12-31


def _nth_sunday(year: int, month: int, n: int) -> int:
    first = _dt.date(year, month, 1)
    return 1 + (6 - first.weekday()) % 7 + 7 * (n - 1)


def _last_sunday(year: int, month: int) -> int:
    nxt = _dt.date(year + (month == 12), month % 12 + 1, 1)
    last = nxt - _dt.timedelta(days=1)
    return last.day - (last.weekday() + 1) % 7


def _dst_bounds_utc(year: int):
    """(start, end) of daylight time in POSIX seconds for a given year, or None."""
    if year >= 2007:
        s = (3, _nth_sunday(year, 3, 2))
        e = (11, _nth_sunday(year, 11, 1))
    elif year >= 1987:
        s = (4, _nth_sunday(year, 4, 1))
        e = (10, _last_sunday(year, 10))
    elif year >= 1967:
        s = (4, _last_sunday(year, 4))
        e = (10, _last_sunday(year, 10))
    else:
        return None
    # 02:00 local standard time -> 10:00 UTC; 02:00 local daylight time -> 09:00 UTC
    start = (_dt.datetime(year, s[0], s[1], 10) - _EPOCH).total_seconds()
    end = (_dt.datetime(year, e[0], e[1], 9) - _EPOCH).total_seconds()
    return start, end


def la_offset(ts: float) -> int:
    """UTC offset (seconds) of America/Los_Angeles at POSIX time ts."""
    year = (_EPOCH + _dt.timedelta(seconds=ts)).year
    b = _dst_bounds_utc(year)
    if b and b[0] <= ts < b[1]:
        return _PDT
    return _PST


def ts_to_local(ts: float) -> _dt.datetime:
    """POSIX timestamp -> naive local (America/Los_Angeles) datetime."""
    return _EPOCH + _dt.timedelta(seconds=ts + la_offset(ts))


def local_to_ts(local: _dt.datetime) -> float:
    """Naive local datetime -> POSIX timestamp (fold=0 semantics, like zoneinfo)."""
    naive = (local - _EPOCH).total_seconds()
    cand_dst = naive - _PDT
    cand_std = naive - _PST
    dst_ok = la_offset(cand_dst) == _PDT
    std_ok = la_offset(cand_std) == _PST
    if dst_ok:  # also the ambiguous (repeated) hour: earlier instant
        return cand_dst
    if std_ok:
        return cand_std
    return cand_std  # non-existent (skipped) hour: interpret with the pre-transition offset


# --------------------------------------------------------------------------------------
# argument validation
# --------------------------------------------------------------------------------------


class _NotGiven:
    def __repr__(self):
        return "NOT_GIVEN"


NOT_GIVEN = _NotGiven()


class ToolError(Exception):
    """Raised inside tool implementations; becomes ok=False with the message as error."""


# kinds:
#   str            required/optional plain string
#   float          number (int or float, not bool, finite)
#   int            integer (int, or float with integral value; not bool)
#   opt_float      number or null
#   float|ng       number, or not given (null treated as not given)
#   str|ng         string, or not given (null treated as not given)
#   float|none|ng  number, null (explicitly clears), or not given
TOOL_SPECS = {
    "add_reminder": [
        ("content", "str", True, None),
        ("reminder_timestamp", "float", True, None),
        ("latitude", "opt_float", False, None),
        ("longitude", "opt_float", False, None),
    ],
    "modify_reminder": [
        ("reminder_id", "str", True, None),
        ("content", "str|ng", False, NOT_GIVEN),
        ("reminder_timestamp", "float|ng", False, NOT_GIVEN),
        ("latitude", "float|none|ng", False, NOT_GIVEN),
        ("longitude", "float|none|ng", False, NOT_GIVEN),
    ],
    "search_reminder": [
        ("reminder_id", "str|ng", False, NOT_GIVEN),
        ("content", "str|ng", False, NOT_GIVEN),
        ("creation_timestamp_lowerbound", "float|ng", False, NOT_GIVEN),
        ("creation_timestamp_upperbound", "float|ng", False, NOT_GIVEN),
        ("reminder_timestamp_lowerbound", "float|ng", False, NOT_GIVEN),
        ("reminder_timestamp_upperbound", "float|ng", False, NOT_GIVEN),
        ("latitude", "float|ng", False, NOT_GIVEN),
        ("longitude", "float|ng", False, NOT_GIVEN),
    ],
    "remove_reminder": [
        ("reminder_id", "str", True, None),
    ],
    "get_current_timestamp": [],
    "timestamp_to_datetime_info": [
        ("timestamp", "float", True, None),
    ],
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
    if v is None:
        return "null"
    return type(v).__name__


def _as_number(name, v):
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise ToolError(f"TypeError: argument '{name}' must be a number (float), got {_type_name(v)} {v!r}")
    f = float(v)
    if not math.isfinite(f):
        raise ToolError(f"ValueError: argument '{name}' must be a finite number, got {v!r}")
    return f


def _as_int(name, v):
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise ToolError(f"TypeError: argument '{name}' must be an integer, got {_type_name(v)} {v!r}")
    if isinstance(v, float):
        if not math.isfinite(v) or not v.is_integer():
            raise ToolError(f"TypeError: argument '{name}' must be an integer, got {v!r}")
        return int(v)
    return v


def _validate(tool: str, args: dict) -> dict:
    spec = TOOL_SPECS[tool]
    known = {p[0] for p in spec}
    unknown = sorted(k for k in args if k not in known)
    if unknown:
        allowed = ", ".join(p[0] for p in spec) or "(none)"
        raise ToolError(
            f"TypeError: {tool}() got unexpected argument(s): {', '.join(map(repr, unknown))}. "
            f"Allowed arguments: {allowed}"
        )
    out = {}
    for name, kind, required, default in spec:
        present = name in args
        v = args.get(name)
        if not present or (v is None and kind not in ("opt_float", "float|none|ng")):
            if required:
                what = "must not be null" if present else "is missing"
                raise ToolError(f"TypeError: {tool}() required argument '{name}' {what}")
            out[name] = default
            continue
        if kind in ("str", "str|ng"):
            if not isinstance(v, str):
                raise ToolError(f"TypeError: argument '{name}' must be a string, got {_type_name(v)} {v!r}")
            out[name] = v
        elif kind in ("float", "float|ng"):
            out[name] = _as_number(name, v)
        elif kind in ("opt_float", "float|none|ng"):
            out[name] = None if v is None else _as_number(name, v)
        elif kind == "int":
            out[name] = _as_int(name, v)
        else:  # pragma: no cover
            raise ToolError(f"InternalError: unknown kind {kind}")
    return out


def _check_ts_range(name, ts):
    if not (_MIN_TS <= ts <= _MAX_TS):
        raise ToolError(f"ValueError: argument '{name}' = {ts!r} is outside the supported timestamp range")


def _check_lat_lon(lat, lon):
    if lat is not None and not (-90.0 <= lat <= 90.0):
        raise ToolError(f"ValueError: latitude must be within [-90, 90], got {lat!r}")
    if lon is not None and not (-180.0 <= lon <= 180.0):
        raise ToolError(f"ValueError: longitude must be within [-180, 180], got {lon!r}")


def _json_safe(obj):
    try:
        return json.loads(json.dumps(obj, default=repr))
    except Exception:
        return repr(obj)


# --------------------------------------------------------------------------------------
# fuzzy matching for search_reminder(content=...)
# --------------------------------------------------------------------------------------

_STOPWORDS = {
    "a", "an", "the", "to", "for", "of", "on", "at", "in", "my", "me", "i", "and", "or",
    "about", "with", "reminder", "reminders", "remind", "todo", "this", "that", "is", "it",
}


def _norm_text(s: str) -> str:
    s = s.lower().replace("’", "").replace("'", "")
    return " ".join(re.sub(r"[^a-z0-9]+", " ", s).split())


def _token_match(q: str, c: str) -> bool:
    if q == c:
        return True
    if len(q) <= 2 or len(c) <= 2:
        return False
    if c.startswith(q) or (len(c) >= 4 and q.startswith(c)):
        return True
    return difflib.SequenceMatcher(None, q, c).ratio() >= 0.8


def fuzzy_match(query: str, content: str) -> bool:
    """Every meaningful query word must (fuzzily) occur in the content.

    Words are compared case/punctuation-insensitively; a query word matches a content word if
    equal, a prefix of it (>= 3 chars), or similar (difflib ratio >= 0.8).  Stop words and
    single letters are ignored; a query made only of those falls back to a substring test.
    """
    q = _norm_text(query)
    c = _norm_text(content)
    qtoks = [t for t in q.split() if t not in _STOPWORDS and len(t) > 1]
    if not qtoks:
        return q in c
    ctoks = c.split()
    return all(any(_token_match(t, ct) for ct in ctoks) for t in qtoks)


# --------------------------------------------------------------------------------------
# environment
# --------------------------------------------------------------------------------------


def _pre_states_dir() -> str:
    return os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES


def _task_index(pre_dir: str) -> dict:
    idx_path = os.path.join(os.path.dirname(os.path.normpath(pre_dir)), "pre_state_index.json")
    try:
        with open(idx_path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        if isinstance(data, dict) and data:
            return data
    except Exception:
        pass
    return dict(TASK_INDEX)


def derive_now(state) -> float:
    """Device clock: an explicit clock field in the state if any, else DEFAULT_NOW."""
    keys = ("now", "NOW", "current_timestamp", "current_time", "now_timestamp", "clock")

    def num(v):
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            return None
        return float(v) if math.isfinite(v) else None

    if isinstance(state, dict):
        for k in keys:
            if num(state.get(k)) is not None:
                return num(state.get(k))
        for sec in ("SANDBOX", "SETTING"):
            v = state.get(sec)
            for d in (v if isinstance(v, list) else [v]):
                if isinstance(d, dict):
                    for k in keys:
                        if num(d.get(k)) is not None:
                            return num(d.get(k))
    return DEFAULT_NOW


class Env:
    def __init__(self):
        self._state = None
        self._task_id = None
        self._now = DEFAULT_NOW
        self._counter = 0

    # ---------------------------------------------------------------- public API
    def reset(self, task_id: str) -> None:
        pre_dir = _pre_states_dir()
        index = _task_index(pre_dir)
        if task_id not in index:
            raise ValueError(f"unknown task_id {task_id!r}")
        path = os.path.join(pre_dir, os.path.basename(str(index[task_id])))
        with open(path, "r", encoding="utf-8") as fh:
            state = json.load(fh)
        self._state = state
        self._task_id = task_id
        self._now = derive_now(state)
        self._counter = 0
        self._ensure_reminder_section()

    def state(self) -> dict:
        return copy.deepcopy(self._state) if self._state is not None else {}

    def call(self, tool: str, args: dict) -> dict:
        safe_args = _json_safe(args if args is not None else {})
        entry = {"tool": tool if isinstance(tool, str) else _json_safe(tool), "args": safe_args,
                 "ok": False, "result": None, "error": None}
        try:
            if not isinstance(tool, str) or tool not in TOOL_SPECS:
                entry["error"] = f"Unknown tool {tool!r}: not part of this unit's surface"
                return entry
            if args is None:
                args = {}
            if not isinstance(args, dict):
                entry["error"] = f"TypeError: arguments must be a JSON object, got {_type_name(args)}"
                return entry
            if self._state is None:
                entry["error"] = "EnvironmentError: no task loaded; call reset(task_id) first"
                return entry
            clean = _validate(tool, args)
            result = getattr(self, "_t_" + tool)(**clean)
            entry["ok"] = True
            entry["result"] = _json_safe(result)
        except ToolError as e:
            entry["error"] = str(e)
        except Exception as e:  # never crash
            entry["error"] = f"InternalError: {type(e).__name__}: {e}"
        return entry

    # ---------------------------------------------------------------- state helpers
    def _ensure_reminder_section(self):
        rem = self._state.get("REMINDER")
        if not isinstance(rem, dict):
            rem = {}
            self._state["REMINDER"] = rem
        rem.setdefault("columns", list(REMINDER_COLUMNS))
        rem.setdefault("id_anomalies", [])
        rem.setdefault("new", [])
        rem.setdefault("seed", {})
        if not isinstance(rem["seed"], dict):
            rem["seed"] = {}
        if not isinstance(rem["new"], list):
            rem["new"] = []
        if not isinstance(rem["id_anomalies"], list):
            rem["id_anomalies"] = []

    def _rem(self) -> dict:
        return self._state["REMINDER"]

    def _all_rows(self):
        """[(location, key, row_dict_with_id)] for every reminder row."""
        rem = self._rem()
        out = []
        for rid, rec in rem["seed"].items():
            if isinstance(rec, dict):
                row = {"reminder_id": rid}
                row.update({k: v for k, v in rec.items() if k != "reminder_id"})
                out.append(("seed", rid, row))
        for sec in ("new", "id_anomalies"):
            for i, rec in enumerate(rem[sec]):
                if isinstance(rec, dict) and isinstance(rec.get("reminder_id"), str):
                    out.append((sec, i, dict(rec)))
        return out

    def _public(self, row: dict) -> dict:
        return {c: row.get(c) for c in REMINDER_COLUMNS}

    def _new_id(self) -> str:
        existing = {r[2]["reminder_id"] for r in self._all_rows()}
        while True:
            self._counter += 1
            digest = hashlib.sha256(f"{self._task_id}|reminder|{self._counter}".encode()).digest()
            rid = str(uuid.UUID(bytes=digest[:16], version=4))
            if rid not in existing:
                return rid

    def _find(self, reminder_id: str):
        return [r for r in self._all_rows() if r[2]["reminder_id"] == reminder_id]

    def _write_row(self, where, key, row):
        rem = self._rem()
        if where == "seed":
            rec = rem["seed"][key]
            for c in REMINDER_COLUMNS[1:]:
                rec[c] = row[c]
        else:
            rem[where][key].update({c: row[c] for c in REMINDER_COLUMNS})

    # ---------------------------------------------------------------- tools
    def _t_get_current_timestamp(self):
        return float(self._now)

    def _t_get_current_location(self):
        setting = self._state.get("SETTING")
        s = setting[0] if isinstance(setting, list) and setting else setting
        if not isinstance(s, dict):
            raise ToolError("NoDataError: device settings are unavailable")
        if not s.get("location_service"):
            raise ToolError(
                "PermissionError: location service is turned off; current location cannot be accessed"
            )
        lat, lon = s.get("latitude"), s.get("longitude")
        if lat is None or lon is None:
            raise ToolError("NoDataError: current location is unavailable")
        return {"latitude": lat, "longitude": lon}

    def _t_timestamp_to_datetime_info(self, timestamp):
        _check_ts_range("timestamp", timestamp)
        d = ts_to_local(timestamp)
        return {
            "year": d.year, "month": d.month, "day": d.day,
            "hour": d.hour, "minute": d.minute, "second": d.second,
            "isoweekday": d.isoweekday(),
        }

    def _t_datetime_info_to_timestamp(self, year, month, day, hour, minute, second):
        try:
            local = _dt.datetime(year, month, day, hour, minute, second)
        except (ValueError, OverflowError) as e:
            raise ToolError(f"ValueError: invalid date/time: {e}")
        ts = local_to_ts(local)
        _check_ts_range("result", ts)
        return float(ts)

    def _t_shift_timestamp(self, timestamp, weeks, days, hours, minutes, seconds):
        _check_ts_range("timestamp", timestamp)
        try:
            ts = timestamp
            if weeks or days:  # calendar days: keep local wall-clock time across DST changes
                local = ts_to_local(ts) + _dt.timedelta(weeks=weeks, days=days)
                ts = local_to_ts(local)
            ts = ts + hours * 3600 + minutes * 60 + seconds
        except (OverflowError, ValueError) as e:
            raise ToolError(f"ValueError: shift out of range: {e}")
        if not math.isfinite(ts):
            raise ToolError("ValueError: shift out of range")
        _check_ts_range("result", ts)
        return float(round(ts, 6))

    def _t_add_reminder(self, content, reminder_timestamp, latitude, longitude):
        if not content.strip():
            raise ToolError("ValueError: content must be a non-empty string")
        _check_ts_range("reminder_timestamp", reminder_timestamp)
        if (latitude is None) != (longitude is None):
            raise ToolError("ValueError: latitude and longitude must be provided together")
        _check_lat_lon(latitude, longitude)
        rid = self._new_id()
        self._rem()["new"].append({
            "reminder_id": rid,
            "content": content,
            "creation_timestamp": float(self._now),
            "reminder_timestamp": float(reminder_timestamp),
            "latitude": latitude,
            "longitude": longitude,
        })
        return rid

    def _t_modify_reminder(self, reminder_id, content, reminder_timestamp, latitude, longitude):
        updates = {k: v for k, v in (("content", content), ("reminder_timestamp", reminder_timestamp),
                                     ("latitude", latitude), ("longitude", longitude))
                   if v is not NOT_GIVEN}
        if not updates:
            raise ToolError("ValueError: no field to modify was given (content, reminder_timestamp, "
                            "latitude, longitude are all missing)")
        if "content" in updates and not updates["content"].strip():
            raise ToolError("ValueError: content must be a non-empty string")
        if "reminder_timestamp" in updates:
            _check_ts_range("reminder_timestamp", updates["reminder_timestamp"])
        _check_lat_lon(updates.get("latitude"), updates.get("longitude"))
        matches = self._find(reminder_id)
        if not matches:
            raise ToolError(f"NoDataError: no reminder found with reminder_id {reminder_id!r}")
        if len(matches) > 1:
            raise ToolError(f"DuplicateError: multiple reminders found with reminder_id {reminder_id!r}")
        where, key, row = matches[0]
        new_row = {c: row.get(c) for c in REMINDER_COLUMNS}
        new_row.update(updates)
        if (new_row["latitude"] is None) != (new_row["longitude"] is None):
            raise ToolError("ValueError: after this change the reminder would have only one of "
                            "latitude/longitude; set both (or set both to null to clear the location)")
        new_row["creation_timestamp"] = float(self._now)
        self._write_row(where, key, new_row)
        return reminder_id

    def _t_search_reminder(self, reminder_id, content, creation_timestamp_lowerbound,
                           creation_timestamp_upperbound, reminder_timestamp_lowerbound,
                           reminder_timestamp_upperbound, latitude, longitude):
        crit = [reminder_id, content, creation_timestamp_lowerbound, creation_timestamp_upperbound,
                reminder_timestamp_lowerbound, reminder_timestamp_upperbound, latitude, longitude]
        if all(c is NOT_GIVEN for c in crit):
            raise ToolError("ValueError: at least one search criterion must be provided")

        def num(v):
            return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None

        def in_range(v, lo, hi):
            if lo is NOT_GIVEN and hi is NOT_GIVEN:
                return True
            v = num(v)
            if v is None:
                return False
            if lo is not NOT_GIVEN and v < lo:
                return False
            if hi is not NOT_GIVEN and v > hi:
                return False
            return True

        def coord_eq(v, target):
            if target is NOT_GIVEN:
                return True
            v = num(v)
            return v is not None and abs(v - target) <= 1e-9

        results = []
        for _, _, row in self._all_rows():
            if reminder_id is not NOT_GIVEN and row.get("reminder_id") != reminder_id:
                continue
            if content is not NOT_GIVEN and not fuzzy_match(content, str(row.get("content") or "")):
                continue
            if not in_range(row.get("creation_timestamp"), creation_timestamp_lowerbound,
                            creation_timestamp_upperbound):
                continue
            if not in_range(row.get("reminder_timestamp"), reminder_timestamp_lowerbound,
                            reminder_timestamp_upperbound):
                continue
            if not coord_eq(row.get("latitude"), latitude) or not coord_eq(row.get("longitude"), longitude):
                continue
            results.append(self._public(row))

        def key(r):
            t = num(r.get("reminder_timestamp"))
            return (t if t is not None else float("inf"), str(r.get("reminder_id")))

        results.sort(key=key)
        return results

    def _t_remove_reminder(self, reminder_id):
        matches = self._find(reminder_id)
        if not matches:
            raise ToolError(f"NoDataError: no reminder found with reminder_id {reminder_id!r}")
        rem = self._rem()
        rem["seed"].pop(reminder_id, None)
        for sec in ("new", "id_anomalies"):
            rem[sec] = [r for r in rem[sec]
                        if not (isinstance(r, dict) and r.get("reminder_id") == reminder_id)]
        return reminder_id
