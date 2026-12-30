"""Simulated phone environment: a reminder app plus date/time and location utilities.

Usage:
    env = Env()
    env.reset("t01_add_passport_date")
    env.call("get_current_timestamp", {})      # -> {"tool", "args", "ok", "result", "error"}
    env.state()                                 # full JSON state (same layout as the pre-state files)

Python 3.12 standard library only.  Deterministic: the device clock is frozen at
NOW_TS (Fri 2026-05-15 09:30:00 PDT), reminder ids are derived from a counter, and
time-zone conversion uses built-in US Pacific DST rules (no tz database files).
"""

from __future__ import annotations

import copy
import hashlib
import json
import math
import os
import re
import uuid
from datetime import datetime, timedelta
from difflib import SequenceMatcher

# --------------------------------------------------------------------------------------
# Constants
# --------------------------------------------------------------------------------------

NOW_TS = 1778862600.0  # Fri 2026-05-15 09:30:00 America/Los_Angeles (PDT), frozen
DEFAULT_PRE_STATES = (
    "<data>/pre_states"
)
REMINDER_COLUMNS = [
    "reminder_id",
    "content",
    "creation_timestamp",
    "reminder_timestamp",
    "latitude",
    "longitude",
]

# Copy of spec/pre_state_index.json (used when the index file cannot be found).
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

# --------------------------------------------------------------------------------------
# America/Los_Angeles conversion (built-in US DST rules, no tz database needed)
# --------------------------------------------------------------------------------------

_EPOCH = datetime(1970, 1, 1)
_PST = timedelta(hours=-8)
_PDT = timedelta(hours=-7)


def _nth_sunday(year: int, month: int, n: int) -> datetime:
    """n-th Sunday (n >= 1) of a month, or the last Sunday when n == -1 (naive date)."""
    if n > 0:
        d = datetime(year, month, 1)
        d += timedelta(days=(6 - d.weekday()) % 7)
        return d + timedelta(weeks=n - 1)
    nxt = datetime(year + (month == 12), month % 12 + 1, 1)
    d = nxt - timedelta(days=1)
    return d - timedelta(days=(d.weekday() - 6) % 7)


def _dst_bounds_utc(year: int):
    """(start, end) of daylight time in naive UTC for the given year."""
    if year >= 2007:
        start = _nth_sunday(year, 3, 2)
        end = _nth_sunday(year, 11, 1)
    elif year >= 1987:
        start = _nth_sunday(year, 4, 1)
        end = _nth_sunday(year, 10, -1)
    else:
        start = _nth_sunday(year, 4, -1)
        end = _nth_sunday(year, 10, -1)
    # 02:00 local standard time -> 10:00 UTC; 02:00 local daylight time -> 09:00 UTC
    return start + timedelta(hours=10), end + timedelta(hours=9)


def _utc_offset(utc_naive: datetime) -> timedelta:
    start, end = _dst_bounds_utc(utc_naive.year)
    return _PDT if start <= utc_naive < end else _PST


def ts_to_local(ts: float) -> datetime:
    """POSIX timestamp -> naive local (America/Los_Angeles) datetime."""
    utc = _EPOCH + timedelta(seconds=ts)
    return utc + _utc_offset(utc)


def local_to_ts(local: datetime) -> float:
    """Naive local datetime -> POSIX timestamp (fold=0 semantics for gaps/overlaps)."""
    candidates = []
    for off in (_PDT, _PST):
        utc = local - off
        if _utc_offset(utc) == off:
            candidates.append(utc)
    if candidates:
        utc = min(candidates)  # ambiguous wall time -> first occurrence
    else:
        utc = local - _PST  # non-existent wall time -> interpret with the pre-transition offset
    return (utc - _EPOCH).total_seconds()


# --------------------------------------------------------------------------------------
# Argument validation
# --------------------------------------------------------------------------------------


class ToolError(Exception):
    def __init__(self, kind: str, message: str):
        super().__init__(message)
        self.kind = kind
        self.message = message

    def __str__(self) -> str:
        return f"{self.kind}: {self.message}"


_REQUIRED = object()
NOT_GIVEN = object()

# param name -> (type, default); type in {"str", "float", "opt_float", "int"}
_SCHEMAS = {
    "add_reminder": {
        "content": ("str", _REQUIRED),
        "reminder_timestamp": ("float", _REQUIRED),
        "latitude": ("opt_float", None),
        "longitude": ("opt_float", None),
    },
    "modify_reminder": {
        "reminder_id": ("str", _REQUIRED),
        "content": ("str", NOT_GIVEN),
        "reminder_timestamp": ("float", NOT_GIVEN),
        "latitude": ("opt_float", NOT_GIVEN),
        "longitude": ("opt_float", NOT_GIVEN),
    },
    "search_reminder": {
        "reminder_id": ("str", NOT_GIVEN),
        "content": ("str", NOT_GIVEN),
        "creation_timestamp_lowerbound": ("float", NOT_GIVEN),
        "creation_timestamp_upperbound": ("float", NOT_GIVEN),
        "reminder_timestamp_lowerbound": ("float", NOT_GIVEN),
        "reminder_timestamp_upperbound": ("float", NOT_GIVEN),
        "latitude": ("float", NOT_GIVEN),
        "longitude": ("float", NOT_GIVEN),
    },
    "remove_reminder": {
        "reminder_id": ("str", _REQUIRED),
    },
    "get_current_timestamp": {},
    "timestamp_to_datetime_info": {
        "timestamp": ("float", _REQUIRED),
    },
    "datetime_info_to_timestamp": {
        "year": ("int", _REQUIRED),
        "month": ("int", _REQUIRED),
        "day": ("int", _REQUIRED),
        "hour": ("int", _REQUIRED),
        "minute": ("int", _REQUIRED),
        "second": ("int", _REQUIRED),
    },
    "shift_timestamp": {
        "timestamp": ("float", _REQUIRED),
        "weeks": ("int", 0),
        "days": ("int", 0),
        "hours": ("int", 0),
        "minutes": ("int", 0),
        "seconds": ("int", 0),
    },
    "get_current_location": {},
}

_TYPE_NAMES = {"str": "a string", "float": "a number", "opt_float": "a number or null", "int": "an integer"}


def _coerce(tool: str, name: str, typ: str, value):
    if typ == "str":
        if isinstance(value, str):
            return value
    elif typ in ("float", "opt_float"):
        if typ == "opt_float" and value is None:
            return None
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            f = float(value)
            if not math.isfinite(f):
                raise ToolError("ValueError", f"{tool}: argument '{name}' must be a finite number")
            return f
    elif typ == "int":
        if isinstance(value, int) and not isinstance(value, bool):
            return value
        if isinstance(value, float) and math.isfinite(value) and value == int(value):
            return int(value)
    raise ToolError(
        "TypeError",
        f"{tool}: argument '{name}' must be {_TYPE_NAMES[typ]}, got {type(value).__name__} {value!r}"[:300],
    )


def _bind(tool: str, args: dict) -> dict:
    schema = _SCHEMAS[tool]
    unknown = [k for k in args if k not in schema]
    if unknown:
        raise ToolError(
            "TypeError",
            f"{tool}: unexpected argument(s) {sorted(map(str, unknown))}; allowed: {sorted(schema)}",
        )
    bound = {}
    for name, (typ, default) in schema.items():
        if name not in args:
            if default is _REQUIRED:
                raise ToolError("TypeError", f"{tool}: missing required argument '{name}'")
            bound[name] = default
            continue
        value = args[name]
        if default is NOT_GIVEN and isinstance(value, str) and value == "NOT_GIVEN":
            bound[name] = NOT_GIVEN  # the literal placeholder shown in the schema means "not given"
            continue
        if value is None and typ != "opt_float":
            if default is _REQUIRED:
                raise ToolError("TypeError", f"{tool}: required argument '{name}' must not be null")
            bound[name] = default  # null for a parameter that cannot be null -> use its default
            continue
        bound[name] = _coerce(tool, name, typ, value)
    return bound


def _check_coords(tool: str, latitude, longitude) -> None:
    if latitude is not None and latitude is not NOT_GIVEN and not -90.0 <= latitude <= 90.0:
        raise ToolError("ValueError", f"{tool}: latitude must be between -90 and 90, got {latitude}")
    if longitude is not None and longitude is not NOT_GIVEN and not -180.0 <= longitude <= 180.0:
        raise ToolError("ValueError", f"{tool}: longitude must be between -180 and 180, got {longitude}")


# --------------------------------------------------------------------------------------
# Fuzzy content matching for search_reminder
# --------------------------------------------------------------------------------------

_STOPWORDS = {
    "a", "an", "the", "to", "for", "of", "my", "me", "i", "on", "at", "in", "and", "or",
    "about", "with", "is", "are", "be", "it", "this", "that", "reminder", "reminders",
    "remind", "todo", "to-do",
}
_TOKEN_RE = re.compile(r"[a-z0-9]+")


def _norm_text(s: str) -> str:
    return " ".join(_TOKEN_RE.findall(s.lower()))


def _token_match(q: str, c: str) -> bool:
    if q == c:
        return True
    if len(q) >= 3 and c.startswith(q):
        return True
    if len(c) >= 4 and q.startswith(c):
        return True
    if len(q) >= 5 and len(c) >= 5 and SequenceMatcher(None, q, c).ratio() >= 0.84:
        return True
    return False


def fuzzy_match(query: str, content: str) -> bool:
    """Case-insensitive fuzzy match: the query is a substring of the content, or at least
    two thirds (rounded up) of its significant words match a content word (prefix / plural /
    small typo); a one- or two-word query therefore needs every word to match."""
    q = _norm_text(query)
    c = _norm_text(content)
    if not q:
        return False
    if q in c:
        return True
    q_tokens = [t for t in q.split() if len(t) > 1 and t not in _STOPWORDS]
    if not q_tokens:
        q_tokens = [t for t in q.split() if len(t) > 1] or q.split()
    c_tokens = c.split()
    hits = sum(1 for qt in q_tokens if any(_token_match(qt, ct) for ct in c_tokens))
    return hits > 0 and hits * 3 >= len(q_tokens) * 2


# --------------------------------------------------------------------------------------
# Pre-state loading
# --------------------------------------------------------------------------------------


def _pre_states_dir() -> str:
    return os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES


def _load_index(pre_dir: str) -> dict:
    for path in (
        os.path.join(os.path.dirname(os.path.abspath(pre_dir)), "pre_state_index.json"),
        os.path.join(pre_dir, "pre_state_index.json"),
    ):
        try:
            with open(path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            if isinstance(data, dict) and data:
                return data
        except (OSError, ValueError):
            continue
    return dict(TASK_INDEX)


# --------------------------------------------------------------------------------------
# Environment
# --------------------------------------------------------------------------------------


class Env:
    """One simulated device.  reset() loads a task's pre-state; call() runs one tool."""

    TOOLS = tuple(_SCHEMAS)

    def __init__(self) -> None:
        self._task_id: str | None = None
        self._base: dict | None = None  # full pre-state (non-reminder sections are never written)
        self._rows: list[dict] = []  # reminder table, each row has all REMINDER_COLUMNS
        self._seed_order: list[str] = []
        self._id_counter = 0
        self._now = NOW_TS

    # ---------------------------------------------------------------- lifecycle
    def reset(self, task_id: str) -> None:
        pre_dir = _pre_states_dir()
        index = _load_index(pre_dir)
        rel = index.get(task_id)
        if rel is None:
            rel = TASK_INDEX.get(task_id)
        if rel is None:
            raise ValueError(f"unknown task id {task_id!r}")
        path = os.path.join(pre_dir, os.path.basename(rel))
        with open(path, "r", encoding="utf-8") as fh:
            pre = json.load(fh)
        self._task_id = task_id
        self._base = pre
        self._id_counter = 0
        self._now = NOW_TS
        rem = pre.get("REMINDER") or {}
        seed = rem.get("seed") or {}
        self._seed_order = list(seed)
        self._rows = []
        for rid, row in seed.items():
            self._rows.append(self._make_row(rid, row))
        for row in rem.get("new") or []:
            self._rows.append(self._make_row(self._new_id(), row))

    @staticmethod
    def _make_row(rid: str, row: dict) -> dict:
        return {
            "reminder_id": rid,
            "content": row.get("content"),
            "creation_timestamp": row.get("creation_timestamp"),
            "reminder_timestamp": row.get("reminder_timestamp"),
            "latitude": row.get("latitude"),
            "longitude": row.get("longitude"),
        }

    def _new_id(self) -> str:
        existing = {r["reminder_id"] for r in self._rows}
        while True:
            self._id_counter += 1
            digest = hashlib.sha256(f"{self._task_id}|reminder|{self._id_counter}".encode()).digest()
            rid = str(uuid.UUID(bytes=digest[:16], version=4))
            if rid not in existing:
                return rid

    # ---------------------------------------------------------------- state
    def state(self) -> dict:
        if self._base is None:
            return {}
        out = {}
        for key, value in self._base.items():
            if key == "REMINDER":
                out[key] = self._reminder_state()
            else:
                out[key] = copy.deepcopy(value)
        if "REMINDER" not in out:
            out["REMINDER"] = self._reminder_state()
        return out

    def _reminder_state(self) -> dict:
        pre_rem = (self._base or {}).get("REMINDER") or {}
        seed_ids = set(self._seed_order)
        counts: dict[str, int] = {}
        for r in self._rows:
            counts[r["reminder_id"]] = counts.get(r["reminder_id"], 0) + 1
        anomalies = copy.deepcopy(pre_rem.get("id_anomalies") or [])
        for rid, n in counts.items():
            if n > 1:
                anomalies.append({"reminder_id": rid, "issue": "duplicate_id", "count": n})

        def strip(r: dict) -> dict:
            return {
                "content": r["content"],
                "creation_timestamp": r["creation_timestamp"],
                "latitude": r["latitude"],
                "longitude": r["longitude"],
                "reminder_timestamp": r["reminder_timestamp"],
            }

        seed = {}
        by_id = {}
        for r in self._rows:
            by_id.setdefault(r["reminder_id"], r)
        for rid in self._seed_order:
            if rid in by_id:
                seed[rid] = strip(by_id[rid])
        new = [strip(r) for r in self._rows if r["reminder_id"] not in seed_ids]
        return {
            "columns": copy.deepcopy(pre_rem.get("columns") or REMINDER_COLUMNS),
            "id_anomalies": anomalies,
            "new": new,
            "seed": seed,
        }

    # ---------------------------------------------------------------- dispatch
    def call(self, tool: str, args: dict) -> dict:
        echo = _json_safe(args)
        try:
            if not isinstance(tool, str) or tool not in _SCHEMAS:
                return _entry(tool if isinstance(tool, str) else _json_safe(tool), echo, False, None,
                              f"Unknown tool '{tool}': not part of this unit's surface")
            if self._base is None:
                return _entry(tool, echo, False, None, "RuntimeError: environment not reset; call reset(task_id) first")
            if args is None:
                args = {}
            if not isinstance(args, dict):
                return _entry(tool, echo, False, None,
                              f"TypeError: {tool}: arguments must be a JSON object, got {type(args).__name__}")
            bound = _bind(tool, args)
            result = getattr(self, "_t_" + tool)(**bound)
            return _entry(tool, echo, True, result, None)
        except ToolError as exc:
            return _entry(tool, echo, False, None, str(exc))
        except Exception as exc:  # never crash
            return _entry(tool if isinstance(tool, str) else str(tool), echo, False, None,
                          f"{type(exc).__name__}: {exc}"[:500])

    # ---------------------------------------------------------------- reminder tools
    def _find(self, tool: str, reminder_id: str) -> dict:
        matches = [r for r in self._rows if r["reminder_id"] == reminder_id]
        if not matches:
            raise ToolError("NoDataError", f"{tool}: no reminder found with reminder_id {reminder_id!r}")
        if len(matches) > 1:
            raise ToolError("DuplicateError", f"{tool}: multiple reminders found with reminder_id {reminder_id!r}")
        return matches[0]

    def _t_add_reminder(self, content, reminder_timestamp, latitude, longitude):
        if not content.strip():
            raise ToolError("ValueError", "add_reminder: content must be a non-empty string")
        _check_coords("add_reminder", latitude, longitude)
        rid = self._new_id()
        self._rows.append({
            "reminder_id": rid,
            "content": content,
            "creation_timestamp": self._now,
            "reminder_timestamp": reminder_timestamp,
            "latitude": latitude,
            "longitude": longitude,
        })
        return rid

    def _t_modify_reminder(self, reminder_id, content, reminder_timestamp, latitude, longitude):
        updates = {
            k: v for k, v in (
                ("content", content),
                ("reminder_timestamp", reminder_timestamp),
                ("latitude", latitude),
                ("longitude", longitude),
            ) if v is not NOT_GIVEN
        }
        if not updates or all(v is None for v in updates.values()):
            raise ToolError(
                "ValueError",
                "modify_reminder: no new information provided (all arguments were None); give at least one "
                "of content, reminder_timestamp, latitude, longitude",
            )
        if "content" in updates and not updates["content"].strip():
            raise ToolError("ValueError", "modify_reminder: content must be a non-empty string")
        _check_coords("modify_reminder", latitude, longitude)
        row = self._find("modify_reminder", reminder_id)
        row.update(updates)
        row["creation_timestamp"] = self._now
        return copy.deepcopy(row)

    def _t_search_reminder(self, reminder_id, content, creation_timestamp_lowerbound,
                           creation_timestamp_upperbound, reminder_timestamp_lowerbound,
                           reminder_timestamp_upperbound, latitude, longitude):
        crit = [reminder_id, content, creation_timestamp_lowerbound, creation_timestamp_upperbound,
                reminder_timestamp_lowerbound, reminder_timestamp_upperbound, latitude, longitude]
        if all(c is NOT_GIVEN for c in crit):
            raise ToolError("ValueError", "search_reminder: no search criteria provided; give at least one argument")
        if content is not NOT_GIVEN and not _norm_text(content):
            raise ToolError("ValueError", "search_reminder: content must contain at least one letter or digit")
        out = []
        for r in self._rows:
            if reminder_id is not NOT_GIVEN and r["reminder_id"] != reminder_id:
                continue
            if content is not NOT_GIVEN and not fuzzy_match(content, r["content"] or ""):
                continue
            ct, rt = r["creation_timestamp"], r["reminder_timestamp"]
            if creation_timestamp_lowerbound is not NOT_GIVEN and not ct >= creation_timestamp_lowerbound:
                continue
            if creation_timestamp_upperbound is not NOT_GIVEN and not ct <= creation_timestamp_upperbound:
                continue
            if reminder_timestamp_lowerbound is not NOT_GIVEN and not rt >= reminder_timestamp_lowerbound:
                continue
            if reminder_timestamp_upperbound is not NOT_GIVEN and not rt <= reminder_timestamp_upperbound:
                continue
            if latitude is not NOT_GIVEN and r["latitude"] != latitude:
                continue
            if longitude is not NOT_GIVEN and r["longitude"] != longitude:
                continue
            out.append(copy.deepcopy(r))
        return out

    def _t_remove_reminder(self, reminder_id):
        row = self._find("remove_reminder", reminder_id)
        self._rows.remove(row)
        return reminder_id

    # ---------------------------------------------------------------- utility tools
    def _t_get_current_timestamp(self):
        return self._now

    def _t_timestamp_to_datetime_info(self, timestamp):
        try:
            d = ts_to_local(timestamp)
        except (OverflowError, ValueError):
            raise ToolError("ValueError", f"timestamp_to_datetime_info: timestamp {timestamp} is out of range")
        return {
            "year": d.year,
            "month": d.month,
            "day": d.day,
            "hour": d.hour,
            "minute": d.minute,
            "second": d.second,
            "isoweekday": d.isoweekday(),
        }

    def _t_datetime_info_to_timestamp(self, year, month, day, hour, minute, second):
        try:
            d = datetime(year, month, day, hour, minute, second)
            return float(local_to_ts(d))
        except (ValueError, OverflowError) as exc:
            raise ToolError("ValueError", f"datetime_info_to_timestamp: invalid date/time ({exc})")

    def _t_shift_timestamp(self, timestamp, weeks, days, hours, minutes, seconds):
        try:
            local = ts_to_local(timestamp)
            shifted = local + timedelta(weeks=weeks, days=days, hours=hours, minutes=minutes, seconds=seconds)
            return float(local_to_ts(shifted))
        except (ValueError, OverflowError) as exc:
            raise ToolError("ValueError", f"shift_timestamp: result out of range ({exc})")

    def _t_get_current_location(self):
        settings = (self._base or {}).get("SETTING") or []
        s = settings[0] if isinstance(settings, list) and settings else (settings if isinstance(settings, dict) else None)
        if not isinstance(s, dict):
            raise ToolError("NoDataError", "get_current_location: device settings not available")
        if not s.get("location_service"):
            raise ToolError(
                "PermissionError",
                "get_current_location: location service is turned off; not allowed to access current location",
            )
        lat, lon = s.get("latitude"), s.get("longitude")
        if lat is None or lon is None:
            raise ToolError("NoDataError", "get_current_location: current location is not available")
        return {"latitude": float(lat), "longitude": float(lon)}


# --------------------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------------------


def _json_safe(value):
    try:
        return json.loads(json.dumps(value, allow_nan=False))
    except (TypeError, ValueError):
        return repr(value)


def _entry(tool, args, ok, result, error):
    return {"tool": tool, "args": args, "ok": ok, "result": result, "error": error}
