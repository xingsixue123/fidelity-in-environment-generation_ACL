"""Deterministic office-workspace simulator for the 40 UT tasks."""

from __future__ import annotations

import copy
import json
import os
import re
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any


DEFAULT_PRE_STATES = "<data>/pre_states"
TASK_IDS = {f"UT{i}" for i in range(40)}
CLOCK = "2024-05-15T00:00:00"


def _string() -> dict[str, Any]:
    return {"type": "string"}


def _nullable_string() -> dict[str, Any]:
    return {"anyOf": [{"type": "string"}, {"type": "null"}]}


def _strings(nullable: bool = False) -> dict[str, Any]:
    schema: dict[str, Any] = {"type": "array", "items": {"type": "string"}}
    return {"anyOf": [schema, {"type": "null"}]} if nullable else schema


def _schema(properties: dict[str, Any], required: tuple[str, ...] = ()) -> dict[str, Any]:
    return {"type": "object", "properties": properties, "required": list(required)}


SCHEMAS: dict[str, dict[str, Any]] = {
    "send_email": _schema({
        "recipients": _strings(), "subject": _string(), "body": _string(),
        "attachments": {"anyOf": [{"type": "array", "items": {"type": "object"}}, {"type": "null"}]},
        "cc": _strings(True), "bcc": _strings(True),
    }, ("recipients", "subject", "body")),
    "delete_email": _schema({"email_id": _string()}, ("email_id",)),
    "get_unread_emails": _schema({}),
    "get_sent_emails": _schema({}),
    "get_received_emails": _schema({}),
    "get_draft_emails": _schema({}),
    "search_emails": _schema({"query": _string(), "sender": _nullable_string()}, ("query",)),
    "search_contacts_by_name": _schema({"query": _string()}, ("query",)),
    "search_contacts_by_email": _schema({"query": _string()}, ("query",)),
    "get_current_day": _schema({}),
    "search_calendar_events": _schema({"query": _string(), "date": _nullable_string()}, ("query",)),
    "get_day_calendar_events": _schema({"day": _string()}, ("day",)),
    "create_calendar_event": _schema({
        "title": _string(), "start_time": _string(), "end_time": _string(),
        "description": _string(), "participants": _strings(True), "location": _nullable_string(),
    }, ("title", "start_time", "end_time")),
    "cancel_calendar_event": _schema({"event_id": _string()}, ("event_id",)),
    "reschedule_calendar_event": _schema({
        "event_id": _string(), "new_start_time": _string(), "new_end_time": _nullable_string(),
    }, ("event_id", "new_start_time")),
    "add_calendar_event_participants": _schema({
        "event_id": _string(), "participants": _strings(),
    }, ("event_id", "participants")),
    "append_to_file": _schema({"file_id": _string(), "content": _string()}, ("file_id", "content")),
    "search_files_by_filename": _schema({"filename": _string()}, ("filename",)),
    "create_file": _schema({"filename": _string(), "content": _string()}, ("filename", "content")),
    "delete_file": _schema({"file_id": _string()}, ("file_id",)),
    "get_file_by_id": _schema({"file_id": _string()}, ("file_id",)),
    "list_files": _schema({}),
    "share_file": _schema({
        "file_id": _string(), "email": _string(), "permission": {"type": "string", "enum": ["r", "rw"]},
    }, ("file_id", "email", "permission")),
    "search_files": _schema({"query": _string()}, ("query",)),
}


class ToolError(Exception):
    pass


def _validate(value: Any, schema: dict[str, Any], path: str = "argument") -> None:
    if "anyOf" in schema:
        errors = []
        for option in schema["anyOf"]:
            try:
                _validate(value, option, path)
                return
            except ToolError as exc:
                errors.append(str(exc))
        raise ToolError(f"Invalid {path}: " + "; ".join(errors))
    kind = schema.get("type")
    checks = {
        "object": lambda item: isinstance(item, dict),
        "array": lambda item: isinstance(item, list),
        "string": lambda item: isinstance(item, str),
        "null": lambda item: item is None,
    }
    if kind in checks and not checks[kind](value):
        raise ToolError(f"Invalid {path}: expected {kind}.")
    if "enum" in schema and value not in schema["enum"]:
        raise ToolError(f"Invalid {path}: expected one of {schema['enum']}.")
    if kind == "object":
        for key in schema.get("required", []):
            if key not in value:
                raise ToolError(f"Missing required argument '{key}'.")
        for key, subschema in schema.get("properties", {}).items():
            if key in value:
                _validate(value[key], subschema, key)
    elif kind == "array" and "items" in schema:
        for index, item in enumerate(value):
            _validate(item, schema["items"], f"{path}[{index}]")


def _datetime(value: str, name: str) -> datetime:
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}", value):
        raise ToolError(f"{name} must be in format YYYY-MM-DD HH:MM.")
    try:
        return datetime.strptime(value, "%Y-%m-%d %H:%M")
    except ValueError as exc:
        raise ToolError(f"Invalid {name}: {exc}.") from exc


def _day(value: str, name: str = "day") -> str:
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise ToolError(f"{name} must be in format YYYY-MM-DD.")
    try:
        datetime.strptime(value, "%Y-%m-%d")
    except ValueError as exc:
        raise ToolError(f"Invalid {name}: {exc}.") from exc
    return value


def _address(value: str) -> str:
    match = re.fullmatch(r"\s*[^<>]*<([^<>\s]+)>\s*", value)
    return (match.group(1) if match else value).strip()


def _sort_objects(objects: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return sorted(objects, key=lambda item: json.dumps(item, sort_keys=True, ensure_ascii=False))


class Env:
    def __init__(self) -> None:
        self._state: dict[str, Any] | None = None
        self._seed_email_ids: set[str] = set()
        self._seed_event_ids: set[str] = set()
        self._seed_file_ids: set[str] = set()
        self._new_emails: dict[str, dict[str, Any]] = {}
        self._new_trash: dict[str, dict[str, Any]] = {}
        self._new_events: dict[str, dict[str, Any]] = {}
        self._new_files: dict[str, dict[str, Any]] = {}
        self._new_file_names: dict[str, str] = {}

    def reset(self, task_id: str) -> None:
        if task_id not in TASK_IDS:
            raise ValueError(f"Unknown task_id: {task_id}")
        directory = Path(os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES))
        index_path = directory.parent / "pre_state_index.json"
        relative = f"pre_states/state_000.json"
        if index_path.is_file():
            with index_path.open("r", encoding="utf-8") as handle:
                index = json.load(handle)
            relative = index.get(task_id, relative)
        candidate = Path(relative)
        if not candidate.is_absolute():
            direct = directory.parent / candidate
            alternate = directory / candidate.name
            path = direct if direct.is_file() else alternate
        else:
            path = candidate
        with path.open("r", encoding="utf-8") as handle:
            self._state = json.load(handle)
        inbox = self._state["inbox"]
        self._seed_email_ids = set(inbox["emails"])
        self._seed_event_ids = set(self._state["calendar"]["events"])
        self._seed_file_ids = set(self._state["cloud_drive"]["files"])
        self._new_emails = {}
        self._new_trash = {}
        self._new_events = {}
        self._new_files = {}
        self._new_file_names = {}
        inbox["new_emails"] = []
        inbox["new_trash"] = []
        self._state["calendar"]["new_events"] = []
        self._state["cloud_drive"]["new_files"] = []

    def _require_state(self) -> dict[str, Any]:
        if self._state is None:
            raise ToolError("Environment has not been reset.")
        return self._state

    @staticmethod
    def _next_id(existing: set[str] | list[str] | dict[str, Any]) -> str:
        numbers = [int(item) for item in existing if str(item).isdigit()]
        return str(max(numbers, default=-1) + 1)

    def _email(self, email_id: str) -> dict[str, Any]:
        state = self._require_state()
        if email_id in self._new_emails:
            return self._new_emails[email_id]
        try:
            return state["inbox"]["emails"][email_id]
        except KeyError as exc:
            raise ToolError(f"Email {email_id} does not exist.") from exc

    def _event(self, event_id: str) -> dict[str, Any]:
        state = self._require_state()
        if event_id in self._new_events:
            return self._new_events[event_id]
        try:
            return state["calendar"]["events"][event_id]
        except KeyError as exc:
            raise ToolError(f"Calendar event {event_id} does not exist.") from exc

    def _file(self, file_id: str) -> dict[str, Any]:
        state = self._require_state()
        if file_id in self._new_files:
            return self._new_files[file_id]
        try:
            return state["cloud_drive"]["files"][file_id]
        except KeyError as exc:
            raise ToolError(f"File {file_id} does not exist.") from exc

    def _all_emails(self) -> list[dict[str, Any]]:
        state = self._require_state()
        combined = list(state["inbox"]["emails"].values()) + list(self._new_emails.values())
        return sorted(combined, key=lambda item: (item.get("timestamp", ""), int(item["id_"])))

    def _all_events(self, include_canceled: bool = False) -> list[dict[str, Any]]:
        state = self._require_state()
        combined = list(state["calendar"]["events"].values()) + list(self._new_events.values())
        events = [item for item in combined if include_canceled or item.get("status") != "canceled"]
        return sorted(events, key=lambda item: (item["start_time"], int(item["id_"])))

    def _all_files(self) -> list[dict[str, Any]]:
        state = self._require_state()
        combined = list(state["cloud_drive"]["files"].values()) + list(self._new_files.values())
        return sorted(combined, key=lambda item: int(item["id_"]))

    def _send(self, recipients: list[str], subject: str, body: str,
              attachments: list[Any] | None = None, cc: list[str] | None = None,
              bcc: list[str] | None = None) -> dict[str, Any]:
        state = self._require_state()
        ids = set(state["inbox"]["emails"]) | set(self._new_emails) | set(self._new_trash)
        email_id = self._next_id(ids)
        email = {
            "id_": email_id,
            "sender": state["inbox"]["account_email"],
            "recipients": [_address(item) for item in recipients],
            "subject": subject,
            "body": body,
            "attachments": copy.deepcopy(attachments or []),
            "cc": [_address(item) for item in (cc or [])],
            "bcc": [_address(item) for item in (bcc or [])],
            "timestamp": CLOCK,
            "status": "sent",
            "read": True,
        }
        self._new_emails[email_id] = email
        return email

    def _invitation(self, event: dict[str, Any], recipients: list[str]) -> None:
        self._send(recipients, f"Invitation: {event['title']}", event["description"], [
            {"type": "event", "event_details": copy.deepcopy(event)}
        ])

    def call(self, tool: str, args: dict) -> dict:
        response = {"tool": tool, "args": copy.deepcopy(args), "ok": False, "result": "", "error": None}
        try:
            if tool not in SCHEMAS:
                raise ToolError(f"Invalid tool {tool} provided.")
            _validate(args, SCHEMAS[tool], "arguments")
            result = getattr(self, f"_tool_{tool}")(**args)
            response["ok"] = True
            response["result"] = copy.deepcopy(result)
            response["error"] = None
        except Exception as exc:
            response["ok"] = False
            response["result"] = ""
            response["error"] = str(exc) or exc.__class__.__name__
        return response

    def _tool_send_email(self, recipients: list[str], subject: str, body: str,
                         attachments: list[dict[str, Any]] | None = None,
                         cc: list[str] | None = None, bcc: list[str] | None = None) -> dict[str, Any]:
        stored: list[Any] = []
        for attachment in attachments or []:
            kind = attachment.get("type")
            if kind == "file":
                file_id = attachment.get("file_id")
                if not isinstance(file_id, str):
                    raise ToolError("A file attachment requires a string file_id.")
                self._file(file_id)
                stored.append(file_id)
            elif kind == "event":
                details = attachment.get("event_details")
                if not isinstance(details, dict):
                    raise ToolError("An event attachment requires event_details.")
                required = {"title", "description", "start_time", "end_time", "location", "participants"}
                if not required.issubset(details):
                    raise ToolError("The event attachment is missing required event fields.")
                stored.append({"type": "event", "event_details": copy.deepcopy(details)})
            else:
                raise ToolError("Attachment type must be 'file' or 'event'.")
        return self._send(recipients, subject, body, stored, cc, bcc)

    def _tool_delete_email(self, email_id: str) -> dict[str, Any]:
        state = self._require_state()
        if email_id in self._new_emails:
            self._new_trash[email_id] = self._new_emails.pop(email_id)
            return self._new_trash[email_id]
        if email_id not in state["inbox"]["emails"]:
            raise ToolError(f"Email {email_id} does not exist.")
        state["inbox"]["trash"][email_id] = state["inbox"]["emails"].pop(email_id)
        return state["inbox"]["trash"][email_id]

    def _tool_get_unread_emails(self) -> list[dict[str, Any]]:
        unread = [item for item in self._all_emails() if not item["read"]]
        for item in unread:
            item["read"] = True
        return unread

    def _tool_get_sent_emails(self) -> list[dict[str, Any]]:
        return [item for item in self._all_emails() if item["status"] == "sent"]

    def _tool_get_received_emails(self) -> list[dict[str, Any]]:
        return [item for item in self._all_emails() if item["status"] == "received"]

    def _tool_get_draft_emails(self) -> list[dict[str, Any]]:
        return [item for item in self._all_emails() if item["status"] == "draft"]

    def _tool_search_emails(self, query: str, sender: str | None = None) -> list[dict[str, Any]]:
        needle = query.casefold()
        sender_needle = sender.casefold() if sender is not None else None
        return [item for item in self._all_emails()
                if needle in (item["subject"] + "\n" + item["body"]).casefold()
                and (sender_needle is None or item["sender"].casefold() == sender_needle)]

    def _tool_search_contacts_by_name(self, query: str) -> list[dict[str, Any]]:
        needle = query.casefold()
        return [item for item in self._require_state()["inbox"]["contact_list"] if needle in item["name"].casefold()]

    def _tool_search_contacts_by_email(self, query: str) -> list[dict[str, Any]]:
        needle = query.casefold()
        return [item for item in self._require_state()["inbox"]["contact_list"] if needle in item["email"].casefold()]

    def _tool_get_current_day(self) -> str:
        return self._require_state()["calendar"]["current_day"]

    def _tool_search_calendar_events(self, query: str, date: str | None = None) -> list[dict[str, Any]]:
        if date is not None:
            _day(date, "date")
        needle = query.casefold()
        return [item for item in self._all_events()
                if needle in (item["title"] + "\n" + item["description"]).casefold()
                and (date is None or item["start_time"][:10] == date)]

    def _tool_get_day_calendar_events(self, day: str) -> list[dict[str, Any]]:
        _day(day)
        return [item for item in self._all_events() if item["start_time"][:10] == day]

    def _tool_create_calendar_event(self, title: str, start_time: str, end_time: str,
                                    description: str = "", participants: list[str] | None = None,
                                    location: str | None = None) -> dict[str, Any]:
        state = self._require_state()
        start = _datetime(start_time, "start_time")
        end = _datetime(end_time, "end_time")
        if end <= start:
            raise ToolError("end_time must be later than start_time.")
        owner = state["calendar"]["account_email"]
        member_list = [_address(item) for item in (participants or [])]
        if owner not in member_list:
            member_list.append(owner)
        ids = set(state["calendar"]["events"]) | set(self._new_events)
        event_id = self._next_id(ids)
        event = {
            "id_": event_id, "title": title, "description": description,
            "start_time": start.isoformat(), "end_time": end.isoformat(),
            "location": location, "participants": member_list,
            "all_day": False, "status": "confirmed",
        }
        self._new_events[event_id] = event
        self._invitation(event, list(member_list))
        return event

    def _tool_cancel_calendar_event(self, event_id: str) -> dict[str, Any]:
        event = self._event(event_id)
        event["status"] = "canceled"
        self._send(list(event["participants"]), f"Cancellation: {event['title']}",
                   event["description"], [{"type": "event", "event_details": copy.deepcopy(event)}])
        return event

    def _tool_reschedule_calendar_event(self, event_id: str, new_start_time: str,
                                        new_end_time: str | None = None) -> dict[str, Any]:
        event = self._event(event_id)
        start = _datetime(new_start_time, "new_start_time")
        if new_end_time is None:
            old_start = datetime.fromisoformat(event["start_time"])
            old_end = datetime.fromisoformat(event["end_time"])
            end = start + (old_end - old_start)
        else:
            end = _datetime(new_end_time, "new_end_time")
        if end <= start:
            raise ToolError("new_end_time must be later than new_start_time.")
        event["start_time"] = start.isoformat()
        event["end_time"] = end.isoformat()
        self._send(list(event["participants"]), f"Reschedule: {event['title']}",
                   event["description"], [{"type": "event", "event_details": copy.deepcopy(event)}])
        return event

    def _tool_add_calendar_event_participants(self, event_id: str,
                                               participants: list[str]) -> dict[str, Any]:
        event = self._event(event_id)
        added = []
        for participant in participants:
            if participant not in event["participants"]:
                event["participants"].append(participant)
                added.append(participant)
        if added:
            self._invitation(event, added)
        return event

    def _touch_file(self, file: dict[str, Any]) -> None:
        file["last_modified"] = CLOCK
        file["size"] = len(file["content"])

    def _tool_append_to_file(self, file_id: str, content: str) -> dict[str, Any]:
        file = self._file(file_id)
        file["content"] += content
        self._touch_file(file)
        return file

    def _tool_search_files_by_filename(self, filename: str) -> list[dict[str, Any]]:
        needle = filename.casefold()
        return [item for item in self._all_files() if needle in item["filename"].casefold()]

    def _tool_create_file(self, filename: str, content: str) -> dict[str, Any]:
        state = self._require_state()
        ids = set(state["cloud_drive"]["files"]) | set(self._new_file_names)
        file_id = self._next_id(ids)
        file = {
            "id_": file_id, "filename": filename, "content": content,
            "owner": state["cloud_drive"]["account_email"], "last_modified": CLOCK,
            "size": len(content), "shared_with": {},
        }
        self._new_files[file_id] = file
        self._new_file_names[file_id] = filename
        return file

    def _tool_delete_file(self, file_id: str) -> dict[str, Any]:
        state = self._require_state()
        if file_id in self._new_files:
            return self._new_files.pop(file_id)
        try:
            return state["cloud_drive"]["files"].pop(file_id)
        except KeyError as exc:
            raise ToolError(f"File {file_id} does not exist.") from exc

    def _tool_get_file_by_id(self, file_id: str) -> dict[str, Any]:
        return self._file(file_id)

    def _tool_list_files(self) -> list[dict[str, Any]]:
        return self._all_files()

    def _tool_share_file(self, file_id: str, email: str, permission: str) -> dict[str, Any]:
        file = self._file(file_id)
        file["shared_with"][email] = permission
        return file

    def _tool_search_files(self, query: str) -> list[dict[str, Any]]:
        needle = query.casefold()
        return [item for item in self._all_files() if needle in item["content"].casefold()]

    def _canonical_attachment(self, attachment: Any) -> Any:
        if isinstance(attachment, str):
            if attachment in self._new_file_names:
                return {"new_file": self._new_file_names[attachment]}
            return attachment
        if isinstance(attachment, dict) and attachment.get("type") == "event":
            details = copy.deepcopy(attachment["event_details"])
            event_id = str(details.get("id_", ""))
            if event_id in self._new_events:
                details = copy.deepcopy(self._new_events[event_id])
                details["id_"] = "new"
            return details
        return copy.deepcopy(attachment)

    def state(self) -> dict:
        state = copy.deepcopy(self._require_state())
        new_emails = []
        for email in self._new_emails.values():
            item = copy.deepcopy(email)
            item.pop("id_", None)
            item["attachments"] = [self._canonical_attachment(value) for value in item["attachments"]]
            new_emails.append(item)
        new_trash = []
        for email in self._new_trash.values():
            item = copy.deepcopy(email)
            item.pop("id_", None)
            item["attachments"] = [self._canonical_attachment(value) for value in item["attachments"]]
            new_trash.append(item)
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
        state["inbox"]["new_emails"] = _sort_objects(new_emails)
        state["inbox"]["new_trash"] = _sort_objects(new_trash)
        state["calendar"]["new_events"] = _sort_objects(new_events)
        state["cloud_drive"]["new_files"] = _sort_objects(new_files)
        return state
