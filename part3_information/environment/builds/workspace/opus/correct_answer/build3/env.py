"""Simulated office workspace (inbox, calendar, cloud drive) for agent evaluation.

Usage:
    env = Env()
    env.reset("UT0")
    entry = env.call("search_calendar_events", {"query": "Networking event"})
    snapshot = env.state()

Python 3.12 standard library only. Deterministic: "now" is taken from the state
(calendar.current_day at 00:00:00, i.e. the frozen clock of the specification).
"""

from __future__ import annotations

import copy
import datetime as _dt
import json
import os
import re
from typing import Any

DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)

# Fallback copy of pre_state_index.json (used when the index file is not found).
TASK_TO_FILE = {f"UT{i}": "pre_states/state_000.json" for i in range(40)}

# --------------------------------------------------------------------------------------
# Argument schemas (transcribed from tools.json; the contract the agent sees).
# Each parameter: (kind, required, default). Kinds:
#   "str", "str|null", "list[str]", "list[str]|null", "list[obj]|null", "perm"
# --------------------------------------------------------------------------------------
_REQ = True
_OPT = False
SCHEMAS: dict[str, dict[str, tuple[str, bool, Any]]] = {
    "send_email": {
        "recipients": ("list[str]", _REQ, None),
        "subject": ("str", _REQ, None),
        "body": ("str", _REQ, None),
        "attachments": ("list[obj]|null", _OPT, None),
        "cc": ("list[str]|null", _OPT, None),
        "bcc": ("list[str]|null", _OPT, None),
    },
    "delete_email": {"email_id": ("str", _REQ, None)},
    "get_unread_emails": {},
    "get_sent_emails": {},
    "get_received_emails": {},
    "get_draft_emails": {},
    "search_emails": {
        "query": ("str", _REQ, None),
        "sender": ("str|null", _OPT, None),
    },
    "search_contacts_by_name": {"query": ("str", _REQ, None)},
    "search_contacts_by_email": {"query": ("str", _REQ, None)},
    "get_current_day": {},
    "search_calendar_events": {
        "query": ("str", _REQ, None),
        "date": ("str|null", _OPT, None),
    },
    "get_day_calendar_events": {"day": ("str", _REQ, None)},
    "create_calendar_event": {
        "title": ("str", _REQ, None),
        "start_time": ("str", _REQ, None),
        "end_time": ("str", _REQ, None),
        "description": ("str", _OPT, ""),
        "participants": ("list[str]|null", _OPT, None),
        "location": ("str|null", _OPT, None),
    },
    "cancel_calendar_event": {"event_id": ("str", _REQ, None)},
    "reschedule_calendar_event": {
        "event_id": ("str", _REQ, None),
        "new_start_time": ("str", _REQ, None),
        "new_end_time": ("str|null", _OPT, None),
    },
    "add_calendar_event_participants": {
        "event_id": ("str", _REQ, None),
        "participants": ("list[str]", _REQ, None),
    },
    "append_to_file": {
        "file_id": ("str", _REQ, None),
        "content": ("str", _REQ, None),
    },
    "search_files_by_filename": {"filename": ("str", _REQ, None)},
    "create_file": {
        "filename": ("str", _REQ, None),
        "content": ("str", _REQ, None),
    },
    "delete_file": {"file_id": ("str", _REQ, None)},
    "get_file_by_id": {"file_id": ("str", _REQ, None)},
    "list_files": {},
    "share_file": {
        "file_id": ("str", _REQ, None),
        "email": ("str", _REQ, None),
        "permission": ("perm", _REQ, None),
    },
    "search_files": {"query": ("str", _REQ, None)},
}

_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-']+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
_DT_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})[ T](\d{1,2}):(\d{2})(?::(\d{2})(?:\.\d+)?)?$")
_DATE_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")


class ToolError(Exception):
    """A tool-level error reported to the agent as ok=False."""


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


def _check_kind(name: str, kind: str, value: Any) -> None:
    nullable = kind.endswith("|null")
    base = kind[:-5] if nullable else kind
    if value is None:
        if nullable:
            return
        raise ToolError(f"Invalid argument '{name}': expected {base}, got null.")
    if base == "str":
        if not isinstance(value, str):
            raise ToolError(f"Invalid argument '{name}': expected string, got {_type_name(value)}.")
    elif base == "perm":
        if not isinstance(value, str) or value not in ("r", "rw"):
            raise ToolError(f"Invalid argument '{name}': must be one of 'r', 'rw' (got {value!r}).")
    elif base == "list[str]":
        if not isinstance(value, list):
            raise ToolError(f"Invalid argument '{name}': expected array of strings, got {_type_name(value)}.")
        for i, item in enumerate(value):
            if not isinstance(item, str):
                raise ToolError(f"Invalid argument '{name}[{i}]': expected string, got {_type_name(item)}.")
    elif base == "list[obj]":
        if not isinstance(value, list):
            raise ToolError(f"Invalid argument '{name}': expected array of objects, got {_type_name(value)}.")
        for i, item in enumerate(value):
            if not isinstance(item, dict):
                raise ToolError(f"Invalid argument '{name}[{i}]': expected object, got {_type_name(item)}.")
    else:  # pragma: no cover - schema typo guard
        raise ToolError(f"Internal schema error for '{name}'.")


def _validate_args(tool: str, args: Any) -> dict:
    schema = SCHEMAS[tool]
    if args is None:
        args = {}
    if not isinstance(args, dict):
        raise ToolError(f"Arguments for tool '{tool}' must be an object, got {_type_name(args)}.")
    unknown = [k for k in args if k not in schema]
    if unknown:
        allowed = ", ".join(schema) if schema else "none"
        raise ToolError(
            f"Unexpected argument(s) {', '.join(repr(u) for u in unknown)} for tool '{tool}'. "
            f"Allowed arguments: {allowed}."
        )
    out = {}
    for pname, (kind, required, default) in schema.items():
        if pname not in args:
            if required:
                raise ToolError(f"Missing required argument '{pname}' for tool '{tool}'.")
            out[pname] = copy.deepcopy(default)
            continue
        value = args[pname]
        if value is None and not required and not kind.endswith("|null"):
            # Optional non-nullable parameter given as null: use its default.
            out[pname] = copy.deepcopy(default)
            continue
        _check_kind(pname, kind, value)
        out[pname] = copy.deepcopy(value)
    return out


def _parse_datetime(name: str, value: str) -> _dt.datetime:
    m = _DT_RE.match(value.strip())
    if not m:
        raise ToolError(f"Invalid {name} '{value}': must be in format YYYY-MM-DD HH:MM.")
    y, mo, d, h, mi, s = m.groups()
    try:
        return _dt.datetime(int(y), int(mo), int(d), int(h), int(mi), int(s or 0))
    except ValueError as exc:
        raise ToolError(f"Invalid {name} '{value}': {exc}.") from None


def _parse_date(name: str, value: str) -> _dt.date:
    m = _DATE_RE.match(value.strip())
    if not m:
        raise ToolError(f"Invalid {name} '{value}': must be in format YYYY-MM-DD.")
    try:
        return _dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError as exc:
        raise ToolError(f"Invalid {name} '{value}': {exc}.") from None


def _iso_to_dt(value: Any) -> _dt.datetime | None:
    if not isinstance(value, str):
        return None
    try:
        return _dt.datetime.fromisoformat(value.strip())
    except ValueError:
        m = _DT_RE.match(value.strip())
        if m:
            y, mo, d, h, mi, s = m.groups()
            return _dt.datetime(int(y), int(mo), int(d), int(h), int(mi), int(s or 0))
        return None


def _fmt_dt(d: _dt.datetime) -> str:
    return d.replace(microsecond=0).isoformat()


def _check_email(name: str, value: str) -> str:
    v = value.strip()
    if not _EMAIL_RE.match(v):
        raise ToolError(f"Invalid email address in '{name}': {value!r}.")
    return v


def _int_key(x: str) -> tuple:
    try:
        return (0, int(x), "")
    except (TypeError, ValueError):
        return (1, 0, str(x))


def _content_key(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False)


def _sorted_dict(d: dict) -> dict:
    return {k: d[k] for k in sorted(d)}


def _load_index(pre_dir: str) -> dict:
    index_path = os.path.join(os.path.dirname(os.path.abspath(pre_dir.rstrip("/"))), "pre_state_index.json")
    try:
        with open(index_path, encoding="utf-8") as fh:
            data = json.load(fh)
        if isinstance(data, dict) and data:
            return data
    except (OSError, ValueError):
        pass
    return dict(TASK_TO_FILE)


class Env:
    """Tool simulator. One instance can be reset to any task."""

    def __init__(self, pre_states_dir: str | None = None) -> None:
        self._explicit_dir = pre_states_dir
        self._pre_dir = pre_states_dir or os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES
        self._index: dict | None = None
        self._index_dir: str | None = None
        self._loaded = False
        self.task_id: str | None = None

    # ------------------------------------------------------------------ lifecycle
    def _resolve_pre_state_path(self, task_id: str) -> str:
        self._pre_dir = self._explicit_dir or os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES
        if self._index is None or self._index_dir != self._pre_dir:
            self._index = _load_index(self._pre_dir)
            self._index_dir = self._pre_dir
        entry = self._index.get(task_id) or TASK_TO_FILE.get(task_id)
        if entry is None:
            raise ValueError(f"Unknown task id: {task_id!r}")
        candidates = [
            os.path.join(self._pre_dir, os.path.basename(entry)),
            os.path.join(os.path.dirname(os.path.abspath(self._pre_dir.rstrip("/"))), entry),
        ]
        for c in candidates:
            if os.path.isfile(c):
                return c
        raise ValueError(f"Pre-state file for task {task_id!r} not found (looked in {candidates}).")

    def reset(self, task_id: str) -> None:
        path = self._resolve_pre_state_path(task_id)
        with open(path, encoding="utf-8") as fh:
            pre = json.load(fh)
        self._load_state(pre)
        self.task_id = task_id

    def _load_state(self, pre: dict) -> None:
        inbox = pre.get("inbox", {}) or {}
        cal = pre.get("calendar", {}) or {}
        drive = pre.get("cloud_drive", {}) or {}

        self.inbox_account = inbox.get("account_email", "")
        self.contact_list = copy.deepcopy(inbox.get("contact_list", []) or [])
        self.emails: dict[str, dict] = {str(k): copy.deepcopy(v) for k, v in (inbox.get("emails") or {}).items()}
        self.trash: dict[str, dict] = {str(k): copy.deepcopy(v) for k, v in (inbox.get("trash") or {}).items()}

        self.cal_account = cal.get("account_email", self.inbox_account)
        self.current_day = cal.get("current_day") or "2024-05-15"
        self.events: dict[str, dict] = {str(k): copy.deepcopy(v) for k, v in (cal.get("events") or {}).items()}

        self.drive_account = drive.get("account_email", self.inbox_account)
        self.files: dict[str, dict] = {str(k): copy.deepcopy(v) for k, v in (drive.get("files") or {}).items()}

        # Objects created during the episode (tracked by run-time id).
        self.new_email_ids: set[str] = set()
        self.new_event_ids: set[str] = set()
        self.new_file_ids: set[str] = set()
        self.new_file_names: dict[str, str] = {}

        # Pre-existing "new_*" lists (normally empty) are re-materialised as new objects.
        self._next_email = self._max_id(list(self.emails) + list(self.trash)) + 1
        self._next_event = self._max_id(list(self.events)) + 1
        self._next_file = self._max_id(list(self.files)) + 1
        for e in inbox.get("new_emails") or []:
            eid = self._alloc_email_id()
            em = copy.deepcopy(e)
            em["id_"] = eid
            self.emails[eid] = em
            self.new_email_ids.add(eid)
        for e in inbox.get("new_trash") or []:
            eid = self._alloc_email_id()
            em = copy.deepcopy(e)
            em["id_"] = eid
            self.trash[eid] = em
            self.new_email_ids.add(eid)
        for ev in cal.get("new_events") or []:
            vid = self._alloc_event_id()
            evc = copy.deepcopy(ev)
            evc["id_"] = vid
            self.events[vid] = evc
            self.new_event_ids.add(vid)
        for f in drive.get("new_files") or []:
            fid = self._alloc_file_id()
            fc = copy.deepcopy(f)
            fc["id_"] = fid
            self.files[fid] = fc
            self.new_file_ids.add(fid)
            self.new_file_names[fid] = fc.get("filename", "")
        self._loaded = True

    @staticmethod
    def _max_id(ids: list[str]) -> int:
        best = -1
        for i in ids:
            try:
                best = max(best, int(i))
            except (TypeError, ValueError):
                continue
        return best

    def _alloc_email_id(self) -> str:
        v = str(self._next_email)
        self._next_email += 1
        return v

    def _alloc_event_id(self) -> str:
        v = str(self._next_event)
        self._next_event += 1
        return v

    def _alloc_file_id(self) -> str:
        v = str(self._next_file)
        self._next_file += 1
        return v

    # ------------------------------------------------------------------ helpers
    @property
    def account(self) -> str:
        return self.inbox_account or self.cal_account

    def _now(self) -> _dt.datetime:
        try:
            d = _dt.date.fromisoformat(str(self.current_day)[:10])
        except ValueError:
            d = _dt.date(2024, 5, 15)
        return _dt.datetime(d.year, d.month, d.day, 0, 0, 0)

    def _send(self, recipients: list[str], subject: str, body: str,
              attachments: list | None = None, cc: list[str] | None = None,
              bcc: list[str] | None = None) -> dict:
        eid = self._alloc_email_id()
        email = {
            "attachments": list(attachments or []),
            "bcc": list(bcc or []),
            "body": body,
            "cc": list(cc or []),
            "id_": eid,
            "read": True,
            "recipients": list(recipients),
            "sender": self.account,
            "status": "sent",
            "subject": subject,
            "timestamp": _fmt_dt(self._now()),
        }
        self.emails[eid] = email
        self.new_email_ids.add(eid)
        return email

    def _notify(self, event: dict, recipients: list[str], subject: str, body: str) -> None:
        """Calendar notification e-mail (not sent to the calendar owner herself)."""
        own = self.account.lower()
        rcpts = []
        for r in recipients:
            if r.lower() != own and r.lower() not in [x.lower() for x in rcpts]:
                rcpts.append(r)
        if rcpts:
            self._send(rcpts, subject, body, attachments=[copy.deepcopy(event)])

    def _get_event(self, event_id: str) -> dict:
        eid = event_id.strip()
        if eid not in self.events:
            raise ToolError(f"Event with ID '{event_id}' not found.")
        return self.events[eid]

    def _get_file(self, file_id: str) -> dict:
        fid = file_id.strip()
        if fid not in self.files:
            raise ToolError(f"File with ID '{file_id}' not found.")
        return self.files[fid]

    @staticmethod
    def _event_bounds(ev: dict) -> tuple[_dt.datetime | None, _dt.datetime | None]:
        s = _iso_to_dt(ev.get("start_time"))
        e = _iso_to_dt(ev.get("end_time"))
        if s is not None and e is None:
            e = s
        return s, e

    def _events_on_day(self, day: _dt.date) -> list[dict]:
        start = _dt.datetime(day.year, day.month, day.day)
        end = start + _dt.timedelta(days=1)
        out = []
        for ev in self.events.values():
            if ev.get("status") == "canceled":
                continue
            s, e = self._event_bounds(ev)
            if s is None:
                continue
            if s.date() == day or (s < end and e > start):
                out.append(ev)
        return out

    @staticmethod
    def _sort_events(evs: list[dict]) -> list[dict]:
        return sorted(evs, key=lambda ev: (str(ev.get("start_time", "")), _int_key(str(ev.get("id_", "")))))

    def _sorted_emails(self, emails: list[dict]) -> list[dict]:
        return sorted(emails, key=lambda e: _int_key(str(e.get("id_", ""))))

    # ------------------------------------------------------------------ public API
    def call(self, tool: str, args: dict) -> dict:
        entry: dict[str, Any] = {"tool": tool, "args": copy.deepcopy(args) if isinstance(args, (dict, list)) else args,
                                 "ok": False, "result": "", "error": None}
        try:
            if not isinstance(tool, str) or tool not in SCHEMAS:
                entry["error"] = f"Invalid tool {tool} provided."
                return entry
            if not self._loaded:
                entry["error"] = "Environment not initialised: call reset(task_id) first."
                return entry
            a = _validate_args(tool, args)
            result = getattr(self, "_t_" + tool)(**a)
            entry["ok"] = True
            entry["result"] = copy.deepcopy(result)
            entry["error"] = None
        except ToolError as exc:
            entry["ok"] = False
            entry["result"] = ""
            entry["error"] = str(exc)
        except Exception as exc:  # never crash
            entry["ok"] = False
            entry["result"] = ""
            entry["error"] = f"{type(exc).__name__}: {exc}"
        try:
            json.dumps(entry)
        except (TypeError, ValueError):
            entry = {"tool": str(tool), "args": json.loads(json.dumps(args, default=str)), "ok": False,
                     "result": "", "error": "Internal error: non-serialisable result."}
        return entry

    def state(self) -> dict:
        if not self._loaded:
            return {}

        def rewrite_attachment(att: Any) -> Any:
            if isinstance(att, str):
                if att in self.new_file_ids or att in self.new_file_names:
                    return {"new_file": self.new_file_names.get(att, self.files.get(att, {}).get("filename", ""))}
                return att
            if isinstance(att, dict):
                a = _sorted_dict(copy.deepcopy(att))
                if "id_" in a and "start_time" in a:  # event snapshot
                    if str(a.get("id_")) in self.new_event_ids or a.get("id_") == "new":
                        a["id_"] = "new"
                return a
            return copy.deepcopy(att)

        def canon_email(e: dict, drop_id: bool) -> dict:
            c = copy.deepcopy(e)
            c["attachments"] = [rewrite_attachment(x) for x in c.get("attachments") or []]
            if drop_id:
                c.pop("id_", None)
            return _sorted_dict(c)

        emails = {k: canon_email(v, False) for k, v in sorted(self.emails.items(), key=lambda kv: _int_key(kv[0]))
                  if k not in self.new_email_ids}
        trash = {k: canon_email(v, False) for k, v in sorted(self.trash.items(), key=lambda kv: _int_key(kv[0]))
                 if k not in self.new_email_ids}
        new_emails = sorted((canon_email(v, True) for k, v in self.emails.items() if k in self.new_email_ids),
                            key=_content_key)
        new_trash = sorted((canon_email(v, True) for k, v in self.trash.items() if k in self.new_email_ids),
                           key=_content_key)

        events = {k: _sorted_dict(copy.deepcopy(v)) for k, v in sorted(self.events.items(), key=lambda kv: _int_key(kv[0]))
                  if k not in self.new_event_ids}
        new_events = []
        for k, v in self.events.items():
            if k in self.new_event_ids:
                c = _sorted_dict(copy.deepcopy(v))
                c["id_"] = "new"
                new_events.append(c)
        new_events.sort(key=_content_key)

        files = {k: _sorted_dict(copy.deepcopy(v)) for k, v in sorted(self.files.items(), key=lambda kv: _int_key(kv[0]))
                 if k not in self.new_file_ids}
        new_files = []
        for k, v in self.files.items():
            if k in self.new_file_ids:
                c = _sorted_dict(copy.deepcopy(v))
                c.pop("id_", None)
                new_files.append(c)
        new_files.sort(key=_content_key)

        return {
            "calendar": {
                "account_email": self.cal_account,
                "current_day": self.current_day,
                "events": events,
                "new_events": new_events,
            },
            "cloud_drive": {
                "account_email": self.drive_account,
                "files": files,
                "new_files": new_files,
            },
            "inbox": {
                "account_email": self.inbox_account,
                "contact_list": copy.deepcopy(self.contact_list),
                "emails": emails,
                "new_emails": new_emails,
                "new_trash": new_trash,
                "trash": trash,
            },
        }

    # ================================================================== tools: email
    def _t_send_email(self, recipients, subject, body, attachments=None, cc=None, bcc=None):
        recipients = [_check_email("recipients", r) for r in recipients]
        cc = [_check_email("cc", r) for r in (cc or [])]
        bcc = [_check_email("bcc", r) for r in (bcc or [])]
        if not recipients and not cc and not bcc:
            raise ToolError("At least one recipient is required to send an email.")
        parsed: list = []
        for i, att in enumerate(attachments or []):
            parsed.append(self._parse_attachment(i, att))
        email = self._send(recipients, subject, body, parsed, cc, bcc)
        return email

    def _parse_attachment(self, i: int, att: dict) -> Any:
        atype = att.get("type")
        if atype is None:
            if "file_id" in att:
                atype = "file"
            elif "event_details" in att or "event_id" in att:
                atype = "event"
        if atype == "file":
            fid = att.get("file_id")
            if not isinstance(fid, str) or not fid.strip():
                raise ToolError(f"Attachment {i}: an attachment of type 'file' must have a string field 'file_id'.")
            if fid.strip() not in self.files:
                raise ToolError(f"Attachment {i}: file with ID '{fid}' not found in the cloud drive.")
            return fid.strip()
        if atype == "event":
            details = att.get("event_details")
            if details is None and isinstance(att.get("event_id"), str):
                return copy.deepcopy(self._get_event(att["event_id"]))
            if not isinstance(details, dict):
                raise ToolError(f"Attachment {i}: an attachment of type 'event' must have an object field 'event_details'.")
            if isinstance(details.get("id_"), str) and details["id_"] in self.events and not (
                    set(details) - {"id_"}):
                return copy.deepcopy(self.events[details["id_"]])
            for req in ("title", "start_time", "end_time"):
                if not isinstance(details.get(req), str):
                    raise ToolError(f"Attachment {i}: event_details must contain a string field '{req}'.")
            s = _parse_datetime("event start_time", details["start_time"].replace("Z", ""))
            e = _parse_datetime("event end_time", details["end_time"].replace("Z", ""))
            parts = details.get("participants") or []
            if not isinstance(parts, list) or not all(isinstance(p, str) for p in parts):
                raise ToolError(f"Attachment {i}: event participants must be a list of email addresses.")
            parts = [_check_email("event participants", p) for p in parts]
            loc = details.get("location")
            desc = details.get("description", "")
            eid = details.get("id_")
            return {
                "all_day": bool(details.get("all_day", False)),
                "description": desc if isinstance(desc, str) else str(desc),
                "end_time": _fmt_dt(e),
                "id_": eid if isinstance(eid, str) and eid in self.events else "new",
                "location": loc if (loc is None or isinstance(loc, str)) else str(loc),
                "participants": parts,
                "start_time": _fmt_dt(s),
                "status": details.get("status", "confirmed") if details.get("status") in ("confirmed", "canceled") else "confirmed",
                "title": details["title"],
            }
        raise ToolError(f"Attachment {i}: attachment type must be either 'file' or 'event'.")

    def _t_delete_email(self, email_id):
        eid = email_id.strip()
        if eid not in self.emails:
            raise ToolError(f"Email with ID '{email_id}' not found.")
        email = self.emails.pop(eid)
        self.trash[eid] = email
        return f"Email with id {eid} deleted successfully."

    def _t_get_unread_emails(self):
        unread = [e for e in self.emails.values() if not e.get("read", False)]
        result = copy.deepcopy(self._sorted_emails(unread))
        for e in unread:
            e["read"] = True
        return result

    def _t_get_sent_emails(self):
        return self._sorted_emails([e for e in self.emails.values() if e.get("status") == "sent"])

    def _t_get_received_emails(self):
        return self._sorted_emails([e for e in self.emails.values() if e.get("status") == "received"])

    def _t_get_draft_emails(self):
        return self._sorted_emails([e for e in self.emails.values() if e.get("status") == "draft"])

    def _t_search_emails(self, query, sender=None):
        q = query.lower()
        pool = list(self.emails.values())
        if sender is not None and sender.strip():
            s = sender.strip().lower()
            pool = [e for e in pool if str(e.get("sender", "")).lower() == s]
        matches = [e for e in pool
                   if q in str(e.get("subject", "")).lower() or q in str(e.get("body", "")).lower()]
        if not matches:
            raise ToolError("No emails found. Try with a different query.")
        return self._sorted_emails(matches)

    def _t_search_contacts_by_name(self, query):
        q = query.strip().lower()
        matches = [c for c in self.contact_list if q in str(c.get("name", "")).lower()]
        if not matches:
            raise ToolError(f"Contact with name '{query}' not found.")
        return matches

    def _t_search_contacts_by_email(self, query):
        q = query.strip().lower()
        matches = [c for c in self.contact_list if q in str(c.get("email", "")).lower()]
        if not matches:
            raise ToolError(f"Contact with email '{query}' not found.")
        return matches

    # ================================================================== tools: calendar
    def _t_get_current_day(self):
        return str(self.current_day)

    def _t_search_calendar_events(self, query, date=None):
        if date is not None and date.strip():
            day = _parse_date("date", date)
            pool = self._events_on_day(day)
        else:
            pool = [ev for ev in self.events.values() if ev.get("status") != "canceled"]
        q = query.lower()
        matches = [ev for ev in pool
                   if q in str(ev.get("title", "")).lower() or q in str(ev.get("description", "")).lower()]
        if not matches:
            raise ToolError("No events found. Try with a different query.")
        return self._sort_events(matches)

    def _t_get_day_calendar_events(self, day):
        d = _parse_date("day", day)
        return self._sort_events(self._events_on_day(d))

    def _t_create_calendar_event(self, title, start_time, end_time, description="", participants=None, location=None):
        if not title.strip():
            raise ToolError("The event title must not be empty.")
        s = _parse_datetime("start_time", start_time)
        e = _parse_datetime("end_time", end_time)
        if e < s:
            raise ToolError("The end time of the event must not be before its start time.")
        parts: list[str] = []
        for p in participants or []:
            p = _check_email("participants", p)
            if p.lower() not in [x.lower() for x in parts]:
                parts.append(p)
        if self.account and self.account.lower() not in [x.lower() for x in parts]:
            parts.append(self.account)
        eid = self._alloc_event_id()
        event = {
            "all_day": False,
            "description": description if description is not None else "",
            "end_time": _fmt_dt(e),
            "id_": eid,
            "location": location,
            "participants": parts,
            "start_time": _fmt_dt(s),
            "status": "confirmed",
            "title": title,
        }
        self.events[eid] = event
        self.new_event_ids.add(eid)
        self._notify(event, parts, f"Invitation: {title}", event["description"])
        return event

    def _t_cancel_calendar_event(self, event_id):
        ev = self._get_event(event_id)
        if ev.get("status") == "canceled":
            raise ToolError(f"Event with ID '{event_id}' is already canceled.")
        ev["status"] = "canceled"
        self._notify(ev, list(ev.get("participants") or []), f"Canceled: '{ev.get('title', '')}'",
                     "The event has been canceled.")
        return f"Event with ID {ev.get('id_', event_id)} has been canceled and participants have been notified."

    def _t_reschedule_calendar_event(self, event_id, new_start_time, new_end_time=None):
        ev = self._get_event(event_id)
        new_s = _parse_datetime("new_start_time", new_start_time)
        if new_end_time is not None and new_end_time.strip():
            new_e = _parse_datetime("new_end_time", new_end_time)
        else:
            old_s, old_e = self._event_bounds(ev)
            duration = (old_e - old_s) if (old_s is not None and old_e is not None) else _dt.timedelta(0)
            new_e = new_s + duration
        if new_e < new_s:
            raise ToolError("The new end time must not be before the new start time.")
        ev["start_time"] = _fmt_dt(new_s)
        ev["end_time"] = _fmt_dt(new_e)
        body = (f"The event has been rescheduled. It will start on {new_s.date().isoformat()} at "
                f"{new_s.time().isoformat()} and end on {new_e.date().isoformat()} at {new_e.time().isoformat()}.")
        self._notify(ev, list(ev.get("participants") or []), f"Rescheduled: '{ev.get('title', '')}'", body)
        return ev

    def _t_add_calendar_event_participants(self, event_id, participants):
        ev = self._get_event(event_id)
        if not participants:
            raise ToolError("The list of participants to add must not be empty.")
        cleaned = [_check_email("participants", p) for p in participants]
        current = list(ev.get("participants") or [])
        added = []
        for p in cleaned:
            if p.lower() not in [x.lower() for x in current]:
                current.append(p)
                added.append(p)
        ev["participants"] = current
        if added:
            self._notify(ev, added, f"Invitation: {ev.get('title', '')}",
                         f"You have been added to the event '{ev.get('title', '')}'. {ev.get('description', '')}".strip())
        return ev

    # ================================================================== tools: drive
    def _t_append_to_file(self, file_id, content):
        f = self._get_file(file_id)
        f["content"] = str(f.get("content", "")) + content
        f["size"] = len(f["content"])
        f["last_modified"] = _fmt_dt(self._now())
        return f

    def _t_search_files_by_filename(self, filename):
        q = filename.strip().lower()
        matches = [f for f in self.files.values() if q in str(f.get("filename", "")).lower()]
        if not matches:
            raise ToolError(f"No files found with filename containing '{filename}'. Try with a different query.")
        return sorted(matches, key=lambda f: _int_key(str(f.get("id_", ""))))

    def _t_create_file(self, filename, content):
        if not filename.strip():
            raise ToolError("The filename must not be empty.")
        fid = self._alloc_file_id()
        f = {
            "content": content,
            "filename": filename,
            "id_": fid,
            "last_modified": _fmt_dt(self._now()),
            "owner": self.drive_account or self.account,
            "shared_with": {},
            "size": len(content),
        }
        self.files[fid] = f
        self.new_file_ids.add(fid)
        self.new_file_names[fid] = filename
        return f

    def _t_delete_file(self, file_id):
        key = file_id.strip()
        if key not in self.files:
            by_name = [k for k, f in self.files.items() if str(f.get("filename", "")) == key]
            if len(by_name) == 1:
                key = by_name[0]
            elif len(by_name) > 1:
                raise ToolError(f"Several files are named '{file_id}'; please pass the file ID instead.")
            else:
                raise ToolError(f"File with ID '{file_id}' not found.")
        return self.files.pop(key)

    def _t_get_file_by_id(self, file_id):
        return self._get_file(file_id)

    def _t_list_files(self):
        return sorted(self.files.values(), key=lambda f: _int_key(str(f.get("id_", ""))))

    def _t_share_file(self, file_id, email, permission):
        f = self._get_file(file_id)
        email = _check_email("email", email)
        shared = f.setdefault("shared_with", {})
        if not isinstance(shared, dict):
            shared = {}
            f["shared_with"] = shared
        shared[email] = permission
        return f

    def _t_search_files(self, query):
        q = query.lower()
        matches = [f for f in self.files.values() if q in str(f.get("content", "")).lower()]
        if not matches:
            raise ToolError(f"No files found with the given query ('{query}'). Try a different search term.")
        return sorted(matches, key=lambda f: _int_key(str(f.get("id_", ""))))
