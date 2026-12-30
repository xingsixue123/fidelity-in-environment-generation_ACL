"""Deterministic tool simulator for the workplace evaluation environment."""

from __future__ import annotations

import copy
import json
import math
import os
import re
from datetime import datetime, timedelta


NOW = datetime(2023, 11, 30, 0, 0, 0)
NOW_STR = "2023-11-30 00:00:00"

DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)

STATUS_VALUES = ["Qualified", "Won", "Lost", "Lead", "Proposal"]
PRODUCT_VALUES = ["Software", "Hardware", "Services", "Consulting", "Training"]
LIST_VALUES = ["Backlog", "In Progress", "In Review", "Completed"]
BOARD_VALUES = ["Back end", "Front end", "Design"]
PLOT_VALUES = [
    "total_visits",
    "session_duration_seconds",
    "user_engaged",
    "visits_direct",
    "visits_referral",
    "visits_search_engine",
    "visits_social_media",
]
PLOT_TYPES = ["bar", "line", "scatter", "histogram"]
TRAFFIC_SOURCES = ["direct", "referral", "search engine", "social media"]


class ToolError(Exception):
    pass


def _convert_arg(value):
    if value is None:
        return None
    if isinstance(value, str):
        return value
    return str(value)


def _missing(value) -> bool:
    return value is None or value == ""


def _parse_timestamp(value: str) -> datetime:
    if not isinstance(value, str):
        value = str(value)
    text = value.strip()
    match = re.fullmatch(
        r"(\d{4})[-/](\d{1,2})[-/](\d{1,2})"
        r"(?:[ T](\d{1,2}):(\d{1,2})(?::(\d{1,2})(?:\.(\d+))?)?)?",
        text,
    )
    if not match:
        raise ToolError("DateParseError: could not parse date/time value")
    year, month, day = int(match.group(1)), int(match.group(2)), int(match.group(3))
    hour = int(match.group(4) or 0)
    minute = int(match.group(5) or 0)
    second = int(match.group(6) or 0)
    fraction = match.group(7) or "0"
    microsecond = int((fraction + "000000")[:6])
    try:
        return datetime(year, month, day, hour, minute, second, microsecond)
    except ValueError as exc:
        raise ToolError("DateParseError: could not parse date/time value") from exc


def _is_nan(value) -> bool:
    return isinstance(value, float) and math.isnan(value)


def _state_cell(value):
    if value is None or _is_nan(value):
        return None
    return value


def _json_sort_key(row: dict) -> str:
    return json.dumps(row, sort_keys=True, ensure_ascii=False, default=str)


def _build_analytics_rows():
    """Build the fixed read-only analytics table (1000 rows, 2023-09-01..29)."""
    rows = []
    start = datetime(2023, 9, 1)
    day_count = 90  # 2023-09-01 through 2023-11-29
    counts = [11] * day_count
    for i in range(10):
        counts[i] += 1  # 990 + 10 = 1000 rows
    visitor_number = 0
    sources = ["direct", "referral", "search engine", "social media"]
    for day_index in range(day_count):
        date_str = (start + timedelta(days=day_index)).strftime("%Y-%m-%d")
        day_base = 25 + (day_index % 12)  # daily averages stay in [22, 39]
        for row_in_day in range(counts[day_index]):
            visitor_id = f"{visitor_number % 1000:03d}"
            page_views = 1 + (visitor_number % 5)
            duration = float(day_base + ((visitor_number + row_in_day) % 7) - 3)
            source = sources[visitor_number % len(sources)]
            if day_index == 10:
                engaged = False
            else:
                engaged = ((visitor_number + day_index) % 3) == 0
            rows.append(
                {
                    "date_of_visit": date_str,
                    "visitor_id": visitor_id,
                    "page_views": page_views,
                    "session_duration_seconds": duration,
                    "traffic_source": source,
                    "user_engaged": engaged,
                }
            )
            visitor_number += 1
    return rows


class _Table:
    def __init__(
        self,
        raw: dict,
        id_col: str,
        empty_to_nan: bool = False,
        sort_col: str | None = None,
    ):
        self.columns = list(raw["columns"])
        self.id_col = id_col
        self.seed_ids = set(raw.get("seed", {}).keys())
        self.rows = []
        for row_id, row in raw.get("seed", {}).items():
            internal = {}
            for col in self.columns:
                value = row.get(col)
                if empty_to_nan and value is None:
                    value = float("nan")
                internal[col] = value
            internal["_created"] = False
            self.rows.append(internal)
        if sort_col is not None:
            self.rows.sort(
                key=lambda row: (
                    str(row.get(sort_col) or ""),
                    str(row.get(self.id_col) or ""),
                )
            )
        for row in raw.get("new", []):
            internal = {col: row.get(col) for col in self.columns}
            internal[self.id_col] = None
            internal["_created"] = True
            self.rows.append(internal)

    def current_ids(self):
        return [row[self.id_col] for row in self.rows if row.get(self.id_col) is not None]

    def next_id(self) -> str:
        ids = self.current_ids()
        if not ids:
            return "00000000"
        highest = max(int(x) for x in ids)
        return str(highest + 1).zfill(8)

    def find(self, row_id):
        if row_id is None:
            return None
        for row in self.rows:
            if row[self.id_col] == row_id:
                return row
        return None

    def delete(self, row_id) -> bool:
        for index, row in enumerate(self.rows):
            if row[self.id_col] == row_id:
                del self.rows[index]
                return True
        return False

    def record_for_state(self, row: dict, email_table: bool = False):
        record = {}
        for col in self.columns:
            value = row.get(col)
            if email_table and col == "sent_datetime" and row.get("_created"):
                record[col] = {"$type": "Timestamp", "value": value}
            else:
                record[col] = _state_cell(value)
        return record

    def snapshot(self, email_table: bool = False):
        seed_items = []
        new = []
        for row in self.rows:
            row_id = row[self.id_col]
            if row_id in self.seed_ids:
                seed_items.append((row_id, self.record_for_state(row, email_table=email_table)))
            else:
                record = self.record_for_state(row, email_table=email_table)
                record.pop(self.id_col, None)
                new.append(record)
        seed_items.sort(key=lambda item: item[0])
        seed = {row_id: record for row_id, record in seed_items}
        new.sort(key=_json_sort_key)
        return {"columns": list(self.columns), "seed": seed, "new": new}


class Env:
    def __init__(self):
        self._pre_states_dir = os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES)
        self._index = None
        self._base_state = None
        self._analytics_rows = _build_analytics_rows()
        self._load_base_state()
        self.reset("state_000")

    def _task_map(self):
        if self._index is not None:
            return self._index
        self._index = {}
        norm = os.path.normpath(self._pre_states_dir)
        parent = os.path.dirname(norm)
        index_path = os.path.join(parent, "pre_state_index.json")
        if os.path.isfile(index_path):
            try:
                with open(index_path, "r", encoding="utf-8") as handle:
                    self._index = json.load(handle)
            except Exception:
                self._index = {}
        return self._index

    def _state_path_for(self, task_id: str) -> str:
        norm = os.path.normpath(self._pre_states_dir)
        parent = os.path.dirname(norm)
        task_map = self._task_map()
        rel = task_map.get(task_id, "pre_states/state_000.json")
        candidates = [
            os.path.join(norm, os.path.basename(rel)),
            os.path.join(parent, rel),
            os.path.join(norm, rel),
        ]
        for candidate in candidates:
            if os.path.isfile(candidate):
                return candidate
        fallback = os.path.join(norm, "state_000.json")
        if os.path.isfile(fallback):
            return fallback
        raise FileNotFoundError("no pre-state file found")

    def _load_base_state(self):
        try:
            path = self._state_path_for("calendar/001")
            with open(path, "r", encoding="utf-8") as handle:
                self._base_state = json.load(handle)
        except Exception:
            self._base_state = {
                "analytics_data": {"rows": 1000, "sha256": ""},
                "calendar_events": {
                    "columns": ["event_id", "event_name", "participant_email", "event_start", "duration"],
                    "seed": {},
                    "new": [],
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
                    "seed": {},
                    "new": [],
                },
                "directory_emails": {"rows": 20, "sha256": ""},
                "emails": {
                    "columns": [
                        "email_id",
                        "inbox/outbox",
                        "sender/recipient",
                        "subject",
                        "sent_datetime",
                        "body",
                    ],
                    "seed": {},
                    "new": [],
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
                    "seed": {},
                    "new": [],
                },
            }

    def reset(self, task_id: str) -> None:
        if task_id:
            try:
                path = self._state_path_for(task_id)
                with open(path, "r", encoding="utf-8") as handle:
                    raw = json.load(handle)
            except Exception:
                raw = copy.deepcopy(self._base_state)
        else:
            raw = copy.deepcopy(self._base_state)
        self._raw = raw
        self.calendar = _Table(raw["calendar_events"], "event_id", sort_col="event_start")
        self.crm = _Table(raw["crm_data"], "customer_id", empty_to_nan=True)
        self.emails = _Table(raw["emails"], "email_id")
        self.tasks = _Table(raw["project_tasks"], "task_id")
        self._plots = list(raw.get("plots_data", {}).get("file_paths", []))
        self._analytics_stub = copy.deepcopy(raw.get("analytics_data", {}))
        self._directory_stub = copy.deepcopy(raw.get("directory_emails", {}))
        self._directory = self._build_directory(raw)

    def _build_directory(self, raw: dict):
        addresses = set()
        for table_name, id_col in [
            ("calendar_events", "event_id"),
            ("crm_data", "customer_id"),
            ("emails", "email_id"),
            ("project_tasks", "task_id"),
        ]:
            for row in raw.get(table_name, {}).get("seed", {}).values():
                for col in ("participant_email", "assigned_to_email", "sender/recipient"):
                    value = row.get(col)
                    if isinstance(value, str) and value.endswith("@atlas.com"):
                        addresses.add(value.lower())
        return sorted(addresses)

    def state(self) -> dict:
        return {
            "analytics_data": copy.deepcopy(self._analytics_stub),
            "calendar_events": self.calendar.snapshot(),
            "crm_data": self.crm.snapshot(),
            "directory_emails": copy.deepcopy(self._directory_stub),
            "emails": self.emails.snapshot(email_table=True),
            "plots_data": {
                "columns": ["file_path"],
                "file_paths": sorted(self._plots),
            },
            "project_tasks": self.tasks.snapshot(),
        }

    # ------------------------------------------------------------------
    # Dispatch
    # ------------------------------------------------------------------
    def call(self, tool: str, args: dict) -> dict:
        original_args = copy.deepcopy(args) if isinstance(args, dict) else args
        try:
            if not isinstance(tool, str):
                raise ToolError("tool name must be a string")
            if not isinstance(args, dict):
                raise ToolError("arguments must be an object")
            handler_spec = self._tool_specs().get(tool)
            if handler_spec is None:
                raise ToolError(f"unknown tool '{tool}'")
            allowed, func = handler_spec
            unknown = [key for key in args.keys() if key not in allowed]
            if unknown:
                raise ToolError(f"unknown argument '{unknown[0]}' for tool '{tool}'")
            converted = {key: _convert_arg(value) for key, value in args.items()}
            result = func(converted)
            return {
                "tool": tool,
                "args": original_args,
                "ok": True,
                "result": result,
                "error": None,
            }
        except ToolError as exc:
            return {
                "tool": tool,
                "args": original_args,
                "ok": False,
                "result": None,
                "error": str(exc),
            }
        except Exception as exc:  # never crash
            return {
                "tool": tool,
                "args": original_args,
                "ok": False,
                "result": None,
                "error": f"{type(exc).__name__}: {exc}",
            }

    def _tool_specs(self):
        return {
            "analytics.create_plot": (
                {"time_min", "time_max", "value_to_plot", "plot_type"},
                self._create_plot,
            ),
            "analytics.engaged_users_count": (
                {"time_min", "time_max"},
                self._engaged_users_count,
            ),
            "analytics.get_average_session_duration": (
                {"time_min", "time_max"},
                self._get_average_session_duration,
            ),
            "analytics.get_visitor_information_by_id": (
                {"visitor_id"},
                self._get_visitor_information_by_id,
            ),
            "analytics.total_visits_count": (
                {"time_min", "time_max"},
                self._total_visits_count,
            ),
            "analytics.traffic_source_count": (
                {"time_min", "time_max", "traffic_source"},
                self._traffic_source_count,
            ),
            "calendar.create_event": (
                {"event_name", "participant_email", "event_start", "duration"},
                self._create_event,
            ),
            "calendar.delete_event": ({"event_id"}, self._delete_event),
            "calendar.get_event_information_by_id": (
                {"event_id", "field"},
                self._get_event_information_by_id,
            ),
            "calendar.search_events": (
                {"query", "time_min", "time_max"},
                self._search_events,
            ),
            "calendar.update_event": (
                {"event_id", "field", "new_value"},
                self._update_event,
            ),
            "company_directory.find_email_address": (
                {"name"},
                self._find_email_address,
            ),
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
                self._add_customer,
            ),
            "customer_relationship_manager.delete_customer": (
                {"customer_id"},
                self._delete_customer,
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
                self._search_customers,
            ),
            "customer_relationship_manager.update_customer": (
                {"customer_id", "field", "new_value"},
                self._update_customer,
            ),
            "email.delete_email": ({"email_id"}, self._delete_email),
            "email.forward_email": (
                {"email_id", "recipient"},
                self._forward_email,
            ),
            "email.get_email_information_by_id": (
                {"email_id", "field"},
                self._get_email_information_by_id,
            ),
            "email.reply_email": ({"email_id", "body"}, self._reply_email),
            "email.search_emails": (
                {"query", "date_min", "date_max"},
                self._search_emails,
            ),
            "email.send_email": (
                {"recipient", "subject", "body"},
                self._send_email,
            ),
            "project_management.create_task": (
                {"task_name", "assigned_to_email", "list_name", "due_date", "board"},
                self._create_task,
            ),
            "project_management.delete_task": ({"task_id"}, self._delete_task),
            "project_management.get_task_information_by_id": (
                {"task_id", "field"},
                self._get_task_information_by_id,
            ),
            "project_management.search_tasks": (
                {"task_name", "assigned_to_email", "list_name", "due_date", "board"},
                self._search_tasks,
            ),
            "project_management.update_task": (
                {"task_id", "field", "new_value"},
                self._update_task,
            ),
        }

    # ------------------------------------------------------------------
    # Analytic helpers
    # ------------------------------------------------------------------
    def _analytics_filter(self, time_min=None, time_max=None):
        rows = self._analytics_rows
        if time_min:
            rows = [r for r in rows if r["date_of_visit"] >= time_min]
        if time_max:
            rows = [r for r in rows if r["date_of_visit"] <= time_max]
        return rows

    @staticmethod
    def _group_days(rows, value_fn):
        grouped = {}
        for row in rows:
            key = row["date_of_visit"]
            grouped.setdefault(key, []).append(row)
        return {day: value_fn(items) for day, items in sorted(grouped.items())}

    def _total_visits_count(self, args):
        rows = self._analytics_filter(args.get("time_min"), args.get("time_max"))
        return self._group_days(rows, lambda items: len(items))

    def _engaged_users_count(self, args):
        rows = self._analytics_filter(args.get("time_min"), args.get("time_max"))
        return self._group_days(
            rows, lambda items: sum(1 for r in items if bool(r["user_engaged"]))
        )

    def _traffic_source_count(self, args):
        rows = self._analytics_filter(args.get("time_min"), args.get("time_max"))
        source = args.get("traffic_source")
        if source:
            return self._group_days(
                rows,
                lambda items: sum(1 for r in items if r["traffic_source"] == source),
            )
        return self._group_days(rows, lambda items: len(items))

    def _get_average_session_duration(self, args):
        rows = self._analytics_filter(args.get("time_min"), args.get("time_max"))
        return self._group_days(
            rows,
            lambda items: sum(r["session_duration_seconds"] for r in items) / len(items),
        )

    def _get_visitor_information_by_id(self, args):
        visitor_id = args.get("visitor_id")
        if _missing(visitor_id):
            raise ToolError("Visitor ID not provided.")
        return [copy.deepcopy(r) for r in self._analytics_rows if r["visitor_id"] == visitor_id]

    def _create_plot(self, args):
        time_min = args.get("time_min")
        time_max = args.get("time_max")
        value_to_plot = args.get("value_to_plot")
        plot_type = args.get("plot_type")
        if _missing(time_min):
            raise ToolError("Start date not provided.")
        if _missing(time_max):
            raise ToolError("End date not provided.")
        if value_to_plot not in PLOT_VALUES:
            raise ToolError("Value to plot must be one of: " + ", ".join(PLOT_VALUES) + ".")
        if plot_type not in PLOT_TYPES:
            raise ToolError("Plot type must be one of: " + ", ".join(PLOT_TYPES) + ".")
        path = f"plots/{time_min}_{time_max}_{value_to_plot}_{plot_type}.png"
        self._plots.append(path)
        return path

    # ------------------------------------------------------------------
    # Email tools
    # ------------------------------------------------------------------
    @staticmethod
    def _email_output(row):
        return {
            "email_id": row.get("email_id"),
            "inbox/outbox": row.get("inbox/outbox"),
            "sender/recipient": row.get("sender/recipient"),
            "subject": row.get("subject"),
            "sent_datetime": row.get("sent_datetime"),
            "body": row.get("body"),
        }

    def _email_row(self, email_id):
        return self.emails.find(email_id)

    def _send_email(self, args):
        recipient = args.get("recipient")
        subject = args.get("subject")
        body = args.get("body")
        if _missing(recipient) or _missing(subject) or _missing(body):
            raise ToolError("Recipient, subject, or body not provided.")
        if "@" not in recipient or "." not in recipient:
            raise ToolError("Invalid recipient email address.")
        new_id = self.emails.next_id()
        row = {
            "email_id": new_id,
            "inbox/outbox": "outbox",
            "sender/recipient": recipient.lower(),
            "subject": subject,
            "sent_datetime": NOW_STR,
            "body": body,
            "_created": True,
        }
        self.emails.rows.append(row)
        return "Email sent successfully."

    def _reply_email(self, args):
        email_id = args.get("email_id")
        body = args.get("body")
        if _missing(email_id) or _missing(body):
            raise ToolError("Email ID or body not provided.")
        original = self._email_row(email_id)
        if original is None:
            raise ToolError("Email not found.")
        new_id = self.emails.next_id()
        row = {
            "email_id": new_id,
            "inbox/outbox": "outbox",
            "sender/recipient": str(original.get("sender/recipient") or "").lower(),
            "subject": original.get("subject"),
            "sent_datetime": NOW_STR,
            "body": body,
            "_created": True,
        }
        self.emails.rows.append(row)
        return "Email replied successfully."

    def _forward_email(self, args):
        email_id = args.get("email_id")
        recipient = args.get("recipient")
        if _missing(email_id) or _missing(recipient):
            raise ToolError("Email ID or recipient not provided.")
        original = self._email_row(email_id)
        if original is None:
            raise ToolError("Email not found.")
        if "@" not in recipient or "." not in recipient:
            raise ToolError("Invalid recipient email address.")
        new_id = self.emails.next_id()
        row = {
            "email_id": new_id,
            "inbox/outbox": "outbox",
            "sender/recipient": recipient.lower(),
            "subject": "FW: " + str(original.get("subject") or ""),
            "sent_datetime": NOW_STR,
            "body": original.get("body"),
            "_created": True,
        }
        self.emails.rows.append(row)
        return "Email forwarded successfully."

    def _delete_email(self, args):
        email_id = args.get("email_id")
        if _missing(email_id):
            raise ToolError("Email ID not provided.")
        if not self.emails.delete(email_id):
            raise ToolError("Email not found.")
        return "Email deleted successfully."

    def _get_email_information_by_id(self, args):
        email_id = args.get("email_id")
        field = args.get("field")
        if _missing(email_id):
            raise ToolError("Email ID not provided.")
        if _missing(field):
            raise ToolError("Field not provided.")
        row = self._email_row(email_id)
        if row is None:
            raise ToolError("Email not found.")
        aliases = {
            "sender": "sender/recipient",
            "sent_date": "sent_datetime",
        }
        column = aliases.get(field, field)
        if column not in self.emails.columns:
            raise ToolError("Field not found.")
        value = row.get(column)
        if _is_nan(value):
            value = float("nan")
        return {field: copy.deepcopy(value)}

    def _search_emails(self, args):
        if "query" in args:
            query = args.get("query")
        else:
            query = ""
        if query is None:
            raise ToolError("AttributeError: 'NoneType' object has no attribute 'lower'")
        date_min = args.get("date_min")
        date_max = args.get("date_max")
        min_date = None
        max_date = None
        if date_min:
            min_date = _parse_timestamp(date_min).date()
        if date_max:
            max_date = _parse_timestamp(date_max).date()
        words = query.lower().split()
        matches = []
        for row in self.emails.rows:
            subject = row.get("subject")
            body = row.get("body")
            sender = row.get("sender/recipient")
            subject_text = "" if subject is None or _is_nan(subject) else str(subject)
            body_text = "" if body is None or _is_nan(body) else str(body)
            sender_text = "" if sender is None or _is_nan(sender) else str(sender)
            haystack = f"{subject_text} {body_text} {sender_text}".lower()
            if not all(word in haystack for word in words):
                continue
            sent_text = str(row.get("sent_datetime") or "")
            try:
                sent_dt = _parse_timestamp(sent_text)
            except ToolError:
                sent_dt = None
            if min_date is not None and (sent_dt is None or sent_dt.date() < min_date):
                continue
            if max_date is not None and (sent_dt is None or sent_dt.date() > max_date):
                continue
            matches.append((row, sent_text))
        matches.sort(key=lambda item: (item[1], str(item[0].get("email_id") or "")), reverse=True)
        matches = matches[:5]
        all_midnight = bool(matches) and all(
            text.endswith(" 00:00:00") for _, text in matches
        )
        output = []
        for row, sent_text in matches:
            record = self._email_output(row)
            if all_midnight and sent_text.endswith(" 00:00:00"):
                record["sent_datetime"] = sent_text.split(" ")[0]
            else:
                record["sent_datetime"] = sent_text
            output.append(record)
        return output

    # ------------------------------------------------------------------
    # Calendar tools
    # ------------------------------------------------------------------
    @staticmethod
    def _event_output(row):
        return {
            "event_id": row.get("event_id"),
            "event_name": row.get("event_name"),
            "participant_email": row.get("participant_email"),
            "event_start": row.get("event_start"),
            "duration": row.get("duration"),
        }

    def _create_event(self, args):
        event_name = args.get("event_name")
        participant_email = args.get("participant_email")
        event_start = args.get("event_start")
        duration = args.get("duration")
        if _missing(event_name):
            raise ToolError("Event name not provided.")
        if _missing(participant_email):
            raise ToolError("Participant email not provided.")
        if _missing(event_start):
            raise ToolError("Event start not provided.")
        if _missing(duration):
            raise ToolError("Event duration not provided.")
        new_id = self.calendar.next_id()
        row = {
            "event_id": new_id,
            "event_name": event_name,
            "participant_email": participant_email.lower(),
            "event_start": event_start,
            "duration": duration,
            "_created": True,
        }
        self.calendar.rows.append(row)
        return new_id

    def _delete_event(self, args):
        event_id = args.get("event_id")
        if _missing(event_id):
            raise ToolError("Event ID not provided.")
        if not self.calendar.delete(event_id):
            raise ToolError("Event not found.")
        return "Event deleted successfully."

    def _get_event_information_by_id(self, args):
        event_id = args.get("event_id")
        field = args.get("field")
        if _missing(event_id):
            raise ToolError("Event ID not provided.")
        if _missing(field):
            raise ToolError("Field not provided.")
        row = self.calendar.find(event_id)
        if row is None:
            raise ToolError("Event not found.")
        if field not in self.calendar.columns:
            raise ToolError("Field not found.")
        return {field: copy.deepcopy(row.get(field))}

    def _search_events(self, args):
        if "query" in args:
            query = args.get("query")
        else:
            query = ""
        if query is None:
            raise ToolError("AttributeError: 'NoneType' object has no attribute 'upper'")
        time_min_raw = args.get("time_min")
        time_max_raw = args.get("time_max")
        time_min = _parse_timestamp(time_min_raw) if time_min_raw else None
        time_max = _parse_timestamp(time_max_raw) if time_max_raw else None
        query_upper = query.upper()
        matched = []
        for row in self.calendar.rows:
            name = "" if row.get("event_name") is None else str(row.get("event_name"))
            participant = "" if row.get("participant_email") is None else str(row.get("participant_email"))
            if query_upper and query_upper not in name.upper() and query_upper not in participant.upper():
                continue
            matched.append(row)
        if time_min is not None or time_max is not None:
            filtered = []
            for row in matched:
                start_dt = _parse_timestamp(str(row.get("event_start")))
                end_dt = None
                if time_min is not None:
                    try:
                        duration_int = int(str(row.get("duration")))
                    except Exception as exc:
                        raise ToolError(f"ValueError: {exc}") from exc
                    end_dt = start_dt + timedelta(minutes=duration_int)
                if time_max is not None and start_dt > time_max:
                    continue
                if time_min is not None and end_dt < time_min:
                    continue
                filtered.append(row)
            matched = filtered
        return [self._event_output(row) for row in matched[:5]]

    def _update_event(self, args):
        event_id = args.get("event_id")
        field = args.get("field")
        new_value = args.get("new_value")
        if _missing(event_id) or _missing(field) or _missing(new_value):
            raise ToolError("Event ID, field, or new value not provided.")
        row = self.calendar.find(event_id)
        if row is None:
            raise ToolError("Event not found.")
        valid = ["event_name", "participant_email", "event_start", "duration"]
        if field not in valid:
            raise ToolError(
                "Field not valid. Please choose from: 'event_name', 'participant_email', 'event_start', 'duration'"
            )
        if field == "participant_email":
            new_value = new_value.lower()
        row[field] = new_value
        return "Event updated successfully."

    # ------------------------------------------------------------------
    # CRM tools
    # ------------------------------------------------------------------
    @staticmethod
    def _crm_output(row):
        out = {}
        for col in [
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
        ]:
            value = row.get(col)
            if _is_nan(value):
                value = float("nan")
            out[col] = value
        return out

    def _search_customers(self, args):
        text_filters = [
            ("customer_name", args.get("customer_name")),
            ("customer_email", args.get("customer_email")),
            ("product_interest", args.get("product_interest")),
            ("status", args.get("status")),
            ("assigned_to_email", args.get("assigned_to_email")),
        ]
        active_text = [
            (col, value.lower()) for col, value in text_filters if not _missing(value)
        ]
        date_filters = [
            ("last_contact_date", "min", args.get("last_contact_date_min")),
            ("last_contact_date", "max", args.get("last_contact_date_max")),
            ("follow_up_by", "min", args.get("follow_up_by_min")),
            ("follow_up_by", "max", args.get("follow_up_by_max")),
        ]
        active_date = [
            (col, kind, value) for col, kind, value in date_filters if not _missing(value)
        ]
        if not active_text and not active_date:
            raise ToolError(
                "No search parameters provided. Please provide at least one parameter."
            )
        matches = []
        for row in self.crm.rows:
            ok = True
            for col, needle in active_text:
                value = row.get(col)
                if value is None or _is_nan(value):
                    ok = False
                    break
                if needle not in str(value).lower():
                    ok = False
                    break
            if not ok:
                continue
            for col, kind, bound in active_date:
                value = row.get(col)
                if value is None or _is_nan(value):
                    ok = False
                    break
                text = str(value)
                if kind == "min" and not (text >= bound):
                    ok = False
                    break
                if kind == "max" and not (text <= bound):
                    ok = False
                    break
            if ok:
                matches.append(row)
        return [self._crm_output(row) for row in matches[:5]]

    def _add_customer(self, args):
        customer_name = args.get("customer_name")
        assigned_to_email = args.get("assigned_to_email")
        status = args.get("status")
        if _missing(customer_name) or _missing(assigned_to_email) or _missing(status):
            raise ToolError(
                "Please provide all required fields: customer_name, assigned_to_email, status."
            )
        if status not in STATUS_VALUES:
            raise ToolError("Status not valid. Please choose from: " + ", ".join(STATUS_VALUES) + ".")
        product_interest = args.get("product_interest")
        if product_interest is not None and product_interest not in PRODUCT_VALUES:
            raise ToolError(
                "Product interest not valid. Please choose from: " + ", ".join(PRODUCT_VALUES) + "."
            )
        customer_email = args.get("customer_email")
        if customer_email is not None:
            customer_email = customer_email.lower()
        notes = args.get("notes")
        if notes is None:
            notes = ""
        new_id = self.crm.next_id()
        row = {
            "customer_id": new_id,
            "assigned_to_email": assigned_to_email.lower(),
            "customer_name": customer_name,
            "customer_email": customer_email,
            "customer_phone": args.get("customer_phone"),
            "last_contact_date": args.get("last_contact_date"),
            "product_interest": product_interest,
            "status": status,
            "follow_up_by": args.get("follow_up_by"),
            "notes": notes,
            "_created": True,
        }
        self.crm.rows.append(row)
        return new_id

    def _delete_customer(self, args):
        customer_id = args.get("customer_id")
        if _missing(customer_id):
            raise ToolError("Customer ID not provided.")
        if not self.crm.delete(customer_id):
            raise ToolError("Customer not found.")
        return "Customer deleted successfully."

    def _update_customer(self, args):
        customer_id = args.get("customer_id")
        field = args.get("field")
        new_value = args.get("new_value")
        if _missing(customer_id) or _missing(field) or _missing(new_value):
            raise ToolError("Customer ID, field, or new value not provided.")
        if field == "status" and new_value not in STATUS_VALUES:
            raise ToolError("Status not valid. Please choose from: " + ", ".join(STATUS_VALUES) + ".")
        if field == "product_interest" and new_value not in PRODUCT_VALUES:
            raise ToolError(
                "Product interest not valid. Please choose from: " + ", ".join(PRODUCT_VALUES) + "."
            )
        row = self.crm.find(customer_id)
        if row is None:
            raise ToolError("Customer not found.")
        valid = [
            "customer_name",
            "assigned_to_email",
            "customer_email",
            "customer_phone",
            "last_contact_date",
            "product_interest",
            "status",
            "notes",
            "follow_up_by",
        ]
        if field not in valid:
            raise ToolError(
                "Field not valid. Please choose from: 'customer_name', 'assigned_to_email', "
                "'customer_email', 'customer_phone', 'last_contact_date', 'product_interest', "
                "'status', 'notes', 'follow_up_by'"
            )
        if field in ("assigned_to_email", "customer_email"):
            new_value = new_value.lower()
        row[field] = new_value
        return "Customer updated successfully."

    # ------------------------------------------------------------------
    # Project management tools
    # ------------------------------------------------------------------
    @staticmethod
    def _task_output(row):
        return {
            "task_id": row.get("task_id"),
            "task_name": row.get("task_name"),
            "assigned_to_email": row.get("assigned_to_email"),
            "list_name": row.get("list_name"),
            "due_date": row.get("due_date"),
            "board": row.get("board"),
        }

    def _current_assignees(self):
        return {
            str(row.get("assigned_to_email")).lower()
            for row in self.tasks.rows
            if row.get("assigned_to_email") is not None
        }

    def _search_tasks(self, args):
        filters = [
            ("task_name", args.get("task_name")),
            ("assigned_to_email", args.get("assigned_to_email")),
            ("list_name", args.get("list_name")),
            ("due_date", args.get("due_date")),
            ("board", args.get("board")),
        ]
        active = [(col, value.lower()) for col, value in filters if not _missing(value)]
        if not active:
            raise ToolError("No search parameters provided.")
        matches = []
        for row in self.tasks.rows:
            ok = True
            for col, needle in active:
                value = row.get(col)
                if value is None or _is_nan(value) or needle not in str(value).lower():
                    ok = False
                    break
            if ok:
                matches.append(row)
        return [self._task_output(row) for row in matches[:200]]

    def _create_task(self, args):
        task_name = args.get("task_name")
        assigned_to_email = args.get("assigned_to_email")
        list_name = args.get("list_name")
        due_date = args.get("due_date")
        board = args.get("board")
        if (
            _missing(task_name)
            or _missing(assigned_to_email)
            or _missing(list_name)
            or _missing(due_date)
            or _missing(board)
        ):
            raise ToolError("Missing task details.")
        if list_name not in LIST_VALUES:
            raise ToolError("List name not valid. Please choose from: " + ", ".join(LIST_VALUES) + ".")
        if board not in BOARD_VALUES:
            raise ToolError("Board not valid. Please choose from: " + ", ".join(BOARD_VALUES) + ".")
        assignee = assigned_to_email.lower()
        if assignee not in self._current_assignees():
            raise ToolError(
                "Assignee email not valid. Please choose from the list of team members."
            )
        new_id = self.tasks.next_id()
        row = {
            "task_id": new_id,
            "task_name": task_name,
            "assigned_to_email": assignee,
            "list_name": list_name,
            "due_date": due_date,
            "board": board,
            "_created": True,
        }
        self.tasks.rows.append(row)
        return new_id

    def _delete_task(self, args):
        task_id = args.get("task_id")
        if _missing(task_id):
            raise ToolError("Task ID not provided.")
        if not self.tasks.delete(task_id):
            raise ToolError("Task not found.")
        return "Task deleted successfully."

    def _get_task_information_by_id(self, args):
        task_id = args.get("task_id")
        field = args.get("field")
        if _missing(task_id):
            raise ToolError("Task ID not provided.")
        if _missing(field):
            raise ToolError("Field not provided.")
        row = self.tasks.find(task_id)
        if row is None:
            raise ToolError("Task not found.")
        if field not in self.tasks.columns:
            raise ToolError("Field not found.")
        return {field: copy.deepcopy(row.get(field))}

    def _update_task(self, args):
        task_id = args.get("task_id")
        field = args.get("field")
        new_value = args.get("new_value")
        if _missing(task_id) or _missing(field) or _missing(new_value):
            raise ToolError("Task ID, field, or new value not provided.")
        if field == "list_name" and new_value not in LIST_VALUES:
            raise ToolError("List name not valid. Please choose from: " + ", ".join(LIST_VALUES) + ".")
        if field == "board" and new_value not in BOARD_VALUES:
            raise ToolError("Board not valid. Please choose from: " + ", ".join(BOARD_VALUES) + ".")
        assignee = new_value.lower() if field == "assigned_to_email" else None
        if field == "assigned_to_email" and assignee not in self._current_assignees():
            raise ToolError(
                "Assignee email not valid. Please choose from the list of team members."
            )
        row = self.tasks.find(task_id)
        if row is None:
            raise ToolError("Task not found.")
        valid = ["task_name", "assigned_to_email", "list_name", "due_date", "board"]
        if field not in valid:
            raise ToolError("Field not valid.")
        if field == "assigned_to_email":
            new_value = assignee
        row[field] = new_value
        return "Task updated successfully."

    # ------------------------------------------------------------------
    # Directory tool
    # ------------------------------------------------------------------
    def _find_email_address(self, args):
        name = args.get("name")
        if name is None:
            name = ""
        if _missing(name):
            raise ToolError("Name not provided.")
        needle = name.lower()
        matches = [address for address in self._directory if needle in address]
        if not matches:
            raise ToolError("No employee found with that name.")
        return matches


if __name__ == "__main__":
    env = Env()
    print(json.dumps(env.state()["analytics_data"]))
