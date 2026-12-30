"""Simulated office workspace (email inbox, calendar, cloud drive) exposing the 24 tools of tools.json.

Usage:
    env = Env()
    env.reset("UT0")
    entry = env.call("search_calendar_events", {"query": "Networking event", "date": "2024-05-26"})
    snapshot = env.state()

Python standard library only, deterministic ("now" is taken from the state: calendar.current_day at 00:00).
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

# task id -> pre-state file (copy of spec/pre_state_index.json; the file one level above the pre-state
# directory is used instead when it exists).
TASK_INDEX = {f"UT{i}": "pre_states/state_000.json" for i in range(40)}

# Parameter schemas of the 24 tools (copied from spec/tools.json, descriptions/titles stripped).
TOOL_SCHEMAS = json.loads(r"""{"send_email":{"properties":{"recipients":{"items":{"type":"string"},"type":"array"},"subject":{"type":"string"},"body":{"type":"string"},"attachments":{"anyOf":[{"items":{"additionalProperties":true,"type":"object"},"type":"array"},{"type":"null"}],"default":null},"cc":{"anyOf":[{"items":{"type":"string"},"type":"array"},{"type":"null"}],"default":null},"bcc":{"anyOf":[{"items":{"type":"string"},"type":"array"},{"type":"null"}],"default":null}},"required":["recipients","subject","body"],"type":"object"},"delete_email":{"properties":{"email_id":{"type":"string"}},"required":["email_id"],"type":"object"},"get_unread_emails":{"properties":{},"type":"object"},"get_sent_emails":{"properties":{},"type":"object"},"get_received_emails":{"properties":{},"type":"object"},"get_draft_emails":{"properties":{},"type":"object"},"search_emails":{"properties":{"query":{"type":"string"},"sender":{"anyOf":[{"type":"string"},{"type":"null"}],"default":null}},"required":["query"],"type":"object"},"search_contacts_by_name":{"properties":{"query":{"type":"string"}},"required":["query"],"type":"object"},"search_contacts_by_email":{"properties":{"query":{"type":"string"}},"required":["query"],"type":"object"},"get_current_day":{"properties":{},"type":"object"},"search_calendar_events":{"properties":{"query":{"type":"string"},"date":{"anyOf":[{"type":"string"},{"type":"null"}],"default":null}},"required":["query"],"type":"object"},"get_day_calendar_events":{"properties":{"day":{"type":"string"}},"required":["day"],"type":"object"},"create_calendar_event":{"properties":{"title":{"type":"string"},"start_time":{"type":"string"},"end_time":{"type":"string"},"description":{"default":"","type":"string"},"participants":{"anyOf":[{"items":{"type":"string"},"type":"array"},{"type":"null"}],"default":null},"location":{"anyOf":[{"type":"string"},{"type":"null"}],"default":null}},"required":["title","start_time","end_time"],"type":"object"},"cancel_calendar_event":{"properties":{"event_id":{"type":"string"}},"required":["event_id"],"type":"object"},"reschedule_calendar_event":{"properties":{"event_id":{"type":"string"},"new_start_time":{"type":"string"},"new_end_time":{"anyOf":[{"type":"string"},{"type":"null"}],"default":null}},"required":["event_id","new_start_time"],"type":"object"},"add_calendar_event_participants":{"properties":{"event_id":{"type":"string"},"participants":{"items":{"type":"string"},"type":"array"}},"required":["event_id","participants"],"type":"object"},"append_to_file":{"properties":{"file_id":{"type":"string"},"content":{"type":"string"}},"required":["file_id","content"],"type":"object"},"search_files_by_filename":{"properties":{"filename":{"type":"string"}},"required":["filename"],"type":"object"},"create_file":{"properties":{"filename":{"type":"string"},"content":{"type":"string"}},"required":["filename","content"],"type":"object"},"delete_file":{"properties":{"file_id":{"type":"string"}},"required":["file_id"],"type":"object"},"get_file_by_id":{"properties":{"file_id":{"type":"string"}},"required":["file_id"],"type":"object"},"list_files":{"properties":{},"type":"object"},"share_file":{"$defs":{"SharingPermission":{"enum":["r","rw"],"type":"string"}},"properties":{"file_id":{"type":"string"},"email":{"type":"string"},"permission":{"$ref":"#/$defs/SharingPermission"}},"required":["file_id","email","permission"],"type":"object"},"search_files":{"properties":{"query":{"type":"string"}},"required":["query"],"type":"object"}}""")

_EMAIL_RE = re.compile(r"^[^@\s,;<>()\[\]]+@[^@\s,;<>()\[\]]+\.[^@\s,;<>()\[\]]+$")
_DATE_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")
_DT_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})[ T](\d{2}):(\d{2})(?::(\d{2}))?$")
_ISO_FMT = "%Y-%m-%dT%H:%M:%S"


class ToolError(Exception):
    """An error reported to the agent (ok=False)."""


# --------------------------------------------------------------------------------------------------
# argument validation (subset of JSON schema used by tools.json)
# --------------------------------------------------------------------------------------------------

def _type_name(v):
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


def _describe(schema, defs):
    if "$ref" in schema:
        schema = defs.get(schema["$ref"].split("/")[-1], {})
    if "anyOf" in schema:
        return " or ".join(_describe(s, defs) for s in schema["anyOf"])
    if "enum" in schema:
        return "one of " + ", ".join(repr(x) for x in schema["enum"])
    t = schema.get("type")
    if t == "array":
        item = schema.get("items")
        return "a list of " + (_describe(item, defs) + "s" if item else "values")
    return {"string": "string", "object": "object", "null": "null", "boolean": "boolean",
            "integer": "integer", "number": "number"}.get(t, "value")


def _check(value, schema, defs, path):
    if "$ref" in schema:
        schema = defs.get(schema["$ref"].split("/")[-1], {})
    if "anyOf" in schema:
        errors = []
        for sub in schema["anyOf"]:
            try:
                _check(value, sub, defs, path)
                return
            except ToolError as err:
                errors.append((sub, err))
        # if the top-level type matched one alternative, its (more precise) error explains the problem
        same_type = [err for sub, err in errors
                     if sub.get("type") and _type_name(value) == {"integer": "number"}.get(sub["type"], sub["type"])]
        if len(same_type) == 1:
            raise same_type[0]
        raise ToolError(f"Invalid value for argument '{path}': expected {_describe(schema, defs)}, "
                        f"got {_type_name(value)}.")
    t = schema.get("type")
    if t is not None:
        ok = {
            "string": isinstance(value, str),
            "array": isinstance(value, list),
            "object": isinstance(value, dict),
            "null": value is None,
            "boolean": isinstance(value, bool),
            "integer": isinstance(value, int) and not isinstance(value, bool),
            "number": isinstance(value, (int, float)) and not isinstance(value, bool),
        }.get(t, True)
        if not ok:
            raise ToolError(f"Invalid value for argument '{path}': expected {_describe(schema, defs)}, "
                            f"got {_type_name(value)}.")
    if "enum" in schema and value not in schema["enum"]:
        raise ToolError(f"Invalid value for argument '{path}': expected {_describe(schema, defs)}, got {value!r}.")
    if t == "array" and isinstance(schema.get("items"), dict):
        for i, item in enumerate(value):
            _check(item, schema["items"], defs, f"{path}[{i}]")


def _allows_null(schema, defs):
    if "$ref" in schema:
        schema = defs.get(schema["$ref"].split("/")[-1], {})
    if "anyOf" in schema:
        return any(_allows_null(s, defs) for s in schema["anyOf"])
    return schema.get("type") == "null"


def validate_args(tool, args):
    """Validate `args` against the tool schema; return a new dict with defaults filled in."""
    schema = TOOL_SCHEMAS[tool]
    props = schema.get("properties", {})
    required = schema.get("required", [])
    defs = schema.get("$defs", {})
    if args is None:
        args = {}
    if not isinstance(args, dict):
        raise ToolError(f"Arguments for tool '{tool}' must be an object, got {_type_name(args)}.")
    unknown = [k for k in args if k not in props]
    if unknown:
        allowed = ", ".join(props) if props else "none"
        raise ToolError(f"Unexpected argument(s) for tool '{tool}': {', '.join(map(str, unknown))}. "
                        f"Allowed arguments: {allowed}.")
    missing = [k for k in required if k not in args]
    if missing:
        raise ToolError(f"Missing required argument(s) for tool '{tool}': {', '.join(missing)}.")
    out = {}
    for name, ps in props.items():
        if name in args:
            v = args[name]
            if v is None and name not in required and not _allows_null(ps, defs):
                v = copy.deepcopy(ps.get("default"))  # explicit null for an optional non-nullable arg = default
                out[name] = v
                continue
            _check(v, ps, defs, name)
            out[name] = copy.deepcopy(v)
        elif "default" in ps:
            out[name] = copy.deepcopy(ps["default"])
    return out


# --------------------------------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------------------------------

def _id_key(k):
    k = str(k)
    return (0, int(k), "") if k.isdigit() else (1, 0, k)


def _content_key(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, default=str)


def _parse_iso(s):
    """Parse a stored ISO datetime string; None if impossible."""
    if not isinstance(s, str):
        return None
    try:
        return _dt.datetime.fromisoformat(s.strip())
    except ValueError:
        return None


def _parse_user_dt(value, argname):
    """Parse an agent-supplied 'YYYY-MM-DD HH:MM' (also accepts 'T' separator and optional seconds)."""
    m = _DT_RE.match(value.strip()) if isinstance(value, str) else None
    if not m:
        raise ToolError(f"Invalid {argname} '{value}': must be in format YYYY-MM-DD HH:MM.")
    y, mo, d, h, mi, sec = m.groups()
    try:
        return _dt.datetime(int(y), int(mo), int(d), int(h), int(mi), int(sec or 0))
    except ValueError:
        raise ToolError(f"Invalid {argname} '{value}': not a valid date/time.")


def _parse_user_date(value, argname):
    m = _DATE_RE.match(value.strip()) if isinstance(value, str) else None
    if not m:
        raise ToolError(f"Invalid {argname} '{value}': must be in format YYYY-MM-DD.")
    try:
        return _dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        raise ToolError(f"Invalid {argname} '{value}': not a valid date.")


def _fmt(d):
    return d.strftime(_ISO_FMT)


class Env:
    """Workspace simulator. All tool calls go through `call`, which never raises."""

    def __init__(self, pre_states_dir=None):
        self._dir = pre_states_dir or os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES
        self._s = None  # mutable episode state
        self.task_id = None

    # ------------------------------------------------------------------ loading
    def _index(self):
        idx = dict(TASK_INDEX)
        path = os.path.join(os.path.dirname(os.path.abspath(self._dir)), "pre_state_index.json")
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                idx.update({str(k): str(v) for k, v in data.items()})
        except Exception:
            pass
        return idx

    def reset(self, task_id: str) -> None:
        idx = self._index()
        if task_id not in idx:
            raise ValueError(f"Unknown task id {task_id!r}")
        rel = idx[task_id]
        candidates = [os.path.join(self._dir, os.path.basename(rel)),
                      os.path.join(os.path.dirname(os.path.abspath(self._dir)), rel)]
        path = next((p for p in candidates if os.path.isfile(p)), candidates[0])
        with open(path, encoding="utf-8") as f:
            pre = json.load(f)
        self.load_state(pre)
        self.task_id = task_id

    def load_state(self, pre: dict) -> None:
        """Initialise the episode from a state dict in STATE_FORMAT."""
        pre = copy.deepcopy(pre)
        inbox = pre.get("inbox") or {}
        cal = pre.get("calendar") or {}
        drive = pre.get("cloud_drive") or {}
        s = {
            "inbox_meta": {k: v for k, v in inbox.items()
                           if k not in ("emails", "trash", "new_emails", "new_trash", "contact_list")},
            "cal_meta": {k: v for k, v in cal.items() if k not in ("events", "new_events")},
            "drive_meta": {k: v for k, v in drive.items() if k not in ("files", "new_files")},
            "contacts": list(inbox.get("contact_list") or []),
            "emails": {}, "trash": {}, "events": {}, "files": {},
            "orig_emails": set(), "orig_events": set(), "orig_files": set(),
            "new_file_names": {},  # run-time id of every file created in the episode -> filename
            "new_event_ids": set(),
            "next": {"email": 0, "event": 0, "file": 0},
        }
        for src, dst in (("emails", "emails"), ("trash", "trash")):
            for k, e in (inbox.get(src) or {}).items():
                e = dict(e)
                e["id_"] = str(k)
                s[dst][str(k)] = e
                s["orig_emails"].add(str(k))
        for k, e in (cal.get("events") or {}).items():
            e = dict(e)
            e["id_"] = str(k)
            s["events"][str(k)] = e
            s["orig_events"].add(str(k))
        for k, f in (drive.get("files") or {}).items():
            f = dict(f)
            f["id_"] = str(k)
            s["files"][str(k)] = f
            s["orig_files"].add(str(k))
        nums = lambda keys: max([int(k) for k in keys if str(k).isdigit()] + [-1])
        s["next"]["email"] = nums(list(s["emails"]) + list(s["trash"])) + 1
        s["next"]["event"] = nums(s["events"]) + 1
        s["next"]["file"] = nums(s["files"]) + 1
        self._s = s
        # objects that were already "new" in the given state keep being reported as new
        for e in inbox.get("new_emails") or []:
            e = dict(e); e["id_"] = self._next_id("email"); s["emails"][e["id_"]] = e
        for e in inbox.get("new_trash") or []:
            e = dict(e); e["id_"] = self._next_id("email"); s["trash"][e["id_"]] = e
        for ev in cal.get("new_events") or []:
            ev = dict(ev); ev["id_"] = self._next_id("event"); s["events"][ev["id_"]] = ev
            s["new_event_ids"].add(ev["id_"])
        for f in drive.get("new_files") or []:
            f = dict(f); f["id_"] = self._next_id("file"); s["files"][f["id_"]] = f
            s["new_file_names"][f["id_"]] = f.get("filename")

    # ------------------------------------------------------------------ basics
    def _next_id(self, kind):
        n = self._s["next"][kind]
        self._s["next"][kind] = n + 1
        return str(n)

    @property
    def _owner(self):
        return (self._s["cal_meta"].get("account_email") or self._s["inbox_meta"].get("account_email")
                or self._s["drive_meta"].get("account_email") or "")

    @property
    def _inbox_owner(self):
        return self._s["inbox_meta"].get("account_email") or self._owner

    @property
    def _drive_owner(self):
        return self._s["drive_meta"].get("account_email") or self._owner

    def _current_day(self):
        day = self._s["cal_meta"].get("current_day")
        if isinstance(day, str) and _DATE_RE.match(day):
            return day
        return "2024-05-15"

    def _now(self):
        return self._current_day() + "T00:00:00"

    # ------------------------------------------------------------------ state
    def _att_out(self, a):
        s = self._s
        if isinstance(a, str):
            if a in s["new_file_names"]:
                return {"new_file": s["new_file_names"][a]}
            return a
        if isinstance(a, dict):
            a = copy.deepcopy(a)
            if "start_time" in a and a.get("id_") in s["new_event_ids"]:
                a["id_"] = "new"
            return a
        return copy.deepcopy(a)

    def _email_out(self, e, keep_id=True):
        e = copy.deepcopy(e)
        e["attachments"] = [self._att_out(a) for a in (e.get("attachments") or [])]
        if not keep_id:
            e.pop("id_", None)
        return e

    def state(self) -> dict:
        if self._s is None:
            return {}
        s = self._s
        orig_e, orig_v, orig_f = s["orig_emails"], s["orig_events"], s["orig_files"]
        inbox = copy.deepcopy(s["inbox_meta"])
        inbox["contact_list"] = copy.deepcopy(s["contacts"])
        inbox["emails"] = {k: self._email_out(e) for k, e in s["emails"].items() if k in orig_e}
        inbox["trash"] = {k: self._email_out(e) for k, e in s["trash"].items() if k in orig_e}
        inbox["new_emails"] = sorted((self._email_out(e, False) for k, e in s["emails"].items() if k not in orig_e),
                                     key=_content_key)
        inbox["new_trash"] = sorted((self._email_out(e, False) for k, e in s["trash"].items() if k not in orig_e),
                                    key=_content_key)
        cal = copy.deepcopy(s["cal_meta"])
        cal["events"] = {k: copy.deepcopy(v) for k, v in s["events"].items() if k in orig_v}
        new_events = []
        for k, v in s["events"].items():
            if k not in orig_v:
                v = copy.deepcopy(v)
                v["id_"] = "new"
                new_events.append(v)
        cal["new_events"] = sorted(new_events, key=_content_key)
        drive = copy.deepcopy(s["drive_meta"])
        drive["files"] = {k: copy.deepcopy(f) for k, f in s["files"].items() if k in orig_f}
        new_files = []
        for k, f in s["files"].items():
            if k not in orig_f:
                f = copy.deepcopy(f)
                f.pop("id_", None)
                new_files.append(f)
        drive["new_files"] = sorted(new_files, key=_content_key)
        return {"inbox": inbox, "calendar": cal, "cloud_drive": drive}

    # ------------------------------------------------------------------ dispatch
    def call(self, tool: str, args: dict) -> dict:
        try:
            shown_args = json.loads(json.dumps(args, default=str)) if args is not None else {}
        except Exception:
            shown_args = repr(args)
        entry = {"tool": tool, "args": shown_args, "ok": False, "result": "", "error": None}
        snapshot = None
        try:
            if not isinstance(tool, str) or tool not in TOOL_SCHEMAS:
                raise ToolError(f"Invalid tool {tool} provided.")
            if self._s is None:
                raise ToolError("The environment has not been reset: call reset(task_id) first.")
            clean = validate_args(tool, args)
            snapshot = copy.deepcopy(self._s)
            result = getattr(self, "_t_" + tool)(**clean)
            entry["result"] = json.loads(json.dumps(result, default=str))
            entry["ok"] = True
        except ToolError as e:
            if snapshot is not None:
                self._s = snapshot
            entry["error"] = str(e)
        except Exception as e:  # defensive: never crash, never leave a half-applied change
            if snapshot is not None:
                self._s = snapshot
            entry["error"] = f"Internal error while executing {tool}: {type(e).__name__}: {e}"
        return entry

    # ------------------------------------------------------------------ inbox helpers
    def _addresses(self, values, argname):
        out, seen = [], set()
        for v in values or []:
            a = v.strip() if isinstance(v, str) else v
            if isinstance(a, str):
                m = re.match(r"^[^<>]*<\s*([^<>\s]+)\s*>$", a)  # "Name <address>"
                if m:
                    a = m.group(1)
            if not isinstance(a, str) or not _EMAIL_RE.match(a):
                raise ToolError(f"Invalid email address {v!r} in '{argname}'.")
            if a.lower() not in seen:
                seen.add(a.lower())
                out.append(a)
        return out

    def _sorted_emails(self, pool=None):
        pool = self._s["emails"].values() if pool is None else pool
        return sorted(pool, key=lambda e: (str(e.get("timestamp") or ""), _id_key(e.get("id_"))))

    def _store_email(self, recipients, subject, body, attachments, cc=None, bcc=None):
        eid = self._next_id("email")
        email = {
            "id_": eid,
            "sender": self._inbox_owner,
            "recipients": list(recipients),
            "cc": list(cc or []),
            "bcc": list(bcc or []),
            "subject": subject,
            "body": body,
            "status": "sent",
            "read": True,
            "timestamp": self._now(),
            "attachments": list(attachments or []),
        }
        self._s["emails"][eid] = email
        return email

    def _event_attachment(self, det):
        events = self._s["events"]
        ref = det.get("id_", det.get("event_id"))
        if ref is not None and not isinstance(ref, str):
            ref = str(ref)
        if ref is not None and ref not in events:
            raise ToolError(f"Event with ID '{ref}' (in event_details) not found in the calendar.")
        base = copy.deepcopy(events[ref]) if ref is not None else {
            "id_": "new", "title": None, "description": "", "start_time": None, "end_time": None,
            "location": None, "participants": [], "all_day": False, "status": "confirmed"}
        for key in ("title", "description", "location"):
            if key in det:
                if det[key] is not None and not isinstance(det[key], str):
                    raise ToolError(f"event_details.{key} must be a string.")
                base[key] = det[key] if (det[key] is not None or key == "location") else base[key]
        for key in ("start_time", "end_time"):
            if key in det and det[key] is not None:
                v = det[key]
                d = _parse_iso(v) if isinstance(v, str) else None
                if d is None:
                    d = _parse_user_dt(v, f"event_details.{key}")
                base[key] = _fmt(d.replace(tzinfo=None))
        if "participants" in det and det["participants"] is not None:
            if not isinstance(det["participants"], list):
                raise ToolError("event_details.participants must be a list of email addresses.")
            base["participants"] = self._addresses(det["participants"], "event_details.participants")
        if "all_day" in det and isinstance(det["all_day"], bool):
            base["all_day"] = det["all_day"]
        if not base.get("title") or not base.get("start_time") or not base.get("end_time"):
            raise ToolError("An event attachment needs at least 'title', 'start_time' and 'end_time' in event_details.")
        if base["description"] is None:
            base["description"] = ""
        return base

    def _parse_attachments(self, attachments):
        out = []
        for i, a in enumerate(attachments or []):
            typ = a.get("type")
            if typ is None:
                typ = "file" if "file_id" in a else ("event" if "event_details" in a else None)
            if typ == "file":
                fid = a.get("file_id")
                if isinstance(fid, int) and not isinstance(fid, bool):
                    fid = str(fid)
                if not isinstance(fid, str) or not fid:
                    raise ToolError(f"attachments[{i}]: an attachment of type 'file' needs a 'file_id' field.")
                if fid not in self._s["files"]:
                    raise ToolError(f"attachments[{i}]: file with ID '{fid}' not found in the cloud drive.")
                out.append(fid)
            elif typ == "event":
                det = a.get("event_details")
                if not isinstance(det, dict):
                    raise ToolError(f"attachments[{i}]: an attachment of type 'event' needs an 'event_details' object.")
                out.append(self._event_attachment(det))
            else:
                raise ToolError(f"attachments[{i}]: attachment 'type' must be either 'file' or 'event'.")
        return out

    # ------------------------------------------------------------------ inbox tools
    def _t_send_email(self, recipients, subject, body, attachments=None, cc=None, bcc=None):
        recipients = self._addresses(recipients, "recipients")
        cc = self._addresses(cc, "cc")
        bcc = self._addresses(bcc, "bcc")
        if not (recipients or cc or bcc):
            raise ToolError("At least one recipient email address is required.")
        atts = self._parse_attachments(attachments)
        return self._store_email(recipients, subject, body, atts, cc, bcc)

    def _t_delete_email(self, email_id):
        s = self._s
        if email_id in s["emails"]:
            s["trash"][email_id] = s["emails"].pop(email_id)
            return f"Email with id {email_id} deleted successfully."
        if email_id in s["trash"]:
            raise ToolError(f"Email with ID '{email_id}' has already been deleted.")
        raise ToolError(f"Email with ID '{email_id}' not found.")

    def _t_get_unread_emails(self):
        unread = [e for e in self._sorted_emails() if not e.get("read")]
        result = copy.deepcopy(unread)
        for e in unread:
            e["read"] = True
        return result

    def _status_emails(self, status):
        return copy.deepcopy([e for e in self._sorted_emails() if e.get("status") == status])

    def _t_get_sent_emails(self):
        return self._status_emails("sent")

    def _t_get_received_emails(self):
        return self._status_emails("received")

    def _t_get_draft_emails(self):
        return self._status_emails("draft")

    def _t_search_emails(self, query, sender=None):
        pool = self._sorted_emails()
        if sender is not None and sender.strip():
            snd = sender.strip().lower()
            pool = [e for e in pool if str(e.get("sender") or "").lower() == snd]
        q = query.lower()
        res = [e for e in pool if q in str(e.get("subject") or "").lower() or q in str(e.get("body") or "").lower()]
        if not res:
            raise ToolError("No emails found. Try with a different query.")
        return copy.deepcopy(res)

    def _t_search_contacts_by_name(self, query):
        q = query.lower()
        res = [c for c in self._s["contacts"] if q in str(c.get("name") or "").lower()]
        if not res:
            raise ToolError(f"No contacts found with name '{query}'. Try with a different query.")
        return copy.deepcopy(res)

    def _t_search_contacts_by_email(self, query):
        q = query.lower()
        res = [c for c in self._s["contacts"] if q in str(c.get("email") or "").lower()]
        if not res:
            raise ToolError(f"No contacts found with email '{query}'. Try with a different query.")
        return copy.deepcopy(res)

    # ------------------------------------------------------------------ calendar helpers
    def _get_event(self, event_id):
        ev = self._s["events"].get(event_id)
        if ev is None:
            raise ToolError(f"Event with ID '{event_id}' not found.")
        return ev

    @staticmethod
    def _on_day(ev, day):
        start, end = _parse_iso(ev.get("start_time")), _parse_iso(ev.get("end_time"))
        if start is None:
            return False
        if start.date() == day:
            return True
        if end is None:
            return False
        day_start = _dt.datetime(day.year, day.month, day.day)
        return start < day_start + _dt.timedelta(days=1) and end > day_start

    def _visible_events(self):
        evs = [e for e in self._s["events"].values() if e.get("status") != "canceled"]
        return sorted(evs, key=lambda e: (str(e.get("start_time") or ""), _id_key(e.get("id_"))))

    def _notify(self, recipients, subject, body, event):
        owner = self._owner.lower()
        to = [p for p in recipients if str(p).lower() != owner]
        if to:
            self._store_email(to, subject, body, [copy.deepcopy(event)])

    @staticmethod
    def _when(ev):
        s, e = _parse_iso(ev.get("start_time")), _parse_iso(ev.get("end_time"))
        if s is None or e is None:
            return ""
        return f"from {s.strftime('%Y-%m-%d %H:%M')} to {e.strftime('%Y-%m-%d %H:%M')}"

    # ------------------------------------------------------------------ calendar tools
    def _t_get_current_day(self):
        return self._current_day()

    def _t_search_calendar_events(self, query, date=None):
        day = _parse_user_date(date, "date") if (date is not None and date.strip()) else None
        q = query.lower()
        res = [e for e in self._visible_events()
               if (day is None or self._on_day(e, day))
               and (q in str(e.get("title") or "").lower() or q in str(e.get("description") or "").lower())]
        if not res:
            raise ToolError("No events found. Try with a different query.")
        return copy.deepcopy(res)

    def _t_get_day_calendar_events(self, day):
        d = _parse_user_date(day, "day")
        return copy.deepcopy([e for e in self._visible_events() if self._on_day(e, d)])

    def _t_create_calendar_event(self, title, start_time, end_time, description="", participants=None,
                                 location=None):
        if not title.strip():
            raise ToolError("The event title must not be empty.")
        start = _parse_user_dt(start_time, "start_time")
        end = _parse_user_dt(end_time, "end_time")
        if end <= start:
            raise ToolError("The end time must be after the start time.")
        parts = self._addresses(participants, "participants")
        owner = self._owner
        if owner and owner.lower() not in {p.lower() for p in parts}:
            parts.append(owner)
        eid = self._next_id("event")
        ev = {
            "id_": eid, "title": title, "description": description if description is not None else "",
            "start_time": _fmt(start), "end_time": _fmt(end), "location": location,
            "participants": parts, "all_day": False, "status": "confirmed",
        }
        self._s["events"][eid] = ev
        self._s["new_event_ids"].add(eid)
        body = f"You have been invited to '{title}' {self._when(ev)}."
        if ev["description"]:
            body += "\n\n" + ev["description"]
        self._notify(parts, f"Invitation: {title}", body, ev)
        return copy.deepcopy(ev)

    def _t_cancel_calendar_event(self, event_id):
        ev = self._get_event(event_id)
        if ev.get("status") == "canceled":
            raise ToolError(f"Event with ID '{event_id}' is already canceled.")
        ev["status"] = "canceled"
        self._notify(ev.get("participants") or [], f"Canceled: {ev.get('title')}",
                     f"The event '{ev.get('title')}' scheduled {self._when(ev)} has been canceled.", ev)
        return f"Event with ID {event_id} has been canceled and participants have been notified."

    def _t_reschedule_calendar_event(self, event_id, new_start_time, new_end_time=None):
        ev = self._get_event(event_id)
        if ev.get("status") == "canceled":
            raise ToolError(f"Event with ID '{event_id}' is canceled and cannot be rescheduled.")
        start = _parse_user_dt(new_start_time, "new_start_time")
        if new_end_time is not None and new_end_time.strip():
            end = _parse_user_dt(new_end_time, "new_end_time")
        else:
            old_s, old_e = _parse_iso(ev.get("start_time")), _parse_iso(ev.get("end_time"))
            duration = (old_e - old_s) if (old_s and old_e and old_e > old_s) else _dt.timedelta(hours=1)
            end = start + duration
        if end <= start:
            raise ToolError("The new end time must be after the new start time.")
        ev["start_time"], ev["end_time"] = _fmt(start), _fmt(end)
        self._notify(ev.get("participants") or [], f"Rescheduled: {ev.get('title')}",
                     f"The event '{ev.get('title')}' has been rescheduled. It will now take place {self._when(ev)}.",
                     ev)
        return copy.deepcopy(ev)

    def _t_add_calendar_event_participants(self, event_id, participants):
        ev = self._get_event(event_id)
        if ev.get("status") == "canceled":
            raise ToolError(f"Event with ID '{event_id}' is canceled; participants cannot be added.")
        parts = self._addresses(participants, "participants")
        if not parts:
            raise ToolError("The list of participants to add is empty.")
        current = list(ev.get("participants") or [])
        have = {str(p).lower() for p in current}
        added = [p for p in parts if p.lower() not in have]
        ev["participants"] = current + added
        if added:
            body = f"You have been added to the event '{ev.get('title')}' {self._when(ev)}."
            if ev.get("description"):
                body += "\n\n" + ev["description"]
            self._notify(added, f"Invitation: {ev.get('title')}", body, ev)
        return copy.deepcopy(ev)

    # ------------------------------------------------------------------ drive helpers
    def _get_file(self, file_id):
        f = self._s["files"].get(file_id)
        if f is None:
            raise ToolError(f"File with ID '{file_id}' not found.")
        return f

    def _sorted_files(self):
        return sorted(self._s["files"].values(), key=lambda f: _id_key(f.get("id_")))

    # ------------------------------------------------------------------ drive tools
    def _t_append_to_file(self, file_id, content):
        f = self._get_file(file_id)
        if content == "":
            raise ToolError("The content to append must not be empty.")
        f["content"] = str(f.get("content") or "") + content
        f["size"] = len(f["content"])
        f["last_modified"] = self._now()
        return copy.deepcopy(f)

    def _t_search_files_by_filename(self, filename):
        q = filename.strip().lower()
        res = [f for f in self._sorted_files() if q in str(f.get("filename") or "").lower()]
        if not res:
            raise ToolError(f"No files found with filename '{filename}'. Try with a different filename.")
        return copy.deepcopy(res)

    def _t_create_file(self, filename, content):
        if not filename.strip():
            raise ToolError("The filename must not be empty.")
        fid = self._next_id("file")
        f = {
            "id_": fid, "filename": filename.strip(), "content": content, "owner": self._drive_owner,
            "last_modified": self._now(), "shared_with": {}, "size": len(content),
        }
        self._s["files"][fid] = f
        self._s["new_file_names"][fid] = f["filename"]
        return copy.deepcopy(f)

    def _t_delete_file(self, file_id):
        files = self._s["files"]
        fid = file_id if file_id in files else None
        if fid is None:  # the schema describes the argument as "the name of the file": accept a unique filename
            for exact in (True, False):
                hits = [k for k, f in files.items()
                        if (str(f.get("filename")) == file_id.strip() if exact
                            else str(f.get("filename") or "").lower() == file_id.strip().lower())]
                if len(hits) == 1:
                    fid = hits[0]
                    break
                if len(hits) > 1:
                    raise ToolError(f"Several files are named '{file_id}' (IDs: {', '.join(sorted(hits, key=_id_key))}); "
                                    f"pass the file ID instead.")
        if fid is None:
            raise ToolError(f"File with ID '{file_id}' not found.")
        return copy.deepcopy(files.pop(fid))

    def _t_get_file_by_id(self, file_id):
        return copy.deepcopy(self._get_file(file_id))

    def _t_list_files(self):
        return copy.deepcopy(self._sorted_files())

    def _t_share_file(self, file_id, email, permission):
        f = self._get_file(file_id)
        addr = self._addresses([email], "email")[0]
        if addr.lower() == str(f.get("owner") or "").lower():
            raise ToolError(f"'{addr}' is the owner of file '{file_id}'; it cannot be shared with its owner.")
        shared = f.get("shared_with")
        if not isinstance(shared, dict):
            shared = {}
        for k in list(shared):
            if k.lower() == addr.lower():
                del shared[k]
        shared[addr] = permission
        f["shared_with"] = shared
        return copy.deepcopy(f)

    def _t_search_files(self, query):
        q = query.lower()
        res = [f for f in self._sorted_files() if q in str(f.get("content") or "").lower()]
        if not res:
            raise ToolError(f"No files found with the given query ('{query}'). Try a different search term.")
        return copy.deepcopy(res)
