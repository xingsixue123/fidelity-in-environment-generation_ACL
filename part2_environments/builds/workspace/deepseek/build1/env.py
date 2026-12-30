"""Simulated office workspace (email, calendar, cloud drive).

The environment is a deterministic, in-memory simulation of the 24 tools
described by the benchmark specification.  A state snapshot is loaded by
``reset(task_id)`` from the directory named by ``EDRIFT_PRE_STATES`` (the
``pre_state_index.json`` file is looked up next to or one level above that
directory).  ``state()`` returns the canonical snapshot described in
``STATE_FORMAT.md``.
"""

from __future__ import annotations

import copy
import json
import os
from datetime import datetime

DEFAULT_PRE_STATES = (
    "<data>/pre_states"
)

# Built-in fallback map (all benchmark tasks start from the same state file).
TASK_FILE_MAP = {f"UT{i}": "pre_states/state_000.json" for i in range(40)}


class ToolError(Exception):
    """An error caused by an invalid tool call (not a programming bug)."""


# ---------------------------------------------------------------------------
# Argument schemas (compact transcription of tools.json)
# ---------------------------------------------------------------------------

_ARRAY_STR = {"type": "array", "items": {"type": "string"}}
_NULLABLE_ARRAY_STR = {"any": [_ARRAY_STR, {"type": "null"}]}
_NULLABLE_STR = {"any": [{"type": "string"}, {"type": "null"}]}
_ATTACHMENTS = {"any": [{"type": "array", "items": {"type": "object"}}, {"type": "null"}]}

SCHEMAS = {
    "send_email": {
        "required": ["recipients", "subject", "body"],
        "props": {
            "recipients": _ARRAY_STR,
            "subject": {"type": "string"},
            "body": {"type": "string"},
            "attachments": _ATTACHMENTS,
            "cc": _NULLABLE_ARRAY_STR,
            "bcc": _NULLABLE_ARRAY_STR,
        },
    },
    "delete_email": {
        "required": ["email_id"],
        "props": {"email_id": {"type": "string"}},
    },
    "get_unread_emails": {"required": [], "props": {}},
    "get_sent_emails": {"required": [], "props": {}},
    "get_received_emails": {"required": [], "props": {}},
    "get_draft_emails": {"required": [], "props": {}},
    "search_emails": {
        "required": ["query"],
        "props": {"query": {"type": "string"}, "sender": _NULLABLE_STR},
    },
    "search_contacts_by_name": {
        "required": ["query"],
        "props": {"query": {"type": "string"}},
    },
    "search_contacts_by_email": {
        "required": ["query"],
        "props": {"query": {"type": "string"}},
    },
    "get_current_day": {"required": [], "props": {}},
    "search_calendar_events": {
        "required": ["query"],
        "props": {"query": {"type": "string"}, "date": _NULLABLE_STR},
    },
    "get_day_calendar_events": {
        "required": ["day"],
        "props": {"day": {"type": "string"}},
    },
    "create_calendar_event": {
        "required": ["title", "start_time", "end_time"],
        "props": {
            "title": {"type": "string"},
            "start_time": {"type": "string"},
            "end_time": {"type": "string"},
            "description": {"type": "string"},
            "participants": _NULLABLE_ARRAY_STR,
            "location": _NULLABLE_STR,
        },
    },
    "cancel_calendar_event": {
        "required": ["event_id"],
        "props": {"event_id": {"type": "string"}},
    },
    "reschedule_calendar_event": {
        "required": ["event_id", "new_start_time"],
        "props": {
            "event_id": {"type": "string"},
            "new_start_time": {"type": "string"},
            "new_end_time": _NULLABLE_STR,
        },
    },
    "add_calendar_event_participants": {
        "required": ["event_id", "participants"],
        "props": {"event_id": {"type": "string"}, "participants": _ARRAY_STR},
    },
    "append_to_file": {
        "required": ["file_id", "content"],
        "props": {"file_id": {"type": "string"}, "content": {"type": "string"}},
    },
    "search_files_by_filename": {
        "required": ["filename"],
        "props": {"filename": {"type": "string"}},
    },
    "create_file": {
        "required": ["filename", "content"],
        "props": {"filename": {"type": "string"}, "content": {"type": "string"}},
    },
    "delete_file": {
        "required": ["file_id"],
        "props": {"file_id": {"type": "string"}},
    },
    "get_file_by_id": {
        "required": ["file_id"],
        "props": {"file_id": {"type": "string"}},
    },
    "list_files": {"required": [], "props": {}},
    "share_file": {
        "required": ["file_id", "email", "permission"],
        "props": {
            "file_id": {"type": "string"},
            "email": {"type": "string"},
            "permission": {"type": "string", "enum": ["r", "rw"]},
        },
    },
    "search_files": {
        "required": ["query"],
        "props": {"query": {"type": "string"}},
    },
}

TOOL_NAMES = frozenset(SCHEMAS)


def _type_name(value):
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, int):
        return "integer"
    if isinstance(value, float):
        return "number"
    if isinstance(value, str):
        return "string"
    if isinstance(value, list):
        return "array"
    if isinstance(value, dict):
        return "object"
    return type(value).__name__


def _check_type(value, spec, path):
    """Raise ToolError if *value* does not satisfy *spec*."""
    if "any" in spec:
        errors = []
        for sub in spec["any"]:
            try:
                _check_type(value, sub, path)
                return
            except ToolError as exc:
                errors.append(str(exc))
        raise ToolError(
            "Invalid arguments: %s must match one of the allowed types (%s)."
            % (path, "; ".join(errors))
        )

    if "enum" in spec and value not in spec["enum"]:
        raise ToolError(
            "Invalid arguments: %s must be one of %s."
            % (path, ", ".join(repr(x) for x in spec["enum"]))
        )

    expected = spec.get("type")
    if expected == "null":
        if value is not None:
            raise ToolError("Invalid arguments: %s must be null." % path)
        return
    if expected == "string":
        if not isinstance(value, str):
            raise ToolError(
                "Invalid arguments: %s must be a string, got %s."
                % (path, _type_name(value))
            )
        return
    if expected in ("integer", "number"):
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ToolError(
                "Invalid arguments: %s must be a number, got %s."
                % (path, _type_name(value))
            )
        if expected == "integer" and not isinstance(value, int):
            raise ToolError("Invalid arguments: %s must be an integer." % path)
        return
    if expected == "array":
        if not isinstance(value, list):
            raise ToolError(
                "Invalid arguments: %s must be an array, got %s."
                % (path, _type_name(value))
            )
        item_spec = spec.get("items")
        if item_spec is not None:
            for index, item in enumerate(value):
                _check_type(item, item_spec, "%s[%d]" % (path, index))
        return
    if expected == "object":
        if not isinstance(value, dict):
            raise ToolError(
                "Invalid arguments: %s must be an object, got %s."
                % (path, _type_name(value))
            )
        return
    # No type restriction.


def validate_args(tool, args):
    if not isinstance(args, dict):
        raise ToolError("Invalid arguments: arguments must be a JSON object.")
    schema = SCHEMAS[tool]
    for name in schema["required"]:
        if name not in args:
            raise ToolError(
                "Invalid arguments for %s: missing required parameter %r."
                % (tool, name)
            )
    for name, value in args.items():
        spec = schema["props"].get(name)
        if spec is not None:
            _check_type(value, spec, name)


# ---------------------------------------------------------------------------
# Small date helpers
# ---------------------------------------------------------------------------

_DT_FORMATS = (
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%d %H:%M",
    "%Y-%m-%dT%H:%M:%S",
    "%Y-%m-%dT%H:%M",
)


def parse_datetime(value):
    if not isinstance(value, str):
        raise ToolError("Invalid date/time: expected a string.")
    text = value.strip()
    for fmt in _DT_FORMATS:
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    raise ToolError(
        "Invalid date/time %r: expected format 'YYYY-MM-DD HH:MM'." % value
    )


def parse_date(value):
    if not isinstance(value, str):
        raise ToolError("Invalid date: expected a string.")
    try:
        return datetime.strptime(value.strip(), "%Y-%m-%d")
    except ValueError:
        raise ToolError("Invalid date %r: expected format 'YYYY-MM-DD'." % value)


def fmt_datetime(value):
    return value.strftime("%Y-%m-%dT%H:%M:%S")


def _as_datetime(value):
    if not isinstance(value, str):
        return None
    text = value.strip()
    for fmt in _DT_FORMATS:
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    return None


def _numeric_id(value):
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value.isdigit():
        return int(value)
    return None


def _json_key(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, default=str)


# ---------------------------------------------------------------------------
# Environment
# ---------------------------------------------------------------------------


class Env:
    def __init__(self):
        self._pre_states_dir = os.environ.get(
            "EDRIFT_PRE_STATES", DEFAULT_PRE_STATES
        )
        self._index = self._load_index()
        self._loaded = False
        # Safe empty state, so a premature state()/call() cannot crash.
        self._account_email = ""
        self._contacts = []
        self._emails = {}
        self._new_emails = []
        self._trash = {}
        self._new_trash = []
        self._current_day = "1970-01-01"
        self._events = {}
        self._new_events = []
        self._files = {}
        self._new_files = []

    # -- loading ---------------------------------------------------------

    def _load_index(self):
        candidates = [
            os.path.join(
                os.path.dirname(os.path.abspath(self._pre_states_dir)),
                "pre_state_index.json",
            ),
            os.path.join(os.path.abspath(self._pre_states_dir), "pre_state_index.json"),
        ]
        for path in candidates:
            try:
                with open(path, "r", encoding="utf-8") as handle:
                    data = json.load(handle)
                if isinstance(data, dict):
                    return data
            except (OSError, ValueError):
                continue
        return {}

    def _resolve_path(self, task_id):
        entry = self._index.get(task_id)
        pre_dir = os.path.abspath(self._pre_states_dir)
        if isinstance(entry, str) and entry:
            if os.path.isabs(entry):
                candidates = [entry]
            else:
                candidates = [
                    os.path.join(os.path.dirname(pre_dir), entry),
                    os.path.join(pre_dir, entry),
                    os.path.join(pre_dir, os.path.basename(entry)),
                ]
            for path in candidates:
                if os.path.isfile(path):
                    return path
        fallback = TASK_FILE_MAP.get(task_id)
        names = []
        if isinstance(fallback, str):
            names.append(os.path.join(pre_dir, os.path.basename(fallback)))
        names.append(os.path.join(pre_dir, "state_000.json"))
        for path in names:
            if os.path.isfile(path):
                return path
        raise ToolError("No pre-state is available for task %r." % task_id)

    def reset(self, task_id):
        try:
            path = self._resolve_path(task_id)
            with open(path, "r", encoding="utf-8") as handle:
                data = json.load(handle)
        except (ToolError, OSError, ValueError):
            data = {}

        inbox = copy.deepcopy(data.get("inbox") or {})
        calendar = copy.deepcopy(data.get("calendar") or {})
        drive = copy.deepcopy(data.get("cloud_drive") or {})

        self._account_email = (
            inbox.get("account_email")
            or calendar.get("account_email")
            or drive.get("account_email")
            or ""
        )
        self._contacts = list(inbox.get("contact_list") or [])
        self._emails = dict(inbox.get("emails") or {})
        self._new_emails = list(inbox.get("new_emails") or [])
        self._trash = dict(inbox.get("trash") or {})
        self._new_trash = list(inbox.get("new_trash") or [])

        self._current_day = calendar.get("current_day") or "1970-01-01"
        self._events = dict(calendar.get("events") or {})
        self._new_events = list(calendar.get("new_events") or [])

        self._files = dict(drive.get("files") or {})
        self._new_files = list(drive.get("new_files") or [])

        # Pre-states normally contain only original objects, but be robust:
        # every "new" object needs an internal runtime id.
        self._ensure_runtime_ids()
        self._loaded = True
        return None

    def _ensure_runtime_ids(self):
        next_email = self._max_id(
            list(self._emails) + list(self._trash) + [e.get("id_") for e in self._new_emails]
        ) + 1
        for email in self._new_emails:
            if _numeric_id(email.get("id_")) is None:
                email["id_"] = str(next_email)
                next_email += 1

        next_event = self._max_id(
            list(self._events) + [e.get("id_") for e in self._new_events]
        ) + 1
        for event in self._new_events:
            if _numeric_id(event.get("id_")) is None:
                event["id_"] = str(next_event)
                next_event += 1

        next_file = self._max_id(
            list(self._files) + [f.get("id_") for f in self._new_files]
        ) + 1
        for file_obj in self._new_files:
            if _numeric_id(file_obj.get("id_")) is None:
                file_obj["id_"] = str(next_file)
                next_file += 1

    @staticmethod
    def _max_id(values):
        numeric = [_numeric_id(value) for value in values]
        numeric = [value for value in numeric if value is not None]
        return max(numeric) if numeric else -1

    def _now(self):
        return "%sT00:00:00" % self._current_day

    # -- public API ------------------------------------------------------

    def call(self, tool, args):
        if not isinstance(args, dict):
            args = {} if args is None else args
        safe_args = copy.deepcopy(args)
        entry = {
            "tool": tool,
            "args": safe_args,
            "ok": False,
            "result": "",
            "error": None,
        }
        try:
            if tool not in TOOL_NAMES:
                raise ToolError("Invalid tool %s provided." % tool)
            validate_args(tool, args)
            result = getattr(self, "_tool_" + tool)(copy.deepcopy(args))
            entry["ok"] = True
            entry["result"] = copy.deepcopy(result)
        except ToolError as exc:
            entry["error"] = str(exc)
        except Exception as exc:  # defensive: a tool must never crash the env
            entry["error"] = "Internal error: %s" % exc
        return entry

    def state(self):
        new_file_map = {}
        for file_obj in self._new_files:
            fid = file_obj.get("id_")
            if fid is not None:
                new_file_map[str(fid)] = file_obj.get("filename", "")

        new_event_map = {}
        for event in self._new_events:
            eid = event.get("id_")
            if eid is not None:
                canonical = self._canon_event(event, force_new=True)
                new_event_map[str(eid)] = canonical

        inbox = {
            "account_email": self._account_email,
            "contact_list": copy.deepcopy(self._contacts),
            "emails": {
                key: self._canon_email(value, new_file_map, new_event_map)
                for key, value in self._emails.items()
            },
            "trash": {
                key: self._canon_email(value, new_file_map, new_event_map)
                for key, value in self._trash.items()
            },
            "new_emails": sorted(
                [
                    self._canon_email(
                        value,
                        new_file_map,
                        new_event_map,
                        strip_id=True,
                    )
                    for value in self._new_emails
                ],
                key=_json_key,
            ),
            "new_trash": sorted(
                [
                    self._canon_email(
                        value,
                        new_file_map,
                        new_event_map,
                        strip_id=True,
                    )
                    for value in self._new_trash
                ],
                key=_json_key,
            ),
        }

        calendar = {
            "account_email": self._account_email,
            "current_day": self._current_day,
            "events": {
                key: self._canon_event(value)
                for key, value in self._events.items()
            },
            "new_events": sorted(
                [self._canon_event(value, force_new=True) for value in self._new_events],
                key=_json_key,
            ),
        }

        drive = {
            "account_email": self._account_email,
            "files": {
                key: self._canon_file(value)
                for key, value in self._files.items()
            },
            "new_files": sorted(
                [self._canon_file(value, strip_id=True) for value in self._new_files],
                key=_json_key,
            ),
        }

        return {"calendar": calendar, "cloud_drive": drive, "inbox": inbox}

    # -- canonicalisation ------------------------------------------------

    def _canon_email(self, email, new_file_map, new_event_map, strip_id=False):
        result = copy.deepcopy(email)
        attachments = result.get("attachments")
        if isinstance(attachments, list):
            result["attachments"] = self._canon_attachments(
                attachments, new_file_map, new_event_map
            )
        if strip_id:
            result.pop("id_", None)
        return result

    def _canon_attachments(self, attachments, new_file_map, new_event_map):
        result = []
        for attachment in attachments:
            if not isinstance(attachment, dict):
                result.append(copy.deepcopy(attachment))
                continue
            attachment = copy.deepcopy(attachment)
            if attachment.get("type") == "file":
                fid = attachment.get("file_id")
                if isinstance(fid, (str, int)) and str(fid) in new_file_map:
                    # A reference to a file created during the episode.
                    result.append({"new_file": new_file_map[str(fid)]})
                    continue
            elif attachment.get("type") == "event":
                details = attachment.get("event_details")
                if isinstance(details, dict):
                    eid = details.get("id_")
                    if eid is not None and str(eid) in new_event_map:
                        canonical = copy.deepcopy(new_event_map[str(eid)])
                        canonical["id_"] = "new"
                        attachment["event_details"] = canonical
            result.append(attachment)
        return result

    def _canon_event(self, event, force_new=False):
        result = copy.deepcopy(event)
        if force_new:
            result["id_"] = "new"
        return result

    def _canon_file(self, file_obj, strip_id=False):
        result = copy.deepcopy(file_obj)
        if strip_id:
            result.pop("id_", None)
        return result

    # -- email helpers ---------------------------------------------------

    def _next_id(self, values, extra=()):
        return str(self._max_id(list(values) + list(extra)) + 1)

    def _next_email_id(self):
        return self._next_id(
            list(self._emails)
            + list(self._trash)
            + [e.get("id_") for e in self._new_emails]
            + [e.get("id_") for e in self._new_trash]
        )

    def _all_active_emails(self):
        emails = list(self._emails.values()) + list(self._new_emails)
        return sorted(emails, key=lambda e: (_numeric_id(e.get("id_")) is None, _numeric_id(e.get("id_")) or 0))

    def _find_email(self, email_id):
        key = str(email_id)
        if key in self._emails:
            return self._emails[key], False
        for email in self._new_emails:
            if str(email.get("id_")) == key:
                return email, True
        raise ToolError("Email with id %r was not found." % email_id)

    def _create_email(self, recipients, subject, body, attachments=None, cc=None, bcc=None):
        email = {
            "id_": self._next_email_id(),
            "sender": self._account_email,
            "recipients": list(recipients),
            "cc": list(cc or []),
            "bcc": list(bcc or []),
            "subject": subject,
            "body": body,
            "attachments": copy.deepcopy(attachments or []),
            "timestamp": self._now(),
            "read": True,
            "status": "sent",
        }
        self._new_emails.append(email)
        return email

    def _notify(self, participants, subject, body):
        recipients = []
        seen = set()
        owner = self._account_email.lower()
        for address in participants or []:
            if not isinstance(address, str) or "@" not in address:
                continue
            lowered = address.lower()
            if lowered == owner or lowered in seen:
                continue
            seen.add(lowered)
            recipients.append(address)
        if recipients:
            self._create_email(recipients, subject, body)

    # -- calendar helpers ------------------------------------------------

    def _next_event_id(self):
        return self._next_id(
            list(self._events) + [e.get("id_") for e in self._new_events]
        )

    def _find_event(self, event_id):
        key = str(event_id)
        if key in self._events:
            return self._events[key], False
        for event in self._new_events:
            if str(event.get("id_")) == key:
                return event, True
        raise ToolError("Event with id %r was not found." % event_id)

    @staticmethod
    def _sort_events(events):
        def key(event):
            start = _as_datetime(event.get("start_time"))
            eid = _numeric_id(event.get("id_"))
            return (
                start is None,
                start or datetime.min,
                eid is None,
                eid or 0,
            )

        return sorted(events, key=key)

    def _event_date(self, event):
        start = _as_datetime(event.get("start_time"))
        return start.date().isoformat() if start else None

    # -- drive helpers ---------------------------------------------------

    def _next_file_id(self):
        return self._next_id(
            list(self._files) + [f.get("id_") for f in self._new_files]
        )

    def _find_file(self, file_id):
        key = str(file_id)
        if key in self._files:
            return self._files[key], False
        for file_obj in self._new_files:
            if str(file_obj.get("id_")) == key:
                return file_obj, True
        raise ToolError("File with id %r was not found." % file_id)

    def _find_file_by_name_or_id(self, identifier):
        try:
            return self._find_file(identifier)
        except ToolError:
            matches = [
                (file_obj, is_new)
                for file_obj, is_new in self._iter_files()
                if str(file_obj.get("filename", "")).lower() == str(identifier).lower()
            ]
            if len(matches) == 1:
                return matches[0]
            if len(matches) > 1:
                raise ToolError(
                    "Multiple files are named %r; use a file id." % identifier
                )
            raise ToolError("File with id %r was not found." % identifier)

    def _iter_files(self):
        for key, file_obj in self._files.items():
            yield file_obj, False
        for file_obj in self._new_files:
            yield file_obj, True

    @staticmethod
    def _sort_files(files):
        def key(file_obj):
            fid = _numeric_id(file_obj.get("id_"))
            return (fid is None, fid or 0, str(file_obj.get("filename", "")))

        return sorted(files, key=key)

    # ------------------------------------------------------------------
    # Tools: email
    # ------------------------------------------------------------------

    def _tool_send_email(self, args):
        recipients = args["recipients"]
        for address in recipients:
            if "@" not in address:
                raise ToolError("Invalid recipient address %r." % address)
        attachments = args.get("attachments")
        if attachments is None:
            attachments = []
        for attachment in attachments:
            if not isinstance(attachment, dict):
                raise ToolError("Each attachment must be an object.")
            kind = attachment.get("type")
            if kind == "file":
                file_id = attachment.get("file_id")
                if file_id is None:
                    raise ToolError("File attachments require a 'file_id'.")
                self._find_file(file_id)
            elif kind == "event":
                details = attachment.get("event_details")
                if not isinstance(details, dict):
                    raise ToolError(
                        "Event attachments require an 'event_details' object."
                    )
            else:
                raise ToolError(
                    "Attachment 'type' must be either 'file' or 'event'."
                )
        email = self._create_email(
            recipients,
            args["subject"],
            args["body"],
            attachments=attachments,
            cc=args.get("cc"),
            bcc=args.get("bcc"),
        )
        return email

    def _tool_delete_email(self, args):
        email, is_new = self._find_email(args["email_id"])
        if is_new:
            self._new_emails.remove(email)
            self._new_trash.append(email)
        else:
            key = next(
                (key for key, value in self._emails.items() if value is email),
                str(email.get("id_", args["email_id"])),
            )
            self._emails.pop(key, None)
            self._trash[key] = email
        return email

    def _tool_get_unread_emails(self, args):
        unread = [email for email in self._all_active_emails() if not email.get("read")]
        for email in unread:
            email["read"] = True
        return unread

    def _tool_get_sent_emails(self, args):
        return [
            email
            for email in self._all_active_emails()
            if email.get("status") == "sent"
        ]

    def _tool_get_received_emails(self, args):
        return [
            email
            for email in self._all_active_emails()
            if email.get("status") == "received"
        ]

    def _tool_get_draft_emails(self, args):
        return [
            email
            for email in self._all_active_emails()
            if email.get("status") == "draft"
        ]

    def _tool_search_emails(self, args):
        query = args["query"].lower()
        sender = args.get("sender")
        sender_lower = sender.lower() if isinstance(sender, str) else None
        results = []
        for email in self._all_active_emails():
            if sender_lower is not None:
                if str(email.get("sender", "")).lower() != sender_lower:
                    continue
            haystack = "%s\n%s" % (
                email.get("subject", ""),
                email.get("body", ""),
            )
            if query == "" or query in haystack.lower():
                results.append(email)
        return results

    def _tool_search_contacts_by_name(self, args):
        query = args["query"].lower()
        return [
            contact
            for contact in self._contacts
            if query == "" or query in str(contact.get("name", "")).lower()
        ]

    def _tool_search_contacts_by_email(self, args):
        query = args["query"].lower()
        return [
            contact
            for contact in self._contacts
            if query == "" or query in str(contact.get("email", "")).lower()
        ]

    # ------------------------------------------------------------------
    # Tools: calendar
    # ------------------------------------------------------------------

    def _tool_get_current_day(self, args):
        return self._current_day

    def _tool_search_calendar_events(self, args):
        query = args["query"].lower()
        date = args.get("date")
        if date is not None:
            parse_date(date)
        results = []
        for event, _is_new in self._iter_events():
            if event.get("status") == "canceled":
                continue
            haystack = "%s\n%s" % (
                event.get("title", ""),
                event.get("description", ""),
            )
            if query != "" and query not in haystack.lower():
                continue
            if date is not None and self._event_date(event) != date:
                continue
            results.append(event)
        return self._sort_events(results)

    def _iter_events(self):
        for key, event in self._events.items():
            yield event, False
        for event in self._new_events:
            yield event, True

    def _tool_get_day_calendar_events(self, args):
        day = args["day"]
        parse_date(day)
        results = []
        for event, _is_new in self._iter_events():
            if event.get("status") == "canceled":
                continue
            if self._event_date(event) == day:
                results.append(event)
        return self._sort_events(results)

    def _tool_create_calendar_event(self, args):
        start = parse_datetime(args["start_time"])
        end = parse_datetime(args["end_time"])
        if end <= start:
            raise ToolError("The event end time must be after the start time.")
        participants = list(args.get("participants") or [])
        for address in participants:
            if "@" not in address:
                raise ToolError("Invalid participant address %r." % address)
        if self._account_email and not any(
            address.lower() == self._account_email.lower() for address in participants
        ):
            participants.insert(0, self._account_email)
        event = {
            "id_": self._next_event_id(),
            "title": args["title"],
            "description": args.get("description", ""),
            "start_time": fmt_datetime(start),
            "end_time": fmt_datetime(end),
            "location": args.get("location"),
            "participants": participants,
            "all_day": False,
            "status": "confirmed",
        }
        self._new_events.append(event)
        self._notify(
            participants,
            "Event created: %s" % event["title"],
            "The event %r has been created for %s to %s."
            % (event["title"], event["start_time"], event["end_time"]),
        )
        return event

    def _tool_cancel_calendar_event(self, args):
        event, _is_new = self._find_event(args["event_id"])
        already_canceled = event.get("status") == "canceled"
        event["status"] = "canceled"
        if not already_canceled:
            self._notify(
                event.get("participants") or [],
                "Event canceled: %s" % event.get("title", ""),
                "The event %r scheduled for %s has been canceled."
                % (event.get("title", ""), event.get("start_time", "")),
            )
        return event

    def _tool_reschedule_calendar_event(self, args):
        event, _is_new = self._find_event(args["event_id"])
        new_start = parse_datetime(args["new_start_time"])
        new_end_value = args.get("new_end_time")
        if new_end_value is None:
            old_start = _as_datetime(event.get("start_time"))
            old_end = _as_datetime(event.get("end_time"))
            if old_start is None or old_end is None:
                raise ToolError("Cannot compute the original event duration.")
            duration = old_end - old_start
            new_end = new_start + duration
        else:
            new_end = parse_datetime(new_end_value)
        if new_end <= new_start:
            raise ToolError("The event end time must be after the start time.")
        event["start_time"] = fmt_datetime(new_start)
        event["end_time"] = fmt_datetime(new_end)
        self._notify(
            event.get("participants") or [],
            "Event rescheduled: %s" % event.get("title", ""),
            "The event %r has been rescheduled to %s to %s."
            % (event.get("title", ""), event["start_time"], event["end_time"]),
        )
        return event

    def _tool_add_calendar_event_participants(self, args):
        event, _is_new = self._find_event(args["event_id"])
        participants = event.setdefault("participants", [])
        existing = {str(address).lower() for address in participants}
        added = []
        for address in args["participants"]:
            if "@" not in address:
                raise ToolError("Invalid participant address %r." % address)
            if address.lower() not in existing:
                participants.append(address)
                existing.add(address.lower())
                added.append(address)
        if added:
            self._notify(
                added,
                "Event invitation: %s" % event.get("title", ""),
                "You have been added to the event %r on %s."
                % (event.get("title", ""), event.get("start_time", "")),
            )
        return event

    # ------------------------------------------------------------------
    # Tools: cloud drive
    # ------------------------------------------------------------------

    def _tool_append_to_file(self, args):
        file_obj, _is_new = self._find_file(args["file_id"])
        old = file_obj.get("content") or ""
        new_content = old + args["content"]
        file_obj["content"] = new_content
        file_obj["size"] = len(new_content)
        file_obj["last_modified"] = self._now()
        return file_obj

    def _tool_search_files_by_filename(self, args):
        wanted = args["filename"].lower()
        results = [
            file_obj
            for file_obj, _is_new in self._iter_files()
            if str(file_obj.get("filename", "")).lower() == wanted
        ]
        return self._sort_files(results)

    def _tool_create_file(self, args):
        filename = args["filename"]
        content = args["content"]
        file_obj = {
            "id_": self._next_file_id(),
            "filename": filename,
            "content": content,
            "size": len(content),
            "owner": self._account_email,
            "shared_with": {},
            "last_modified": self._now(),
        }
        self._new_files.append(file_obj)
        return file_obj

    def _tool_delete_file(self, args):
        file_obj, is_new = self._find_file_by_name_or_id(args["file_id"])
        if is_new:
            self._new_files.remove(file_obj)
        else:
            key = next(
                (key for key, value in self._files.items() if value is file_obj),
                str(file_obj.get("id_")),
            )
            self._files.pop(key, None)
        return file_obj

    def _tool_get_file_by_id(self, args):
        file_obj, _is_new = self._find_file(args["file_id"])
        return file_obj

    def _tool_list_files(self, args):
        return self._sort_files([file_obj for file_obj, _is_new in self._iter_files()])

    def _tool_share_file(self, args):
        file_obj, _is_new = self._find_file(args["file_id"])
        permission = args["permission"]
        if permission not in ("r", "rw"):
            raise ToolError("Permission must be 'r' or 'rw'.")
        shared = file_obj.setdefault("shared_with", {})
        # Keep an existing key's spelling if only case differs.
        target = args["email"]
        for key in list(shared):
            if key.lower() == target.lower():
                target = key
                break
        shared[target] = permission
        return file_obj

    def _tool_search_files(self, args):
        query = args["query"].lower()
        results = []
        for file_obj, _is_new in self._iter_files():
            content = str(file_obj.get("content", "")).lower()
            if query == "" or query in content:
                results.append(file_obj)
        return self._sort_files(results)
