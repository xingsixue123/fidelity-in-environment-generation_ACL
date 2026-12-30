"""Deterministic, standard-library simulator for the office tool contract."""

from __future__ import annotations

import ast
import copy
from datetime import datetime, timedelta
import json
import os
from pathlib import Path
import re
from typing import Any


FROZEN_NOW = "2024-05-15T00:00:00"
ACCOUNT = "emma.johnson@bluesparrowtech.com"
DEFAULT_PRE_STATES = "<data>/pre_states"


class ToolError(Exception):
    pass


class ValidationError(ToolError):
    pass


def _value_error(message: str) -> ToolError:
    error = ToolError(message)
    error.__class__ = type("ValueError", (ToolError,), {})
    return error


def _type_error(message: str) -> ToolError:
    error = ToolError(message)
    error.__class__ = type("TypeError", (ToolError,), {})
    return error


def _error_type(error: Exception) -> str:
    if isinstance(error, ValidationError):
        return "ValidationError"
    return error.__class__.__name__


def _copy(value: Any) -> Any:
    return copy.deepcopy(value)


def _numeric_key(identifier: str) -> tuple[int, int | str]:
    try:
        return (0, int(identifier))
    except (TypeError, ValueError):
        return (1, str(identifier))


def _content_key(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _normalise_address(value: str) -> str:
    text = value.strip()
    display = re.fullmatch(r"[^<>]*<([^<>]*)>", text)
    if display:
        text = display.group(1).strip()
    match = re.fullmatch(
        r"([A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+)@((?:[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?\.)+[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?)",
        text,
    )
    if not match:
        raise ValidationError(f"value is not a valid email address: {value}")
    if match.group(1).startswith(".") or match.group(1).endswith(".") or ".." in match.group(1):
        raise ValidationError(f"value is not a valid email address: {value}")
    return f"{match.group(1)}@{match.group(2).lower()}"


def _parse_minute_datetime(value: str, relaxed: bool) -> datetime:
    pattern = r"\d{4}-\d{1,2}-\d{1,2} \d{1,2}:\d{2}" if relaxed else r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}"
    if not re.fullmatch(pattern, value):
        raise _value_error(f"time data {value!r} does not match format '%Y-%m-%d %H:%M'")
    try:
        return datetime.strptime(value, "%Y-%m-%d %H:%M")
    except ValueError as error:
        raise _value_error(str(error)) from error


def _parse_day(value: str) -> datetime:
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise _value_error(f"time data {value!r} does not match format '%Y-%m-%d'")
    try:
        return datetime.strptime(value, "%Y-%m-%d")
    except ValueError as error:
        raise _value_error(str(error)) from error


def _format_datetime(value: datetime) -> str:
    return value.strftime("%Y-%m-%dT%H:%M:%S")


def _fixed_string_hash(value: str) -> int:
    """CPython's SipHash-2-4 string hash with PYTHONHASHSEED=0."""
    mask = (1 << 64) - 1

    def rotate(number: int, bits: int) -> int:
        return ((number << bits) | (number >> (64 - bits))) & mask

    def sip_round(state: list[int]) -> list[int]:
        v0, v1, v2, v3 = state
        v0 = (v0 + v1) & mask
        v1 = rotate(v1, 13) ^ v0
        v0 = rotate(v0, 32)
        v2 = (v2 + v3) & mask
        v3 = rotate(v3, 16) ^ v2
        v0 = (v0 + v3) & mask
        v3 = rotate(v3, 21) ^ v0
        v2 = (v2 + v1) & mask
        v1 = rotate(v1, 17) ^ v2
        v2 = rotate(v2, 32)
        return [v0, v1, v2, v3]

    data = value.encode("utf-8")
    state = [0x736F6D6570736575, 0x646F72616E646F6D, 0x6C7967656E657261, 0x7465646279746573]
    whole_length = len(data) // 8 * 8
    for offset in range(0, whole_length, 8):
        block = int.from_bytes(data[offset:offset + 8], "little")
        state[3] ^= block
        for _ in range(2):
            state = sip_round(state)
        state[0] ^= block
    final = (len(data) & 0xFF) << 56 | int.from_bytes(data[whole_length:], "little")
    state[3] ^= final
    for _ in range(2):
        state = sip_round(state)
    state[0] ^= final
    state[2] ^= 0xFF
    for _ in range(4):
        state = sip_round(state)
    result = state[0] ^ state[1] ^ state[2] ^ state[3]
    return -1 if result == mask else result - (1 << 64) if result >> 63 else result


def _fixed_set_order(values: list[str]) -> list[str]:
    """Iterate a string set with CPython's table growth and seed-zero hashes."""
    unique = list(dict.fromkeys(values))
    if not unique:
        return []
    mask = 7
    estimated_fill = 0
    pending = list(enumerate(unique))
    inserted = 0
    while pending:
        estimated_fill += len(pending)
        if estimated_fill * 5 < mask * 3:
            break
        mask = mask * 4 + 3
        estimated_fill = inserted
        pending = pending[inserted:]
        inserted = 0
    table: list[str | None] = [None] * (mask + 1)
    for value in unique:
        hash_value = _fixed_string_hash(value)
        index = hash_value & mask
        perturb = hash_value & ((1 << 64) - 1)
        probes = 0
        while table[index] is not None:
            index = (5 * index + 1 + perturb) & mask
            perturb >>= 5
            probes += 1
            if probes > mask + 1:
                raise RuntimeError("Unable to place participant in deterministic set")
        table[index] = value
    return [value for value in table if value is not None]


class Env:
    def reset(self, task_id: str) -> None:
        directory = Path(os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES))
        index_path = directory.parent / "pre_state_index.json"
        try:
            with index_path.open("r", encoding="utf-8") as handle:
                index = json.load(handle)
        except (OSError, json.JSONDecodeError):
            index = {f"UT{number}": "pre_states/state_000.json" for number in range(40)}
        if task_id not in index:
            raise ValueError(f"Unknown task ID {task_id!r}.")
        relative = Path(index[task_id])
        path = relative if relative.is_absolute() else directory.parent / relative
        if not path.is_file():
            path = directory / relative.name
        with path.open("r", encoding="utf-8") as handle:
            seed = json.load(handle)
        self.task_id = task_id
        self._state = _copy(seed)
        for section, collection in (("inbox", "emails"), ("calendar", "events"), ("cloud_drive", "files")):
            for identifier, record in self._state[section][collection].items():
                record.setdefault("id_", identifier)
                record.pop("file_type", None)
        self._state["inbox"].setdefault("trash", {})
        self._state["inbox"].setdefault("new_emails", [])
        self._state["inbox"].setdefault("new_trash", [])
        self._state["calendar"].setdefault("new_events", [])
        self._state["cloud_drive"].setdefault("new_files", [])
        self._new_emails: list[dict[str, Any]] = []
        self._new_trash: list[dict[str, Any]] = []
        self._new_events: list[dict[str, Any]] = []
        self._new_files: list[dict[str, Any]] = []
        self._new_event_attachments: set[int] = set()

    def state(self) -> dict:
        result = _copy(self._state)
        result["inbox"]["new_emails"] = self._snapshot_emails(self._new_emails)
        result["inbox"]["new_trash"] = self._snapshot_emails(self._new_trash)
        events = []
        for event in self._new_events:
            item = _copy(event)
            item["id_"] = "new"
            events.append(item)
        result["calendar"]["new_events"] = sorted(events, key=_content_key)
        files = []
        for file_record in self._new_files:
            item = _copy(file_record)
            item.pop("id_", None)
            files.append(item)
        result["cloud_drive"]["new_files"] = sorted(files, key=_content_key)
        return result

    def _snapshot_emails(self, emails: list[dict[str, Any]]) -> list[dict[str, Any]]:
        new_event_ids = {event["id_"] for event in self._new_events}
        new_file_names = {file_record["id_"]: file_record["filename"] for file_record in self._new_files}
        result = []
        for original in emails:
            item = _copy(original)
            item.pop("id_", None)
            attachments = []
            for original_attachment, attachment in zip(original.get("attachments", []), item.get("attachments", [])):
                if isinstance(attachment, dict) and "title" in attachment:
                    attached = _copy(attachment)
                    if id(original_attachment) in self._new_event_attachments:
                        attached["id_"] = "new"
                    attachments.append(attached)
                elif isinstance(attachment, str) and attachment in new_file_names:
                    attachments.append({"new_file": new_file_names[attachment]})
                else:
                    attachments.append(_copy(attachment))
            item["attachments"] = attachments
            result.append(item)
        return sorted(result, key=_content_key)

    def call(self, tool: str, args: dict) -> dict:
        response = {"tool": tool, "args": _copy(args), "ok": False, "result": "", "error": None}
        try:
            if tool == "<empty-function-name>":
                raise ToolError("Empty function name provided. Provide a valid function name.")
            if not isinstance(tool, str) or tool not in self._schemas():
                raise ToolError(f"Invalid tool {tool} provided.")
            clean = self._validate_args(tool, args)
            result = getattr(self, f"_tool_{tool}")(**clean)
            response["ok"] = True
            response["result"] = _copy(result)
            response["error"] = None
        except Exception as error:
            response["ok"] = False
            response["result"] = ""
            if isinstance(error, ToolError):
                name = _error_type(error)
                response["error"] = str(error) if name == "ToolError" else f"{name}: {error}"
            else:
                response["error"] = f"{error.__class__.__name__}: {error}"
        return response

    @staticmethod
    def _schemas() -> dict[str, dict[str, tuple[str, bool, Any]]]:
        string = ("string", True, None)
        optional_string = ("optional_string", False, None)
        string_list = ("string_list", True, None)
        optional_string_list = ("optional_string_list", False, None)
        attachments = ("attachments", False, None)
        return {
            "send_email": {"recipients": string_list, "subject": string, "body": string, "attachments": attachments, "cc": optional_string_list, "bcc": optional_string_list},
            "delete_email": {"email_id": string},
            "get_unread_emails": {},
            "get_sent_emails": {},
            "get_received_emails": {},
            "get_draft_emails": {},
            "search_emails": {"query": string, "sender": optional_string},
            "search_contacts_by_name": {"query": string},
            "search_contacts_by_email": {"query": string},
            "get_current_day": {},
            "search_calendar_events": {"query": string, "date": optional_string},
            "get_day_calendar_events": {"day": string},
            "create_calendar_event": {"title": string, "start_time": string, "end_time": string, "description": ("string", False, ""), "participants": optional_string_list, "location": optional_string},
            "cancel_calendar_event": {"event_id": string},
            "reschedule_calendar_event": {"event_id": string, "new_start_time": string, "new_end_time": optional_string},
            "add_calendar_event_participants": {"event_id": string, "participants": string_list},
            "append_to_file": {"file_id": string, "content": string},
            "search_files_by_filename": {"filename": string},
            "create_file": {"filename": string, "content": string},
            "delete_file": {"file_id": string},
            "get_file_by_id": {"file_id": string},
            "list_files": {},
            "share_file": {"file_id": string, "email": string, "permission": string},
            "search_files": {"query": string},
        }

    def _validate_args(self, tool: str, args: dict) -> dict[str, Any]:
        if not isinstance(args, dict):
            raise ValidationError("Input should be a valid dictionary")
        schema = self._schemas()[tool]
        clean: dict[str, Any] = {}
        for name, (kind, required, default) in schema.items():
            if name not in args:
                if required:
                    raise ValidationError(f"{name} Field required")
                clean[name] = _copy(default)
                continue
            value = args[name]
            if value is None:
                if kind.startswith("optional_") or kind == "attachments":
                    clean[name] = None
                    continue
                raise ValidationError(f"{name} Input should be a valid {kind}")
            if kind in ("string_list", "optional_string_list", "attachments"):
                if isinstance(value, str):
                    try:
                        parsed = ast.literal_eval(value)
                    except (ValueError, SyntaxError):
                        parsed = None
                    if isinstance(parsed, list):
                        value = parsed
                if not isinstance(value, list):
                    raise ValidationError(f"{name} Input should be a valid list")
                if kind != "attachments":
                    for item in value:
                        if not isinstance(item, str):
                            raise ValidationError(f"{name} Input should be a valid string")
                elif any(not isinstance(item, dict) for item in value):
                    raise ValidationError(f"{name} Input should be a valid dictionary")
            elif not isinstance(value, str):
                raise ValidationError(f"{name} Input should be a valid string")
            clean[name] = value
        return clean

    def _active_emails(self) -> list[dict[str, Any]]:
        return list(self._state["inbox"]["emails"].values()) + self._new_emails

    def _email_lists(self) -> list[dict[str, Any]]:
        inbox = self._state["inbox"]
        return list(inbox["emails"].values()) + list(inbox["trash"].values()) + self._new_emails + self._new_trash

    def _new_email_id(self) -> str:
        identifiers = [int(email["id_"]) for email in self._email_lists() if str(email.get("id_", "")).isdigit()]
        return str(max(identifiers, default=-1) + 1)

    def _add_email(self, recipients: list[str], subject: str, body: str, attachments: list[Any], cc: list[str] | None = None, bcc: list[str] | None = None) -> dict[str, Any]:
        email = {
            "id_": self._new_email_id(),
            "sender": ACCOUNT,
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
        self._new_emails.append(email)
        return email

    def _all_events(self) -> list[dict[str, Any]]:
        return list(self._state["calendar"]["events"].values()) + self._new_events

    def _event(self, identifier: str) -> dict[str, Any]:
        for event in self._all_events():
            if event.get("id_") == identifier:
                return event
        raise _value_error(f"Event with ID '{identifier}' not found.")

    def _all_files(self) -> list[dict[str, Any]]:
        return list(self._state["cloud_drive"]["files"].values()) + self._new_files

    def _file(self, identifier: str) -> dict[str, Any]:
        for file_record in self._all_files():
            if file_record.get("id_") == identifier:
                return file_record
        raise _value_error(f"File with ID '{identifier}' not found.")

    def _tool_send_email(self, recipients: list[str], subject: str, body: str, attachments: list[dict] | None, cc: list[str] | None, bcc: list[str] | None) -> dict:
        normal_recipients = [_normalise_address(address) for address in recipients]
        normal_cc = [_normalise_address(address) for address in (cc or [])]
        normal_bcc = [_normalise_address(address) for address in (bcc or [])]
        stored_attachments = [self._validate_attachment(attachment) for attachment in (attachments or [])]
        return self._add_email(normal_recipients, subject, body, stored_attachments, normal_cc, normal_bcc)

    def _validate_attachment(self, attachment: dict) -> Any:
        if "type" not in attachment:
            raise _value_error("Attachment must have a 'type' field.")
        if attachment.get("type") == "file" or "file_id" in attachment:
            if "file_id" not in attachment:
                raise _value_error("Attachment of type 'file' must have a 'file_id' field.")
            return str(attachment["file_id"])
        if "event_details" not in attachment:
            raise _value_error("Attachment of type 'event' must have an 'event_details' field.")
        details = attachment["event_details"]
        if not isinstance(details, dict):
            raise _type_error(f"argument after ** must be a mapping, not {type(details).__name__}")
        fields = {
            "id_": str, "title": str, "description": str, "start_time": str,
            "end_time": str, "participants": list, "all_day": bool, "status": str,
        }
        for name, expected in fields.items():
            if name not in details:
                raise ValidationError(f"{name} Field required")
            if not isinstance(details[name], expected) or (expected is not bool and isinstance(details[name], bool)):
                raise ValidationError(f"{name} Input should be a valid {expected.__name__}")
        if "location" not in details:
            raise ValidationError("location Field required")
        if details["location"] is not None and not isinstance(details["location"], str):
            raise ValidationError("location Input should be a valid string")
        if any(not isinstance(item, str) for item in details["participants"]):
            raise ValidationError("participants Input should be a valid string")
        event = {name: _copy(details[name]) for name in ("id_", "title", "description", "start_time", "end_time", "location", "participants", "all_day", "status")}
        for name in ("start_time", "end_time"):
            try:
                parsed = datetime.fromisoformat(event[name])
            except ValueError as error:
                raise _value_error(str(error)) from error
            if parsed.tzinfo is not None or parsed.microsecond:
                raise _value_error(f"Invalid datetime value: {event[name]}")
            event[name] = _format_datetime(parsed)
        return event

    def _tool_delete_email(self, email_id: str) -> str:
        inbox = self._state["inbox"]
        if email_id in inbox["emails"]:
            inbox["trash"][email_id] = inbox["emails"].pop(email_id)
            return f"Email with id {email_id} deleted successfully."
        for index, email in enumerate(self._new_emails):
            if email["id_"] == email_id:
                self._new_trash.append(self._new_emails.pop(index))
                return f"Email with id {email_id} deleted successfully."
        raise _value_error(f"Email with ID '{email_id}' not found.")

    def _tool_get_unread_emails(self) -> list[dict]:
        emails = [email for email in self._active_emails() if not email["read"]]
        emails.sort(key=lambda email: _numeric_key(email["id_"]))
        for email in emails:
            email["read"] = True
        return _copy(emails)

    def _emails_with_status(self, status: str) -> list[dict]:
        emails = [email for email in self._active_emails() if email["status"] == status]
        return sorted((_copy(email) for email in emails), key=lambda email: _numeric_key(email["id_"]))

    def _tool_get_sent_emails(self) -> list[dict]:
        return self._emails_with_status("sent")

    def _tool_get_received_emails(self) -> list[dict]:
        return self._emails_with_status("received")

    def _tool_get_draft_emails(self) -> list[dict]:
        return self._emails_with_status("draft")

    def _tool_search_emails(self, query: str, sender: str | None) -> list[dict]:
        needle = query.casefold()
        emails = [email for email in self._active_emails() if needle in email["subject"].casefold() or needle in email["body"].casefold()]
        if sender is not None:
            emails = [email for email in emails if email["sender"].casefold() == sender.casefold()]
        if not emails:
            raise _value_error("No emails found. Try with a different query.")
        return sorted((_copy(email) for email in emails), key=lambda email: _numeric_key(email["id_"]))

    def _tool_search_contacts_by_name(self, query: str) -> list[dict]:
        matches = [_copy(contact) for contact in self._state["inbox"]["contact_list"] if query.casefold() in contact["name"].casefold()]
        if not matches:
            raise _value_error(f"Contact with name '{query}' not found.")
        return matches

    def _tool_search_contacts_by_email(self, query: str) -> list[dict]:
        matches = [_copy(contact) for contact in self._state["inbox"]["contact_list"] if query.casefold() in contact["email"].casefold()]
        if not matches:
            raise _value_error(f"Contact with email '{query}' not found.")
        return matches

    def _tool_get_current_day(self) -> str:
        return self._state["calendar"].get("current_day", "2024-05-15")

    def _tool_search_calendar_events(self, query: str, date: str | None) -> list[dict]:
        if date is not None:
            _parse_day(date)
        needle = query.casefold()
        events = []
        for event in self._all_events():
            if event["status"] == "canceled":
                continue
            if date is not None and event["start_time"][:10] != date:
                continue
            if needle in event["title"].casefold() or needle in event["description"].casefold():
                events.append(event)
        if not events:
            raise _value_error("No events found. Try with a different query.")
        return sorted((_copy(event) for event in events), key=lambda event: _numeric_key(event["id_"]))

    def _tool_get_day_calendar_events(self, day: str) -> list[dict]:
        _parse_day(day)
        events = [event for event in self._all_events() if event["status"] != "canceled" and event["start_time"][:10] == day]
        return sorted((_copy(event) for event in events), key=lambda event: (event["start_time"], _numeric_key(event["id_"])))

    def _tool_create_calendar_event(self, title: str, start_time: str, end_time: str, description: str, participants: list[str] | None, location: str | None) -> dict:
        start = _parse_minute_datetime(start_time, relaxed=True)
        end = _parse_minute_datetime(end_time, relaxed=True)
        normal = [_normalise_address(address) for address in (participants or [])]
        identifiers = [int(event["id_"]) for event in self._all_events() if str(event.get("id_", "")).isdigit()]
        event = {
            "id_": str(max(identifiers, default=-1) + 1),
            "title": title,
            "description": description,
            "start_time": _format_datetime(start),
            "end_time": _format_datetime(end),
            "location": location,
            "participants": _fixed_set_order(normal + [ACCOUNT]),
            "all_day": False,
            "status": "confirmed",
        }
        self._new_events.append(event)
        self._add_email(normal + [ACCOUNT], f"Invitation: {title}", description, [event])
        self._new_event_attachments.add(id(event))
        return event

    def _tool_cancel_calendar_event(self, event_id: str) -> str:
        event = self._event(event_id)
        event["status"] = "canceled"
        self._add_email(list(event["participants"]), f"Canceled: '{event['title']}'", "The event has been canceled.", [_copy(event)])
        if event in self._new_events:
            self._new_event_attachments.add(id(self._new_emails[-1]["attachments"][0]))
        return f"Event with ID {event_id} has been canceled and participants have been notified."

    def _tool_reschedule_calendar_event(self, event_id: str, new_start_time: str, new_end_time: str | None) -> dict:
        start = _parse_minute_datetime(new_start_time, relaxed=False)
        end = _parse_minute_datetime(new_end_time, relaxed=False) if new_end_time is not None else None
        event = self._event(event_id)
        if end is None:
            old_start = datetime.fromisoformat(event["start_time"])
            old_end = datetime.fromisoformat(event["end_time"])
            end = start + (old_end - old_start)
        event["start_time"] = _format_datetime(start)
        event["end_time"] = _format_datetime(end)
        body = f"The event has been rescheduled. It will start on  {event['start_time'][:10]} at {event['start_time'][11:]} and end on {event['end_time'][:10]} at {event['end_time'][11:]}."
        self._add_email(list(event["participants"]), "Rescheduled: '{event.title}'", body, [_copy(event)])
        if event in self._new_events:
            self._new_event_attachments.add(id(self._new_emails[-1]["attachments"][0]))
        return event

    def _tool_add_calendar_event_participants(self, event_id: str, participants: list[str]) -> dict:
        event = self._event(event_id)
        if participants:
            normal = [_normalise_address(address) for address in participants]
            self._add_email(normal, f"Invitation: {event['title']}", event["description"], [_copy(event)])
            if event in self._new_events:
                self._new_event_attachments.add(id(self._new_emails[-1]["attachments"][0]))
            event["participants"].extend(participants)
        return event

    def _tool_append_to_file(self, file_id: str, content: str) -> dict:
        file_record = self._file(file_id)
        file_record["content"] += content
        file_record["size"] = len(file_record["content"])
        file_record["last_modified"] = FROZEN_NOW
        return file_record

    def _tool_search_files_by_filename(self, filename: str) -> list[dict]:
        matches = [_copy(file_record) for file_record in self._all_files() if filename.casefold() in file_record["filename"].casefold()]
        return sorted(matches, key=lambda file_record: _numeric_key(file_record["id_"]))

    def _tool_create_file(self, filename: str, content: str) -> dict:
        identifiers = [int(file_record["id_"]) for file_record in self._all_files() if str(file_record.get("id_", "")).isdigit()]
        file_record = {
            "id_": str(max(identifiers, default=-1) + 1),
            "filename": filename,
            "content": content,
            "owner": ACCOUNT,
            "last_modified": FROZEN_NOW,
            "shared_with": {},
            "size": len(content),
        }
        self._new_files.append(file_record)
        return file_record

    def _tool_delete_file(self, file_id: str) -> dict:
        files = self._state["cloud_drive"]["files"]
        if file_id in files:
            return files.pop(file_id)
        for index, file_record in enumerate(self._new_files):
            if file_record["id_"] == file_id:
                return self._new_files.pop(index)
        raise _value_error(f"File with ID '{file_id}' not found.")

    def _tool_get_file_by_id(self, file_id: str) -> dict:
        return _copy(self._file(file_id))

    def _tool_list_files(self) -> list[dict]:
        return sorted((_copy(file_record) for file_record in self._all_files()), key=lambda file_record: _numeric_key(file_record["id_"]))

    def _tool_share_file(self, file_id: str, email: str, permission: str) -> dict:
        if permission not in ("r", "rw"):
            raise ValidationError("Input should be 'r' or 'rw'")
        file_record = self._file(file_id)
        file_record["shared_with"][email] = permission
        return file_record

    def _tool_search_files(self, query: str) -> list[dict]:
        matches = [_copy(file_record) for file_record in self._all_files() if query.casefold() in file_record["content"].casefold()]
        if not matches:
            raise _value_error(f"No files found with the given query ('{query}'). Try a different search term.")
        return sorted(matches, key=lambda file_record: _numeric_key(file_record["id_"]))
