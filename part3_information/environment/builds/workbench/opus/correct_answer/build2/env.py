"""Simulated workplace environment (email, calendar, CRM, analytics, project management).

Usage:
    env = Env(); env.reset("calendar/001")
    env.call("calendar.search_events", {"query": "yuki"})  # -> {"tool","args","ok","result","error"}
    env.state()                                             # same structure as the pre-state files

Python 3.12 standard library only.  Deterministic: "now" comes from the task (all tasks say
2023-11-30 00:00:00), never from the wall clock.  See DECISIONS.md for every interpretation choice.
"""
from __future__ import annotations

import copy
import datetime as dt
import html
import json
import math
import os
import random
import re
from collections import Counter

DEFAULT_PRE_STATES = ("<data>/"
                      "pre_states")

_TASK_IDS = (
    "calendar/001 calendar/016 calendar/021 calendar/030 calendar/038 calendar/039 calendar/060 "
    "calendar/064 calendar/069 calendar/071 calendar/078 calendar/093 "
    "customer_relationship_manager/004 customer_relationship_manager/008 "
    "customer_relationship_manager/009 customer_relationship_manager/019 "
    "customer_relationship_manager/039 customer_relationship_manager/042 "
    "customer_relationship_manager/047 customer_relationship_manager/052 "
    "customer_relationship_manager/063 customer_relationship_manager/071 "
    "customer_relationship_manager/077 customer_relationship_manager/078 "
    "email/014 email/017 email/028 email/037 email/049 email/054 email/056 email/068 email/069 "
    "email/072 email/082 email/086 "
    "multi_domain/020 multi_domain/044 multi_domain/051 multi_domain/056 multi_domain/071 "
    "multi_domain/084 multi_domain/089 multi_domain/096 multi_domain/109 multi_domain/120 "
    "multi_domain/121 multi_domain/201 "
    "project_management/012 project_management/019 project_management/033 project_management/034 "
    "project_management/035 project_management/045 project_management/048 project_management/054 "
    "project_management/058 project_management/072 project_management/073 project_management/078"
).split()
# Copy of pre_state_index.json (task id -> file, relative to the spec directory).
TASK_FILES = {t: "pre_states/state_000.json" for t in _TASK_IDS}
# Current date/time stated in each task prompt (all tasks: Thursday 2023-11-30 00:00:00).
TASK_NOW = {t: "2023-11-30 00:00:00" for t in _TASK_IDS}
DEFAULT_NOW = "2023-11-30 00:00:00"

STATUSES = ["Qualified", "Won", "Lost", "Lead", "Proposal"]
PRODUCTS = ["Software", "Hardware", "Services", "Consulting", "Training"]
LISTS = ["Backlog", "In Progress", "In Review", "Completed"]
BOARDS = ["Back end", "Front end", "Design"]
PLOT_VALUES = ["total_visits", "session_duration_seconds", "user_engaged", "visits_direct",
               "visits_referral", "visits_search_engine", "visits_social_media"]
PLOT_TYPES = ["bar", "line", "scatter", "histogram"]
TRAFFIC_SOURCES = ["direct", "referral", "search engine", "social media"]

TABLE_DEFAULTS = {
    "calendar_events": ["event_id", "event_name", "participant_email", "event_start", "duration"],
    "crm_data": ["customer_id", "assigned_to_email", "customer_name", "customer_email",
                 "customer_phone", "last_contact_date", "product_interest", "status",
                 "follow_up_by", "notes"],
    "emails": ["email_id", "inbox/outbox", "sender/recipient", "subject", "sent_datetime", "body"],
    "project_tasks": ["task_id", "task_name", "assigned_to_email", "list_name", "due_date", "board"],
}

_EMAIL_RE = re.compile(r"^[^@\s,;]+@[^@\s,;]+$")
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_DT_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})[ T](\d{1,2}):(\d{2})(?::(\d{2}))?$")


class ToolError(Exception):
    """A tool-level failure reported to the agent as ok=False."""


# --------------------------------------------------------------------------- parsing helpers

def _parse_date(value: str, name: str) -> str:
    v = value.strip()
    if not _DATE_RE.match(v):
        raise ToolError(f"Invalid {name} '{value}'. Expected format YYYY-MM-DD.")
    try:
        dt.date.fromisoformat(v)
    except ValueError:
        raise ToolError(f"Invalid {name} '{value}': not a real calendar date.")
    return v


def _parse_query_date(value: str, name: str) -> str:
    """Date bound for a search: YYYY-MM-DD, or a datetime whose date part is used."""
    v = value.strip()
    m = _DT_RE.match(v)
    if m:
        v = m.group(1)
    return _parse_date(v, name)


def _parse_datetime(value: str, name: str) -> dt.datetime:
    v = value.strip()
    m = _DT_RE.match(v)
    if not m:
        raise ToolError(f"Invalid {name} '{value}'. Expected format YYYY-MM-DD HH:MM:SS.")
    try:
        return dt.datetime.fromisoformat(f"{m.group(1)} {int(m.group(2)):02d}:{m.group(3)}:{m.group(4) or '00'}")
    except ValueError:
        raise ToolError(f"Invalid {name} '{value}': not a real date/time.")


def _parse_bound(value: str, name: str, upper: bool) -> dt.datetime:
    """Datetime bound for calendar search; a bare date means start (or end) of that day."""
    v = value.strip()
    if _DATE_RE.match(v):
        d = dt.datetime.fromisoformat(_parse_date(v, name))
        return d + dt.timedelta(hours=23, minutes=59, seconds=59) if upper else d
    return _parse_datetime(v, name)


def _fmt_dt(d: dt.datetime) -> str:
    return d.strftime("%Y-%m-%d %H:%M:%S")


def _parse_duration(value: str) -> str:
    v = value.strip()
    try:
        f = float(v)
    except ValueError:
        f = math.nan
    if not math.isfinite(f):
        raise ToolError(f"Invalid duration '{value}'. Expected a whole number of minutes, e.g. \"60\".")
    if f != int(f) or f <= 0:
        raise ToolError(f"Invalid duration '{value}'. Expected a positive whole number of minutes.")
    if f > 24 * 60:
        raise ToolError(f"Invalid duration '{value}'. Duration cannot exceed 1440 minutes.")
    return str(int(f))


def _check_email(value: str, name: str) -> str:
    v = value.strip()
    if not _EMAIL_RE.match(v):
        raise ToolError(f"Invalid {name} '{value}'. Expected a single email address.")
    return v


def _enum(value: str, allowed: list, name: str) -> str:
    v = " ".join(value.split()).casefold()
    for a in allowed:
        if a.casefold() == v:
            return a
    raise ToolError(f"Invalid {name} '{value}'. Must be one of: " + ", ".join(f'"{a}"' for a in allowed) + ".")


def _row_dt(row: dict, key: str):
    try:
        return dt.datetime.fromisoformat(str(row.get(key) or "").strip().replace("T", " "))
    except ValueError:
        return None


def _event_window(row: dict):
    start = _row_dt(row, "event_start")
    if start is None:
        return None, None
    try:
        minutes = int(float(str(row.get("duration") or "0")))
    except ValueError:
        minutes = 0
    return start, start + dt.timedelta(minutes=minutes)


# --------------------------------------------------------------------------- analytics data
# The pre-states only carry {"rows": 1000, "sha256": ...} for analytics_data; the rows themselves are
# not part of the specification.  We synthesise a deterministic 1000-row data set (2023-09-01 ..
# 2023-11-29) that is consistent with every observation in the reference solutions (see DECISIONS.md).

_ANALYTICS_CACHE = None


def _build_analytics() -> list:
    rng = random.Random(20231130)
    first = dt.date(2023, 9, 1)
    dates = [(first + dt.timedelta(days=i)).isoformat() for i in range(90)]  # .. 2023-11-29
    fixed_mean = {"2023-10-17": 15.3, "2023-11-16": 41.86, "2023-11-27": 22.3,
                  "2023-11-28": 20.3, "2023-11-29": 20.5}
    zero_engaged = {"2023-09-24", "2023-10-15", "2023-11-05"}
    counts = {d: rng.randint(6, 16) for d in dates}
    counts["2023-11-16"] = 10  # 41.86 * 10 is representable with 0.1 s resolution
    counts["2023-10-02"] = 21
    counts["2023-11-08"] = 6
    adjustable = [d for d in dates if d not in ("2023-11-16", "2023-10-02", "2023-11-08")]
    while sum(counts.values()) != 1000:
        d = rng.choice(adjustable)
        step = 1 if sum(counts.values()) < 1000 else -1
        if 6 <= counts[d] + step <= 21:
            counts[d] += step
    rows = []
    vid = 0
    for d in dates:
        n = counts[d]
        mean = fixed_mean.get(d, round(rng.uniform(12.0, 40.0), 1))
        total10 = round(mean * n * 10)  # total in tenths of a second
        weights = [rng.uniform(0.4, 1.6) for _ in range(n)]
        sw = sum(weights)
        tenths = [max(1, int(round(w / sw * total10))) for w in weights]
        tenths[tenths.index(max(tenths))] += total10 - sum(tenths)
        if d in zero_engaged:
            engaged = [False] * n
        else:
            engaged = [rng.random() < 0.45 for _ in range(n)]
            if not any(engaged):
                engaged[rng.randrange(n)] = True
        for i in range(n):
            rows.append({
                "date_of_visit": d,
                "visitor_id": f"{vid:03d}",
                "page_views": str(rng.randint(1, 10)),
                "session_duration_seconds": f"{tenths[i] / 10:.1f}",
                "traffic_source": rng.choice(TRAFFIC_SOURCES),
                "user_engaged": "True" if engaged[i] else "False",
            })
            vid += 1
    return rows


def analytics_rows() -> list:
    global _ANALYTICS_CACHE
    if _ANALYTICS_CACHE is None:
        _ANALYTICS_CACHE = _build_analytics()
    return _ANALYTICS_CACHE


# --------------------------------------------------------------------------- tool schemas
# name -> {param: required?}.  All parameters are strings (duration may also be given as an integer).
SCHEMAS = {
    "analytics.create_plot": {"time_min": False, "time_max": False, "value_to_plot": True, "plot_type": False},
    "analytics.engaged_users_count": {"time_min": False, "time_max": False},
    "analytics.get_average_session_duration": {"time_min": False, "time_max": False},
    "analytics.get_visitor_information_by_id": {"visitor_id": True},
    "analytics.total_visits_count": {"time_min": False, "time_max": False},
    "analytics.traffic_source_count": {"time_min": False, "time_max": False, "traffic_source": True},
    "calendar.create_event": {"event_name": True, "participant_email": True, "event_start": True, "duration": True},
    "calendar.delete_event": {"event_id": True},
    "calendar.get_event_information_by_id": {"event_id": True, "field": False},
    "calendar.search_events": {"query": False, "time_min": False, "time_max": False},
    "calendar.update_event": {"event_id": True, "field": True, "new_value": True},
    "company_directory.find_email_address": {"name": True},
    "customer_relationship_manager.add_customer": {
        "customer_name": True, "assigned_to_email": True, "status": True, "customer_email": False,
        "customer_phone": False, "last_contact_date": False, "product_interest": False, "notes": False,
        "follow_up_by": False},
    "customer_relationship_manager.delete_customer": {"customer_id": True},
    "customer_relationship_manager.search_customers": {
        "customer_name": False, "customer_email": False, "product_interest": False, "status": False,
        "assigned_to_email": False, "last_contact_date_min": False, "last_contact_date_max": False,
        "follow_up_by_min": False, "follow_up_by_max": False},
    "customer_relationship_manager.update_customer": {"customer_id": True, "field": True, "new_value": True},
    "email.delete_email": {"email_id": True},
    "email.forward_email": {"email_id": True, "recipient": True},
    "email.get_email_information_by_id": {"email_id": True, "field": False},
    "email.reply_email": {"email_id": True, "body": True},
    "email.search_emails": {"query": False, "date_min": False, "date_max": False},
    "email.send_email": {"recipient": True, "subject": True, "body": True},
    "project_management.create_task": {"task_name": True, "assigned_to_email": True, "list_name": True,
                                       "due_date": True, "board": True},
    "project_management.delete_task": {"task_id": True},
    "project_management.get_task_information_by_id": {"task_id": True, "field": False},
    "project_management.search_tasks": {"task_name": False, "assigned_to_email": False, "list_name": False,
                                        "due_date": False, "board": False},
    "project_management.update_task": {"task_id": True, "field": True, "new_value": True},
}
# Parameters whose value may legitimately be an empty string.
_EMPTY_OK = {("customer_relationship_manager.update_customer", "new_value"),
             ("calendar.search_events", "query"), ("email.search_emails", "query")}


def _json_safe(obj):
    try:
        return json.loads(json.dumps(obj, default=str))
    except Exception:
        return repr(obj)


class Env:
    def __init__(self):
        self._state = None
        self.task_id = None
        self.now = dt.datetime.fromisoformat(DEFAULT_NOW)
        self._directory = []
        self._next_id = {}

    # ------------------------------------------------------------------ lifecycle
    @staticmethod
    def _pre_state_path(task_id: str) -> str:
        base = os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES
        base = os.path.abspath(base)
        index_path = os.path.join(os.path.dirname(base), "pre_state_index.json")
        rel = None
        try:
            with open(index_path, encoding="utf-8") as fh:
                rel = json.load(fh).get(task_id)
        except (OSError, ValueError, AttributeError):
            rel = None
        if rel is None:
            rel = TASK_FILES.get(task_id)
        if rel is None:
            raise ValueError(f"unknown task id {task_id!r}")
        cand = os.path.join(os.path.dirname(base), rel)
        if os.path.isfile(cand):
            return cand
        return os.path.join(base, os.path.basename(rel))

    def reset(self, task_id: str) -> None:
        path = self._pre_state_path(task_id)
        with open(path, encoding="utf-8") as fh:
            state = json.load(fh)
        for table, cols in TABLE_DEFAULTS.items():
            t = state.setdefault(table, {})
            t.setdefault("columns", list(cols))
            if not isinstance(t.get("seed"), dict):
                t["seed"] = {str(r.get(cols[0])): r for r in (t.get("seed") or []) if isinstance(r, dict)}
            if not isinstance(t.get("new"), list):
                t["new"] = list((t.get("new") or {}).values()) if isinstance(t.get("new"), dict) else []
        plots = state.setdefault("plots_data", {"columns": ["file_path"], "file_paths": []})
        if not isinstance(plots.get("file_paths"), list):
            plots["file_paths"] = []
        self._state = state
        self.task_id = task_id
        self.now = dt.datetime.fromisoformat(TASK_NOW.get(task_id, DEFAULT_NOW))
        self._directory = self._build_directory()
        self._next_id = {}
        for table, cols in TABLE_DEFAULTS.items():
            ids = [k for k in self._rows_by_id(table)]
            nums = [int(i) for i in ids if str(i).isdigit()]
            self._next_id[table] = (max(nums) + 1) if nums else 0

    def state(self) -> dict:
        return copy.deepcopy(self._state) if self._state is not None else {}

    # ------------------------------------------------------------------ dispatch
    def call(self, tool, args) -> dict:
        out = {"tool": tool if isinstance(tool, str) else _json_safe(tool),
               "args": _json_safe(args if args is not None else {}),
               "ok": False, "result": None, "error": None}
        try:
            if not isinstance(tool, str) or tool not in SCHEMAS:
                out["error"] = f"unknown tool '{tool}'"
                return out
            if self._state is None:
                out["error"] = "environment has not been reset; call reset(task_id) first"
                return out
            if args is None:
                args = {}
            if not isinstance(args, dict):
                out["error"] = "args must be a JSON object mapping parameter names to values"
                return out
            clean = self._validate(tool, args)
            handler = getattr(self, "_t_" + tool.replace(".", "__"))
            out["result"] = _json_safe(handler(**clean))
            out["ok"] = True
        except ToolError as e:
            out["error"] = str(e)
        except Exception as e:  # never crash
            out["error"] = f"internal error while running {tool}: {type(e).__name__}: {e}"
        return out

    def _validate(self, tool: str, args: dict) -> dict:
        schema = SCHEMAS[tool]
        unknown = [k for k in args if k not in schema]
        if unknown:
            raise ToolError(f"Unexpected argument(s) for {tool}: {', '.join(map(str, unknown))}. "
                            f"Allowed: {', '.join(schema)}.")
        clean = {}
        for k, v in args.items():
            if v is None:
                continue
            if k == "duration" and isinstance(v, (int, float)) and not isinstance(v, bool):
                v = str(int(v)) if math.isfinite(v) and float(v) == int(v) else str(v)
            if not isinstance(v, str):
                raise ToolError(f"Argument '{k}' must be a string, got {type(v).__name__}.")
            if not v.strip() and (tool, k) not in _EMPTY_OK:
                if schema[k]:
                    raise ToolError(f"Argument '{k}' must not be empty.")
                continue  # an empty optional argument (e.g. a search filter) is treated as omitted
            clean[k] = v
        missing = [k for k, req in schema.items() if req and k not in clean]
        if missing:
            raise ToolError(f"Missing required argument(s) for {tool}: {', '.join(missing)}.")
        return clean

    # ------------------------------------------------------------------ table helpers
    def _table(self, table):
        return self._state[table]

    def _rows_by_id(self, table) -> dict:
        t = self._state[table]
        idc = TABLE_DEFAULTS[table][0]
        rows = {}
        for k, r in t["seed"].items():
            if isinstance(r, dict):
                rows[str(r.get(idc, k))] = r
        for r in t["new"]:
            if isinstance(r, dict):
                rows[str(r.get(idc))] = r
        return rows

    def _get(self, table, rid, what):
        row = self._rows_by_id(table).get(str(rid).strip())
        if row is None:
            raise ToolError(f"{what} not found: no {what.lower()} with ID '{rid}'.")
        return row

    def _delete(self, table, rid):
        t = self._state[table]
        idc = TABLE_DEFAULTS[table][0]
        rid = str(rid).strip()
        for k, r in list(t["seed"].items()):
            if str(r.get(idc, k)) == rid:
                del t["seed"][k]
                return True
        for i, r in enumerate(t["new"]):
            if str(r.get(idc)) == rid:
                del t["new"][i]
                return True
        return False

    def _insert(self, table, values: dict) -> str:
        cols = self._state[table].get("columns") or TABLE_DEFAULTS[table]
        new_id = f"{self._next_id[table]:08d}"
        self._next_id[table] += 1
        row = {}
        for c in cols:
            row[c] = new_id if c == TABLE_DEFAULTS[table][0] else values.get(c)
        self._state[table]["new"].append(row)
        return new_id

    @staticmethod
    def _public(row: dict, cols: list) -> dict:
        return {c: row.get(c) for c in cols}

    def _build_directory(self) -> list:
        addrs = Counter()
        st = self._state
        fields = [("calendar_events", "participant_email"), ("emails", "sender/recipient"),
                  ("project_tasks", "assigned_to_email"), ("crm_data", "assigned_to_email")]
        for table, field in fields:
            t = st.get(table) or {}
            rows = list((t.get("seed") or {}).values()) + list(t.get("new") or [])
            for r in rows:
                v = str((r or {}).get(field) or "").strip().lower()
                if _EMAIL_RE.match(v):
                    addrs[v] += 1
        domains = Counter(a.split("@", 1)[1] for a in addrs.elements())
        if not domains:
            return []
        dom = domains.most_common(1)[0][0]
        return sorted(a for a in addrs if a.endswith("@" + dom))

    # ------------------------------------------------------------------ analytics
    def _analytics_filter(self, time_min, time_max):
        lo = _parse_query_date(time_min, "time_min") if time_min else None
        hi = _parse_query_date(time_max, "time_max") if time_max else None
        if lo and hi and lo > hi:
            raise ToolError("time_min must not be later than time_max.")
        return [r for r in analytics_rows()
                if (lo is None or r["date_of_visit"] >= lo) and (hi is None or r["date_of_visit"] <= hi)]

    @staticmethod
    def _per_day(rows, fn):
        days = {}
        for r in rows:
            days.setdefault(r["date_of_visit"], []).append(r)
        return {d: fn(rs) for d, rs in sorted(days.items())}

    def _t_analytics__total_visits_count(self, time_min=None, time_max=None):
        return self._per_day(self._analytics_filter(time_min, time_max), len)

    def _t_analytics__engaged_users_count(self, time_min=None, time_max=None):
        return self._per_day(self._analytics_filter(time_min, time_max),
                             lambda rs: sum(r["user_engaged"] == "True" for r in rs))

    def _t_analytics__get_average_session_duration(self, time_min=None, time_max=None):
        return self._per_day(self._analytics_filter(time_min, time_max),
                             lambda rs: round(sum(float(r["session_duration_seconds"]) for r in rs) / len(rs), 2))

    def _t_analytics__traffic_source_count(self, traffic_source, time_min=None, time_max=None):
        src = _enum(traffic_source.replace("_", " "), TRAFFIC_SOURCES, "traffic_source")
        return self._per_day(self._analytics_filter(time_min, time_max),
                             lambda rs: sum(r["traffic_source"] == src for r in rs))

    def _t_analytics__get_visitor_information_by_id(self, visitor_id):
        v = visitor_id.strip()
        if v.isdigit() and len(v) < 3:
            v = v.zfill(3)
        for r in analytics_rows():
            if r["visitor_id"] == v:
                return dict(r)
        raise ToolError(f"Visitor not found: no visitor with ID '{visitor_id}'.")

    def _t_analytics__create_plot(self, value_to_plot, time_min=None, time_max=None, plot_type=None):
        rows = analytics_rows()
        lo = _parse_date(time_min, "time_min") if time_min else rows[0]["date_of_visit"]
        hi = _parse_date(time_max, "time_max") if time_max else rows[-1]["date_of_visit"]
        if lo > hi:
            raise ToolError("time_min must not be later than time_max.")
        value = _enum(value_to_plot, PLOT_VALUES, "value_to_plot")
        ptype = _enum(plot_type, PLOT_TYPES, "plot_type") if plot_type else "line"
        path = f"plots/{lo}_{hi}_{value}_{ptype}.png"
        self._state["plots_data"]["file_paths"].append(path)
        return path

    # ------------------------------------------------------------------ calendar
    _EV_FIELDS = ["event_id", "event_name", "participant_email", "event_start", "duration"]

    def _t_calendar__search_events(self, query=None, time_min=None, time_max=None):
        terms = html.unescape(query or "").casefold().split()
        lo = _parse_bound(time_min, "time_min", upper=False) if time_min else None
        hi = _parse_bound(time_max, "time_max", upper=True) if time_max else None
        hits = []
        for r in self._rows_by_id("calendar_events").values():
            start, end = _event_window(r)
            hay = (str(r.get("event_name") or "") + " " + str(r.get("participant_email") or "")).casefold()
            if any(t not in hay for t in terms):
                continue
            if lo is not None and (end is None or end < lo):
                continue
            if hi is not None and (start is None or start > hi):
                continue
            hits.append(r)
        hits.sort(key=lambda r: (str(r.get("event_start")), str(r.get("event_id"))))
        return [self._public(r, self._EV_FIELDS) for r in hits[:5]]

    def _t_calendar__get_event_information_by_id(self, event_id, field=None):
        row = self._get("calendar_events", event_id, "Event")
        if field is None:
            return self._public(row, self._EV_FIELDS)
        f = field.strip()
        if f not in self._EV_FIELDS:
            raise ToolError(f"Invalid field '{field}'. Available fields: {', '.join(self._EV_FIELDS)}.")
        return {f: row.get(f)}

    def _t_calendar__create_event(self, event_name, participant_email, event_start, duration):
        values = {"event_name": event_name.strip(),
                  "participant_email": _check_email(participant_email, "participant_email"),
                  "event_start": _fmt_dt(_parse_datetime(event_start, "event_start")),
                  "duration": _parse_duration(duration)}
        return self._insert("calendar_events", values)

    def _t_calendar__delete_event(self, event_id):
        if not self._delete("calendar_events", event_id):
            raise ToolError(f"Event not found: no event with ID '{event_id}'.")
        return "Event deleted successfully."

    def _t_calendar__update_event(self, event_id, field, new_value):
        row = self._get("calendar_events", event_id, "Event")
        f = field.strip()
        if f == "event_name":
            v = new_value.strip()
        elif f == "participant_email":
            v = _check_email(new_value, "participant_email")
        elif f == "event_start":
            v = _fmt_dt(_parse_datetime(new_value, "event_start"))
        elif f == "duration":
            v = _parse_duration(new_value)
        else:
            raise ToolError(f"Invalid field '{field}'. Updatable fields: event_name, participant_email, "
                            "event_start, duration.")
        row[f] = v
        return "Event updated successfully."

    # ------------------------------------------------------------------ directory
    def _t_company_directory__find_email_address(self, name):
        q = " ".join(name.split()).casefold()
        tokens = [t for t in re.split(r"[\s.,_]+", q) if t]
        hits = []
        for addr in self._directory:
            full = " ".join(addr.split("@")[0].replace("_", ".").split("."))
            if q in addr or q in full or (tokens and all(t in full for t in tokens)):
                hits.append(addr)
        return hits

    # ------------------------------------------------------------------ CRM
    _CRM_FIELDS = ["customer_id", "assigned_to_email", "customer_name", "customer_email", "customer_phone",
                   "last_contact_date", "product_interest", "status", "follow_up_by", "notes"]

    def _crm_value(self, field, value):
        if field == "status":
            return _enum(value, STATUSES, "status")
        if field == "product_interest":
            return _enum(value, PRODUCTS, "product_interest")
        if field in ("last_contact_date", "follow_up_by"):
            return _parse_date(value, field)
        if field == "assigned_to_email":
            return _check_email(value, field)
        if field == "customer_email":
            return value.strip() if value.strip() == "" else _check_email(value, field)
        if field == "customer_name":
            if not value.strip():
                raise ToolError("customer_name must not be empty.")
            return value.strip()
        if field == "customer_phone":
            return value.strip()
        if field == "notes":
            return value
        raise ToolError(f"Invalid field '{field}'. Updatable fields: " + ", ".join(self._CRM_FIELDS[1:]) + ".")

    def _t_customer_relationship_manager__search_customers(self, customer_name=None, customer_email=None,
                                                           product_interest=None, status=None,
                                                           assigned_to_email=None, last_contact_date_min=None,
                                                           last_contact_date_max=None, follow_up_by_min=None,
                                                           follow_up_by_max=None):
        pi = _enum(product_interest, PRODUCTS, "product_interest") if product_interest else None
        stv = _enum(status, STATUSES, "status") if status else None
        bounds = {}
        for k, v in (("lcd_min", last_contact_date_min), ("lcd_max", last_contact_date_max),
                     ("fub_min", follow_up_by_min), ("fub_max", follow_up_by_max)):
            if v:
                bounds[k] = _parse_query_date(v, k)
        name_q = " ".join(customer_name.split()).casefold() if customer_name else None
        email_q = customer_email.strip().casefold() if customer_email else None
        asg_q = assigned_to_email.strip().casefold() if assigned_to_email else None
        hits = []
        for rid, r in sorted(self._rows_by_id("crm_data").items()):
            if name_q and name_q not in " ".join(str(r.get("customer_name") or "").split()).casefold():
                continue
            if email_q and email_q not in str(r.get("customer_email") or "").casefold():
                continue
            if asg_q and asg_q not in str(r.get("assigned_to_email") or "").casefold():
                continue
            if pi and r.get("product_interest") != pi:
                continue
            if stv and r.get("status") != stv:
                continue
            lcd, fub = r.get("last_contact_date"), r.get("follow_up_by")
            if ("lcd_min" in bounds or "lcd_max" in bounds) and not lcd:
                continue
            if ("fub_min" in bounds or "fub_max" in bounds) and not fub:
                continue
            if "lcd_min" in bounds and lcd < bounds["lcd_min"]:
                continue
            if "lcd_max" in bounds and lcd > bounds["lcd_max"]:
                continue
            if "fub_min" in bounds and fub < bounds["fub_min"]:
                continue
            if "fub_max" in bounds and fub > bounds["fub_max"]:
                continue
            hits.append(self._public(r, self._CRM_FIELDS))
        return hits[:5]

    def _t_customer_relationship_manager__add_customer(self, customer_name, assigned_to_email, status,
                                                       customer_email=None, customer_phone=None,
                                                       last_contact_date=None, product_interest=None,
                                                       notes=None, follow_up_by=None):
        values = {"customer_name": self._crm_value("customer_name", customer_name),
                  "assigned_to_email": self._crm_value("assigned_to_email", assigned_to_email),
                  "status": self._crm_value("status", status)}
        for k, v in (("customer_email", customer_email), ("customer_phone", customer_phone),
                     ("last_contact_date", last_contact_date), ("product_interest", product_interest),
                     ("notes", notes), ("follow_up_by", follow_up_by)):
            values[k] = self._crm_value(k, v) if v is not None else None
        return self._insert("crm_data", values)

    def _t_customer_relationship_manager__delete_customer(self, customer_id):
        if not self._delete("crm_data", customer_id):
            raise ToolError(f"Customer not found: no customer with ID '{customer_id}'.")
        return "Customer deleted successfully."

    def _t_customer_relationship_manager__update_customer(self, customer_id, field, new_value):
        row = self._get("crm_data", customer_id, "Customer")
        f = field.strip()
        if f == "customer_id":
            raise ToolError("customer_id cannot be updated.")
        row[f] = self._crm_value(f, new_value)
        return "Customer updated successfully."

    # ------------------------------------------------------------------ email
    _EM_FIELDS = ["email_id", "inbox/outbox", "sender/recipient", "subject", "sent_datetime", "body"]
    _EM_ALIASES = {"email_id": "email_id", "sender": "sender/recipient", "recipient": "sender/recipient",
                   "sender/recipient": "sender/recipient", "subject": "subject", "sent_date": "sent_datetime",
                   "sent_datetime": "sent_datetime", "body": "body", "inbox/outbox": "inbox/outbox"}

    def _t_email__search_emails(self, query=None, date_min=None, date_max=None):
        words = html.unescape(query or "").casefold().split()
        lo = _parse_query_date(date_min, "date_min") if date_min else None
        hi = _parse_query_date(date_max, "date_max") if date_max else None
        hits = []
        for r in self._rows_by_id("emails").values():
            fields = [str(r.get(k) or "").casefold() for k in ("subject", "body", "sender/recipient")]
            if any(not any(w in f for f in fields) for w in words):
                continue
            day = str(r.get("sent_datetime") or "")[:10]
            if lo and day < lo:
                continue
            if hi and day > hi:
                continue
            hits.append(r)
        hits.sort(key=lambda r: (str(r.get("sent_datetime")), str(r.get("email_id"))), reverse=True)
        return [self._public(r, self._EM_FIELDS) for r in hits[:5]]

    def _t_email__get_email_information_by_id(self, email_id, field=None):
        row = self._get("emails", email_id, "Email")
        if field is None:
            return self._public(row, self._EM_FIELDS)
        f = field.strip()
        if f not in self._EM_ALIASES:
            raise ToolError(f"Invalid field '{field}'. Available fields: email_id, sender, subject, "
                            "sent_date, body, inbox/outbox.")
        return {f: row.get(self._EM_ALIASES[f])}

    def _new_email(self, recipient, subject, body):
        return self._insert("emails", {"inbox/outbox": "outbox", "sender/recipient": recipient,
                                       "subject": subject, "sent_datetime": _fmt_dt(self.now), "body": body})

    def _t_email__send_email(self, recipient, subject, body):
        self._new_email(_check_email(recipient, "recipient"), subject, body)
        return "Email sent successfully."

    def _t_email__forward_email(self, email_id, recipient):
        row = self._get("emails", email_id, "Email")
        rec = _check_email(recipient, "recipient")
        self._new_email(rec, "FW: " + str(row.get("subject") or ""), str(row.get("body") or ""))
        return "Email forwarded successfully."

    def _t_email__reply_email(self, email_id, body):
        row = self._get("emails", email_id, "Email")
        to = str(row.get("sender/recipient") or "").strip()
        if not _EMAIL_RE.match(to):
            raise ToolError("Cannot reply: the original email has no valid sender address.")
        subj = str(row.get("subject") or "")
        if not subj.lower().startswith("re:"):
            subj = "Re: " + subj
        self._new_email(to, subj, body)
        return "Email replied successfully."

    def _t_email__delete_email(self, email_id):
        if not self._delete("emails", email_id):
            raise ToolError(f"Email not found: no email with ID '{email_id}'.")
        return "Email deleted successfully."

    # ------------------------------------------------------------------ project management
    _PT_FIELDS = ["task_id", "task_name", "assigned_to_email", "list_name", "due_date", "board"]

    def _task_value(self, field, value):
        if field == "list_name":
            return _enum(value, LISTS, "list_name")
        if field == "board":
            return _enum(value, BOARDS, "board")
        if field == "due_date":
            return _parse_date(value, "due_date")
        if field == "assigned_to_email":
            return _check_email(value, "assigned_to_email")
        if field == "task_name":
            if not value.strip():
                raise ToolError("task_name must not be empty.")
            return value.strip()
        raise ToolError(f"Invalid field '{field}'. Updatable fields: task_name, assigned_to_email, "
                        "list_name, due_date, board.")

    def _t_project_management__search_tasks(self, task_name=None, assigned_to_email=None, list_name=None,
                                            due_date=None, board=None):
        ln = _enum(list_name, LISTS, "list_name") if list_name else None
        bd = _enum(board, BOARDS, "board") if board else None
        dd = _parse_query_date(due_date, "due_date") if due_date else None
        name_q = " ".join(task_name.split()).casefold() if task_name else None
        asg_q = assigned_to_email.strip().casefold() if assigned_to_email else None
        hits = []
        for rid, r in sorted(self._rows_by_id("project_tasks").items()):
            if name_q and name_q not in " ".join(str(r.get("task_name") or "").split()).casefold():
                continue
            if asg_q and asg_q not in str(r.get("assigned_to_email") or "").casefold():
                continue
            if ln and r.get("list_name") != ln:
                continue
            if bd and r.get("board") != bd:
                continue
            if dd and r.get("due_date") != dd:
                continue
            hits.append(self._public(r, self._PT_FIELDS))
        return hits[:200]

    def _t_project_management__get_task_information_by_id(self, task_id, field=None):
        row = self._get("project_tasks", task_id, "Task")
        if field is None:
            return self._public(row, self._PT_FIELDS)
        f = field.strip()
        if f not in self._PT_FIELDS:
            raise ToolError(f"Invalid field '{field}'. Available fields: {', '.join(self._PT_FIELDS)}.")
        return {f: row.get(f)}

    def _t_project_management__create_task(self, task_name, assigned_to_email, list_name, due_date, board):
        values = {f: self._task_value(f, v) for f, v in (
            ("task_name", task_name), ("assigned_to_email", assigned_to_email), ("list_name", list_name),
            ("due_date", due_date), ("board", board))}
        return self._insert("project_tasks", values)

    def _t_project_management__delete_task(self, task_id):
        if not self._delete("project_tasks", task_id):
            raise ToolError(f"Task not found: no task with ID '{task_id}'.")
        return "Task deleted successfully."

    def _t_project_management__update_task(self, task_id, field, new_value):
        row = self._get("project_tasks", task_id, "Task")
        f = field.strip()
        if f == "task_id":
            raise ToolError("task_id cannot be updated.")
        row[f] = self._task_value(f, new_value)
        return "Task updated successfully."
