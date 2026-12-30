"""Simulated phone (reminder app + date/time + location utilities) for agent evaluation.

Python standard library only (runs on 3.10+).  Deterministic: the clock is frozen at
NOW = 1778862600.0 (Fri 2026-05-15 09:30:00 America/Los_Angeles, PDT) and generated
reminder ids come from a per-episode seeded RNG.

    env = Env()
    env.reset("t01_add_passport_date")
    env.call("get_current_timestamp", {})   # -> {"tool","args","ok","result","error"}
    env.state()                              # same structure as the pre-state files
"""

from __future__ import annotations

import copy
import json
import math
import os
import random
import uuid
from datetime import date, datetime, timedelta, tzinfo

# --------------------------------------------------------------------------- constants

NOW = 1778862600.0  # frozen device clock (Fri 2026-05-15 09:30:00 PDT)
TS_MIN = 315529200.0
TS_MAX = 2524604400.0
LAT_MIN, LAT_MAX = -90.0, 90.0
LON_MIN, LON_MAX = -180.0, 180.0
FUZZY_CUTOFF = 50.0

DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)

# Copy of pre_state_index.json (used when no index file can be found).
TASK_FILES = {
    t: "pre_states/state_000.json"
    for t in (
        "t01_add_passport_date",
        "t02_add_tomorrow_5pm_milk",
        "t03_add_weekday_recycling",
        "t04_add_in_two_hours_laundry",
        "t05_add_tomorrow_evening_grandma",
        "t06_add_here_bike",
        "t07_add_same_place_swimsuit",
        "t08_add_two_tuesday",
        "t09_modify_upcoming_tomorrow",
        "t10_modify_saturday_mom_to_sunday",
        "t11_modify_snooze_expense",
        "t12_modify_dentist_content",
        "t13_modify_drycleaning_here",
        "t14_remove_upcoming",
        "t15_remove_warriors",
        "t16_remove_gone_off",
        "t17_answer_upcoming",
        "t18_answer_created_yesterday",
        "t19_answer_due_yesterday",
        "t20_answer_dentist_when",
        "t21_answer_count_tickets",
        "t22_noop_plants_exist",
        "t23_noop_no_cat_reminder",
    )
}

REMINDER_COLUMNS = [
    "reminder_id",
    "content",
    "creation_timestamp",
    "reminder_timestamp",
    "latitude",
    "longitude",
]


# --------------------------------------------------------------------------- time zone

def _nth_weekday(year: int, month: int, weekday: int, n: int) -> date:
    """n-th (n>=1) or last (n=-1) given weekday (Mon=0..Sun=6) of a month."""
    if n > 0:
        first = date(year, month, 1)
        return first + timedelta(days=(weekday - first.weekday()) % 7 + 7 * (n - 1))
    nxt = date(year + (month == 12), month % 12 + 1, 1)
    last = nxt - timedelta(days=1)
    return last - timedelta(days=(last.weekday() - weekday) % 7)


class _USPacific(tzinfo):
    """Fallback America/Los_Angeles (US DST rules 1967+) if the tz database is missing.

    PEP 495 semantics like zoneinfo: in the spring-forward gap fold=0 uses the offset
    before the transition; in the fall-back overlap fold=0 is the first (PDT) instant.
    """

    _STD = timedelta(hours=-8)
    _DST = timedelta(hours=-7)
    _H = timedelta(hours=1)

    def _bounds(self, year):
        if year >= 2007:
            s, e = _nth_weekday(year, 3, 6, 2), _nth_weekday(year, 11, 6, 1)
        elif year >= 1987:
            s, e = _nth_weekday(year, 4, 6, 1), _nth_weekday(year, 10, 6, -1)
        elif year >= 1967:
            s, e = _nth_weekday(year, 4, 6, -1), _nth_weekday(year, 10, 6, -1)
        else:
            return None
        return datetime(s.year, s.month, s.day, 2), datetime(e.year, e.month, e.day, 2)

    def utcoffset(self, dt):
        if dt is None:
            return self._STD
        b = self._bounds(dt.year)
        if b is None:
            return self._STD
        s, e = b
        n = dt.replace(tzinfo=None)
        if s <= n < s + self._H:  # gap
            return self._STD if dt.fold == 0 else self._DST
        if e - self._H <= n < e:  # overlap
            return self._DST if dt.fold == 0 else self._STD
        return self._DST if s + self._H <= n < e - self._H else self._STD

    def dst(self, dt):
        return self.utcoffset(dt) - self._STD

    def tzname(self, dt):
        return "PDT" if self.dst(dt) else "PST"

    def fromutc(self, dt):
        u = dt.replace(tzinfo=None)
        b = self._bounds(u.year)
        if b is None:
            return (u + self._STD).replace(tzinfo=self)
        s, e = b
        s_utc, e_utc = s - self._STD, e - self._DST
        if s_utc <= u < e_utc:
            return (u + self._DST).replace(tzinfo=self, fold=0)
        fold = 1 if e_utc <= u < e_utc + self._H else 0
        return (u + self._STD).replace(tzinfo=self, fold=fold)


def _load_tz():
    try:
        from zoneinfo import ZoneInfo

        tz = ZoneInfo("America/Los_Angeles")
        datetime.fromtimestamp(NOW, tz)
        return tz
    except Exception:  # pragma: no cover - only without a tz database
        return _USPacific()


LOCAL_TZ = _load_tz()


# --------------------------------------------------------------------------- fuzzy matching
# Pure-python port of rapidfuzz: process.extract(query, contents, scorer=fuzz.WRatio,
# processor=utils.default_process, score_cutoff=50, limit=None).

def default_process(s: str) -> str:
    out = []
    for ch in s:
        if ch.isalnum():
            lc = ch.lower()
            out.append(lc if len(lc) == 1 else ch)
        else:
            out.append(" ")
    return "".join(out).strip()


def _lcs(a: str, b: str) -> int:
    """Length of the longest common subsequence (bit-parallel)."""
    if not a or not b:
        return 0
    masks: dict = {}
    bit = 1
    for ch in a:
        masks[ch] = masks.get(ch, 0) | bit
        bit <<= 1
    full = bit - 1
    v = full
    for ch in b:
        m = masks.get(ch)
        if m:
            u = v & m
            v = ((v + u) | (v - u)) & full
    return len(a) - bin(v).count("1")


def _ratio(a: str, b: str) -> float:
    lensum = len(a) + len(b)
    if lensum == 0:
        return 100.0
    dist = lensum - 2 * _lcs(a, b)
    return (1.0 - dist / lensum) * 100.0


def _norm_distance(dist: int, lensum: int) -> float:
    return (100.0 - 100.0 * dist / lensum) if lensum else 100.0


def _partial_ratio_impl(s1: str, s2: str) -> float:
    """Assumes len(s1) <= len(s2)."""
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


def _partial_ratio(s1: str, s2: str) -> float:
    if not s1 or not s2:
        return 0.0
    shorter, longer = (s2, s1) if len(s1) > len(s2) else (s1, s2)
    res = _partial_ratio_impl(shorter, longer)
    if res != 100.0 and len(s1) == len(s2):
        res = max(res, _partial_ratio_impl(longer, shorter))
    return res


def _token_sort_ratio(s1: str, s2: str) -> float:
    return _ratio(" ".join(sorted(s1.split())), " ".join(sorted(s2.split())))


def _token_set_ratio(s1: str, s2: str) -> float:
    ta, tb = set(s1.split()), set(s2.split())
    if not ta or not tb:
        return 0.0
    inter, dab, dba = ta & tb, ta - tb, tb - ta
    if inter and (not dab or not dba):
        return 100.0
    ab, ba = " ".join(sorted(dab)), " ".join(sorted(dba))
    sect_len = len(" ".join(sorted(inter)))
    sab = sect_len + (sect_len != 0) + len(ab)
    sba = sect_len + (sect_len != 0) + len(ba)
    dist = len(ab) + len(ba) - 2 * _lcs(ab, ba)
    result = _norm_distance(dist, sab + sba)
    if not sect_len:
        return result
    r_ab = _norm_distance((sect_len != 0) + len(ab), sect_len + sab)
    r_ba = _norm_distance((sect_len != 0) + len(ba), sect_len + sba)
    return max(result, r_ab, r_ba)


def _token_ratio(s1: str, s2: str) -> float:
    return max(_token_set_ratio(s1, s2), _token_sort_ratio(s1, s2))


def _partial_token_ratio(s1: str, s2: str) -> float:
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
    """rapidfuzz.fuzz.WRatio on already-processed strings."""
    if not s1 or not s2:
        return 0.0
    len1, len2 = len(s1), len(s2)
    len_ratio = len1 / len2 if len1 > len2 else len2 / len1
    end_ratio = _ratio(s1, s2)
    if len_ratio < 1.5:
        return max(end_ratio, _token_ratio(s1, s2) * 0.95)
    partial_scale = 0.9 if len_ratio < 8.0 else 0.6
    end_ratio = max(end_ratio, _partial_ratio(s1, s2) * partial_scale)
    return max(end_ratio, _partial_token_ratio(s1, s2) * 0.95 * partial_scale)


# --------------------------------------------------------------------------- tool signatures

class _NotGiven:
    def __repr__(self):
        return "NOT_GIVEN"


NOT_GIVEN = _NotGiven()
_REQUIRED = object()


class NoDataError(Exception):
    pass


class DuplicateError(Exception):
    pass


class PanicException(Exception):
    pass


class _ToolError(Exception):
    """Carries a fully formatted error string."""


# (name, accepted kinds, default, annotation text used in TypeError messages)
_STR = ("str",)
_FLOAT = ("float",)
_INT = ("int",)
_U_STR = "typing.Union[str, tool_sandbox.common.utils.NotGiven]"
_U_FLOAT = "typing.Union[float, tool_sandbox.common.utils.NotGiven]"
_U_FLOAT_NONE = "typing.Union[float, NoneType, tool_sandbox.common.utils.NotGiven]"

SIGNATURES = {
    "add_reminder": [
        ("content", _STR, _REQUIRED, "str"),
        ("reminder_timestamp", _FLOAT, _REQUIRED, "float"),
        ("latitude", ("float", "none"), None, "typing.Optional[float]"),
        ("longitude", ("float", "none"), None, "typing.Optional[float]"),
    ],
    "modify_reminder": [
        ("reminder_id", _STR, _REQUIRED, "str"),
        ("content", _STR, NOT_GIVEN, _U_STR),
        ("reminder_timestamp", _FLOAT, NOT_GIVEN, _U_FLOAT),
        ("latitude", ("float", "none"), NOT_GIVEN, _U_FLOAT_NONE),
        ("longitude", ("float", "none"), NOT_GIVEN, _U_FLOAT_NONE),
    ],
    "search_reminder": [
        ("reminder_id", _STR, NOT_GIVEN, _U_STR),
        ("content", _STR, NOT_GIVEN, _U_STR),
        ("creation_timestamp_lowerbound", _FLOAT, NOT_GIVEN, _U_FLOAT),
        ("creation_timestamp_upperbound", _FLOAT, NOT_GIVEN, _U_FLOAT),
        ("reminder_timestamp_lowerbound", _FLOAT, NOT_GIVEN, _U_FLOAT),
        ("reminder_timestamp_upperbound", _FLOAT, NOT_GIVEN, _U_FLOAT),
        ("latitude", _FLOAT, NOT_GIVEN, _U_FLOAT),
        ("longitude", _FLOAT, NOT_GIVEN, _U_FLOAT),
    ],
    "remove_reminder": [
        ("reminder_id", _STR, _REQUIRED, "str"),
    ],
    "get_current_timestamp": [],
    "timestamp_to_datetime_info": [
        ("timestamp", _FLOAT, _REQUIRED, "float"),
    ],
    "datetime_info_to_timestamp": [
        ("year", _INT, _REQUIRED, "int"),
        ("month", _INT, _REQUIRED, "int"),
        ("day", _INT, _REQUIRED, "int"),
        ("hour", _INT, _REQUIRED, "int"),
        ("minute", _INT, _REQUIRED, "int"),
        ("second", _INT, _REQUIRED, "int"),
    ],
    "shift_timestamp": [
        ("timestamp", _FLOAT, _REQUIRED, "float"),
        ("weeks", _INT, 0, "int"),
        ("days", _INT, 0, "int"),
        ("hours", _INT, 0, "int"),
        ("minutes", _INT, 0, "int"),
        ("seconds", _INT, 0, "int"),
    ],
    "get_current_location": [],
}

# Tools whose arguments are type checked (get_current_location takes none and is not).
_TYPE_CHECKED = set(SIGNATURES) - {"get_current_location"}

# Range-checked parameters: name -> (min, max)
_TS_RANGE = (TS_MIN, TS_MAX)
_RANGES = {
    "add_reminder": {"reminder_timestamp": _TS_RANGE, "latitude": (LAT_MIN, LAT_MAX),
                     "longitude": (LON_MIN, LON_MAX)},
    "modify_reminder": {"reminder_timestamp": _TS_RANGE, "latitude": (LAT_MIN, LAT_MAX),
                        "longitude": (LON_MIN, LON_MAX)},
    "search_reminder": {
        "creation_timestamp_lowerbound": _TS_RANGE,
        "creation_timestamp_upperbound": _TS_RANGE,
        "reminder_timestamp_lowerbound": _TS_RANGE,
        "reminder_timestamp_upperbound": _TS_RANGE,
        "latitude": (LAT_MIN, LAT_MAX),
        "longitude": (LON_MIN, LON_MAX),
    },
    "timestamp_to_datetime_info": {"timestamp": _TS_RANGE},
    "shift_timestamp": {"timestamp": _TS_RANGE},
}


def _bind(tool: str, args: dict) -> dict:
    params = SIGNATURES[tool]
    names = [p[0] for p in params]
    bound = {}
    for name, _kinds, default, _ann in params:
        if name in args:
            bound[name] = args[name]
        elif default is _REQUIRED:
            raise TypeError(f"missing a required argument: '{name}'")
        else:
            bound[name] = default
    for k in args:
        if k not in names:
            raise TypeError(f"got an unexpected keyword argument '{k}'")
    return bound


def _coerce(name: str, value, kinds, ann: str):
    t = type(value)
    if "float" in kinds and t in (float, int, bool):
        return float(value)
    if "int" in kinds and t in (int, bool):
        return int(value)
    if "str" in kinds and t is str:
        return value
    if "none" in kinds and value is None:
        return None
    raise TypeError(
        f"Parameter '{name}' is of type '{t.__name__}', but expected '{ann}'."
    )


def _check_types(tool: str, bound: dict, given: set) -> dict:
    out = dict(bound)
    for name, kinds, _default, ann in SIGNATURES[tool]:
        if name in given:
            out[name] = _coerce(name, bound[name], kinds, ann)
    return out


def _check_ranges(tool: str, bound: dict, given: set) -> None:
    for name, (lo, hi) in _RANGES.get(tool, {}).items():
        if name not in given:
            continue
        v = bound[name]
        if v is None or v is NOT_GIVEN:
            continue
        if v < lo:  # NaN compares False and is accepted
            raise ValueError(
                f"Parameter '{name}' is smaller than its valid range minimum of {lo}."
            )
        if v > hi:
            raise ValueError(
                f"Parameter '{name}' is larger than its valid range maximum of {hi}."
            )


def _has_lone_surrogate(s: str) -> bool:
    return any(0xD800 <= ord(c) <= 0xDFFF for c in s)


def _surrogate_panic(s: str) -> PanicException:
    pos = next(i for i, c in enumerate(s) if 0xD800 <= ord(c) <= 0xDFFF)
    return PanicException(
        "called `Result::unwrap()` on an `Err` value: PyErr { type: <class "
        "'UnicodeEncodeError'>, value: UnicodeEncodeError('utf-8', "
        f"{ascii(s)}, {pos}, {pos + 1}, 'surrogates not allowed'), traceback: None }}"
    )


def _jsonable(v):
    """Best-effort JSON-safe copy of an args value (for echoing in the trace)."""
    if v is None or isinstance(v, (bool, int, float, str)):
        return v
    if isinstance(v, (list, tuple)):
        return [_jsonable(x) for x in v]
    if isinstance(v, dict):
        return {str(k): _jsonable(x) for k, x in v.items()}
    return repr(v)


# --------------------------------------------------------------------------- environment

class Env:
    def __init__(self):
        self._loaded = False
        self._task_id = None
        self._rows: list = []
        self._seed_ids: list = []
        self._seed_key_order: dict = {}
        self._pre: dict = {}
        self._rng = random.Random(0)

    # ------------------------------------------------------------------ episode control

    @staticmethod
    def _pre_states_dir() -> str:
        return os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES

    def _resolve_file(self, task_id: str) -> str:
        pre_dir = self._pre_states_dir()
        index = None
        for cand in (
            os.path.join(pre_dir, "pre_state_index.json"),
            os.path.join(os.path.dirname(os.path.abspath(pre_dir)), "pre_state_index.json"),
        ):
            if os.path.isfile(cand):
                try:
                    with open(cand, encoding="utf-8") as f:
                        index = json.load(f)
                    break
                except Exception:
                    index = None
        rel = None
        if isinstance(index, dict) and task_id in index:
            rel = index[task_id]
        elif task_id in TASK_FILES:
            rel = TASK_FILES[task_id]
        if rel is None:
            raise ValueError(f"Unknown task_id {task_id!r}")
        # The index paths are relative to the spec dir ("pre_states/state_000.json");
        # resolve by file name inside the pre-states directory.
        path = os.path.join(pre_dir, os.path.basename(rel))
        if not os.path.isfile(path):
            alt = os.path.join(os.path.dirname(os.path.abspath(pre_dir)), rel)
            if os.path.isfile(alt):
                path = alt
        return path

    def reset(self, task_id: str) -> None:
        path = self._resolve_file(task_id)
        with open(path, encoding="utf-8") as f:
            pre = json.load(f)
        self._task_id = task_id
        self._pre = pre
        self._rng = random.Random(f"edrift::{task_id}")
        rem = pre.get("REMINDER", {}) or {}
        self._columns = list(rem.get("columns", REMINDER_COLUMNS))
        seed = rem.get("seed", {}) or {}
        self._seed_ids = list(seed.keys())
        self._seed_key_order = {}
        rows = []
        for rid, rec in seed.items():
            self._seed_key_order[rid] = list(rec.keys())
            row = {"reminder_id": rid}
            for col in REMINDER_COLUMNS[1:]:
                row[col] = rec.get(col)
            rows.append(row)
        for rec in rem.get("new", []) or []:
            row = {"reminder_id": rec.get("reminder_id") or self._new_id(rows)}
            for col in REMINDER_COLUMNS[1:]:
                row[col] = rec.get(col)
            rows.append(row)
        for rec in rem.get("id_anomalies", []) or []:
            if isinstance(rec, dict) and isinstance(rec.get("reminder_id"), str):
                row = {"reminder_id": rec["reminder_id"]}
                for col in REMINDER_COLUMNS[1:]:
                    row[col] = rec.get(col)
                rows.append(row)
        self._rows = rows
        self._loaded = True

    def _new_id(self, rows=None) -> str:
        existing = {r["reminder_id"] for r in (self._rows if rows is None else rows)}
        existing.update(self._seed_ids)
        while True:
            rid = str(uuid.UUID(int=self._rng.getrandbits(128), version=4))
            if rid not in existing:
                return rid

    # ------------------------------------------------------------------ state

    def state(self) -> dict:
        if not self._loaded:
            return {}
        pre = self._pre
        out = {}
        for key in pre:
            if key == "REMINDER":
                out[key] = self._reminder_state()
            else:
                out[key] = copy.deepcopy(pre[key])
        if "REMINDER" not in out:
            out["REMINDER"] = self._reminder_state()
        return out

    def _reminder_state(self) -> dict:
        seed_set = set(self._seed_ids)
        first_row = {}
        anomalies = []
        new = []
        for row in self._rows:
            rid = row["reminder_id"]
            if rid in first_row:
                anomalies.append({c: row[c] for c in REMINDER_COLUMNS})
                continue
            first_row[rid] = row
            if rid not in seed_set:
                new.append({c: row[c] for c in REMINDER_COLUMNS[1:]})
        seed = {}
        for rid in self._seed_ids:
            row = first_row.get(rid)
            if row is None:
                continue
            keys = self._seed_key_order.get(rid) or sorted(REMINDER_COLUMNS[1:])
            rec = {k: row.get(k) for k in keys if k != "reminder_id"}
            for c in REMINDER_COLUMNS[1:]:
                rec.setdefault(c, row[c])
            seed[rid] = rec
        return {
            "columns": list(self._columns),
            "id_anomalies": anomalies,
            "new": new,
            "seed": seed,
        }

    # ------------------------------------------------------------------ tool dispatch

    def call(self, tool, args) -> dict:
        echo = _jsonable(args) if args is not None else {}
        out = {"tool": tool if isinstance(tool, str) else _jsonable(tool),
               "args": echo, "ok": False, "result": None, "error": None}
        try:
            if not isinstance(tool, str) or tool not in SIGNATURES:
                out["error"] = f"Unknown tool '{tool}': not part of this unit's surface"
                return out
            if not self._loaded:
                out["error"] = "RuntimeError: no episode loaded; call reset(task_id) first"
                return out
            if args is None:
                args = {}
            if not isinstance(args, dict):
                out["error"] = (
                    f"TypeError: arguments must be a JSON object, got '{type(args).__name__}'"
                )
                return out
            result = self._dispatch(tool, args)
            out["ok"] = True
            out["result"] = result
        except _ToolError as e:
            out["error"] = str(e)
        except Exception as e:  # never crash
            out["error"] = f"{type(e).__name__}: {e}"
        return out

    def _dispatch(self, tool: str, args: dict):
        bound = _bind(tool, args)
        given = {k for k in args}
        if tool in _TYPE_CHECKED:
            bound = _check_types(tool, bound, given)
        _check_ranges(tool, bound, given)
        return getattr(self, "_t_" + tool)(bound, given)

    # ------------------------------------------------------------------ reminder tools

    def _t_add_reminder(self, a, given):
        content = a["content"]
        if _has_lone_surrogate(content):
            raise _surrogate_panic(content)
        rid = self._new_id()
        self._rows.append({
            "reminder_id": rid,
            "content": content,
            "creation_timestamp": NOW,
            "reminder_timestamp": a["reminder_timestamp"],
            "latitude": a["latitude"],
            "longitude": a["longitude"],
        })
        return rid

    def _t_modify_reminder(self, a, given):
        fields = ("content", "reminder_timestamp", "latitude", "longitude")
        upd = {f: a[f] for f in fields if f in given}
        rid = a["reminder_id"]
        if not upd:
            raise ValueError(
                "No update information given. At least one of content, "
                "reminder_timestamp, latitude or longitude must be provided."
            )
        idx = [i for i, r in enumerate(self._rows) if r["reminder_id"] == rid]
        if not idx:
            raise NoDataError(f"No db entry matching reminder_id='{rid}' found")
        if len(idx) > 1:
            raise DuplicateError(
                f"More than one db entry matching reminder_id='{rid}' found"
            )
        row = self._rows.pop(idx[0])
        if "content" in upd and _has_lone_surrogate(upd["content"]):
            # the row is already deleted when re-adding fails
            raise _surrogate_panic(upd["content"])
        new_row = dict(row)
        new_row.update(upd)
        new_row["creation_timestamp"] = NOW
        self._rows.append(new_row)
        return None

    def _t_search_reminder(self, a, given):
        crit = [k for k in a if k in given]
        if not crit:
            raise ValueError(
                "No search criteria are given. At least one search argument must be provided."
            )
        rows = list(self._rows)
        if "content" in given:
            q = default_process(a["content"])
            scored = []
            for i, r in enumerate(rows):
                c = r.get("content")
                if not isinstance(c, str):
                    continue
                s = wratio(q, default_process(c))
                if s >= FUZZY_CUTOFF:
                    scored.append((s, i, r))
            scored.sort(key=lambda t: (-t[0], t[1]))
            rows = [r for _s, _i, r in scored]

        def num_ok(v):
            return isinstance(v, (int, float)) and not isinstance(v, bool)

        def keep(r):
            if "reminder_id" in given and r["reminder_id"] != a["reminder_id"]:
                return False
            ct, rt = r.get("creation_timestamp"), r.get("reminder_timestamp")
            for key, val, op in (
                ("creation_timestamp_lowerbound", ct, "ge"),
                ("creation_timestamp_upperbound", ct, "le"),
                ("reminder_timestamp_lowerbound", rt, "ge"),
                ("reminder_timestamp_upperbound", rt, "le"),
            ):
                if key in given:
                    if not num_ok(val):
                        return False
                    if op == "ge" and not (val >= a[key]):
                        return False
                    if op == "le" and not (val <= a[key]):
                        return False
            for key in ("latitude", "longitude"):
                if key in given:
                    v = r.get(key)
                    if not num_ok(v) or v != a[key]:
                        return False
            return True

        return [{c: r.get(c) for c in REMINDER_COLUMNS} for r in rows if keep(r)]

    def _t_remove_reminder(self, a, given):
        rid = a["reminder_id"]
        keep = [r for r in self._rows if r["reminder_id"] != rid]
        if len(keep) == len(self._rows):
            addr = 0x7F0000000000 + self._rng.getrandbits(36) * 16
            raise NoDataError(
                "No db entry matching predicate=<Expr ['[(col(\"reminder_id\")) == "
                f"(String({rid}))]'] at 0x{addr:X}> found"
            )
        self._rows = keep
        return rid

    # ------------------------------------------------------------------ utility tools

    def _t_get_current_timestamp(self, a, given):
        return NOW

    def _t_timestamp_to_datetime_info(self, a, given):
        ts = a["timestamp"]
        dt = datetime.fromtimestamp(math.floor(ts), LOCAL_TZ)
        return {
            "year": dt.year,
            "month": dt.month,
            "day": dt.day,
            "hour": dt.hour,
            "minute": dt.minute,
            "second": dt.second,
            "isoweekday": dt.isoweekday(),
        }

    def _t_datetime_info_to_timestamp(self, a, given):
        dt = datetime(a["year"], a["month"], a["day"], a["hour"], a["minute"],
                      a["second"], tzinfo=LOCAL_TZ)
        return float(dt.timestamp())

    def _t_shift_timestamp(self, a, given):
        ts = a["timestamp"]
        base = math.floor(ts)
        frac = ts - base
        try:
            local = datetime.fromtimestamp(base, LOCAL_TZ).replace(tzinfo=None)
            delta = timedelta(weeks=a["weeks"], days=a["days"], hours=a["hours"],
                              minutes=a["minutes"], seconds=a["seconds"])
            new_local = local + delta
            new_ts = new_local.replace(tzinfo=LOCAL_TZ).timestamp()
        except OverflowError:
            raise OverflowError("date value out of range")
        return float(new_ts + frac)

    def _t_get_current_location(self, a, given):
        settings = self._pre.get("SETTING") or []
        if not settings or not isinstance(settings[0], dict):
            raise NoDataError("No db entry found in SETTING")
        s = settings[0]
        if not s.get("location_service"):
            raise PermissionError("Location service is not enabled.")
        return {"latitude": s.get("latitude"), "longitude": s.get("longitude")}


__all__ = ["Env", "NOW", "LOCAL_TZ", "wratio", "default_process"]
