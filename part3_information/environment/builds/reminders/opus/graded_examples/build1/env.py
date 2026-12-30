"""Simulated phone environment: reminder app + date/time + location utilities.

Usage:
    env = Env()
    env.reset("t01_add_passport_date")
    env.call("get_current_timestamp", {})   # -> {"tool","args","ok","result","error"}
    env.state()                              # full JSON state (same layout as the pre-state files)

Python 3.12 standard library only, deterministic (frozen device clock, deterministic ids).
"""
from __future__ import annotations

import copy
import datetime as _dt
import difflib
import json
import math
import os
import random
import re
import uuid

DEFAULT_PRE_STATES = (
    "<data>/pre_states"
)

# task id -> pre-state file (relative to the spec root, i.e. one level above pre_states/)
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

# The device clock is frozen.  The pre-state files carry no clock, so it is fixed per pre-state
# file (value observed in the reference traces: Fri 2026-05-15 09:30:00 America/Los_Angeles).
DEFAULT_NOW = 1778862600.0
CLOCK_BY_FILE = {"state_000.json": 1778862600.0}

# Valid POSIX range for timestamps handled by the date/time tools and reminder times.
TS_MIN = 0.0
TS_MAX = 2524604400.0

# ids handed out by add_reminder: the first two replicate the reference environment's sequence,
# further ones come from a fixed-seed RNG.
_FIXED_IDS = ["fdb4adbf-d940-4a95-9207-2b61e69b5d52", "bf77fb94-494c-4111-bd66-71c022d9761f"]

REMINDER_COLUMNS = ["reminder_id", "content", "creation_timestamp", "reminder_timestamp", "latitude", "longitude"]

# ----------------------------------------------------------------------------------------------
# Time zone (America/Los_Angeles).  zoneinfo when the tz database is available, otherwise the
# US DST rule (2nd Sunday of March 02:00 -> 1st Sunday of November 02:00, PST=-8 / PDT=-7).
# ----------------------------------------------------------------------------------------------
try:
    from zoneinfo import ZoneInfo

    _TZ = ZoneInfo("America/Los_Angeles")
    _dt.datetime(2026, 1, 1, tzinfo=_TZ).utcoffset()
except Exception:  # pragma: no cover - fallback when no tz database
    _TZ = None


def _nth_sunday(year, month, n):
    d = _dt.date(year, month, 1)
    d += _dt.timedelta(days=(6 - d.weekday()) % 7)
    return d + _dt.timedelta(weeks=n - 1)


def _manual_offset_hours_for_utc(ts):
    utc = _dt.datetime(1970, 1, 1) + _dt.timedelta(seconds=ts)
    y = utc.year
    start = _dt.datetime.combine(_nth_sunday(y, 3, 2), _dt.time(10, 0))  # 02:00 PST = 10:00 UTC
    end = _dt.datetime.combine(_nth_sunday(y, 11, 1), _dt.time(9, 0))  # 02:00 PDT = 09:00 UTC
    return -7 if start <= utc < end else -8


def ts_to_local(ts: float) -> _dt.datetime:
    """POSIX timestamp -> naive local wall-clock datetime."""
    if _TZ is not None:
        return _dt.datetime.fromtimestamp(ts, _TZ).replace(tzinfo=None)
    off = _manual_offset_hours_for_utc(ts)
    return _dt.datetime(1970, 1, 1) + _dt.timedelta(seconds=ts + off * 3600)


def local_to_ts(local: _dt.datetime) -> float:
    """Naive local wall-clock datetime -> POSIX timestamp (fold=0 for ambiguous/non-existent)."""
    if _TZ is not None:
        return local.replace(tzinfo=_TZ, fold=0).timestamp()
    naive_utc_guess = (local - _dt.datetime(1970, 1, 1)).total_seconds() + 8 * 3600
    off = _manual_offset_hours_for_utc(naive_utc_guess)
    ts = (local - _dt.datetime(1970, 1, 1)).total_seconds() - off * 3600
    if _manual_offset_hours_for_utc(ts) != off:
        ts = (local - _dt.datetime(1970, 1, 1)).total_seconds() - _manual_offset_hours_for_utc(ts) * 3600
    return ts


# ----------------------------------------------------------------------------------------------
# Errors / argument validation
# ----------------------------------------------------------------------------------------------
class ToolError(Exception):
    pass


_NOT_GIVEN = object()


def _is_number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _as_float(name, v):
    if not _is_number(v):
        raise ToolError(f"TypeError: Parameter '{name}' must be a number (float), got {type(v).__name__} {v!r}")
    f = float(v)
    if not math.isfinite(f):
        raise ToolError(f"ValueError: Parameter '{name}' must be a finite number, got {v!r}")
    return f


def _as_int(name, v):
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise ToolError(f"TypeError: Parameter '{name}' must be an integer, got {type(v).__name__} {v!r}")
    if isinstance(v, float):
        if not math.isfinite(v) or not v.is_integer():
            raise ToolError(f"TypeError: Parameter '{name}' must be an integer, got {v!r}")
        v = int(v)
    return v


def _as_str(name, v):
    if not isinstance(v, str):
        raise ToolError(f"TypeError: Parameter '{name}' must be a string, got {type(v).__name__} {v!r}")
    return v


def _check_ts_range(name, f):
    if f > TS_MAX:
        raise ToolError(f"ValueError: Parameter '{name}' is larger than its valid range maximum of {TS_MAX}.")
    if f < TS_MIN:
        raise ToolError(f"ValueError: Parameter '{name}' is smaller than its valid range minimum of {TS_MIN}.")
    return f


def _check_lat(name, f):
    if not -90.0 <= f <= 90.0:
        raise ToolError(f"ValueError: Parameter '{name}' must be within [-90, 90], got {f}")
    return f


def _check_lon(name, f):
    if not -180.0 <= f <= 180.0:
        raise ToolError(f"ValueError: Parameter '{name}' must be within [-180, 180], got {f}")
    return f


# tool name -> (ordered parameter names, required parameter names)
TOOL_PARAMS = {
    "add_reminder": (["content", "reminder_timestamp", "latitude", "longitude"], ["content", "reminder_timestamp"]),
    "modify_reminder": (["reminder_id", "content", "reminder_timestamp", "latitude", "longitude"], ["reminder_id"]),
    "search_reminder": (
        [
            "reminder_id",
            "content",
            "creation_timestamp_lowerbound",
            "creation_timestamp_upperbound",
            "reminder_timestamp_lowerbound",
            "reminder_timestamp_upperbound",
            "latitude",
            "longitude",
        ],
        [],
    ),
    "remove_reminder": (["reminder_id"], ["reminder_id"]),
    "get_current_timestamp": ([], []),
    "timestamp_to_datetime_info": (["timestamp"], ["timestamp"]),
    "datetime_info_to_timestamp": (
        ["year", "month", "day", "hour", "minute", "second"],
        ["year", "month", "day", "hour", "minute", "second"],
    ),
    "shift_timestamp": (["timestamp", "weeks", "days", "hours", "minutes", "seconds"], ["timestamp"]),
    "get_current_location": ([], []),
}

# ----------------------------------------------------------------------------------------------
# Fuzzy content matching
# ----------------------------------------------------------------------------------------------
_STOP = {
    "a", "an", "the", "to", "of", "for", "my", "me", "on", "at", "in", "and", "or", "about", "with",
    "reminder", "reminders", "remind", "is", "it", "this", "that", "i", "your", "up", "from", "by",
}


def _tokens(s):
    return re.findall(r"[a-z0-9]+", s.lower())


def _tok_sim(q, c):
    if q == c:
        return 1.0
    if len(q) >= 4 and len(c) >= 4 and (c.startswith(q) or q.startswith(c)):
        return 0.95
    return difflib.SequenceMatcher(None, q, c).ratio()


def fuzzy_score(query: str, content: str) -> float:
    """Similarity in [0, 1] between a search query and a reminder content.

    1.0 when the normalised query is a substring of the content.  Otherwise, if at least one
    significant query word matches a content word closely (similarity >= 0.8, prefix matches such
    as ticket/tickets count), the score is 0.75 + 0.25 * mean word similarity (so it is listed and
    better matches rank first); else it is the whole-string similarity ratio.
    """
    qn = " ".join(_tokens(query))
    cn = " ".join(_tokens(content))
    if not qn or not cn:
        return 0.0
    if qn in cn:
        return 1.0
    whole = difflib.SequenceMatcher(None, qn, cn).ratio()
    qt = [t for t in _tokens(query) if t not in _STOP and len(t) >= 2] or _tokens(query)
    ct = _tokens(content)
    per = [max(_tok_sim(q, c) for c in ct) for q in qt]
    if max(per) >= 0.8:
        return max(whole, 0.75 + 0.25 * sum(per) / len(per))
    return whole


FUZZY_THRESHOLD = 0.75


# ----------------------------------------------------------------------------------------------
# Environment
# ----------------------------------------------------------------------------------------------
class Env:
    def __init__(self):
        self._state = None
        self._reminders = {}  # id -> row (content, creation_timestamp, reminder_timestamp, latitude, longitude)
        self._order = []  # insertion order of ids
        self._seed_ids = set()
        self._now = DEFAULT_NOW
        self._id_counter = 0
        self._rng = random.Random(0)
        self.task_id = None

    # -------------------------------------------------------------- lifecycle
    def reset(self, task_id: str) -> None:
        root = os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES
        rel = TASK_PRE_STATE.get(task_id)
        if rel is None:
            index_path = os.path.join(os.path.dirname(os.path.normpath(root)), "pre_state_index.json")
            try:
                with open(index_path) as fh:
                    rel = json.load(fh).get(task_id)
            except Exception:
                rel = None
        if rel is None:
            raise KeyError(f"Unknown task id {task_id!r}")
        fname = os.path.basename(rel)
        path = os.path.join(root, fname)
        with open(path) as fh:
            state = json.load(fh)
        self.task_id = task_id
        self._load(state, CLOCK_BY_FILE.get(fname, DEFAULT_NOW))

    def _load(self, state, now):
        self._state = copy.deepcopy(state)
        self._now = float(now)
        self._reminders = {}
        self._order = []
        self._seed_ids = set()
        self._id_counter = 0
        self._rng = random.Random(0)
        rem = self._state.get("REMINDER") or {}
        for rid, row in (rem.get("seed") or {}).items():
            self._reminders[rid] = self._clean_row(row)
            self._order.append(rid)
            self._seed_ids.add(rid)
        for row in rem.get("new") or []:  # pre-states normally have none
            rid = self._next_id()
            self._reminders[rid] = self._clean_row(row)
            self._order.append(rid)

    @staticmethod
    def _clean_row(row):
        return {
            "content": row.get("content"),
            "creation_timestamp": row.get("creation_timestamp"),
            "reminder_timestamp": row.get("reminder_timestamp"),
            "latitude": row.get("latitude"),
            "longitude": row.get("longitude"),
        }

    def _next_id(self):
        while True:
            if self._id_counter < len(_FIXED_IDS):
                rid = _FIXED_IDS[self._id_counter]
            else:
                rid = str(uuid.UUID(int=self._rng.getrandbits(128), version=4))
            self._id_counter += 1
            if rid not in self._reminders and rid not in self._seed_ids:
                return rid

    def state(self) -> dict:
        if self._state is None:
            return {}
        out = copy.deepcopy(self._state)
        rem = out.setdefault("REMINDER", {})
        rem.setdefault("columns", list(REMINDER_COLUMNS))
        rem.setdefault("id_anomalies", [])
        seed = {}
        for rid in sorted(self._seed_ids):
            if rid in self._reminders:
                r = self._reminders[rid]
                seed[rid] = {
                    "content": r["content"],
                    "creation_timestamp": r["creation_timestamp"],
                    "latitude": r["latitude"],
                    "longitude": r["longitude"],
                    "reminder_timestamp": r["reminder_timestamp"],
                }
        new = []
        for rid in self._order:
            if rid in self._seed_ids or rid not in self._reminders:
                continue
            r = self._reminders[rid]
            new.append(
                {
                    "content": r["content"],
                    "creation_timestamp": r["creation_timestamp"],
                    "reminder_timestamp": r["reminder_timestamp"],
                    "latitude": r["latitude"],
                    "longitude": r["longitude"],
                }
            )

        def key(r):
            return (
                str(r["content"]),
                float(r["reminder_timestamp"] or 0.0),
                float(r["creation_timestamp"] or 0.0),
                r["latitude"] is not None,
                float(r["latitude"] or 0.0),
                float(r["longitude"] or 0.0),
            )

        new.sort(key=key)
        rem["seed"] = seed
        rem["new"] = new
        return out

    # -------------------------------------------------------------- dispatch
    def call(self, tool: str, args: dict) -> dict:
        try:
            args_echo = copy.deepcopy(args) if isinstance(args, dict) else args
        except Exception:
            args_echo = None
        entry = {"tool": tool, "args": args_echo, "ok": False, "result": None, "error": None}
        try:
            if self._state is None:
                raise ToolError("RuntimeError: environment not initialised; call reset(task_id) first")
            if not isinstance(tool, str) or tool not in TOOL_PARAMS:
                raise ToolError(f"Unknown tool '{tool}': not part of this unit's surface")
            if args is None:
                args = {}
            if not isinstance(args, dict):
                raise ToolError(f"TypeError: arguments for '{tool}' must be a JSON object, got {type(args).__name__}")
            allowed, required = TOOL_PARAMS[tool]
            unknown = [k for k in args if k not in allowed]
            if unknown:
                raise ToolError(
                    f"TypeError: {tool}() got unexpected argument(s) {unknown}; allowed arguments: {allowed}"
                )
            missing = [k for k in required if k not in args]
            if missing:
                raise ToolError(f"TypeError: {tool}() missing required argument(s): {missing}")
            result = getattr(self, "_t_" + tool)(**args)
            json.dumps(result)  # guarantee serialisable
            entry["ok"] = True
            entry["result"] = result
        except ToolError as e:
            entry["error"] = str(e)
        except Exception as e:  # never crash
            entry["error"] = f"{type(e).__name__}: {e}"
        return entry

    # -------------------------------------------------------------- helpers
    def _row_out(self, rid):
        r = self._reminders[rid]
        return {
            "reminder_id": rid,
            "content": r["content"],
            "creation_timestamp": r["creation_timestamp"],
            "reminder_timestamp": r["reminder_timestamp"],
            "latitude": r["latitude"],
            "longitude": r["longitude"],
        }

    def _get_id(self, reminder_id):
        rid = _as_str("reminder_id", reminder_id)
        if rid not in self._reminders:
            raise ToolError(f"NoDataError: No db entries matched {{'reminder_id': {rid!r}}}")
        return rid

    def _setting(self):
        s = self._state.get("SETTING")
        if isinstance(s, list) and s:
            return s[0]
        if isinstance(s, dict):
            return s
        return {}

    # -------------------------------------------------------------- reminder tools
    def _t_add_reminder(self, content, reminder_timestamp, latitude=None, longitude=None):
        content = _as_str("content", content)
        if not content.strip():
            raise ToolError("ValueError: Parameter 'content' must be a non-empty string")
        ts = _check_ts_range("reminder_timestamp", _as_float("reminder_timestamp", reminder_timestamp))
        lat = None if latitude is None else _check_lat("latitude", _as_float("latitude", latitude))
        lon = None if longitude is None else _check_lon("longitude", _as_float("longitude", longitude))
        if (lat is None) != (lon is None):
            raise ToolError("ValueError: latitude and longitude must be provided together (both or neither)")
        rid = self._next_id()
        self._reminders[rid] = {
            "content": content,
            "creation_timestamp": self._now,
            "reminder_timestamp": ts,
            "latitude": lat,
            "longitude": lon,
        }
        self._order.append(rid)
        return rid

    def _t_modify_reminder(
        self, reminder_id, content=_NOT_GIVEN, reminder_timestamp=_NOT_GIVEN, latitude=_NOT_GIVEN, longitude=_NOT_GIVEN
    ):
        # content / reminder_timestamp: None is treated as "not given" (they are not nullable)
        if content is None:
            content = _NOT_GIVEN
        if reminder_timestamp is None:
            reminder_timestamp = _NOT_GIVEN
        rid = _as_str("reminder_id", reminder_id)
        if all(v is _NOT_GIVEN for v in (content, reminder_timestamp, latitude, longitude)):
            raise ToolError(
                "ValueError: No update information given. At least one new field should be provided among "
                "[content, reminder_timestamp, latitude, longitude] in order to modify reminder"
            )
        upd = {}
        if content is not _NOT_GIVEN:
            c = _as_str("content", content)
            if not c.strip():
                raise ToolError("ValueError: Parameter 'content' must be a non-empty string")
            upd["content"] = c
        if reminder_timestamp is not _NOT_GIVEN:
            upd["reminder_timestamp"] = _check_ts_range(
                "reminder_timestamp", _as_float("reminder_timestamp", reminder_timestamp)
            )
        if latitude is not _NOT_GIVEN:
            upd["latitude"] = None if latitude is None else _check_lat("latitude", _as_float("latitude", latitude))
        if longitude is not _NOT_GIVEN:
            upd["longitude"] = None if longitude is None else _check_lon("longitude", _as_float("longitude", longitude))
        rid = self._get_id(rid)
        row = self._reminders[rid]
        lat = upd.get("latitude", row["latitude"])
        lon = upd.get("longitude", row["longitude"])
        if (lat is None) != (lon is None):
            raise ToolError(
                "ValueError: latitude and longitude must both be set or both be None after the update; "
                "provide both latitude and longitude"
            )
        row.update(upd)
        row["creation_timestamp"] = self._now
        return None

    def _t_search_reminder(
        self,
        reminder_id=_NOT_GIVEN,
        content=_NOT_GIVEN,
        creation_timestamp_lowerbound=_NOT_GIVEN,
        creation_timestamp_upperbound=_NOT_GIVEN,
        reminder_timestamp_lowerbound=_NOT_GIVEN,
        reminder_timestamp_upperbound=_NOT_GIVEN,
        latitude=_NOT_GIVEN,
        longitude=_NOT_GIVEN,
    ):
        crit = {
            "reminder_id": reminder_id,
            "content": content,
            "creation_timestamp_lowerbound": creation_timestamp_lowerbound,
            "creation_timestamp_upperbound": creation_timestamp_upperbound,
            "reminder_timestamp_lowerbound": reminder_timestamp_lowerbound,
            "reminder_timestamp_upperbound": reminder_timestamp_upperbound,
            "latitude": latitude,
            "longitude": longitude,
        }
        crit = {k: v for k, v in crit.items() if v is not _NOT_GIVEN and v is not None}
        if not crit:
            raise ToolError(
                "ValueError: No search criteria are given. At least one search criteria should be provided among "
                "('reminder_id', 'content', 'creation_timestamp', 'creation_timestamp', 'reminder_timestamp', "
                "'reminder_timestamp', 'latitude', 'longitude')"
            )
        if "reminder_id" in crit:
            _as_str("reminder_id", crit["reminder_id"])
        if "content" in crit:
            _as_str("content", crit["content"])
        bounds = {}
        for k in (
            "creation_timestamp_lowerbound",
            "creation_timestamp_upperbound",
            "reminder_timestamp_lowerbound",
            "reminder_timestamp_upperbound",
            "latitude",
            "longitude",
        ):
            if k in crit:
                bounds[k] = _as_float(k, crit[k])
        hits = []
        for rid in self._order:
            if rid not in self._reminders:
                continue
            r = self._reminders[rid]
            if "reminder_id" in crit and rid != crit["reminder_id"]:
                continue
            score = 1.0
            if "content" in crit:
                score = fuzzy_score(crit["content"], str(r["content"]))
                if score < FUZZY_THRESHOLD:
                    continue
            ct, rt = r["creation_timestamp"], r["reminder_timestamp"]
            if "creation_timestamp_lowerbound" in bounds and not ct >= bounds["creation_timestamp_lowerbound"]:
                continue
            if "creation_timestamp_upperbound" in bounds and not ct <= bounds["creation_timestamp_upperbound"]:
                continue
            if "reminder_timestamp_lowerbound" in bounds and not rt >= bounds["reminder_timestamp_lowerbound"]:
                continue
            if "reminder_timestamp_upperbound" in bounds and not rt <= bounds["reminder_timestamp_upperbound"]:
                continue
            if "latitude" in bounds and (r["latitude"] is None or abs(r["latitude"] - bounds["latitude"]) > 1e-9):
                continue
            if "longitude" in bounds and (r["longitude"] is None or abs(r["longitude"] - bounds["longitude"]) > 1e-9):
                continue
            hits.append((score, rid))
        if "content" in crit:
            hits.sort(key=lambda h: (-round(h[0], 6), self._reminders[h[1]]["reminder_timestamp"], h[1]))
        else:
            hits.sort(key=lambda h: (self._reminders[h[1]]["reminder_timestamp"], h[1]))
        return [self._row_out(rid) for _, rid in hits]

    def _t_remove_reminder(self, reminder_id):
        rid = self._get_id(reminder_id)
        del self._reminders[rid]
        return rid

    # -------------------------------------------------------------- time tools
    def _t_get_current_timestamp(self):
        return self._now

    def _t_timestamp_to_datetime_info(self, timestamp):
        ts = _check_ts_range("timestamp", _as_float("timestamp", timestamp))
        d = ts_to_local(ts)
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
        vals = {
            "year": _as_int("year", year),
            "month": _as_int("month", month),
            "day": _as_int("day", day),
            "hour": _as_int("hour", hour),
            "minute": _as_int("minute", minute),
            "second": _as_int("second", second),
        }
        if not 1 <= vals["year"] <= 9999:
            raise ToolError(f"ValueError: Parameter 'year' out of range: {vals['year']}")
        if not 1 <= vals["month"] <= 12:
            raise ToolError(f"ValueError: Parameter 'month' must be in 1..12, got {vals['month']}")
        if not 0 <= vals["hour"] <= 23:
            raise ToolError(f"ValueError: Parameter 'hour' must be in 0..23, got {vals['hour']}")
        if not 0 <= vals["minute"] <= 59:
            raise ToolError(f"ValueError: Parameter 'minute' must be in 0..59, got {vals['minute']}")
        if not 0 <= vals["second"] <= 59:
            raise ToolError(f"ValueError: Parameter 'second' must be in 0..59, got {vals['second']}")
        try:
            local = _dt.datetime(vals["year"], vals["month"], vals["day"], vals["hour"], vals["minute"], vals["second"])
        except ValueError as e:
            raise ToolError(f"ValueError: invalid date: {e}")
        ts = float(local_to_ts(local))
        return _check_ts_range("timestamp", ts)

    def _t_shift_timestamp(self, timestamp, weeks=0, days=0, hours=0, minutes=0, seconds=0):
        ts = _check_ts_range("timestamp", _as_float("timestamp", timestamp))
        w = _as_int("weeks", weeks)
        d = _as_int("days", days)
        h = _as_int("hours", hours)
        m = _as_int("minutes", minutes)
        s = _as_int("seconds", seconds)
        if max(abs(w) * 7 + abs(d), 0) > 3_000_000:
            raise ToolError("ValueError: shift is out of range")
        # weeks/days: calendar shift in local time (wall clock preserved across DST);
        # hours/minutes/seconds: elapsed time.
        frac = ts - math.floor(ts)
        local = ts_to_local(math.floor(ts))
        try:
            local = local + _dt.timedelta(days=7 * w + d)
        except OverflowError:
            raise ToolError("ValueError: shifted timestamp is out of range")
        out = local_to_ts(local) + frac + h * 3600 + m * 60 + s
        return _check_ts_range("timestamp", float(out))

    # -------------------------------------------------------------- location tool
    def _t_get_current_location(self):
        s = self._setting()
        if not s.get("location_service", False):
            raise ToolError(
                "PermissionError: Location service is not enabled. Turn on location_service to access current location"
            )
        lat, lon = s.get("latitude"), s.get("longitude")
        if lat is None or lon is None:
            raise ToolError("NoDataError: Current location is not available")
        return {"latitude": lat, "longitude": lon}
