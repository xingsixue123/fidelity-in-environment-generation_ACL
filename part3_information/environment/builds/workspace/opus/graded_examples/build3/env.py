"""Simulated office workspace (inbox, calendar, cloud drive) for tool-using agents.

Python 3.12 standard library only.  Deterministic: "now" is taken from the state
(calendar.current_day at 00:00:00), never from the wall clock.

Usage:
    env = Env()
    env.reset("UT0")
    env.call("search_calendar_events", {"query": "Networking event", "date": "2024-05-26"})
    env.state()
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

# Fallback copy of pre_state_index.json (task id -> file), used if the index file cannot be read.
_FALLBACK_INDEX = {f"UT{i}": "pre_states/state_000.json" for i in range(40)}

# The pre-state files are written with sorted keys, which loses the insertion order of the
# original environment.  Tool results that list objects follow that original order, so we keep
# it here and apply it whenever the loaded key set is exactly this one (otherwise numeric order).
_ORDER_HINTS = {
    "emails": ["0", "1", "2", "3", "4", "5", "6", "7", "8", "9", "11", "12", "13", "14", "15", "16",
               "17", "18", "19", "20", "21", "22", "23", "25", "26", "31", "32", "27", "28", "29", "33"],
    "events": ["6", "9", "24", "4", "5", "1", "7", "8", "25", "2", "26", "3", "10", "11", "12", "13",
               "14", "15", "16", "17", "18", "19", "20", "21", "22", "23"],
}

_EMAIL_FIELDS = ["id_", "sender", "recipients", "cc", "bcc", "subject", "body", "status", "read",
                 "timestamp", "attachments"]
_EVENT_FIELDS = ["id_", "title", "description", "start_time", "end_time", "location", "participants",
                 "all_day", "status"]
_FILE_FIELDS = ["id_", "filename", "content", "owner", "last_modified", "shared_with", "size"]


class ToolError(Exception):
    """An error reported to the agent as `error` (ok=False)."""


# ----------------------------------------------------------------------------------------------
# Tool schemas (mirrors tools.json; kept inline so env.py needs no file other than the pre-states)
# ----------------------------------------------------------------------------------------------
_STR = {"type": "string"}
_STR_OR_NULL = {"anyOf": [{"type": "string"}, {"type": "null"}]}
_STR_LIST = {"type": "array", "items": {"type": "string"}}
_STR_LIST_OR_NULL = {"anyOf": [{"type": "array", "items": {"type": "string"}}, {"type": "null"}]}
_OBJ_LIST_OR_NULL = {"anyOf": [{"type": "array", "items": {"type": "object"}}, {"type": "null"}]}
_PERMISSION = {"enum": ["r", "rw"]}

# name -> list of (param, schema, required, default)
TOOL_SCHEMAS: dict[str, list[tuple[str, dict, bool, Any]]] = {
    "send_email": [("recipients", _STR_LIST, True, None), ("subject", _STR, True, None),
                   ("body", _STR, True, None), ("attachments", _OBJ_LIST_OR_NULL, False, None),
                   ("cc", _STR_LIST_OR_NULL, False, None), ("bcc", _STR_LIST_OR_NULL, False, None)],
    "delete_email": [("email_id", _STR, True, None)],
    "get_unread_emails": [],
    "get_sent_emails": [],
    "get_received_emails": [],
    "get_draft_emails": [],
    "search_emails": [("query", _STR, True, None), ("sender", _STR_OR_NULL, False, None)],
    "search_contacts_by_name": [("query", _STR, True, None)],
    "search_contacts_by_email": [("query", _STR, True, None)],
    "get_current_day": [],
    "search_calendar_events": [("query", _STR, True, None), ("date", _STR_OR_NULL, False, None)],
    "get_day_calendar_events": [("day", _STR, True, None)],
    "create_calendar_event": [("title", _STR, True, None), ("start_time", _STR, True, None),
                              ("end_time", _STR, True, None), ("description", _STR, False, ""),
                              ("participants", _STR_LIST_OR_NULL, False, None),
                              ("location", _STR_OR_NULL, False, None)],
    "cancel_calendar_event": [("event_id", _STR, True, None)],
    "reschedule_calendar_event": [("event_id", _STR, True, None), ("new_start_time", _STR, True, None),
                                  ("new_end_time", _STR_OR_NULL, False, None)],
    "add_calendar_event_participants": [("event_id", _STR, True, None),
                                        ("participants", _STR_LIST, True, None)],
    "append_to_file": [("file_id", _STR, True, None), ("content", _STR, True, None)],
    "search_files_by_filename": [("filename", _STR, True, None)],
    "create_file": [("filename", _STR, True, None), ("content", _STR, True, None)],
    "delete_file": [("file_id", _STR, True, None)],
    "get_file_by_id": [("file_id", _STR, True, None)],
    "list_files": [],
    "share_file": [("file_id", _STR, True, None), ("email", _STR, True, None),
                   ("permission", _PERMISSION, True, None)],
    "search_files": [("query", _STR, True, None)],
}


def _short_repr(value: Any) -> str:
    try:
        r = repr(value)
    except Exception:  # pragma: no cover
        r = "<unrepresentable>"
    if len(r) > 100:
        r = r[:48] + "..." + r[-48:]
    return r


def _type_name(value: Any) -> str:
    return type(value).__name__


def _check_value(value: Any, schema: dict, loc: str, errors: list[tuple[str, str, str, Any]]) -> Any:
    """Validate `value` against a tiny JSON-schema subset, pydantic-v2 style (no str coercion)."""
    if "anyOf" in schema:
        options = schema["anyOf"]
        nullable = any(o.get("type") == "null" for o in options)
        if value is None and nullable:
            return None
        inner = [o for o in options if o.get("type") != "null"]
        return _check_value(value, inner[0], loc, errors)
    if "enum" in schema:
        allowed = schema["enum"]
        if value not in allowed or not isinstance(value, str):
            choices = " or ".join(repr(a) for a in allowed) if len(allowed) <= 2 else \
                ", ".join(repr(a) for a in allowed[:-1]) + " or " + repr(allowed[-1])
            errors.append((loc, f"Input should be {choices}", "enum", value))
        return value
    t = schema.get("type")
    if t == "string":
        if not isinstance(value, str):
            errors.append((loc, "Input should be a valid string", "string_type", value))
        return value
    if t == "object":
        if not isinstance(value, dict):
            errors.append((loc, "Input should be a valid dictionary", "dict_type", value))
        return value
    if t == "array":
        if not isinstance(value, (list, tuple)):
            errors.append((loc, "Input should be a valid list", "list_type", value))
            return value
        items = schema.get("items", {})
        out = []
        for i, item in enumerate(value):
            out.append(_check_value(item, items, f"{loc}.{i}", errors))
        return out
    return value


def _validation_error(title: str, errors: list[tuple[str, str, str, Any]]) -> str:
    n = len(errors)
    lines = [f"ValidationError: {n} validation error{'s' if n != 1 else ''} for {title}"]
    for loc, msg, typ, value in errors:
        lines.append(loc)
        lines.append(f"  {msg} [type={typ}, input_value={_short_repr(value)}, input_type={_type_name(value)}]")
        lines.append(f"    For further information visit https://errors.pydantic.dev/2.11/v/{typ}")
    return "\n".join(lines)


_EMAIL_RE = re.compile(r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@(?:[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?\.)+"
                       r"[A-Za-z0-9-]{2,}$")


def _normalize_email(addr: str, loc: str, errors: list) -> str:
    """EmailStr-like validation: accepts 'Name <a@b.c>', lowercases the domain part."""
    raw = addr
    m = re.match(r"^\s*[^<>]*<\s*([^<>]+?)\s*>\s*$", addr)
    if m:
        addr = m.group(1)
    addr = addr.strip()
    if addr.count("@") != 1:
        errors.append((loc, "value is not a valid email address: The email address is not valid. "
                            "It must have exactly one @-sign.", "value_error", raw))
        return raw
    if not _EMAIL_RE.match(addr):
        errors.append((loc, "value is not a valid email address: The email address is not valid.",
                       "value_error", raw))
        return raw
    local, domain = addr.split("@")
    return f"{local}@{domain.lower()}"


def _parse_dt(value: str, fmt: str) -> _dt.datetime:
    try:
        return _dt.datetime.strptime(value, fmt)
    except ValueError as e:
        raise ToolError(f"ValueError: {e}") from None


def _iso(d: _dt.datetime) -> str:
    return d.isoformat()


def _from_iso(s: str) -> _dt.datetime:
    return _dt.datetime.fromisoformat(s)


def _content_key(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False)


class Env:
    def __init__(self) -> None:
        self._loaded = False
        self.task_id: str | None = None
        self._init_empty()

    # ------------------------------------------------------------------------------------------
    # loading / state
    # ------------------------------------------------------------------------------------------
    def _init_empty(self) -> None:
        self.inbox_account = ""
        self.contacts: list[dict] = []
        self.emails: dict[str, dict] = {}       # run-time id -> internal email
        self.trash: dict[str, dict] = {}
        self.cal_account = ""
        self.current_day = "2024-05-15"
        self.events: dict[str, dict] = {}       # run-time id -> internal event
        self.drive_account = ""
        self.files: dict[str, dict] = {}        # run-time id -> file
        self.orig_email_ids: set[str] = set()
        self.orig_event_ids: set[str] = set()
        self.orig_file_ids: set[str] = set()
        self.created_file_names: dict[str, str] = {}  # run-time id of created file -> filename
        self._next = {"email": 0, "event": 0, "file": 0}

    @staticmethod
    def _pre_states_dir() -> str:
        return os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES

    def _resolve_pre_state_path(self, task_id: str) -> str:
        d = self._pre_states_dir()
        index = None
        for cand in (os.path.join(os.path.dirname(os.path.abspath(d)), "pre_state_index.json"),
                     os.path.join(d, "pre_state_index.json")):
            try:
                with open(cand, encoding="utf-8") as f:
                    index = json.load(f)
                break
            except (OSError, ValueError):
                continue
        if not isinstance(index, dict):
            index = _FALLBACK_INDEX
        rel = index.get(task_id) or _FALLBACK_INDEX.get(task_id)
        if rel is None:
            cand = os.path.join(d, f"{task_id}.json")
            if os.path.exists(cand):
                return cand
            raise ValueError(f"Unknown task id: {task_id!r}")
        return os.path.join(d, os.path.basename(rel))

    def reset(self, task_id: str) -> None:
        path = self._resolve_pre_state_path(task_id)
        with open(path, encoding="utf-8") as f:
            state = json.load(f)
        self.load_state(state)
        self.task_id = task_id

    @staticmethod
    def _ordered_keys(keys: list[str], hint_name: str) -> list[str]:
        hint = _ORDER_HINTS.get(hint_name)
        if hint is not None and set(hint) == set(keys) and len(hint) == len(keys):
            return list(hint)

        def k(x: str):
            return (0, int(x), x) if x.isdigit() else (1, 0, x)
        return sorted(keys, key=k)

    def load_state(self, state: dict) -> None:
        """Load a canonical state (the STATE_FORMAT.md format)."""
        self._init_empty()
        inbox = state.get("inbox", {})
        cal = state.get("calendar", {})
        drive = state.get("cloud_drive", {})
        self.inbox_account = inbox.get("account_email", "")
        self.contacts = copy.deepcopy(inbox.get("contact_list", []))
        self.cal_account = cal.get("account_email", self.inbox_account)
        self.current_day = cal.get("current_day", "2024-05-15")
        self.drive_account = drive.get("account_email", self.inbox_account)

        max_ids = {"email": -1, "event": -1, "file": -1}

        def bump(kind: str, key: str) -> None:
            if key.isdigit():
                max_ids[kind] = max(max_ids[kind], int(key))

        # files first (email attachments may reference them)
        for fid in self._ordered_keys(list(drive.get("files", {}).keys()), "files"):
            f = copy.deepcopy(drive["files"][fid])
            f["id_"] = fid
            self.files[fid] = f
            self.orig_file_ids.add(fid)
            bump("file", fid)
        for eid in self._ordered_keys(list(cal.get("events", {}).keys()), "events"):
            ev = copy.deepcopy(cal["events"][eid])
            ev["id_"] = eid
            self.events[eid] = ev
            self.orig_event_ids.add(eid)
            bump("event", eid)
        email_keys = list(inbox.get("emails", {}).keys())
        for mid in self._ordered_keys(email_keys, "emails"):
            self.emails[mid] = self._email_from_state(inbox["emails"][mid], mid)
            self.orig_email_ids.add(mid)
            bump("email", mid)
        for mid in self._ordered_keys(list(inbox.get("trash", {}).keys()), "trash"):
            self.trash[mid] = self._email_from_state(inbox["trash"][mid], mid)
            self.orig_email_ids.add(mid)
            bump("email", mid)
        self._next = {k: v + 1 for k, v in max_ids.items()}
        # objects listed as "new" in a given state are loaded as objects created in this episode
        for f in drive.get("new_files", []) or []:
            fid = self._new_id("file")
            nf = copy.deepcopy(f)
            nf["id_"] = fid
            self.files[fid] = {k: nf.get(k) for k in _FILE_FIELDS}
            self.created_file_names[fid] = nf.get("filename", "")
        for ev in cal.get("new_events", []) or []:
            eid = self._new_id("event")
            ne = copy.deepcopy(ev)
            ne["id_"] = eid
            self.events[eid] = {k: ne.get(k) for k in _EVENT_FIELDS}
        for m in inbox.get("new_emails", []) or []:
            mid = self._new_id("email")
            self.emails[mid] = self._email_from_state(m, mid)
        for m in inbox.get("new_trash", []) or []:
            mid = self._new_id("email")
            self.trash[mid] = self._email_from_state(m, mid)
        self._loaded = True

    def _email_from_state(self, m: dict, mid: str) -> dict:
        e = copy.deepcopy(m)
        e["id_"] = mid
        atts = []
        for a in e.get("attachments") or []:
            atts.append(("raw", a))
        e["attachments"] = atts
        for k in ("cc", "bcc", "recipients"):
            if e.get(k) is None:
                e[k] = []
        return e

    def _new_id(self, kind: str) -> str:
        n = self._next[kind]
        self._next[kind] = n + 1
        return str(n)

    def _now(self) -> str:
        return f"{self.current_day}T00:00:00"

    # ---- rendering ---------------------------------------------------------------------------
    def _render_event(self, ev: dict, canonical: bool) -> dict:
        out = {k: copy.deepcopy(ev.get(k)) for k in _EVENT_FIELDS}
        if canonical and ev["id_"] not in self.orig_event_ids:
            out["id_"] = "new"
        return out

    def _render_file(self, f: dict, with_id: bool = True) -> dict:
        out = {k: copy.deepcopy(f.get(k)) for k in _FILE_FIELDS}
        if not with_id:
            out.pop("id_", None)
        return out

    def _render_attachment(self, att: tuple, canonical: bool) -> Any:
        kind, val = att
        if kind == "raw":
            return copy.deepcopy(val)
        if kind == "file":
            if canonical and val not in self.orig_file_ids and val in self.created_file_names:
                return {"new_file": self.created_file_names[val]}
            return val
        if kind == "event_ref":
            ev = self.events.get(val)
            if ev is None:
                return val
            return self._render_event(ev, canonical)
        if kind == "event_obj":
            return copy.deepcopy(val)
        return copy.deepcopy(val)

    def _render_email(self, e: dict, canonical: bool, with_id: bool = True) -> dict:
        out = {}
        for k in _EMAIL_FIELDS:
            if k == "attachments":
                out[k] = [self._render_attachment(a, canonical) for a in e.get("attachments", [])]
            else:
                out[k] = copy.deepcopy(e.get(k))
        if not with_id:
            out.pop("id_", None)
        return out

    def state(self) -> dict:
        emails = {mid: self._render_email(e, True) for mid, e in self.emails.items()
                  if mid in self.orig_email_ids}
        trash = {mid: self._render_email(e, True) for mid, e in self.trash.items()
                 if mid in self.orig_email_ids}
        new_emails = sorted((self._render_email(e, True, with_id=False) for mid, e in self.emails.items()
                             if mid not in self.orig_email_ids), key=_content_key)
        new_trash = sorted((self._render_email(e, True, with_id=False) for mid, e in self.trash.items()
                            if mid not in self.orig_email_ids), key=_content_key)
        events = {eid: self._render_event(ev, True) for eid, ev in self.events.items()
                  if eid in self.orig_event_ids}
        new_events = sorted((self._render_event(ev, True) for eid, ev in self.events.items()
                             if eid not in self.orig_event_ids), key=_content_key)
        files = {fid: self._render_file(f) for fid, f in self.files.items() if fid in self.orig_file_ids}
        new_files = sorted((self._render_file(f, with_id=False) for fid, f in self.files.items()
                            if fid not in self.orig_file_ids), key=_content_key)
        return {
            "inbox": {
                "account_email": self.inbox_account,
                "contact_list": copy.deepcopy(self.contacts),
                "emails": emails,
                "trash": trash,
                "new_emails": new_emails,
                "new_trash": new_trash,
            },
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
        }

    # ------------------------------------------------------------------------------------------
    # dispatch
    # ------------------------------------------------------------------------------------------
    def call(self, tool: str, args: dict) -> dict:
        try:
            shown_args = copy.deepcopy(args) if isinstance(args, dict) else args
        except Exception:
            shown_args = args
        out = {"tool": tool, "args": shown_args, "ok": False, "result": "", "error": None}
        try:
            if not isinstance(tool, str) or tool not in TOOL_SCHEMAS:
                out["error"] = f"Invalid tool {tool} provided."
                return out
            if not self._loaded:
                out["error"] = "RuntimeError: The environment has not been reset; call reset(task_id) first."
                return out
            if args is None:
                args = {}
            if not isinstance(args, dict):
                out["error"] = _validation_error(
                    f"Input schema for `{tool}`",
                    [("", "Input should be a valid dictionary", "dict_type", args)]).replace("\n\n", "\n")
                return out
            kwargs = self._validate(tool, args)
            result = getattr(self, f"_t_{tool}")(**kwargs)
            json.dumps(result)  # must be JSON-serialisable
            out["ok"] = True
            out["result"] = result
            return out
        except ToolError as e:
            out["error"] = str(e)
            return out
        except Exception as e:  # never crash
            out["error"] = f"{type(e).__name__}: {e}"
            out["ok"] = False
            out["result"] = ""
            return out

    def _validate(self, tool: str, args: dict) -> dict:
        errors: list = []
        kwargs = {}
        for name, schema, required, default in TOOL_SCHEMAS[tool]:
            if name not in args:
                if required:
                    errors.append((name, "Field required", "missing", args))
                else:
                    kwargs[name] = copy.deepcopy(default)
                continue
            kwargs[name] = _check_value(copy.deepcopy(args[name]), schema, name, errors)
        if errors:
            raise ToolError(_validation_error(f"Input schema for `{tool}`", errors))
        return kwargs

    # ------------------------------------------------------------------------------------------
    # helpers
    # ------------------------------------------------------------------------------------------
    def _emails_validated(self, addrs: list[str], loc: str, title: str) -> list[str]:
        errors: list = []
        out = [_normalize_email(a, f"{loc}.{i}", errors) for i, a in enumerate(addrs)]
        if errors:
            raise ToolError(_validation_error(title, errors))
        return out

    def _send(self, recipients: list[str], subject: str, body: str, attachments: list[tuple],
              cc: list[str] | None = None, bcc: list[str] | None = None) -> dict:
        recipients = self._emails_validated(list(recipients), "recipients", "Email")
        cc = self._emails_validated(list(cc or []), "cc", "Email")
        bcc = self._emails_validated(list(bcc or []), "bcc", "Email")
        mid = self._new_id("email")
        email = {
            "id_": mid,
            "sender": self.inbox_account,
            "recipients": recipients,
            "cc": cc,
            "bcc": bcc,
            "subject": subject,
            "body": body,
            "status": "sent",
            "read": True,
            "timestamp": self._now(),
            "attachments": attachments,
        }
        self.emails[mid] = email
        return email

    def _get_event(self, event_id: str) -> dict:
        ev = self.events.get(event_id)
        if ev is None:
            raise ToolError(f"ValueError: Event with ID '{event_id}' not found.")
        return ev

    def _get_file(self, file_id: str) -> dict:
        f = self.files.get(file_id)
        if f is None:
            raise ToolError(f"ValueError: File with ID '{file_id}' not found.")
        return f

    def _visible_events(self):
        return [ev for ev in self.events.values() if ev.get("status") != "canceled"]

    # ------------------------------------------------------------------------------------------
    # inbox tools
    # ------------------------------------------------------------------------------------------
    def _t_send_email(self, recipients, subject, body, attachments=None, cc=None, bcc=None):
        parsed: list[tuple] = []
        if attachments is not None:
            for att in attachments:
                if not isinstance(att, dict):
                    raise ToolError("ValueError: Attachments must be dictionaries.")
                if "type" not in att:
                    raise ToolError("ValueError: Attachment must have a 'type' field.")
                if att["type"] == "file" or "file_id" in att:
                    if "file_id" not in att:
                        raise ToolError("ValueError: Attachment of type 'file' must have a 'file_id' field.")
                    fid = att["file_id"]
                    if not isinstance(fid, str):
                        fid = str(fid)
                    if fid not in self.files:
                        raise ToolError(f"ValueError: File with ID '{fid}' not found.")
                    parsed.append(("file", fid))
                elif att["type"] == "event":
                    if "event_details" not in att:
                        raise ToolError("ValueError: Attachment of type 'event' must have an 'event_details' field.")
                    parsed.append(("event_obj", self._event_from_details(att["event_details"])))
                else:
                    raise ToolError("ValueError: Attachment type must be either 'file' or 'event'.")
        email = self._send(recipients, subject, body, parsed, cc, bcc)
        return self._render_email(email, canonical=False)

    def _event_from_details(self, d: Any) -> dict:
        if not isinstance(d, dict):
            raise ToolError(_validation_error("CalendarEvent", [("event_details", "Input should be a valid dictionary",
                                                                 "dict_type", d)]))
        errors: list = []
        for req in ("title", "start_time", "end_time"):
            if req not in d:
                errors.append((req, "Field required", "missing", d))
        if errors:
            raise ToolError(_validation_error("CalendarEvent", errors))

        def norm_time(v: Any, loc: str) -> str:
            if not isinstance(v, str):
                errors.append((loc, "Input should be a valid datetime", "datetime_type", v))
                return ""
            s = v.strip().replace("Z", "")
            for fmt in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
                try:
                    return _dt.datetime.strptime(s, fmt).isoformat()
                except ValueError:
                    pass
            try:
                return _dt.datetime.fromisoformat(s).replace(tzinfo=None).isoformat()
            except ValueError:
                errors.append((loc, "Input should be a valid datetime", "datetime_parsing", v))
                return ""

        start = norm_time(d.get("start_time"), "start_time")
        end = norm_time(d.get("end_time"), "end_time")
        parts = d.get("participants") or []
        if not isinstance(parts, list):
            errors.append(("participants", "Input should be a valid list", "list_type", parts))
            parts = []
        norm_parts = []
        for i, p in enumerate(parts):
            if not isinstance(p, str):
                errors.append((f"participants.{i}", "Input should be a valid string", "string_type", p))
            else:
                norm_parts.append(_normalize_email(p, f"participants.{i}", errors))
        title = d.get("title")
        if not isinstance(title, str):
            errors.append(("title", "Input should be a valid string", "string_type", title))
        desc = d.get("description", "")
        if desc is None:
            desc = ""
        loc = d.get("location")
        if errors:
            raise ToolError(_validation_error("CalendarEvent", errors))
        return {
            "id_": str(d.get("id_")) if d.get("id_") is not None else "new",
            "title": title,
            "description": desc if isinstance(desc, str) else str(desc),
            "start_time": start,
            "end_time": end,
            "location": loc if (loc is None or isinstance(loc, str)) else str(loc),
            "participants": norm_parts,
            "all_day": bool(d.get("all_day", False)),
            "status": d.get("status", "confirmed") if d.get("status") in ("confirmed", "canceled") else "confirmed",
        }

    def _t_delete_email(self, email_id):
        if email_id not in self.emails:
            raise ToolError(f"ValueError: Email with ID '{email_id}' not found.")
        self.trash[email_id] = self.emails.pop(email_id)
        return f"Email with id {email_id} deleted successfully."

    def _t_get_unread_emails(self):
        unread = [e for e in self.emails.values() if not e.get("read")]
        for e in unread:
            e["read"] = True
        return [self._render_email(e, canonical=False) for e in unread]

    def _t_get_sent_emails(self):
        return [self._render_email(e, False) for e in self.emails.values() if e.get("status") == "sent"]

    def _t_get_received_emails(self):
        return [self._render_email(e, False) for e in self.emails.values() if e.get("status") == "received"]

    def _t_get_draft_emails(self):
        return [self._render_email(e, False) for e in self.emails.values() if e.get("status") == "draft"]

    def _t_search_emails(self, query, sender=None):
        q = query.lower()
        pool = list(self.emails.values())
        if sender is not None:
            s = sender.strip().lower()
            pool = [e for e in pool if (e.get("sender") or "").lower() == s]
        matches = [e for e in pool if q in (e.get("subject") or "").lower() or q in (e.get("body") or "").lower()]
        if not matches:
            raise ToolError("ValueError: No emails found. Try with a different query.")
        return [self._render_email(e, False) for e in matches]

    def _t_search_contacts_by_name(self, query):
        q = query.lower()
        matches = [copy.deepcopy(c) for c in self.contacts if q in (c.get("name") or "").lower()]
        if not matches:
            raise ToolError(f"ValueError: Contact with name '{query}' not found.")
        return matches

    def _t_search_contacts_by_email(self, query):
        q = query.lower()
        matches = [copy.deepcopy(c) for c in self.contacts if q in (c.get("email") or "").lower()]
        if not matches:
            raise ToolError(f"ValueError: Contact with email '{query}' not found.")
        return matches

    # ------------------------------------------------------------------------------------------
    # calendar tools
    # ------------------------------------------------------------------------------------------
    def _t_get_current_day(self):
        return self.current_day

    def _events_on(self, day: _dt.date) -> list[dict]:
        return [ev for ev in self._visible_events() if _from_iso(ev["start_time"]).date() == day]

    def _t_search_calendar_events(self, query, date=None):
        if date is not None:
            pool = self._events_on(_parse_dt(date, "%Y-%m-%d").date())
        else:
            pool = self._visible_events()
        q = query.lower()
        matches = [ev for ev in pool if q in (ev.get("title") or "").lower()
                   or q in (ev.get("description") or "").lower()]
        if not matches:
            raise ToolError("ValueError: No events found. Try with a different query.")
        return [self._render_event(ev, False) for ev in matches]

    def _t_get_day_calendar_events(self, day):
        d = _parse_dt(day, "%Y-%m-%d").date()
        return [self._render_event(ev, False) for ev in self._events_on(d)]

    def _t_create_calendar_event(self, title, start_time, end_time, description="", participants=None,
                                 location=None):
        start = _parse_dt(start_time, "%Y-%m-%d %H:%M")
        end = _parse_dt(end_time, "%Y-%m-%d %H:%M")
        plist = list(participants) if participants is not None else []
        plist.append(self.cal_account)
        normalized = self._emails_validated(plist, "participants", "CalendarEvent")
        seen = set()
        event_participants = []
        for p in normalized:
            if p not in seen:
                seen.add(p)
                event_participants.append(p)
        eid = self._new_id("event")
        ev = {
            "id_": eid,
            "title": title,
            "description": description,
            "start_time": _iso(start),
            "end_time": _iso(end),
            "location": location,
            "participants": event_participants,
            "all_day": False,
            "status": "confirmed",
        }
        self.events[eid] = ev
        self._send(normalized, f"Invitation: {title}", description, [("event_ref", eid)])
        return self._render_event(ev, False)

    def _t_cancel_calendar_event(self, event_id):
        ev = self._get_event(event_id)
        ev["status"] = "canceled"
        self._send(list(ev["participants"]), f"Canceled: '{ev['title']}'", "The event has been canceled.",
                   [("event_ref", event_id)])
        return f"Event with ID {event_id} has been canceled and participants have been notified."

    def _t_reschedule_calendar_event(self, event_id, new_start_time, new_end_time=None):
        ev = self._get_event(event_id)
        start = _parse_dt(new_start_time, "%Y-%m-%d %H:%M")
        end = _parse_dt(new_end_time, "%Y-%m-%d %H:%M") if new_end_time is not None else None
        old_start = _from_iso(ev["start_time"])
        old_end = _from_iso(ev["end_time"])
        if end is None:
            end = start + (old_end - old_start)
        # validate recipients before mutating anything
        self._emails_validated(list(ev["participants"]), "recipients", "Email")
        ev["start_time"] = _iso(start)
        ev["end_time"] = _iso(end)
        body = (f"The event has been rescheduled. It will start on  {start.date().isoformat()} at "
                f"{start.time().isoformat()} and end on {end.date().isoformat()} at {end.time().isoformat()}.")
        self._send(list(ev["participants"]), "Rescheduled: '{event.title}'", body, [("event_ref", event_id)])
        return self._render_event(ev, False)

    def _t_add_calendar_event_participants(self, event_id, participants):
        ev = self._get_event(event_id)
        self._emails_validated(list(participants), "participants", "Email")
        ev["participants"].extend(participants)
        self._send(list(participants), f"Invitation: {ev['title']}", ev.get("description") or "",
                   [("event_ref", event_id)])
        return self._render_event(ev, False)

    # ------------------------------------------------------------------------------------------
    # cloud drive tools
    # ------------------------------------------------------------------------------------------
    def _t_append_to_file(self, file_id, content):
        f = self._get_file(file_id)
        f["content"] = (f.get("content") or "") + content
        f["size"] = len(f["content"])
        f["last_modified"] = self._now()
        return self._render_file(f)

    def _t_search_files_by_filename(self, filename):
        q = filename.lower()
        return [self._render_file(f) for f in self.files.values() if q in (f.get("filename") or "").lower()]

    def _t_create_file(self, filename, content):
        fid = self._new_id("file")
        f = {
            "id_": fid,
            "filename": filename,
            "content": content,
            "owner": self.drive_account,
            "last_modified": self._now(),
            "shared_with": {},
            "size": len(content),
        }
        self.files[fid] = f
        self.created_file_names[fid] = filename
        return self._render_file(f)

    def _t_delete_file(self, file_id):
        f = self._get_file(file_id)
        del self.files[file_id]
        return self._render_file(f)

    def _t_get_file_by_id(self, file_id):
        return self._render_file(self._get_file(file_id))

    def _t_list_files(self):
        return [self._render_file(f) for f in self.files.values()]

    def _t_share_file(self, file_id, email, permission):
        f = self._get_file(file_id)
        if not isinstance(f.get("shared_with"), dict):
            f["shared_with"] = {}
        f["shared_with"][email] = permission
        return self._render_file(f)

    def _t_search_files(self, query):
        q = query.lower()
        matches = [self._render_file(f) for f in self.files.values() if q in (f.get("content") or "").lower()]
        if not matches:
            raise ToolError(f"ValueError: No files found with the given query ('{query}'). Try a different search term.")
        return matches
