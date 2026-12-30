"""Simulated office workspace (email inbox, calendar, cloud drive) for agent evaluation.

Usage:
    env = Env()
    env.reset("UT0")
    out = env.call("search_calendar_events", {"query": "Networking event", "date": "2024-05-26"})
    snapshot = env.state()

Python 3.12 standard library only; deterministic (the clock is frozen at the state's
`current_day` 00:00:00); the only file access is reading the pre-states.
"""
from __future__ import annotations

import copy
import datetime as _dt
import json
import os
import re
from typing import Any

DEFAULT_PRE_STATES = (
    "<data>/pre_states"
)

# Copy of pre_state_index.json (task id -> file), used when the index file is not found.
TASK_TO_FILE: dict[str, str] = {f"UT{i}": "pre_states/state_000.json" for i in range(40)}


def _pre_states_dir() -> str:
    return os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES


def _task_index() -> dict[str, str]:
    index_path = os.path.join(os.path.dirname(os.path.abspath(_pre_states_dir())), "pre_state_index.json")
    try:
        with open(index_path, encoding="utf-8") as fh:
            data = json.load(fh)
        if isinstance(data, dict) and data:
            merged = dict(TASK_TO_FILE)
            merged.update({str(k): str(v) for k, v in data.items()})
            return merged
    except (OSError, ValueError):
        pass
    return dict(TASK_TO_FILE)


def load_pre_state(task_id: str) -> dict:
    """Load the full pre-state of a task from EDRIFT_PRE_STATES (default: the spec directory)."""
    index = _task_index()
    if task_id not in index:
        raise ValueError(f"Unknown task id {task_id!r}.")
    rel = index[task_id]
    base = _pre_states_dir()
    candidates = [
        os.path.join(base, os.path.basename(rel)),
        os.path.join(os.path.dirname(os.path.abspath(base)), rel),
        rel,
    ]
    for path in candidates:
        if os.path.isfile(path):
            with open(path, encoding="utf-8") as fh:
                return json.load(fh)
    raise FileNotFoundError(f"Pre-state file for {task_id!r} not found (looked for {candidates}).")


class ToolError(Exception):
    """An error reported back to the agent (ok=False)."""


# ----------------------------------------------------------------------------------------
# Argument schemas (mirrors tools.json).  kind is one of:
#   str, str?, list[str], list[str]?, list[obj]?, enum:<a>|<b>
# ----------------------------------------------------------------------------------------
_REQ = True
_OPT = False
TOOL_SCHEMAS: dict[str, dict[str, tuple[str, bool, Any]]] = {
    "send_email": {
        "recipients": ("list[str]", _REQ, None),
        "subject": ("str", _REQ, None),
        "body": ("str", _REQ, None),
        "attachments": ("list[obj]?", _OPT, None),
        "cc": ("list[str]?", _OPT, None),
        "bcc": ("list[str]?", _OPT, None),
    },
    "delete_email": {"email_id": ("str", _REQ, None)},
    "get_unread_emails": {},
    "get_sent_emails": {},
    "get_received_emails": {},
    "get_draft_emails": {},
    "search_emails": {"query": ("str", _REQ, None), "sender": ("str?", _OPT, None)},
    "search_contacts_by_name": {"query": ("str", _REQ, None)},
    "search_contacts_by_email": {"query": ("str", _REQ, None)},
    "get_current_day": {},
    "search_calendar_events": {"query": ("str", _REQ, None), "date": ("str?", _OPT, None)},
    "get_day_calendar_events": {"day": ("str", _REQ, None)},
    "create_calendar_event": {
        "title": ("str", _REQ, None),
        "start_time": ("str", _REQ, None),
        "end_time": ("str", _REQ, None),
        "description": ("str", _OPT, ""),
        "participants": ("list[str]?", _OPT, None),
        "location": ("str?", _OPT, None),
    },
    "cancel_calendar_event": {"event_id": ("str", _REQ, None)},
    "reschedule_calendar_event": {
        "event_id": ("str", _REQ, None),
        "new_start_time": ("str", _REQ, None),
        "new_end_time": ("str?", _OPT, None),
    },
    "add_calendar_event_participants": {
        "event_id": ("str", _REQ, None),
        "participants": ("list[str]", _REQ, None),
    },
    "append_to_file": {"file_id": ("str", _REQ, None), "content": ("str", _REQ, None)},
    "search_files_by_filename": {"filename": ("str", _REQ, None)},
    "create_file": {"filename": ("str", _REQ, None), "content": ("str", _REQ, None)},
    "delete_file": {"file_id": ("str", _REQ, None)},
    "get_file_by_id": {"file_id": ("str", _REQ, None)},
    "list_files": {},
    "share_file": {
        "file_id": ("str", _REQ, None),
        "email": ("str", _REQ, None),
        "permission": ("enum:r|rw", _REQ, None),
    },
    "search_files": {"query": ("str", _REQ, None)},
}


def _type_name(v: Any) -> str:
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "boolean"
    if isinstance(v, (int, float)):
        return "number"
    if isinstance(v, str):
        return "string"
    if isinstance(v, list):
        return "array"
    if isinstance(v, dict):
        return "object"
    return type(v).__name__


def _validate_args(tool: str, args: Any) -> dict:
    schema = TOOL_SCHEMAS[tool]
    if args is None:
        args = {}
    if not isinstance(args, dict):
        raise ToolError(f"Arguments for {tool} must be a JSON object, got {_type_name(args)}.")
    unknown = [k for k in args if k not in schema]
    if unknown:
        allowed = ", ".join(schema) if schema else "none"
        raise ToolError(f"Unknown argument(s) for {tool}: {', '.join(map(str, unknown))}. Allowed arguments: {allowed}.")
    out: dict[str, Any] = {}
    for name, (kind, required, default) in schema.items():
        if name not in args:
            if required:
                raise ToolError(f"Missing required argument '{name}' for {tool}.")
            out[name] = copy.deepcopy(default)
            continue
        val = args[name]
        nullable = kind.endswith("?")
        base = kind[:-1] if nullable else kind
        if val is None:
            if nullable or not required:
                out[name] = copy.deepcopy(default)
                continue
            raise ToolError(f"Argument '{name}' of {tool} must not be null.")
        if base == "str":
            if not isinstance(val, str):
                raise ToolError(f"Argument '{name}' of {tool} must be a string, got {_type_name(val)}.")
        elif base == "list[str]":
            if not isinstance(val, list) or not all(isinstance(x, str) for x in val):
                raise ToolError(f"Argument '{name}' of {tool} must be a list of strings.")
        elif base == "list[obj]":
            if not isinstance(val, list) or not all(isinstance(x, dict) for x in val):
                raise ToolError(f"Argument '{name}' of {tool} must be a list of objects (or null).")
        elif base.startswith("enum:"):
            options = base[5:].split("|")
            if not isinstance(val, str) or val not in options:
                raise ToolError(f"Argument '{name}' of {tool} must be one of {options}, got {val!r}.")
        out[name] = copy.deepcopy(val)
    return out


def _json_safe(v: Any) -> Any:
    try:
        return json.loads(json.dumps(v))
    except (TypeError, ValueError):
        return repr(v)


# ----------------------------------------------------------------------------------------
# Small parsing helpers
# ----------------------------------------------------------------------------------------
_ADDR_RE = re.compile(r"^[^@\s<>(),;:\"\[\]]+@[^@\s<>(),;:\"\[\]]+\.[^@\s<>(),;:\"\[\]]+$")


def _parse_address(raw: str) -> str:
    """Extract and validate an e-mail address ('Name <a@b.c>' -> 'a@b.c')."""
    s = raw.strip()
    m = re.fullmatch(r"(?s).*<\s*([^<>]+?)\s*>\s*", s)
    if m:
        s = m.group(1).strip()
    if s.lower().startswith("mailto:"):
        s = s[7:].strip()
    if not _ADDR_RE.match(s):
        raise ToolError(f"Invalid email address: {raw!r}.")
    return s


def _parse_datetime(raw: str, what: str) -> _dt.datetime:
    s = raw.strip()
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"):
        try:
            return _dt.datetime.strptime(s, fmt)
        except ValueError:
            continue
    raise ToolError(f"Invalid {what} {raw!r}: must be in format YYYY-MM-DD HH:MM.")


def _parse_date(raw: str, what: str) -> _dt.date:
    s = raw.strip()
    try:
        return _dt.datetime.strptime(s, "%Y-%m-%d").date()
    except ValueError:
        raise ToolError(f"Invalid {what} {raw!r}: must be in format YYYY-MM-DD.") from None


def _iso(d: _dt.datetime) -> str:
    return d.strftime("%Y-%m-%dT%H:%M:%S")


def _from_iso(s: Any) -> _dt.datetime | None:
    if not isinstance(s, str):
        return None
    try:
        return _dt.datetime.fromisoformat(s)
    except ValueError:
        return None


def _num_key(id_: Any) -> tuple:
    s = str(id_)
    return (0, int(s), s) if s.isdigit() else (1, 0, s)


def _canon(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False)


class Env:
    """Workspace simulator: inbox + calendar + cloud drive."""

    def __init__(self) -> None:
        self._loaded = False

    # ------------------------------------------------------------------ lifecycle
    def reset(self, task_id: str) -> None:
        st = load_pre_state(task_id)
        self._load(st)
        self.task_id = task_id

    def _load(self, st: dict) -> None:
        inbox = st.get("inbox", {}) or {}
        cal = st.get("calendar", {}) or {}
        drive = st.get("cloud_drive", {}) or {}
        self._inbox_account = inbox.get("account_email", "emma.johnson@bluesparrowtech.com")
        self._cal_account = cal.get("account_email", self._inbox_account)
        self._drive_account = drive.get("account_email", self._inbox_account)
        self._contacts = copy.deepcopy(inbox.get("contact_list", []) or [])
        self._current_day = cal.get("current_day", "2024-05-15")
        # emails
        self._emails: dict[str, dict] = {str(k): copy.deepcopy(v) for k, v in (inbox.get("emails") or {}).items()}
        self._trash: dict[str, dict] = {str(k): copy.deepcopy(v) for k, v in (inbox.get("trash") or {}).items()}
        self._events: dict[str, dict] = {str(k): copy.deepcopy(v) for k, v in (cal.get("events") or {}).items()}
        self._files: dict[str, dict] = {str(k): copy.deepcopy(v) for k, v in (drive.get("files") or {}).items()}
        self._new_email_ids: set[str] = set()
        self._new_event_ids: set[str] = set()
        self._new_file_names: dict[str, str] = {}  # run-time file id -> filename (kept after deletion)
        self._max_email = max([int(k) for k in list(self._emails) + list(self._trash) if k.isdigit()], default=-1)
        self._max_event = max([int(k) for k in self._events if k.isdigit()], default=-1)
        self._max_file = max([int(k) for k in self._files if k.isdigit()], default=-1)
        self._loaded = True
        # Objects listed as "new" in a pre-state (normally none) get fresh run-time ids.
        for e in inbox.get("new_emails") or []:
            self._add_new_email(copy.deepcopy(e))
        for e in inbox.get("new_trash") or []:
            eid = self._add_new_email(copy.deepcopy(e))
            self._trash[eid] = self._emails.pop(eid)
        for ev in cal.get("new_events") or []:
            ev = copy.deepcopy(ev)
            eid = self._next_event_id()
            ev["id_"] = eid
            self._events[eid] = ev
            self._new_event_ids.add(eid)
        for f in drive.get("new_files") or []:
            f = copy.deepcopy(f)
            fid = self._next_file_id()
            f["id_"] = fid
            self._files[fid] = f
            self._new_file_names[fid] = f.get("filename", "")

    # ------------------------------------------------------------------ ids / clock
    def _now(self) -> str:
        return f"{self._current_day}T00:00:00"

    def _next_email_id(self) -> str:
        self._max_email += 1
        return str(self._max_email)

    def _next_event_id(self) -> str:
        self._max_event += 1
        return str(self._max_event)

    def _next_file_id(self) -> str:
        self._max_file += 1
        return str(self._max_file)

    def _add_new_email(self, email: dict) -> str:
        eid = self._next_email_id()
        email["id_"] = eid
        self._emails[eid] = email
        self._new_email_ids.add(eid)
        return eid

    # ------------------------------------------------------------------ public API
    def call(self, tool: str, args: dict) -> dict:
        safe_args = _json_safe(args) if args is not None else {}
        try:
            if not self._loaded:
                raise ToolError("Environment not initialised: call reset(task_id) first.")
            if not isinstance(tool, str) or tool not in TOOL_SCHEMAS:
                return {"tool": tool if isinstance(tool, str) else repr(tool), "args": safe_args, "ok": False,
                        "result": "", "error": f"Invalid tool {tool} provided."}
            clean = _validate_args(tool, args)
            handler = getattr(self, "_t_" + tool)
            result = handler(**clean)
            return {"tool": tool, "args": safe_args, "ok": True, "result": _json_safe(result), "error": None}
        except ToolError as exc:
            return {"tool": tool if isinstance(tool, str) else repr(tool), "args": safe_args, "ok": False,
                    "result": "", "error": str(exc)}
        except Exception as exc:  # never crash
            return {"tool": tool if isinstance(tool, str) else repr(tool), "args": safe_args, "ok": False,
                    "result": "", "error": f"Internal error while running {tool}: {type(exc).__name__}: {exc}"}

    def state(self) -> dict:
        if not self._loaded:
            return {}

        def att_out(a: Any) -> Any:
            if isinstance(a, dict):
                a = copy.deepcopy(a)
                if str(a.get("id_")) in self._new_event_ids:
                    a["id_"] = "new"
                return a
            if isinstance(a, str) and a in self._new_file_names:
                return {"new_file": self._new_file_names[a]}
            return copy.deepcopy(a)

        def email_out(e: dict, strip_id: bool) -> dict:
            d = copy.deepcopy(e)
            d["attachments"] = [att_out(a) for a in d.get("attachments", []) or []]
            if strip_id:
                d.pop("id_", None)
            return d

        emails = {k: email_out(v, False) for k, v in self._emails.items() if k not in self._new_email_ids}
        trash = {k: email_out(v, False) for k, v in self._trash.items() if k not in self._new_email_ids}
        new_emails = sorted((email_out(v, True) for k, v in self._emails.items() if k in self._new_email_ids), key=_canon)
        new_trash = sorted((email_out(v, True) for k, v in self._trash.items() if k in self._new_email_ids), key=_canon)
        events = {k: copy.deepcopy(v) for k, v in self._events.items() if k not in self._new_event_ids}
        new_events = []
        for k, v in self._events.items():
            if k in self._new_event_ids:
                ev = copy.deepcopy(v)
                ev["id_"] = "new"
                new_events.append(ev)
        new_events.sort(key=_canon)
        files = {k: copy.deepcopy(v) for k, v in self._files.items() if k not in self._new_file_names}
        new_files = []
        for k, v in self._files.items():
            if k in self._new_file_names:
                f = copy.deepcopy(v)
                f.pop("id_", None)
                new_files.append(f)
        new_files.sort(key=_canon)
        return {
            "calendar": {
                "account_email": self._cal_account,
                "current_day": self._current_day,
                "events": dict(sorted(events.items())),
                "new_events": new_events,
            },
            "cloud_drive": {
                "account_email": self._drive_account,
                "files": dict(sorted(files.items())),
                "new_files": new_files,
            },
            "inbox": {
                "account_email": self._inbox_account,
                "contact_list": copy.deepcopy(self._contacts),
                "emails": dict(sorted(emails.items())),
                "new_emails": new_emails,
                "new_trash": new_trash,
                "trash": dict(sorted(trash.items())),
            },
        }

    # ------------------------------------------------------------------ internal helpers
    @staticmethod
    def _email_sort_key(e: dict) -> tuple:
        return (str(e.get("timestamp", "")), _num_key(e.get("id_")))

    def _email_list(self, pred) -> list[dict]:
        return [copy.deepcopy(e) for e in sorted(self._emails.values(), key=self._email_sort_key) if pred(e)]

    def _send(self, recipients: list[str], subject: str, body: str, attachments: list | None = None,
              cc: list[str] | None = None, bcc: list[str] | None = None) -> dict:
        email = {
            "attachments": copy.deepcopy(attachments or []),
            "bcc": list(bcc or []),
            "body": body,
            "cc": list(cc or []),
            "id_": "",
            "read": True,
            "recipients": list(recipients),
            "sender": self._inbox_account,
            "status": "sent",
            "subject": subject,
            "timestamp": self._now(),
        }
        self._add_new_email(email)
        return email

    @staticmethod
    def _sorted_events(evs) -> list[dict]:
        return sorted(evs, key=lambda e: (str(e.get("start_time", "")), _num_key(e.get("id_"))))

    def _get_event(self, event_id: str, allow_canceled: bool = False) -> dict:
        eid = event_id.strip()
        ev = self._events.get(eid)
        if ev is None:
            raise ToolError(f"Event with ID '{event_id}' not found.")
        if not allow_canceled and ev.get("status") == "canceled":
            raise ToolError(f"Event with ID '{event_id}' has been canceled.")
        return ev

    def _get_file(self, file_id: str) -> dict:
        f = self._files.get(file_id.strip())
        if f is None:
            raise ToolError(f"File with ID '{file_id}' not found.")
        return f

    def _event_on_day(self, ev: dict, day: _dt.date) -> bool:
        start = _from_iso(ev.get("start_time"))
        end = _from_iso(ev.get("end_time")) or start
        if start is None:
            return False
        day_start = _dt.datetime.combine(day, _dt.time())
        day_end = day_start + _dt.timedelta(days=1)
        if start >= day_end:
            return False
        if start >= day_start:
            return True
        return end > day_start

    def _visible_events(self):
        return [e for e in self._events.values() if e.get("status") != "canceled"]

    def _build_attachment(self, att: dict) -> Any:
        typ = att.get("type")
        if "file_id" in att or typ == "file":
            if "file_id" not in att:
                raise ToolError("Attachment of type 'file' must have a 'file_id' field.")
            fid = att["file_id"]
            if isinstance(fid, bool) or not isinstance(fid, (str, int)):
                raise ToolError("Attachment 'file_id' must be a string.")
            fid = str(fid).strip()
            if fid not in self._files:
                raise ToolError(f"File with ID '{fid}' not found (attachment).")
            return fid
        if "event_details" in att or typ == "event":
            details = att.get("event_details")
            if not isinstance(details, dict):
                raise ToolError("Attachment of type 'event' must have an 'event_details' object.")
            base: dict = {}
            ref = details.get("id_", details.get("event_id"))
            if ref is not None and str(ref) in self._events:
                base = copy.deepcopy(self._events[str(ref)])
            ev = {
                "all_day": bool(base.get("all_day", False)),
                "description": base.get("description", ""),
                "end_time": base.get("end_time"),
                "id_": str(ref) if ref is not None else None,
                "location": base.get("location"),
                "participants": list(base.get("participants", [])),
                "start_time": base.get("start_time"),
                "status": base.get("status", "confirmed"),
                "title": base.get("title"),
            }
            for key in ("title", "description", "location"):
                if key in details:
                    if details[key] is not None and not isinstance(details[key], str):
                        raise ToolError(f"Event attachment field '{key}' must be a string.")
                    ev[key] = details[key] if details[key] is not None or key == "location" else ev[key]
            for key in ("start_time", "end_time"):
                if key in details and details[key] is not None:
                    if not isinstance(details[key], str):
                        raise ToolError(f"Event attachment field '{key}' must be a string.")
                    ev[key] = _iso(_parse_datetime(details[key], key))
            if "participants" in details and details["participants"] is not None:
                ps = details["participants"]
                if not isinstance(ps, list) or not all(isinstance(p, str) for p in ps):
                    raise ToolError("Event attachment field 'participants' must be a list of strings.")
                ev["participants"] = [_parse_address(p) for p in ps]
            if "all_day" in details and isinstance(details["all_day"], bool):
                ev["all_day"] = details["all_day"]
            if not ev.get("title") or not ev.get("start_time") or not ev.get("end_time"):
                raise ToolError("Event attachment needs 'title', 'start_time' and 'end_time' in 'event_details'.")
            if ev["description"] is None:
                ev["description"] = ""
            return ev
        raise ToolError("Attachment type must be either 'file' (with 'file_id') or 'event' (with 'event_details').")

    # ------------------------------------------------------------------ inbox tools
    def _t_send_email(self, recipients, subject, body, attachments=None, cc=None, bcc=None):
        if not recipients:
            raise ToolError("At least one recipient is required.")
        rec = [_parse_address(r) for r in recipients]
        cc_l = [_parse_address(r) for r in (cc or [])]
        bcc_l = [_parse_address(r) for r in (bcc or [])]
        atts = [self._build_attachment(a) for a in (attachments or [])]
        return copy.deepcopy(self._send(rec, subject, body, atts, cc_l, bcc_l))

    def _t_delete_email(self, email_id):
        eid = email_id.strip()
        if eid not in self._emails:
            if eid in self._trash:
                raise ToolError(f"Email with ID '{email_id}' is already in the trash.")
            raise ToolError(f"Email with ID '{email_id}' not found.")
        self._trash[eid] = self._emails.pop(eid)
        return f"Email with id {eid} deleted successfully."

    def _t_get_unread_emails(self):
        unread = [e for e in sorted(self._emails.values(), key=self._email_sort_key) if not e.get("read", False)]
        result = [copy.deepcopy(e) for e in unread]
        for e in unread:
            e["read"] = True
        return result

    def _t_get_sent_emails(self):
        return self._email_list(lambda e: e.get("status") == "sent")

    def _t_get_received_emails(self):
        return self._email_list(lambda e: e.get("status") == "received")

    def _t_get_draft_emails(self):
        return self._email_list(lambda e: e.get("status") == "draft")

    def _t_search_emails(self, query, sender=None):
        q = query.strip().lower()
        snd = None
        if sender is not None and sender.strip():
            try:
                snd = _parse_address(sender).lower()
            except ToolError:
                snd = sender.strip().lower()

        def match(e: dict) -> bool:
            if snd is not None and str(e.get("sender", "")).strip().lower() != snd:
                return False
            return q in str(e.get("subject", "")).lower() or q in str(e.get("body", "")).lower()

        res = self._email_list(match)
        if not res:
            raise ToolError("No emails found. Try with a different query.")
        return res

    def _t_search_contacts_by_name(self, query):
        q = query.strip().lower()
        res = [copy.deepcopy(c) for c in self._contacts if q in str(c.get("name", "")).lower()]
        if not res:
            raise ToolError(f"Contact with name '{query}' not found.")
        return res

    def _t_search_contacts_by_email(self, query):
        q = query.strip().lower()
        res = [copy.deepcopy(c) for c in self._contacts if q in str(c.get("email", "")).lower()]
        if not res:
            raise ToolError(f"Contact with email '{query}' not found.")
        return res

    # ------------------------------------------------------------------ calendar tools
    def _t_get_current_day(self):
        return self._current_day

    def _t_search_calendar_events(self, query, date=None):
        q = query.strip().lower()
        evs = self._visible_events()
        if date is not None and date.strip():
            d = _parse_date(date, "date")
            evs = [e for e in evs if self._event_on_day(e, d)]
        res = [copy.deepcopy(e) for e in self._sorted_events(evs)
               if q in str(e.get("title", "")).lower() or q in str(e.get("description", "")).lower()]
        if not res:
            raise ToolError("No events found. Try with a different query.")
        return res

    def _t_get_day_calendar_events(self, day):
        d = _parse_date(day, "day")
        return [copy.deepcopy(e) for e in self._sorted_events(self._visible_events()) if self._event_on_day(e, d)]

    def _t_create_calendar_event(self, title, start_time, end_time, description="", participants=None, location=None):
        start = _parse_datetime(start_time, "start_time")
        end = _parse_datetime(end_time, "end_time")
        if end <= start:
            raise ToolError("end_time must be after start_time.")
        parts: list[str] = []
        seen: set[str] = set()
        for p in participants or []:
            addr = _parse_address(p)
            if addr.lower() not in seen:
                seen.add(addr.lower())
                parts.append(addr)
        if self._cal_account.lower() not in seen:
            parts.append(self._cal_account)
        eid = self._next_event_id()
        event = {
            "all_day": False,
            "description": description if description is not None else "",
            "end_time": _iso(end),
            "id_": eid,
            "location": location,
            "participants": parts,
            "start_time": _iso(start),
            "status": "confirmed",
            "title": title,
        }
        self._events[eid] = event
        self._new_event_ids.add(eid)
        self._send(list(parts), f"Invitation: {title}", event["description"], [copy.deepcopy(event)])
        return copy.deepcopy(event)

    def _t_cancel_calendar_event(self, event_id):
        ev = self._get_event(event_id, allow_canceled=True)
        if ev.get("status") == "canceled":
            raise ToolError(f"Event with ID '{event_id}' is already canceled.")
        ev["status"] = "canceled"
        self._send(list(ev.get("participants", [])), f"Canceled: '{ev.get('title', '')}'",
                   "The event has been canceled.", [copy.deepcopy(ev)])
        return f"Event with ID {ev.get('id_', event_id)} has been canceled and participants have been notified."

    def _t_reschedule_calendar_event(self, event_id, new_start_time, new_end_time=None):
        ev = self._get_event(event_id)
        start = _parse_datetime(new_start_time, "new_start_time")
        if new_end_time is not None:
            end = _parse_datetime(new_end_time, "new_end_time")
        else:
            old_start = _from_iso(ev.get("start_time"))
            old_end = _from_iso(ev.get("end_time"))
            dur = (old_end - old_start) if old_start and old_end else _dt.timedelta(hours=1)
            end = start + dur
        if end <= start:
            raise ToolError("The new end time must be after the new start time.")
        ev["start_time"] = _iso(start)
        ev["end_time"] = _iso(end)
        body = (f"The event has been rescheduled. It will start on {start.date().isoformat()} at "
                f"{start.time().isoformat()} and end on {end.date().isoformat()} at {end.time().isoformat()}.")
        self._send(list(ev.get("participants", [])), f"Rescheduled: '{ev.get('title', '')}'", body, [copy.deepcopy(ev)])
        return copy.deepcopy(ev)

    def _t_add_calendar_event_participants(self, event_id, participants):
        ev = self._get_event(event_id)
        if not participants:
            raise ToolError("The list of participants to add is empty.")
        if any(not p.strip() for p in participants):
            raise ToolError("Participants must be non-empty email addresses.")
        current = ev.setdefault("participants", [])
        present = {str(p).strip().lower() for p in current}
        added: list[str] = []
        for p in participants:
            key = p.strip().lower()
            if key in present:
                continue
            present.add(key)
            current.append(p)  # stored as given (raw string)
            added.append(p)
        if added:
            recips = []
            for p in added:
                try:
                    recips.append(_parse_address(p))
                except ToolError:
                    recips.append(p)
            self._send(recips, f"Invitation: {ev.get('title', '')}", ev.get("description", "") or "",
                       [copy.deepcopy(ev)])
        return copy.deepcopy(ev)

    # ------------------------------------------------------------------ drive tools
    def _t_append_to_file(self, file_id, content):
        f = self._get_file(file_id)
        f["content"] = str(f.get("content", "")) + content
        f["size"] = len(f["content"])
        f["last_modified"] = self._now()
        return copy.deepcopy(f)

    def _t_search_files_by_filename(self, filename):
        q = filename.strip().lower()
        res = [copy.deepcopy(f) for f in sorted(self._files.values(), key=lambda f: _num_key(f.get("id_")))
               if q in str(f.get("filename", "")).lower()]
        if not res:
            raise ToolError(f"No files found with filename matching '{filename}'. Try a different query.")
        return res

    def _t_create_file(self, filename, content):
        if not filename.strip():
            raise ToolError("The filename must not be empty.")
        fid = self._next_file_id()
        f = {
            "content": content,
            "filename": filename,
            "id_": fid,
            "last_modified": self._now(),
            "owner": self._drive_account,
            "shared_with": {},
            "size": len(content),
        }
        self._files[fid] = f
        self._new_file_names[fid] = filename
        return copy.deepcopy(f)

    def _t_delete_file(self, file_id):
        key = file_id.strip()
        if key not in self._files:
            matches = [k for k, f in self._files.items() if str(f.get("filename", "")).strip() == key]
            if len(matches) == 1:
                key = matches[0]
            elif len(matches) > 1:
                raise ToolError(f"Several files are named '{file_id}'; pass the file ID instead.")
            else:
                raise ToolError(f"File with ID '{file_id}' not found.")
        return copy.deepcopy(self._files.pop(key))

    def _t_get_file_by_id(self, file_id):
        return copy.deepcopy(self._get_file(file_id))

    def _t_list_files(self):
        return [copy.deepcopy(f) for f in sorted(self._files.values(), key=lambda f: _num_key(f.get("id_")))]

    def _t_share_file(self, file_id, email, permission):
        f = self._get_file(file_id)
        if not email.strip():
            raise ToolError("The email to share with must not be empty.")
        f.setdefault("shared_with", {})[email] = permission  # stored as given (raw string)
        return copy.deepcopy(f)

    def _t_search_files(self, query):
        q = query.strip().lower()
        res = [copy.deepcopy(f) for f in sorted(self._files.values(), key=lambda f: _num_key(f.get("id_")))
               if q in str(f.get("content", "")).lower()]
        if not res:
            raise ToolError(f"No files found with the given query ('{query}'). Try a different search term.")
        return res


TOOL_NAMES = list(TOOL_SCHEMAS)
