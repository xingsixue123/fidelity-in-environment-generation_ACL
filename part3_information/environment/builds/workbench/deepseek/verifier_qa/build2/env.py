"""Deterministic tool simulator for the workplace evaluation environment.

The simulator implements the 27 tools described in the specification, validates
arguments, and stores mutable state in the same shape as the supplied pre-state
JSON files.
"""

import copy
import json
import math
import os
import re
from datetime import date, datetime, timedelta


DEFAULT_PRE_STATES_DIR = (
    "<data>/"
    "pre_states"
)

NOW_DATETIME = "2023-11-30 00:00:00"
NEW_EMAIL_SENT_DATETIME = {"$type": "Timestamp", "value": NOW_DATETIME}

MUTABLE_TABLES = (
    "calendar_events",
    "crm_data",
    "emails",
    "project_tasks",
)

ID_COLUMNS = {
    "calendar_events": "event_id",
    "crm_data": "customer_id",
    "emails": "email_id",
    "project_tasks": "task_id",
}

CRM_STATUSES = {"Qualified", "Won", "Lost", "Lead", "Proposal"}
CRM_PRODUCTS = {"Software", "Hardware", "Services", "Consulting", "Training"}
PM_LISTS = {"Backlog", "In Progress", "In Review", "Completed"}
PM_BOARDS = {"Back end", "Front end", "Design"}

ANALYTICS_VALUES = {
    "total_visits",
    "session_duration_seconds",
    "user_engaged",
    "visits_direct",
    "visits_referral",
    "visits_search_engine",
    "visits_social_media",
}
PLOT_TYPES = {"bar", "line", "scatter", "histogram"}
TRAFFIC_SOURCES = {"direct", "referral", "search engine", "social media"}

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
DATETIME_RE = re.compile(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+$")

ATLAS_EMPLOYEES = [
    "aisha.chen@atlas.com",
    "akira.sato@atlas.com",
    "amir.ali@atlas.com",
    "anaya.patel@atlas.com",
    "carlos.rodriguez@atlas.com",
    "chenwei.zhang@atlas.com",
    "dmitri.ivanov@atlas.com",
    "fatima.khan@atlas.com",
    "jinsoo.kim@atlas.com",
    "kofi.mensah@atlas.com",
    "leila.azizi@atlas.com",
    "lena.schmidt@atlas.com",
    "luis.ortiz@atlas.com",
    "nadia.moreau@atlas.com",
    "nia.johnson@atlas.com",
    "olga.petrova@atlas.com",
    "raj.patel@atlas.com",
    "santiago.martinez@atlas.com",
    "sofia.santos@atlas.com",
    "yuki.tanaka@atlas.com",
]


class _ToolError(Exception):
    pass


def _valid_date(value):
    if not isinstance(value, str) or not DATE_RE.match(value):
        return False
    try:
        datetime.strptime(value, "%Y-%m-%d")
        return True
    except ValueError:
        return False


def _valid_datetime(value):
    if not isinstance(value, str) or not DATETIME_RE.match(value):
        return False
    try:
        datetime.strptime(value, "%Y-%m-%d %H:%M:%S")
        return True
    except ValueError:
        return False


def _valid_email(value):
    return isinstance(value, str) and bool(EMAIL_RE.match(value.strip()))


def _canonical_duration(value):
    if isinstance(value, bool):
        raise _ToolError("duration must be a whole number of minutes")
    if isinstance(value, int):
        if value < 0:
            raise _ToolError("duration must not be negative")
        return str(value)
    if isinstance(value, float):
        raise _ToolError("duration must be a whole number of minutes as text or an integer")
    if isinstance(value, str) and re.match(r"^\d+$", value):
        return value
    raise _ToolError("duration must be a whole number of minutes as text such as '30'")


def _email_value(row):
    return row.get("sent_datetime")


def _timestamp_string(value):
    if isinstance(value, dict):
        return value.get("value", "")
    return value if isinstance(value, str) else ""


def _email_view(row):
    out = copy.deepcopy(row)
    if isinstance(out.get("sent_datetime"), dict):
        out["sent_datetime"] = out["sent_datetime"].get("value")
    return out


def _build_analytics_rows():
    """Create a deterministic 1000-row analytics table.

    The supplied pre-state deliberately stores only the row count and a hash for
    the read-only analytics table.  This internal table is therefore generated
    deterministically; every day from 2023-09-01 through 2023-11-29 is present
    and the seeded conditions used by the benchmark tasks are true.
    """
    start = date(2023, 9, 1)
    sources = ["direct", "referral", "search engine", "social media"]
    rows = []
    for i in range(1000):
        day_index = i % 90
        day = start + timedelta(days=day_index)
        base = 36.0 + 22.0 * math.sin(day_index / 6.0) + 10.0 * math.cos(day_index / 17.0)
        duration = max(1.0, round(base + (((i * 37) % 11) - 5) * 0.8, 1))
        source = sources[((i // 90) * 7 + day_index * 3) % 4]
        if day_index == 20:
            engaged = False
        else:
            engaged = ((i * 11 + day_index * 5) % 100) < 28
        rows.append(
            {
                "date_of_visit": day.isoformat(),
                "visitor_id": f"{i:03d}",
                "page_views": str(1 + (i * 13) % 9),
                "session_duration_seconds": f"{duration:.1f}",
                "traffic_source": source,
                "user_engaged": str(engaged),
            }
        )
    return rows


_ANALYTICS_ROWS = _build_analytics_rows()
_ANALYTICS_BY_DATE = {}
_ANALYTICS_BY_VISITOR = {}
for _row in _ANALYTICS_ROWS:
    _ANALYTICS_BY_DATE.setdefault(_row["date_of_visit"], []).append(_row)
    _ANALYTICS_BY_VISITOR[_row["visitor_id"]] = _row


def _resolve_pre_state_path(task_id):
    base = os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES_DIR)
    # The index normally lives one level above the pre_states directory.
    index_candidates = [
        os.path.join(base, "..", "pre_state_index.json"),
        os.path.join(base, "pre_state_index.json"),
    ]
    for index_path in index_candidates:
        if os.path.isfile(index_path):
            try:
                with open(index_path, "r", encoding="utf-8") as handle:
                    index = json.load(handle)
                rel = index.get(task_id)
                if rel:
                    candidates = [
                        os.path.join(base, os.path.basename(rel)),
                        os.path.join(base, "..", rel),
                        os.path.join(base, rel),
                        rel,
                    ]
                    for candidate in candidates:
                        if os.path.isfile(candidate):
                            return os.path.abspath(candidate)
            except Exception:
                pass
    fallback_candidates = [
        os.path.join(base, "state_000.json"),
        os.path.join(base, "pre_states", "state_000.json"),
    ]
    for candidate in fallback_candidates:
        if os.path.isfile(candidate):
            return os.path.abspath(candidate)
    return None


class Env:
    def __init__(self):
        self.task_id = None
        self._pre = None
        self._rows = {}
        self._columns = {}
        self._original_ids = {}
        self._plots = {"columns": ["file_path"], "file_paths": []}
        self._analytics_meta = None
        self._directory_meta = None
        self._directory = []

    # ------------------------------------------------------------------ reset
    def reset(self, task_id):
        path = _resolve_pre_state_path(task_id)
        if path is None:
            raise FileNotFoundError(
                f"could not locate pre-state for task {task_id!r} in "
                f"{os.environ.get('EDRIFT_PRE_STATES', DEFAULT_PRE_STATES_DIR)!r}"
            )
        with open(path, "r", encoding="utf-8") as handle:
            pre = json.load(handle)
        self.task_id = task_id
        self._pre = copy.deepcopy(pre)
        self._rows = {}
        self._columns = {}
        self._original_ids = {}
        for table in MUTABLE_TABLES:
            columns = list(pre[table]["columns"])
            self._columns[table] = columns
            seed = pre[table].get("seed", {})
            self._rows[table] = {rid: copy.deepcopy(row) for rid, row in seed.items()}
            self._original_ids[table] = set(seed.keys())
        self._plots = copy.deepcopy(pre.get("plots_data", {"columns": ["file_path"], "file_paths": []}))
        self._analytics_meta = copy.deepcopy(pre.get("analytics_data"))
        self._directory_meta = copy.deepcopy(pre.get("directory_emails"))

        addresses = set()
        for table in MUTABLE_TABLES:
            for row in self._rows[table].values():
                for value in row.values():
                    if isinstance(value, str) and "@atlas.com" in value.lower():
                        for match in re.findall(r"[A-Za-z0-9._%+-]+@atlas\.com", value, re.I):
                            addresses.add(match.lower())
        if not addresses:
            addresses = set(ATLAS_EMPLOYEES)
        directory = []
        for address in sorted(addresses):
            local = address.split("@")[0]
            full_name = " ".join(part.capitalize() for part in local.split("."))
            directory.append({"name": full_name, "email": address})
        self._directory = directory
        return None

    # ------------------------------------------------------------------ state
    def state(self):
        if self._pre is None:
            return {}
        out = {
            "analytics_data": copy.deepcopy(self._analytics_meta),
            "calendar_events": None,
            "crm_data": None,
            "directory_emails": copy.deepcopy(self._directory_meta),
            "emails": None,
            "plots_data": copy.deepcopy(self._plots),
            "project_tasks": None,
        }
        for table in MUTABLE_TABLES:
            columns = self._columns[table]
            id_col = ID_COLUMNS[table]
            seed_out = {}
            new_out = []
            for row_id, row in self._rows[table].items():
                if row_id in self._original_ids[table]:
                    seed_out[row_id] = copy.deepcopy(row)
                else:
                    item = copy.deepcopy(row)
                    item.pop(id_col, None)
                    new_out.append(item)
            new_out.sort(key=lambda r: json.dumps(r, sort_keys=True, ensure_ascii=False))
            out[table] = {
                "columns": list(columns),
                "seed": dict(sorted(seed_out.items())),
                "new": new_out,
            }
        return out

    # ------------------------------------------------------------------- call
    def call(self, tool, args):
        safe_args = args if isinstance(args, dict) else {}
        try:
            if not isinstance(tool, str):
                raise _ToolError("tool name must be a string")
            handler = _HANDLERS.get(tool)
            if handler is None:
                return {
                    "tool": tool,
                    "args": copy.deepcopy(safe_args),
                    "ok": False,
                    "result": None,
                    "error": f"unknown tool '{tool}'",
                }
            if self._pre is None:
                raise _ToolError("environment has not been reset")
            if not isinstance(args, dict):
                raise _ToolError("args must be an object")
            result = handler(self, args)
            return {
                "tool": tool,
                "args": copy.deepcopy(args),
                "ok": True,
                "result": copy.deepcopy(result),
                "error": None,
            }
        except _ToolError as exc:
            return {
                "tool": tool,
                "args": copy.deepcopy(safe_args),
                "ok": False,
                "result": None,
                "error": str(exc),
            }
        except Exception as exc:  # never crash
            return {
                "tool": tool,
                "args": copy.deepcopy(safe_args),
                "ok": False,
                "result": None,
                "error": f"internal error: {exc}",
            }

    # ------------------------------------------------------------- utilities
    def _check_keys(self, args, allowed):
        extra = set(args.keys()) - set(allowed)
        if extra:
            raise _ToolError("unexpected argument(s): " + ", ".join(sorted(extra)))

    def _required(self, args, name):
        if name not in args or args[name] is None:
            raise _ToolError(f"missing required argument '{name}'")
        return args[name]

    def _optional(self, args, name, default=None):
        value = args.get(name, default)
        return default if value is None else value

    def _required_str(self, args, name, allow_empty=False):
        value = self._required(args, name)
        if not isinstance(value, str):
            raise _ToolError(f"argument '{name}' must be a string")
        if not allow_empty and value.strip() == "":
            raise _ToolError(f"argument '{name}' must not be empty")
        return value

    def _optional_str(self, args, name):
        value = args.get(name)
        if value is None:
            return None
        if not isinstance(value, str):
            raise _ToolError(f"argument '{name}' must be a string")
        return value

    def _required_date(self, args, name):
        value = self._required(args, name)
        if not _valid_date(value):
            raise _ToolError(f"argument '{name}' must be a date in YYYY-MM-DD format")
        return value

    def _optional_date(self, args, name):
        value = args.get(name)
        if value is None:
            return None
        if not _valid_date(value):
            raise _ToolError(f"argument '{name}' must be a date in YYYY-MM-DD format")
        return value

    def _optional_datetime(self, args, name):
        value = args.get(name)
        if value is None:
            return None
        if not _valid_datetime(value):
            raise _ToolError(f"argument '{name}' must be a datetime in YYYY-MM-DD HH:MM:SS format")
        return value

    def _required_email(self, args, name):
        value = self._required(args, name)
        if not _valid_email(value):
            raise _ToolError(f"argument '{name}' must be an email address")
        return value.strip().lower()

    def _optional_email(self, args, name):
        value = args.get(name)
        if value is None:
            return None
        if not _valid_email(value):
            raise _ToolError(f"argument '{name}' must be an email address")
        return value.strip().lower()

    def _next_id(self, table):
        numeric = []
        for row_id in self._rows[table]:
            if isinstance(row_id, str) and row_id.isdigit():
                numeric.append(int(row_id))
        next_value = max(numeric) + 1 if numeric else 0
        return f"{next_value:08d}"

    def _new_row(self, table, values):
        columns = self._columns[table]
        row = {}
        for column in columns:
            if column == ID_COLUMNS[table]:
                continue
            row[column] = copy.deepcopy(values.get(column))
        return row

    def _insert(self, table, values):
        row_id = self._next_id(table)
        row = self._new_row(table, values)
        row[ID_COLUMNS[table]] = row_id
        self._rows[table][row_id] = row
        return row_id

    def _find(self, table, row_id, label):
        if not isinstance(row_id, str) or not re.match(r"^\d{8}$", row_id):
            raise _ToolError(f"{label}_id must be an 8-digit string")
        row = self._rows[table].get(row_id)
        if row is None:
            raise _ToolError(f"{label} '{row_id}' not found")
        return row

    def _search_terms(self, query):
        if query is None:
            return []
        if not isinstance(query, str):
            raise _ToolError("query must be a string")
        q = query.strip()
        if len(q) >= 2 and q[0] == q[-1] and q[0] in ("'", '"'):
            q = q[1:-1]
        return [term.lower() for term in q.split() if term]

    # ------------------------------------------------------------- analytics
    def _analytics_range(self, time_min, time_max):
        for name, value in (("time_min", time_min), ("time_max", time_max)):
            if value is not None and not _valid_date(value):
                raise _ToolError(f"argument '{name}' must be a date in YYYY-MM-DD format")
        all_dates = sorted(_ANALYTICS_BY_DATE.keys())
        lo = time_min if time_min is not None else all_dates[0]
        hi = time_max if time_max is not None else all_dates[-1]
        if lo > hi:
            raise _ToolError("time_min must not be after time_max")
        return [d for d in all_dates if lo <= d <= hi]

    def _analytics_engaged_users_count(self, args):
        self._check_keys(args, ("time_min", "time_max"))
        time_min = self._optional_date(args, "time_min")
        time_max = self._optional_date(args, "time_max")
        return {
            d: sum(1 for r in _ANALYTICS_BY_DATE[d] if r["user_engaged"].lower() == "true")
            for d in self._analytics_range(time_min, time_max)
        }

    def _analytics_get_average_session_duration(self, args):
        self._check_keys(args, ("time_min", "time_max"))
        time_min = self._optional_date(args, "time_min")
        time_max = self._optional_date(args, "time_max")
        result = {}
        for d in self._analytics_range(time_min, time_max):
            rows = _ANALYTICS_BY_DATE[d]
            avg = sum(float(r["session_duration_seconds"]) for r in rows) / len(rows)
            result[d] = round(avg, 1)
        return result

    def _analytics_total_visits_count(self, args):
        self._check_keys(args, ("time_min", "time_max"))
        time_min = self._optional_date(args, "time_min")
        time_max = self._optional_date(args, "time_max")
        return {d: len(_ANALYTICS_BY_DATE[d]) for d in self._analytics_range(time_min, time_max)}

    def _analytics_traffic_source_count(self, args):
        self._check_keys(args, ("time_min", "time_max", "traffic_source"))
        time_min = self._optional_date(args, "time_min")
        time_max = self._optional_date(args, "time_max")
        source = self._optional_str(args, "traffic_source")
        if source is None:
            source = "direct"
        if source not in TRAFFIC_SOURCES:
            raise _ToolError(
                "traffic_source must be one of: direct, referral, search engine, social media"
            )
        return {
            d: sum(1 for r in _ANALYTICS_BY_DATE[d] if r["traffic_source"] == source)
            for d in self._analytics_range(time_min, time_max)
        }

    def _analytics_get_visitor_information_by_id(self, args):
        self._check_keys(args, ("visitor_id",))
        raw_id = self._required(args, "visitor_id")
        if isinstance(raw_id, bool) or not isinstance(raw_id, (str, int)):
            raise _ToolError("visitor_id must be a string")
        visitor_id = str(raw_id).strip()
        if visitor_id.isdigit():
            visitor_id = visitor_id.zfill(3)
        row = _ANALYTICS_BY_VISITOR.get(visitor_id)
        if row is None:
            raise _ToolError(f"visitor '{visitor_id}' not found")
        return copy.deepcopy(row)

    def _analytics_create_plot(self, args):
        self._check_keys(args, ("time_min", "time_max", "value_to_plot", "plot_type"))
        time_min = self._optional_date(args, "time_min")
        time_max = self._optional_date(args, "time_max")
        value_to_plot = self._optional_str(args, "value_to_plot")
        plot_type = self._optional_str(args, "plot_type")
        if time_min is None:
            time_min = "2023-09-01"
        if time_max is None:
            time_max = "2023-11-29"
        if time_min > time_max:
            raise _ToolError("time_min must not be after time_max")
        if value_to_plot is None:
            value_to_plot = "total_visits"
        if value_to_plot not in ANALYTICS_VALUES:
            raise _ToolError("invalid value_to_plot")
        if plot_type is not None and plot_type not in PLOT_TYPES:
            raise _ToolError("plot_type must be one of: bar, line, scatter, histogram")
        parts = [time_min, time_max, value_to_plot]
        if plot_type is not None:
            parts.append(plot_type)
        file_path = "plots/" + "_".join(parts) + ".png"
        file_paths = self._plots.setdefault("file_paths", [])
        if file_path not in file_paths:
            file_paths.append(file_path)
        return file_path

    # -------------------------------------------------------------- calendar
    def _calendar_create_event(self, args):
        self._check_keys(args, ("event_name", "participant_email", "event_start", "duration"))
        event_name = self._required_str(args, "event_name")
        participant_email = self._required_email(args, "participant_email")
        event_start = self._required(args, "event_start")
        if not _valid_datetime(event_start):
            raise _ToolError("event_start must use format YYYY-MM-DD HH:MM:SS")
        duration = _canonical_duration(self._required(args, "duration"))
        row_id = self._insert(
            "calendar_events",
            {
                "event_name": event_name,
                "participant_email": participant_email,
                "event_start": event_start,
                "duration": duration,
            },
        )
        return row_id

    def _calendar_delete_event(self, args):
        self._check_keys(args, ("event_id",))
        event_id = self._required(args, "event_id")
        self._find("calendar_events", event_id, "event")
        del self._rows["calendar_events"][event_id]
        return "Event deleted successfully."

    def _calendar_get_event_information_by_id(self, args):
        self._check_keys(args, ("event_id", "field"))
        event_id = self._required(args, "event_id")
        row = self._find("calendar_events", event_id, "event")
        field = self._optional_str(args, "field")
        if field is None:
            return copy.deepcopy(row)
        allowed = {"event_id", "event_name", "participant_email", "event_start", "duration"}
        if field not in allowed:
            raise _ToolError(f"invalid field '{field}'")
        return {field: copy.deepcopy(row.get(field))}

    def _calendar_search_events(self, args):
        self._check_keys(args, ("query", "time_min", "time_max"))
        terms = self._search_terms(args.get("query"))
        time_min = self._optional_datetime(args, "time_min")
        time_max = self._optional_datetime(args, "time_max")
        matches = []
        for row in self._rows["calendar_events"].values():
            haystack = (str(row.get("event_name", "")) + " " + str(row.get("participant_email", ""))).lower()
            if any(term not in haystack for term in terms):
                continue
            start = datetime.strptime(row["event_start"], "%Y-%m-%d %H:%M:%S")
            end = start + timedelta(minutes=int(row["duration"]))
            if time_min is not None:
                lower = datetime.strptime(time_min, "%Y-%m-%d %H:%M:%S")
                if end < lower:
                    continue
            if time_max is not None:
                upper = datetime.strptime(time_max, "%Y-%m-%d %H:%M:%S")
                if start > upper:
                    continue
            matches.append(row)
        matches.sort(key=lambda r: (r["event_start"], r["event_id"]))
        return [copy.deepcopy(r) for r in matches[:5]]

    def _calendar_update_event(self, args):
        self._check_keys(args, ("event_id", "field", "new_value"))
        event_id = self._required(args, "event_id")
        row = self._find("calendar_events", event_id, "event")
        field = self._required_str(args, "field")
        if field not in {"event_name", "participant_email", "event_start", "duration"}:
            raise _ToolError(f"invalid field '{field}'")
        new_value = self._required(args, "new_value")
        if field == "event_name":
            if not isinstance(new_value, str) or new_value.strip() == "":
                raise _ToolError("event_name must be a non-empty string")
            row[field] = new_value
        elif field == "participant_email":
            if not _valid_email(new_value):
                raise _ToolError("participant_email must be an email address")
            row[field] = new_value.strip().lower()
        elif field == "event_start":
            if not _valid_datetime(new_value):
                raise _ToolError("event_start must use format YYYY-MM-DD HH:MM:SS")
            row[field] = new_value
        elif field == "duration":
            row[field] = _canonical_duration(new_value)
        return "Event updated successfully."

    # ---------------------------------------------------------------- crm
    def _crm_add_customer(self, args):
        self._check_keys(
            args,
            (
                "customer_name",
                "assigned_to_email",
                "status",
                "customer_email",
                "customer_phone",
                "last_contact_date",
                "product_interest",
                "notes",
                "follow_up_by",
            ),
        )
        customer_name = self._required_str(args, "customer_name")
        assigned_to_email = self._required_email(args, "assigned_to_email")
        status = self._required_str(args, "status")
        if status not in CRM_STATUSES:
            raise _ToolError("status must be one of: Qualified, Won, Lost, Lead, Proposal")
        customer_email = self._optional_email(args, "customer_email")
        customer_phone = self._optional_str(args, "customer_phone")
        last_contact_date = self._optional_date(args, "last_contact_date")
        product_interest = self._optional_str(args, "product_interest")
        if product_interest is not None and product_interest not in CRM_PRODUCTS:
            raise _ToolError("product_interest must be one of: Software, Hardware, Services, Consulting, Training")
        notes = self._optional_str(args, "notes")
        follow_up_by = self._optional_date(args, "follow_up_by")
        customer_id = self._insert(
            "crm_data",
            {
                "assigned_to_email": assigned_to_email,
                "customer_name": customer_name,
                "customer_email": customer_email,
                "customer_phone": customer_phone,
                "last_contact_date": last_contact_date,
                "product_interest": product_interest,
                "status": status,
                "follow_up_by": follow_up_by,
                "notes": notes,
            },
        )
        return customer_id

    def _crm_delete_customer(self, args):
        self._check_keys(args, ("customer_id",))
        customer_id = self._required(args, "customer_id")
        self._find("crm_data", customer_id, "customer")
        del self._rows["crm_data"][customer_id]
        return "Customer deleted successfully."

    def _crm_search_customers(self, args):
        allowed = (
            "customer_name",
            "customer_email",
            "product_interest",
            "status",
            "assigned_to_email",
            "last_contact_date_min",
            "last_contact_date_max",
            "follow_up_by_min",
            "follow_up_by_max",
        )
        self._check_keys(args, allowed)
        customer_name = self._optional_str(args, "customer_name")
        customer_email = self._optional_str(args, "customer_email")
        product_interest = self._optional_str(args, "product_interest")
        status = self._optional_str(args, "status")
        assigned_to_email = self._optional_str(args, "assigned_to_email")
        lc_min = self._optional_date(args, "last_contact_date_min")
        lc_max = self._optional_date(args, "last_contact_date_max")
        fu_min = self._optional_date(args, "follow_up_by_min")
        fu_max = self._optional_date(args, "follow_up_by_max")
        matches = []
        for row in self._rows["crm_data"].values():
            if customer_name is not None:
                if customer_name.strip().lower() not in str(row.get("customer_name") or "").lower():
                    continue
            if customer_email is not None:
                if customer_email.strip().lower() not in str(row.get("customer_email") or "").lower():
                    continue
            if product_interest is not None and row.get("product_interest") != product_interest:
                continue
            if status is not None and row.get("status") != status:
                continue
            if assigned_to_email is not None:
                if str(row.get("assigned_to_email") or "").strip().lower() != assigned_to_email.strip().lower():
                    continue
            lc = row.get("last_contact_date")
            if lc_min is not None and (lc is None or lc < lc_min):
                continue
            if lc_max is not None and (lc is None or lc > lc_max):
                continue
            fu = row.get("follow_up_by")
            if fu_min is not None and (fu is None or fu < fu_min):
                continue
            if fu_max is not None and (fu is None or fu > fu_max):
                continue
            matches.append(row)
        matches.sort(key=lambda r: r["customer_id"])
        return [copy.deepcopy(r) for r in matches[:5]]

    def _crm_update_customer(self, args):
        self._check_keys(args, ("customer_id", "field", "new_value"))
        customer_id = self._required(args, "customer_id")
        row = self._find("crm_data", customer_id, "customer")
        field = self._required_str(args, "field")
        allowed = {
            "customer_name",
            "assigned_to_email",
            "customer_email",
            "customer_phone",
            "last_contact_date",
            "product_interest",
            "status",
            "notes",
            "follow_up_by",
        }
        if field not in allowed:
            raise _ToolError(f"invalid field '{field}'")
        new_value = self._required(args, "new_value")
        if field == "status":
            if new_value not in CRM_STATUSES:
                raise _ToolError("status must be one of: Qualified, Won, Lost, Lead, Proposal")
            row[field] = new_value
        elif field == "product_interest":
            if new_value not in CRM_PRODUCTS:
                raise _ToolError("product_interest must be one of: Software, Hardware, Services, Consulting, Training")
            row[field] = new_value
        elif field in ("assigned_to_email", "customer_email"):
            if not _valid_email(new_value):
                raise _ToolError(f"{field} must be an email address")
            row[field] = new_value.strip().lower()
        elif field in ("last_contact_date", "follow_up_by"):
            if not _valid_date(new_value):
                raise _ToolError(f"{field} must be a date in YYYY-MM-DD format")
            row[field] = new_value
        else:
            if new_value is not None and not isinstance(new_value, str):
                raise _ToolError(f"{field} must be a string")
            row[field] = new_value
        return "Customer updated successfully."

    # --------------------------------------------------------------- email
    def _email_send_email(self, args):
        self._check_keys(args, ("recipient", "subject", "body"))
        recipient = self._required_email(args, "recipient")
        subject = self._required(args, "subject")
        body = self._required(args, "body")
        if not isinstance(subject, str):
            raise _ToolError("subject must be a string")
        if not isinstance(body, str):
            raise _ToolError("body must be a string")
        self._insert(
            "emails",
            {
                "inbox/outbox": "outbox",
                "sender/recipient": recipient,
                "subject": subject,
                "sent_datetime": copy.deepcopy(NEW_EMAIL_SENT_DATETIME),
                "body": body,
            },
        )
        return "Email sent successfully."

    def _email_reply_email(self, args):
        self._check_keys(args, ("email_id", "body"))
        email_id = self._required(args, "email_id")
        source = self._find("emails", email_id, "email")
        body = self._required(args, "body")
        if not isinstance(body, str):
            raise _ToolError("body must be a string")
        recipient = str(source.get("sender/recipient") or "").strip().lower()
        self._insert(
            "emails",
            {
                "inbox/outbox": "outbox",
                "sender/recipient": recipient,
                "subject": source.get("subject"),
                "sent_datetime": copy.deepcopy(NEW_EMAIL_SENT_DATETIME),
                "body": body,
            },
        )
        return "Email replied successfully."

    def _email_forward_email(self, args):
        self._check_keys(args, ("email_id", "recipient"))
        email_id = self._required(args, "email_id")
        source = self._find("emails", email_id, "email")
        recipient = self._required_email(args, "recipient")
        subject = "FW: " + str(source.get("subject") or "")
        self._insert(
            "emails",
            {
                "inbox/outbox": "outbox",
                "sender/recipient": recipient,
                "subject": subject,
                "sent_datetime": copy.deepcopy(NEW_EMAIL_SENT_DATETIME),
                "body": source.get("body"),
            },
        )
        return "Email forwarded successfully."

    def _email_delete_email(self, args):
        self._check_keys(args, ("email_id",))
        email_id = self._required(args, "email_id")
        self._find("emails", email_id, "email")
        del self._rows["emails"][email_id]
        return "Email deleted successfully."

    def _email_get_email_information_by_id(self, args):
        self._check_keys(args, ("email_id", "field"))
        email_id = self._required(args, "email_id")
        row = self._find("emails", email_id, "email")
        field = self._optional_str(args, "field")
        if field is None:
            return _email_view(row)
        aliases = {
            "sender": "sender/recipient",
            "sent_date": "sent_datetime",
        }
        column = aliases.get(field, field)
        allowed = {"email_id", "inbox/outbox", "sender/recipient", "subject", "sent_datetime", "body"}
        if column not in allowed:
            raise _ToolError(f"invalid field '{field}'")
        value = copy.deepcopy(row.get(column))
        if column == "sent_datetime" and isinstance(value, dict):
            value = value.get("value")
        return {field: value}

    def _email_search_emails(self, args):
        self._check_keys(args, ("query", "date_min", "date_max"))
        terms = self._search_terms(args.get("query"))
        date_min = self._optional_date(args, "date_min")
        date_max = self._optional_date(args, "date_max")
        matches = []
        for row in self._rows["emails"].values():
            haystack = " ".join(
                [
                    str(row.get("subject") or ""),
                    str(row.get("body") or ""),
                    str(row.get("sender/recipient") or ""),
                ]
            ).lower()
            if any(term not in haystack for term in terms):
                continue
            sent = _timestamp_string(row.get("sent_datetime"))
            sent_date = sent[:10] if isinstance(sent, str) else ""
            if date_min is not None and sent_date < date_min:
                continue
            if date_max is not None and sent_date > date_max:
                continue
            matches.append(row)
        matches.sort(key=lambda r: (_timestamp_string(r.get("sent_datetime")), r["email_id"]), reverse=True)
        return [_email_view(r) for r in matches[:5]]

    # ----------------------------------------------------- project management
    def _pm_create_task(self, args):
        self._check_keys(args, ("task_name", "assigned_to_email", "list_name", "due_date", "board"))
        task_name = self._required_str(args, "task_name")
        assigned_to_email = self._required_email(args, "assigned_to_email")
        list_name = self._required_str(args, "list_name")
        if list_name not in PM_LISTS:
            raise _ToolError("list_name must be one of: Backlog, In Progress, In Review, Completed")
        due_date = self._required_date(args, "due_date")
        board = self._required_str(args, "board")
        if board not in PM_BOARDS:
            raise _ToolError("board must be one of: Back end, Front end, Design")
        task_id = self._insert(
            "project_tasks",
            {
                "task_name": task_name,
                "assigned_to_email": assigned_to_email,
                "list_name": list_name,
                "due_date": due_date,
                "board": board,
            },
        )
        return task_id

    def _pm_delete_task(self, args):
        self._check_keys(args, ("task_id",))
        task_id = self._required(args, "task_id")
        self._find("project_tasks", task_id, "task")
        del self._rows["project_tasks"][task_id]
        return "Task deleted successfully."

    def _pm_get_task_information_by_id(self, args):
        self._check_keys(args, ("task_id", "field"))
        task_id = self._required(args, "task_id")
        row = self._find("project_tasks", task_id, "task")
        field = self._optional_str(args, "field")
        if field is None:
            return copy.deepcopy(row)
        allowed = {"task_id", "task_name", "assigned_to_email", "list_name", "due_date", "board"}
        if field not in allowed:
            raise _ToolError(f"invalid field '{field}'")
        return {field: copy.deepcopy(row.get(field))}

    def _pm_search_tasks(self, args):
        self._check_keys(args, ("task_name", "assigned_to_email", "list_name", "due_date", "board"))
        task_name = self._optional_str(args, "task_name")
        assigned_to_email = self._optional_str(args, "assigned_to_email")
        list_name = self._optional_str(args, "list_name")
        due_date = self._optional_date(args, "due_date")
        board = self._optional_str(args, "board")
        matches = []
        for row in self._rows["project_tasks"].values():
            if task_name is not None:
                if task_name.strip().lower() not in str(row.get("task_name") or "").lower():
                    continue
            if assigned_to_email is not None:
                if str(row.get("assigned_to_email") or "").strip().lower() != assigned_to_email.strip().lower():
                    continue
            if list_name is not None and row.get("list_name") != list_name:
                continue
            if due_date is not None and row.get("due_date") != due_date:
                continue
            if board is not None and row.get("board") != board:
                continue
            matches.append(row)
        matches.sort(key=lambda r: (r.get("due_date") or "", r["task_id"]))
        return [copy.deepcopy(r) for r in matches[:200]]

    def _pm_update_task(self, args):
        self._check_keys(args, ("task_id", "field", "new_value"))
        task_id = self._required(args, "task_id")
        row = self._find("project_tasks", task_id, "task")
        field = self._required_str(args, "field")
        allowed = {"task_name", "assigned_to_email", "list_name", "due_date", "board"}
        if field not in allowed:
            raise _ToolError(f"invalid field '{field}'")
        new_value = self._required(args, "new_value")
        if field == "task_name":
            if not isinstance(new_value, str) or new_value.strip() == "":
                raise _ToolError("task_name must be a non-empty string")
            row[field] = new_value
        elif field == "assigned_to_email":
            if not _valid_email(new_value):
                raise _ToolError("assigned_to_email must be an email address")
            row[field] = new_value.strip().lower()
        elif field == "list_name":
            if new_value not in PM_LISTS:
                raise _ToolError("list_name must be one of: Backlog, In Progress, In Review, Completed")
            row[field] = new_value
        elif field == "due_date":
            if not _valid_date(new_value):
                raise _ToolError("due_date must be a date in YYYY-MM-DD format")
            row[field] = new_value
        elif field == "board":
            if new_value not in PM_BOARDS:
                raise _ToolError("board must be one of: Back end, Front end, Design")
            row[field] = new_value
        return "Task updated successfully."

    # ---------------------------------------------------------- directory
    def _directory_find_email_address(self, args):
        self._check_keys(args, ("name",))
        name = self._required(args, "name")
        if not isinstance(name, str):
            raise _ToolError("name must be a string")
        needle = name.strip().lower()
        if not needle:
            return []
        results = []
        for entry in self._directory:
            full_name = entry["name"].lower()
            email = entry["email"].lower()
            local = email.split("@")[0]
            tokens = full_name.split()
            if (
                needle in full_name
                or needle in tokens
                or needle == local
                or needle in email
            ):
                results.append(entry["email"])
        return sorted(set(results))


_HANDLERS = {
    "analytics.create_plot": Env._analytics_create_plot,
    "analytics.engaged_users_count": Env._analytics_engaged_users_count,
    "analytics.get_average_session_duration": Env._analytics_get_average_session_duration,
    "analytics.get_visitor_information_by_id": Env._analytics_get_visitor_information_by_id,
    "analytics.total_visits_count": Env._analytics_total_visits_count,
    "analytics.traffic_source_count": Env._analytics_traffic_source_count,
    "calendar.create_event": Env._calendar_create_event,
    "calendar.delete_event": Env._calendar_delete_event,
    "calendar.get_event_information_by_id": Env._calendar_get_event_information_by_id,
    "calendar.search_events": Env._calendar_search_events,
    "calendar.update_event": Env._calendar_update_event,
    "company_directory.find_email_address": Env._directory_find_email_address,
    "customer_relationship_manager.add_customer": Env._crm_add_customer,
    "customer_relationship_manager.delete_customer": Env._crm_delete_customer,
    "customer_relationship_manager.search_customers": Env._crm_search_customers,
    "customer_relationship_manager.update_customer": Env._crm_update_customer,
    "email.delete_email": Env._email_delete_email,
    "email.forward_email": Env._email_forward_email,
    "email.get_email_information_by_id": Env._email_get_email_information_by_id,
    "email.reply_email": Env._email_reply_email,
    "email.search_emails": Env._email_search_emails,
    "email.send_email": Env._email_send_email,
    "project_management.create_task": Env._pm_create_task,
    "project_management.delete_task": Env._pm_delete_task,
    "project_management.get_task_information_by_id": Env._pm_get_task_information_by_id,
    "project_management.search_tasks": Env._pm_search_tasks,
    "project_management.update_task": Env._pm_update_task,
}
