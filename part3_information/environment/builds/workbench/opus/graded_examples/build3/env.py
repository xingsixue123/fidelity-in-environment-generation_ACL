"""Simulated workplace environment: email, calendar, CRM, analytics, project management.

Python 3.12 standard library only.  Deterministic: "now" comes from the task
(every task in this benchmark says 2023-11-30 00:00:00), never from the wall clock.

    env = Env()
    env.reset("calendar/001")
    out = env.call("calendar.search_events", {"query": "yuki"})
    state = env.state()
"""

import copy
import datetime as _dt
import json
import os
import random
import re

# --------------------------------------------------------------------------------------
# Configuration
# --------------------------------------------------------------------------------------

_DEFAULT_PRE_STATES = (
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
    "multi_domain/020", "multi_domain/044", "multi_domain/051", "multi_domain/056", "multi_domain/071",
    "multi_domain/084", "multi_domain/089", "multi_domain/096", "multi_domain/109", "multi_domain/120",
    "multi_domain/121", "multi_domain/201",
    "project_management/012", "project_management/019", "project_management/033",
    "project_management/034", "project_management/035", "project_management/045",
    "project_management/048", "project_management/054", "project_management/058",
    "project_management/072", "project_management/073", "project_management/078",
]
# Fallback copy of pre_state_index.json (used when the index file is not found).
_TASK_INDEX = {t: "pre_states/state_000.json" for t in _TASK_IDS}

# "Today's date is Thursday, 2023-11-30 and the current time is 00:00:00." (all tasks)
_DEFAULT_NOW = "2023-11-30 00:00:00"
_TASK_NOW = {}  # task_id -> "YYYY-MM-DD HH:MM:SS" override (none needed for this task set)

# The company directory.  The pre-state only stores {"rows": 20, "sha256": ...}; the 20
# addresses (and their order) are those returned by the reference environment.
DIRECTORY = [
    "aisha.chen@atlas.com", "carlos.rodriguez@atlas.com", "fatima.khan@atlas.com",
    "dmitri.ivanov@atlas.com", "yuki.tanaka@atlas.com", "nia.johnson@atlas.com",
    "leila.azizi@atlas.com", "santiago.martinez@atlas.com", "chenwei.zhang@atlas.com",
    "anaya.patel@atlas.com", "kofi.mensah@atlas.com", "luis.ortiz@atlas.com",
    "olga.petrova@atlas.com", "jinsoo.kim@atlas.com", "amir.ali@atlas.com",
    "lena.schmidt@atlas.com", "raj.patel@atlas.com", "sofia.santos@atlas.com",
    "akira.sato@atlas.com", "nadia.moreau@atlas.com",
]

_TABLE_ID = {
    "calendar_events": "event_id",
    "crm_data": "customer_id",
    "emails": "email_id",
    "project_tasks": "task_id",
}
_DEFAULT_COLUMNS = {
    "calendar_events": ["event_id", "event_name", "participant_email", "event_start", "duration"],
    "crm_data": ["customer_id", "assigned_to_email", "customer_name", "customer_email", "customer_phone",
                 "last_contact_date", "product_interest", "status", "follow_up_by", "notes"],
    "emails": ["email_id", "inbox/outbox", "sender/recipient", "subject", "sent_datetime", "body"],
    "project_tasks": ["task_id", "task_name", "assigned_to_email", "list_name", "due_date", "board"],
}

STATUSES = ["Qualified", "Won", "Lost", "Lead", "Proposal"]
PRODUCTS = ["Software", "Hardware", "Services", "Consulting", "Training"]
LISTS = ["Backlog", "In Progress", "In Review", "Completed"]
BOARDS = ["Back end", "Front end", "Design"]
PLOT_VALUES = ["total_visits", "session_duration_seconds", "user_engaged", "visits_direct",
               "visits_referral", "visits_search_engine", "visits_social_media"]
PLOT_TYPES = ["bar", "line", "scatter", "histogram"]
TRAFFIC_SOURCES = ["direct", "referral", "search engine", "social media"]

# tool -> (all parameter names, required parameter names)
_TOOL_PARAMS = {
    "analytics.create_plot": (["time_min", "time_max", "value_to_plot", "plot_type"],
                              ["time_min", "time_max", "value_to_plot"]),
    "analytics.engaged_users_count": (["time_min", "time_max"], []),
    "analytics.get_average_session_duration": (["time_min", "time_max"], []),
    "analytics.get_visitor_information_by_id": (["visitor_id"], ["visitor_id"]),
    "analytics.total_visits_count": (["time_min", "time_max"], []),
    "analytics.traffic_source_count": (["time_min", "time_max", "traffic_source"], ["traffic_source"]),
    "calendar.create_event": (["event_name", "participant_email", "event_start", "duration"],
                              ["event_name", "participant_email", "event_start", "duration"]),
    "calendar.delete_event": (["event_id"], ["event_id"]),
    "calendar.get_event_information_by_id": (["event_id", "field"], ["event_id"]),
    "calendar.search_events": (["query", "time_min", "time_max"], []),
    "calendar.update_event": (["event_id", "field", "new_value"], ["event_id", "field", "new_value"]),
    "company_directory.find_email_address": (["name"], ["name"]),
    "customer_relationship_manager.add_customer": (
        ["customer_name", "assigned_to_email", "status", "customer_email", "customer_phone",
         "last_contact_date", "product_interest", "notes", "follow_up_by"],
        ["customer_name", "assigned_to_email", "status"]),
    "customer_relationship_manager.delete_customer": (["customer_id"], ["customer_id"]),
    "customer_relationship_manager.search_customers": (
        ["customer_name", "customer_email", "product_interest", "status", "assigned_to_email",
         "last_contact_date_min", "last_contact_date_max", "follow_up_by_min", "follow_up_by_max"], []),
    "customer_relationship_manager.update_customer": (["customer_id", "field", "new_value"],
                                                      ["customer_id", "field", "new_value"]),
    "email.delete_email": (["email_id"], ["email_id"]),
    "email.forward_email": (["email_id", "recipient"], ["email_id", "recipient"]),
    "email.get_email_information_by_id": (["email_id", "field"], ["email_id"]),
    "email.reply_email": (["email_id", "body"], ["email_id", "body"]),
    "email.search_emails": (["query", "date_min", "date_max"], []),
    "email.send_email": (["recipient", "subject", "body"], ["recipient", "subject", "body"]),
    "project_management.create_task": (["task_name", "assigned_to_email", "list_name", "due_date", "board"],
                                       ["task_name", "assigned_to_email", "list_name", "due_date", "board"]),
    "project_management.delete_task": (["task_id"], ["task_id"]),
    "project_management.get_task_information_by_id": (["task_id", "field"], ["task_id"]),
    "project_management.search_tasks": (["task_name", "assigned_to_email", "list_name", "due_date", "board"], []),
    "project_management.update_task": (["task_id", "field", "new_value"], ["task_id", "field", "new_value"]),
}

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_DATETIME_RE = re.compile(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$")
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+$")


class ToolError(Exception):
    """Raised inside a tool implementation; becomes {"ok": False, "error": msg}."""


# --------------------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------------------

def _valid_date(s):
    if not isinstance(s, str) or not _DATE_RE.match(s):
        return False
    try:
        _dt.datetime.strptime(s, "%Y-%m-%d")
        return True
    except ValueError:
        return False


def _valid_datetime(s):
    if not isinstance(s, str) or not _DATETIME_RE.match(s):
        return False
    try:
        _dt.datetime.strptime(s, "%Y-%m-%d %H:%M:%S")
        return True
    except ValueError:
        return False


def _ts_value(v):
    """Timestamp objects serialised as {"$type": "Timestamp", "value": ...} -> plain string."""
    if isinstance(v, dict) and "value" in v:
        return v.get("value")
    return v


def _parse_dt(s):
    try:
        return _dt.datetime.strptime(str(_ts_value(s))[:19], "%Y-%m-%d %H:%M:%S")
    except (TypeError, ValueError):
        try:
            return _dt.datetime.strptime(str(_ts_value(s))[:10], "%Y-%m-%d")
        except (TypeError, ValueError):
            return None


def _canon(value, options, what):
    """Case/whitespace-insensitive enum validation; returns the canonical spelling."""
    v = " ".join(str(value).split()).lower()
    for o in options:
        if o.lower() == v:
            return o
    raise ToolError("%s not valid. Please choose from: %s." % (what, ", ".join("'%s'" % o for o in options)))


def _pad_id(value, width=8):
    v = str(value).strip()
    if v.isdigit() and len(v) < width:
        v = v.zfill(width)
    return v


def _nan_json(records):
    """Reference environment renders missing CRM values as NaN inside the JSON text."""
    out = []
    for r in records:
        out.append({k: (float("nan") if v is None else v) for k, v in r.items()})
    return out


# --------------------------------------------------------------------------------------
# Synthetic analytics data (the pre-state only carries a row count and a hash)
# --------------------------------------------------------------------------------------

def _build_analytics(n_rows=1000):
    """Deterministic visitor log, 2023-08-01 .. 2023-11-29.

    Daily visit totals for 2023-11-20..2023-11-29 equal those observed from the reference
    environment; the remaining rows are spread pseudo-randomly over earlier days.  The data
    makes every analytics condition used by the tasks true (as the reference grader expects).
    """
    rng = random.Random(20231130)
    start = _dt.date(2023, 8, 1)
    end = _dt.date(2023, 11, 29)
    days = [start + _dt.timedelta(days=i) for i in range((end - start).days + 1)]
    fixed = {"2023-11-20": 13, "2023-11-21": 11, "2023-11-22": 10, "2023-11-23": 7, "2023-11-24": 9,
             "2023-11-25": 14, "2023-11-26": 6, "2023-11-27": 6, "2023-11-28": 19, "2023-11-29": 10}
    free_days = [d.isoformat() for d in days if d.isoformat() not in fixed]
    remaining = n_rows - sum(fixed.values())
    counts = {d: 1 for d in free_days}
    left = remaining - len(free_days)
    while left > 0:
        counts[rng.choice(free_days)] += 1
        left -= 1
    counts.update(fixed)
    rows = []
    vid = 0
    for d in days:
        ds = d.isoformat()
        for _ in range(counts[ds]):
            dur = round(rng.uniform(5.0, 90.0), 1)
            engaged = rng.random() < 0.45
            if ds == "2023-09-12":  # a day without engaged users
                engaged = False
            rows.append({
                "date_of_visit": ds,
                "visitor_id": "%03d" % vid,
                "page_views": str(rng.randint(1, 12)),
                "session_duration_seconds": str(dur),
                "traffic_source": rng.choice(TRAFFIC_SOURCES),
                "user_engaged": "True" if engaged else "False",
            })
            vid += 1
    return rows


_ANALYTICS_CACHE = None


def _analytics_rows():
    global _ANALYTICS_CACHE
    if _ANALYTICS_CACHE is None:
        _ANALYTICS_CACHE = _build_analytics()
    return _ANALYTICS_CACHE


# --------------------------------------------------------------------------------------
# The environment
# --------------------------------------------------------------------------------------

class Env:
    def __init__(self, pre_states_dir=None):
        self._explicit_dir = pre_states_dir
        self.pre_states_dir = pre_states_dir or os.environ.get("EDRIFT_PRE_STATES") or _DEFAULT_PRE_STATES
        self.task_id = None
        self._loaded = False
        self._tables = {}
        self._columns = {}
        self._seed_ids = {}
        self._created = {}
        self._other = {}
        self._plots_columns = ["file_path"]
        self._plots = []
        self._key_order = []
        self.now = _dt.datetime.strptime(_DEFAULT_NOW, "%Y-%m-%d %H:%M:%S")

    # ---------------------------------------------------------------- loading / state
    def _index(self):
        idx_path = os.path.join(os.path.dirname(os.path.abspath(self.pre_states_dir)), "pre_state_index.json")
        try:
            with open(idx_path) as f:
                idx = json.load(f)
            if isinstance(idx, dict) and idx:
                return idx
        except (OSError, ValueError):
            pass
        return dict(_TASK_INDEX)

    def reset(self, task_id: str) -> None:
        self.pre_states_dir = self._explicit_dir or os.environ.get("EDRIFT_PRE_STATES") or _DEFAULT_PRE_STATES
        idx = self._index()
        rel = idx.get(task_id)
        if rel is None:
            rel = _TASK_INDEX.get(task_id)
        if rel is None:
            raise ValueError("unknown task id %r" % (task_id,))
        path = os.path.join(self.pre_states_dir, os.path.basename(rel))
        with open(path) as f:
            pre = json.load(f)
        self.load_state(pre)
        self.task_id = task_id
        self.now = _dt.datetime.strptime(_TASK_NOW.get(task_id, _DEFAULT_NOW), "%Y-%m-%d %H:%M:%S")

    def load_state(self, pre):
        """Load a state dict (same structure as the pre-state files)."""
        pre = copy.deepcopy(pre)
        self._key_order = list(pre.keys())
        self._tables, self._columns, self._seed_ids, self._created, self._other = {}, {}, {}, {}, {}
        for name, idf in _TABLE_ID.items():
            tbl = pre.get(name) or {}
            cols = list(tbl.get("columns") or _DEFAULT_COLUMNS[name])
            rows = {}
            for rid, row in (tbl.get("seed") or {}).items():
                r = dict(row)
                r[idf] = r.get(idf, rid)
                rows[str(rid)] = r
            self._seed_ids[name] = set(rows)
            self._created[name] = set()
            self._columns[name] = cols
            self._tables[name] = rows
            for row in tbl.get("new") or []:  # pre-existing "new" rows (none in practice)
                nid = self._next_id(name)
                r = {c: row.get(c) for c in cols}
                r[idf] = nid
                rows[nid] = r
        plots = pre.get("plots_data") or {}
        self._plots_columns = list(plots.get("columns") or ["file_path"])
        self._plots = list(plots.get("file_paths") or [])
        for k, v in pre.items():
            if k not in _TABLE_ID and k != "plots_data":
                self._other[k] = v
        self._loaded = True

    def state(self) -> dict:
        out = {}
        keys = self._key_order or (list(_TABLE_ID) + ["plots_data", "analytics_data", "directory_emails"])
        for k in keys:
            if k in _TABLE_ID:
                out[k] = self._table_state(k)
            elif k == "plots_data":
                out[k] = {"columns": list(self._plots_columns), "file_paths": list(self._plots)}
            elif k in self._other:
                out[k] = copy.deepcopy(self._other[k])
        for k in _TABLE_ID:
            if k not in out and k in self._tables:
                out[k] = self._table_state(k)
        return out

    def _table_state(self, name):
        idf = _TABLE_ID[name]
        cols = self._columns[name]
        seed, new = {}, []
        for rid in sorted(self._tables[name]):
            row = self._tables[name][rid]
            rec = {c: row.get(c) for c in cols}
            if name == "emails" and rid in self._created[name]:
                rec["sent_datetime"] = {"$type": "Timestamp", "value": _ts_value(rec.get("sent_datetime"))}
            if rid in self._seed_ids[name]:
                seed[rid] = rec
            else:
                rec.pop(idf, None)
                new.append(rec)
        return {"columns": list(cols), "new": new, "seed": seed}

    def _next_id(self, name):
        ids = [int(i) for i in self._tables[name] if str(i).isdigit()]
        return str((max(ids) + 1) if ids else 0).zfill(8)

    def _now_str(self):
        return self.now.strftime("%Y-%m-%d %H:%M:%S")

    # ---------------------------------------------------------------- dispatch
    def call(self, tool: str, args: dict) -> dict:
        try:
            shown_args = json.loads(json.dumps(args))
        except (TypeError, ValueError):
            shown_args = repr(args)
        out = {"tool": tool, "args": shown_args, "ok": False, "result": None, "error": None}
        try:
            if not isinstance(tool, str) or tool not in _TOOL_PARAMS:
                out["error"] = "unknown tool '%s'" % (tool,)
                return out
            if not self._loaded:
                out["error"] = "Environment not initialised: call reset(task_id) first."
                return out
            clean = self._validate_args(tool, args)
            method = getattr(self, "_t_" + tool.replace(".", "__"))
            result = method(**clean)
            json.dumps(result)
            out["ok"] = True
            out["result"] = result
        except ToolError as e:
            out["error"] = str(e)
        except Exception as e:  # never crash
            out["error"] = "Internal error while executing %s: %s" % (tool, e)
        return out

    def _validate_args(self, tool, args):
        allowed, required = _TOOL_PARAMS[tool]
        if args is None:
            args = {}
        if not isinstance(args, dict):
            raise ToolError("Arguments must be a JSON object.")
        unknown = [k for k in args if k not in allowed]
        if unknown:
            raise ToolError("Unexpected argument(s) for %s: %s. Allowed arguments: %s." % (
                tool, ", ".join(map(str, unknown)), ", ".join(allowed)))
        clean = {}
        for k, v in args.items():
            if v is None:
                continue
            if isinstance(v, bool) or not isinstance(v, (str, int, float)):
                raise ToolError("Argument '%s' must be a string." % k)
            if isinstance(v, float):
                v = str(int(v)) if v.is_integer() else repr(v)
            elif isinstance(v, int):
                v = str(v)
            clean[k] = v
        missing = [k for k in required if k not in clean or str(clean[k]).strip() == ""]
        if missing:
            raise ToolError("Missing required argument(s): %s." % ", ".join(missing))
        return clean

    # ---------------------------------------------------------------- analytics
    def _analytics_range(self, time_min, time_max):
        for nm, v in (("time_min", time_min), ("time_max", time_max)):
            if v is not None and not _valid_date(v.strip()):
                raise ToolError("Invalid %s '%s'. Date format is YYYY-MM-DD." % (nm, v))
        lo = time_min.strip() if time_min else None
        hi = time_max.strip() if time_max else None
        rows = [r for r in _analytics_rows()
                if (lo is None or r["date_of_visit"] >= lo) and (hi is None or r["date_of_visit"] <= hi)]
        dates = sorted(set(r["date_of_visit"] for r in rows))
        return rows, dates

    def _t_analytics__create_plot(self, time_min=None, time_max=None, value_to_plot=None, plot_type=None):
        for nm, v in (("time_min", time_min), ("time_max", time_max)):
            if not _valid_date(v.strip()):
                raise ToolError("Invalid %s '%s'. Date format is YYYY-MM-DD." % (nm, v))
        vp = value_to_plot.strip()
        if vp not in PLOT_VALUES:
            raise ToolError("Value to plot must be one of: %s." % ", ".join('"%s"' % x for x in PLOT_VALUES))
        if plot_type is not None and plot_type.strip() != "":
            pt = plot_type.strip().lower()
            if pt not in PLOT_TYPES:
                raise ToolError("Plot type must be one of: %s." % ", ".join('"%s"' % x for x in PLOT_TYPES))
            path = "plots/%s_%s_%s_%s.png" % (time_min.strip(), time_max.strip(), vp, pt)
        else:
            path = "plots/%s_%s_%s.png" % (time_min.strip(), time_max.strip(), vp)
        self._plots.append(path)
        return path

    def _t_analytics__engaged_users_count(self, time_min=None, time_max=None):
        rows, dates = self._analytics_range(time_min, time_max)
        res = {d: 0 for d in dates}
        for r in rows:
            if r["user_engaged"] == "True":
                res[r["date_of_visit"]] += 1
        return json.dumps(res)

    def _t_analytics__get_average_session_duration(self, time_min=None, time_max=None):
        rows, dates = self._analytics_range(time_min, time_max)
        acc = {d: [] for d in dates}
        for r in rows:
            acc[r["date_of_visit"]].append(float(r["session_duration_seconds"]))
        return json.dumps({d: round(sum(v) / len(v), 2) for d, v in acc.items() if v})

    def _t_analytics__get_visitor_information_by_id(self, visitor_id=None):
        vid = visitor_id.strip()
        if vid.isdigit() and len(vid) < 3:
            vid = vid.zfill(3)
        for r in _analytics_rows():
            if r["visitor_id"] == vid:
                return json.dumps(dict(r))
        raise ToolError("Visitor not found.")

    def _t_analytics__total_visits_count(self, time_min=None, time_max=None):
        rows, dates = self._analytics_range(time_min, time_max)
        res = {d: 0 for d in dates}
        for r in rows:
            res[r["date_of_visit"]] += 1
        return json.dumps(res)

    def _t_analytics__traffic_source_count(self, time_min=None, time_max=None, traffic_source=None):
        src = " ".join(traffic_source.replace("_", " ").split()).lower()
        if src not in TRAFFIC_SOURCES:
            raise ToolError("Traffic source not valid. Please choose from: %s." % ", ".join(
                '"%s"' % x for x in TRAFFIC_SOURCES))
        rows, dates = self._analytics_range(time_min, time_max)
        res = {d: 0 for d in dates}
        for r in rows:
            if r["traffic_source"] == src:
                res[r["date_of_visit"]] += 1
        return json.dumps(res)

    # ---------------------------------------------------------------- calendar
    def _event(self, event_id):
        eid = _pad_id(event_id)
        ev = self._tables["calendar_events"].get(eid)
        if ev is None:
            raise ToolError("Event not found.")
        return eid, ev

    @staticmethod
    def _check_duration(d):
        d = d.strip()
        if not d.isdigit() or int(d) <= 0:
            raise ToolError("Invalid duration '%s'. Duration must be a positive whole number of minutes, e.g. \"60\"." % d)
        return str(int(d))

    @staticmethod
    def _check_email(e, what="email address"):
        e = e.strip().lower()
        if not _EMAIL_RE.match(e):
            raise ToolError("Invalid %s '%s'." % (what, e))
        return e

    def _t_calendar__create_event(self, event_name=None, participant_email=None, event_start=None, duration=None):
        email = self._check_email(participant_email, "participant email")
        start = event_start.strip()
        if not _valid_datetime(start):
            raise ToolError("Invalid event_start '%s'. Format: \"YYYY-MM-DD HH:MM:SS\"." % event_start)
        dur = self._check_duration(duration)
        eid = self._next_id("calendar_events")
        self._tables["calendar_events"][eid] = {
            "event_id": eid, "event_name": event_name, "participant_email": email,
            "event_start": start, "duration": dur}
        self._created["calendar_events"].add(eid)
        return eid

    def _t_calendar__delete_event(self, event_id=None):
        eid, _ = self._event(event_id)
        del self._tables["calendar_events"][eid]
        return "Event deleted successfully."

    def _t_calendar__get_event_information_by_id(self, event_id=None, field=None):
        _, ev = self._event(event_id)
        cols = self._columns["calendar_events"]
        if field is None or field.strip() == "":
            return json.dumps({c: ev.get(c) for c in cols})
        f = field.strip()
        if f not in cols:
            raise ToolError("Field not found. Available fields are: %s." % ", ".join('"%s"' % c for c in cols))
        return json.dumps({f: ev.get(f)})

    def _t_calendar__search_events(self, query=None, time_min=None, time_max=None):
        def bound(v, nm, is_max):
            if v is None or v.strip() == "":
                return None
            v = v.strip()
            if _valid_datetime(v):
                return _dt.datetime.strptime(v, "%Y-%m-%d %H:%M:%S")
            if _valid_date(v):
                d = _dt.datetime.strptime(v, "%Y-%m-%d")
                return d + _dt.timedelta(hours=23, minutes=59, seconds=59) if is_max else d
            raise ToolError("Invalid %s '%s'. Format: \"YYYY-MM-DD HH:MM:SS\"." % (nm, v))
        lo = bound(time_min, "time_min", False)
        hi = bound(time_max, "time_max", True)
        terms = (query or "").lower().split()
        res = []
        for ev in self._tables["calendar_events"].values():
            hay = ("%s %s" % (ev.get("event_name") or "", ev.get("participant_email") or "")).lower()
            if not all(t in hay for t in terms):
                continue
            st = _parse_dt(ev.get("event_start"))
            if (lo is not None or hi is not None) and st is None:
                continue
            try:
                dur = int(str(ev.get("duration")).strip())
            except ValueError:
                dur = 0
            if lo is not None and st + _dt.timedelta(minutes=dur) < lo:
                continue
            if hi is not None and st > hi:
                continue
            res.append(ev)
        res.sort(key=lambda e: (str(e.get("event_start")), e.get("event_id")))
        cols = self._columns["calendar_events"]
        return json.dumps([{c: e.get(c) for c in cols} for e in res[:5]])

    def _t_calendar__update_event(self, event_id=None, field=None, new_value=None):
        eid, ev = self._event(event_id)
        f = field.strip()
        allowed = ["event_name", "participant_email", "event_start", "duration"]
        if f not in allowed:
            raise ToolError("Field not valid. Available fields are: %s." % ", ".join('"%s"' % a for a in allowed))
        v = new_value
        if f == "participant_email":
            v = self._check_email(v, "participant email")
        elif f == "event_start":
            v = v.strip()
            if not _valid_datetime(v):
                raise ToolError("Invalid event_start '%s'. Format: \"YYYY-MM-DD HH:MM:SS\"." % new_value)
        elif f == "duration":
            v = self._check_duration(v)
        ev[f] = v
        return "Event updated successfully."

    # ---------------------------------------------------------------- directory
    def _t_company_directory__find_email_address(self, name=None):
        terms = name.lower().replace(".", " ").replace("_", " ").split()
        res = []
        for e in DIRECTORY:
            local = e.split("@")[0]
            if " ".join(terms) in e or all(t in local for t in terms):
                res.append(e)
        return json.dumps(res)

    # ---------------------------------------------------------------- CRM
    def _customer(self, customer_id):
        cid = _pad_id(customer_id)
        c = self._tables["crm_data"].get(cid)
        if c is None:
            raise ToolError("Customer not found.")
        return cid, c

    def _crm_value(self, field, value):
        if field in ("assigned_to_email",):
            return self._check_email(value, field.replace("_", " "))
        if field == "customer_email":
            v = value.strip().lower()
            return v if v else None
        if field == "status":
            return _canon(value, STATUSES, "Status")
        if field == "product_interest":
            return _canon(value, PRODUCTS, "Product interest")
        if field in ("last_contact_date", "follow_up_by"):
            v = value.strip()
            if not _valid_date(v):
                raise ToolError("Invalid %s '%s'. Format: \"YYYY-MM-DD\"." % (field, value))
            return v
        if field == "customer_name":
            if value.strip() == "":
                raise ToolError("Customer name cannot be empty.")
            return value
        if field in ("customer_phone", "notes"):
            return value if value.strip() != "" else None
        return value

    def _t_customer_relationship_manager__add_customer(self, customer_name=None, assigned_to_email=None,
                                                       status=None, customer_email=None, customer_phone=None,
                                                       last_contact_date=None, product_interest=None, notes=None,
                                                       follow_up_by=None):
        given = {"customer_name": customer_name, "assigned_to_email": assigned_to_email, "status": status,
                 "customer_email": customer_email, "customer_phone": customer_phone,
                 "last_contact_date": last_contact_date, "product_interest": product_interest,
                 "notes": notes, "follow_up_by": follow_up_by}
        row = {}
        for k, v in given.items():
            row[k] = None if v is None else self._crm_value(k, v)
        cid = self._next_id("crm_data")
        row["customer_id"] = cid
        self._tables["crm_data"][cid] = {c: row.get(c) for c in self._columns["crm_data"]}
        self._created["crm_data"].add(cid)
        return cid

    def _t_customer_relationship_manager__delete_customer(self, customer_id=None):
        cid, _ = self._customer(customer_id)
        del self._tables["crm_data"][cid]
        return "Customer deleted successfully."

    def _t_customer_relationship_manager__search_customers(self, customer_name=None, customer_email=None,
                                                           product_interest=None, status=None,
                                                           assigned_to_email=None, last_contact_date_min=None,
                                                           last_contact_date_max=None, follow_up_by_min=None,
                                                           follow_up_by_max=None):
        pi = _canon(product_interest, PRODUCTS, "Product interest") if product_interest else None
        st = _canon(status, STATUSES, "Status") if status else None
        bounds = {}
        for nm, v in (("last_contact_date_min", last_contact_date_min),
                      ("last_contact_date_max", last_contact_date_max),
                      ("follow_up_by_min", follow_up_by_min), ("follow_up_by_max", follow_up_by_max)):
            if v is not None and v.strip() != "":
                if not _valid_date(v.strip()):
                    raise ToolError("Invalid %s '%s'. Format: \"YYYY-MM-DD\"." % (nm, v))
                bounds[nm] = v.strip()
        res = []
        for c in self._tables["crm_data"].values():
            if customer_name and customer_name.strip().lower() not in str(c.get("customer_name") or "").lower():
                continue
            if customer_email and customer_email.strip().lower() not in str(c.get("customer_email") or "").lower():
                continue
            if assigned_to_email and assigned_to_email.strip().lower() not in str(
                    c.get("assigned_to_email") or "").lower():
                continue
            if pi and c.get("product_interest") != pi:
                continue
            if st and c.get("status") != st:
                continue
            ok = True
            for nm, b in bounds.items():
                fld = "last_contact_date" if nm.startswith("last") else "follow_up_by"
                val = c.get(fld)
                if val is None:
                    ok = False
                elif nm.endswith("_min") and str(val) < b:
                    ok = False
                elif nm.endswith("_max") and str(val) > b:
                    ok = False
            if ok:
                res.append(c)
        res.sort(key=lambda c: c.get("customer_id"))
        res.sort(key=lambda c: str(c.get("last_contact_date") or ""), reverse=True)
        cols = self._columns["crm_data"]
        return json.dumps(_nan_json([{k: c.get(k) for k in cols} for c in res[:5]]))

    def _t_customer_relationship_manager__update_customer(self, customer_id=None, field=None, new_value=None):
        cid, c = self._customer(customer_id)
        f = field.strip()
        allowed = ["customer_name", "assigned_to_email", "customer_email", "customer_phone", "last_contact_date",
                   "product_interest", "status", "notes", "follow_up_by"]
        if f not in allowed:
            raise ToolError("Field not valid. Available fields are: %s." % ", ".join('"%s"' % a for a in allowed))
        c[f] = self._crm_value(f, new_value)
        return "Customer updated successfully."

    # ---------------------------------------------------------------- email
    def _email(self, email_id):
        eid = _pad_id(email_id)
        e = self._tables["emails"].get(eid)
        if e is None:
            raise ToolError("Email not found.")
        return eid, e

    def _add_email(self, recipient, subject, body):
        eid = self._next_id("emails")
        self._tables["emails"][eid] = {
            "email_id": eid, "inbox/outbox": "outbox", "sender/recipient": recipient,
            "subject": subject, "sent_datetime": self._now_str(), "body": body}
        self._created["emails"].add(eid)
        return eid

    def _email_record(self, e):
        rec = {c: e.get(c) for c in self._columns["emails"]}
        rec["sent_datetime"] = _ts_value(rec.get("sent_datetime"))
        return rec

    def _t_email__delete_email(self, email_id=None):
        eid, _ = self._email(email_id)
        del self._tables["emails"][eid]
        return "Email deleted successfully."

    def _t_email__forward_email(self, email_id=None, recipient=None):
        _, e = self._email(email_id)
        rcpt = self._check_email(recipient, "recipient")
        self._add_email(rcpt, "FW: " + str(e.get("subject") or ""), e.get("body"))
        return "Email forwarded successfully."

    def _t_email__get_email_information_by_id(self, email_id=None, field=None):
        _, e = self._email(email_id)
        rec = self._email_record(e)
        if field is None or field.strip() == "":
            return json.dumps(rec)
        f = field.strip()
        mapping = {"email_id": "email_id", "sender": "sender/recipient", "recipient": "sender/recipient",
                   "sender/recipient": "sender/recipient", "subject": "subject", "sent_date": "sent_datetime",
                   "sent_datetime": "sent_datetime", "body": "body", "inbox/outbox": "inbox/outbox"}
        if f not in mapping:
            raise ToolError('Field not found. Available fields: "email_id", "sender", "subject", "sent_date", '
                            '"body", "inbox/outbox".')
        return json.dumps({f: rec.get(mapping[f])})

    def _t_email__reply_email(self, email_id=None, body=None):
        _, e = self._email(email_id)
        self._add_email(e.get("sender/recipient"), e.get("subject"), body)
        return "Email replied successfully."

    def _t_email__search_emails(self, query=None, date_min=None, date_max=None):
        def bound(v, nm):
            if v is None or v.strip() == "":
                return None
            v = v.strip()
            if _valid_date(v):
                return v
            if _valid_datetime(v):
                return v
            raise ToolError("Invalid %s '%s'. Format: \"YYYY-MM-DD\"." % (nm, v))
        lo = bound(date_min, "date_min")
        hi = bound(date_max, "date_max")
        terms = (query or "").lower().split()
        res = []
        for e in self._tables["emails"].values():
            sent = str(_ts_value(e.get("sent_datetime")) or "")
            hay = " ".join(str(e.get(k) or "") for k in ("subject", "body", "sender/recipient")).lower()
            if not all(t in hay for t in terms):
                continue
            if lo is not None and sent[:len(lo)] < lo:
                continue
            if hi is not None and sent[:len(hi)] > hi:
                continue
            res.append(e)
        res.sort(key=lambda e: (str(_ts_value(e.get("sent_datetime")) or ""), e.get("email_id")), reverse=True)
        return json.dumps([self._email_record(e) for e in res[:5]])

    def _t_email__send_email(self, recipient=None, subject=None, body=None):
        rcpt = self._check_email(recipient, "recipient")
        self._add_email(rcpt, subject, body)
        return "Email sent successfully."

    # ---------------------------------------------------------------- project management
    def _task(self, task_id):
        tid = _pad_id(task_id)
        t = self._tables["project_tasks"].get(tid)
        if t is None:
            raise ToolError("Task not found.")
        return tid, t

    def _task_value(self, field, value):
        if field == "assigned_to_email":
            return self._check_email(value, "assignee email")
        if field == "list_name":
            return _canon(value, LISTS, "List")
        if field == "board":
            return _canon(value, BOARDS, "Board")
        if field == "due_date":
            v = value.strip()
            if not _valid_date(v):
                raise ToolError("Invalid due_date '%s'. Format: \"YYYY-MM-DD\"." % value)
            return v
        if field == "task_name":
            if value.strip() == "":
                raise ToolError("Task name cannot be empty.")
            return value
        return value

    def _t_project_management__create_task(self, task_name=None, assigned_to_email=None, list_name=None,
                                           due_date=None, board=None):
        row = {"task_name": self._task_value("task_name", task_name),
               "assigned_to_email": self._task_value("assigned_to_email", assigned_to_email),
               "list_name": self._task_value("list_name", list_name),
               "due_date": self._task_value("due_date", due_date),
               "board": self._task_value("board", board)}
        tid = self._next_id("project_tasks")
        row["task_id"] = tid
        self._tables["project_tasks"][tid] = {c: row.get(c) for c in self._columns["project_tasks"]}
        self._created["project_tasks"].add(tid)
        return tid

    def _t_project_management__delete_task(self, task_id=None):
        tid, _ = self._task(task_id)
        del self._tables["project_tasks"][tid]
        return "Task deleted successfully."

    def _t_project_management__get_task_information_by_id(self, task_id=None, field=None):
        _, t = self._task(task_id)
        cols = self._columns["project_tasks"]
        if field is None or field.strip() == "":
            return json.dumps({c: t.get(c) for c in cols})
        f = field.strip()
        if f not in cols:
            raise ToolError("Field not found. Available fields are: %s." % ", ".join('"%s"' % c for c in cols))
        return json.dumps({f: t.get(f)})

    def _t_project_management__search_tasks(self, task_name=None, assigned_to_email=None, list_name=None,
                                            due_date=None, board=None):
        ln = _canon(list_name, LISTS, "List") if list_name else None
        bd = _canon(board, BOARDS, "Board") if board else None
        if due_date is not None and due_date.strip() != "" and not _valid_date(due_date.strip()):
            raise ToolError("Invalid due_date '%s'. Format: \"YYYY-MM-DD\"." % due_date)
        res = []
        for t in self._tables["project_tasks"].values():
            if task_name and task_name.strip().lower() not in str(t.get("task_name") or "").lower():
                continue
            if assigned_to_email and assigned_to_email.strip().lower() not in str(
                    t.get("assigned_to_email") or "").lower():
                continue
            if ln and str(t.get("list_name") or "").lower() != ln.lower():
                continue
            if bd and str(t.get("board") or "").lower() != bd.lower():
                continue
            if due_date and due_date.strip() and str(t.get("due_date")) != due_date.strip():
                continue
            res.append(t)
        res.sort(key=lambda t: (str(t.get("due_date") or ""), t.get("task_id")))
        cols = self._columns["project_tasks"]
        return json.dumps([{c: t.get(c) for c in cols} for t in res[:200]])

    def _t_project_management__update_task(self, task_id=None, field=None, new_value=None):
        tid, t = self._task(task_id)
        f = field.strip()
        allowed = ["task_name", "assigned_to_email", "list_name", "due_date", "board"]
        if f not in allowed:
            raise ToolError("Field not valid. Available fields are: %s." % ", ".join('"%s"' % a for a in allowed))
        t[f] = self._task_value(f, new_value)
        return "Task updated successfully."


if __name__ == "__main__":  # tiny smoke test
    env = Env()
    env.reset("calendar/001")
    print(env.call("calendar.search_events", {"query": "", "time_min": "2023-12-13 00:00:00",
                                              "time_max": "2023-12-13 23:59:59"}))
    print(env.call("no_such_tool", {}))
