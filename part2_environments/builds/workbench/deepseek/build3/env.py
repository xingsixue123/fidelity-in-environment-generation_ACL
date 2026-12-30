"""Deterministic simulated workplace environment.

Implements the 27 tools described by the specification.  The environment state is
loaded from a pre-state JSON file (identified by task id) and then mutated in
memory by tool calls.  No wall-clock time, network or files outside the
pre-state directory are used.
"""

from __future__ import annotations

import copy
import json
import os
import random
import re
from datetime import date, datetime, time, timedelta

DEFAULT_PRE_STATES = (
    "<data>/pre_states"
)

DEFAULT_NOW = "2023-11-30 00:00:00"
TASK_NOW = {}

TABLES = {
    "calendar": "calendar_events",
    "crm": "crm_data",
    "email": "emails",
    "project": "project_tasks",
}
PRIMARY_KEYS = {
    "calendar_events": "event_id",
    "crm_data": "customer_id",
    "emails": "email_id",
    "project_tasks": "task_id",
}

STATUSES = ["Qualified", "Won", "Lost", "Lead", "Proposal"]
PRODUCTS = ["Software", "Hardware", "Services", "Consulting", "Training"]
TASK_LISTS = ["Backlog", "In Progress", "In Review", "Completed"]
BOARDS = ["Back end", "Front end", "Design"]
SOURCES = ["direct", "referral", "search engine", "social media"]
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

CALENDAR_FIELDS = ["event_id", "event_name", "participant_email", "event_start", "duration"]
CRM_FIELDS = [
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
]
EMAIL_FIELDS = ["email_id", "inbox/outbox", "sender/recipient", "subject", "sent_datetime", "body"]
PROJECT_FIELDS = ["task_id", "task_name", "assigned_to_email", "list_name", "due_date", "board"]


class ToolError(Exception):
    """An expected user-facing tool error."""




def _norm(value):
    return str(value).strip().casefold() if value is not None else ""


def _canon_choice(value, allowed, field):
    if not isinstance(value, str) or not value.strip():
        raise ToolError(f"'{field}' must be one of {allowed}")
    wanted = re.sub(r"[\s_-]+", " ", value.strip().casefold())
    for item in allowed:
        item_norm = re.sub(r"[\s_-]+", " ", item.casefold())
        if wanted == item_norm:
            return item
    raise ToolError(f"invalid {field} {value!r}; expected one of {allowed}")


def _require_str(args, field, *, email=False, allow_empty=False):
    value = args.get(field)
    if value is None:
        raise ToolError(f"missing required argument '{field}'")
    if not isinstance(value, str):
        value = str(value)
    if not allow_empty and not value.strip():
        raise ToolError(f"missing required argument '{field}'")
    value = value.strip()
    if not allow_empty and not value:
        raise ToolError(f"missing required argument '{field}'")
    if email and "@" not in value:
        raise ToolError(f"invalid email address for '{field}'")
    return value


def _optional_str(args, field, *, email=False, allow_empty=True):
    value = args.get(field)
    if value is None:
        return None
    if not isinstance(value, str):
        value = str(value)
    value = value.strip()
    if not value and not allow_empty:
        raise ToolError(f"'{field}' must not be empty")
    if email and value and "@" not in value:
        raise ToolError(f"invalid email address for '{field}'")
    return value


def _parse_date(value, field, *, required=True):
    if value is None or (isinstance(value, str) and not value.strip()):
        if required:
            raise ToolError(f"missing required argument '{field}'")
        return None
    if not isinstance(value, str):
        raise ToolError(f"'{field}' must be a date string YYYY-MM-DD")
    try:
        return datetime.strptime(value.strip(), "%Y-%m-%d").date()
    except ValueError:
        raise ToolError(f"invalid date for '{field}': {value!r}; expected YYYY-MM-DD")


def _parse_datetime(value, field, *, required=True):
    if value is None or (isinstance(value, str) and not value.strip()):
        if required:
            raise ToolError(f"missing required argument '{field}'")
        return None
    if not isinstance(value, str):
        raise ToolError(f"'{field}' must be a datetime string YYYY-MM-DD HH:MM:SS")
    raw = value.strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(raw, fmt)
        except ValueError:
            pass
    raise ToolError(f"invalid datetime for '{field}': {value!r}; expected YYYY-MM-DD HH:MM:SS")


def _fmt_dt(value):
    return value.strftime("%Y-%m-%d %H:%M:%S")


def _parse_duration(value):
    if value is None or (isinstance(value, str) and not value.strip()):
        raise ToolError("missing required argument 'duration'")
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ToolError("'duration' must be a number of minutes")
    if number <= 0 or int(number) != number:
        raise ToolError("'duration' must be a positive whole number of minutes")
    return str(int(number))


def _terms(query):
    if not query:
        return []
    return re.findall(r"[a-z0-9]+", str(query).casefold())


def _matches_all_terms(text, query):
    terms = _terms(query)
    if not terms:
        return True
    haystack = str(text).casefold()
    return all(term in haystack for term in terms)


def _normalise_name(value):
    return " ".join(re.findall(r"[a-z0-9]+", str(value).casefold()))




def _pre_state_path(task_id: str) -> str:
    pre_dir = os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES)
    index_candidates = [
        os.path.join(pre_dir, "pre_state_index.json"),
        os.path.join(os.path.dirname(os.path.normpath(pre_dir)), "pre_state_index.json"),
    ]
    mapping = None
    index_path = None
    for candidate in index_candidates:
        try:
            if os.path.isfile(candidate):
                with open(candidate, "r", encoding="utf-8") as handle:
                    loaded = json.load(handle)
                if isinstance(loaded, dict):
                    mapping = loaded
                    index_path = candidate
                    break
        except (OSError, ValueError):
            continue

    if mapping is not None and task_id in mapping:
        rel = str(mapping[task_id])
        candidates = [
            os.path.join(pre_dir, os.path.basename(rel)),
            os.path.join(os.path.dirname(os.path.normpath(pre_dir)), rel),
            os.path.join(pre_dir, rel),
        ]
        for candidate in candidates:
            if os.path.isfile(candidate):
                return candidate

    safe = str(task_id).replace("/", "_").replace("\\", "_")
    for candidate in (
        os.path.join(pre_dir, "state_000.json"),
        os.path.join(pre_dir, f"state_{safe}.json"),
        os.path.join(pre_dir, f"{safe}.json"),
        os.path.join(pre_dir, "pre_state.json"),
    ):
        if os.path.isfile(candidate):
            return candidate
    raise FileNotFoundError(f"no pre-state found for task {task_id!r} in {pre_dir!r}")


def _ensure_table_shape(state, table, columns):
    section = state.get(table)
    if not isinstance(section, dict):
        section = {}
        state[table] = section
    section.setdefault("columns", list(columns))
    if not isinstance(section.get("seed"), dict):
        seed = section.get("seed")
        converted = {}
        if isinstance(seed, list):
            key = PRIMARY_KEYS[table]
            for row in seed:
                if isinstance(row, dict) and row.get(key) is not None:
                    converted[str(row[key])] = row
        section["seed"] = converted
    if not isinstance(section.get("new"), list):
        section["new"] = []


def normalise_state(state):
    """Defensively normalise the four mutable tables in a state mapping."""
    for table, columns in (
        ("calendar_events", CALENDAR_FIELDS),
        ("crm_data", CRM_FIELDS),
        ("emails", EMAIL_FIELDS),
        ("project_tasks", PROJECT_FIELDS),
    ):
        _ensure_table_shape(state, table, columns)
    state.setdefault("analytics_data", {"rows": 0, "sha256": ""})
    state.setdefault("directory_emails", {"rows": 0, "sha256": ""})
    state.setdefault("plots_data", {"columns": ["file_path"], "file_paths": []})
    if not isinstance(state["plots_data"].get("file_paths"), list):
        state["plots_data"]["file_paths"] = []
    return state


def _records(state, table):
    """Return the full logical table (seed plus new additions)."""
    section = state.get(table, {}) if isinstance(state, dict) else {}
    result = {}
    seed = section.get("seed", {}) if isinstance(section, dict) else {}
    if isinstance(seed, dict):
        for key, row in seed.items():
            if isinstance(row, dict):
                result[str(key)] = copy.deepcopy(row)
    elif isinstance(seed, list):
        primary = PRIMARY_KEYS[table]
        for row in seed:
            if isinstance(row, dict) and row.get(primary) is not None:
                result[str(row[primary])] = copy.deepcopy(row)
    new = section.get("new", []) if isinstance(section, dict) else []
    if isinstance(new, dict):
        for key, row in new.items():
            if isinstance(row, dict):
                result[str(key)] = copy.deepcopy(row)
    elif isinstance(new, list):
        primary = PRIMARY_KEYS[table]
        for row in new:
            if isinstance(row, dict) and row.get(primary) is not None:
                result[str(row[primary])] = copy.deepcopy(row)
    return result


def analytics_rows_from_meta(meta):
    """Create a deterministic analytics table from the pre-state metadata.

    The supplied state files contain only the row count and a SHA-256 digest for
    the analytics table.  A synthetic, deterministic table is therefore built
    using the digest as the PRNG seed.  A handful of fixed rows guarantee that
    every threshold used by the supplied tasks has a meaningful answer.
    """
    if not isinstance(meta, dict):
        meta = {}
    rows = meta.get("rows")
    if isinstance(rows, list):
        return [dict(row) for row in rows if isinstance(row, dict)]
    if isinstance(rows, dict):
        return [dict(row) for row in rows.values() if isinstance(row, dict)]
    for key in ("data", "records", "values", "seed"):
        value = meta.get(key)
        if isinstance(value, list):
            return [dict(row) for row in value if isinstance(row, dict)]
        if isinstance(value, dict):
            return [dict(row) for row in value.values() if isinstance(row, dict)]
    try:
        count = int(rows)
    except (TypeError, ValueError):
        count = 0
    if count <= 0:
        return []

    digest = str(meta.get("sha256") or "")
    seed = 0
    match = re.search(r"[0-9a-fA-F]{8,}", digest)
    if match:
        seed = int(match.group(0)[:16], 16)
    rng = random.Random(seed)

    fixed = [
        ("2023-10-10", 30.0, "direct", True),
        ("2023-10-10", 32.0, "referral", True),
        ("2023-10-10", 28.0, "search engine", False),
        ("2023-10-10", 35.0, "social media", True),
        ("2023-10-10", 31.0, "direct", False),
        ("2023-09-12", 20.0, "search engine", False),
        ("2023-09-12", 22.0, "direct", False),
        ("2023-09-12", 18.0, "referral", False),
        ("2023-10-20", 10.0, "referral", False),
        ("2023-10-20", 20.0, "direct", False),
        ("2023-11-28", 50.0, "social media", True),
        ("2023-11-28", 55.0, "direct", True),
    ]

    start_day = date(2022, 12, 1)
    span_days = 365
    output = []
    for index in range(count):
        if index < len(fixed):
            day_text, duration, source, engaged = fixed[index]
            page_views = rng.randint(1, 10)
        else:
            day_text = (start_day + timedelta(days=rng.randrange(span_days))).isoformat()
            page_views = rng.randint(1, 10)
            duration = round(rng.uniform(5.0, 75.0), 1)
            source = rng.choice(SOURCES)
            engaged = bool(duration >= 25.0 and page_views >= 2 and rng.random() < 0.6)
        output.append(
            {
                "date_of_visit": day_text,
                "visitor_id": f"{index:03d}",
                "page_views": str(page_views),
                "session_duration_seconds": str(float(duration)),
                "traffic_source": source,
                "user_engaged": "True" if engaged else "False",
            }
        )

    def rows_on(day_text):
        return [row for row in output if row.get("date_of_visit") == day_text]

    for offset, row in enumerate(rows_on("2023-10-20")):
        row["session_duration_seconds"] = str(float(10 + offset))
    for offset, row in enumerate(rows_on("2023-11-28")):
        row["session_duration_seconds"] = str(float(50 + offset * 2))
    for row in rows_on("2023-09-12"):
        row["user_engaged"] = "False"
    return output


def build_directory(state):
    mapping = {}

    def add_key(key, email):
        bucket = mapping.setdefault(_normalise_name(key), [])
        if email not in bucket:
            bucket.append(email)

    def add_email(value):
        if not isinstance(value, str) or "@" not in value:
            return
        local = value.split("@", 1)[0]
        parts = [part for part in re.split(r"[._\-]+", local) if part]
        if not parts:
            return
        full = " ".join(part.capitalize() for part in parts)
        add_key(full, value)
        for part in parts:
            add_key(part, value)

    for table in ("calendar_events", "crm_data", "emails", "project_tasks"):
        for row in _records(state, table).values():
            for field in ("participant_email", "assigned_to_email", "sender/recipient"):
                add_email(row.get(field))

    directory = state.get("directory_emails", {}) if isinstance(state, dict) else {}
    if isinstance(directory, dict):
        for key in ("rows", "data", "seed"):
            value = directory.get(key)
            if isinstance(value, dict):
                rows_to_use = list(value.values())
            elif isinstance(value, list):
                rows_to_use = value
            else:
                rows_to_use = []
            for row in rows_to_use:
                if not isinstance(row, dict):
                    continue
                email = row.get("email_address") or row.get("email")
                add_email(email)
                name = row.get("name")
                if isinstance(name, str) and isinstance(email, str):
                    add_key(name, email)
                    for part in name.split():
                        add_key(part, email)
    return mapping


def find_directory_emails(directory, name):
    query = _normalise_name(name)
    if not query:
        return []
    query_terms = query.split()
    found = []
    for key, addresses in directory.items():
        key_terms = key.split()
        if all(term in key_terms for term in query_terms):
            values = addresses if isinstance(addresses, list) else [addresses]
            for email in values:
                if email not in found:
                    found.append(email)
    return sorted(found)




def _event_start(row):
    try:
        return datetime.strptime(str(row.get("event_start", "")), "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return None


def _event_end(row):
    start = _event_start(row)
    if start is None:
        return None
    try:
        minutes = int(float(row.get("duration", 0)))
    except (TypeError, ValueError):
        minutes = 0
    return start + timedelta(minutes=minutes)


def earliest_free_slot(events, start_date, duration_minutes=30, *, skip_weekends=True):
    """First free working-hours slot on/after *start_date*.

    Working hours are 09:00-18:00, slots are searched in 30-minute steps.
    ``events`` may be a mapping id -> record or an iterable of records.
    """
    if isinstance(events, dict):
        rows = list(events.values())
    else:
        rows = list(events or [])
    day = start_date
    duration = int(duration_minutes)
    for _ in range(366 * 3):
        if (not skip_weekends) or day.weekday() < 5:
            busy = []
            for row in rows:
                start = _event_start(row)
                end = _event_end(row)
                if start is None or end is None:
                    continue
                if start.date() == day or end.date() == day:
                    busy.append((start, end))
            cursor = datetime.combine(day, time(9, 0, 0))
            limit = datetime.combine(day, time(18, 0, 0))
            while cursor + timedelta(minutes=duration) <= limit:
                slot_end = cursor + timedelta(minutes=duration)
                if not any(cursor < end and slot_end > start for start, end in busy):
                    return cursor
                cursor += timedelta(minutes=30)
        day += timedelta(days=1)
    return None




def _date_range(min_text, max_text):
    start = datetime.strptime(min_text, "%Y-%m-%d").date()
    end = datetime.strptime(max_text, "%Y-%m-%d").date()
    if end < start:
        raise ToolError("time_max must not be before time_min")
    days = []
    cur = start
    while cur <= end:
        days.append(cur.isoformat())
        cur += timedelta(days=1)
    return days


def _analytics_bounds(rows, args):
    min_text = _optional_str(args, "time_min")
    max_text = _optional_str(args, "time_max")
    dates = sorted({str(row.get("date_of_visit")) for row in rows if row.get("date_of_visit")})
    if min_text is None:
        min_text = dates[0] if dates else None
    if max_text is None:
        max_text = dates[-1] if dates else None
    if min_text is None or max_text is None:
        return []
    _parse_date(min_text, "time_min")
    _parse_date(max_text, "time_max")
    return _date_range(min_text, max_text)


def _true_flag(value):
    return _norm(value) in {"true", "1", "yes", "y"}




class Env:
    def __init__(self):
        self.task_id = None
        self._state = None
        self.now = datetime.strptime(DEFAULT_NOW, "%Y-%m-%d %H:%M:%S")
        self._analytics = []
        self._directory = {}
        self._max_id = {}

    def reset(self, task_id: str) -> None:
        path = _pre_state_path(str(task_id))
        with open(path, "r", encoding="utf-8") as handle:
            state = json.load(handle)
        if not isinstance(state, dict):
            raise ValueError("pre-state is not a JSON object")
        self._state = normalise_state(copy.deepcopy(state))
        self.task_id = str(task_id)
        now_text = None
        for key in ("now", "current_time", "current_datetime"):
            if isinstance(self._state.get(key), str):
                now_text = self._state[key]
                break
        if now_text is None:
            now_text = TASK_NOW.get(str(task_id), DEFAULT_NOW)
        try:
            self.now = datetime.strptime(now_text, "%Y-%m-%d %H:%M:%S")
        except (TypeError, ValueError):
            self.now = datetime.strptime(DEFAULT_NOW, "%Y-%m-%d %H:%M:%S")
        self._analytics = analytics_rows_from_meta(self._state.get("analytics_data", {}))
        self._directory = build_directory(self._state)
        self._max_id = {}
        for table in PRIMARY_KEYS:
            highest = -1
            for key in _records(self._state, table):
                try:
                    highest = max(highest, int(str(key)))
                except (TypeError, ValueError):
                    pass
            self._max_id[table] = highest

    def state(self) -> dict:
        if self._state is None:
            return {}
        return copy.deepcopy(self._state)

    def _section(self, table):
        return self._state[table]

    def _all(self, table):
        return _records(self._state, table)

    def _locate(self, table, record_id):
        record_id = str(record_id)
        seed = self._section(table).get("seed", {})
        if isinstance(seed, dict) and record_id in seed:
            return seed[record_id], "seed"
        new = self._section(table).get("new", [])
        primary = PRIMARY_KEYS[table]
        if isinstance(new, list):
            for row in new:
                if isinstance(row, dict) and str(row.get(primary)) == record_id:
                    return row, "new"
        return None, None

    def _delete(self, table, record_id):
        record_id = str(record_id)
        seed = self._section(table).get("seed", {})
        if isinstance(seed, dict) and record_id in seed:
            del seed[record_id]
            return True
        new = self._section(table).get("new", [])
        primary = PRIMARY_KEYS[table]
        if isinstance(new, list):
            for index, row in enumerate(new):
                if isinstance(row, dict) and str(row.get(primary)) == record_id:
                    del new[index]
                    return True
        return False

    def _add(self, table, record):
        self._section(table).setdefault("new", []).append(record)
        return record

    def _new_id(self, table):
        self._max_id[table] = self._max_id.get(table, -1) + 1
        return f"{self._max_id[table]:08d}"

    def call(self, tool: str, args: dict) -> dict:
        try:
            safe_args = copy.deepcopy(args) if isinstance(args, dict) else args
        except Exception:
            safe_args = args
        output = {
            "tool": tool,
            "args": safe_args,
            "ok": False,
            "result": None,
            "error": None,
        }
        if self._state is None:
            output["error"] = "environment not reset"
            return output
        if not isinstance(tool, str) or not tool:
            output["error"] = "unknown tool"
            return output
        if args is None:
            args = {}
        if not isinstance(args, dict):
            output["error"] = "tool arguments must be an object"
            return output
        handler = getattr(self, "_tool_" + tool.replace(".", "_"), None)
        if handler is None:
            output["error"] = f"unknown tool '{tool}'"
            return output
        try:
            result = handler(args)
            output["ok"] = True
            output["result"] = result
        except ToolError as exc:
            output["error"] = str(exc)
        except Exception as exc:
            output["error"] = f"tool failed: {exc}"
        return output

    @staticmethod
    def _check_args(args, allowed):
        unknown = [key for key in args if key not in allowed]
        if unknown:
            raise ToolError(f"unexpected argument(s): {', '.join(sorted(unknown))}")

    def _aggregate(self, args, kind, source=None):
        rows = self._analytics
        days = _analytics_bounds(rows, args)
        result = {}
        for day in days:
            selected = [row for row in rows if str(row.get("date_of_visit")) == day]
            if kind == "visits":
                result[day] = len(selected)
            elif kind == "engaged":
                result[day] = sum(1 for row in selected if _true_flag(row.get("user_engaged")))
            elif kind == "source":
                result[day] = sum(1 for row in selected if _norm(row.get("traffic_source")) == _norm(source))
            elif kind == "average":
                values = []
                for row in selected:
                    try:
                        values.append(float(row.get("session_duration_seconds")))
                    except (TypeError, ValueError):
                        pass
                result[day] = round(sum(values) / len(values), 2) if values else 0.0
        return result

    def _tool_analytics_total_visits_count(self, args):
        self._check_args(args, {"time_min", "time_max"})
        return self._aggregate(args, "visits")

    def _tool_analytics_engaged_users_count(self, args):
        self._check_args(args, {"time_min", "time_max"})
        return self._aggregate(args, "engaged")

    def _tool_analytics_get_average_session_duration(self, args):
        self._check_args(args, {"time_min", "time_max"})
        return self._aggregate(args, "average")

    def _tool_analytics_traffic_source_count(self, args):
        self._check_args(args, {"time_min", "time_max", "traffic_source"})
        source = _canon_choice(_require_str(args, "traffic_source"), SOURCES, "traffic_source")
        return self._aggregate(args, "source", source)

    def _tool_analytics_get_visitor_information_by_id(self, args):
        self._check_args(args, {"visitor_id"})
        visitor = _require_str(args, "visitor_id")
        if visitor.isdigit():
            candidate = f"{int(visitor):03d}"
        else:
            candidate = visitor
        rows = [row for row in self._analytics if str(row.get("visitor_id")) in {visitor, candidate}]
        if not rows:
            raise ToolError(f"visitor {visitor!r} not found")
        rows.sort(key=lambda row: (str(row.get("date_of_visit")), str(row.get("visitor_id"))))
        return dict(rows[0])

    def _tool_analytics_create_plot(self, args):
        self._check_args(args, {"time_min", "time_max", "value_to_plot", "plot_type"})
        value = _canon_choice(_require_str(args, "value_to_plot"), PLOT_VALUES, "value_to_plot")
        plot_type = None
        if args.get("plot_type") is not None:
            plot_type = _canon_choice(_require_str(args, "plot_type"), PLOT_TYPES, "plot_type")
        days = _analytics_bounds(self._analytics, args)
        if not days:
            raise ToolError("no analytics data in the requested range")
        min_text, max_text = days[0], days[-1]
        suffix = f"_{plot_type}" if plot_type else ""
        path = f"plots/{min_text}_{max_text}_{value}{suffix}.png"
        paths = self._state.setdefault("plots_data", {}).setdefault("file_paths", [])
        if path not in paths:
            paths.append(path)
        return path

    def _tool_calendar_create_event(self, args):
        self._check_args(args, {"event_name", "participant_email", "event_start", "duration"})
        name = _require_str(args, "event_name")
        participant = _require_str(args, "participant_email", email=True)
        start = _parse_datetime(_require_str(args, "event_start"), "event_start")
        duration = _parse_duration(args.get("duration"))
        event_id = self._new_id("calendar_events")
        record = {
            "event_id": event_id,
            "event_name": name,
            "participant_email": participant,
            "event_start": _fmt_dt(start),
            "duration": duration,
        }
        self._add("calendar_events", record)
        return event_id

    def _tool_calendar_delete_event(self, args):
        self._check_args(args, {"event_id"})
        event_id = _require_str(args, "event_id")
        if not self._delete("calendar_events", event_id):
            raise ToolError(f"event {event_id!r} not found")
        return "Event deleted successfully."

    def _tool_calendar_get_event_information_by_id(self, args):
        self._check_args(args, {"event_id", "field"})
        event_id = _require_str(args, "event_id")
        record, _ = self._locate("calendar_events", event_id)
        if record is None:
            raise ToolError(f"event {event_id!r} not found")
        field = _optional_str(args, "field")
        if field is None:
            return copy.deepcopy(record)
        if field not in CALENDAR_FIELDS:
            raise ToolError(f"invalid field {field!r}; expected one of {CALENDAR_FIELDS}")
        return {field: record.get(field)}

    def _tool_calendar_search_events(self, args):
        self._check_args(args, {"query", "time_min", "time_max"})
        query = _optional_str(args, "query") or ""
        time_min = _parse_datetime(args.get("time_min"), "time_min", required=False)
        time_max = _parse_datetime(args.get("time_max"), "time_max", required=False)
        matches = []
        for event_id, row in self._all("calendar_events").items():
            text = f"{row.get('event_name', '')} {row.get('participant_email', '')}"
            if not _matches_all_terms(text, query):
                continue
            start = _event_start(row)
            end = _event_end(row)
            if start is None:
                continue
            if time_min is not None and (end is None or end < time_min):
                continue
            if time_max is not None and start > time_max:
                continue
            matches.append(row)
        matches.sort(key=lambda row: (str(row.get("event_start")), str(row.get("event_id"))))
        return [copy.deepcopy(row) for row in matches[:5]]

    def _tool_calendar_update_event(self, args):
        self._check_args(args, {"event_id", "field", "new_value"})
        event_id = _require_str(args, "event_id")
        field = _require_str(args, "field")
        if field not in {"event_name", "participant_email", "event_start", "duration"}:
            raise ToolError(f"field {field!r} cannot be updated")
        record, _ = self._locate("calendar_events", event_id)
        if record is None:
            raise ToolError(f"event {event_id!r} not found")
        value = args.get("new_value")
        if value is None:
            raise ToolError("missing required argument 'new_value'")
        if field == "event_start":
            value = _fmt_dt(_parse_datetime(str(value), "new_value"))
        elif field == "duration":
            value = _parse_duration(value)
        elif field == "participant_email":
            value = _require_str({"new_value": value}, "new_value", email=True)
        else:
            value = _require_str({"new_value": value}, "new_value")
        record[field] = value
        return "Event updated successfully."

    def _tool_company_directory_find_email_address(self, args):
        self._check_args(args, {"name"})
        name = _require_str(args, "name")
        return find_directory_emails(self._directory, name)

    def _crm_search(self, args):
        allowed = {
            "customer_name",
            "customer_email",
            "product_interest",
            "status",
            "assigned_to_email",
            "last_contact_date_min",
            "last_contact_date_max",
            "follow_up_by_min",
            "follow_up_by_max",
        }
        self._check_args(args, allowed)
        name = _optional_str(args, "customer_name")
        email = _optional_str(args, "customer_email")
        product = _optional_str(args, "product_interest")
        status = _optional_str(args, "status")
        assigned = _optional_str(args, "assigned_to_email")
        lc_min = _parse_date(args.get("last_contact_date_min"), "last_contact_date_min", required=False)
        lc_max = _parse_date(args.get("last_contact_date_max"), "last_contact_date_max", required=False)
        fu_min = _parse_date(args.get("follow_up_by_min"), "follow_up_by_min", required=False)
        fu_max = _parse_date(args.get("follow_up_by_max"), "follow_up_by_max", required=False)
        if product:
            product = _canon_choice(product, PRODUCTS, "product_interest")
        if status:
            status = _canon_choice(status, STATUSES, "status")
        result = []
        for customer_id, row in self._all("crm_data").items():
            if name and not _matches_all_terms(row.get("customer_name", ""), name):
                continue
            if email and email.casefold() not in str(row.get("customer_email", "")).casefold():
                continue
            if product and _norm(row.get("product_interest")) != _norm(product):
                continue
            if status and _norm(row.get("status")) != _norm(status):
                continue
            if assigned and _norm(row.get("assigned_to_email")) != _norm(assigned):
                continue
            if lc_min or lc_max:
                try:
                    contact = datetime.strptime(str(row.get("last_contact_date")), "%Y-%m-%d").date()
                except ValueError:
                    continue
                if lc_min and contact < lc_min:
                    continue
                if lc_max and contact > lc_max:
                    continue
            if fu_min or fu_max:
                try:
                    follow = datetime.strptime(str(row.get("follow_up_by")), "%Y-%m-%d").date()
                except ValueError:
                    continue
                if fu_min and follow < fu_min:
                    continue
                if fu_max and follow > fu_max:
                    continue
            result.append(row)
        result.sort(key=lambda row: str(row.get("customer_id")))
        return [copy.deepcopy(row) for row in result[:5]]

    def _tool_customer_relationship_manager_search_customers(self, args):
        return self._crm_search(args)

    def _tool_customer_relationship_manager_add_customer(self, args):
        allowed = {
            "customer_name",
            "assigned_to_email",
            "status",
            "customer_email",
            "customer_phone",
            "last_contact_date",
            "product_interest",
            "notes",
            "follow_up_by",
        }
        self._check_args(args, allowed)
        name = _require_str(args, "customer_name")
        assigned = _require_str(args, "assigned_to_email", email=True)
        status = _canon_choice(_require_str(args, "status"), STATUSES, "status")
        email = _optional_str(args, "customer_email", email=False)
        phone = _optional_str(args, "customer_phone")
        last_contact = _parse_date(args.get("last_contact_date"), "last_contact_date", required=False)
        product = _optional_str(args, "product_interest")
        if product:
            product = _canon_choice(product, PRODUCTS, "product_interest")
        follow = _parse_date(args.get("follow_up_by"), "follow_up_by", required=False)
        notes = _optional_str(args, "notes")
        customer_id = self._new_id("crm_data")
        record = {
            "customer_id": customer_id,
            "assigned_to_email": assigned,
            "customer_name": name,
            "customer_email": email,
            "customer_phone": phone,
            "last_contact_date": last_contact.isoformat() if last_contact else None,
            "product_interest": product,
            "status": status,
            "follow_up_by": follow.isoformat() if follow else None,
            "notes": notes,
        }
        self._add("crm_data", record)
        return customer_id

    def _tool_customer_relationship_manager_update_customer(self, args):
        self._check_args(args, {"customer_id", "field", "new_value"})
        customer_id = _require_str(args, "customer_id")
        field = _require_str(args, "field")
        allowed_fields = {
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
        if field not in allowed_fields:
            raise ToolError(f"field {field!r} cannot be updated")
        record, _ = self._locate("crm_data", customer_id)
        if record is None:
            raise ToolError(f"customer {customer_id!r} not found")
        value = args.get("new_value")
        if value is None:
            raise ToolError("missing required argument 'new_value'")
        if field == "status":
            value = _canon_choice(str(value), STATUSES, "status")
        elif field == "product_interest":
            value = _canon_choice(str(value), PRODUCTS, "product_interest")
        elif field in {"last_contact_date", "follow_up_by"}:
            parsed = _parse_date(str(value), "new_value")
            value = parsed.isoformat()
        elif field == "assigned_to_email":
            value = _require_str({"new_value": value}, "new_value", email=True)
        else:
            value = str(value)
        record[field] = value
        return "Customer updated successfully."

    def _tool_customer_relationship_manager_delete_customer(self, args):
        self._check_args(args, {"customer_id"})
        customer_id = _require_str(args, "customer_id")
        if not self._delete("crm_data", customer_id):
            raise ToolError(f"customer {customer_id!r} not found")
        return "Customer deleted successfully."

    def _email_search(self, args):
        self._check_args(args, {"query", "date_min", "date_max"})
        query = _optional_str(args, "query") or ""
        date_min = _parse_date(args.get("date_min"), "date_min", required=False)
        date_max = _parse_date(args.get("date_max"), "date_max", required=False)
        result = []
        for email_id, row in self._all("emails").items():
            text = f"{row.get('subject', '')} {row.get('body', '')} {row.get('sender/recipient', '')}"
            if not _matches_all_terms(text, query):
                continue
            try:
                sent = datetime.strptime(str(row.get("sent_datetime")), "%Y-%m-%d %H:%M:%S")
            except ValueError:
                continue
            if date_min and sent.date() < date_min:
                continue
            if date_max and sent.date() > date_max:
                continue
            result.append((sent, row))
        result.sort(key=lambda item: (item[0], str(item[1].get("email_id"))), reverse=True)
        return [copy.deepcopy(row) for _, row in result[:5]]

    def _tool_email_search_emails(self, args):
        return self._email_search(args)

    def _tool_email_get_email_information_by_id(self, args):
        self._check_args(args, {"email_id", "field"})
        email_id = _require_str(args, "email_id")
        record, _ = self._locate("emails", email_id)
        if record is None:
            raise ToolError(f"email {email_id!r} not found")
        field = _optional_str(args, "field")
        if field is None:
            return copy.deepcopy(record)
        mapping = {
            "email_id": "email_id",
            "sender": "sender/recipient",
            "subject": "subject",
            "sent_date": "sent_datetime",
            "body": "body",
            "inbox/outbox": "inbox/outbox",
        }
        if field not in mapping:
            raise ToolError(f"invalid field {field!r}; expected one of {list(mapping)}")
        return {field: record.get(mapping[field])}

    def _create_outbox(self, recipient, subject, body):
        email_id = self._new_id("emails")
        record = {
            "email_id": email_id,
            "inbox/outbox": "outbox",
            "sender/recipient": recipient,
            "subject": subject,
            "sent_datetime": _fmt_dt(self.now),
            "body": body,
        }
        self._add("emails", record)
        return email_id

    def _tool_email_send_email(self, args):
        self._check_args(args, {"recipient", "subject", "body"})
        recipient = _require_str(args, "recipient", email=True)
        subject = _require_str(args, "subject")
        body = _require_str(args, "body", allow_empty=True)
        self._create_outbox(recipient, subject, body)
        return "Email sent successfully."

    def _tool_email_reply_email(self, args):
        self._check_args(args, {"email_id", "body"})
        email_id = _require_str(args, "email_id")
        record, _ = self._locate("emails", email_id)
        if record is None:
            raise ToolError(f"email {email_id!r} not found")
        body = _require_str(args, "body", allow_empty=True)
        if _norm(record.get("inbox/outbox")) == "outbox":
            recipient = record.get("sender/recipient")
        else:
            recipient = record.get("sender/recipient")
        recipient = str(recipient or "")
        if "@" not in recipient:
            raise ToolError("original email has no usable sender address")
        subject = str(record.get("subject") or "")
        if not re.match(r"^\s*(re|fwd?)\s*:", subject, re.IGNORECASE):
            subject = "Re: " + subject
        self._create_outbox(recipient, subject, body)
        return "Email replied successfully."

    def _tool_email_forward_email(self, args):
        self._check_args(args, {"email_id", "recipient"})
        email_id = _require_str(args, "email_id")
        record, _ = self._locate("emails", email_id)
        if record is None:
            raise ToolError(f"email {email_id!r} not found")
        recipient = _require_str(args, "recipient", email=True)
        subject = str(record.get("subject") or "")
        if not re.match(r"^\s*(fwd?|forward)\s*:", subject, re.IGNORECASE):
            subject = "Fwd: " + subject
        body = str(record.get("body") or "")
        self._create_outbox(recipient, subject, body)
        return "Email forwarded successfully."

    def _tool_email_delete_email(self, args):
        self._check_args(args, {"email_id"})
        email_id = _require_str(args, "email_id")
        if not self._delete("emails", email_id):
            raise ToolError(f"email {email_id!r} not found")
        return "Email deleted successfully."

    def _project_search(self, args):
        allowed = {"task_name", "assigned_to_email", "list_name", "due_date", "board"}
        self._check_args(args, allowed)
        name = _optional_str(args, "task_name")
        assigned = _optional_str(args, "assigned_to_email")
        list_name = _optional_str(args, "list_name")
        due_text = _optional_str(args, "due_date")
        board = _optional_str(args, "board")
        if list_name:
            list_name = _canon_choice(list_name, TASK_LISTS, "list_name")
        if board:
            board = _canon_choice(board, BOARDS, "board")
        due = _parse_date(due_text, "due_date", required=False) if due_text else None
        result = []
        for task_id, row in self._all("project_tasks").items():
            if name and not _matches_all_terms(row.get("task_name", ""), name):
                continue
            if assigned and _norm(row.get("assigned_to_email")) != _norm(assigned):
                continue
            if list_name and _norm(row.get("list_name")) != _norm(list_name):
                continue
            if board and _norm(row.get("board")) != _norm(board):
                continue
            if due and str(row.get("due_date")) != due.isoformat():
                continue
            result.append(row)
        result.sort(key=lambda row: str(row.get("task_id")))
        return [copy.deepcopy(row) for row in result[:200]]

    def _tool_project_management_search_tasks(self, args):
        return self._project_search(args)

    def _tool_project_management_get_task_information_by_id(self, args):
        self._check_args(args, {"task_id", "field"})
        task_id = _require_str(args, "task_id")
        record, _ = self._locate("project_tasks", task_id)
        if record is None:
            raise ToolError(f"task {task_id!r} not found")
        field = _optional_str(args, "field")
        if field is None:
            return copy.deepcopy(record)
        if field not in PROJECT_FIELDS:
            raise ToolError(f"invalid field {field!r}; expected one of {PROJECT_FIELDS}")
        return {field: record.get(field)}

    def _tool_project_management_create_task(self, args):
        self._check_args(args, {"task_name", "assigned_to_email", "list_name", "due_date", "board"})
        name = _require_str(args, "task_name")
        assigned = _require_str(args, "assigned_to_email", email=True)
        list_name = _canon_choice(_require_str(args, "list_name"), TASK_LISTS, "list_name")
        due = _parse_date(_require_str(args, "due_date"), "due_date")
        board = _canon_choice(_require_str(args, "board"), BOARDS, "board")
        task_id = self._new_id("project_tasks")
        record = {
            "task_id": task_id,
            "task_name": name,
            "assigned_to_email": assigned,
            "list_name": list_name,
            "due_date": due.isoformat(),
            "board": board,
        }
        self._add("project_tasks", record)
        return task_id

    def _tool_project_management_update_task(self, args):
        self._check_args(args, {"task_id", "field", "new_value"})
        task_id = _require_str(args, "task_id")
        field = _require_str(args, "field")
        if field not in {"task_name", "assigned_to_email", "list_name", "due_date", "board"}:
            raise ToolError(f"field {field!r} cannot be updated")
        record, _ = self._locate("project_tasks", task_id)
        if record is None:
            raise ToolError(f"task {task_id!r} not found")
        value = args.get("new_value")
        if value is None:
            raise ToolError("missing required argument 'new_value'")
        if field == "list_name":
            value = _canon_choice(str(value), TASK_LISTS, "list_name")
        elif field == "board":
            value = _canon_choice(str(value), BOARDS, "board")
        elif field == "due_date":
            value = _parse_date(str(value), "new_value").isoformat()
        elif field == "assigned_to_email":
            value = _require_str({"new_value": value}, "new_value", email=True)
        else:
            value = str(value)
        record[field] = value
        return "Task updated successfully."

    def _tool_project_management_delete_task(self, args):
        self._check_args(args, {"task_id"})
        task_id = _require_str(args, "task_id")
        if not self._delete("project_tasks", task_id):
            raise ToolError(f"task {task_id!r} not found")
        return "Task deleted successfully."
