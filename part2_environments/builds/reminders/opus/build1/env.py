"""Simulated phone (reminder app + date/time + location utilities) for agent evaluation.

Python 3.12 standard library only.  Deterministic: the device clock is derived from the
pre-state (see ``device_now``), the time zone (America/Los_Angeles) is implemented with
fixed US DST rules (no tz database files are read), and new reminder ids are uuid5 values
derived from the task id and a per-episode counter.
"""

from __future__ import annotations

import copy
import difflib
import json
import math
import os
import re
import uuid
from datetime import date, datetime, timedelta

DEFAULT_PRE_STATES = (
    "<data>/pre_states"
)

# Fallback copy of spec/pre_state_index.json (used when the index file cannot be read).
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

REMINDER_COLUMNS = [
    "reminder_id",
    "content",
    "creation_timestamp",
    "reminder_timestamp",
    "latitude",
    "longitude",
]

# Used only if a state contains no timestamps at all (never the case for the spec pre-states).
FALLBACK_NOW = 1778862600.0  # Fri 2026-05-15 09:30:00 America/Los_Angeles

# ---------------------------------------------------------------------------------------
# Time zone: America/Los_Angeles with fixed rules (PST = UTC-8, PDT = UTC-7).
# 2007+: DST from 2nd Sunday of March 02:00 to 1st Sunday of November 02:00.
# before 2007: 1st Sunday of April to last Sunday of October (1987-2006 rule, used for all
# earlier years as well).
# ---------------------------------------------------------------------------------------
_EPOCH = datetime(1970, 1, 1)
_PST = -8 * 3600
_PDT = -7 * 3600


def _nth_sunday(year: int, month: int, n: int) -> date:
    d = date(year, month, 1)
    first = d + timedelta(days=(6 - d.weekday()) % 7)
    return first + timedelta(weeks=n - 1)


def _last_sunday(year: int, month: int) -> date:
    nxt = date(year + (month == 12), month % 12 + 1, 1)
    last = nxt - timedelta(days=1)
    return last - timedelta(days=(last.weekday() - 6) % 7)


def _dst_local_bounds(year: int) -> tuple[datetime, datetime]:
    """Local wall-clock datetimes at which DST starts (in standard time) and ends (in DST)."""
    if year >= 2007:
        start, end = _nth_sunday(year, 3, 2), _nth_sunday(year, 11, 1)
    else:
        start, end = _nth_sunday(year, 4, 1), _last_sunday(year, 10)
    return (
        datetime(start.year, start.month, start.day, 2),
        datetime(end.year, end.month, end.day, 2),
    )


def utc_offset(ts: float) -> int:
    """UTC offset in seconds at POSIX timestamp ``ts``."""
    year = (_EPOCH + timedelta(seconds=ts)).year
    start_l, end_l = _dst_local_bounds(year)
    start_utc = (start_l - _EPOCH).total_seconds() - _PST
    end_utc = (end_l - _EPOCH).total_seconds() - _PDT
    return _PDT if start_utc <= ts < end_utc else _PST


def ts_to_local(ts: float) -> datetime:
    """POSIX timestamp -> naive local datetime (America/Los_Angeles)."""
    return _EPOCH + timedelta(seconds=ts + utc_offset(ts))


def local_to_ts(local: datetime) -> float:
    """Naive local datetime -> POSIX timestamp.

    Non-existent times (spring-forward gap) and ambiguous times (fall-back hour) use
    fold=0 semantics: the offset in force before the transition.
    """
    start_l, end_l = _dst_local_bounds(local.year)
    if start_l + timedelta(hours=1) <= local < end_l:
        off = _PDT
    else:
        off = _PST  # includes the gap hour (offset before the transition)
    return float((local - _EPOCH).total_seconds() - off)


# ---------------------------------------------------------------------------------------
# State helpers (shared logic, duplicated in verifier.py on purpose so it stays standalone)
# ---------------------------------------------------------------------------------------


def iter_reminder_rows(state):
    """Yield (container_name, key, row) for every reminder row in a state."""
    rem = state.get("REMINDER") if isinstance(state, dict) else None
    if isinstance(rem, dict):
        if any(k in rem for k in ("seed", "new", "id_anomalies")):
            seed = rem.get("seed")
            if isinstance(seed, dict):
                for rid, row in seed.items():
                    if isinstance(row, dict):
                        yield ("seed", rid, row)
            for name in ("id_anomalies", "new"):
                lst = rem.get(name)
                if isinstance(lst, list):
                    for i, row in enumerate(lst):
                        if isinstance(row, dict):
                            yield (name, i, row)
        else:  # plain {id: row} mapping
            for rid, row in rem.items():
                if isinstance(row, dict):
                    yield ("seed", rid, row)
    elif isinstance(rem, list):
        for i, row in enumerate(rem):
            if isinstance(row, dict):
                yield ("list", i, row)


def _row_id(container, key, row):
    if container == "seed":
        return key
    return row.get("reminder_id")


def public_row(container, key, row) -> dict:
    return {
        "reminder_id": _row_id(container, key, row),
        "content": row.get("content"),
        "creation_timestamp": row.get("creation_timestamp"),
        "reminder_timestamp": row.get("reminder_timestamp"),
        "latitude": row.get("latitude"),
        "longitude": row.get("longitude"),
    }


def _num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def device_now(state) -> float:
    """The device clock for an episode, derived from its pre-state.

    1. An explicit clock in the state wins (top-level CLOCK/NOW/current_timestamp, or a
       ``current_timestamp`` field in the SETTING row) - not present in the spec states.
    2. Otherwise: the most recent recorded activity (message creation or reminder creation
       timestamp), rounded *up* to the next half-hour mark.  For state_000 this gives
       Fri 2026-05-15 09:30:00 PDT (1778862600), which matches the seed data (reminders
       created exactly 1 h / 1 day / 3 days earlier, one due 1 minute earlier).
    The clock does not advance during an episode.
    """
    if isinstance(state, dict):
        for k in ("CLOCK", "NOW", "current_timestamp", "now"):
            v = state.get(k)
            if _num(v):
                return float(v)
            if isinstance(v, dict):
                for kk in ("current_timestamp", "timestamp", "now"):
                    if _num(v.get(kk)):
                        return float(v[kk])
        st = state.get("SETTING")
        rows = st if isinstance(st, list) else [st] if isinstance(st, dict) else []
        for r in rows:
            if isinstance(r, dict):
                for kk in ("current_timestamp", "timestamp", "now"):
                    if _num(r.get(kk)):
                        return float(r[kk])
    stamps = []
    if isinstance(state, dict):
        msgs = state.get("MESSAGING")
        if isinstance(msgs, list):
            for m in msgs:
                if isinstance(m, dict) and _num(m.get("creation_timestamp")):
                    stamps.append(float(m["creation_timestamp"]))
        for c, k, row in iter_reminder_rows(state):
            if _num(row.get("creation_timestamp")):
                stamps.append(float(row["creation_timestamp"]))
    if not stamps:
        return FALLBACK_NOW
    return float(math.ceil(max(stamps) / 1800.0) * 1800)


# ---------------------------------------------------------------------------------------
# Fuzzy matching for search_reminder(content=...)
# ---------------------------------------------------------------------------------------
_STOP = {
    "a", "an", "the", "to", "my", "for", "of", "on", "at", "in", "and", "or", "about",
    "reminder", "reminders", "remind", "me", "i", "is", "it", "with", "s",
}
FUZZY_THRESHOLD = 0.85


def _norm_text(s: str) -> str:
    return " ".join(re.sub(r"[^0-9a-z]+", " ", s.lower()).split())


def _token_match(q: str, c: str) -> bool:
    if q == c:
        return True
    short, long_ = (q, c) if len(q) <= len(c) else (c, q)
    if len(short) >= 4 and long_.startswith(short):
        return True
    if len(short) >= 5 and difflib.SequenceMatcher(None, q, c).ratio() >= FUZZY_THRESHOLD:
        return True
    return False


def fuzzy_match(query: str, content) -> bool:
    if not isinstance(content, str):
        return False
    q, c = _norm_text(query), _norm_text(content)
    if not q:
        return False
    if q in c:
        return True
    # partial ratio: best window of the content with the query's length
    if len(q) >= 4:
        if len(q) >= len(c):
            best = difflib.SequenceMatcher(None, q, c).ratio()
        else:
            best = 0.0
            for i in range(len(c) - len(q) + 1):
                r = difflib.SequenceMatcher(None, q, c[i : i + len(q)]).ratio()
                if r > best:
                    best = r
        if best >= FUZZY_THRESHOLD:
            return True
    # every meaningful query token must match some content token
    q_tokens = [t for t in q.split() if t not in _STOP and len(t) >= 2]
    c_tokens = c.split()
    if q_tokens and all(any(_token_match(t, ct) for ct in c_tokens) for t in q_tokens):
        return True
    return False


# ---------------------------------------------------------------------------------------
# Argument validation
# ---------------------------------------------------------------------------------------
_REQ = object()  # required, no default
_NG = object()  # NOT_GIVEN


class ToolError(Exception):
    pass


def _err(kind: str, msg: str) -> ToolError:
    return ToolError(f"{kind}: {msg}")


TOOL_SPECS = {
    "add_reminder": {
        "content": ("str", _REQ),
        "reminder_timestamp": ("float", _REQ),
        "latitude": ("opt_float", None),
        "longitude": ("opt_float", None),
    },
    "modify_reminder": {
        "reminder_id": ("str", _REQ),
        "content": ("str", _NG),
        "reminder_timestamp": ("float", _NG),
        "latitude": ("opt_float", _NG),
        "longitude": ("opt_float", _NG),
    },
    "search_reminder": {
        "reminder_id": ("str", _NG),
        "content": ("str", _NG),
        "creation_timestamp_lowerbound": ("float", _NG),
        "creation_timestamp_upperbound": ("float", _NG),
        "reminder_timestamp_lowerbound": ("float", _NG),
        "reminder_timestamp_upperbound": ("float", _NG),
        "latitude": ("float", _NG),
        "longitude": ("float", _NG),
    },
    "remove_reminder": {"reminder_id": ("str", _REQ)},
    "get_current_timestamp": {},
    "timestamp_to_datetime_info": {"timestamp": ("float", _REQ)},
    "datetime_info_to_timestamp": {
        "year": ("int", _REQ),
        "month": ("int", _REQ),
        "day": ("int", _REQ),
        "hour": ("int", _REQ),
        "minute": ("int", _REQ),
        "second": ("int", _REQ),
    },
    "shift_timestamp": {
        "timestamp": ("float", _REQ),
        "weeks": ("int", 0),
        "days": ("int", 0),
        "hours": ("int", 0),
        "minutes": ("int", 0),
        "seconds": ("int", 0),
    },
    "get_current_location": {},
}


def _coerce(tool: str, name: str, kind: str, value):
    where = f"argument '{name}' of {tool}"
    if kind == "str":
        if not isinstance(value, str):
            raise _err("TypeError", f"{where} must be a string, got {type(value).__name__}")
        return value
    if kind in ("float", "opt_float"):
        if value is None and kind == "opt_float":
            return None
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise _err("TypeError", f"{where} must be a number, got {type(value).__name__}")
        if not math.isfinite(value):
            raise _err("ValueError", f"{where} must be a finite number")
        return float(value)
    if kind == "int":
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise _err("TypeError", f"{where} must be an integer, got {type(value).__name__}")
        if isinstance(value, float):
            if not math.isfinite(value) or not value.is_integer():
                raise _err("TypeError", f"{where} must be an integer, got {value!r}")
            value = int(value)
        return value
    raise _err("TypeError", f"{where}: unsupported type")


def validate_args(tool: str, args: dict) -> dict:
    spec = TOOL_SPECS[tool]
    unknown = sorted(str(k) for k in args if k not in spec)
    if unknown:
        allowed = ", ".join(spec) or "(none)"
        raise _err(
            "TypeError",
            f"{tool} got unexpected argument(s) {', '.join(repr(u) for u in unknown)}; allowed: {allowed}",
        )
    out = {}
    for name, (kind, default) in spec.items():
        present = name in args
        value = args.get(name)
        # JSON null for a parameter whose type does not admit None means "not given".
        if present and value is None and kind != "opt_float":
            present = False
        if not present:
            if default is _REQ:
                raise _err("TypeError", f"{tool} missing required argument '{name}'")
            out[name] = default
            continue
        out[name] = _coerce(tool, name, kind, value)
    return out


def _check_ts_range(ts: float, name: str) -> None:
    try:
        ts_to_local(ts)
    except (OverflowError, ValueError):
        raise _err("ValueError", f"{name} {ts!r} is out of the supported range") from None


def _check_location(lat, lon) -> None:
    if (lat is None) != (lon is None):
        raise _err(
            "ValueError",
            "latitude and longitude must be given together (both numbers, or both null)",
        )
    if lat is not None:
        if not -90.0 <= lat <= 90.0:
            raise _err("ValueError", f"latitude {lat!r} must be within [-90, 90]")
        if not -180.0 <= lon <= 180.0:
            raise _err("ValueError", f"longitude {lon!r} must be within [-180, 180]")


def _jsonable(x):
    try:
        return json.loads(json.dumps(x))
    except (TypeError, ValueError):
        return repr(x)


# ---------------------------------------------------------------------------------------
# Environment
# ---------------------------------------------------------------------------------------


class Env:
    def __init__(self) -> None:
        self._state: dict | None = None
        self._task_id: str | None = None
        self._now: float = FALLBACK_NOW
        self._counter = 0
        self.trace: list[dict] = []

    # -- episode control ------------------------------------------------------------
    @staticmethod
    def _pre_state_path(task_id: str) -> str:
        pre_dir = os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES
        index_path = os.path.join(os.path.dirname(os.path.normpath(pre_dir)), "pre_state_index.json")
        mapping = None
        try:
            with open(index_path, encoding="utf-8") as f:
                mapping = json.load(f)
        except (OSError, ValueError):
            mapping = None
        if not isinstance(mapping, dict) or task_id not in mapping:
            mapping = TASK_TO_FILE
        if task_id not in mapping:
            raise ValueError(f"Unknown task_id {task_id!r}")
        return os.path.join(pre_dir, os.path.basename(str(mapping[task_id])))

    def reset(self, task_id: str) -> None:
        path = self._pre_state_path(task_id)
        with open(path, encoding="utf-8") as f:
            state = json.load(f)
        if not isinstance(state, dict):
            raise ValueError(f"Pre-state {path} is not a JSON object")
        self._state = state
        self._task_id = task_id
        self._now = device_now(state)
        self._counter = 0
        self.trace = []

    def state(self) -> dict:
        return copy.deepcopy(self._state) if self._state is not None else {}

    # -- tool dispatch --------------------------------------------------------------
    def call(self, tool: str, args: dict) -> dict:
        shown_args = _jsonable(args) if args is not None else {}
        entry = {"tool": tool if isinstance(tool, str) else repr(tool), "args": shown_args,
                 "ok": False, "result": None, "error": None}
        try:
            if not isinstance(tool, str) or tool not in TOOL_SPECS:
                raise ToolError(f"Unknown tool {tool!r}: not part of this unit's surface")
            if args is None:
                args = {}
            if not isinstance(args, dict):
                raise _err("TypeError", f"arguments for {tool} must be a JSON object")
            if self._state is None:
                raise _err("RuntimeError", "environment not reset; call reset(task_id) first")
            clean = validate_args(tool, args)
            result = getattr(self, "_t_" + tool)(**clean)
            entry["ok"] = True
            entry["result"] = _jsonable(result)
        except ToolError as e:
            entry["error"] = str(e)
        except Exception as e:  # never crash
            entry["error"] = f"InternalError: {type(e).__name__}: {e}"
        self.trace.append(copy.deepcopy(entry))
        return entry

    # -- storage helpers ------------------------------------------------------------
    def _rows(self):
        return list(iter_reminder_rows(self._state))

    def _find(self, reminder_id: str):
        return [(c, k, r) for (c, k, r) in self._rows() if _row_id(c, k, r) == reminder_id]

    def _new_id(self) -> str:
        existing = {_row_id(c, k, r) for (c, k, r) in self._rows()}
        while True:
            self._counter += 1
            rid = str(uuid.uuid5(uuid.NAMESPACE_URL, f"edrift-reminder/{self._task_id}/{self._counter}"))
            if rid not in existing:
                return rid

    def _append_row(self, row: dict) -> None:
        rem = self._state.get("REMINDER")
        if isinstance(rem, list):
            rem.append(row)
            return
        if not isinstance(rem, dict):
            rem = {"columns": list(REMINDER_COLUMNS), "id_anomalies": [], "new": [], "seed": {}}
            self._state["REMINDER"] = rem
        if any(k in rem for k in ("seed", "new", "id_anomalies")):
            if not isinstance(rem.get("new"), list):
                rem["new"] = []
            rem["new"].append(row)
        else:  # plain {id: row} mapping
            rem[row["reminder_id"]] = {k: v for k, v in row.items() if k != "reminder_id"}

    def _delete_rows(self, found) -> None:
        rem = self._state.get("REMINDER")
        by_list: dict[str, list[int]] = {}
        for c, k, _ in found:
            if c == "seed":
                seed = rem.get("seed") if "seed" in rem or "new" in rem or "id_anomalies" in rem else rem
                seed.pop(k, None)
            else:
                by_list.setdefault(c, []).append(k)
        for c, idxs in by_list.items():
            lst = rem if c == "list" else rem.get(c)
            for i in sorted(idxs, reverse=True):
                del lst[i]

    # -- reminder tools -------------------------------------------------------------
    def _t_add_reminder(self, content, reminder_timestamp, latitude, longitude):
        if not content.strip():
            raise _err("ValueError", "content must be a non-empty string")
        _check_ts_range(reminder_timestamp, "reminder_timestamp")
        _check_location(latitude, longitude)
        rid = self._new_id()
        row = {
            "reminder_id": rid,
            "content": content,
            "creation_timestamp": float(self._now),
            "reminder_timestamp": float(reminder_timestamp),
            "latitude": latitude,
            "longitude": longitude,
        }
        self._append_row(row)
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
            if v is not _NG
        }
        if not updates:
            raise _err("ValueError", "no field to modify was given (content, reminder_timestamp, latitude, longitude)")
        found = self._find(reminder_id)
        if not found:
            raise _err("NoDataError", f"no reminder with reminder_id {reminder_id!r}")
        if len(found) > 1:
            raise _err("DuplicateError", f"multiple reminders share reminder_id {reminder_id!r}")
        c, k, row = found[0]
        if "content" in updates and not updates["content"].strip():
            raise _err("ValueError", "content must be a non-empty string")
        if "reminder_timestamp" in updates:
            _check_ts_range(updates["reminder_timestamp"], "reminder_timestamp")
        new_lat = updates.get("latitude", row.get("latitude"))
        new_lon = updates.get("longitude", row.get("longitude"))
        _check_location(new_lat, new_lon)
        for f, v in updates.items():
            row[f] = v
        row["creation_timestamp"] = float(self._now)
        return public_row(c, k, row)

    def _t_search_reminder(self, **crit):
        given = {k: v for k, v in crit.items() if v is not _NG}
        if not given:
            raise _err("ValueError", "at least one search criterion must be provided")
        if "content" in given and not _norm_text(given["content"]):
            raise _err("ValueError", "content search string must contain letters or digits")
        out = []
        for c, k, row in self._rows():
            pub = public_row(c, k, row)
            if "reminder_id" in given and pub["reminder_id"] != given["reminder_id"]:
                continue
            if "content" in given and not fuzzy_match(given["content"], pub["content"]):
                continue
            ok = True
            for field, lo_key, hi_key in (
                ("creation_timestamp", "creation_timestamp_lowerbound", "creation_timestamp_upperbound"),
                ("reminder_timestamp", "reminder_timestamp_lowerbound", "reminder_timestamp_upperbound"),
            ):
                v = pub[field]
                if lo_key in given and not (_num(v) and v >= given[lo_key]):
                    ok = False
                if hi_key in given and not (_num(v) and v <= given[hi_key]):
                    ok = False
            for field in ("latitude", "longitude"):
                if field in given:
                    v = pub[field]
                    if not (_num(v) and abs(v - given[field]) <= 1e-9):
                        ok = False
            if ok:
                out.append(copy.deepcopy(pub))
        return out

    def _t_remove_reminder(self, reminder_id):
        found = self._find(reminder_id)
        if not found:
            raise _err("NoDataError", f"no reminder with reminder_id {reminder_id!r}")
        self._delete_rows(found)
        return reminder_id

    # -- utility tools --------------------------------------------------------------
    def _t_get_current_timestamp(self):
        return float(self._now)

    def _t_timestamp_to_datetime_info(self, timestamp):
        try:
            d = ts_to_local(timestamp)
        except (OverflowError, ValueError):
            raise _err("ValueError", f"timestamp {timestamp!r} is out of the supported range") from None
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
        except (ValueError, OverflowError) as e:
            raise _err("ValueError", f"invalid date/time: {e}") from None
        try:
            return local_to_ts(d)
        except (OverflowError, ValueError):
            raise _err("ValueError", "date/time is out of the supported range") from None

    def _t_shift_timestamp(self, timestamp, weeks, days, hours, minutes, seconds):
        # weeks/days shift the local calendar date (same wall-clock time); hours/minutes/
        # seconds shift elapsed time.
        try:
            local = ts_to_local(timestamp)
            if weeks or days:
                frac = timestamp - math.floor(timestamp)
                shifted_local = local + timedelta(weeks=weeks, days=days)
                base = local_to_ts(shifted_local.replace(microsecond=0)) + frac
            else:
                base = float(timestamp)
            result = base + timedelta(hours=hours, minutes=minutes, seconds=seconds).total_seconds()
            ts_to_local(result)
        except (OverflowError, ValueError):
            raise _err("ValueError", "shifted timestamp is out of the supported range") from None
        return float(result)

    def _t_get_current_location(self):
        settings = self._state.get("SETTING")
        row = None
        if isinstance(settings, list) and settings and isinstance(settings[0], dict):
            row = settings[0]
        elif isinstance(settings, dict):
            row = settings
        if row is None:
            raise _err("NoDataError", "device settings are unavailable")
        if not row.get("location_service"):
            raise _err("PermissionError", "location service is turned off; current location is not accessible")
        lat, lon = row.get("latitude"), row.get("longitude")
        if not (_num(lat) and _num(lon)):
            raise _err("NoDataError", "current location is unavailable")
        return {"latitude": float(lat), "longitude": float(lon)}
