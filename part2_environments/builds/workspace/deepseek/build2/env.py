"""Simulated office workspace environment (email, calendar, cloud drive).

Implements the 24 tools described in the benchmark specification.  The class is
deliberately defensive: every tool call is validated and any failure is turned
into ``{"ok": False, "error": ...}`` instead of an exception.
"""

from __future__ import annotations

import copy
import datetime as _dt
import json
import os
import re

# ---------------------------------------------------------------------------
# Pre-state loading
# ---------------------------------------------------------------------------

DEFAULT_PRE_STATES = (
    "<data>/pre_states"
)

# Fallback map used when no pre_state_index.json can be found.
_FALLBACK_TASKS = {
    "UT%d" % i: "state_000.json" for i in range(40)
}


def _load_index(directory: str) -> dict:
    """Locate and read the task -> pre-state file map.

    The spec says the index lives one level above the pre_states directory, but
    be liberal and look in both places (and accept a map whose values already
    include a ``pre_states/`` prefix).
    """
    candidates = [
        os.path.join(directory, "pre_state_index.json"),
        os.path.join(os.path.dirname(os.path.abspath(directory)), "pre_state_index.json"),
    ]
    for path in candidates:
        try:
            with open(path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            if isinstance(data, dict):
                return data
        except (OSError, ValueError):
            continue
    return dict(_FALLBACK_TASKS)


def _resolve_state_path(directory: str, rel: str) -> str | None:
    if not isinstance(rel, str):
        return None
    candidates = [
        os.path.join(directory, os.path.basename(rel)),
        os.path.join(directory, rel),
        os.path.join(os.path.dirname(os.path.abspath(directory)), rel),
        os.path.join(os.path.dirname(os.path.abspath(directory)), os.path.basename(rel)),
        rel,
    ]
    for path in candidates:
        if os.path.isfile(path):
            return path
    return None


# ---------------------------------------------------------------------------
# Argument schemas (copied from tools.json, references inlined)
# ---------------------------------------------------------------------------

_STR = {"type": "string"}
_STR_ARRAY = {"type": "array", "items": {"type": "string"}}
_NULLABLE_STR_ARRAY = {"anyOf": [_STR_ARRAY, {"type": "null"}]}
_NULLABLE_STR = {"anyOf": [_STR, {"type": "null"}]}

TOOL_SCHEMAS = {
    "send_email": {
        "type": "object",
        "required": ["recipients", "subject", "body"],
        "properties": {
            "recipients": _STR_ARRAY,
            "subject": _STR,
            "body": _STR,
            "attachments": {
                "anyOf": [
                    {"type": "array", "items": {"type": "object"}},
                    {"type": "null"},
                ],
                "default": None,
            },
            "cc": {"anyOf": [_STR_ARRAY, {"type": "null"}], "default": None},
            "bcc": {"anyOf": [_STR_ARRAY, {"type": "null"}], "default": None},
        },
    },
    "delete_email": {
        "type": "object",
        "required": ["email_id"],
        "properties": {"email_id": _STR},
    },
    "get_unread_emails": {"type": "object", "required": [], "properties": {}},
    "get_sent_emails": {"type": "object", "required": [], "properties": {}},
    "get_received_emails": {"type": "object", "required": [], "properties": {}},
    "get_draft_emails": {"type": "object", "required": [], "properties": {}},
    "search_emails": {
        "type": "object",
        "required": ["query"],
        "properties": {"query": _STR, "sender": _NULLABLE_STR},
    },
    "search_contacts_by_name": {
        "type": "object",
        "required": ["query"],
        "properties": {"query": _STR},
    },
    "search_contacts_by_email": {
        "type": "object",
        "required": ["query"],
        "properties": {"query": _STR},
    },
    "get_current_day": {"type": "object", "required": [], "properties": {}},
    "search_calendar_events": {
        "type": "object",
        "required": ["query"],
        "properties": {"query": _STR, "date": _NULLABLE_STR},
    },
    "get_day_calendar_events": {
        "type": "object",
        "required": ["day"],
        "properties": {"day": _STR},
    },
    "create_calendar_event": {
        "type": "object",
        "required": ["title", "start_time", "end_time"],
        "properties": {
            "title": _STR,
            "start_time": _STR,
            "end_time": _STR,
            "description": {"type": "string", "default": ""},
            "participants": {"anyOf": [_STR_ARRAY, {"type": "null"}], "default": None},
            "location": {"anyOf": [_STR, {"type": "null"}], "default": None},
        },
    },
    "cancel_calendar_event": {
        "type": "object",
        "required": ["event_id"],
        "properties": {"event_id": _STR},
    },
    "reschedule_calendar_event": {
        "type": "object",
        "required": ["event_id", "new_start_time"],
        "properties": {
            "event_id": _STR,
            "new_start_time": _STR,
            "new_end_time": {"anyOf": [_STR, {"type": "null"}], "default": None},
        },
    },
    "add_calendar_event_participants": {
        "type": "object",
        "required": ["event_id", "participants"],
        "properties": {"event_id": _STR, "participants": _STR_ARRAY},
    },
    "append_to_file": {
        "type": "object",
        "required": ["file_id", "content"],
        "properties": {"file_id": _STR, "content": _STR},
    },
    "search_files_by_filename": {
        "type": "object",
        "required": ["filename"],
        "properties": {"filename": _STR},
    },
    "create_file": {
        "type": "object",
        "required": ["filename", "content"],
        "properties": {"filename": _STR, "content": _STR},
    },
    "delete_file": {
        "type": "object",
        "required": ["file_id"],
        "properties": {"file_id": _STR},
    },
    "get_file_by_id": {
        "type": "object",
        "required": ["file_id"],
        "properties": {"file_id": _STR},
    },
    "list_files": {"type": "object", "required": [], "properties": {}},
    "share_file": {
        "type": "object",
        "required": ["file_id", "email", "permission"],
        "properties": {
            "file_id": _STR,
            "email": _STR,
            "permission": {"type": "string", "enum": ["r", "rw"]},
        },
    },
    "search_files": {
        "type": "object",
        "required": ["query"],
        "properties": {"query": _STR},
    },
}


def _type_ok(value, type_name: str) -> bool:
    if type_name == "string":
        return isinstance(value, str)
    if type_name == "boolean":
        return isinstance(value, bool)
    if type_name == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if type_name == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if type_name == "array":
        return isinstance(value, list)
    if type_name == "object":
        return isinstance(value, dict)
    if type_name == "null":
        return value is None
    return True


def _validate(value, schema, path="argument"):
    """Return an error string or None.  Applies only the constraints present in
    the benchmark schemas (type, required, items, enum, anyOf, defaults)."""
    if not isinstance(schema, dict):
        return None
    if "anyOf" in schema:
        for sub in schema["anyOf"]:
            if _validate(value, sub, path) is None:
                return None
        return "%s does not match any allowed type" % path
    if "type" in schema and not _type_ok(value, schema["type"]):
        return "%s must be of type %s" % (path, schema["type"])
    if "enum" in schema and value not in schema["enum"]:
        return "%s must be one of %s" % (path, schema["enum"])
    if isinstance(value, dict):
        for req in schema.get("required", []):
            if req not in value:
                return "missing required argument '%s'" % req
        for key, sub in schema.get("properties", {}).items():
            if key in value:
                err = _validate(value[key], sub, "%s.%s" % (path, key))
                if err:
                    return err
    if isinstance(value, list) and isinstance(schema.get("items"), dict):
        for i, item in enumerate(value):
            err = _validate(item, schema["items"], "%s[%d]" % (path, i))
            if err:
                return err
    return None


def _apply_defaults(args: dict, schema: dict) -> dict:
    out = dict(args)
    for key, sub in schema.get("properties", {}).items():
        if key not in out and "default" in sub:
            out[key] = copy.deepcopy(sub["default"])
    return out


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def _norm_dt(value):
    """Normalise 'YYYY-MM-DD HH:MM[:SS]' or ISO to 'YYYY-MM-DDTHH:MM:SS'."""
    if not isinstance(value, str):
        return None
    m = re.match(r"^(\d{4}-\d{2}-\d{2})[ T](\d{2}:\d{2})(?::(\d{2}))?$", value.strip())
    if not m:
        return None
    try:
        _dt.datetime.strptime(m.group(1), "%Y-%m-%d")
    except ValueError:
        return None
    return "%sT%s:%s" % (m.group(1), m.group(2), m.group(3) or "00")


def _parse_dt(value):
    norm = _norm_dt(value)
    if norm is None:
        return None
    try:
        return _dt.datetime.strptime(norm, "%Y-%m-%dT%H:%M:%S")
    except ValueError:
        return None


def _valid_date(value) -> bool:
    if not isinstance(value, str):
        return False
    try:
        _dt.datetime.strptime(value, "%Y-%m-%d")
        return True
    except ValueError:
        return False


def _content_key(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, default=str)


def _dedupe(items):
    seen = set()
    out = []
    for item in items:
        key = item.lower() if isinstance(item, str) else item
        if key in seen:
            continue
        seen.add(key)
        out.append(item)
    return out


# ---------------------------------------------------------------------------
# Environment
# ---------------------------------------------------------------------------

class Env:
    def __init__(self, pre_states_dir: str | None = None):
        self._explicit_dir = pre_states_dir
        self._state = None
        self._reset_error = None

    def _pre_states_dir(self):
        return (
            self._explicit_dir
            or os.environ.get("EDRIFT_PRE_STATES")
            or DEFAULT_PRE_STATES
        )

    @staticmethod
    def _empty_state():
        return {
            "inbox": {
                "account_email": None,
                "contact_list": [],
                "emails": {},
                "new_emails": [],
                "new_trash": [],
                "trash": {},
            },
            "calendar": {
                "account_email": None,
                "current_day": None,
                "events": {},
                "new_events": [],
            },
            "cloud_drive": {
                "account_email": None,
                "files": {},
                "new_files": [],
            },
        }

    # -- lifecycle ---------------------------------------------------------
    def reset(self, task_id: str) -> None:
        directory = self._pre_states_dir()
        task_files = _load_index(directory)
        rel = task_files.get(task_id)
        path = _resolve_state_path(directory, rel) if rel is not None else None
        if path is None:
            # Last-chance fallback so a lone state file still works.
            for name in ("state_000.json", task_id + ".json"):
                cand = os.path.join(directory, name)
                if os.path.isfile(cand):
                    path = cand
                    break
        if path is None:
            self._state = self._empty_state()
            self._reset_error = "No pre-state found for task %r." % (task_id,)
            return
        try:
            with open(path, "r", encoding="utf-8") as fh:
                state = json.load(fh)
        except (OSError, ValueError) as exc:
            self._state = self._empty_state()
            self._reset_error = "Could not load pre-state for task %r: %s" % (task_id, exc)
            return
        self._reset_error = None
        state.setdefault("inbox", {})
        state["inbox"].setdefault("emails", {})
        state["inbox"].setdefault("trash", {})
        state["inbox"].setdefault("new_emails", [])
        state["inbox"].setdefault("new_trash", [])
        state["inbox"].setdefault("contact_list", [])
        state.setdefault("calendar", {})
        state["calendar"].setdefault("events", {})
        state["calendar"].setdefault("new_events", [])
        state.setdefault("cloud_drive", {})
        state["cloud_drive"].setdefault("files", {})
        state["cloud_drive"].setdefault("new_files", [])
        self._state = state

    # -- convenience accessors --------------------------------------------
    @property
    def _inbox(self):
        return self._state["inbox"]

    @property
    def _cal(self):
        return self._state["calendar"]

    @property
    def _drive(self):
        return self._state["cloud_drive"]

    def _now_iso(self):
        day = self._cal.get("current_day") or "2024-05-15"
        return "%sT00:00:00" % day

    # -- id allocation -----------------------------------------------------
    def _next_email_id(self):
        ids = []
        for key in self._inbox["emails"]:
            try:
                ids.append(int(key))
            except (TypeError, ValueError):
                pass
        for key in self._inbox["trash"]:
            try:
                ids.append(int(key))
            except (TypeError, ValueError):
                pass
        for entry in self._inbox["new_emails"] + self._inbox["new_trash"]:
            try:
                ids.append(int(entry.get("id_", -1)))
            except (TypeError, ValueError):
                pass
        return str(max(ids) + 1 if ids else 0)

    def _next_event_id(self):
        ids = []
        for key in self._cal["events"]:
            try:
                ids.append(int(key))
            except (TypeError, ValueError):
                pass
        for entry in self._cal["new_events"]:
            try:
                ids.append(int(entry.get("id_", -1)))
            except (TypeError, ValueError):
                pass
        return str(max(ids) + 1 if ids else 1)

    def _next_file_id(self):
        ids = []
        for key in self._drive["files"]:
            try:
                ids.append(int(key))
            except (TypeError, ValueError):
                pass
        for entry in self._drive["new_files"]:
            try:
                ids.append(int(entry.get("id_", -1)))
            except (TypeError, ValueError):
                pass
        return str(max(ids) + 1 if ids else 0)

    # -- object lookup -----------------------------------------------------
    def _all_emails(self):
        """All live (non-trash) emails as (id, object)."""
        out = [(key, val) for key, val in self._inbox["emails"].items()]
        for entry in self._inbox["new_emails"]:
            out.append((str(entry.get("id_", "")), entry))
        return out

    def _find_email(self, email_id):
        if str(email_id) in self._inbox["emails"]:
            return self._inbox["emails"][str(email_id)]
        for entry in self._inbox["new_emails"]:
            if str(entry.get("id_", "")) == str(email_id):
                return entry
        return None

    def _all_events(self):
        out = [(key, val) for key, val in self._cal["events"].items()]
        for entry in self._cal["new_events"]:
            out.append((str(entry.get("id_", "")), entry))
        return out

    def _find_event(self, event_id):
        if str(event_id) in self._cal["events"]:
            return self._cal["events"][str(event_id)]
        for entry in self._cal["new_events"]:
            if str(entry.get("id_", "")) == str(event_id):
                return entry
        return None

    def _all_files(self):
        out = [(key, val) for key, val in self._drive["files"].items()]
        for entry in self._drive["new_files"]:
            out.append((str(entry.get("id_", "")), entry))
        return out

    def _find_file(self, file_id):
        if str(file_id) in self._drive["files"]:
            return self._drive["files"][str(file_id)]
        for entry in self._drive["new_files"]:
            if str(entry.get("id_", "")) == str(file_id):
                return entry
        # Be forgiving: the delete_file description mentions filenames.
        lowered = str(file_id).lower()
        for _, val in self._all_files():
            if str(val.get("filename", "")).lower() == lowered:
                return val
        return None

    # -- email side effects -------------------------------------------------
    def _send_event_email(self, event, recipients, subject=None, body=None):
        recipients = [r for r in _dedupe(recipients) if r]
        if not recipients:
            return None
        detail = (
            body
            if body is not None
            else "Event: %s\nStart: %s\nEnd: %s\nLocation: %s\nDescription: %s"
            % (
                event.get("title", ""),
                event.get("start_time", ""),
                event.get("end_time", ""),
                event.get("location") or "",
                event.get("description", ""),
            )
        )
        email = {
            "id_": self._next_email_id(),
            "sender": self._inbox.get("account_email"),
            "recipients": list(recipients),
            "cc": [],
            "bcc": [],
            "subject": subject or ("Event: %s" % event.get("title", "")),
            "body": detail,
            "attachments": [],
            "read": True,
            "status": "sent",
            "timestamp": self._now_iso(),
        }
        self._inbox["new_emails"].append(email)
        return email

    # -- tool dispatch ------------------------------------------------------
    def call(self, tool: str, args: dict) -> dict:
        envelope = {"tool": tool, "args": args, "ok": False, "result": "", "error": None}
        try:
            if self._state is None:
                envelope["error"] = "Environment has not been reset."
                return envelope
            if self._reset_error:
                envelope["error"] = self._reset_error
                return envelope
            if not isinstance(tool, str) or tool not in TOOL_SCHEMAS:
                envelope["error"] = "Invalid tool %s provided." % (tool,)
                return envelope
            if not isinstance(args, dict):
                envelope["error"] = "Arguments must be an object."
                return envelope
            schema = TOOL_SCHEMAS[tool]
            err = _validate(args, schema, "arguments")
            if err:
                envelope["error"] = "Invalid arguments: %s" % err
                return envelope
            prepared = _apply_defaults(args, schema)
            handler = getattr(self, "_tool_" + tool)
            result = handler(prepared)
            if isinstance(result, tuple):
                # (error, result) form used by handlers that report failures.
                err, result = result
                if err:
                    envelope["error"] = err
                    return envelope
            envelope["ok"] = True
            envelope["result"] = copy.deepcopy(result)
            return envelope
        except Exception as exc:  # pragma: no cover - defensive only
            envelope["ok"] = False
            envelope["result"] = ""
            envelope["error"] = "Internal error: %s" % (exc,)
            return envelope

    # ------------------------------------------------------------------
    # Email tools
    # ------------------------------------------------------------------
    def _tool_send_email(self, args):
        attachments = args.get("attachments") or []
        processed = []
        for att in attachments:
            if not isinstance(att, dict):
                return ("Attachment must be an object.", None)
            att = copy.deepcopy(att)
            if att.get("type") == "file":
                fid = att.get("file_id")
                if not isinstance(fid, str):
                    return ("File attachment requires a string file_id.", None)
                if self._find_file(fid) is None:
                    return ("Attachment file %s not found." % fid, None)
            elif att.get("type") == "event":
                if not isinstance(att.get("event_details"), dict):
                    return ("Event attachment requires event_details.", None)
            processed.append(att)
        email = {
            "id_": self._next_email_id(),
            "sender": self._inbox.get("account_email"),
            "recipients": list(args["recipients"]),
            "cc": list(args.get("cc") or []),
            "bcc": list(args.get("bcc") or []),
            "subject": args["subject"],
            "body": args["body"],
            "attachments": processed,
            "read": True,
            "status": "sent",
            "timestamp": self._now_iso(),
        }
        self._inbox["new_emails"].append(email)
        return copy.deepcopy(email)

    def _tool_delete_email(self, args):
        email = self._find_email(args["email_id"])
        if email is None:
            return ("Email %s not found." % args["email_id"], None)
        if str(args["email_id"]) in self._inbox["emails"]:
            key = str(args["email_id"])
            obj = self._inbox["emails"].pop(key)
            self._inbox["trash"][key] = obj
        else:
            obj = email
            self._inbox["new_emails"].remove(email)
            self._inbox["new_trash"].append(obj)
        return copy.deepcopy(obj)

    def _tool_get_unread_emails(self, args):
        out = []
        for _, email in self._all_emails():
            if email.get("status") == "received" and email.get("read") is False:
                email["read"] = True
                out.append(copy.deepcopy(email))
        out.sort(key=lambda e: (str(e.get("timestamp", "")), str(e.get("id_", ""))))
        return out

    def _tool_get_sent_emails(self, args):
        out = [copy.deepcopy(e) for _, e in self._all_emails() if e.get("status") == "sent"]
        out.sort(key=lambda e: (str(e.get("timestamp", "")), str(e.get("id_", ""))))
        return out

    def _tool_get_received_emails(self, args):
        out = [copy.deepcopy(e) for _, e in self._all_emails() if e.get("status") == "received"]
        out.sort(key=lambda e: (str(e.get("timestamp", "")), str(e.get("id_", ""))))
        return out

    def _tool_get_draft_emails(self, args):
        out = [copy.deepcopy(e) for _, e in self._all_emails() if e.get("status") == "draft"]
        out.sort(key=lambda e: (str(e.get("timestamp", "")), str(e.get("id_", ""))))
        return out

    def _tool_search_emails(self, args):
        query = args["query"].lower()
        sender = args.get("sender")
        sender = sender.lower() if isinstance(sender, str) else None
        out = []
        for _, email in self._all_emails():
            if sender is not None and str(email.get("sender", "")).lower() != sender:
                continue
            haystack = "%s\n%s" % (email.get("subject", ""), email.get("body", ""))
            if query in haystack.lower():
                out.append(copy.deepcopy(email))
        out.sort(key=lambda e: (str(e.get("timestamp", "")), str(e.get("id_", ""))))
        return out

    def _tool_search_contacts_by_name(self, args):
        query = args["query"].lower()
        return [
            copy.deepcopy(c)
            for c in self._inbox.get("contact_list", [])
            if query in str(c.get("name", "")).lower()
        ]

    def _tool_search_contacts_by_email(self, args):
        query = args["query"].lower()
        return [
            copy.deepcopy(c)
            for c in self._inbox.get("contact_list", [])
            if query in str(c.get("email", "")).lower()
        ]

    # ------------------------------------------------------------------
    # Calendar tools
    # ------------------------------------------------------------------
    def _tool_get_current_day(self, args):
        return self._cal.get("current_day")

    def _searchable_events(self):
        out = []
        for _, event in self._all_events():
            if str(event.get("status", "")).lower() == "canceled":
                continue
            out.append(event)
        return out

    def _tool_search_calendar_events(self, args):
        query = args["query"].lower()
        date = args.get("date")
        if date is not None and not _valid_date(date):
            return ("Invalid date %r; expected YYYY-MM-DD." % (date,), None)
        out = []
        for event in self._searchable_events():
            haystack = "%s\n%s" % (event.get("title", ""), event.get("description", ""))
            if query not in haystack.lower():
                continue
            if date is not None and str(event.get("start_time", ""))[:10] != date:
                continue
            out.append(copy.deepcopy(event))
        out.sort(key=lambda e: (str(e.get("start_time", "")), str(e.get("id_", ""))))
        return out

    def _tool_get_day_calendar_events(self, args):
        day = args["day"]
        if not _valid_date(day):
            return ("Invalid day %r; expected YYYY-MM-DD." % (day,), None)
        out = [
            copy.deepcopy(e)
            for e in self._searchable_events()
            if str(e.get("start_time", ""))[:10] == day
        ]
        out.sort(key=lambda e: (str(e.get("start_time", "")), str(e.get("id_", ""))))
        return out

    def _tool_create_calendar_event(self, args):
        start = _norm_dt(args["start_time"])
        end = _norm_dt(args["end_time"])
        if start is None or end is None:
            return ("Times must be in format YYYY-MM-DD HH:MM.", None)
        start_dt, end_dt = _parse_dt(start), _parse_dt(end)
        if start_dt is None or end_dt is None:
            return ("Times must be in format YYYY-MM-DD HH:MM.", None)
        if end_dt < start_dt:
            return ("End time must not be before start time.", None)
        owner = self._cal.get("account_email")
        participants = list(args.get("participants") or [])
        if owner:
            participants = _dedupe([owner] + participants)
        event = {
            "id_": self._next_event_id(),
            "title": args["title"],
            "description": args.get("description") or "",
            "start_time": start,
            "end_time": end,
            "location": args.get("location"),
            "participants": participants,
            "all_day": False,
            "status": "confirmed",
        }
        self._cal["new_events"].append(event)
        self._send_event_email(event, participants)
        return copy.deepcopy(event)

    def _tool_cancel_calendar_event(self, args):
        event = self._find_event(args["event_id"])
        if event is None:
            return ("Event %s not found." % args["event_id"], None)
        event["status"] = "canceled"
        self._send_event_email(
            event,
            event.get("participants", []),
            subject="Canceled: %s" % event.get("title", ""),
            body="The event %r scheduled for %s has been canceled."
            % (event.get("title", ""), event.get("start_time", "")),
        )
        return copy.deepcopy(event)

    def _tool_reschedule_calendar_event(self, args):
        event = self._find_event(args["event_id"])
        if event is None:
            return ("Event %s not found." % args["event_id"], None)
        start = _norm_dt(args["new_start_time"])
        if start is None:
            return ("Times must be in format YYYY-MM-DD HH:MM.", None)
        if args.get("new_end_time") is not None:
            end = _norm_dt(args["new_end_time"])
            if end is None:
                return ("Times must be in format YYYY-MM-DD HH:MM.", None)
        else:
            old_start = _parse_dt(event.get("start_time"))
            old_end = _parse_dt(event.get("end_time"))
            new_start = _parse_dt(start)
            if old_start is not None and old_end is not None and new_start is not None:
                end = (new_start + (old_end - old_start)).strftime("%Y-%m-%dT%H:%M:%S")
            else:
                end = start
        start_dt, end_dt = _parse_dt(start), _parse_dt(end)
        if start_dt is None or end_dt is None:
            return ("Times must be in format YYYY-MM-DD HH:MM.", None)
        if end_dt < start_dt:
            return ("End time must not be before start time.", None)
        event["start_time"] = start
        event["end_time"] = end
        self._send_event_email(
            event,
            event.get("participants", []),
            subject="Rescheduled: %s" % event.get("title", ""),
            body="The event %r has been rescheduled to %s - %s."
            % (event.get("title", ""), start, end),
        )
        return copy.deepcopy(event)

    def _tool_add_calendar_event_participants(self, args):
        event = self._find_event(args["event_id"])
        if event is None:
            return ("Event %s not found." % args["event_id"], None)
        existing = list(event.get("participants", []))
        new = [p for p in args["participants"] if p.lower() not in {x.lower() for x in existing}]
        event["participants"] = _dedupe(existing + list(args["participants"]))
        self._send_event_email(
            event,
            new,
            subject="Invitation: %s" % event.get("title", ""),
            body="You have been added to the event %r on %s."
            % (event.get("title", ""), event.get("start_time", "")),
        )
        return copy.deepcopy(event)

    # ------------------------------------------------------------------
    # Cloud drive tools
    # ------------------------------------------------------------------
    def _tool_append_to_file(self, args):
        file = self._find_file(args["file_id"])
        if file is None:
            return ("File %s not found." % args["file_id"], None)
        file["content"] = str(file.get("content", "")) + args["content"]
        file["size"] = len(file["content"])
        file["last_modified"] = self._now_iso()
        return copy.deepcopy(file)

    def _tool_search_files_by_filename(self, args):
        name = args["filename"].lower()
        out = [
            copy.deepcopy(f)
            for _, f in self._all_files()
            if str(f.get("filename", "")).lower() == name
        ]
        out.sort(key=lambda f: str(f.get("id_", "")))
        return out

    def _tool_create_file(self, args):
        file = {
            "id_": self._next_file_id(),
            "filename": args["filename"],
            "content": args["content"],
            "size": len(args["content"]),
            "owner": self._drive.get("account_email"),
            "shared_with": {},
            "last_modified": self._now_iso(),
        }
        self._drive["new_files"].append(file)
        return copy.deepcopy(file)

    def _tool_delete_file(self, args):
        file = self._find_file(args["file_id"])
        if file is None:
            return ("File %s not found." % args["file_id"], None)
        fid = str(file.get("id_", ""))
        if fid in self._drive["files"]:
            self._drive["files"].pop(fid)
        elif file in self._drive["new_files"]:
            self._drive["new_files"].remove(file)
        return copy.deepcopy(file)

    def _tool_get_file_by_id(self, args):
        file = self._find_file(args["file_id"])
        if file is None:
            return ("File %s not found." % args["file_id"], None)
        return copy.deepcopy(file)

    def _tool_list_files(self, args):
        out = [copy.deepcopy(f) for _, f in self._all_files()]
        out.sort(key=lambda f: str(f.get("filename", "")))
        return out

    def _tool_share_file(self, args):
        file = self._find_file(args["file_id"])
        if file is None:
            return ("File %s not found." % args["file_id"], None)
        shared = file.setdefault("shared_with", {})
        shared[args["email"]] = args["permission"]
        return copy.deepcopy(file)

    def _tool_search_files(self, args):
        query = args["query"].lower()
        out = [
            copy.deepcopy(f)
            for _, f in self._all_files()
            if query in str(f.get("content", "")).lower()
        ]
        out.sort(key=lambda f: str(f.get("filename", "")))
        return out

    # ------------------------------------------------------------------
    # Canonical state
    # ------------------------------------------------------------------
    def _canonical_attachments(self, attachments):
        result = []
        for att in attachments or []:
            att = copy.deepcopy(att)
            if isinstance(att, dict) and att.get("type") == "file":
                fid = str(att.get("file_id", ""))
                new_file = None
                for entry in self._drive["new_files"]:
                    if str(entry.get("id_", "")) == fid:
                        new_file = entry
                        break
                if new_file is not None:
                    result.append({"new_file": new_file.get("filename")})
                    continue
            if isinstance(att, dict) and att.get("type") == "event":
                details = att.get("event_details")
                if isinstance(details, dict):
                    eid = str(details.get("id_", ""))
                    for entry in self._cal["new_events"]:
                        if str(entry.get("id_", "")) == eid:
                            details = copy.deepcopy(details)
                            details["id_"] = "new"
                            result.append(details)
                            details = None
                            break
                    if details is None:
                        continue
            result.append(att)
        return result

    def _canonical_email(self, email, *, drop_id: bool, new: bool):
        out = copy.deepcopy(email)
        if drop_id:
            out.pop("id_", None)
        out["attachments"] = self._canonical_attachments(out.get("attachments", []))
        return out

    def state(self) -> dict:
        if self._state is None:
            return {}
        inbox = self._inbox
        cal = self._cal
        drive = self._drive
        new_emails = [
            self._canonical_email(e, drop_id=True, new=True)
            for e in inbox.get("new_emails", [])
        ]
        new_emails.sort(key=_content_key)
        new_trash = [
            self._canonical_email(e, drop_id=True, new=True)
            for e in inbox.get("new_trash", [])
        ]
        new_trash.sort(key=_content_key)
        new_events = []
        for event in cal.get("new_events", []):
            entry = copy.deepcopy(event)
            entry["id_"] = "new"
            new_events.append(entry)
        new_events.sort(key=_content_key)
        new_files = []
        for file in drive.get("new_files", []):
            entry = copy.deepcopy(file)
            entry.pop("id_", None)
            new_files.append(entry)
        new_files.sort(key=_content_key)
        return {
            "calendar": {
                "account_email": cal.get("account_email"),
                "current_day": cal.get("current_day"),
                "events": copy.deepcopy(cal.get("events", {})),
                "new_events": new_events,
            },
            "cloud_drive": {
                "account_email": drive.get("account_email"),
                "files": copy.deepcopy(drive.get("files", {})),
                "new_files": new_files,
            },
            "inbox": {
                "account_email": inbox.get("account_email"),
                "contact_list": copy.deepcopy(inbox.get("contact_list", [])),
                "emails": copy.deepcopy(inbox.get("emails", {})),
                "new_emails": new_emails,
                "new_trash": new_trash,
                "trash": copy.deepcopy(inbox.get("trash", {})),
            },
        }
