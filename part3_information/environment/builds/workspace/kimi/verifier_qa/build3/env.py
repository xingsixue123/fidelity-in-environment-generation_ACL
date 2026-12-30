"""Deterministic, standard-library-only office workspace simulator."""

from __future__ import annotations

import copy
import json
import os
import re
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any


_CLOCK = "2024-05-15T00:00:00"

_SCHEMAS = {
    "send_email": ({"recipients": list, "subject": str, "body": str, "attachments": (list, type(None)), "cc": (list, type(None)), "bcc": (list, type(None))}, ["recipients", "subject", "body"]),
    "delete_email": ({"email_id": str}, ["email_id"]),
    "get_unread_emails": ({}, []),
    "get_sent_emails": ({}, []),
    "get_received_emails": ({}, []),
    "get_draft_emails": ({}, []),
    "search_emails": ({"query": str, "sender": (str, type(None))}, ["query"]),
    "search_contacts_by_name": ({"query": str}, ["query"]),
    "search_contacts_by_email": ({"query": str}, ["query"]),
    "get_current_day": ({}, []),
    "search_calendar_events": ({"query": str, "date": (str, type(None))}, ["query"]),
    "get_day_calendar_events": ({"day": str}, ["day"]),
    "create_calendar_event": ({"title": str, "start_time": str, "end_time": str, "description": str, "participants": (list, type(None)), "location": (str, type(None))}, ["title", "start_time", "end_time"]),
    "cancel_calendar_event": ({"event_id": str}, ["event_id"]),
    "reschedule_calendar_event": ({"event_id": str, "new_start_time": str, "new_end_time": (str, type(None))}, ["event_id", "new_start_time"]),
    "add_calendar_event_participants": ({"event_id": str, "participants": list}, ["event_id", "participants"]),
    "append_to_file": ({"file_id": str, "content": str}, ["file_id", "content"]),
    "search_files_by_filename": ({"filename": str}, ["filename"]),
    "create_file": ({"filename": str, "content": str}, ["filename", "content"]),
    "delete_file": ({"file_id": str}, ["file_id"]),
    "get_file_by_id": ({"file_id": str}, ["file_id"]),
    "list_files": ({}, []),
    "share_file": ({"file_id": str, "email": str, "permission": str}, ["file_id", "email", "permission"]),
    "search_files": ({"query": str}, ["query"]),
}


def _address(value: str) -> str:
    match = re.fullmatch(r"\s*(?:[^<>]*?<)\s*([^<>\s]+)\s*>\s*", value)
    return match.group(1) if match else value.strip()


def _day(value: str) -> str:
    try:
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
            raise ValueError
        return datetime.strptime(value, "%Y-%m-%d").strftime("%Y-%m-%d")
    except (TypeError, ValueError) as exc:
        raise ValueError("Date must be in YYYY-MM-DD format.") from exc


def _event_time(value: str) -> datetime:
    try:
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}", value):
            raise ValueError
        return datetime.strptime(value, "%Y-%m-%d %H:%M")
    except (TypeError, ValueError) as exc:
        raise ValueError("Event times must be in YYYY-MM-DD HH:MM format.") from exc


def _iso(value: datetime) -> str:
    return value.strftime("%Y-%m-%dT%H:%M:00")


def _sort_key(value: Any) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def _id_key(value: str) -> tuple[int, int | str]:
    return (0, int(value)) if value.isdigit() else (1, value)


class Env:
    def __init__(self) -> None:
        self._state: dict[str, Any] | None = None
        self.task_id: str | None = None

    def reset(self, task_id: str) -> None:
        directory = Path(os.environ.get(
            "EDRIFT_PRE_STATES",
            "<data>/pre_states",
        ))
        index = json.loads((directory.parent / "pre_state_index.json").read_text(encoding="utf-8"))
        if task_id not in index:
            raise ValueError(f"Unknown task {task_id!r}.")
        relative = Path(index[task_id])
        path = relative if relative.is_absolute() else directory.parent / relative
        self._state = json.loads(path.read_text(encoding="utf-8"))
        self.task_id = task_id

    def state(self) -> dict:
        if self._state is None:
            return {}
        result = copy.deepcopy(self._state)
        drive = result["cloud_drive"]
        new_files = drive["new_files"]
        file_names = {item["id_"]: item["filename"] for item in new_files}
        new_event_ids = {item["id_"] for item in result["calendar"]["new_events"]}
        for item in new_files:
            item.pop("id_", None)
        for item in result["calendar"]["new_events"]:
            item["id_"] = "new"
        inbox = result["inbox"]
        for collection in (inbox["new_emails"], inbox["new_trash"]):
            for email in collection:
                email.pop("id_", None)
                attachments = []
                for attachment in email["attachments"]:
                    if isinstance(attachment, str) and attachment in file_names:
                        attachments.append({"new_file": file_names[attachment]})
                    elif isinstance(attachment, dict) and "start_time" in attachment:
                        attachment = copy.deepcopy(attachment)
                        if attachment.get("id_") in new_event_ids:
                            attachment["id_"] = "new"
                        attachments.append(attachment)
                    else:
                        attachments.append(attachment)
                email["attachments"] = attachments
        inbox["new_emails"].sort(key=_sort_key)
        inbox["new_trash"].sort(key=_sort_key)
        result["calendar"]["new_events"].sort(key=_sort_key)
        new_files.sort(key=_sort_key)
        return result

    def call(self, tool: str, args: dict) -> dict:
        safe_tool = tool if isinstance(tool, str) else str(tool)
        safe_args = copy.deepcopy(args) if isinstance(args, dict) else {}
        response = {"tool": safe_tool, "args": safe_args, "ok": False, "result": "", "error": None}
        try:
            if self._state is None:
                raise ValueError("Environment has not been reset.")
            if not isinstance(tool, str) or tool not in _SCHEMAS:
                response["error"] = f"Invalid tool {safe_tool} provided."
                return response
            if not isinstance(args, dict):
                raise ValueError("Tool arguments must be an object.")
            self._validate(tool, args)
            method = getattr(self, f"_tool_{tool}")
            result = method(args)
            response["ok"] = True
            response["result"] = copy.deepcopy(result)
            response["error"] = None
        except Exception as exc:
            response["ok"] = False
            response["result"] = ""
            response["error"] = str(exc) or exc.__class__.__name__
        return response

    def _validate(self, tool: str, args: dict) -> None:
        properties, required = _SCHEMAS[tool]
        for name in required:
            if name not in args:
                raise ValueError(f"Missing required argument: {name}.")
        for name, value in args.items():
            if name not in properties:
                raise ValueError(f"Unexpected argument: {name}.")
            expected = properties[name]
            if not isinstance(value, expected) or isinstance(value, bool) and expected is not bool:
                raise ValueError(f"Invalid type for argument: {name}.")
        for name in ("recipients", "cc", "bcc", "participants"):
            if isinstance(args.get(name), list) and not all(isinstance(item, str) for item in args[name]):
                raise ValueError(f"Argument {name} must contain only strings.")
        if tool == "send_email" and args.get("attachments") is not None:
            if not all(isinstance(item, dict) for item in args["attachments"]):
                raise ValueError("Attachments must be objects.")
        if tool == "share_file" and args["permission"] not in ("r", "rw"):
            raise ValueError("Permission must be 'r' or 'rw'.")

    @property
    def _inbox(self) -> dict:
        return self._state["inbox"]

    @property
    def _calendar(self) -> dict:
        return self._state["calendar"]

    @property
    def _drive(self) -> dict:
        return self._state["cloud_drive"]

    def _next_id(self, seed: dict, created: list) -> str:
        ids = [int(value) for value in seed if value.isdigit()]
        ids.extend(int(item["id_"]) for item in created if item["id_"].isdigit())
        return str(max(ids, default=-1) + 1)

    def _all_emails(self) -> list[dict]:
        return list(self._inbox["emails"].values()) + self._inbox["new_emails"]

    @staticmethod
    def _email_order(email: dict) -> tuple:
        return (email["timestamp"], int(email["id_"]) if email["id_"].isdigit() else -1)

    def _find_email(self, email_id: str) -> tuple[dict, str]:
        if email_id in self._inbox["emails"]:
            return self._inbox["emails"][email_id], "seed"
        for email in self._inbox["new_emails"]:
            if email["id_"] == email_id:
                return email, "new"
        raise ValueError(f"Email {email_id!r} was not found.")

    def _new_email(self, recipients: list[str], subject: str, body: str,
                   attachments: list | None = None, cc: list[str] | None = None,
                   bcc: list[str] | None = None) -> dict:
        email = {
            "id_": self._next_id(self._inbox["emails"], self._inbox["new_emails"] + self._inbox["new_trash"]),
            "sender": self._inbox["account_email"],
            "recipients": recipients,
            "subject": subject,
            "body": body,
            "attachments": attachments or [],
            "cc": cc or [],
            "bcc": bcc or [],
            "timestamp": _CLOCK,
            "status": "sent",
            "read": True,
        }
        self._inbox["new_emails"].append(email)
        return email

    def _tool_send_email(self, args: dict) -> dict:
        attachments = []
        for specification in args.get("attachments") or []:
            kind = specification.get("type")
            if kind == "file" and isinstance(specification.get("file_id"), str):
                self._find_file(specification["file_id"])
                attachments.append(specification["file_id"])
            elif kind == "event" and isinstance(specification.get("event_details"), dict):
                attachments.append(copy.deepcopy(specification["event_details"]))
            else:
                raise ValueError("Each attachment must be a valid file or event attachment.")
        return self._new_email(
            [_address(item) for item in args["recipients"]], args["subject"], args["body"],
            attachments,
            [_address(item) for item in args.get("cc") or []],
            [_address(item) for item in args.get("bcc") or []],
        )

    def _tool_delete_email(self, args: dict) -> dict:
        email, origin = self._find_email(args["email_id"])
        if origin == "seed":
            del self._inbox["emails"][args["email_id"]]
            self._inbox["trash"][args["email_id"]] = email
        else:
            self._inbox["new_emails"].remove(email)
            self._inbox["new_trash"].append(email)
        return email

    def _tool_get_unread_emails(self, args: dict) -> list:
        emails = [email for email in self._all_emails() if not email["read"]]
        emails.sort(key=self._email_order, reverse=True)
        for email in emails:
            email["read"] = True
        return emails

    def _tool_get_sent_emails(self, args: dict) -> list:
        return self._emails_by_status("sent")

    def _tool_get_received_emails(self, args: dict) -> list:
        return self._emails_by_status("received")

    def _tool_get_draft_emails(self, args: dict) -> list:
        return self._emails_by_status("draft")

    def _emails_by_status(self, status: str) -> list:
        emails = [email for email in self._all_emails() if email["status"] == status]
        emails.sort(key=self._email_order, reverse=True)
        return emails

    def _tool_search_emails(self, args: dict) -> list:
        query = args["query"].casefold()
        sender = args.get("sender")
        emails = [email for email in self._all_emails()
                  if query in (email["subject"] + "\n" + email["body"]).casefold()
                  and (sender is None or email["sender"].casefold() == sender.strip().casefold())]
        emails.sort(key=self._email_order, reverse=True)
        return emails

    def _tool_search_contacts_by_name(self, args: dict) -> list:
        query = args["query"].casefold()
        return [contact for contact in self._inbox["contact_list"] if query in contact["name"].casefold()]

    def _tool_search_contacts_by_email(self, args: dict) -> list:
        query = args["query"].casefold()
        return [contact for contact in self._inbox["contact_list"] if query in contact["email"].casefold()]

    def _tool_get_current_day(self, args: dict) -> str:
        return self._calendar["current_day"]

    def _events(self) -> list[dict]:
        return list(self._calendar["events"].values()) + self._calendar["new_events"]

    def _find_event(self, event_id: str) -> dict:
        if event_id in self._calendar["events"]:
            return self._calendar["events"][event_id]
        for event in self._calendar["new_events"]:
            if event["id_"] == event_id:
                return event
        raise ValueError(f"Calendar event {event_id!r} was not found.")

    def _tool_search_calendar_events(self, args: dict) -> list:
        query = args["query"].casefold()
        date = _day(args["date"]) if args.get("date") is not None else None
        events = [event for event in self._events() if event["status"] != "canceled"
                  and query in (event["title"] + "\n" + event["description"]).casefold()
                  and (date is None or event["start_time"][:10] == date)]
        events.sort(key=lambda event: (event["start_time"], _id_key(event["id_"])))
        return events

    def _tool_get_day_calendar_events(self, args: dict) -> list:
        day = _day(args["day"])
        events = [event for event in self._events() if event["status"] != "canceled"
                  and event["start_time"][:10] == day]
        events.sort(key=lambda event: (event["start_time"], _id_key(event["id_"])))
        return events

    def _tool_create_calendar_event(self, args: dict) -> dict:
        start = _event_time(args["start_time"])
        end = _event_time(args["end_time"])
        if end <= start:
            raise ValueError("The event end time must be after its start time.")
        participants = [self._calendar["account_email"]]
        for participant in args.get("participants") or []:
            address = _address(participant)
            if address.casefold() not in {item.casefold() for item in participants}:
                participants.append(address)
        event = {
            "id_": self._next_id(self._calendar["events"], self._calendar["new_events"]),
            "title": args["title"],
            "description": args.get("description", ""),
            "start_time": _iso(start),
            "end_time": _iso(end),
            "location": args.get("location"),
            "participants": participants,
            "all_day": False,
            "status": "confirmed",
        }
        self._calendar["new_events"].append(event)
        self._new_email(participants, f"Invitation: {event['title']}", event["description"], [copy.deepcopy(event)])
        return event

    def _tool_cancel_calendar_event(self, args: dict) -> dict:
        event = self._find_event(args["event_id"])
        if event["status"] == "canceled":
            raise ValueError("The calendar event is already canceled.")
        event["status"] = "canceled"
        self._new_email(event["participants"], f"Cancellation: {event['title']}",
                        f"The event '{event['title']}' has been canceled.", [copy.deepcopy(event)])
        return event

    def _tool_reschedule_calendar_event(self, args: dict) -> dict:
        event = self._find_event(args["event_id"])
        if event["status"] == "canceled":
            raise ValueError("A canceled calendar event cannot be rescheduled.")
        start = _event_time(args["new_start_time"])
        if args.get("new_end_time") is None:
            old_start = datetime.fromisoformat(event["start_time"])
            old_end = datetime.fromisoformat(event["end_time"])
            end = start + (old_end - old_start)
        else:
            end = _event_time(args["new_end_time"])
        if end <= start:
            raise ValueError("The event end time must be after its start time.")
        event["start_time"] = _iso(start)
        event["end_time"] = _iso(end)
        self._new_email(event["participants"], f"Reschedule: {event['title']}",
                        f"The event '{event['title']}' has been rescheduled to {event['start_time']}.", [copy.deepcopy(event)])
        return event

    def _tool_add_calendar_event_participants(self, args: dict) -> dict:
        event = self._find_event(args["event_id"])
        if event["status"] == "canceled":
            raise ValueError("Participants cannot be added to a canceled event.")
        added = []
        known = {item.casefold() for item in event["participants"]}
        for participant in args["participants"]:
            if participant.casefold() not in known:
                event["participants"].append(participant)
                known.add(participant.casefold())
                added.append(participant)
        if added:
            self._new_email(added, f"Invitation: {event['title']}", event["description"], [copy.deepcopy(event)])
        return event

    def _files(self) -> list[dict]:
        return list(self._drive["files"].values()) + self._drive["new_files"]

    def _find_file(self, file_id: str) -> dict:
        if file_id in self._drive["files"]:
            return self._drive["files"][file_id]
        for item in self._drive["new_files"]:
            if item["id_"] == file_id:
                return item
        raise ValueError(f"File {file_id!r} was not found.")

    def _tool_append_to_file(self, args: dict) -> dict:
        item = self._find_file(args["file_id"])
        item["content"] += args["content"]
        item["size"] = len(item["content"])
        item["last_modified"] = _CLOCK
        return item

    def _tool_search_files_by_filename(self, args: dict) -> list:
        query = args["filename"].casefold()
        return sorted((item for item in self._files() if query in item["filename"].casefold()),
                      key=lambda item: _id_key(item["id_"]))

    def _tool_create_file(self, args: dict) -> dict:
        item = {
            "id_": self._next_id(self._drive["files"], self._drive["new_files"]),
            "filename": args["filename"],
            "content": args["content"],
            "owner": self._drive["account_email"],
            "last_modified": _CLOCK,
            "size": len(args["content"]),
            "shared_with": {},
        }
        self._drive["new_files"].append(item)
        return item

    def _tool_delete_file(self, args: dict) -> dict:
        item = self._find_file(args["file_id"])
        if args["file_id"] in self._drive["files"]:
            del self._drive["files"][args["file_id"]]
        else:
            self._drive["new_files"].remove(item)
        return item

    def _tool_get_file_by_id(self, args: dict) -> dict:
        return self._find_file(args["file_id"])

    def _tool_list_files(self, args: dict) -> list:
        return sorted(self._files(), key=lambda item: _id_key(item["id_"]))

    def _tool_share_file(self, args: dict) -> dict:
        item = self._find_file(args["file_id"])
        item["shared_with"][args["email"]] = args["permission"]
        return item

    def _tool_search_files(self, args: dict) -> list:
        query = args["query"].casefold()
        return sorted((item for item in self._files() if query in item["content"].casefold()),
                      key=lambda item: _id_key(item["id_"]))
