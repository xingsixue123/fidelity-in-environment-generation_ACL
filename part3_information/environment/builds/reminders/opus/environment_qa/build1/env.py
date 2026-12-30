"""Simulated phone environment: a reminder app plus date/time and location utilities.

Python 3.10+ standard library only.  Deterministic: the device clock is frozen at
1778862600.0 (Fri 2026-05-15 09:30:00 America/Los_Angeles, PDT) and generated
reminder ids come from a seeded generator, never from wall-clock time or os.urandom.

    env = Env()
    env.reset("t01_add_passport_date")
    entry = env.call("get_current_timestamp", {})
    snapshot = env.state()
"""

from __future__ import annotations

import copy
import datetime as _dt
import hashlib
import json
import math
import os
import re
import uuid

# --------------------------------------------------------------------------- constants

NOW = 1778862600.0  # frozen device clock (Fri 2026-05-15 09:30:00 PDT)

DEFAULT_PRE_STATES = (
    "<data>/pre_states"
)

# task id -> pre-state file (copy of pre_state_index.json, used when the index file is absent)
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

TS_MIN = 315529200.0
TS_MAX = 2524604400.0
LAT_MIN, LAT_MAX = -90.0, 90.0
LON_MIN, LON_MAX = -180.0, 180.0

REMINDER_COLUMNS = [
    "reminder_id",
    "content",
    "creation_timestamp",
    "reminder_timestamp",
    "latitude",
    "longitude",
]

# --------------------------------------------------------------------------- time zone


class _USPacific(_dt.tzinfo):
    """Rule-based America/Los_Angeles, used only when the system tz database is missing.

    US DST rules: 2007+ second Sunday of March .. first Sunday of November;
    1987-2006 first Sunday of April .. last Sunday of October; 1967-1986 last Sunday
    of April .. last Sunday of October (1974/1975 energy-crisis exceptions); no DST
    before 1967.  Transitions at 02:00 local.  fold follows PEP 495 (fold=0 = earlier).
    """

    STD = _dt.timedelta(hours=-8)
    DST = _dt.timedelta(hours=-7)

    @staticmethod
    def _nth_sunday(year, month, n):
        d = _dt.date(year, month, 1)
        d += _dt.timedelta(days=(6 - d.weekday()) % 7)
        return d + _dt.timedelta(weeks=n - 1)

    @staticmethod
    def _last_sunday(year, month):
        nxt = _dt.date(year + (month == 12), month % 12 + 1, 1)
        d = nxt - _dt.timedelta(days=1)
        return d - _dt.timedelta(days=(d.weekday() - 6) % 7)

    def _bounds(self, year):
        """Return (start, end) as naive local wall times, or None when no DST that year."""
        if year >= 2007:
            s, e = self._nth_sunday(year, 3, 2), self._nth_sunday(year, 11, 1)
        elif year >= 1987:
            s, e = self._nth_sunday(year, 4, 1), self._last_sunday(year, 10)
        elif year == 1974:
            s, e = _dt.date(1974, 1, 6), self._last_sunday(year, 10)
        elif year == 1975:
            s, e = _dt.date(1975, 2, 23), self._last_sunday(year, 10)
        elif year >= 1967:
            s, e = self._last_sunday(year, 4), self._last_sunday(year, 10)
        else:
            return None
        two = _dt.time(2, 0)
        return _dt.datetime.combine(s, two), _dt.datetime.combine(e, two)

    def _is_dst(self, dt):
        if dt is None:
            return False
        b = self._bounds(dt.year)
        if b is None:
            return False
        start, end = b
        naive = dt.replace(tzinfo=None, fold=0)
        hour = _dt.timedelta(hours=1)
        if start <= naive < start + hour:  # gap: fold=0 keeps the pre-transition offset
            return dt.fold == 1
        if end - hour <= naive < end:  # repeated hour: fold=0 is the first (DST) pass
            return dt.fold == 0
        return start + hour <= naive < end - hour

    def utcoffset(self, dt):
        return self.DST if self._is_dst(dt) else self.STD

    def dst(self, dt):
        return _dt.timedelta(hours=1) if self._is_dst(dt) else _dt.timedelta(0)

    def tzname(self, dt):
        return "PDT" if self._is_dst(dt) else "PST"

    def fromutc(self, dt):
        naive_utc = dt.replace(tzinfo=None)
        year = (naive_utc + self.STD).year
        b = self._bounds(year)
        if b is not None:
            start_utc = b[0] - self.STD  # 02:00 PST
            end_utc = b[1] - self.DST  # 02:00 PDT
            if start_utc <= naive_utc < end_utc:
                return (naive_utc + self.DST).replace(tzinfo=self, fold=0)
            if end_utc <= naive_utc < end_utc + _dt.timedelta(hours=1):
                return (naive_utc + self.STD).replace(tzinfo=self, fold=1)
        return (naive_utc + self.STD).replace(tzinfo=self, fold=0)

    def __repr__(self):
        return "America/Los_Angeles(rule-based)"


def _load_tz():
    try:
        from zoneinfo import ZoneInfo

        tz = ZoneInfo("America/Los_Angeles")
        # sanity check: the frozen clock must read 09:30 local
        if _dt.datetime.fromtimestamp(NOW, tz).hour == 9:
            return tz
    except Exception:
        pass
    return _USPacific()


LOCAL_TZ = _load_tz()

# --------------------------------------------------------------------------- fuzzy matching
# Pure-Python re-implementation of rapidfuzz's
#   process.extract(q, choices, scorer=fuzz.WRatio, processor=utils.default_process,
#                   score_cutoff=50, limit=None)

_NON_ALNUM = re.compile(r"[\W_]", re.UNICODE)


def default_process(s: str) -> str:
    return _NON_ALNUM.sub(" ", s).strip().lower()


def _lcs_len(a: str, b: str) -> int:
    """Length of the longest common subsequence (bit-parallel, Hyyro 2004)."""
    if not a or not b:
        return 0
    masks = {}
    for i, ch in enumerate(a):
        masks[ch] = masks.get(ch, 0) | (1 << i)
    full = (1 << len(a)) - 1
    v = full
    for ch in b:
        m = masks.get(ch)
        if m is None:
            continue
        u = v & m
        v = ((v + u) | (v - u)) & full
    return len(a) - bin(v).count("1")


def _indel_dist(a: str, b: str) -> int:
    return len(a) + len(b) - 2 * _lcs_len(a, b)


def _norm_sim(a: str, b: str) -> float:
    lensum = len(a) + len(b)
    if lensum == 0:
        return 1.0
    return 1.0 - _indel_dist(a, b) / lensum


def fuzz_ratio(a: str, b: str) -> float:
    return 100.0 * _norm_sim(a, b)


def _partial_ratio_impl(s1: str, s2: str) -> float:
    """Assumes len(s1) <= len(s2); returns a fraction in [0, 1]."""
    len1, len2 = len(s1), len(s2)
    chars = set(s1)
    best = 0.0
    for i in range(1, len1):
        if s2[i - 1] not in chars:
            continue
        r = _norm_sim(s1, s2[:i])
        if r > best:
            best = r
            if best == 1.0:
                return 1.0
    for i in range(len2 - len1):
        if s2[i + len1 - 1] not in chars:
            continue
        r = _norm_sim(s1, s2[i:i + len1])
        if r > best:
            best = r
            if best == 1.0:
                return 1.0
    for i in range(len2 - len1, len2):
        if s2[i] not in chars:
            continue
        r = _norm_sim(s1, s2[i:])
        if r > best:
            best = r
            if best == 1.0:
                return 1.0
    return best


def fuzz_partial_ratio(s1: str, s2: str) -> float:
    if not s1 and not s2:
        return 100.0
    if not s1 or not s2:
        return 0.0
    if len(s1) <= len(s2):
        shorter, longer = s1, s2
    else:
        shorter, longer = s2, s1
    res = _partial_ratio_impl(shorter, longer)
    if res != 1.0 and len(s1) == len(s2):
        res = max(res, _partial_ratio_impl(longer, shorter))
    return res * 100.0


def _token_set_ratio(t1, t2) -> float:
    a, b = set(t1), set(t2)
    if not a or not b:
        return 0.0
    inter = a & b
    dab, dba = a - b, b - a
    if inter and (not dab or not dba):
        return 100.0
    ab = " ".join(sorted(dab))
    ba = " ".join(sorted(dba))
    sect_len = len(" ".join(inter))
    flag = 1 if sect_len else 0
    sect_ab_len = sect_len + flag + len(ab)
    sect_ba_len = sect_len + flag + len(ba)
    lensum = sect_ab_len + sect_ba_len
    dist = _indel_dist(ab, ba)
    result = (100.0 - 100.0 * dist / lensum) if lensum else 100.0
    if not sect_len:
        return result
    r_ab = 100.0 - 100.0 * (flag + len(ab)) / (sect_len + sect_ab_len)
    r_ba = 100.0 - 100.0 * (flag + len(ba)) / (sect_len + sect_ba_len)
    return max(result, r_ab, r_ba)


def _token_sort_ratio(t1, t2) -> float:
    return fuzz_ratio(" ".join(sorted(t1)), " ".join(sorted(t2)))


def _partial_token_ratio(s1: str, s2: str) -> float:
    t1, t2 = s1.split(), s2.split()
    a, b = set(t1), set(t2)
    if a & b:
        return 100.0
    dab, dba = a - b, b - a
    result = fuzz_partial_ratio(" ".join(sorted(t1)), " ".join(sorted(t2)))
    if len(t1) == len(dab) and len(t2) == len(dba):
        return result
    return max(result, fuzz_partial_ratio(" ".join(sorted(dab)), " ".join(sorted(dba))))


def fuzz_wratio(s1: str, s2: str) -> float:
    """rapidfuzz.fuzz.WRatio on already processed strings."""
    if not s1 or not s2:
        return 0.0
    unbase = 0.95
    len1, len2 = len(s1), len(s2)
    len_ratio = len1 / len2 if len1 > len2 else len2 / len1
    end_ratio = fuzz_ratio(s1, s2)
    if len_ratio < 1.5:
        t1, t2 = s1.split(), s2.split()
        tr = max(_token_set_ratio(t1, t2), _token_sort_ratio(t1, t2))
        return max(end_ratio, tr * unbase)
    partial_scale = 0.9 if len_ratio < 8.0 else 0.6
    end_ratio = max(end_ratio, fuzz_partial_ratio(s1, s2) * partial_scale)
    return max(end_ratio, _partial_token_ratio(s1, s2) * unbase * partial_scale)


def fuzzy_extract(query: str, choices, cutoff: float = 50.0):
    """[(index, score)] for choices scoring >= cutoff, best first, ties in input order."""
    q = default_process(query)
    scored = []
    for idx, choice in enumerate(choices):
        score = fuzz_wratio(q, default_process(choice))
        if score >= cutoff:
            scored.append((idx, score))
    scored.sort(key=lambda x: x[1], reverse=True)  # stable: ties keep table order
    return scored


# --------------------------------------------------------------------------- tool schema

_F = "<class 'float'>"
_I = "<class 'int'>"
_S = "<class 'str'>"
_OPT_F = "typing.Optional[float]"
_U_S = "typing.Union[str, tool_sandbox.common.utils.NotGiven]"
_U_F = "typing.Union[float, tool_sandbox.common.utils.NotGiven]"
_U_FN = "typing.Union[float, NoneType, tool_sandbox.common.utils.NotGiven]"

# annotation string -> (accepted base kinds, None allowed)
_ANNOTATIONS = {
    _F: ("float", False),
    _I: ("int", False),
    _S: ("str", False),
    _OPT_F: ("float", True),
    _U_S: ("str", False),
    _U_F: ("float", False),
    _U_FN: ("float", True),
}

_REQUIRED = object()

# tool -> ordered list of (name, annotation, default or _REQUIRED); None = not type-checked
_SCHEMAS = {
    "add_reminder": [
        ("content", _S, _REQUIRED),
        ("reminder_timestamp", _F, _REQUIRED),
        ("latitude", _OPT_F, None),
        ("longitude", _OPT_F, None),
    ],
    "modify_reminder": [
        ("reminder_id", _S, _REQUIRED),
        ("content", _U_S, "NOT_GIVEN"),
        ("reminder_timestamp", _U_F, "NOT_GIVEN"),
        ("latitude", _U_FN, "NOT_GIVEN"),
        ("longitude", _U_FN, "NOT_GIVEN"),
    ],
    "search_reminder": [
        ("reminder_id", _U_S, "NOT_GIVEN"),
        ("content", _U_S, "NOT_GIVEN"),
        ("creation_timestamp_lowerbound", _U_F, "NOT_GIVEN"),
        ("creation_timestamp_upperbound", _U_F, "NOT_GIVEN"),
        ("reminder_timestamp_lowerbound", _U_F, "NOT_GIVEN"),
        ("reminder_timestamp_upperbound", _U_F, "NOT_GIVEN"),
        ("latitude", _U_F, "NOT_GIVEN"),
        ("longitude", _U_F, "NOT_GIVEN"),
    ],
    "remove_reminder": [("reminder_id", _S, _REQUIRED)],
    "get_current_timestamp": [],
    "timestamp_to_datetime_info": [("timestamp", _F, _REQUIRED)],
    "datetime_info_to_timestamp": [
        ("year", _I, _REQUIRED),
        ("month", _I, _REQUIRED),
        ("day", _I, _REQUIRED),
        ("hour", _I, _REQUIRED),
        ("minute", _I, _REQUIRED),
        ("second", _I, _REQUIRED),
    ],
    "shift_timestamp": [
        ("timestamp", _F, _REQUIRED),
        ("weeks", _I, 0),
        ("days", _I, 0),
        ("hours", _I, 0),
        ("minutes", _I, 0),
        ("seconds", _I, 0),
    ],
    "get_current_location": [],
}

_NOT_TYPE_CHECKED = {"get_current_location"}

# parameter -> (min, max) range checks (applied after all type checks, None skipped)
_RANGES = {
    "reminder_timestamp": (TS_MIN, TS_MAX),
    "timestamp": (TS_MIN, TS_MAX),
    "creation_timestamp_lowerbound": (TS_MIN, TS_MAX),
    "creation_timestamp_upperbound": (TS_MIN, TS_MAX),
    "reminder_timestamp_lowerbound": (TS_MIN, TS_MAX),
    "reminder_timestamp_upperbound": (TS_MIN, TS_MAX),
    "latitude": (LAT_MIN, LAT_MAX),
    "longitude": (LON_MIN, LON_MAX),
}

TOOL_NAMES = tuple(_SCHEMAS)


class ToolError(Exception):
    """Carries the exact '<Type>: <message>' text returned to the agent."""

    def __init__(self, kind: str, message: str):
        super().__init__(message)
        self.text = f"{kind}: {message}"


def _bind(tool: str, args: dict) -> dict:
    """Bind arguments like inspect.Signature.bind: missing first, then unexpected."""
    schema = _SCHEMAS[tool]
    names = [p[0] for p in schema]
    bound = {}
    for name, _ann, default in schema:
        if name in args:
            bound[name] = args[name]
        elif default is _REQUIRED:
            raise ToolError("TypeError", f"missing a required argument: {name!r}")
    for key in args:
        if key not in names:
            raise ToolError("TypeError", f"got an unexpected keyword argument {key!r}")
    return bound


def _check_type(name: str, value, annotation: str):
    """Return the coerced value or raise the documented TypeError."""
    kind, none_ok = _ANNOTATIONS[annotation]
    if value is None:
        if none_ok:
            return None
    elif kind == "str":
        if isinstance(value, str):
            return value
    elif kind == "int":
        if isinstance(value, bool):
            return int(value)
        if isinstance(value, int):
            return value
    elif kind == "float":
        if isinstance(value, bool):
            return 1.0 if value else 0.0
        if isinstance(value, (int, float)):
            return value  # converted to float after the range check
    raise ToolError(
        "TypeError",
        f"Parameter '{name}' is of type '{type(value)}', but expected '{annotation}'.",
    )


def _check_range(name: str, value):
    if value is None or name not in _RANGES:
        return
    lo, hi = _RANGES[name]
    # NaN fails both comparisons and is therefore accepted; +-inf is rejected.
    if value < lo:
        raise ToolError("ValueError", f"Parameter '{name}' is smaller than its valid range minimum of {lo}.")
    if value > hi:
        raise ToolError("ValueError", f"Parameter '{name}' is larger than its valid range maximum of {hi}.")


def _validate(tool: str, args: dict) -> dict:
    bound = _bind(tool, args)
    if tool in _NOT_TYPE_CHECKED:
        return bound
    schema = {p[0]: p[1] for p in _SCHEMAS[tool]}
    out = {}
    for name in [p[0] for p in _SCHEMAS[tool]]:
        if name in bound:
            out[name] = _check_type(name, bound[name], schema[name])
    for name in [p[0] for p in _SCHEMAS[tool]]:
        if name in out:
            _check_range(name, out[name])
    for name, value in list(out.items()):
        if _ANNOTATIONS[schema[name]][0] == "float" and value is not None:
            out[name] = float(value)
    return out


def _has_lone_surrogate(s: str) -> bool:
    try:
        s.encode("utf-8")
        return False
    except UnicodeEncodeError:
        return True


def _surrogate_error(s: str) -> ToolError:
    return ToolError(
        "PanicException",
        "called `Result::unwrap()` on an `Err` value: PyErr { type: <class 'UnicodeEncodeError'>, "
        f"value: UnicodeEncodeError('utf-8', {s!r}, surrogates not allowed), traceback: None }}"
        .encode("ascii", "backslashreplace").decode("ascii"),
    )


def _jsonable_copy(obj):
    try:
        return copy.deepcopy(obj)
    except Exception:
        try:
            return json.loads(json.dumps(obj, default=repr))
        except Exception:
            return repr(obj)


# --------------------------------------------------------------------------- environment


def _pre_states_dir() -> str:
    return os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES


def _task_file(task_id: str) -> str:
    base = _pre_states_dir()
    index = None
    index_path = os.path.join(os.path.dirname(os.path.normpath(base)), "pre_state_index.json")
    try:
        with open(index_path, "r", encoding="utf-8") as fh:
            index = json.load(fh)
    except Exception:
        index = None
    rel = None
    if isinstance(index, dict) and isinstance(index.get(task_id), str):
        rel = index[task_id]
    elif task_id in TASK_INDEX:
        rel = TASK_INDEX[task_id]
    if rel is None:
        raise KeyError(f"unknown task id {task_id!r}")
    return os.path.join(base, os.path.basename(rel))


class Env:
    def __init__(self, task_id: str | None = None):
        self._task_id = None
        self._pre = None
        self._table = []  # list of row dicts in table order
        self._seed_ids = set()
        self._new_seq = {}  # generated id -> creation sequence (order of 'new' in state())
        self._seq = 0
        self._id_counter = 0
        self._expr_counter = 0
        if task_id is not None:
            self.reset(task_id)

    # ------------------------------------------------------------------ public API

    def reset(self, task_id: str) -> None:
        with open(_task_file(task_id), "r", encoding="utf-8") as fh:
            pre = json.load(fh)
        self._task_id = task_id
        self._pre = pre
        self._table = []
        self._new_seq = {}
        self._seq = 0
        self._id_counter = 0
        self._expr_counter = 0
        rem = pre.get("REMINDER") or {}
        seed = rem.get("seed") or {}
        self._seed_ids = set(seed)
        for rid, rec in seed.items():
            row = {"reminder_id": rid}
            for col in REMINDER_COLUMNS[1:]:
                row[col] = copy.deepcopy(rec.get(col))
            self._table.append(row)
        for rec in rem.get("new") or []:
            row = {"reminder_id": self._fresh_id()}
            for col in REMINDER_COLUMNS[1:]:
                row[col] = copy.deepcopy(rec.get(col))
            self._new_seq[row["reminder_id"]] = self._next_seq()
            self._table.append(row)
        for rec in rem.get("id_anomalies") or []:
            if isinstance(rec, dict) and isinstance(rec.get("reminder_id"), str):
                row = {c: copy.deepcopy(rec.get(c)) for c in REMINDER_COLUMNS}
                self._new_seq.setdefault(row["reminder_id"], self._next_seq())
                self._table.append(row)

    def call(self, tool: str, args: dict) -> dict:
        entry = {"tool": tool, "args": _jsonable_copy(args) if args is not None else {},
                 "ok": False, "result": None, "error": None}
        try:
            if not isinstance(tool, str) or tool not in _SCHEMAS:
                entry["error"] = f"Unknown tool '{tool}': not part of this unit's surface"
                return entry
            if self._pre is None:
                entry["error"] = "RuntimeError: environment not reset; call reset(task_id) first"
                return entry
            if args is None:
                args = {}
            if not isinstance(args, dict):
                entry["error"] = f"TypeError: arguments must be a JSON object, got '{type(args)}'"
                return entry
            bound = _validate(tool, args)
            result = getattr(self, "_t_" + tool)(**bound)
            entry["ok"] = True
            entry["result"] = result
        except ToolError as exc:
            entry["error"] = exc.text
        except Exception as exc:  # never crash
            entry["error"] = f"{type(exc).__name__}: {exc}"
        return entry

    def state(self) -> dict:
        if self._pre is None:
            return {}
        out = {}
        for key, value in self._pre.items():
            if key != "REMINDER":
                out[key] = copy.deepcopy(value)
        rem_pre = self._pre.get("REMINDER") or {}
        seed, new, anomalies, seen = {}, [], [], set()
        for row in self._table:
            rid = row["reminder_id"]
            rec = {
                "content": row["content"],
                "creation_timestamp": row["creation_timestamp"],
                "latitude": row["latitude"],
                "longitude": row["longitude"],
                "reminder_timestamp": row["reminder_timestamp"],
            }
            if rid in seen:
                anomalies.append(dict(rec, reminder_id=rid))
                continue
            seen.add(rid)
            if rid in self._seed_ids:
                seed[rid] = rec
            else:
                new.append((self._new_seq.get(rid, 0), rec))
        new.sort(key=lambda x: x[0])
        out["REMINDER"] = {
            "columns": copy.deepcopy(rem_pre.get("columns", list(REMINDER_COLUMNS))),
            "id_anomalies": anomalies,
            "new": [copy.deepcopy(rec) for _, rec in new],
            "seed": {rid: copy.deepcopy(seed[rid]) for rid in sorted(seed)},
        }
        return {k: out[k] for k in sorted(out)}

    # ------------------------------------------------------------------ helpers

    def _next_seq(self) -> int:
        self._seq += 1
        return self._seq

    def _fresh_id(self) -> str:
        existing = {r["reminder_id"] for r in self._table} | self._seed_ids
        while True:
            self._id_counter += 1
            digest = hashlib.sha256(f"{self._task_id}|reminder|{self._id_counter}".encode()).digest()
            rid = str(uuid.UUID(bytes=digest[:16], version=4))
            if rid not in existing:
                return rid

    def _rows_with_id(self, rid: str):
        return [i for i, r in enumerate(self._table) if r["reminder_id"] == rid]

    @staticmethod
    def _public(row: dict) -> dict:
        return {c: row[c] for c in REMINDER_COLUMNS}

    # ------------------------------------------------------------------ tools

    def _t_add_reminder(self, content, reminder_timestamp, latitude=None, longitude=None):
        if _has_lone_surrogate(content):
            raise _surrogate_error(content)
        rid = self._fresh_id()
        self._table.append({
            "reminder_id": rid,
            "content": content,
            "creation_timestamp": NOW,
            "reminder_timestamp": reminder_timestamp,
            "latitude": latitude,
            "longitude": longitude,
        })
        self._new_seq[rid] = self._next_seq()
        return rid

    def _t_modify_reminder(self, reminder_id, **fields):
        updates = {k: v for k, v in fields.items()}
        if not updates:
            raise ToolError(
                "ValueError",
                "No update information given. Please provide at least one of content, "
                "reminder_timestamp, latitude or longitude.",
            )
        idx = self._rows_with_id(reminder_id)
        if not idx:
            raise ToolError("NoDataError", f"No db entry matching reminder_id={reminder_id!r} found")
        if len(idx) > 1:
            raise ToolError(
                "DuplicateError",
                f"Multiple db entries matching reminder_id={reminder_id!r} found ({len(idx)} rows)",
            )
        row = self._table.pop(idx[0])
        if "content" in updates and _has_lone_surrogate(updates["content"]):
            # the row was already deleted when re-adding it fails; it stays deleted
            raise _surrogate_error(updates["content"])
        row = dict(row)
        row.update(updates)
        row["creation_timestamp"] = NOW
        self._table.append(row)
        return None

    def _t_search_reminder(self, **criteria):
        if not criteria:
            raise ToolError(
                "ValueError",
                "No search criteria are given. Please provide at least one search criterion.",
            )
        rows = list(self._table)
        if "content" in criteria:
            scored = fuzzy_extract(criteria["content"], [r["content"] if isinstance(r["content"], str) else "" for r in rows])
            rows = [rows[i] for i, _score in scored]

        def keep(r):
            if "reminder_id" in criteria and r["reminder_id"] != criteria["reminder_id"]:
                return False
            c, t = r["creation_timestamp"], r["reminder_timestamp"]
            try:
                if "creation_timestamp_lowerbound" in criteria and not (c >= criteria["creation_timestamp_lowerbound"]):
                    return False
                if "creation_timestamp_upperbound" in criteria and not (c <= criteria["creation_timestamp_upperbound"]):
                    return False
                if "reminder_timestamp_lowerbound" in criteria and not (t >= criteria["reminder_timestamp_lowerbound"]):
                    return False
                if "reminder_timestamp_upperbound" in criteria and not (t <= criteria["reminder_timestamp_upperbound"]):
                    return False
            except TypeError:
                return False
            if "latitude" in criteria and not (r["latitude"] is not None and r["latitude"] == criteria["latitude"]):
                return False
            if "longitude" in criteria and not (r["longitude"] is not None and r["longitude"] == criteria["longitude"]):
                return False
            return True

        return [copy.deepcopy(self._public(r)) for r in rows if keep(r)]

    def _t_remove_reminder(self, reminder_id):
        idx = self._rows_with_id(reminder_id)
        if not idx:
            self._expr_counter += 1
            addr = 0x7F5E3C000000 + 0x40 * self._expr_counter
            raise ToolError(
                "NoDataError",
                f"No db entry matching predicate=<Expr ['[(col(\"reminder_id\")) == (String({reminder_id}))]'] "
                f"at 0x{addr:X}> found",
            )
        self._table = [r for r in self._table if r["reminder_id"] != reminder_id]
        self._new_seq.pop(reminder_id, None)
        return reminder_id

    def _t_get_current_timestamp(self):
        return NOW

    def _t_timestamp_to_datetime_info(self, timestamp):
        d = _dt.datetime.fromtimestamp(timestamp, LOCAL_TZ)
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
        d = _dt.datetime(year, month, day, hour, minute, second, tzinfo=LOCAL_TZ)
        return float(d.timestamp())

    def _t_shift_timestamp(self, timestamp, weeks=0, days=0, hours=0, minutes=0, seconds=0):
        try:
            d = _dt.datetime.fromtimestamp(timestamp, LOCAL_TZ)
            delta = _dt.timedelta(weeks=weeks, days=days, hours=hours, minutes=minutes, seconds=seconds)
            shifted = d + delta
            return float(shifted.replace(fold=0).timestamp())
        except OverflowError:
            raise ToolError("OverflowError", "date value out of range")

    def _t_get_current_location(self, **_ignored):
        settings = (self._pre or {}).get("SETTING") or [{}]
        row = settings[0] if settings else {}
        if not row.get("location_service"):
            raise ToolError("PermissionError", "Location service is not enabled.")
        return {"latitude": row.get("latitude"), "longitude": row.get("longitude")}


__all__ = ["Env", "NOW", "TOOL_NAMES", "fuzzy_extract", "fuzz_wratio", "default_process", "LOCAL_TZ"]
