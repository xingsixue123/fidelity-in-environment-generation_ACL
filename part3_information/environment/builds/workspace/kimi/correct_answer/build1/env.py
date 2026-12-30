"""Deterministic simulator for the email, calendar, and cloud-drive tools."""

from __future__ import annotations

import copy
import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any


_DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)


class _ToolError(Exception):
    pass


def _string_list(value: Any) -> bool:
    return isinstance(value, list) and all(isinstance(item, str) for item in value)


def _id_key(value: str) -> tuple[int, int | str]:
    return (0, int(value)) if value.isdigit() else (1, value)


def _content_key(value: Any) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


class Env:
    def reset(self, task_id: str) -> None:
        pre_states = Path(os.environ.get("EDRIFT_PRE_STATES", _DEFAULT_PRE_STATES))
        with (pre_states.parent / "pre_state_index.json").open(encoding="utf-8") as handle:
            index = json.load(handle)
        if task_id not in index:
            raise ValueError(f"Unknown task {task_id!r}.")
        relative = Path(index[task_id])
        if relative.parts and relative.parts[0] == "pre_states":
            relative = Path(*relative.parts[1:])
        path = pre_states / relative
        with path.open(encoding="utf-8") as handle:
            loaded = json.load(handle)

        self.task_id = task_id
        self._data = loaded
        self._emails = self._data["inbox"]["emails"]
        self._trash = self._data["inbox"]["trash"]
        self._events = self._data["calendar"]["events"]
        self._files = self._data["cloud_drive"]["files"]
        self._new_emails: dict[str, dict] = {}
        self._new_trash: dict[str, dict] = {}
        self._new_events: dict[str, dict] = {}
        self._new_files: dict[str, dict] = {}
        self._created_file_names: dict[str, str] = {}
        self._id_counters = {
            "email": int(self._next_id(self._emails, self._trash)),
            "event": int(self._next_id(self._events)),
            "file": int(self._next_id(self._files)),
        }
        self._data["inbox"]["new_emails"] = []
        self._data["inbox"]["new_trash"] = []
        self._data["calendar"]["new_events"] = []
        self._data["cloud_drive"]["new_files"] = []

    def state(self) -> dict:
        self._require_reset()
        result = copy.deepcopy(self._data)
        new_emails = [self._canonical_email(email) for email in self._new_emails.values()]
        new_trash = [self._canonical_email(email) for email in self._new_trash.values()]
        new_events = []
        for event in self._new_events.values():
            item = copy.deepcopy(event)
            item["id_"] = "new"
            new_events.append(item)
        new_files = []
        for file in self._new_files.values():
            item = copy.deepcopy(file)
            item.pop("id_", None)
            new_files.append(item)
        result["inbox"]["new_emails"] = sorted(new_emails, key=_content_key)
        result["inbox"]["new_trash"] = sorted(new_trash, key=_content_key)
        result["calendar"]["new_events"] = sorted(new_events, key=_content_key)
        result["cloud_drive"]["new_files"] = sorted(new_files, key=_content_key)
        return result

    def call(self, tool: str, args: dict) -> dict:
        safe_tool = tool if isinstance(tool, (str, int, float, bool, type(None))) else None
        try:
            encoded = json.dumps(args, allow_nan=False)
            safe_args = json.loads(encoded)
        except Exception:
            safe_args = {}
        response = {"tool": safe_tool, "args": safe_args, "ok": False, "result": "", "error": None}
        try:
            if not isinstance(tool, str):
                raise _ToolError("Invalid tool provided.")
            if tool not in _HANDLERS:
                raise _ToolError(f"Invalid tool {tool} provided.")
            self._require_reset()
            if not isinstance(args, dict):
                raise _ToolError("Arguments must be an object.")
            json.dumps(args, allow_nan=False)
            self._validate(tool, args)
            result = getattr(self, _HANDLERS[tool])(**args)
            json.dumps(result, allow_nan=False)
            response.update(ok=True, result=copy.deepcopy(result), error=None)
        except _ToolError as exc:
            response["error"] = str(exc)
        except Exception as exc:
            response["error"] = f"Tool call failed: {exc}"
        return response

    def _require_reset(self) -> None:
        if not hasattr(self, "_data"):
            raise _ToolError("Environment has not been reset.")

    @property
    def _now(self) -> str:
        return self._data["calendar"]["current_day"] + "T00:00:00"

    def _validate(self, tool: str, args: dict) -> None:
        required, optional = _SCHEMAS[tool]
        for name in required:
            if name not in args:
                raise _ToolError(f"Missing required argument {name!r}.")
        types = {**required, **optional}
        for name, value in args.items():
            if name not in types:
                continue
            expected = types[name]
            valid = True
            if expected == "string":
                valid = isinstance(value, str)
            elif expected == "string_or_null":
                valid = value is None or isinstance(value, str)
            elif expected == "strings":
                valid = _string_list(value)
            elif expected == "strings_or_null":
                valid = value is None or _string_list(value)
            elif expected == "attachments_or_null":
                valid = value is None or (
                    isinstance(value, list) and all(isinstance(item, dict) for item in value)
                )
            if not valid:
                raise _ToolError(f"Argument {name!r} has the wrong type.")
        for name in ("day", "date"):
            if name in args and args[name] is not None:
                self._parse_date(args[name])
        for name in ("start_time", "end_time", "new_start_time", "new_end_time"):
            if name in args and args[name] is not None:
                self._parse_minute(args[name])
        if "permission" in args and args["permission"] not in ("r", "rw"):
            raise _ToolError("Argument 'permission' must be 'r' or 'rw'.")
        if "attachments" in args and args["attachments"] is not None:
            for attachment in args["attachments"]:
                self._validate_attachment(attachment)

    @staticmethod
    def _parse_date(value: Any) -> datetime:
        if not isinstance(value, str):
            raise _ToolError("Date must be a string in YYYY-MM-DD format.")
        try:
            parsed = datetime.strptime(value, "%Y-%m-%d")
        except ValueError as exc:
            raise _ToolError("Date must be in YYYY-MM-DD format.") from exc
        if parsed.strftime("%Y-%m-%d") != value:
            raise _ToolError("Date must be in YYYY-MM-DD format.")
        return parsed

    @staticmethod
    def _parse_minute(value: Any) -> datetime:
        if not isinstance(value, str):
            raise _ToolError("Time must be a string in YYYY-MM-DD HH:MM format.")
        try:
            parsed = datetime.strptime(value, "%Y-%m-%d %H:%M")
        except ValueError as exc:
            raise _ToolError("Time must be in YYYY-MM-DD HH:MM format.") from exc
        if parsed.strftime("%Y-%m-%d %H:%M") != value:
            raise _ToolError("Time must be in YYYY-MM-DD HH:MM format.")
        return parsed

    def _validate_attachment(self, attachment: dict) -> None:
        kind = attachment.get("type")
        if kind == "file":
            if not isinstance(attachment.get("file_id"), str):
                raise _ToolError("A file attachment requires a string file_id.")
        elif kind == "event":
            details = attachment.get("event_details")
            if not isinstance(details, dict):
                raise _ToolError("An event attachment requires event_details.")
            fields = ("title", "description", "start_time", "end_time", "location", "participants")
            if any(field not in details for field in fields):
                raise _ToolError("Event attachment details are incomplete.")
            if not isinstance(details["title"], str) or not isinstance(details["description"], str):
                raise _ToolError("Invalid event attachment details.")
            if details["location"] is not None and not isinstance(details["location"], str):
                raise _ToolError("Invalid event attachment location.")
            if not _string_list(details["participants"]):
                raise _ToolError("Invalid event attachment participants.")
            try:
                start = datetime.fromisoformat(details["start_time"])
                end = datetime.fromisoformat(details["end_time"])
            except (TypeError, ValueError) as exc:
                raise _ToolError("Event attachment times must be in ISO format.") from exc
            if end <= start:
                raise _ToolError("Event attachment end_time must be after start_time.")
        else:
            raise _ToolError("Attachment type must be 'file' or 'event'.")

    @staticmethod
    def _next_id(*groups: dict[str, dict]) -> str:
        ids = [int(key) for group in groups for key in group if key.isdigit()]
        return str(max(ids, default=-1) + 1)

    def _allocate_id(self, kind: str) -> str:
        allocated = self._id_counters[kind]
        self._id_counters[kind] += 1
        return str(allocated)

    def _all_emails(self) -> dict[str, dict]:
        return {**self._emails, **self._new_emails}

    def _all_events(self, include_canceled: bool = True) -> dict[str, dict]:
        events = {**self._events, **self._new_events}
        if include_canceled:
            return events
        return {key: event for key, event in events.items() if event.get("status") != "canceled"}

    def _all_files(self) -> dict[str, dict]:
        return {**self._files, **self._new_files}

    @staticmethod
    def _sorted_items(objects: dict[str, dict]) -> list[dict]:
        return [copy.deepcopy(objects[key]) for key in sorted(objects, key=_id_key)]

    def _canonical_email(self, email: dict) -> dict:
        item = copy.deepcopy(email)
        item.pop("id_", None)
        attachments = []
        for attachment in item.get("attachments", []):
            if attachment.get("type") == "file":
                file_id = attachment.get("file_id")
                if file_id in self._created_file_names:
                    attachments.append({"new_file": self._created_file_names[file_id]})
                else:
                    attachments.append(copy.deepcopy(attachment))
            elif attachment.get("type") == "event":
                copied = copy.deepcopy(attachment)
                details = copied.get("event_details", {})
                if details.get("id_") in self._new_events:
                    details["id_"] = "new"
                attachments.append(copied)
            else:
                attachments.append(copy.deepcopy(attachment))
        item["attachments"] = attachments
        return item

    def _send_email(
        self,
        recipients: list[str],
        subject: str,
        body: str,
        attachments: list[dict] | None = None,
        cc: list[str] | None = None,
        bcc: list[str] | None = None,
    ) -> dict:
        stored_attachments = []
        for attachment in attachments or []:
            if attachment["type"] == "file":
                file_id = attachment["file_id"]
                if file_id not in self._all_files():
                    raise _ToolError(f"No file with id {file_id!r} exists.")
                stored_attachments.append({"type": "file", "file_id": file_id})
            else:
                stored_attachments.append(
                    {"type": "event", "event_details": copy.deepcopy(attachment["event_details"])}
                )
        email_id = self._allocate_id("email")
        email = {
            "id_": email_id,
            "sender": self._data["inbox"]["account_email"],
            "recipients": list(recipients),
            "subject": subject,
            "body": body,
            "attachments": stored_attachments,
            "cc": list(cc or []),
            "bcc": list(bcc or []),
            "timestamp": self._now,
            "read": True,
            "status": "sent",
        }
        self._new_emails[email_id] = email
        return email

    def _send_event_notification(self, event: dict, recipients: list[str], subject: str) -> None:
        owner = self._data["calendar"]["account_email"]
        recipients = [address for address in recipients if address != owner]
        if not recipients:
            return
        body = (
            f"{event['title']}\nStart: {event['start_time']}\nEnd: {event['end_time']}\n"
            f"Location: {event.get('location') or ''}\n\n{event.get('description', '')}"
        )
        self._send_email(
            recipients,
            subject,
            body,
            attachments=[{"type": "event", "event_details": copy.deepcopy(event)}],
        )

    def _tool_send_email(self, recipients, subject, body, attachments=None, cc=None, bcc=None):
        return self._send_email(recipients, subject, body, attachments, cc, bcc)

    def _tool_delete_email(self, email_id):
        if email_id in self._emails:
            email = self._emails.pop(email_id)
            self._trash[email_id] = email
            return email
        if email_id in self._new_emails:
            email = self._new_emails.pop(email_id)
            self._new_trash[email_id] = email
            return email
        raise _ToolError(f"No email with id {email_id!r} exists in the inbox.")

    def _tool_get_unread_emails(self):
        emails = [
            email
            for email in self._all_emails().values()
            if email.get("status") == "received" and not email.get("read", False)
        ]
        for email in emails:
            email["read"] = True
        return [copy.deepcopy(email) for email in sorted(emails, key=lambda item: _id_key(item["id_"]))]

    def _tool_get_sent_emails(self):
        return self._sorted_items({k: v for k, v in self._all_emails().items() if v.get("status") == "sent"})

    def _tool_get_received_emails(self):
        return self._sorted_items(
            {k: v for k, v in self._all_emails().items() if v.get("status") == "received"}
        )

    def _tool_get_draft_emails(self):
        return self._sorted_items(
            {k: v for k, v in self._all_emails().items() if v.get("status") == "draft"}
        )

    def _tool_search_emails(self, query, sender=None):
        needle = query.casefold()
        sender_needle = sender.casefold() if sender is not None else None
        matches = {
            key: email
            for key, email in self._all_emails().items()
            if needle in (email.get("subject", "") + "\n" + email.get("body", "")).casefold()
            and (sender_needle is None or email.get("sender", "").casefold() == sender_needle)
        }
        return self._sorted_items(matches)

    def _tool_search_contacts_by_name(self, query):
        needle = query.casefold()
        return [copy.deepcopy(c) for c in self._data["inbox"]["contact_list"] if needle in c["name"].casefold()]

    def _tool_search_contacts_by_email(self, query):
        needle = query.casefold()
        return [copy.deepcopy(c) for c in self._data["inbox"]["contact_list"] if needle in c["email"].casefold()]

    def _tool_get_current_day(self):
        return self._data["calendar"]["current_day"]

    def _tool_search_calendar_events(self, query, date=None):
        needle = query.casefold()
        matches = {}
        for key, event in self._all_events(include_canceled=False).items():
            text = (event.get("title", "") + "\n" + event.get("description", "")).casefold()
            if needle in text and (date is None or event["start_time"][:10] == date):
                matches[key] = event
        return self._sorted_items(matches)

    def _tool_get_day_calendar_events(self, day):
        return self._sorted_items(
            {
                key: event
                for key, event in self._all_events(include_canceled=False).items()
                if event["start_time"][:10] == day
            }
        )

    def _tool_create_calendar_event(
        self, title, start_time, end_time, description="", participants=None, location=None
    ):
        start = self._parse_minute(start_time)
        end = self._parse_minute(end_time)
        if end <= start:
            raise _ToolError("Event end_time must be after start_time.")
        owner = self._data["calendar"]["account_email"]
        attendee_list = [owner]
        for address in participants or []:
            if address not in attendee_list:
                attendee_list.append(address)
        event_id = self._allocate_id("event")
        event = {
            "id_": event_id,
            "title": title,
            "description": description,
            "start_time": start.isoformat(timespec="seconds"),
            "end_time": end.isoformat(timespec="seconds"),
            "location": location,
            "participants": attendee_list,
            "all_day": False,
            "status": "confirmed",
        }
        self._new_events[event_id] = event
        self._send_event_notification(event, attendee_list, f"Invitation: {title}")
        return event

    def _find_event(self, event_id: str) -> dict:
        events = self._all_events()
        if event_id not in events:
            raise _ToolError(f"No calendar event with id {event_id!r} exists.")
        return events[event_id]

    def _tool_cancel_calendar_event(self, event_id):
        event = self._find_event(event_id)
        if event.get("status") == "canceled":
            raise _ToolError(f"Calendar event {event_id!r} is already canceled.")
        event["status"] = "canceled"
        self._send_event_notification(event, event["participants"], f"Canceled: {event['title']}")
        return event

    def _tool_reschedule_calendar_event(self, event_id, new_start_time, new_end_time=None):
        event = self._find_event(event_id)
        old_start = datetime.fromisoformat(event["start_time"])
        old_end = datetime.fromisoformat(event["end_time"])
        start = self._parse_minute(new_start_time)
        end = self._parse_minute(new_end_time) if new_end_time is not None else start + (old_end - old_start)
        if end <= start:
            raise _ToolError("Event new_end_time must be after new_start_time.")
        event["start_time"] = start.isoformat(timespec="seconds")
        event["end_time"] = end.isoformat(timespec="seconds")
        self._send_event_notification(event, event["participants"], f"Rescheduled: {event['title']}")
        return event

    def _tool_add_calendar_event_participants(self, event_id, participants):
        event = self._find_event(event_id)
        added = []
        for address in participants:
            if address not in event["participants"]:
                event["participants"].append(address)
                added.append(address)
        self._send_event_notification(event, added, f"Invitation: {event['title']}")
        return event

    def _find_file(self, file_id: str) -> dict:
        files = self._all_files()
        if file_id not in files:
            raise _ToolError(f"No file with id {file_id!r} exists.")
        return files[file_id]

    def _tool_append_to_file(self, file_id, content):
        file = self._find_file(file_id)
        file["content"] += content
        file["size"] = len(file["content"])
        file["last_modified"] = self._now
        return file

    def _tool_search_files_by_filename(self, filename):
        needle = filename.casefold()
        return self._sorted_items(
            {key: file for key, file in self._all_files().items() if needle in file["filename"].casefold()}
        )

    def _tool_create_file(self, filename, content):
        file_id = self._allocate_id("file")
        file = {
            "id_": file_id,
            "filename": filename,
            "content": content,
            "size": len(content),
            "last_modified": self._now,
            "owner": self._data["cloud_drive"]["account_email"],
            "shared_with": {},
        }
        self._new_files[file_id] = file
        self._created_file_names[file_id] = filename
        return file

    def _tool_delete_file(self, file_id):
        if file_id in self._files:
            return self._files.pop(file_id)
        if file_id in self._new_files:
            return self._new_files.pop(file_id)
        raise _ToolError(f"No file with id {file_id!r} exists.")

    def _tool_get_file_by_id(self, file_id):
        return self._find_file(file_id)

    def _tool_list_files(self):
        return self._sorted_items(self._all_files())

    def _tool_share_file(self, file_id, email, permission):
        file = self._find_file(file_id)
        file["shared_with"][email] = permission
        file["last_modified"] = self._now
        return file

    def _tool_search_files(self, query):
        needle = query.casefold()
        return self._sorted_items(
            {key: file for key, file in self._all_files().items() if needle in file["content"].casefold()}
        )


_SCHEMAS = {
    "send_email": (
        {"recipients": "strings", "subject": "string", "body": "string"},
        {"attachments": "attachments_or_null", "cc": "strings_or_null", "bcc": "strings_or_null"},
    ),
    "delete_email": ({"email_id": "string"}, {}),
    "get_unread_emails": ({}, {}),
    "get_sent_emails": ({}, {}),
    "get_received_emails": ({}, {}),
    "get_draft_emails": ({}, {}),
    "search_emails": ({"query": "string"}, {"sender": "string_or_null"}),
    "search_contacts_by_name": ({"query": "string"}, {}),
    "search_contacts_by_email": ({"query": "string"}, {}),
    "get_current_day": ({}, {}),
    "search_calendar_events": ({"query": "string"}, {"date": "string_or_null"}),
    "get_day_calendar_events": ({"day": "string"}, {}),
    "create_calendar_event": (
        {"title": "string", "start_time": "string", "end_time": "string"},
        {"description": "string", "participants": "strings_or_null", "location": "string_or_null"},
    ),
    "cancel_calendar_event": ({"event_id": "string"}, {}),
    "reschedule_calendar_event": (
        {"event_id": "string", "new_start_time": "string"},
        {"new_end_time": "string_or_null"},
    ),
    "add_calendar_event_participants": ({"event_id": "string", "participants": "strings"}, {}),
    "append_to_file": ({"file_id": "string", "content": "string"}, {}),
    "search_files_by_filename": ({"filename": "string"}, {}),
    "create_file": ({"filename": "string", "content": "string"}, {}),
    "delete_file": ({"file_id": "string"}, {}),
    "get_file_by_id": ({"file_id": "string"}, {}),
    "list_files": ({}, {}),
    "share_file": ({"file_id": "string", "email": "string", "permission": "string"}, {}),
    "search_files": ({"query": "string"}, {}),
}

_HANDLERS = {name: "_tool_" + name for name in _SCHEMAS}
