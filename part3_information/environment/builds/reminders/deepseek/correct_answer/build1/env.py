"""Deterministic simulated reminder/date-time/location environment."""

from __future__ import annotations

import copy
import difflib
import json
import math
import os
import unicodedata
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

try:
    from zoneinfo import ZoneInfo
except Exception:  # pragma: no cover - zoneinfo is standard in Python 3.9+
    ZoneInfo = None


DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)
DEFAULT_NOW = 1778862600.0  # 2026-05-15 09:30:00 America/Los_Angeles
LOCAL_TZ_NAME = "America/Los_Angeles"

# Copied from pre_state_index.json so the environment still works if the
# index file is not present next to the selected pre-states directory.
DEFAULT_TASK_FILES = {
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


# Parameter name -> (kind, required).  Kinds: str, int, float, opt_float.
TOOL_PARAMS = {
    "add_reminder": {
        "content": ("str", True),
        "reminder_timestamp": ("float", True),
        "latitude": ("opt_float", False),
        "longitude": ("opt_float", False),
    },
    "modify_reminder": {
        "reminder_id": ("str", True),
        "content": ("str", False),
        "reminder_timestamp": ("float", False),
        "latitude": ("opt_float", False),
        "longitude": ("opt_float", False),
    },
    "search_reminder": {
        "reminder_id": ("str", False),
        "content": ("str", False),
        "creation_timestamp_lowerbound": ("float", False),
        "creation_timestamp_upperbound": ("float", False),
        "reminder_timestamp_lowerbound": ("float", False),
        "reminder_timestamp_upperbound": ("float", False),
        "latitude": ("float", False),
        "longitude": ("float", False),
    },
    "remove_reminder": {
        "reminder_id": ("str", True),
    },
    "get_current_timestamp": {},
    "timestamp_to_datetime_info": {
        "timestamp": ("float", True),
    },
    "datetime_info_to_timestamp": {
        "year": ("int", True),
        "month": ("int", True),
        "day": ("int", True),
        "hour": ("int", True),
        "minute": ("int", True),
        "second": ("int", True),
    },
    "shift_timestamp": {
        "timestamp": ("float", True),
        "weeks": ("int", False),
        "days": ("int", False),
        "hours": ("int", False),
        "minutes": ("int", False),
        "seconds": ("int", False),
    },
    "get_current_location": {},
}


_STOPWORDS = {
    "a", "an", "and", "are", "about", "at", "be", "by", "find", "for",
    "is", "it", "me", "my", "of", "on", "or", "please", "reminder",
    "reminders", "search", "show", "that", "the", "this", "to", "with",
    "your",
}


def _is_number(value):
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(float(value))
    )


def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def _ascii_lower(value):
    text = unicodedata.normalize("NFKD", str(value))
    text = text.encode("ascii", "ignore").decode("ascii")
    return text.lower()


def _normalize_text(value):
    text = _ascii_lower(value)
    return " ".join("".join(ch if ch.isalnum() else " " for ch in text).split())


def _token_match(query_token, content_token):
    if query_token == content_token:
        return True
    if query_token in content_token or content_token in query_token:
        return True
    if len(query_token) >= 4 and len(content_token) >= 4:
        return difflib.SequenceMatcher(
            None, query_token, content_token
        ).ratio() >= 0.8
    return False


def _fuzzy_content_match(query, content):
    q = _normalize_text(query)
    c = _normalize_text(content)
    if not q:
        return False
    if q in c:
        return True

    q_compact = q.replace(" ", "")
    c_compact = c.replace(" ", "")
    if len(q_compact) >= 3 and q_compact in c_compact:
        return True

    q_tokens = [t for t in q.split() if len(t) > 2 and t not in _STOPWORDS]
    c_tokens = [t for t in c.split() if len(t) > 2 and t not in _STOPWORDS]
    if q_tokens:
        if all(any(_token_match(qt, ct) for ct in c_tokens) for qt in q_tokens):
            return True

    if difflib.SequenceMatcher(None, q, c).ratio() >= 0.65:
        return True
    if len(q_compact) >= 4:
        if difflib.SequenceMatcher(None, q_compact, c_compact).ratio() >= 0.72:
            return True
    return False


def _json_safe(value):
    try:
        json.dumps(value)
        return copy.deepcopy(value)
    except Exception:
        try:
            return repr(value)
        except Exception:
            return None


class Env:
    """Tool simulator backed by one of the reminder-app pre-states."""

    def __init__(self):
        self._state = None
        self._now = DEFAULT_NOW
        self._id_counter = 0

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def reset(self, task_id: str) -> None:
        path = self._resolve_pre_state_path(task_id)
        with path.open("r", encoding="utf-8") as fh:
            loaded = json.load(fh)
        if not isinstance(loaded, dict):
            raise ValueError(f"Pre-state in {path} is not a JSON object")
        self._state = copy.deepcopy(loaded)
        self._now = self._detect_now(self._state)
        self._id_counter = 0

    def state(self) -> dict:
        if self._state is None:
            return {}
        return copy.deepcopy(self._state)

    def call(self, tool: str, args: dict) -> dict:
        try:
            safe_args = _json_safe(args)
        except Exception:
            safe_args = None
        try:
            tool_name = tool if isinstance(tool, str) else repr(tool)
        except Exception:
            tool_name = "<unprintable tool>"

        def response(ok, result=None, error=None):
            return {
                "tool": tool_name,
                "args": safe_args,
                "ok": bool(ok),
                "result": result,
                "error": None if ok else str(error),
            }

        try:
            if not isinstance(tool, str) or tool not in TOOL_PARAMS:
                return response(
                    False,
                    None,
                    f"Unknown tool {tool!r}: not part of this unit's surface",
                )
            if self._state is None:
                return response(False, None, "Environment has not been reset")

            coerced, err = self._validate_args(tool, args)
            if err is not None:
                return response(False, None, err)

            if tool == "add_reminder":
                result = self._add_reminder(coerced)
            elif tool == "modify_reminder":
                result = self._modify_reminder(coerced)
            elif tool == "search_reminder":
                result = self._search_reminder(coerced)
            elif tool == "remove_reminder":
                result = self._remove_reminder(coerced)
            elif tool == "get_current_timestamp":
                result = float(self._now)
            elif tool == "timestamp_to_datetime_info":
                result = self._timestamp_to_datetime_info(coerced["timestamp"])
            elif tool == "datetime_info_to_timestamp":
                result = self._datetime_info_to_timestamp(coerced)
            elif tool == "shift_timestamp":
                result = self._shift_timestamp(coerced)
            elif tool == "get_current_location":
                result = self._get_current_location()
            else:  # pragma: no cover - guarded above
                return response(False, None, f"Unknown tool {tool!r}")

            # Ensure whatever the handler produced is JSON-serialisable.
            json.dumps(result)
            return response(True, result, None)
        except Exception as exc:
            msg = str(exc) if str(exc) else exc.__class__.__name__
            return response(False, None, msg)

    # ------------------------------------------------------------------
    # Pre-state loading and clock
    # ------------------------------------------------------------------
    def _resolve_pre_state_path(self, task_id):
        pre_dir = Path(
            os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES
        ).expanduser()

        index = None
        for index_dir in (pre_dir.parent, pre_dir):
            candidate = index_dir / "pre_state_index.json"
            if candidate.is_file():
                try:
                    with candidate.open("r", encoding="utf-8") as fh:
                        loaded = json.load(fh)
                    if isinstance(loaded, dict):
                        index = loaded
                        break
                except Exception:
                    pass

        relative = None
        if isinstance(index, dict) and task_id in index:
            relative = index[task_id]
        elif isinstance(task_id, str) and task_id in DEFAULT_TASK_FILES:
            relative = DEFAULT_TASK_FILES[task_id]

        candidates = []
        if relative is not None:
            rel_path = Path(str(relative))
            if rel_path.is_absolute():
                candidates.append(rel_path)
            candidates.extend(
                [
                    pre_dir.parent / rel_path,
                    pre_dir / rel_path,
                    pre_dir / rel_path.name,
                ]
            )
        if isinstance(task_id, str):
            candidates.append(pre_dir / f"{task_id}.json")
        candidates.extend([pre_dir / "state_000.json", pre_dir / "state.json"])

        seen = set()
        for candidate in candidates:
            key = str(candidate)
            if key in seen:
                continue
            seen.add(key)
            if candidate.is_file():
                return candidate
        raise FileNotFoundError(
            f"Could not locate pre-state for task {task_id!r} in {pre_dir}"
        )

    @staticmethod
    def _detect_now(state):
        if not isinstance(state, dict):
            return DEFAULT_NOW
        for key in (
            "now",
            "NOW",
            "current_timestamp",
            "current_time",
            "clock",
            "timestamp",
        ):
            value = state.get(key)
            if _is_number(value):
                return float(value)
        settings = state.get("SETTING")
        if isinstance(settings, list):
            for setting in settings:
                if not isinstance(setting, dict):
                    continue
                for key in (
                    "now",
                    "NOW",
                    "current_timestamp",
                    "current_time",
                    "clock",
                ):
                    value = setting.get(key)
                    if _is_number(value):
                        return float(value)
        return DEFAULT_NOW

    # ------------------------------------------------------------------
    # Validation
    # ------------------------------------------------------------------
    def _validate_args(self, tool, args):
        if not isinstance(args, dict):
            return None, "Invalid arguments: args must be an object"
        params = TOOL_PARAMS[tool]
        unknown = sorted(set(args.keys()) - set(params.keys()), key=str)
        if unknown:
            joined = ", ".join(repr(name) for name in unknown)
            return None, f"Invalid arguments for '{tool}': unexpected {joined}"

        coerced = {}
        for name, (kind, required) in params.items():
            if name not in args:
                if required:
                    return (
                        None,
                        f"Invalid arguments for '{tool}': missing required "
                        f"argument '{name}'",
                    )
                continue
            value = args[name]
            if kind == "str":
                if not isinstance(value, str):
                    return (
                        None,
                        f"Invalid arguments for '{tool}': '{name}' must be a "
                        "string",
                    )
                coerced[name] = value
            elif kind == "int":
                if not _is_int(value):
                    return (
                        None,
                        f"Invalid arguments for '{tool}': '{name}' must be an "
                        "integer",
                    )
                coerced[name] = int(value)
            elif kind == "float":
                if not _is_number(value):
                    return (
                        None,
                        f"Invalid arguments for '{tool}': '{name}' must be a "
                        "finite number",
                    )
                coerced[name] = float(value)
            elif kind == "opt_float":
                if value is None:
                    coerced[name] = None
                elif not _is_number(value):
                    return (
                        None,
                        f"Invalid arguments for '{tool}': '{name}' must be a "
                        "finite number or null",
                    )
                else:
                    coerced[name] = float(value)
            else:  # pragma: no cover
                return None, f"Unknown parameter type {kind!r}"
        return coerced, None

    # ------------------------------------------------------------------
    # Reminder storage helpers
    # ------------------------------------------------------------------
    def _entries(self):
        rem = self._state.get("REMINDER")
        if not isinstance(rem, dict):
            return []
        entries = []
        seed = rem.get("seed")
        if isinstance(seed, dict):
            for rid, row in seed.items():
                if isinstance(row, dict):
                    entries.append(
                        {"id": str(rid), "row": row, "source": "seed"}
                    )
        elif isinstance(seed, list):
            for row in seed:
                if isinstance(row, dict):
                    rid = row.get("reminder_id", row.get("id"))
                    entries.append(
                        {
                            "id": str(rid) if rid is not None else None,
                            "row": row,
                            "source": "seed",
                        }
                    )
        new = rem.get("new")
        if isinstance(new, list):
            for row in new:
                if isinstance(row, dict):
                    rid = row.get("reminder_id", row.get("id"))
                    entries.append(
                        {
                            "id": str(rid) if rid is not None else None,
                            "row": row,
                            "source": "new",
                        }
                    )
        elif isinstance(new, dict):
            for rid, row in new.items():
                if isinstance(row, dict):
                    entries.append(
                        {"id": str(rid), "row": row, "source": "new"}
                    )
        return entries

    @staticmethod
    def _row_dict(rid, row):
        def number_or_none(value):
            if _is_number(value):
                return float(value)
            return None

        return {
            "reminder_id": rid,
            "content": row.get("content"),
            "creation_timestamp": number_or_none(
                row.get("creation_timestamp")
            ),
            "reminder_timestamp": number_or_none(
                row.get("reminder_timestamp")
            ),
            "latitude": number_or_none(row.get("latitude")),
            "longitude": number_or_none(row.get("longitude")),
        }

    def _all_reminders(self):
        return [self._row_dict(entry["id"], entry["row"]) for entry in self._entries()]

    def _new_reminder_id(self, content, reminder_timestamp):
        existing = {entry["id"] for entry in self._entries() if entry["id"]}
        while True:
            seed = (
                f"edrift-reminder:{self._now!r}:{self._id_counter}:"
                f"{content}:{reminder_timestamp!r}"
            )
            rid = str(uuid.uuid5(uuid.NAMESPACE_URL, seed))
            self._id_counter += 1
            if rid not in existing:
                return rid

    # ------------------------------------------------------------------
    # Reminder tools
    # ------------------------------------------------------------------
    def _add_reminder(self, args):
        rem = self._state.get("REMINDER")
        if not isinstance(rem, dict):
            raise ValueError("REMINDER table is missing from state")
        content = args["content"]
        reminder_timestamp = float(args["reminder_timestamp"])
        latitude = args.get("latitude")
        longitude = args.get("longitude")
        rid = self._new_reminder_id(content, reminder_timestamp)
        row = {
            "reminder_id": rid,
            "content": content,
            "creation_timestamp": float(self._now),
            "reminder_timestamp": reminder_timestamp,
            "latitude": non_null_float(latitude),
            "longitude": non_null_float(longitude),
        }
        new = rem.get("new")
        if isinstance(new, dict):
            new[rid] = {k: v for k, v in row.items() if k != "reminder_id"}
        else:
            if not isinstance(new, list):
                new = []
                rem["new"] = new
            new.append(row)
        return rid

    def _modify_reminder(self, args):
        rid = args["reminder_id"]
        update_keys = (
            "content",
            "reminder_timestamp",
            "latitude",
            "longitude",
        )
        if not any(key in args for key in update_keys):
            raise ValueError(
                "ValueError: at least one of content, reminder_timestamp, "
                "latitude, or longitude must be provided"
            )
        matches = [e for e in self._entries() if e["id"] == rid]
        if not matches:
            raise LookupError(f"NoDataError: reminder_id {rid!r} not found")
        if len(matches) > 1:
            raise RuntimeError(
                f"DuplicateError: multiple reminders found with id {rid!r}"
            )
        entry = matches[0]
        row = entry["row"]
        if "content" in args:
            row["content"] = args["content"]
        if "reminder_timestamp" in args:
            row["reminder_timestamp"] = float(args["reminder_timestamp"])
        if "latitude" in args:
            row["latitude"] = non_null_float(args["latitude"])
        if "longitude" in args:
            row["longitude"] = non_null_float(args["longitude"])
        row["creation_timestamp"] = float(self._now)
        row.setdefault("latitude", None)
        row.setdefault("longitude", None)
        if entry["source"] == "new" and "reminder_id" not in row:
            row["reminder_id"] = rid
        return self._row_dict(rid, row)

    def _search_reminder(self, args):
        if not args:
            raise ValueError(
                "ValueError: at least one search criterion must be provided"
            )
        timestamp_bounds = (
            ("creation_timestamp_lowerbound", "creation_timestamp", "lower"),
            ("creation_timestamp_upperbound", "creation_timestamp", "upper"),
            ("reminder_timestamp_lowerbound", "reminder_timestamp", "lower"),
            ("reminder_timestamp_upperbound", "reminder_timestamp", "upper"),
        )
        matches = []
        for reminder in self._all_reminders():
            if "reminder_id" in args:
                if reminder["reminder_id"] != args["reminder_id"]:
                    continue
            if "content" in args:
                if not _fuzzy_content_match(args["content"], reminder["content"]):
                    continue
            ok = True
            for arg_name, field, bound in timestamp_bounds:
                if arg_name not in args:
                    continue
                value = reminder.get(field)
                if value is None:
                    ok = False
                    break
                if bound == "lower" and value < args[arg_name]:
                    ok = False
                    break
                if bound == "upper" and value > args[arg_name]:
                    ok = False
                    break
            if not ok:
                continue
            if "latitude" in args:
                value = reminder.get("latitude")
                if value is None or float(value) != float(args["latitude"]):
                    continue
            if "longitude" in args:
                value = reminder.get("longitude")
                if value is None or float(value) != float(args["longitude"]):
                    continue
            matches.append(reminder)

        matches.sort(
            key=lambda r: (
                r["reminder_timestamp"]
                if r["reminder_timestamp"] is not None
                else float("inf"),
                r["creation_timestamp"]
                if r["creation_timestamp"] is not None
                else float("inf"),
                r["reminder_id"] or "",
            )
        )
        return matches

    def _remove_reminder(self, args):
        rid = args["reminder_id"]
        matches = [e for e in self._entries() if e["id"] == rid]
        if not matches:
            raise LookupError(f"NoDataError: reminder_id {rid!r} not found")
        rem = self._state.get("REMINDER")
        if isinstance(rem, dict):
            seed = rem.get("seed")
            if isinstance(seed, dict):
                for key in list(seed.keys()):
                    if str(key) == rid:
                        del seed[key]
            new = rem.get("new")
            if isinstance(new, list):
                kept = []
                for row in new:
                    if isinstance(row, dict):
                        row_id = row.get("reminder_id", row.get("id"))
                        if row_id is not None and str(row_id) == rid:
                            continue
                    kept.append(row)
                new[:] = kept
            elif isinstance(new, dict):
                for key in list(new.keys()):
                    if str(key) == rid:
                        del new[key]
        return rid

    # ------------------------------------------------------------------
    # Utility tools
    # ------------------------------------------------------------------
    def _tzinfo(self):
        if ZoneInfo is not None:
            try:
                return ZoneInfo(LOCAL_TZ_NAME)
            except Exception:
                pass
        # All scenario dates are in May (PDT), so a fixed -07:00 fallback is
        # preferable to crashing on systems without tzdata.
        return timezone(timedelta(hours=-7))

    def _timestamp_to_datetime_info(self, timestamp):
        dt = datetime.fromtimestamp(float(timestamp), tz=self._tzinfo())
        return {
            "year": int(dt.year),
            "month": int(dt.month),
            "day": int(dt.day),
            "hour": int(dt.hour),
            "minute": int(dt.minute),
            "second": int(dt.second),
            "isoweekday": int(dt.isoweekday()),
        }

    def _datetime_info_to_timestamp(self, args):
        dt = datetime(
            year=args["year"],
            month=args["month"],
            day=args["day"],
            hour=args["hour"],
            minute=args["minute"],
            second=args["second"],
            tzinfo=self._tzinfo(),
        )
        return float(dt.timestamp())

    def _shift_timestamp(self, args):
        timestamp = float(args["timestamp"])
        weeks = args.get("weeks", 0)
        days = args.get("days", 0)
        hours = args.get("hours", 0)
        minutes = args.get("minutes", 0)
        seconds = args.get("seconds", 0)
        delta = (
            weeks * 604800
            + days * 86400
            + hours * 3600
            + minutes * 60
            + seconds
        )
        result = timestamp + delta
        if not math.isfinite(result):
            raise ValueError("Shifted timestamp is not finite")
        return float(result)

    def _get_current_location(self):
        settings = self._state.get("SETTING")
        if not isinstance(settings, list) or not settings:
            raise ValueError("SETTING is missing from state")
        setting = settings[0]
        if not isinstance(setting, dict):
            raise ValueError("SETTING entry is invalid")
        if not setting.get("location_service"):
            raise PermissionError("location_service is not turned on")
        latitude = setting.get("latitude")
        longitude = setting.get("longitude")
        if not _is_number(latitude) or not _is_number(longitude):
            raise ValueError("Current location is unavailable")
        return {"latitude": float(latitude), "longitude": float(longitude)}


def non_null_float(value):
    if value is None:
        return None
    return float(value)
