"""Deterministic, standard-library simulator for the office workspace tools."""

from __future__ import annotations

import copy
import json
import os
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Callable


DEFAULT_PRE_STATES = (
    "<data>/pre_states"
)


def _empty_state() -> dict[str, Any]:
    return {
        "inbox": {
            "account_email": "",
            "contact_list": [],
            "emails": {},
            "trash": {},
            "new_emails": [],
            "new_trash": [],
        },
        "calendar": {
            "account_email": "",
            "current_day": "1970-01-01",
            "events": {},
            "new_events": [],
        },
        "cloud_drive": {
            "account_email": "",
            "files": {},
            "new_files": [],
        },
    }


def _sort_key(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _id_key(value: str) -> tuple[int, int | str]:
    return (0, int(value)) if value.isdigit() else (1, value)


class Env:
    def __init__(self) -> None:
        self._data = _empty_state()
        self._new_emails: list[dict[str, Any]] = []
        self._new_trash: list[dict[str, Any]] = []
        self._new_events: list[dict[str, Any]] = []
        self._new_files: list[dict[str, Any]] = []
        self._next_email_id = 0
        self._next_event_id = 0
        self._next_file_id = 0

    def reset(self, task_id: str) -> None:
        """Load a clean pre-state; no object is shared between resets."""
        root = Path(os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES))
        index_path = root.parent / "pre_state_index.json"
        try:
            with index_path.open("r", encoding="utf-8") as handle:
                index = json.load(handle)
            relative = index[task_id]
            relative_path = Path(relative)
            if relative_path.parts and relative_path.parts[0] == root.name:
                relative_path = Path(*relative_path.parts[1:])
            candidate = (root / relative_path).resolve()
            # An index may use the documented "pre_states/name.json" form or
            # simply "name.json". Do not permit paths outside the state root.
            if root.resolve() not in candidate.parents:
                if relative_path.name != str(relative_path):
                    candidate = (root / relative_path.name).resolve()
            if root.resolve() not in candidate.parents:
                raise ValueError("Pre-state path escapes the pre-state directory")
            with candidate.open("r", encoding="utf-8") as handle:
                loaded = json.load(handle)
        except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
            raise ValueError(f"Unable to load pre-state for task {task_id!r}: {exc}") from exc

        self._data = copy.deepcopy(loaded)
        for section, key in (
            ("inbox", "new_emails"),
            ("inbox", "new_trash"),
            ("calendar", "new_events"),
            ("cloud_drive", "new_files"),
        ):
            self._data[section].setdefault(key, [])
        self._data["inbox"].setdefault("trash", {})

        self._next_email_id = self._next_id(self._data["inbox"]["emails"])
        self._next_event_id = self._next_id(self._data["calendar"]["events"])
        self._next_file_id = self._next_id(self._data["cloud_drive"]["files"])

        self._new_emails = self._data["inbox"].pop("new_emails")
        self._new_trash = self._data["inbox"].pop("new_trash")
        self._new_events = self._data["calendar"].pop("new_events")
        self._new_files = self._data["cloud_drive"].pop("new_files")
        # Canonical pre-states normally have empty new-object lists. Assign
        # runtime ids if a valid custom pre-state already contains new objects.
        for email in self._new_emails + self._new_trash:
            email["id_"] = str(self._next_email_id)
            self._next_email_id += 1
        for event in self._new_events:
            event["id_"] = str(self._next_event_id)
            self._next_event_id += 1
        for file_ in self._new_files:
            file_["id_"] = str(self._next_file_id)
            self._next_file_id += 1

    @staticmethod
    def _next_id(objects: dict[str, Any]) -> int:
        numeric = [int(key) for key in objects if str(key).isdigit()]
        return max(numeric, default=-1) + 1

    def state(self) -> dict[str, Any]:
        result = copy.deepcopy(self._data)
        new_file_ids = {file_["id_"]: file_["filename"] for file_ in self._new_files}
        new_event_ids = {event["id_"] for event in self._new_events}

        def email_snapshot(email: dict[str, Any]) -> dict[str, Any]:
            item = copy.deepcopy(email)
            item.pop("id_", None)
            for attachment in item.get("attachments", []):
                if attachment.get("type") == "file":
                    file_id = str(attachment.get("file_id", ""))
                    if file_id in new_file_ids:
                        attachment["file_id"] = {"new_file": new_file_ids[file_id]}
                elif attachment.get("type") == "event":
                    details = attachment.get("event_details")
                    if isinstance(details, dict) and str(details.get("id_", "")) in new_event_ids:
                        details["id_"] = "new"
            return item

        result["inbox"]["new_emails"] = sorted(
            (email_snapshot(email) for email in self._new_emails), key=_sort_key
        )
        result["inbox"]["new_trash"] = sorted(
            (email_snapshot(email) for email in self._new_trash), key=_sort_key
        )
        events = []
        for event in self._new_events:
            item = copy.deepcopy(event)
            item["id_"] = "new"
            events.append(item)
        result["calendar"]["new_events"] = sorted(events, key=_sort_key)
        files = []
        for file_ in self._new_files:
            item = copy.deepcopy(file_)
            item.pop("id_", None)
            files.append(item)
        result["cloud_drive"]["new_files"] = sorted(files, key=_sort_key)
        return result

    def call(self, tool: str, args: dict) -> dict:
        saved_args = copy.deepcopy(args) if isinstance(args, dict) else args
        response = {"tool": tool, "args": saved_args, "ok": False, "result": "", "error": None}
        try:
            handlers: dict[str, Callable[[dict[str, Any]], Any]] = {
                "send_email": self._send_email,
                "delete_email": self._delete_email,
                "get_unread_emails": self._get_unread_emails,
                "get_sent_emails": lambda a: self._get_by_status("sent"),
                "get_received_emails": lambda a: self._get_by_status("received"),
                "get_draft_emails": lambda a: self._get_by_status("draft"),
                "search_emails": self._search_emails,
                "search_contacts_by_name": self._search_contacts_by_name,
                "search_contacts_by_email": self._search_contacts_by_email,
                "get_current_day": lambda a: self._data["calendar"]["current_day"],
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
                "list_files": lambda a: self._all_files(),
                "share_file": self._share_file,
                "search_files": self._search_files,
            }
            if not isinstance(tool, str) or tool not in handlers:
                raise ValueError(f"Invalid tool {tool} provided.")
            if not isinstance(args, dict):
                raise TypeError("Tool arguments must be an object.")
            result = handlers[tool](args)
            json.dumps(result, ensure_ascii=False, allow_nan=False)
            response["ok"] = True
            response["result"] = copy.deepcopy(result)
            response["error"] = None
        except Exception as exc:
            # Tool errors are part of the environment interface. In particular,
            # malformed ids, dates and attachments must not terminate an episode.
            response["ok"] = False
            response["result"] = ""
            response["error"] = str(exc) or exc.__class__.__name__
        return response

    @staticmethod
    def _schema(
        args: dict[str, Any],
        required: dict[str, type | tuple[type, ...]],
        optional: dict[str, type | tuple[type, ...] | None] | None = None,
    ) -> None:
        optional = optional or {}
        for name, expected in required.items():
            if name not in args:
                raise ValueError(f"Missing required argument: {name}")
            value = args[name]
            if expected is str and not isinstance(value, str):
                raise TypeError(f"Argument {name} must be a string.")
            if expected is list and (not isinstance(value, list) or not all(isinstance(v, str) for v in value)):
                raise TypeError(f"Argument {name} must be an array of strings.")
        for name, expected in optional.items():
            if name not in args or args[name] is None:
                continue
            value = args[name]
            if expected is str and not isinstance(value, str):
                raise TypeError(f"Argument {name} must be a string or null.")
            if expected is list and (not isinstance(value, list) or not all(isinstance(v, str) for v in value)):
                raise TypeError(f"Argument {name} must be an array of strings or null.")
            if expected is tuple and not isinstance(value, list):
                raise TypeError(f"Argument {name} must be an array or null.")

    @staticmethod
    def _date(value: str) -> str:
        try:
            parsed = datetime.strptime(value, "%Y-%m-%d").date()
            if parsed.isoformat() != value:
                raise ValueError
            return parsed.isoformat()
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Invalid date {value!r}; expected YYYY-MM-DD.") from exc

    @staticmethod
    def _time(value: str) -> datetime:
        if not isinstance(value, str):
            raise TypeError("Date-time values must be strings.")
        try:
            parsed = datetime.strptime(value, "%Y-%m-%d %H:%M")
        except ValueError as exc:
            raise ValueError(f"Invalid date-time {value!r}; expected YYYY-MM-DD HH:MM.") from exc
        if parsed.strftime("%Y-%m-%d %H:%M") != value:
            raise ValueError(f"Invalid date-time {value!r}; expected zero-padded YYYY-MM-DD HH:MM.")
        return parsed

    @staticmethod
    def _iso(value: datetime) -> str:
        return value.isoformat(timespec="seconds")

    @staticmethod
    def _copy(value: Any) -> Any:
        return copy.deepcopy(value)

    def _email_values(self) -> list[dict[str, Any]]:
        return list(self._data["inbox"]["emails"].values()) + self._new_emails

    def _find_email(self, email_id: str) -> tuple[dict[str, Any], bool]:
        original = self._data["inbox"]["emails"].get(email_id)
        if original is not None:
            return original, False
        for email in self._new_emails:
            if email["id_"] == email_id:
                return email, True
        raise KeyError(f"Email {email_id!r} does not exist in the inbox.")

    def _sorted_emails(self, emails: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return self._copy(sorted(emails, key=lambda e: (e.get("timestamp", ""), _id_key(str(e["id_"])))))

    def _send_email(self, args: dict[str, Any]) -> dict[str, Any]:
        self._schema(
            args,
            {"recipients": list, "subject": str, "body": str},
            {"attachments": tuple, "cc": list, "bcc": list},
        )
        attachments = copy.deepcopy(args.get("attachments") or [])
        if not all(isinstance(attachment, dict) for attachment in attachments):
            raise TypeError("Each attachment must be an object.")
        for attachment in attachments:
            kind = attachment.get("type")
            if kind == "file":
                file_id = attachment.get("file_id")
                if not isinstance(file_id, str):
                    raise ValueError("A file attachment requires a string file_id.")
                self._find_file(file_id)
            elif kind == "event":
                details = attachment.get("event_details")
                if not isinstance(details, dict):
                    raise ValueError("An event attachment requires event_details.")
                for field in ("title", "description", "start_time", "end_time", "location", "participants"):
                    if field not in details:
                        raise ValueError(f"Event attachment is missing {field}.")
            else:
                raise ValueError("Attachment type must be 'file' or 'event'.")
        email = {
            "id_": str(self._next_email_id),
            "sender": self._data["inbox"]["account_email"],
            "recipients": list(args["recipients"]),
            "subject": args["subject"],
            "body": args["body"],
            "attachments": attachments,
            "cc": list(args.get("cc") or []),
            "bcc": list(args.get("bcc") or []),
            "timestamp": self._data["calendar"]["current_day"] + "T00:00:00",
            "read": True,
            "status": "sent",
        }
        self._next_email_id += 1
        self._new_emails.append(email)
        return self._copy(email)

    def _delete_email(self, args: dict[str, Any]) -> dict[str, Any]:
        self._schema(args, {"email_id": str})
        email, is_new = self._find_email(args["email_id"])
        deleted = self._copy(email)
        if is_new:
            self._new_emails.remove(email)
            self._new_trash.append(email)
        else:
            self._data["inbox"]["emails"].pop(args["email_id"])
            self._data["inbox"]["trash"][args["email_id"]] = email
        return deleted

    def _get_unread_emails(self, args: dict[str, Any]) -> list[dict[str, Any]]:
        unread = [email for email in self._email_values() if email.get("status") == "received" and not email.get("read", False)]
        for email in unread:
            email["read"] = True
        return self._sorted_emails(unread)

    def _get_by_status(self, status: str) -> list[dict[str, Any]]:
        return self._sorted_emails([e for e in self._email_values() if e.get("status") == status])

    def _search_emails(self, args: dict[str, Any]) -> list[dict[str, Any]]:
        self._schema(args, {"query": str}, {"sender": str})
        query = args["query"].casefold()
        sender = args.get("sender")
        matches = []
        for email in self._email_values():
            if sender is not None and email.get("sender", "").casefold() != sender.casefold():
                continue
            haystack = (email.get("subject", "") + "\n" + email.get("body", "")).casefold()
            if query in haystack:
                matches.append(email)
        return self._sorted_emails(matches)

    def _search_contacts(self, query: str, field: str) -> list[dict[str, Any]]:
        folded = query.casefold()
        return self._copy([c for c in self._data["inbox"]["contact_list"] if folded in c.get(field, "").casefold()])

    def _search_contacts_by_name(self, args: dict[str, Any]) -> list[dict[str, Any]]:
        self._schema(args, {"query": str})
        return self._search_contacts(args["query"], "name")

    def _search_contacts_by_email(self, args: dict[str, Any]) -> list[dict[str, Any]]:
        self._schema(args, {"query": str})
        return self._search_contacts(args["query"], "email")

    def _event_values(self, include_canceled: bool = False) -> list[dict[str, Any]]:
        events = list(self._data["calendar"]["events"].values()) + self._new_events
        if not include_canceled:
            events = [event for event in events if event.get("status") != "canceled"]
        return events

    def _sorted_events(self, events: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return self._copy(sorted(events, key=lambda e: (e.get("start_time", ""), _id_key(str(e["id_"])))))

    @staticmethod
    def _on_day(event: dict[str, Any], day: str) -> bool:
        return event.get("start_time", "")[:10] <= day <= event.get("end_time", "")[:10]

    def _search_calendar_events(self, args: dict[str, Any]) -> list[dict[str, Any]]:
        self._schema(args, {"query": str}, {"date": str})
        query = args["query"].casefold()
        day = self._date(args["date"]) if args.get("date") is not None else None
        events = []
        for event in self._event_values():
            if day is not None and not self._on_day(event, day):
                continue
            haystack = (event.get("title", "") + "\n" + event.get("description", "")).casefold()
            if query in haystack:
                events.append(event)
        return self._sorted_events(events)

    def _get_day_calendar_events(self, args: dict[str, Any]) -> list[dict[str, Any]]:
        self._schema(args, {"day": str})
        day = self._date(args["day"])
        return self._sorted_events([e for e in self._event_values() if self._on_day(e, day)])

    def _find_event(self, event_id: str) -> dict[str, Any]:
        event = self._data["calendar"]["events"].get(event_id)
        if event is not None:
            return event
        for event in self._new_events:
            if event["id_"] == event_id:
                return event
        raise KeyError(f"Calendar event {event_id!r} does not exist.")

    def _notification(self, event: dict[str, Any], recipients: list[str], subject: str, body: str) -> None:
        owner = self._data["calendar"]["account_email"]
        recipients = [address for address in recipients if address != owner]
        if not recipients:
            return
        self._send_email(
            {
                "recipients": recipients,
                "subject": subject,
                "body": body,
                "attachments": [{"type": "event", "event_details": self._copy(event)}],
            }
        )

    def _create_calendar_event(self, args: dict[str, Any]) -> dict[str, Any]:
        self._schema(
            args,
            {"title": str, "start_time": str, "end_time": str},
            {"description": str, "participants": list, "location": str},
        )
        if "description" in args and not isinstance(args["description"], str):
            raise TypeError("Argument description must be a string.")
        start = self._time(args["start_time"])
        end = self._time(args["end_time"])
        if end <= start:
            raise ValueError("The event end time must be after its start time.")
        owner = self._data["calendar"]["account_email"]
        participants = [owner]
        for address in args.get("participants") or []:
            if address not in participants:
                participants.append(address)
        event = {
            "id_": str(self._next_event_id),
            "title": args["title"],
            "description": args.get("description", ""),
            "start_time": self._iso(start),
            "end_time": self._iso(end),
            "location": args.get("location"),
            "participants": participants,
            "all_day": False,
            "status": "confirmed",
        }
        self._next_event_id += 1
        self._new_events.append(event)
        self._notification(
            event,
            participants,
            f"Invitation: {event['title']}",
            f"You are invited to {event['title']} from {event['start_time']} to {event['end_time']}.",
        )
        return self._copy(event)

    def _cancel_calendar_event(self, args: dict[str, Any]) -> dict[str, Any]:
        self._schema(args, {"event_id": str})
        event = self._find_event(args["event_id"])
        event["status"] = "canceled"
        self._notification(
            event,
            event.get("participants", []),
            f"Canceled: {event['title']}",
            f"The event {event['title']} has been canceled.",
        )
        return self._copy(event)

    def _reschedule_calendar_event(self, args: dict[str, Any]) -> dict[str, Any]:
        self._schema(args, {"event_id": str, "new_start_time": str}, {"new_end_time": str})
        event = self._find_event(args["event_id"])
        start = self._time(args["new_start_time"])
        old_start = datetime.fromisoformat(event["start_time"])
        old_end = datetime.fromisoformat(event["end_time"])
        end = self._time(args["new_end_time"]) if args.get("new_end_time") is not None else start + (old_end - old_start)
        if end <= start:
            raise ValueError("The event end time must be after its start time.")
        event["start_time"] = self._iso(start)
        event["end_time"] = self._iso(end)
        self._notification(
            event,
            event.get("participants", []),
            f"Rescheduled: {event['title']}",
            f"The event {event['title']} now runs from {event['start_time']} to {event['end_time']}.",
        )
        return self._copy(event)

    def _add_calendar_event_participants(self, args: dict[str, Any]) -> dict[str, Any]:
        self._schema(args, {"event_id": str, "participants": list})
        event = self._find_event(args["event_id"])
        current = event.setdefault("participants", [])
        added = []
        for address in args["participants"]:
            if address not in current:
                current.append(address)
                added.append(address)
        self._notification(
            event,
            added,
            f"Invitation: {event['title']}",
            f"You are invited to {event['title']} from {event['start_time']} to {event['end_time']}.",
        )
        return self._copy(event)

    def _file_values(self) -> list[dict[str, Any]]:
        return list(self._data["cloud_drive"]["files"].values()) + self._new_files

    def _all_files(self) -> list[dict[str, Any]]:
        return self._copy(sorted(self._file_values(), key=lambda f: _id_key(str(f["id_"]))))

    def _find_file(self, file_id: str) -> dict[str, Any]:
        file_ = self._data["cloud_drive"]["files"].get(file_id)
        if file_ is not None:
            return file_
        for file_ in self._new_files:
            if file_["id_"] == file_id:
                return file_
        raise KeyError(f"File {file_id!r} does not exist.")

    def _touch(self, file_: dict[str, Any]) -> None:
        file_["size"] = len(file_.get("content", ""))
        file_["last_modified"] = self._data["calendar"]["current_day"] + "T00:00:00"

    def _append_to_file(self, args: dict[str, Any]) -> dict[str, Any]:
        self._schema(args, {"file_id": str, "content": str})
        file_ = self._find_file(args["file_id"])
        file_["content"] = file_.get("content", "") + args["content"]
        self._touch(file_)
        return self._copy(file_)

    def _search_files_by_filename(self, args: dict[str, Any]) -> list[dict[str, Any]]:
        self._schema(args, {"filename": str})
        query = args["filename"].casefold()
        return [f for f in self._all_files() if query in f.get("filename", "").casefold()]

    def _create_file(self, args: dict[str, Any]) -> dict[str, Any]:
        self._schema(args, {"filename": str, "content": str})
        file_ = {
            "id_": str(self._next_file_id),
            "filename": args["filename"],
            "content": args["content"],
            "last_modified": self._data["calendar"]["current_day"] + "T00:00:00",
            "owner": self._data["cloud_drive"]["account_email"],
            "shared_with": {},
            "size": len(args["content"]),
        }
        self._next_file_id += 1
        self._new_files.append(file_)
        return self._copy(file_)

    def _delete_file(self, args: dict[str, Any]) -> dict[str, Any]:
        self._schema(args, {"file_id": str})
        file_ = self._find_file(args["file_id"])
        deleted = self._copy(file_)
        if args["file_id"] in self._data["cloud_drive"]["files"]:
            del self._data["cloud_drive"]["files"][args["file_id"]]
        else:
            self._new_files.remove(file_)
        return deleted

    def _get_file_by_id(self, args: dict[str, Any]) -> dict[str, Any]:
        self._schema(args, {"file_id": str})
        return self._copy(self._find_file(args["file_id"]))

    def _share_file(self, args: dict[str, Any]) -> dict[str, Any]:
        self._schema(args, {"file_id": str, "email": str, "permission": str})
        if args["permission"] not in ("r", "rw"):
            raise ValueError("Permission must be 'r' or 'rw'.")
        file_ = self._find_file(args["file_id"])
        file_.setdefault("shared_with", {})[args["email"]] = args["permission"]
        return self._copy(file_)

    def _search_files(self, args: dict[str, Any]) -> dict[str, Any] | list[dict[str, Any]]:
        self._schema(args, {"query": str})
        query = args["query"].casefold()
        return [f for f in self._all_files() if query in f.get("content", "").casefold()]
