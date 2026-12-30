"""Deterministic tool simulator for the workplace evaluation environment."""

from __future__ import annotations

import copy
import datetime as _dt
import json
import os
import re
from pathlib import Path


DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)

NOW_STR = "2023-11-30 00:00:00"
_NOW = _dt.datetime(2023, 11, 30, 0, 0, 0)

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
DATETIME_RE = re.compile(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+$")

CRM_STATUSES = ("Qualified", "Won", "Lost", "Lead", "Proposal")
PRODUCT_INTERESTS = ("Software", "Hardware", "Services", "Consulting", "Training")
PROJECT_LISTS = ("Backlog", "In Progress", "In Review", "Completed")
PROJECT_BOARDS = ("Back end", "Front end", "Design")
TRAFFIC_SOURCES = ("direct", "referral", "search engine", "social media")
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

# The 20 employees represented in the company directory. The pre-state stores
# only metadata for the directory, but the same 20 addresses are present across
# the other workplace tables.
BASE_DIRECTORY = (
    ("Aisha Chen", "aisha.chen@atlas.com"),
    ("Akira Sato", "akira.sato@atlas.com"),
    ("Amir Ali", "amir.ali@atlas.com"),
    ("Anaya Patel", "anaya.patel@atlas.com"),
    ("Carlos Rodriguez", "carlos.rodriguez@atlas.com"),
    ("Chenwei Zhang", "chenwei.zhang@atlas.com"),
    ("Dmitri Ivanov", "dmitri.ivanov@atlas.com"),
    ("Fatima Khan", "fatima.khan@atlas.com"),
    ("Jinsoo Kim", "jinsoo.kim@atlas.com"),
    ("Kofi Mensah", "kofi.mensah@atlas.com"),
    ("Leila Azizi", "leila.azizi@atlas.com"),
    ("Lena Schmidt", "lena.schmidt@atlas.com"),
    ("Luis Ortiz", "luis.ortiz@atlas.com"),
    ("Nadia Moreau", "nadia.moreau@atlas.com"),
    ("Nia Johnson", "nia.johnson@atlas.com"),
    ("Olga Petrova", "olga.petrova@atlas.com"),
    ("Raj Patel", "raj.patel@atlas.com"),
    ("Santiago Martinez", "santiago.martinez@atlas.com"),
    ("Sofia Santos", "sofia.santos@atlas.com"),
    ("Yuki Tanaka", "yuki.tanaka@atlas.com"),
)


def _build_analytics_rows():
    """Build a deterministic 1000-row analytics dataset.

    The pre-state intentionally contains only row count and fingerprint for the
    analytics table. This synthetic dataset is consistent with the aggregate
    facts used by the tasks: visits per day are 6..21, there is at least one day
    with zero engaged users since Sep 10, average session duration is below 41
    on most days, peaks at 41.86 on Nov 16, and is above 19 on Nov 27-29.
    """

    start_date = _dt.date(2023, 9, 1)
    days = [start_date + _dt.timedelta(days=offset) for offset in range(90)]

    # 90 daily counts summing to exactly 1000, all between 6 and 21.
    counts = []
    remaining = 0
    for index in range(90):
        if index % 9 == 0:
            counts.append(6)
        elif index % 9 == 4:
            counts.append(21)
        else:
            counts.append(11 if remaining < 30 else 10)
            remaining += 1

    overrides = {
        "2023-10-17": 15.3,
        "2023-11-16": 41.86,
        "2023-11-27": 22.3,
        "2023-11-28": 20.3,
        "2023-11-29": 20.5,
    }
    sources = ("search engine", "direct", "referral", "social media")

    rows = []
    global_index = 0
    for day_index, (day, count) in enumerate(zip(days, counts)):
        day_str = day.isoformat()
        if day_str in overrides:
            average_duration = overrides[day_str]
        else:
            average_duration = round(15.0 + ((day_index * 7) % 17) * 0.8, 2)

        for _ in range(count):
            visitor_id = f"{global_index:03d}"
            if day_str == "2023-09-12":
                engaged = False
            else:
                engaged = (global_index % 3) != 0
            rows.append(
                {
                    "date_of_visit": day_str,
                    "visitor_id": visitor_id,
                    "page_views": 1 + (global_index % 5),
                    "session_duration_seconds": average_duration,
                    "traffic_source": sources[global_index % len(sources)],
                    "user_engaged": engaged,
                }
            )
            global_index += 1
    return rows


_ANALYTICS_ROWS = _build_analytics_rows()


class ToolError(Exception):
    """Raised for a bad tool call; converted into an ok=False trace entry."""


def _ok(tool, args, result):
    return {
        "tool": tool,
        "args": args,
        "ok": True,
        "result": result,
        "error": None,
    }


def _fail(tool, args, message):
    return {
        "tool": tool,
        "args": args,
        "ok": False,
        "result": None,
        "error": str(message),
    }


def _id_str(value, width=8):
    text = str(value)
    if text.isdigit():
        return text.zfill(width)
    return text


def _canonical_enum(value, allowed, label):
    text = str(value).strip()
    for item in allowed:
        if text.casefold() == item.casefold():
            return item
    raise ToolError(
        f"invalid {label} {value!r}; expected one of: {', '.join(allowed)}"
    )


def _validate_date(value, label):
    text = str(value).strip()
    if not DATE_RE.match(text):
        raise ToolError(f"{label} must use format YYYY-MM-DD")
    try:
        _dt.datetime.strptime(text, "%Y-%m-%d")
    except ValueError as exc:
        raise ToolError(f"invalid {label}: {value!r}") from exc
    return text


def _validate_datetime(value, label):
    text = str(value).strip()
    if not DATETIME_RE.match(text):
        raise ToolError(f"{label} must use format YYYY-MM-DD HH:MM:SS")
    try:
        _dt.datetime.strptime(text, "%Y-%m-%d %H:%M:%S")
    except ValueError as exc:
        raise ToolError(f"invalid {label}: {value!r}") from exc
    return text


def _validate_email(value, label):
    text = str(value).strip()
    if not EMAIL_RE.match(text):
        raise ToolError(f"{label} must be a valid email address")
    return text


def _validate_duration(value, label="duration"):
    text = str(value).strip()
    if not text.isdigit() or int(text) <= 0:
        raise ToolError(f"{label} must be a positive number of minutes")
    return str(int(text))


def _canonical_field(value, allowed, label):
    text = str(value).strip()
    for item in allowed:
        if text.casefold() == item.casefold():
            return item
    raise ToolError(
        f"invalid {label} {value!r}; expected one of: {', '.join(allowed)}"
    )


CALENDAR_FIELDS = (
    "event_id",
    "event_name",
    "participant_email",
    "event_start",
    "duration",
)
CALENDAR_UPDATE_FIELDS = ("event_name", "participant_email", "event_start", "duration")
EMAIL_FIELDS = ("email_id", "sender", "subject", "sent_date", "body", "inbox/outbox")
CRM_FIELDS = (
    "customer_name",
    "assigned_to_email",
    "customer_email",
    "customer_phone",
    "last_contact_date",
    "product_interest",
    "status",
    "notes",
    "follow_up_by",
)
PROJECT_FIELDS = (
    "task_id",
    "task_name",
    "assigned_to_email",
    "list_name",
    "due_date",
    "board",
)
PROJECT_UPDATE_FIELDS = (
    "task_name",
    "assigned_to_email",
    "list_name",
    "due_date",
    "board",
)


TOOL_ARG_SPECS = {
    "analytics.create_plot": {
        "required": {},
        "optional": {
            "time_min": "date",
            "time_max": "date",
            "value_to_plot": "plot_value",
            "plot_type": "plot_type",
        },
    },
    "analytics.engaged_users_count": {
        "required": {},
        "optional": {"time_min": "date", "time_max": "date"},
    },
    "analytics.get_average_session_duration": {
        "required": {},
        "optional": {"time_min": "date", "time_max": "date"},
    },
    "analytics.get_visitor_information_by_id": {
        "required": {"visitor_id": "str"},
        "optional": {},
    },
    "analytics.total_visits_count": {
        "required": {},
        "optional": {"time_min": "date", "time_max": "date"},
    },
    "analytics.traffic_source_count": {
        "required": {"traffic_source": "traffic_source"},
        "optional": {"time_min": "date", "time_max": "date"},
    },
    "calendar.create_event": {
        "required": {
            "event_name": "str",
            "participant_email": "email",
            "event_start": "datetime",
            "duration": "duration",
        },
        "optional": {},
    },
    "calendar.delete_event": {"required": {"event_id": "str"}, "optional": {}},
    "calendar.get_event_information_by_id": {
        "required": {"event_id": "str"},
        "optional": {"field": "calendar_get_field"},
    },
    "calendar.search_events": {
        "required": {},
        "optional": {"query": "str", "time_min": "datetime", "time_max": "datetime"},
    },
    "calendar.update_event": {
        "required": {"event_id": "str", "field": "str", "new_value": "str"},
        "optional": {},
    },
    "company_directory.find_email_address": {
        "required": {"name": "str"},
        "optional": {},
    },
    "customer_relationship_manager.add_customer": {
        "required": {
            "customer_name": "str",
            "assigned_to_email": "email",
            "status": "crm_status",
        },
        "optional": {
            "customer_email": "email",
            "customer_phone": "str",
            "last_contact_date": "date",
            "product_interest": "product_interest",
            "notes": "str",
            "follow_up_by": "date",
        },
    },
    "customer_relationship_manager.delete_customer": {
        "required": {"customer_id": "str"},
        "optional": {},
    },
    "customer_relationship_manager.search_customers": {
        "required": {},
        "optional": {
            "customer_name": "str",
            "customer_email": "str",
            "product_interest": "product_interest",
            "status": "crm_status",
            "assigned_to_email": "str",
            "last_contact_date_min": "date",
            "last_contact_date_max": "date",
            "follow_up_by_min": "date",
            "follow_up_by_max": "date",
        },
    },
    "customer_relationship_manager.update_customer": {
        "required": {"customer_id": "str", "field": "str", "new_value": "str"},
        "optional": {},
    },
    "email.delete_email": {"required": {"email_id": "str"}, "optional": {}},
    "email.forward_email": {
        "required": {"email_id": "str", "recipient": "email"},
        "optional": {},
    },
    "email.get_email_information_by_id": {
        "required": {"email_id": "str"},
        "optional": {"field": "email_get_field"},
    },
    "email.reply_email": {
        "required": {"email_id": "str", "body": "str"},
        "optional": {},
    },
    "email.search_emails": {
        "required": {},
        "optional": {"query": "str", "date_min": "date", "date_max": "date"},
    },
    "email.send_email": {
        "required": {"recipient": "email", "subject": "str", "body": "str"},
        "optional": {},
    },
    "project_management.create_task": {
        "required": {
            "task_name": "str",
            "assigned_to_email": "email",
            "list_name": "project_list",
            "due_date": "date",
            "board": "project_board",
        },
        "optional": {},
    },
    "project_management.delete_task": {
        "required": {"task_id": "str"},
        "optional": {},
    },
    "project_management.get_task_information_by_id": {
        "required": {"task_id": "str"},
        "optional": {"field": "project_get_field"},
    },
    "project_management.search_tasks": {
        "required": {},
        "optional": {
            "task_name": "str",
            "assigned_to_email": "str",
            "list_name": "project_list",
            "due_date": "date",
            "board": "project_board",
        },
    },
    "project_management.update_task": {
        "required": {"task_id": "str", "field": "str", "new_value": "str"},
        "optional": {},
    },
}


class Env:
    """A simulated workplace with email, calendar, CRM, PM, analytics tools."""

    def __init__(self):
        self._state = self._empty_state()
        self._next_ids = {}
        self._pre_states_dir = os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES)
        self._index = self._load_index()

    @staticmethod
    def _empty_state():
        return {
            "analytics_data": {"rows": 0, "sha256": ""},
            "calendar_events": {
                "columns": [
                    "event_id",
                    "event_name",
                    "participant_email",
                    "event_start",
                    "duration",
                ],
                "new": [],
                "seed": {},
            },
            "crm_data": {
                "columns": [
                    "customer_id",
                    "assigned_to_email",
                    "customer_name",
                    "customer_email",
                    "customer_phone",
                    "last_contact_date",
                    "product_interest",
                    "status",
                    "follow_up_by",
                    "notes",
                ],
                "new": [],
                "seed": {},
            },
            "directory_emails": {"rows": 0, "sha256": ""},
            "emails": {
                "columns": [
                    "email_id",
                    "inbox/outbox",
                    "sender/recipient",
                    "subject",
                    "sent_datetime",
                    "body",
                ],
                "new": [],
                "seed": {},
            },
            "plots_data": {"columns": ["file_path"], "file_paths": []},
            "project_tasks": {
                "columns": [
                    "task_id",
                    "task_name",
                    "assigned_to_email",
                    "list_name",
                    "due_date",
                    "board",
                ],
                "new": [],
                "seed": {},
            },
        }

    def _load_index(self):
        base = Path(self._pre_states_dir)
        candidates = [
            base.parent / "pre_state_index.json",
            base / "pre_state_index.json",
        ]
        for path in candidates:
            try:
                with path.open("r", encoding="utf-8") as handle:
                    loaded = json.load(handle)
                if isinstance(loaded, dict):
                    return loaded
            except (OSError, ValueError, TypeError):
                continue
        return {}

    def _resolve_state_path(self, task_id):
        base = Path(self._pre_states_dir)
        relative = self._index.get(task_id)
        if not isinstance(relative, str) or not relative:
            relative = "pre_states/state_000.json"
        rel_path = Path(relative)
        candidates = [
            base / rel_path.name,
            base.parent / rel_path,
            base / rel_path,
            rel_path,
            base / "state_000.json",
        ]
        for path in candidates:
            if path.is_file():
                return path
        return base / "state_000.json"

    def reset(self, task_id: str) -> None:
        try:
            path = self._resolve_state_path(task_id)
            with path.open("r", encoding="utf-8") as handle:
                loaded = json.load(handle)
            if not isinstance(loaded, dict):
                loaded = self._empty_state()
            self._state = loaded
        except Exception:
            self._state = self._empty_state()
        self._next_ids = {}

    def state(self) -> dict:
        return copy.deepcopy(self._state)

    # ------------------------------------------------------------------
    # State table helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _table_records(table):
        records = []
        if not isinstance(table, dict):
            return records
        seed = table.get("seed")
        if isinstance(seed, dict):
            records.extend(rec for rec in seed.values() if isinstance(rec, dict))
        elif isinstance(seed, list):
            records.extend(rec for rec in seed if isinstance(rec, dict))
        new = table.get("new")
        if isinstance(new, list):
            records.extend(rec for rec in new if isinstance(rec, dict))
        elif isinstance(new, dict):
            records.extend(rec for rec in new.values() if isinstance(rec, dict))
        return records

    def _find_record_with_location(self, table_name, id_field, record_id):
        table = self._state.get(table_name)
        if not isinstance(table, dict):
            return None, None, None
        wanted = _id_str(record_id)
        seed = table.get("seed")
        if isinstance(seed, dict):
            for key, rec in seed.items():
                if not isinstance(rec, dict):
                    continue
                if str(key) == str(record_id) or _id_str(rec.get(id_field, key)) == wanted:
                    return rec, seed, str(key)
        new = table.get("new")
        if isinstance(new, list):
            for index, rec in enumerate(new):
                if isinstance(rec, dict) and _id_str(rec.get(id_field, "")) == wanted:
                    return rec, new, index
        elif isinstance(new, dict):
            for key, rec in new.items():
                if isinstance(rec, dict) and _id_str(rec.get(id_field, key)) == wanted:
                    return rec, new, str(key)
        return None, None, None

    def _next_id(self, table_name, id_field):
        existing = set()
        records = self._table_records(self._state.get(table_name, {}))
        highest = -1
        for rec in records:
            value = rec.get(id_field)
            existing.add(_id_str(value))
            try:
                highest = max(highest, int(str(value)))
            except (TypeError, ValueError):
                continue
        candidate = self._next_ids.get(table_name, highest + 1)
        while f"{candidate:08d}" in existing:
            candidate += 1
        self._next_ids[table_name] = candidate + 1
        return f"{candidate:08d}"

    @staticmethod
    def _append_new_record(table, record):
        new = table.get("new")
        if isinstance(new, list):
            new.append(record)
        elif isinstance(new, dict):
            id_key = next((k for k in ("event_id", "customer_id", "email_id", "task_id") if k in record), None)
            if id_key:
                new[str(record[id_key])] = record
        else:
            table["new"] = [record]

    @staticmethod
    def _remove_record(container, key_or_index):
        if isinstance(container, list):
            if 0 <= key_or_index < len(container):
                container.pop(key_or_index)
        elif isinstance(container, dict):
            container.pop(key_or_index, None)

    # ------------------------------------------------------------------
    # Argument validation
    # ------------------------------------------------------------------

    def _validate_call_args(self, tool, args):
        spec = TOOL_ARG_SPECS[tool]
        required = spec["required"]
        optional = spec["optional"]
        allowed = set(required) | set(optional)

        unknown = sorted(set(args) - allowed)
        if unknown:
            raise ToolError(f"unexpected argument(s): {', '.join(unknown)}")

        for name in required:
            if name not in args:
                raise ToolError(f"missing required argument '{name}'")

        kinds = dict(optional)
        kinds.update(required)

        clean = {}
        for name, value in args.items():
            if name not in optional and name not in required:
                continue
            if not isinstance(value, str):
                raise ToolError(f"argument '{name}' must be a string")
            kind = kinds.get(name, "str")
            clean[name] = self._validate_value(kind, name, value)

        # Cross-argument validation for update tools.
        if tool == "calendar.update_event":
            field = _canonical_field(clean["field"], CALENDAR_UPDATE_FIELDS, "field")
            clean["field"] = field
            if field == "event_name":
                clean["new_value"] = clean["new_value"]
            elif field == "participant_email":
                clean["new_value"] = _validate_email(clean["new_value"], "new_value")
            elif field == "event_start":
                clean["new_value"] = _validate_datetime(clean["new_value"], "new_value")
            elif field == "duration":
                clean["new_value"] = _validate_duration(clean["new_value"], "new_value")

        if tool == "customer_relationship_manager.update_customer":
            field = _canonical_field(clean["field"], CRM_FIELDS, "field")
            clean["field"] = field
            clean["new_value"] = self._validate_crm_new_value(field, clean["new_value"])

        if tool == "project_management.update_task":
            field = _canonical_field(clean["field"], PROJECT_UPDATE_FIELDS, "field")
            clean["field"] = field
            clean["new_value"] = self._validate_project_new_value(field, clean["new_value"])

        return clean

    @staticmethod
    def _validate_value(kind, name, value):
        if kind == "date":
            return _validate_date(value, name)
        if kind == "datetime":
            return _validate_datetime(value, name)
        if kind == "email":
            return _validate_email(value, name)
        if kind == "duration":
            return _validate_duration(value, name)
        if kind == "crm_status":
            return _canonical_enum(value, CRM_STATUSES, name)
        if kind == "product_interest":
            return _canonical_enum(value, PRODUCT_INTERESTS, name)
        if kind == "project_list":
            return _canonical_enum(value, PROJECT_LISTS, name)
        if kind == "project_board":
            return _canonical_enum(value, PROJECT_BOARDS, name)
        if kind == "plot_value":
            return _canonical_enum(value, PLOT_VALUES, name)
        if kind == "plot_type":
            return _canonical_enum(value, PLOT_TYPES, name)
        if kind == "traffic_source":
            return _canonical_enum(value, TRAFFIC_SOURCES, name)
        if kind == "calendar_get_field":
            return _canonical_field(value, CALENDAR_FIELDS, name)
        if kind == "email_get_field":
            return _canonical_field(value, EMAIL_FIELDS, name)
        if kind == "project_get_field":
            return _canonical_field(value, PROJECT_FIELDS, name)
        return value

    @staticmethod
    def _validate_crm_new_value(field, value):
        if field in ("assigned_to_email", "customer_email"):
            return _validate_email(value, "new_value")
        if field in ("last_contact_date", "follow_up_by"):
            return _validate_date(value, "new_value")
        if field == "product_interest":
            return _canonical_enum(value, PRODUCT_INTERESTS, "new_value")
        if field == "status":
            return _canonical_enum(value, CRM_STATUSES, "new_value")
        return value

    @staticmethod
    def _validate_project_new_value(field, value):
        if field == "assigned_to_email":
            return _validate_email(value, "new_value")
        if field == "list_name":
            return _canonical_enum(value, PROJECT_LISTS, "new_value")
        if field == "due_date":
            return _validate_date(value, "new_value")
        if field == "board":
            return _canonical_enum(value, PROJECT_BOARDS, "new_value")
        return value

    # ------------------------------------------------------------------
    # Public tool dispatch
    # ------------------------------------------------------------------

    def call(self, tool: str, args: dict) -> dict:
        raw_args = args if isinstance(args, dict) else {}
        try:
            args_copy = copy.deepcopy(raw_args)
        except Exception:
            args_copy = {}
        try:
            if not isinstance(tool, str) or tool not in TOOL_ARG_SPECS:
                return _fail(tool, args_copy, f"unknown tool '{tool}'")
            if not isinstance(args, dict):
                return _fail(tool, args_copy, "arguments must be an object")
            clean = self._validate_call_args(tool, args)
            handler = getattr(self, "_tool_" + tool.replace(".", "_"))
            result = handler(clean)
            return _ok(tool, args_copy, result)
        except ToolError as exc:
            return _fail(tool, args_copy, str(exc))
        except Exception as exc:  # defensive: the simulator must never crash
            return _fail(tool, args_copy, f"internal error: {exc}")

    # ------------------------------------------------------------------
    # Analytics tools
    # ------------------------------------------------------------------

    @staticmethod
    def _analytics_bounds(time_min, time_max):
        dates = sorted({row["date_of_visit"] for row in _ANALYTICS_ROWS})
        if not dates:
            return []
        low = time_min if time_min is not None else dates[0]
        high = time_max if time_max is not None else dates[-1]
        if low > high:
            return []
        return [day for day in dates if low <= day <= high]

    def _tool_analytics_create_plot(self, args):
        dates = sorted({row["date_of_visit"] for row in _ANALYTICS_ROWS})
        time_min = args.get("time_min", dates[0] if dates else "2023-09-01")
        time_max = args.get("time_max", dates[-1] if dates else "2023-11-29")
        value_to_plot = args.get("value_to_plot", "total_visits")
        plot_type = args.get("plot_type")
        if plot_type:
            file_path = f"plots/{time_min}_{time_max}_{value_to_plot}_{plot_type}.png"
        else:
            file_path = f"plots/{time_min}_{time_max}_{value_to_plot}.png"
        plots = self._state.setdefault("plots_data", {"columns": ["file_path"], "file_paths": []})
        file_paths = plots.setdefault("file_paths", [])
        if isinstance(file_paths, list) and file_path not in file_paths:
            file_paths.append(file_path)
        return file_path

    def _tool_analytics_engaged_users_count(self, args):
        result = {}
        for day in self._analytics_bounds(args.get("time_min"), args.get("time_max")):
            result[day] = sum(
                1
                for row in _ANALYTICS_ROWS
                if row["date_of_visit"] == day and row["user_engaged"]
            )
        return result

    def _tool_analytics_get_average_session_duration(self, args):
        result = {}
        for day in self._analytics_bounds(args.get("time_min"), args.get("time_max")):
            values = [
                row["session_duration_seconds"]
                for row in _ANALYTICS_ROWS
                if row["date_of_visit"] == day
            ]
            result[day] = round(sum(values) / len(values), 2) if values else 0.0
        return result

    def _tool_analytics_get_visitor_information_by_id(self, args):
        visitor_id = str(args["visitor_id"]).strip()
        lookup = visitor_id.zfill(3) if visitor_id.isdigit() else visitor_id
        for row in _ANALYTICS_ROWS:
            if row["visitor_id"] == lookup:
                return {
                    "date_of_visit": row["date_of_visit"],
                    "visitor_id": row["visitor_id"],
                    "page_views": str(row["page_views"]),
                    "session_duration_seconds": str(row["session_duration_seconds"]),
                    "traffic_source": row["traffic_source"],
                    "user_engaged": "True" if row["user_engaged"] else "False",
                }
        raise ToolError(f"visitor '{args['visitor_id']}' not found")

    def _tool_analytics_total_visits_count(self, args):
        result = {}
        for day in self._analytics_bounds(args.get("time_min"), args.get("time_max")):
            result[day] = sum(
                1 for row in _ANALYTICS_ROWS if row["date_of_visit"] == day
            )
        return result

    def _tool_analytics_traffic_source_count(self, args):
        source = args["traffic_source"]
        result = {}
        for day in self._analytics_bounds(args.get("time_min"), args.get("time_max")):
            result[day] = sum(
                1
                for row in _ANALYTICS_ROWS
                if row["date_of_visit"] == day and row["traffic_source"] == source
            )
        return result

    # ------------------------------------------------------------------
    # Calendar tools
    # ------------------------------------------------------------------

    def _tool_calendar_create_event(self, args):
        table = self._state["calendar_events"]
        event_id = self._next_id("calendar_events", "event_id")
        record = {
            "event_id": event_id,
            "event_name": args["event_name"],
            "participant_email": args["participant_email"],
            "event_start": args["event_start"],
            "duration": args["duration"],
        }
        self._append_new_record(table, record)
        return event_id

    def _tool_calendar_delete_event(self, args):
        rec, container, key = self._find_record_with_location(
            "calendar_events", "event_id", args["event_id"]
        )
        if rec is None:
            raise ToolError(f"event '{args['event_id']}' not found")
        self._remove_record(container, key)
        return "Event deleted successfully."

    def _tool_calendar_get_event_information_by_id(self, args):
        rec, _, _ = self._find_record_with_location(
            "calendar_events", "event_id", args["event_id"]
        )
        if rec is None:
            raise ToolError(f"event '{args['event_id']}' not found")
        field = args.get("field")
        if field is None:
            return copy.deepcopy(rec)
        return {field: rec.get(field)}

    @staticmethod
    def _parse_calendar_start(value):
        try:
            return _dt.datetime.strptime(str(value), "%Y-%m-%d %H:%M:%S")
        except (TypeError, ValueError):
            return None

    def _calendar_rows(self):
        return [
            copy.deepcopy(rec)
            for rec in self._table_records(self._state.get("calendar_events", {}))
        ]

    def _tool_calendar_search_events(self, args):
        query = args.get("query")
        time_min = args.get("time_min")
        time_max = args.get("time_max")
        min_dt = self._parse_calendar_start(time_min) if time_min else None
        max_dt = self._parse_calendar_start(time_max) if time_max else None
        query_terms = query.casefold().split() if isinstance(query, str) else []

        matches = []
        for rec in self._calendar_rows():
            start = self._parse_calendar_start(rec.get("event_start"))
            try:
                duration = int(str(rec.get("duration")))
            except (TypeError, ValueError):
                continue
            if start is None:
                continue
            end = start + _dt.timedelta(minutes=duration)
            if min_dt is not None and end < min_dt:
                continue
            if max_dt is not None and start > max_dt:
                continue
            if query_terms:
                haystack = f"{rec.get('event_name', '')} {rec.get('participant_email', '')}".casefold()
                if not all(term in haystack for term in query_terms):
                    continue
            matches.append((start, _id_str(rec.get("event_id", "")), rec))

        matches.sort(key=lambda item: (item[0], item[1]))
        return [item[2] for item in matches[:5]]

    def _tool_calendar_update_event(self, args):
        rec, _, _ = self._find_record_with_location(
            "calendar_events", "event_id", args["event_id"]
        )
        if rec is None:
            raise ToolError(f"event '{args['event_id']}' not found")
        rec[args["field"]] = args["new_value"]
        return "Event updated successfully."

    # ------------------------------------------------------------------
    # Company directory tool
    # ------------------------------------------------------------------

    def _directory_entries(self):
        entries = list(BASE_DIRECTORY)
        seen = {email.casefold() for _, email in entries}
        for rec in self._table_records(self._state.get("calendar_events", {})):
            email = rec.get("participant_email")
            if isinstance(email, str) and email.casefold() not in seen:
                entries.append((email.split("@")[0].replace(".", " ").title(), email))
                seen.add(email.casefold())
        return entries

    def _tool_company_directory_find_email_address(self, args):
        query = args["name"].strip().casefold()
        if not query:
            return []
        terms = query.split()
        results = []
        for full_name, email in self._directory_entries():
            name_cf = full_name.casefold()
            email_cf = email.casefold()
            local_cf = email.split("@")[0].casefold()
            if all(term in name_cf or term in local_cf or term in email_cf for term in terms):
                results.append(email)
        return sorted(results, key=str.casefold)

    # ------------------------------------------------------------------
    # CRM tools
    # ------------------------------------------------------------------

    def _crm_rows(self):
        return [
            copy.deepcopy(rec)
            for rec in self._table_records(self._state.get("crm_data", {}))
        ]

    @staticmethod
    def _text_tokens_match(query, text):
        if not isinstance(query, str) or not query.strip():
            return True
        haystack = str(text or "").casefold()
        return all(term in haystack for term in query.casefold().split())

    def _tool_customer_relationship_manager_add_customer(self, args):
        table = self._state["crm_data"]
        customer_id = self._next_id("crm_data", "customer_id")
        record = {
            "customer_id": customer_id,
            "assigned_to_email": args["assigned_to_email"],
            "customer_name": args["customer_name"],
            "customer_email": args.get("customer_email"),
            "customer_phone": args.get("customer_phone"),
            "last_contact_date": args.get("last_contact_date"),
            "product_interest": args.get("product_interest"),
            "status": args["status"],
            "follow_up_by": args.get("follow_up_by"),
            "notes": args.get("notes"),
        }
        self._append_new_record(table, record)
        return customer_id

    def _tool_customer_relationship_manager_delete_customer(self, args):
        rec, container, key = self._find_record_with_location(
            "crm_data", "customer_id", args["customer_id"]
        )
        if rec is None:
            raise ToolError(f"customer '{args['customer_id']}' not found")
        self._remove_record(container, key)
        return "Customer deleted successfully."

    def _tool_customer_relationship_manager_search_customers(self, args):
        results = []
        for rec in self._crm_rows():
            if not self._text_tokens_match(args.get("customer_name"), rec.get("customer_name")):
                continue
            if "customer_email" in args and str(rec.get("customer_email") or "").casefold() != args["customer_email"].strip().casefold():
                continue
            if "assigned_to_email" in args and str(rec.get("assigned_to_email") or "").casefold() != args["assigned_to_email"].strip().casefold():
                continue
            if "product_interest" in args and rec.get("product_interest") != args["product_interest"]:
                continue
            if "status" in args and rec.get("status") != args["status"]:
                continue
            contact = rec.get("last_contact_date")
            if "last_contact_date_min" in args and (not isinstance(contact, str) or contact < args["last_contact_date_min"]):
                continue
            if "last_contact_date_max" in args and (not isinstance(contact, str) or contact > args["last_contact_date_max"]):
                continue
            follow = rec.get("follow_up_by")
            if "follow_up_by_min" in args and (not isinstance(follow, str) or follow < args["follow_up_by_min"]):
                continue
            if "follow_up_by_max" in args and (not isinstance(follow, str) or follow > args["follow_up_by_max"]):
                continue
            results.append(rec)
        results.sort(key=lambda rec: _id_str(rec.get("customer_id", "")))
        return results[:5]

    def _tool_customer_relationship_manager_update_customer(self, args):
        rec, _, _ = self._find_record_with_location(
            "crm_data", "customer_id", args["customer_id"]
        )
        if rec is None:
            raise ToolError(f"customer '{args['customer_id']}' not found")
        rec[args["field"]] = args["new_value"]
        return "Customer updated successfully."

    # ------------------------------------------------------------------
    # Email tools
    # ------------------------------------------------------------------

    def _email_rows(self):
        return [
            copy.deepcopy(rec)
            for rec in self._table_records(self._state.get("emails", {}))
        ]

    @staticmethod
    def _email_id(rec):
        return _id_str(rec.get("email_id", ""))

    @staticmethod
    def _email_datetime(rec):
        value = rec.get("sent_datetime")
        try:
            return _dt.datetime.strptime(str(value), "%Y-%m-%d %H:%M:%S")
        except (TypeError, ValueError):
            return None

    def _tool_email_delete_email(self, args):
        rec, container, key = self._find_record_with_location(
            "emails", "email_id", args["email_id"]
        )
        if rec is None:
            raise ToolError(f"email '{args['email_id']}' not found")
        self._remove_record(container, key)
        return "Email deleted successfully."

    def _tool_email_forward_email(self, args):
        rec, _, _ = self._find_record_with_location(
            "emails", "email_id", args["email_id"]
        )
        if rec is None:
            raise ToolError(f"email '{args['email_id']}' not found")
        table = self._state["emails"]
        email_id = self._next_id("emails", "email_id")
        original_subject = str(rec.get("subject") or "")
        if original_subject.casefold().startswith(("fw:", "fwd:")):
            subject = original_subject
        else:
            subject = "FW: " + original_subject
        new_record = {
            "email_id": email_id,
            "inbox/outbox": "outbox",
            "sender/recipient": args["recipient"],
            "subject": subject,
            "sent_datetime": NOW_STR,
            "body": rec.get("body"),
        }
        self._append_new_record(table, new_record)
        return "Email forwarded successfully."

    def _tool_email_get_email_information_by_id(self, args):
        rec, _, _ = self._find_record_with_location(
            "emails", "email_id", args["email_id"]
        )
        if rec is None:
            raise ToolError(f"email '{args['email_id']}' not found")
        field = args.get("field")
        if field is None:
            return copy.deepcopy(rec)
        if field == "sender":
            return {"sender": rec.get("sender/recipient")}
        if field == "sent_date":
            return {"sent_date": rec.get("sent_datetime")}
        return {field: rec.get(field)}

    def _tool_email_reply_email(self, args):
        rec, _, _ = self._find_record_with_location(
            "emails", "email_id", args["email_id"]
        )
        if rec is None:
            raise ToolError(f"email '{args['email_id']}' not found")
        table = self._state["emails"]
        email_id = self._next_id("emails", "email_id")
        original_subject = str(rec.get("subject") or "")
        if original_subject.casefold().startswith("re:"):
            subject = original_subject
        else:
            subject = "Re: " + original_subject
        new_record = {
            "email_id": email_id,
            "inbox/outbox": "outbox",
            "sender/recipient": rec.get("sender/recipient"),
            "subject": subject,
            "sent_datetime": NOW_STR,
            "body": args["body"],
        }
        self._append_new_record(table, new_record)
        return "Email replied successfully."

    def _tool_email_search_emails(self, args):
        query = args.get("query")
        terms = query.casefold().split() if isinstance(query, str) else []
        date_min = args.get("date_min")
        date_max = args.get("date_max")
        matches = []
        for rec in self._email_rows():
            sent = self._email_datetime(rec)
            if sent is None:
                continue
            sent_date = sent.date().isoformat()
            if date_min is not None and sent_date < date_min:
                continue
            if date_max is not None and sent_date > date_max:
                continue
            if terms:
                haystack = " ".join(
                    str(rec.get(key) or "")
                    for key in ("subject", "body", "sender/recipient")
                ).casefold()
                if not all(term in haystack for term in terms):
                    continue
            matches.append((sent, _id_str(rec.get("email_id", "")), rec))
        matches.sort(key=lambda item: (item[0], item[1]), reverse=True)
        return [item[2] for item in matches[:5]]

    def _tool_email_send_email(self, args):
        table = self._state["emails"]
        email_id = self._next_id("emails", "email_id")
        new_record = {
            "email_id": email_id,
            "inbox/outbox": "outbox",
            "sender/recipient": args["recipient"],
            "subject": args["subject"],
            "sent_datetime": NOW_STR,
            "body": args["body"],
        }
        self._append_new_record(table, new_record)
        return "Email sent successfully."

    # ------------------------------------------------------------------
    # Project management tools
    # ------------------------------------------------------------------

    def _project_rows(self):
        return [
            copy.deepcopy(rec)
            for rec in self._table_records(self._state.get("project_tasks", {}))
        ]

    def _tool_project_management_create_task(self, args):
        table = self._state["project_tasks"]
        task_id = self._next_id("project_tasks", "task_id")
        record = {
            "task_id": task_id,
            "task_name": args["task_name"],
            "assigned_to_email": args["assigned_to_email"],
            "list_name": args["list_name"],
            "due_date": args["due_date"],
            "board": args["board"],
        }
        self._append_new_record(table, record)
        return task_id

    def _tool_project_management_delete_task(self, args):
        rec, container, key = self._find_record_with_location(
            "project_tasks", "task_id", args["task_id"]
        )
        if rec is None:
            raise ToolError(f"task '{args['task_id']}' not found")
        self._remove_record(container, key)
        return "Task deleted successfully."

    def _tool_project_management_get_task_information_by_id(self, args):
        rec, _, _ = self._find_record_with_location(
            "project_tasks", "task_id", args["task_id"]
        )
        if rec is None:
            raise ToolError(f"task '{args['task_id']}' not found")
        field = args.get("field")
        if field is None:
            return copy.deepcopy(rec)
        return {field: rec.get(field)}

    def _tool_project_management_search_tasks(self, args):
        results = []
        for rec in self._project_rows():
            if not self._text_tokens_match(args.get("task_name"), rec.get("task_name")):
                continue
            if "assigned_to_email" in args and str(rec.get("assigned_to_email") or "").casefold() != args["assigned_to_email"].strip().casefold():
                continue
            if "list_name" in args and rec.get("list_name") != args["list_name"]:
                continue
            if "due_date" in args and rec.get("due_date") != args["due_date"]:
                continue
            if "board" in args and rec.get("board") != args["board"]:
                continue
            results.append(rec)
        results.sort(key=lambda rec: (str(rec.get("due_date") or ""), _id_str(rec.get("task_id", ""))))
        return results[:200]

    def _tool_project_management_update_task(self, args):
        rec, _, _ = self._find_record_with_location(
            "project_tasks", "task_id", args["task_id"]
        )
        if rec is None:
            raise ToolError(f"task '{args['task_id']}' not found")
        rec[args["field"]] = args["new_value"]
        return "Task updated successfully."
