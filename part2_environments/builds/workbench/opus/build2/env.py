"""Simulated workplace environment (email, calendar, CRM, analytics, project management).

Usage:
    env = Env()
    env.reset("calendar/001")
    env.call("calendar.search_events", {"query": "yuki"})
    env.state()

Python 3.12 standard library only; deterministic (the current time comes from the task, never
from the wall clock); the only files read are the pre-state files (and the index next to them).
"""

from __future__ import annotations

import copy
import datetime as _dt
import hashlib
import json
import os
import re

# ---------------------------------------------------------------------------------------------
# Locations / task metadata
# ---------------------------------------------------------------------------------------------

DEFAULT_PRE_STATES = (
    "<data>/pre_states"
)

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

# task id -> pre-state file name (copy of spec/pre_state_index.json)
TASK_PRE_STATE = {t: "state_000.json" for t in _TASK_IDS}

# task id -> "now" told to the agent in the task statement (all tasks: Thursday 2023-11-30 00:00:00)
DEFAULT_NOW = "2023-11-30 00:00:00"
TASK_NOW = {t: DEFAULT_NOW for t in _TASK_IDS}

# The company directory is stored in the pre-state only as {"rows": 20, "sha256": ...}.  Its 20
# rows are reconstructed from the 20 distinct @atlas.com colleagues that appear in the data.
DIRECTORY = [
    "aisha.chen@atlas.com", "akira.sato@atlas.com", "amir.ali@atlas.com", "anaya.patel@atlas.com",
    "carlos.rodriguez@atlas.com", "chenwei.zhang@atlas.com", "dmitri.ivanov@atlas.com",
    "fatima.khan@atlas.com", "jinsoo.kim@atlas.com", "kofi.mensah@atlas.com",
    "leila.azizi@atlas.com", "lena.schmidt@atlas.com", "luis.ortiz@atlas.com",
    "nadia.moreau@atlas.com", "nia.johnson@atlas.com", "olga.petrova@atlas.com",
    "raj.patel@atlas.com", "santiago.martinez@atlas.com", "sofia.santos@atlas.com",
    "yuki.tanaka@atlas.com",
]

# ---------------------------------------------------------------------------------------------
# Synthetic analytics data.  The pre-state only carries {"rows": N, "sha256": H} for the
# (read-only) analytics table, so the rows are generated deterministically from H.
# ---------------------------------------------------------------------------------------------

ANALYTICS_FIRST_DAY = _dt.date(2023, 8, 1)
ANALYTICS_LAST_DAY = _dt.date(2023, 11, 29)  # the day before "now"
TRAFFIC_SOURCES = ["direct", "referral", "search engine", "social media"]

_ANALYTICS_CACHE: dict = {}


def _unit(seed: str, *parts) -> float:
    h = hashlib.sha256((seed + "|" + "|".join(str(p) for p in parts)).encode()).digest()
    return int.from_bytes(h[:8], "big") / 2.0 ** 64


def analytics_rows(meta) -> list:
    """Deterministic synthetic analytics rows for the analytics_data meta dict {rows, sha256}."""
    if not isinstance(meta, dict):
        meta = {}
    try:
        n = int(meta.get("rows", 1000))
    except Exception:
        n = 1000
    n = max(0, min(n, 100000))
    seed = "edrift-analytics:" + str(meta.get("sha256", ""))
    key = (seed, n)
    if key in _ANALYTICS_CACHE:
        return _ANALYTICS_CACHE[key]
    ndays = (ANALYTICS_LAST_DAY - ANALYTICS_FIRST_DAY).days + 1
    days = [ANALYTICS_FIRST_DAY + _dt.timedelta(days=i) for i in range(ndays)]
    dates = []
    for i in range(n):
        if i < ndays and n >= ndays:
            dates.append(days[i])  # every day has at least one visit
        else:
            dates.append(days[int(_unit(seed, "day", i) * ndays) % ndays])
    dates.sort()
    rows = []
    for i, d in enumerate(dates):
        u_src = _unit(seed, "src", i)
        if u_src < 0.25:
            src = "direct"
        elif u_src < 0.45:
            src = "referral"
        elif u_src < 0.80:
            src = "search engine"
        else:
            src = "social media"
        pv = 1 + int(_unit(seed, "pv", i) * 10)
        dur = round(5.0 + _unit(seed, "dur", i) * 70.0, 1)
        engaged = _unit(seed, "eng", i) < (0.25 + 0.05 * min(pv, 8))
        rows.append({
            "date_of_visit": d.isoformat(),
            "visitor_id": "%03d" % i,
            "page_views": str(pv),
            "session_duration_seconds": str(dur),
            "traffic_source": src,
            "user_engaged": "True" if engaged else "False",
        })
    _ANALYTICS_CACHE[key] = rows
    return rows


def analytics_daily(rows, metric: str, time_min=None, time_max=None, traffic_source=None) -> dict:
    """Per-day aggregate of the analytics rows between time_min and time_max (inclusive dates).

    metric: total_visits | engaged_users | average_session_duration | traffic_source
    Only days that have at least one visit in the range are reported.
    """
    lo = time_min or "0000-00-00"
    hi = time_max or "9999-99-99"
    per_day: dict = {}
    for r in rows:
        d = r["date_of_visit"]
        if d < lo or d > hi:
            continue
        per_day.setdefault(d, []).append(r)
    out = {}
    for d in sorted(per_day):
        rs = per_day[d]
        if metric == "total_visits":
            out[d] = len(rs)
        elif metric == "engaged_users":
            out[d] = sum(1 for r in rs if r["user_engaged"] == "True")
        elif metric == "average_session_duration":
            out[d] = round(sum(float(r["session_duration_seconds"]) for r in rs) / len(rs), 2)
        elif metric == "traffic_source":
            out[d] = sum(1 for r in rs if r["traffic_source"] == traffic_source)
        else:
            raise ValueError(metric)
    return out


# ---------------------------------------------------------------------------------------------
# Argument schemas (derived from the tool descriptions in tools.json)
# ---------------------------------------------------------------------------------------------

LIST_NAMES = ["Backlog", "In Progress", "In Review", "Completed"]
BOARDS = ["Back end", "Front end", "Design"]
STATUSES = ["Qualified", "Won", "Lost", "Lead", "Proposal"]
PRODUCTS = ["Software", "Hardware", "Services", "Consulting", "Training"]
PLOT_VALUES = ["total_visits", "session_duration_seconds", "user_engaged", "visits_direct",
               "visits_referral", "visits_search_engine", "visits_social_media"]
PLOT_TYPES = ["bar", "line", "scatter", "histogram"]
EVENT_FIELDS = ["event_id", "event_name", "participant_email", "event_start", "duration"]
EVENT_UPDATE_FIELDS = ["event_name", "participant_email", "event_start", "duration"]
EMAIL_INFO_FIELDS = ["email_id", "sender", "subject", "sent_date", "body", "inbox/outbox"]
CUSTOMER_UPDATE_FIELDS = ["customer_name", "assigned_to_email", "customer_email", "customer_phone",
                          "last_contact_date", "product_interest", "status", "notes", "follow_up_by"]
TASK_FIELDS = ["task_id", "task_name", "assigned_to_email", "list_name", "due_date", "board"]
TASK_UPDATE_FIELDS = ["task_name", "assigned_to_email", "list_name", "due_date", "board"]

# kind: str | id | date | datetime | email | enum | int | text (str, empty allowed)
# each param: (name, kind, required, extra)
SCHEMAS = {
    "analytics.create_plot": [
        ("time_min", "date", False, None), ("time_max", "date", False, None),
        ("value_to_plot", "enum", True, PLOT_VALUES), ("plot_type", "enum", True, PLOT_TYPES)],
    "analytics.engaged_users_count": [("time_min", "date", False, None), ("time_max", "date", False, None)],
    "analytics.get_average_session_duration": [
        ("time_min", "date", False, None), ("time_max", "date", False, None)],
    "analytics.get_visitor_information_by_id": [("visitor_id", "vid", True, None)],
    "analytics.total_visits_count": [("time_min", "date", False, None), ("time_max", "date", False, None)],
    "analytics.traffic_source_count": [
        ("time_min", "date", False, None), ("time_max", "date", False, None),
        ("traffic_source", "enum", True, TRAFFIC_SOURCES)],
    "calendar.create_event": [
        ("event_name", "str", True, None), ("participant_email", "email", True, None),
        ("event_start", "datetime", True, None), ("duration", "int", True, None)],
    "calendar.delete_event": [("event_id", "id", True, None)],
    "calendar.get_event_information_by_id": [("event_id", "id", True, None),
                                             ("field", "enum", False, EVENT_FIELDS)],
    "calendar.search_events": [("query", "text", False, None), ("time_min", "bound_min", False, None),
                               ("time_max", "bound_max", False, None)],
    "calendar.update_event": [("event_id", "id", True, None), ("field", "enum", True, EVENT_UPDATE_FIELDS),
                              ("new_value", "any", True, None)],
    "company_directory.find_email_address": [("name", "str", True, None)],
    "customer_relationship_manager.add_customer": [
        ("customer_name", "str", True, None), ("assigned_to_email", "email", True, None),
        ("status", "enum", True, STATUSES), ("customer_email", "email", False, None),
        ("customer_phone", "text", False, None), ("last_contact_date", "date", False, None),
        ("product_interest", "enum", False, PRODUCTS), ("notes", "text", False, None),
        ("follow_up_by", "date", False, None)],
    "customer_relationship_manager.delete_customer": [("customer_id", "id", True, None)],
    "customer_relationship_manager.search_customers": [
        ("customer_name", "text", False, None), ("customer_email", "text", False, None),
        ("product_interest", "enum", False, PRODUCTS), ("status", "enum", False, STATUSES),
        ("assigned_to_email", "text", False, None),
        ("last_contact_date_min", "date", False, None), ("last_contact_date_max", "date", False, None),
        ("follow_up_by_min", "date", False, None), ("follow_up_by_max", "date", False, None)],
    "customer_relationship_manager.update_customer": [
        ("customer_id", "id", True, None), ("field", "enum", True, CUSTOMER_UPDATE_FIELDS),
        ("new_value", "any", True, None)],
    "email.delete_email": [("email_id", "id", True, None)],
    "email.forward_email": [("email_id", "id", True, None), ("recipient", "email", True, None)],
    "email.get_email_information_by_id": [
        ("email_id", "id", True, None),
        ("field", "enum", False, EMAIL_INFO_FIELDS + ["sender/recipient", "sent_datetime"])],
    "email.reply_email": [("email_id", "id", True, None), ("body", "text", True, None)],
    "email.search_emails": [("query", "text", False, None), ("date_min", "bound_min", False, None),
                            ("date_max", "bound_max", False, None)],
    "email.send_email": [("recipient", "email", True, None), ("subject", "text", False, None),
                         ("body", "text", False, None)],
    "project_management.create_task": [
        ("task_name", "str", True, None), ("assigned_to_email", "email", True, None),
        ("list_name", "enum", True, LIST_NAMES), ("due_date", "date", True, None),
        ("board", "enum", True, BOARDS)],
    "project_management.delete_task": [("task_id", "id", True, None)],
    "project_management.get_task_information_by_id": [("task_id", "id", True, None),
                                                      ("field", "enum", False, TASK_FIELDS)],
    "project_management.search_tasks": [
        ("task_name", "text", False, None), ("assigned_to_email", "text", False, None),
        ("list_name", "enum", False, LIST_NAMES), ("due_date", "date", False, None),
        ("board", "enum", False, BOARDS)],
    "project_management.update_task": [("task_id", "id", True, None), ("field", "enum", True, TASK_UPDATE_FIELDS),
                                       ("new_value", "any", True, None)],
}

TOOL_NAMES = sorted(SCHEMAS)


def _squash(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower())


_TOOL_ALIASES = {}
for _t in TOOL_NAMES:
    _TOOL_ALIASES[_squash(_t)] = _t
    _dom, _fn = _t.split(".", 1)
    if _dom == "customer_relationship_manager":
        _TOOL_ALIASES[_squash("crm." + _fn)] = _t
    if _dom == "company_directory":
        _TOOL_ALIASES[_squash("directory." + _fn)] = _t


def resolve_tool(name):
    """Canonical tool name for `name` (exact, or same name modulo separators/case), else None."""
    if not isinstance(name, str):
        return None
    if name in SCHEMAS:
        return name
    return _TOOL_ALIASES.get(_squash(name))


class ToolError(Exception):
    pass


# ---------------------------------------------------------------------------------------------
# Value parsing / normalisation helpers
# ---------------------------------------------------------------------------------------------

_DATE_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")
_DT_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})[ T](\d{1,2}):(\d{2})(?::(\d{2}))?$")
_EMAIL_RE = re.compile(r"^[^@\s,;<>]+@[^@\s,;<>]+$")


def parse_date(s):
    """'YYYY-MM-DD' (a trailing time part is tolerated and dropped) -> date, else None."""
    if not isinstance(s, str):
        return None
    s = s.strip()
    m = _DATE_RE.match(s)
    if not m:
        m2 = _DT_RE.match(s)
        if not m2:
            return None
        m = m2
    try:
        return _dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return None


def parse_datetime(s, allow_date_only=False, end_of_day=False):
    if not isinstance(s, str):
        return None
    s = s.strip()
    m = _DT_RE.match(s)
    if m:
        try:
            return _dt.datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)), int(m.group(4)),
                                int(m.group(5)), int(m.group(6) or 0))
        except ValueError:
            return None
    if allow_date_only:
        d = parse_date(s) if _DATE_RE.match(s) else None
        if d is not None:
            if end_of_day:
                return _dt.datetime(d.year, d.month, d.day, 23, 59, 59)
            return _dt.datetime(d.year, d.month, d.day)
    return None


def fmt_dt(x: _dt.datetime) -> str:
    return x.strftime("%Y-%m-%d %H:%M:%S")


def _enum_key(s: str) -> str:
    return re.sub(r"[\s_\-]+", "", s.strip().lower())


def norm_enum(value, options):
    if not isinstance(value, str):
        return None
    k = _enum_key(value)
    for o in options:
        if _enum_key(o) == k:
            return o
    return None


def norm_id(value, width=8):
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        if value < 0:
            return None
        value = str(value)
    if not isinstance(value, str):
        return None
    v = value.strip()
    if v.isdigit() and len(v) < width:
        v = v.zfill(width)
    return v


def norm_duration(value):
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        f = float(value)
    elif isinstance(value, str):
        try:
            f = float(value.strip())
        except ValueError:
            return None
    else:
        return None
    if f != f or f <= 0 or f != int(f) or f > 24 * 60 * 31:
        return None
    return str(int(f))


def valid_email(value):
    return isinstance(value, str) and bool(_EMAIL_RE.match(value.strip()))


# ---------------------------------------------------------------------------------------------
# Environment
# ---------------------------------------------------------------------------------------------

TABLES = {  # state key -> id column
    "calendar_events": "event_id",
    "crm_data": "customer_id",
    "emails": "email_id",
    "project_tasks": "task_id",
}


class Env:
    def __init__(self, pre_states_dir=None):
        self._dir = pre_states_dir or os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES
        self._state = None
        self._task_id = None
        self._now = parse_datetime(DEFAULT_NOW)
        self._next_id = {}

    # ---------------------------------------------------------------- lifecycle
    def _pre_state_file(self, task_id):
        fname = TASK_PRE_STATE.get(task_id)
        if fname is None:
            idx_path = os.path.join(os.path.dirname(os.path.abspath(self._dir)), "pre_state_index.json")
            try:
                with open(idx_path, encoding="utf-8") as f:
                    idx = json.load(f)
                if task_id in idx:
                    fname = os.path.basename(idx[task_id])
            except Exception:
                fname = None
        if fname is None:
            raise ValueError("unknown task id %r" % (task_id,))
        return os.path.join(self._dir, os.path.basename(fname))

    def reset(self, task_id: str) -> None:
        path = self._pre_state_file(task_id)
        with open(path, encoding="utf-8") as f:
            st = json.load(f)
        # normalise the table containers: seed = {id: row}, new = [row, ...]
        for tname, idcol in TABLES.items():
            tab = st.setdefault(tname, {})
            seed = tab.get("seed")
            if isinstance(seed, list):
                tab["seed"] = {str(r.get(idcol)): r for r in seed if isinstance(r, dict)}
            elif not isinstance(seed, dict):
                tab["seed"] = {}
            new = tab.get("new")
            if isinstance(new, dict):
                tab["new"] = list(new.values())
            elif not isinstance(new, list):
                tab["new"] = []
        plots = st.setdefault("plots_data", {"columns": ["file_path"], "file_paths": []})
        if not isinstance(plots.get("file_paths"), list):
            plots["file_paths"] = []
        self._state = st
        self._task_id = task_id
        self._now = parse_datetime(TASK_NOW.get(task_id, DEFAULT_NOW))
        self._next_id = {}
        for tname, idcol in TABLES.items():
            mx = -1
            for r in self._rows(tname):
                v = str(r.get(idcol, ""))
                if v.isdigit():
                    mx = max(mx, int(v))
            self._next_id[tname] = mx + 1
        self._analytics = analytics_rows(st.get("analytics_data"))

    def state(self) -> dict:
        return copy.deepcopy(self._state) if self._state is not None else {}

    # ---------------------------------------------------------------- table helpers
    def _rows(self, tname):
        tab = self._state[tname]
        return list(tab["seed"].values()) + list(tab["new"])

    def _find(self, tname, rid):
        tab = self._state[tname]
        if rid in tab["seed"]:
            return tab["seed"][rid]
        idcol = TABLES[tname]
        for r in tab["new"]:
            if r.get(idcol) == rid:
                return r
        return None

    def _delete(self, tname, rid):
        tab = self._state[tname]
        if rid in tab["seed"]:
            del tab["seed"][rid]
            return True
        idcol = TABLES[tname]
        for i, r in enumerate(tab["new"]):
            if r.get(idcol) == rid:
                del tab["new"][i]
                return True
        return False

    def _insert(self, tname, row):
        idcol = TABLES[tname]
        rid = "%08d" % self._next_id[tname]
        self._next_id[tname] += 1
        cols = self._state[tname].get("columns") or list(row.keys())
        full = {}
        for c in cols:
            full[c] = row.get(c)
        full[idcol] = rid
        for k, v in row.items():
            if k not in full:
                full[k] = v
        self._state[tname]["new"].append(full)
        return rid

    # ---------------------------------------------------------------- dispatcher
    def call(self, tool: str, args: dict) -> dict:
        try:
            shown_args = copy.deepcopy(args)
        except Exception:
            shown_args = args if isinstance(args, dict) else repr(args)
        canonical = resolve_tool(tool)
        entry = {"tool": canonical or tool, "args": shown_args, "ok": False, "result": None, "error": None}
        try:
            json.dumps(entry["tool"])
        except Exception:
            entry["tool"] = repr(tool)
        try:
            json.dumps(entry["args"])
        except Exception:
            entry["args"] = repr(args)
        if canonical is None:
            entry["error"] = "unknown tool %r" % (tool if isinstance(tool, str) else str(tool),)
            return entry
        if self._state is None:
            entry["error"] = "environment not initialised: call reset(task_id) first"
            return entry
        try:
            if args is None:
                args = {}
            if not isinstance(args, dict):
                raise ToolError("arguments must be a JSON object")
            clean = self._validate(canonical, args)
            handler = getattr(self, "_t_" + canonical.replace(".", "__"))
            result = handler(**clean)
            json.dumps(result)
            entry["ok"] = True
            entry["result"] = result
        except ToolError as e:
            entry["error"] = str(e)
        except Exception as e:  # never crash
            entry["error"] = "internal error: %s: %s" % (type(e).__name__, e)
        return entry

    def _validate(self, tool, args):
        schema = SCHEMAS[tool]
        names = [p[0] for p in schema]
        for k in args:
            if k not in names:
                raise ToolError("unexpected argument %r for %s; allowed arguments: %s"
                                % (k, tool, ", ".join(names)))
        out = {}
        for name, kind, required, extra in schema:
            v = args.get(name)
            if v is None:
                if required:
                    raise ToolError("missing required argument %r for %s" % (name, tool))
                out[name] = None
                continue
            if kind == "any":
                if isinstance(v, bool) or not isinstance(v, (str, int, float)):
                    raise ToolError("argument %r must be a string" % name)
                if isinstance(v, float) and (v != v or v in (float("inf"), float("-inf"))):
                    raise ToolError("argument %r must be a string" % name)
                out[name] = v if isinstance(v, str) else (str(int(v)) if float(v) == int(v) else str(v))
                continue
            if kind == "int":
                nv = norm_duration(v)
                if nv is None:
                    raise ToolError("argument %r must be a positive whole number of minutes, got %r"
                                    % (name, v))
                out[name] = nv
                continue
            if kind == "id":
                nv = norm_id(v)
                if not nv:
                    raise ToolError("argument %r must be an 8-digit ID string" % name)
                out[name] = nv
                continue
            if kind == "vid":
                nv = norm_id(v, width=3)
                if not nv:
                    raise ToolError("argument %r must be a visitor ID string" % name)
                out[name] = nv
                continue
            if not isinstance(v, str):
                raise ToolError("argument %r must be a string" % name)
            if kind == "str":
                if not v.strip():
                    raise ToolError("argument %r must not be empty" % name)
                out[name] = v.strip()
            elif kind == "text":
                out[name] = v
            elif kind == "email":
                if not valid_email(v):
                    raise ToolError("argument %r must be a single email address, got %r" % (name, v))
                out[name] = v.strip()
            elif kind == "enum":
                nv = norm_enum(v, extra)
                if nv is None:
                    raise ToolError("invalid value %r for %r; must be one of: %s"
                                    % (v, name, ", ".join(extra)))
                out[name] = nv
            elif kind == "date":
                d = parse_date(v)
                if d is None:
                    raise ToolError("argument %r must be a date in format YYYY-MM-DD, got %r" % (name, v))
                out[name] = d.isoformat()
            elif kind == "datetime":
                d = parse_datetime(v)
                if d is None:
                    raise ToolError("argument %r must be in format YYYY-MM-DD HH:MM:SS, got %r" % (name, v))
                out[name] = d
            elif kind in ("bound_min", "bound_max"):
                d = parse_datetime(v, allow_date_only=True, end_of_day=(kind == "bound_max"))
                if d is None:
                    raise ToolError("argument %r must be in format YYYY-MM-DD HH:MM:SS (or YYYY-MM-DD), got %r"
                                    % (name, v))
                out[name] = d
            else:  # pragma: no cover
                raise ToolError("bad schema")
        return out

    # ---------------------------------------------------------------- analytics
    def _range(self, time_min, time_max):
        if time_min and time_max and time_min > time_max:
            raise ToolError("time_min must not be after time_max")
        return time_min, time_max

    def _t_analytics__create_plot(self, time_min, time_max, value_to_plot, plot_type):
        time_min, time_max = self._range(time_min, time_max)
        lo = time_min or ANALYTICS_FIRST_DAY.isoformat()
        hi = time_max or ANALYTICS_LAST_DAY.isoformat()
        path = "plots/%s_%s_%s_%s.png" % (lo, hi, value_to_plot, plot_type)
        fps = self._state["plots_data"]["file_paths"]
        if path not in fps:
            fps.append(path)
        return path

    def _t_analytics__engaged_users_count(self, time_min, time_max):
        time_min, time_max = self._range(time_min, time_max)
        return analytics_daily(self._analytics, "engaged_users", time_min, time_max)

    def _t_analytics__get_average_session_duration(self, time_min, time_max):
        time_min, time_max = self._range(time_min, time_max)
        return analytics_daily(self._analytics, "average_session_duration", time_min, time_max)

    def _t_analytics__total_visits_count(self, time_min, time_max):
        time_min, time_max = self._range(time_min, time_max)
        return analytics_daily(self._analytics, "total_visits", time_min, time_max)

    def _t_analytics__traffic_source_count(self, time_min, time_max, traffic_source):
        time_min, time_max = self._range(time_min, time_max)
        return analytics_daily(self._analytics, "traffic_source", time_min, time_max, traffic_source)

    def _t_analytics__get_visitor_information_by_id(self, visitor_id):
        for r in self._analytics:
            if r["visitor_id"] == visitor_id:
                return dict(r)
        raise ToolError("visitor_id %r not found" % visitor_id)

    # ---------------------------------------------------------------- calendar
    @staticmethod
    def _event_span(e):
        s = parse_datetime(str(e.get("event_start", "")))
        try:
            dur = int(float(str(e.get("duration"))))
        except Exception:
            dur = 0
        if s is None:
            return None, None
        return s, s + _dt.timedelta(minutes=dur)

    def _t_calendar__create_event(self, event_name, participant_email, event_start, duration):
        row = {"event_name": event_name, "participant_email": participant_email,
               "event_start": fmt_dt(event_start), "duration": duration}
        return self._insert("calendar_events", row)

    def _t_calendar__delete_event(self, event_id):
        if not self._delete("calendar_events", event_id):
            raise ToolError("Event not found: no event with event_id %r" % event_id)
        return "Event deleted successfully."

    def _t_calendar__get_event_information_by_id(self, event_id, field):
        e = self._find("calendar_events", event_id)
        if e is None:
            raise ToolError("Event not found: no event with event_id %r" % event_id)
        if field is None:
            return {c: e.get(c) for c in EVENT_FIELDS}
        return {field: e.get(field)}

    def _t_calendar__search_events(self, query, time_min, time_max):
        terms = _terms(query)
        out = []
        for e in self._rows("calendar_events"):
            hay = (str(e.get("event_name", "")) + " " + str(e.get("participant_email", ""))).lower()
            if any(t not in hay for t in terms):
                continue
            s, en = self._event_span(e)
            if time_min is not None and (en is None or en < time_min):
                continue
            if time_max is not None and (s is None or s > time_max):
                continue
            out.append(e)
        out.sort(key=lambda e: (str(e.get("event_start", "")), str(e.get("event_id", ""))))
        return [{c: e.get(c) for c in EVENT_FIELDS} for e in out[:5]]

    def _t_calendar__update_event(self, event_id, field, new_value):
        e = self._find("calendar_events", event_id)
        if e is None:
            raise ToolError("Event not found: no event with event_id %r" % event_id)
        if field == "event_start":
            d = parse_datetime(new_value)
            if d is None:
                raise ToolError("new_value for event_start must be in format YYYY-MM-DD HH:MM:SS")
            new_value = fmt_dt(d)
        elif field == "duration":
            nv = norm_duration(new_value)
            if nv is None:
                raise ToolError("new_value for duration must be a positive whole number of minutes")
            new_value = nv
        elif field == "participant_email":
            if not valid_email(new_value):
                raise ToolError("new_value for participant_email must be a single email address")
            new_value = new_value.strip()
        else:
            if not new_value.strip():
                raise ToolError("new_value for event_name must not be empty")
            new_value = new_value.strip()
        e[field] = new_value
        return "Event updated successfully."

    # ---------------------------------------------------------------- directory
    def _t_company_directory__find_email_address(self, name):
        terms = _terms(name)
        out = []
        for em in DIRECTORY:
            local = em.split("@")[0]
            hay = local.replace(".", " ") + " " + em
            if terms and all(t in hay for t in terms):
                out.append(em)
        return out

    # ---------------------------------------------------------------- CRM
    def _t_customer_relationship_manager__add_customer(self, customer_name, assigned_to_email, status,
                                                       customer_email, customer_phone, last_contact_date,
                                                       product_interest, notes, follow_up_by):
        row = {"customer_name": customer_name, "assigned_to_email": assigned_to_email,
               "customer_email": customer_email, "customer_phone": customer_phone,
               "last_contact_date": last_contact_date, "product_interest": product_interest,
               "status": status, "follow_up_by": follow_up_by, "notes": notes}
        return self._insert("crm_data", row)

    def _t_customer_relationship_manager__delete_customer(self, customer_id):
        if not self._delete("crm_data", customer_id):
            raise ToolError("Customer not found: no customer with customer_id %r" % customer_id)
        return "Customer deleted successfully."

    def _t_customer_relationship_manager__search_customers(self, customer_name, customer_email,
                                                           product_interest, status, assigned_to_email,
                                                           last_contact_date_min, last_contact_date_max,
                                                           follow_up_by_min, follow_up_by_max):
        out = []
        for c in self._rows("crm_data"):
            if customer_name is not None and customer_name.strip().lower() not in str(c.get("customer_name") or "").lower():
                continue
            if customer_email is not None and customer_email.strip().lower() not in str(c.get("customer_email") or "").lower():
                continue
            if assigned_to_email is not None and assigned_to_email.strip().lower() not in str(c.get("assigned_to_email") or "").lower():
                continue
            if product_interest is not None and c.get("product_interest") != product_interest:
                continue
            if status is not None and c.get("status") != status:
                continue
            ok = True
            for col, lo, hi in (("last_contact_date", last_contact_date_min, last_contact_date_max),
                                ("follow_up_by", follow_up_by_min, follow_up_by_max)):
                if lo is None and hi is None:
                    continue
                v = c.get(col)
                if not v:
                    ok = False
                    break
                if lo is not None and v < lo:
                    ok = False
                if hi is not None and v > hi:
                    ok = False
            if not ok:
                continue
            out.append(c)
        out.sort(key=lambda c: str(c.get("customer_id", "")))
        cols = self._state["crm_data"].get("columns") or list(out[0].keys() if out else [])
        return [{k: c.get(k) for k in cols} for c in out[:5]]

    def _t_customer_relationship_manager__update_customer(self, customer_id, field, new_value):
        c = self._find("crm_data", customer_id)
        if c is None:
            raise ToolError("Customer not found: no customer with customer_id %r" % customer_id)
        if field == "status":
            nv = norm_enum(new_value, STATUSES)
            if nv is None:
                raise ToolError("invalid status %r; must be one of: %s" % (new_value, ", ".join(STATUSES)))
            new_value = nv
        elif field == "product_interest":
            nv = norm_enum(new_value, PRODUCTS)
            if nv is None:
                raise ToolError("invalid product_interest %r; must be one of: %s"
                                % (new_value, ", ".join(PRODUCTS)))
            new_value = nv
        elif field in ("last_contact_date", "follow_up_by"):
            d = parse_date(new_value)
            if d is None:
                raise ToolError("new_value for %s must be a date in format YYYY-MM-DD" % field)
            new_value = d.isoformat()
        elif field in ("assigned_to_email", "customer_email"):
            if not valid_email(new_value):
                raise ToolError("new_value for %s must be a single email address" % field)
            new_value = new_value.strip()
        elif field == "customer_name":
            if not new_value.strip():
                raise ToolError("new_value for customer_name must not be empty")
            new_value = new_value.strip()
        c[field] = new_value
        return "Customer updated successfully."

    # ---------------------------------------------------------------- email
    def _t_email__delete_email(self, email_id):
        if not self._delete("emails", email_id):
            raise ToolError("Email not found: no email with email_id %r" % email_id)
        return "Email deleted successfully."

    def _now_str(self):
        return fmt_dt(self._now)

    def _t_email__forward_email(self, email_id, recipient):
        e = self._find("emails", email_id)
        if e is None:
            raise ToolError("Email not found: no email with email_id %r" % email_id)
        subj = str(e.get("subject") or "")
        row = {"inbox/outbox": "outbox", "sender/recipient": recipient,
               "subject": subj if subj.lower().startswith("fw") else "FW: " + subj,
               "sent_datetime": self._now_str(), "body": e.get("body")}
        self._insert("emails", row)
        return "Email forwarded successfully."

    def _t_email__get_email_information_by_id(self, email_id, field):
        e = self._find("emails", email_id)
        if e is None:
            raise ToolError("Email not found: no email with email_id %r" % email_id)
        mapping = {"sender": "sender/recipient", "sent_date": "sent_datetime"}
        if field is None:
            return {c: e.get(c) for c in ["email_id", "inbox/outbox", "sender/recipient", "subject",
                                          "sent_datetime", "body"]}
        return {field: e.get(mapping.get(field, field))}

    def _t_email__reply_email(self, email_id, body):
        e = self._find("emails", email_id)
        if e is None:
            raise ToolError("Email not found: no email with email_id %r" % email_id)
        subj = str(e.get("subject") or "")
        row = {"inbox/outbox": "outbox", "sender/recipient": e.get("sender/recipient"),
               "subject": subj if subj.lower().startswith("re:") else "Re: " + subj,
               "sent_datetime": self._now_str(), "body": body}
        self._insert("emails", row)
        return "Email replied successfully."

    def _t_email__search_emails(self, query, date_min, date_max):
        terms = _terms(query)
        out = []
        for e in self._rows("emails"):
            hay = " ".join(str(e.get(c) or "") for c in ("subject", "body", "sender/recipient")).lower()
            if any(t not in hay for t in terms):
                continue
            sent = parse_datetime(str(e.get("sent_datetime", "")))
            if date_min is not None and (sent is None or sent < date_min):
                continue
            if date_max is not None and (sent is None or sent > date_max):
                continue
            out.append(e)
        out.sort(key=lambda e: (str(e.get("sent_datetime", "")), str(e.get("email_id", ""))), reverse=True)
        cols = ["email_id", "inbox/outbox", "subject", "sender/recipient", "sent_datetime", "body"]
        return [{c: e.get(c) for c in cols} for e in out[:5]]

    def _t_email__send_email(self, recipient, subject, body):
        row = {"inbox/outbox": "outbox", "sender/recipient": recipient, "subject": subject or "",
               "sent_datetime": self._now_str(), "body": body or ""}
        self._insert("emails", row)
        return "Email sent successfully."

    # ---------------------------------------------------------------- project management
    def _t_project_management__create_task(self, task_name, assigned_to_email, list_name, due_date, board):
        row = {"task_name": task_name, "assigned_to_email": assigned_to_email, "list_name": list_name,
               "due_date": due_date, "board": board}
        return self._insert("project_tasks", row)

    def _t_project_management__delete_task(self, task_id):
        if not self._delete("project_tasks", task_id):
            raise ToolError("Task not found: no task with task_id %r" % task_id)
        return "Task deleted successfully."

    def _t_project_management__get_task_information_by_id(self, task_id, field):
        t = self._find("project_tasks", task_id)
        if t is None:
            raise ToolError("Task not found: no task with task_id %r" % task_id)
        if field is None:
            return {c: t.get(c) for c in TASK_FIELDS}
        return {field: t.get(field)}

    def _t_project_management__search_tasks(self, task_name, assigned_to_email, list_name, due_date, board):
        out = []
        for t in self._rows("project_tasks"):
            if task_name is not None and task_name.strip().lower() not in str(t.get("task_name") or "").lower():
                continue
            if assigned_to_email is not None and assigned_to_email.strip().lower() not in str(t.get("assigned_to_email") or "").lower():
                continue
            if list_name is not None and t.get("list_name") != list_name:
                continue
            if board is not None and t.get("board") != board:
                continue
            if due_date is not None and t.get("due_date") != due_date:
                continue
            out.append(t)
        out.sort(key=lambda t: str(t.get("task_id", "")))
        return [{c: t.get(c) for c in TASK_FIELDS} for t in out[:200]]

    def _t_project_management__update_task(self, task_id, field, new_value):
        t = self._find("project_tasks", task_id)
        if t is None:
            raise ToolError("Task not found: no task with task_id %r" % task_id)
        if field == "list_name":
            nv = norm_enum(new_value, LIST_NAMES)
            if nv is None:
                raise ToolError("invalid list_name %r; must be one of: %s" % (new_value, ", ".join(LIST_NAMES)))
            new_value = nv
        elif field == "board":
            nv = norm_enum(new_value, BOARDS)
            if nv is None:
                raise ToolError("invalid board %r; must be one of: %s" % (new_value, ", ".join(BOARDS)))
            new_value = nv
        elif field == "due_date":
            d = parse_date(new_value)
            if d is None:
                raise ToolError("new_value for due_date must be a date in format YYYY-MM-DD")
            new_value = d.isoformat()
        elif field == "assigned_to_email":
            if not valid_email(new_value):
                raise ToolError("new_value for assigned_to_email must be a single email address")
            new_value = new_value.strip()
        else:
            if not new_value.strip():
                raise ToolError("new_value for task_name must not be empty")
            new_value = new_value.strip()
        t[field] = new_value
        return "Task updated successfully."


def _terms(query):
    if not query:
        return []
    out = []
    for w in str(query).lower().split():
        w = w.strip("'\"`“”‘’")
        if w:
            out.append(w)
    return out
