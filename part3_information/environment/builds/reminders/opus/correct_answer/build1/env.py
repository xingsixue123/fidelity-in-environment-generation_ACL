"""Simulated phone environment: reminder app + date/time + location utilities.

Usage:
    env = Env()
    env.reset("t01_add_passport_date")
    out = env.call("get_current_timestamp", {})
    snapshot = env.state()

Python 3.10+ standard library only. Deterministic: the device clock is frozen at
"now" (derived from the state, see `resolve_now`), new reminder ids are derived
from the task id and a counter. Time zone: America/Los_Angeles (US Pacific),
implemented with explicit DST rules (no dependency on the system tz database).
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

DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)

# Copy of spec/pre_state_index.json (used when the index file is not found).
PRE_STATE_INDEX = {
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
_FIELDS = REMINDER_COLUMNS[1:]

# Representable POSIX range (years 1..9999), with a day of margin.
_TS_MIN = -62135596800.0 + 86400.0
_TS_MAX = 253402300799.0 - 86400.0


# --------------------------------------------------------------------------
# US Pacific time zone (America/Los_Angeles)
# --------------------------------------------------------------------------

_EPOCH = _dt.datetime(1970, 1, 1)
_PST = _dt.timedelta(hours=-8)
_PDT = _dt.timedelta(hours=-7)


def _nth_weekday(year: int, month: int, weekday: int, n: int) -> _dt.date:
    """n-th (n>=1) or last (n=-1) given weekday (Mon=0) of a month."""
    if n > 0:
        first = _dt.date(year, month, 1)
        return first + _dt.timedelta(days=(weekday - first.weekday()) % 7 + 7 * (n - 1))
    nxt = _dt.date(year + (month == 12), month % 12 + 1, 1)
    last = nxt - _dt.timedelta(days=1)
    return last - _dt.timedelta(days=(last.weekday() - weekday) % 7)


def _dst_window_utc(year: int):
    """(start, end) of daylight time in naive UTC for `year`, or None."""
    if year >= 2007:
        start, end = _nth_weekday(year, 3, 6, 2), _nth_weekday(year, 11, 6, 1)
    elif year >= 1987:
        start, end = _nth_weekday(year, 4, 6, 1), _nth_weekday(year, 10, 6, -1)
    elif year == 1974:  # energy-crisis year-round daylight time
        start, end = _dt.date(1974, 1, 6), _dt.date(1974, 10, 27)
    elif year == 1975:
        start, end = _dt.date(1975, 2, 23), _dt.date(1975, 10, 26)
    elif year >= 1967:
        start, end = _nth_weekday(year, 4, 6, -1), _nth_weekday(year, 10, 6, -1)
    else:
        return None
    # 02:00 local standard time = 10:00 UTC; 02:00 local daylight time = 09:00 UTC
    return (
        _dt.datetime(start.year, start.month, start.day, 10),
        _dt.datetime(end.year, end.month, end.day, 9),
    )


def _offset_at_utc(utc_naive: _dt.datetime) -> _dt.timedelta:
    window = _dst_window_utc(utc_naive.year)
    if window and window[0] <= utc_naive < window[1]:
        return _PDT
    return _PST


def ts_to_local(ts: float) -> _dt.datetime:
    """POSIX timestamp -> naive local (Pacific) datetime."""
    utc = _EPOCH + _dt.timedelta(seconds=ts)
    return utc + _offset_at_utc(utc)


def local_to_ts(local: _dt.datetime) -> float:
    """Naive local (Pacific) datetime -> POSIX timestamp.

    Same convention as Python's fold=0: an ambiguous wall time (fall back) maps to
    the first occurrence (daylight time); a non-existent wall time (spring forward
    gap) is interpreted with the pre-transition (standard) offset.
    """
    u_std = local - _PST
    u_dst = local - _PDT
    std_ok = _offset_at_utc(u_std) == _PST
    dst_ok = _offset_at_utc(u_dst) == _PDT
    if dst_ok:
        utc = u_dst
    elif std_ok:
        utc = u_std
    else:
        utc = u_std
    return (utc - _EPOCH).total_seconds()


# --------------------------------------------------------------------------
# State helpers shared with the verifier (duplicated there on purpose)
# --------------------------------------------------------------------------


def _num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def resolve_now(state: dict) -> float:
    """Device clock for a pre-state.

    1. An explicit value if the state carries one (top level or SANDBOX:
       now / current_timestamp / NOW).
    2. Otherwise: the latest creation timestamp found in the state (reminders and
       messages) rounded *up* to the next full half hour. For state_000 this is
       1778862600.0 = Fri 2026-05-15 09:30 America/Los_Angeles.
    """
    if isinstance(state, dict):
        for holder in (state, state.get("SANDBOX")):
            if isinstance(holder, dict):
                for key in ("now", "current_timestamp", "NOW", "current_time"):
                    if _num(holder.get(key)):
                        return float(holder[key])
    latest = None
    for row in _iter_reminder_rows(state):
        ct = row.get("creation_timestamp")
        if _num(ct):
            latest = ct if latest is None else max(latest, ct)
    msgs = state.get("MESSAGING") if isinstance(state, dict) else None
    if isinstance(msgs, list):
        for m in msgs:
            if isinstance(m, dict) and _num(m.get("creation_timestamp")):
                ct = m["creation_timestamp"]
                latest = ct if latest is None else max(latest, ct)
    if latest is None:
        return 1778862600.0
    return float((math.floor(latest / 1800.0) + 1) * 1800)


def _iter_reminder_rows(state):
    """All reminder rows (dicts with reminder_id) of a state, any known layout."""
    if not isinstance(state, dict):
        return []
    rem = state.get("REMINDER")
    rows = []

    def add_container(c):
        if isinstance(c, dict):
            for rid, row in c.items():
                if isinstance(row, dict):
                    r = dict(row)
                    r.setdefault("reminder_id", rid)
                    rows.append(r)
        elif isinstance(c, list):
            for row in c:
                if isinstance(row, dict) and "reminder_id" in row:
                    rows.append(dict(row))

    if isinstance(rem, dict):
        add_container(rem.get("seed"))
        add_container(rem.get("new"))
        add_container(rem.get("id_anomalies"))
    elif isinstance(rem, list):
        add_container(rem)
    return rows


# --------------------------------------------------------------------------
# Fuzzy matching for search_reminder(content=...)
# --------------------------------------------------------------------------

_STOPWORDS = {
    "a", "an", "the", "to", "for", "of", "my", "me", "i", "on", "at", "in", "and",
    "or", "about", "with", "is", "be", "that", "this", "it", "up", "reminder",
    "reminders", "remind", "todo", "to-do",
}


def _norm_text(s: str) -> str:
    s = s.lower().replace("’", "'").replace("‘", "'")
    s = re.sub(r"'s\b", "", s)
    s = s.replace("'", "")
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return " ".join(s.split())


def _token_match(q: str, c: str) -> bool:
    if q == c:
        return True
    short, long_ = (q, c) if len(q) <= len(c) else (c, q)
    if len(short) >= 4 and long_.startswith(short):
        return True
    if len(q) >= 4 and len(c) >= 4:
        return difflib.SequenceMatcher(None, q, c).ratio() >= 0.85
    return False


def fuzzy_content_match(query: str, content: str) -> bool:
    nq, nc = _norm_text(query), _norm_text(content)
    if nq == "":
        return True  # empty query matches everything
    if nq in nc or nq.replace(" ", "") in nc.replace(" ", ""):
        return True
    if difflib.SequenceMatcher(None, nq, nc).ratio() >= 0.85:
        return True
    q_tokens = [t for t in nq.split() if t not in _STOPWORDS]
    if not q_tokens:
        return False
    c_tokens = nc.split()
    matched = sum(1 for q in q_tokens if any(_token_match(q, c) for c in c_tokens))
    allowed_misses = 1 if len(q_tokens) >= 3 else 0
    return matched >= len(q_tokens) - allowed_misses


# --------------------------------------------------------------------------
# Tool argument schemas (from tools.json)
# --------------------------------------------------------------------------

_REQ = object()  # marker: required parameter
_NG = "NOT_GIVEN"  # marker: parameter not given


def _p(base, default=_REQ, nullable=False, not_given=False):
    return {"base": base, "default": default, "nullable": nullable, "not_given": not_given}


TOOL_SCHEMAS = {
    "add_reminder": {
        "content": _p("str"),
        "reminder_timestamp": _p("float"),
        "latitude": _p("float", None, nullable=True),
        "longitude": _p("float", None, nullable=True),
    },
    "modify_reminder": {
        "reminder_id": _p("str"),
        "content": _p("str", _NG, not_given=True),
        "reminder_timestamp": _p("float", _NG, not_given=True),
        "latitude": _p("float", _NG, nullable=True, not_given=True),
        "longitude": _p("float", _NG, nullable=True, not_given=True),
    },
    "search_reminder": {
        "reminder_id": _p("str", _NG, not_given=True),
        "content": _p("str", _NG, not_given=True),
        "creation_timestamp_lowerbound": _p("float", _NG, not_given=True),
        "creation_timestamp_upperbound": _p("float", _NG, not_given=True),
        "reminder_timestamp_lowerbound": _p("float", _NG, not_given=True),
        "reminder_timestamp_upperbound": _p("float", _NG, not_given=True),
        "latitude": _p("float", _NG, not_given=True),
        "longitude": _p("float", _NG, not_given=True),
    },
    "remove_reminder": {
        "reminder_id": _p("str"),
    },
    "get_current_timestamp": {},
    "timestamp_to_datetime_info": {
        "timestamp": _p("float"),
    },
    "datetime_info_to_timestamp": {
        "year": _p("int"),
        "month": _p("int"),
        "day": _p("int"),
        "hour": _p("int"),
        "minute": _p("int"),
        "second": _p("int"),
    },
    "shift_timestamp": {
        "timestamp": _p("float"),
        "weeks": _p("int", 0),
        "days": _p("int", 0),
        "hours": _p("int", 0),
        "minutes": _p("int", 0),
        "seconds": _p("int", 0),
    },
    "get_current_location": {},
}


class ToolError(Exception):
    pass


def _short(v) -> str:
    try:
        s = json.dumps(v)
    except Exception:
        s = repr(v)
    return s if len(s) <= 60 else s[:57] + "..."


def _type_name(v) -> str:
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "bool"
    if isinstance(v, str):
        return "str"
    if isinstance(v, int):
        return "int"
    if isinstance(v, float):
        return "float"
    if isinstance(v, (list, tuple)):
        return "list"
    if isinstance(v, dict):
        return "dict"
    return type(v).__name__


def _validate(tool: str, args: dict) -> dict:
    schema = TOOL_SCHEMAS[tool]
    for k in args:
        if k not in schema:
            allowed = ", ".join(schema) or "none"
            raise ToolError(
                f"TypeError: {tool}() got an unexpected argument '{k}' (allowed: {allowed})"
            )
    clean = {}
    for name, spec in schema.items():
        if name not in args:
            if spec["default"] is _REQ:
                raise ToolError(f"TypeError: {tool}() missing required argument '{name}'")
            clean[name] = spec["default"]
            continue
        v = args[name]
        if spec["not_given"] and isinstance(v, str) and v == _NG:
            clean[name] = _NG
            continue
        if v is None:
            if spec["nullable"]:
                clean[name] = None
                continue
            raise ToolError(
                f"TypeError: argument '{name}' of {tool}() must be {spec['base']}, got null"
            )
        base = spec["base"]
        if base == "str":
            if not isinstance(v, str):
                raise ToolError(
                    f"TypeError: argument '{name}' of {tool}() must be str, "
                    f"got {_type_name(v)} ({_short(v)})"
                )
            clean[name] = v
        elif base == "float":
            if not _num(v):
                raise ToolError(
                    f"TypeError: argument '{name}' of {tool}() must be a finite number (float), "
                    f"got {_type_name(v)} ({_short(v)})"
                )
            clean[name] = float(v)
        elif base == "int":
            if isinstance(v, bool) or not (
                isinstance(v, int) or (isinstance(v, float) and math.isfinite(v) and v == int(v))
            ):
                raise ToolError(
                    f"TypeError: argument '{name}' of {tool}() must be int, "
                    f"got {_type_name(v)} ({_short(v)})"
                )
            clean[name] = int(v)
    return clean


def _jsonable(v):
    try:
        return json.loads(json.dumps(v))
    except Exception:
        try:
            return {str(k): _jsonable(x) for k, x in v.items()} if isinstance(v, dict) else str(v)
        except Exception:
            return str(v)


# --------------------------------------------------------------------------
# Environment
# --------------------------------------------------------------------------


class Env:
    def __init__(self, pre_states_dir: str | None = None):
        self._dir = pre_states_dir or os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES
        self._task_id = None
        self._base = None  # pre-state dict minus the reminder table
        self._rows = []  # list of {"reminder_id", fields..., "_origin": seed|new|anomaly}
        self._raw_anomalies = []  # non-row id_anomalies entries, kept verbatim
        self._reminder_meta = {}
        self._now = None
        self._counter = 0

    # ---------------- loading ----------------

    def _index(self) -> dict:
        idx_path = os.path.join(os.path.dirname(os.path.abspath(self._dir)), "pre_state_index.json")
        try:
            with open(idx_path, "r", encoding="utf-8") as f:
                idx = json.load(f)
            if isinstance(idx, dict) and idx:
                merged = dict(PRE_STATE_INDEX)
                merged.update(idx)
                return merged
        except Exception:
            pass
        return dict(PRE_STATE_INDEX)

    def reset(self, task_id: str) -> None:
        idx = self._index()
        if task_id not in idx:
            raise ValueError(f"Unknown task id {task_id!r}")
        path = os.path.join(self._dir, os.path.basename(str(idx[task_id])))
        with open(path, "r", encoding="utf-8") as f:
            pre = json.load(f)
        self._load(task_id, pre)

    def _load(self, task_id: str, pre: dict) -> None:
        self._task_id = task_id
        self._counter = 0
        self._now = resolve_now(pre)
        base = copy.deepcopy(pre)
        rem = base.pop("REMINDER", None)
        self._base = base
        self._rows = []
        self._raw_anomalies = []
        self._reminder_meta = {"columns": list(REMINDER_COLUMNS)}
        if isinstance(rem, dict):
            if isinstance(rem.get("columns"), list):
                self._reminder_meta["columns"] = list(rem["columns"])
            for key in rem:
                if key not in ("columns", "seed", "new", "id_anomalies"):
                    self._reminder_meta[key] = copy.deepcopy(rem[key])
            seed = rem.get("seed") or {}
            if isinstance(seed, dict):
                for rid, row in seed.items():
                    if isinstance(row, dict):
                        self._rows.append(self._mk_row(rid, row, "seed"))
            elif isinstance(seed, list):
                for row in seed:
                    if isinstance(row, dict) and "reminder_id" in row:
                        self._rows.append(self._mk_row(row["reminder_id"], row, "seed"))
            new = rem.get("new") or []
            if isinstance(new, dict):
                new = [dict(v, reminder_id=k) for k, v in new.items() if isinstance(v, dict)]
            for row in new:
                if isinstance(row, dict) and "reminder_id" in row:
                    self._rows.append(self._mk_row(row["reminder_id"], row, "new"))
            for row in rem.get("id_anomalies") or []:
                if isinstance(row, dict) and "reminder_id" in row:
                    self._rows.append(self._mk_row(row["reminder_id"], row, "anomaly"))
                else:
                    self._raw_anomalies.append(copy.deepcopy(row))
        elif isinstance(rem, list):
            for row in rem:
                if isinstance(row, dict) and "reminder_id" in row:
                    self._rows.append(self._mk_row(row["reminder_id"], row, "seed"))

    @staticmethod
    def _mk_row(rid, row, origin):
        r = {"reminder_id": str(rid)}
        for f in _FIELDS:
            r[f] = row.get(f)
        r["_origin"] = origin
        return r

    # ---------------- public API ----------------

    def state(self) -> dict:
        if self._base is None:
            return {}
        out = copy.deepcopy(self._base)
        counts = {}
        for r in self._rows:
            counts[r["reminder_id"]] = counts.get(r["reminder_id"], 0) + 1
        seed, new, anomalies = {}, [], list(copy.deepcopy(self._raw_anomalies))
        for r in self._rows:
            public = {k: r[k] for k in REMINDER_COLUMNS}
            if counts[r["reminder_id"]] > 1 or r["_origin"] == "anomaly":
                anomalies.append(public)
            elif r["_origin"] == "seed":
                seed[r["reminder_id"]] = {k: public[k] for k in sorted(_FIELDS)}
            else:
                new.append(public)
        reminder = dict(copy.deepcopy(self._reminder_meta))
        reminder["id_anomalies"] = anomalies
        reminder["new"] = new
        reminder["seed"] = seed
        out["REMINDER"] = {k: reminder[k] for k in sorted(reminder)}
        return {k: out[k] for k in sorted(out)}

    def call(self, tool: str, args: dict) -> dict:
        echo = _jsonable(args if args is not None else {})
        entry = {"tool": tool, "args": echo, "ok": False, "result": None, "error": None}
        try:
            if self._base is None:
                raise ToolError("EnvironmentError: environment not initialised; call reset(task_id) first")
            if not isinstance(tool, str) or tool not in TOOL_SCHEMAS:
                raise ToolError(f"Unknown tool {tool!r}: not part of this unit's surface")
            if args is None:
                args = {}
            if not isinstance(args, dict):
                raise ToolError(f"TypeError: arguments for {tool}() must be a JSON object, got {_type_name(args)}")
            clean = _validate(tool, args)
            result = getattr(self, "_t_" + tool)(**clean)
            entry["ok"] = True
            entry["result"] = _jsonable(result)
        except ToolError as e:
            entry["error"] = str(e)
        except (OverflowError, ValueError) as e:
            entry["error"] = f"ValueError: {e}"
        except Exception as e:  # never crash
            entry["error"] = f"{type(e).__name__}: {e}"
        return entry

    # ---------------- helpers ----------------

    def _new_id(self) -> str:
        existing = {r["reminder_id"] for r in self._rows}
        while True:
            self._counter += 1
            digest = hashlib.sha256(f"{self._task_id}|reminder|{self._counter}".encode()).digest()
            rid = str(uuid.UUID(bytes=digest[:16], version=4))
            if rid not in existing:
                return rid

    @staticmethod
    def _public(r) -> dict:
        return {k: r[k] for k in REMINDER_COLUMNS}

    @staticmethod
    def _check_ts(name, ts):
        if not (_TS_MIN <= ts <= _TS_MAX):
            raise ToolError(f"ValueError: {name} {ts!r} is outside the supported range")

    @staticmethod
    def _check_location(lat, lon):
        if (lat is None) != (lon is None):
            raise ToolError("ValueError: latitude and longitude must be provided together (or both omitted)")
        if lat is not None:
            if not (-90.0 <= lat <= 90.0):
                raise ToolError(f"ValueError: latitude {lat!r} out of range [-90, 90]")
            if not (-180.0 <= lon <= 180.0):
                raise ToolError(f"ValueError: longitude {lon!r} out of range [-180, 180]")

    def _setting(self) -> dict:
        s = self._base.get("SETTING")
        if isinstance(s, list) and s and isinstance(s[0], dict):
            return s[0]
        if isinstance(s, dict):
            return s
        return {}

    # ---------------- tools ----------------

    def _t_add_reminder(self, content, reminder_timestamp, latitude, longitude):
        if not content.strip():
            raise ToolError("ValueError: content must be a non-empty string")
        self._check_ts("reminder_timestamp", reminder_timestamp)
        self._check_location(latitude, longitude)
        rid = self._new_id()
        self._rows.append(
            {
                "reminder_id": rid,
                "content": content,
                "creation_timestamp": float(self._now),
                "reminder_timestamp": float(reminder_timestamp),
                "latitude": latitude,
                "longitude": longitude,
                "_origin": "new",
            }
        )
        return rid

    def _t_modify_reminder(self, reminder_id, content, reminder_timestamp, latitude, longitude):
        updates = {
            k: v
            for k, v in (
                ("content", content),
                ("reminder_timestamp", reminder_timestamp),
                ("latitude", latitude),
                ("longitude", longitude),
            )
            if not (isinstance(v, str) and v == _NG)
        }
        if not updates:
            raise ToolError("ValueError: no field to modify was provided (all optional arguments were NOT_GIVEN)")
        matches = [r for r in self._rows if r["reminder_id"] == reminder_id]
        if not matches:
            raise ToolError(f"NoDataError: no reminder found with reminder_id {reminder_id!r}")
        if len(matches) > 1:
            raise ToolError(f"DuplicateError: multiple reminders found with reminder_id {reminder_id!r}")
        row = matches[0]
        if "content" in updates and not updates["content"].strip():
            raise ToolError("ValueError: content must be a non-empty string")
        if "reminder_timestamp" in updates:
            self._check_ts("reminder_timestamp", updates["reminder_timestamp"])
        lat = updates.get("latitude", row["latitude"])
        lon = updates.get("longitude", row["longitude"])
        self._check_location(lat, lon)
        for k, v in updates.items():
            row[k] = float(v) if k == "reminder_timestamp" else v
        row["creation_timestamp"] = float(self._now)
        return self._public(row)

    def _t_search_reminder(
        self,
        reminder_id,
        content,
        creation_timestamp_lowerbound,
        creation_timestamp_upperbound,
        reminder_timestamp_lowerbound,
        reminder_timestamp_upperbound,
        latitude,
        longitude,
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
        crit = {k: v for k, v in crit.items() if not (isinstance(v, str) and v == _NG)}
        if not crit:
            raise ToolError("ValueError: at least one search criterion must be provided")

        def ok(r):
            if "reminder_id" in crit and r["reminder_id"] != crit["reminder_id"]:
                return False
            if "content" in crit and not fuzzy_content_match(crit["content"], str(r["content"] or "")):
                return False
            for col, lo_key, hi_key in (
                ("creation_timestamp", "creation_timestamp_lowerbound", "creation_timestamp_upperbound"),
                ("reminder_timestamp", "reminder_timestamp_lowerbound", "reminder_timestamp_upperbound"),
            ):
                v = r[col]
                if lo_key in crit and not (_num(v) and v >= crit[lo_key]):
                    return False
                if hi_key in crit and not (_num(v) and v <= crit[hi_key]):
                    return False
            for col in ("latitude", "longitude"):
                if col in crit:
                    v = r[col]
                    if not (_num(v) and abs(v - crit[col]) <= 1e-9):
                        return False
            return True

        hits = [self._public(r) for r in self._rows if ok(r)]
        hits.sort(
            key=lambda r: (
                r["reminder_timestamp"] if _num(r["reminder_timestamp"]) else float("inf"),
                r["reminder_id"],
            )
        )
        return hits

    def _t_remove_reminder(self, reminder_id):
        before = len(self._rows)
        self._rows = [r for r in self._rows if r["reminder_id"] != reminder_id]
        if len(self._rows) == before:
            raise ToolError(f"NoDataError: no reminder found with reminder_id {reminder_id!r}")
        return reminder_id

    def _t_get_current_timestamp(self):
        return float(self._now)

    def _t_timestamp_to_datetime_info(self, timestamp):
        self._check_ts("timestamp", timestamp)
        d = ts_to_local(timestamp)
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
            local = _dt.datetime(year, month, day, hour, minute, second)
        except (ValueError, OverflowError) as e:
            raise ToolError(f"ValueError: invalid date/time: {e}")
        ts = local_to_ts(local)
        self._check_ts("resulting timestamp", ts)
        return float(ts)

    def _t_shift_timestamp(self, timestamp, weeks, days, hours, minutes, seconds):
        self._check_ts("timestamp", timestamp)
        ts = float(timestamp)
        if weeks or days:
            # calendar part: same local wall-clock time on the shifted date
            frac = ts - math.floor(ts)
            local = ts_to_local(math.floor(ts)) + _dt.timedelta(weeks=weeks, days=days)
            ts = local_to_ts(local) + frac
        ts += hours * 3600.0 + minutes * 60.0 + seconds
        self._check_ts("resulting timestamp", ts)
        return float(ts)

    def _t_get_current_location(self):
        s = self._setting()
        if not s.get("location_service", False):
            raise ToolError("PermissionError: location service is turned off; cannot access current location")
        lat, lon = s.get("latitude"), s.get("longitude")
        if not (_num(lat) and _num(lon)):
            raise ToolError("NoDataError: current location is unavailable")
        return {"latitude": lat, "longitude": lon}
