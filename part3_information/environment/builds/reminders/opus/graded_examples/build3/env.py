"""Simulated phone (reminder app + date/time + location utilities) for the a4 / spec_g3 tasks.

Usage:
    env = Env()
    env.reset("t01_add_passport_date")
    env.call("get_current_timestamp", {})   # -> {"tool","args","ok","result","error"}
    env.state()                              # -> full JSON state (same structure as the pre-state files)

Python 3.12 standard library only, deterministic (the device clock is frozen), no network, and no file
access other than reading the pre-state JSON files.  See DECISIONS.md for every interpretation choice.
"""

from __future__ import annotations

import copy
import datetime as _dt
import json
import math
import os
import re
import uuid

# --------------------------------------------------------------------------------------------------
# Configuration
# --------------------------------------------------------------------------------------------------

DEFAULT_PRE_STATES_DIR = (
    "<data>/pre_states"
)

# task id -> pre-state file (relative to the spec directory, i.e. one level above pre_states/)
TASK_TO_PRE_STATE = {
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

# The device clock.  The pre-state carries no explicit "now"; the episodes of this benchmark all observe
# get_current_timestamp() == 1778862600.0 (Fri 2026-05-15 09:30:00 America/Los_Angeles) and the clock
# never advances.  A state may override it with a top-level "NOW"/"now" number or SANDBOX["now"].
DEFAULT_NOW = 1778862600.0
PRE_STATE_NOW = {"state_000.json": 1778862600.0}

# Valid range for every POSIX-timestamp parameter (the maximum is the one the reference env reports).
TS_MIN = 0.0
TS_MAX = 2524604400.0

# IDs handed out by add_reminder, in order (the first two are the ones the reference env produces).
_FIXED_NEW_IDS = [
    "fdb4adbf-d940-4a95-9207-2b61e69b5d52",
    "bf77fb94-494c-4111-bd66-71c022d9761f",
]
_ID_NAMESPACE = uuid.UUID("6a1f0c4e-2b7d-4c55-9e0a-5d3c2f8b7a11")

# Physical row order of the seeded reminder table in the reference app (the pre-state file stores the seed
# dict sorted by id).  Unfiltered/time-range searches return rows in this table order; ids not listed here
# keep the pre-state file order after the listed ones.
SEED_TABLE_ORDER = [
    "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129",
    "da2b856e-9390-511f-bcbe-7005f72cbf5e",
    "54f20be9-eac3-5e76-8e57-724e48d3d477",
    "61744ad0-ca0e-58b1-8892-e1978cc5b5e8",
    "e32f677b-edd6-5ce5-99ff-f02b434dafb7",
    "5c43aa33-07a9-5554-a147-c446d7330c7a",
    "fc00981c-b277-521a-87b8-99f7e61894f0",
    "256a48f9-9931-59df-a0a2-bed533645766",
    "d1aaa5f3-1291-5064-b9e3-d5b514059a69",
    "cbdfbe44-36f3-5f24-8625-1ae3043bca4e",
    "815135de-edc2-594e-a160-165c92cfa089",
    "07ad7b84-f7ed-55ec-a988-a458d3847036",
    "3b2729a8-4029-5944-82c8-2e0524405047",
]

COLUMNS = ["reminder_id", "content", "creation_timestamp", "reminder_timestamp", "latitude", "longitude"]

FUZZY_THRESHOLD = 80.0


# --------------------------------------------------------------------------------------------------
# America/Los_Angeles time zone without tzdata (US rules since 2007, applied to every year)
# --------------------------------------------------------------------------------------------------

_EPOCH = _dt.datetime(1970, 1, 1)


def _nth_sunday(year: int, month: int, n: int) -> int:
    first = _dt.date(year, month, 1)
    first_sunday = 1 + (6 - first.weekday()) % 7
    return first_sunday + 7 * (n - 1)


def _dst_window_utc(year: int) -> tuple[float, float]:
    """[start, end) of daylight saving time in POSIX seconds for the given (UTC) year."""
    start_local = _dt.datetime(year, 3, _nth_sunday(year, 3, 2), 2, 0, 0)  # 02:00 PST -> 10:00 UTC
    end_local = _dt.datetime(year, 11, _nth_sunday(year, 11, 1), 2, 0, 0)  # 02:00 PDT -> 09:00 UTC
    start = (start_local - _EPOCH).total_seconds() + 8 * 3600
    end = (end_local - _EPOCH).total_seconds() + 7 * 3600
    return start, end


def utc_offset_seconds(ts: float) -> int:
    year = (_EPOCH + _dt.timedelta(seconds=ts)).year
    start, end = _dst_window_utc(year)
    return -7 * 3600 if start <= ts < end else -8 * 3600


def ts_to_local(ts: float) -> _dt.datetime:
    """POSIX timestamp -> naive local (America/Los_Angeles) datetime."""
    return _EPOCH + _dt.timedelta(seconds=ts + utc_offset_seconds(ts))


def local_to_ts(local: _dt.datetime) -> float:
    """Naive local datetime -> POSIX timestamp (ambiguous: earlier/DST reading; gap: standard offset)."""
    naive = (local - _EPOCH).total_seconds()
    candidates = []
    for off in (-7 * 3600, -8 * 3600):
        ts = naive - off
        if utc_offset_seconds(ts) == off:
            candidates.append(ts)
    if candidates:
        return float(candidates[0])
    return float(naive + 8 * 3600)


# --------------------------------------------------------------------------------------------------
# Fuzzy string matching (rapidfuzz-like, LCS based, pure python)
# --------------------------------------------------------------------------------------------------

_STOPWORDS = {
    "a", "an", "the", "to", "for", "of", "my", "me", "on", "at", "in", "and", "or", "about", "with",
    "reminder", "reminders", "remind", "is", "it", "this", "that", "i", "your", "from", "by",
}


def _norm(s: str) -> str:
    return " ".join(re.sub(r"[^0-9a-z]+", " ", s.lower()).split())


def _lcs(a: str, b: str) -> int:
    if not a or not b:
        return 0
    prev = [0] * (len(b) + 1)
    for ca in a:
        cur = [0]
        for j, cb in enumerate(b):
            cur.append(prev[j] + 1 if ca == cb else max(prev[j + 1], cur[j]))
        prev = cur
    return prev[-1]


def _ratio(a: str, b: str) -> float:
    if not a and not b:
        return 100.0
    return 200.0 * _lcs(a, b) / (len(a) + len(b))


def _partial_ratio(a: str, b: str) -> float:
    if len(a) > len(b):
        a, b = b, a
    if not a:
        return 0.0
    if a in b:
        return 100.0
    m = len(a)
    best = 0.0
    for i in range(0, len(b) - m + 1):
        best = max(best, _ratio(a, b[i:i + m]))
    return best


def fuzzy_score(query: str, content: str) -> float:
    """0..100 similarity: whole-query containment, best-window character similarity (partial ratio), and
    keyword overlap (any significant query word matching a content word scores >= 80, more words score higher)."""
    q, c = _norm(query), _norm(content)
    if not q or not c:
        return 0.0
    if q in c:
        return 100.0
    best = _partial_ratio(q, c)
    q_tokens = [t for t in q.split() if t not in _STOPWORDS and len(t) >= 2] or q.split()
    c_tokens = c.split()
    if q_tokens and c_tokens:
        matched = 0
        for qt in q_tokens:
            for ct in c_tokens:
                if (
                    qt == ct
                    or (len(qt) >= 4 and len(ct) >= 4 and (ct.startswith(qt) or qt.startswith(ct)))
                    or (len(qt) >= 4 and _ratio(qt, ct) >= 85.0)
                ):
                    matched += 1
                    break
        if matched:
            best = max(best, 80.0 + 20.0 * matched / len(q_tokens))
    return best


# --------------------------------------------------------------------------------------------------
# Argument validation
# --------------------------------------------------------------------------------------------------

_NOT_GIVEN = object()


class ToolError(Exception):
    def __init__(self, kind: str, message: str):
        super().__init__(message)
        self.kind = kind
        self.message = message

    def __str__(self) -> str:
        return f"{self.kind}: {self.message}"


# kind: "str", "float", "int"; nullable: None is a meaningful value; ts: POSIX-timestamp range check
_SCHEMAS = {
    "add_reminder": {
        "content": dict(kind="str", required=True),
        "reminder_timestamp": dict(kind="float", required=True, ts=True),
        "latitude": dict(kind="float", nullable=True, default=None, lat=True),
        "longitude": dict(kind="float", nullable=True, default=None, lon=True),
    },
    "modify_reminder": {
        "reminder_id": dict(kind="str", required=True),
        "content": dict(kind="str"),
        "reminder_timestamp": dict(kind="float", ts=True),
        "latitude": dict(kind="float", nullable=True, lat=True),
        "longitude": dict(kind="float", nullable=True, lon=True),
    },
    "search_reminder": {
        "reminder_id": dict(kind="str"),
        "content": dict(kind="str"),
        "creation_timestamp_lowerbound": dict(kind="float", ts=True),
        "creation_timestamp_upperbound": dict(kind="float", ts=True),
        "reminder_timestamp_lowerbound": dict(kind="float", ts=True),
        "reminder_timestamp_upperbound": dict(kind="float", ts=True),
        "latitude": dict(kind="float", lat=True),
        "longitude": dict(kind="float", lon=True),
    },
    "remove_reminder": {
        "reminder_id": dict(kind="str", required=True),
    },
    "get_current_timestamp": {},
    "timestamp_to_datetime_info": {
        "timestamp": dict(kind="float", required=True, ts=True),
    },
    "datetime_info_to_timestamp": {
        "year": dict(kind="int", required=True),
        "month": dict(kind="int", required=True),
        "day": dict(kind="int", required=True),
        "hour": dict(kind="int", required=True),
        "minute": dict(kind="int", required=True),
        "second": dict(kind="int", required=True),
    },
    "shift_timestamp": {
        "timestamp": dict(kind="float", required=True, ts=True),
        "weeks": dict(kind="int", default=0),
        "days": dict(kind="int", default=0),
        "hours": dict(kind="int", default=0),
        "minutes": dict(kind="int", default=0),
        "seconds": dict(kind="int", default=0),
    },
    "get_current_location": {},
}

_TYPE_NAMES = {"str": "str", "float": "float", "int": "int"}


def _fmt_num(x: float) -> str:
    return repr(float(x))


def _validate(tool: str, args: dict) -> dict:
    schema = _SCHEMAS[tool]
    for k in args:
        if not isinstance(k, str) or k not in schema:
            raise ToolError("TypeError", f"{tool}() got an unexpected keyword argument '{k}'")
    out = {}
    for name, spec in schema.items():
        if name not in args:
            if spec.get("required"):
                raise ToolError("TypeError", f"{tool}() missing 1 required argument: '{name}'")
            out[name] = spec["default"] if "default" in spec else _NOT_GIVEN
            continue
        v = args[name]
        if v is None:
            if spec.get("nullable"):
                out[name] = None
                continue
            if spec.get("required"):
                raise ToolError("TypeError", f"Parameter '{name}' must be of type {_TYPE_NAMES[spec['kind']]}, got None")
            # optional, non-nullable parameter passed as null -> treated as not given
            out[name] = spec["default"] if "default" in spec else _NOT_GIVEN
            continue
        kind = spec["kind"]
        if kind == "str":
            if not isinstance(v, str):
                raise ToolError("TypeError", f"Parameter '{name}' must be of type str, got {type(v).__name__}")
        elif kind == "float":
            if isinstance(v, bool) or not isinstance(v, (int, float)):
                raise ToolError("TypeError", f"Parameter '{name}' must be of type float, got {type(v).__name__}")
            v = float(v)
            if not math.isfinite(v):
                raise ToolError("ValueError", f"Parameter '{name}' must be a finite number.")
            if spec.get("ts"):
                if v > TS_MAX:
                    raise ToolError(
                        "ValueError", f"Parameter '{name}' is larger than its valid range maximum of {_fmt_num(TS_MAX)}."
                    )
                if v < TS_MIN:
                    raise ToolError(
                        "ValueError", f"Parameter '{name}' is smaller than its valid range minimum of {_fmt_num(TS_MIN)}."
                    )
            if spec.get("lat") and not -90.0 <= v <= 90.0:
                raise ToolError("ValueError", f"Parameter '{name}' must be within [-90.0, 90.0].")
            if spec.get("lon") and not -180.0 <= v <= 180.0:
                raise ToolError("ValueError", f"Parameter '{name}' must be within [-180.0, 180.0].")
        elif kind == "int":
            if isinstance(v, bool):
                raise ToolError("TypeError", f"Parameter '{name}' must be of type int, got bool")
            if isinstance(v, float):
                if not math.isfinite(v) or v != int(v):
                    raise ToolError("TypeError", f"Parameter '{name}' must be of type int, got float")
                v = int(v)
            elif not isinstance(v, int):
                raise ToolError("TypeError", f"Parameter '{name}' must be of type int, got {type(v).__name__}")
            if abs(v) > 10**9:
                raise ToolError("ValueError", f"Parameter '{name}' is out of range.")
        out[name] = v
    return out


# --------------------------------------------------------------------------------------------------
# Environment
# --------------------------------------------------------------------------------------------------


def _pre_states_dir() -> str:
    return os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES_DIR


def _load_index(pre_dir: str) -> dict:
    index = dict(TASK_TO_PRE_STATE)
    path = os.path.join(os.path.dirname(os.path.abspath(pre_dir)), "pre_state_index.json")
    try:
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        if isinstance(data, dict):
            for k, v in data.items():
                if isinstance(k, str) and isinstance(v, str):
                    index[k] = v
    except Exception:
        pass
    return index


def _resolve_pre_state_path(pre_dir: str, rel: str) -> str:
    base = os.path.basename(rel)
    cand = os.path.join(pre_dir, base)
    if os.path.exists(cand):
        return cand
    return os.path.join(os.path.dirname(os.path.abspath(pre_dir)), rel)


class Env:
    def __init__(self) -> None:
        self._state: dict | None = None
        self._rows: list[dict] = []  # DB order; each row: COLUMNS + "_origin" ("seed"/"new")
        self._seed_order: list[str] = []
        self._pre_anomalies: list = []
        self._now = DEFAULT_NOW
        self._id_counter = 0
        self.task_id: str | None = None

    # ---------------------------------------------------------------- lifecycle
    def reset(self, task_id: str) -> None:
        pre_dir = _pre_states_dir()
        index = _load_index(pre_dir)
        if task_id not in index:
            raise KeyError(f"Unknown task id: {task_id!r}")
        rel = index[task_id]
        path = _resolve_pre_state_path(pre_dir, rel)
        with open(path, "r", encoding="utf-8") as fh:
            state = json.load(fh)
        self.task_id = task_id
        self._load_state(state, os.path.basename(rel))

    def _load_state(self, state: dict, file_name: str = "") -> None:
        self._state = copy.deepcopy(state)
        rem = self._state.get("REMINDER") or {}
        seed = rem.get("seed") or {}
        self._rows = []
        self._seed_order = []
        rank = {rid: i for i, rid in enumerate(SEED_TABLE_ORDER)}
        ids = list(seed.keys())
        ids.sort(key=lambda rid: (0, rank[rid]) if rid in rank else (1, ids.index(rid)))
        for rid in ids:
            self._rows.append(self._mk_row(rid, seed[rid], "seed"))
            self._seed_order.append(rid)
        for i, row in enumerate(rem.get("new") or []):
            rid = row.get("reminder_id") if isinstance(row, dict) else None
            rid = rid or str(uuid.uuid5(_ID_NAMESPACE, f"pre-new-{i}"))
            self._rows.append(self._mk_row(rid, row, "new"))
        self._pre_anomalies = list(rem.get("id_anomalies") or [])
        self._id_counter = 0
        self._now = self._derive_now(self._state, file_name)

    @staticmethod
    def _mk_row(rid: str, row: dict, origin: str) -> dict:
        row = row if isinstance(row, dict) else {}
        return {
            "reminder_id": rid,
            "content": row.get("content"),
            "creation_timestamp": row.get("creation_timestamp"),
            "reminder_timestamp": row.get("reminder_timestamp"),
            "latitude": row.get("latitude"),
            "longitude": row.get("longitude"),
            "_origin": origin,
        }

    @staticmethod
    def _derive_now(state: dict, file_name: str) -> float:
        for cand in (state.get("NOW"), state.get("now"), (state.get("SANDBOX") or {}).get("now")):
            if isinstance(cand, (int, float)) and not isinstance(cand, bool):
                return float(cand)
        return PRE_STATE_NOW.get(file_name, DEFAULT_NOW)

    # ---------------------------------------------------------------- state
    def state(self) -> dict:
        if self._state is None:
            return {}
        out = {}
        for key, val in self._state.items():
            if key == "REMINDER":
                out[key] = self._reminder_section()
            else:
                out[key] = copy.deepcopy(val)
        if "REMINDER" not in out:
            out["REMINDER"] = self._reminder_section()
        return out

    def _reminder_section(self) -> dict:
        def public(row: dict) -> dict:
            return {
                "content": row["content"],
                "creation_timestamp": row["creation_timestamp"],
                "reminder_timestamp": row["reminder_timestamp"],
                "latitude": row["latitude"],
                "longitude": row["longitude"],
            }

        counts: dict = {}
        for row in self._rows:
            counts[row["reminder_id"]] = counts.get(row["reminder_id"], 0) + 1
        anomalies = set(a for a in self._pre_anomalies if isinstance(a, str))
        anomalies |= {rid for rid, n in counts.items() if n > 1}

        seed_rows = {}
        new_rows = []
        for row in self._rows:
            if row["_origin"] == "seed" and row["reminder_id"] not in seed_rows:
                seed_rows[row["reminder_id"]] = public(row)
            else:
                new_rows.append(public(row))
        seed = {rid: seed_rows[rid] for rid in self._seed_order if rid in seed_rows}
        new_rows.sort(key=_new_sort_key)
        cols = (self._state or {}).get("REMINDER", {}).get("columns") or list(COLUMNS)
        return {
            "columns": list(cols),
            "id_anomalies": sorted(anomalies),
            "new": new_rows,
            "seed": seed,
        }

    # ---------------------------------------------------------------- dispatch
    def call(self, tool, args=None) -> dict:
        shown_args = args
        try:
            shown_args = copy.deepcopy(args) if args is not None else {}
        except Exception:
            shown_args = args
        try:
            if not isinstance(tool, str) or tool not in _SCHEMAS:
                return _err(tool, shown_args, f"Unknown tool '{tool}': not part of this unit's surface")
            if self._state is None:
                return _err(tool, shown_args, "RuntimeError: environment not reset; call reset(task_id) first")
            if args is None:
                args = {}
            if not isinstance(args, dict):
                return _err(tool, shown_args, "TypeError: tool arguments must be a JSON object")
            parsed = _validate(tool, args)
            result = getattr(self, "_t_" + tool)(**parsed)
            json.dumps(result)  # guarantee JSON-serialisable
            return {"tool": tool, "args": shown_args, "ok": True, "result": result, "error": None}
        except ToolError as e:
            return _err(tool, shown_args, str(e))
        except Exception as e:  # never crash
            return _err(tool, shown_args, f"{type(e).__name__}: {e}")

    # ---------------------------------------------------------------- helpers
    def _find(self, rid: str) -> list[int]:
        return [i for i, r in enumerate(self._rows) if r["reminder_id"] == rid]

    def _next_id(self) -> str:
        existing = {r["reminder_id"] for r in self._rows} | set(self._seed_order)
        while True:
            n = self._id_counter
            self._id_counter += 1
            rid = _FIXED_NEW_IDS[n] if n < len(_FIXED_NEW_IDS) else str(uuid.uuid5(_ID_NAMESPACE, f"new-{n}"))
            if rid not in existing:
                return rid

    @staticmethod
    def _public(row: dict) -> dict:
        return {c: row[c] for c in COLUMNS}

    # ---------------------------------------------------------------- reminder tools
    def _t_add_reminder(self, content, reminder_timestamp, latitude=None, longitude=None):
        if not content.strip():
            raise ToolError("ValueError", "Parameter 'content' must be a non-empty string.")
        if (latitude is None) != (longitude is None):
            raise ToolError("ValueError", "latitude and longitude must be provided together.")
        rid = self._next_id()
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

    def _t_modify_reminder(self, reminder_id, content=_NOT_GIVEN, reminder_timestamp=_NOT_GIVEN,
                           latitude=_NOT_GIVEN, longitude=_NOT_GIVEN):
        if all(v is _NOT_GIVEN for v in (content, reminder_timestamp, latitude, longitude)):
            raise ToolError(
                "ValueError",
                "No update information given. At least one new field should be provided among "
                "[content, reminder_timestamp, latitude, longitude] in order to modify reminder",
            )
        idx = self._find(reminder_id)
        if not idx:
            raise ToolError("NoDataError", f"No db entries matching the condition reminder_id == '{reminder_id}'")
        if len(idx) > 1:
            raise ToolError("DuplicateError", f"Multiple db entries found with reminder_id == '{reminder_id}'")
        if content is not _NOT_GIVEN and not content.strip():
            raise ToolError("ValueError", "Parameter 'content' must be a non-empty string.")
        if (latitude is _NOT_GIVEN) != (longitude is _NOT_GIVEN):
            raise ToolError("ValueError", "latitude and longitude must be provided together.")
        if latitude is not _NOT_GIVEN and (latitude is None) != (longitude is None):
            raise ToolError("ValueError", "latitude and longitude must both be numbers or both be null.")
        row = self._rows.pop(idx[0])
        if content is not _NOT_GIVEN:
            row["content"] = content
        if reminder_timestamp is not _NOT_GIVEN:
            row["reminder_timestamp"] = float(reminder_timestamp)
        if latitude is not _NOT_GIVEN:
            row["latitude"] = latitude
            row["longitude"] = longitude
        row["creation_timestamp"] = float(self._now)
        self._rows.append(row)  # updated rows move to the end of the table
        return None

    def _t_search_reminder(self, reminder_id=_NOT_GIVEN, content=_NOT_GIVEN,
                           creation_timestamp_lowerbound=_NOT_GIVEN, creation_timestamp_upperbound=_NOT_GIVEN,
                           reminder_timestamp_lowerbound=_NOT_GIVEN, reminder_timestamp_upperbound=_NOT_GIVEN,
                           latitude=_NOT_GIVEN, longitude=_NOT_GIVEN):
        crit = (reminder_id, content, creation_timestamp_lowerbound, creation_timestamp_upperbound,
                reminder_timestamp_lowerbound, reminder_timestamp_upperbound, latitude, longitude)
        if all(v is _NOT_GIVEN for v in crit):
            raise ToolError(
                "ValueError",
                "No search criteria are given. At least one search criteria should be provided among "
                "('reminder_id', 'content', 'creation_timestamp', 'creation_timestamp', 'reminder_timestamp', "
                "'reminder_timestamp', 'latitude', 'longitude')",
            )
        hits = []
        for pos, row in enumerate(self._rows):
            if reminder_id is not _NOT_GIVEN and row["reminder_id"] != reminder_id:
                continue
            score = 0.0
            if content is not _NOT_GIVEN:
                score = fuzzy_score(content, row["content"] if isinstance(row["content"], str) else "")
                if score < FUZZY_THRESHOLD:
                    continue
            ct, rt = row["creation_timestamp"], row["reminder_timestamp"]
            if creation_timestamp_lowerbound is not _NOT_GIVEN and not (_num(ct) and ct >= creation_timestamp_lowerbound):
                continue
            if creation_timestamp_upperbound is not _NOT_GIVEN and not (_num(ct) and ct <= creation_timestamp_upperbound):
                continue
            if reminder_timestamp_lowerbound is not _NOT_GIVEN and not (_num(rt) and rt >= reminder_timestamp_lowerbound):
                continue
            if reminder_timestamp_upperbound is not _NOT_GIVEN and not (_num(rt) and rt <= reminder_timestamp_upperbound):
                continue
            if latitude is not _NOT_GIVEN and not (_num(row["latitude"]) and abs(row["latitude"] - latitude) <= 1e-9):
                continue
            if longitude is not _NOT_GIVEN and not (_num(row["longitude"]) and abs(row["longitude"] - longitude) <= 1e-9):
                continue
            hits.append((-score, pos, row))
        if content is not _NOT_GIVEN:
            hits.sort(key=lambda h: (h[0], h[1]))
        return [self._public(h[2]) for h in hits]

    def _t_remove_reminder(self, reminder_id):
        idx = self._find(reminder_id)
        if not idx:
            raise ToolError("NoDataError", f"No db entries matching the condition reminder_id == '{reminder_id}'")
        if len(idx) > 1:
            raise ToolError("DuplicateError", f"Multiple db entries found with reminder_id == '{reminder_id}'")
        self._rows.pop(idx[0])
        return reminder_id

    # ---------------------------------------------------------------- utility tools
    def _t_get_current_timestamp(self):
        return float(self._now)

    def _t_get_current_location(self):
        settings = (self._state or {}).get("SETTING")
        setting = settings[0] if isinstance(settings, list) and settings else (settings if isinstance(settings, dict) else None)
        if not isinstance(setting, dict):
            raise ToolError("NoDataError", "No device setting found")
        if not setting.get("location_service"):
            raise ToolError(
                "PermissionError",
                "Location service is not enabled. Current location cannot be accessed.",
            )
        lat, lon = setting.get("latitude"), setting.get("longitude")
        if not (_num(lat) and _num(lon)):
            raise ToolError("NoDataError", "Current location is unavailable")
        return {"latitude": lat, "longitude": lon}

    def _t_timestamp_to_datetime_info(self, timestamp):
        local = ts_to_local(timestamp)
        return {
            "year": local.year,
            "month": local.month,
            "day": local.day,
            "hour": local.hour,
            "minute": local.minute,
            "second": local.second,
            "isoweekday": local.isoweekday(),
        }

    def _t_datetime_info_to_timestamp(self, year, month, day, hour, minute, second):
        checks = (("year", year, 1970, 2049), ("month", month, 1, 12), ("hour", hour, 0, 23),
                  ("minute", minute, 0, 59), ("second", second, 0, 59))
        for name, v, lo, hi in checks:
            if not lo <= v <= hi:
                raise ToolError("ValueError", f"Parameter '{name}' must be within [{lo}, {hi}], got {v}.")
        try:
            local = _dt.datetime(year, month, day, hour, minute, second)
        except ValueError as e:
            raise ToolError("ValueError", str(e))
        ts = local_to_ts(local)
        if not TS_MIN <= ts <= TS_MAX:
            raise ToolError("ValueError", "Resulting timestamp is outside the valid range.")
        return ts

    def _t_shift_timestamp(self, timestamp, weeks=0, days=0, hours=0, minutes=0, seconds=0):
        try:
            local = ts_to_local(timestamp) + _dt.timedelta(weeks=weeks, days=days)
            base = local_to_ts(local)
            result = base + hours * 3600 + minutes * 60 + seconds
        except (OverflowError, ValueError) as e:
            raise ToolError("ValueError", f"Shifted timestamp is out of range: {e}")
        if not TS_MIN <= result <= TS_MAX:
            raise ToolError("ValueError", "Shifted timestamp is outside the valid range.")
        return float(result)


def _num(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _new_sort_key(row: dict):
    def k(v):
        if v is None:
            return (0, 0.0, "")
        if _num(v):
            return (1, float(v), "")
        return (2, 0.0, str(v))

    return (
        str(row.get("content")),
        k(row.get("creation_timestamp")),
        k(row.get("latitude")),
        k(row.get("longitude")),
        k(row.get("reminder_timestamp")),
    )


def _err(tool, args, message: str) -> dict:
    return {"tool": tool, "args": args, "ok": False, "result": None, "error": message}
