import copy
import json
import os
from datetime import datetime
from pathlib import Path


DEFAULT_PRE_STATES = "<data>/pre_states"


SCHEMAS = {
    "send_email": {
        "required": ("recipients", "subject", "body"),
        "types": {"recipients": "str_list", "subject": "string", "body": "string", "attachments": "objects_or_null", "cc": "str_list_or_null", "bcc": "str_list_or_null"},
    },
    "delete_email": {"required": ("email_id",), "types": {"email_id": "string"}},
    "get_unread_emails": {"required": (), "types": {}},
    "get_sent_emails": {"required": (), "types": {}},
    "get_received_emails": {"required": (), "types": {}},
    "get_draft_emails": {"required": (), "types": {}},
    "search_emails": {"required": ("query",), "types": {"query": "string", "sender": "string_or_null"}},
    "search_contacts_by_name": {"required": ("query",), "types": {"query": "string"}},
    "search_contacts_by_email": {"required": ("query",), "types": {"query": "string"}},
    "get_current_day": {"required": (), "types": {}},
    "search_calendar_events": {"required": ("query",), "types": {"query": "string", "date": "string_or_null"}},
    "get_day_calendar_events": {"required": ("day",), "types": {"day": "string"}},
    "create_calendar_event": {
        "required": ("title", "start_time", "end_time"),
        "types": {"title": "string", "start_time": "string", "end_time": "string", "description": "string", "participants": "str_list_or_null", "location": "string_or_null"},
    },
    "cancel_calendar_event": {"required": ("event_id",), "types": {"event_id": "string"}},
    "reschedule_calendar_event": {
        "required": ("event_id", "new_start_time"),
        "types": {"event_id": "string", "new_start_time": "string", "new_end_time": "string_or_null"},
    },
    "add_calendar_event_participants": {"required": ("event_id", "participants"), "types": {"event_id": "string", "participants": "str_list"}},
    "append_to_file": {"required": ("file_id", "content"), "types": {"file_id": "string", "content": "string"}},
    "search_files_by_filename": {"required": ("filename",), "types": {"filename": "string"}},
    "create_file": {"required": ("filename", "content"), "types": {"filename": "string", "content": "string"}},
    "delete_file": {"required": ("file_id",), "types": {"file_id": "string"}},
    "get_file_by_id": {"required": ("file_id",), "types": {"file_id": "string"}},
    "list_files": {"required": (), "types": {}},
    "share_file": {"required": ("file_id", "email", "permission"), "types": {"file_id": "string", "email": "string", "permission": "permission"}},
    "search_files": {"required": ("query",), "types": {"query": "string"}},
}


class ToolError(Exception):
    pass


def normalize_email(address):
    if "@" in address:
        local, domain = address.rsplit("@", 1)
        return local + "@" + domain.lower()
    return address


def parse_datetime(value):
    try:
        return datetime.strptime(value, "%Y-%m-%d %H:%M")
    except (TypeError, ValueError) as exc:
        raise ToolError(f"ValueError: time data {value!r} does not match format '%Y-%m-%d %H:%M'") from exc


def parse_day(value):
    try:
        datetime.strptime(value, "%Y-%m-%d")
    except (TypeError, ValueError) as exc:
        raise ToolError(f"ValueError: invalid date {value!r}; expected YYYY-MM-DD") from exc
    return value


def valid_value(value, kind):
    if kind == "string":
        return isinstance(value, str)
    if kind == "str_list":
        return isinstance(value, list) and all(isinstance(item, str) for item in value)
    if kind == "str_list_or_null":
        return value is None or valid_value(value, "str_list")
    if kind == "string_or_null":
        return value is None or isinstance(value, str)
    if kind == "objects_or_null":
        return value is None or (isinstance(value, list) and all(isinstance(item, dict) for item in value))
    if kind == "permission":
        return value in ("r", "rw")
    return False


def content_key(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


class Env:
    def __init__(self):
        self._ready = False
        self._reset_error = "Environment has not been reset."
        self.task_id = None
        self._empty_state()

    def _empty_state(self):
        self._account = ""
        self._current_day = "1970-01-01"
        self._contacts = []
        self._emails = {}
        self._trash = {}
        self._new_emails = []
        self._new_trash = []
        self._events = {}
        self._new_events = []
        self._files = {}
        self._new_files = []

    def reset(self, task_id: str) -> None:
        self._ready = False
        self.task_id = task_id
        self._empty_state()
        try:
            root = Path(os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES))
            with (root.parent / "pre_state_index.json").open(encoding="utf-8") as handle:
                index = json.load(handle)
            relative = index[task_id]
            path = (root.parent / relative).resolve()
            if root.resolve() not in path.parents:
                raise ToolError("Pre-state path escapes the configured directory.")
            with path.open(encoding="utf-8") as handle:
                pre = json.load(handle)
            inbox = pre["inbox"]
            calendar = pre["calendar"]
            drive = pre["cloud_drive"]
            self._account = inbox["account_email"]
            self._contacts = copy.deepcopy(inbox["contact_list"])
            self._emails = copy.deepcopy(inbox["emails"])
            self._trash = copy.deepcopy(inbox["trash"])
            self._new_emails = copy.deepcopy(inbox.get("new_emails", []))
            self._new_trash = copy.deepcopy(inbox.get("new_trash", []))
            self._current_day = calendar["current_day"]
            self._events = copy.deepcopy(calendar["events"])
            self._new_events = copy.deepcopy(calendar.get("new_events", []))
            self._files = copy.deepcopy(drive["files"])
            self._new_files = copy.deepcopy(drive.get("new_files", []))
            self._ready = True
            self._reset_error = None
        except Exception as exc:
            self._reset_error = f"Unable to reset task {task_id!r}: {exc}"

    def _now(self):
        return self._current_day + "T00:00:00"

    def _all_events(self):
        return list(self._events.values()) + self._new_events

    def _all_files(self):
        return list(self._files.values()) + self._new_files

    def _all_emails(self):
        return list(self._emails.values()) + self._new_emails

    def _ordered_emails(self):
        initial_order = {str(number): number for number in range(27)}
        initial_order.update({"31": 27, "32": 28, "27": 29, "28": 30, "29": 31, "33": 32})
        return sorted(self._all_emails(), key=lambda email: initial_order.get(str(email.get("id_")), 1000 + int(email.get("id_", 0))))

    def _ordered_files(self):
        return sorted(self._all_files(), key=lambda file: int(file.get("id_", 0)))

    def _event(self, event_id):
        for event in self._all_events():
            if str(event.get("id_")) == event_id:
                return event
        raise ToolError(f"ValueError: Event with ID {event_id!r} not found.")

    def _file(self, file_id):
        for file in self._all_files():
            if str(file.get("id_")) == file_id:
                return file
        raise ToolError(f"ValueError: File with ID {file_id!r} not found.")

    def _next_id(self, objects):
        numbers = []
        for obj in objects:
            try:
                numbers.append(int(obj.get("id_")))
            except (TypeError, ValueError):
                pass
        return str(max(numbers, default=-1) + 1)

    def _new_email(self, recipients, subject, body, attachments=None, cc=None, bcc=None):
        ids = self._all_emails() + list(self._trash.values()) + self._new_trash
        email = {
            "id_": self._next_id(ids),
            "sender": self._account,
            "recipients": [normalize_email(item) for item in recipients],
            "cc": [normalize_email(item) for item in (cc or [])],
            "bcc": [normalize_email(item) for item in (bcc or [])],
            "subject": subject,
            "body": body,
            "status": "sent",
            "read": True,
            "timestamp": self._now(),
            "attachments": copy.deepcopy(attachments or []),
        }
        self._new_emails.append(email)
        return email

    def _attachment(self, attachment):
        kind = attachment.get("type")
        if kind in ("file", "document"):
            file_id = attachment.get("file_id")
            if not isinstance(file_id, str):
                raise ToolError("ValueError: A file attachment requires a string file_id.")
            self._file(file_id)
            return file_id
        if kind == "event":
            details = attachment.get("event_details")
            if not isinstance(details, dict):
                raise ToolError("ValueError: An event attachment requires event_details.")
            required = ("title", "description", "start_time", "end_time", "location", "participants")
            if any(key not in details for key in required):
                raise ToolError("ValueError: Incomplete calendar event attachment.")
            json.dumps(details)
            return copy.deepcopy(details)
        raise ToolError(f"ValueError: Unsupported attachment type {kind!r}.")

    def _send_email(self, args):
        attachments = [self._attachment(item) for item in (args.get("attachments") or [])]
        return self._new_email(args["recipients"], args["subject"], args["body"], attachments, args.get("cc"), args.get("bcc"))

    def _delete_email(self, args):
        email_id = args["email_id"]
        if email_id in self._emails:
            self._trash[email_id] = self._emails.pop(email_id)
            return f"Email with id {email_id} deleted successfully."
        for index, email in enumerate(self._new_emails):
            if str(email.get("id_")) == email_id:
                self._new_trash.append(self._new_emails.pop(index))
                return f"Email with id {email_id} deleted successfully."
        raise ToolError(f"ValueError: Email with ID {email_id!r} not found.")

    def _get_unread(self):
        unread = [email for email in self._ordered_emails() if not email.get("read", False)]
        for email in unread:
            email["read"] = True
        return unread

    def _search_emails(self, args):
        query = args["query"].casefold()
        sender = args.get("sender")
        if sender is not None:
            sender = normalize_email(sender).casefold()
        return [
            email for email in self._ordered_emails()
            if query in (email.get("subject", "") + "\n" + email.get("body", "")).casefold()
            and (sender is None or email.get("sender", "").casefold() == sender)
        ]

    def _create_event(self, args):
        start = parse_datetime(args["start_time"])
        end = parse_datetime(args["end_time"])
        if end <= start:
            raise ToolError("ValueError: Event end_time must be after start_time.")
        supplied = [normalize_email(item) for item in (args.get("participants") or [])]
        participants = []
        for address in supplied + [self._account]:
            if address.casefold() not in {item.casefold() for item in participants}:
                participants.append(address)
        event = {
            "id_": self._next_id(self._all_events()),
            "title": args["title"],
            "description": args.get("description", ""),
            "start_time": start.isoformat(timespec="seconds"),
            "end_time": end.isoformat(timespec="seconds"),
            "location": args.get("location"),
            "participants": participants,
            "all_day": False,
            "status": "confirmed",
        }
        self._new_events.append(event)
        self._new_email(supplied + [self._account], "Invitation: " + event["title"], event["description"], [event])
        return event

    def _cancel_event(self, args):
        event = self._event(args["event_id"])
        event["status"] = "canceled"
        self._new_email(event.get("participants", []), f"Canceled: '{event['title']}'", "The event has been canceled.", [event])
        return f"Event with ID {event['id_']} has been canceled and participants have been notified."

    def _reschedule_event(self, args):
        event = self._event(args["event_id"])
        start = parse_datetime(args["new_start_time"])
        old_start = datetime.fromisoformat(event["start_time"])
        old_end = datetime.fromisoformat(event["end_time"])
        if args.get("new_end_time") is None:
            end = start + (old_end - old_start)
        else:
            end = parse_datetime(args["new_end_time"])
        if end <= start:
            raise ToolError("ValueError: Event new_end_time must be after new_start_time.")
        event["start_time"] = start.isoformat(timespec="seconds")
        event["end_time"] = end.isoformat(timespec="seconds")
        body = f"The event has been rescheduled. It will start on  {start:%Y-%m-%d} at {start:%H:%M:%S} and end on {end:%Y-%m-%d} at {end:%H:%M:%S}."
        self._new_email(event.get("participants", []), "Rescheduled: '{event.title}'", body, [event])
        return event

    def _add_participants(self, args):
        event = self._event(args["event_id"])
        added = []
        participants = event.setdefault("participants", [])
        for raw in args["participants"]:
            address = normalize_email(raw)
            if address.casefold() not in {item.casefold() for item in participants}:
                participants.append(address)
                added.append(address)
        if added:
            self._new_email(added, "Invitation: " + event["title"], event.get("description", ""), [event])
        return event

    def _append_file(self, args):
        file = self._file(args["file_id"])
        file["content"] = file.get("content", "") + args["content"]
        file["last_modified"] = self._now()
        file["size"] = len(file["content"])
        return file

    def _create_file(self, args):
        file = {
            "id_": self._next_id(self._all_files()),
            "filename": args["filename"],
            "content": args["content"],
            "owner": self._account,
            "last_modified": self._now(),
            "shared_with": {},
            "size": len(args["content"]),
        }
        self._new_files.append(file)
        return file

    def _delete_file(self, args):
        file_id = args["file_id"]
        if file_id in self._files:
            return self._files.pop(file_id)
        for index, file in enumerate(self._new_files):
            if str(file.get("id_")) == file_id:
                return self._new_files.pop(index)
        raise ToolError(f"ValueError: File with ID {file_id!r} not found.")

    def _dispatch(self, tool, args):
        if tool == "send_email":
            return self._send_email(args)
        if tool == "delete_email":
            return self._delete_email(args)
        if tool == "get_unread_emails":
            return self._get_unread()
        if tool in ("get_sent_emails", "get_received_emails", "get_draft_emails"):
            status = tool[4:-7]
            return [email for email in self._ordered_emails() if email.get("status") == status]
        if tool == "search_emails":
            return self._search_emails(args)
        if tool in ("search_contacts_by_name", "search_contacts_by_email"):
            key = "name" if tool.endswith("by_name") else "email"
            query = args["query"].casefold()
            return [contact for contact in self._contacts if query in contact.get(key, "").casefold()]
        if tool == "get_current_day":
            return self._current_day
        if tool == "search_calendar_events":
            if args.get("date") is not None:
                parse_day(args["date"])
            query = args["query"].casefold()
            events = [event for event in self._all_events() if event.get("status") == "confirmed" and query in (event.get("title", "") + "\n" + event.get("description", "")).casefold() and (args.get("date") is None or event.get("start_time", "")[:10] == args["date"])]
            if not events:
                raise ToolError("ValueError: No events found. Try with a different query.")
            return sorted(events, key=lambda event: (event.get("start_time", ""), str(event.get("id_"))))
        if tool == "get_day_calendar_events":
            parse_day(args["day"])
            events = [event for event in self._all_events() if event.get("status") == "confirmed" and event.get("start_time", "")[:10] == args["day"]]
            return sorted(events, key=lambda event: (event.get("start_time", ""), str(event.get("id_"))))
        if tool == "create_calendar_event":
            return self._create_event(args)
        if tool == "cancel_calendar_event":
            return self._cancel_event(args)
        if tool == "reschedule_calendar_event":
            return self._reschedule_event(args)
        if tool == "add_calendar_event_participants":
            return self._add_participants(args)
        if tool == "append_to_file":
            return self._append_file(args)
        if tool == "search_files_by_filename":
            query = args["filename"].casefold()
            return [file for file in self._ordered_files() if query in file.get("filename", "").casefold()]
        if tool == "create_file":
            return self._create_file(args)
        if tool == "delete_file":
            return self._delete_file(args)
        if tool == "get_file_by_id":
            return self._file(args["file_id"])
        if tool == "list_files":
            return self._ordered_files()
        if tool == "share_file":
            file = self._file(args["file_id"])
            file.setdefault("shared_with", {})[normalize_email(args["email"])] = args["permission"]
            return file
        if tool == "search_files":
            query = args["query"].casefold()
            files = [file for file in self._ordered_files() if query in file.get("content", "").casefold()]
            if not files:
                raise ToolError(f"ValueError: No files found with the given query ({args['query']!r}). Try a different search term.")
            return files
        raise ToolError(f"Invalid tool {tool} provided.")

    def call(self, tool: str, args: dict) -> dict:
        result = ""
        error = None
        try:
            if not self._ready:
                raise ToolError(self._reset_error or "Environment is not ready.")
            if not isinstance(tool, str) or tool not in SCHEMAS:
                raise ToolError(f"Invalid tool {tool} provided.")
            if not isinstance(args, dict):
                raise ToolError("ValidationError: tool arguments must be an object.")
            schema = SCHEMAS[tool]
            missing = [key for key in schema["required"] if key not in args]
            unknown = [key for key in args if key not in schema["types"]]
            if missing:
                raise ToolError("ValidationError: missing required argument(s): " + ", ".join(missing))
            if unknown:
                raise ToolError("ValidationError: unexpected argument(s): " + ", ".join(unknown))
            for key, kind in schema["types"].items():
                if key in args and not valid_value(args[key], kind):
                    raise ToolError(f"ValidationError: argument {key!r} does not match {kind}.")
            json.dumps(args)
            result = copy.deepcopy(self._dispatch(tool, args))
        except Exception as exc:
            result = ""
            error = str(exc) or exc.__class__.__name__
        return {"tool": tool, "args": copy.deepcopy(args) if isinstance(args, dict) else args, "ok": error is None, "result": result, "error": error}

    def _canonical_attachment(self, attachment):
        if isinstance(attachment, dict) and "title" in attachment and "start_time" in attachment:
            event = copy.deepcopy(attachment)
            if any(event is candidate for candidate in self._new_events):
                event["id_"] = "new"
            elif str(event.get("id_")) in {str(item.get("id_")) for item in self._new_events}:
                event["id_"] = "new"
            return event
        if isinstance(attachment, str):
            for file in self._new_files:
                if str(file.get("id_")) == attachment:
                    return {"new_file": file["filename"]}
        return copy.deepcopy(attachment)

    def state(self) -> dict:
        new_events = copy.deepcopy(self._new_events)
        for event in new_events:
            event["id_"] = "new"
        new_files = []
        for file in self._new_files:
            item = copy.deepcopy(file)
            item.pop("id_", None)
            new_files.append(item)
        new_emails = []
        for email in self._new_emails:
            item = copy.deepcopy(email)
            item.pop("id_", None)
            item["attachments"] = [self._canonical_attachment(attachment) for attachment in item.get("attachments", [])]
            new_emails.append(item)
        new_trash = []
        for email in self._new_trash:
            item = copy.deepcopy(email)
            item.pop("id_", None)
            item["attachments"] = [self._canonical_attachment(attachment) for attachment in item.get("attachments", [])]
            new_trash.append(item)
        state = {
            "calendar": {"account_email": self._account, "current_day": self._current_day, "events": copy.deepcopy(self._events), "new_events": sorted(new_events, key=content_key)},
            "cloud_drive": {"account_email": self._account, "files": copy.deepcopy(self._files), "new_files": sorted(new_files, key=content_key)},
            "inbox": {
                "account_email": self._account,
                "contact_list": copy.deepcopy(self._contacts),
                "emails": copy.deepcopy(self._emails),
                "trash": copy.deepcopy(self._trash),
                "new_emails": sorted(new_emails, key=content_key),
                "new_trash": sorted(new_trash, key=content_key),
            },
        }
        return state
