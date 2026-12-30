"""Simulated workplace environment (email, calendar, CRM, analytics, project management).

Usage:
    env = Env()
    env.reset("calendar/001")
    out = env.call("calendar.search_events", {"query": "yuki"})
    snapshot = env.state()

Python 3.12 standard library only, deterministic ("now" is fixed at the task's
stated time, 2023-11-30 00:00:00; no wall-clock access).
"""

from __future__ import annotations

import copy
import json
import os
import random
import re
from datetime import date, datetime, timedelta

# --------------------------------------------------------------------------------------
# Constants
# --------------------------------------------------------------------------------------

DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)

NOW = "2023-11-30 00:00:00"  # the date/time every task statement gives the agent

# task id -> pre-state file (relative to the spec directory), copied from pre_state_index.json
TASK_INDEX = {
    tid: "pre_states/state_000.json"
    for tid in [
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
}

# The company directory (20 rows; only its size/hash is in the pre-state, the addresses
# are exactly the 20 employees appearing throughout the seeded data).
DIRECTORY = [
    "aisha.chen@atlas.com", "akira.sato@atlas.com", "amir.ali@atlas.com",
    "anaya.patel@atlas.com", "carlos.rodriguez@atlas.com", "chenwei.zhang@atlas.com",
    "dmitri.ivanov@atlas.com", "fatima.khan@atlas.com", "jinsoo.kim@atlas.com",
    "kofi.mensah@atlas.com", "leila.azizi@atlas.com", "lena.schmidt@atlas.com",
    "luis.ortiz@atlas.com", "nadia.moreau@atlas.com", "nia.johnson@atlas.com",
    "olga.petrova@atlas.com", "raj.patel@atlas.com", "santiago.martinez@atlas.com",
    "sofia.santos@atlas.com", "yuki.tanaka@atlas.com",
]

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

# table name in state -> id column
TABLE_IDS = {
    "calendar_events": "event_id",
    "emails": "email_id",
    "crm_data": "customer_id",
    "project_tasks": "task_id",
}

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_DATETIME_RE = re.compile(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$")
_EMAIL_RE = re.compile(r"^[^@\s,;<>]+@[^@\s,;<>]+\.[^@\s,;<>]+$")


# --------------------------------------------------------------------------------------
# Analytics data
# --------------------------------------------------------------------------------------
# The pre-state only carries {"rows": 1000, "sha256": ...} for the read-only analytics
# table. We synthesise a deterministic 1000-row table with the documented columns, one
# or more visits on every day from 2023-09-01 to 2023-11-29 and nothing after, whose
# daily aggregates make every analytics condition in the task set true (see DECISIONS.md).

ANALYTICS_SEED = 7
ANALYTICS_FIRST_DAY = date(2023, 9, 1)
ANALYTICS_LAST_DAY = date(2023, 11, 29)


def _build_analytics(seed: int = ANALYTICS_SEED) -> list[dict]:
    rng = random.Random(seed)
    ndays = (ANALYTICS_LAST_DAY - ANALYTICS_FIRST_DAY).days + 1  # 90
    days = [ANALYTICS_FIRST_DAY + timedelta(days=i) for i in range(ndays)]
    visit_days = list(days) + [rng.choice(days) for _ in range(1000 - ndays)]
    visit_days.sort()
    rows = []
    for i, d in enumerate(visit_days):
        duration = rng.uniform(4.0, 60.0)
        rows.append(
            {
                "date_of_visit": d.isoformat(),
                "visitor_id": f"{i:03d}",
                "page_views": str(rng.randint(1, 12)),
                "session_duration_seconds": f"{duration:.1f}",
                "traffic_source": rng.choice(TRAFFIC_SOURCES),
                "user_engaged": "True" if rng.random() < 0.25 else "False",
            }
        )
    return rows


ANALYTICS_ROWS = _build_analytics()


# --------------------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------------------


class ToolError(Exception):
    """Raised inside a tool implementation; becomes ok=False with this message."""


def _ts_value(v):
    """Render a stored cell for tool output (Timestamp wrapper -> plain string)."""
    if isinstance(v, dict) and v.get("$type") == "Timestamp":
        return v.get("value")
    return v


def _ts_str(v) -> str:
    v = _ts_value(v)
    return v if isinstance(v, str) else ""


def _public(row: dict) -> dict:
    return {k: _ts_value(v) for k, v in row.items()}


def _jsonable(x):
    try:
        return json.loads(json.dumps(x))
    except Exception:
        return repr(x)


def _parse_dt(s: str, *, end_of_day: bool = False) -> datetime:
    """Lenient parser for read filters: 'YYYY-MM-DD HH:MM:SS', 'YYYY-MM-DDTHH:MM:SS',
    'YYYY-MM-DD HH:MM' or 'YYYY-MM-DD' (start or end of that day)."""
    s = s.strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M"):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            pass
    try:
        d = datetime.strptime(s, "%Y-%m-%d")
    except ValueError:
        raise ToolError(f"invalid date/time '{s}'; expected format YYYY-MM-DD HH:MM:SS")
    return d.replace(hour=23, minute=59, second=59) if end_of_day else d


def _check_date(s: str, name: str) -> str:
    if not _DATE_RE.match(s):
        raise ToolError(f"{name} must use the format YYYY-MM-DD, got '{s}'")
    try:
        datetime.strptime(s, "%Y-%m-%d")
    except ValueError:
        raise ToolError(f"{name} is not a valid date: '{s}'")
    return s


def _check_datetime(s: str, name: str) -> str:
    if not _DATETIME_RE.match(s):
        raise ToolError(f"{name} must use the format YYYY-MM-DD HH:MM:SS, got '{s}'")
    try:
        datetime.strptime(s, "%Y-%m-%d %H:%M:%S")
    except ValueError:
        raise ToolError(f"{name} is not a valid date/time: '{s}'")
    return s


def _check_email(s: str, name: str) -> str:
    s = s.strip().lower()
    if not _EMAIL_RE.match(s):
        raise ToolError(f"{name} must be a single valid email address, got '{s}'")
    return s


def _check_employee(s: str, name: str) -> str:
    s = _check_email(s, name)
    if s not in DIRECTORY:
        raise ToolError(
            f"{name} '{s}' is not in the company directory; use "
            "company_directory.find_email_address to look up addresses"
        )
    return s


def _check_duration(v, name: str = "duration") -> str:
    if isinstance(v, int) and not isinstance(v, bool):
        if v <= 0:
            raise ToolError(f"{name} must be a positive whole number of minutes")
        return str(v)
    if isinstance(v, str) and re.fullmatch(r"[0-9]+", v) and int(v) > 0:
        return v
    raise ToolError(f"{name} must be a positive whole number of minutes such as \"30\", got {v!r}")


def _norm_id(v) -> str:
    """IDs are 8-digit strings; accept ints and shorter digit strings."""
    if isinstance(v, int) and not isinstance(v, bool):
        v = str(v)
    v = v.strip()
    if v.isdigit() and len(v) < 8:
        v = v.zfill(8)
    return v


def _canon(value: str, allowed: list[str], name: str, *, lenient: bool) -> str:
    """Exact canonical value for writes; case/hyphen-insensitive mapping for reads."""
    if value in allowed:
        return value
    if lenient:
        key = re.sub(r"[\s\-_]+", " ", value.strip().lower())
        for a in allowed:
            if a.lower() == key:
                return a
    raise ToolError(f"{name} must be one of {allowed} (exact spelling), got '{value}'")


# --------------------------------------------------------------------------------------
# Tool argument specs: name -> {arg: (kind, required)}
#   kind: "str" (string), "id" (string or int), "dur" (string or int)
# --------------------------------------------------------------------------------------

SPECS: dict[str, dict[str, tuple[str, bool]]] = {
    "analytics.create_plot": {
        "time_min": ("str", True), "time_max": ("str", True),
        "value_to_plot": ("str", True), "plot_type": ("str", True),
    },
    "analytics.engaged_users_count": {"time_min": ("str", False), "time_max": ("str", False)},
    "analytics.get_average_session_duration": {"time_min": ("str", False), "time_max": ("str", False)},
    "analytics.get_visitor_information_by_id": {"visitor_id": ("id3", True)},
    "analytics.total_visits_count": {"time_min": ("str", False), "time_max": ("str", False)},
    "analytics.traffic_source_count": {
        "time_min": ("str", False), "time_max": ("str", False), "traffic_source": ("str", True),
    },
    "calendar.create_event": {
        "event_name": ("str", True), "participant_email": ("str", True),
        "event_start": ("str", True), "duration": ("dur", True),
    },
    "calendar.delete_event": {"event_id": ("id", True)},
    "calendar.get_event_information_by_id": {"event_id": ("id", True), "field": ("str", False)},
    "calendar.search_events": {"query": ("str", False), "time_min": ("str", False), "time_max": ("str", False)},
    "calendar.update_event": {"event_id": ("id", True), "field": ("str", True), "new_value": ("dur", True)},
    "company_directory.find_email_address": {"name": ("str", True)},
    "customer_relationship_manager.add_customer": {
        "customer_name": ("str", True), "assigned_to_email": ("str", True), "status": ("str", True),
        "customer_email": ("str", False), "customer_phone": ("str", False),
        "last_contact_date": ("str", False), "product_interest": ("str", False),
        "notes": ("str", False), "follow_up_by": ("str", False),
    },
    "customer_relationship_manager.delete_customer": {"customer_id": ("id", True)},
    "customer_relationship_manager.search_customers": {
        "customer_name": ("str", False), "customer_email": ("str", False),
        "product_interest": ("str", False), "status": ("str", False),
        "assigned_to_email": ("str", False),
        "last_contact_date_min": ("str", False), "last_contact_date_max": ("str", False),
        "follow_up_by_min": ("str", False), "follow_up_by_max": ("str", False),
    },
    "customer_relationship_manager.update_customer": {
        "customer_id": ("id", True), "field": ("str", True), "new_value": ("str", True),
    },
    "email.delete_email": {"email_id": ("id", True)},
    "email.forward_email": {"email_id": ("id", True), "recipient": ("str", True)},
    "email.get_email_information_by_id": {"email_id": ("id", True), "field": ("str", False)},
    "email.reply_email": {"email_id": ("id", True), "body": ("str", True)},
    "email.search_emails": {"query": ("str", False), "date_min": ("str", False), "date_max": ("str", False)},
    "email.send_email": {"recipient": ("str", True), "subject": ("str", True), "body": ("str", True)},
    "project_management.create_task": {
        "task_name": ("str", True), "assigned_to_email": ("str", True), "list_name": ("str", True),
        "due_date": ("str", True), "board": ("str", True),
    },
    "project_management.delete_task": {"task_id": ("id", True)},
    "project_management.get_task_information_by_id": {"task_id": ("id", True), "field": ("str", False)},
    "project_management.search_tasks": {
        "task_name": ("str", False), "assigned_to_email": ("str", False), "list_name": ("str", False),
        "due_date": ("str", False), "board": ("str", False),
    },
    "project_management.update_task": {
        "task_id": ("id", True), "field": ("str", True), "new_value": ("str", True),
    },
}


def _validate(tool: str, args) -> dict:
    spec = SPECS[tool]
    if args is None:
        args = {}
    if not isinstance(args, dict):
        raise ToolError("arguments must be a JSON object mapping argument names to values")
    clean: dict = {}
    for k, v in args.items():
        if k not in spec:
            raise ToolError(
                f"unexpected argument '{k}' for {tool}; allowed arguments: {sorted(spec)}"
            )
        kind, _req = spec[k]
        if v is None:
            continue  # treated as not provided
        if isinstance(v, bool):
            raise ToolError(f"argument '{k}' must be a string")
        if kind == "str":
            if not isinstance(v, str):
                raise ToolError(f"argument '{k}' must be a string")
        elif kind in ("id", "id3"):
            if isinstance(v, int):
                v = str(v).zfill(8 if kind == "id" else 3)
            elif not isinstance(v, str):
                raise ToolError(f"argument '{k}' must be a string ID")
            elif kind == "id":
                v = _norm_id(v)
            else:
                v = v.strip()
        elif kind == "dur":
            if isinstance(v, int):
                pass
            elif not isinstance(v, str):
                raise ToolError(f"argument '{k}' must be a string")
        if isinstance(v, str) and v.strip() == "":
            continue  # empty strings count as not provided
        clean[k] = v
    for k, (_kind, req) in spec.items():
        if req and k not in clean:
            raise ToolError(f"missing required argument '{k}' for {tool}")
    return clean


# --------------------------------------------------------------------------------------
# Environment
# --------------------------------------------------------------------------------------


class Env:
    def __init__(self, pre_states_dir: str | None = None):
        self._dir = pre_states_dir or os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES
        self._index = self._load_index()
        self._task_id: str | None = None
        self._raw: dict | None = None
        self._tables: dict[str, dict[str, dict]] = {}
        self._columns: dict[str, list] = {}
        self._seed_ids: dict[str, set] = {}
        self._plots: list[str] = []
        self._extra: dict = {}

    # ---------------------------------------------------------------- loading
    def _load_index(self) -> dict:
        path = os.path.join(os.path.dirname(os.path.abspath(self._dir)), "pre_state_index.json")
        try:
            with open(path, encoding="utf-8") as f:
                idx = json.load(f)
            if isinstance(idx, dict) and idx:
                return idx
        except Exception:
            pass
        return dict(TASK_INDEX)

    def _state_path(self, task_id: str) -> str:
        rel = self._index.get(task_id)
        if rel is None:
            raise KeyError(f"unknown task id {task_id!r}")
        base = os.path.basename(rel)
        cand = os.path.join(self._dir, base)
        if os.path.exists(cand):
            return cand
        return os.path.join(os.path.dirname(os.path.abspath(self._dir)), rel)

    def reset(self, task_id: str) -> None:
        path = self._state_path(task_id)
        with open(path, encoding="utf-8") as f:
            raw = json.load(f)
        self._task_id = task_id
        self._raw = raw
        self._tables, self._columns, self._seed_ids = {}, {}, {}
        for name, idcol in TABLE_IDS.items():
            block = raw.get(name, {})
            self._columns[name] = list(block.get("columns", []))
            rows: dict[str, dict] = {}
            for rid, row in sorted((block.get("seed") or {}).items()):
                r = copy.deepcopy(row)
                r[idcol] = rid
                rows[rid] = r
            self._seed_ids[name] = set(rows)
            self._tables[name] = rows
            for row in block.get("new") or []:  # normally empty in pre-states
                r = copy.deepcopy(row)
                nid = self._next_id(name)
                r[idcol] = nid
                rows[nid] = r
        plots = raw.get("plots_data", {})
        self._plots = list(plots.get("file_paths", []))
        self._extra = {
            k: copy.deepcopy(v)
            for k, v in raw.items()
            if k not in TABLE_IDS and k != "plots_data"
        }

    # ---------------------------------------------------------------- state
    def state(self) -> dict:
        if self._raw is None:
            return {}
        out: dict = {}
        for name, idcol in TABLE_IDS.items():
            seed, new = {}, []
            for rid, row in self._tables[name].items():
                if rid in self._seed_ids[name]:
                    seed[rid] = copy.deepcopy(row)
                else:
                    r = copy.deepcopy(row)
                    r.pop(idcol, None)
                    new.append(r)
            new.sort(key=lambda r: json.dumps(r, sort_keys=True))
            out[name] = {
                "columns": list(self._columns[name]),
                "seed": dict(sorted(seed.items())),
                "new": new,
            }
        plots_cols = (self._raw.get("plots_data") or {}).get("columns", ["file_path"])
        out["plots_data"] = {"columns": list(plots_cols), "file_paths": list(self._plots)}
        for k, v in self._extra.items():
            out[k] = copy.deepcopy(v)
        return dict(sorted(out.items()))

    # ---------------------------------------------------------------- dispatch
    def call(self, tool: str, args: dict) -> dict:
        echo = _jsonable(args if args is not None else {})
        out = {"tool": tool if isinstance(tool, str) else repr(tool), "args": echo,
               "ok": False, "result": None, "error": None}
        try:
            if not isinstance(tool, str) or tool not in SPECS:
                out["error"] = f"unknown tool '{tool}'"
                return out
            if self._raw is None:
                out["error"] = "environment not reset: call reset(task_id) first"
                return out
            clean = _validate(tool, args)
            fn = getattr(self, "_t_" + tool.replace(".", "__"))
            result = fn(**clean)
            out["ok"] = True
            out["result"] = _jsonable(result)
        except ToolError as e:
            out["error"] = str(e)
        except Exception as e:  # never crash
            out["error"] = f"internal error: {type(e).__name__}: {e}"
        return out

    # ---------------------------------------------------------------- utils
    def _next_id(self, table: str) -> str:
        ids = [int(i) for i in self._tables[table] if str(i).isdigit()]
        return str((max(ids) + 1) if ids else 0).zfill(8)

    def _get(self, table: str, rid: str, what: str) -> dict:
        row = self._tables[table].get(rid)
        if row is None:
            raise ToolError(f"{what} not found: no {what.lower()} with ID '{rid}'")
        return row

    # ================================================================ analytics
    def _a_rows(self, time_min, time_max):
        lo = _check_date(time_min.strip(), "time_min") if time_min else None
        hi = _check_date(time_max.strip(), "time_max") if time_max else None
        return [
            r for r in ANALYTICS_ROWS
            if (lo is None or r["date_of_visit"] >= lo) and (hi is None or r["date_of_visit"] <= hi)
        ]

    @staticmethod
    def _by_day(rows, fn):
        days: dict[str, list] = {}
        for r in rows:
            days.setdefault(r["date_of_visit"], []).append(r)
        return {d: fn(rs) for d, rs in sorted(days.items())}

    def _t_analytics__engaged_users_count(self, time_min=None, time_max=None):
        rows = self._a_rows(time_min, time_max)
        return self._by_day(rows, lambda rs: sum(r["user_engaged"] == "True" for r in rs))

    def _t_analytics__get_average_session_duration(self, time_min=None, time_max=None):
        rows = self._a_rows(time_min, time_max)
        return self._by_day(
            rows,
            lambda rs: round(sum(float(r["session_duration_seconds"]) for r in rs) / len(rs), 2),
        )

    def _t_analytics__total_visits_count(self, time_min=None, time_max=None):
        rows = self._a_rows(time_min, time_max)
        return self._by_day(rows, len)

    def _t_analytics__traffic_source_count(self, traffic_source, time_min=None, time_max=None):
        src = _canon(traffic_source, TRAFFIC_SOURCES, "traffic_source", lenient=True)
        rows = self._a_rows(time_min, time_max)
        return self._by_day(rows, lambda rs: sum(r["traffic_source"] == src for r in rs))

    def _t_analytics__get_visitor_information_by_id(self, visitor_id):
        for r in ANALYTICS_ROWS:
            if r["visitor_id"] == visitor_id:
                return dict(r)
        raise ToolError(f"Visitor not found: no visitor with ID '{visitor_id}'")

    def _t_analytics__create_plot(self, time_min, time_max, value_to_plot, plot_type):
        time_min = _check_date(time_min.strip(), "time_min")
        time_max = _check_date(time_max.strip(), "time_max")
        if value_to_plot not in PLOT_VALUES:
            raise ToolError(f"value_to_plot must be one of {PLOT_VALUES}, got '{value_to_plot}'")
        if plot_type not in PLOT_TYPES:
            raise ToolError(f"plot_type must be one of {PLOT_TYPES}, got '{plot_type}'")
        path = f"plots/{time_min}_{time_max}_{value_to_plot}_{plot_type}.png"
        self._plots.append(path)
        return path

    # ================================================================ calendar
    def _t_calendar__create_event(self, event_name, participant_email, event_start, duration):
        participant_email = _check_email(participant_email, "participant_email")
        event_start = _check_datetime(event_start, "event_start")
        duration = _check_duration(duration)
        eid = self._next_id("calendar_events")
        self._tables["calendar_events"][eid] = {
            "duration": duration,
            "event_id": eid,
            "event_name": event_name,
            "event_start": event_start,
            "participant_email": participant_email,
        }
        return eid

    def _t_calendar__delete_event(self, event_id):
        self._get("calendar_events", event_id, "Event")
        del self._tables["calendar_events"][event_id]
        return "Event deleted successfully."

    def _t_calendar__get_event_information_by_id(self, event_id, field=None):
        row = self._get("calendar_events", event_id, "Event")
        if field is None:
            return _public(row)
        fields = ["event_id", "event_name", "participant_email", "event_start", "duration"]
        if field not in fields:
            raise ToolError(f"field must be one of {fields}, got '{field}'")
        return {field: _ts_value(row.get(field))}

    def _t_calendar__search_events(self, query=None, time_min=None, time_max=None):
        lo = _parse_dt(time_min) if time_min else None
        hi = _parse_dt(time_max, end_of_day=True) if time_max else None
        q = (query or "").strip().lower()
        terms = q.split()
        hits = []
        for row in self._tables["calendar_events"].values():
            name = str(row.get("event_name") or "").lower()
            mail = str(row.get("participant_email") or "").lower()
            if q and not (q in name or q in mail or all(t in name + " " + mail for t in terms)):
                continue
            try:
                start = datetime.strptime(str(row.get("event_start")), "%Y-%m-%d %H:%M:%S")
                end = start + timedelta(minutes=int(str(row.get("duration"))))
            except Exception:
                continue
            if lo is not None and end < lo:
                continue
            if hi is not None and start > hi:
                continue
            hits.append(row)
        hits.sort(key=lambda r: (str(r.get("event_start")), r["event_id"]))
        return [_public(r) for r in hits[:5]]

    def _t_calendar__update_event(self, event_id, field, new_value):
        row = self._get("calendar_events", event_id, "Event")
        fields = ["event_name", "participant_email", "event_start", "duration"]
        if field not in fields:
            raise ToolError(f"field must be one of {fields}, got '{field}'")
        if field == "duration":
            new_value = _check_duration(new_value)
        else:
            if not isinstance(new_value, str):
                raise ToolError("new_value must be a string")
            if field == "participant_email":
                new_value = _check_email(new_value, "participant_email")
            elif field == "event_start":
                new_value = _check_datetime(new_value, "event_start")
        row[field] = new_value
        return "Event updated successfully."

    # ================================================================ directory
    def _t_company_directory__find_email_address(self, name):
        terms = name.strip().lower().replace(",", " ").split()
        out = []
        for addr in DIRECTORY:
            local = addr.split("@")[0]
            if all(t in local or t in addr for t in terms):
                out.append(addr)
        return out

    # ================================================================ CRM
    def _t_customer_relationship_manager__add_customer(
        self, customer_name, assigned_to_email, status, customer_email=None, customer_phone=None,
        last_contact_date=None, product_interest=None, notes=None, follow_up_by=None,
    ):
        assigned_to_email = _check_employee(assigned_to_email, "assigned_to_email")
        status = _canon(status, CRM_STATUSES, "status", lenient=False)
        if customer_email is not None:
            customer_email = customer_email.strip().lower()
        if product_interest is not None:
            product_interest = _canon(product_interest, CRM_PRODUCTS, "product_interest", lenient=False)
        if last_contact_date is not None:
            last_contact_date = _check_date(last_contact_date, "last_contact_date")
        if follow_up_by is not None:
            follow_up_by = _check_date(follow_up_by, "follow_up_by")
        cid = self._next_id("crm_data")
        self._tables["crm_data"][cid] = {
            "assigned_to_email": assigned_to_email,
            "customer_email": customer_email,
            "customer_id": cid,
            "customer_name": customer_name,
            "customer_phone": customer_phone,
            "follow_up_by": follow_up_by,
            "last_contact_date": last_contact_date,
            "notes": notes,
            "product_interest": product_interest,
            "status": status,
        }
        return cid

    def _t_customer_relationship_manager__delete_customer(self, customer_id):
        self._get("crm_data", customer_id, "Customer")
        del self._tables["crm_data"][customer_id]
        return "Customer deleted successfully."

    def _t_customer_relationship_manager__search_customers(
        self, customer_name=None, customer_email=None, product_interest=None, status=None,
        assigned_to_email=None, last_contact_date_min=None, last_contact_date_max=None,
        follow_up_by_min=None, follow_up_by_max=None,
    ):
        if product_interest is not None:
            product_interest = _canon(product_interest, CRM_PRODUCTS, "product_interest", lenient=True)
        if status is not None:
            status = _canon(status, CRM_STATUSES, "status", lenient=True)
        bounds = {}
        for key, val in (
            ("last_contact_date_min", last_contact_date_min), ("last_contact_date_max", last_contact_date_max),
            ("follow_up_by_min", follow_up_by_min), ("follow_up_by_max", follow_up_by_max),
        ):
            if val is not None:
                bounds[key] = _check_date(val.strip(), key)

        def has(cell, needle):
            return needle.strip().lower() in str(cell or "").lower()

        hits = []
        for row in self._tables["crm_data"].values():
            if customer_name is not None and not has(row.get("customer_name"), customer_name):
                continue
            if customer_email is not None and not has(row.get("customer_email"), customer_email):
                continue
            if assigned_to_email is not None and not has(row.get("assigned_to_email"), assigned_to_email):
                continue
            if product_interest is not None and row.get("product_interest") != product_interest:
                continue
            if status is not None and row.get("status") != status:
                continue
            ok = True
            for key, val in bounds.items():
                col = "last_contact_date" if key.startswith("last_contact") else "follow_up_by"
                cell = row.get(col)
                if not isinstance(cell, str):
                    ok = False
                elif key.endswith("_min") and cell < val:
                    ok = False
                elif key.endswith("_max") and cell > val:
                    ok = False
            if ok:
                hits.append(row)
        hits.sort(key=lambda r: r["customer_id"])
        return [_public(r) for r in hits[:5]]

    def _t_customer_relationship_manager__update_customer(self, customer_id, field, new_value):
        row = self._get("crm_data", customer_id, "Customer")
        fields = [
            "customer_name", "assigned_to_email", "customer_email", "customer_phone",
            "last_contact_date", "product_interest", "status", "notes", "follow_up_by",
        ]
        if field not in fields:
            raise ToolError(f"field must be one of {fields}, got '{field}'")
        if field == "status":
            new_value = _canon(new_value, CRM_STATUSES, "status", lenient=False)
        elif field == "product_interest":
            new_value = _canon(new_value, CRM_PRODUCTS, "product_interest", lenient=False)
        elif field == "assigned_to_email":
            new_value = _check_employee(new_value, "assigned_to_email")
        elif field == "customer_email":
            new_value = new_value.strip().lower()
        elif field in ("last_contact_date", "follow_up_by"):
            new_value = _check_date(new_value, field)
        row[field] = new_value
        return "Customer updated successfully."

    # ================================================================ email
    def _send(self, recipient: str, subject: str, body: str) -> None:
        eid = self._next_id("emails")
        self._tables["emails"][eid] = {
            "body": body,
            "email_id": eid,
            "inbox/outbox": "outbox",
            "sender/recipient": recipient,
            "sent_datetime": {"$type": "Timestamp", "value": NOW},
            "subject": subject,
        }

    def _t_email__send_email(self, recipient, subject, body):
        recipient = _check_email(recipient, "recipient")
        self._send(recipient, subject, body)
        return "Email sent successfully."

    def _t_email__reply_email(self, email_id, body):
        orig = self._get("emails", email_id, "Email")
        self._send(str(orig.get("sender/recipient") or "").lower(), orig.get("subject") or "", body)
        return "Email replied successfully."

    def _t_email__forward_email(self, email_id, recipient):
        orig = self._get("emails", email_id, "Email")
        recipient = _check_email(recipient, "recipient")
        self._send(recipient, "FW: " + str(orig.get("subject") or ""), orig.get("body") or "")
        return "Email forwarded successfully."

    def _t_email__delete_email(self, email_id):
        self._get("emails", email_id, "Email")
        del self._tables["emails"][email_id]
        return "Email deleted successfully."

    def _t_email__get_email_information_by_id(self, email_id, field=None):
        row = self._get("emails", email_id, "Email")
        if field is None:
            return _public(row)
        aliases = {
            "email_id": "email_id", "sender": "sender/recipient", "recipient": "sender/recipient",
            "sender/recipient": "sender/recipient", "subject": "subject",
            "sent_date": "sent_datetime", "sent_datetime": "sent_datetime", "body": "body",
            "inbox/outbox": "inbox/outbox",
        }
        if field not in aliases:
            raise ToolError(
                'field must be one of ["email_id", "sender", "subject", "sent_date", "body", "inbox/outbox"]'
                f", got '{field}'"
            )
        return {field: _ts_value(row.get(aliases[field]))}

    def _t_email__search_emails(self, query=None, date_min=None, date_max=None):
        lo = _check_date(date_min.strip(), "date_min") if date_min else None
        hi = _check_date(date_max.strip(), "date_max") if date_max else None
        words = (query or "").lower().split()
        hits = []
        for row in self._tables["emails"].values():
            text = f"{row.get('subject') or ''} {row.get('body') or ''} {row.get('sender/recipient') or ''}".lower()
            if not all(w in text for w in words):
                continue
            day = _ts_str(row.get("sent_datetime"))[:10]
            if lo is not None and day < lo:
                continue
            if hi is not None and day > hi:
                continue
            hits.append(row)
        hits.sort(key=lambda r: (_ts_str(r.get("sent_datetime")), r["email_id"]), reverse=True)
        return [_public(r) for r in hits[:5]]

    # ================================================================ project management
    def _t_project_management__create_task(self, task_name, assigned_to_email, list_name, due_date, board):
        assigned_to_email = _check_employee(assigned_to_email, "assigned_to_email")
        list_name = _canon(list_name, PM_LISTS, "list_name", lenient=False)
        board = _canon(board, PM_BOARDS, "board", lenient=False)
        due_date = _check_date(due_date, "due_date")
        tid = self._next_id("project_tasks")
        self._tables["project_tasks"][tid] = {
            "assigned_to_email": assigned_to_email,
            "board": board,
            "due_date": due_date,
            "list_name": list_name,
            "task_id": tid,
            "task_name": task_name,
        }
        return tid

    def _t_project_management__delete_task(self, task_id):
        self._get("project_tasks", task_id, "Task")
        del self._tables["project_tasks"][task_id]
        return "Task deleted successfully."

    def _t_project_management__get_task_information_by_id(self, task_id, field=None):
        row = self._get("project_tasks", task_id, "Task")
        if field is None:
            return _public(row)
        fields = ["task_id", "task_name", "assigned_to_email", "list_name", "due_date", "board"]
        if field not in fields:
            raise ToolError(f"field must be one of {fields}, got '{field}'")
        return {field: row.get(field)}

    def _t_project_management__search_tasks(
        self, task_name=None, assigned_to_email=None, list_name=None, due_date=None, board=None,
    ):
        if list_name is not None:
            list_name = _canon(list_name, PM_LISTS, "list_name", lenient=True)
        if board is not None:
            board = _canon(board, PM_BOARDS, "board", lenient=True)
        if due_date is not None:
            due_date = _check_date(due_date.strip(), "due_date")
        hits = []
        for row in self._tables["project_tasks"].values():
            if task_name is not None and task_name.strip().lower() not in str(row.get("task_name") or "").lower():
                continue
            if assigned_to_email is not None and assigned_to_email.strip().lower() not in str(
                row.get("assigned_to_email") or ""
            ).lower():
                continue
            if list_name is not None and row.get("list_name") != list_name:
                continue
            if board is not None and row.get("board") != board:
                continue
            if due_date is not None and row.get("due_date") != due_date:
                continue
            hits.append(row)
        hits.sort(key=lambda r: r["task_id"])
        return [_public(r) for r in hits[:200]]

    def _t_project_management__update_task(self, task_id, field, new_value):
        row = self._get("project_tasks", task_id, "Task")
        fields = ["task_name", "assigned_to_email", "list_name", "due_date", "board"]
        if field not in fields:
            raise ToolError(f"field must be one of {fields}, got '{field}'")
        if field == "list_name":
            new_value = _canon(new_value, PM_LISTS, "list_name", lenient=False)
        elif field == "board":
            new_value = _canon(new_value, PM_BOARDS, "board", lenient=False)
        elif field == "assigned_to_email":
            new_value = _check_employee(new_value, "assigned_to_email")
        elif field == "due_date":
            new_value = _check_date(new_value, "due_date")
        row[field] = new_value
        return "Task updated successfully."
