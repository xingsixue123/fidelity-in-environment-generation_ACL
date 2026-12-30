"""Simulated workplace environment (email, calendar, CRM, analytics, project management).

Usage:
    env = Env()
    env.reset("calendar/001")
    env.call("calendar.search_events", {"query": "sam"})
    env.state()

Python 3.12 standard library only.  Deterministic: "now" comes from the task (all tasks
in this benchmark say 2023-11-30 00:00:00), never from the wall clock.
See DECISIONS.md for the interpretation choices.
"""
from __future__ import annotations

import copy
import datetime as _dt
import json
import os
import re

# --------------------------------------------------------------------------------------
# Locations / task metadata
# --------------------------------------------------------------------------------------
DEFAULT_PRE_STATES = (
    "<data>/pre_states"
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
# task id -> pre-state file (copy of spec/pre_state_index.json)
PRE_STATE_INDEX = {tid: "pre_states/state_000.json" for tid in _TASK_IDS}

# Every task statement says: "Today's date is Thursday, 2023-11-30 and the current time is 00:00:00."
DEFAULT_NOW = "2023-11-30 00:00:00"
TASK_NOW = {tid: DEFAULT_NOW for tid in _TASK_IDS}

# Company directory.  The pre-state only stores {"rows": 20, "sha256": ...}; these are the 20
# @atlas.com addresses that occur in the pre-state (exactly 20, matching the row count).
DIRECTORY = [
    "aisha.chen@atlas.com", "akira.sato@atlas.com", "amir.ali@atlas.com",
    "anaya.patel@atlas.com", "carlos.rodriguez@atlas.com", "chenwei.zhang@atlas.com",
    "dmitri.ivanov@atlas.com", "fatima.khan@atlas.com", "jinsoo.kim@atlas.com",
    "kofi.mensah@atlas.com", "leila.azizi@atlas.com", "lena.schmidt@atlas.com",
    "luis.ortiz@atlas.com", "nadia.moreau@atlas.com", "nia.johnson@atlas.com",
    "olga.petrova@atlas.com", "raj.patel@atlas.com", "santiago.martinez@atlas.com",
    "sofia.santos@atlas.com", "yuki.tanaka@atlas.com",
]

# --------------------------------------------------------------------------------------
# Enumerations
# --------------------------------------------------------------------------------------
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

TABLE_COLUMNS = {
    "calendar_events": ["event_id", "event_name", "participant_email", "event_start", "duration"],
    "crm_data": ["customer_id", "assigned_to_email", "customer_name", "customer_email",
                 "customer_phone", "last_contact_date", "product_interest", "status",
                 "follow_up_by", "notes"],
    "emails": ["email_id", "inbox/outbox", "sender/recipient", "subject", "sent_datetime", "body"],
    "project_tasks": ["task_id", "task_name", "assigned_to_email", "list_name", "due_date", "board"],
}
TABLE_ID = {t: cols[0] for t, cols in TABLE_COLUMNS.items()}


# --------------------------------------------------------------------------------------
# Deterministic synthetic analytics data
# --------------------------------------------------------------------------------------
class _Rng:
    """splitmix64: tiny deterministic PRNG independent of the `random` module."""

    _M = (1 << 64) - 1

    def __init__(self, seed: int):
        self.s = seed & self._M

    def next(self) -> int:
        self.s = (self.s + 0x9E3779B97F4A7C15) & self._M
        z = self.s
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & self._M
        z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & self._M
        return z ^ (z >> 31)

    def randint(self, a: int, b: int) -> int:
        return a + self.next() % (b - a + 1)

    def random(self) -> float:
        return (self.next() >> 11) / float(1 << 53)


ANALYTICS_FIRST_DAY = _dt.date(2023, 8, 1)
ANALYTICS_LAST_DAY = _dt.date(2023, 11, 29)
# Facts the reference solutions reveal about the (unshipped) analytics table; the synthetic
# data is built to reproduce them exactly.
_FIXED_COUNTS = {"2023-10-24": 21, "2023-11-16": 10}
_FIXED_AVG_X100 = {  # daily average session duration * 100
    "2023-10-17": 1530, "2023-11-16": 4186, "2023-11-27": 2230,
    "2023-11-28": 2030, "2023-11-29": 2050,
}
_ZERO_ENGAGED_DAYS = {"2023-10-11"}
_CAP_FROM = "2023-10-03"  # from this day on, non-fixed daily averages stay <= 40.0 s
_TOTAL_ROWS = 1000


def _build_analytics_rows() -> list:
    rng = _Rng(20231130)
    days = []
    d = ANALYTICS_FIRST_DAY
    while d <= ANALYTICS_LAST_DAY:
        days.append(d.isoformat())
        d += _dt.timedelta(days=1)
    counts = {}
    for day in days:
        counts[day] = _FIXED_COUNTS.get(day, 6 + rng.randint(0, 5))
    free = [day for day in days if day not in _FIXED_COUNTS]
    diff = _TOTAL_ROWS - sum(counts.values())
    guard = 0
    while diff != 0 and guard < 100000:
        guard += 1
        day = free[rng.randint(0, len(free) - 1)]
        if diff > 0 and counts[day] < 20:
            counts[day] += 1
            diff -= 1
        elif diff < 0 and counts[day] > 6:
            counts[day] -= 1
            diff += 1

    rows = []
    for day in days:
        n = counts[day]
        if day in _FIXED_AVG_X100:
            target_x100 = _FIXED_AVG_X100[day]
            total_tenths = target_x100 * n // 10
            avg_tenths = target_x100 // 10
            lo, hi = max(10, int(avg_tenths * 0.5)), int(avg_tenths * 1.5)
            while True:
                vals = [rng.randint(lo, hi) for _ in range(n - 1)]
                last = total_tenths - sum(vals)
                if lo <= last <= hi:
                    vals.append(last)
                    break
        else:
            for _ in range(200):
                vals = [rng.randint(20, 600) for _ in range(n)]
                if day < _CAP_FROM or sum(vals) <= 400 * n:
                    break
            else:  # pragma: no cover - extremely unlikely
                vals = [min(v, 400) for v in vals]
        for v in vals:
            src_r = rng.random()
            if src_r < 0.35:
                source = "search engine"
            elif src_r < 0.60:
                source = "direct"
            elif src_r < 0.80:
                source = "social media"
            else:
                source = "referral"
            engaged = (day not in _ZERO_ENGAGED_DAYS) and rng.random() < 0.4
            rows.append({
                "date_of_visit": day,
                "visitor_id": "",
                "page_views": str(rng.randint(1, 12)),
                "session_duration_seconds": f"{v // 10}.{v % 10}",
                "traffic_source": source,
                "user_engaged": "True" if engaged else "False",
            })
    for i, r in enumerate(rows):
        r["visitor_id"] = f"{i:03d}"
    return rows


ANALYTICS_ROWS = _build_analytics_rows()


# --------------------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------------------
class ToolError(Exception):
    pass


_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+$")


def _enum_key(s: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[-_]", " ", s.strip().lower()))


def _parse_date(s: str) -> _dt.date | None:
    try:
        if len(s) != 10:
            return None
        return _dt.datetime.strptime(s, "%Y-%m-%d").date()
    except (ValueError, TypeError):
        return None


def _parse_datetime(s: str) -> _dt.datetime | None:
    try:
        if len(s) != 19:
            return None
        return _dt.datetime.strptime(s, "%Y-%m-%d %H:%M:%S")
    except (ValueError, TypeError):
        return None


def _fmt_dt(d: _dt.datetime) -> str:
    return d.strftime("%Y-%m-%d %H:%M:%S")


def _sorted_record(rec: dict) -> dict:
    """Seed records in the pre-state are stored with alphabetically sorted keys."""
    return {k: rec[k] for k in sorted(rec)}


def _ordered(rec: dict, table: str) -> dict:
    cols = TABLE_COLUMNS[table]
    out = {c: rec.get(c) for c in cols}
    for k, v in rec.items():
        if k not in out:
            out[k] = v
    return out


# Parameter kinds understood by the validator.
#   text      any non-empty string
#   date      YYYY-MM-DD
#   datetime  YYYY-MM-DD HH:MM:SS
#   email     something@something
#   id8       8-digit id; digit strings shorter than 8 are zero-padded
#   minutes   positive whole number of minutes
#   enum      one of `values` (case / '-' / '_' insensitive, canonicalised)
def _P(kind: str, required: bool = False, values=None) -> dict:
    return {"kind": kind, "required": required, "values": values}


TOOL_SPECS: dict[str, dict] = {
    "analytics.create_plot": {
        "time_min": _P("date", True), "time_max": _P("date", True),
        "value_to_plot": _P("enum", True, PLOT_VALUES), "plot_type": _P("enum", True, PLOT_TYPES),
    },
    "analytics.engaged_users_count": {"time_min": _P("date"), "time_max": _P("date")},
    "analytics.get_average_session_duration": {"time_min": _P("date"), "time_max": _P("date")},
    "analytics.get_visitor_information_by_id": {"visitor_id": _P("visitor", True)},
    "analytics.total_visits_count": {"time_min": _P("date"), "time_max": _P("date")},
    "analytics.traffic_source_count": {
        "time_min": _P("date"), "time_max": _P("date"),
        "traffic_source": _P("enum", True, TRAFFIC_SOURCES),
    },
    "calendar.create_event": {
        "event_name": _P("text", True), "participant_email": _P("email", True),
        "event_start": _P("datetime", True), "duration": _P("minutes", True),
    },
    "calendar.delete_event": {"event_id": _P("id8", True)},
    "calendar.get_event_information_by_id": {
        "event_id": _P("id8", True),
        "field": _P("enum", False, ["event_id", "event_name", "participant_email", "event_start", "duration"]),
    },
    "calendar.search_events": {"query": _P("text"), "time_min": _P("datetime"), "time_max": _P("datetime")},
    "calendar.update_event": {
        "event_id": _P("id8", True),
        "field": _P("enum", True, ["event_name", "participant_email", "event_start", "duration"]),
        "new_value": _P("text", True),
    },
    "company_directory.find_email_address": {"name": _P("text", True)},
    "customer_relationship_manager.add_customer": {
        "customer_name": _P("text", True), "assigned_to_email": _P("email", True),
        "status": _P("enum", True, CRM_STATUSES), "customer_email": _P("email"),
        "customer_phone": _P("text"), "last_contact_date": _P("date"),
        "product_interest": _P("enum", False, CRM_PRODUCTS), "notes": _P("text"),
        "follow_up_by": _P("date"),
    },
    "customer_relationship_manager.delete_customer": {"customer_id": _P("id8", True)},
    "customer_relationship_manager.search_customers": {
        "customer_name": _P("text"), "customer_email": _P("text"),
        "product_interest": _P("enum", False, CRM_PRODUCTS), "status": _P("enum", False, CRM_STATUSES),
        "assigned_to_email": _P("text"), "last_contact_date_min": _P("date"),
        "last_contact_date_max": _P("date"), "follow_up_by_min": _P("date"),
        "follow_up_by_max": _P("date"),
    },
    "customer_relationship_manager.update_customer": {
        "customer_id": _P("id8", True),
        "field": _P("enum", True, ["customer_name", "assigned_to_email", "customer_email",
                                   "customer_phone", "last_contact_date", "product_interest",
                                   "status", "notes", "follow_up_by"]),
        "new_value": _P("text", True),
    },
    "email.delete_email": {"email_id": _P("id8", True)},
    "email.forward_email": {"email_id": _P("id8", True), "recipient": _P("email", True)},
    "email.get_email_information_by_id": {
        "email_id": _P("id8", True),
        "field": _P("enum", False, ["email_id", "sender", "subject", "sent_date", "body",
                                    "inbox/outbox", "sender/recipient", "sent_datetime"]),
    },
    "email.reply_email": {"email_id": _P("id8", True), "body": _P("text", True)},
    "email.search_emails": {"query": _P("text"), "date_min": _P("date"), "date_max": _P("date")},
    "email.send_email": {"recipient": _P("email", True), "subject": _P("text", True), "body": _P("text", True)},
    "project_management.create_task": {
        "task_name": _P("text", True), "assigned_to_email": _P("email", True),
        "list_name": _P("enum", True, PM_LISTS), "due_date": _P("date", True),
        "board": _P("enum", True, PM_BOARDS),
    },
    "project_management.delete_task": {"task_id": _P("id8", True)},
    "project_management.get_task_information_by_id": {
        "task_id": _P("id8", True),
        "field": _P("enum", False, ["task_id", "task_name", "assigned_to_email", "list_name", "due_date", "board"]),
    },
    "project_management.search_tasks": {
        "task_name": _P("text"), "assigned_to_email": _P("text"),
        "list_name": _P("enum", False, PM_LISTS), "due_date": _P("date"),
        "board": _P("enum", False, PM_BOARDS),
    },
    "project_management.update_task": {
        "task_id": _P("id8", True),
        "field": _P("enum", True, ["task_name", "assigned_to_email", "list_name", "due_date", "board"]),
        "new_value": _P("text", True),
    },
}

# Kinds of the values written by the generic update tools, per field.
_UPDATE_KINDS = {
    "calendar_events": {
        "event_name": _P("text"), "participant_email": _P("email"),
        "event_start": _P("datetime"), "duration": _P("minutes"),
    },
    "crm_data": {
        "customer_name": _P("text"), "assigned_to_email": _P("email"), "customer_email": _P("email"),
        "customer_phone": _P("text"), "last_contact_date": _P("date"),
        "product_interest": _P("enum", False, CRM_PRODUCTS), "status": _P("enum", False, CRM_STATUSES),
        "notes": _P("text"), "follow_up_by": _P("date"),
    },
    "project_tasks": {
        "task_name": _P("text"), "assigned_to_email": _P("email"),
        "list_name": _P("enum", False, PM_LISTS), "due_date": _P("date"),
        "board": _P("enum", False, PM_BOARDS),
    },
}


def _check_value(name: str, value, spec: dict):
    """Validate/canonicalise one (already string) value. Raises ToolError."""
    kind = spec["kind"]
    if kind == "text":
        return value
    if kind == "date":
        v = value.strip()
        if _parse_date(v) is None:
            raise ToolError(f"invalid value for '{name}': {value!r} (expected format YYYY-MM-DD)")
        return v
    if kind == "datetime":
        v = value.strip()
        if _parse_datetime(v) is None:
            raise ToolError(f"invalid value for '{name}': {value!r} (expected format YYYY-MM-DD HH:MM:SS)")
        return v
    if kind == "email":
        v = value.strip()
        if not _EMAIL_RE.match(v):
            raise ToolError(f"invalid email address for '{name}': {value!r}")
        return v
    if kind == "id8":
        v = value.strip()
        if v.isdigit() and len(v) < 8:
            v = v.zfill(8)
        return v
    if kind == "visitor":
        v = value.strip()
        if v.isdigit() and len(v) < 3:
            v = v.zfill(3)
        return v
    if kind == "minutes":
        v = value.strip()
        try:
            f = float(v)
        except ValueError:
            raise ToolError(f"invalid value for '{name}': {value!r} (expected a whole number of minutes)")
        if f != f or f <= 0 or f != int(f) or f > 24 * 60 * 31:
            raise ToolError(f"invalid value for '{name}': {value!r} (expected a positive whole number of minutes)")
        return str(int(f))
    if kind == "enum":
        key = _enum_key(value)
        for allowed in spec["values"]:
            if _enum_key(allowed) == key:
                return allowed
        allowed_s = ", ".join(f'"{a}"' for a in spec["values"])
        raise ToolError(f"invalid value for '{name}': {value!r}. Must be one of: {allowed_s}")
    raise ToolError(f"internal: unknown kind {kind}")  # pragma: no cover


def _validate_args(tool: str, args) -> dict:
    spec = TOOL_SPECS[tool]
    if args is None:
        args = {}
    if not isinstance(args, dict):
        raise ToolError("arguments must be a JSON object")
    unknown = [k for k in args if k not in spec]
    if unknown:
        raise ToolError(
            f"unexpected argument(s) for {tool}: {', '.join(repr(str(k)) for k in unknown)}. "
            f"Allowed: {', '.join(spec)}"
        )
    out = {}
    for name, pspec in spec.items():
        v = args.get(name)
        if isinstance(v, bool):
            raise ToolError(f"argument '{name}' must be a string")
        if isinstance(v, float):
            if v != v or v in (float("inf"), float("-inf")):
                raise ToolError(f"argument '{name}' must be a string")
            v = str(int(v)) if v == int(v) else str(v)
        elif isinstance(v, int):
            v = str(v)
        if v is not None and not isinstance(v, str):
            raise ToolError(f"argument '{name}' must be a string")
        if v is None or v.strip() == "":
            if pspec["required"]:
                raise ToolError(f"missing required argument '{name}'")
            continue
        out[name] = _check_value(name, v, pspec)
    return out


# --------------------------------------------------------------------------------------
# The environment
# --------------------------------------------------------------------------------------
class Env:
    def __init__(self, pre_states_dir: str | None = None):
        self.pre_states_dir = pre_states_dir or os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES
        self._cache: dict[str, dict] = {}
        self._state: dict | None = None
        self._high_water: dict[str, int] = {}
        self.task_id: str | None = None
        self.now = _parse_datetime(DEFAULT_NOW)

    # ---------------------------------------------------------------- lifecycle
    def _pre_state_path(self, task_id: str) -> str:
        rel = PRE_STATE_INDEX.get(task_id)
        if rel is None:
            idx_path = os.path.join(os.path.dirname(os.path.abspath(self.pre_states_dir)), "pre_state_index.json")
            try:
                with open(idx_path, encoding="utf-8") as f:
                    rel = json.load(f).get(task_id)
            except (OSError, ValueError):
                rel = None
        if rel is None:
            raise ValueError(f"unknown task id {task_id!r}")
        return os.path.join(self.pre_states_dir, os.path.basename(rel))

    def reset(self, task_id: str) -> None:
        path = self._pre_state_path(task_id)
        if path not in self._cache:
            with open(path, encoding="utf-8") as f:
                self._cache[path] = json.load(f)
        self._state = copy.deepcopy(self._cache[path])
        for table in TABLE_COLUMNS:
            t = self._state.setdefault(table, {})
            t.setdefault("columns", list(TABLE_COLUMNS[table]))
            if not isinstance(t.get("seed"), dict):
                t["seed"] = {}
            if not isinstance(t.get("new"), list):
                t["new"] = []
        plots = self._state.setdefault("plots_data", {"columns": ["file_path"], "file_paths": []})
        if not isinstance(plots.get("file_paths"), list):
            plots["file_paths"] = []
        self._high_water = {}
        for table in TABLE_COLUMNS:  # remember the highest id of the pre-state
            self._high_water[table] = int(self._next_id(table)) - 1
        self.task_id = task_id
        self.now = _parse_datetime(TASK_NOW.get(task_id, DEFAULT_NOW)) or _parse_datetime(DEFAULT_NOW)

    def state(self) -> dict:
        if self._state is None:
            return {}
        return copy.deepcopy(self._state)

    def call(self, tool: str, args: dict) -> dict:
        try:
            echo = copy.deepcopy(args) if isinstance(args, dict) else args
            json.dumps(echo)
        except Exception:
            echo = repr(args)
        entry = {"tool": tool, "args": echo, "ok": False, "result": None, "error": None}
        try:
            if not isinstance(tool, str) or tool not in TOOL_SPECS:
                entry["error"] = f"unknown tool '{tool}'"
                return entry
            if self._state is None:
                entry["error"] = "environment not initialised: call reset(task_id) first"
                return entry
            clean = _validate_args(tool, args)
            handler = getattr(self, "_t_" + tool.replace(".", "__"))
            result = handler(**clean)
            json.dumps(result)  # must be serialisable
            entry["ok"] = True
            entry["result"] = result
        except ToolError as e:
            entry["error"] = str(e)
        except Exception as e:  # never crash
            entry["error"] = f"internal error: {type(e).__name__}: {e}"
        return entry

    # ---------------------------------------------------------------- table helpers
    def _table(self, name: str) -> dict:
        return self._state[name]

    def _records(self, name: str) -> list:
        t = self._table(name)
        return list(t["seed"].values()) + list(t["new"])

    def _find(self, name: str, rid: str):
        t = self._table(name)
        if rid in t["seed"]:
            return t["seed"][rid]
        idf = TABLE_ID[name]
        for r in t["new"]:
            if r.get(idf) == rid:
                return r
        return None

    def _delete(self, name: str, rid: str) -> bool:
        t = self._table(name)
        if rid in t["seed"]:
            del t["seed"][rid]
            return True
        idf = TABLE_ID[name]
        for i, r in enumerate(t["new"]):
            if r.get(idf) == rid:
                del t["new"][i]
                return True
        return False

    def _next_id(self, name: str) -> str:
        idf = TABLE_ID[name]
        best = self._high_water.get(name, -1)
        for r in self._records(name):
            rid = str(r.get(idf, ""))
            if rid.isdigit():
                best = max(best, int(rid))
        for rid in self._table(name)["seed"]:
            if str(rid).isdigit():
                best = max(best, int(rid))
        self._high_water[name] = best + 1  # ids are never reused within an episode
        return str(best + 1).zfill(8)

    def _insert(self, name: str, rec: dict) -> str:
        rid = self._next_id(name)
        rec = dict(rec)
        rec[TABLE_ID[name]] = rid
        full = {c: rec.get(c) for c in TABLE_COLUMNS[name]}
        self._table(name)["new"].append(_sorted_record(full))
        return rid

    def _update_field(self, table: str, rid: str, field: str, new_value: str, label: str) -> str:
        rec = self._find(table, rid)
        if rec is None:
            raise ToolError(f"{label} not found.")
        value = _check_value("new_value", new_value, _UPDATE_KINDS[table][field])
        rec[field] = value
        return f"{label} updated successfully."

    @staticmethod
    def _get_field(rec: dict, table: str, field: str | None, aliases: dict | None = None) -> dict:
        if field is None:
            return _ordered(rec, table)
        col = (aliases or {}).get(field, field)
        return {field: rec.get(col)}

    # ---------------------------------------------------------------- analytics
    def _analytics_rows(self) -> list:
        rows = (self._state.get("analytics_data") or {}).get("rows")
        if isinstance(rows, list) and rows and isinstance(rows[0], dict):
            return rows
        return ANALYTICS_ROWS

    def _analytics_range(self, time_min, time_max) -> list:
        rows = self._analytics_rows()
        if time_min and time_max and time_min > time_max:
            raise ToolError("time_min must not be after time_max")
        out = []
        for r in rows:
            d = str(r.get("date_of_visit", ""))[:10]
            if time_min and d < time_min:
                continue
            if time_max and d > time_max:
                continue
            out.append(r)
        return out

    @staticmethod
    def _by_day(rows, value_fn):
        out: dict[str, float] = {}
        for r in rows:
            d = str(r.get("date_of_visit", ""))[:10]
            out[d] = out.get(d, 0) + value_fn(r)
        return {k: out[k] for k in sorted(out)}

    @staticmethod
    def _engaged(r) -> int:
        return 1 if str(r.get("user_engaged", "")).strip().lower() in ("true", "1", "yes") else 0

    def _t_analytics__total_visits_count(self, time_min=None, time_max=None):
        return self._by_day(self._analytics_range(time_min, time_max), lambda r: 1)

    def _t_analytics__engaged_users_count(self, time_min=None, time_max=None):
        return self._by_day(self._analytics_range(time_min, time_max), self._engaged)

    def _t_analytics__traffic_source_count(self, traffic_source, time_min=None, time_max=None):
        rows = self._analytics_range(time_min, time_max)
        return self._by_day(rows, lambda r: 1 if r.get("traffic_source") == traffic_source else 0)

    def _t_analytics__get_average_session_duration(self, time_min=None, time_max=None):
        rows = self._analytics_range(time_min, time_max)
        sums = self._by_day(rows, lambda r: float(r.get("session_duration_seconds") or 0))
        counts = self._by_day(rows, lambda r: 1)
        return {d: round(sums[d] / counts[d], 2) for d in sums}

    def _t_analytics__get_visitor_information_by_id(self, visitor_id):
        for r in self._analytics_rows():
            if str(r.get("visitor_id")) == visitor_id:
                return dict(r)
        raise ToolError("Visitor not found.")

    def _t_analytics__create_plot(self, time_min, time_max, value_to_plot, plot_type):
        if time_min > time_max:
            raise ToolError("time_min must not be after time_max")
        path = f"plots/{time_min}_{time_max}_{value_to_plot}_{plot_type}.png"
        self._state["plots_data"]["file_paths"].append(path)
        return path

    # ---------------------------------------------------------------- calendar
    def _t_calendar__create_event(self, event_name, participant_email, event_start, duration):
        return self._insert("calendar_events", {
            "event_name": event_name, "participant_email": participant_email,
            "event_start": event_start, "duration": duration,
        })

    def _t_calendar__delete_event(self, event_id):
        if not self._delete("calendar_events", event_id):
            raise ToolError("Event not found.")
        return "Event deleted successfully."

    def _t_calendar__get_event_information_by_id(self, event_id, field=None):
        rec = self._find("calendar_events", event_id)
        if rec is None:
            raise ToolError("Event not found.")
        return self._get_field(rec, "calendar_events", field)

    def _t_calendar__search_events(self, query=None, time_min=None, time_max=None):
        terms = (query or "").lower().split()
        tmin = _parse_datetime(time_min) if time_min else None
        tmax = _parse_datetime(time_max) if time_max else None
        hits = []
        for e in self._records("calendar_events"):
            hay = (str(e.get("event_name", "")) + "\n" + str(e.get("participant_email", ""))).lower()
            if not all(t in hay for t in terms):
                continue
            start = _parse_datetime(str(e.get("event_start", "")))
            if start is None:
                continue
            try:
                end = start + _dt.timedelta(minutes=int(e.get("duration") or 0))
            except ValueError:
                end = start
            if tmin is not None and end < tmin:
                continue
            if tmax is not None and start > tmax:
                continue
            hits.append(e)
        hits.sort(key=lambda e: (str(e.get("event_start")), str(e.get("event_id"))))
        return [_ordered(e, "calendar_events") for e in hits[:5]]

    def _t_calendar__update_event(self, event_id, field, new_value):
        return self._update_field("calendar_events", event_id, field, new_value, "Event")

    # ---------------------------------------------------------------- directory
    def _directory(self) -> list:
        rows = (self._state.get("directory_emails") or {}).get("rows")
        if isinstance(rows, list) and rows:
            out = []
            for r in rows:
                if isinstance(r, str):
                    out.append(r)
                elif isinstance(r, dict):
                    v = r.get("email_address") or r.get("email") or next(iter(r.values()), None)
                    if isinstance(v, str):
                        out.append(v)
            if out:
                return out
        return DIRECTORY

    def _t_company_directory__find_email_address(self, name):
        q = name.strip().lower()
        directory = self._directory()
        if "@" in q:
            return [a for a in directory if a.lower() == q]
        tokens = [t for t in re.split(r"[\s._,-]+", q) if t]
        return [a for a in directory if all(t in a.lower().split("@")[0] for t in tokens)]

    # ---------------------------------------------------------------- CRM
    def _t_customer_relationship_manager__add_customer(
        self, customer_name, assigned_to_email, status, customer_email=None, customer_phone=None,
        last_contact_date=None, product_interest=None, notes=None, follow_up_by=None,
    ):
        return self._insert("crm_data", {
            "customer_name": customer_name, "assigned_to_email": assigned_to_email, "status": status,
            "customer_email": customer_email, "customer_phone": customer_phone,
            "last_contact_date": last_contact_date, "product_interest": product_interest,
            "notes": notes, "follow_up_by": follow_up_by,
        })

    def _t_customer_relationship_manager__delete_customer(self, customer_id):
        if not self._delete("crm_data", customer_id):
            raise ToolError("Customer not found.")
        return "Customer deleted successfully."

    def _t_customer_relationship_manager__search_customers(
        self, customer_name=None, customer_email=None, product_interest=None, status=None,
        assigned_to_email=None, last_contact_date_min=None, last_contact_date_max=None,
        follow_up_by_min=None, follow_up_by_max=None,
    ):
        def has(field_val, q):
            return q.strip().lower() in str(field_val or "").lower()

        hits = []
        for c in self._records("crm_data"):
            if customer_name and not has(c.get("customer_name"), customer_name):
                continue
            if customer_email and not has(c.get("customer_email"), customer_email):
                continue
            if assigned_to_email and not has(c.get("assigned_to_email"), assigned_to_email):
                continue
            if product_interest and c.get("product_interest") != product_interest:
                continue
            if status and c.get("status") != status:
                continue
            lcd = c.get("last_contact_date") or ""
            if last_contact_date_min and (not lcd or lcd < last_contact_date_min):
                continue
            if last_contact_date_max and (not lcd or lcd > last_contact_date_max):
                continue
            fub = c.get("follow_up_by") or ""
            if follow_up_by_min and (not fub or fub < follow_up_by_min):
                continue
            if follow_up_by_max and (not fub or fub > follow_up_by_max):
                continue
            hits.append(c)
        hits.sort(key=lambda c: str(c.get("customer_id")))
        return [_ordered(c, "crm_data") for c in hits[:5]]

    def _t_customer_relationship_manager__update_customer(self, customer_id, field, new_value):
        return self._update_field("crm_data", customer_id, field, new_value, "Customer")

    # ---------------------------------------------------------------- email
    def _now_str(self) -> str:
        return _fmt_dt(self.now)

    def _new_email(self, recipient, subject, body) -> str:
        return self._insert("emails", {
            "inbox/outbox": "outbox", "sender/recipient": recipient, "subject": subject,
            "sent_datetime": self._now_str(), "body": body,
        })

    def _t_email__delete_email(self, email_id):
        if not self._delete("emails", email_id):
            raise ToolError("Email not found.")
        return "Email deleted successfully."

    def _t_email__forward_email(self, email_id, recipient):
        e = self._find("emails", email_id)
        if e is None:
            raise ToolError("Email not found.")
        subject = str(e.get("subject") or "")
        self._new_email(recipient, "FW: " + subject, e.get("body"))
        return "Email forwarded successfully."

    def _t_email__get_email_information_by_id(self, email_id, field=None):
        e = self._find("emails", email_id)
        if e is None:
            raise ToolError("Email not found.")
        return self._get_field(e, "emails", field, {"sender": "sender/recipient", "sent_date": "sent_datetime"})

    def _t_email__reply_email(self, email_id, body):
        e = self._find("emails", email_id)
        if e is None:
            raise ToolError("Email not found.")
        subject = str(e.get("subject") or "")
        if not subject.lower().startswith("re:"):
            subject = "Re: " + subject
        self._new_email(e.get("sender/recipient"), subject, body)
        return "Email replied successfully."

    def _t_email__search_emails(self, query=None, date_min=None, date_max=None):
        terms = (query or "").lower().split()
        hits = []
        for e in self._records("emails"):
            fields = [str(e.get("subject") or "").lower(), str(e.get("body") or "").lower(),
                      str(e.get("sender/recipient") or "").lower()]
            if not all(any(t in f for f in fields) for t in terms):
                continue
            d = str(e.get("sent_datetime") or "")[:10]
            if date_min and d < date_min:
                continue
            if date_max and d > date_max:
                continue
            hits.append(e)
        hits.sort(key=lambda e: (str(e.get("sent_datetime")), str(e.get("email_id"))), reverse=True)
        return [_ordered(e, "emails") for e in hits[:5]]

    def _t_email__send_email(self, recipient, subject, body):
        self._new_email(recipient, subject, body)
        return "Email sent successfully."

    # ---------------------------------------------------------------- project management
    def _t_project_management__create_task(self, task_name, assigned_to_email, list_name, due_date, board):
        return self._insert("project_tasks", {
            "task_name": task_name, "assigned_to_email": assigned_to_email,
            "list_name": list_name, "due_date": due_date, "board": board,
        })

    def _t_project_management__delete_task(self, task_id):
        if not self._delete("project_tasks", task_id):
            raise ToolError("Task not found.")
        return "Task deleted successfully."

    def _t_project_management__get_task_information_by_id(self, task_id, field=None):
        t = self._find("project_tasks", task_id)
        if t is None:
            raise ToolError("Task not found.")
        return self._get_field(t, "project_tasks", field)

    def _t_project_management__search_tasks(
        self, task_name=None, assigned_to_email=None, list_name=None, due_date=None, board=None,
    ):
        hits = []
        for t in self._records("project_tasks"):
            if task_name and task_name.strip().lower() not in str(t.get("task_name") or "").lower():
                continue
            if assigned_to_email and assigned_to_email.strip().lower() not in str(t.get("assigned_to_email") or "").lower():
                continue
            if list_name and t.get("list_name") != list_name:
                continue
            if due_date and t.get("due_date") != due_date:
                continue
            if board and t.get("board") != board:
                continue
            hits.append(t)
        hits.sort(key=lambda t: str(t.get("task_id")))
        return [_ordered(t, "project_tasks") for t in hits[:200]]

    def _t_project_management__update_task(self, task_id, field, new_value):
        return self._update_field("project_tasks", task_id, field, new_value, "Task")


def analytics_daily(metric: str) -> dict:
    """Convenience for the verifier: per-day metric over the whole synthetic analytics table."""
    env = Env.__new__(Env)
    env._state = {}
    if metric == "total_visits":
        return env._by_day(ANALYTICS_ROWS, lambda r: 1)
    if metric == "engaged_users":
        return env._by_day(ANALYTICS_ROWS, Env._engaged)
    if metric == "average_session_duration":
        sums = env._by_day(ANALYTICS_ROWS, lambda r: float(r.get("session_duration_seconds") or 0))
        counts = env._by_day(ANALYTICS_ROWS, lambda r: 1)
        return {d: round(sums[d] / counts[d], 2) for d in sums}
    raise ValueError(metric)
