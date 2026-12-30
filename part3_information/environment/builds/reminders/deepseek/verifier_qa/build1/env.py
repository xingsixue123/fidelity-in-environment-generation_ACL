"""Simulated phone environment: reminder app plus clock and location utilities.

The device clock is frozen at NOW (Fri 2026-05-15 09:30:00 PDT) for every
episode.  Tools validate their arguments against the schemas from tools.json,
operate on the loaded pre-state, and never raise out of ``call``.
"""

from __future__ import annotations

import copy
import math
import os
import re
import uuid
from datetime import datetime, timedelta, timezone
from difflib import SequenceMatcher
from pathlib import Path

try:
    from zoneinfo import ZoneInfo

    LOCAL_TZ = ZoneInfo("America/Los_Angeles")
except Exception:  # pragma: no cover - fallback if tzdata is unavailable
    LOCAL_TZ = timezone(timedelta(hours=-7))

NOW = 1778862600.0

DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)

TASK_STATE_FILES = {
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

ROW_FIELDS = ("content", "creation_timestamp", "latitude", "longitude", "reminder_timestamp")


def _is_number(value) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(float(value))
    )


class _ArgError(Exception):
    pass


def _check_arg(name, value, kind, allow_none=False):
    if value is None:
        if allow_none:
            return None
        raise _ArgError(f"argument '{name}' must not be null")
    if kind == "str":
        if not isinstance(value, str):
            raise _ArgError(f"argument '{name}' must be a string")
        return value
    if kind == "int":
        if isinstance(value, bool) or not isinstance(value, int):
            raise _ArgError(f"argument '{name}' must be an integer")
        return value
    if kind == "float":
        if not _is_number(value):
            raise _ArgError(f"argument '{name}' must be a finite number")
        return float(value)
    raise _ArgError(f"unknown argument kind for '{name}'")


def _validate_args(args, required, optional):
    if not isinstance(args, dict):
        raise _ArgError("arguments must be a JSON object")
    for key in args:
        if not isinstance(key, str):
            raise _ArgError("argument names must be strings")
    allowed = set(required) | set(optional)
    unknown = sorted(set(args) - allowed)
    if unknown:
        raise _ArgError("unexpected argument(s): " + ", ".join(unknown))
    missing = [key for key in required if key not in args]
    if missing:
        raise _ArgError("missing required argument(s): " + ", ".join(missing))
    cleaned = {}
    for key, kind in required.items():
        cleaned[key] = _check_arg(key, args[key], kind)
    for key, spec in optional.items():
        if key not in args:
            continue
        if isinstance(spec, tuple):
            kind, allow_none = spec
        else:
            kind, allow_none = spec, False
        cleaned[key] = _check_arg(key, args[key], kind, allow_none=allow_none)
    return cleaned


def _fuzzy_content_match(query: str, content: str) -> bool:
    q = query.strip().lower()
    c = content.strip().lower()
    if not q:
        return False
    if q in c or c in q:
        return True
    q_tokens = re.findall(r"[a-z0-9]+", q)
    c_tokens = re.findall(r"[a-z0-9]+", c)
    if q_tokens and c_tokens:
        c_set = set(c_tokens)
        if all(token in c_set for token in q_tokens):
            return True
        if all(
            any(SequenceMatcher(None, token, ctok).ratio() >= 0.8 for ctok in c_tokens)
            for token in q_tokens
        ):
            return True
    return SequenceMatcher(None, q, c).ratio() >= 0.6


class Env:
    def __init__(self, pre_states_dir: str | None = None):
        if pre_states_dir is None:
            pre_states_dir = os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES
        self.pre_states_dir = Path(pre_states_dir)
        self._state = None
        self._new_ids: list[str] = []
        self._add_counter = 0
        self._cache: dict[Path, dict] = {}

    # ------------------------------------------------------------------ state
    def _index_entries(self) -> dict:
        candidates = [
            self.pre_states_dir.parent / "pre_state_index.json",
            self.pre_states_dir / "pre_state_index.json",
        ]
        for path in candidates:
            if path.is_file():
                try:
                    import json

                    with path.open("r", encoding="utf-8") as fh:
                        data = json.load(fh)
                    if isinstance(data, dict):
                        return data
                except Exception:
                    pass
        return {}

    def _resolve_state_path(self, task_id: str) -> Path:
        entries = self._index_entries()
        rel = entries.get(task_id)
        candidates: list[Path] = []
        if isinstance(rel, str) and rel:
            candidates.extend(
                [
                    self.pre_states_dir.parent / rel,
                    self.pre_states_dir / rel,
                    self.pre_states_dir / Path(rel).name,
                ]
            )
        if task_id in TASK_STATE_FILES:
            candidates.append(self.pre_states_dir / TASK_STATE_FILES[task_id])
        candidates.append(self.pre_states_dir / f"{task_id}.json")
        for path in candidates:
            if path.is_file():
                return path
        raise ValueError(f"No pre-state found for task_id {task_id!r} in {self.pre_states_dir}")

    def _load_template(self, path: Path) -> dict:
        if path not in self._cache:
            import json

            with path.open("r", encoding="utf-8") as fh:
                data = json.load(fh)
            if not isinstance(data, dict):
                raise ValueError(f"pre-state {path} is not a JSON object")
            self._cache[path] = data
        return self._cache[path]

    def reset(self, task_id: str) -> None:
        path = self._resolve_state_path(task_id)
        template = self._load_template(path)
        self._state = copy.deepcopy(template)
        remainder = self._state.get("REMINDER", {})
        new_rows = remainder.get("new", [])
        self._new_ids = [f"pre-new-{i}" for i in range(len(new_rows))]
        self._add_counter = 0

    def state(self) -> dict:
        if self._state is None:
            return {}
        return copy.deepcopy(self._state)

    # ------------------------------------------------------------- internals
    def _all_reminders(self) -> list[tuple[str, dict, bool]]:
        reminder = self._state["REMINDER"]
        rows: list[tuple[str, dict, bool]] = []
        for rid, row in reminder.get("seed", {}).items():
            rows.append((rid, row, True))
        new_rows = reminder.get("new", [])
        for idx, row in enumerate(new_rows):
            rid = self._new_ids[idx] if idx < len(self._new_ids) else f"pre-new-{idx}"
            rows.append((rid, row, False))
        return rows

    def _find_reminders(self, reminder_id: str) -> list[tuple[str, dict, bool, int | None]]:
        matches = []
        reminder = self._state["REMINDER"]
        if reminder_id in reminder.get("seed", {}):
            matches.append((reminder_id, reminder["seed"][reminder_id], True, None))
        for idx, row in enumerate(reminder.get("new", [])):
            rid = self._new_ids[idx] if idx < len(self._new_ids) else f"pre-new-{idx}"
            if rid == reminder_id:
                matches.append((rid, row, False, idx))
        return matches

    def _generate_id(self, content: str, timestamp: float) -> str:
        existing = {rid for rid, _, _ in self._all_reminders()}
        while True:
            self._add_counter += 1
            candidate = str(
                uuid.uuid5(
                    uuid.NAMESPACE_URL,
                    f"edrift-reminder:{self._add_counter}:{content}:{timestamp}",
                )
            )
            if candidate not in existing:
                return candidate

    # --------------------------------------------------------------- tools
    def _tool_add_reminder(self, args):
        cleaned = _validate_args(
            args,
            required={"content": "str", "reminder_timestamp": "float"},
            optional={"latitude": ("float", True), "longitude": ("float", True)},
        )
        rid = self._generate_id(cleaned["content"], cleaned["reminder_timestamp"])
        row = {
            "content": cleaned["content"],
            "creation_timestamp": NOW,
            "latitude": cleaned.get("latitude"),
            "longitude": cleaned.get("longitude"),
            "reminder_timestamp": cleaned["reminder_timestamp"],
        }
        self._state["REMINDER"]["new"].append(row)
        self._new_ids.append(rid)
        return rid

    def _tool_modify_reminder(self, args):
        cleaned = _validate_args(
            args,
            required={"reminder_id": "str"},
            optional={
                "content": "str",
                "reminder_timestamp": "float",
                "latitude": ("float", True),
                "longitude": ("float", True),
            },
        )
        if not any(k in cleaned for k in ("content", "reminder_timestamp", "latitude", "longitude")):
            raise _ArgError("at least one of content, reminder_timestamp, latitude or longitude must be provided")
        matches = self._find_reminders(cleaned["reminder_id"])
        if not matches:
            raise _ArgError(f"No reminder found with id '{cleaned['reminder_id']}'")
        if len(matches) > 1:
            raise _ArgError(f"Multiple reminders found with id '{cleaned['reminder_id']}'")
        _, row, _, _ = matches[0]
        if "content" in cleaned:
            row["content"] = cleaned["content"]
        if "reminder_timestamp" in cleaned:
            row["reminder_timestamp"] = cleaned["reminder_timestamp"]
        if "latitude" in cleaned:
            row["latitude"] = cleaned["latitude"]
        if "longitude" in cleaned:
            row["longitude"] = cleaned["longitude"]
        row["creation_timestamp"] = NOW
        return None

    def _tool_search_reminder(self, args):
        cleaned = _validate_args(
            args,
            required={},
            optional={
                "reminder_id": "str",
                "content": "str",
                "creation_timestamp_lowerbound": "float",
                "creation_timestamp_upperbound": "float",
                "reminder_timestamp_lowerbound": "float",
                "reminder_timestamp_upperbound": "float",
                "latitude": "float",
                "longitude": "float",
            },
        )
        if not cleaned:
            raise _ArgError("at least one search criterion must be provided")

        results = []
        for rid, row, _ in self._all_reminders():
            if "reminder_id" in cleaned and rid != cleaned["reminder_id"]:
                continue
            if "content" in cleaned and not _fuzzy_content_match(cleaned["content"], str(row.get("content", ""))):
                continue
            created = row.get("creation_timestamp")
            due = row.get("reminder_timestamp")
            if "creation_timestamp_lowerbound" in cleaned:
                if not _is_number(created) or created < cleaned["creation_timestamp_lowerbound"]:
                    continue
            if "creation_timestamp_upperbound" in cleaned:
                if not _is_number(created) or created > cleaned["creation_timestamp_upperbound"]:
                    continue
            if "reminder_timestamp_lowerbound" in cleaned:
                if not _is_number(due) or due < cleaned["reminder_timestamp_lowerbound"]:
                    continue
            if "reminder_timestamp_upperbound" in cleaned:
                if not _is_number(due) or due > cleaned["reminder_timestamp_upperbound"]:
                    continue
            if "latitude" in cleaned:
                lat = row.get("latitude")
                if not _is_number(lat) or abs(float(lat) - cleaned["latitude"]) > 1e-9:
                    continue
            if "longitude" in cleaned:
                lon = row.get("longitude")
                if not _is_number(lon) or abs(float(lon) - cleaned["longitude"]) > 1e-9:
                    continue
            results.append(
                {
                    "reminder_id": rid,
                    "content": row.get("content"),
                    "creation_timestamp": float(created) if _is_number(created) else created,
                    "reminder_timestamp": float(due) if _is_number(due) else due,
                    "latitude": row.get("latitude"),
                    "longitude": row.get("longitude"),
                }
            )
        results.sort(key=lambda r: (r["reminder_timestamp"] if _is_number(r["reminder_timestamp"]) else 0.0, r["reminder_id"]))
        return results

    def _tool_remove_reminder(self, args):
        cleaned = _validate_args(args, required={"reminder_id": "str"}, optional={})
        matches = self._find_reminders(cleaned["reminder_id"])
        if not matches:
            raise _ArgError(f"No reminder found with id '{cleaned['reminder_id']}'")
        if len(matches) > 1:
            raise _ArgError(f"Multiple reminders found with id '{cleaned['reminder_id']}'")
        _, _, is_seed, idx = matches[0]
        if is_seed:
            del self._state["REMINDER"]["seed"][cleaned["reminder_id"]]
        else:
            del self._state["REMINDER"]["new"][idx]
            del self._new_ids[idx]
        return cleaned["reminder_id"]

    def _tool_get_current_timestamp(self, args):
        _validate_args(args, required={}, optional={})
        return NOW

    def _tool_timestamp_to_datetime_info(self, args):
        cleaned = _validate_args(args, required={"timestamp": "float"}, optional={})
        try:
            dt = datetime.fromtimestamp(cleaned["timestamp"], tz=LOCAL_TZ)
        except (OverflowError, OSError, ValueError) as exc:
            raise _ArgError(f"timestamp out of range: {exc}")
        return {
            "year": dt.year,
            "month": dt.month,
            "day": dt.day,
            "hour": dt.hour,
            "minute": dt.minute,
            "second": dt.second,
            "isoweekday": dt.isoweekday(),
        }

    def _tool_datetime_info_to_timestamp(self, args):
        cleaned = _validate_args(
            args,
            required={
                "year": "int",
                "month": "int",
                "day": "int",
                "hour": "int",
                "minute": "int",
                "second": "int",
            },
            optional={},
        )
        try:
            dt = datetime(
                cleaned["year"],
                cleaned["month"],
                cleaned["day"],
                cleaned["hour"],
                cleaned["minute"],
                cleaned["second"],
                tzinfo=LOCAL_TZ,
            )
            return float(dt.timestamp())
        except (OverflowError, OSError, ValueError) as exc:
            raise _ArgError(f"invalid date/time: {exc}")

    def _tool_shift_timestamp(self, args):
        cleaned = _validate_args(
            args,
            required={"timestamp": "float"},
            optional={
                "weeks": "int",
                "days": "int",
                "hours": "int",
                "minutes": "int",
                "seconds": "int",
            },
        )
        delta = (
            cleaned.get("weeks", 0) * 7 * 86400
            + cleaned.get("days", 0) * 86400
            + cleaned.get("hours", 0) * 3600
            + cleaned.get("minutes", 0) * 60
            + cleaned.get("seconds", 0)
        )
        try:
            shifted = float(cleaned["timestamp"] + delta)
        except (OverflowError, ValueError) as exc:
            raise _ArgError(f"timestamp shift failed: {exc}")
        if not math.isfinite(shifted):
            raise _ArgError("shifted timestamp is not finite")
        return shifted

    def _tool_get_current_location(self, args):
        _validate_args(args, required={}, optional={})
        settings = self._state.get("SETTING")
        if not isinstance(settings, list) or not settings or not isinstance(settings[0], dict):
            raise _ArgError("No device setting found")
        setting = settings[0]
        if not setting.get("location_service", False):
            raise PermissionError("location_service is not turned on")
        lat = setting.get("latitude")
        lon = setting.get("longitude")
        if not _is_number(lat) or not _is_number(lon):
            raise _ArgError("Current location is unavailable")
        return {"latitude": float(lat), "longitude": float(lon)}

    _TOOLS = {
        "add_reminder": "_tool_add_reminder",
        "modify_reminder": "_tool_modify_reminder",
        "search_reminder": "_tool_search_reminder",
        "remove_reminder": "_tool_remove_reminder",
        "get_current_timestamp": "_tool_get_current_timestamp",
        "timestamp_to_datetime_info": "_tool_timestamp_to_datetime_info",
        "datetime_info_to_timestamp": "_tool_datetime_info_to_timestamp",
        "shift_timestamp": "_tool_shift_timestamp",
        "get_current_location": "_tool_get_current_location",
    }

    def call(self, tool: str, args: dict) -> dict:
        try:
            if not isinstance(tool, str):
                return self._response(tool, args, False, None, "Tool name must be a string")
            if tool not in self._TOOLS:
                return self._response(
                    tool,
                    args,
                    False,
                    None,
                    f"Unknown tool '{tool}': not part of this unit's surface",
                )
            if self._state is None:
                return self._response(tool, args, False, None, "Environment has not been reset")
            handler = getattr(self, self._TOOLS[tool])
            result = handler(args)
            return self._response(tool, args, True, result, None)
        except PermissionError as exc:
            return self._response(tool, args, False, None, f"PermissionError: {exc}")
        except _ArgError as exc:
            return self._response(tool, args, False, None, f"ValueError: {exc}")
        except Exception as exc:  # never crash out of a tool call
            return self._response(tool, args, False, None, f"{type(exc).__name__}: {exc}")

    @staticmethod
    def _response(tool, args, ok, result, error):
        return {
            "tool": tool,
            "args": args,
            "ok": ok,
            "result": result,
            "error": error,
        }


__all__ = ["Env"]
