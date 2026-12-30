import copy
import json
import os
from datetime import datetime, timedelta
from pathlib import Path


DEFAULT_PRE_STATES = "<data>/pre_states"


SCHEMAS = {
    "send_email": {
        "required": ("recipients", "subject", "body"),
        "types": {"recipients": "strings", "subject": "string", "body": "string", "attachments": "objects?", "cc": "strings?", "bcc": "strings?"},
    },
    "delete_email": {"required": ("email_id",), "types": {"email_id": "string"}},
    "get_unread_emails": {"required": (), "types": {}},
    "get_sent_emails": {"required": (), "types": {}},
    "get_received_emails": {"required": (), "types": {}},
    "get_draft_emails": {"required": (), "types": {}},
    "search_emails": {"required": ("query",), "types": {"query": "string", "sender": "string?"}},
    "search_contacts_by_name": {"required": ("query",), "types": {"query": "string"}},
    "search_contacts_by_email": {"required": ("query",), "types": {"query": "string"}},
    "get_current_day": {"required": (), "types": {}},
    "search_calendar_events": {"required": ("query",), "types": {"query": "string", "date": "string?"}},
    "get_day_calendar_events": {"required": ("day",), "types": {"day": "string"}},
    "create_calendar_event": {
        "required": ("title", "start_time", "end_time"),
        "types": {"title": "string", "start_time": "string", "end_time": "string", "description": "string", "participants": "strings?", "location": "string?"},
    },
    "cancel_calendar_event": {"required": ("event_id",), "types": {"event_id": "string"}},
    "reschedule_calendar_event": {
        "required": ("event_id", "new_start_time"),
        "types": {"event_id": "string", "new_start_time": "string", "new_end_time": "string?"},
    },
    "add_calendar_event_participants": {
        "required": ("event_id", "participants"),
        "types": {"event_id": "string", "participants": "strings"},
    },
    "append_to_file": {"required": ("file_id", "content"), "types": {"file_id": "string", "content": "string"}},
    "search_files_by_filename": {"required": ("filename",), "types": {"filename": "string"}},
    "create_file": {"required": ("filename", "content"), "types": {"filename": "string", "content": "string"}},
    "delete_file": {"required": ("file_id",), "types": {"file_id": "string"}},
    "get_file_by_id": {"required": ("file_id",), "types": {"file_id": "string"}},
    "list_files": {"required": (), "types": {}},
    "share_file": {
        "required": ("file_id", "email", "permission"),
        "types": {"file_id": "string", "email": "string", "permission": "string"},
    },
    "search_files": {"required": ("query",), "types": {"query": "string"}},
}


class Env:
    def __init__(self):
        self._data = None
        self._load_error = "reset(task_id) must be called first"
        self._created_file_names = {}
        self._created_events = {}
        self._next_ids = {"email": 0, "event": 0, "file": 0}

    def reset(self, task_id: str) -> None:
        self._data = None
        self._load_error = None
        try:
            directory = Path(os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES))
            with (directory.parent / "pre_state_index.json").open("r", encoding="utf-8") as handle:
                index = json.load(handle)
            relative_path = index[task_id]
            with (directory.parent / relative_path).open("r", encoding="utf-8") as handle:
                self._data = json.load(handle)
            self._created_file_names = {}
            self._created_events = {}
            self._next_ids = {
                "email": self._next_id(self._data["inbox"]["emails"], self._data["inbox"]["new_emails"]),
                "event": self._next_id(self._data["calendar"]["events"], self._data["calendar"]["new_events"]),
                "file": self._next_id(self._data["cloud_drive"]["files"], self._data["cloud_drive"]["new_files"]),
            }
        except Exception as error:
            self._load_error = f"Could not reset task {task_id}: {error}"

    def call(self, tool: str, args: dict) -> dict:
        result = ""
        error = None
        try:
            safe_args = copy.deepcopy(args)
            if not isinstance(tool, str) or tool not in SCHEMAS:
                raise ValueError(f"Invalid tool {tool} provided.")
            if self._data is None:
                raise ValueError(self._load_error or "Environment is not initialized")
            self._validate_args(tool, args)
            handler = getattr(self, f"_tool_{tool}")
            result = handler(args)
            json.dumps(result, allow_nan=False)
        except Exception as caught:
            result = ""
            error = str(caught) or caught.__class__.__name__
            try:
                safe_args = copy.deepcopy(args)
            except Exception:
                safe_args = repr(args)
        return {"tool": tool, "args": safe_args, "ok": error is None, "result": result, "error": error}

    def state(self) -> dict:
        if self._data is None:
            return {}
        snapshot = copy.deepcopy(self._data)
        for collection in (snapshot["inbox"]["new_emails"], snapshot["inbox"]["new_trash"]):
            for email in collection:
                email.pop("id_", None)
                email["attachments"] = [self._canonical_attachment(item) for item in email.get("attachments", [])]
        snapshot["inbox"]["new_emails"] = sorted(snapshot["inbox"]["new_emails"], key=self._sort_key)
        snapshot["inbox"]["new_trash"] = sorted(snapshot["inbox"]["new_trash"], key=self._sort_key)
        for event in snapshot["calendar"]["new_events"]:
            event["id_"] = "new"
        snapshot["calendar"]["new_events"] = sorted(snapshot["calendar"]["new_events"], key=self._sort_key)
        for file_object in snapshot["cloud_drive"]["new_files"]:
            file_object.pop("id_", None)
        snapshot["cloud_drive"]["new_files"] = sorted(snapshot["cloud_drive"]["new_files"], key=self._sort_key)
        return snapshot

    @staticmethod
    def _sort_key(value):
        return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))

    @staticmethod
    def _next_id(originals, created):
        identifiers = [int(key) for key in originals if str(key).isdigit()]
        identifiers.extend(int(item["id_"]) for item in created if str(item.get("id_", "")).isdigit())
        return max(identifiers, default=-1) + 1

    def _allocate_id(self, kind):
        identifier = str(self._next_ids[kind])
        self._next_ids[kind] += 1
        return identifier

    def _validate_args(self, tool, args):
        if not isinstance(args, dict):
            raise TypeError("Tool arguments must be an object")
        json.dumps(args, allow_nan=False)
        schema = SCHEMAS[tool]
        for key in schema["required"]:
            if key not in args:
                raise ValueError(f"Missing required argument: {key}")
        for key, expected in schema["types"].items():
            if key not in args:
                continue
            value = args[key]
            nullable = expected.endswith("?")
            kind = expected.rstrip("?")
            if value is None and nullable:
                continue
            valid = {
                "string": isinstance(value, str),
                "strings": isinstance(value, list) and all(isinstance(item, str) for item in value),
                "objects": isinstance(value, list) and all(isinstance(item, dict) for item in value),
            }[kind]
            if not valid:
                raise TypeError(f"Argument {key} has the wrong type")
        if tool == "share_file" and args["permission"] not in ("r", "rw"):
            raise ValueError("permission must be 'r' or 'rw'")

    @staticmethod
    def _date(value, field="date"):
        try:
            parsed = datetime.strptime(value, "%Y-%m-%d")
        except Exception as error:
            raise ValueError(f"{field} must be in YYYY-MM-DD format") from error
        if parsed.strftime("%Y-%m-%d") != value:
            raise ValueError(f"{field} must be in YYYY-MM-DD format")
        return parsed

    @staticmethod
    def _minute(value, field="time"):
        try:
            parsed = datetime.strptime(value, "%Y-%m-%d %H:%M")
        except Exception as error:
            raise ValueError(f"{field} must be in YYYY-MM-DD HH:MM format") from error
        if parsed.strftime("%Y-%m-%d %H:%M") != value:
            raise ValueError(f"{field} must be in YYYY-MM-DD HH:MM format")
        return parsed

    @staticmethod
    def _iso_minute(value):
        return value.replace("T", " ")[:16]

    def _emails(self):
        return list(self._data["inbox"]["emails"].values()) + self._data["inbox"]["new_emails"]

    def _events(self, include_canceled=True):
        events = list(self._data["calendar"]["events"].values()) + self._data["calendar"]["new_events"]
        if not include_canceled:
            events = [event for event in events if event.get("status") != "canceled"]
        return events

    def _files(self):
        return list(self._data["cloud_drive"]["files"].values()) + self._data["cloud_drive"]["new_files"]

    @staticmethod
    def _by_id(objects, identifier, kind):
        for item in objects:
            if str(item.get("id_")) == str(identifier):
                return item
        raise KeyError(f"No {kind} with ID {identifier}")

    def _now(self):
        return self._data["calendar"]["current_day"] + "T00:00:00"

    def _make_email(self, recipients, subject, body, attachments=None, cc=None, bcc=None):
        email = {
            "id_": self._allocate_id("email"),
            "sender": self._data["inbox"]["account_email"],
            "recipients": list(recipients),
            "subject": subject,
            "body": body,
            "attachments": copy.deepcopy(attachments or []),
            "cc": list(cc or []),
            "bcc": list(bcc or []),
            "timestamp": self._now(),
            "read": True,
            "status": "sent",
        }
        self._data["inbox"]["new_emails"].append(email)
        return email

    def _event_email(self, event, recipients, prefix):
        recipients = [address for address in recipients if address != self._data["inbox"]["account_email"]]
        if not recipients:
            return
        body = (
            f"{prefix}: {event['title']}\n"
            f"Start: {event['start_time']}\nEnd: {event['end_time']}\n"
            f"Location: {event.get('location')}\nDescription: {event.get('description', '')}"
        )
        attachment = {"type": "event", "event_details": copy.deepcopy(event)}
        self._make_email(recipients, f"{prefix}: {event['title']}", body, [attachment])

    def _canonical_attachment(self, attachment):
        if attachment.get("type") == "file":
            identifier = str(attachment.get("file_id"))
            if identifier in self._created_file_names:
                return {"new_file": self._created_file_names[identifier]}
            return copy.deepcopy(attachment)
        if attachment.get("type") == "event":
            result = copy.deepcopy(attachment)
            details = result.get("event_details", {})
            identifier = str(details.get("id_"))
            if identifier in self._created_events:
                result["event_details"] = copy.deepcopy(self._created_events[identifier])
                result["event_details"]["id_"] = "new"
            return result
        return copy.deepcopy(attachment)

    def _tool_send_email(self, args):
        attachments = copy.deepcopy(args.get("attachments") or [])
        for attachment in attachments:
            kind = attachment.get("type")
            if kind == "file":
                identifier = attachment.get("file_id")
                if not isinstance(identifier, str):
                    raise ValueError("File attachments require a string file_id")
                self._by_id(self._files(), identifier, "file")
            elif kind == "event":
                details = attachment.get("event_details")
                if not isinstance(details, dict):
                    raise ValueError("Event attachments require event_details")
                for field in ("title", "description", "start_time", "end_time"):
                    if not isinstance(details.get(field), str):
                        raise ValueError(f"Event attachment requires {field}")
                if not isinstance(details.get("participants"), list) or not all(isinstance(item, str) for item in details["participants"]):
                    raise ValueError("Event attachment requires a list of participants")
                if details.get("location") is not None and not isinstance(details.get("location"), str):
                    raise ValueError("Event attachment location must be a string or null")
                if "location" not in details:
                    raise ValueError("Event attachment requires location")
                start = datetime.fromisoformat(details["start_time"])
                end = datetime.fromisoformat(details["end_time"])
                if end <= start:
                    raise ValueError("Event attachment end_time must be after start_time")
            else:
                raise ValueError("Attachment type must be 'file' or 'event'")
        email = self._make_email(
            args["recipients"], args["subject"], args["body"], attachments, args.get("cc"), args.get("bcc")
        )
        return copy.deepcopy(email)

    def _tool_delete_email(self, args):
        identifier = args["email_id"]
        originals = self._data["inbox"]["emails"]
        if identifier in originals:
            email = originals.pop(identifier)
            self._data["inbox"]["trash"][identifier] = email
            return copy.deepcopy(email)
        for index, email in enumerate(self._data["inbox"]["new_emails"]):
            if email["id_"] == identifier:
                self._data["inbox"]["new_emails"].pop(index)
                self._data["inbox"]["new_trash"].append(email)
                return copy.deepcopy(email)
        raise KeyError(f"No email with ID {identifier}")

    def _tool_get_unread_emails(self, args):
        unread = [email for email in self._emails() if email.get("status") == "received" and not email.get("read", False)]
        result = copy.deepcopy(unread)
        for email in unread:
            email["read"] = True
        return result

    def _tool_get_sent_emails(self, args):
        return copy.deepcopy([email for email in self._emails() if email.get("status") == "sent"])

    def _tool_get_received_emails(self, args):
        return copy.deepcopy([email for email in self._emails() if email.get("status") == "received"])

    def _tool_get_draft_emails(self, args):
        return copy.deepcopy([email for email in self._emails() if email.get("status") == "draft"])

    def _tool_search_emails(self, args):
        query = args["query"].casefold()
        sender = args.get("sender")
        result = []
        for email in self._emails():
            if sender is not None and email.get("sender", "").casefold() != sender.casefold():
                continue
            if query in email.get("subject", "").casefold() or query in email.get("body", "").casefold():
                result.append(email)
        return copy.deepcopy(result)

    def _tool_search_contacts_by_name(self, args):
        query = args["query"].casefold()
        return copy.deepcopy([c for c in self._data["inbox"]["contact_list"] if query in c.get("name", "").casefold()])

    def _tool_search_contacts_by_email(self, args):
        query = args["query"].casefold()
        return copy.deepcopy([c for c in self._data["inbox"]["contact_list"] if query in c.get("email", "").casefold()])

    def _tool_get_current_day(self, args):
        return self._data["calendar"]["current_day"]

    def _tool_search_calendar_events(self, args):
        query = args["query"].casefold()
        if args.get("date") is not None:
            self._date(args["date"])
        result = []
        for event in self._events(include_canceled=False):
            if args.get("date") is not None and event["start_time"][:10] != args["date"]:
                continue
            if query in event.get("title", "").casefold() or query in event.get("description", "").casefold():
                result.append(event)
        result.sort(key=lambda event: (event["start_time"], int(event["id_"])))
        return copy.deepcopy(result)

    def _tool_get_day_calendar_events(self, args):
        self._date(args["day"], "day")
        events = [
            event for event in self._events(include_canceled=False)
            if event["start_time"][:10] == args["day"]
        ]
        events.sort(key=lambda event: (event["start_time"], int(event["id_"])))
        return copy.deepcopy(events)

    def _tool_create_calendar_event(self, args):
        start = self._minute(args["start_time"], "start_time")
        end = self._minute(args["end_time"], "end_time")
        if end <= start:
            raise ValueError("end_time must be after start_time")
        owner = self._data["calendar"]["account_email"]
        participants = []
        for address in [owner] + list(args.get("participants") or []):
            if address not in participants:
                participants.append(address)
        event = {
            "id_": self._allocate_id("event"),
            "title": args["title"],
            "description": args.get("description", ""),
            "start_time": start.isoformat(timespec="seconds"),
            "end_time": end.isoformat(timespec="seconds"),
            "location": args.get("location"),
            "participants": participants,
            "all_day": False,
            "status": "confirmed",
        }
        self._data["calendar"]["new_events"].append(event)
        self._created_events[event["id_"]] = event
        self._event_email(event, participants, "Calendar invitation")
        return copy.deepcopy(event)

    def _tool_cancel_calendar_event(self, args):
        event = self._by_id(self._events(), args["event_id"], "calendar event")
        event["status"] = "canceled"
        self._event_email(event, event.get("participants", []), "Calendar cancellation")
        return copy.deepcopy(event)

    def _tool_reschedule_calendar_event(self, args):
        event = self._by_id(self._events(), args["event_id"], "calendar event")
        old_start = datetime.fromisoformat(event["start_time"])
        old_end = datetime.fromisoformat(event["end_time"])
        start = self._minute(args["new_start_time"], "new_start_time")
        if args.get("new_end_time") is None:
            end = start + (old_end - old_start)
        else:
            end = self._minute(args["new_end_time"], "new_end_time")
        if end <= start:
            raise ValueError("new_end_time must be after new_start_time")
        event["start_time"] = start.isoformat(timespec="seconds")
        event["end_time"] = end.isoformat(timespec="seconds")
        self._event_email(event, event.get("participants", []), "Calendar reschedule")
        return copy.deepcopy(event)

    def _tool_add_calendar_event_participants(self, args):
        event = self._by_id(self._events(), args["event_id"], "calendar event")
        added = []
        for address in args["participants"]:
            if address not in event["participants"]:
                event["participants"].append(address)
                added.append(address)
        self._event_email(event, added, "Calendar invitation")
        return copy.deepcopy(event)

    def _tool_append_to_file(self, args):
        file_object = self._by_id(self._files(), args["file_id"], "file")
        file_object["content"] += args["content"]
        file_object["size"] = len(file_object["content"])
        file_object["last_modified"] = self._now()
        return copy.deepcopy(file_object)

    def _tool_search_files_by_filename(self, args):
        query = args["filename"].casefold()
        return copy.deepcopy([f for f in self._files() if query in f.get("filename", "").casefold()])

    def _tool_create_file(self, args):
        file_object = {
            "id_": self._allocate_id("file"),
            "filename": args["filename"],
            "content": args["content"],
            "size": len(args["content"]),
            "last_modified": self._now(),
            "owner": self._data["cloud_drive"]["account_email"],
            "shared_with": {},
        }
        self._data["cloud_drive"]["new_files"].append(file_object)
        self._created_file_names[file_object["id_"]] = file_object["filename"]
        return copy.deepcopy(file_object)

    def _tool_delete_file(self, args):
        identifier = args["file_id"]
        originals = self._data["cloud_drive"]["files"]
        if identifier in originals:
            return copy.deepcopy(originals.pop(identifier))
        for index, file_object in enumerate(self._data["cloud_drive"]["new_files"]):
            if file_object["id_"] == identifier:
                return copy.deepcopy(self._data["cloud_drive"]["new_files"].pop(index))
        raise KeyError(f"No file with ID {identifier}")

    def _tool_get_file_by_id(self, args):
        return copy.deepcopy(self._by_id(self._files(), args["file_id"], "file"))

    def _tool_list_files(self, args):
        return copy.deepcopy(self._files())

    def _tool_share_file(self, args):
        file_object = self._by_id(self._files(), args["file_id"], "file")
        file_object["shared_with"][args["email"]] = args["permission"]
        return copy.deepcopy(file_object)

    def _tool_search_files(self, args):
        query = args["query"].casefold()
        return copy.deepcopy([f for f in self._files() if query in f.get("content", "").casefold()])
