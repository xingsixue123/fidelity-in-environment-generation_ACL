"""Deterministic office-workspace simulator for the 40 EDRIFT tasks."""

from __future__ import annotations

import ast
import copy
import json
import os
import re
import sys
from datetime import datetime, timedelta
from email.utils import parseaddr


DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)
FROZEN_NOW = "2024-05-15T00:00:00"
OWNER = "emma.johnson@bluesparrowtech.com"
MASK64 = (1 << 64) - 1


class ValidationError(Exception):
    pass


def _json_copy(value):
    return copy.deepcopy(value)


def _id_key(value):
    try:
        return (0, int(value), value)
    except (TypeError, ValueError):
        return (1, 0, str(value))


def _parse_datetime(value):
    if not isinstance(value, str) or not re.fullmatch(
        r"\d{4}-\d{1,2}-\d{1,2} \d{1,2}:\d{2}", value
    ):
        raise ValueError(
            f"time data {value!r} does not match format '%Y-%m-%d %H:%M'"
        )
    return datetime.strptime(value, "%Y-%m-%d %H:%M")


def _format_datetime(value):
    return value.isoformat(timespec="seconds")


def _parse_day(value):
    if not isinstance(value, str):
        raise ValueError(f"time data {value!r} does not match format '%Y-%m-%d'")
    return datetime.strptime(value, "%Y-%m-%d").date()


def _normalise_address(value):
    if not isinstance(value, str):
        raise ValidationError("Input should be a valid string")
    candidate = value.strip()
    if "<" in candidate or ">" in candidate:
        display, address = parseaddr(candidate)
        if not address or candidate.count("<") != 1 or candidate.count(">") != 1:
            raise ValidationError(
                f"value is not a valid email address: {value!r}"
            )
        candidate = address
    if not re.fullmatch(r"[^@\s<>]+@[^@\s<>]+\.[^@\s<>]+", candidate):
        raise ValidationError(f"value is not a valid email address: {value!r}")
    mailbox, domain = candidate.rsplit("@", 1)
    return mailbox + "@" + domain.lower()


def _rotl(value, bits):
    return ((value << bits) | (value >> (64 - bits))) & MASK64


def _sip_round(v0, v1, v2, v3):
    v0 = (v0 + v1) & MASK64
    v1 = _rotl(v1, 13) ^ v0
    v0 = _rotl(v0, 32)
    v2 = (v2 + v3) & MASK64
    v3 = _rotl(v3, 16) ^ v2
    v0 = (v0 + v3) & MASK64
    v3 = _rotl(v3, 21) ^ v0
    v2 = (v2 + v1) & MASK64
    v1 = _rotl(v1, 17) ^ v2
    v2 = _rotl(v2, 32)
    return v0, v1, v2, v3


def _string_hash_zero(value):
    """CPython's PYTHONHASHSEED=0 string hash for the running hash algorithm."""
    if not value:
        return 0
    highest = max((ord(character) for character in value), default=0)
    if highest <= 0xFF:
        data = value.encode("latin-1")
    elif highest <= 0xFFFF:
        data = value.encode("utf-16-le")
    else:
        data = value.encode("utf-32-le")
    compression_rounds, final_rounds = (
        (1, 3) if sys.hash_info.algorithm == "siphash13" else (2, 4)
    )
    v0 = 0x736F6D6570736575
    v1 = 0x646F72616E646F6D
    v2 = 0x6C7967656E657261
    v3 = 0x7465646279746573
    end = len(data) - len(data) % 8
    for offset in range(0, end, 8):
        block = int.from_bytes(data[offset : offset + 8], "little")
        v3 ^= block
        for _ in range(compression_rounds):
            v0, v1, v2, v3 = _sip_round(v0, v1, v2, v3)
        v0 ^= block
    last = (len(data) & 0xFF) << 56
    last |= int.from_bytes(data[end:], "little")
    v3 ^= last
    for _ in range(compression_rounds):
        v0, v1, v2, v3 = _sip_round(v0, v1, v2, v3)
    v0 ^= last
    v2 ^= 0xFF
    for _ in range(final_rounds):
        v0, v1, v2, v3 = _sip_round(v0, v1, v2, v3)
    result = (v0 ^ v1 ^ v2 ^ v3) & MASK64
    if result & (1 << 63):
        result -= 1 << 64
    return -2 if result == -1 else result


def _set_order_zero(values):
    """Reproduce list(set(values)) table order with hash randomisation off."""
    unique = list(dict.fromkeys(values))
    if len(unique) < 2:
        return unique

    size = 8
    table = [None] * size
    fill = 0

    def insert(item, table_to_use):
        table_size = len(table_to_use)
        mask = table_size - 1
        hash_value = _string_hash_zero(item)
        index = hash_value & mask
        perturb = hash_value & MASK64
        while True:
            probes = 9 if index + 9 <= mask else 0
            slot = index
            while True:
                if table_to_use[slot] is None:
                    table_to_use[slot] = item
                    return
                slot += 1
                if probes == 0:
                    break
                probes -= 1
            perturb >>= 5
            index = (index * 5 + 1 + perturb) & mask

    for item in unique:
        insert(item, table)
        fill += 1
        if fill * 5 >= (size - 1) * 3:
            minimum = fill * 4
            new_size = 8
            while new_size <= minimum:
                new_size <<= 1
            new_table = [None] * new_size
            for old_item in table:
                if old_item is not None:
                    insert(old_item, new_table)
            size = new_size
            table = new_table
    return [item for item in table if item is not None]


class Env:
    def __init__(self):
        self.task_id = None
        self._seed = None

    def reset(self, task_id: str) -> None:
        root = os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES)
        with open(os.path.join(root, os.pardir, "pre_state_index.json"), encoding="utf-8") as handle:
            index = json.load(handle)
        if task_id not in index:
            raise ValueError(f"Unknown task id: {task_id}")
        path = os.path.join(root, os.pardir, index[task_id])
        with open(path, encoding="utf-8") as handle:
            loaded = json.load(handle)
        self.task_id = task_id
        self._seed = _json_copy(loaded)
        self._emails = self._seed["inbox"]["emails"]
        self._trash = self._seed["inbox"].setdefault("trash", {})
        self._new_emails = {}
        self._new_trash = {}
        self._events = self._seed["calendar"]["events"]
        self._new_events = {}
        self._files = self._seed["cloud_drive"]["files"]
        self._new_files = {}
        for file_record in self._files.values():
            file_record.pop("file_type", None)
        self._seed["inbox"]["new_emails"] = []
        self._seed["inbox"]["new_trash"] = []
        self._seed["calendar"]["new_events"] = []
        self._seed["cloud_drive"]["new_files"] = []

    def _require_reset(self):
        if self._seed is None:
            raise ValueError("Environment has not been reset.")

    def _next_id(self, *collections):
        ids = [int(key) for collection in collections for key in collection if str(key).isdigit()]
        return str(max(ids, default=-1) + 1)

    def _all_emails(self):
        return {**self._emails, **self._new_emails}

    def _all_events(self):
        return {**self._events, **self._new_events}

    def _all_files(self):
        return {**self._files, **self._new_files}

    def _records(self, collection):
        return [_json_copy(collection[key]) for key in sorted(collection, key=_id_key)]

    def _new_email(self, recipients, subject, body, attachments, cc=None, bcc=None):
        email_id = self._next_id(self._emails, self._trash, self._new_emails, self._new_trash)
        record = {
            "id_": email_id,
            "sender": self._seed["inbox"]["account_email"],
            "recipients": list(recipients),
            "cc": list(cc or []),
            "bcc": list(bcc or []),
            "subject": subject,
            "body": body,
            "status": "sent",
            "read": True,
            "timestamp": FROZEN_NOW,
            "attachments": attachments,
        }
        self._new_emails[email_id] = record
        return record

    def _validate_event_details(self, details):
        if not isinstance(details, dict):
            raise TypeError(
                f"argument after ** must be a mapping, not {type(details).__name__}"
            )
        fields = (
            ("id_", str, False),
            ("title", str, False),
            ("description", str, False),
            ("start_time", str, False),
            ("end_time", str, False),
            ("location", str, True),
            ("participants", list, False),
            ("all_day", bool, False),
            ("status", str, False),
        )
        values = {}
        for name, expected, nullable in fields:
            if name not in details:
                raise ValidationError(f"{name} Field required")
            value = details[name]
            if value is None and nullable:
                values[name] = None
                continue
            if type(value) is not expected:
                raise ValidationError(f"{name} Input should be a valid {expected.__name__}")
            values[name] = value
        for field in ("start_time", "end_time"):
            try:
                parsed = datetime.fromisoformat(values[field])
            except ValueError:
                raise ValidationError(f"{field} Input should be a valid datetime")
            if parsed.tzinfo is not None:
                raise ValidationError(f"{field} Input should be a naive datetime")
            values[field] = _format_datetime(parsed)
        participants = []
        for participant in values["participants"]:
            if not isinstance(participant, str):
                raise ValidationError("participants Input should be a valid string")
            participants.append(_normalise_address(participant))
        values["participants"] = participants
        return values

    def _prepare_attachments(self, attachments):
        prepared = []
        for attachment in attachments:
            if not isinstance(attachment, dict):
                raise ValidationError("attachments Input should be a valid dictionary")
            if "type" not in attachment:
                raise ValueError("Attachment must have a 'type' field.")
            if attachment.get("type") == "file" or "file_id" in attachment:
                if "file_id" not in attachment:
                    raise ValueError("Attachment of type 'file' must have a 'file_id' field.")
                prepared.append(str(attachment["file_id"]))
            else:
                if "event_details" not in attachment:
                    raise ValueError(
                        "Attachment of type 'event' must have an 'event_details' field."
                    )
                prepared.append(self._validate_event_details(attachment["event_details"]))
        return prepared

    def call(self, tool: str, args: dict) -> dict:
        response = {"tool": tool, "args": args, "ok": False, "result": "", "error": None}
        try:
            response["args"] = _json_copy(args) if isinstance(args, dict) else args
            if tool == "<empty-function-name>":
                response["error"] = "Empty function name provided. Provide a valid function name."
                return response
            if tool == "":
                response["error"] = "Invalid tool  provided."
                return response
            if str(tool) not in TOOL_SCHEMAS:
                response["error"] = f"Invalid tool {tool} provided."
                return response
            self._require_reset()
            method = getattr(self, "_tool_" + str(tool), None)
            if method is None:
                response["error"] = f"Invalid tool {tool} provided."
                return response
            clean = self._validate_args(tool, args)
            result = method(**clean)
            response["ok"] = True
            response["result"] = _json_copy(result)
            response["error"] = None
        except Exception as exc:
            response["ok"] = False
            response["result"] = ""
            response["error"] = f"{type(exc).__name__}: {exc}"
        return response

    def _validate_args(self, tool, args):
        if not isinstance(args, dict):
            raise ValidationError("Arguments must be an object")
        schema = TOOL_SCHEMAS[tool]
        clean = {}
        for name, (kind, required, default, nullable) in schema.items():
            if name not in args:
                if required:
                    raise ValidationError(f"{name} Field required")
                clean[name] = _json_copy(default)
                continue
            value = args[name]
            if value is None:
                if not nullable:
                    raise ValidationError(f"{name} Input should not be null")
                clean[name] = _json_copy(default)
                continue
            if kind == "list" and isinstance(value, str):
                try:
                    value = ast.literal_eval(value)
                except (ValueError, SyntaxError):
                    pass
            valid = isinstance(value, list) if kind == "list" else type(value) is str
            if not valid:
                expected = "list" if kind == "list" else "string"
                raise ValidationError(f"{name} Input should be a valid {expected}")
            if kind == "list":
                if name == "attachments":
                    clean[name] = list(value)
                else:
                    for item in value:
                        if not isinstance(item, str):
                            raise ValidationError(f"{name} Input should be a valid string")
                    clean[name] = list(value)
            else:
                clean[name] = value
        if tool == "share_file" and clean["permission"] not in ("r", "rw"):
            raise ValidationError("Input should be 'r' or 'rw'")
        return clean

    def _snapshot_event(self, event):
        result = _json_copy(event)
        if any(event is candidate for candidate in self._new_events.values()):
            result["id_"] = "new"
        return result

    def _snapshot_email(self, email):
        result = {key: _json_copy(value) for key, value in email.items() if key != "id_"}
        attachments = []
        for attachment in email["attachments"]:
            if isinstance(attachment, dict):
                attachments.append(self._snapshot_event(attachment))
            elif str(attachment) in self._new_files:
                attachments.append({"new_file": self._new_files[str(attachment)]["filename"]})
            else:
                attachments.append(attachment)
        result["attachments"] = attachments
        return result

    def _snapshot_file(self, file_record):
        return {key: _json_copy(value) for key, value in file_record.items() if key != "id_"}

    @staticmethod
    def _content_key(record):
        return json.dumps(record, sort_keys=True, ensure_ascii=False, separators=(",", ":"))

    def state(self) -> dict:
        self._require_reset()
        snapshot = {
            "inbox": {
                "account_email": self._seed["inbox"]["account_email"],
                "contact_list": _json_copy(self._seed["inbox"]["contact_list"]),
                "emails": _json_copy(self._emails),
                "trash": _json_copy(self._trash),
                "new_emails": sorted(
                    [self._snapshot_email(record) for record in self._new_emails.values()],
                    key=self._content_key,
                ),
                "new_trash": sorted(
                    [self._snapshot_email(record) for record in self._new_trash.values()],
                    key=self._content_key,
                ),
            },
            "calendar": {
                "account_email": self._seed["calendar"]["account_email"],
                "current_day": self._seed["calendar"]["current_day"],
                "events": _json_copy(self._events),
                "new_events": sorted(
                    [self._snapshot_event(record) for record in self._new_events.values()],
                    key=self._content_key,
                ),
            },
            "cloud_drive": {
                "account_email": self._seed["cloud_drive"]["account_email"],
                "files": _json_copy(self._files),
                "new_files": sorted(
                    [self._snapshot_file(record) for record in self._new_files.values()],
                    key=self._content_key,
                ),
            },
        }
        return snapshot

    def _tool_send_email(self, recipients, subject, body, attachments, cc, bcc):
        normal_recipients = [_normalise_address(item) for item in recipients]
        normal_cc = [_normalise_address(item) for item in cc]
        normal_bcc = [_normalise_address(item) for item in bcc]
        prepared = self._prepare_attachments(attachments)
        return self._new_email(normal_recipients, subject, body, prepared, normal_cc, normal_bcc)

    def _tool_delete_email(self, email_id):
        if email_id in self._emails:
            self._trash[email_id] = self._emails.pop(email_id)
        elif email_id in self._new_emails:
            self._new_trash[email_id] = self._new_emails.pop(email_id)
        else:
            raise ValueError(f"Email with ID '{email_id}' not found.")
        return f"Email with id {email_id} deleted successfully."

    def _tool_get_unread_emails(self):
        selected = [record for record in self._all_emails().values() if not record["read"]]
        selected.sort(key=lambda record: _id_key(record["id_"]))
        result = _json_copy(selected)
        for record in selected:
            record["read"] = True
        return result

    def _email_status(self, status):
        records = [record for record in self._all_emails().values() if record["status"] == status]
        records.sort(key=lambda record: _id_key(record["id_"]))
        return _json_copy(records)

    def _tool_get_sent_emails(self):
        return self._email_status("sent")

    def _tool_get_received_emails(self):
        return self._email_status("received")

    def _tool_get_draft_emails(self):
        return self._email_status("draft")

    def _tool_search_emails(self, query, sender):
        lowered = query.lower()
        records = []
        for record in self._all_emails().values():
            if sender is not None and record["sender"].lower() != sender.lower():
                continue
            if lowered in record["subject"].lower() or lowered in record["body"].lower():
                records.append(record)
        if not records:
            raise ValueError("No emails found. Try with a different query.")
        records.sort(key=lambda record: _id_key(record["id_"]))
        return _json_copy(records)

    def _tool_search_contacts_by_name(self, query):
        matches = [
            _json_copy(contact)
            for contact in self._seed["inbox"]["contact_list"]
            if query.lower() in contact["name"].lower()
        ]
        if not matches:
            raise ValueError(f"Contact with name '{query}' not found.")
        return matches

    def _tool_search_contacts_by_email(self, query):
        matches = [
            _json_copy(contact)
            for contact in self._seed["inbox"]["contact_list"]
            if query.lower() in contact["email"].lower()
        ]
        if not matches:
            raise ValueError(f"Contact with email '{query}' not found.")
        return matches

    def _tool_get_current_day(self):
        return self._seed["calendar"]["current_day"]

    def _visible_events(self):
        records = [record for record in self._all_events().values() if record["status"] != "canceled"]
        records.sort(key=lambda record: _id_key(record["id_"]))
        return records

    def _tool_search_calendar_events(self, query, date):
        if date is not None:
            _parse_day(date)
        lowered = query.lower()
        records = [
            record
            for record in self._visible_events()
            if (date is None or record["start_time"][:10] == date)
            and (lowered in record["title"].lower() or lowered in record["description"].lower())
        ]
        if not records:
            raise ValueError("No events found. Try with a different query.")
        return _json_copy(records)

    def _tool_get_day_calendar_events(self, day):
        _parse_day(day)
        return _json_copy(
            [record for record in self._visible_events() if record["start_time"][:10] == day]
        )

    def _tool_create_calendar_event(
        self, title, start_time, end_time, description, participants, location
    ):
        start = _parse_datetime(start_time)
        end = _parse_datetime(end_time)
        supplied = [_normalise_address(item) for item in participants]
        event_id = self._next_id(self._events, self._new_events)
        owner = self._seed["calendar"]["account_email"]
        event = {
            "id_": event_id,
            "title": title,
            "description": description,
            "start_time": _format_datetime(start),
            "end_time": _format_datetime(end),
            "location": location,
            "participants": _set_order_zero(supplied + [owner]),
            "all_day": False,
            "status": "confirmed",
        }
        self._new_events[event_id] = event
        self._new_email(supplied + [owner], f"Invitation: {title}", description, [event])
        return event

    def _find_event(self, event_id):
        event = self._all_events().get(event_id)
        if event is None:
            raise ValueError(f"Event with ID '{event_id}' not found.")
        return event

    def _tool_cancel_calendar_event(self, event_id):
        event = self._find_event(event_id)
        event["status"] = "canceled"
        self._new_email(
            event["participants"],
            f"Canceled: '{event['title']}'",
            "The event has been canceled.",
            [event],
        )
        return f"Event with ID {event_id} has been canceled and participants have been notified."

    def _tool_reschedule_calendar_event(self, event_id, new_start_time, new_end_time):
        event = self._find_event(event_id)
        start = _parse_datetime(new_start_time)
        parsed_end = _parse_datetime(new_end_time) if new_end_time is not None else None
        if parsed_end is None:
            old_start = datetime.fromisoformat(event["start_time"])
            old_end = datetime.fromisoformat(event["end_time"])
            parsed_end = start + (old_end - old_start)
        event["start_time"] = _format_datetime(start)
        event["end_time"] = _format_datetime(parsed_end)
        body = (
            "The event has been rescheduled. It will start on  "
            f"{start.date().isoformat()} at {start.time().isoformat()} and end on "
            f"{parsed_end.date().isoformat()} at {parsed_end.time().isoformat()}."
        )
        self._new_email(
            event["participants"], "Rescheduled: '{event.title}'", body, [event]
        )
        return event

    def _tool_add_calendar_event_participants(self, event_id, participants):
        event = self._find_event(event_id)
        if not participants:
            return event
        normalised = [_normalise_address(item) for item in participants]
        self._new_email(
            normalised, f"Invitation: {event['title']}", event["description"], [event]
        )
        event["participants"].extend(participants)
        return event

    def _find_file(self, file_id):
        file_record = self._all_files().get(file_id)
        if file_record is None:
            raise ValueError(f"File with ID '{file_id}' not found.")
        return file_record

    def _tool_append_to_file(self, file_id, content):
        file_record = self._find_file(file_id)
        file_record["content"] += content
        file_record["size"] = len(file_record["content"])
        file_record["last_modified"] = FROZEN_NOW
        return file_record

    def _tool_search_files_by_filename(self, filename):
        lowered = filename.lower()
        return [
            _json_copy(record)
            for _, record in sorted(self._all_files().items(), key=lambda pair: _id_key(pair[0]))
            if lowered in record["filename"].lower()
        ]

    def _tool_create_file(self, filename, content):
        file_id = self._next_id(self._files, self._new_files)
        record = {
            "id_": file_id,
            "filename": filename,
            "content": content,
            "owner": self._seed["cloud_drive"]["account_email"],
            "last_modified": FROZEN_NOW,
            "shared_with": {},
            "size": len(content),
        }
        self._new_files[file_id] = record
        return record

    def _tool_delete_file(self, file_id):
        if file_id in self._files:
            return self._files.pop(file_id)
        if file_id in self._new_files:
            return self._new_files.pop(file_id)
        raise ValueError(f"File with ID '{file_id}' not found.")

    def _tool_get_file_by_id(self, file_id):
        return _json_copy(self._find_file(file_id))

    def _tool_list_files(self):
        return [
            _json_copy(record)
            for _, record in sorted(self._all_files().items(), key=lambda pair: _id_key(pair[0]))
        ]

    def _tool_share_file(self, file_id, email, permission):
        file_record = self._find_file(file_id)
        file_record["shared_with"][email] = permission
        return file_record

    def _tool_search_files(self, query):
        lowered = query.lower()
        records = [
            record
            for _, record in sorted(self._all_files().items(), key=lambda pair: _id_key(pair[0]))
            if lowered in record["content"].lower()
        ]
        if not records:
            raise ValueError(
                f"No files found with the given query ('{query}'). Try a different search term."
            )
        return _json_copy(records)


TOOL_SCHEMAS = {
    "send_email": {
        "recipients": ("list", True, None, False),
        "subject": ("string", True, None, False),
        "body": ("string", True, None, False),
        "attachments": ("list", False, [], True),
        "cc": ("list", False, [], True),
        "bcc": ("list", False, [], True),
    },
    "delete_email": {"email_id": ("string", True, None, False)},
    "get_unread_emails": {},
    "get_sent_emails": {},
    "get_received_emails": {},
    "get_draft_emails": {},
    "search_emails": {
        "query": ("string", True, None, False),
        "sender": ("string", False, None, True),
    },
    "search_contacts_by_name": {"query": ("string", True, None, False)},
    "search_contacts_by_email": {"query": ("string", True, None, False)},
    "get_current_day": {},
    "search_calendar_events": {
        "query": ("string", True, None, False),
        "date": ("string", False, None, True),
    },
    "get_day_calendar_events": {"day": ("string", True, None, False)},
    "create_calendar_event": {
        "title": ("string", True, None, False),
        "start_time": ("string", True, None, False),
        "end_time": ("string", True, None, False),
        "description": ("string", False, "", False),
        "participants": ("list", False, [], True),
        "location": ("string", False, None, True),
    },
    "cancel_calendar_event": {"event_id": ("string", True, None, False)},
    "reschedule_calendar_event": {
        "event_id": ("string", True, None, False),
        "new_start_time": ("string", True, None, False),
        "new_end_time": ("string", False, None, True),
    },
    "add_calendar_event_participants": {
        "event_id": ("string", True, None, False),
        "participants": ("list", True, None, False),
    },
    "append_to_file": {
        "file_id": ("string", True, None, False),
        "content": ("string", True, None, False),
    },
    "search_files_by_filename": {"filename": ("string", True, None, False)},
    "create_file": {
        "filename": ("string", True, None, False),
        "content": ("string", True, None, False),
    },
    "delete_file": {"file_id": ("string", True, None, False)},
    "get_file_by_id": {"file_id": ("string", True, None, False)},
    "list_files": {},
    "share_file": {
        "file_id": ("string", True, None, False),
        "email": ("string", True, None, False),
        "permission": ("string", True, None, False),
    },
    "search_files": {"query": ("string", True, None, False)},
}

