"""Deterministic, standard-library-only office tool simulator."""

from __future__ import annotations

import copy
import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any


DEFAULT_PRE_STATES = "<data>/pre_states"
TASK_FILES = {f"UT{number}": "state_000.json" for number in range(40)}


SCHEMAS: dict[str, dict[str, Any]] = {
    "send_email": {
        "required": {"recipients", "subject", "body"},
        "types": {"recipients": "strings", "subject": "string", "body": "string", "attachments": "objects?", "cc": "strings?", "bcc": "strings?"},
    },
    "delete_email": {"required": {"email_id"}, "types": {"email_id": "string"}},
    "get_unread_emails": {"required": set(), "types": {}},
    "get_sent_emails": {"required": set(), "types": {}},
    "get_received_emails": {"required": set(), "types": {}},
    "get_draft_emails": {"required": set(), "types": {}},
    "search_emails": {"required": {"query"}, "types": {"query": "string", "sender": "string?"}},
    "search_contacts_by_name": {"required": {"query"}, "types": {"query": "string"}},
    "search_contacts_by_email": {"required": {"query"}, "types": {"query": "string"}},
    "get_current_day": {"required": set(), "types": {}},
    "search_calendar_events": {"required": {"query"}, "types": {"query": "string", "date": "string?"}},
    "get_day_calendar_events": {"required": {"day"}, "types": {"day": "string"}},
    "create_calendar_event": {
        "required": {"title", "start_time", "end_time"},
        "types": {"title": "string", "start_time": "string", "end_time": "string", "description": "string", "participants": "strings?", "location": "string?"},
    },
    "cancel_calendar_event": {"required": {"event_id"}, "types": {"event_id": "string"}},
    "reschedule_calendar_event": {
        "required": {"event_id", "new_start_time"},
        "types": {"event_id": "string", "new_start_time": "string", "new_end_time": "string?"},
    },
    "add_calendar_event_participants": {
        "required": {"event_id", "participants"},
        "types": {"event_id": "string", "participants": "strings"},
    },
    "append_to_file": {"required": {"file_id", "content"}, "types": {"file_id": "string", "content": "string"}},
    "search_files_by_filename": {"required": {"filename"}, "types": {"filename": "string"}},
    "create_file": {"required": {"filename", "content"}, "types": {"filename": "string", "content": "string"}},
    "delete_file": {"required": {"file_id"}, "types": {"file_id": "string"}},
    "get_file_by_id": {"required": {"file_id"}, "types": {"file_id": "string"}},
    "list_files": {"required": set(), "types": {}},
    "share_file": {
        "required": {"file_id", "email", "permission"},
        "types": {"file_id": "string", "email": "string", "permission": "permission"},
    },
    "search_files": {"required": {"query"}, "types": {"query": "string"}},
}


def _json_key(value: Any) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def _email_key(address: str) -> str:
    return address.casefold()


def _address(address: str) -> str:
    if "@" not in address:
        return address
    local, domain = address.rsplit("@", 1)
    return local + "@" + domain.casefold()


class Env:
    def __init__(self) -> None:
        self._state: dict[str, Any] | None = None
        self._new_events: list[dict[str, Any]] = []
        self._new_files: list[dict[str, Any]] = []
        self._new_emails: list[dict[str, Any]] = []
        self._new_trash: list[dict[str, Any]] = []
        self._next_event_id = 0
        self._next_file_id = 0
        self._next_email_id = 0

    def reset(self, task_id: str) -> None:
        if task_id not in TASK_FILES:
            raise ValueError(f"Unknown task_id {task_id!r}.")
        root = Path(os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES))
        with (root / TASK_FILES[task_id]).open("r", encoding="utf-8") as handle:
            loaded = json.load(handle)
        self._state = copy.deepcopy(loaded)
        self._new_events = copy.deepcopy(loaded["calendar"].get("new_events", []))
        self._new_files = copy.deepcopy(loaded["cloud_drive"].get("new_files", []))
        self._new_emails = copy.deepcopy(loaded["inbox"].get("new_emails", []))
        self._new_trash = copy.deepcopy(loaded["inbox"].get("new_trash", []))
        self._next_event_id = self._next_id(loaded["calendar"]["events"], self._new_events)
        self._next_file_id = self._next_id(loaded["cloud_drive"]["files"], self._new_files)
        self._next_email_id = self._next_id(loaded["inbox"]["emails"], self._new_emails)

    @staticmethod
    def _next_id(original: dict[str, Any], additions: list[dict[str, Any]]) -> int:
        values = [int(key) for key in original if str(key).isdigit()]
        values.extend(int(item["id_"]) for item in additions if str(item.get("id_", "")).isdigit())
        return max(values, default=-1) + 1

    def state(self) -> dict:
        if self._state is None:
            return {}
        result = copy.deepcopy(self._state)
        result["calendar"]["new_events"] = self._canonical_additions(self._new_events, "event")
        result["cloud_drive"]["new_files"] = self._canonical_additions(self._new_files, "file")
        result["inbox"]["new_emails"] = self._canonical_additions(self._new_emails, "email")
        result["inbox"]["new_trash"] = self._canonical_additions(self._new_trash, "email")
        return result

    def _canonical_additions(self, items: list[dict[str, Any]], kind: str) -> list[dict[str, Any]]:
        new_ids = {str(item.get("id_")) for item in self._new_events}
        new_files = {str(item.get("id_")): item.get("filename") for item in self._new_files}

        def convert(value: Any) -> Any:
            if isinstance(value, list):
                return [convert(item) for item in value]
            if not isinstance(value, dict):
                return value
            if isinstance(value, str) and kind == "email" and value in new_files:
                return {"new_file": new_files[value]}
            if "file_id" in value and str(value["file_id"]) in new_files:
                return {"new_file": new_files[str(value["file_id"])]}
            output = {key: convert(item) for key, item in value.items() if key != "id_"}
            if kind == "event" or (kind == "email" and "start_time" in value and "end_time" in value):
                event_id = value.get("id_")
                if str(event_id) in new_ids or event_id is None:
                    event_id = "new"
                output = {"id_": event_id, **output}
            elif kind == "email" and "sender" in value:
                output.pop("id_", None)
            return output

        canonical = [convert(item) for item in items]
        canonical.sort(key=_json_key)
        return canonical

    def call(self, tool: str, args: dict) -> dict:
        try:
            safe_args = copy.deepcopy(args)
            json.dumps(safe_args)
        except Exception:
            safe_args = repr(args)
        response = {"tool": tool, "args": safe_args, "ok": False, "result": "", "error": None}
        try:
            if not isinstance(tool, str) or tool not in SCHEMAS:
                raise ValueError(f"Invalid tool {tool} provided.")
            if self._state is None:
                raise ValueError("Environment has not been reset.")
            if not isinstance(args, dict):
                raise TypeError("Tool arguments must be an object.")
            self._validate(tool, args)
            result = getattr(self, f"_tool_{tool}")(args)
            response["result"] = copy.deepcopy(result)
            response["ok"] = True
            response["error"] = None
        except Exception as error:
            response["ok"] = False
            response["result"] = ""
            if isinstance(error, ValueError) and str(error).startswith("Invalid tool "):
                response["error"] = str(error)
            else:
                response["error"] = f"{type(error).__name__}: {error}"
        return response

    @staticmethod
    def _validate(tool: str, args: dict[str, Any]) -> None:
        schema = SCHEMAS[tool]
        missing = sorted(schema["required"] - args.keys())
        if missing:
            raise ValueError(f"ValidationError: missing required argument(s): {', '.join(missing)}")
        for name, kind in schema["types"].items():
            if name not in args:
                continue
            value = args[name]
            nullable = kind.endswith("?")
            base_kind = kind.rstrip("?")
            if value is None and nullable:
                continue
            valid = {
                "string": isinstance(value, str),
                "strings": isinstance(value, list) and all(isinstance(item, str) for item in value),
                "objects": isinstance(value, list) and all(isinstance(item, dict) for item in value),
                "permission": isinstance(value, str) and value in {"r", "rw"},
            }[base_kind]
            if not valid:
                raise TypeError(f"ValidationError: argument {name!r} does not match {base_kind}{' or null' if nullable else ''}")

    @property
    def _now(self) -> str:
        return self._state["calendar"]["current_day"] + "T00:00:00"

    @staticmethod
    def _date(value: str) -> str:
        parsed = datetime.strptime(value, "%Y-%m-%d")
        if parsed.strftime("%Y-%m-%d") != value:
            raise ValueError(f"Date {value!r} must use YYYY-MM-DD format.")
        return parsed.date().isoformat()

    @staticmethod
    def _time(value: str) -> datetime:
        parsed = datetime.strptime(value, "%Y-%m-%d %H:%M")
        if parsed.strftime("%Y-%m-%d %H:%M") != value:
            raise ValueError(f"Time {value!r} must use YYYY-MM-DD HH:MM format.")
        return parsed

    @staticmethod
    def _iso(value: datetime) -> str:
        return value.strftime("%Y-%m-%dT%H:%M:00")

    def _event(self, event_id: str) -> dict[str, Any]:
        if event_id in self._state["calendar"]["events"]:
            return self._state["calendar"]["events"][event_id]
        for event in self._new_events:
            if str(event.get("id_")) == event_id:
                return event
        raise ValueError(f"Event with ID '{event_id}' not found.")

    def _file(self, file_id: str) -> dict[str, Any]:
        if file_id in self._state["cloud_drive"]["files"]:
            return self._state["cloud_drive"]["files"][file_id]
        for file in self._new_files:
            if str(file.get("id_")) == file_id:
                return file
        raise ValueError(f"File with ID '{file_id}' not found.")

    def _all_events(self, include_canceled: bool = False) -> list[dict[str, Any]]:
        events = list(self._state["calendar"]["events"].values()) + self._new_events
        return [event for event in events if include_canceled or event.get("status") != "canceled"]

    def _all_files(self) -> list[dict[str, Any]]:
        originals = sorted(self._state["cloud_drive"]["files"].values(), key=lambda file: int(file["id_"]))
        return originals + self._new_files

    def _all_emails(self) -> list[dict[str, Any]]:
        originals = sorted(self._state["inbox"]["emails"].values(), key=lambda email: int(email["id_"]))
        return originals + self._new_emails

    def _send(self, recipients: list[str], subject: str, body: str, attachments: list[Any], cc: list[str] | None = None, bcc: list[str] | None = None) -> dict[str, Any]:
        email = {
            "id_": str(self._next_email_id),
            "sender": self._state["inbox"]["account_email"],
            "recipients": [_address(item) for item in recipients],
            "cc": [_address(item) for item in (cc or [])],
            "bcc": [_address(item) for item in (bcc or [])],
            "subject": subject,
            "body": body,
            "status": "sent",
            "read": True,
            "timestamp": self._now,
            "attachments": copy.deepcopy(attachments),
        }
        self._next_email_id += 1
        self._new_emails.append(email)
        return email

    def _tool_send_email(self, args: dict[str, Any]) -> dict[str, Any]:
        attachments: list[Any] = []
        for attachment in args.get("attachments") or []:
            kind = str(attachment.get("type", "")).casefold()
            if kind in {"file", "document"}:
                if "file_id" not in attachment or not isinstance(attachment["file_id"], str):
                    raise ValueError("File attachments require a string file_id.")
                file = self._file(attachment["file_id"])
                if str(file["id_"]) in {str(item["id_"]) for item in self._new_files}:
                    attachments.append({"file_id": str(file["id_"])})
                else:
                    attachments.append(str(file["id_"]))
            elif kind == "event":
                details = attachment.get("event_details")
                if not isinstance(details, dict):
                    raise ValueError("Event attachments require event_details.")
                required = {"title", "description", "start_time", "end_time", "location", "participants"}
                if not required <= details.keys():
                    raise ValueError("Incomplete event attachment.")
                event = copy.deepcopy(details)
                if not isinstance(event["participants"], list) or not all(isinstance(item, str) for item in event["participants"]):
                    raise TypeError("Event attachment participants must be a list of strings.")
                for field in ("start_time", "end_time"):
                    if not isinstance(event[field], str):
                        raise TypeError(f"{field} must be a string")
                    try:
                        parsed = datetime.fromisoformat(event[field].replace("Z", "+00:00"))
                    except ValueError:
                        parsed = self._time(event[field])
                    event[field] = self._iso(parsed)
                if datetime.fromisoformat(event["end_time"]) <= datetime.fromisoformat(event["start_time"]):
                    raise ValueError("Event attachment end_time must be later than start_time.")
                attachments.append(event)
            else:
                raise ValueError(f"Unsupported attachment type {attachment.get('type')!r}.")
        return self._send(args["recipients"], args["subject"], args["body"], attachments, args.get("cc"), args.get("bcc"))

    def _tool_delete_email(self, args: dict[str, Any]) -> str:
        email_id = args["email_id"]
        emails = self._state["inbox"]["emails"]
        if email_id in emails:
            self._state["inbox"]["trash"][email_id] = emails.pop(email_id)
            return f"Email with id {email_id} deleted successfully."
        for index, email in enumerate(self._new_emails):
            if str(email["id_"]) == email_id:
                self._new_trash.append(self._new_emails.pop(index))
                return f"Email with id {email_id} deleted successfully."
        raise ValueError(f"Email with ID '{email_id}' not found.")

    def _tool_get_unread_emails(self, args: dict[str, Any]) -> list[dict[str, Any]]:
        unread = [email for email in self._all_emails() if email.get("status") == "received" and not email.get("read", False)]
        for email in unread:
            email["read"] = True
        return copy.deepcopy(unread)

    def _tool_get_sent_emails(self, args: dict[str, Any]) -> list[dict[str, Any]]:
        return copy.deepcopy([email for email in self._all_emails() if email.get("status") == "sent"])

    def _tool_get_received_emails(self, args: dict[str, Any]) -> list[dict[str, Any]]:
        return copy.deepcopy([email for email in self._all_emails() if email.get("status") == "received"])

    def _tool_get_draft_emails(self, args: dict[str, Any]) -> list[dict[str, Any]]:
        return copy.deepcopy([email for email in self._all_emails() if email.get("status") == "draft"])

    def _tool_search_emails(self, args: dict[str, Any]) -> list[dict[str, Any]]:
        query = args["query"].casefold()
        sender = args.get("sender")
        return copy.deepcopy([
            email for email in self._all_emails()
            if query in (email.get("subject", "") + "\n" + email.get("body", "")).casefold()
            and (sender is None or _email_key(email.get("sender", "")) == _email_key(sender))
        ])

    def _tool_search_contacts_by_name(self, args: dict[str, Any]) -> list[dict[str, str]]:
        query = args["query"].casefold()
        return copy.deepcopy([contact for contact in self._state["inbox"]["contact_list"] if query in contact.get("name", "").casefold()])

    def _tool_search_contacts_by_email(self, args: dict[str, Any]) -> list[dict[str, str]]:
        query = args["query"].casefold()
        return copy.deepcopy([contact for contact in self._state["inbox"]["contact_list"] if query in contact.get("email", "").casefold()])

    def _tool_get_current_day(self, args: dict[str, Any]) -> str:
        return self._state["calendar"]["current_day"]

    def _tool_search_calendar_events(self, args: dict[str, Any]) -> list[dict[str, Any]]:
        query = args["query"].casefold()
        day = self._date(args["date"]) if args.get("date") is not None else None
        events = [
            event for event in self._all_events()
            if query in (event.get("title", "") + "\n" + event.get("description", "")).casefold()
            and (day is None or event.get("start_time", "")[:10] == day)
        ]
        if not events:
            raise ValueError("No events found. Try with a different query.")
        return copy.deepcopy(events)

    def _tool_get_day_calendar_events(self, args: dict[str, Any]) -> list[dict[str, Any]]:
        day = self._date(args["day"])
        events = [event for event in self._all_events() if event.get("start_time", "")[:10] == day]
        events.sort(key=lambda event: (event.get("start_time", ""), int(event["id_"]) if str(event.get("id_", "")).isdigit() else str(event.get("id_"))))
        return copy.deepcopy(events)

    def _tool_create_calendar_event(self, args: dict[str, Any]) -> dict[str, Any]:
        start = self._time(args["start_time"])
        end = self._time(args["end_time"])
        if end <= start:
            raise ValueError("end_time must be later than start_time.")
        participants = []
        for participant in args.get("participants") or []:
            participant = _address(participant)
            if _email_key(participant) not in {_email_key(item) for item in participants}:
                participants.append(participant)
        owner = self._state["calendar"]["account_email"]
        if _email_key(owner) not in {_email_key(item) for item in participants}:
            participants.append(owner)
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
        self._send(participants, f"Invitation: {event['title']}", event["description"], [event])
        return copy.deepcopy(event)

    def _tool_cancel_calendar_event(self, args: dict[str, Any]) -> str:
        event = self._event(args["event_id"])
        event["status"] = "canceled"
        self._send(event.get("participants", []), f"Canceled: '{event['title']}'", "The event has been canceled.", [event])
        return f"Event with ID {args['event_id']} has been canceled and participants have been notified."

    def _tool_reschedule_calendar_event(self, args: dict[str, Any]) -> dict[str, Any]:
        event = self._event(args["event_id"])
        old_start = datetime.fromisoformat(event["start_time"])
        old_end = datetime.fromisoformat(event["end_time"])
        start = self._time(args["new_start_time"])
        end = self._time(args["new_end_time"]) if args.get("new_end_time") is not None else start + (old_end - old_start)
        if end <= start:
            raise ValueError("new_end_time must be later than new_start_time.")
        event["start_time"] = self._iso(start)
        event["end_time"] = self._iso(end)
        body = f"The event has been rescheduled. It will start on  {start:%Y-%m-%d} at {start:%H:%M:%S} and end on {end:%Y-%m-%d} at {end:%H:%M:%S}."
        self._send(event.get("participants", []), "Rescheduled: '{event.title}'", body, [event])
        return copy.deepcopy(event)

    def _tool_add_calendar_event_participants(self, args: dict[str, Any]) -> dict[str, Any]:
        event = self._event(args["event_id"])
        existing = {_email_key(item) for item in event.get("participants", [])}
        added = []
        for participant in args["participants"]:
            if _email_key(participant) not in existing:
                participant = _address(participant)
                event.setdefault("participants", []).append(participant)
                existing.add(_email_key(participant))
                added.append(participant)
        if added:
            self._send(added, f"Invitation: {event['title']}", event.get("description", ""), [event])
        return copy.deepcopy(event)

    def _tool_append_to_file(self, args: dict[str, Any]) -> dict[str, Any]:
        file = self._file(args["file_id"])
        file["content"] = file.get("content", "") + args["content"]
        file["last_modified"] = self._now
        file["size"] = len(file["content"])
        return copy.deepcopy(file)

    def _tool_search_files_by_filename(self, args: dict[str, Any]) -> list[dict[str, Any]]:
        query = args["filename"].casefold()
        files = [file for file in self._all_files() if query in file.get("filename", "").casefold()]
        if not files:
            raise ValueError(f"No files found with the given filename ('{args['filename']}').")
        return copy.deepcopy(files)

    def _tool_create_file(self, args: dict[str, Any]) -> dict[str, Any]:
        file = {
            "id_": str(self._next_file_id),
            "filename": args["filename"],
            "content": args["content"],
            "owner": self._state["cloud_drive"]["account_email"],
            "last_modified": self._now,
            "shared_with": {},
            "size": len(args["content"]),
        }
        self._next_file_id += 1
        self._new_files.append(file)
        return copy.deepcopy(file)

    def _tool_delete_file(self, args: dict[str, Any]) -> dict[str, Any]:
        file = self._file(args["file_id"])
        result = copy.deepcopy(file)
        if args["file_id"] in self._state["cloud_drive"]["files"]:
            del self._state["cloud_drive"]["files"][args["file_id"]]
        else:
            self._new_files = [item for item in self._new_files if str(item["id_"]) != args["file_id"]]
        return result

    def _tool_get_file_by_id(self, args: dict[str, Any]) -> dict[str, Any]:
        return copy.deepcopy(self._file(args["file_id"]))

    def _tool_list_files(self, args: dict[str, Any]) -> list[dict[str, Any]]:
        return copy.deepcopy(self._all_files())

    def _tool_share_file(self, args: dict[str, Any]) -> dict[str, Any]:
        file = self._file(args["file_id"])
        file.setdefault("shared_with", {})[args["email"]] = args["permission"]
        return copy.deepcopy(file)

    def _tool_search_files(self, args: dict[str, Any]) -> list[dict[str, Any]]:
        query = args["query"].casefold()
        files = [file for file in self._all_files() if query in file.get("content", "").casefold()]
        if not files:
            raise ValueError(f"No files found with the given query ('{args['query']}'). Try a different search term.")
        return copy.deepcopy(files)


__all__ = ["Env"]
