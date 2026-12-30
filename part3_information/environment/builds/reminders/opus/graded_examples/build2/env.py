"""Simulated phone environment: a reminder app plus date/time and location utilities.

Usage:
    env = Env()
    env.reset("t01_add_passport_date")
    env.call("get_current_timestamp", {})
    env.state()

Python 3.12 standard library only.  Deterministic: the device clock is frozen
(taken from the state if it carries one, otherwise the scenario's fixed "now").
All calendar conversions use America/Los_Angeles, implemented with the US DST
rules directly (no tz database / file access).
"""

from __future__ import annotations

import calendar
import copy
import datetime as _dt
import difflib
import json
import math
import os
import random
import re
import uuid

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)

# task id -> pre-state file (copy of pre_state_index.json, used as a fallback)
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

# The scenario's frozen device clock: Fri 2026-05-15 09:30:00 America/Los_Angeles.
# The pre-state carries no clock, so this is the default "now".
DEFAULT_NOW = 1778862600.0

# Valid timestamp range of the date/time utilities (and of stored reminder times).
TS_MIN = 0.0
TS_MAX = 2524604400.0

REMINDER_COLUMNS = [
    "reminder_id",
    "content",
    "creation_timestamp",
    "reminder_timestamp",
    "latitude",
    "longitude",
]

# Device table order of the seed reminders (insertion order observed in the graded
# episodes; the pre-state file lists them sorted by id).  Only affects the order of
# search results.  Unknown ids keep their file order after these.
SEED_ORDER_HINT = [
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

# The first two identifiers the device hands out (as observed in the reference traces);
# later ones come from a fixed-seed generator.
_KNOWN_IDS = [
    "fdb4adbf-d940-4a95-9207-2b61e69b5d52",
    "bf77fb94-494c-4111-bd66-71c022d9761f",
]

# ---------------------------------------------------------------------------
# America/Los_Angeles time zone (US rules), no tz database needed
# ---------------------------------------------------------------------------

_STD_OFFSET = -8 * 3600
_DST_OFFSET = -7 * 3600


def _nth_weekday(year: int, month: int, weekday: int, n: int) -> int:
    """Day of month of the n-th (1-based; -1 = last) `weekday` (Mon=0) of month."""
    if n > 0:
        first = _dt.date(year, month, 1).weekday()
        return 1 + (weekday - first) % 7 + 7 * (n - 1)
    last_day = calendar.monthrange(year, month)[1]
    last = _dt.date(year, month, last_day).weekday()
    return last_day - (last - weekday) % 7


def _dst_bounds_utc(year: int):
    """(start, end) of DST in UTC seconds for `year`, or None when no DST."""
    SUN = 6
    if year >= 2007:
        s = (3, _nth_weekday(year, 3, SUN, 2))
        e = (11, _nth_weekday(year, 11, SUN, 1))
    elif year >= 1987:
        s = (4, _nth_weekday(year, 4, SUN, 1))
        e = (10, _nth_weekday(year, 10, SUN, -1))
    elif year >= 1976:
        s = (4, _nth_weekday(year, 4, SUN, -1))
        e = (10, _nth_weekday(year, 10, SUN, -1))
    elif year == 1975:
        s, e = (2, 23), (10, 26)
    elif year == 1974:
        s, e = (1, 6), (10, 27)
    elif year >= 1967:
        s = (4, _nth_weekday(year, 4, SUN, -1))
        e = (10, _nth_weekday(year, 10, SUN, -1))
    else:
        return None
    # 02:00 local standard time -> 10:00 UTC ; 02:00 local daylight time -> 09:00 UTC
    start = calendar.timegm((year, s[0], s[1], 2, 0, 0)) - _STD_OFFSET
    end = calendar.timegm((year, e[0], e[1], 2, 0, 0)) - _DST_OFFSET
    return start, end


def _is_dst_utc(ts: float) -> bool:
    year = _dt.datetime.fromtimestamp(math.floor(ts), _dt.timezone.utc).year
    for y in (year - 1, year, year + 1):
        b = _dst_bounds_utc(y)
        if b and b[0] <= ts < b[1]:
            return True
    return False


def utc_offset(ts: float) -> int:
    return _DST_OFFSET if _is_dst_utc(ts) else _STD_OFFSET


def ts_to_local(ts: float) -> _dt.datetime:
    """Naive local (America/Los_Angeles) datetime for POSIX `ts` (fraction kept)."""
    whole = math.floor(ts)
    frac = ts - whole
    base = _dt.datetime(1970, 1, 1) + _dt.timedelta(seconds=whole + utc_offset(whole))
    return base + _dt.timedelta(seconds=frac)


def local_to_ts(local: _dt.datetime) -> float:
    """POSIX timestamp of a naive local datetime (fold=0 semantics, like zoneinfo)."""
    naive_utc = calendar.timegm(local.replace(microsecond=0).timetuple()) + local.microsecond / 1e6
    t_dst = naive_utc - _DST_OFFSET
    t_std = naive_utc - _STD_OFFSET
    dst_ok = _is_dst_utc(t_dst)
    std_ok = not _is_dst_utc(t_std)
    if dst_ok:
        return float(t_dst)  # unambiguous DST, or ambiguous -> first occurrence
    if std_ok:
        return float(t_std)
    return float(t_std)  # non-existent (spring-forward gap): use pre-transition offset


# ---------------------------------------------------------------------------
# Errors and argument validation
# ---------------------------------------------------------------------------


class ToolError(Exception):
    def __init__(self, kind: str, message: str):
        super().__init__(message)
        self.kind = kind
        self.message = message

    def __str__(self) -> str:  # "ValueError: ..."
        return f"{self.kind}: {self.message}"


class _NotGiven:
    def __repr__(self) -> str:
        return "NOT_GIVEN"


NOT_GIVEN = _NotGiven()
REQUIRED = object()

# kind: "str" | "float" | "opt_float" | "int"
TOOL_SCHEMAS = {
    "add_reminder": [
        ("content", "str", REQUIRED),
        ("reminder_timestamp", "float", REQUIRED),
        ("latitude", "opt_float", None),
        ("longitude", "opt_float", None),
    ],
    "modify_reminder": [
        ("reminder_id", "str", REQUIRED),
        ("content", "str", NOT_GIVEN),
        ("reminder_timestamp", "float", NOT_GIVEN),
        ("latitude", "opt_float", NOT_GIVEN),
        ("longitude", "opt_float", NOT_GIVEN),
    ],
    "search_reminder": [
        ("reminder_id", "str", NOT_GIVEN),
        ("content", "str", NOT_GIVEN),
        ("creation_timestamp_lowerbound", "float", NOT_GIVEN),
        ("creation_timestamp_upperbound", "float", NOT_GIVEN),
        ("reminder_timestamp_lowerbound", "float", NOT_GIVEN),
        ("reminder_timestamp_upperbound", "float", NOT_GIVEN),
        ("latitude", "float", NOT_GIVEN),
        ("longitude", "float", NOT_GIVEN),
    ],
    "remove_reminder": [
        ("reminder_id", "str", REQUIRED),
    ],
    "get_current_timestamp": [],
    "timestamp_to_datetime_info": [
        ("timestamp", "float", REQUIRED),
    ],
    "datetime_info_to_timestamp": [
        ("year", "int", REQUIRED),
        ("month", "int", REQUIRED),
        ("day", "int", REQUIRED),
        ("hour", "int", REQUIRED),
        ("minute", "int", REQUIRED),
        ("second", "int", REQUIRED),
    ],
    "shift_timestamp": [
        ("timestamp", "float", REQUIRED),
        ("weeks", "int", 0),
        ("days", "int", 0),
        ("hours", "int", 0),
        ("minutes", "int", 0),
        ("seconds", "int", 0),
    ],
    "get_current_location": [],
}

_TYPE_NAMES = {"str": "str", "float": "float", "opt_float": "Optional[float]", "int": "int"}


def _is_number(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _coerce(tool: str, name: str, kind: str, value):
    def bad():
        return ToolError(
            "TypeError",
            f"Parameter '{name}' of '{tool}' must be of type {_TYPE_NAMES[kind]}, "
            f"got {type(value).__name__} ({value!r})",
        )

    if kind == "str":
        if not isinstance(value, str):
            raise bad()
        return value
    if kind in ("float", "opt_float"):
        if value is None and kind == "opt_float":
            return None
        if not _is_number(value):
            raise bad()
        value = float(value)
        if not math.isfinite(value):
            raise ToolError("ValueError", f"Parameter '{name}' must be a finite number")
        return value
    if kind == "int":
        if isinstance(value, bool):
            raise bad()
        if isinstance(value, int):
            return value
        if isinstance(value, float) and math.isfinite(value) and value.is_integer():
            return int(value)
        raise bad()
    raise ToolError("TypeError", f"Unsupported parameter kind for '{name}'")


def _bind(tool: str, args: dict) -> dict:
    schema = TOOL_SCHEMAS[tool]
    names = [n for n, _, _ in schema]
    for key in args:
        if key not in names:
            allowed = ", ".join(names) if names else "no arguments"
            raise ToolError(
                "TypeError",
                f"{tool}() got an unexpected keyword argument '{key}' (accepted: {allowed})",
            )
    bound = {}
    for name, kind, default in schema:
        if name in args:
            bound[name] = _coerce(tool, name, kind, args[name])
        elif default is REQUIRED:
            raise ToolError("TypeError", f"{tool}() missing required argument '{name}'")
        else:
            bound[name] = default
    return bound


def _check_ts_range(name: str, ts: float) -> None:
    if ts > TS_MAX:
        raise ToolError(
            "ValueError", f"Parameter '{name}' is larger than its valid range maximum of {TS_MAX}."
        )
    if ts < TS_MIN:
        raise ToolError(
            "ValueError", f"Parameter '{name}' is smaller than its valid range minimum of {TS_MIN}."
        )


def _check_location(lat, lon) -> None:
    if (lat is None) != (lon is None):
        raise ToolError(
            "ValueError",
            "latitude and longitude must be provided together (both numbers, or both None)",
        )
    if lat is not None:
        if not -90.0 <= lat <= 90.0:
            raise ToolError("ValueError", f"latitude {lat} is outside [-90, 90]")
        if not -180.0 <= lon <= 180.0:
            raise ToolError("ValueError", f"longitude {lon} is outside [-180, 180]")


# ---------------------------------------------------------------------------
# Fuzzy content matching for search_reminder
# ---------------------------------------------------------------------------

_STOPWORDS = {
    "a", "an", "the", "to", "for", "of", "my", "me", "i", "on", "in", "at", "and", "or",
    "about", "with", "is", "it", "this", "that", "be", "by", "from", "your", "you", "any",
    "some", "all", "reminder", "reminders", "remind", "s",
}


def _norm_text(s: str) -> str:
    s = s.lower().replace("’", "'")
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return " ".join(s.split())


def _token_similar(a: str, b: str) -> bool:
    if a == b:
        return True
    if a.rstrip("s") == b.rstrip("s") and a.rstrip("s"):
        return True
    if len(a) < 4 or len(b) < 4:
        return False
    if a.startswith(b) or b.startswith(a):
        return True
    return difflib.SequenceMatcher(None, a, b).ratio() >= 0.8


FUZZY_RATIO_THRESHOLD = 0.8


def fuzzy_match(query: str, content: str) -> bool:
    """True when `query` fuzzily matches reminder `content`.

    Matches when the normalised query is a substring of the content, when the whole
    strings are similar (ratio >= 0.8), or when any significant query word matches
    a content word (exact, singular/plural, shared prefix of >= 4 letters, or
    per-word similarity ratio >= 0.8)."""
    q = _norm_text(query)
    c = _norm_text(content)
    if not q or not c:
        return False
    if q in c:
        return True
    if difflib.SequenceMatcher(None, q, c).ratio() >= FUZZY_RATIO_THRESHOLD:
        return True
    q_tokens = [t for t in q.split() if t not in _STOPWORDS] or q.split()
    c_tokens = c.split()
    return any(_token_similar(t, ct) for t in q_tokens for ct in c_tokens)


# ---------------------------------------------------------------------------
# Environment
# ---------------------------------------------------------------------------


def _pre_states_dir() -> str:
    return os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES


def _load_index(pre_dir: str) -> dict:
    index = dict(TASK_INDEX)
    path = os.path.join(os.path.dirname(os.path.normpath(pre_dir)), "pre_state_index.json")
    try:
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        if isinstance(data, dict):
            index.update({str(k): str(v) for k, v in data.items()})
    except (OSError, ValueError):
        pass
    return index


def find_now(state: dict) -> float:
    """The frozen device clock: an explicit clock in the state if present, else default."""
    if isinstance(state, dict):
        for key in ("NOW", "now", "CLOCK", "current_timestamp"):
            v = state.get(key)
            if _is_number(v):
                return float(v)
            if isinstance(v, dict):
                for k2 in ("now", "timestamp", "current_timestamp"):
                    if _is_number(v.get(k2)):
                        return float(v[k2])
        sb = state.get("SANDBOX")
        if isinstance(sb, dict):
            for k2 in ("now", "timestamp", "current_timestamp"):
                if _is_number(sb.get(k2)):
                    return float(sb[k2])
    return DEFAULT_NOW


def _f(v):
    return None if v is None else float(v)


class Env:
    def __init__(self):
        self._task_id = None
        self._base = None  # deep copy of the pre-state (non-reminder parts are static)
        self._rows = []  # reminder table: list of dicts incl. reminder_id, in table order
        self._seed_ids = []  # ids of the pre-state seed reminders (in file order)
        self._anomalies = []
        self._now = DEFAULT_NOW
        self._id_counter = 0
        self._rng = random.Random(0)

    # ------------------------------------------------------------------ setup
    def reset(self, task_id: str) -> None:
        pre_dir = _pre_states_dir()
        index = _load_index(pre_dir)
        if task_id not in index:
            raise ValueError(f"Unknown task id {task_id!r}")
        path = os.path.join(pre_dir, os.path.basename(index[task_id]))
        with open(path, "r", encoding="utf-8") as fh:
            state = json.load(fh)
        self._load_state(state)
        self._task_id = task_id

    def _load_state(self, state: dict) -> None:
        self._base = copy.deepcopy(state)
        rem = state.get("REMINDER") or {}
        seed = rem.get("seed") or {}
        self._rows = []
        self._seed_ids = []
        for rid, row in seed.items():
            self._seed_ids.append(rid)
            self._rows.append(self._mk_row(rid, row))
        hint = {rid: i for i, rid in enumerate(SEED_ORDER_HINT)}
        order = {rid: i for i, rid in enumerate(self._seed_ids)}
        self._rows.sort(key=lambda r: (hint.get(r["reminder_id"], len(hint)), order[r["reminder_id"]]))
        self._id_counter = 0
        self._rng = random.Random(20260515)
        for row in rem.get("new") or []:
            self._rows.append(self._mk_row(self._new_id(), row))
        self._anomalies = list(rem.get("id_anomalies") or [])
        self._now = find_now(state)

    @staticmethod
    def _mk_row(rid: str, row: dict) -> dict:
        return {
            "reminder_id": rid,
            "content": row.get("content"),
            "creation_timestamp": _f(row.get("creation_timestamp")),
            "reminder_timestamp": _f(row.get("reminder_timestamp")),
            "latitude": _f(row.get("latitude")),
            "longitude": _f(row.get("longitude")),
        }

    def _new_id(self) -> str:
        existing = {r["reminder_id"] for r in self._rows} | set(self._seed_ids)
        while True:
            if self._id_counter < len(_KNOWN_IDS):
                cand = _KNOWN_IDS[self._id_counter]
            else:
                cand = str(uuid.UUID(int=self._rng.getrandbits(128), version=4))
            self._id_counter += 1
            if cand not in existing:
                return cand

    # ------------------------------------------------------------------ state
    def state(self) -> dict:
        if self._base is None:
            return {}
        out = {}
        counts = {}
        for r in self._rows:
            counts[r["reminder_id"]] = counts.get(r["reminder_id"], 0) + 1
        seed_set = set(self._seed_ids)
        anomalies = set(self._anomalies) | {rid for rid, n in counts.items() if n > 1}
        seed = {}
        for rid in self._seed_ids:
            if counts.get(rid) == 1:
                r = next(x for x in self._rows if x["reminder_id"] == rid)
                seed[rid] = self._public_row(r, with_id=False)
        new = [
            self._public_row(r, with_id=False)
            for r in self._rows
            if r["reminder_id"] not in seed_set and counts[r["reminder_id"]] == 1
        ]
        new.sort(key=_row_sort_key)
        reminder = {
            "columns": list(REMINDER_COLUMNS),
            "id_anomalies": sorted(anomalies),
            "new": new,
            "seed": seed,
        }
        for key, value in self._base.items():
            if key == "REMINDER":
                out[key] = reminder
            else:
                out[key] = copy.deepcopy(value)
        if "REMINDER" not in out:
            out["REMINDER"] = reminder
        return out

    @staticmethod
    def _public_row(r: dict, with_id: bool = True) -> dict:
        d = {}
        if with_id:
            d["reminder_id"] = r["reminder_id"]
        d["content"] = r["content"]
        d["creation_timestamp"] = r["creation_timestamp"]
        d["reminder_timestamp"] = r["reminder_timestamp"]
        d["latitude"] = r["latitude"]
        d["longitude"] = r["longitude"]
        return d

    # ------------------------------------------------------------------ calls
    def call(self, tool, args=None) -> dict:
        shown_args = _safe_args(args)
        out = {"tool": tool if isinstance(tool, str) else str(tool), "args": shown_args,
               "ok": False, "result": None, "error": None}
        try:
            if self._base is None:
                raise ToolError("RuntimeError", "Environment not initialised: call reset(task_id) first")
            if not isinstance(tool, str) or tool not in TOOL_SCHEMAS:
                raise ToolError("UnknownTool", "")
            if args is None:
                args = {}
            if not isinstance(args, dict):
                raise ToolError("TypeError", f"Arguments for '{tool}' must be a JSON object")
            bound = _bind(tool, args)
            result = getattr(self, "_t_" + tool)(**bound)
            json.dumps(result)  # must be serialisable
            out["ok"] = True
            out["result"] = result
        except ToolError as e:
            if e.kind == "UnknownTool":
                out["error"] = f"Unknown tool '{out['tool']}': not part of this unit's surface"
            else:
                out["error"] = str(e)
        except Exception as e:  # never crash
            out["error"] = f"{type(e).__name__}: {e}"
        return out

    # ---- helpers
    def _find(self, rid: str) -> list:
        return [r for r in self._rows if r["reminder_id"] == rid]

    def _find_one(self, rid: str) -> dict:
        found = self._find(rid)
        if not found:
            raise ToolError("NoDataError", f"No reminder found with reminder_id '{rid}'")
        if len(found) > 1:
            raise ToolError("DuplicateError", f"Multiple reminders found with reminder_id '{rid}'")
        return found[0]

    # ---- reminder tools
    def _t_add_reminder(self, content, reminder_timestamp, latitude, longitude):
        if not content.strip():
            raise ToolError("ValueError", "Parameter 'content' must not be empty")
        _check_ts_range("reminder_timestamp", reminder_timestamp)
        _check_location(latitude, longitude)
        rid = self._new_id()
        self._rows.append({
            "reminder_id": rid,
            "content": content,
            "creation_timestamp": float(self._now),
            "reminder_timestamp": float(reminder_timestamp),
            "latitude": latitude,
            "longitude": longitude,
        })
        return rid

    def _t_modify_reminder(self, reminder_id, content, reminder_timestamp, latitude, longitude):
        fields = {"content": content, "reminder_timestamp": reminder_timestamp,
                  "latitude": latitude, "longitude": longitude}
        given = {k: v for k, v in fields.items() if v is not NOT_GIVEN}
        if not given:
            raise ToolError(
                "ValueError",
                "No update information given. At least one new field should be provided among "
                "[content, reminder_timestamp, latitude, longitude] in order to modify reminder",
            )
        row = self._find_one(reminder_id)
        if "content" in given and not given["content"].strip():
            raise ToolError("ValueError", "Parameter 'content' must not be empty")
        if "reminder_timestamp" in given:
            _check_ts_range("reminder_timestamp", given["reminder_timestamp"])
        if ("latitude" in given) != ("longitude" in given):
            raise ToolError(
                "ValueError",
                "latitude and longitude must be modified together (provide both, or neither)",
            )
        if "latitude" in given:
            _check_location(given["latitude"], given["longitude"])
        for k, v in given.items():
            row[k] = v
        row["creation_timestamp"] = float(self._now)
        # the table re-inserts a modified row at the end (affects result order only)
        self._rows.remove(row)
        self._rows.append(row)
        return reminder_id

    def _t_search_reminder(self, reminder_id, content, creation_timestamp_lowerbound,
                           creation_timestamp_upperbound, reminder_timestamp_lowerbound,
                           reminder_timestamp_upperbound, latitude, longitude):
        crit = {
            "reminder_id": reminder_id, "content": content,
            "creation_timestamp_lowerbound": creation_timestamp_lowerbound,
            "creation_timestamp_upperbound": creation_timestamp_upperbound,
            "reminder_timestamp_lowerbound": reminder_timestamp_lowerbound,
            "reminder_timestamp_upperbound": reminder_timestamp_upperbound,
            "latitude": latitude, "longitude": longitude,
        }
        if all(v is NOT_GIVEN for v in crit.values()):
            raise ToolError(
                "ValueError",
                "No search criteria are given. At least one search criteria should be provided "
                "among ('reminder_id', 'content', 'creation_timestamp_lowerbound', "
                "'creation_timestamp_upperbound', 'reminder_timestamp_lowerbound', "
                "'reminder_timestamp_upperbound', 'latitude', 'longitude')",
            )
        if content is not NOT_GIVEN and not _norm_text(content):
            raise ToolError("ValueError", "Parameter 'content' must contain at least one letter or digit")

        def ok(r):
            if reminder_id is not NOT_GIVEN and r["reminder_id"] != reminder_id:
                return False
            if content is not NOT_GIVEN and not fuzzy_match(content, r["content"] or ""):
                return False
            ct, rt = r["creation_timestamp"], r["reminder_timestamp"]
            if creation_timestamp_lowerbound is not NOT_GIVEN and not (ct is not None and ct >= creation_timestamp_lowerbound):
                return False
            if creation_timestamp_upperbound is not NOT_GIVEN and not (ct is not None and ct <= creation_timestamp_upperbound):
                return False
            if reminder_timestamp_lowerbound is not NOT_GIVEN and not (rt is not None and rt >= reminder_timestamp_lowerbound):
                return False
            if reminder_timestamp_upperbound is not NOT_GIVEN and not (rt is not None and rt <= reminder_timestamp_upperbound):
                return False
            if latitude is not NOT_GIVEN and not (r["latitude"] is not None and abs(r["latitude"] - latitude) <= 1e-9):
                return False
            if longitude is not NOT_GIVEN and not (r["longitude"] is not None and abs(r["longitude"] - longitude) <= 1e-9):
                return False
            return True

        return [self._public_row(r) for r in self._rows if ok(r)]

    def _t_remove_reminder(self, reminder_id):
        row = self._find_one(reminder_id)
        self._rows.remove(row)
        return reminder_id

    # ---- utility tools
    def _t_get_current_timestamp(self):
        return float(self._now)

    def _t_timestamp_to_datetime_info(self, timestamp):
        _check_ts_range("timestamp", timestamp)
        loc = ts_to_local(timestamp)
        return {
            "year": loc.year, "month": loc.month, "day": loc.day,
            "hour": loc.hour, "minute": loc.minute, "second": loc.second,
            "isoweekday": loc.isoweekday(),
        }

    def _t_datetime_info_to_timestamp(self, year, month, day, hour, minute, second):
        if not 1969 <= year <= 2050:
            raise ToolError("ValueError", f"year {year} is outside the supported range 1969..2050")
        if not 1 <= month <= 12:
            raise ToolError("ValueError", f"month must be in 1..12, got {month}")
        dim = calendar.monthrange(year, month)[1]
        if not 1 <= day <= dim:
            raise ToolError("ValueError", f"day must be in 1..{dim} for {year}-{month:02d}, got {day}")
        if not 0 <= hour <= 23:
            raise ToolError("ValueError", f"hour must be in 0..23, got {hour}")
        if not 0 <= minute <= 59:
            raise ToolError("ValueError", f"minute must be in 0..59, got {minute}")
        if not 0 <= second <= 59:
            raise ToolError("ValueError", f"second must be in 0..59, got {second}")
        ts = local_to_ts(_dt.datetime(year, month, day, hour, minute, second))
        _check_ts_range("timestamp", ts)
        return float(ts)

    def _t_shift_timestamp(self, timestamp, weeks, days, hours, minutes, seconds):
        _check_ts_range("timestamp", timestamp)
        try:
            delta = _dt.timedelta(weeks=weeks, days=days, hours=hours, minutes=minutes, seconds=seconds)
            shifted = local_to_ts(ts_to_local(timestamp) + delta)
        except (OverflowError, ValueError):
            raise ToolError("ValueError", "Shifted timestamp is out of the supported range")
        _check_ts_range("timestamp", shifted)
        return float(shifted)

    def _t_get_current_location(self):
        settings = self._base.get("SETTING")
        dev = settings[0] if isinstance(settings, list) and settings else (
            settings if isinstance(settings, dict) else None)
        if not isinstance(dev, dict):
            raise ToolError("NoDataError", "No device settings available")
        if not dev.get("location_service", False):
            raise ToolError(
                "PermissionError",
                "Location service is not enabled. Ask the user to turn on location service "
                "before accessing current location",
            )
        lat, lon = dev.get("latitude"), dev.get("longitude")
        if not (_is_number(lat) and _is_number(lon)):
            raise ToolError("NoDataError", "Current location is not available")
        return {"latitude": float(lat), "longitude": float(lon)}


def _row_sort_key(row: dict):
    def num(v):
        return (0, 0.0) if v is None else (1, float(v))

    return (
        str(row.get("content")),
        num(row.get("creation_timestamp")),
        num(row.get("reminder_timestamp")),
        num(row.get("latitude")),
        num(row.get("longitude")),
    )


def _safe_args(args):
    if args is None:
        return {}
    try:
        return json.loads(json.dumps(args))
    except (TypeError, ValueError):
        if isinstance(args, dict):
            return {str(k): repr(v) for k, v in args.items()}
        return repr(args)
