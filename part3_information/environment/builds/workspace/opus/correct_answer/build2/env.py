"""Simulated office workspace (inbox, calendar, cloud drive) for agent evaluation.

Usage:
    env = Env()
    env.reset("UT0")
    out = env.call("search_calendar_events", {"query": "Networking event", "date": "2024-05-26"})
    snapshot = env.state()

Python 3.12 standard library only; deterministic (the clock is frozen at the start of the
calendar's `current_day`, i.e. 2024-05-15 00:00:00 for every task of this spec).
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

# task id -> pre-state file (copied from pre_state_index.json; the index next to the
# pre-state directory is preferred when it exists).
TASK_INDEX = {f"UT{i}": "pre_states/state_000.json" for i in range(40)}

FALLBACK_NOW = "2024-05-15T00:00:00"  # FROZEN_NOW of the spec's environment note

# --------------------------------------------------------------------------------------
# Argument schemas (copied from tools.json; the contract the agent sees)
# --------------------------------------------------------------------------------------
_STR = {"type": "string"}
_STR_LIST = {"type": "array", "items": {"type": "string"}}
_NULLABLE_STR = {"anyOf": [{"type": "string"}, {"type": "null"}], "default": None}
_NULLABLE_STR_LIST = {"anyOf": [_STR_LIST, {"type": "null"}], "default": None}
_NULLABLE_OBJ_LIST = {
    "anyOf": [{"type": "array", "items": {"type": "object"}}, {"type": "null"}],
    "default": None,
}

TOOL_SCHEMAS: dict[str, dict] = {
    "send_email": {
        "properties": {
            "recipients": _STR_LIST,
            "subject": _STR,
            "body": _STR,
            "attachments": _NULLABLE_OBJ_LIST,
            "cc": _NULLABLE_STR_LIST,
            "bcc": _NULLABLE_STR_LIST,
        },
        "required": ["recipients", "subject", "body"],
    },
    "delete_email": {"properties": {"email_id": _STR}, "required": ["email_id"]},
    "get_unread_emails": {"properties": {}, "required": []},
    "get_sent_emails": {"properties": {}, "required": []},
    "get_received_emails": {"properties": {}, "required": []},
    "get_draft_emails": {"properties": {}, "required": []},
    "search_emails": {
        "properties": {"query": _STR, "sender": _NULLABLE_STR},
        "required": ["query"],
    },
    "search_contacts_by_name": {"properties": {"query": _STR}, "required": ["query"]},
    "search_contacts_by_email": {"properties": {"query": _STR}, "required": ["query"]},
    "get_current_day": {"properties": {}, "required": []},
    "search_calendar_events": {
        "properties": {"query": _STR, "date": _NULLABLE_STR},
        "required": ["query"],
    },
    "get_day_calendar_events": {"properties": {"day": _STR}, "required": ["day"]},
    "create_calendar_event": {
        "properties": {
            "title": _STR,
            "start_time": _STR,
            "end_time": _STR,
            "description": {"type": "string", "default": ""},
            "participants": _NULLABLE_STR_LIST,
            "location": _NULLABLE_STR,
        },
        "required": ["title", "start_time", "end_time"],
    },
    "cancel_calendar_event": {"properties": {"event_id": _STR}, "required": ["event_id"]},
    "reschedule_calendar_event": {
        "properties": {
            "event_id": _STR,
            "new_start_time": _STR,
            "new_end_time": _NULLABLE_STR,
        },
        "required": ["event_id", "new_start_time"],
    },
    "add_calendar_event_participants": {
        "properties": {"event_id": _STR, "participants": _STR_LIST},
        "required": ["event_id", "participants"],
    },
    "append_to_file": {
        "properties": {"file_id": _STR, "content": _STR},
        "required": ["file_id", "content"],
    },
    "search_files_by_filename": {"properties": {"filename": _STR}, "required": ["filename"]},
    "create_file": {
        "properties": {"filename": _STR, "content": _STR},
        "required": ["filename", "content"],
    },
    "delete_file": {"properties": {"file_id": _STR}, "required": ["file_id"]},
    "get_file_by_id": {"properties": {"file_id": _STR}, "required": ["file_id"]},
    "list_files": {"properties": {}, "required": []},
    "share_file": {
        "properties": {
            "file_id": _STR,
            "email": _STR,
            "permission": {"type": "string", "enum": ["r", "rw"]},
        },
        "required": ["file_id", "email", "permission"],
    },
    "search_files": {"properties": {"query": _STR}, "required": ["query"]},
}


class ToolError(Exception):
    """An error reported back to the agent (ok=False)."""


_JSON_TYPES = {
    "string": lambda v: isinstance(v, str),
    "array": lambda v: isinstance(v, list),
    "object": lambda v: isinstance(v, dict),
    "null": lambda v: v is None,
    "boolean": lambda v: isinstance(v, bool),
    "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
    "number": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
}


def _type_name(v: Any) -> str:
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "boolean"
    if isinstance(v, str):
        return "string"
    if isinstance(v, (int, float)):
        return "number"
    if isinstance(v, list):
        return "array"
    if isinstance(v, dict):
        return "object"
    return type(v).__name__


def _check(schema: dict, value: Any, path: str) -> str | None:
    """Minimal JSON-schema check. Returns an error message or None."""
    if "anyOf" in schema:
        errs = []
        for sub in schema["anyOf"]:
            e = _check(sub, value, path)
            if e is None:
                return None
            if sub.get("type") == _type_name(value):
                return e  # right container type, wrong content: report the precise problem
            errs.append(e)
        allowed = " or ".join(str(sub.get("type")) for sub in schema["anyOf"])
        return f"`{path}` must be of type {allowed}, got {_type_name(value)}."
    t = schema.get("type")
    if t is not None and not _JSON_TYPES[t](value):
        return f"`{path}` must be of type {t}, got {_type_name(value)}."
    if "enum" in schema and value not in schema["enum"]:
        return f"`{path}` must be one of {schema['enum']}, got {value!r}."
    if t == "array" and "items" in schema:
        for i, item in enumerate(value):
            e = _check(schema["items"], item, f"{path}[{i}]")
            if e is not None:
                return e
    return None


def _validate_args(tool: str, args: Any) -> dict:
    schema = TOOL_SCHEMAS[tool]
    if args is None:
        args = {}
    if not isinstance(args, dict):
        raise ToolError(f"Arguments for `{tool}` must be a JSON object, got {_type_name(args)}.")
    props = schema["properties"]
    unknown = [k for k in args if k not in props]
    if unknown:
        allowed = ", ".join(props) if props else "none"
        raise ToolError(
            f"Unexpected argument(s) for `{tool}`: {', '.join(map(str, unknown))}. Allowed arguments: {allowed}."
        )
    out = {}
    for name, sub in props.items():
        if name in args and args[name] is None and name not in schema["required"]:
            out[name] = copy.deepcopy(sub.get("default"))  # explicit null == "not provided"
        elif name in args:
            err = _check(sub, args[name], name)
            if err is not None:
                raise ToolError(f"Invalid argument for `{tool}`: {err}")
            out[name] = copy.deepcopy(args[name])
        elif name in schema["required"]:
            raise ToolError(f"Missing required argument `{name}` for `{tool}`.")
        else:
            out[name] = copy.deepcopy(sub.get("default"))
    return out


# --------------------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------------------
_EMAIL_RE = re.compile(r"^[^@\s,;<>()]+@[^@\s,;<>()]+\.[^@\s,;<>()]+$")
_DT_FORMATS = ("%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S")


def _parse_dt(value: str, field: str) -> _dt.datetime:
    v = value.strip()
    for fmt in _DT_FORMATS:
        try:
            return _dt.datetime.strptime(v, fmt)
        except ValueError:
            pass
    raise ToolError(f"Invalid `{field}` {value!r}: expected format YYYY-MM-DD HH:MM.")


def _parse_date(value: str, field: str) -> _dt.date:
    try:
        return _dt.datetime.strptime(value.strip(), "%Y-%m-%d").date()
    except ValueError:
        pass
    try:  # tolerate a full date-time; only its date part is used
        return _parse_dt(value, field).date()
    except ToolError:
        raise ToolError(f"Invalid `{field}` {value!r}: expected format YYYY-MM-DD.") from None


def _stored_dt(value: Any) -> _dt.datetime | None:
    if not isinstance(value, str):
        return None
    try:
        return _dt.datetime.fromisoformat(value)
    except ValueError:
        return None


def _iso(d: _dt.datetime) -> str:
    return d.replace(microsecond=0).isoformat()


def _clean_addresses(values: list[str] | None, field: str, allow_empty: bool = True) -> list[str]:
    out: list[str] = []
    seen = set()
    for raw in values or []:
        addr = raw.strip()
        if not _EMAIL_RE.match(addr):
            raise ToolError(f"Invalid email address in `{field}`: {raw!r}.")
        if addr.lower() not in seen:
            seen.add(addr.lower())
            out.append(addr)
    if not out and not allow_empty:
        raise ToolError(f"`{field}` must contain at least one email address.")
    return out


def _id_key(x: str):
    return (0, int(x), "") if str(x).isdigit() else (1, 0, str(x))


def _sort_by_content(items: list[dict]) -> list[dict]:
    return sorted(items, key=lambda o: json.dumps(o, sort_keys=True, ensure_ascii=False))


_EVENT_ORDER = ("id_", "title", "description", "start_time", "end_time", "location", "participants", "all_day", "status")
_EMAIL_ORDER = ("id_", "sender", "recipients", "cc", "bcc", "subject", "body", "status", "read", "timestamp", "attachments")
_FILE_ORDER = ("id_", "filename", "content", "owner", "last_modified", "shared_with", "size")


def _ordered(d: dict, order: tuple) -> dict:
    out = {k: d[k] for k in order if k in d}
    for k, v in d.items():
        if k not in out:
            out[k] = v
    return out


# --------------------------------------------------------------------------------------
# Environment
# --------------------------------------------------------------------------------------
class Env:
    def __init__(self, pre_states_dir: str | None = None):
        self.pre_states_dir = pre_states_dir or os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES
        self.task_id: str | None = None
        self._loaded = False
        self._index = self._load_index()

    # ---------------------------------------------------------------- loading
    def _load_index(self) -> dict:
        idx = dict(TASK_INDEX)
        path = os.path.join(os.path.dirname(os.path.abspath(self.pre_states_dir)), "pre_state_index.json")
        try:
            with open(path, encoding="utf-8") as fh:
                data = json.load(fh)
            if isinstance(data, dict):
                idx.update({str(k): str(v) for k, v in data.items()})
        except (OSError, ValueError):
            pass
        return idx

    def _resolve_pre_state(self, task_id: str) -> str:
        rel = self._index.get(task_id)
        if rel is None:
            raise KeyError(f"Unknown task id {task_id!r}.")
        base = os.path.basename(rel)
        cands = [os.path.join(self.pre_states_dir, base)]
        if rel.startswith("pre_states/"):
            cands.append(os.path.join(os.path.dirname(os.path.abspath(self.pre_states_dir)), rel))
        for c in cands:
            if os.path.isfile(c):
                return c
        return cands[0]

    def reset(self, task_id: str) -> None:
        path = self._resolve_pre_state(task_id)
        with open(path, encoding="utf-8") as fh:
            raw = json.load(fh)
        self.task_id = task_id
        self._load_state(raw)
        self._loaded = True

    def _load_state(self, raw: dict) -> None:
        inbox = raw.get("inbox", {}) or {}
        cal = raw.get("calendar", {}) or {}
        drive = raw.get("cloud_drive", {}) or {}

        self.account_email: str = inbox.get("account_email") or cal.get("account_email") or drive.get("account_email") or ""
        self._inbox_account = inbox.get("account_email", self.account_email)
        self._cal_account = cal.get("account_email", self.account_email)
        self._drive_account = drive.get("account_email", self.account_email)
        self.current_day: str = cal.get("current_day") or FALLBACK_NOW[:10]
        self.now: str = f"{self.current_day}T00:00:00"
        self.contacts: list[dict] = copy.deepcopy(inbox.get("contact_list", []) or [])

        # --- drive (loaded first so that attachments can resolve filenames)
        self.files: dict[str, dict] = {}
        self.orig_file_ids: set[str] = set()
        for fid, f in (drive.get("files", {}) or {}).items():
            f = copy.deepcopy(f)
            f["id_"] = str(fid)
            self.files[str(fid)] = f
            self.orig_file_ids.add(str(fid))
        self._next_file = self._next_id(self.files)
        for f in drive.get("new_files", []) or []:
            f = copy.deepcopy(f)
            fid = str(self._next_file)
            self._next_file += 1
            f["id_"] = fid
            self.files[fid] = f

        # --- calendar
        self.events: dict[str, dict] = {}
        self.orig_event_ids: set[str] = set()
        for eid, e in (cal.get("events", {}) or {}).items():
            e = copy.deepcopy(e)
            e["id_"] = str(eid)
            self.events[str(eid)] = e
            self.orig_event_ids.add(str(eid))
        self._next_event = self._next_id(self.events)
        for e in cal.get("new_events", []) or []:
            e = copy.deepcopy(e)
            eid = str(self._next_event)
            self._next_event += 1
            e["id_"] = eid
            self.events[eid] = e

        # --- inbox
        self.emails: dict[str, dict] = {}
        self.trash: dict[str, dict] = {}
        self.orig_email_ids: set[str] = set()
        for eid, m in (inbox.get("emails", {}) or {}).items():
            self.emails[str(eid)] = self._import_email(m, str(eid))
            self.orig_email_ids.add(str(eid))
        for eid, m in (inbox.get("trash", {}) or {}).items():
            self.trash[str(eid)] = self._import_email(m, str(eid))
            self.orig_email_ids.add(str(eid))
        self._next_email = max(self._next_id(self.emails), self._next_id(self.trash))
        for m in inbox.get("new_emails", []) or []:
            eid = str(self._next_email)
            self._next_email += 1
            self.emails[eid] = self._import_email(m, eid)
        for m in inbox.get("new_trash", []) or []:
            eid = str(self._next_email)
            self._next_email += 1
            self.trash[eid] = self._import_email(m, eid)

    @staticmethod
    def _next_id(d: dict) -> int:
        nums = [int(k) for k in d if str(k).isdigit()]
        return (max(nums) + 1) if nums else 0

    def _import_email(self, m: dict, eid: str) -> dict:
        m = copy.deepcopy(m)
        m["id_"] = eid
        atts = []
        for a in m.get("attachments", []) or []:
            if isinstance(a, str):
                f = self.files.get(a)
                atts.append({"kind": "file", "id": a, "filename": f.get("filename") if f else None})
            elif isinstance(a, dict) and "new_file" in a:
                atts.append({"kind": "file", "id": None, "filename": a.get("new_file")})
            elif isinstance(a, dict):
                atts.append({"kind": "event", "event": copy.deepcopy(a)})
            else:
                atts.append({"kind": "raw", "value": copy.deepcopy(a)})
        m["attachments"] = atts
        return m

    # ---------------------------------------------------------------- rendering
    def _render_attachment(self, a: dict, for_state: bool) -> Any:
        if a["kind"] == "file":
            if a["id"] is not None and (not for_state or a["id"] in self.orig_file_ids):
                return a["id"]
            return {"new_file": a.get("filename")}
        if a["kind"] == "event":
            ev = _ordered(copy.deepcopy(a["event"]), _EVENT_ORDER)
            if for_state and ev.get("id_") is not None and str(ev.get("id_")) not in self.orig_event_ids \
                    and a.get("created"):
                ev["id_"] = "new"
            return ev
        return copy.deepcopy(a.get("value"))

    def _render_email(self, m: dict, for_state: bool = False) -> dict:
        out = copy.deepcopy({k: v for k, v in m.items() if k != "attachments"})
        out["attachments"] = [self._render_attachment(a, for_state) for a in m.get("attachments", [])]
        out = _ordered(out, _EMAIL_ORDER)
        if for_state:
            out = dict(sorted(out.items()))
        return out

    def _render_event(self, e: dict) -> dict:
        return _ordered(copy.deepcopy(e), _EVENT_ORDER)

    def _render_file(self, f: dict) -> dict:
        return _ordered(copy.deepcopy(f), _FILE_ORDER)

    def state(self) -> dict:
        if not self._loaded:
            return {}
        emails, new_emails, trash, new_trash = {}, [], {}, []
        for eid, m in self.emails.items():
            r = self._render_email(m, for_state=True)
            if eid in self.orig_email_ids:
                emails[eid] = r
            else:
                r.pop("id_", None)
                new_emails.append(r)
        for eid, m in self.trash.items():
            r = self._render_email(m, for_state=True)
            if eid in self.orig_email_ids:
                trash[eid] = r
            else:
                r.pop("id_", None)
                new_trash.append(r)
        events, new_events = {}, []
        for eid, e in self.events.items():
            r = dict(sorted(copy.deepcopy(e).items()))
            if eid in self.orig_event_ids:
                events[eid] = r
            else:
                r["id_"] = "new"
                new_events.append(r)
        files, new_files = {}, []
        for fid, f in self.files.items():
            r = dict(sorted(copy.deepcopy(f).items()))
            if fid in self.orig_file_ids:
                files[fid] = r
            else:
                r.pop("id_", None)
                new_files.append(r)
        return {
            "calendar": {
                "account_email": self._cal_account,
                "current_day": self.current_day,
                "events": dict(sorted(events.items())),
                "new_events": _sort_by_content(new_events),
            },
            "cloud_drive": {
                "account_email": self._drive_account,
                "files": dict(sorted(files.items())),
                "new_files": _sort_by_content(new_files),
            },
            "inbox": {
                "account_email": self._inbox_account,
                "contact_list": copy.deepcopy(self.contacts),
                "emails": dict(sorted(emails.items())),
                "new_emails": _sort_by_content(new_emails),
                "new_trash": _sort_by_content(new_trash),
                "trash": dict(sorted(trash.items())),
            },
        }

    # ---------------------------------------------------------------- dispatch
    def call(self, tool: str, args: dict) -> dict:
        safe_args = args
        try:
            json.dumps(args)
        except (TypeError, ValueError):
            safe_args = repr(args)
        rec = {"tool": tool, "args": safe_args, "ok": False, "result": "", "error": None}
        try:
            if not isinstance(tool, str) or tool not in TOOL_SCHEMAS:
                rec["error"] = f"Invalid tool {tool} provided."
                return rec
            if not self._loaded:
                rec["error"] = "The environment has not been reset to a task yet."
                return rec
            clean = _validate_args(tool, args)
            result = getattr(self, "_t_" + tool)(**clean)
            json.dumps(result)  # must be serialisable
            rec["ok"] = True
            rec["result"] = result
        except ToolError as exc:
            rec["error"] = str(exc)
        except Exception as exc:  # never crash
            rec["error"] = f"{type(exc).__name__}: {exc}"
        return rec

    # ---------------------------------------------------------------- internal ops
    def _add_email(self, recipients, subject, body, attachments, cc=None, bcc=None) -> dict:
        eid = str(self._next_email)
        self._next_email += 1
        m = {
            "id_": eid,
            "sender": self._inbox_account,
            "recipients": list(recipients),
            "cc": list(cc or []),
            "bcc": list(bcc or []),
            "subject": subject,
            "body": body,
            "status": "sent",
            "read": True,
            "timestamp": self.now,
            "attachments": attachments,
        }
        self.emails[eid] = m
        return m

    def _event_attachment(self, ev: dict) -> dict:
        return {"kind": "event", "event": copy.deepcopy(ev), "created": ev["id_"] not in self.orig_event_ids}

    def _notify(self, ev: dict, recipients: list[str], subject: str, body: str) -> None:
        owner = self._cal_account.lower()
        rcpts = [p for p in recipients if p.lower() != owner]
        if rcpts:
            self._add_email(rcpts, subject, body, [self._event_attachment(ev)])

    def _get_event(self, event_id: str) -> dict:
        ev = self.events.get(event_id.strip())
        if ev is None:
            raise ToolError(f"Event with ID '{event_id}' not found.")
        return ev

    def _get_file(self, file_id: str) -> dict:
        f = self.files.get(file_id.strip())
        if f is None:
            raise ToolError(f"File with ID '{file_id}' not found.")
        return f

    def _can_write(self, f: dict) -> bool:
        acct = self._drive_account.lower()
        if str(f.get("owner", "")).lower() == acct:
            return True
        shared = f.get("shared_with") or {}
        return any(str(k).lower() == acct and v == "rw" for k, v in shared.items())

    def _active_events(self):
        return [e for e in self.events.values() if e.get("status") != "canceled"]

    @staticmethod
    def _overlaps_day(e: dict, day: _dt.date) -> bool:
        s, en = _stored_dt(e.get("start_time")), _stored_dt(e.get("end_time"))
        if s is None:
            return False
        if en is None or en < s:
            en = s
        d0 = _dt.datetime.combine(day, _dt.time.min)
        d1 = d0 + _dt.timedelta(days=1)
        return s.date() == day or (s < d1 and en > d0)

    @staticmethod
    def _sorted_events(evs):
        return sorted(evs, key=lambda e: (str(e.get("start_time")), _id_key(e.get("id_", ""))))

    def _emails_sorted(self, pred) -> list[dict]:
        ms = [m for m in self.emails.values() if pred(m)]
        ms.sort(key=lambda m: _id_key(m["id_"]))
        return [self._render_email(m) for m in ms]

    # ---------------------------------------------------------------- inbox tools
    def _t_send_email(self, recipients, subject, body, attachments, cc, bcc):
        recipients = _clean_addresses(recipients, "recipients", allow_empty=False)
        cc = _clean_addresses(cc, "cc")
        bcc = _clean_addresses(bcc, "bcc")
        parsed = []
        for i, a in enumerate(attachments or []):
            if not isinstance(a, dict):
                raise ToolError(f"Attachment {i} must be an object.")
            typ = a.get("type")
            if typ == "file" or (typ is None and "file_id" in a):
                fid = a.get("file_id")
                if not isinstance(fid, str) or not fid.strip():
                    raise ToolError(f"Attachment {i} of type 'file' must have a string field 'file_id'.")
                f = self._get_file(fid)
                parsed.append({"kind": "file", "id": f["id_"], "filename": f.get("filename")})
            elif typ == "event" or (typ is None and "event_details" in a):
                det = a.get("event_details")
                if not isinstance(det, dict):
                    raise ToolError(f"Attachment {i} of type 'event' must have an object field 'event_details'.")
                parsed.append(self._parse_event_details(det, i))
            elif typ is None:
                raise ToolError(f"Attachment {i} must have a 'type' field ('file' or 'event').")
            else:
                raise ToolError(f"Attachment type {typ!r} not supported (use 'file' or 'event').")
        m = self._add_email(recipients, subject, body, parsed, cc, bcc)
        return self._render_email(m)

    def _parse_event_details(self, det: dict, i: int) -> dict:
        ref = det.get("id_", det.get("event_id"))
        if isinstance(ref, (str, int)) and str(ref) in self.events and not {"start_time", "end_time"} <= det.keys():
            return self._event_attachment(self.events[str(ref)])
        for key in ("title", "start_time", "end_time"):
            if not isinstance(det.get(key), str) or not det.get(key).strip():
                raise ToolError(f"Attachment {i}: event_details must contain a string field '{key}'.")
        start = _parse_dt(det["start_time"], "event_details.start_time")
        end = _parse_dt(det["end_time"], "event_details.end_time")
        if end < start:
            raise ToolError(f"Attachment {i}: event end_time is before start_time.")
        parts = det.get("participants") or []
        if not isinstance(parts, list) or not all(isinstance(p, str) for p in parts):
            raise ToolError(f"Attachment {i}: event participants must be a list of email addresses.")
        desc = det.get("description", "")
        loc = det.get("location")
        if desc is not None and not isinstance(desc, str):
            raise ToolError(f"Attachment {i}: event description must be a string.")
        if loc is not None and not isinstance(loc, str):
            raise ToolError(f"Attachment {i}: event location must be a string or null.")
        ev = {
            "id_": str(ref) if isinstance(ref, (str, int)) else None,
            "title": det["title"],
            "description": desc or "",
            "start_time": _iso(start),
            "end_time": _iso(end),
            "location": loc,
            "participants": _clean_addresses(parts, "event_details.participants"),
            "all_day": bool(det.get("all_day", False)),
            "status": det.get("status", "confirmed") if det.get("status") in ("confirmed", "canceled") else "confirmed",
        }
        return {"kind": "event", "event": ev, "created": False}

    def _t_delete_email(self, email_id):
        eid = email_id.strip()
        if eid not in self.emails:
            raise ToolError(f"Email with ID '{email_id}' not found.")
        self.trash[eid] = self.emails.pop(eid)
        return f"Email with ID '{eid}' deleted successfully."

    def _t_get_unread_emails(self):
        ms = [m for m in self.emails.values() if not m.get("read", False)]
        ms.sort(key=lambda m: _id_key(m["id_"]))
        out = [self._render_email(m) for m in ms]
        for m in ms:
            m["read"] = True
        for r in out:
            r["read"] = True
        return out

    def _t_get_sent_emails(self):
        return self._emails_sorted(lambda m: m.get("status") == "sent")

    def _t_get_received_emails(self):
        return self._emails_sorted(lambda m: m.get("status") == "received")

    def _t_get_draft_emails(self):
        return self._emails_sorted(lambda m: m.get("status") == "draft")

    def _t_search_emails(self, query, sender):
        q = query.lower()
        s = sender.strip().lower() if isinstance(sender, str) and sender.strip() else None

        def pred(m):
            if s is not None and s not in str(m.get("sender", "")).lower():
                return False
            return q in str(m.get("subject", "")).lower() or q in str(m.get("body", "")).lower()

        res = self._emails_sorted(pred)
        if not res:
            raise ToolError("No emails found. Try with a different query.")
        return res

    def _t_search_contacts_by_name(self, query):
        q = query.strip().lower()
        res = [copy.deepcopy(c) for c in self.contacts if q in str(c.get("name", "")).lower()]
        if not res:
            raise ToolError(f"Contact with name '{query}' not found.")
        return res

    def _t_search_contacts_by_email(self, query):
        q = query.strip().lower()
        res = [copy.deepcopy(c) for c in self.contacts if q in str(c.get("email", "")).lower()]
        if not res:
            raise ToolError(f"Contact with email '{query}' not found.")
        return res

    # ---------------------------------------------------------------- calendar tools
    def _t_get_current_day(self):
        return self.current_day

    def _t_search_calendar_events(self, query, date):
        evs = self._active_events()
        if date is not None and date.strip():
            day = _parse_date(date, "date")
            evs = [e for e in evs if self._overlaps_day(e, day)]
        q = query.lower()
        res = [
            self._render_event(e)
            for e in self._sorted_events(evs)
            if q in str(e.get("title", "")).lower() or q in str(e.get("description", "")).lower()
        ]
        if not res:
            raise ToolError("No events found. Try with a different query.")
        return res

    def _t_get_day_calendar_events(self, day):
        d = _parse_date(day, "day")
        evs = [e for e in self._active_events() if self._overlaps_day(e, d)]
        return [self._render_event(e) for e in self._sorted_events(evs)]

    def _t_create_calendar_event(self, title, start_time, end_time, description, participants, location):
        if not title.strip():
            raise ToolError("`title` must not be empty.")
        start = _parse_dt(start_time, "start_time")
        end = _parse_dt(end_time, "end_time")
        if end < start:
            raise ToolError("`end_time` must not be before `start_time`.")
        parts = _clean_addresses(participants, "participants")
        owner = self._cal_account
        if owner and owner.lower() not in {p.lower() for p in parts}:
            parts = [owner] + parts
        eid = str(self._next_event)
        self._next_event += 1
        ev = {
            "id_": eid,
            "title": title,
            "description": description if description is not None else "",
            "start_time": _iso(start),
            "end_time": _iso(end),
            "location": location,
            "participants": parts,
            "all_day": False,
            "status": "confirmed",
        }
        self.events[eid] = ev
        self._notify(ev, parts, f"Invitation: {title}", ev["description"])
        return self._render_event(ev)

    def _t_cancel_calendar_event(self, event_id):
        ev = self._get_event(event_id)
        if ev.get("status") == "canceled":
            raise ToolError(f"Event with ID '{event_id}' is already canceled.")
        ev["status"] = "canceled"
        self._notify(ev, ev.get("participants", []), f"Canceled: {ev.get('title')}", "The event has been canceled.")
        return f"Event with ID '{ev['id_']}' has been canceled and participants have been notified."

    def _t_reschedule_calendar_event(self, event_id, new_start_time, new_end_time):
        ev = self._get_event(event_id)
        if ev.get("status") == "canceled":
            raise ToolError(f"Event with ID '{event_id}' is canceled and cannot be rescheduled.")
        start = _parse_dt(new_start_time, "new_start_time")
        if new_end_time is not None and new_end_time.strip():
            end = _parse_dt(new_end_time, "new_end_time")
        else:
            old_s, old_e = _stored_dt(ev.get("start_time")), _stored_dt(ev.get("end_time"))
            dur = (old_e - old_s) if (old_s and old_e and old_e >= old_s) else _dt.timedelta(0)
            end = start + dur
        if end < start:
            raise ToolError("`new_end_time` must not be before `new_start_time`.")
        ev["start_time"] = _iso(start)
        ev["end_time"] = _iso(end)
        body = (
            f"The event has been rescheduled. It will start on {start.date().isoformat()} at "
            f"{start.time().strftime('%H:%M')} and end on {end.date().isoformat()} at {end.time().strftime('%H:%M')}."
        )
        self._notify(ev, ev.get("participants", []), f"Rescheduled: {ev.get('title')}", body)
        return self._render_event(ev)

    def _t_add_calendar_event_participants(self, event_id, participants):
        ev = self._get_event(event_id)
        if ev.get("status") == "canceled":
            raise ToolError(f"Event with ID '{event_id}' is canceled.")
        new = _clean_addresses(participants, "participants", allow_empty=False)
        existing = {p.lower() for p in ev.get("participants", [])}
        added = [p for p in new if p.lower() not in existing]
        ev["participants"] = list(ev.get("participants", [])) + added
        if added:
            body = (
                f"You have been added as a participant to the event '{ev.get('title')}' "
                f"({ev.get('start_time')} - {ev.get('end_time')})."
            )
            self._notify(ev, added, f"Invitation: {ev.get('title')}", body)
        return self._render_event(ev)

    # ---------------------------------------------------------------- drive tools
    def _t_append_to_file(self, file_id, content):
        f = self._get_file(file_id)
        if not self._can_write(f):
            raise ToolError(f"Permission denied: you do not have write access to file '{f['id_']}'.")
        if content:
            f["content"] = str(f.get("content", "")) + content
            f["size"] = len(f["content"])
            f["last_modified"] = self.now
        return self._render_file(f)

    def _t_search_files_by_filename(self, filename):
        q = filename.strip().lower()
        res = [self._render_file(f) for fid, f in sorted(self.files.items(), key=lambda x: _id_key(x[0]))
               if q in str(f.get("filename", "")).lower()]
        if not res:
            raise ToolError(f"No files found with a filename matching '{filename}'. Try a different name.")
        return res

    def _t_create_file(self, filename, content):
        if not filename.strip():
            raise ToolError("`filename` must not be empty.")
        fid = str(self._next_file)
        self._next_file += 1
        f = {
            "id_": fid,
            "filename": filename.strip(),
            "content": content,
            "owner": self._drive_account,
            "last_modified": self.now,
            "shared_with": {},
            "size": len(content),
        }
        self.files[fid] = f
        return self._render_file(f)

    def _t_delete_file(self, file_id):
        key = file_id.strip()
        f = self.files.get(key)
        if f is None:
            # The description says "by its filename": accept an unambiguous exact filename.
            matches = [x for x in self.files.values() if str(x.get("filename", "")).lower() == key.lower()]
            if len(matches) == 1:
                f = matches[0]
            elif len(matches) > 1:
                raise ToolError(f"Several files are named '{file_id}'; please pass the file ID.")
            else:
                raise ToolError(f"File with ID '{file_id}' not found.")
        if not self._can_write(f):
            raise ToolError(f"Permission denied: you cannot delete file '{f['id_']}'.")
        del self.files[f["id_"]]
        return self._render_file(f)

    def _t_get_file_by_id(self, file_id):
        return self._render_file(self._get_file(file_id))

    def _t_list_files(self):
        return [self._render_file(f) for _, f in sorted(self.files.items(), key=lambda x: _id_key(x[0]))]

    def _t_share_file(self, file_id, email, permission):
        f = self._get_file(file_id)
        addr = email.strip()
        if not _EMAIL_RE.match(addr):
            raise ToolError(f"Invalid email address: {email!r}.")
        if not self._can_write(f):
            raise ToolError(f"Permission denied: you cannot share file '{f['id_']}'.")
        shared = f.setdefault("shared_with", {})
        for k in list(shared):
            if k.lower() == addr.lower():
                del shared[k]
        shared[addr] = permission
        return self._render_file(f)

    def _t_search_files(self, query):
        q = query.lower()
        res = [self._render_file(f) for _, f in sorted(self.files.items(), key=lambda x: _id_key(x[0]))
               if q in str(f.get("content", "")).lower()]
        if not res:
            raise ToolError(f"No files found with the given query ('{query}'). Try a different search term.")
        return res
