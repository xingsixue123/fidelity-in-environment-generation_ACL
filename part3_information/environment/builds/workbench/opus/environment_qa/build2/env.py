"""Simulated workplace environment (email, calendar, CRM, project management,
analytics, company directory) for the 60-task evaluation.

Usage:
    env = Env()
    env.reset("calendar/001")
    entry = env.call("calendar.delete_event", {"event_id": "00000256"})
    snapshot = env.state()

Python 3.12 standard library only, deterministic, no clock reads.
"""

from __future__ import annotations

import copy
import datetime as _dt
import json
import os
import random

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)

# The app's frozen clock (a naive timestamp; never advances).
NOW_STR = "2023-11-30 00:00:00"
NOW = _dt.datetime(2023, 11, 30, 0, 0, 0)

# Task -> pre-state file (copy of pre_state_index.json; every task uses the one seed).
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
PRE_STATE_INDEX = {t: "pre_states/state_000.json" for t in _TASK_IDS}
DEFAULT_STATE_FILE = "state_000.json"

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

CRM_STATUSES = ["Qualified", "Won", "Lost", "Lead", "Proposal"]
CRM_PRODUCTS = ["Software", "Hardware", "Services", "Consulting", "Training"]
PM_LISTS = ["Backlog", "In Progress", "In Review", "Completed"]
PM_BOARDS = ["Back end", "Front end", "Design"]
TRAFFIC_SOURCES = ["direct", "referral", "search engine", "social media"]
PLOT_VALUES = ["total_visits", "session_duration_seconds", "user_engaged", "visits_direct",
               "visits_referral", "visits_search_engine", "visits_social_media"]
PLOT_TYPES = ["bar", "line", "scatter", "histogram"]

EVENT_FIELDS = ["event_name", "participant_email", "event_start", "duration"]
CUSTOMER_FIELDS = ["customer_name", "assigned_to_email", "customer_email", "customer_phone",
                   "last_contact_date", "product_interest", "status", "notes", "follow_up_by"]
TASK_FIELDS = ["task_name", "assigned_to_email", "list_name", "due_date", "board"]

# The read-only company directory: 20 colleague addresses (15 task holders + 5 CRM owners),
# one email_address column, no names.  The user (Sam) is not in it.
DIRECTORY = [
    "aisha.chen@atlas.com", "akira.sato@atlas.com", "amir.ali@atlas.com",
    "anaya.patel@atlas.com", "carlos.rodriguez@atlas.com", "chenwei.zhang@atlas.com",
    "dmitri.ivanov@atlas.com", "fatima.khan@atlas.com", "jinsoo.kim@atlas.com",
    "kofi.mensah@atlas.com", "leila.azizi@atlas.com", "lena.schmidt@atlas.com",
    "luis.ortiz@atlas.com", "nadia.moreau@atlas.com", "nia.johnson@atlas.com",
    "olga.petrova@atlas.com", "raj.patel@atlas.com", "santiago.martinez@atlas.com",
    "sofia.santos@atlas.com", "yuki.tanaka@atlas.com",
]


# ---------------------------------------------------------------------------
# Read-only analytics table (1,000 visitor rows, 2023-09-01 .. 2023-11-29)
# ---------------------------------------------------------------------------

ANALYTICS_SEED = 20231130


def _generate_analytics():
    """Deterministically build the fixed 1,000-row visitor table.

    Every day from 2023-09-01 to 2023-11-29 has at least one visit; nothing on or
    after 2023-11-30.  Columns: date_of_visit, visitor_id, page_views,
    session_duration_seconds, traffic_source, user_engaged (bool).
    """
    rng = random.Random(ANALYTICS_SEED)
    start = _dt.date(2023, 9, 1)
    days = [(start + _dt.timedelta(d)).isoformat() for d in range(90)]
    counts = [1] * len(days)
    for _ in range(1000 - len(days)):
        counts[rng.randrange(len(days))] += 1
    sources = ["search engine", "direct", "social media", "referral"]
    rows = []
    for day, n in zip(days, counts):
        for _ in range(n):
            page_views = rng.randint(1, 10)
            duration = float(rng.randint(5, 60))
            source = rng.choices(sources, weights=[35, 25, 20, 20])[0]
            engaged = page_views >= 4 and duration >= 40
            rows.append({
                "date_of_visit": day,
                "visitor_id": str(len(rows)).zfill(3),
                "page_views": page_views,
                "session_duration_seconds": duration,
                "traffic_source": source,
                "user_engaged": engaged,
            })
    return rows


ANALYTICS_ROWS = _generate_analytics()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

class ToolError(Exception):
    """A tool's error answer (becomes ok=False, error=<message>)."""


class _NaN:
    """Marker for an empty seed cell (renders as NaN in search results, null in state())."""

    _inst = None

    def __new__(cls):
        if cls._inst is None:
            cls._inst = super().__new__(cls)
        return cls._inst

    def __repr__(self):
        return "NaN"


NAN = _NaN()


class Timestamp:
    """A timestamp cell written by the app (sent_datetime of emails sent in the run)."""

    __slots__ = ("value",)

    def __init__(self, value: str):
        self.value = value

    def __eq__(self, other):
        return isinstance(other, Timestamp) and other.value == self.value

    def __hash__(self):
        return hash(self.value)

    def __repr__(self):
        return f"Timestamp({self.value!r})"


def _is_empty(v) -> bool:
    return v is None or v is NAN


def _cell_text(v) -> str:
    if isinstance(v, Timestamp):
        return v.value
    return v


_TS_FORMATS = [
    "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M:%S.%f", "%Y-%m-%d %H:%M", "%Y-%m-%d %H",
    "%Y-%m-%d", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M:%S.%f", "%Y-%m-%dT%H:%M",
    "%Y-%m-%dT%H", "%Y/%m/%d %H:%M:%S", "%Y/%m/%d %H:%M", "%Y/%m/%d", "%Y-%m",
    "%Y%m%d", "%Y%m%d %H:%M:%S", "%Y-%m-%d %I:%M %p", "%Y-%m-%d %I:%M:%S %p",
    "%Y-%m-%d %I%p", "%Y-%m-%d %I %p", "%m/%d/%Y", "%m/%d/%Y %H:%M:%S", "%m/%d/%Y %H:%M",
    "%B %d, %Y", "%b %d, %Y", "%B %d %Y", "%b %d %Y", "%d %B %Y", "%d %b %Y",
    "%B %d, %Y %H:%M:%S", "%b %d, %Y %H:%M:%S", "%B %d, %Y %H:%M", "%b %d, %Y %H:%M",
]


def parse_timestamp(value) -> _dt.datetime:
    """Parse a value roughly like pandas.Timestamp(str) does; raise ToolError on failure."""
    if isinstance(value, Timestamp):
        value = value.value
    if not isinstance(value, str):
        raise ToolError(f"DateParseError: Unknown datetime string format, unable to parse: {value}")
    s = value.strip()
    if s.endswith("Z"):
        s = s[:-1]
    # drop a trailing UTC offset such as +00:00
    if len(s) > 6 and s[-6] in "+-" and s[-3] == ":" and "T" in s:
        s = s[:-6]
    for fmt in _TS_FORMATS:
        try:
            return _dt.datetime.strptime(s, fmt)
        except ValueError:
            continue
    raise ToolError(f"DateParseError: Unknown datetime string format, unable to parse: {value}")


def _fmt_dt(d: _dt.datetime) -> str:
    return d.strftime("%Y-%m-%d %H:%M:%S")


def _jsonable_out(v):
    """Cell value as returned by read tools (NaN token for empty seed cells)."""
    if v is NAN:
        return float("nan")
    if isinstance(v, Timestamp):
        return v.value
    return v


def _state_cell(v):
    """Cell value as written by state()."""
    if v is NAN:
        return None
    if isinstance(v, Timestamp):
        return {"$type": "Timestamp", "value": v.value}
    return v


def _sort_key(row: dict) -> str:
    return json.dumps(row, sort_keys=True, ensure_ascii=False)


# ---------------------------------------------------------------------------
# Tables
# ---------------------------------------------------------------------------

class Table:
    def __init__(self, name: str, columns: list, rows: list, seed_ids: set):
        self.name = name
        self.id_col = TABLE_ID[name]
        self.columns = list(columns)
        self.rows = rows  # frame order
        self.seed_ids = set(seed_ids)

    def find(self, rid):
        for i, r in enumerate(self.rows):
            if r[self.id_col] == rid:
                return i, r
        return None, None

    def next_id(self) -> str:
        ids = [int(r[self.id_col]) for r in self.rows
               if isinstance(r[self.id_col], str) and r[self.id_col].isdigit()]
        return str((max(ids) + 1) if ids else 0).zfill(8)

    def append(self, row: dict) -> str:
        rid = self.next_id()
        full = {c: None for c in self.columns}
        full.update(row)
        full[self.id_col] = rid
        self.rows.append(full)
        return rid

    def delete(self, rid) -> bool:
        i, _ = self.find(rid)
        if i is None:
            return False
        del self.rows[i]
        return True

    def snapshot(self) -> dict:
        seed = {}
        new = []
        for r in self.rows:
            out = {c: _state_cell(r.get(c)) for c in sorted(self.columns)}
            rid = r[self.id_col]
            if rid in self.seed_ids:
                seed[rid] = out
            else:
                out.pop(self.id_col, None)
                new.append(out)
        new.sort(key=_sort_key)
        seed = {k: seed[k] for k in sorted(seed)}
        return {"columns": list(self.columns), "new": new, "seed": seed}


# ---------------------------------------------------------------------------
# Environment
# ---------------------------------------------------------------------------

class Env:
    def __init__(self):
        self.task_id = None
        self._loaded = False
        self._pre = None

    # ------------------------------------------------------------------ setup
    @staticmethod
    def _pre_state_dir() -> str:
        return os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES

    def _state_file_for(self, task_id) -> str:
        base = self._pre_state_dir()
        rel = None
        index_path = os.path.join(os.path.dirname(os.path.abspath(base)), "pre_state_index.json")
        try:
            with open(index_path, "r", encoding="utf-8") as fh:
                idx = json.load(fh)
            if isinstance(idx, dict):
                rel = idx.get(task_id)
        except (OSError, ValueError):
            rel = None
        if rel is None:
            rel = PRE_STATE_INDEX.get(task_id, DEFAULT_STATE_FILE)
        return os.path.join(base, os.path.basename(rel))

    def reset(self, task_id: str) -> None:
        self.task_id = task_id
        with open(self._state_file_for(task_id), "r", encoding="utf-8") as fh:
            pre = json.load(fh)
        self._load(pre)

    def _ensure_loaded(self):
        if not self._loaded:
            with open(os.path.join(self._pre_state_dir(), DEFAULT_STATE_FILE), "r",
                      encoding="utf-8") as fh:
                self._load(json.load(fh))

    def _load(self, pre: dict) -> None:
        self._pre = pre
        self.tables = {}
        for name in TABLE_ID:
            t = pre.get(name) or {}
            columns = t.get("columns") or TABLE_COLUMNS[name]
            id_col = TABLE_ID[name]
            seed = t.get("seed") or {}
            rows = []
            for rid in sorted(seed):
                src = seed[rid]
                row = {}
                for c in columns:
                    v = src.get(c)
                    row[c] = NAN if v is None else self._load_cell(v)
                row[id_col] = rid
                rows.append(row)
            if name == "calendar_events":
                # the seed calendar is stored sorted by start time
                rows.sort(key=lambda r: (str(r.get("event_start")), r[id_col]))
            table = Table(name, columns, rows, set(seed))
            for src in (t.get("new") or []):
                row = {c: self._load_cell(src.get(c)) for c in columns if c != id_col}
                table.append(row)
            self.tables[name] = table
        self.plots = list((pre.get("plots_data") or {}).get("file_paths") or [])
        self._stubs = {k: copy.deepcopy(pre.get(k)) for k in ("analytics_data", "directory_emails")}
        self._key_order = list(pre.keys())
        self._loaded = True

    @staticmethod
    def _load_cell(v):
        if isinstance(v, dict) and v.get("$type") == "Timestamp":
            return Timestamp(str(v.get("value")))
        return v

    # ------------------------------------------------------------------ state
    def state(self) -> dict:
        self._ensure_loaded()
        out = {}
        keys = self._key_order or ["analytics_data", "calendar_events", "crm_data",
                                   "directory_emails", "emails", "plots_data", "project_tasks"]
        for k in keys:
            if k in self.tables:
                out[k] = self.tables[k].snapshot()
            elif k == "plots_data":
                out[k] = {"columns": ["file_path"], "file_paths": sorted(self.plots)}
            elif k in self._stubs:
                out[k] = copy.deepcopy(self._stubs[k])
            else:
                out[k] = copy.deepcopy(self._pre.get(k))
        for k in self.tables:
            if k not in out:
                out[k] = self.tables[k].snapshot()
        if "plots_data" not in out:
            out["plots_data"] = {"columns": ["file_path"], "file_paths": sorted(self.plots)}
        return out

    # ------------------------------------------------------------------ call
    def call(self, tool: str, args: dict) -> dict:
        try:
            args_copy = copy.deepcopy(args)
        except Exception:  # pragma: no cover - defensive
            args_copy = args
        entry = {"tool": tool, "args": args_copy, "ok": False, "result": None, "error": None}
        try:
            self._ensure_loaded()
            spec = TOOLS.get(tool) if isinstance(tool, str) else None
            if spec is None:
                entry["error"] = f"unknown tool '{tool}'"
                return entry
            if args is None:
                args = {}
            if not isinstance(args, dict):
                entry["error"] = "arguments must be a JSON object mapping argument names to values"
                return entry
            method, params = spec
            kwargs = {}
            for k, v in args.items():
                if k not in params:
                    short = tool.split(".", 1)[-1]
                    entry["error"] = f"TypeError: {short}() got an unexpected keyword argument '{k}'"
                    return entry
                if v is not None and not isinstance(v, str):
                    v = str(v)
                kwargs[k] = v
            call_args = {p: kwargs.get(p, default) for p, default in params.items()}
            result = method(self, **call_args)
            json.dumps(result)  # must be JSON-serialisable
            entry["ok"] = True
            entry["result"] = result
        except ToolError as e:
            entry["error"] = str(e)
        except Exception as e:  # never crash
            entry["error"] = f"{type(e).__name__}: {e}"
        return entry

    # ================================================================== EMAIL
    def _email_rec(self, r, dt_text):
        return {
            "email_id": r["email_id"],
            "inbox/outbox": _jsonable_out(r["inbox/outbox"]),
            "sender/recipient": _jsonable_out(r["sender/recipient"]),
            "subject": _jsonable_out(r["subject"]),
            "sent_datetime": dt_text,
            "body": _jsonable_out(r["body"]),
        }

    @staticmethod
    def _email_dt(r) -> _dt.datetime:
        v = r.get("sent_datetime")
        try:
            return parse_timestamp(v)
        except ToolError:
            return _dt.datetime.min

    def email_get_email_information_by_id(self, email_id=None, field=None):
        if not email_id:
            raise ToolError("Email ID not provided.")
        if not field:
            raise ToolError("Field not provided.")
        _, r = self.tables["emails"].find(email_id)
        if r is None:
            raise ToolError("Email not found.")
        alias = {"sender": "sender/recipient", "sent_date": "sent_datetime"}
        col = alias.get(field, field)
        if col not in self.tables["emails"].columns:
            raise ToolError("Field not found.")
        v = r.get(col)
        if col == "sent_datetime":
            try:
                v = _fmt_dt(parse_timestamp(v))
            except ToolError:
                v = _cell_text(v)
        return {field: _jsonable_out(v)}

    def email_search_emails(self, query="", date_min=None, date_max=None):
        if query is None:
            raise ToolError("AttributeError: 'NoneType' object has no attribute 'lower'")
        words = query.lower().split()
        dmin = parse_timestamp(date_min).date() if date_min else None
        dmax = parse_timestamp(date_max).date() if date_max else None
        matches = []
        for pos, r in enumerate(self.tables["emails"].rows):
            text = " ".join("" if _is_empty(r.get(c)) else str(_cell_text(r.get(c)))
                            for c in ("subject", "body", "sender/recipient")).lower()
            if not all(w in text for w in words):
                continue
            d = self._email_dt(r)
            if dmin is not None and d.date() < dmin:
                continue
            if dmax is not None and d.date() > dmax:
                continue
            matches.append((d, pos, r))
        # newest first; among equal timestamps the later-written row first
        matches.sort(key=lambda x: (x[0], x[1]), reverse=True)
        top = matches[:5]
        all_midnight = bool(top) and all(d.time() == _dt.time(0, 0) for d, _, _ in top)
        out = []
        for d, _, r in top:
            text = d.strftime("%Y-%m-%d") if all_midnight else _fmt_dt(d)
            out.append(self._email_rec(r, text))
        return out

    def _write_email(self, recipient, subject, body):
        if not recipient or not subject or not body:
            raise ToolError("Recipient, subject, or body not provided.")
        if "@" not in recipient or "." not in recipient:
            raise ToolError("Invalid recipient email address.")
        self.tables["emails"].append({
            "inbox/outbox": "outbox",
            "sender/recipient": recipient.lower(),
            "subject": subject,
            "sent_datetime": Timestamp(NOW_STR),
            "body": body,
        })

    def email_send_email(self, recipient=None, subject=None, body=None):
        self._write_email(recipient, subject, body)
        return "Email sent successfully."

    def email_delete_email(self, email_id=None):
        if not email_id:
            raise ToolError("Email ID not provided.")
        if not self.tables["emails"].delete(email_id):
            raise ToolError("Email not found.")
        return "Email deleted successfully."

    def email_forward_email(self, email_id=None, recipient=None):
        if not email_id or not recipient:
            raise ToolError("Email ID or recipient not provided.")
        _, r = self.tables["emails"].find(email_id)
        if r is None:
            raise ToolError("Email not found.")
        if "@" not in recipient or "." not in recipient:
            raise ToolError("Invalid recipient email address.")
        subject = _cell_text(r.get("subject"))
        subject = "" if _is_empty(subject) else str(subject)
        self._write_email(recipient, "FW: " + subject, r.get("body"))
        return "Email forwarded successfully."

    def email_reply_email(self, email_id=None, body=None):
        if not email_id or not body:
            raise ToolError("Email ID or body not provided.")
        _, r = self.tables["emails"].find(email_id)
        if r is None:
            raise ToolError("Email not found.")
        to = r.get("sender/recipient")
        subject = r.get("subject")
        self._write_email(None if _is_empty(to) else to, None if _is_empty(subject) else subject, body)
        return "Email replied successfully."

    # =============================================================== CALENDAR
    def calendar_get_event_information_by_id(self, event_id=None, field=None):
        if not event_id:
            raise ToolError("Event ID not provided.")
        if not field:
            raise ToolError("Field not provided.")
        _, r = self.tables["calendar_events"].find(event_id)
        if r is None:
            raise ToolError("Event not found.")
        if field not in self.tables["calendar_events"].columns:
            raise ToolError("Field not found.")
        return {field: _jsonable_out(r.get(field))}

    def calendar_search_events(self, query="", time_min=None, time_max=None):
        if query is None:
            raise ToolError("AttributeError: 'NoneType' object has no attribute 'upper'")
        tmin = parse_timestamp(time_min) if time_min else None
        tmax = parse_timestamp(time_max) if time_max else None
        q = query.upper()
        matched = []
        for r in self.tables["calendar_events"].rows:
            name = r.get("event_name")
            mail = r.get("participant_email")
            name = "" if _is_empty(name) else str(name)
            mail = "" if _is_empty(mail) else str(mail)
            if q in name.upper() or q in mail.upper():
                matched.append(r)
        if tmin is not None or tmax is not None:
            kept = []
            parsed = []
            for r in matched:
                start = parse_timestamp(r.get("event_start"))
                end = None
                if tmin is not None:
                    dur = r.get("duration")
                    try:
                        minutes = int(dur)
                    except (TypeError, ValueError):
                        raise ToolError(f"ValueError: invalid literal for int() with base 10: {dur!r}")
                    end = start + _dt.timedelta(minutes=minutes)
                parsed.append((r, start, end))
            for r, start, end in parsed:
                if tmin is not None and not end >= tmin:
                    continue
                if tmax is not None and not start <= tmax:
                    continue
                kept.append(r)
            matched = kept
        cols = self.tables["calendar_events"].columns
        return [{c: _jsonable_out(r.get(c)) for c in cols} for r in matched[:5]]

    def calendar_create_event(self, event_name=None, participant_email=None, event_start=None,
                              duration=None):
        if not event_name:
            raise ToolError("Event name not provided.")
        if not participant_email:
            raise ToolError("Participant email not provided.")
        if not event_start:
            raise ToolError("Event start not provided.")
        if not duration:
            raise ToolError("Event duration not provided.")
        return self.tables["calendar_events"].append({
            "event_name": event_name,
            "participant_email": participant_email.lower(),
            "event_start": event_start,
            "duration": duration,
        })

    def calendar_delete_event(self, event_id=None):
        if not event_id:
            raise ToolError("Event ID not provided.")
        if not self.tables["calendar_events"].delete(event_id):
            raise ToolError("Event not found.")
        return "Event deleted successfully."

    def calendar_update_event(self, event_id=None, field=None, new_value=None):
        if not event_id or not field or not new_value:
            raise ToolError("Event ID, field, or new value not provided.")
        _, r = self.tables["calendar_events"].find(event_id)
        if r is None:
            raise ToolError("Event not found.")
        if field not in EVENT_FIELDS:
            raise ToolError("Field not valid. Please choose from: "
                            + ", ".join(f"'{f}'" for f in EVENT_FIELDS))
        r[field] = new_value.lower() if field == "participant_email" else new_value
        return "Event updated successfully."

    # ==================================================================== CRM
    def _crm_rec(self, r):
        return {c: _jsonable_out(r.get(c)) for c in self.tables["crm_data"].columns}

    def customer_relationship_manager_search_customers(
            self, customer_name=None, customer_email=None, product_interest=None, status=None,
            assigned_to_email=None, last_contact_date_min=None, last_contact_date_max=None,
            follow_up_by_min=None, follow_up_by_max=None):
        text_filters = {
            "customer_name": customer_name, "customer_email": customer_email,
            "product_interest": product_interest, "status": status,
            "assigned_to_email": assigned_to_email,
        }
        bounds = [
            ("last_contact_date", last_contact_date_min, "min"),
            ("last_contact_date", last_contact_date_max, "max"),
            ("follow_up_by", follow_up_by_min, "min"),
            ("follow_up_by", follow_up_by_max, "max"),
        ]
        text_filters = {k: v for k, v in text_filters.items() if v}
        bounds = [b for b in bounds if b[1]]
        if not text_filters and not bounds:
            raise ToolError("No search parameters provided. Please provide at least one parameter.")
        out = []
        for r in self.tables["crm_data"].rows:
            ok = True
            for col, val in text_filters.items():
                cell = r.get(col)
                if _is_empty(cell) or val.lower() not in str(cell).lower():
                    ok = False
                    break
            if ok:
                for col, val, kind in bounds:
                    cell = r.get(col)
                    if _is_empty(cell):
                        ok = False
                        break
                    cell = str(cell)
                    if (kind == "min" and not cell >= val) or (kind == "max" and not cell <= val):
                        ok = False
                        break
            if ok:
                out.append(self._crm_rec(r))
                if len(out) == 5:
                    break
        return out

    @staticmethod
    def _status_error():
        return ToolError("Status not valid. Please choose from: "
                         + ", ".join(f"'{s}'" for s in CRM_STATUSES))

    @staticmethod
    def _product_error():
        return ToolError("Product interest not valid. Please choose from: "
                         + ", ".join(f"'{s}'" for s in CRM_PRODUCTS))

    def customer_relationship_manager_update_customer(self, customer_id=None, field=None,
                                                      new_value=None):
        if not customer_id or not field or not new_value:
            raise ToolError("Customer ID, field, or new value not provided.")
        if field == "status" and new_value not in CRM_STATUSES:
            raise self._status_error()
        if field == "product_interest" and new_value not in CRM_PRODUCTS:
            raise self._product_error()
        _, r = self.tables["crm_data"].find(customer_id)
        if r is None:
            raise ToolError("Customer not found.")
        if field not in CUSTOMER_FIELDS:
            raise ToolError("Field not valid. Please choose from: "
                            + ", ".join(f"'{f}'" for f in CUSTOMER_FIELDS))
        if field in ("assigned_to_email", "customer_email"):
            new_value = new_value.lower()
        r[field] = new_value
        return "Customer updated successfully."

    def customer_relationship_manager_add_customer(
            self, customer_name=None, assigned_to_email=None, status=None, customer_email=None,
            customer_phone=None, last_contact_date=None, product_interest=None, notes="",
            follow_up_by=None):
        if not customer_name or not assigned_to_email or not status:
            raise ToolError("Please provide all required fields: customer_name, "
                            "assigned_to_email, status.")
        if status not in CRM_STATUSES:
            raise self._status_error()
        if product_interest and product_interest not in CRM_PRODUCTS:
            raise self._product_error()
        return self.tables["crm_data"].append({
            "customer_name": customer_name,
            "assigned_to_email": assigned_to_email.lower(),
            "customer_email": customer_email.lower() if customer_email else None,
            "customer_phone": customer_phone or None,
            "last_contact_date": last_contact_date or None,
            "product_interest": product_interest or None,
            "status": status,
            "follow_up_by": follow_up_by or None,
            "notes": "" if notes is None else notes,
        })

    def customer_relationship_manager_delete_customer(self, customer_id=None):
        if not customer_id:
            raise ToolError("Customer ID not provided.")
        if not self.tables["crm_data"].delete(customer_id):
            raise ToolError("Customer not found.")
        return "Customer deleted successfully."

    # ===================================================== PROJECT MANAGEMENT
    def _assignees(self):
        return {str(r.get("assigned_to_email")).lower() for r in self.tables["project_tasks"].rows
                if not _is_empty(r.get("assigned_to_email"))}

    @staticmethod
    def _list_error():
        return ToolError("List not valid. Please choose from: "
                         + ", ".join(f"'{s}'" for s in PM_LISTS))

    @staticmethod
    def _board_error():
        return ToolError("Board not valid. Please choose from: "
                         + ", ".join(f"'{s}'" for s in PM_BOARDS))

    def project_management_get_task_information_by_id(self, task_id=None, field=None):
        if not task_id:
            raise ToolError("Task ID not provided.")
        if not field:
            raise ToolError("Field not provided.")
        _, r = self.tables["project_tasks"].find(task_id)
        if r is None:
            raise ToolError("Task not found.")
        if field not in self.tables["project_tasks"].columns:
            raise ToolError("Field not found.")
        return {field: _jsonable_out(r.get(field))}

    def project_management_search_tasks(self, task_name=None, assigned_to_email=None,
                                        list_name=None, due_date=None, board=None):
        filters = {"task_name": task_name, "assigned_to_email": assigned_to_email,
                   "list_name": list_name, "due_date": due_date, "board": board}
        filters = {k: v for k, v in filters.items() if v}
        if not filters:
            raise ToolError("No search parameters provided.")
        cols = self.tables["project_tasks"].columns
        out = []
        for r in self.tables["project_tasks"].rows:
            if all(not _is_empty(r.get(c)) and v.lower() in str(r.get(c)).lower()
                   for c, v in filters.items()):
                out.append({c: _jsonable_out(r.get(c)) for c in cols})
                if len(out) == 200:
                    break
        return out

    def project_management_create_task(self, task_name=None, assigned_to_email=None,
                                       list_name=None, due_date=None, board=None):
        if not task_name or not assigned_to_email or not list_name or not due_date or not board:
            raise ToolError("Missing task details.")
        if list_name not in PM_LISTS:
            raise self._list_error()
        if board not in PM_BOARDS:
            raise self._board_error()
        assignee = assigned_to_email.lower()
        if assignee not in self._assignees():
            raise ToolError("Assignee email not valid. Please choose from the list of team members.")
        return self.tables["project_tasks"].append({
            "task_name": task_name,
            "assigned_to_email": assignee,
            "list_name": list_name,
            "due_date": due_date,
            "board": board,
        })

    def project_management_delete_task(self, task_id=None):
        if not task_id:
            raise ToolError("Task ID not provided.")
        if not self.tables["project_tasks"].delete(task_id):
            raise ToolError("Task not found.")
        return "Task deleted successfully."

    def project_management_update_task(self, task_id=None, field=None, new_value=None):
        if not task_id or not field or not new_value:
            raise ToolError("Task ID, field, or new value not provided.")
        if field == "list_name" and new_value not in PM_LISTS:
            raise self._list_error()
        if field == "board" and new_value not in PM_BOARDS:
            raise self._board_error()
        if field == "assigned_to_email":
            new_value = new_value.lower()
            if new_value not in self._assignees():
                raise ToolError("Assignee email not valid. Please choose from the list of team members.")
        _, r = self.tables["project_tasks"].find(task_id)
        if r is None:
            raise ToolError("Task not found.")
        if field not in TASK_FIELDS:
            raise ToolError("Field not valid.")
        r[field] = new_value
        return "Task updated successfully."

    # ============================================================== DIRECTORY
    def company_directory_find_email_address(self, name=""):
        if not name:
            raise ToolError("Name not provided.")
        needle = name.lower()
        found = [a for a in DIRECTORY if needle in a]
        if not found:
            raise ToolError("No employee found with that name.")
        return found

    # ============================================================== ANALYTICS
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
        return {d: days[d] for d in sorted(days)}

    def analytics_get_visitor_information_by_id(self, visitor_id=None):
        if not visitor_id:
            raise ToolError("Visitor ID not provided.")
        rows = [r for r in ANALYTICS_ROWS if r["visitor_id"] == visitor_id]
        if not rows:
            raise ToolError("Visitor not found.")
        return [{
            "date_of_visit": r["date_of_visit"],
            "visitor_id": r["visitor_id"],
            "page_views": str(r["page_views"]),
            "session_duration_seconds": str(r["session_duration_seconds"]),
            "traffic_source": r["traffic_source"],
            "user_engaged": str(r["user_engaged"]),
        } for r in rows]

    def analytics_total_visits_count(self, time_min=None, time_max=None):
        return {d: len(v) for d, v in self._by_day(self._analytics_rows(time_min, time_max)).items()}

    def analytics_engaged_users_count(self, time_min=None, time_max=None):
        return {d: sum(1 for r in v if r["user_engaged"])
                for d, v in self._by_day(self._analytics_rows(time_min, time_max)).items()}

    def analytics_traffic_source_count(self, time_min=None, time_max=None, traffic_source=None):
        if traffic_source and traffic_source not in TRAFFIC_SOURCES:
            raise ToolError("Traffic source must be one of "
                            + ", ".join(f"'{s}'" for s in TRAFFIC_SOURCES))
        return {d: sum(1 for r in v if not traffic_source or r["traffic_source"] == traffic_source)
                for d, v in self._by_day(self._analytics_rows(time_min, time_max)).items()}

    def analytics_get_average_session_duration(self, time_min=None, time_max=None):
        return {d: sum(r["session_duration_seconds"] for r in v) / len(v)
                for d, v in self._by_day(self._analytics_rows(time_min, time_max)).items()}

    def analytics_create_plot(self, time_min=None, time_max=None, value_to_plot=None,
                              plot_type=None):
        if not time_min:
            raise ToolError("Start date not provided.")
        if not time_max:
            raise ToolError("End date not provided.")
        if value_to_plot not in PLOT_VALUES:
            raise ToolError("Value to plot must be one of "
                            + ", ".join(f"'{v}'" for v in PLOT_VALUES))
        if plot_type not in PLOT_TYPES:
            raise ToolError("Plot type must be one of "
                            + ", ".join(f"'{v}'" for v in PLOT_TYPES))
        path = f"plots/{time_min}_{time_max}_{value_to_plot}_{plot_type}.png"
        self.plots.append(path)
        return path


# ---------------------------------------------------------------------------
# Tool registry: name -> (method, {param: default})
# ---------------------------------------------------------------------------

TOOLS = {
    "email.get_email_information_by_id": (Env.email_get_email_information_by_id,
                                           {"email_id": None, "field": None}),
    "email.search_emails": (Env.email_search_emails,
                            {"query": "", "date_min": None, "date_max": None}),
    "email.send_email": (Env.email_send_email,
                         {"recipient": None, "subject": None, "body": None}),
    "email.delete_email": (Env.email_delete_email, {"email_id": None}),
    "email.forward_email": (Env.email_forward_email, {"email_id": None, "recipient": None}),
    "email.reply_email": (Env.email_reply_email, {"email_id": None, "body": None}),
    "calendar.get_event_information_by_id": (Env.calendar_get_event_information_by_id,
                                             {"event_id": None, "field": None}),
    "calendar.search_events": (Env.calendar_search_events,
                               {"query": "", "time_min": None, "time_max": None}),
    "calendar.create_event": (Env.calendar_create_event,
                              {"event_name": None, "participant_email": None,
                               "event_start": None, "duration": None}),
    "calendar.delete_event": (Env.calendar_delete_event, {"event_id": None}),
    "calendar.update_event": (Env.calendar_update_event,
                              {"event_id": None, "field": None, "new_value": None}),
    "customer_relationship_manager.search_customers": (
        Env.customer_relationship_manager_search_customers,
        {"customer_name": None, "customer_email": None, "product_interest": None,
         "status": None, "assigned_to_email": None, "last_contact_date_min": None,
         "last_contact_date_max": None, "follow_up_by_min": None, "follow_up_by_max": None}),
    "customer_relationship_manager.update_customer": (
        Env.customer_relationship_manager_update_customer,
        {"customer_id": None, "field": None, "new_value": None}),
    "customer_relationship_manager.add_customer": (
        Env.customer_relationship_manager_add_customer,
        {"customer_name": None, "assigned_to_email": None, "status": None,
         "customer_email": None, "customer_phone": None, "last_contact_date": None,
         "product_interest": None, "notes": "", "follow_up_by": None}),
    "customer_relationship_manager.delete_customer": (
        Env.customer_relationship_manager_delete_customer, {"customer_id": None}),
    "project_management.get_task_information_by_id": (
        Env.project_management_get_task_information_by_id, {"task_id": None, "field": None}),
    "project_management.search_tasks": (
        Env.project_management_search_tasks,
        {"task_name": None, "assigned_to_email": None, "list_name": None, "due_date": None,
         "board": None}),
    "project_management.create_task": (
        Env.project_management_create_task,
        {"task_name": None, "assigned_to_email": None, "list_name": None, "due_date": None,
         "board": None}),
    "project_management.delete_task": (Env.project_management_delete_task, {"task_id": None}),
    "project_management.update_task": (
        Env.project_management_update_task, {"task_id": None, "field": None, "new_value": None}),
    "company_directory.find_email_address": (Env.company_directory_find_email_address,
                                             {"name": ""}),
    "analytics.get_visitor_information_by_id": (Env.analytics_get_visitor_information_by_id,
                                                {"visitor_id": None}),
    "analytics.total_visits_count": (Env.analytics_total_visits_count,
                                     {"time_min": None, "time_max": None}),
    "analytics.engaged_users_count": (Env.analytics_engaged_users_count,
                                      {"time_min": None, "time_max": None}),
    "analytics.traffic_source_count": (Env.analytics_traffic_source_count,
                                       {"time_min": None, "time_max": None,
                                        "traffic_source": None}),
    "analytics.get_average_session_duration": (Env.analytics_get_average_session_duration,
                                               {"time_min": None, "time_max": None}),
    "analytics.create_plot": (Env.analytics_create_plot,
                              {"time_min": None, "time_max": None, "value_to_plot": None,
                               "plot_type": None}),
}
