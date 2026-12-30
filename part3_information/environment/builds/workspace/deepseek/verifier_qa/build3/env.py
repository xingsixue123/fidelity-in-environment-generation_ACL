"""Simulated office workspace environment (email, calendar, cloud drive).

Implements all 24 tools described in the task specification against the
pre-states supplied through the EDRIFT_PRE_STATES directory.
"""

import copy
import json
import os
import re
from datetime import datetime


DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)

# The pre-state index for this benchmark (all tasks share state_000.json).
TASK_TO_FILE = {f"UT{i}": "state_000.json" for i in range(40)}


TOOL_SCHEMAS = {
    "send_email": {
        "type": "object",
        "required": ["recipients", "subject", "body"],
        "properties": {
            "recipients": {"type": "array", "items": {"type": "string"}},
            "subject": {"type": "string"},
            "body": {"type": "string"},
            "attachments": {
                "anyOf": [
                    {"type": "array", "items": {"type": "object"}},
                    {"type": "null"},
                ]
            },
            "cc": {
                "anyOf": [
                    {"type": "array", "items": {"type": "string"}},
                    {"type": "null"},
                ]
            },
            "bcc": {
                "anyOf": [
                    {"type": "array", "items": {"type": "string"}},
                    {"type": "null"},
                ]
            },
        },
    },
    "delete_email": {
        "type": "object",
        "required": ["email_id"],
        "properties": {"email_id": {"type": "string"}},
    },
    "get_unread_emails": {"type": "object", "properties": {}},
    "get_sent_emails": {"type": "object", "properties": {}},
    "get_received_emails": {"type": "object", "properties": {}},
    "get_draft_emails": {"type": "object", "properties": {}},
    "search_emails": {
        "type": "object",
        "required": ["query"],
        "properties": {
            "query": {"type": "string"},
            "sender": {
                "anyOf": [{"type": "string"}, {"type": "null"}]
            },
        },
    },
    "search_contacts_by_name": {
        "type": "object",
        "required": ["query"],
        "properties": {"query": {"type": "string"}},
    },
    "search_contacts_by_email": {
        "type": "object",
        "required": ["query"],
        "properties": {"query": {"type": "string"}},
    },
    "get_current_day": {"type": "object", "properties": {}},
    "search_calendar_events": {
        "type": "object",
        "required": ["query"],
        "properties": {
            "query": {"type": "string"},
            "date": {"anyOf": [{"type": "string"}, {"type": "null"}]},
        },
    },
    "get_day_calendar_events": {
        "type": "object",
        "required": ["day"],
        "properties": {"day": {"type": "string"}},
    },
    "create_calendar_event": {
        "type": "object",
        "required": ["title", "start_time", "end_time"],
        "properties": {
            "title": {"type": "string"},
            "start_time": {"type": "string"},
            "end_time": {"type": "string"},
            "description": {"type": "string"},
            "participants": {
                "anyOf": [
                    {"type": "array", "items": {"type": "string"}},
                    {"type": "null"},
                ]
            },
            "location": {"anyOf": [{"type": "string"}, {"type": "null"}]},
        },
    },
    "cancel_calendar_event": {
        "type": "object",
        "required": ["event_id"],
        "properties": {"event_id": {"type": "string"}},
    },
    "reschedule_calendar_event": {
        "type": "object",
        "required": ["event_id", "new_start_time"],
        "properties": {
            "event_id": {"type": "string"},
            "new_start_time": {"type": "string"},
            "new_end_time": {"anyOf": [{"type": "string"}, {"type": "null"}]},
        },
    },
    "add_calendar_event_participants": {
        "type": "object",
        "required": ["event_id", "participants"],
        "properties": {
            "event_id": {"type": "string"},
            "participants": {"type": "array", "items": {"type": "string"}},
        },
    },
    "append_to_file": {
        "type": "object",
        "required": ["file_id", "content"],
        "properties": {
            "file_id": {"type": "string"},
            "content": {"type": "string"},
        },
    },
    "search_files_by_filename": {
        "type": "object",
        "required": ["filename"],
        "properties": {"filename": {"type": "string"}},
    },
    "create_file": {
        "type": "object",
        "required": ["filename", "content"],
        "properties": {
            "filename": {"type": "string"},
            "content": {"type": "string"},
        },
    },
    "delete_file": {
        "type": "object",
        "required": ["file_id"],
        "properties": {"file_id": {"type": "string"}},
    },
    "get_file_by_id": {
        "type": "object",
        "required": ["file_id"],
        "properties": {"file_id": {"type": "string"}},
    },
    "list_files": {"type": "object", "properties": {}},
    "share_file": {
        "type": "object",
        "required": ["file_id", "email", "permission"],
        "properties": {
            "file_id": {"type": "string"},
            "email": {"type": "string"},
            "permission": {"type": "string", "enum": ["r", "rw"]},
        },
    },
    "search_files": {
        "type": "object",
        "required": ["query"],
        "properties": {"query": {"type": "string"}},
    },
}


def _type_matches(value, expected):
    if expected == "object":
        return isinstance(value, dict)
    if expected == "array":
        return isinstance(value, list)
    if expected == "string":
        return isinstance(value, str)
    if expected == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if expected == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if expected == "boolean":
        return isinstance(value, bool)
    if expected == "null":
        return value is None
    return True


def _validate_schema(value, schema, path="args"):
    errors = []
    if not isinstance(schema, dict):
        return errors
    if "anyOf" in schema:
        for sub in schema["anyOf"]:
            if not _validate_schema(value, sub, path):
                return []
        return [f"{path}: value does not match any allowed type"]
    if "enum" in schema and value not in schema["enum"]:
        return [f"{path}: must be one of {schema['enum']}"]
    if "type" in schema and not _type_matches(value, schema["type"]):
        return [f"{path}: expected type {schema['type']}"]
    if isinstance(value, dict):
        for req in schema.get("required", []):
            if req not in value:
                errors.append(f"{path}: missing required field '{req}'")
        props = schema.get("properties", {})
        for key, val in value.items():
            if key in props:
                errors.extend(_validate_schema(val, props[key], f"{path}.{key}"))
            else:
                ap = schema.get("additionalProperties")
                if ap is False:
                    errors.append(f"{path}: unexpected field '{key}'")
                elif isinstance(ap, dict):
                    errors.extend(_validate_schema(val, ap, f"{path}.{key}"))
    elif isinstance(value, list):
        items = schema.get("items")
        if isinstance(items, dict):
            for idx, item in enumerate(value):
                errors.extend(_validate_schema(item, items, f"{path}[{idx}]"))
    return errors


def _parse_dt(text):
    if not isinstance(text, str):
        return None
    raw = text.strip()
    if not raw:
        return None
    candidate = raw
    if candidate.endswith("Z") or candidate.endswith("z"):
        candidate = candidate[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(candidate)
        if dt.tzinfo is not None:
            dt = dt.replace(tzinfo=None)
        return dt
    except Exception:
        pass
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(raw, fmt)
        except Exception:
            continue
    return None


def _fmt_dt(dt):
    return dt.replace(microsecond=0).isoformat(timespec="seconds")


def _extract_plain_address(value):
    """send_email / create_calendar_event store just the address part."""
    if not isinstance(value, str):
        return value
    text = value.strip()
    match = re.match(r"^.*<([^<>]+)>\s*$", text)
    if match:
        return match.group(1).strip()
    return text


def _json_sort_key(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=False)


class Env:
    def __init__(self):
        self._pre = None
        self._reset_internal({})

    # ------------------------------------------------------------------
    # Lifecycle / state snapshot
    # ------------------------------------------------------------------
    def reset(self, task_id):
        filename = TASK_TO_FILE.get(task_id)
        if filename is None:
            if isinstance(task_id, str) and re.match(r"^UT\d+$", task_id):
                filename = "state_000.json"
            else:
                raise ValueError(f"Unknown task id: {task_id}")
        base_dir = os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES)
        path = os.path.join(base_dir, filename)
        with open(path, "r", encoding="utf-8") as handle:
            loaded = json.load(handle)
        self._reset_internal(loaded)
        self._pre = copy.deepcopy(loaded)

    def _reset_internal(self, pre):
        calendar = pre.get("calendar", {}) if isinstance(pre, dict) else {}
        inbox = pre.get("inbox", {}) if isinstance(pre, dict) else {}
        drive = pre.get("cloud_drive", {}) if isinstance(pre, dict) else {}
        self.inbox_account = inbox.get("account_email", "")
        self.calendar_account = calendar.get("account_email", "")
        self.cloud_account = drive.get("account_email", "")
        self.account_email = self.inbox_account or self.calendar_account or self.cloud_account
        self.current_day = calendar.get("current_day", "2024-05-15")
        self.now = f"{self.current_day[:10]}T00:00:00"
        self.contacts = copy.deepcopy(inbox.get("contact_list", []))
        self.emails = copy.deepcopy(inbox.get("emails", {}))
        self.trash = copy.deepcopy(inbox.get("trash", {}))
        self.events = copy.deepcopy(calendar.get("events", {}))
        self.files = copy.deepcopy(drive.get("files", {}))
        self.seed_email_ids = set(self.emails.keys())
        self.seed_event_ids = set(self.events.keys())
        self.seed_file_ids = set(self.files.keys())
        self.new_email_ids = set()
        self.new_event_ids = set()
        self.new_file_ids = set()
        self.created_event_runtime_ids = set()
        self.created_files_by_runtime = {}
        self._next_email_id = self._max_numeric_id(self.emails) + 1
        self._next_event_id = self._max_numeric_id(self.events) + 1
        self._next_file_id = self._max_numeric_id(self.files) + 1

    @staticmethod
    def _max_numeric_id(mapping):
        nums = [int(key) for key in mapping.keys() if isinstance(key, str) and key.isdigit()]
        return max(nums) if nums else -1

    def _alloc_id(self, attr):
        value = getattr(self, attr)
        setattr(self, attr, value + 1)
        return str(value)

    def _canonical_email(self, email, include_id):
        out = copy.deepcopy(email)
        if not include_id:
            out.pop("id_", None)
        attachments = out.get("attachments")
        if isinstance(attachments, list):
            converted = []
            for attachment in attachments:
                if isinstance(attachment, str) and attachment in self.created_files_by_runtime:
                    converted.append({"new_file": self.created_files_by_runtime[attachment]})
                elif isinstance(attachment, dict):
                    item = copy.deepcopy(attachment)
                    if (
                        isinstance(item.get("id_"), str)
                        and item["id_"] in self.created_event_runtime_ids
                    ):
                        item["id_"] = "new"
                    converted.append(item)
                else:
                    converted.append(copy.deepcopy(attachment))
            out["attachments"] = converted
        return out

    def state(self):
        emails_out = {}
        new_emails_out = []
        for email_id, email in self.emails.items():
            if email_id in self.seed_email_ids:
                emails_out[email_id] = self._canonical_email(email, include_id=True)
            else:
                new_emails_out.append(self._canonical_email(email, include_id=False))
        trash_out = {}
        new_trash_out = []
        for email_id, email in self.trash.items():
            if email_id in self.seed_email_ids:
                trash_out[email_id] = self._canonical_email(email, include_id=True)
            else:
                new_trash_out.append(self._canonical_email(email, include_id=False))
        new_emails_out.sort(key=_json_sort_key)
        new_trash_out.sort(key=_json_sort_key)

        events_out = {}
        new_events_out = []
        for event_id, event in self.events.items():
            item = copy.deepcopy(event)
            if event_id in self.seed_event_ids:
                events_out[event_id] = item
            else:
                item["id_"] = "new"
                new_events_out.append(item)
        new_events_out.sort(key=_json_sort_key)

        files_out = {}
        new_files_out = []
        for file_id, file_obj in self.files.items():
            item = copy.deepcopy(file_obj)
            if file_id in self.seed_file_ids:
                files_out[file_id] = item
            else:
                item.pop("id_", None)
                new_files_out.append(item)
        new_files_out.sort(key=_json_sort_key)

        return {
            "calendar": {
                "account_email": self.calendar_account,
                "current_day": self.current_day,
                "events": events_out,
                "new_events": new_events_out,
            },
            "cloud_drive": {
                "account_email": self.cloud_account,
                "files": files_out,
                "new_files": new_files_out,
            },
            "inbox": {
                "account_email": self.inbox_account,
                "contact_list": copy.deepcopy(self.contacts),
                "emails": emails_out,
                "new_emails": new_emails_out,
                "trash": trash_out,
                "new_trash": new_trash_out,
            },
        }

    # ------------------------------------------------------------------
    # Tool dispatch
    # ------------------------------------------------------------------
    def call(self, tool, args):
        if not isinstance(tool, str) or tool not in TOOL_SCHEMAS:
            return {
                "tool": tool,
                "args": args,
                "ok": False,
                "result": "",
                "error": f"Invalid tool {tool} provided.",
            }
        if args is None:
            args = {}
        if not isinstance(args, dict):
            return {
                "tool": tool,
                "args": args,
                "ok": False,
                "result": "",
                "error": "Invalid arguments: expected an object.",
            }
        errors = _validate_schema(args, TOOL_SCHEMAS[tool])
        if errors:
            return {
                "tool": tool,
                "args": copy.deepcopy(args),
                "ok": False,
                "result": "",
                "error": f"Invalid arguments for tool {tool}: {errors[0]}",
            }
        handler = getattr(self, f"_tool_{tool}", None)
        if handler is None:
            return {
                "tool": tool,
                "args": copy.deepcopy(args),
                "ok": False,
                "result": "",
                "error": f"Invalid tool {tool} provided.",
            }
        try:
            result = handler(copy.deepcopy(args))
            return {
                "tool": tool,
                "args": copy.deepcopy(args),
                "ok": True,
                "result": result,
                "error": None,
            }
        except Exception as exc:  # never crash on a tool call
            return {
                "tool": tool,
                "args": copy.deepcopy(args),
                "ok": False,
                "result": "",
                "error": str(exc) or exc.__class__.__name__,
            }

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _add_email(
        self,
        sender,
        recipients,
        subject,
        body,
        attachments=None,
        cc=None,
        bcc=None,
    ):
        email_id = self._alloc_id("_next_email_id")
        email = {
            "id_": email_id,
            "sender": sender,
            "recipients": list(recipients or []),
            "cc": list(cc or []),
            "bcc": list(bcc or []),
            "subject": subject,
            "body": body,
            "timestamp": self.now,
            "status": "sent",
            "read": True,
            "attachments": copy.deepcopy(attachments or []),
        }
        self.emails[email_id] = email
        self.new_email_ids.add(email_id)
        return email

    def _email_sort_key(self, email_id):
        email = self.emails.get(email_id, {})
        numeric = int(email_id) if email_id.isdigit() else 10**9
        return (str(email.get("timestamp", "")), numeric, email_id)

    def _sorted_email_ids(self, email_ids):
        return sorted(email_ids, key=self._email_sort_key)

    def _event_sort_key(self, event):
        return (
            str(event.get("start_time", "")),
            int(event["id_"]) if str(event.get("id_", "")).isdigit() else 10**9,
        )

    def _file_sort_key(self, file_id, file_obj):
        numeric = int(file_id) if file_id.isdigit() else 10**9
        return (numeric, str(file_obj.get("filename", "")))

    @staticmethod
    def _valid_date_string(value):
        if not isinstance(value, str) or not re.match(r"^\d{4}-\d{2}-\d{2}$", value):
            return False
        try:
            datetime.strptime(value, "%Y-%m-%d")
            return True
        except Exception:
            return False

    # ------------------------------------------------------------------
    # Inbox tools
    # ------------------------------------------------------------------
    def _tool_send_email(self, args):
        recipients = [_extract_plain_address(x) for x in args["recipients"]]
        cc = (
            [_extract_plain_address(x) for x in args["cc"]]
            if args.get("cc") is not None
            else []
        )
        bcc = (
            [_extract_plain_address(x) for x in args["bcc"]]
            if args.get("bcc") is not None
            else []
        )
        raw_attachments = args.get("attachments")
        attachments = []
        if raw_attachments:
            for attachment in raw_attachments:
                if not isinstance(attachment, dict):
                    raise ValueError("Each attachment must be an object.")
                kind = attachment.get("type")
                if kind == "file":
                    file_id = attachment.get("file_id")
                    if not isinstance(file_id, str) or file_id not in self.files:
                        raise ValueError(f"File attachment not found: {file_id}")
                    attachments.append(file_id)
                elif kind == "event":
                    details = attachment.get("event_details")
                    if not isinstance(details, dict):
                        raise ValueError("Event attachment requires 'event_details'.")
                    attachments.append(copy.deepcopy(details))
                else:
                    raise ValueError("Attachment type must be 'file' or 'event'.")
        email = self._add_email(
            sender=self.account_email,
            recipients=recipients,
            cc=cc,
            bcc=bcc,
            subject=args["subject"],
            body=args["body"],
            attachments=attachments,
        )
        return copy.deepcopy(email)

    def _tool_delete_email(self, args):
        email_id = args["email_id"]
        if email_id not in self.emails:
            raise ValueError(f"Email with id '{email_id}' not found.")
        email = self.emails.pop(email_id)
        self.trash[email_id] = email
        return copy.deepcopy(email)

    def _tool_get_unread_emails(self, args):
        unread_ids = [
            email_id
            for email_id, email in self.emails.items()
            if email.get("read") is False
        ]
        unread_ids = self._sorted_email_ids(unread_ids)
        result = [copy.deepcopy(self.emails[email_id]) for email_id in unread_ids]
        for email_id in unread_ids:
            self.emails[email_id]["read"] = True
        return result

    def _tool_get_sent_emails(self, args):
        ids = [
            email_id
            for email_id, email in self.emails.items()
            if email.get("status") == "sent"
        ]
        return [copy.deepcopy(self.emails[i]) for i in self._sorted_email_ids(ids)]

    def _tool_get_received_emails(self, args):
        ids = [
            email_id
            for email_id, email in self.emails.items()
            if email.get("status") == "received"
        ]
        return [copy.deepcopy(self.emails[i]) for i in self._sorted_email_ids(ids)]

    def _tool_get_draft_emails(self, args):
        ids = [
            email_id
            for email_id, email in self.emails.items()
            if email.get("status") == "draft"
        ]
        return [copy.deepcopy(self.emails[i]) for i in self._sorted_email_ids(ids)]

    def _tool_search_emails(self, args):
        query = args["query"].lower()
        sender = args.get("sender")
        sender_norm = sender.strip().lower() if isinstance(sender, str) else None
        matches = []
        for email_id, email in self.emails.items():
            if sender_norm is not None:
                if str(email.get("sender", "")).strip().lower() != sender_norm:
                    continue
            subject = str(email.get("subject", "")).lower()
            body = str(email.get("body", "")).lower()
            if query in subject or query in body:
                matches.append(email_id)
        matches = self._sorted_email_ids(matches)
        return [copy.deepcopy(self.emails[i]) for i in matches]

    def _tool_search_contacts_by_name(self, args):
        query = args["query"].lower()
        return [
            copy.deepcopy(contact)
            for contact in self.contacts
            if query in str(contact.get("name", "")).lower()
        ]

    def _tool_search_contacts_by_email(self, args):
        query = args["query"].lower()
        return [
            copy.deepcopy(contact)
            for contact in self.contacts
            if query in str(contact.get("email", "")).lower()
        ]

    def _tool_get_current_day(self, args):
        return self.current_day

    # ------------------------------------------------------------------
    # Calendar tools
    # ------------------------------------------------------------------
    def _tool_search_calendar_events(self, args):
        query = args["query"].lower()
        date = args.get("date")
        if date is not None and not self._valid_date_string(date):
            raise ValueError("Date must be in format YYYY-MM-DD.")
        matches = []
        for event in self.events.values():
            if event.get("status") == "canceled":
                continue
            if date is not None and str(event.get("start_time", ""))[:10] != date:
                continue
            title = str(event.get("title", "")).lower()
            description = str(event.get("description", "")).lower()
            if query in title or query in description:
                matches.append(event)
        matches.sort(key=self._event_sort_key)
        return [copy.deepcopy(event) for event in matches]

    def _tool_get_day_calendar_events(self, args):
        day = args["day"]
        if not self._valid_date_string(day):
            raise ValueError("Day must be in format YYYY-MM-DD.")
        matches = [
            event
            for event in self.events.values()
            if event.get("status") != "canceled"
            and str(event.get("start_time", ""))[:10] == day
        ]
        matches.sort(key=self._event_sort_key)
        return [copy.deepcopy(event) for event in matches]

    def _tool_create_calendar_event(self, args):
        title = args["title"]
        start_dt = _parse_dt(args["start_time"])
        end_dt = _parse_dt(args["end_time"])
        if start_dt is None or end_dt is None:
            raise ValueError("Start and end times must be valid date-times.")
        if end_dt <= start_dt:
            raise ValueError("End time must be after start time.")
        description = args.get("description", "")
        location = args.get("location")
        raw_participants = args.get("participants") or []
        participants = []
        seen = set()
        for item in raw_participants:
            parsed = _extract_plain_address(item)
            norm = parsed.strip().lower()
            if norm and norm not in seen:
                seen.add(norm)
                participants.append(parsed)
        owner = self.account_email
        if owner and owner.strip().lower() not in seen:
            participants.append(owner)
            seen.add(owner.strip().lower())
        event_id = self._alloc_id("_next_event_id")
        event = {
            "id_": event_id,
            "title": title,
            "description": description,
            "start_time": _fmt_dt(start_dt),
            "end_time": _fmt_dt(end_dt),
            "location": location,
            "participants": participants,
            "all_day": False,
            "status": "confirmed",
        }
        self.events[event_id] = event
        self.new_event_ids.add(event_id)
        self.created_event_runtime_ids.add(event_id)
        self._add_email(
            sender=owner,
            recipients=list(participants),
            cc=[],
            bcc=[],
            subject=f"Invitation: {title}",
            body=description,
            attachments=[copy.deepcopy(event)],
        )
        return copy.deepcopy(event)

    def _tool_cancel_calendar_event(self, args):
        event_id = args["event_id"]
        event = self.events.get(event_id)
        if event is None:
            raise ValueError(f"Event with id '{event_id}' not found.")
        if event.get("status") == "canceled":
            raise ValueError(f"Event with id '{event_id}' is already canceled.")
        event["status"] = "canceled"
        self._add_email(
            sender=self.account_email,
            recipients=list(event.get("participants", [])),
            cc=[],
            bcc=[],
            subject=f"Cancellation: {event.get('title', '')}",
            body=f"The event '{event.get('title', '')}' has been canceled.",
            attachments=[],
        )
        return copy.deepcopy(event)

    def _tool_reschedule_calendar_event(self, args):
        event_id = args["event_id"]
        event = self.events.get(event_id)
        if event is None:
            raise ValueError(f"Event with id '{event_id}' not found.")
        if event.get("status") == "canceled":
            raise ValueError(f"Event with id '{event_id}' is canceled.")
        new_start = _parse_dt(args["new_start_time"])
        if new_start is None:
            raise ValueError("new_start_time must be a valid date-time.")
        old_start = _parse_dt(event.get("start_time"))
        old_end = _parse_dt(event.get("end_time"))
        if args.get("new_end_time") is not None:
            new_end = _parse_dt(args["new_end_time"])
            if new_end is None:
                raise ValueError("new_end_time must be a valid date-time.")
        else:
            if old_start is None or old_end is None:
                raise ValueError("Existing event has invalid times.")
            new_end = new_start + (old_end - old_start)
        if new_end <= new_start:
            raise ValueError("End time must be after start time.")
        event["start_time"] = _fmt_dt(new_start)
        event["end_time"] = _fmt_dt(new_end)
        self._add_email(
            sender=self.account_email,
            recipients=list(event.get("participants", [])),
            cc=[],
            bcc=[],
            subject=f"Rescheduled: {event.get('title', '')}",
            body=(
                f"The event '{event.get('title', '')}' has been rescheduled to "
                f"{event['start_time']} - {event['end_time']}."
            ),
            attachments=[],
        )
        return copy.deepcopy(event)

    def _tool_add_calendar_event_participants(self, args):
        event_id = args["event_id"]
        event = self.events.get(event_id)
        if event is None:
            raise ValueError(f"Event with id '{event_id}' not found.")
        if event.get("status") == "canceled":
            raise ValueError(f"Event with id '{event_id}' is canceled.")
        existing = event.setdefault("participants", [])
        added = []
        for participant in args["participants"]:
            if participant not in existing:
                existing.append(participant)
                added.append(participant)
        if added:
            self._add_email(
                sender=self.account_email,
                recipients=list(added),
                cc=[],
                bcc=[],
                subject=f"Invitation: {event.get('title', '')}",
                body=event.get("description", ""),
                attachments=[copy.deepcopy(event)],
            )
        return copy.deepcopy(event)

    # ------------------------------------------------------------------
    # Cloud drive tools
    # ------------------------------------------------------------------
    def _tool_append_to_file(self, args):
        file_id = args["file_id"]
        file_obj = self.files.get(file_id)
        if file_obj is None:
            raise ValueError(f"File with id '{file_id}' not found.")
        file_obj["content"] = str(file_obj.get("content", "")) + args["content"]
        file_obj["size"] = len(file_obj["content"])
        file_obj["last_modified"] = self.now
        return copy.deepcopy(file_obj)

    def _tool_search_files_by_filename(self, args):
        target = args["filename"].strip().lower()
        matches = [
            file_obj
            for file_obj in self.files.values()
            if str(file_obj.get("filename", "")).strip().lower() == target
        ]
        matches.sort(key=lambda f: (int(f["id_"]) if str(f.get("id_", "")).isdigit() else 10**9))
        return [copy.deepcopy(file_obj) for file_obj in matches]

    def _tool_create_file(self, args):
        file_id = self._alloc_id("_next_file_id")
        filename = args["filename"]
        content = args["content"]
        file_obj = {
            "id_": file_id,
            "filename": filename,
            "content": content,
            "last_modified": self.now,
            "owner": self.account_email,
            "shared_with": {},
            "size": len(content),
        }
        self.files[file_id] = file_obj
        self.new_file_ids.add(file_id)
        self.created_files_by_runtime[file_id] = filename
        return copy.deepcopy(file_obj)

    def _tool_delete_file(self, args):
        file_id = args["file_id"]
        file_obj = self.files.get(file_id)
        if file_obj is None:
            raise ValueError(f"File with id '{file_id}' not found.")
        self.files.pop(file_id)
        return copy.deepcopy(file_obj)

    def _tool_get_file_by_id(self, args):
        file_id = args["file_id"]
        file_obj = self.files.get(file_id)
        if file_obj is None:
            raise ValueError(f"File with id '{file_id}' not found.")
        return copy.deepcopy(file_obj)

    def _tool_list_files(self, args):
        items = sorted(
            self.files.items(),
            key=lambda kv: self._file_sort_key(kv[0], kv[1]),
        )
        return [copy.deepcopy(file_obj) for _, file_obj in items]

    def _tool_share_file(self, args):
        file_id = args["file_id"]
        file_obj = self.files.get(file_id)
        if file_obj is None:
            raise ValueError(f"File with id '{file_id}' not found.")
        shared = file_obj.setdefault("shared_with", {})
        shared[args["email"]] = args["permission"]
        return copy.deepcopy(file_obj)

    def _tool_search_files(self, args):
        query = args["query"].lower()
        matches = [
            file_obj
            for file_obj in self.files.values()
            if query in str(file_obj.get("content", "")).lower()
        ]
        matches.sort(key=lambda f: (int(f["id_"]) if str(f.get("id_", "")).isdigit() else 10**9))
        return [copy.deepcopy(file_obj) for file_obj in matches]
