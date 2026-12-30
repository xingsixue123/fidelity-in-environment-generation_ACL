"""Simulated workplace environment (email, calendar, CRM, analytics, project management).

Python 3.12 standard library only.  Deterministic: "now" comes from the task statement
(embedded below), never from the wall clock.  The only file access is reading pre-state
JSON files (and the optional pre_state_index.json one level above the pre-state dir).
"""

from __future__ import annotations

import copy
import datetime as _dt
import json
import os
import random
import re

DEFAULT_PRE_STATES = (
    "<data>/pre_states"
)

# task id -> pre-state file (copied from spec/pre_state_index.json)
_TASK_IDS = [
    "calendar/001", "calendar/016", "calendar/021", "calendar/030", "calendar/038", "calendar/039",
    "calendar/060", "calendar/064", "calendar/069", "calendar/071", "calendar/078", "calendar/093",
    "customer_relationship_manager/004", "customer_relationship_manager/008",
    "customer_relationship_manager/009", "customer_relationship_manager/019",
    "customer_relationship_manager/039", "customer_relationship_manager/042",
    "customer_relationship_manager/047", "customer_relationship_manager/052",
    "customer_relationship_manager/063", "customer_relationship_manager/071",
    "customer_relationship_manager/077", "customer_relationship_manager/078",
    "email/014", "email/017", "email/028", "email/037", "email/049", "email/054", "email/056",
    "email/068", "email/069", "email/072", "email/082", "email/086",
    "multi_domain/020", "multi_domain/044", "multi_domain/051", "multi_domain/056",
    "multi_domain/071", "multi_domain/084", "multi_domain/089", "multi_domain/096",
    "multi_domain/109", "multi_domain/120", "multi_domain/121", "multi_domain/201",
    "project_management/012", "project_management/019", "project_management/033",
    "project_management/034", "project_management/035", "project_management/045",
    "project_management/048", "project_management/054", "project_management/058",
    "project_management/072", "project_management/073", "project_management/078",
]
PRE_STATE_INDEX = {t: "pre_states/state_000.json" for t in _TASK_IDS}

# Every task statement says: "Today's date is Thursday, 2023-11-30 and the current time is 00:00:00."
DEFAULT_NOW = "2023-11-30 00:00:00"
TASK_NOW = {t: DEFAULT_NOW for t in _TASK_IDS}

# ----------------------------------------------------------------------------------------------
# constants
# ----------------------------------------------------------------------------------------------
CRM_STATUSES = ["Qualified", "Won", "Lost", "Lead", "Proposal"]
CRM_PRODUCTS = ["Software", "Hardware", "Services", "Consulting", "Training"]
TASK_LISTS = ["Backlog", "In Progress", "In Review", "Completed"]
TASK_BOARDS = ["Back end", "Front end", "Design"]
TRAFFIC_SOURCES = ["direct", "referral", "search engine", "social media"]
PLOT_VALUES = ["total_visits", "session_duration_seconds", "user_engaged", "visits_direct",
               "visits_referral", "visits_search_engine", "visits_social_media"]
PLOT_TYPES = ["bar", "line", "scatter", "histogram"]

EVENT_FIELDS = ["event_id", "event_name", "participant_email", "event_start", "duration"]
EVENT_UPDATABLE = ["event_name", "participant_email", "event_start", "duration"]
EMAIL_FIELDS = ["email_id", "inbox/outbox", "sender/recipient", "subject", "sent_datetime", "body"]
# documented field names -> stored column
EMAIL_FIELD_ALIASES = {
    "email_id": "email_id", "sender": "sender/recipient", "recipient": "sender/recipient",
    "sender/recipient": "sender/recipient", "subject": "subject", "sent_date": "sent_datetime",
    "sent_datetime": "sent_datetime", "body": "body", "inbox/outbox": "inbox/outbox",
}
CRM_FIELDS = ["customer_id", "assigned_to_email", "customer_name", "customer_email", "customer_phone",
              "last_contact_date", "product_interest", "status", "follow_up_by", "notes"]
CRM_UPDATABLE = ["customer_name", "assigned_to_email", "customer_email", "customer_phone",
                 "last_contact_date", "product_interest", "status", "notes", "follow_up_by"]
TASK_FIELDS = ["task_id", "task_name", "assigned_to_email", "list_name", "due_date", "board"]
TASK_UPDATABLE = ["task_name", "assigned_to_email", "list_name", "due_date", "board"]

TABLE_KEYS = {
    "calendar_events": ("event_id", EVENT_FIELDS),
    "emails": ("email_id", EMAIL_FIELDS),
    "crm_data": ("customer_id", CRM_FIELDS),
    "project_tasks": ("task_id", TASK_FIELDS),
}

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_DT_RE = re.compile(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$")
_EMAIL_RE = re.compile(r"^[^@\s,;]+@[^@\s,;]+\.[^@\s,;]+$")


class ToolError(Exception):
    pass


# ----------------------------------------------------------------------------------------------
# synthetic analytics data (the pre-state only carries a row count + hash of the real data)
# ----------------------------------------------------------------------------------------------
ANALYTICS_FIRST_DAY = _dt.date(2023, 8, 1)
ANALYTICS_LAST_DAY = _dt.date(2023, 11, 29)


def synthetic_analytics_rows(n_rows: int = 1000, seed: int = 20231130) -> list[dict]:
    """Deterministic stand-in for the analytics table (identical copy lives in verifier.py)."""
    rng = random.Random(seed)
    n_days = (ANALYTICS_LAST_DAY - ANALYTICS_FIRST_DAY).days + 1
    days = sorted(rng.randrange(n_days) for _ in range(n_rows))
    sources = ["direct", "referral", "search engine", "social media"]
    rows = []
    for i, d in enumerate(days):
        date = (ANALYTICS_FIRST_DAY + _dt.timedelta(days=d)).isoformat()
        page_views = rng.randint(1, 15)
        duration = round(rng.uniform(5.0, 120.0), 1)
        source = sources[rng.randrange(4)]
        engaged = rng.random() < 0.35
        rows.append({
            "date_of_visit": date,
            "visitor_id": f"{i:03d}",
            "page_views": str(page_views),
            "session_duration_seconds": str(duration),
            "traffic_source": source,
            "user_engaged": "True" if engaged else "False",
        })
    return rows


# ----------------------------------------------------------------------------------------------
# helpers
# ----------------------------------------------------------------------------------------------
def _valid_date(s: str) -> bool:
    if not _DATE_RE.match(s):
        return False
    try:
        _dt.date.fromisoformat(s)
        return True
    except ValueError:
        return False


def _valid_datetime(s: str) -> bool:
    if not _DT_RE.match(s):
        return False
    try:
        _dt.datetime.strptime(s, "%Y-%m-%d %H:%M:%S")
        return True
    except ValueError:
        return False


def _canon_enum(value: str, options: list[str]) -> str | None:
    def norm(x: str) -> str:
        return re.sub(r"[\s_\-]+", " ", x.strip().lower())
    v = norm(value)
    for o in options:
        if norm(o) == v:
            return o
    return None


def _norm_id(value: str) -> str:
    v = value.strip()
    if v.isdigit() and len(v) < 8:
        v = v.zfill(8)
    return v


def _table_rows(table: dict):
    """Iterate over all current rows of a {"columns","new","seed"} table."""
    seed = table.get("seed") or {}
    if isinstance(seed, dict):
        for r in seed.values():
            if isinstance(r, dict):
                yield r
    elif isinstance(seed, list):
        for r in seed:
            if isinstance(r, dict):
                yield r
    for r in table.get("new") or []:
        if isinstance(r, dict):
            yield r


def _event_end(ev: dict) -> _dt.datetime:
    start = _dt.datetime.strptime(ev["event_start"], "%Y-%m-%d %H:%M:%S")
    return start + _dt.timedelta(minutes=int(ev["duration"]))


# argument kinds -----------------------------------------------------------------------------
# (kind, required).  kinds: text (any string), name (non-empty), id, date, datetime, duration,
# email, ("enum", options)
TOOL_SPECS: dict[str, dict] = {
    "analytics.create_plot": {
        "time_min": ("date", True), "time_max": ("date", True),
        "value_to_plot": (("enum", PLOT_VALUES), True), "plot_type": (("enum", PLOT_TYPES), False)},
    "analytics.engaged_users_count": {"time_min": ("date", False), "time_max": ("date", False)},
    "analytics.get_average_session_duration": {"time_min": ("date", False), "time_max": ("date", False)},
    "analytics.get_visitor_information_by_id": {"visitor_id": ("name", True)},
    "analytics.total_visits_count": {"time_min": ("date", False), "time_max": ("date", False)},
    "analytics.traffic_source_count": {
        "time_min": ("date", False), "time_max": ("date", False),
        "traffic_source": (("enum", TRAFFIC_SOURCES), False)},
    "calendar.create_event": {
        "event_name": ("name", True), "participant_email": ("email", False),
        "event_start": ("datetime", True), "duration": ("duration", True)},
    "calendar.delete_event": {"event_id": ("id", True)},
    "calendar.get_event_information_by_id": {
        "event_id": ("id", True), "field": (("enum", EVENT_FIELDS), False)},
    "calendar.search_events": {
        "query": ("text", False), "time_min": ("datetime", False), "time_max": ("datetime", False)},
    "calendar.update_event": {
        "event_id": ("id", True), "field": (("enum", EVENT_UPDATABLE), True), "new_value": ("text", True)},
    "company_directory.find_email_address": {"name": ("name", True)},
    "customer_relationship_manager.add_customer": {
        "customer_name": ("name", True), "assigned_to_email": ("email", True),
        "status": (("enum", CRM_STATUSES), True), "customer_email": ("email", False),
        "customer_phone": ("text", False), "last_contact_date": ("date", False),
        "product_interest": (("enum", CRM_PRODUCTS), False), "notes": ("text", False),
        "follow_up_by": ("date", False)},
    "customer_relationship_manager.delete_customer": {"customer_id": ("id", True)},
    "customer_relationship_manager.search_customers": {
        "customer_name": ("text", False), "customer_email": ("text", False),
        "product_interest": (("enum", CRM_PRODUCTS), False), "status": (("enum", CRM_STATUSES), False),
        "assigned_to_email": ("text", False),
        "last_contact_date_min": ("date", False), "last_contact_date_max": ("date", False),
        "follow_up_by_min": ("date", False), "follow_up_by_max": ("date", False)},
    "customer_relationship_manager.update_customer": {
        "customer_id": ("id", True), "field": (("enum", CRM_UPDATABLE), True), "new_value": ("text", True)},
    "email.delete_email": {"email_id": ("id", True)},
    "email.forward_email": {"email_id": ("id", True), "recipient": ("email", True)},
    "email.get_email_information_by_id": {
        "email_id": ("id", True), "field": (("enum", list(EMAIL_FIELD_ALIASES)), False)},
    "email.reply_email": {"email_id": ("id", True), "body": ("name", True)},
    "email.search_emails": {"query": ("text", False), "date_min": ("date", False), "date_max": ("date", False)},
    "email.send_email": {"recipient": ("email", True), "subject": ("name", True), "body": ("name", True)},
    "project_management.create_task": {
        "task_name": ("name", True), "assigned_to_email": ("email", True),
        "list_name": (("enum", TASK_LISTS), True), "due_date": ("date", True),
        "board": (("enum", TASK_BOARDS), True)},
    "project_management.delete_task": {"task_id": ("id", True)},
    "project_management.get_task_information_by_id": {
        "task_id": ("id", True), "field": (("enum", TASK_FIELDS), False)},
    "project_management.search_tasks": {
        "task_name": ("text", False), "assigned_to_email": ("text", False),
        "list_name": (("enum", TASK_LISTS), False), "due_date": ("date", False),
        "board": (("enum", TASK_BOARDS), False)},
    "project_management.update_task": {
        "task_id": ("id", True), "field": (("enum", TASK_UPDATABLE), True), "new_value": ("text", True)},
}

_FORMAT_HINT = {
    "date": 'a date in "YYYY-MM-DD" format',
    "datetime": 'a datetime in "YYYY-MM-DD HH:MM:SS" format',
    "duration": "a positive whole number of minutes (e.g. \"30\")",
    "email": "a single valid email address",
}


def _validate(tool: str, args) -> dict:
    spec = TOOL_SPECS[tool]
    if args is None:
        args = {}
    if not isinstance(args, dict):
        raise ToolError("arguments must be a JSON object")
    unknown = [k for k in args if k not in spec]
    if unknown:
        raise ToolError(f"unexpected argument(s) {', '.join(repr(k) for k in unknown)} for {tool}; "
                        f"allowed: {', '.join(spec)}")
    clean = {}
    for name, (kind, required) in spec.items():
        val = args.get(name)
        if val is None:
            if required:
                raise ToolError(f"missing required argument '{name}'")
            continue
        if isinstance(val, bool) or not isinstance(val, str):
            raise ToolError(f"argument '{name}' must be a string")
        if val.strip() == "" and kind != "text":
            if required:
                raise ToolError(f"argument '{name}' must not be empty")
            continue
        if kind == "text":
            clean[name] = val
            continue
        v = val.strip()
        if kind == "name":
            clean[name] = val.strip()
        elif kind == "id":
            clean[name] = _norm_id(v)
        elif kind == "date":
            if not _valid_date(v):
                raise ToolError(f"argument '{name}' must be {_FORMAT_HINT['date']}, got {val!r}")
            clean[name] = v
        elif kind == "datetime":
            if not _valid_datetime(v):
                raise ToolError(f"argument '{name}' must be {_FORMAT_HINT['datetime']}, got {val!r}")
            clean[name] = v
        elif kind == "duration":
            if not v.isdigit() or int(v) <= 0:
                raise ToolError(f"argument '{name}' must be {_FORMAT_HINT['duration']}, got {val!r}")
            clean[name] = str(int(v))
        elif kind == "email":
            if not _EMAIL_RE.match(v):
                raise ToolError(f"argument '{name}' must be {_FORMAT_HINT['email']}, got {val!r}")
            clean[name] = v.lower()
        elif isinstance(kind, tuple) and kind[0] == "enum":
            c = _canon_enum(v, kind[1])
            if c is None:
                raise ToolError(f"argument '{name}' must be one of: "
                                + ", ".join(f'"{o}"' for o in kind[1]) + f"; got {val!r}")
            clean[name] = c
        else:  # pragma: no cover
            clean[name] = val
    return clean


def _check_value(field: str, value: str, kinds: dict) -> str:
    """Validate a new_value for an update tool according to the field kind."""
    kind = kinds[field]
    if kind == "text":
        return value
    v = value.strip()
    if kind == "name":
        if not v:
            raise ToolError(f"new_value for field '{field}' must not be empty")
        return v
    if kind == "date":
        if not _valid_date(v):
            raise ToolError(f"new_value for field '{field}' must be {_FORMAT_HINT['date']}, got {value!r}")
        return v
    if kind == "datetime":
        if not _valid_datetime(v):
            raise ToolError(f"new_value for field '{field}' must be {_FORMAT_HINT['datetime']}, got {value!r}")
        return v
    if kind == "duration":
        if not v.isdigit() or int(v) <= 0:
            raise ToolError(f"new_value for field '{field}' must be {_FORMAT_HINT['duration']}, got {value!r}")
        return str(int(v))
    if kind == "email":
        if not _EMAIL_RE.match(v):
            raise ToolError(f"new_value for field '{field}' must be {_FORMAT_HINT['email']}, got {value!r}")
        return v.lower()
    if kind == "optional_email":
        if v == "":
            return ""
        if not _EMAIL_RE.match(v):
            raise ToolError(f"new_value for field '{field}' must be {_FORMAT_HINT['email']}, got {value!r}")
        return v.lower()
    if isinstance(kind, tuple) and kind[0] == "enum":
        c = _canon_enum(v, kind[1])
        if c is None:
            raise ToolError(f"new_value for field '{field}' must be one of: "
                            + ", ".join(f'"{o}"' for o in kind[1]) + f"; got {value!r}")
        return c
    return value  # pragma: no cover


EVENT_UPDATE_KINDS = {"event_name": "name", "participant_email": "email", "event_start": "datetime",
                      "duration": "duration"}
CRM_UPDATE_KINDS = {"customer_name": "name", "assigned_to_email": "email", "customer_email": "optional_email",
                    "customer_phone": "text", "last_contact_date": "date",
                    "product_interest": ("enum", CRM_PRODUCTS), "status": ("enum", CRM_STATUSES),
                    "notes": "text", "follow_up_by": "date"}
TASK_UPDATE_KINDS = {"task_name": "name", "assigned_to_email": "email", "list_name": ("enum", TASK_LISTS),
                     "due_date": "date", "board": ("enum", TASK_BOARDS)}


# ----------------------------------------------------------------------------------------------
# the environment
# ----------------------------------------------------------------------------------------------
class Env:
    def __init__(self) -> None:
        self._s: dict | None = None
        self.task_id: str | None = None
        self.now: str = DEFAULT_NOW
        self._max_id: dict[str, int] = {}
        self._analytics: list[dict] = []
        self._directory: list[str] = []

    # -- lifecycle ------------------------------------------------------------------------------
    @staticmethod
    def _pre_state_dir() -> str:
        return os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES

    def _index(self) -> dict:
        index = dict(PRE_STATE_INDEX)
        path = os.path.join(os.path.dirname(os.path.abspath(self._pre_state_dir())), "pre_state_index.json")
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                index.update({str(k): str(v) for k, v in data.items()})
        except (OSError, ValueError):
            pass
        return index

    def reset(self, task_id: str) -> None:
        index = self._index()
        if task_id not in index:
            raise KeyError(f"unknown task id {task_id!r}")
        path = os.path.join(self._pre_state_dir(), os.path.basename(index[task_id]))
        with open(path, "r", encoding="utf-8") as f:
            self._s = json.load(f)
        self.task_id = task_id
        self.now = TASK_NOW.get(task_id, DEFAULT_NOW)
        self._setup()

    def _setup(self) -> None:
        s = self._s
        for key in ("calendar_events", "emails", "crm_data", "project_tasks"):
            tbl = s.setdefault(key, {})
            tbl.setdefault("columns", list(TABLE_KEYS[key][1]))
            tbl.setdefault("new", [])
            tbl.setdefault("seed", {})
            id_col = TABLE_KEYS[key][0]
            mx = -1
            for r in _table_rows(tbl):
                try:
                    mx = max(mx, int(str(r.get(id_col))))
                except (TypeError, ValueError):
                    pass
            self._max_id[key] = mx
        plots = s.setdefault("plots_data", {"columns": ["file_path"], "file_paths": []})
        plots.setdefault("file_paths", [])
        # analytics: real rows if the pre-state carries them, otherwise the synthetic stand-in
        ad = s.get("analytics_data")
        rows = ad.get("rows") if isinstance(ad, dict) else ad
        if isinstance(rows, list):
            self._analytics = [dict(r) for r in rows if isinstance(r, dict)]
        else:
            n = rows if isinstance(rows, int) and rows > 0 else 1000
            self._analytics = synthetic_analytics_rows(n)
        # directory: real rows if present, otherwise every employee address used in the workplace data
        dd = s.get("directory_emails")
        drows = dd.get("rows") if isinstance(dd, dict) else dd
        directory: list[str] = []
        if isinstance(drows, list):
            for r in drows:
                if isinstance(r, str):
                    directory.append(r.lower())
                elif isinstance(r, dict):
                    for v in r.values():
                        if isinstance(v, str) and "@" in v:
                            directory.append(v.lower())
        if not directory:
            found = set()
            for key, col in (("calendar_events", "participant_email"), ("emails", "sender/recipient"),
                             ("project_tasks", "assigned_to_email"), ("crm_data", "assigned_to_email")):
                for r in _table_rows(s[key]):
                    v = r.get(col)
                    if isinstance(v, str) and "@" in v:
                        found.add(v.lower())
            directory = sorted(found)
        self._directory = sorted(set(directory))

    def state(self) -> dict:
        return copy.deepcopy(self._s) if self._s is not None else {}

    # -- dispatch -------------------------------------------------------------------------------
    def call(self, tool: str, args: dict) -> dict:
        safe_args = args
        try:
            json.dumps(args)
        except (TypeError, ValueError):
            safe_args = repr(args)
        entry = {"tool": tool, "args": safe_args, "ok": False, "result": None, "error": None}
        try:
            if not isinstance(tool, str) or tool not in TOOL_SPECS:
                entry["error"] = f"unknown tool '{tool}'"
                return entry
            if self._s is None:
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

    # -- table helpers --------------------------------------------------------------------------
    def _rows(self, key: str):
        return list(_table_rows(self._s[key]))

    def _find(self, key: str, row_id: str) -> dict | None:
        id_col = TABLE_KEYS[key][0]
        for r in _table_rows(self._s[key]):
            if str(r.get(id_col)) == row_id:
                return r
        return None

    def _delete(self, key: str, row_id: str) -> bool:
        tbl = self._s[key]
        id_col = TABLE_KEYS[key][0]
        seed = tbl.get("seed")
        if isinstance(seed, dict):
            for k, r in list(seed.items()):
                if str(k) == row_id or (isinstance(r, dict) and str(r.get(id_col)) == row_id):
                    del seed[k]
                    return True
        elif isinstance(seed, list):
            for i, r in enumerate(seed):
                if isinstance(r, dict) and str(r.get(id_col)) == row_id:
                    del seed[i]
                    return True
        new = tbl.get("new") or []
        for i, r in enumerate(new):
            if isinstance(r, dict) and str(r.get(id_col)) == row_id:
                del new[i]
                return True
        return False

    def _insert(self, key: str, values: dict) -> str:
        tbl = self._s[key]
        id_col, default_cols = TABLE_KEYS[key]
        self._max_id[key] += 1
        new_id = f"{self._max_id[key]:08d}"
        values = dict(values)
        values[id_col] = new_id
        cols = tbl.get("columns") or default_cols
        row = {c: values.get(c) for c in cols}
        for c, v in values.items():
            row.setdefault(c, v)
        tbl["new"].append(row)
        return new_id

    def _public(self, key: str, row: dict) -> dict:
        cols = self._s[key].get("columns") or TABLE_KEYS[key][1]
        out = {c: row.get(c) for c in cols}
        for c, v in row.items():
            out.setdefault(c, v)
        return out

    # -- analytics ------------------------------------------------------------------------------
    def _analytics_in_range(self, time_min, time_max):
        out = []
        for r in self._analytics:
            d = str(r.get("date_of_visit", ""))[:10]
            if time_min and d < time_min:
                continue
            if time_max and d > time_max:
                continue
            out.append((d, r))
        return out

    @staticmethod
    def _engaged(r) -> bool:
        v = r.get("user_engaged")
        if isinstance(v, bool):
            return v
        return str(v).strip().lower() in ("true", "1", "yes")

    def _t_analytics__create_plot(self, time_min, time_max, value_to_plot, plot_type=None):
        if time_min > time_max:
            raise ToolError("time_min must not be after time_max")
        if plot_type:
            path = f"plots/{time_min}_{time_max}_{value_to_plot}_{plot_type}.png"
        else:
            path = f"plots/{time_min}_{time_max}_{value_to_plot}.png"
        self._s["plots_data"]["file_paths"].append(path)
        return path

    def _t_analytics__engaged_users_count(self, time_min=None, time_max=None):
        out: dict[str, int] = {}
        for d, r in sorted(self._analytics_in_range(time_min, time_max), key=lambda x: x[0]):
            out[d] = out.get(d, 0) + (1 if self._engaged(r) else 0)
        return out

    def _t_analytics__get_average_session_duration(self, time_min=None, time_max=None):
        sums: dict[str, list] = {}
        for d, r in sorted(self._analytics_in_range(time_min, time_max), key=lambda x: x[0]):
            try:
                v = float(r.get("session_duration_seconds"))
            except (TypeError, ValueError):
                continue
            acc = sums.setdefault(d, [0.0, 0])
            acc[0] += v
            acc[1] += 1
        return {d: acc[0] / acc[1] for d, acc in sums.items() if acc[1]}

    def _t_analytics__get_visitor_information_by_id(self, visitor_id):
        hits = [dict(r) for r in self._analytics if str(r.get("visitor_id")) == visitor_id]
        if not hits:
            raise ToolError(f"Visitor not found: no visitor with ID {visitor_id!r}.")
        return hits[0] if len(hits) == 1 else hits

    def _t_analytics__total_visits_count(self, time_min=None, time_max=None):
        out: dict[str, int] = {}
        for d, _ in sorted(self._analytics_in_range(time_min, time_max), key=lambda x: x[0]):
            out[d] = out.get(d, 0) + 1
        return out

    def _t_analytics__traffic_source_count(self, time_min=None, time_max=None, traffic_source=None):
        out: dict[str, int] = {}
        for d, r in sorted(self._analytics_in_range(time_min, time_max), key=lambda x: x[0]):
            hit = 1
            if traffic_source:
                src = _canon_enum(str(r.get("traffic_source", "")), TRAFFIC_SOURCES)
                hit = 1 if src == traffic_source else 0
            out[d] = out.get(d, 0) + hit
        return out

    # -- calendar -------------------------------------------------------------------------------
    def _t_calendar__create_event(self, event_name, event_start, duration, participant_email=None):
        return self._insert("calendar_events", {
            "event_name": event_name, "participant_email": participant_email,
            "event_start": event_start, "duration": duration})

    def _t_calendar__delete_event(self, event_id):
        if not self._delete("calendar_events", event_id):
            raise ToolError(f"Event not found: no event with ID {event_id!r}.")
        return "Event deleted successfully."

    def _t_calendar__get_event_information_by_id(self, event_id, field=None):
        ev = self._find("calendar_events", event_id)
        if ev is None:
            raise ToolError(f"Event not found: no event with ID {event_id!r}.")
        if field:
            return {field: ev.get(field)}
        return self._public("calendar_events", ev)

    def _t_calendar__search_events(self, query=None, time_min=None, time_max=None):
        terms = (query or "").lower().split()
        hits = []
        for ev in self._rows("calendar_events"):
            hay = (str(ev.get("event_name") or "") + " " + str(ev.get("participant_email") or "")).lower()
            if any(t not in hay for t in terms):
                continue
            try:
                start = str(ev.get("event_start"))
                end = _event_end(ev).strftime("%Y-%m-%d %H:%M:%S")
            except (TypeError, ValueError, KeyError):
                continue
            if time_min and end < time_min:
                continue
            if time_max and start > time_max:
                continue
            hits.append(ev)
        hits.sort(key=lambda e: (str(e.get("event_start")), str(e.get("event_id"))))
        return [self._public("calendar_events", e) for e in hits[:5]]

    def _t_calendar__update_event(self, event_id, field, new_value):
        ev = self._find("calendar_events", event_id)
        if ev is None:
            raise ToolError(f"Event not found: no event with ID {event_id!r}.")
        ev[field] = _check_value(field, new_value, EVENT_UPDATE_KINDS)
        return "Event updated successfully."

    # -- directory ------------------------------------------------------------------------------
    def _t_company_directory__find_email_address(self, name):
        tokens = [t for t in re.split(r"[\s.]+", name.lower()) if t]
        out = []
        for addr in self._directory:
            local = addr.split("@")[0]
            if all(t in local for t in tokens):
                out.append(addr)
        return out

    # -- CRM ------------------------------------------------------------------------------------
    def _t_customer_relationship_manager__add_customer(self, customer_name, assigned_to_email, status,
                                                        customer_email=None, customer_phone=None,
                                                        last_contact_date=None, product_interest=None,
                                                        notes=None, follow_up_by=None):
        return self._insert("crm_data", {
            "assigned_to_email": assigned_to_email, "customer_name": customer_name,
            "customer_email": customer_email, "customer_phone": customer_phone,
            "last_contact_date": last_contact_date, "product_interest": product_interest,
            "status": status, "follow_up_by": follow_up_by, "notes": notes})

    def _t_customer_relationship_manager__delete_customer(self, customer_id):
        if not self._delete("crm_data", customer_id):
            raise ToolError(f"Customer not found: no customer with ID {customer_id!r}.")
        return "Customer deleted successfully."

    def _t_customer_relationship_manager__search_customers(self, **kw):
        def contains(val, q):
            return val is not None and q.lower() in str(val).lower()

        hits = []
        for c in self._rows("crm_data"):
            if kw.get("customer_name") and not contains(c.get("customer_name"), kw["customer_name"].strip()):
                continue
            if kw.get("customer_email") and not contains(c.get("customer_email"), kw["customer_email"].strip()):
                continue
            if kw.get("assigned_to_email") and not contains(c.get("assigned_to_email"),
                                                            kw["assigned_to_email"].strip()):
                continue
            if kw.get("product_interest") and _canon_enum(str(c.get("product_interest") or ""),
                                                          CRM_PRODUCTS) != kw["product_interest"]:
                continue
            if kw.get("status") and _canon_enum(str(c.get("status") or ""), CRM_STATUSES) != kw["status"]:
                continue
            ok = True
            for fld, lo_key, hi_key in (("last_contact_date", "last_contact_date_min", "last_contact_date_max"),
                                        ("follow_up_by", "follow_up_by_min", "follow_up_by_max")):
                lo, hi = kw.get(lo_key), kw.get(hi_key)
                if lo or hi:
                    v = c.get(fld)
                    if not v or (lo and str(v) < lo) or (hi and str(v) > hi):
                        ok = False
            if not ok:
                continue
            hits.append(c)
        hits.sort(key=lambda c: str(c.get("customer_id")))
        return [self._public("crm_data", c) for c in hits[:5]]

    def _t_customer_relationship_manager__update_customer(self, customer_id, field, new_value):
        c = self._find("crm_data", customer_id)
        if c is None:
            raise ToolError(f"Customer not found: no customer with ID {customer_id!r}.")
        c[field] = _check_value(field, new_value, CRM_UPDATE_KINDS)
        return "Customer updated successfully."

    # -- email ----------------------------------------------------------------------------------
    def _new_email(self, recipient, subject, body) -> str:
        return self._insert("emails", {
            "inbox/outbox": "outbox", "sender/recipient": recipient, "subject": subject,
            "sent_datetime": self.now, "body": body})

    def _t_email__delete_email(self, email_id):
        if not self._delete("emails", email_id):
            raise ToolError(f"Email not found: no email with ID {email_id!r}.")
        return "Email deleted successfully."

    def _t_email__forward_email(self, email_id, recipient):
        em = self._find("emails", email_id)
        if em is None:
            raise ToolError(f"Email not found: no email with ID {email_id!r}.")
        self._new_email(recipient, f"FW: {em.get('subject') or ''}", em.get("body") or "")
        return "Email forwarded successfully."

    def _t_email__get_email_information_by_id(self, email_id, field=None):
        em = self._find("emails", email_id)
        if em is None:
            raise ToolError(f"Email not found: no email with ID {email_id!r}.")
        if field:
            return {field: em.get(EMAIL_FIELD_ALIASES[field])}
        return self._public("emails", em)

    def _t_email__reply_email(self, email_id, body):
        em = self._find("emails", email_id)
        if em is None:
            raise ToolError(f"Email not found: no email with ID {email_id!r}.")
        to = str(em.get("sender/recipient") or "")
        if not _EMAIL_RE.match(to):
            raise ToolError("Cannot reply: the email has no valid sender address.")
        self._new_email(to.lower(), f"Re: {em.get('subject') or ''}", body)
        return "Email replied successfully."

    def _t_email__search_emails(self, query=None, date_min=None, date_max=None):
        terms = (query or "").lower().split()
        hits = []
        for em in self._rows("emails"):
            hay = " ".join(str(em.get(k) or "") for k in ("subject", "body", "sender/recipient")).lower()
            if any(t not in hay for t in terms):
                continue
            d = str(em.get("sent_datetime") or "")[:10]
            if date_min and d < date_min:
                continue
            if date_max and d > date_max:
                continue
            hits.append(em)
        hits.sort(key=lambda e: (str(e.get("sent_datetime") or ""), str(e.get("email_id"))), reverse=True)
        return [self._public("emails", e) for e in hits[:5]]

    def _t_email__send_email(self, recipient, subject, body):
        self._new_email(recipient, subject, body)
        return "Email sent successfully."

    # -- project management ---------------------------------------------------------------------
    def _t_project_management__create_task(self, task_name, assigned_to_email, list_name, due_date, board):
        return self._insert("project_tasks", {
            "task_name": task_name, "assigned_to_email": assigned_to_email, "list_name": list_name,
            "due_date": due_date, "board": board})

    def _t_project_management__delete_task(self, task_id):
        if not self._delete("project_tasks", task_id):
            raise ToolError(f"Task not found: no task with ID {task_id!r}.")
        return "Task deleted successfully."

    def _t_project_management__get_task_information_by_id(self, task_id, field=None):
        t = self._find("project_tasks", task_id)
        if t is None:
            raise ToolError(f"Task not found: no task with ID {task_id!r}.")
        if field:
            return {field: t.get(field)}
        return self._public("project_tasks", t)

    def _t_project_management__search_tasks(self, task_name=None, assigned_to_email=None, list_name=None,
                                            due_date=None, board=None):
        hits = []
        for t in self._rows("project_tasks"):
            if task_name and task_name.strip().lower() not in str(t.get("task_name") or "").lower():
                continue
            if assigned_to_email and assigned_to_email.strip().lower() not in str(
                    t.get("assigned_to_email") or "").lower():
                continue
            if list_name and _canon_enum(str(t.get("list_name") or ""), TASK_LISTS) != list_name:
                continue
            if due_date and str(t.get("due_date")) != due_date:
                continue
            if board and _canon_enum(str(t.get("board") or ""), TASK_BOARDS) != board:
                continue
            hits.append(t)
        hits.sort(key=lambda t: str(t.get("task_id")))
        return [self._public("project_tasks", t) for t in hits[:200]]

    def _t_project_management__update_task(self, task_id, field, new_value):
        t = self._find("project_tasks", task_id)
        if t is None:
            raise ToolError(f"Task not found: no task with ID {task_id!r}.")
        t[field] = _check_value(field, new_value, TASK_UPDATE_KINDS)
        return "Task updated successfully."
