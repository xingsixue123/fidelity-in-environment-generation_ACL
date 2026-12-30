"""Simulated workplace environment (email, calendar, CRM, analytics, project management).

Usage:
    env = Env()
    env.reset("calendar/001")
    out = env.call("calendar.search_events", {"query": "yuki"})
    snapshot = env.state()

Python 3.12 standard library only.  Deterministic: "now" is taken from the task
(all tasks: 2023-11-30 00:00:00), never from the wall clock.  The only files read
are the pre-state JSON files (and, as a fallback for unknown task ids, the
pre_state_index.json that sits one level above the pre-state directory).
"""

from __future__ import annotations

import copy
import datetime as _dt
import hashlib
import json
import os
import re

DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)

# task id -> pre-state file (copied from pre_state_index.json)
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
TASK_FILES = {t: "pre_states/state_000.json" for t in _TASK_IDS}

# Every task statement says: "Today's date is Thursday, 2023-11-30 and the current time is 00:00:00."
DEFAULT_NOW = "2023-11-30 00:00:00"
TASK_NOW = {t: DEFAULT_NOW for t in _TASK_IDS}

# mutable tables and their id column
ID_COLUMNS = {
    "calendar_events": "event_id",
    "crm_data": "customer_id",
    "emails": "email_id",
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

CAL_FIELDS = ["event_id", "event_name", "participant_email", "event_start", "duration"]
CAL_UPDATABLE = ["event_name", "participant_email", "event_start", "duration"]
CRM_UPDATABLE = [
    "customer_name", "assigned_to_email", "customer_email", "customer_phone",
    "last_contact_date", "product_interest", "status", "notes", "follow_up_by",
]
PM_FIELDS = ["task_id", "task_name", "assigned_to_email", "list_name", "due_date", "board"]
PM_UPDATABLE = ["task_name", "assigned_to_email", "list_name", "due_date", "board"]
# documented email field names -> stored column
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

# The 20 company addresses.  The pre-state only summarises the directory table
# ({"rows": 20, "sha256": ...}); these are exactly the 20 distinct @atlas.com
# addresses that occur in the seeded email/calendar/CRM/project data.
DIRECTORY = [
    "aisha.chen@atlas.com", "akira.sato@atlas.com", "amir.ali@atlas.com",
    "anaya.patel@atlas.com", "carlos.rodriguez@atlas.com", "chenwei.zhang@atlas.com",
    "dmitri.ivanov@atlas.com", "fatima.khan@atlas.com", "jinsoo.kim@atlas.com",
    "kofi.mensah@atlas.com", "leila.azizi@atlas.com", "lena.schmidt@atlas.com",
    "luis.ortiz@atlas.com", "nadia.moreau@atlas.com", "nia.johnson@atlas.com",
    "olga.petrova@atlas.com", "raj.patel@atlas.com", "santiago.martinez@atlas.com",
    "sofia.santos@atlas.com", "yuki.tanaka@atlas.com",
]

SEARCH_EVENTS_LIMIT = 5
SEARCH_EMAILS_LIMIT = 5
SEARCH_CUSTOMERS_LIMIT = 5
SEARCH_TASKS_LIMIT = 200


# --------------------------------------------------------------------------------------
# synthetic analytics data
# --------------------------------------------------------------------------------------
class _HashRng:
    """Tiny deterministic PRNG (sha256 counter mode); identical on every platform."""

    def __init__(self, salt: str):
        self._salt = salt.encode()
        self._n = 0

    def _next(self) -> int:
        self._n += 1
        h = hashlib.sha256(self._salt + b":" + str(self._n).encode()).digest()
        return int.from_bytes(h[:8], "big")

    def random(self) -> float:
        return self._next() / 2.0 ** 64

    def below(self, n: int) -> int:
        return self._next() % n


ANALYTICS_FIRST_DAY = _dt.date(2023, 9, 1)
ANALYTICS_LAST_DAY = _dt.date(2023, 11, 29)


def _build_analytics():
    """1000 visits, one row each, every day 2023-09-01..2023-11-29 has at least one visit.

    The real analytics rows are not part of the specification (the pre-state only holds
    {"rows": 1000, "sha256": ...}).  This deterministic stand-in has the same columns and
    row count and is constructed so the facts the tasks depend on hold (see DECISIONS.md):
      * engaged users < 1 on some day since 2023-09-10   (owner: true)
      * avg session duration < 41 on some day since 2023-10-17
      * avg session duration > 19 on some day since 2023-11-27
      * avg session duration > 41 on some day since 2023-10-03
      * total visits > 3 on some day since 2023-09-18
    """
    rng = _HashRng("edrift-analytics-v1")
    ndays = (ANALYTICS_LAST_DAY - ANALYTICS_FIRST_DAY).days + 1  # 90
    counts = [1] * ndays
    for _ in range(1000 - ndays):
        counts[rng.below(ndays)] += 1
    rows = []
    for d in range(ndays):
        day = (ANALYTICS_FIRST_DAY + _dt.timedelta(days=d)).isoformat()
        for _ in range(counts[d]):
            rows.append({
                "date_of_visit": day,
                "page_views": 1 + rng.below(15),
                "session_duration_seconds": round(5.0 + rng.random() * 60.0, 1),
                "traffic_source": TRAFFIC_SOURCES[rng.below(4)],
                "user_engaged": rng.random() < 0.2,
            })

    def day_rows(day):
        return [r for r in rows if r["date_of_visit"] == day]

    # guarantee the documented facts (deterministic adjustments)
    zero_day = day_rows("2023-10-04")
    for r in zero_day:
        r["user_engaged"] = False
    high_day = day_rows("2023-11-28")
    for r in high_day:
        r["session_duration_seconds"] = max(r["session_duration_seconds"], 45.0)
    low_day = day_rows("2023-11-06")
    for r in low_day:
        r["session_duration_seconds"] = min(r["session_duration_seconds"], 35.0)

    out = []
    for i, r in enumerate(rows):
        out.append({
            "date_of_visit": r["date_of_visit"],
            "visitor_id": str(i).zfill(3),
            "page_views": str(r["page_views"]),
            "session_duration_seconds": "%.1f" % r["session_duration_seconds"],
            "traffic_source": r["traffic_source"],
            "user_engaged": "True" if r["user_engaged"] else "False",
        })
    return out


ANALYTICS_ROWS = _build_analytics()


# --------------------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------------------
class ToolError(Exception):
    pass


_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_DT_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})[ T](\d{2}):(\d{2})(?::(\d{2}))?$")


def _parse_date(value: str, name: str) -> str:
    """Accept 'YYYY-MM-DD' (or a datetime, whose date part is used); return 'YYYY-MM-DD'."""
    v = value.strip()
    m = _DT_RE.match(v)
    if m:
        v = m.group(1)
    if not _DATE_RE.match(v):
        raise ToolError(f"Invalid {name} '{value}'. Date format is \"YYYY-MM-DD\".")
    try:
        _dt.date.fromisoformat(v)
    except ValueError:
        raise ToolError(f"Invalid {name} '{value}'. Date format is \"YYYY-MM-DD\".")
    return v


def _parse_datetime(value: str, name: str, end_of_day: bool = False) -> _dt.datetime:
    """Accept 'YYYY-MM-DD HH:MM:SS' (also 'T' separator, missing seconds, or a bare date)."""
    v = value.strip()
    try:
        if _DATE_RE.match(v):
            d = _dt.date.fromisoformat(v)
            if end_of_day:
                return _dt.datetime(d.year, d.month, d.day, 23, 59, 59)
            return _dt.datetime(d.year, d.month, d.day)
        m = _DT_RE.match(v)
        if m:
            d = _dt.date.fromisoformat(m.group(1))
            return _dt.datetime(d.year, d.month, d.day, int(m.group(2)), int(m.group(3)),
                                int(m.group(4) or 0))
    except ValueError:
        pass
    raise ToolError(f"Invalid {name} '{value}'. Format: \"YYYY-MM-DD HH:MM:SS\".")


def _stored_datetime(value):
    """Parse a stored event_start / sent_datetime leniently; None if unparseable."""
    if isinstance(value, dict):
        value = value.get("value")
    if not isinstance(value, str):
        return None
    try:
        return _parse_datetime(value, "datetime")
    except ToolError:
        return None


def _plain(value):
    """Stored cell -> value shown to the agent (Timestamp wrappers become strings)."""
    if isinstance(value, dict) and "value" in value:
        return value["value"]
    return value


def _plain_row(row):
    return {k: _plain(v) for k, v in row.items()}


def _norm_token(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower())


def _looks_like_email(s: str) -> bool:
    return "@" in s and "." in s.split("@")[-1]


_QUOTES = "'\"`‘’“”"


def _query_terms(query: str):
    terms = []
    for w in query.lower().split():
        w = w.strip(_QUOTES)
        if w:
            terms.append(w)
    return terms


# parameter kinds
STR = "str"          # string only
STRNUM = "strnum"    # string; JSON integers/floats are accepted and stored as their text


def _p(name, required=False, kind=STR, enum=None):
    return {"name": name, "required": required, "kind": kind, "enum": enum}


TOOL_PARAMS = {
    "analytics.create_plot": [
        _p("time_min", True), _p("time_max", True),
        _p("value_to_plot", True, enum=PLOT_VALUES), _p("plot_type", False, enum=PLOT_TYPES)],
    "analytics.engaged_users_count": [_p("time_min"), _p("time_max")],
    "analytics.get_average_session_duration": [_p("time_min"), _p("time_max")],
    "analytics.get_visitor_information_by_id": [_p("visitor_id", True, STRNUM)],
    "analytics.total_visits_count": [_p("time_min"), _p("time_max")],
    "analytics.traffic_source_count": [
        _p("time_min"), _p("time_max"), _p("traffic_source", True, enum=TRAFFIC_SOURCES)],
    "calendar.create_event": [
        _p("event_name", True), _p("participant_email", True), _p("event_start", True),
        _p("duration", True, STRNUM)],
    "calendar.delete_event": [_p("event_id", True)],
    "calendar.get_event_information_by_id": [_p("event_id", True), _p("field", False, enum=CAL_FIELDS)],
    "calendar.search_events": [_p("query"), _p("time_min"), _p("time_max")],
    "calendar.update_event": [
        _p("event_id", True), _p("field", True, enum=CAL_UPDATABLE), _p("new_value", True, STRNUM)],
    "company_directory.find_email_address": [_p("name", True)],
    "customer_relationship_manager.add_customer": [
        _p("customer_name", True), _p("assigned_to_email", True),
        _p("status", True, enum=CRM_STATUSES), _p("customer_email"), _p("customer_phone", False, STRNUM),
        _p("last_contact_date"), _p("product_interest", False, enum=CRM_PRODUCTS), _p("notes"),
        _p("follow_up_by")],
    "customer_relationship_manager.delete_customer": [_p("customer_id", True)],
    "customer_relationship_manager.search_customers": [
        _p("customer_name"), _p("customer_email"), _p("product_interest"), _p("status"),
        _p("assigned_to_email"), _p("last_contact_date_min"), _p("last_contact_date_max"),
        _p("follow_up_by_min"), _p("follow_up_by_max")],
    "customer_relationship_manager.update_customer": [
        _p("customer_id", True), _p("field", True, enum=CRM_UPDATABLE), _p("new_value", True, STRNUM)],
    "email.delete_email": [_p("email_id", True)],
    "email.forward_email": [_p("email_id", True), _p("recipient", True)],
    "email.get_email_information_by_id": [
        _p("email_id", True), _p("field", False, enum=list(EMAIL_FIELD_ALIASES))],
    "email.reply_email": [_p("email_id", True), _p("body", True)],
    "email.search_emails": [_p("query"), _p("date_min"), _p("date_max")],
    "email.send_email": [_p("recipient", True), _p("subject", True), _p("body", True)],
    "project_management.create_task": [
        _p("task_name", True), _p("assigned_to_email", True), _p("list_name", True, enum=PM_LISTS),
        _p("due_date", True), _p("board", True, enum=PM_BOARDS)],
    "project_management.delete_task": [_p("task_id", True)],
    "project_management.get_task_information_by_id": [
        _p("task_id", True), _p("field", False, enum=PM_FIELDS)],
    "project_management.search_tasks": [
        _p("task_name"), _p("assigned_to_email"), _p("list_name"), _p("due_date"), _p("board")],
    "project_management.update_task": [
        _p("task_id", True), _p("field", True, enum=PM_UPDATABLE), _p("new_value", True, STRNUM)],
}


def _validate(tool: str, args) -> dict:
    params = TOOL_PARAMS[tool]
    if args is None:
        args = {}
    if not isinstance(args, dict):
        raise ToolError("Arguments must be a JSON object mapping parameter names to values.")
    names = [p["name"] for p in params]
    unknown = [k for k in args if k not in names]
    if unknown:
        raise ToolError(
            f"Unexpected argument(s) for {tool}: {', '.join(map(str, unknown))}. "
            f"Valid parameters: {', '.join(names)}.")
    clean = {}
    for p in params:
        name = p["name"]
        v = args.get(name)
        if v is None:
            if p["required"]:
                raise ToolError(f"Missing required argument '{name}'.")
            continue
        if isinstance(v, bool):
            raise ToolError(f"Argument '{name}' must be a string.")
        if isinstance(v, (int, float)) and p["kind"] == STRNUM:
            v = str(v)
        if not isinstance(v, str):
            raise ToolError(f"Argument '{name}' must be a string.")
        if v.strip() == "":
            if p["required"]:
                raise ToolError(f"Argument '{name}' must not be empty.")
            continue
        if p["enum"] is not None and v not in p["enum"]:
            raise ToolError(
                f"Invalid value '{v}' for '{name}'. Must be one of: "
                + ", ".join(f'"{e}"' for e in p["enum"]) + ".")
        clean[name] = v
    return clean


# --------------------------------------------------------------------------------------
# environment
# --------------------------------------------------------------------------------------
class Env:
    def __init__(self, pre_states_dir: str | None = None):
        self._dir = pre_states_dir or os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES
        self._loaded = False
        self.task_id = None
        self.now = DEFAULT_NOW

    # ---------------- lifecycle ----------------
    def _task_file(self, task_id: str) -> str:
        rel = TASK_FILES.get(task_id)
        if rel is None:
            index_path = os.path.join(os.path.dirname(os.path.abspath(self._dir)), "pre_state_index.json")
            try:
                with open(index_path, "r", encoding="utf-8") as f:
                    rel = json.load(f).get(task_id)
            except (OSError, ValueError):
                rel = None
        if rel is None:
            raise ValueError(f"unknown task id {task_id!r}")
        return os.path.join(self._dir, os.path.basename(rel))

    def reset(self, task_id: str) -> None:
        path = self._task_file(task_id)
        with open(path, "r", encoding="utf-8") as f:
            pre = json.load(f)
        self.task_id = task_id
        self.now = TASK_NOW.get(task_id, DEFAULT_NOW)
        self._pre = pre
        self._tables = {}
        self._columns = {}
        self._seed_ids = {}
        for t, idcol in ID_COLUMNS.items():
            tab = pre[t]
            self._columns[t] = list(tab["columns"])
            rows = {}
            for rid in sorted(tab["seed"]):
                rows[rid] = copy.deepcopy(tab["seed"][rid])
            self._seed_ids[t] = set(tab["seed"])
            self._tables[t] = rows
            for extra in tab.get("new") or []:  # (empty in every shipped pre-state)
                row = copy.deepcopy(extra)
                nid = self._next_id(t)
                row[idcol] = nid
                rows[nid] = row
        self._readonly = {k: copy.deepcopy(pre[k]) for k in ("analytics_data", "directory_emails")}
        self._plots_columns = list(pre.get("plots_data", {}).get("columns", ["file_path"]))
        self._plots = list(pre.get("plots_data", {}).get("file_paths", []))
        self._loaded = True

    def state(self) -> dict:
        if not self._loaded:
            return {}
        out = {}
        for k, v in self._readonly.items():
            out[k] = copy.deepcopy(v)
        for t, idcol in ID_COLUMNS.items():
            seed, new = {}, []
            for rid, row in self._tables[t].items():
                full = {c: row.get(c) for c in self._columns[t]}
                for c, v in row.items():
                    if c not in full:
                        full[c] = v
                if rid in self._seed_ids[t]:
                    seed[rid] = copy.deepcopy(full)
                else:
                    r = copy.deepcopy(full)
                    r.pop(idcol, None)
                    new.append(r)
            new.sort(key=lambda r: json.dumps(r, sort_keys=True))
            out[t] = {"columns": list(self._columns[t]), "seed": seed, "new": new}
        out["plots_data"] = {"columns": list(self._plots_columns), "file_paths": list(self._plots)}
        return {k: out[k] for k in sorted(out)}

    def call(self, tool: str, args: dict) -> dict:
        try:
            shown_args = copy.deepcopy(args) if isinstance(args, dict) else args
            json.dumps(shown_args)
        except Exception:
            shown_args = repr(args)
        entry = {"tool": tool, "args": shown_args, "ok": False, "result": None, "error": None}
        try:
            if not isinstance(tool, str) or tool not in TOOL_PARAMS:
                entry["error"] = f"unknown tool '{tool}'"
                return entry
            if not self._loaded:
                entry["error"] = "environment not initialised: call reset(task_id) first"
                return entry
            clean = _validate(tool, args)
            handler = getattr(self, "_t_" + tool.replace(".", "__"))
            result = handler(**clean)
            json.dumps(result)
            entry["ok"] = True
            entry["result"] = result
        except ToolError as e:
            entry["error"] = str(e)
        except Exception as e:  # never crash
            entry["error"] = f"internal error: {type(e).__name__}: {e}"
        return entry

    # ---------------- shared ----------------
    def _next_id(self, table: str) -> str:
        ids = [int(i) for i in self._tables[table] if str(i).isdigit()]
        return str((max(ids) + 1) if ids else 0).zfill(8)

    def _get(self, table: str, rid: str, what: str):
        row = self._tables[table].get(rid.strip())
        if row is None:
            raise ToolError(f"{what} not found.")
        return row

    def _directory_email(self, email: str) -> str:
        e = email.strip().lower()
        if e not in DIRECTORY:
            raise ToolError(
                f"Assignee email '{email}' not valid. Please choose from the list of team members "
                "(use company_directory.find_email_address).")
        return e

    # ---------------- analytics ----------------
    def _analytics_rows(self, time_min, time_max):
        lo = _parse_date(time_min, "time_min") if time_min else None
        hi = _parse_date(time_max, "time_max") if time_max else None
        rows = []
        for r in ANALYTICS_ROWS:
            d = r["date_of_visit"]
            if lo and d < lo:
                continue
            if hi and d > hi:
                continue
            rows.append(r)
        return rows

    @staticmethod
    def _by_day(rows):
        days = {}
        for r in rows:
            days.setdefault(r["date_of_visit"], []).append(r)
        return {d: days[d] for d in sorted(days)}

    def _t_analytics__create_plot(self, time_min, time_max, value_to_plot, plot_type=None):
        _parse_date(time_min, "time_min")
        _parse_date(time_max, "time_max")
        if plot_type:
            path = f"plots/{time_min}_{time_max}_{value_to_plot}_{plot_type}.png"
        else:
            path = f"plots/{time_min}_{time_max}_{value_to_plot}.png"
        self._plots.append(path)
        return path

    def _t_analytics__engaged_users_count(self, time_min=None, time_max=None):
        days = self._by_day(self._analytics_rows(time_min, time_max))
        return {d: sum(1 for r in rs if r["user_engaged"] == "True") for d, rs in days.items()}

    def _t_analytics__get_average_session_duration(self, time_min=None, time_max=None):
        days = self._by_day(self._analytics_rows(time_min, time_max))
        return {d: round(sum(float(r["session_duration_seconds"]) for r in rs) / len(rs), 2)
                for d, rs in days.items()}

    def _t_analytics__get_visitor_information_by_id(self, visitor_id):
        vid = visitor_id.strip()
        if vid.isdigit():
            vid = vid.zfill(3)
        for r in ANALYTICS_ROWS:
            if r["visitor_id"] == vid:
                return dict(r)
        raise ToolError("Visitor not found.")

    def _t_analytics__total_visits_count(self, time_min=None, time_max=None):
        days = self._by_day(self._analytics_rows(time_min, time_max))
        return {d: len(rs) for d, rs in days.items()}

    def _t_analytics__traffic_source_count(self, traffic_source, time_min=None, time_max=None):
        days = self._by_day(self._analytics_rows(time_min, time_max))
        return {d: sum(1 for r in rs if r["traffic_source"] == traffic_source) for d, rs in days.items()}

    # ---------------- calendar ----------------
    def _t_calendar__create_event(self, event_name, participant_email, event_start, duration):
        if not _looks_like_email(participant_email):
            raise ToolError("Invalid participant email address.")
        eid = self._next_id("calendar_events")
        self._tables["calendar_events"][eid] = {
            "duration": duration,
            "event_id": eid,
            "event_name": event_name,
            "event_start": event_start,
            "participant_email": participant_email.lower(),
        }
        return eid

    def _t_calendar__delete_event(self, event_id):
        self._get("calendar_events", event_id, "Event")
        del self._tables["calendar_events"][event_id.strip()]
        return "Event deleted successfully."

    def _t_calendar__get_event_information_by_id(self, event_id, field=None):
        row = self._get("calendar_events", event_id, "Event")
        if field is None:
            return _plain_row(row)
        return {field: _plain(row.get(field))}

    def _t_calendar__search_events(self, query=None, time_min=None, time_max=None):
        lo = _parse_datetime(time_min, "time_min") if time_min else None
        hi = _parse_datetime(time_max, "time_max", end_of_day=True) if time_max else None
        terms = _query_terms(query or "")
        hits = []
        for row in self._tables["calendar_events"].values():
            hay = f"{row.get('event_name') or ''} {row.get('participant_email') or ''}".lower()
            if not all(t in hay for t in terms):
                continue
            start = _stored_datetime(row.get("event_start"))
            if lo is not None or hi is not None:
                if start is None:
                    continue
                try:
                    minutes = float(str(row.get("duration")))
                except ValueError:
                    minutes = 0.0
                end = start + _dt.timedelta(minutes=minutes)
                if lo is not None and end < lo:
                    continue
                if hi is not None and start > hi:
                    continue
            hits.append(row)
        hits.sort(key=lambda r: (_stored_datetime(r.get("event_start")) or _dt.datetime.max, r["event_id"]))
        return [_plain_row(r) for r in hits[:SEARCH_EVENTS_LIMIT]]

    def _t_calendar__update_event(self, event_id, field, new_value):
        row = self._get("calendar_events", event_id, "Event")
        if field == "participant_email":
            if not _looks_like_email(new_value):
                raise ToolError("Invalid participant email address.")
            new_value = new_value.lower()
        row[field] = new_value
        return "Event updated successfully."

    # ---------------- company directory ----------------
    def _t_company_directory__find_email_address(self, name):
        n = name.strip().lower()
        parts = [p for p in re.split(r"[\s._]+", n) if p]
        out = []
        for addr in DIRECTORY:
            local = addr.split("@")[0]
            if n in addr or (parts and all(p in local for p in parts)):
                out.append(addr)
        return out

    # ---------------- CRM ----------------
    def _t_customer_relationship_manager__add_customer(
            self, customer_name, assigned_to_email, status, customer_email=None, customer_phone=None,
            last_contact_date=None, product_interest=None, notes=None, follow_up_by=None):
        assigned = self._directory_email(assigned_to_email)
        cid = self._next_id("crm_data")
        self._tables["crm_data"][cid] = {
            "assigned_to_email": assigned,
            "customer_email": customer_email.lower() if customer_email else None,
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
        del self._tables["crm_data"][customer_id.strip()]
        return "Customer deleted successfully."

    def _t_customer_relationship_manager__search_customers(self, **kw):
        if not kw:
            raise ToolError("No search parameters provided. Please provide at least one parameter.")
        for k in ("last_contact_date_min", "last_contact_date_max", "follow_up_by_min", "follow_up_by_max"):
            if k in kw:
                kw[k] = _parse_date(kw[k], k)
        hits = []
        for row in self._tables["crm_data"].values():
            ok = True
            for k in ("customer_name", "customer_email", "assigned_to_email"):
                if k in kw and kw[k].strip().lower() not in str(row.get(k) or "").lower():
                    ok = False
            for k in ("product_interest", "status"):
                if k in kw and _norm_token(kw[k]) not in _norm_token(str(row.get(k) or "")):
                    ok = False
            for k, col, op in (("last_contact_date_min", "last_contact_date", "ge"),
                               ("last_contact_date_max", "last_contact_date", "le"),
                               ("follow_up_by_min", "follow_up_by", "ge"),
                               ("follow_up_by_max", "follow_up_by", "le")):
                if k in kw:
                    v = row.get(col)
                    if not isinstance(v, str):
                        ok = False
                    elif op == "ge" and not v >= kw[k]:
                        ok = False
                    elif op == "le" and not v <= kw[k]:
                        ok = False
            if ok:
                hits.append(row)
        return [_plain_row(r) for r in hits[:SEARCH_CUSTOMERS_LIMIT]]

    def _t_customer_relationship_manager__update_customer(self, customer_id, field, new_value):
        row = self._get("crm_data", customer_id, "Customer")
        if field == "status" and new_value not in CRM_STATUSES:
            raise ToolError("Status not valid. Please choose from: " + ", ".join(f"'{s}'" for s in CRM_STATUSES))
        if field == "product_interest" and new_value not in CRM_PRODUCTS:
            raise ToolError("Product interest not valid. Please choose from: "
                            + ", ".join(f"'{s}'" for s in CRM_PRODUCTS))
        if field == "assigned_to_email":
            new_value = self._directory_email(new_value)
        if field == "customer_email":
            new_value = new_value.lower()
        row[field] = new_value
        return "Customer updated successfully."

    # ---------------- email ----------------
    def _add_email(self, recipient, subject, body):
        if not _looks_like_email(recipient):
            raise ToolError("Invalid recipient email address.")
        eid = self._next_id("emails")
        self._tables["emails"][eid] = {
            "body": body,
            "email_id": eid,
            "inbox/outbox": "outbox",
            "sender/recipient": recipient.lower(),
            "sent_datetime": {"$type": "Timestamp", "value": self.now},
            "subject": subject,
        }
        return eid

    def _t_email__delete_email(self, email_id):
        self._get("emails", email_id, "Email")
        del self._tables["emails"][email_id.strip()]
        return "Email deleted successfully."

    def _t_email__forward_email(self, email_id, recipient):
        src = self._get("emails", email_id, "Email")
        self._add_email(recipient, "FW: " + str(src.get("subject") or ""), src.get("body"))
        return "Email forwarded successfully."

    def _t_email__get_email_information_by_id(self, email_id, field=None):
        row = self._get("emails", email_id, "Email")
        if field is None:
            return _plain_row(row)
        return {field: _plain(row.get(EMAIL_FIELD_ALIASES[field]))}

    def _t_email__reply_email(self, email_id, body):
        src = self._get("emails", email_id, "Email")
        self._add_email(str(src.get("sender/recipient") or ""), src.get("subject"), body)
        return "Email replied successfully."

    def _t_email__search_emails(self, query=None, date_min=None, date_max=None):
        lo = _parse_date(date_min, "date_min") if date_min else None
        hi = _parse_date(date_max, "date_max") if date_max else None
        terms = _query_terms(query or "")
        hits = []
        for row in self._tables["emails"].values():
            hay = f"{row.get('subject') or ''} {row.get('body') or ''} {row.get('sender/recipient') or ''}".lower()
            if not all(t in hay for t in terms):
                continue
            sent = _stored_datetime(row.get("sent_datetime"))
            if lo or hi:
                if sent is None:
                    continue
                d = sent.date().isoformat()
                if lo and d < lo:
                    continue
                if hi and d > hi:
                    continue
            hits.append((sent or _dt.datetime.min, row["email_id"], row))
        hits.sort(key=lambda x: (x[0], x[1]), reverse=True)
        return [_plain_row(h[2]) for h in hits[:SEARCH_EMAILS_LIMIT]]

    def _t_email__send_email(self, recipient, subject, body):
        self._add_email(recipient, subject, body)
        return "Email sent successfully."

    # ---------------- project management ----------------
    def _t_project_management__create_task(self, task_name, assigned_to_email, list_name, due_date, board):
        assigned = self._directory_email(assigned_to_email)
        tid = self._next_id("project_tasks")
        self._tables["project_tasks"][tid] = {
            "assigned_to_email": assigned,
            "board": board,
            "due_date": due_date,
            "list_name": list_name,
            "task_id": tid,
            "task_name": task_name,
        }
        return tid

    def _t_project_management__delete_task(self, task_id):
        self._get("project_tasks", task_id, "Task")
        del self._tables["project_tasks"][task_id.strip()]
        return "Task deleted successfully."

    def _t_project_management__get_task_information_by_id(self, task_id, field=None):
        row = self._get("project_tasks", task_id, "Task")
        if field is None:
            return _plain_row(row)
        return {field: _plain(row.get(field))}

    def _t_project_management__search_tasks(self, **kw):
        if not kw:
            raise ToolError("No search parameters provided. Please provide at least one parameter.")
        hits = []
        for row in self._tables["project_tasks"].values():
            ok = True
            for k in ("task_name", "assigned_to_email", "due_date"):
                if k in kw and kw[k].strip().lower() not in str(row.get(k) or "").lower():
                    ok = False
            for k in ("list_name", "board"):
                if k in kw and _norm_token(kw[k]) not in _norm_token(str(row.get(k) or "")):
                    ok = False
            if ok:
                hits.append(row)
        return [_plain_row(r) for r in hits[:SEARCH_TASKS_LIMIT]]

    def _t_project_management__update_task(self, task_id, field, new_value):
        row = self._get("project_tasks", task_id, "Task")
        if field == "list_name" and new_value not in PM_LISTS:
            raise ToolError("List not valid. Please choose from: " + ", ".join(f"'{s}'" for s in PM_LISTS))
        if field == "board" and new_value not in PM_BOARDS:
            raise ToolError("Board not valid. Please choose from: " + ", ".join(f"'{s}'" for s in PM_BOARDS))
        if field == "assigned_to_email":
            new_value = self._directory_email(new_value)
        row[field] = new_value
        return "Task updated successfully."
