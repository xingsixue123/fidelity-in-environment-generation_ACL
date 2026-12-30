"""Simulated workplace environment for the evaluation tasks.

Implements all 27 tools described in the specification, backed by the
pre-state JSON files. State is pure JSON and completely deterministic:
the workspace clock is fixed at 2023-11-30 00:00:00 for every task.
"""

from __future__ import annotations

import copy
import json
import os
import random
import re
from datetime import date, datetime, timedelta

DEFAULT_PRE_STATES_DIR = (
    "<data>/"
    "pre_states"
)

NOW_STR = "2023-11-30 00:00:00"
ANALYTICS_MIN_DATE = "2023-09-01"
ANALYTICS_MAX_DATE = "2023-11-29"

TABLE_ID_COL = {
    "calendar_events": "event_id",
    "crm_data": "customer_id",
    "emails": "email_id",
    "project_tasks": "task_id",
}

TABLE_COLUMNS = {
    "calendar_events": [
        "event_id",
        "event_name",
        "participant_email",
        "event_start",
        "duration",
    ],
    "crm_data": [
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
    "emails": [
        "email_id",
        "inbox/outbox",
        "subject",
        "sender/recipient",
        "sent_datetime",
        "body",
    ],
    "project_tasks": [
        "task_id",
        "task_name",
        "assigned_to_email",
        "list_name",
        "due_date",
        "board",
    ],
}

CRM_STATUSES = ("Qualified", "Won", "Lost", "Lead", "Proposal")
CRM_PRODUCTS = ("Software", "Hardware", "Services", "Consulting", "Training")
PM_LISTS = ("Backlog", "In Progress", "In Review", "Completed")
PM_BOARDS = ("Back end", "Front end", "Design")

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

EMAIL_SEND_TOOLS = {
    "email.send_email",
    "email.reply_email",
    "email.forward_email",
}

_EMAIL_FIELD_MAP = {
    "email_id": "email_id",
    "sender": "sender/recipient",
    "sender/recipient": "sender/recipient",
    "subject": "subject",
    "sent_date": "sent_datetime",
    "sent_datetime": "sent_datetime",
    "body": "body",
    "inbox/outbox": "inbox/outbox",
}

_CALENDAR_FIELDS = (
    "event_id",
    "event_name",
    "participant_email",
    "event_start",
    "duration",
)
_CALENDAR_EDIT_FIELDS = ("event_name", "participant_email", "event_start", "duration")

_CRM_EDIT_FIELDS = (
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

_PM_FIELDS = (
    "task_id",
    "task_name",
    "assigned_to_email",
    "list_name",
    "due_date",
    "board",
)
_PM_EDIT_FIELDS = ("task_name", "assigned_to_email", "list_name", "due_date", "board")

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_DATETIME_RE = re.compile(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$")
_DURATION_RE = re.compile(r"^[0-9]+$")

# Tool -> (allowed argument names, required argument names)
TOOL_SCHEMAS = {
    "analytics.create_plot": (
        {"time_min", "time_max", "value_to_plot", "plot_type"},
        {"value_to_plot"},
    ),
    "analytics.engaged_users_count": ({"time_min", "time_max"}, set()),
    "analytics.get_average_session_duration": ({"time_min", "time_max"}, set()),
    "analytics.get_visitor_information_by_id": ({"visitor_id"}, {"visitor_id"}),
    "analytics.total_visits_count": ({"time_min", "time_max"}, set()),
    "analytics.traffic_source_count": (
        {"time_min", "time_max", "traffic_source"},
        set(),
    ),
    "calendar.create_event": (
        {"event_name", "participant_email", "event_start", "duration"},
        {"event_name", "participant_email", "event_start", "duration"},
    ),
    "calendar.delete_event": ({"event_id"}, {"event_id"}),
    "calendar.get_event_information_by_id": ({"event_id", "field"}, {"event_id"}),
    "calendar.search_events": ({"query", "time_min", "time_max"}, set()),
    "calendar.update_event": (
        {"event_id", "field", "new_value"},
        {"event_id", "field", "new_value"},
    ),
    "company_directory.find_email_address": ({"name"}, {"name"}),
    "customer_relationship_manager.add_customer": (
        {
            "customer_name",
            "assigned_to_email",
            "status",
            "customer_email",
            "customer_phone",
            "last_contact_date",
            "product_interest",
            "notes",
            "follow_up_by",
        },
        {"customer_name", "assigned_to_email", "status"},
    ),
    "customer_relationship_manager.delete_customer": (
        {"customer_id"},
        {"customer_id"},
    ),
    "customer_relationship_manager.search_customers": (
        {
            "customer_name",
            "customer_email",
            "product_interest",
            "status",
            "assigned_to_email",
            "last_contact_date_min",
            "last_contact_date_max",
            "follow_up_by_min",
            "follow_up_by_max",
        },
        set(),
    ),
    "customer_relationship_manager.update_customer": (
        {"customer_id", "field", "new_value"},
        {"customer_id", "field", "new_value"},
    ),
    "email.delete_email": ({"email_id"}, {"email_id"}),
    "email.forward_email": ({"email_id", "recipient"}, {"email_id", "recipient"}),
    "email.get_email_information_by_id": ({"email_id", "field"}, {"email_id"}),
    "email.reply_email": ({"email_id", "body"}, {"email_id", "body"}),
    "email.search_emails": ({"query", "date_min", "date_max"}, set()),
    "email.send_email": (
        {"recipient", "subject", "body"},
        {"recipient", "subject", "body"},
    ),
    "project_management.create_task": (
        {"task_name", "assigned_to_email", "list_name", "due_date", "board"},
        {"task_name", "assigned_to_email", "list_name", "due_date", "board"},
    ),
    "project_management.delete_task": ({"task_id"}, {"task_id"}),
    "project_management.get_task_information_by_id": (
        {"task_id", "field"},
        {"task_id"},
    ),
    "project_management.search_tasks": (
        {"task_name", "assigned_to_email", "list_name", "due_date", "board"},
        set(),
    ),
    "project_management.update_task": (
        {"task_id", "field", "new_value"},
        {"task_id", "field", "new_value"},
    ),
}


class ToolError(Exception):
    """Raised for invalid or impossible tool calls."""


# ---------------------------------------------------------------------------
# Deterministic synthetic analytics data
# ---------------------------------------------------------------------------

_ANALYTICS_ROWS: list[dict] | None = None


def _build_analytics_rows() -> list[dict]:
    """Build a deterministic 1000-row analytics table.

    The pre-state only carries the row count and a digest for the read-only
    analytics table, so the simulator materialises its own fixed dataset.
    Dates cover 2023-09-01 through 2023-11-29 with at least one visit every
    day. Durations and engagement are fixed so the seeded conditional
    outcomes in the tasks are stable (all conditional branches are true).
    """
    rng = random.Random(0xED1F7A)
    start = date(2023, 9, 1)
    num_days = 90  # 2023-09-01 .. 2023-11-29
    per_day = [11] * num_days
    for i in range(10):
        per_day[i] += 1  # 90 * 11 + 10 = 1000 rows
    sources = list(TRAFFIC_SOURCES)
    rows: list[dict] = []
    visitor = 0
    for day_index in range(num_days):
        d = start + timedelta(days=day_index)
        iso = d.isoformat()
        count = per_day[day_index]
        for _ in range(count):
            if iso == "2023-10-10":
                lo, hi = 45.0, 60.0  # average > 41
            elif iso == "2023-10-20":
                lo, hi = 10.0, 25.0  # average < 41
            elif iso == "2023-11-28":
                lo, hi = 35.0, 60.0  # average > 19
            else:
                lo, hi = 5.0, 60.0
            duration = round(rng.uniform(lo, hi), 1)
            page_views = rng.randint(1, 12)
            source = rng.choice(sources)
            if iso == "2023-10-05":
                engaged = "False"  # guarantee a day with < 1 engaged user
            else:
                engaged = "True" if rng.random() < 0.30 else "False"
            rows.append(
                {
                    "date_of_visit": iso,
                    "visitor_id": f"{visitor:03d}",
                    "page_views": str(page_views),
                    "session_duration_seconds": f"{duration:.1f}",
                    "traffic_source": source,
                    "user_engaged": engaged,
                }
            )
            visitor += 1
    return rows


def _analytics_rows() -> list[dict]:
    global _ANALYTICS_ROWS
    if _ANALYTICS_ROWS is None:
        _ANALYTICS_ROWS = _build_analytics_rows()
    return _ANALYTICS_ROWS


# ---------------------------------------------------------------------------
# Validation helpers
# ---------------------------------------------------------------------------


def _is_str(value) -> bool:
    return isinstance(value, str)


def _is_int(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _check_date(value, label: str) -> str:
    if not _is_str(value) or not _DATE_RE.match(value):
        raise ToolError(f"{label} must be a date in YYYY-MM-DD format")
    try:
        datetime.strptime(value, "%Y-%m-%d")
    except ValueError as exc:
        raise ToolError(f"{label} is not a valid date: {value!r}") from exc
    return value


def _check_datetime(value, label: str) -> str:
    if not _is_str(value) or not _DATETIME_RE.match(value):
        raise ToolError(f"{label} must be a datetime in 'YYYY-MM-DD HH:MM:SS' format")
    try:
        datetime.strptime(value, "%Y-%m-%d %H:%M:%S")
    except ValueError as exc:
        raise ToolError(f"{label} is not a valid datetime: {value!r}") from exc
    return value


def _check_duration(value, label: str = "duration") -> str:
    if _is_int(value):
        if value <= 0:
            raise ToolError(f"{label} must be a positive whole number of minutes")
        return str(value)
    if _is_str(value):
        if not _DURATION_RE.match(value):
            raise ToolError(f"{label} must be a whole number of minutes as text")
        minutes = int(value)
        if minutes <= 0:
            raise ToolError(f"{label} must be a positive whole number of minutes")
        return str(minutes)
    raise ToolError(f"{label} must be a whole number of minutes")


def _parse_search_dt(value, label: str, is_max: bool) -> datetime:
    if not _is_str(value):
        raise ToolError(f"{label} must be a string")
    if _DATETIME_RE.match(value):
        try:
            return datetime.strptime(value, "%Y-%m-%d %H:%M:%S")
        except ValueError as exc:
            raise ToolError(f"{label} is not a valid datetime: {value!r}") from exc
    if _DATE_RE.match(value):
        try:
            base = datetime.strptime(value, "%Y-%m-%d")
        except ValueError as exc:
            raise ToolError(f"{label} is not a valid date: {value!r}") from exc
        if is_max:
            return base.replace(hour=23, minute=59, second=59)
        return base
    raise ToolError(f"{label} must be 'YYYY-MM-DD HH:MM:SS' or 'YYYY-MM-DD'")


def _normalise_email_date_bound(value, label: str) -> str:
    if not _is_str(value):
        raise ToolError(f"{label} must be a string")
    if _DATETIME_RE.match(value):
        return _check_datetime(value, label)[:10]
    return _check_date(value, label)


def _unwrap_timestamp(value):
    if isinstance(value, dict):
        if "$type" in value and "value" in value:
            return value["value"]
        return value.get("value")
    return value


def _duration_minutes(value) -> int:
    try:
        return int(str(value))
    except (TypeError, ValueError):
        return 0


# ---------------------------------------------------------------------------
# Environment
# ---------------------------------------------------------------------------


class Env:
    """Simulated workplace environment."""

    _FILE_CACHE: dict[tuple[str, int, int], dict] = {}

    def __init__(self, pre_states_dir: str | None = None):
        self._pre_states_dir_arg = pre_states_dir
        self._initialized = False
        self.task_id: str | None = None
        try:
            self._load_task(None)
        except Exception:
            self._initialized = False

    # -- state loading -----------------------------------------------------

    def _states_dir(self) -> str:
        env_dir = os.environ.get("EDRIFT_PRE_STATES")
        return os.path.abspath(
            env_dir or self._pre_states_dir_arg or DEFAULT_PRE_STATES_DIR
        )

    def _resolve_state_path(self, task_id: str | None) -> str:
        states_dir = self._states_dir()
        parent = os.path.dirname(states_dir)
        index = None
        for candidate in (
            os.path.join(parent, "pre_state_index.json"),
            os.path.join(states_dir, "pre_state_index.json"),
        ):
            if os.path.isfile(candidate):
                try:
                    with open(candidate, "r", encoding="utf-8") as fh:
                        index = json.load(fh)
                    break
                except Exception:
                    index = None
        rel = None
        if isinstance(index, dict) and task_id in index:
            rel = index.get(task_id)
        if isinstance(rel, str) and rel:
            candidates = []
            if os.path.isabs(rel):
                candidates.append(rel)
            else:
                candidates.extend(
                    [
                        os.path.join(parent, rel),
                        os.path.join(states_dir, rel),
                        os.path.join(states_dir, os.path.basename(rel)),
                    ]
                )
            for candidate in candidates:
                if os.path.isfile(candidate):
                    return candidate
        fallback = os.path.join(states_dir, "state_000.json")
        if os.path.isfile(fallback):
            return fallback
        raise FileNotFoundError(
            f"could not locate pre-state for task {task_id!r} under {states_dir!r}"
        )

    def _load_json_cached(self, path: str) -> dict:
        stat = os.stat(path)
        key = (path, stat.st_mtime_ns, stat.st_size)
        cached = self._FILE_CACHE.get(key)
        if cached is None:
            with open(path, "r", encoding="utf-8") as fh:
                cached = json.load(fh)
            self._FILE_CACHE[key] = cached
        return cached

    def reset(self, task_id: str) -> None:
        self._load_task(task_id)

    def _load_task(self, task_id: str | None) -> None:
        path = self._resolve_state_path(task_id)
        seed_state = copy.deepcopy(self._load_json_cached(path))
        self.task_id = task_id
        self._top_keys = list(seed_state.keys())
        self._analytics_data = copy.deepcopy(seed_state.get("analytics_data", {}))
        self._directory_digest = copy.deepcopy(seed_state.get("directory_emails", {}))
        plots = seed_state.get(
            "plots_data", {"columns": ["file_path"], "file_paths": []}
        )
        self._plots_columns = list(plots.get("columns", ["file_path"]))
        self._plots_paths = list(plots.get("file_paths", []))
        self._extra_top = {
            k: copy.deepcopy(v)
            for k, v in seed_state.items()
            if k
            not in {
                "analytics_data",
                "calendar_events",
                "crm_data",
                "directory_emails",
                "emails",
                "plots_data",
                "project_tasks",
            }
        }
        self._tables: dict[str, dict[str, dict]] = {}
        self._columns: dict[str, list[str]] = {}
        self._initial_ids: dict[str, set[str]] = {}
        for table in TABLE_ID_COL:
            table_data = seed_state.get(table, {})
            cols = list(table_data.get("columns", TABLE_COLUMNS[table]))
            seed_rows = table_data.get("seed", {}) or {}
            self._columns[table] = cols
            rows: dict[str, dict] = {}
            for rid in sorted(seed_rows.keys()):
                rows[rid] = copy.deepcopy(seed_rows[rid])
            self._tables[table] = rows
            self._initial_ids[table] = set(rows.keys())
        self._directory = self._build_directory(seed_state)
        self._initialized = True

    @staticmethod
    def _build_directory(seed_state: dict) -> list[dict]:
        addresses: set[str] = set()
        for table, field in (
            ("calendar_events", "participant_email"),
            ("crm_data", "assigned_to_email"),
            ("emails", "sender/recipient"),
            ("project_tasks", "assigned_to_email"),
        ):
            for row in (seed_state.get(table, {}).get("seed", {}) or {}).values():
                value = row.get(field)
                if isinstance(value, str) and "@" in value:
                    addresses.add(value.strip().lower())
        entries = []
        for address in sorted(addresses):
            local = address.split("@", 1)[0]
            name = " ".join(part.capitalize() for part in local.split(".") if part)
            entries.append({"name": name, "email": address})
        return entries

    # -- state serialisation ----------------------------------------------

    def _serialize_table(self, table: str) -> dict:
        id_col = TABLE_ID_COL[table]
        cols = self._columns[table]
        non_id_cols = [c for c in cols if c != id_col]
        initial_ids = self._initial_ids[table]
        seed_out: dict[str, dict] = {}
        new_out: list[dict] = []
        for rid in sorted(self._tables[table].keys()):
            row = self._tables[table][rid]
            if rid in initial_ids:
                seed_out[rid] = copy.deepcopy(row)
            else:
                new_row = {c: copy.deepcopy(row.get(c)) for c in non_id_cols}
                new_out.append(new_row)
        new_out.sort(
            key=lambda r: json.dumps(r, sort_keys=True, ensure_ascii=False, default=str)
        )
        return {"columns": list(cols), "seed": seed_out, "new": new_out}

    def state(self) -> dict:
        if not self._initialized:
            return {}
        out: dict = {}
        for key in self._top_keys:
            if key == "analytics_data":
                out[key] = copy.deepcopy(self._analytics_data)
            elif key == "directory_emails":
                out[key] = copy.deepcopy(self._directory_digest)
            elif key == "plots_data":
                out[key] = {
                    "columns": list(self._plots_columns),
                    "file_paths": list(self._plots_paths),
                }
            elif key in TABLE_ID_COL:
                out[key] = self._serialize_table(key)
            else:
                out[key] = copy.deepcopy(self._extra_top.get(key))
        for key in (
            "analytics_data",
            "calendar_events",
            "crm_data",
            "directory_emails",
            "emails",
            "plots_data",
            "project_tasks",
        ):
            if key not in out:
                if key in TABLE_ID_COL:
                    out[key] = self._serialize_table(key)
                elif key == "analytics_data":
                    out[key] = copy.deepcopy(self._analytics_data)
                elif key == "directory_emails":
                    out[key] = copy.deepcopy(self._directory_digest)
                elif key == "plots_data":
                    out[key] = {
                        "columns": list(self._plots_columns),
                        "file_paths": list(self._plots_paths),
                    }
        return out

    # -- internal helpers --------------------------------------------------

    def _require_initialized(self) -> None:
        if not self._initialized:
            raise ToolError("environment has not been reset")

    def _next_id(self, table: str) -> str:
        rows = self._tables[table]
        max_num = -1
        for rid in rows:
            try:
                num = int(rid)
            except (TypeError, ValueError):
                continue
            if num > max_num:
                max_num = num
        return f"{max_num + 1:08d}"

    def _get_row(self, table: str, rid: str, id_label: str) -> dict:
        row = self._tables[table].get(rid)
        if row is None:
            raise ToolError(f"{id_label} not found: {rid}")
        return row

    @staticmethod
    def _arg_str(
        args: dict,
        key: str,
        *,
        allow_empty: bool = False,
        strip: bool = False,
        lower: bool = False,
    ) -> str:
        value = args.get(key)
        if not _is_str(value):
            raise ToolError(f"argument '{key}' must be a string")
        if not allow_empty and not value.strip():
            raise ToolError(f"argument '{key}' must not be empty")
        if strip:
            value = value.strip()
        if lower:
            value = value.lower()
        return value

    @staticmethod
    def _arg_opt_str(args: dict, key: str):
        if key not in args or args[key] is None:
            return None
        value = args[key]
        if not _is_str(value):
            raise ToolError(f"argument '{key}' must be a string")
        return value

    @staticmethod
    def _public_email(row: dict) -> dict:
        out = copy.deepcopy(row)
        out["sent_datetime"] = _unwrap_timestamp(out.get("sent_datetime"))
        return out

    # -- analytics helpers -------------------------------------------------

    def _analytic_date_range(self, args: dict) -> tuple[str, str]:
        tmin = self._arg_opt_str(args, "time_min")
        tmax = self._arg_opt_str(args, "time_max")
        tmin = _check_date(tmin, "time_min") if tmin is not None else ANALYTICS_MIN_DATE
        tmax = _check_date(tmax, "time_max") if tmax is not None else ANALYTICS_MAX_DATE
        if tmin > tmax:
            raise ToolError("time_min must not be after time_max")
        return tmin, tmax

    @staticmethod
    def _analytics_in_range(tmin: str, tmax: str) -> list[dict]:
        return [
            row
            for row in _analytics_rows()
            if tmin <= row["date_of_visit"] <= tmax
        ]

    # -- dispatch ----------------------------------------------------------

    def call(self, tool: str, args: dict) -> dict:
        raw_args = args
        try:
            if not _is_str(tool):
                raise ToolError("tool name must be a string")
            if args is None:
                args = {}
            if not isinstance(args, dict):
                raise ToolError("arguments must be an object")
            schema = TOOL_SCHEMAS.get(tool)
            if schema is None:
                raise ToolError(f"unknown tool '{tool}'")
            allowed, required = schema
            extra = set(args.keys()) - allowed
            if extra:
                raise ToolError(
                    "unexpected argument(s): " + ", ".join(sorted(map(str, extra)))
                )
            missing = {
                name for name in required if name not in args or args.get(name) is None
            }
            if missing:
                raise ToolError(
                    "missing required argument(s): " + ", ".join(sorted(missing))
                )
            self._require_initialized()
            handler = getattr(self, "_tool_" + tool.replace(".", "_"))
            result = handler(args)
            return {
                "tool": tool,
                "args": raw_args,
                "ok": True,
                "result": result,
                "error": None,
            }
        except ToolError as exc:
            return {
                "tool": tool,
                "args": raw_args,
                "ok": False,
                "result": None,
                "error": str(exc),
            }
        except Exception as exc:  # never crash on a tool call
            return {
                "tool": tool,
                "args": raw_args,
                "ok": False,
                "result": None,
                "error": f"internal error: {exc}",
            }

    # ==================================================================
    # analytics tools
    # ==================================================================

    def _tool_analytics_total_visits_count(self, args: dict) -> dict:
        tmin, tmax = self._analytic_date_range(args)
        counts: dict[str, int] = {}
        for row in self._analytics_in_range(tmin, tmax):
            d = row["date_of_visit"]
            counts[d] = counts.get(d, 0) + 1
        return {d: counts[d] for d in sorted(counts)}

    def _tool_analytics_engaged_users_count(self, args: dict) -> dict:
        tmin, tmax = self._analytic_date_range(args)
        counts: dict[str, int] = {}
        for row in self._analytics_in_range(tmin, tmax):
            d = row["date_of_visit"]
            counts.setdefault(d, 0)
            if row.get("user_engaged") == "True":
                counts[d] += 1
        return {d: counts[d] for d in sorted(counts)}

    def _tool_analytics_get_average_session_duration(self, args: dict) -> dict:
        tmin, tmax = self._analytic_date_range(args)
        totals: dict[str, float] = {}
        counts: dict[str, int] = {}
        for row in self._analytics_in_range(tmin, tmax):
            d = row["date_of_visit"]
            totals[d] = totals.get(d, 0.0) + float(row["session_duration_seconds"])
            counts[d] = counts.get(d, 0) + 1
        return {
            d: round(totals[d] / counts[d], 1) if counts[d] else 0.0
            for d in sorted(totals)
        }

    def _tool_analytics_traffic_source_count(self, args: dict) -> dict:
        tmin, tmax = self._analytic_date_range(args)
        source = self._arg_opt_str(args, "traffic_source")
        if source is not None and source not in TRAFFIC_SOURCES:
            raise ToolError(
                "traffic_source must be one of: " + ", ".join(TRAFFIC_SOURCES)
            )
        counts: dict[str, int] = {}
        for row in self._analytics_in_range(tmin, tmax):
            d = row["date_of_visit"]
            counts.setdefault(d, 0)
            if source is None or row["traffic_source"] == source:
                counts[d] += 1
        return {d: counts[d] for d in sorted(counts)}

    def _tool_analytics_get_visitor_information_by_id(self, args: dict) -> dict:
        visitor_id = args.get("visitor_id")
        if not _is_str(visitor_id):
            raise ToolError("argument 'visitor_id' must be a string")
        visitor_id = visitor_id.strip()
        if not visitor_id:
            raise ToolError("argument 'visitor_id' must not be empty")
        match = None
        for row in _analytics_rows():
            if row["visitor_id"] == visitor_id:
                match = row
                break
        if match is None and visitor_id.isdigit():
            padded = visitor_id.zfill(3)
            for row in _analytics_rows():
                if row["visitor_id"] == padded:
                    match = row
                    break
        if match is None:
            raise ToolError(f"visitor not found: {visitor_id}")
        return copy.deepcopy(match)

    def _tool_analytics_create_plot(self, args: dict) -> str:
        value = args.get("value_to_plot")
        if value not in PLOT_VALUES:
            raise ToolError(
                "value_to_plot must be one of: " + ", ".join(PLOT_VALUES)
            )
        plot_type = self._arg_opt_str(args, "plot_type")
        if plot_type is not None and plot_type not in PLOT_TYPES:
            raise ToolError("plot_type must be one of: " + ", ".join(PLOT_TYPES))
        tmin = self._arg_opt_str(args, "time_min")
        tmax = self._arg_opt_str(args, "time_max")
        tmin = _check_date(tmin, "time_min") if tmin is not None else ANALYTICS_MIN_DATE
        tmax = _check_date(tmax, "time_max") if tmax is not None else ANALYTICS_MAX_DATE
        if tmin > tmax:
            raise ToolError("time_min must not be after time_max")
        if plot_type:
            path = f"plots/{tmin}_{tmax}_{value}_{plot_type}.png"
        else:
            path = f"plots/{tmin}_{tmax}_{value}.png"
        self._plots_paths.append(path)
        return path

    # ==================================================================
    # calendar tools
    # ==================================================================

    def _tool_calendar_create_event(self, args: dict) -> str:
        event_name = self._arg_str(args, "event_name")
        participant = self._arg_str(args, "participant_email", strip=True, lower=True)
        event_start = _check_datetime(args.get("event_start"), "event_start")
        duration = _check_duration(args.get("duration"))
        event_id = self._next_id("calendar_events")
        row = {
            "event_id": event_id,
            "event_name": event_name,
            "participant_email": participant,
            "event_start": event_start,
            "duration": duration,
        }
        self._tables["calendar_events"][event_id] = row
        return event_id

    def _tool_calendar_delete_event(self, args: dict) -> str:
        event_id = self._arg_str(args, "event_id")
        self._get_row("calendar_events", event_id, "event")
        del self._tables["calendar_events"][event_id]
        return "Event deleted successfully."

    def _tool_calendar_update_event(self, args: dict) -> str:
        event_id = self._arg_str(args, "event_id")
        row = self._get_row("calendar_events", event_id, "event")
        field = self._arg_str(args, "field")
        if field not in _CALENDAR_EDIT_FIELDS:
            raise ToolError(
                "field must be one of: " + ", ".join(_CALENDAR_EDIT_FIELDS)
            )
        if "new_value" not in args or args.get("new_value") is None:
            raise ToolError("argument 'new_value' is required")
        if field == "event_name":
            new_value = self._arg_str(args, "new_value")
        elif field == "participant_email":
            new_value = self._arg_str(args, "new_value", strip=True, lower=True)
        elif field == "event_start":
            new_value = _check_datetime(args.get("new_value"), "new_value")
        else:
            new_value = _check_duration(args.get("new_value"), "new_value")
        row[field] = new_value
        return "Event updated successfully."

    def _tool_calendar_get_event_information_by_id(self, args: dict) -> dict:
        event_id = self._arg_str(args, "event_id")
        row = self._get_row("calendar_events", event_id, "event")
        field = self._arg_opt_str(args, "field")
        if field is None:
            return copy.deepcopy(row)
        if field not in _CALENDAR_FIELDS:
            raise ToolError("field must be one of: " + ", ".join(_CALENDAR_FIELDS))
        return {field: row.get(field)}

    def _tool_calendar_search_events(self, args: dict) -> list[dict]:
        query = self._arg_opt_str(args, "query")
        time_min = self._arg_opt_str(args, "time_min")
        time_max = self._arg_opt_str(args, "time_max")
        min_dt = (
            _parse_search_dt(time_min, "time_min", False)
            if time_min is not None
            else None
        )
        max_dt = (
            _parse_search_dt(time_max, "time_max", True)
            if time_max is not None
            else None
        )
        if min_dt is not None and max_dt is not None and min_dt > max_dt:
            raise ToolError("time_min must not be after time_max")
        terms = query.lower().split() if query else []
        results = []
        for event_id, row in self._tables["calendar_events"].items():
            start = datetime.strptime(row["event_start"], "%Y-%m-%d %H:%M:%S")
            end = start + timedelta(minutes=_duration_minutes(row["duration"]))
            if min_dt is not None and end < min_dt:
                continue
            if max_dt is not None and start > max_dt:
                continue
            if terms:
                hay = (
                    str(row.get("event_name", ""))
                    + " "
                    + str(row.get("participant_email", ""))
                ).lower()
                if not all(term in hay for term in terms):
                    continue
            results.append((start, event_id, row))
        results.sort(key=lambda item: (item[0], item[1]))
        return [copy.deepcopy(row) for _, _, row in results[:5]]

    # ==================================================================
    # company directory
    # ==================================================================

    def _tool_company_directory_find_email_address(self, args: dict) -> list[str]:
        name = args.get("name")
        if not _is_str(name):
            raise ToolError("argument 'name' must be a string")
        query = name.strip().lower()
        if not query:
            return []
        matches = []
        for entry in self._directory:
            if query in entry["name"].lower() or query in entry["email"].lower():
                matches.append(entry["email"])
        return sorted(set(matches))

    # ==================================================================
    # CRM tools
    # ==================================================================

    def _tool_customer_relationship_manager_add_customer(self, args: dict) -> str:
        customer_name = self._arg_str(args, "customer_name")
        assigned = self._arg_str(args, "assigned_to_email")
        status = self._arg_str(args, "status")
        if status not in CRM_STATUSES:
            raise ToolError("status must be one of: " + ", ".join(CRM_STATUSES))
        customer_email = self._arg_opt_str(args, "customer_email")
        customer_phone = self._arg_opt_str(args, "customer_phone")
        last_contact = self._arg_opt_str(args, "last_contact_date")
        if last_contact is not None:
            _check_date(last_contact, "last_contact_date")
        product = self._arg_opt_str(args, "product_interest")
        if product is not None and product not in CRM_PRODUCTS:
            raise ToolError(
                "product_interest must be one of: " + ", ".join(CRM_PRODUCTS)
            )
        notes = self._arg_opt_str(args, "notes")
        follow_up = self._arg_opt_str(args, "follow_up_by")
        if follow_up is not None:
            _check_date(follow_up, "follow_up_by")
        customer_id = self._next_id("crm_data")
        row = {
            "customer_id": customer_id,
            "assigned_to_email": assigned,
            "customer_name": customer_name,
            "customer_email": customer_email,
            "customer_phone": customer_phone,
            "last_contact_date": last_contact,
            "product_interest": product,
            "status": status,
            "follow_up_by": follow_up,
            "notes": notes,
        }
        self._tables["crm_data"][customer_id] = row
        return customer_id

    def _tool_customer_relationship_manager_delete_customer(self, args: dict) -> str:
        customer_id = self._arg_str(args, "customer_id")
        self._get_row("crm_data", customer_id, "customer")
        del self._tables["crm_data"][customer_id]
        return "Customer deleted successfully."

    def _tool_customer_relationship_manager_update_customer(self, args: dict) -> str:
        customer_id = self._arg_str(args, "customer_id")
        row = self._get_row("crm_data", customer_id, "customer")
        field = self._arg_str(args, "field")
        if field not in _CRM_EDIT_FIELDS:
            raise ToolError("field must be one of: " + ", ".join(_CRM_EDIT_FIELDS))
        if "new_value" not in args:
            raise ToolError("argument 'new_value' is required")
        new_value = args.get("new_value")
        if field == "status":
            if new_value not in CRM_STATUSES:
                raise ToolError("status must be one of: " + ", ".join(CRM_STATUSES))
        elif field == "product_interest":
            if new_value not in CRM_PRODUCTS:
                raise ToolError(
                    "product_interest must be one of: " + ", ".join(CRM_PRODUCTS)
                )
        elif field in ("last_contact_date", "follow_up_by"):
            if new_value is not None:
                _check_date(new_value, field)
        elif field in ("customer_name", "assigned_to_email"):
            if not _is_str(new_value) or not new_value.strip():
                raise ToolError(
                    f"argument 'new_value' for {field} must be a non-empty string"
                )
        else:
            if new_value is not None and not _is_str(new_value):
                raise ToolError(
                    f"argument 'new_value' for {field} must be a string or null"
                )
        row[field] = new_value
        return "Customer updated successfully."

    def _tool_customer_relationship_manager_search_customers(
        self, args: dict
    ) -> list[dict]:
        customer_name = self._arg_opt_str(args, "customer_name")
        customer_email = self._arg_opt_str(args, "customer_email")
        product = self._arg_opt_str(args, "product_interest")
        status = self._arg_opt_str(args, "status")
        assigned = self._arg_opt_str(args, "assigned_to_email")
        lc_min = self._arg_opt_str(args, "last_contact_date_min")
        lc_max = self._arg_opt_str(args, "last_contact_date_max")
        fu_min = self._arg_opt_str(args, "follow_up_by_min")
        fu_max = self._arg_opt_str(args, "follow_up_by_max")
        if lc_min is not None:
            _check_date(lc_min, "last_contact_date_min")
        if lc_max is not None:
            _check_date(lc_max, "last_contact_date_max")
        if fu_min is not None:
            _check_date(fu_min, "follow_up_by_min")
        if fu_max is not None:
            _check_date(fu_max, "follow_up_by_max")
        results = []
        for customer_id in sorted(self._tables["crm_data"].keys()):
            row = self._tables["crm_data"][customer_id]
            if customer_name is not None:
                value = row.get("customer_name")
                if not isinstance(value, str) or customer_name.lower() not in value.lower():
                    continue
            if customer_email is not None:
                value = row.get("customer_email")
                if not isinstance(value, str) or customer_email.lower() not in value.lower():
                    continue
            if product is not None and row.get("product_interest") != product:
                continue
            if status is not None and row.get("status") != status:
                continue
            if assigned is not None:
                value = row.get("assigned_to_email")
                if not isinstance(value, str) or value.lower() != assigned.lower():
                    continue
            if lc_min is not None or lc_max is not None:
                value = row.get("last_contact_date")
                if not isinstance(value, str):
                    continue
                if lc_min is not None and value < lc_min:
                    continue
                if lc_max is not None and value > lc_max:
                    continue
            if fu_min is not None or fu_max is not None:
                value = row.get("follow_up_by")
                if not isinstance(value, str):
                    continue
                if fu_min is not None and value < fu_min:
                    continue
                if fu_max is not None and value > fu_max:
                    continue
            results.append(copy.deepcopy(row))
        return results[:5]

    # ==================================================================
    # email tools
    # ==================================================================

    def _tool_email_send_email(self, args: dict) -> str:
        recipient = self._arg_str(args, "recipient", strip=True, lower=True)
        subject = self._arg_str(args, "subject", allow_empty=True)
        body = self._arg_str(args, "body", allow_empty=True)
        email_id = self._next_id("emails")
        row = {
            "email_id": email_id,
            "inbox/outbox": "outbox",
            "subject": subject,
            "sender/recipient": recipient,
            "sent_datetime": {"$type": "Timestamp", "value": NOW_STR},
            "body": body,
        }
        self._tables["emails"][email_id] = row
        return "Email sent successfully."

    def _tool_email_reply_email(self, args: dict) -> str:
        email_id = self._arg_str(args, "email_id")
        source = self._get_row("emails", email_id, "email")
        body = self._arg_str(args, "body", allow_empty=True)
        recipient = _unwrap_timestamp(source.get("sender/recipient"))
        if not _is_str(recipient):
            recipient = str(recipient)
        recipient = recipient.strip().lower()
        new_id = self._next_id("emails")
        row = {
            "email_id": new_id,
            "inbox/outbox": "outbox",
            "subject": source.get("subject", ""),
            "sender/recipient": recipient,
            "sent_datetime": {"$type": "Timestamp", "value": NOW_STR},
            "body": body,
        }
        self._tables["emails"][new_id] = row
        return "Email replied successfully."

    def _tool_email_forward_email(self, args: dict) -> str:
        email_id = self._arg_str(args, "email_id")
        source = self._get_row("emails", email_id, "email")
        recipient = self._arg_str(args, "recipient", strip=True, lower=True)
        new_id = self._next_id("emails")
        row = {
            "email_id": new_id,
            "inbox/outbox": "outbox",
            "subject": "FW: " + str(source.get("subject", "")),
            "sender/recipient": recipient,
            "sent_datetime": {"$type": "Timestamp", "value": NOW_STR},
            "body": source.get("body", ""),
        }
        self._tables["emails"][new_id] = row
        return "Email forwarded successfully."

    def _tool_email_delete_email(self, args: dict) -> str:
        email_id = self._arg_str(args, "email_id")
        self._get_row("emails", email_id, "email")
        del self._tables["emails"][email_id]
        return "Email deleted successfully."

    def _tool_email_get_email_information_by_id(self, args: dict) -> dict:
        email_id = self._arg_str(args, "email_id")
        row = self._get_row("emails", email_id, "email")
        field = self._arg_opt_str(args, "field")
        if field is None:
            return self._public_email(row)
        if field not in _EMAIL_FIELD_MAP:
            raise ToolError(
                "field must be one of: " + ", ".join(sorted(_EMAIL_FIELD_MAP))
            )
        col = _EMAIL_FIELD_MAP[field]
        value = _unwrap_timestamp(row.get(col))
        return {field: value}

    def _tool_email_search_emails(self, args: dict) -> list[dict]:
        query = self._arg_opt_str(args, "query")
        date_min = self._arg_opt_str(args, "date_min")
        date_max = self._arg_opt_str(args, "date_max")
        dmin = (
            _normalise_email_date_bound(date_min, "date_min")
            if date_min is not None
            else None
        )
        dmax = (
            _normalise_email_date_bound(date_max, "date_max")
            if date_max is not None
            else None
        )
        if dmin is not None and dmax is not None and dmin > dmax:
            raise ToolError("date_min must not be after date_max")
        terms = query.lower().split() if query else []
        results = []
        for email_id, row in self._tables["emails"].items():
            sent = _unwrap_timestamp(row.get("sent_datetime"))
            sent_str = str(sent) if sent is not None else ""
            if dmin is not None and sent_str[:10] < dmin:
                continue
            if dmax is not None and sent_str[:10] > dmax:
                continue
            if terms:
                hay = (
                    str(row.get("subject", ""))
                    + "\n"
                    + str(row.get("body", ""))
                    + "\n"
                    + str(row.get("sender/recipient", ""))
                ).lower()
                if not all(term in hay for term in terms):
                    continue
            results.append((sent_str, email_id, row))
        results.sort(key=lambda item: (item[0], item[1]), reverse=True)
        return [self._public_email(row) for _, _, row in results[:5]]

    # ==================================================================
    # project management tools
    # ==================================================================

    def _tool_project_management_create_task(self, args: dict) -> str:
        task_name = self._arg_str(args, "task_name")
        assigned = self._arg_str(args, "assigned_to_email")
        list_name = self._arg_str(args, "list_name")
        if list_name not in PM_LISTS:
            raise ToolError("list_name must be one of: " + ", ".join(PM_LISTS))
        due_date = _check_date(args.get("due_date"), "due_date")
        board = self._arg_str(args, "board")
        if board not in PM_BOARDS:
            raise ToolError("board must be one of: " + ", ".join(PM_BOARDS))
        task_id = self._next_id("project_tasks")
        row = {
            "task_id": task_id,
            "task_name": task_name,
            "assigned_to_email": assigned,
            "list_name": list_name,
            "due_date": due_date,
            "board": board,
        }
        self._tables["project_tasks"][task_id] = row
        return task_id

    def _tool_project_management_delete_task(self, args: dict) -> str:
        task_id = self._arg_str(args, "task_id")
        self._get_row("project_tasks", task_id, "task")
        del self._tables["project_tasks"][task_id]
        return "Task deleted successfully."

    def _tool_project_management_update_task(self, args: dict) -> str:
        task_id = self._arg_str(args, "task_id")
        row = self._get_row("project_tasks", task_id, "task")
        field = self._arg_str(args, "field")
        if field not in _PM_EDIT_FIELDS:
            raise ToolError("field must be one of: " + ", ".join(_PM_EDIT_FIELDS))
        if "new_value" not in args or args.get("new_value") is None:
            raise ToolError("argument 'new_value' is required")
        if field == "task_name":
            new_value = self._arg_str(args, "new_value")
        elif field == "assigned_to_email":
            new_value = self._arg_str(args, "new_value")
        elif field == "list_name":
            new_value = self._arg_str(args, "new_value")
            if new_value not in PM_LISTS:
                raise ToolError("list_name must be one of: " + ", ".join(PM_LISTS))
        elif field == "due_date":
            new_value = _check_date(args.get("new_value"), "new_value")
        else:
            new_value = self._arg_str(args, "new_value")
            if new_value not in PM_BOARDS:
                raise ToolError("board must be one of: " + ", ".join(PM_BOARDS))
        row[field] = new_value
        return "Task updated successfully."

    def _tool_project_management_get_task_information_by_id(self, args: dict) -> dict:
        task_id = self._arg_str(args, "task_id")
        row = self._get_row("project_tasks", task_id, "task")
        field = self._arg_opt_str(args, "field")
        if field is None:
            return copy.deepcopy(row)
        if field not in _PM_FIELDS:
            raise ToolError("field must be one of: " + ", ".join(_PM_FIELDS))
        return {field: row.get(field)}

    def _tool_project_management_search_tasks(self, args: dict) -> list[dict]:
        task_name = self._arg_opt_str(args, "task_name")
        assigned = self._arg_opt_str(args, "assigned_to_email")
        list_name = self._arg_opt_str(args, "list_name")
        due_date = self._arg_opt_str(args, "due_date")
        board = self._arg_opt_str(args, "board")
        if due_date is not None:
            _check_date(due_date, "due_date")
        results = []
        for task_id in sorted(self._tables["project_tasks"].keys()):
            row = self._tables["project_tasks"][task_id]
            if task_name is not None:
                value = row.get("task_name")
                if not isinstance(value, str) or task_name.lower() not in value.lower():
                    continue
            if assigned is not None:
                value = row.get("assigned_to_email")
                if not isinstance(value, str) or value.lower() != assigned.lower():
                    continue
            if list_name is not None and row.get("list_name") != list_name:
                continue
            if due_date is not None and row.get("due_date") != due_date:
                continue
            if board is not None and row.get("board") != board:
                continue
            results.append(copy.deepcopy(row))
            if len(results) >= 200:
                break
        return results
