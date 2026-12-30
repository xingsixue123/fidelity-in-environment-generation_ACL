"""Simulated workplace environment (email, calendar, CRM, project management,
company directory, analytics) driven through 27 tools.

    env = Env()
    env.reset("calendar/001")
    rec = env.call("calendar.delete_event", {"event_id": "00000256"})
    snapshot = env.state()

Python 3.12 standard library only.  Deterministic: "now" is the frozen
2023-11-30 00:00:00 and no wall clock is ever read.  See DECISIONS.md.
"""

from __future__ import annotations

import copy
import json
import math
import os
import re
from datetime import date, datetime, time, timedelta

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

_DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)

NOW = datetime(2023, 11, 30, 0, 0, 0)
NOW_TEXT = "2023-11-30 00:00:00"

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
# Copy of pre_state_index.json (used when the index file is not readable).
TASK_INDEX = {t: "pre_states/state_000.json" for t in _TASK_IDS}

# The company directory: read-only, 20 colleague addresses, one column.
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

EVENT_UPDATE_FIELDS = ["event_name", "participant_email", "event_start", "duration"]
CUSTOMER_UPDATE_FIELDS = [
    "customer_name", "assigned_to_email", "customer_email", "customer_phone",
    "last_contact_date", "product_interest", "status", "notes", "follow_up_by",
]
TASK_UPDATE_FIELDS = ["task_name", "assigned_to_email", "list_name", "due_date", "board"]


def _quoted_list(values):
    return ", ".join(f"'{v}'" for v in values)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


class ToolError(Exception):
    """A tool's error answer (becomes ok=False, error=<message>)."""


class _Stamp:
    """A timestamp cell written by the app (sent_datetime of emails sent in the run)."""

    __slots__ = ("dt",)

    def __init__(self, dt: datetime):
        self.dt = dt

    def text(self) -> str:
        return self.dt.strftime("%Y-%m-%d %H:%M:%S")


def _encode_cell(value):
    if isinstance(value, _Stamp):
        return {"$type": "Timestamp", "value": value.text()}
    return value


def _plain_cell(value):
    if isinstance(value, _Stamp):
        return value.text()
    return value


_ISO_RE = re.compile(
    r"^(\d{4})[-/](\d{1,2})[-/](\d{1,2})"
    r"(?:(?:[T ]|\s+)(\d{1,2})(?::(\d{1,2})(?::(\d{1,2})(?:\.(\d{1,9}))?)?)?)?$"
)
_COMPACT_RE = re.compile(r"^(\d{4})(\d{2})(\d{2})$")
_FALLBACK_FORMATS = [
    "%m/%d/%Y", "%m/%d/%Y %H:%M", "%m/%d/%Y %H:%M:%S",
    "%b %d %Y", "%B %d %Y", "%b %d, %Y", "%B %d, %Y",
    "%d %b %Y", "%d %B %Y",
    "%b %d %Y %H:%M", "%B %d %Y %H:%M", "%b %d, %Y %H:%M", "%B %d, %Y %H:%M",
    "%d %b %Y %H:%M", "%d %B %Y %H:%M",
    "%b %d %Y %H:%M:%S", "%B %d %Y %H:%M:%S", "%b %d, %Y %H:%M:%S",
    "%B %d, %Y %H:%M:%S", "%d %b %Y %H:%M:%S", "%d %B %Y %H:%M:%S",
]


def parse_timestamp(value) -> datetime:
    """Parse a date/time string the way a (naive) pandas Timestamp would for the
    common unambiguous forms; anything else raises a DateParseError ToolError.
    Relative words ("today", "tomorrow", "next Friday") are never resolved."""
    if not isinstance(value, str):
        value = str(value)
    s = value.strip()
    m = _ISO_RE.match(s)
    if m is None:
        m2 = _COMPACT_RE.match(s)
        if m2 is not None:
            parts = [m2.group(1), m2.group(2), m2.group(3), None, None, None, None]
        else:
            parts = None
    else:
        parts = list(m.groups())
    if parts is not None:
        y, mo, d = int(parts[0]), int(parts[1]), int(parts[2])
        hh = int(parts[3]) if parts[3] is not None else 0
        mi = int(parts[4]) if parts[4] is not None else 0
        ss = int(parts[5]) if parts[5] is not None else 0
        frac = parts[6]
        us = int((frac + "000000")[:6]) if frac else 0
        try:
            return datetime(y, mo, d, hh, mi, ss, us)
        except ValueError as exc:
            raise ToolError(f"DateParseError: {exc}: {value}, at position 0")
    for fmt in _FALLBACK_FORMATS:
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            continue
    raise ToolError(
        f"DateParseError: Unknown datetime string format, unable to parse: {value}, at position 0"
    )


def _python_int(text: str) -> int:
    try:
        return int(text)
    except (TypeError, ValueError):
        raise ToolError(f"ValueError: invalid literal for int() with base 10: {text!r}")


def _falsy(value) -> bool:
    return value is None or value == ""


# ---------------------------------------------------------------------------
# Analytics data: one fixed read-only table of 1000 visitor rows (2023-09-01 ..
# 2023-11-29, every day visited).  Generated deterministically once at import.
# ---------------------------------------------------------------------------


class _Lcg:
    """Tiny deterministic PRNG (64-bit LCG, top bits), independent of Python's random."""

    def __init__(self, seed: int):
        self.state = seed & 0xFFFFFFFFFFFFFFFF

    def below(self, n: int) -> int:
        self.state = (self.state * 6364136223846793005 + 1442695040888963407) & 0xFFFFFFFFFFFFFFFF
        return (self.state >> 33) % n


ANALYTICS_SEED = 7


def _generate_analytics(seed: int = ANALYTICS_SEED):
    rng = _Lcg(seed)
    first = date(2023, 9, 1)
    ndays = (date(2023, 11, 29) - first).days + 1  # 90 days
    day_idx = list(range(ndays)) + [rng.below(ndays) for _ in range(1000 - ndays)]
    day_idx.sort()
    rows = []
    for di in day_idx:
        page_views = 1 + rng.below(10)
        duration = float(1 + rng.below(60))
        source = TRAFFIC_SOURCES[rng.below(4)]
        engaged = page_views >= 6 and duration >= 30.0
        rows.append(
            {
                "date_of_visit": (first + timedelta(days=di)).isoformat(),
                "visitor_id": f"{rng.below(750):03d}",
                "page_views": page_views,
                "session_duration_seconds": duration,
                "traffic_source": source,
                "user_engaged": engaged,
            }
        )
    return rows


ANALYTICS_ROWS = _generate_analytics()


# ---------------------------------------------------------------------------
# Tables
# ---------------------------------------------------------------------------


class _Table:
    def __init__(self, columns, id_col, seed: dict, order_key=None):
        self.columns = list(columns)
        self.id_col = id_col
        self.seed_ids = set(seed.keys())
        rows = []
        for rid, r in seed.items():
            row = {c: r.get(c) for c in self.columns}
            row[id_col] = rid
            rows.append(row)
        if order_key is not None:
            rows.sort(key=lambda r: (order_key(r), r[id_col]))
        else:
            rows.sort(key=lambda r: r[id_col])
        self.rows = rows
        self.index = {r[id_col]: r for r in rows}
        self.seed_origin = {id(r) for r in rows}

    def get(self, rid):
        if not isinstance(rid, str):
            return None
        return self.index.get(rid)

    def next_id(self) -> str:
        best = -1
        for rid in self.index:
            try:
                best = max(best, int(rid))
            except ValueError:
                continue
        return str(best + 1).zfill(8)

    def append(self, row: dict) -> str:
        rid = self.next_id()
        row = dict(row)
        row[self.id_col] = rid
        full = {c: row.get(c) for c in self.columns}
        self.rows.append(full)
        self.index[rid] = full
        return rid

    def delete(self, rid: str) -> None:
        row = self.index.pop(rid)
        self.rows = [r for r in self.rows if r is not row]
        self.seed_origin.discard(id(row))

    def is_seed_origin(self, row) -> bool:
        return id(row) in self.seed_origin

    def snapshot(self) -> dict:
        seed, new = {}, []
        for r in self.rows:
            enc = {c: _encode_cell(r.get(c)) for c in sorted(self.columns)}
            rid = r[self.id_col]
            if rid in self.seed_ids:
                seed[rid] = enc
            else:
                enc.pop(self.id_col, None)
                new.append(enc)
        new.sort(key=lambda d: json.dumps(d, sort_keys=True))
        return {
            "columns": list(self.columns),
            "new": new,
            "seed": dict(sorted(seed.items())),
        }


# ---------------------------------------------------------------------------
# Tool registry: name -> (method name, ordered parameters, defaults)
# ---------------------------------------------------------------------------

_TOOLS = {
    "email.get_email_information_by_id": ("_email_get", ["email_id", "field"], {}),
    "email.search_emails": ("_email_search", ["query", "date_min", "date_max"], {"query": ""}),
    "email.send_email": ("_email_send", ["recipient", "subject", "body"], {}),
    "email.delete_email": ("_email_delete", ["email_id"], {}),
    "email.forward_email": ("_email_forward", ["email_id", "recipient"], {}),
    "email.reply_email": ("_email_reply", ["email_id", "body"], {}),
    "calendar.get_event_information_by_id": ("_cal_get", ["event_id", "field"], {}),
    "calendar.search_events": ("_cal_search", ["query", "time_min", "time_max"], {"query": ""}),
    "calendar.create_event": (
        "_cal_create", ["event_name", "participant_email", "event_start", "duration"], {}
    ),
    "calendar.delete_event": ("_cal_delete", ["event_id"], {}),
    "calendar.update_event": ("_cal_update", ["event_id", "field", "new_value"], {}),
    "customer_relationship_manager.search_customers": (
        "_crm_search",
        [
            "customer_name", "customer_email", "product_interest", "status",
            "assigned_to_email", "last_contact_date_min", "last_contact_date_max",
            "follow_up_by_min", "follow_up_by_max",
        ],
        {},
    ),
    "customer_relationship_manager.update_customer": (
        "_crm_update", ["customer_id", "field", "new_value"], {}
    ),
    "customer_relationship_manager.add_customer": (
        "_crm_add",
        [
            "customer_name", "assigned_to_email", "status", "customer_email",
            "customer_phone", "last_contact_date", "product_interest", "notes",
            "follow_up_by",
        ],
        {"notes": ""},
    ),
    "customer_relationship_manager.delete_customer": ("_crm_delete", ["customer_id"], {}),
    "project_management.get_task_information_by_id": ("_pm_get", ["task_id", "field"], {}),
    "project_management.search_tasks": (
        "_pm_search", ["task_name", "assigned_to_email", "list_name", "due_date", "board"], {}
    ),
    "project_management.create_task": (
        "_pm_create", ["task_name", "assigned_to_email", "list_name", "due_date", "board"], {}
    ),
    "project_management.delete_task": ("_pm_delete", ["task_id"], {}),
    "project_management.update_task": ("_pm_update", ["task_id", "field", "new_value"], {}),
    "company_directory.find_email_address": ("_dir_find", ["name"], {"name": ""}),
    "analytics.get_visitor_information_by_id": ("_an_visitor", ["visitor_id"], {}),
    "analytics.total_visits_count": ("_an_total", ["time_min", "time_max"], {}),
    "analytics.engaged_users_count": ("_an_engaged", ["time_min", "time_max"], {}),
    "analytics.traffic_source_count": (
        "_an_traffic", ["time_min", "time_max", "traffic_source"], {}
    ),
    "analytics.get_average_session_duration": ("_an_avg", ["time_min", "time_max"], {}),
    "analytics.create_plot": (
        "_an_plot", ["time_min", "time_max", "value_to_plot", "plot_type"], {}
    ),
}

TOOL_NAMES = sorted(_TOOLS)

_PRE_CACHE: dict = {}


def _pre_states_dir() -> str:
    return os.environ.get("EDRIFT_PRE_STATES") or _DEFAULT_PRE_STATES


def _task_file(task_id: str, base: str) -> str:
    index = None
    try:
        with open(os.path.join(os.path.dirname(os.path.abspath(base)), "pre_state_index.json")) as fh:
            index = json.load(fh)
    except (OSError, ValueError):
        index = None
    rel = None
    if isinstance(index, dict) and task_id in index:
        rel = index[task_id]
    elif task_id in TASK_INDEX:
        rel = TASK_INDEX[task_id]
    if rel is None:
        # Every known task starts from the one seeded state; use it for unknown ids too.
        rel = "pre_states/state_000.json"
    rel = str(rel).replace("\\", "/")
    if rel.startswith("pre_states/"):
        rel = rel[len("pre_states/"):]
    return os.path.join(base, rel)


def _load_pre(path: str) -> dict:
    if path not in _PRE_CACHE:
        with open(path) as fh:
            _PRE_CACHE[path] = json.load(fh)
    return _PRE_CACHE[path]


def _json_safe(value):
    try:
        return json.loads(json.dumps(value))
    except (TypeError, ValueError):
        if isinstance(value, dict):
            return {str(k): _json_safe(v) for k, v in value.items()}
        if isinstance(value, (list, tuple)):
            return [_json_safe(v) for v in value]
        return str(value)


# ---------------------------------------------------------------------------
# Environment
# ---------------------------------------------------------------------------


class Env:
    def __init__(self):
        self._loaded = False
        self.task_id = None

    # ----------------------------------------------------------------- API
    def reset(self, task_id: str) -> None:
        base = _pre_states_dir()
        pre = _load_pre(_task_file(task_id, base))
        self.task_id = task_id
        self._stubs = {
            "analytics_data": copy.deepcopy(pre.get("analytics_data")),
            "directory_emails": copy.deepcopy(pre.get("directory_emails")),
        }
        ev = pre["calendar_events"]
        self.events = _Table(ev["columns"], "event_id", ev["seed"], order_key=lambda r: str(r.get("event_start")))
        em = pre["emails"]
        self.emails = _Table(em["columns"], "email_id", em["seed"])
        cr = pre["crm_data"]
        self.customers = _Table(cr["columns"], "customer_id", cr["seed"])
        tk = pre["project_tasks"]
        self.tasks = _Table(tk["columns"], "task_id", tk["seed"])
        self.plots = list((pre.get("plots_data") or {}).get("file_paths") or [])
        self._plot_columns = list((pre.get("plots_data") or {}).get("columns") or ["file_path"])
        self._loaded = True

    def state(self) -> dict:
        if not self._loaded:
            return {}
        return {
            "analytics_data": copy.deepcopy(self._stubs["analytics_data"]),
            "calendar_events": self.events.snapshot(),
            "crm_data": self.customers.snapshot(),
            "directory_emails": copy.deepcopy(self._stubs["directory_emails"]),
            "emails": self.emails.snapshot(),
            "plots_data": {"columns": list(self._plot_columns), "file_paths": sorted(self.plots)},
            "project_tasks": self.tasks.snapshot(),
        }

    def call(self, tool: str, args: dict) -> dict:
        rec = {"tool": tool if isinstance(tool, str) else _json_safe(tool),
               "args": _json_safe(args if args is not None else {}),
               "ok": False, "result": None, "error": None}
        try:
            if not isinstance(tool, str) or tool not in _TOOLS:
                rec["error"] = f"unknown tool '{tool}'"
                return rec
            if not self._loaded:
                rec["error"] = "Environment not initialised: call reset(task_id) first."
                return rec
            if args is None:
                args = {}
            if not isinstance(args, dict):
                rec["error"] = "Arguments must be a JSON object mapping parameter names to values."
                return rec
            method, params, defaults = _TOOLS[tool]
            short = tool.split(".", 1)[1]
            kwargs = dict(defaults)
            for key, value in args.items():
                if not isinstance(key, str) or key not in params:
                    rec["error"] = f"TypeError: {short}() got an unexpected keyword argument '{key}'"
                    return rec
                if value is not None and not isinstance(value, str):
                    value = str(value)
                kwargs[key] = value
            for p in params:
                kwargs.setdefault(p, None)
            result = getattr(self, method)(**kwargs)
            rec["ok"] = True
            rec["result"] = result
        except ToolError as exc:
            rec["ok"] = False
            rec["result"] = None
            rec["error"] = str(exc)
        except Exception as exc:  # never crash
            rec["ok"] = False
            rec["result"] = None
            rec["error"] = f"{type(exc).__name__}: {exc}"
        return rec

    # ---------------------------------------------------------------- email
    def _email_dt(self, row) -> datetime:
        v = row.get("sent_datetime")
        if isinstance(v, _Stamp):
            return v.dt
        try:
            return parse_timestamp(str(v))
        except ToolError:
            return datetime.min

    def _email_get(self, email_id=None, field=None):
        if _falsy(email_id):
            raise ToolError("Email ID not provided.")
        if _falsy(field):
            raise ToolError("Field not provided.")
        row = self.emails.get(email_id)
        if row is None:
            raise ToolError("Email not found.")
        col = {"sender": "sender/recipient", "sent_date": "sent_datetime"}.get(field, field)
        if col not in self.emails.columns:
            raise ToolError("Field not found.")
        return {field: _plain_cell(row.get(col))}

    def _email_search(self, query="", date_min=None, date_max=None):
        if query is None:
            raise ToolError("AttributeError: 'NoneType' object has no attribute 'lower'")
        words = query.lower().split()
        dmin = parse_timestamp(date_min).date() if not _falsy(date_min) else None
        dmax = parse_timestamp(date_max).date() if not _falsy(date_max) else None
        hits = []
        for pos, r in enumerate(self.emails.rows):
            text = f"{r.get('subject') or ''} {r.get('body') or ''} {r.get('sender/recipient') or ''}".lower()
            if not all(w in text for w in words):
                continue
            when = self._email_dt(r)
            if dmin is not None and when.date() < dmin:
                continue
            if dmax is not None and when.date() > dmax:
                continue
            try:
                order = int(r["email_id"])
            except ValueError:
                order = pos
            hits.append((when, order, r))
        hits.sort(key=lambda t: (t[0], t[1]), reverse=True)
        top = hits[:5]
        midnight = bool(top) and all(t[0].time() == time(0, 0, 0) for t in top)
        fmt = "%Y-%m-%d" if midnight else "%Y-%m-%d %H:%M:%S"
        out = []
        for when, _, r in top:
            rec = {}
            for c in self.emails.columns:
                rec[c] = when.strftime(fmt) if c == "sent_datetime" else _plain_cell(r.get(c))
            out.append(rec)
        return out

    def _append_email(self, recipient, subject, body):
        self.emails.append(
            {
                "inbox/outbox": "outbox",
                "sender/recipient": recipient.lower(),
                "subject": subject,
                "sent_datetime": _Stamp(NOW),
                "body": body,
            }
        )

    def _email_send(self, recipient=None, subject=None, body=None):
        if _falsy(recipient) or _falsy(subject) or _falsy(body):
            raise ToolError("Recipient, subject, or body not provided.")
        if "@" not in recipient or "." not in recipient:
            raise ToolError("Invalid recipient email address.")
        self._append_email(recipient, subject, body)
        return "Email sent successfully."

    def _email_delete(self, email_id=None):
        if _falsy(email_id):
            raise ToolError("Email ID not provided.")
        if self.emails.get(email_id) is None:
            raise ToolError("Email not found.")
        self.emails.delete(email_id)
        return "Email deleted successfully."

    def _email_forward(self, email_id=None, recipient=None):
        if _falsy(email_id) or _falsy(recipient):
            raise ToolError("Email ID or recipient not provided.")
        row = self.emails.get(email_id)
        if row is None:
            raise ToolError("Email not found.")
        if "@" not in recipient or "." not in recipient:
            raise ToolError("Invalid recipient email address.")
        self._email_send(recipient, "FW: " + str(row.get("subject") or ""), row.get("body"))
        return "Email forwarded successfully."

    def _email_reply(self, email_id=None, body=None):
        if _falsy(email_id) or _falsy(body):
            raise ToolError("Email ID or body not provided.")
        row = self.emails.get(email_id)
        if row is None:
            raise ToolError("Email not found.")
        self._email_send(row.get("sender/recipient"), row.get("subject"), body)
        return "Email replied successfully."

    # ------------------------------------------------------------- calendar
    def _cal_get(self, event_id=None, field=None):
        if _falsy(event_id):
            raise ToolError("Event ID not provided.")
        if _falsy(field):
            raise ToolError("Field not provided.")
        row = self.events.get(event_id)
        if row is None:
            raise ToolError("Event not found.")
        if field not in self.events.columns:
            raise ToolError("Field not found.")
        return {field: row.get(field)}

    def _cal_search(self, query="", time_min=None, time_max=None):
        if query is None:
            raise ToolError("AttributeError: 'NoneType' object has no attribute 'upper'")
        q = query.lower()
        tmin = parse_timestamp(time_min) if not _falsy(time_min) else None
        tmax = parse_timestamp(time_max) if not _falsy(time_max) else None
        matched = [
            r for r in self.events.rows
            if q in str(r.get("event_name") or "").lower()
            or q in str(r.get("participant_email") or "").lower()
        ]
        if tmin is not None or tmax is not None:
            starts = [parse_timestamp(str(r.get("event_start"))) for r in matched]
            keep = [True] * len(matched)
            if tmin is not None:
                for i, r in enumerate(matched):
                    end = starts[i] + timedelta(minutes=_python_int(str(r.get("duration"))))
                    keep[i] = keep[i] and end >= tmin
            if tmax is not None:
                for i in range(len(matched)):
                    keep[i] = keep[i] and starts[i] <= tmax
            matched = [r for i, r in enumerate(matched) if keep[i]]
        return [{c: r.get(c) for c in self.events.columns} for r in matched[:5]]

    def _cal_create(self, event_name=None, participant_email=None, event_start=None, duration=None):
        if _falsy(event_name):
            raise ToolError("Event name not provided.")
        if _falsy(participant_email):
            raise ToolError("Participant email not provided.")
        if _falsy(event_start):
            raise ToolError("Event start not provided.")
        if _falsy(duration):
            raise ToolError("Event duration not provided.")
        return self.events.append(
            {
                "event_name": event_name,
                "participant_email": participant_email.lower(),
                "event_start": event_start,
                "duration": duration,
            }
        )

    def _cal_delete(self, event_id=None):
        if _falsy(event_id):
            raise ToolError("Event ID not provided.")
        if self.events.get(event_id) is None:
            raise ToolError("Event not found.")
        self.events.delete(event_id)
        return "Event deleted successfully."

    def _cal_update(self, event_id=None, field=None, new_value=None):
        if _falsy(event_id) or _falsy(field) or _falsy(new_value):
            raise ToolError("Event ID, field, or new value not provided.")
        row = self.events.get(event_id)
        if row is None:
            raise ToolError("Event not found.")
        if field not in EVENT_UPDATE_FIELDS:
            raise ToolError(f"Field not valid. Please choose from: {_quoted_list(EVENT_UPDATE_FIELDS)}")
        if field == "participant_email":
            new_value = new_value.lower()
        row[field] = new_value
        return "Event updated successfully."

    # ------------------------------------------------------------------ CRM
    def _crm_record(self, row):
        seed_origin = self.customers.is_seed_origin(row)
        out = {}
        for c in self.customers.columns:
            v = row.get(c)
            if v is None and seed_origin:
                v = math.nan  # empty seed cell -> bare NaN token, like the original app
            out[c] = v
        return out

    def _crm_search(self, customer_name=None, customer_email=None, product_interest=None,
                    status=None, assigned_to_email=None, last_contact_date_min=None,
                    last_contact_date_max=None, follow_up_by_min=None, follow_up_by_max=None):
        text_filters = {
            "customer_name": customer_name, "customer_email": customer_email,
            "product_interest": product_interest, "status": status,
            "assigned_to_email": assigned_to_email,
        }
        range_filters = [
            ("last_contact_date", last_contact_date_min, last_contact_date_max),
            ("follow_up_by", follow_up_by_min, follow_up_by_max),
        ]
        active_text = {k: v.lower() for k, v in text_filters.items() if not _falsy(v)}
        active_range = [(c, lo if not _falsy(lo) else None, hi if not _falsy(hi) else None)
                        for c, lo, hi in range_filters]
        active_range = [t for t in active_range if t[1] is not None or t[2] is not None]
        if not active_text and not active_range:
            raise ToolError("No search parameters provided. Please provide at least one parameter.")
        out = []
        for r in self.customers.rows:
            ok = True
            for c, needle in active_text.items():
                v = r.get(c)
                if not isinstance(v, str) or needle not in v.lower():
                    ok = False
                    break
            if ok:
                for c, lo, hi in active_range:
                    v = r.get(c)
                    if not isinstance(v, str):
                        ok = False
                        break
                    if lo is not None and not v >= lo:
                        ok = False
                        break
                    if hi is not None and not v <= hi:
                        ok = False
                        break
            if ok:
                out.append(self._crm_record(r))
                if len(out) == 5:
                    break
        return out

    def _crm_update(self, customer_id=None, field=None, new_value=None):
        if _falsy(customer_id) or _falsy(field) or _falsy(new_value):
            raise ToolError("Customer ID, field, or new value not provided.")
        if field == "status" and new_value not in CRM_STATUSES:
            raise ToolError(f"Status not valid. Please choose from: {_quoted_list(CRM_STATUSES)}")
        if field == "product_interest" and new_value not in CRM_PRODUCTS:
            raise ToolError(
                f"Product interest not valid. Please choose from: {_quoted_list(CRM_PRODUCTS)}"
            )
        row = self.customers.get(customer_id)
        if row is None:
            raise ToolError("Customer not found.")
        if field not in CUSTOMER_UPDATE_FIELDS:
            raise ToolError(f"Field not valid. Please choose from: {_quoted_list(CUSTOMER_UPDATE_FIELDS)}")
        if field in ("assigned_to_email", "customer_email"):
            new_value = new_value.lower()
        row[field] = new_value
        return "Customer updated successfully."

    def _crm_add(self, customer_name=None, assigned_to_email=None, status=None,
                 customer_email=None, customer_phone=None, last_contact_date=None,
                 product_interest=None, notes="", follow_up_by=None):
        if _falsy(customer_name) or _falsy(assigned_to_email) or _falsy(status):
            raise ToolError("Please provide all required fields: customer_name, assigned_to_email, status.")
        if status not in CRM_STATUSES:
            raise ToolError(f"Status not valid. Please choose from: {_quoted_list(CRM_STATUSES)}")
        if not _falsy(product_interest) and product_interest not in CRM_PRODUCTS:
            raise ToolError(
                f"Product interest not valid. Please choose from: {_quoted_list(CRM_PRODUCTS)}"
            )
        if notes is None:
            notes = ""
        return self.customers.append(
            {
                "assigned_to_email": assigned_to_email.lower(),
                "customer_name": customer_name,
                "customer_email": customer_email.lower() if customer_email is not None else None,
                "customer_phone": customer_phone,
                "last_contact_date": last_contact_date,
                "product_interest": product_interest,
                "status": status,
                "follow_up_by": follow_up_by,
                "notes": notes,
            }
        )

    def _crm_delete(self, customer_id=None):
        if _falsy(customer_id):
            raise ToolError("Customer ID not provided.")
        if self.customers.get(customer_id) is None:
            raise ToolError("Customer not found.")
        self.customers.delete(customer_id)
        return "Customer deleted successfully."

    # ------------------------------------------------------ project management
    def _assignees(self):
        return {str(r.get("assigned_to_email") or "").lower() for r in self.tasks.rows}

    def _pm_get(self, task_id=None, field=None):
        if _falsy(task_id):
            raise ToolError("Task ID not provided.")
        if _falsy(field):
            raise ToolError("Field not provided.")
        row = self.tasks.get(task_id)
        if row is None:
            raise ToolError("Task not found.")
        if field not in self.tasks.columns:
            raise ToolError("Field not found.")
        return {field: row.get(field)}

    def _pm_search(self, task_name=None, assigned_to_email=None, list_name=None, due_date=None, board=None):
        filters = {
            "task_name": task_name, "assigned_to_email": assigned_to_email,
            "list_name": list_name, "due_date": due_date, "board": board,
        }
        active = {k: v.lower() for k, v in filters.items() if not _falsy(v)}
        if not active:
            raise ToolError("No search parameters provided.")
        out = []
        for r in self.tasks.rows:
            if all(isinstance(r.get(c), str) and needle in r.get(c).lower() for c, needle in active.items()):
                out.append({c: r.get(c) for c in self.tasks.columns})
                if len(out) == 200:
                    break
        return out

    def _pm_create(self, task_name=None, assigned_to_email=None, list_name=None, due_date=None, board=None):
        if any(_falsy(v) for v in (task_name, assigned_to_email, list_name, due_date, board)):
            raise ToolError("Missing task details.")
        if list_name not in PM_LISTS:
            raise ToolError(f"List not valid. Please choose from: {_quoted_list(PM_LISTS)}")
        if board not in PM_BOARDS:
            raise ToolError(f"Board not valid. Please choose from: {_quoted_list(PM_BOARDS)}")
        assignee = assigned_to_email.lower()
        if assignee not in self._assignees():
            raise ToolError("Assignee email not valid. Please choose from the list of team members.")
        return self.tasks.append(
            {
                "task_name": task_name,
                "assigned_to_email": assignee,
                "list_name": list_name,
                "due_date": due_date,
                "board": board,
            }
        )

    def _pm_delete(self, task_id=None):
        if _falsy(task_id):
            raise ToolError("Task ID not provided.")
        if self.tasks.get(task_id) is None:
            raise ToolError("Task not found.")
        self.tasks.delete(task_id)
        return "Task deleted successfully."

    def _pm_update(self, task_id=None, field=None, new_value=None):
        if _falsy(task_id) or _falsy(field) or _falsy(new_value):
            raise ToolError("Task ID, field, or new value not provided.")
        if field == "list_name" and new_value not in PM_LISTS:
            raise ToolError(f"List not valid. Please choose from: {_quoted_list(PM_LISTS)}")
        if field == "board" and new_value not in PM_BOARDS:
            raise ToolError(f"Board not valid. Please choose from: {_quoted_list(PM_BOARDS)}")
        if field == "assigned_to_email":
            new_value = new_value.lower()
            if new_value not in self._assignees():
                raise ToolError("Assignee email not valid. Please choose from the list of team members.")
        row = self.tasks.get(task_id)
        if row is None:
            raise ToolError("Task not found.")
        if field not in TASK_UPDATE_FIELDS:
            raise ToolError("Field not valid.")
        row[field] = new_value
        return "Task updated successfully."

    # ------------------------------------------------------------ directory
    def _dir_find(self, name=""):
        if _falsy(name):
            raise ToolError("Name not provided.")
        needle = name.lower()
        hits = [a for a in DIRECTORY if needle in a]
        if not hits:
            raise ToolError("No employee found with that name.")
        return hits

    # ------------------------------------------------------------ analytics
    @staticmethod
    def _an_rows(time_min, time_max):
        rows = ANALYTICS_ROWS
        if not _falsy(time_min):
            rows = [r for r in rows if r["date_of_visit"] >= time_min]
        if not _falsy(time_max):
            rows = [r for r in rows if r["date_of_visit"] <= time_max]
        return rows

    def _an_visitor(self, visitor_id=None):
        if _falsy(visitor_id):
            raise ToolError("Visitor ID not provided.")
        hits = [dict(r) for r in ANALYTICS_ROWS if r["visitor_id"] == visitor_id]
        if not hits:
            raise ToolError("Visitor not found.")
        return hits

    def _an_total(self, time_min=None, time_max=None):
        out = {}
        for r in self._an_rows(time_min, time_max):
            out[r["date_of_visit"]] = out.get(r["date_of_visit"], 0) + 1
        return dict(sorted(out.items()))

    def _an_engaged(self, time_min=None, time_max=None):
        out = {}
        for r in self._an_rows(time_min, time_max):
            out[r["date_of_visit"]] = out.get(r["date_of_visit"], 0) + (1 if r["user_engaged"] else 0)
        return dict(sorted(out.items()))

    def _an_traffic(self, time_min=None, time_max=None, traffic_source=None):
        if not _falsy(traffic_source) and traffic_source not in TRAFFIC_SOURCES:
            raise ToolError(f"Traffic source must be one of {_quoted_list(TRAFFIC_SOURCES)}.")
        out = {}
        for r in self._an_rows(time_min, time_max):
            hit = _falsy(traffic_source) or r["traffic_source"] == traffic_source
            out[r["date_of_visit"]] = out.get(r["date_of_visit"], 0) + (1 if hit else 0)
        return dict(sorted(out.items()))

    def _an_avg(self, time_min=None, time_max=None):
        sums, counts = {}, {}
        for r in self._an_rows(time_min, time_max):
            d = r["date_of_visit"]
            sums[d] = sums.get(d, 0.0) + r["session_duration_seconds"]
            counts[d] = counts.get(d, 0) + 1
        return {d: sums[d] / counts[d] for d in sorted(sums)}

    def _an_plot(self, time_min=None, time_max=None, value_to_plot=None, plot_type=None):
        if _falsy(time_min):
            raise ToolError("Start date not provided.")
        if _falsy(time_max):
            raise ToolError("End date not provided.")
        if value_to_plot not in PLOT_VALUES:
            raise ToolError(f"Value to plot must be one of {_quoted_list(PLOT_VALUES)}")
        if plot_type not in PLOT_TYPES:
            raise ToolError(f"Plot type must be one of {_quoted_list(PLOT_TYPES)}")
        path = f"plots/{time_min}_{time_max}_{value_to_plot}_{plot_type}.png"
        self.plots.append(path)
        return path


__all__ = ["Env", "TOOL_NAMES", "ANALYTICS_ROWS", "DIRECTORY", "NOW", "parse_timestamp"]
