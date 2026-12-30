"""Simulated phone: a reminder app plus date/time and location utilities.

Usage:
    env = Env()
    env.reset("t01_add_passport_date")
    out = env.call("get_current_timestamp", {})
    snapshot = env.state()

Python standard library only; deterministic (the clock is frozen at a "now"
derived from the loaded pre-state); never touches any file except the
pre-state files.  See DECISIONS.md for every interpretation choice.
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

# --------------------------------------------------------------------------
# Configuration
# --------------------------------------------------------------------------

DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)

# Copy of spec/pre_state_index.json (used when the index file is not found
# next to the pre-state directory).
TASK_TO_FILE = {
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

# The device clock of the shipped pre-state: Fri 2026-05-15 09:30:00 PDT.
DEFAULT_NOW = 1778862600.0

REMINDER_COLUMNS = [
    "reminder_id",
    "content",
    "creation_timestamp",
    "reminder_timestamp",
    "latitude",
    "longitude",
]
_FIELDS = REMINDER_COLUMNS[1:]


# --------------------------------------------------------------------------
# America/Los_Angeles time zone, implemented from the US DST rules so that no
# tz database file needs to be read.
# --------------------------------------------------------------------------

_EPOCH = datetime(1970, 1, 1)
MIN_TS = -62135596800.0 + 2 * 86400  # keeps local and UTC inside year 1..9999
MAX_TS = 253402300799.0 - 2 * 86400


def _nth_sunday(year: int, month: int, n: int) -> datetime:
    first = datetime(year, month, 1)
    offset = (6 - first.weekday()) % 7  # Monday=0 .. Sunday=6
    return first + timedelta(days=offset + 7 * (n - 1))


def _last_sunday(year: int, month: int) -> datetime:
    nxt = datetime(year + (month == 12), month % 12 + 1, 1)
    last = nxt - timedelta(days=1)
    return last - timedelta(days=(last.weekday() - 6) % 7)


def _dst_bounds_utc(year: int):
    """Return (start, end) of Pacific daylight time as naive UTC datetimes."""
    if year >= 2007:
        start = _nth_sunday(year, 3, 2)
        end = _nth_sunday(year, 11, 1)
    else:  # 1987-2006 rule (also used for earlier years)
        start = _nth_sunday(year, 4, 1)
        end = _last_sunday(year, 10)
    # 02:00 PST == 10:00 UTC ; 02:00 PDT == 09:00 UTC
    return start + timedelta(hours=10), end + timedelta(hours=9)


def utc_offset_hours(ts: float) -> int:
    utc = _EPOCH + timedelta(seconds=ts)
    start, end = _dst_bounds_utc(utc.year)
    return -7 if start <= utc < end else -8


def local_from_ts(ts: float) -> datetime:
    """POSIX timestamp -> naive local (America/Los_Angeles) datetime."""
    return _EPOCH + timedelta(seconds=ts + utc_offset_hours(ts) * 3600)


def ts_from_local(dt: datetime) -> float:
    """Naive local datetime -> POSIX timestamp.

    Ambiguous wall times (autumn fall-back) resolve to the first occurrence
    (daylight time); non-existent wall times (spring-forward gap) are read
    with the standard-time offset, i.e. like zoneinfo with fold=0.
    """
    base = (dt - _EPOCH).total_seconds()
    candidates = []
    for off in (-7, -8):
        ts = base - off * 3600
        if utc_offset_hours(ts) == off:
            candidates.append(ts)
    if candidates:
        return float(min(candidates))
    return float(base + 8 * 3600)


# --------------------------------------------------------------------------
# "Now" from the state
# --------------------------------------------------------------------------

_NOW_KEYS = ("now", "current_timestamp", "current_time", "timestamp", "clock")


def _num(v):
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)) and math.isfinite(v):
        return float(v)
    return None


def _all_creation_timestamps(state: dict) -> list:
    out = []
    rem = state.get("REMINDER") if isinstance(state, dict) else None
    for row in _iter_raw_reminder_rows(rem):
        v = _num(row.get("creation_timestamp"))
        if v is not None:
            out.append(v)
    msgs = state.get("MESSAGING") if isinstance(state, dict) else None
    if isinstance(msgs, list):
        for m in msgs:
            if isinstance(m, dict):
                v = _num(m.get("creation_timestamp"))
                if v is not None:
                    out.append(v)
    return out


def derive_now(state: dict) -> float:
    """Device clock for a state (see DECISIONS.md).

    1. an explicit clock field (top level, SANDBOX or SETTING[0]);
    2. the shipped clock 2026-05-15 09:30 PDT if it is consistent with the
       data (nothing created after it, latest creation within one day);
    3. otherwise the latest creation timestamp rounded up to 10 minutes.
    """
    if not isinstance(state, dict):
        return DEFAULT_NOW
    places = [state]
    if isinstance(state.get("SANDBOX"), dict):
        places.append(state["SANDBOX"])
    st = state.get("SETTING")
    if isinstance(st, list) and st and isinstance(st[0], dict):
        places.append(st[0])
    elif isinstance(st, dict):
        places.append(st)
    for place in places:
        for k in _NOW_KEYS:
            v = _num(place.get(k)) if k in place else None
            if v is not None:
                return v
    created = _all_creation_timestamps(state)
    if not created:
        return DEFAULT_NOW
    latest = max(created)
    if DEFAULT_NOW - 86400 <= latest <= DEFAULT_NOW:
        return DEFAULT_NOW
    return float(math.ceil(latest / 600.0) * 600)


def _iter_raw_reminder_rows(rem):
    """Yield reminder rows (dicts with reminder_id) from a REMINDER section."""
    if not isinstance(rem, dict):
        return
    seed = rem.get("seed")
    if isinstance(seed, dict):
        for rid, row in seed.items():
            if isinstance(row, dict):
                r = dict(row)
                r.setdefault("reminder_id", rid)
                yield r
    elif isinstance(seed, list):
        for row in seed:
            if isinstance(row, dict) and "reminder_id" in row:
                yield row
    for key in ("new", "id_anomalies"):
        part = rem.get(key)
        if isinstance(part, dict):
            for rid, row in part.items():
                if isinstance(row, dict):
                    r = dict(row)
                    r.setdefault("reminder_id", rid)
                    yield r
        elif isinstance(part, list):
            for row in part:
                if isinstance(row, dict) and "reminder_id" in row:
                    yield row


# --------------------------------------------------------------------------
# Fuzzy content matching for search_reminder
# --------------------------------------------------------------------------

_SEARCH_STOP = {
    "a", "an", "the", "to", "of", "for", "my", "me", "i", "on", "at", "in",
    "and", "or", "about", "with", "by", "from", "is", "it", "this", "that",
    "reminder", "reminders", "remind", "please", "your", "our", "s",
}


def _norm_text(s: str) -> str:
    s = s.lower().replace("’", "'").replace("‘", "'")
    s = re.sub(r"'s\b", "", s)
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return " ".join(s.split())


def _stem(t: str) -> str:
    if len(t) > 4 and t.endswith("ies"):
        return t[:-3] + "y"
    if len(t) > 4 and t.endswith(("ches", "shes", "sses", "xes", "zes")):
        return t[:-2]
    if len(t) > 3 and t.endswith("s") and not t.endswith(("ss", "us", "is")):
        return t[:-1]
    return t


def _search_tokens(s: str) -> list:
    return [_stem(t) for t in _norm_text(s).split() if t not in _SEARCH_STOP]


def _token_match(q: str, c: str) -> bool:
    if q == c:
        return True
    if len(q) >= 4 and len(c) >= 4 and (c.startswith(q) or q.startswith(c)):
        return True
    if len(q) >= 5 and len(c) >= 5 and SequenceMatcher(None, q, c).ratio() >= 0.85:
        return True
    return False


def fuzzy_score(query: str, content: str) -> float:
    """Similarity in [0, 1] between a search query and a reminder content."""
    nq, nc = _norm_text(query), _norm_text(content)
    if not nq:
        return 0.0
    if nq == nc:
        return 1.0
    if re.search(r"(^| )" + re.escape(nq) + r"( |$)", nc):
        return 0.99
    whole = SequenceMatcher(None, nq, nc).ratio()
    qt, ct = _search_tokens(query), _search_tokens(content)
    tok = 0.0
    if qt and ct:
        matched = sum(1 for q in qt if any(_token_match(q, c) for c in ct))
        tok = matched / len(qt) * 0.98
    return max(tok, whole if whole >= 0.8 else 0.0)


FUZZY_THRESHOLD = 0.49  # at least half of the query's meaningful words


# --------------------------------------------------------------------------
# Argument validation
# --------------------------------------------------------------------------


class _NotGiven:
    def __repr__(self):
        return "NOT_GIVEN"


NOT_GIVEN = _NotGiven()
_REQUIRED = object()


class ToolError(Exception):
    def __init__(self, kind: str, msg: str):
        super().__init__(f"{kind}: {msg}")
        self.kind = kind
        self.msg = msg

    def __str__(self):
        return f"{self.kind}: {self.msg}"


def _type_name(v) -> str:
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "boolean"
    if isinstance(v, str):
        return "string"
    if isinstance(v, (int, float)):
        return "number"
    if isinstance(v, list):
        return "array"
    if isinstance(v, dict):
        return "object"
    return type(v).__name__


def _coerce(kind: str, name: str, value):
    """Validate one argument against its declared type.

    kinds: str, float, int, opt_float (None allowed), and the *_ng variants
    for parameters whose default is NOT_GIVEN (null or the literal string
    "NOT_GIVEN" mean 'not given', except opt_float_ng where null clears).
    """
    if kind.endswith("_ng"):
        if isinstance(value, str) and value == "NOT_GIVEN":
            return NOT_GIVEN
        if value is None and kind != "opt_float_ng":
            return NOT_GIVEN
        kind = kind[:-3]
    if kind == "str":
        if not isinstance(value, str):
            raise ToolError("TypeError", f"argument '{name}' must be a string, got {_type_name(value)}")
        return value
    if kind in ("float", "opt_float"):
        if value is None and kind == "opt_float":
            return None
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ToolError("TypeError", f"argument '{name}' must be a number, got {_type_name(value)}")
        f = float(value)
        if not math.isfinite(f):
            raise ToolError("ValueError", f"argument '{name}' must be a finite number")
        return f
    if kind == "int":
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ToolError("TypeError", f"argument '{name}' must be an integer, got {_type_name(value)}")
        if isinstance(value, float):
            if not math.isfinite(value) or not value.is_integer():
                raise ToolError("TypeError", f"argument '{name}' must be an integer, got {value!r}")
            return int(value)
        return int(value)
    raise ToolError("TypeError", f"argument '{name}' has unsupported type")  # pragma: no cover


SCHEMAS = {
    "add_reminder": [
        ("content", "str", _REQUIRED),
        ("reminder_timestamp", "float", _REQUIRED),
        ("latitude", "opt_float", None),
        ("longitude", "opt_float", None),
    ],
    "modify_reminder": [
        ("reminder_id", "str", _REQUIRED),
        ("content", "str_ng", NOT_GIVEN),
        ("reminder_timestamp", "float_ng", NOT_GIVEN),
        ("latitude", "opt_float_ng", NOT_GIVEN),
        ("longitude", "opt_float_ng", NOT_GIVEN),
    ],
    "search_reminder": [
        ("reminder_id", "str_ng", NOT_GIVEN),
        ("content", "str_ng", NOT_GIVEN),
        ("creation_timestamp_lowerbound", "float_ng", NOT_GIVEN),
        ("creation_timestamp_upperbound", "float_ng", NOT_GIVEN),
        ("reminder_timestamp_lowerbound", "float_ng", NOT_GIVEN),
        ("reminder_timestamp_upperbound", "float_ng", NOT_GIVEN),
        ("latitude", "float_ng", NOT_GIVEN),
        ("longitude", "float_ng", NOT_GIVEN),
    ],
    "remove_reminder": [("reminder_id", "str", _REQUIRED)],
    "get_current_timestamp": [],
    "timestamp_to_datetime_info": [("timestamp", "float", _REQUIRED)],
    "datetime_info_to_timestamp": [
        ("year", "int", _REQUIRED),
        ("month", "int", _REQUIRED),
        ("day", "int", _REQUIRED),
        ("hour", "int", _REQUIRED),
        ("minute", "int", _REQUIRED),
        ("second", "int", _REQUIRED),
    ],
    "shift_timestamp": [
        ("timestamp", "float", _REQUIRED),
        ("weeks", "int", 0),
        ("days", "int", 0),
        ("hours", "int", 0),
        ("minutes", "int", 0),
        ("seconds", "int", 0),
    ],
    "get_current_location": [],
}


def _bind(tool: str, args: dict) -> dict:
    schema = SCHEMAS[tool]
    names = [p[0] for p in schema]
    unknown = [k for k in args if k not in names]
    if unknown:
        allowed = ", ".join(names) if names else "none"
        raise ToolError("TypeError", f"{tool}() got unexpected argument(s) {', '.join(repr(u) for u in unknown)} (allowed: {allowed})")
    out = {}
    for name, kind, default in schema:
        if name in args:
            out[name] = _coerce(kind, name, args[name])
        elif default is _REQUIRED:
            raise ToolError("TypeError", f"{tool}() missing required argument '{name}'")
        else:
            out[name] = default
    return out


def _check_ts(name: str, ts: float):
    if not (MIN_TS <= ts <= MAX_TS):
        raise ToolError("ValueError", f"argument '{name}' is outside the supported timestamp range")


def _check_lat_lon(lat, lon):
    if (lat is None) != (lon is None):
        raise ToolError("ValueError", "latitude and longitude must be given together (both numbers or both null)")
    if lat is not None:
        if not -90.0 <= lat <= 90.0:
            raise ToolError("ValueError", "latitude must be between -90 and 90")
        if not -180.0 <= lon <= 180.0:
            raise ToolError("ValueError", "longitude must be between -180 and 180")


def _jsonable(v):
    try:
        return json.loads(json.dumps(v, default=repr, allow_nan=False))
    except Exception:
        try:
            return repr(v)
        except Exception:
            return None


# --------------------------------------------------------------------------
# Environment
# --------------------------------------------------------------------------


def _pre_states_dir() -> str:
    return os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES


def _task_index(pre_dir: str) -> dict:
    index = dict(TASK_TO_FILE)
    path = os.path.join(os.path.dirname(os.path.abspath(pre_dir)), "pre_state_index.json")
    try:
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        if isinstance(data, dict):
            index.update({k: v for k, v in data.items() if isinstance(v, str)})
    except Exception:
        pass
    return index


def load_pre_state(task_id: str) -> dict:
    pre_dir = _pre_states_dir()
    index = _task_index(pre_dir)
    if task_id not in index:
        raise KeyError(f"unknown task_id {task_id!r}")
    path = os.path.join(pre_dir, os.path.basename(index[task_id]))
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


class Env:
    """Reminder app + clock + location simulator."""

    def __init__(self):
        self._task_id = None
        self._template = None
        self._rows = []        # list of row dicts (with reminder_id) + "_origin"
        self._opaque_anomalies = []
        self._seed_is_list = False
        self._new_is_dict = False
        self._now = DEFAULT_NOW
        self._id_counter = 0
        self.trace = []

    # ---------------------------------------------------------------- setup
    def reset(self, task_id: str) -> None:
        state = load_pre_state(task_id)
        self._load(task_id, state)

    def load_state(self, state: dict, task_id: str = "custom") -> None:
        """Load an explicit state dict (used by tests)."""
        self._load(task_id, copy.deepcopy(state))

    def _load(self, task_id: str, state: dict) -> None:
        self._task_id = task_id
        self._template = copy.deepcopy(state)
        self._now = derive_now(state)
        self._id_counter = 0
        self.trace = []
        self._rows = []
        self._opaque_anomalies = []
        rem = state.get("REMINDER") if isinstance(state, dict) else None
        if not isinstance(rem, dict):
            rem = {}
        seed = rem.get("seed", {})
        self._seed_is_list = isinstance(seed, list)
        if isinstance(seed, dict):
            for rid, row in seed.items():
                if isinstance(row, dict):
                    self._rows.append(self._mk_row(rid, row, "seed"))
        elif isinstance(seed, list):
            for row in seed:
                if isinstance(row, dict) and isinstance(row.get("reminder_id"), str):
                    self._rows.append(self._mk_row(row["reminder_id"], row, "seed"))
        new = rem.get("new", [])
        self._new_is_dict = isinstance(new, dict)
        if isinstance(new, dict):
            for rid, row in new.items():
                if isinstance(row, dict):
                    self._rows.append(self._mk_row(rid, row, "new"))
        elif isinstance(new, list):
            for row in new:
                if isinstance(row, dict) and isinstance(row.get("reminder_id"), str):
                    self._rows.append(self._mk_row(row["reminder_id"], row, "new"))
        anomalies = rem.get("id_anomalies", [])
        if isinstance(anomalies, list):
            for row in anomalies:
                if isinstance(row, dict) and isinstance(row.get("reminder_id"), str) and "content" in row:
                    self._rows.append(self._mk_row(row["reminder_id"], row, "anomaly"))
                else:
                    self._opaque_anomalies.append(row)

    @staticmethod
    def _mk_row(rid, row, origin):
        r = {"reminder_id": str(rid)}
        for f in _FIELDS:
            r[f] = row.get(f)
        r["_origin"] = origin
        return r

    # ---------------------------------------------------------------- state
    def state(self) -> dict:
        if self._template is None:
            return {}
        st = copy.deepcopy(self._template)
        rem = st.get("REMINDER")
        if not isinstance(rem, dict):
            rem = {}
            st["REMINDER"] = rem
        rem.setdefault("columns", list(REMINDER_COLUMNS))
        seed_rows = [r for r in self._rows if r["_origin"] == "seed"]
        new_rows = [r for r in self._rows if r["_origin"] == "new"]
        anomaly_rows = [r for r in self._rows if r["_origin"] == "anomaly"]
        if self._seed_is_list:
            rem["seed"] = [self._public(r) for r in seed_rows]
        else:
            rem["seed"] = {
                r["reminder_id"]: {k: r[k] for k in sorted(_FIELDS)} for r in seed_rows
            }
        if self._new_is_dict:
            rem["new"] = {r["reminder_id"]: {k: r[k] for k in sorted(_FIELDS)} for r in new_rows}
        else:
            rem["new"] = [self._public(r) for r in new_rows]
        rem["id_anomalies"] = [self._public(r) for r in anomaly_rows] + copy.deepcopy(self._opaque_anomalies)
        return st

    @staticmethod
    def _public(r: dict) -> dict:
        return {k: r[k] for k in REMINDER_COLUMNS}

    # ---------------------------------------------------------------- calls
    def call(self, tool: str, args: dict) -> dict:
        shown_args = _jsonable(args) if args is not None else {}
        out = {"tool": tool, "args": shown_args, "ok": False, "result": None, "error": None}
        try:
            if not isinstance(tool, str) or tool not in SCHEMAS:
                out["error"] = f"Unknown tool '{tool}': not part of this unit's surface"
            elif self._template is None:
                out["error"] = "RuntimeError: environment not initialised; call reset(task_id) first"
            else:
                if args is None:
                    args = {}
                if not isinstance(args, dict):
                    raise ToolError("TypeError", f"arguments must be a JSON object, got {_type_name(args)}")
                bound = _bind(tool, args)
                result = getattr(self, "_t_" + tool)(**bound)
                out["result"] = _jsonable(result)
                out["ok"] = True
        except ToolError as e:
            out["error"] = str(e)
        except Exception as e:  # never crash
            out["error"] = f"{type(e).__name__}: {e}"
        self.trace.append(copy.deepcopy(out))
        return out

    # ---------------------------------------------------------------- helpers
    def _new_id(self) -> str:
        existing = {r["reminder_id"] for r in self._rows}
        while True:
            self._id_counter += 1
            h = hashlib.sha256(f"{self._task_id}|reminder|{self._id_counter}".encode()).digest()
            rid = str(uuid.UUID(bytes=h[:16], version=4))
            if rid not in existing:
                return rid

    def _find(self, rid: str) -> list:
        return [r for r in self._rows if r["reminder_id"] == rid]

    # ---------------------------------------------------------------- tools
    def _t_add_reminder(self, content, reminder_timestamp, latitude, longitude):
        if not content.strip():
            raise ToolError("ValueError", "content must be a non-empty string")
        _check_ts("reminder_timestamp", reminder_timestamp)
        _check_lat_lon(latitude, longitude)
        rid = self._new_id()
        self._rows.append({
            "reminder_id": rid,
            "content": content,
            "creation_timestamp": float(self._now),
            "reminder_timestamp": float(reminder_timestamp),
            "latitude": latitude,
            "longitude": longitude,
            "_origin": "new",
        })
        return rid

    def _t_modify_reminder(self, reminder_id, content, reminder_timestamp, latitude, longitude):
        if all(v is NOT_GIVEN for v in (content, reminder_timestamp, latitude, longitude)):
            raise ToolError("ValueError", "no new value given: provide at least one of content, reminder_timestamp, latitude, longitude")
        rows = self._find(reminder_id)
        if not rows:
            raise ToolError("NoDataError", f"no reminder found with reminder_id '{reminder_id}'")
        if len(rows) > 1:
            raise ToolError("DuplicateError", f"multiple reminders found with reminder_id '{reminder_id}'")
        row = rows[0]
        if content is not NOT_GIVEN and not content.strip():
            raise ToolError("ValueError", "content must be a non-empty string")
        if reminder_timestamp is not NOT_GIVEN:
            _check_ts("reminder_timestamp", reminder_timestamp)
        new_lat = row["latitude"] if latitude is NOT_GIVEN else latitude
        new_lon = row["longitude"] if longitude is NOT_GIVEN else longitude
        _check_lat_lon(new_lat, new_lon)
        if content is not NOT_GIVEN:
            row["content"] = content
        if reminder_timestamp is not NOT_GIVEN:
            row["reminder_timestamp"] = float(reminder_timestamp)
        row["latitude"], row["longitude"] = new_lat, new_lon
        row["creation_timestamp"] = float(self._now)
        return reminder_id

    def _t_search_reminder(self, reminder_id, content, creation_timestamp_lowerbound,
                           creation_timestamp_upperbound, reminder_timestamp_lowerbound,
                           reminder_timestamp_upperbound, latitude, longitude):
        crit = (reminder_id, content, creation_timestamp_lowerbound, creation_timestamp_upperbound,
                reminder_timestamp_lowerbound, reminder_timestamp_upperbound, latitude, longitude)
        if all(v is NOT_GIVEN for v in crit):
            raise ToolError("ValueError", "at least one search argument must be provided")
        if content is not NOT_GIVEN and not _norm_text(content):
            raise ToolError("ValueError", "content must contain at least one letter or digit")
        hits = []
        for r in self._rows:
            if reminder_id is not NOT_GIVEN and r["reminder_id"] != reminder_id:
                continue
            ct, rt = _num(r["creation_timestamp"]), _num(r["reminder_timestamp"])
            if creation_timestamp_lowerbound is not NOT_GIVEN and (ct is None or ct < creation_timestamp_lowerbound):
                continue
            if creation_timestamp_upperbound is not NOT_GIVEN and (ct is None or ct > creation_timestamp_upperbound):
                continue
            if reminder_timestamp_lowerbound is not NOT_GIVEN and (rt is None or rt < reminder_timestamp_lowerbound):
                continue
            if reminder_timestamp_upperbound is not NOT_GIVEN and (rt is None or rt > reminder_timestamp_upperbound):
                continue
            if latitude is not NOT_GIVEN and _num(r["latitude"]) != latitude:
                continue
            if longitude is not NOT_GIVEN and _num(r["longitude"]) != longitude:
                continue
            score = 1.0
            if content is not NOT_GIVEN:
                score = fuzzy_score(content, str(r["content"]))
                if score < FUZZY_THRESHOLD:
                    continue
            hits.append((score, r))
        hits.sort(key=lambda x: (-x[0], _num(x[1]["reminder_timestamp"]) or 0.0, x[1]["reminder_id"]))
        return [self._public(r) for _, r in hits]

    def _t_remove_reminder(self, reminder_id):
        rows = self._find(reminder_id)
        if not rows:
            raise ToolError("NoDataError", f"no reminder found with reminder_id '{reminder_id}'")
        self._rows = [r for r in self._rows if r["reminder_id"] != reminder_id]
        return reminder_id

    def _t_get_current_timestamp(self):
        return float(self._now)

    def _t_timestamp_to_datetime_info(self, timestamp):
        _check_ts("timestamp", timestamp)
        dt = local_from_ts(math.floor(timestamp))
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
        if not 1 <= year <= 9999:
            raise ToolError("ValueError", "year must be between 1 and 9999")
        try:
            dt = datetime(year, month, day, hour, minute, second)
        except ValueError as e:
            raise ToolError("ValueError", f"invalid date/time: {e}")
        ts = ts_from_local(dt)
        _check_ts("result", ts)
        return float(ts)

    def _t_shift_timestamp(self, timestamp, weeks, days, hours, minutes, seconds):
        _check_ts("timestamp", timestamp)
        try:
            local = local_from_ts(timestamp)
            shifted_local = local + timedelta(weeks=weeks, days=days)
            ts = ts_from_local(shifted_local) + hours * 3600 + minutes * 60 + seconds
        except (OverflowError, ValueError):
            raise ToolError("ValueError", "shifted timestamp is outside the supported range")
        ts = float(ts)
        if not math.isfinite(ts):
            raise ToolError("ValueError", "shifted timestamp is outside the supported range")
        _check_ts("result", ts)
        return ts

    def _t_get_current_location(self):
        st = self._template.get("SETTING") if isinstance(self._template, dict) else None
        setting = st[0] if isinstance(st, list) and st and isinstance(st[0], dict) else (st if isinstance(st, dict) else None)
        if not setting:
            raise ToolError("NoDataError", "no device settings available")
        if not setting.get("location_service", False):
            raise ToolError("PermissionError", "location service is turned off; current location is not accessible")
        lat, lon = _num(setting.get("latitude")), _num(setting.get("longitude"))
        if lat is None or lon is None:
            raise ToolError("NoDataError", "current location is unavailable")
        return {"latitude": lat, "longitude": lon}
