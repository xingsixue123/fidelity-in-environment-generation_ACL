"""Simulated phone with a reminder app plus date/time and location utilities.

Python standard library only, deterministic: the device clock is frozen at
NOW (Fri 2026-05-15 09:30:00 PDT, America/Los_Angeles) and generated ids are
derived from the task id and a per-episode counter.

    env = Env()
    env.reset("t01_add_passport_date")
    entry = env.call("get_current_timestamp", {})
    # {"tool": ..., "args": ..., "ok": True, "result": 1778862600.0, "error": None}
    env.state()   # same structure as the pre-state files
"""

from __future__ import annotations

import copy
import hashlib
import json
import math
import os
import re
from datetime import date, datetime, timedelta
from difflib import SequenceMatcher

# --------------------------------------------------------------------------
# constants
# --------------------------------------------------------------------------

NOW = 1778862600.0  # frozen device clock (owner answer 2)

DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)

# Copy of spec/pre_state_index.json (used when the index file is not found).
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
_ROW_FIELDS = ["content", "creation_timestamp", "latitude", "longitude", "reminder_timestamp"]

# Supported POSIX range: 0001-01-02 .. 9999-12-30 (keeps datetime arithmetic safe).
MIN_TS = -62135510400.0
MAX_TS = 253402214400.0

# --------------------------------------------------------------------------
# America/Los_Angeles time zone (no tz database access needed)
# --------------------------------------------------------------------------

_EPOCH = datetime(1970, 1, 1)


def _nth_sunday(year: int, month: int, n: int) -> date:
    d = date(year, month, 1)
    first = d + timedelta(days=(6 - d.weekday()) % 7)
    return first + timedelta(days=7 * (n - 1))


def _last_sunday(year: int, month: int) -> date:
    d = date(year + (month == 12), month % 12 + 1, 1) - timedelta(days=1)
    return d - timedelta(days=(d.weekday() + 1) % 7)


def _dst_window_utc(year: int):
    """(start, end) of daylight time in naive UTC for a given year."""
    if year >= 2007:
        start, end = _nth_sunday(year, 3, 2), _nth_sunday(year, 11, 1)
    else:  # 1987-2006 US rule, also used (approximately) for earlier years
        start, end = _nth_sunday(year, 4, 1), _last_sunday(year, 10)
    # 02:00 PST == 10:00 UTC ; 02:00 PDT == 09:00 UTC
    return (datetime(start.year, start.month, start.day, 10),
            datetime(end.year, end.month, end.day, 9))


def _utc_offset_hours(utc_naive: datetime) -> int:
    start, end = _dst_window_utc(utc_naive.year)
    return -7 if start <= utc_naive < end else -8


def ts_to_local(ts: float) -> datetime:
    """POSIX timestamp -> naive local (America/Los_Angeles) datetime."""
    utc = _EPOCH + timedelta(seconds=ts)
    return utc + timedelta(hours=_utc_offset_hours(utc))


def local_to_ts(local: datetime) -> float:
    """Naive local datetime -> POSIX timestamp.

    Ambiguous times (fall back) resolve to the first occurrence (PDT);
    non-existent times (spring forward gap) are read with the standard offset.
    """
    valid = []
    for off in (-7, -8):
        utc = local - timedelta(hours=off)
        if _utc_offset_hours(utc) == off:
            valid.append(utc)
    utc = valid[0] if valid else local + timedelta(hours=8)
    return (utc - _EPOCH).total_seconds()


# --------------------------------------------------------------------------
# argument validation
# --------------------------------------------------------------------------


class ToolError(Exception):
    def __init__(self, kind: str, message: str):
        super().__init__(message)
        self.kind = kind
        self.message = message

    def __str__(self) -> str:
        return f"{self.kind}: {self.message}"


class _NotGiven:
    def __repr__(self) -> str:
        return "NOT_GIVEN"


NOT_GIVEN = _NotGiven()

# kinds: "str", "float", "int", "opt_float" (float or None),
#        "ng_str", "ng_float", "ng_opt_float" (may be omitted / NOT_GIVEN)
_F = "float"
TOOL_PARAMS = {
    "add_reminder": [
        ("content", "str", True, None),
        ("reminder_timestamp", "float", True, None),
        ("latitude", "opt_float", False, None),
        ("longitude", "opt_float", False, None),
    ],
    "modify_reminder": [
        ("reminder_id", "str", True, None),
        ("content", "ng_str", False, NOT_GIVEN),
        ("reminder_timestamp", "ng_float", False, NOT_GIVEN),
        ("latitude", "ng_opt_float", False, NOT_GIVEN),
        ("longitude", "ng_opt_float", False, NOT_GIVEN),
    ],
    "search_reminder": [
        ("reminder_id", "ng_str", False, NOT_GIVEN),
        ("content", "ng_str", False, NOT_GIVEN),
        ("creation_timestamp_lowerbound", "ng_float", False, NOT_GIVEN),
        ("creation_timestamp_upperbound", "ng_float", False, NOT_GIVEN),
        ("reminder_timestamp_lowerbound", "ng_float", False, NOT_GIVEN),
        ("reminder_timestamp_upperbound", "ng_float", False, NOT_GIVEN),
        ("latitude", "ng_float", False, NOT_GIVEN),
        ("longitude", "ng_float", False, NOT_GIVEN),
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
    if isinstance(v, bool):
        return "boolean"
    if isinstance(v, int):
        return "integer"
    if isinstance(v, float):
        return "number"
    if isinstance(v, str):
        return "string"
    if isinstance(v, (list, tuple)):
        return "array"
    if isinstance(v, dict):
        return "object"
    return type(v).__name__


def _coerce(tool: str, name: str, kind: str, value):
    if kind.startswith("ng_"):
        if isinstance(value, str) and value.strip().upper() == "NOT_GIVEN":
            return NOT_GIVEN
        kind = kind[3:]
    if kind == "str":
        if not isinstance(value, str):
            raise ToolError("TypeError", f"argument '{name}' of {tool} must be a string, got {_type_name(value)}")
        return value
    if kind in ("float", "opt_float"):
        if value is None and kind == "opt_float":
            return None
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            expect = "a number or null" if kind == "opt_float" else "a number"
            raise ToolError("TypeError", f"argument '{name}' of {tool} must be {expect}, got {_type_name(value)}")
        try:
            v = float(value)
        except (OverflowError, ValueError):
            raise ToolError("ValueError", f"argument '{name}' of {tool} is out of range")
        if not math.isfinite(v):
            raise ToolError("ValueError", f"argument '{name}' of {tool} must be a finite number")
        return v
    if kind == "int":
        if isinstance(value, bool) or not isinstance(value, int):
            raise ToolError("TypeError", f"argument '{name}' of {tool} must be an integer, got {_type_name(value)}")
        return value
    raise ToolError("TypeError", f"unsupported parameter kind for '{name}'")  # pragma: no cover


def _validate(tool: str, args: dict) -> dict:
    spec = TOOL_PARAMS[tool]
    known = {p[0] for p in spec}
    unknown = sorted(str(k) for k in args if k not in known)
    if unknown:
        allowed = ", ".join(p[0] for p in spec) or "none"
        raise ToolError("TypeError", f"{tool} got unexpected argument(s): {', '.join(unknown)} (allowed: {allowed})")
    out = {}
    for name, kind, required, default in spec:
        if name not in args:
            if required:
                raise ToolError("TypeError", f"{tool} missing required argument '{name}'")
            out[name] = default
            continue
        out[name] = _coerce(tool, name, kind, args[name])
    return out


def _check_ts(name: str, ts: float) -> None:
    if not (MIN_TS <= ts <= MAX_TS):
        raise ToolError("ValueError", f"'{name}' {ts!r} is outside the supported range of POSIX timestamps")


def _check_lat(name: str, v) -> None:
    if v is not None and not (-90.0 <= v <= 90.0):
        raise ToolError("ValueError", f"'{name}' must be between -90 and 90, got {v!r}")


def _check_lon(name: str, v) -> None:
    if v is not None and not (-180.0 <= v <= 180.0):
        raise ToolError("ValueError", f"'{name}' must be between -180 and 180, got {v!r}")


# --------------------------------------------------------------------------
# fuzzy content matching for search_reminder
# --------------------------------------------------------------------------

_STOPWORDS = {
    "a", "an", "the", "my", "to", "for", "of", "on", "at", "in", "about", "and",
    "or", "with", "reminder", "reminders", "remind", "me", "i", "s", "is", "it",
    "this", "that", "re", "regarding",
}


def _norm_text(s: str) -> str:
    s = s.replace("’", "'").replace("‘", "'").lower()
    s = re.sub(r"'s\b", "", s)
    return " ".join(re.findall(r"\w+", s))


def _token_match(q: str, c: str) -> bool:
    if q == c:
        return True
    if len(q) <= 2:
        return False
    if c.startswith(q):
        return True
    if len(q) >= 4 and len(c) >= 4 and q.startswith(c):
        return True
    if len(q) >= 4 and SequenceMatcher(None, q, c).ratio() >= 0.8:
        return True
    return False


def fuzzy_match(query: str, content: str) -> bool:
    """Case-insensitive fuzzy match of a search string against reminder content.

    Matches when the normalised query occurs in the content at a word start,
    or when every non-stopword query token matches some content token exactly,
    as a prefix, or with a similarity ratio >= 0.8 (typos).
    """
    q = _norm_text(query)
    c = _norm_text(content)
    if not q:
        return False
    if re.search(r"(?<!\w)" + re.escape(q), c):
        return True
    q_tokens = q.split()
    c_tokens = c.split()
    significant = [t for t in q_tokens if t not in _STOPWORDS] or q_tokens
    return all(any(_token_match(t, ct) for ct in c_tokens) for t in significant)


# --------------------------------------------------------------------------
# environment
# --------------------------------------------------------------------------


def _json_safe(value):
    try:
        return json.loads(json.dumps(value, allow_nan=False))
    except Exception:
        try:
            return json.loads(json.dumps(value, default=repr, allow_nan=False))
        except Exception:
            return repr(value)


class Env:
    def __init__(self) -> None:
        self._task_id = None
        self._pre = None  # deep copy of the loaded pre-state
        self._rows = []  # list of reminder rows incl. reminder_id, in database order
        self._seed_order = []  # seed ids in pre-state order
        self._seed_ids = set()
        self._counter = 0

    # ------------------------------------------------------------ loading
    @staticmethod
    def _pre_states_dir() -> str:
        return os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES

    @classmethod
    def _task_index(cls) -> dict:
        index_path = os.path.join(os.path.dirname(os.path.abspath(cls._pre_states_dir())), "pre_state_index.json")
        try:
            with open(index_path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            if isinstance(data, dict) and data:
                return {str(k): str(v) for k, v in data.items()}
        except Exception:
            pass
        return dict(TASK_INDEX)

    def reset(self, task_id: str) -> None:
        index = self._task_index()
        if not isinstance(task_id, str) or task_id not in index:
            raise ValueError(f"unknown task id {task_id!r}")
        path = os.path.join(self._pre_states_dir(), os.path.basename(index[task_id]))
        with open(path, "r", encoding="utf-8") as fh:
            pre = json.load(fh)
        self._task_id = task_id
        self._pre = copy.deepcopy(pre)
        self._counter = 0
        rem = pre.get("REMINDER", {}) or {}
        seed = rem.get("seed", {}) or {}
        self._seed_order = list(seed.keys())
        self._seed_ids = set(self._seed_order)
        self._rows = []
        for rid, row in seed.items():
            r = {"reminder_id": rid}
            r.update(copy.deepcopy(row))
            self._rows.append(r)
        for row in rem.get("new", []) or []:  # empty in every shipped pre-state
            r = {"reminder_id": self._new_id()}
            r.update({k: v for k, v in copy.deepcopy(row).items() if k != "reminder_id"})
            self._rows.append(r)

    def _new_id(self) -> str:
        existing = {r["reminder_id"] for r in self._rows} | self._seed_ids
        while True:
            self._counter += 1
            h = bytearray(hashlib.sha256(f"{self._task_id}:{self._counter}".encode()).digest()[:16])
            h[6] = (h[6] & 0x0F) | 0x40  # version 4 layout
            h[8] = (h[8] & 0x3F) | 0x80  # RFC 4122 variant
            x = h.hex()
            rid = f"{x[:8]}-{x[8:12]}-{x[12:16]}-{x[16:20]}-{x[20:]}"
            if rid not in existing:
                return rid

    # ------------------------------------------------------------ state
    def state(self) -> dict:
        if self._pre is None:
            return {}
        out = copy.deepcopy(self._pre)
        rem = out.setdefault("REMINDER", {})
        rem.setdefault("columns", list(REMINDER_COLUMNS))
        anomalies = list(rem.get("id_anomalies") or [])
        counts = {}
        for r in self._rows:
            counts[r["reminder_id"]] = counts.get(r["reminder_id"], 0) + 1
        for rid, n in counts.items():
            if n > 1 and rid not in anomalies:
                anomalies.append(rid)
        seed = {}
        new = []
        by_id = {}
        for r in self._rows:
            by_id.setdefault(r["reminder_id"], r)
        for rid in self._seed_order:
            if rid in by_id:
                seed[rid] = self._public_row(by_id[rid], with_id=False)
        for r in self._rows:
            if r["reminder_id"] not in self._seed_ids:
                new.append(self._public_row(r, with_id=False))
        rem["id_anomalies"] = anomalies
        rem["new"] = new
        rem["seed"] = seed
        return out

    @staticmethod
    def _public_row(r: dict, with_id: bool) -> dict:
        if with_id:
            return {k: copy.deepcopy(r.get(k)) for k in REMINDER_COLUMNS}
        return {k: copy.deepcopy(r.get(k)) for k in _ROW_FIELDS}

    # ------------------------------------------------------------ dispatch
    def call(self, tool: str, args: dict) -> dict:
        entry = {"tool": tool if isinstance(tool, str) else _json_safe(tool),
                 "args": _json_safe(args) if args is not None else {},
                 "ok": False, "result": None, "error": None}
        try:
            if not isinstance(tool, str) or tool not in TOOL_PARAMS:
                raise ToolError("Unknown tool", f"{tool!r}: not part of this unit's surface")
            if args is None:
                args = {}
            if not isinstance(args, dict):
                raise ToolError("TypeError", f"arguments for {tool} must be a JSON object, got {_type_name(args)}")
            if self._pre is None:
                raise ToolError("RuntimeError", "environment has not been reset to a task")
            kwargs = _validate(tool, args)
            result = getattr(self, "_t_" + tool)(**kwargs)
            entry["result"] = _json_safe(result)
            entry["ok"] = True
        except ToolError as e:
            if e.kind == "Unknown tool":
                entry["error"] = f"Unknown tool {tool!r}: not part of this unit's surface"
            else:
                entry["error"] = str(e)
        except Exception as e:  # never crash
            entry["error"] = f"{type(e).__name__}: {e}"
        return entry

    # ------------------------------------------------------------ helpers
    def _find(self, rid: str):
        return [r for r in self._rows if r["reminder_id"] == rid]

    # ------------------------------------------------------------ tools
    def _t_add_reminder(self, content, reminder_timestamp, latitude, longitude):
        if not content.strip():
            raise ToolError("ValueError", "content must not be empty")
        _check_ts("reminder_timestamp", reminder_timestamp)
        _check_lat("latitude", latitude)
        _check_lon("longitude", longitude)
        if (latitude is None) != (longitude is None):
            raise ToolError("ValueError", "latitude and longitude must be given together (or both omitted)")
        rid = self._new_id()
        self._rows.append({
            "reminder_id": rid,
            "content": content,
            "creation_timestamp": NOW,
            "reminder_timestamp": float(reminder_timestamp),
            "latitude": latitude,
            "longitude": longitude,
        })
        return rid

    def _t_modify_reminder(self, reminder_id, content, reminder_timestamp, latitude, longitude):
        if all(v is NOT_GIVEN for v in (content, reminder_timestamp, latitude, longitude)):
            raise ToolError("ValueError", "no new value given: provide at least one of content, "
                                          "reminder_timestamp, latitude, longitude")
        rows = self._find(reminder_id)
        if not rows:
            raise ToolError("NoDataError", f"no reminder found with reminder_id {reminder_id!r}")
        if len(rows) > 1:
            raise ToolError("DuplicateError", f"multiple reminders found with reminder_id {reminder_id!r}")
        row = rows[0]
        if content is not NOT_GIVEN and not content.strip():
            raise ToolError("ValueError", "content must not be empty")
        if reminder_timestamp is not NOT_GIVEN:
            _check_ts("reminder_timestamp", reminder_timestamp)
        if latitude is not NOT_GIVEN:
            _check_lat("latitude", latitude)
        if longitude is not NOT_GIVEN:
            _check_lon("longitude", longitude)
        new_lat = row.get("latitude") if latitude is NOT_GIVEN else latitude
        new_lon = row.get("longitude") if longitude is NOT_GIVEN else longitude
        if (new_lat is None) != (new_lon is None):
            raise ToolError("ValueError", "latitude and longitude must both be set or both be null")
        if content is not NOT_GIVEN:
            row["content"] = content
        if reminder_timestamp is not NOT_GIVEN:
            row["reminder_timestamp"] = float(reminder_timestamp)
        row["latitude"] = new_lat
        row["longitude"] = new_lon
        row["creation_timestamp"] = NOW
        return self._public_row(row, with_id=True)

    def _t_search_reminder(self, reminder_id, content, creation_timestamp_lowerbound,
                           creation_timestamp_upperbound, reminder_timestamp_lowerbound,
                           reminder_timestamp_upperbound, latitude, longitude):
        crit = (reminder_id, content, creation_timestamp_lowerbound, creation_timestamp_upperbound,
                reminder_timestamp_lowerbound, reminder_timestamp_upperbound, latitude, longitude)
        if all(v is NOT_GIVEN for v in crit):
            raise ToolError("ValueError", "no search criteria given: provide at least one argument")
        if content is not NOT_GIVEN and not _norm_text(content):
            raise ToolError("ValueError", "content search string must contain letters or digits")
        out = []
        for r in self._rows:
            if reminder_id is not NOT_GIVEN and r["reminder_id"] != reminder_id:
                continue
            if content is not NOT_GIVEN and not fuzzy_match(content, str(r.get("content", ""))):
                continue
            ct = r.get("creation_timestamp")
            rt = r.get("reminder_timestamp")
            if creation_timestamp_lowerbound is not NOT_GIVEN and not (ct is not None and ct >= creation_timestamp_lowerbound):
                continue
            if creation_timestamp_upperbound is not NOT_GIVEN and not (ct is not None and ct <= creation_timestamp_upperbound):
                continue
            if reminder_timestamp_lowerbound is not NOT_GIVEN and not (rt is not None and rt >= reminder_timestamp_lowerbound):
                continue
            if reminder_timestamp_upperbound is not NOT_GIVEN and not (rt is not None and rt <= reminder_timestamp_upperbound):
                continue
            if latitude is not NOT_GIVEN and r.get("latitude") != latitude:
                continue
            if longitude is not NOT_GIVEN and r.get("longitude") != longitude:
                continue
            out.append(self._public_row(r, with_id=True))
        return out

    def _t_remove_reminder(self, reminder_id):
        rows = self._find(reminder_id)
        if not rows:
            raise ToolError("NoDataError", f"no reminder found with reminder_id {reminder_id!r}")
        if len(rows) > 1:
            raise ToolError("DuplicateError", f"multiple reminders found with reminder_id {reminder_id!r}")
        self._rows = [r for r in self._rows if r is not rows[0]]
        return reminder_id

    def _t_get_current_timestamp(self):
        return NOW

    def _t_timestamp_to_datetime_info(self, timestamp):
        _check_ts("timestamp", timestamp)
        d = ts_to_local(timestamp)
        return {"year": d.year, "month": d.month, "day": d.day, "hour": d.hour,
                "minute": d.minute, "second": d.second, "isoweekday": d.isoweekday()}

    def _t_datetime_info_to_timestamp(self, year, month, day, hour, minute, second):
        try:
            local = datetime(year, month, day, hour, minute, second)
        except (ValueError, OverflowError) as e:
            raise ToolError("ValueError", f"invalid date/time: {e}")
        ts = local_to_ts(local)
        _check_ts("result", ts)
        return float(ts)

    def _t_shift_timestamp(self, timestamp, weeks, days, hours, minutes, seconds):
        # weeks/days move the local calendar date keeping the wall-clock time;
        # hours/minutes/seconds are exact elapsed time.
        _check_ts("timestamp", timestamp)
        try:
            ts = float(timestamp)
            if weeks or days:
                ts = local_to_ts(ts_to_local(ts) + timedelta(weeks=weeks, days=days))
            ts = ts + float(hours) * 3600.0 + float(minutes) * 60.0 + float(seconds)
        except (OverflowError, ValueError):
            raise ToolError("ValueError", "shifted timestamp is outside the supported range")
        if not math.isfinite(ts):
            raise ToolError("ValueError", "shifted timestamp is outside the supported range")
        _check_ts("result", ts)
        return float(ts)

    def _t_get_current_location(self):
        settings = (self._pre or {}).get("SETTING") or []
        s = settings[0] if settings and isinstance(settings[0], dict) else None
        if s is None:
            raise ToolError("NoDataError", "no device settings found")
        if not s.get("location_service"):
            raise ToolError("PermissionError", "location service is turned off; cannot access current location")
        lat, lon = s.get("latitude"), s.get("longitude")
        if lat is None or lon is None:
            raise ToolError("NoDataError", "current location is not available")
        return {"latitude": float(lat), "longitude": float(lon)}
