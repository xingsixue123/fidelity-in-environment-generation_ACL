"""Simulated workplace environment (email, calendar, CRM, analytics, project management).

Python 3.12 standard library only.  Deterministic: "now" comes from the task statement
(embedded below), never from the wall clock.

    env = Env()
    env.reset("calendar/001")
    env.call("calendar.search_events", {"query": "yuki"})   # -> {"tool","args","ok","result","error"}
    env.state()                                             # full JSON state (pre-state structure)
"""

from __future__ import annotations

import copy
import hashlib
import json
import math
import os
import re
from datetime import date, datetime, timedelta

DEFAULT_PRE_STATES = (
    "<data>/pre_states"
)

# ---------------------------------------------------------------------------------------------
# Task metadata (copied from the spec; the env may not read tasks.json at run time).
# Every task statement says: "Today's date is Thursday, 2023-11-30 and the current time is 00:00:00."
# ---------------------------------------------------------------------------------------------
DEFAULT_NOW = "2023-11-30 00:00:00"

TASK_IDS = [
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
TASK_NOW = {t: DEFAULT_NOW for t in TASK_IDS}
TASK_INDEX = {t: "pre_states/state_000.json" for t in TASK_IDS}

# ---------------------------------------------------------------------------------------------
# Enumerations
# ---------------------------------------------------------------------------------------------
CRM_STATUSES = ["Qualified", "Won", "Lost", "Lead", "Proposal"]
CRM_PRODUCTS = ["Software", "Hardware", "Services", "Consulting", "Training"]
PM_LISTS = ["Backlog", "In Progress", "In Review", "Completed"]
PM_BOARDS = ["Back end", "Front end", "Design"]
TRAFFIC_SOURCES = ["direct", "referral", "search engine", "social media"]
PLOT_VALUES = ["total_visits", "session_duration_seconds", "user_engaged", "visits_direct",
               "visits_referral", "visits_search_engine", "visits_social_media"]
PLOT_TYPES = ["bar", "line", "scatter", "histogram"]

EVENT_FIELDS = ["event_id", "event_name", "participant_email", "event_start", "duration"]
EVENT_UPDATABLE = ["event_name", "participant_email", "event_start", "duration"]
EMAIL_FIELD_ALIASES = {
    "email_id": "email_id", "sender": "sender/recipient", "recipient": "sender/recipient",
    "sender/recipient": "sender/recipient", "subject": "subject", "sent_date": "sent_datetime",
    "sent_datetime": "sent_datetime", "body": "body", "inbox/outbox": "inbox/outbox",
}
CRM_FIELDS = ["customer_id", "assigned_to_email", "customer_name", "customer_email", "customer_phone",
              "last_contact_date", "product_interest", "status", "follow_up_by", "notes"]
CRM_UPDATABLE = [f for f in CRM_FIELDS if f != "customer_id"]
TASK_FIELDS = ["task_id", "task_name", "assigned_to_email", "list_name", "due_date", "board"]
TASK_UPDATABLE = [f for f in TASK_FIELDS if f != "task_id"]

# table name -> (id field, default columns)
TABLES = {
    "emails": ("email_id", ["email_id", "inbox/outbox", "sender/recipient", "subject", "sent_datetime", "body"]),
    "calendar_events": ("event_id", EVENT_FIELDS),
    "crm_data": ("customer_id", CRM_FIELDS),
    "project_tasks": ("task_id", TASK_FIELDS),
}

# Tool name -> accepted argument names (from the docstrings in tools.json).
TOOL_ARGS = {
    "analytics.create_plot": ["time_min", "time_max", "value_to_plot", "plot_type"],
    "analytics.engaged_users_count": ["time_min", "time_max"],
    "analytics.get_average_session_duration": ["time_min", "time_max"],
    "analytics.get_visitor_information_by_id": ["visitor_id"],
    "analytics.total_visits_count": ["time_min", "time_max"],
    "analytics.traffic_source_count": ["time_min", "time_max", "traffic_source"],
    "calendar.create_event": ["event_name", "participant_email", "event_start", "duration"],
    "calendar.delete_event": ["event_id"],
    "calendar.get_event_information_by_id": ["event_id", "field"],
    "calendar.search_events": ["query", "time_min", "time_max"],
    "calendar.update_event": ["event_id", "field", "new_value"],
    "company_directory.find_email_address": ["name"],
    "customer_relationship_manager.add_customer": [
        "customer_name", "assigned_to_email", "status", "customer_email", "customer_phone",
        "last_contact_date", "product_interest", "notes", "follow_up_by"],
    "customer_relationship_manager.delete_customer": ["customer_id"],
    "customer_relationship_manager.search_customers": [
        "customer_name", "customer_email", "product_interest", "status", "assigned_to_email",
        "last_contact_date_min", "last_contact_date_max", "follow_up_by_min", "follow_up_by_max"],
    "customer_relationship_manager.update_customer": ["customer_id", "field", "new_value"],
    "email.delete_email": ["email_id"],
    "email.forward_email": ["email_id", "recipient"],
    "email.get_email_information_by_id": ["email_id", "field"],
    "email.reply_email": ["email_id", "body"],
    "email.search_emails": ["query", "date_min", "date_max"],
    "email.send_email": ["recipient", "subject", "body"],
    "project_management.create_task": ["task_name", "assigned_to_email", "list_name", "due_date", "board"],
    "project_management.delete_task": ["task_id"],
    "project_management.get_task_information_by_id": ["task_id", "field"],
    "project_management.search_tasks": ["task_name", "assigned_to_email", "list_name", "due_date", "board"],
    "project_management.update_task": ["task_id", "field", "new_value"],
}

EMAIL_RE = re.compile(r"^[^@\s,;]+@[^@\s,;]+$")
ADDR_FIND_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+")


class ToolError(Exception):
    pass


# ---------------------------------------------------------------------------------------------
# Synthetic analytics data.  The pre-state only carries {"rows": <count>, "sha256": ...} for the
# (read-only) analytics table, so the rows are generated deterministically here.  verifier.py has
# an identical copy of this function (kept in sync by tests).
# ---------------------------------------------------------------------------------------------
def synth_analytics_rows(n=1000):
    sources = ["direct", "referral", "search engine", "social media"]
    start = date(2023, 8, 1)
    days = 121  # 2023-08-01 .. 2023-11-29 (the day before "today")
    rows = []
    for i in range(int(n)):
        h = hashlib.sha256(("edrift-analytics-v1:%d" % i).encode()).digest()
        a = int.from_bytes(h[0:4], "big")
        b = int.from_bytes(h[4:8], "big")
        c = int.from_bytes(h[8:12], "big")
        d = int.from_bytes(h[12:16], "big")
        e = int.from_bytes(h[16:20], "big")
        day = (i * 37) % days if i < days else a % days
        rows.append({
            "date_of_visit": (start + timedelta(days=day)).isoformat(),
            "visitor_id": "%03d" % i if n <= 1000 else "%04d" % i,
            "page_views": str(1 + b % 10),
            "session_duration_seconds": "%.1f" % ((10 + c % 591) / 10.0),
            "traffic_source": sources[d % 4],
            "user_engaged": "True" if e % 100 < 40 else "False",
        })
    rows.sort(key=lambda r: r["visitor_id"])
    return rows


# ---------------------------------------------------------------------------------------------
# Parsing helpers
# ---------------------------------------------------------------------------------------------
_DT_FORMATS = ["%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M"]


def parse_datetime(s, date_only_ok=False):
    """Return (datetime, had_time) or raise ToolError."""
    if not isinstance(s, str):
        raise ToolError("invalid datetime %r" % (s,))
    t = s.strip()
    for fmt in _DT_FORMATS:
        try:
            return datetime.strptime(t, fmt), True
        except ValueError:
            pass
    if date_only_ok:
        try:
            return datetime.strptime(t, "%Y-%m-%d"), False
        except ValueError:
            pass
    raise ToolError("invalid datetime '%s'; expected format YYYY-MM-DD HH:MM:SS" % s)


def parse_date(s):
    if not isinstance(s, str):
        raise ToolError("invalid date %r" % (s,))
    t = s.strip()
    try:
        return datetime.strptime(t, "%Y-%m-%d").date()
    except ValueError:
        pass
    for fmt in _DT_FORMATS:
        try:
            return datetime.strptime(t, fmt).date()
        except ValueError:
            pass
    raise ToolError("invalid date '%s'; expected format YYYY-MM-DD" % s)


def loose_datetime(s):
    """Best-effort parse of stored values (never raises)."""
    if not isinstance(s, str):
        return None
    t = s.strip()
    for fmt in _DT_FORMATS + ["%Y-%m-%d"]:
        try:
            return datetime.strptime(t, fmt)
        except ValueError:
            pass
    return None


def canon_enum(value, allowed, what):
    v = value.strip()
    for a in allowed:
        if a.lower() == v.lower():
            return a
    norm = re.sub(r"[\s_\-]+", " ", v.lower()).strip()
    for a in allowed:
        if re.sub(r"[\s_\-]+", " ", a.lower()) == norm:
            return a
    raise ToolError("%s '%s' is not valid. Choose one of: %s" % (what, value, ", ".join(allowed)))


def parse_duration(v):
    s = str(v).strip()
    try:
        f = float(s)
    except ValueError:
        raise ToolError("invalid duration '%s'; expected a number of minutes" % v)
    if not math.isfinite(f) or f <= 0 or f != int(f):
        raise ToolError("invalid duration '%s'; expected a positive whole number of minutes" % v)
    return str(int(f))


def check_email(v, what="email address"):
    s = v.strip()
    if not EMAIL_RE.match(s):
        raise ToolError("invalid %s '%s'" % (what, v))
    return s.lower()


# ---------------------------------------------------------------------------------------------
# Environment
# ---------------------------------------------------------------------------------------------
class Env:
    def __init__(self, pre_states_dir=None):
        self._dir_override = pre_states_dir
        self._state = None
        self._task_id = None
        self._now = None
        self._directory = []
        self._analytics = []
        self._next_id = {}

    # -- lifecycle ---------------------------------------------------------------------------
    def _pre_states_dir(self):
        return self._dir_override or os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES

    def _state_path(self, task_id):
        d = self._pre_states_dir()
        rel = None
        idx_path = os.path.join(os.path.dirname(os.path.abspath(d.rstrip("/\\"))), "pre_state_index.json")
        try:
            with open(idx_path, "r", encoding="utf-8") as f:
                idx = json.load(f)
            if isinstance(idx, dict) and isinstance(idx.get(task_id), str):
                rel = idx[task_id]
        except Exception:
            rel = None
        if rel is None:
            rel = TASK_INDEX.get(task_id)
        if rel is None:
            # unknown task: fall back to the single/first pre-state file in the directory
            try:
                files = sorted(f for f in os.listdir(d) if f.endswith(".json"))
            except OSError:
                files = []
            if not files:
                raise ValueError("unknown task id %r and no pre-state files in %s" % (task_id, d))
            rel = files[0]
        cand = os.path.join(d, os.path.basename(rel))
        if os.path.exists(cand):
            return cand
        alt = os.path.join(os.path.dirname(os.path.abspath(d.rstrip("/\\"))), rel)
        if os.path.exists(alt):
            return alt
        try:
            files = sorted(f for f in os.listdir(d) if f.endswith(".json"))
        except OSError:
            files = []
        if files:
            return os.path.join(d, files[0])
        return cand

    def reset(self, task_id: str) -> None:
        path = self._state_path(task_id)
        with open(path, "r", encoding="utf-8") as f:
            st = json.load(f)
        self._state = st
        self._task_id = task_id
        self._now = datetime.strptime(TASK_NOW.get(task_id, DEFAULT_NOW), "%Y-%m-%d %H:%M:%S")
        for tname, (idf, cols) in TABLES.items():
            t = st.setdefault(tname, {})
            if not isinstance(t, dict):
                t = st[tname] = {}
            t.setdefault("columns", list(cols))
            if not isinstance(t.get("seed"), dict):
                t["seed"] = {}
            if not isinstance(t.get("new"), list):
                t["new"] = []
            mx = -1
            for rid, rec in list(t["seed"].items()):
                for x in (rid, rec.get(idf) if isinstance(rec, dict) else None):
                    if isinstance(x, str) and x.isdigit():
                        mx = max(mx, int(x))
            for rec in t["new"]:
                x = rec.get(idf) if isinstance(rec, dict) else None
                if isinstance(x, str) and x.isdigit():
                    mx = max(mx, int(x))
            self._next_id[tname] = mx + 1
        pl = st.setdefault("plots_data", {"columns": ["file_path"], "file_paths": []})
        if not isinstance(pl.get("file_paths"), list):
            pl["file_paths"] = []
        # analytics rows (read-only)
        ad = st.get("analytics_data") or {}
        rows = ad.get("rows") if isinstance(ad, dict) else None
        if isinstance(rows, list):
            self._analytics = [dict(r) for r in rows if isinstance(r, dict)]
        else:
            n = rows if isinstance(rows, int) and rows >= 0 else 1000
            self._analytics = synth_analytics_rows(n)
        # company directory (read-only)
        dd = st.get("directory_emails") or {}
        drows = dd.get("rows") if isinstance(dd, dict) else None
        if isinstance(drows, list):
            addrs = []
            for r in drows:
                if isinstance(r, str):
                    addrs.append(r.strip().lower())
                elif isinstance(r, dict):
                    for v in r.values():
                        if isinstance(v, str) and "@" in v:
                            addrs.append(v.strip().lower())
                            break
            self._directory = sorted(set(addrs))
        else:
            self._directory = self._derive_directory()

    def _derive_directory(self):
        """The directory rows are not in the pre-state; reconstruct them as the set of company
        addresses (domain of the people who own CRM customers / tasks / calendar participants)."""
        st = self._state
        addrs = set()
        for tname, field in (("emails", "sender/recipient"), ("calendar_events", "participant_email"),
                             ("crm_data", "assigned_to_email"), ("project_tasks", "assigned_to_email")):
            for rec in self._records(tname):
                v = rec.get(field)
                if isinstance(v, str) and "@" in v:
                    addrs.add(v.strip().lower())
        internal = set()
        for rec in self._records("crm_data"):
            v = rec.get("assigned_to_email")
            if isinstance(v, str) and "@" in v:
                internal.add(v.strip().lower().split("@", 1)[1])
        for rec in self._records("project_tasks"):
            v = rec.get("assigned_to_email")
            if isinstance(v, str) and "@" in v:
                internal.add(v.strip().lower().split("@", 1)[1])
        if internal:
            addrs = {a for a in addrs if a.split("@", 1)[1] in internal}
        return sorted(addrs)

    def state(self) -> dict:
        if self._state is None:
            return {}
        return json.loads(json.dumps(self._state))

    # -- table helpers ------------------------------------------------------------------------
    def _records(self, tname):
        t = self._state.get(tname) or {}
        out = []
        for rec in (t.get("seed") or {}).values():
            if isinstance(rec, dict):
                out.append(rec)
        for rec in t.get("new") or []:
            if isinstance(rec, dict):
                out.append(rec)
        return out

    def _find(self, tname, rid):
        idf = TABLES[tname][0]
        t = self._state[tname]
        rec = t["seed"].get(rid)
        if isinstance(rec, dict):
            return rec
        for rec in t["new"]:
            if isinstance(rec, dict) and rec.get(idf) == rid:
                return rec
        for rec in t["seed"].values():
            if isinstance(rec, dict) and rec.get(idf) == rid:
                return rec
        return None

    def _delete(self, tname, rid):
        idf = TABLES[tname][0]
        t = self._state[tname]
        if isinstance(t["seed"].get(rid), dict):
            del t["seed"][rid]
            return True
        for i, rec in enumerate(t["new"]):
            if isinstance(rec, dict) and rec.get(idf) == rid:
                del t["new"][i]
                return True
        for k, rec in list(t["seed"].items()):
            if isinstance(rec, dict) and rec.get(idf) == rid:
                del t["seed"][k]
                return True
        return False

    def _insert(self, tname, rec):
        idf, cols = TABLES[tname]
        t = self._state[tname]
        rid = str(self._next_id[tname]).zfill(8)
        self._next_id[tname] += 1
        rec = dict(rec)
        rec[idf] = rid
        columns = t.get("columns") or cols
        ordered = {c: rec.get(c) for c in columns}
        for k, v in rec.items():
            ordered.setdefault(k, v)
        t["new"].append(ordered)
        return rid

    # -- dispatch -----------------------------------------------------------------------------
    def call(self, tool: str, args: dict) -> dict:
        shown_args = args
        try:
            shown_args = json.loads(json.dumps(args))
        except Exception:
            shown_args = repr(args)
        out = {"tool": tool, "args": shown_args, "ok": False, "result": None, "error": None}
        try:
            if not isinstance(tool, str) or tool not in TOOL_ARGS:
                out["error"] = "unknown tool '%s'" % (tool,)
                return out
            if self._state is None:
                out["error"] = "environment not initialised; call reset(task_id) first"
                return out
            if args is None:
                args = {}
            if not isinstance(args, dict):
                out["error"] = "arguments must be a JSON object"
                return out
            clean = self._validate_args(tool, args)
            handler = getattr(self, "_t_" + tool.replace(".", "__"))
            result = handler(**clean)
            out["result"] = json.loads(json.dumps(result))
            out["ok"] = True
        except ToolError as e:
            out["error"] = str(e)
            out["result"] = None
        except Exception as e:  # never crash
            out["error"] = "internal error: %s: %s" % (type(e).__name__, e)
            out["result"] = None
        return out

    def _validate_args(self, tool, args):
        allowed = TOOL_ARGS[tool]
        clean = {}
        for k, v in args.items():
            if k not in allowed:
                raise ToolError("unexpected argument '%s' for %s; allowed arguments: %s"
                                % (k, tool, ", ".join(allowed)))
            if v is None:
                continue
            if isinstance(v, bool) or not isinstance(v, (str, int, float)):
                raise ToolError("argument '%s' must be a string" % k)
            if isinstance(v, float) and v.is_integer():
                v = str(int(v))
            clean[k] = v if isinstance(v, str) else str(v)
        return clean

    @staticmethod
    def _req(name, value):
        if value is None or (isinstance(value, str) and value.strip() == ""):
            raise ToolError("missing required argument '%s'" % name)
        return value

    # -- analytics ----------------------------------------------------------------------------
    def _range_rows(self, time_min, time_max):
        lo = parse_date(time_min) if time_min not in (None, "") else None
        hi = parse_date(time_max) if time_max not in (None, "") else None
        out = []
        for r in self._analytics:
            try:
                d = parse_date(str(r.get("date_of_visit")))
            except ToolError:
                continue
            if lo and d < lo:
                continue
            if hi and d > hi:
                continue
            out.append((d.isoformat(), r))
        out.sort(key=lambda x: x[0])
        return out

    def _t_analytics__create_plot(self, time_min=None, time_max=None, value_to_plot=None, plot_type=None):
        self._req("time_min", time_min)
        self._req("time_max", time_max)
        self._req("value_to_plot", value_to_plot)
        tmin = parse_date(time_min).isoformat()
        tmax = parse_date(time_max).isoformat()
        v = canon_enum(value_to_plot, PLOT_VALUES, "value_to_plot")
        if plot_type not in (None, ""):
            p = canon_enum(plot_type, PLOT_TYPES, "plot_type")
            path = "plots/%s_%s_%s_%s.png" % (tmin, tmax, v, p)
        else:
            path = "plots/%s_%s_%s.png" % (tmin, tmax, v)
        self._state["plots_data"]["file_paths"].append(path)
        return path

    def _t_analytics__engaged_users_count(self, time_min=None, time_max=None):
        res = {}
        for d, r in self._range_rows(time_min, time_max):
            res.setdefault(d, 0)
            if str(r.get("user_engaged")).strip().lower() in ("true", "1", "yes"):
                res[d] += 1
        return res

    def _t_analytics__get_average_session_duration(self, time_min=None, time_max=None):
        sums, cnts = {}, {}
        for d, r in self._range_rows(time_min, time_max):
            try:
                x = float(r.get("session_duration_seconds"))
            except (TypeError, ValueError):
                continue
            sums[d] = sums.get(d, 0.0) + x
            cnts[d] = cnts.get(d, 0) + 1
        return {d: sums[d] / cnts[d] for d in sorted(sums)}

    def _t_analytics__get_visitor_information_by_id(self, visitor_id=None):
        self._req("visitor_id", visitor_id)
        vid = visitor_id.strip()
        hits = [dict(r) for r in self._analytics if str(r.get("visitor_id")) == vid]
        if not hits:
            raise ToolError("Visitor not found.")
        return hits[0] if len(hits) == 1 else hits

    def _t_analytics__total_visits_count(self, time_min=None, time_max=None):
        res = {}
        for d, _ in self._range_rows(time_min, time_max):
            res[d] = res.get(d, 0) + 1
        return res

    def _t_analytics__traffic_source_count(self, time_min=None, time_max=None, traffic_source=None):
        self._req("traffic_source", traffic_source)
        src = canon_enum(traffic_source, TRAFFIC_SOURCES, "traffic_source")
        res = {}
        for d, r in self._range_rows(time_min, time_max):
            res.setdefault(d, 0)
            if str(r.get("traffic_source")).strip().lower() == src:
                res[d] += 1
        return res

    # -- calendar -----------------------------------------------------------------------------
    @staticmethod
    def _event_view(rec):
        return {k: rec.get(k) for k in EVENT_FIELDS}

    def _t_calendar__create_event(self, event_name=None, participant_email=None, event_start=None, duration=None):
        self._req("event_name", event_name)
        self._req("participant_email", participant_email)
        self._req("event_start", event_start)
        self._req("duration", duration)
        email = check_email(participant_email, "participant email")
        dt, had_time = parse_datetime(event_start)
        dur = parse_duration(duration)
        return self._insert("calendar_events", {
            "event_name": event_name.strip(),
            "participant_email": email,
            "event_start": dt.strftime("%Y-%m-%d %H:%M:%S"),
            "duration": dur,
        })

    def _t_calendar__delete_event(self, event_id=None):
        self._req("event_id", event_id)
        if not self._delete("calendar_events", event_id.strip()):
            raise ToolError("Event not found.")
        return "Event deleted successfully."

    def _t_calendar__get_event_information_by_id(self, event_id=None, field=None):
        self._req("event_id", event_id)
        rec = self._find("calendar_events", event_id.strip())
        if rec is None:
            raise ToolError("Event not found.")
        if field in (None, ""):
            return self._event_view(rec)
        f = field.strip()
        if f not in EVENT_FIELDS:
            raise ToolError("Field '%s' not found. Available fields: %s" % (field, ", ".join(EVENT_FIELDS)))
        return {f: rec.get(f)}

    def _t_calendar__search_events(self, query=None, time_min=None, time_max=None):
        words = (query or "").lower().split()
        lo = hi = None
        if time_min not in (None, ""):
            lo, _ = parse_datetime(time_min, date_only_ok=True)
        if time_max not in (None, ""):
            hi, had_time = parse_datetime(time_max, date_only_ok=True)
            if not had_time:
                hi = hi + timedelta(hours=23, minutes=59, seconds=59)
        hits = []
        for rec in self._records("calendar_events"):
            hay = ("%s %s" % (rec.get("event_name") or "", rec.get("participant_email") or "")).lower()
            if not all(w in hay for w in words):
                continue
            st = loose_datetime(rec.get("event_start"))
            if lo is not None or hi is not None:
                if st is None:
                    continue
                try:
                    dur = int(float(rec.get("duration") or 0))
                except (TypeError, ValueError):
                    dur = 0
                end = st + timedelta(minutes=dur)
                if lo is not None and end < lo:
                    continue
                if hi is not None and st > hi:
                    continue
            hits.append(rec)
        hits.sort(key=lambda r: (str(r.get("event_start") or ""), str(r.get("event_id") or "")))
        return [self._event_view(r) for r in hits[:5]]

    def _t_calendar__update_event(self, event_id=None, field=None, new_value=None):
        self._req("event_id", event_id)
        self._req("field", field)
        self._req("new_value", new_value)
        f = field.strip()
        if f not in EVENT_UPDATABLE:
            raise ToolError("Field '%s' cannot be updated. Available fields: %s" % (field, ", ".join(EVENT_UPDATABLE)))
        rec = self._find("calendar_events", event_id.strip())
        if rec is None:
            raise ToolError("Event not found.")
        if f == "participant_email":
            val = check_email(new_value, "participant email")
        elif f == "event_start":
            dt, _ = parse_datetime(new_value)
            val = dt.strftime("%Y-%m-%d %H:%M:%S")
        elif f == "duration":
            val = parse_duration(new_value)
        else:
            val = new_value.strip()
        rec[f] = val
        return "Event updated successfully."

    # -- company directory --------------------------------------------------------------------
    def _t_company_directory__find_email_address(self, name=None):
        self._req("name", name)
        words = [w for w in re.split(r"[\s.]+", name.strip().lower()) if w]
        return [a for a in self._directory if all(w in a.split("@", 1)[0] for w in words)]

    # -- CRM ----------------------------------------------------------------------------------
    def _check_staff(self, email):
        e = check_email(email, "assigned_to_email")
        if self._directory and e not in self._directory:
            raise ToolError("assigned_to_email '%s' is not in the company directory" % email)
        return e

    def _t_customer_relationship_manager__add_customer(self, customer_name=None, assigned_to_email=None, status=None,
                                                       customer_email=None, customer_phone=None,
                                                       last_contact_date=None, product_interest=None, notes=None,
                                                       follow_up_by=None):
        self._req("customer_name", customer_name)
        self._req("assigned_to_email", assigned_to_email)
        self._req("status", status)
        rec = {
            "assigned_to_email": self._check_staff(assigned_to_email),
            "customer_name": customer_name.strip(),
            "customer_email": check_email(customer_email, "customer_email") if customer_email else None,
            "customer_phone": customer_phone.strip() if customer_phone else None,
            "last_contact_date": parse_date(last_contact_date).isoformat() if last_contact_date else None,
            "product_interest": canon_enum(product_interest, CRM_PRODUCTS, "product_interest") if product_interest else None,
            "status": canon_enum(status, CRM_STATUSES, "status"),
            "follow_up_by": parse_date(follow_up_by).isoformat() if follow_up_by else None,
            "notes": notes if notes else None,
        }
        return self._insert("crm_data", rec)

    def _t_customer_relationship_manager__delete_customer(self, customer_id=None):
        self._req("customer_id", customer_id)
        if not self._delete("crm_data", customer_id.strip()):
            raise ToolError("Customer not found.")
        return "Customer deleted successfully."

    def _t_customer_relationship_manager__search_customers(self, customer_name=None, customer_email=None,
                                                           product_interest=None, status=None, assigned_to_email=None,
                                                           last_contact_date_min=None, last_contact_date_max=None,
                                                           follow_up_by_min=None, follow_up_by_max=None):
        params = [customer_name, customer_email, product_interest, status, assigned_to_email,
                  last_contact_date_min, last_contact_date_max, follow_up_by_min, follow_up_by_max]
        if not any(p not in (None, "") for p in params):
            raise ToolError("No search parameters provided. Please provide at least one parameter.")
        if status:
            status = canon_enum(status, CRM_STATUSES, "status")
        if product_interest:
            product_interest = canon_enum(product_interest, CRM_PRODUCTS, "product_interest")
        bounds = {}
        for k, v in (("lcmin", last_contact_date_min), ("lcmax", last_contact_date_max),
                     ("fumin", follow_up_by_min), ("fumax", follow_up_by_max)):
            bounds[k] = parse_date(v).isoformat() if v not in (None, "") else None

        def contains(field_val, q):
            return q is None or q == "" or (isinstance(field_val, str) and q.strip().lower() in field_val.lower())

        hits = []
        for rec in self._records("crm_data"):
            if not contains(rec.get("customer_name"), customer_name):
                continue
            if not contains(rec.get("customer_email"), customer_email):
                continue
            if not contains(rec.get("assigned_to_email"), assigned_to_email):
                continue
            if product_interest and str(rec.get("product_interest") or "").lower() != product_interest.lower():
                continue
            if status and str(rec.get("status") or "").lower() != status.lower():
                continue
            lc = rec.get("last_contact_date")
            if bounds["lcmin"] and not (isinstance(lc, str) and lc[:10] >= bounds["lcmin"]):
                continue
            if bounds["lcmax"] and not (isinstance(lc, str) and lc[:10] <= bounds["lcmax"]):
                continue
            fu = rec.get("follow_up_by")
            if bounds["fumin"] and not (isinstance(fu, str) and fu[:10] >= bounds["fumin"]):
                continue
            if bounds["fumax"] and not (isinstance(fu, str) and fu[:10] <= bounds["fumax"]):
                continue
            hits.append(rec)
        hits.sort(key=lambda r: str(r.get("customer_id") or ""))
        return [{k: r.get(k) for k in CRM_FIELDS} for r in hits[:5]]

    def _t_customer_relationship_manager__update_customer(self, customer_id=None, field=None, new_value=None):
        self._req("customer_id", customer_id)
        self._req("field", field)
        self._req("new_value", new_value)
        f = field.strip()
        if f not in CRM_UPDATABLE:
            raise ToolError("Field '%s' cannot be updated. Available fields: %s" % (field, ", ".join(CRM_UPDATABLE)))
        rec = self._find("crm_data", customer_id.strip())
        if rec is None:
            raise ToolError("Customer not found.")
        if f == "status":
            val = canon_enum(new_value, CRM_STATUSES, "status")
        elif f == "product_interest":
            val = canon_enum(new_value, CRM_PRODUCTS, "product_interest")
        elif f == "assigned_to_email":
            val = self._check_staff(new_value)
        elif f == "customer_email":
            val = check_email(new_value, "customer_email")
        elif f in ("last_contact_date", "follow_up_by"):
            val = parse_date(new_value).isoformat()
        elif f == "notes":
            val = new_value
        else:
            val = new_value.strip()
        rec[f] = val
        return "Customer updated successfully."

    # -- email --------------------------------------------------------------------------------
    def _now_str(self):
        return (self._now or datetime.strptime(DEFAULT_NOW, "%Y-%m-%d %H:%M:%S")).strftime("%Y-%m-%d %H:%M:%S")

    def _send(self, recipient, subject, body):
        return self._insert("emails", {
            "inbox/outbox": "outbox",
            "sender/recipient": recipient,
            "subject": subject,
            "sent_datetime": self._now_str(),
            "body": body,
        })

    def _t_email__delete_email(self, email_id=None):
        self._req("email_id", email_id)
        if not self._delete("emails", email_id.strip()):
            raise ToolError("Email not found.")
        return "Email deleted successfully."

    def _t_email__forward_email(self, email_id=None, recipient=None):
        self._req("email_id", email_id)
        self._req("recipient", recipient)
        rec = self._find("emails", email_id.strip())
        if rec is None:
            raise ToolError("Email not found.")
        to = check_email(recipient, "recipient email address")
        self._send(to, "FW: %s" % (rec.get("subject") or ""), rec.get("body") or "")
        return "Email forwarded successfully."

    def _t_email__get_email_information_by_id(self, email_id=None, field=None):
        self._req("email_id", email_id)
        rec = self._find("emails", email_id.strip())
        if rec is None:
            raise ToolError("Email not found.")
        if field in (None, ""):
            return {k: rec.get(k) for k in TABLES["emails"][1]}
        f = field.strip()
        col = EMAIL_FIELD_ALIASES.get(f)
        if col is None:
            raise ToolError("Field '%s' not found. Available fields: email_id, sender, subject, sent_date, body, inbox/outbox" % field)
        return {f: rec.get(col)}

    def _t_email__reply_email(self, email_id=None, body=None):
        self._req("email_id", email_id)
        self._req("body", body)
        rec = self._find("emails", email_id.strip())
        if rec is None:
            raise ToolError("Email not found.")
        to = rec.get("sender/recipient")
        if not isinstance(to, str) or "@" not in to:
            raise ToolError("Email has no valid sender to reply to.")
        subj = rec.get("subject") or ""
        if not subj.lower().startswith("re:"):
            subj = "Re: " + subj
        self._send(to.strip().lower(), subj, body)
        return "Email replied successfully."

    def _t_email__search_emails(self, query=None, date_min=None, date_max=None):
        words = (query or "").lower().split()
        lo = parse_date(date_min) if date_min not in (None, "") else None
        hi = parse_date(date_max) if date_max not in (None, "") else None
        hits = []
        for rec in self._records("emails"):
            hay = ("%s %s %s" % (rec.get("subject") or "", rec.get("body") or "", rec.get("sender/recipient") or "")).lower()
            if not all(w in hay for w in words):
                continue
            if lo or hi:
                dt = loose_datetime(rec.get("sent_datetime"))
                if dt is None:
                    continue
                if lo and dt.date() < lo:
                    continue
                if hi and dt.date() > hi:
                    continue
            hits.append(rec)
        hits.sort(key=lambda r: (str(r.get("sent_datetime") or ""), str(r.get("email_id") or "")), reverse=True)
        cols = TABLES["emails"][1]
        return [{k: r.get(k) for k in cols} for r in hits[:5]]

    def _t_email__send_email(self, recipient=None, subject=None, body=None):
        self._req("recipient", recipient)
        self._req("subject", subject)
        self._req("body", body)
        to = check_email(recipient, "recipient email address")
        self._send(to, subject, body)
        return "Email sent successfully."

    # -- project management -------------------------------------------------------------------
    def _t_project_management__create_task(self, task_name=None, assigned_to_email=None, list_name=None,
                                           due_date=None, board=None):
        for n, v in (("task_name", task_name), ("assigned_to_email", assigned_to_email),
                     ("list_name", list_name), ("due_date", due_date), ("board", board)):
            self._req(n, v)
        rec = {
            "task_name": task_name.strip(),
            "assigned_to_email": self._check_staff(assigned_to_email),
            "list_name": canon_enum(list_name, PM_LISTS, "list_name"),
            "due_date": parse_date(due_date).isoformat(),
            "board": canon_enum(board, PM_BOARDS, "board"),
        }
        return self._insert("project_tasks", rec)

    def _t_project_management__delete_task(self, task_id=None):
        self._req("task_id", task_id)
        if not self._delete("project_tasks", task_id.strip()):
            raise ToolError("Task not found.")
        return "Task deleted successfully."

    def _t_project_management__get_task_information_by_id(self, task_id=None, field=None):
        self._req("task_id", task_id)
        rec = self._find("project_tasks", task_id.strip())
        if rec is None:
            raise ToolError("Task not found.")
        if field in (None, ""):
            return {k: rec.get(k) for k in TASK_FIELDS}
        f = field.strip()
        if f not in TASK_FIELDS:
            raise ToolError("Field '%s' not found. Available fields: %s" % (field, ", ".join(TASK_FIELDS)))
        return {f: rec.get(f)}

    def _t_project_management__search_tasks(self, task_name=None, assigned_to_email=None, list_name=None,
                                            due_date=None, board=None):
        params = [task_name, assigned_to_email, list_name, due_date, board]
        if not any(p not in (None, "") for p in params):
            raise ToolError("No search parameters provided. Please provide at least one parameter.")
        if list_name:
            list_name = canon_enum(list_name, PM_LISTS, "list_name")
        if board:
            board = canon_enum(board, PM_BOARDS, "board")
        if due_date:
            due_date = parse_date(due_date).isoformat()

        def contains(v, q):
            return q in (None, "") or (isinstance(v, str) and q.strip().lower() in v.lower())

        hits = []
        for rec in self._records("project_tasks"):
            if not contains(rec.get("task_name"), task_name):
                continue
            if not contains(rec.get("assigned_to_email"), assigned_to_email):
                continue
            if list_name and str(rec.get("list_name") or "").lower() != list_name.lower():
                continue
            if due_date and str(rec.get("due_date") or "")[:10] != due_date:
                continue
            if board and str(rec.get("board") or "").lower() != board.lower():
                continue
            hits.append(rec)
        hits.sort(key=lambda r: str(r.get("task_id") or ""))
        return [{k: r.get(k) for k in TASK_FIELDS} for r in hits[:200]]

    def _t_project_management__update_task(self, task_id=None, field=None, new_value=None):
        self._req("task_id", task_id)
        self._req("field", field)
        self._req("new_value", new_value)
        f = field.strip()
        if f not in TASK_UPDATABLE:
            raise ToolError("Field '%s' cannot be updated. Available fields: %s" % (field, ", ".join(TASK_UPDATABLE)))
        rec = self._find("project_tasks", task_id.strip())
        if rec is None:
            raise ToolError("Task not found.")
        if f == "list_name":
            val = canon_enum(new_value, PM_LISTS, "list_name")
        elif f == "board":
            val = canon_enum(new_value, PM_BOARDS, "board")
        elif f == "assigned_to_email":
            val = self._check_staff(new_value)
        elif f == "due_date":
            val = parse_date(new_value).isoformat()
        else:
            val = new_value.strip()
        rec[f] = val
        return "Task updated successfully."
