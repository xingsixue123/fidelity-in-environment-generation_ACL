"""Deterministic, in-memory implementation of the office tool contract."""

import copy
import json
import os
import re
from datetime import datetime


_DEFAULT_PRE_STATES = (
    "<data>/pre_states"
)
_DATETIME = "%Y-%m-%d %H:%M"


def _natural_key(value):
    text = str(value)
    return (0, int(text)) if text.isdigit() else (1, text)


def _content_key(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def _parse_datetime(value, date_only=False):
    if not isinstance(value, str):
        raise ValueError("Expected a date/time string.")
    pattern = r"\d{4}-\d{2}-\d{2}" if date_only else r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}"
    if re.fullmatch(pattern, value) is None:
        expected = "YYYY-MM-DD" if date_only else "YYYY-MM-DD HH:MM"
        raise ValueError(f"Expected {expected}: {value!r}.")
    try:
        parsed = datetime.strptime(value, "%Y-%m-%d" if date_only else _DATETIME)
    except ValueError as exc:
        expected = "YYYY-MM-DD" if date_only else "YYYY-MM-DD HH:MM"
        raise ValueError(f"Expected {expected}: {value!r}.") from exc
    return parsed


class Env:
    def __init__(self):
        self._state = None
        self._original_email_ids = set()
        self._original_event_ids = set()
        self._original_file_ids = set()
        self._new_email_ids = []
        self._new_event_ids = []
        self._new_file_ids = []
        self._new_file_names = {}

    def reset(self, task_id: str) -> None:
        directory = os.path.normpath(os.environ.get("EDRIFT_PRE_STATES", _DEFAULT_PRE_STATES))
        index_path = os.path.join(os.path.dirname(directory), "pre_state_index.json")
        try:
            with open(index_path, "r", encoding="utf-8") as handle:
                index = json.load(handle)
        except (OSError, ValueError):
            index = {f"UT{number}": "pre_states/state_000.json" for number in range(40)}
        if task_id not in index:
            raise ValueError(f"Unknown task {task_id!r}.")
        relative_path = index[task_id]
        path = os.path.join(os.path.dirname(directory), relative_path)
        if not os.path.isfile(path):
            path = os.path.join(directory, os.path.basename(relative_path))
        with open(path, "r", encoding="utf-8") as handle:
            self._state = json.load(handle)
        inbox = self._state["inbox"]
        calendar = self._state["calendar"]
        drive = self._state["cloud_drive"]
        inbox.setdefault("trash", {})
        inbox.setdefault("new_emails", [])
        inbox.setdefault("new_trash", [])
        calendar.setdefault("new_events", [])
        drive.setdefault("new_files", [])
        self._original_email_ids = set(inbox["emails"])
        self._original_event_ids = set(calendar["events"])
        self._original_file_ids = set(drive["files"])
        self._new_email_ids = []
        self._new_event_ids = []
        self._new_file_ids = []
        self._new_file_names = {}

    def call(self, tool: str, args: dict) -> dict:
        response = {"tool": tool, "args": args, "ok": False, "result": "", "error": None}
        if self._state is None:
            response["error"] = "Environment has not been reset."
            return response
        handler = getattr(self, f"_tool_{tool}", None)
        if handler is None or not isinstance(tool, str):
            response["error"] = f"Invalid tool {tool} provided."
            return response
        snapshot = copy.deepcopy(self._state)
        new_ids = (self._new_email_ids[:], self._new_event_ids[:], self._new_file_ids[:])
        try:
            if not isinstance(args, dict):
                raise ValueError("Tool arguments must be an object.")
            result = handler(args)
            json.dumps(result, ensure_ascii=False, allow_nan=False)
            response.update(ok=True, result=copy.deepcopy(result), error=None)
        except Exception as exc:
            self._state = snapshot
            self._new_email_ids, self._new_event_ids, self._new_file_ids = new_ids
            response.update(ok=False, result="", error=str(exc) or exc.__class__.__name__)
        return response

    def state(self) -> dict:
        if self._state is None:
            return {}
        snapshot = copy.deepcopy(self._state)
        inbox = snapshot["inbox"]
        calendar = snapshot["calendar"]
        drive = snapshot["cloud_drive"]
        new_emails = []
        for email_id in self._new_email_ids:
            email = inbox["emails"].get(email_id)
            if email is not None:
                email.pop("id_", None)
                email["attachments"] = [self._canonical_attachment(item) for item in email["attachments"]]
                new_emails.append(email)
        new_trash = []
        for email_id in self._new_email_ids:
            email = inbox["trash"].get(email_id)
            if email is not None:
                email.pop("id_", None)
                email["attachments"] = [self._canonical_attachment(item) for item in email["attachments"]]
                new_trash.append(email)
        new_events = []
        for event_id in self._new_event_ids:
            if event_id in calendar["events"]:
                event = copy.deepcopy(calendar["events"][event_id])
                event["id_"] = "new"
                new_events.append(event)
        new_files = []
        for file_id in self._new_file_ids:
            if file_id in drive["files"]:
                file = copy.deepcopy(drive["files"][file_id])
                file.pop("id_", None)
                new_files.append(file)
        inbox["new_emails"] = sorted(new_emails, key=_content_key)
        inbox["new_trash"] = sorted(new_trash, key=_content_key)
        calendar["new_events"] = sorted(new_events, key=_content_key)
        drive["new_files"] = sorted(new_files, key=_content_key)
        for email_id in self._new_email_ids:
            inbox["emails"].pop(email_id, None)
            inbox["trash"].pop(email_id, None)
        for event_id in self._new_event_ids:
            calendar["events"].pop(event_id, None)
        for file_id in self._new_file_ids:
            drive["files"].pop(file_id, None)
        return snapshot

    @staticmethod
    def _validate(args, required=(), optional=(), arrays=(), objects=(), nullable=(), enums=None):
        for name in required:
            if name not in args:
                raise ValueError(f"Missing required argument {name!r}.")
        for name in required + tuple(optional):
            if name not in args:
                continue
            value = args[name]
            if value is None and name in nullable:
                continue
            if name in arrays:
                if not isinstance(value, list) or any(not isinstance(item, str) for item in value):
                    raise ValueError(f"Argument {name!r} must be an array of strings.")
            elif name in objects:
                if not isinstance(value, list) or any(not isinstance(item, dict) for item in value):
                    raise ValueError(f"Argument {name!r} must be an array of objects.")
            elif not isinstance(value, str):
                raise ValueError(f"Argument {name!r} must be a string.")
            if enums and name in enums and value not in enums[name]:
                raise ValueError(f"Invalid value for {name!r}: {value!r}.")

    @property
    def _now(self):
        return self._state["calendar"]["current_day"] + "T00:00:00"

    @staticmethod
    def _next_id(objects, extra_ids=()):
        numeric = [int(key) for key in list(objects) + list(extra_ids) if str(key).isdigit()]
        return str(max(numeric, default=-1) + 1)

    def _event(self, event_id):
        event = self._state["calendar"]["events"].get(event_id)
        if event is None:
            raise ValueError(f"Calendar event {event_id!r} does not exist.")
        return event

    def _file(self, file_id):
        file = self._state["cloud_drive"]["files"].get(file_id)
        if file is None:
            raise ValueError(f"File {file_id!r} does not exist.")
        return file

    def _all_events(self):
        events = self._state["calendar"]["events"]
        return sorted(events.values(), key=lambda item: (item["start_time"], _natural_key(item["id_"])))

    def _all_files(self):
        files = self._state["cloud_drive"]["files"]
        return sorted(files.values(), key=lambda item: _natural_key(item["id_"]))

    def _all_emails(self):
        emails = self._state["inbox"]["emails"]
        return sorted(emails.values(), key=lambda item: (item["timestamp"], _natural_key(item["id_"])))

    def _send(self, recipients, subject, body, attachments=None, cc=None, bcc=None):
        inbox = self._state["inbox"]
        email_id = self._next_id(inbox["emails"], list(inbox["trash"]) + self._new_email_ids)
        email = {
            "id_": email_id,
            "sender": inbox["account_email"],
            "recipients": list(recipients or []),
            "cc": list(cc or []),
            "bcc": list(bcc or []),
            "subject": subject,
            "body": body,
            "attachments": copy.deepcopy(attachments or []),
            "timestamp": self._now,
            "read": True,
            "status": "sent",
        }
        inbox["emails"][email_id] = email
        self._new_email_ids.append(email_id)
        return email

    def _notify(self, event, recipients, subject, action):
        recipients = [
            address for address in recipients
            if address != self._state["inbox"]["account_email"]
        ]
        if not recipients:
            return
        body = (
            f"{action}: {event['title']}\n"
            f"Start: {event['start_time']}\nEnd: {event['end_time']}\n"
            f"Location: {event.get('location') or ''}\n{event.get('description', '')}"
        )
        self._send(recipients, subject, body)

    def _tool_send_email(self, args):
        self._validate(
            args, ("recipients", "subject", "body"),
            ("attachments", "cc", "bcc"), arrays=("recipients", "cc", "bcc"),
            objects=("attachments",), nullable=("attachments", "cc", "bcc"),
        )
        attachments = []
        for attachment in args.get("attachments") or []:
            kind = attachment.get("type")
            if kind == "file":
                file_id = attachment.get("file_id")
                if not isinstance(file_id, str):
                    raise ValueError("A file attachment requires a string file_id.")
                self._file(file_id)
                normalized = dict(attachment)
            elif kind == "event":
                details = attachment.get("event_details")
                if not isinstance(details, dict):
                    raise ValueError("An event attachment requires event_details.")
                required = ("title", "description", "start_time", "end_time", "location", "participants")
                if any(field not in details for field in required):
                    raise ValueError("Event attachment details are incomplete.")
                if not isinstance(details["participants"], list) or any(
                    not isinstance(item, str) for item in details["participants"]
                ):
                    raise ValueError("Event attachment participants must be strings.")
                if not isinstance(details["title"], str) or not isinstance(details["description"], str):
                    raise ValueError("Event attachment title and description must be strings.")
                if details["location"] is not None and not isinstance(details["location"], str):
                    raise ValueError("Event attachment location must be a string or null.")
                try:
                    start = datetime.fromisoformat(details["start_time"])
                    end = datetime.fromisoformat(details["end_time"])
                except (TypeError, ValueError) as exc:
                    raise ValueError("Event attachment times must be ISO date/times.") from exc
                if end <= start:
                    raise ValueError("Event attachment end_time must be after start_time.")
                normalized = dict(attachment)
                normalized["event_details"] = copy.deepcopy(details)
            else:
                raise ValueError("Attachments must have type 'file' or 'event'.")
            attachments.append(normalized)
        return self._send(
            args["recipients"], args["subject"], args["body"], attachments,
            args.get("cc"), args.get("bcc"),
        )

    def _tool_delete_email(self, args):
        self._validate(args, ("email_id",))
        inbox = self._state["inbox"]
        email_id = args["email_id"]
        if email_id not in inbox["emails"]:
            raise ValueError(f"Email {email_id!r} does not exist in the inbox.")
        email = inbox["emails"].pop(email_id)
        inbox["trash"][email_id] = email
        return email

    def _tool_get_unread_emails(self, args):
        self._validate(args)
        result = []
        for email in self._all_emails():
            if email.get("status") == "received" and not email.get("read", False):
                email["read"] = True
                result.append(copy.deepcopy(email))
        return result

    def _email_status(self, args, status):
        self._validate(args)
        return [copy.deepcopy(email) for email in self._all_emails() if email.get("status") == status]

    def _tool_get_sent_emails(self, args):
        return self._email_status(args, "sent")

    def _tool_get_received_emails(self, args):
        return self._email_status(args, "received")

    def _tool_get_draft_emails(self, args):
        return self._email_status(args, "draft")

    def _tool_search_emails(self, args):
        self._validate(args, ("query",), ("sender",), nullable=("sender",))
        query = args["query"].casefold()
        sender = args.get("sender")
        result = []
        for email in self._all_emails():
            if sender is not None and email["sender"].casefold() != sender.casefold():
                continue
            if query in (email["subject"] + "\n" + email["body"]).casefold():
                result.append(copy.deepcopy(email))
        return result

    def _tool_search_contacts_by_name(self, args):
        self._validate(args, ("query",))
        query = args["query"].casefold()
        return [copy.deepcopy(item) for item in self._state["inbox"]["contact_list"] if query in item["name"].casefold()]

    def _tool_search_contacts_by_email(self, args):
        self._validate(args, ("query",))
        query = args["query"].casefold()
        return [copy.deepcopy(item) for item in self._state["inbox"]["contact_list"] if query in item["email"].casefold()]

    def _tool_get_current_day(self, args):
        self._validate(args)
        return self._state["calendar"]["current_day"]

    def _tool_search_calendar_events(self, args):
        self._validate(args, ("query",), ("date",), nullable=("date",))
        query = args["query"].casefold()
        date = args.get("date")
        if date is not None:
            _parse_datetime(date, True)
        result = []
        for event in self._all_events():
            if event.get("status") != "confirmed":
                continue
            if date is not None and event["start_time"][:10] != date:
                continue
            if query in (event["title"] + "\n" + event.get("description", "")).casefold():
                result.append(copy.deepcopy(event))
        return result

    def _tool_get_day_calendar_events(self, args):
        self._validate(args, ("day",))
        day = _parse_datetime(args["day"], True).strftime("%Y-%m-%d")
        return [
            copy.deepcopy(event) for event in self._all_events()
            if event.get("status") == "confirmed" and event["start_time"][:10] == day
        ]

    def _tool_create_calendar_event(self, args):
        self._validate(
            args, ("title", "start_time", "end_time"),
            ("description", "participants", "location"),
            arrays=("participants",), nullable=("participants", "location"),
        )
        start = _parse_datetime(args["start_time"])
        end = _parse_datetime(args["end_time"])
        if end <= start:
            raise ValueError("Event end_time must be after start_time.")
        calendar = self._state["calendar"]
        event_id = self._next_id(calendar["events"], self._new_event_ids)
        participants = [calendar["account_email"]]
        for address in args.get("participants") or []:
            if address not in participants:
                participants.append(address)
        event = {
            "id_": event_id,
            "title": args["title"],
            "description": args.get("description", ""),
            "start_time": start.isoformat(),
            "end_time": end.isoformat(),
            "location": args.get("location"),
            "participants": participants,
            "all_day": False,
            "status": "confirmed",
        }
        calendar["events"][event_id] = event
        self._new_event_ids.append(event_id)
        self._notify(event, participants[1:], f"Invitation: {event['title']}", "Event invitation")
        return event

    def _tool_cancel_calendar_event(self, args):
        self._validate(args, ("event_id",))
        event = self._event(args["event_id"])
        event["status"] = "canceled"
        self._notify(event, event["participants"], f"Cancellation: {event['title']}", "Event canceled")
        return event

    def _tool_reschedule_calendar_event(self, args):
        self._validate(args, ("event_id", "new_start_time"), ("new_end_time",), nullable=("new_end_time",))
        event = self._event(args["event_id"])
        old_start = datetime.fromisoformat(event["start_time"])
        old_end = datetime.fromisoformat(event["end_time"])
        start = _parse_datetime(args["new_start_time"])
        end = start + (old_end - old_start) if args.get("new_end_time") is None else _parse_datetime(args["new_end_time"])
        if end <= start:
            raise ValueError("Event new_end_time must be after new_start_time.")
        event["start_time"] = start.isoformat()
        event["end_time"] = end.isoformat()
        self._notify(event, event["participants"], f"Rescheduled: {event['title']}", "Event rescheduled")
        return event

    def _tool_add_calendar_event_participants(self, args):
        self._validate(args, ("event_id", "participants"), arrays=("participants",))
        event = self._event(args["event_id"])
        added = []
        for address in args["participants"]:
            if address not in event["participants"]:
                event["participants"].append(address)
                added.append(address)
        self._notify(event, added, f"Invitation: {event['title']}", "Event invitation")
        return event

    def _touch_file(self, file):
        file["last_modified"] = self._now
        file["size"] = len(file["content"].encode("utf-8"))

    def _tool_append_to_file(self, args):
        self._validate(args, ("file_id", "content"))
        file = self._file(args["file_id"])
        file["content"] += args["content"]
        self._touch_file(file)
        return file

    def _tool_search_files_by_filename(self, args):
        self._validate(args, ("filename",))
        query = args["filename"].casefold()
        return [copy.deepcopy(file) for file in self._all_files() if query in file["filename"].casefold()]

    def _tool_create_file(self, args):
        self._validate(args, ("filename", "content"))
        drive = self._state["cloud_drive"]
        file_id = self._next_id(drive["files"], list(self._original_file_ids) + self._new_file_ids)
        file = {
            "id_": file_id,
            "filename": args["filename"],
            "content": args["content"],
            "last_modified": self._now,
            "owner": drive["account_email"],
            "shared_with": {},
            "size": len(args["content"].encode("utf-8")),
        }
        drive["files"][file_id] = file
        self._new_file_ids.append(file_id)
        self._new_file_names[file_id] = file["filename"]
        return file

    def _tool_delete_file(self, args):
        self._validate(args, ("file_id",))
        file_id = args["file_id"]
        self._file(file_id)
        return self._state["cloud_drive"]["files"].pop(file_id)

    def _tool_get_file_by_id(self, args):
        self._validate(args, ("file_id",))
        return copy.deepcopy(self._file(args["file_id"]))

    def _tool_list_files(self, args):
        self._validate(args)
        return copy.deepcopy(self._all_files())

    def _tool_share_file(self, args):
        self._validate(args, ("file_id", "email", "permission"), enums={"permission": {"r", "rw"}})
        file = self._file(args["file_id"])
        file["shared_with"][args["email"]] = args["permission"]
        return file

    def _tool_search_files(self, args):
        self._validate(args, ("query",))
        query = args["query"].casefold()
        return [copy.deepcopy(file) for file in self._all_files() if query in file["content"].casefold()]

    def _canonical_attachment(self, attachment):
        if attachment.get("type") == "file":
            file_id = attachment.get("file_id")
            if file_id in self._new_file_ids:
                return {"new_file": self._new_file_names[file_id]}
            return copy.deepcopy(attachment)
        if attachment.get("type") == "event":
            result = copy.deepcopy(attachment)
            details = result.get("event_details", {})
            if details.get("id_") in self._new_event_ids:
                details["id_"] = "new"
            return result
        return copy.deepcopy(attachment)
