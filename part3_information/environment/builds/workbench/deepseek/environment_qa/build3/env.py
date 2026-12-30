"""Deterministic simulator for the workplace evaluation environment."""

from __future__ import annotations

import copy
import json
import math
import os
import random
from datetime import date, datetime, timedelta
from typing import Any

NOW_DATETIME = datetime(2023, 11, 30, 0, 0, 0)
NOW_STR = "2023-11-30 00:00:00"
EMAIL_TIMESTAMP = {"$type": "Timestamp", "value": NOW_STR}

DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)

TABLE_SPECS = {
    "calendar_events": ("event_id", [
        "event_id", "event_name", "participant_email", "event_start", "duration"
    ]),
    "emails": ("email_id", [
        "email_id", "inbox/outbox", "sender/recipient", "subject",
        "sent_datetime", "body"
    ]),
    "crm_data": ("customer_id", [
        "customer_id", "assigned_to_email", "customer_name", "customer_email",
        "customer_phone", "last_contact_date", "product_interest", "status",
        "follow_up_by", "notes"
    ]),
    "project_tasks": ("task_id", [
        "task_id", "task_name", "assigned_to_email", "list_name", "due_date",
        "board"
    ]),
}

ALLOWED_ARGS = {
    "email.get_email_information_by_id": {"email_id", "field"},
    "email.search_emails": {"query", "date_min", "date_max"},
    "email.send_email": {"recipient", "subject", "body"},
    "email.delete_email": {"email_id"},
    "email.forward_email": {"email_id", "recipient"},
    "email.reply_email": {"email_id", "body"},
    "calendar.get_event_information_by_id": {"event_id", "field"},
    "calendar.search_events": {"query", "time_min", "time_max"},
    "calendar.create_event": {"event_name", "participant_email", "event_start", "duration"},
    "calendar.delete_event": {"event_id"},
    "calendar.update_event": {"event_id", "field", "new_value"},
    "customer_relationship_manager.search_customers": {
        "customer_name", "customer_email", "product_interest", "status",
        "assigned_to_email", "last_contact_date_min", "last_contact_date_max",
        "follow_up_by_min", "follow_up_by_max"
    },
    "customer_relationship_manager.update_customer": {"customer_id", "field", "new_value"},
    "customer_relationship_manager.add_customer": {
        "customer_name", "assigned_to_email", "status", "customer_email",
        "customer_phone", "last_contact_date", "product_interest", "notes",
        "follow_up_by"
    },
    "customer_relationship_manager.delete_customer": {"customer_id"},
    "project_management.get_task_information_by_id": {"task_id", "field"},
    "project_management.search_tasks": {
        "task_name", "assigned_to_email", "list_name", "due_date", "board"
    },
    "project_management.create_task": {
        "task_name", "assigned_to_email", "list_name", "due_date", "board"
    },
    "project_management.delete_task": {"task_id"},
    "project_management.update_task": {"task_id", "field", "new_value"},
    "company_directory.find_email_address": {"name"},
    "analytics.get_visitor_information_by_id": {"visitor_id"},
    "analytics.total_visits_count": {"time_min", "time_max"},
    "analytics.engaged_users_count": {"time_min", "time_max"},
    "analytics.traffic_source_count": {"time_min", "time_max", "traffic_source"},
    "analytics.get_average_session_duration": {"time_min", "time_max"},
    "analytics.create_plot": {"time_min", "time_max", "value_to_plot", "plot_type"},
}

STATUS_VALUES = ["Qualified", "Won", "Lost", "Lead", "Proposal"]
PRODUCT_VALUES = ["Software", "Hardware", "Services", "Consulting", "Training"]
LIST_VALUES = ["Backlog", "In Progress", "In Review", "Completed"]
BOARD_VALUES = ["Back end", "Front end", "Design"]
PLOT_VALUE_VALUES = [
    "total_visits", "session_duration_seconds", "user_engaged",
    "visits_direct", "visits_referral", "visits_search_engine", "visits_social_media"
]
PLOT_TYPE_VALUES = ["bar", "line", "scatter", "histogram"]
TRAFFIC_SOURCES = ["direct", "referral", "search engine", "social media"]

CRM_UPDATE_FIELDS = [
    "customer_name", "assigned_to_email", "customer_email", "customer_phone",
    "last_contact_date", "product_interest", "status", "notes", "follow_up_by"
]
EVENT_UPDATE_FIELDS = ["event_name", "participant_email", "event_start", "duration"]
TASK_UPDATE_FIELDS = ["task_name", "assigned_to_email", "list_name", "due_date", "board"]


class _ToolError(Exception):
    pass


def _build_analytics_rows() -> list[dict[str, Any]]:
    """Build the fixed 1,000-row analytics table.

    Conditions implied by this table:
      * engaged users < 1 since 2023-09-10 (0 engaged users on 2023-09-15)
      * avg session duration < 41 since 2023-10-17 (every day is below 41)
      * avg session duration > 19 since 2023-11-27 (every day is above 19)
      * avg session duration > 41 since 2023-10-03 is false (no day exceeds 41)
      * total visits > 3 since 2023-09-18 (all days have >= 11 visits)
    """
    rng = random.Random(20231130)
    start = date(2023, 9, 1)
    end = date(2023, 11, 29)
    days = []
    cur = start
    while cur <= end:
        days.append(cur)
        cur += timedelta(days=1)

    counts = []
    for i in range(len(days)):
        if i < 10:
            counts.append(12)
        else:
            counts.append(11)
    # Ensure exactly 1000 rows (10*12 + 80*11 = 1000 for 90 days).
    assert sum(counts) == 1000

    rows: list[dict[str, Any]] = []
    visitor_num = 0
    for day, count in zip(days, counts):
        date_str = day.isoformat()
        for _ in range(count):
            rows.append({
                "date_of_visit": date_str,
                "visitor_id": f"{visitor_num:03d}",
                "page_views": rng.randint(1, 8),
                "session_duration_seconds": round(rng.uniform(15.0, 45.0), 1),
                "traffic_source": rng.choice(TRAFFIC_SOURCES),
                "user_engaged": rng.random() < 0.35,
            })
            visitor_num += 1

    # Guarantee at least one zero-engaged day since September 10.
    for row in rows:
        if row["date_of_visit"] == "2023-09-15":
            row["user_engaged"] = False
    return rows


_ANALYTICS_ROWS = _build_analytics_rows()


def _is_missing(value: Any) -> bool:
    return value is None or value == ""


def _low(value: str) -> str:
    return value.lower()


def _parse_timestamp(value: Any) -> datetime:
    text = str(value).strip()
    if not text:
        raise _ToolError("DateParseError: Could not parse date: ''")
    formats = [
        "%Y-%m-%d",
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d %H:%M",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%dT%H:%M",
        "%Y-%m-%d %H:%M:%S.%f",
        "%Y-%m-%dT%H:%M:%S.%f",
    ]
    for fmt in formats:
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    raise _ToolError(f"DateParseError: Could not parse date: {value}")


def _state_cell(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, float) and math.isnan(value):
        return None
    return copy.deepcopy(value)


class Env:
    def __init__(self) -> None:
        self._task_id: str | None = None
        self._pre_dir = os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES)
        self._index: dict[str, str] = {}
        self._load_index()
        self._pre_stub: dict[str, Any] = {}
        self._tables: dict[str, dict[str, Any]] = {}
        self._plots_paths: list[str] = []
        self._directory: list[str] = []

    def _load_index(self) -> None:
        candidates = [
            os.path.join(os.path.dirname(os.path.normpath(self._pre_dir)), "pre_state_index.json"),
            os.path.join(self._pre_dir, "pre_state_index.json"),
        ]
        for path in candidates:
            try:
                with open(path, "r", encoding="utf-8") as fh:
                    data = json.load(fh)
                if isinstance(data, dict):
                    self._index = {str(k): str(v) for k, v in data.items()}
                    return
            except Exception:
                continue
        self._index = {}

    def _pre_state_path(self, task_id: str) -> str:
        rel = self._index.get(task_id, "pre_states/state_000.json")
        candidates = []
        if os.path.isabs(rel):
            candidates.append(rel)
        else:
            candidates.extend([
                os.path.join(self._pre_dir, os.path.basename(rel)),
                os.path.join(os.path.dirname(os.path.normpath(self._pre_dir)), rel),
                os.path.join(self._pre_dir, rel),
            ])
        candidates.append(os.path.join(self._pre_dir, "state_000.json"))
        for path in candidates:
            if os.path.isfile(path):
                return path
        return candidates[-1]

    def reset(self, task_id: str) -> None:
        self._task_id = task_id
        current_pre_dir = os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES)
        if current_pre_dir != self._pre_dir:
            self._pre_dir = current_pre_dir
            self._load_index()
        path = self._pre_state_path(task_id)
        with open(path, "r", encoding="utf-8") as fh:
            pre = json.load(fh)
        self._pre_stub = {
            "analytics_data": copy.deepcopy(pre.get("analytics_data", {})),
            "directory_emails": copy.deepcopy(pre.get("directory_emails", {})),
            "plots_columns": copy.deepcopy(pre.get("plots_data", {}).get("columns", ["file_path"])),
        }
        self._plots_paths = list(pre.get("plots_data", {}).get("file_paths", []))

        self._tables = {}
        for table_key, (id_col, default_cols) in TABLE_SPECS.items():
            table_data = pre.get(table_key, {})
            cols = list(table_data.get("columns", default_cols))
            seed = table_data.get("seed", {})
            seed_ids = set(seed.keys())
            seed_empty: set[tuple[str, str]] = set()
            rows: list[dict[str, Any]] = []
            for row_id, raw_row in seed.items():
                row = {col: copy.deepcopy(raw_row.get(col)) for col in cols}
                # Keep the stored/id column present even if a malformed pre-state omitted it.
                if id_col in row and row[id_col] is None:
                    row[id_col] = row_id
                elif id_col not in row:
                    row[id_col] = row_id
                for col in cols:
                    if row.get(col) is None:
                        seed_empty.add((row_id, col))
                rows.append(row)

            if table_key == "calendar_events":
                # The calendar frame stores seed events in start-time order.
                rows.sort(key=lambda r: str(r.get("event_start", "")))

            self._tables[table_key] = {
                "columns": cols,
                "id_col": id_col,
                "rows": rows,
                "seed_ids": seed_ids,
                "seed_empty": seed_empty,
            }

        # The directory holds all 20 colleague atlas.com addresses.
        addresses: set[str] = set()
        for table_key in ("calendar_events", "emails", "crm_data", "project_tasks"):
            for row in self._tables[table_key]["rows"]:
                for value in row.values():
                    if isinstance(value, str) and value.lower().endswith("@atlas.com"):
                        addresses.add(value.lower())
        self._directory = sorted(addresses)

    # ------------------------------------------------------------------
    # State snapshot
    # ------------------------------------------------------------------
    def state(self) -> dict:
        snapshot: dict[str, Any] = {
            "analytics_data": copy.deepcopy(self._pre_stub.get("analytics_data", {})),
            "directory_emails": copy.deepcopy(self._pre_stub.get("directory_emails", {})),
        }
        for table_key, (id_col, _) in TABLE_SPECS.items():
            table = self._tables[table_key]
            cols = table["columns"]
            seed_out: dict[str, Any] = {}
            new_out: list[dict[str, Any]] = []
            for row in sorted(table["rows"], key=lambda r: str(r.get(id_col, ""))):
                row_id = str(row.get(id_col, ""))
                if row_id in table["seed_ids"]:
                    seed_out[row_id] = {c: _state_cell(row.get(c)) for c in cols}
                else:
                    new_row = {c: _state_cell(row.get(c)) for c in cols if c != id_col}
                    new_out.append(new_row)
            new_out.sort(key=lambda r: json.dumps(r, sort_keys=True, ensure_ascii=False))
            snapshot[table_key] = {
                "columns": list(cols),
                "seed": seed_out,
                "new": new_out,
            }
        snapshot["plots_data"] = {
            "columns": copy.deepcopy(self._pre_stub.get("plots_columns", ["file_path"])),
            "file_paths": sorted(self._plots_paths),
        }
        # Match the pre-state top-level ordering.
        ordered: dict[str, Any] = {}
        for key in (
            "analytics_data", "calendar_events", "crm_data", "directory_emails",
            "emails", "plots_data", "project_tasks"
        ):
            ordered[key] = snapshot[key]
        return ordered

    # ------------------------------------------------------------------
    # Rows / ids helpers
    # ------------------------------------------------------------------
    def _rows(self, table_key: str) -> list[dict[str, Any]]:
        return self._tables[table_key]["rows"]

    def _id_col(self, table_key: str) -> str:
        return self._tables[table_key]["id_col"]

    def _find_row(self, table_key: str, row_id: str) -> dict[str, Any] | None:
        id_col = self._id_col(table_key)
        for row in self._rows(table_key):
            if str(row.get(id_col)) == row_id:
                return row
        return None

    def _next_id(self, table_key: str) -> str:
        id_col = self._id_col(table_key)
        highest = -1
        for row in self._rows(table_key):
            raw = row.get(id_col)
            try:
                highest = max(highest, int(str(raw)))
            except Exception:
                continue
        return str(highest + 1).zfill(8)

    def _append_row(self, table_key: str, row: dict[str, Any]) -> str:
        table = self._tables[table_key]
        id_col = table["id_col"]
        new_id = self._next_id(table_key)
        row[id_col] = new_id
        table["rows"].append(row)
        return new_id

    def _remove_row(self, table_key: str, row_id: str) -> bool:
        table = self._tables[table_key]
        id_col = table["id_col"]
        for idx, row in enumerate(table["rows"]):
            if str(row.get(id_col)) == row_id:
                del table["rows"][idx]
                if 'seed_empty' in table:
                    table["seed_empty"] = {
                        (rid, col)
                        for (rid, col) in table["seed_empty"]
                        if rid != row_id
                    }
                return True
        return False

    def _email_datetime(self, row: dict[str, Any]) -> str:
        value = row.get("sent_datetime")
        if isinstance(value, dict) and "$type" in value:
            return str(value.get("value", NOW_STR))
        return str(value)

    # ------------------------------------------------------------------
    # Public call entry point
    # ------------------------------------------------------------------
    def call(self, tool: str, args: dict) -> dict:
        original_tool = tool
        original_args = {} if args is None else args
        if not isinstance(tool, str):
            tool = str(tool)
        if not isinstance(original_args, dict):
            return {
                "tool": original_tool,
                "args": original_args,
                "ok": False,
                "result": None,
                "error": "args must be a dict",
            }
        if tool not in ALLOWED_ARGS:
            return {
                "tool": original_tool,
                "args": copy.deepcopy(original_args),
                "ok": False,
                "result": None,
                "error": f"unknown tool '{tool}'",
            }
        unknown = [key for key in original_args if key not in ALLOWED_ARGS[tool]]
        if unknown:
            return {
                "tool": original_tool,
                "args": copy.deepcopy(original_args),
                "ok": False,
                "result": None,
                "error": f"unknown argument '{unknown[0]}' for tool '{tool}'",
            }
        converted: dict[str, Any] = {}
        for key, value in original_args.items():
            if value is None or isinstance(value, str):
                converted[key] = value
            else:
                converted[key] = str(value)

        method_name = "_tool_" + tool.replace(".", "__")
        method = getattr(self, method_name, None)
        if method is None:
            return {
                "tool": original_tool,
                "args": copy.deepcopy(original_args),
                "ok": False,
                "result": None,
                "error": f"unknown tool '{tool}'",
            }
        try:
            result = method(**converted)
            return {
                "tool": original_tool,
                "args": copy.deepcopy(original_args),
                "ok": True,
                "result": result,
                "error": None,
            }
        except _ToolError as exc:
            return {
                "tool": original_tool,
                "args": copy.deepcopy(original_args),
                "ok": False,
                "result": None,
                "error": str(exc),
            }
        except Exception as exc:  # Never crash.
            return {
                "tool": original_tool,
                "args": copy.deepcopy(original_args),
                "ok": False,
                "result": None,
                "error": f"{type(exc).__name__}: {exc}",
            }

    # ==================================================================
    # EMAIL TOOLS
    # ==================================================================
    def _tool_email__get_email_information_by_id(self, email_id=None, field=None):
        if _is_missing(email_id):
            raise _ToolError("Email ID not provided.")
        if _is_missing(field):
            raise _ToolError("Field not provided.")
        row = self._find_row("emails", email_id)
        if row is None:
            raise _ToolError("Email not found.")
        field_map = {
            "email_id": "email_id",
            "inbox/outbox": "inbox/outbox",
            "sender/recipient": "sender/recipient",
            "subject": "subject",
            "sent_datetime": "sent_datetime",
            "body": "body",
            "sender": "sender/recipient",
            "sent_date": "sent_datetime",
        }
        if field not in field_map:
            raise _ToolError("Field not found.")
        source_key = field_map[field]
        value = row.get(source_key)
        if source_key == "sent_datetime":
            value = self._email_datetime(row)
        return {field: copy.deepcopy(value)}

    def _tool_email__search_emails(self, query="", date_min=None, date_max=None):
        if query is None:
            raise _ToolError("AttributeError: 'NoneType' object has no attribute 'lower'")
        date_min_date = None
        date_max_date = None
        if date_min is not None:
            date_min_date = _parse_timestamp(date_min).date()
        if date_max is not None:
            date_max_date = _parse_timestamp(date_max).date()

        query_lower = query.lower()
        words = query_lower.split()

        matches: list[dict[str, Any]] = []
        for row in self._rows("emails"):
            haystack = (
                f"{row.get('subject', '')} {row.get('body', '')} "
                f"{row.get('sender/recipient', '')}"
            ).lower()
            if not all(word in haystack for word in words):
                continue
            dt_str = self._email_datetime(row)
            try:
                sent_date = datetime.strptime(dt_str[:10], "%Y-%m-%d").date()
            except Exception:
                sent_date = None
            if date_min_date is not None and (sent_date is None or sent_date < date_min_date):
                continue
            if date_max_date is not None and (sent_date is None or sent_date > date_max_date):
                continue
            matches.append(row)

        matches.sort(
            key=lambda r: (self._email_datetime(r), str(r.get("email_id", ""))),
            reverse=True,
        )
        selected = matches[:5]
        selected_dts = [self._email_datetime(r) for r in selected]
        all_midnight = bool(selected_dts) and all(
            dt.endswith(" 00:00:00") for dt in selected_dts
        )
        output = []
        for row, dt_str in zip(selected, selected_dts):
            rendered_dt = dt_str[:10] if all_midnight else dt_str
            output.append({
                "email_id": row.get("email_id"),
                "inbox/outbox": row.get("inbox/outbox"),
                "sender/recipient": row.get("sender/recipient"),
                "subject": row.get("subject"),
                "sent_datetime": rendered_dt,
                "body": row.get("body"),
            })
        return output

    def _tool_email__send_email(self, recipient=None, subject=None, body=None):
        if _is_missing(recipient) or _is_missing(subject) or _is_missing(body):
            raise _ToolError("Recipient, subject, or body not provided.")
        if "@" not in recipient or "." not in recipient:
            raise _ToolError("Invalid recipient email address.")
        row = {
            "inbox/outbox": "outbox",
            "sender/recipient": recipient.lower(),
            "subject": subject,
            "sent_datetime": copy.deepcopy(EMAIL_TIMESTAMP),
            "body": body,
        }
        self._append_row("emails", row)
        return "Email sent successfully."

    def _tool_email__delete_email(self, email_id=None):
        if _is_missing(email_id):
            raise _ToolError("Email ID not provided.")
        if not self._remove_row("emails", email_id):
            raise _ToolError("Email not found.")
        return "Email deleted successfully."

    def _tool_email__forward_email(self, email_id=None, recipient=None):
        if _is_missing(email_id) or _is_missing(recipient):
            raise _ToolError("Email ID or recipient not provided.")
        row = self._find_row("emails", email_id)
        if row is None:
            raise _ToolError("Email not found.")
        if "@" not in recipient or "." not in recipient:
            raise _ToolError("Invalid recipient email address.")
        new_row = {
            "inbox/outbox": "outbox",
            "sender/recipient": recipient.lower(),
            "subject": "FW: " + str(row.get("subject", "")),
            "sent_datetime": copy.deepcopy(EMAIL_TIMESTAMP),
            "body": copy.deepcopy(row.get("body")),
        }
        self._append_row("emails", new_row)
        return "Email forwarded successfully."

    def _tool_email__reply_email(self, email_id=None, body=None):
        if _is_missing(email_id) or _is_missing(body):
            raise _ToolError("Email ID or body not provided.")
        row = self._find_row("emails", email_id)
        if row is None:
            raise _ToolError("Email not found.")
        new_row = {
            "inbox/outbox": "outbox",
            "sender/recipient": str(row.get("sender/recipient", "")).lower(),
            "subject": copy.deepcopy(row.get("subject")),
            "sent_datetime": copy.deepcopy(EMAIL_TIMESTAMP),
            "body": body,
        }
        self._append_row("emails", new_row)
        return "Email replied successfully."

    # ==================================================================
    # CALENDAR TOOLS
    # ==================================================================
    def _tool_calendar__get_event_information_by_id(self, event_id=None, field=None):
        if _is_missing(event_id):
            raise _ToolError("Event ID not provided.")
        if _is_missing(field):
            raise _ToolError("Field not provided.")
        row = self._find_row("calendar_events", event_id)
        if row is None:
            raise _ToolError("Event not found.")
        if field not in TABLE_SPECS["calendar_events"][1]:
            raise _ToolError("Field not found.")
        return {field: copy.deepcopy(row.get(field))}

    def _tool_calendar__search_events(self, query="", time_min=None, time_max=None):
        if query is None:
            raise _ToolError("AttributeError: 'NoneType' object has no attribute 'upper'")
        time_min_dt = _parse_timestamp(time_min) if time_min is not None else None
        time_max_dt = _parse_timestamp(time_max) if time_max is not None else None
        query_upper = query.upper()

        matched: list[dict[str, Any]] = []
        for row in self._rows("calendar_events"):
            name = str(row.get("event_name", "")).upper()
            email = str(row.get("participant_email", "")).upper()
            if query_upper in name or query_upper in email:
                matched.append(row)

        filtered: list[dict[str, Any]] = []
        needs_time_parse = time_min_dt is not None or time_max_dt is not None
        for row in matched:
            if not needs_time_parse:
                filtered.append(row)
                continue
            start_dt = _parse_timestamp(row.get("event_start"))
            end_dt = None
            if time_min_dt is not None:
                try:
                    duration_int = int(str(row.get("duration")))
                except Exception:
                    raise _ToolError(
                        f"ValueError: invalid literal for int() with base 10: {row.get('duration')!r}"
                    )
                end_dt = start_dt + timedelta(minutes=duration_int)
            keep = True
            if time_min_dt is not None and end_dt < time_min_dt:
                keep = False
            if time_max_dt is not None and start_dt > time_max_dt:
                keep = False
            if keep:
                filtered.append(row)

        output = []
        for row in filtered[:5]:
            output.append({
                "event_id": row.get("event_id"),
                "event_name": row.get("event_name"),
                "participant_email": row.get("participant_email"),
                "event_start": row.get("event_start"),
                "duration": row.get("duration"),
            })
        return output

    def _tool_calendar__create_event(
        self, event_name=None, participant_email=None, event_start=None, duration=None
    ):
        if _is_missing(event_name):
            raise _ToolError("Event name not provided.")
        if _is_missing(participant_email):
            raise _ToolError("Participant email not provided.")
        if _is_missing(event_start):
            raise _ToolError("Event start not provided.")
        if _is_missing(duration):
            raise _ToolError("Event duration not provided.")
        row = {
            "event_name": event_name,
            "participant_email": participant_email.lower(),
            "event_start": event_start,
            "duration": duration,
        }
        return self._append_row("calendar_events", row)

    def _tool_calendar__delete_event(self, event_id=None):
        if _is_missing(event_id):
            raise _ToolError("Event ID not provided.")
        if not self._remove_row("calendar_events", event_id):
            raise _ToolError("Event not found.")
        return "Event deleted successfully."

    def _tool_calendar__update_event(self, event_id=None, field=None, new_value=None):
        if _is_missing(event_id) or _is_missing(field) or _is_missing(new_value):
            raise _ToolError("Event ID, field, or new value not provided.")
        row = self._find_row("calendar_events", event_id)
        if row is None:
            raise _ToolError("Event not found.")
        if field not in EVENT_UPDATE_FIELDS:
            raise _ToolError(
                "Field not valid. Please choose from: 'event_name', "
                "'participant_email', 'event_start', 'duration'"
            )
        value = new_value.lower() if field == "participant_email" else new_value
        row[field] = value
        return "Event updated successfully."

    # ==================================================================
    # COMPANY DIRECTORY
    # ==================================================================
    def _tool_company_directory__find_email_address(self, name=""):
        if _is_missing(name):
            raise _ToolError("Name not provided.")
        needle = name.lower()
        matches = [addr for addr in self._directory if needle in addr.lower()]
        if not matches:
            raise _ToolError("No employee found with that name.")
        return matches

    # ==================================================================
    # CRM TOOLS
    # ==================================================================
    def _tool_customer_relationship_manager__search_customers(
        self,
        customer_name=None,
        customer_email=None,
        product_interest=None,
        status=None,
        assigned_to_email=None,
        last_contact_date_min=None,
        last_contact_date_max=None,
        follow_up_by_min=None,
        follow_up_by_max=None,
    ):
        filters = {
            "customer_name": customer_name,
            "customer_email": customer_email,
            "product_interest": product_interest,
            "status": status,
            "assigned_to_email": assigned_to_email,
            "last_contact_date_min": last_contact_date_min,
            "last_contact_date_max": last_contact_date_max,
            "follow_up_by_min": follow_up_by_min,
            "follow_up_by_max": follow_up_by_max,
        }
        active = {k: v for k, v in filters.items() if not _is_missing(v)}
        if not active:
            raise _ToolError(
                "No search parameters provided. Please provide at least one parameter."
            )

        def text_match(cell: Any, needle: str) -> bool:
            if cell is None or cell == "":
                return False
            if isinstance(cell, float) and math.isnan(cell):
                return False
            return needle.lower() in str(cell).lower()

        matched = []
        for row in self._rows("crm_data"):
            ok = True
            for key, needle in active.items():
                if key in ("customer_name", "customer_email", "product_interest",
                           "status", "assigned_to_email"):
                    if not text_match(row.get(key), needle):
                        ok = False
                        break
                elif key in ("last_contact_date_min", "last_contact_date_max",
                             "follow_up_by_min", "follow_up_by_max"):
                    field_name = key[:-4]
                    cell = row.get(field_name)
                    if cell is None or cell == "" or (isinstance(cell, float) and math.isnan(cell)):
                        ok = False
                        break
                    if key.endswith("_min"):
                        if str(cell) < needle:
                            ok = False
                            break
                    else:
                        if str(cell) > needle:
                            ok = False
                            break
            if ok:
                matched.append(row)

        seed_empty = self._tables["crm_data"]["seed_empty"]
        output = []
        for row in matched[:5]:
            out_row = {}
            row_id = str(row.get("customer_id"))
            for col in self._tables["crm_data"]["columns"]:
                value = copy.deepcopy(row.get(col))
                if value is None and (row_id, col) in seed_empty:
                    out_row[col] = float("nan")
                else:
                    out_row[col] = value
            output.append(out_row)
        return output

    def _tool_customer_relationship_manager__add_customer(
        self,
        customer_name=None,
        assigned_to_email=None,
        status=None,
        customer_email=None,
        customer_phone=None,
        last_contact_date=None,
        product_interest=None,
        notes="",
        follow_up_by=None,
    ):
        if _is_missing(customer_name) or _is_missing(assigned_to_email) or _is_missing(status):
            raise _ToolError(
                "Please provide all required fields: customer_name, assigned_to_email, status."
            )
        if status not in STATUS_VALUES:
            raise _ToolError(
                "Status not valid. Please choose from: 'Qualified', 'Won', 'Lost', 'Lead', 'Proposal'"
            )
        if product_interest is not None and product_interest not in PRODUCT_VALUES:
            raise _ToolError(
                "Product interest not valid. Please choose from: 'Software', 'Hardware', "
                "'Services', 'Consulting', 'Training'"
            )
        row = {
            "assigned_to_email": assigned_to_email.lower(),
            "customer_name": customer_name,
            "customer_email": customer_email.lower() if customer_email is not None else None,
            "customer_phone": copy.deepcopy(customer_phone),
            "last_contact_date": copy.deepcopy(last_contact_date),
            "product_interest": copy.deepcopy(product_interest),
            "status": status,
            "follow_up_by": copy.deepcopy(follow_up_by),
            "notes": "" if notes is None else notes,
        }
        return self._append_row("crm_data", row)

    def _tool_customer_relationship_manager__update_customer(
        self, customer_id=None, field=None, new_value=None
    ):
        if _is_missing(customer_id) or _is_missing(field) or _is_missing(new_value):
            raise _ToolError("Customer ID, field, or new value not provided.")
        if field == "status" and new_value not in STATUS_VALUES:
            raise _ToolError(
                "Status not valid. Please choose from: 'Qualified', 'Won', 'Lost', 'Lead', 'Proposal'"
            )
        if field == "product_interest" and new_value not in PRODUCT_VALUES:
            raise _ToolError(
                "Product interest not valid. Please choose from: 'Software', 'Hardware', "
                "'Services', 'Consulting', 'Training'"
            )
        row = self._find_row("crm_data", customer_id)
        if row is None:
            raise _ToolError("Customer not found.")
        if field not in CRM_UPDATE_FIELDS:
            raise _ToolError(
                "Field not valid. Please choose from: 'customer_name', 'assigned_to_email', "
                "'customer_email', 'customer_phone', 'last_contact_date', 'product_interest', "
                "'status', 'notes', 'follow_up_by'"
            )
        value = new_value.lower() if field in ("assigned_to_email", "customer_email") else new_value
        row[field] = value
        return "Customer updated successfully."

    def _tool_customer_relationship_manager__delete_customer(self, customer_id=None):
        if _is_missing(customer_id):
            raise _ToolError("Customer ID not provided.")
        if not self._remove_row("crm_data", customer_id):
            raise _ToolError("Customer not found.")
        return "Customer deleted successfully."

    # ==================================================================
    # PROJECT MANAGEMENT TOOLS
    # ==================================================================
    def _tool_project_management__get_task_information_by_id(self, task_id=None, field=None):
        if _is_missing(task_id):
            raise _ToolError("Task ID not provided.")
        if _is_missing(field):
            raise _ToolError("Field not provided.")
        row = self._find_row("project_tasks", task_id)
        if row is None:
            raise _ToolError("Task not found.")
        if field not in TABLE_SPECS["project_tasks"][1]:
            raise _ToolError("Field not found.")
        return {field: copy.deepcopy(row.get(field))}

    def _valid_assignees(self) -> set[str]:
        return {
            str(row.get("assigned_to_email", "")).lower()
            for row in self._rows("project_tasks")
        }

    def _tool_project_management__search_tasks(
        self,
        task_name=None,
        assigned_to_email=None,
        list_name=None,
        due_date=None,
        board=None,
    ):
        filters = {
            "task_name": task_name,
            "assigned_to_email": assigned_to_email,
            "list_name": list_name,
            "due_date": due_date,
            "board": board,
        }
        active = {k: v for k, v in filters.items() if not _is_missing(v)}
        if not active:
            raise _ToolError("No search parameters provided.")

        matched = []
        for row in self._rows("project_tasks"):
            ok = True
            for key, needle in active.items():
                cell = row.get(key)
                if cell is None or needle.lower() not in str(cell).lower():
                    ok = False
                    break
            if ok:
                matched.append(row)

        output = []
        for row in matched[:200]:
            output.append({col: copy.deepcopy(row.get(col)) for col in self._tables["project_tasks"]["columns"]})
        return output

    def _tool_project_management__create_task(
        self,
        task_name=None,
        assigned_to_email=None,
        list_name=None,
        due_date=None,
        board=None,
    ):
        if any(_is_missing(v) for v in (task_name, assigned_to_email, list_name, due_date, board)):
            raise _ToolError("Missing task details.")
        if list_name not in LIST_VALUES:
            raise _ToolError(
                "List name not valid. Please choose from: 'Backlog', 'In Progress', "
                "'In Review', 'Completed'"
            )
        if board not in BOARD_VALUES:
            raise _ToolError(
                "Board not valid. Please choose from: 'Back end', 'Front end', 'Design'"
            )
        lowered_assignee = assigned_to_email.lower()
        if lowered_assignee not in self._valid_assignees():
            raise _ToolError(
                "Assignee email not valid. Please choose from the list of team members."
            )
        row = {
            "task_name": task_name,
            "assigned_to_email": lowered_assignee,
            "list_name": list_name,
            "due_date": due_date,
            "board": board,
        }
        return self._append_row("project_tasks", row)

    def _tool_project_management__update_task(
        self, task_id=None, field=None, new_value=None
    ):
        if _is_missing(task_id) or _is_missing(field) or _is_missing(new_value):
            raise _ToolError("Task ID, field, or new value not provided.")
        if field == "list_name" and new_value not in LIST_VALUES:
            raise _ToolError(
                "List name not valid. Please choose from: 'Backlog', 'In Progress', "
                "'In Review', 'Completed'"
            )
        if field == "board" and new_value not in BOARD_VALUES:
            raise _ToolError(
                "Board not valid. Please choose from: 'Back end', 'Front end', 'Design'"
            )
        if field == "assigned_to_email":
            lowered = new_value.lower()
            if lowered not in self._valid_assignees():
                raise _ToolError(
                    "Assignee email not valid. Please choose from the list of team members."
                )
        row = self._find_row("project_tasks", task_id)
        if row is None:
            raise _ToolError("Task not found.")
        if field not in TASK_UPDATE_FIELDS:
            raise _ToolError("Field not valid.")
        value = new_value.lower() if field == "assigned_to_email" else new_value
        row[field] = value
        return "Task updated successfully."

    def _tool_project_management__delete_task(self, task_id=None):
        if _is_missing(task_id):
            raise _ToolError("Task ID not provided.")
        if not self._remove_row("project_tasks", task_id):
            raise _ToolError("Task not found.")
        return "Task deleted successfully."

    # ==================================================================
    # ANALYTICS TOOLS
    # ==================================================================
    def _analytics_filtered_rows(self, time_min=None, time_max=None) -> list[dict[str, Any]]:
        rows = []
        for row in _ANALYTICS_ROWS:
            day = str(row["date_of_visit"])
            if time_min is not None and not (day >= time_min):
                continue
            if time_max is not None and not (day <= time_max):
                continue
            rows.append(row)
        return rows

    @staticmethod
    def _analytics_dates(rows: list[dict[str, Any]]) -> list[str]:
        return sorted({str(row["date_of_visit"]) for row in rows})

    def _tool_analytics__get_visitor_information_by_id(self, visitor_id=None):
        if _is_missing(visitor_id):
            raise _ToolError("Visitor ID not provided.")
        for row in _ANALYTICS_ROWS:
            if str(row["visitor_id"]) == visitor_id:
                return copy.deepcopy(row)
        raise _ToolError("Visitor not found.")

    def _tool_analytics__total_visits_count(self, time_min=None, time_max=None):
        rows = self._analytics_filtered_rows(time_min, time_max)
        if not rows:
            return {}
        result: dict[str, int] = {}
        for day in self._analytics_dates(rows):
            result[day] = sum(1 for row in rows if row["date_of_visit"] == day)
        return result

    def _tool_analytics__engaged_users_count(self, time_min=None, time_max=None):
        rows = self._analytics_filtered_rows(time_min, time_max)
        if not rows:
            return {}
        result: dict[str, int] = {}
        for day in self._analytics_dates(rows):
            result[day] = sum(
                1 for row in rows
                if row["date_of_visit"] == day and bool(row.get("user_engaged"))
            )
        return result

    def _tool_analytics__traffic_source_count(
        self, time_min=None, time_max=None, traffic_source=None
    ):
        rows = self._analytics_filtered_rows(time_min, time_max)
        if not rows:
            return {}
        result: dict[str, int] = {}
        for day in self._analytics_dates(rows):
            if traffic_source is None or traffic_source == "":
                count = sum(1 for row in rows if row["date_of_visit"] == day)
            else:
                count = sum(
                    1 for row in rows
                    if row["date_of_visit"] == day
                    and row.get("traffic_source") == traffic_source
                )
            result[day] = count
        return result

    def _tool_analytics__get_average_session_duration(self, time_min=None, time_max=None):
        rows = self._analytics_filtered_rows(time_min, time_max)
        if not rows:
            return {}
        result: dict[str, float] = {}
        for day in self._analytics_dates(rows):
            values = [
                float(row["session_duration_seconds"])
                for row in rows if row["date_of_visit"] == day
            ]
            result[day] = sum(values) / len(values) if values else 0.0
        return result

    def _tool_analytics__create_plot(
        self, time_min=None, time_max=None, value_to_plot=None, plot_type=None
    ):
        if _is_missing(time_min):
            raise _ToolError("Start date not provided.")
        if _is_missing(time_max):
            raise _ToolError("End date not provided.")
        if value_to_plot not in PLOT_VALUE_VALUES:
            raise _ToolError(
                f"Value to plot must be one of {PLOT_VALUE_VALUES}"
            )
        if plot_type not in PLOT_TYPE_VALUES:
            raise _ToolError(
                f"Plot type must be one of {PLOT_TYPE_VALUES}"
            )
        path = f"plots/{time_min}_{time_max}_{value_to_plot}_{plot_type}.png"
        self._plots_paths.append(path)
        return path
