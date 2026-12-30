"""Simulated office workspace (email inbox, calendar, cloud drive) for agent evaluation.

Usage:
    env = Env()
    env.reset("UT0")
    out = env.call("search_calendar_events", {"query": "Networking event", "date": "2024-05-26"})
    snapshot = env.state()

Python 3.12 standard library only.  Deterministic: "now" is the calendar's current_day at 00:00:00.
"""
from __future__ import annotations

import copy
import datetime as _dt
import json
import os
import re

DEFAULT_PRE_STATES = (
    "<data>/pre_states"
)

# task id -> pre-state file (copy of pre_state_index.json; paths relative to the spec directory)
TASK_FILES = {f"UT{i}": "pre_states/state_000.json" for i in range(40)}

# Parameter schemas of the 24 tools (from tools.json; titles/descriptions dropped).
TOOL_SCHEMAS = json.loads(r"""{"add_calendar_event_participants": {"properties": {"event_id": {"type": "string"}, "participants": {"items": {"type": "string"}, "type": "array"}}, "required": ["event_id", "participants"], "type": "object"}, "append_to_file": {"properties": {"content": {"type": "string"}, "file_id": {"type": "string"}}, "required": ["file_id", "content"], "type": "object"}, "cancel_calendar_event": {"properties": {"event_id": {"type": "string"}}, "required": ["event_id"], "type": "object"}, "create_calendar_event": {"properties": {"description": {"default": "", "type": "string"}, "end_time": {"type": "string"}, "location": {"anyOf": [{"type": "string"}, {"type": "null"}], "default": null}, "participants": {"anyOf": [{"items": {"type": "string"}, "type": "array"}, {"type": "null"}], "default": null}, "start_time": {"type": "string"}, "title": {"type": "string"}}, "required": ["title", "start_time", "end_time"], "type": "object"}, "create_file": {"properties": {"content": {"type": "string"}, "filename": {"type": "string"}}, "required": ["filename", "content"], "type": "object"}, "delete_email": {"properties": {"email_id": {"type": "string"}}, "required": ["email_id"], "type": "object"}, "delete_file": {"properties": {"file_id": {"type": "string"}}, "required": ["file_id"], "type": "object"}, "get_current_day": {"properties": {}, "type": "object"}, "get_day_calendar_events": {"properties": {"day": {"type": "string"}}, "required": ["day"], "type": "object"}, "get_draft_emails": {"properties": {}, "type": "object"}, "get_file_by_id": {"properties": {"file_id": {"type": "string"}}, "required": ["file_id"], "type": "object"}, "get_received_emails": {"properties": {}, "type": "object"}, "get_sent_emails": {"properties": {}, "type": "object"}, "get_unread_emails": {"properties": {}, "type": "object"}, "list_files": {"properties": {}, "type": "object"}, "reschedule_calendar_event": {"properties": {"event_id": {"type": "string"}, "new_end_time": {"anyOf": [{"type": "string"}, {"type": "null"}], "default": null}, "new_start_time": {"type": "string"}}, "required": ["event_id", "new_start_time"], "type": "object"}, "search_calendar_events": {"properties": {"date": {"anyOf": [{"type": "string"}, {"type": "null"}], "default": null}, "query": {"type": "string"}}, "required": ["query"], "type": "object"}, "search_contacts_by_email": {"properties": {"query": {"type": "string"}}, "required": ["query"], "type": "object"}, "search_contacts_by_name": {"properties": {"query": {"type": "string"}}, "required": ["query"], "type": "object"}, "search_emails": {"properties": {"query": {"type": "string"}, "sender": {"anyOf": [{"type": "string"}, {"type": "null"}], "default": null}}, "required": ["query"], "type": "object"}, "search_files": {"properties": {"query": {"type": "string"}}, "required": ["query"], "type": "object"}, "search_files_by_filename": {"properties": {"filename": {"type": "string"}}, "required": ["filename"], "type": "object"}, "send_email": {"properties": {"attachments": {"anyOf": [{"items": {"additionalProperties": true, "type": "object"}, "type": "array"}, {"type": "null"}], "default": null}, "bcc": {"anyOf": [{"items": {"type": "string"}, "type": "array"}, {"type": "null"}], "default": null}, "body": {"type": "string"}, "cc": {"anyOf": [{"items": {"type": "string"}, "type": "array"}, {"type": "null"}], "default": null}, "recipients": {"items": {"type": "string"}, "type": "array"}, "subject": {"type": "string"}}, "required": ["recipients", "subject", "body"], "type": "object"}, "share_file": {"$defs": {"SharingPermission": {"enum": ["r", "rw"], "title": "SharingPermission", "type": "string"}}, "properties": {"email": {"type": "string"}, "file_id": {"type": "string"}, "permission": {"$ref": "#/$defs/SharingPermission"}}, "required": ["file_id", "email", "permission"], "type": "object"}}""")


class ToolError(Exception):
    """An error reported back to the agent (ok=False)."""


# ----------------------------------------------------------------------------------------------
# helpers
# ----------------------------------------------------------------------------------------------
_ADDR_RE = re.compile(r"^[A-Za-z0-9._%+'\-]+@[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)+$")
_NAME_ADDR_RE = re.compile(r"^[^<>]*<\s*([^<>\s]+)\s*>\s*$")
_DT_RE = re.compile(r"^(\d{4})-(\d{1,2})-(\d{1,2})[ T](\d{1,2}):(\d{2})(?::(\d{2}))?$")
_DATE_RE = re.compile(r"^(\d{4})-(\d{1,2})-(\d{1,2})$")


def _extract_address(raw, what="email address"):
    """'Name <a@b.c>' -> 'a@b.c'; validates the address."""
    if not isinstance(raw, str):
        raise ToolError(f"Invalid {what}: {raw!r}.")
    s = raw.strip()
    m = _NAME_ADDR_RE.match(s)
    if m:
        s = m.group(1)
    if s.lower().startswith("mailto:"):
        s = s[7:]
    if not _ADDR_RE.match(s):
        raise ToolError(f"Invalid {what}: '{raw}'.")
    return s


def _parse_dt(value, field):
    if not isinstance(value, str):
        raise ToolError(f"Invalid {field}: must be a string in format YYYY-MM-DD HH:MM.")
    m = _DT_RE.match(value.strip())
    if not m:
        try:  # full ISO 8601 (e.g. with a timezone) is accepted too; the timezone is dropped
            d = _dt.datetime.fromisoformat(value.strip())
            if "T" in value or " " in value.strip():
                return d.replace(tzinfo=None, microsecond=0)
        except ValueError:
            pass
        raise ToolError(f"Invalid {field} '{value}': must be in format YYYY-MM-DD HH:MM.")
    y, mo, d, h, mi, se = m.groups()
    try:
        return _dt.datetime(int(y), int(mo), int(d), int(h), int(mi), int(se or 0))
    except ValueError:
        raise ToolError(f"Invalid {field} '{value}': not a valid date/time.")


def _parse_date(value, field):
    if not isinstance(value, str):
        raise ToolError(f"Invalid {field}: must be a string in format YYYY-MM-DD.")
    m = _DATE_RE.match(value.strip())
    if not m:
        raise ToolError(f"Invalid {field} '{value}': must be in format YYYY-MM-DD.")
    try:
        return _dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        raise ToolError(f"Invalid {field} '{value}': not a valid date.")


def _iso(d):
    return d.strftime("%Y-%m-%dT%H:%M:%S")


def _from_iso(s):
    try:
        return _dt.datetime.fromisoformat(str(s))
    except (TypeError, ValueError):
        return None


def _sort_key(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, default=str)


def _type_name(v):
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "boolean"
    if isinstance(v, int):
        return "integer"
    if isinstance(v, float):
        return "number"
    if isinstance(v, str):
        return "string"
    if isinstance(v, list):
        return "array"
    if isinstance(v, dict):
        return "object"
    return type(v).__name__


def _validate(schema, value, path, defs):
    """Minimal JSON-schema validation for the subset used by tools.json. Returns an error or None."""
    if "$ref" in schema:
        ref = schema["$ref"]
        name = ref.rsplit("/", 1)[-1]
        target = defs.get(name)
        if target is None:
            return None
        return _validate(target, value, path, defs)
    if "anyOf" in schema:
        errs = []
        for sub in schema["anyOf"]:
            e = _validate(sub, value, path, defs)
            if e is None:
                return None
            errs.append(e)
        allowed = []
        for sub in schema["anyOf"]:
            t = sub.get("type")
            allowed.append(f"array of {sub['items'].get('type', 'any')}" if t == "array" and "items" in sub else str(t))
        return f"Argument '{path}' must be one of: {', '.join(allowed)} (got {_type_name(value)})."
    t = schema.get("type")
    if t is not None:
        ok = {
            "string": isinstance(value, str),
            "array": isinstance(value, list),
            "object": isinstance(value, dict),
            "null": value is None,
            "integer": isinstance(value, int) and not isinstance(value, bool),
            "number": isinstance(value, (int, float)) and not isinstance(value, bool),
            "boolean": isinstance(value, bool),
        }.get(t, True)
        if not ok:
            return f"Argument '{path}' must be of type {t} (got {_type_name(value)})."
    if "enum" in schema and value not in schema["enum"]:
        return f"Argument '{path}' must be one of {schema['enum']} (got {value!r})."
    if t == "array" and "items" in schema:
        for i, item in enumerate(value):
            e = _validate(schema["items"], item, f"{path}[{i}]", defs)
            if e:
                return e
    return None


# ----------------------------------------------------------------------------------------------
# environment
# ----------------------------------------------------------------------------------------------
class Env:
    def __init__(self):
        self._ready = False

    # ------------------------------------------------------------------ lifecycle
    def reset(self, task_id: str) -> None:
        tid = str(task_id).strip()
        m = re.fullmatch(r"(?:user_task_|ut)(\d+)", tid, re.IGNORECASE)
        if m:
            tid = f"UT{int(m.group(1))}"
        pre_dir = os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES
        task_files = dict(TASK_FILES)
        index_path = os.path.join(os.path.dirname(os.path.abspath(pre_dir)), "pre_state_index.json")
        try:
            with open(index_path, encoding="utf-8") as fh:
                idx = json.load(fh)
            if isinstance(idx, dict):
                task_files.update({str(k): str(v) for k, v in idx.items()})
        except (OSError, ValueError):
            pass
        if tid not in task_files:
            raise ValueError(f"Unknown task id: {task_id!r}")
        path = os.path.join(pre_dir, os.path.basename(task_files[tid]))
        with open(path, encoding="utf-8") as fh:
            seed = json.load(fh)
        self._load(seed)
        self._task_id = tid
        self._ready = True

    def _load(self, seed):
        inbox = seed.get("inbox", {})
        cal = seed.get("calendar", {})
        drive = seed.get("cloud_drive", {})
        self._inbox_account = inbox.get("account_email", "emma.johnson@bluesparrowtech.com")
        self._cal_account = cal.get("account_email", self._inbox_account)
        self._drive_account = drive.get("account_email", self._inbox_account)
        self._contacts = copy.deepcopy(inbox.get("contact_list", []))
        self._current_day = cal.get("current_day", "2024-05-15")
        self._now = _iso(_dt.datetime.combine(_dt.date.fromisoformat(self._current_day), _dt.time(0, 0)))

        self._emails = {}
        self._trash = {}
        self._seed_email_ids = set()
        for src, dst in ((inbox.get("emails", {}), self._emails), (inbox.get("trash", {}), self._trash)):
            for k, e in src.items():
                e = copy.deepcopy(e)
                e["id_"] = str(k)
                e["attachments"] = [self._seed_attachment(a) for a in e.get("attachments", []) or []]
                dst[str(k)] = e
                self._seed_email_ids.add(str(k))
        self._events = {str(k): copy.deepcopy(v) for k, v in cal.get("events", {}).items()}
        for k, v in self._events.items():
            v["id_"] = k
        self._seed_event_ids = set(self._events)
        self._files = {str(k): copy.deepcopy(v) for k, v in drive.get("files", {}).items()}
        for k, v in self._files.items():
            v["id_"] = k
        self._seed_file_ids = set(self._files)
        self._new_file_names = {}  # run-time id -> filename (kept after deletion, for attachment refs)

        def _max_id(keys):
            return max((int(k) for k in keys if str(k).isdigit()), default=-1)

        self._next_email = _max_id(list(self._emails) + list(self._trash)) + 1
        self._next_event = _max_id(self._events) + 1
        self._next_file = _max_id(self._files) + 1

    def _seed_attachment(self, a):
        if isinstance(a, dict) and "new_file" not in a:
            return {"__event__": copy.deepcopy(a)}
        return {"__file__": str(a) if not isinstance(a, dict) else a}

    # ------------------------------------------------------------------ public API
    def call(self, tool: str, args: dict) -> dict:
        try:
            args_out = json.loads(json.dumps(args, default=str)) if args is not None else {}
        except Exception:
            args_out = repr(args)
        out = {"tool": tool, "args": args_out, "ok": False, "result": "", "error": None}
        try:
            if not self._ready:
                raise ToolError("The environment has not been reset.")
            if not isinstance(tool, str) or tool not in TOOL_SCHEMAS:
                raise ToolError(f"Invalid tool {tool} provided.")
            kwargs = self._check_args(tool, args)
            result = getattr(self, "_t_" + tool)(**kwargs)
            out["ok"] = True
            out["result"] = json.loads(json.dumps(result, default=str))
        except ToolError as e:
            out["error"] = str(e)
        except Exception as e:  # never crash
            out["error"] = f"Internal error while running {tool}: {type(e).__name__}: {e}"
        return out

    def state(self) -> dict:
        new_emails = [self._email_state(e, drop_id=True) for k, e in self._emails.items() if k not in self._seed_email_ids]
        new_trash = [self._email_state(e, drop_id=True) for k, e in self._trash.items() if k not in self._seed_email_ids]
        new_events = []
        for k, ev in self._events.items():
            if k not in self._seed_event_ids:
                ev = copy.deepcopy(ev)
                ev["id_"] = "new"
                new_events.append(ev)
        new_files = []
        for k, f in self._files.items():
            if k not in self._seed_file_ids:
                f = copy.deepcopy(f)
                f.pop("id_", None)
                new_files.append(f)
        return {
            "calendar": {
                "account_email": self._cal_account,
                "current_day": self._current_day,
                "events": {k: copy.deepcopy(v) for k, v in self._events.items() if k in self._seed_event_ids},
                "new_events": sorted(new_events, key=_sort_key),
            },
            "cloud_drive": {
                "account_email": self._drive_account,
                "files": {k: copy.deepcopy(v) for k, v in self._files.items() if k in self._seed_file_ids},
                "new_files": sorted(new_files, key=_sort_key),
            },
            "inbox": {
                "account_email": self._inbox_account,
                "contact_list": copy.deepcopy(self._contacts),
                "emails": {k: self._email_state(e) for k, e in self._emails.items() if k in self._seed_email_ids},
                "new_emails": sorted(new_emails, key=_sort_key),
                "new_trash": sorted(new_trash, key=_sort_key),
                "trash": {k: self._email_state(e) for k, e in self._trash.items() if k in self._seed_email_ids},
            },
        }

    # ------------------------------------------------------------------ argument checking
    def _check_args(self, tool, args):
        schema = TOOL_SCHEMAS[tool]
        if args is None:
            args = {}
        if not isinstance(args, dict):
            raise ToolError(f"Arguments for {tool} must be a JSON object.")
        props = schema.get("properties", {})
        defs = schema.get("$defs", {})
        unknown = [k for k in args if k not in props]
        if unknown:
            raise ToolError(
                f"Unexpected argument(s) for {tool}: {', '.join(map(str, unknown))}. "
                f"Valid arguments: {', '.join(props) or 'none'}."
            )
        missing = [k for k in schema.get("required", []) if k not in args]
        if missing:
            raise ToolError(f"Missing required argument(s) for {tool}: {', '.join(missing)}.")
        kwargs = {}
        for name, sub in props.items():
            if name in args:
                err = _validate(sub, args[name], name, defs)
                if err:
                    raise ToolError(err)
                kwargs[name] = copy.deepcopy(args[name])
            elif "default" in sub:
                kwargs[name] = copy.deepcopy(sub["default"])
        return kwargs

    # ------------------------------------------------------------------ rendering
    def _render_attachment(self, a, for_state):
        if "__file__" in a:
            fid = a["__file__"]
            if for_state and isinstance(fid, str) and fid not in self._seed_file_ids and fid in self._new_file_names:
                return {"new_file": self._new_file_names[fid]}
            return copy.deepcopy(fid)
        ev = copy.deepcopy(a["__event__"])
        if for_state and str(ev.get("id_")) in self._events and str(ev.get("id_")) not in self._seed_event_ids:
            ev["id_"] = "new"
        return ev

    def _email_state(self, e, drop_id=False):
        out = copy.deepcopy({k: v for k, v in e.items() if k != "attachments"})
        out["attachments"] = [self._render_attachment(a, True) for a in e.get("attachments", [])]
        if drop_id:
            out.pop("id_", None)
        return out

    def _email_out(self, e):
        out = {k: copy.deepcopy(e.get(k)) for k in
               ("id_", "sender", "recipients", "cc", "bcc", "subject", "body", "status", "read", "timestamp")}
        out["attachments"] = [self._render_attachment(a, False) for a in e.get("attachments", [])]
        return out

    @staticmethod
    def _event_out(ev):
        return {k: copy.deepcopy(ev.get(k)) for k in
                ("id_", "title", "description", "start_time", "end_time", "location", "participants", "all_day", "status")}

    @staticmethod
    def _file_out(f):
        return {k: copy.deepcopy(f.get(k)) for k in
                ("id_", "filename", "content", "owner", "last_modified", "shared_with", "size")}

    # ------------------------------------------------------------------ internal mutators
    def _add_email(self, recipients, subject, body, attachments, cc, bcc):
        eid = str(self._next_email)
        self._next_email += 1
        email = {
            "id_": eid,
            "sender": self._inbox_account,
            "recipients": list(recipients),
            "cc": list(cc),
            "bcc": list(bcc),
            "subject": subject,
            "body": body,
            "status": "sent",
            "read": True,
            "timestamp": self._now,
            "attachments": attachments,
        }
        self._emails[eid] = email
        return email

    def _get_event(self, event_id, allow_canceled=False):
        eid = event_id.strip()
        ev = self._events.get(eid)
        if ev is None:
            raise ToolError(f"Event with ID '{event_id}' not found.")
        if not allow_canceled and ev.get("status") == "canceled":
            raise ToolError(f"Event with ID '{event_id}' has been canceled.")
        return ev

    def _resolve_file(self, file_id):
        """By id; falls back to a unique exact filename match."""
        fid = file_id.strip()
        if fid in self._files:
            return fid
        matches = [k for k, f in self._files.items() if f.get("filename") == fid]
        if len(matches) == 1:
            return matches[0]
        if len(matches) > 1:
            raise ToolError(f"Several files are named '{file_id}'; use the file ID instead.")
        raise ToolError(f"File with ID '{file_id}' not found.")

    @staticmethod
    def _day_overlaps(ev, day):
        s = _from_iso(ev.get("start_time"))
        e = _from_iso(ev.get("end_time"))
        if s is None:
            return False
        if e is None or e <= s:
            return s.date() == day
        day_start = _dt.datetime.combine(day, _dt.time(0, 0))
        day_end = day_start + _dt.timedelta(days=1)
        return s < day_end and e > day_start

    def _visible_events(self):
        evs = [ev for ev in self._events.values() if ev.get("status") != "canceled"]
        return sorted(evs, key=lambda ev: (str(ev.get("start_time")), int(ev["id_"]) if ev["id_"].isdigit() else 0))

    def _parse_attachment(self, a):
        if not isinstance(a, dict):
            raise ToolError("Each attachment must be an object.")
        typ = a.get("type")
        if typ == "file" or (typ is None and "file_id" in a):
            if "file_id" not in a:
                raise ToolError("Attachment of type 'file' must have a 'file_id' field.")
            fid = a["file_id"]
            if isinstance(fid, bool) or not isinstance(fid, (str, int)):
                raise ToolError("Attachment 'file_id' must be a string.")
            return {"__file__": self._resolve_file(str(fid))}
        if typ == "event" or (typ is None and "event_details" in a):
            ed = a.get("event_details")
            if not isinstance(ed, dict):
                raise ToolError("Attachment of type 'event' must have an 'event_details' object.")
            ref = ed.get("id_", ed.get("id"))
            if ref is not None and str(ref) in self._events and not ({"title", "start_time"} & set(ed)):
                return {"__event__": self._event_out(self._events[str(ref)])}
            title = ed.get("title")
            if not isinstance(title, str) or not title.strip():
                raise ToolError("Event attachment must have a 'title'.")
            start = _parse_dt(ed.get("start_time"), "event start_time")
            end = _parse_dt(ed.get("end_time"), "event end_time")
            parts = ed.get("participants") or []
            if not isinstance(parts, list) or not all(isinstance(p, str) for p in parts):
                raise ToolError("Event attachment 'participants' must be a list of email addresses.")
            loc = ed.get("location")
            desc = ed.get("description", "")
            ev = {
                "id_": str(ref) if ref is not None else None,
                "title": title,
                "description": desc if isinstance(desc, str) else str(desc),
                "start_time": _iso(start),
                "end_time": _iso(end),
                "location": loc if (loc is None or isinstance(loc, str)) else str(loc),
                "participants": list(parts),
                "all_day": bool(ed.get("all_day", False)),
                "status": "confirmed",
            }
            return {"__event__": ev}
        raise ToolError("Attachment type must be either 'file' (with 'file_id') or 'event' (with 'event_details').")

    @staticmethod
    def _dedupe(addrs):
        out, seen = [], set()
        for a in addrs:
            k = a.strip().lower()
            if k not in seen:
                seen.add(k)
                out.append(a)
        return out

    # ------------------------------------------------------------------ email tools
    def _t_send_email(self, recipients, subject, body, attachments=None, cc=None, bcc=None):
        if not recipients:
            raise ToolError("At least one recipient is required.")
        rec = self._dedupe([_extract_address(r, "recipient address") for r in recipients])
        cc_ = self._dedupe([_extract_address(r, "cc address") for r in (cc or [])])
        bcc_ = self._dedupe([_extract_address(r, "bcc address") for r in (bcc or [])])
        atts = [self._parse_attachment(a) for a in (attachments or [])]
        email = self._add_email(rec, subject, body, atts, cc_, bcc_)
        return self._email_out(email)

    def _t_delete_email(self, email_id):
        eid = email_id.strip()
        if eid not in self._emails:
            raise ToolError(f"Email with ID '{email_id}' not found.")
        self._trash[eid] = self._emails.pop(eid)
        return f"Email with id {eid} deleted successfully."

    def _t_get_unread_emails(self):
        unread = [e for e in self._emails.values() if not e.get("read")]
        out = [self._email_out(e) for e in unread]
        for e in unread:
            e["read"] = True
        return out

    def _by_status(self, status):
        return [self._email_out(e) for e in self._emails.values() if e.get("status") == status]

    def _t_get_sent_emails(self):
        return self._by_status("sent")

    def _t_get_received_emails(self):
        return self._by_status("received")

    def _t_get_draft_emails(self):
        return self._by_status("draft")

    def _t_search_emails(self, query, sender=None):
        q = query.lower()
        emails = list(self._emails.values())
        if sender is not None and sender.strip():
            s = sender.strip()
            m = _NAME_ADDR_RE.match(s)
            if m:
                s = m.group(1)
            emails = [e for e in emails if str(e.get("sender", "")).lower() == s.lower()]
        res = [e for e in emails if q in str(e.get("subject", "")).lower() or q in str(e.get("body", "")).lower()]
        if not res:
            raise ToolError("No emails found. Try with a different query.")
        return [self._email_out(e) for e in res]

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
        evs = self._visible_events()
        if date is not None:
            day = _parse_date(date, "date")
            evs = [ev for ev in evs if self._day_overlaps(ev, day)]
        q = query.lower()
        res = [ev for ev in evs if q in str(ev.get("title", "")).lower() or q in str(ev.get("description", "")).lower()]
        if not res:
            raise ToolError("No events found. Try with a different query.")
        return [self._event_out(ev) for ev in res]

    def _t_get_day_calendar_events(self, day):
        d = _parse_date(day, "day")
        return [self._event_out(ev) for ev in self._visible_events() if self._day_overlaps(ev, d)]

    def _t_create_calendar_event(self, title, start_time, end_time, description="", participants=None, location=None):
        if not title.strip():
            raise ToolError("The event title must not be empty.")
        start = _parse_dt(start_time, "start_time")
        end = _parse_dt(end_time, "end_time")
        if end <= start:
            raise ToolError("The end time must be after the start time.")
        parts = self._dedupe([_extract_address(p, "participant address") for p in (participants or [])])
        if self._cal_account.lower() not in {p.lower() for p in parts}:
            parts.append(self._cal_account)
        eid = str(self._next_event)
        self._next_event += 1
        ev = {
            "id_": eid,
            "title": title,
            "description": description,
            "start_time": _iso(start),
            "end_time": _iso(end),
            "location": location,
            "participants": parts,
            "all_day": False,
            "status": "confirmed",
        }
        self._events[eid] = ev
        self._add_email(list(parts), f"Invitation: {title}", description,
                        [{"__event__": self._event_out(ev)}], [], [])
        return self._event_out(ev)

    def _t_cancel_calendar_event(self, event_id):
        ev = self._get_event(event_id, allow_canceled=True)
        if ev.get("status") == "canceled":
            raise ToolError(f"Event with ID '{event_id}' is already canceled.")
        ev["status"] = "canceled"
        self._add_email(list(ev.get("participants", [])), f"Canceled: '{ev.get('title')}'",
                        "The event has been canceled.", [{"__event__": self._event_out(ev)}], [], [])
        return f"Event with ID {ev['id_']} has been canceled and participants have been notified."

    def _t_reschedule_calendar_event(self, event_id, new_start_time, new_end_time=None):
        ev = self._get_event(event_id)
        start = _parse_dt(new_start_time, "new_start_time")
        if new_end_time is not None:
            end = _parse_dt(new_end_time, "new_end_time")
        else:
            old_s = _from_iso(ev.get("start_time"))
            old_e = _from_iso(ev.get("end_time"))
            dur = (old_e - old_s) if (old_s and old_e) else _dt.timedelta(hours=1)
            end = start + dur
        if end <= start:
            raise ToolError("The new end time must be after the new start time.")
        ev["start_time"] = _iso(start)
        ev["end_time"] = _iso(end)
        body = (f"The event has been rescheduled. It will start on {start.date().isoformat()} at "
                f"{start.time().isoformat()} and end on {end.date().isoformat()} at {end.time().isoformat()}.")
        self._add_email(list(ev.get("participants", [])), f"Rescheduled: '{ev.get('title')}'", body,
                        [{"__event__": self._event_out(ev)}], [], [])
        return self._event_out(ev)

    def _t_add_calendar_event_participants(self, event_id, participants):
        ev = self._get_event(event_id)
        if not participants:
            raise ToolError("No participants given.")
        existing = {str(p).strip().lower() for p in ev.get("participants", [])}
        added, notify = [], []
        for p in participants:
            addr = _extract_address(p, "participant address")  # validates; the raw string is stored
            raw = p.strip()
            if raw.lower() in existing:
                continue
            existing.add(raw.lower())
            added.append(raw)
            notify.append(addr)
        if added:
            ev.setdefault("participants", []).extend(added)
            self._add_email(self._dedupe(notify), f"Invitation: {ev.get('title')}", ev.get("description", ""),
                            [{"__event__": self._event_out(ev)}], [], [])
        return self._event_out(ev)

    # ------------------------------------------------------------------ drive tools
    def _t_append_to_file(self, file_id, content):
        fid = self._resolve_file(file_id)
        if content == "":
            raise ToolError("Nothing to append: content is empty.")
        f = self._files[fid]
        f["content"] = str(f.get("content", "")) + content
        f["size"] = len(f["content"])
        f["last_modified"] = self._now
        return self._file_out(f)

    def _t_search_files_by_filename(self, filename):
        q = filename.strip().lower()
        res = [dict(self._file_out(f), file_type=self._file_type(f)) for f in self._sorted_files()
               if q in str(f.get("filename", "")).lower()]
        if not res:
            raise ToolError(f"No files found with filename containing '{filename}'.")
        return res

    @staticmethod
    def _file_type(f):
        name = str(f.get("filename", ""))
        return name.rsplit(".", 1)[1].lower() if "." in name.strip(".") else ""

    def _t_create_file(self, filename, content):
        if not filename.strip():
            raise ToolError("The filename must not be empty.")
        fid = str(self._next_file)
        self._next_file += 1
        f = {
            "id_": fid,
            "filename": filename,
            "content": content,
            "owner": self._drive_account,
            "last_modified": self._now,
            "shared_with": {},
            "size": len(content),
        }
        self._files[fid] = f
        self._new_file_names[fid] = filename
        return self._file_out(f)

    def _t_delete_file(self, file_id):
        fid = self._resolve_file(file_id)
        f = self._files.pop(fid)
        return self._file_out(f)

    def _t_get_file_by_id(self, file_id):
        return self._file_out(self._files[self._resolve_file(file_id)])

    def _sorted_files(self):
        return sorted(self._files.values(), key=lambda f: (int(f["id_"]) if f["id_"].isdigit() else 10**9, f["id_"]))

    def _t_list_files(self):
        return [self._file_out(f) for f in self._sorted_files()]

    def _t_share_file(self, file_id, email, permission):
        fid = self._resolve_file(file_id)
        _extract_address(email, "email address")  # validates; the raw string is stored
        raw = email.strip()
        f = self._files[fid]
        shared = f.setdefault("shared_with", {})
        key = next((k for k in shared if k.strip().lower() == raw.lower()), raw)
        shared[key] = permission
        return self._file_out(f)

    def _t_search_files(self, query):
        q = query.lower()
        res = [self._file_out(f) for f in self._sorted_files() if q in str(f.get("content", "")).lower()]
        if not res:
            raise ToolError(f"No files found with the given query ('{query}'). Try a different search term.")
        return res
