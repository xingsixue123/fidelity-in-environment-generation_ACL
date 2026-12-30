"""Simulated reminder app + date/time + location tools (stdlib only, deterministic).

Usage:
    env = Env()
    env.reset("t01_add_passport_date")
    env.call("get_current_timestamp", {})
    env.state()
"""
from __future__ import annotations

import copy
import difflib
import hashlib
import json
import math
import os
import random
import uuid
from datetime import datetime, timedelta, timezone

# --------------------------------------------------------------------------------------
# Constants
# --------------------------------------------------------------------------------------
NOW = 1778862600.0  # Fri 2026-05-15 09:30:00 America/Los_Angeles (PDT), frozen
TS_MIN = 315529200.0
TS_MAX = 2524604400.0
LAT_MIN, LAT_MAX = -90, 90
LON_MIN, LON_MAX = -180, 180

DEFAULT_PRE_STATES = (
    "<data>/pre_states"
)

TASK_FILES = {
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
_SEED_FIELD_ORDER = ["content", "creation_timestamp", "latitude", "longitude", "reminder_timestamp"]
_NEW_FIELD_ORDER = ["content", "creation_timestamp", "reminder_timestamp", "latitude", "longitude"]


class _NotGiven:
    def __repr__(self) -> str:
        return "NOT_GIVEN"


NOT_GIVEN = _NotGiven()


class ToolError(Exception):
    """Carries an already formatted '<ExceptionType>: <message>' text."""

    def __init__(self, text: str):
        super().__init__(text)
        self.text = text


# --------------------------------------------------------------------------------------
# Time zone: America/Los_Angeles (zoneinfo if available, else built-in US rules)
# --------------------------------------------------------------------------------------
_EPOCH_NAIVE = datetime(1970, 1, 1)
_EPOCH_UTC = datetime(1970, 1, 1, tzinfo=timezone.utc)

try:  # pragma: no cover - depends on the host
    from zoneinfo import ZoneInfo

    _TZ = ZoneInfo("America/Los_Angeles")
    # sanity check that the tz database is usable and correct for the task period
    if (datetime(2026, 5, 15, 9, 30, tzinfo=_TZ) - _EPOCH_UTC).total_seconds() != NOW:
        _TZ = None
except Exception:  # pragma: no cover
    _TZ = None


def _nth_sunday(year: int, month: int, n: int) -> datetime:
    d = datetime(year, month, 1)
    d += timedelta(days=(6 - d.weekday()) % 7)
    return d + timedelta(weeks=n - 1)


def _last_sunday(year: int, month: int) -> datetime:
    d = datetime(year + (month == 12), month % 12 + 1, 1) - timedelta(days=1)
    return d - timedelta(days=(d.weekday() + 1) % 7)


def _dst_bounds_local(year: int):
    """DST start/end as naive local wall times (start in PST, end in PDT), or None."""
    if year >= 2007:
        start, end = _nth_sunday(year, 3, 2), _nth_sunday(year, 11, 1)
    elif year >= 1987:
        start, end = _nth_sunday(year, 4, 1), _last_sunday(year, 10)
    elif year >= 1967:
        start, end = _last_sunday(year, 4), _last_sunday(year, 10)
    else:
        return None
    return start.replace(hour=2), end.replace(hour=2)


def _fallback_offset_for_utc(utc_naive: datetime) -> timedelta:
    b = _dst_bounds_local(utc_naive.year)
    if b is None:
        return timedelta(hours=-8)
    start_utc = b[0] + timedelta(hours=8)
    end_utc = b[1] + timedelta(hours=7)
    return timedelta(hours=-7) if start_utc <= utc_naive < end_utc else timedelta(hours=-8)


def _local_from_ts(ts: int) -> datetime:
    """POSIX seconds (int) -> naive local wall-clock datetime in America/Los_Angeles."""
    if _TZ is not None:
        return (_EPOCH_UTC + timedelta(seconds=ts)).astimezone(_TZ).replace(tzinfo=None)
    utc = _EPOCH_NAIVE + timedelta(seconds=ts)
    return utc + _fallback_offset_for_utc(utc)


def _ts_from_local(local: datetime) -> int:
    """Naive local wall-clock -> POSIX seconds; fold=0 semantics for ambiguous/skipped times."""
    if _TZ is not None:
        off = local.replace(tzinfo=_TZ, fold=0).utcoffset()
        td = (local - _EPOCH_NAIVE) - off
        return td.days * 86400 + td.seconds
    base = (local - _EPOCH_NAIVE)
    base_s = base.days * 86400 + base.seconds
    cand_dst = base_s + 7 * 3600
    cand_std = base_s + 8 * 3600
    ok_dst = _local_from_ts(cand_dst) == local.replace(microsecond=0)
    ok_std = _local_from_ts(cand_std) == local.replace(microsecond=0)
    if ok_dst:
        return cand_dst  # valid in DST (or ambiguous: fold=0 -> the earlier, DST, instant)
    if ok_std:
        return cand_std
    return cand_std  # skipped wall time: use the offset in force before the transition (PST)


# --------------------------------------------------------------------------------------
# Fuzzy matching (pure-python port of rapidfuzz fuzz.WRatio + utils.default_process)
# --------------------------------------------------------------------------------------
def default_process(s: str) -> str:
    return "".join(ch if ch.isalnum() else " " for ch in s).strip().lower()


def _lcs_len(a: str, b: str) -> int:
    if not a or not b:
        return 0
    if len(a) > len(b):
        a, b = b, a
    masks: dict = {}
    for i, ch in enumerate(a):
        masks[ch] = masks.get(ch, 0) | (1 << i)
    full = (1 << len(a)) - 1
    v = full
    for ch in b:
        u = v & masks.get(ch, 0)
        v = ((v + u) | (v - u)) & full
    return len(a) - bin(v).count("1")


def _ratio(s1: str, s2: str) -> float:
    lensum = len(s1) + len(s2)
    if lensum == 0:
        return 100.0
    dist = lensum - 2 * _lcs_len(s1, s2)
    return 100.0 * (1.0 - dist / lensum)


def _partial_short_needle(s1: str, s2: str) -> float:
    # len(s1) <= len(s2)
    len1, len2 = len(s1), len(s2)
    chars = set(s1)
    best = 0.0
    for i in range(1, len1):
        if s2[i - 1] not in chars:
            continue
        r = _ratio(s1, s2[:i])
        if r > best:
            best = r
            if best == 100.0:
                return best
    for i in range(len2 - len1):
        if s2[i + len1 - 1] not in chars:
            continue
        r = _ratio(s1, s2[i:i + len1])
        if r > best:
            best = r
            if best == 100.0:
                return best
    for i in range(len2 - len1, len2):
        if s2[i] not in chars:
            continue
        r = _ratio(s1, s2[i:])
        if r > best:
            best = r
            if best == 100.0:
                return best
    return best


def _partial_long_needle(s1: str, s2: str) -> float:
    len1, len2 = len(s1), len(s2)
    blocks = difflib.SequenceMatcher(None, s1, s2, autojunk=False).get_matching_blocks()
    for b in blocks:
        if b.size == len1:
            return 100.0
    best = 0.0
    for b in blocks:
        start = max(0, b.b - b.a)
        end = min(len2, start + len1)
        r = _ratio(s1, s2[start:end])
        if r > best:
            best = r
    return best


def _impl_partial(shorter: str, longer: str) -> float:
    if len(shorter) <= 64:
        return _partial_short_needle(shorter, longer)
    return _partial_long_needle(shorter, longer)


def _partial_ratio(s1: str, s2: str) -> float:
    if not s1 and not s2:
        return 100.0
    if not s1 or not s2:
        return 0.0
    len1, len2 = len(s1), len(s2)
    shorter, longer = (s2, s1) if len1 > len2 else (s1, s2)
    res = _impl_partial(shorter, longer)
    if res != 100.0 and len1 == len2:
        res = max(res, _impl_partial(longer, shorter))
    return res


def _token_sort_ratio(s1: str, s2: str) -> float:
    return _ratio(" ".join(sorted(s1.split())), " ".join(sorted(s2.split())))


def _token_set_ratio(s1: str, s2: str) -> float:
    if not s1 or not s2:
        return 0.0
    ta, tb = set(s1.split()), set(s2.split())
    if not ta or not tb:
        return 0.0
    inter = ta & tb
    dab = ta - tb
    dba = tb - ta
    if inter and (not dab or not dba):
        return 100.0
    ab = " ".join(sorted(dab))
    ba = " ".join(sorted(dba))
    sect_len = len(" ".join(sorted(inter)))
    sect_ab_len = sect_len + (sect_len != 0) + len(ab)
    sect_ba_len = sect_len + (sect_len != 0) + len(ba)
    total = sect_ab_len + sect_ba_len
    dist = len(ab) + len(ba) - 2 * _lcs_len(ab, ba)
    result = 100.0 * (1.0 - dist / total) if total else 100.0
    if not sect_len:
        return result
    r_ab = 100.0 * (1.0 - ((sect_len != 0) + len(ab)) / (sect_len + sect_ab_len))
    r_ba = 100.0 * (1.0 - ((sect_len != 0) + len(ba)) / (sect_len + sect_ba_len))
    return max(result, r_ab, r_ba)


def _token_ratio(s1: str, s2: str) -> float:
    return max(_token_set_ratio(s1, s2), _token_sort_ratio(s1, s2))


def _partial_token_ratio(s1: str, s2: str) -> float:
    if not s1 or not s2:
        return 0.0
    sa, sb = s1.split(), s2.split()
    ta, tb = set(sa), set(sb)
    if ta & tb:
        return 100.0
    dab, dba = ta - tb, tb - ta
    result = _partial_ratio(" ".join(sorted(sa)), " ".join(sorted(sb)))
    if len(sa) == len(dab) and len(sb) == len(dba):
        return result
    return max(result, _partial_ratio(" ".join(sorted(dab)), " ".join(sorted(dba))))


def wratio(s1: str, s2: str) -> float:
    """fuzz.WRatio on already processed strings."""
    if not s1 or not s2:
        return 0.0
    unbase = 0.95
    len1, len2 = len(s1), len(s2)
    len_ratio = len1 / len2 if len1 > len2 else len2 / len1
    end_ratio = _ratio(s1, s2)
    if len_ratio < 1.5:
        return max(end_ratio, _token_ratio(s1, s2) * unbase)
    partial_scale = 0.9 if len_ratio < 8.0 else 0.6
    end_ratio = max(end_ratio, _partial_ratio(s1, s2) * partial_scale)
    return max(end_ratio, _partial_token_ratio(s1, s2) * unbase * partial_scale)


# --------------------------------------------------------------------------------------
# Argument validation
# --------------------------------------------------------------------------------------
# kind codes: "str", "float", "int", "opt_float" (float|None), "str_ng" (str|NotGiven),
# "float_ng" (float|NotGiven), "float_none_ng" (float|None|NotGiven)
_ANNOT = {
    "str": "<class 'str'>",
    "float": "<class 'float'>",
    "int": "<class 'int'>",
    "opt_float": "typing.Optional[float]",
    "str_ng": "typing.Union[str, tool_sandbox.common.utils.NotGiven]",
    "float_ng": "typing.Union[float, tool_sandbox.common.utils.NotGiven]",
    "float_none_ng": "typing.Union[float, NoneType, tool_sandbox.common.utils.NotGiven]",
}

# tool -> list of (name, kind, required, default)
_SIGNATURES = {
    "add_reminder": [
        ("content", "str", True, None),
        ("reminder_timestamp", "float", True, None),
        ("latitude", "opt_float", False, None),
        ("longitude", "opt_float", False, None),
    ],
    "modify_reminder": [
        ("reminder_id", "str", True, None),
        ("content", "str_ng", False, NOT_GIVEN),
        ("reminder_timestamp", "float_ng", False, NOT_GIVEN),
        ("latitude", "float_none_ng", False, NOT_GIVEN),
        ("longitude", "float_none_ng", False, NOT_GIVEN),
    ],
    "search_reminder": [
        ("reminder_id", "str_ng", False, NOT_GIVEN),
        ("content", "str_ng", False, NOT_GIVEN),
        ("creation_timestamp_lowerbound", "float_ng", False, NOT_GIVEN),
        ("creation_timestamp_upperbound", "float_ng", False, NOT_GIVEN),
        ("reminder_timestamp_lowerbound", "float_ng", False, NOT_GIVEN),
        ("reminder_timestamp_upperbound", "float_ng", False, NOT_GIVEN),
        ("latitude", "float_ng", False, NOT_GIVEN),
        ("longitude", "float_ng", False, NOT_GIVEN),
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

_TYPE_CHECKED = {name for name in _SIGNATURES if name != "get_current_location"}


def _coerce(name: str, kind: str, value):
    """Return the value converted per the owner's rules, or raise ToolError."""
    t = type(value)
    if kind in ("str", "str_ng"):
        if t is str:
            return value
    elif kind in ("float", "float_ng"):
        if t in (float, int, bool):
            return float(value)
    elif kind in ("opt_float", "float_none_ng"):
        if value is None:
            return None
        if t in (float, int, bool):
            return float(value)
    elif kind == "int":
        if t in (int, bool):
            return int(value)
    raise ToolError(
        f"TypeError: Parameter '{name}' is of type '{t}', but expected '{_ANNOT[kind]}'."
    )


def _bind(tool: str, args: dict) -> dict:
    sig = _SIGNATURES[tool]
    names = [p[0] for p in sig]
    for pname, _kind, required, _default in sig:
        if required and pname not in args:
            raise ToolError(f"TypeError: missing a required argument: '{pname}'")
    for k in args:
        if k not in names:
            raise ToolError(f"TypeError: got an unexpected keyword argument '{k}'")
    bound = {}
    for pname, kind, _required, default in sig:
        if pname in args:
            v = args[pname]
            bound[pname] = _coerce(pname, kind, v) if tool in _TYPE_CHECKED else v
        else:
            bound[pname] = default
    return bound


def _fmt_bound(v) -> str:
    return repr(v)


def _check_range(name: str, value, lo, hi):
    if value is None or value is NOT_GIVEN:
        return
    # NaN passes (comparisons are False); +-inf are rejected
    if value < lo:
        raise ToolError(
            f"ValueError: Parameter '{name}' is smaller than its valid range minimum of {_fmt_bound(lo)}."
        )
    if value > hi:
        raise ToolError(
            f"ValueError: Parameter '{name}' is larger than its valid range maximum of {_fmt_bound(hi)}."
        )


def _check_ts(name, value):
    _check_range(name, value, TS_MIN, TS_MAX)


def _has_lone_surrogate(s: str) -> bool:
    return any(0xD800 <= ord(c) <= 0xDFFF for c in s)


_PANIC = (
    "PanicException: called `Result::unwrap()` on an `Err` value: "
    "PyErr { type: <class 'UnicodeEncodeError'>, value: UnicodeEncodeError('utf-8', "
    "<content>, 0, 1, 'surrogates not allowed'), traceback: None }"
)


def _jsonable_copy(x):
    try:
        return copy.deepcopy(x)
    except Exception:
        return x


# --------------------------------------------------------------------------------------
# Environment
# --------------------------------------------------------------------------------------
class Env:
    TOOLS = tuple(_SIGNATURES.keys())

    def __init__(self):
        self._loaded = False
        self._task_id = None
        self._pre = None
        self._rows: list = []  # table rows in table order (dicts incl. reminder_id)
        self._seed_ids: list = []  # seed ids in pre-state order
        self._seed_set: set = set()
        self._rng = random.Random(0)

    # ---------------------------------------------------------------- loading
    @staticmethod
    def _pre_states_dir() -> str:
        return os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES

    def _task_file(self, task_id: str) -> str:
        d = self._pre_states_dir()
        rel = None
        idx_path = os.path.join(os.path.dirname(os.path.normpath(d)), "pre_state_index.json")
        try:
            with open(idx_path, "r", encoding="utf-8") as f:
                idx = json.load(f)
            if isinstance(idx, dict) and isinstance(idx.get(task_id), str):
                rel = idx[task_id]
        except Exception:
            rel = None
        if rel is None:
            rel = TASK_FILES.get(task_id)
        if rel is None:
            raise KeyError(f"Unknown task_id {task_id!r}")
        return os.path.join(d, os.path.basename(rel))

    def reset(self, task_id: str) -> None:
        path = self._task_file(task_id)
        with open(path, "r", encoding="utf-8") as f:
            pre = json.load(f)
        self._pre = pre
        self._task_id = task_id
        rem = pre.get("REMINDER", {})
        self._rows = []
        self._seed_ids = []
        for rid, rec in rem.get("seed", {}).items():
            self._seed_ids.append(rid)
            row = {"reminder_id": rid}
            for c in REMINDER_COLUMNS[1:]:
                row[c] = copy.deepcopy(rec.get(c))
            self._rows.append(row)
        self._seed_set = set(self._seed_ids)
        # rows already listed as new / anomalies in a pre-state (none in this spec)
        for i, rec in enumerate(rem.get("new", []) or []):
            row = {"reminder_id": rec.get("reminder_id") or f"pre-new-{i}"}
            for c in REMINDER_COLUMNS[1:]:
                row[c] = copy.deepcopy(rec.get(c))
            self._rows.append(row)
        for rec in rem.get("id_anomalies", []) or []:
            if isinstance(rec, dict) and "reminder_id" in rec:
                row = {"reminder_id": rec["reminder_id"]}
                for c in REMINDER_COLUMNS[1:]:
                    row[c] = copy.deepcopy(rec.get(c))
                self._rows.append(row)
        seed = int.from_bytes(hashlib.sha256(task_id.encode("utf-8")).digest()[:8], "big")
        self._rng = random.Random(seed)
        self._loaded = True

    # ---------------------------------------------------------------- state
    def state(self) -> dict:
        if not self._loaded:
            return {}
        pre = self._pre
        out = {}
        for key in pre:
            if key != "REMINDER":
                out[key] = copy.deepcopy(pre[key])
        seed_out = {}
        new_out = []
        anomalies = []
        seen = set()
        by_id_first = {}
        for row in self._rows:
            rid = row["reminder_id"]
            if rid in seen:
                rec = {c: row[c] for c in REMINDER_COLUMNS}
                anomalies.append(copy.deepcopy(rec))
                continue
            seen.add(rid)
            by_id_first[rid] = row
        for rid in self._seed_ids:  # seed keys in seed order, independent of table order
            row = by_id_first.get(rid)
            if row is not None:
                seed_out[rid] = {c: copy.deepcopy(row[c]) for c in _SEED_FIELD_ORDER}
        for row in self._rows:
            rid = row["reminder_id"]
            if rid in self._seed_set or by_id_first.get(rid) is not row:
                continue
            new_out.append({c: copy.deepcopy(row[c]) for c in _NEW_FIELD_ORDER})
        pre_rem = pre.get("REMINDER", {})
        rem_out = {
            "columns": copy.deepcopy(pre_rem.get("columns", list(REMINDER_COLUMNS))),
            "id_anomalies": anomalies,
            "new": new_out,
            "seed": seed_out,
        }
        ordered = {}
        for key in pre:
            ordered[key] = rem_out if key == "REMINDER" else out[key]
        if "REMINDER" not in ordered:
            ordered["REMINDER"] = rem_out
        return ordered

    # ---------------------------------------------------------------- dispatch
    def call(self, tool, args=None) -> dict:
        echo_args = _jsonable_copy(args) if args is not None else {}
        entry = {"tool": tool, "args": echo_args, "ok": False, "result": None, "error": None}
        try:
            if not isinstance(tool, str) or tool not in _SIGNATURES:
                entry["error"] = f"Unknown tool '{tool}': not part of this unit's surface"
                return entry
            if not self._loaded:
                entry["error"] = "RuntimeError: No task loaded; call reset(task_id) first."
                return entry
            if args is None:
                args = {}
            if not isinstance(args, dict):
                entry["error"] = (
                    f"TypeError: arguments must be a JSON object, got '{type(args)}'"
                )
                return entry
            for k in args:
                if not isinstance(k, str):
                    entry["error"] = f"TypeError: keywords must be strings, got {k!r}"
                    return entry
            bound = _bind(tool, args)
            result = getattr(self, "_t_" + tool)(**bound)
            entry["ok"] = True
            entry["result"] = result
        except ToolError as e:
            entry["error"] = e.text
        except OverflowError:
            entry["error"] = "OverflowError: date value out of range"
        except Exception as e:  # never crash
            entry["error"] = f"{type(e).__name__}: {e}"
        return entry

    # ---------------------------------------------------------------- helpers
    def _new_id(self) -> str:
        existing = {r["reminder_id"] for r in self._rows} | self._seed_set
        while True:
            rid = str(uuid.UUID(int=self._rng.getrandbits(128), version=4))
            if rid not in existing:
                return rid

    @staticmethod
    def _row_out(row: dict) -> dict:
        return {c: copy.deepcopy(row[c]) for c in REMINDER_COLUMNS}

    # ---------------------------------------------------------------- tools
    def _t_add_reminder(self, content, reminder_timestamp, latitude=None, longitude=None):
        _check_ts("reminder_timestamp", reminder_timestamp)
        _check_range("latitude", latitude, LAT_MIN, LAT_MAX)
        _check_range("longitude", longitude, LON_MIN, LON_MAX)
        if _has_lone_surrogate(content):
            raise ToolError(_PANIC)
        rid = self._new_id()
        self._rows.append(
            {
                "reminder_id": rid,
                "content": content,
                "creation_timestamp": NOW,
                "reminder_timestamp": reminder_timestamp,
                "latitude": latitude,
                "longitude": longitude,
            }
        )
        return rid

    def _t_modify_reminder(self, reminder_id, content=NOT_GIVEN, reminder_timestamp=NOT_GIVEN,
                           latitude=NOT_GIVEN, longitude=NOT_GIVEN):
        _check_ts("reminder_timestamp", reminder_timestamp)
        _check_range("latitude", latitude, LAT_MIN, LAT_MAX)
        _check_range("longitude", longitude, LON_MIN, LON_MAX)
        if all(v is NOT_GIVEN for v in (content, reminder_timestamp, latitude, longitude)):
            raise ToolError(
                "ValueError: No update information given. At least one of content, "
                "reminder_timestamp, latitude, longitude must be provided."
            )
        idxs = [i for i, r in enumerate(self._rows) if r["reminder_id"] == reminder_id]
        if not idxs:
            raise ToolError(f"NoDataError: No db entry matching reminder_id='{reminder_id}' found")
        if len(idxs) > 1:
            raise ToolError(
                f"DuplicateError: Multiple db entries matching reminder_id='{reminder_id}' found"
            )
        row = self._rows.pop(idxs[0])
        if content is not NOT_GIVEN and _has_lone_surrogate(content):
            raise ToolError(_PANIC)  # row stays deleted (owner-specified behaviour)
        new_row = dict(row)
        if content is not NOT_GIVEN:
            new_row["content"] = content
        if reminder_timestamp is not NOT_GIVEN:
            new_row["reminder_timestamp"] = reminder_timestamp
        if latitude is not NOT_GIVEN:
            new_row["latitude"] = latitude
        if longitude is not NOT_GIVEN:
            new_row["longitude"] = longitude
        new_row["creation_timestamp"] = NOW
        self._rows.append(new_row)
        return None

    def _t_search_reminder(self, reminder_id=NOT_GIVEN, content=NOT_GIVEN,
                           creation_timestamp_lowerbound=NOT_GIVEN,
                           creation_timestamp_upperbound=NOT_GIVEN,
                           reminder_timestamp_lowerbound=NOT_GIVEN,
                           reminder_timestamp_upperbound=NOT_GIVEN,
                           latitude=NOT_GIVEN, longitude=NOT_GIVEN):
        _check_ts("creation_timestamp_lowerbound", creation_timestamp_lowerbound)
        _check_ts("creation_timestamp_upperbound", creation_timestamp_upperbound)
        _check_ts("reminder_timestamp_lowerbound", reminder_timestamp_lowerbound)
        _check_ts("reminder_timestamp_upperbound", reminder_timestamp_upperbound)
        _check_range("latitude", latitude, LAT_MIN, LAT_MAX)
        _check_range("longitude", longitude, LON_MIN, LON_MAX)
        crit = (reminder_id, content, creation_timestamp_lowerbound, creation_timestamp_upperbound,
                reminder_timestamp_lowerbound, reminder_timestamp_upperbound, latitude, longitude)
        if all(v is NOT_GIVEN for v in crit):
            raise ToolError(
                "ValueError: No search criteria are given. At least one search criterion "
                "must be provided."
            )
        rows = list(self._rows)
        if content is not NOT_GIVEN:
            q = default_process(content)
            scored = []
            for i, r in enumerate(rows):
                c = r.get("content")
                s = wratio(q, default_process(c)) if isinstance(c, str) else 0.0
                if s >= 50:
                    scored.append((s, i, r))
            scored.sort(key=lambda t: (-t[0], t[1]))
            rows = [t[2] for t in scored]

        def _num(v):
            return isinstance(v, (int, float)) and not isinstance(v, bool)

        out = []
        for r in rows:
            if reminder_id is not NOT_GIVEN and r["reminder_id"] != reminder_id:
                continue
            ct, rt = r.get("creation_timestamp"), r.get("reminder_timestamp")
            if creation_timestamp_lowerbound is not NOT_GIVEN and not (_num(ct) and ct >= creation_timestamp_lowerbound):
                continue
            if creation_timestamp_upperbound is not NOT_GIVEN and not (_num(ct) and ct <= creation_timestamp_upperbound):
                continue
            if reminder_timestamp_lowerbound is not NOT_GIVEN and not (_num(rt) and rt >= reminder_timestamp_lowerbound):
                continue
            if reminder_timestamp_upperbound is not NOT_GIVEN and not (_num(rt) and rt <= reminder_timestamp_upperbound):
                continue
            if latitude is not NOT_GIVEN and not (_num(r.get("latitude")) and r["latitude"] == latitude):
                continue
            if longitude is not NOT_GIVEN and not (_num(r.get("longitude")) and r["longitude"] == longitude):
                continue
            out.append(self._row_out(r))
        return out

    def _t_remove_reminder(self, reminder_id):
        idxs = [i for i, r in enumerate(self._rows) if r["reminder_id"] == reminder_id]
        if not idxs:
            addr = int.from_bytes(hashlib.sha256(reminder_id.encode("utf-8", "surrogatepass")).digest()[:5], "big")
            raise ToolError(
                "NoDataError: No db entry matching predicate=<Expr ['[(col(\"reminder_id\")) == "
                f"(String({reminder_id}))]'] at 0x7F{addr:010X}> found"
            )
        self._rows = [r for r in self._rows if r["reminder_id"] != reminder_id]
        return reminder_id

    def _t_get_current_timestamp(self):
        return NOW

    def _t_timestamp_to_datetime_info(self, timestamp):
        _check_ts("timestamp", timestamp)
        secs = math.floor(timestamp)  # NaN -> ValueError (returned as error)
        dt = _local_from_ts(secs)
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
        dt = datetime(year, month, day, hour, minute, second)
        return float(_ts_from_local(dt))

    def _t_shift_timestamp(self, timestamp, weeks=0, days=0, hours=0, minutes=0, seconds=0):
        _check_ts("timestamp", timestamp)
        ip = math.floor(timestamp)
        frac = timestamp - ip
        local = _local_from_ts(ip)
        try:
            shifted = local + timedelta(weeks=weeks, days=days, hours=hours, minutes=minutes,
                                        seconds=seconds)
        except (OverflowError, ValueError):
            raise ToolError("OverflowError: date value out of range")
        return float(_ts_from_local(shifted)) + frac

    def _t_get_current_location(self):
        settings = self._pre.get("SETTING") or []
        if not settings:
            raise ToolError("PermissionError: Location service is not enabled.")
        s = settings[0]
        if not s.get("location_service"):
            raise ToolError("PermissionError: Location service is not enabled.")
        return {"latitude": s.get("latitude"), "longitude": s.get("longitude")}


__all__ = ["Env", "NOW", "wratio", "default_process"]
