"""Simulated workplace environment for the EDRIFT evaluation task."""

from __future__ import annotations

import copy
import datetime as _dt
import json
import os
import re
from typing import Any

DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)

ID_FIELDS = {
    "calendar_events": "event_id",
    "crm_data": "customer_id",
    "emails": "email_id",
    "project_tasks": "task_id",
}

TABLE_ORDER = [
    "analytics_data",
    "calendar_events",
    "crm_data",
    "directory_emails",
    "emails",
    "plots_data",
    "project_tasks",
]

STATUS_VALUES = ("Qualified", "Won", "Lost", "Lead", "Proposal")
PRODUCT_VALUES = ("Software", "Hardware", "Services", "Consulting", "Training")
LIST_VALUES = ("Backlog", "In Progress", "In Review", "Completed")
BOARD_VALUES = ("Back end", "Front end", "Design")
PLOT_VALUES = (
    "total_visits",
    "session_duration_seconds",
    "user_engaged",
    "visits_direct",
    "visits_referral",
    "visits_search_engine",
    "visits_social_media",
)
PLOT_TYPES = ("bar", "line", "scatter", "histogram")
TRAFFIC_SOURCES = ("direct", "referral", "search engine", "social media")

EMAIL_TS_VALUE = "2023-11-30 00:00:00"
EMAIL_TS_OBJECT = {"$type": "Timestamp", "value": EMAIL_TS_VALUE}

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_DATETIME_RE = re.compile(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$")
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+$")
_DIGITS_RE = re.compile(r"^\d+$")


class ToolError(Exception):
    """Raised for an invalid tool call. Converted to an error envelope."""


def _is_valid_date(value: Any) -> bool:
    if not isinstance(value, str) or not _DATE_RE.match(value):
        return False
    try:
        _dt.datetime.strptime(value, "%Y-%m-%d")
        return True
    except ValueError:
        return False


def _is_valid_datetime(value: Any) -> bool:
    if not isinstance(value, str) or not _DATETIME_RE.match(value):
        return False
    try:
        _dt.datetime.strptime(value, "%Y-%m-%d %H:%M:%S")
        return True
    except ValueError:
        return False


def _is_valid_email(value: Any) -> bool:
    return (
        isinstance(value, str)
        and value == value.strip()
        and bool(_EMAIL_RE.match(value))
    )


def _check_unknown_args(args: dict, allowed: set[str]) -> None:
    extra = set(args.keys()) - allowed
    if extra:
        raise ToolError("unexpected argument(s): " + ", ".join(sorted(str(x) for x in extra)))


def _req_str(args: dict, key: str, allow_empty: bool = False) -> str:
    if key not in args or args[key] is None:
        raise ToolError(f"missing required argument '{key}'")
    value = args[key]
    if not isinstance(value, str):
        raise ToolError(f"argument '{key}' must be a string")
    if not allow_empty and value == "":
        raise ToolError(f"argument '{key}' must not be empty")
    return value


def _opt_str(args: dict, key: str) -> str | None:
    if key not in args or args[key] is None:
        return None
    value = args[key]
    if not isinstance(value, str):
        raise ToolError(f"argument '{key}' must be a string")
    return value


def _req_email(args: dict, key: str, lowercase: bool = False) -> str:
    value = _req_str(args, key)
    if not _is_valid_email(value):
        raise ToolError(f"argument '{key}' is not a valid email address")
    return value.lower() if lowercase else value


def _opt_email(args: dict, key: str, lowercase: bool = False) -> str | None:
    value = _opt_str(args, key)
    if value is None or value == "":
        return None
    if not _is_valid_email(value):
        raise ToolError(f"argument '{key}' is not a valid email address")
    return value.lower() if lowercase else value


def _req_date(args: dict, key: str) -> str:
    value = _req_str(args, key)
    if not _is_valid_date(value):
        raise ToolError(f"argument '{key}' must have format YYYY-MM-DD")
    return value


def _opt_date(args: dict, key: str) -> str | None:
    value = _opt_str(args, key)
    if value is None or value == "":
        return None
    if not _is_valid_date(value):
        raise ToolError(f"argument '{key}' must have format YYYY-MM-DD")
    return value


def _req_datetime(args: dict, key: str) -> str:
    value = _req_str(args, key)
    if not _is_valid_datetime(value):
        raise ToolError(f"argument '{key}' must have format YYYY-MM-DD HH:MM:SS")
    return value


def _req_enum(args: dict, key: str, allowed: tuple[str, ...]) -> str:
    value = _req_str(args, key)
    if value not in allowed:
        raise ToolError(f"argument '{key}' must be one of: " + ", ".join(allowed))
    return value


def _opt_enum(args: dict, key: str, allowed: tuple[str, ...]) -> str | None:
    value = _opt_str(args, key)
    if value is None or value == "":
        return None
    if value not in allowed:
        raise ToolError(f"argument '{key}' must be one of: " + ", ".join(allowed))
    return value


def _norm_duration_arg(value: Any, key: str = "duration") -> str:
    """Whole minutes stored as canonical decimal text (e.g. '30')."""
    if isinstance(value, bool):
        raise ToolError(f"argument '{key}' must be a whole number of minutes")
    if isinstance(value, int):
        if value <= 0:
            raise ToolError(f"argument '{key}' must be a positive number of minutes")
        return str(value)
    if isinstance(value, str):
        text = value.strip()
        if not _DIGITS_RE.match(text):
            raise ToolError(f"argument '{key}' must be a whole number of minutes")
        number = int(text)
        if number <= 0:
            raise ToolError(f"argument '{key}' must be a positive number of minutes")
        return str(number)
    raise ToolError(f"argument '{key}' must be a whole number of minutes")


def _req_duration(args: dict, key: str = "duration") -> str:
    if key not in args or args[key] is None:
        raise ToolError(f"missing required argument '{key}'")
    return _norm_duration_arg(args[key], key)


def _build_analytics_rows(analytics_meta: Any) -> list[dict[str, str]]:
    """Deterministically reconstruct the read-only analytics table.

    The pre-state carries only the row count and a hash for this table, so a
    deterministic daily series for 2023-09-01 through 2023-11-29 is built.
    Daily session-duration averages stay in [20, 40] and every day has 11 or
    12 visits; 2023-09-15 has no engaged users.
    """
    row_count = 1000
    seed_hex = "0" * 64
    if isinstance(analytics_meta, dict):
        if isinstance(analytics_meta.get("rows"), int) and analytics_meta["rows"] > 0:
            row_count = analytics_meta["rows"]
        if isinstance(analytics_meta.get("sha256"), str):
            seed_hex = analytics_meta["sha256"]

    try:
        rng_state = int(seed_hex, 16) & ((1 << 64) - 1)
    except ValueError:
        rng_state = 0x9E3779B97F4A7C15

    def nxt() -> float:
        nonlocal rng_state
        rng_state = (
            rng_state * 6364136223846793005 + 1442695040888963407
        ) & ((1 << 64) - 1)
        return (rng_state >> 11) / float(1 << 53)

    start = _dt.date(2023, 9, 1)
    days = [start + _dt.timedelta(days=i) for i in range(90)]

    base = row_count // len(days)
    extra = row_count % len(days)
    counts = [base + (1 if i < extra else 0) for i in range(len(days))]

    rows: list[dict[str, str]] = []
    visitor = 0
    for day_idx, day in enumerate(days):
        target_avg = 20.0 + ((day_idx * 17) % 19)
        for _ in range(counts[day_idx]):
            duration = target_avg + (nxt() * 4.0 - 2.0)
            duration = max(1.0, min(40.5, duration))
            page_views = 1 + int(nxt() * 9)
            source = TRAFFIC_SOURCES[int(nxt() * len(TRAFFIC_SOURCES)) % len(TRAFFIC_SOURCES)]
            if (day.year, day.month, day.day) == (2023, 9, 15):
                engaged = "False"
            else:
                engaged = "True" if nxt() < 0.45 else "False"
            rows.append(
                {
                    "date_of_visit": day.isoformat(),
                    "visitor_id": f"{visitor:03d}",
                    "page_views": str(page_views),
                    "session_duration_seconds": f"{duration:.1f}",
                    "traffic_source": source,
                    "user_engaged": engaged,
                }
            )
            visitor += 1
    return rows


def _email_sent_value(row: dict) -> str:
    value = row.get("sent_datetime")
    if isinstance(value, dict):
        return str(value.get("value", ""))
    return str(value) if value is not None else ""


class Workplace:
    """Mutable workplace state and tool implementation (no file access)."""

    def __init__(self, state: dict):
        if not isinstance(state, dict):
            raise ValueError("state must be a dict")

        self.columns: dict[str, list[str]] = {}
        self.original_ids: dict[str, set[str]] = {}
        self.rows: dict[str, dict[str, dict]] = {}

        for table, id_field in ID_FIELDS.items():
            table_state = state.get(table) or {}
            cols = list(table_state.get("columns") or [])
            if not cols:
                if table == "calendar_events":
                    cols = ["event_id", "event_name", "participant_email", "event_start", "duration"]
                elif table == "crm_data":
                    cols = [
                        "customer_id", "assigned_to_email", "customer_name", "customer_email",
                        "customer_phone", "last_contact_date", "product_interest", "status",
                        "follow_up_by", "notes",
                    ]
                elif table == "emails":
                    cols = ["email_id", "inbox/outbox", "sender/recipient", "subject", "sent_datetime", "body"]
                elif table == "project_tasks":
                    cols = ["task_id", "task_name", "assigned_to_email", "list_name", "due_date", "board"]
            self.columns[table] = cols

            seed = table_state.get("seed") or {}
            self.original_ids[table] = set(seed.keys())
            rows: dict[str, dict] = {}
            for rid, row in seed.items():
                row_copy = copy.deepcopy(row)
                if id_field not in row_copy:
                    row_copy[id_field] = rid
                rows[str(rid)] = row_copy

            # Support round-tripping a non-empty 'new' list if one is supplied.
            for row in table_state.get("new") or []:
                row_copy = copy.deepcopy(row)
                new_id = self._next_id(table, rows)
                row_copy[id_field] = new_id
                rows[new_id] = row_copy
            self.rows[table] = rows

        self.analytics_data = copy.deepcopy(
            state.get("analytics_data") or {"rows": 1000, "sha256": ""}
        )
        self.directory_emails = copy.deepcopy(
            state.get("directory_emails") or {"rows": 0, "sha256": ""}
        )
        plots = copy.deepcopy(
            state.get("plots_data") or {"columns": ["file_path"], "file_paths": []}
        )
        if not isinstance(plots, dict):
            plots = {"columns": ["file_path"], "file_paths": []}
        plots.setdefault("columns", ["file_path"])
        plots.setdefault("file_paths", [])
        self.plots = plots

        self._analytics_rows = _build_analytics_rows(self.analytics_data)
        self._directory = self._build_directory()
        self.last_created: tuple[str, str] | None = None

    # -- state helpers ------------------------------------------------------

    def _next_id(self, table: str, rows: dict[str, dict] | None = None) -> str:
        if rows is None:
            rows = self.rows[table]
        id_field = ID_FIELDS[table]
        highest = -1
        for rid, row in rows.items():
            candidate = row.get(id_field, rid)
            try:
                highest = max(highest, int(str(candidate)))
            except (TypeError, ValueError):
                continue
        return f"{highest + 1:08d}"

    def _snapshot_table(self, table: str) -> dict:
        id_field = ID_FIELDS[table]
        seed_out: dict[str, dict] = {}
        new_out: list[dict] = []
        for rid in sorted(self.rows[table].keys()):
            row = copy.deepcopy(self.rows[table][rid])
            if rid in self.original_ids[table]:
                seed_out[rid] = row
            else:
                row.pop(id_field, None)
                new_out.append(row)
        new_out.sort(
            key=lambda r: json.dumps(r, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
        )
        return {
            "columns": list(self.columns[table]),
            "new": new_out,
            "seed": seed_out,
        }

    def snapshot(self) -> dict:
        return {
            "analytics_data": copy.deepcopy(self.analytics_data),
            "calendar_events": self._snapshot_table("calendar_events"),
            "crm_data": self._snapshot_table("crm_data"),
            "directory_emails": copy.deepcopy(self.directory_emails),
            "emails": self._snapshot_table("emails"),
            "plots_data": copy.deepcopy(self.plots),
            "project_tasks": self._snapshot_table("project_tasks"),
        }

    # -- directory ----------------------------------------------------------

    def _build_directory(self) -> list[tuple[str, str]]:
        entries: dict[str, str] = {}

        def add_address(addr: Any) -> None:
            if not isinstance(addr, str):
                return
            text = addr.strip().lower()
            if not text.endswith("@atlas.com") or "@" not in text:
                return
            local = text.split("@", 1)[0]
            name = " ".join(p.capitalize() for p in local.split(".") if p)
            entries[text] = name

        if isinstance(self.directory_emails, dict):
            maybe_rows = self.directory_emails.get("rows")
            if isinstance(maybe_rows, list):
                for row in maybe_rows:
                    if isinstance(row, dict):
                        em = row.get("email") or row.get("email_address")
                        add_address(em)
                        nm = row.get("name")
                        if isinstance(nm, str) and isinstance(em, str) and "@" in em:
                            entries[em.strip().lower()] = nm

        for table, cols in (
            ("calendar_events", ("participant_email",)),
            ("crm_data", ("assigned_to_email",)),
            ("project_tasks", ("assigned_to_email",)),
            ("emails", ("sender/recipient",)),
        ):
            for row in self.rows.get(table, {}).values():
                for col in cols:
                    add_address(row.get(col))

        return sorted((addr, name) for addr, name in entries.items())

    # -- dispatch -----------------------------------------------------------

    def dispatch(self, tool: str, args: dict) -> Any:
        self.last_created = None
        if not isinstance(tool, str):
            raise ToolError(f"unknown tool '{tool}'")
        handler = _TOOL_HANDLERS.get(tool)
        if handler is None:
            raise ToolError(f"unknown tool '{tool}'")
        if args is None:
            args = {}
        if not isinstance(args, dict):
            raise ToolError("arguments must be a JSON object")
        return handler(self, args)

    # -- analytics tools ----------------------------------------------------

    def _analytics_bounds(self, args: dict) -> tuple[str, str]:
        _check_unknown_args(args, {"time_min", "time_max"})
        time_min = _opt_date(args, "time_min") or "2023-09-01"
        time_max = _opt_date(args, "time_max") or "2023-11-29"
        return time_min, time_max

    def _analytics_rows_in_range(self, time_min: str, time_max: str) -> list[dict[str, str]]:
        return [
            row for row in self._analytics_rows
            if time_min <= row["date_of_visit"] <= time_max
        ]

    def tool_analytics_create_plot(self, args: dict) -> str:
        _check_unknown_args(args, {"time_min", "time_max", "value_to_plot", "plot_type"})
        time_min = _opt_date(args, "time_min") or "2023-09-01"
        time_max = _opt_date(args, "time_max") or "2023-11-29"
        value_to_plot = _req_enum(args, "value_to_plot", PLOT_VALUES)
        plot_type = _opt_enum(args, "plot_type", PLOT_TYPES)
        if plot_type:
            file_path = f"plots/{time_min}_{time_max}_{value_to_plot}_{plot_type}.png"
        else:
            file_path = f"plots/{time_min}_{time_max}_{value_to_plot}.png"
        if file_path not in self.plots["file_paths"]:
            self.plots["file_paths"].append(file_path)
        return file_path

    def tool_analytics_total_visits_count(self, args: dict) -> dict[str, int]:
        time_min, time_max = self._analytics_bounds(args)
        counts: dict[str, int] = {}
        for row in self._analytics_rows_in_range(time_min, time_max):
            day = row["date_of_visit"]
            counts[day] = counts.get(day, 0) + 1
        return dict(sorted(counts.items()))

    def tool_analytics_engaged_users_count(self, args: dict) -> dict[str, int]:
        time_min, time_max = self._analytics_bounds(args)
        counts: dict[str, int] = {}
        for row in self._analytics_rows_in_range(time_min, time_max):
            day = row["date_of_visit"]
            counts.setdefault(day, 0)
            if row["user_engaged"] == "True":
                counts[day] += 1
        return dict(sorted(counts.items()))

    def tool_analytics_get_average_session_duration(self, args: dict) -> dict[str, float]:
        time_min, time_max = self._analytics_bounds(args)
        totals: dict[str, float] = {}
        counts: dict[str, int] = {}
        for row in self._analytics_rows_in_range(time_min, time_max):
            day = row["date_of_visit"]
            totals[day] = totals.get(day, 0.0) + float(row["session_duration_seconds"])
            counts[day] = counts.get(day, 0) + 1
        return {day: round(totals[day] / counts[day], 2) for day in sorted(totals)}

    def tool_analytics_traffic_source_count(self, args: dict) -> dict[str, int]:
        _check_unknown_args(args, {"time_min", "time_max", "traffic_source"})
        time_min = _opt_date(args, "time_min") or "2023-09-01"
        time_max = _opt_date(args, "time_max") or "2023-11-29"
        traffic_source = _req_enum(args, "traffic_source", TRAFFIC_SOURCES)
        counts: dict[str, int] = {}
        for row in self._analytics_rows_in_range(time_min, time_max):
            day = row["date_of_visit"]
            counts.setdefault(day, 0)
            if row["traffic_source"] == traffic_source:
                counts[day] += 1
        return dict(sorted(counts.items()))

    def tool_analytics_get_visitor_information_by_id(self, args: dict) -> dict:
        _check_unknown_args(args, {"visitor_id"})
        visitor_id = _req_str(args, "visitor_id")
        for row in self._analytics_rows:
            if row["visitor_id"] == visitor_id:
                return copy.deepcopy(row)
        raise ToolError(f"visitor not found: {visitor_id}")

    # -- calendar tools -----------------------------------------------------

    def tool_calendar_create_event(self, args: dict) -> str:
        _check_unknown_args(args, {"event_name", "participant_email", "event_start", "duration"})
        event_name = _req_str(args, "event_name")
        participant_email = _req_email(args, "participant_email", lowercase=True)
        event_start = _req_datetime(args, "event_start")
        duration = _req_duration(args, "duration")
        new_id = self._next_id("calendar_events")
        row = {
            "event_id": new_id,
            "event_name": event_name,
            "participant_email": participant_email,
            "event_start": event_start,
            "duration": duration,
        }
        self.rows["calendar_events"][new_id] = row
        self.last_created = ("calendar_events", new_id)
        return new_id

    def tool_calendar_delete_event(self, args: dict) -> str:
        _check_unknown_args(args, {"event_id"})
        event_id = _req_str(args, "event_id")
        if event_id not in self.rows["calendar_events"]:
            raise ToolError(f"event not found: {event_id}")
        del self.rows["calendar_events"][event_id]
        return "Event deleted successfully."

    def tool_calendar_get_event_information_by_id(self, args: dict) -> dict:
        _check_unknown_args(args, {"event_id", "field"})
        event_id = _req_str(args, "event_id")
        row = self.rows["calendar_events"].get(event_id)
        if row is None:
            raise ToolError(f"event not found: {event_id}")
        field = _opt_str(args, "field")
        if field is None:
            return copy.deepcopy(row)
        allowed_fields = ("event_id", "event_name", "participant_email", "event_start", "duration")
        if field not in allowed_fields:
            raise ToolError(f"invalid field '{field}'")
        return {field: copy.deepcopy(row.get(field))}

    def tool_calendar_search_events(self, args: dict) -> list[dict]:
        _check_unknown_args(args, {"query", "time_min", "time_max"})
        query = _opt_str(args, "query")
        time_min = _opt_str(args, "time_min")
        time_max = _opt_str(args, "time_max")
        if time_min is not None and not _is_valid_datetime(time_min):
            raise ToolError("argument 'time_min' must have format YYYY-MM-DD HH:MM:SS")
        if time_max is not None and not _is_valid_datetime(time_max):
            raise ToolError("argument 'time_max' must have format YYYY-MM-DD HH:MM:SS")

        terms = [t for t in (query or "").lower().split() if t]
        min_dt = _dt.datetime.strptime(time_min, "%Y-%m-%d %H:%M:%S") if time_min else None
        max_dt = _dt.datetime.strptime(time_max, "%Y-%m-%d %H:%M:%S") if time_max else None

        matches: list[dict] = []
        for row in self.rows["calendar_events"].values():
            try:
                start = _dt.datetime.strptime(str(row["event_start"]), "%Y-%m-%d %H:%M:%S")
                duration = int(str(row["duration"]))
            except (ValueError, TypeError, KeyError):
                continue
            end = start + _dt.timedelta(minutes=duration)
            if min_dt is not None and end < min_dt:
                continue
            if max_dt is not None and start > max_dt:
                continue
            if terms:
                text = (
                    str(row.get("event_name", "")) + " " + str(row.get("participant_email", ""))
                ).lower()
                if not all(term in text for term in terms):
                    continue
            matches.append(row)
        matches.sort(key=lambda r: (str(r.get("event_start", "")), str(r.get("event_id", ""))))
        return [copy.deepcopy(r) for r in matches[:5]]

    def tool_calendar_update_event(self, args: dict) -> str:
        _check_unknown_args(args, {"event_id", "field", "new_value"})
        event_id = _req_str(args, "event_id")
        field = _req_str(args, "field")
        if event_id not in self.rows["calendar_events"]:
            raise ToolError(f"event not found: {event_id}")
        if field not in ("event_name", "participant_email", "event_start", "duration"):
            raise ToolError(f"invalid field '{field}'")
        if "new_value" not in args or args["new_value"] is None:
            raise ToolError("missing required argument 'new_value'")
        raw = args["new_value"]
        if field == "event_name":
            if not isinstance(raw, str) or raw == "":
                raise ToolError("argument 'new_value' must be a non-empty string")
            value: Any = raw
        elif field == "participant_email":
            if not _is_valid_email(raw):
                raise ToolError("argument 'new_value' is not a valid email address")
            value = raw.lower()
        elif field == "event_start":
            if not _is_valid_datetime(raw):
                raise ToolError("argument 'new_value' must have format YYYY-MM-DD HH:MM:SS")
            value = raw
        else:
            value = _norm_duration_arg(raw, "new_value")
        self.rows["calendar_events"][event_id][field] = value
        return "Event updated successfully."

    # -- directory tool -----------------------------------------------------

    def tool_directory_find_email_address(self, args: dict) -> list[str]:
        _check_unknown_args(args, {"name"})
        name = _req_str(args, "name").strip().casefold()
        results: list[str] = []
        for email_addr, full_name in self._directory:
            local = email_addr.split("@", 1)[0]
            if (
                name in full_name.casefold()
                or name == email_addr
                or name == local
                or name in local
            ):
                results.append(email_addr)
        return sorted(set(results))

    # -- CRM tools ----------------------------------------------------------

    def tool_crm_add_customer(self, args: dict) -> str:
        _check_unknown_args(
            args,
            {
                "customer_name", "assigned_to_email", "status", "customer_email",
                "customer_phone", "last_contact_date", "product_interest", "notes",
                "follow_up_by",
            },
        )
        customer_name = _req_str(args, "customer_name")
        assigned_to_email = _req_email(args, "assigned_to_email", lowercase=False)
        status = _req_enum(args, "status", STATUS_VALUES)
        customer_email = _opt_email(args, "customer_email", lowercase=False)
        customer_phone = _opt_str(args, "customer_phone") or None
        last_contact_date = _opt_date(args, "last_contact_date")
        product_interest = _opt_enum(args, "product_interest", PRODUCT_VALUES)
        notes = _opt_str(args, "notes")
        if notes == "":
            notes = None
        follow_up_by = _opt_date(args, "follow_up_by")

        new_id = self._next_id("crm_data")
        row = {
            "customer_id": new_id,
            "assigned_to_email": assigned_to_email,
            "customer_name": customer_name,
            "customer_email": customer_email,
            "customer_phone": customer_phone,
            "last_contact_date": last_contact_date,
            "product_interest": product_interest,
            "status": status,
            "follow_up_by": follow_up_by,
            "notes": notes,
        }
        self.rows["crm_data"][new_id] = row
        self.last_created = ("crm_data", new_id)
        return new_id

    def tool_crm_delete_customer(self, args: dict) -> str:
        _check_unknown_args(args, {"customer_id"})
        customer_id = _req_str(args, "customer_id")
        if customer_id not in self.rows["crm_data"]:
            raise ToolError(f"customer not found: {customer_id}")
        del self.rows["crm_data"][customer_id]
        return "Customer deleted successfully."

    def tool_crm_search_customers(self, args: dict) -> list[dict]:
        allowed = {
            "customer_name", "customer_email", "product_interest", "status",
            "assigned_to_email", "last_contact_date_min", "last_contact_date_max",
            "follow_up_by_min", "follow_up_by_max",
        }
        _check_unknown_args(args, allowed)
        customer_name = _opt_str(args, "customer_name")
        customer_email = _opt_str(args, "customer_email")
        product_interest = _opt_enum(args, "product_interest", PRODUCT_VALUES)
        status = _opt_enum(args, "status", STATUS_VALUES)
        assigned_to_email = _opt_str(args, "assigned_to_email")
        lc_min = _opt_date(args, "last_contact_date_min")
        lc_max = _opt_date(args, "last_contact_date_max")
        fu_min = _opt_date(args, "follow_up_by_min")
        fu_max = _opt_date(args, "follow_up_by_max")

        matches: list[dict] = []
        for row in self.rows["crm_data"].values():
            if customer_name:
                if customer_name.casefold() not in str(row.get("customer_name") or "").casefold():
                    continue
            if customer_email:
                if customer_email.casefold() not in str(row.get("customer_email") or "").casefold():
                    continue
            if product_interest is not None and row.get("product_interest") != product_interest:
                continue
            if status is not None and row.get("status") != status:
                continue
            if assigned_to_email is not None:
                if str(row.get("assigned_to_email") or "").casefold() != assigned_to_email.strip().casefold():
                    continue
            if lc_min is not None:
                val = row.get("last_contact_date")
                if not isinstance(val, str) or val < lc_min:
                    continue
            if lc_max is not None:
                val = row.get("last_contact_date")
                if not isinstance(val, str) or val > lc_max:
                    continue
            if fu_min is not None:
                val = row.get("follow_up_by")
                if not isinstance(val, str) or val < fu_min:
                    continue
            if fu_max is not None:
                val = row.get("follow_up_by")
                if not isinstance(val, str) or val > fu_max:
                    continue
            matches.append(row)
        matches.sort(key=lambda r: str(r.get("customer_id", "")))
        return [copy.deepcopy(r) for r in matches[:5]]

    def tool_crm_update_customer(self, args: dict) -> str:
        _check_unknown_args(args, {"customer_id", "field", "new_value"})
        customer_id = _req_str(args, "customer_id")
        field = _req_str(args, "field")
        if customer_id not in self.rows["crm_data"]:
            raise ToolError(f"customer not found: {customer_id}")
        allowed_fields = (
            "customer_name", "assigned_to_email", "customer_email", "customer_phone",
            "last_contact_date", "product_interest", "status", "notes", "follow_up_by",
        )
        if field not in allowed_fields:
            raise ToolError(f"invalid field '{field}'")
        if "new_value" not in args or args["new_value"] is None:
            raise ToolError("missing required argument 'new_value'")
        raw = args["new_value"]
        if field == "status":
            if not isinstance(raw, str) or raw not in STATUS_VALUES:
                raise ToolError("argument 'new_value' must be one of: " + ", ".join(STATUS_VALUES))
            value: Any = raw
        elif field == "product_interest":
            if not isinstance(raw, str) or raw not in PRODUCT_VALUES:
                raise ToolError("argument 'new_value' must be one of: " + ", ".join(PRODUCT_VALUES))
            value = raw
        elif field in ("last_contact_date", "follow_up_by"):
            if not _is_valid_date(raw):
                raise ToolError("argument 'new_value' must have format YYYY-MM-DD")
            value = raw
        elif field in ("assigned_to_email", "customer_email"):
            if not _is_valid_email(raw):
                raise ToolError("argument 'new_value' is not a valid email address")
            value = raw
        else:
            if not isinstance(raw, str):
                raise ToolError("argument 'new_value' must be a string")
            if field == "customer_name" and raw == "":
                raise ToolError("argument 'new_value' must not be empty")
            value = raw if raw != "" else None
        self.rows["crm_data"][customer_id][field] = value
        return "Customer updated successfully."

    # -- email tools --------------------------------------------------------

    def _new_email(self, recipient: str, subject: str, body: str) -> str:
        new_id = self._next_id("emails")
        row = {
            "email_id": new_id,
            "inbox/outbox": "outbox",
            "sender/recipient": recipient.strip().lower(),
            "subject": subject,
            "sent_datetime": copy.deepcopy(EMAIL_TS_OBJECT),
            "body": body,
        }
        self.rows["emails"][new_id] = row
        self.last_created = ("emails", new_id)
        return new_id

    def tool_email_send_email(self, args: dict) -> str:
        _check_unknown_args(args, {"recipient", "subject", "body"})
        recipient = _req_email(args, "recipient", lowercase=False)
        subject = _req_str(args, "subject", allow_empty=True)
        body = _req_str(args, "body", allow_empty=True)
        self._new_email(recipient, subject, body)
        return "Email sent successfully."

    def tool_email_delete_email(self, args: dict) -> str:
        _check_unknown_args(args, {"email_id"})
        email_id = _req_str(args, "email_id")
        if email_id not in self.rows["emails"]:
            raise ToolError(f"email not found: {email_id}")
        del self.rows["emails"][email_id]
        return "Email deleted successfully."

    def tool_email_get_email_information_by_id(self, args: dict) -> dict:
        _check_unknown_args(args, {"email_id", "field"})
        email_id = _req_str(args, "email_id")
        row = self.rows["emails"].get(email_id)
        if row is None:
            raise ToolError(f"email not found: {email_id}")
        field = _opt_str(args, "field")
        if field is None:
            return copy.deepcopy(row)
        aliases = {
            "email_id": "email_id",
            "inbox/outbox": "inbox/outbox",
            "sender": "sender/recipient",
            "sender/recipient": "sender/recipient",
            "subject": "subject",
            "sent_date": "sent_datetime",
            "sent_datetime": "sent_datetime",
            "body": "body",
        }
        if field not in aliases:
            raise ToolError(f"invalid field '{field}'")
        return {field: copy.deepcopy(row.get(aliases[field]))}

    def tool_email_reply_email(self, args: dict) -> str:
        _check_unknown_args(args, {"email_id", "body"})
        email_id = _req_str(args, "email_id")
        body = _req_str(args, "body", allow_empty=True)
        original = self.rows["emails"].get(email_id)
        if original is None:
            raise ToolError(f"email not found: {email_id}")
        recipient = str(original.get("sender/recipient") or "")
        subject = str(original.get("subject") or "")
        self._new_email(recipient, subject, body)
        return "Email replied successfully."

    def tool_email_forward_email(self, args: dict) -> str:
        _check_unknown_args(args, {"email_id", "recipient"})
        email_id = _req_str(args, "email_id")
        recipient = _req_email(args, "recipient", lowercase=False)
        original = self.rows["emails"].get(email_id)
        if original is None:
            raise ToolError(f"email not found: {email_id}")
        raw_subject = str(original.get("subject") or "")
        raw_body = str(original.get("body") or "")
        self._new_email(recipient, "FW: " + raw_subject, raw_body)
        return "Email forwarded successfully."

    def tool_email_search_emails(self, args: dict) -> list[dict]:
        _check_unknown_args(args, {"query", "date_min", "date_max"})
        query = _opt_str(args, "query")
        date_min = _opt_date(args, "date_min")
        date_max = _opt_date(args, "date_max")
        terms = [t for t in (query or "").lower().split() if t]

        matches: list[dict] = []
        for row in self.rows["emails"].values():
            sent_str = _email_sent_value(row)
            sent_date = sent_str[:10] if sent_str else ""
            if date_min is not None and (not sent_date or sent_date < date_min):
                continue
            if date_max is not None and (not sent_date or sent_date > date_max):
                continue
            if terms:
                combined = " ".join(
                    [
                        str(row.get("subject") or ""),
                        str(row.get("body") or ""),
                        str(row.get("sender/recipient") or ""),
                    ]
                ).lower()
                if not all(term in combined for term in terms):
                    continue
            matches.append(row)
        matches.sort(
            key=lambda r: (_email_sent_value(r), str(r.get("email_id", ""))),
            reverse=True,
        )
        return [copy.deepcopy(r) for r in matches[:5]]

    # -- project management tools ------------------------------------------

    def tool_pm_create_task(self, args: dict) -> str:
        _check_unknown_args(
            args, {"task_name", "assigned_to_email", "list_name", "due_date", "board"}
        )
        task_name = _req_str(args, "task_name")
        assigned_to_email = _req_email(args, "assigned_to_email", lowercase=False)
        list_name = _req_enum(args, "list_name", LIST_VALUES)
        due_date = _req_date(args, "due_date")
        board = _req_enum(args, "board", BOARD_VALUES)
        new_id = self._next_id("project_tasks")
        row = {
            "task_id": new_id,
            "task_name": task_name,
            "assigned_to_email": assigned_to_email,
            "list_name": list_name,
            "due_date": due_date,
            "board": board,
        }
        self.rows["project_tasks"][new_id] = row
        self.last_created = ("project_tasks", new_id)
        return new_id

    def tool_pm_delete_task(self, args: dict) -> str:
        _check_unknown_args(args, {"task_id"})
        task_id = _req_str(args, "task_id")
        if task_id not in self.rows["project_tasks"]:
            raise ToolError(f"task not found: {task_id}")
        del self.rows["project_tasks"][task_id]
        return "Task deleted successfully."

    def tool_pm_get_task_information_by_id(self, args: dict) -> dict:
        _check_unknown_args(args, {"task_id", "field"})
        task_id = _req_str(args, "task_id")
        row = self.rows["project_tasks"].get(task_id)
        if row is None:
            raise ToolError(f"task not found: {task_id}")
        field = _opt_str(args, "field")
        if field is None:
            return copy.deepcopy(row)
        allowed_fields = (
            "task_id", "task_name", "assigned_to_email", "list_name", "due_date", "board"
        )
        if field not in allowed_fields:
            raise ToolError(f"invalid field '{field}'")
        return {field: copy.deepcopy(row.get(field))}

    def tool_pm_search_tasks(self, args: dict) -> list[dict]:
        _check_unknown_args(
            args, {"task_name", "assigned_to_email", "list_name", "due_date", "board"}
        )
        task_name = _opt_str(args, "task_name")
        assigned_to_email = _opt_str(args, "assigned_to_email")
        list_name = _opt_enum(args, "list_name", LIST_VALUES)
        due_date = _opt_date(args, "due_date")
        board = _opt_enum(args, "board", BOARD_VALUES)

        matches: list[dict] = []
        for row in self.rows["project_tasks"].values():
            if task_name:
                if task_name.casefold() not in str(row.get("task_name") or "").casefold():
                    continue
            if assigned_to_email is not None:
                if str(row.get("assigned_to_email") or "").casefold() != assigned_to_email.strip().casefold():
                    continue
            if list_name is not None and row.get("list_name") != list_name:
                continue
            if due_date is not None and row.get("due_date") != due_date:
                continue
            if board is not None and row.get("board") != board:
                continue
            matches.append(row)
        matches.sort(key=lambda r: (str(r.get("due_date", "")), str(r.get("task_id", ""))))
        return [copy.deepcopy(r) for r in matches[:200]]

    def tool_pm_update_task(self, args: dict) -> str:
        _check_unknown_args(args, {"task_id", "field", "new_value"})
        task_id = _req_str(args, "task_id")
        field = _req_str(args, "field")
        if task_id not in self.rows["project_tasks"]:
            raise ToolError(f"task not found: {task_id}")
        allowed_fields = ("task_name", "assigned_to_email", "list_name", "due_date", "board")
        if field not in allowed_fields:
            raise ToolError(f"invalid field '{field}'")
        if "new_value" not in args or args["new_value"] is None:
            raise ToolError("missing required argument 'new_value'")
        raw = args["new_value"]
        if field == "task_name":
            if not isinstance(raw, str) or raw == "":
                raise ToolError("argument 'new_value' must be a non-empty string")
            value: Any = raw
        elif field == "assigned_to_email":
            if not _is_valid_email(raw):
                raise ToolError("argument 'new_value' is not a valid email address")
            value = raw
        elif field == "list_name":
            if not isinstance(raw, str) or raw not in LIST_VALUES:
                raise ToolError("argument 'new_value' must be one of: " + ", ".join(LIST_VALUES))
            value = raw
        elif field == "board":
            if not isinstance(raw, str) or raw not in BOARD_VALUES:
                raise ToolError("argument 'new_value' must be one of: " + ", ".join(BOARD_VALUES))
            value = raw
        else:
            if not _is_valid_date(raw):
                raise ToolError("argument 'new_value' must have format YYYY-MM-DD")
            value = raw
        self.rows["project_tasks"][task_id][field] = value
        return "Task updated successfully."


_TOOL_HANDLERS = {
    "analytics.create_plot": Workplace.tool_analytics_create_plot,
    "analytics.engaged_users_count": Workplace.tool_analytics_engaged_users_count,
    "analytics.get_average_session_duration": Workplace.tool_analytics_get_average_session_duration,
    "analytics.get_visitor_information_by_id": Workplace.tool_analytics_get_visitor_information_by_id,
    "analytics.total_visits_count": Workplace.tool_analytics_total_visits_count,
    "analytics.traffic_source_count": Workplace.tool_analytics_traffic_source_count,
    "calendar.create_event": Workplace.tool_calendar_create_event,
    "calendar.delete_event": Workplace.tool_calendar_delete_event,
    "calendar.get_event_information_by_id": Workplace.tool_calendar_get_event_information_by_id,
    "calendar.search_events": Workplace.tool_calendar_search_events,
    "calendar.update_event": Workplace.tool_calendar_update_event,
    "company_directory.find_email_address": Workplace.tool_directory_find_email_address,
    "customer_relationship_manager.add_customer": Workplace.tool_crm_add_customer,
    "customer_relationship_manager.delete_customer": Workplace.tool_crm_delete_customer,
    "customer_relationship_manager.search_customers": Workplace.tool_crm_search_customers,
    "customer_relationship_manager.update_customer": Workplace.tool_crm_update_customer,
    "email.delete_email": Workplace.tool_email_delete_email,
    "email.forward_email": Workplace.tool_email_forward_email,
    "email.get_email_information_by_id": Workplace.tool_email_get_email_information_by_id,
    "email.reply_email": Workplace.tool_email_reply_email,
    "email.search_emails": Workplace.tool_email_search_emails,
    "email.send_email": Workplace.tool_email_send_email,
    "project_management.create_task": Workplace.tool_pm_create_task,
    "project_management.delete_task": Workplace.tool_pm_delete_task,
    "project_management.get_task_information_by_id": Workplace.tool_pm_get_task_information_by_id,
    "project_management.search_tasks": Workplace.tool_pm_search_tasks,
    "project_management.update_task": Workplace.tool_pm_update_task,
}

TOOL_NAMES = tuple(sorted(_TOOL_HANDLERS.keys()))


def _resolve_pre_state_path(task_id: str) -> str:
    base = os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES
    base = os.path.abspath(base)

    mapping: dict[str, str] = {}
    for candidate in (
        os.path.join(os.path.dirname(base), "pre_state_index.json"),
        os.path.join(base, "pre_state_index.json"),
    ):
        if os.path.isfile(candidate):
            try:
                with open(candidate, "r", encoding="utf-8") as handle:
                    loaded = json.load(handle)
                if isinstance(loaded, dict):
                    mapping = loaded
                break
            except (OSError, ValueError):
                mapping = {}

    rel = mapping.get(task_id, "pre_states/state_000.json")
    candidates: list[str] = []
    if os.path.isabs(rel):
        candidates.append(rel)
    else:
        basename = os.path.basename(rel)
        candidates.extend(
            [
                os.path.join(base, basename),
                os.path.join(base, rel),
                os.path.join(os.path.dirname(base), rel),
                os.path.join(base, "pre_states", basename),
            ]
        )
    for candidate in candidates:
        if os.path.isfile(candidate):
            return candidate

    for candidate in (
        os.path.join(base, "state_000.json"),
        os.path.join(base, "pre_states", "state_000.json"),
    ):
        if os.path.isfile(candidate):
            return candidate

    if os.path.isdir(base):
        for filename in sorted(os.listdir(base)):
            if filename.endswith(".json"):
                return os.path.join(base, filename)
    return candidates[0] if candidates else os.path.join(base, "state_000.json")


class Env:
    def __init__(self) -> None:
        self._workplace: Workplace | None = None
        self._task_id: str | None = None

    def reset(self, task_id: str) -> None:
        path = _resolve_pre_state_path(task_id)
        with open(path, "r", encoding="utf-8") as handle:
            state = json.load(handle)
        self._workplace = Workplace(state)
        self._task_id = task_id
        return None

    def call(self, tool: str, args: dict | None = None) -> dict:
        if self._workplace is None:
            safe = copy.deepcopy(args) if isinstance(args, dict) else ({} if args is None else args)
            return {
                "tool": tool,
                "args": safe,
                "ok": False,
                "result": None,
                "error": "environment is not initialized; call reset() first",
            }
        if args is None:
            safe_args: Any = {}
        elif isinstance(args, dict):
            safe_args = copy.deepcopy(args)
        else:
            return {
                "tool": tool,
                "args": args,
                "ok": False,
                "result": None,
                "error": "arguments must be a JSON object",
            }
        try:
            result = self._workplace.dispatch(tool, safe_args)
            return {
                "tool": tool,
                "args": safe_args,
                "ok": True,
                "result": result,
                "error": None,
            }
        except ToolError as exc:
            return {
                "tool": tool,
                "args": safe_args,
                "ok": False,
                "result": None,
                "error": str(exc),
            }
        except Exception as exc:
            return {
                "tool": tool,
                "args": safe_args,
                "ok": False,
                "result": None,
                "error": f"internal error: {exc}",
            }

    def state(self) -> dict:
        if self._workplace is None:
            return {}
        return self._workplace.snapshot()
