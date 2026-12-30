"""Simulated workplace environment: email, calendar, CRM, analytics, project management.

Python 3.12 standard library only.  Deterministic: "now" comes from the task statement
(every task in the spec says "Thursday, 2023-11-30 ... 00:00:00").

    env = Env()
    env.reset("calendar/001")
    entry = env.call("calendar.search_events", {"query": "sam"})
    # -> {"tool", "args", "ok", "result", "error"}
    env.state()   # full JSON state, same structure as the pre-state files
"""
import copy
import json
import os
import random
import re
from datetime import date, datetime, timedelta

# --------------------------------------------------------------------------------------
# Configuration / constants
# --------------------------------------------------------------------------------------

DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)
DEFAULT_NOW = "2023-11-30 00:00:00"

TASK_IDS = [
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
# Fallback copy of pre_state_index.json (used when the index file cannot be read).
FALLBACK_INDEX = {tid: "pre_states/state_000.json" for tid in TASK_IDS}
# Current date/time stated in each task prompt.
TASK_NOW = {tid: DEFAULT_NOW for tid in TASK_IDS}

# Company directory.  The pre-state only carries {"rows": 20, "sha256": ...}; these are
# exactly the 20 distinct @atlas.com addresses that occur in the pre-state data.
DIRECTORY_EMAILS = [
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
TASK_LISTS = ["Backlog", "In Progress", "In Review", "Completed"]
TASK_BOARDS = ["Back end", "Front end", "Design"]
TRAFFIC_SOURCES = ["direct", "referral", "search engine", "social media"]
PLOT_VALUES = ["total_visits", "session_duration_seconds", "user_engaged", "visits_direct",
               "visits_referral", "visits_search_engine", "visits_social_media"]
PLOT_TYPES = ["bar", "line", "scatter", "histogram"]

TABLE_ID = {
    "calendar_events": "event_id",
    "emails": "email_id",
    "crm_data": "customer_id",
    "project_tasks": "task_id",
}
TABLE_COLUMNS = {
    "calendar_events": ["event_id", "event_name", "participant_email", "event_start", "duration"],
    "emails": ["email_id", "inbox/outbox", "sender/recipient", "subject", "sent_datetime", "body"],
    "crm_data": ["customer_id", "assigned_to_email", "customer_name", "customer_email",
                 "customer_phone", "last_contact_date", "product_interest", "status",
                 "follow_up_by", "notes"],
    "project_tasks": ["task_id", "task_name", "assigned_to_email", "list_name", "due_date", "board"],
}

# --------------------------------------------------------------------------------------
# Analytics data
# --------------------------------------------------------------------------------------
# The pre-state only carries {"rows": 1000, "sha256": ...} for the analytics table, so the
# rows themselves are synthesised deterministically.  The synthetic data reproduces every
# fact about the real data that the specification reveals (reference answers):
#   * 1000 visits, one row per visitor, dates 2023-09-01 .. 2023-11-29
#   * daily total visits between 6 and 21 (both attained)
#   * average session duration: 2023-10-17 = 15.3, 2023-11-16 = 41.86 (the only day > 41),
#     2023-11-27 = 22.3, 2023-11-28 = 20.3, 2023-11-29 = 20.5
#   * some days (after 2023-09-10) with zero engaged users
_ANALYTICS_CACHE = None


def synthetic_analytics_rows():
    """Return the deterministic synthetic analytics table (list of dicts)."""
    global _ANALYTICS_CACHE
    if _ANALYTICS_CACHE is not None:
        return _ANALYTICS_CACHE
    rng = random.Random(20231130)
    start, end = date(2023, 9, 1), date(2023, 11, 29)
    days = [start + timedelta(days=i) for i in range((end - start).days + 1)]
    keys = [d.isoformat() for d in days]
    fixed_count = {"2023-11-16": 10, "2023-10-09": 6, "2023-09-25": 6, "2023-11-06": 21,
                   "2023-10-23": 21}
    fixed_avg_hundredths = {"2023-10-17": 1530, "2023-11-16": 4186, "2023-11-27": 2230,
                            "2023-11-28": 2030, "2023-11-29": 2050}
    zero_engaged = {"2023-09-14", "2023-10-05", "2023-11-02"}

    counts = {}
    for k in keys:
        counts[k] = fixed_count.get(k, rng.randint(7, 15))
    adjustable = [k for k in keys if k not in fixed_count]
    total = sum(counts.values())
    i = 0
    while total != 1000:
        k = adjustable[(i * 37) % len(adjustable)]
        i += 1
        if total < 1000 and counts[k] < 20:
            counts[k] += 1
            total += 1
        elif total > 1000 and counts[k] > 7:
            counts[k] -= 1
            total -= 1

    rows = []
    for k in keys:
        n = counts[k]
        if k in fixed_avg_hundredths:
            total_tenths = fixed_avg_hundredths[k] * n // 10  # exact for the chosen n
        else:
            avg_tenths = rng.randint(120, 385)  # 12.0 .. 38.5 s
            total_tenths = avg_tenths * n
        base, rem = divmod(total_tenths, n)
        vals = [base + (1 if j < rem else 0) for j in range(n)]
        spread = max(0, min(base - 20, 150))
        for j in range(0, n - 1, 2):
            d = rng.randint(-spread, spread)
            vals[j] += d
            vals[j + 1] -= d
        for j in range(n):
            engaged = (k not in zero_engaged) and rng.random() < 0.3
            rows.append({
                "date_of_visit": k,
                "visitor_id": None,
                "page_views": rng.randint(1, 10),
                "session_duration_seconds": vals[j] / 10.0,
                "traffic_source": TRAFFIC_SOURCES[rng.randint(0, 3)],
                "user_engaged": engaged,
            })
    for idx, r in enumerate(rows):
        r["visitor_id"] = "%03d" % idx
    _ANALYTICS_CACHE = rows
    return rows


def _to_bool(v):
    if isinstance(v, bool):
        return v
    return str(v).strip().lower() in ("true", "1", "yes")


def analytics_rows_for_state(state):
    """Analytics rows for a state: embedded rows if the state carries them, else synthetic."""
    try:
        a = state.get("analytics_data") if isinstance(state, dict) else None
        raw = None
        if isinstance(a, list):
            raw = a
        elif isinstance(a, dict):
            if isinstance(a.get("rows"), list):
                raw = a["rows"]
            elif isinstance(a.get("seed"), dict):
                raw = list(a["seed"].values()) + list(a.get("new") or [])
            elif isinstance(a.get("data"), list):
                raw = a["data"]
        if raw:
            cols = a.get("columns") if isinstance(a, dict) else None
            out = []
            for r in raw:
                if isinstance(r, (list, tuple)) and cols:
                    r = dict(zip(cols, r))
                if not isinstance(r, dict):
                    continue
                out.append({
                    "date_of_visit": str(r.get("date_of_visit", ""))[:10],
                    "visitor_id": str(r.get("visitor_id", "")),
                    "page_views": r.get("page_views"),
                    "session_duration_seconds": float(r.get("session_duration_seconds") or 0),
                    "traffic_source": str(r.get("traffic_source", "")),
                    "user_engaged": _to_bool(r.get("user_engaged")),
                })
            if out:
                return out
    except Exception:
        pass
    return synthetic_analytics_rows()


def directory_for_state(state):
    """Directory e-mail addresses: embedded rows if present, else the built-in list."""
    try:
        d = state.get("directory_emails") if isinstance(state, dict) else None
        raw = None
        if isinstance(d, list):
            raw = d
        elif isinstance(d, dict) and isinstance(d.get("rows"), list):
            raw = d["rows"]
        if raw:
            out = []
            for r in raw:
                if isinstance(r, dict):
                    r = r.get("email_address") or r.get("email") or next(iter(r.values()), "")
                elif isinstance(r, (list, tuple)):
                    r = r[0] if r else ""
                r = str(r).strip()
                if "@" in r:
                    out.append(r)
            if out:
                return out
    except Exception:
        pass
    return list(DIRECTORY_EMAILS)


def daily_aggregate(rows, metric, time_min=None, time_max=None, traffic_source=None):
    """Per-day aggregate over [time_min, time_max] (inclusive, 'YYYY-MM-DD' strings).

    metric: 'visits' (count), 'engaged' (sum of user_engaged), 'duration' (mean seconds).
    Every calendar day inside the data range (clipped to the requested bounds) is reported;
    days without visits count 0 (the mean metric omits days without visits).
    """
    if not rows:
        return {}
    data_min = min(r["date_of_visit"] for r in rows)
    data_max = max(r["date_of_visit"] for r in rows)
    lo = max(time_min, data_min) if time_min else data_min
    hi = min(time_max, data_max) if time_max else data_max
    if lo > hi:
        return {}
    buckets = {}
    for r in rows:
        d = r["date_of_visit"]
        if d < lo or d > hi:
            continue
        buckets.setdefault(d, []).append(r)
    out = {}
    cur = datetime.strptime(lo, "%Y-%m-%d").date()
    last = datetime.strptime(hi, "%Y-%m-%d").date()
    while cur <= last:
        k = cur.isoformat()
        day = buckets.get(k, [])
        if metric == "visits":
            if traffic_source:
                out[k] = sum(1 for r in day if r["traffic_source"] == traffic_source)
            else:
                out[k] = len(day)
        elif metric == "engaged":
            out[k] = sum(1 for r in day if r["user_engaged"])
        elif metric == "duration":
            if day:
                out[k] = round(sum(r["session_duration_seconds"] for r in day) / len(day), 2)
        cur += timedelta(days=1)
    return out


# --------------------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------------------

class ToolError(Exception):
    pass


_EMAIL_RE = re.compile(r"^[^@\s,;<>]+@[^@\s,;<>]+$")


def _canon_choice(value, allowed, what):
    key = re.sub(r"[\s_\-]+", "", str(value).lower())
    for a in allowed:
        if re.sub(r"[\s_\-]+", "", a.lower()) == key:
            return a
    raise ToolError("Invalid %s '%s'. Must be one of: %s." % (what, value, ", ".join(allowed)))


def _parse_date(value, name):
    v = str(value).strip()
    for fmt in ("%Y-%m-%d", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M",
                "%Y-%m-%dT%H:%M"):
        try:
            return datetime.strptime(v, fmt).date()
        except ValueError:
            continue
    raise ToolError("Invalid date for '%s': '%s'. Expected format YYYY-MM-DD." % (name, value))


def _parse_datetime(value, name, date_only_end=False, require_time=False):
    v = str(value).strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M"):
        try:
            return datetime.strptime(v, fmt)
        except ValueError:
            continue
    if not require_time:
        try:
            d = datetime.strptime(v, "%Y-%m-%d")
            if date_only_end:
                d = d.replace(hour=23, minute=59, second=59)
            return d
        except ValueError:
            pass
    raise ToolError("Invalid datetime for '%s': '%s'. Expected format YYYY-MM-DD HH:MM:SS."
                    % (name, value))


def _parse_duration(value):
    v = str(value).strip().lower()
    m = re.match(r"^(\d+(?:\.\d+)?)\s*(m|min|mins|minute|minutes|h|hr|hrs|hour|hours)?$", v)
    if not m:
        raise ToolError("Invalid duration '%s'. Expected a whole number of minutes." % value)
    f = float(m.group(1))
    if m.group(2) and m.group(2).startswith("h"):
        f *= 60
    if f != f or f <= 0 or f != int(f) or f > 24 * 60 * 7:
        raise ToolError("Invalid duration '%s'. Expected a positive whole number of minutes."
                        % value)
    return str(int(f))


def _check_email(value, name):
    v = str(value).strip()
    if not _EMAIL_RE.match(v):
        raise ToolError("Invalid email address for '%s': '%s'." % (name, value))
    return v.lower()


def _check_recipients(value, name):
    parts = [p for p in re.split(r"[,;\s]+", str(value).strip()) if p]
    if not parts:
        raise ToolError("Missing required argument '%s'." % name)
    return ", ".join(_check_email(p, name) for p in parts)


# --------------------------------------------------------------------------------------
# Environment
# --------------------------------------------------------------------------------------

# tool name -> {param: required}
TOOL_PARAMS = {
    "analytics.create_plot": {"time_min": False, "time_max": False, "value_to_plot": True,
                              "plot_type": False},
    "analytics.engaged_users_count": {"time_min": False, "time_max": False},
    "analytics.get_average_session_duration": {"time_min": False, "time_max": False},
    "analytics.get_visitor_information_by_id": {"visitor_id": True},
    "analytics.total_visits_count": {"time_min": False, "time_max": False},
    "analytics.traffic_source_count": {"time_min": False, "time_max": False,
                                       "traffic_source": False},
    "calendar.create_event": {"event_name": True, "participant_email": True,
                              "event_start": True, "duration": True},
    "calendar.delete_event": {"event_id": True},
    "calendar.get_event_information_by_id": {"event_id": True, "field": False},
    "calendar.search_events": {"query": False, "time_min": False, "time_max": False},
    "calendar.update_event": {"event_id": True, "field": True, "new_value": True},
    "company_directory.find_email_address": {"name": True},
    "customer_relationship_manager.add_customer": {
        "customer_name": True, "assigned_to_email": True, "status": True,
        "customer_email": False, "customer_phone": False, "last_contact_date": False,
        "product_interest": False, "notes": False, "follow_up_by": False},
    "customer_relationship_manager.delete_customer": {"customer_id": True},
    "customer_relationship_manager.search_customers": {
        "customer_name": False, "customer_email": False, "product_interest": False,
        "status": False, "assigned_to_email": False, "last_contact_date_min": False,
        "last_contact_date_max": False, "follow_up_by_min": False, "follow_up_by_max": False},
    "customer_relationship_manager.update_customer": {"customer_id": True, "field": True,
                                                      "new_value": True},
    "email.delete_email": {"email_id": True},
    "email.forward_email": {"email_id": True, "recipient": True},
    "email.get_email_information_by_id": {"email_id": True, "field": False},
    "email.reply_email": {"email_id": True, "body": True},
    "email.search_emails": {"query": False, "date_min": False, "date_max": False},
    "email.send_email": {"recipient": True, "subject": True, "body": True},
    "project_management.create_task": {"task_name": True, "assigned_to_email": True,
                                       "list_name": True, "due_date": True, "board": True},
    "project_management.delete_task": {"task_id": True},
    "project_management.get_task_information_by_id": {"task_id": True, "field": False},
    "project_management.search_tasks": {"task_name": False, "assigned_to_email": False,
                                        "list_name": False, "due_date": False, "board": False},
    "project_management.update_task": {"task_id": True, "field": True, "new_value": True},
}

_STATE_FILE_CACHE = {}


def _pre_states_dir():
    return os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES


def _load_index(pre_dir):
    for path in (os.path.join(os.path.dirname(os.path.abspath(pre_dir)), "pre_state_index.json"),
                 os.path.join(pre_dir, "pre_state_index.json")):
        try:
            with open(path, "r", encoding="utf-8") as fh:
                idx = json.load(fh)
            if isinstance(idx, dict):
                return idx
        except (OSError, ValueError):
            continue
    return dict(FALLBACK_INDEX)


def load_pre_state(task_id):
    """Return a fresh (deep-copied) pre-state dict for task_id."""
    pre_dir = _pre_states_dir()
    idx = _load_index(pre_dir)
    rel = idx.get(task_id)
    if rel is None:
        raise ValueError("unknown task id %r" % (task_id,))
    path = os.path.join(pre_dir, os.path.basename(rel))
    if not os.path.exists(path):
        alt = os.path.join(os.path.dirname(os.path.abspath(pre_dir)), rel)
        if os.path.exists(alt):
            path = alt
    if path not in _STATE_FILE_CACHE:
        with open(path, "r", encoding="utf-8") as fh:
            _STATE_FILE_CACHE[path] = fh.read()
    return json.loads(_STATE_FILE_CACHE[path])


class Env:
    def __init__(self):
        self._state = None
        self._task_id = None
        self._now = datetime.strptime(DEFAULT_NOW, "%Y-%m-%d %H:%M:%S")
        self._max_id = {}
        self._analytics = None
        self._directory = None

    # ------------------------------------------------------------------ public API
    def reset(self, task_id):
        self._state = load_pre_state(task_id)
        self._task_id = task_id
        self._now = datetime.strptime(TASK_NOW.get(task_id, DEFAULT_NOW), "%Y-%m-%d %H:%M:%S")
        for table in TABLE_ID:
            self._normalise_table(table)
            ids = [r.get(TABLE_ID[table]) for r in self._rows(table)]
            nums = [int(i) for i in ids if isinstance(i, str) and i.isdigit()]
            self._max_id[table] = max(nums) if nums else -1
        if not isinstance(self._state.get("plots_data"), dict):
            self._state["plots_data"] = {"columns": ["file_path"], "file_paths": []}
        self._state["plots_data"].setdefault("columns", ["file_path"])
        if not isinstance(self._state["plots_data"].get("file_paths"), list):
            self._state["plots_data"]["file_paths"] = []
        self._analytics = analytics_rows_for_state(self._state)
        self._directory = directory_for_state(self._state)

    def state(self):
        if self._state is None:
            return {}
        return copy.deepcopy(self._state)

    def call(self, tool, args):
        entry = {"tool": tool, "args": args, "ok": False, "result": None, "error": None}
        try:
            entry["args"] = copy.deepcopy(args)
        except Exception:
            pass
        try:
            if self._state is None:
                raise ToolError("Environment not initialised: call reset(task_id) first.")
            if not isinstance(tool, str) or tool not in TOOL_PARAMS:
                entry["error"] = "unknown tool '%s'" % (tool,)
                return entry
            if args is None:
                args = {}
            if not isinstance(args, dict):
                raise ToolError("Arguments must be a JSON object.")
            spec = TOOL_PARAMS[tool]
            clean = {}
            for k, v in args.items():
                if k not in spec:
                    raise ToolError("Unexpected argument '%s' for %s. Allowed arguments: %s."
                                    % (k, tool, ", ".join(spec)))
                if v is None:
                    continue
                if isinstance(v, bool) or not isinstance(v, (str, int, float)):
                    raise ToolError("Argument '%s' must be a string." % k)
                if isinstance(v, float) and v == int(v):
                    v = int(v)
                v = str(v).strip()
                if v == "":
                    continue
                clean[k] = v
            for k, req in spec.items():
                if req and k not in clean:
                    raise ToolError("Missing required argument '%s' for %s." % (k, tool))
            handler = getattr(self, "_t_" + tool.replace(".", "__"))
            result = handler(clean)
            json.dumps(result)  # guarantee JSON-serialisable
            entry["ok"] = True
            entry["result"] = result
        except ToolError as exc:
            entry["ok"] = False
            entry["result"] = None
            entry["error"] = str(exc)
        except Exception as exc:  # never crash
            entry["ok"] = False
            entry["result"] = None
            entry["error"] = "Internal error: %s: %s" % (type(exc).__name__, exc)
        return entry

    # ------------------------------------------------------------------ table plumbing
    def _normalise_table(self, table):
        t = self._state.get(table)
        if not isinstance(t, dict):
            t = {"columns": list(TABLE_COLUMNS[table]), "new": [], "seed": {}}
            self._state[table] = t
        t.setdefault("columns", list(TABLE_COLUMNS[table]))
        if not isinstance(t.get("seed"), dict):
            t["seed"] = {}
        if not isinstance(t.get("new"), list):
            t["new"] = []

    def _rows(self, table):
        t = self._state[table]
        return list(t["seed"].values()) + list(t["new"])

    def _sorted_rows(self, table):
        key = TABLE_ID[table]
        return sorted(self._rows(table), key=lambda r: str(r.get(key, "")))

    def _find(self, table, row_id):
        key = TABLE_ID[table]
        t = self._state[table]
        row = t["seed"].get(row_id)
        if isinstance(row, dict) and row.get(key, row_id) == row_id:
            return row
        for r in t["new"]:
            if r.get(key) == row_id:
                return r
        for r in t["seed"].values():
            if r.get(key) == row_id:
                return r
        return None

    def _delete(self, table, row_id):
        key = TABLE_ID[table]
        t = self._state[table]
        for k in list(t["seed"].keys()):
            if t["seed"][k].get(key, k) == row_id:
                del t["seed"][k]
                return True
        for i, r in enumerate(t["new"]):
            if r.get(key) == row_id:
                del t["new"][i]
                return True
        return False

    def _insert(self, table, row):
        self._max_id[table] = self._max_id.get(table, -1) + 1
        new_id = "%08d" % self._max_id[table]
        full = {}
        for c in TABLE_COLUMNS[table]:
            full[c] = row.get(c)
        full[TABLE_ID[table]] = new_id
        self._state[table]["new"].append(full)
        return new_id

    def _now_str(self):
        return self._now.strftime("%Y-%m-%d %H:%M:%S")

    # ------------------------------------------------------------------ analytics
    def _range(self, a):
        tmin = _parse_date(a["time_min"], "time_min").isoformat() if "time_min" in a else None
        tmax = _parse_date(a["time_max"], "time_max").isoformat() if "time_max" in a else None
        if tmin and tmax and tmin > tmax:
            raise ToolError("time_min must not be after time_max.")
        return tmin, tmax

    def _t_analytics__engaged_users_count(self, a):
        tmin, tmax = self._range(a)
        return daily_aggregate(self._analytics, "engaged", tmin, tmax)

    def _t_analytics__get_average_session_duration(self, a):
        tmin, tmax = self._range(a)
        return daily_aggregate(self._analytics, "duration", tmin, tmax)

    def _t_analytics__total_visits_count(self, a):
        tmin, tmax = self._range(a)
        return daily_aggregate(self._analytics, "visits", tmin, tmax)

    def _t_analytics__traffic_source_count(self, a):
        tmin, tmax = self._range(a)
        src = None
        if "traffic_source" in a:
            src = _canon_choice(a["traffic_source"], TRAFFIC_SOURCES, "traffic_source")
        return daily_aggregate(self._analytics, "visits", tmin, tmax, traffic_source=src)

    def _t_analytics__get_visitor_information_by_id(self, a):
        vid = a["visitor_id"]
        for r in self._analytics:
            if r["visitor_id"] == vid:
                return {
                    "date_of_visit": r["date_of_visit"],
                    "visitor_id": r["visitor_id"],
                    "page_views": str(r["page_views"]),
                    "session_duration_seconds": str(r["session_duration_seconds"]),
                    "traffic_source": r["traffic_source"],
                    "user_engaged": str(bool(r["user_engaged"])),
                }
        raise ToolError("Visitor not found.")

    def _t_analytics__create_plot(self, a):
        value = _canon_choice(a["value_to_plot"], PLOT_VALUES, "value_to_plot")
        ptype = _canon_choice(a["plot_type"], PLOT_TYPES, "plot_type") if "plot_type" in a else None
        tmin, tmax = self._range(a)
        if tmin is None or tmax is None:
            dates = [r["date_of_visit"] for r in self._analytics] or ["unknown"]
            tmin = tmin or min(dates)
            tmax = tmax or max(dates)
        name = "%s_%s_%s" % (tmin, tmax, value)
        if ptype:
            name += "_" + ptype
        path = "plots/%s.png" % name
        self._state["plots_data"]["file_paths"].append(path)
        return path

    # ------------------------------------------------------------------ calendar
    def _t_calendar__create_event(self, a):
        name = a["event_name"]
        email = _check_email(a["participant_email"], "participant_email")
        start = _parse_datetime(a["event_start"], "event_start", require_time=True)
        dur = _parse_duration(a["duration"])
        return self._insert("calendar_events", {
            "event_name": name, "participant_email": email,
            "event_start": start.strftime("%Y-%m-%d %H:%M:%S"), "duration": dur})

    def _t_calendar__delete_event(self, a):
        if not self._delete("calendar_events", a["event_id"]):
            raise ToolError("Event not found.")
        return "Event deleted successfully."

    def _t_calendar__get_event_information_by_id(self, a):
        row = self._find("calendar_events", a["event_id"])
        if row is None:
            raise ToolError("Event not found.")
        if "field" not in a:
            return {c: row.get(c) for c in TABLE_COLUMNS["calendar_events"]}
        field = a["field"]
        if field not in TABLE_COLUMNS["calendar_events"]:
            raise ToolError("Field not found. Available fields: %s."
                            % ", ".join(TABLE_COLUMNS["calendar_events"]))
        return {field: row.get(field)}

    def _t_calendar__search_events(self, a):
        q = a.get("query", "").lower()
        terms = q.split()
        tmin = _parse_datetime(a["time_min"], "time_min") if "time_min" in a else None
        tmax = (_parse_datetime(a["time_max"], "time_max", date_only_end=True)
                if "time_max" in a else None)
        out = []
        for r in self._rows("calendar_events"):
            name = str(r.get("event_name") or "").lower()
            email = str(r.get("participant_email") or "").lower()
            if q:
                combined = name + " " + email
                if not (q in name or q in email or all(t in combined for t in terms)):
                    continue
            try:
                start = datetime.strptime(r["event_start"], "%Y-%m-%d %H:%M:%S")
                end = start + timedelta(minutes=int(r["duration"]))
            except Exception:
                continue
            if tmin is not None and end < tmin:
                continue
            if tmax is not None and start > tmax:
                continue
            out.append(r)
        out.sort(key=lambda r: (r["event_start"], r.get("event_id", "")))
        return [{c: r.get(c) for c in TABLE_COLUMNS["calendar_events"]} for r in out[:5]]

    def _t_calendar__update_event(self, a):
        row = self._find("calendar_events", a["event_id"])
        if row is None:
            raise ToolError("Event not found.")
        field = a["field"]
        allowed = ["event_name", "participant_email", "event_start", "duration"]
        if field not in allowed:
            raise ToolError("Invalid field '%s'. Available fields: %s." % (field, ", ".join(allowed)))
        v = a["new_value"]
        if field == "participant_email":
            v = _check_email(v, "new_value")
        elif field == "event_start":
            v = _parse_datetime(v, "new_value", require_time=True).strftime("%Y-%m-%d %H:%M:%S")
        elif field == "duration":
            v = _parse_duration(v)
        row[field] = v
        return "Event updated successfully."

    # ------------------------------------------------------------------ directory
    def _t_company_directory__find_email_address(self, a):
        name = a["name"].lower()
        tokens = [t for t in re.split(r"[\s.]+", name) if t]
        out = []
        for e in self._directory:
            el = e.lower()
            local = el.split("@")[0]
            if name in el or (tokens and all(t in local for t in tokens)):
                out.append(e)
        return out

    # ------------------------------------------------------------------ CRM
    def _crm_value(self, field, v):
        if field == "status":
            return _canon_choice(v, CRM_STATUSES, "status")
        if field == "product_interest":
            return _canon_choice(v, CRM_PRODUCTS, "product_interest")
        if field in ("last_contact_date", "follow_up_by"):
            return _parse_date(v, field).isoformat()
        if field == "assigned_to_email":
            return _check_email(v, field)
        if field == "customer_email":
            return _check_email(v, field)
        return v

    def _t_customer_relationship_manager__add_customer(self, a):
        row = {}
        for f in TABLE_COLUMNS["crm_data"][1:]:
            row[f] = self._crm_value(f, a[f]) if f in a else None
        return self._insert("crm_data", row)

    def _t_customer_relationship_manager__delete_customer(self, a):
        if not self._delete("crm_data", a["customer_id"]):
            raise ToolError("Customer not found.")
        return "Customer deleted successfully."

    def _t_customer_relationship_manager__search_customers(self, a):
        rows = self._sorted_rows("crm_data")
        for f in ("customer_name", "customer_email", "product_interest", "status",
                  "assigned_to_email"):
            if f in a:
                needle = a[f].lower()
                rows = [r for r in rows if needle in str(r.get(f) or "").lower()]
        for f, col, op in (("last_contact_date_min", "last_contact_date", "ge"),
                           ("last_contact_date_max", "last_contact_date", "le"),
                           ("follow_up_by_min", "follow_up_by", "ge"),
                           ("follow_up_by_max", "follow_up_by", "le")):
            if f in a:
                bound = _parse_date(a[f], f).isoformat()
                if op == "ge":
                    rows = [r for r in rows if r.get(col) and str(r[col]) >= bound]
                else:
                    rows = [r for r in rows if r.get(col) and str(r[col]) <= bound]
        return [{c: r.get(c) for c in TABLE_COLUMNS["crm_data"]} for r in rows[:5]]

    def _t_customer_relationship_manager__update_customer(self, a):
        row = self._find("crm_data", a["customer_id"])
        if row is None:
            raise ToolError("Customer not found.")
        field = a["field"]
        allowed = TABLE_COLUMNS["crm_data"][1:]
        if field not in allowed:
            raise ToolError("Invalid field '%s'. Available fields: %s." % (field, ", ".join(allowed)))
        row[field] = self._crm_value(field, a["new_value"])
        return "Customer updated successfully."

    # ------------------------------------------------------------------ email
    def _t_email__delete_email(self, a):
        if not self._delete("emails", a["email_id"]):
            raise ToolError("Email not found.")
        return "Email deleted successfully."

    def _send(self, recipient, subject, body):
        return self._insert("emails", {
            "inbox/outbox": "outbox", "sender/recipient": recipient, "subject": subject,
            "sent_datetime": self._now_str(), "body": body})

    def _t_email__forward_email(self, a):
        row = self._find("emails", a["email_id"])
        if row is None:
            raise ToolError("Email not found.")
        recipient = _check_recipients(a["recipient"], "recipient")
        self._send(recipient, "FW: %s" % (row.get("subject") or ""), row.get("body") or "")
        return "Email forwarded successfully."

    _EMAIL_FIELD_ALIASES = {
        "email_id": "email_id", "id": "email_id",
        "sender": "sender/recipient", "recipient": "sender/recipient",
        "sender/recipient": "sender/recipient",
        "subject": "subject", "body": "body",
        "sent_date": "sent_datetime", "sent_datetime": "sent_datetime", "date": "sent_datetime",
        "inbox/outbox": "inbox/outbox",
    }

    def _t_email__get_email_information_by_id(self, a):
        row = self._find("emails", a["email_id"])
        if row is None:
            raise ToolError("Email not found.")
        if "field" not in a:
            return {c: row.get(c) for c in TABLE_COLUMNS["emails"]}
        field = a["field"]
        col = self._EMAIL_FIELD_ALIASES.get(field)
        if col is None:
            raise ToolError("Field not found. Available fields: email_id, sender, subject, "
                            "sent_date, body, inbox/outbox.")
        return {field: row.get(col)}

    def _t_email__reply_email(self, a):
        row = self._find("emails", a["email_id"])
        if row is None:
            raise ToolError("Email not found.")
        subject = row.get("subject") or ""
        if not re.match(r"^\s*re\s*:", subject, re.I):
            subject = "Re: " + subject
        self._send(str(row.get("sender/recipient") or "").lower(), subject, a["body"])
        return "Email replied successfully."

    def _t_email__search_emails(self, a):
        words = a.get("query", "").lower().split()
        dmin = _parse_datetime(a["date_min"], "date_min") if "date_min" in a else None
        dmax = (_parse_datetime(a["date_max"], "date_max", date_only_end=True)
                if "date_max" in a else None)
        out = []
        for r in self._rows("emails"):
            combined = ("%s %s %s" % (r.get("subject") or "", r.get("body") or "",
                                      r.get("sender/recipient") or "")).lower()
            if not all(w in combined for w in words):
                continue
            try:
                sent = datetime.strptime(r["sent_datetime"], "%Y-%m-%d %H:%M:%S")
            except Exception:
                continue
            if dmin is not None and sent < dmin:
                continue
            if dmax is not None and sent > dmax:
                continue
            out.append(r)
        out.sort(key=lambda r: (r["sent_datetime"], r.get("email_id", "")), reverse=True)
        return [{c: r.get(c) for c in TABLE_COLUMNS["emails"]} for r in out[:5]]

    def _t_email__send_email(self, a):
        recipient = _check_recipients(a["recipient"], "recipient")
        self._send(recipient, a["subject"], a["body"])
        return "Email sent successfully."

    # ------------------------------------------------------------------ project management
    def _task_value(self, field, v):
        if field == "list_name":
            return _canon_choice(v, TASK_LISTS, "list_name")
        if field == "board":
            return _canon_choice(v, TASK_BOARDS, "board")
        if field == "due_date":
            return _parse_date(v, field).isoformat()
        if field == "assigned_to_email":
            return _check_email(v, field)
        return v

    def _t_project_management__create_task(self, a):
        row = {f: self._task_value(f, a[f]) for f in TABLE_COLUMNS["project_tasks"][1:]}
        return self._insert("project_tasks", row)

    def _t_project_management__delete_task(self, a):
        if not self._delete("project_tasks", a["task_id"]):
            raise ToolError("Task not found.")
        return "Task deleted successfully."

    def _t_project_management__get_task_information_by_id(self, a):
        row = self._find("project_tasks", a["task_id"])
        if row is None:
            raise ToolError("Task not found.")
        if "field" not in a:
            return {c: row.get(c) for c in TABLE_COLUMNS["project_tasks"]}
        field = a["field"]
        if field not in TABLE_COLUMNS["project_tasks"]:
            raise ToolError("Field not found. Available fields: %s."
                            % ", ".join(TABLE_COLUMNS["project_tasks"]))
        return {field: row.get(field)}

    def _t_project_management__search_tasks(self, a):
        rows = self._sorted_rows("project_tasks")
        for f in ("task_name", "assigned_to_email", "list_name", "board"):
            if f in a:
                needle = a[f].lower()
                if f in ("list_name", "board"):
                    nk = re.sub(r"[\s_\-]+", "", needle)
                    rows = [r for r in rows
                            if nk in re.sub(r"[\s_\-]+", "", str(r.get(f) or "").lower())]
                else:
                    rows = [r for r in rows if needle in str(r.get(f) or "").lower()]
        if "due_date" in a:
            d = _parse_date(a["due_date"], "due_date").isoformat()
            rows = [r for r in rows if str(r.get("due_date") or "") == d]
        return [{c: r.get(c) for c in TABLE_COLUMNS["project_tasks"]} for r in rows[:200]]

    def _t_project_management__update_task(self, a):
        row = self._find("project_tasks", a["task_id"])
        if row is None:
            raise ToolError("Task not found.")
        field = a["field"]
        allowed = TABLE_COLUMNS["project_tasks"][1:]
        if field not in allowed:
            raise ToolError("Invalid field '%s'. Available fields: %s." % (field, ", ".join(allowed)))
        row[field] = self._task_value(field, a["new_value"])
        return "Task updated successfully."
