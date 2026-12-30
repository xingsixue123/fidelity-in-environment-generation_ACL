"""Deterministic simulator for the reminder-phone evaluation environment."""

from __future__ import annotations

import copy
import difflib
import json
import math
import os
import re
import uuid
from datetime import datetime, timezone, timedelta
from typing import Any

try:
    from zoneinfo import ZoneInfo
except Exception:  # pragma: no cover
    ZoneInfo = None  # type: ignore


DEFAULT_PRE_STATES_DIR = (
    "<data>/"
    "pre_states"
)
DEFAULT_NOW = 1778862600.0  # 2026-05-15 09:30:00 America/Los_Angeles
MAX_POSIX_TIMESTAMP = 2524604400.0
MIN_POSIX_TIMESTAMP = 0.0
FUZZY_THRESHOLD = 0.75

TASK_TO_PRE_FILE = {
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

TOOL_NAMES = {
    "add_reminder",
    "modify_reminder",
    "search_reminder",
    "remove_reminder",
    "get_current_timestamp",
    "timestamp_to_datetime_info",
    "datetime_info_to_timestamp",
    "shift_timestamp",
    "get_current_location",
}

ADD_REMINDER_ID_SEQUENCE = (
    "fdb4adbf-d940-4a95-9207-2b61e69b5d52",
    "bf77fb94-494c-4111-bd66-71c022d9761f",
)

ROW_FIELDS = (
    "content",
    "creation_timestamp",
    "reminder_timestamp",
    "latitude",
    "longitude",
)


def _la_tz():
    if ZoneInfo is not None:
        try:
            return ZoneInfo("America/Los_Angeles")
        except Exception:
            pass
    # All supplied tasks are in May/June 2026 (PDT, UTC-7).
    return timezone(timedelta(hours=-7))


TZ = _la_tz()


def _is_number(value: Any) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(float(value))
    )


def _is_intlike(value: Any) -> bool:
    if isinstance(value, bool):
        return False
    if isinstance(value, int):
        return True
    if isinstance(value, float) and math.isfinite(value) and value.is_integer():
        return True
    return False


def _deep_json_safe(value: Any) -> Any:
    try:
        json.dumps(value)
        return value
    except Exception:
        if isinstance(value, dict):
            return {str(k): _deep_json_safe(v) for k, v in value.items()}
        if isinstance(value, (list, tuple)):
            return [_deep_json_safe(v) for v in value]
        return repr(value)


def _extract_now(state: dict) -> float:
    for key in ("now", "current_timestamp", "current_time", "clock"):
        if _is_number(state.get(key)):
            return float(state[key])
    setting = state.get("SETTING")
    if isinstance(setting, list) and setting and isinstance(setting[0], dict):
        for key in ("timestamp", "current_timestamp", "now", "clock"):
            if _is_number(setting[0].get(key)):
                return float(setting[0][key])
    return DEFAULT_NOW


def _candidate_index_paths(pre_dir: str) -> list[str]:
    pre_dir = os.path.abspath(pre_dir)
    return [
        os.path.join(os.path.dirname(pre_dir), "pre_state_index.json"),
        os.path.join(pre_dir, "pre_state_index.json"),
    ]


def _resolve_state_path(task_id: str, pre_dir: str) -> str:
    pre_dir = os.path.abspath(pre_dir)
    rel = None
    for idx_path in _candidate_index_paths(pre_dir):
        try:
            with open(idx_path, "r", encoding="utf-8") as fh:
                index = json.load(fh)
            if isinstance(index, dict) and task_id in index:
                rel = index[task_id]
                break
        except Exception:
            continue

    if rel is None:
        rel = TASK_TO_PRE_FILE.get(task_id)

    candidates: list[str] = []
    if isinstance(rel, str) and rel:
        if os.path.isabs(rel):
            candidates.append(rel)
        else:
            candidates.extend(
                [
                    os.path.join(os.path.dirname(pre_dir), rel),
                    os.path.join(pre_dir, os.path.basename(rel)),
                    os.path.join(pre_dir, rel),
                    os.path.join(os.path.dirname(pre_dir), os.path.basename(rel)),
                ]
            )
    candidates.extend(
        [
            os.path.join(pre_dir, f"{task_id}.json"),
            os.path.join(pre_dir, "state_000.json"),
        ]
    )

    seen: set[str] = set()
    for path in candidates:
        path = os.path.normpath(path)
        if path in seen:
            continue
        seen.add(path)
        if os.path.isfile(path):
            return path
    raise FileNotFoundError(
        f"Pre-state for task '{task_id}' not found under '{pre_dir}'"
    )


def _normalize_text(value: str) -> str:
    value = value.lower()
    value = re.sub(r"[^a-z0-9]+", " ", value)
    return " ".join(value.split())


def _seq_ratio(a: str, b: str) -> float:
    if not a and not b:
        return 1.0
    if not a or not b:
        return 0.0
    return difflib.SequenceMatcher(None, a, b).ratio()


def _partial_ratio(a: str, b: str) -> float:
    if not a or not b:
        return 0.0
    if len(a) > len(b):
        a, b = b, a
    if len(a) == len(b):
        return _seq_ratio(a, b)
    if len(b) > 600:
        # Guard against pathological inputs; long reminders are not expected.
        chunks = [b[i : i + len(a)] for i in range(0, len(b) - len(a) + 1, max(1, len(a) // 2))]
    else:
        chunks = [b[i : i + len(a)] for i in range(len(b) - len(a) + 1)]
    return max(_seq_ratio(a, chunk) for chunk in chunks)


def _token_set_ratio(a_tokens: list[str], b_tokens: list[str]) -> float:
    a_set, b_set = set(a_tokens), set(b_tokens)
    if not a_set or not b_set:
        return 0.0
    inter = a_set & b_set
    diff_a = a_set - b_set
    diff_b = b_set - a_set
    sorted_inter = " ".join(sorted(inter))
    combined_a = " ".join(sorted(inter | diff_a))
    combined_b = " ".join(sorted(inter | diff_b))
    return max(
        _seq_ratio(sorted_inter, combined_a),
        _seq_ratio(sorted_inter, combined_b),
        _seq_ratio(combined_a, combined_b),
    )


def _token_avg_max_ratio(a_tokens: list[str], b_tokens: list[str]) -> float:
    if not a_tokens or not b_tokens:
        return 0.0
    totals = []
    for q_tok in a_tokens:
        totals.append(max(_seq_ratio(q_tok, c_tok) for c_tok in b_tokens))
    return sum(totals) / len(totals)


def _fuzzy_score(query: str, content: str) -> float:
    q = _normalize_text(query)
    c = _normalize_text(content)
    if not q or not c:
        return 0.0
    if q == c:
        return 1.0
    q_tokens = q.split()
    c_tokens = c.split()
    sorted_q = " ".join(sorted(q_tokens))
    sorted_c = " ".join(sorted(c_tokens))
    scores = [
        _seq_ratio(q, c),
        _partial_ratio(q, c),
        _partial_ratio(c, q),
        _seq_ratio(sorted_q, sorted_c),
        _token_set_ratio(q_tokens, c_tokens),
        _token_avg_max_ratio(q_tokens, c_tokens),
    ]
    return max(scores)


def _fuzzy_match(query: str, content: str) -> bool:
    return _fuzzy_score(query, content) >= FUZZY_THRESHOLD


def _validate_timestamp_value(value: Any, name: str) -> float:
    if not _is_number(value):
        raise ValueError(
            f"Invalid type for parameter '{name}': expected a finite number"
        )
    ts = float(value)
    if ts > MAX_POSIX_TIMESTAMP:
        raise ValueError(
            f"Parameter '{name}' is larger than its valid range maximum of "
            f"{MAX_POSIX_TIMESTAMP}."
        )
    if ts < MIN_POSIX_TIMESTAMP:
        raise ValueError(
            f"Parameter '{name}' is smaller than its valid range minimum of "
            f"{MIN_POSIX_TIMESTAMP}."
        )
    return ts


def _validate_float(value: Any, name: str) -> float:
    if not _is_number(value):
        raise ValueError(
            f"Invalid type for parameter '{name}': expected a finite number"
        )
    return float(value)


def _validate_optional_float(value: Any, name: str) -> float | None:
    if value is None:
        return None
    return _validate_float(value, name)


def _validate_str(value: Any, name: str) -> str:
    if not isinstance(value, str):
        raise ValueError(
            f"Invalid type for parameter '{name}': expected str, got {type(value).__name__}"
        )
    return value


def _validate_int(value: Any, name: str) -> int:
    if not _is_intlike(value):
        raise ValueError(
            f"Invalid type for parameter '{name}': expected int, got {type(value).__name__}"
        )
    return int(value)


class Env:
    """Simulated reminder phone environment."""

    def __init__(self) -> None:
        self._pre_state: dict = {}
        self._state: dict = {}
        self._rows: list[dict] = []
        self._id_anomalies: list[str] = []
        self._columns: list[str] = list(ROW_FIELDS)
        self._now: float = DEFAULT_NOW
        self._add_counter: int = 0
        self._loaded = False

    # ------------------------------------------------------------------
    # lifecycle
    # ------------------------------------------------------------------
    def reset(self, task_id: str) -> None:
        pre_dir = os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES_DIR)
        path = _resolve_state_path(task_id, pre_dir)
        with open(path, "r", encoding="utf-8") as fh:
            state = json.load(fh)
        if not isinstance(state, dict):
            raise ValueError(f"Invalid pre-state file '{path}': expected object")

        self._pre_state = copy.deepcopy(state)
        self._state = copy.deepcopy(state)
        self._now = _extract_now(self._pre_state)
        self._add_counter = 0
        self._load_reminders()
        self._loaded = True
        return None

    def _load_reminders(self) -> None:
        reminder_state = self._state.get("REMINDER", {})
        if not isinstance(reminder_state, dict):
            reminder_state = {}
        self._columns = list(
            reminder_state.get("columns", list(ROW_FIELDS))
        )
        anomalies = reminder_state.get("id_anomalies", [])
        self._id_anomalies = list(anomalies) if isinstance(anomalies, list) else []
        self._rows = []

        seed = reminder_state.get("seed", {})
        if isinstance(seed, dict):
            for reminder_id, row in seed.items():
                if not isinstance(row, dict):
                    continue
                self._rows.append(
                    self._make_row(reminder_id, row, origin="seed")
                )

        new_rows = reminder_state.get("new", [])
        if isinstance(new_rows, list):
            for idx, row in enumerate(new_rows):
                if not isinstance(row, dict):
                    continue
                rid = row.get("reminder_id")
                if not isinstance(rid, str) or not rid:
                    rid = f"__pre_new_{idx}"
                self._rows.append(self._make_row(rid, row, origin="new"))

    def _make_row(self, reminder_id: str, row: dict, origin: str) -> dict:
        content = row.get("content", "")
        if not isinstance(content, str):
            content = str(content)
        creation = row.get("creation_timestamp", self._now)
        reminder = row.get("reminder_timestamp", self._now)
        lat = row.get("latitude")
        lon = row.get("longitude")
        return {
            "reminder_id": reminder_id,
            "content": content,
            "creation_timestamp": float(creation) if _is_number(creation) else float(self._now),
            "reminder_timestamp": float(reminder) if _is_number(reminder) else float(self._now),
            "latitude": float(lat) if _is_number(lat) else None,
            "longitude": float(lon) if _is_number(lon) else None,
            "origin": origin,
        }

    def state(self) -> dict:
        if not self._loaded:
            return copy.deepcopy(self._state)

        out = copy.deepcopy(self._state)
        seed_out: dict[str, dict] = {}
        new_out: list[dict] = []
        for row in self._rows:
            serialized = {
                "content": row["content"],
                "creation_timestamp": float(row["creation_timestamp"]),
                "reminder_timestamp": float(row["reminder_timestamp"]),
                "latitude": None if row["latitude"] is None else float(row["latitude"]),
                "longitude": None if row["longitude"] is None else float(row["longitude"]),
            }
            if row.get("origin") == "seed":
                seed_out[row["reminder_id"]] = serialized
            else:
                new_out.append(serialized)
        out["REMINDER"] = {
            "seed": seed_out,
            "new": new_out,
            "id_anomalies": list(self._id_anomalies),
            "columns": list(self._columns),
        }
        return out

    # ------------------------------------------------------------------
    # tool dispatch
    # ------------------------------------------------------------------
    def call(self, tool: str, args: dict) -> dict:
        args_for_echo = None
        try:
            args_for_echo = _deep_json_safe(args)
            if not isinstance(tool, str) or tool not in TOOL_NAMES:
                return {
                    "tool": tool,
                    "args": args_for_echo,
                    "ok": False,
                    "result": None,
                    "error": f"Unknown tool '{tool}': not part of this unit's surface",
                }
            if not self._loaded:
                self.reset("t01_add_passport_date")
            if not isinstance(args, dict):
                return {
                    "tool": tool,
                    "args": args_for_echo,
                    "ok": False,
                    "result": None,
                    "error": f"ValueError: Arguments for tool '{tool}' must be a dict",
                }
            handler = getattr(self, f"_tool_{tool}")
            result = handler(args)
            return {
                "tool": tool,
                "args": args_for_echo,
                "ok": True,
                "result": _deep_json_safe(result),
                "error": None,
            }
        except Exception as exc:  # never crash
            message = str(exc) or type(exc).__name__
            if not re.match(r"^[A-Za-z]+Error:", message):
                exc_name = type(exc).__name__
                prefix = exc_name if exc_name in {
                    "ValueError",
                    "TypeError",
                    "PermissionError",
                    "KeyError",
                    "OverflowError",
                } else "ValueError"
                message = f"{prefix}: {message}"
            return {
                "tool": tool,
                "args": args_for_echo,
                "ok": False,
                "result": None,
                "error": message,
            }

    # ------------------------------------------------------------------
    # validation helpers
    # ------------------------------------------------------------------
    def _check_args(
        self,
        tool: str,
        args: dict,
        allowed: set[str],
        required: set[str] | None = None,
    ) -> None:
        required = required or set()
        unknown = set(args) - allowed
        if unknown:
            name = sorted(unknown)[0]
            raise ValueError(
                f"Unknown argument '{name}' for tool '{tool}'"
            )
        missing = required - set(args)
        if missing:
            name = sorted(missing)[0]
            raise ValueError(f"Missing required argument '{name}'")
        for key, value in args.items():
            if value is None and key not in {"latitude", "longitude"}:
                raise ValueError(
                    f"Invalid type for parameter '{key}': None is not allowed"
                )

    def _find_row_index(self, reminder_id: str) -> int:
        if reminder_id in self._id_anomalies:
            raise LookupError(
                f"DuplicateError: Multiple reminders found with reminder_id '{reminder_id}'"
            )
        matches = [
            idx
            for idx, row in enumerate(self._rows)
            if row["reminder_id"] == reminder_id
        ]
        if not matches:
            raise LookupError(
                f"NoDataError: Reminder with reminder_id '{reminder_id}' not found"
            )
        if len(matches) > 1:
            raise LookupError(
                f"DuplicateError: Multiple reminders found with reminder_id '{reminder_id}'"
            )
        return matches[0]

    def _next_reminder_id(self) -> str:
        existing = {row["reminder_id"] for row in self._rows} | set(self._id_anomalies)
        while True:
            idx = self._add_counter
            if idx < len(ADD_REMINDER_ID_SEQUENCE):
                candidate = ADD_REMINDER_ID_SEQUENCE[idx]
            else:
                candidate = str(
                    uuid.uuid5(
                        uuid.NAMESPACE_URL,
                        f"edrift-reminder-{self._now}-{idx}",
                    )
                )
            self._add_counter += 1
            if candidate not in existing:
                return candidate

    # ------------------------------------------------------------------
    # reminder tools
    # ------------------------------------------------------------------
    def _tool_add_reminder(self, args: dict) -> str:
        self._check_args(
            "add_reminder",
            args,
            {"content", "reminder_timestamp", "latitude", "longitude"},
            {"content", "reminder_timestamp"},
        )
        content = _validate_str(args["content"], "content")
        reminder_timestamp = _validate_timestamp_value(
            args["reminder_timestamp"], "reminder_timestamp"
        )
        latitude = _validate_optional_float(args.get("latitude"), "latitude")
        longitude = _validate_optional_float(args.get("longitude"), "longitude")
        reminder_id = self._next_reminder_id()
        self._rows.append(
            {
                "reminder_id": reminder_id,
                "content": content,
                "creation_timestamp": float(self._now),
                "reminder_timestamp": reminder_timestamp,
                "latitude": latitude,
                "longitude": longitude,
                "origin": "new",
            }
        )
        return reminder_id

    def _tool_modify_reminder(self, args: dict) -> None:
        self._check_args(
            "modify_reminder",
            args,
            {"reminder_id", "content", "reminder_timestamp", "latitude", "longitude"},
            {"reminder_id"},
        )
        reminder_id = _validate_str(args["reminder_id"], "reminder_id")
        updates: dict[str, Any] = {}
        if "content" in args:
            updates["content"] = _validate_str(args["content"], "content")
        if "reminder_timestamp" in args:
            updates["reminder_timestamp"] = _validate_timestamp_value(
                args["reminder_timestamp"], "reminder_timestamp"
            )
        if "latitude" in args:
            updates["latitude"] = _validate_optional_float(args["latitude"], "latitude")
        if "longitude" in args:
            updates["longitude"] = _validate_optional_float(
                args["longitude"], "longitude"
            )
        if not updates:
            raise ValueError(
                "No update information given. At least one new field should be "
                "provided among [content, reminder_timestamp, latitude, longitude] "
                "in order to modify reminder"
            )
        idx = self._find_row_index(reminder_id)
        self._rows[idx].update(updates)
        self._rows[idx]["creation_timestamp"] = float(self._now)
        return None

    def _tool_remove_reminder(self, args: dict) -> str:
        self._check_args(
            "remove_reminder", args, {"reminder_id"}, {"reminder_id"}
        )
        reminder_id = _validate_str(args["reminder_id"], "reminder_id")
        idx = self._find_row_index(reminder_id)
        self._rows.pop(idx)
        return reminder_id

    def _tool_search_reminder(self, args: dict) -> list[dict]:
        allowed = {
            "reminder_id",
            "content",
            "creation_timestamp_lowerbound",
            "creation_timestamp_upperbound",
            "reminder_timestamp_lowerbound",
            "reminder_timestamp_upperbound",
            "latitude",
            "longitude",
        }
        self._check_args("search_reminder", args, allowed, set())
        criteria = {
            k: v
            for k, v in args.items()
            if k in allowed
        }
        if not criteria:
            raise ValueError(
                "No search criteria are given. At least one search criteria should "
                "be provided among ('reminder_id', 'content', "
                "'creation_timestamp', 'creation_timestamp', 'reminder_timestamp', "
                "'reminder_timestamp', 'latitude', 'longitude')"
            )

        reminder_id = None
        content = None
        creation_lb = creation_ub = None
        reminder_lb = reminder_ub = None
        latitude = longitude = None

        if "reminder_id" in criteria:
            reminder_id = _validate_str(criteria["reminder_id"], "reminder_id")
        if "content" in criteria:
            content = _validate_str(criteria["content"], "content")
        if "creation_timestamp_lowerbound" in criteria:
            creation_lb = _validate_timestamp_value(
                criteria["creation_timestamp_lowerbound"],
                "creation_timestamp_lowerbound",
            )
        if "creation_timestamp_upperbound" in criteria:
            creation_ub = _validate_timestamp_value(
                criteria["creation_timestamp_upperbound"],
                "creation_timestamp_upperbound",
            )
        if "reminder_timestamp_lowerbound" in criteria:
            reminder_lb = _validate_timestamp_value(
                criteria["reminder_timestamp_lowerbound"],
                "reminder_timestamp_lowerbound",
            )
        if "reminder_timestamp_upperbound" in criteria:
            reminder_ub = _validate_timestamp_value(
                criteria["reminder_timestamp_upperbound"],
                "reminder_timestamp_upperbound",
            )
        if "latitude" in criteria:
            latitude = _validate_float(criteria["latitude"], "latitude")
        if "longitude" in criteria:
            longitude = _validate_float(criteria["longitude"], "longitude")

        matched: list[tuple[float, int, dict]] = []
        for order_idx, row in enumerate(self._rows):
            if reminder_id is not None and row["reminder_id"] != reminder_id:
                continue
            score = 0.0
            if content is not None:
                score = _fuzzy_score(content, row["content"])
                if score < FUZZY_THRESHOLD:
                    continue
            if creation_lb is not None and row["creation_timestamp"] < creation_lb:
                continue
            if creation_ub is not None and row["creation_timestamp"] > creation_ub:
                continue
            if reminder_lb is not None and row["reminder_timestamp"] < reminder_lb:
                continue
            if reminder_ub is not None and row["reminder_timestamp"] > reminder_ub:
                continue
            if latitude is not None:
                if row["latitude"] is None or row["latitude"] != latitude:
                    continue
            if longitude is not None:
                if row["longitude"] is None or row["longitude"] != longitude:
                    continue
            matched.append((score, order_idx, row))

        if content is not None:
            matched.sort(key=lambda item: (-item[0], item[1]))

        return [
            {
                "reminder_id": row["reminder_id"],
                "content": row["content"],
                "creation_timestamp": float(row["creation_timestamp"]),
                "reminder_timestamp": float(row["reminder_timestamp"]),
                "latitude": None if row["latitude"] is None else float(row["latitude"]),
                "longitude": None if row["longitude"] is None else float(row["longitude"]),
            }
            for _, _, row in matched
        ]

    # ------------------------------------------------------------------
    # time & location tools
    # ------------------------------------------------------------------
    def _tool_get_current_timestamp(self, args: dict) -> float:
        self._check_args("get_current_timestamp", args, set(), set())
        return float(self._now)

    def _tool_timestamp_to_datetime_info(self, args: dict) -> dict:
        self._check_args(
            "timestamp_to_datetime_info", args, {"timestamp"}, {"timestamp"}
        )
        timestamp = _validate_timestamp_value(args["timestamp"], "timestamp")
        try:
            dt = datetime.fromtimestamp(timestamp, TZ)
        except Exception as exc:
            raise ValueError(f"Unable to convert timestamp: {exc}") from exc
        return {
            "year": int(dt.year),
            "month": int(dt.month),
            "day": int(dt.day),
            "hour": int(dt.hour),
            "minute": int(dt.minute),
            "second": int(dt.second),
            "isoweekday": int(dt.isoweekday()),
        }

    def _tool_datetime_info_to_timestamp(self, args: dict) -> float:
        required = {"year", "month", "day", "hour", "minute", "second"}
        self._check_args(
            "datetime_info_to_timestamp", args, required, required
        )
        vals = {key: _validate_int(args[key], key) for key in required}
        try:
            dt = datetime(
                vals["year"],
                vals["month"],
                vals["day"],
                vals["hour"],
                vals["minute"],
                vals["second"],
                tzinfo=TZ,
            )
            timestamp = float(dt.timestamp())
        except Exception as exc:
            raise ValueError(f"Invalid date-time information: {exc}") from exc
        return timestamp

    def _tool_shift_timestamp(self, args: dict) -> float:
        allowed = {"timestamp", "weeks", "days", "hours", "minutes", "seconds"}
        self._check_args("shift_timestamp", args, allowed, {"timestamp"})
        timestamp = _validate_timestamp_value(args["timestamp"], "timestamp")
        deltas: dict[str, int] = {}
        for key in ("weeks", "days", "hours", "minutes", "seconds"):
            if key in args:
                deltas[key] = _validate_int(args[key], key)
            else:
                deltas[key] = 0
        delta_seconds = (
            deltas["weeks"] * 7 * 86400
            + deltas["days"] * 86400
            + deltas["hours"] * 3600
            + deltas["minutes"] * 60
            + deltas["seconds"]
        )
        return float(timestamp + delta_seconds)

    def _tool_get_current_location(self, args: dict) -> dict:
        self._check_args("get_current_location", args, set(), set())
        setting = self._state.get("SETTING")
        device = None
        if isinstance(setting, list) and setting and isinstance(setting[0], dict):
            device = setting[0]
        elif isinstance(setting, dict):
            device = setting
        if not isinstance(device, dict):
            raise PermissionError(
                "Location service is not turned on, cannot access current location"
            )
        if not device.get("location_service"):
            raise PermissionError(
                "Location service is not turned on, cannot access current location"
            )
        latitude = device.get("latitude")
        longitude = device.get("longitude")
        if not _is_number(latitude) or not _is_number(longitude):
            raise LookupError(
                "NoDataError: Current location is not available in device settings"
            )
        return {"latitude": float(latitude), "longitude": float(longitude)}
