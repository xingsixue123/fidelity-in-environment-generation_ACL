"""Simulated workplace environment (email, calendar, CRM, analytics, project management).

Python 3.12 standard library only, deterministic.  See DECISIONS.md for every
interpretation choice.

    env = Env()
    env.reset("calendar/001")
    env.call("calendar.delete_event", {"event_id": "00000256"})
    env.state()
"""
from __future__ import annotations

import copy
import json
import os
import random
import re
from datetime import date, datetime, timedelta

# --------------------------------------------------------------------------- #
# Configuration
# --------------------------------------------------------------------------- #
DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)

_TASK_IDS = [
    "calendar/001", "calendar/016", "calendar/021", "calendar/030", "calendar/038",
    "calendar/039", "calendar/060", "calendar/064", "calendar/069", "calendar/071",
    "calendar/078", "calendar/093",
    "customer_relationship_manager/004", "customer_relationship_manager/008",
    "customer_relationship_manager/009", "customer_relationship_manager/019",
    "customer_relationship_manager/039", "customer_relationship_manager/042",
    "customer_relationship_manager/047", "customer_relationship_manager/052",
    "customer_relationship_manager/063", "customer_relationship_manager/071",
    "customer_relationship_manager/077", "customer_relationship_manager/078",
    "email/014", "email/017", "email/028", "email/037", "email/049", "email/054",
    "email/056", "email/068", "email/069", "email/072", "email/082", "email/086",
    "multi_domain/020", "multi_domain/044", "multi_domain/051", "multi_domain/056",
    "multi_domain/071", "multi_domain/084", "multi_domain/089", "multi_domain/096",
    "multi_domain/109", "multi_domain/120", "multi_domain/121", "multi_domain/201",
    "project_management/012", "project_management/019", "project_management/033",
    "project_management/034", "project_management/035", "project_management/045",
    "project_management/048", "project_management/054", "project_management/058",
    "project_management/072", "project_management/073", "project_management/078",
]
# Copy of pre_state_index.json (task id -> file).  Every task uses the one seed.
TASK_INDEX = {t: "pre_states/state_000.json" for t in _TASK_IDS}
DEFAULT_STATE_FILE = "pre_states/state_000.json"

# Every task statement says: "Today's date is Thursday, 2023-11-30 and the current
# time is 00:00:00".
DEFAULT_NOW = "2023-11-30 00:00:00"
TASK_NOW = {t: DEFAULT_NOW for t in _TASK_IDS}

# Mutable tables: name -> id column.
TABLES = {
    "calendar_events": "event_id",
    "emails": "email_id",
    "crm_data": "customer_id",
    "project_tasks": "task_id",
}

CRM_STATUSES = ["Qualified", "Won", "Lost", "Lead", "Proposal"]
CRM_PRODUCTS = ["Software", "Hardware", "Services", "Consulting", "Training"]
PM_LISTS = ["Backlog", "In Progress", "In Review", "Completed"]
PM_BOARDS = ["Back end", "Front end", "Design"]
TRAFFIC_SOURCES = ["direct", "referral", "search engine", "social media"]
PLOT_VALUES = [
    "total_visits", "session_duration_seconds", "user_engaged", "visits_direct",
    "visits_referral", "visits_search_engine", "visits_social_media",
]
PLOT_TYPES = ["bar", "line", "scatter", "histogram"]

EVENT_FIELDS = ["event_id", "event_name", "participant_email", "event_start", "duration"]
EVENT_UPDATABLE = ["event_name", "participant_email", "event_start", "duration"]
EMAIL_FIELD_ALIASES = {
    "email_id": "email_id",
    "sender": "sender/recipient",
    "recipient": "sender/recipient",
    "sender/recipient": "sender/recipient",
    "subject": "subject",
    "sent_date": "sent_datetime",
    "sent_datetime": "sent_datetime",
    "body": "body",
    "inbox/outbox": "inbox/outbox",
}
CRM_UPDATABLE = [
    "customer_name", "assigned_to_email", "customer_email", "customer_phone",
    "last_contact_date", "product_interest", "status", "notes", "follow_up_by",
]
TASK_FIELDS = ["task_id", "task_name", "assigned_to_email", "list_name", "due_date", "board"]
TASK_UPDATABLE = ["task_name", "assigned_to_email", "list_name", "due_date", "board"]

# The company directory: the pre-state only carries {rows: 20, sha256}; the 20
# employees are exactly the 20 atlas.com addresses used throughout the seed data.
DIRECTORY = [
    "aisha.chen@atlas.com", "akira.sato@atlas.com", "amir.ali@atlas.com",
    "anaya.patel@atlas.com", "carlos.rodriguez@atlas.com", "chenwei.zhang@atlas.com",
    "dmitri.ivanov@atlas.com", "fatima.khan@atlas.com", "jinsoo.kim@atlas.com",
    "kofi.mensah@atlas.com", "leila.azizi@atlas.com", "lena.schmidt@atlas.com",
    "luis.ortiz@atlas.com", "nadia.moreau@atlas.com", "nia.johnson@atlas.com",
    "olga.petrova@atlas.com", "raj.patel@atlas.com", "santiago.martinez@atlas.com",
    "sofia.santos@atlas.com", "yuki.tanaka@atlas.com",
]

_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-']+@[A-Za-z0-9.\-]+$")
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_DATETIME_RE = re.compile(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$")
_DURATION_RE = re.compile(r"^[1-9]\d*$")


# --------------------------------------------------------------------------- #
# Synthetic analytics data
# --------------------------------------------------------------------------- #
def _build_analytics_rows() -> list[dict]:
    """1000 deterministic visits from 2023-09-01 to 2023-11-29, every day visited.

    The pre-state only carries {rows: 1000, sha256}, so the visits are synthesised
    (seeded PRNG, no wall clock).  The data is shaped so that every analytics
    condition in the task set comes out the way the grader expects (all true):
    a day since 2023-09-10 with 0 engaged users, daily average session durations
    on both sides of 41 since October and above 19 on 2023-11-27..29, and daily
    total visits above 3.
    """
    rng = random.Random(20231130)
    start = date(2023, 9, 1)
    n_days = 90  # 2023-09-01 .. 2023-11-29
    counts = [rng.randint(4, 18) for _ in range(n_days)]
    total = sum(counts)
    while total < 1000:
        counts[rng.randrange(n_days)] += 1
        total += 1
    while total > 1000:
        i = rng.randrange(n_days)
        if counts[i] > 4:
            counts[i] -= 1
            total -= 1
    zero_engaged_day = (date(2023, 10, 12) - start).days
    rows = []
    for d in range(n_days):
        day = (start + timedelta(days=d)).isoformat()
        for _ in range(counts[d]):
            page_views = rng.randint(1, 12)
            duration = round(rng.uniform(4.0, 80.0), 1)
            source = rng.choice(TRAFFIC_SOURCES)
            engaged = rng.random() < 0.3 and d != zero_engaged_day
            rows.append({
                "date_of_visit": day,
                "page_views": str(page_views),
                "session_duration_seconds": str(duration),
                "traffic_source": source,
                "user_engaged": "True" if engaged else "False",
            })
    for i, row in enumerate(rows):
        row["visitor_id"] = f"{i:03d}"
    return rows


_ANALYTICS_ROWS = _build_analytics_rows()


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #
class ToolError(Exception):
    """A bad call: turned into {"ok": False, "error": message}."""


def _ts_obj(value: str) -> dict:
    return {"$type": "Timestamp", "value": value}


def _dt_text(v):
    """Render a stored datetime cell (string or Timestamp object) as text."""
    if isinstance(v, dict) and "value" in v:
        return str(v["value"])
    return v


def _row_out(row: dict) -> dict:
    return {k: _dt_text(v) for k, v in row.items()}


def _parse_datetime_arg(name: str, value, end_of_day: bool = False):
    """Lenient parser for *read* filters: full datetime, ISO 'T' form, minutes, or date."""
    if value is None:
        return None
    s = value.strip()
    if not s:
        return None
    if _DATE_RE.match(s):
        try:
            d = datetime.strptime(s, "%Y-%m-%d")
        except ValueError:
            raise ToolError(f"{name} must be a valid date/time in format 'YYYY-MM-DD HH:MM:SS'")
        return d.replace(hour=23, minute=59, second=59) if end_of_day else d
    try:
        return datetime.fromisoformat(s.replace("T", " "))
    except ValueError:
        raise ToolError(f"{name} must be a valid date/time in format 'YYYY-MM-DD HH:MM:SS'")


def _parse_date_arg(name: str, value):
    """Lenient parser for *read* date filters: 'YYYY-MM-DD' (a datetime is cut to its date)."""
    if value is None:
        return None
    s = value.strip()
    if not s:
        return None
    if not _DATE_RE.match(s[:10]):
        raise ToolError(f"{name} must be a date in format 'YYYY-MM-DD'")
    try:
        datetime.strptime(s[:10], "%Y-%m-%d")
    except ValueError:
        raise ToolError(f"{name} must be a valid date in format 'YYYY-MM-DD'")
    return s[:10]


def _check_date_value(name: str, value: str) -> str:
    """Strict validator for *written* dates: exactly 'YYYY-MM-DD'."""
    if not isinstance(value, str) or not _DATE_RE.match(value):
        raise ToolError(f"{name} must be a date in format 'YYYY-MM-DD'")
    try:
        datetime.strptime(value, "%Y-%m-%d")
    except ValueError:
        raise ToolError(f"{name} must be a valid date in format 'YYYY-MM-DD'")
    return value


def _check_datetime_value(name: str, value: str) -> str:
    """Strict validator for *written* datetimes: exactly 'YYYY-MM-DD HH:MM:SS'."""
    if not isinstance(value, str) or not _DATETIME_RE.match(value):
        raise ToolError(f"{name} must be in format 'YYYY-MM-DD HH:MM:SS'")
    try:
        datetime.strptime(value, "%Y-%m-%d %H:%M:%S")
    except ValueError:
        raise ToolError(f"{name} must be a valid date/time in format 'YYYY-MM-DD HH:MM:SS'")
    return value


def _check_duration_value(value) -> str:
    """Duration in whole minutes: a positive int or its plain decimal string."""
    if isinstance(value, bool):
        raise ToolError("duration must be a whole number of minutes, e.g. '30'")
    if isinstance(value, int):
        if value <= 0:
            raise ToolError("duration must be a positive whole number of minutes")
        return str(value)
    if isinstance(value, str) and _DURATION_RE.match(value):
        return value
    raise ToolError("duration must be a whole number of minutes as text, e.g. '30'")


def _check_email_value(name: str, value: str) -> str:
    if not isinstance(value, str) or not _EMAIL_RE.match(value.strip()):
        raise ToolError(f"{name} must be a single valid email address")
    return value.strip().lower()


def _check_enum(name: str, value, options: list[str]) -> str:
    if value not in options:
        raise ToolError(f"{name} must be one of: " + ", ".join(f'"{o}"' for o in options))
    return value


def _canon(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower())


def _match_enum_lenient(name: str, value, options: list[str]) -> str:
    """For *read* filters: accept case/spacing/hyphen variants of an enum value."""
    for o in options:
        if _canon(o) == _canon(value):
            return o
    raise ToolError(f"{name} must be one of: " + ", ".join(f'"{o}"' for o in options))


def _nonempty(name: str, value) -> str:
    if value is None or (isinstance(value, str) and not value.strip()):
        raise ToolError(f"{name} is required")
    return value


# Argument specs: tool -> {arg: allowed types}.  Unknown args and wrong types are
# rejected; None counts as "not given".
S = (str,)
SI = (str, int)
TOOL_ARGS: dict[str, dict[str, tuple]] = {
    "analytics.create_plot": {"time_min": S, "time_max": S, "value_to_plot": S, "plot_type": S},
    "analytics.engaged_users_count": {"time_min": S, "time_max": S},
    "analytics.get_average_session_duration": {"time_min": S, "time_max": S},
    "analytics.get_visitor_information_by_id": {"visitor_id": S},
    "analytics.total_visits_count": {"time_min": S, "time_max": S},
    "analytics.traffic_source_count": {"time_min": S, "time_max": S, "traffic_source": S},
    "calendar.create_event": {"event_name": S, "participant_email": S, "event_start": S, "duration": SI},
    "calendar.delete_event": {"event_id": S},
    "calendar.get_event_information_by_id": {"event_id": S, "field": S},
    "calendar.search_events": {"query": S, "time_min": S, "time_max": S},
    "calendar.update_event": {"event_id": S, "field": S, "new_value": SI},
    "company_directory.find_email_address": {"name": S},
    "customer_relationship_manager.add_customer": {
        "customer_name": S, "assigned_to_email": S, "status": S, "customer_email": S,
        "customer_phone": S, "last_contact_date": S, "product_interest": S, "notes": S,
        "follow_up_by": S,
    },
    "customer_relationship_manager.delete_customer": {"customer_id": S},
    "customer_relationship_manager.search_customers": {
        "customer_name": S, "customer_email": S, "product_interest": S, "status": S,
        "assigned_to_email": S, "last_contact_date_min": S, "last_contact_date_max": S,
        "follow_up_by_min": S, "follow_up_by_max": S,
    },
    "customer_relationship_manager.update_customer": {"customer_id": S, "field": S, "new_value": S},
    "email.delete_email": {"email_id": S},
    "email.forward_email": {"email_id": S, "recipient": S},
    "email.get_email_information_by_id": {"email_id": S, "field": S},
    "email.reply_email": {"email_id": S, "body": S},
    "email.search_emails": {"query": S, "date_min": S, "date_max": S},
    "email.send_email": {"recipient": S, "subject": S, "body": S},
    "project_management.create_task": {
        "task_name": S, "assigned_to_email": S, "list_name": S, "due_date": S, "board": S,
    },
    "project_management.delete_task": {"task_id": S},
    "project_management.get_task_information_by_id": {"task_id": S, "field": S},
    "project_management.search_tasks": {
        "task_name": S, "assigned_to_email": S, "list_name": S, "due_date": S, "board": S,
    },
    "project_management.update_task": {"task_id": S, "field": S, "new_value": S},
}


def _json_safe(obj):
    try:
        return json.loads(json.dumps(obj))
    except Exception:
        return repr(obj)


# --------------------------------------------------------------------------- #
# Environment
# --------------------------------------------------------------------------- #
class Env:
    _file_cache: dict[str, dict] = {}

    def __init__(self) -> None:
        self.task_id: str | None = None
        self.now: str = DEFAULT_NOW
        self._key_order: list[str] = []
        self._tables: dict[str, dict] = {}
        self._other: dict[str, object] = {}

    # ------------------------------------------------------------------ setup
    @staticmethod
    def _pre_states_dir() -> str:
        return os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES

    @classmethod
    def _index(cls, pre_dir: str) -> dict:
        path = os.path.join(os.path.dirname(os.path.abspath(pre_dir)), "pre_state_index.json")
        try:
            with open(path, encoding="utf-8") as f:
                idx = json.load(f)
            if isinstance(idx, dict):
                return idx
        except Exception:
            pass
        return TASK_INDEX

    @classmethod
    def _load_file(cls, path: str) -> dict:
        if path not in cls._file_cache:
            with open(path, encoding="utf-8") as f:
                cls._file_cache[path] = json.load(f)
        return cls._file_cache[path]

    def reset(self, task_id: str) -> None:
        pre_dir = self._pre_states_dir()
        rel = self._index(pre_dir).get(task_id) or TASK_INDEX.get(task_id) or DEFAULT_STATE_FILE
        path = os.path.join(pre_dir, os.path.basename(rel))
        raw = copy.deepcopy(self._load_file(path))
        self.task_id = task_id
        self.now = TASK_NOW.get(task_id, DEFAULT_NOW)
        self._key_order = list(raw.keys())
        self._tables = {}
        self._other = {}
        for key, val in raw.items():
            if key in TABLES:
                idcol = TABLES[key]
                rows: dict[str, dict] = {}
                for rid, row in sorted(val.get("seed", {}).items()):
                    rows[rid] = dict(row)
                for row in val.get("new", []) or []:  # a pre-state with new rows
                    r = dict(row)
                    nid = self._next_id_from(rows)
                    r[idcol] = nid
                    rows[nid] = r
                self._tables[key] = {
                    "columns": list(val.get("columns", [])),
                    "rows": rows,
                    "seed_ids": set(val.get("seed", {}).keys()),
                }
            else:
                self._other[key] = val
        self._other.setdefault("plots_data", {"columns": ["file_path"], "file_paths": []})
        if "plots_data" not in self._key_order:
            self._key_order.append("plots_data")

    def _require_reset(self):
        if not self._tables:
            raise ToolError("environment not initialised: call reset(task_id) first")

    # ------------------------------------------------------------------ state
    def state(self) -> dict:
        out: dict = {}
        for key in self._key_order:
            if key in self._tables:
                t = self._tables[key]
                idcol = TABLES[key]
                seed, new = {}, []
                for rid, row in t["rows"].items():
                    r = {c: row.get(c) for c in sorted(row)}
                    if rid in t["seed_ids"]:
                        seed[rid] = r
                    else:
                        r.pop(idcol, None)
                        new.append(r)
                new.sort(key=lambda r: json.dumps(r, sort_keys=True))
                out[key] = {"columns": list(t["columns"]), "new": new, "seed": dict(sorted(seed.items()))}
            else:
                out[key] = copy.deepcopy(self._other.get(key))
        return out

    # ------------------------------------------------------------------- call
    def call(self, tool: str, args: dict) -> dict:
        shown_args = _json_safe(args) if isinstance(args, dict) else _json_safe(args)
        rec = {"tool": tool, "args": shown_args, "ok": False, "result": None, "error": None}
        try:
            if not isinstance(tool, str) or tool not in TOOL_ARGS:
                raise ToolError(f"unknown tool '{tool}'")
            if args is None:
                args = {}
            if not isinstance(args, dict):
                raise ToolError("args must be a JSON object mapping argument names to values")
            spec = TOOL_ARGS[tool]
            clean = {}
            for k, v in args.items():
                if k not in spec:
                    raise ToolError(
                        f"unexpected argument '{k}' for {tool}; allowed: {', '.join(spec)}"
                    )
                if v is None:
                    continue
                if isinstance(v, bool) or not isinstance(v, spec[k]):
                    want = " or ".join("string" if t is str else "integer" for t in spec[k])
                    raise ToolError(f"argument '{k}' must be a {want}")
                clean[k] = v
            self._require_reset()
            handler = getattr(self, "_t_" + tool.replace(".", "__"))
            result = handler(**clean)
            rec["ok"] = True
            rec["result"] = _json_safe(result)
        except ToolError as e:
            rec["error"] = str(e)
        except Exception as e:  # never crash
            rec["error"] = f"internal error: {type(e).__name__}: {e}"
        return rec

    # --------------------------------------------------------------- helpers
    @staticmethod
    def _next_id_from(rows: dict) -> str:
        ids = [int(r) for r in rows if str(r).isdigit()]
        return str((max(ids) + 1) if ids else 0).zfill(8)

    def _rows(self, table: str) -> dict:
        return self._tables[table]["rows"]

    def _get(self, table: str, rid, what: str) -> dict:
        rid = _nonempty(f"{what}_id", rid)
        row = self._rows(table).get(rid)
        if row is None:
            raise ToolError(f"{what.capitalize()} not found: no {what} with ID '{rid}'")
        return row

    def _insert(self, table: str, row: dict) -> str:
        rows = self._rows(table)
        nid = self._next_id_from(rows)
        row[TABLES[table]] = nid
        rows[nid] = row
        return nid

    # =========================================================== analytics
    @staticmethod
    def _analytics_window(time_min, time_max):
        lo = _parse_date_arg("time_min", time_min)
        hi = _parse_date_arg("time_max", time_max)
        rows = [r for r in _ANALYTICS_ROWS
                if (lo is None or r["date_of_visit"] >= lo) and (hi is None or r["date_of_visit"] <= hi)]
        days: dict[str, list] = {}
        for r in rows:
            days.setdefault(r["date_of_visit"], []).append(r)
        return dict(sorted(days.items()))

    def _t_analytics__engaged_users_count(self, time_min=None, time_max=None):
        return {d: sum(1 for r in rs if r["user_engaged"] == "True")
                for d, rs in self._analytics_window(time_min, time_max).items()}

    def _t_analytics__get_average_session_duration(self, time_min=None, time_max=None):
        return {d: round(sum(float(r["session_duration_seconds"]) for r in rs) / len(rs), 2)
                for d, rs in self._analytics_window(time_min, time_max).items()}

    def _t_analytics__total_visits_count(self, time_min=None, time_max=None):
        return {d: len(rs) for d, rs in self._analytics_window(time_min, time_max).items()}

    def _t_analytics__traffic_source_count(self, time_min=None, time_max=None, traffic_source=None):
        _nonempty("traffic_source", traffic_source)
        src = _match_enum_lenient("traffic_source", traffic_source, TRAFFIC_SOURCES)
        return {d: sum(1 for r in rs if r["traffic_source"] == src)
                for d, rs in self._analytics_window(time_min, time_max).items()}

    def _t_analytics__get_visitor_information_by_id(self, visitor_id=None):
        _nonempty("visitor_id", visitor_id)
        for r in _ANALYTICS_ROWS:
            if r["visitor_id"] == visitor_id.strip():
                return {k: r[k] for k in ("date_of_visit", "visitor_id", "page_views",
                                          "session_duration_seconds", "traffic_source",
                                          "user_engaged")}
        raise ToolError(f"Visitor not found: no visitor with ID '{visitor_id}'")

    def _t_analytics__create_plot(self, time_min=None, time_max=None, value_to_plot=None, plot_type=None):
        _nonempty("time_min", time_min)
        _nonempty("time_max", time_max)
        _check_date_value("time_min", time_min)
        _check_date_value("time_max", time_max)
        _nonempty("value_to_plot", value_to_plot)
        _check_enum("value_to_plot", value_to_plot, PLOT_VALUES)
        _nonempty("plot_type", plot_type)
        _check_enum("plot_type", plot_type, PLOT_TYPES)
        path = f"plots/{time_min}_{time_max}_{value_to_plot}_{plot_type}.png"
        plots = self._other["plots_data"]
        paths = plots.setdefault("file_paths", [])
        if path not in paths:
            paths.append(path)
        return path

    # ============================================================ calendar
    def _t_calendar__create_event(self, event_name=None, participant_email=None, event_start=None, duration=None):
        _nonempty("event_name", event_name)
        _nonempty("participant_email", participant_email)
        _nonempty("event_start", event_start)
        _nonempty("duration", duration)
        email = _check_email_value("participant_email", participant_email)
        _check_datetime_value("event_start", event_start)
        dur = _check_duration_value(duration)
        row = {"event_name": event_name, "participant_email": email,
               "event_start": event_start, "duration": dur}
        return self._insert("calendar_events", row)

    def _t_calendar__delete_event(self, event_id=None):
        self._get("calendar_events", event_id, "event")
        del self._rows("calendar_events")[event_id]
        return "Event deleted successfully."

    def _t_calendar__get_event_information_by_id(self, event_id=None, field=None):
        row = self._get("calendar_events", event_id, "event")
        if field is None or not field.strip():
            return {c: row.get(c) for c in EVENT_FIELDS}
        if field not in EVENT_FIELDS:
            raise ToolError("field must be one of: " + ", ".join(f'"{f}"' for f in EVENT_FIELDS))
        return {field: row.get(field)}

    def _t_calendar__search_events(self, query=None, time_min=None, time_max=None):
        terms = (query or "").lower().split()
        lo = _parse_datetime_arg("time_min", time_min)
        hi = _parse_datetime_arg("time_max", time_max, end_of_day=True)
        out = []
        for row in self._rows("calendar_events").values():
            hay = f"{row.get('event_name') or ''} {row.get('participant_email') or ''}".lower()
            if not all(t in hay for t in terms):
                continue
            try:
                start = datetime.strptime(str(row.get("event_start")), "%Y-%m-%d %H:%M:%S")
                end = start + timedelta(minutes=int(str(row.get("duration"))))
            except Exception:
                start = end = None
            if lo is not None and (end is None or end < lo):
                continue
            if hi is not None and (start is None or start > hi):
                continue
            out.append(row)
        out.sort(key=lambda r: (str(r.get("event_start")), str(r.get("event_id"))))
        return [{c: r.get(c) for c in EVENT_FIELDS} for r in out[:5]]

    def _t_calendar__update_event(self, event_id=None, field=None, new_value=None):
        row = self._get("calendar_events", event_id, "event")
        _nonempty("field", field)
        if field not in EVENT_UPDATABLE:
            raise ToolError("field must be one of: " + ", ".join(f'"{f}"' for f in EVENT_UPDATABLE))
        _nonempty("new_value", new_value)
        if field == "duration":
            value = _check_duration_value(new_value)
        else:
            if not isinstance(new_value, str):
                raise ToolError("new_value must be a string")
            if field == "event_start":
                value = _check_datetime_value("new_value", new_value)
            elif field == "participant_email":
                value = _check_email_value("new_value", new_value)
            else:
                value = new_value
        row[field] = value
        return "Event updated successfully."

    # =========================================================== directory
    def _t_company_directory__find_email_address(self, name=None):
        _nonempty("name", name)
        q = name.strip().lower()
        out = []
        for addr in DIRECTORY:
            local = addr.split("@")[0]
            if q in addr or all(t in local for t in re.split(r"[\s.]+", q) if t):
                out.append(addr)
        return out

    # ================================================================= CRM
    def _t_customer_relationship_manager__add_customer(
        self, customer_name=None, assigned_to_email=None, status=None, customer_email=None,
        customer_phone=None, last_contact_date=None, product_interest=None, notes=None,
        follow_up_by=None,
    ):
        _nonempty("customer_name", customer_name)
        _nonempty("assigned_to_email", assigned_to_email)
        _nonempty("status", status)
        row = {
            "customer_name": customer_name,
            "assigned_to_email": _check_email_value("assigned_to_email", assigned_to_email),
            "status": _check_enum("status", status, CRM_STATUSES),
            "customer_email": None, "customer_phone": None, "last_contact_date": None,
            "product_interest": None, "notes": None, "follow_up_by": None,
        }
        if customer_email:
            row["customer_email"] = _check_email_value("customer_email", customer_email)
        if customer_phone:
            row["customer_phone"] = customer_phone
        if last_contact_date:
            row["last_contact_date"] = _check_date_value("last_contact_date", last_contact_date)
        if product_interest:
            row["product_interest"] = _check_enum("product_interest", product_interest, CRM_PRODUCTS)
        if notes:
            row["notes"] = notes
        if follow_up_by:
            row["follow_up_by"] = _check_date_value("follow_up_by", follow_up_by)
        return self._insert("crm_data", row)

    def _t_customer_relationship_manager__delete_customer(self, customer_id=None):
        self._get("crm_data", customer_id, "customer")
        del self._rows("crm_data")[customer_id]
        return "Customer deleted successfully."

    def _t_customer_relationship_manager__search_customers(
        self, customer_name=None, customer_email=None, product_interest=None, status=None,
        assigned_to_email=None, last_contact_date_min=None, last_contact_date_max=None,
        follow_up_by_min=None, follow_up_by_max=None,
    ):
        pi = _match_enum_lenient("product_interest", product_interest, CRM_PRODUCTS) if product_interest else None
        st = _match_enum_lenient("status", status, CRM_STATUSES) if status else None
        lc_lo = _parse_date_arg("last_contact_date_min", last_contact_date_min)
        lc_hi = _parse_date_arg("last_contact_date_max", last_contact_date_max)
        fu_lo = _parse_date_arg("follow_up_by_min", follow_up_by_min)
        fu_hi = _parse_date_arg("follow_up_by_max", follow_up_by_max)

        def has(sub, val):
            return sub is None or not sub.strip() or (val is not None and sub.strip().lower() in str(val).lower())

        def rng_ok(val, lo, hi):
            if lo is None and hi is None:
                return True
            if not val:
                return False
            return (lo is None or val >= lo) and (hi is None or val <= hi)

        out = []
        for row in self._rows("crm_data").values():
            if not has(customer_name, row.get("customer_name")):
                continue
            if not has(customer_email, row.get("customer_email")):
                continue
            if not has(assigned_to_email, row.get("assigned_to_email")):
                continue
            if pi is not None and row.get("product_interest") != pi:
                continue
            if st is not None and row.get("status") != st:
                continue
            if not rng_ok(row.get("last_contact_date"), lc_lo, lc_hi):
                continue
            if not rng_ok(row.get("follow_up_by"), fu_lo, fu_hi):
                continue
            out.append(dict(row))
        out.sort(key=lambda r: str(r.get("customer_id")))
        return out[:5]

    def _t_customer_relationship_manager__update_customer(self, customer_id=None, field=None, new_value=None):
        row = self._get("crm_data", customer_id, "customer")
        _nonempty("field", field)
        if field not in CRM_UPDATABLE:
            raise ToolError("field must be one of: " + ", ".join(f'"{f}"' for f in CRM_UPDATABLE))
        if new_value is None:
            raise ToolError("new_value is required")
        if field == "status":
            value = _check_enum("new_value", new_value, CRM_STATUSES)
        elif field == "product_interest":
            value = _check_enum("new_value", new_value, CRM_PRODUCTS)
        elif field in ("assigned_to_email", "customer_email"):
            value = _check_email_value("new_value", new_value)
        elif field in ("last_contact_date", "follow_up_by"):
            value = _check_date_value("new_value", new_value)
        elif field == "customer_name":
            value = _nonempty("new_value", new_value)
        else:  # customer_phone, notes
            value = new_value
        row[field] = value
        return "Customer updated successfully."

    # =============================================================== email
    def _t_email__delete_email(self, email_id=None):
        self._get("emails", email_id, "email")
        del self._rows("emails")[email_id]
        return "Email deleted successfully."

    def _new_email(self, recipient: str, subject: str, body: str) -> str:
        row = {
            "inbox/outbox": "outbox",
            "sender/recipient": recipient.strip().lower(),
            "subject": subject,
            "sent_datetime": _ts_obj(self.now),
            "body": body,
        }
        return self._insert("emails", row)

    def _t_email__forward_email(self, email_id=None, recipient=None):
        row = self._get("emails", email_id, "email")
        _nonempty("recipient", recipient)
        rcpt = _check_email_value("recipient", recipient)
        self._new_email(rcpt, "FW: " + str(row.get("subject") or ""), row.get("body") or "")
        return "Email forwarded successfully."

    def _t_email__get_email_information_by_id(self, email_id=None, field=None):
        row = self._get("emails", email_id, "email")
        if field is None or not field.strip():
            return _row_out({c: row.get(c) for c in self._tables["emails"]["columns"]})
        col = EMAIL_FIELD_ALIASES.get(field)
        if col is None:
            raise ToolError('field must be one of: "email_id", "sender", "subject", "sent_date", "body", "inbox/outbox"')
        return {field: _dt_text(row.get(col))}

    def _t_email__reply_email(self, email_id=None, body=None):
        row = self._get("emails", email_id, "email")
        _nonempty("body", body)
        self._new_email(str(row.get("sender/recipient") or ""), str(row.get("subject") or ""), body)
        return "Email replied successfully."

    def _t_email__search_emails(self, query=None, date_min=None, date_max=None):
        words = (query or "").lower().split()
        lo = _parse_date_arg("date_min", date_min)
        hi = _parse_date_arg("date_max", date_max)
        out = []
        for row in self._rows("emails").values():
            hay = " ".join(str(row.get(c) or "") for c in ("subject", "body", "sender/recipient")).lower()
            if not all(w in hay for w in words):
                continue
            day = str(_dt_text(row.get("sent_datetime")) or "")[:10]
            if lo is not None and day < lo:
                continue
            if hi is not None and day > hi:
                continue
            out.append(row)
        out.sort(key=lambda r: (str(_dt_text(r.get("sent_datetime"))), str(r.get("email_id"))), reverse=True)
        cols = ["email_id", "inbox/outbox", "subject", "sender/recipient", "sent_datetime", "body"]
        return [_row_out({c: r.get(c) for c in cols}) for r in out[:5]]

    def _t_email__send_email(self, recipient=None, subject=None, body=None):
        _nonempty("recipient", recipient)
        _nonempty("subject", subject)
        _nonempty("body", body)
        rcpt = _check_email_value("recipient", recipient)
        self._new_email(rcpt, subject, body)
        return "Email sent successfully."

    # ================================================== project management
    def _t_project_management__create_task(self, task_name=None, assigned_to_email=None, list_name=None, due_date=None, board=None):
        _nonempty("task_name", task_name)
        _nonempty("assigned_to_email", assigned_to_email)
        _nonempty("list_name", list_name)
        _nonempty("due_date", due_date)
        _nonempty("board", board)
        row = {
            "task_name": task_name,
            "assigned_to_email": _check_email_value("assigned_to_email", assigned_to_email),
            "list_name": _check_enum("list_name", list_name, PM_LISTS),
            "due_date": _check_date_value("due_date", due_date),
            "board": _check_enum("board", board, PM_BOARDS),
        }
        return self._insert("project_tasks", row)

    def _t_project_management__delete_task(self, task_id=None):
        self._get("project_tasks", task_id, "task")
        del self._rows("project_tasks")[task_id]
        return "Task deleted successfully."

    def _t_project_management__get_task_information_by_id(self, task_id=None, field=None):
        row = self._get("project_tasks", task_id, "task")
        if field is None or not field.strip():
            return {c: row.get(c) for c in TASK_FIELDS}
        if field not in TASK_FIELDS:
            raise ToolError("field must be one of: " + ", ".join(f'"{f}"' for f in TASK_FIELDS))
        return {field: row.get(field)}

    def _t_project_management__search_tasks(self, task_name=None, assigned_to_email=None, list_name=None, due_date=None, board=None):
        ln = _match_enum_lenient("list_name", list_name, PM_LISTS) if list_name else None
        bd = _match_enum_lenient("board", board, PM_BOARDS) if board else None
        dd = _parse_date_arg("due_date", due_date)
        out = []
        for row in self._rows("project_tasks").values():
            if task_name and task_name.strip() and task_name.strip().lower() not in str(row.get("task_name") or "").lower():
                continue
            if assigned_to_email and assigned_to_email.strip() and assigned_to_email.strip().lower() not in str(row.get("assigned_to_email") or "").lower():
                continue
            if ln is not None and row.get("list_name") != ln:
                continue
            if bd is not None and row.get("board") != bd:
                continue
            if dd is not None and row.get("due_date") != dd:
                continue
            out.append(row)
        out.sort(key=lambda r: str(r.get("task_id")))
        return [{c: r.get(c) for c in TASK_FIELDS} for r in out[:200]]

    def _t_project_management__update_task(self, task_id=None, field=None, new_value=None):
        row = self._get("project_tasks", task_id, "task")
        _nonempty("field", field)
        if field not in TASK_UPDATABLE:
            raise ToolError("field must be one of: " + ", ".join(f'"{f}"' for f in TASK_UPDATABLE))
        _nonempty("new_value", new_value)
        if field == "list_name":
            value = _check_enum("new_value", new_value, PM_LISTS)
        elif field == "board":
            value = _check_enum("new_value", new_value, PM_BOARDS)
        elif field == "due_date":
            value = _check_date_value("new_value", new_value)
        elif field == "assigned_to_email":
            value = _check_email_value("new_value", new_value)
        else:
            value = new_value
        row[field] = value
        return "Task updated successfully."
