"""Simulated workplace environment (email, calendar, CRM, project management,
analytics, company directory) for evaluating tool-using assistants.

    env = Env()
    env.reset("calendar/001")
    out = env.call("calendar.search_events", {"query": "yuki"})
    snapshot = env.state()

Python 3.12 standard library only.  Deterministic: "now" is the fixed instant
2023-11-30 00:00:00; nothing reads the wall clock.
"""

from __future__ import annotations

import copy
import datetime as _dt
import json
import math
import os
import re

DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)

NOW = _dt.datetime(2023, 11, 30, 0, 0, 0)
NOW_STR = "2023-11-30 00:00:00"

# Task -> pre-state file (copy of pre_state_index.json; used when the index
# file cannot be found next to the pre-state directory).
_TASK_IDS = (
    "calendar/001 calendar/016 calendar/021 calendar/030 calendar/038 calendar/039 "
    "calendar/060 calendar/064 calendar/069 calendar/071 calendar/078 calendar/093 "
    "customer_relationship_manager/004 customer_relationship_manager/008 "
    "customer_relationship_manager/009 customer_relationship_manager/019 "
    "customer_relationship_manager/039 customer_relationship_manager/042 "
    "customer_relationship_manager/047 customer_relationship_manager/052 "
    "customer_relationship_manager/063 customer_relationship_manager/071 "
    "customer_relationship_manager/077 customer_relationship_manager/078 "
    "email/014 email/017 email/028 email/037 email/049 email/054 email/056 email/068 "
    "email/069 email/072 email/082 email/086 multi_domain/020 multi_domain/044 "
    "multi_domain/051 multi_domain/056 multi_domain/071 multi_domain/084 multi_domain/089 "
    "multi_domain/096 multi_domain/109 multi_domain/120 multi_domain/121 multi_domain/201 "
    "project_management/012 project_management/019 project_management/033 "
    "project_management/034 project_management/035 project_management/045 "
    "project_management/048 project_management/054 project_management/058 "
    "project_management/072 project_management/073 project_management/078"
).split()
EMBEDDED_INDEX = {t: "pre_states/state_000.json" for t in _TASK_IDS}

# Table name in state() -> id column
TABLES = {
    "emails": "email_id",
    "calendar_events": "event_id",
    "crm_data": "customer_id",
    "project_tasks": "task_id",
}

CRM_STATUSES = ["Qualified", "Won", "Lost", "Lead", "Proposal"]
CRM_PRODUCTS = ["Software", "Hardware", "Services", "Consulting", "Training"]
TASK_LISTS = ["Backlog", "In Progress", "In Review", "Completed"]
TASK_BOARDS = ["Back end", "Front end", "Design"]
TRAFFIC_SOURCES = ["direct", "referral", "search engine", "social media"]
PLOT_VALUES = [
    "total_visits", "session_duration_seconds", "user_engaged", "visits_direct",
    "visits_referral", "visits_search_engine", "visits_social_media",
]
PLOT_TYPES = ["bar", "line", "scatter", "histogram"]

EVENT_UPDATE_FIELDS = ["event_name", "participant_email", "event_start", "duration"]
CUSTOMER_UPDATE_FIELDS = [
    "customer_name", "assigned_to_email", "customer_email", "customer_phone",
    "last_contact_date", "product_interest", "status", "notes", "follow_up_by",
]
TASK_UPDATE_FIELDS = ["task_name", "assigned_to_email", "list_name", "due_date", "board"]


def _quoted_list(values):
    return ", ".join("'%s'" % v for v in values)


# --------------------------------------------------------------------------
# cell helpers
# --------------------------------------------------------------------------

NAN = float("nan")  # an empty seed cell (rendered as NaN by search_customers)


def _is_nan(v):
    return isinstance(v, float) and math.isnan(v)


def _is_empty(v):
    return v is None or _is_nan(v)


class Timestamp:
    """A timestamp cell written by the app (sent_datetime of sent emails)."""

    __slots__ = ("value",)

    def __init__(self, value: str):
        self.value = value

    def __str__(self):
        return self.value

    def __repr__(self):
        return "Timestamp(%r)" % self.value


def _cell_to_json(v):
    if _is_empty(v):
        return None
    if isinstance(v, Timestamp):
        return {"$type": "Timestamp", "value": v.value}
    return v


def _cell_from_json(v):
    if v is None:
        return NAN
    if isinstance(v, dict) and v.get("$type") == "Timestamp":
        return Timestamp(str(v.get("value")))
    return v


def _cell_out(v):
    """Cell as returned by the read tools."""
    if isinstance(v, Timestamp):
        return v.value
    return v


class ToolError(Exception):
    pass


# --------------------------------------------------------------------------
# date/time parsing (a pandas.Timestamp-like parser, stdlib only)
# --------------------------------------------------------------------------

_TS_RE = re.compile(
    r"^\s*(\d{4})[-/](\d{1,2})[-/](\d{1,2})"
    r"(?:(?:[T ]|\s+)(\d{1,2}):(\d{2})(?::(\d{2})(?:\.(\d{1,9}))?)?(?:\s*([AaPp][Mm]))?)?\s*$"
)


def parse_timestamp(s):
    """Parse a date or date-time string; raise ToolError(DateParseError...)."""
    if not isinstance(s, str):
        s = str(s)
    m = _TS_RE.match(s)
    if not m:
        raise ToolError(
            "DateParseError: Unknown datetime string format, unable to parse: %s, at position 0" % s
        )
    y, mo, d, hh, mm, ss, frac, ampm = m.groups()
    hour = int(hh) if hh is not None else 0
    minute = int(mm) if mm is not None else 0
    second = int(ss) if ss is not None else 0
    micro = int((frac or "0")[:6].ljust(6, "0"))
    if ampm:
        if hour < 1 or hour > 12:
            raise ToolError("DateParseError: hour must be in 1..12: %s" % s)
        if ampm.lower() == "pm" and hour != 12:
            hour += 12
        if ampm.lower() == "am" and hour == 12:
            hour = 0
    try:
        return _dt.datetime(int(y), int(mo), int(d), hour, minute, second, micro)
    except ValueError as e:
        raise ToolError("DateParseError: %s: %s" % (e, s))


# --------------------------------------------------------------------------
# read-only analytics table (deterministic, generated once)
# --------------------------------------------------------------------------

_MASK64 = (1 << 64) - 1
ANALYTICS_SEED = 20231138


class _SplitMix64:
    def __init__(self, seed):
        self.x = seed & _MASK64

    def next(self):
        self.x = (self.x + 0x9E3779B97F4A7C15) & _MASK64
        z = self.x
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & _MASK64
        z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & _MASK64
        return z ^ (z >> 31)

    def below(self, n):
        return self.next() % n

    def unit(self):
        return (self.next() >> 11) / float(1 << 53)


def _generate_analytics():
    """1,000 visitor rows, 2023-09-01 .. 2023-11-29, every day at least one."""
    rng = _SplitMix64(ANALYTICS_SEED)
    d0 = _dt.date(2023, 9, 1)
    days = [(d0 + _dt.timedelta(days=i)).isoformat() for i in range(90)]
    dates = list(days) + [days[rng.below(90)] for _ in range(910)]
    dates.sort()
    ids = list(range(1000))
    for i in range(999, 0, -1):
        j = rng.below(i + 1)
        ids[i], ids[j] = ids[j], ids[i]
    rows = []
    for k, d in enumerate(dates):
        page_views = 1 + rng.below(10)
        duration = round(5 + rng.unit() * 55, 1)
        source = TRAFFIC_SOURCES[rng.below(4)]
        engaged = rng.unit() < 0.3
        rows.append({
            "date_of_visit": d,
            "visitor_id": str(ids[k]).zfill(3),
            "page_views": page_views,
            "session_duration_seconds": duration,
            "traffic_source": source,
            "user_engaged": engaged,
        })
    return rows


ANALYTICS_ROWS = _generate_analytics()

# --------------------------------------------------------------------------
# tool signatures: name -> ordered list of (param, default)
# --------------------------------------------------------------------------


TOOL_PARAMS = {
    "email.get_email_information_by_id": [("email_id", None), ("field", None)],
    "email.search_emails": [("query", ""), ("date_min", None), ("date_max", None)],
    "email.send_email": [("recipient", None), ("subject", None), ("body", None)],
    "email.delete_email": [("email_id", None)],
    "email.forward_email": [("email_id", None), ("recipient", None)],
    "email.reply_email": [("email_id", None), ("body", None)],
    "calendar.get_event_information_by_id": [("event_id", None), ("field", None)],
    "calendar.search_events": [("query", ""), ("time_min", None), ("time_max", None)],
    "calendar.create_event": [("event_name", None), ("participant_email", None),
                              ("event_start", None), ("duration", None)],
    "calendar.delete_event": [("event_id", None)],
    "calendar.update_event": [("event_id", None), ("field", None), ("new_value", None)],
    "customer_relationship_manager.search_customers": [
        ("customer_name", None), ("customer_email", None), ("product_interest", None),
        ("status", None), ("assigned_to_email", None), ("last_contact_date_min", None),
        ("last_contact_date_max", None), ("follow_up_by_min", None), ("follow_up_by_max", None)],
    "customer_relationship_manager.update_customer": [
        ("customer_id", None), ("field", None), ("new_value", None)],
    "customer_relationship_manager.add_customer": [
        ("customer_name", None), ("assigned_to_email", None), ("status", None),
        ("customer_email", None), ("customer_phone", None), ("last_contact_date", None),
        ("product_interest", None), ("notes", ""), ("follow_up_by", None)],
    "customer_relationship_manager.delete_customer": [("customer_id", None)],
    "project_management.get_task_information_by_id": [("task_id", None), ("field", None)],
    "project_management.search_tasks": [
        ("task_name", None), ("assigned_to_email", None), ("list_name", None),
        ("due_date", None), ("board", None)],
    "project_management.create_task": [
        ("task_name", None), ("assigned_to_email", None), ("list_name", None),
        ("due_date", None), ("board", None)],
    "project_management.delete_task": [("task_id", None)],
    "project_management.update_task": [("task_id", None), ("field", None), ("new_value", None)],
    "company_directory.find_email_address": [("name", "")],
    "analytics.get_visitor_information_by_id": [("visitor_id", None)],
    "analytics.total_visits_count": [("time_min", None), ("time_max", None)],
    "analytics.engaged_users_count": [("time_min", None), ("time_max", None)],
    "analytics.traffic_source_count": [("time_min", None), ("time_max", None),
                                       ("traffic_source", None)],
    "analytics.get_average_session_duration": [("time_min", None), ("time_max", None)],
    "analytics.create_plot": [("time_min", None), ("time_max", None),
                              ("value_to_plot", None), ("plot_type", None)],
}


def _pre_states_dir():
    return os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES


def _load_index(pre_dir):
    path = os.path.join(os.path.dirname(os.path.abspath(pre_dir)), "pre_state_index.json")
    try:
        with open(path, "r", encoding="utf-8") as f:
            idx = json.load(f)
        if isinstance(idx, dict) and idx:
            return idx
    except Exception:
        pass
    return dict(EMBEDDED_INDEX)


_FILE_CACHE: dict = {}


def _read_state_file(path):
    key = os.path.abspath(path)
    if key not in _FILE_CACHE:
        with open(path, "r", encoding="utf-8") as f:
            _FILE_CACHE[key] = json.load(f)
    return copy.deepcopy(_FILE_CACHE[key])


class Env:
    """Workplace simulator.  See module docstring."""

    def __init__(self):
        self._raw = None
        self.task_id = None

    # ------------------------------------------------------------------ API
    def reset(self, task_id: str) -> None:
        pre_dir = _pre_states_dir()
        index = _load_index(pre_dir)
        rel = index.get(task_id) or EMBEDDED_INDEX.get(task_id) or "pre_states/state_000.json"
        path = os.path.join(pre_dir, os.path.basename(rel))
        self._load(_read_state_file(path))
        self.task_id = task_id

    def call(self, tool: str, args: dict) -> dict:
        shown_args = args
        try:
            shown_args = copy.deepcopy(args)
        except Exception:
            pass
        out = {"tool": tool, "args": shown_args, "ok": False, "result": None, "error": None}
        try:
            if self._raw is None:
                self.reset("calendar/001")
            if not isinstance(tool, str) or tool not in TOOL_PARAMS:
                out["error"] = "unknown tool '%s'" % (tool,)
                return out
            if args is None:
                args = {}
            if not isinstance(args, dict):
                out["error"] = "arguments must be a JSON object"
                return out
            params = TOOL_PARAMS[tool]
            names = [p for p, _ in params]
            short = tool.split(".", 1)[1]
            for k in args:
                if k not in names:
                    out["error"] = "TypeError: %s() got an unexpected keyword argument '%s'" % (short, k)
                    return out
            kwargs = {}
            for p, default in params:
                if p in args:
                    v = args[p]
                    if v is not None and not isinstance(v, str):
                        v = str(v)
                    if v is None and p != "query":
                        v = default
                    kwargs[p] = v
                else:
                    kwargs[p] = default
            fn = getattr(self, "_t_" + tool.replace(".", "__"))
            result = fn(**kwargs)
            json.dumps(result)  # must be serialisable
            out["ok"] = True
            out["result"] = result
        except ToolError as e:
            out["ok"] = False
            out["result"] = None
            out["error"] = str(e)
        except Exception as e:  # never crash
            out["ok"] = False
            out["result"] = None
            out["error"] = "%s: %s" % (type(e).__name__, e)
        return out

    def state(self) -> dict:
        if self._raw is None:
            self.reset("calendar/001")
        st = {}
        for tname, idcol in TABLES.items():
            seed_ids = self._seed_ids[tname]
            seed, new = {}, []
            for row in self._tables[tname]:
                enc = {c: _cell_to_json(row.get(c)) for c in self._columns[tname]}
                if row[idcol] in seed_ids:
                    seed[row[idcol]] = dict(sorted(enc.items()))
                else:
                    enc.pop(idcol, None)
                    new.append(dict(sorted(enc.items())))
            new.sort(key=lambda r: json.dumps(r, sort_keys=True))
            st[tname] = {
                "columns": list(self._columns[tname]),
                "new": new,
                "seed": dict(sorted(seed.items())),
            }
        st["analytics_data"] = copy.deepcopy(self._stubs["analytics_data"])
        st["directory_emails"] = copy.deepcopy(self._stubs["directory_emails"])
        st["plots_data"] = {"columns": ["file_path"], "file_paths": sorted(self._plots)}
        return dict(sorted(st.items()))

    # ------------------------------------------------------------ internals
    def _load(self, raw):
        self._raw = raw
        self._columns, self._tables, self._seed_ids = {}, {}, {}
        for tname, idcol in TABLES.items():
            t = raw.get(tname) or {}
            cols = list(t.get("columns") or [])
            if idcol not in cols:
                cols.insert(0, idcol)
            self._columns[tname] = cols
            seed = t.get("seed") or {}
            rows = []
            for sid in sorted(seed):
                r = seed[sid]
                row = {c: _cell_from_json(r.get(c)) for c in cols}
                row[idcol] = sid
                rows.append(row)
            if tname == "calendar_events":
                # the app's calendar frame is stored sorted by start time
                rows.sort(key=lambda r: (str(r.get("event_start")), r[idcol]))
            self._seed_ids[tname] = set(seed)
            self._tables[tname] = rows
            for r in t.get("new") or []:
                row = {c: _cell_from_json(r.get(c)) for c in cols}
                row[idcol] = self._next_id(tname)
                rows.append(row)
        self._stubs = {
            "analytics_data": raw.get("analytics_data", {"rows": 1000, "sha256": None}),
            "directory_emails": raw.get("directory_emails", {"rows": 20, "sha256": None}),
        }
        plots = raw.get("plots_data") or {}
        self._plots = [str(p) for p in (plots.get("file_paths") or [])]
        # company directory: the 20 colleague addresses (15 task holders + 5 CRM owners)
        addrs = set()
        for r in self._tables["project_tasks"]:
            if isinstance(r.get("assigned_to_email"), str):
                addrs.add(r["assigned_to_email"].lower())
        for r in self._tables["crm_data"]:
            if isinstance(r.get("assigned_to_email"), str):
                addrs.add(r["assigned_to_email"].lower())
        self._directory = sorted(addrs)

    def _next_id(self, tname):
        idcol = TABLES[tname]
        ids = [int(r[idcol]) for r in self._tables[tname] if str(r[idcol]).isdigit()]
        return str((max(ids) + 1) if ids else 0).zfill(8)

    def _find(self, tname, rid):
        idcol = TABLES[tname]
        for i, r in enumerate(self._tables[tname]):
            if r[idcol] == rid:
                return i, r
        return None, None

    def _record_out(self, tname, row):
        return {c: _cell_out(row.get(c)) for c in self._columns[tname]}

    def _append_email(self, recipient, subject, body):
        row = {
            "email_id": self._next_id("emails"),
            "inbox/outbox": "outbox",
            "sender/recipient": recipient.lower(),
            "subject": subject,
            "sent_datetime": Timestamp(NOW_STR),
            "body": body,
        }
        self._tables["emails"].append(row)
        return row

    # ================================================================ EMAIL
    def _t_email__get_email_information_by_id(self, email_id, field):
        if not email_id:
            raise ToolError("Email ID not provided.")
        if not field:
            raise ToolError("Field not provided.")
        _, row = self._find("emails", email_id)
        if row is None:
            raise ToolError("Email not found.")
        alias = {"sender": "sender/recipient", "sent_date": "sent_datetime"}
        col = alias.get(field, field)
        if col not in self._columns["emails"]:
            raise ToolError("Field not found.")
        return {field: _cell_out(row.get(col))}

    def _t_email__search_emails(self, query, date_min, date_max):
        if query is None:
            raise ToolError("AttributeError: 'NoneType' object has no attribute 'lower'")
        words = query.lower().split()
        dmin = parse_timestamp(date_min).date() if date_min else None
        dmax = parse_timestamp(date_max).date() if date_max else None
        hits = []
        for pos, r in enumerate(self._tables["emails"]):
            sent = str(_cell_out(r.get("sent_datetime")))
            if dmin is not None or dmax is not None:
                d = parse_timestamp(sent).date()
                if dmin is not None and d < dmin:
                    continue
                if dmax is not None and d > dmax:
                    continue
            text = ("%s %s %s" % (r.get("subject"), r.get("body"), r.get("sender/recipient"))).lower()
            if all(w in text for w in words):
                hits.append((parse_timestamp(sent), pos, r))
        # newest first; equal timestamps: most recently written first
        hits.sort(key=lambda h: (h[0], h[1]), reverse=True)
        top = [h[2] for h in hits[:5]]
        dates_only = bool(top) and all(h[0].time() == _dt.time(0, 0) for h in hits[:5])
        out = []
        for r in top:
            rec = self._record_out("emails", r)
            ts = parse_timestamp(str(rec["sent_datetime"]))
            rec["sent_datetime"] = ts.strftime("%Y-%m-%d") if dates_only else ts.strftime("%Y-%m-%d %H:%M:%S")
            out.append(rec)
        return out

    def _t_email__send_email(self, recipient, subject, body):
        if not recipient or not subject or not body:
            raise ToolError("Recipient, subject, or body not provided.")
        if "@" not in recipient or "." not in recipient:
            raise ToolError("Invalid recipient email address.")
        self._append_email(recipient, subject, body)
        return "Email sent successfully."

    def _t_email__delete_email(self, email_id):
        if not email_id:
            raise ToolError("Email ID not provided.")
        i, row = self._find("emails", email_id)
        if row is None:
            raise ToolError("Email not found.")
        del self._tables["emails"][i]
        return "Email deleted successfully."

    def _t_email__forward_email(self, email_id, recipient):
        if not email_id or not recipient:
            raise ToolError("Email ID or recipient not provided.")
        _, row = self._find("emails", email_id)
        if row is None:
            raise ToolError("Email not found.")
        if "@" not in recipient or "." not in recipient:
            raise ToolError("Invalid recipient email address.")
        self._append_email(recipient, "FW: " + str(row.get("subject")), row.get("body"))
        return "Email forwarded successfully."

    def _t_email__reply_email(self, email_id, body):
        if not email_id or not body:
            raise ToolError("Email ID or body not provided.")
        _, row = self._find("emails", email_id)
        if row is None:
            raise ToolError("Email not found.")
        self._append_email(str(row.get("sender/recipient")), row.get("subject"), body)
        return "Email replied successfully."

    # ============================================================= CALENDAR
    def _t_calendar__get_event_information_by_id(self, event_id, field):
        if not event_id:
            raise ToolError("Event ID not provided.")
        if not field:
            raise ToolError("Field not provided.")
        _, row = self._find("calendar_events", event_id)
        if row is None:
            raise ToolError("Event not found.")
        if field not in self._columns["calendar_events"]:
            raise ToolError("Field not found.")
        return {field: _cell_out(row.get(field))}

    def _t_calendar__search_events(self, query, time_min, time_max):
        if query is None:
            raise ToolError("AttributeError: 'NoneType' object has no attribute 'upper'")
        q = query.upper()
        rows = [r for r in self._tables["calendar_events"]
                if q in str(r.get("event_name")).upper() or q in str(r.get("participant_email")).upper()]
        if time_min:
            tmin = parse_timestamp(time_min)
            starts = [parse_timestamp(str(r.get("event_start"))) for r in rows]
            ends = []
            for r, s in zip(rows, starts):
                try:
                    minutes = int(str(r.get("duration")))
                except ValueError:
                    raise ToolError("ValueError: invalid literal for int() with base 10: '%s'" % r.get("duration"))
                ends.append(s + _dt.timedelta(minutes=minutes))
            rows = [r for r, e in zip(rows, ends) if e >= tmin]
        if time_max:
            tmax = parse_timestamp(time_max)
            starts = [parse_timestamp(str(r.get("event_start"))) for r in rows]
            rows = [r for r, s in zip(rows, starts) if s <= tmax]
        return [self._record_out("calendar_events", r) for r in rows[:5]]

    def _t_calendar__create_event(self, event_name, participant_email, event_start, duration):
        if not event_name:
            raise ToolError("Event name not provided.")
        if not participant_email:
            raise ToolError("Participant email not provided.")
        if not event_start:
            raise ToolError("Event start not provided.")
        if not duration:
            raise ToolError("Event duration not provided.")
        eid = self._next_id("calendar_events")
        self._tables["calendar_events"].append({
            "event_id": eid,
            "event_name": event_name,
            "participant_email": participant_email.lower(),
            "event_start": event_start,
            "duration": duration,
        })
        return eid

    def _t_calendar__delete_event(self, event_id):
        if not event_id:
            raise ToolError("Event ID not provided.")
        i, row = self._find("calendar_events", event_id)
        if row is None:
            raise ToolError("Event not found.")
        del self._tables["calendar_events"][i]
        return "Event deleted successfully."

    def _t_calendar__update_event(self, event_id, field, new_value):
        if not event_id or not field or not new_value:
            raise ToolError("Event ID, field, or new value not provided.")
        _, row = self._find("calendar_events", event_id)
        if row is None:
            raise ToolError("Event not found.")
        if field not in EVENT_UPDATE_FIELDS:
            raise ToolError("Field not valid. Please choose from: " + _quoted_list(EVENT_UPDATE_FIELDS))
        if field == "participant_email":
            new_value = new_value.lower()
        row[field] = new_value
        return "Event updated successfully."

    # ================================================================== CRM
    def _t_customer_relationship_manager__search_customers(
            self, customer_name, customer_email, product_interest, status, assigned_to_email,
            last_contact_date_min, last_contact_date_max, follow_up_by_min, follow_up_by_max):
        text_filters = [(c, v) for c, v in (
            ("customer_name", customer_name), ("customer_email", customer_email),
            ("product_interest", product_interest), ("status", status),
            ("assigned_to_email", assigned_to_email)) if v]
        range_filters = [(c, op, v) for c, op, v in (
            ("last_contact_date", ">=", last_contact_date_min),
            ("last_contact_date", "<=", last_contact_date_max),
            ("follow_up_by", ">=", follow_up_by_min),
            ("follow_up_by", "<=", follow_up_by_max)) if v]
        if not text_filters and not range_filters:
            raise ToolError("No search parameters provided. Please provide at least one parameter.")
        out = []
        for r in self._tables["crm_data"]:
            ok = True
            for c, v in text_filters:
                cell = r.get(c)
                if not isinstance(cell, str) or v.lower() not in cell.lower():
                    ok = False
                    break
            if ok:
                for c, op, v in range_filters:
                    cell = r.get(c)
                    if not isinstance(cell, str) or not (cell >= v if op == ">=" else cell <= v):
                        ok = False
                        break
            if ok:
                out.append(self._record_out("crm_data", r))
                if len(out) == 5:
                    break
        return out

    def _t_customer_relationship_manager__update_customer(self, customer_id, field, new_value):
        if not customer_id or not field or not new_value:
            raise ToolError("Customer ID, field, or new value not provided.")
        if field == "status" and new_value not in CRM_STATUSES:
            raise ToolError("Status not valid. Please choose from: " + _quoted_list(CRM_STATUSES))
        if field == "product_interest" and new_value not in CRM_PRODUCTS:
            raise ToolError("Product interest not valid. Please choose from: " + _quoted_list(CRM_PRODUCTS))
        _, row = self._find("crm_data", customer_id)
        if row is None:
            raise ToolError("Customer not found.")
        if field not in CUSTOMER_UPDATE_FIELDS:
            raise ToolError("Field not valid. Please choose from: " + _quoted_list(CUSTOMER_UPDATE_FIELDS))
        if field in ("assigned_to_email", "customer_email"):
            new_value = new_value.lower()
        row[field] = new_value
        return "Customer updated successfully."

    def _t_customer_relationship_manager__add_customer(
            self, customer_name, assigned_to_email, status, customer_email, customer_phone,
            last_contact_date, product_interest, notes, follow_up_by):
        if not customer_name or not assigned_to_email or not status:
            raise ToolError("Please provide all required fields: customer_name, assigned_to_email, status.")
        if status not in CRM_STATUSES:
            raise ToolError("Status not valid. Please choose from: " + _quoted_list(CRM_STATUSES))
        if product_interest and product_interest not in CRM_PRODUCTS:
            raise ToolError("Product interest not valid. Please choose from: " + _quoted_list(CRM_PRODUCTS))
        cid = self._next_id("crm_data")
        self._tables["crm_data"].append({
            "customer_id": cid,
            "assigned_to_email": assigned_to_email.lower(),
            "customer_name": customer_name,
            "customer_email": customer_email.lower() if customer_email else None,
            "customer_phone": customer_phone if customer_phone else None,
            "last_contact_date": last_contact_date if last_contact_date else None,
            "product_interest": product_interest if product_interest else None,
            "status": status,
            "follow_up_by": follow_up_by if follow_up_by else None,
            "notes": notes if notes is not None else "",
        })
        return cid

    def _t_customer_relationship_manager__delete_customer(self, customer_id):
        if not customer_id:
            raise ToolError("Customer ID not provided.")
        i, row = self._find("crm_data", customer_id)
        if row is None:
            raise ToolError("Customer not found.")
        del self._tables["crm_data"][i]
        return "Customer deleted successfully."

    # =================================================== PROJECT MANAGEMENT
    def _assignees(self):
        return {str(r.get("assigned_to_email")).lower() for r in self._tables["project_tasks"]
                if isinstance(r.get("assigned_to_email"), str)}

    def _t_project_management__get_task_information_by_id(self, task_id, field):
        if not task_id:
            raise ToolError("Task ID not provided.")
        if not field:
            raise ToolError("Field not provided.")
        _, row = self._find("project_tasks", task_id)
        if row is None:
            raise ToolError("Task not found.")
        if field not in self._columns["project_tasks"]:
            raise ToolError("Field not found.")
        return {field: _cell_out(row.get(field))}

    def _t_project_management__search_tasks(self, task_name, assigned_to_email, list_name, due_date, board):
        filters = [(c, v) for c, v in (
            ("task_name", task_name), ("assigned_to_email", assigned_to_email),
            ("list_name", list_name), ("due_date", due_date), ("board", board)) if v]
        if not filters:
            raise ToolError("No search parameters provided.")
        out = []
        for r in self._tables["project_tasks"]:
            if all(isinstance(r.get(c), str) and v.lower() in r.get(c).lower() for c, v in filters):
                out.append(self._record_out("project_tasks", r))
                if len(out) == 200:
                    break
        return out

    def _t_project_management__create_task(self, task_name, assigned_to_email, list_name, due_date, board):
        if not task_name or not assigned_to_email or not list_name or not due_date or not board:
            raise ToolError("Missing task details.")
        if list_name not in TASK_LISTS:
            raise ToolError("List not valid. Please choose from: " + _quoted_list(TASK_LISTS))
        if board not in TASK_BOARDS:
            raise ToolError("Board not valid. Please choose from: " + _quoted_list(TASK_BOARDS))
        assignee = assigned_to_email.lower()
        if assignee not in self._assignees():
            raise ToolError("Assignee email not valid. Please choose from the list of team members.")
        tid = self._next_id("project_tasks")
        self._tables["project_tasks"].append({
            "task_id": tid,
            "task_name": task_name,
            "assigned_to_email": assignee,
            "list_name": list_name,
            "due_date": due_date,
            "board": board,
        })
        return tid

    def _t_project_management__delete_task(self, task_id):
        if not task_id:
            raise ToolError("Task ID not provided.")
        i, row = self._find("project_tasks", task_id)
        if row is None:
            raise ToolError("Task not found.")
        del self._tables["project_tasks"][i]
        return "Task deleted successfully."

    def _t_project_management__update_task(self, task_id, field, new_value):
        if not task_id or not field or not new_value:
            raise ToolError("Task ID, field, or new value not provided.")
        if field == "list_name" and new_value not in TASK_LISTS:
            raise ToolError("List not valid. Please choose from: " + _quoted_list(TASK_LISTS))
        if field == "board" and new_value not in TASK_BOARDS:
            raise ToolError("Board not valid. Please choose from: " + _quoted_list(TASK_BOARDS))
        if field == "assigned_to_email":
            new_value = new_value.lower()
            if new_value not in self._assignees():
                raise ToolError("Assignee email not valid. Please choose from the list of team members.")
        _, row = self._find("project_tasks", task_id)
        if row is None:
            raise ToolError("Task not found.")
        if field not in TASK_UPDATE_FIELDS:
            raise ToolError("Field not valid.")
        row[field] = new_value
        return "Task updated successfully."

    # ============================================================ DIRECTORY
    def _t_company_directory__find_email_address(self, name):
        if not name:
            raise ToolError("Name not provided.")
        needle = name.lower()
        hits = [a for a in self._directory if needle in a]
        if not hits:
            raise ToolError("No employee found with that name.")
        return hits

    # ============================================================ ANALYTICS
    @staticmethod
    def _analytics_rows(time_min, time_max):
        rows = ANALYTICS_ROWS
        if time_min:
            rows = [r for r in rows if r["date_of_visit"] >= time_min]
        if time_max:
            rows = [r for r in rows if r["date_of_visit"] <= time_max]
        return rows

    @staticmethod
    def _by_day(rows):
        days = {}
        for r in rows:
            days.setdefault(r["date_of_visit"], []).append(r)
        return dict(sorted(days.items()))

    def _t_analytics__get_visitor_information_by_id(self, visitor_id):
        if not visitor_id:
            raise ToolError("Visitor ID not provided.")
        hits = [dict(r) for r in ANALYTICS_ROWS if r["visitor_id"] == visitor_id]
        if not hits:
            raise ToolError("Visitor not found.")
        return hits

    def _t_analytics__total_visits_count(self, time_min, time_max):
        return {d: len(v) for d, v in self._by_day(self._analytics_rows(time_min, time_max)).items()}

    def _t_analytics__engaged_users_count(self, time_min, time_max):
        return {d: sum(1 for r in v if r["user_engaged"])
                for d, v in self._by_day(self._analytics_rows(time_min, time_max)).items()}

    def _t_analytics__traffic_source_count(self, time_min, time_max, traffic_source):
        out = {}
        for d, v in self._by_day(self._analytics_rows(time_min, time_max)).items():
            if traffic_source:
                out[d] = sum(1 for r in v if r["traffic_source"] == traffic_source)
            else:
                out[d] = len(v)
        return out

    def _t_analytics__get_average_session_duration(self, time_min, time_max):
        return {d: sum(r["session_duration_seconds"] for r in v) / len(v)
                for d, v in self._by_day(self._analytics_rows(time_min, time_max)).items()}

    def _t_analytics__create_plot(self, time_min, time_max, value_to_plot, plot_type):
        if not time_min:
            raise ToolError("Start date not provided.")
        if not time_max:
            raise ToolError("End date not provided.")
        if value_to_plot not in PLOT_VALUES:
            raise ToolError("Value to plot must be one of " + _quoted_list(PLOT_VALUES))
        if plot_type not in PLOT_TYPES:
            raise ToolError("Plot type must be one of " + _quoted_list(PLOT_TYPES))
        path = "plots/%s_%s_%s_%s.png" % (time_min, time_max, value_to_plot, plot_type)
        self._plots.append(path)
        return path
