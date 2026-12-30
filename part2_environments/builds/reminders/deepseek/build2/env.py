"""Simulated reminder-phone environment.

The environment is intentionally small and deterministic.  It exposes the nine
tools documented in ``tools.json`` and keeps its state in the same JSON shape as
the supplied pre-state files.

Time is *not* read from the wall clock.  The scenario clock is inferred from the
pre-state when possible (a handful of optional ``now``/``current_timestamp``
fields are understood); for the supplied state_000 the scenario clock is
2026-05-15 09:30:00 America/Los_Angeles.
"""

from __future__ import annotations

import copy
import datetime as _dt
import difflib
import json
import math
import os
import uuid
import zoneinfo

TZ_NAME = "America/Los_Angeles"
TZ = zoneinfo.ZoneInfo(TZ_NAME)

# Scenario clock for the supplied pre-state.  See DECISIONS.md.
DEFAULT_NOW = 1778862600.0  # 2026-05-15T09:30:00-07:00

DEFAULT_PRE_STATES = (
    "<data>/pre_states"
)

# Fallback task -> pre-state file map (relative to the pre-state directory).
EMBEDDED_TASK_MAP = {
    "t01_add_passport_date": "state_000.json",
    "t02_add_tomorrow_5pm_milk": "state_000.json",
    "t03_add_weekday_recycling": "state_000.json",
    "t04_add_in_two_hours_laundry": "state_000.json",
    "t05_add_tomorrow_evening_grandma": "state_000.json",
    "t06_add_here_bike": "state_000.json",
    "t07_add_same_place_swimsuit": "state_000.json",
    "t08_add_two_tuesday": "state_000.json",
    "t09_modify_upcoming_tomorrow": "state_000.json",
    "t10_modify_saturday_mom_to_sunday": "state_000.json",
    "t11_modify_snooze_expense": "state_000.json",
    "t12_modify_dentist_content": "state_000.json",
    "t13_modify_drycleaning_here": "state_000.json",
    "t14_remove_upcoming": "state_000.json",
    "t15_remove_warriors": "state_000.json",
    "t16_remove_gone_off": "state_000.json",
    "t17_answer_upcoming": "state_000.json",
    "t18_answer_created_yesterday": "state_000.json",
    "t19_answer_due_yesterday": "state_000.json",
    "t20_answer_dentist_when": "state_000.json",
    "t21_answer_count_tickets": "state_000.json",
    "t22_noop_plants_exist": "state_000.json",
    "t23_noop_no_cat_reminder": "state_000.json",
}

_RECORD_FIELDS = (
    "content",
    "creation_timestamp",
    "reminder_timestamp",
    "latitude",
    "longitude",
)


class NoDataError(Exception):
    """Raised when a reminder / datum cannot be found."""


class DuplicateError(Exception):
    """Raised when a reminder id is ambiguous."""


# ---------------------------------------------------------------------------
# small helpers
# ---------------------------------------------------------------------------

def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def _finite(value):
    return _is_number(value) and math.isfinite(float(value))


def _norm_text(value):
    return " ".join(str(value).strip().lower().split())


def _partial_ratio(query, text):
    """A conservative partial-string similarity in [0, 1]."""
    q = _norm_text(query)
    t = _norm_text(text)
    if not q:
        return 1.0
    if q == t or q in t:
        return 1.0
    if not t:
        return 0.0
    # Token-set style matching: all query words present in any order.
    q_tokens = set(q.split())
    t_tokens = set(t.split())
    if q_tokens and q_tokens <= t_tokens:
        return 1.0
    if len(q) > len(t):
        q, t = t, q
        if q in t:
            return 1.0
    best = difflib.SequenceMatcher(None, q, t).ratio()
    width = len(q)
    if width and width <= len(t):
        for start in range(0, len(t) - width + 1):
            best = max(
                best,
                difflib.SequenceMatcher(None, q, t[start:start + width]).ratio(),
            )
    return best


def _infer_now(state):
    """Find an explicit scenario clock in a state, else use DEFAULT_NOW."""
    if not isinstance(state, dict):
        return DEFAULT_NOW
    for key in (
        "NOW",
        "now",
        "current_timestamp",
        "CURRENT_TIMESTAMP",
        "now_timestamp",
        "timestamp",
        "clock",
    ):
        value = state.get(key)
        if _finite(value):
            return float(value)
    sandbox = state.get("SANDBOX")
    if isinstance(sandbox, dict):
        for key in ("now", "current_timestamp", "timestamp", "clock"):
            value = sandbox.get(key)
            if _finite(value):
                return float(value)
    setting = state.get("SETTING")
    if isinstance(setting, list):
        for row in setting:
            if not isinstance(row, dict):
                continue
            for key in ("now", "current_timestamp", "timestamp", "clock"):
                value = row.get(key)
                if _finite(value):
                    return float(value)
    return DEFAULT_NOW


# ---------------------------------------------------------------------------
# schema description
# ---------------------------------------------------------------------------

# kind: "str", "float", "int", "opt_float", "opt_str", "opt_float_or_null"
SCHEMAS = {
    "add_reminder": {
        "required": {
            "content": "str",
            "reminder_timestamp": "float",
        },
        "optional": {
            "latitude": "opt_float_or_null",
            "longitude": "opt_float_or_null",
        },
    },
    "modify_reminder": {
        "required": {"reminder_id": "str"},
        "optional": {
            "content": "opt_str_nonnull",
            "reminder_timestamp": "opt_float_nonnull",
            "latitude": "opt_float_or_null",
            "longitude": "opt_float_or_null",
        },
    },
    "search_reminder": {
        "required": {},
        "optional": {
            "reminder_id": "opt_str_nonnull",
            "content": "opt_str_nonnull",
            "creation_timestamp_lowerbound": "opt_float_nonnull",
            "creation_timestamp_upperbound": "opt_float_nonnull",
            "reminder_timestamp_lowerbound": "opt_float_nonnull",
            "reminder_timestamp_upperbound": "opt_float_nonnull",
            "latitude": "opt_float_or_null",
            "longitude": "opt_float_or_null",
        },
    },
    "remove_reminder": {
        "required": {"reminder_id": "str"},
        "optional": {},
    },
    "get_current_timestamp": {"required": {}, "optional": {}},
    "timestamp_to_datetime_info": {
        "required": {"timestamp": "float"},
        "optional": {},
    },
    "datetime_info_to_timestamp": {
        "required": {
            "year": "int",
            "month": "int",
            "day": "int",
            "hour": "int",
            "minute": "int",
            "second": "int",
        },
        "optional": {},
    },
    "shift_timestamp": {
        "required": {"timestamp": "float"},
        "optional": {
            "weeks": "opt_int",
            "days": "opt_int",
            "hours": "opt_int",
            "minutes": "opt_int",
            "seconds": "opt_int",
        },
    },
    "get_current_location": {"required": {}, "optional": {}},
}


def _validate_args(tool, args):
    """Return (normalised_args, error_string_or_None)."""
    if not isinstance(args, dict):
        return None, "Arguments must be a JSON object (dict)"
    schema = SCHEMAS[tool]
    required = schema["required"]
    optional = schema["optional"]
    allowed = set(required) | set(optional)

    unknown = sorted(set(args) - allowed, key=lambda item: str(item))
    if unknown:
        return None, (
            "Unexpected argument(s) for %s: %s"
            % (tool, ", ".join(repr(k) for k in unknown))
        )
    missing = sorted(set(required) - set(args))
    if missing:
        return None, (
            "Missing required argument(s) for %s: %s"
            % (tool, ", ".join(repr(k) for k in missing))
        )

    normalised = {}
    for name, value in args.items():
        kind = required.get(name) or optional.get(name)
        if kind == "str":
            if not isinstance(value, str):
                return None, "Argument %r must be a string" % (name,)
            normalised[name] = value
        elif kind == "opt_str_nonnull":
            if value is None:
                return None, "Argument %r must be a string (null is not allowed)" % (name,)
            if not isinstance(value, str):
                return None, "Argument %r must be a string" % (name,)
            normalised[name] = value
        elif kind == "float":
            if not _finite(value):
                return None, "Argument %r must be a finite number" % (name,)
            normalised[name] = float(value)
        elif kind == "opt_float_nonnull":
            if not _finite(value):
                return None, "Argument %r must be a finite number (null is not allowed)" % (name,)
            normalised[name] = float(value)
        elif kind == "opt_float_or_null":
            if value is None:
                normalised[name] = None
            elif not _finite(value):
                return None, "Argument %r must be a finite number or null" % (name,)
            else:
                normalised[name] = float(value)
        elif kind == "int":
            if not _is_int(value):
                return None, "Argument %r must be an integer" % (name,)
            normalised[name] = int(value)
        elif kind == "opt_int":
            if isinstance(value, float) and math.isfinite(value) and value.is_integer():
                value = int(value)
            if not _is_int(value):
                return None, "Argument %r must be an integer" % (name,)
            normalised[name] = int(value)
        else:  # pragma: no cover - schema programming error
            return None, "Internal schema error for %r" % (name,)

    for name in ("latitude", "longitude"):
        if name in normalised and normalised[name] is not None:
            if name == "latitude" and not (-90.0 <= normalised[name] <= 90.0):
                return None, "latitude must be between -90 and 90"
            if name == "longitude" and not (-180.0 <= normalised[name] <= 180.0):
                return None, "longitude must be between -180 and 180"
    return normalised, None


# ---------------------------------------------------------------------------
# Env
# ---------------------------------------------------------------------------

class Env:
    """A tiny stateful simulator of the reminder app + utility tools."""

    def __init__(self, pre_states_dir=None):
        self._pre_states_dir = pre_states_dir
        self.task_id = None
        self._state = None
        self.now = DEFAULT_NOW
        self._seed = {}
        self._new_rows = []
        self._new_ids = []
        self._columns = list(_RECORD_FIELDS)
        self._id_anomalies = []
        self._counter = 0
        self._index_cache = None
        self._duplicate_ids = set()

    # -- pre-state loading --------------------------------------------------

    @property
    def pre_states_dir(self):
        if self._pre_states_dir:
            return self._pre_states_dir
        return os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES

    def _index_candidates(self):
        pre_dir = os.path.abspath(self.pre_states_dir)
        parent = os.path.dirname(pre_dir)
        return [
            os.path.join(parent, "pre_state_index.json"),
            os.path.join(pre_dir, "pre_state_index.json"),
        ]

    def _load_index(self):
        if self._index_cache is not None:
            return self._index_cache
        index = None
        for path in self._index_candidates():
            try:
                if os.path.isfile(path):
                    with open(path, "r", encoding="utf-8") as handle:
                        loaded = json.load(handle)
                    if isinstance(loaded, dict):
                        index = loaded
                        break
            except Exception:
                continue
        if index is None:
            index = dict(EMBEDDED_TASK_MAP)
        self._index_cache = (index, [p for p in self._index_candidates()])
        return self._index_cache

    def _resolve_state_path(self, task_id):
        index, index_paths = self._load_index()
        if task_id not in index and task_id not in EMBEDDED_TASK_MAP:
            raise KeyError("Unknown task_id %r" % (task_id,))
        pre_dir = os.path.abspath(self.pre_states_dir)
        parent = os.path.dirname(pre_dir)
        rel = index.get(task_id)
        candidates = []
        if isinstance(rel, str) and rel:
            if os.path.isabs(rel):
                candidates.append(rel)
            else:
                # index values are normally relative to the directory that
                # contains the pre_states folder.
                candidates.append(os.path.join(parent, rel))
                candidates.append(os.path.join(pre_dir, rel))
                candidates.append(os.path.join(pre_dir, os.path.basename(rel)))
                for index_path in index_paths:
                    candidates.append(
                        os.path.join(os.path.dirname(index_path), rel)
                    )
        if task_id in EMBEDDED_TASK_MAP:
            embedded = EMBEDDED_TASK_MAP[task_id]
            candidates.append(os.path.join(pre_dir, embedded))
            candidates.append(os.path.join(pre_dir, os.path.basename(embedded)))
        for path in candidates:
            if os.path.isfile(path):
                return path
        # Last resort: a single state file in the directory.
        try:
            files = sorted(
                name for name in os.listdir(pre_dir) if name.endswith(".json")
            )
        except OSError:
            files = []
        if len(files) == 1:
            return os.path.join(pre_dir, files[0])
        raise FileNotFoundError(
            "Could not resolve pre-state for task %r in %r" % (task_id, pre_dir)
        )

    def _load_state(self, task_id):
        path = self._resolve_state_path(task_id)
        with open(path, "r", encoding="utf-8") as handle:
            state = json.load(handle)
        if not isinstance(state, dict):
            raise ValueError("Pre-state %r is not a JSON object" % (path,))
        return state

    def reset(self, task_id: str) -> None:
        state = self._load_state(task_id)
        self.task_id = task_id
        self._state = copy.deepcopy(state)
        self.now = _infer_now(self._state)
        self._counter = 0

        reminders = self._state.get("REMINDER")
        reminders = reminders if isinstance(reminders, dict) else {}
        columns = reminders.get("columns")
        if isinstance(columns, list) and columns:
            # Preserve the declared column list verbatim (it includes the
            # reminder_id column, which is stored as the seed mapping key).
            self._columns = [c for c in columns if isinstance(c, str)]
        else:
            self._columns = ["reminder_id", *_RECORD_FIELDS]

        anomalies = reminders.get("id_anomalies")
        self._id_anomalies = copy.deepcopy(anomalies) if isinstance(anomalies, list) else []

        seed = reminders.get("seed")
        self._seed = {}
        self._new_rows = []
        self._new_ids = []
        if isinstance(seed, dict):
            for rid, value in seed.items():
                if isinstance(value, dict):
                    # Preserve any extra columns a custom pre-state may carry.
                    self._seed[str(rid)] = copy.deepcopy(value)
        elif isinstance(seed, list):
            for value in seed:
                if isinstance(value, dict):
                    rid = value.get("reminder_id") or value.get("id")
                    if rid is not None:
                        self._seed[str(rid)] = copy.deepcopy(value)

        new = reminders.get("new")
        if isinstance(new, dict):
            for rid, value in new.items():
                if isinstance(value, dict):
                    row = copy.deepcopy(value)
                    row["reminder_id"] = str(rid)
                    self._new_rows.append(row)
                    self._new_ids.append(str(rid))
        elif isinstance(new, list):
            for value in new:
                if isinstance(value, dict):
                    rid = (
                        value.get("reminder_id")
                        or value.get("id")
                        or value.get("reminderId")
                    )
                    if rid is None:
                        continue
                    rid = str(rid)
                    row = copy.deepcopy(value)
                    row.pop("id", None)
                    row.pop("reminderId", None)
                    row["reminder_id"] = rid
                    self._new_rows.append(row)
                    self._new_ids.append(rid)
                elif isinstance(value, str):
                    self._new_ids.append(value)

        counts = {}
        for rid in self._seed:
            counts[rid] = counts.get(rid, 0) + 1
        for value in self._new_rows:
            rid = value.get("reminder_id")
            if rid is not None:
                counts[rid] = counts.get(rid, 0) + 1
        self._duplicate_ids = {
            rid for rid, count in counts.items() if count > 1
        }
        for rid in self._id_anomalies:
            if isinstance(rid, str):
                self._duplicate_ids.add(rid)

    def _require_reset(self):
        if self._state is None:
            raise RuntimeError("Env.reset(task_id) must be called first")

    # -- logical reminder table --------------------------------------------

    def _rows(self):
        rows = {}
        for rid, value in self._seed.items():
            rows[rid] = copy.deepcopy(value)
        for value in self._new_rows:
            rid = value.get("reminder_id")
            if rid is None:
                continue
            row = copy.deepcopy(value)
            row.pop("reminder_id", None)
            rows[rid] = row
        return rows

    def _find_storage(self, reminder_id):
        if reminder_id in self._seed:
            return ("seed", self._seed[reminder_id])
        for value in self._new_rows:
            if value.get("reminder_id") == reminder_id:
                return ("new", value)
        return (None, None)

    def _next_id(self):
        self._counter += 1
        seed = "edrift:%s:%d" % (self.task_id or "", self._counter)
        return str(uuid.uuid5(uuid.NAMESPACE_URL, seed))

    def state(self) -> dict:
        self._require_reset()
        reminder_table = {
            "columns": list(self._columns),
            "id_anomalies": copy.deepcopy(self._id_anomalies),
            "new": copy.deepcopy(self._new_rows),
            "seed": copy.deepcopy(self._seed),
        }
        result = {}
        for key, value in self._state.items():
            if key == "REMINDER":
                result[key] = reminder_table
            else:
                result[key] = copy.deepcopy(value)
        if "REMINDER" not in result:
            result["REMINDER"] = reminder_table
        return result

    # -- tool dispatcher ----------------------------------------------------

    def call(self, tool: str, args: dict) -> dict:
        try:
            raw_args = copy.deepcopy(args)
        except Exception:
            raw_args = args
        entry = {
            "tool": tool,
            "args": raw_args,
            "ok": False,
            "result": None,
            "error": None,
        }
        try:
            self._require_reset()
            if not isinstance(tool, str):
                entry["error"] = "Tool name must be a string"
                return entry
            if tool not in SCHEMAS:
                entry["error"] = (
                    "Unknown tool %r: not part of this unit's surface" % (tool,)
                )
                return entry
            normalised, error = _validate_args(tool, args)
            if error is not None:
                entry["error"] = error
                return entry
            handler = getattr(self, "_tool_" + tool)
            result = handler(normalised)
            entry["ok"] = True
            entry["result"] = result
            return entry
        except Exception as exc:  # never let a bad call crash the harness
            entry["ok"] = False
            entry["result"] = None
            entry["error"] = "%s: %s" % (type(exc).__name__, exc)
            return entry

    # -- reminder tools -----------------------------------------------------

    def _tool_add_reminder(self, args):
        reminder_id = self._next_id()
        row = {
            "content": args["content"],
            "creation_timestamp": float(self.now),
            "reminder_timestamp": float(args["reminder_timestamp"]),
            "latitude": args.get("latitude"),
            "longitude": args.get("longitude"),
        }
        self._new_rows.append({"reminder_id": reminder_id, **row})
        self._new_ids.append(reminder_id)
        return reminder_id

    def _tool_modify_reminder(self, args):
        reminder_id = args["reminder_id"]
        if reminder_id in self._duplicate_ids:
            raise DuplicateError(
                "multiple reminders with id %r were found" % (reminder_id,)
            )
        location, row = self._find_storage(reminder_id)
        if location is None:
            raise NoDataError(
                "reminder %r was not found" % (reminder_id,)
            )
        changes = {
            key: value
            for key, value in args.items()
            if key != "reminder_id"
        }
        if not changes:
            raise ValueError(
                "at least one field must be provided to modify a reminder"
            )
        for key, value in changes.items():
            if key in row:
                row[key] = value
        row["creation_timestamp"] = float(self.now)
        return reminder_id

    def _tool_search_reminder(self, args):
        if not args:
            raise ValueError(
                "at least one search criterion must be provided"
            )
        keep = []
        rows = self._rows()
        for reminder_id, row in rows.items():
            if "reminder_id" in args and reminder_id != args["reminder_id"]:
                continue
            if "content" in args:
                if _partial_ratio(args["content"], row.get("content") or "") < 0.8:
                    continue
            if "creation_timestamp_lowerbound" in args:
                value = row.get("creation_timestamp")
                if not _finite(value) or float(value) < args["creation_timestamp_lowerbound"]:
                    continue
            if "creation_timestamp_upperbound" in args:
                value = row.get("creation_timestamp")
                if not _finite(value) or float(value) > args["creation_timestamp_upperbound"]:
                    continue
            if "reminder_timestamp_lowerbound" in args:
                value = row.get("reminder_timestamp")
                if not _finite(value) or float(value) < args["reminder_timestamp_lowerbound"]:
                    continue
            if "reminder_timestamp_upperbound" in args:
                value = row.get("reminder_timestamp")
                if not _finite(value) or float(value) > args["reminder_timestamp_upperbound"]:
                    continue
            if "latitude" in args:
                value = row.get("latitude")
                if args["latitude"] is None:
                    if value is not None:
                        continue
                elif value is None or float(value) != float(args["latitude"]):
                    continue
            if "longitude" in args:
                value = row.get("longitude")
                if args["longitude"] is None:
                    if value is not None:
                        continue
                elif value is None or float(value) != float(args["longitude"]):
                    continue
            keep.append({"reminder_id": reminder_id, **copy.deepcopy(row)})
        return keep

    def _tool_remove_reminder(self, args):
        reminder_id = args["reminder_id"]
        location, _ = self._find_storage(reminder_id)
        if location is None:
            raise NoDataError(
                "reminder %r was not found" % (reminder_id,)
            )
        if location == "seed":
            del self._seed[reminder_id]
        else:
            self._new_rows = [
                value
                for value in self._new_rows
                if value.get("reminder_id") != reminder_id
            ]
        if reminder_id in self._new_ids:
            self._new_ids = [rid for rid in self._new_ids if rid != reminder_id]
        return reminder_id

    # -- date/time tools ----------------------------------------------------

    def _tool_get_current_timestamp(self, args):
        return float(self.now)

    def _tool_timestamp_to_datetime_info(self, args):
        timestamp = float(args["timestamp"])
        try:
            moment = _dt.datetime.fromtimestamp(timestamp, TZ)
        except (OverflowError, OSError, ValueError) as exc:
            raise ValueError("timestamp is out of range: %s" % (exc,))
        return {
            "year": moment.year,
            "month": moment.month,
            "day": moment.day,
            "hour": moment.hour,
            "minute": moment.minute,
            "second": moment.second,
            "isoweekday": moment.isoweekday(),
        }

    def _tool_datetime_info_to_timestamp(self, args):
        try:
            moment = _dt.datetime(
                args["year"],
                args["month"],
                args["day"],
                args["hour"],
                args["minute"],
                args["second"],
                tzinfo=TZ,
            )
        except (ValueError, OverflowError) as exc:
            raise ValueError("invalid date/time information: %s" % (exc,))
        return float(moment.timestamp())

    def _tool_shift_timestamp(self, args):
        delta = (
            int(args.get("weeks", 0)) * 7 * 24 * 3600
            + int(args.get("days", 0)) * 24 * 3600
            + int(args.get("hours", 0)) * 3600
            + int(args.get("minutes", 0)) * 60
            + int(args.get("seconds", 0))
        )
        result = float(args["timestamp"]) + float(delta)
        if not math.isfinite(result):
            raise ValueError("shifted timestamp is not finite")
        return result

    # -- location tool ------------------------------------------------------

    def _current_setting(self):
        setting = self._state.get("SETTING") if isinstance(self._state, dict) else None
        if isinstance(setting, list) and setting and isinstance(setting[0], dict):
            return setting[0]
        if isinstance(setting, dict):
            return setting
        return None

    def _tool_get_current_location(self, args):
        setting = self._current_setting()
        if setting is None:
            raise NoDataError("device settings are unavailable")
        if setting.get("location_service") is False:
            raise PermissionError("location_service is turned off")
        latitude = setting.get("latitude")
        longitude = setting.get("longitude")
        if not _finite(latitude) or not _finite(longitude):
            raise NoDataError("current location is unavailable")
        return {"latitude": float(latitude), "longitude": float(longitude)}
