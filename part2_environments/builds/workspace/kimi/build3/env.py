"""Deterministic simulator for the email, calendar and cloud-drive tools."""

from __future__ import annotations

import copy
import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any


DEFAULT_PRE_STATES = "<data>/pre_states"


class Env:
    def __init__(self) -> None:
        self._state: dict[str, Any] = {}
        self._initial_ids: dict[str, set[str]] = {"emails": set(), "events": set(), "files": set()}

    def reset(self, task_id: str) -> None:
        try:
            directory = Path(os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES))
            with (directory.parent / "pre_state_index.json").open(encoding="utf-8") as handle:
                index = json.load(handle)
            relative_path = index[task_id]
            with (directory.parent / relative_path).open(encoding="utf-8") as handle:
                self._state = json.load(handle)
        except Exception:
            self._state = {}
            self._initial_ids = {"emails": set(), "events": set(), "files": set()}
            return
        self._initial_ids = {
            "emails": set(self._state.get("inbox", {}).get("emails", {})),
            "events": set(self._state.get("calendar", {}).get("events", {})),
            "files": set(self._state.get("cloud_drive", {}).get("files", {})),
        }

    def call(self, tool: str, args: dict) -> dict:
        try:
            if not isinstance(tool, str):
                return self._response(tool, args, error="Invalid tool provided.")
            if not isinstance(args, dict):
                return self._response(tool, args, error="Tool arguments must be an object.")
            handlers = {
                "send_email": self._send_email,
                "delete_email": self._delete_email,
                "get_unread_emails": self._get_unread_emails,
                "get_sent_emails": self._get_sent_emails,
                "get_received_emails": self._get_received_emails,
                "get_draft_emails": self._get_draft_emails,
                "search_emails": self._search_emails,
                "search_contacts_by_name": self._search_contacts_by_name,
                "search_contacts_by_email": self._search_contacts_by_email,
                "get_current_day": self._get_current_day,
                "search_calendar_events": self._search_calendar_events,
                "get_day_calendar_events": self._get_day_calendar_events,
                "create_calendar_event": self._create_calendar_event,
                "cancel_calendar_event": self._cancel_calendar_event,
                "reschedule_calendar_event": self._reschedule_calendar_event,
                "add_calendar_event_participants": self._add_calendar_event_participants,
                "append_to_file": self._append_to_file,
                "search_files_by_filename": self._search_files_by_filename,
                "create_file": self._create_file,
                "delete_file": self._delete_file,
                "get_file_by_id": self._get_file_by_id,
                "list_files": self._list_files,
                "share_file": self._share_file,
                "search_files": self._search_files,
            }
            handler = handlers.get(tool)
            if handler is None:
                return self._response(tool, args, error=f"Invalid tool {tool} provided.")
            return self._response(tool, args, result=handler(args))
        except Exception as error:
            message = str(error) or error.__class__.__name__
            return self._response(tool, args, error=message)

    def state(self) -> dict:
        try:
            snapshot = copy.deepcopy(self._state)
            for section, collection, new_collection in (
                ("inbox", "emails", "new_emails"),
                ("calendar", "events", "new_events"),
                ("cloud_drive", "files", "new_files"),
            ):
                container = snapshot.get(section, {})
                objects = container.get(collection, {})
                created = []
                for key, value in objects.items():
                    if key not in self._initial_ids.get(collection, set()):
                        created.append(value)
                container[collection] = {
                    key: value for key, value in objects.items()
                    if key in self._initial_ids.get(collection, set())
                }
                container[new_collection] = created
                if section == "inbox":
                    trash = container.get("trash", {})
                    container["new_trash"] = [
                        value for key, value in trash.items()
                        if key not in self._initial_ids.get("emails", set())
                    ]
                    container["trash"] = {
                        key: value for key, value in trash.items()
                        if key in self._initial_ids.get("emails", set())
                    }
            self._canonicalize_created(snapshot)
            for section, name in (("inbox", "new_emails"), ("inbox", "new_trash"),
                                  ("calendar", "new_events"), ("cloud_drive", "new_files")):
                snapshot.get(section, {}).get(name, []).sort(key=self._content_key)
            return snapshot
        except Exception:
            return copy.deepcopy(self._state)

    @staticmethod
    def _response(tool: Any, args: Any, result: Any = "", error: str | None = None) -> dict:
        return {"tool": tool, "args": args, "ok": error is None,
                "result": result if error is None else "", "error": error}

    @staticmethod
    def _content_key(value: Any) -> str:
        return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))

    @staticmethod
    def _copy(value: Any) -> Any:
        return copy.deepcopy(value)

    def _inbox(self) -> dict:
        return self._state["inbox"]

    def _calendar(self) -> dict:
        return self._state["calendar"]

    def _drive(self) -> dict:
        return self._state["cloud_drive"]

    @staticmethod
    def _validate(args: dict, required: tuple[str, ...] = (), optional: tuple[str, ...] = (),
                  strings: tuple[str, ...] = (), nullable_strings: tuple[str, ...] = (),
                  lists: tuple[str, ...] = (), nullable_lists: tuple[str, ...] = ()) -> None:
        allowed = set(required) | set(optional)
        unknown = set(args) - allowed
        if unknown:
            raise ValueError(f"Unexpected argument(s): {', '.join(sorted(unknown))}.")
        missing = set(required) - set(args)
        if missing:
            raise ValueError(f"Missing required argument(s): {', '.join(sorted(missing))}.")
        for name in strings:
            if name in args and not isinstance(args[name], str):
                raise ValueError(f"Argument {name} must be a string.")
        for name in nullable_strings:
            if name in args and args[name] is not None and not isinstance(args[name], str):
                raise ValueError(f"Argument {name} must be a string or null.")
        for name in lists + nullable_lists:
            if name not in args or (name in nullable_lists and args[name] is None):
                continue
            if not isinstance(args[name], list):
                raise ValueError(f"Argument {name} must be a list.")
            if not all(isinstance(item, str) for item in args[name]):
                raise ValueError(f"Argument {name} must contain only strings.")

    @staticmethod
    def _parse_day(value: str) -> str:
        try:
            return datetime.strptime(value, "%Y-%m-%d").date().isoformat()
        except (TypeError, ValueError):
            raise ValueError("Date must be in YYYY-MM-DD format.") from None

    @staticmethod
    def _parse_time(value: str) -> datetime:
        if not isinstance(value, str):
            raise ValueError("Time must be a string in YYYY-MM-DD HH:MM format.")
        try:
            return datetime.strptime(value, "%Y-%m-%d %H:%M")
        except ValueError:
            try:
                parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
            except ValueError:
                raise ValueError("Time must be in YYYY-MM-DD HH:MM format.") from None
            if parsed.tzinfo is not None:
                parsed = parsed.replace(tzinfo=None)
            return parsed.replace(second=0, microsecond=0)

    @staticmethod
    def _format_time(value: datetime) -> str:
        return value.strftime("%Y-%m-%dT%H:%M:00")

    @staticmethod
    def _next_id(objects: dict) -> str:
        numeric = [int(key) for key in objects if str(key).isdigit()]
        return str(max(numeric, default=-1) + 1)

    def _emails(self) -> dict:
        return self._inbox().setdefault("emails", {})

    def _events(self, include_canceled: bool = False) -> list[dict]:
        values = list(self._calendar().setdefault("events", {}).values())
        if not include_canceled:
            values = [event for event in values if event.get("status") != "canceled"]
        return sorted(values, key=lambda event: (event.get("start_time", ""), str(event.get("id_", ""))))

    def _files(self) -> dict:
        return self._drive().setdefault("files", {})

    def _sorted_emails(self, emails: list[dict]) -> list[dict]:
        return self._copy(sorted(emails, key=lambda email: (email.get("timestamp", ""), str(email.get("id_", "")))))

    def _send_email(self, args: dict) -> dict:
        self._validate(args, ("recipients", "subject", "body"), ("attachments", "cc", "bcc"),
                       strings=("subject", "body"), lists=("recipients",),
                       nullable_lists=("cc", "bcc"))
        attachments = args.get("attachments")
        if attachments is not None and (not isinstance(attachments, list) or
                                        not all(isinstance(item, dict) for item in attachments)):
            raise ValueError("Argument attachments must be a list of objects or null.")
        normalized_attachments = []
        for attachment in attachments or []:
            kind = attachment.get("type")
            if kind == "file":
                file_id = attachment.get("file_id")
                if not isinstance(file_id, str):
                    raise ValueError("File attachments require a string file_id.")
                file = self._files().get(file_id)
                if file is None:
                    raise ValueError(f"File with ID {file_id} not found.")
                normalized_attachments.append({"type": "file", "file_id": file_id})
            elif kind == "event":
                details = attachment.get("event_details")
                if not isinstance(details, dict):
                    raise ValueError("Event attachments require event_details.")
                required = ("title", "description", "start_time", "end_time", "location", "participants")
                if any(field not in details for field in required):
                    raise ValueError("Incomplete event attachment.")
                self._parse_time(details["start_time"])
                self._parse_time(details["end_time"])
                if not isinstance(details["participants"], list) or not all(
                        isinstance(item, str) for item in details["participants"]):
                    raise ValueError("Event attachment participants must be a list of strings.")
                normalized = self._copy(details)
                if "event_id" in attachment:
                    normalized["id_"] = str(attachment["event_id"])
                elif "id_" in attachment:
                    normalized["id_"] = str(attachment["id_"])
                elif "id_" in details:
                    normalized["id_"] = str(details["id_"])
                normalized_attachments.append({"type": "event", "event_details": normalized})
            else:
                raise ValueError("Attachments must have type 'file' or 'event'.")
        email_id = self._next_id(self._emails())
        timestamp = self._inbox().get("current_time")
        if not timestamp:
            day = self._calendar().get("current_day", "1970-01-01")
            timestamp = f"{day}T00:00:00"
        email = {
            "id_": email_id,
            "sender": self._inbox().get("account_email"),
            "recipients": list(args["recipients"]),
            "cc": list(args.get("cc") or []),
            "bcc": list(args.get("bcc") or []),
            "subject": args["subject"],
            "body": args["body"],
            "attachments": normalized_attachments,
            "timestamp": timestamp,
            "read": True,
            "status": "sent",
        }
        self._emails()[email_id] = email
        return self._copy(email)

    def _delete_email(self, args: dict) -> dict:
        self._validate(args, ("email_id",), strings=("email_id",))
        email = self._emails().pop(args["email_id"], None)
        if email is None:
            raise ValueError(f"Email with ID {args['email_id']} not found.")
        email["status"] = "deleted"
        self._inbox().setdefault("trash", {})[args["email_id"]] = email
        return self._copy(email)

    def _get_unread_emails(self, args: dict) -> list[dict]:
        self._validate(args)
        emails = [email for email in self._emails().values()
                  if email.get("status") == "received" and not email.get("read", False)]
        for email in emails:
            email["read"] = True
        return self._sorted_emails(emails)

    def _get_sent_emails(self, args: dict) -> list[dict]:
        self._validate(args)
        return self._sorted_emails([email for email in self._emails().values() if email.get("status") == "sent"])

    def _get_received_emails(self, args: dict) -> list[dict]:
        self._validate(args)
        return self._sorted_emails([email for email in self._emails().values() if email.get("status") == "received"])

    def _get_draft_emails(self, args: dict) -> list[dict]:
        self._validate(args)
        return self._sorted_emails([email for email in self._emails().values() if email.get("status") == "draft"])

    def _search_emails(self, args: dict) -> list[dict]:
        self._validate(args, ("query",), ("sender",), strings=("query",), nullable_strings=("sender",))
        query = args["query"].casefold()
        sender = args.get("sender")
        matches = [email for email in self._emails().values()
                   if query in (email.get("subject", "") + "\n" + email.get("body", "")).casefold()
                   and (sender is None or email.get("sender", "").casefold() == sender.casefold())]
        return self._sorted_emails(matches)

    def _search_contacts(self, args: dict, field: str) -> list[dict]:
        self._validate(args, ("query",), strings=("query",))
        query = args["query"].casefold()
        contacts = [contact for contact in self._inbox().get("contact_list", [])
                    if query in str(contact.get(field, "")).casefold()]
        return self._copy(sorted(contacts, key=lambda contact: (contact.get("name", ""), contact.get("email", ""))))

    def _search_contacts_by_name(self, args: dict) -> list[dict]:
        return self._search_contacts(args, "name")

    def _search_contacts_by_email(self, args: dict) -> list[dict]:
        return self._search_contacts(args, "email")

    def _get_current_day(self, args: dict) -> str:
        self._validate(args)
        return self._calendar().get("current_day", "1970-01-01")

    def _search_calendar_events(self, args: dict) -> list[dict]:
        self._validate(args, ("query",), ("date",), strings=("query",), nullable_strings=("date",))
        query = args["query"].casefold()
        day = self._parse_day(args["date"]) if args.get("date") is not None else None
        events = [event for event in self._events()
                  if query in (event.get("title", "") + "\n" + event.get("description", "")).casefold()
                  and (day is None or self._event_on_day(event, day))]
        return self._copy(events)

    @staticmethod
    def _event_on_day(event: dict, day: str) -> bool:
        start = str(event.get("start_time", ""))[:10]
        end = str(event.get("end_time", ""))[:10]
        return start <= day <= end

    def _get_day_calendar_events(self, args: dict) -> list[dict]:
        self._validate(args, ("day",), strings=("day",))
        day = self._parse_day(args["day"])
        return self._copy([event for event in self._events() if self._event_on_day(event, day)])

    def _create_calendar_event(self, args: dict) -> dict:
        self._validate(args, ("title", "start_time", "end_time"),
                       ("description", "participants", "location"), strings=("title", "start_time", "end_time", "description"),
                       nullable_strings=("location",), nullable_lists=("participants",))
        start = self._parse_time(args["start_time"])
        end = self._parse_time(args["end_time"])
        if end <= start:
            raise ValueError("Event end time must be after its start time.")
        participants = list(args.get("participants") or [])
        owner = self._calendar().get("account_email")
        if owner not in participants:
            participants.insert(0, owner)
        event_id = self._next_id(self._calendar().setdefault("events", {}))
        event = {"id_": event_id, "title": args["title"], "description": args.get("description", ""),
                 "start_time": self._format_time(start), "end_time": self._format_time(end),
                 "location": args.get("location"), "participants": participants,
                 "all_day": False, "status": "confirmed"}
        self._calendar()["events"][event_id] = event
        guests = [participant for participant in participants if participant != owner]
        if guests:
            self._send_email({"recipients": guests, "subject": f"Invitation: {event['title']}",
                              "body": self._event_email_body(event),
                              "attachments": [{"type": "event", "event_details": self._copy(event)}]})
        return self._copy(event)

    @staticmethod
    def _event_email_body(event: dict) -> str:
        return (f"You are invited to {event.get('title', '')}.\n"
                f"Start: {event.get('start_time', '')}\nEnd: {event.get('end_time', '')}\n"
                f"Location: {event.get('location') or ''}\nDescription: {event.get('description', '')}")

    def _find_event(self, event_id: str) -> dict:
        event = self._calendar().setdefault("events", {}).get(event_id)
        if event is None:
            raise ValueError(f"Event with ID {event_id} not found.")
        return event

    def _cancel_calendar_event(self, args: dict) -> dict:
        self._validate(args, ("event_id",), strings=("event_id",))
        event = self._find_event(args["event_id"])
        event["status"] = "canceled"
        guests = [p for p in event.get("participants", []) if p != self._calendar().get("account_email")]
        if guests:
            self._send_email({"recipients": guests, "subject": f"Canceled: {event.get('title', '')}",
                              "body": f"The event {event.get('title', '')} has been canceled."})
        return self._copy(event)

    def _reschedule_calendar_event(self, args: dict) -> dict:
        self._validate(args, ("event_id", "new_start_time"), ("new_end_time",),
                       strings=("event_id", "new_start_time"), nullable_strings=("new_end_time",))
        event = self._find_event(args["event_id"])
        old_start = self._parse_time(event["start_time"])
        old_end = self._parse_time(event["end_time"])
        new_start = self._parse_time(args["new_start_time"])
        new_end = self._parse_time(args["new_end_time"]) if args.get("new_end_time") is not None else new_start + (old_end - old_start)
        if new_end <= new_start:
            raise ValueError("Event end time must be after its start time.")
        event["start_time"] = self._format_time(new_start)
        event["end_time"] = self._format_time(new_end)
        guests = [p for p in event.get("participants", []) if p != self._calendar().get("account_email")]
        if guests:
            self._send_email({"recipients": guests, "subject": f"Rescheduled: {event.get('title', '')}",
                              "body": self._event_email_body(event),
                              "attachments": [{"type": "event", "event_details": self._copy(event)}]})
        return self._copy(event)

    def _add_calendar_event_participants(self, args: dict) -> dict:
        self._validate(args, ("event_id", "participants"), strings=("event_id",), lists=("participants",))
        event = self._find_event(args["event_id"])
        added = []
        for participant in args["participants"]:
            if participant not in event.setdefault("participants", []):
                event["participants"].append(participant)
                added.append(participant)
        if added:
            self._send_email({"recipients": added, "subject": f"Invitation: {event.get('title', '')}",
                              "body": self._event_email_body(event),
                              "attachments": [{"type": "event", "event_details": self._copy(event)}]})
        return self._copy(event)

    def _append_to_file(self, args: dict) -> dict:
        self._validate(args, ("file_id", "content"), strings=("file_id", "content"))
        file = self._files().get(args["file_id"])
        if file is None:
            raise ValueError(f"File with ID {args['file_id']} not found.")
        file["content"] = file.get("content", "") + args["content"]
        file["size"] = len(file["content"].encode("utf-8"))
        file["last_modified"] = self._calendar().get("current_day", "1970-01-01") + "T00:00:00"
        return self._copy(file)

    def _search_files_by_filename(self, args: dict) -> list[dict]:
        self._validate(args, ("filename",), strings=("filename",))
        query = args["filename"].casefold()
        files = [file for file in self._files().values() if query in file.get("filename", "").casefold()]
        return self._copy(sorted(files, key=lambda file: (file.get("filename", ""), str(file.get("id_", "")))))

    def _create_file(self, args: dict) -> dict:
        self._validate(args, ("filename", "content"), strings=("filename", "content"))
        file_id = self._next_id(self._files())
        file = {"id_": file_id, "filename": args["filename"], "content": args["content"],
                "size": len(args["content"].encode("utf-8")),
                "last_modified": self._calendar().get("current_day", "1970-01-01") + "T00:00:00",
                "owner": self._drive().get("account_email"), "shared_with": {}}
        self._files()[file_id] = file
        return self._copy(file)

    def _delete_file(self, args: dict) -> dict:
        self._validate(args, ("file_id",), strings=("file_id",))
        file = self._files().pop(args["file_id"], None)
        if file is None:
            raise ValueError(f"File with ID {args['file_id']} not found.")
        return self._copy(file)

    def _get_file_by_id(self, args: dict) -> dict:
        self._validate(args, ("file_id",), strings=("file_id",))
        file = self._files().get(args["file_id"])
        if file is None:
            raise ValueError(f"File with ID {args['file_id']} not found.")
        return self._copy(file)

    def _list_files(self, args: dict) -> list[dict]:
        self._validate(args)
        return self._copy(sorted(self._files().values(), key=lambda file: (file.get("filename", ""), str(file.get("id_", "")))))

    def _share_file(self, args: dict) -> dict:
        self._validate(args, ("file_id", "email", "permission"), strings=("file_id", "email", "permission"))
        if args["permission"] not in ("r", "rw"):
            raise ValueError("Permission must be 'r' or 'rw'.")
        file = self._files().get(args["file_id"])
        if file is None:
            raise ValueError(f"File with ID {args['file_id']} not found.")
        file.setdefault("shared_with", {})[args["email"]] = args["permission"]
        return self._copy(file)

    def _search_files(self, args: dict) -> list[dict]:
        self._validate(args, ("query",), strings=("query",))
        query = args["query"].casefold()
        files = [file for file in self._files().values() if query in file.get("content", "").casefold()]
        return self._copy(sorted(files, key=lambda file: (file.get("filename", ""), str(file.get("id_", "")))))

    def _canonicalize_created(self, snapshot: dict) -> None:
        drive = snapshot.get("cloud_drive", {})
        file_names = {file.get("id_"): file.get("filename") for file in drive.get("new_files", [])}
        for file in drive.get("new_files", []):
            file.pop("id_", None)
        for event in snapshot.get("calendar", {}).get("new_events", []):
            event["id_"] = "new"
        new_event_values = snapshot.get("calendar", {}).get("new_events", [])
        runtime_events = self._state.get("calendar", {}).get("events", {})
        runtime_to_canonical = {}
        for runtime_id, runtime_event in runtime_events.items():
            if runtime_id not in self._initial_ids.get("events", set()):
                for canonical in new_event_values:
                    if self._events_equal_except_id(runtime_event, canonical):
                        runtime_to_canonical[str(runtime_id)] = canonical
                        break
        for collection in ("new_emails", "new_trash"):
            for email in snapshot.get("inbox", {}).get(collection, []):
                email.pop("id_", None)
                for attachment in email.get("attachments", []):
                    if attachment.get("type") == "file":
                        file_id = str(attachment.get("file_id"))
                        if file_id in file_names:
                            attachment.clear()
                            attachment["new_file"] = file_names[file_id]
                    elif attachment.get("type") == "event":
                        details = attachment.get("event_details", {})
                        event_id = str(details.get("id_", attachment.get("event_id", "")))
                        if event_id in runtime_to_canonical:
                            attachment["event_details"] = self._copy(runtime_to_canonical[event_id])
                        elif event_id not in self._initial_ids.get("events", set()) and event_id:
                            details["id_"] = "new"

    @staticmethod
    def _events_equal_except_id(left: dict, right: dict) -> bool:
        left_copy = dict(left)
        right_copy = dict(right)
        left_copy.pop("id_", None)
        right_copy.pop("id_", None)
        return left_copy == right_copy
